"""M2.6 research, round 3 (checkpoint 17 §5; contract question CQ-3): effective degrees of freedom of a residual-based
noise estimate for the known-frequency weighted least-squares (WLS) line estimator, and the confidence-interval
limitations that follow.

Every prediction comes from the independent reference ``dsp_lab.reference.estimators`` (M2.6, CQ-2) or is written
here. Production code is not imported, except the accepted M1 estimator ``dsp_lab.analysis.frequency.
estimate_frequency``, read-only, as the device under study in claim D-8 (the round-2 short-record observation E-6),
exactly as in round 2. Nothing is modified.

Claims (results in results/research/m2_6/round3_dof.json):

D-1  Exact denominator. For a complete model and white noise, r = x - X theta_hat satisfies E[r'r] = sigma^2 d with
     d = N - 2p + tr(M^-1 S M^-1 G) (M = X'WX, S = X'W^2X, G = X'X), and d = N - p only for 0/1 weights.
D-2  Exact law. r'r/sigma^2 = chi^2_{N-2p} + sum_{i<=p} lambda_i chi^2_1, lambda_i = eig(M^-1 S M^-1 G) >= 1;
     Satterthwaite nu = d^2 / (N - 2p + sum lambda_i^2). Its accuracy is measured against the exact law (Imhof).
D-3  theta_hat and r are dependent for non-0/1 weights; the dependence is O(1) against d = O(N).
D-4  Coverage (Monte Carlo, Clopper-Pearson): t intervals theta_hat_i +- t_{nu} sqrt(sigma_hat^2 V_ii) and F(2, nu)
     ellipses for (a, b), with V the sandwich and sigma_hat^2 = r'r/d; rectangular, hann, blackman_harris4;
     N = 64 ... 16384; complete and incomplete models (incomplete rows flagged invalid). Compared with: the
     rectangular formula N - p; the naive covariance sigma_hat^2 M^-1; an exact construction (residual of the
     augmented regression on [X, WX], exactly independent of theta_hat, chi^2_{N-rank}); and the oracle sigma.
D-5  Coloured noise: exact covariance under AR(1) noise against the white-noise prediction; a Monte Carlo check.
D-6  Low SNR (Rice): exact coverage of the delta-method amplitude interval; Monte Carlo of delta and Rice intervals.
D-7  CRB versus sandwich: known-frequency efficiency ratios (ENBW) and the coverage of CRB-based intervals.
D-8  Short records: the round-2 observation E-6 (M1 frequency estimator, N = 512, mean error -0.057 sigma,
     z = -2.54) re-tested on fresh trials of the new root.

Seed root 569177142998195345 = int(SHA-256(label)[:16 hex], 16) mod 2^63, label in SEED_LABEL; this script uses
SeedSequence(root, spawn_key=(2, k)); the tests use spawn_key (1, k). Exploratory, not pre-registered.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round3_dof.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: four processes share a 2-CPU machine

import hashlib  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402

import numpy as np  # noqa: E402
import scipy.integrate  # noqa: E402
import scipy.optimize  # noqa: E402
import scipy.signal  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, write_json  # noqa: E402

from dsp_lab.reference import estimators as E  # noqa: E402

SEED_LABEL = ("DSP-LAB M2.6 research round 3 estimator reference and uncertainty (checkpoint 17; exploratory, "
              "not pre-registered)")
SEED_ROOT = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63)
REFUSED_ROOTS = {2026120101, 2026120199, 2026120201, 2026120260, 202612039001, 6811335227627918038,
                 8621589100574668733, 8688658170942165211, 0x4D325F35, 1309319215251134699, 20261202, 2026120401,
                 2026120402, 2026120403, 424242, 515151, 616161}
assert SEED_ROOT == 569177142998195345 and SEED_ROOT not in REFUSED_ROOTS

FS = 48000
LEVEL = 0.95
Z = scipy.stats.norm.ppf(0.975)
NU_LINES = [F(0), F(1337, 10000), F(2711, 10000), F(41, 100)]          # DC + three interior lines
FREQS = [nu * FS for nu in NU_LINES]
C_TRUE = [0.2, 1.0 * np.exp(0.3j), 0.5 * np.exp(-1.1j), 0.25 * np.exp(2.0j)]
NU_UNMODELLED = F(4613, 10000)
C_UNMODELLED = 0.5 * np.exp(0.7j)
SIGMA = 0.1
PRIMARY = 3                     # coefficient a of line 2 (layout: DC a, l1 a, l1 b, l2 a, l2 b, l3 a, l3 b)
PRIMARY_LINE = (3, 4)
WINDOWS = ("rectangular", "hann", "blackman_harris4")
NS = (64, 256, 1024, 4096, 16384)


def rng(*key: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence(SEED_ROOT, spawn_key=(2, *key)))


def theta_vector(cs) -> np.ndarray:
    out = []
    for nu, c in zip(NU_LINES, cs):
        out += [c.real] if nu in (0, F(1, 2)) else [c.real, c.imag]
    return np.array(out)


def clopper_pearson(k: int, n: int, level: float = 0.95) -> list[float]:
    a = 1 - level
    lo = float(scipy.stats.beta.ppf(a / 2, k, n - k + 1)) if k > 0 else 0.0
    hi = float(scipy.stats.beta.ppf(1 - a / 2, k + 1, n - k)) if k < n else 1.0
    return [lo, hi]


# ------------------------------------------------------------------------------------------- D-1, D-2, D-3
def imhof_cdf(x: float, k: int, lam: np.ndarray) -> float:
    """P(chi^2_k + sum lam_i chi^2_1 <= x) by Imhof's (1961) inversion formula."""
    def integrand(u):
        th = 0.5 * (k * math.atan(u) + float(np.sum(np.arctan(lam * u)))) - 0.5 * x * u
        lr = 0.25 * (k * math.log1p(u * u) + float(np.sum(np.log1p((lam * u) ** 2))))
        return math.sin(th) * math.exp(-lr) / u
    upper = 60.0 / math.sqrt(k + lam.size)
    val, _ = scipy.integrate.quad(integrand, 0.0, upper, limit=2000, epsabs=1e-12, epsrel=1e-10)
    tail, _ = scipy.integrate.quad(integrand, upper, np.inf, limit=2000, epsabs=1e-13)
    return 0.5 - (val + tail) / math.pi


def dof_tables() -> dict:
    rows = []
    for w in WINDOWS:
        for N in NS:
            law = E.residual_distribution(N, FS, FREQS, w)
            lw = E.residual_distribution(N, FS, FREQS, w, "weighted")
            p = law.p
            lam = np.array(law.extra_eigenvalues)
            # Satterthwaite accuracy: quantiles of the exact law against (d/nu) chi^2_nu
            qs = {}
            for prob in (0.025, 0.5, 0.975):
                sat = law.trace_b / law.satterthwaite_dof * scipy.stats.chi2.ppf(prob, law.satterthwaite_dof)
                exact = scipy.optimize.brentq(lambda x: imhof_cdf(x, law.unit_multiplicity, lam) - prob,
                                              0.3 * sat, 2.0 * sat, xtol=1e-10 * sat)
                qs[str(prob)] = {"exact": exact, "satterthwaite": sat, "relative_difference": sat / exact - 1,
                                 "naive_chi2_N_minus_p": float(scipy.stats.chi2.ppf(prob, N - p))}
            # D-3: dependence of theta_hat_primary and r (sigma = 1): c = (I - H) K_i' / sd_i
            X = E.design_matrix(N, FS, FREQS)
            wv = E.weights(w, N)
            K = np.linalg.solve(X.T @ (X * wv[:, None]), (X * wv[:, None]).T)
            V = E.wls_covariance(N, FS, FREQS, w, 1.0)
            ki = K[PRIMARY]
            c = (ki - X @ (K @ ki)) / math.sqrt(V[PRIMARY, PRIMARY])
            rows.append({
                "window": w, "N": N, "p": p, "d_unweighted": law.trace_b, "d_minus_N_minus_p": law.trace_b - (N - p),
                "trace_B2": law.trace_b2, "nu_satterthwaite": law.satterthwaite_dof,
                "nu_minus_N_minus_p": law.satterthwaite_dof - (N - p),
                "lambda": lam.tolist(), "unit_multiplicity": law.unit_multiplicity,
                "weighted_residual_d": lw.trace_b, "weighted_residual_nu": lw.satterthwaite_dof,
                "weighted_residual_nu_over_N": lw.satterthwaite_dof / N,
                "sigma2_bias_if_N_minus_p_used": law.trace_b / (N - p),
                "t975_nu": float(scipy.stats.t.ppf(0.975, law.satterthwaite_dof)),
                "t975_N_minus_p": float(scipy.stats.t.ppf(0.975, N - p)),
                "exact_law_quantiles": qs,
                "dependence_norm2_cov_r_z_primary": float(c @ c),
            })
            print(f"  D-1/2 {w:17s} N={N:5d} p={p} d={law.trace_b:9.3f} (N-p {N - p}) nu={law.satterthwaite_dof:9.3f} "
                  f"lambda~{lam.mean():.3f} weighted-nu/N={lw.satterthwaite_dof / N:.3f} "
                  f"q97.5 rel {qs['0.975']['relative_difference']:+.2e} dep {float(c @ c):.3f}")
    return {"design": {"fs_hz": FS, "nu_lines": NU_LINES, "p": rows[0]["p"]}, "rows": rows}


# ------------------------------------------------------------------------------------------- D-4 Monte Carlo
def mc_cell(window: str, N: int, model: str, T: int, key: tuple[int, ...]) -> dict:
    t0 = time.perf_counter()
    g = rng(*key)
    X = E.design_matrix(N, FS, FREQS)
    p = X.shape[1]
    wv = E.weights(window, N)
    Mw = X.T @ (X * wv[:, None])
    K = np.linalg.solve(Mw, (X * wv[:, None]).T)
    V = E.wls_covariance(N, FS, FREQS, window, 1.0)          # independent closed form (sigma = 1)
    Vnaive = np.linalg.inv(E.wls_gram(N, FS, FREQS, window, 1))
    law = E.residual_distribution(N, FS, FREQS, window)
    d, nu = law.trace_b, law.satterthwaite_dof
    U = np.column_stack([X, X * wv[:, None]])
    Uq, sv, _ = np.linalg.svd(U, full_matrices=False)
    rank = int(np.sum(sv > sv[0] * 1e-10))
    Qa = Uq[:, :rank]
    dof_a = N - rank
    theta = theta_vector(C_TRUE)
    signal = X @ theta
    if model == "incomplete":
        Xu = E.design_matrix(N, FS, [NU_UNMODELLED * FS])
        signal = signal + Xu @ np.array([C_UNMODELLED.real, C_UNMODELLED.imag])
        bias = E.wls_bias_matrix(N, FS, FREQS, window, [NU_UNMODELLED * FS]) @ np.array(
            [C_UNMODELLED.real, C_UNMODELLED.imag])
    else:
        bias = np.zeros(p)
    q = {
        "t_satterthwaite": scipy.stats.t.ppf(0.975, nu), "t_N_minus_p": scipy.stats.t.ppf(0.975, N - p),
        "t_augmented": scipy.stats.t.ppf(0.975, dof_a), "z": Z,
        "F_satterthwaite": scipy.stats.f.ppf(LEVEL, 2, nu), "F_augmented": scipy.stats.f.ppf(LEVEL, 2, dof_a),
        "F_N_minus_p": scipy.stats.f.ppf(LEVEL, 2, N - p), "chi2_2": scipy.stats.chi2.ppf(LEVEL, 2),
    }
    I = list(PRIMARY_LINE)
    V22i = np.linalg.inv(V[np.ix_(I, I)])
    methods = ("t_satterthwaite", "t_N_minus_p", "t_augmented", "naive_covariance", "oracle_sigma")
    hits = {m: np.zeros(p, dtype=np.int64) for m in methods}
    fhits = {m: 0 for m in ("F_satterthwaite", "F_N_minus_p", "F_augmented", "chi2_oracle")}
    err_sum = np.zeros(p)
    s2_sum = {"d": 0.0, "augmented": 0.0}
    block = max(1, min(T, (1 << 22) // N))
    done = 0
    while done < T:
        b = min(block, T - done)
        x = signal[None, :] + SIGMA * g.standard_normal((b, N))
        th = x @ K.T
        err = th - theta[None, :]
        r = x - th @ X.T
        rss = np.sum(r * r, axis=1)
        ra = x - (x @ Qa) @ Qa.T
        rssa = np.sum(ra * ra, axis=1)
        s2 = {"t_satterthwaite": rss / d, "t_N_minus_p": rss / (N - p), "t_augmented": rssa / dof_a}
        sd = np.sqrt(np.diag(V))
        for m, s2v in s2.items():
            hits[m] += np.sum(np.abs(err) <= q[m] * np.sqrt(s2v)[:, None] * sd[None, :], axis=0)
        hits["naive_covariance"] += np.sum(np.abs(err) <= q["t_satterthwaite"] * np.sqrt(rss / d)[:, None]
                                           * np.sqrt(np.diag(Vnaive))[None, :], axis=0)
        hits["oracle_sigma"] += np.sum(np.abs(err) <= Z * SIGMA * sd[None, :], axis=0)
        e2 = err[:, I]
        quad = np.einsum("ti,ij,tj->t", e2, V22i, e2)
        fhits["F_satterthwaite"] += int(np.sum(quad / (2 * rss / d) <= q["F_satterthwaite"]))
        fhits["F_N_minus_p"] += int(np.sum(quad / (2 * rss / (N - p)) <= q["F_N_minus_p"]))
        fhits["F_augmented"] += int(np.sum(quad / (2 * rssa / dof_a) <= q["F_augmented"]))
        fhits["chi2_oracle"] += int(np.sum(quad / SIGMA ** 2 <= q["chi2_2"]))
        err_sum += err.sum(axis=0)
        s2_sum["d"] += float(np.sum(rss / d))
        s2_sum["augmented"] += float(np.sum(rssa / dof_a))
        done += b
    cov = {}
    for m in methods:
        k = int(hits[m][PRIMARY])
        cp = clopper_pearson(k, T)
        cov[m] = {"primary_covered": k, "primary_coverage": k / T, "primary_cp95": cp,
                  "primary_cp95_contains_0.95": cp[0] <= 0.95 <= cp[1],
                  "all_coefficients_coverage": (hits[m] / T).tolist()}
    fcov = {}
    for m, k in fhits.items():
        cp = clopper_pearson(k, T)
        fcov[m] = {"covered": k, "coverage": k / T, "cp95": cp, "cp95_contains_0.95": cp[0] <= 0.95 <= cp[1]}
    mean_err = err_sum / T
    se = SIGMA * np.sqrt(np.diag(V) / T)
    out = {
        "window": window, "N": N, "model": model, "trials": T, "seed_spawn_key": [2, *key],
        "validity": "valid: complete model, white Gaussian noise" if model == "complete" else
                    f"INVALID: incomplete model (unmodelled line at nu = {NU_UNMODELLED}, |c| = 0.5, sigma = {SIGMA})",
        "p": p, "d": d, "nu_satterthwaite": nu, "augmented_rank": rank, "augmented_dof": dof_a,
        "mean_sigma2_hat_over_sigma2": {k: v / T / SIGMA ** 2 for k, v in s2_sum.items()},
        "primary_bias_predicted_over_sd": float(bias[PRIMARY] / (SIGMA * math.sqrt(V[PRIMARY, PRIMARY]))),
        "primary_mean_error_z": float((mean_err[PRIMARY] - bias[PRIMARY]) / se[PRIMARY]),
        "max_abs_mean_error_z_all_coefficients": float(np.max(np.abs((mean_err - bias) / se))),
        "coverage_t_95": cov, "coverage_F_95_line2": fcov,
        "wall_time_s": round(time.perf_counter() - t0, 2),
    }
    c = cov
    print(f"  D-4 {window:17s} N={N:5d} {model:10s} T={T} t-sat {c['t_satterthwaite']['primary_coverage']:.4f} "
          f"t-Np {c['t_N_minus_p']['primary_coverage']:.4f} t-aug {c['t_augmented']['primary_coverage']:.4f} "
          f"naive {c['naive_covariance']['primary_coverage']:.4f} oracle {c['oracle_sigma']['primary_coverage']:.4f} | "
          f"F-sat {fcov['F_satterthwaite']['coverage']:.4f} F-aug {fcov['F_augmented']['coverage']:.4f} "
          f"chi2 {fcov['chi2_oracle']['coverage']:.4f} | s2/sigma2 {out['mean_sigma2_hat_over_sigma2']['d']:.3f} "
          f"bias/sd {out['primary_bias_predicted_over_sd']:+.2f} z {out['primary_mean_error_z']:+.2f} "
          f"[{out['wall_time_s']} s]")
    return out


def family_summary(cells: list[dict]) -> dict:
    """Per method: how many complete-model cells have a 95 % CP interval excluding 0.95, and the family-wise check
    with Bonferroni-corrected CP intervals (level 1 - 0.05/K) over the K complete cells."""
    comp = [c for c in cells if c["model"] == "complete"]
    K = len(comp)
    out = {}
    for m in ("t_satterthwaite", "t_N_minus_p", "t_augmented", "naive_covariance", "oracle_sigma"):
        excl = [f"{c['window']}/{c['N']}" for c in comp if not c["coverage_t_95"][m]["primary_cp95_contains_0.95"]]
        bonf = [f"{c['window']}/{c['N']}" for c in comp
                if not (lambda cp: cp[0] <= 0.95 <= cp[1])(clopper_pearson(c["coverage_t_95"][m]["primary_covered"],
                                                                       c["trials"], 1 - 0.05 / K))]
        out[m] = {"cells": K, "cp95_excluding_0.95": excl, "bonferroni_cp_excluding_0.95": bonf}
    for m in ("F_satterthwaite", "F_N_minus_p", "F_augmented", "chi2_oracle"):
        excl = [f"{c['window']}/{c['N']}" for c in comp if not c["coverage_F_95_line2"][m]["cp95_contains_0.95"]]
        bonf = [f"{c['window']}/{c['N']}" for c in comp
                if not (lambda cp: cp[0] <= 0.95 <= cp[1])(clopper_pearson(c["coverage_F_95_line2"][m]["covered"],
                                                                       c["trials"], 1 - 0.05 / K))]
        out[m] = {"cells": K, "cp95_excluding_0.95": excl, "bonferroni_cp_excluding_0.95": bonf}
    return out


# ------------------------------------------------------------------------------------------- D-5 coloured noise
def coloured_noise() -> dict:
    N = 1024
    rows = []
    X = E.design_matrix(N, FS, FREQS)
    for phi in (0.9, -0.5):
        idx = np.arange(N)
        Sig = phi ** np.abs(idx[:, None] - idx[None, :])          # unit stationary variance
        for w in ("rectangular", "hann"):
            wv = E.weights(w, N)
            K = np.linalg.solve(X.T @ (X * wv[:, None]), (X * wv[:, None]).T)
            Ctrue = K @ Sig @ K.T
            P = np.eye(N) - X @ K
            Es2 = float(np.trace(P.T @ P @ Sig)) / E.residual_variance_denominator(N, FS, FREQS, w)
            Vw = E.wls_covariance(N, FS, FREQS, w, 1.0) * Es2
            for li, nu in enumerate(NU_LINES):
                j = sum(1 if v in (0, F(1, 2)) else 2 for v in NU_LINES[:li])
                ratio = float(Ctrue[j, j] / Vw[j, j])
                psd_rel = (1 - phi ** 2) / (1 - 2 * phi * math.cos(2 * math.pi * float(nu)) + phi ** 2)
                rows.append({"phi": phi, "window": w, "nu": nu, "true_var_over_white_prediction": ratio,
                             "psd_over_mean_power": psd_rel,
                             "asymptotic_coverage_of_white_interval": 2 * scipy.stats.norm.cdf(Z / math.sqrt(ratio)) - 1})
    # Monte Carlo check of one informative configuration (phi = -0.5, hann, coefficient a of line 3, nu = 0.41)
    T = 4000
    g = rng(5, 0)
    w = "hann"
    wv = E.weights(w, N)
    K = np.linalg.solve(X.T @ (X * wv[:, None]), (X * wv[:, None]).T)
    law = E.residual_distribution(N, FS, FREQS, w)
    V = E.wls_covariance(N, FS, FREQS, w, 1.0)
    phi = -0.5
    jc = 5                                                          # layout index of line 3 a
    u = g.standard_normal((T, N)) * math.sqrt(1 - phi ** 2)
    u[:, 0] = g.standard_normal(T)                                  # stationary start
    e = scipy.signal.lfilter([1.0], [1.0, -phi], u, axis=1)
    th = e @ K.T
    r = e - th @ X.T
    s2 = np.sum(r * r, axis=1) / law.trace_b
    tq = scipy.stats.t.ppf(0.975, law.satterthwaite_dof)
    hit = int(np.sum(np.abs(th[:, jc]) <= tq * np.sqrt(s2 * V[jc, jc])))
    pred = next(rw for rw in rows if rw["phi"] == phi and rw["window"] == "hann" and rw["nu"] == NU_LINES[3])
    mc = {"phi": phi, "window": "hann", "coefficient": "line 3 a", "trials": T, "covered": hit, "coverage": hit / T,
          "cp95": clopper_pearson(hit, T), "predicted_asymptotic": pred["asymptotic_coverage_of_white_interval"],
          "seed_spawn_key": [2, 5, 0]}
    print(f"  D-5 AR(1) phi=-0.5 hann line3: MC coverage {hit / T:.4f} {mc['cp95']} predicted "
          f"{mc['predicted_asymptotic']:.4f}")
    for rw in rows:
        print(f"      phi={rw['phi']:+.1f} {rw['window']:11s} nu={float(rw['nu']):.4f} var ratio "
              f"{rw['true_var_over_white_prediction']:.3f} (PSD/mean {rw['psd_over_mean_power']:.3f}) coverage "
              f"{rw['asymptotic_coverage_of_white_interval']:.4f}")
    return {"N": N, "noise": "AR(1) e[n] = phi e[n-1] + u[n], unit stationary variance", "rows": rows,
            "monte_carlo_check": mc}


# ------------------------------------------------------------------------------------------- D-6 low SNR
def low_snr() -> dict:
    curve = [{"rho": r, "delta_coverage_exact": E.delta_method_coverage(r)}
             for r in (0, 0.25, 0.5, 0.74, 1, 1.5, 2, 2.5, 2.83, 3, 4, 5, 6, 8, 10)]
    mc = []
    g = rng(6, 0)
    for rho in (0.0, 0.5, 1.0, 2.0, 3.0, 5.0):
        T = 20000
        zz = g.standard_normal((T, 2)) + np.array([rho * math.cos(1.0), rho * math.sin(1.0)])
        R = np.hypot(zz[:, 0], zz[:, 1])
        hit = int(np.sum(np.abs(R - rho) <= Z))
        mc.append({"rho": rho, "method": "delta", "trials": T, "coverage": hit / T,
                   "cp95": clopper_pearson(hit, T), "exact": E.delta_method_coverage(rho),
                   "mean_bias_of_abs_c_hat": float(R.mean() - rho)})
    for rho in (0.5, 2.0):
        T = 2000
        zz = g.standard_normal((T, 2)) + np.array([rho, 0.0])
        hit = 0
        for a, b in zz:
            ci = E.amplitude_ci(float(a), float(b), np.eye(2), method="rice")
            hit += int(ci.lower <= rho <= ci.upper)
        mc.append({"rho": rho, "method": "rice", "trials": T, "coverage": hit / T, "cp95": clopper_pearson(hit, T),
                   "exact": 0.95})
    for m in mc:
        print(f"  D-6 {m['method']:5s} rho={m['rho']:.1f} MC {m['coverage']:.4f} {[round(v, 4) for v in m['cp95']]} "
              f"exact {m['exact']:.4f}")
    return {"delta_exact_curve": curve, "monte_carlo": mc, "seed_spawn_key": [2, 6, 0],
            "threshold_DELTA_METHOD_MIN_SNR": E.DELTA_METHOD_MIN_SNR}


# ------------------------------------------------------------------------------------------- D-7 CRB vs sandwich
def crb_vs_sandwich() -> dict:
    rows = []
    N = 4096
    for w in ("rectangular", "hann", "blackman_harris4", ("tukey", {"alpha": F(1, 2)}), ("kaiser", {"beta": 8.0})):
        ratio = E.efficiency_ratio(N, FS, FREQS, w)
        wv = E.weights(w, N) if isinstance(w, str) else E.weights(w[0], N, **w[1])
        enbw = N * float(np.sum(wv ** 2)) / float(np.sum(wv)) ** 2
        rmax = float(np.max(ratio))
        rows.append({"weights": w if isinstance(w, str) else f"{w[0]}({list(w[1].values())[0]})",
                     "known_frequency_var_over_crb_per_coefficient": ratio.tolist(), "enbw_bins": enbw,
                     "crb_interval_coverage_at_nominal_95": 2 * scipy.stats.norm.cdf(Z / math.sqrt(enbw)) - 1,
                     "max_ratio": rmax})
        print(f"  D-7 {rows[-1]['weights']:17s} var/CRB {np.min(ratio):.4f}..{rmax:.4f} ENBW {enbw:.4f} "
              f"CRB-interval coverage {rows[-1]['crb_interval_coverage_at_nominal_95']:.4f}")
    rh = 3 * math.pi ** 2 * (2 * math.pi ** 2 - 15) / (4 * (math.pi ** 2 - 6) ** 2)
    fr = E.efficiency_ratio(16384, FS, [FREQS[1]], "hann", amplitudes=[C_TRUE[1]])
    return {"N": N, "rows": rows, "frequency_estimation_hann_N16384": float(fr[-1]), "R_hann_round2": rh,
            "crb_interval_coverage_frequency_hann": 2 * scipy.stats.norm.cdf(Z / math.sqrt(rh)) - 1}


# ------------------------------------------------------------------------------------------- D-8 short record
def short_record_followup(T: int) -> dict:
    from dsp_lab.analysis.frequency import estimate_frequency  # device under study, read-only
    from dsp_lab.errors import MeasurementError

    N, fs = 512, 48000.0
    f0 = 6.37 * fs / N
    sigma = math.sqrt(1.0 / (2.0 * 10 ** 2.0))                      # 20 dB per-sample SNR of a unit tone
    g = rng(8, 0)
    n = np.arange(N)
    errs, fails = [], {}
    t0 = time.perf_counter()
    for _ in range(T):
        ph = g.uniform(0, 2 * math.pi)
        y = np.cos(2 * math.pi * f0 * n / fs + ph) + sigma * g.standard_normal(N)
        try:
            errs.append(float(estimate_frequency(y, fs, weighting="hann", n_harmonics=1).frequency_hz) - f0)
        except MeasurementError as exc:
            fails[exc.code] = fails.get(exc.code, 0) + 1
    e = np.array(errs)
    se = float(e.std(ddof=1) / math.sqrt(e.size))
    src = ROOT / "src" / "dsp_lab" / "analysis" / "frequency.py"
    out = {"N": N, "f0_hz": f0, "f0_bins": 6.37, "weighting": "hann", "n_harmonics": 1, "snr_db": 20.0,
           "trials": T, "estimates": int(e.size), "failures": fails, "mean_error_hz": float(e.mean()),
           "standard_error_hz": se, "z": float(e.mean()) / se, "mean_error_over_sd": float(e.mean() / e.std(ddof=1)),
           "std_hz": float(e.std(ddof=1)), "round2_observation": {"mean_error_hz": -0.0201, "z": -2.54,
                                                                  "over_sd": -0.057, "trials": 2000},
           "m1_source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(), "seed_spawn_key": [2, 8, 0],
           "wall_time_s": round(time.perf_counter() - t0, 2)}
    print(f"  D-8 M1 short record: mean error {out['mean_error_hz']:+.5f} Hz (SE {se:.5f}, z {out['z']:+.2f}, "
          f"{out['mean_error_over_sd']:+.4f} sd) over {e.size} estimates [{out['wall_time_s']} s]")
    return out


def main() -> None:
    started = time.perf_counter()
    print(f"M2.6 round 3: effective degrees of freedom (seed root {SEED_ROOT}, exploratory)")
    tables = dof_tables()
    cells = []
    for wi, w in enumerate(WINDOWS):
        for ni, N in enumerate(NS):
            for mi, model in enumerate(("complete", "incomplete")):
                T = 20000 if N <= 1024 else 4000
                cells.append(mc_cell(w, N, model, T, (4, wi, ni, mi)))
    fam = family_summary(cells)
    for m, v in fam.items():
        print(f"  family {m:17s} CP95 excl. 0.95: {v['cp95_excluding_0.95']}  Bonferroni: "
              f"{v['bonferroni_cp_excluding_0.95']}")
    # D-4b (added after run 1, post hoc; run 1 console output kept in round3_dof_run1.log): every complete cell in
    # which an EXACT procedure (oracle t, oracle chi^2_2, augmented t or F) excluded 0.95 is re-run on fresh streams
    # (spawn key (2, 7, wi, ni)) with T = 20000, to separate chance from a defect of the reference covariance.
    exact_methods_t = ("oracle_sigma", "t_augmented")
    exact_methods_f = ("chi2_oracle", "F_augmented")
    followups = []
    for c in cells:
        if c["model"] != "complete":
            continue
        flagged = [m for m in exact_methods_t if not c["coverage_t_95"][m]["primary_cp95_contains_0.95"]] + \
                  [m for m in exact_methods_f if not c["coverage_F_95_line2"][m]["cp95_contains_0.95"]]
        if flagged:
            wi, ni = WINDOWS.index(c["window"]), NS.index(c["N"])
            rerun = mc_cell(c["window"], c["N"], "complete", 20000, (7, wi, ni))
            followups.append({"window": c["window"], "N": c["N"], "flagged_exact_methods": flagged, "rerun": rerun})
    col = coloured_noise()
    low = low_snr()
    crbs = crb_vs_sandwich()
    sr = short_record_followup(20000)
    path = write_json("round3_dof", {
        "claims": ["D-1", "D-2", "D-3", "D-4", "D-5", "D-6", "D-7", "D-8"],
        "authority": "docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt "
                     "§5 (M2.6); contract question CQ-3",
        "seed_label": SEED_LABEL, "seed_root": SEED_ROOT,
        "seed_derivation": "int(sha256(label)[:16 hex], 16) mod 2^63; streams SeedSequence(root, spawn_key=(2, ...)) "
                           "as recorded per section",
        "seed_status": "exploratory research root; spent by this round; refuse in pre-registered statistics",
        "refused_roots_checked": sorted(REFUSED_ROOTS),
        "formulas": {
            "unbiased_denominator_unweighted": "d = N - 2p + tr(M^-1 S M^-1 G), M = X'WX, S = X'W^2X, G = X'X",
            "exact_law_unweighted": "r'r/sigma^2 = chi2_{N-2p} + sum_{i=1..p} lambda_i chi2_1, lambda = eig(M^-1 S M^-1 G) >= 1",
            "satterthwaite_unweighted": "nu = d^2 / (N - 2p + sum lambda_i^2)",
            "unbiased_denominator_weighted_residual": "d_W = sum w - tr(M^-1 S)",
            "satterthwaite_weighted_residual": "nu_W = d_W^2 / (sum w^2 - 2 tr(M^-1 X'W^3X) + tr((M^-1 S)^2))",
            "augmented_exact": "r_a = (I - P_U) x, U = [X, WX]: r_a'r_a/sigma^2 ~ chi2_{N - rank U}, independent of "
                               "theta_hat; t_{N - rank U} and F(2, N - rank U) are exact",
            "intervals": "t: theta_hat_i +- t_{nu,0.975} sqrt(sigma_hat^2 V_ii); F: (e'V_ll^-1 e)/(2 sigma_hat^2) <= "
                         "F_{2,nu,0.95}; V = M^-1 S M^-1; sigma_hat^2 = r'r/d",
        },
        "dof_tables": tables,
        "monte_carlo": {"design": {"fs_hz": FS, "nu_lines": NU_LINES, "c_true": C_TRUE, "sigma": SIGMA,
                                   "primary_coefficient_index": PRIMARY, "primary_line_indices": PRIMARY_LINE,
                                   "unmodelled_nu": NU_UNMODELLED, "unmodelled_c": C_UNMODELLED},
                        "cells": cells, "family_summary_complete_models": fam,
                        "followup_D4b_post_hoc": {"rule": "re-run (T = 20000, fresh spawn key (2, 7, wi, ni)) every "
                                                          "complete cell where an exact procedure excluded 0.95; "
                                                          "added after run 1", "reruns": followups}},
        "coloured_noise": col, "low_snr": low, "crb_vs_sandwich": crbs, "short_record_m1_followup": sr,
    }, __file__, started)
    print(f"wrote {path} in {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
