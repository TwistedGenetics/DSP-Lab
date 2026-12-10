"""E-T2 round-14 clarifications (docs/M2_4_E_T2_CLARIFICATIONS_R14.md): the exact arithmetic of
scripts/m2_4/e_t2_power_r14.py checked against independent closed forms. No random number is drawn in this file.

Each test: stable ID, units, reference, tolerance; PASS iff every assertion holds (pytest FAIL otherwise).

  M24-ET2-R14-01  binomial pmf and tails (probability; reference: scipy.stats.binom, i.e. the regularised incomplete
                  beta; relative 1e-12 on values >= 1e-12, absolute 1e-15 below)
  M24-ET2-R14-02  per-capture rate by quadrature (probability; reference: the exact moment-generating-function sum
                  1 - sum_k C(m,k)(-1)^k (1 + 2kc/(g nu))^(-nu/2) for interior tests, with planned and unplanned
                  scales and a reference of nu_true dof; relative 1e-8) and the registered null rates of the
                  registration's section 3 table (absolute 1e-9 at alpha_T)
  M24-ET2-R14-03  two-stage T2-A without a cap (probability; references: the registered values, absolute 1e-6,
                  and an independent convolution of scipy.stats.binom laws in this file, absolute 1e-12)
  M24-ET2-R14-04  T2-A with a per-family cap against brute-force enumeration with math.comb (two families, small n;
                  relative 1e-12)
  M24-ET2-R14-05  the cap alone: 1 - prod_f P(Bin(6000, p_f) <= c - 1) from scipy.stats.binom (relative 1e-10)
  M24-ET2-R14-06  per-family bands and the required per-family n (exact integers; sizes and powers from
                  scipy.stats.binom, absolute 1e-12)
  M24-ET2-R14-07  committed result recomputes and was written on a clean tree (SKIP if not yet written)

Recorded hand mutations (each applied once to scripts/m2_4/e_t2_power_r14.py, then reverted; the named test failed):
  Y1  two_stage ignores the cap (g[:, cap:] = 0 removed)                -> M24-ET2-R14-04, -05
  Y2  capture_rate uses the threshold a instead of a / m                 -> M24-ET2-R14-02
  Y3  capture_rate applies the planned scale to the unplanned tests      -> M24-ET2-R14-02
  Y4  central_band returns hi + 1                                        -> M24-ET2-R14-06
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


R = _load("e_t2_power_r14", "scripts/m2_4/e_t2_power_r14.py")
P0 = {f: R.rate(f, R.ALPHA_T) for f in R.FAMILIES}


def _mgf_rate(m_int: int, m_p: int, a: float, g_u: float = 1.0, g_p: float = 1.0, nu_true: float = 1000.0) -> float:
    """Closed form for interior tests only. Given s, an interior statistic exceeds c with probability exp(-c s / g);
    E exp(-x s) = (1 + 2x / nu_true)^(-nu_true / 2) for s ~ chi2_nu_true / nu_true. Expanding
    (1 - e^{-cs/g_u})^m_int (1 - e^{-cs/g_p})^m_p and taking expectations term by term gives an exact sum."""
    c = float(stats.f.isf(a / (m_int + m_p), 2, 1000.0))
    none = math.fsum(math.comb(m_int, j) * math.comb(m_p, k) * (-1) ** (j + k)
                     * (1.0 + 2.0 * c * (j / g_u + k / g_p) / nu_true) ** (-nu_true / 2.0)
                     for j in range(m_int + 1) for k in range(m_p + 1))
    return 1.0 - none


def _two_stage_scipy(rates: dict[str, float], r1: int, r2: int) -> float:
    def pooled(n: int) -> np.ndarray:
        out = np.array([1.0])
        for p in rates.values():
            out = np.convolve(out, stats.binom.pmf(np.arange(n + 1), n, p))
        return out
    s1, s2 = pooled(2000), pooled(4000)
    up2 = np.cumsum(s2[::-1])[::-1]
    return float(s1[r1:].sum() + sum(s1[k] * up2[r2 - k] for k in range(r1)))


def test_M24_ET2_R14_01_binomial_pmf_and_tails():
    for n in (2000, 4000, 6000):
        for p in (P0["identity"], 2 * P0["noise-only"], 0.095):
            pmf = R.binom_pmf(n, p)
            ref = stats.binom.pmf(np.arange(n + 1), n, p)
            big = ref > 1e-12
            assert np.allclose(pmf[big], ref[big], rtol=1e-12, atol=0.0)
            assert np.all(np.abs(pmf[~big] - ref[~big]) <= 1e-15)
            for k in (5, 17, 23, 52, int(n * p)):
                assert R.tail(pmf, k) == pytest.approx(float(stats.binom.sf(k - 1, n, p)), rel=1e-12, abs=1e-15)


def test_M24_ET2_R14_02_capture_rate_against_mgf_closed_form_and_registered_rates():
    for a in (R.ALPHA_T, 0.01, 0.1):
        assert R.capture_rate(31, 0, a, n_real=0) == pytest.approx(_mgf_rate(31, 0, a), rel=1e-8)
        assert R.capture_rate(40, 9, a, n_real=0, g_p=1.21) == pytest.approx(_mgf_rate(40, 9, a, g_p=1.21), rel=1e-8)
        assert R.capture_rate(43, 4, a, n_real=0, g_u=1.07, g_p=1.07) == pytest.approx(
            _mgf_rate(43, 4, a, 1.07, 1.07), rel=1e-8)
        assert R.capture_rate(31, 0, a, n_real=0, nu_true=120.6) == pytest.approx(
            _mgf_rate(31, 0, a, nu_true=120.6), rel=1e-8)
    # registered null rates (registration section 3 table)
    reg = {"identity": (0.000999405, 0.0099454, 0.095021), "noise-only": (0.000999386, 0.0099439, 0.094912),
           "band-limited": (0.000999389, 0.0099441, 0.094926), "transition-tone": (0.000999388, 0.0099440, 0.094921)}
    for f, (r3, r2, r1) in reg.items():
        assert R.rate(f, R.ALPHA_T) == pytest.approx(r3, abs=1e-9)
        assert R.rate(f, 0.01) == pytest.approx(r2, abs=1e-7)
        assert R.rate(f, 0.1) == pytest.approx(r1, abs=1e-6)
    # registered defect sizes for m = 31 (registration section 7.2): scale 1.0732, nu 120.6
    assert R.doubling_defect("identity", "scale")["g_u"] == pytest.approx(1.0732, abs=1e-4)
    assert R.doubling_defect("identity", "nu_true")["nu_true"] == pytest.approx(120.6, abs=0.05)


def test_M24_ET2_R14_03_two_stage_registered_values_and_independent_convolution():
    reg = R.two_stage(P0, 23, 52)
    alt = R.two_stage(P0, 24, 52)
    assert reg["reject"] == pytest.approx(0.009336, abs=1e-6) and reg["reject_at_stage_1"] == pytest.approx(
        0.003011, abs=1e-6)
    assert alt["reject"] == pytest.approx(0.008053, abs=1e-6)
    dbl = {f: 2 * v for f, v in P0.items()}
    assert R.two_stage(dbl, 23, 52)["reject"] == pytest.approx(0.994406, abs=1e-6)
    assert R.two_stage(dbl, 24, 52)["reject"] == pytest.approx(0.994303, abs=1e-6)
    assert R.two_stage(dbl, 23, 52)["expected_captures"] == pytest.approx(21424, abs=1)
    assert R.two_stage(dbl, 24, 52)["expected_captures"] == pytest.approx(23375, abs=1)
    one = R.one_family(P0, "noise-only", 2.0)
    assert R.two_stage(one, 23, 52)["reject"] == pytest.approx(0.082, abs=5e-4)       # registration section 7.1
    for rates in (P0, dbl, one, R.one_family(P0, "identity", 4.0)):
        for r1, r2 in ((23, 52), (24, 52)):
            assert R.two_stage(rates, r1, r2)["reject"] == pytest.approx(_two_stage_scipy(rates, r1, r2), abs=1e-12)


def test_M24_ET2_R14_04_cap_against_brute_force_enumeration():
    n1, n2 = 6, 10
    ps = (0.15, 0.3)
    b = lambda n, k, p: math.comb(n, k) * p ** k * (1 - p) ** (n - k)               # noqa: E731
    saved = (R.N1, R.N2)
    try:
        R.N1, R.N2 = n1, n2
        for r1, r2, cap in ((3, 6, 4), (4, 7, 3), (5, 9, 5), (4, 7, None)):
            exact = 0.0
            for a1 in range(n1 + 1):
                for a2 in range(n2 + 1):
                    for b1 in range(n1 + 1):
                        for b2 in range(n2 + 1):
                            pr = b(n1, a1, ps[0]) * b(n2, a2, ps[0]) * b(n1, b1, ps[1]) * b(n2, b2, ps[1])
                            k1 = a1 + b1
                            rej = k1 >= r1 or k1 + a2 + b2 >= r2 or (cap is not None and (a1 + a2 >= cap
                                                                                         or b1 + b2 >= cap))
                            exact += pr * rej
            got = R.two_stage({"x": ps[0], "y": ps[1]}, r1, r2, cap)["reject"]
            assert got == pytest.approx(exact, rel=1e-12)
    finally:
        R.N1, R.N2 = saved


def test_M24_ET2_R14_05_cap_alone_matches_product_of_binomial_tails():
    for c in (15, 16, 17, 18):
        for rates in (P0, R.one_family(P0, "band-limited", 3.0)):
            ref = 1.0 - float(np.prod([stats.binom.cdf(c - 1, 6000, p) for p in rates.values()]))
            got = R.two_stage(rates, 6 * c, 6 * c + 1, c)["reject"]            # T2-A cannot reject here
            assert got == pytest.approx(ref, rel=1e-10)


def test_M24_ET2_R14_06_bands_and_required_n():
    for f in R.FAMILIES:
        p01 = R.rate(f, 0.1)
        for n, size in ((2000, 0.00025), (6000, 0.00025), (6000, 1e-4)):
            lo, hi = R.central_band(R.binom_pmf(n, p01), size)
            below, above = float(stats.binom.cdf(lo - 1, n, p01)), float(stats.binom.sf(hi, n, p01))
            assert below <= size / 2 < float(stats.binom.cdf(lo, n, p01))          # lo is the largest such
            assert above <= size / 2 < float(stats.binom.sf(hi - 1, n, p01))       # hi is the smallest such
    assert R.central_band(R.binom_pmf(2000, R.rate("identity", 0.1)), 0.00025) == (144, 240)    # registered L3
    assert R.central_band(R.binom_pmf(2000, R.rate("noise-only", 0.1)), 0.00025) == (144, 239)
    # one-sided per-family test at alpha_T, level 0.01/6: n = 20 000 per family reaches power 0.8 at a doubled
    # rate and n = 19 000 does not (steps of 1000, as in the script)
    level, pm = 0.01 / 6, max(P0.values())
    for n, ok in ((20000, True), (19000, False)):
        c = int(stats.binom.isf(level, n, pm)) + 1
        assert stats.binom.sf(c - 1, n, pm) <= level < stats.binom.sf(c - 2, n, pm)
        power = min(float(stats.binom.sf(c - 1, n, 2 * p)) for p in P0.values())
        assert (power >= 0.8) is ok


def test_M24_ET2_R14_07_committed_result_recomputes():
    if not R.OUT.exists():
        pytest.skip("result not yet written (SKIP: no committed result)")
    d = json.loads(R.OUT.read_text(encoding="utf-8"))
    assert d["provenance"]["worktree_clean"]
    res = d["result"]
    assert res["designs"]["(23, 52)"]["1.0"]["reject"] == pytest.approx(R.two_stage(P0, 23, 52)["reject"], abs=1e-12)
    cap = res["option_cap"]["(24, 52) + cap 17"]
    assert cap["size_joint"] == pytest.approx(R.two_stage(P0, 24, 52, 17)["reject"], abs=1e-12)
    three = [R.two_stage(R.one_family(P0, f, 3.0), 24, 52, 17)["reject"] for f in R.FAMILIES]
    assert cap["power_one_family_3.0"] == pytest.approx([min(three), max(three)], abs=1e-12)
    assert res["overall_union_bound"]["packages"]["registered (23, 52)"] == pytest.approx(0.012505, abs=1e-6)
