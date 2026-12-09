"""Deterministic numbers of docs/M2_5_A3_REVISION_5.md (no random number; not evidence for any criterion).

For each of the 18 A3(a, b) families, from the exact law of the estimator (design note, section 1.1; the family
parameters lambda, w_T, D and the noise-bin non-centrality are read from results/m2.5/a3_bias/analytic.json):

  same-capture e (R4-5), the logarithmic variant e_L, the cross-capture e_x (R5-2): mean, sd (and kurtosis of e);
  the coverage of P_hat +/- z c SE for c in SE_FACTORS (a planted misstatement of the standard error by c);
  at n = 2000: P(|t| > 3.2) and P(|t| > 1.96) for each statistic, the probability that A3(a) rejects the family for
  each c, the power of t_cross against an additive bias b SE_0 for b in BIASES, the power of a dispersion rule.

Usage: python scripts/m2_5/a3_revision5_analysis.py   (writes results/m2.5/a3_revision5/analytic.json once)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import scipy
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "results" / "m2.5" / "a3_bias" / "analytic.json"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "results" / "m2.5" / "a3_revision5" / "analytic.json"
Z95 = float(stats.norm.ppf(0.975))
N, T_LIMIT, T_AUX, REGION = 2000, 3.2, 1.96, (1870, 1928)
SE_FACTORS = (0.90, 0.95, 1.0, 1.05, 1.10)
BIASES = (0.05, 0.075, 0.1)


def _gl(a: float, b: float, m: int) -> tuple[np.ndarray, np.ndarray]:
    x, w = np.polynomial.legendre.leggauss(m)
    return 0.5 * (b - a) * x + 0.5 * (b + a), 0.5 * (b - a) * w


def _s_nodes(d: float, nc: float, m: int = 96) -> tuple[np.ndarray, np.ndarray]:
    mean, sd = d + nc, math.sqrt(2.0 * d + 4.0 * nc)
    y, wy = _gl(mean - 10.0 * sd, mean + 10.0 * sd, m)
    return y / d, wy * (stats.chi2.pdf(y, d) if nc == 0.0 else stats.ncx2.pdf(y, d, nc))


def moments(lam: float, w: float, d: float, nc: float) -> dict[str, float]:
    s, ps = _s_nodes(d, nc)
    v0 = 2.0 * w + 4.0 * lam
    x, wx = _gl(max(0.0, w + lam - 12.0 * math.sqrt(v0)), w + lam + 12.0 * math.sqrt(v0), 3000)
    p = (wx * stats.ncx2.pdf(x, w, lam))[:, None] * ps[None, :]
    x, s = x[:, None], s[None, :]
    ph = x - w * s
    dl = ph - lam
    se = s * np.sqrt(2.0 * w + 4.0 * np.maximum(x / s - w, 0.0) + 2.0 * w * w / d)
    e = dl / se
    m1 = float((p * e).sum())
    var = float((p * e * e).sum()) - m1 * m1
    el = ph * np.log(ph / lam) / se
    l1 = float((p * el).sum())
    ed, ed2 = float((p * dl).sum()), float((p * dl * dl).sum())
    ei, ei2 = float((p / se).sum()), float((p / se ** 2).sum())
    se0 = math.sqrt(v0 + 2.0 * w * w / d)
    out = {"mass": float(p.sum()), "same_capture": {"mean": m1, "sd": math.sqrt(var),
                                                   "kurtosis": float((p * (e - m1) ** 4).sum()) / var ** 2},
           "log": {"mean": l1, "sd": math.sqrt(float((p * el * el).sum()) - l1 * l1)},
           "cross": {"mean": ed * ei, "sd": math.sqrt(ed2 * ei2 - (ed * ei) ** 2)},
           "estimator_bias_over_se0": ed / se0, "variance_over_vc": (ed2 - ed * ed) / se0 ** 2,
           "mean_se2_over_vc": float((p * se * se).sum()) / se0 ** 2,
           "cv_of_se": math.sqrt(max(float((p * se * se).sum()) - float((p * se).sum()) ** 2, 0.0))
           / float((p * se).sum()), "cross_with_bias": {}}
    for b in BIASES:                               # e_x of the estimate P_hat + b SE_0
        mb = (ed + b * se0) * ei
        vb = (ed2 + 2.0 * b * se0 * ed + (b * se0) ** 2) * ei2 - mb * mb
        out["cross_with_bias"][str(b)] = {"mean": mb, "sd": math.sqrt(vb)}
    return out


def coverage(lam: float, w: float, d: float, nc: float, zz: float) -> float:
    """P(|P_hat - P_h| <= zz SE): the x-interval in closed form for each s, non-central chi-square cdf."""
    s, ps = _s_nodes(d, nc)
    c = 2.0 * w + 2.0 * w * w / d
    z2 = zz * zz
    b = 2.0 * lam * s + 4.0 * z2 * s * s
    disc = np.sqrt(b * b - 4.0 * s * s * (lam * lam - z2 * s * s * c))
    v_lo, v_hi = (b - disc) / (2.0 * s * s), (b + disc) / (2.0 * s * s)
    v_lo = np.where(v_lo < 0.0, np.minimum(lam / s - zz * math.sqrt(c), 0.0), v_lo)
    x_lo, x_hi = np.maximum(s * (v_lo + w), 0.0), s * (v_hi + w)
    return float(np.sum(ps * (stats.ncx2.cdf(x_hi, w, lam) - stats.ncx2.cdf(x_lo, w, lam))))


def p_abs_t_above(limit: float, mean: float, sd: float, n: int = N) -> float:
    nc = math.sqrt(n) * mean / sd
    return float(stats.nct.sf(limit, n - 1, nc) + stats.nct.cdf(-limit, n - 1, nc))


def p_region_rejects(p: float, n: int = N) -> float:
    return float(stats.binom.cdf(REGION[0] - 1, n, p) + stats.binom.sf(REGION[1], n, p))


def main() -> int:
    src = json.loads(SOURCE.read_text(encoding="utf-8"))["families"]
    rows = []
    for f in src:
        lam, w, d, nc = f["lambda"], f["w_tested"], f["noise_dof"], f["noise_free"]["noise_bin_noncentrality"]
        m = moments(lam, w, d, nc)
        cov = {str(c): coverage(lam, w, d, nc, Z95 * c) for c in SE_FACTORS}
        if abs(cov["1.0"] - f["coverage_exact"]) > 1e-12 or abs(m["same_capture"]["mean"] - f["exact"]["mean_e"]) > 1e-12:
            raise SystemExit(f"{f['name']}: does not reproduce the round-10 analysis")
        row = {"name": f["name"], "device": f["device"], "snr": f["snr"], "n_samples": f["n_samples"], "lambda": lam,
               "w_tested": w, "noise_dof": d, "noise_bin_noncentrality": nc, **m, "coverage_by_se_factor": cov,
               "n2000": {
                   "p_abs_t_above_3.2": {k: p_abs_t_above(T_LIMIT, m[k]["mean"], m[k]["sd"])
                                         for k in ("same_capture", "log", "cross")},
                   "p_abs_t_cross_above_1.96": p_abs_t_above(T_AUX, m["cross"]["mean"], m["cross"]["sd"]),
                   "p_abs_t_centred_above_3.2_by_se_factor": {      # R5-1: e / c - mu_f
                       str(c): p_abs_t_above(T_LIMIT, m["same_capture"]["mean"] * (1.0 - c), m["same_capture"]["sd"])
                       for c in SE_FACTORS},
                   "p_A3a_rejects_by_se_factor": {c: p_region_rejects(p) for c, p in cov.items()},
                   "p_abs_t_cross_above_3.2_by_bias": {b: p_abs_t_above(T_LIMIT, v["mean"], v["sd"])
                                                       for b, v in m["cross_with_bias"].items()}}}
        disp = {}
        sdl = math.sqrt((m["same_capture"]["kurtosis"] - 1.0) / (4.0 * N))     # sd of ln sd(e), n = 2000
        zc = float(stats.norm.ppf(1.0 - 0.025 / 18 / 2.0))
        for c in SE_FACTORS:
            sh = -math.log(c) / sdl
            disp[str(c)] = float(stats.norm.sf(zc - sh) + stats.norm.cdf(-zc - sh))
        row["n2000"]["dispersion_rule_familywise_0.025"] = {
            "limits_on_sd_e_over_expected": [math.exp(-zc * sdl), math.exp(zc * sdl)], "p_rejects_by_se_factor": disp}
        rows.append(row)
        print(f"{f['name'][10:]:44s} E[e]={m['same_capture']['mean']:+.5f} E[e_L]={m['log']['mean']:+.1e} "
              f"E[e_x]={m['cross']['mean']:+.1e} sd_x={m['cross']['sd']:.5f} cov " +
              " ".join(f"{v:.4f}" for v in cov.values()), flush=True)

    def all18(get):
        return math.prod(1.0 - get(r) for r in rows)
    summary = {
        "p_pass_A3b_all_18": {k: all18(lambda r, k=k: r["n2000"]["p_abs_t_above_3.2"][k])
                              for k in ("same_capture", "log", "cross")},
        "p_pass_A3b_all_18_if_mean_zero": (1.0 - 2.0 * float(stats.t.sf(T_LIMIT, N - 1))) ** 18,
        "per_family_type_I_if_mean_zero": 2.0 * float(stats.t.sf(T_LIMIT, N - 1)),
        "A3a_by_se_factor": {str(c): {
            "per_family_min": min(r["n2000"]["p_A3a_rejects_by_se_factor"][str(c)] for r in rows),
            "per_family_max": max(r["n2000"]["p_A3a_rejects_by_se_factor"][str(c)] for r in rows),
            "at_least_one_of_18": 1.0 - all18(lambda r, c=c: r["n2000"]["p_A3a_rejects_by_se_factor"][str(c)])}
            for c in SE_FACTORS},
        "centred_t_R5_1_at_least_one_of_18_by_se_factor": {
            str(c): 1.0 - all18(lambda r, c=c: r["n2000"]["p_abs_t_centred_above_3.2_by_se_factor"][str(c)])
            for c in SE_FACTORS},
        "t_cross_power_by_bias_min_max": {str(b): [
            min(r["n2000"]["p_abs_t_cross_above_3.2_by_bias"][str(b)] for r in rows),
            max(r["n2000"]["p_abs_t_cross_above_3.2_by_bias"][str(b)] for r in rows)] for b in BIASES},
        "dispersion_rule_by_se_factor_min_max": {str(c): [
            min(r["n2000"]["dispersion_rule_familywise_0.025"]["p_rejects_by_se_factor"][str(c)] for r in rows),
            max(r["n2000"]["dispersion_rule_familywise_0.025"]["p_rejects_by_se_factor"][str(c)] for r in rows)]
            for c in SE_FACTORS},
        "t_statistics_are_exactly_invariant_to_a_constant_factor_on_the_se": True}
    rec = {"content": "A3 Revision 5: exact moments of the candidate statistics and the stated pass probabilities and "
                      "powers (deterministic; no random number; not evidence for any criterion)",
           "model": __doc__.split("Usage")[0].strip(), "n": N, "t_limit": T_LIMIT, "A3a_region": list(REGION),
           "families": rows, "summary": summary,
           "environment": {"numpy": np.__version__, "scipy": scipy.__version__}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
