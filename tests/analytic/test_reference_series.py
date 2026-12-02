"""Tests of the independent oscillator-spectra reference ``dsp_lab.reference.series`` (C13 owner: M2.6).

Every reference function has four kinds of test (C13; review document 16 §7):
- unit tests against closed forms;
- boundary tests;
- a check against a second, mathematically distinct computation written here: Gauss-Legendre quadrature of the
  waveform definition, a direct DFT with exact integer angle reduction, ``scipy.special.jv`` (allowed in tests only),
  trapezoid quadrature of the Bessel integral, a Newton solution of Kepler's equation, sequential register
  simulation, a brute-force argmin, or Decimal logarithms;
- mutation tests.

The mutation tests monkeypatch the module's own helpers, so each mutation runs through the real code path. The test
then asserts that the same independent check that passes for the correct code fails for the mutant. Mutations:
- the J_{-n} sign omitted;
- conjugation omitted at reflection;
- a power sum instead of a complex sum;
- the half-jump convention replaced by the one-sided value;
- the accumulator increment truncated instead of rounded.

Line checks are per line and relative to each line's level (P13): |measured - predicted| <= rel |predicted| + floor.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_series.py
"""

from __future__ import annotations

import ast
import cmath
import math
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
import scipy.special

from dsp_lab.reference import series as S
from dsp_lab.reference.analytic import cents as analytic_cents

PI_50 = Decimal("3.14159265358979323846264338327950288419716939937510")


# ---------------------------------------------------------------------------------------------- helpers
def direct_dft(x, bins) -> np.ndarray:
    """X[b] = sum_n x[n] e^{-j 2 pi b n / N} by direct summation, with b n reduced mod N in integers (no FFT)."""
    x = np.asarray(x, dtype=np.float64)
    N = x.size
    b = np.asarray(bins, dtype=np.int64)
    n = np.arange(N, dtype=np.int64)
    out = np.empty(b.size, dtype=np.complex128)
    step = max(1, (1 << 20) // N)
    for s in range(0, b.size, step):
        kn = np.outer(b[s:s + step], n) % N
        out[s:s + step] = np.exp((-2j * np.pi / N) * kn) @ x
    return out


def line_violation(meas, pred, rel: float, floor: float) -> float:
    """P13: max over lines of |meas - pred| / (rel |pred| + floor). A value <= 1 passes."""
    meas = np.asarray(meas)
    pred = np.asarray(pred)
    return float(np.max(np.abs(meas - pred) / (rel * np.abs(pred) + floor)))


def gl_series(func, segments, orders, nodes: int = 24, sub: int = 32) -> np.ndarray:
    """c_0 = int_0^1 x, c_k = 2 int_0^1 x(t) e^{-j 2 pi k t} dt by composite Gauss-Legendre on each smooth segment
    (a, b) of the pointwise definition ``func`` (written in the test, independent of the module)."""
    xg, wg = np.polynomial.legendre.leggauss(nodes)
    ks = np.asarray(orders)
    acc = np.zeros(ks.size, dtype=np.complex128)
    for a, b in segments:
        edges = np.linspace(a, b, sub + 1)
        for lo, hi in zip(edges[:-1], edges[1:]):
            t = 0.5 * (hi - lo) * xg + 0.5 * (hi + lo)
            wt = 0.5 * (hi - lo) * wg
            acc += (np.exp(-2j * np.pi * np.outer(ks, t)) * (func(t) * wt)).sum(axis=1)
    return np.where(ks == 0, acc.real + 0j, 2.0 * acc)


def frac(t):
    return t - np.floor(t)


ORDERS = np.arange(0, 65)


# ------------------------------------------------------------------------------------- waveform series
WAVEFORMS = {
    "saw": (lambda t: 2 * t - 1, [(0.0, 1.0)], lambda k: S.saw_series(k)),
    "square": (lambda t: np.where(t < 0.5, 1.0, -1.0), [(0.0, 0.5), (0.5, 1.0)], lambda k: S.square_series(k)),
    "triangle": (lambda t: 2 * np.abs(2 * t - 1) - 1, [(0.0, 0.5), (0.5, 1.0)], lambda k: S.triangle_series(k)),
    "pulse_1_4": (lambda t: np.where(t < 0.25, 1.0, -1.0), [(0.0, 0.25), (0.25, 1.0)],
                  lambda k: S.pulse_series(k, F(1, 4))),
    "pulse_1_10_unipolar": (lambda t: np.where(t < 0.1, 1.0, 0.0), [(0.0, 0.1), (0.1, 1.0)],
                            lambda k: S.pulse_series(k, F(1, 10), unipolar=True)),
    "pulse_3_7": (lambda t: np.where(t < 3 / 7, 1.0, -1.0), [(0.0, 3 / 7), (3 / 7, 1.0)],
                  lambda k: S.pulse_series(k, F(3, 7))),
}


@pytest.mark.parametrize("name", sorted(WAVEFORMS))
def test_waveform_series_against_quadrature(name):
    func, segs, series = WAVEFORMS[name]
    q = gl_series(func, segs, ORDERS)
    c = series(ORDERS)
    assert line_violation(c, q, 1e-12, 1e-14) <= 1.0


def test_waveform_closed_forms_equal_step_plus_ramp():
    pairs = [(S.saw_waveform(), S.saw_series(ORDERS)), (S.square_waveform(), S.square_series(ORDERS)),
             (S.triangle_waveform(), S.triangle_series(ORDERS)),
             (S.pulse_waveform(F(3, 7)), S.pulse_series(ORDERS, F(3, 7))),
             (S.pulse_waveform(F(1, 10), unipolar=True), S.pulse_series(ORDERS, F(1, 10), unipolar=True))]
    for wf, closed in pairs:
        assert line_violation(S.step_ramp_series(wf, ORDERS), closed, 1e-13, 1e-15) <= 1.0


def test_waveform_unit_values():
    assert S.saw_series([0, 1, 2]) == pytest.approx([0, 2j / math.pi, 1j / math.pi], rel=1e-15)
    assert S.square_series([1, 2, 3]) == pytest.approx([-4j / math.pi, 0, -4j / (3 * math.pi)], rel=1e-15)
    assert S.triangle_series([1, 3]) == pytest.approx([8 / math.pi ** 2, 8 / (9 * math.pi ** 2)], rel=1e-15)
    # Parseval: the power of the closed forms (with tail bounds) equals the time-domain power
    for name, total in (("saw", 1 / 3), ("square", 1.0), ("triangle", 1 / 3)):
        c = {"saw": S.saw_series, "square": S.square_series, "triangle": S.triangle_series}[name](np.arange(1, 4001))
        partial = math.fsum(np.abs(c) ** 2 / 2)
        tb = S.waveform_tail_bound(name, 4000)
        assert partial <= total <= partial + tb.mean_square_bound


def test_pulse_relations_and_duty_boundaries():
    k = np.arange(0, 41)
    assert np.array_equal(S.pulse_series(k, F(1, 2)), S.square_series(k) + np.where(k == 0, 0.0, 0.0))
    uni, bip = S.pulse_series(k, F(2, 9), unipolar=True), S.pulse_series(k, F(2, 9))
    assert line_violation(uni[1:], bip[1:] / 2, 1e-15, 1e-300) <= 1.0 and uni[0] == pytest.approx(2 / 9)
    # D = 0 and D = 1: constants
    assert np.all(S.pulse_series(k, 0)[1:] == 0) and S.pulse_series(k, 0)[0] == -1
    assert np.all(S.pulse_series(k, 1)[1:] == 0) and S.pulse_series(k, 1)[0] == 1
    # D -> 0+ and 1-: exact argument reduction keeps the relative accuracy (P12)
    eps = F(1, 10 ** 12)
    kk = np.arange(1, 41)
    e = float(eps)
    small = S.pulse_series(kk, eps)
    exp_small = 4 * e * (1 - 1j * np.pi * kk * e)  # 4 eps e^{-j pi k eps} sinc: error O(eps^2) relative
    assert line_violation(small, exp_small, 1e-14, 1e-300) <= 1.0
    near_one = S.pulse_series(kk, 1 - eps)
    exp_one = -4 * e * (1 + 1j * np.pi * kk * e)
    assert line_violation(near_one, exp_one, 1e-14, 1e-300) <= 1.0
    # the unreduced float evaluation loses ~4 digits there; the reduction is what makes the reference exact
    naive = (4 / (np.pi * kk)) * np.sin(np.pi * kk * float(1 - eps))
    assert np.max(np.abs(naive - exp_one.real) / np.abs(exp_one.real)) > 1e-6
    with pytest.raises(ValueError):
        S.pulse_series(k, F(11, 10))


def test_orders_validation():
    with pytest.raises(ValueError):
        S.saw_series([-1])
    with pytest.raises(TypeError):
        S.saw_series([1.5])


def test_waveform_tail_bounds_hold_and_are_tight():
    for K in (0, 1, 10, 100):
        exact_saw = (2 / math.pi ** 2) * (math.pi ** 2 / 6 - math.fsum(1 / k ** 2 for k in range(1, K + 1)))
        b = S.waveform_tail_bound("saw", K)
        assert b.smoothness == S.SMOOTHNESS_JUMP and b.sup_bound is None
        assert exact_saw <= b.mean_square_bound <= 1.25 * exact_saw
        odd = [k for k in range(1, K + 1) if k % 2]
        exact_tri_sup = (8 / math.pi ** 2) * (math.pi ** 2 / 8 - math.fsum(1 / k ** 2 for k in odd))
        bt = S.waveform_tail_bound("triangle", K)
        assert bt.smoothness == S.SMOOTHNESS_KINK
        assert exact_tri_sup <= bt.sup_bound  # the triangle's uniform truncation error equals this sum (at t = 0)
        D = F(1, 10)
        ck = S.pulse_series(np.arange(1, K + 1), D)
        exact_pulse = 4 * 0.1 * 0.9 - math.fsum(np.abs(ck) ** 2 / 2)
        assert exact_pulse <= S.waveform_tail_bound("pulse", K, duty=D).mean_square_bound
    assert S.waveform_tail_bound("pulse", 3, duty=0).mean_square_bound == 0.0


# ------------------------------------------------------------------------------ step-plus-ramp, hard sync
def _sync_def(slave_func, r: F):
    """Hard-synced slave written from the definition slave(frac(r t)), with its smooth segments."""
    rf = float(r)
    return lambda t: slave_func(frac(rf * t))


SYNC_CASES = [
    ("saw_17_10", S.saw_waveform(), lambda u: 2 * u - 1, F(17, 10), [F(0)]),
    ("saw_5_2", S.saw_waveform(), lambda u: 2 * u - 1, F(5, 2), [F(0)]),
    ("saw_2_3", S.saw_waveform(), lambda u: 2 * u - 1, F(2, 3), [F(0)]),
    ("triangle_10_3", S.triangle_waveform(), lambda u: 2 * np.abs(2 * u - 1) - 1, F(10, 3), [F(0), F(1, 2)]),
    ("pulse_7_3", S.pulse_waveform(F(2, 5)), lambda u: np.where(u < 0.4, 1.0, -1.0), F(7, 3), [F(0), F(2, 5)]),
]


@pytest.mark.parametrize("case", SYNC_CASES, ids=[c[0] for c in SYNC_CASES])
def test_hard_sync_series_against_quadrature_of_definition(case):
    _, slave, func, r, slave_breaks = case
    pts = sorted({float((j + b) / r) for j in range(0, int(r) + 2) for b in slave_breaks if (j + b) / r < 1} | {1.0})
    segs = list(zip(pts[:-1], pts[1:]))
    q = gl_series(_sync_def(func, r), segs, ORDERS)
    c = S.step_ramp_series(S.hard_sync(slave, r), ORDERS)
    assert line_violation(c, q, 1e-11, 1e-14) <= 1.0


def test_hard_sync_boundaries():
    k = np.arange(0, 40)
    # ratio 1: the slave itself
    assert S.hard_sync(S.saw_waveform(), 1) == S.saw_waveform()
    # integer ratio 3: the slave at harmonic 3
    c3 = S.step_ramp_series(S.hard_sync(S.triangle_waveform(), 3), np.arange(0, 61))
    tri = S.triangle_series(np.arange(0, 21))
    assert line_violation(c3[::3], tri, 1e-13, 1e-15) <= 1.0
    assert np.max(np.abs(np.delete(c3, np.arange(0, 61, 3)))) < 1e-15
    with pytest.raises(ValueError):
        S.hard_sync(S.saw_waveform(), 0)
    # the reset jump at phi = 0 for r = 17/10: from slave(frac(17/10)) = 2*0.7 - 1 = 0.4 to -1
    d = S.hard_sync(S.saw_waveform(), F(17, 10)).discontinuities()
    assert d[0] == (F(0), F(-7, 5), F(0)) and d[1] == (F(10, 17), F(-2), F(0))
    assert S.step_ramp_series(S.hard_sync(S.saw_waveform(), F(17, 10)), k).shape == k.shape


def test_piecewise_linear_validation_and_values():
    with pytest.raises(ValueError):
        S.piecewise_linear([F(1, 4)], [0], [0])
    with pytest.raises(ValueError):
        S.piecewise_linear([0, F(1, 2), F(1, 4)], [0, 0, 0], [0, 0, 0])
    with pytest.raises(ValueError):
        S.piecewise_linear([0, 1], [0, 0], [0, 0])
    with pytest.raises(TypeError):
        S.PiecewiseLinear((0,), (0,), (0,))
    saw = S.saw_waveform()
    assert saw.value(0) == 0 and saw.value(0, "right") == -1 and saw.value(0, "left") == 1
    assert saw.value(F(5, 4)) == F(-1, 2) and saw.mean() == 0
    asym = S.piecewise_linear([0, F(3, 10)], [-1, 1], [F(20, 3), F(-20, 7)])
    q = gl_series(lambda t: np.where(t < 0.3, -1 + (20 / 3) * t, 1 - (20 / 7) * (t - 0.3)), [(0, 0.3), (0.3, 1)],
                  ORDERS)
    assert line_violation(S.step_ramp_series(asym, ORDERS), q, 1e-12, 1e-14) <= 1.0
    with pytest.raises(ValueError):
        saw.value(0, "nearest")


def test_step_ramp_tail_bound():
    wf = S.hard_sync(S.saw_waveform(), F(17, 10))
    K = 20
    b = S.step_ramp_tail_bound(wf, K)
    ks = np.arange(K + 1, K + 4001)
    c = np.abs(S.step_ramp_series(wf, ks))
    const = float(b.coefficient_bound.split("<= ")[1].split(" /")[0])
    assert np.all(c <= const / ks) and math.fsum(c ** 2 / 2) <= b.mean_square_bound
    tb = S.step_ramp_tail_bound(S.triangle_waveform(), 5)
    assert tb.smoothness == S.SMOOTHNESS_KINK and tb.sup_bound is not None
    exact = (8 / math.pi ** 2) * (math.pi ** 2 / 8 - math.fsum(1 / k ** 2 for k in (1, 3, 5)))
    assert exact <= tb.sup_bound


def _c14_violation() -> float:
    """C14 check: the DFT of the saw and triangle sampled with the half-jump value equals the folded series
    (saw: (j/M) cot(pi k/M); triangle: 4/(M^2 sin^2(pi k/M)), k odd), per line."""
    worst = 0.0
    for M in (64, 256, 1024):
        k = np.arange(0, M // 2 + 1)
        kp = k[1:].astype(np.float64)  # angles pi k / M in (0, pi/2]: no reduction issue
        X = direct_dft(S.saw_waveform().sample(M), k) / M
        pred = np.zeros(k.size, dtype=np.complex128)
        pred[1:] = 1j * np.cos(np.pi * kp / M) / (M * np.sin(np.pi * kp / M))
        pred[M // 2] = 0.0
        worst = max(worst, line_violation(X, pred, 1e-12, 1e-15))
        X = direct_dft(S.triangle_waveform().sample(M), k) / M
        pred = np.zeros(k.size, dtype=np.complex128)
        pred[1:] = np.where(k[1:] % 2 == 1, 4.0 / (M * M * np.sin(np.pi * kp / M) ** 2), 0.0)
        worst = max(worst, line_violation(X, pred, 1e-12, 1e-15))
    return worst


def test_c14_half_jump_sampling_equals_folded_series():
    assert _c14_violation() <= 1.0
    # the one-sided ("right") value differs by exactly the half-jump impulse (dJ/2)/M = -1/M at every bin (saw)
    M = 128
    k = np.arange(M // 2 + 1)
    d = direct_dft(S.saw_waveform().sample(M, "right"), k) / M - direct_dft(S.saw_waveform().sample(M), k) / M
    assert np.max(np.abs(d + 1.0 / M)) < 1e-15


def test_mutation_half_jump_replaced_by_one_sided_value_is_caught(monkeypatch):
    monkeypatch.setattr(S, "_jump_sample_value", lambda left, right, convention: right)
    assert _c14_violation() > 1e3
    assert _naive_saw_violation(N=256, periods=(1, 37), starts=(0, 91), conventions=("half_jump",)) > 1e3


# ------------------------------------------------------------------------------------------- naive saw
def _naive_saw_sequence(N: int, P: int, q: int, convention: str) -> np.ndarray:
    m = (q + np.arange(N, dtype=np.int64) * P) % N
    x = 2.0 * m / N - 1.0
    x[m == 0] = {"half_jump": 0.0, "right": -1.0, "left": 1.0}[convention]
    return x


def _naive_saw_violation(N: int, periods, starts, conventions) -> float:
    worst = 0.0
    b = np.arange(0, N)
    for P in periods:
        for q in starts:
            for conv in conventions:
                X = direct_dft(_naive_saw_sequence(N, P, q, conv), b)
                pred = S.naive_saw_dft(N, P, b, start_index=q, convention=conv)
                worst = max(worst, line_violation(X, pred, 1e-11, 1e-10))
    return worst


def test_naive_saw_against_direct_dft():
    assert _naive_saw_violation(1024, (1, 7, 93, 501, 1023), (0, 517), ("half_jump",)) <= 1.0
    assert _naive_saw_violation(512, (3, 255), (0, 100), ("right", "left")) <= 1.0


def test_naive_saw_argument_reduction_near_pi():
    """P12: at N = 2^20, bin N-1 (angle pi - pi/N) the reduced evaluation is accurate to a few ulp, the unreduced one
    is not. Reference: cot x = 1/x - x/3 - x^3/45 - 2x^5/945 with x = pi/N in 50-digit Decimal."""
    N = 1 << 20
    with localcontext() as ctx:
        ctx.prec = 50
        x = PI_50 / N
        cot = 1 / x - x / 3 - x ** 3 / 45 - 2 * x ** 5 / 945
    exact = -float(cot)  # X[N-1] = j cot(pi (N-1)/N) = -j cot(pi/N)
    got = S.naive_saw_dft(N, 1, [N - 1])[0]
    assert got.real == 0.0 and abs(got.imag / exact - 1) < 4e-16
    unreduced = 1.0 / math.tan(math.pi * (N - 1) / N)
    assert abs(unreduced / exact - 1) > 1e-12


def test_naive_saw_boundaries():
    assert S.naive_saw_dft(1, 1, [0])[0] == 0 and S.naive_saw_dft(1, 1, [0], convention="right")[0] == -1
    assert np.all(S.naive_saw_dft(2, 1, [0, 1]) == 0)  # x = [0, 0]
    assert abs(S.naive_saw_dft(4, 1, [2])[0]) < 1e-16  # cot(pi/2) = 0
    with pytest.raises(ValueError):
        S.naive_saw_dft(8, 2, [1])
    # P = 1 (one period, k = 1): X[1] = j cot(pi/N)
    assert S.naive_saw_dft(64, 1, [1])[0] == pytest.approx(1j / math.tan(math.pi / 64), rel=1e-15)


# ---------------------------------------------------------------------------------------------- Bessel
BESSEL_X = [0.1, F(1, 10), 1, F(5, 2), 5, 10, 20, -3.7, 50]


def _bessel_vs_scipy_violation() -> float:
    worst = 0.0
    for x in BESSEL_X:
        n = np.arange(-45, 46)
        ref = scipy.special.jv(n, float(x))
        got = np.array([S.bessel_j(int(v), x) for v in n])
        worst = max(worst, line_violation(got, ref, 5e-13, 1e-300))
    return worst


def test_bessel_series_against_scipy():
    assert _bessel_vs_scipy_violation() <= 1.0


def test_bessel_series_against_trapezoid_quadrature():
    """J_n(x) = (1/2pi) int_0^2pi cos(n t - x sin t) dt; the M-point trapezoid rule is exact up to
    sum_{r != 0} |J_{n + rM}(x)| (negligible for M = 256 here). Angles reduced exactly (n m mod M)."""
    M = 256
    m = np.arange(M, dtype=np.int64)
    sin_t = np.sin(2 * np.pi * m / M)
    for x in (0.5, 3, F(29, 4), 15):
        for n in range(-30, 31):
            nt = 2 * np.pi * ((n * m) % M) / M
            q = float(np.mean(np.cos(nt - float(x) * sin_t)))
            assert abs(S.bessel_j(n, x) - q) < 2e-15


def test_bessel_miller_recurrence_against_series():
    for x in (0.3, 2, 7.5, 33, 120, -9.25):
        seq, rec = S.bessel_j_sequence(60, x)
        assert rec["converged"] and rec["max_abs_difference"] <= 1e-14
        ser = np.array([S.bessel_j(n, x) for n in range(61)])
        assert np.max(np.abs(seq - ser)) < 5e-15
    seq0, rec0 = S.bessel_j_sequence(5, 0)
    assert list(seq0) == [1, 0, 0, 0, 0, 0] and rec0["converged"]


def test_bessel_identities_and_bounds():
    for x in (F(7, 3), 11.5):
        for n in range(1, 40):
            assert S.bessel_j(-n, x) == (-1) ** n * S.bessel_j(n, x)
            assert S.bessel_j(n, -x) == (-1) ** n * S.bessel_j(n, x)
            assert abs(S.bessel_j(n, x)) <= float(abs(F(x)) / 2) ** n / math.factorial(n) * (1 + 1e-15)  # DLMF 10.14.4
        js = [S.bessel_j(n, x) for n in range(0, 80)]
        assert abs(js[0] ** 2 + 2 * math.fsum(v * v for v in js[1:]) - 1) < 1e-15


def test_bessel_boundaries_and_certified_bound():
    assert S.bessel_j_with_bound(0, 0) == (1.0, 0.0)
    assert S.bessel_j_with_bound(5, 0) == (0.0, 0.0) and S.bessel_j_with_bound(-5, 0) == (-0.0, 0.0)
    for n, x in ((0, F(5, 2)), (3, F(5, 2)), (45, 0.1), (-17, 13.25), (1, F(1, 10 ** 6))):
        v, bound = S.bessel_j_with_bound(n, x)
        tight, rem, _ = S._bessel_series(abs(n), F(x) / 2, 0, F(1, 1 << 200), F(1, 10 ** 600))
        exact = (-1) ** (abs(n) % 2) * tight if n < 0 else tight
        assert abs(F(v) - exact) <= F(bound) + rem
        assert bound <= 2.0 ** -52 * max(abs(v), 1e-300) * 2 or bound < 1e-300


def test_bessel_omitted_sideband_bound():
    for beta in (0.5, 1, 5, 20):
        for extra in (1, 10):
            n_max = int(math.ceil(beta)) + extra
            n = np.arange(n_max + 1, n_max + 400)
            actual = 2 * math.fsum(np.abs(scipy.special.jv(n, beta)))
            assert actual <= S.bessel_omitted_bound(beta, n_max)
    assert S.bessel_omitted_bound(0, 0) == 0.0


def test_mutation_bessel_negative_order_sign_omitted_is_caught(monkeypatch):
    monkeypatch.setattr(S, "_negative_order_sign", lambda n: 1)
    assert _bessel_vs_scipy_violation() > 1e3
    assert _sideband_dft_violation(_FIXTURE_B) > 1e3


# --------------------------------------------------------------------------------------- Jacobi-Anger
def _pm_signal(N: int, c: int, m: int, beta: float, phi_c: float, phi_m: float, A: float = 1.0) -> np.ndarray:
    n = np.arange(N, dtype=np.int64)
    th_c = 2 * np.pi * ((c * n) % N) / N
    th_m = 2 * np.pi * ((m * n) % N) / N
    return A * np.cos(th_c + phi_c + beta * np.sin(th_m + phi_m))


def _lines_to_bins(lines, N: int) -> np.ndarray:
    pred = np.zeros(N // 2 + 1, dtype=np.complex128)
    for ln in lines:
        if abs(ln.amplitude) < 1e-30:
            continue
        f = ln.frequency_hz
        assert f.denominator == 1 and f < F(N, 2), "fixture must not need folding (reference/folding.py)"
        b = int(f)
        pred[b] += ln.amplitude if b == 0 else ln.amplitude / 2
    return pred


# (kind, N, carrier bin, modulator bin, beta, phi_c, phi_m). Every sideband the module returns (|n| <= n_max, omitted
# bound <= 1e-18) lies below N/2, so no fixture needs folding; _lines_to_bins asserts it.
_FIXTURE_A = ("pm", 1024, 100, 13, F(5, 2), 0.4, -1.1)
_FIXTURE_B = ("pm", 1024, 30, 10, F(5), -math.pi / 2, 0.7)  # sine carrier, fc = 3 fm: reflection and collisions
_FIXTURE_C = ("fm", 1024, 200, 9, F(5), 0.9, 1.3)
_FIXTURE_D = ("pm", 4096, 300, 13, F(20), 0.2, -0.6)  # high index, reflection, many collisions


def _sideband_dft_violation(fx) -> float:
    kind, N, c, m, beta, pc, pm_ = fx
    b = float(beta)
    if kind == "pm":
        x = _pm_signal(N, c, m, b, pc, pm_)
        lines = S.pm_sidebands(c, m, beta, carrier_phase_rad=pc, modulator_phase_rad=pm_).lines()
    else:
        n = np.arange(N, dtype=np.int64)
        th_c = 2 * np.pi * ((c * n) % N) / N
        th_m = 2 * np.pi * ((m * n) % N) / N
        x = np.cos(pc + th_c + b * (np.sin(th_m + pm_) - math.sin(pm_)))  # phase integrated from t = 0
        lines = S.fm_sidebands(c, m, beta * m, carrier_phase_rad=pc, modulator_phase_rad=pm_).lines()
    X = direct_dft(x, np.arange(N // 2 + 1)) / N
    return line_violation(X, _lines_to_bins(lines, N), 1e-12, 1e-14)


@pytest.mark.parametrize("fx", [_FIXTURE_A, _FIXTURE_B, _FIXTURE_C, _FIXTURE_D], ids=list("ABCD"))
def test_sidebands_against_direct_dft(fx):
    assert _sideband_dft_violation(fx) <= 1.0


def test_fixture_b_exercises_reflection_and_collisions():
    lines = S.pm_sidebands(30, 10, 5, carrier_phase_rad=-math.pi / 2, modulator_phase_rad=0.7).lines()
    collide = [ln for ln in lines if len(ln.orders) > 1 and abs(ln.amplitude) > 1e-6]
    reflected = [ln for ln in lines if ln.reflected_orders]
    assert len(collide) >= 8 and len(reflected) >= 8
    dc = [ln for ln in lines if ln.frequency_hz == 0][0]
    assert dc.amplitude.imag == 0.0 and dc.orders == (-3,)


def test_fm_equals_pm_with_integration_constant():
    fm = S.fm_sidebands(F(1000), F(250), F(625), carrier_phase_rad=0.3, modulator_phase_rad=1.1)
    beta = F(625, 250)
    pm = S.pm_sidebands(1000, 250, beta, carrier_phase_rad=0.3 - float(beta) * math.sin(1.1), modulator_phase_rad=1.1)
    assert fm.beta == beta and [s.amplitude for s in fm.sidebands] == [s.amplitude for s in pm.sidebands]


def test_sideband_boundaries():
    s0 = S.pm_sidebands(440, 110, 0, amplitude=0.5, carrier_phase_rad=0.25)
    assert len(s0.sidebands) == 1 and s0.omitted_amplitude_bound == 0.0
    assert s0.lines()[0].frequency_hz == 440 and s0.lines()[0].amplitude == pytest.approx(0.5 * cmath.exp(0.25j))
    # carrier at 0 Hz (every negative sideband reflects) and ratio 1 (fc = fm), checked by DFT
    for c, m in ((0, 5), (5, 5)):
        x = _pm_signal(256, c, m, 2.0, 0.4, 0.3)
        lines = S.pm_sidebands(c, m, 2, carrier_phase_rad=0.4, modulator_phase_rad=0.3).lines()
        X = direct_dft(x, np.arange(129)) / 256
        assert line_violation(X, _lines_to_bins(lines, 256), 1e-12, 1e-14) <= 1.0
    # omitted bound covers the sidebands actually omitted
    ss = S.pm_sidebands(1000, 10, 5, n_max=12)
    actual = 2 * math.fsum(np.abs(scipy.special.jv(np.arange(13, 200), 5.0)))
    assert actual <= ss.omitted_amplitude_bound
    with pytest.raises(ValueError):
        S.pm_sidebands(100, 0, 1)
    with pytest.raises(ValueError):
        S.fm_sidebands(-1, 10, 1)


def test_reflection_is_continuous_time_and_never_folds():
    lines = S.reflect_and_sum([(F(10 ** 9), 1 + 2j, 0), (F(-3), 1 + 1j, 1), (F(3), 2 - 1j, 2), (0, 3 + 4j)])
    assert [ln.frequency_hz for ln in lines] == [0, 3, 10 ** 9]
    assert lines[0].amplitude == 3 + 0j  # a line at 0 Hz is real: Re{s}
    assert lines[1].amplitude == (1 - 1j) + (2 - 1j) and lines[1].reflected_orders == (1,)
    assert lines[2].amplitude == 1 + 2j


def test_mutation_reflection_without_conjugation_is_caught(monkeypatch):
    def no_conjugation(f, s):
        if f < 0:
            return -f, s, True
        if f == 0:
            return f, complex(s.real, 0.0), False
        return f, s, False

    monkeypatch.setattr(S, "_reflect_below_zero", no_conjugation)
    assert _sideband_dft_violation(_FIXTURE_B) > 1e3


def test_mutation_power_sum_instead_of_complex_sum_is_caught(monkeypatch):
    def power_sum(amps):
        tot = sum(amps)
        mag = math.sqrt(math.fsum(abs(a) ** 2 for a in amps))
        return cmath.rect(mag, cmath.phase(tot if tot != 0 else amps[0]))  # only the magnitude rule is wrong

    monkeypatch.setattr(S, "_coherent_sum", power_sum)
    assert _sideband_dft_violation(_FIXTURE_B) > 1e3
    # a magnitude-only comparison catches it as well
    x = _pm_signal(1024, 30, 10, 5.0, -math.pi / 2, 0.7)
    X = direct_dft(x, np.arange(513)) / 1024
    pred = _lines_to_bins(S.pm_sidebands(30, 10, 5, carrier_phase_rad=-math.pi / 2, modulator_phase_rad=0.7).lines(),
                          1024)
    assert line_violation(np.abs(X), np.abs(pred), 1e-12, 1e-14) > 1e3


# ---------------------------------------------------------------------------------------- feedback FM
def _kepler_newton_harmonics(beta: float, M: int, K: int) -> np.ndarray:
    theta = 2 * np.pi * np.arange(M) / M
    u = theta.copy()
    for _ in range(80):
        u = u - (u - beta * np.sin(u) - theta) / (1 - beta * np.cos(u))
    assert np.max(np.abs(u - beta * np.sin(u) - theta)) < 1e-14
    return direct_dft(np.sin(u), np.arange(1, K + 1)) * 2 / M


def test_feedback_fm_series_against_kepler_newton():
    for beta in (F(3, 10), F(7, 10), F(9, 10)):
        c = S.feedback_fm_series(beta, np.arange(1, 17))
        y = _kepler_newton_harmonics(float(beta), 4096, 16)
        assert line_violation(c, y, 1e-11, 1e-15) <= 1.0
        assert S.feedback_fm_series(beta, [0])[0] == 0


def test_feedback_fm_satisfies_its_defining_equation():
    beta = F(7, 10)
    K = 1
    while S.feedback_fm_tail_bound(beta, K).sup_bound > 1e-15:
        K += 1
    tb = S.feedback_fm_tail_bound(beta, K).sup_bound
    b = -S.feedback_fm_series(beta, np.arange(1, K + 1)).imag
    th = 2 * np.pi * np.arange(512) / 512
    y = np.sin(np.outer(th, np.arange(1, K + 1))) @ b
    assert np.max(np.abs(y - np.sin(th + float(beta) * y))) <= (1 + float(beta)) * tb + 1e-14


def test_feedback_fm_boundaries_and_tail_bound():
    c = S.feedback_fm_series(0, np.arange(0, 6))
    assert c[1] == -1j and np.all(c[[0, 2, 3, 4, 5]] == 0)  # beta = 0: y = sin(theta)
    for beta in (F(1, 2), F(7, 10), F(9, 10)):
        b = float(beta)
        for K in (4, 12):
            n = np.arange(K + 1, K + 3001)  # independent values (scipy); rho^3000 is negligible for beta <= 0.9
            actual = math.fsum(np.abs(2 * scipy.special.jv(n, n * b) / (n * b)))
            assert actual <= S.feedback_fm_tail_bound(beta, K).sup_bound
        # the exact series agrees with scipy on the first orders beyond K (a second computation)
        n = np.arange(13, 41)
        assert line_violation(-S.feedback_fm_series(beta, n).imag, 2 * scipy.special.jv(n, n * b) / (n * b), 1e-12,
                              1e-300) <= 1.0
    # DLMF 10.14.5 itself, against scipy
    for x in (0.1, 0.5, 0.9, 0.99):
        rho = x * math.exp(math.sqrt(1 - x * x)) / (1 + math.sqrt(1 - x * x))
        n = np.arange(1, 80)
        assert np.all(np.abs(scipy.special.jv(n, n * x)) <= rho ** n * (1 + 1e-12))
    with pytest.raises(ValueError):
        S.feedback_fm_series(1, [1])
    with pytest.raises(ValueError):
        S.feedback_fm_series(F(-1, 10), [1])


# ---------------------------------------------------------------------------------- phase accumulator
def _simulate(bits: int, inc: int, phi0: int, steps: int):
    mod = 1 << bits
    acc, wraps, states, wrap_counts = phi0, 0, [], []
    for _ in range(steps):
        states.append(acc)
        wrap_counts.append(wraps)
        acc += inc
        if acc >= mod:
            acc -= mod
            wraps += 1
    return states, wrap_counts, acc, wraps


def test_accumulator_against_sequential_simulation_full_periods():
    fs = F(48000)
    for bits in (1, 2, 3, 8, 12):
        mod = 1 << bits
        for inc in sorted({0, 1, 3 % mod, 6 % mod, mod // 2, mod - 1, (12345 % mod)}):
            period, wraps = S.accumulator_period(inc, bits)
            phi0 = 5 % mod
            states, wc, last, total = _simulate(bits, inc, phi0, period)
            assert last == phi0 and total == wraps  # first full return after one period
            assert period == 1 or phi0 not in states[1:]  # and not earlier
            assert S.accumulator_frequency(inc, fs, bits) == F(wraps, period) * fs
            for n in sorted({0, min(1, period - 1), period // 3, period - 1}):
                assert S.accumulator_state(inc, bits, n, phi0) == (states[n], wc[n])
            assert S.accumulator_state(inc, bits, period, phi0) == (last, total)
            assert list(S.accumulator_states(inc, bits, period, phi0)) == states


def test_accumulator_wide_registers():
    for bits, inc in ((32, 39370534), (64, 0x9E3779B97F4A7C15), (64, (1 << 64) - 1), (24, 153791)):
        phi0 = (1 << bits) - 12345
        states, wc, _, _ = _simulate(bits, inc, phi0, 1 << 14)
        assert [int(v) for v in S.accumulator_states(inc, bits, 1 << 14, phi0)] == states
        for n in (0, 1, 777, (1 << 14) - 1):
            assert S.accumulator_state(inc, bits, n, phi0) == (states[n], wc[n])
    assert S.accumulator_state(1, 64, 10 ** 30)[1] == 10 ** 30 // (1 << 64)


def _increment_mismatches() -> int:
    """Brute force: the integer I minimising |I fs/2^N - f| (ties: even for nearest_even, up for nearest_half_up),
    or floor/ceil, against accumulator_increment."""
    bad = 0
    fs = F(48000)
    for bits in (1, 5, 16, 24):
        mod = 1 << bits
        for base in (0, 1, 7, mod // 3, mod // 2 - 1):
            for d in (F(1, 10), F(49, 100), F(1, 2), F(51, 100), F(9, 10)):
                f = (base + d) * fs / mod
                v = f * mod / fs
                cands = [math.floor(v), math.floor(v) + 1]
                dist = [abs(c - v) for c in cands]
                if dist[0] < dist[1]:
                    ne = nh = cands[0]
                elif dist[1] < dist[0]:
                    ne = nh = cands[1]
                else:
                    ne, nh = (cands[0] if cands[0] % 2 == 0 else cands[1]), cands[1]
                expect = {"nearest_even": ne, "nearest_half_up": nh, "floor": cands[0], "ceil": math.ceil(v)}
                for mode, e in expect.items():
                    if e >= mod:
                        continue
                    bad += S.accumulator_increment(f, fs, bits, mode) != e
    return bad


def _tuning_bound_violations() -> int:
    bad = 0
    for bits in (16, 24):
        for midi in range(0, 128):
            t = S.accumulator_tuning(S.equal_tempered_hz(midi), 48000, bits)
            bad += abs(t.error_hz) > t.max_rounding_error_hz
    return bad


def test_accumulator_increment_rounding_against_brute_force():
    assert _increment_mismatches() == 0
    assert _tuning_bound_violations() == 0


def test_mutation_increment_rounded_the_wrong_way_is_caught(monkeypatch):
    monkeypatch.setattr(S, "_round_rational", lambda v, mode: v.numerator // v.denominator)  # truncation
    assert _increment_mismatches() > 0
    assert _tuning_bound_violations() > 0


def test_accumulator_tuning_regression_against_round_1():
    """V-ACC-2 (round 1, independent 60-digit Decimal script): worst |error| over MIDI 0-127 at 48 kHz."""
    anchors = {16: (63.79214799961094, 2), 24: (0.24387421317832064, 1), 32: (0.0008520819801317525, 4)}
    for bits, (worst, at) in anchors.items():
        errs = [abs(S.accumulator_tuning(S.equal_tempered_hz(m), 48000, bits).tuning_error_cents) for m in range(128)]
        assert int(np.argmax(errs)) == at and max(errs) == pytest.approx(worst, rel=1e-12)
    t = S.accumulator_tuning(S.equal_tempered_hz(69), 48000, 16)
    assert (t.increment, t.realised_hz, t.period_samples, t.wraps_per_period) == (601, F(225375, 512), 65536, 601)


def test_rational_cents_against_decimal_and_analytic():
    assert S.rational_cents(440, 440) == 0.0 and S.rational_cents(880, 440) == 1200.0
    assert S.rational_cents(220, 440) == -1200.0
    for f, fr in ((F(3, 2), 1), (441, 440), (F(1, 1000), 7), (12543.85, 8.18)):
        assert S.rational_cents(f, fr) == pytest.approx(analytic_cents(float(f), float(fr)), rel=1e-13, abs=1e-12)
    with localcontext() as ctx:
        ctx.prec = 60
        for f, fr in ((F(440) + F(1, 10 ** 9), F(440)), (F(225375, 512), F(440)), (F(7, 5), F(1))):
            d = Decimal(1200) * (Decimal(f.numerator) / Decimal(f.denominator) / (Decimal(fr.numerator) /
                                                                                   Decimal(fr.denominator))).ln() \
                / Decimal(2).ln()
            assert S.rational_cents(f, fr) == pytest.approx(float(d), rel=4e-16)
    with pytest.raises(ValueError):
        S.rational_cents(0, 440)


def test_accumulator_boundaries():
    assert S.accumulator_increment(F(24000), 48000, 1) == 1  # fs/2 at N = 1
    assert S.accumulator_increment(F(12000), 48000, 1, "nearest_even") == 0  # tie 1/2 -> 0 (even)
    assert S.accumulator_increment(F(12000), 48000, 1, "nearest_half_up") == 1
    assert S.accumulator_period(1, 1) == (2, 1) and S.accumulator_period(0, 16) == (1, 0)
    assert S.accumulator_frequency(0, 48000, 64) == 0
    big = S.accumulator_tuning(F(1000), 48000, 64)
    assert abs(big.error_hz) <= big.max_rounding_error_hz and big.period_samples == (1 << 64) // math.gcd(
        big.increment, 1 << 64)
    with pytest.raises(ValueError):
        S.accumulator_increment(48000, 48000, 16)
    with pytest.raises(ValueError):
        S.accumulator_increment(440, 48000, 0)
    with pytest.raises(ValueError):
        S.accumulator_frequency(1 << 16, 48000, 16)
    with pytest.raises(ValueError):
        S.accumulator_increment(440, 48000, 16, "banker")
    assert S.equal_tempered_hz(69) == Decimal(440) and S.equal_tempered_hz(81) == Decimal(880)


# ------------------------------------------------------------------------------------ additive synthesis
_COEF = {0: 0.125, 1: 0.8 - 0.1j, 2: -0.3j, 3: 0.2 + 0.05j, 5: -0.1 + 0.07j, 10: 0.01 + 0.02j}


def test_additive_samples_against_direct_dft_and_naive_evaluation():
    N, P = 1024, 7
    x = S.additive_samples(_COEF, F(P, N), N)
    X = direct_dft(x, np.arange(N // 2 + 1)) / N
    pred = np.zeros(N // 2 + 1, dtype=np.complex128)
    for k, c in _COEF.items():
        pred[k * P] += c if k == 0 else c / 2
    assert line_violation(X, pred, 1e-12, 1e-15) <= 1.0
    n = np.arange(64)
    naive = sum((complex(c) * np.exp(2j * np.pi * k * P * n / N)).real for k, c in _COEF.items())
    assert np.max(np.abs(S.additive_samples(_COEF, F(P, N), 64) - naive)) < 1e-14


def test_additive_samples_exact_phase_at_large_time():
    nu = F(441, 48000)
    far = 48000 * (1 << 40)
    a = S.additive_samples(_COEF, nu, 32, start=far + 5)
    b = S.additive_samples(_COEF, nu, 32, start=5)
    assert np.array_equal(a, b)  # exact periodicity: the phase is reduced in integers
    naive = sum((complex(c) * np.exp(2j * np.pi * k * float(nu) * (far + 5 + np.arange(32)))).real
                for k, c in _COEF.items())
    assert np.max(np.abs(naive - b)) > 1e-6  # unreduced float phase drifts (P12)
    with pytest.raises(ValueError):
        S.additive_samples({0: 1j}, nu, 4)
    with pytest.raises(ValueError):
        S.additive_samples({-1: 1}, nu, 4)


def test_band_limited_orders_boundaries():
    assert S.band_limited_orders(8000, 48000) == (1, 2)
    assert S.band_limited_orders(8000, 48000, nyquist="include") == (1, 2, 3)
    assert S.band_limited_orders(F(48000, 7), 48000) == (1, 2, 3)
    assert S.band_limited_orders(30000, 48000) == ()
    with pytest.raises(ValueError):
        S.band_limited_orders(0, 48000)


# ------------------------------------------------------------------------------- module-level contracts
def test_every_public_item_documents_units_convention_and_exactness():
    for name in S.__all__:
        obj = getattr(S, name)
        if not callable(obj):
            continue
        doc = obj.__doc__ or ""
        for word in ("Units", "Convention", "Exactness"):
            assert word in doc, f"{name}: docstring lacks {word}"


def test_series_imports_only_numpy_and_the_standard_library():
    allowed = {"__future__", "bisect", "functools", "math", "dataclasses", "decimal", "fractions", "typing", "numpy"}
    tree = ast.parse(Path(S.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mods = [node.module or ""]
        else:
            continue
        for m in mods:
            assert m.split(".")[0] in allowed, f"series.py imports {m}"


def test_deterministic():
    def snapshot():
        return (S.pulse_series(np.arange(50), F(3, 11)).tobytes(), S.naive_saw_dft(97, 13, np.arange(97)).tobytes(),
                tuple(ln.amplitude for ln in S.pm_sidebands(300, 100, 5).lines()),
                S.feedback_fm_series(F(4, 5), np.arange(20)).tobytes(),
                S.additive_samples(_COEF, F(3, 64), 64).tobytes())
    first = snapshot()
    S._bessel_series.cache_clear()
    assert snapshot() == first
