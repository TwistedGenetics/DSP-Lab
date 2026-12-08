"""Tests of the round-6 additions to ``dsp_lab.reference.estimators`` (owner: M2.6): procedure LP (local probes;
plan M2.6 sections 5.5 and 6.1) as a reference function with its design-level withhold rule, and the AR(2) noise
model of its validation experiment E6-LP.

Second computations (C13): a brute-force weighted least-squares fit written here from ``numpy.cos``/``numpy.sin``
and ``numpy.linalg.lstsq`` with SciPy's t and F quantiles; the AR(2) autocovariance from a numerical inverse
Fourier integral of the PSD and from the Yule-Walker equations; the withhold formula with ``scipy.stats.t``.
Boundary tests of the layout and of every withhold rule; mutation tests that monkeypatch the module's own helpers.

Deterministic: no random numbers, no seed (the Monte Carlo is the pre-registered experiment E6-LP,
scripts/research/m2_6/round6_local_probe_validation.py).

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_estimators_round6.py
"""
from __future__ import annotations

import math
from fractions import Fraction as F

import numpy as np
import pytest
import scipy.integrate
import scipy.stats

from dsp_lab.reference import distributions as D
from dsp_lab.reference import estimators as E

FA = F(13713, 102400)
A1, A2 = 1.9 * math.cos(0.4 * math.pi), -0.9025


def caught(check) -> bool:
    """True when a check that passes for the correct code fails for the mutant."""
    try:
        return not check()
    except (AssertionError, ArithmeticError, ValueError):
        return True


# ------------------------------------------------------------------ AR(2)
def ar2_ok() -> bool:
    n = 1 << 16
    nu = np.arange(n) / n
    r = E.ar2_autocovariance(40, A1, A2, 1.7)
    num = np.fft.ifft(E.ar2_psd(nu, A1, A2, 1.7)).real[:40]         # periodic rectangle rule: spectrally accurate
    yw = abs(r[0] - (A1 * r[1] + A2 * r[2] + 1.7)) < 1e-10 * r[0]   # Yule-Walker at lag 0
    return bool(np.max(np.abs(r - num)) < 1e-9 * r[0]) and yw


def test_ar2_autocovariance_equals_the_fourier_integral_of_its_psd_and_ar1():
    assert ar2_ok()
    assert np.allclose(E.ar2_autocovariance(30, 0.6, 0.0), E.ar1_autocovariance(30, 0.6), rtol=1e-13)
    assert np.allclose(E.ar2_psd([0.0, 0.1, 0.5], 0.6, 0.0), E.ar1_psd([0.0, 0.1, 0.5], 0.6), rtol=1e-13)
    peak = np.argmax(E.ar2_psd(np.arange(5000) / 10000, A1, A2)) / 10000
    assert abs(peak - 0.2) < 2e-3                                   # the resonance of the E6-LP model
    assert E.ar2_autocovariance(1, A1, A2).shape == (1,)
    for bad in ((1.2, -0.1, 1.0), (0.0, 1.0, 1.0), (0.5, 0.2, 0.0), (-1.2, -0.1, 1.0)):
        with pytest.raises(ValueError):
            E.ar2_autocovariance(8, *bad)


def test_mutation_ar2_lag_one_without_the_feedback_term_is_caught(monkeypatch):
    orig = E.ar2_autocovariance

    def mutant(n_lags, a1, a2, innovation_variance=1.0):
        r = orig(n_lags, a1, a2, innovation_variance).copy()
        if r.size > 1:
            r[1:] = orig(n_lags, a1, 0.0, innovation_variance)[1:] * r[0] / orig(1, a1, 0.0, innovation_variance)[0]
        return r
    monkeypatch.setattr(E, "ar2_autocovariance", mutant)
    assert caught(ar2_ok)


# ------------------------------------------------------------------ layout
def test_probe_layout_values_and_boundaries():
    pairs = E.local_probe_frequencies(256, 1, [FA], 0)
    b0 = FA * 256
    assert len(pairs) == 8
    assert [(u * 256 - b0, b0 - lo * 256) for u, lo in pairs] == [(4 + 3 * i, 4 + 3 * i) for i in range(8)]
    # fs scaling: Hz
    assert E.local_probe_frequencies(256, 48000, [FA * 48000], 0)[0] == (pairs[0][0] * 48000, pairs[0][1] * 48000)
    # lower edge: offset o is kept iff b0 - o >= 4
    assert len(E.local_probe_frequencies(256, 1, [F(837, 25600)], 0)) == 1        # 8.37 bins: only offset 4
    assert len(E.local_probe_frequencies(256, 1, [F(8, 256)], 0)) == 1            # exactly 8 bins: 8 - 4 = 4 is kept
    assert len(E.local_probe_frequencies(256, 1, [F(11, 256)], 0)) == 2           # 11 bins: 4 and 7 (11 - 7 = 4)
    # upper edge: 128 - 4 = 124; line at 100 bins keeps offsets up to 22 (i = 0 .. 6)
    assert len(E.local_probe_frequencies(256, 1, [F(100, 256)], 0)) == 7
    # another modelled line 10.5 bins above: the pairs at offsets 7, 10 and 13 have their upper member 3.5, 0.5 and
    # 2.5 bins from it and are dropped whole; 4 (6.5 bins away) and 16 (5.5 bins) are kept
    other = FA + F(21, 2 * 256)
    kept = [u * 256 - b0 for u, _ in E.local_probe_frequencies(256, 1, [FA, other], 0)]
    assert kept == [4, 16, 19, 22, 25]
    with pytest.raises(ValueError):
        E.local_probe_frequencies(256, 1, [FA], 1)
    with pytest.raises(ValueError):
        E.local_probe_frequencies(256, 1, [FA], 0, step_bins=0)


def design_matches_scipy() -> bool:
    d = E.local_probe_design(256, 1, [FA], "hann", 0)
    a = E.LP_COLOUR_ALPHA
    want = [scipy.stats.t.isf(0.025, d.design_dof), scipy.stats.f.ppf(a / 2, 16, 16), scipy.stats.f.isf(a / 2, 16, 16),
            scipy.stats.f.isf(a / 16, 2, 30)]
    got = [d.t_critical, d.slope_bounds[0], d.slope_bounds[1], d.contamination_bound]
    return all(abs(g / w - 1) < 1e-9 for g, w in zip(got, want)) and d.curvature_bounds == d.slope_bounds


def test_design_dof_critical_values_and_structural_withholds():
    d = E.local_probe_design(256, 1, [FA], "hann", 0)
    assert d.status == "computable" and d.reasons == () and d.nominal_dof == 32
    assert d.design_dof == pytest.approx(32.0, abs=1e-6) and d.line_probe_correlation < 1e-4
    assert design_matches_scipy()
    six = E.local_probe_design(256, 1, [F(105, 256)], "hann", 0)                # 6 pairs: inner 3, outer 3
    assert len(six.pairs) == 6 and six.curvature_inner_pairs == 3 and six.nominal_dof == 24
    five = E.local_probe_design(256, 1, [F(20, 256)], "hann", 0)                # 5 pairs: inner 2, outer 3
    assert len(five.pairs) == 5 and five.curvature_inner_pairs == 2
    assert five.curvature_bounds[1] == pytest.approx(scipy.stats.f.isf(0.0005, 8, 12), rel=1e-9)
    few = E.local_probe_design(256, 1, [F(837, 25600)], "hann", 0)
    assert few.status == "withheld" and few.estimator is None and "fewer than 4" in few.reasons[0]
    with pytest.raises(ValueError):
        E.local_probe_estimate(np.zeros(256), few)
    assert E.local_probe_declared_check(few, E.ar1_autocovariance(256, 0.0)).withhold
    rect = E.local_probe_design(256, 1, [FA], "rectangular", 0)
    assert rect.status == "withheld" and any("rectangular" in r for r in rect.reasons)
    short = E.local_probe_design(70, 1, [F(179, 700), F(8, 700), F(3495, 7000)], "hann", 0)   # 70 - 22 = 48 < 50
    assert short.status == "withheld" and any("N - 2p'" in r for r in short.reasons)
    with pytest.raises(ValueError):
        E.local_probe_design(256, 1, [0], "hann", 0)                            # DC: not an interior line
    with pytest.raises(ValueError):
        E.local_probe_design(256, 1, [FA], "hann", 0, level=1.0)


# ------------------------------------------------------------------ estimate
def record(n: int, design, line_amp: float = 0.0, probe_amp=None, phase: float = 0.7) -> np.ndarray:
    """Deterministic record: the line plus one sinusoid per probe (amplitude list in probe order, golden-ratio
    phases)."""
    t = np.arange(n)
    x = line_amp * np.cos(2 * math.pi * float(FA) * t + phase)
    probes = [f for pair in design.pairs for f in pair]
    amps = probe_amp if probe_amp is not None else [1.0] * len(probes)
    for j, (f, a) in enumerate(zip(probes, amps)):
        x = x + a * np.cos(2 * math.pi * float(f) * t + 2.399963 * j)
    return x


def brute_force(x: np.ndarray, design, n: int):
    """The LP numbers from an explicit weighted least-squares fit (no reference code except the weights)."""
    t = np.arange(n)
    w = E.weights("hann", n)
    freqs = [float(FA)] + [float(f) for pair in design.pairs for f in pair]
    X = np.column_stack([c for f in freqs for c in (np.cos(2 * math.pi * f * t), -np.sin(2 * math.pi * f * t))])
    Bm = np.linalg.solve(X.T @ (w[:, None] * X), X.T * w)
    theta, G = Bm @ x, Bm @ Bm.T
    J = len(freqs) - 1
    q = [theta[2 * j:2 * j + 2] @ np.linalg.solve(G[2 * j:2 * j + 2, 2 * j:2 * j + 2], theta[2 * j:2 * j + 2])
         for j in range(1, J + 1)]
    g = sum(q) / (2 * J)
    ab = theta[:2]
    amp = math.hypot(*ab)
    d = ab / amp
    hw = scipy.stats.t.isf(0.025, 2 * J) * math.sqrt(g * d @ G[:2, :2] @ d)
    return ab, g, hw, sum(q[0::2]) / sum(q[1::2]), q


def estimate_matches_brute_force() -> bool:
    d = E.local_probe_design(256, 1, [FA], "hann", 0)
    x = record(256, d, line_amp=30.0)
    r = E.local_probe_estimate(x, d)
    ab, g, hw, slope, q = brute_force(x, d, 256)
    return (abs(r.a - ab[0]) < 1e-9 and abs(r.b - ab[1]) < 1e-9 and abs(r.noise_scale / g - 1) < 1e-8
            and abs(r.amplitude_half_width / hw - 1) < 1e-6 and abs(r.slope_ratio / slope - 1) < 1e-8)


def test_estimate_equals_the_brute_force_fit_and_recovers_the_line():
    assert estimate_matches_brute_force()
    d = E.local_probe_design(256, 1, [FA], "hann", 0)
    x = record(256, d, line_amp=30.0)
    r = E.local_probe_estimate(x, d)
    # the probes are regressors: the line and each probe sinusoid are recovered exactly, q_j = amplitude^2/G-scale
    assert r.amplitude == pytest.approx(30.0, abs=1e-9) and math.atan2(r.b, r.a) == pytest.approx(0.7, abs=1e-10)
    assert r.status == "approximate" and r.reasons == () and r.dof == d.design_dof
    assert not (r.slope_rejects or r.curvature_rejects or r.contamination_rejects)
    assert r.amplitude_low == pytest.approx(r.amplitude - r.amplitude_half_width)
    assert np.allclose(r.covariance, r.noise_scale * d.g_line)
    assert r.detection_f == pytest.approx(np.array([r.a, r.b]) @ np.linalg.solve(r.covariance, [r.a, r.b]) / 2)
    r2 = E.local_probe_estimate(3.0 * x, d)                                    # scale equivariance
    assert r2.noise_scale == pytest.approx(9.0 * r.noise_scale, rel=1e-12)
    assert r2.amplitude_half_width == pytest.approx(3.0 * r.amplitude_half_width, rel=1e-12)
    assert r2.slope_ratio == pytest.approx(r.slope_ratio, rel=1e-10)
    for bad in (np.zeros(255), np.full(256, np.nan)):
        with pytest.raises(ValueError):
            E.local_probe_estimate(bad, d)


def test_each_record_test_withholds_on_its_own_condition_and_at_its_boundary():
    d = E.local_probe_design(256, 1, [FA], "hann", 0)
    # slope: upper probes (even positions) louder. q is proportional to amplitude^2, so the ratio is s^2.
    edge = math.sqrt(d.slope_bounds[1])
    for s, rejects in ((0.98 * edge, False), (1.02 * edge, True)):
        r = E.local_probe_estimate(record(256, d, probe_amp=[s, 1.0] * 8), d)
        assert r.slope_ratio == pytest.approx(s * s, rel=1e-3) and r.slope_rejects is rejects
        assert (r.status == "withheld") is rejects
    low = E.local_probe_estimate(record(256, d, probe_amp=[1.0, 1.05 * edge] * 8), d)
    assert low.slope_rejects and low.slope_ratio < d.slope_bounds[0] and not low.curvature_rejects
    # curvature: the inner four pairs louder; the slope ratio stays 1
    r = E.local_probe_estimate(record(256, d, probe_amp=[1.05 * edge] * 8 + [1.0] * 8), d)
    assert r.curvature_rejects and not r.slope_rejects and "curvature" in " ".join(r.reasons)
    # contamination: one probe holds a line. Its q is a^2 against the rest at 1: ratio a^2 (2J - 2)/(2 (J - 1)) = a^2
    a = math.sqrt(d.contamination_bound)
    for s, rejects in ((0.98 * a, False), (1.02 * a, True)):
        amps = [1.0] * 16
        amps[5] = s
        r = E.local_probe_estimate(record(256, d, probe_amp=amps), d)
        assert r.contamination_ratio == pytest.approx(s * s, rel=2e-3) and r.contamination_rejects is rejects
    assert r.status == "withheld" and any("contamination" in t for t in r.reasons)
    silent = E.local_probe_estimate(record(256, d, line_amp=1.0, probe_amp=[0.0] * 16), d)   # noiseless record
    assert silent.amplitude == pytest.approx(1.0, abs=1e-9) and silent.noise_scale < 1e-20


# ------------------------------------------------------------------ withhold rule
def rule_matches_scipy() -> bool:
    ok = abs(E.local_probe_predicted_coverage(1.0, 32.0, 32.0) - 0.95) < 1e-12
    for kappa, ns, nd in ((0.43, 12.9, 32.0), (1.011, 31.1, 32.0), (0.875, 26.4, 32.0), (1.3, 16.0, 24.0)):
        want = 1 - 2 * scipy.stats.t.sf(scipy.stats.t.isf(0.025, nd) / math.sqrt(kappa), ns)
        ok = ok and abs(E.local_probe_predicted_coverage(kappa, ns, nd) - want) < 1e-10
    return ok


def test_predicted_coverage_formula_and_monotonicity():
    assert rule_matches_scipy()
    c = [E.local_probe_predicted_coverage(k, 32.0, 32.0) for k in (0.5, 0.9, 1.0, 1.1, 2.0)]
    assert all(a > b for a, b in zip(c, c[1:]))                 # more true variance than reported: less coverage
    assert E.local_probe_predicted_coverage(1.0, 12.0, 32.0) < 0.95     # fewer true dof than assumed: under-covers
    # the tolerance +-0.005 in terms of the ratio at nu = 32: allowed for about 0.955 .. 1.045
    assert E.local_probe_predicted_coverage(0.96, 32.0, 32.0) < 0.955 < E.local_probe_predicted_coverage(0.95, 32, 32)
    assert E.local_probe_predicted_coverage(1.05, 32.0, 32.0) < 0.945 < E.local_probe_predicted_coverage(1.04, 32, 32)
    for bad in ((0.0, 32, 32, 0.95), (1.0, 0, 32, 0.95), (1.0, 32, 32, 1.0)):
        with pytest.raises(ValueError):
            E.local_probe_predicted_coverage(*bad)


def declared_check_ok() -> bool:
    d = E.local_probe_design(256, 1, [FA], "hann", 0)
    white = E.local_probe_declared_check(d, E.ar1_autocovariance(256, 0.0))
    steep = E.local_probe_declared_check(d, E.ar1_autocovariance(256, 0.9))
    return (not white.withhold and abs(white.coverage_at_ratio_min - 0.95) < 1e-8
            and steep.withhold and steep.law.covariance_ratio_max < 0.6 and steep.coverage_at_ratio_max > 0.99
            and any("predicted coverage" in r for r in steep.reasons))


def test_declared_check_allows_white_noise_and_withholds_a_steep_psd():
    assert declared_check_ok()
    d = E.local_probe_design(256, 1, [FA], "hann", 0)
    chk = E.local_probe_declared_check(d, E.ar1_autocovariance(256, 0.9))
    law = E.local_probe_law(256, 1, [FA], "hann", 0, [f for p in d.pairs for f in p], E.ar1_autocovariance(256, 0.9))
    assert chk.law == law                                        # the check uses the exact law of the joint design
    long = E.local_probe_design(4096, 1, [FA], "hann", 0)        # the same colour on a longer record is allowed
    assert not E.local_probe_declared_check(long, E.ar1_autocovariance(4096, 0.5)).withhold


# ------------------------------------------------------------------ mutations
def test_mutation_noise_scale_normalised_by_j_instead_of_2j_is_caught(monkeypatch):
    assert estimate_matches_brute_force()
    orig = E._probe_quadratics
    monkeypatch.setattr(E, "_probe_quadratics", lambda theta, design: 2.0 * orig(theta, design))
    assert caught(estimate_matches_brute_force)


def test_mutation_normal_quantile_in_place_of_t_is_caught(monkeypatch):
    assert design_matches_scipy() and estimate_matches_brute_force()
    monkeypatch.setattr(E, "t_isf", lambda q, nu: scipy.stats.norm.isf(q))
    assert caught(design_matches_scipy) and caught(estimate_matches_brute_force)


def test_mutation_inverted_calibration_ratio_is_caught(monkeypatch):
    assert rule_matches_scipy() and declared_check_ok()
    orig = E.local_probe_predicted_coverage
    monkeypatch.setattr(E, "local_probe_predicted_coverage", lambda k, ns, nd, level=0.95: orig(1.0 / k, ns, nd, level))
    assert caught(rule_matches_scipy) and caught(declared_check_ok)


def test_mutation_probes_inside_the_guard_are_caught(monkeypatch):
    """A layout that starts 1 bin from the line: the white-noise line-probe correlation is no longer negligible and
    the design withholds by its own rule (the check is the status, not a number tuned to the mutant)."""
    def check():
        d = E.local_probe_design(256, 1, [FA], "hann", 0)
        return d.status == "computable" and d.line_probe_correlation < 1e-3 and abs(d.design_dof - 32) < 1e-3
    assert check()
    monkeypatch.setattr(E, "LP_GUARD_BINS", 1)
    orig = E.local_probe_frequencies
    monkeypatch.setattr(E, "local_probe_frequencies",
                        lambda n, fs, freqs, line, **kw: orig(n, fs, freqs, line, **{**kw, "guard_bins": 1,
                                                                                    "step_bins": 1}))
    assert caught(check)


def test_round6_public_items_are_exported_and_documented():
    for name in ("ar2_autocovariance", "ar2_psd", "local_probe_frequencies", "LocalProbeDesign", "local_probe_design",
                 "LocalProbeResult", "local_probe_estimate", "local_probe_predicted_coverage",
                 "LocalProbeDeclaredCheck", "local_probe_declared_check"):
        assert name in E.__all__
        doc = getattr(E, name).__doc__
        assert doc and "Units:" in doc and "Convention:" in doc and "Exactness:" in doc, name
    assert (E.LP_GUARD_BINS, E.LP_STEP_BINS, E.LP_MAX_PAIRS, E.LP_MIN_PAIRS, E.LP_EDGE_BINS) == (4, 3, 8, 4, 4)
    assert E.LP_COLOUR_ALPHA == 0.001 and E.LP_COVERAGE_TOLERANCE == 0.005


# ------------------------------------------------------------------ calibrated arcsin, estimated scale (CQ-28)
NU_GRID = (1.0, 2.0, 3.7, 4.0, 8.0, 16.0, 32.0, 50.0, 200.0)


def quantile_solves_its_equation() -> bool:
    for nu in NU_GRID:
        for level in (0.9, 0.95, 0.99):
            q = E.calibrated_phase_quantile_estimated_scale(nu, level)
            lhs = 2 * scipy.stats.t.sf(q, nu) + (1 + q * q / nu) ** (-nu / 2)       # SciPy t: a distinct computation
            if abs(lhs - 2 * (1 - level)) > 2e-11:
                return False
    return True


def test_estimated_scale_quantile_equation_limit_and_monotonicity():
    assert quantile_solves_its_equation()
    q = [E.calibrated_phase_quantile_estimated_scale(nu) for nu in NU_GRID]
    assert all(a > b for a, b in zip(q, q[1:])) and q[-1] > E.calibrated_phase_quantile()
    assert q[3] == pytest.approx(3.3231, abs=5e-5) and q[5] == pytest.approx(2.4732, abs=5e-5)
    assert q[6] == pytest.approx(2.3661, abs=5e-5)
    assert E.calibrated_phase_quantile_estimated_scale(1e7) == pytest.approx(E.calibrated_phase_quantile(), abs=1e-6)
    # conservative side of the bisection: the defect at the returned value is <= 0
    assert E._calibration_defect_t(E.calibrated_phase_quantile_estimated_scale(16.0), 16.0, 1 - 0.95) <= 0.0
    for bad in ((0.5, 0.95), (math.inf, 0.95), (8.0, 1.0), (8.0, 0.0)):
        with pytest.raises(ValueError):
            E.calibrated_phase_quantile_estimated_scale(*bad)


def coverage_by_scipy(rho: float, nu: float) -> float:
    """Second computation: the chi density of U from scipy.stats.chi, the known-scale miss probability with
    scipy.stats.norm on a single 240-node panel, and the u integral by scipy.integrate.quad (adaptive)."""
    q = E.calibrated_phase_quantile_estimated_scale(nu)

    t, w = np.polynomial.legendre.leggauss(240)                 # one panel in t, y = qq sin t (smooth integrand)
    tt, ww = 0.5 * math.pi * t, 0.5 * math.pi * w

    def miss(qq: float) -> float:
        y, root = qq * np.sin(tt), qq * np.cos(tt)
        inner = float(np.sum(ww * scipy.stats.norm.pdf(y) * scipy.stats.norm.cdf(-root - rho) * root))
        return 2 * scipy.stats.norm.sf(qq) + inner
    scale = 1 / math.sqrt(nu)
    val = scipy.integrate.quad(lambda u: scipy.stats.chi.pdf(u, nu, scale=scale) * miss(q * u), 0, 1 + 9 * math.sqrt(2 / nu),
                               epsabs=1e-12, epsrel=1e-11, limit=200)[0]
    return 1 - val


def coverage_is_calibrated() -> bool:
    ok = True
    for nu in (1.0, 2.5, 4.0, 16.0, 31.7, 200.0):
        q = E.calibrated_phase_quantile_estimated_scale(nu)
        c = [E.calibrated_phase_coverage_estimated_scale(rho, nu)[0] for rho in (0.0, 0.5, 1.0, 2.0, 4.0, 8.0, 60.0)]
        ok = ok and abs(c[0] - 0.95) < 1e-9 and all(a < b + 1e-12 for a, b in zip(c, c[1:]))
        ok = ok and abs(c[-1] - (1 - 2 * scipy.stats.t.sf(q, nu))) < 1e-9
    return ok


def test_estimated_scale_coverage_is_level_at_zero_increases_and_has_the_stated_limit():
    assert coverage_is_calibrated()
    c, rec = E.calibrated_phase_coverage_estimated_scale(2.0, 16.0)
    assert rec.accepted and rec.successive_differences[-1] <= 1e-9
    with pytest.raises(ValueError):
        E.calibrated_phase_coverage_estimated_scale(-1.0, 8.0)
    with pytest.raises(ArithmeticError):                # refused, not silently unconverged, for a very narrow law
        E.calibrated_phase_coverage_estimated_scale(2.0, 1e5)
    # nu -> infinity meets the known-scale coverage of round 5
    assert E.calibrated_phase_coverage_estimated_scale(3.0, 2000.0)[0] == pytest.approx(
        E.calibrated_phase_coverage(3.0)[0], abs=2e-5)


@pytest.mark.parametrize("rho,nu", [(0.0, 4.0), (3.0, 16.0), (5.5, 31.7), (2.0, 1.0)])
def test_estimated_scale_coverage_equals_the_scipy_double_integral(rho, nu):
    assert E.calibrated_phase_coverage_estimated_scale(rho, nu)[0] == pytest.approx(coverage_by_scipy(rho, nu), abs=2e-9)


def test_estimated_scale_ci_values_boundaries_and_flags():
    nu = 16.0
    q = E.calibrated_phase_quantile_estimated_scale(nu)
    ci = E.calibrated_phase_ci_estimated_scale(3.0, 4.0, 0.25 * np.eye(2), nu)      # |c| = 5, s_hat = 0.5: snr 10
    assert ci.method == "calibrated_t" and ci.valid and not ci.full_circle
    assert ci.estimate == pytest.approx(math.atan2(4.0, 3.0)) and ci.snr_hat == pytest.approx(10.0)
    assert ci.half_width == pytest.approx(math.asin(q / 10.0), rel=1e-12)
    known = E.calibrated_phase_ci(3.0, 4.0, 0.25 * np.eye(2))
    assert ci.half_width > known.half_width                                         # the price of estimating s
    wide = E.calibrated_phase_ci_estimated_scale(3.0, 4.0, 0.25 * np.eye(2), 1e7)
    assert wide.half_width == pytest.approx(known.half_width, abs=1e-6)
    for r, full in ((q * 0.999, True), (q * 1.001, False)):                         # the whole-circle boundary
        c = E.calibrated_phase_ci_estimated_scale(r, 0.0, np.eye(2), nu)
        assert c.full_circle is full and (c.half_width == math.pi) is full
    aniso = E.calibrated_phase_ci_estimated_scale(3.0, 4.0, np.diag([0.25, 0.26]), nu)
    assert not aniso.valid and "anisotropy" in aniso.reason
    for call in (lambda: E.calibrated_phase_ci_estimated_scale(1, 1, np.eye(3), nu),
                 lambda: E.calibrated_phase_ci_estimated_scale(1, 1, np.diag([1.0, -1.0]), nu),
                 lambda: E.calibrated_phase_ci_estimated_scale(1, 1, np.eye(2), 0.2)):
        with pytest.raises(ValueError):
            call()


def test_mutation_known_scale_quantile_with_an_estimated_scale_is_caught(monkeypatch):
    """The defect CQ-28 is about: using q = 2.2668 with an estimated scale under-covers at low SNR (0.9273 at
    nu = 16, rho -> 0)."""
    assert coverage_is_calibrated() and quantile_solves_its_equation()
    monkeypatch.setattr(E, "calibrated_phase_quantile_estimated_scale", lambda nu, level=0.95: E.calibrated_phase_quantile(level))
    assert caught(coverage_is_calibrated) and caught(quantile_solves_its_equation)
    q0 = E.calibrated_phase_quantile()
    worst = 1 - scipy.stats.t.sf(q0, 16) - 0.5 * (1 + q0 * q0 / 16) ** -8          # 0.9273
    assert E.calibrated_phase_coverage_estimated_scale(0.0, 16.0)[0] == pytest.approx(worst, abs=1e-9)
    assert 0.92 < worst < 0.93


def test_mutation_chi_square_term_with_the_wrong_exponent_is_caught(monkeypatch):
    assert quantile_solves_its_equation()
    monkeypatch.setattr(E, "_calibration_defect_t", lambda q, nu, alpha: 2.0 * D.t_sf(q, nu)
                        + (1.0 + q * q / nu) ** (-nu) - 2.0 * alpha)
    monkeypatch.setattr(E, "_QUANTILE_T_CACHE", {})      # the quantile is memoised: a mutant must not see old values
    assert caught(quantile_solves_its_equation) and caught(coverage_is_calibrated)


def test_estimated_scale_quantile_memo_returns_the_solved_value_and_stays_bounded(monkeypatch):
    monkeypatch.setattr(E, "_QUANTILE_T_CACHE", {})
    for i in range(300):
        nu = 5.0 + 0.01 * i
        assert E.calibrated_phase_quantile_estimated_scale(nu) == E._solve_calibrated_quantile_t(nu, 0.95)
        assert E.calibrated_phase_quantile_estimated_scale(nu) == E._solve_calibrated_quantile_t(nu, 0.95)
    assert len(E._QUANTILE_T_CACHE) <= 256


def test_estimated_scale_items_are_exported_and_documented():
    for name in ("calibrated_phase_quantile_estimated_scale", "calibrated_phase_coverage_estimated_scale",
                 "calibrated_phase_ci_estimated_scale"):
        assert name in E.__all__
        doc = getattr(E, name).__doc__
        assert "Units:" in doc and "Convention:" in doc and "Exactness:" in doc
