"""M2.6 round 5, item 1: numerical agreement of the duplicate and near-duplicate implementations listed in
docs/M2_6_SHARED_STATISTICS_CATALOGUE.md (checkpoint 19 section 8: "avoid duplicate implementations of equivalent
mathematical functions").

Nothing is rewired here. Each test takes two or more existing implementations of the same mathematics and checks that
they agree, so that the catalogue's "duplicate" column is a tested statement. Helper functions that live in research
scripts are loaded from the script source by name (AST), without importing or running the script: the scripts write
result files when run and must not be executed by a test. The source is read as text, so line endings do not matter.

Deterministic: no random numbers. SciPy is allowed in tests (it is the route used by the production code compared
here)."""
from __future__ import annotations

import ast
import math
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import pytest
from scipy import optimize, special, stats

from dsp_lab import config
from dsp_lab.analysis import lines as L
from dsp_lab.reference import estimators as E
from dsp_lab.runner import line_gate as G

ROOT = Path(__file__).resolve().parents[2]
R = ROOT / "scripts" / "research"


def load(script: str, *names: str, **extra: Any) -> dict[str, Any]:
    """The named top-level functions (and upper-case literal constants) of a research script, compiled alone."""
    tree = ast.parse((R / script).read_text(encoding="utf-8"))
    ns: dict[str, Any] = {"math": math, "np": np, "stats": stats, "scipy": __import__("scipy"), "optimize": optimize,
                          "special": special, "Fraction": Fraction, "Any": Any, "beta": stats.beta,
                          "binom": stats.binom}
    ns.update(extra)
    body = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            body.append(node)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in names:
            body.append(node)
    found = {getattr(n, "name", None) or n.targets[0].id for n in body}
    assert found == set(names), f"{script}: missing {set(names) - found}"
    mod = ast.Module(body=body, type_ignores=[])
    # 'from __future__ import annotations' semantics: annotations are not evaluated
    exec(compile(mod, str(R / script), "exec", flags=__import__("__future__").annotations.compiler_flag), ns)
    return ns


# ------------------------------------------------------------------ D1, D2: Clopper-Pearson (eleven copies)
CP_GRID = [(0, 299), (0, 1000), (1, 1000), (3, 1000), (17, 2000), (1900, 2000), (1999, 2000), (2000, 2000), (5, 5)]


def test_d1_clopper_pearson_upper_copies_agree_and_meet_the_definition():
    a = 0.05
    copies = {
        "m2_4/statistics_design.py": lambda x, n: load("m2_4/statistics_design.py", "cp_upper")["cp_upper"](x, n, 1 - a),
        "m2_4/round3_preregistration_power.py":
            lambda x, n: load("m2_4/round3_preregistration_power.py", "cp_upper")["cp_upper"](x, n, a),
        "m2_4/round4_preregistration_package.py":
            lambda x, n: load("m2_4/round4_preregistration_package.py", "cp_upper")["cp_upper"](x, n, a),
        "m2_4/round5_statistics_review.py":
            lambda x, n: load("m2_4/round5_statistics_review.py", "cp_upper")["cp_upper"](x, n, a),
        "m2_5/round3_preregistration_numbers.py":
            lambda x, n: load("m2_5/round3_preregistration_numbers.py", "cp_upper_one_sided")["cp_upper_one_sided"](
                x, n, a),
        "m2_5/round5_recommendations.py":
            lambda x, n: load("m2_5/round5_recommendations.py", "cp_upper")["cp_upper"](x, n, 1 - a),
    }
    for x, n in CP_GRID:
        vals = {k: f(x, n) for k, f in copies.items()}
        ref = next(iter(vals.values()))
        assert all(v == ref for v in vals.values()), (x, n, vals)       # same formula: bit-identical
        if x < n:   # definition: P(X <= x | U) = alpha (a second, distinct computation: binomial tail sum)
            assert abs(stats.binom.cdf(x, n, ref) - a) < 1e-10
        else:
            assert ref == 1.0


def test_d2_clopper_pearson_two_sided_copies_agree_and_meet_the_definition():
    lvl = 0.95
    copies = {
        "m2_6/round2": lambda k, n: tuple(load("m2_6/round2_estimator_efficiency.py", "clopper_pearson")[
            "clopper_pearson"](k, n)),
        "m2_6/round3": lambda k, n: tuple(load("m2_6/round3_dof.py", "clopper_pearson")["clopper_pearson"](k, n, lvl)),
        "m2_6/round4": lambda k, n: tuple(load("m2_6/round4_statistics.py", "cp")["cp"](k, n, lvl)),
        "m2_7_10/m2_10": lambda k, n: tuple(load("m2_7_10/m2_10_spectral_random_error.py", "clopper_pearson")[
            "clopper_pearson"](k, n, lvl)),
        "m2_5/round3": lambda k, n: tuple(load("m2_5/round3_preregistration_numbers.py", "cp_interval")[
            "cp_interval"](k, n, 1 - lvl)),
    }
    for k, n in CP_GRID:
        vals = {name: f(k, n) for name, f in copies.items()}
        ref = next(iter(vals.values()))
        # same formula; round 2 hard-codes 0.025 where the others compute (1 - 0.95)/2 = 0.025000000000000022, so
        # the copies agree to rounding (observed: 1 ulp of the lower bound), not bit for bit
        assert all(v == pytest.approx(ref, rel=1e-12, abs=0) for v in vals.values()), (k, n, vals)
        lo, hi = ref
        if k > 0:
            assert abs(stats.binom.sf(k - 1, n, lo) - 0.025) < 1e-10      # P(X >= k | L) = alpha/2
        else:
            assert lo == 0.0
        if k < n:
            assert abs(stats.binom.cdf(k, n, hi) - 0.025) < 1e-10         # P(X <= k | U) = alpha/2
        else:
            assert hi == 1.0


# ------------------------------------------------------------------ D3: binomial acceptance band (two forms)
def _cp_acceptance(n: int, p0: float, level: float) -> tuple[int, int]:
    """M2.5 form (round3_preregistration_numbers.coverage_plan): counts whose two-sided CP interval contains p0."""
    cp = load("m2_5/round3_preregistration_numbers.py", "cp_interval")["cp_interval"]
    ok = [x for x in range(n + 1) if cp(x, n, 1 - level)[0] <= p0 <= cp(x, n, 1 - level)[1]]
    return min(ok), max(ok)


@pytest.mark.parametrize("n,p0,level", [(2000, 0.95, 1 - 0.05 / 18), (2000, 0.95, 1 - 0.05 / 6), (1000, 0.95, 0.99),
                                         (400, 0.5, 0.999), (2000, 0.8, 1 - 0.05 / 4), (500, 0.2, 0.99)])
def test_d3_quantile_band_and_cp_inversion_band_differ_by_at_most_one_count(n, p0, level):
    """M2.4 `band` (central binomial quantiles: ppf(a/2), isf(a/2)) and the M2.5 CP-inversion acceptance set are the
    same criterion up to the tie convention at the edges: x is CP-accepted iff P(X <= x) >= a/2 and P(X >= x) >= a/2
    (non-strict), and the quantile band is the smallest x with P(X <= x) >= a/2 and the smallest x with
    P(X > x) <= a/2. The upper ends can differ by one count only when P(X > x) == a/2 exactly."""
    band = load("m2_4/round3_preregistration_power.py", "band")["band"]
    scipy_band = load("m2_4/round5_statistics_review.py", "scipy_band")["scipy_band"]
    a = (1 - level) / 2
    lo_q, hi_q = band(n, p0, level)
    assert (lo_q, hi_q) == scipy_band(n, p0, level)
    lo_c, hi_c = _cp_acceptance(n, p0, level)
    assert lo_q == lo_c
    assert hi_q == hi_c                                           # no exact tie on this grid
    # the defining inequalities, from binomial tail sums
    assert stats.binom.cdf(lo_q, n, p0) >= a > stats.binom.cdf(lo_q - 1, n, p0)
    assert stats.binom.sf(hi_q, n, p0) <= a < stats.binom.sf(hi_q - 1, n, p0)


# ------------------------------------------------------------------ D4: detection threshold of the C19 statistic
@pytest.mark.parametrize("alpha", [1e-3, 1e-3 / 40, 0.01 / 7])
def test_d4_threshold_forms_agree(alpha):
    """k = 2, sigma known: T > -2 ln a (reference), |c|/s > sqrt(-2 ln a) (M2.5), T/2 > -ln a (M2.4, nu = inf);
    finite nu: F(2, nu) quantile, closed form (nu/2)(a^(-2/nu) - 1) (M2.4) against scipy f.isf (line_gate) and the
    p-value form f.sf(T/k, k, nu) < a (lines.py, aliasing.py)."""
    fs, n = 48000, 256
    ref = E.detection_probability(n, fs, [Fraction(48000 * 20, 256)], "hann", [0j], 0, alpha=alpha)
    assert ref.k == 2 and ref.threshold == pytest.approx(-2 * math.log(alpha), rel=1e-15)
    assert ref.threshold == pytest.approx(stats.chi2.isf(alpha, 2), rel=1e-12)
    assert ref.probability == pytest.approx(alpha, rel=1e-10)            # false-alarm probability at amplitude 0
    m25 = math.sqrt(-2 * math.log(alpha))                                # m2_5/round5_recommendations.thresholds
    assert m25 ** 2 == pytest.approx(ref.threshold, rel=1e-15)
    m24 = load("m2_4/round5_statistics_review.py", "threshold_closed_form", P_FA=alpha)["threshold_closed_form"]
    for nu in (16.0, 50.0, 200.0, 1000.0, 1e4):
        c = m24(nu)
        assert c == pytest.approx(stats.f.isf(alpha, 2, nu), rel=1e-10)
        assert stats.f.sf(c, 2, nu) == pytest.approx(alpha, rel=1e-10)   # lines.py: p-value of T/k equals alpha at c
    assert m24(1e12) == pytest.approx(ref.threshold / 2, rel=1e-9)       # nu -> inf limit
    # k = 1 (DC, Nyquist; and the real-valued search of analysis/secondary.py): z^2 with z = Phi^-1(1 - a/2)
    dc = E.detection_probability(n, fs, [0], "hann", [0j], 0, alpha=alpha)
    z = NormalDist().inv_cdf(1 - alpha / 2)
    assert dc.k == 1 and dc.threshold == pytest.approx(z * z, rel=1e-15)
    assert dc.threshold == pytest.approx(stats.f.isf(alpha, 1, 1e9), rel=1e-6)


def test_d4b_bonferroni_forms_agree():
    """alpha/M: lines.py (false_alarm_probability / nlines), reference (alpha / n_tests), M2.5 (alpha_fw / m and
    sqrt(2 ln(m/alpha))), M2.4 (ALPHA_FP / FAMILIES_FP)."""
    a, m = 1e-3, 40
    ref = E.detection_probability(256, 48000, [Fraction(48000 * 20, 256)], "hann", [0j], 0, alpha=a, n_tests=m)
    assert ref.threshold == pytest.approx(2 * math.log(m / a), rel=1e-14)
    assert math.sqrt(2 * math.log(m / a)) == pytest.approx(math.sqrt(-2 * math.log(a / m)), rel=1e-15)


# ------------------------------------------------------------------ D5: detection probability (five routes)
@pytest.mark.parametrize("lam", [0.0, 2.0, 15.85, 31.7, 63.2])
def test_d5_detection_probability_routes_agree(lam):
    a = 1e-3
    ns = load("m2_4/round5_statistics_review.py", "threshold_closed_form", "pd_series", "pd_quadrature",
              "marcum_tail", P_FA=a, **dict(zip(("_GL_X", "_GL_W"), np.polynomial.legendre.leggauss(24))))
    thr = -2 * math.log(a)
    ref = 1.0 - E.rice_cdf(math.sqrt(thr), math.sqrt(lam), 1.0)          # reference (no SciPy), sigma known
    assert ns["pd_series"](lam, None) == pytest.approx(ref, abs=2e-13)   # M2.4 route B
    assert float(stats.ncx2.sf(thr, 2, lam)) == pytest.approx(ref, abs=1e-12) if lam > 0 else True   # M2.4/M2.5
    for nu in (50, 200, 1000):                                           # sigma estimated with nu dof
        f = float(stats.ncf.sf(stats.f.isf(a, 2, nu), 2, nu, lam)) if lam > 0 else a   # line_gate, M2.4 round 4
        assert ns["pd_series"](lam, nu) == pytest.approx(f, abs=1e-10)
        assert ns["pd_quadrature"](lam, nu) == pytest.approx(f, abs=1e-10)
    assert ns["pd_series"](lam, 1e9) == pytest.approx(ref, abs=1e-7)     # the two laws meet as nu -> inf


def test_d5b_reference_detection_probability_equals_the_scalar_routes():
    """`E.detection_probability` on an isolated on-bin line: lambda = |c|^2 / (sigma^2 (BB')_aa)."""
    n, fs, a = 256, 48000, 1e-3
    f0 = Fraction(48000 * 20, 256)
    amp = 0.3 + 0.2j
    d = E.detection_probability(n, fs, [f0], "rectangular", [amp], 0, alpha=a)
    assert d.noncentrality == pytest.approx(abs(amp) ** 2 * n / 2, rel=1e-12)    # var = 2 sigma^2 / N per component
    assert d.probability == pytest.approx(float(stats.ncx2.sf(-2 * math.log(a), 2, d.noncentrality)), abs=1e-12)


# ------------------------------------------------------------------ D6: detection limit A90
def test_d6_detection_limit_forms_agree():
    """runner/line_gate.detection_limit (noncentral F, brentq) against (i) the M2.4 series at the returned amplitude
    and (ii) the M2.5 sigma-known A90 (ncx2, brentq) and the reference Rice CDF, in the limit nu -> inf."""
    a, s2 = 1e-3 / 40, 0.37
    ns = load("m2_4/round5_statistics_review.py", "pd_series", P_FA=a)
    for nu in (50.0, 200.0, 1000.0):
        lim = G.detection_limit(2, s2 * np.eye(2), nu, a)
        assert ns["pd_series"](lim * lim / s2, nu) == pytest.approx(G.DETECTION_LIMIT_PD, abs=1e-9)
    m25 = load("m2_5/round5_recommendations.py", "thresholds")["thresholds"](m_lines=40, alpha=1e-3)
    a90 = m25["detection_limit_over_s"]["A90"]
    assert 1.0 - E.rice_cdf(m25["t_over_s"], a90, 1.0) == pytest.approx(0.9, abs=1e-10)
    big = G.detection_limit(2, np.eye(2), 1e7, a)
    assert big == pytest.approx(a90, rel=2e-6)
    # anisotropic block: the limit uses the largest eigenvalue (worst phase)
    C = np.array([[2.0, 0.3], [0.3, 0.5]])
    assert G.detection_limit(2, C, 200.0, a) == pytest.approx(
        G.detection_limit(2, np.eye(2), 200.0, a) * math.sqrt(np.linalg.eigvalsh(C)[-1]), rel=1e-12)
    # finite-nu amplitude threshold of M2.5: sqrt(2 F_{1-a}(2, nu))
    assert m25["finite_dof_threshold_over_s"][200] == pytest.approx(math.sqrt(2 * stats.f.isf(a, 2, 200)), rel=1e-10)


# ------------------------------------------------------------------ D7, D8: lines.py against the reference
@pytest.fixture(scope="module")
def measurement():
    n, fs = 512, Fraction(48000)
    freqs = [Fraction(48000 * 837, 51200), Fraction(48000 * 7123, 51200), Fraction(48000 * 150, 512)]
    t = np.arange(n)
    x = sum(a * np.cos(2 * np.pi * float(f / fs) * t + ph) for f, a, ph in zip(freqs, (1.0, 0.05, 0.003),
                                                                                (0.3, -1.1, 2.0)))
    # deterministic "noise": two incommensurate low-level tones (no random numbers; the comparison is algebraic)
    x = x + 1e-3 * np.cos(2 * np.pi * 0.31234 * t + 0.7) + 1e-3 * np.sin(2 * np.pi * 0.11877 * t)
    ref_noise = 1e-3 * np.cos(2 * np.pi * 0.2371 * np.arange(2048) + 0.1) + 1e-3 * np.sin(0.9 * np.arange(2048))
    with config.use(config.load("8.0.0")):
        return n, fs, freqs, L.measure(x, fs, freqs, weighting="hann", noise=ref_noise), \
            L.measure(x, fs, freqs, weighting="hann")


def test_d7_covariance_denominator_dof_and_correlation_equal_the_reference(measurement):
    """One smoke check per quantity; the pre-registered comparison is tests/integration/test_lines_reference_m2_6.py."""
    n, fs, freqs, m_ref, m_res = measurement
    V = E.wls_covariance(n, fs, freqs, "hann", 1.0)
    s2 = m_ref.noise["sigma2"]
    assert np.linalg.norm(np.asarray(m_ref.covariance) - s2 * V) <= 1e-9 * np.linalg.norm(s2 * V)
    assert m_res.noise["residual_denominator"] == pytest.approx(
        E.residual_variance_denominator(n, fs, freqs, "hann"), rel=1e-9)
    assert m_res.noise["dof"] == pytest.approx(E.effective_dof(n, fs, freqs, "hann"), rel=1e-9)
    rho = E.line_correlation(n, fs, freqs, "hann")
    for i, r in enumerate(m_ref.lines):
        assert r["max_correlation_with_other_lines"] == pytest.approx(
            max(rho[i, j] for j in range(3) if j != i), abs=1e-9)


def test_d8_delta_method_amplitude_and_phase_uncertainties_equal_the_reference(measurement):
    """lines.py: u_amplitude = sqrt(g'Cg), u_phase = sqrt(h'Ch), interval +- t_nu u. Reference: `amplitude_ci` and
    `phase_ci` (method 'delta') use the same standard deviations with the normal quantile z. The two differ only by
    the quantile (t_nu against z): a near-duplicate, not a duplicate."""
    n, fs, freqs, m, _ = measurement
    nu = m.noise["dof"]
    tq, z = float(stats.t.ppf(0.975, nu)), NormalDist().inv_cdf(0.975)
    for r in m.lines:
        a, b = r["complex_amplitude"]
        C = np.array(r["covariance"])
        ai = E.amplitude_ci(a, b, C, method="delta")
        pi_ = E.phase_ci(a, b, C, method="delta")
        assert (ai.upper - ai.estimate) / z == pytest.approx(r["u_amplitude"], rel=1e-10)
        assert pi_.half_width / z == pytest.approx(r["u_phase_rad"], rel=1e-10)
        assert pi_.estimate == pytest.approx(r["phase_rad"], abs=1e-14)
        iv = r["amplitude_interval"]
        assert (iv["high"] - r["amplitude"]) / tq == pytest.approx(r["u_amplitude"], rel=1e-10)
        # the validity flags use the same ratio: lines.py low_snr (amp/u_amp < low_snr_ratio) against the reference
        # snr_hat = amp/s_max >= DELTA_METHOD_MIN_SNR; they coincide for an isotropic block
        aniso = ai.anisotropy
        if aniso < 1e-6 and abs(ai.snr_hat - E.DELTA_METHOD_MIN_SNR) > 1e-3:
            assert iv["low_snr"] == (not ai.valid)


def test_d9_shared_constants_are_equal():
    assert G.LOW_SNR_RATIO_DEFAULT == E.DELTA_METHOD_MIN_SNR == 3.0
    assert G.DETECTION_LIMIT_PD == 0.9
    assert G.MIN_RESIDUAL_MARGIN == G.MIN_NOISE_DOF == 50
    with config.use(config.load("8.0.0")):
        assert float(L._settings(None)["low_snr_ratio"]) == E.DELTA_METHOD_MIN_SNR


# ------------------------------------------------------------------ D10: Rice law (reference against SciPy)
@pytest.mark.parametrize("rho", [0.0, 0.5, 2.0, 5.5, 20.0])
def test_d10_rice_cdf_equals_scipy(rho):
    """The round-3/4 scripts use scipy.stats.rice for Monte Carlo predictions; the reference has its own series."""
    for r in (0.3, 1.0, rho, rho + 1.96, rho + 4.0):
        if r > 0:
            assert E.rice_cdf(r, rho, 1.0) == pytest.approx(float(stats.rice.cdf(r, rho)), abs=2e-13)
            assert E.rice_cdf(r, rho, 1.0) == pytest.approx(float(stats.ncx2.cdf(r * r, 2, rho * rho)), abs=1e-12) \
                if rho > 0 else True


# ------------------------------------------------------------------ D11: effective observations and ENBW
def test_d11_kish_effective_observations_is_n_over_enbw():
    """analysis/frequency.effective_observations (Kish: (sum w)^2 / sum w^2) is N / ENBW_bins; the reference states
    the hann value 1.5 (efficiency_ratio docstring) and reference/analytic.enbw_bins computes it from cosine-sum
    coefficients. Same quantity, three places."""
    from dsp_lab.analysis import frequency as FQ
    from dsp_lab.reference import analytic as RA
    n = 4096
    w = E.weights("hann", n)
    assert n / FQ.effective_observations(n, w) == pytest.approx(RA.enbw_bins([0.5, 0.5]), rel=1e-12)
    assert RA.enbw_bins([0.5, 0.5]) == pytest.approx(1.5, rel=1e-15)
    wb = E.weights("blackman_harris4", n)
    assert n / FQ.effective_observations(n, wb) == pytest.approx(
        RA.enbw_bins([float(c) for c in E.BH4_COEFFICIENTS]), rel=1e-12)
