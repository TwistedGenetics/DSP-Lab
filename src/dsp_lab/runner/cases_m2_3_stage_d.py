"""M2.3 Stage D lab self-validation: oscillator reference models (LAB-OSC-001 .. 007, N01).

Pinned to the candidate configuration 8.0.0 (default 4.0.0 unchanged; 8.0.0 not promoted). Design:
docs/M2_3_STAGE_D_DESIGN.md (acceptance D-1 .. D-7 analytic; statistics deferred to a pre-registered study).

Independence: devices are time-domain fixtures (dsp_lab.signals.oscillators); models come from the reference library
through dsp_lab.runner.oscillator_models; band-limited devices are additive sums whose amplitudes are closed forms
transcribed here (not taken from reference/series.py). Stage A, B and C do the folding, measurement and
identification, unchanged. Noise draws use a label-derived fixture root (not statistical evidence).

This module is imported at the end of dsp_lab.runner.cases_m2_1_ca.
"""
from __future__ import annotations

import cmath
import hashlib
import json
import math
from fractions import Fraction as Fr
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.reference import folding as RF, series
from dsp_lab.runner import aliasing_entry as E, oscillator_models as M
from dsp_lab.runner.cases import T
from dsp_lab.runner.cases_m2_1 import exact
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.signals import oscillators as O

CFG = "8.0.0"
FS = Fr(48000)
N = 8192
SIG = 1e-4
SEED_LABEL = "DSP-LAB M2.3 Stage D lab cases (deterministic fixtures, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63
Q, P = 509, 37                       # coherent fixture: f0 = (37/509) fs, 509 prime
J_EXACT = ("Device (time domain, exact rational phase) against the reference model: both are float64 evaluations of "
           "exact expressions; a record of q <= 4099 samples gives DFT rounding below 1e-13; bound 1e-12.")
J_ERR = ("Reference-based spectral error against the exact sampled lines (direct-sum DFT of exactly evaluated "
         "samples, C14 half-jump): float64 rounding of the WLS fit and the reference; bound 1e-9 relative.")


def _s(v: Any) -> str:
    return json.dumps(v)


def osc(case_id: str, title: str, provenance: str, kind: str = "analytic"):
    return case(case_id, title, area="OSC", kind=kind, dsp_ids=(), provenance=provenance, config=CFG)


def _rng(*k: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *k])


def device_lines(x: np.ndarray, q: int) -> dict[int, complex]:
    """Exact one-sided lines of a q-periodic device record (first q samples)."""
    X = np.fft.rfft(np.asarray(x[:q], dtype=np.float64)) / q
    out = {0: complex(X[0].real, 0.0)}
    for j in range(1, q // 2 + 1):
        out[j] = complex(X[j].real, 0.0) if 2 * j == q else 2 * complex(X[j])
    return out


def model_lines(m: M.DeclaredModel, q: int) -> dict[int, complex]:
    out = {}
    for ln in folding.lines(m.components, FS):
        j = ln.observed * q / FS
        if j.denominator != 1:
            raise ValueError("model line off the q grid")
        out[int(j)] = ln.amplitude
    return out


def max_line_error(x: np.ndarray, m: M.DeclaredModel, q: int) -> float:
    d, ml = device_lines(x, q), model_lines(m, q)
    return max(abs(d[j] - ml.get(j, 0j)) for j in d)


WAVES = {"saw": series.saw_waveform, "square": series.square_waveform, "triangle": series.triangle_waveform}


def waveform(kind: str, duty: Any = None):
    return series.pulse_waveform(duty) if kind == "pulse" else WAVES[kind]()


def closed_form(kind: str, k: int, duty: Fr = Fr(1, 2)) -> complex:
    """Textbook one-sided coefficients, transcribed independently of reference/series.py (cosine phase, C3)."""
    if kind == "saw":
        return 2j / (math.pi * k)
    if kind == "square":
        return -4j / (math.pi * k) if k % 2 else 0j
    if kind == "triangle":
        return 8 / (math.pi * k) ** 2 if k % 2 else 0j
    return 2j * (cmath.exp(-2j * math.pi * k * float(duty)) - 1) / (math.pi * k)       # pulse


def band_limited_device(kind: str, f0: Fr, n: int, duty: Fr = Fr(1, 2)) -> np.ndarray:
    kmax = int(math.ceil(FS / (2 * f0))) - 1
    x = O.additive(f0, FS, n, [closed_form(kind, k, duty) for k in range(1, kmax + 1)])
    return x + (float(2 * duty - 1) if kind == "pulse" else 0.0)


@osc("LAB-OSC-001", "Each oscillator device equals its reference model: coherent saw, square, pulse, triangle and "
     "hard-synced saw (exact sampled lines); PM (beta 1, 5) and FM with a non-zero integration constant "
     "(Jacobi-Anger, folded and reflected)", "reference series, step-plus-ramp, Bessel; exact device phase")
def osc_device_equals_model() -> CaseBody:
    f0 = Fr(P, Q) * FS
    checks = []
    for kind, duty in (("saw", None), ("square", None), ("triangle", None), ("pulse", Fr(1, 4)), ("pulse", Fr(1, 10))):
        kw = {"duty": duty} if duty else {}
        m = M.sampled_model(waveform(kind, duty).sample(Q), P, FS, kind)
        tag = kind + (f" (duty {duty})" if duty else "")
        checks.append(check(f"{tag}: max line error", "amplitude", max_line_error(O.naive_wave(kind, f0, FS, Q, **kw),
                                                                                m, Q), 0.0,
                            T("abs", 1e-12, "amplitude", J_EXACT), "reference PiecewiseLinear.sample, direct-sum DFT"))
    w = series.hard_sync(series.saw_waveform(), Fr(5, 2))
    checks.append(check("hard-synced saw (ratio 5/2): max line error", "amplitude",
                        max_line_error(O.synced_saw(f0, FS, Q, Fr(5, 2)), M.sampled_model(w.sample(Q), P, FS, "sync"),
                                       Q), 0.0, T("abs", 1e-12, "amplitude", J_EXACT), "reference hard_sync"))
    q = 512
    fc, fm = Fr(41, q) * FS, Fr(7, q) * FS
    for beta in (1, 5):
        checks.append(check(f"PM beta {beta}: max line error", "amplitude",
                            max_line_error(O.pm_oscillator(fc, fm, beta, FS, q), M.pm_model(fc, fm, beta), q), 0.0,
                            T("abs", 1e-12, "amplitude", J_EXACT), "reference pm_sidebands"))
    checks.append(check("FM (deviation 5 fm, modulator phase 1/8 turn): max line error", "amplitude",
                        max_line_error(O.fm_oscillator(fc, fm, 5 * fm, FS, q, modulator_phase_turns=Fr(1, 8)),
                                       M.fm_model(fc, fm, 5 * fm, modulator_phase_rad=2 * math.pi / 8), q), 0.0,
                        T("abs", 1e-12, "amplitude", J_EXACT), "reference fm_sidebands"))
    return CaseBody({"fixtures": "coherent devices", "fs": str(FS)}, checks, {})


@osc("LAB-OSC-002", "Band-limited oscillators (saw, square, triangle, pulse at duties 1/10, 1/4, 1/2): every line "
     "is intended and model_consistent, and no alias is identified", "closed-form additive devices; seeded noise")
def osc_band_limited() -> CaseBody:
    f0 = Fr(1997)
    checks = []
    for i, (kind, duty) in enumerate((("saw", None), ("square", None), ("triangle", None), ("pulse", Fr(1, 10)),
                                      ("pulse", Fr(1, 4)), ("pulse", Fr(1, 2)))):
        r = _rng(2, i)
        d = duty or Fr(1, 2)
        x = band_limited_device(kind, f0, N, d) + SIG * r.standard_normal(N)
        m = M.band_limited_model(kind, f0, FS, duty=duty)
        res = E.identify(x, FS, m.components, noise=SIG * r.standard_normal(N))
        tag = kind + (f" (duty {duty})" if duty else "")
        checks += [exact(f"{tag}: statuses", _s(sorted({l["status"] for l in res["lines"]})),
                         _s([A.MODEL_CONSISTENT])),
                   exact(f"{tag}: roles", _s(sorted({l["role"] for l in res["lines"]})), _s([A.INTENDED])),
                   exact(f"{tag}: identified alias power", res["aggregates"]["identified_alias_power"], 0.0)]
    return CaseBody({"f0": "1997", "fs": str(FS), "n": N}, checks, {})


@osc("LAB-OSC-003", "PM oscillator (beta 5) with sidebands folded at fs/2 and reflected below 0 Hz: no line "
     "contradicts the Jacobi-Anger model, every strong folded sideband is identified, and the identified alias "
     "power equals the model's", "reference pm_sidebands (own Bessel J_n); seeded noise")
def osc_pm() -> CaseBody:
    fc, fm, beta = Fr(17001), Fr(3203), 5
    r = _rng(3)
    x = O.pm_oscillator(fc, fm, beta, FS, N) + SIG * r.standard_normal(N)
    m = M.pm_model(fc, fm, beta)
    strong = [c for c in m.components if abs(c.amplitude) > 1e-2]          # weaker sidebands are below the detection limit
    res = E.identify(x, FS, strong, probes=(), noise=SIG * r.standard_normal(N))
    alias = [l for l in res["lines"] if l["role"] == A.ALIAS]
    want = sum(0.5 * abs(c.amplitude) ** 2 for c in strong if 2 * c.frequency > FS)
    checks = [exact("statuses", _s(sorted({l["status"] for l in res["lines"]})), _s([A.MODEL_CONSISTENT])),
              check("folded sidebands identified", "", len(alias), 4, T("min", 4, "", "beta 5 at fc 17 kHz, fm 3.2 "
                                                                         "kHz: at least 4 strong sidebands above fs/2"),
                    "model"),
              exact("a reflected sideband is in the model",
                    _s(any("reflected" in c.origin for c in m.components)), _s(True)),
              check("identified alias power (relative error)", "", abs(res["aggregates"]["identified_alias_power"]
                                                                          / want - 1), 0.0,
                    T("abs", 1e-3, "", "sum |c|^2/2 over folded sidebands; estimator noise about 2 |c| u per line "
                                       "(u ~ 2e-6): bound 1e-3"), "reference pm_sidebands")]
    return CaseBody({"fc": str(fc), "fm": str(fm), "beta": beta, "fs": str(FS), "n": N,
                     "note": "the weak sidebands left out of the declared model (|c| <= 1e-2) make the model check "
                             "flag unmodelled content; no non-detection claim is made in this case"}, checks, {},
                    measurements={"omitted_amplitude_bound": m.truncation["omitted_amplitude_bound"]})


@osc("LAB-OSC-004", "Wavetable oscillator (64-sample table, three harmonics): the linear read equals the kernel "
     "model within its image bound; the hold read converges to its model as images are added; the first image of "
     "the linear read is weaker than the hold read's by the factor of the kernel spectra",
     "reference kernels (hold, linear); exact device phase")
def osc_wavetable() -> CaseBody:
    L, q, p = 64, 4099, 101
    f0 = Fr(p, q) * FS
    th = {1: 1.0 + 0j, 2: 0.3j, 3: -0.2 + 0.1j}
    table = np.array([sum((c * cmath.exp(2j * math.pi * k * i / L)).real for k, c in th.items()) for i in range(L)])
    xl = O.wavetable_oscillator(table, f0, FS, q, interpolation="linear")
    xh = O.wavetable_oscillator(table, f0, FS, q, interpolation="hold")
    ml = M.wavetable_model(th, L, "linear", f0, FS, images=40)
    total = 2 * sum(abs(c) for c in th.values()) / (math.pi ** 2 * (40 - 0.5))
    eh = [max_line_error(xh, M.wavetable_model(th, L, "hold", f0, FS, images=k), q) for k in (10, 40, 160)]
    jl = (L - 1) * p % q
    j1 = min(jl, q - jl)
    dl, dh = device_lines(xl, q), device_lines(xh, q)
    ratio = abs(dl[j1]) / abs(dh[j1])
    want = abs(M.kernel_spectrum("linear", (L - 1) / L)) / abs(M.kernel_spectrum("hold", (L - 1) / L))
    checks = [check("linear read: max line error (40 images)", "amplitude", max_line_error(xl, ml, q), 0.0,
                    T("abs", total, "amplitude", "omitted images m > 40: sum of 2 |c_k| / (pi (m - 1/2))^2 <= "
                                                 "2 sum|c_k| / (pi^2 (40 - 1/2))"), "reference linear kernel"),
              exact("hold read: error decreases with 10, 40, 160 images", _s(eh[0] > eh[1] > eh[2]), _s(True)),
              check("hold read: max line error (160 images)", "amplitude", eh[2], 0.0,
                    T("abs", 6 / (math.pi * 160), "amplitude", "first omitted image amplitudes: 6 lines of at most "
                                                               "max|c_k| / (pi 160)"), "reference hold kernel"),
              check("first image (-1, 1): linear / hold amplitude ratio (relative error)", "", abs(ratio / want - 1),
                    0.0, T("abs", 0.05, "", "ratio of kernel spectra at nu = 63/64 (sinc^2 / sinc); other images on "
                                            "the same folded line contribute a few percent"), "reference kernels")]
    return CaseBody({"table_length": L, "f0": str(f0), "fs": str(FS),
                     "note": "images below fs/2 are interpolation images, not aliasing; no aliasing claim is made"},
                    checks, {})


@osc("LAB-OSC-005", "Coherent trivial oscillators (saw, square, pulse 1/4, triangle, hard-synced saw): the "
     "measured alias error power equals the exact reference; the saw's alias-to-intended ratio over three "
     "fundamentals equals the reference (frequency-dependent aliasing)", "exact sampled lines (C14); CQ-R4-2")
def osc_naive_alias() -> CaseBody:
    n = 4 * Q
    checks, curve = [], {}

    def one(kind: str, p: int, w, x: np.ndarray, coeff) -> tuple[float, float, float]:
        f0 = Fr(p, Q) * FS
        ks = [k for k in range(1, Q) if 2 * k * p < Q]
        cs = {k: complex(coeff(k)) for k in ks}
        intended = [folding.component(k * f0, c, f"harmonic {k}") for k, c in cs.items() if c != 0]
        mean = complex(coeff(0)).real
        if mean:
            intended.insert(0, folding.component(0, mean, "mean"))
        res = A.spectral_error(x, FS, f0, intended, noise=1e-9 * _rng(5, p).standard_normal(n))
        ref = M.alias_error_reference(w.sample(Q), p, {**{k * p: c for k, c in cs.items()}, **({0: mean} if mean else {})})
        return res["error_power"], ref["error_power"], res["error_to_intended_db"] - ref["error_to_intended_db"]

    f0 = Fr(P, Q) * FS
    fixtures = [("saw", series.saw_waveform(), O.naive_wave("saw", f0, FS, n), lambda k: series.saw_series([k])[0]),
                ("square", series.square_waveform(), O.naive_wave("square", f0, FS, n),
                 lambda k: series.square_series([k])[0]),
                ("pulse 1/4", series.pulse_waveform(Fr(1, 4)), O.naive_wave("pulse", f0, FS, n, duty=Fr(1, 4)),
                 lambda k: series.pulse_series([k], Fr(1, 4))[0]),
                ("triangle", series.triangle_waveform(), O.naive_wave("triangle", f0, FS, n),
                 lambda k: series.triangle_series([k])[0])]
    ws = series.hard_sync(series.saw_waveform(), Fr(5, 2))
    fixtures.append(("synced saw 5/2", ws, O.synced_saw(f0, FS, n, Fr(5, 2)),
                     lambda k: series.step_ramp_series(ws, [k])[0]))
    for name, w, x, coeff in fixtures:
        got, ref, _ = one(name, P, w, x, coeff)
        checks.append(check(f"{name}: alias error power (relative error)", "", abs(got / ref - 1), 0.0,
                            T("abs", 1e-9, "", J_ERR), "oscillator_models.alias_error_reference"))
    for p in (37, 53, 101):
        fp = Fr(p, Q) * FS
        got, ref, ddb = one("saw", p, series.saw_waveform(), O.naive_wave("saw", fp, FS, n),
                            lambda k: series.saw_series([k])[0])
        curve[str(fp)] = 10 * math.log10(got / sum(0.5 * abs(2 / (math.pi * k)) ** 2 for k in range(1, Q)
                                                   if 2 * k * p < Q))
        checks.append(check(f"saw, f0 = {p}/{Q} fs: alias-to-intended ratio against the reference", "dB", abs(ddb),
                            0.0, T("abs", 1e-6, "dB", "ratio of two powers each within 1e-9 relative"),
                            "reference"))
    return CaseBody({"q": Q, "fs": str(FS), "n": n}, checks, {},
                    measurements={"saw_alias_to_intended_db_by_f0": curve})


@osc("LAB-OSC-006", "Harmonic collision identification: for each fixture fundamental the Stage A collision "
     "structure equals an independent grouping by zone-reflection fold", "reference.folding.zone_fold")
def osc_collisions() -> CaseBody:
    checks = []
    for f0, kmax in ((Fr(1997), 40), (Fr(2000), 40), (Fr(P, Q) * FS, 600), (Fr(48000, 49), 120)):
        hc = folding.harmonic_collisions(f0, FS, kmax)
        groups: dict[Fr, list[int]] = {}
        for k in range(1, kmax + 1):
            groups.setdefault(RF.zone_fold(k * f0, FS)[0], []).append(k)
        ref = sorted((a, b) for ks in groups.values() for i, a in enumerate(ks) for b in ks[i + 1:])
        checks += [exact(f"f0 {f0}: coincident pairs", _s(hc["coincident"] == ref), _s(True)),
                   exact(f"f0 {f0}: closed-form rule agrees", _s(hc["rule_coincident"] == ref), _s(True))]
    checks.append(exact("f0 1997 Hz, 40 harmonics: no collision", len(folding.harmonic_collisions(Fr(1997), FS,
                                                                                                    40)["coincident"]), 0))
    return CaseBody({"fs": str(FS)}, checks, {})


@osc("LAB-OSC-007", "Reference convergence: the folded partial sums of the saw series approach the exact sampled "
     "lines within the bound 2 / (pi q (M - 1/2)) for M = 10, 100, 1000 complete fold pairs",
     "closed-form series against the direct-sum DFT of exact samples")
def osc_convergence() -> CaseBody:
    exact_lines = M.sampled_lines(series.saw_waveform().sample(Q), P)
    pinv = pow(P, -1, Q)
    checks, errs = [], []
    for Mp in (10, 100, 1000):
        K = Mp * Q + Q // 2
        k = np.arange(1, K + 1)
        c = 2j / (np.pi * k)
        idx = (k * P) % Q
        refl = idx > Q // 2
        line = np.where(refl, Q - idx, idx)
        acc = np.zeros(Q // 2 + 1, dtype=complex)
        np.add.at(acc, line, np.where(refl, np.conj(c), c))
        err = max(abs(acc[j] - exact_lines[j]) for j in range(1, Q // 2 + 1))
        errs.append(err)
        checks.append(check(f"M = {Mp}: max folded partial-sum error", "amplitude", err, 0.0,
                            T("abs", 2 / (math.pi * Q * (Mp - 0.5)), "amplitude",
                              "pairs k = m q +/- j contribute -4 j / (pi (m^2 q^2 - j^2)); tail over m > M bounded by "
                              "2 / (pi q (M - 1/2)) for j <= q/2"), "direct-sum DFT of exact samples"))
    del pinv
    return CaseBody({"q": Q, "P": P}, checks, {}, measurements={"errors": errs})


@osc("LAB-OSC-N01", "Invalid model requests are rejected: unknown waveform, wavetable harmonic beyond L/2, "
     "non-coprime sampled model, unknown kernel", "construction", kind="negative")
def osc_errors() -> CaseBody:
    def raises(fn) -> str:
        try:
            fn()
        except ValueError:
            return "ValueError"
        return "accepted"
    checks = [exact("unknown waveform", raises(lambda: M.series_model("sine", 100, FS, 3)), "ValueError"),
              exact("table harmonic beyond L/2", raises(lambda: M.wavetable_model({40: 1.0}, 64, "linear", 100, FS)),
                    "ValueError"),
              exact("non-coprime sampled model", raises(lambda: M.sampled_lines([0.0] * 8, 2)), "ValueError"),
              exact("unknown kernel", raises(lambda: M.kernel_spectrum("cubic", 0.5)), "ValueError"),
              expect_error("identify with an empty model", lambda: A.identify(np.zeros(N), FS, []),
                           errors.BAD_ARGUMENT, "Stage C")]
    return CaseBody({"inputs": "defective"}, checks, {})
