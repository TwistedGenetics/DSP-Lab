"""Windowed FFT, amplitude spectrum and PSD (MEASUREMENT_MATHEMATICS.md, "FFT").

Definitions implemented exactly as specified:
* X[k] = sum_n x[n] w[n] exp(-j 2 pi k n / N)  (numpy.fft.rfft of x*w)
* coherent gain CG = sum(w)/N
* one-sided peak amplitude = 2|X[k]|/sum(w), except DC and Nyquist: |X[k]|/sum(w)
* ENBW = Fs * sum(w^2) / sum(w)^2  (Hz);  in bins: N * sum(w^2) / sum(w)^2
* PSD = |X[k]|^2 / (Fs * sum(w^2)), interior bins doubled (one-sided);
  band power = sum(PSD over band) * bin width, with an explicit band-edge rule
  (LAB-M1-006):
  - edge="fractional" (default): bin k represents [f_k - df/2, f_k + df/2]
    (clipped to [0, Fs/2]); it contributes PSD_k * df * (overlap with the band /
    bin interval width). For white noise E[PSD_k] = 2 sigma^2 / Fs for every
    window, so the expected band power is exactly sigma^2 (f_hi - f_lo) / (Fs/2)
    (unbiased). A tone exactly on an edge is counted half (Hann: 1/6 + 4/6*1/2).
  - edge="inclusive" (M1 behaviour): sum of bins with f_lo <= f_k <= f_hi.
    Bias for white noise = n_bins * df / (f_hi - f_lo) - 1, up to +/- 1 bin of the
    band width (e.g. +10 % for a 10-bin band whose edges fall on bin centres).
  Neither rule can resolve a tone within the window main lobe of an edge
  (rectangular +/-1 bin plus 1/d^2 leakage, Hann +/-2, Blackman-Harris +/-4);
  see results/m1/review/band_power_characterization.md.

Windows are periodic (DFT-even) cosine sums, w[n] = sum_j (-1)^j a_j cos(2 pi j n / N),
with the cosine argument reduced exactly with integer arithmetic.
The FFT itself is NumPy's pocketfft; it is validated against an independent
direct DFT summation in ``dsp_lab.reference.analytic`` (tests LAB-FFT-*).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from dsp_lab import config, errors
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "spectrum"
METHOD_REVISION = 1

# Cosine-sum coefficients a_0..a_J.
COSINE_SUM_COEFFICIENTS: dict[str, tuple[float, ...]] = {
    "rectangular": (1.0,),
    "hann": (0.5, 0.5),
    # Harris (1978), 4-term Blackman-Harris, -92 dB sidelobes.
    "blackman-harris-4": (0.35875, 0.48829, 0.14128, 0.01168),
    # Flat top as used by scipy.signal.windows.flattop (D'Antona & Ferrero).
    "flattop": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),
}

WINDOW_NAMES = tuple(COSINE_SUM_COEFFICIENTS)
EDGE_MODES = ("fractional", "inclusive")


def default_edge_mode() -> str:
    """Band-edge rule of the active measurement configuration
    (method_defaults.spectrum.band_edge_mode; "fractional" in 1.0.0)."""
    return str(config.active().method("spectrum", "band_edge_mode"))


def window(name: str, n: int) -> np.ndarray:
    """Periodic (DFT-even) cosine-sum window of length n."""
    if name not in COSINE_SUM_COEFFICIENTS:
        raise MeasurementError(errors.BAD_ARGUMENT, f"unknown window {name!r}; choose from {WINDOW_NAMES}")
    n = int(n)
    if n < 1:
        raise MeasurementError(errors.EMPTY, "window length must be >= 1")
    coeffs = COSINE_SUM_COEFFICIENTS[name]
    idx = np.arange(n, dtype=np.int64)
    w = np.zeros(n, dtype=np.float64)
    for j, a in enumerate(coeffs):
        if j == 0:
            w += a
            continue
        # Exact reduction of j*n mod N keeps the argument in [0, 2*pi).
        arg = 2.0 * np.pi * ((j * idx) % n).astype(np.float64) / n
        w += ((-1.0) ** j) * a * np.cos(arg)
    return w


@dataclass(frozen=True)
class WindowProperties:
    name: str
    length: int
    sum_w: float
    sum_w2: float
    coherent_gain: float
    enbw_bins: float
    enbw_hz: float


def window_properties(name: str, n: int, fs: float) -> WindowProperties:
    fs = require_sample_rate(fs)
    w = window(name, n)
    s1 = float(np.sum(w))
    s2 = float(np.sum(w * w))
    return WindowProperties(
        name=name,
        length=int(n),
        sum_w=s1,
        sum_w2=s2,
        coherent_gain=s1 / n,
        enbw_bins=n * s2 / (s1 * s1),
        enbw_hz=fs * s2 / (s1 * s1),
    )


@dataclass(frozen=True)
class Spectrum:
    """One-sided spectrum. ``values`` are peak amplitudes (kind='amplitude', signal
    units) or PSD (kind='psd', units^2/Hz)."""
    kind: str
    frequencies_hz: np.ndarray
    values: np.ndarray
    sample_rate: float
    length: int
    window: str
    bin_width_hz: float
    coherent_gain: float
    enbw_hz: float


def windowed_rfft(x: Any, window_name: str = "hann") -> tuple[np.ndarray, np.ndarray]:
    a = as_mono_float64(x, min_length=2)
    w = window(window_name, a.size)
    return np.fft.rfft(a * w), w


def amplitude_spectrum(x: Any, fs: float, window_name: str = "hann") -> Spectrum:
    fs = require_sample_rate(fs)
    a = as_mono_float64(x, min_length=2)
    n = a.size
    X, w = windowed_rfft(a, window_name)
    s1 = float(np.sum(w))
    amp = 2.0 * np.abs(X) / s1
    amp[0] = np.abs(X[0]) / s1
    if n % 2 == 0:
        amp[-1] = np.abs(X[-1]) / s1
    s2 = float(np.sum(w * w))
    return Spectrum(
        kind="amplitude",
        frequencies_hz=np.arange(X.size, dtype=np.float64) * fs / n,
        values=amp,
        sample_rate=fs,
        length=n,
        window=window_name,
        bin_width_hz=fs / n,
        coherent_gain=s1 / n,
        enbw_hz=fs * s2 / (s1 * s1),
    )


def power_spectral_density(x: Any, fs: float, window_name: str = "hann") -> Spectrum:
    fs = require_sample_rate(fs)
    a = as_mono_float64(x, min_length=2)
    n = a.size
    X, w = windowed_rfft(a, window_name)
    s1 = float(np.sum(w))
    s2 = float(np.sum(w * w))
    psd = (np.abs(X) ** 2) / (fs * s2)
    if n % 2 == 0:
        psd[1:-1] *= 2.0
    else:
        psd[1:] *= 2.0
    return Spectrum(
        kind="psd",
        frequencies_hz=np.arange(X.size, dtype=np.float64) * fs / n,
        values=psd,
        sample_rate=fs,
        length=n,
        window=window_name,
        bin_width_hz=fs / n,
        coherent_gain=s1 / n,
        enbw_hz=fs * s2 / (s1 * s1),
    )


def band_power(psd: Spectrum, f_lo: float, f_hi: float, edge: str | None = None) -> float:
    """Integrate a one-sided PSD over [f_lo, f_hi] Hz with the stated edge rule
    (default: the active measurement configuration).

    fractional: bin k represents [f_k - df/2, f_k + df/2] clipped to [0, Fs/2],
    so the DC bin and (even N) the Nyquist bin represent half-width intervals
    and, for odd N, the last bin is a full-width interval ending below Fs/2.
    Each bin contributes its PSD value times df times the fraction of its
    interval inside the band; the full band [0, Fs/2] therefore weights every
    bin by 1 and equals the Parseval total (LAB-FFT-008).
    inclusive: bins with f_lo <= f_k <= f_hi count fully (legacy rule)."""
    if edge is None:
        edge = default_edge_mode()
    if psd.kind != "psd":
        raise MeasurementError(errors.BAD_ARGUMENT, "band_power requires a PSD, not an amplitude spectrum")
    if not (np.isfinite(f_lo) and np.isfinite(f_hi)) or f_lo < 0 or f_hi <= f_lo:
        raise MeasurementError(errors.BAD_ARGUMENT, f"invalid band [{f_lo}, {f_hi}] Hz")
    if edge not in EDGE_MODES:
        raise MeasurementError(errors.BAD_ARGUMENT, f"unknown band edge mode {edge!r}; choose from {EDGE_MODES}")
    f = psd.frequencies_hz
    df = psd.bin_width_hz
    if edge == "inclusive":
        mask = (f >= f_lo) & (f <= f_hi)
        return float(np.sum(psd.values[mask]) * df)
    nyq = psd.sample_rate / 2.0
    b_lo = np.maximum(f - df / 2.0, 0.0)
    b_hi = np.minimum(f + df / 2.0, nyq)
    width = b_hi - b_lo
    overlap = np.clip(np.minimum(b_hi, f_hi) - np.maximum(b_lo, f_lo), 0.0, None)
    frac = np.where(width > 0, overlap / np.where(width > 0, width, 1.0), 0.0)
    return float(np.sum(psd.values * frac) * df)


def peak(spec: Spectrum, f_min: float | None = None, f_max: float | None = None) -> tuple[int, float, float]:
    """Largest bin in [f_min, f_max]; returns (bin, frequency_hz, value)."""
    f = spec.frequencies_hz
    lo = f[0] if f_min is None else f_min
    hi = f[-1] if f_max is None else f_max
    idx = np.flatnonzero((f >= lo) & (f <= hi))
    if idx.size == 0:
        raise MeasurementError(errors.OUT_OF_BAND, f"no FFT bins in [{lo}, {hi}] Hz")
    k = int(idx[np.argmax(spec.values[idx])])
    return k, float(f[k]), float(spec.values[k])
