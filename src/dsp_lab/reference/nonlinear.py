"""Independent references for memoryless nonlinear processing of sinusoids (M2.5; contract C13).

Owner: the M2.5 workstream (``docs/MATHEMATICAL_CONTRACTS.md`` C13). Other workstreams request additions through the
integration authority.

INDEPENDENCE RULE (C10, C13): this module imports only the standard library, NumPy, ``dsp_lab.reference.analytic``
(for the M1 THD and THD+N definitions, which are referenced, not duplicated) and ``dsp_lab.reference.convergence``
(the shared convergence record and exception, integration authority; round-2 decision on imports within the
reference library). It never imports ``dsp_lab.analysis``,
``dsp_lab.runner``, ``dsp_lab.signals`` or SciPy, and it calls no FFT: DFT-equivalent sums are direct (C1). Every
function is deterministic.

Conventions (every function, unless its docstring says otherwise)
------------------------------------------------------------------
* **Drive.** x(theta) = A cos(theta + phi) with theta = 2 pi f0 t. A >= 0 is the peak amplitude in input units
  (full scale 1.0, C4); phi is in radians.
* **Cosine series.** A memoryless g maps the drive to the even, 2 pi-periodic function of u = theta + phi
      g(A cos u) = b_0 + sum_{k>=1} b_k cos(k u).
  b_0 is the DC value; b_k (k >= 1) is a signed peak amplitude in output units. Functions named
  ``*_cosine_coefficients`` return [b_0, b_1, ..., b_K] for phi = 0.
* **Complex amplitude (C3, C17).** Line k is c_k = b_k e^{j k phi} in y(t) = sum_k Re{c_k e^{j 2 pi k f0 t}}:
  cosine phase, |c_k| the peak amplitude, phase reference t = 0 (theta = 0). c_0 = b_0 is real
  (:func:`complex_amplitudes`). This module returns cosine phase only; the M1 sine phase is arg c + pi/2 (C17).
* **Relative (shape) phase (C17).** psi_k = arg c_k - k arg c_1 (cosine phase, wrapped to (-pi, pi]). For every output
  of this module psi_k is 0 where b_k b_1 > 0 and pi where b_k b_1 < 0, whatever phi is. For a two-tone product
  psi = arg c - m1 arg c(f1) - m2 arg c(f2) is likewise 0 or pi.
* **Frequencies (C2).** Harmonic k lies at k f0. Two-tone products lie at m1 f1 + m2 f2, kept as exact
  ``fractions.Fraction``. Nothing here folds: folding and coherent collision summation belong to
  ``reference/folding.py`` (integration authority).
* **Exactness (C10, C13).** Each public function states one class (:data:`EXACTNESS` lists them all):
    - ``exact``: a closed form or exact rational arithmetic; a float result is correct to rounding;
    - ``certified bound``: a rigorous upper bound (with an outward rounding margin);
    - ``converged with record``: a numerical value returned with a :class:`QuadratureRecord`, which maps onto the
      shared :class:`dsp_lab.reference.convergence.ConvergenceRecord` (one record per line,
      :meth:`QuadratureRecord.to_convergence_records`);
    - ``numerical rule``: the quadrature rule itself, which is not a reference value; its error is bounded by a
      ``certified bound`` function or recorded by a ``converged with record`` function.
* **Smoothness classes (C10, P6).** ``polynomial`` (finite series), ``analytic`` (geometric decay at the strip
  half-width eta), ``kink`` (continuous, derivative of bounded variation V: |b_k| <= V/(pi k^2)) and ``jump``
  (bounded variation V: |b_k| <= V/(pi k)). For kinks and jumps successive differences alone are never accepted as
  a convergence record (P6); this module gives closed forms and a-priori bounds for them instead.

Provenance
----------
* cos^n u = 2^-n sum_j C(n, j) cos((n - 2j) u), the binomial expansion of ((e^{ju} + e^{-ju})/2)^n, i.e. the
  Chebyshev expansion x^n = 2^{1-n} sum' C(n, (n-k)/2) T_k(x) with T_k(cos u) = cos k u. Standard.
* Hard clip: clip(x) = x - (x - c+)_+ + (-c- - x)_+; the pulse coefficients follow from elementary integrals
  (``docs/M2_5_IMPLEMENTATION_PLAN.md`` N3.2, verified in round 1, V2). Integration by parts gives
  p_k = (2A/(pi k)) integral_0^t sin(u) sin(k u) du, used here in a cancellation-free form.
* Tail bounds: two integrations by parts give |b_k| <= V/(pi k^2) for a derivative of total variation V, one gives
  |b_k| <= V/(pi k) for a function of total variation V (Zygmund, Trigonometric Series, ch. II; standard).
* Periodic trapezoidal rule for analytic integrands: geometric convergence at the strip half-width (Trefethen and
  Weideman, SIAM Review 56(3), 2014). The strip half-width of g(A cos u) is the Bernstein-ellipse parameter
  acosh((|z/A - 1| + |z/A + 1|)/2) of the nearest singularity z of g.
* Koksma's inequality (1D): |mean of f over N points - integral| <= V(f) D*_N, with star discrepancy
  D*_N = (1/2 + |delta - 1/2|)/N for the points (n + delta)/N (Kuipers and Niederreiter, Uniform Distribution of
  Sequences, ch. 2; standard).
* Two-tone products: the multinomial theorem applied to (A1 (e^{ju1} + e^{-ju1})/2 + A2 (e^{ju2} + e^{-ju2})/2)^n
  (plan N3.4, verified in round 1, V3).
* ADAA1 (first-order antiderivative antialiasing; Parker, Zavalishin and Le Bivic 2016; Bilbao, Esqueda, Parker and
  Valimaki 2017): y[n] = (F(x[n]) - F(x[n-1]))/(x[n] - x[n-1]) with F' = f. For a polynomial f the divided
  difference is the exact symmetric polynomial sum_n a_n/(n+1) sum_i x[n]^i x[n-1]^(n-i); for f(x) = x it is the
  two-tap mean, H = (1 + e^{-j omega})/2 (plan N3.7, verified in round 1, V8).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from math import comb, factorial
from numbers import Rational
from typing import Callable, Sequence

import numpy as np

import dsp_lab.reference.convergence as _conv
from dsp_lab.reference.analytic import thd_ratio, thdn_ratio_deterministic

EXACT = "exact"
CERTIFIED_BOUND = "certified bound"
CONVERGED = "converged with record"
NUMERICAL_RULE = "numerical rule"

#: Outward relative margin applied to certified bounds, which are evaluated in float64 (a few roundings each).
_BOUND_MARGIN = 1e-12
_EPS = np.finfo(np.float64).eps


#: The shared exception (round-2 decision of the integration authority): this name is the class
#: :class:`dsp_lab.reference.convergence.ReferenceNotConverged` itself, an ArithmeticError carrying ``code`` =
#: "REFERENCE_NOT_CONVERGED" (C9, P1) and, when available, the failed shared ConvergenceRecord in ``record``.
#: Kept here so that ``nonlinear.ReferenceNotConverged`` stays a public name.
ReferenceNotConverged = _conv.ReferenceNotConverged
assert CONVERGED == _conv.CONVERGED and CERTIFIED_BOUND == _conv.CERTIFIED and EXACT == _conv.EXACT


# ----------------------------------------------------------------------------------------------- input helpers

def _fraction(value, name: str) -> Fraction:
    """Exact conversion of an int, Fraction or float (a float converts to its exact binary value)."""
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a number, not bool")
    if isinstance(value, (int, Fraction)):
        return Fraction(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite")
        return Fraction(value)
    if isinstance(value, Rational):
        return Fraction(value.numerator, value.denominator)
    raise TypeError(f"{name} must be int, Fraction or float, not {type(value).__name__}")


def _frequency(value, name: str) -> Fraction:
    """C2: frequencies are exact rationals. Floats are rejected so that no rounded value enters a plan."""
    if isinstance(value, bool) or not isinstance(value, (int, Rational)):
        raise TypeError(f"{name} must be an int or fractions.Fraction (C2), not {type(value).__name__}")
    f = Fraction(value.numerator, value.denominator) if not isinstance(value, int) else Fraction(value)
    if f <= 0:
        raise ValueError(f"{name} must be positive")
    return f


def _amplitude(value, name: str = "amplitude") -> float:
    a = float(value)
    if not math.isfinite(a) or a < 0.0:
        raise ValueError(f"{name} must be finite and >= 0")
    return a


def _order(max_order, name: str = "max_order") -> int:
    if isinstance(max_order, bool) or not isinstance(max_order, (int, np.integer)) or max_order < 0:
        raise ValueError(f"{name} must be an integer >= 0")
    return int(max_order)


def _poly_fractions(poly_coeffs: Sequence) -> list[Fraction]:
    coeffs = [_fraction(a, f"poly_coeffs[{n}]") for n, a in enumerate(poly_coeffs)]
    if not coeffs:
        raise ValueError("poly_coeffs must contain at least one coefficient (a_0)")
    return coeffs


# ------------------------------------------------------------------------------------------ complex amplitudes

def complex_amplitudes(cosine_coefficients: Sequence, phase_rad: float = 0.0) -> list[complex]:
    """Cosine-phase complex amplitudes c_k = b_k e^{j k phi} (C3) of g(A cos(theta + phi)).

    Input: [b_0, ..., b_K] (output units; floats, ints or Fractions) for the drive A cos theta.
    Output: [c_0, ..., c_K] with c_0 = b_0 (real) and y(t) = sum_k Re{c_k e^{j 2 pi k f0 t}}; |c_k| is the peak
    amplitude and arg c_k the cosine phase at t = 0, in radians. psi_k = arg c_k - k arg c_1 equals arg b_k - k arg b_1,
    i.e. 0 or pi (C17).

    Exactness: exact (to rounding of cos and sin of k phi).
    """
    phi = float(phase_rad)
    if not math.isfinite(phi):
        raise ValueError("phase_rad must be finite")
    out = []
    for k, b in enumerate(cosine_coefficients):
        bf = float(b)
        if k == 0:
            out.append(complex(bf, 0.0))
            continue
        arg = math.remainder(k * phi, 2.0 * math.pi)
        out.append(complex(bf * math.cos(arg), bf * math.sin(arg)))
    return out


# ------------------------------------------------------------------------------------ polynomial (Chebyshev)

def _cos_power_weight(n: int, j: int) -> Fraction:
    """Weight of cos((n - 2j) u) in cos^n u: C(n, j) / 2^n (binomial expansion)."""
    return Fraction(comb(n, j), 1 << n)


def chebyshev_cosine_coefficients(poly_coeffs: Sequence, amplitude) -> list[Fraction]:
    """Exact cosine coefficients [b_0, ..., b_D] of g(A cos u) for the polynomial g(x) = sum_n a_n x^n.

    Units: a_n in output units per input unit^n; A (peak, input units) and every b_k in output units. D = len - 1.
    Formula (Chebyshev expansion of x^n): b_k = sum_{n >= k, n - k even} a_n A^n 2^{1-n} C(n, (n-k)/2) for k >= 1 and
    b_0 = sum_{n even} a_n A^n 2^{-n} C(n, n/2) (the DC shift). Orders above D are exactly zero.
    Phase: phi = 0 (use :func:`complex_amplitudes` for c_k = b_k e^{jk phi}). Every b_k is real, so psi_k is 0 or pi.
    Inputs may be int, Fraction or float; a float converts to its exact binary value, and the arithmetic is exact
    rational. A may be negative (A cos u with A < 0 is |A| cos(u + pi)).

    Exactness: exact (rational).
    """
    coeffs = _poly_fractions(poly_coeffs)
    amp = _fraction(amplitude, "amplitude")
    b = [Fraction(0)] * len(coeffs)
    for n, a_n in enumerate(coeffs):
        if a_n == 0:
            continue
        scale = a_n * amp ** n
        for j in range(n + 1):
            # terms j and n - j give the same |n - 2j|; k = 0 (n even) occurs once
            b[abs(n - 2 * j)] += scale * _cos_power_weight(n, j)
    return b


def chebyshev_t_power_coefficients(n: int) -> list[int]:
    """Power-basis coefficients [t_0, ..., t_n] of the Chebyshev polynomial T_n (T_n(cos u) = cos n u).

    Recurrence T_{m+1} = 2x T_m - T_{m-1}. Dimensionless integers. Driven at A = 1, g = T_n gives the pure n-th
    harmonic b_n = 1 (the Chebyshev waveshaper); at A != 1 it does not (plan N3.1). Units: dimensionless (T_n maps
    [-1, 1] to [-1, 1]). Phase: not applicable (a curve, not a line).

    Exactness: exact (integer).
    """
    n = _order(n, "n")
    t0, t1 = [1], [0, 1]
    if n == 0:
        return t0
    for _ in range(n - 1):
        t2 = [0] + [2 * c for c in t1]
        for i, c in enumerate(t0):
            t2[i] -= c
        t0, t1 = t1, t2
    return t1


# ---------------------------------------------------------------------------------------------- crossing angle

def _crossing_angle(level: float, amplitude: float) -> float:
    """t = arccos(clamp(level/A, -1, 1)) in [0, pi]: the half-width of the arc of u where A cos u > level.

    Near |level| = A the half-angle form t = 2 asin(sqrt((A - level)/(2A))) is used (A - level is exact there), so
    that t keeps its relative accuracy as the clip or threshold level approaches the peak."""
    if level >= amplitude:
        return 0.0
    if level <= -amplitude:
        return math.pi
    if level >= 0.0:
        return 2.0 * math.asin(math.sqrt((amplitude - level) / (2.0 * amplitude)))
    return math.pi - 2.0 * math.asin(math.sqrt((amplitude + level) / (2.0 * amplitude)))


def _sin_series_difference(k: int, t: float) -> float:
    """sin((k-1)t)/(k-1) - sin((k+1)t)/(k+1) for k >= 2.

    For (k+1) t <= 1 the power series sum_{i>=1} (-1)^i t^{2i+1} [(k-1)^{2i} - (k+1)^{2i}]/(2i+1)! is summed (the
    i = 0 terms cancel exactly, so no cancellation remains); otherwise the closed form is used."""
    if (k + 1) * t > 1.0:
        return math.sin((k - 1) * t) / (k - 1) - math.sin((k + 1) * t) / (k + 1)
    total = []
    t2 = t * t
    power = t  # t^{2i+1}
    fact = 1  # (2i+1)!
    for i in range(1, 40):
        power *= t2
        fact *= (2 * i) * (2 * i + 1)
        coeff = (k - 1) ** (2 * i) - (k + 1) ** (2 * i)  # exact integer
        term = (-1) ** i * power * (coeff / fact)
        total.append(term)
        if abs(term) <= 1e-18 * abs(total[0]):
            break
    return math.fsum(total)


def _pulse_dc(amplitude: float, t: float) -> float:
    """p_0 = (A/pi)(sin t - t cos t), mean of (A cos u - A cos t)_+; series for small t."""
    if t > 0.5:
        return amplitude / math.pi * (math.sin(t) - t * math.cos(t))
    # sin t - t cos t = sum_{i>=1} (-1)^{i+1} 2i t^{2i+1}/(2i+1)!
    terms, power, fact = [], t, 1
    for i in range(1, 30):
        power *= t * t
        fact *= (2 * i) * (2 * i + 1)
        terms.append((-1) ** (i + 1) * 2 * i * power / fact)
    return amplitude / math.pi * math.fsum(terms)


def _pulse_fundamental(amplitude: float, t: float) -> float:
    """p_1 = (A/pi)(t - sin t cos t); series for small t."""
    if t > 0.5:
        return amplitude / math.pi * (t - math.sin(t) * math.cos(t))
    # t - sin(2t)/2 = sum_{i>=1} (-1)^{i+1} 4^i t^{2i+1}/(2i+1)!
    terms, power, fact = [], t, 1
    for i in range(1, 30):
        power *= t * t
        fact *= (2 * i) * (2 * i + 1)
        terms.append((-1) ** (i + 1) * (4 ** i) * power / fact)
    return amplitude / math.pi * math.fsum(terms)


def _pulse_coefficients(amplitude: float, level: float, max_order: int) -> list[float]:
    """Cosine coefficients p_0..p_K of the pulse (A cos u - level)_+ (input units).

    For level >= A the pulse is 0. For level <= -A it is the whole of A cos u - level (p_0 = -level, p_1 = A).
    Otherwise, with t = arccos(level/A): p_0 = (A/pi)(sin t - t cos t), p_1 = (A/pi)(t - sin t cos t),
    p_k = (A/(pi k)) [sin((k-1)t)/(k-1) - sin((k+1)t)/(k+1)] for k >= 2."""
    out = [0.0] * (max_order + 1)
    if level >= amplitude:
        return out
    if level <= -amplitude:
        out[0] = -level
        if max_order >= 1:
            out[1] = amplitude
        return out
    t = _crossing_angle(level, amplitude)
    out[0] = _pulse_dc(amplitude, t)
    if max_order >= 1:
        out[1] = _pulse_fundamental(amplitude, t)
    for k in range(2, max_order + 1):
        out[k] = amplitude / (math.pi * k) * _sin_series_difference(k, t)
    return out


def _negative_side_sign(k: int) -> int:
    """(-1)^k: the lower pulse (-c- - A cos u)_+ is the upper-pulse shape shifted by pi in u."""
    return -1 if k % 2 else 1


def _check_clip_levels(c_plus: float, c_minus: float) -> tuple[float, float]:
    cp, cm = float(c_plus), float(c_minus)
    if math.isnan(cp) or math.isnan(cm):
        raise ValueError("clip levels must not be NaN")
    if -cm > cp:
        raise ValueError("the lower clip level -c_minus must not exceed the upper level c_plus")
    return cp, cm


def clip_cosine_coefficients(amplitude, c_plus, c_minus, max_order: int) -> list[float]:
    """Closed-form cosine coefficients [b_0, ..., b_K] of the hard-clipped sine clip(A cos u).

    clip(x) = min(max(x, -c_minus), c_plus): upper level c_plus, lower level -c_minus (input units; either may be
    ``math.inf``; -c_minus <= c_plus; a level may lie on the other side of zero). Covers symmetric (c_plus = c_minus),
    asymmetric and one-sided (``c_minus = math.inf``) clipping. A >= 0 is the peak input; b_k is in output (= input)
    units, b_0 the DC shift.
    Formula: with p_k(c) the coefficients of the pulse (A cos u - c)_+ (``_pulse_coefficients``),
        b_0 = -p_0(c_plus) + p_0(c_minus),  b_1 = A - p_1(c_plus) - p_1(c_minus),
        b_k = -p_k(c_plus) + (-1)^k p_k(c_minus)  (k >= 2).
    Symmetric clipping has b_k = 0 for even k. With no clipping (both levels >= A) b = [0, A, 0, ...] exactly.
    Phase: phi = 0; real b_k, so psi_k is 0 or pi (C17).
    Decay: smoothness class ``kink``; |b_k| <= V/(pi k^2) with V = :func:`clip_derivative_variation` <= 4A.
    Accuracy: series forms near t = 0 keep each line's relative accuracy as a level approaches the peak.

    Exactness: exact (closed form).
    """
    amp = _amplitude(amplitude)
    cp, cm = _check_clip_levels(c_plus, c_minus)
    kmax = _order(max_order)
    if amp == 0.0 or cp == -cm:
        out = [0.0] * (kmax + 1)   # zero drive, or the two levels meet: constant output
        out[0] = min(max(0.0, -cm), cp)
        return out
    upper = _pulse_coefficients(amp, cp, kmax)
    lower = _pulse_coefficients(amp, cm, kmax)
    out = [-upper[0] + lower[0]]
    for k in range(1, kmax + 1):
        if k == 1:
            out.append(math.fsum([amp, -upper[1], _negative_side_sign(1) * lower[1]]))
        else:
            out.append(-upper[k] + _negative_side_sign(k) * lower[k])
    return out


def clip_mean_square(amplitude, c_plus, c_minus) -> float:
    """Mean square over one period of clip(A cos u) (output units squared): b_0^2 + sum_{k>=1} b_k^2/2 (Parseval).

    Closed form: with t+ = arccos(c_plus/A), t- = arccos(c_minus/A) (clamped to [0, pi]),
        MS = (1/pi) [c_plus^2 t+ + c_minus^2 t- + A^2 (u/2 + sin(2u)/4) from u = t+ to pi - t-].
    Used for the full-order THD and the exact power above any truncation order (:func:`harmonic_tail_power`).
    Phase: independent of the drive phase phi (a time average).

    Exactness: exact (closed form).
    """
    amp = _amplitude(amplitude)
    cp, cm = _check_clip_levels(c_plus, c_minus)
    if amp == 0.0 or cp == -cm:
        return min(max(0.0, -cm), cp) ** 2
    tp = _crossing_angle(cp, amp)
    tm = _crossing_angle(cm, amp)
    lo, hi = tp, math.pi - tm
    parts = []
    if tp > 0.0:
        parts.append(cp * cp * tp)
    if tm > 0.0:
        parts.append(cm * cm * tm)
    if hi > lo:
        parts.append(amp * amp * ((hi - lo) / 2.0 + (math.sin(2.0 * hi) - math.sin(2.0 * lo)) / 4.0))
    return math.fsum(parts) / math.pi


def clip_derivative_variation(amplitude, c_plus, c_minus) -> float:
    """Total variation V over one period of d/du clip(A cos u) (output units per radian).

    V = 4A when no level lies beyond zero on the far side (t+ and t- <= pi/2); otherwise
    V = 4A max(sin t+, sin t-). Always V <= 4A. It enters the a-priori bounds |b_k| <= V/(pi k^2)
    (:func:`coefficient_decay_bound`) and :func:`kink_trapezoid_error_bound`. Phase: independent of phi.

    Exactness: exact (closed form).
    """
    amp = _amplitude(amplitude)
    cp, cm = _check_clip_levels(c_plus, c_minus)
    if amp == 0.0:
        return 0.0
    tp = _crossing_angle(cp, amp)
    tm = _crossing_angle(cm, amp)
    if tp + tm >= math.pi:  # clip regions meet: constant output
        return 0.0
    if tp <= math.pi / 2.0 and tm <= math.pi / 2.0:
        return 4.0 * amp
    return 4.0 * amp * max(math.sin(tp), math.sin(tm))


# --------------------------------------------------------------------------------------- quantiser staircase

def _check_staircase(thresholds: Sequence[float], levels: Sequence[float]) -> tuple[list[float], list[float]]:
    th = [float(v) for v in thresholds]
    lv = [float(v) for v in levels]
    if len(lv) != len(th) + 1:
        raise ValueError("levels must have exactly one more entry than thresholds")
    if any(not math.isfinite(v) for v in th + lv):
        raise ValueError("thresholds and levels must be finite")
    if any(b <= a for a, b in zip(th, th[1:])):
        raise ValueError("thresholds must be strictly increasing")
    return th, lv


def staircase_cosine_coefficients(thresholds: Sequence[float], levels: Sequence[float], amplitude,
                                  max_order: int) -> list[float]:
    """Cosine coefficients [b_0, ..., b_K] of S(A cos u) for the staircase S (quantisers, bit reduction).

    S(x) = levels[i] for thresholds[i-1] < x < thresholds[i] (levels[0] below thresholds[0], levels[-1] above the
    last threshold); the value at a threshold does not affect the integrals. Input units for thresholds and A, output
    units for levels and b_k. With step heights h_i = levels[i+1] - levels[i] and t_i = arccos(clamp(thr_i/A)):
        b_0 = levels[0] + (1/pi) sum_i h_i t_i,   b_k = (2/(pi k)) sum_i h_i sin(k t_i)  (k >= 1),
    by exact piecewise integration of cos(k u) over the arcs where A cos u exceeds each threshold.
    A = 0 returns S(0), with the half-jump value (C14) if 0 is a threshold.
    Phase: phi = 0; psi_k is 0 or pi. Decay: smoothness class ``jump``; |b_k| <= V/(pi k), with
    V = :func:`staircase_variation`.

    Exactness: exact (closed form).
    """
    th, lv = _check_staircase(thresholds, levels)
    amp = _amplitude(amplitude)
    kmax = _order(max_order)
    out = [0.0] * (kmax + 1)
    if amp == 0.0:
        value = lv[0]
        for i, tau in enumerate(th):
            h = lv[i + 1] - lv[i]
            if tau < 0.0:
                value += h
            elif tau == 0.0:
                value += 0.5 * h
        out[0] = value
        return out
    angles = [_crossing_angle(tau, amp) for tau in th]
    steps = [lv[i + 1] - lv[i] for i in range(len(th))]
    out[0] = lv[0] + math.fsum(h * t for h, t in zip(steps, angles)) / math.pi
    for k in range(1, kmax + 1):
        out[k] = 2.0 / (math.pi * k) * math.fsum(h * math.sin(k * t) for h, t in zip(steps, angles))
    return out


def staircase_mean_square(thresholds: Sequence[float], levels: Sequence[float], amplitude) -> float:
    """Mean square over one period of S(A cos u) (output units squared), by exact piecewise integration:
    MS = (1/pi) sum_i levels[i]^2 (t_{i-1} - t_i), with t_{-1} = pi and t_n = 0 (t_i as in
    :func:`staircase_cosine_coefficients`). Phase: independent of the drive phase phi (a time average).

    Exactness: exact (closed form).
    """
    th, lv = _check_staircase(thresholds, levels)
    amp = _amplitude(amplitude)
    if amp == 0.0:
        return staircase_cosine_coefficients(th, lv, 0.0, 0)[0] ** 2
    edges = [math.pi] + [_crossing_angle(tau, amp) for tau in th] + [0.0]
    return math.fsum(lv[i] ** 2 * (edges[i] - edges[i + 1]) for i in range(len(lv))) / math.pi


def staircase_variation(thresholds: Sequence[float], levels: Sequence[float], amplitude) -> float:
    """Total variation V over one period of S(A cos u) (output units): 2 sum |h_i| over thresholds with |thr| < A,
    plus |h_i| for a threshold at exactly +-A (a single-point half-jump spike, C14). Enters |b_k| <= V/(pi k) and
    :func:`bounded_variation_trapezoid_error_bound`. Phase: independent of phi.

    Exactness: exact.
    """
    th, lv = _check_staircase(thresholds, levels)
    amp = _amplitude(amplitude)
    total = []
    for i, tau in enumerate(th):
        h = abs(lv[i + 1] - lv[i])
        if abs(tau) < amp:
            total.append(2.0 * h)
        elif abs(tau) == amp:
            total.append(h)
    return math.fsum(total)


def uniform_quantiser_staircase(step, amplitude, rule: str = "mid-tread", min_level: float | None = None,
                                max_level: float | None = None) -> tuple[list[float], list[float]]:
    """(thresholds, levels) of a uniform quantiser restricted to the input range [-A, A].

    rule ``mid-tread``: Q(x) = step round(x/step) (levels m step, thresholds (m + 1/2) step);
    rule ``mid-rise``: Q(x) = step (floor(x/step) + 1/2) (levels (m + 1/2) step, thresholds m step).
    Optional saturation clamps the levels to [min_level, max_level] (for example a B-bit converter); steps of zero
    height are removed. Thresholds outside [-A, A] are omitted (they do not change S(A cos u)). Input units for step,
    thresholds and A; output units for levels (equal to input units). For use with
    :func:`staircase_cosine_coefficients`. Phase: not applicable (a curve, not a line).

    Exactness: exact (thresholds and levels are integer multiples of step, rounded once).
    """
    q = float(step)
    if not math.isfinite(q) or q <= 0.0:
        raise ValueError("step must be finite and > 0")
    amp = _amplitude(amplitude)
    if rule == "mid-tread":
        offset_threshold = 0.5
    elif rule == "mid-rise":
        offset_threshold = 0.0
    else:
        raise ValueError("rule must be 'mid-tread' or 'mid-rise'")
    m_lo = math.floor(-amp / q - offset_threshold) - 1
    m_hi = math.ceil(amp / q - offset_threshold) + 1
    kept = [m for m in range(m_lo, m_hi + 1) if -amp <= (m + offset_threshold) * q <= amp]
    if kept:
        # threshold (m + o) step separates the levels (m + o - 1/2) step below and (m + o + 1/2) step above
        thresholds = [(m + offset_threshold) * q for m in kept]
        levels = [(kept[0] + offset_threshold - 0.5) * q] + [(m + offset_threshold + 0.5) * q for m in kept]
    else:
        # Only mid-tread with A < step/2 gets here (mid-rise always has the threshold 0 in [-A, A]):
        # [-A, A] lies inside (-step/2, step/2), whose level is 0.
        thresholds, levels = [], [0.0]
    if min_level is not None or max_level is not None:
        lo = -math.inf if min_level is None else float(min_level)
        hi = math.inf if max_level is None else float(max_level)
        if lo > hi:
            raise ValueError("min_level must not exceed max_level")
        levels = [min(max(v, lo), hi) for v in levels]
        keep = [i for i in range(len(thresholds)) if levels[i + 1] != levels[i]]
        new_levels = [levels[0]] + [levels[i + 1] for i in keep]
        thresholds = [thresholds[i] for i in keep]
        levels = new_levels
    return thresholds, levels


# ------------------------------------------------------------------------------------------- a-priori bounds

def coefficient_decay_bound(variation, k: int, smoothness: str) -> float:
    """A-priori bound on |b_k|, k >= 1 (output units), from the smoothness class (P6):

    * ``kink``: |b_k| <= V/(pi k^2), V the total variation over one period of the derivative d/du g(A cos u)
      (two integrations by parts); for any hard clip V <= 4A (:func:`clip_derivative_variation`);
    * ``jump``: |b_k| <= V/(pi k), V the total variation over one period of g(A cos u)
      (:func:`staircase_variation`).
    Phase: not applicable (bounds the magnitude of a line for any drive phase).

    Exactness: certified bound.
    """
    v = float(variation)
    if not math.isfinite(v) or v < 0.0:
        raise ValueError("variation must be finite and >= 0")
    k = _order(k, "k")
    if k < 1:
        raise ValueError("the decay bound applies to k >= 1")
    if smoothness == "kink":
        bound = v / (math.pi * k * k)
    elif smoothness == "jump":
        bound = v / (math.pi * k)
    else:
        raise ValueError("smoothness must be 'kink' or 'jump'")
    return bound * (1.0 + _BOUND_MARGIN)


def kink_trapezoid_error_bound(derivative_variation, points: int, k: int, terms: int = 2048) -> float:
    """Certified bound on |b_k(L) - b_k| for the L-point periodic trapezoidal rule
    (:func:`periodic_trapezoid_cosine_coefficients`, any grid offset) applied to a ``kink``-class g(A cos u).

    The L-point rule aliases b_{mL+-k} onto b_k, so with |b_j| <= V/(pi j^2):
        k >= 1 (k < L/2): |error| <= (V/pi) sum_{m>=1} [(mL - k)^-2 + (mL + k)^-2],
        k = 0:            |error| <= (V/pi) sum_{m>=1} (mL)^-2 = V pi/(6 L^2).
    The infinite sums are bounded by ``terms`` exact terms plus the integral tail 1/(L(ML -+ k)), and rounded
    outward. V is in output units per radian; the bound is in output units. Phase: not applicable (bounds the
    magnitude of the error for any grid offset and drive phase).

    Exactness: certified bound.
    """
    v = float(derivative_variation)
    if not math.isfinite(v) or v < 0.0:
        raise ValueError("derivative_variation must be finite and >= 0")
    L = _order(points, "points")
    k = _order(k, "k")
    if L < 2 or 2 * k >= L:
        raise ValueError("requires 0 <= k < points/2")
    m_terms = max(int(terms), 1)
    if k == 0:
        s = math.pi ** 2 / (6.0 * L * L)
    else:
        m = np.arange(1, m_terms + 1, dtype=np.float64)
        s = math.fsum((1.0 / (m * L - k) ** 2).tolist()) + math.fsum((1.0 / (m * L + k) ** 2).tolist())
        s += 1.0 / (L * (m_terms * L - k)) + 1.0 / (L * (m_terms * L + k))
    return v / math.pi * s * (1.0 + _BOUND_MARGIN)


def bounded_variation_trapezoid_error_bound(variation, sup_norm, points: int, k: int, offset: float = 0.0) -> float:
    """Certified bound on |b_k(L) - b_k| for the L-point periodic trapezoidal rule on the grid
    u_n = 2 pi (n + offset)/L applied to a ``jump``-class (bounded-variation) g(A cos u), by Koksma's inequality.

    For k = 0: |error| <= V D*; for k >= 1: |error| <= 2 (V + 4 k M) D*, where V is the total variation of g(A cos u)
    over one period (output units), M = sup |g(A cos u)| (output units), 4k bounds the variation of cos(k u) over
    one period, and D* = (1/2 + |delta - 1/2|)/L with delta = offset mod 1. Values sampled exactly on a jump must lie
    between the one-sided limits (the half-jump value of C14 does). The bound is O(1/L): the 1/k coefficient decay of
    a jump makes the aliasing sum diverge, so no alias-sum bound exists for this class. Phase: not applicable
    (bounds a magnitude).

    Exactness: certified bound.
    """
    v, sup = float(variation), float(sup_norm)
    if not (math.isfinite(v) and math.isfinite(sup)) or v < 0.0 or sup < 0.0:
        raise ValueError("variation and sup_norm must be finite and >= 0")
    L = _order(points, "points")
    k = _order(k, "k")
    if L < 1:
        raise ValueError("points must be >= 1")
    delta = float(offset) % 1.0
    d_star = (0.5 + abs(delta - 0.5)) / L
    bound = v * d_star if k == 0 else 2.0 * (v + 4.0 * k * sup) * d_star
    return bound * (1.0 + _BOUND_MARGIN)


# ------------------------------------------------------------------------------------------ quadrature (rule)

def periodic_trapezoid_cosine_coefficients(g: Callable[[np.ndarray], np.ndarray], amplitude, points: int,
                                           max_order: int, offset: float = 0.0) -> list[float]:
    """The L-point periodic trapezoidal rule for [b_0, ..., b_K] of g(A cos u):

        u_n = 2 pi (n + offset)/L,  b_0(L) = (1/L) sum_n y_n,  b_k(L) = (2/L) sum_n y_n cos(k u_n),  y_n = g(A cos u_n),

    by direct summation (math.fsum; no FFT, C1) with the argument k n reduced exactly modulo L. g takes and returns
    float64 arrays (input units in, output units out). Requires K < L/2. Its error is the aliasing sum
    sum_{m>=1} (b_{mL-k} + b_{mL+k}) (with phases if offset != 0); it is bounded by
    :func:`kink_trapezoid_error_bound` (kinks) or :func:`bounded_variation_trapezoid_error_bound` (jumps), and
    recorded by :func:`smooth_saturation_coefficients` (analytic g). It is not a reference value by itself.

    Exactness: numerical rule.
    """
    amp = _amplitude(amplitude)
    L = _order(points, "points")
    kmax = _order(max_order)
    if L < 1 or 2 * kmax >= L:
        raise ValueError("requires max_order < points/2")
    delta = float(offset)
    if not math.isfinite(delta):
        raise ValueError("offset must be finite")
    n = np.arange(L, dtype=np.int64)
    u = 2.0 * math.pi * (n.astype(np.float64) + delta) / L
    y = np.asarray(g(amp * np.cos(u)), dtype=np.float64)
    if y.shape != (L,) or not np.all(np.isfinite(y)):
        raise ValueError("g must return a finite float array of the input's shape")
    out = [math.fsum(y.tolist()) / L]
    for k in range(1, kmax + 1):
        frac = math.fmod(k * delta, L)
        arg = 2.0 * math.pi * (((k * n) % L).astype(np.float64) + frac) / L
        out.append(2.0 * math.fsum((y * np.cos(arg)).tolist()) / L)
    return out


# -------------------------------------------------------------------------------------- smooth saturation

def strip_halfwidth(singularities: Sequence[complex], amplitude) -> float:
    """Half-width eta (radians, in u) of the strip |Im u| < eta in which g(A cos u) is analytic, for a g whose
    singularities nearest to [-A, A] are ``singularities`` (input units):

        eta = min_z acosh((|z/A - 1| + |z/A + 1|)/2)    (Bernstein-ellipse parameter of z/A).

    Examples: tanh(d (x + beta)) has poles at z = -beta +- j pi/(2d), so eta = asinh(pi/(2 d A)) for beta = 0;
    arctan(d x) has branch points at +-j/d, so eta = asinh(1/(d A)). Coefficients then decay as O(e^{-(eta - e) k})
    for every e > 0. A singularity on [-A, A] gives eta = 0 and is rejected; A = 0 or no singularity gives inf.
    Units: eta in radians of u (the phase variable); z and A in input units. Phase: independent of the drive phase.

    Exactness: exact (closed form).
    """
    amp = _amplitude(amplitude)
    if amp == 0.0 or not singularities:
        return math.inf
    best = math.inf
    for z in singularities:
        w = complex(z) / amp
        s = (abs(w - 1.0) + abs(w + 1.0)) / 2.0
        eta = math.acosh(max(s, 1.0))
        best = min(best, eta)
    if best == 0.0:
        raise ValueError("a singularity lies on the drive range [-A, A]: g(A cos u) is not analytic")
    return best


@dataclass(frozen=True)
class QuadratureRecord:
    """Convergence record (C10) of a ``converged with record`` vector [b_0, ..., b_K].

    Fields: the rule; the smoothness class (``analytic``); the doubled parameter (quadrature points) and its values;
    the successive differences max_k |b_k(L_i) - b_k(L_{i-1})| (output units, sup norm over the orders); the strip
    half-width eta and its source, where known; the requested tolerance and the declared accuracy epsilon_ref
    (output units); whether the criterion was met; and (from round 3) ``coefficient_history``, the vector
    [b_0(L_i), ..., b_K(L_i)] at every grid, which the shared record needs.

    Mapping onto the shared :class:`dsp_lab.reference.convergence.ConvergenceRecord` (round-2 decision; this type
    keeps its fields so existing callers keep working):

    ========================  ==============================================================================
    QuadratureRecord          ConvergenceRecord
    ========================  ==============================================================================
    (one per order k)         ``quantity`` = "b_k ...": one shared record per line (P13 is per line)
    smoothness_class          ``smoothness_class`` ("analytic")
    parameter, points         ``parameter``, ``parameters`` (as floats; each doubles the previous)
    coefficient_history       ``values`` = b_k(L_i)
    successive_differences    ``successive_differences`` = |b_k(L_i) - b_k(L_{i-1})| per order; their maximum over
                              k equals this record's sup-norm value at every step
    declared_accuracy         ``declared_accuracy`` (the same epsilon_ref for every order; an exact zero, from a
                              zero drive, becomes the smallest positive float, a true bound)
    converged                 ``accepted``; when converged is False, or the geometric condition e^{-eta L/2} <= 1/2
                              is not met, ``accepted`` is False with a reason
    exactness                 ``exactness`` (``converged with record``)
    rule, strip_halfwidth,    no shared field: named in ``quantity`` (rule and eta) and kept on this record
    strip_halfwidth_source,
    tolerance
    ========================  ==============================================================================

    Units: as the coefficients (output units). Phase: phi = 0 cosine coefficients (as returned with this record).
    """

    rule: str
    smoothness_class: str
    parameter: str
    points: tuple[int, ...]
    successive_differences: tuple[float, ...]
    strip_halfwidth: float | None
    strip_halfwidth_source: str | None
    tolerance: float
    declared_accuracy: float
    converged: bool
    exactness: str = CONVERGED
    coefficient_history: tuple[tuple[float, ...], ...] | None = None

    def _geometric_ok(self) -> bool:
        eta = self.strip_halfwidth
        return eta is None or math.isinf(eta) or math.exp(-eta * self.points[-1] / 2) <= 0.5

    def to_convergence_records(self) -> tuple[_conv.ConvergenceRecord, ...]:
        """One shared :class:`~dsp_lab.reference.convergence.ConvergenceRecord` per order k = 0..K (see the class
        docstring for the field mapping), built by :func:`dsp_lab.reference.convergence.record`. Raises ValueError
        if the record has no coefficient history or fewer than two grids."""
        hist = self.coefficient_history
        if hist is None or len(hist) < 2 or len(hist) != len(self.points):
            raise ValueError("the mapping needs the coefficient history at two or more grids")
        declared = self.declared_accuracy if self.declared_accuracy > 0.0 else math.ulp(0.0)
        eta = "unknown" if self.strip_halfwidth is None else f"{self.strip_halfwidth:.6g} rad"
        out = []
        for k in range(len(hist[0])):
            rec = _conv.record(f"b_{k} of g(A cos u), output units ({self.rule}; strip half-width {eta})",
                               self.smoothness_class, self.parameter, [float(L) for L in self.points],
                               [row[k] for row in hist], declared)
            if not self.converged:
                rec.accepted = False
                rec.reasons.append("the quadrature reference did not converge (REFERENCE_NOT_CONVERGED)")
            elif not self._geometric_ok():
                rec.accepted = False
                rec.reasons.append("geometric condition e^{-eta L/2} <= 1/2 not met at the last grid")
            out.append(rec)
        return tuple(out)

    def to_convergence_record(self) -> _conv.ConvergenceRecord:
        """The shared record of the binding order: the order whose last successive difference is largest, which
        equals this record's sup-norm successive difference. Accepted iff every per-order record is."""
        recs = self.to_convergence_records()
        k = max(range(len(recs)), key=lambda i: recs[i].successive_differences[-1])
        rec = recs[k]
        if not all(r.accepted for r in recs) and rec.accepted:
            rec.accepted = False
            rec.reasons.append("another order failed its record")
        return rec


def smooth_saturation_coefficients(g: Callable[[np.ndarray], np.ndarray], amplitude, max_order: int, *,
                                   strip_halfwidth_rad: float | None = None, strip_halfwidth_source: str | None = None,
                                   tolerance: float = 1e-14, initial_points: int = 32, max_points: int = 1 << 16
                                   ) -> tuple[list[float], QuadratureRecord]:
    """[b_0, ..., b_K] of g(A cos u) for an ANALYTIC memoryless g (tanh, arctan, x/sqrt(1 + x^2), erf, ...), with a
    convergence record.

    Method: :func:`periodic_trapezoid_cosine_coefficients` with L doubled from max(initial_points, 2K + 2) (rounded up
    to a power of two) until the successive difference D = max_k |b_k(L) - b_k(L/2)| <= tolerance (output units).
    For analytic g the error falls geometrically, as e^{-eta (L - k)} (Trefethen and Weideman 2014), so D estimates
    the error of the coarser grid and bounds that of the finer one whenever e^{-eta L/2} <= 1/2; when eta is given
    (:func:`strip_halfwidth`), that condition is also required. Declared accuracy epsilon_ref = D + 8 eps max|y|
    (rounding of the samples and sums). Units: A in input units, b_k in output units.
    NOT valid for clips, quantisers or any g with kinks or jumps: use the closed forms (P6). Phase: phi = 0; psi_k is
    0 or pi. Raises :class:`ReferenceNotConverged` (the shared exception, code REFERENCE_NOT_CONVERGED) if max_points
    is reached; its ``record`` is the shared record of the binding order (not accepted), or None if only one grid
    was computed. The returned record maps onto the shared type (:meth:`QuadratureRecord.to_convergence_records`).

    Exactness: converged with record.
    """
    amp = _amplitude(amplitude)
    kmax = _order(max_order)
    tol = float(tolerance)
    if not tol > 0.0:
        raise ValueError("tolerance must be > 0")
    eta = None if strip_halfwidth_rad is None else float(strip_halfwidth_rad)
    if eta is not None and not eta > 0.0:
        raise ValueError("strip_halfwidth_rad must be > 0 (or None)")
    L = 1
    while L < max(int(initial_points), 2 * kmax + 2):
        L *= 2
    points, diffs = [L], []
    prev = periodic_trapezoid_cosine_coefficients(g, amp, L, kmax)
    history = [tuple(float(v) for v in prev)]
    y_scale = max(abs(float(v)) for v in np.asarray(g(np.array([amp, 0.0, -amp]))))
    rule = "periodic trapezoid (direct sums, offset 0)"
    while True:
        if 2 * L > max_points:
            failed = QuadratureRecord(
                rule=rule, smoothness_class="analytic", parameter="quadrature_points", points=tuple(points),
                successive_differences=tuple(diffs), strip_halfwidth=eta,
                strip_halfwidth_source=strip_halfwidth_source, tolerance=tol, declared_accuracy=tol, converged=False,
                coefficient_history=tuple(history))
            raise ReferenceNotConverged(
                f"periodic trapezoid did not reach tolerance {tol:g} within {max_points} points "
                f"(last successive difference {diffs[-1] if diffs else float('nan'):.3g})",
                failed.to_convergence_record() if len(points) >= 2 else None)
        L *= 2
        cur = periodic_trapezoid_cosine_coefficients(g, amp, L, kmax)
        d = max(abs(a - b) for a, b in zip(cur, prev))
        points.append(L)
        diffs.append(d)
        history.append(tuple(float(v) for v in cur))
        geometric_ok = eta is None or math.isinf(eta) or math.exp(-eta * L / 2) <= 0.5
        if d <= tol and geometric_ok:
            break
        prev = cur
    record = QuadratureRecord(
        rule=rule, smoothness_class="analytic",
        parameter="quadrature_points", points=tuple(points), successive_differences=tuple(diffs),
        strip_halfwidth=eta, strip_halfwidth_source=strip_halfwidth_source, tolerance=tol,
        declared_accuracy=diffs[-1] + 8.0 * _EPS * y_scale, converged=True, coefficient_history=tuple(history))
    return cur, record


def tanh_saturation_coefficients(drive, amplitude, max_order: int, bias: float = 0.0, *, tolerance: float = 1e-14
                                 ) -> tuple[list[float], QuadratureRecord]:
    """[b_0, ..., b_K] of g(A cos u) for the (biased) tanh saturator g(x) = tanh(d (x + beta)) - tanh(d beta), with a
    convergence record (:func:`smooth_saturation_coefficients`).

    d (drive, per input unit) > 0; beta (bias, input units) shifts the operating point and gives DC and even orders
    (asymmetric saturation); beta = 0 gives an odd g, so b_0 and even b_k vanish to rounding. Output units: those of
    tanh (full scale 1). The record carries eta = :func:`strip_halfwidth` of the poles -beta +- j pi/(2d), which is
    asinh(pi/(2 d A)) for beta = 0 (plan N3.3; the decay rate is verified in the tests). Phase: phi = 0; psi_k is
    0 or pi (use :func:`complex_amplitudes` for another drive phase).

    Exactness: converged with record.
    """
    d = float(drive)
    beta = float(bias)
    if not (math.isfinite(d) and d > 0.0 and math.isfinite(beta)):
        raise ValueError("drive must be finite and > 0; bias finite")
    amp = _amplitude(amplitude)
    offset = math.tanh(d * beta)
    eta = strip_halfwidth([complex(-beta, math.pi / (2.0 * d)), complex(-beta, -math.pi / (2.0 * d))], amp)
    source = "poles of tanh(d(x + beta)) at -beta +- j pi/(2d); eta = asinh(pi/(2 d A)) for beta = 0"

    def g(x: np.ndarray) -> np.ndarray:
        return np.tanh(d * (x + beta)) - offset

    return smooth_saturation_coefficients(g, amp, max_order, strip_halfwidth_rad=eta, strip_halfwidth_source=source,
                                          tolerance=tolerance)


# ------------------------------------------------------------------------------------------------ two-tone IMD

@dataclass(frozen=True)
class IntermodulationProduct:
    """One component of g(A1 cos(theta1 + phi1) + A2 cos(theta2 + phi2)).

    m1, m2: integer label of the product at m1 f1 + m2 f2; order = |m1| + |m2|.
    frequency: m1 f1 + m2 f2 as an exact Fraction, in the units of f1 and f2 (>= 0; each conjugate pair is listed
      once, with the representative of positive frequency, or for frequency 0 the one with m1 > 0, or m1 = 0 and
      m2 > 0).
    coefficient: exact real amplitude: for (0, 0) the DC value E(0, 0); otherwise 2 E(m1, m2) (output units), the
      signed peak amplitude for phi1 = phi2 = 0.
    amplitude: the C3 complex amplitude c = coefficient e^{j(m1 phi1 + m2 phi2)}, so that
      y(t) = sum over components of Re{c e^{j 2 pi frequency t}}. At frequency 0 the realised DC contribution is Re{c}.
    """

    m1: int
    m2: int
    order: int
    frequency: Fraction
    coefficient: Fraction
    amplitude: complex


def _multinomial(n: int, r1: int, s1: int, r2: int, s2: int) -> int:
    """n!/(r1! s1! r2! s2!), the number of ways to pick the four exponential factors."""
    return factorial(n) // (factorial(r1) * factorial(s1) * factorial(r2) * factorial(s2))


def two_tone_products(poly_coeffs: Sequence, f1, f2, amplitude1, amplitude2, phase1_rad: float = 0.0,
                      phase2_rad: float = 0.0, max_order: int | None = None, include_zero: bool = False
                      ) -> list[IntermodulationProduct]:
    """Every product of the polynomial g(x) = sum_n a_n x^n driven by x = A1 cos(theta1 + phi1) + A2 cos(theta2 + phi2),
    theta_i = 2 pi f_i t, by exact multinomial enumeration.

    For each n and (r1, s1, r2, s2) >= 0 summing to n, x^n contributes
        n!/(r1! s1! r2! s2!) (A1/2)^{r1+s1} (A2/2)^{r2+s2}
    to E(m1, m2), the coefficient of e^{j(m1 u1 + m2 u2)}, with m_i = r_i - s_i. A product of frequency
    m1 f1 + m2 f2 > 0 has c = 2 E(m1, m2) e^{j(m1 phi1 + m2 phi2)} (C3); DC is E(0, 0). A term a_n x^n reaches only
    orders q <= n with q = n (mod 2).
    Units: f1, f2 exact positive rationals (int or Fraction, C2; floats are rejected) in any frequency unit;
    A1, A2 peak input amplitudes (int, Fraction or float converted exactly); coefficients in output units.
    Components at the same frequency (for example when f2/f1 is a small rational) are NOT merged: each (m1, m2) is a
    separate entry, and coincident lines add as complex numbers (C3, C16). Nothing is folded (``reference/folding.py``).
    max_order keeps products with order <= max_order; include_zero keeps products whose exact coefficient is 0.
    Sorted by (frequency, order, m1, m2).

    Exactness: exact (rational coefficients and frequencies; c to rounding of the phase factor).
    """
    coeffs = _poly_fractions(poly_coeffs)
    fr1, fr2 = _frequency(f1, "f1"), _frequency(f2, "f2")
    a1h = _fraction(amplitude1, "amplitude1") / 2
    a2h = _fraction(amplitude2, "amplitude2") / 2
    p1, p2 = float(phase1_rad), float(phase2_rad)
    if not (math.isfinite(p1) and math.isfinite(p2)):
        raise ValueError("phases must be finite")
    qmax = None if max_order is None else _order(max_order)
    E: dict[tuple[int, int], Fraction] = {}
    for n, a_n in enumerate(coeffs):
        if a_n == 0:
            continue
        for r1 in range(n + 1):
            for s1 in range(n + 1 - r1):
                for r2 in range(n + 1 - r1 - s1):
                    s2 = n - r1 - s1 - r2
                    key = (r1 - s1, r2 - s2)
                    term = a_n * _multinomial(n, r1, s1, r2, s2) * a1h ** (r1 + s1) * a2h ** (r2 + s2)
                    E[key] = E.get(key, Fraction(0)) + term
    out = []
    for (m1, m2), e in E.items():
        freq = m1 * fr1 + m2 * fr2
        if (m1, m2) != (0, 0):
            if freq < 0 or (freq == 0 and (m1 < 0 or (m1 == 0 and m2 < 0))):
                continue  # the conjugate partner (-m1, -m2) represents this pair
        order = abs(m1) + abs(m2)
        if qmax is not None and order > qmax:
            continue
        if e == 0 and not include_zero:
            continue
        if (m1, m2) == (0, 0):
            coef = e
            amp = complex(float(e), 0.0)
        else:
            coef = 2 * e
            arg = math.remainder(m1 * p1 + m2 * p2, 2.0 * math.pi)
            amp = complex(float(coef) * math.cos(arg), float(coef) * math.sin(arg))
        out.append(IntermodulationProduct(m1=m1, m2=m2, order=order, frequency=freq, coefficient=coef, amplitude=amp))
    out.sort(key=lambda p: (p.frequency, p.order, p.m1, p.m2))
    return out


# ------------------------------------------------------------------------------------------------------ ADAA1

def _nu_fraction(nu) -> Fraction:
    """Normalised frequency (cycles per sample) as an exact rational (a float converts to its binary value)."""
    if isinstance(nu, bool):
        raise TypeError("nu must be a number, not bool")
    v = _fraction(nu, "nu")
    return v


def _cos_sin_pi(x: Fraction) -> tuple[float, float]:
    """cos(pi x) and sin(pi x) with the argument reduced exactly modulo 2 (C1 exact argument reduction)."""
    r = x - 2 * math.floor((x + 1) / 2)          # r in [-1, 1)
    t = math.pi * float(r)
    return math.cos(t), math.sin(t)


def adaa1_linear_response(nu) -> complex:
    """Frequency response of first-order ADAA (ADAA1) where f is linear: the two-tap mean (x[n] + x[n-1])/2, so

        H(nu) = (1 + e^{-j 2 pi nu})/2 = e^{-j pi nu} cos(pi nu),

    a half-sample delay and a droop of 20 log10|cos(pi nu)| dB. Units: nu = f/fs in cycles per sample (int, Fraction or
    float; reduced exactly modulo 1); H dimensionless (output per input unit). Phase: the complex gain applied to the
    cosine-phase amplitude of a line at nu (C3), arg H = -pi nu (wrapped) where cos(pi nu) > 0. A reference for
    F-NL-08 (plan N3.7, N5.9 item 1): an ADAA1 processor's small-signal response, not an error.

    Exactness: exact (closed form; cos and sin of an exactly reduced argument).
    """
    c2, s2 = _cos_sin_pi(2 * _nu_fraction(nu))
    return complex((1.0 + c2) / 2.0, -s2 / 2.0)


def adaa1_polynomial_kernel(poly_coeffs: Sequence) -> dict[tuple[int, int], Fraction]:
    """Exact ADAA1 kernel of the polynomial f(x) = sum_n a_n x^n as monomials in a = x[n] and b = x[n-1]:

        (F(a) - F(b))/(a - b) = sum_n a_n/(n + 1) sum_{i=0..n} a^i b^(n-i),   F(x) = sum_n a_n x^(n+1)/(n + 1),

    returned as {(p, q): coefficient of a^p b^q}. Symmetric (coefficient (p, q) = coefficient (q, p)); at a = b it is
    f(a); it adds no order above deg f. This is the mathematically exact divided difference, with no ill-conditioning
    and no fallback (a device's division form differs near small increments, plan N3.7). Units: a_n in output units
    per input unit^n; coefficients the same. Phase: not applicable (a two-sample kernel, not a line).

    Exactness: exact (rational).
    """
    coeffs = _poly_fractions(poly_coeffs)
    out: dict[tuple[int, int], Fraction] = {}
    for n, a_n in enumerate(coeffs):
        if a_n == 0:
            continue
        w = a_n / (n + 1)
        for i in range(n + 1):
            out[(i, n - i)] = out.get((i, n - i), Fraction(0)) + w
    return out


def adaa1_polynomial_lines(poly_coeffs: Sequence, amplitude, nu, phase_rad: float = 0.0) -> list[complex]:
    """Steady-state lines [c_0, ..., c_D] (D = deg f) of the ADAA1 output for x[n] = A cos(2 pi nu n + phi) and a
    polynomial f, from the exact kernel (:func:`adaa1_polynomial_kernel`).

    With theta = 2 pi nu n + phi and omega = 2 pi nu, the monomial a^p b^q expands by the binomial theorem into
    (A/2)^(p+q) sum C(p, i) C(q, l) e^{j m theta} e^{-j s omega}, m = (2i - p) + (2l - q), s = 2l - q. The symmetry of
    the kernel pairs s with m - s, so line m is
        c_m = 2 e^{j m (phi - omega/2)} sum_s R_{m,s} cos((s - m/2) omega)   (m >= 1),   c_0 = sum_s R_{0,s} cos(s omega),
    with exact rational R_{m,s}. Hence psi_m = arg c_m - m arg c_1 is 0 or pi (C17): ADAA1 shows memory only through
    the level-versus-frequency test, never through psi (V8). At nu = 0 the lines equal
    :func:`chebyshev_cosine_coefficients` of f. Units: A peak input units; nu cycles per sample (int, Fraction or
    float, reduced exactly); c_m in output units, cosine phase (C3), phase reference n = 0. Lines are UNFOLDED: line m
    lies at m nu cycles per sample and folds when m nu > 1/2 (``reference/folding.py``).

    Exactness: exact (rational R_{m,s}; cos and sin of exactly reduced arguments).
    """
    kernel = adaa1_polynomial_kernel(poly_coeffs)
    amp = _fraction(amplitude, "amplitude")
    v = _nu_fraction(nu)
    phi = float(phase_rad)
    if not math.isfinite(phi):
        raise ValueError("phase_rad must be finite")
    degree = len(_poly_fractions(poly_coeffs)) - 1
    R: dict[tuple[int, int], Fraction] = {}
    half = amp / 2
    for (p, q), c in kernel.items():
        scale = c * half ** (p + q)
        for i in range(p + 1):
            for l in range(q + 1):
                m = (2 * i - p) + (2 * l - q)
                if m < 0:
                    continue
                s_ = 2 * l - q
                R[(m, s_)] = R.get((m, s_), Fraction(0)) + scale * comb(p, i) * comb(q, l)
    out = []
    for m in range(degree + 1):
        terms = [(s_, r) for (mm, s_), r in R.items() if mm == m and r != 0]
        # cos((s - m/2) omega) = cos(pi (2 s - m) nu)
        real = math.fsum(float(r) * _cos_sin_pi((2 * s_ - m) * v)[0] for s_, r in terms)
        if m == 0:
            out.append(complex(real, 0.0))
            continue
        arg = math.remainder(m * phi, 2.0 * math.pi)
        cr, sr = _cos_sin_pi(-m * v)                  # e^{-j m omega/2} = e^{-j pi m nu}
        ca, sa = math.cos(arg), math.sin(arg)
        rot = complex(cr * ca - sr * sa, cr * sa + sr * ca)
        out.append(2.0 * real * rot)
    return out


# ---------------------------------------------------------------------------------------- THD and THD+N values

def _magnitudes(values: Sequence) -> list[float]:
    return [abs(v) if isinstance(v, complex) else abs(float(v)) for v in values]


def harmonic_thd(coefficients: Sequence, max_order: int | None = None) -> float:
    """Limited-order THD (ratio, not dB or %) of a harmonic series, by the M1 definition
    :func:`dsp_lab.reference.analytic.thd_ratio`: sqrt(sum_{k=2..K} |c_k|^2)/|c_1|.

    Input: [b_0 or c_0, b_1 or c_1, ...] from any function of this module (real, Fraction or complex; index = order;
    index 0, the DC term, is never counted). K = max_order (default: the last index). Folding is not applied: the
    value is that of the continuous-time (unsampled) output. Units: dimensionless ratio (not dB or %).
    Phase: magnitudes only, independent of every phase.

    Exactness: exact given exact coefficients (``exact`` inputs); inherits the record of ``converged`` inputs.
    """
    mags = _magnitudes(coefficients)
    kmax = len(mags) - 1 if max_order is None else _order(max_order)
    if kmax < 1 or kmax >= len(mags):
        raise ValueError("max_order must be between 1 and the last index of coefficients")
    if mags[1] == 0.0:
        raise ValueError("THD is undefined without a fundamental (|c_1| = 0)")
    return thd_ratio(mags[1:kmax + 1])


def harmonic_thdn(coefficients: Sequence, max_order: int | None = None, in_band_noise_power: float = 0.0) -> float:
    """THD+N (ratio) by the M1 definition :func:`dsp_lab.reference.analytic.thdn_ratio_deterministic`:
    sqrt(sum_{k=2..K} |c_k|^2/2 + P_noise)/(|c_1|/sqrt(2)).

    The in-band content is harmonics 2..K (K = max_order, the last order inside the band, default the last index)
    plus P_noise (output units squared, a mean-square power). DC is excluded, as in M1, which fits and removes it.
    Nothing is folded: harmonics above the band are excluded, not aliased. Units: dimensionless ratio.
    Phase: magnitudes only, independent of every phase.

    Exactness: exact given exact coefficients and noise power.
    """
    mags = _magnitudes(coefficients)
    kmax = len(mags) - 1 if max_order is None else _order(max_order)
    if kmax < 1 or kmax >= len(mags):
        raise ValueError("max_order must be between 1 and the last index of coefficients")
    if mags[1] == 0.0:
        raise ValueError("THD+N is undefined without a fundamental (|c_1| = 0)")
    p = float(in_band_noise_power)
    if not math.isfinite(p) or p < 0.0:
        raise ValueError("in_band_noise_power must be finite and >= 0")
    return thdn_ratio_deterministic(mags[1], mags[2:kmax + 1], p)


def harmonic_tail_power(mean_square, coefficients: Sequence) -> float:
    """Power (mean square, output units squared) of every order above K = len(coefficients) - 1, by Parseval:
    MS - b_0^2 - sum_{k=1..K} |c_k|^2/2. With an exact mean square (:func:`clip_mean_square`,
    :func:`staircase_mean_square`, or the polynomial's finite sum) this is the exact truncation power, the quantity a
    static-curve inversion or a band-limited THD leaves out. A negative value within rounding (64 eps MS) is returned
    as 0.0; a larger negative value means inconsistent inputs and raises ValueError. Phase: magnitudes only.

    Exactness: exact (to rounding; absolute error about eps MS, so relative accuracy falls as the tail power falls).
    """
    ms = float(mean_square)
    mags = _magnitudes(coefficients)
    if not mags:
        raise ValueError("coefficients must include b_0")
    tail = math.fsum([ms, -mags[0] ** 2] + [-(m * m) / 2.0 for m in mags[1:]])
    if tail < 0.0:
        if tail < -64.0 * _EPS * max(abs(ms), 1e-300):
            raise ValueError("mean square is smaller than the power of the given coefficients")
        return 0.0
    return tail


def full_order_thd(mean_square, dc, fundamental) -> float:
    """Full-order THD (ratio; every order k >= 2, none excluded) from Parseval, by the M1 definition
    :func:`dsp_lab.reference.analytic.thd_ratio` applied to (|b_1|, sqrt(2 P_h)), with
    P_h = :func:`harmonic_tail_power` (MS, [b_0, b_1]) the total power of the orders k >= 2.

    Gives the all-order THD of a clip or a quantiser exactly from :func:`clip_mean_square` or
    :func:`staircase_mean_square`. Without noise and with a band containing every order, THD+N equals this value.
    Accuracy: absolute error of P_h about eps MS, so values below about 1e-7 lose relative accuracy.
    Units: MS in output units squared, dc and fundamental in output units; the result is a dimensionless ratio.
    Phase: magnitudes only, independent of every phase.

    Exactness: exact (to rounding) given an exact mean square.
    """
    p_h = harmonic_tail_power(mean_square, [dc, fundamental])
    b1 = _magnitudes([fundamental])[0]
    if b1 == 0.0:
        raise ValueError("THD is undefined without a fundamental")
    return thd_ratio([b1, math.sqrt(2.0 * p_h)])


EXACTNESS: dict[str, str] = {
    "complex_amplitudes": EXACT,
    "chebyshev_cosine_coefficients": EXACT,
    "chebyshev_t_power_coefficients": EXACT,
    "clip_cosine_coefficients": EXACT,
    "clip_mean_square": EXACT,
    "clip_derivative_variation": EXACT,
    "staircase_cosine_coefficients": EXACT,
    "staircase_mean_square": EXACT,
    "staircase_variation": EXACT,
    "uniform_quantiser_staircase": EXACT,
    "coefficient_decay_bound": CERTIFIED_BOUND,
    "kink_trapezoid_error_bound": CERTIFIED_BOUND,
    "bounded_variation_trapezoid_error_bound": CERTIFIED_BOUND,
    "periodic_trapezoid_cosine_coefficients": NUMERICAL_RULE,
    "strip_halfwidth": EXACT,
    "smooth_saturation_coefficients": CONVERGED,
    "tanh_saturation_coefficients": CONVERGED,
    "two_tone_products": EXACT,
    "harmonic_thd": EXACT,
    "harmonic_thdn": EXACT,
    "harmonic_tail_power": EXACT,
    "full_order_thd": EXACT,
    "adaa1_linear_response": EXACT,
    "adaa1_polynomial_kernel": EXACT,
    "adaa1_polynomial_lines": EXACT,
}
"""Exactness class of every public function (C10, C13)."""
