"""M2.5 reference tests: ``dsp_lab.reference.nonlinear`` (contract C13; review document 16 §§7, 10).

Every reference function is checked four ways:
* **unit:** against independent closed forms (textbook series, exact rational identities);
* **boundary:** zero drive, clip at or above the peak, k = 1, polynomial degree 0 and 1, thresholds at the peak;
* **second computation:** a mathematically distinct method (direct DFT of one sampled period with exact phase
  reduction and P > 2 deg samples; NumPy's Chebyshev conversion; exact repeated convolution; adaptive quadrature;
  Parseval with the closed-form mean square; certified a-priori bounds);
* **mutation:** a perturbed formula, injected with ``monkeypatch``, must be caught by the same second computation.

Line checks are per line and relative to the line's level (P13): |got - expected| <= rtol |expected| + floor, with a
floor only at the rounding level. SciPy is used here only as an independent second computation (C13); the reference
module itself imports NumPy and the standard library only.

Run single-threaded:
``OMP_NUM_THREADS=1 PYTHONPATH=src python -m pytest -q tests/analytic/test_reference_nonlinear.py``.
"""

from __future__ import annotations

import ast
import inspect
import math
import warnings
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
from numpy.polynomial import chebyshev as npcheb
from scipy import integrate

from dsp_lab.reference import analytic as ref1
from dsp_lab.reference import nonlinear as nl

QUAD_EPSABS, QUAD_EPSREL = 1e-13, 1e-12   # chosen so that quad raises no IntegrationWarning (warnings are errors)
QUAD_FLOOR = 1e-14   # absolute floor of a quadrature comparison (quad achieves about 2e-15; 1e-13 was requested)


# ================================================================================================ helpers

def check_lines(got, expected, rtol, floor, what=""):
    """P13: per-line check relative to each line's own level; ``floor`` is the rounding floor for zero lines."""
    bad = []
    for k, (g, e) in enumerate(zip(got, expected, strict=True)):
        g, e = complex(g), complex(e)
        if not abs(g - e) <= rtol * abs(e) + floor:
            bad.append((k, g, e, abs(g - e)))
    assert not bad, f"{what}: {len(bad)} line(s) outside the per-line tolerance, first {bad[:3]}"


def dft_lines(y, kmax):
    """Cosine-phase complex amplitudes c_0..c_K (C3, C4) of one period of samples y by direct summation, with the
    argument k n reduced exactly modulo P in integer arithmetic (no FFT)."""
    y = np.asarray(y, dtype=np.float64)
    p = y.size
    n = np.arange(p, dtype=np.int64)
    out = []
    for k in range(kmax + 1):
        arg = 2.0 * math.pi * ((k * n) % p).astype(np.float64) / p
        x = complex(math.fsum((y * np.cos(arg)).tolist()), -math.fsum((y * np.sin(arg)).tolist()))
        out.append(x / p if k == 0 or 2 * k == p else 2.0 * x / p)
    return out


def sampled_drive(amplitude, phase, p):
    """x[n] = A cos(2 pi n / P + phi), one period of P samples."""
    n = np.arange(p, dtype=np.float64)
    return float(amplitude) * np.cos(2.0 * math.pi * n / p + phase)


def poly_eval(coeffs, x):
    y = np.zeros_like(x)
    for a in reversed([float(c) for c in coeffs]):
        y = y * x + a
    return y


def quad_cosine_coefficients(f, kmax, breaks=()):
    """b_0..b_K of the even function f(u) by adaptive quadrature over [0, pi], split at the break points so that every
    piece is smooth. Any IntegrationWarning would fail the test (pyproject: warnings are errors)."""
    pts = [0.0] + sorted(p for p in breaks if 0.0 < p < math.pi) + [math.pi]
    out = []
    for k in range(kmax + 1):
        parts = [integrate.quad(lambda u, k=k: f(u) * math.cos(k * u), a, b, epsabs=QUAD_EPSABS,
                                epsrel=QUAD_EPSREL, limit=200)[0] for a, b in zip(pts, pts[1:])]
        v = math.fsum(parts)
        out.append(v / math.pi if k == 0 else 2.0 * v / math.pi)
    return out


def quad_mean_square(f, breaks=()):
    pts = [0.0] + sorted(p for p in breaks if 0.0 < p < math.pi) + [math.pi]
    return math.fsum(integrate.quad(lambda u: f(u) ** 2, a, b, epsabs=QUAD_EPSABS, epsrel=QUAD_EPSREL,
                                    limit=200)[0] for a, b in zip(pts, pts[1:])) / math.pi


def clip_fn(amplitude, c_plus, c_minus):
    return lambda u: min(max(amplitude * math.cos(u), -c_minus), c_plus)


def clip_breaks(amplitude, c_plus, c_minus):
    out = []
    if -amplitude < c_plus < amplitude:
        out.append(math.acos(c_plus / amplitude))
    if -amplitude < c_minus < amplitude:
        out.append(math.pi - math.acos(c_minus / amplitude))
    return out


def staircase_fn(thresholds, levels, amplitude):
    def s(u):
        x = amplitude * math.cos(u)
        i = sum(1 for t in thresholds if x > t)
        return levels[i]
    return s


def staircase_breaks(thresholds, amplitude):
    return [math.acos(t / amplitude) for t in thresholds if -amplitude < t < amplitude]


def staircase_samples(thresholds, levels, x):
    """S(x) for an array, with the half-jump value (C14) exactly on a threshold."""
    th = np.asarray(thresholds, dtype=np.float64)
    lv = np.asarray(levels, dtype=np.float64)
    above = (x[:, None] > th[None, :]).sum(axis=1)
    on = (x[:, None] == th[None, :])
    y = lv[above]
    hit = on.any(axis=1)
    if hit.any():
        j = np.argmax(on, axis=1)
        y = np.where(hit, 0.5 * (lv[j] + lv[np.minimum(j + 1, lv.size - 1)]), y)
    return y


POLYNOMIALS = {
    "cubic": [F(0), F(1), F(0), F(-1, 3)],
    "asymmetric cubic": [F(0), F(1), F(1, 7), F(-2, 9)],
    "quintic": [F(0), F(1), F(0), F(-1, 3), F(0), F(1, 5)],
    "asymmetric quintic with offset": [F(1, 20), F(1), F(1, 4), F(-1, 6), F(1, 8), F(-1, 20)],
    "T5 waveshaper": [F(c) for c in nl.chebyshev_t_power_coefficients(5)],
}

CLIPS = {  # (A, c_plus, c_minus)
    "symmetric 0.9": (1.0, 0.9, 0.9),
    "symmetric 0.5": (1.0, 0.5, 0.5),
    "symmetric 0.1": (1.0, 0.1, 0.1),
    "asymmetric 0.6/0.9": (1.0, 0.6, 0.9),
    "one-sided 0.3": (1.0, 0.3, math.inf),
    "both levels below zero": (1.0, -0.3, 0.8),
    "near the peak": (0.8, 0.8 * (1 - 1e-7), 0.8 * (1 - 1e-7)),
    "large drive": (3.7, 0.25, 0.4),
}


# =================================================================================== polynomial (Chebyshev)

def test_chebyshev_closed_forms():
    """Unit: textbook closed forms, exact in rational arithmetic."""
    A = F(3, 7)
    a1, a2, a3 = F(2), F(-5, 11), F(4, 13)
    b = nl.chebyshev_cosine_coefficients([0, a1, a2, a3], A)
    assert b == [a2 * A ** 2 / 2, a1 * A + F(3, 4) * a3 * A ** 3, a2 * A ** 2 / 2, a3 * A ** 3 / 4]
    # T_5 at A = 1/2 (plan N3.1): (b1, b3, b5) = (15/16, -15/32, 1/32)
    b = nl.chebyshev_cosine_coefficients(nl.chebyshev_t_power_coefficients(5), F(1, 2))
    assert b == [0, F(15, 16), 0, F(-15, 32), 0, F(1, 32)]
    # the Chebyshev waveshaper T_n at A = 1 gives the pure n-th harmonic
    for n in range(0, 10):
        b = nl.chebyshev_cosine_coefficients(nl.chebyshev_t_power_coefficients(n), 1)
        assert b == [F(1) if k == n else F(0) for k in range(n + 1)], n


def test_chebyshev_t_power_coefficients_against_numpy():
    """Second computation: NumPy's cheb2poly (a different algorithm) gives the same integers."""
    for n in range(0, 16):
        expected = npcheb.cheb2poly([0] * n + [1])
        assert np.array_equal(np.asarray(nl.chebyshev_t_power_coefficients(n), dtype=np.float64), expected), n


@pytest.mark.parametrize("name", sorted(POLYNOMIALS))
def test_chebyshev_against_direct_dft(name):
    """Second computation: direct DFT of one sampled period, P > 2 deg (no fold), exact phase reduction; per line."""
    coeffs = POLYNOMIALS[name]
    deg = len(coeffs) - 1
    for A in (F(1, 10), F(1, 2), F(9, 10), F(3, 2)):
        b = nl.chebyshev_cosine_coefficients(coeffs, A)
        for phi in (0.0, 0.7, -2.9):
            expected = nl.complex_amplitudes(b, phi)
            for p in (2 * deg + 1, 64):
                y = poly_eval(coeffs, sampled_drive(A, phi, p))
                check_lines(dft_lines(y, deg), expected, rtol=1e-12, floor=4e-15 * max(1.0, float(A)) ** deg,
                            what=f"{name} A={A} phi={phi} P={p}")
                # relative phase psi_k (C17) is 0 or pi for a memoryless polynomial
                c = expected
                for k in range(2, deg + 1):
                    if abs(c[k]) > 1e-12 and abs(c[1]) > 0:
                        psi = math.remainder(np.angle(c[k]) - k * np.angle(c[1]), 2 * math.pi)
                        assert min(abs(psi), abs(abs(psi) - math.pi)) < 1e-12


@pytest.mark.parametrize("name", sorted(POLYNOMIALS))
def test_chebyshev_against_numpy_poly2cheb(name):
    """Second computation: NumPy's power-to-Chebyshev conversion of a_n A^n equals [b_0, ..., b_D]."""
    coeffs = POLYNOMIALS[name]
    A = F(5, 8)
    b = nl.chebyshev_cosine_coefficients(coeffs, A)
    other = npcheb.poly2cheb([float(a * A ** n) for n, a in enumerate(coeffs)])
    check_lines(other, [float(v) for v in b], rtol=1e-13, floor=1e-15, what=name)


def test_chebyshev_boundaries():
    assert nl.chebyshev_cosine_coefficients([F(3, 4)], F(1, 2)) == [F(3, 4)]                      # degree 0
    assert nl.chebyshev_cosine_coefficients([F(1, 4), F(-2)], F(1, 3)) == [F(1, 4), F(-2, 3)]     # degree 1
    assert nl.chebyshev_cosine_coefficients([1, 2, 3, 4], 0) == [1, 0, 0, 0]                         # zero drive
    assert nl.chebyshev_cosine_coefficients([0, 1, 0, 0, 0], F(1, 2)) == [0, F(1, 2), 0, 0, 0]       # trailing zeros
    # negative amplitude = phase pi: odd orders change sign, even orders do not
    b_pos = nl.chebyshev_cosine_coefficients(POLYNOMIALS["asymmetric quintic with offset"], F(1, 2))
    b_neg = nl.chebyshev_cosine_coefficients(POLYNOMIALS["asymmetric quintic with offset"], F(-1, 2))
    assert b_neg == [v if k % 2 == 0 else -v for k, v in enumerate(b_pos)]
    # floats convert exactly
    assert nl.chebyshev_cosine_coefficients([0.0, 0.0, 0.1], 1) == [F(0.1) / 2, 0, F(0.1) / 2]
    with pytest.raises(ValueError):
        nl.chebyshev_cosine_coefficients([], 1)
    with pytest.raises(ValueError):
        nl.chebyshev_cosine_coefficients([0, float("nan")], 1)


def test_chebyshev_sampling_condition():
    """Applicability (plan N3.1): with P = 2 deg samples the top order sits at Nyquist and is not recovered; the
    direct-DFT check must then fail, so the check itself is able to fail."""
    coeffs = POLYNOMIALS["quintic"]
    b = nl.chebyshev_cosine_coefficients(coeffs, F(9, 10))
    y = poly_eval(coeffs, sampled_drive(F(9, 10), 0.4, 10))
    with pytest.raises(AssertionError):
        check_lines(dft_lines(y, 5), nl.complex_amplitudes(b, 0.4), rtol=1e-12, floor=1e-15)


def test_mutation_wrong_chebyshev_coefficient(monkeypatch):
    """Mutation: one wrong binomial weight (cos^3: C(3, 1) replaced by C(3, 1) + 1) is caught by the direct DFT and by
    NumPy's poly2cheb."""
    coeffs, A, phi = POLYNOMIALS["cubic"], F(4, 5), 0.3
    good = nl.chebyshev_cosine_coefficients(coeffs, A)
    original = nl._cos_power_weight
    monkeypatch.setattr(nl, "_cos_power_weight",
                        lambda n, j: original(n, j) + (F(1, 1 << n) if (n, j) == (3, 1) else 0))
    bad = nl.chebyshev_cosine_coefficients(coeffs, A)
    assert bad != good
    y = poly_eval(coeffs, sampled_drive(A, phi, 64))
    with pytest.raises(AssertionError):
        check_lines(dft_lines(y, 3), nl.complex_amplitudes(bad, phi), rtol=1e-12, floor=1e-15)
    with pytest.raises(AssertionError):
        check_lines(npcheb.poly2cheb([float(a * A ** n) for n, a in enumerate(coeffs)]), [float(v) for v in bad],
                    rtol=1e-13, floor=1e-15)


def test_mutation_missing_chebyshev_dc_term(monkeypatch):
    """Mutation: the DC (k = 0) term of cos^n dropped; caught at DFT bin 0 for an asymmetric polynomial."""
    coeffs, A = POLYNOMIALS["asymmetric quintic with offset"], F(7, 10)
    original = nl._cos_power_weight
    monkeypatch.setattr(nl, "_cos_power_weight", lambda n, j: F(0) if n == 2 * j else original(n, j))
    bad = nl.chebyshev_cosine_coefficients(coeffs, A)
    y = poly_eval(coeffs, sampled_drive(A, 0.0, 64))
    with pytest.raises(AssertionError, match="line"):
        check_lines(dft_lines(y, 5), nl.complex_amplitudes(bad, 0.0), rtol=1e-12, floor=1e-15)


# ============================================================================================== hard clip

def test_clip_textbook_series():
    """Unit: the half-wave rectifier (c+ = inf, c- = 0), the symmetric compact formula and the square-wave limit."""
    A = 1.3
    b = nl.clip_cosine_coefficients(A, math.inf, 0.0, 40)   # max(x, 0)
    expected = [A / math.pi, A / 2] + [2 * A / math.pi * math.cos(k * math.pi / 2) / (1 - k * k) for k in range(2, 41)]
    check_lines(b, expected, rtol=1e-13, floor=1e-15, what="half-wave rectifier")
    for c in (0.9, 0.5, 0.1):
        t = math.acos(c)
        b = nl.clip_cosine_coefficients(1.0, c, c, 41)
        compact = [0.0, (math.pi - 2 * t - math.sin(2 * t)) / math.pi + 4 * c / math.pi * math.sin(t)]
        for k in range(2, 42):
            compact.append(0.0 if k % 2 == 0 else 2 / math.pi * (math.sin((k + 1) * t) / (k * (k + 1))
                                                                   - math.sin((k - 1) * t) / (k * (k - 1))))
        check_lines(b, compact, rtol=1e-12, floor=1e-15, what=f"symmetric compact c={c}")
    c = 1e-6   # square-wave limit: b_k / c -> 4/(pi k) (-1)^((k-1)/2)
    b = nl.clip_cosine_coefficients(1.0, c, c, 9)
    odd = (1, 3, 5, 7, 9)
    check_lines([b[k] / c for k in odd], [4 / (math.pi * k) * (-1) ** ((k - 1) // 2) for k in odd],
                rtol=1e-9, floor=0.0, what="square-wave limit")


@pytest.mark.parametrize("name", sorted(CLIPS))
def test_clip_against_adaptive_quadrature(name):
    """Second computation: adaptive quadrature with the kinks as break points (SciPy, tests only); per line."""
    A, cp, cm = CLIPS[name]
    b = nl.clip_cosine_coefficients(A, cp, cm, 41)
    q = quad_cosine_coefficients(clip_fn(A, cp, cm), 41, clip_breaks(A, cp, cm))
    check_lines(b, q, rtol=1e-9, floor=QUAD_FLOOR * A, what=name)


def test_clip_near_peak_relative_accuracy():
    """The series branch keeps each line's relative accuracy as the clip level approaches the peak: the pulse
    (A cos u - c)_+ is integrated over [0, t] with the cancellation-free integrand 2A sin((t+u)/2) sin((t-u)/2)."""
    A = 1.0
    for c in (1 - 1e-4, 1 - 1e-8, 1 - 1e-12):
        t = nl._crossing_angle(c, A)
        assert t == pytest.approx(2 * math.asin(math.sqrt((A - c) / (2 * A))), rel=1e-15)
        pulse = nl._pulse_coefficients(A, c, 12)
        ref = []
        for k in range(13):
            v = integrate.quad(lambda u, k=k: 2 * A * math.sin((t + u) / 2) * math.sin((t - u) / 2) * math.cos(k * u),
                               0.0, t, epsabs=0.0, epsrel=1e-13, limit=200)[0]
            ref.append(v / math.pi if k == 0 else 2 * v / math.pi)
        check_lines(pulse, ref, rtol=1e-11, floor=0.0, what=f"pulse c={c}")
    # the two branches agree where they meet ((k+1) t = 1 and t = 0.5)
    for k in (2, 5, 17):
        t = 1.0 / (k + 1)
        series = nl._sin_series_difference(k, t * (1 - 1e-15))
        closed = math.sin((k - 1) * t) / (k - 1) - math.sin((k + 1) * t) / (k + 1)
        assert series == pytest.approx(closed, rel=1e-12)
    t = 0.5
    assert nl._pulse_dc(1.0, t * (1 - 1e-15)) == pytest.approx((math.sin(t) - t * math.cos(t)) / math.pi, rel=1e-13)
    assert nl._pulse_fundamental(1.0, t * (1 - 1e-15)) == pytest.approx(
        (t - math.sin(t) * math.cos(t)) / math.pi, rel=1e-13)


@pytest.mark.parametrize("name", sorted(CLIPS))
def test_clip_parseval_and_mean_square(name):
    """Second computation: the closed-form mean square equals quadrature of clip^2, and Parseval with the a-priori
    tail bound brackets it: 0 <= MS - (b_0^2 + sum_{k<=K} b_k^2/2) <= sum_{k>K} (V/(pi k^2))^2/2."""
    A, cp, cm = CLIPS[name]
    ms = nl.clip_mean_square(A, cp, cm)
    assert ms == pytest.approx(quad_mean_square(clip_fn(A, cp, cm), clip_breaks(A, cp, cm)), rel=1e-12, abs=1e-15)
    K = 2000
    b = nl.clip_cosine_coefficients(A, cp, cm, K)
    tail = nl.harmonic_tail_power(ms, b)
    V = nl.clip_derivative_variation(A, cp, cm)
    tail_bound = (V / math.pi) ** 2 / 2 * (1 / (3 * K ** 3))   # sum_{k>K} k^-4 <= 1/(3 K^3)
    assert 0.0 <= tail <= tail_bound + 64 * np.finfo(float).eps * ms


@pytest.mark.parametrize("name", sorted(CLIPS))
def test_clip_decay_bound_and_variation(name):
    """Certified bound |b_k| <= V/(pi k^2) for k <= 2001; V checked against a fine numerical total variation."""
    A, cp, cm = CLIPS[name]
    V = nl.clip_derivative_variation(A, cp, cm)
    assert V <= 4 * A * (1 + 1e-15)
    b = nl.clip_cosine_coefficients(A, cp, cm, 2001)
    for k in range(1, 2002):
        assert abs(b[k]) <= nl.coefficient_decay_bound(V, k, "kink"), k
    n = 400000
    u = np.linspace(0.0, 2 * math.pi, n + 1)
    x = A * np.cos(u)
    deriv = np.where((x > cp) | (x < -cm), 0.0, -A * np.sin(u))
    numeric = float(np.sum(np.abs(np.diff(deriv))))
    # the variation of samples never exceeds the true variation; at each of the (at most) four jumps per period it
    # can miss at most A h, where the derivative reverses direction after the jump (h the grid step)
    h = 2 * math.pi / n
    assert V - 4 * A * h <= numeric <= V * (1 + 1e-12)


def test_clip_boundaries():
    for A in (0.5, 1.0, 2.0):   # clip at or above the peak: identity, exactly
        assert nl.clip_cosine_coefficients(A, A, A, 6) == [0.0, A, 0.0, 0.0, 0.0, 0.0, 0.0]
        assert nl.clip_cosine_coefficients(A, 1.5 * A, math.inf, 3) == [0.0, A, 0.0, 0.0]
        assert nl.clip_mean_square(A, A, A) == pytest.approx(A * A / 2, rel=1e-15)
    assert nl.clip_cosine_coefficients(0.0, 0.5, 0.5, 3) == [0.0, 0.0, 0.0, 0.0]        # zero drive
    assert nl.clip_cosine_coefficients(0.0, -0.2, 0.5, 2) == [-0.2, 0.0, 0.0]            # zero drive, clipped
    assert nl.clip_cosine_coefficients(1.0, 0.3, -0.3, 3) == [0.3, 0.0, 0.0, 0.0]        # levels meet: constant
    assert nl.clip_cosine_coefficients(1.0, -2.0, 3.0, 2) == [-2.0, 0.0, 0.0]            # always above the level
    b1 = nl.clip_cosine_coefficients(1.0, 0.6, 0.9, 1)                                    # k = 1 only
    assert b1 == nl.clip_cosine_coefficients(1.0, 0.6, 0.9, 5)[:2]
    assert len(nl.clip_cosine_coefficients(1.0, 0.6, 0.9, 0)) == 1
    with pytest.raises(ValueError):
        nl.clip_cosine_coefficients(1.0, -0.5, 0.2, 3)   # -c_minus > c_plus
    with pytest.raises(ValueError):
        nl.clip_cosine_coefficients(-1.0, 0.5, 0.5, 3)
    # symmetric clipping has no even orders and no DC
    b = nl.clip_cosine_coefficients(1.0, 0.37, 0.37, 30)
    assert max(abs(v) for v in b[0::2]) == 0.0


@pytest.mark.parametrize("name, offset, L", [("symmetric 0.9", 0.0, 1024), ("one-sided 0.3", 0.5, 4096)])
def test_p6_successive_differences_understate_clip_error(name, offset, L):
    """P6 (C10): for a kink, the successive difference |b(L/2) - b(L)| UNDERSTATES the true error of b(L), while the
    a-priori aliasing bound (V/pi) sum_m [(mL-k)^-2 + (mL+k)^-2] holds. A record built on successive differences
    alone would therefore declare a false accuracy."""
    A, cp, cm = CLIPS[name]
    K = 15
    exact = nl.clip_cosine_coefficients(A, cp, cm, K)
    g = (lambda x: np.minimum(np.maximum(x, -cm), cp))
    coarse = nl.periodic_trapezoid_cosine_coefficients(g, A, L // 2, K, offset=offset)
    fine = nl.periodic_trapezoid_cosine_coefficients(g, A, L, K, offset=offset)
    err = [abs(a - b) for a, b in zip(fine, exact)]
    succ = max(abs(a - b) for a, b in zip(fine, coarse))
    assert max(err) > 4.0 * succ, (max(err), succ)        # understated by more than 4x (measured 4.6x and 5.9x)
    V = nl.clip_derivative_variation(A, cp, cm)
    for k in range(K + 1):
        assert err[k] <= nl.kink_trapezoid_error_bound(V, L, k), k


@pytest.mark.parametrize("name", ["symmetric 0.5", "asymmetric 0.6/0.9", "both levels below zero"])
def test_clip_trapezoid_within_certified_bound(name):
    """Second computation: the periodic trapezoid (any offset) converges to the closed form within the certified
    aliasing bound at every L and every line."""
    A, cp, cm = CLIPS[name]
    K = 12
    exact = nl.clip_cosine_coefficients(A, cp, cm, K)
    V = nl.clip_derivative_variation(A, cp, cm)
    g = (lambda x: np.minimum(np.maximum(x, -cm), cp))
    for L in (64, 256, 1024, 4096):
        for offset in (0.0, 0.3141592653589793):
            got = nl.periodic_trapezoid_cosine_coefficients(g, A, L, K, offset=offset)
            for k in range(K + 1):
                assert abs(got[k] - exact[k]) <= nl.kink_trapezoid_error_bound(V, L, k), (L, offset, k)


def test_kink_trapezoid_bound_closed_values():
    """Unit: k = 0 equals V pi/(6 L^2); for k >= 1 the bound lies between the M-term partial sum and the partial sum
    plus the integral tail, and is monotone in L."""
    V, L = 4.0, 64
    assert nl.kink_trapezoid_error_bound(V, L, 0) == pytest.approx(V * math.pi / (6 * L * L), rel=1e-11)
    m = np.arange(1, 200001, dtype=np.float64)
    long_sum = V / math.pi * math.fsum((1 / (m * L - 5) ** 2 + 1 / (m * L + 5) ** 2).tolist())
    bound = nl.kink_trapezoid_error_bound(V, L, 5)
    assert long_sum <= bound <= long_sum * (1 + 1e-3)
    assert nl.kink_trapezoid_error_bound(V, 2 * L, 5) < bound
    with pytest.raises(ValueError):
        nl.kink_trapezoid_error_bound(V, 10, 5)


def test_mutation_sign_error_in_asymmetric_clipping(monkeypatch):
    """Mutation: the lower pulse added with sign +1 instead of (-1)^k; caught per line by quadrature."""
    A, cp, cm = CLIPS["asymmetric 0.6/0.9"]
    q = quad_cosine_coefficients(clip_fn(A, cp, cm), 12, clip_breaks(A, cp, cm))
    monkeypatch.setattr(nl, "_negative_side_sign", lambda k: 1)
    with pytest.raises(AssertionError, match="line"):
        check_lines(nl.clip_cosine_coefficients(A, cp, cm, 12), q, rtol=1e-9, floor=QUAD_FLOOR)


def test_mutation_missing_clip_dc_term(monkeypatch):
    """Mutation: the DC term of the pulse dropped; caught at k = 0 by quadrature (asymmetric and one-sided clips)."""
    for name in ("asymmetric 0.6/0.9", "one-sided 0.3"):
        A, cp, cm = CLIPS[name]
        q = quad_cosine_coefficients(clip_fn(A, cp, cm), 6, clip_breaks(A, cp, cm))
        with monkeypatch.context() as mp:
            mp.setattr(nl, "_pulse_dc", lambda amplitude, t: 0.0)
            with pytest.raises(AssertionError, match="line"):
                check_lines(nl.clip_cosine_coefficients(A, cp, cm, 6), q, rtol=1e-9, floor=QUAD_FLOOR)


# ================================================================================================ quantiser

QUANTISERS = {  # (thresholds, levels, A)
    "mid-tread step 1/4, A = 0.93": nl.uniform_quantiser_staircase(0.25, 0.93) + (0.93,),
    "mid-rise step 1/8, A = 0.71": nl.uniform_quantiser_staircase(0.125, 0.71, rule="mid-rise") + (0.71,),
    "3-bit saturating, A = 1.3": nl.uniform_quantiser_staircase(0.25, 1.3, min_level=-1.0, max_level=0.75) + (1.3,),
    "irregular staircase": ([-0.7, -0.1, 0.2, 0.55], [-1.0, -0.4, 0.05, 0.3, 0.9], 0.8),
}


def test_staircase_textbook_series():
    """Unit: a 3-level mid-tread (step 1, A = 1) and a 2-level mid-rise (square wave) by hand."""
    th, lv = nl.uniform_quantiser_staircase(1.0, 1.0)
    assert (th, lv) == ([-0.5, 0.5], [-1.0, 0.0, 1.0])
    b = nl.staircase_cosine_coefficients(th, lv, 1.0, 30)
    expected = [0.0] + [2 / (math.pi * k) * (math.sin(k * math.pi / 3) + math.sin(2 * k * math.pi / 3))
                        for k in range(1, 31)]
    check_lines(b, expected, rtol=1e-13, floor=1e-15, what="3-level")   # floor: rounding of sin(k t), k <= 30
    q = 0.5
    th, lv = nl.uniform_quantiser_staircase(q, 0.3, rule="mid-rise")
    assert (th, lv) == ([0.0], [-0.25, 0.25])
    b = nl.staircase_cosine_coefficients(th, lv, 0.3, 30)
    check_lines(b, [0.0] + [4 / (math.pi * k) * (q / 2) * math.sin(k * math.pi / 2) for k in range(1, 31)],
                rtol=1e-13, floor=1e-15, what="square wave")


@pytest.mark.parametrize("name", sorted(QUANTISERS))
def test_staircase_against_adaptive_quadrature(name):
    """Second computation: piecewise adaptive quadrature between the threshold-crossing angles; per line."""
    th, lv, A = QUANTISERS[name]
    b = nl.staircase_cosine_coefficients(th, lv, A, 41)
    q = quad_cosine_coefficients(staircase_fn(th, lv, A), 41, staircase_breaks(th, A))
    check_lines(b, q, rtol=1e-9, floor=QUAD_FLOOR, what=name)


@pytest.mark.parametrize("name", sorted(QUANTISERS))
def test_staircase_dft_within_koksma_bound(name):
    """Second computation: direct DFT of sampled periods (half-jump values, C14) stays within the certified Koksma
    bound at every L, and its error falls as L grows (jump class: O(1/L), no alias-sum bound exists)."""
    th, lv, A = QUANTISERS[name]
    K = 9
    exact = nl.staircase_cosine_coefficients(th, lv, A, K)
    V = nl.staircase_variation(th, lv, A)
    sup = max(abs(v) for v in lv)
    worst = []
    for L in (256, 2048, 16384):
        for offset in (0.0, 0.25):
            g = (lambda x: staircase_samples(th, lv, x))
            got = nl.periodic_trapezoid_cosine_coefficients(g, A, L, K, offset=offset)
            for k in range(K + 1):
                assert abs(got[k] - exact[k]) <= nl.bounded_variation_trapezoid_error_bound(V, sup, L, k, offset), \
                    (L, offset, k)
            worst.append(max(abs(a - b) for a, b in zip(got, exact)))
    assert worst[-1] < worst[0]


@pytest.mark.parametrize("name", sorted(QUANTISERS))
def test_staircase_mean_square_parseval_and_decay(name):
    """Closed-form mean square equals quadrature of S^2; Parseval tail <= V^2/(2 pi^2 K); |b_k| <= V/(pi k)."""
    th, lv, A = QUANTISERS[name]
    ms = nl.staircase_mean_square(th, lv, A)
    assert ms == pytest.approx(quad_mean_square(staircase_fn(th, lv, A), staircase_breaks(th, A)), rel=1e-12)
    K = 3000
    b = nl.staircase_cosine_coefficients(th, lv, A, K)
    V = nl.staircase_variation(th, lv, A)
    assert 0.0 <= nl.harmonic_tail_power(ms, b) <= V * V / (2 * math.pi ** 2 * K)
    for k in range(1, K + 1):
        assert abs(b[k]) <= nl.coefficient_decay_bound(V, k, "jump"), k


def test_staircase_boundaries():
    th, lv = nl.uniform_quantiser_staircase(0.25, 0.1)                       # drive below the first threshold
    assert (th, lv) == ([], [0.0])
    assert nl.staircase_cosine_coefficients(th, lv, 0.1, 3) == [0.0, 0.0, 0.0, 0.0]
    th, lv = nl.uniform_quantiser_staircase(0.25, 0.0, rule="mid-rise")       # zero drive on a threshold: C14
    assert nl.staircase_cosine_coefficients(th, lv, 0.0, 2) == [0.0, 0.0, 0.0]
    assert nl.staircase_cosine_coefficients([0.0], [1.0, 3.0], 0.0, 1) == [2.0, 0.0]
    # a threshold exactly at the peak contributes nothing to the coefficients
    with_peak = nl.staircase_cosine_coefficients([-0.5, 0.5, 1.0], [-1.0, 0.0, 1.0, 2.0], 1.0, 8)
    without = nl.staircase_cosine_coefficients([-0.5, 0.5], [-1.0, 0.0, 1.0], 1.0, 8)
    check_lines(with_peak, without, rtol=0.0, floor=1e-16)
    assert nl.staircase_variation([-0.5, 0.5, 1.0], [-1.0, 0.0, 1.0, 2.0], 1.0) == 4.0 + 1.0
    # k = 1 only, k = 0 only
    th, lv, A = QUANTISERS["irregular staircase"]
    assert nl.staircase_cosine_coefficients(th, lv, A, 1) == nl.staircase_cosine_coefficients(th, lv, A, 4)[:2]
    with pytest.raises(ValueError):
        nl.staircase_cosine_coefficients([0.2, 0.1], [0, 1, 2], 1.0, 3)
    with pytest.raises(ValueError):
        nl.staircase_cosine_coefficients([0.1], [0, 1, 2], 1.0, 3)
    # saturation removes zero-height steps
    th, lv = nl.uniform_quantiser_staircase(0.25, 2.0, min_level=-0.5, max_level=0.5)
    assert all(b != a for a, b in zip(lv, lv[1:])) and min(lv) == -0.5 and max(lv) == 0.5


def test_mutation_staircase_crossing_angle(monkeypatch):
    """Mutation: crossing angle arccos(|thr|/A) (threshold sign lost); caught per line by quadrature."""
    th, lv, A = QUANTISERS["irregular staircase"]
    q = quad_cosine_coefficients(staircase_fn(th, lv, A), 9, staircase_breaks(th, A))
    original = nl._crossing_angle
    monkeypatch.setattr(nl, "_crossing_angle", lambda level, amplitude: original(abs(level), amplitude))
    with pytest.raises(AssertionError, match="line"):
        check_lines(nl.staircase_cosine_coefficients(th, lv, A, 9), q, rtol=1e-9, floor=QUAD_FLOOR)


# ======================================================================================== smooth saturation

TANH_DRIVES = (0.5, 2.0, 8.0)


@pytest.mark.parametrize("drive", TANH_DRIVES)
def test_tanh_against_adaptive_quadrature_and_record(drive):
    """Second computation: adaptive quadrature, k <= 31, per line; the record's declared accuracy covers the true
    error (quadrature tolerance added); the record states the class, eta and the doubling sequence."""
    A = 1.0
    b, rec = nl.tanh_saturation_coefficients(drive, A, 31)
    q = quad_cosine_coefficients(lambda u: math.tanh(drive * A * math.cos(u)), 31)
    check_lines(b, q, rtol=1e-9, floor=QUAD_FLOOR, what=f"tanh d={drive}")
    assert rec.converged and rec.exactness == nl.CONVERGED and rec.smoothness_class == "analytic"
    assert rec.strip_halfwidth == pytest.approx(math.asinh(math.pi / (2 * drive * A)), rel=1e-15)
    assert rec.points == tuple(sorted(rec.points)) and all(b2 == 2 * a2 for a2, b2 in zip(rec.points, rec.points[1:]))
    assert len(rec.successive_differences) == len(rec.points) - 1
    assert rec.successive_differences[-1] <= rec.tolerance
    assert max(abs(x - y) for x, y in zip(b, q)) <= rec.declared_accuracy + 2 * QUAD_EPSABS
    # odd g: DC and even orders vanish to rounding
    assert max(abs(v) for v in b[0::2]) < 1e-15


@pytest.mark.parametrize("drive", TANH_DRIVES)
def test_tanh_decay_rate_equals_strip_halfwidth(drive):
    """The geometric rate eta = asinh(pi/(2 d A)) is verified: tanh's simple poles give |b_k| ~ C e^{-eta k}; the rate
    fitted over the upper half of the odd orders above the rounding floor agrees within 1e-5 (measured <= 2.4e-7).
    The lower half is excluded because the next pole pair, at asinh(3 pi/(2 d A)), still contributes there (a fit
    from k = 5 is biased by 9.9e-4 at d A = 8). Coefficients by FFT, in the test only."""
    A, L = 1.0, 1 << 14
    u = 2 * math.pi * np.arange(L) / L
    b = 2 * np.fft.rfft(np.tanh(drive * A * np.cos(u))).real / L
    ks = np.arange(5, b.size, 2)
    sel = ks[np.abs(b[ks]) > 1e-12]
    sel = sel[sel >= np.median(sel)]
    rate = -np.polyfit(sel, np.log(np.abs(b[sel])), 1)[0]
    eta = nl.strip_halfwidth([1j * math.pi / (2 * drive), -1j * math.pi / (2 * drive)], A)
    assert rate == pytest.approx(eta, rel=1e-5)


@pytest.mark.parametrize("drive", (0.5, 2.0, 8.0))
def test_arctan_decay_rate_and_quadrature(drive):
    """Another analytic nonlinearity: arctan(d x) has logarithmic branch points at +-j/d, so eta = asinh(1/(d A))
    and |b_k| ~ C e^{-eta k}/k; verified by the k-weighted decay fit (within 1e-5; measured <= 1.1e-7) and by
    quadrature per line."""
    A = 1.0
    eta = nl.strip_halfwidth([1j / drive, -1j / drive], A)
    assert eta == pytest.approx(math.asinh(1 / (drive * A)), rel=1e-14)
    L = 1 << 14
    u = 2 * math.pi * np.arange(L) / L
    bb = 2 * np.fft.rfft(np.arctan(drive * A * np.cos(u))).real / L
    ks = np.arange(5, bb.size, 2)
    sel = ks[np.abs(bb[ks]) > 1e-12]
    rate = -np.polyfit(sel, np.log(sel * np.abs(bb[sel])), 1)[0]
    assert rate == pytest.approx(eta, rel=1e-5)
    b, rec = nl.smooth_saturation_coefficients(lambda x: np.arctan(drive * x), A, 21, strip_halfwidth_rad=eta,
                                               strip_halfwidth_source="branch points of arctan at +-j/d")
    q = quad_cosine_coefficients(lambda u_: math.atan(drive * A * math.cos(u_)), 21)
    check_lines(b, q, rtol=1e-9, floor=QUAD_FLOOR, what=f"arctan d={drive}")
    assert rec.strip_halfwidth_source.startswith("branch points")


def test_biased_tanh_asymmetric_saturation():
    """Biased tanh: DC and even orders appear (asymmetric saturation); quadrature per line; eta from the shifted
    poles equals |Im arccos(z/A)| computed by cmath (a second formula for the Bernstein parameter)."""
    import cmath
    d, beta, A = 2.0, 0.3, 1.0
    b, rec = nl.tanh_saturation_coefficients(d, A, 12, bias=beta)
    q = quad_cosine_coefficients(lambda u: math.tanh(d * (A * math.cos(u) + beta)) - math.tanh(d * beta), 12)
    check_lines(b, q, rtol=1e-9, floor=QUAD_FLOOR, what="biased tanh")
    assert b[0] == pytest.approx(-0.3204, abs=1e-4) and b[2] == pytest.approx(-0.2232, abs=1e-4)  # round 1, V5
    z = complex(-beta, math.pi / (2 * d))
    assert rec.strip_halfwidth == pytest.approx(abs(cmath.acos(z / A).imag), rel=1e-12)


def test_strip_halfwidth_boundaries():
    assert nl.strip_halfwidth([1j], 0.0) == math.inf
    assert nl.strip_halfwidth([], 1.0) == math.inf
    with pytest.raises(ValueError):
        nl.strip_halfwidth([0.5 + 0j], 1.0)     # singularity inside the drive range
    assert nl.strip_halfwidth([2.0 + 0j], 1.0) == pytest.approx(math.acosh(2.0), rel=1e-15)


def test_smooth_saturation_boundaries_and_non_convergence():
    b, rec = nl.tanh_saturation_coefficients(3.0, 0.0, 4)          # zero drive
    assert b == [0.0, 0.0, 0.0, 0.0, 0.0] and rec.converged
    b1, _ = nl.tanh_saturation_coefficients(2.0, 0.7, 1)           # k = 1 only
    b5, _ = nl.tanh_saturation_coefficients(2.0, 0.7, 5)
    assert b1[1] == pytest.approx(b5[1], rel=1e-14, abs=1e-16)
    with pytest.raises(nl.ReferenceNotConverged) as exc:
        nl.smooth_saturation_coefficients(lambda x: np.tanh(8.0 * x), 1.0, 31, max_points=64)
    assert exc.value.code == "REFERENCE_NOT_CONVERGED"
    with pytest.raises(ValueError):
        nl.periodic_trapezoid_cosine_coefficients(np.tanh, 1.0, 16, 8)   # K must be < L/2


def test_tanh_successive_differences_are_conservative():
    """Contrast with P6: for an analytic integrand the true error of b(L) is below the successive difference that
    ended the doubling, so the analytic record is valid (round 1, V5)."""
    for drive in TANH_DRIVES:
        b, rec = nl.tanh_saturation_coefficients(drive, 1.0, 15)
        g = (lambda x, d=drive: np.tanh(d * x))
        coarse = nl.periodic_trapezoid_cosine_coefficients(g, 1.0, rec.points[-2], 15)
        truth = quad_cosine_coefficients(lambda u, d=drive: math.tanh(d * math.cos(u)), 15)
        err_coarse = max(abs(a - t) for a, t in zip(coarse, truth))
        err_fine = max(abs(a - t) for a, t in zip(b, truth))
        assert err_fine <= rec.successive_differences[-1] + 2 * QUAD_EPSABS
        assert err_fine <= err_coarse + 2 * QUAD_EPSABS


def test_mutation_trapezoid_missing_factor_two(monkeypatch):
    """Mutation: the trapezoid rule loses the factor 2 of the one-sided cosine coefficients; caught by quadrature."""
    q = quad_cosine_coefficients(lambda u: math.tanh(2.0 * math.cos(u)), 9)
    original = nl.periodic_trapezoid_cosine_coefficients

    def mutated(g, amplitude, points, max_order, offset=0.0):
        out = original(g, amplitude, points, max_order, offset)
        return out[:1] + [v / 2 for v in out[1:]]

    monkeypatch.setattr(nl, "periodic_trapezoid_cosine_coefficients", mutated)
    b, _ = nl.tanh_saturation_coefficients(2.0, 1.0, 9)
    with pytest.raises(AssertionError, match="line"):
        check_lines(b, q, rtol=1e-9, floor=QUAD_FLOOR)


# ============================================================================================== two-tone IMD

def collision_free(k1, k2, n, order):
    """Every product of order <= ``order`` on a distinct bin strictly between DC and Nyquist (integers)."""
    seen = set()
    for m1 in range(-order, order + 1):
        for m2 in range(-order, order + 1):
            if abs(m1) + abs(m2) > order or (m1, m2) == (0, 0):
                continue
            b = m1 * k1 + m2 * k2
            if b < 0:
                continue
            if b == 0 or 2 * b >= n or b in seen:
                return False
            seen.add(b)
    return True


def convolution_table(coeffs, a1, a2):
    """E(m1, m2) by exact repeated multiplication of the Laurent polynomial of x (a distinct algorithm)."""
    x = {(1, 0): F(a1) / 2, (-1, 0): F(a1) / 2, (0, 1): F(a2) / 2, (0, -1): F(a2) / 2}
    power, total = {(0, 0): F(1)}, {}
    for n, a in enumerate(coeffs):
        if n > 0:
            nxt = {}
            for (p1, p2), v in power.items():
                for (q1, q2), w in x.items():
                    key = (p1 + q1, p2 + q2)
                    nxt[key] = nxt.get(key, F(0)) + v * w
            power = nxt
        for key, v in power.items():
            total[key] = total.get(key, F(0)) + F(a) * v
    return total


def two_tone_frame(coeffs, k1, k2, n, a1, a2, p1, p2):
    m = np.arange(n, dtype=np.int64)
    x = (float(a1) * np.cos(2 * math.pi * ((k1 * m) % n).astype(np.float64) / n + p1)
         + float(a2) * np.cos(2 * math.pi * ((k2 * m) % n).astype(np.float64) / n + p2))
    return poly_eval(coeffs, x)


def dft_bins(y, bins):
    y = np.asarray(y, dtype=np.float64)
    n = y.size
    m = np.arange(n, dtype=np.int64)
    out = {}
    for k in bins:
        arg = 2 * math.pi * ((k * m) % n).astype(np.float64) / n
        x = complex(math.fsum((y * np.cos(arg)).tolist()), -math.fsum((y * np.sin(arg)).tolist()))
        out[k] = x / n if k == 0 or 2 * k == n else 2 * x / n
    return out


IMD_POLYS = {
    "cubic": [F(0), F(1), F(1, 7), F(-2, 9)],
    "quintic": [F(0), F(1), F(0), F(-1, 3), F(0), F(1, 5)],
    "asymmetric quintic": [F(1, 20), F(1), F(1, 4), F(-1, 6), F(1, 8), F(-1, 20)],
}


def test_two_tone_cubic_closed_forms():
    """Unit: the nine cubic closed forms (plan N3.4), exact rational equality."""
    a1, a2, a3 = F(1), F(1, 7), F(-2, 9)
    A1, A2 = F(1, 3), F(1, 5)
    prods = {(p.m1, p.m2): p for p in nl.two_tone_products([0, a1, a2, a3], 263, 331, A1, A2)}
    c = (lambda m1, m2: prods[(m1, m2)].coefficient)
    assert c(-1, 1) == a2 * A1 * A2 and c(1, 1) == a2 * A1 * A2
    assert c(2, 0) == a2 * A1 ** 2 / 2
    assert c(2, -1) == F(3, 4) * a3 * A1 ** 2 * A2 and c(-1, 2) == F(3, 4) * a3 * A1 * A2 ** 2
    assert c(2, 1) == F(3, 4) * a3 * A1 ** 2 * A2 and c(3, 0) == a3 * A1 ** 3 / 4
    assert c(1, 0) == a1 * A1 + a3 * (F(3, 4) * A1 ** 3 + F(3, 2) * A1 * A2 ** 2)
    assert c(0, 0) == a2 * (A1 ** 2 + A2 ** 2) / 2
    assert prods[(2, -1)].frequency == 2 * 263 - 331 and prods[(2, -1)].order == 3


@pytest.mark.parametrize("name", sorted(IMD_POLYS))
def test_two_tone_against_direct_dft(name):
    """Second computation: direct DFT of a coherent sampled frame (N = 256, bins 4 and 19, collision-free to order 5
    in integers), per line, including DC; nothing outside the predicted bins."""
    coeffs = IMD_POLYS[name]
    n, k1, k2 = 256, 4, 19
    assert collision_free(k1, k2, n, 5)
    drives = [(F(1, 3), F(1, 5), 0.3, -1.2), (F(1, 2), F(1, 2), 1.0, 2.0), (F(3, 5), F(1, 5), -0.5, 0.9)]
    for (a1, a2, p1, p2) in drives:
        prods = nl.two_tone_products(coeffs, k1, k2, a1, a2, p1, p2)
        assert all(p.frequency.denominator == 1 for p in prods)
        bins = [int(p.frequency) for p in prods]
        assert len(set(bins)) == len(bins)
        y = two_tone_frame(coeffs, k1, k2, n, a1, a2, p1, p2)
        got = dft_bins(y, range(n // 2 + 1))
        check_lines([got[b] for b in bins], [p.amplitude for p in prods], rtol=1e-12, floor=1e-15,
                    what=f"{name} {a1},{a2}")
        others = [abs(v) for b, v in got.items() if b not in set(bins)]
        assert max(others) < 1e-15


@pytest.mark.parametrize("name", sorted(IMD_POLYS))
def test_two_tone_against_repeated_convolution(name):
    """Second computation: exact repeated convolution of the Laurent polynomial (rational equality, every label)."""
    coeffs = IMD_POLYS[name]
    a1, a2 = F(2, 3), F(-3, 7)
    E = convolution_table(coeffs, a1, a2)
    prods = nl.two_tone_products(coeffs, 5, 13, a1, a2, include_zero=True)
    seen = set()
    for p in prods:
        e = E.get((p.m1, p.m2), F(0))
        assert p.coefficient == (e if (p.m1, p.m2) == (0, 0) else 2 * e), (p.m1, p.m2)
        seen.add((p.m1, p.m2))
        seen.add((-p.m1, -p.m2))
    assert {k for k, v in E.items() if v != 0} <= seen


def test_two_tone_reduces_to_chebyshev():
    """Consistency: with A2 = 0 the products (m, 0) are the single-tone Chebyshev coefficients (multinomial versus
    binomial computation)."""
    coeffs, A = IMD_POLYS["asymmetric quintic"], F(7, 9)
    b = nl.chebyshev_cosine_coefficients(coeffs, A)
    prods = nl.two_tone_products(coeffs, 3, 11, A, 0)
    assert all(p.m2 == 0 for p in prods)
    assert {p.m1: p.coefficient for p in prods} == {k: v for k, v in enumerate(b) if v != 0}


def test_two_tone_coincident_frequencies_and_dc_convention():
    """f2 = 2 f1: several labels share a frequency, including frequency 0 ((2, -1) and its conjugate). Each label is
    listed once with the C3 convention; summing complex amplitudes per frequency (Re{c} at 0) reproduces the DFT."""
    coeffs = IMD_POLYS["asymmetric quintic"]
    n, k1, k2, a1, a2, p1, p2 = 128, 5, 10, F(2, 5), F(1, 3), 0.7, -0.4
    prods = nl.two_tone_products(coeffs, k1, k2, a1, a2, p1, p2)
    labels = [(p.m1, p.m2) for p in prods]
    assert len(labels) == len(set(labels)) and (2, -1) in labels and (-2, 1) not in labels
    zero = [p for p in prods if p.frequency == 0 and (p.m1, p.m2) != (0, 0)]
    assert zero and all(p.m1 > 0 or (p.m1 == 0 and p.m2 > 0) for p in zero)
    sums = {}
    for p in prods:
        b = int(p.frequency)
        sums[b] = sums.get(b, 0) + (complex(p.amplitude.real, 0.0) if b == 0 else p.amplitude)
    y = two_tone_frame(coeffs, k1, k2, n, a1, a2, p1, p2)
    got = dft_bins(y, sorted(sums))
    check_lines([got[b] for b in sorted(sums)], [sums[b] for b in sorted(sums)], rtol=1e-12, floor=1e-15,
                what="coincident")


def test_two_tone_structure_and_boundaries():
    coeffs = IMD_POLYS["quintic"]
    prods = nl.two_tone_products(coeffs, F(7, 2), F(9, 2), F(1, 2), F(1, 3), 0.2, 0.9)
    for p in prods:   # odd polynomial: odd orders only; frequency exact
        assert p.order % 2 == 1 and p.frequency == p.m1 * F(7, 2) + p.m2 * F(9, 2)
        psi = math.remainder(np.angle(p.amplitude) - p.m1 * 0.2 - p.m2 * 0.9, 2 * math.pi)   # C17, 0 or pi
        assert min(abs(psi), abs(abs(psi) - math.pi)) < 1e-12
    assert prods == sorted(prods, key=lambda p: (p.frequency, p.order, p.m1, p.m2))
    assert max(p.order for p in nl.two_tone_products(coeffs, 3, 7, 1, 1, max_order=3)) == 3
    # degree 0 and 1, zero drive
    assert [(p.m1, p.m2, p.coefficient) for p in nl.two_tone_products([F(1, 4)], 3, 7, 1, 1)] == [(0, 0, F(1, 4))]
    lin = nl.two_tone_products([0, F(3)], 3, 7, F(1, 2), F(1, 5))
    assert [(p.m1, p.m2, p.coefficient) for p in lin] == [(1, 0, F(3, 2)), (0, 1, F(3, 5))]
    assert [(p.m1, p.m2) for p in nl.two_tone_products(coeffs, 3, 7, 0, 0)] == []
    assert len(nl.two_tone_products([0, 0, 1], 3, 7, 0, 0, include_zero=True)) > 0
    with pytest.raises(TypeError):
        nl.two_tone_products(coeffs, 1000.0, 1200, 1, 1)      # C2: no float frequencies
    with pytest.raises(ValueError):
        nl.two_tone_products(coeffs, 0, 1200, 1, 1)


def test_mutation_missing_multinomial_factor(monkeypatch):
    """Mutation: the multinomial factor n!/(r1! s1! r2! s2!) replaced by 1; caught per line by the direct DFT and by
    the repeated convolution."""
    coeffs, n, k1, k2, a1, a2 = IMD_POLYS["cubic"], 256, 4, 19, F(1, 3), F(1, 5)
    monkeypatch.setattr(nl, "_multinomial", lambda *args: 1)
    prods = nl.two_tone_products(coeffs, k1, k2, a1, a2, 0.3, -1.2)
    got = dft_bins(two_tone_frame(coeffs, k1, k2, n, a1, a2, 0.3, -1.2), [int(p.frequency) for p in prods])
    with pytest.raises(AssertionError, match="line"):
        check_lines([got[int(p.frequency)] for p in prods], [p.amplitude for p in prods], rtol=1e-12, floor=1e-15)
    E = convolution_table(coeffs, a1, a2)
    assert any(p.coefficient != (E[(p.m1, p.m2)] if (p.m1, p.m2) == (0, 0) else 2 * E[(p.m1, p.m2)])
               for p in nl.two_tone_products(coeffs, k1, k2, a1, a2))


# ============================================================================================ THD and THD+N

def test_thd_uses_m1_definitions():
    """THD and THD+N are the M1 definitions (reference/analytic.py) applied to the line magnitudes; DC is never
    counted; exact for a cubic: THD = |a3 A^3/4|/|a1 A + 3 a3 A^3/4|."""
    a1, a3, A = F(1), F(-1, 3), F(4, 5)
    b = nl.chebyshev_cosine_coefficients([F(1, 9), a1, 0, a3], A)
    expected = abs(float(a3 * A ** 3 / 4)) / abs(float(a1 * A + F(3, 4) * a3 * A ** 3))
    assert nl.harmonic_thd(b) == pytest.approx(expected, rel=1e-15)
    assert nl.harmonic_thd(b) == ref1.thd_ratio([abs(float(v)) for v in b[1:]])
    c = nl.complex_amplitudes(b, 1.1)
    assert nl.harmonic_thd(c) == pytest.approx(nl.harmonic_thd(b), rel=1e-15)
    assert nl.harmonic_thdn(b, in_band_noise_power=1e-6) == ref1.thdn_ratio_deterministic(
        abs(float(b[1])), [abs(float(v)) for v in b[2:]], 1e-6)
    assert nl.harmonic_thdn(b) == pytest.approx(nl.harmonic_thd(b), rel=1e-15)   # no noise: THD+N = THD
    # band limit: K = 2 excludes the third harmonic
    assert nl.harmonic_thdn(b, max_order=2) == 0.0
    with pytest.raises(ValueError):
        nl.harmonic_thd([1.0, 0.0, 0.5])
    assert nl.harmonic_thd(nl.chebyshev_cosine_coefficients([0, 2], F(1, 3))) == 0.0     # linear: THD 0


def test_thd_of_sampled_polynomial_output():
    """Second computation: THD from a direct DFT of a sampled period (P > 2 deg) equals harmonic_thd."""
    coeffs, A = POLYNOMIALS["asymmetric quintic with offset"], F(9, 10)
    b = nl.chebyshev_cosine_coefficients(coeffs, A)
    lines = dft_lines(poly_eval(coeffs, sampled_drive(A, 0.5, 64)), 5)
    assert nl.harmonic_thd(lines) == pytest.approx(nl.harmonic_thd(b), rel=1e-13)
    assert nl.harmonic_thdn(lines, 4, 2e-5) == pytest.approx(nl.harmonic_thdn(b, 4, 2e-5), rel=1e-13)


@pytest.mark.parametrize("name", ["symmetric 0.5", "asymmetric 0.6/0.9", "one-sided 0.3"])
def test_full_order_thd_of_clip(name):
    """Full-order THD from the closed-form mean square equals the value from quadrature alone (time-domain MS, b_0 and
    b_1 by quadrature), and the limited-order THD converges to it from below with the 1/k^2 tail."""
    A, cp, cm = CLIPS[name]
    b = nl.clip_cosine_coefficients(A, cp, cm, 4001)
    full = nl.full_order_thd(nl.clip_mean_square(A, cp, cm), b[0], b[1])
    f, br = clip_fn(A, cp, cm), clip_breaks(A, cp, cm)
    q = quad_cosine_coefficients(f, 1, br)
    p_h = quad_mean_square(f, br) - q[0] ** 2 - q[1] ** 2 / 2
    assert full == pytest.approx(math.sqrt(2 * p_h) / abs(q[1]), rel=1e-10)
    limited = nl.harmonic_thd(b)
    assert limited <= full and full - limited < 1e-9
    # THD+N without noise and with every order in band equals the full-order THD; DC never enters
    assert nl.harmonic_thdn(b) == pytest.approx(limited, rel=1e-14)


def test_full_order_thd_of_quantiser_and_tail_power():
    th, lv, A = QUANTISERS["mid-tread step 1/4, A = 0.93"]
    b = nl.staircase_cosine_coefficients(th, lv, A, 1)
    full = nl.full_order_thd(nl.staircase_mean_square(th, lv, A), b[0], b[1])
    f, br = staircase_fn(th, lv, A), staircase_breaks(th, A)
    q = quad_cosine_coefficients(f, 1, br)
    assert full == pytest.approx(math.sqrt(2 * (quad_mean_square(f, br) - q[0] ** 2 - q[1] ** 2 / 2)) / q[1],
                                 rel=1e-9)
    # identity: no harmonic power
    assert nl.full_order_thd(nl.clip_mean_square(1.0, 2.0, 2.0), 0.0, 1.0) == 0.0
    with pytest.raises(ValueError):
        nl.harmonic_tail_power(0.1, [0.0, 1.0])            # inconsistent: MS below the fundamental's power


def test_mutation_thdn_power_not_halved(monkeypatch):
    """Mutation: the M1 THD+N with amplitude^2 instead of amplitude^2/2 for the harmonics; caught against the
    time-domain residual power of the clip (quadrature)."""
    A, cp, cm = CLIPS["asymmetric 0.6/0.9"]
    b = nl.clip_cosine_coefficients(A, cp, cm, 4001)
    f, br = clip_fn(A, cp, cm), clip_breaks(A, cp, cm)
    q = quad_cosine_coefficients(f, 1, br)
    truth = math.sqrt(quad_mean_square(f, br) - q[0] ** 2 - q[1] ** 2 / 2) / (abs(q[1]) / math.sqrt(2))
    assert nl.harmonic_thdn(b) == pytest.approx(truth, rel=1e-6)

    def mutated(fundamental_amplitude, other_in_band_amplitudes, in_band_noise_power=0.0):
        p = math.fsum(a * a for a in other_in_band_amplitudes) + in_band_noise_power
        return math.sqrt(p) / (fundamental_amplitude / math.sqrt(2.0))

    monkeypatch.setattr(nl, "thdn_ratio_deterministic", mutated)
    assert nl.harmonic_thdn(b) != pytest.approx(truth, rel=1e-6)


# ================================================================================================= module

def test_every_public_function_states_exactness_units_and_phase():
    """C13: every reference function carries its convention (units, phase) and its exactness class."""
    public = {name for name, obj in vars(nl).items()
              if inspect.isfunction(obj) and not name.startswith("_") and obj.__module__ == nl.__name__}
    assert public == set(nl.EXACTNESS)
    for name, cls in nl.EXACTNESS.items():
        assert cls in (nl.EXACT, nl.CERTIFIED_BOUND, nl.CONVERGED, nl.NUMERICAL_RULE)
        doc = inspect.getdoc(getattr(nl, name)) or ""
        assert f"Exactness: {cls}" in doc, name
        assert "unit" in doc.lower() and "phase" in doc.lower(), name


def test_module_imports_only_numpy_stdlib_and_reference_analytic():
    """Stricter than the shared independence test: no SciPy, no analysers, and the only DSP-Lab imports are the M1
    reference module (for the THD definitions) and, from round 3, the shared convergence module (record and
    exception; round-2 decision of the integration authority on imports within the reference library)."""
    tree = ast.parse(Path(nl.__file__).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    allowed = {"__future__", "math", "dataclasses", "fractions", "numbers", "typing", "numpy",
               "dsp_lab.reference.analytic", "dsp_lab.reference.convergence"}
    assert names <= allowed, names - allowed
    # C1: no FFT call anywhere in the reference (DFT-equivalent sums are direct)
    used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | {
        n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    assert not any("fft" in name.lower() for name in used)


def test_deterministic():
    """Two calls give bit-identical results (no state, no randomness)."""
    for _ in range(2):
        results = [nl.clip_cosine_coefficients(1.0, 0.6, 0.9, 50), nl.tanh_saturation_coefficients(2.0, 1.0, 9)[0],
                   nl.staircase_cosine_coefficients(*QUANTISERS["irregular staircase"], 20),
                   [p.amplitude for p in nl.two_tone_products(IMD_POLYS["cubic"], 3, 7, F(1, 2), F(1, 3), 0.1, 0.2)]]
        if _ == 0:
            first = results
    assert results == first


def test_quadrature_cross_checks_raise_no_warnings():
    """The SciPy cross-checks run with tolerances that produce no IntegrationWarning (warnings are errors here); this
    records that no warning is being swallowed."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        quad_cosine_coefficients(clip_fn(1.0, 0.6, 0.9), 41, clip_breaks(1.0, 0.6, 0.9))
        quad_cosine_coefficients(lambda u: math.tanh(8.0 * math.cos(u)), 31)
    assert not caught, [str(w.message) for w in caught]
