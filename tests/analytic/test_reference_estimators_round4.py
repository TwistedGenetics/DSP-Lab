"""Tests of the round-4 additions to ``dsp_lab.reference.estimators`` (owner: M2.6; checkpoint 18 section 6):
coloured-noise covariance and the per-frequency segment noise reference, the exact [X, WX] residual projection, the
exact interval-coverage quadratic form with Imhof's inversion, phase intervals, the weighting decision rule and the
detection probability of the C19 unknown-phase statistic.

Every function has (C13): unit tests against closed forms; boundary tests; a second, mathematically distinct
computation written here (brute-force N x N matrices from a design written in this file, ``scipy.linalg.toeplitz``,
``scipy.stats`` chi^2 / noncentral chi^2 / Rayleigh laws, ``scipy.integrate``, direct simulation of the actual interval
procedures); Monte Carlo spot checks; mutation tests that monkeypatch the module's own helpers.

Seed root: 6720007954351585845 = int(SHA-256(SEED_LABEL)[:16 hex], 16) mod 2^63 (label below). Tests use
SeedSequence(root, spawn_key=(1, k)); scripts/research/m2_6/round4_statistics.py uses spawn_key (2, ...). Exploratory,
not pre-registered: the root is spent by this round.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_estimators_round4.py
"""

from __future__ import annotations

import hashlib
import math
from fractions import Fraction as F

import numpy as np
import pytest
import scipy.integrate
import scipy.linalg
import scipy.signal
import scipy.stats

from dsp_lab.reference import estimators as E
from dsp_lab.reference.convergence import ReferenceNotConverged

SEED_LABEL = ("DSP-LAB M2.6 research round 4 statistics and estimator uncertainty (checkpoint 18; exploratory, "
              "not pre-registered)")
SEED_ROOT = 6720007954351585845
SPENT_OR_RESERVED = {
    2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
    424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201, 1716288729057577909,
    20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211, 1309319215251134699,
    569177142998195345, 3476959494557341653,
    # reserved: M2.4 calibration roots (docs/M2_4_PREREGISTRATION.md)
    837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906, 8456843351981038264,
    # reserved: M2.5 A3-A9 roots (docs/M2_5_PREREGISTRATION.md)
    1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
    491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
    7232007805453073452, 6276149275515170723,
}
Z975 = scipy.stats.norm.ppf(0.975)


def rng(k: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence(SEED_ROOT, spawn_key=(1, k)))


# ---------------------------------------------------------------------------------------------- independent helpers
def my_design(n, fs, freqs):
    """Design written here: a column cos(theta), b column -sin(theta), theta from exact integer residues."""
    cols = []
    for f in freqs:
        nu = F(f) / F(fs)
        p, q = nu.numerator, nu.denominator
        t = np.array([((p * i) % q) / q for i in range(n)])
        cols.append(np.cos(2 * np.pi * t))
        if 0 < nu < F(1, 2):
            cols.append(-np.sin(2 * np.pi * t))
    return np.column_stack(cols)


def my_weights(name, n):
    t = (np.arange(n) + 0.5) / n
    return {"rectangular": np.ones(n), "hann": np.sin(np.pi * t) ** 2}[name]


def my_estimator(X, w):
    return np.linalg.inv(X.T @ (X * w[:, None])) @ (X * w[:, None]).T


def ar1_noise(g, phi, n, trials):
    """Stationary AR(1), unit innovation variance: first sample from the stationary law, then the recursion."""
    u = g.standard_normal((trials, n))
    u[:, 0] /= math.sqrt(1 - phi * phi)
    return scipy.signal.lfilter([1.0], [1.0, -phi], u, axis=1)


def cp(k, n, level=0.999):
    a = 1 - level
    lo = scipy.stats.beta.ppf(a / 2, k, n - k + 1) if k > 0 else 0.0
    hi = scipy.stats.beta.ppf(1 - a / 2, k + 1, n - k) if k < n else 1.0
    return lo, hi


def caught(check) -> bool:
    try:
        return not check()
    except Exception:  # noqa: BLE001 - any failure of the check counts as detection
        return True


FS = 48000
FREQS3 = [0, F(1337, 10000) * FS, F(41, 100) * FS]           # DC + two interior lines, p = 5


# ---------------------------------------------------------------------------------------------- seed provenance
def test_seed_root_is_derived_from_its_label_and_not_spent_or_reserved():
    assert int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63) == SEED_ROOT
    assert SEED_ROOT not in SPENT_OR_RESERVED


# ---------------------------------------------------------------------------------------------- AR(1)
def test_ar1_autocovariance_and_psd_against_recursion_and_integral():
    r = E.ar1_autocovariance(50, -0.7, 2.0)
    # Yule-Walker recursion r[k] = phi r[k-1], r[0] = s^2/(1 - phi^2)
    ref = [2.0 / (1 - 0.49)]
    for _ in range(49):
        ref.append(-0.7 * ref[-1])
    assert np.max(np.abs(r - np.array(ref))) < 1e-14
    integ, _ = scipy.integrate.quad(lambda v: float(E.ar1_psd(v, -0.7, 2.0)), -0.5, 0.5, epsabs=1e-13)
    assert integ == pytest.approx(r[0], rel=1e-11)
    # PSD as the DTFT of r (a long truncated sum, |phi|^400 negligible)
    rl = E.ar1_autocovariance(400, 0.6)
    for v in (0.0, 0.123, 0.5):
        dtft = rl[0] + 2 * np.sum(rl[1:] * np.cos(2 * np.pi * v * np.arange(1, 400)))
        assert float(E.ar1_psd(v, 0.6)) == pytest.approx(dtft, rel=1e-12)
    assert np.array_equal(E.ar1_autocovariance(4, 0.0), [1.0, 0.0, 0.0, 0.0])
    for bad in (1.0, -1.0, 1.5):
        with pytest.raises(ValueError):
            E.ar1_autocovariance(4, bad)
        with pytest.raises(ValueError):
            E.ar1_psd(0.1, bad)


# ---------------------------------------------------------------------------------------------- coloured covariance
def _coloured_check(n=96, phi=-0.5, w="hann") -> bool:
    r = E.ar1_autocovariance(n, phi)
    X = my_design(n, FS, FREQS3)
    B = my_estimator(X, my_weights(w, n))
    ref = B @ scipy.linalg.toeplitz(r) @ B.T
    got = E.wls_covariance_coloured(n, FS, FREQS3, w, r)
    return float(np.max(np.abs(got - ref)) / np.max(np.abs(ref))) < 1e-11


def test_coloured_covariance_against_brute_force_toeplitz():
    assert _coloured_check(96, -0.5, "hann")
    assert _coloured_check(64, 0.9, "rectangular")
    assert _coloured_check(33, 0.3, "hann")


def test_coloured_covariance_reduces_to_white_and_tends_to_psd_ratio():
    n = 128
    white = np.zeros(n)
    white[0] = 2.5
    assert np.max(np.abs(E.wls_covariance_coloured(n, FS, FREQS3, "hann", white)
                         - E.wls_covariance(n, FS, FREQS3, "hann", 2.5))) < 1e-15
    n = 2048
    r = E.ar1_autocovariance(n, -0.5)
    ratio = np.diag(E.wls_covariance_coloured(n, FS, FREQS3, "hann", r)) / np.diag(
        E.wls_covariance(n, FS, FREQS3, "hann", r[0]))
    psd = E.ar1_psd([0, 0.1337, 0.1337, 0.41, 0.41], -0.5) / r[0]
    assert np.max(np.abs(ratio / psd - 1)) < 2e-3


def test_coloured_covariance_boundaries():
    with pytest.raises(ValueError):
        E.wls_covariance_coloured(64, FS, FREQS3, "hann", np.ones(10))          # too few lags
    with pytest.raises(ValueError):
        E.wls_covariance_coloured(8, FS, FREQS3, "hann", np.r_[0.0, np.zeros(7)])
    with pytest.raises(ValueError):
        E.wls_covariance_coloured(8, FS, FREQS3, "hann", np.r_[1.0, 2.0, np.zeros(6)])


def test_coloured_covariance_monte_carlo():
    n, phi, T = 128, 0.8, 6000
    r = E.ar1_autocovariance(n, phi)
    V = E.wls_covariance_coloured(n, FS, FREQS3, "hann", r)
    B = my_estimator(my_design(n, FS, FREQS3), my_weights("hann", n))
    th = ar1_noise(rng(1), phi, n, T) @ B.T
    ratio = np.var(th, axis=0, ddof=0) / np.diag(V)
    lo, hi = scipy.stats.chi2.ppf([0.0005, 0.9995], T) / T          # chi^2 band per coefficient (99.9 %)
    assert np.all((ratio > lo - 0.01) & (ratio < hi + 0.01)), ratio


def test_mutation_coloured_covariance_replaced_by_white_is_caught(monkeypatch):
    assert _coloured_check()
    monkeypatch.setattr(E, "_lagged_apply", lambda r, Y, offset=0, block=256: r[0] * Y)
    assert caught(_coloured_check)


# ---------------------------------------------------------------------------------------------- segment reference
def _segment_brute(n, freqs, w, r_full, K, S, line):
    X = my_design(n, FS, freqs)
    B = my_estimator(X, my_weights(w, n))
    lay = E.coefficient_layout(FS, freqs)
    I = [k for k, (ln, _) in enumerate(lay) if ln == line]
    L = (K - 1) * S + n
    C = scipy.linalg.toeplitz(r_full[:L])
    E_big = np.zeros((len(I) * K, L))
    for s in range(K):
        E_big[s * len(I):(s + 1) * len(I), s * S:s * S + n] = B[I, :]
    Sz = E_big @ C @ E_big.T
    A = np.eye(len(I) * K) / (len(I) * K)
    mean = float(np.trace(A @ Sz))
    var = float(2 * np.trace(A @ Sz @ A @ Sz))
    return mean, var


def _segment_check() -> bool:
    n, K, S = 48, 5, 50
    r = E.ar1_autocovariance((K - 1) * S + n, 0.97)
    law = E.segment_reference_law(n, FS, FREQS3, "rectangular", r, K, 1, stride=S)
    m, v = _segment_brute(n, FREQS3, "rectangular", r, K, S, 1)
    return abs(law.mean / m - 1) < 1e-10 and abs(law.variance / v - 1) < 1e-10


def test_segment_reference_law_against_brute_force():
    assert _segment_check()
    n, K = 40, 4
    r = E.ar1_autocovariance(K * n, -0.6)
    for line in (0, 2):
        law = E.segment_reference_law(n, FS, FREQS3, "hann", r, K, line)
        m, v = _segment_brute(n, FREQS3, "hann", r, K, n, line)
        assert law.mean == pytest.approx(m, rel=1e-10) and law.variance == pytest.approx(v, rel=1e-10)
        assert law.nominal_dof == K * (1 if line == 0 else 2)


def test_segment_reference_white_isotropic_gives_nominal_dof_exactly():
    n, K = 64, 6
    white = np.zeros(K * n)
    white[0] = 1.0
    law = E.segment_reference_law(n, 1, [F(5, 64)], "rectangular", white, K, 0)   # on-bin: isotropic block
    assert law.anisotropy == pytest.approx(0.0, abs=1e-12)
    assert law.satterthwaite_dof == pytest.approx(2 * K, rel=1e-12)
    assert law.mean == pytest.approx(2 / n, rel=1e-12)
    assert law.adjacent_correlation == pytest.approx(0.0, abs=1e-12)
    with pytest.raises(ValueError):
        E.segment_reference_law(n, 1, [F(5, 64)], "rectangular", white, K, 0, stride=n - 1)
    with pytest.raises(ValueError):
        E.segment_reference_law(n, 1, [F(5, 64)], "rectangular", white[:K * n - 1], K, 0)
    with pytest.raises(ValueError):
        E.segment_reference_law(n, 1, [F(5, 64)], "rectangular", white, K, 3)          # no such line


def test_segment_reference_monte_carlo_with_correlated_segments():
    n, K, phi, T = 32, 4, 0.95, 6000
    freqs = [F(3, 32) + F(1, 100)]
    r = E.ar1_autocovariance(K * n, phi)
    law = E.segment_reference_law(n, 1, freqs, "rectangular", r, K, 0)
    assert law.adjacent_correlation > 0.05 and law.satterthwaite_dof < 0.9 * law.nominal_dof
    B = my_estimator(my_design(n, 1, freqs), np.ones(n))
    e = ar1_noise(rng(2), phi, K * n, T).reshape(T, K, n)
    th = e @ B.T                                   # T x K x 2
    s2 = np.sum(th ** 2, axis=(1, 2)) / (2 * K)
    se_m = math.sqrt(law.variance / T)
    assert abs(np.mean(s2) - law.mean) < 4.5 * se_m
    assert np.var(s2) / law.variance == pytest.approx(1.0, abs=0.12)


def test_mutation_segment_correlation_ignored_is_caught(monkeypatch):
    assert _segment_check()
    orig = E._segment_cross_blocks
    monkeypatch.setattr(E, "_segment_cross_blocks",
                        lambda r, BI, K, S: [g if i == 0 else 0 * g for i, g in enumerate(orig(r, BI, K, S))])
    assert caught(_segment_check)


# ---------------------------------------------------------------------------------------------- augmented residual
def _augmented_check(w="hann", n=64) -> bool:
    aug = E.augmented_residual_basis(n, FS, FREQS3, w)
    X = my_design(n, FS, FREQS3)
    ww = my_weights(w, n)
    B = my_estimator(X, ww)
    P = np.eye(n) - aug.basis @ aug.basis.T
    U = np.hstack([X, X * ww[:, None]])
    Qr, _ = np.linalg.qr(U)                       # brute-force projector (rank known: p or 2p)
    Pb = np.eye(n) - Qr[:, :aug.rank] @ Qr[:, :aug.rank].T if aug.rank == U.shape[1] else None
    ok = np.max(np.abs(B @ P)) < 1e-12 and np.max(np.abs(P @ U)) < 1e-12
    ok = ok and abs(np.trace(P) - aug.dof) < 1e-10 and np.max(np.abs(P @ P - P)) < 1e-12
    if Pb is not None:
        ok = ok and np.max(np.abs(P - Pb)) < 1e-11
    return bool(ok)


def test_augmented_residual_rank_dof_and_independence():
    assert _augmented_check("hann", 64) and _augmented_check("rectangular", 64) and _augmented_check("hann", 33)
    p = len(E.coefficient_layout(FS, FREQS3))
    assert E.augmented_residual_basis(64, FS, FREQS3, "rectangular").rank == p
    assert E.augmented_residual_basis(64, FS, FREQS3, "hann").rank == 2 * p
    assert E.augmented_residual_basis(64, FS, FREQS3, "blackman_harris4").dof == 64 - 2 * p
    w01 = np.r_[np.ones(40), np.zeros(24)]                         # 0/1 weights: WX in col X restricted -> rank
    aug = E.augmented_residual_basis(64, FS, FREQS3, w01)
    assert p < aug.rank <= 2 * p


def test_augmented_residual_boundaries():
    with pytest.raises(ValueError):
        E.augmented_residual_basis(9, FS, FREQS3, "hann")            # rank [X, WX] = 9 = N: no residual dof
    small = E.augmented_residual_basis(10, FS, FREQS3, "hann")       # exact dependence at tiny N: rank 9 < 2p
    assert small.rank == 9 and small.dof == 1 and small.gap > 1e14
    w = 1.0 + 3e-10 * E.weights("hann", 64)                         # W X almost in col X: rank ambiguous
    with pytest.raises(ReferenceNotConverged):
        E.augmented_residual_basis(64, FS, FREQS3, w)
    with pytest.raises(ValueError):
        E.augmented_residual_sum_of_squares(np.zeros(63), 64, FS, FREQS3, "hann")


def test_augmented_residual_monte_carlo_chi2_and_exact_t_coverage():
    n, T, sigma = 48, 20000, 0.7
    X = my_design(n, FS, FREQS3)
    w = my_weights("hann", n)
    B = my_estimator(X, w)
    aug = E.augmented_residual_basis(n, FS, FREQS3, "hann")
    theta = np.array([0.3, 1.0, -0.5, 0.2, 0.4])
    e = sigma * rng(3).standard_normal((T, n))
    x = e + X @ theta
    th = x @ B.T
    ra = x - (x @ aug.basis) @ aug.basis.T
    q = np.sum(ra ** 2, axis=1) / sigma ** 2
    assert scipy.stats.kstest(q, scipy.stats.chi2(aug.dof).cdf).pvalue > 1e-3
    assert abs(np.corrcoef(q, th[:, 1] ** 2)[0, 1]) < 4.5 / math.sqrt(T)
    s2 = np.sum(ra ** 2, axis=1) / aug.dof
    V = B @ B.T
    tq = scipy.stats.t.ppf(0.975, aug.dof)
    cov = np.mean(np.abs(th[:, 1] - theta[1]) <= tq * np.sqrt(s2 * V[1, 1]))
    lo, hi = cp(int(round(cov * T)), T)
    assert lo <= 0.95 <= hi
    rss, dof = E.augmented_residual_sum_of_squares(x[0], n, FS, FREQS3, "hann")
    assert dof == aug.dof and rss == pytest.approx(np.sum(ra[0] ** 2), rel=1e-12)


def test_mutation_augmented_without_wx_is_caught(monkeypatch):
    assert _augmented_check()
    monkeypatch.setattr(E, "_augmented_matrix", lambda X, w: X)
    assert caught(_augmented_check)


# ---------------------------------------------------------------------------------------------- Imhof, coverage form
def test_imhof_against_chi2_noncentral_and_independent_quadrature():
    for m, x in ((5, 0.5), (10, 12.0), (50, 40.0), (200, 250.0)):
        v, rec = E.imhof_cdf(np.ones(m), x)
        assert abs(v - scipy.stats.chi2.cdf(x, m)) < 1e-10 and rec.accepted
    lam = np.array([2.0, 1.0, 0.5, -1.0, -0.3])
    for x in (0.0, 0.2, -1.5):
        def f(u, x=x):
            th = 0.5 * np.sum(np.arctan(lam * u)) - 0.5 * x * u
            return math.sin(th) / (u * np.prod((1 + (lam * u) ** 2) ** 0.25))
        ref = 0.5 - scipy.integrate.quad(f, 0, np.inf, limit=500, epsabs=1e-13)[0] / math.pi
        assert E.imhof_cdf(lam, x)[0] == pytest.approx(ref, abs=1e-8)
    # a scaled chi^2: 2 chi^2_6 <= 3
    assert E.imhof_cdf([2] * 6, 3.0)[0] == pytest.approx(scipy.stats.chi2.cdf(1.5, 6), abs=1e-10)
    assert E.imhof_cdf([0.0, 0.0], 1.0)[0] == 1.0 and E.imhof_cdf([], -1.0)[0] == 0.0
    with pytest.raises(ValueError):
        E.imhof_cdf([1.0, 2.0], 1.0)
    with pytest.raises(ReferenceNotConverged):                     # m = 3 and x != 0: too many panels
        E.imhof_cdf([1.0, 2.0, 3.0], 0.5)
    assert E.imhof_cdf([1.0, 2.0, 3.0], 0.0)[0] == pytest.approx(0.0, abs=1e-10)   # positive form at 0
    with pytest.raises(ValueError):
        E.imhof_cdf([1.0, np.nan, 2.0, 3.0], 1.0)


def _coverage_mc(n, freqs, w, coef, T, g, residual="unweighted"):
    """Direct simulation of the residual-based t interval (sigma_hat^2 = r'r/d, t_nu) written here."""
    X = my_design(n, FS, freqs)
    ww = my_weights(w, n)
    B = my_estimator(X, ww)
    V = B @ B.T
    P = np.eye(n) - X @ B
    d = np.trace(P.T @ P)
    nu = E.effective_dof(n, FS, freqs, w)
    e = g.standard_normal((T, n))
    th = e @ B.T
    r = e @ P.T
    s2 = np.sum(r ** 2, axis=1) / d
    tq = scipy.stats.t.ppf(0.975, nu)
    return float(np.mean(np.abs(th[:, coef]) <= tq * np.sqrt(s2 * V[coef, coef])))


def _form_value(n, freqs, w, coef, residual="unweighted"):
    if residual == "unweighted":
        nu = E.effective_dof(n, FS, freqs, w)
    else:
        nu = E.augmented_residual_basis(n, FS, freqs, w).dof
    c = scipy.stats.t.ppf(0.975, nu) ** 2
    return E.imhof_cdf(E.interval_coverage_form(n, FS, freqs, w, [coef], c, residual=residual), 0.0)[0]


def test_interval_coverage_form_against_direct_simulation():
    T = 40000
    pred = _form_value(32, FREQS3, "hann", 1)
    mc = _coverage_mc(32, FREQS3, "hann", 1, T, rng(4))
    lo, hi = cp(int(round(mc * T)), T)
    assert lo <= pred <= hi, (pred, mc)
    assert pred > 0.95                                   # round-3 finding: slightly conservative at small d


def test_interval_coverage_form_is_exact_for_rectangular_and_augmented():
    assert _form_value(24, FREQS3, "rectangular", 2) == pytest.approx(0.95, abs=1e-9)
    for w in ("hann",):
        for n in (24, 40, 80):
            assert _form_value(n, FREQS3, w, 1, "augmented") == pytest.approx(0.95, abs=1e-9)
    # the F(2, dof) region of an interior line, augmented: exact as well
    aug = E.augmented_residual_basis(40, FS, FREQS3, "hann")
    c = scipy.stats.f.ppf(0.95, 2, aug.dof)
    ev = E.interval_coverage_form(40, FS, FREQS3, "hann", [3, 4], c, residual="augmented")
    assert E.imhof_cdf(ev, 0.0)[0] == pytest.approx(0.95, abs=1e-9)
    with pytest.raises(ValueError):
        E.interval_coverage_form(40, FS, FREQS3, "hann", [1, 1], 4.0)
    with pytest.raises(ValueError):
        E.interval_coverage_form(40, FS, FREQS3, "hann", [1], 4.0, residual="weighted")


def test_mutation_denominator_n_minus_p_is_caught(monkeypatch):
    pred = _form_value(32, FREQS3, "hann", 1)
    orig = E._residual_operator

    def mutant(X, w, B, residual, n, fs, freqs, weights):
        R, D = orig(X, w, B, residual, n, fs, freqs, weights)
        return R, float(X.shape[0] - X.shape[1])

    monkeypatch.setattr(E, "_residual_operator", mutant)
    mut = _form_value(32, FREQS3, "hann", 1)
    T = 40000
    mc = _coverage_mc(32, FREQS3, "hann", 1, T, rng(4))
    lo, hi = cp(int(round(mc * T)), T)
    assert lo <= pred <= hi and not lo <= mut <= hi, (pred, mut, mc)


def test_mutation_imhof_sign_of_x_is_caught(monkeypatch):
    def check():
        return abs(E.imhof_cdf(np.ones(10), 12.0)[0] - scipy.stats.chi2.cdf(12.0, 10)) < 1e-9
    assert check()
    orig = E._imhof_integrand
    monkeypatch.setattr(E, "_imhof_integrand", lambda u, lam, x: orig(u, lam, -x))
    assert caught(check)


# ---------------------------------------------------------------------------------------------- phase
def test_phase_coverage_at_zero_snr_against_rayleigh_quadrature():
    # rho = 0: the phase is uniform and independent of r ~ Rayleigh: coverage = E[min(1, h(r)/pi)]
    for method, h in (("delta", lambda r: min(math.pi, Z975 / r)),
                      ("projected", lambda r: math.pi if r <= math.sqrt(-2 * math.log(0.05))
                       else math.asin(math.sqrt(-2 * math.log(0.05)) / r))):
        ref = scipy.integrate.quad(lambda r: r * math.exp(-r * r / 2) * h(r) / math.pi, 0, 40, limit=400,
                                   points=[Z975 / math.pi, math.sqrt(-2 * math.log(0.05))], epsabs=1e-13)[0]
        assert E.phase_interval_coverage(0.0, method=method)[0] == pytest.approx(ref, abs=1e-9)


def test_phase_coverage_against_dblquad_and_monte_carlo():
    for rho in (1.5, 4.0):
        def inner(r):
            h = min(math.pi, Z975 / r)
            return scipy.integrate.quad(lambda p: math.exp(-(r * r + rho * rho - 2 * r * rho * math.cos(p)) / 2),
                                        -h, h, epsabs=1e-14)[0] * r / (2 * math.pi)
        ref = scipy.integrate.quad(inner, 0, rho + 12, points=[Z975 / math.pi], limit=400, epsabs=1e-12)[0]
        assert E.phase_interval_coverage(rho)[0] == pytest.approx(ref, abs=1e-8)
    g = rng(5)
    T = 40000
    for rho in (1.0, 3.0):
        zc = rho + g.standard_normal(T) + 1j * g.standard_normal(T)
        hit = np.abs(np.angle(zc)) <= np.minimum(np.pi, Z975 / np.abs(zc))
        lo, hi = cp(int(hit.sum()), T)
        assert lo <= E.phase_interval_coverage(rho)[0] <= hi


def test_phase_delta_threshold_and_projected_conservative():
    grid = np.round(np.arange(4.5, 6.51, 0.01), 2)
    cov = np.array([E.phase_interval_coverage(float(r))[0] for r in grid])
    ok = np.abs(cov - 0.95) <= 0.005
    first = grid[np.argmax(ok)]
    assert first == pytest.approx(5.44) and np.all(ok[grid >= first])
    assert E.PHASE_DELTA_MIN_SNR == 5.5 and E.PHASE_DELTA_MIN_SNR >= first
    for rho in (0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0):
        assert E.phase_interval_coverage(rho, method="projected")[0] >= 0.95
    assert E.phase_interval_coverage(20.0, method="projected")[0] == pytest.approx(
        2 * scipy.stats.norm.cdf(math.sqrt(-2 * math.log(0.05))) - 1, abs=1e-6)
    with pytest.raises(ValueError):
        E.phase_interval_coverage(-1.0)
    with pytest.raises(ValueError):
        E.phase_interval_coverage(1.0, method="rice")


def test_phase_arcsin_threshold_and_monte_carlo():
    grid = np.round(np.arange(0.8, 2.01, 0.01), 2)
    cov = np.array([E.phase_interval_coverage(float(r), method="arcsin")[0] for r in grid])
    ok = np.abs(cov - 0.95) <= 0.005
    first = grid[np.argmax(ok)]
    assert first == pytest.approx(1.02) and np.all(ok[grid >= first])
    assert np.all(np.diff(cov) > 0) and np.all(cov < 0.95)
    assert E.PHASE_ARCSIN_MIN_SNR == 1.1 and E.PHASE_ARCSIN_MIN_SNR >= first
    # projected with radius z is the same interval
    lev = 1 - math.exp(-Z975 ** 2 / 2)
    assert E.phase_interval_coverage(1.3, method="arcsin")[0] == pytest.approx(
        E.phase_interval_coverage(1.3, lev, "projected")[0], abs=1e-12)
    g = rng(9)
    T = 40000
    for rho in (0.5, 2.0):
        zc = rho + g.standard_normal(T) + 1j * g.standard_normal(T)
        r = np.abs(zc)
        h = np.where(r > Z975, np.arcsin(np.minimum(1.0, Z975 / r)), np.pi)
        lo, hi = cp(int(np.sum(np.abs(np.angle(zc)) <= h)), T)
        assert lo <= E.phase_interval_coverage(rho, method="arcsin")[0] <= hi
    pa = E.phase_ci(1.0, 1.0, 0.04 * np.eye(2), method="arcsin")
    assert pa.half_width == pytest.approx(math.asin(Z975 * 0.2 / math.sqrt(2)), rel=1e-12) and pa.valid
    assert E.phase_ci(0.3, 0.0, 0.04 * np.eye(2), method="arcsin").full_circle
    assert not E.phase_ci(0.2, 0.0, 0.04 * np.eye(2), method="arcsin").valid


def test_phase_ci_unit_and_validity():
    C = 0.04 * np.eye(2)
    pi_ = E.phase_ci(1.0, 1.0, C)
    assert pi_.estimate == pytest.approx(math.pi / 4)
    assert pi_.half_width == pytest.approx(Z975 * 0.2 / math.sqrt(2), rel=1e-12)
    assert pi_.valid and pi_.snr_hat == pytest.approx(math.sqrt(2) / 0.2)
    low = E.phase_ci(0.5, 0.0, C)
    assert not low.valid and "5.5" in low.reason
    pr = E.phase_ci(0.3, 0.0, C, method="projected")              # |c| = 1.5 s <= R s = 2.448 s
    assert pr.full_circle and pr.half_width == pytest.approx(math.pi)
    pr = E.phase_ci(1.0, 0.0, C, method="projected")
    assert pr.half_width == pytest.approx(math.asin(math.sqrt(-2 * math.log(0.05)) * 0.2), rel=1e-12)
    with pytest.raises(ValueError):
        E.phase_ci(1.0, 0.0, np.eye(3))
    with pytest.raises(ValueError):
        E.phase_ci(1.0, 0.0, C, method="rice")


def test_mutation_phase_half_width_halved_is_caught(monkeypatch):
    def check():
        g = rng(6)
        zc = 2.0 + g.standard_normal(20000) + 1j * g.standard_normal(20000)
        hit = np.abs(np.angle(zc)) <= np.minimum(np.pi, Z975 / np.abs(zc))
        lo, hi = cp(int(hit.sum()), 20000)
        return lo <= E.phase_interval_coverage(2.0)[0] <= hi
    assert check()
    orig = E._phase_half_width
    monkeypatch.setattr(E, "_phase_half_width", lambda r, level, method: 0.5 * orig(r, level, method))
    assert caught(check)


# ---------------------------------------------------------------------------------------------- weighting rule
N_W = 256
F0 = (F(60) + F(37, 100)) / N_W                       # cycles per sample (fs = 1)


def _brute_worst_bias_ratio(w, fu, A):
    """max over the unmodelled phase (grid of 3600) of |bias_i| / sd_i, from N x N matrices written here."""
    X = my_design(N_W, 1, [F0])
    Xu = my_design(N_W, 1, [fu])
    B = my_estimator(X, my_weights(w, N_W))
    sd = np.sqrt(np.diag(B @ B.T))
    ph = np.linspace(0, 2 * np.pi, 3600, endpoint=False)
    tu = A * np.vstack([np.cos(ph), np.sin(ph)])
    bias = B @ Xu @ tu
    return float(np.max(np.abs(bias) / sd[:, None]))


def _weighting_check() -> bool:
    fu = F0 + F(53, 10) / N_W
    dec = E.select_weighting(N_W, 1, [F0], 0, [(fu, 5.0)], candidates=("rectangular", "hann"))
    rows = {r["weighting"]: r for r in dec.table}
    return all(abs(rows[w]["bias_ratio"] / _brute_worst_bias_ratio(w, fu, 5.0) - 1) < 1e-5
               for w in ("rectangular", "hann"))


def test_select_weighting_bias_ratio_against_brute_force():
    assert _weighting_check()


def test_select_weighting_decisions():
    assert E.select_weighting(N_W, 1, [F0], 0, []).choice == "rectangular"
    fu = F0 + F(53, 10) / N_W
    weak = E.select_weighting(N_W, 1, [F0], 0, [(fu, 0.01)])
    assert weak.choice == "rectangular"
    strong = E.select_weighting(N_W, 1, [F0], 0, [(fu, 3.0)])
    assert strong.choice not in (None, "rectangular")
    chosen = [r for r in strong.table if r["weighting"] == strong.choice][0]
    assert chosen["admissible"] and chosen["worst_coverage"] >= 0.9454
    assert all(r["variance_ratio"] >= chosen["variance_ratio"] for r in strong.table if r["admissible"])
    huge = E.select_weighting(N_W, 1, [F0], 0, [(F0 + F(3, 2) / N_W, 1e4)])
    assert huge.choice is None
    # two components: the bias ratio bounds each single worst case and is at most their sum (triangle inequality)
    fu2 = F0 - F(41, 10) / N_W
    two = E.select_weighting(N_W, 1, [F0], 0, [(fu, 1.0), (fu2, 1.0)], candidates=("hann",)).table[0]["bias_ratio"]
    one = [E.select_weighting(N_W, 1, [F0], 0, [(f, 1.0)], candidates=("hann",)).table[0]["bias_ratio"]
           for f in (fu, fu2)]
    assert max(one) <= two <= sum(one) * (1 + 1e-12)
    assert two >= _brute_worst_bias_ratio("hann", fu, 1.0)
    nd = scipy.stats.norm
    d = 0.2
    assert nd.cdf(Z975 - d) - nd.cdf(-Z975 - d) >= 0.945 > nd.cdf(Z975 - 0.21) - nd.cdf(-Z975 - 0.21)
    with pytest.raises(ValueError):
        E.select_weighting(N_W, 1, [F0], 0, [], max_bias_ratio=0.0)


def test_select_weighting_coverage_monte_carlo():
    """sigma known, unmodelled line at the worst phase for coefficient a: coverage of the rectangular and chosen
    intervals agrees with worst_coverage."""
    fu = F0 + F(53, 10) / N_W
    A = 3.0
    dec = E.select_weighting(N_W, 1, [F0], 0, [(fu, A)], candidates=("rectangular", "hann"))
    X = my_design(N_W, 1, [F0])
    Xu = my_design(N_W, 1, [fu])
    T = 20000
    g = rng(7)
    for row in dec.table:
        w = row["weighting"]
        B = my_estimator(X, my_weights(w, N_W))
        sd = np.sqrt(np.diag(B @ B.T))
        G = B @ Xu
        i = int(np.argmax(np.linalg.norm(G, axis=1) / sd))
        tu = A * G[i] / np.linalg.norm(G[i])                       # worst phase for coefficient i
        th = g.standard_normal((T, N_W)) @ B.T + (G @ tu)[None, :]
        cov = np.mean(np.abs(th[:, i]) <= Z975 * sd[i])
        lo, hi = cp(int(round(cov * T)), T)
        assert lo <= row["worst_coverage"] <= hi, (w, cov, row["worst_coverage"])


def test_mutation_worst_case_bias_uses_one_column_is_caught(monkeypatch):
    assert _weighting_check()

    def mutant(Bm, rows, un_layout, amplitudes):
        out = np.zeros(len(rows))
        for u, A in enumerate(amplitudes):
            j = [k for k, (ln, _) in enumerate(un_layout) if ln == u][0]
            out += abs(A) * np.abs(Bm[list(rows), j])
        return out

    monkeypatch.setattr(E, "_worst_case_bias", mutant)
    assert caught(_weighting_check)


# ---------------------------------------------------------------------------------------------- detection
N_D = 128
FA = (F(30) + F(1, 3)) / N_D


def _detection_null_check(sep=F(1, 4)) -> bool:
    """False-alarm probability of line 0 with a correlated modelled neighbour: exactly alpha/n_tests."""
    freqs = [FA, FA + sep / N_D]
    d = E.detection_probability(N_D, 1, freqs, "hann", [0.0, 2.0], 0, alpha=0.01, n_tests=2)
    return abs(d.probability - 0.005) < 1e-12


def test_detection_null_law_exact_under_correlation_and_power_against_ncx2():
    for sep in (F(1, 4), F(1, 2), F(3)):
        assert _detection_null_check(sep)
    freqs = [FA, FA + F(1, 2) / N_D]
    d = E.detection_probability(N_D, 1, freqs, "hann", [0.4 + 0.1j, 1.0], 0, sigma2=0.5, alpha=0.01, n_tests=2)
    X = my_design(N_D, 1, freqs)
    B = my_estimator(X, my_weights("hann", N_D))
    S = 0.5 * (B @ B.T)[:2, :2]
    mu = np.array([0.4, 0.1])
    lam = float(mu @ np.linalg.solve(S, mu))
    assert d.noncentrality == pytest.approx(lam, rel=1e-10)
    assert d.threshold == pytest.approx(scipy.stats.chi2.ppf(1 - 0.005, 2), rel=1e-12)
    assert d.probability == pytest.approx(scipy.stats.ncx2.sf(d.threshold, 2, lam), abs=1e-12)
    # DC line (k = 1): closed form
    dd = E.detection_probability(N_D, 1, [0, F(30, N_D)], "rectangular", [0.05, 0.0], 0, alpha=0.01)
    lam1 = 0.05 ** 2 * N_D
    zc = scipy.stats.norm.ppf(0.995)
    assert dd.k == 1 and dd.noncentrality == pytest.approx(lam1, rel=1e-10)
    assert dd.probability == pytest.approx(scipy.stats.norm.sf(zc - math.sqrt(lam1))
                                           + scipy.stats.norm.cdf(-zc - math.sqrt(lam1)), abs=1e-12)
    with pytest.raises(ValueError):
        E.detection_probability(N_D, 1, [0, FA], "rectangular", [0.05j, 0.0], 0)
    with pytest.raises(ValueError):
        E.detection_probability(N_D, 1, [0, FA], "rectangular", [0.05], 0)


def test_detection_monte_carlo_correlated_and_unmodelled():
    T = 20000
    g = rng(8)
    freqs = [FA, FA + F(3, 10) / N_D]
    X = my_design(N_D, 1, freqs)
    B = my_estimator(X, my_weights("hann", N_D))
    V = B @ B.T
    Si = np.linalg.inv(V[:2, :2])
    thr = scipy.stats.chi2.ppf(1 - 0.005, 2)
    # power with a correlated modelled neighbour
    d = E.detection_probability(N_D, 1, freqs, "hann", [0.35, 1.0], 0, alpha=0.01, n_tests=2)
    th = g.standard_normal((T, N_D)) @ B.T + np.array([0.35, 0.0, 1.0, 0.0])
    stat = np.einsum("ti,ij,tj->t", th[:, :2], Si, th[:, :2])
    lo, hi = cp(int(np.sum(stat > thr)), T)
    assert lo <= d.probability <= hi
    # false alarm with an unmodelled line 1.6 bins below line 0
    fu = FA - F(8, 5) / N_D
    d0 = E.detection_probability(N_D, 1, freqs, "hann", [0.0, 1.0], 0, alpha=0.01, n_tests=2,
                                 unmodelled=[(fu, 2.0 * np.exp(0.4j))])
    Xu = my_design(N_D, 1, [fu])
    th = g.standard_normal((T, N_D)) @ B.T + np.array([0.0, 0.0, 1.0, 0.0]) + B @ Xu @ (2.0 * np.array(
        [math.cos(0.4), math.sin(0.4)]))
    stat = np.einsum("ti,ij,tj->t", th[:, :2], Si, th[:, :2])
    lo, hi = cp(int(np.sum(stat > thr)), T)
    assert d0.probability > 0.02 and lo <= d0.probability <= hi


def test_mutation_conditional_block_instead_of_marginal_is_caught(monkeypatch):
    assert _detection_null_check()

    def conditional(V, rows):                  # inverse of the information block: ignores the neighbour's variance
        Vi = np.linalg.inv(V)
        return np.linalg.inv(Vi[np.ix_(list(rows), list(rows))])

    monkeypatch.setattr(E, "_line_covariance_block", conditional)
    # the null law is still chi^2 (mean zero) but the statistic is mis-scaled: check through Monte Carlo
    def check():
        T = 8000
        freqs = [FA, FA + F(1, 4) / N_D]
        X = my_design(N_D, 1, freqs)
        B = my_estimator(X, my_weights("hann", N_D))
        Sref = (B @ B.T)[:2, :2]
        d = E.detection_probability(N_D, 1, freqs, "hann", [0.2, 1.0], 0, alpha=0.01, n_tests=2)
        mu = np.array([0.2, 0.0])
        return abs(d.noncentrality / float(mu @ np.linalg.solve(Sref, mu)) - 1) < 1e-8 and T > 0
    assert caught(check)


# ---------------------------------------------------------------------------------------------- determinism
def test_round4_functions_deterministic():
    def snap():
        r = E.ar1_autocovariance(96, 0.5)
        return (E.wls_covariance_coloured(64, FS, FREQS3, "hann", r).tobytes(),
                E.segment_reference_law(32, FS, FREQS3, "hann", r, 3, 1).variance,
                E.augmented_residual_basis(64, FS, FREQS3, "hann").singular_values,
                E.phase_interval_coverage(2.0)[0], E.imhof_cdf([1.0, 2.0, -0.5, 0.7, -0.2], 0.3)[0])
    assert snap() == snap()
