"""Deterministic analytic stimulus generators (float64).

Every generator is a direct evaluation of a closed-form expression at
integer sample instants n = 0..N-1; nothing is filtered or resampled, so the
exact mathematical content of each stimulus is known. Phase arguments are
reduced to [0, 1) cycles before multiplying by 2*pi to limit rounding error;
for coherent tones the reduction uses exact integer arithmetic.

Sine convention: A * sin(2*pi*f*n/Fs + phase).
"""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np


def _check_n(n: int) -> int:
    n = int(n)
    if n < 1:
        raise ValueError(f"length must be >= 1, got {n}")
    return n


def _check_fs(fs: float) -> float:
    fs = float(fs)
    if not (math.isfinite(fs) and fs > 0):
        raise ValueError(f"sample rate must be finite and > 0, got {fs}")
    return fs


def phase_cycles(fs: float, n: int, frequency: float) -> np.ndarray:
    """frac(f * n / Fs) for n = 0..N-1."""
    c = (float(frequency) / _check_fs(fs)) * np.arange(_check_n(n), dtype=np.float64)
    return c - np.floor(c)


def sine(fs: float, n: int, frequency: float, amplitude: float = 1.0, phase: float = 0.0,
         dc: float = 0.0) -> np.ndarray:
    theta = 2.0 * np.pi * phase_cycles(fs, n, frequency) + phase
    return amplitude * np.sin(theta) + dc


def coherent_sine(n: int, cycles: int, amplitude: float = 1.0, phase: float = 0.0, dc: float = 0.0) -> np.ndarray:
    """Exactly ``cycles`` periods in ``n`` samples (frequency = cycles*Fs/n);
    argument reduced with integer arithmetic: 2*pi*((cycles*k) mod n)/n."""
    n = _check_n(n)
    k = np.arange(n, dtype=np.int64)
    theta = 2.0 * np.pi * ((int(cycles) * k) % n).astype(np.float64) / n + phase
    return amplitude * np.sin(theta) + dc


def harmonic_series(fs: float, n: int, f0: float, amplitudes: Sequence[float],
                    phases: Sequence[float] | None = None, dc: float = 0.0) -> np.ndarray:
    """sum_k A_k sin(2*pi*k*f0*n/Fs + phi_k), k = 1..len(amplitudes)."""
    if phases is None:
        phases = [0.0] * len(amplitudes)
    if len(phases) != len(amplitudes):
        raise ValueError("phases and amplitudes must have equal length")
    x = np.full(_check_n(n), float(dc), dtype=np.float64)
    for k, (a, p) in enumerate(zip(amplitudes, phases), start=1):
        if a != 0.0:
            x += sine(fs, n, k * f0, a, p)
    return x


def multitone(fs: float, n: int, frequencies: Sequence[float], amplitudes: Sequence[float],
              phases: Sequence[float] | None = None) -> np.ndarray:
    if phases is None:
        phases = [0.0] * len(frequencies)
    if not (len(frequencies) == len(amplitudes) == len(phases)):
        raise ValueError("frequencies, amplitudes and phases must have equal length")
    x = np.zeros(_check_n(n), dtype=np.float64)
    for f, a, p in zip(frequencies, amplitudes, phases):
        x += sine(fs, n, f, a, p)
    return x


def impulse(n: int, index: int = 0, amplitude: float = 1.0) -> np.ndarray:
    """Kronecker delta of the given amplitude at ``index``."""
    n = _check_n(n)
    if not (0 <= int(index) < n):
        raise ValueError(f"impulse index {index} outside [0, {n})")
    x = np.zeros(n, dtype=np.float64)
    x[int(index)] = amplitude
    return x


def gaussian_burst(fs: float, n: int, center: float, sigma: float, carriers_hz: Sequence[float],
                   amplitudes: Sequence[float], phases: Sequence[float] | None = None,
                   delay: float = 0.0) -> np.ndarray:
    """Band-limited burst: exp(-t^2 / (2 sigma^2)) * sum_i A_i cos(2 pi f_i t / Fs + phi_i),
    t = n - center - delay (samples). Evaluating the same continuous-time
    expression with a different ``delay`` gives an exactly (fractionally)
    delayed copy, provided the Gaussian spectrum is negligible at Fs/2."""
    fs = _check_fs(fs)
    if phases is None:
        phases = [0.0] * len(carriers_hz)
    t = np.arange(_check_n(n), dtype=np.float64) - float(center) - float(delay)
    env = np.exp(-0.5 * (t / float(sigma)) ** 2)
    s = np.zeros_like(t)
    for f, a, p in zip(carriers_hz, amplitudes, phases):
        s += a * np.cos(2.0 * np.pi * (f / fs) * t + p)
    return env * s


def gaussian_chirp(fs: float, n: int, center: float, sigma: float, f_start: float, f_end: float,
                   amplitude: float = 1.0, delay: float = 0.0) -> np.ndarray:
    """Broadband band-limited pulse: Gaussian envelope exp(-t^2/(2 sigma^2)) times a
    linear chirp whose instantaneous frequency moves from f_start (t = -3 sigma) to
    f_end (t = +3 sigma); t = n - center - delay in samples. Like gaussian_burst,
    a different ``delay`` gives an exactly (fractionally) delayed copy, provided the
    spectrum is negligible at Fs/2. Its autocorrelation has a single narrow peak
    (pulse compression), unlike a sparse multi-carrier burst."""
    fs = _check_fs(fs)
    t = np.arange(_check_n(n), dtype=np.float64) - float(center) - float(delay)
    fc = 0.5 * (f_start + f_end)
    k = (f_end - f_start) / (6.0 * float(sigma))  # Hz per sample
    phase = 2.0 * np.pi * (fc * t + 0.5 * k * t * t) / fs
    return amplitude * np.exp(-0.5 * (t / float(sigma)) ** 2) * np.cos(phase)


def exponential_sweep(fs: float, n: int, f_start: float, f_end: float, amplitude: float = 1.0) -> np.ndarray:
    """Exponential (log) sine sweep over n samples (Farina form):
    x = A sin(2 pi f1 T / ln(f2/f1) * (exp(t ln(f2/f1) / T) - 1)), t = k/Fs, T = n/Fs."""
    fs = _check_fs(fs)
    n = _check_n(n)
    t = np.arange(n, dtype=np.float64) / fs
    T = n / fs
    r = math.log(f_end / f_start)
    return amplitude * np.sin(2.0 * np.pi * f_start * T / r * (np.exp(t * r / T) - 1.0))


def white_noise(n: int, rms: float, seed: int) -> np.ndarray:
    """Seeded Gaussian white noise (NumPy PCG64 via default_rng). Deterministic
    for a given NumPy version; the expected value of its power is rms^2."""
    rng = np.random.default_rng(int(seed))
    return float(rms) * rng.standard_normal(_check_n(n))


def silence(n: int) -> np.ndarray:
    return np.zeros(_check_n(n), dtype=np.float64)


def dc_signal(n: int, value: float) -> np.ndarray:
    return np.full(_check_n(n), float(value), dtype=np.float64)


def db_to_amplitude(db: float) -> float:
    return 10.0 ** (db / 20.0)


# --------------------------------------------------------------------------- M2.1 stimuli

def multisine_components(period: int, k_lo: int = 1, k_hi: int | None = None, *, rms: float = 0.25,
                         include_dc: bool = False, gap: tuple[int, int] | None = None
                         ) -> tuple[list[float], list[float]]:
    """Amplitudes A_k and Schroeder phases phi_k = -pi k (k-1) / K for a
    flat-spectrum periodic multisine over bins k_lo..k_hi (k_hi defaults to
    period // 2). For an even period, bin period // 2 is the Nyquist bin and is
    included as cos(pi n + phi) with phi = 0; for an odd period there is no
    Nyquist bin and bin (period - 1) / 2 is an ordinary interior bin (fixed in
    the M2.1 corrective actions, LAB-M2-009: it was treated as Nyquist, giving
    phase 0 and half the intended power, so the RMS was below the request).
    ``gap`` = (g_lo, g_hi) leaves bins g_lo..g_hi-1 unexcited. The common
    amplitude gives the requested RMS. Index k of the returned lists is the bin."""
    p = int(period)
    k_hi = p // 2 if k_hi is None else int(k_hi)
    if not (0 <= k_lo <= k_hi <= p // 2):
        raise ValueError("bad bin range")
    ks = [k for k in range(k_lo, k_hi + 1) if not (gap and gap[0] <= k < gap[1])]
    if include_dc and 0 not in ks:
        ks = [0] + ks
    count = len(ks)
    # mean square: interior bins contribute A^2/2, DC and (even period) Nyquist (real, phase 0) contribute A^2
    real_bins = (0, p // 2) if p % 2 == 0 else (0,)
    amp = [0.0] * (p // 2 + 1)
    ph = [0.0] * (p // 2 + 1)
    for k in ks:
        ph[k] = -math.pi * k * (k - 1) / count if k not in real_bins else 0.0
    ms_unit = sum(0.5 if k not in real_bins else 1.0 for k in ks)
    a = float(rms) / math.sqrt(ms_unit)
    for k in ks:
        amp[k] = a
    return amp, ph


def multisine(n: int, period: int, amplitudes: Sequence[float], phases: Sequence[float], *,
              delay: float = 0.0, frequency_scale: float = 1.0) -> np.ndarray:
    """x[m] = sum_k A_k cos(2 pi k s (m - d) / P + phi_k), m = 0..n-1, by direct
    time-domain summation (no inverse FFT). d is a (fractional) delay in
    samples; s != 1 models a clock offset."""
    m = np.arange(_check_n(n), dtype=np.float64) - float(delay)
    p = float(period)
    out = np.zeros(m.size)
    for k, (amp, ph) in enumerate(zip(amplitudes, phases)):
        if amp != 0.0:
            out += float(amp) * np.cos(2.0 * math.pi * k * frequency_scale * m / p + float(ph))
    return out


def faded_exponential_sweep(fs: float, n: int, f_start: float, f_end: float, amplitude: float = 1.0,
                            fade: int = 0) -> np.ndarray:
    """Exponential sweep with half-Hann fade-in and fade-out of ``fade`` samples
    (limits the spectral splatter at the band edges)."""
    x = exponential_sweep(fs, n, f_start, f_end, amplitude)
    if fade > 0:
        r = 0.5 - 0.5 * np.cos(math.pi * np.arange(fade, dtype=np.float64) / fade)
        x[:fade] *= r
        x[-fade:] *= r[::-1]
    return x
