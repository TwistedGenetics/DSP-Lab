"""M2.6 research, round 2 (review document 16 §11): efficiency of the Hann-weighted M1 frequency fit.

This script investigates the round-1 finding that the Hann-weighted frequency fit has var/CRB of about 2.3-2.6
(V-CRB-3; contract C18).

Device under study. The accepted M1 estimator ``dsp_lab.analysis.frequency.estimate_frequency`` is imported
READ-ONLY, as the task authorises. It is neither modified nor used as its own reference. Every prediction below is
computed by code written in this script, independently of ``dsp_lab.analysis``:
- the design and Jacobian matrices;
- the sandwich covariance and the Cramér-Rao bound;
- the plug-in refit and the effective degrees of freedom;
- the asymptotic constant.

The existing M1 reference ``dsp_lab.reference.analytic.weighted_sine_fit_frequency_std_hz`` is used once, as a
cross-check of the single-tone sandwich. This is an exception to the round-1 rule "no dsp_lab imports", and is
limited to that estimator and that reference.

Claims (results in results/research/m2_6/round2_estimator_efficiency.json):

E-1  Derivation. For a weighted least-squares fit of a harmonic model in white Gaussian noise (harmonics well
     separated and away from 0 and fs/2; N -> infinity), the frequency variance divided by the CRB tends to
         R(w) = integral(w^2 u^2) * integral((t - 1/2)^2) / (integral(w u^2))^2,
     with u = t - (weighted centroid), all integrals over t in [0, 1].
     - R(w) is independent of the harmonic amplitudes, the number of harmonics, the SNR, N and f0.
     - For the periodic Hann weight sin^2(pi t), the integrals are elementary:
           R_Hann = 3 pi^2 (2 pi^2 - 15) / (4 (pi^2 - 6)^2) = 2.3428...
     - Checked here by Gauss-Legendre quadrature and by exact discrete sums for N = 64 ... 65536.
E-2  At the study configurations, the exact finite-N ratio of the sandwich variance to the CRB, from the full
     Jacobian (DC, every harmonic, f), equals R_N and is close to R_Hann.
E-3  Monte Carlo of the M1 estimator (new seed root, stated below). The empirical variance matches the sandwich
     prediction: the chi-square 95 % interval of var/sandwich contains 1. var/CRB matches R.
E-4  Coverage of nominal 95 % intervals, with Clopper-Pearson 95 % intervals:
     - built from the sandwich covariance: consistent with 0.95;
     - built from the CRB: consistent with the predicted 2 Phi(1.96 / sqrt(R)) - 1, about 0.80, and inconsistent
       with 0.95.
     Each is computed with plug-in (data-only) and oracle (true-parameter) standard deviations.
E-5  M1 default call (n_harmonics = 1, Hann) on an 8-harmonic signal:
     - the 1-harmonic sandwich with the true noise sigma predicts the variance;
     - a residual-based sigma is inflated by the unmodelled harmonics, so plug-in intervals over-cover;
     - the CRB of the full harmonic model is far below this estimator's variance.
E-6  Short record (N = 512, f0 = 6.37 bins): the sandwich still predicts the variance (finite-N, non-asymptotic)
     where R_N differs from R_Hann.

Not claimed. No change to M1 is proposed or made (doc 16 §11; C18). The other weightings in E-1 are information for
open question Q2 only.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round2_estimator_efficiency.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: three agents share a 2-CPU machine

import hashlib  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import ROOT, write_json  # noqa: E402

from dsp_lab import config as dsp_config  # noqa: E402  (identity of the active configuration only)
from dsp_lab.analysis.frequency import estimate_frequency  # noqa: E402  (device under study, read-only)
from dsp_lab.errors import MeasurementError  # noqa: E402
from dsp_lab.reference.analytic import weighted_sine_fit_frequency_std_hz  # noqa: E402  (cross-check only)

SEED_LABEL = ("DSP-LAB M2.6 research round 2 estimator efficiency (review document 16 section 11; exploratory, "
              "not pre-registered)")
SEED_ROOT = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63)
REFUSED_ROOTS = {2026120101, 2026120199, 2026120201, 2026120260, 202612039001, 6811335227627918038,
                 8621589100574668733, 8688658170942165211, 0x4D325F35}
assert SEED_ROOT not in REFUSED_ROOTS

FS = 48000.0
Z95 = 1.959963984540054  # standard normal 0.975 quantile


# ------------------------------------------------------------------------------------------- E-1 derivation
def r_hann_closed_form() -> float:
    p2 = math.pi ** 2
    return 3.0 * p2 * (2.0 * p2 - 15.0) / (4.0 * (p2 - 6.0) ** 2)


def r_continuous(w, nodes: int = 400) -> float:
    """R(w) = int w^2 u^2 * int u^2 / (int w u^2)^2 on [0, 1] (u about the weighted centroid; Gauss-Legendre)."""
    x, g = np.polynomial.legendre.leggauss(nodes)
    t = 0.5 * (x + 1.0)
    gw = 0.5 * g
    wt = w(t)
    tc = float(np.sum(gw * wt * t) / np.sum(gw * wt))
    tu = float(np.sum(gw * t) / np.sum(gw))
    u = t - tc
    i2 = float(np.sum(gw * wt * wt * u * u))
    i1 = float(np.sum(gw * wt * u * u))
    i0 = float(np.sum(gw * (t - tu) ** 2))
    return i2 * i0 / (i1 * i1)


def r_discrete(wn: np.ndarray) -> float:
    """Decoupled finite-N ratio: sum w^2 (n - nbar_w)^2 * sum (n - nbar)^2 / (sum w (n - nbar_w)^2)^2."""
    n = np.arange(wn.size, dtype=np.float64)
    nb = float(np.sum(wn * n) / np.sum(wn))
    nu = float(np.mean(n))
    return float(np.sum(wn * wn * (n - nb) ** 2) * np.sum((n - nu) ** 2) / np.sum(wn * (n - nb) ** 2) ** 2)


def hann_periodic(N: int) -> np.ndarray:
    return np.sin(np.pi * np.arange(N) / N) ** 2  # periodic Hann, independent of analysis.frequency.fit_weights


def derivation() -> dict:
    bh4 = (0.35875, 0.48829, 0.14128, 0.01168)  # Harris 1978 (literature coefficients)

    def w_bh4(t):
        return sum(((-1) ** j) * a * np.cos(2 * np.pi * j * t) for j, a in enumerate(bh4))

    def tukey(alpha):
        def w(t):
            out = np.ones_like(t)
            lo = t < alpha / 2
            hi = t > 1 - alpha / 2
            out[lo] = 0.5 * (1 - np.cos(2 * np.pi * t[lo] / alpha))
            out[hi] = 0.5 * (1 - np.cos(2 * np.pi * (1 - t[hi]) / alpha))
            return out
        return w

    closed = r_hann_closed_form()
    quad_hann = r_continuous(lambda t: np.sin(np.pi * t) ** 2)
    rows_N = []
    for N in (64, 256, 1024, 4096, 16384, 65536):
        rN = r_discrete(hann_periodic(N))
        rows_N.append({"N": N, "R_N_decoupled": rN, "R_N_minus_R_inf": rN - closed})
    others = {
        "rectangular": r_continuous(lambda t: np.ones_like(t)),
        "hann": quad_hann,
        "blackman_harris_4": r_continuous(w_bh4),
        "tukey_alpha_0.25 (piecewise; quadrature on 400 nodes, converged to ~1e-6 only)": r_continuous(tukey(0.25), 4000),
        "tukey_alpha_0.5 (piecewise; quadrature on 400 nodes, converged to ~1e-6 only)": r_continuous(tukey(0.5), 4000),
    }
    cov_crb = math.erf(Z95 / math.sqrt(2.0 * closed))
    levels = {}
    for lev in (0.6827, 0.90, 0.95, 0.99):
        z = scipy.stats.norm.ppf(0.5 + lev / 2)
        levels[str(lev)] = {"z": float(z), "crb_interval_coverage_hann_asymptotic": math.erf(z / math.sqrt(2 * closed))}
    print(f"E-1 R_Hann closed form {closed:.10f}; quadrature {quad_hann:.10f}; R_4096 {rows_N[3]['R_N_decoupled']:.8f}; "
          f"CRB-interval coverage at nominal 95 %: {cov_crb:.5f}")
    print(f"    other weightings (information for Q2 only): " + ", ".join(f"{k.split(' ')[0]} {v:.4f}"
                                                                         for k, v in others.items()))
    return {
        "formula": "R(w) = int w^2 u^2 dt * int (t-1/2)^2 dt / (int w u^2 dt)^2, u = t - weighted centroid, t in [0,1]",
        "hann_closed_form": "3 pi^2 (2 pi^2 - 15) / (4 (pi^2 - 6)^2)",
        "hann_integrals": "int w u^2 = 1/24 - 1/(4 pi^2); int w^2 u^2 = 1/32 - 15/(64 pi^2); int u^2 = 1/12",
        "R_hann_closed_form": closed,
        "R_hann_quadrature": quad_hann,
        "closed_minus_quadrature": closed - quad_hann,
        "std_ratio_sqrt_R_hann": math.sqrt(closed),
        "finite_N_periodic_hann_decoupled": rows_N,
        "other_weightings_R": others,
        "crb_interval_coverage_at_nominal_95_hann_asymptotic": cov_crb,
        "crb_interval_coverage_by_level_hann_asymptotic": levels,
        "assumptions": "white Gaussian noise; harmonics resolved and away from 0 and fs/2 (cross terms of the "
                       "Fisher and meat matrices negligible); linearisation valid (above threshold SNR)",
    }


# ------------------------------------------------------------------------------- independent model algebra
def design(N: int, f: float, K: int) -> np.ndarray:
    n = np.arange(N, dtype=np.float64)
    cols = [np.ones(N)]
    for k in range(1, K + 1):
        c = (k * f / FS) * n
        th = 2.0 * np.pi * (c - np.floor(c))
        cols += [np.cos(th), np.sin(th)]
    return np.column_stack(cols)


def jacobian(N: int, f: float, coef: np.ndarray, K: int) -> np.ndarray:
    """d model / d(c0, a_1, b_1, ..., a_K, b_K, f) with the model c0 + sum a_k cos(k th) + b_k sin(k th)."""
    n = np.arange(N, dtype=np.float64)
    A = design(N, f, K)
    d = np.zeros(N)
    for k in range(1, K + 1):
        a, b = coef[2 * k - 1], coef[2 * k]  # a cos(k th) + b sin(k th): derivative (-a sin + b cos) d(k th)/df
        d += (2.0 * np.pi * k * n / FS) * (-a * A[:, 2 * k] + b * A[:, 2 * k - 1])
    return np.column_stack([A, d])


def jacobian_fd_check(N: int, f: float, coef: np.ndarray, K: int) -> float:
    """Max relative difference between the analytic frequency column and a central finite difference of the model
    (step 1e-6 Hz; truncation O(h^2), rounding ~1e-10 relative). Guards the Jacobian (run 1 had a sign/column
    defect here)."""
    h = 1e-6
    fd = (design(N, f + h, K) @ coef - design(N, f - h, K) @ coef) / (2 * h)
    col = jacobian(N, f, coef, K)[:, -1]
    return float(np.max(np.abs(fd - col)) / np.max(np.abs(col)))


def freq_var(J: np.ndarray, w: np.ndarray | None, sigma: float) -> tuple[float, float]:
    """(sandwich variance of f for weights w, CRB variance of f), both in Hz^2."""
    F = J.T @ J
    crb = float(np.linalg.inv(F)[-1, -1]) * sigma * sigma
    if w is None:
        return crb, crb
    JW = J * w[:, None]
    Mi = np.linalg.inv(J.T @ JW)
    S = JW.T @ JW
    return float((Mi @ S @ Mi)[-1, -1]) * sigma * sigma, crb


def plug_in(y: np.ndarray, fh: float, K: int, w: np.ndarray | None) -> tuple[np.ndarray, float, float]:
    """Independent weighted LS refit at the M1 frequency: coefficients, sigma-hat (unbiased under the weighted
    hat matrix: E r'r = sigma^2 (N - 2p + tr(M^-1 A'A M^-1 A'W^2A))), effective degrees of freedom."""
    N = y.size
    A = design(N, fh, K)
    p = A.shape[1]
    if w is None:
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        dof = N - p
    else:
        sw = np.sqrt(w)
        coef, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
        M = A.T @ (A * w[:, None])
        Mi = np.linalg.inv(M)
        G = A.T @ A
        V = A.T @ (A * (w * w)[:, None])
        dof = N - 2 * p + float(np.trace(Mi @ G @ Mi @ V))
    r = y - A @ coef
    return coef, math.sqrt(float(r @ r) / dof), dof


# ------------------------------------------------------------------------------------------- Monte Carlo
def clopper_pearson(c: int, n: int) -> list[float]:
    lo = float(scipy.stats.beta.ppf(0.025, c, n - c + 1)) if c > 0 else 0.0
    hi = float(scipy.stats.beta.ppf(0.975, c + 1, n - c)) if c < n else 1.0
    return [lo, hi]


def chi2_ratio_ci(var_emp: float, T: int) -> list[float]:
    lo_q, hi_q = scipy.stats.chi2.ppf([0.975, 0.025], T - 1)
    return [var_emp * (T - 1) / lo_q, var_emp * (T - 1) / hi_q]


def family(name: str, ss: np.random.SeedSequence, *, N: int, f0: float, K_true: int, K_fit: int, weighting: str,
           snr_db: float, trials: int) -> dict:
    t0 = time.perf_counter()
    amps = np.array([1.0 / k for k in range(1, K_true + 1)])
    sigma = math.sqrt(1.0 / (2.0 * 10 ** (snr_db / 10.0)))  # per-sample SNR of the unit fundamental
    w = None if weighting == "none" else hann_periodic(N)
    A_true = design(N, f0, K_true)
    errs, sw_true, crb_true, sw_plug, crb_plug, dofs = [], [], [], [], [], []
    failures: dict[str, int] = {}
    xcheck = []
    for i, child in enumerate(ss.spawn(trials)):
        rng = np.random.default_rng(child)
        ph = rng.uniform(0.0, 2.0 * np.pi, K_true)
        coef_true = np.zeros(2 * K_true + 1)
        coef_true[1::2] = amps * np.cos(ph)   # A cos(th + phi) = A cos phi cos th - A sin phi sin th
        coef_true[2::2] = -amps * np.sin(ph)
        y = A_true @ coef_true + sigma * rng.standard_normal(N)
        try:
            res = estimate_frequency(y, FS, weighting=weighting, n_harmonics=K_fit)
        except MeasurementError as exc:  # recorded, never dropped silently
            failures[exc.code] = failures.get(exc.code, 0) + 1
            continue
        fh = float(res.frequency_hz)
        if i == 0:
            fd_true = jacobian_fd_check(N, f0, coef_true, K_true)
            fd_fit = jacobian_fd_check(N, f0, coef_true[: 2 * K_fit + 1], K_fit)
            assert max(fd_true, fd_fit) < 1e-6, f"Jacobian check failed: {fd_true:.3g}, {fd_fit:.3g}"
        # oracle: CRB of the TRUE model; sandwich of the FITTED model at the true fundamental parameters
        _, crb_t = freq_var(jacobian(N, f0, coef_true, K_true), None, sigma)
        coef_fit_true = coef_true[: 2 * K_fit + 1]
        sw_t, _ = freq_var(jacobian(N, f0, coef_fit_true, K_fit), w, sigma)
        # plug-in from the data alone (independent refit at the M1 frequency)
        coef_h, sig_h, dof = plug_in(y, fh, K_fit, w)
        sw_p, crb_p = freq_var(jacobian(N, fh, coef_h, K_fit), w, sig_h)
        if K_true == 1 and K_fit == 1 and i < 5:
            ref = weighted_sine_fit_frequency_std_hz(float(amps[0]), f0, float(ph[0]) + math.pi / 2, sigma, N, FS,
                                                     weights=weighting)
            xcheck.append(abs(math.sqrt(sw_t) / ref - 1.0))
        errs.append(fh - f0)
        sw_true.append(sw_t)
        crb_true.append(crb_t)
        sw_plug.append(sw_p)
        crb_plug.append(crb_p)
        dofs.append(dof)
    e = np.array(errs)
    T = e.size
    sw_true, crb_true = np.array(sw_true), np.array(crb_true)
    sw_plug, crb_plug = np.array(sw_plug), np.array(crb_plug)
    var_emp = float(np.var(e, ddof=1))
    ci = chi2_ratio_ci(var_emp, T)
    m_sw, m_crb = float(np.mean(sw_true)), float(np.mean(crb_true))
    R_exact = float(np.mean(sw_true / crb_true))
    cover = {
        "sandwich_plug_in": int(np.sum(np.abs(e) <= Z95 * np.sqrt(sw_plug))),
        "crb_plug_in": int(np.sum(np.abs(e) <= Z95 * np.sqrt(crb_plug))),
        "sandwich_oracle": int(np.sum(np.abs(e) <= Z95 * np.sqrt(sw_true))),
        "crb_oracle": int(np.sum(np.abs(e) <= Z95 * np.sqrt(crb_true))),
    }
    cov_rows = {}
    for k, c in cover.items():
        cp = clopper_pearson(c, T)
        cov_rows[k] = {"covered": c, "trials": T, "coverage": c / T, "clopper_pearson_95": cp,
                       "cp_contains_0.95": cp[0] <= 0.95 <= cp[1]}
    pred_crb_cov = float(np.mean([math.erf(Z95 * math.sqrt(c / s) / math.sqrt(2.0)) for c, s in zip(crb_true, sw_true)]))
    cov_rows["crb_oracle"]["predicted_coverage"] = pred_crb_cov
    cov_rows["crb_oracle"]["cp_contains_prediction"] = cov_rows["crb_oracle"]["clopper_pearson_95"][0] <= pred_crb_cov <= \
        cov_rows["crb_oracle"]["clopper_pearson_95"][1]
    se_mean = math.sqrt(var_emp / T)
    out = {
        "family": name, "N": N, "fs_hz": FS, "f0_hz": f0, "f0_bins": f0 * N / FS, "harmonics_true": K_true,
        "harmonics_fitted_by_M1": K_fit, "weighting": weighting, "amplitudes": amps.tolist(),
        "per_sample_snr_db_fundamental": snr_db, "sigma": sigma, "trials": trials, "estimates": T,
        "estimator_failures_by_code": failures,
        "mean_error_hz": float(np.mean(e)), "mean_error_standard_error_hz": se_mean,
        "mean_error_z": float(np.mean(e)) / se_mean,
        "empirical_var_hz2": var_emp, "empirical_std_hz": math.sqrt(var_emp),
        "empirical_std_cents": 1200.0 / math.log(2.0) * math.sqrt(var_emp) / f0,
        "sandwich_std_hz_true_params_mean": math.sqrt(m_sw), "crb_std_hz_true_model_mean": math.sqrt(m_crb),
        "R_exact_sandwich_over_crb_true_params": R_exact,
        "var_over_sandwich": var_emp / m_sw, "var_over_sandwich_chi2_95ci": [v / m_sw for v in ci],
        "var_over_crb": var_emp / m_crb, "var_over_crb_chi2_95ci": [v / m_crb for v in ci],
        "plug_in_sigma_over_true_sigma_mean": float(np.mean(np.sqrt(sw_plug / sw_true))),
        "effective_dof_mean": float(np.mean(dofs)),
        "coverage_nominal_95": cov_rows,
        "wall_time_s": round(time.perf_counter() - t0, 2),
    }
    out["jacobian_finite_difference_max_rel_diff"] = max(fd_true, fd_fit)
    if xcheck:
        out["sandwich_vs_reference_analytic_max_rel_diff"] = max(xcheck)
        assert max(xcheck) < 1e-9, f"sandwich disagrees with reference.analytic: {max(xcheck):.3g}"
    c = cov_rows
    print(f"  {name:26s} T={T} fail={failures} var/sw {out['var_over_sandwich']:.3f} "
          f"[{out['var_over_sandwich_chi2_95ci'][0]:.3f},{out['var_over_sandwich_chi2_95ci'][1]:.3f}] "
          f"var/CRB {out['var_over_crb']:.3f} R_exact {R_exact:.4f} | cov sw-plug {c['sandwich_plug_in']['coverage']:.4f} "
          f"crb-plug {c['crb_plug_in']['coverage']:.4f} sw-or {c['sandwich_oracle']['coverage']:.4f} "
          f"crb-or {c['crb_oracle']['coverage']:.4f} (pred {pred_crb_cov:.4f}) bias z {out['mean_error_z']:.2f} "
          f"[{out['wall_time_s']} s]")
    return out


def main() -> None:
    started = time.perf_counter()
    print(f"M2.6 round 2: Hann-weighted M1 frequency efficiency (seed root {SEED_ROOT}, exploratory)")
    der = derivation()
    root = np.random.SeedSequence(SEED_ROOT)
    specs = [
        ("single_tone_hann", dict(N=4096, f0=441.3, K_true=1, K_fit=1, weighting="hann", snr_db=20.0, trials=2000)),
        ("harmonic8_hann_fit8", dict(N=4096, f0=441.3, K_true=8, K_fit=8, weighting="hann", snr_db=20.0, trials=2000)),
        ("single_tone_unweighted", dict(N=4096, f0=441.3, K_true=1, K_fit=1, weighting="none", snr_db=20.0,
                                        trials=2000)),
        ("harmonic8_hann_fit1_default", dict(N=4096, f0=441.3, K_true=8, K_fit=1, weighting="hann", snr_db=20.0,
                                             trials=1000)),
        ("short_record_hann", dict(N=512, f0=6.37 * FS / 512, K_true=1, K_fit=1, weighting="hann", snr_db=20.0,
                                   trials=2000)),
        ("single_tone_hann_0db", dict(N=4096, f0=441.3, K_true=1, K_fit=1, weighting="hann", snr_db=0.0, trials=1000)),
    ]
    fams = root.spawn(len(specs))
    print("E-2..E-6 Monte Carlo of the M1 estimator")
    rows = [family(name, ss, **kw) for (name, kw), ss in zip(specs, fams)]
    cfg = dsp_config.active()
    m1_src = ROOT / "src" / "dsp_lab" / "analysis" / "frequency.py"
    path = write_json("round2_estimator_efficiency", {
        "claims": ["E-1", "E-2", "E-3", "E-4", "E-5", "E-6"],
        "review_document": "docs/governance/reviews/2026-12-01_16_M2_2_ACCEPTANCE_TRANSITION_M2_3_IMPLEMENTATION.txt §11",
        "seed_label": SEED_LABEL, "seed_root": SEED_ROOT,
        "seed_derivation": "int(sha256(seed_label).hexdigest()[:16], 16) mod 2^63; families: SeedSequence(root).spawn(6) "
                           "in the order of 'families'; trials: family.spawn(trials)",
        "seed_status": "exploratory research root; spent by this run; must be refused by pre-registered M2.6 statistics",
        "refused_roots_checked": sorted(REFUSED_ROOTS),
        "device_under_study": {
            "function": "dsp_lab.analysis.frequency.estimate_frequency (read-only)",
            "method_id": "frequency.weighted-vp-sine-fit", "method_revision": 1,
            "source_sha256": hashlib.sha256(m1_src.read_bytes()).hexdigest(),
            "active_configuration": {"version": cfg.version, "sha256": cfg.sha256},
            "weighting_passed_explicitly": True,
        },
        "independent_predictions": "design, Jacobian, sandwich, CRB, plug-in refit and effective dof written in this "
                                   "script; reference.analytic.weighted_sine_fit_frequency_std_hz as a cross-check",
        "interval_rule": "f_hat +- 1.959964 * std (nominal 95 %); plug-in std from an independent refit at f_hat with "
                         "sigma-hat from the unweighted residual over the effective dof; oracle std at the true "
                         "parameters (CRB of the true model; sandwich of the fitted model)",
        "derivation": der,
        "families": rows,
    }, __file__, started)
    print(f"wrote {path} in {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
