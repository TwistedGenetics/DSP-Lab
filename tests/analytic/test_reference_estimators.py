"""Tests of the independent line-estimator reference ``dsp_lab.reference.estimators`` (owner: M2.6; decision CQ-2,
checkpoint 17).

Every reference function has (C13):
- unit tests against closed forms;
- boundary tests: DC, Nyquist, small N, coherent (on-bin) designs, very close frequencies, frame origin;
- a second, mathematically distinct computation written here: a direct N x N sandwich built from a design matrix
  computed in this file (-sin columns, not cos(theta + pi/2)), brute-force N x N residual operators, a 50-digit
  Decimal sandwich, independent principal angles, ``scipy.stats.rice``/``ncx2`` (tests only), the existing
  ``reference.analytic.weighted_sine_fit_frequency_std_hz`` and ``reference.series.additive_samples``;
- Monte Carlo spot checks (seed root below);
- mutation tests that monkeypatch the module's own helpers, so each mutation runs through the real code path; the
  check that passes for the correct code must fail for the mutant.

Seed root: 569177142998195345 = int(SHA-256(SEED_LABEL)[:16 hex], 16) mod 2^63 (label below). Tests use the child
SeedSequence(root, spawn_key=(1, k)); scripts/research/m2_6/round3_dof.py uses spawn_key (2, ...). Exploratory, not
pre-registered: the root is spent by this round and must be refused by pre-registered statistics.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_estimators.py
"""

from __future__ import annotations

import ast
import hashlib
import math
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
import scipy.special
import scipy.stats

from dsp_lab.reference import estimators as E
from dsp_lab.reference import series as S
from dsp_lab.reference.analytic import weighted_sine_fit_frequency_std_hz
from dsp_lab.reference.convergence import ReferenceNotConverged

SEED_LABEL = ("DSP-LAB M2.6 research round 3 estimator reference and uncertainty (checkpoint 17; exploratory, "
              "not pre-registered)")
SEED_ROOT = 569177142998195345
REFUSED_ROOTS = {2026120101, 2026120199, 2026120201, 2026120260, 202612039001, 6811335227627918038,
                 8621589100574668733, 8688658170942165211, 0x4D325F35, 1309319215251134699, 20261202, 2026120401,
                 2026120402, 2026120403, 424242, 515151, 616161}
EPS = np.finfo(np.float64).eps
PI_50 = Decimal("3.14159265358979323846264338327950288419716939937510")


def rng(k: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence(SEED_ROOT, spawn_key=(1, k)))


# ---------------------------------------------------------------------------------------------- independent helpers
def my_design(n, fs, freqs, origin=0):
    """Design written here: a column cos(theta), b column -sin(theta), theta from exact integer residues."""
    cols = []
    for f in freqs:
        nu = F(f) / F(fs)
        p, q = nu.numerator, nu.denominator
        t = np.array([((p * (i + origin)) % q) / q for i in range(n)])
        cols.append(np.cos(2 * np.pi * t))
        if 0 < nu < F(1, 2):
            cols.append(-np.sin(2 * np.pi * t))
    return np.column_stack(cols)


def my_weights(name, n):
    t = (np.arange(n) + 0.5) / n
    if name == "rectangular":
        return np.ones(n)
    if name == "hann":
        return np.sin(np.pi * t) ** 2
    if name == "blackman_harris4":
        a = (0.35875, 0.48829, 0.14128, 0.01168)
        return sum((-1) ** j * a[j] * np.cos(2 * np.pi * j * t) for j in range(4))
    raise KeyError(name)


def my_sandwich(X, w):
    M = X.T @ (X * w[:, None])
    Sm = (X * w[:, None]).T @ (X * w[:, None])
    Mi = np.linalg.inv(M)
    return Mi @ Sm @ Mi


def brute_B(X, w, residual):
    N = X.shape[0]
    H = X @ np.linalg.solve(X.T @ (X * w[:, None]), (X * w[:, None]).T)
    P = np.eye(N) - H
    Q = np.eye(N) if residual == "unweighted" else np.diag(w)
    return P.T @ Q @ P


def rel(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return float(np.max(np.abs(a - b)) / np.max(np.abs(b)))


def caught(check) -> bool:
    """A mutant is caught when the check fails or raises."""
    try:
        return not check()
    except Exception:  # noqa: BLE001 - any failure of the check counts as detection
        return True


# design cases: (n, fs, freqs, weights)
CASES = [
    (64, 48000, [0, F(48000 * 7377, 64000), F(48000 * 19631, 64000)], "hann"),
    (64, 48000, [0, F(1234567, 1000), 24000], "blackman_harris4"),
    (37, 1, [F(1, 7), F(2, 9), F(1, 2)], "rectangular"),
    (8, 1, [0, F(1, 5)], "blackman_harris4"),                       # coefficient index |m| > N in w^k
    (96, 1, [F(10, 96) + F(1, 960), F(12, 96) + F(1, 960)], "hann"),  # two lines 2 bins apart
    (128, 1, [F(31, 128) + F(3, 1280), F(33, 128)], ("tukey", {"alpha": F(1, 2)})),
    (128, 1, [0, F(17, 128) + F(1, 3 * 128)], ("kaiser", {"beta": 8.0})),
    (33, 1, [F(1, 2), F(5, 33) + F(1, 99)], "hann"),                 # Nyquist with odd N
]


def _wvals(spec, n):
    return E.weights(spec, n) if isinstance(spec, str) else E.weights(spec[0], n, **spec[1])


# ---------------------------------------------------------------------------------------------- seed provenance
def test_seed_root_is_derived_from_its_label_and_not_spent():
    assert int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63) == SEED_ROOT
    assert SEED_ROOT not in REFUSED_ROOTS


# ---------------------------------------------------------------------------------------------- layout and design
def test_layout_orders_a_then_b_and_gives_dc_and_nyquist_one_coefficient():
    assert E.coefficient_layout(48000, [0, 1000, 24000, F(3001, 3)]) == (
        (0, "a"), (1, "a"), (1, "b"), (2, "a"), (3, "a"), (3, "b"))


def _model_check() -> bool:
    """X theta equals sum Re{c e^{j 2 pi f n / fs}} evaluated by series.additive_samples (first-octant reduction)."""
    n, fs = 50, 48000
    freqs = [0, F(1000), F(7, 3) * 1000, 24000]
    cs = [0.3, 0.8 - 0.4j, -0.2 + 0.9j, -0.6]
    X = E.design_matrix(n, fs, freqs)
    theta = []
    ref = np.zeros(n)
    for f, c in zip(freqs, cs):
        nu = F(f) / fs
        theta += [c.real] if nu in (0, F(1, 2)) else [c.real, c.imag]
        ref += S.additive_samples({0: c} if nu == 0 else {1: c}, nu if nu else F(1, 7), n)
    return rel(X @ np.array(theta), ref) < 1e-13


def test_design_matrix_reproduces_the_signal_model():
    assert _model_check()
    for case in CASES:
        n, fs, freqs, _ = case
        assert rel(E.design_matrix(n, fs, freqs), my_design(n, fs, freqs)) < 1e-14


def _large_phase_check() -> bool:
    """Exact reduction at large n p: the last 200 rows at N = 2^20 (int64 path) and N = 2^14 with q > 2^31 (Python
    integers) against cos/-sin of the exactly reduced fraction (correctly rounded)."""
    worst = 0.0
    for n, nu in ((1 << 20, F(1234567, 3000017)), (1 << 14, F(2 ** 40 - 87, 2 ** 42 + 15))):
        X = E.design_matrix(n, 1, [nu])
        p, q = nu.numerator, nu.denominator
        for i in range(n - 200, n):
            t = ((p * i) % q) / q
            worst = max(worst, abs(X[i, 0] - math.cos(2 * math.pi * t)), abs(X[i, 1] + math.sin(2 * math.pi * t)))
    return worst < 1e-13


def test_design_matrix_exact_phase_reduction_at_large_n_times_p():
    assert _large_phase_check()


def test_origin_rotates_each_line_by_its_own_phase():
    n, fs, freqs, n0 = 40, 1, [F(1, 9), F(2, 7)], 123
    X0, X1 = E.design_matrix(n, fs, freqs), E.design_matrix(n, fs, freqs, origin=n0)
    assert rel(X1, my_design(n, fs, freqs, origin=n0)) < 1e-14
    # c' = c e^{j 2 pi f n0 / fs}: the same signal in both frames
    c = [0.7 - 0.2j, -0.1 + 0.5j]
    th0 = np.array([c[0].real, c[0].imag, c[1].real, c[1].imag])
    cr = [ci * np.exp(-2j * np.pi * float(f) * n0) for ci, f in zip(c, freqs)]
    th1 = np.array([cr[0].real, cr[0].imag, cr[1].real, cr[1].imag])
    assert rel(X1 @ th1, X0 @ th0) < 1e-12


# ---------------------------------------------------------------------------------------------- weights
def test_weights_definitions():
    for n in (1, 2, 7, 64, 1000):
        for name in ("rectangular", "hann", "blackman_harris4"):
            assert rel(E.weights(name, n), my_weights(name, n)) < 1e-14
        assert np.array_equal(E.weights("tukey", n, alpha=0), np.ones(n))
        assert rel(E.weights("tukey", n, alpha=1), my_weights("hann", n)) < 1e-14
        assert np.array_equal(E.weights("kaiser", n, beta=0.0), np.ones(n))
        t = (np.arange(n) + 0.5) / n
        kz = scipy.special.i0(7.5 * np.sqrt(1 - (2 * t - 1) ** 2)) / scipy.special.i0(7.5)
        assert rel(E.weights("kaiser", n, beta=7.5), kz) < 1e-14
        for w in (E.weights("hann", n), E.weights("tukey", n, alpha=F(1, 3)), E.weights("kaiser", n, beta=4.0)):
            assert np.allclose(w, w[::-1], rtol=0, atol=1e-15)
    tk = E.weights("tukey", 100, alpha=F(1, 2))
    t = (np.arange(100) + 0.5) / 100
    ref = np.where(t < 0.25, np.sin(np.pi * t / 0.5) ** 2, np.where(t > 0.75, np.sin(np.pi * (1 - t) / 0.5) ** 2, 1.0))
    assert rel(tk, ref) < 1e-14
    assert math.isclose(sum(E.weights("hann", 64) ** 2), 3 * 64 / 8, rel_tol=1e-14)
    for bad in (lambda: E.weights("hamming", 8), lambda: E.weights("tukey", 8, alpha=2),
                lambda: E.weights("kaiser", 8), lambda: E.weights("hann", 8, alpha=1), lambda: E.weights("hann", 0)):
        with pytest.raises((ValueError, TypeError)):
            bad()


# ---------------------------------------------------------------------------------------------- Gram and covariance
@pytest.mark.parametrize("case", CASES, ids=[f"c{i}" for i in range(len(CASES))])
def test_gram_closed_form_and_fourier_sum_against_direct(case):
    n, fs, freqs, wspec = case
    X = my_design(n, fs, freqs)
    w = _wvals(wspec, n)
    for k in range(4):
        direct = X.T @ (X * (w ** k)[:, None])
        assert rel(E.wls_gram(n, fs, freqs, wspec, k), direct) < 1e-12
        assert rel(E.wls_gram(n, fs, freqs, wspec, k, method="fourier_sum"), direct) < 1e-12


def _covariance_check(case) -> bool:
    n, fs, freqs, wspec = case
    V = E.wls_covariance(n, fs, freqs, wspec, 2.5)
    Vd = 2.5 * my_sandwich(my_design(n, fs, freqs), _wvals(wspec, n))
    kappa = E.wls_condition_number(n, fs, freqs, wspec)
    return rel(V, Vd) < 64 * V.shape[0] * kappa * EPS


@pytest.mark.parametrize("case", CASES, ids=[f"c{i}" for i in range(len(CASES))])
def test_covariance_against_direct_sandwich(case):
    assert _covariance_check(case)
    n, fs, freqs, wspec = case
    assert rel(E.wls_covariance(n, fs, freqs, wspec, 2.5, method="fourier_sum"),
               E.wls_covariance(n, fs, freqs, wspec, 2.5)) < 64 * E.wls_condition_number(n, fs, freqs, wspec) * EPS


def test_sandwich_differs_from_inverse_normal_matrix_unless_weights_are_0_or_1():
    n, fs, freqs = 64, 1, [F(7, 64) + F(1, 640)]
    V = E.wls_covariance(n, fs, freqs, "hann", 1.0)
    Mi = np.linalg.inv(E.wls_gram(n, fs, freqs, "hann", 1))
    assert abs(V[0, 0] / Mi[0, 0] - 0.75) < 0.01          # sum w^2 / sum w = 3/4 for hann
    V0 = E.wls_covariance(n, fs, freqs, "rectangular", 1.0)
    assert rel(V0, np.linalg.inv(E.wls_gram(n, fs, freqs, "rectangular", 1))) < 1e-14
    w01 = (np.arange(n) % 3 != 0).astype(float)
    assert rel(E.wls_covariance(n, fs, freqs, w01, 1.0), np.linalg.inv(E.wls_gram(n, fs, freqs, w01, 1))) < 1e-13


def test_exact_rational_rectangular_coherent_design():
    n, fs = 64, 48000
    freqs = [0, 750 * 3, 750 * 10, 24000]          # bins 0, 3, 10, 32
    C = E.wls_covariance(n, fs, freqs, "rectangular", F(3, 2), method="exact_rational")
    expect = np.diag([F(3, 2) / 64, F(3, 64), F(3, 64), F(3, 64), F(3, 64), F(3, 2) / 64])
    assert all(C[i, j] == expect[i, j] for i in range(6) for j in range(6))
    Cf = E.wls_covariance(n, fs, freqs, "rectangular", 1.5)
    assert np.max(np.abs(Cf - C.astype(float))) <= 4 * EPS * float(np.max(C.astype(float)))
    # a coherent hann design is not diagonal but agrees with the direct sandwich
    assert _covariance_check((n, fs, freqs, "hann"))
    with pytest.raises(ValueError):
        E.wls_covariance(n, fs, [1000], "rectangular", 1, method="exact_rational")   # not on a bin
    with pytest.raises(ValueError):
        E.wls_covariance(n, fs, [2250], "hann", 1, method="exact_rational")


def _dec_cos_sin(t: F, prec: int = 60):
    """cos and sin of 2 pi t by Taylor series in Decimal after exact reduction of t mod 1 to [-1/2, 1/2)."""
    t = t - math.floor(t + F(1, 2))
    with localcontext() as ctx:
        ctx.prec = prec
        x = 2 * PI_50 * Decimal(t.numerator) / Decimal(t.denominator)
        c, s, term_c, term_s, k = Decimal(0), Decimal(0), Decimal(1), x, 0
        while True:
            c += term_c
            s += term_s
            term_c = -term_c * x * x / ((2 * k + 1) * (2 * k + 2))
            term_s = -term_s * x * x / ((2 * k + 2) * (2 * k + 3))
            k += 1
            if abs(term_c) < Decimal(10) ** (-prec) and abs(term_s) < Decimal(10) ** (-prec):
                return c, s


def _dec_inverse(A):
    p = len(A)
    M = [row[:] + [Decimal(int(i == j)) for j in range(p)] for i, row in enumerate(A)]
    for c in range(p):
        piv = max(range(c, p), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        pv = M[c][c]
        M[c] = [v / pv for v in M[c]]
        for r in range(p):
            if r != c:
                f = M[r][c]
                M[r] = [x - f * y for x, y in zip(M[r], M[c])]
    return [row[p:] for row in M]


def test_very_close_frequencies_against_50_digit_reference():
    n, fs = 24, 1
    f0 = F(5, 24) + F(1, 7 * 24)
    freqs = [f0, f0 + F(1, 1000 * 24)]                        # 1e-3 bins apart
    V = E.wls_covariance(n, fs, freqs, "hann", 1.0)
    kappa = E.wls_condition_number(n, fs, freqs, "hann")
    assert kappa > 1e6
    with localcontext() as ctx:
        ctx.prec = 50
        cols = []
        for f in freqs:
            cs = [_dec_cos_sin(F(f) * i) for i in range(n)]
            cols += [[c for c, _ in cs], [-s for _, s in cs]]
        w = [_dec_cos_sin(F(2 * i + 1, 4 * n))[1] ** 2 for i in range(n)]     # sin^2(pi (i + 1/2)/N)
        p = len(cols)
        Mg = [[sum(w[k] * cols[i][k] * cols[j][k] for k in range(n)) for j in range(p)] for i in range(p)]
        Sg = [[sum(w[k] ** 2 * cols[i][k] * cols[j][k] for k in range(n)) for j in range(p)] for i in range(p)]
        Mi = _dec_inverse(Mg)
        T = [[sum(Mi[i][k] * Sg[k][j] for k in range(p)) for j in range(p)] for i in range(p)]
        Vd = np.array([[float(sum(T[i][k] * Mi[k][j] for k in range(p))) for j in range(p)] for i in range(p)])
    err = rel(V, Vd)
    assert err <= 8 * p * kappa * EPS, (err, kappa)            # the module's stated error estimate holds
    assert err < 1e-6
    with pytest.raises(ReferenceNotConverged) as exc:
        E.wls_covariance(n, fs, [f0, f0 + F(1, 10 ** 9 * 24)], "hann", 1.0)
    assert exc.value.code == "REFERENCE_NOT_CONVERGED"


def test_boundaries_and_identifiability():
    assert rel(E.wls_covariance(1, 1, [0], "hann", 2.0), [[2.0]]) < 1e-15            # N = 1, w = 1
    assert rel(E.wls_covariance(2, 2, [0, 1], "rectangular", 1.0), 0.5 * np.eye(2)) < 1e-15
    w = E.weights("hann", 50)
    assert math.isclose(E.wls_covariance(50, 1, [0], "hann", 1.0)[0, 0], sum(w ** 2) / sum(w) ** 2, rel_tol=1e-13)
    assert _covariance_check((33, 1, [F(1, 2)], "blackman_harris4"))                # Nyquist, odd N
    for bad in (lambda: E.wls_covariance(16, 1, [F(1, 5), F(1, 5)], "hann", 1),     # duplicate
                lambda: E.wls_covariance(16, 1, [F(3, 5)], "hann", 1),              # above fs/2
                lambda: E.wls_covariance(16, 1, [], "hann", 1),
                lambda: E.wls_covariance(1, 1, [F(1, 5)], "hann", 1),               # p > N
                lambda: E.wls_covariance(4, 1, [F(1, 5), F(1, 3)], "hann", 1, method="nope"),
                lambda: E.wls_covariance(8, 1, [0, F(1, 2)], np.r_[1.0, np.zeros(7)], 1),     # one positive weight
                lambda: E.wls_covariance(8, 1, [0, F(1, 4)], np.r_[1.0, 0, 1.0, np.zeros(5)], 1)):
        with pytest.raises(ValueError):
            bad()
    with pytest.raises(TypeError):
        E.design_matrix(8, 1, [F(1, 5)], origin=1.5)


# ---------------------------------------------------------------------------------------------- residual law
RES_CASES = [
    (32, 1, [0, F(13, 100), F(31, 100)], "hann"),
    (40, 1, [F(5, 100), F(7, 100), F(1, 2)], "hann"),
    (24, 1, [F(1, 5)], "blackman_harris4"),
    (30, 1, [0, F(2, 9)], ("tukey", {"alpha": F(1, 2)})),
    (28, 1, [F(3, 11), F(1, 2)], ("kaiser", {"beta": 6.0})),
    (16, 1, [0, F(11, 100), F(23, 100), F(37, 100)], "hann"),
    (20, 1, [0, F(3, 20), F(1, 2)], "rectangular"),
]


def _residual_check(case, residual="unweighted") -> bool:
    n, fs, freqs, wspec = case
    X = my_design(n, fs, freqs)
    B = brute_B(X, _wvals(wspec, n), residual)
    trb, trb2 = np.trace(B), np.trace(B @ B)
    law = E.residual_distribution(n, fs, freqs, wspec, residual)
    ok = abs(law.trace_b - trb) < 1e-10 * n and abs(law.trace_b2 - trb2) < 1e-10 * n
    ok &= abs(E.effective_dof(n, fs, freqs, wspec, residual) - trb ** 2 / trb2) < 1e-9 * n
    ok &= abs(E.residual_variance_denominator(n, fs, freqs, wspec, residual) - trb) < 1e-10 * n
    return bool(ok)


@pytest.mark.parametrize("case", RES_CASES, ids=[f"r{i}" for i in range(len(RES_CASES))])
@pytest.mark.parametrize("residual", ["unweighted", "weighted"])
def test_residual_moments_against_brute_force(case, residual):
    assert _residual_check(case, residual)


@pytest.mark.parametrize("case", RES_CASES, ids=[f"r{i}" for i in range(len(RES_CASES))])
def test_unweighted_residual_law_eigenvalues(case):
    n, fs, freqs, wspec = case
    X = my_design(n, fs, freqs)
    p = X.shape[1]
    ev = np.sort(np.linalg.eigvalsh(brute_B(X, _wvals(wspec, n), "unweighted")))
    law = E.residual_distribution(n, fs, freqs, wspec)
    assert law.unit_multiplicity == n - 2 * p
    expect = np.sort(np.r_[np.zeros(p), np.ones(n - 2 * p), law.extra_eigenvalues])
    assert np.max(np.abs(ev - expect)) < 1e-9
    assert min(law.extra_eigenvalues) >= 1 - 1e-12
    if wspec == "rectangular":
        assert abs(law.trace_b - (n - p)) < 1e-12 and abs(law.satterthwaite_dof - (n - p)) < 1e-11
    else:
        assert law.trace_b > n - p + 0.1


def test_residual_dof_reference_values():
    """N = 1024, one interior line plus DC: hann d ~ N - p/2 (lambda ~ 3/2), nu ~ N - 5p/4."""
    law = E.residual_distribution(1024, 1, [0, F(1001, 10000)], "hann")
    assert abs(law.trace_b - (1024 - 6 + 4.5)) < 0.02
    assert abs(law.satterthwaite_dof - (1024 - 3.75)) < 0.05
    lw = E.residual_distribution(1024, 1, [0, F(1001, 10000)], "hann", "weighted")
    assert abs(lw.satterthwaite_dof - 2 * 1024 / 3) < 3     # (sum w)^2 / sum w^2 = 2N/3


def test_residual_moments_monte_carlo():
    n, fs, freqs, wspec = RES_CASES[0]
    X = my_design(n, fs, freqs)
    w = _wvals(wspec, n)
    K = np.linalg.solve(X.T @ (X * w[:, None]), (X * w[:, None]).T)
    T = 20000
    e = rng(1).standard_normal((T, n))
    for residual in ("unweighted", "weighted"):
        r = e - (e @ K.T) @ X.T
        q = np.sum(r * r, axis=1) if residual == "unweighted" else np.sum(r * r * w, axis=1)
        law = E.residual_distribution(n, fs, freqs, wspec, residual)
        z = (q.mean() - law.trace_b) / math.sqrt(2 * law.trace_b2 / T)
        assert abs(z) < 4.0, (residual, z)
        assert abs(q.var(ddof=1) / (2 * law.trace_b2) - 1) < 0.06


def test_covariance_monte_carlo():
    n, fs, freqs, wspec = CASES[4]                    # hann, two lines 2 bins apart
    X = my_design(n, fs, freqs)
    w = _wvals(wspec, n)
    K = np.linalg.solve(X.T @ (X * w[:, None]), (X * w[:, None]).T)
    T = 20000
    th = rng(2).standard_normal((T, n)) @ K.T         # sigma = 1, coefficient errors
    V = E.wls_covariance(n, fs, freqs, wspec, 1.0)
    lo, hi = scipy.stats.chi2.ppf([0.0005, 0.9995], T - 1) / (T - 1)
    ratio = th.var(axis=0, ddof=1) / np.diag(V)
    assert np.all((ratio > lo) & (ratio < hi)), ratio
    Ce = np.corrcoef(th.T)
    Cp = V / np.sqrt(np.outer(np.diag(V), np.diag(V)))
    assert np.max(np.abs(Ce - Cp) / ((1 - Cp ** 2) / math.sqrt(T) + 1e-12)) < 4.5


# ---------------------------------------------------------------------------------------------- line correlation
def _principal_angle_rho(n, fs, freqs, wspec, origin=0):
    """Independent canonical correlation: rows of B = M^-1 X'W for each line span subspaces of R^N; rho is the
    cosine of the smallest principal angle between them."""
    X = my_design(n, fs, freqs, origin)
    w = _wvals(wspec, n)
    B = np.linalg.solve(X.T @ (X * w[:, None]), (X * w[:, None]).T)
    idx, k = [], 0
    for f in freqs:
        m = 1 if F(f) / F(fs) in (0, F(1, 2)) else 2
        idx.append(list(range(k, k + m)))
        k += m
    L = len(freqs)
    out = np.eye(L)
    for i in range(L):
        for j in range(i + 1, L):
            Qi, _ = np.linalg.qr(B[idx[i]].T)
            Qj, _ = np.linalg.qr(B[idx[j]].T)
            out[i, j] = out[j, i] = np.linalg.svd(Qi.T @ Qj, compute_uv=False)[0]
    return out


@pytest.mark.parametrize("case", CASES[:7], ids=[f"c{i}" for i in range(7)])
def test_canonical_correlation_against_principal_angles(case):
    n, fs, freqs, wspec = case
    rho = E.line_correlation(n, fs, freqs, wspec)
    assert np.max(np.abs(rho - _principal_angle_rho(n, fs, freqs, wspec))) < 1e-9
    assert np.allclose(rho, rho.T) and np.all(np.diag(rho) == 1.0)


def test_canonical_correlation_is_origin_invariant_and_per_coefficient_maximum_is_not():
    n, fs = 4096, 1
    f0 = F(1000, 4096) + F(37, 409600)
    freqs = [f0, f0 + F(2, 10 * 4096)]                 # integration authority's example: 0.2 bins, rectangular
    can = [E.line_correlation(n, fs, freqs, "rectangular", origin=o)[0, 1] for o in (0, 1, 7, 1000, -333)]
    per = [E.line_correlation(n, fs, freqs, "rectangular", measure="per_coefficient_max", origin=o)[0, 1]
           for o in (0, 1, 7, 1000, -333)]
    assert abs(can[0] - 0.9355) < 1e-3 and abs(per[0] - 0.757) < 1e-3
    assert max(can) - min(can) < 1e-12
    assert max(per) - min(per) > 3e-3
    assert abs(_principal_angle_rho(n, fs, freqs, "rectangular", origin=1000)[0, 1] - can[0]) < 1e-9
    # weighted, three lines including DC
    fr = [0, F(3, 512) + F(1, 1536), F(5, 512)]
    a = E.line_correlation(512, 1, fr, "hann")
    b = E.line_correlation(512, 1, fr, "hann", origin=4321)
    assert np.max(np.abs(a - b)) < 1e-11


def test_line_correlation_orthogonal_coherent_lines():
    rho = E.line_correlation(64, 64, [0, 3, 10, 32], "rectangular")
    assert np.max(np.abs(rho - np.eye(4))) < 1e-14
    with pytest.raises(ValueError):
        E.line_correlation(64, 64, [0, 3], "rectangular", measure="max")


# ---------------------------------------------------------------------------------------------- bias map
def test_bias_matrix_against_direct_and_identity_for_a_coincident_line():
    n, fs, freqs, un = 128, 1, [0, F(10, 128) + F(1, 300)], [F(13, 128) + F(1, 77), F(1, 2)]
    X, Xu = my_design(n, fs, freqs), my_design(n, fs, un)
    for wspec in ("rectangular", "hann", ("kaiser", {"beta": 5.0})):
        w = _wvals(wspec, n)
        Bd = np.linalg.solve(X.T @ (X * w[:, None]), (X * w[:, None]).T @ Xu)
        assert rel(E.wls_bias_matrix(n, fs, freqs, wspec, un), Bd) < 1e-11
    Bm = E.wls_bias_matrix(n, fs, freqs, "hann", [freqs[1]])
    assert np.max(np.abs(Bm - np.array([[0, 0], [1, 0], [0, 1]]))) < 1e-12


# ---------------------------------------------------------------------------------------------- Rice and amplitude
def test_rice_cdf_against_scipy():
    worst = 0.0
    for nu in (0.0, 0.1, 0.7, 1.0, 2.5, 5.0, 12.0, 40.0):
        for r in (1e-3, 0.3, 1.0, 2.0, 3.7, 6.0, 11.0, 13.5, 45.0):
            for s in (0.4, 1.0, 2.0):
                v = E.rice_cdf(r, nu, s)
                worst = max(worst, abs(v - scipy.stats.rice.cdf(r / s, nu / s)),
                            abs(v - scipy.stats.ncx2.cdf((r / s) ** 2, 2, (nu / s) ** 2)) if nu > 0 else 0.0)
    assert worst < 1e-12
    assert E.rice_cdf(0.0, 1.0, 1.0) == 0.0
    with pytest.raises(ValueError):
        E.rice_cdf(1.0, 1.0, 0.0)


def test_delta_method_coverage_curve_and_threshold():
    z = scipy.stats.norm.ppf(0.975)
    assert abs(E.delta_method_coverage(0.0) - (1 - math.exp(-z * z / 2))) < 1e-14     # Rayleigh at rho = 0
    rho = np.round(np.arange(0, 8.0001, 0.01), 2)
    cov = np.array([E.delta_method_coverage(r) for r in rho])
    assert rho[cov < 0.945].max() == pytest.approx(0.73)
    assert cov.max() == pytest.approx(0.96253, abs=1e-5) and rho[np.argmax(cov)] == pytest.approx(2.0)
    bad = rho[np.abs(cov - 0.95) > 0.005]
    assert bad.max() < E.DELTA_METHOD_MIN_SNR and bad.max() == pytest.approx(2.82)
    # second computation of one point: numerical integration of the Rice density
    r = 1.5
    d = scipy.stats.rice(r)
    assert abs(E.delta_method_coverage(r) - (d.cdf(r + z) - d.cdf(r - z))) < 1e-10


def test_rice_interval_is_an_exact_neyman_inversion():
    """For a true nu, the Rice interval covers nu exactly when R lies between the 2.5 % and 97.5 % quantiles of the
    Rice law at nu, so its coverage is 0.95 by construction."""
    C = np.eye(2)
    for nu in (0.5, 2.0, 6.0):
        qlo = scipy.stats.rice.ppf(0.025, nu)
        qhi = scipy.stats.rice.ppf(0.975, nu)
        for R, inside in ((qlo * 1.0001, True), (qlo * 0.9999, False), (qhi * 0.9999, True), (qhi * 1.0001, False)):
            ci = E.amplitude_ci(R, 0.0, C, method="rice")
            assert (ci.lower <= nu <= ci.upper) == inside, (nu, R, ci)
            assert ci.valid


def test_amplitude_intervals_monte_carlo():
    T = 4000
    g = rng(3)
    for rho, pred in ((0.5, E.delta_method_coverage(0.5)), (4.0, E.delta_method_coverage(4.0))):
        z = g.standard_normal((T, 2)) + np.array([rho * math.cos(0.4), rho * math.sin(0.4)])
        R = np.hypot(z[:, 0], z[:, 1])
        hit = int(np.sum(np.abs(R - rho) <= scipy.stats.norm.ppf(0.975)))
        lo = scipy.stats.beta.ppf(0.025, hit, T - hit + 1)
        hi = scipy.stats.beta.ppf(0.975, hit + 1, T - hit)
        assert lo <= pred <= hi
        if rho == 0.5:
            assert hi < 0.95                       # the documented failure region is real
    # Rice intervals on a smaller sample (bisection cost)
    z = g.standard_normal((300, 2)) + np.array([0.8, 0.0])
    hits = sum(E.amplitude_ci(a, b, np.eye(2), method="rice").lower <= 0.8 <= E.amplitude_ci(
        a, b, np.eye(2), method="rice").upper for a, b in z)
    assert scipy.stats.binomtest(hits, 300, 0.95).pvalue > 0.001


def test_amplitude_ci_unit_and_validity():
    ci = E.amplitude_ci(3.0, 4.0, np.diag([0.04, 0.09]))
    g = np.array([0.6, 0.8])
    sd = math.sqrt(g @ np.diag([0.04, 0.09]) @ g)
    assert ci.estimate == 5.0 and math.isclose(ci.upper - 5.0, scipy.stats.norm.ppf(0.975) * sd, rel_tol=1e-12)
    assert ci.valid and ci.anisotropy == pytest.approx(1.25)
    weak = E.amplitude_ci(0.5, 0.0, np.eye(2))
    assert not weak.valid and "rice" in weak.reason
    assert not E.amplitude_ci(3.0, 0.0, np.diag([1.0, 1.1]), method="rice").valid
    for bad in (lambda: E.amplitude_ci(1, 1, np.eye(3)), lambda: E.amplitude_ci(1, 1, -np.eye(2)),
                lambda: E.amplitude_ci(1, 1, np.eye(2), method="profile"),
                lambda: E.amplitude_ci(1, 1, np.eye(2), level=1.0)):
        with pytest.raises(ValueError):
            bad()


# ---------------------------------------------------------------------------------------------- CRB and efficiency
def test_crb_known_frequencies_is_the_rectangular_covariance():
    for n, fs, freqs, _ in CASES[:5]:
        assert rel(E.crb(n, fs, freqs, 1.7), E.wls_covariance(n, fs, freqs, "rectangular", 1.7)) < 1e-10


def test_crb_unknown_frequency_against_closed_forms_and_reference_analytic():
    n, fs, f, A = 4096, 48000.0, F(4413, 10), 0.8
    phi = 0.3                                              # cosine phase
    c = A * complex(math.cos(phi), math.sin(phi))
    C = E.crb(n, fs, [f], 0.01, amplitudes=[c])
    # real tone, asymptotic: var(f) >= 12 / ((2 pi)^2 eta N (N^2 - 1)) fs^2 with eta = A^2 / (2 sigma^2)
    # (Kay 1993, Example 3.14). A first draft used the complex-tone constant (factor 2 too small); kept on record.
    rb = 12 * fs ** 2 / ((2 * math.pi) ** 2 * (A ** 2 / (2 * 0.01)) * n * (n * n - 1))
    assert abs(C[2, 2] / rb - 1) < 2e-3
    # reference.analytic (M1 reference, sine phase, model with DC): unweighted = CRB with DC; periodic hann sandwich
    phi_sin = phi + math.pi / 2
    for wname, warr in (("none", "rectangular"), ("hann", np.sin(np.pi * np.arange(n) / n) ** 2)):
        ref = weighted_sine_fit_frequency_std_hz(A, float(f), phi_sin, 0.1, n, fs, weights=wname)
        cov = E.frequency_fit_covariance(n, fs, [0, f], warr, 0.01, [0.0, c])
        assert abs(math.sqrt(cov[3, 3]) / ref - 1) < 1e-9
    assert abs(math.sqrt(E.crb(n, fs, [0, f], 0.01, amplitudes=[0.0, c])[3, 3]) /
               weighted_sine_fit_frequency_std_hz(A, float(f), phi_sin, 0.1, n, fs, weights="none") - 1) < 1e-9


def test_efficiency_ratios_tend_to_enbw_and_round_2_constant():
    r_hann = 3 * math.pi ** 2 * (2 * math.pi ** 2 - 15) / (4 * (math.pi ** 2 - 6) ** 2)
    f = F(48000 * 1001, 10000)                             # nu = 0.1001
    kf = E.efficiency_ratio(4096, 48000, [f], "hann")
    assert np.all(np.abs(kf - 1.5) < 0.01)
    bh = E.efficiency_ratio(4096, 48000, [f], "blackman_harris4")
    w = E.weights("blackman_harris4", 4096)
    assert np.all(np.abs(bh - 4096 * np.sum(w ** 2) / np.sum(w) ** 2) < 0.01)
    assert np.all(E.efficiency_ratio(256, 48000, [0, f], "rectangular") == pytest.approx(1.0, abs=1e-12))
    ur = E.efficiency_ratio(16384, 48000, [f], "hann", amplitudes=[0.5 - 0.2j])
    assert abs(ur[-1] - r_hann) < 5e-4


# ---------------------------------------------------------------------------------------------- mutations
def test_mutation_sandwich_replaced_by_inverse_normal_matrix_is_caught(monkeypatch):
    assert _covariance_check(CASES[0])
    monkeypatch.setattr(E, "_sandwich", lambda M, S: np.linalg.inv(M))
    assert caught(lambda: _covariance_check(CASES[0]))
    assert caught(lambda: (test_covariance_monte_carlo(), True)[1])     # the Monte Carlo check also fails


def test_mutation_b_column_sign_flipped_is_caught(monkeypatch):
    assert _model_check() and _covariance_check(CASES[4])
    monkeypatch.setattr(E, "_b_column_phase", lambda: F(-1, 4))    # +sin column: b sign flipped
    assert caught(_model_check)
    assert caught(lambda: _covariance_check(CASES[4]))


def _dc_nyquist_check() -> bool:
    n = 50
    lay = E.coefficient_layout(1, [0, F(1, 7), F(1, 2)])
    V = E.wls_covariance(n, 1, [0, F(1, 7), F(1, 2)], "hann", 1.0)
    w = E.weights("hann", n)
    return lay == ((0, "a"), (1, "a"), (1, "b"), (2, "a")) and abs(V[0, 0] * sum(w) ** 2 / sum(w ** 2) - 1) < 1e-2


def test_mutation_dc_and_nyquist_given_two_coefficients_is_caught(monkeypatch):
    assert _dc_nyquist_check()
    monkeypatch.setattr(E, "_is_real_line", lambda nu: False)
    assert caught(_dc_nyquist_check)


def test_mutation_float_phase_instead_of_exact_reduction_is_caught(monkeypatch):
    assert _large_phase_check()

    def float_angles(nu, phase, n):
        return 2 * np.pi * np.mod(float(nu) * np.arange(n, dtype=np.float64) + float(phase), 1.0)

    monkeypatch.setattr(E, "_reduced_angles", float_angles)
    assert caught(_large_phase_check)


def test_mutation_satterthwaite_replaced_by_n_minus_p_is_caught(monkeypatch):
    case = RES_CASES[0]
    assert _residual_check(case)
    monkeypatch.setattr(E, "_residual_moments", lambda n, p, grams, sums, residual: (float(n - p), float(n - p)))
    assert caught(lambda: _residual_check(case))
    assert caught(lambda: (test_residual_moments_monte_carlo(), True)[1])


# ---------------------------------------------------------------------------------------------- module contracts
def test_every_public_item_documents_units_convention_and_exactness():
    for name in E.__all__:
        obj = getattr(E, name)
        if not callable(obj):
            continue
        doc = obj.__doc__ or ""
        for word in ("Units", "Convention", "Exactness"):
            assert word in doc, f"{name}: docstring lacks {word}"


def test_estimators_imports_only_numpy_the_standard_library_and_shared_reference_infrastructure():
    allowed = {"__future__", "math", "dataclasses", "decimal", "fractions", "statistics", "typing", "numpy"}
    tree = ast.parse(Path(E.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mods = [node.module or ""]
        else:
            continue
        for m in mods:
            assert m.split(".")[0] in allowed or m == "dsp_lab.reference.convergence", f"estimators.py imports {m}"


def test_deterministic():
    def snap():
        return (E.wls_covariance(*CASES[0], 1.0).tobytes(), E.residual_distribution(*RES_CASES[1]).trace_b2,
                E.line_correlation(*CASES[4]).tobytes(), E.rice_cdf(2.0, 1.5, 0.7))
    assert snap() == snap()
