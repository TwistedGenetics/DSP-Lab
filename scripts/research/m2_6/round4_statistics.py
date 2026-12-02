"""M2.6 research, round 4 (checkpoint 18 section 6): statistics and estimator uncertainty of the known-frequency
weighted least-squares (WLS) line estimator. Exploratory research, NOT pre-registered evidence.

Every prediction comes from the independent reference ``dsp_lab.reference.estimators`` (M2.6) or is written here with
SciPy (allowed in scripts, never in a reference). Production code is not imported.

Questions (results in results/research/m2_6/round4_statistics.json):

C  Coloured-noise covariance. How wrong is the white-noise covariance under a known coloured noise covariance, and is
   the ratio PSD(line)/mean PSD an adequate description? What per-frequency noise reference is practical, with what
   degrees of freedom and validity limits?
A  Exact residual projection. Is the residual on the complement of [X, WX] exactly chi^2_{N-rank} and independent of
   theta_hat for any weights (brute force, Monte Carlo)? What does it cost in power against the Satterthwaite route?
W  Non-coherent weighting. A decision rule (input: level and spacing of the possible unmodelled content; output: the
   weighting) and its trade-off table.
V  Effective degrees of freedom. Accuracy of the Satterthwaite route at small N - 2p (exact coverage, including the
   theta_hat-residual dependence); is the evaluation-layer rule N - 2p >= 50 justified; errors at 20, 50 and 100.
L  Low SNR. Coverage maps of amplitude (delta and Rice inversion; sigma known and estimated) and phase (delta and
   projected) intervals against SNR; the SNR beyond which each stays within 0.95 +- 0.005.
D  Overlapping components. Pd and false-alarm probability of the C19 unknown-phase test with two modelled lines at
   canonical correlation 0.5-0.95, with a modelled frequency slightly wrong, and with one unmodelled nearby line;
   where detection must be withheld.

Seed root 6720007954351585845 = int(SHA-256(SEED_LABEL)[:16 hex], 16) mod 2^63; this script uses
SeedSequence(root, spawn_key=(2, section, ...)); the tests use spawn_key (1, k). Exploratory, not pre-registered.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round4_statistics.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: several processes share a 2-CPU machine

import hashlib  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402

import numpy as np  # noqa: E402
import scipy.signal  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import RESULTS, write_json  # noqa: E402

from dsp_lab.reference import estimators as E  # noqa: E402

SEED_LABEL = ("DSP-LAB M2.6 research round 4 statistics and estimator uncertainty (checkpoint 18; exploratory, "
              "not pre-registered)")
SEED_ROOT = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63)
SPENT = {2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
         424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
         1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
         1309319215251134699, 569177142998195345, 3476959494557341653}
RESERVED = {837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906, 8456843351981038264,
            1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
            491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
            7232007805453073452, 6276149275515170723}
assert SEED_ROOT == 6720007954351585845 and SEED_ROOT not in SPENT | RESERVED

LEVEL = 0.95
Z = scipy.stats.norm.ppf(0.975)
NU4 = [F(0), F(1337, 10000), F(2711, 10000), F(41, 100)]       # DC + three interior lines (round 3), p = 7
P4 = 7


def rng(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence(SEED_ROOT, spawn_key=(2, *key)))


def cp(k: int, n: int, level: float = 0.95) -> list[float]:
    a = 1 - level
    lo = scipy.stats.beta.ppf(a / 2, k, n - k + 1) if k > 0 else 0.0
    hi = scipy.stats.beta.ppf(1 - a / 2, k + 1, n - k) if k < n else 1.0
    return [float(lo), float(hi)]


def mc_rate(hits: int, n: int) -> dict:
    p = hits / n
    return {"rate": p, "trials": n, "mc_se": math.sqrt(max(p * (1 - p), 1e-12) / n), "cp95": cp(hits, n)}


def ar1(g: np.random.Generator, phi: float, n: int, trials: int) -> np.ndarray:
    u = g.standard_normal((trials, n))
    u[:, 0] /= math.sqrt(1 - phi * phi)
    return scipy.signal.lfilter([1.0], [1.0, -phi], u, axis=1)


def estimator(n: int, freqs, w):
    X = E.design_matrix(n, 1, freqs)
    ww = E.weights(w, n) if isinstance(w, str) else E.weights(w[0], n, **w[1])
    B = np.linalg.solve(X.T @ (X * ww[:, None]), (X * ww[:, None]).T)
    return X, ww, B


def log(msg: str) -> None:
    print(msg, flush=True)


# =============================================================================================== C coloured noise
def section_c() -> dict:
    t0 = time.perf_counter()
    out: dict = {"question": "C: exact covariance B C B' under coloured noise against the white-noise prediction; the "
                             "PSD(line)/mean-PSD description; a per-frequency segment noise reference"}
    lines = [F(1, 1000), F(837, 25600)] + NU4[1:] + [F(0)]
    names = ["nu=0.001", "nu=0.0327", "nu=0.1337", "nu=0.2711", "nu=0.41", "DC"]
    rows = []
    noises = {
        "AR1(-0.5)": E.ar1_autocovariance(4096, -0.5),
        "AR1(+0.5)": E.ar1_autocovariance(4096, 0.5),
        "AR1(+0.9)": E.ar1_autocovariance(4096, 0.9),
        "AR1(-0.9)": E.ar1_autocovariance(4096, -0.9),
        "AR1(+0.99)": E.ar1_autocovariance(4096, 0.99),
    }
    psd = {
        "AR1(-0.5)": lambda v: E.ar1_psd(v, -0.5), "AR1(+0.5)": lambda v: E.ar1_psd(v, 0.5),
        "AR1(+0.9)": lambda v: E.ar1_psd(v, 0.9), "AR1(-0.9)": lambda v: E.ar1_psd(v, -0.9),
        "AR1(+0.99)": lambda v: E.ar1_psd(v, 0.99),
    }
    for noise, r in noises.items():
        for n in (256, 4096):
            for w in ("rectangular", "hann", "blackman_harris4"):
                Vc = E.wls_covariance_coloured(n, 1, lines, w, r[:n])
                Vw = E.wls_covariance(n, 1, lines, w, float(r[0]))
                lay = E.coefficient_layout(1, lines)
                ratio = np.diag(Vc) / np.diag(Vw)
                for k, nm in enumerate(names):
                    idx = [i for i, (ln, _) in enumerate(lay) if ln == k]
                    rv = float(np.max(ratio[idx]))
                    pr = float(psd[noise](float(lines[k]))) / float(r[0])
                    cov = 2 * scipy.stats.norm.cdf(Z / math.sqrt(rv)) - 1
                    rows.append({"noise": noise, "N": n, "weighting": w, "line": nm, "true_over_white": rv,
                                 "psd_over_mean_psd": pr, "rel_error_of_psd_rule": rv / pr - 1,
                                 "coverage_white_interval_sigma_known": cov})
    out["covariance_ratio_table"] = rows
    worst = {}
    for w in ("rectangular", "hann", "blackman_harris4"):
        for n in (256, 4096):
            far = [nm for nm, nu in zip(names, lines) if 4 <= float(nu) * n <= n / 2 - 4]
            sel = [r_ for r_ in rows if r_["weighting"] == w and r_["N"] == n and r_["line"] in far]
            worst[f"{w} N={n}"] = {"lines_at_least_4_bins_from_0_and_fs/2": far,
                                   "worst_abs_rel_error": max(abs(r_["rel_error_of_psd_rule"]) for r_ in sel)}
    out["psd_rule_worst_rel_error"] = worst
    for r_ in rows:
        if r_["N"] in (256, 4096) and r_["weighting"] in ("hann", "rectangular") and r_["noise"] == "AR1(+0.9)":
            log(f"  C-1 {r_['noise']:10s} {r_['weighting']:11s} N={r_['N']:4d} {r_['line']:9s} true/white {r_['true_over_white']:9.4f} "
                f"PSD ratio {r_['psd_over_mean_psd']:9.4f} coverage(white) {r_['coverage_white_interval_sigma_known']:.4f}")
    for k, v in worst.items():
        log(f"  C-1 worst |true/white / PSD ratio - 1| over AR(1) cases, lines >= 4 bins from 0 and fs/2, {k}: "
            f"{v['worst_abs_rel_error']:.3g}")

    # C-2 segment noise reference: dof and validity
    seg = []
    for phi in (0.0, 0.5, 0.9, 0.99):
        for n in (256, 1024):
            for w in ("rectangular", "hann"):
                for K in (4, 16):
                    r = E.ar1_autocovariance(K * n, phi) if phi else np.r_[1.0, np.zeros(K * n - 1)]
                    for li, nm in ((5, "DC"), (0, "nu=0.001"), (1, "nu=0.0327"), (2, "nu=0.1337"), (4, "nu=0.41")):
                        law = E.segment_reference_law(n, 1, lines, w, r, K, li)
                        seg.append({"phi": phi, "N": n, "weighting": w, "K": K, "line": nm,
                                    "nominal_dof": law.nominal_dof, "satterthwaite_dof": law.satterthwaite_dof,
                                    "dof_fraction": law.satterthwaite_dof / law.nominal_dof,
                                    "anisotropy": law.anisotropy, "adjacent_correlation": law.adjacent_correlation})
    out["segment_reference_dof_table"] = seg
    for s in seg:
        if s["K"] == 16 and s["N"] == 256 and s["phi"] in (0.9, 0.99):
            log(f"  C-2 phi {s['phi']:4} N=256 K=16 {s['weighting']:11s} {s['line']:9s} nu {s['satterthwaite_dof']:6.2f}"
                f" / {s['nominal_dof']:3d}  aniso {s['anisotropy']:.2e}  adj.corr {s['adjacent_correlation']:.2e}")

    # C-3 Monte Carlo: intervals for coefficient a of the nu = 0.0327 line (8.37 bins) under AR(1) phi = +0.9
    n, K, phi, T = 256, 8, 0.9, 3000
    X, ww, B = estimator(n, lines, "hann")
    r = E.ar1_autocovariance((K + 1) * n, phi)
    law = E.segment_reference_law(n, 1, lines, "hann", r, K, 1)
    lay = E.coefficient_layout(1, lines)
    ia = [i for i, (ln, nm) in enumerate(lay) if ln == 1 and nm == "a"][0]
    ib = ia + 1
    Vw = E.wls_covariance(n, 1, lines, "hann", float(r[0]))
    Vc = E.wls_covariance_coloured(n, 1, lines, "hann", r[:n])
    e = ar1(rng(1, 1), phi, (K + 1) * n, T).reshape(T, K + 1, n)
    th = e @ B.T                                              # T x (K+1) x p ; segment 0 = the measurement
    meas = th[:, 0, :]
    refs = th[:, 1:, :]
    s2 = np.sum(refs[:, :, [ia, ib]] ** 2, axis=(1, 2)) / (2 * K)
    tq = scipy.stats.t.ppf(0.975, law.satterthwaite_dof)
    hit_seg = int(np.sum(np.abs(meas[:, ia]) <= tq * np.sqrt(s2)))
    hit_white = int(np.sum(np.abs(meas[:, ia]) <= Z * math.sqrt(Vw[ia, ia])))
    # Hotelling T^2 from the 2 x 2 sample covariance of the K segments (exact under independence, any anisotropy)
    Sh = np.einsum("tki,tkj->tij", refs[:, :, [ia, ib]], refs[:, :, [ia, ib]]) / K
    tsq = np.einsum("ti,tij,tj->t", meas[:, [ia, ib]], np.linalg.inv(Sh), meas[:, [ia, ib]])
    fcrit = scipy.stats.f.ppf(0.95, 2, K - 1) * 2 * K / (K - 1)
    hit_hot = int(np.sum(tsq <= fcrit))
    out["segment_reference_monte_carlo"] = {
        "design": "hann, N = 256, lines DC, 0.001, 0.0327 (8.37 bins), 0.1337, 0.2711, 0.41; AR(1) phi = +0.9; "
                  "measured coefficient a of the 0.0327 line (PSD/mean PSD = %.4f); K = 8 reference segments "
                  "following the measurement" % (float(E.ar1_psd(837 / 25600, 0.9)) / float(r[0])),
        "stream": [2, 1, 1], "exact_var_over_white": float(Vc[ia, ia] / Vw[ia, ia]),
        "segment_law": {"mean_over_exact_block_mean": law.mean / (0.5 * (Vc[ia, ia] + Vc[ib, ib])),
                        "satterthwaite_dof": law.satterthwaite_dof, "nominal_dof": law.nominal_dof},
        "t_interval_segment_reference": mc_rate(hit_seg, T),
        "z_interval_white_sigma_known": mc_rate(hit_white, T),
        "predicted_white_coverage": 2 * scipy.stats.norm.cdf(Z / math.sqrt(Vc[ia, ia] / Vw[ia, ia])) - 1,
        "hotelling_region_segment_reference": mc_rate(hit_hot, T),
    }
    log(f"  C-3 MC (T={T}): segment-reference t {hit_seg / T:.4f}, Hotelling {hit_hot / T:.4f}, white sigma-known "
        f"{hit_white / T:.4f} (predicted {out['segment_reference_monte_carlo']['predicted_white_coverage']:.4f})")
    out["wall_time_s"] = round(time.perf_counter() - t0, 2)
    return out


# =============================================================================================== A exact residual
def section_a() -> dict:
    t0 = time.perf_counter()
    out: dict = {"question": "A: residual on the complement of [X, WX]: exact chi^2_{N-rank}, independent of theta_hat; "
                             "power cost against the Satterthwaite route"}
    ranks = []
    for w in ("rectangular", "hann", "blackman_harris4", ("kaiser", {"beta": 8.0})):
        for n in (32, 64, 256, 1024):
            aug = E.augmented_residual_basis(n, 1, NU4, w)
            X, ww, B = estimator(n, NU4, w)
            P = np.eye(n) - aug.basis @ aug.basis.T
            U = np.hstack([X, X * ww[:, None]])
            ranks.append({"weighting": aug_label(w), "N": n, "p": aug.p, "rank": aug.rank, "dof": aug.dof,
                          "satterthwaite_nu": E.effective_dof(n, 1, NU4, w),
                          "gap": aug.gap, "max_abs_B_P": float(np.max(np.abs(B @ P))),
                          "max_abs_P_U": float(np.max(np.abs(P @ U))), "trace_P_minus_dof": float(np.trace(P) - aug.dof)})
    out["rank_and_exactness"] = ranks
    log(f"  A-1 max |B (I - QQ')| over designs {max(r['max_abs_B_P'] for r in ranks):.2e}; "
        f"max |(I - QQ')[X, WX]| {max(r['max_abs_P_U'] for r in ranks):.2e}")
    # exact coverage of the augmented t and F procedures (Imhof), several designs
    ex = []
    for w in ("hann", "blackman_harris4"):
        for n in (24, 34, 64, 114):
            aug = E.augmented_residual_basis(n, 1, NU4, w)
            ct = scipy.stats.t.ppf(0.975, aug.dof) ** 2
            cf = scipy.stats.f.ppf(0.95, 2, aug.dof)
            vt = E.imhof_cdf(E.interval_coverage_form(n, 1, NU4, w, [3], ct, residual="augmented"))[0]
            vf = E.imhof_cdf(E.interval_coverage_form(n, 1, NU4, w, [3, 4], cf, residual="augmented"))[0]
            ex.append({"weighting": w, "N": n, "dof": aug.dof, "t_coverage_exact": vt, "F_coverage_exact": vf})
    out["exact_coverage_augmented"] = ex
    log(f"  A-2 Imhof coverage of augmented t / F: max |cov - 0.95| = "
        f"{max(max(abs(e['t_coverage_exact'] - 0.95), abs(e['F_coverage_exact'] - 0.95)) for e in ex):.2e}")
    # Monte Carlo: chi^2 law, independence, coverage
    mc = []
    for j, w in enumerate(("hann", "blackman_harris4")):
        n, T, sigma = 64, 20000, 0.1
        X, ww, B = estimator(n, NU4, w)
        aug = E.augmented_residual_basis(n, 1, NU4, w)
        g = rng(2, j)
        theta = np.array([0.2, 0.9, 0.4, 0.3, -0.4, -0.1, 0.2])
        e = sigma * g.standard_normal((T, n))
        x = e + X @ theta
        th = x @ B.T
        ra = x - (x @ aug.basis) @ aug.basis.T
        q = np.sum(ra ** 2, axis=1)
        s2 = q / aug.dof
        V = B @ B.T
        tq = scipy.stats.t.ppf(0.975, aug.dof)
        hit_t = int(np.sum(np.abs(th[:, 3] - theta[3]) <= tq * np.sqrt(s2 * V[3, 3])))
        d2 = th[:, 3:5] - theta[3:5]
        Fst = np.einsum("ti,ij,tj->t", d2, np.linalg.inv(V[3:5, 3:5]), d2) / (2 * s2)
        hit_f = int(np.sum(Fst <= scipy.stats.f.ppf(0.95, 2, aug.dof)))
        corr = float(np.max(np.abs([np.corrcoef(q, th[:, i] ** 2)[0, 1] for i in range(7)])))
        mc.append({"weighting": w, "N": n, "dof": aug.dof, "stream": [2, 2, j],
                   "ks_pvalue_chi2": float(scipy.stats.kstest(q / sigma ** 2, scipy.stats.chi2(aug.dof).cdf).pvalue),
                   "max_abs_corr_rss_vs_theta_sq": corr, "corr_4p5_se": 4.5 / math.sqrt(T),
                   "t_coverage": mc_rate(hit_t, T), "F_coverage": mc_rate(hit_f, T)})
        log(f"  A-3 MC {w:16s} N=64 dof {aug.dof}: KS p {mc[-1]['ks_pvalue_chi2']:.3f}, max|corr| {corr:.4f}, "
            f"t {hit_t / T:.4f}, F {hit_f / T:.4f}")
    out["monte_carlo"] = mc
    # power cost: dof, expected interval length and Pd of F(2, .) at fixed noncentrality
    cost = []
    for w in ("hann", "blackman_harris4"):
        for m in (10, 20, 50, 100, 200, 1000):
            n = 2 * P4 + m
            nu_s = E.effective_dof(n, 1, NU4, w)
            nu_a = E.augmented_residual_basis(n, 1, NU4, w).dof

            def c4(v):
                return math.exp(0.5 * math.log(2 / v) + math.lgamma((v + 1) / 2) - math.lgamma(v / 2))
            len_ratio = (scipy.stats.t.ppf(0.975, nu_a) * c4(nu_a)) / (scipy.stats.t.ppf(0.975, nu_s) * c4(nu_s))
            lam = _lambda_for_power(0.9, 0.01)
            pd_s = float(scipy.stats.ncf.sf(scipy.stats.f.ppf(0.99, 2, nu_s), 2, nu_s, lam))
            pd_a = float(scipy.stats.ncf.sf(scipy.stats.f.ppf(0.99, 2, nu_a), 2, nu_a, lam))
            pd_k = float(scipy.stats.ncx2.sf(scipy.stats.chi2.ppf(0.99, 2), 2, lam))
            cost.append({"weighting": w, "N_minus_2p": m, "N": n, "nu_satterthwaite": nu_s, "dof_augmented": nu_a,
                         "expected_t_interval_length_ratio_aug_over_sat": len_ratio,
                         "noncentrality": lam, "Pd_sigma_known": pd_k, "Pd_satterthwaite_F": pd_s,
                         "Pd_augmented_F": pd_a})
            log(f"  A-4 {w:16s} N-2p {m:4d}: nu_sat {nu_s:8.2f} dof_aug {nu_a:5d} length ratio {len_ratio:.4f} "
                f"Pd sigma-known {pd_k:.3f} sat {pd_s:.3f} aug {pd_a:.3f}")
    out["power_cost"] = cost
    out["power_cost_note"] = ("Pd at the noncentrality giving Pd = 0.9 with sigma known (alpha = 0.01, chi^2_2); "
                              "Satterthwaite Pd uses the approximate law F(2, nu), the augmented Pd is exact")
    out["wall_time_s"] = round(time.perf_counter() - t0, 2)
    return out


def aug_label(w) -> str:
    return w if isinstance(w, str) else f"{w[0]}({','.join(f'{k}={v}' for k, v in w[1].items())})"


def _lambda_for_power(pd: float, alpha: float) -> float:
    c = scipy.stats.chi2.ppf(1 - alpha, 2)
    lo, hi = 0.0, 200.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if scipy.stats.ncx2.sf(c, 2, mid) < pd:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# =============================================================================================== W weighting rule
def section_w() -> dict:
    t0 = time.perf_counter()
    out: dict = {"question": "W: decision rule for the weighting of a non-coherent line fit from the level and "
                             "spacing of possible unmodelled content"}
    src = RESULTS / "round3_windows.json"
    r3 = json.loads(src.read_text(encoding="utf-8"))
    out["input"] = {"file": "results/research/m2_6/round3_windows.json",
                    "file_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
                    "script_sha256": r3["provenance"]["script_sha256"],
                    "note": "bias envelope (worst over position and phase, max over spacings >= d) and variance "
                            "ratios at N = 4096, computed in round 3 by the same reference; spot-checked below"}
    labels = ["rectangular", "tukey(0.25)", "tukey(0.5)", "hann", "kaiser(8)", "blackman_harris4"]
    vr = {k: r3["variance_ratio"][k]["var_ratio_vs_rectangular_by_N"]["4096"] for k in labels}
    env = {k: (np.array(r3["bias_unmodelled_line"][k]["d_bins"]), np.array(r3["bias_unmodelled_line"][k]["envelope_db"]))
           for k in labels}

    def env_at(k, d):
        dg, e = env[k]
        return float(e[np.argmin(np.abs(dg - d))])

    D = (1.5, 2, 3, 4, 6, 8, 10, 15, 20, 30, 50, 100, 200)
    QDB = (-20, 0, 20, 40, 60, 80, 100, 120)
    table = []
    for d in D:
        row = {"d_bins": d, "choice_by_q_db": {}}
        for qdb in QDB:
            q = 10 ** (qdb / 20)
            adm = [k for k in labels if 10 ** (env_at(k, d) / 20) * q / math.sqrt(vr[k]) <= E.MAX_BIAS_RATIO]
            row["choice_by_q_db"][str(qdb)] = min(adm, key=lambda k: vr[k]) if adm else "none: model it or withhold"
        row["max_q_db_per_weighting"] = {k: 20 * math.log10(E.MAX_BIAS_RATIO * math.sqrt(vr[k])) - env_at(k, d)
                                         for k in labels}
        table.append(row)
        log(f"  W-1 d {d:5}: " + " ".join(f"{qdb:>4}:{row['choice_by_q_db'][str(qdb)][:9]:9s}" for qdb in QDB))
    out["rule"] = {
        "inputs": "d = smallest spacing (bins, 1 bin = fs/N) between the line and any possibly present unmodelled "
                  "component; q = largest possible unmodelled amplitude in units of the rectangular coefficient "
                  "standard deviation, q = |c_u| / (sigma sqrt(2/N)), reported in dB (20 log10 q)",
        "criterion": "admissible if g_w(d) q / sqrt(VR_w) <= MAX_BIAS_RATIO = 0.2 (worst-case bias <= 0.2 sd: "
                     "coverage of a nominal 95 % interval >= 0.9454); choose the admissible weighting with the "
                     "smallest variance ratio VR_w; if none is admissible the component must be modelled (or the "
                     "measurement withheld)",
        "g_w": "round-3 bias envelope (largest singular value of the 2 x 2 bias block, max over spacings >= d, worst "
               "over the line's position within a bin), slightly conservative against the per-coefficient worst case",
        "variance_ratio_N4096": vr, "max_bias_ratio": E.MAX_BIAS_RATIO,
    }
    out["tradeoff_table"] = table
    # spot check with the exact rule implementation (select_weighting) at N = 4096, worst over 4 positions and a
    # sub-bin grid of spacings in [d, d + 1)
    n = 4096
    chk = []
    cands = ("rectangular", "hann", "blackman_harris4")
    for d in (4, 10):
        for k, cand in zip(("rectangular", "hann", "blackman_harris4"), cands):
            worst = 0.0
            for delta in (F(0), F(1, 4), F(37, 100), F(1, 2)):
                f0 = (F(1000) + delta) / n
                for j in range(8):
                    fu = f0 + (F(d) + F(j, 8)) / n
                    dec = E.select_weighting(n, 1, [f0], 0, [(fu, 1.0)], candidates=(cand,))
                    worst = max(worst, dec.table[0]["bias_ratio"])
            # bias_ratio per unit |c_u|/sigma; convert to the gain per unit amplitude: ratio * sd / |c_u|
            sd = math.sqrt(E.wls_covariance(n, 1, [(F(1000) + F(37, 100)) / n], cand, 1.0)[0, 0])
            g_db = 20 * math.log10(worst * sd)
            chk.append({"weighting": k, "d_bins": d, "exact_worst_per_coefficient_gain_db": g_db,
                        "round3_envelope_db": env_at(k, d)})
            log(f"  W-2 check {k:16s} d {d:3}: exact per-coefficient worst gain on [d, d+1) {g_db:7.1f} dB; "
                f"round-3 envelope {env_at(k, d):7.1f} dB")
    out["spot_check"] = chk
    out["wall_time_s"] = round(time.perf_counter() - t0, 2)
    return out


# =============================================================================================== V effective dof
def section_v() -> dict:
    t0 = time.perf_counter()
    out: dict = {"question": "V: accuracy of the Satterthwaite route at small N - 2p (exact coverage including the "
                             "theta_hat-residual dependence); origin and adequacy of N - 2p >= 50"}
    designs = {
        "p=2 (one line)": [F(1337, 10000)],
        "p=7 (DC + 3 lines)": NU4,
        "p=15 (DC + 7 lines)": [F(0)] + [F(k * 577 + 311, 10000) for k in range(7)],
    }
    rows = []
    for dname, freqs in designs.items():
        p = len(E.coefficient_layout(1, freqs))
        for w in ("hann", "blackman_harris4", ("kaiser", {"beta": 8.0})):
            for m in (10, 20, 30, 50, 100, 200):
                n = 2 * p + m
                law = E.residual_distribution(n, 1, freqs, w)
                nu = law.satterthwaite_dof
                lam = np.r_[np.ones(law.unit_multiplicity), law.extra_eigenvalues]
                qerr = {}
                for q in (0.025, 0.975):
                    xq = law.trace_b * scipy.stats.chi2.ppf(q, nu) / nu
                    qerr[str(q)] = E.imhof_cdf(lam, xq)[0] - q
                lay = E.coefficient_layout(1, freqs)
                ct = scipy.stats.t.ppf(0.975, nu) ** 2
                tcov = [E.imhof_cdf(E.interval_coverage_form(n, 1, freqs, w, [i], ct))[0] for i in range(len(lay))]
                # F(2, nu) region of the first interior line
                ib = [i for i, (ln, nm) in enumerate(lay) if nm == "b"][0]
                cf = scipy.stats.f.ppf(0.95, 2, nu)
                fcov = E.imhof_cdf(E.interval_coverage_form(n, 1, freqs, w, [ib - 1, ib], cf))[0]
                # N - p and t_{N - p}: the rectangular formula misapplied
                cnp = scipy.stats.t.ppf(0.975, n - p) ** 2 * (n - p) / law.trace_b
                tcov_np = [E.imhof_cdf(E.interval_coverage_form(n, 1, freqs, w, [i], cnp))[0] for i in range(len(lay))]
                rows.append({"design": dname, "p": p, "weighting": aug_label(w), "N_minus_2p": m, "N": n,
                             "d": law.trace_b, "nu": nu, "N_minus_p": n - p,
                             "satterthwaite_cdf_error_at_quantiles": qerr,
                             "t_coverage_exact_min": min(tcov), "t_coverage_exact_max": max(tcov),
                             "t_coverage_max_abs_error": max(abs(c - 0.95) for c in tcov),
                             "F2_coverage_exact": fcov,
                             "t_coverage_N_minus_p_max_abs_error": max(abs(c - 0.95) for c in tcov_np)})
                log(f"  V-1 {dname:20s} {aug_label(w):16s} N-2p {m:4d}: nu {nu:8.2f} CDF err {qerr['0.025']:+.1e}/"
                    f"{qerr['0.975']:+.1e}; t cov {min(tcov):.4f}-{max(tcov):.4f}; F {fcov:.4f}; N-p max err "
                    f"{rows[-1]['t_coverage_N_minus_p_max_abs_error']:.4f}")
    out["table"] = rows
    thr = {}
    for tol in (0.005, 0.002, 0.001):
        ok = [r for r in rows if all(r2["t_coverage_max_abs_error"] <= tol and abs(r2["F2_coverage_exact"] - 0.95) <= tol
                                     for r2 in rows if r2["design"] == r["design"] and r2["weighting"] == r["weighting"]
                                     and r2["N_minus_2p"] >= r["N_minus_2p"])]
        per = {}
        for r in ok:
            key = f"{r['design']} | {r['weighting']}"
            per[key] = min(per.get(key, 10 ** 9), r["N_minus_2p"])
        thr[str(tol)] = per
    out["smallest_tested_N_minus_2p_within_tolerance"] = thr
    log(f"  V-2 smallest tested N - 2p with every t and F coverage within 0.005: {thr['0.005']}")
    out["wall_time_s"] = round(time.perf_counter() - t0, 2)
    return out


# =============================================================================================== L low SNR
def _amp_cov_estimated(rho: float, nu: float | None, method: str) -> float:
    """Exact coverage (to quadrature accuracy) of the amplitude interval with s = sigma_hat, sigma_hat^2 ~ chi^2_nu/nu
    (nu None: s known). R ~ Rice(rho, 1); the Rice interval covers iff R lies between the alpha/2 and 1 - alpha/2
    quantiles of Rice(rho, s); the delta interval is R +- t s (t = t_nu, or z when s is known)."""
    if nu is None:
        gs, ws = np.array([1.0]), np.array([1.0])
        tq = Z
    else:
        u, wq = np.polynomial.legendre.leggauss(96)
        u = 0.5 * (u + 1)
        gs = np.sqrt(scipy.stats.chi2.ppf(u, nu) / nu)
        ws = 0.5 * wq
        tq = scipy.stats.t.ppf(0.975, nu)
    tot = 0.0
    for g, wgt in zip(gs, ws):
        if method == "delta":
            c = scipy.stats.rice.cdf(rho + tq * g, rho) - (scipy.stats.rice.cdf(rho - tq * g, rho) if rho > tq * g else 0)
        else:
            if rho == 0:
                hi = scipy.stats.rayleigh.ppf(0.975, scale=g)       # lower bound 0 always covers rho = 0
                c = scipy.stats.rayleigh.cdf(hi)
            else:
                lo = scipy.stats.rice.ppf(0.025, rho / g, scale=g)
                hi = scipy.stats.rice.ppf(0.975, rho / g, scale=g)
                c = scipy.stats.rice.cdf(hi, rho) - scipy.stats.rice.cdf(lo, rho)
        tot += wgt * c
    return float(tot)


def section_l() -> dict:
    t0 = time.perf_counter()
    out: dict = {"question": "L: coverage maps against SNR rho = |c|/s for amplitude (delta, Rice inversion) and phase "
                             "(delta, projected) intervals; validity thresholds within 0.95 +- 0.005"}
    grid = np.round(np.arange(0.0, 10.0001, 0.1), 2)
    amp = {}
    for nu in (None, 100, 50, 20):
        for method in ("delta", "rice"):
            key = f"{method}, " + ("s known" if nu is None else f"s estimated, nu={nu}")
            if method == "delta" and nu is None:
                cov = np.array([E.delta_method_coverage(float(r)) for r in grid])
            else:
                cov = np.array([_amp_cov_estimated(float(r), nu, method) for r in grid])
            bad = grid[np.abs(cov - 0.95) > 0.005]
            amp[key] = {"rho": grid.tolist(), "coverage": cov.tolist(),
                        "min": float(cov.min()), "rho_at_min": float(grid[cov.argmin()]),
                        "max": float(cov.max()), "rho_at_max": float(grid[cov.argmax()]),
                        "valid_from_rho_within_0p005": (round(float(bad.max()) + 0.1, 2) if bad.size else 0.0)
                        if not (bad.size and bad.max() >= grid[-1]) else None}
            log(f"  L-1 amplitude {key:32s} min {cov.min():.4f} at {grid[cov.argmin()]:4.1f}, max {cov.max():.4f}; "
                f"within +-0.005 from rho = {amp[key]['valid_from_rho_within_0p005']}")
    out["amplitude"] = amp
    # Monte Carlo check of the Rice-inversion coverage, s known and nu = 20 (vectorised: quantile acceptance region)
    mcl = []
    g = rng(3, 1)
    T = 40000
    for rho in (0.5, 2.0):
        for nu in (None, 20):
            zc = rho + g.standard_normal(T) + 1j * g.standard_normal(T)
            R = np.abs(zc)
            s = np.ones(T) if nu is None else np.sqrt(g.chisquare(nu, T) / nu)
            lo = scipy.stats.rice.ppf(0.025, rho / s, scale=s)
            hi = scipy.stats.rice.ppf(0.975, rho / s, scale=s)
            hits = int(np.sum((R >= lo) & (R <= hi)))
            pred = _amp_cov_estimated(rho, nu, "rice")
            mcl.append({"rho": rho, "nu": nu, "predicted": pred, "mc": mc_rate(hits, T), "stream": [2, 3, 1]})
            log(f"  L-2 MC Rice rho {rho} nu {nu}: {hits / T:.4f} {cp(hits, T)} predicted {pred:.4f}")
    out["amplitude_rice_monte_carlo"] = mcl
    # anisotropy (near DC/Nyquist, close lines): Rice inversion with the mean eigenvalue, Monte Carlo
    an = []
    for aniso in (0.1, 0.5, 2.0):
        for rho in (1.0, 3.0):
            l1 = 1.0
            l2 = 1.0 + aniso
            sbar = math.sqrt(0.5 * (l1 + l2))
            worst = 1.0
            for ph in (0.0, math.pi / 2):
                c = rho * sbar * np.exp(1j * ph)
                zc = c + math.sqrt(l1) * g.standard_normal(T) + 1j * math.sqrt(l2) * g.standard_normal(T)
                R = np.abs(zc)
                lo = scipy.stats.rice.ppf(0.025, rho, scale=sbar)
                hi = scipy.stats.rice.ppf(0.975, rho, scale=sbar)
                worst = min(worst, float(np.mean((R >= lo) & (R <= hi))))
            an.append({"anisotropy": aniso, "rho_over_mean_s": rho, "worst_phase_coverage": worst, "trials": T})
            log(f"  L-3 anisotropy {aniso}: rho {rho} Rice coverage (worst of 2 phases) {worst:.4f}")
    out["amplitude_rice_anisotropy_monte_carlo"] = an
    # phase
    pg = np.round(np.arange(0.0, 12.0001, 0.05), 2)
    ph = {}
    for key, method, lev in (("delta", "delta", LEVEL), ("projected chi2_2 disk", "projected", LEVEL),
                             ("arcsin(z s/|c_hat|)", "arcsin", LEVEL)):
        cov = np.array([E.phase_interval_coverage(float(r), lev, method)[0] for r in pg])
        bad = pg[np.abs(cov - 0.95) > 0.005]
        under = pg[cov < 0.945]
        ph[key] = {"rho": pg.tolist(), "coverage": cov.tolist(), "min": float(cov.min()),
                   "rho_at_min": float(pg[cov.argmin()]), "max": float(cov.max()),
                   "valid_from_rho_within_0p005": None if (bad.size and bad.max() >= pg[-1]) else
                   (round(float(bad.max()) + 0.05, 2) if bad.size else 0.0),
                   "never_below_0p945_from_rho": round(float(under.max()) + 0.05, 2) if under.size else 0.0}
        log(f"  L-4 phase {key:38s} min {cov.min():.4f} at {pg[cov.argmin()]:5.2f}, max {cov.max():.4f}; within "
            f"+-0.005 from {ph[key]['valid_from_rho_within_0p005']}; >= 0.945 from {ph[key]['never_below_0p945_from_rho']}")
    out["phase"] = ph
    out["phase_delta_min_snr_constant"] = E.PHASE_DELTA_MIN_SNR
    out["phase_arcsin_min_snr_constant"] = E.PHASE_ARCSIN_MIN_SNR
    out["wall_time_s"] = round(time.perf_counter() - t0, 2)
    return out


# =============================================================================================== D detection
def _spacing_for_rho(n, f0, w, target):
    lo, hi = 0.02, 4.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        rho = E.line_correlation(n, 1, [f0, f0 + F(mid).limit_denominator(10 ** 6) / n], w)[0, 1]
        if rho > target:
            lo = mid
        else:
            hi = mid
    s = F(0.5 * (lo + hi)).limit_denominator(10 ** 6)
    return s, float(E.line_correlation(n, 1, [f0, f0 + s / n], w)[0, 1])


def _lambda_for_false_alarm(target: float, alpha: float) -> float:
    c = scipy.stats.chi2.ppf(1 - alpha, 2)
    lo, hi = 0.0, 50.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if scipy.stats.ncx2.sf(c, 2, mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def section_d() -> dict:
    t0 = time.perf_counter()
    out: dict = {"question": "D: Pd and false alarm of the C19 unknown-phase test with overlapping components"}
    n = 256
    f0 = (F(60) + F(37, 100)) / n
    alpha, M = 0.01, 2
    lam90 = _lambda_for_power(0.9, alpha / M)
    rows = []
    for w in ("rectangular", "hann"):
        iso = E.wls_covariance(n, 1, [f0], w, 1.0)
        for target in (0.5, 0.7, 0.8, 0.9, 0.95):
            s, rho = _spacing_for_rho(n, f0, w, target)
            freqs = [f0, f0 + s / n]
            # amplitude giving Pd = 0.9 for the isolated line (sigma = 1): lambda = |c|^2 / var
            amp_iso = math.sqrt(lam90 * iso[0, 0])
            d = E.detection_probability(n, 1, freqs, w, [amp_iso, 1.0], 0, alpha=alpha, n_tests=M)
            f_ = E.detection_probability(n, 1, freqs, w, [0.0, 1.0], 0, alpha=alpha, n_tests=M)
            infl = lam90 / d.noncentrality
            # frequency mismatch of the neighbour: the true component at f1 + eps, modelled at f1; line 0 absent
            mism = {}
            for eps in (F(1, 1000), F(1, 100), F(1, 20)):
                for qdb in (20, 40, 60):
                    A = 10 ** (qdb / 20) * math.sqrt(2 / n)                   # q = |c| / (sigma sqrt(2/N))
                    worst = 0.0
                    for k in range(8):
                        dd = E.detection_probability(n, 1, freqs, w, [0.0, 0.0], 0, alpha=alpha, n_tests=M,
                                                     unmodelled=[(freqs[1] + eps / n, A * np.exp(1j * math.pi * k / 4))])
                        worst = max(worst, dd.probability)
                    mism[f"eps={float(eps)} bins, q={qdb} dB"] = worst
            rows.append({"weighting": w, "target_rho": target, "spacing_bins": float(s), "canonical_rho": rho,
                         "false_alarm_exact": f_.probability, "Pd_at_isolated_Pd90_amplitude": d.probability,
                         "snr_inflation_for_Pd90": infl, "snr_inflation_db": 10 * math.log10(infl),
                         "false_alarm_worst_with_neighbour_frequency_error": mism})
            log(f"  D-1 {w:11s} rho {rho:.3f} (s = {float(s):.4f} bins): Pfa {f_.probability:.4f}, Pd {d.probability:.3f} "
                f"(isolated 0.9), SNR x{infl:.2f} ({10 * math.log10(infl):.1f} dB) to restore; eps=0.01 bins q=40 dB "
                f"Pfa {mism['eps=0.01 bins, q=40 dB']:.3f}")
    out["both_modelled"] = rows
    out["both_modelled_note"] = ("sigma known; alpha = 0.01 family-wise over M = 2 lines (union bound); Pd at the "
                                 "amplitude that gives Pd = 0.9 for the isolated line; frequency error: the neighbour's "
                                 "true frequency is f1 + eps while the model uses f1, worst over 8 phases")
    # Monte Carlo: residual-sigma F(2, nu) test at rho = 0.95 (null and power), hann
    w = "hann"
    s, rho = _spacing_for_rho(n, f0, w, 0.95)
    freqs = [f0, f0 + s / n]
    X, ww, B = estimator(n, freqs, w)
    V = B @ B.T
    P = np.eye(n) - X @ B
    dres = float(np.trace(P.T @ P))
    nu = E.effective_dof(n, 1, freqs, w)
    T = 20000
    g = rng(4, 1)
    e = g.standard_normal((T, n))
    th = e @ B.T + np.array([0.0, 0.0, 1.0, 0.0])
    s2 = np.sum((e @ P.T) ** 2, axis=1) / dres
    stat = np.einsum("ti,ij,tj->t", th[:, :2], np.linalg.inv(V[:2, :2]), th[:, :2]) / (2 * s2)
    fa = int(np.sum(stat > scipy.stats.f.ppf(1 - alpha / M, 2, nu)))
    amp = math.sqrt(_lambda_for_power(0.9, alpha / M) * E.wls_covariance(n, 1, [f0], w, 1.0)[0, 0])
    th1 = th + np.array([amp, 0.0, 0.0, 0.0])
    stat1 = np.einsum("ti,ij,tj->t", th1[:, :2], np.linalg.inv(V[:2, :2]), th1[:, :2]) / (2 * s2)
    pdh = int(np.sum(stat1 > scipy.stats.f.ppf(1 - alpha / M, 2, nu)))
    pd_pred = E.detection_probability(n, 1, freqs, w, [amp, 1.0], 0, alpha=alpha, n_tests=M).probability
    out["residual_sigma_monte_carlo_rho_0p95"] = {
        "weighting": w, "canonical_rho": rho, "nu": nu, "stream": [2, 4, 1],
        "false_alarm": mc_rate(fa, T), "nominal": alpha / M,
        "Pd": mc_rate(pdh, T), "Pd_sigma_known_exact": pd_pred}
    log(f"  D-2 MC residual-sigma F test, rho {rho:.3f}: Pfa {fa / T:.4f} {cp(fa, T)} (nominal {alpha / M}); Pd "
        f"{pdh / T:.4f} (sigma known {pd_pred:.4f})")
    # one unmodelled nearby line: false alarm of an absent modelled line (sigma known), worst over the unmodelled
    # phase (8) and over spacings d + j/8, j = 0..7 (one sidelobe: integer spacings alone hide the leakage of
    # rectangular and hann)
    un = []
    for w in ("rectangular", "hann", "blackman_harris4"):
        for dbins in (1, 2, 4, 8, 16):
            for qdb in (0, 20, 40, 60):
                A = 10 ** (qdb / 20) * math.sqrt(2 / n)
                worst = 0.0
                for j in range(8):
                    for k in range(8):
                        dd = E.detection_probability(n, 1, [f0], w, [0.0], 0, alpha=alpha, n_tests=1,
                                                     unmodelled=[(f0 + (F(dbins) + F(j, 8)) / n,
                                                                  A * np.exp(1j * math.pi * k / 4))])
                        worst = max(worst, dd.probability)
                un.append({"weighting": w, "spacing_bins_from": dbins, "spacing_bins_to": dbins + 0.875, "q_db": qdb,
                           "false_alarm_worst": worst, "inflation_over_alpha": worst / alpha})
    out["unmodelled_neighbour"] = un
    out["unmodelled_neighbour_note"] = ("alpha = 0.01, one line tested, sigma known; q = |c_u| / (sigma sqrt(2/N)); "
                                        "worst over 8 phases and the spacings d, d + 1/8, ..., d + 7/8 bins")
    for w in ("rectangular", "hann", "blackman_harris4"):
        for qdb in (0, 20, 40, 60):
            sel = [u for u in un if u["weighting"] == w and u["q_db"] == qdb]
            log(f"  D-3 {w:16s} q {qdb:2d} dB: worst Pfa for spacing in [d, d + 7/8] " +
                " ".join(f"{u['spacing_bins_from']}:{u['false_alarm_worst']:.3f}" for u in sel))
    thr99 = scipy.stats.chi2.ppf(1 - alpha, 2)
    fab = {"note": "bias <= 0.2 sd per coefficient (MAX_BIAS_RATIO) gives a noncentrality <= 2 x 0.2^2 = 0.08",
           "alpha": alpha, "false_alarm_at_lambda_0p08": float(scipy.stats.ncx2.sf(thr99, 2, 0.08)),
           "lambda_for_false_alarm_2alpha": float(_lambda_for_false_alarm(2 * alpha, alpha))}
    out["false_alarm_at_weighting_rule_budget"] = fab
    log(f"  D-5 Pfa at the W-rule budget (lambda 0.08): {fab['false_alarm_at_lambda_0p08']:.4f}; lambda for "
        f"Pfa = 2 alpha: {fab['lambda_for_false_alarm_2alpha']:.3f}")
    # Monte Carlo check of one unmodelled cell (hann, 1.5 bins, q = 20 dB, worst phase), sigma known
    w, dbins, qdb = "hann", F(3, 2), 20
    A = 10 ** (qdb / 20) * math.sqrt(2 / n)
    best = max(range(16), key=lambda k: E.detection_probability(
        n, 1, [f0], w, [0.0], 0, alpha=alpha, unmodelled=[(f0 + dbins / n, A * np.exp(1j * math.pi * k / 8))]).probability)
    cu = A * np.exp(1j * math.pi * best / 8)
    pred = E.detection_probability(n, 1, [f0], w, [0.0], 0, alpha=alpha, unmodelled=[(f0 + dbins / n, cu)])
    X, ww, B = estimator(n, [f0], w)
    Xu = E.design_matrix(n, 1, [f0 + dbins / n])
    g = rng(4, 2)
    th = g.standard_normal((T, n)) @ B.T + B @ Xu @ np.array([cu.real, cu.imag])
    V = B @ B.T
    stat = np.einsum("ti,ij,tj->t", th, np.linalg.inv(V), th)
    hits = int(np.sum(stat > pred.threshold))
    out["unmodelled_monte_carlo"] = {"weighting": w, "spacing_bins": 1.5, "q_db": qdb, "predicted": pred.probability,
                                     "mc": mc_rate(hits, T), "stream": [2, 4, 2]}
    log(f"  D-4 MC unmodelled hann 1.5 bins q 20 dB: {hits / T:.4f} {cp(hits, T)} predicted {pred.probability:.4f}")
    out["wall_time_s"] = round(time.perf_counter() - t0, 2)
    return out


def main() -> None:
    started = time.perf_counter()
    log(f"seed root {SEED_ROOT}")
    payload = {
        "authority": "checkpoint 18 section 6 (docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_"
                     "DEVELOPMENT.txt)",
        "status": "exploratory research, NOT pre-registered evidence; no outcome is selected by re-running",
        "seed": {"label": SEED_LABEL, "root": SEED_ROOT, "streams": "SeedSequence(root, spawn_key=(2, section, ...))",
                 "refused_spent": sorted(SPENT), "refused_reserved": sorted(RESERVED)},
    }
    for name, fn in (("C_coloured_noise", section_c), ("A_exact_residual", section_a), ("W_weighting_rule", section_w),
                     ("V_effective_dof", section_v), ("L_low_snr_coverage", section_l), ("D_detection", section_d)):
        log(f"[{name}]")
        payload[name] = fn()
        log(f"  ({payload[name]['wall_time_s']} s)")
    path = write_json("round4_statistics", payload, __file__, started)
    log(f"wrote {path} in {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
