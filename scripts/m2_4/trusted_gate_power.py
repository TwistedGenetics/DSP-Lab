"""Exact arithmetic for docs/M2_4_TRUSTED_GATE_POWER.md (round 12, OWNER-030). No random number, no capture, no root.

    PYTHONPATH=src python scripts/m2_4/trusted_gate_power.py          # prints every table of the note as JSON

Everything is an exact binomial law or a one-dimensional quadrature over the shared noise-reference scale
s = sigma_hat^2 / sigma^2 ~ chi2_nu / nu (design note docs/M2_4_TRUSTED_DETECTION_GATE.md, section 2). The functions
decide nothing: the AC-RS-7 rule "count <= 9 of 2000" and alpha_T = 0.001 are read, never changed.
"""
from __future__ import annotations

import json
import math
from typing import Sequence

import numpy as np
from scipy import optimize, stats

ALPHA_T = 1e-3
N_FAMILY = 2000
LIMIT = 9
FAMILIES = 6
NU = 1000.0
M_FAMILIES = (31, 31, 31, 49, 46, 47)          # R5-3; every m includes DC and Nyquist (k = 1)
E_T1_SECONDS, E_T1_CAPTURES = 968.0, 14000     # measured, design note section 11 (load average near 4)


# ------------------------------------------------------------------------------------------- the count criterion

def pass_probability(p: float, n: int = N_FAMILY, limit: int = LIMIT, families: int = 1) -> float:
    """P(Bin(n, p) <= limit) ** families: the criterion passes in every one of ``families`` independent families
    that all have the per-capture rate p."""
    return float(stats.binom.cdf(limit, n, p)) ** families


def rate_failing_with_probability(q: float, n: int = N_FAMILY, limit: int = LIMIT, families: int = 1) -> float:
    """The per-capture rate p at which the criterion fails with probability q."""
    return float(optimize.brentq(lambda p: 1.0 - pass_probability(p, n, limit, families) - q, 1e-9, 0.5,
                                 xtol=1e-15, rtol=1e-13))


# ------------------------------------------------------------------------------------------- exact tests of a rate

def central_band(n: int, p: float, level: float) -> tuple[int, int]:
    """Central band [lo, hi] of Bin(n, p): the largest lo with P(K < lo) <= (1 - level)/2 and the smallest hi with
    P(K > hi) <= (1 - level)/2. The probability outside is at most 1 - level."""
    tail = (1.0 - level) / 2.0
    lo = int(stats.binom.ppf(tail, n, p))
    while lo > 0 and stats.binom.cdf(lo - 1, n, p) > tail:
        lo -= 1
    while stats.binom.cdf(lo, n, p) <= tail:
        lo += 1
    return lo, upper_critical(n, p, tail) - 1


def upper_critical(n: int, p: float, alpha: float) -> int:
    """Smallest c with P(Bin(n, p) >= c) <= alpha (one-sided exact test: reject iff K >= c)."""
    c = int(stats.binom.isf(alpha, n, p))
    while stats.binom.sf(c - 1, n, p) > alpha:
        c += 1
    while c > 0 and stats.binom.sf(c - 2, n, p) <= alpha:
        c -= 1
    return c


def power_two_sided(n: int, p0: float, p1: float, level: float) -> float:
    lo, hi = central_band(n, p0, level)
    return float(stats.binom.cdf(lo - 1, n, p1) + stats.binom.sf(hi, n, p1))


def power_one_sided(n: int, p0: float, p1: float, alpha: float) -> float:
    return float(stats.binom.sf(upper_critical(n, p0, alpha) - 1, n, p1))


def two_stage(n1: int, n2: int, p0: float, accept1: int, reject1: int, reject2: int, p: float) -> dict[str, float]:
    """Two-stage one-sided test of rate <= p0, evaluated at the true rate p. Stage 1: K1 ~ Bin(n1, p); accept if
    K1 <= accept1, reject if K1 >= reject1, otherwise draw n2 more and reject iff K1 + K2 >= reject2.
    Returns the exact rejection probability and the expected number of captures."""
    k1 = np.arange(accept1 + 1, reject1)
    cont = stats.binom.pmf(k1, n1, p)
    reject = float(stats.binom.sf(reject1 - 1, n1, p) + np.sum(cont * stats.binom.sf(reject2 - 1 - k1, n2, p)))
    return {"reject": reject, "expected_captures": float(n1 + n2 * np.sum(cont)),
            "continue": float(np.sum(cont))}


def best_two_stage(n1: int, n2: int, p0: float, alpha: float, ratio: float) -> dict[str, float]:
    """Among the designs with exact level <= alpha at p0, the one with the largest power at ratio * p0
    (exhaustive over the three integers; deterministic)."""
    best: dict[str, float] | None = None
    c1 = upper_critical(n1, p0, alpha)
    for reject1 in range(c1, c1 + 25):
        for accept1 in range(-1, reject1 - 1):
            lo, hi = accept1 + 1, 4 * int(p0 * (n1 + n2)) + 60
            ok = None
            while lo < hi:                                   # level is decreasing in reject2
                mid = (lo + hi) // 2
                if two_stage(n1, n2, p0, accept1, reject1, mid, p0)["reject"] <= alpha:
                    ok, hi = mid, mid
                else:
                    lo = mid + 1
            if ok is None:
                continue
            pw = two_stage(n1, n2, p0, accept1, reject1, ok, ratio * p0)
            if best is None or pw["reject"] > best["power"] + 1e-12:
                h0 = two_stage(n1, n2, p0, accept1, reject1, ok, p0)
                best = {"n1": n1, "n2": n2, "accept1": accept1, "reject1": reject1, "reject2": ok,
                        "level": h0["reject"], "power": pw["reject"], "ratio": ratio,
                        "expected_captures_h0": h0["expected_captures"],
                        "expected_captures_h1": pw["expected_captures"]}
    assert best is not None
    return best


# ------------------------------------------------------------------------------------------- per-capture rate

def _s_grid(nu: float, points: int = 20001) -> tuple[np.ndarray, np.ndarray]:
    sd = math.sqrt(2.0 / nu)
    s = np.linspace(max(1e-9, 1.0 - 14.0 * sd), 1.0 + 14.0 * sd, points)
    w = stats.chi2.pdf(s * nu, nu) * nu
    return s, w


def capture_rate(m: int, a: float, *, nu: float = NU, scale: float = 1.0, nu_true: float | None = None,
                 contamination: float = 0.0, m_real: int = 2) -> float:
    """P(m * min p < a) for one capture with m tests (m_real of them on DC or Nyquist), rectangular weights, white
    Gaussian noise, one shared noise reference (design note section 2), the thresholds computed for (nu, a/m).

    Defect models (all exact given the model):
      scale          the true noise variance is ``scale`` times what the reference estimates (statistic inflated);
      nu_true        the reference really has nu_true degrees of freedom while nu is used for the p-value;
      contamination  a fraction of captures carries a report whatever the noise (a rare discrete anomaly)."""
    c2 = float(stats.f.isf(a / m, 2, nu))
    c1 = float(stats.f.isf(a / m, 1, nu))
    s, w = _s_grid(nu_true if nu_true is not None else nu)
    x = s / scale
    none = (-np.expm1(-c2 * x)) ** (m - m_real) * (1.0 - np.vectorize(math.erfc)(np.sqrt(c1 * x / 2.0))) ** m_real
    pi = 1.0 - float(np.trapezoid(none * w, s) / np.trapezoid(w, s))
    return pi + contamination * (1.0 - pi)


def pooled_rate(a: float, ms: Sequence[int] = M_FAMILIES, **defect) -> float:
    """Mean per-capture rate over families of equal size (the pooled count is a sum of binomials; with rates this
    close a single binomial at the mean rate reproduces it to the digits used in the note)."""
    return float(np.mean([capture_rate(m, a, **defect) for m in ms]))


def defect_doubling(kind: str, ratio: float = 2.0, m: int = 31) -> float:
    """The defect size that multiplies the per-capture rate at alpha_T by ``ratio``."""
    base = capture_rate(m, ALPHA_T)
    if kind == "scale":
        return float(optimize.brentq(lambda g: capture_rate(m, ALPHA_T, scale=g) - ratio * base, 1.0, 2.0))
    if kind == "nu_true":
        return float(optimize.brentq(lambda v: capture_rate(m, ALPHA_T, nu_true=v) - ratio * base, 20.0, 1000.0))
    if kind == "contamination":
        return (ratio - 1.0) * base / (1.0 - base)
    raise ValueError(kind)


def lambda_at_power(m: int, alpha: float, nu: float, power: float = 0.80) -> float:
    """Noncentrality at which an interior test at level alpha/m has the given power (design note section 5)."""
    c = float(stats.f.isf(alpha / m, 2, nu))
    return float(optimize.brentq(lambda lam: stats.ncf.sf(c, 2, nu, lam) - power, 1e-6, 400.0))


# ------------------------------------------------------------------------------------------- tables of the note

def tables() -> dict:
    out: dict = {}
    mult = (0.5, 1, 2, 3, 5, 10)
    out["a_operating_characteristic"] = [
        {"p_over_alpha_T": k, "p": k * ALPHA_T, "expected_count": k * ALPHA_T * N_FAMILY,
         "pass_one_family": pass_probability(k * ALPHA_T), "pass_all_six": pass_probability(k * ALPHA_T, families=6),
         "fail_at_least_one_of_six_if_only_one_family_is_affected": 1 - pass_probability(k * ALPHA_T)
         * pass_probability(ALPHA_T, families=5)} for k in mult]
    out["a_rate_failing_with_probability"] = {
        str(q): {"one_family": rate_failing_with_probability(q),
                 "any_of_six_all_affected": rate_failing_with_probability(q, families=6)} for q in (0.5, 0.8, 0.95)}
    p0 = pooled_rate(ALPHA_T)
    out["pooled_null_rate"] = p0
    rows = []
    for n in (2000, 12000, 20000, 50000, 100000):
        row = {"n": n, "expected": n * p0, "band_99_two_sided": central_band(n, p0, 0.99),
               "critical_one_sided_0.005": upper_critical(n, p0, 0.005),
               "critical_one_sided_0.01": upper_critical(n, p0, 0.01),
               "critical_one_sided_0.05": upper_critical(n, p0, 0.05),
               "minutes_at_E_T1_rate": n * E_T1_SECONDS / E_T1_CAPTURES / 60.0}
        for r in (1.5, 2.0, 3.0):
            row[f"power_ratio_{r}"] = {"two_sided_0.01": power_two_sided(n, p0, r * p0, 0.99),
                                       "one_sided_0.005": power_one_sided(n, p0, r * p0, 0.005),
                                       "one_sided_0.01": power_one_sided(n, p0, r * p0, 0.01),
                                       "one_sided_0.05": power_one_sided(n, p0, r * p0, 0.05)}
        rows.append(row)
    out["b_gate_validation_power"] = rows
    out["b_n_for_power_0.80_one_sided_0.01"] = {
        str(r): next(n for n in range(2000, 400001, 1000) if power_one_sided(n, p0, r * p0, 0.01) >= 0.80)
        for r in (1.5, 2.0, 3.0)}
    out["c_two_stage"] = [best_two_stage(12000, n2, p0, 0.01, 2.0) for n2 in (12000, 24000, 38000)]
    for d in out["c_two_stage"]:
        d["power_ratio_1.5"] = two_stage(d["n1"], d["n2"], p0, d["accept1"], d["reject1"], d["reject2"],
                                         1.5 * p0)["reject"]
        d["power_ratio_3"] = two_stage(d["n1"], d["n2"], p0, d["accept1"], d["reject1"], d["reject2"],
                                       3.0 * p0)["reject"]
    defects = {"scale": {"scale": defect_doubling("scale")}, "nu_true": {"nu_true": defect_doubling("nu_true")},
               "contamination": {"contamination": defect_doubling("contamination")}}
    out["c_defects_that_double_the_rate_at_alpha_T"] = {k: list(v.values())[0] for k, v in defects.items()}
    prof = []
    for a in (0.1, 0.01, 0.001):
        q0 = pooled_rate(a)
        row = {"a": a, "null_rate": q0, "null_rate_over_a": q0 / a}
        for name, kw in defects.items():
            q1 = pooled_rate(a, **kw)
            row[name] = {"ratio": q1 / q0, **{f"power_n_{n}_two_sided_0.001": power_two_sided(n, q0, q1, 0.999)
                                              for n in (2000, 12000, 50000)}}
        prof.append(row)
    out["c_threshold_profile"] = prof
    out["q1_alpha_T"] = [
        {"alpha_T": al, "fail_one_family": 1 - pass_probability(al), "fail_any_of_six": 1 - pass_probability(al, families=6),
         "snr80_db_m31": 10 * math.log10(lambda_at_power(31, al, NU) / 2),
         "snr80_db_m4096": 10 * math.log10(lambda_at_power(4096, al, NU) / 2)}
        for al in (0.0005, 0.001, 0.0015, 0.002, 0.003)]
    out["q1_snr80_db_detection_0.01"] = {"m31": 10 * math.log10(lambda_at_power(31, 0.01, NU) / 2),
                                         "m4096": 10 * math.log10(lambda_at_power(4096, 0.01, NU) / 2)}
    out["q2_mixed_per_fit"] = {
        "three_families_at_0.001_three_at_0.002_all_pass": pass_probability(0.001, families=3)
        * pass_probability(1 - (1 - 0.001) ** 2, families=3),
        "all_six_at_two_fits": pass_probability(1 - (1 - 0.001) ** 2, families=6)}
    c = float(stats.f.isf(ALPHA_T / 49, 2, NU))
    out["q3_lambda_neg"] = [{"lambda": lam, "relative_inflation_of_one_test": float(
        stats.ncf.sf(c, 2, NU, lam) / stats.f.sf(c, 2, NU) - 1.0)} for lam in (1e-5, 1e-4, 1e-3, 1e-2, 1e-1)]
    out["q4_residual_scale"] = [
        {"m": 31, "nu": nu, "snr80_db": 10 * math.log10(lambda_at_power(31, ALPHA_T, nu) / 2)}
        for nu in (1000.0, 58.0, 28.0)]
    return out


if __name__ == "__main__":
    print(json.dumps(tables(), indent=1, default=lambda o: list(o) if isinstance(o, tuple) else float(o)))
