"""Time-domain fixture devices for M2.3 Stage E (docs/M2_3_STAGE_E_DESIGN.md section 6).

CHARACTERISTIC fixtures only (Heritage DSP Protection Policy): each function is a correct implementation of its
declared behaviour (anti-aliased waveshaping by first-order ADAA, waveshaping at an oversampled rate with a declared
decimation filter). None is an implementation error, and nothing here judges a device.

Fixture contract: NumPy and the standard library only; no import of ``dsp_lab`` (enforced by a test), so no device
is generated from a reference series. Phases are reduced exactly in integers before the float division. No random
numbers. Drive convention (C3): x[n] = A cos(2 pi f0 n / fs + phi), origin at sample 0.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any, Callable, Sequence

import numpy as np

ADAA_THRESHOLD = 1e-5        # below this |x[n] - x[n-1]| the ADAA1 device returns f at the midpoint (design E-1.4)


def _q(v: Any, name: str) -> Fraction:
    if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
        raise ValueError(f"{name} must be an exact rational (int or Fraction)")
    return Fraction(v)


def tone(f0: Any, fs: Any, n: int, amplitude: float = 1.0, phase_rad: float = 0.0, *, start: int = 0) -> np.ndarray:
    """x[i] = A cos(2 pi f0 (start + i) / fs + phi), i = 0..n-1; the phase (p m mod q)/q is exact for any integer
    sample index m (negative indices included)."""
    r = _q(f0, "f0") / _q(fs, "fs")
    if r < 0 or int(n) < 1:
        raise ValueError("f0 >= 0 and n >= 1 required")
    p, q = r.numerator, r.denominator
    m = np.arange(int(start), int(start) + int(n), dtype=np.int64)
    k = np.mod((p % q) * np.mod(m, q), q)
    return float(amplitude) * np.cos(2.0 * np.pi * (k / q) + float(phase_rad))


def _horner(x: np.ndarray, c: Sequence[float]) -> np.ndarray:
    y = np.full_like(x, c[-1])
    for a in reversed(c[:-1]):
        y = y * x + a
    return y


def adaa1_polynomial(x_with_history: Any, coefficients: Sequence[float], *, threshold: float = ADAA_THRESHOLD
                     ) -> np.ndarray:
    """First-order antiderivative anti-aliasing of f(x) = sum a_n x^n in its division form:

        y[n] = (F(x[n]) - F(x[n-1])) / (x[n] - x[n-1]),   F(x) = sum a_n x^(n+1) / (n+1),

    and y[n] = f((x[n] + x[n-1]) / 2) where |x[n] - x[n-1]| < threshold (the usual guard against the ill-conditioned
    division). ``x_with_history`` holds x[-1], x[0], ..., x[N-1]; the output has N samples. float64, Horner."""
    x = np.asarray(x_with_history, dtype=np.float64)
    if x.ndim != 1 or x.size < 2:
        raise ValueError("x_with_history needs at least two samples (x[-1] and x[0])")
    a = [float(v) for v in coefficients]
    if not a:
        raise ValueError("coefficients must not be empty")
    big = [0.0] + [v / (n + 1) for n, v in enumerate(a)]
    cur, prev = x[1:], x[:-1]
    d = cur - prev
    small = np.abs(d) < float(threshold)
    safe = np.where(small, 1.0, d)
    y = (_horner(cur, big) - _horner(prev, big)) / safe
    return np.where(small, _horner(0.5 * (cur + prev), a), y)


def windowed_sinc(cutoff: float, length: int, gain: float = 1.0) -> np.ndarray:
    """Declared FIR prototype: Hann-windowed sinc, ``length`` taps (odd), cutoff in cycles per sample of the taps'
    own rate, scaled so that the taps sum to ``gain``. A declaration: the model receives the same taps."""
    n = int(length)
    if n < 3 or n % 2 == 0 or not (0.0 < float(cutoff) < 0.5):
        raise ValueError("length must be odd and >= 3, cutoff in (0, 0.5)")
    j = np.arange(n) - (n - 1) / 2
    h = np.sinc(2.0 * float(cutoff) * j) * (0.5 + 0.5 * np.cos(2.0 * np.pi * j / (n + 1)))
    return h * (float(gain) / float(np.sum(h)))


def oversampled_waveshaper(curve: Callable[[np.ndarray], np.ndarray], f0: Any, fs: Any, n: int, L: int,
                           taps: Sequence[float], amplitude: float = 1.0, phase_rad: float = 0.0) -> np.ndarray:
    """A memoryless curve run at the rate L fs and decimated by L through a declared causal FIR (taps on high-rate
    indices 0..len-1):

        x_hi[m] = A cos(2 pi f0 m / (L fs) + phi),   v[m] = sum_j h[j] g(x_hi[m - j]),   y[n] = v[n L],  n = 0..N-1.

    Steady state: the high-rate tone is evaluated for the negative indices the filter reaches, so there is no
    start-up transient. The tone is generated at the high rate (no interpolation filter: design section 2)."""
    L = int(L)
    h = np.asarray(taps, dtype=np.float64)
    if L < 1 or h.ndim != 1 or h.size == 0:
        raise ValueError("L >= 1 and non-empty taps required")
    fs_hi = L * _q(fs, "fs")
    m_last = (int(n) - 1) * L
    x_hi = tone(f0, fs_hi, m_last + h.size, amplitude, phase_rad, start=-(h.size - 1))
    g = np.asarray(curve(x_hi), dtype=np.float64)
    v = np.convolve(g, h, mode="valid")              # v[i] = sum_j h[j] g[i + len - 1 - j]: high-rate index m = i
    return v[::L][: int(n)].copy()


__all__ = ["ADAA_THRESHOLD", "tone", "adaa1_polynomial", "windowed_sinc", "oversampled_waveshaper"]
