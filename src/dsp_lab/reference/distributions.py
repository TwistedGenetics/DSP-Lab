"""SciPy-free reference distribution functions (M2.6 round 6; gap G1 of docs/M2_6_SHARED_STATISTICS_CATALOGUE.md).

Regularised incomplete beta function I_x(a, b) and, built on it, the central F, Student t and binomial laws (CDF,
survival function, quantile by bracketed bisection), the Clopper-Pearson interval, and the noncentral F law (Poisson
mixture of central beta terms). No SciPy anywhere in the reference layer (C13). Production code takes these laws
from SciPy; this module is the independent reference route, and the tests compare the two on a stated grid.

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

Implementation note: the code is in ``dsp_lab.reference.estimators`` (round-6 block) and re-exported here. An existing
guard test restricts the imports of ``estimators.py`` to NumPy, the standard library and ``reference.convergence``,
and procedure LP in that module needs these quantiles; this module is the stable public name for other users.
Mutation tests patch the helpers in ``estimators``.
"""

from __future__ import annotations

from dsp_lab.reference.estimators import (  # noqa: F401
    beta_inc,
    beta_inc_record,
    f_cdf,
    f_sf,
    f_quantile,
    f_isf,
    t_cdf,
    t_sf,
    t_quantile,
    t_isf,
    binomial_cdf,
    binomial_sf,
    clopper_pearson,
    noncentral_f_cdf,
    noncentral_f_sf,
    noncentral_f_sf_bound,
    noncentral_f_quantile,
)

__all__ = [
    "beta_inc",
    "beta_inc_record",
    "f_cdf",
    "f_sf",
    "f_quantile",
    "f_isf",
    "t_cdf",
    "t_sf",
    "t_quantile",
    "t_isf",
    "binomial_cdf",
    "binomial_sf",
    "clopper_pearson",
    "noncentral_f_cdf",
    "noncentral_f_sf",
    "noncentral_f_sf_bound",
    "noncentral_f_quantile",
]
