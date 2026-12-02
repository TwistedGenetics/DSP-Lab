"""Oscillator fixture devices for M2.3 Stage C (aliasing identification; contract C20).

These are *devices under test* for lab fixtures, not references: expected values come from dsp_lab.reference
(series.py, folding.py), never from here. Phases are reduced exactly in integer arithmetic (P12): every frequency and
sample rate is an exact rational, and the phase of sample n is ((p n + u) mod q)/q cycles for f/fs = p/q.

  additive(...)    sum of real components Re{c_k exp(j 2 pi k f0 n / fs)} for harmonics k = 1..K, with no band
                   limiting: harmonics above fs/2 fold (an "over-extended" additive oscillator)
  naive_saw(...)   trivial rising saw 2 phi - 1 from an exact phase accumulator; the sample on the jump takes the
                   C14 value (half_jump: 0; right: -1; left: +1)
  static_line(...) one fixed real line (a static spur for negative controls)
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Sequence

import numpy as np


def _q(v: Any, name: str) -> Fraction:
    if isinstance(v, float) and not math.isfinite(v):
        raise ValueError(f"{name} must be finite")
    return Fraction(v)


def _phase_turns(f: Fraction, fs: Fraction, n: int, offset: Fraction = Fraction(0)) -> np.ndarray:
    """Exact (f n / fs + offset) mod 1 for n = 0..n-1, as float64 (correctly rounded fraction, then 2 pi applied by
    the caller)."""
    r = f / fs
    den = math.lcm(r.denominator, offset.denominator)
    p = r.numerator * (den // r.denominator)
    u = offset.numerator * (den // offset.denominator)
    idx = np.arange(n, dtype=object) if abs(p) * max(n, 1) + abs(u) >= (1 << 62) else np.arange(n, dtype=np.int64)
    k = (p * idx + u) % den
    return np.asarray(k, dtype=np.float64) / float(den) if den < (1 << 53) else np.array(
        [float(Fraction(int(v), den)) for v in k])


def additive(f0: Any, fs: Any, n: int, amplitudes: Sequence[complex]) -> np.ndarray:
    """x[n] = sum_{k=1..K} Re{a_k exp(j 2 pi k f0 n / fs)} (cosine phase, C3), with no band limiting."""
    f0, fs = _q(f0, "f0"), _q(fs, "fs")
    if f0 <= 0 or fs <= 0 or n < 1:
        raise ValueError("f0, fs and n must be positive")
    x = np.zeros(int(n))
    for k, a in enumerate(amplitudes, start=1):
        a = complex(a)
        if a == 0:
            continue
        th = 2.0 * np.pi * _phase_turns(k * f0, fs, int(n))
        x += a.real * np.cos(th) - a.imag * np.sin(th)
    return x


def naive_saw(f0: Any, fs: Any, n: int, *, phase: Any = 0, convention: str = "half_jump") -> np.ndarray:
    """Trivial rising saw: x[n] = 2 phi_n - 1 with phi_n = (f0 n / fs + phase) mod 1, exact; the sample with
    phi_n = 0 takes the C14 value of ``convention``."""
    f0, fs, ph = _q(f0, "f0"), _q(fs, "fs"), _q(phase, "phase")
    jump = {"half_jump": 0.0, "right": -1.0, "left": 1.0}
    if convention not in jump:
        raise ValueError(f"convention must be one of {sorted(jump)}")
    t = _phase_turns(f0, fs, int(n), ph % 1)
    x = 2.0 * t - 1.0
    x[t == 0.0] = jump[convention]
    return x


def static_line(f: Any, fs: Any, n: int, amplitude: complex) -> np.ndarray:
    """One real line Re{a exp(j 2 pi f n / fs)} at a fixed frequency."""
    a = complex(amplitude)
    th = 2.0 * np.pi * _phase_turns(_q(f, "f"), _q(fs, "fs"), int(n))
    return a.real * np.cos(th) - a.imag * np.sin(th)
