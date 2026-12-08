"""Independent reference: the known-frequency weighted least-squares line estimator and its uncertainty.

Contents: the exact design matrix of a set of lines, the weightings, the exact covariance of the weighted
least-squares (WLS) coefficients in white noise (sandwich), the exact residual-variance denominator and the
Satterthwaite effective degrees of freedom, the line-to-line correlation, the bias map of unmodelled lines, amplitude
confidence intervals (delta method and exact Rice inversion), and Cramer-Rao bounds with efficiency ratios.

Ownership: M2.6 workstream (decision CQ-2 of the integration authority, checkpoint 17). Purpose: independent
verification of the production line estimator ``dsp_lab/analysis/lines.py`` (M2.3 Stage B). The two modules never
import each other, and this module was written without reading Stage B code (C13).

Independence (C10, C13): imports only NumPy and the standard library, plus ``reference.convergence`` (shared
infrastructure). It never imports ``dsp_lab.analysis``, ``dsp_lab.runner``, ``dsp_lab.signals`` or SciPy. Deterministic:
no random numbers and no state.

Conventions used by every function
----------------------------------
* **Signal model (C3, C17).** x[n] = sum_k Re{c_k e^{j 2 pi f_k n / fs}} + e[n], n = 0 .. N-1. Time zero is the
  first analysed sample. Cosine phase; |c| is the peak amplitude.
* **Frequencies** are exact ``fractions.Fraction`` values (C2) in Hz, in [0, fs/2]; ints, Fractions, Decimals and
  floats (their exact binary64 value) are accepted and converted exactly. The normalised frequency is nu = f/fs.
* **Coefficients and column order.** Lines keep the caller's order. An interior line (0 < f < fs/2) has the pair
  (a, b) with c = a + jb and Re{c e^{j theta}} = a cos(theta) - b sin(theta); its columns are cos(theta) then
  -sin(theta) = cos(theta + pi/2). DC has one real coefficient a with regressor 1; Nyquist (f = fs/2) one real
  coefficient a with regressor (-1)^n.
* **Phase reduction (P12).** theta_n = 2 pi f n / fs is reduced exactly: for f/fs = p/q, theta_n = 2 pi ((p n) mod q)/q,
  in integer arithmetic, before any conversion to float.
* **Estimator.** theta_hat = argmin sum_n w_n (x_n - (X theta)_n)^2 = (X'WX)^-1 X'W x with weights w_n >= 0.
* **Weights (midpoint convention).** A named weighting is a function w(t) on [0, 1] sampled at t_n = (n + 1/2)/N:
  rectangular w = 1; hann w = sin^2(pi t); blackman_harris4 w = sum_j (-1)^j a_j cos(2 pi j t) with Harris (1978)
  a = (0.35875, 0.48829, 0.14128, 0.01168); tukey(alpha) and kaiser(beta) as defined in ``weights``. This midpoint
  convention is fixed by checkpoint 17 for this module; it is NOT the periodic (n/N) convention of
  ``analysis/spectrum.py``.
* **Noise.** White Gaussian, variance sigma^2 per sample, unless a function says otherwise.
* **Gram matrices.** G_a = X' diag(a) X. M = G_w (weighted normal matrix), S = G_{w^2} ("meat"), G = G_1.
* **Exactness classes (C10).** ``exact``: closed form or exact rational arithmetic, float64 only at the final
  evaluation, with its error stated; ``certified_bound``: a rigorous bound on an omitted part; ``converged_with_record``.
  Results that pass through a p x p float64 inverse carry a relative error of order kappa(M) * eps, stated and checked
  (``ReferenceNotConverged`` above the declared tolerance).

Derivations (verified in tests/analytic/test_reference_estimators.py by brute-force N x N computation and Monte Carlo):
* Cov(theta_hat) = sigma^2 M^-1 S M^-1 (sandwich). It equals sigma^2 M^-1 only if W^2 = W (0/1 weights).
* With H = X M^-1 X'W (an oblique projector, H^2 = H, tr H = p) and r = (I - H) x = (I - H) e for a complete model:
  - unweighted residual: E[r'r] = sigma^2 d, d = N - 2p + tr(V G), V = M^-1 S M^-1;
    r'r / sigma^2 has exactly the law chi^2_{N-2p} + sum_{i=1..p} lambda_i chi^2_1 (independent terms), where the
    lambda_i >= 1 are the eigenvalues of V G (requires 2p <= N); Var[r'r] = 2 sigma^4 (N - 2p + tr((V G)^2));
  - weighted residual r'Wr: E = sigma^2 (sum w - tr(M^-1 S)); Var = 2 sigma^4 (sum w^2 - 2 tr(M^-1 G_{w^3})
    + tr((M^-1 S)^2));
  - Satterthwaite: nu = 2 E^2 / Var = (tr B)^2 / tr(B^2) for the quadratic form r'Qr = e'Be.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from statistics import NormalDist
from typing import Any, Iterable, Sequence

import numpy as np

from dsp_lab.reference.convergence import ReferenceNotConverged
from dsp_lab.reference.convergence import record as _convergence_record

__all__ = [
    "EXACT", "CERTIFIED_BOUND", "CONVERGED_WITH_RECORD", "WEIGHT_NAMES", "BH4_COEFFICIENTS",
    "DELTA_METHOD_MIN_SNR",
    "coefficient_layout", "design_matrix", "weights", "wls_gram", "wls_covariance", "wls_condition_number",
    "wls_bias_matrix", "ResidualLaw", "residual_distribution", "residual_variance_denominator", "effective_dof",
    "line_correlation", "rice_cdf", "delta_method_coverage", "AmplitudeInterval", "amplitude_ci",
    "crb", "frequency_fit_covariance", "efficiency_ratio",
]

EXACT = "exact"
CERTIFIED_BOUND = "certified_bound"
CONVERGED_WITH_RECORD = "converged_with_record"

WEIGHT_NAMES = ("rectangular", "hann", "blackman_harris4", "tukey", "kaiser")

# Harris (1978), 4-term Blackman-Harris, as exact decimal values.
BH4_COEFFICIENTS = (Fraction("0.35875"), Fraction("0.48829"), Fraction("0.14128"), Fraction("0.01168"))

# Smallest observed SNR rho_hat = |c_hat| / s at which the nominal 95 % delta-method interval for |c| is declared
# valid. Derived from the exact coverage of the delta interval under the isotropic Rice law
# (``delta_method_coverage``, grid step 0.01 in rho):
# - anti-conservative (coverage < 0.945) for true rho < 0.74, down to 0.8535 at rho = 0;
# - conservative between about 0.9 and 5.5, with a maximum of 0.9625 at rho = 2.0;
# - within 0.95 +- 0.005 for every true rho >= 2.83 (+- 0.0025 from 3.67; +- 0.001 from 5.53).
# 3.0 is 2.83 rounded up. Re-derived in the tests and in scripts/research/m2_6/round3_dof.py.
DELTA_METHOD_MIN_SNR = 3.0

_EPS = float(np.finfo(np.float64).eps)


# ----------------------------------------------------------------------------------------------- exact helpers
def _as_fraction(x: Any, name: str) -> Fraction:
    """Convert int, Fraction, Decimal or float (its exact binary64 value) to a Fraction.

    Units: those of the caller. Convention: none. Exactness: exact.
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


def _cos_sin_turns(q: Fraction) -> tuple[float, float]:
    """(cos 2 pi q, sin 2 pi q) for q in turns, reduced exactly to an angle in [0, pi/4] by the symmetries of the circle.

    Units: turns. Convention: e^{j 2 pi q} = cos + j sin. Exactness: exact reduction; float64 evaluation error about
    2 ulp, relative near the zeros of cos and sin (P12).
    """
    num, den = q.numerator, q.denominator
    m = num % den
    quad, rem = divmod(4 * m, den)
    if 2 * rem > den:
        a = (math.pi / 2.0) * ((den - rem) / den)
        c, s = math.sin(a), math.cos(a)
    else:
        a = (math.pi / 2.0) * (rem / den)
        c, s = math.cos(a), math.sin(a)
    for _ in range(quad):
        c, s = -s, c
    return c, s


def _cis(q: Fraction) -> complex:
    """e^{j 2 pi q} with exact reduction (see ``_cos_sin_turns``).

    Units: turns. Convention: as above. Exactness: exact reduction, float64 evaluation.
    """
    c, s = _cos_sin_turns(q)
    return complex(c, s)


# ----------------------------------------------------------------------------------------------- layout
def _is_real_line(nu: Fraction) -> bool:
    """A line at DC (nu = 0) or Nyquist (nu = 1/2) has one real coefficient (C3, C16).

    Units: cycles per sample. Convention: C3. Exactness: exact (rational comparison).
    """
    return nu == 0 or nu == Fraction(1, 2)


def _b_column_phase() -> Fraction:
    """Phase offset of the b column in turns: cos(theta + pi/2) = -sin(theta), from Re{(a + jb) e^{j theta}}.

    Units: turns. Convention: C3 (cosine phase). Exactness: exact.
    """
    return Fraction(1, 4)


@dataclass(frozen=True)
class _Column:
    line: int
    name: str          # "a" or "b"
    nu: Fraction       # f / fs, exact
    phase: Fraction    # column = cos(2 pi nu n + 2 pi phase)


def _normalised(fs: Any, freqs: Iterable[Any]) -> list[Fraction]:
    """nu_k = f_k / fs as exact Fractions, validated: 0 <= f_k <= fs/2, no duplicates.

    Units: Hz in, cycles per sample out. Convention: C2. Exactness: exact.
    """
    fsq = _as_fraction(fs, "fs")
    if fsq <= 0:
        raise ValueError("fs must be > 0")
    nus = []
    for i, f in enumerate(freqs):
        fq = _as_fraction(f, f"freqs[{i}]")
        nu = fq / fsq
        if nu < 0 or nu > Fraction(1, 2):
            raise ValueError(f"freqs[{i}] = {fq} Hz is outside [0, fs/2]; fold it first (C2, reference/folding.py)")
        nus.append(nu)
    if not nus:
        raise ValueError("at least one frequency is required")
    if len(set(nus)) != len(nus):
        raise ValueError("duplicate frequencies: the lines are not separately identifiable")
    return nus


def _columns(fs: Any, freqs: Iterable[Any], origin: int = 0) -> list[_Column]:
    """Columns cos(2 pi nu (n + origin) + 2 pi phase): the a column (phase 0), then for interior lines the b column
    (phase 1/4). ``origin`` = 0 is the C3 convention (time zero at the first analysed sample).

    Units: origin in samples. Convention: C3. Exactness: exact (rational phases).
    """
    if isinstance(origin, bool) or not isinstance(origin, (int, np.integer)):
        raise TypeError("origin must be an integer number of samples")
    origin = int(origin)
    cols: list[_Column] = []
    for i, nu in enumerate(_normalised(fs, freqs)):
        shift = (nu * origin) % 1
        cols.append(_Column(i, "a", nu, shift))
        if not _is_real_line(nu):
            cols.append(_Column(i, "b", nu, (shift + _b_column_phase()) % 1))
    return cols


def coefficient_layout(fs: Any, freqs: Sequence[Any]) -> tuple[tuple[int, str], ...]:
    """Column order of the design matrix: (line index, "a" or "b") per column.

    Interior lines contribute ("a", "b") in that order; DC and Nyquist contribute ("a",) only.

    Units: fs and freqs in Hz (exact). Convention: C3 cosine phase, c = a + jb, lines in the caller's order.
    Exactness: exact.
    """
    return tuple((c.line, c.name) for c in _columns(fs, freqs))


# ----------------------------------------------------------------------------------------------- design matrix
def _reduced_angles(nu: Fraction, phase: Fraction, n: int) -> np.ndarray:
    """2 pi t_n with t_n = (nu n + phase) mod 1, reduced exactly in integer arithmetic, for n = 0 .. N-1.

    Units: radians. Convention: phase in turns. Exactness: exact reduction; the reduced fraction is correctly
    rounded to float64 (q < 2^53) before the multiplication by 2 pi.
    """
    # common denominator: t_n = (P n + U) / Q
    Q = math.lcm(nu.denominator, phase.denominator)
    P = nu.numerator * (Q // nu.denominator)
    U = phase.numerator * (Q // phase.denominator)
    if Q < (1 << 31) and n < (1 << 31):
        idx = np.arange(n, dtype=np.int64)
        res = (np.mod(P % Q * idx, Q) + U % Q) % Q   # P%Q < 2^31, idx < 2^31: no int64 overflow
        return (2.0 * math.pi) * (res.astype(np.float64) / float(Q))
    out = np.empty(n, dtype=np.float64)
    Pm, Um = P % Q, U % Q
    for i in range(n):
        out[i] = ((Pm * i + Um) % Q) / Q   # Python ints: exact residue, correctly rounded division
    return (2.0 * math.pi) * out


def design_matrix(n: int, fs: Any, freqs: Sequence[Any], *, origin: int = 0) -> np.ndarray:
    """The N x p design matrix X of the line model, columns in ``coefficient_layout`` order.

    Column of coefficient a of line k: cos(theta_n); column of b: cos(theta_n + pi/2) = -sin(theta_n); DC: 1;
    Nyquist: (-1)^n; theta_n = 2 pi ((p (n + origin)) mod q)/q for f_k/fs = p/q (exact reduction, P12).

    Units: n and origin in samples; fs and freqs in Hz (exact); entries dimensionless. Convention: C3 cosine phase,
    time zero at n = 0 (``origin`` = 0, the default; another origin rotates each line's (a, b) by 2 pi f origin/fs
    and is provided for convention tests). Exactness: exact phase reduction; each entry is cos of a correctly rounded
    reduced angle (error <= about 2e-16 absolute).
    """
    n = _check_n(n)
    cols = _columns(fs, freqs, origin)
    X = np.empty((n, len(cols)), dtype=np.float64)
    for j, c in enumerate(cols):
        X[:, j] = np.cos(_reduced_angles(c.nu, c.phase, n))
    return X


def _check_n(n: Any) -> int:
    if isinstance(n, bool) or not isinstance(n, (int, np.integer)):
        raise TypeError("n must be an integer number of samples")
    n = int(n)
    if n < 1:
        raise ValueError("n must be >= 1")
    return n


# ----------------------------------------------------------------------------------------------- weights
@dataclass(frozen=True)
class _WeightSpec:
    label: str
    values: np.ndarray                         # w_n, float64, length N
    cosine: dict[int, Fraction] | None         # w_n = sum_m alpha_m e^{j 2 pi m (n + 1/2)/N}, if a cosine sum


def _cosine_coefficients(name: str) -> dict[int, Fraction] | None:
    if name == "rectangular":
        return {0: Fraction(1)}
    if name == "hann":
        return {0: Fraction(1, 2), 1: Fraction(-1, 4), -1: Fraction(-1, 4)}
    if name == "blackman_harris4":
        out = {0: BH4_COEFFICIENTS[0]}
        for j in (1, 2, 3):
            v = (-1) ** j * BH4_COEFFICIENTS[j] / 2
            out[j] = v
            out[-j] = v
        return out
    return None


def _convolve(a: dict[int, Fraction], b: dict[int, Fraction]) -> dict[int, Fraction]:
    out: dict[int, Fraction] = {}
    for i, x in a.items():
        for j, y in b.items():
            out[i + j] = out.get(i + j, Fraction(0)) + x * y
    return {k: v for k, v in out.items() if v != 0}


def weights(name: str, n: int, **params: Any) -> np.ndarray:
    """Weighting sequence w_n = w(t_n), t_n = (n + 1/2)/N (midpoint convention), n = 0 .. N-1.

    Definitions (exact):
    - ``rectangular``: w = 1.
    - ``hann``: w = sin^2(pi t).
    - ``blackman_harris4``: w = a0 - a1 cos(2 pi t) + a2 cos(4 pi t) - a3 cos(6 pi t), a = ``BH4_COEFFICIENTS``.
    - ``tukey`` (``alpha`` in [0, 1], exact rational): w = sin^2(pi t / alpha) for t < alpha/2, 1 for
      alpha/2 <= t <= 1 - alpha/2, symmetric (w(t) = w(1 - t)); alpha = 0 is rectangular, alpha = 1 is hann.
    - ``kaiser`` (``beta`` in [0, 100]): w = I0(beta sqrt(1 - (2t - 1)^2)) / I0(beta); beta = 0 is rectangular.

    Units: dimensionless; n in samples. Convention: midpoint sampling, symmetric (w_n = w_{N-1-n}), peak <= 1.
    Exactness: exact definitions. Evaluation: rectangular exact; hann, blackman_harris4, tukey with exactly reduced
    arguments (error a few ulp absolute); kaiser with ``numpy.i0`` (Cephes Chebyshev expansions, relative error of
    order 1e-16, not certified).
    """
    return _weight_spec(name, n, params).values.copy()


def _weight_spec(name: str, n: int, params: dict[str, Any]) -> _WeightSpec:
    n = _check_n(n)
    idx = np.arange(n, dtype=np.int64)
    if name in ("rectangular", "hann", "blackman_harris4"):
        if params:
            raise ValueError(f"{name} takes no parameters")
        coef = _cosine_coefficients(name)
        assert coef is not None
        if name == "rectangular":
            vals = np.ones(n)
        elif name == "hann":
            t = (2 * idx + 1).astype(np.float64) / float(2 * n)
            vals = np.sin(math.pi * t) ** 2
        else:
            vals = np.full(n, float(BH4_COEFFICIENTS[0]))
            for j in (1, 2, 3):
                res = np.mod(j * (2 * idx + 1), 2 * n).astype(np.float64) / float(2 * n)
                vals = vals + ((-1) ** j) * float(BH4_COEFFICIENTS[j]) * np.cos(2.0 * math.pi * res)
        return _WeightSpec(name, vals, coef)
    if name == "tukey":
        if set(params) != {"alpha"}:
            raise ValueError("tukey needs exactly the parameter alpha")
        alpha = _as_fraction(params["alpha"], "alpha")
        if not 0 <= alpha <= 1:
            raise ValueError("tukey alpha must be in [0, 1]")
        mirror = np.minimum(idx, n - 1 - idx)          # t' = (2m + 1)/(2N) <= 1/2
        vals = np.ones(n)
        if alpha > 0:
            u, v = alpha.numerator, alpha.denominator
            taper = (2 * mirror + 1) * v < u * n          # t' < alpha / 2, exact
            # sin^2(pi t'/alpha) = sin^2(pi (2m+1) v / (2 N u))
            arg = ((2 * mirror[taper] + 1) * v).astype(np.float64) / float(2 * n * u)
            vals[taper] = np.sin(math.pi * arg) ** 2
        return _WeightSpec(f"tukey(alpha={alpha})", vals, None)
    if name == "kaiser":
        if set(params) != {"beta"}:
            raise ValueError("kaiser needs exactly the parameter beta")
        beta = float(params["beta"])
        if not 0.0 <= beta <= 100.0:
            raise ValueError("kaiser beta must be in [0, 100]")
        k = ((2 * idx + 1) * (2 * n - 2 * idx - 1)).astype(np.float64)   # N^2 (1 - (2t - 1)^2), exact integer
        vals = np.i0(beta * np.sqrt(k) / n) / np.i0(beta)
        return _WeightSpec(f"kaiser(beta={beta!r})", vals, None)
    raise ValueError(f"unknown weighting {name!r}; choose from {WEIGHT_NAMES}")


def _resolve_weights(spec: Any, n: int) -> _WeightSpec:
    """Accept a name, a (name, params) pair, or an explicit array of N non-negative weights.

    Units: dimensionless. Convention: as ``weights``. Exactness: exact definitions.
    """
    if isinstance(spec, str):
        return _weight_spec(spec, n, {})
    if isinstance(spec, tuple) and len(spec) == 2 and isinstance(spec[0], str) and isinstance(spec[1], dict):
        return _weight_spec(spec[0], n, dict(spec[1]))
    arr = np.asarray(spec, dtype=np.float64)
    if arr.shape != (n,):
        raise ValueError(f"explicit weights must have shape ({n},), got {arr.shape}")
    if not np.all(np.isfinite(arr)) or np.any(arr < 0):
        raise ValueError("explicit weights must be finite and >= 0")
    return _WeightSpec("explicit", arr.copy(), None)


# ----------------------------------------------------------------------------------------------- Fourier sums
def _dirichlet(phi: Fraction, n: int) -> complex:
    """D_N(phi) = sum_{n=0}^{N-1} e^{j 2 pi phi n} = e^{j pi r (N-1)} sin(pi r N)/sin(pi r), r = phi reduced to [-1/2, 1/2].

    Units: phi in cycles per sample. Convention: as written. Exactness: closed form with exact reduction of every
    angle; the ratio keeps its relative accuracy (a few ulp) as r -> 0 (P12).
    """
    r = phi - round(phi)
    if r == 0:
        return complex(n, 0.0)
    _, num = _cos_sin_turns(r * n / 2)
    _, den = _cos_sin_turns(r / 2)
    return _cis(r * (n - 1) / 2) * (num / den)


def _fourier_closed(coef: dict[int, Fraction], mu: Fraction, n: int) -> complex:
    """F_a(mu) = sum_n a_n e^{j 2 pi mu n} for a_n = sum_m beta_m e^{j 2 pi m (n + 1/2)/N}: sum_m beta_m e^{j pi m/N} D_N(mu + m/N).

    Units: mu in cycles per sample. Convention: midpoint cosine sum. Exactness: closed form (Dirichlet kernels) with
    exact angle reduction; float64 error <= about 4 eps N sum|beta_m| absolute.
    """
    acc = 0j
    for m, b in coef.items():
        acc += float(b) * _cis(Fraction(m, 2 * n)) * _dirichlet(mu + Fraction(m, n), n)
    return acc


def _fourier_direct(values: np.ndarray, mu: Fraction) -> complex:
    """F_a(mu) = sum_n a_n e^{j 2 pi mu n} by summation with exactly reduced phases and correctly rounded (fsum)
    accumulation of the float64 products.

    Units: mu in cycles per sample. Convention: as written. Exactness: exact phases; error <= about 2 eps sum|a_n|.
    """
    ang = _reduced_angles(mu - math.floor(mu), Fraction(0), values.size)
    re = math.fsum((values * np.cos(ang)).tolist())
    im = math.fsum((values * np.sin(ang)).tolist())
    return complex(re, im)


def _gram_from_fourier(cols: Sequence[_Column], F) -> np.ndarray:
    """Gram matrix sum_n a_n x_i[n] x_j[n] for columns x = cos(2 pi nu n + 2 pi phase), from Fourier sums F of a:
    cos(A)cos(B) = (cos(A - B) + cos(A + B))/2, so G_ij = Re{e^{j2pi(phi_i - phi_j)} F(nu_i - nu_j)
    + e^{j2pi(phi_i + phi_j)} F(nu_i + nu_j)}/2.

    Units: those of a. Convention: as written. Exactness: exact phase factors; error that of F.
    """
    p = len(cols)
    G = np.empty((p, p), dtype=np.float64)
    cache: dict[Fraction, complex] = {}

    def f(mu: Fraction) -> complex:
        key = mu - math.floor(mu)
        if key not in cache:
            cache[key] = F(key)
        return cache[key]

    for i in range(p):
        for j in range(i, p):
            ci, cj = cols[i], cols[j]
            v = 0.5 * (_cis(ci.phase - cj.phase) * f(ci.nu - cj.nu) + _cis(ci.phase + cj.phase) * f(ci.nu + cj.nu)).real
            G[i, j] = G[j, i] = v
    return G


def _gram(n: int, cols: Sequence[_Column], spec: _WeightSpec, power: int, method: str) -> np.ndarray:
    """G_{w^power} = X' diag(w^power) X by the requested method (``closed_form`` or ``fourier_sum``).

    Units: dimensionless. Convention: as the module. Exactness: see ``wls_gram``.
    """
    if method == "closed_form" and spec.cosine is not None:
        coef = {0: Fraction(1)}
        for _ in range(power):
            coef = _convolve(coef, spec.cosine)
        return _gram_from_fourier(cols, lambda mu: _fourier_closed(coef, mu, n))
    if method in ("closed_form", "fourier_sum"):
        vals = spec.values ** power if power else np.ones(n)
        return _gram_from_fourier(cols, lambda mu: _fourier_direct(vals, mu))
    raise ValueError(f"unknown method {method!r}")


def wls_gram(n: int, fs: Any, freqs: Sequence[Any], weights: Any, power: int = 1, *,
             method: str = "closed_form", origin: int = 0) -> np.ndarray:
    """Gram matrix G_{w^k} = X' diag(w^k) X (k = ``power``): k = 0 gives X'X, 1 the normal matrix M, 2 the meat S.

    Methods (neither forms X):
    - ``closed_form``: for cosine-sum weightings (rectangular, hann, blackman_harris4), every entry is a sum of
      Dirichlet kernels D_N(mu + m/N) at mu = nu_i +- nu_j with exact rational angle reduction (product-to-sum
      identities; the coefficients of w^k are exact rational convolutions). Other weightings fall back to
      ``fourier_sum``.
    - ``fourier_sum``: the same identities with F_a(mu) = sum_n a_n e^{j 2 pi mu n} summed with exactly reduced
      phases and fsum accumulation.

    Units: dimensionless (weights^k); origin in samples (as ``design_matrix``). Convention: module conventions,
    columns in ``coefficient_layout`` order. Exactness: exact (closed form): entry error <= about 8 eps N max|w|^k;
    fourier_sum: exact phases, error <= about 4 eps sum|w|^k.
    """
    n = _check_n(n)
    if power < 0:
        raise ValueError("power must be >= 0")
    return _gram(n, _columns(fs, freqs, origin), _resolve_weights(weights, n), int(power), method)


# ----------------------------------------------------------------------------------------------- covariance
def _sandwich(M: np.ndarray, S: np.ndarray) -> np.ndarray:
    """V = M^-1 S M^-1 (M, S symmetric), symmetrised.

    Units: those of S/M^2. Convention: WLS sandwich. Exactness: float64 solve, relative error <= about
    p kappa(M) eps.
    """
    A = np.linalg.solve(M, S)
    V = np.linalg.solve(M, A.T)
    return 0.5 * (V + V.T)


def _check_identifiable(M: np.ndarray, n_positive: int, max_relative_error: float) -> float:
    """kappa_2(M) of the weighted normal matrix, after the identifiability checks.

    Exact singularity: distinct frequencies in [0, fs/2] give linearly independent columns e^{+-j 2 pi nu n} over any
    p <= N samples (Vandermonde), so M is singular exactly when p exceeds the number of positive weights or a column
    is identically zero (ValueError). Otherwise a non-positive computed eigenvalue, or an estimated relative error
    8 p kappa eps above the tolerance, means that float64 cannot resolve the lines: ``ReferenceNotConverged``.

    Units: dimensionless. Convention: 2-norm condition number of the symmetric matrix M. Exactness: eigenvalues by
    LAPACK (float64).
    """
    p = M.shape[0]
    if p > n_positive:
        raise ValueError(f"{p} coefficients from {n_positive} positively weighted samples: not identifiable")
    d = np.diag(M)
    if np.any(d <= 1e-12 * max(float(np.max(np.abs(d))), 1e-300)):
        raise ValueError("a design column is identically zero under the weights: not identifiable")
    ev = np.linalg.eigvalsh(M / np.sqrt(np.outer(d, d)))
    if ev[0] <= 0:
        raise ReferenceNotConverged("REFERENCE_NOT_CONVERGED: the weighted normal matrix is numerically singular in "
                                    "float64 (lines too close); the design itself is identifiable")
    D = np.sqrt(d)
    kappa = float(np.linalg.cond(M))
    kappa_scaled = float(ev[-1] / ev[0])
    est = 8.0 * p * min(kappa, kappa_scaled * float(np.max(D) / np.min(D)) ** 2) * _EPS
    if est > max_relative_error:
        raise ReferenceNotConverged(
            f"REFERENCE_NOT_CONVERGED: estimated relative error {est:.3g} of the covariance (kappa(M) = {kappa:.3g}) "
            f"exceeds the declared {max_relative_error:.3g}; the lines are too close for a float64 reference")
    return kappa


def _exact_rect_coherent_covariance(n: int, cols: Sequence[_Column], sigma2: Fraction) -> np.ndarray:
    """sigma^2 (X'X)^-1 in exact rational arithmetic for rectangular weights and coherent lines (nu N integer).

    For coherent lines every sum of e^{j 2 pi mu n} is N (mu integer) or 0, and the phase factors are quarter turns,
    so X'X is rational; it is inverted by Gauss-Jordan elimination over the rationals.

    Units: sigma2 units. Convention: as the module. Exactness: exact (Fractions).
    """
    for c in cols:
        if (c.nu * n).denominator != 1:
            raise ValueError("exact_rational needs every line on a DFT bin (f N / fs integer)")
        if (4 * c.phase).denominator != 1:
            raise ValueError("exact_rational needs quarter-turn column phases")

    def F(mu: Fraction) -> Fraction:
        return Fraction(n) if mu.denominator == 1 else Fraction(0)

    def cis_q(q: Fraction) -> tuple[int, int]:
        k = int(4 * q) % 4
        return ((1, 0), (0, 1), (-1, 0), (0, -1))[k]

    p = len(cols)
    G = [[Fraction(0)] * p for _ in range(p)]
    for i in range(p):
        for j in range(p):
            ci, cj = cols[i], cols[j]
            r1, _ = cis_q(ci.phase - cj.phase)
            r2, _ = cis_q(ci.phase + cj.phase)
            # F is real here, so Re{cis * F} = Re(cis) F
            G[i][j] = (r1 * F(ci.nu - cj.nu) + r2 * F(ci.nu + cj.nu)) / 2
    # Gauss-Jordan
    A = [row[:] + [Fraction(int(i == j)) for j in range(p)] for i, row in enumerate(G)]
    for c in range(p):
        piv = next((r for r in range(c, p) if A[r][c] != 0), None)
        if piv is None:
            raise ValueError("X'X is singular: not identifiable")
        A[c], A[piv] = A[piv], A[c]
        pv = A[c][c]
        A[c] = [v / pv for v in A[c]]
        for r in range(p):
            if r != c and A[r][c] != 0:
                fct = A[r][c]
                A[r] = [x - fct * y for x, y in zip(A[r], A[c])]
    out = np.empty((p, p), dtype=object)
    for i in range(p):
        for j in range(p):
            out[i, j] = sigma2 * A[i][p + j]
    return out


def wls_covariance(n: int, fs: Any, freqs: Sequence[Any], weights: Any, sigma2: Any, *,
                   method: str = "closed_form", max_relative_error: float = 1e-6, origin: int = 0) -> np.ndarray:
    """Exact covariance of the WLS coefficients in white noise: sigma^2 M^-1 S M^-1, with M = X'WX, S = X'W^2X.

    Methods:
    - ``closed_form`` (default) and ``fourier_sum``: the Gram matrices M and S by ``wls_gram`` (never by forming X),
      then the p x p sandwich in float64.
    - ``exact_rational``: rectangular weights with every line on a DFT bin: sigma^2 (X'X)^-1 in exact rational
      arithmetic, returned as an object array of Fractions (sigma2 converted exactly).

    Raises ValueError for unidentifiable designs (duplicate lines, p > N, a zero column) and
    ``ReferenceNotConverged`` (code REFERENCE_NOT_CONVERGED) when the estimated relative error 8 p kappa(M) eps
    exceeds ``max_relative_error``.

    Units: sigma2 in (signal units)^2 per sample; the result in (signal units)^2, rows and columns in
    ``coefficient_layout`` order; origin in samples (as ``design_matrix``). Convention: C3 cosine phase (a, b), time
    zero at n = 0 by default, white Gaussian noise. Exactness: exact (closed-form Gram entries); relative error <=
    about 8 p kappa(M) eps after the float64 solve; ``exact_rational``: exact.
    """
    n = _check_n(n)
    cols = _columns(fs, freqs, origin)
    if method == "exact_rational":
        spec = _resolve_weights(weights, n)
        if spec.label != "rectangular":
            raise ValueError("exact_rational is available for rectangular weights only")
        return _exact_rect_coherent_covariance(n, cols, _as_fraction(sigma2, "sigma2"))
    spec = _resolve_weights(weights, n)
    M = _gram(n, cols, spec, 1, method)
    _check_identifiable(M, int(np.count_nonzero(spec.values)), max_relative_error)
    S = _gram(n, cols, spec, 2, method)
    return float(sigma2) * _sandwich(M, S)


def wls_condition_number(n: int, fs: Any, freqs: Sequence[Any], weights: Any) -> float:
    """2-norm condition number kappa(M) of the weighted normal matrix M = X'WX (closed-form Gram).

    Units: dimensionless. Convention: module conventions. Exactness: exact Gram entries; eigenvalues in float64
    (meaningful while kappa << 1/eps).
    """
    n = _check_n(n)
    M = _gram(n, _columns(fs, freqs), _resolve_weights(weights, n), 1, "closed_form")
    return float(np.linalg.cond(M))


def wls_bias_matrix(n: int, fs: Any, freqs: Sequence[Any], weights: Any, unmodelled_freqs: Sequence[Any]
                    ) -> np.ndarray:
    """Linear map from the coefficients of unmodelled lines to the bias of the WLS coefficients: E[theta_hat] - theta
    = M^-1 X'W X_u theta_u.

    Rows follow ``coefficient_layout(fs, freqs)``; columns follow ``coefficient_layout(fs, unmodelled_freqs)``. The
    worst-case relative bias of line k from unmodelled line u is the largest singular value of the (k, u) block.

    Units: dimensionless (bias per unit unmodelled coefficient). Convention: module conventions; unmodelled lines in
    [0, fs/2] (fold first). Exactness: exact (closed-form Gram entries); relative error <= about 8 p kappa(M) eps.
    """
    n = _check_n(n)
    model = _columns(fs, freqs)
    un = _columns(fs, unmodelled_freqs)
    spec = _resolve_weights(weights, n)
    allc = model + un
    Gall = _gram(n, allc, spec, 1, "closed_form")
    p = len(model)
    M = Gall[:p, :p]
    _check_identifiable(M, int(np.count_nonzero(spec.values)), 1e-6)
    return np.linalg.solve(M, Gall[:p, p:])


# ----------------------------------------------------------------------------------------------- residual law
@dataclass(frozen=True)
class ResidualLaw:
    """Law of the residual quadratic form r'Qr / sigma^2 = e'Be / sigma^2 of a complete-model WLS fit in white noise.

    ``trace_b`` is the unbiased denominator d (E[r'Qr] = sigma^2 d); ``trace_b2`` gives Var[r'Qr] = 2 sigma^4 tr(B^2);
    ``satterthwaite_dof`` is nu = (tr B)^2 / tr(B^2). For the unweighted residual (Q = I) with 2p <= N the law is
    exactly chi^2_{unit_multiplicity} + sum_i extra_eigenvalues[i] chi^2_1 (independent terms).

    Units: dimensionless. Convention: Q = I (``unweighted``) or Q = W (``weighted``). Exactness: exact traces from
    closed-form Gram matrices; relative error <= about 8 p kappa(M) eps.
    """

    residual: str
    n: int
    p: int
    trace_b: float
    trace_b2: float
    satterthwaite_dof: float
    unit_multiplicity: int | None
    extra_eigenvalues: tuple[float, ...] | None


def _residual_moments(n: int, p: int, grams: dict[int, np.ndarray], sums: dict[int, float], residual: str
                      ) -> tuple[float, float]:
    """(tr B, tr B^2) for B = (I - H)' Q (I - H), H = X M^-1 X'W.

    Unweighted (Q = I): tr B = N - 2p + tr(VG), tr B^2 = N - 2p + tr((VG)^2), V = M^-1 S M^-1.
    Weighted (Q = W): tr B = sum w - tr(M^-1 S), tr B^2 = sum w^2 - 2 tr(M^-1 G_{w^3}) + tr((M^-1 S)^2).

    Units: dimensionless. Convention: as above. Exactness: exact identities; float64 p x p algebra.
    """
    M, S = grams[1], grams[2]
    if residual == "unweighted":
        VG = _sandwich(M, S) @ grams[0]
        return n - 2 * p + float(np.trace(VG)), n - 2 * p + float(np.trace(VG @ VG))
    MiS = np.linalg.solve(M, S)
    MiG3 = np.linalg.solve(M, grams[3])
    return sums[1] - float(np.trace(MiS)), sums[2] - 2.0 * float(np.trace(MiG3)) + float(np.trace(MiS @ MiS))


def residual_distribution(n: int, fs: Any, freqs: Sequence[Any], weights: Any, residual: str = "unweighted"
                          ) -> ResidualLaw:
    """Exact first two moments, Satterthwaite degrees of freedom and (unweighted) exact law of the residual sum of
    squares of the complete-model WLS fit, r = x - X theta_hat.

    ``residual``: ``unweighted`` for r'r (recommended: nu close to N), or ``weighted`` for r'Wr (nu close to
    (sum w)^2 / sum w^2, e.g. 2N/3 for hann).

    Assumptions: the model is complete (x - X theta is the noise alone) and the noise is white Gaussian. The law and d
    are then exact. Note: theta_hat and r are independent only for 0/1 weights; for other weights the t and F
    statistics built from them are approximate (see docs/M2_6_IMPLEMENTATION_PLAN.md, round 3).

    Units: dimensionless (multiples of sigma^2). Convention: module conventions. Exactness: exact (closed-form Gram
    matrices, exact trace identities); float64 p x p algebra, relative error <= about 8 p kappa(M) eps.
    """
    n = _check_n(n)
    if residual not in ("unweighted", "weighted"):
        raise ValueError("residual must be 'unweighted' or 'weighted'")
    cols = _columns(fs, freqs)
    p = len(cols)
    spec = _resolve_weights(weights, n)
    powers = (0, 1, 2) if residual == "unweighted" else (1, 2, 3)
    grams = {k: _gram(n, cols, spec, k, "closed_form") for k in powers}
    _check_identifiable(grams[1], int(np.count_nonzero(spec.values)), 1e-6)
    sums = {1: math.fsum(spec.values.tolist()), 2: math.fsum((spec.values ** 2).tolist())}
    trb, trb2 = _residual_moments(n, p, grams, sums, residual)
    if trb <= 0 or trb2 <= 0:
        raise ValueError("no residual degrees of freedom (p >= N)")
    nu = trb * trb / trb2
    unit, extra = None, None
    if residual == "unweighted" and 2 * p <= n:
        Gc = np.linalg.cholesky(grams[0])
        V = _sandwich(grams[1], grams[2])
        lam = np.linalg.eigvalsh(Gc.T @ V @ Gc)
        unit, extra = n - 2 * p, tuple(float(v) for v in lam)
    return ResidualLaw(residual, n, p, trb, trb2, nu, unit, extra)


def residual_variance_denominator(n: int, fs: Any, freqs: Sequence[Any], weights: Any,
                                  residual: str = "unweighted") -> float:
    """Unbiased denominator d with E[r'r] = sigma^2 d (unweighted residual; r'Wr with ``residual="weighted"``).

    d = N - 2p + tr(M^-1 S M^-1 G) for r'r; d = sum w - tr(M^-1 S) for r'Wr. Both reduce to N - p for rectangular
    weights; for other weights d > N - p (unweighted), so the rectangular formula N - p over-estimates sigma^2.

    Units: dimensionless (samples). Convention: complete model, white noise; module conventions. Exactness: exact
    (closed-form Gram matrices); relative error <= about 8 p kappa(M) eps.
    """
    return residual_distribution(n, fs, freqs, weights, residual).trace_b


def effective_dof(n: int, fs: Any, freqs: Sequence[Any], weights: Any, residual: str = "unweighted") -> float:
    """Satterthwaite effective degrees of freedom nu = 2 E[r'r]^2 / Var[r'r] = (tr B)^2 / tr(B^2) of the residual sum of
    squares, so that r'r / d is approximately sigma^2 chi^2_nu / nu.

    Unweighted: nu = (N - 2p + sum lambda_i)^2 / (N - 2p + sum lambda_i^2), lambda_i = eig(M^-1 S M^-1 G) >= 1. The
    approximation matches two moments of the exact law chi^2_{N-2p} + sum lambda_i chi^2_1; it is exact for
    rectangular weights (nu = N - p).

    Units: dimensionless (degrees of freedom). Convention: complete model, white Gaussian noise. Exactness: exact
    moments; the chi^2_nu law itself is a two-moment approximation (accuracy quantified in round3_dof.py).
    """
    return residual_distribution(n, fs, freqs, weights, residual).satterthwaite_dof


# ----------------------------------------------------------------------------------------------- correlation
def _canonical_correlation(V: np.ndarray, I: Sequence[int], J: Sequence[int]) -> float:
    """Largest canonical correlation between the coefficient vectors indexed by I and J under covariance V:
    sigma_max(L_I^-1 V_IJ L_J^-T), V_II = L_I L_I' (Cholesky).

    Units: dimensionless. Convention: as written. Exactness: float64 Cholesky, triangular solves and SVD.
    """
    Li = np.linalg.cholesky(V[np.ix_(I, I)])
    Lj = np.linalg.cholesky(V[np.ix_(J, J)])
    K = np.linalg.solve(Li, V[np.ix_(I, J)])
    K = np.linalg.solve(Lj, K.T).T
    return float(np.linalg.svd(K, compute_uv=False)[0])


def line_correlation(n: int, fs: Any, freqs: Sequence[Any], weights: Any, *, measure: str = "canonical",
                     origin: int = 0) -> np.ndarray:
    """L x L matrix rho of the statistical dependence between the coefficient estimates of each pair of lines under
    the WLS covariance V = B B' (sigma^2 cancels), B = (X'WX)^-1 X'W; the diagonal is 1 by definition.

    - ``canonical`` (default; the amended M2.3 pre-registration, integration authority, checkpoint 17): rho_ij is the
      largest canonical correlation between the coefficient vector of line i ((a, b), or (a) at DC and Nyquist) and
      that of line j: the largest singular value of L_i^-1 V_ij L_j^-T with V_ii = L_i L_i'. It is invariant to any
      invertible reparametrisation of each line, in particular to the frame origin (each (a, b) rotated by
      2 pi f origin/fs).
    - ``per_coefficient_max``: the largest |correlation| between any single coefficient of line i and any of line j.
      **Not invariant to the frame origin**, and it under-states the dependence of two complex estimates (the
      cross block is close to a scaled rotation). Kept for comparison only.

    Units: dimensionless; origin in samples (as ``design_matrix``). Convention: lines in the caller's order; module
    conventions. Exactness: exact (closed-form covariance); relative error <= about 8 p kappa(M) eps.
    """
    n = _check_n(n)
    cols = _columns(fs, freqs, origin)
    V = wls_covariance(n, fs, freqs, weights, 1.0, origin=origin)
    L = cols[-1].line + 1
    idx: list[list[int]] = [[] for _ in range(L)]
    for k, c in enumerate(cols):
        idx[c.line].append(k)
    out = np.eye(L)
    if measure == "canonical":
        for i in range(L):
            for j in range(i + 1, L):
                out[i, j] = out[j, i] = _canonical_correlation(V, idx[i], idx[j])
        return out
    if measure == "per_coefficient_max":
        sd = np.sqrt(np.diag(V))
        R = np.abs(V / np.outer(sd, sd))
        for i in range(L):
            for j in range(i + 1, L):
                out[i, j] = out[j, i] = float(np.max(R[np.ix_(idx[i], idx[j])]))
        return out
    raise ValueError("measure must be 'canonical' or 'per_coefficient_max'")


# ----------------------------------------------------------------------------------------------- Rice
def _log_poisson(j: np.ndarray, mu: float, lgam: np.ndarray) -> np.ndarray:
    return -mu + j * math.log(mu) - lgam


def rice_cdf(r: float, nu: float, s: float) -> float:
    """P(|z| <= r) for z ~ N_2((nu cos phi, nu sin phi), s^2 I_2): the Rice CDF, 1 - Q_1(nu/s, r/s).

    Computed as the Poisson mixture of Erlang CDFs of the non-central chi^2_2: with mu = nu^2/(2 s^2), y = r^2/(2 s^2),
    CDF = sum_j Pois(j; mu) P(Pois(y) > j). The sum runs over j within mu +- (40 sqrt(mu) + 40); the omitted Poisson
    mass is below a Chernoff bound of 1e-300 there.

    Units: r, nu, s in amplitude units (s per component). Convention: isotropic covariance. Exactness: certified
    truncation (Chernoff bound); float64 evaluation error <= about 1e-13 absolute.
    """
    if s <= 0:
        raise ValueError("s must be > 0")
    if nu < 0:
        raise ValueError("nu must be >= 0")
    if r <= 0:
        return 0.0
    y = 0.5 * (r / s) ** 2
    mu = 0.5 * (nu / s) ** 2
    if mu == 0.0:
        return -math.expm1(-y)
    span = 40.0 * math.sqrt(mu) + 40.0
    jlo = max(0, int(math.floor(mu - span)))
    jhi = int(math.ceil(mu + span))
    jall = np.arange(0, jhi + 1, dtype=np.float64)
    lgam = np.array([math.lgamma(v + 1.0) for v in range(jhi + 1)])
    # P(Pois(y) <= j), j = 0 .. jhi
    if y > 0:
        pmf_y = np.exp(-y + jall * math.log(y) - lgam)
    else:
        pmf_y = np.zeros(jhi + 1)
        pmf_y[0] = 1.0
    cdf_y = np.minimum(np.cumsum(pmf_y), 1.0)
    js = jall[jlo:]
    w = np.exp(_log_poisson(js, mu, lgam[jlo:]))
    upper = cdf_y[jlo:]                      # P(Pois(y) <= j)
    lower = 1.0 - upper                      # P(Pois(y) > j)
    a = math.fsum((w * lower).tolist())
    q = math.fsum((w * upper).tolist())
    val = a if a < 0.5 else 1.0 - q
    return min(1.0, max(0.0, val))


def delta_method_coverage(snr: float, level: float = 0.95) -> float:
    """Exact coverage of the delta-method interval |c_hat| +- z s for |c| under the isotropic Rice law, as a function
    of the true SNR rho = |c|/s: P(| |c_hat| - |c| | <= z s) = F(rho + z) - F(max(rho - z, 0)), F = rice_cdf(.; rho, 1).

    Units: snr dimensionless (|c| over the per-component standard deviation s). Convention: isotropic 2 x 2
    covariance s^2 I, s known. Exactness: certified (as ``rice_cdf``), error <= about 2e-13.
    """
    if snr < 0:
        raise ValueError("snr must be >= 0")
    z = NormalDist().inv_cdf(0.5 + level / 2.0)
    return rice_cdf(snr + z, snr, 1.0) - rice_cdf(max(snr - z, 0.0), snr, 1.0)


@dataclass(frozen=True)
class AmplitudeInterval:
    """A confidence interval for the peak amplitude |c| of one interior line.

    Units: amplitude (signal) units, peak (C4). Convention: cosine phase (C3); ``snr_hat`` = |c_hat| / s with s^2 the
    largest eigenvalue of the 2 x 2 covariance; ``anisotropy`` = lambda_max / lambda_min - 1. Exactness: as the method
    (``delta``: asymptotic; ``rice``: exact Neyman inversion for an isotropic, known covariance).
    """

    estimate: float
    lower: float
    upper: float
    level: float
    method: str
    snr_hat: float
    anisotropy: float
    valid: bool
    reason: str


def _rice_quantile_bound(r: float, s: float, target: float) -> float:
    """The nu >= 0 with rice_cdf(r; nu, s) = target (the CDF decreases in nu), by bisection.

    Units: amplitude. Convention: isotropic. Exactness: bisection to 1e-12 relative of the bracket.
    """
    lo, hi = 0.0, r + 40.0 * s + 10.0 * s
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if rice_cdf(r, mid, s) > target:
            lo = mid
        else:
            hi = mid
        if hi - lo <= 1e-12 * max(hi, s):
            break
    return 0.5 * (lo + hi)


def amplitude_ci(a_hat: float, b_hat: float, cov_ab: Any, *, level: float = 0.95, method: str = "delta"
                 ) -> AmplitudeInterval:
    """Confidence interval for |c| = sqrt(a^2 + b^2) of an interior line from (a_hat, b_hat) and its 2 x 2 covariance.

    - ``delta``: |c_hat| +- z sqrt(g'Cg), g = (a_hat, b_hat)/|c_hat|, lower end clipped at 0. Asymptotic. Its
      documented failure region is low SNR (Rice bias): under the isotropic Rice law the exact coverage at nominal
      95 % is 0.8535 at rho = 0 and below 0.945 for rho < 0.74; it over-covers (up to 0.9625 at rho = 2) and is
      within 0.95 +- 0.005 only for rho >= 2.83 (``delta_method_coverage``). ``valid`` is False when
      snr_hat < ``DELTA_METHOD_MIN_SNR`` (3.0).
    - ``rice``: exact Neyman inversion of the Rice CDF: lower = 0 if F(r; 0) <= 1 - alpha/2, else the nu with
      F(r; nu) = 1 - alpha/2; upper: F(r; nu) = alpha/2. Exact for an isotropic covariance s^2 I known exactly;
      ``valid`` is False when the anisotropy exceeds 1e-3 (s^2 is then the mean eigenvalue and the interval is
      approximate). With s estimated from nu residual degrees of freedom the coverage error is O(1/nu).

    DC and Nyquist lines (one real coefficient) are not handled here.

    Units: amplitude units (peak, C4); cov_ab in amplitude units squared. Convention: c = a + jb (C3). Exactness:
    ``delta`` asymptotic; ``rice`` exact for isotropic known covariance (certified Rice CDF, bisection to 1e-12).
    """
    C = np.asarray(cov_ab, dtype=np.float64)
    if C.shape != (2, 2):
        raise ValueError("cov_ab must be the 2 x 2 covariance of (a, b) of an interior line")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    ev = np.linalg.eigvalsh(0.5 * (C + C.T))
    if ev[0] <= 0:
        raise ValueError("cov_ab must be positive definite")
    aniso = float(ev[1] / ev[0] - 1.0)
    r = math.hypot(a_hat, b_hat)
    s_max = math.sqrt(float(ev[1]))
    snr = r / s_max
    alpha = 1.0 - level
    if method == "delta":
        z = NormalDist().inv_cdf(1.0 - alpha / 2.0)
        if r > 0:
            g = np.array([a_hat, b_hat]) / r
            sd = math.sqrt(float(g @ C @ g))
        else:
            sd = s_max
        lo, hi = max(0.0, r - z * sd), r + z * sd
        valid = snr >= DELTA_METHOD_MIN_SNR
        reason = "" if valid else (f"snr_hat {snr:.3g} < {DELTA_METHOD_MIN_SNR}: delta method under-covers at low SNR "
                                   "(Rice bias); use method='rice'")
        return AmplitudeInterval(r, lo, hi, level, "delta", snr, aniso, valid, reason)
    if method == "rice":
        s = math.sqrt(float(0.5 * (ev[0] + ev[1])))
        lo = 0.0 if rice_cdf(r, 0.0, s) <= 1.0 - alpha / 2.0 else _rice_quantile_bound(r, s, 1.0 - alpha / 2.0)
        hi = _rice_quantile_bound(r, s, alpha / 2.0)
        valid = aniso <= 1e-3
        reason = "" if valid else f"anisotropy {aniso:.3g} > 1e-3: Rice inversion is approximate"
        return AmplitudeInterval(r, lo, hi, level, "rice", snr, aniso, valid, reason)
    raise ValueError("method must be 'delta' or 'rice'")


# ----------------------------------------------------------------------------------------------- CRB, efficiency
def _jacobian(n: int, fs: Any, freqs: Sequence[Any], amplitudes: Sequence[complex]) -> tuple[np.ndarray, int]:
    """[X, d model / d f_k (interior lines)] with d/df (a cos th - b sin th) = (2 pi n / fs)(-a sin th - b cos th).

    Units: coefficient columns dimensionless; frequency columns per Hz. Convention: C3, time zero at n = 0.
    Exactness: exact phase reduction; float64 entries.
    """
    cols = _columns(fs, freqs)
    nus = _normalised(fs, freqs)
    amps = [complex(c) for c in amplitudes]
    if len(amps) != len(nus):
        raise ValueError("one amplitude per line is required")
    X = design_matrix(n, fs, freqs)
    fsf = float(_as_fraction(fs, "fs"))
    idx = np.arange(n, dtype=np.float64)
    extra = []
    for k, nu in enumerate(nus):
        if _is_real_line(nu):
            if amps[k].imag != 0.0:
                raise ValueError("DC and Nyquist amplitudes must be real (C3)")
            continue
        th = _reduced_angles(nu, Fraction(0), n)
        a, b = amps[k].real, amps[k].imag
        extra.append((2.0 * math.pi / fsf) * idx * (-a * np.sin(th) - b * np.cos(th)))
    J = np.column_stack([X] + extra) if extra else X
    return J, len(cols)


def crb(n: int, fs: Any, freqs: Sequence[Any], sigma2: float, *, amplitudes: Sequence[complex] | None = None
        ) -> np.ndarray:
    """Cramer-Rao bound in white Gaussian noise of variance sigma2.

    - ``amplitudes`` None (frequencies known): sigma^2 (X'X)^-1 over the coefficients (closed-form Gram). The
      rectangular (OLS) estimator attains it.
    - ``amplitudes`` given (complex c per line, real at DC and Nyquist): the frequencies of the interior lines are
      unknown too. Parameters: the coefficients in ``coefficient_layout`` order, then f_k in Hz for each interior line
      in order; CRB = sigma^2 (J'J)^-1, J = [X, d model/d f_k] at the true parameters.

    Units: coefficients in signal units squared; frequencies in Hz^2. Convention: C3, time zero at n = 0.
    Exactness: known frequencies: exact (closed-form Gram), relative error <= about 8 p kappa eps; unknown
    frequencies: exact phases with direct float64 summation (error <= about N kappa eps).
    """
    n = _check_n(n)
    if amplitudes is None:
        G = wls_gram(n, fs, freqs, "rectangular", 0)
        _check_identifiable(G, n, 1e-6)
        return float(sigma2) * np.linalg.inv(G)
    J, _ = _jacobian(n, fs, freqs, amplitudes)
    F = J.T @ J
    return float(sigma2) * np.linalg.inv(F)


def frequency_fit_covariance(n: int, fs: Any, freqs: Sequence[Any], weights: Any, sigma2: float,
                             amplitudes: Sequence[complex]) -> np.ndarray:
    """Asymptotic (linearised) covariance of the weighted least-squares fit with the interior frequencies estimated
    too: sigma^2 (J'WJ)^-1 J'W^2J (J'WJ)^-1, J as in ``crb`` (the round-2 R5.1 sandwich, generalised to any lines).

    Units: as ``crb``. Convention: as ``crb``; module weights. Exactness: exact phases with direct float64 summation
    (asymptotic in SNR: the linearisation is the only approximation).
    """
    n = _check_n(n)
    J, _ = _jacobian(n, fs, freqs, amplitudes)
    w = _resolve_weights(weights, n).values
    JW = J * w[:, None]
    M = J.T @ JW
    S = JW.T @ JW
    return float(sigma2) * _sandwich(M, S)


def efficiency_ratio(n: int, fs: Any, freqs: Sequence[Any], weights: Any, *,
                     amplitudes: Sequence[complex] | None = None) -> np.ndarray:
    """var / CRB per parameter of the weighted fit (C18): diag(sandwich) / diag(CRB), >= 1.

    Without ``amplitudes`` (known frequencies) the parameters are the coefficients; for an isolated interior line far
    from 0 and fs/2 the ratio tends to N sum w^2 / (sum w)^2 (the ENBW in bins: hann 1.5, blackman_harris4 2.0044).
    With ``amplitudes`` the interior frequencies are included; their ratio tends to the round-2 constant
    R(w) = int w^2 u^2 int (t - 1/2)^2 / (int w u^2)^2 (hann 2.3427919).

    Units: dimensionless. Convention: as ``crb``. Exactness: as ``wls_covariance`` and ``crb`` (known frequencies:
    exact closed form; unknown: direct float64).
    """
    if amplitudes is None:
        V = wls_covariance(n, fs, freqs, weights, 1.0)
        return np.diag(V) / np.diag(crb(n, fs, freqs, 1.0))
    return np.diag(frequency_fit_covariance(n, fs, freqs, weights, 1.0, amplitudes)) / np.diag(
        crb(n, fs, freqs, 1.0, amplitudes=amplitudes))


# =============================================================================================== round 4 (checkpoint 18)
# Additions of M2.6 round 4 (checkpoint 18 section 6). Every existing signature and behaviour above is unchanged.
# Derivations are in docs/M2_6_IMPLEMENTATION_PLAN.md, "Round 4 (checkpoint 18)", and are verified in
# tests/analytic/test_reference_estimators_round4.py by brute-force N x N computation and Monte Carlo.

# Largest worst-case |bias| / standard deviation of a coefficient for which a nominal 95 % two-sided normal interval
# stays within 0.005 of nominal: coverage Phi(z - delta) - Phi(-z - delta) is 0.94541 at delta = 0.20 and 0.94493 at
# delta = 0.21 (computed in the tests). Used by ``select_weighting``.
MAX_BIAS_RATIO = 0.2

# Smallest observed SNR rho_hat = |c_hat| / s at which the nominal 95 % delta-method interval for arg c is declared
# valid. Exact coverage (``phase_interval_coverage``, grid step 0.01 in rho): 0.5934 at rho = 0, 0.8270 at 1, 0.9334
# at 3, 0.9441 at 5; it rises monotonically towards 0.95 from below (0.9485 at rho = 10) and is within 0.95 +- 0.005
# for every true rho >= 5.44. 5.5 is 5.44 rounded up. Re-derived in the tests and in
# scripts/research/m2_6/round4_statistics.py.
PHASE_DELTA_MIN_SNR = 5.5

# The same for the arcsin phase interval arg c_hat +- arcsin(z s/|c_hat|) (whole circle for |c_hat| <= z s): exact
# coverage 0.9017 at rho = 0, rising monotonically to 0.95 from below; within 0.95 +- 0.005 for every true rho >= 1.02
# (grid step 0.01). 1.1 is 1.02 rounded up. Derived in round4_statistics.py and re-derived in the tests.
PHASE_ARCSIN_MIN_SNR = 1.1

WEIGHTING_CANDIDATES = ("rectangular", ("tukey", {"alpha": Fraction(1, 4)}), ("tukey", {"alpha": Fraction(1, 2)}),
                        "hann", ("kaiser", {"beta": 8.0}), "blackman_harris4")

__all__ += [
    "MAX_BIAS_RATIO", "PHASE_DELTA_MIN_SNR", "PHASE_ARCSIN_MIN_SNR", "WEIGHTING_CANDIDATES",
    "ar1_autocovariance", "ar1_psd", "wls_covariance_coloured", "SegmentReferenceLaw", "segment_reference_law",
    "AugmentedResidual", "augmented_residual_basis", "augmented_residual_sum_of_squares",
    "interval_coverage_form", "imhof_cdf", "phase_interval_coverage", "PhaseInterval", "phase_ci",
    "WeightingDecision", "select_weighting", "DetectionProbability", "detection_probability",
]


def _estimator_matrix(n: int, fs: Any, freqs: Sequence[Any], weights: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(X, w, B) with B = M^-1 X'W the p x N WLS estimator matrix (theta_hat = B x), after the identifiability checks.

    Units: dimensionless. Convention: module conventions (design_matrix, weights). Exactness: exact phases; float64
    solve with relative error <= about 8 p kappa(M) eps.
    """
    n = _check_n(n)
    cols = _columns(fs, freqs)
    spec = _resolve_weights(weights, n)
    M = _gram(n, cols, spec, 1, "closed_form")
    _check_identifiable(M, int(np.count_nonzero(spec.values)), 1e-6)
    X = design_matrix(n, fs, freqs)
    w = spec.values
    B = np.linalg.solve(M, (X * w[:, None]).T)
    return X, w, B


def _line_indices(fs: Any, freqs: Sequence[Any], line: int) -> list[int]:
    lay = coefficient_layout(fs, freqs)
    idx = [k for k, (ln, _) in enumerate(lay) if ln == line]
    if not idx:
        raise ValueError(f"line {line} is not in the model (0 .. {lay[-1][0]})")
    return idx


# ----------------------------------------------------------------------------------------------- coloured noise
def ar1_autocovariance(n_lags: int, phi: float, innovation_variance: float = 1.0) -> np.ndarray:
    """Autocovariance r[k] = s_u^2 phi^k / (1 - phi^2), k = 0 .. n_lags - 1, of the stationary AR(1) process
    e[n] = phi e[n-1] + u[n], u white with variance s_u^2 (``innovation_variance``), |phi| < 1.

    Units: (signal units)^2; lags in samples. Convention: stationary start (Var e = r[0] at every n). Exactness: exact
    closed form; float64 powers, relative error <= about k ulp at lag k.
    """
    n_lags = _check_n(n_lags)
    phi = float(phi)
    if not -1.0 < phi < 1.0:
        raise ValueError("AR(1) needs |phi| < 1 for stationarity")
    if not innovation_variance > 0:
        raise ValueError("innovation_variance must be > 0")
    k = np.arange(n_lags, dtype=np.float64)
    return float(innovation_variance) / (1.0 - phi * phi) * np.power(phi, k)


def ar1_psd(nu: Any, phi: float, innovation_variance: float = 1.0) -> np.ndarray:
    """Two-sided power spectral density of the AR(1) process per unit normalised frequency:
    S(nu) = s_u^2 / (1 - 2 phi cos(2 pi nu) + phi^2), so that int_{-1/2}^{1/2} S(nu) d nu = r[0] (the mean PSD equals the
    variance).

    Units: (signal units)^2 per cycle/sample; nu in cycles per sample. Convention: as ``ar1_autocovariance``.
    Exactness: exact closed form; float64 evaluation (a few ulp relative).
    """
    phi = float(phi)
    if not -1.0 < phi < 1.0:
        raise ValueError("AR(1) needs |phi| < 1 for stationarity")
    nu = np.asarray(nu, dtype=np.float64)
    return float(innovation_variance) / (1.0 - 2.0 * phi * np.cos(2.0 * math.pi * nu) + phi * phi)


def _check_autocovariance(r: Any, needed: int) -> np.ndarray:
    r = np.asarray(r, dtype=np.float64)
    if r.ndim != 1 or r.size < needed:
        raise ValueError(f"autocovariance must be a 1-D array of at least {needed} lags (0 .. {needed - 1})")
    if not np.all(np.isfinite(r)) or not r[0] > 0 or np.any(np.abs(r) > r[0] * (1.0 + 1e-12)):
        raise ValueError("autocovariance must be finite with r[0] > 0 and |r[k]| <= r[0]")
    return r


def _lagged_apply(r: np.ndarray, Y: np.ndarray, offset: int = 0, block: int = 256) -> np.ndarray:
    """C Y with C[n, m] = r[|n - m - offset|]: the cross-covariance of two length-N stretches of a stationary process
    whose starts differ by ``offset`` samples (offset 0: the Toeplitz covariance), by blocked direct summation.

    Units: those of r times Y. Convention: as written. Exactness: exact formula; float64 dot products (relative error
    <= about N eps).
    """
    n = Y.shape[0]
    j = np.arange(n, dtype=np.int64)
    out = np.empty((n, Y.shape[1]), dtype=np.float64)
    for s in range(0, n, block):
        i = np.arange(s, min(n, s + block), dtype=np.int64)
        lag = np.abs(i[:, None] - j[None, :] - offset)
        out[s:s + i.size] = r[lag] @ Y
    return out


def wls_covariance_coloured(n: int, fs: Any, freqs: Sequence[Any], weights: Any, autocovariance: Any) -> np.ndarray:
    """Exact covariance of the WLS coefficients in stationary Gaussian noise of any covariance:
    Cov(theta_hat) = B C B' with B = M^-1 X'W and C[n, m] = r[|n - m|], r = ``autocovariance`` (lags 0 .. N-1).

    In white noise (r = sigma^2 delta) it equals ``wls_covariance``. For an interior line well inside (0, fs/2) and N
    large, the diagonal tends to the white-noise value times S(nu_line)/r[0] (the PSD at the line over the mean PSD),
    smoothed by the weighting's spectral window |W(nu)|^2: a PSD that varies across the main lobe breaks that limit.

    Units: autocovariance in (signal units)^2; result in (signal units)^2, rows and columns in ``coefficient_layout``
    order. Convention: module conventions; r must be a valid (positive semidefinite) autocovariance, which is not
    checked beyond r[0] > 0 and |r[k]| <= r[0]. Exactness: exact formula; float64 evaluation by direct summation,
    relative error <= about (N + 8 p kappa(M)) eps.
    """
    n = _check_n(n)
    r = _check_autocovariance(autocovariance, n)
    _, _, B = _estimator_matrix(n, fs, freqs, weights)
    V = B @ _lagged_apply(r, B.T, 0)
    return 0.5 * (V + V.T)


@dataclass(frozen=True)
class SegmentReferenceLaw:
    """Exact first two moments of the per-line noise-reference estimator s^2 = (1/(k K)) sum_{s=1..K} |theta_s|^2,
    where theta_s = B_I e_s is the WLS estimate of line I's k coefficients from the s-th length-N segment of a
    noise-only capture (same N, frequencies and weights as the measurement).

    ``mean`` = tr(Gamma_0)/k (Gamma_0 = B_I C B_I', the exact covariance block of the line in the measurement);
    ``variance`` = (2/(kK)^2) sum_{s,t} ||Gamma_{t-s}||_F^2 including the correlation between segments;
    ``satterthwaite_dof`` = 2 mean^2 / variance; ``nominal_dof`` = k K (exact when Gamma_0 is isotropic and the
    segments are independent); ``anisotropy`` = lambda_max/lambda_min(Gamma_0) - 1 (0 for k = 1);
    ``adjacent_correlation`` = the largest canonical correlation between the estimates of adjacent segments.

    Units: mean in (signal units)^2, variance in (signal units)^4. Convention: stationary Gaussian noise; segments
    start every ``stride`` samples. Exactness: exact moments (float64 evaluation); the chi^2 law with
    ``satterthwaite_dof`` is a two-moment approximation.
    """

    line: int
    k: int
    n_segments: int
    stride: int
    mean: float
    variance: float
    satterthwaite_dof: float
    nominal_dof: int
    anisotropy: float
    adjacent_correlation: float
    block: np.ndarray


def _segment_cross_blocks(r: np.ndarray, BI: np.ndarray, n_segments: int, stride: int) -> list[np.ndarray]:
    """Gamma_D = Cov(theta_s, theta_{s+D}) = B_I C_D B_I' for D = 0 .. K-1, C_D[n, m] = r[|n - m - D stride|].

    Units: (signal units)^2. Convention: as ``SegmentReferenceLaw``. Exactness: exact formula, float64 sums.
    """
    return [BI @ _lagged_apply(r, BI.T, -D * stride) for D in range(n_segments)]


def segment_reference_law(n: int, fs: Any, freqs: Sequence[Any], weights: Any, autocovariance: Any,
                          n_segments: int, line: int, *, stride: int | None = None) -> SegmentReferenceLaw:
    """Law (exact mean and variance, Satterthwaite dof) of the per-frequency noise reference obtained by applying the
    measurement's own WLS estimator to K segments of a noise-only capture (proposal for C6 in coloured noise).

    The estimator targets Gamma_0 = B_I C B_I', the exact covariance of the line's coefficients in the measurement, for
    any stationary PSD: no smoothness of the PSD across the weighting's main lobe is assumed. Its dof fall below k K
    when the 2 x 2 block is anisotropic (near DC or Nyquist, close lines) or when the segments are correlated
    (correlation time not small against the stride); both are reported.

    Units: autocovariance in (signal units)^2 with at least (K - 1) stride + N lags; stride in samples (default N,
    contiguous segments). Convention: module conventions; stationary Gaussian noise. Exactness: exact moments;
    float64 evaluation (relative error <= about (N + 8 p kappa(M)) eps).
    """
    n = _check_n(n)
    K = _check_n(n_segments)
    S = n if stride is None else int(stride)
    if S < n:
        raise ValueError("stride must be >= n (non-overlapping segments)")
    r = _check_autocovariance(autocovariance, (K - 1) * S + n)
    _, _, B = _estimator_matrix(n, fs, freqs, weights)
    I = _line_indices(fs, freqs, line)
    k = len(I)
    G = _segment_cross_blocks(r, B[I, :], K, S)
    G0 = 0.5 * (G[0] + G[0].T)
    mean = float(np.trace(G0)) / k
    tot = K * float(np.sum(G0 * G0))
    for D in range(1, K):
        tot += 2.0 * (K - D) * float(np.sum(G[D] * G[D]))
    var = 2.0 * tot / float(k * K) ** 2
    ev = np.linalg.eigvalsh(G0)
    aniso = float(ev[-1] / ev[0] - 1.0) if k > 1 else 0.0
    adj = _canonical_correlation(np.block([[G0, G[1]], [G[1].T, G0]]), list(range(k)), list(range(k, 2 * k))) \
        if K > 1 else 0.0
    return SegmentReferenceLaw(line, k, K, S, mean, var, 2.0 * mean * mean / var, k * K, aniso, adj, G0)


# ----------------------------------------------------------------------------------------------- exact residual
@dataclass(frozen=True)
class AugmentedResidual:
    """Orthonormal basis Q (N x rank) of col[X, WX] and the dof N - rank of the augmented residual r_a = (I - QQ')x.

    For a complete model in white Gaussian noise: r_a'r_a / sigma^2 ~ chi^2_{N - rank} exactly, and r_a is independent
    of theta_hat for any weights, because the rows of B = M^-1 X'W lie in col(WX), so B (I - QQ') = 0.

    Units: dimensionless. Convention: module conventions. Exactness: exact law; numerical rank from the singular
    values of the column-normalised [X, WX] (``singular_values``; ``gap`` = smallest kept / largest dropped, inf when
    none is dropped).
    """

    n: int
    p: int
    rank: int
    dof: int
    singular_values: tuple[float, ...]
    gap: float
    basis: np.ndarray


def _augmented_matrix(X: np.ndarray, w: np.ndarray) -> np.ndarray:
    """U = [X, WX] (N x 2p).

    Units: dimensionless. Convention: W = diag(w). Exactness: exact products in float64.
    """
    return np.hstack([X, X * w[:, None]])


def augmented_residual_basis(n: int, fs: Any, freqs: Sequence[Any], weights: Any, *, rank_rtol: float = 1e-9
                             ) -> AugmentedResidual:
    """The exact residual projection of the WLS line fit (checkpoint-17 open item; LIM-101): project x onto the
    orthogonal complement of U = [X, WX].

    Rank: the number of singular values of the column-normalised U above ``rank_rtol`` times the largest. The decision
    must be clear: a kept or dropped value within a factor 1000 of the threshold raises ``ReferenceNotConverged``
    (the rank, hence the dof, would be ambiguous in float64). Rectangular weights give rank p; tapered weights give 2p
    for lines in general position (fewer when W maps a column into col X, e.g. 0/1 weights).

    Units: dimensionless. Convention: module conventions. Exactness: exact law (chi^2_{N - rank}, independent of
    theta_hat); float64 SVD, projector error <= about N eps / (smallest kept singular value).
    """
    X, w, _ = _estimator_matrix(n, fs, freqs, weights)
    n, p = X.shape
    U = _augmented_matrix(X, w)
    Us = U / np.linalg.norm(U, axis=0)
    Q, s, _ = np.linalg.svd(Us, full_matrices=False)
    thr = float(rank_rtol) * float(s[0])
    rank = int(np.count_nonzero(s > thr))
    kept, dropped = float(s[rank - 1]), (float(s[rank]) if rank < s.size else 0.0)
    if kept < 1e3 * thr or dropped > 1e-3 * thr:
        raise ReferenceNotConverged(
            f"REFERENCE_NOT_CONVERGED: rank of [X, WX] ambiguous in float64 (smallest kept {kept:.3g}, largest dropped "
            f"{dropped:.3g}, threshold {thr:.3g})")
    if rank >= n:
        raise ValueError(f"rank [X, WX] = {rank} >= N = {n}: no augmented residual degrees of freedom")
    gap = math.inf if dropped == 0.0 else kept / dropped
    return AugmentedResidual(n, p, rank, n - rank, tuple(float(v) for v in s), gap, Q[:, :rank].copy())


def augmented_residual_sum_of_squares(x: Any, n: int, fs: Any, freqs: Sequence[Any], weights: Any
                                      ) -> tuple[float, int]:
    """(r_a'r_a, N - rank) with r_a = (I - QQ')x, Q from ``augmented_residual_basis``. sigma_hat^2 = r_a'r_a/(N - rank)
    is unbiased, chi^2_{N - rank} distributed and independent of theta_hat (complete model, white Gaussian noise).

    Units: x in signal units; the sum in (signal units)^2. Convention: module conventions. Exactness: exact law;
    float64 projection (error <= about N eps |x|^2 / smallest kept singular value).
    """
    aug = augmented_residual_basis(n, fs, freqs, weights)
    x = np.asarray(x, dtype=np.float64)
    if x.shape != (aug.n,):
        raise ValueError(f"x must have shape ({aug.n},)")
    ra = x - aug.basis @ (aug.basis.T @ x)
    return math.fsum((ra * ra).tolist()), aug.dof


def _residual_operator(X: np.ndarray, w: np.ndarray, B: np.ndarray, residual: str, n: int, fs: Any,
                       freqs: Sequence[Any], weights: Any) -> tuple[np.ndarray, float]:
    """(R, D): sigma_hat^2 = e'Re / D. ``unweighted``: R = (I - XB)'(I - XB), D = tr R = d (round 3). ``augmented``:
    R = I - QQ', D = N - rank.

    Units: dimensionless. Convention: complete model. Exactness: exact identities; float64.
    """
    if residual == "unweighted":
        P = np.eye(X.shape[0]) - X @ B
        R = P.T @ P
        return R, float(np.trace(R))
    if residual == "augmented":
        aug = augmented_residual_basis(n, fs, freqs, weights)
        return np.eye(X.shape[0]) - aug.basis @ aug.basis.T, float(aug.dof)
    raise ValueError("residual must be 'unweighted' or 'augmented'")


def interval_coverage_form(n: int, fs: Any, freqs: Sequence[Any], weights: Any, coefficients: Sequence[int],
                           critical_value: float, *, residual: str = "unweighted") -> np.ndarray:
    """Eigenvalues lambda_j of the N x N symmetric matrix A = K'V^-1 K - (k c / D) R, such that the residual-based
    region {theta : (theta_hat - theta)_I' (sigma_hat^2 V)^-1 (theta_hat - theta)_I <= k c} covers exactly when
    e'Ae <= 0, with e ~ N(0, I) the standardised noise. Coverage = P(sum_j lambda_j chi^2_1 <= 0) (``imhof_cdf``),
    exactly, **including the dependence between theta_hat and the residual** and with no Satterthwaite step.

    K = B_I (rows of the estimator matrix for the k coefficients I), V = K K'; sigma_hat^2 = e'Re/D from
    ``residual`` = ``unweighted`` (r'r/d, the C19 residual mode) or ``augmented`` (r_a'r_a/(N - rank)). For a t
    interval on one coefficient pass k = 1 and c = t_q^2; for the F region c = F_q(k, dof).

    Units: dimensionless. Convention: complete model, white Gaussian noise, known frequencies. Exactness: exact
    representation; float64 eigenvalues (absolute error <= about N eps max|lambda|).
    """
    X, w, B = _estimator_matrix(n, fs, freqs, weights)
    I = [int(i) for i in coefficients]
    if not I or len(set(I)) != len(I) or min(I) < 0 or max(I) >= B.shape[0]:
        raise ValueError("coefficients must be distinct indices into coefficient_layout")
    if not critical_value > 0:
        raise ValueError("critical_value must be > 0")
    K = B[I, :]
    V = K @ K.T
    R, D = _residual_operator(X, w, B, residual, int(n), fs, freqs, weights)
    A = K.T @ np.linalg.solve(V, K) - (len(I) * float(critical_value) / D) * R
    return np.linalg.eigvalsh(0.5 * (A + A.T))


def _imhof_integrand(u: np.ndarray, lam: np.ndarray, x: float) -> np.ndarray:
    """sin(theta(u)) / (u rho(u)) with theta = (1/2) sum atan(lambda_j u) - x u / 2 and rho = prod (1 + lambda_j^2
    u^2)^(1/4) (Imhof 1961, eq. 3.2), finite as u -> 0.

    Units: dimensionless. Convention: as written. Exactness: float64 (log-sum for rho).
    """
    lu = np.outer(u, lam)
    th = 0.5 * np.sum(np.arctan(lu), axis=1) - 0.5 * x * u
    lr = 0.25 * np.sum(np.log1p(lu * lu), axis=1)
    return np.sin(th) / u * np.exp(-lr)


def imhof_cdf(eigenvalues: Any, x: float = 0.0, *, declared_accuracy: float = 1e-10) -> tuple[float, Any]:
    """P(sum_j lambda_j Z_j^2 <= x), Z_j iid N(0, 1), for any real (also indefinite) lambda_j, by Imhof's inversion
    P = 1/2 - (1/pi) int_0^inf sin(theta(u)) / (u rho(u)) du (Imhof 1961, Biometrika 48:419-426).

    Truncation at U with the a-priori tail bound |int_U^inf| <= (2/m) U^(-m/2) prod |lambda_j|^(-1/2) (m non-zero
    lambda_j; Imhof 1961 section 3), chosen <= declared_accuracy/10. [0, U] is split into doubling panels from
    u_0 = 1/(64 max|lambda|), each integrated by Gauss-Legendre with 16, 32 and 64 nodes; the integrand is analytic, so
    the record is accepted when the last successive difference plus the tail bound is <= declared_accuracy. For
    x != 0 panels are further split to at most one period 4 pi/|x| of the oscillating term; more than 20000 panels
    (few eigenvalues, x far from 0) raise ``ReferenceNotConverged``.

    Returns (value, ConvergenceRecord). Raises ``ReferenceNotConverged`` when the record is not accepted.

    Units: dimensionless. Convention: as written. Exactness: converged_with_record (quadrature) with a certified
    truncation bound; float64.
    """
    lam = np.asarray(eigenvalues, dtype=np.float64).ravel()
    if not np.all(np.isfinite(lam)):
        raise ValueError("eigenvalues must be finite")
    amax = float(np.max(np.abs(lam))) if lam.size else 0.0
    lam = lam[np.abs(lam) > 1e-14 * amax] if amax > 0 else lam[:0]
    m = lam.size
    if m == 0:
        return (1.0 if x >= 0 else 0.0), None
    if m < 3:
        raise ValueError("imhof_cdf needs at least 3 non-zero eigenvalues (slow tail decay otherwise)")
    tol = float(declared_accuracy)
    log_c = math.log(2.0 / m) - 0.5 * float(np.sum(np.log(np.abs(lam))))
    log_u = (2.0 / m) * (log_c - math.log(tol / 10.0))
    U = math.exp(log_u)
    tail = math.exp(log_c - 0.5 * m * log_u)
    u0 = 1.0 / (64.0 * amax)
    edges = [0.0, u0]
    while edges[-1] < U:
        edges.append(2.0 * edges[-1])
    if x != 0.0:                       # at most one period 4 pi/|x| of the -x u/2 phase term per panel
        wmax = 4.0 * math.pi / abs(float(x))
        fine = [edges[0]]
        for e in edges[1:]:
            k = max(1, math.ceil((e - fine[-1]) / wmax))
            fine.extend(fine[-1] + (e - fine[-1]) * np.arange(1, k + 1) / k)
        edges = fine
    if len(edges) > 20001:
        raise ReferenceNotConverged(f"REFERENCE_NOT_CONVERGED: Imhof truncation U = {U:.3g} needs {len(edges) - 1} "
                                    "panels (> 20000): too few eigenvalues for this x and declared accuracy")
    a, b = np.array(edges[:-1]), np.array(edges[1:])
    vals = []
    for npts in (16, 32, 64):
        t, wq = np.polynomial.legendre.leggauss(npts)
        u = (0.5 * (b - a)[:, None] * t[None, :] + 0.5 * (a + b)[:, None]).ravel()
        ww = (0.5 * (b - a)[:, None] * wq[None, :]).ravel()
        vals.append(0.5 - math.fsum((ww * _imhof_integrand(u, lam, float(x))).tolist()) / math.pi)
    rec = _convergence_record("imhof_cdf", "analytic", "points", [16, 32, 64], vals, max(tol - tail, tol / 10.0))
    if not rec.accepted:
        raise ReferenceNotConverged("REFERENCE_NOT_CONVERGED: Imhof quadrature did not converge: "
                                    + "; ".join(rec.reasons), rec)
    rec.reasons.append(f"truncation at U = {U:.6g}, a-priori tail bound {tail:.3g} (Imhof 1961)")
    return min(1.0, max(0.0, vals[-1])), rec


# ----------------------------------------------------------------------------------------------- phase intervals
def _phase_half_width(r: np.ndarray, level: float, method: str) -> np.ndarray:
    """Half-width of the phase interval as a function of the observed |c_hat|/s = r: ``delta`` z/r; ``arcsin``
    arcsin(z/r); ``projected`` arcsin(R/r) with R = sqrt(-2 ln(1 - level)) (the exact chi^2_2 disk); pi (whole circle)
    where undefined.

    Units: radians; r dimensionless. Convention: isotropic, s known. Exactness: exact closed forms.
    """
    if method == "delta":
        z = NormalDist().inv_cdf(0.5 + level / 2.0)
        with np.errstate(divide="ignore"):
            hw = np.where(r > 0, z / np.maximum(r, 1e-300), math.pi)
        return np.minimum(hw, math.pi)
    if method in ("projected", "arcsin"):
        R = math.sqrt(-2.0 * math.log1p(-level)) if method == "projected" else NormalDist().inv_cdf(0.5 + level / 2.0)
        out = np.full(r.shape, math.pi)
        ok = r > R
        out[ok] = np.arcsin(R / r[ok])
        return out
    raise ValueError("method must be 'delta', 'arcsin' or 'projected'")


def phase_interval_coverage(snr: float, level: float = 0.95, method: str = "delta") -> tuple[float, Any]:
    """Exact coverage of the phase interval arg c_hat +- h(|c_hat|/s) for arg c, as a function of the true SNR
    rho = |c|/s, under the isotropic complex Gaussian law of c_hat (s known): ``delta`` h = z s/|c_hat|; ``arcsin``
    h = arcsin(z s/|c_hat|) (whole circle for |c_hat| <= z s); ``projected`` h = arcsin(R s/|c_hat|) (whole circle
    for |c_hat| <= R s), R^2 the chi^2_2 quantile, which covers >= level for every rho (projection of an exact
    region).

    coverage = int_0^inf r/(2 pi) int_{-h(r)}^{h(r)} exp(-(r^2 + rho^2 - 2 r rho cos psi)/2) d psi dr. The r range is
    truncated to [rho - 10, rho + 10] (omitted mass <= 2 exp(-50), certified); r is split at the kink of h (r = z/pi or
    R) and into unit panels, with r = kink + v^2 on the panel after the kink (h is analytic in v there); Gauss-Legendre
    in r (or v) and psi with 16, 32, 64 nodes per panel.

    Returns (coverage, ConvergenceRecord). Units: snr dimensionless. Convention: isotropic 2 x 2 covariance s^2 I, s
    known; phase error wrapped to (-pi, pi]. Exactness: converged_with_record with a certified truncation bound
    (accuracy 1e-11).
    """
    if snr < 0:
        raise ValueError("snr must be >= 0")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    rho = float(snr)
    if method == "delta":
        kink = NormalDist().inv_cdf(0.5 + level / 2.0) / math.pi
    elif method == "projected":
        kink = math.sqrt(-2.0 * math.log1p(-level))
    elif method == "arcsin":
        kink = NormalDist().inv_cdf(0.5 + level / 2.0)
    else:
        raise ValueError("method must be 'delta', 'arcsin' or 'projected'")
    rmax = rho + 10.0
    lo = max(0.0, rho - 10.0)
    edges = sorted({lo, rmax, *(e for e in (kink,) if lo < e < rmax),
                    *np.arange(math.floor(lo) + 1.0, rmax, 1.0).tolist()})
    a, b = np.array(edges[:-1]), np.array(edges[1:])
    # panel starting at the kink: r = a + v^2 (h has a square-root singularity there for ``projected``)
    sub = np.isclose(a, kink, rtol=0.0, atol=0.0) | (a == kink)
    vals = []
    for npts in (16, 32, 64):
        t, wq = np.polynomial.legendre.leggauss(npts)
        lo_, hi_ = np.where(sub, 0.0, a), np.where(sub, np.sqrt(b - a), b)
        v = 0.5 * (hi_ - lo_)[:, None] * t[None, :] + 0.5 * (lo_ + hi_)[:, None]
        wv = 0.5 * (hi_ - lo_)[:, None] * wq[None, :]
        r = np.where(sub[:, None], a[:, None] + v * v, v).ravel()
        wr = np.where(sub[:, None], 2.0 * v * wv, wv).ravel()
        h = _phase_half_width(r, level, method)
        psi = 0.5 * h[:, None] * (t[None, :] + 1.0)            # [0, h], symmetric integrand: 2 int_0^h
        wpsi = 0.5 * h[:, None] * wq[None, :]
        ex = np.exp(-0.5 * (r[:, None] ** 2 + rho * rho - 2.0 * r[:, None] * rho * np.cos(psi)))
        inner = 2.0 * np.sum(wpsi * ex, axis=1)
        vals.append(math.fsum((wr * r * inner).tolist()) / (2.0 * math.pi))
    rec = _convergence_record(f"phase_interval_coverage({method})", "analytic", "points", [16, 32, 64], vals, 1e-11)
    if not rec.accepted:
        raise ReferenceNotConverged("REFERENCE_NOT_CONVERGED: " + "; ".join(rec.reasons), rec)
    rec.reasons.append("r truncated to [rho - 10, rho + 10]: omitted probability <= 2 exp(-50) (certified)")
    return min(1.0, max(0.0, vals[-1])), rec


@dataclass(frozen=True)
class PhaseInterval:
    """A confidence interval for arg c of one interior line: [lower, upper] = estimate -/+ half_width (radians, not
    wrapped); ``full_circle`` when the half-width reaches pi (no phase information at this level).

    Units: radians. Convention: cosine phase (C3, C17), arg c = atan2(b, a). Exactness: as the method (``delta``:
    asymptotic; ``projected``: exact, conservative).
    """

    estimate: float
    half_width: float
    lower: float
    upper: float
    level: float
    method: str
    snr_hat: float
    full_circle: bool
    valid: bool
    reason: str


def phase_ci(a_hat: float, b_hat: float, cov_ab: Any, *, level: float = 0.95, method: str = "delta"
             ) -> PhaseInterval:
    """Confidence interval for arg c, c = a + jb, from (a_hat, b_hat) and its 2 x 2 covariance.

    - ``delta``: arg c_hat +- z sqrt(h'Ch), h = (-b_hat, a_hat)/|c_hat|^2. Asymptotic; its exact coverage under the
      isotropic law is ``phase_interval_coverage`` (under-covers at low SNR). ``valid`` is False when
      snr_hat = |c_hat|/s_max < ``PHASE_DELTA_MIN_SNR`` (5.5).
    - ``arcsin``: arg c_hat +- arcsin(z sqrt(u'Cu)/|c_hat|), u = (-b_hat, a_hat)/|c_hat| (the delta half-width passed
      through arcsin; whole circle when the argument reaches 1). Exact coverage under the isotropic law approaches
      level from below and is within 0.005 of it from rho = 1.02; ``valid`` is False when snr_hat <
      ``PHASE_ARCSIN_MIN_SNR`` (1.1). Recommended over ``delta``.
    - ``projected``: the projection of the exact chi^2_2 disk of radius R s_max (s_max^2 the largest eigenvalue of
      C, so the disk contains the exact ellipse): arg c_hat +- arcsin(R s_max/|c_hat|), whole circle when
      |c_hat| <= R s_max. Coverage >= level for every SNR and any covariance known exactly (conservative).

    Units: radians; a, b in amplitude units; cov_ab in amplitude units squared. Convention: C3. Exactness: ``delta``
    and ``arcsin`` asymptotic (coverage curves exact under isotropy); ``projected`` exact (conservative) for a known
    covariance.
    """
    C = np.asarray(cov_ab, dtype=np.float64)
    if C.shape != (2, 2):
        raise ValueError("cov_ab must be the 2 x 2 covariance of (a, b) of an interior line")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    ev = np.linalg.eigvalsh(0.5 * (C + C.T))
    if ev[0] <= 0:
        raise ValueError("cov_ab must be positive definite")
    r = math.hypot(a_hat, b_hat)
    s_max = math.sqrt(float(ev[1]))
    snr = r / s_max
    est = math.atan2(b_hat, a_hat)
    if method == "delta":
        z = NormalDist().inv_cdf(0.5 + level / 2.0)
        if r > 0:
            h = np.array([-b_hat, a_hat]) / (r * r)
            hw = min(math.pi, z * math.sqrt(float(h @ C @ h)))
        else:
            hw = math.pi
        valid = snr >= PHASE_DELTA_MIN_SNR
        reason = "" if valid else (f"snr_hat {snr:.3g} < {PHASE_DELTA_MIN_SNR}: delta-method phase interval "
                                   "under-covers at low SNR; use method='projected'")
    elif method == "arcsin":
        z = NormalDist().inv_cdf(0.5 + level / 2.0)
        if r > 0:
            u = np.array([-b_hat, a_hat]) / r
            arg = z * math.sqrt(float(u @ C @ u)) / r
            hw = math.asin(arg) if arg < 1.0 else math.pi
        else:
            hw = math.pi
        valid = snr >= PHASE_ARCSIN_MIN_SNR
        reason = "" if valid else (f"snr_hat {snr:.3g} < {PHASE_ARCSIN_MIN_SNR}: arcsin phase interval under-covers "
                                   "at low SNR; use method='projected'")
    elif method == "projected":
        hw = float(_phase_half_width(np.array([snr]), level, "projected")[0])
        valid, reason = True, ""
    else:
        raise ValueError("method must be 'delta', 'arcsin' or 'projected'")
    return PhaseInterval(est, hw, est - hw, est + hw, level, method, snr, hw >= math.pi, valid, reason)


# ----------------------------------------------------------------------------------------------- weighting rule
@dataclass(frozen=True)
class WeightingDecision:
    """Outcome of ``select_weighting``: ``choice`` is the label of the admissible weighting with the smallest variance
    (None when no candidate meets the bias budget: model the component or withhold); ``table`` has one row per
    candidate: label, variance_ratio (largest var/var_rectangular over the line's coefficients), bias_ratio (largest
    worst-case |bias|/sd), worst_coverage (sigma known, normal interval at ``level``), admissible.

    Units: ratios dimensionless. Convention: as ``select_weighting``. Exactness: exact for one unmodelled component;
    for several the bias_ratio is a certified upper bound (triangle inequality over the components' unknown phases).
    """

    choice: str | None
    max_bias_ratio: float
    level: float
    table: tuple[dict[str, Any], ...]


def _worst_case_bias(Bm: np.ndarray, rows: Sequence[int], un_layout: Sequence[tuple[int, str]],
                     amplitudes: Sequence[float]) -> np.ndarray:
    """Per coefficient row i: sum_u |c_u| ||Bm[i, cols_u]||_2, the largest |bias| over the unknown phase of each
    unmodelled component u (exact for one component; an upper bound for several).

    Units: those of |c_u|. Convention: C3 (|c| peak). Exactness: exact singular values of 1 x 2 blocks.
    """
    out = np.zeros(len(rows))
    for u, A in enumerate(amplitudes):
        cols = [j for j, (ln, _) in enumerate(un_layout) if ln == u]
        out += abs(float(A)) * np.linalg.norm(Bm[np.ix_(list(rows), cols)], axis=1)
    return out


def select_weighting(n: int, fs: Any, freqs: Sequence[Any], line: int, unmodelled: Sequence[tuple[Any, float]], *,
                     candidates: Sequence[Any] = WEIGHTING_CANDIDATES, max_bias_ratio: float = MAX_BIAS_RATIO,
                     level: float = 0.95) -> WeightingDecision:
    """Decision rule for the weighting of a non-coherent known-frequency line fit (proposal for the open item on the
    window, CQ-17): among the candidates, choose the one with the **smallest variance** whose worst-case bias from the
    possible unmodelled components is at most ``max_bias_ratio`` standard deviations for every coefficient of
    ``line``.

    Inputs: ``unmodelled`` = [(frequency in Hz, peak amplitude / sigma)] of components that may be present but are not
    modelled (the expected unmodelled content: its level relative to the noise and its spacing from the line). The bias
    is M^-1 X'W X_u theta_u (``wls_bias_matrix``) at the worst phase; sd = sqrt of the sandwich diagonal (sigma = 1).
    With delta = bias/sd <= 0.2 a nominal 95 % interval keeps coverage >= 0.9454 (``MAX_BIAS_RATIO``).

    Units: frequencies in Hz (exact); amplitudes in units of sigma (per-sample noise standard deviation). Convention:
    white noise, known frequencies, module weights. Exactness: exact (one component) or certified upper bound (several).
    """
    n = _check_n(n)
    if not 0 < max_bias_ratio:
        raise ValueError("max_bias_ratio must be > 0")
    rows = _line_indices(fs, freqs, line)
    ufreqs = [f for f, _ in unmodelled]
    amps = [float(a) for _, a in unmodelled]
    z = NormalDist().inv_cdf(0.5 + level / 2.0)
    nd = NormalDist()
    v_rect = np.diag(wls_covariance(n, fs, freqs, "rectangular", 1.0))[rows]
    table = []
    for cand in candidates:
        label = _resolve_weights(cand, n).label
        V = wls_covariance(n, fs, freqs, cand, 1.0)
        sd = np.sqrt(np.diag(V)[rows])
        if ufreqs:
            Bm = wls_bias_matrix(n, fs, freqs, cand, ufreqs)
            bias = _worst_case_bias(Bm, rows, coefficient_layout(fs, ufreqs), amps)
        else:
            bias = np.zeros(len(rows))
        delta = float(np.max(bias / sd))
        cov = nd.cdf(z - delta) - nd.cdf(-z - delta)
        table.append({"weighting": label, "variance_ratio": float(np.max(np.diag(V)[rows] / v_rect)),
                      "bias_ratio": delta, "worst_coverage": cov, "admissible": delta <= max_bias_ratio})
    adm = [row for row in table if row["admissible"]]
    choice = min(adm, key=lambda row: row["variance_ratio"])["weighting"] if adm else None
    return WeightingDecision(choice, float(max_bias_ratio), float(level), tuple(table))


# ----------------------------------------------------------------------------------------------- detection
@dataclass(frozen=True)
class DetectionProbability:
    """P(T > threshold) for the unknown-phase statistic T = theta_hat_I' Sigma_II^-1 theta_hat_I of one line (sigma
    known: T ~ noncentral chi^2_k(lambda)); with the line's true amplitude 0 it is the false-alarm probability.

    Units: dimensionless. Convention: C19 detection statistic with sigma known (noise reference with many dof).
    Exactness: exact (noncentral chi^2_2 CDF by ``rice_cdf``, certified; normal CDF for k = 1).
    """

    line: int
    k: int
    threshold: float
    noncentrality: float
    probability: float
    bias: np.ndarray


def _line_covariance_block(V: np.ndarray, rows: Sequence[int]) -> np.ndarray:
    """Sigma_II, the marginal covariance block of the line's coefficients (the sandwich block, not the inverse of a
    block of the information matrix).

    Units: those of V. Convention: rows in layout order. Exactness: exact slice.
    """
    return V[np.ix_(list(rows), list(rows))]


def detection_probability(n: int, fs: Any, freqs: Sequence[Any], weights: Any, amplitudes: Sequence[complex],
                          line: int, *, sigma2: float = 1.0, alpha: float = 0.01, n_tests: int = 1,
                          unmodelled: Sequence[tuple[Any, complex]] = ()) -> DetectionProbability:
    """Exact detection (or false-alarm) probability of line ``line`` with the C19 unknown-phase statistic, sigma known,
    at the union-bound level alpha/n_tests, for given true amplitudes of the modelled lines and optional unmodelled
    components (frequency in Hz, complex amplitude), whose bias M^-1 X'W X_u theta_u shifts the mean.

    Threshold: the chi^2_k quantile at 1 - alpha/n_tests (k = 2 interior, 1 at DC and Nyquist). Noncentrality
    lambda = mu' Sigma_II^-1 mu, mu = theta_I + bias_I, Sigma_II the sandwich block sigma^2 (B B')_II. Correlated
    modelled lines do not change the null law (the block is the exact marginal covariance); they reduce lambda.

    Units: amplitudes in signal units (peak, C3: DC and Nyquist real); sigma2 in (signal units)^2. Convention: C3, C19;
    white Gaussian noise. Exactness: exact (certified noncentral chi^2_2 CDF; closed form for k = 1).
    """
    n = _check_n(n)
    lay = coefficient_layout(fs, freqs)
    amps = [complex(a) for a in amplitudes]
    nl = lay[-1][0] + 1
    if len(amps) != nl:
        raise ValueError("one amplitude per modelled line is required")
    theta = np.array([amps[ln].real if name == "a" else amps[ln].imag for ln, name in lay])
    for ln in range(nl):
        if sum(1 for l2, _ in lay if l2 == ln) == 1 and amps[ln].imag != 0.0:
            raise ValueError("DC and Nyquist amplitudes must be real (C3)")
    rows = _line_indices(fs, freqs, line)
    k = len(rows)
    V = float(sigma2) * wls_covariance(n, fs, freqs, weights, 1.0)
    mu = theta.copy()
    if unmodelled:
        uf = [f for f, _ in unmodelled]
        ulay = coefficient_layout(fs, uf)
        ua = [complex(c) for _, c in unmodelled]
        th_u = np.array([ua[ln].real if name == "a" else ua[ln].imag for ln, name in ulay])
        mu = mu + wls_bias_matrix(n, fs, freqs, weights, uf) @ th_u
    S = _line_covariance_block(V, rows)
    m = mu[rows]
    lam = float(m @ np.linalg.solve(S, m))
    a = float(alpha) / int(n_tests)
    if not 0.0 < a < 1.0:
        raise ValueError("alpha / n_tests must be in (0, 1)")
    nd = NormalDist()
    if k == 2:
        thr = -2.0 * math.log(a)
        prob = 1.0 - rice_cdf(math.sqrt(thr), math.sqrt(lam), 1.0)
    else:
        zc = nd.inv_cdf(1.0 - a / 2.0)
        thr = zc * zc
        sl = math.sqrt(lam)
        prob = nd.cdf(-zc - sl) + (1.0 - nd.cdf(zc - sl))
    return DetectionProbability(int(line), k, thr, lam, float(prob), mu[rows].copy())


# ======================================================================================================= round 5
# Checkpoint 19 section 8 (M2.6): a phase interval that is valid at low SNR (LIM-104) and the law of a local-probe
# noise reference for coloured noise (LIM-101). Additions only; nothing above this line is changed.
__all__ += [
    "PHASE_CONDITIONAL_SNR_FRACTION", "von_mises_tail", "ConditionalPhaseInterval", "conditional_phase_ci",
    "calibrated_phase_quantile", "calibrated_phase_coverage", "calibrated_phase_ci",
    "LocalProbeLaw", "local_probe_law",
]

# Fraction of alpha = 1 - level that ``conditional_phase_ci`` spends on the lower confidence bound for the SNR; the
# rest is the von Mises tail. Provisional (a design choice, not derived): a small fraction keeps the high-SNR
# half-width close to the delta method (z_{1 - 0.9 alpha/2} = 2.005 against 1.960 at level 0.95, coverage -> 0.955)
# at the price of a later exit from the whole circle (|c_hat|/s > sqrt(-2 ln(0.1 alpha)) = 3.255).
PHASE_CONDITIONAL_SNR_FRACTION = 0.1

_VM_PANELS = 12          # Gauss-Legendre panels on each side of h
_VM_CUTOFF = 375.0       # the integrand exp(-2 kappa sin^2(phi/2)) is dropped where it is below exp(-750)


def _von_mises_integrals(h: float, kappa: float, npts: int) -> tuple[float, float]:
    """(int_0^h g, int_h^pi g) for g(phi) = exp(-2 kappa sin^2(phi/2)) = exp(kappa (cos phi - 1)), by composite
    Gauss-Legendre with ``npts`` nodes on 12 equal panels of [0, min(h, phi_c)] and of [min(h, phi_c), phi_c];
    phi_c = pi for kappa <= 375, else 2 asin(sqrt(375/kappa)), beyond which g < exp(-750).

    Units: radians. Convention: 0 <= h <= pi, kappa >= 0. Exactness: analytic integrand, panels at most 3.3 standard
    deviations (1/sqrt(kappa)) wide; the omitted part is at most pi exp(-750) (certified).
    """
    phi_c = math.pi if kappa <= _VM_CUTOFF else 2.0 * math.asin(math.sqrt(_VM_CUTOFF / kappa))
    t, w = np.polynomial.legendre.leggauss(npts)
    out = []
    for lo, hi in ((0.0, min(h, phi_c)), (min(h, phi_c), phi_c)):
        if hi <= lo:
            out.append(0.0)
            continue
        edges = np.linspace(lo, hi, _VM_PANELS + 1)
        half = 0.5 * (edges[1:] - edges[:-1])
        phi = half[:, None] * t[None, :] + 0.5 * (edges[1:] + edges[:-1])[:, None]
        out.append(math.fsum((half[:, None] * w[None, :] * np.exp(-2.0 * kappa * np.sin(0.5 * phi) ** 2)
                              ).ravel().tolist()))
    return out[0], out[1]


def _von_mises_tail_value(h: float, kappa: float, npts: int = 32) -> float:
    """P(|phi| > h) for the von Mises law of concentration kappa, from ``_von_mises_integrals`` with npts nodes.

    Units: probability; h in radians. Convention: phi in (-pi, pi], mode 0. Exactness: as ``von_mises_tail``, without
    the record.
    """
    if h <= 0.0:
        return 1.0
    if h >= math.pi:
        return 0.0
    if kappa == 0.0:
        return 1.0 - h / math.pi
    below, above = _von_mises_integrals(h, kappa, npts)
    return above / (below + above)


def von_mises_tail(h: float, kappa: float) -> tuple[float, Any]:
    """P(|phi| > h) for phi ~ von Mises(0, kappa): density exp(kappa cos phi) / (2 pi I_0(kappa)) on (-pi, pi].

    This is the exact conditional law of the phase error of c_hat = c + s (n_1 + j n_2) given |c_hat| = r s:
    kappa = r |c| / s (isotropic complex Gaussian noise). Computed as int_h^pi g / int_0^pi g with
    g = exp(kappa (cos phi - 1)) (no Bessel function, no overflow), Gauss-Legendre with 16, 32, 64 nodes per panel.
    Non-increasing in h and in kappa (monotone likelihood ratio in cos phi).

    Returns (probability, ConvergenceRecord). Units: probability; h in radians, kappa dimensionless. Convention:
    0 <= h <= pi (h <= 0 gives 1, h >= pi gives 0); kappa >= 0 (kappa = 0 is the uniform law, 1 - h/pi). Exactness:
    converged_with_record (analytic integrand, declared 1e-13 absolute) with a certified truncation (relative
    omitted mass <= pi exp(-750) sqrt(kappa)).
    """
    h, kappa = float(h), float(kappa)
    if not kappa >= 0.0 or math.isinf(kappa):
        raise ValueError("kappa must be finite and >= 0")
    if math.isnan(h):
        raise ValueError("h must be a number")
    vals = [_von_mises_tail_value(h, kappa, npts) for npts in (16, 32, 64)]
    rec = _convergence_record("von_mises_tail", "analytic", "points", [16, 32, 64], vals, 1e-13)
    if not rec.accepted:
        raise ReferenceNotConverged("REFERENCE_NOT_CONVERGED: " + "; ".join(rec.reasons), rec)
    rec.reasons.append("phi truncated where exp(kappa (cos phi - 1)) < exp(-750) (certified)")
    return vals[-1], rec


def _von_mises_half_width(kappa: float, tail: float) -> float:
    """The h in [0, pi] with P(|phi| > h | kappa) = tail (the tail decreases in h), by bisection.

    Units: radians. Convention: 0 < tail < 1. Exactness: bisection to float64 resolution (at most 80 halvings) on the
    32-node tail (converged to about 1e-15).
    """
    lo, hi = 0.0, math.pi
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if mid <= lo or mid >= hi:
            break
        if _von_mises_tail_value(mid, kappa) > tail:
            lo = mid
        else:
            hi = mid
    return hi          # the upper end: tail(hi) <= target, so the rounding is on the conservative side


def _snr_lower_bound(r: float, alpha_snr: float) -> float:
    """One-sided lower confidence bound rho_L(r) for rho = |c|/s from r = |c_hat|/s at level 1 - alpha_snr: 0 when
    F(r; 0) <= 1 - alpha_snr, else the rho with F(r; rho) = 1 - alpha_snr (F the Rice CDF, decreasing in rho).
    P(rho_L(R) > rho) = P(F(R; rho) > 1 - alpha_snr) = alpha_snr for every rho.

    Units: dimensionless. Convention: isotropic, s known. Exactness: certified Rice CDF, bisection to 1e-12.
    """
    if rice_cdf(r, 0.0, 1.0) <= 1.0 - alpha_snr:
        return 0.0
    return _rice_quantile_bound(r, 1.0, 1.0 - alpha_snr)


def _conditional_half_width(r: float, alpha_snr: float, alpha_phase: float) -> tuple[float, float, float]:
    """(half-width, rho_L, kappa_L) of the conditional phase interval at observed r = |c_hat|/s: kappa_L = r rho_L,
    half-width = the von Mises(kappa_L) quantile with two-sided tail alpha_phase; pi (whole circle) when rho_L = 0.

    Units: radians, dimensionless, dimensionless. Convention: isotropic, s known. Exactness: as its two parts.
    """
    rho_l = _snr_lower_bound(r, alpha_snr)
    if rho_l <= 0.0:
        return math.pi, 0.0, 0.0
    kappa = r * rho_l
    return _von_mises_half_width(kappa, alpha_phase), rho_l, kappa


@dataclass(frozen=True)
class ConditionalPhaseInterval:
    """A conservative confidence interval for arg c of one interior line, valid at every SNR:
    [lower, upper] = estimate -/+ half_width (radians, not wrapped); ``full_circle`` when the data do not exclude
    |c| = 0 at level 1 - alpha_snr (no phase claim).

    Units: radians; ``snr_hat``, ``snr_lower_bound`` and ``kappa`` dimensionless. Convention: cosine phase (C3, C17),
    arg c = atan2(b, a); s^2 is the mean eigenvalue of the covariance; ``anisotropy`` = lambda_max/lambda_min - 1.
    Exactness: certified bound (coverage >= level for every true SNR) for an isotropic covariance known exactly;
    ``valid`` is False when the anisotropy exceeds 1e-3.
    """

    estimate: float
    half_width: float
    lower: float
    upper: float
    level: float
    method: str
    snr_hat: float
    snr_lower_bound: float
    kappa: float
    alpha_snr: float
    alpha_phase: float
    anisotropy: float
    full_circle: bool
    valid: bool
    reason: str


def conditional_phase_ci(a_hat: float, b_hat: float, cov_ab: Any, *, level: float = 0.95,
                         snr_fraction: float = PHASE_CONDITIONAL_SNR_FRACTION) -> ConditionalPhaseInterval:
    """Confidence interval for arg c, c = a + jb, with coverage >= level at EVERY true SNR (LIM-104), from
    (a_hat, b_hat) and its 2 x 2 covariance s^2 I (isotropic, known).

    Construction (alpha = 1 - level, alpha_snr = snr_fraction * alpha, alpha_phase = alpha - alpha_snr; r = |c_hat|/s):
    1. rho_L(r): the one-sided lower confidence bound for rho = |c|/s at level 1 - alpha_snr by inversion of the Rice
       CDF. If rho_L = 0 the interval is the whole circle.
    2. Given |c_hat|, the phase error phi = arg c_hat - arg c is exactly von Mises with kappa = r rho. The half-width
       is the von Mises quantile at kappa_L = r rho_L: P(|phi| > h | kappa_L) = alpha_phase.
    Proof of coverage: P(miss) <= P(rho_L > rho) + P(|phi| > h, rho_L <= rho). The first term is alpha_snr exactly.
    On {rho_L <= rho} the true kappa = r rho >= kappa_L and the von Mises tail is non-increasing in kappa, so the
    conditional miss probability is <= alpha_phase for every r. Hence P(miss) <= alpha for every rho >= 0.

    It is conservative, not exact: an interval with coverage exactly ``level`` for every rho does not exist short of
    randomisation, because as rho -> 0 the phase carries no information and only the whole circle covers. The
    coverage tends to 1 - alpha_phase at high SNR (0.955 at the defaults) and is close to 1 at low SNR, where most
    intervals are the whole circle (always for |c_hat|/s <= sqrt(-2 ln alpha_snr), 3.255 at the defaults). It is
    WIDER than ``calibrated_phase_ci`` for |c_hat|/s below about 12 and than ``phase_ci(method="projected")`` below
    about 8, and narrower above: it is the high-SNR choice, not the low-SNR one.

    Units: radians; a, b in amplitude units; cov_ab in amplitude units squared. Convention: C3, C17. Exactness:
    certified bound (conservative) for an isotropic known covariance; the numerical parts are the certified Rice CDF
    (bisection 1e-12) and the converged von Mises tail (1e-13), with rounding taken on the conservative side. With
    an anisotropic covariance the proof does not apply: ``valid`` is False above an anisotropy of 1e-3 and s^2 is
    then the mean eigenvalue. With s estimated from nu degrees of freedom the coverage error is O(1/nu) and is not
    certified.
    """
    C = np.asarray(cov_ab, dtype=np.float64)
    if C.shape != (2, 2):
        raise ValueError("cov_ab must be the 2 x 2 covariance of (a, b) of an interior line")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    if not 0.0 < snr_fraction < 1.0:
        raise ValueError("snr_fraction must be in (0, 1)")
    ev = np.linalg.eigvalsh(0.5 * (C + C.T))
    if ev[0] <= 0:
        raise ValueError("cov_ab must be positive definite")
    aniso = float(ev[1] / ev[0] - 1.0)
    s = math.sqrt(float(0.5 * (ev[0] + ev[1])))
    r = math.hypot(a_hat, b_hat) / s
    est = math.atan2(b_hat, a_hat)
    alpha = 1.0 - level
    a_snr = snr_fraction * alpha
    a_ph = alpha - a_snr
    hw, rho_l, kappa = _conditional_half_width(r, a_snr, a_ph)
    valid = aniso <= 1e-3
    reason = "" if valid else f"anisotropy {aniso:.3g} > 1e-3: the coverage proof needs an isotropic covariance"
    return ConditionalPhaseInterval(est, hw, est - hw, est + hw, level, "conditional", r, rho_l, kappa, a_snr, a_ph,
                                    aniso, hw >= math.pi, valid, reason)


# ----------------------------------------------------------------------------------------------- calibrated arcsin
def _calibration_defect(q: float, alpha: float) -> float:
    """2 Phi(-q) + exp(-q^2/2) - 2 alpha: twice (the miss probability of the arcsin(q/r) interval at rho = 0) minus
    twice alpha. Decreasing in q.

    Units: probability. Convention: q >= 0. Exactness: exact closed form (erfc, exp).
    """
    return math.erfc(q / math.sqrt(2.0)) + math.exp(-0.5 * q * q) - 2.0 * alpha


def calibrated_phase_quantile(level: float = 0.95) -> float:
    """The q with 2 Phi(-q) + exp(-q^2/2) = 2 (1 - level): the multiplier of the calibrated arcsin phase interval
    arg c_hat +- arcsin(q s/|c_hat|), whose smallest coverage over all true SNRs (reached as rho -> 0) is ``level``.

    Derivation (isotropic, s = 1, true phase 0, c_hat = (rho + n_1) + j n_2): the interval misses iff |n_2| > q, or
    |n_2| <= q and Re c_hat < -sqrt(q^2 - n_2^2) (the estimate is in the half-plane behind the origin and outside the
    disk of radius q). The first event has probability 2 Phi(-q) for every rho. The second has probability
    int_{-q}^{q} phi(y) Phi(-sqrt(q^2 - y^2) - rho) dy, which decreases in rho; at rho = 0 it is half of
    P(|n_2| <= q, |c_hat| > q) = (exp(-q^2/2) - 2 Phi(-q))/2. Hence sup_rho P(miss) = Phi(-q) + exp(-q^2/2)/2.
    q = 2.2668 at level 0.95 (delta and arcsin use z = 1.960; the chi^2_2 disk of ``projected`` uses 2.448).

    Units: dimensionless (multiples of s). Convention: isotropic 2 x 2 covariance s^2 I, s known. Exactness: exact
    equation; bisection to float64 resolution, the returned value on the conservative (larger) side.
    """
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    alpha = 1.0 - level
    lo, hi = 0.0, 40.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid <= lo or mid >= hi:
            break
        if _calibration_defect(mid, alpha) > 0.0:
            lo = mid
        else:
            hi = mid
    return hi


def calibrated_phase_coverage(snr: float, level: float = 0.95) -> tuple[float, Any]:
    """Exact coverage of the calibrated arcsin phase interval as a function of the true SNR rho = |c|/s:
    1 - 2 Phi(-q) - int_{-q}^{q} phi(y) Phi(-sqrt(q^2 - y^2) - rho) dy, q = ``calibrated_phase_quantile(level)``.
    Equals ``level`` at rho = 0, increases with rho and tends to 2 Phi(q) - 1 (0.9765 at level 0.95).

    The integral is taken in t with y = q sin t (the integrand is then analytic on [-pi/2, pi/2]), 8 panels,
    Gauss-Legendre with 16, 32, 64 nodes. Returns (coverage, ConvergenceRecord).

    Units: snr dimensionless. Convention: isotropic, s known; at rho = 0 "coverage" is that of any fixed direction.
    Exactness: converged_with_record (analytic integrand, declared 1e-13); no truncation.
    """
    if snr < 0:
        raise ValueError("snr must be >= 0")
    q = calibrated_phase_quantile(level)
    rho = float(snr)
    edges = np.linspace(-0.5 * math.pi, 0.5 * math.pi, 9)
    half = 0.5 * (edges[1:] - edges[:-1])
    vals = []
    for npts in (16, 32, 64):
        t, w = np.polynomial.legendre.leggauss(npts)
        tt = (half[:, None] * t[None, :] + 0.5 * (edges[1:] + edges[:-1])[:, None]).ravel()
        ww = (half[:, None] * w[None, :]).ravel()
        y, root = q * np.sin(tt), q * np.cos(tt)
        tail = np.array([0.5 * math.erfc((v + rho) / math.sqrt(2.0)) for v in root.tolist()])
        dens = np.exp(-0.5 * y * y) / math.sqrt(2.0 * math.pi)
        vals.append(1.0 - math.erfc(q / math.sqrt(2.0)) - math.fsum((ww * dens * tail * root).tolist()))
    rec = _convergence_record("calibrated_phase_coverage", "analytic", "points", [16, 32, 64], vals, 1e-13)
    if not rec.accepted:
        raise ReferenceNotConverged("REFERENCE_NOT_CONVERGED: " + "; ".join(rec.reasons), rec)
    return min(1.0, max(0.0, vals[-1])), rec


def calibrated_phase_ci(a_hat: float, b_hat: float, cov_ab: Any, *, level: float = 0.95) -> PhaseInterval:
    """Calibrated arcsin confidence interval for arg c, c = a + jb: arg c_hat +- arcsin(q s/|c_hat|), the whole
    circle when |c_hat| <= q s, with q = ``calibrated_phase_quantile(level)``. Coverage >= level for EVERY true SNR
    (LIM-104), with equality only in the limit rho -> 0; exact coverage ``calibrated_phase_coverage``.

    It is the narrowest of the intervals of this module that are valid at every SNR for |c_hat|/s below about 12
    (q = 2.267 against 2.448 for ``projected``; ``conditional_phase_ci`` is narrower above). Its price against the
    arcsin interval (valid only from rho = 1.02) is a factor of about q/z = 1.16 in width.

    Units: radians; a, b in amplitude units; cov_ab in amplitude units squared. Convention: C3, C17; s^2 is the
    largest eigenvalue of cov_ab; ``snr_hat`` = |c_hat|/s. Exactness: certified bound (worst case attained, proved
    in ``calibrated_phase_quantile``) for an isotropic covariance known exactly. ``valid`` is False when the
    anisotropy lambda_max/lambda_min - 1 exceeds 1e-3 (the proof needs isotropy). With s estimated from nu degrees
    of freedom the coverage error is O(1/nu) and is not certified.
    """
    C = np.asarray(cov_ab, dtype=np.float64)
    if C.shape != (2, 2):
        raise ValueError("cov_ab must be the 2 x 2 covariance of (a, b) of an interior line")
    q = calibrated_phase_quantile(level)
    ev = np.linalg.eigvalsh(0.5 * (C + C.T))
    if ev[0] <= 0:
        raise ValueError("cov_ab must be positive definite")
    aniso = float(ev[1] / ev[0] - 1.0)
    snr = math.hypot(a_hat, b_hat) / math.sqrt(float(ev[1]))
    est = math.atan2(b_hat, a_hat)
    hw = math.asin(q / snr) if snr > q else math.pi
    valid = aniso <= 1e-3
    reason = "" if valid else f"anisotropy {aniso:.3g} > 1e-3: the coverage proof needs an isotropic covariance"
    return PhaseInterval(est, hw, est - hw, est + hw, level, "calibrated", snr, hw >= math.pi, valid, reason)


# ----------------------------------------------------------------------------------------------- local probes
@dataclass(frozen=True)
class LocalProbeLaw:
    """Exact first two moments of the local-probe noise scale g = (1/(2J)) sum_j z_j' G_jj^-1 z_j, where z_j is the
    WLS estimate of the (a, b) pair of probe frequency j in the joint fit [modelled lines, J probes] of the record
    itself, and G = B B' is the white-noise covariance structure of that fit (sigma^2 = 1). The procedure reports the
    line covariance g G_LL (plan M2.6 section 5.5).

    ``mean`` = E[g] and ``variance`` = Var[g] under the given noise autocovariance (no line at the probes);
    ``satterthwaite_dof`` = 2 mean^2/variance; ``design_dof`` = the same from G alone (what the procedure can compute
    without knowing the noise; equal to ``satterthwaite_dof`` in white noise); ``nominal_dof`` = 2J;
    ``covariance_ratio_min``/``max`` = the extreme eigenvalues of (mean G_LL)^-1 Sigma_LL, Sigma = B C B' the true
    covariance: 1 when the reported covariance is unbiased, above 1 where it is too small;
    ``line_probe_correlation`` = the largest canonical correlation between the line's coefficients and the probe
    coefficients under Sigma (0 means g is independent of the line estimate).

    Units: mean in (signal units)^2 (a variance per sample, as sigma^2), variance in (signal units)^4; the rest
    dimensionless. Convention: stationary Gaussian noise; module conventions. Exactness: exact moments (float64
    evaluation); the chi^2 law with ``satterthwaite_dof`` is a two-moment approximation.
    """

    line: int
    k: int
    n_probes: int
    mean: float
    variance: float
    satterthwaite_dof: float
    design_dof: float
    nominal_dof: int
    covariance_ratio_min: float
    covariance_ratio_max: float
    line_probe_correlation: float


def _probe_form(G: np.ndarray, probes: Sequence[Sequence[int]]) -> np.ndarray:
    """A = blockdiag(G_jj^-1)/(2J) on the probe coordinates (zero elsewhere), so that g = theta' A theta.

    Units: 1/(units of G). Convention: probes are index pairs in layout order. Exactness: float64 2 x 2 inverses.
    """
    A = np.zeros_like(G)
    for idx in probes:
        A[np.ix_(idx, idx)] = np.linalg.inv(G[np.ix_(idx, idx)]) / (2.0 * len(probes))
    return A


def local_probe_law(n: int, fs: Any, freqs: Sequence[Any], weights: Any, line: int, probe_freqs: Sequence[Any],
                    autocovariance: Any) -> LocalProbeLaw:
    """Law of the noise scale estimated from the record itself at probe frequencies near line ``line``, and the
    calibration of the line covariance g G_LL that the local-probe procedure reports, under a given stationary noise
    autocovariance (lags 0 .. N-1). It is the tool that says, for a declared worst-case noise colour, whether the
    procedure may be used or must withhold.

    The model fitted is [freqs, probe_freqs] jointly (the probes are extra regressors, so modelled lines do not leak
    into them). Probes must be interior frequencies (two coefficients each), distinct from every modelled line.
    In white noise mean = sigma^2 and both covariance ratios are 1 exactly. Under coloured noise the ratios measure
    the error of assuming a PSD that is flat across the probe span and across the weighting's main lobe.

    Units: autocovariance in (signal units)^2; frequencies in Hz. Convention: module conventions (C3, midpoint
    weights); stationary Gaussian noise; no signal at the probe frequencies. Exactness: exact moments; float64
    evaluation (relative error <= about (N + 8 p kappa(M)) eps, p counting the probe coefficients).
    """
    n = _check_n(n)
    base, probes = list(freqs), list(probe_freqs)
    if not probes:
        raise ValueError("at least one probe frequency is required")
    allf = base + probes
    L = _line_indices(fs, allf, line)
    if not 0 <= int(line) < len(base):
        raise ValueError("line must index a modelled line, not a probe")
    P = [_line_indices(fs, allf, len(base) + j) for j in range(len(probes))]
    if any(len(idx) != 2 for idx in P):
        raise ValueError("probe frequencies must be interior (0 < f < fs/2)")
    G = wls_covariance(n, fs, allf, weights, 1.0)
    Sigma = wls_covariance_coloured(n, fs, allf, weights, autocovariance)
    A = _probe_form(G, P)
    AS, AG = A @ Sigma, A @ G
    mean = float(np.trace(AS))
    var = 2.0 * float(np.sum(AS * AS.T))
    design = float(np.trace(AG)) ** 2 / float(np.sum(AG * AG.T))
    GL, SL = G[np.ix_(L, L)], Sigma[np.ix_(L, L)]
    ev = np.sort(np.linalg.eigvals(np.linalg.solve(mean * GL, SL)).real)
    flat = [i for idx in P for i in idx]
    corr = _canonical_correlation(Sigma, L, flat)
    return LocalProbeLaw(int(line), len(L), len(P), mean, var, 2.0 * mean * mean / var, design, 2 * len(P),
                         float(ev[0]), float(ev[-1]), corr)


# =============================================================================================== round 6
# Procedure LP (plan M2.6 sections 5.5 and 6.1) as a reference function, its withhold rule, the AR(2) noise model of
# its validation experiment, and the calibrated arcsin phase interval with an estimated noise scale (CQ-28).
# --- SciPy-free distribution functions (gap G1 of docs/M2_6_SHARED_STATISTICS_CATALOGUE.md). Their public home is
# ``dsp_lab.reference.distributions`` (which re-exports them and states conventions and exactness classes); the
# code lives here because tests/analytic/test_reference_estimators.py restricts the imports of this module to NumPy,
# the standard library and ``reference.convergence``, and procedure LP below needs t and F quantiles.
__all__ += [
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
    "noncentral_f_quantile"
]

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


# --- procedure LP

__all__ += [
    "LP_GUARD_BINS", "LP_STEP_BINS", "LP_MAX_PAIRS", "LP_MIN_PAIRS", "LP_EDGE_BINS", "LP_COLOUR_ALPHA",
    "LP_MAX_LINE_PROBE_CORRELATION", "LP_COVERAGE_TOLERANCE", "LP_APPROXIMATE_BELOW_DOF",
    "ar2_autocovariance", "ar2_psd", "local_probe_frequencies", "LocalProbeDesign", "local_probe_design",
    "LocalProbeResult", "local_probe_estimate", "local_probe_predicted_coverage", "LocalProbeDeclaredCheck",
    "local_probe_declared_check",
]

LP_GUARD_BINS = 4            # nearest probe; the round-4 distance at which the hann PSD rule holds to 1.5 %
LP_STEP_BINS = 3             # hann: estimates 3 or more bins apart are uncorrelated in white noise
LP_MAX_PAIRS = 8
LP_MIN_PAIRS = 4             # nu >= 16: the K >= 8 rule of R2 in degrees of freedom
LP_EDGE_BINS = 4             # probes stay this far from 0 and fs/2
LP_COLOUR_ALPHA = 0.001      # PROVISIONAL: the gate's COLOUR_ALPHA, per record test
LP_MAX_LINE_PROBE_CORRELATION = 0.05
LP_COVERAGE_TOLERANCE = 0.005    # "valid" = within level +- 0.005 (LIM-104, PHASE_DELTA_MIN_SNR, E5-P rule P4)
LP_APPROXIMATE_BELOW_DOF = 50.0  # the gate's MIN_NOISE_DOF: below it a result is at most "approximate"


def _check_ar2(a1: float, a2: float, innovation_variance: float) -> tuple[float, float, float]:
    a1, a2, s2 = float(a1), float(a2), float(innovation_variance)
    if not (abs(a2) < 1.0 and a1 + a2 < 1.0 and a2 - a1 < 1.0):
        raise ValueError("AR(2) needs a stationary pair: |a2| < 1, a1 + a2 < 1, a2 - a1 < 1")
    if not s2 > 0:
        raise ValueError("innovation_variance must be > 0")
    return a1, a2, s2


def ar2_autocovariance(n_lags: int, a1: float, a2: float, innovation_variance: float = 1.0) -> np.ndarray:
    """Autocovariance r[k], k = 0 .. n_lags - 1, of the stationary AR(2) process
    e[n] = a1 e[n-1] + a2 e[n-2] + u[n], u white with variance ``innovation_variance``:
    r[0] = s_u^2 (1 - a2)/((1 + a2)((1 - a2)^2 - a1^2)), r[1] = a1 r[0]/(1 - a2), r[k] = a1 r[k-1] + a2 r[k-2]
    (Yule-Walker). Complex poles rho e^{+-j w0} correspond to a1 = 2 rho cos w0, a2 = -rho^2 (a resonance at w0).

    Units: (signal units)^2; lags in samples. Convention: stationary start. Exactness: exact closed form for r[0],
    r[1]; the recursion is the stable (decaying) direction, float64 relative error of a few ulp per lag relative to
    r[0].
    """
    n_lags = _check_n(n_lags)
    a1, a2, s2 = _check_ar2(a1, a2, innovation_variance)
    r = np.empty(max(n_lags, 2), dtype=np.float64)
    r[0] = s2 * (1.0 - a2) / ((1.0 + a2) * ((1.0 - a2) ** 2 - a1 * a1))
    r[1] = a1 * r[0] / (1.0 - a2)
    for k in range(2, n_lags):
        r[k] = a1 * r[k - 1] + a2 * r[k - 2]
    return r[:n_lags]


def ar2_psd(nu: Any, a1: float, a2: float, innovation_variance: float = 1.0) -> np.ndarray:
    """Two-sided PSD of the AR(2) process per unit normalised frequency,
    S(nu) = s_u^2/|1 - a1 e^{-j 2 pi nu} - a2 e^{-j 4 pi nu}|^2, so that int_{-1/2}^{1/2} S d nu = r[0].

    Units: (signal units)^2 per cycle/sample; nu in cycles per sample. Convention: as ``ar2_autocovariance``.
    Exactness: exact closed form; float64 evaluation.
    """
    a1, a2, s2 = _check_ar2(a1, a2, innovation_variance)
    w = 2.0 * math.pi * np.asarray(nu, dtype=np.float64)
    return s2 / np.abs(1.0 - a1 * np.exp(-1j * w) - a2 * np.exp(-2j * w)) ** 2


def local_probe_frequencies(n: int, fs: Any, freqs: Sequence[Any], line: int, *, guard_bins: int = LP_GUARD_BINS,
                            step_bins: int = LP_STEP_BINS, max_pairs: int = LP_MAX_PAIRS,
                            edge_bins: int = LP_EDGE_BINS) -> list[tuple[Fraction, Fraction]]:
    """Step 1 of procedure LP: the symmetric probe pairs (upper, lower) = f_L +- (guard + i step) fs/N, i = 0 ..
    max_pairs - 1, innermost first. A pair is dropped (both members) when either member is within ``edge_bins`` bins
    of 0 or fs/2, or within ``guard_bins`` bins of another modelled line.

    Units: Hz (exact Fractions). Convention: C2 (frequencies in [0, fs/2]); bins are fs/N. Exactness: exact.
    """
    n = _check_n(n)
    nus = _normalised(fs, freqs)
    if not 0 <= int(line) < len(nus):
        raise ValueError("line must index a modelled line")
    if min(guard_bins, step_bins, max_pairs) < 1 or edge_bins < 0:
        raise ValueError("guard, step and max_pairs must be >= 1 and edge >= 0")
    fsq, b0 = _as_fraction(fs, "fs"), nus[int(line)] * n
    others = [nu * n for i, nu in enumerate(nus) if i != int(line)]
    pairs = []
    for i in range(int(max_pairs)):
        off = guard_bins + i * step_bins
        up, lo = b0 + off, b0 - off
        if lo < edge_bins or up > Fraction(n, 2) - edge_bins:
            continue
        if any(abs(p - o) < guard_bins for p in (up, lo) for o in others):
            continue
        pairs.append((up * fsq / n, lo * fsq / n))
    return pairs


@dataclass(frozen=True, eq=False)
class LocalProbeDesign:
    """Everything procedure LP derives from the design alone (no data): the probe layout, the joint estimator, the
    white-structure blocks, the design-only degrees of freedom, the critical values of the interval and of the three
    record tests, and the structural withhold verdict.

    ``status`` is "computable" or "withheld"; ``reasons`` lists the structural rules that withhold (fewer than
    ``LP_MIN_PAIRS`` pairs; rectangular weights; white-noise line-probe canonical correlation above
    ``LP_MAX_LINE_PROBE_CORRELATION``; N - 2p' < 50). When withheld for lack of pairs the numerical fields are empty.
    ``slope_bounds`` and ``curvature_bounds`` are the two-sided critical values (lower, upper) of the F ratios at
    ``colour_alpha``; ``contamination_bound`` is the F(2, 2J - 2) critical value at colour_alpha/J.

    Units: frequencies in Hz; ``estimator`` in 1/sample (theta = estimator @ x); G blocks dimensionless (variance of
    theta per unit sigma^2). Convention: module conventions; probes ordered pair by pair (upper, lower), innermost
    first. Exactness: exact layout; float64 linear algebra; critical values as ``reference.distributions``.
    """

    n: int
    line: int
    level: float
    colour_alpha: float
    pairs: tuple[tuple[Fraction, Fraction], ...]
    status: str
    reasons: tuple[str, ...]
    estimator: np.ndarray | None = None
    line_rows: tuple[int, ...] = ()
    probe_rows: tuple[tuple[int, int], ...] = ()
    g_line: np.ndarray | None = None
    probe_inverses: tuple[np.ndarray, ...] = ()
    nominal_dof: int = 0
    design_dof: float = 0.0
    line_probe_correlation: float = 0.0
    t_critical: float = math.nan
    slope_bounds: tuple[float, float] = (math.nan, math.nan)
    curvature_bounds: tuple[float, float] = (math.nan, math.nan)
    curvature_inner_pairs: int = 0
    contamination_bound: float = math.nan
    joint_freqs: tuple[Any, ...] = ()
    fs: Any = 1
    weights: Any = "hann"


def local_probe_design(n: int, fs: Any, freqs: Sequence[Any], weights: Any, line: int, *, level: float = 0.95,
                       colour_alpha: float = LP_COLOUR_ALPHA, guard_bins: int = LP_GUARD_BINS,
                       step_bins: int = LP_STEP_BINS, max_pairs: int = LP_MAX_PAIRS,
                       edge_bins: int = LP_EDGE_BINS) -> LocalProbeDesign:
    """Steps 1, 2 and 5 of procedure LP for an interior line: probe layout, joint fit [modelled lines, probes] with
    the measurement's own weights, design-only dof nu = (tr A G_PP)^2/tr((A G_PP)^2), and the critical values
    t_{nu,(1+level)/2}; F(J, J) two-sided at ``colour_alpha`` (slope: upper against lower probes);
    F(4 m_i, 4 (m - m_i)) two-sided (curvature: inner m_i = m // 2 pairs against the outer ones);
    F(2, 2J - 2) at colour_alpha/J (contamination: one probe against the rest).

    Units: Hz; level and colour_alpha are probabilities. Convention: module conventions; the line must be interior
    (two coefficients). Exactness: exact layout; float64 estimator (as ``wls_covariance``); quantiles by bisection.
    """
    n = _check_n(n)
    if not 0.0 < level < 1.0 or not 0.0 < colour_alpha < 1.0:
        raise ValueError("level and colour_alpha must be in (0, 1)")
    base = list(freqs)
    if len(_line_indices(fs, base, line)) != 2:
        raise ValueError("procedure LP needs an interior line (0 < f < fs/2)")
    pairs = tuple(local_probe_frequencies(n, fs, base, line, guard_bins=guard_bins, step_bins=step_bins,
                                          max_pairs=max_pairs, edge_bins=edge_bins))
    reasons = []
    if len(pairs) < LP_MIN_PAIRS:
        reasons.append(f"{len(pairs)} symmetric probe pairs survive, fewer than {LP_MIN_PAIRS}")
        return LocalProbeDesign(n, int(line), level, colour_alpha, pairs, "withheld", tuple(reasons))
    if _resolve_weights(weights, n).label == "rectangular":
        reasons.append("rectangular weights: the local PSD rule fails (R2)")
    probes = [f for pair in pairs for f in pair]
    allf = base + probes
    _, _, B = _estimator_matrix(n, fs, allf, weights)
    G = B @ B.T
    L = _line_indices(fs, allf, line)
    P = [tuple(_line_indices(fs, allf, len(base) + j)) for j in range(len(probes))]
    A = _probe_form(G, P)
    AG = A @ G
    design = float(np.trace(AG)) ** 2 / float(np.sum(AG * AG.T))
    corr = _canonical_correlation(G, L, [i for idx in P for i in idx])
    if corr > LP_MAX_LINE_PROBE_CORRELATION:
        reasons.append(f"line-probe canonical correlation {corr:.3g} > {LP_MAX_LINE_PROBE_CORRELATION}")
    if n - B.shape[0] < 50:
        reasons.append(f"N - 2p' = {n - B.shape[0]} < 50")
    m, J = len(pairs), 2 * len(pairs)
    mi = m // 2
    half = 0.5 * colour_alpha
    return LocalProbeDesign(
        n, int(line), level, colour_alpha, pairs, "withheld" if reasons else "computable", tuple(reasons),
        estimator=B, line_rows=tuple(L), probe_rows=tuple(P), g_line=G[np.ix_(L, L)].copy(),
        probe_inverses=tuple(np.linalg.inv(G[np.ix_(idx, idx)]) for idx in P), nominal_dof=2 * J,
        design_dof=design, line_probe_correlation=corr, t_critical=t_isf(0.5 * (1.0 - level), design),
        slope_bounds=(f_quantile(half, J, J), f_isf(half, J, J)),
        curvature_bounds=(f_quantile(half, 4 * mi, 4 * (m - mi)), f_isf(half, 4 * mi, 4 * (m - mi))),
        curvature_inner_pairs=mi, contamination_bound=f_isf(colour_alpha / J, 2, 2 * J - 2),
        joint_freqs=tuple(allf), fs=fs, weights=weights)


@dataclass(frozen=True, eq=False)
class LocalProbeResult:
    """Output of procedure LP for one record. ``status``: "withheld" (the numbers are observations only: no interval,
    no detection, no non-detection; withheld is never absence), "approximate" (dof below
    ``LP_APPROXIMATE_BELOW_DOF``) or "permitted". ``reasons`` names every rule that withheld.

    ``noise_scale`` = g_hat (a variance per sample); ``covariance`` = g_hat G_LL of (a, b);
    ``amplitude_half_width`` = t_nu sqrt(g_hat d'G_LL d), d = (a, b)/|c_hat|; ``detection_f`` =
    theta_L' cov^-1 theta_L/2 ~ F(2, nu) without a line. ``slope_ratio``, ``curvature_ratio``,
    ``contamination_ratio`` are the three record-test statistics and ``*_rejects`` their verdicts.

    Units: a, b, amplitude in signal units; covariance and noise_scale in (signal units)^2; ratios dimensionless.
    Convention: C3 (c = a + jb, cosine phase), C17. Exactness: float64 evaluation of the stated formulas; the t and F
    laws hold under the flat-PSD and independence conditions of plan section 5.5 (two-moment dof otherwise).
    """

    status: str
    reasons: tuple[str, ...]
    a: float
    b: float
    amplitude: float
    noise_scale: float
    covariance: np.ndarray
    dof: float
    amplitude_half_width: float
    amplitude_low: float
    amplitude_high: float
    detection_f: float
    slope_ratio: float
    curvature_ratio: float
    contamination_ratio: float
    slope_rejects: bool
    curvature_rejects: bool
    contamination_rejects: bool


def _probe_quadratics(theta: np.ndarray, design: LocalProbeDesign) -> np.ndarray:
    """q_j = z_j' G_jj^-1 z_j for each probe (chi^2_2 times the local noise level when no line is at the probe).

    Units: (signal units)^2. Convention: probe order of the design. Exactness: float64.
    """
    return np.array([float(theta[list(idx)] @ inv @ theta[list(idx)])
                     for idx, inv in zip(design.probe_rows, design.probe_inverses)])


def local_probe_estimate(x: Any, design: LocalProbeDesign) -> LocalProbeResult:
    """Steps 2 to 6 of procedure LP for one record x of N samples and a design from ``local_probe_design``: the
    joint WLS fit, the local noise scale g_hat = (1/(2J)) sum_j q_j, the reported covariance g_hat G_LL, the
    delta-method amplitude interval with the t quantile of the design dof, and the three withholding tests.

    The numbers are returned whatever the status; a caller must not form a claim from a "withheld" result.

    Units: x in signal units. Convention: sample 0 is time zero (C3, C17). Exactness: see ``LocalProbeResult``.
    """
    if design.estimator is None:
        raise ValueError("the design has no probes (withheld for lack of pairs): nothing can be estimated")
    xv = np.asarray(x, dtype=np.float64)
    if xv.shape != (design.n,) or not np.all(np.isfinite(xv)):
        raise ValueError(f"x must be a finite 1-D record of {design.n} samples")
    theta = design.estimator @ xv
    q = _probe_quadratics(theta, design)
    J = q.size
    m = J // 2
    g = float(np.sum(q)) / (2.0 * J)
    ab = theta[list(design.line_rows)]
    amp = float(math.hypot(ab[0], ab[1]))
    cov = g * design.g_line
    d = ab / amp if amp > 0 else np.array([1.0, 0.0])
    hw = design.t_critical * math.sqrt(max(0.0, float(d @ cov @ d)))
    det = float(ab @ np.linalg.solve(cov, ab)) / 2.0 if g > 0 else math.inf
    up, lo = float(np.sum(q[0::2])), float(np.sum(q[1::2]))
    mi = design.curvature_inner_pairs
    inner, outer = float(np.sum(q[:2 * mi])) / (4.0 * mi), float(np.sum(q[2 * mi:])) / (4.0 * (m - mi))
    slope = up / lo if lo > 0 else math.inf
    curv = inner / outer if outer > 0 else math.inf
    rest = (float(np.sum(q)) - q) / (2.0 * J - 2.0)
    contam = float(np.max(np.where(rest > 0, 0.5 * q / np.where(rest > 0, rest, 1.0), np.inf)))
    s_rej = not design.slope_bounds[0] <= slope <= design.slope_bounds[1]
    c_rej = not design.curvature_bounds[0] <= curv <= design.curvature_bounds[1]
    k_rej = contam > design.contamination_bound
    reasons = list(design.reasons)
    if s_rej:
        reasons.append("slope test rejects: the PSD differs between the upper and lower probes")
    if c_rej:
        reasons.append("curvature test rejects: the PSD differs between the inner and outer probes")
    if k_rej:
        reasons.append("contamination test rejects: a probe holds a line or a narrow feature")
    if reasons:
        status = "withheld"
    else:
        status = "approximate" if design.design_dof < LP_APPROXIMATE_BELOW_DOF else "permitted"
    return LocalProbeResult(status, tuple(reasons), float(ab[0]), float(ab[1]), amp, g, cov, design.design_dof, hw,
                            amp - hw, amp + hw, det, slope, curv, contam, s_rej, c_rej, k_rej)


def local_probe_predicted_coverage(kappa: float, satterthwaite_dof: float, design_dof: float,
                                   level: float = 0.95) -> float:
    """Coverage of the LP interval theta_hat +- t_{nu_d,(1+level)/2} sqrt(g_hat G) in a coefficient direction whose
    true variance is kappa times the reported one in expectation, when g_hat ~ E[g_hat] chi^2_{nu_s}/nu_s
    independently of the line estimate: the pivot is sqrt(kappa) T_{nu_s}, so

        c = 1 - 2 P(T_{nu_s} > t_{nu_d,(1+level)/2}/sqrt(kappa)).

    kappa = 1 and nu_s = nu_d give ``level`` exactly. This is the formula of the pre-registered withhold rule W2
    (plan section 6.1).

    Units: probability. Convention: kappa = true/reported variance (``LocalProbeLaw.covariance_ratio_*``).
    Exactness: exact under the stated law; the chi^2 law of g_hat is a two-moment approximation in coloured noise.
    """
    if not (kappa > 0 and satterthwaite_dof > 0 and design_dof > 0 and 0.0 < level < 1.0):
        raise ValueError("kappa and the dof must be > 0 and level in (0, 1)")
    tcrit = t_isf(0.5 * (1.0 - level), design_dof)
    return 1.0 - 2.0 * t_sf(tcrit / math.sqrt(kappa), satterthwaite_dof)


@dataclass(frozen=True)
class LocalProbeDeclaredCheck:
    """Verdict of the design-level withhold rule of procedure LP for a declared noise autocovariance (rule 5 of plan
    section 5.5 with the tolerance fixed in section 6.1): ``withhold`` is True when the structural design is
    withheld, or the line-probe canonical correlation under the declared noise exceeds
    ``LP_MAX_LINE_PROBE_CORRELATION``, or the predicted coverage at either extreme calibration ratio is outside
    level +- ``LP_COVERAGE_TOLERANCE``. ``law`` is None when the design has no probes.

    Units: probabilities. Convention: ratios are true/reported. Exactness: exact moments; two-moment coverage.
    """

    withhold: bool
    reasons: tuple[str, ...]
    law: LocalProbeLaw | None
    coverage_at_ratio_min: float
    coverage_at_ratio_max: float


def local_probe_declared_check(design: LocalProbeDesign, autocovariance: Any) -> LocalProbeDeclaredCheck:
    """Apply the design-level withhold rule to a declared stationary noise autocovariance (lags 0 .. N - 1), using
    the exact ``local_probe_law`` of the design's joint fit and ``local_probe_predicted_coverage``.

    Units: autocovariance in (signal units)^2. Convention: the declared noise is the worst case the device class
    allows; the rule is two-sided (an interval that is much too wide is also withheld). Exactness: as the law.
    """
    reasons = list(design.reasons)
    if design.estimator is None:
        return LocalProbeDeclaredCheck(True, tuple(reasons), None, math.nan, math.nan)
    nbase = len(design.joint_freqs) - 2 * len(design.pairs)
    law = local_probe_law(design.n, design.fs, design.joint_freqs[:nbase], design.weights, design.line,
                          design.joint_freqs[nbase:], autocovariance)
    if law.line_probe_correlation > LP_MAX_LINE_PROBE_CORRELATION:
        reasons.append(f"line-probe canonical correlation {law.line_probe_correlation:.3g} under the declared noise")
    cmin = local_probe_predicted_coverage(law.covariance_ratio_min, law.satterthwaite_dof, law.design_dof, design.level)
    cmax = local_probe_predicted_coverage(law.covariance_ratio_max, law.satterthwaite_dof, law.design_dof, design.level)
    for c, which in ((cmin, "min"), (cmax, "max")):
        if abs(c - design.level) > LP_COVERAGE_TOLERANCE:
            reasons.append(f"predicted coverage {c:.4f} at covariance_ratio_{which} is outside "
                           f"{design.level} +- {LP_COVERAGE_TOLERANCE}")
    return LocalProbeDeclaredCheck(bool(reasons), tuple(reasons), law, cmin, cmax)


# ----------------------------------------------------------------------- calibrated arcsin, estimated noise scale
__all__ += ["calibrated_phase_quantile_estimated_scale", "calibrated_phase_coverage_estimated_scale",
            "calibrated_phase_ci_estimated_scale"]


def _calibration_defect_t(q: float, nu: float, alpha: float) -> float:
    """2 P(T_nu > q) + (1 + q^2/nu)^(-nu/2) - 2 alpha: twice the worst-case miss probability of the arcsin interval
    with multiplier q and a noise scale estimated with nu degrees of freedom, minus twice alpha. Decreasing in q.
    Tends to ``_calibration_defect`` as nu -> infinity.

    Units: probability. Convention: q >= 0, nu > 0. Exactness: closed form; the t tail as ``distributions.t_sf``.
    """
    return 2.0 * t_sf(q, nu) + math.exp(-0.5 * nu * math.log1p(q * q / nu)) - 2.0 * alpha


def calibrated_phase_quantile_estimated_scale(nu: float, level: float = 0.95) -> float:
    """The multiplier q_nu of the calibrated arcsin phase interval arg c_hat +- arcsin(q_nu s_hat/|c_hat|) when the
    noise scale s_hat is ESTIMATED with nu degrees of freedom: the root of

        2 P(T_nu > q) + (1 + q^2/nu)^(-nu/2) = 2 (1 - level).

    Derivation (CQ-28). Model: c_hat = c + s (n_1 + j n_2), n_i independent N(0, 1); nu s_hat^2/s^2 ~ chi^2_nu,
    independent of c_hat. Given U = s_hat/s = u the interval is the known-scale arcsin interval with multiplier q u,
    whose miss probability at true SNR rho is 2 Phi(-qu) + int_{-qu}^{qu} phi(y) Phi(-sqrt(q^2u^2 - y^2) - rho) dy
    (``calibrated_phase_quantile``): decreasing in rho for every u, with limit Phi(-qu) + exp(-q^2u^2/2)/2 as
    rho -> 0. The unconditional miss probability is the mixture over U, hence also decreasing in rho, and

        sup_rho P(miss) = E[Phi(-qU)] + E[exp(-q^2 U^2/2)]/2 = P(T_nu > q) + (1 + q^2/nu)^(-nu/2)/2,

    because Phi(-qU) = P(Z < -qU | U) with Z/U ~ T_nu, and E exp(-t chi^2_nu) = (1 + 2t)^(-nu/2) at t = q^2/(2 nu).
    The supremum is approached as rho -> 0 and is set to 1 - level. q_nu decreases to the known-scale value 2.2668
    as nu -> infinity (level 0.95: 2.3661 at nu = 32, 2.4732 at nu = 16, 3.3231 at nu = 4, 16.34 at nu = 1).

    Units: dimensionless (multiples of s_hat). Convention: isotropic covariance s^2 I; nu real >= 1 (Satterthwaite
    values allowed; the chi^2 law is then a two-moment approximation and the bound is not certified). Exactness:
    certified bound by the proof above (worst case attained in the limit) when the model holds exactly; exact
    equation, bisection to float64 on the conservative (larger) side; t tail converged with record.
    """
    nu = float(nu)
    if not (nu >= 1.0 and math.isfinite(nu)):
        raise ValueError("nu must be finite and >= 1")
    if not 0.0 < level < 1.0:
        raise ValueError("level must be in (0, 1)")
    key = (nu, float(level))
    if key not in _QUANTILE_T_CACHE:
        if len(_QUANTILE_T_CACHE) >= 256:
            _QUANTILE_T_CACHE.clear()
        _QUANTILE_T_CACHE[key] = _solve_calibrated_quantile_t(nu, float(level))
    return _QUANTILE_T_CACHE[key]


_QUANTILE_T_CACHE: dict[tuple[float, float], float] = {}     # a pure function of (nu, level): memoised, at most 256


def _solve_calibrated_quantile_t(nu: float, level: float) -> float:
    """The bisection of ``calibrated_phase_quantile_estimated_scale`` (which validates the arguments and memoises).

    Units: dimensionless. Convention: as the public function. Exactness: bisection to float64, conservative side.
    """
    alpha = 1.0 - level
    lo, hi = 0.0, 4.0
    while _calibration_defect_t(hi, nu, alpha) > 0.0:
        lo, hi = hi, 2.0 * hi
        if hi > 1e12:
            raise ValueError("level too close to 1 for this nu")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid <= lo or mid >= hi:
            break
        if _calibration_defect_t(mid, nu, alpha) > 0.0:
            lo = mid
        else:
            hi = mid
    return hi


def _arcsin_miss(q: np.ndarray, rho: float) -> np.ndarray:
    """Miss probability of the known-scale arcsin interval with multiplier q (array) at true SNR rho:
    2 Phi(-q) + int_{-q}^{q} phi(y) Phi(-sqrt(q^2 - y^2) - rho) dy, by y = q sin t, 8 panels x 32 Gauss-Legendre
    nodes (the integrand is analytic in t; the round-5 record of ``calibrated_phase_coverage`` shows 1e-13 at 16).

    Units: probability. Convention: s = 1. Exactness: converged (fixed rule; see ``calibrated_phase_coverage``).
    """
    edges = np.linspace(-0.5 * math.pi, 0.5 * math.pi, 9)
    half = 0.5 * (edges[1:] - edges[:-1])
    t, w = np.polynomial.legendre.leggauss(32)
    tt = (half[:, None] * t[None, :] + 0.5 * (edges[1:] + edges[:-1])[:, None]).ravel()
    ww = (half[:, None] * w[None, :]).ravel()
    sin_t, cos_t = np.sin(tt), np.cos(tt)
    out = np.empty(q.size)
    root2, norm = math.sqrt(2.0), 1.0 / math.sqrt(2.0 * math.pi)
    for i, qi in enumerate(q.tolist()):
        tail = np.array([0.5 * math.erfc((qi * c + rho) / root2) for c in cos_t.tolist()])
        dens = np.exp(-0.5 * (qi * sin_t) ** 2) * norm
        out[i] = math.erfc(qi / root2) + float(np.sum(ww * dens * tail * qi * cos_t))
    return out


def calibrated_phase_coverage_estimated_scale(snr: float, nu: float, level: float = 0.95) -> tuple[float, Any]:
    """Coverage of the estimated-scale calibrated arcsin interval at true SNR rho = |c|/s:
    1 - int_0^inf f_U(u) miss(q_nu u, rho) du, f_U the density of U = sqrt(chi^2_nu/nu),
    f_U(u) = 2 (nu/2)^(nu/2)/Gamma(nu/2) u^(nu-1) exp(-nu u^2/2). Equals ``level`` in the limit rho -> 0 (the value
    returned at snr = 0), increases with rho and tends to 1 - 2 P(T_nu > q_nu).

    The u integral runs over [0, 1 + 9 sqrt(2/nu)] (the density beyond is below 1e-17 of its mass for nu >= 1) in 32
    uniform panels of v = u^(1/4) (the integrand is then proportional to v^(4 nu - 1), at least three times
    differentiable at 0 for any nu >= 1, and the nodes cluster where, for small nu, it varies on the scale 1/q_nu),
    8, 16, 32 Gauss-Legendre nodes each. Returns (coverage, ConvergenceRecord).

    Units: snr dimensionless. Convention: as ``calibrated_phase_quantile_estimated_scale``; nu >= 1. Exactness:
    converged with record (declared 1e-9; smoothness class C^3 or better in the integration variable). For nu above
    about 2000 the density of U is narrower than the panels and the function raises ReferenceNotConverged instead
    of returning an unconverged value (use ``calibrated_phase_coverage`` there: q_nu is within 2e-4 of q).
    """
    if snr < 0:
        raise ValueError("snr must be >= 0")
    nu = float(nu)
    q = calibrated_phase_quantile_estimated_scale(nu, level)
    logc = math.log(2.0) + 0.5 * nu * math.log(0.5 * nu) - math.lgamma(0.5 * nu)
    edges = np.linspace(0.0, (1.0 + 9.0 * math.sqrt(2.0 / nu)) ** 0.25, 33)        # in v, u = v^4
    half = 0.5 * (edges[1:] - edges[:-1])
    vals = []
    for npts in (8, 16, 32):
        t, w = np.polynomial.legendre.leggauss(npts)
        v = (half[:, None] * t[None, :] + 0.5 * (edges[1:] + edges[:-1])[:, None]).ravel()
        u, wu = v ** 4, (half[:, None] * w[None, :]).ravel() * 4.0 * v ** 3
        dens = np.exp(logc + (nu - 1.0) * np.log(u) - 0.5 * nu * u * u)
        vals.append(1.0 - math.fsum((wu * dens * _arcsin_miss(q * u, float(snr))).tolist()))
    rec = _convergence_record("calibrated_phase_coverage_estimated_scale", "C^3", "points", [8, 16, 32], vals, 1e-9)
    if not rec.accepted:
        raise ReferenceNotConverged("REFERENCE_NOT_CONVERGED: " + "; ".join(rec.reasons), rec)
    return min(1.0, max(0.0, vals[-1])), rec


def calibrated_phase_ci_estimated_scale(a_hat: float, b_hat: float, cov_ab: Any, nu: float, *,
                                        level: float = 0.95) -> PhaseInterval:
    """Calibrated arcsin confidence interval for arg c, c = a + jb, when ``cov_ab`` is an ESTIMATED covariance
    s_hat^2 I with nu degrees of freedom (for example g_hat G_LL of procedure LP, or a residual-based covariance):
    arg c_hat +- arcsin(q_nu s_hat/|c_hat|), the whole circle when |c_hat| <= q_nu s_hat, with
    q_nu = ``calibrated_phase_quantile_estimated_scale(nu, level)``. Coverage >= level at EVERY true SNR; exact
    coverage ``calibrated_phase_coverage_estimated_scale``. The method label is "calibrated_t".

    Units: radians; a, b in amplitude units; cov_ab in amplitude units squared. Convention: C3, C17; s_hat^2 is the
    largest eigenvalue of cov_ab; ``snr_hat`` = |c_hat|/s_hat. Exactness: certified bound (proof in
    ``calibrated_phase_quantile_estimated_scale``) under its model: isotropic covariance known up to the scale,
    nu s_hat^2/s^2 ~ chi^2_nu exactly and independent of c_hat. ``valid`` is False when the anisotropy
    lambda_max/lambda_min - 1 exceeds 1e-3. With a Satterthwaite nu, or a scale that is not independent of the
    estimate (hann residual mode, LIM-101), the bound is NOT certified; that is the caller's condition to state.
    """
    C = np.asarray(cov_ab, dtype=np.float64)
    if C.shape != (2, 2):
        raise ValueError("cov_ab must be the 2 x 2 covariance of (a, b) of an interior line")
    q = calibrated_phase_quantile_estimated_scale(nu, level)
    ev = np.linalg.eigvalsh(0.5 * (C + C.T))
    if ev[0] <= 0:
        raise ValueError("cov_ab must be positive definite")
    aniso = float(ev[1] / ev[0] - 1.0)
    snr = math.hypot(a_hat, b_hat) / math.sqrt(float(ev[1]))
    est = math.atan2(b_hat, a_hat)
    hw = math.asin(q / snr) if snr > q else math.pi
    valid = aniso <= 1e-3
    reason = "" if valid else f"anisotropy {aniso:.3g} > 1e-3: the coverage proof needs an isotropic covariance"
    return PhaseInterval(est, hw, est - hw, est + hw, level, "calibrated_t", snr, hw >= math.pi, valid, reason)
