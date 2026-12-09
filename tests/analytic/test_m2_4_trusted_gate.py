"""M2.4 trusted-detection gate (candidate, opt-in): ``analysis.resampling_trust`` and the Revision 5 draft arithmetic.

docs/M2_4_TRUSTED_DETECTION_GATE.md (committed before the code). Deterministic only: no random number is drawn and no
seed root is spent in sections A to D; the "noise reference" is a declared Weyl sequence. Every probability of the
design note is recomputed here WITHOUT SciPy, from ``dsp_lab.reference.estimators`` (the production gate uses SciPy
and never imports the reference).

Hand mutations (each applied once to the named file, this test file run, the mutation reverted; round 11):
  M1 resampling_trust.py: ``p < level`` -> ``p <= level``           caught by test_boundary_at_alpha_trusted_is_strict
  M2 resampling_trust.py: m = number of unplanned tests only         caught by test_both_families_share_one_bonferroni_count
  M3 resampling_trust.py: trusted without requiring ``detected``     caught by test_a_trusted_detection_is_always_a_detection
  M4 resampling_trust.py: k = 2 for DC and Nyquist lines             caught by test_p_value_law_interior_and_real_lines
  M5 binding_evaluation.py: AC_RS_7_LIMIT 9 -> 10                    caught by test_count_boundary_9_passes_10_fails
  M6 binding_evaluation.py: a not-evaluable capture counted as clean caught by test_missing_evidence_is_error_never_pass
"""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import math
import sys
from fractions import Fraction as Fr
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config, errors
from dsp_lab.analysis import folding
from dsp_lab.analysis import resampling as RS
from dsp_lab.analysis import resampling_trust as GT
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import estimators as E

REPO = Path(__file__).resolve().parents[2]
ALPHA_T = 1e-3
NU = 1000.0
FS = Fr(48000)


@pytest.fixture(autouse=True)
def _cfg():
    with config.use(config.load("8.0.0")):
        yield


def code_of(fn, *a, **k):
    try:
        fn(*a, **k)
    except MeasurementError as exc:
        return exc.code
    return None


def p2(T: float, nu: float = NU) -> float:
    """Closed form of P(F(2, nu) > T/2): (1 + T/nu)^(-nu/2). A second computation, neither SciPy nor beta_inc."""
    return math.exp(-nu / 2.0 * math.log1p(T / nu))


def t_for_p2(p: float, nu: float = NU) -> float:
    return nu * math.expm1(-2.0 / nu * math.log(p))


def line(b: int, T: float | None, detected: bool | None, *, kind: str = RS.UNPLANNED,
         line_kind: str = folding.INTERIOR, status: str | None = None, nu: float | None = NU) -> RS.ComponentLine:
    if status is None:
        status = RS.BLACK_BOX_ANOMALY if detected else RS.BELOW_NOISE_FLOOR
    return RS.ComponentLine(frequency_hz=Fr(b), output_bin=b, kind=kind, contributors=(), amplitude_complex=0j,
                            amplitude_abs=0.0, phase_rad=None, covariance=None, nu=nu, detection_statistic=T,
                            detected=detected, status=status, line_kind=line_kind)


def line_set(lines) -> RS.ComponentLineSet:
    return RS.ComponentLineSet(lines=tuple(lines), fs_out_hz=FS, n_out_samples=128, settle_out_samples=0,
                               weights="rectangular", status="ok")


def gate(lines, absent=(), alpha=ALPHA_T) -> GT.TrustedDetectionRecord:
    return GT.trusted_detections(line_set(lines), planned_absent_bins=absent, alpha_trusted=alpha)


# ===================================================================================== A. the gate, line by line

def test_p_value_law_interior_and_real_lines():
    for T in (0.0, 1.0, 13.8, 21.0, 40.0):
        ref2, ref1 = E.f_sf(T / 2.0, 2, NU), E.f_sf(T, 1, NU)
        assert GT.line_p_value(T, NU, folding.INTERIOR) == pytest.approx(ref2, rel=1e-10)
        assert GT.line_p_value(T, NU, folding.INTERIOR) == pytest.approx(p2(T), rel=1e-10)
        for real in (folding.DC, folding.NYQUIST):
            assert GT.line_p_value(T, NU, real) == pytest.approx(ref1, rel=1e-9)
    assert E.f_sf(21.0, 1, NU) < 0.25 * E.f_sf(10.5, 2, NU)            # the two laws differ by far more than noise
    assert GT.line_p_value(math.inf, NU, folding.INTERIOR) == 0.0
    rec = gate([line(0, 21.0, True, line_kind=folding.DC)] + [line(b, 0.5, False) for b in range(1, 32)])
    assert rec.lines[0].dof_statistic == 1 and rec.lines[1].dof_statistic == 2
    assert rec.lines[0].p_value == pytest.approx(E.f_sf(21.0, 1, NU), rel=1e-9)
    # T = 21 on DC: p = 5.2e-6 < 1e-3/32, trusted; the interior law would give 2.9e-5, also below, so the status
    # alone cannot tell them apart. T = 19.5: p_1 = 1.1e-5 trusted, p_2 = 6.1e-5 > 3.1e-5 not trusted.
    rec = gate([line(0, 19.5, True, line_kind=folding.DC)] + [line(b, 0.5, False) for b in range(1, 32)])
    assert E.f_sf(19.5, 1, NU) < ALPHA_T / 32 < E.f_sf(19.5 / 2, 2, NU)
    assert rec.trusted_bins == (0,)
    assert code_of(GT.line_p_value, -1.0, NU, folding.INTERIOR) == errors.BAD_ARGUMENT
    assert code_of(GT.line_p_value, 1.0, 0.0, folding.INTERIOR) == errors.BAD_ARGUMENT


def test_boundary_at_alpha_trusted_is_strict():
    m = 32                                                     # a power of two: (p * m) / m == p exactly
    level = ALPHA_T / m
    t_at = t_for_p2(level)
    quiet = [line(b, 0.5, False) for b in range(1, m)]
    below = gate([line(40, t_at * (1 + 1e-6), True)] + quiet)                   # p just below the level
    above = gate([line(40, t_at * (1 - 1e-6), True)] + quiet)                   # p just above: candidate
    assert below.tests == m and below.per_test_level == level
    assert below.trusted_bins == (40,) and below.candidate_bins == () and below.capture_trusted is True
    assert above.trusted_bins == () and above.candidate_bins == (40,) and above.capture_trusted is False
    assert above.lines[0].trust == GT.CANDIDATE_NOT_TRUSTED and above.evaluable
    # exactly on the boundary: alpha_trusted := m * p, so alpha_trusted / m == p bit for bit, and p < p is false
    p = GT.line_p_value(20.0, NU, folding.INTERIOR)
    alpha = p * m
    assert alpha / m == p
    on = gate([line(40, 20.0, True)] + quiet, alpha=alpha)
    assert on.per_test_level == p and on.trusted_bins == () and on.candidate_bins == (40,)
    assert gate([line(40, 20.0, True)] + quiet, alpha=math.nextafter(alpha, 1.0) * (1 + 1e-12)).trusted_bins == (40,)


def test_levels_between_configured_and_trusted_are_reported_not_judged():
    m = 31
    configured, trusted = 0.01 / m, ALPHA_T / m
    T = t_for_p2(math.sqrt(configured * trusted))              # the geometric middle of the two levels
    rec = gate([line(7, T, True)] + [line(b, 1.0, False) for b in range(8, 8 + m - 1)])
    assert trusted < rec.lines[0].p_value < configured
    assert rec.candidate_bins == (7,) and rec.trusted_bins == () and rec.capture_trusted is False
    assert [t.trust for t in rec.lines].count(GT.NOT_DETECTED) == m - 1


def test_a_trusted_detection_is_always_a_detection():
    quiet = [line(b, 0.5, False) for b in range(1, 32)]
    # p far below the trusted level, but the production decision says "not detected": never trusted
    rec = gate([line(40, 60.0, False)] + quiet)
    assert rec.lines[0].p_value < rec.per_test_level and rec.lines[0].trust == GT.NOT_DETECTED
    assert rec.trusted_bins == () and rec.capture_trusted is False
    # a level looser than the configured one cannot create trust without a detection either
    assert gate([line(40, 9.0, False)] + quiet, alpha=0.9).trusted_bins == ()


def test_both_families_share_one_bonferroni_count():
    planned = [line(3, 500.0, True, kind=RS.INTENDED, status=RS.LINE_DETECTED),
               line(29, 0.4, False, kind=RS.FOLDED_IMAGE, status=RS.BELOW_NOISE_FLOOR),
               line(35, 0.4, False, kind=RS.FOLDED_IMAGE, status=RS.BELOW_NOISE_FLOOR)]
    unplanned = [line(b, 0.5, False) for b in range(40, 70)]                    # 30 unplanned bins
    rec = gate(planned + unplanned, absent=(29, 35))
    assert (rec.tests, rec.tests_planned_absent, rec.tests_unplanned) == (32, 2, 30)
    assert rec.per_test_level == ALPHA_T / 32
    assert {t.family for t in rec.lines} == {GT.FAMILY_PLANNED_ABSENT, GT.FAMILY_UNPLANNED}
    assert 3 not in {t.output_bin for t in rec.lines}                           # a line predicted present: no test
    # a p-value between alpha/32 and alpha/30 is trusted only if the planned absent lines are left out of m
    T = t_for_p2(ALPHA_T / 31)
    assert ALPHA_T / 32 < p2(T) < ALPHA_T / 30
    hit = [line(40, T, True)] + unplanned[1:]
    assert gate(planned + hit, absent=(29, 35)).trusted_bins == ()
    assert gate(planned + hit, absent=()).trusted_bins == (40,)                 # m = 30 without them
    # a planned absent line is judged with the same level and reported in its own family
    img = [planned[0], line(29, t_for_p2(ALPHA_T / 64), True, kind=RS.FOLDED_IMAGE, status=RS.LINE_DETECTED),
           planned[2]]
    rec = gate(img + unplanned, absent=(29, 35))
    assert rec.trusted_bins == (29,) and rec.lines[0].family == GT.FAMILY_PLANNED_ABSENT
    assert gate(img + unplanned, absent=(35,)).trusted_bins == ()               # not declared absent: not a test


def test_not_evaluable_captures_have_no_trusted_status():
    quiet = [line(b, 0.5, False) for b in range(1, 32)]
    rec = gate([line(40, None, None, status=RS.DETECTION_WITHHELD, nu=None)] + quiet)
    assert not rec.evaluable and rec.capture_trusted is None
    assert rec.not_evaluable_reasons == (GT.NO_NOISE_REFERENCE,) and rec.lines[0].trust == GT.TRUST_WITHHELD
    rec = gate([line(40, 60.0, None, status=RS.NOT_IDENTIFIABLE)] + quiet)
    assert rec.capture_trusted is None and rec.not_evaluable_reasons == (GT.DECISION_WITHHELD,)
    # a trusted line elsewhere does not make a not-evaluable capture "trusted" or "clean"
    rec = gate([line(40, 60.0, None, status=RS.NOT_IDENTIFIABLE), line(41, 60.0, True)] + quiet)
    assert rec.trusted_bins == (41,) and rec.capture_trusted is None
    rec = gate([line(3, 500.0, True, kind=RS.INTENDED, status=RS.LINE_DETECTED)])
    assert rec.tests == 0 and rec.capture_trusted is None and rec.not_evaluable_reasons == (GT.NO_TESTS,)


def test_bad_arguments():
    ls = line_set([line(3, 500.0, True, kind=RS.INTENDED, status=RS.LINE_DETECTED), line(4, 1.0, False)])
    call = lambda **k: GT.trusted_detections(ls, **{"planned_absent_bins": (), "alpha_trusted": ALPHA_T, **k})  # noqa: E731
    assert call().tests == 1
    for alpha in (0.0, 1.0, -1e-3, math.nan, True, "0.001", None):
        assert code_of(call, alpha_trusted=alpha) == errors.BAD_ARGUMENT, alpha
    for bins in ((4,), (99,), (3, 3), (3.5,), "3", 3):
        assert code_of(call, planned_absent_bins=bins) == errors.BAD_ARGUMENT, bins
    assert code_of(GT.trusted_detections, object(), planned_absent_bins=(), alpha_trusted=ALPHA_T) \
        == errors.BAD_ARGUMENT
    with pytest.raises(TypeError):
        GT.trusted_detections(ls, planned_absent_bins=())                       # alpha_trusted has no default
    rec = call(planned_absent_bins=(3,))
    assert "verdict" in rec.content and rec.method == (GT.METHOD_ID, 1)
    assert not any(f.name in ("passed", "verdict", "defect") for f in dataclasses.fields(rec))


# ===================================================================================== B. on production records

def weyl(n: int, a: float, level: float) -> np.ndarray:
    return level * np.cos(a * np.arange(n, dtype=np.float64) ** 2)


def identity_capture(planted_T: float | None, bin_: int = 20):
    """1/1, u = 64, tones on bins 5 and 11; optionally a line on the unplanned bin 20 whose statistic is planted_T:
    rectangular weights on the coherent frame give T = A^2 N / (2 sigma_hat^2) for a noise-free capture."""
    decl = RS.declare_ratio(FS, FS, max_ratio_denominator=1000)
    plan = RS.plan_converter_stimulus(decl, [5, 11], 64)
    n = np.arange(64)
    y = 0.5 * np.cos(2 * np.pi * 5 * n / 64 + 0.3) + 0.25 * np.cos(2 * np.pi * 11 * n / 64 - 1.1)
    ref = weyl(1001, 0.9, 0.05)
    if planted_T is not None:
        a = math.sqrt(planted_T * 2.0 * float(np.var(ref, ddof=1)) / 64)
        y = y + a * np.cos(2 * np.pi * bin_ * n / 64 + 0.7)
    return y, plan, decl, ref


def test_gate_on_component_lines_candidate_and_trusted():
    m = 31
    t_cfg, t_tr = t_for_p2(0.01 / m), t_for_p2(ALPHA_T / m)
    for T, want in ((0.5 * (t_cfg + t_tr), "candidate"), (1.2 * t_tr, "trusted"), (0.5 * t_cfg, "none")):
        y, plan, decl, ref = identity_capture(T)
        ls = RS.component_lines(y, plan, decl, settle_out_samples=0, noise_reference=ref, weights="rectangular")
        assert ls.lines[20].detection_statistic == pytest.approx(T, rel=1e-6) and ls.lines[20].nu == NU
        rec = GT.trusted_detections(ls, planned_absent_bins=(), alpha_trusted=ALPHA_T)
        assert (rec.tests, rec.tests_unplanned) == (m, m) and rec.evaluable
        assert rec.trusted_bins == ((20,) if want == "trusted" else ())
        assert rec.candidate_bins == ((20,) if want == "candidate" else ())
        assert (ls.lines[20].status == RS.BLACK_BOX_ANOMALY) == (want != "none")     # the detection is unchanged
        assert sum(t.dof_statistic == 1 for t in rec.lines) == 2                      # DC and Nyquist are tests


def test_no_noise_reference_is_not_evaluable_on_a_production_record():
    y, plan, decl, _ = identity_capture(40.0)
    ls = RS.component_lines(y + weyl(64, 0.7, 1e-3), plan, decl, settle_out_samples=0, noise_reference=None,
                            weights="rectangular")
    rec = GT.trusted_detections(ls, planned_absent_bins=(), alpha_trusted=ALPHA_T)
    assert rec.capture_trusted is None and GT.NO_NOISE_REFERENCE in rec.not_evaluable_reasons


def test_existing_results_are_unchanged_by_the_gate():
    """Opt-in: the gate reads a record and changes nothing. ``analysis/resampling.py`` and ``analysis/lines.py`` are
    the files frozen for the binding run (LF-normalised hashes of its freeze record)."""
    fr = json.loads((REPO / "results/m2.4/binding/freeze_record.json").read_text(encoding="utf-8"))
    for src in ("src/dsp_lab/analysis/resampling.py", "src/dsp_lab/analysis/lines.py"):
        now = hashlib.sha256((REPO / src).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        assert now == fr["source_sha256_lf"][src], src
    y, plan, decl, ref = identity_capture(25.0)
    kw = dict(settle_out_samples=0, noise_reference=ref, weights="rectangular")
    before = RS.component_lines(y, plan, decl, **kw)
    GT.trusted_detections(before, planned_absent_bins=(), alpha_trusted=ALPHA_T)
    after = RS.component_lines(y, plan, decl, **kw)
    assert before.lines == after.lines and before.noise == after.noise
    assert "resampling_trust" not in (REPO / "src/dsp_lab/analysis/resampling.py").read_text(encoding="utf-8")
    assert "resampling_trust" not in (REPO / "src/dsp_lab/runner/cases_m2_4.py").read_text(encoding="utf-8")


# ===================================================================================== C. family-wise arithmetic

def chi2_scale_density(s: np.ndarray, nu: float) -> np.ndarray:
    k = nu / 2.0
    return np.exp(k * math.log(k) - math.lgamma(k) + (k - 1) * np.log(s) - k * s)


def capture_rate(m2: int, m1: int, alpha: float = ALPHA_T, nu: float = NU, points: int = 20001) -> float:
    """pi(m) of the design note, section 2: 1 - E_s[(1 - e^{-c2 s})^m2 (1 - erfc(sqrt(c1 s / 2)))^m1], s ~ chi2_nu/nu,
    critical values from the reference (no SciPy), composite Simpson on mean +- 14 standard deviations."""
    m = m2 + m1
    c2, c1 = E.f_isf(alpha / m, 2, nu), E.f_isf(alpha / m, 1, nu)
    sd = math.sqrt(2.0 / nu)
    s = np.linspace(1 - 14 * sd, 1 + 14 * sd, points)
    erfc = np.array([math.erfc(math.sqrt(c1 * v / 2.0)) for v in s])
    f = chi2_scale_density(s, nu) * (1.0 - (1.0 - np.exp(-c2 * s)) ** m2 * (1.0 - erfc) ** m1)
    h = s[1] - s[0]
    return float(h / 3 * (f[0] + f[-1] + 4 * f[1:-1:2].sum() + 2 * f[2:-1:2].sum()))


def test_per_capture_level_is_bounded_by_alpha_and_flat_in_the_number_of_tests():
    noted = {31: 0.000999405, 49: 0.000999386, 64: 0.000999376, 512: 0.000999302, 4096: 0.000999217}
    for m, value in noted.items():
        pi = capture_rate(m - 2, 2)
        assert pi == pytest.approx(value, abs=6e-10), m
        independent = -math.expm1(m * math.log1p(-ALPHA_T / m))
        assert pi < independent < ALPHA_T                                   # shared sigma_hat: positive dependence
        assert 0.9992 < pi / ALPHA_T < 0.9995
    # the closed form of the F(2, nu) critical value agrees with the reference bisection
    assert t_for_p2(ALPHA_T / 49) / 2.0 == pytest.approx(E.f_isf(ALPHA_T / 49, 2, NU), rel=1e-9)
    # without the shared scale (nu -> large) the rate tends to the independent value
    assert capture_rate(47, 2, nu=1e6) == pytest.approx(-math.expm1(49 * math.log1p(-ALPHA_T / 49)), rel=1e-5)


def test_count_criterion_probabilities_under_the_null():
    fail = E.binomial_sf(9, 2000, ALPHA_T)                                   # P(count >= 10)
    assert fail == pytest.approx(4.58331e-5, rel=1e-5)
    assert E.binomial_sf(9, 2000, capture_rate(29, 2)) == pytest.approx(4.56095e-5, rel=1e-4)
    assert E.binomial_sf(9, 2000, capture_rate(29, 2)) < fail               # increasing in the rate
    assert 6 * fail == pytest.approx(2.75e-4, rel=2e-3)
    assert 1 - (1 - fail) ** 6 == pytest.approx(6 * fail, rel=2e-4)
    assert (1 - fail) ** 6 == pytest.approx(0.99972, abs=1e-5)
    # one level per fit (the brief's A1) with two fits: 0.002 per capture
    assert E.binomial_sf(9, 2000, 0.002) == pytest.approx(0.00806617, rel=1e-5)
    assert (1 - E.binomial_sf(9, 2000, 0.002)) ** 6 == pytest.approx(0.9526, abs=1e-4)
    assert E.binomial_sf(9, 2000, 0.003) == pytest.approx(0.0836138, rel=1e-5)
    # the retained rule: size at 1 %, Clopper-Pearson reading, power 0.80 at 0.365 %
    size = E.binomial_cdf(9, 2000, 0.01)
    assert size == pytest.approx(0.004836770, rel=1e-6) and 6 * size < 0.05
    assert E.binomial_cdf(10, 2000, 0.01) > 0.05 / 6                        # 10 would break the family-wise 0.05
    assert E.clopper_pearson(9, 2000, 1 - 0.05 / 6, "upper")[1] < 0.01 < E.clopper_pearson(10, 2000, 1 - 0.05 / 6,
                                                                                         "upper")[1]
    assert E.binomial_cdf(9, 2000, 0.00365) == pytest.approx(0.799, abs=1e-3)
    assert 0.999 ** 2000 == pytest.approx(0.135, abs=5e-4)
    # the ungated detector at its configured level fails by design (R4-3); two fits: 1 - 0.99^2
    assert E.binomial_cdf(9, 2000, 0.0199) < 1e-6


def test_power_the_smallest_trusted_anomaly_at_0_80():
    noted = {31: (28.243, 11.50, 10.53, 0.918), 49: (29.353, 11.67, 10.74, 0.916), 64: (29.999, 11.76, 10.86, 0.915),
             512: (35.006, 12.43, 11.68, 0.907), 4096: (39.976, 13.01, 12.36, 0.901)}
    for m, (lam, snr_db, snr_cfg_db, pd_cfg) in noted.items():
        c_tr, c_cfg = E.f_isf(ALPHA_T / m, 2, NU), E.f_isf(0.01 / m, 2, NU)
        assert E.noncentral_f_sf(c_tr, 2, NU, lam) == pytest.approx(0.80, abs=2e-5), m
        assert 10 * math.log10(lam / 2) == pytest.approx(snr_db, abs=0.006)
        assert E.noncentral_f_sf(c_cfg, 2, NU, 2 * 10 ** (snr_cfg_db / 10)) == pytest.approx(0.80, abs=1.5e-3)
        assert E.noncentral_f_sf(c_cfg, 2, NU, lam) == pytest.approx(pd_cfg, abs=6e-4)
        assert E.noncentral_f_sf(c_tr, 2, NU, 0.0) == pytest.approx(ALPHA_T / m, rel=1e-6)
    assert 0.05 * math.sqrt(2 * 28.243 / 64) == pytest.approx(0.04697, abs=5e-6)
    # lambda_neg = 1e-4: relative inflation of one test's false-alarm probability (design note 3.4)
    c = E.f_isf(ALPHA_T / 49, 2, NU)
    infl = E.noncentral_f_sf(c, 2, NU, 1e-4) / (ALPHA_T / 49) - 1.0
    assert infl == pytest.approx(5.3e-4, abs=3e-5) and infl == pytest.approx(1e-4 * c / 2, rel=0.05)


def test_post_hoc_projection_from_the_committed_records_uses_only_recorded_counts():
    """Design note section 6. The binding and rehearsal records are read, never regenerated; they hold counts at the
    configured level only, so the trusted count is a projection from the law, labelled post hoc."""
    total = {}
    for name in ("binding", "rehearsal"):
        d = REPO / "results" / "m2.4" / name
        if not (d / "held_out_result.json").is_file():
            pytest.skip("the committed records are not in this checkout")
        counts = []
        for f in ("calibration_run_001.json", "held_out_result.json"):
            rec = json.loads((d / f).read_text(encoding="utf-8"))
            for s in rec["statements"]:
                counts.append(s["by_product_captures_with_unplanned_anomaly_report"])
                assert not any("p_value" in k or "statistic" in k for k in s)      # no tail information recorded
        assert len(counts) == 10 and min(counts) > 9
        total[name] = sum(counts)
    assert total == {"binding": 182, "rehearsal": 202}
    lo, hi = E.clopper_pearson(182, 20000, 0.95)
    assert lo == pytest.approx(0.00783, abs=1e-5) and hi == pytest.approx(0.01051, abs=1e-5)
    assert 31 / (10 * 39) == pytest.approx(0.079, abs=1e-3) and 40 / (10 * 46) == pytest.approx(0.087, abs=1e-3)
    assert 14 < 182 * 31 / 390 < 182 * 40 / 460 < 16


# ===================================================================================== D. the frozen Revision 5 text

R5_HEADING = b"## Revision 5 (draft for independent review"
R5_SECTION_SHA256 = "8d7dc1e05275c555778d5f42c62979f196df4cfaa01f7f834cd6a1fce3a067fb"


def test_revision_5_section_is_frozen_and_revision_4_is_unchanged_above_it():
    text = (REPO / "docs/M2_4_PREREGISTRATION.md").read_bytes().replace(b"\r\n", b"\n")
    assert text.count(R5_HEADING) == 1
    i = text.index(R5_HEADING)
    assert hashlib.sha256(text[i:]).hexdigest() == R5_SECTION_SHA256
    fr = json.loads((REPO / "results/m2.4/binding/freeze_record.json").read_text(encoding="utf-8"))
    above = text[:i].rstrip(b"\n") + b"\n"
    assert hashlib.sha256(above).hexdigest() == fr["source_sha256_lf"]["docs/M2_4_PREREGISTRATION.md"]
    note = (REPO / "docs/M2_4_TRUSTED_DETECTION_GATE.md").read_text(encoding="utf-8")
    assert R5_SECTION_SHA256 in note and fr["source_sha256_lf"]["docs/M2_4_PREREGISTRATION.md"] in note
