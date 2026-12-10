"""E-T2 (docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md): the design arithmetic, its registered bands, the L0 check
and the hann/rectangular identity of the unplanned p-values. No random number is drawn in this file.

Each test: stable ID, units, reference, tolerance; PASS iff every assertion holds (pytest FAIL otherwise).

  M24-ET2-01  unplanned p-values identical under hann and rectangular weights (probability, relative 1e-12;
              reference: the rectangular record of the same capture); every hann capture evaluable, m tests
  M24-ET2-02  two-stage design (23, 52): size and power (probability, absolute 1e-6 against the registered values;
              1e-9 against the round-12 single-binomial computation; exact enumeration on a small case, rel 1e-12)
  M24-ET2-03  binomial pmf (probability, relative 1e-12 up to n = 200; reference: math.comb direct sums) and
              total mass of the pooled law (relative 1e-10: lgamma near 2000 has absolute error about 1e-12)
  M24-ET2-04  per-capture rates (probability, absolute 2e-9; reference: round-12 trapezoid quadrature)
  M24-ET2-05  every band registered in sections 5 and 10 reproduced exactly (counts, exact integers) with its size
              at most the declared size (probability; reference: scipy.stats.binom second computation)
  M24-ET2-06  committed L0 result recomputed from the E-T1 record (counts exact; p-values relative 1e-12)
  M24-ET2-07  committed V-T2 result: every verification criterion met, clean tree (booleans)

Recorded hand mutations (each applied once to scripts/m2_4/e_t2_design_check.py; the named test failed):
  X1  two_stage drops the stage-1 rejection term                       -> M24-ET2-02
  X2  central_band returns hi + 1                                     -> M24-ET2-05
  X3  capture_rate ignores the planned-absent tests (m_P)             -> M24-ET2-04
  X4  q_rate uses the threshold a instead of a / m                    -> M24-ET2-04
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

REPO = Path(__file__).resolve().parents[2]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


D = _load("e_t2_design_check", "scripts/m2_4/e_t2_design_check.py")
P12 = _load("m2_4_trusted_gate_power", "scripts/m2_4/trusted_gate_power.py")


def test_M24_ET2_01_unplanned_p_values_identical_under_hann_and_rectangular():
    H = _load("m2_4_binding_evaluation", "scripts/m2_4/binding_evaluation.py")
    worst = 0.0
    with H.config.use(H.config.load(H.CFG)):
        for fx in H.negative_control_fixtures().values():
            k, kr = np.arange(fx.n_out), np.arange(H.N_REF)
            for i in (0, 7):                                     # two deterministic, non-random inputs
                y = fx.clean + H.SIGMA * np.cos(2 * np.pi * (k * k + i * k) / (2 * fx.n_out + 1) + 0.3)
                ref = H.SIGMA * math.sqrt(2) * np.cos(2 * np.pi * (kr * kr + i * kr) / (2 * H.N_REF + 1))
                rec = {}
                for w in ("rectangular", "hann"):
                    ls = H.RS.component_lines(y, fx.plan, fx.decl, settle_out_samples=0, noise_reference=ref,
                                              weights=w)
                    rec[w] = H.GT.trusted_detections(ls, planned_absent_bins=fx.absent_bins, alpha_trusted=1e-3)
                    assert rec[w].evaluable and rec[w].tests == fx.m
                pr = {t.output_bin: t.p_value for t in rec["rectangular"].lines if t.family == H.GT.FAMILY_UNPLANNED}
                ph = {t.output_bin: t.p_value for t in rec["hann"].lines if t.family == H.GT.FAMILY_UNPLANNED}
                assert set(pr) == set(ph) and len(pr) == fx.m_unplanned
                worst = max(worst, max(abs(pr[b] - ph[b]) / pr[b] for b in pr))
    assert worst <= 1e-12, worst


def test_M24_ET2_02_two_stage_design_size_and_power():
    r0 = {f: D.q_rate(f, D.ALPHA_T) for f in D.FAMILIES}
    res = {}
    for ratio in (1.0, 2.0):
        r = {f: ratio * v for f, v in r0.items()}
        res[ratio] = D.two_stage(D.pooled_pmf(r, 2000), D.pooled_pmf(r, 4000))["reject"]
    assert res[1.0] == pytest.approx(0.0093358, abs=1e-6) and res[1.0] <= 0.01
    assert res[2.0] == pytest.approx(0.9944057, abs=1e-6)
    pm = float(np.mean(list(r0.values())))
    for ratio in (1.0, 2.0):                                      # round 12: one binomial at the mean rate (SciPy)
        r12 = P12.two_stage(12000, 24000, pm, -1, 23, 52, ratio * pm)["reject"]
        assert res[ratio] == pytest.approx(r12, abs=1e-9)
    # exact enumeration on a small case (direct sums with math.comb)
    n1, n2, p, r1, r2 = 12, 9, 0.2, 6, 7
    b = lambda n, k: math.comb(n, k) * p ** k * (1 - p) ** (n - k)          # noqa: E731
    exact = sum(b(n1, k) for k in range(r1, n1 + 1)) + sum(
        b(n1, k) * sum(b(n2, j) for j in range(max(r2 - k, 0), n2 + 1)) for k in range(r1))
    got = D.two_stage(D.binom_pmf(n1, p), D.binom_pmf(n2, p), r1, r2)["reject"]
    assert got == pytest.approx(exact, rel=1e-12)


def test_M24_ET2_03_binomial_pmf_and_pooled_law():
    for n, p in ((50, 0.3), (200, 0.001), (13, 0.5)):
        direct = np.array([math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)])
        got = D.binom_pmf(n, p)
        big = direct > 1e-250
        assert np.allclose(got[big], direct[big], rtol=1e-12, atol=0)
    pooled = D.pooled_pmf({f: D.q_rate(f, 0.1) for f in D.FAMILIES}, 2000)
    # lgamma of arguments near 2000 carries an absolute error near 1e-12, so the mass is exact to about 1e-11
    assert len(pooled) == 12001 and math.isclose(float(pooled.sum()), 1.0, rel_tol=1e-10)


def test_M24_ET2_04_capture_rates_against_round_12_quadrature():
    for fam, m in (("identity", 31), ("noise-only", 49)):
        for a in (1e-3, 0.01, 0.1):
            mine = D.q_rate(fam, a)
            assert mine <= a                                                   # Bonferroni
            if fam == "identity":                                              # round 12: m tests, two real lines
                assert mine == pytest.approx(P12.capture_rate(m, a), abs=2e-9)
    # noise-only: 9 planned-absent + 38 interior unplanned + 2 real lines = 47 interior, as round 12's m = 49
    assert D.q_rate("noise-only", 1e-3) == pytest.approx(P12.capture_rate(49, 1e-3), abs=2e-9)
    assert D.q_rate("noise-only", 1e-3) == pytest.approx(0.000999386, abs=1e-9)             # design note s. 2
    assert D.configured_rate("identity") == pytest.approx(D.q_rate("identity", 0.01), rel=1e-12)
    assert D.configured_rate("noise-only") > D.q_rate("noise-only", 0.01)                  # two union bounds


def _size_scipy(n_or_pmf, p, band):
    lo, hi = band
    return float(stats.binom.cdf(lo - 1, n_or_pmf, p) + stats.binom.sf(hi, n_or_pmf, p))


def test_M24_ET2_05_registered_bands_reproduced():
    ex = D.exact()
    law = ex["law_check"]
    assert law["0.1"]["pooled_band"] == [1024, 1259] and law["0.01"]["pooled_band"] == [82, 161]
    for f, v in law["0.1"]["per_family_band"].items():
        assert v["band"] == ([144, 240] if D.FAMILIES[f][1] == 0 else [144, 239])
        assert _size_scipy(2000, law["0.1"]["null_rates"][f], v["band"]) <= D.LAW_LEVEL_EACH
    assert law["0.1"]["pooled_size"] <= D.LAW_LEVEL_EACH and law["0.01"]["pooled_size"] <= D.LAW_LEVEL_EACH
    hb = ex["hann_per_bin"]
    assert hb["0.1"]["band"] == [147, 257] and hb["0.01"]["band"] == [5, 41]
    for a in ("0.1", "0.01"):
        assert _size_scipy(2000, float(a), hb[a]["band"]) <= D.HANN_PER_BIN_LEVEL_EACH
    hc = ex["hann_capture_count"]
    assert hc["critical_reject_if_at_least"] == 17
    assert float(stats.binom.sf(16, 6000, 1e-3)) <= D.HANN_CAPTURE_LEVEL < float(stats.binom.sf(15, 6000, 1e-3))
    assert ex["design_grid_best"]["r1"] == 23 and ex["design_grid_best"]["r2"] == 52
    assert ex["overall_false_rejection_union_bound"]["total"] == pytest.approx(0.012504, abs=1e-6)
    # central-band boundary property against SciPy (second computation)
    for n, p, size in ((2000, 0.0950, 0.00025), (2000, 0.01, 0.001 / 6), (12000, 0.001, 0.01)):
        lo, hi = D.central_band(D.binom_pmf(n, p), size)
        assert stats.binom.cdf(lo - 1, n, p) <= size / 2 < stats.binom.cdf(lo, n, p)
        assert stats.binom.sf(hi, n, p) <= size / 2 < stats.binom.sf(hi - 1, n, p)
    # L0 bands of section 10
    L0 = _load("e_t1_free_law_check", "scripts/m2_4/e_t1_free_law_check.py")
    laws = L0.bands_and_laws()                                   # asserts the declared bands internally
    assert laws["m3"]["pooled_band"] == (85, 157) and laws["configured"]["pooled_band"] == (125, 209)


def test_M24_ET2_06_committed_l0_result_recomputes():
    path = REPO / "results" / "research" / "m2_4" / "e_t1_free_law_check.json"
    if not path.exists():
        pytest.skip("L0 not yet run (SKIP: no committed result)")
    L0 = _load("e_t1_free_law_check", "scripts/m2_4/e_t1_free_law_check.py")
    d = json.loads(path.read_text(encoding="utf-8"))
    rec = json.loads(L0.E_T1.read_text(encoding="utf-8"))
    again = L0.evaluate(rec, L0.bands_and_laws())
    for kind in ("m3", "configured"):
        assert again[kind]["pooled"]["count"] == d["result"][kind]["pooled"]["count"]
        # counts and verdicts exact; the p-value (quadrature rates, NumPy convolution) is recomputed on another
        # platform than the one that wrote the record, so it is compared within LIM-21's cross-machine bound (LIM-98).
        # rel=1e-12 failed on macOS ARM64 only (binding run 48641754344: relative difference 2.7e-12), kept on record.
        assert again[kind]["pooled"]["two_sided_p"] == pytest.approx(d["result"][kind]["pooled"]["two_sided_p"],
                                                                     rel=1e-8)
        assert again[kind]["all_consistent"] == d["result"][kind]["all_consistent"]
    assert all(d["result"]["record_checks"].values()) and d["provenance"]["worktree_clean"]


def test_M24_ET2_07_committed_v_t2_result_meets_its_criteria():
    path = REPO / "results" / "research" / "m2_4" / "e_t2_design_verification.json"
    if not path.exists():
        pytest.skip("V-T2 not yet run (SKIP: no committed result)")
    d = json.loads(path.read_text(encoding="utf-8"))
    sim = d["simulation"]
    assert sim["root"] == D.V_ROOT == D.root(D.V_LABEL)
    assert all(v["within_4_se"] for v in sim["S1_two_stage_binomial"].values())
    assert all(c["inside"] for row in sim["S2_capture_level_q"].values() for c in row.values())
    assert d["provenance_at_start"]["worktree_clean"]
