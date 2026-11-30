"""Mock devices under test for the M2.1 transfer-function fixtures.

Each processor maps an input stream to an output stream of the SAME length,
as a real-time device does: the stimulus must carry its own trailing silence
for the response tail. Processors are implemented in the time domain only, by
explicit difference equations evaluated sample by sample in plain Python
float arithmetic (IEEE-754 double, no fused multiply-add) or by direct
convolution sums. None of them uses an FFT or the closed-form frequency
response that dsp_lab.reference.transfer evaluates. That keeps the device,
the analyzer (FFT-based) and the reference (closed form) independent.

"Defective" variants are ordinary processors with a deliberate
implementation error; the lab cases declare which device they claim to be
and check that the measurement exposes the difference.

Not imported by dsp_lab.analysis (enforced by tests/analytic/test_reference_independence.py).
"""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np

from dsp_lab.signals import generators


def _as_list(x: np.ndarray) -> list[float]:
    return np.asarray(x, dtype=np.float64).tolist()


def gain(x: np.ndarray, g: float) -> np.ndarray:
    return np.asarray(x, dtype=np.float64) * float(g)


def delay(x: np.ndarray, samples: int) -> np.ndarray:
    """Integer delay, output length = input length (samples shifted out are lost)."""
    x = np.asarray(x, dtype=np.float64)
    d = int(samples)
    y = np.zeros_like(x)
    if d < x.size:
        y[d:] = x[: x.size - d]
    return y


def iir_filter(b: Sequence[float], a: Sequence[float], x: np.ndarray) -> np.ndarray:
    """Direct form I difference equation
        a0 y[n] = sum_i b[i] x[n-i] - sum_{m>=1} a[m] y[n-m]
    evaluated sample by sample over the non-zero coefficients (zero initial state)."""
    b = [float(v) for v in b]
    a = [float(v) for v in a]
    a0 = a[0]
    bt = [(i, v) for i, v in enumerate(b) if v != 0.0]
    at = [(m, v) for m, v in enumerate(a) if m > 0 and v != 0.0]
    xs = _as_list(x)
    n = len(xs)
    y = [0.0] * n
    for k in range(n):
        acc = 0.0
        for i, v in bt:
            if k >= i:
                acc += v * xs[k - i]
        for m, v in at:
            if k >= m:
                acc -= v * y[k - m]
        y[k] = acc / a0
    return np.array(y, dtype=np.float64)


def fir_filter(h: Sequence[float], x: np.ndarray) -> np.ndarray:
    """Direct convolution sum y[n] = sum_i h[i] x[n-i], truncated to len(x)."""
    x = np.asarray(x, dtype=np.float64)
    return np.convolve(x, np.asarray(h, dtype=np.float64), mode="full")[: x.size]


def onepole_lowpass(x: np.ndarray, a: float) -> np.ndarray:
    """y[n] = (1-a) x[n] + a y[n-1]."""
    xs = _as_list(x)
    y = [0.0] * len(xs)
    prev = 0.0
    g = 1.0 - a
    for k, v in enumerate(xs):
        prev = g * v + a * prev
        y[k] = prev
    return np.array(y)


def onepole_highpass(x: np.ndarray, a: float) -> np.ndarray:
    """y[n] = ((1+a)/2)(x[n] - x[n-1]) + a y[n-1]."""
    xs = _as_list(x)
    y = [0.0] * len(xs)
    g = 0.5 * (1.0 + a)
    xp = 0.0
    yp = 0.0
    for k, v in enumerate(xs):
        yp = g * (v - xp) + a * yp
        xp = v
        y[k] = yp
    return np.array(y)


def allpass1(x: np.ndarray, a: float) -> np.ndarray:
    """y[n] = a x[n] + x[n-1] - a y[n-1]."""
    xs = _as_list(x)
    y = [0.0] * len(xs)
    xp = 0.0
    yp = 0.0
    for k, v in enumerate(xs):
        yp = a * v + xp - a * yp
        xp = v
        y[k] = yp
    return np.array(y)


def feedback_comb(x: np.ndarray, delay_samples: int, g: float) -> np.ndarray:
    """y[n] = x[n] + g y[n-D]."""
    xs = _as_list(x)
    d = int(delay_samples)
    y = [0.0] * len(xs)
    for k, v in enumerate(xs):
        y[k] = v + (g * y[k - d] if k >= d else 0.0)
    return np.array(y)


def echoes(x: np.ndarray, taps: Sequence[tuple[int, float]], direct: float = 1.0) -> np.ndarray:
    """y = direct x + sum_i g_i x[n - D_i]."""
    x = np.asarray(x, dtype=np.float64)
    y = direct * x
    for d, g in taps:
        y = y + float(g) * delay(x, int(d))
    return y


def soft_clip(x: np.ndarray, drive: float) -> np.ndarray:
    """Memoryless tanh saturation with unity small-signal gain: y = tanh(k x)/k."""
    k = float(drive)
    return np.tanh(k * np.asarray(x, dtype=np.float64)) / k


def lfo_gain(x: np.ndarray, fs: float, rate_hz: float, depth: float, phase: float = 0.0) -> np.ndarray:
    """Time-varying gain (tremolo) y[n] = x[n] (1 + depth sin(2 pi rate n / fs + phase))."""
    x = np.asarray(x, dtype=np.float64)
    n = np.arange(x.size, dtype=np.float64)
    return x * (1.0 + depth * np.sin(2.0 * math.pi * rate_hz * n / fs + phase))


# ------------------------------------------------------------- FIR designs (explicit formulas)

def hann_windowed_sinc(taps: int, cutoff: float) -> np.ndarray:
    """Symmetric (linear-phase, type I for odd taps) low-pass FIR:
    h[n] = 2 fc sinc(2 fc (n - M)) w[n], w = 0.5 - 0.5 cos(2 pi n / (taps - 1)), M = (taps-1)/2,
    fc in cycles/sample. Written out explicitly (no SciPy designer)."""
    m = (taps - 1) / 2.0
    n = np.arange(taps, dtype=np.float64)
    t = n - m
    h = np.empty(taps)
    for i, ti in enumerate(t):
        h[i] = 2.0 * cutoff if ti == 0.0 else math.sin(2.0 * math.pi * cutoff * ti) / (math.pi * ti)
    w = 0.5 - 0.5 * np.cos(2.0 * math.pi * n / (taps - 1))
    return h * w


def expand_roots(roots: Sequence[complex]) -> np.ndarray:
    """Coefficients of prod (1 - r z^-1) by repeated convolution, real part
    (roots must be closed under conjugation). Processor-side helper, kept
    separate from the reference's own expansion."""
    c = np.array([1.0 + 0j])
    for r in roots:
        c = np.convolve(c, np.array([1.0, -complex(r)]))
    return c.real.copy()


# ------------------------------------------------------------- periodic band-limited devices

def ideal_delay_periodic(period: int, amplitudes: Sequence[float], phases: Sequence[float], repeats: int,
                         delay_samples: float) -> np.ndarray:
    """Output of an ideal band-limited (fractional) delay of ``delay_samples``
    driven by the periodic multisine (A_k, phi_k): the same sum of cosines
    evaluated at m - d, by direct time-domain summation (generators.multisine).
    This is the defining property of the ideal delay for this stimulus; no
    frequency-domain operation is involved."""
    one = generators.multisine(int(period), int(period), amplitudes, phases, delay=delay_samples)
    return np.tile(one, int(repeats))


def clock_offset_capture(period: int, amplitudes: Sequence[float], phases: Sequence[float], repeats: int,
                         ratio: float) -> np.ndarray:
    """What a capture of the periodic multisine looks like when the playback and
    capture clocks differ by ``ratio`` (e.g. 1.001): every component is moved
    off its bin and the drift accumulates over the stream."""
    return generators.multisine(int(period) * int(repeats), int(period), amplitudes, phases,
                                frequency_scale=float(ratio))
