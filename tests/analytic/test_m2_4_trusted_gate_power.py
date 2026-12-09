"""Exact arithmetic of docs/M2_4_TRUSTED_GATE_POWER.md (round 12): second computations, boundaries, mutations.

No random number is drawn in this file. Recorded hand mutations (each was applied once and the named test failed):
  P1  pass_probability uses ``limit - 1``                      -> test_operating_characteristic_of_the_retained_criterion
  P2  central_band returns hi + 1                               -> test_bands_reproduce_the_registered_e_t1_band_and_power
  P3  two_stage drops the stage-1 rejection term                -> test_two_stage_level_is_exact_by_enumeration
  P4  capture_rate ignores ``scale``                            -> test_capture_rate_null_and_defect_models
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / "m2_4" / file)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


P = _load("m2_4_trusted_gate_power", "trusted_gate_power.py")


def _binom_cdf(k: int, n: int, p: float) -> float:                 # second computation: direct sum, no SciPy
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def test_operating_characteristic_of_the_retained_criterion():
    for mult, expect in ((0.5, 0.99999989), (1, 0.99995417), (2, 0.99193383), (3, 0.91638622), (5, 0.45761605),
                         (10, 0.00483677)):
        p = mult * P.ALPHA_T
        assert P.pass_probability(p) == pytest.approx(_binom_cdf(9, 2000, p), rel=1e-10)
        assert P.pass_probability(p) == pytest.approx(expect, abs=5e-9)
        assert P.pass_probability(p, families=6) == pytest.approx(_binom_cdf(9, 2000, p) ** 6, rel=1e-9)
    assert P.LIMIT == 9 and P.N_FAMILY == 2000 and P.ALPHA_T == 1e-3            # read, never changed
    for q, one, six in ((0.5, 0.0048335, 0.0031708), (0.8, 0.0062539, 0.0038019), (0.95, 0.0078394, 0.0044259)):
        r1, r6 = P.rate_failing_with_probability(q), P.rate_failing_with_probability(q, families=6)
        assert r1 == pytest.approx(one, abs=5e-8) and r6 == pytest.approx(six, abs=5e-8)
        assert 1 - _binom_cdf(9, 2000, r1) == pytest.approx(q, abs=1e-9)
        assert 1 - _binom_cdf(9, 2000, r6) ** 6 == pytest.approx(q, abs=1e-9)


def test_bands_reproduce_the_registered_e_t1_band_and_power():
    p0 = P.pooled_rate(P.ALPHA_T)
    assert p0 == pytest.approx(0.0009994, abs=5e-8)
    assert P.central_band(12000, p0, 0.99) == (4, 22)                           # R5-6, T1
    assert P.power_two_sided(12000, p0, 2 * p0, 0.99) == pytest.approx(0.607, abs=1e-3)   # "0.61"
    assert P.power_two_sided(12000, p0, 3 * p0, 0.99) == pytest.approx(0.992, abs=1e-3)
    for n, p, alpha in ((2000, 0.001, 0.01), (12000, 0.001, 0.05), (50, 0.3, 0.2)):
        c = P.upper_critical(n, p, alpha)
        assert 1 - _binom_cdf(c - 1, n, p) <= alpha < 1 - _binom_cdf(c - 2, n, p)   # smallest critical value
        lo, hi = P.central_band(n, p, 1 - 2 * alpha)
        assert hi == c - 1 and (lo == 0 or _binom_cdf(lo - 1, n, p) <= alpha) and _binom_cdf(lo, n, p) > alpha
    assert P.power_one_sided(12000, p0, p0, 0.01) <= 0.01


def test_two_stage_level_is_exact_by_enumeration():
    n1, n2, p = 12, 9, 0.2
    a1, r1, r2 = 1, 6, 7
    exact = 0.0
    for k1 in range(n1 + 1):
        f1 = math.comb(n1, k1) * p ** k1 * (1 - p) ** (n1 - k1)
        if k1 >= r1:
            exact += f1
        elif k1 > a1:
            exact += f1 * (1 - _binom_cdf(r2 - 1 - k1, n2, p))
    got = P.two_stage(n1, n2, p, a1, r1, r2, p)
    assert got["reject"] == pytest.approx(exact, rel=1e-12)
    cont = sum(math.comb(n1, k) * p ** k * (1 - p) ** (n1 - k) for k in range(a1 + 1, r1))
    assert got["expected_captures"] == pytest.approx(n1 + n2 * cont, rel=1e-12)
    d = P.best_two_stage(12000, 12000, P.pooled_rate(P.ALPHA_T), 0.01, 2.0)
    assert d["level"] <= 0.01 and d["power"] == pytest.approx(0.958, abs=1e-3)
    assert d["power"] > P.power_one_sided(20000, 0.0009994, 2 * 0.0009994, 0.01)   # beats a fixed n = 20 000


def test_capture_rate_null_and_defect_models():
    for m, expect in ((31, 0.000999405), (49, 0.000999386), (4096, 0.000999217)):   # design note section 2
        assert P.capture_rate(m, P.ALPHA_T) == pytest.approx(expect, abs=2e-9)
        assert P.capture_rate(m, P.ALPHA_T) <= P.ALPHA_T                             # Bonferroni
    for a in (0.1, 0.01):
        assert P.capture_rate(31, a) <= a and P.capture_rate(31, a) == pytest.approx(1 - (1 - a / 31) ** 31, rel=2e-2)
    g = P.defect_doubling("scale")
    assert P.capture_rate(31, P.ALPHA_T, scale=g) == pytest.approx(2 * P.capture_rate(31, P.ALPHA_T), rel=1e-9)
    assert 1.05 < g < 1.10
    # one interior test with a known scale: P = E[(threshold law)] in closed form when nu is large: p ** (1 / g)
    one = P.capture_rate(1, 1e-4, scale=1.1, m_real=0, nu=1e6)
    assert one == pytest.approx((1e-4) ** (1 / 1.1), rel=1e-3)
    assert P.capture_rate(31, P.ALPHA_T, contamination=0.001) == pytest.approx(0.001998406, abs=2e-9)
    assert P.capture_rate(31, P.ALPHA_T, nu_true=P.defect_doubling("nu_true")) == pytest.approx(
        2 * P.capture_rate(31, P.ALPHA_T), rel=1e-6)
    assert 10 * math.log10(P.lambda_at_power(31, P.ALPHA_T, 1000.0) / 2) == pytest.approx(11.50, abs=5e-3)
