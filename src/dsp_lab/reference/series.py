"""Independent reference: oscillator spectra.

Contents: Fourier series of the trivial waveforms, the step-plus-ramp discontinuity model (with hard sync), the
coherently sampled naive saw, Bessel J_n, Jacobi-Anger sideband sets (FM and PM, with reflection below 0 Hz), the
Kepler-Bessel series of continuous feedback FM, N-bit phase-accumulator arithmetic, and band-limited additive
synthesis.

Ownership: M2.6 workstream (docs/MATHEMATICAL_CONTRACTS.md C13). Users: M2.3 oscillator and FM fixtures, M2.6.

Independence (C10, C13): imports only NumPy and the standard library. It never imports ``dsp_lab.analysis``,
``dsp_lab.runner``, ``dsp_lab.signals`` or SciPy (enforced by tests/analytic/test_reference_independence.py).
Determinism: no random numbers. The only state is an LRU cache of exact Bessel series values, which are pure
functions of their arguments.

Conventions used by every function
----------------------------------
* **Phase and time.** A periodic waveform has period 1 in its phase variable phi, in cycles, with phi = 0 at time
  zero. Time zero is the first sample of the analysed frame (C3, C17). For a fundamental f0, phi = f0 * t.
* **Complex amplitude (C3, C17).** A line is the complex amplitude c in x(t) = Re{c exp(j 2 pi f t)}: cosine phase,
  with |c| the peak amplitude. A waveform series is x(phi) = c_0 + sum_{k>=1} Re{c_k exp(j 2 pi k phi)}.
  - c_0 is the mean (real).
  - c_k = 2 a_k for k >= 1, where a_k is the two-sided exponential Fourier coefficient.
  - The M1 sine-phase convention is phi_sin = arg c + pi/2 (C17). No function here returns it.
* **Frequencies** are exact ``fractions.Fraction`` values (C2, P5) in one consistent unit. Docstrings say Hz.
  Floats passed in are converted exactly, as binary64 values.
* **Discontinuities (C14).** A sample that falls exactly on a jump takes the half-jump value, unless the caller
  declares the device's own convention (``"right"``: the value after the jump; ``"left"``: the value before it).
* **Exactness classes (C10).**
  - ``exact``: a closed form or exact rational arithmetic, with float64 used only at the final evaluation. The
    rounding error of that evaluation is stated.
  - ``certified_bound``: a rigorous a-priori bound on an omitted part.
  - ``converged_with_record``: a numerical result accepted on a recorded convergence criterion.

  Smoothness (P6): ``jump`` (|c_k| = O(1/k)), ``kink`` (O(1/k^2)), ``analytic`` (geometric decay).
* **Argument reduction (P12).** Trigonometric arguments are reduced exactly, in integer or rational arithmetic, to
  the first octant before conversion to float. Values near the zeros of sin, cos and cot therefore keep their
  relative accuracy.
* **Folding at fs/2 is not implemented here.** It belongs to ``reference/folding.py``, owned by the integration
  authority. Reflection below 0 Hz with conjugation is continuous-time theory and is implemented here
  (``reflect_and_sum``).
"""

from __future__ import annotations

import bisect
import functools
import math
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any, Iterable, Mapping, Sequence

import numpy as np

__all__ = [
    "EXACT", "CERTIFIED_BOUND", "CONVERGED_WITH_RECORD", "SMOOTHNESS_JUMP", "SMOOTHNESS_KINK", "SMOOTHNESS_ANALYTIC",
    "JUMP_CONVENTIONS", "ROUNDING_MODES",
    "TailBound", "saw_series", "square_series", "triangle_series", "pulse_series", "waveform_tail_bound",
    "PiecewiseLinear", "piecewise_linear", "saw_waveform", "square_waveform", "triangle_waveform", "pulse_waveform",
    "hard_sync", "step_ramp_series", "step_ramp_tail_bound",
    "naive_saw_dft",
    "bessel_j", "bessel_j_with_bound", "bessel_j_sequence", "bessel_omitted_bound",
    "Sideband", "Line", "SidebandSet", "pm_sidebands", "fm_sidebands", "reflect_and_sum",
    "feedback_fm_series", "feedback_fm_tail_bound",
    "AccumulatorTuning", "accumulator_increment", "accumulator_frequency", "accumulator_period",
    "accumulator_state", "accumulator_states", "accumulator_tuning", "rational_cents", "equal_tempered_hz",
    "additive_samples", "band_limited_orders",
]

EXACT = "exact"
CERTIFIED_BOUND = "certified_bound"
CONVERGED_WITH_RECORD = "converged_with_record"

SMOOTHNESS_JUMP = "jump"
SMOOTHNESS_KINK = "kink"
SMOOTHNESS_ANALYTIC = "analytic"

JUMP_CONVENTIONS = ("half_jump", "right", "left")
ROUNDING_MODES = ("nearest_even", "nearest_half_up", "floor", "ceil")

# Float64 evaluations of bounds that involve pi or exp are inflated by this relative margin, so that rounding can
# never make a bound optimistic. The margin is far larger than the few-ulp evaluation error it covers.
_BOUND_SAFETY = 1.0 + 1e-12

# Stopping rule of the exact Bessel series: the first omitted term is below max(rel * |partial sum|, abs). Both
# comparisons are exact (integers). The absolute floor is only a guard: for rational x the exact partial sum is
# never 0 (the zeros of J_n are transcendental), so the relative criterion terminates. A larger floor (1e-40 in a
# first draft) stopped the series after one term for tiny values such as J_45(0.1) ~ 1e-130, losing relative
# accuracy (measured 1.4e-4) while still meeting its absolute bound.
_SERIES_REL_TOL = Fraction(1, 1 << 64)
_SERIES_ABS_TOL = Fraction(1, 10 ** 400)


# ----------------------------------------------------------------------------------------------- exact helpers
def _as_fraction(x: Any, name: str) -> Fraction:
    """Convert int, Fraction, float (its exact binary64 value) or Decimal (its exact value) to a Fraction.

    Units: those of the caller. Convention: none. Exactness: exact (no rounding).
    """
    if isinstance(x, bool):
        raise TypeError(f"{name} must be a number, not bool")
    if isinstance(x, Fraction):
        return x
    if isinstance(x, (int, np.integer)):
        return Fraction(int(x))
    if isinstance(x, (float, np.floating)):
        v = float(x)
        if not math.isfinite(v):
            raise ValueError(f"{name} must be finite, got {x!r}")
        return Fraction(v)
    if isinstance(x, Decimal):
        if not x.is_finite():
            raise ValueError(f"{name} must be finite, got {x!r}")
        return Fraction(x)
    raise TypeError(f"{name} must be int, float, Decimal or Fraction, got {type(x).__name__}")


def _float_up(q: Fraction) -> float:
    """Smallest binary64 value >= q, for upper bounds.

    Units: those of q. Convention: none. Exactness: exact (directed rounding of a rational).
    """
    f = float(q)  # int / int true division is correctly rounded
    if Fraction(f) < q:
        f = math.nextafter(f, math.inf)
    return f


def _check_orders(orders: Any) -> np.ndarray:
    """Harmonic orders as an int64 array of non-negative integers.

    Units: harmonic order (dimensionless). Convention: one-sided (k >= 0). Exactness: exact.
    """
    k = np.asarray(orders)
    if k.ndim == 0:
        k = k.reshape(1)
    if k.size and not np.issubdtype(k.dtype, np.integer):
        raise TypeError("harmonic orders must be integers")
    k = k.astype(np.int64)
    if np.any(k < 0):
        raise ValueError("harmonic orders must be >= 0 (one-sided series; C3)")
    return k


def _cos_sin_turns(num: int, den: int) -> tuple[float, float]:
    """(cos 2 pi q, sin 2 pi q) for q = num/den turns.

    q is reduced exactly (integers) to an angle in [0, pi/4] by the symmetries of the circle, so values near the
    zeros of cos and sin keep their relative accuracy (P12).

    Units: q in turns (cycles). Convention: e^{j 2 pi q} = cos + j sin. Exactness: exact reduction. The float64
    evaluation error is <= 2 ulp of 1 in absolute terms, and about 2 ulp relative near the zeros.
    """
    if den <= 0:
        raise ValueError("den must be positive")
    m = num % den
    quad, rem = divmod(4 * m, den)  # q = (quad + rem/den) / 4 with rem in [0, den)
    if 2 * rem > den:  # angle in (pi/4, pi/2): use the complementary angle
        a = (math.pi / 2.0) * ((den - rem) / den)
        c, s = math.sin(a), math.cos(a)
    else:
        a = (math.pi / 2.0) * (rem / den)
        c, s = math.cos(a), math.sin(a)
    for _ in range(quad):  # multiply by j: (c + j s) j = -s + j c
        c, s = -s, c
    return c, s


def _cis_turns(nums: Any, den: int) -> np.ndarray:
    """e^{j 2 pi num/den} for integer numerators (a sequence of Python ints, or an int64 array), each reduced
    exactly (P12).

    Units: turns. Convention: as ``_cos_sin_turns``. Exactness: exact reduction, then float64 (see above).
    """
    if den <= 0:
        raise ValueError("den must be positive")
    out = np.empty(len(nums), dtype=np.complex128)
    if den < (1 << 60):
        if isinstance(nums, np.ndarray) and nums.dtype == np.int64:
            m = np.mod(nums, den)
        else:
            m = np.array([int(v) % den for v in nums], dtype=np.int64)
        quad, rem = np.divmod(4 * m, den)
        flip = 2 * rem > den
        r = np.where(flip, den - rem, rem).astype(np.float64) / float(den)
        a = (np.pi / 2.0) * r
        ca, sa = np.cos(a), np.sin(a)
        c = np.where(flip, sa, ca)
        s = np.where(flip, ca, sa)
        q = quad % 4
        cr = np.select([q == 0, q == 1, q == 2], [c, -s, -c], s)
        sr = np.select([q == 0, q == 1, q == 2], [s, c, -s], -c)
        out.real = cr
        out.imag = sr
        return out
    for i, v in enumerate(nums):
        c, s = _cos_sin_turns(int(v), den)
        out[i] = complex(c, s)
    return out


def _jump_sample_value(left: Fraction, right: Fraction, convention: str) -> Fraction:
    """Value assigned to a sample that falls exactly on a jump from ``left`` (limit from below) to ``right``.

    Units: waveform units. Convention: C14. ``half_jump`` gives the mean of the one-sided limits. ``right`` and
    ``left`` are declared device conventions. Exactness: exact.
    """
    if convention == "half_jump":
        return (left + right) / 2
    if convention == "right":
        return right
    if convention == "left":
        return left
    raise ValueError(f"unknown jump convention {convention!r}; choose from {JUMP_CONVENTIONS}")


# ------------------------------------------------------------------------------------------- tail bounds
@dataclass(frozen=True)
class TailBound:
    """A-priori bounds on the harmonics beyond order K of a periodic waveform (C10, P6).

    Fields:
    - ``beyond_order`` (K): the bounds cover every harmonic k > K.
    - ``smoothness``: ``jump``, ``kink`` or ``analytic``.
    - ``mean_square_bound``: upper bound on sum_{k>K} |c_k|^2 / 2, the power of the omitted harmonics, which is the
      mean-square truncation error (Parseval).
    - ``sup_bound``: upper bound on sum_{k>K} |c_k|, which bounds the uniform truncation error. It is ``None`` for
      the jump class: a truncated series of a waveform with a jump has a non-vanishing uniform error (Gibbs).
    - ``coefficient_bound``: the bound on |c_k| for k > K, as a formula with its constants.
    - ``source``: the derivation.

    Units: waveform units (power: units squared). Convention: c_k cosine-phase one-sided (C3).
    Exactness: certified_bound. Float64 evaluations involving pi or exp are inflated by a relative 1e-12.
    """

    beyond_order: int
    smoothness: str
    mean_square_bound: float
    sup_bound: float | None
    coefficient_bound: str
    source: str


def _sum_inv_sq_beyond(K: int) -> float:
    """Upper bound on sum_{k>K} 1/k^2: 1/(K + 1/2).

    It follows from convexity: 1/k^2 < integral of x^-2 over [k - 1/2, k + 1/2].
    Units: none. Convention: none. Exactness: certified_bound.
    """
    return 1.0 / (K + 0.5)


def _sum_inv_quartic_beyond(K: int) -> float:
    """Upper bound on sum_{k>K} 1/k^4: 1/(3 (K + 1/2)^3), by the same convexity argument.

    Units: none. Convention: none. Exactness: certified_bound.
    """
    return 1.0 / (3.0 * (K + 0.5) ** 3)


def _tail_from_power_law(K: int, constant: float, exponent: int, source: str,
                         ms_cap: float | None = None) -> TailBound:
    """Tail bounds from |c_k| <= constant / k^exponent for k > K (exponent 1: jump class; 2: kink class).

    Units: waveform units. Convention: C3. Exactness: certified_bound.
    """
    if K < 0:
        raise ValueError("K must be >= 0")
    if constant == 0.0:
        return TailBound(K, SMOOTHNESS_ANALYTIC, 0.0, 0.0, "|c_k| = 0 for k > K", source)
    if exponent == 1:
        ms = 0.5 * constant * constant * _sum_inv_sq_beyond(K) * _BOUND_SAFETY
        sup = None
        smooth = SMOOTHNESS_JUMP
    elif exponent == 2:
        ms = 0.5 * constant * constant * _sum_inv_quartic_beyond(K) * _BOUND_SAFETY
        sup = constant * _sum_inv_sq_beyond(K) * _BOUND_SAFETY
        smooth = SMOOTHNESS_KINK
    else:
        raise ValueError("exponent must be 1 or 2")
    if ms_cap is not None:
        ms = min(ms, ms_cap * _BOUND_SAFETY)
    # The stated constant is inflated as well: the bound is attained with equality (for example aligned jumps), so
    # an uninflated float constant can fail by one rounding.
    return TailBound(K, smooth, ms, sup, f"|c_k| <= {constant * _BOUND_SAFETY!r} / k^{exponent}", source)


# ------------------------------------------------------------------------------- trivial waveform series
def saw_series(orders: Any) -> np.ndarray:
    """Fourier series of the rising saw x(phi) = 2 phi - 1 on [0, 1): c_0 = 0, c_k = 2j/(pi k).

    Time series: x = -(2/pi) sum_k sin(2 pi k phi)/k. Jump of -2 at phi = 0, from +1 to -1.

    Units: phase phi in cycles; amplitudes in waveform units (peak 1); k is the harmonic order.
    Convention: cosine-phase one-sided complex amplitudes (C3, C17); time zero at phi = 0, on the jump.
    Exactness: exact closed form, float64 evaluation error <= 2 ulp per coefficient. Smoothness: jump.
    Tail bound: ``waveform_tail_bound("saw", K)``.
    """
    k = _check_orders(orders)
    out = np.zeros(k.shape, dtype=np.complex128)
    nz = k > 0
    out[nz] = 1j * (2.0 / (np.pi * k[nz]))
    return out


def square_series(orders: Any) -> np.ndarray:
    """Fourier series of the square wave, +1 on (0, 1/2) and -1 on (1/2, 1): c_k = -4j/(pi k) for odd k, else 0.

    Time series: x = (4/pi) sum_{k odd} sin(2 pi k phi)/k. Jumps of +2 at phi = 0 and -2 at phi = 1/2. This is
    ``pulse_series`` with duty 1/2.

    Units: phase in cycles; amplitude in waveform units (peak 1). Convention: cosine-phase one-sided (C3, C17); time
    zero at phi = 0, on the rising jump. Exactness: exact closed form, float64 error <= 2 ulp. Smoothness: jump.
    """
    k = _check_orders(orders)
    out = np.zeros(k.shape, dtype=np.complex128)
    odd = (k % 2) == 1
    out[odd] = -1j * (4.0 / (np.pi * k[odd]))
    return out


def triangle_series(orders: Any) -> np.ndarray:
    """Fourier series of the triangle x(phi) = 2|2 phi - 1| - 1 = 1 - 4|phi| on [-1/2, 1/2): c_k = 8/(pi^2 k^2), odd k.

    Time series: x = (8/pi^2) sum_{k odd} cos(2 pi k phi)/k^2. Peak +1 at phi = 0 and -1 at phi = 1/2. Slope
    changes of +8 at phi = 0 and -8 at phi = 1/2, in units per cycle.

    Units: phase in cycles; amplitude in waveform units (peak 1). Convention: cosine-phase one-sided (C3, C17); time
    zero at the positive peak. Exactness: exact closed form, float64 error <= 3 ulp. Smoothness: kink.
    """
    k = _check_orders(orders)
    out = np.zeros(k.shape, dtype=np.complex128)
    odd = (k % 2) == 1
    kk = k[odd].astype(np.float64)
    out[odd] = 8.0 / (np.pi * np.pi * kk * kk)
    return out


def pulse_series(orders: Any, duty: Any, *, unipolar: bool = False) -> np.ndarray:
    """Fourier series of the pulse of duty D, with the leading edge at phi = 0.

    Waveform. The bipolar pulse is +1 on (0, D) and -1 on (D, 1). The unipolar pulse is 1 and 0, which equals
    (bipolar + 1)/2.

    Series.
    - Bipolar: c_0 = 2D - 1 and c_k = (4/(pi k)) sin(pi k D) e^{-j pi k D}.
    - Unipolar: c_0 = D, with c_k halved.

    The form follows from 1 - e^{-jx} = 2j sin(x/2) e^{-jx/2}, so no cancellation occurs at small D. The argument
    pi k D is reduced exactly from the rational D (P12). sin(pi k D) therefore keeps its relative accuracy where
    k D is close to an integer, including D -> 0+ and D -> 1-. D = 0 and D = 1 give the constants -1 and +1
    (bipolar).

    Units: phase in cycles; duty D in [0, 1] as a fraction of the period (Fraction, int, float or Decimal, used
    exactly); amplitude in waveform units. Convention: cosine-phase one-sided (C3, C17); time zero on the rising
    edge. Exactness: exact closed form, float64 error <= 4 ulp relative per coefficient. Smoothness: jump, or
    analytic for D in {0, 1}.
    """
    D = _as_fraction(duty, "duty")
    if not (0 <= D <= 1):
        raise ValueError(f"duty must be in [0, 1], got {D}")
    k = _check_orders(orders)
    out = np.zeros(k.shape, dtype=np.complex128)
    scale = 0.5 if unipolar else 1.0
    dc = D if unipolar else 2 * D - 1
    out[k == 0] = float(dc)
    pos = np.flatnonzero(k > 0)
    if pos.size:
        kk = k[pos]
        # pi k D = 2 pi (k D / 2): turns k * D.num / (2 D.den)
        cis = _cis_turns([int(v) * D.numerator for v in kk], 2 * D.denominator)  # e^{j pi k D}
        s = cis.imag  # sin(pi k D), relatively accurate (octant reduction)
        out[pos] = scale * (4.0 / (np.pi * kk)) * s * np.conj(cis)
    return out


def waveform_tail_bound(waveform: str, K: int, *, duty: Any = None, unipolar: bool = False) -> TailBound:
    """A-priori bounds on the harmonics k > K of ``saw``, ``square``, ``triangle`` or ``pulse`` (duty required).

    Bounds:
    - saw: |c_k| = 2/(pi k); power beyond K < 2/(pi^2 (K + 1/2)).
    - square: |c_k| <= 4/(pi k); power < 8/(pi^2 (K + 1/2)).
    - pulse: as square (halved amplitudes if unipolar), capped by the total AC power 4D(1 - D) (bipolar) or
      D(1 - D) (unipolar).
    - triangle: |c_k| <= 8/(pi^2 k^2); uniform error < 8/(pi^2 (K + 1/2)); power < 32/(3 pi^4 (K + 1/2)^3).

    Units: waveform units (power in units squared). Convention: c_k cosine-phase one-sided (C3).
    Exactness: certified_bound (closed-form constants, float64 inflated by 1e-12). Smoothness: jump (saw, square,
    pulse) or kink (triangle).
    """
    K = int(K)
    src = "closed-form |c_k| with sum_{k>K} k^-2 < 1/(K + 1/2) and sum_{k>K} k^-4 < 1/(3 (K + 1/2)^3) (convexity)"
    if waveform == "saw":
        return _tail_from_power_law(K, 2.0 / math.pi, 1, src, ms_cap=1.0 / 3.0)
    if waveform == "square":
        return _tail_from_power_law(K, 4.0 / math.pi, 1, src, ms_cap=1.0)
    if waveform == "triangle":
        return _tail_from_power_law(K, 8.0 / (math.pi * math.pi), 2, src, ms_cap=1.0 / 3.0)
    if waveform == "pulse":
        if duty is None:
            raise ValueError("pulse needs duty")
        D = _as_fraction(duty, "duty")
        if not (0 <= D <= 1):
            raise ValueError("duty must be in [0, 1]")
        if D in (0, 1):
            return TailBound(K, SMOOTHNESS_ANALYTIC, 0.0, 0.0, "|c_k| = 0 (constant waveform)", src)
        ac = D * (1 - D) * (1 if unipolar else 4)
        return _tail_from_power_law(K, (2.0 if unipolar else 4.0) / math.pi, 1, src, ms_cap=float(ac))
    raise ValueError(f"unknown waveform {waveform!r}")


# --------------------------------------------------------------------------------- piecewise-linear model
@dataclass(frozen=True)
class PiecewiseLinear:
    """Periodic piecewise-linear waveform of period 1 in phi (cycles), stored exactly as Fractions.

    Fields:
    - ``breaks``: strictly increasing breakpoints in [0, 1), starting at 0.
    - ``values[i]``: the value just after breakpoint i (the right limit).
    - ``slopes[i]``: the slope, in units per cycle, on the segment that starts at breakpoint i.

    The left limit at breakpoint 0 comes from the last segment (periodicity), so jumps and slope changes at every
    breakpoint follow from the representation. Build one with ``piecewise_linear``.

    Units: phi in cycles; values in waveform units; slopes in units per cycle. Convention: C14 for samples on a
    jump. Exactness: exact (rational).
    """

    breaks: tuple[Fraction, ...]
    values: tuple[Fraction, ...]
    slopes: tuple[Fraction, ...]

    def __post_init__(self) -> None:
        n = len(self.breaks)
        if n == 0 or len(self.values) != n or len(self.slopes) != n:
            raise ValueError("breaks, values and slopes must be non-empty and of equal length")
        if not all(isinstance(v, Fraction) for v in (*self.breaks, *self.values, *self.slopes)):
            raise TypeError("use piecewise_linear() to build a PiecewiseLinear from numbers")
        if self.breaks[0] != 0:
            raise ValueError("the first breakpoint must be 0")
        if any(b <= a for a, b in zip(self.breaks[:-1], self.breaks[1:])):
            raise ValueError("breakpoints must be strictly increasing")
        if self.breaks[-1] >= 1:
            raise ValueError("breakpoints must lie in [0, 1)")

    def _end(self, i: int) -> Fraction:
        return self.breaks[i + 1] if i + 1 < len(self.breaks) else Fraction(1)

    def left_limit(self, i: int) -> tuple[Fraction, Fraction]:
        """(value, slope) just before breakpoint i, taken from the previous segment (periodic).

        Units: waveform units and units per cycle. Convention: one-sided limit from below. Exactness: exact.
        """
        j = i - 1 if i > 0 else len(self.breaks) - 1
        return self.values[j] + self.slopes[j] * (self._end(j) - self.breaks[j]), self.slopes[j]

    def discontinuities(self) -> tuple[tuple[Fraction, Fraction, Fraction], ...]:
        """(t_i, jump dJ_i, slope change dS_i) at every breakpoint, each as a Fraction.

        Units: cycles, waveform units, units per cycle. Convention: dJ = right limit - left limit. Exactness: exact.
        """
        out = []
        for i, t in enumerate(self.breaks):
            lv, ls = self.left_limit(i)
            out.append((t, self.values[i] - lv, self.slopes[i] - ls))
        return tuple(out)

    def mean(self) -> Fraction:
        """Mean over one period, c_0 = sum over segments of (v L + s L^2 / 2).

        Units: waveform units. Convention: c_0 real (C3). Exactness: exact.
        """
        total = Fraction(0)
        for i, (v, s) in enumerate(zip(self.values, self.slopes)):
            L = self._end(i) - self.breaks[i]
            total += v * L + s * L * L / 2
        return total

    def value(self, phase: Any, convention: str = "half_jump") -> Fraction:
        """x(phase), with phase reduced exactly modulo 1. A phase exactly on a jump takes the C14 value.

        Units: phase in cycles; result in waveform units. Convention: ``half_jump`` (default), ``right`` or ``left``
        (C14). Exactness: exact.
        """
        p = _as_fraction(phase, "phase")
        r = p - math.floor(p)
        i = bisect.bisect_right(self.breaks, r) - 1
        if r == self.breaks[i]:
            lv, _ = self.left_limit(i)
            return _jump_sample_value(lv, self.values[i], convention)
        return self.values[i] + self.slopes[i] * (r - self.breaks[i])

    def sample(self, samples_per_period: int, convention: str = "half_jump", *, start: int = 0,
               count: int | None = None) -> np.ndarray:
        """x[m] = x((start + m) / M) for m = 0 .. count - 1 (default count = M), each value correctly rounded.

        Units: M samples per period; result in waveform units. Convention: C14 at samples exactly on a jump
        (``half_jump`` default; a device convention is declared, never assumed). Exactness: exact rational values,
        correctly rounded to float64.
        """
        M = int(samples_per_period)
        if M < 1:
            raise ValueError("samples_per_period must be >= 1")
        cnt = M if count is None else int(count)
        return np.array([float(self.value(Fraction(start + m, M), convention)) for m in range(cnt)])


def piecewise_linear(breaks: Sequence[Any], values: Sequence[Any], slopes: Sequence[Any]) -> PiecewiseLinear:
    """Build a ``PiecewiseLinear`` from numbers, each converted exactly to a Fraction.

    Units: breaks in cycles in [0, 1); values in waveform units; slopes in units per cycle. Convention: values are
    right limits at the breakpoints. Exactness: exact.
    """
    return PiecewiseLinear(tuple(_as_fraction(b, "break") for b in breaks),
                           tuple(_as_fraction(v, "value") for v in values),
                           tuple(_as_fraction(s, "slope") for s in slopes))


def saw_waveform() -> PiecewiseLinear:
    """The rising saw 2 phi - 1 as a ``PiecewiseLinear``, with the same definition as ``saw_series``.

    Units: cycles; waveform units. Convention: as ``saw_series``. Exactness: exact.
    """
    return piecewise_linear([0], [-1], [2])


def square_waveform() -> PiecewiseLinear:
    """The square wave (+1 on (0, 1/2), -1 on (1/2, 1)) as a ``PiecewiseLinear``, defined as in ``square_series``.

    Units: cycles; waveform units. Convention: as ``square_series``. Exactness: exact.
    """
    return piecewise_linear([0, Fraction(1, 2)], [1, -1], [0, 0])


def triangle_waveform() -> PiecewiseLinear:
    """The triangle 2|2 phi - 1| - 1 as a ``PiecewiseLinear``, defined as in ``triangle_series``.

    Units: cycles; waveform units. Convention: as ``triangle_series``. Exactness: exact.
    """
    return piecewise_linear([0, Fraction(1, 2)], [1, -1], [-4, 4])


def pulse_waveform(duty: Any, *, unipolar: bool = False) -> PiecewiseLinear:
    """The pulse of duty D as a ``PiecewiseLinear``, defined as in ``pulse_series``.

    D = 0 and D = 1 give constant waveforms.

    Units: cycles; waveform units. Convention: as ``pulse_series``. Exactness: exact.
    """
    D = _as_fraction(duty, "duty")
    if not (0 <= D <= 1):
        raise ValueError("duty must be in [0, 1]")
    hi, lo = (1, 0) if unipolar else (1, -1)
    if D == 0:
        return piecewise_linear([0], [lo], [0])
    if D == 1:
        return piecewise_linear([0], [hi], [0])
    return piecewise_linear([0, D], [hi, lo], [0, 0])


def hard_sync(slave: PiecewiseLinear, ratio: Any) -> PiecewiseLinear:
    """Hard sync: the slave waveform runs at ``ratio`` times the master rate, and its phase is reset to 0 at every
    master cycle start (master phase 0).

    Over one master period (phi in [0, 1)), the synced waveform is slave(frac(r phi)). Its breakpoints are
    (j + b_i)/r for every slave breakpoint b_i and slave cycle j, and its slopes are the slave slopes times r.
    The reset at phi = 0 appears as the jump from slave(frac(r)) (the left limit) to slave(0+). With an integer
    ratio the waveform is the slave at harmonic r. With r = 1 it is the slave itself.

    Units: ratio (dimensionless, > 0, used exactly); phi in master cycles. Convention: reset to slave phase 0;
    master time zero at the reset. Exactness: exact (rational breakpoints). Smoothness: jump in general.
    """
    r = _as_fraction(ratio, "ratio")
    if r <= 0:
        raise ValueError("ratio must be > 0")
    entries: list[tuple[Fraction, Fraction, Fraction]] = []
    j = 0
    while Fraction(j) / r < 1:
        for b, v, s in zip(slave.breaks, slave.values, slave.slopes):
            t = (j + b) / r
            if t < 1:
                entries.append((t, v, s * r))
        j += 1
    entries.sort(key=lambda e: e[0])
    return PiecewiseLinear(tuple(e[0] for e in entries), tuple(e[1] for e in entries), tuple(e[2] for e in entries))


def step_ramp_series(waveform: PiecewiseLinear, orders: Any) -> np.ndarray:
    """Fourier series of a piecewise-linear waveform from its jumps and slope changes (the step-plus-ramp model).

    For k >= 1:
        c_k = 2 a_k = sum_i [dJ_i / (j pi k) - dS_i / (2 pi^2 k^2)] e^{-j 2 pi k t_i}
    and c_0 = mean. dJ_i is the jump and dS_i the slope change, in units per cycle, at breakpoint t_i. This is the
    integration-by-parts form behind BLEP and BLAMP corrections. k t_i is reduced exactly modulo 1 (P12).

    Units: phi in cycles; amplitudes in waveform units. Convention: cosine-phase one-sided (C3, C17); time zero at
    phi = 0. Exactness: exact. The float64 error is a few ulp per breakpoint term, summed over breakpoints.
    Smoothness: jump if any dJ != 0, kink if only dS != 0.
    """
    k = _check_orders(orders)
    out = np.zeros(k.shape, dtype=np.complex128)
    out[k == 0] = float(waveform.mean())
    pos = np.flatnonzero(k > 0)
    if pos.size == 0:
        return out
    kk = k[pos]
    kf = kk.astype(np.float64)
    acc = np.zeros(pos.size, dtype=np.complex128)
    for t, dJ, dS in waveform.discontinuities():
        if dJ == 0 and dS == 0:
            continue
        e = np.conj(_cis_turns([int(v) * t.numerator for v in kk], t.denominator))  # e^{-j 2 pi k t}
        acc += (-1j * float(dJ) / (np.pi * kf) - float(dS) / (2.0 * np.pi * np.pi * kf * kf)) * e
    out[pos] = acc
    return out


def step_ramp_tail_bound(waveform: PiecewiseLinear, K: int) -> TailBound:
    """A-priori bounds on the harmonics k > K of a piecewise-linear waveform, from its discontinuities.

    With J = sum |dJ_i| and S = sum |dS_i|:
        |c_k| <= J/(pi k) + S/(2 pi^2 k^2).
    - Jump class (J > 0): |c_k| <= (J/pi + S/(2 pi^2 (K+1)))/k for k > K. Power beyond K < C^2/(2 (K + 1/2)).
    - Kink class (J = 0): |c_k| <= (S/(2 pi^2))/k^2, which gives a uniform bound.

    Units: waveform units. Convention: C3. Exactness: certified_bound. Smoothness: from the waveform.
    """
    K = int(K)
    J = sum(abs(d[1]) for d in waveform.discontinuities())
    S = sum(abs(d[2]) for d in waveform.discontinuities())
    src = "step-plus-ramp |c_k| <= J/(pi k) + S/(2 pi^2 k^2)"
    if J > 0:
        return _tail_from_power_law(K, float(J) / math.pi + float(S) / (2 * math.pi ** 2 * (K + 1)), 1, src)
    return _tail_from_power_law(K, float(S) / (2 * math.pi ** 2), 2, src)


# ------------------------------------------------------------------------------------------ naive sampled saw
def naive_saw_dft(n_samples: int, periods: int, bins: Any, *, start_index: int = 0,
                  convention: str = "half_jump") -> np.ndarray:
    """Exact DFT of the coherently sampled naive (trivial) saw, every alias included.

    Signal: x[n] = 2 ((start_index + n P) mod N)/N - 1, for n = 0 .. N-1 and gcd(P, N) = 1. It contains P periods,
    and its phase is an exact multiple of 1/N. The sample on the jump, where (start_index + n P) = 0 mod N, takes
    the C14 value: 0 for ``half_jump``, -1 for ``right`` (the value 2 phi - 1 at phi = 0, as a naive oscillator
    computes it), or +1 for ``left``.

    DFT: X[b] = sum_n x[n] e^{-j 2 pi b n / N}. With k0 = b P^{-1} mod N and q = start_index:
        X[b] = e^{j 2 pi k0 q / N} j cot(pi k0 / N) + (v_jump - 0) e^{-j 2 pi b n_j / N}
    where n_j = -q P^{-1} mod N is the jump sample. X[b] = 0 at k0 = 0 for half_jump. k0 is reduced to
    (-N/2, N/2] before cot is evaluated, and cos and sin come from an exact octant reduction (P12). Without that
    reduction, round 1 measured 1.2e-10 instead of 9e-13.

    Units: N samples, P periods; bins are integers, reduced mod N. X is the raw DFT, not normalised (C1: divide by
    N for the two-sided amplitude).
    Convention: C1 DFT sign; time zero at n = 0; C14 at the jump. Exactness: exact closed form, float64 relative
    error of a few ulp per bin. Smoothness: jump (the folded series of a discontinuous waveform).
    """
    N = int(n_samples)
    P = int(periods)
    if N < 1 or P < 1:
        raise ValueError("n_samples and periods must be >= 1")
    if math.gcd(P, N) != 1:
        raise ValueError("gcd(periods, n_samples) must be 1 (coherent, one sample per phase index)")
    q = int(start_index) % N
    Pinv = pow(P, -1, N) if N > 1 else 0
    n_jump = (-q * Pinv) % N
    delta = float(_jump_sample_value(Fraction(1), Fraction(-1), convention))  # relative to the half-jump value 0
    b = np.atleast_1d(np.asarray(bins)).astype(np.int64)
    out = np.zeros(b.shape, dtype=np.complex128)
    for i, bv in enumerate(b.tolist()):
        k0 = (bv * Pinv) % N
        if 2 * k0 > N:
            k0 -= N  # cot has period pi: reduce to (-N/2, N/2]
        val = 0j
        if k0 != 0:
            c, s = _cos_sin_turns(k0, 2 * N)  # angle pi k0 / N, |angle| <= pi/2
            val = 1j * (c / s)
            if q:
                pc, ps = _cos_sin_turns(k0 * q, N)
                val *= complex(pc, ps)
        if delta != 0.0:
            ec, es = _cos_sin_turns(-bv * n_jump, N)
            val += delta * complex(ec, es)
        out[i] = val
    return out


# ------------------------------------------------------------------------------------------------- Bessel J_n
@functools.lru_cache(maxsize=16384)
def _bessel_series(n: int, h: Fraction, shift: int, rel_tol: Fraction, abs_tol: Fraction
                   ) -> tuple[Fraction, Fraction, int]:
    """S = sum_{m>=0} (-1)^m h^(2m+n-shift) / (m! (m+n)!) in exact integer arithmetic, for n >= shift >= 0 and
    rational h = x/2.

    shift = 0 gives J_n(x). shift = 1 gives J_n(x)/h = 2 J_n(x)/x, which is finite at x = 0.

    Stopping rule. The series stops once the next term decreases (h^2 < (m+1)(m+n+1); the ratios then keep
    decreasing) and is at most max(rel_tol |S_m|, abs_tol). The remainder of the alternating series is then at most
    that next term.

    Returns (S_m, bound on |remainder|, number of terms).
    Units: none. Convention: DLMF 10.2.2 power series. Exactness: exact with certified remainder.
    """
    if n < shift or shift < 0:
        raise ValueError("need n >= shift >= 0")
    p, qd = h.numerator, h.denominator
    e0 = n - shift
    if p == 0:
        return (Fraction(1, math.factorial(n)) if e0 == 0 else Fraction(0)), Fraction(0), 1
    p2, q2 = p * p, qd * qd
    term = p ** e0  # signed numerator of term_m over D_m (without (-1)^m)
    den = qd ** e0 * math.factorial(n)  # D_0
    num = term  # numerator of S_0 over D_0
    m = 0
    while True:
        mult = q2 * (m + 1) * (m + 1 + n)
        nxt = term * p2  # |term_{m+1}| = |nxt| / (den * mult)
        new_den = den * mult
        if p2 < mult:
            a = abs(nxt)
            if a * abs_tol.denominator <= abs_tol.numerator * new_den or \
                    a * rel_tol.denominator * den <= rel_tol.numerator * abs(num) * new_den:
                return Fraction(num, den), Fraction(a, new_den), m + 1
        sign = -1 if (m % 2 == 0) else 1  # sign of term_{m+1} = (-1)^{m+1}
        num = num * mult + sign * nxt
        den = new_den
        term = nxt
        m += 1


def _negative_order_sign(n: int) -> int:
    """(-1)^n for n < 0, and 1 for n >= 0: J_{-n}(x) = (-1)^n J_n(x) for integer n (DLMF 10.4.1).

    Units: none. Convention: integer order. Exactness: exact.
    """
    return -1 if (n < 0 and (-n) % 2 == 1) else 1


def bessel_j_with_bound(n: int, x: Any) -> tuple[float, float]:
    """J_n(x) for integer n and real x, with a rigorous bound on |returned value - J_n(x)|.

    Method. The power series (DLMF 10.2.2) is evaluated in exact rational arithmetic, with x used exactly (a float
    argument means its exact binary64 value). The returned bound is the certified alternating-tail bound plus the
    exact error of the conversion to float64 (at most half an ulp), rounded up. Negative orders use
    J_{-n}(x) = (-1)^n J_n(x) (DLMF 10.4.1); negative x
    follows from the series itself, J_n(-x) = (-1)^n J_n(x).

    Cost: the number of terms is about e|x|/2 plus the precision needed, using big-integer arithmetic. Keep |x| up
    to a few hundred.

    Units: x dimensionless (radians of modulation index). Convention: J_n of the first kind.
    Exactness: exact series with certified bound (relative stopping 2^-64; absolute guard 1e-400). Smoothness:
    analytic.
    """
    n = int(n)
    X = _as_fraction(x, "x")
    S, R, _ = _bessel_series(abs(n), X / 2, 0, _SERIES_REL_TOL, _SERIES_ABS_TOL)
    v = float(S)
    bound = _float_up(R + abs(Fraction(v) - S))  # series remainder plus the exact float conversion error
    return _negative_order_sign(n) * v, bound


def bessel_j(n: int, x: Any) -> float:
    """J_n(x) as a float. See ``bessel_j_with_bound`` for method and bound.

    Units: x dimensionless. Convention: first kind, integer order. Exactness: exact series with certified bound.
    """
    return bessel_j_with_bound(n, x)[0]


def bessel_omitted_bound(beta: Any, n_max: int) -> float:
    """Upper bound on sum_{|n| > n_max} |J_n(beta)|, the total amplitude of the sidebands omitted beyond |n| = n_max.

    Method. |J_n(x)| <= |x/2|^n / n! for real x and n >= 0 (DLMF 10.14.4 with Im x = 0), applied to both signs of
    n. The tail of the exponential series is summed exactly, term by term, until the term ratio is below 1/2. The
    rest is bounded by a geometric series.

    Units: beta dimensionless. Convention: amplitudes relative to a unit carrier. Exactness: certified_bound
    (exact rational, rounded up).
    """
    h = abs(_as_fraction(beta, "beta")) / 2
    n_max = int(n_max)
    if n_max < 0:
        raise ValueError("n_max must be >= 0")
    if h == 0:
        return 0.0
    n = n_max + 1
    t = h ** n / math.factorial(n)
    total = Fraction(0)
    while 2 * h >= n + 1:  # ratio h/(n+1) >= 1/2: sum explicitly
        total += t
        t = t * h / (n + 1)
        n += 1
    total += t / (1 - h / (n + 1))  # t_n + t_{n+1} + ... with ratios <= h/(n+1) < 1/2
    return _float_up(2 * total)


def bessel_j_sequence(n_max: int, x: Any, *, tolerance: float = 1e-14) -> tuple[np.ndarray, dict]:
    """J_0(x) .. J_{n_max}(x) by Miller's backward recurrence, normalised by J_0 + 2 sum_{k>=1} J_{2k} = 1.

    Method. The recurrence is J_{k-1} = (2k/x) J_k - J_{k+1}. The normalisation is the generating function DLMF
    10.12.1 at t = 1. This is a second, distinct algorithm from the exact series, cheap for large |x|.

    Convergence record. The recurrence runs from start order M (even, >= max(n_max, |x|) + 20 + sqrt(160
    max(n_max, |x|, 1))) and again from 2M. The record holds the maximum absolute difference between the two runs.
    The result is accepted when that difference is <= ``tolerance``; otherwise ArithmeticError is raised, with code
    REFERENCE_NOT_CONVERGED (C9).

    Units: x dimensionless. Convention: first kind; J_n(-x) = (-1)^n J_n(x).
    Exactness: converged_with_record (float64). Smoothness: analytic.
    """
    n_max = int(n_max)
    if n_max < 0:
        raise ValueError("n_max must be >= 0")
    xv = float(_as_fraction(x, "x"))
    if xv == 0.0:
        out = np.zeros(n_max + 1)
        out[0] = 1.0
        return out, {"method": "x = 0 exact", "converged": True, "max_abs_difference": 0.0, "start_orders": []}
    ax = abs(xv)

    def run(start: int) -> np.ndarray:
        vals = np.zeros(start + 2)
        vals[start] = 1e-300
        j_next, j_cur = 0.0, 1e-300
        for k in range(start, 0, -1):
            j_prev = (2.0 * k / ax) * j_cur - j_next
            vals[k - 1] = j_prev
            j_next, j_cur = j_cur, j_prev
            if abs(j_cur) > 1e250:
                vals[k - 1:] *= 1e-250
                j_cur *= 1e-250
                j_next *= 1e-250
        norm = vals[0] + 2.0 * math.fsum(vals[2:start + 1:2])
        return vals[: n_max + 1] / norm

    big = max(n_max, ax, 1.0)
    m0 = int(math.ceil(max(n_max, ax) + 20 + math.sqrt(160.0 * big)))
    m0 += m0 % 2
    a, b = run(m0), run(2 * m0)
    diff = float(np.max(np.abs(a - b)))
    record = {"method": "Miller backward recurrence", "start_orders": [m0, 2 * m0], "max_abs_difference": diff,
              "tolerance": tolerance, "converged": diff <= tolerance}
    if not record["converged"]:
        raise ArithmeticError(f"REFERENCE_NOT_CONVERGED: Miller recurrence difference {diff:.3g} > {tolerance:.3g}")
    if xv < 0:
        b = b * np.where(np.arange(n_max + 1) % 2 == 1, -1.0, 1.0)
    return b, record


# -------------------------------------------------------------------------------- Jacobi-Anger sideband sets
@dataclass(frozen=True)
class Sideband:
    """One Jacobi-Anger sideband before reflection.

    Fields:
    - ``order`` n.
    - ``frequency_hz``: the signed frequency fc + n fm, as a Fraction.
    - ``amplitude``: the cosine-phase complex amplitude at that signed frequency (C3).
    - ``amplitude_error_bound``: the bound on |amplitude error| inherited from the Bessel series.

    Units: Hz (the caller's unit); waveform units. Convention: C3 (cosine phase, peak amplitude). Exactness: exact
    with certified bound.
    """

    order: int
    frequency_hz: Fraction
    amplitude: complex
    amplitude_error_bound: float


@dataclass(frozen=True)
class Line:
    """A spectral line after reflection below 0 Hz and coherent summation.

    Fields:
    - ``frequency_hz``: >= 0.
    - ``amplitude``: cosine-phase complex amplitude, real at 0 Hz.
    - ``orders``: the contributing sideband orders.
    - ``reflected_orders``: the orders that arrived by reflection, with their amplitudes conjugated.
    - ``amplitude_error_bound``: the sum of the contributors' bounds.

    Units: Hz; waveform units. Convention: C3 and C16 (complex sum, never power). Exactness: exact with certified
    bound.
    """

    frequency_hz: Fraction
    amplitude: complex
    orders: tuple[int, ...]
    reflected_orders: tuple[int, ...]
    amplitude_error_bound: float


def _reflect_below_zero(frequency: Fraction, amplitude: complex) -> tuple[Fraction, complex, bool]:
    """Re{s e^{j 2 pi f t}} with f < 0 equals Re{s* e^{j 2 pi |f| t}}: move to |f| and conjugate. At f = 0 the
    line is the real number Re{s}.

    Units: Hz; waveform units. Convention: C3. This is continuous-time reflection, not aliasing (folding at fs/2
    belongs to reference/folding.py). Exactness: exact.
    """
    if frequency < 0:
        return -frequency, amplitude.conjugate(), True
    if frequency == 0:
        return frequency, complex(amplitude.real, 0.0), False
    return frequency, amplitude, False


def _coherent_sum(amplitudes: Sequence[complex]) -> complex:
    """Complex sum of the amplitudes of lines at one frequency (C3, C16: never a power sum). Real and imaginary
    parts are summed with math.fsum.

    Units: waveform units. Convention: C3. Exactness: exact up to one final rounding per part.
    """
    return complex(math.fsum(a.real for a in amplitudes), math.fsum(a.imag for a in amplitudes))


def reflect_and_sum(components: Iterable[Any]) -> tuple[Line, ...]:
    """Reflect components below 0 Hz (with conjugation) and add the components at each frequency coherently.

    Input. Each component is a ``Sideband``, or a tuple (frequency, amplitude[, order[, error_bound]]). The signed
    frequency is a Fraction (or an exact number) and the amplitude is the cosine-phase complex amplitude at that
    signed frequency.

    Output. ``Line`` objects sorted by frequency (>= 0). Frequencies above any sample rate are returned unchanged:
    no folding is done here (``reference/folding.py``).

    Units: Hz; waveform units. Convention: C3, C16 (coherent sum; a line at 0 Hz is real). Exactness: exact.
    """
    groups: dict[Fraction, list[tuple[complex, int | None, bool, float]]] = {}
    for comp in components:
        if isinstance(comp, Sideband):
            f, s, order, eb = comp.frequency_hz, comp.amplitude, comp.order, comp.amplitude_error_bound
        else:
            f, s = comp[0], comp[1]
            order = comp[2] if len(comp) > 2 else None
            eb = float(comp[3]) if len(comp) > 3 else 0.0
        f2, s2, refl = _reflect_below_zero(_as_fraction(f, "frequency"), complex(s))
        groups.setdefault(f2, []).append((s2, order, refl, eb))
    lines = []
    for f in sorted(groups):
        items = groups[f]
        amp = _coherent_sum([it[0] for it in items])
        if f == 0:
            amp = complex(amp.real, 0.0)
        lines.append(Line(f, amp,
                          tuple(it[1] for it in items if it[1] is not None),
                          tuple(it[1] for it in items if it[2] and it[1] is not None),
                          math.fsum(it[3] for it in items)))
    return tuple(lines)


@dataclass(frozen=True)
class SidebandSet:
    """A truncated Jacobi-Anger expansion.

    Fields:
    - ``kind``: ``pm`` or ``fm``.
    - ``carrier_hz``, ``modulator_hz``: exact Fractions.
    - ``beta``: the modulation index, exact.
    - ``sidebands``: the sidebands for |n| <= n_max.
    - ``omitted_amplitude_bound``: an upper bound on sum_{|n| > n_max} |A J_n(beta)|.

    ``lines()`` returns the reflected, coherently summed spectrum. The signal is exactly
    sum over all n of Re{amplitude_n e^{j 2 pi (fc + n fm) t}}.

    Units: Hz; waveform units. Convention: C3. Exactness: exact with certified truncation bound.
    """

    kind: str
    carrier_hz: Fraction
    modulator_hz: Fraction
    beta: Fraction
    sidebands: tuple[Sideband, ...]
    omitted_amplitude_bound: float

    def lines(self) -> tuple[Line, ...]:
        """Reflected and coherently summed lines (``reflect_and_sum``).

        Units: Hz; waveform units. Convention: C3, C16. Exactness: exact with certified bound.
        """
        return reflect_and_sum(self.sidebands)


def _choose_n_max(beta: Fraction, tol: float) -> int:
    """Smallest n_max >= ceil(|beta|) whose omitted-sideband bound (DLMF 10.14.4) is <= tol.

    Units: none. Convention: none. Exactness: certified_bound.
    """
    if beta == 0:
        return 0
    n = int(math.ceil(abs(beta)))
    while bessel_omitted_bound(beta, n) > tol:
        n += 1
    return n


def _sideband_set(kind: str, fc: Fraction, fm: Fraction, beta: Fraction, amplitude: float, phase_c: float,
                  phase_m: float, n_max: int | None, omitted_tolerance: float) -> SidebandSet:
    if fc < 0 or fm <= 0:
        raise ValueError("need carrier >= 0 and modulator > 0")
    A = float(amplitude)
    if n_max is None:
        n_max = _choose_n_max(beta, omitted_tolerance)
    n_max = int(n_max)
    sbs = []
    for n in range(-n_max, n_max + 1):
        J, Jb = bessel_j_with_bound(n, beta)
        ph = phase_c + n * phase_m
        s = A * J * complex(math.cos(ph), math.sin(ph))
        sbs.append(Sideband(n, fc + n * fm, s, abs(A) * Jb * (1.0 + 1e-15) + 4e-16 * abs(s)))
    return SidebandSet(kind, fc, fm, beta, tuple(sbs), abs(A) * bessel_omitted_bound(beta, n_max) * _BOUND_SAFETY)


def pm_sidebands(carrier_hz: Any, modulator_hz: Any, beta: Any, *, amplitude: float = 1.0,
                 carrier_phase_rad: float = 0.0, modulator_phase_rad: float = 0.0, n_max: int | None = None,
                 omitted_tolerance: float = 1e-18) -> SidebandSet:
    """Phase modulation x(t) = A cos(2 pi fc t + phi_c + beta sin(2 pi fm t + phi_m)), by Jacobi-Anger.

    Expansion: e^{j beta sin theta} = sum_n J_n(beta) e^{j n theta} (DLMF 10.12.1 with t = e^{j theta}). Sideband n
    sits at the signed frequency fc + n fm, with complex amplitude A J_n(beta) e^{j(phi_c + n phi_m)}.
    - J_{-n} = (-1)^n J_n.
    - A sideband below 0 Hz reflects with conjugation (``lines()``). This is continuous-time theory, not aliasing.
    - A cosine modulator is the case phi_m -> phi_m + pi/2.
    - n_max defaults to the smallest order whose omitted bound is <= ``omitted_tolerance`` |A|.

    Units: fc, fm in Hz (exact Fractions; fc >= 0, fm > 0); beta in radians (exact); phases in radians; A in
    waveform units. Convention: cosine phase (C3, C17); time zero at t = 0. Exactness: exact (Bessel series with
    certified bound; truncation certified by DLMF 10.14.4). Smoothness: analytic.
    """
    return _sideband_set("pm", _as_fraction(carrier_hz, "carrier_hz"), _as_fraction(modulator_hz, "modulator_hz"),
                         _as_fraction(beta, "beta"), amplitude, float(carrier_phase_rad),
                         float(modulator_phase_rad), n_max, omitted_tolerance)


def fm_sidebands(carrier_hz: Any, modulator_hz: Any, deviation_hz: Any, *, amplitude: float = 1.0,
                 carrier_phase_rad: float = 0.0, modulator_phase_rad: float = 0.0, n_max: int | None = None,
                 omitted_tolerance: float = 1e-18) -> SidebandSet:
    """Frequency modulation with instantaneous frequency f(t) = fc + df cos(2 pi fm t + phi_m), with the phase
    integrated from t = 0:

        x(t) = A cos(phi_c + 2 pi integral_0^t f) = A cos(2 pi fc t + phi_c + beta [sin(2 pi fm t + phi_m) - sin phi_m])

    with beta = df/fm, exactly. This is ``pm_sidebands`` with carrier phase phi_c - beta sin(phi_m). The constant
    of integration is kept: an FM oscillator starting at carrier phase phi_c realises it.

    Units: fc, fm, df in Hz (exact Fractions); phases in radians; A in waveform units. Convention: cosine phase
    (C3, C17); time zero at t = 0. Exactness: exact (as ``pm_sidebands``). Smoothness: analytic.
    """
    fm = _as_fraction(modulator_hz, "modulator_hz")
    if fm <= 0:
        raise ValueError("modulator must be > 0")
    beta = _as_fraction(deviation_hz, "deviation_hz") / fm
    pc = float(carrier_phase_rad) - float(beta) * math.sin(float(modulator_phase_rad))
    return _sideband_set("fm", _as_fraction(carrier_hz, "carrier_hz"), fm, beta, amplitude, pc,
                         float(modulator_phase_rad), n_max, omitted_tolerance)


# ------------------------------------------------------------------------------------ feedback FM (Kepler)
def feedback_fm_series(beta: Any, orders: Any) -> np.ndarray:
    """Harmonics of continuous-time feedback FM y(theta) = sin(theta + beta y), for 0 <= beta < 1 (Kepler-Bessel).

    Derivation. With u = theta + beta y, Kepler's equation u - beta sin u = theta holds, and y = sin u. Then
        y(theta) = sum_{n>=1} b_n sin(n theta),   b_n = (2/(n beta)) J_n(n beta),
    so the cosine-phase amplitude is c_n = -j b_n, and c_0 = 0 (y is odd). b_n is evaluated directly as the exact
    series of 2 J_n(x)/x with x = n beta. It is therefore exact at beta = 0, where c_1 = -j and all other
    harmonics vanish.

    Status: the classical Kepler-Bessel series. It was verified numerically (round 1 V-FM-5, and the tests here
    against a Newton solution of Kepler's equation). Its primary source has not been confirmed. For beta >= 1 the
    continuous problem is not single-valued, and only a declared discrete recursion can serve as reference. That
    recursion is not this function.

    Units: theta = 2 pi phi (phi in cycles of the carrier); beta dimensionless (exact); amplitude in waveform units
    (peak <= 1). Convention: cosine-phase one-sided (C3, C17); time zero where theta = 0 and y = 0.
    Exactness: exact series with certified remainder (relative 2^-64 per coefficient); truncation by
    ``feedback_fm_tail_bound``. Smoothness: analytic for beta < 1.
    """
    b = _as_fraction(beta, "beta")
    if not (0 <= b < 1):
        raise ValueError("feedback FM series requires 0 <= beta < 1")
    k = _check_orders(orders)
    out = np.zeros(k.shape, dtype=np.complex128)
    for i, kv in enumerate(k.tolist()):
        if kv == 0:
            continue
        S, _, _ = _bessel_series(kv, kv * b / 2, 1, _SERIES_REL_TOL, _SERIES_ABS_TOL)  # 2 J_n(n b)/(n b)
        out[i] = complex(0.0, -float(S))
    return out


def feedback_fm_tail_bound(beta: Any, K: int) -> TailBound:
    """Bound on the harmonics n > K of continuous feedback FM, for 0 <= beta < 1.

    Method. DLMF 10.14.5 (nu = n, 0 < x = beta <= 1) gives |J_n(n beta)| <= rho^n, with
    rho = beta e^{sqrt(1 - beta^2)} / (1 + sqrt(1 - beta^2)) < 1. Hence |b_n| <= (2/(n beta)) rho^n and
        sum_{n>K} |b_n| <= (2/((K+1) beta)) rho^{K+1} / (1 - rho)   (uniform error bound),
        sum_{n>K} |b_n|^2 / 2 <= (sum_{n>K} |b_n|)^2 / 2           (power bound).

    Units: waveform units. Convention: C3. Exactness: certified_bound (float64 with relative 1e-12 margin).
    Smoothness: analytic.
    """
    b = float(_as_fraction(beta, "beta"))
    K = int(K)
    if not (0 <= b < 1) or K < 0:
        raise ValueError("need 0 <= beta < 1 and K >= 0")
    src = "DLMF 10.14.5: |J_n(n x)| <= (x e^sqrt(1-x^2) / (1 + sqrt(1-x^2)))^n, 0 < x <= 1"
    if b == 0.0:
        return TailBound(K, SMOOTHNESS_ANALYTIC, 0.0, 0.0, "c_n = 0 for n >= 2", src)
    w = math.sqrt(1.0 - b * b)
    rho = b * math.exp(w) / (1.0 + w)
    sup = (2.0 / ((K + 1) * b)) * rho ** (K + 1) / (1.0 - rho) * _BOUND_SAFETY
    return TailBound(K, SMOOTHNESS_ANALYTIC, 0.5 * sup * sup * _BOUND_SAFETY, sup,
                     f"|c_n| <= (2/(n beta)) * {rho!r}^n", src)


# ------------------------------------------------------------------------------------- phase accumulator
def _round_rational(v: Fraction, mode: str) -> int:
    """Round a rational exactly: ``nearest_even`` (ties to even), ``nearest_half_up``, ``floor`` or ``ceil``.

    Units: none. Convention: as named. Exactness: exact.
    """
    fl = v.numerator // v.denominator
    if mode == "floor":
        return fl
    if mode == "ceil":
        return -((-v.numerator) // v.denominator)
    if mode not in ("nearest_even", "nearest_half_up"):
        raise ValueError(f"unknown rounding {mode!r}; choose from {ROUNDING_MODES}")
    frac = v - fl
    half = Fraction(1, 2)
    if frac > half:
        return fl + 1
    if frac < half:
        return fl
    if mode == "nearest_half_up":
        return fl + 1
    return fl if fl % 2 == 0 else fl + 1


def _check_bits(bits: int) -> int:
    b = int(bits)
    if b < 1:
        raise ValueError("bits must be >= 1")
    return b


def _check_increment(increment: int, bits: int) -> int:
    inc = int(increment)
    if not (0 <= inc < (1 << bits)):
        raise ValueError(f"increment must be in [0, 2^{bits})")
    return inc


def accumulator_increment(target_hz: Any, fs_hz: Any, bits: int, rounding: str = "nearest_even") -> int:
    """Integer increment I of an N-bit phase accumulator for a target frequency: I = round(f 2^N / fs).

    Rounding is exact and declared by the caller: ``nearest_even``, ``nearest_half_up``, ``floor`` (truncation) or
    ``ceil``. ValueError is raised if I falls outside [0, 2^N), which happens for targets at or above fs.

    Units: target and fs in Hz (exact; a float means its exact binary value, a Decimal its exact decimal value);
    N in bits; I is an integer. Convention: the phase is in units of 2^-N cycles. Exactness: exact.
    """
    N = _check_bits(bits)
    f = _as_fraction(target_hz, "target_hz")
    fs = _as_fraction(fs_hz, "fs_hz")
    if fs <= 0 or f < 0:
        raise ValueError("need fs > 0 and target >= 0")
    inc = _round_rational(f * (1 << N) / fs, rounding)
    if not (0 <= inc < (1 << N)):
        raise ValueError(f"increment {inc} outside [0, 2^{N}): target at or above fs")
    return inc


def accumulator_frequency(increment: int, fs_hz: Any, bits: int) -> Fraction:
    """Device-realised frequency of an N-bit accumulator with increment I: f_q = I fs / 2^N exactly (C2, P5).

    Units: Hz (exact Fraction); fs in Hz; N in bits. Convention: phase advance I/2^N cycles per sample, in [0, fs).
    Exactness: exact.
    """
    N = _check_bits(bits)
    inc = _check_increment(increment, N)
    fs = _as_fraction(fs_hz, "fs_hz")
    if fs <= 0:
        raise ValueError("fs must be > 0")
    return Fraction(inc, 1 << N) * fs


def accumulator_period(increment: int, bits: int) -> tuple[int, int]:
    """(period in samples, wraps per period) = (2^N / g, I / g), with g = gcd(I, 2^N). I = 0 gives (1, 0).

    Units: samples; wraps (count). Convention: the state returns to its initial value after one period.
    Exactness: exact.
    """
    N = _check_bits(bits)
    inc = _check_increment(increment, N)
    if inc == 0:
        return 1, 0
    g = math.gcd(inc, 1 << N)
    return (1 << N) // g, inc // g


def accumulator_state(increment: int, bits: int, n: int, initial_state: int = 0) -> tuple[int, int]:
    """(state, wraps) after n samples: state = (phi_0 + n I) mod 2^N and wraps = floor((phi_0 + n I) / 2^N).

    There is no drift: the phase is exact at every sample.

    Units: state in units of 2^-N cycles; n in samples; wraps as a count. Convention: the state before sample 0 is
    phi_0. Exactness: exact (Python integers; any N and n).
    """
    N = _check_bits(bits)
    inc = _check_increment(increment, N)
    phi0 = int(initial_state)
    if not (0 <= phi0 < (1 << N)):
        raise ValueError("initial_state must be in [0, 2^N)")
    n = int(n)
    if n < 0:
        raise ValueError("n must be >= 0")
    w, s = divmod(phi0 + n * inc, 1 << N)
    return s, w


def accumulator_states(increment: int, bits: int, n_samples: int, initial_state: int = 0) -> np.ndarray:
    """States (phi_0 + n I) mod 2^N for n = 0 .. n_samples-1, as uint64 (vectorised; N <= 64).

    Method: unsigned 64-bit arithmetic wraps modulo 2^64, and 2^N divides 2^64, so masking gives the exact
    residue.

    Units: state in units of 2^-N cycles. Convention: as ``accumulator_state``. Exactness: exact.
    """
    N = _check_bits(bits)
    if N > 64:
        raise ValueError("vectorised states need bits <= 64; use accumulator_state")
    inc = _check_increment(increment, N)
    phi0 = int(initial_state)
    if not (0 <= phi0 < (1 << N)):
        raise ValueError("initial_state must be in [0, 2^N)")
    n = np.arange(int(n_samples), dtype=np.uint64)
    with np.errstate(over="ignore"):
        s = n * np.uint64(inc) + np.uint64(phi0)
    if N < 64:
        s &= np.uint64((1 << N) - 1)
    return s


def rational_cents(f_hz: Any, f_ref_hz: Any) -> float:
    """Cents = 1200 log2(f / f_ref) (C12), evaluated from the exact ratio.

    Method. The ratio is scaled exactly by 2^e into [3/4, 3/2), then
        cents = 1200 e + (1200 / ln 2) log1p(r - 1).
    The result is accurate to a few ulp, including the tiny tuning errors of wide accumulators (around 1e-8 cents),
    where 1200 log2(f) - 1200 log2(f_ref) would cancel.

    Units: Hz in, cents out (field suffix ``_cents``). Convention: positive when f > f_ref. Exactness: exact ratio;
    float64 evaluation of a few ulp.
    """
    f = _as_fraction(f_hz, "f_hz")
    fr = _as_fraction(f_ref_hz, "f_ref_hz")
    if f <= 0 or fr <= 0:
        raise ValueError("cents need positive frequencies")
    r = f / fr
    e = r.numerator.bit_length() - r.denominator.bit_length()
    r = r / Fraction(2) ** e if e >= 0 else r * Fraction(2) ** (-e)
    while r >= Fraction(3, 2):
        r /= 2
        e += 1
    while r < Fraction(3, 4):
        r *= 2
        e -= 1
    return 1200.0 * e + (1200.0 / math.log(2.0)) * math.log1p(float(r - 1))


def equal_tempered_hz(midi_note: int, a4_hz: Any = 440, *, digits: int = 60) -> Decimal:
    """12-TET frequency a4 * 2^((m - 69)/12), as a Decimal with ``digits`` significant digits.

    Accumulator targets are irrational. This Decimal is the rational stand-in, and ``accumulator_tuning`` uses it
    exactly. Its relative representation error is <= 10^(1 - digits).

    Units: MIDI note number; Hz. Convention: MIDI 69 = A4 = a4_hz. Exactness: exact to the stated precision
    (Decimal, round-half-even).
    """
    m = int(midi_note)
    with localcontext() as ctx:
        ctx.prec = int(digits)
        a4 = Decimal(_as_fraction(a4_hz, "a4_hz").numerator) / Decimal(_as_fraction(a4_hz, "a4_hz").denominator)
        return +(a4 * (Decimal(2) ** (Decimal(m - 69) / Decimal(12))))


@dataclass(frozen=True)
class AccumulatorTuning:
    """Exact tuning of an N-bit integer phase accumulator for one target frequency (C2 P5, C12).

    Fields:
    - ``bits``, ``increment``, ``rounding``.
    - ``target_hz``, ``realised_hz``, ``error_hz``: Fractions, with error = realised - target.
    - ``tuning_error_cents``: float (``rational_cents``).
    - ``resolution_hz``: fs/2^N.
    - ``max_rounding_error_hz``: fs/2^(N+1) for nearest modes, fs/2^N for floor or ceil.
    - ``period_samples``, ``wraps_per_period``.

    Units: as the field suffixes. Convention: realised frequency I fs/2^N. Exactness: exact (cents to a few ulp).
    """

    bits: int
    increment: int
    rounding: str
    target_hz: Fraction
    realised_hz: Fraction
    error_hz: Fraction
    tuning_error_cents: float
    resolution_hz: Fraction
    max_rounding_error_hz: Fraction
    period_samples: int
    wraps_per_period: int


def accumulator_tuning(target_hz: Any, fs_hz: Any, bits: int, rounding: str = "nearest_even") -> AccumulatorTuning:
    """Increment, realised frequency, period, wrap count and tuning error in cents for one target.

    Units: Hz, bits, samples, cents. Convention: as ``accumulator_increment`` and ``accumulator_frequency``.
    Exactness: exact (cents: a few ulp).
    """
    N = _check_bits(bits)
    f = _as_fraction(target_hz, "target_hz")
    fs = _as_fraction(fs_hz, "fs_hz")
    inc = accumulator_increment(f, fs, N, rounding)
    fq = accumulator_frequency(inc, fs, N)
    period, wraps = accumulator_period(inc, N)
    res = fs / (1 << N)
    return AccumulatorTuning(N, inc, rounding, f, fq, fq - f,
                             rational_cents(fq, f) if (fq > 0 and f > 0) else float("nan"),
                             res, res / 2 if rounding.startswith("nearest") else res, period, wraps)


# ------------------------------------------------------------------------------- additive synthesis
def band_limited_orders(f0_hz: Any, fs_hz: Any, *, nyquist: str = "exclude") -> tuple[int, ...]:
    """Harmonic orders k >= 1 of the ideal band-limited oscillator: k f0 < fs/2, or <= fs/2 with ``include``.

    A harmonic exactly at fs/2 is degenerate: its sampled amplitude depends on its phase (M2.3 §2.3). It is
    therefore declared included or excluded, never assumed.

    Units: Hz (exact). Convention: one-sided orders. Exactness: exact (rational comparisons).
    """
    f0 = _as_fraction(f0_hz, "f0_hz")
    fs = _as_fraction(fs_hz, "fs_hz")
    if f0 <= 0 or fs <= 0:
        raise ValueError("need f0 > 0 and fs > 0")
    if nyquist not in ("exclude", "include"):
        raise ValueError("nyquist must be 'exclude' or 'include'")
    kmax = (fs / 2) / f0
    top = math.floor(kmax)
    if nyquist == "exclude" and top == kmax:
        top -= 1
    return tuple(range(1, int(top) + 1))


def additive_samples(coefficients: Mapping[int, complex], f0_cycles_per_sample: Any, n_samples: int, *,
                     start: int = 0) -> np.ndarray:
    """Band-limited additive synthesis x[n] = c_0 + sum_k Re{c_k e^{j 2 pi k nu n}}, for n = start .. start+n_samples-1.

    The phase k nu n, with nu = f0/fs exact, is reduced modulo 1 in integer arithmetic before each cos and sin, so
    the result does not degrade at large n (P12). A k = 0 entry is the DC value and must be real.

    Units: nu in cycles per sample (exact Fraction: f0/fs); n in samples; amplitudes in waveform units.
    Convention: cosine-phase one-sided c_k (C3, C17); time zero at n = 0. Exactness: exact phases. The float64
    evaluation error is <= about (K + 2) eps sum_k |c_k| per sample. Smoothness: analytic (finite sum).
    """
    nu = _as_fraction(f0_cycles_per_sample, "f0_cycles_per_sample")
    p, q = nu.numerator, nu.denominator
    cnt = int(n_samples)
    if cnt < 0:
        raise ValueError("n_samples must be >= 0")
    n = np.arange(int(start), int(start) + cnt, dtype=np.int64)
    out = np.zeros(cnt)
    nmax = int(np.max(np.abs(n))) if cnt else 0
    for k in sorted(coefficients):
        c = complex(coefficients[k])
        if k < 0:
            raise ValueError("orders must be >= 0")
        if k == 0:
            if c.imag != 0.0:
                raise ValueError("the DC coefficient must be real (C3)")
            out += c.real
            continue
        a = (k * p) % q
        if q < (1 << 30) and nmax < (1 << 31):
            cis = _cis_turns(np.mod(a * n, q), q)  # a < 2^30, |n| < 2^31: the product fits int64
        else:
            cis = _cis_turns([(a * int(v)) % q for v in n.tolist()], q)
        out += c.real * cis.real - c.imag * cis.imag
    return out
