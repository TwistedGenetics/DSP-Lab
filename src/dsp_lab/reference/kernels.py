"""Independent reference: interpolation and fractional-delay kernels (contract C16; owner: M2.4 workstream, C13).

INDEPENDENCE RULE (C10, C13): this module imports only NumPy and the standard library. It never imports
``dsp_lab.analysis``, ``dsp_lab.runner``, ``dsp_lab.signals`` or SciPy, and it never calls an FFT: every spectrum
is a closed form, a direct summation of declared taps, a Gauss-Legendre quadrature with an a-priori remainder bound,
or exact rational arithmetic (``fractions.Fraction``). Folding at an output rate is NOT done here; it belongs to
``reference/folding.py`` (integration authority, C13).

Conventions used throughout (docs/MATHEMATICAL_CONTRACTS.md):

* Frequencies (C2, C15). ``nu`` is a normalised frequency in cycles per sample of a stated rate:
  - ``nu`` (table or input rate): nu = f / fs_in, so a continuous kernel spectrum K(nu) has its images at the
    integers (multiples of the table rate);
  - ``nu_high``: nu_high = f / (L fs_in), cycles per high-rate sample (coordinate ``_high_rate_samples``);
  - single-rate fractional-delay filters use nu = f / fs (fs_in = fs_out).
  Inputs may be float arrays or exact rationals (``int`` / ``Fraction``, scalars or sequences). Rational inputs are
  reduced exactly in integer arithmetic; float inputs are reduced exactly by subtracting the nearest integer (exact
  in binary64 for |x| < 2**52) and, for products j*nu, by a Veltkamp split (P12: exact argument reduction near pi).
* Time origin (C15, C17). t = 0 is input (table) sample 0; high-rate sample n_hi sits at t = n_hi / (L fs_in);
  output sample n_out at t = n_out M / (L fs_in). A discrete kernel with taps h[j] on j = j0 ... j0 + len(h) - 1 has
  H(nu) = sum_j h[j - j0] exp(-j 2 pi nu j): its phase is referenced to index j = 0, not to the first tap.
* Phase (C3, C17). Spectra are complex with the engineering sign exp(-j omega t). A line is the complex amplitude c
  in Re{c exp(j 2 pi f t)} (cosine phase, peak amplitude |c|). Nothing here returns a wrapped phase except
  ``thiran_phase_delay`` (a delay, continuous in nu by construction).
* Exactness classes (C10): **exact** (closed form or exact rational result; the float evaluation is at rounding
  level, with an a-priori bound where stated); **certified bound** (an enclosure with an a-priori remainder, valid
  under the floating-point model stated in the function); **converged with record** (not used by any function here:
  every numerical step has an a-priori bound instead of successive differences). Each docstring states the
  smoothness class of the kernel or integrand (P6).

Floating-point model for the a-priori bounds: IEEE 754 binary64 with round-to-nearest, unit roundoff u = 2**-53;
gamma_k = k u / (1 - k u) (Higham, *Accuracy and Stability of Numerical Algorithms*, 2nd ed., SIAM 2002, sec. 3.1);
NumPy sin/cos on |x| <= pi/4 with error <= 4 ulp (assumption, inflated to 16 u in the certificate).

Provenance of the formulas (no text or code copied; every formula re-derived and verified numerically in
``tests/analytic/test_reference_kernels.py`` and ``scripts/research/m2_4/``):
* hold and triangle spectra, Dirichlet forms: geometric series (Oppenheim and Schafer, Discrete-Time Signal
  Processing, 3rd ed., 2010);
* Keys cubic kernel: R. G. Keys, IEEE Trans. ASSP 29(6), 1981; spectrum closed form as analysed by S. K. Park and
  R. A. Schowengerdt, CVGIP 23(3), 1983 (form verified here against quadrature: M2.4 KS-1, M2.6 V-WT-2);
* Lagrange fractional delay and Thiran all-pass: T. I. Laakso et al., IEEE Signal Processing Magazine 13(1), 1996;
  J.-P. Thiran, IEEE Trans. Circuit Theory 18(6), 1971 (closed form equal to the exact rational solution of the
  Taylor system, M2.4 FD-4x);
* Farrow structure: C. W. Farrow, ISCAS 1988; centred variable as in M2.4 FD-5;
* L/M image components: M2.4 plan R3 REF-LM-MAP (derived from the polyphase identity);
* Bernstein's inequality for trigonometric polynomials: P. Borwein and T. Erdelyi, Polynomials and Polynomial
  Inequalities, Springer GTM 161, 1995;
* Gauss-Legendre remainder: standard (e.g. Abramowitz and Stegun 25.4.30).

The module is deterministic: no randomness, no threads, fixed summation orders.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Sequence

import numpy as np

__all__ = [
    "EXACTNESS",
    "hold_continuous_response",
    "hold_discrete_response",
    "hold_taps",
    "linear_continuous_response",
    "linear_discrete_response",
    "linear_taps",
    "keys_kernel",
    "keys_taps",
    "keys_continuous_response",
    "keys_quadrature_remainder_bound",
    "KEYS_QUADRATURE_SWITCH_NU",
    "lagrange_fd_coefficients",
    "lagrange_fd_coefficients_exact",
    "lagrange_fd_response",
    "fir_response",
    "thiran_coefficients",
    "thiran_coefficients_exact",
    "thiran_response",
    "thiran_phase_delay",
    "thiran_group_delay",
    "farrow_lagrange_matrix_exact",
    "farrow_lagrange_matrix",
    "farrow_lagrange_filter",
    "ImageComponent",
    "ImageComponentSet",
    "lm_image_components",
    "CertifiedPowerBound",
    "certified_power_bound",
]

_U = 2.0 ** -53                     # unit roundoff, binary64
_SPLIT = 134217729.0                # 2**27 + 1, Veltkamp splitter
_MAX_REDUCE = 2.0 ** 52             # |x| below this: x - rint(x) is exact
_MAX_SPLIT_INDEX = 2 ** 26          # |j| below this: j * hi is exact after the split
KEYS_QUADRATURE_SWITCH_NU = 0.5     # |nu| < this: quadrature; otherwise the closed form
_KEYS_NODES = 16                    # Gauss-Legendre nodes per unit piece

#: Exactness class of every public function (C10). Values: "exact", "certified bound".
EXACTNESS: dict[str, str] = {
    "hold_continuous_response": "exact",
    "hold_discrete_response": "exact",
    "hold_taps": "exact",
    "linear_continuous_response": "exact",
    "linear_discrete_response": "exact",
    "linear_taps": "exact",
    "keys_kernel": "exact",
    "keys_taps": "exact",
    "keys_continuous_response": "exact (|nu| >= 1/2); certified bound (|nu| < 1/2, a-priori quadrature remainder)",
    "keys_quadrature_remainder_bound": "certified bound",
    "lagrange_fd_coefficients": "exact",
    "lagrange_fd_coefficients_exact": "exact",
    "lagrange_fd_response": "exact",
    "fir_response": "exact",
    "thiran_coefficients": "exact",
    "thiran_coefficients_exact": "exact",
    "thiran_response": "exact",
    "thiran_phase_delay": "exact",
    "thiran_group_delay": "exact",
    "farrow_lagrange_matrix_exact": "exact",
    "farrow_lagrange_matrix": "exact",
    "farrow_lagrange_filter": "exact",
    "lm_image_components": "exact",
    "certified_power_bound": "certified bound",
}


# ===================================================================================== argument handling
#
# Every frequency argument is converted to a flat 1-D array (float64, or object array of Fractions when every
# element is an int or Fraction), processed, and reshaped to the input's shape on return.

def _gamma(k: int) -> float:
    """gamma_k = k u / (1 - k u): bound on the relative error of k successive roundings."""
    return k * _U / (1.0 - k * _U)


def _is_exact_scalar(x: Any) -> bool:
    return isinstance(x, (int, Fraction, np.integer)) and not isinstance(x, (bool, np.bool_))


def _objects(values: Sequence[Any]) -> np.ndarray:
    """1-D object array holding the given Python objects (no NumPy coercion)."""
    out = np.empty(len(values), dtype=object)
    for i, v in enumerate(values):
        out[i] = v
    return out


def _flat_nu(nu: Any) -> tuple[np.ndarray, bool, tuple[int, ...]]:
    """Return (flat 1-D array, exact, shape). Exact: object array of Fractions (every element int or Fraction).
    Otherwise float64. Bools and complex values are refused; floats must be finite."""
    arr = np.asarray(nu)
    shape = arr.shape
    if arr.dtype.kind in "bc":
        raise ValueError("frequency must be real (float, int or Fraction)")
    if arr.dtype.kind in "iu":
        return _objects([Fraction(int(v)) for v in arr.reshape(-1)]), True, shape
    if arr.dtype.kind == "O":
        flat = arr.reshape(-1)
        if all(_is_exact_scalar(v) for v in flat):
            return _objects([Fraction(v) for v in flat]), True, shape
    flat = np.asarray(arr, dtype=np.float64).reshape(-1)
    if not np.all(np.isfinite(flat)):
        raise ValueError("frequency must be finite")
    return flat, False, shape


def _to_float(x: np.ndarray, exact: bool) -> np.ndarray:
    """Correctly rounded binary64 values of a flat array (Fraction.__float__ is correctly rounded)."""
    if exact:
        return np.array([float(v) for v in x], dtype=np.float64)
    return x


def _mul(x: np.ndarray, exact: bool, num: int, den: int = 1) -> np.ndarray:
    """x * num / den: exact for Fractions; for binary64 one rounding (none when num/den is a power of two)."""
    if exact:
        return _objects([v * num / den for v in x]) if den != 1 else _objects([v * num for v in x])
    return x * float(num) / float(den)


def _split_int(x: np.ndarray, exact: bool) -> tuple[np.ndarray, np.ndarray]:
    """x = n + r with n an integer and |r| <= 1/2. Returns (sign = (-1)^n, r as float64), both exact: for
    Fractions by rational arithmetic (r then correctly rounded), for binary64 because x - rint(x) is exactly
    representable when |x| < 2**52."""
    if exact:
        ns = [round(v) for v in x]
        sign = np.array([1.0 if n % 2 == 0 else -1.0 for n in ns], dtype=np.float64)
        r = np.array([float(v - n) for v, n in zip(x, ns)], dtype=np.float64)
        return sign, r
    if np.any(np.abs(x) >= _MAX_REDUCE):
        raise ValueError("argument too large for exact reduction (|x| >= 2**52)")
    n = np.rint(x)
    r = x - n                                      # exact
    sign = np.where(np.fmod(n, 2.0) == 0.0, 1.0, -1.0)
    return sign, r


def _sin_pi_reduced(r: np.ndarray) -> np.ndarray:
    """sin(pi r) for |r| <= 1/2, using cos(pi (1/2 - |r|)) above 1/4 (1/2 - |r| is exact there, Sterbenz)."""
    a = np.abs(r)
    return np.where(a <= 0.25, np.sin(np.pi * r), np.sign(r) * np.cos(np.pi * (0.5 - a)))


def _cos_pi_reduced(r: np.ndarray) -> np.ndarray:
    """cos(pi r) for |r| <= 1/2; exactly 0 at |r| = 1/2."""
    a = np.abs(r)
    return np.where(a <= 0.25, np.cos(np.pi * r), np.sin(np.pi * (0.5 - a)))


def _sinpi_flat(x: np.ndarray, exact: bool) -> np.ndarray:
    sign, r = _split_int(x, exact)
    return sign * _sin_pi_reduced(r)


def _cospi_flat(x: np.ndarray, exact: bool) -> np.ndarray:
    sign, r = _split_int(x, exact)
    return sign * _cos_pi_reduced(r)


def _expmjpi_flat(x: np.ndarray, exact: bool) -> np.ndarray:
    """exp(-j pi x) = cos(pi x) - j sin(pi x), exact argument reduction."""
    sign, r = _split_int(x, exact)
    return sign * (_cos_pi_reduced(r) - 1j * _sin_pi_reduced(r))


def _sinpi(x: Any) -> np.ndarray:
    """sin(pi x) with exact argument reduction (P12); exactly 0 at the integers. Shaped like x."""
    flat, exact, shape = _flat_nu(x)
    return _sinpi_flat(flat, exact).reshape(shape)


def _cospi(x: Any) -> np.ndarray:
    """cos(pi x) with exact argument reduction (P12); exactly 0 at the half-integers. Shaped like x."""
    flat, exact, shape = _flat_nu(x)
    return _cospi_flat(flat, exact).reshape(shape)


def _sinc_flat(x: np.ndarray, exact: bool) -> np.ndarray:
    """sin(pi x)/(pi x), 1 at x = 0, numerator with exact argument reduction."""
    xf = _to_float(x, exact)
    s = _sinpi_flat(x, exact)
    out = np.ones(xf.shape, dtype=np.float64)
    nz = xf != 0.0
    out[nz] = s[nz] / (np.pi * xf[nz])
    return out


def _dirichlet_ratio(x: np.ndarray, exact: bool, Q: int) -> tuple[np.ndarray, np.ndarray]:
    """sin(pi r) / sin(pi r / Q) for the exact reduction nu = kQ + r, |r| <= Q/2 (value Q at r = 0).
    Returns (ratio(r), r) with r keeping the input's exactness. The ratio at nu itself is (-1)^{k(Q-1)} ratio(r);
    callers that need it combine the sign with a phase evaluated at r, where the two signs cancel (the hold and the
    triangle responses are Q-periodic). For binary64, r = nu - kQ is exact: kQ is an integer and |r| <= |nu|."""
    if exact:
        ks = [round(v / Q) for v in x]
        r = _objects([v - k * Q for v, k in zip(x, ks)])
        rq = _objects([v / Q for v in r])
        rzero = np.array([v == 0 for v in r], dtype=bool)
    else:
        if np.any(np.abs(x) >= _MAX_REDUCE):
            raise ValueError("argument too large for exact reduction (|nu| >= 2**52)")
        k = np.rint(x / Q)
        r = x - k * Q                                     # exact
        rq = r / Q
        rzero = r == 0.0
    ratio = np.full(x.shape, float(Q), dtype=np.float64)
    nz = ~rzero
    if np.any(nz):
        ratio[nz] = _sinpi_flat(r[nz], exact) / _sinpi_flat(rq[nz], exact)
    return ratio, r


def _frac_of_products(j: np.ndarray, nu: np.ndarray, exact: bool) -> np.ndarray:
    """t[a, b] = j[b] * nu[a] minus its nearest integer, in [-1/2, 1/2], as float64 (cycles).

    Exact rationals nu = p/q: t = ((j (p mod q)) mod q)/q in integer arithmetic, then one correctly rounded
    division. binary64 nu: Veltkamp split nu = hi + lo (hi with <= 26 significant bits), so j*hi is exact for
    |j| < 2**26 and its fractional part is exact; the remaining j*lo carries one rounding of size <= u |nu|."""
    j = np.asarray(j, dtype=np.int64)
    jmax = int(np.max(np.abs(j), initial=0))
    if exact:
        rows = []
        for v in nu:
            p, q = v.numerator % v.denominator, v.denominator
            if q < 2 ** 53 and jmax * p < 2 ** 62:
                m = np.mod(j * np.int64(p), np.int64(q))
                rows.append(m.astype(np.float64) / float(q))
            else:
                rows.append(np.array([((int(jj) * p) % q) / q for jj in j], dtype=np.float64))
        t = np.array(rows, dtype=np.float64).reshape(len(nu), j.size)
        return t - np.rint(t)
    if jmax >= _MAX_SPLIT_INDEX:
        raise ValueError("tap index too large for the exact split (|j| >= 2**26)")
    c = _SPLIT * nu
    hi = c - (c - nu)
    lo = nu - hi
    jf = j.astype(np.float64)
    p = hi[:, None] * jf[None, :]                       # exact
    p = p - np.rint(p)                                  # exact
    t = p + lo[:, None] * jf[None, :]
    return t - np.rint(t)


def _phasor_2pi(t: np.ndarray) -> np.ndarray:
    """exp(-j 2 pi t) for |t| <= 1/2, with 2t reduced again exactly (accurate near +-1/2)."""
    x = 2.0 * t                                         # exact
    n = np.rint(x)
    r = x - n
    sign = np.where(np.fmod(n, 2.0) == 0.0, 1.0, -1.0)
    return sign * (_cos_pi_reduced(r) - 1j * _sin_pi_reduced(r))


def _check_positive_int(v: Any, name: str) -> int:
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)) or int(v) < 1:
        raise ValueError(f"{name} must be a positive integer")
    return int(v)


# ===================================================================================== zero-order hold

def hold_continuous_response(nu: Any) -> np.ndarray:
    """Spectrum of the continuous causal hold (rectangle on [0, 1) table samples): K(nu) = exp(-j pi nu) sinc(nu).

    Units and coordinates (C2, C15): nu = f / f_hold in cycles per table (hold) sample; images of a held table
    lie at the integers. Returns a complex array shaped like ``nu``; K(0) = 1 (unit-area kernel).

    Phase convention (C3, C17): the kernel holds table sample 0 over t in [0, 1) (time origin at table sample 0),
    so the phase is -pi nu (half a table sample of delay); sign exp(-j 2 pi nu t).

    Exactness (C10): exact closed form (C16, zero-order hold). Float evaluation with exact argument reduction of
    sin(pi nu) and exp(-j pi nu) (P12): exactly 0 at the non-zero integers, relative error of a few u elsewhere.
    Smoothness class of the kernel: jump (two discontinuities); a closed form needs no convergence record.
    """
    flat, exact, shape = _flat_nu(nu)
    return (_expmjpi_flat(flat, exact) * _sinc_flat(flat, exact)).reshape(shape)


def hold_discrete_response(nu: Any, Q: int) -> np.ndarray:
    """Exact spectrum of a held table read at Q times the table rate (taps ones(Q) on high-rate indices 0..Q-1),
    normalised to unit DC gain:
    H_Q(nu) = (1/Q) sum_{j=0}^{Q-1} exp(-j 2 pi nu j / Q) = exp(-j pi nu (Q-1)/Q) sin(pi nu) / (Q sin(pi nu / Q)).

    Units and coordinates (C2, C15): nu = f / fs_table in cycles per table sample (the high-rate frequency is
    nu_high = nu / Q). Period Q in nu; table images at integer nu; value exactly 1 at nu = kQ. Multiply by Q for
    the raw tap sum of ``hold_taps(Q)`` used by an L/M map. Q = 1 gives 1 everywhere.

    Phase convention (C3, C17): taps at high-rate indices 0..Q-1 (causal hold of table sample 0), phase referenced
    to t = 0 = table sample 0: delay (Q-1)/(2Q) table samples (the continuous hold has 1/2).

    Exactness (C10): exact closed form. nu is reduced exactly modulo Q before evaluation, so the zeros at integer
    nu (not multiples of Q) are exact and the value at nu = kQ is exactly 1. This is the C16 discrete form: the
    continuous form differs from it by up to 10.2 dB at Q = 2 (M2.4 ZL-4/ZL-6c). Smoothness class: finite
    trigonometric sum (analytic in nu).
    """
    Q = _check_positive_int(Q, "Q")
    flat, exact, shape = _flat_nu(nu)
    ratio, r = _dirichlet_ratio(flat, exact, Q)
    phase = _expmjpi_flat(_mul(r, exact, Q - 1, Q), exact)
    return (phase * ratio / Q).reshape(shape)


def hold_taps(Q: int) -> tuple[np.ndarray, int]:
    """Prototype taps of a hold by Q at the high rate: (ones(Q), j0 = 0).

    Units and coordinates (C15): taps on high-rate indices j = 0..Q-1 (``_high_rate_samples``); DC gain Q, as in
    the polyphase converter y[n] = sum_k x[k] h[nM - kL] with L = Q.

    Phase convention (C3, C17): causal; index 0 at t = 0 (table sample 0).

    Exactness (C10): exact (integer taps). Smoothness class: n/a (finite taps).
    """
    Q = _check_positive_int(Q, "Q")
    return np.ones(Q, dtype=np.float64), 0


# ===================================================================================== linear interpolation

def linear_continuous_response(nu: Any) -> np.ndarray:
    """Spectrum of the continuous triangle (linear-interpolation) kernel max(0, 1 - |t|): K(nu) = sinc(nu)^2.

    Units and coordinates (C2, C15): nu = f / fs_table in cycles per table sample; images at the integers.
    Returns a real float array shaped like ``nu``; K(0) = 1.

    Phase convention (C3, C17): the kernel is centred on t = 0 (table sample 0): zero phase, real non-negative.

    Exactness (C10): exact closed form (C16, linear interpolation) with exact argument reduction (P12); exact zeros
    at the non-zero integers. Smoothness class of the kernel: kink (derivative jumps at -1, 0, 1).
    """
    flat, exact, shape = _flat_nu(nu)
    s = _sinc_flat(flat, exact)
    return (s * s).reshape(shape)


def linear_discrete_response(nu: Any, Q: int) -> np.ndarray:
    """Exact spectrum of linear interpolation by Q (centred triangle taps 1 - |j|/Q, j = -(Q-1)..Q-1, at the high
    rate), normalised to unit DC gain: H_Q(nu) = (sin(pi nu) / (Q sin(pi nu / Q)))^2.

    Units and coordinates (C2, C15): nu = f / fs_table in cycles per table sample (nu_high = nu / Q); period Q;
    value exactly 1 at nu = kQ; Q = 1 gives 1 everywhere.

    Phase convention (C3, C17): taps centred on high-rate index 0 (t = 0): zero phase, real non-negative.

    Exactness (C10): exact closed form, nu reduced exactly modulo Q (P12). Smoothness class: finite trigonometric
    sum (analytic in nu).
    """
    Q = _check_positive_int(Q, "Q")
    flat, exact, shape = _flat_nu(nu)
    ratio, _ = _dirichlet_ratio(flat, exact, Q)
    v = ratio / Q
    return (v * v).reshape(shape)


def linear_taps(Q: int) -> tuple[np.ndarray, int]:
    """Prototype taps of linear interpolation by Q: (1 - |j|/Q for j = -(Q-1)..Q-1, j0 = -(Q-1)).

    Units and coordinates (C15): high-rate indices; DC gain Q (raw polyphase prototype, L = Q).

    Phase convention (C3, C17): centred on high-rate index 0 = t = 0.

    Exactness (C10): exact rationals (Q - |j|)/Q, each correctly rounded to binary64. Smoothness class: n/a.
    """
    Q = _check_positive_int(Q, "Q")
    return np.array([float(Fraction(Q - abs(i), Q)) for i in range(-(Q - 1), Q)], dtype=np.float64), -(Q - 1)


# ===================================================================================== Keys cubic

def _keys_pieces(a: Fraction) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...]]:
    """Coefficients (c0, c1, c2, c3) of the Keys kernel in |t| on [0, 1] and on [1, 2]."""
    inner = (Fraction(1), Fraction(0), -(a + 3), a + 2)
    outer = (-4 * a, 8 * a, -5 * a, a)
    return inner, outer


def _keys_exact(t: Fraction, a: Fraction) -> Fraction:
    u = abs(t)
    inner, outer = _keys_pieces(a)
    if u <= 1:
        c = inner
    elif u < 2:
        c = outer
    else:
        return Fraction(0)
    return c[0] + u * (c[1] + u * (c[2] + u * c[3]))


def keys_kernel(t: Any, a: float = -0.5) -> np.ndarray:
    """Keys cubic convolution kernel with parameter a (Keys 1981):
    k(t) = (a+2)|t|^3 - (a+3)|t|^2 + 1 for |t| <= 1; a|t|^3 - 5a|t|^2 + 8a|t| - 4a for 1 < |t| < 2; 0 otherwise.

    Units and coordinates (C15): t in table (input) samples; support (-2, 2); k(0) = 1, k(+-1) = k(+-2) = 0.

    Phase convention (C3, C17): even kernel centred on t = 0 (table sample 0).

    Exactness (C10): exact piecewise polynomial (Horner evaluation in binary64, rounding level). Smoothness class:
    C^1 (second derivative jumps at |t| = 0, 1, 2). Interpolating for every a; a = -1/2 reproduces quadratics.
    """
    t = np.asarray(t, dtype=np.float64)
    a = float(a)
    u = np.abs(t)
    inner = 1.0 + u * u * (-(a + 3.0) + u * (a + 2.0))
    outer = -4.0 * a + u * (8.0 * a + u * (-5.0 * a + u * a))
    return np.where(u <= 1.0, inner, np.where(u < 2.0, outer, 0.0))


def keys_taps(Q: int, a: float = -0.5) -> tuple[np.ndarray, int]:
    """Polyphase prototype of Keys interpolation by Q: h[j] = k(j/Q), j = -(2Q-1)..2Q-1, j0 = -(2Q-1)
    (REF-PLAYBACK: playback at a rational ratio with this kernel is the L/M converter with these taps).

    Units and coordinates (C15): high-rate indices (rate Q fs_table); DC gain Q (partition of unity).

    Phase convention (C3, C17): centred on high-rate index 0 = t = 0.

    Exactness (C10): exact: every tap is evaluated in rational arithmetic (a converted exactly from binary64) and
    correctly rounded once. Smoothness class: n/a (taps).
    """
    Q = _check_positive_int(Q, "Q")
    af = Fraction(float(a))
    j0 = -(2 * Q - 1)
    taps = [float(_keys_exact(Fraction(j, Q), af)) for j in range(j0, 2 * Q)]
    return np.array(taps, dtype=np.float64), j0


def keys_quadrature_remainder_bound(a: float = -0.5, nu_max: float = KEYS_QUADRATURE_SWITCH_NU,
                                    nodes: int = _KEYS_NODES) -> float:
    """A-priori bound on the Gauss-Legendre truncation error of ``keys_continuous_response`` for |nu| <= nu_max.

    K(nu) = 2 sum_{pieces [i, i+1], i = 0, 1} integral p_i(t) cos(2 pi nu t) dt. On a unit piece the n-point rule
    errs by (n!)^4 / ((2n+1) ((2n)!)^3) |f^(2n)(xi)|, and by Leibniz |f^(2n)| <= sum_{i<=3} C(2n, i)
    max|p^(i)| (2 pi nu_max)^(2n-i), with max|p^(i)| bounded by the absolute coefficients on the piece.

    Units and coordinates (C2): absolute error in units of K (K(0) = 1); nu_max in cycles per table sample.

    Phase convention (C3, C17): n/a (a real error bound).

    Exactness (C10): certified bound (a-priori). The rounding of the quadrature sum (<= gamma_{2n+4} times
    2 sum |w k|, about 1e-15) is separate and not included. Smoothness class of the integrand on each piece:
    analytic (cubic times cosine); the kernel's C^1 joints are the integration break points.
    """
    af = Fraction(float(a))
    n = int(nodes)
    w = 2.0 * math.pi * float(nu_max)
    gl = (math.factorial(n) ** 4) / ((2 * n + 1) * math.factorial(2 * n) ** 3)
    total = 0.0
    for coeffs, scale in zip(_keys_pieces(af), (1.0, 2.0)):          # |t| <= 1 on piece 0, <= 2 on piece 1
        c = [abs(float(v)) for v in coeffs]
        dmax = [sum(c[k] * math.factorial(k) / math.factorial(k - i) * scale ** (k - i) for k in range(i, 4))
                for i in range(4)]
        deriv = sum(math.comb(2 * n, i) * dmax[i] * w ** (2 * n - i) for i in range(4))
        total += 2.0 * gl * deriv
    return total


def _keys_quadrature(nu: np.ndarray, a: float) -> np.ndarray:
    """2 * integral_0^2 k(t) cos(2 pi nu t) dt by n-point Gauss-Legendre on [0, 1] and [1, 2]."""
    x, wts = np.polynomial.legendre.leggauss(_KEYS_NODES)
    t_in = 0.5 + 0.5 * x
    t_out = 1.5 + 0.5 * x
    wk_in = wts * keys_kernel(t_in, a)
    wk_out = wts * keys_kernel(t_out, a)
    out = np.empty(nu.size, dtype=np.float64)
    for i, v in enumerate(nu):
        out[i] = float(np.dot(wk_in, np.cos(2.0 * np.pi * v * t_in)) + np.dot(wk_out, np.cos(2.0 * np.pi * v * t_out)))
    return out


def keys_continuous_response(nu: Any, a: float = -0.5) -> np.ndarray:
    """Spectrum of the continuous Keys cubic kernel (Park-Schowengerdt closed form):
    K(nu) = 3/(pi nu)^2 [sinc^2(nu) - sinc(2 nu)] + 2a/(pi nu)^2 [3 sinc^2(2 nu) - 2 sinc(2 nu) - sinc(4 nu)].

    Units and coordinates (C2, C15): nu = f / fs_table in cycles per table sample; table images at integer nu;
    K(0) = 1. Returns a real float array shaped like ``nu``.

    Phase convention (C3, C17): the kernel is even and centred on t = 0: zero phase (real spectrum).

    Exactness (C10):
    * |nu| >= 1/2 (``KEYS_QUADRATURE_SWITCH_NU``): exact closed form with exact argument reduction (P12); exact
      zeros at the non-zero integers. Near an integer zero the absolute error stays at rounding level (about
      1e-20 at nu = 0.999), so the relative error grows towards the zero (about 3e-12 at distance 1e-3 for
      a = -1/2, whose zeros have order 3).
    * |nu| < 1/2: the closed form cancels as 1/nu^2 (2.3e-9 at nu = 1e-4), so K is computed by 16-node
      Gauss-Legendre quadrature on each unit piece, with the certified a-priori truncation bound of
      ``keys_quadrature_remainder_bound`` (far below rounding for a in [-1, 0]); the result is at rounding level.
    Smoothness class of the integrand: piecewise analytic with C^1 joints at the integers (the break points).
    Validated for a in [-1, 0]; the formulas hold for any real a.
    """
    flat, exact, shape = _flat_nu(nu)
    xf = _to_float(flat, exact)
    out = np.empty(xf.shape, dtype=np.float64)
    small = np.abs(xf) < KEYS_QUADRATURE_SWITCH_NU
    if np.any(small):
        out[small] = _keys_quadrature(xf[small], float(a))
    big = ~small
    if np.any(big):
        sel = flat[big]
        s1 = _sinc_flat(sel, exact)
        s2 = _sinc_flat(_mul(sel, exact, 2), exact)
        s4 = _sinc_flat(_mul(sel, exact, 4), exact)
        pv2 = (np.pi * xf[big]) ** 2
        out[big] = 3.0 / pv2 * (s1 * s1 - s2) + 2.0 * float(a) / pv2 * (3.0 * s2 * s2 - 2.0 * s2 - s4)
    return out.reshape(shape)


# ===================================================================================== direct FIR response

def fir_response(taps: Sequence[float], nu: Any, j0: int = 0) -> np.ndarray:
    """Frequency response of declared FIR taps by direct summation: H(nu) = sum_j h[j - j0] exp(-j 2 pi nu j),
    j = j0 .. j0 + len(h) - 1. This is the windowed-sinc reference of C16 (and serves any FIR prototype: hold,
    triangle, Keys or Lagrange taps).

    Units and coordinates (C2, C15): nu in cycles per sample of the taps' own rate (for an L/M prototype the high
    rate: nu_high = f / (L fs_in)); int/Fraction or float. Raw tap sum (no normalisation): H(0) = sum h.

    Phase convention (C3, C17): referenced to index j = 0 (t = 0), not to the first tap; exp(-j 2 pi nu j).

    Exactness (C10): exact (finite sum). The phases j*nu are reduced exactly (rational nu: integer arithmetic;
    float nu: Veltkamp split, phase error <= u |nu| cycles per term whatever j), so the result is at rounding
    level, |error| <= gamma_{len(h)+8} sum |h| (with sin/cos <= 4 ulp). No FFT is used. Smoothness class:
    trigonometric polynomial (analytic in nu).
    """
    h = np.asarray(taps, dtype=np.float64)
    if h.ndim != 1 or h.size == 0:
        raise ValueError("taps must be a non-empty 1-D sequence")
    if not np.all(np.isfinite(h)):
        raise ValueError("taps must be finite")
    flat, exact, shape = _flat_nu(nu)
    j = np.arange(int(j0), int(j0) + h.size, dtype=np.int64)
    out = np.empty(flat.size, dtype=np.complex128)
    step = max(1, 2_000_000 // h.size)
    for s in range(0, flat.size, step):
        t = _frac_of_products(j, flat[s:s + step], exact)
        out[s:s + step] = _phasor_2pi(t) @ h
    return out.reshape(shape)


# ===================================================================================== Lagrange fractional delay

def lagrange_fd_coefficients_exact(N: int, D: Any) -> tuple[Fraction, ...]:
    """Lagrange fractional-delay FIR of order N in exact rational arithmetic:
    h[n] = prod_{k != n} (D - k) / (n - k), n = 0..N.

    Units and coordinates (C12, C15): D in samples (single rate), measured from tap n = 0; interpolation range
    0 <= D <= N (best near N/2). ``D`` must be an int or Fraction.

    Phase convention (C3, C17): taps on indices 0..N; ideal response exp(-j 2 pi nu D).

    Exactness (C10): exact rational result (the unique solution of the moment system sum_n h[n] n^p = D^p,
    p = 0..N). Smoothness class: polynomial in D (degree N).
    """
    N = _check_positive_int(N, "N")
    if not _is_exact_scalar(D):
        raise ValueError("D must be an int or Fraction for the exact form")
    D = Fraction(D)
    out = []
    for n in range(N + 1):
        v = Fraction(1)
        for k in range(N + 1):
            if k != n:
                v *= (D - k) / (n - k)
        out.append(v)
    return tuple(out)


def lagrange_fd_coefficients(N: int, D: float) -> np.ndarray:
    """Lagrange fractional-delay FIR of order N (binary64): h[n] = prod_{k != n} (D - k) / (n - k), n = 0..N.

    Units and coordinates (C12, C15): D in samples from tap n = 0 (single rate); interpolation range [0, N].
    D = 0 gives the unit impulse at n = 0, D = N the unit impulse at n = N, integer D the impulse at n = D.

    Phase convention (C3, C17): taps on indices 0..N; ideal response exp(-j 2 pi nu D).

    Exactness (C10): exact closed form; float evaluation with the a-priori bound |h_hat[n] - h[n]| <=
    gamma_{2N+1} |h[n]| (N rounded subtractions, N - 1 products, one division by the exact integer
    (-1)^(N-n) n! (N-n)!; N <= 18 keeps that integer exact). Smoothness class: polynomial in D.
    """
    N = _check_positive_int(N, "N")
    if N > 18:
        raise ValueError("N > 18: the integer denominator is not exact in binary64")
    D = float(D)
    if not math.isfinite(D):
        raise ValueError("D must be finite")
    h = np.empty(N + 1, dtype=np.float64)
    for n in range(N + 1):
        num = 1.0
        for k in range(N + 1):
            if k != n:
                num *= (D - k)
        h[n] = num / float((-1) ** (N - n) * math.factorial(n) * math.factorial(N - n))
    return h


def lagrange_fd_response(N: int, D: float, nu: Any) -> np.ndarray:
    """Frequency response of the order-N Lagrange fractional delay: H(nu) = sum_n h[n] exp(-j 2 pi nu n).

    Units and coordinates (C2, C15): nu = f / fs in cycles per sample (single rate); D in samples from tap 0.
    |H(nu) - exp(-j 2 pi nu D)| = O(nu^(N+1)) at small nu (M2.4 FD-2).

    Phase convention (C3, C17): referenced to tap 0 (t = 0); exp(-j 2 pi nu n).

    Exactness (C10): exact (direct summation of ``lagrange_fd_coefficients``, rounding level).
    Smoothness class: trigonometric polynomial (analytic in nu).
    """
    return fir_response(lagrange_fd_coefficients(N, D), nu, 0)


# ===================================================================================== Thiran all-pass

def _thiran_check(N: int, D: Any) -> None:
    """The closed form is singular where D - N + k + n = 0 for some k >= 1, n >= 0: integer D <= N - 1."""
    is_integer = D.denominator == 1 if isinstance(D, Fraction) else float(D).is_integer()
    if is_integer and int(D) <= N - 1:
        raise ValueError("Thiran closed form is singular at integer D <= N - 1")


def thiran_coefficients_exact(N: int, D: Any) -> tuple[Fraction, ...]:
    """Thiran all-pass denominator A(z) = sum_k a_k z^-k of order N in exact rational arithmetic:
    a_0 = 1, a_k = (-1)^k C(N, k) prod_{n=0}^{N} (D - N + n) / (D - N + k + n), k = 1..N.
    The all-pass is H(z) = z^-N A(1/z) / A(z) (numerator = reversed denominator).

    Units and coordinates (C12, C15): D in samples (single rate): the total delay, including the N-sample bulk
    delay; maximally flat group delay D at nu = 0; stable for D > N - 1 (Laakso et al. 1996). ``D`` int or
    Fraction; singular at integer D <= N - 1 (ValueError). D = N gives the pure delay z^-N.

    Phase convention (C3, C17): H(nu) = exp(-j 2 pi nu N) conj(A(nu)) / A(nu) for real a_k, referenced to t = 0.

    Exactness (C10): exact rational result. The closed form equals the unique exact rational solution of the
    2N x N Taylor system sum_k a_k [(N - k)^p - (D + k)^p] = 0, p = 1..2N, verified for N = 1..8 (M2.4 FD-4x
    and tests/analytic/test_reference_kernels.py); N - 2 sum_k k a_k / sum_k a_k = D holds exactly.
    Smoothness class: rational in D.
    """
    N = _check_positive_int(N, "N")
    if not _is_exact_scalar(D):
        raise ValueError("D must be an int or Fraction for the exact form")
    D = Fraction(D)
    _thiran_check(N, D)
    a = [Fraction(1)]
    for k in range(1, N + 1):
        p = Fraction(1)
        for n in range(N + 1):
            p *= (D - N + n) / (D - N + k + n)
        a.append((-1) ** k * math.comb(N, k) * p)
    return tuple(a)


def thiran_coefficients(N: int, D: float) -> np.ndarray:
    """Thiran all-pass denominator coefficients a_0..a_N (binary64), closed form as ``thiran_coefficients_exact``.

    Units and coordinates (C12, C15): D in samples (total delay), single rate; stable for D > N - 1.
    D = N gives the pure delay (a_k = 0 for k >= 1); N = 1 gives a_1 = (1 - D)/(1 + D).

    Phase convention (C3, C17): H(nu) = exp(-j 2 pi nu N) conj(A(nu)) / A(nu), t = 0 at sample 0.

    Exactness (C10): exact closed form; float evaluation with the a-priori bound |a_hat_k - a_k| <=
    gamma_{3N+4} |a_k| (two rounded additions and one division per factor, N + 1 factors, exact binomial).
    Smoothness class: rational in D.
    """
    N = _check_positive_int(N, "N")
    D = float(D)
    if not math.isfinite(D):
        raise ValueError("D must be finite")
    _thiran_check(N, D)
    a = np.empty(N + 1, dtype=np.float64)
    a[0] = 1.0
    for k in range(1, N + 1):
        p = 1.0
        for n in range(N + 1):
            p *= (D + (n - N)) / (D + (k + n - N))
        a[k] = (-1) ** k * math.comb(N, k) * p
    return a


def thiran_response(N: int, D: float, nu: Any) -> np.ndarray:
    """Frequency response of the Thiran all-pass: H(nu) = exp(-j 2 pi nu N) conj(A(nu)) / A(nu), |H| = 1.

    Units and coordinates (C2, C15): nu = f / fs in cycles per sample (single rate); D in samples.

    Phase convention (C3, C17): sign exp(-j 2 pi nu n); t = 0 at sample 0; A(nu) = sum_k a_k exp(-j 2 pi nu k).

    Exactness (C10): exact (direct summation of the closed-form coefficients; rounding level).
    Smoothness class: rational function of exp(j 2 pi nu), analytic for D > N - 1.
    """
    a = thiran_coefficients(N, D)
    flat, exact, shape = _flat_nu(nu)
    A = fir_response(a, flat, 0)
    return (_expmjpi_flat(_mul(flat, exact, 2 * N), exact) * np.conj(A) / A).reshape(shape)


def _thiran_arg_A(a: np.ndarray, nu: np.ndarray, exact: bool) -> np.ndarray:
    """Continuous arg A(nu), arg A(0) = 0, on 0 < nu <= 1/2: the value from atan2 of the direct sum, the branch from
    the root factorisation A(z) = prod (1 - p_i z^-1), whose factors have principal arguments in (-pi/2, pi/2) when
    every |p_i| < 1. Root errors affect only the branch choice, which tolerates errors below pi."""
    roots = np.roots(a)
    if roots.size and float(np.max(np.abs(roots))) >= 1.0:
        raise ValueError("Thiran filter unstable (pole radius >= 1): phase delay undefined; D must exceed N - 1")
    principal = np.angle(fir_response(a, nu, 0))
    z = np.exp(-2j * np.pi * _to_float(nu, exact))
    cont = np.zeros(principal.shape, dtype=np.float64)
    for p in roots:
        cont = cont + np.angle(1.0 - p * z)
    return principal + 2.0 * np.pi * np.rint((cont - principal) / (2.0 * np.pi))


def thiran_phase_delay(N: int, D: float, nu: Any) -> np.ndarray:
    """Phase delay of the Thiran all-pass, tau_p(nu) = -arg H(nu) / (2 pi nu) = N + 2 arg A(nu) / (2 pi nu), in
    samples; at nu = 0 the limit N - 2 sum_k k a_k / sum_k a_k (= D).

    Units and coordinates (C12, C15): samples (single rate); nu = f / fs with |nu| <= 1/2 (even in nu).

    Phase convention (C3, C17): arg H is the continuous phase with arg H(0) = 0, so tau_p is continuous on
    [0, 1/2]; nothing is wrapped (the field is a delay, not a reported phase).

    Exactness (C10): exact formula; arg A from atan2 of the direct sum (rounding level), branch from the stable
    root factorisation (requires D > N - 1; ValueError if a pole lies on or outside the unit circle).
    Smoothness class: analytic in nu for D > N - 1.
    """
    a = thiran_coefficients(N, D)
    flat, exact, shape = _flat_nu(nu)
    if exact:
        flat = _objects([abs(v) for v in flat])
    else:
        flat = np.abs(flat)
    xf = _to_float(flat, exact)
    if np.any(xf > 0.5):
        raise ValueError("phase delay defined here for |nu| <= 1/2")
    out = np.empty(xf.shape, dtype=np.float64)
    zero = xf == 0.0
    k = np.arange(N + 1, dtype=np.float64)
    out[zero] = N - 2.0 * float(np.dot(k, a)) / float(np.sum(a))
    nz = ~zero
    if np.any(nz):
        out[nz] = N + 2.0 * _thiran_arg_A(a, flat[nz], exact) / (2.0 * np.pi * xf[nz])
    return out.reshape(shape)


def thiran_group_delay(N: int, D: float, nu: Any) -> np.ndarray:
    """Group delay of the Thiran all-pass: tau_g(nu) = N - 2 Re{ sum_k k a_k e^{-j 2 pi nu k} / A(nu) }, samples.
    tau_g(0) = D; tau_g(nu) - D = O(nu^(2N)) (M2.4 FD-4b).

    Units and coordinates (C12, C15): samples (single rate); nu = f / fs.

    Phase convention (C3, C17): tau_g = -d arg H / d omega, omega = 2 pi nu; t = 0 at sample 0.

    Exactness (C10): exact (logarithmic derivative of the closed form; direct sums, rounding level).
    Smoothness class: analytic in nu for D > N - 1.
    """
    a = thiran_coefficients(N, D)
    flat, _, shape = _flat_nu(nu)
    k = np.arange(N + 1, dtype=np.float64)
    A = fir_response(a, flat, 0)
    B = fir_response(k * a, flat, 0)
    return (N - 2.0 * np.real(B / A)).reshape(shape)


# ===================================================================================== Farrow (centred variable)

def farrow_lagrange_matrix_exact(N: int) -> tuple[tuple[Fraction, ...], ...]:
    """Farrow branch coefficients of the order-N Lagrange fractional delay in the CENTRED variable d = D - N/2:
    h_n(D) = sum_{m=0}^{N} C[n][m] d^m (exact rationals; row n = tap, column m = power of d).

    Units and coordinates (C12, C15): D in samples from tap 0; d = D - N/2 in samples, |d| <= N/2 on the
    interpolation range.

    Phase convention (C3, C17): taps on indices 0..N, as ``lagrange_fd_coefficients``.

    Exactness (C10): exact rational expansion of prod_{k != n} (d - (k - N/2)) / (n - k). The centred form is the
    reference form: the monomial form in D loses accuracy for N >= 5 in binary64 (M2.4 FD-5; investigated in
    scripts/research/m2_4/round2_failed_checks.py). Smoothness class: polynomial.
    """
    N = _check_positive_int(N, "N")
    half = Fraction(N, 2)
    rows = []
    for n in range(N + 1):
        coeffs = [Fraction(1)]                              # polynomial in d, lowest power first
        den = 1
        for k in range(N + 1):
            if k == n:
                continue
            root = k - half
            new = [Fraction(0)] * (len(coeffs) + 1)
            for i, c in enumerate(coeffs):
                new[i + 1] += c                             # c * d
                new[i] -= root * c                          # - root * c
            coeffs = new
            den *= (n - k)
        rows.append(tuple(c / den for c in coeffs))
    return tuple(rows)


def farrow_lagrange_matrix(N: int) -> np.ndarray:
    """``farrow_lagrange_matrix_exact`` correctly rounded to binary64, shape (N+1, N+1), indexed [n, m].

    Units and coordinates (C12, C15): as ``farrow_lagrange_matrix_exact`` (centred variable d = D - N/2).

    Phase convention (C3, C17): taps on indices 0..N.

    Exactness (C10): exact rationals, each correctly rounded once. Smoothness class: polynomial.
    """
    return np.array([[float(v) for v in row] for row in farrow_lagrange_matrix_exact(N)], dtype=np.float64)


def farrow_lagrange_filter(x: Sequence[float], delay: Any, N: int, *, return_bound: bool = False) -> Any:
    """Farrow-structure Lagrange fractional delay whose delay may change at every sample:
    y[i] = sum_{n=0}^{N} h_n(D_i) x[i - n] = sum_m d_i^m v_m[i], v_m[i] = sum_n C[n][m] x[i - n],
    d_i = D_i - N/2 (centred variable), evaluated by Horner's rule in d_i; x[i] = 0 for i < 0.

    Units and coordinates (C12, C15): x and y at one rate (input samples); D_i in samples from tap 0, one value
    per output sample i (a scalar means a constant delay); interpolation range 0 <= D_i <= N.

    Phase convention (C3, C17): output sample i at t = i (same time origin as the input).

    Exactness (C10): exact structure (identity with the direct Lagrange FIR, exact in rationals, M2.4 FD-5x);
    binary64 evaluation with the a-priori bound, per output sample,
    |y_hat[i] - y[i]| <= gamma_{3N+4} sum_m (m+1) |d_i|^m sum_n |C[n][m]| |x[i-n]|
    (branch dot products, Horner, rounding of d_i and of C). ``return_bound=True`` returns (y, bound).
    Fixed summation orders (no BLAS). Smoothness class: polynomial in d.
    """
    N = _check_positive_int(N, "N")
    xv = np.asarray(x, dtype=np.float64)
    if xv.ndim != 1:
        raise ValueError("x must be 1-D")
    D = np.broadcast_to(np.asarray(delay, dtype=np.float64), xv.shape)
    if not (np.all(np.isfinite(xv)) and np.all(np.isfinite(D))):
        raise ValueError("x and delay must be finite")
    C = farrow_lagrange_matrix(N)
    Cabs = np.abs(C)
    n_x = xv.size
    shifted = np.zeros((N + 1, n_x), dtype=np.float64)
    for n in range(min(N + 1, n_x)):
        shifted[n, n:] = xv[:n_x - n]
    d = D - N / 2.0
    V = np.zeros((N + 1, n_x), dtype=np.float64)
    S = np.zeros((N + 1, n_x), dtype=np.float64)
    for m in range(N + 1):
        for n in range(N + 1):
            V[m] = V[m] + C[n, m] * shifted[n]
            S[m] = S[m] + Cabs[n, m] * np.abs(shifted[n])
    y = V[N].copy()
    for m in range(N - 1, -1, -1):
        y = y * d + V[m]
    if not return_bound:
        return y
    ad = np.abs(d)
    bound = np.zeros(n_x, dtype=np.float64)
    for m in range(N + 1):
        bound = bound + (m + 1) * ad ** m * S[m]
    return y, _gamma(3 * N + 4) * bound * (1.0 + 8.0 * _U * (N + 2))


# ===================================================================================== L/M image components

@dataclass(frozen=True)
class ImageComponent:
    """One real component of the high-rate (unfolded) output of an L/M converter.

    index: i in 0..L-1; frequency_hz: g_i = f + i fs_in (exact); nu_high: (g_i / fs_high) mod 1 (exact, cycles per
    high-rate sample); amplitude: cosine-phase complex amplitude s_i = (A/L) e^{j phi} H(nu_high) (C3), referenced
    to t = 0 (input sample 0, C15)."""

    index: int
    frequency_hz: Fraction
    nu_high: Fraction
    amplitude: complex


@dataclass(frozen=True)
class ImageComponentSet:
    """The unfolded component set of an L/M converter for one input tone (no folding at fs_out: C13)."""

    L: int
    M: int
    fs_in_hz: Fraction
    fs_high_hz: Fraction
    fs_out_hz: Fraction
    input_frequency_hz: Fraction
    input_amplitude: float
    input_phase_rad: float
    tap_support_high_rate_samples: tuple[int, int]
    components: tuple[ImageComponent, ...]


def lm_image_components(f_hz: Any, fs_in_hz: Any, L: int, M: int, taps: Sequence[float], *, j0: int = 0,
                        amplitude: float = 1.0, phase_rad: float = 0.0) -> ImageComponentSet:
    """Unfolded image components of the polyphase L/M converter y[n] = sum_k x[k] h[nM - kL] (prototype h at
    fs_high = L fs_in, taps on high-rate indices j0..j0+len-1) for the input tone A cos(2 pi f t + phi).
    The high-rate signal v[j] = sum_k x[k] h[j - kL] equals sum_{i=0}^{L-1} Re{ s_i exp(j 2 pi g_i t) } exactly,
    with g_i = f + i fs_in and s_i = (A/L) e^{j phi} H(e^{j 2 pi g_i / fs_high}); the output is y[n] = v[nM]
    (REF-LM-MAP before the fold). Folding at fs_out = L fs_in / M, conjugation for negative residuals and coherent
    summation belong to ``reference/folding.py`` (C16 "Folding" and "Coherent summation").

    Units and coordinates (C2, C15): f_hz and fs_in_hz exact (int or Fraction) in Hz; frequencies returned as exact
    Fractions in Hz; nu_high in cycles per high-rate sample. t = n_in / fs_in = n_hi / fs_high = n_out / fs_out,
    common origin at input sample 0 (C15). f >= 0; f >= fs_in / 2 is accepted (the sampled input then equals its
    alias and the formula still holds).

    Phase convention (C3, C17): input c_in = A e^{j phi} (cosine phase, peak A); each s_i is a cosine-phase complex
    amplitude at t = 0. M does not change the unfolded set; it fixes fs_out.

    Exactness (C10): exact frequencies (rational arithmetic); amplitudes by direct summation of the taps with the
    phases (j p mod q)/q reduced exactly in integer arithmetic (rounding level). Smoothness class: n/a (finite
    sums; periodic steady state of a time-invariant polyphase converter).
    """
    if not (_is_exact_scalar(f_hz) and _is_exact_scalar(fs_in_hz)):
        raise ValueError("f_hz and fs_in_hz must be exact (int or Fraction)")
    f = Fraction(f_hz)
    fs_in = Fraction(fs_in_hz)
    if fs_in <= 0:
        raise ValueError("fs_in_hz must be positive")
    if f < 0:
        raise ValueError("f_hz must be >= 0 (use the phase for the sign: cos(-x) = cos(x))")
    L = _check_positive_int(L, "L")
    M = _check_positive_int(M, "M")
    h = np.asarray(taps, dtype=np.float64)
    fs_high = L * fs_in
    g = [f + i * fs_in for i in range(L)]
    nu_high = [(gi / fs_high) % 1 for gi in g]
    H = fir_response(h, _objects(nu_high), int(j0))
    base = complex(float(amplitude) / L) * complex(math.cos(float(phase_rad)), math.sin(float(phase_rad)))
    comps = tuple(ImageComponent(index=i, frequency_hz=g[i], nu_high=nu_high[i], amplitude=complex(base * H[i]))
                  for i in range(L))
    return ImageComponentSet(L=L, M=M, fs_in_hz=fs_in, fs_high_hz=fs_high, fs_out_hz=fs_high / M,
                             input_frequency_hz=f, input_amplitude=float(amplitude), input_phase_rad=float(phase_rad),
                             tap_support_high_rate_samples=(int(j0), int(j0) + h.size - 1), components=comps)


# ===================================================================================== certified band bound

@dataclass(frozen=True)
class CertifiedPowerBound:
    """Certified enclosure of g = |H|^2 over a band (C10 type "certified bound").

    upper >= max g over the band; lower <= min g over the band (and >= 0). grid_max / grid_min: computed g at the
    expansion points (grid points inside the band and the two edges): point values, not bounds. record: grid,
    Taylor order, remainder and rounding terms."""

    upper: float
    lower: float
    grid_max: float
    grid_min: float
    bound_type: str = "certified_bound"
    smoothness_class: str = "analytic (trigonometric polynomial)"
    record: dict[str, Any] = field(default_factory=dict)


def _bernstein_remainder(degree: int, half_width: float, order: int, sup_bound: float) -> float:
    """Taylor remainder over a cell of half-width delta: delta^K / K! * sup |g^(K)|, and by Bernstein's inequality
    sup |g^(K)| <= degree^K sup |g| <= degree^K * sup_bound."""
    return (half_width * degree) ** order / math.factorial(order) * sup_bound


def certified_power_bound(taps: Sequence[float], band: tuple[float, float], *, grid_size: int | None = None,
                          taylor_order: int = 6) -> CertifiedPowerBound:
    """Certified upper bound of max |H|^2 and lower bound of min |H|^2 over a band, for declared FIR taps
    (the Taylor-Bernstein enclosure of M2.4 REF-SPEC, KS-2).

    Method. g(omega) = |H|^2 = r_0 + 2 sum_{k=1}^{n} r_k cos(k omega) is a trigonometric polynomial of degree
    n = len(h) - 1 (r = autocorrelation of h). Expansion points: the grid points omega_i = 2 pi i / G inside the
    band, plus the two band edges. Every omega in the band lies within delta = pi/G of one of them (if its nearest
    grid point is outside the band, it is within delta of the edge), so the band is covered. At each expansion
    point the derivatives g^(m) = [m = 0] r_0 + 2 sum_k r_k k^m cos(k omega + m pi / 2) are DIRECT sums (no FFT);
    on the grid the phase index (k i + m G/4) mod G is exact integer arithmetic, at the edges k nu is reduced
    exactly (Veltkamp split). On |omega - omega_e| <= delta, g = Taylor polynomial of order K-1 + remainder,
    |remainder| <= (pi n / G)^K / K! * (sum |h|)^2 (Bernstein's inequality, |g| <= (sum |h|)^2). Each point
    contributes g_e +- [E_0 + sum_{m=1}^{K-1} (|g_e^(m)| + E_m) delta^m / m! + remainder], where
    E_m = gamma_{2n+m+24} (R_0 [m = 0] + 2 sum_k k^m R_k), R_k = sum_i |h_i| |h_{i+k}|, bounds the rounding of the
    computed derivative.

    Units and coordinates (C2, C15): band = (nu_lo, nu_hi) in cycles per sample of the taps' rate,
    0 <= nu_lo <= nu_hi <= 1/2 (for an L/M prototype, the high rate). Values in squared tap-gain units (no
    normalisation: divide by L^2 for a polyphase prototype). grid_size G: a power of two >= 64 (default: the
    smallest power of two >= 128 (n + 1)).

    Phase convention (C3, C17): n/a (|H|^2 is shift invariant).

    Exactness (C10): certified bound (an enclosure, not an estimate) under the floating-point model of the module
    docstring (binary64, round-to-nearest, sin/cos <= 4 ulp, trig budget 16 u). The record states the grid, order,
    remainder and rounding terms. Smoothness class: analytic (trigonometric polynomial of degree n).
    """
    h = np.asarray(taps, dtype=np.float64)
    if h.ndim != 1 or h.size == 0 or not np.all(np.isfinite(h)):
        raise ValueError("taps must be a finite non-empty 1-D sequence")
    lo_nu, hi_nu = float(band[0]), float(band[1])
    if not (0.0 <= lo_nu <= hi_nu <= 0.5):
        raise ValueError("band must satisfy 0 <= nu_lo <= nu_hi <= 1/2")
    K = int(taylor_order)
    if K < 1:
        raise ValueError("taylor_order must be >= 1")
    n = h.size - 1
    if grid_size is None:
        G = 64
        while G < 128 * (n + 1):
            G *= 2
    else:
        G = int(grid_size)
        if G < 64 or G & (G - 1):
            raise ValueError("grid_size must be a power of two >= 64")
    habs = np.abs(h)
    r = np.array([float(np.dot(h[:h.size - k], h[k:])) for k in range(n + 1)], dtype=np.float64)
    R = np.array([float(np.dot(habs[:h.size - k], habs[k:])) for k in range(n + 1)], dtype=np.float64)
    half = math.pi / G
    # grid points inside the band: i / G in [nu_lo, nu_hi] (exact comparison in rationals)
    i_lo = math.ceil(Fraction(lo_nu) * G)
    i_hi = math.floor(Fraction(hi_nu) * G)
    cells = np.arange(i_lo, i_hi + 1, dtype=np.int64)
    kk = np.arange(1, n + 1, dtype=np.int64)
    kf = kk.astype(np.float64)
    derivs = np.zeros((K, cells.size + 2), dtype=np.float64)
    if n:
        table = _cospi_flat(2.0 * np.arange(G, dtype=np.float64) / G, False)    # cos(2 pi a / G), exact 2a/G
        step = max(1, 4_000_000 // n)
        for m in range(K):
            coef = 2.0 * r[1:] * kf ** m
            shift = (m * (G // 4)) % G
            for s in range(0, cells.size, step):
                ci = cells[s:s + step]
                derivs[m, s:s + ci.size] = table[np.mod(np.outer(ci, kk) + shift, G)] @ coef
        # band edges: exp(j k omega_e) with k nu_e reduced exactly, then Re{ j^m exp(j k omega_e) }
        e_edge = np.conj(_phasor_2pi(_frac_of_products(kk, np.array([lo_nu, hi_nu]), False)))
        for m in range(K):
            coef = 2.0 * r[1:] * kf ** m
            derivs[m, cells.size:] = np.real((1j ** m) * e_edge) @ coef
    derivs[0] += r[0]
    rounding = []
    for m in range(K):
        mag = (R[0] if m == 0 else 0.0) + (2.0 * float(np.sum(kf ** m * R[1:])) if n else 0.0)
        rounding.append(_gamma(2 * n + m + 24) * mag * (1.0 + 16.0 * _U))
    sup = float(math.fsum(habs)) ** 2 * (1.0 + _gamma(h.size + 2))
    rem = _bernstein_remainder(n, half, K, sup)
    spread = np.full(derivs.shape[1], rounding[0] + rem, dtype=np.float64)
    for m in range(1, K):
        spread = spread + (np.abs(derivs[m]) + rounding[m]) * half ** m / math.factorial(m)
    spread = spread * (1.0 + _gamma(2 * K + 4))
    upper_pts = derivs[0] + spread
    lower_pts = derivs[0] - spread
    return CertifiedPowerBound(
        upper=float(np.max(upper_pts)) * (1.0 + 4.0 * _U),
        lower=max(0.0, float(np.min(lower_pts)) * (1.0 - 4.0 * _U)),
        grid_max=float(np.max(derivs[0])),
        grid_min=float(np.min(derivs[0])),
        record={
            "method": "Taylor (order K-1) at the grid points inside the band and at both band edges, Bernstein "
                      "remainder; direct sums, exact phase reduction",
            "band_nu": [lo_nu, hi_nu],
            "degree_n": n,
            "grid_size": G,
            "half_cell_rad": half,
            "taylor_order_K": K,
            "n_expansion_points": int(cells.size + 2),
            "sup_bound_sum_abs_taps_squared": sup,
            "remainder_bound": rem,
            "rounding_bounds": rounding,
            "floating_point_model": "binary64 round-to-nearest; sin/cos <= 4 ulp (budget 16 u)",
        },
    )
