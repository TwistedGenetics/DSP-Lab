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


# ----------------------------------------------------------------------------- Stage D fixture devices (C20 design)
# Devices only: written from the waveform definitions in the time domain, never from a Fourier series.

def _phase_index(f: Fraction, fs: Fraction, n: int, offset: Fraction = Fraction(0)) -> tuple[list[int], int]:
    """Exact integers k_n with phase_n = k_n / den = (f n / fs + offset) mod 1."""
    r = f / fs
    den = math.lcm(r.denominator, offset.denominator)
    p = r.numerator * (den // r.denominator)
    u = offset.numerator * (den // offset.denominator)
    return [(p * i + u) % den for i in range(n)], den


def naive_wave(kind: str, f0: Any, fs: Any, n: int, *, duty: Any = Fraction(1, 2), phase: Any = 0,
               convention: str = "half_jump") -> np.ndarray:
    """Trivial (non-band-limited) oscillator sampled at exact rational phase.

    kind: 'saw' 2 phi - 1; 'square' +1 on (0, 1/2), -1 on (1/2, 1); 'pulse' +1 on (0, duty), -1 on (duty, 1);
    'triangle' 2 |2 phi - 1| - 1. A sample exactly on a jump takes the C14 value of ``convention`` (half_jump: the
    mean of the one-sided limits; right: the value after the jump; left: the value before it)."""
    if kind == "saw":
        return naive_saw(f0, fs, n, phase=phase, convention=convention)
    if convention not in ("half_jump", "right", "left"):
        raise ValueError("convention must be half_jump, right or left")
    ks, den = _phase_index(_q(f0, "f0"), _q(fs, "fs"), int(n), _q(phase, "phase") % 1)
    out = np.empty(int(n))
    if kind == "triangle":
        for i, k in enumerate(ks):
            out[i] = float(2 * abs(2 * Fraction(k, den) - 1) - 1)
        return out
    if kind not in ("square", "pulse"):
        raise ValueError(f"unknown waveform {kind!r}")
    d = Fraction(1, 2) if kind == "square" else _q(duty, "duty")
    if not 0 < d < 1:
        raise ValueError("duty must lie strictly between 0 and 1")
    edge = {"half_jump": (0.0, 0.0), "right": (1.0, -1.0), "left": (-1.0, 1.0)}[convention]   # at phi = 0, at phi = d
    for i, k in enumerate(ks):
        ph = Fraction(k, den)
        out[i] = edge[0] if ph == 0 else (edge[1] if ph == d else (1.0 if ph < d else -1.0))
    return out


def synced_saw(f0: Any, fs: Any, n: int, ratio: Any, *, convention: str = "half_jump") -> np.ndarray:
    """Hard-synced rising saw: the slave phase is frac(ratio * phi) and resets at every master cycle start."""
    if convention != "half_jump":
        raise ValueError("only the half_jump convention is implemented for the synced saw")
    r = _q(ratio, "ratio")
    if r <= 0:
        raise ValueError("ratio must be positive")
    ks, den = _phase_index(_q(f0, "f0"), _q(fs, "fs"), int(n))
    out = np.empty(int(n))
    for i, k in enumerate(ks):
        ph = Fraction(k, den)
        s = (r * ph) % 1
        if ph == 0:                                   # master reset: from slave(frac(r)) (or +1 if r is an integer) to -1
            before = 2 * (r % 1) - 1 if r % 1 != 0 else Fraction(1)
            out[i] = float((before - 1) / 2)
        elif s == 0:                                  # slave wrap inside the master cycle: from +1 to -1
            out[i] = 0.0
        else:
            out[i] = float(2 * s - 1)
    return out


def pm_oscillator(fc: Any, fm: Any, beta: float, fs: Any, n: int, *, amplitude: float = 1.0) -> np.ndarray:
    """x[n] = A cos(2 pi fc n / fs + beta sin(2 pi fm n / fs)), both phases reduced exactly."""
    fs_q = _q(fs, "fs")
    tc = 2.0 * np.pi * _phase_turns(_q(fc, "fc"), fs_q, int(n))
    tm = 2.0 * np.pi * _phase_turns(_q(fm, "fm"), fs_q, int(n))
    return amplitude * np.cos(tc + float(beta) * np.sin(tm))


def fm_oscillator(fc: Any, fm: Any, deviation: Any, fs: Any, n: int, *, amplitude: float = 1.0,
                  modulator_phase_turns: Any = 0) -> np.ndarray:
    """Frequency modulation f(t) = fc + df cos(2 pi fm t + phi_m), phase integrated from t = 0 in closed form:
    x[n] = A cos(2 pi fc n/fs + (df/fm) [sin(2 pi fm n/fs + phi_m) - sin(phi_m)])."""
    fs_q, fm_q = _q(fs, "fs"), _q(fm, "fm")
    pm = _q(modulator_phase_turns, "modulator phase") % 1
    tc = 2.0 * np.pi * _phase_turns(_q(fc, "fc"), fs_q, int(n))
    tm = 2.0 * np.pi * _phase_turns(fm_q, fs_q, int(n), pm)
    beta = float(_q(deviation, "deviation") / fm_q)
    return amplitude * np.cos(tc + beta * (np.sin(tm) - math.sin(2.0 * math.pi * float(pm))))


def wavetable_oscillator(table: Sequence[float], f0: Any, fs: Any, n: int, *, interpolation: str = "linear"
                         ) -> np.ndarray:
    """Wavetable read-out at exact rational phase: position u = L phi; 'hold' returns table[floor(u)], 'linear'
    interpolates between table[floor(u)] and the next entry (wrapping)."""
    t = np.asarray(table, dtype=np.float64)
    L = t.size
    if interpolation not in ("hold", "linear"):
        raise ValueError("interpolation must be 'hold' or 'linear'")
    ks, den = _phase_index(_q(f0, "f0"), _q(fs, "fs"), int(n))
    out = np.empty(int(n))
    for i, k in enumerate(ks):
        u = Fraction(k * L, den)
        j = u.numerator // u.denominator
        if interpolation == "hold":
            out[i] = t[j % L]
        else:
            a = float(u - j)
            out[i] = (1.0 - a) * t[j % L] + a * t[(j + 1) % L]
    return out
