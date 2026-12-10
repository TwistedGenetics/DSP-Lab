"""M2.4 E-T2 round-15 final comparison (scripts/m2_4/e_t2_final_r15.py): the facts it rests on. IDs M24-ET2-R15-01..06.

01 and 06 are fast and independent of the result file. 02-05 check the written result
(results/research/m2_4/e_t2_final_r15.json, written once on a clean tree) and skip until it exists."""
import json
import pathlib
import sys

import numpy as np
import pytest
from scipy import stats

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "m2_4"))
import e_t2_power_r14 as R  # noqa: E402
import e_t2_final_r15 as F  # noqa: E402

RES = REPO / "results" / "research" / "m2_4" / "e_t2_final_r15.json"
R14 = REPO / "results" / "research" / "m2_4" / "e_t2_power_r14.json"


@pytest.fixture(scope="module")
def res():
    if not RES.exists():
        pytest.skip("the round-15 result is written once on a clean tree")
    return json.loads(RES.read_text(encoding="utf-8"))["result"]


def test_m24_et2_r15_01_only_the_registered_package_is_marked_registered():
    """M24-ET2-R15-01: exactly one package is the preregistered design, (23, 52) with no supplementary rule; every
    other package is exploratory."""
    reg = [k for k, v in F.PACKAGES.items() if v[4]]
    assert reg == ["registered (23, 52)"]
    assert F.PACKAGES[reg[0]][:4] == (23, 52, None, False)


def test_m24_et2_r15_02_registered_figures_reproduce_round_14(res):
    """M24-ET2-R15-02: the registered package reproduces round 14's exact figures (size, global and one-family
    power, union bound) to 1e-9."""
    r14 = json.loads(R14.read_text(encoding="utf-8"))["result"]
    reg = res["packages"]["registered (23, 52)"]
    assert reg["false_rejection"]["T2A_plus_cap_joint_exact"] == pytest.approx(r14["designs"]["(23, 52)"]["1.0"]["reject"], abs=1e-9)
    assert reg["power_global"]["2.0"] == pytest.approx(r14["designs"]["(23, 52)"]["2.0"]["reject"], abs=1e-9)
    assert reg["power_one_family"]["2.0"][0] == pytest.approx(r14["one_family_T2A_power"]["2.0"][0], abs=1e-9)
    assert reg["false_rejection"]["overall_union_bound"] == pytest.approx(
        r14["overall_union_bound"]["packages"]["registered (23, 52)"], abs=1e-9)


def test_m24_et2_r15_03_joint_size_between_parts_and_union(res):
    """M24-ET2-R15-03: adding a cap never lowers T2-A's rejection probability, and the union bound is at least the
    exact joint plus the registered law and hann sizes."""
    pk = res["packages"]
    assert pk["C: (24, 52) + cap 17"]["false_rejection"]["T2A_plus_cap_joint_exact"] >= \
        pk["(24, 52)"]["false_rejection"]["T2A_plus_cap_joint_exact"]
    for p in pk.values():
        fr = p["false_rejection"]
        assert fr["overall_union_bound"] >= fr["T2A_plus_cap_joint_exact"] + F.LAW_REG + F.HANN_REG - 1e-15


def test_m24_et2_r15_04_bands_match_round_14_and_are_integers(res):
    """M24-ET2-R15-04: the option's per-family bands are round 14's L3x (size 1e-4) integers."""
    r14 = json.loads(R14.read_text(encoding="utf-8"))["result"]
    b = res["packages"]["P1: (24, 52) + cap 17 + L3x"]["thresholds"]["per_family_band_q_below_0.1_over_6000"]
    for f, band in b.items():
        assert band == r14["per_family_law_bands"][f]["L3x_both_q0.1_size_1e-4"]
        assert all(isinstance(v, int) for v in band)


def test_m24_et2_r15_05_power_rises_with_the_inflation(res):
    """M24-ET2-R15-05: in every package, power against one family's inflation rises with the ratio, and lower
    bounds never exceed upper bounds."""
    for p in res["packages"].values():
        lo = [p["power_one_family"][str(r)][0] for r in F.RATIOS]
        assert all(b >= a for a, b in zip(lo, lo[1:]))
        for d in p["power_one_family_defect"].values():
            assert d["package_lower_bound"][0] <= d["package_upper_bound"][0] + 1e-15


def test_m24_et2_r15_06_per_family_cap_tail_is_the_binomial_tail():
    """M24-ET2-R15-06: the cap's per-family false-rejection probability is the Bin(6000, p0) tail at the cap (SciPy's
    incomplete-beta binomial, an independent closed form)."""
    p = R.rate("identity", R.ALPHA_T)
    for c in (17, 18):
        assert R.tail(R.binom_pmf(R.N1 + R.N2, p), c) == pytest.approx(float(stats.binom.sf(c - 1, R.N1 + R.N2, p)), rel=1e-9)
    assert np.isfinite(p) and 0.0009 < p < 0.0011
