"""Memoryless nonlinear fixtures with exactly known harmonics (M2.5; interface spec section 6).

CHARACTERISTIC fixtures only (Heritage DSP Protection Policy, pre-registration section 2, class I): each function
is a declared model of intentional behaviour (waveshaping polynomial, saturation by hard clipping, bit reduction by
a uniform quantiser). A measurement of one of them is compared with the declared model; a large distortion is not a
failure. Defect fixtures (class D) live in dsp_lab.signals.nonlinear_defects and are never mixed with these.

Every fixture has an entry in ``SPEC`` (equation, arithmetic, exact harmonics, class). Input and output units are
equal (a memoryless map of sample values). Drive convention (C3): x[n] = A cos(2 pi c n / N + phi), frame origin
n = 0, so the output lines are c_k = b_k e^{j k phi} with b_k the cosine coefficients of g(A cos u).
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Sequence

import numpy as np

from dsp_lab import errors
from dsp_lab.errors import MeasurementError

# Proposed code (interface spec 0.1); not yet registered in dsp_lab.errors (protected file).
NONLINEAR_PLAN_INFEASIBLE = "NONLINEAR_PLAN_INFEASIBLE"

CHARACTERISTIC = "characteristic"

#: Declared model of every fixture in this module.
SPEC: dict[str, dict[str, str]] = {
    "coherent_tone": {
        "equation": "x[n] = A cos(2 pi ((c n) mod N) / N + phi), n = 0..N-1",
        "arithmetic": "float64; phase reduced exactly in integers before the float division",
        "harmonics": "one line at f0 = c fs / N with c_1 = A e^{j phi}",
        "class": CHARACTERISTIC,
    },
    "polynomial": {
        "equation": "y = sum_n a_n x^n",
        "arithmetic": "float64, Horner from the highest degree",
        "harmonics": "exact (Chebyshev): b_k = sum_{n>=k, n-k even} a_n A^n 2^{1-n} C(n, (n-k)/2), "
                     "b_0 = sum_{n even} a_n A^n 2^{-n} C(n, n/2); zero above the degree",
        "class": CHARACTERISTIC,
    },
    "hard_clip": {
        "equation": "y = min(max(x, -c_minus), c_plus); symmetric when c_minus = c_plus; one-sided when "
                    "c_minus = inf",
        "arithmetic": "float64 comparisons; exact (no rounding)",
        "harmonics": "exact closed form of the clipped cosine (kink class, |b_k| <= V / (pi k^2)); the sampled "
                     "record also holds the folded orders m N +- k",
        "class": CHARACTERISTIC,
    },
    "quantiser_mid_tread": {
        "equation": "y = step * floor(x / step + 1/2) (levels m step, thresholds (m + 1/2) step; 0 is a level)",
        "arithmetic": "float64; exact when step is a power of two and |x| < 2^52 step",
        "harmonics": "exact staircase closed form b_k = (2 / (pi k)) sum_i h_i sin(k t_i) (jump class)",
        "class": CHARACTERISTIC,
    },
    "quantiser_mid_rise": {
        "equation": "y = step * (floor(x / step) + 1/2) (levels (m + 1/2) step, thresholds m step; 0 is a "
                    "threshold)",
        "arithmetic": "float64; exact when step is a power of two and |x| < 2^52 step",
        "harmonics": "exact staircase closed form b_k = (2 / (pi k)) sum_i h_i sin(k t_i) (jump class)",
        "class": CHARACTERISTIC,
    },
}

QUANTISER_RULES = ("mid-tread", "mid-rise")


def _array(x: Any, name: str = "x") -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim != 1:
        raise MeasurementError(errors.BAD_SHAPE, f"{name} must be one-dimensional")
    if not np.all(np.isfinite(a)):
        raise MeasurementError(errors.NON_FINITE, f"{name} contains non-finite samples")
    return a


def _positive_int(v: Any, name: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"{name} must be an integer >= 1, got {v!r}")
    return v


def coherent_tone_plan(fs: Any, n: int, cycles: int) -> dict[str, Any]:
    """Plan of a coherent tone: f0 = cycles * fs / n exactly (Hz), 0 < f0 < fs / 2.

    ``coprime`` states gcd(cycles, n) = 1 (then distinct orders below n / 2 never collide). The record is a plan,
    not a signal; :func:`coherent_tone` makes the samples."""
    if isinstance(fs, bool) or not isinstance(fs, (int, Fraction)) or fs <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"fs must be a positive exact rational, got {fs!r}")
    n = _positive_int(n, "n")
    cycles = _positive_int(cycles, "cycles")
    if 2 * cycles >= n:
        raise MeasurementError(errors.BAD_ARGUMENT, f"cycles = {cycles} must be below n / 2 = {n / 2}")
    f0 = Fraction(cycles) * Fraction(fs) / n
    return {"fs_hz": Fraction(fs), "n": n, "cycles": cycles, "f0_hz": f0, "coherent": True,
            "coprime": math.gcd(cycles, n) == 1, "phase_convention": "cosine, frame origin n = 0 (C3)"}


def coherent_tone(n: int, cycles: int, amplitude: float = 1.0, phase_rad: float = 0.0) -> np.ndarray:
    """x[n] = A cos(2 pi ((c n) mod N) / N + phi) (SPEC['coherent_tone'])."""
    n = _positive_int(n, "n")
    cycles = _positive_int(cycles, "cycles")
    a, ph = float(amplitude), float(phase_rad)
    if not (math.isfinite(a) and math.isfinite(ph)):
        raise MeasurementError(errors.BAD_ARGUMENT, "amplitude and phase_rad must be finite")
    k = (cycles * np.arange(n, dtype=np.int64)) % n
    return a * np.cos(2.0 * np.pi * (k / n) + ph)


def polynomial(x: Any, coefficients: Sequence[float]) -> np.ndarray:
    """y = sum_n a_n x^n, coefficients [a_0, ..., a_D] (SPEC['polynomial'])."""
    x = _array(x)
    c = [float(v) for v in coefficients]
    if not c or not all(math.isfinite(v) for v in c):
        raise MeasurementError(errors.BAD_ARGUMENT, "coefficients must be a non-empty finite sequence")
    y = np.full_like(x, c[-1])
    for a in reversed(c[:-1]):
        y = y * x + a
    return y


def hard_clip(x: Any, c_plus: float, c_minus: float | None = None) -> np.ndarray:
    """y = min(max(x, -c_minus), c_plus) (SPEC['hard_clip']). ``c_minus=None`` means symmetric (c_minus =
    c_plus); ``math.inf`` on either side means that side does not clip. An intentional saturation characteristic."""
    x = _array(x)
    cp = float(c_plus)
    cm = cp if c_minus is None else float(c_minus)
    if math.isnan(cp) or math.isnan(cm) or -cm > cp:
        raise MeasurementError(errors.BAD_ARGUMENT, f"clip levels need -c_minus <= c_plus, got ({cp}, {cm})")
    return np.minimum(np.maximum(x, -cm), cp)


def _step(step: Any) -> float:
    q = float(step)
    if not math.isfinite(q) or q <= 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"step must be finite and > 0, got {step!r}")
    return q


def quantiser_mid_tread(x: Any, step: float) -> np.ndarray:
    """y = step * floor(x / step + 1/2) (SPEC['quantiser_mid_tread']): zero is an output level."""
    q = _step(step)
    return q * np.floor(_array(x) / q + 0.5)


def quantiser_mid_rise(x: Any, step: float) -> np.ndarray:
    """y = step * (floor(x / step) + 1/2) (SPEC['quantiser_mid_rise']): zero is a threshold, never an output."""
    q = _step(step)
    return q * (np.floor(_array(x) / q) + 0.5)


def quantiser(x: Any, step: float, rule: str) -> np.ndarray:
    """Uniform quantiser with a declared rule ('mid-tread' or 'mid-rise'); bit reduction as a characteristic."""
    if rule == "mid-tread":
        return quantiser_mid_tread(x, step)
    if rule == "mid-rise":
        return quantiser_mid_rise(x, step)
    raise MeasurementError(errors.BAD_ARGUMENT, f"rule must be one of {QUANTISER_RULES}, got {rule!r}")


def threshold_distance(x: Any, step: float, rule: str) -> float:
    """Smallest distance (input units) of any sample of x from a threshold of the declared quantiser. A fixture
    generator requires it to be at least 1e-9 (pre-registration R2-2(n)), so that float64 rounding of x cannot move
    a sample across a threshold."""
    q = _step(step)
    if rule not in QUANTISER_RULES:
        raise MeasurementError(errors.BAD_ARGUMENT, f"rule must be one of {QUANTISER_RULES}, got {rule!r}")
    u = _array(x) / q - (0.5 if rule == "mid-tread" else 0.0)
    return float(np.min(np.abs(u - np.round(u))) * q) if u.size else math.inf


# ------------------------------------------------------------------------------- two-tone drive (increment 2)

#: Declared models of the fixtures added in increment 2. Kept apart from SPEC, whose key set is pinned by the
#: increment-1 tests (which must pass unchanged); same fields, same class.
SPEC_INCREMENT_2: dict[str, dict[str, str]] = {}

SPEC_INCREMENT_2["coherent_two_tone"] = {
    "equation": "x[n] = A1 cos(2 pi ((c1 n) mod N) / N + phi1) + A2 cos(2 pi ((c2 n) mod N) / N + phi2)",
    "arithmetic": "float64; each phase reduced exactly in integers before the float division",
    "harmonics": "two lines, c(f1) = A1 e^{j phi1} at f1 = c1 fs / N and c(f2) = A2 e^{j phi2} at f2 = c2 fs / N. "
                 "Through a polynomial g the product (m1, m2) at m1 f1 + m2 f2 is exactly "
                 "2 E(m1, m2) e^{j (m1 phi1 + m2 phi2)}, E the coefficient of z1^m1 z2^m2 in "
                 "g((A1/2)(z1 + 1/z1) + (A2/2)(z2 + 1/z2)); (0, 0) is E(0, 0)",
    "class": CHARACTERISTIC,
}


def _observed_bin(b: int, n: int) -> int:
    """Bin in 0..n/2 at which the sampled real line of (unfolded) bin b is observed."""
    r = b % n
    return min(r, n - r)


def coherent_two_tone_plan(fs: Any, n: int, cycles1: int, cycles2: int, max_order: int) -> dict[str, Any]:
    """Plan of a coherent two-tone drive: f_i = cycles_i * fs / n exactly (Hz), 0 < f_i < fs / 2, f1 != f2.

    Every product (m1, m2) with |m1| + |m2| <= max_order (one representative per conjugate pair, plus (0, 0)) is
    placed at its observed bin min(b mod n, n - b mod n), b = m1 c1 + m2 c2, in integer arithmetic. The plan is
    refused (NONLINEAR_PLAN_INFEASIBLE) if a tone shares its observed bin with another product; other collisions
    are listed in ``collisions`` (groups of [m1, m2]) and are a property of the layout, not a fault."""
    if isinstance(fs, bool) or not isinstance(fs, (int, Fraction)) or fs <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"fs must be a positive exact rational, got {fs!r}")
    n = _positive_int(n, "n")
    c1, c2 = _positive_int(cycles1, "cycles1"), _positive_int(cycles2, "cycles2")
    if isinstance(max_order, bool) or not isinstance(max_order, int) or max_order < 2:
        raise MeasurementError(errors.BAD_ARGUMENT, f"max_order must be an integer >= 2, got {max_order!r}")
    if c1 == c2 or 2 * c1 >= n or 2 * c2 >= n:
        raise MeasurementError(errors.BAD_ARGUMENT, f"cycles must differ and lie below n / 2 = {n / 2}, got "
                                                    f"({c1}, {c2})")
    by_bin: dict[int, list[list[int]]] = {}
    for m1 in range(-max_order, max_order + 1):
        for m2 in range(-(max_order - abs(m1)), max_order - abs(m1) + 1):
            b = m1 * c1 + m2 * c2
            if (m1, m2) != (0, 0) and (b < 0 or (b == 0 and (m1 < 0 or (m1 == 0 and m2 < 0)))):
                continue
            by_bin.setdefault(_observed_bin(b, n), []).append([m1, m2])
    collisions = [sorted(g) for _, g in sorted(by_bin.items()) if len(g) > 1]
    for tone in ([1, 0], [0, 1]):
        for g in collisions:
            if tone in g:
                raise MeasurementError(NONLINEAR_PLAN_INFEASIBLE, f"the tone {tone} shares its observed bin with "
                                                                  f"the products {g}", collision=g)
    return {"fs_hz": Fraction(fs), "n": n, "cycles1": c1, "cycles2": c2, "max_order": max_order,
            "f1_hz": Fraction(c1) * Fraction(fs) / n, "f2_hz": Fraction(c2) * Fraction(fs) / n, "coherent": True,
            "collisions": collisions, "phase_convention": "cosine, frame origin n = 0 (C3)"}


def coherent_two_tone(n: int, cycles1: int, cycles2: int, amplitude1: float = 1.0, amplitude2: float = 1.0,
                      phase1_rad: float = 0.0, phase2_rad: float = 0.0) -> np.ndarray:
    """Sum of two coherent tones (SPEC_INCREMENT_2['coherent_two_tone'])."""
    return (coherent_tone(n, cycles1, amplitude1, phase1_rad) + coherent_tone(n, cycles2, amplitude2, phase2_rad))


# ------------------------------------------------------- F-NL-04 and H-NL-03 characteristic fixtures (increment 2)

SPEC_INCREMENT_2["tanh_saturation"] = {
    "equation": "y = tanh(drive (x + bias)) - tanh(drive bias)",
    "arithmetic": "float64 (libm tanh)",
    "harmonics": "analytic class: geometric decay at rate asinh(pi / (2 drive A)) for bias = 0; converged "
                 "reference values with a record (no closed form); odd orders only for bias = 0",
    "class": CHARACTERISTIC,
}
SPEC_INCREMENT_2["clipped_quantiser"] = {
    "equation": "y = Q(min(max(x, -clip), clip)), Q the declared uniform quantiser (mid-tread or mid-rise)",
    "arithmetic": "float64; exact when step is a power of two",
    "harmonics": "staircase (jump class) of the quantiser levels reached below the clip level",
    "class": CHARACTERISTIC,
}


def tanh_saturation(x: Any, drive: float, bias: float = 0.0) -> np.ndarray:
    """y = tanh(drive (x + bias)) - tanh(drive bias) (SPEC_INCREMENT_2['tanh_saturation'], F-NL-04): an intentional
    saturation characteristic; ``bias`` (input units) makes it asymmetric."""
    x = _array(x)
    d, b = float(drive), float(bias)
    if not (math.isfinite(d) and d > 0.0 and math.isfinite(b)):
        raise MeasurementError(errors.BAD_ARGUMENT, f"drive must be finite and > 0 and bias finite, got ({d}, {b})")
    return np.tanh(d * (x + b)) - math.tanh(d * b)


def clipped_quantiser(x: Any, clip: float, step: float, rule: str = "mid-tread") -> np.ndarray:
    """Uniform quantiser after a symmetric input clip (SPEC_INCREMENT_2['clipped_quantiser'], H-NL-03): a sampler-era
    converter characteristic."""
    c = float(clip)
    if not math.isfinite(c) or c <= 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"clip must be finite and > 0, got {clip!r}")
    return quantiser(hard_clip(x, c), step, rule)
