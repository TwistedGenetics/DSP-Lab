"""Independent folding reference (contract C13: shared infrastructure, owned by the integration authority).

Two derivations distinct from the production primitive dsp_lab.analysis.folding (nearest multiple m = round(f/fs)
and the conjugation rule):

1. Zone reflection. The Nyquist zone of f >= 0 is z = floor(2 f / fs); the offset into the zone is u = f - z fs / 2.
   An even zone maps onto [0, fs/2) unchanged (f_a = u, direction +1); an odd zone is mirrored (f_a = fs/2 - u,
   direction -1). Zone edges are exact: f = z fs / 2 gives DC for even z and Nyquist for odd z.
   Exactness class: exact (rational arithmetic).

2. Brute-force sampled DFT. The real signal x[n] = sum_i Re{c_i exp(j 2 pi f_i n / fs)} is sampled for n = 0..N-1,
   with each phase 2 pi f_i n / fs reduced EXACTLY in integer arithmetic ((p_i n) mod q_i for f_i/fs = p_i/q_i), and
   its DFT at the observed bin is a direct sum (no FFT; C1). The complex line amplitude is 2 X[b] / N in the interior
   and X[b] / N at DC and Nyquist, where the line is real. N must make every component coherent (each q_i divides N;
   ``coherent_length``). Exactness class: exact up to float64 rounding of the direct sum (relative error of order
   N eps), stated with every result.

NumPy and the standard library only (C13). Never imports dsp_lab.analysis.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Iterable, Sequence

import numpy as np

EXACTNESS_ZONE = "exact"
EXACTNESS_DFT = "exact up to float64 rounding of a direct sum of N terms"


def _q(v) -> Fraction:
    if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
        raise TypeError(f"exact rational required (int or Fraction), got {type(v).__name__}")
    return Fraction(v)


def zone_fold(f, fs) -> tuple[Fraction, int, int]:
    """(f_a, direction, zone) by zone reflection. direction is +1 in an even zone and -1 in an odd zone; at a zone
    edge it is the direction of the zone that starts there (the slope is undefined at DC and Nyquist)."""
    f, fs = _q(f), _q(fs)
    if fs <= 0 or f < 0:
        raise ValueError("fs > 0 and f >= 0 required")
    half = fs / 2
    z = math.floor(f / half)
    u = f - z * half
    if z % 2 == 0:
        return u, 1, z
    return half - u, -1, z


def edge_kind(f, fs) -> str:
    """'dc', 'nyquist' or 'interior' from the zone offset alone."""
    fa, _, _ = zone_fold(f, fs)
    fs = _q(fs)
    return "dc" if fa == 0 else ("nyquist" if 2 * fa == fs else "interior")


def coherent_length(freqs: Iterable, fs, minimum: int = 8) -> int:
    """Smallest multiple of every denominator of f_i / fs that is >= minimum (even, so that Nyquist is a bin)."""
    fs = _q(fs)
    n = 2
    for f in freqs:
        n = math.lcm(n, (_q(f) / fs).denominator)
    return n * max(1, math.ceil(minimum / n))


def sampled(components: Sequence[tuple], fs, n: int) -> np.ndarray:
    """x[n] = sum Re{c exp(j 2 pi f n / fs)}, each phase reduced exactly: angle = 2 pi ((p n) mod q) / q."""
    fs = _q(fs)
    idx = np.arange(n, dtype=np.int64)
    x = np.zeros(n)
    for f, c in components:
        r = _q(f) / fs
        p, q = r.numerator, r.denominator
        k = (p % q) * idx % q                         # exact integer phase reduction (no overflow for q < 2**31)
        ang = 2.0 * np.pi * k / q
        c = complex(c)
        x += c.real * np.cos(ang) - c.imag * np.sin(ang)
    return x


def dft_line(x: np.ndarray, fa, fs) -> complex:
    """Complex cosine-phase line amplitude at the observed frequency fa (a bin of the record), by a direct sum."""
    fs, fa = _q(fs), _q(fa)
    n = x.size
    b = fa / fs * n
    if b.denominator != 1:
        raise ValueError(f"{fa} Hz is not a bin of a {n}-sample record at {fs} Hz")
    b = int(b)
    idx = np.arange(n, dtype=np.int64)
    ang = 2.0 * np.pi * ((b * idx) % n) / n          # exact integer reduction of the DFT kernel's phase
    X = complex(np.sum(x * np.cos(ang)), -np.sum(x * np.sin(ang)))
    return X / n if (b == 0 or 2 * b == n) else 2.0 * X / n


def predicted_lines(components: Sequence[tuple], fs, n: int | None = None) -> dict[Fraction, complex]:
    """Observed lines of a set of real components (f, c) by brute force: sample and evaluate the DFT at every
    zone-reflected frequency."""
    fs = _q(fs)
    n = n or coherent_length([f for f, _ in components], fs)
    x = sampled(components, fs, n)
    return {fa: dft_line(x, fa, fs) for fa in sorted({zone_fold(f, fs)[0] for f, _ in components})}
