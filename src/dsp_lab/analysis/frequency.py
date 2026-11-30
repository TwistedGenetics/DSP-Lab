"""Frequency and pitch measurement (DSP-012).

Method (revision 1):
1. Coarse estimate: mean-removed, 4-term Blackman-Harris amplitude spectrum;
   largest bin in the search band; parabolic interpolation of the log
   magnitude over the peak bin and its neighbours.
2. Gate: the tone fitted at the coarse frequency must carry at least
   ``min_power_fraction`` of the AC power, otherwise NO_FUNDAMENTAL (ERROR).
3. Refinement: weighted least-squares sinusoid fit by variable projection.
   For a trial frequency f the model c0 + sum_k a_k cos(k theta) + b_k sin(k theta),
   theta = 2 pi f n / Fs, is solved linearly with sample weights w[n]; the
   weighted residual sum of squares is minimised over f with bounded Brent
   search within +/-0.5 FFT bin of the coarse estimate.
   * weighting="hann" (default): periodic Hann weights. Leakage from other
     components decays ~18 dB/octave instead of ~6 dB/octave, so harmonics
     and other tones do not bias the estimate (see development finding F1 in
     docs/reports/M1_COMPLETION_REPORT.md). Costs some efficiency in white
     noise (variance inflation, quantified in LAB-FRQ-004).
   * weighting="none": classical unweighted four-parameter sine fit (IEEE Std
     1057 style), the maximum-likelihood estimator for one tone in white
     Gaussian noise, but biased by strong harmonics/interferers (rectangular
     leakage).

Scope: frequency of the dominant sinusoidal component. This is not a
perceptual pitch tracker (no missing-fundamental or polyphonic handling).
Cents = 1200 * log2(f / f_ref).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field
from typing import Any

import numpy as np
import scipy.linalg
import scipy.optimize

from dsp_lab import errors
from dsp_lab.analysis.spectrum import amplitude_spectrum
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "frequency.weighted-vp-sine-fit"
METHOD_REVISION = 1
WEIGHTINGS = ("hann", "none")

MIN_SAMPLES = 64
COARSE_WINDOW = "blackman-harris-4"
COARSE_GUARD_BINS = 4  # BH4 main-lobe half width; DC lobe is excluded below this
DEFAULT_MIN_POWER_FRACTION = 0.1

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def _phase_cycles(n: int, f: float, fs: float) -> np.ndarray:
    """f*n/fs reduced to [0, 1) cycles."""
    c = (f / fs) * np.arange(n, dtype=np.float64)
    return c - np.floor(c)


def harmonic_design_matrix(n: int, f: float, fs: float, n_harmonics: int) -> np.ndarray:
    """Columns: [1, cos(theta), sin(theta), cos(2 theta), sin(2 theta), ...]."""
    base = (f / fs) * np.arange(n, dtype=np.float64)
    cols = [np.ones(n)]
    for k in range(1, n_harmonics + 1):
        c = k * base
        theta = 2.0 * np.pi * (c - np.floor(c))
        cols.append(np.cos(theta))
        cols.append(np.sin(theta))
    return np.column_stack(cols)


def fit_weights(weighting: str, n: int) -> np.ndarray | None:
    """Sample weights for the least-squares fit (None = unweighted)."""
    if weighting == "none":
        return None
    if weighting == "hann":
        k = np.arange(n, dtype=np.int64)
        return 0.5 - 0.5 * np.cos(2.0 * np.pi * k.astype(np.float64) / n)
    raise MeasurementError(errors.BAD_ARGUMENT, f"unknown weighting {weighting!r}; choose from {WEIGHTINGS}")


def _lstsq(A: np.ndarray, x: np.ndarray, weights: np.ndarray | None) -> tuple[np.ndarray, np.ndarray, float]:
    """Returns (coefficients, unweighted residual x - A c, weighted RSS)."""
    if weights is None:
        coef, _, _, _ = scipy.linalg.lstsq(A, x, lapack_driver="gelsy", check_finite=False)
        resid = x - A @ coef
        return coef, resid, float(resid @ resid)
    sw = np.sqrt(weights)
    coef, _, _, _ = scipy.linalg.lstsq(A * sw[:, None], x * sw, lapack_driver="gelsy", check_finite=False)
    resid = x - A @ coef
    return coef, resid, float(np.sum(weights * resid * resid))


@dataclass(frozen=True)
class HarmonicFit:
    f0_hz: float
    dc: float
    amplitudes: tuple[float, ...]   # peak amplitude of harmonic k = 1..K
    phases_rad: tuple[float, ...]   # sine-phase convention: A sin(k theta + phi)
    residual_rms: float
    n_harmonics: int


def fit_at_frequency(x: np.ndarray, fs: float, f0: float, n_harmonics: int,
                     weights: np.ndarray | None = None) -> tuple[HarmonicFit, np.ndarray, np.ndarray]:
    """(Weighted) linear LS fit of DC + K harmonics at a fixed fundamental.
    Returns (fit, coef, unweighted residual)."""
    A = harmonic_design_matrix(x.size, f0, fs, n_harmonics)
    coef, resid, _ = _lstsq(A, x, weights)
    a = coef[1::2]
    b = coef[2::2]
    amps = tuple(float(v) for v in np.hypot(a, b))
    phases = tuple(float(v) for v in np.arctan2(a, b))
    fit = HarmonicFit(
        f0_hz=float(f0),
        dc=float(coef[0]),
        amplitudes=amps,
        phases_rad=phases,
        residual_rms=float(np.sqrt(np.mean(resid * resid))),
        n_harmonics=int(n_harmonics),
    )
    return fit, coef, resid


def coarse_frequency(x: np.ndarray, fs: float, f_min: float | None = None, f_max: float | None = None) -> tuple[float, float]:
    """Interpolated BH4 FFT peak. Returns (frequency_hz, bin_width_hz)."""
    spec = amplitude_spectrum(x - np.mean(x), fs, COARSE_WINDOW)
    df = spec.bin_width_hz
    lo = COARSE_GUARD_BINS * df if f_min is None else max(f_min, COARSE_GUARD_BINS * df)
    hi = fs / 2.0 if f_max is None else min(f_max, fs / 2.0)
    f = spec.frequencies_hz
    idx = np.flatnonzero((f >= lo) & (f <= hi))
    if idx.size == 0:
        raise MeasurementError(errors.OUT_OF_BAND, f"search band [{lo:.6g}, {hi:.6g}] Hz contains no usable FFT bins",
                               f_min=lo, f_max=hi, bin_width_hz=df)
    mags = spec.values
    k = int(idx[np.argmax(mags[idx])])
    if mags[k] <= 0.0:
        raise MeasurementError(errors.NO_FUNDAMENTAL, "spectrum is zero in the search band (silence?)")
    if 0 < k < mags.size - 1 and mags[k - 1] > 0 and mags[k + 1] > 0:
        al, be, ga = np.log(mags[k - 1]), np.log(mags[k]), np.log(mags[k + 1])
        denom = al - 2.0 * be + ga
        delta = 0.5 * (al - ga) / denom if denom != 0 else 0.0
        delta = float(np.clip(delta, -0.5, 0.5))
    else:
        delta = 0.0
    return (k + delta) * df, df


@dataclass(frozen=True)
class FrequencyResult:
    frequency_hz: float
    amplitude: float
    phase_rad: float
    dc: float
    coarse_frequency_hz: float
    residual_rms: float
    fit_snr_db: float | None
    power_fraction: float
    search_iterations: int
    harmonics_in_model: int
    weighting: str
    sample_rate: float
    samples: int
    method: str = METHOD_ID
    method_revision: int = METHOD_REVISION
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def estimate_frequency(
    x: Any,
    fs: float,
    *,
    f_min: float | None = None,
    f_max: float | None = None,
    f0_hint: float | None = None,
    min_power_fraction: float = DEFAULT_MIN_POWER_FRACTION,
    refine: bool = True,
    n_harmonics: int = 1,
    weighting: str = "hann",
) -> FrequencyResult:
    """Frequency of the dominant sinusoid. Raises MeasurementError (-> ERROR)
    for silence, noise-only or out-of-band input.

    ``n_harmonics`` > 1 fits the fundamental jointly with its harmonics
    (needed for unweighted fits of harmonic-rich tones; optional with Hann
    weighting). ``weighting`` selects the least-squares sample weights."""
    fs = require_sample_rate(fs)
    a = as_mono_float64(x, min_length=MIN_SAMPLES)
    n = a.size
    if f0_hint is not None:
        if not (math.isfinite(f0_hint) and 0 < f0_hint < fs / 2):
            raise MeasurementError(errors.BAD_ARGUMENT, f"f0_hint must be in (0, Fs/2), got {f0_hint!r}")
        span = max(COARSE_GUARD_BINS * fs / n, f0_hint * (2 ** (100 / 1200) - 1))
        f_min = max(f_min or 0.0, f0_hint - span)
        f_max = min(f_max or fs / 2, f0_hint + span)
    f_c, df = coarse_frequency(a, fs, f_min, f_max)
    if not (isinstance(n_harmonics, int) and n_harmonics >= 1):
        raise MeasurementError(errors.BAD_ARGUMENT, f"n_harmonics must be an integer >= 1, got {n_harmonics!r}")
    # Only harmonics that stay below Nyquist for every trial frequency.
    k_max = max(1, int(math.floor((fs / 2.0 - 1e-9) / (f_c + 0.5 * df))))
    n_harm = min(n_harmonics, k_max)

    w = fit_weights(weighting, n)
    ac = a - np.mean(a)
    ac_power = float(np.mean(ac * ac))

    def power_fraction(f: float) -> float:
        fit_f, _, _ = fit_at_frequency(a, fs, f, 1, w)
        return (fit_f.amplitudes[0] ** 2 / 2.0) / ac_power if ac_power > 0 else 0.0

    # Gate before refinement: is there a tone at all?
    fraction_coarse = power_fraction(f_c)
    if ac_power == 0.0 or fraction_coarse < min_power_fraction:
        raise MeasurementError(
            errors.NO_FUNDAMENTAL,
            f"strongest spectral component carries {fraction_coarse:.3g} of AC power (< {min_power_fraction}); "
            "no reliable tone",
            power_fraction=fraction_coarse,
        )

    iterations = 0
    f_est = f_c
    if refine:
        def wrss(u: float) -> float:
            A = harmonic_design_matrix(n, f_c + u * df, fs, n_harm)
            return _lstsq(A, a, w)[2]

        res = scipy.optimize.minimize_scalar(
            wrss, bounds=(-0.5, 0.5), method="bounded", options={"xatol": 1e-10, "maxiter": 200}
        )
        if not res.success:
            raise MeasurementError(errors.REFINEMENT_FAILED, f"frequency refinement did not converge: {res.message}")
        iterations = int(res.nfev)
        f_est = f_c + float(res.x) * df
        if abs(float(res.x)) > 0.499:
            raise MeasurementError(
                errors.REFINEMENT_FAILED,
                "refined frequency hit the +/-0.5 bin search bound; estimate is not reliable",
                coarse_hz=f_c, refined_hz=f_est,
            )
    fit, _, resid = fit_at_frequency(a, fs, f_est, n_harm, w)
    tone_power = fit.amplitudes[0] ** 2 / 2.0
    fraction = tone_power / ac_power
    if fraction < min_power_fraction:
        raise MeasurementError(
            errors.NO_FUNDAMENTAL,
            f"fitted tone carries {fraction:.3g} of AC power (< {min_power_fraction}); no reliable frequency",
            power_fraction=fraction,
        )
    resid_ms = float(np.mean(resid * resid))
    snr = None if resid_ms == 0.0 else 10.0 * math.log10(tone_power / resid_ms)
    return FrequencyResult(
        frequency_hz=float(f_est),
        amplitude=fit.amplitudes[0],
        phase_rad=fit.phases_rad[0],
        dc=fit.dc,
        coarse_frequency_hz=float(f_c),
        residual_rms=fit.residual_rms,
        fit_snr_db=snr,
        power_fraction=float(fraction),
        search_iterations=iterations,
        harmonics_in_model=n_harm,
        weighting=weighting,
        sample_rate=fs,
        samples=n,
    )


def cents(f: float, f_ref: float) -> float:
    if not (math.isfinite(f) and math.isfinite(f_ref) and f > 0 and f_ref > 0):
        raise MeasurementError(errors.BAD_ARGUMENT, f"cents requires positive finite frequencies, got {f!r}, {f_ref!r}")
    return 1200.0 * math.log2(f / f_ref)


@dataclass(frozen=True)
class PitchResult:
    frequency_hz: float
    midi_note: int
    note_name: str
    nearest_note_hz: float
    cents_from_nearest: float
    a4_hz: float


def nearest_note(f: float, a4_hz: float = 440.0) -> PitchResult:
    """12-TET nearest note (MIDI 69 = A4 = a4_hz) and signed cents offset."""
    c_a4 = cents(f, a4_hz)
    midi = int(round(69 + c_a4 / 100.0))
    ref = a4_hz * 2.0 ** ((midi - 69) / 12.0)
    name = f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"
    return PitchResult(
        frequency_hz=float(f),
        midi_note=midi,
        note_name=name,
        nearest_note_hz=float(ref),
        cents_from_nearest=cents(f, ref),
        a4_hz=float(a4_hz),
    )
