"""E-T2 design arithmetic and its verification (round 13). NOT the E-T2 experiment: no capture, no DSP code path.

Pre-registration: docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md (committed before this file).

    PYTHONPATH=src python scripts/m2_4/e_t2_design_check.py exact      # deterministic, no random number
    PYTHONPATH=src python scripts/m2_4/e_t2_design_check.py simulate   # V-T2: the declared verification root only
    PYTHONPATH=src python scripts/m2_4/e_t2_design_check.py timing     # per-capture cost, deterministic inputs

INDEPENDENT of scripts/m2_4/trusted_gate_power.py (round 12): nothing is imported from it. Binomial laws are
summed here in log space from math.lgamma (no scipy.stats.binom); the per-capture rate is integrated with
scipy.integrate.quad over the gamma law of the shared scale (round 12 used a trapezoid grid); the pooled count is
the exact convolution of the six family laws (round 12 used one binomial at the mean rate).

Model (design note docs/M2_4_TRUSTED_DETECTION_GATE.md section 2): one capture of family f has m_U unplanned tests
(two of them DC and Nyquist, law F(1, nu)) and m_P planned-absent interior tests (law F(2, nu)); all share
s = sigma_hat^2 / sigma^2 ~ chi2_nu / nu, nu = 1000; given s the tests are independent (rectangular weights,
coherent frame). q = m * min p, m = m_U + m_P.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Callable

import numpy as np
from scipy import integrate, optimize, special, stats

REPO = Path(__file__).resolve().parents[2]
NU = 1000.0
ALPHA_T = 1e-3
# R5-3 (scripts/m2_4/binding_evaluation.py NEGATIVE_CONTROL_TABLE): family -> (m_U, m_P, n_P planned bins)
FAMILIES = {"identity": (31, 0, 2), "integer-delay": (31, 0, 2), "single-rate-filter": (31, 0, 2),
            "noise-only": (40, 9, 9), "band-limited": (40, 6, 9), "transition-tone": (43, 4, 6)}
N1_PER_FAMILY, N2_PER_FAMILY = 2000, 4000          # stage 1: 12 000 captures; stage 2: 24 000
R1, R2 = 23, 52                                    # registered two-stage critical values (pre-registration s. 4)
LAW_THRESHOLDS = (0.1, 0.01)
LAW_LEVEL_EACH = 0.00025                           # 8 law counts
HANN_BINS = {"noise-only": 9, "band-limited": 6, "transition-tone": 4}
HANN_PER_BIN_LEVEL_EACH = 0.0015 / 38              # 19 bins x 2 thresholds
HANN_CAPTURE_LEVEL = 0.0005
V_LABEL = "DSP-LAB M2.4 round 13 E-T2 design verification V-T2 (simulation of decision rules; never evidence)"
V_ROOT = 7656414841855043823                       # = root(V_LABEL); asserted below
OUT = REPO / "results" / "research" / "m2_4"


def root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % 2 ** 63


# ------------------------------------------------------------------------------------------- binomial in log space

def binom_pmf(n: int, p: float) -> np.ndarray:
    """Exact Bin(n, p) pmf on 0..n from lgamma (independent of scipy.stats.binom)."""
    k = np.arange(n + 1, dtype=np.float64)
    lg = np.array([math.lgamma(i + 1.0) for i in range(n + 1)])
    logc = math.lgamma(n + 1.0) - lg - lg[::-1]
    if p == 0.0:
        out = np.zeros(n + 1)
        out[0] = 1.0
        return out
    return np.exp(logc + k * math.log(p) + (n - k) * math.log1p(-p))


def pooled_pmf(rates: dict[str, float], n_each: int) -> np.ndarray:
    pmf = np.array([1.0])
    for p in rates.values():
        pmf = np.convolve(pmf, binom_pmf(n_each, p))
    return pmf


def sf(pmf: np.ndarray, k: int) -> float:
    """P(K >= k)."""
    k = max(k, 0)
    return float(np.sum(pmf[k:])) if k < len(pmf) else 0.0


def cdf(pmf: np.ndarray, k: int) -> float:
    """P(K <= k)."""
    return float(np.sum(pmf[:k + 1])) if k >= 0 else 0.0


def central_band(pmf: np.ndarray, size: float) -> tuple[int, int]:
    """[lo, hi]: largest lo with P(K < lo) <= size/2 and smallest hi with P(K > hi) <= size/2."""
    c = np.cumsum(pmf)
    lo = int(np.searchsorted(c, size / 2.0, side="right"))      # P(K <= lo - 1) <= size/2 < P(K <= lo)
    tail = np.cumsum(pmf[::-1])[::-1]                            # tail[k] = P(K >= k)
    hi = int(np.argmax(tail <= size / 2.0)) - 1
    return lo, hi


def outside(pmf: np.ndarray, band: tuple[int, int]) -> float:
    lo, hi = band
    return cdf(pmf, lo - 1) + sf(pmf, hi + 1)


def upper_critical(pmf: np.ndarray, size: float) -> int:
    tail = np.cumsum(pmf[::-1])[::-1]
    return int(np.argmax(tail <= size))


def two_stage(p1: np.ndarray, p2: np.ndarray, r1: int = R1, r2: int = R2) -> dict[str, float]:
    """Reject iff K1 >= r1, or K1 < r1 and K1 + K2 >= r2 (no early acceptance)."""
    k1 = np.arange(min(r1, len(p1)))
    stop = sf(p1, r1)
    cont = p1[:r1]
    rej2 = float(np.sum(cont * np.array([sf(p2, r2 - k) for k in k1])))
    return {"reject": stop + rej2, "reject_at_stage_1": stop, "reject_at_stage_2": rej2,
            "continue_to_stage_2": float(np.sum(cont))}


# ------------------------------------------------------------------------------------------- per-capture rate

def _s_law(nu: float):
    return stats.gamma(a=nu / 2.0, scale=2.0 / nu)


def capture_rate(m_u: int, m_p: int, t_u: float, t_p: float, *, scale: float = 1.0, nu_true: float = NU,
                 contamination: float = 0.0) -> float:
    """P(some unplanned p < t_u or some planned-absent p < t_p) for one capture, by quad over s."""
    c2u, c1u = float(stats.f.isf(t_u, 2, NU)), float(stats.f.isf(t_u, 1, NU))
    c2p = float(stats.f.isf(t_p, 2, NU)) if m_p else 0.0
    law = _s_law(nu_true)

    def integrand(s: float) -> float:
        x = s / scale
        lg = (m_u - 2) * math.log(-math.expm1(-c2u * x)) + 2.0 * math.log(special.erf(math.sqrt(c1u * x / 2.0)))
        if m_p:
            lg += m_p * math.log(-math.expm1(-c2p * x))
        return -math.expm1(lg) * law.pdf(s)

    sd = math.sqrt(2.0 / nu_true)
    lo, hi = max(1e-6, 1.0 - 14.0 * sd), 1.0 + 16.0 * sd
    val, _ = integrate.quad(integrand, lo, hi, points=[1.0], epsabs=0.0, epsrel=1e-11, limit=400)
    return val + contamination * (1.0 - val)


def q_rate(fam: str, a: float, **defect) -> float:
    m_u, m_p, _ = FAMILIES[fam]
    m = m_u + m_p
    return capture_rate(m_u, m_p, a / m, a / m, **defect)


def configured_rate(fam: str, **defect) -> float:
    """Rate of a capture with a detection at the configured level among its tests: p < 0.01/m_U (unplanned fit)
    or p < 0.01/n_P (planned fit, union bound over every planned bin)."""
    m_u, m_p, n_p = FAMILIES[fam]
    return capture_rate(m_u, m_p, 0.01 / m_u, 0.01 / n_p, **defect)


def defect_doubling(kind: str) -> float:
    """Defect size that doubles the m = 31 rate at alpha_T (the convention of the round-12 power note)."""
    base = q_rate("identity", ALPHA_T)
    if kind == "scale":
        return float(optimize.brentq(lambda g: q_rate("identity", ALPHA_T, scale=g) - 2 * base, 1.0, 1.5,
                                     xtol=1e-12))
    if kind == "nu_true":
        return float(optimize.brentq(lambda v: q_rate("identity", ALPHA_T, nu_true=v) - 2 * base, 30.0, 999.0,
                                     xtol=1e-9))
    if kind == "contamination":
        return base / (1.0 - base)
    raise ValueError(kind)


# ------------------------------------------------------------------------------------------- tables

def exact() -> dict:
    out: dict = {"model": __doc__.split("Model")[1].strip(), "nu": NU, "alpha_T": ALPHA_T}
    r0 = {f: q_rate(f, ALPHA_T) for f in FAMILIES}
    out["null_rate_at_alpha_T"] = r0
    out["pooled_mean_null_rate"] = float(np.mean(list(r0.values())))
    s1, s2 = pooled_pmf(r0, N1_PER_FAMILY), pooled_pmf(r0, N2_PER_FAMILY)
    out["stage_1_one_sided_critical_0.01"] = upper_critical(s1, 0.01)
    # --- the registered two-stage design at ratios
    ts = {}
    for ratio in (1.0, 1.17, 1.5, 2.0, 2.5, 3.0):
        r = {f: ratio * v for f, v in r0.items()}
        ts[str(ratio)] = two_stage(pooled_pmf(r, N1_PER_FAMILY), pooled_pmf(r, N2_PER_FAMILY))
        ts[str(ratio)]["expected_captures"] = 12000 + 24000 * ts[str(ratio)]["continue_to_stage_2"]
    out["two_stage_12000_24000"] = ts
    one = {f: (2.0 * v if f == "noise-only" else v) for f, v in r0.items()}
    out["two_stage_one_family_doubled_noise_only"] = two_stage(pooled_pmf(one, N1_PER_FAMILY),
                                                                pooled_pmf(one, N2_PER_FAMILY))
    # --- single binomial at the mean rate (the round-12 approximation), for comparison
    pm = out["pooled_mean_null_rate"]
    out["two_stage_single_binomial_at_mean_rate"] = {
        str(ratio): two_stage(binom_pmf(12000, ratio * pm), binom_pmf(24000, ratio * pm))["reject"]
        for ratio in (1.0, 1.5, 2.0, 3.0)}
    # --- is (23, 52) the most powerful design at ratio 2 with level <= 0.01 (no early acceptance)?
    p2_1, p2_2 = pooled_pmf({f: 2 * v for f, v in r0.items()}, N1_PER_FAMILY), \
        pooled_pmf({f: 2 * v for f, v in r0.items()}, N2_PER_FAMILY)
    grid = []
    for r1 in range(out["stage_1_one_sided_critical_0.01"], out["stage_1_one_sided_critical_0.01"] + 20):
        r2 = next(r for r in range(r1, 200) if two_stage(s1, s2, r1, r)["reject"] <= 0.01)
        grid.append({"r1": r1, "r2": r2, "level": two_stage(s1, s2, r1, r2)["reject"],
                     "power_ratio_2": two_stage(p2_1, p2_2, r1, r2)["reject"]})
    out["design_grid_level_0.01"] = grid
    out["design_grid_best"] = max(grid, key=lambda d: d["power_ratio_2"])
    # --- law check (stage 1) and the defects that double the rate at alpha_T
    defects = {"scale": {"scale": defect_doubling("scale")}, "nu_true": {"nu_true": defect_doubling("nu_true")},
               "contamination": {"contamination": defect_doubling("contamination")}}
    out["defects_doubling_m31_rate"] = {k: list(v.values())[0] for k, v in defects.items()}
    law = {}
    for a in LAW_THRESHOLDS + (ALPHA_T,):
        rr = {f: q_rate(f, a) for f in FAMILIES}
        pmf = pooled_pmf(rr, N1_PER_FAMILY)
        band = central_band(pmf, LAW_LEVEL_EACH)
        row = {"null_rates": rr, "pooled_expected": float(N1_PER_FAMILY * sum(rr.values())),
               "pooled_band": list(band), "pooled_size": outside(pmf, band), "defects": {}}
        if a == 0.1:
            row["per_family_band"] = {}
            for f, v in rr.items():
                pf = binom_pmf(N1_PER_FAMILY, v)
                b = central_band(pf, LAW_LEVEL_EACH)
                row["per_family_band"][f] = {"band": list(b), "size": outside(pf, b)}
        for name, kw in defects.items():
            r1 = {f: q_rate(f, a, **kw) for f in FAMILIES}
            d = {"ratio_pooled": sum(r1.values()) / sum(rr.values()),
                 "power_pooled": outside(pooled_pmf(r1, N1_PER_FAMILY), band)}
            if a == 0.1:
                d["power_per_family"] = {f: outside(binom_pmf(N1_PER_FAMILY, r1[f]),
                                                    tuple(row["per_family_band"][f]["band"])) for f in FAMILIES}
            if a == ALPHA_T:
                d["two_stage_power"] = two_stage(pooled_pmf(r1, N1_PER_FAMILY),
                                                 pooled_pmf(r1, N2_PER_FAMILY))["reject"]
            row["defects"][name] = d
        law[str(a)] = row
    out["law_check"] = law
    out["category_probabilities"] = category_probabilities(defects)
    # --- hann arm (stage 1): per-bin marginal laws and the hann capture count
    hb = {}
    for a in LAW_THRESHOLDS:
        pf = binom_pmf(N1_PER_FAMILY, a)
        b = central_band(pf, HANN_PER_BIN_LEVEL_EACH)
        hb[str(a)] = {"band": list(b), "size": outside(pf, b),
                      "power_one_bin_scale_1.1": outside(binom_pmf(N1_PER_FAMILY, _single_test_rate(a, 1.1)), b),
                      "power_one_bin_scale_1.2": outside(binom_pmf(N1_PER_FAMILY, _single_test_rate(a, 1.2)), b)}
        hb[str(a)]["power_any_of_19_bins_independent_approx_scale_1.1"] = \
            1 - (1 - hb[str(a)]["power_one_bin_scale_1.1"]) ** 19
    out["hann_per_bin"] = hb
    ph = binom_pmf(6000, ALPHA_T)
    c = upper_critical(ph, HANN_CAPTURE_LEVEL)
    out["hann_capture_count"] = {"n": 6000, "critical_reject_if_at_least": c, "size_at_alpha_T": sf(ph, c),
                                 "power_at_2_alpha_T": sf(binom_pmf(6000, 2 * ALPHA_T), c),
                                 "power_at_3_alpha_T": sf(binom_pmf(6000, 3 * ALPHA_T), c)}
    size_law = sum(out["law_check"][str(a)]["pooled_size"] for a in LAW_THRESHOLDS) + sum(
        v["size"] for v in out["law_check"]["0.1"]["per_family_band"].values())
    size_hann = 19 * sum(hb[str(a)]["size"] for a in LAW_THRESHOLDS) + out["hann_capture_count"]["size_at_alpha_T"]
    out["overall_false_rejection_union_bound"] = {
        "two_stage": ts["1.0"]["reject"], "law_check": size_law, "hann_arm": size_hann,
        "total": ts["1.0"]["reject"] + size_law + size_hann}
    # --- E-T1 free law check (configured level), exact null rates
    out["configured_level_null_rate"] = {f: configured_rate(f) for f in FAMILIES}
    return out


def _single_test_rate(a: float, g: float) -> float:
    """P(p < a) for one interior test whose statistic is inflated by g (hann covariance understated by g)."""
    c = float(stats.f.isf(a, 2, NU))
    return float(stats.f.sf(c / g, 2, NU))


def category_probabilities(defects: dict) -> dict:
    """Per family and model: P(q < 0.001), P(0.001 <= q < 0.01), P(0.01 <= q < 0.1), P(q >= 0.1) (nested)."""
    out = {}
    for model, kw in [("null", {})] + list(defects.items()):
        out[model] = {}
        for f in FAMILIES:
            r = [q_rate(f, a, **kw) for a in (ALPHA_T, 0.01, 0.1)]
            out[model][f] = [r[0], r[1] - r[0], r[2] - r[1], 1.0 - r[2]]
    return out


# ------------------------------------------------------------------------------------------- V-T2 simulation

def _check_root(r: int) -> None:
    import importlib.util
    spec = importlib.util.spec_from_file_location("m2_4_binding_evaluation", REPO / "scripts/m2_4/binding_evaluation.py")
    H = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, H)
    spec.loader.exec_module(H)
    if r in H.SPENT_ROOTS or r in H.RESERVED_ROOTS:
        raise SystemExit(f"root {r} is spent or reserved")


def simulate(ex: dict) -> dict:
    assert root(V_LABEL) == V_ROOT
    _check_root(V_ROOT)
    ss = np.random.SeedSequence(V_ROOT).spawn(3)
    out: dict = {"label": V_LABEL, "root": V_ROOT, "streams": "SeedSequence(root).spawn(3): S1, S2, S3"}
    r0 = ex["null_rate_at_alpha_T"]
    # S1: the two-stage rule with per-family binomial counts, R replicates per ratio
    g = np.random.Generator(np.random.PCG64(ss[0]))
    s1 = {}
    for ratio in (1.0, 1.5, 2.0):
        R = 1_000_000
        k1 = sum(g.binomial(N1_PER_FAMILY, ratio * r0[f], size=R) for f in FAMILIES)
        k2 = sum(g.binomial(N2_PER_FAMILY, ratio * r0[f], size=R) for f in FAMILIES)
        rej = (k1 >= R1) | (k1 + k2 >= R2)
        p = float(np.mean(rej))
        exact_p = ex["two_stage_12000_24000"][str(ratio)]["reject"]
        se = math.sqrt(exact_p * (1 - exact_p) / R)
        s1[str(ratio)] = {"replicates": R, "simulated": p, "exact": exact_p, "se_at_exact": se,
                          "z": (p - exact_p) / se, "within_4_se": abs(p - exact_p) <= 4 * se}
    out["S1_two_stage_binomial"] = s1
    # S2: capture-level simulation of q (max trick), against the quadrature
    g = np.random.Generator(np.random.PCG64(ss[1]))
    s2 = {}
    defects = ex["defects_doubling_m31_rate"]
    for fam in ("identity", "noise-only"):
        m_u, m_p, _ = FAMILIES[fam]
        m, m_int = m_u + m_p, m_u - 2 + m_p
        for model, kw in (("null", {}), ("scale", {"scale": defects["scale"]}),
                          ("contamination", {"contamination": defects["contamination"]})):
            n = 1_000_000
            s = g.chisquare(NU, size=n) / NU
            x = -np.log1p(-g.random(n) ** (1.0 / m_int))          # max of m_int iid Exp(1) = chi2_2 / 2
            y = g.chisquare(1.0, size=(n, 2)).max(axis=1)          # the larger of the two real-line chi2_1
            gs = kw.get("scale", 1.0)
            p_int = np.exp(-NU / 2.0 * np.log1p(2.0 * x * gs / (s * NU)))   # P(F(2, nu) > x g / s)
            p_real = stats.f.sf(y * gs / s, 1, NU)
            q = m * np.minimum(p_int, p_real)
            if "contamination" in kw:
                q = np.where(g.random(n) < kw["contamination"], 0.0, q)
            row = {}
            for a in (ALPHA_T, 0.01, 0.1):
                k = int(np.sum(q < a))
                pr = q_rate(fam, a, **kw)
                lo, hi = central_band(binom_pmf(n, pr), 0.001) if a == ALPHA_T else _normal_band(n, pr)
                row[str(a)] = {"count": k, "n": n, "expected": n * pr, "band_0.999": [lo, hi],
                               "inside": lo <= k <= hi}
            s2[f"{fam} {model}"] = row
    out["S2_capture_level_q"] = s2
    # S3: the stage-1 rules jointly (multinomial per family) and the two-stage count; overall rejection rates
    g = np.random.Generator(np.random.PCG64(ss[2]))
    cats = ex["category_probabilities"]
    law = ex["law_check"]
    s3 = {}
    for model in ("null", "scale", "nu_true", "contamination"):
        R = 200_000
        k1 = np.zeros(R, np.int64)
        c01 = np.zeros(R, np.int64)
        c1 = np.zeros(R, np.int64)
        fam_fail = np.zeros(R, bool)
        k2 = np.zeros(R, np.int64)
        for f in FAMILIES:
            mult = g.multinomial(N1_PER_FAMILY, cats[model][f], size=R)
            a, b, c = mult[:, 0], mult[:, 1], mult[:, 2]
            k1 += a
            c01 += a + b
            c1f = a + b + c
            c1 += c1f
            lo, hi = law["0.1"]["per_family_band"][f]["band"]
            fam_fail |= (c1f < lo) | (c1f > hi)
            k2 += g.binomial(N2_PER_FAMILY, cats[model][f][0], size=R)
        b1, b01 = law["0.1"]["pooled_band"], law["0.01"]["pooled_band"]
        law_fail = (c1 < b1[0]) | (c1 > b1[1]) | (c01 < b01[0]) | (c01 > b01[1]) | fam_fail
        stop1 = k1 >= R1
        level_fail = stop1 | (~stop1 & ~law_fail & (k1 + k2 >= R2))
        any_fail = stop1 | law_fail | level_fail
        s3[model] = {"replicates": R, "two_stage_alone": float(np.mean(stop1 | (k1 + k2 >= R2))),
                     "law_check_alone": float(np.mean(law_fail)), "E_T2_rectangular_rules_any": float(np.mean(any_fail)),
                     "stopped_after_stage_1": float(np.mean(stop1 | law_fail))}
    out["S3_joint_rules"] = s3
    out["note"] = "S3 covers the rectangular rules only; the hann arm is bounded by Bonferroni (no joint model)"
    return out


def _normal_band(n: int, p: float) -> tuple[int, int]:
    """0.999 band for a large count (n = 1e6, p >= 0.01): exact binomial quantiles from scipy (a check of S2 only)."""
    return int(stats.binom.ppf(0.0005, n, p)), int(stats.binom.isf(0.0005, n, p))


# ------------------------------------------------------------------------------------------- timing probe

def timing(per_family: int = 60) -> dict:
    """Per-capture cost of the E-T2 work on deterministic, non-random inputs (no root, no random number)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("m2_4_binding_evaluation", REPO / "scripts/m2_4/binding_evaluation.py")
    H = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, H)
    spec.loader.exec_module(H)
    load0 = Path("/proc/loadavg").read_text().split()[:3] if Path("/proc/loadavg").exists() else None
    res = {}
    with H.config.use(H.config.load(H.CFG)):
        for name, fx in H.negative_control_fixtures().items():
            k = np.arange(fx.n_out)
            kr = np.arange(H.N_REF)
            t = {"rectangular": 0.0, "hann": 0.0}
            for i in range(per_family):
                y = fx.clean + H.SIGMA * np.cos(2 * np.pi * (k * k + i * k) / (2 * fx.n_out + 1) + 0.3)
                ref = H.SIGMA * math.sqrt(2) * np.cos(2 * np.pi * (kr * kr + i * kr) / (2 * H.N_REF + 1))
                for w in (("rectangular", "hann") if fx.absent_bins else ("rectangular",)):
                    t0 = time.perf_counter()
                    ls = H.RS.component_lines(y, fx.plan, fx.decl, settle_out_samples=0, noise_reference=ref,
                                              weights=w)
                    H.GT.trusted_detections(ls, planned_absent_bins=fx.absent_bins, alpha_trusted=ALPHA_T)
                    t[w] += time.perf_counter() - t0
            res[name] = {w: v / per_family * 1e3 for w, v in t.items() if v}
    load1 = Path("/proc/loadavg").read_text().split()[:3] if Path("/proc/loadavg").exists() else None
    return {"ms_per_capture": res, "captures_per_family": per_family, "loadavg_before": load0, "loadavg_after": load1,
            "note": "deterministic inputs (no random number); the cost of one capture does not depend on its values"}


def provenance() -> dict:
    import subprocess

    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, check=False).stdout.strip()
    return {"git_head": git("rev-parse", "HEAD"), "worktree_clean": git("status", "--porcelain") == "",
            "python": sys.version.split()[0], "numpy": np.__version__, "scipy": __import__("scipy").__version__,
            "loadavg": Path("/proc/loadavg").read_text().split()[:3] if Path("/proc/loadavg").exists() else None}


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else "exact"
    OUT.mkdir(parents=True, exist_ok=True)
    ex = exact()
    if mode == "exact":
        print(json.dumps(ex, indent=1, default=float))
        return 0
    if mode == "simulate":
        path = OUT / "e_t2_design_verification.json"
        if path.exists():
            raise SystemExit("result exists: never overwritten")
        prov = provenance()
        if not prov["worktree_clean"]:
            raise SystemExit("V-T2 runs on a clean committed tree only")
        t0 = time.perf_counter()
        sim = simulate(ex)
        payload = {"purpose": "E-T2 pre-registration, section 9: verification V-T2 of the design arithmetic",
                   "status": "verification of arithmetic; never evidence; no capture; no DSP code path",
                   "exact": ex, "simulation": sim, "seconds": time.perf_counter() - t0,
                   "provenance_at_start": prov, "loadavg_at_end": provenance()["loadavg"]}
        path.write_text(json.dumps(payload, indent=1, default=float) + "\n", encoding="utf-8")
        print(json.dumps(sim, indent=1, default=float))
        return 0
    if mode == "timing":
        print(json.dumps(timing(), indent=1))
        return 0
    raise SystemExit(f"unknown mode {mode!r}")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
