"""Phase conventions (contracts C3, C17; shared infrastructure owned by the integration authority, C13).

Cosine phase: x(t) = Re{c e^{j 2 pi f t}} = |c| cos(2 pi f t + arg c). Sine phase (M1 harmonic fit): A sin(2 pi f t +
phi_sin) with phi_sin = arg c + pi/2. Wrapped phases lie in (-pi, pi]. Relative harmonic (shape) phase:
psi_k = arg c_k - k arg c_1 (cosine phase), invariant to a time shift; 0 or pi for a memoryless device driven by a
cosine. In sine phase the same quantity carries the offset (k - 1) pi / 2; the two are never mixed.

Every function is exact up to float64 rounding (exactness class: exact). NumPy and the standard library only; the
wrap is computed by its defining formula, not by numpy.angle.
"""
from __future__ import annotations

import math

TWO_PI = 2.0 * math.pi


def wrap(phi: float) -> float:
    """phi reduced to (-pi, pi]: phi - 2 pi ceil((phi - pi) / (2 pi))."""
    if not math.isfinite(phi):
        raise ValueError(f"phase {phi!r} is not finite")
    w = phi - TWO_PI * math.ceil((phi - math.pi) / TWO_PI)
    return math.pi if w <= -math.pi else w          # rounding can land on -pi: the interval is open there


def cosine_to_sine(phi_cos: float) -> float:
    """phi_sin = phi_cos + pi/2, wrapped."""
    return wrap(phi_cos + math.pi / 2.0)


def sine_to_cosine(phi_sin: float) -> float:
    """phi_cos = phi_sin - pi/2, wrapped."""
    return wrap(phi_sin - math.pi / 2.0)


def relative_phase_cos(phi_k: float, phi_1: float, k: int) -> float:
    """psi_k = phi_k - k phi_1 (cosine phase), wrapped; field relative_phase_cos_rad."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be an integer >= 1")
    return wrap(phi_k - k * phi_1)


def delayed(phi_cos: float, f_hz: float, delay_s: float) -> float:
    """Cosine phase of a component at f after a delay tau: x(t - tau) has phase phi - 2 pi f tau, wrapped."""
    return wrap(phi_cos - TWO_PI * f_hz * delay_s)
