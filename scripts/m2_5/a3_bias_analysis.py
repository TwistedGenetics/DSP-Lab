"""Deterministic analysis of the A3(b) standardised error (docs/M2_5_A3_BIAS_INVESTIGATION.md, section 2).

No random number is drawn. For each of the 18 A3(a, b) families of the binding harness this script computes, from
the exact law of the estimator under white Gaussian noise on a coherent capture,

    X = sum of the tested bin powers / u   ~ non-central chi-square(w_T, lambda),  lambda = P_h / u
    Y = sum of the noise bin powers / u    ~ non-central chi-square(D, q / u)      (q = deterministic power that the
                                                                                    noise-free capture leaves in
                                                                                    the noise bins; 0 for P-a3)
    s = Y / D,  P_hat / u = X - w_T s,  SE / u = s sqrt(2 w_T + 4 max(X / s - w_T, 0) + 2 w_T^2 / D)
    e = (P_hat - P_h) / SE

the mean and standard deviation of e and the coverage of the reported interval, by Gauss-Legendre quadrature
(method A: SciPy's non-central chi-square density; method B, independent of that density: X = (sqrt(lambda) + Z)^2
+ chi-square(w_T - 1) integrated over Z and the central part), next to the delta-method formulas of the note.
It then gives the distribution of the A3(b) statistic t at n = 100 and n = 2000.

Usage: python scripts/m2_5/a3_bias_analysis.py   (writes results/m2.5/a3_bias/analytic.json once)
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "results" / "m2.5" / "a3_bias" / "analytic.json"
REHEARSAL = REPO / "results" / "m2.5" / "rehearsal" / "A3_rehearsal_5808521719385462726.json"
Z95 = float(stats.norm.ppf(0.975))


def harness():
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation", REPO / "scripts/m2_5/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _gl(a: float, b: float, m: int) -> tuple[np.ndarray, np.ndarray]:
    x, w = np.polynomial.legendre.leggauss(m)
    return 0.5 * (b - a) * x + 0.5 * (b + a), 0.5 * (b - a) * w


def _e(x, s, lam, w, d):
    """Standardised error of the production formula in units of u (x: tested sum / u, s: u_hat / u)."""
    lam_hat = np.maximum(x / s - w, 0.0)
    return (x - w * s - lam) / (s * np.sqrt(2.0 * w + 4.0 * lam_hat + 2.0 * w * w / d))


def _y_nodes(d: float, nc: float, m: int = 96):
    mean, sd = d + nc, math.sqrt(2.0 * d + 4.0 * nc)
    y, wy = _gl(mean - 10.0 * sd, mean + 10.0 * sd, m)
    pdf = stats.chi2.pdf(y, d) if nc == 0.0 else stats.ncx2.pdf(y, d, nc)
    return y / d, wy * pdf


def exact_moments(lam: float, w: float, d: float, nc_noise: float = 0.0, method: str = "A") -> dict[str, float]:
    """E[e], sd(e), E[(P_hat - P_h)]/SE_0, coverage of the 95 % interval, and the quadrature's own checks."""
    s, ps = _y_nodes(d, nc_noise)
    v0 = 2.0 * w + 4.0 * lam
    if method == "A":
        x, wx = _gl(max(0.0, w + lam - 12.0 * math.sqrt(v0)), w + lam + 12.0 * math.sqrt(v0), 3000)
        px = wx * stats.ncx2.pdf(x, w, lam)
    else:                                   # X = (sqrt(lam) + Z)^2 + C, Z standard normal, C ~ chi-square(w - 1)
        z, wz = _gl(-10.0, 10.0, 400)
        c, wc = _gl(0.0, (w - 1) + 14.0 * math.sqrt(2.0 * (w - 1)) + 40.0, 400)
        x = ((math.sqrt(lam) + z) ** 2)[:, None] + c[None, :]
        px = (wz * stats.norm.pdf(z))[:, None] * (wc * stats.chi2.pdf(c, w - 1))[None, :]
        x, px = x.ravel(), px.ravel()
    e = _e(x[:, None], s[None, :], lam, w, d)
    p = px[:, None] * ps[None, :]
    mass = float(p.sum())
    m1 = float((p * e).sum())
    m2 = float((p * e * e).sum())
    m3 = float((p * (e - m1) ** 3).sum())
    sd = math.sqrt(m2 - m1 * m1)
    se0 = math.sqrt(v0 + 2.0 * w * w / d)
    delta = float((p * (x[:, None] - w * s[None, :] - lam)).sum())
    cover = float((p * (np.abs(e) <= Z95)).sum())      # indicator: quadrature accuracy about 1e-3 (method A grid)
    return {"mean_e": m1, "sd_e": sd, "skew_e": m3 / sd ** 3, "mean_error_over_se0": delta / se0,
            "coverage_quadrature": cover, "mass": mass, "mean_x_check": float((px * x).sum()) - (w + lam)}


def coverage_exact(lam: float, w: float, d: float, nc_noise: float = 0.0) -> float:
    """P(|e| <= z) with the x-interval solved in closed form for each s and the non-central chi-square cdf."""
    s, ps = _y_nodes(d, nc_noise)
    c = 2.0 * w + 2.0 * w * w / d
    z2 = Z95 * Z95
    # (s v - lam)^2 <= z^2 s^2 (c + 4 v), v = x / s - w >= 0:  s^2 v^2 - (2 lam s + 4 z^2 s^2) v + lam^2 - z^2 s^2 c <= 0
    b = 2.0 * lam * s + 4.0 * z2 * s * s
    disc = np.sqrt(b * b - 4.0 * s * s * (lam * lam - z2 * s * s * c))
    v_lo, v_hi = (b - disc) / (2.0 * s * s), (b + disc) / (2.0 * s * s)
    neg = lam / s - Z95 * math.sqrt(c)                 # for v < 0 the SE is s sqrt(c): covered iff v >= neg
    v_lo = np.where(v_lo < 0.0, np.minimum(neg, 0.0), v_lo)
    x_lo, x_hi = np.maximum(s * (v_lo + w), 0.0), s * (v_hi + w)
    return float(np.sum(ps * (stats.ncx2.cdf(x_hi, w, lam) - stats.ncx2.cdf(x_lo, w, lam))))


def delta_method(lam: float, w: float, d: float) -> dict[str, float]:
    """Expansion of e = dlt / sqrt(Vc + 4 dlt) (dlt = error / u, noise level known) to first and second order."""
    v, vc = 2.0 * w + 4.0 * lam, 2.0 * w + 4.0 * lam + 2.0 * w * w / d
    k3 = 8.0 * (w + 3.0 * lam)                          # third cumulant of the non-central chi-square
    first = -2.0 * v / vc ** 1.5
    second = first + (6.0 * k3 / vc ** 2 - 60.0 * v * v / vc ** 3) / math.sqrt(vc)
    return {"first_order": first, "second_order": second, "leading_minus_one_over_sqrt_lambda": -1.0 / math.sqrt(lam)}


def t_fail_probability(shift_unit: float, sd: float, n: int, limit: float) -> tuple[float, float]:
    """(non-centrality, P(|t| > limit)) of the one-sample t of n values with mean shift_unit and sd ``sd``
    (normal-population approximation; the skewness of e changes the mean of t by about -skew / (2 sqrt n))."""
    nc = math.sqrt(n) * shift_unit / sd
    return nc, float(stats.nct.sf(limit, n - 1, nc) + stats.nct.cdf(-limit, n - 1, nc))


def main() -> int:
    be = harness()
    from dsp_lab import config
    reh = {f["name"]: f for f in json.loads(REHEARSAL.read_text(encoding="utf-8"))["families"]}
    fams = [f for f in be.families("A3") if f["part"] == "A3ab"]
    rows = []
    with config.use(config.load(be.CFG)):
        for fam in fams:
            prep = be.prepare(fam)
            n = fam["n_samples"]
            y, K, cyc = prep["y"], prep["K"], be.PLANS[n]
            lo, hi = math.ceil(be.BAND[0] * n / be.FS), math.floor(be.BAND[1] * n / be.FS)
            power = 2.0 * np.abs(np.fft.rfft(y) / n) ** 2
            counted = np.zeros(power.size, dtype=bool)
            counted[lo:hi + 1] = True
            counted[0] = counted[cyc] = False
            tested = np.zeros(power.size, dtype=bool)
            tested[[k * cyc for k in range(2, K + 1)]] = True
            w_c, w_t = 2.0 * counted.sum(), 2.0 * tested.sum()
            d = w_c - w_t
            u = prep["sigma"] ** 2 / n
            lam = prep["truth"] / u
            q = float(power[counted & ~tested].sum())                 # deterministic power in the noise bins
            r = be.NL.thd_plus_noise(y, be.FS, prep["f0"], be.BAND, K)  # noise-free capture through production
            a = exact_moments(lam, w_t, d, q / u, "A")
            row = {"name": fam["name"], "device": fam["device"], "snr": fam["snr"], "n_samples": n, "K": K,
                   "w_counted": w_c, "w_counted_production": r["counted_weight"], "w_tested": w_t, "noise_dof": d,
                   "noise_dof_production": r["noise_dof"], "snr_recomputed": prep["truth"] / (u * w_c),
                   "lambda": lam, "u": u, "truth": prep["truth"],
                   "noise_free": {"tested_sum_minus_truth_rel": float(power[tested].sum() - prep["truth"])
                                  / prep["truth"],
                                  "power_in_noise_bins": q, "power_in_noise_bins_over_truth": q / prep["truth"],
                                  "noise_bin_noncentrality": q / u,
                                  "p_harmonic_production_minus_truth": r["p_harmonic"] - prep["truth"],
                                  "bias_from_noise_bin_content_over_se0":
                                      -q * w_t / d / (u * math.sqrt(2 * w_t + 4 * lam + 2 * w_t * w_t / d))},
                   "exact": a, "coverage_exact": coverage_exact(lam, w_t, d, q / u),
                   "delta_method": delta_method(lam, w_t, d)}
            if fam["snr"] == 0.1 or fam["device"] == "P-a3":
                row["exact_method_B"] = exact_moments(lam, w_t, d, q / u, "B")
            for nn in (100, 2000):
                nc, pf = t_fail_probability(a["mean_e"], a["sd_e"], nn, be.A3_BIAS_T)
                row[f"t_n{nn}"] = {"noncentrality": nc, "p_abs_t_above_3.2": pf}
            lo_c, hi_c = be.PREREGISTERED_REGIONS["A3a"]
            pc = row["coverage_exact"]
            row["p_pass_A3a_n2000"] = float(stats.binom.cdf(hi_c, 2000, pc) - stats.binom.cdf(lo_c - 1, 2000, pc))
            row["rehearsal"] = {"t": reh[fam["name"]]["t"], "mean_e": reh[fam["name"]]["mean_standardised_error"],
                                "t_minus_predicted_noncentrality": reh[fam["name"]]["t"] - row["t_n100"]["noncentrality"]}
            rows.append(row)
            print(f"{fam['name']:58s} lam={lam:10.1f} E[e]={a['mean_e']:+.5f} sd={a['sd_e']:.4f} "
                  f"cov={row['coverage_exact']:.4f} nc2000={row['t_n2000']['noncentrality']:+.3f} "
                  f"pfail={row['t_n2000']['p_abs_t_above_3.2']:.4f} q/P={q / prep['truth']:.2e}", flush=True)

    # H1: how unusual is the rehearsal pattern among 18 independent families at n = 100?
    t_obs = sorted((abs(r["rehearsal"]["t"]) for r in rows), reverse=True)
    def family_probs(ncs):
        p_big = [float(stats.nct.sf(t_obs[0], 99, c) + stats.nct.cdf(-t_obs[0], 99, c)) for c in ncs]
        p_two = [float(stats.nct.sf(t_obs[1], 99, c) + stats.nct.cdf(-t_obs[1], 99, c)) for c in ncs]
        p_neg = [float(stats.nct.cdf(-t_obs[0], 99, c)) for c in ncs]
        none = math.prod(1 - p for p in p_two)
        one = sum(p * math.prod(1 - x for j, x in enumerate(p_two) if j != i) for i, p in enumerate(p_two))
        return {"p_max_abs_t_at_least_largest": 1 - math.prod(1 - p for p in p_big),
                "p_two_or_more_abs_t_at_least_second": 1 - none - one,
                "p_min_t_at_most_minus_largest": 1 - math.prod(1 - p for p in p_neg)}
    ncs100 = [r["t_n100"]["noncentrality"] for r in rows]
    resid = np.array([r["rehearsal"]["t_minus_predicted_noncentrality"] for r in rows])
    tvals = np.array([r["rehearsal"]["t"] for r in rows])
    h1 = {"largest_abs_t": t_obs[0], "second_abs_t": t_obs[1],
          "under_no_bias": family_probs([0.0] * 18), "under_exact_model": family_probs(ncs100),
          "sum_t_squared_18": float(np.sum(tvals ** 2)),
          "p_chi2_18_no_bias": float(stats.chi2.sf(np.sum(tvals ** 2) * 97 / 99, 18)),
          "sum_residual_squared_18": float(np.sum(resid ** 2)),
          "p_chi2_18_exact_model": float(stats.chi2.sf(np.sum(resid ** 2) * 97 / 99, 18)),
          "negative_t_count": int(np.sum(tvals < 0)),
          "p_sign_two_sided_no_bias": float(stats.binomtest(int(np.sum(tvals < 0)), 18, 0.5).pvalue),
          "note": "chi-square approximations use t^2 * 97/99 (variance of t_99 is 99/97); the pattern (which cells, "
                  "which statistic) was chosen after seeing the data, so these probabilities are post hoc"}
    p_fail = [r["t_n2000"]["p_abs_t_above_3.2"] for r in rows]
    p0 = float(2 * stats.t.sf(be.A3_BIAS_T, 1999))
    summary = {"p_pass_A3b_all_18_n2000_exact_model": math.prod(1 - p for p in p_fail),
               "p_pass_A3b_all_18_n2000_if_unbiased": (1 - p0) ** 18,
               "per_family_type_I_if_unbiased": p0,
               "p_fail_A3b_by_cell": {r["name"]: r["t_n2000"]["p_abs_t_above_3.2"] for r in rows},
               "p_pass_A3a_all_18_n2000_exact_model": math.prod(r["p_pass_A3a_n2000"] for r in rows),
               "p_pass_A3b_both_phases": math.prod(1 - p for p in p_fail) ** 2,
               "if_bias_equalled_rehearsal_mean": {
                   r["name"]: t_fail_probability(r["rehearsal"]["mean_e"], 1.0, 2000, be.A3_BIAS_T)[1]
                   for r in rows if r["device"].startswith("tanh") and r["snr"] == 0.1}}
    rec = {"content": "A3(b) standardised error: exact expectation under the estimator's law (deterministic; no "
                      "random number; not evidence for any criterion)",
           "model": __doc__.split("Usage")[0].strip(), "families": rows, "h1_rehearsal_pattern": h1,
           "summary": summary, "environment": be.environment()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(be._jsonable(rec), indent=1) + "\n")
    print(json.dumps(h1, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if not isinstance(v, dict)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
