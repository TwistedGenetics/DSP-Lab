"""Declared oscillator device models from the independent reference library (M2.3 Stage D, revision 1).

Normative definition: docs/M2_3_STAGE_D_DESIGN.md (committed before this module). A model is a list of exact real
components (dsp_lab.analysis.folding.Component: unfolded frequency, cosine-phase complex amplitude, origin label) plus
a truncation record. Models come only from dsp_lab.reference (series.py, kernels.py); this module imports no
estimator (analysis.lines, analysis.aliasing) and no device (dsp_lab.signals). Folding, measurement and
identification are Stage A, B and C, unchanged.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Sequence

import numpy as np

from dsp_lab.analysis import folding
from dsp_lab.reference import kernels, series

MODEL_REVISION = 1
WAVEFORMS = ("saw", "square", "triangle", "pulse")


@dataclass
class DeclaredModel:
    family: str
    components: list[folding.Component]
    parameters: dict[str, Any]
    truncation: dict[str, Any]          # what the finite model omits, with its bound (C10)
    exactness: str
    revision: int = MODEL_REVISION
    notes: list[str] = field(default_factory=list)


def _coefficients(waveform: str, orders: np.ndarray, duty: Any) -> np.ndarray:
    if waveform == "saw":
        return series.saw_series(orders)
    if waveform == "square":
        return series.square_series(orders)
    if waveform == "triangle":
        return series.triangle_series(orders)
    if waveform == "pulse":
        return series.pulse_series(orders, duty)
    raise ValueError(f"unknown waveform {waveform!r}; one of {WAVEFORMS}")


def _tail(waveform: str, K: int, duty: Any) -> dict[str, Any]:
    tb = series.waveform_tail_bound(waveform, K, duty=duty) if waveform == "pulse" else \
        series.waveform_tail_bound(waveform, K)
    return {"beyond_order": tb.beyond_order, "smoothness": tb.smoothness,
            "mean_square_bound": tb.mean_square_bound, "sup_bound": tb.sup_bound, "source": tb.source}


def series_model(waveform: str, f0: Any, fs: Any, kmax: int, *, duty: Any = None) -> DeclaredModel:
    """Harmonics 1..kmax of a trivial waveform from its closed-form Fourier series (zero harmonics omitted); the
    mean (c_0) is added as a 0 Hz component when it is not zero."""
    f0q = folding.rational(f0, "fundamental")
    orders = np.arange(1, int(kmax) + 1)
    c = _coefficients(waveform, orders, duty)
    comps = [folding.component(int(k) * f0q, complex(a), f"harmonic {int(k)}") for k, a in zip(orders, c) if a != 0]
    c0 = complex(_coefficients(waveform, np.array([0]), duty)[0])
    if c0 != 0:
        comps.insert(0, folding.component(0, c0.real, "mean"))
    return DeclaredModel(waveform, comps, {"f0_hz": str(f0q), "fs_hz": str(folding.rational(fs)), "kmax": int(kmax),
                                           "duty": None if duty is None else str(Fraction(duty))},
                         _tail(waveform, int(kmax), duty), "exact (closed-form series); finite order")


def band_limited_model(waveform: str, f0: Any, fs: Any, *, duty: Any = None) -> DeclaredModel:
    """The series restricted to harmonics strictly below fs/2: the model of an additive band-limited oscillator."""
    ords = series.band_limited_orders(f0, fs)
    m = series_model(waveform, f0, fs, max(ords) if ords else 0, duty=duty)
    m.family = f"band-limited {waveform}"
    m.truncation = {"beyond_order": max(ords) if ords else 0, "bound": 0.0,
                    "source": "the device is the finite sum: nothing is omitted"}
    return m


def sync_model(ratio: Any, f0: Any, fs: Any, kmax: int) -> DeclaredModel:
    """Hard-synced rising saw (slave at ``ratio`` times the master rate) from its step-plus-ramp series."""
    f0q = folding.rational(f0, "fundamental")
    w = series.hard_sync(series.saw_waveform(), Fraction(ratio))
    orders = np.arange(0, int(kmax) + 1)
    c = series.step_ramp_series(w, orders)
    comps = [folding.component(int(k) * f0q, complex(a), f"harmonic {int(k)}")
             for k, a in zip(orders[1:], c[1:]) if abs(a) > 0]
    if abs(c[0]) > 0:
        comps.insert(0, folding.component(0, complex(c[0]).real, "mean"))
    tb = series.step_ramp_tail_bound(w, int(kmax))
    return DeclaredModel("hard-synced saw", comps, {"f0_hz": str(f0q), "ratio": str(Fraction(ratio)), "kmax": int(kmax)},
                         {"beyond_order": tb.beyond_order, "smoothness": tb.smoothness,
                          "mean_square_bound": tb.mean_square_bound, "sup_bound": tb.sup_bound, "source": tb.source},
                         "exact (step-plus-ramp series); finite order")


def _sideband_model(ss: Any, family: str, params: dict[str, Any]) -> DeclaredModel:
    comps = []
    for ln in ss.lines():
        orders = "+".join(str(o) for o in ln.orders) or "0"
        label = f"sideband {orders}" + (f" (reflected {'+'.join(str(o) for o in ln.reflected_orders)})"
                                        if ln.reflected_orders else "")
        if ln.amplitude != 0:
            comps.append(folding.component(ln.frequency_hz, complex(ln.amplitude), label))
    return DeclaredModel(family, comps, params,
                         {"omitted_amplitude_bound": ss.omitted_amplitude_bound,
                          "source": "Jacobi-Anger sidebands beyond n_max (DLMF 10.14.4 bound)"},
                         "exact (Jacobi-Anger, own Bessel J_n); finite sideband order")


def pm_model(fc: Any, fm: Any, beta: Any, *, amplitude: float = 1.0) -> DeclaredModel:
    """Phase modulation A cos(2 pi fc t + beta sin(2 pi fm t)); sidebands below 0 Hz are reflected with conjugation
    by the reference (continuous-time theory, not aliasing)."""
    ss = series.pm_sidebands(fc, fm, beta, amplitude=amplitude)
    return _sideband_model(ss, "PM", {"fc_hz": str(Fraction(fc)), "fm_hz": str(Fraction(fm)), "beta": str(beta)})


def fm_model(fc: Any, fm: Any, deviation: Any, *, amplitude: float = 1.0, modulator_phase_rad: float = 0.0
             ) -> DeclaredModel:
    """Frequency modulation with the phase integrated from t = 0 (the integration constant is part of the model)."""
    ss = series.fm_sidebands(fc, fm, deviation, amplitude=amplitude, modulator_phase_rad=modulator_phase_rad)
    return _sideband_model(ss, "FM", {"fc_hz": str(Fraction(fc)), "fm_hz": str(Fraction(fm)),
                                      "deviation_hz": str(Fraction(deviation)),
                                      "modulator_phase_rad": modulator_phase_rad})


def kernel_spectrum(kernel: str, nu: float) -> complex:
    """Continuous interpolation-kernel spectrum at nu cycles per table sample (reference/kernels.py)."""
    if kernel == "hold":
        return complex(kernels.hold_continuous_response(nu))
    if kernel == "linear":
        return complex(float(kernels.linear_continuous_response(nu)))
    raise ValueError("kernel must be 'hold' or 'linear'")


def wavetable_model(table_harmonics: dict[int, complex], table_length: int, kernel: str, f0: Any, fs: Any, *,
                    images: int = 3) -> DeclaredModel:
    """Read-out of a table holding one period with one-sided harmonic amplitudes c_k (|k| < L/2), interpolated with
    ``kernel``: harmonic j = k + m L of f0 carries c_k K(j / L) for k > 0 and conj(c_|k|) K(j / L) for k < 0
    (m >= 1 there), for image orders m = 0..images."""
    L = int(table_length)
    f0q = folding.rational(f0, "fundamental")
    if any(not (0 < k < L / 2) for k in table_harmonics):
        raise ValueError("table harmonics must satisfy 0 < k < L/2")
    comps = []
    for m in range(0, int(images) + 1):
        for k, c in sorted(table_harmonics.items()):
            for sign in (1, -1):
                j = sign * k + m * L
                if j <= 0:
                    continue
                a = (complex(c) if sign > 0 else complex(c).conjugate()) * kernel_spectrum(kernel, j / L)
                label = f"harmonic {k}" if (m == 0 and sign > 0) else f"image ({sign * k}, {m})"
                comps.append(folding.component(j * f0q, a, label))
    jmax = images * L + max(table_harmonics)
    decay = 1.0 / (math.pi * (jmax / L)) if kernel == "hold" else 1.0 / (math.pi * (jmax / L)) ** 2
    return DeclaredModel(f"wavetable ({kernel})", comps,
                         {"f0_hz": str(f0q), "table_length": L, "kernel": kernel, "images": int(images)},
                         {"beyond_image_order": int(images),
                          "per_line_amplitude_bound": decay * max(abs(complex(c)) for c in table_harmonics.values()),
                          "source": "kernel spectrum envelope 1/(pi nu) (hold) or 1/(pi nu)^2 (linear)"},
                         "exact (table harmonics times the kernel spectrum); finite image order")


def sampled_lines(period_samples: Sequence[float], periods: int) -> dict[int, complex]:
    """Exact one-sided lines of a q-periodic sampled waveform played at P periods per q samples (gcd(P, q) = 1):
    x[n] = s[(n P) mod q] with s = ``period_samples`` (the waveform at phases m/q, exactly evaluated by the
    reference). Returns {j: c_j} for the lines j fs/q, j = 0..q//2, cosine phase (c_0 and the Nyquist line real):
    the direct-sum DFT (binding reference for jump and kink waveforms, round-4 decision CQ-R4-2)."""
    s = np.asarray(period_samples, dtype=np.float64)
    q, P = s.size, int(periods)
    if math.gcd(P, q) != 1:
        raise ValueError("gcd(periods, samples per period) must be 1")
    x = s[(np.arange(q) * P) % q]
    X = np.fft.rfft(x) / q
    out = {0: complex(X[0].real, 0.0)}
    for j in range(1, q // 2 + 1):
        out[j] = complex(X[j].real, 0.0) if 2 * j == q else 2 * complex(X[j])
    return out


def sampled_model(period_samples: Sequence[float], periods: int, fs: Any, family: str) -> DeclaredModel:
    """The exact folded lines of a coherent trivial oscillator as a declared model (one component per line)."""
    fsq = folding.rational(fs, "sample rate")
    q = len(period_samples)
    lines = sampled_lines(period_samples, periods)
    comps = [folding.component(Fraction(j, q) * fsq, c, f"folded sum at line {j}") for j, c in lines.items()]
    return DeclaredModel(f"sampled {family}", comps, {"q": q, "periods": int(periods), "fs_hz": str(fsq)},
                         {"bound": 0.0, "source": "every harmonic is included: the lines are those of the exactly "
                                                  "sampled waveform"}, "exact (direct-sum DFT of exact samples)")


def alias_error_reference(period_samples: Sequence[float], periods: int, intended: dict[int, complex]) -> dict[str, float]:
    """Reference alias error of a coherent trivial oscillator: the exact sampled lines minus the intended
    band-limited lines ({line index j: c_j}); powers as in aliasing.spectral_error."""
    lines = sampled_lines(period_samples, periods)
    q = len(period_samples)
    err = intp = 0.0
    for j, c in lines.items():
        ci = intended.get(j, 0j)
        real_line = j == 0 or 2 * j == q
        scale = 1.0 if real_line else 0.5
        d = (c.real - ci.real) if real_line else (c - ci)
        err += scale * abs(d) ** 2
        intp += scale * (ci.real ** 2 if real_line else abs(ci) ** 2)
    return {"error_power": err, "intended_power": intp,
            "error_to_intended_db": 10 * math.log10(err / intp) if err > 0 and intp > 0 else -math.inf}
