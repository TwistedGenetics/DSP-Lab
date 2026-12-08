"""SciPy-free reference distribution functions (M2.6 round 6; gap G1 of docs/M2_6_SHARED_STATISTICS_CATALOGUE.md).

Regularised incomplete beta function I_x(a, b) and, built on it, the central F, Student t and binomial laws (CDF,
survival function, quantile by bracketed bisection), the Clopper-Pearson interval, and the noncentral F law (Poisson
mixture of central beta terms). NumPy is not needed: the module imports the standard library and
``dsp_lab.reference.convergence`` only (C13). Production code takes these laws from SciPy; this module is the
independent reference route, and the tests compare the two on a stated grid.

Conventions
-----------
* Probabilities are in [0, 1]; "cdf" is P(X <= x), "sf" is P(X > x); for the binomial law sf(k) = P(X > k).
* Degrees of freedom are real and > 0 (non-integer values are allowed: Satterthwaite dof).
* The noncentrality lambda of F'(d1, d2; lambda) is that of the numerator chi-square (SciPy's ``nc``).
* Quantile functions return the midpoint of a bisection bracket that has closed to float64 resolution.
* Confidence intervals take the confidence LEVEL (0.95), never alpha; ``side`` is spelled out.

Exactness classes (C10), stated per function in its docstring
-------------------------------------------------------------
* ``beta_inc``: converged with record. The continued fraction (Gauss; DLMF 8.17.22) is evaluated convergent by
  convergent and stopped when the last four convergents agree to ``_CF_RTOL``. It is NOT a certified bound:
  (i) the convergents alternate in pairs around the limit (below, above, above, below, below, ...) only while the
  even coefficients d_2m are positive, i.e. m < b; the tests check this with exact rational arithmetic and also
  record that for b = 1/2 (the Student t case) every convergent lies below the limit, so that agreement of
  successive convergents is a convergence criterion there, not an enclosure; (ii) the float64 rounding of the
  recurrence and of ``math.lgamma`` in the prefactor (relative error about eps * |ln prefactor|) is not bounded
  rigorously. The enclosure statement of DLMF section 8.17(v) was recalled from memory, could not be re-read in
  this round, and is not relied on.
* F, t, binomial: the same class (one ``beta_inc`` evaluation each; exact reductions).
* Noncentral F: converged with record for each term, with a CERTIFIED truncation bound of the Poisson mixture (the
  omitted weight, each omitted term being in [0, 1]); the bound is returned by ``noncentral_f_sf_bound``.
  The float64 evaluation of the weights (lgamma; the included weights sum to 1 within about 1e-13 at lambda = 200)
  is outside the certified part.
* Quantiles: bisection of a monotone function to float64 resolution; the error is that of the function inverted.
"""

from __future__ import annotations

import math
from typing import Any

from dsp_lab.reference.convergence import ReferenceNotConverged
from dsp_lab.reference.convergence import record as _convergence_record

__all__ = [
    "beta_inc", "beta_inc_record", "f_cdf", "f_sf", "f_quantile", "f_isf", "t_cdf", "t_sf", "t_quantile", "t_isf",
    "binomial_cdf", "binomial_sf", "clopper_pearson", "noncentral_f_cdf", "noncentral_f_sf",
    "noncentral_f_sf_bound", "noncentral_f_quantile",
]

_EPS = 2.220446049250313e-16
_CF_RTOL = 4.0 * _EPS          # the last four convergents must agree to this relative spread
_CF_MAX_TERMS = 200_000
_CF_ACCEPT = 1e-12             # relative spread above which a fraction that ran out of terms is refused
_POISSON_FLOOR = 1e-18         # mixture weights below this fraction of the modal weight are not summed


# ------------------------------------------------------------------------------------------- incomplete beta
def _cf_coefficient(a: Any, b: Any, x: Any, n: int) -> Any:
    """d_n of the continued fraction 1/(1 + d_1/(1 + d_2/(1 + ...))) (DLMF 8.17.23), n >= 1:
    d_{2m+1} = -(a + m)(a + b + m) x/((a + 2m)(a + 2m + 1)), d_{2m} = m (b - m) x/((a + 2m - 1)(a + 2m)).

    Units: dimensionless. Convention: works for float and Fraction arguments. Exactness: exact formula.
    """
    m = n // 2
    if n % 2:
        return -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
    return m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))


def _cf_convergents(a: Any, b: Any, x: Any, count: int) -> list[Any]:
    """The first ``count`` convergents C_1, C_2, ... of 1/(1 + d_1/(1 + d_2/(1 + ...))) by the forward recurrence
    (C_1 = 1, C_2 = 1/(1 + d_1), ...). With Fraction arguments the result is exact (used by the tests to check the
    sign pattern); no rescaling is done here, so ``count`` should stay small for floats.

    Units: dimensionless. Convention: C_n uses d_1 .. d_{n-1}. Exactness: exact recurrence.
    """
    a_prev, a_cur, b_prev, b_cur = 0 * x, 0 * x + 1, 0 * x + 1, 0 * x + 1
    out = [a_cur / b_cur]
    for n in range(1, count):
        d = _cf_coefficient(a, b, x, n)
        a_prev, a_cur = a_cur, a_cur + d * a_prev
        b_prev, b_cur = b_cur, b_cur + d * b_prev
        out.append(a_cur / b_cur)
    return out


def _cf_value(a: float, b: float, x: float, rtol: float = _CF_RTOL) -> tuple[float, float, int]:
    """Limit of the continued fraction: (value, relative spread of the last four convergents, convergents used).
    Raises ReferenceNotConverged if ``_CF_MAX_TERMS`` convergents do not agree to ``_CF_ACCEPT``.

    Units: dimensionless. Convention: called with x <= (a + 1)/(a + b + 2), where the fraction converges fast.
    Exactness: converged with record (four-convergent agreement; not an enclosure in general, module docstring).
    """
    a_prev, a_cur, b_prev, b_cur = 0.0, 1.0, 1.0, 1.0
    last = [1.0]
    spread = math.inf
    n = 0
    for n in range(1, _CF_MAX_TERMS):
        d = _cf_coefficient(a, b, x, n)
        a_prev, a_cur = a_cur, a_cur + d * a_prev
        b_prev, b_cur = b_cur, b_cur + d * b_prev
        big = abs(b_cur)
        if big > 1e200 or big < 1e-200:
            a_prev, a_cur, b_prev, b_cur = a_prev / big, a_cur / big, b_prev / big, b_cur / big
        last.append(a_cur / b_cur)
        if len(last) > 4:
            last.pop(0)
            spread = (max(last) - min(last)) / abs(last[-1])
            if spread <= rtol:
                break
    if not spread <= _CF_ACCEPT:
        raise ReferenceNotConverged(f"REFERENCE_NOT_CONVERGED: incomplete beta continued fraction, relative spread "
                                    f"{spread:.3g} after {n + 1} convergents (a={a}, b={b}, x={x})")
    return last[-1], spread, n + 1


def _log_prefactor(a: float, b: float, x: float, xc: float) -> float:
    """ln[x^a (1 - x)^b/(a B(a, b))], with xc = 1 - x supplied by the caller (so that it is exact near x = 1).

    Units: natural log. Convention: 0 < x < 1. Exactness: float64; lgamma cancellation about eps |lgamma(a + b)|.
    """
    return a * math.log(x) + b * math.log(xc) + math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) - math.log(a)


def _beta_pair(a: float, b: float, x: float, xc: float) -> tuple[float, float]:
    """(I_x(a, b), 1 - I_x(a, b)), each computed without cancellation where it is the small one: the continued
    fraction is applied to I_x(a, b) for x <= (a + 1)/(a + b + 2) and to I_{1-x}(b, a) otherwise.

    Units: probability. Convention: xc = 1 - x supplied by the caller; a, b > 0. Exactness: as ``beta_inc``.
    """
    if not (a > 0 and b > 0 and math.isfinite(a) and math.isfinite(b)):
        raise ValueError("a and b must be finite and > 0")
    if not (0.0 <= x <= 1.0 and 0.0 <= xc <= 1.0):
        raise ValueError("x and 1 - x must be in [0, 1]")
    if x <= 0.0:
        return 0.0, 1.0
    if xc <= 0.0:
        return 1.0, 0.0
    if x <= (a + 1.0) / (a + b + 2.0):
        v = math.exp(_log_prefactor(a, b, x, xc)) * _cf_value(a, b, x)[0]
        v = min(1.0, max(0.0, v))
        return v, 1.0 - v
    v = math.exp(_log_prefactor(b, a, xc, x)) * _cf_value(b, a, xc)[0]
    v = min(1.0, max(0.0, v))
    return 1.0 - v, v


def beta_inc(a: float, b: float, x: float) -> float:
    """Regularised incomplete beta function I_x(a, b) = B(x; a, b)/B(a, b), 0 <= x <= 1, a, b > 0.

    Units: probability (the CDF of a Beta(a, b) variable at x). Convention: DLMF 8.17.2. Exactness: converged with
    record (continued fraction, four-convergent agreement to 9e-16; see the module docstring for what is not
    certified). Agreement with ``scipy.special.betainc`` on the test grid is stated in the tests.
    """
    return _beta_pair(float(a), float(b), float(x), 1.0 - float(x))[0]


def beta_inc_record(a: float, b: float, x: float) -> tuple[float, Any]:
    """``beta_inc`` with its ConvergenceRecord: the value from K and from 2K convergents of the continued fraction
    (K the count at which the four-convergent test stopped), declared accuracy 1e-13 relative to 1 (absolute on the
    probability scale).

    Units: probability. Convention: as ``beta_inc``. Exactness: converged with record (analytic).
    """
    a, b, x = float(a), float(b), float(x)
    value = beta_inc(a, b, x)
    if x <= 0.0 or x >= 1.0:
        rec = _convergence_record("beta_inc", "analytic", "terms", [1, 2], [value, value], 1e-13)
        return value, rec
    direct = x <= (a + 1.0) / (a + b + 2.0)
    aa, bb, xx, xxc = (a, b, x, 1.0 - x) if direct else (b, a, 1.0 - x, x)
    k = max(4, _cf_value(aa, bb, xx)[2])
    pre = math.exp(_log_prefactor(aa, bb, xx, xxc))
    vals = []
    for count in (k, 2 * k):
        a_prev, a_cur, b_prev, b_cur = 0.0, 1.0, 1.0, 1.0
        for n in range(1, count):
            d = _cf_coefficient(aa, bb, xx, n)
            a_prev, a_cur = a_cur, a_cur + d * a_prev
            b_prev, b_cur = b_cur, b_cur + d * b_prev
            big = abs(b_cur)
            if big > 1e200 or big < 1e-200:
                a_prev, a_cur, b_prev, b_cur = a_prev / big, a_cur / big, b_prev / big, b_cur / big
        v = pre * a_cur / b_cur
        vals.append(v if direct else 1.0 - v)
    rec = _convergence_record("beta_inc", "analytic", "terms", [k, 2 * k], vals, 1e-13)
    if not rec.accepted:
        raise ReferenceNotConverged("REFERENCE_NOT_CONVERGED: " + "; ".join(rec.reasons), rec)
    return value, rec


def _beta_quantile(a: float, b: float, p: float, pc: float) -> tuple[float, float]:
    """(u, 1 - u) with I_u(a, b) = p, where pc = 1 - p is supplied by the caller. The bisection runs on u when the
    root is below 1/2 and on 1 - u (against the target pc of I_{1-u}(b, a)) otherwise, so that both members of the
    pair keep full relative precision.

    Units: dimensionless. Convention: 0 <= p <= 1. Exactness: bisection to float64 resolution of a monotone
    function evaluated by ``beta_inc``.
    """
    if not (0.0 <= p <= 1.0 and 0.0 <= pc <= 1.0):
        raise ValueError("probabilities must be in [0, 1]")
    if p <= 0.0:
        return 0.0, 1.0
    if pc <= 0.0:
        return 1.0, 0.0
    half, half_c = _beta_pair(a, b, 0.5, 0.5)
    if half >= p:
        aa, bb, target, swap = a, b, p, False
    else:
        aa, bb, target, swap = b, a, pc, True
        if half_c < pc:      # rounding at the centre: the root is 1/2 to float64
            return 0.5, 0.5
    lo, hi = 0.0, 0.5
    for _ in range(1200):
        mid = 0.5 * (lo + hi)
        if mid <= lo or mid >= hi:
            break
        if _beta_pair(aa, bb, mid, 1.0 - mid)[0] < target:
            lo = mid
        else:
            hi = mid
    u = 0.5 * (lo + hi)
    return (1.0 - u, u) if swap else (u, 1.0 - u)


# ------------------------------------------------------------------------------------------- central F
def _check_dof(*dofs: float) -> None:
    if any(not (d > 0 and math.isfinite(d)) for d in dofs):
        raise ValueError("degrees of freedom must be finite and > 0")


def _f_pair(x: float, d1: float, d2: float) -> tuple[float, float]:
    """(cdf, sf) of F(d1, d2) at x through I_u(d1/2, d2/2), u = d1 x/(d1 x + d2), 1 - u = d2/(d1 x + d2).

    Units: probability. Convention: x <= 0 gives (0, 1); x = inf gives (1, 0). Exactness: as ``beta_inc``.
    """
    _check_dof(d1, d2)
    if math.isnan(x):
        raise ValueError("x must not be NaN")
    if x <= 0.0:
        return 0.0, 1.0
    if math.isinf(x):
        return 1.0, 0.0
    den = d1 * x + d2
    return _beta_pair(0.5 * d1, 0.5 * d2, d1 * x / den, d2 / den)


def f_cdf(x: float, d1: float, d2: float) -> float:
    """P(F <= x) for the central F law with (d1, d2) degrees of freedom.

    Units: probability; x dimensionless (a ratio of mean squares). Convention: d1 numerator, d2 denominator dof.
    Exactness: converged with record (one ``beta_inc``).
    """
    return _f_pair(float(x), float(d1), float(d2))[0]


def f_sf(x: float, d1: float, d2: float) -> float:
    """P(F > x) for the central F law, computed as an incomplete beta of the complementary argument (no 1 - cdf
    cancellation in the upper tail).

    Units: probability. Convention: as ``f_cdf``. Exactness: converged with record.
    """
    return _f_pair(float(x), float(d1), float(d2))[1]


def _f_from_u(u: float, uc: float, d1: float, d2: float) -> float:
    return math.inf if uc <= 0.0 else d2 * u / (d1 * uc)


def f_quantile(p: float, d1: float, d2: float) -> float:
    """x with P(F(d1, d2) <= x) = p. For upper-tail levels use ``f_isf`` (it takes the tail probability exactly).

    Units: dimensionless. Convention: p in [0, 1]; p = 1 gives inf. Exactness: bisection of ``f_cdf``.
    """
    _check_dof(d1, d2)
    u, uc = _beta_quantile(0.5 * d1, 0.5 * d2, float(p), 1.0 - float(p))
    return _f_from_u(u, uc, d1, d2)


def f_isf(q: float, d1: float, d2: float) -> float:
    """x with P(F(d1, d2) > x) = q (the critical value at level q).

    Units: dimensionless. Convention: q in [0, 1]; q = 0 gives inf. Exactness: bisection of ``f_sf``.
    """
    _check_dof(d1, d2)
    u, uc = _beta_quantile(0.5 * d1, 0.5 * d2, 1.0 - float(q), float(q))
    return _f_from_u(u, uc, d1, d2)


# ------------------------------------------------------------------------------------------- Student t
def t_sf(t: float, nu: float) -> float:
    """P(T > t) for Student's t with nu degrees of freedom: I_{nu/(nu + t^2)}(nu/2, 1/2)/2 for t >= 0 and one minus
    that for t < 0.

    Units: probability. Convention: nu real > 0. Exactness: converged with record (one ``beta_inc``).
    """
    t, nu = float(t), float(nu)
    _check_dof(nu)
    if math.isnan(t):
        raise ValueError("t must not be NaN")
    if math.isinf(t):
        return 0.0 if t > 0 else 1.0
    den = nu + t * t
    tail = 0.5 * _beta_pair(0.5 * nu, 0.5, nu / den, t * t / den)[0]
    return tail if t >= 0 else 1.0 - tail


def t_cdf(t: float, nu: float) -> float:
    """P(T <= t) for Student's t with nu degrees of freedom (= ``t_sf(-t, nu)`` by symmetry).

    Units: probability. Convention: as ``t_sf``. Exactness: converged with record.
    """
    return t_sf(-float(t), nu)


def t_isf(q: float, nu: float) -> float:
    """t with P(T > t) = q.

    Units: dimensionless. Convention: q in [0, 1]; q = 0 gives inf, q = 1 gives -inf. Exactness: bisection of the
    incomplete beta function (``t_sf``).
    """
    q, nu = float(q), float(nu)
    _check_dof(nu)
    if not 0.0 <= q <= 1.0:
        raise ValueError("q must be in [0, 1]")
    if q > 0.5:
        return -t_isf(1.0 - q, nu)
    if q <= 0.0:
        return math.inf
    u, uc = _beta_quantile(0.5 * nu, 0.5, 2.0 * q, 1.0 - 2.0 * q)     # u = nu/(nu + t^2)
    return math.sqrt(nu * uc / u)


def t_quantile(p: float, nu: float) -> float:
    """t with P(T <= t) = p (= -``t_isf(p, nu)``). For p near 1 prefer ``t_isf(1 - p)`` with the tail given exactly.

    Units: dimensionless. Convention: p in [0, 1]. Exactness: bisection of ``t_cdf``.
    """
    return -t_isf(float(p), nu) if p != 0.5 else 0.0


# ------------------------------------------------------------------------------------------- binomial
def _check_binomial(n: int, p: float) -> tuple[int, float]:
    if int(n) != n or n < 0:
        raise ValueError("n must be a non-negative integer")
    if not 0.0 <= p <= 1.0:
        raise ValueError("p must be in [0, 1]")
    return int(n), float(p)


def _binomial_pair(k: float, n: int, p: float) -> tuple[float, float]:
    """(P(X <= k), P(X > k)) for X ~ Binomial(n, p): I_{1-p}(n - k, k + 1) and its complement.

    Units: probability. Convention: k is floored (the CDF is a step function). Exactness: as ``beta_inc``.
    """
    n, p = _check_binomial(n, p)
    if math.isnan(k):
        raise ValueError("k must not be NaN")
    if k < 0:
        return 0.0, 1.0
    if k >= n:
        return 1.0, 0.0
    kk = int(math.floor(k))
    return _beta_pair(float(n - kk), float(kk + 1), 1.0 - p, p)


def binomial_cdf(k: float, n: int, p: float) -> float:
    """P(X <= k), X ~ Binomial(n, p).

    Units: probability. Convention: k floored; k < 0 gives 0, k >= n gives 1. Exactness: converged with record
    (one ``beta_inc``; the finite sum it equals is checked in the tests with exact rationals).
    """
    return _binomial_pair(k, n, p)[0]


def binomial_sf(k: float, n: int, p: float) -> float:
    """P(X > k), X ~ Binomial(n, p), without 1 - cdf cancellation.

    Units: probability. Convention: as ``binomial_cdf``. Exactness: converged with record.
    """
    return _binomial_pair(k, n, p)[1]


def clopper_pearson(x: int, n: int, level: float = 0.95, side: str = "two-sided") -> tuple[float, float]:
    """Clopper-Pearson confidence interval (lower, upper) for a binomial proportion from x successes in n trials.

    ``level`` is the CONFIDENCE LEVEL (0.95), never alpha. ``side``:
      "two-sided"  alpha/2 in each tail: lower = Beta^-1(alpha/2; x, n - x + 1), upper = Beta^-1(1 - alpha/2;
                   x + 1, n - x);
      "upper"      one-sided upper bound at ``level``: (0, Beta^-1(level; x + 1, n - x));
      "lower"      one-sided lower bound at ``level``: (Beta^-1(1 - level; x, n - x + 1), 1).
    x = 0 gives lower = 0 and x = n gives upper = 1. This is the single convention recommended by the catalogue
    (R-1): signature (x, n, level, side). The research-script copies use (x, n, conf), (k, n, alpha) and a
    hard-coded 95 %; the tests prove agreement with each.

    Units: probability. Convention: defining equations P(X >= x | lower) = alpha', P(X <= x | upper) = alpha'.
    Exactness: exact definition; quantile by bisection of ``beta_inc`` (converged with record).
    """
    if int(x) != x or int(n) != n or n < 1 or not 0 <= x <= n:
        raise ValueError("x and n must be integers with 0 <= x <= n and n >= 1")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    if side not in ("two-sided", "upper", "lower"):
        raise ValueError("side must be 'two-sided', 'upper' or 'lower'")
    x, n = int(x), int(n)
    tail = (1.0 - level) / 2.0 if side == "two-sided" else 1.0 - level
    lower, upper = 0.0, 1.0
    if side != "upper" and x > 0:
        lower = _beta_quantile(float(x), float(n - x + 1), tail, 1.0 - tail)[0]
    if side != "lower" and x < n:
        upper = _beta_quantile(float(x + 1), float(n - x), 1.0 - tail, tail)[0]
    return lower, upper


# ------------------------------------------------------------------------------------------- noncentral F
def _poisson_window(mu: float) -> tuple[list[int], list[float]]:
    """Indices j and Poisson(mu) weights around the mode, down to ``_POISSON_FLOOR`` times the modal weight.

    Units: probability weights. Convention: mu >= 0. Exactness: float64 (lgamma); the omitted mass is accounted for
    by the caller as 1 - sum(weights).
    """
    if mu <= 0.0:
        return [0], [1.0]
    mode = int(math.floor(mu))

    def w(j: int) -> float:
        return math.exp(j * math.log(mu) - mu - math.lgamma(j + 1.0))

    top = w(mode)
    js, ws = [mode], [top]
    j = mode - 1
    while j >= 0:
        v = w(j)
        if v < _POISSON_FLOOR * top:
            break
        js.append(j)
        ws.append(v)
        j -= 1
    j = mode + 1
    while True:
        v = w(j)
        if v < _POISSON_FLOOR * top:
            break
        js.append(j)
        ws.append(v)
        j += 1
    return js, ws


def _noncentral_f_pair(x: float, d1: float, d2: float, lam: float) -> tuple[float, float, float]:
    """(cdf part, sf part, omitted Poisson weight) of F'(d1, d2; lam) at x:
    cdf = sum_j w_j I_u(d1/2 + j, d2/2), sf = sum_j w_j (1 - I_u(d1/2 + j, d2/2)), w_j = Poisson(lam/2) weights,
    u = d1 x/(d1 x + d2). Both sums run over the same window; cdf part + sf part + omitted weight = 1.

    Units: probability. Convention: lam >= 0 is the numerator noncentrality. Exactness: each term as ``beta_inc``;
    truncation certified: the true cdf lies in [cdf part, cdf part + omitted], the true sf likewise.
    """
    _check_dof(d1, d2)
    if not (lam >= 0 and math.isfinite(lam)):
        raise ValueError("the noncentrality must be finite and >= 0")
    if math.isnan(x):
        raise ValueError("x must not be NaN")
    if x <= 0.0:
        return 0.0, 1.0, 0.0
    if math.isinf(x):
        return 1.0, 0.0, 0.0
    den = d1 * x + d2
    u, uc = d1 * x / den, d2 / den
    js, ws = _poisson_window(0.5 * lam)
    lows, highs = [], []
    for j, wj in zip(js, ws):
        lo, hi = _beta_pair(0.5 * d1 + j, 0.5 * d2, u, uc)
        lows.append(wj * lo)
        highs.append(wj * hi)
    omitted = max(0.0, 1.0 - math.fsum(ws))
    return math.fsum(lows), math.fsum(highs), omitted


def noncentral_f_cdf(x: float, d1: float, d2: float, lam: float) -> float:
    """P(F' <= x) for the noncentral F law F'(d1, d2; lam) (numerator chi-square noncentral with parameter lam).

    Units: probability. Convention: as SciPy's ``ncf(dfn, dfd, nc)``. Exactness: converged terms with a certified
    truncation bound (``noncentral_f_sf_bound``); the value returned is the lower end of the enclosure.
    """
    return _noncentral_f_pair(float(x), float(d1), float(d2), float(lam))[0]


def noncentral_f_sf(x: float, d1: float, d2: float, lam: float) -> float:
    """P(F' > x) for F'(d1, d2; lam): the detection probability of an F test with threshold x when the line's
    noncentrality is lam. Summed directly (no 1 - cdf cancellation).

    Units: probability. Convention: as ``noncentral_f_cdf``. Exactness: as ``noncentral_f_cdf``; lower end of the
    enclosure.
    """
    return _noncentral_f_pair(float(x), float(d1), float(d2), float(lam))[1]


def noncentral_f_sf_bound(x: float, d1: float, d2: float, lam: float) -> tuple[float, float]:
    """(sf, bound): ``noncentral_f_sf`` and the certified truncation bound of its Poisson mixture: the true value
    lies in [sf, sf + bound] apart from the float64 evaluation of the terms (each as ``beta_inc``). The same bound
    applies to the cdf.

    Units: probability. Convention: as ``noncentral_f_cdf``. Exactness: certified truncation; terms converged.
    """
    _, sf, omitted = _noncentral_f_pair(float(x), float(d1), float(d2), float(lam))
    return sf, omitted


def noncentral_f_quantile(p: float, d1: float, d2: float, lam: float) -> float:
    """x with P(F'(d1, d2; lam) <= x) = p, by bisection on u = d1 x/(d1 x + d2) in [0, 1].

    Units: dimensionless. Convention: p in [0, 1); p = 1 gives inf. Exactness: bisection (float64 resolution in u)
    of ``noncentral_f_cdf``.
    """
    d1, d2, lam, p = float(d1), float(d2), float(lam), float(p)
    _check_dof(d1, d2)
    if not 0.0 <= p <= 1.0:
        raise ValueError("p must be in [0, 1]")
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return math.inf
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid <= lo or mid >= hi:
            break
        if noncentral_f_cdf(d2 * mid / (d1 * (1.0 - mid)), d1, d2, lam) < p:
            lo = mid
        else:
            hi = mid
    u = 0.5 * (lo + hi)
    return d2 * u / (d1 * (1.0 - u))
