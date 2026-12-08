"""M2.3 Stage E lab self-validation: nonlinear and quantiser aliasing, ADAA1 and oversampling residuals, and the
image role of declared conversion kernels (LAB-NLA-001 .. 008, N01).

Pinned to the candidate configuration 8.0.0 (default 4.0.0 unchanged; 8.0.0 not promoted). Design:
docs/M2_3_STAGE_E_DESIGN.md (acceptance E-1 .. E-10 analytic; statistics deferred to a pre-registered study).

Independence: devices are time-domain fixtures (dsp_lab.signals.nonlinear, .resamplers, .nonlinear_devices_stage_e);
models come from the reference library through dsp_lab.runner.nonlinear_models. Stages A, B and C do the folding,
measurement, identification and gating (gate revision 1), unchanged apart from the additive image role. Every
fixture here is a characteristic fixture (Heritage DSP Protection Policy): no case judges clipping, quantisation,
aliasing or imaging. Noise draws use a label-derived fixture root (not statistical evidence).

This module is imported at the end of dsp_lab.runner.cases_m2_1_ca.
"""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction as Fr
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.reference import folding as RF
from dsp_lab.runner import aliasing_entry as E, nonlinear_models as M
from dsp_lab.runner.cases import T
from dsp_lab.runner.cases_m2_1 import exact
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.signals import nonlinear as NLD, nonlinear_devices_stage_e as D, resamplers as R

CFG = "8.0.0"
FS = Fr(48000)
N = 8192
SIG = 1e-4
SEED_LABEL = "DSP-LAB M2.3 Stage E lab cases (deterministic fixtures, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63
Q, P = 509, 37                                   # coherent fixture: f0 = (37/509) fs
F_COH = Fr(P, Q) * FS
F_NC = Fr(5001)                                  # non-coherent fixture fundamental
POLY = [0, 1, 0, Fr(-1, 2), 0, Fr(3, 5), Fr(1, 5), Fr(2, 5)]
POLY_F = [float(c) for c in POLY]
AMP = Fr(4, 5)
PHI = 0.3
Q_AMP = 0.9
STEPS = (2.0 ** -7, 2.0 ** -11, 2.0 ** -15)
RULES = ("mid-tread", "mid-rise")
OS_FACTORS = (2, 4, 8)
#: (name, L, M, fs_in, input period, tone bin): design section 6
CONVERTERS = {"linear 3/1": (3, 1, 16000, 2048, 499), "hold 3/1": (3, 1, 16000, 2048, 499),
              "linear 3/2": (3, 2, 32000, 4096, 499), "decimator 1/2": (1, 2, 96000, 8192, 2561),
              "collision 3/2": (3, 2, 32000, 4096, 1024)}
SRC_AMP = 0.8
J_EXACT = ("Device (time domain) against the reference model: both are float64 evaluations of exact expressions; "
           "a record of at most 8192 samples gives DFT rounding below 1e-13; bound 1e-12 (Stage D D-1).")
J_C2 = ("Stage C C-2 bound: |c_hat - c_ref| <= 6 sqrt(2) u + 1e-12 per line (a standardised complex error beyond 6 "
        "has probability < 1e-7 per line for a correct estimator with the stated covariance); the measured value "
        "is the largest ratio of the error to that bound.")
J_PROP = ("Propagated bound: P = sum |c_k|^2/2 over lines that each meet the C-2 bound d_k = 6 sqrt(2) u_k + 1e-12 "
          "differs from its estimate by at most sum (|c_k| d_k + d_k^2/2).")
J_ERR = ("Reference-based spectral error against the exact sampled lines (direct-sum DFT of the declared curve at "
         "exactly phased samples): float64 rounding of the WLS fit and the reference; bound 1e-9 relative (D-5).")


def _s(v: Any) -> str:
    return json.dumps(v)


def nla(case_id: str, title: str, provenance: str, kind: str = "analytic"):
    return case(case_id, title, area="NLA", kind=kind, dsp_ids=(), provenance=provenance, config=CFG)


def _rng(*k: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *k])


def with_noise(y: np.ndarray, *stream: int) -> tuple[np.ndarray, np.ndarray]:
    """The capture y plus white noise, and a noise-reference capture of the same sigma (fixture root)."""
    r = _rng(*stream)
    return y + SIG * r.standard_normal(y.size), SIG * r.standard_normal(y.size)


# ------------------------------------------------------------------------------------------ exact comparisons

def device_lines(x: np.ndarray, q: int) -> dict[int, complex]:
    """Exact one-sided lines of a q-periodic device record (first q samples)."""
    X = np.fft.rfft(np.asarray(x[:q], dtype=np.float64)) / q
    out = {0: complex(X[0].real, 0.0)}
    for j in range(1, q // 2 + 1):
        out[j] = complex(X[j].real, 0.0) if 2 * j == q else 2 * complex(X[j])
    return out


def model_lines(components, q: int, fs: Fr = FS) -> dict[int, complex]:
    out = {}
    for ln in folding.lines(components, fs):
        j = ln.observed * q / fs
        if j.denominator != 1:
            raise ValueError("model line off the q grid")
        out[int(j)] = ln.amplitude
    return out


def max_line_error(x: np.ndarray, components, q: int, fs: Fr = FS) -> float:
    d, ml = device_lines(x, q), model_lines(components, q, fs)
    return max(abs(d[j] - ml.get(j, 0j)) for j in d)


# ------------------------------------------------------------------------------------------------- fixtures

def poly_device(f0: Fr, n: int, coeffs=POLY_F) -> np.ndarray:
    return NLD.polynomial(D.tone(f0, FS, n, float(AMP), PHI), coeffs)


def adaa_device(f0: Fr, n: int, coeffs=POLY_F) -> np.ndarray:
    return D.adaa1_polynomial(D.tone(f0, FS, n + 1, float(AMP), PHI, start=-1), coeffs)


def os_taps(L: int) -> np.ndarray:
    return D.windowed_sinc(0.45 / L, 16 * L - 1)


def os_poly_device(f0: Fr, n: int, L: int) -> np.ndarray:
    return D.oversampled_waveshaper(lambda v: NLD.polynomial(v, POLY_F), f0, FS, n, L, os_taps(L), float(AMP), PHI)


def poly_model(f0: Fr, coeffs=POLY) -> M.DeclaredModel:
    return M.polynomial_model(coeffs, AMP, f0, FS, phase_rad=PHI)


def os_poly_model(f0: Fr, L: int) -> M.DeclaredModel:
    return M.oversampled_model(poly_model(f0), L, os_taps(L), FS)


def adaa_tolerance(coeffs=POLY_F, amp: float = float(AMP), tau: float = D.ADAA_THRESHOLD) -> float:
    """Design E-1.4: 2 max(2 gamma_16 S_F / tau, tau^2 M_2 / 24)."""
    u = 2.0 ** -53
    g16 = 16 * u / (1 - 16 * u)
    s_f = sum(abs(a) * amp ** (n + 1) / (n + 1) for n, a in enumerate(coeffs))
    m_2 = sum(n * (n - 1) * abs(a) * amp ** (n - 2) for n, a in enumerate(coeffs) if n >= 2)
    return 2 * max(2 * g16 * s_f / tau, tau * tau * m_2 / 24)


def converter(name: str) -> tuple[np.ndarray, M.DeclaredModel, Fr, int]:
    """(device output over one period, declared model, fs_out, output period) of a design-section-6 converter."""
    L, Mm, fs_in, n_in, c = CONVERTERS[name]
    if name.startswith("linear") or name.startswith("collision"):
        h, j0 = R.linear_prototype(L)
    elif name.startswith("hold"):
        h, j0 = R.hold_prototype(L)
    else:
        h, j0 = D.windowed_sinc(0.225, 15), 0
    n_out = n_in * L // Mm
    y = R.mock_polyphase(R.tone_input(n_in, [(c, SRC_AMP, PHI)]), h, j0, L, Mm, n_out)
    m = M.src_image_model(Fr(c * fs_in, n_in), fs_in, L, Mm, h, j0=j0, amplitude=SRC_AMP, phase_rad=PHI)
    return y, m, Fr(m.parameters["fs_out_hz"]), n_out


# ------------------------------------------------------------------------------------ gated-result helpers

def planned(components, fs: Fr = FS) -> dict[str, A.PlannedLine]:
    return {str(p.observed): p for p in A.plan(components, fs)}


def _value(ln: dict[str, Any]) -> complex:
    v = ln["value"]
    return complex(v[0], v[1] if len(v) > 1 else 0.0)


def _d(ln: dict[str, Any]) -> float:
    return 6 * math.sqrt(2) * ln["u_amplitude"] + 1e-12


def c2_ratio(res: dict[str, Any], components, fs: Fr = FS) -> float:
    """Largest |c_hat - c_ref| / (6 sqrt(2) u + 1e-12) over predicted lines whose amplitude claim is permitted."""
    pl = planned(components, fs)
    worst = 0.0
    for ln in res["lines"]:
        if ln["contributions"] and ln["value"] is not None and ln["status"] != E.WITHHELD:
            worst = max(worst, abs(_value(ln) - pl[ln["observed_hz"]].predicted) / _d(ln))
    return worst


def role_power(res: dict[str, Any], components, role: str, fs: Fr = FS) -> tuple[float, float, int]:
    """(model power, propagated bound, count) over the single-role ``role`` lines that are model_consistent."""
    pl = planned(components, fs)
    power = bound = 0.0
    count = 0
    for ln in res["lines"]:
        if {c["role"] for c in ln["contributions"]} == {role} and ln["status"] == A.MODEL_CONSISTENT:
            c = abs(pl[ln["observed_hz"]].predicted)
            scale = 0.5 if ln["kind"] == folding.INTERIOR else 1.0
            power += scale * c * c
            bound += 2 * scale * (c * _d(ln) + _d(ln) ** 2 / 2)
            count += 1
    return power, bound, count


def model_role_power(components, role: str, fs: Fr = FS) -> float:
    return sum((0.5 if p.kind == folding.INTERIOR else 1.0) * abs(p.predicted) ** 2
               for p in A.plan(components, fs) if set(p.roles) == {role})


def statuses_ok(res: dict[str, Any], components, fs: Fr = FS) -> bool:
    """Design E-5 (1): every predicted line is model_consistent, or below_noise_floor when its predicted amplitude
    is below 20 u; never model_inconsistent."""
    pl = planned(components, fs)
    for ln in res["lines"]:
        if not ln["contributions"]:
            continue
        if ln["status"] == A.MODEL_CONSISTENT:
            continue
        u = res["line_measurement"]["lines"][ln["index"]]["u_amplitude"]
        if not (ln["status"] == A.BELOW_FLOOR and abs(pl[ln["observed_hz"]].predicted) < 20 * u):
            return False
    return True


def roles_by_origin(res: dict[str, Any]) -> dict[str, str]:
    return {c["origin"]: c["role"] for ln in res["lines"] for c in ln["contributions"]}


def no_judgement(*objs: Any) -> bool:
    """Design E-10 (3): no 'defect' and no status 'absent' anywhere in the records."""
    text = json.dumps(objs, default=str).lower()
    return "defect" not in text and '"status": "absent"' not in text


# ====================================================================================================== cases

@nla("LAB-NLA-001", "Each device equals its declared model on a coherent record: polynomial waveshaper, hard clip "
     "(symmetric, asymmetric), quantisers (mid-tread, mid-rise; 8, 12, 16 bits), ADAA1 polynomial, oversampled "
     "polynomial (2x, 4x, 8x) and oversampled clip (4x, certified tail bound), four polyphase converters",
     "reference nonlinear (Chebyshev, clip, staircase, ADAA1), kernels (FIR response, L/M images), direct-sum DFT")
def nla_device_equals_model() -> CaseBody:
    tol = T("abs", 1e-12, "amplitude", J_EXACT)
    x = D.tone(F_COH, FS, Q, float(AMP), PHI)
    x1 = D.tone(F_COH, FS, Q, 1.0, PHI)
    x9 = D.tone(F_COH, FS, Q, Q_AMP, PHI)
    checks = [check("polynomial: max line error", "amplitude",
                    max_line_error(NLD.polynomial(x, POLY_F), poly_model(F_COH).components, Q), 0.0, tol,
                    "reference chebyshev_cosine_coefficients")]
    for tag, cp, cm in (("symmetric 0.5", 0.5, None), ("asymmetric (0.6, 0.3)", 0.6, 0.3)):
        m = M.sampled_static_model(M.clip_curve(cp, cm), 1.0, P, Q, FS, "hard clip", phase_rad=PHI)
        checks.append(check(f"hard clip {tag}: max line error", "amplitude",
                            max_line_error(NLD.hard_clip(x1, cp, cm), m.components, Q), 0.0, tol,
                            "declared curve at reference samples, direct-sum DFT"))
    dist = math.inf
    for rule in RULES:
        for step in STEPS:
            m = M.sampled_static_model(M.quantiser_curve(step, rule, Q_AMP), Q_AMP, P, Q, FS, f"quantiser {rule}",
                                       phase_rad=PHI)
            dist = min(dist, NLD.threshold_distance(x9, step, rule))
            checks.append(check(f"quantiser {rule}, step 2^{int(math.log2(step))}: max line error", "amplitude",
                                max_line_error(NLD.quantiser(x9, step, rule), m.components, Q), 0.0, tol,
                                "reference uniform_quantiser_staircase at reference samples, direct-sum DFT"))
    checks.append(check("quantisers: smallest sample-to-threshold distance", "input units", dist, M.THRESHOLD_GUARD,
                        T("min", M.THRESHOLD_GUARD, "input units", "pre-registration rule R2-2(n): rounding of the "
                                                                   "drive must not move a sample across a threshold"),
                        "fixture"))
    ta = adaa_tolerance()
    checks.append(check("ADAA1 polynomial: max line error", "amplitude",
                        max_line_error(adaa_device(F_COH, Q),
                                       M.adaa1_polynomial_model(POLY, AMP, F_COH, FS, phase_rad=PHI).components, Q),
                        0.0, T("abs", ta, "amplitude", "2 max(2 gamma_16 S_F / tau, tau^2 M_2 / 24): rounding of "
                                                       "the divided difference above tau = 1e-5 and the midpoint "
                                                       "rule below it (design E-1.4)"),
                        "reference adaa1_polynomial_lines"))
    for L in OS_FACTORS:
        checks.append(check(f"oversampled polynomial x{L}: max line error", "amplitude",
                            max_line_error(os_poly_device(F_COH, Q, L), os_poly_model(F_COH, L).components, Q), 0.0,
                            tol, "reference series times fir_response"))
    K = 2000
    mc = M.oversampled_model(M.clip_model(1, 0.5, None, F_COH, FS, K, phase_rad=PHI), 4, os_taps(4), FS)
    yc = D.oversampled_waveshaper(lambda v: NLD.hard_clip(v, 0.5), F_COH, FS, Q, 4, os_taps(4), 1.0, PHI)
    bound = mc.truncation["folded_tail_bound"] + 1e-12
    checks.append(check(f"oversampled clip x4 (series to order {K}): max line error", "amplitude",
                        max_line_error(yc, mc.components, Q), 0.0,
                        T("abs", bound, "amplitude", "certified tail: sum|h| V / (pi K) (kink class, sum over k > K "
                                                     "of 1/k^2 < 1/K) plus rounding 1e-12"),
                        "reference clip_cosine_coefficients, clip_derivative_variation, fir_response"))
    for name in ("linear 3/1", "hold 3/1", "linear 3/2", "decimator 1/2"):
        y, m, fs_out, n_out = converter(name)
        checks.append(check(f"converter {name}: max line error", "amplitude",
                            max_line_error(y, m.components, n_out, fs_out), 0.0, tol,
                            "reference lm_image_components"))
    return CaseBody({"fixtures": "coherent devices", "fs": str(FS), "q": Q, "P": P}, checks, {},
                    measurements={"adaa1_tolerance": ta, "oversampled_clip_tail_bound": bound})


def _identify(y: np.ndarray, components, *stream: int, probes=(), fs: Fr = FS, reference: bool = True):
    x, nz = with_noise(y, *stream)
    return E.identify(x, fs, components, probes=probes, noise=nz if reference else None)


@nla("LAB-NLA-002", "Polynomial waveshaper at a non-coherent fundamental (5001 Hz, degree 7): all 8 lines are "
     "model_consistent, harmonics 5 to 7 are identified as aliases and the identified alias power equals the "
     "Chebyshev model's; a cubic and a linear device give no alias role and probes at the would-be alias "
     "frequencies are not detected (never absent)", "reference chebyshev_cosine_coefficients; seeded noise")
def nla_polynomial() -> CaseBody:
    m = poly_model(F_NC)
    res = _identify(poly_device(F_NC, N), m.components, 2)
    roles = roles_by_origin(res)
    want_roles = {"mean": A.INTENDED, **{f"harmonic {k}": (A.ALIAS if k >= 5 else A.INTENDED) for k in range(1, 8)}}
    pw, bd, cnt = role_power(res, m.components, A.ALIAS)
    checks = [exact("statuses", _s([ln["status"] for ln in res["lines"]]), _s([A.MODEL_CONSISTENT] * 8)),
              exact("roles by origin", _s(dict(sorted(roles.items()))), _s(dict(sorted(want_roles.items())))),
              check("largest line error over its C-2 bound", "", c2_ratio(res, m.components), 0.0,
                    T("abs", 1.0, "", J_C2), "reference Chebyshev lines, Stage A fold"),
              exact("alias lines identified", cnt, 3),
              check("identified alias power", "power", res["aggregates"]["identified_alias_power"], pw,
                    T("abs", bd, "power", J_PROP), "sum b_k^2/2, k = 5..7 (reference)")]
    probes = [Fr(22995), Fr(17994), Fr(12993)]
    meas = {}
    for i, (tag, coeffs) in enumerate((("cubic", POLY[:4]), ("linear", POLY[:2]))):
        mm = poly_model(F_NC, coeffs)
        r = _identify(poly_device(F_NC, N, [float(c) for c in coeffs]), mm.components, 2, 10 + i, probes=probes)
        pr = [ln for ln in r["lines"] if ln["role"] == A.PROBE]
        checks += [exact(f"{tag}: alias roles in the plan", sum(A.ALIAS in ln["role"] for ln in r["lines"]), 0),
                   exact(f"{tag}: identified alias power", r["aggregates"]["identified_alias_power"], 0.0),
                   exact(f"{tag}: probes", _s([ln["status"] for ln in pr]), _s([A.BELOW_FLOOR] * 3)),
                   exact(f"{tag}: every probe carries a detection limit",
                         _s(all(ln["claims"]["non_detection"]["detection_limit_amplitude"] is not None
                                and "not absent" in ln["claims"]["non_detection"]["statement"] for ln in pr)),
                         _s(True))]
        meas[f"{tag}_detection_limits"] = [ln["claims"]["non_detection"]["detection_limit_amplitude"] for ln in pr]
    checks.append(exact("no judgement in the result", _s(no_judgement(res)), _s(True)))
    return CaseBody({"f0": str(F_NC), "fs": str(FS), "n": N, "polynomial": [str(c) for c in POLY],
                     "amplitude": str(AMP)}, checks, {},
                    measurements={"alias_to_signal_db": res["aggregates"]["alias_to_signal_db"], **meas})


def clip_spectral_error(cp: float, cm: float | None, stream: int) -> tuple[dict[str, Any], dict[str, float]]:
    n = 4 * Q
    kmax = (Q - 1) // (2 * P)
    ser = M.clip_model(1, cp, cm, F_COH, FS, kmax, phase_rad=PHI)
    intended = ser.components
    x = NLD.hard_clip(D.tone(F_COH, FS, n, 1.0, PHI), cp, cm)
    res = A.spectral_error(x, FS, F_COH, intended, noise=1e-9 * _rng(3, stream).standard_normal(n))
    lines = M.sampled_static_lines(M.clip_curve(cp, cm), 1.0, P, Q, phase_rad=PHI)
    ref = M.error_reference(lines, model_lines(intended, Q), Q)
    return res, ref


@nla("LAB-NLA-003", "Hard clip at a coherent fundamental (37/509 fs): the reference-based spectral error power "
     "equals the exact sampled reference and no line is attributed; the folded closed-form clip series converges "
     "to the exact sampled lines within its certified bound V / (pi K)",
     "declared clip curve at exactly phased samples (direct-sum DFT); reference clip series and decay bound")
def nla_clip() -> CaseBody:
    checks, meas = [], {}
    for i, (tag, cp, cm) in enumerate((("symmetric 0.5", 0.5, None), ("asymmetric (0.6, 0.3)", 0.6, 0.3))):
        res, ref = clip_spectral_error(cp, cm, i)
        checks += [check(f"{tag}: alias error power (relative error)", "", abs(res["error_power"] / ref["error_power"]
                                                                              - 1), 0.0, T("abs", 1e-9, "", J_ERR),
                         "nonlinear_models.error_reference"),
                   exact(f"{tag}: attribution", _s(res["attribution"]), _s(None))]
        meas[f"{tag}: alias error to intended (dB)"] = res["error_to_intended_db"]
    lines = M.sampled_static_lines(M.clip_curve(0.5), 1.0, P, Q, phase_rad=PHI)
    errs = []
    for Mp in (4, 16, 64):
        K = Mp * Q + Q // 2
        m = M.clip_model(1, 0.5, None, F_COH, FS, K, phase_rad=PHI)
        ml = model_lines(m.components, Q)
        err = max(abs(lines[j] - ml.get(j, 0j)) for j in lines)
        errs.append(err)
        checks.append(check(f"series to K = {K}: max folded partial-sum error", "amplitude", err, 0.0,
                            T("abs", m.truncation["folded_tail_bound"], "amplitude",
                              "certified: |b_k| <= V/(pi k^2) and sum over k > K of 1/k^2 < 1/K"),
                            "direct-sum DFT of the exactly sampled clip"))
    checks.append(exact("the error decreases with the order", _s(errs[0] > errs[1] > errs[2]), _s(True)))
    return CaseBody({"q": Q, "P": P, "fs": str(FS), "amplitude": 1.0, "phase_rad": PHI}, checks, {},
                    measurements={**meas, "convergence_errors": errs})


def quantiser_spectral_error(step: float, rule: str, stream: int) -> tuple[dict[str, Any], dict[str, float], float]:
    n = 4 * Q
    tone_c = complex(Q_AMP * math.cos(PHI), Q_AMP * math.sin(PHI))
    intended = [folding.component(F_COH, tone_c, "intended tone")]
    x = NLD.quantiser(D.tone(F_COH, FS, n, Q_AMP, PHI), step, rule)
    res = A.spectral_error(x, FS, F_COH, intended, noise=1e-9 * _rng(4, stream).standard_normal(n))
    lines = M.sampled_static_lines(M.quantiser_curve(step, rule, Q_AMP), Q_AMP, P, Q, phase_rad=PHI)
    ref = M.error_reference(lines, {P: tone_c}, Q)
    delta = n * 2.0 ** -53
    tol = max(1e-9, 2 * delta * math.sqrt((Q // 2 + 1) / (2 * ref["error_power"])))
    return res, ref, tol


@nla("LAB-NLA-004", "Quantisers (mid-tread and mid-rise; 8, 12 and 16 bits) at a coherent fundamental: the "
     "quantisation error power against the intended tone equals the exact sampled reference; no line is attributed "
     "and nothing is judged (quantisation lines are a characteristic)",
     "reference staircase at exactly phased samples (direct-sum DFT); closed-form series as an unaccepted cross-check")
def nla_quantiser() -> CaseBody:
    checks, meas = [], {}
    i = 0
    for rule in RULES:
        for step in STEPS:
            res, ref, tol = quantiser_spectral_error(step, rule, i)
            i += 1
            tag = f"{rule}, step 2^{int(math.log2(step))}"
            checks += [check(f"{tag}: quantisation error power (relative error)", "",
                             abs(res["error_power"] / ref["error_power"] - 1), 0.0,
                             T("abs", tol, "", "max(1e-9, 2 delta sqrt(M / (2 P_ref))), delta = 4q 2^-53: rounding "
                                               "of direct sums of 4q terms on M = 255 lines against the error "
                                               "power (design E-4)"), "nonlinear_models.error_reference"),
                       exact(f"{tag}: attribution", _s(res["attribution"]), _s(None))]
            meas[tag] = {"error_to_intended_db": res["error_to_intended_db"],
                         "error_power_over_step2_12": res["error_power"] / (step * step / 12)}
            if step == STEPS[0]:                     # cross-check without acceptance (8 bits only: run time)
                qm = M.quantiser_model(step, rule, Q_AMP, F_COH, FS, 3 * Q, phase_rad=PHI)
                lines = M.sampled_static_lines(M.quantiser_curve(step, rule, Q_AMP), Q_AMP, P, Q, phase_rad=PHI)
                ml = model_lines(qm.components, Q)
                meas[tag]["closed_form_cross_check_max_difference"] = max(abs(lines[j] - ml.get(j, 0j))
                                                                          for j in lines)
                meas[tag]["closed_form_status"] = qm.truncation["status"]
    checks.append(exact("no judgement in the records", _s(no_judgement(meas)), _s(True)))
    return CaseBody({"q": Q, "P": P, "fs": str(FS), "amplitude": Q_AMP, "phase_rad": PHI}, checks, {},
                    measurements=meas,
                    notes=["Heritage DSP Protection Policy: quantisation lines of a declared quantiser are a "
                           "characteristic. This case measures their power against the declared model and makes "
                           "no judgement.",
                           "The closed-form staircase series folded to order 3q is recorded (8-bit steps) as a "
                           "cross-check without acceptance: its jump-class tail has no summable bound "
                           "(reference_limited)."])


def residual_checks(tag: str, res: dict[str, Any], m: M.DeclaredModel) -> tuple[list, float, float]:
    pw, bd, cnt = role_power(res, m.components, A.ALIAS)
    got = res["aggregates"]["identified_alias_power"]
    checks = [exact(f"{tag}: every line consistent, or not detected below 20 u", _s(statuses_ok(res, m.components)),
                    _s(True)),
              check(f"{tag}: largest line error over its C-2 bound", "", c2_ratio(res, m.components), 0.0,
                    T("abs", 1.0, "", J_C2), "reference lines, Stage A fold"),
              check(f"{tag}: identified alias power ({cnt} lines)", "power", got, pw,
                    T("abs", bd + 1e-300, "power", J_PROP), "model power over the identified alias lines")]
    return checks, got, bd


@nla("LAB-NLA-005", "First-order ADAA of the polynomial waveshaper: every line matches the exact ADAA1 model, the "
     "residual alias power equals the model's, and the measured alias reduction against the memoryless device "
     "equals the predicted one", "reference adaa1_polynomial_lines and Chebyshev lines; seeded noise")
def nla_adaa() -> CaseBody:
    ma = M.adaa1_polynomial_model(POLY, AMP, F_NC, FS, phase_rad=PHI)
    mp = poly_model(F_NC)
    ra = _identify(adaa_device(F_NC, N), ma.components, 5, 0)
    rp = _identify(poly_device(F_NC, N), mp.components, 5, 1)
    checks, pa, ba = residual_checks("ADAA1", ra, ma)
    pp, bp = rp["aggregates"]["identified_alias_power"], role_power(rp, mp.components, A.ALIAS)[1]
    want = model_role_power(ma.components, A.ALIAS) / model_role_power(mp.components, A.ALIAS)
    full = (role_power(ra, ma.components, A.ALIAS)[2] == 3 and role_power(rp, mp.components, A.ALIAS)[2] == 3)
    checks += [exact("all three alias lines identified in both captures", _s(full), _s(True)),
               check("predicted alias reduction (power ratio) is below 1", "", want, 0.0,
                     T("max", 1.0, "", "ADAA1 lowers the folded lines of this polynomial at this fundamental "
                                       "(reference models)"), "reference models"),
               check("measured alias reduction (power ratio)", "", pa / pp, want,
                     T("abs", want * (ba / pa + bp / pp) * 1.01, "", "ratio of two powers, each within its "
                       "propagated bound: relative bounds add (1 % margin for the second-order term)"),
                     "reference models")]
    return CaseBody({"f0": str(F_NC), "fs": str(FS), "n": N}, checks, {},
                    measurements={"predicted_alias_reduction_db": 10 * math.log10(want),
                                  "measured_alias_reduction_db": 10 * math.log10(pa / pp),
                                  "note": "the ADAA1 level change of intended lines is part of the model, not an "
                                          "error"})


@nla("LAB-NLA-006", "Oversampled polynomial waveshaper (2x, 4x, 8x) with a declared decimation filter: every line "
     "matches the series times the filter response; the residual alias power equals the model's; residual aliases "
     "below the floor are reported as not detected with a detection limit",
     "reference Chebyshev lines times fir_response of the declared taps; seeded noise")
def nla_oversampling() -> CaseBody:
    checks, meas = [], {}
    for L in OS_FACTORS:
        m = os_poly_model(F_NC, L)
        res = _identify(os_poly_device(F_NC, N, L), m.components, 6, L)
        cs, got, _ = residual_checks(f"x{L}", res, m)
        checks += cs
        below = [ln for ln in res["lines"] if ln["status"] == A.BELOW_FLOOR]
        checks.append(exact(f"x{L}: every undetected line carries a detection limit and is never absent",
                            _s(all(ln["claims"]["non_detection"]["detection_limit_amplitude"] is not None
                                   for ln in below) and no_judgement(res)), _s(True)))
        meas[f"x{L}"] = {"predicted_residual_alias_power": model_role_power(m.components, A.ALIAS),
                         "identified_alias_power": got, "not_detected": [ln["observed_hz"] for ln in below],
                         "statuses": [ln["status"] for ln in res["lines"]]}
    return CaseBody({"f0": str(F_NC), "fs": str(FS), "n": N, "factors": list(OS_FACTORS),
                     "decimation_filter": "Hann-windowed sinc, 16 L - 1 taps, cutoff 0.45 / L"}, checks, {},
                    measurements=meas, notes=["the interpolation filter is not modelled: the tone is generated at "
                                              "the high rate (design section 2)"])


@nla("LAB-NLA-007", "Image role of declared conversion kernels: interpolation images (linear and hold, 3/1), "
     "folded images (3/2) and a decimation alias (1/2) are classified from the declared kernel; image power is "
     "kept apart from alias power; an image colliding with the wanted tone is not attributed",
     "reference lm_image_components; zone-reflection fold; seeded noise")
def nla_images() -> CaseBody:
    checks, meas, strongest = [], {}, {}
    for i, name in enumerate(("linear 3/1", "hold 3/1", "linear 3/2", "decimator 1/2", "collision 3/2")):
        y, m, fs_out, _ = converter(name)
        pl = A.plan(m.components, fs_out)
        ok = True
        for p in pl:
            for c in p.contributions:
                fa, direction, _zone = RF.zone_fold(Fr(c["frequency_hz"]), fs_out)
                ok &= fa == p.observed and (c["conjugated"] == (direction < 0) or p.kind != folding.INTERIOR)
        checks.append(exact(f"{name}: folds equal the zone-reflection reference", _s(bool(ok)), _s(True)))
        res = _identify(y, m.components, 7, i, fs=fs_out)
        rs = M.role_summary(res)
        roles = roles_by_origin(res)
        sts = {c["origin"]: ln["status"] for ln in res["lines"] for c in ln["contributions"]}
        if name in ("linear 3/1", "hold 3/1", "linear 3/2"):
            pw, bd, cnt = role_power(res, m.components, A.IMAGE, fs_out)
            ip, ib, _ = role_power(res, m.components, A.INTENDED, fs_out)
            folded = sorted(c["origin"] for ln in res["lines"] for c in ln["contributions"] if c["m"] != 0)
            checks += [exact(f"{name}: roles", _s(dict(sorted(roles.items()))),
                             _s({"image 1": A.IMAGE, "image 2": A.IMAGE, "wanted": A.INTENDED})),
                       exact(f"{name}: statuses", _s(sorted(set(sts.values()))), _s([A.MODEL_CONSISTENT])),
                       exact(f"{name}: identified alias power", res["aggregates"]["identified_alias_power"], 0.0),
                       check(f"{name}: intended power", "power", res["aggregates"]["intended_power"], ip,
                             T("abs", ib, "power", J_PROP), "wanted line of the model"),
                       check(f"{name}: identified image power", "power", rs["identified_image_power"], pw,
                             T("abs", bd, "power", J_PROP), "image lines of the model"),
                       exact(f"{name}: image lines listed as excluded by the entry point",
                             len(res["aggregates"]["excluded_lines"]), 2),
                       exact(f"{name}: folded images", _s(folded),
                             _s(["image 2"] if name.endswith("3/1") else ["image 1", "image 2"])),
                       check(f"{name}: largest line error over its C-2 bound", "", c2_ratio(res, m.components, fs_out),
                             0.0, T("abs", 1.0, "", J_C2), "reference lm_image_components")]
            img = max((ln for ln in res["lines"] if ln["role"] == A.IMAGE), key=lambda ln: ln["amplitude"])
            strongest[name] = (img["amplitude"], _d(img),
                               max(abs(c.amplitude) for c in m.components if isinstance(c, A.ImageComponent)))
        elif name == "decimator 1/2":
            checks += [exact(f"{name}: roles", _s(roles), _s({"wanted": A.ALIAS})),
                       exact(f"{name}: status", _s(sts), _s({"wanted": A.MODEL_CONSISTENT})),
                       exact(f"{name}: identified image power", rs["identified_image_power"], 0.0),
                       check(f"{name}: identified alias power", "power", res["aggregates"]["identified_alias_power"],
                             *role_power(res, m.components, A.ALIAS, fs_out)[:1],
                             T("abs", role_power(res, m.components, A.ALIAS, fs_out)[1], "power", J_PROP),
                             "model")]
        else:
            by_role = {ln["role"]: ln["status"] for ln in res["lines"]}
            checks += [exact(f"{name}: line roles and statuses", _s(dict(sorted(by_role.items()))),
                             _s({A.EDGE: A.NOT_IDENTIFIABLE, "mixed(image+intended)": A.COLLISION})),
                       exact(f"{name}: nothing is counted",
                             _s([rs["identified_image_power"], res["aggregates"]["identified_alias_power"],
                                 res["aggregates"]["intended_power"]]), _s([0.0, 0.0, 0.0]))]
        meas[name] = {"fs_out_hz": str(fs_out), "roles": roles, "image_to_signal_db": rs["image_to_signal_db"]}
        checks.append(exact(f"{name}: no judgement", _s(no_judgement(res, rs)), _s(True)))
    (al, dl, ml), (ah, dh, mh) = strongest["linear 3/1"], strongest["hold 3/1"]
    checks.append(check("strongest image: linear / hold amplitude ratio", "", al / ah, ml / mh,
                        T("abs", (ml / mh) * (dl / ml + dh / mh) * 1.01, "", "ratio of two amplitudes, each within "
                          "its C-2 bound: relative bounds add (1 % margin for the second-order term)"),
                        "ratio of the kernel spectra (reference)"))
    return CaseBody({"converters": {k: list(v) for k, v in CONVERTERS.items()}, "amplitude": SRC_AMP}, checks, {},
                    measurements=meas, notes=["Interpolation images are a characteristic of the declared kernel "
                                              "(Heritage DSP Protection Policy); the role is a declaration."])


@nla("LAB-NLA-008", "Unexplained and withheld: an unmodelled tone next to a converter's images is a "
     "black_box_anomaly, never image or alias power; without a noise reference an undetected residual alias is "
     "withheld, listed and never reported absent", "construction; gate revision 1 (LIM-101)")
def nla_unexplained_and_withheld() -> CaseBody:
    y, m, fs_out, n_out = converter("linear 3/1")
    f_spur = Fr(9001)
    spur = 1e-2 * np.cos(2 * np.pi * float(f_spur / fs_out) * np.arange(n_out) + 1.0)
    base = _identify(y, m.components, 8, 0, fs=fs_out, probes=[f_spur])
    res = _identify(y + spur, m.components, 8, 0, fs=fs_out, probes=[f_spur])
    pr = [ln for ln in res["lines"] if ln["role"] == A.PROBE][0]
    rs, rb = M.role_summary(res), M.role_summary(base)
    checks = [exact("unmodelled tone: probe status", pr["status"], A.BLACK_BOX),
              exact("unmodelled tone: probe role and contributions", _s([pr["role"], pr["contributions"]]),
                    _s([A.PROBE, []])),
              exact("unmodelled tone: identified alias power", res["aggregates"]["identified_alias_power"], 0.0),
              exact("unmodelled tone: image lines counted", _s(sorted(o for ln in rs["image_lines"]
                                                                     for o in ln["origins"])),
                    _s(["image 1", "image 2"])),
              check("unmodelled tone: identified image power is that of the two images", "power",
                    rs["identified_image_power"], rb["identified_image_power"],
                    T("abs", 2 * role_power(res, m.components, A.IMAGE, fs_out)[1], "power",
                      "two captures with the same noise draw; each within the propagated bound of the model"),
                    "capture without the tone"),
              exact("without the tone the probe is not detected", [ln for ln in base["lines"]
                                                                   if ln["role"] == A.PROBE][0]["status"],
                    A.BELOW_FLOOR)]
    mo = os_poly_model(F_NC, 8)
    yo = os_poly_device(F_NC, N, 8)
    r0 = _identify(yo, mo.components, 8, 1, reference=False)
    r1 = _identify(yo, mo.components, 8, 1)
    undetected = [ln for ln in r0["lines"] if ln["status_ungated"] == A.BELOW_FLOOR]
    excl = {e["observed_hz"] for e in r0["aggregates"]["excluded_lines"]}
    checks += [exact("no noise reference: gate condition", _s("NOISE_MODEL_UNVERIFIED" in
                                                               [c["code"] for c in r0["gate_conditions"]]), _s(True)),
               check("no noise reference: undetected residual alias lines", "", len(undetected), 1,
                     T("min", 1, "", "the 8x filter leaves harmonics 6 and 7 far below the fixture noise (model "
                                     "amplitudes recorded)"), "model"),
               exact("no noise reference: their gated status", _s(sorted({ln["status"] for ln in undetected})),
                     _s([E.WITHHELD])),
               exact("no noise reference: they carry no amplitude and no detection limit",
                     _s(all(ln["amplitude"] is None
                            and ln["claims"]["non_detection"]["detection_limit_amplitude"] is None
                            for ln in undetected)), _s(True)),
               exact("no noise reference: they are listed as excluded", _s(all(ln["observed_hz"] in excl
                                                                                for ln in undetected)), _s(True)),
               exact("with a noise reference the same lines are not detected, with a detection limit",
                     _s(sorted({ln["status"] for ln in r1["lines"]
                                if ln["observed_hz"] in {u["observed_hz"] for u in undetected}})),
                     _s([A.BELOW_FLOOR])),
               exact("no judgement and no 'absent' status", _s(no_judgement(res, rs, r0, r1)), _s(True))]
    return CaseBody({"converter": "linear 3/1", "unmodelled_tone_hz": str(f_spur), "oversampling": 8}, checks, {},
                    measurements={"model_alias_amplitudes_x8": {c.origin: abs(c.amplitude) for c in mo.components
                                                                if 2 * c.frequency > FS}})


@nla("LAB-NLA-N01", "Invalid model requests are rejected: reversed clip levels, a sample on a quantiser "
     "threshold, a non-coprime sampled model, an unknown quantiser rule, an oversampling factor of 0; a probe on a "
     "declared image line is a measurement error", "construction", kind="negative")
def nla_errors() -> CaseBody:
    def raises(fn) -> str:
        try:
            fn()
        except ValueError:
            return "ValueError"
        return "accepted"
    y, m, fs_out, _ = converter("linear 3/1")
    img = next(c for c in m.components if isinstance(c, A.ImageComponent))
    checks = [exact("reversed clip levels", raises(lambda: M.clip_curve(-0.5, 0.2)), "ValueError"),
              exact("sample on a mid-rise threshold", raises(lambda: M.sampled_static_lines(
                  M.quantiser_curve(2.0 ** -7, "mid-rise", 1.0), 1.0, 1, 4)), "ValueError"),
              exact("non-coprime sampled model", raises(lambda: M.sampled_static_lines(M.clip_curve(0.5), 1.0, 2, 8)),
                    "ValueError"),
              exact("unknown quantiser rule", raises(lambda: M.quantiser_model(0.1, "truncate", 1, 100, FS, 5)),
                    "ValueError"),
              exact("oversampling factor 0", raises(lambda: M.oversampled_model(poly_model(F_NC), 0, [1.0], FS)),
                    "ValueError"),
              expect_error("probe on a declared image line",
                           lambda: A.identify(y, fs_out, m.components, probes=[img.frequency]),
                           errors.BAD_ARGUMENT, "Stage C")]
    return CaseBody({"inputs": "invalid requests"}, checks, {})
