#!/usr/bin/env python3
"""M2.4 round 5: mathematical review of the statistical AC-RS criteria (checkpoint 19 section 6).

Design calculation only. No random number is drawn, no seed is used, no calibration or held-out population is
generated and no production code is evaluated. Every statistical number of AC-RS-7 and AC-RS-8
(docs/M2_4_PREREGISTRATION.md, Revision 2, R2-4) is computed by independent routes:
  route A  SciPy closed forms (binom, beta, f, ncf, ncx2), as round 4;
  route B  standard library only: exact binomial sums in integer arithmetic; the Clopper-Pearson passing count
           from the exact tail inequality; the noncentral-F detection probability from its Poisson-mixture series;
  route C  (Pd only) direct numerical integration over the chi-square law of the variance estimate (NumPy only).
Sections: T1 AC-RS-7 (size, power, passing count); T2 AC-RS-8 coverage; T3 detection probabilities at finite nu,
the nu -> infinity (Marcum Q) limit and the error of using it; T4 AC-RS-8 detection bands and power; T5 family-wise
error control; T6 comparison with the committed round-4 numbers; T7 provenance of the earlier result files.
The claims and tolerances were committed before this script was written
(docs/M2_4_IMPLEMENTATION_PLAN.md, R5.0, commit 0212322) and are copied below unchanged.

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python \
      scripts/research/m2_4/round5_statistics_review.py
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
import time
from fractions import Fraction
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np
from scipy import special, stats

NAME = "round5_statistics_review"

# ------------------------------------------------------------------ design constants (rounds 3 and 4, unchanged)
ALPHA = Fraction(5, 100)
FAMILIES_FP = 6
P0_FP = Fraction(1, 100)
N_FP = 2000
N_COV = 2000
FAMILIES_COV = 3
COVERAGE_NOMINAL = Fraction(95, 100)
COVERAGE_BAND = Fraction(99, 100)
N_DET = 2000
PD_BAND = Fraction(999, 1000)
P_FA = 1e-3
SNRS_DB = (6.0, 9.0, 12.0, 15.0)
NU_DET = (50, 100, 1000, 10000)
NU_LIMIT = 100000
FP_ALTERNATIVES = ("0.001", "0.002", "0.003", "0.004", "0.005")
COV_ALTERNATIVES = ("0.92", "0.93", "0.94", "0.96", "0.97", "0.98")
TARGET_POWER = 0.8

# ------------------------------------------------------------------ declared tolerances (plan R5.0, commit 0212322)
TOL = {"R5-BIN": 1e-12, "R5-CP": 0, "R5-NCF": 1e-9, "R5-QUAD": 1e-9, "R5-THR": 1e-12, "R5-LIM": 0.05,
       "R5-FWER": 0.05, "R5-REPRO": 1e-9, "R5-PROV": 0}


# ================================================================== route B: exact binomial

class ExactBinomial:
    """Binomial(n, p) with p = a/b rational: integer terms T_i = C(n, i) a^i (b - a)^(n - i), P(X = i) = T_i / b^n.
    T_{i+1} = T_i (n - i) a / ((i + 1)(b - a)) is an exact integer division. No float until the final quotient
    (Python's int / int is correctly rounded)."""

    def __init__(self, n: int, p: Fraction) -> None:
        if not 0 < p < 1:
            raise ValueError("p must lie strictly between 0 and 1")
        a, b = p.numerator, p.denominator
        self.n, self.den = n, b ** n
        t = (b - a) ** n
        cum = [t]
        for i in range(n):
            t = t * (n - i) * a
            q, r = divmod(t, (i + 1) * (b - a))
            assert r == 0
            t = q
            cum.append(cum[-1] + t)
        assert cum[-1] == self.den
        self._cum = cum

    def cdf_int(self, k: int) -> int:
        return 0 if k < 0 else self._cum[min(k, self.n)]

    def cdf(self, k: int) -> float:
        return self.cdf_int(k) / self.den

    def inside(self, lo: int, hi: int) -> float:
        return (self.cdf_int(hi) - self.cdf_int(lo - 1)) / self.den

    def outside(self, lo: int, hi: int) -> float:
        return (self.den - self.cdf_int(hi) + self.cdf_int(lo - 1)) / self.den

    def central_band(self, level: Fraction) -> tuple[int, int]:
        """lo = smallest k with P(X <= k) >= a/2; hi = smallest k with P(X > k) <= a/2 (a = 1 - level), decided
        exactly. Then P(X < lo) < a/2 and P(X > hi) <= a/2, so P(lo <= X <= hi) > level."""
        half = (1 - level) / 2
        thr = half.numerator * self.den
        lo = next(k for k in range(self.n + 1) if self._cum[k] * half.denominator >= thr)
        hi = next(k for k in range(self.n + 1) if (self.den - self._cum[k]) * half.denominator <= thr)
        return lo, hi

    def max_count_with_cdf_below(self, alpha: Fraction) -> int:
        """Largest k with P(X <= k) < alpha (exact); -1 if none."""
        k = -1
        while self._cum[k + 1] * alpha.denominator < alpha.numerator * self.den:
            k += 1
        return k


def frac(p: float | str | Fraction) -> Fraction:
    """Decimal design values (strings) as exact decimals; floats as their exact binary value."""
    return Fraction(p)


# ================================================================== route A helpers (SciPy)

def cp_upper(k: int, n: int, alpha: float) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(1 - alpha, k + 1, n - k))


def scipy_band(n: int, p: float, level: float) -> tuple[int, int]:
    return int(stats.binom.ppf((1 - level) / 2, n, p)), int(stats.binom.isf((1 - level) / 2, n, p))


def scipy_outside(n: int, p: float, lo: int, hi: int) -> float:
    return 1 - float(stats.binom.cdf(hi, n, p) - stats.binom.cdf(lo - 1, n, p))


def bisect(fun, lo: float, hi: float, target: float) -> float:
    flo = fun(lo) - target
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if (fun(mid) - target) * flo > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ================================================================== detection probability: three routes

def threshold_closed_form(nu: float) -> float:
    """P(F(2, nu) > c) = (1 + 2c/nu)^(-nu/2), hence c_nu = (nu/2)(P_FA^(-2/nu) - 1)."""
    return 0.5 * nu * math.expm1(-2.0 * math.log(P_FA) / nu)


def pd_series(lam: float, nu: float | None) -> float:
    """Route B. Pd = sum_k Poisson(k; lam/2) * P(F(2 + 2k, nu) scaled > threshold), and for integer k
    P(...) = sum_{j <= k} b_j with b_0 = P_FA, b_j = b_{j-1} q (nu/2 + j - 1)/j, q = 1 - P_FA^(2/nu)
    (negative-binomial terms). nu = None is the limit nu -> infinity: b_j = b_{j-1} t / j, t = -ln P_FA (Marcum Q)."""
    half = 0.5 * lam
    t = -math.log(P_FA)
    q = None if nu is None else -math.expm1(2.0 * math.log(P_FA) / nu)
    w = math.exp(-half)                 # Poisson weight k = 0
    b = P_FA
    inner = b
    total = w * inner
    k_max = int(half + 40.0 * math.sqrt(half + 1.0) + 80.0)
    for k in range(1, k_max + 1):
        w *= half / k
        b *= (t / k) if q is None else q * (0.5 * nu + k - 1) / k
        inner += b
        total += w * inner
    return total


_GL_X, _GL_W = np.polynomial.legendre.leggauss(24)


def marcum_tail(lam: float, x: np.ndarray) -> np.ndarray:
    """P(chi'^2_2(lam)/2 > x) = sum_k Poisson(k; lam/2) sum_{j <= k} e^-x x^j / j! (= Q_1(sqrt(lam), sqrt(2x)))."""
    half = 0.5 * lam
    k_max = int(half + 40.0 * math.sqrt(half + 1.0) + 80.0)
    term = np.exp(-x)
    inner = term.copy()
    w = math.exp(-half)
    out = w * inner
    for k in range(1, k_max + 1):
        term = term * x / k
        inner = inner + term
        w *= half / k
        out = out + w * inner
    return out


def pd_quadrature(lam: float, nu: int) -> float:
    """Route C. T = (chi'^2_2(lam)/2) / (S/nu), S ~ chi^2_nu independent of the numerator:
    Pd = int_0^inf P(chi'^2_2(lam)/2 > c s/nu) f_S(s) ds, composite 24-point Gauss-Legendre on 400 panels over
    [max(0, nu - 14 sd), nu + 22 sd], sd = sqrt(2 nu) (the omitted mass is below 1e-13)."""
    c = threshold_closed_form(nu)
    sd = math.sqrt(2.0 * nu)
    a, b = max(0.0, nu - 14.0 * sd), nu + 22.0 * sd
    edges = np.linspace(a, b, 401)
    mid, hw = 0.5 * (edges[1:] + edges[:-1]), 0.5 * (edges[1:] - edges[:-1])
    s = (mid[:, None] + hw[:, None] * _GL_X[None, :]).ravel()
    wts = (hw[:, None] * _GL_W[None, :]).ravel()
    logf = (0.5 * nu - 1.0) * np.log(s) - 0.5 * s - 0.5 * nu * math.log(2.0) - math.lgamma(0.5 * nu)
    return float(np.sum(wts * np.exp(logf) * marcum_tail(lam, c * s / nu)))


def bessel_i1(x: float) -> float:
    """I_1(x) = sum_m (x/2)^(2m+1) / (m! (m+1)!) (all terms positive)."""
    h = 0.5 * x
    term = h
    total = term
    m = 0
    while term > 1e-17 * total:
        m += 1
        term *= h * h / (m * (m + 1))
        total += term
    return total


def limit_coefficient(lam: float) -> float:
    """C(lam) in Pd(inf) - Pd(nu) = C(lam)/nu + O(nu^-2): C = t^2 e^-(t + lam/2) sqrt(lam/(2t)) I_1(sqrt(2 lam t))."""
    t = -math.log(P_FA)
    return t * t * math.exp(-(t + 0.5 * lam)) * math.sqrt(lam / (2.0 * t)) * bessel_i1(math.sqrt(2.0 * lam * t))


# ================================================================== sections

def t1_false_reports(diffs: list[float], mismatches: list[str]) -> dict[str, Any]:
    a_f = ALPHA / FAMILIES_FP
    eb0 = ExactBinomial(N_FP, P0_FP)
    k_exact = eb0.max_count_with_cdf_below(a_f)
    k_scipy = -1
    while cp_upper(k_scipy + 1, N_FP, float(a_f)) < float(P0_FP):
        k_scipy += 1
    if k_exact != k_scipy:
        mismatches.append(f"AC-RS-7 passing count: exact {k_exact}, SciPy {k_scipy}")
    size = eb0.cdf(k_exact)
    diffs.append(abs(size - float(stats.binom.cdf(k_exact, N_FP, float(P0_FP)))))
    power = {}
    for p in FP_ALTERNATIVES:
        v = ExactBinomial(N_FP, frac(p)).cdf(k_exact)
        diffs.append(abs(v - float(stats.binom.cdf(k_exact, N_FP, float(p)))))
        power[p] = v
    p80 = bisect(lambda p: float(stats.binom.cdf(k_exact, N_FP, p)), 1e-6, float(P0_FP), TARGET_POWER)
    p80_exact = ExactBinomial(N_FP, frac(p80)).cdf(k_exact)
    diffs.append(abs(p80_exact - float(stats.binom.cdf(k_exact, N_FP, p80))))
    return {
        "n_per_family": N_FP, "families": FAMILIES_FP, "alpha": float(ALPHA), "alpha_per_family": float(a_f),
        "rule": "pass iff count <= k*, k* = max{k : P(Bin(n, p0) <= k) < alpha_f} (equivalent to the one-sided "
                "Clopper-Pearson upper bound at level 1 - alpha_f being below p0)",
        "pass_iff_count_le_exact": k_exact, "pass_iff_count_le_scipy_beta": k_scipy,
        "cdf_at_k_star_exact": size, "cdf_at_k_star_plus_1_exact": eb0.cdf(k_exact + 1),
        "cp_upper_at_k_star_scipy": cp_upper(k_exact, N_FP, float(a_f)),
        "cp_upper_at_k_star_plus_1_scipy": cp_upper(k_exact + 1, N_FP, float(a_f)),
        "size_per_family_at_p0_exact": size,
        "size_per_family_at_p0_exact_fraction_of_alpha_f": size / float(a_f),
        "power_per_family_exact": power,
        "true_rate_with_power_0.8": p80, "exact_power_at_that_rate": p80_exact,
        "probability_all_six_pass": {p: power[p] ** FAMILIES_FP for p in FP_ALTERNATIVES},
    }


def t2_coverage(diffs: list[float], mismatches: list[str]) -> dict[str, Any]:
    eb = ExactBinomial(N_COV, COVERAGE_NOMINAL)
    lo, hi = eb.central_band(COVERAGE_BAND)
    band_scipy = scipy_band(N_COV, float(COVERAGE_NOMINAL), float(COVERAGE_BAND))
    if (lo, hi) != band_scipy:
        mismatches.append(f"coverage band: exact {(lo, hi)}, SciPy {band_scipy}")
    inside = eb.inside(lo, hi)
    out_exact = eb.outside(lo, hi)
    diffs.append(abs(out_exact - scipy_outside(N_COV, float(COVERAGE_NOMINAL), lo, hi)))
    rej = {}
    for p in COV_ALTERNATIVES:
        v = ExactBinomial(N_COV, frac(p)).outside(lo, hi)
        diffs.append(abs(v - scipy_outside(N_COV, float(p), lo, hi)))
        rej[p] = v
    lo80 = bisect(lambda p: scipy_outside(N_COV, p, lo, hi), 0.85, float(COVERAGE_NOMINAL), TARGET_POWER)
    hi80 = bisect(lambda p: scipy_outside(N_COV, p, lo, hi), float(COVERAGE_NOMINAL), 0.999, TARGET_POWER)
    ex = {str(p): ExactBinomial(N_COV, frac(p)).outside(lo, hi) for p in (lo80, hi80)}
    for p in (lo80, hi80):
        diffs.append(abs(ex[str(p)] - scipy_outside(N_COV, p, lo, hi)))
    return {
        "n_per_family": N_COV, "families": FAMILIES_COV, "nominal_coverage": float(COVERAGE_NOMINAL),
        "band_level": float(COVERAGE_BAND), "band_exact": [lo, hi], "band_scipy": list(band_scipy),
        "tail_below_exact": eb.cdf(lo - 1), "tail_above_exact": 1.0 - eb.cdf(hi) if hi < N_COV else 0.0,
        "probability_inside_at_nominal_exact": inside, "false_rejection_per_family_exact": out_exact,
        "P_reject_exact": rej,
        "coverage_with_power_0.8_low": lo80, "coverage_with_power_0.8_high": hi80,
        "exact_power_at_those_coverages": ex,
    }


def t3_detection_probability() -> dict[str, Any]:
    thr = []
    for nu in NU_DET + (NU_LIMIT,):
        cf, sp = threshold_closed_form(nu), float(stats.f.isf(P_FA, 2, nu))
        thr.append({"nu": nu, "closed_form": cf, "scipy_f_isf": sp, "relative_difference": abs(cf - sp) / sp})
    t = -math.log(P_FA)
    rows, limit_rows = [], []
    for snr_db in SNRS_DB:
        lam = 2.0 * 10.0 ** (snr_db / 10.0)
        pd_inf = pd_series(lam, None)
        pd_inf_scipy = float(stats.ncx2.sf(2.0 * t, 2, lam))
        coeff = limit_coefficient(lam)
        i1 = bessel_i1(math.sqrt(2.0 * lam * t))
        for nu in NU_DET:
            b = pd_series(lam, nu)
            a = float(stats.ncf.sf(threshold_closed_form(nu), 2, nu, lam))
            c = pd_quadrature(lam, nu)
            rows.append({"snr_db": snr_db, "noncentrality": lam, "nu": nu, "Pd_series_B": b, "Pd_scipy_ncf_A": a,
                         "Pd_quadrature_C": c, "abs_A_minus_B": abs(a - b), "abs_C_minus_B": abs(c - b),
                         "Pd_inf_minus_Pd": pd_inf - b, "first_order_C_over_nu": coeff / nu,
                         "first_order_relative_error": abs((pd_inf - b) - coeff / nu) / (pd_inf - b)})
        b_lim = pd_series(lam, NU_LIMIT)
        scaled = NU_LIMIT * (pd_inf - b_lim)
        limit_rows.append({"snr_db": snr_db, "noncentrality": lam, "Pd_inf_series_B": pd_inf,
                           "Pd_inf_scipy_ncx2_A": pd_inf_scipy, "abs_A_minus_B": abs(pd_inf_scipy - pd_inf),
                           "C_lambda": coeff, "bessel_I1_series": i1,
                           "bessel_I1_scipy": float(special.i1(math.sqrt(2.0 * lam * t))),
                           "nu_limit": NU_LIMIT, "Pd_at_nu_limit": b_lim, "nu_times_difference": scaled,
                           "relative_error_of_first_order_term": abs(scaled - coeff) / coeff})
    return {"P_FA": P_FA, "t_minus_ln_P_FA": t, "thresholds": thr, "rows": rows, "limit": limit_rows,
            "statistic": "T = (theta' Sigma^-1 theta / 2) / (sigma_hat^2 / sigma^2); numerator chi'^2_2(lambda)/2, "
                         "lambda = 2 SNR; nu sigma_hat^2 / sigma^2 ~ chi^2_nu independent of the numerator"}


def t4_detection_bands(t3: dict[str, Any], diffs: list[float], mismatches: list[str]) -> dict[str, Any]:
    rows = []
    inf_band: dict[float, tuple[int, int]] = {}
    variants: list[tuple[float, str, float]] = []
    for lr in t3["limit"]:
        variants.append((lr["snr_db"], "inf", lr["Pd_inf_scipy_ncx2_A"]))
        variants += [(r["snr_db"], str(r["nu"]), r["Pd_scipy_ncf_A"]) for r in t3["rows"]
                     if r["snr_db"] == lr["snr_db"]]
    # The band is defined (R2-4) at the SciPy value of Pd; route B evaluates the same binomial exactly at that float.
    for snr_db, nu, pd in variants:
        eb = ExactBinomial(N_DET, frac(pd))
        lo, hi = eb.central_band(PD_BAND)
        sb = scipy_band(N_DET, pd, float(PD_BAND))
        if (lo, hi) != sb:
            mismatches.append(f"detection band {snr_db} dB nu {nu}: exact {(lo, hi)}, SciPy {sb}")
        if nu == "inf":
            inf_band[snr_db] = (lo, hi)
        row = {"snr_db": snr_db, "nu": nu, "Pd": pd, "band_exact": [lo, hi], "band_scipy": list(sb),
               "false_rejection_exact": eb.outside(lo, hi)}
        diffs.append(abs(row["false_rejection_exact"] - scipy_outside(N_DET, pd, lo, hi)))
        for label, shift in (("Pd_minus_0.05", -0.05), ("Pd_minus_0.03", -0.03), ("Pd_plus_0.03", 0.03),
                             ("Pd_plus_0.05", 0.05)):
            p = min(max(pd + shift, 1e-12), 1 - 1e-12)
            v = ExactBinomial(N_DET, frac(p)).outside(lo, hi)
            diffs.append(abs(v - scipy_outside(N_DET, p, lo, hi)))
            row[f"P_reject_if_{label}"] = v
        if nu != "inf":
            ilo, ihi = inf_band[snr_db]
            v = eb.outside(ilo, ihi)
            diffs.append(abs(v - scipy_outside(N_DET, pd, ilo, ihi)))
            row["P_outside_nu_inf_band_for_a_correct_detector"] = v
        rows.append(row)
    return {"n_per_snr": N_DET, "band_level": float(PD_BAND), "rows": rows}


def t5_familywise(t1: dict[str, Any], t2: dict[str, Any], t4: dict[str, Any]) -> dict[str, Any]:
    s = t1["size_per_family_at_p0_exact"]
    fp = {"error_event": "a family whose true false-report rate is >= 1 % passes (false claim 'below 1 %')",
          "family_size": FAMILIES_FP, "alpha": float(ALPHA), "alpha_per_family": float(ALPHA / FAMILIES_FP),
          "size_per_family": s,
          "bonferroni_bound_any_dependence": FAMILIES_FP * s,
          "exact_if_independent_all_six_at_boundary": 1.0 - (1.0 - s) ** FAMILIES_FP,
          "bound_with_m0_true_nulls": {str(m): m * s for m in range(1, FAMILIES_FP + 1)},
          "design_bound": float(ALPHA)}
    r = t2["false_rejection_per_family_exact"]
    cov = {"error_event": "a family with true coverage 0.95 falls outside its band (false failure)",
           "family_size": FAMILIES_COV, "nominal_per_family": float(1 - COVERAGE_BAND),
           "false_rejection_per_family": r, "bonferroni_bound_any_dependence": FAMILIES_COV * r,
           "exact_if_independent": 1.0 - (1.0 - r) ** FAMILIES_COV,
           "nominal_bound": FAMILIES_COV * float(1 - COVERAGE_BAND)}
    det = {}
    for nu in ["inf"] + [str(v) for v in NU_DET]:
        rr = [row["false_rejection_exact"] for row in t4["rows"] if row["nu"] == nu]
        prod = 1.0
        for v in rr:
            prod *= 1.0 - v
        det[nu] = {"family_size": len(rr), "false_rejection_per_snr": rr, "bonferroni_bound_any_dependence": sum(rr),
                   "exact_if_independent": 1.0 - prod, "nominal_bound": len(rr) * float(1 - PD_BAND)}
    overall = {}
    for nu, d in det.items():
        bound8 = cov["bonferroni_bound_any_dependence"] + d["bonferroni_bound_any_dependence"]
        indep8 = 1.0 - (1.0 - cov["exact_if_independent"]) * (1.0 - d["exact_if_independent"])
        overall[nu] = {
            "ac_rs_8_statements": FAMILIES_COV + d["family_size"],
            "ac_rs_8_false_failure_bound_any_dependence": bound8,
            "ac_rs_8_false_failure_if_independent": indep8,
            "probability_a_correct_system_passes_all_13_statements_if_independent": {
                p: t1["probability_all_six_pass"][p] * (1.0 - indep8) for p in FP_ALTERNATIVES}}
    return {"ac_rs_7": fp, "ac_rs_8_coverage": cov, "ac_rs_8_detection": det, "held_out_step_overall": overall,
            "statistical_statements_total": FAMILIES_FP + FAMILIES_COV + len(SNRS_DB),
            "note": "AC-RS-7 controls the probability of a false PASS (the criterion claims a rate below 1 %); the "
                    "AC-RS-8 bands control the probability of a false FAILURE of a correct estimator. The two "
                    "error directions are not added into one family-wise rate."}


def t6_reproduction(t1, t2, t3, t4) -> dict[str, Any]:
    r4 = json.loads((C.RESULTS / "round4_preregistration_package.json").read_text(encoding="utf-8"))["S1_power"]
    num: list[tuple[str, float, float]] = []
    eq: list[tuple[str, Any, Any]] = []
    fp, cov, det = r4["false_reports"], r4["coverage"], r4["detection"]
    eq.append(("AC-RS-7 passing count", t1["pass_iff_count_le_exact"], fp["pass_iff_count_le"]))
    num.append(("AC-RS-7 size", t1["size_per_family_at_p0_exact"], fp["size_per_family_at_p0"]))
    num += [(f"AC-RS-7 power {p}", t1["power_per_family_exact"][p], fp["power_per_family"][p])
            for p in FP_ALTERNATIVES]
    num.append(("AC-RS-7 rate at power 0.8", t1["true_rate_with_power_0.8"], fp["true_rate_with_power_0.8"]))
    eq.append(("coverage band", t2["band_exact"], cov["band"]))
    num.append(("coverage inside", t2["probability_inside_at_nominal_exact"], cov["probability_inside_at_0.95"]))
    num += [(f"coverage P_reject {p}", t2["P_reject_exact"][p], cov["P_reject"][p]) for p in COV_ALTERNATIVES]
    pd_b = {(lr["snr_db"], "inf"): lr["Pd_inf_series_B"] for lr in t3["limit"]}
    pd_b.update({(r["snr_db"], str(r["nu"])): r["Pd_series_B"] for r in t3["rows"]})
    mine = {(r["snr_db"], r["nu"]): r for r in t4["rows"]}
    for old in det["rows"]:
        key = (old["snr_db"], old["nu"])
        new = mine[key]
        num.append((f"Pd {key}", pd_b[key], old["Pd_theory"]))
        eq.append((f"detection band {key}", new["band_exact"], old["band"]))
        for lab in ("Pd_minus_0.05", "Pd_minus_0.03", "Pd_plus_0.03"):
            num.append((f"P_reject {lab} {key}", new[f"P_reject_if_{lab}"], old[f"P_reject_if_{lab}"]))
        if "P_outside_chi_square_band_if_true_Pd_is_this" in old:
            num.append((f"P outside inf band {key}", new["P_outside_nu_inf_band_for_a_correct_detector"],
                        old["P_outside_chi_square_band_if_true_Pd_is_this"]))
    worst = max(num, key=lambda x: abs(x[1] - x[2]))
    return {"numbers_compared": len(num), "discrete_items_compared": len(eq),
            "discrete_mismatches": [e[0] for e in eq if list(np.atleast_1d(e[1])) != list(np.atleast_1d(e[2]))],
            "max_abs_difference": abs(worst[1] - worst[2]), "worst_item": worst[0]}


def _earlier_results() -> dict[str, str]:
    files = sorted(p for p in C.RESULTS.glob("*.json") if p.name != f"{NAME}.json")
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def _committed(name: str) -> str | None:
    try:
        blob = subprocess.run(["git", "-C", str(C.ROOT), "show", f"HEAD:results/research/m2_4/{name}"],
                              capture_output=True, check=True).stdout
    except subprocess.CalledProcessError:
        return None
    return hashlib.sha256(blob).hexdigest()


def main() -> None:
    t0 = time.perf_counter()
    before = _earlier_results()
    diffs: list[float] = []
    mismatches: list[str] = []
    t1 = t1_false_reports(diffs, mismatches)
    t2 = t2_coverage(diffs, mismatches)
    t3 = t3_detection_probability()
    t4 = t4_detection_bands(t3, diffs, mismatches)
    t5 = t5_familywise(t1, t2, t4)
    t6 = t6_reproduction(t1, t2, t3, t4)
    after = _earlier_results()
    changed = [n for n in before if before[n] != after.get(n) or _committed(n) != before[n]]
    payload: dict[str, Any] = {
        "purpose": __doc__.splitlines()[0], "declared_tolerances": TOL,
        "T1_ac_rs_7": t1, "T2_ac_rs_8_coverage": t2, "T3_detection_probability": t3, "T4_detection_bands": t4,
        "T5_familywise": t5, "T6_round4_reproduction": t6,
        "T7_provenance": {"earlier_results_sha256": before, "changed_or_uncommitted": changed},
        "route_A_vs_B_binomial": {"probabilities_compared": len(diffs), "max_abs_difference": max(diffs),
                                  "discrete_mismatches": mismatches},
    }
    claims = [
        C.claim("R5-BIN", "exact binomial sums equal SciPy for every probability used", "max |A - B|",
                max(diffs), TOL["R5-BIN"], n=len(diffs)),
        C.claim("R5-CP", "passing count and band limits: exact route equals SciPy", "mismatches",
                len(mismatches), TOL["R5-CP"]),
        C.claim("R5-NCF", "noncentral-F Pd: SciPy ncf equals the Poisson-mixture series", "max |Pd_A - Pd_B|",
                max(r["abs_A_minus_B"] for r in t3["rows"]), TOL["R5-NCF"]),
        C.claim("R5-QUAD", "noncentral-F Pd: numerical integration equals the series", "max |Pd_C - Pd_B|",
                max(r["abs_C_minus_B"] for r in t3["rows"]), TOL["R5-QUAD"]),
        C.claim("R5-THR", "closed-form F(2, nu) threshold equals SciPy f.isf", "max relative difference",
                max(r["relative_difference"] for r in t3["thresholds"]), TOL["R5-THR"]),
        C.claim("R5-LIM", "first-order term of the nu -> infinity expansion at nu = 1e5",
                "max relative error of C(lambda)", max(r["relative_error_of_first_order_term"] for r in t3["limit"]),
                TOL["R5-LIM"]),
        C.claim("R5-FWER", "AC-RS-7 family-wise size at p = 0.01 (Bonferroni bound, exact size)", "6 x size",
                t5["ac_rs_7"]["bonferroni_bound_any_dependence"], TOL["R5-FWER"]),
        C.claim("R5-REPRO", "independent route reproduces the committed round-4 S1 numbers",
                "max |B - round 4| (discrete mismatches added as 1 each)",
                t6["max_abs_difference"] + len(t6["discrete_mismatches"]), TOL["R5-REPRO"]),
        C.claim("R5-PROV", "earlier result files unchanged", "files changed", len(changed), TOL["R5-PROV"]),
    ]
    payload["claims"] = claims
    payload["status"] = "design calculation; no data, no seed, no production code"
    payload["provenance"] = C.provenance(f"{NAME}.py", t0)
    C.write_result(NAME, payload)
    C.summarise(NAME, claims)
    print(f"  {sum(c['verified'] for c in claims)} of {len(claims)} claims verified; "
          f"{time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    main()
