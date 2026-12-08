"""Declared models of nonlinear, quantising and rate-converting devices from the independent reference library
(M2.3 Stage E, revision 1).

Normative definition: docs/M2_3_STAGE_E_DESIGN.md (committed before this module). A model is a list of exact real
components (dsp_lab.analysis.folding.Component: unfolded frequency, cosine-phase complex amplitude, origin label)
plus a truncation record, as in Stage D (dsp_lab.runner.oscillator_models.DeclaredModel). Models come only from
dsp_lab.reference (nonlinear.py, kernels.py, folding.py). This module imports no estimator (analysis.lines) and no
device (dsp_lab.signals); from analysis.aliasing it uses only the declared-image component type and the role and
status names. Folding, measurement, identification and the line-claim gate are Stages A, B and C, unchanged.

It characterises; it never judges. Clipping harmonics, quantisation lines, residual aliases and interpolation images
are predicted as characteristics of the declared device (Heritage DSP Protection Policy).
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Callable, Sequence

import numpy as np

from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.reference import folding as RF, kernels, nonlinear as NL
from dsp_lab.runner.oscillator_models import DeclaredModel

MODEL_REVISION = 1
THRESHOLD_GUARD = 1e-9               # pre-registration rule R2-2(n): no sample closer than this to a threshold
REFERENCE_LIMITED = "reference_limited"
Curve = Callable[[np.ndarray], np.ndarray]


# ---------------------------------------------------------------------------------------------- series models

def _harmonic_components(b: Sequence[Any], f0: Fraction, phase_rad: float) -> list[folding.Component]:
    c = NL.complex_amplitudes(b, phase_rad)
    comps = [folding.component(k * f0, c[k], f"harmonic {k}") for k in range(1, len(c)) if c[k] != 0]
    if c[0] != 0:
        comps.insert(0, folding.component(0, c[0].real, "mean"))
    return comps


def _drive(f0: Any, fs: Any, amplitude: Any, phase_rad: float) -> tuple[Fraction, dict[str, Any]]:
    f0q = folding.rational(f0, "fundamental")
    fsq = folding.rational(fs, "sample rate")
    if f0q <= 0 or fsq <= 0:
        raise ValueError("fundamental and sample rate must be positive")
    return f0q, {"f0_hz": str(f0q), "fs_hz": str(fsq), "amplitude": str(amplitude), "phase_rad": float(phase_rad)}


def polynomial_model(coefficients: Sequence[Any], amplitude: Any, f0: Any, fs: Any, *, phase_rad: float = 0.0
                     ) -> DeclaredModel:
    """Memoryless polynomial waveshaper g(x) = sum a_n x^n driven by A cos(2 pi f0 t + phi): harmonics 0..D by the
    exact Chebyshev expansion. Finite: nothing is omitted."""
    f0q, par = _drive(f0, fs, amplitude, phase_rad)
    b = NL.chebyshev_cosine_coefficients(coefficients, amplitude)
    return DeclaredModel("polynomial waveshaper", _harmonic_components(b, f0q, phase_rad),
                         {**par, "coefficients": [str(v) for v in coefficients]},
                         {"beyond_order": len(b) - 1, "bound": 0.0,
                          "source": "orders above the degree are exactly zero"}, "exact (rational Chebyshev expansion)",
                         revision=MODEL_REVISION)


def clip_model(amplitude: Any, c_plus: float, c_minus: float | None, f0: Any, fs: Any, kmax: int, *,
               phase_rad: float = 0.0) -> DeclaredModel:
    """Hard clip min(max(x, -c_minus), c_plus) (c_minus None: symmetric) from its closed-form series, orders
    0..kmax, with the certified kink-class tail record."""
    f0q, par = _drive(f0, fs, amplitude, phase_rad)
    cm = float(c_plus) if c_minus is None else float(c_minus)
    K = int(kmax)
    b = NL.clip_cosine_coefficients(amplitude, c_plus, cm, K)
    V = NL.clip_derivative_variation(amplitude, c_plus, cm)
    return DeclaredModel("hard clip", _harmonic_components(b, f0q, phase_rad),
                         {**par, "c_plus": float(c_plus), "c_minus": cm, "kmax": K},
                         {"beyond_order": K, "smoothness": "kink", "derivative_variation": V,
                          "per_line_bound_next": NL.coefficient_decay_bound(V, K + 1, "kink"),
                          "folded_tail_bound": V / (math.pi * K) * (1.0 + 1e-12),
                          "source": "|b_k| <= V/(pi k^2) (reference coefficient_decay_bound); sum over k > K of "
                                    "1/k^2 < 1/K, so all omitted lines folded onto one observed line sum to at "
                                    "most V/(pi K)"},
                         "exact (closed-form series); finite order with a certified tail bound",
                         revision=MODEL_REVISION)


def quantiser_model(step: float, rule: str, amplitude: Any, f0: Any, fs: Any, kmax: int, *, phase_rad: float = 0.0
                    ) -> DeclaredModel:
    """Uniform quantiser ('mid-tread' or 'mid-rise') from the staircase closed form, orders 0..kmax. The jump-class
    bound V/(pi k) is not summable: against a sampled record this series is reference_limited (cross-check only;
    the binding model of a coherent capture is sampled_static_model)."""
    f0q, par = _drive(f0, fs, amplitude, phase_rad)
    th, lv = NL.uniform_quantiser_staircase(step, amplitude, rule)
    K = int(kmax)
    b = NL.staircase_cosine_coefficients(th, lv, amplitude, K)
    V = NL.staircase_variation(th, lv, amplitude)
    return DeclaredModel(f"quantiser ({rule})", _harmonic_components(b, f0q, phase_rad),
                         {**par, "step": float(step), "rule": rule, "kmax": K, "thresholds_in_range": len(th)},
                         {"beyond_order": K, "smoothness": "jump", "variation": V,
                          "per_line_bound_next": NL.coefficient_decay_bound(V, K + 1, "jump"),
                          "folded_tail_bound": None, "status": REFERENCE_LIMITED,
                          "source": "|b_k| <= V/(pi k) is not summable: no bound on the folded tail"},
                         "exact (closed-form series); finite order; reference_limited against sampled lines",
                         revision=MODEL_REVISION,
                         notes=["quantisation lines are a characteristic of the declared quantiser (Heritage DSP "
                                "Protection Policy); the model predicts them and judges nothing"])


def adaa1_polynomial_model(coefficients: Sequence[Any], amplitude: Any, f0: Any, fs: Any, *, phase_rad: float = 0.0
                           ) -> DeclaredModel:
    """First-order ADAA of a polynomial waveshaper: exact lines 0..D at nu = f0/fs (level change and half-sample
    delay of every harmonic included). The lines above fs/2 are the predicted residual alias."""
    f0q, par = _drive(f0, fs, amplitude, phase_rad)
    c = NL.adaa1_polynomial_lines(coefficients, amplitude, f0q / folding.rational(fs, "sample rate"), phase_rad)
    comps = [folding.component(k * f0q, c[k], f"harmonic {k}") for k in range(1, len(c)) if c[k] != 0]
    if c[0] != 0:
        comps.insert(0, folding.component(0, c[0].real, "mean"))
    return DeclaredModel("ADAA1 polynomial waveshaper", comps, {**par, "coefficients": [str(v) for v in coefficients]},
                         {"beyond_order": len(c) - 1, "bound": 0.0,
                          "source": "the ADAA1 kernel adds no order above the degree"},
                         "exact (rational kernel; cos and sin of exactly reduced arguments)", revision=MODEL_REVISION)


def oversampled_model(base: DeclaredModel, L: int, taps: Sequence[float], fs: Any, *, j0: int = 0) -> DeclaredModel:
    """A memoryless stage run at L fs and decimated by L through the declared FIR (taps on high-rate indices
    j0..j0+len-1): every component of ``base`` at frequency g is multiplied by H(g / (L fs)), the direct-sum response
    of the taps (reference fir_response). The tone is assumed to exist at the high rate (no interpolation filter)."""
    L = int(L)
    if L < 1:
        raise ValueError("L must be >= 1")
    fsq = folding.rational(fs, "sample rate")
    h = np.asarray(taps, dtype=np.float64)
    nus = [c.frequency / (L * fsq) for c in base.components]
    H = kernels.fir_response(h, nus, int(j0)) if nus else np.zeros(0, dtype=complex)
    comps = []
    for c, Hk in zip(base.components, H):
        a = complex(c.amplitude) * complex(Hk)
        comps.append(folding.component(c.frequency, a.real if c.frequency == 0 else a, c.origin))
    G = float(np.sum(np.abs(h)))
    tr = dict(base.truncation)
    for key in ("per_line_bound_next", "folded_tail_bound", "bound"):
        if tr.get(key) is not None:
            tr[key] = tr[key] * G
    tr["filter_gain_bound"] = G
    tr["source"] = str(tr.get("source", "")) + "; times sum|h| (|H| <= sum|h|)"
    return DeclaredModel(f"oversampled x{L}: {base.family}", comps,
                         {**base.parameters, "L": L, "taps": int(h.size), "j0": int(j0)}, tr,
                         f"{base.exactness}; times an exact finite sum (FIR response)", revision=MODEL_REVISION,
                         notes=list(base.notes) + ["interpolation filter not modelled: the tone is declared at the "
                                                   "high rate"])


# ---------------------------------------------------------------------------------- exactly sampled models

def polynomial_curve(coefficients: Sequence[float]) -> Curve:
    a = [float(v) for v in coefficients]
    return lambda x: sum(v * np.asarray(x, dtype=np.float64) ** n for n, v in enumerate(a))


def clip_curve(c_plus: float, c_minus: float | None = None) -> Curve:
    cp = float(c_plus)
    cm = cp if c_minus is None else float(c_minus)
    if -cm > cp:
        raise ValueError("the lower clip level -c_minus must not exceed the upper level c_plus")
    return lambda x: np.clip(np.asarray(x, dtype=np.float64), -cm, cp)


def staircase_curve(thresholds: Sequence[float], levels: Sequence[float]) -> Curve:
    """The declared staircase S (levels[i] between thresholds[i-1] and thresholds[i]) by a search over the
    thresholds. A sample closer than THRESHOLD_GUARD to a threshold is refused: the model does not define the
    value there once the drive is rounded (R2-2(n))."""
    th = np.asarray(thresholds, dtype=np.float64)
    lv = np.asarray(levels, dtype=np.float64)
    if lv.size != th.size + 1 or np.any(np.diff(th) <= 0):
        raise ValueError("levels must have one more entry than strictly increasing thresholds")

    def curve(x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=np.float64)
        if th.size and float(np.min(np.abs(x[:, None] - th[None, :]))) < THRESHOLD_GUARD:
            raise ValueError(f"a sample lies within {THRESHOLD_GUARD:g} of a quantiser threshold: the sampled "
                             "model is not defined there (choose another phase or amplitude)")
        return lv[np.searchsorted(th, x)]
    return curve


def quantiser_curve(step: float, rule: str, amplitude: Any) -> Curve:
    return staircase_curve(*NL.uniform_quantiser_staircase(step, amplitude, rule))


def sampled_static_lines(curve: Curve, amplitude: float, periods: int, q: int, *, phase_rad: float = 0.0
                         ) -> dict[int, complex]:
    """Exact one-sided lines {j: c_j} (j = 0..q//2, lines j fs/q, cosine phase) of the q-periodic sampled output
    g(A cos(2 pi P n / q + phi)): reference samples of the drive with exact integer phase reduction, the declared
    curve, and the direct-sum line reference (no FFT). Binding reference for kink and jump curves (CQ-R4-2)."""
    P, q = int(periods), int(q)
    if q < 2 or P < 1 or math.gcd(P, q) != 1:
        raise ValueError("gcd(periods, samples per period) must be 1, with q >= 2 and periods >= 1")
    a = complex(float(amplitude) * math.cos(phase_rad), float(amplitude) * math.sin(phase_rad))
    y = np.asarray(curve(RF.sampled([(Fraction(P, q), a)], 1, q)), dtype=np.float64)
    return {j: RF.dft_line(y, Fraction(j, q), 1) for j in range(q // 2 + 1)}


def sampled_static_model(curve: Curve, amplitude: float, periods: int, q: int, fs: Any, family: str, *,
                         phase_rad: float = 0.0) -> DeclaredModel:
    fsq = folding.rational(fs, "sample rate")
    lines = sampled_static_lines(curve, amplitude, periods, q, phase_rad=phase_rad)
    comps = [folding.component(Fraction(j, q) * fsq, c.real if (j == 0 or 2 * j == q) else c,
                               f"folded sum at line {j}") for j, c in lines.items()]
    return DeclaredModel(f"sampled {family}", comps, {"q": int(q), "periods": int(periods), "fs_hz": str(fsq),
                                                     "amplitude": float(amplitude), "phase_rad": float(phase_rad)},
                         {"bound": 0.0, "source": "every harmonic is included: the lines are those of the exactly "
                                                  "sampled output"}, f"exact ({RF.EXACTNESS_DFT})",
                         revision=MODEL_REVISION)


def error_reference(lines: dict[int, complex], intended: dict[int, complex], q: int) -> dict[str, float]:
    """Reference spectral error of a coherent capture: exact sampled lines minus the declared intended lines
    ({line index j: c_j}); powers as in aliasing.spectral_error (|.|^2/2 in the interior, squared value at 0 Hz and
    fs/2)."""
    err = intp = 0.0
    for j, c in lines.items():
        ci = complex(intended.get(j, 0j))
        real_line = j == 0 or 2 * j == q
        scale = 1.0 if real_line else 0.5
        d = (c.real - ci.real) if real_line else (c - ci)
        err += scale * abs(d) ** 2
        intp += scale * (ci.real ** 2 if real_line else abs(ci) ** 2)
    return {"error_power": err, "intended_power": intp,
            "error_to_intended_db": 10 * math.log10(err / intp) if err > 0 and intp > 0 else -math.inf}


# ------------------------------------------------------------------------------------------------ image role

def src_image_model(f: Any, fs_in: Any, L: int, M: int, taps: Sequence[float], *, j0: int = 0,
                    amplitude: float = 1.0, phase_rad: float = 0.0) -> DeclaredModel:
    """Output of the declared polyphase L/M converter (prototype taps at L fs_in on indices j0..j0+len-1) for the
    input tone A cos(2 pi f t + phi): component 0 (the converted tone, origin 'wanted') is a plain component;
    components i = 1..L-1 at f + i fs_in are declared images (aliasing.ImageComponent, origin 'image i').
    Observed at fs_out = L fs_in / M (parameters['fs_out_hz']); time origin at input sample 0 (C15)."""
    s = kernels.lm_image_components(f, fs_in, L, M, taps, j0=j0, amplitude=amplitude, phase_rad=phase_rad)
    comps: list[folding.Component] = []
    for c in s.components:
        a = complex(c.amplitude)
        if a == 0:
            continue
        if c.index == 0:
            comps.append(folding.component(c.frequency_hz, a.real if c.frequency_hz == 0 else a, "wanted"))
        else:
            comps.append(A.ImageComponent(c.frequency_hz, a, f"image {c.index}"))
    return DeclaredModel(f"polyphase converter {s.L}/{s.M}", comps,
                         {"f_hz": str(s.input_frequency_hz), "fs_in_hz": str(s.fs_in_hz),
                          "fs_out_hz": str(s.fs_out_hz), "L": s.L, "M": s.M, "taps": len(taps), "j0": int(j0),
                          "amplitude": float(amplitude), "phase_rad": float(phase_rad)},
                         {"bound": 0.0, "source": "the L components are the whole high-rate output of the declared "
                                                  "kernel for one tone"},
                         "exact (rational frequencies; direct-sum kernel response)", revision=MODEL_REVISION,
                         notes=["images are a characteristic of the declared kernel; the role is a declaration, "
                                "not a measurement"])


def mark_images(components: Sequence[folding.Component],
                predicate: Callable[[str], bool] = lambda origin: origin.startswith("image")
                ) -> list[folding.Component]:
    """Re-declare as images the components whose origin label satisfies ``predicate`` (default: labels starting
    with 'image', the Stage D wavetable convention). The input list is not modified."""
    return [A.ImageComponent(c.frequency, c.amplitude, c.origin)
            if (predicate(c.origin) and not isinstance(c, A.ImageComponent)) else c for c in components]


def role_summary(result: dict[str, Any]) -> dict[str, Any]:
    """Image aggregate of a gated identification (aliasing_entry.identify result), which the entry point does not
    compute: identified image power = sum |c|^2/2 over lines whose contributions are all declared images, whose
    gated status is model_consistent and whose amplitude claim is permitted. Other image lines are listed, never
    counted and never treated as absent. Probe lines (no contribution) are never image or alias."""
    power, counted, excluded = 0.0, [], []
    for ln in result["lines"]:
        roles = {c["role"] for c in ln["contributions"]}
        if roles != {A.IMAGE}:
            continue
        if ln["status"] == A.MODEL_CONSISTENT and ln["amplitude"] is not None:
            a = float(ln["amplitude"])
            power += 0.5 * a * a if ln["kind"] == folding.INTERIOR else a * a
            counted.append({"observed_hz": ln["observed_hz"], "amplitude": a,
                            "origins": [c["origin"] for c in ln["contributions"]],
                            "folded": [c["m"] != 0 for c in ln["contributions"]]})
        else:
            excluded.append({"observed_hz": ln["observed_hz"], "status": ln["status"],
                             "why": "image line not counted (claim withheld, not detected, collision or "
                                    "inconsistent); never treated as absent"})
    ag = result["aggregates"]
    return {"identified_image_power": power, "image_lines": counted, "excluded_image_lines": excluded,
            "identified_alias_power": ag["identified_alias_power"], "intended_power": ag["intended_power"],
            "image_to_signal_db": (10 * math.log10(power / ag["intended_power"])
                                   if power > 0 and ag["intended_power"] > 0 else None),
            "rule": "image power is kept apart from alias power; an unexplained line is neither; withheld is "
                    "never absence; no verdict"}
