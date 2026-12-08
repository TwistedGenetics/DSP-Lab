"""Tests of the round-5 additions to ``dsp_lab.reference.estimators`` (owner: M2.6; checkpoint 19 section 8): phase
intervals that are valid at every SNR (LIM-104): the calibrated arcsin interval and the conditional (von Mises)
interval; and the law of a local-probe noise scale for coloured noise (LIM-101; brute-force N x N second computation).

Every function has (C13): closed-form and boundary tests; a second, mathematically distinct computation written here
(``scipy.special.ive`` Fourier series and ``scipy.integrate.quad`` for the von Mises tail; a polar double integral
and the round-4 ``phase_interval_coverage`` machinery's law for the calibrated coverage; a Rice-density quadrature
with SciPy's von Mises law for the conditional coverage); mutation tests that monkeypatch the module's own helpers.

Deterministic: no random numbers, no seed (the Monte Carlo is the pre-registered experiment E5-P,
scripts/research/m2_6/round5_phase_coverage.py).

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_estimators_round5.py
"""
from __future__ import annotations

import math

import numpy as np
import pytest
import scipy.integrate
import scipy.special
import scipy.stats

from dsp_lab.reference import estimators as E

I2 = np.eye(2)
Z = scipy.stats.norm.ppf(0.975)


def caught(check) -> bool:
    """True when a check that passes for the correct code fails for the mutant."""
    try:
        return not check()
    except (AssertionError, ArithmeticError, ValueError):
        return True


# ------------------------------------------------------------------ von Mises tail
def vm_tail_series(h: float, kappa: float) -> float:
    """Second computation: P(|phi| <= h) = h/pi + (2/pi) sum_j (I_j(kappa)/I_0(kappa)) sin(j h)/j (Fourier series of
    the von Mises density, exponentially scaled Bessel functions)."""
    j = np.arange(1, int(20 * math.sqrt(kappa) + 60))
    ratio = scipy.special.ive(j, kappa) / scipy.special.ive(0, kappa)
    return 1.0 - (h / math.pi + (2.0 / math.pi) * float(np.sum(ratio * np.sin(j * h) / j)))


@pytest.mark.parametrize("h,kappa", [(0.5, 3.0), (1.0, 0.2), (3.0, 1.0), (0.1, 400.0), (0.3, 37.5), (0.01, 1e5),
                                      (0.002, 1e6), (2.5, 1e-3), (0.02, 9000.0)])
def test_von_mises_tail_equals_the_bessel_fourier_series(h, kappa):
    v, rec = E.von_mises_tail(h, kappa)
    assert rec.accepted and rec.smoothness_class == "analytic" and rec.successive_differences[-1] <= 1e-13
    assert v == pytest.approx(vm_tail_series(h, kappa), abs=5e-13)


def test_von_mises_tail_equals_direct_quadrature_and_closed_forms():
    for h, kappa in [(0.7, 2.0), (1.9, 0.5), (0.4, 20.0)]:
        num = scipy.integrate.quad(lambda p: math.exp(kappa * (math.cos(p) - 1.0)), h, math.pi, epsabs=1e-15)[0]
        den = scipy.integrate.quad(lambda p: math.exp(kappa * (math.cos(p) - 1.0)), 0.0, math.pi, epsabs=1e-15)[0]
        assert E.von_mises_tail(h, kappa)[0] == pytest.approx(num / den, abs=1e-12)
    assert E.von_mises_tail(1.0, 0.0)[0] == pytest.approx(1.0 - 1.0 / math.pi, abs=1e-15)      # uniform
    # large kappa: normal limit with variance 1/kappa (relative error O(1/kappa))
    assert E.von_mises_tail(Z / 1e4, 1e8)[0] == pytest.approx(0.05, rel=1e-6)


def test_von_mises_tail_boundaries_and_monotonicity():
    assert E.von_mises_tail(0.0, 5.0)[0] == 1.0 and E.von_mises_tail(-1.0, 5.0)[0] == 1.0
    assert E.von_mises_tail(math.pi, 5.0)[0] == 0.0 and E.von_mises_tail(4.0, 5.0)[0] == 0.0
    assert E.von_mises_tail(3.0, 1e4)[0] == 0.0                     # beyond the certified cut-off
    for bad in (-1.0, math.inf, math.nan):
        with pytest.raises(ValueError):
            E.von_mises_tail(0.5, bad)
    with pytest.raises(ValueError):
        E.von_mises_tail(math.nan, 1.0)
    # non-increasing in kappa at fixed h (the lemma the coverage proof uses) and in h at fixed kappa
    ks = np.concatenate(([0.0], np.geomspace(1e-3, 1e6, 60)))
    for h in (0.05, 0.5, 1.5, 3.0):
        t = np.array([E.von_mises_tail(h, k)[0] for k in ks])
        assert np.all(np.diff(t) <= 1e-15)
    hs = np.linspace(0.0, math.pi, 50)
    for k in (0.0, 0.3, 7.0, 500.0):
        t = np.array([E.von_mises_tail(h, k)[0] for h in hs])
        assert np.all(np.diff(t) <= 1e-15)


def test_von_mises_half_width_inverts_the_tail_on_the_conservative_side():
    for kappa in (0.01, 1.0, 30.0, 2e4):
        h = E._von_mises_half_width(kappa, 0.045)
        t = E.von_mises_tail(h, kappa)[0]
        assert t <= 0.045 and t == pytest.approx(0.045, abs=1e-12)


# ------------------------------------------------------------------ calibrated arcsin interval
def test_calibrated_quantile_solves_its_equation_and_is_bracketed():
    q = E.calibrated_phase_quantile(0.95)
    assert 2 * scipy.stats.norm.sf(q) + math.exp(-q * q / 2) == pytest.approx(0.1, abs=1e-15)
    assert q == pytest.approx(2.2668, abs=5e-5)
    assert Z < q < math.sqrt(-2 * math.log(0.05))                   # between arcsin (z) and the projected disk (R)
    assert E.calibrated_phase_quantile(0.99) > q > E.calibrated_phase_quantile(0.9)
    for bad in (0.0, 1.0, -0.1, 1.5):
        with pytest.raises(ValueError):
            E.calibrated_phase_quantile(bad)


def polar_coverage(rho: float, q: float) -> float:
    """Second computation: the polar double integral of the round-4 coverage definition,
    int r/(2 pi) int_{-h(r)}^{h(r)} exp(-(r^2 + rho^2 - 2 r rho cos psi)/2) dpsi dr, h = arcsin(q/r) (pi for r <= q)."""
    def inner(r):
        h = math.pi if r <= q else math.asin(q / r)
        return r / math.pi * scipy.integrate.quad(
            lambda p: math.exp(-0.5 * (r * r + rho * rho - 2 * r * rho * math.cos(p))), 0.0, h, epsabs=1e-13)[0]
    a = scipy.integrate.quad(inner, 0.0, q, epsabs=1e-12)[0]
    b = scipy.integrate.quad(inner, q, rho + 12.0, epsabs=1e-12, limit=200)[0]
    return a + b


@pytest.mark.parametrize("rho", [0.0, 0.7, 1.5, 3.0, 5.5])
def test_calibrated_coverage_equals_the_polar_double_integral(rho):
    q = E.calibrated_phase_quantile(0.95)
    v, rec = E.calibrated_phase_coverage(rho)
    assert rec.accepted
    assert v == pytest.approx(polar_coverage(rho, q), abs=2e-9)


def test_calibrated_coverage_is_level_at_zero_increases_and_has_the_stated_limit():
    q = E.calibrated_phase_quantile(0.95)
    grid = np.linspace(0.0, 12.0, 121)
    cov = np.array([E.calibrated_phase_coverage(r)[0] for r in grid])
    assert cov[0] == pytest.approx(0.95, abs=1e-13)
    assert np.all(np.diff(cov) >= -1e-14) and np.all(cov >= 0.95 - 1e-13)
    assert cov[-1] == pytest.approx(2 * scipy.stats.norm.cdf(q) - 1, abs=1e-12)
    assert cov[-1] == pytest.approx(0.97660, abs=5e-6)
    assert E.calibrated_phase_coverage(1.0, 0.99)[0] >= 0.99
    with pytest.raises(ValueError):
        E.calibrated_phase_coverage(-0.1)
    # the same law reproduces the round-4 arcsin coverage when q is replaced by z: 0.9017 at rho = 0
    assert 1 - (scipy.stats.norm.sf(Z) + 0.5 * math.exp(-Z * Z / 2)) == pytest.approx(
        E.phase_interval_coverage(0.0, 0.95, "arcsin")[0], abs=1e-9)


def test_calibrated_ci_values_boundaries_and_flags():
    q = E.calibrated_phase_quantile(0.95)
    ci = E.calibrated_phase_ci(3.0, 4.0, 0.25 * I2)                 # |c| = 5, s = 0.5: snr 10
    assert ci.method == "calibrated" and ci.valid and not ci.full_circle
    assert ci.estimate == pytest.approx(math.atan2(4.0, 3.0)) and ci.snr_hat == pytest.approx(10.0)
    assert ci.half_width == pytest.approx(math.asin(q / 10.0), rel=1e-15)
    assert (ci.lower, ci.upper) == (ci.estimate - ci.half_width, ci.estimate + ci.half_width)
    assert E.calibrated_phase_ci(q * 0.999, 0.0, I2).full_circle
    assert not E.calibrated_phase_ci(q * 1.001, 0.0, I2).full_circle
    assert E.calibrated_phase_ci(0.0, 0.0, I2).half_width == math.pi
    arc = E.phase_ci(8.0, 0.0, I2, method="arcsin").half_width
    prj = E.phase_ci(8.0, 0.0, I2, method="projected").half_width
    assert arc < E.calibrated_phase_ci(8.0, 0.0, I2).half_width < prj
    bad = E.calibrated_phase_ci(8.0, 0.0, np.diag([1.0, 1.1]))
    assert not bad.valid and "anisotropy" in bad.reason
    assert bad.snr_hat == pytest.approx(8.0 / math.sqrt(1.1))       # largest eigenvalue
    for args in ((1.0, 1.0, np.eye(3)), (1.0, 1.0, np.diag([1.0, -1.0]))):
        with pytest.raises(ValueError):
            E.calibrated_phase_ci(*args)
    with pytest.raises(ValueError):
        E.calibrated_phase_ci(1.0, 1.0, I2, level=1.0)


# ------------------------------------------------------------------ conditional interval
def test_snr_lower_bound_is_the_rice_inversion():
    a = 0.005
    r0 = math.sqrt(-2 * math.log(a))                                # Rayleigh quantile: F(r0; 0) = 1 - a
    assert E._snr_lower_bound(r0 * 0.999, a) == 0.0
    lo = E._snr_lower_bound(r0 * 1.001, a)
    assert 0.0 < lo < 0.3
    for r in (4.0, 7.0, 15.0):
        rl = E._snr_lower_bound(r, a)
        assert scipy.stats.rice.cdf(r, rl) == pytest.approx(1 - a, abs=1e-10)     # SciPy's Rice law
        assert rl < r and rl == pytest.approx(r - scipy.stats.norm.ppf(1 - a), abs=0.25)


def test_conditional_ci_values_boundaries_and_flags():
    ci = E.conditional_phase_ci(0.0, 6.0, I2)
    assert ci.method == "conditional" and ci.valid and not ci.full_circle
    assert ci.estimate == pytest.approx(math.pi / 2) and ci.snr_hat == pytest.approx(6.0)
    assert ci.alpha_snr == pytest.approx(0.005) and ci.alpha_phase == pytest.approx(0.045)
    assert ci.kappa == pytest.approx(6.0 * ci.snr_lower_bound)
    assert 2 * scipy.stats.vonmises.sf(ci.half_width, ci.kappa) == pytest.approx(0.045, abs=1e-9)
    # scale invariance: (a, b, C) -> (k a, k b, k^2 C)
    ci2 = E.conditional_phase_ci(0.0, 6.0e-3, 1e-6 * I2)
    assert ci2.half_width == pytest.approx(ci.half_width, rel=1e-9)
    r0 = math.sqrt(-2 * math.log(0.005))
    assert E.conditional_phase_ci(r0 * 0.999, 0.0, I2).full_circle
    just = E.conditional_phase_ci(r0 * (1 + 1e-7), 0.0, I2)       # rho_L grows like sqrt(r - r0) after the exit
    assert not just.full_circle and just.half_width == pytest.approx(math.pi * (1 - 0.045), abs=0.01)
    assert E.conditional_phase_ci(0.0, 0.0, I2).full_circle
    # high SNR: the normal limit z_{1 - alpha_phase/2} / sqrt(r rho_L)
    hi = E.conditional_phase_ci(300.0, 0.0, I2)
    assert hi.half_width == pytest.approx(scipy.stats.norm.ppf(1 - 0.0225) / math.sqrt(hi.kappa), rel=1e-4)
    assert hi.half_width > Z / 300.0
    # a larger share for the SNR bound leaves the circle earlier
    assert not E.conditional_phase_ci(3.0, 0.0, I2, snr_fraction=0.5).full_circle
    assert E.conditional_phase_ci(3.0, 0.0, I2).full_circle
    bad = E.conditional_phase_ci(8.0, 0.0, np.diag([1.0, 1.1]))
    assert not bad.valid and "anisotropy" in bad.reason
    for kw in ({"level": 0.0}, {"level": 1.0}, {"snr_fraction": 0.0}, {"snr_fraction": 1.0}):
        with pytest.raises(ValueError):
            E.conditional_phase_ci(1.0, 1.0, I2, **kw)
    with pytest.raises(ValueError):
        E.conditional_phase_ci(1.0, 1.0, np.zeros((2, 2)))


_GL_V, _GL_W = np.polynomial.legendre.leggauss(40)


def conditional_coverage(rho: float, a_snr: float = 0.005, a_ph: float = 0.045) -> float:
    """Second computation of the coverage: P(r <= r0) + int_{r0}^{r_max} f_Rice(r; rho) P(|phi| <= h(r) | kappa = r rho)
    dr with r = r0 + v^2 (h is smooth in v), 40 Gauss-Legendre nodes; Rice density and von Mises law from SciPy;
    h(r) from the module. r_max = max(rho, r0) + 9 (omitted mass < 1e-17)."""
    r0 = math.sqrt(-2 * math.log(a_snr))
    vmax = math.sqrt(max(rho, r0) + 9.0 - r0)
    v = 0.5 * vmax * (_GL_V + 1.0)
    w = 0.5 * vmax * _GL_W
    total = float(scipy.stats.rice.cdf(r0, rho))
    for vi, wi in zip(v, w):
        r = r0 + vi * vi
        h = E._conditional_half_width(r, a_snr, a_ph)[0]
        dens = r * math.exp(-0.5 * (r - rho) ** 2) * scipy.special.i0e(r * rho)
        inside = 1.0 - 2.0 * scipy.stats.vonmises.sf(h, r * rho) if rho > 0 else h / math.pi
        total += wi * 2.0 * vi * dens * inside
    return total


def test_conditional_coverage_is_at_least_the_level():
    cov = {rho: conditional_coverage(rho) for rho in (0.5, 4.0, 12.0)}
    assert all(0.95 <= c <= 1.0 for c in cov.values()), cov
    assert cov[0.5] > 0.99                                          # mostly the whole circle
    assert cov[12.0] < cov[4.0] < cov[0.5]                          # decreasing towards 1 - alpha_phase = 0.955
    assert cov[12.0] > 0.955


# ------------------------------------------------------------------ mutations
def test_mutation_plug_in_snr_instead_of_the_lower_bound_is_caught(monkeypatch):
    """The plug-in rho_L = r is NOT exposed by the coverage at rho = 4 (the whole circle below 3.255 hides it), so
    the check is the defining equation F(r; rho_L) = 1 - alpha_snr of the returned bound."""
    def check():
        ci = E.conditional_phase_ci(0.0, 6.0, I2)
        return abs(scipy.stats.rice.cdf(6.0, ci.snr_lower_bound) - 0.995) < 1e-9
    assert check()
    monkeypatch.setattr(E, "_snr_lower_bound", lambda r, a: r if r > math.sqrt(-2 * math.log(a)) else 0.0)
    assert caught(check)


def test_mutation_von_mises_tail_for_twice_the_concentration_is_caught(monkeypatch):
    def check():
        ci = E.conditional_phase_ci(0.0, 6.0, I2)
        return abs(2 * scipy.stats.vonmises.sf(ci.half_width, ci.kappa) - 0.045) < 1e-9
    assert check()
    orig = E._von_mises_integrals
    monkeypatch.setattr(E, "_von_mises_integrals", lambda h, k, n: orig(h, 2.0 * k, n))
    assert caught(check)
    assert caught(lambda: abs(E.von_mises_tail(0.5, 3.0)[0] - vm_tail_series(0.5, 3.0)) < 5e-13)


def test_mutation_uncalibrated_quantile_is_caught(monkeypatch):
    def check():
        return E.calibrated_phase_coverage(0.0)[0] >= 0.95 - 1e-12 and \
            abs(E.calibrated_phase_coverage(1.5)[0] - polar_coverage(1.5, E.calibrated_phase_quantile(0.95))) < 2e-9
    assert check()
    monkeypatch.setattr(E, "_calibration_defect", lambda q, alpha: math.erfc(q / math.sqrt(2.0)) - alpha)   # q = z
    assert E.calibrated_phase_quantile(0.95) == pytest.approx(Z, abs=1e-12)
    assert caught(check)                                           # coverage 0.9017 at rho = 0


# ------------------------------------------------------------------ local-probe noise scale (coloured noise)
from fractions import Fraction as F  # noqa: E402

import scipy.linalg  # noqa: E402

N_LP = 256
LINE = [F(3423, 100) / N_LP]                                        # 34.23 bins, fs = 1
PROBES = [(F(3423, 100) + s * (4 + 3 * i)) / N_LP for i in range(8) for s in (1, -1)]


def brute_probe_moments(n, freqs, probes, wname, r):
    """Second computation: N x N matrices. B from a design matrix and weights formed here; C = toeplitz(r);
    g = e'Qe with Q = B_P' A B_P; E g = tr(QC), Var g = 2 tr(QCQC); the true line covariance B_L C B_L'."""
    X = E.design_matrix(n, 1, list(freqs) + list(probes))
    w = np.sin(np.pi * (np.arange(n) + 0.5) / n) ** 2 if wname == "hann" else np.ones(n)
    B = np.linalg.solve(X.T @ (w[:, None] * X), X.T * w[None, :])
    C = scipy.linalg.toeplitz(r)
    G = B @ B.T
    A = np.zeros_like(G)
    J = len(probes)
    for j in range(J):
        idx = [2 * len(freqs) + 2 * j, 2 * len(freqs) + 2 * j + 1]
        A[np.ix_(idx, idx)] = np.linalg.inv(G[np.ix_(idx, idx)]) / (2 * J)
    QC = B.T @ A @ B @ C
    mean, var = float(np.trace(QC)), 2 * float(np.trace(QC @ QC))
    SL = (B @ C @ B.T)[:2, :2]
    ev = np.sort(np.linalg.eigvals(np.linalg.solve(mean * G[:2, :2], SL)).real)
    return mean, var, ev


@pytest.mark.parametrize("phi", [0.0, 0.5, 0.9, -0.5])
def test_local_probe_law_equals_brute_force(phi):
    r = E.ar1_autocovariance(N_LP, phi)
    law = E.local_probe_law(N_LP, 1, LINE, "hann", 0, PROBES, r)
    mean, var, ev = brute_probe_moments(N_LP, LINE, PROBES, "hann", r)
    assert law.mean == pytest.approx(mean, rel=1e-10) and law.variance == pytest.approx(var, rel=1e-10)
    assert law.satterthwaite_dof == pytest.approx(2 * mean * mean / var, rel=1e-10)
    assert (law.covariance_ratio_min, law.covariance_ratio_max) == pytest.approx(tuple(ev), rel=1e-9)
    assert law.k == 2 and law.n_probes == 16 and law.nominal_dof == 32


def test_local_probe_law_white_noise_is_unbiased_with_design_dof():
    s2 = 0.37
    r = np.zeros(N_LP)
    r[0] = s2
    law = E.local_probe_law(N_LP, 1, LINE, "hann", 0, PROBES, r)
    assert law.mean == pytest.approx(s2, rel=1e-12)
    assert law.covariance_ratio_min == pytest.approx(1.0, abs=1e-10)
    assert law.covariance_ratio_max == pytest.approx(1.0, abs=1e-10)
    assert law.satterthwaite_dof == pytest.approx(law.design_dof, rel=1e-10)
    assert 31.99 < law.design_dof <= 32.0 + 1e-9                    # hann, probes 3 bins apart: independent
    assert law.line_probe_correlation < 1e-4
    # rectangular weights, on-bin line and probes: orthogonal regressors, dof exactly 2J and zero correlation
    rect = E.local_probe_law(64, 64, [10], "rectangular", 0, [12, 8, 14, 6], np.r_[1.0, np.zeros(63)])
    assert rect.design_dof == pytest.approx(8.0, rel=1e-12) and rect.line_probe_correlation < 1e-12
    # probes one bin apart with hann are correlated: the dof fall below 2J
    close = E.local_probe_law(N_LP, 1, LINE, "hann", 0, [(F(3423, 100) + d) / N_LP for d in (4, 5, 6, 7)], r)
    assert close.design_dof < 0.8 * close.nominal_dof


def test_local_probe_law_quantifies_the_flat_psd_error():
    """AR(1) 0.9, N = 256, line at 34 bins: the PSD is convex over the +-25-bin span, the probe mean exceeds the PSD
    at the line and the reported covariance is too LARGE (ratio 0.431): the procedure must detect this and withhold."""
    law = E.local_probe_law(N_LP, 1, LINE, "hann", 0, PROBES, E.ar1_autocovariance(N_LP, 0.9))
    assert law.covariance_ratio_max == pytest.approx(0.431, abs=1e-3)
    assert law.satterthwaite_dof < 0.5 * law.design_dof             # unequal probe variances cost dof
    n = 4096                                                        # same line in bins, 16 times finer in frequency
    line = [F(3423, 100) / n]
    probes = [(F(3423, 100) + s * (4 + 3 * i)) / n for i in range(8) for s in (1, -1)]
    fine = E.local_probe_law(n, 1, line, "hann", 0, probes, E.ar1_autocovariance(n, 0.9))
    assert abs(fine.covariance_ratio_max - 1.0) < 0.02 and fine.satterthwaite_dof > 30.0


def test_local_probe_law_boundaries():
    r = E.ar1_autocovariance(N_LP, 0.3)
    with pytest.raises(ValueError):
        E.local_probe_law(N_LP, 1, LINE, "hann", 0, [], r)
    with pytest.raises(ValueError):
        E.local_probe_law(N_LP, 1, LINE, "hann", 0, [0], r)                     # DC probe
    with pytest.raises(ValueError):
        E.local_probe_law(N_LP, 1, LINE, "hann", 1, PROBES, r)                  # a probe is not a line
    with pytest.raises(ValueError):
        E.local_probe_law(N_LP, 1, LINE, "hann", 0, [LINE[0]], r)               # duplicate frequency


def test_mutation_probe_form_without_the_white_structure_is_caught(monkeypatch):
    def check():
        r = np.r_[0.37, np.zeros(N_LP - 1)]
        return abs(E.local_probe_law(N_LP, 1, LINE, "hann", 0, PROBES, r).mean - 0.37) < 1e-10
    assert check()

    def mutant(G, probes):                                         # identity instead of G_jj^-1
        A = np.zeros_like(G)
        for idx in probes:
            A[np.ix_(idx, idx)] = np.eye(2) / (2.0 * len(probes))
        return A
    monkeypatch.setattr(E, "_probe_form", mutant)
    assert caught(check)


def test_mutation_white_covariance_in_place_of_the_coloured_one_is_caught(monkeypatch):
    def check():
        r = E.ar1_autocovariance(N_LP, 0.9)
        law = E.local_probe_law(N_LP, 1, LINE, "hann", 0, PROBES, r)
        return abs(law.mean - brute_probe_moments(N_LP, LINE, PROBES, "hann", r)[0]) < 1e-9 * law.mean
    assert check()
    monkeypatch.setattr(E, "_lagged_apply", lambda r, Y, shift: r[0] * Y)
    assert caught(check)


def test_round5_public_items_are_exported_and_documented():
    for name in ("von_mises_tail", "conditional_phase_ci", "ConditionalPhaseInterval", "calibrated_phase_quantile",
                 "calibrated_phase_coverage", "calibrated_phase_ci", "PHASE_CONDITIONAL_SNR_FRACTION", "LocalProbeLaw",
                 "local_probe_law"):
        assert name in E.__all__
        obj = getattr(E, name)
        if callable(obj):
            assert all(wd in (obj.__doc__ or "") for wd in ("Units", "Convention", "Exactness")), name
    assert E.PHASE_CONDITIONAL_SNR_FRACTION == 0.1
