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
