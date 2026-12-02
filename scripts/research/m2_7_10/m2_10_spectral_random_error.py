#!/usr/bin/env python3
"""M2.10 research check V10-1: random-error models of averaged spectral estimates and the coverage of intervals
built from them (Monte Carlo, label-derived seed root).

Claims checked (plan docs/M2_10_RESEARCH_PLAN.md, sections 2 and 6):

 1. Auto-spectrum, white Gaussian noise, n_d non-overlapped rectangular segments: at interior bins
    G_hat / G ~ chi^2_{2 n_d} / (2 n_d) (exact), so the normalised random error is 1/sqrt(n_d) and the interval
    [2 n_d G_hat / chi^2_{2n_d, 0.975}, 2 n_d G_hat / chi^2_{2n_d, 0.025}] covers G with probability 0.95 exactly.
    Coverage is checked with a 99 % Clopper-Pearson interval on the Monte Carlo count.
 2. Overlapped segments (periodic Hann, 50 %): Welch (1967) variance ratio
        var(G_hat)/G^2 = (1/K) [1 + 2 sum_{j=1}^{K-1} (1 - j/K) rho_w(j)^2],  rho_w(j) = sum w[n] w[n + jH] / sum w^2,
    exact for white Gaussian noise at interior bins away from DC and Nyquist (the pseudo-covariance term is
    neglected there). Effective degrees of freedom nu_eff = 2 / ratio. Coverage of the chi-square interval with the
    naive nu = 2K and with nu_eff is reported: the naive interval under-covers.
 3. H1 frequency-response estimate with output noise only (x white, y = x + n): the first-order random errors
    (Bendat and Piersol, Random Data, 4th ed., chapter 9; formula as commonly quoted, book not re-read here)
        eps[|H_hat|] ~ sqrt(1 - gamma^2) / (|gamma| sqrt(2 n_d)),   sd[phase_hat] ~ the same value in radians,
    compared with the Monte Carlo spread for gamma^2 = 0.5, 0.9, 0.99 and n_d = 8, 32; and the coverage of the nominal
    95 % interval |H_hat| (1 -/+ 1.96 eps) with eps from the true gamma^2 and from the plug-in gamma_hat^2.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_7_10/m2_10_spectral_random_error.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402
from scipy.stats import beta, chi2  # noqa: E402

LABEL = "DSP-Lab research M2.7-M2.10 round 1: V10-1 spectral random error"


def clopper_pearson(k: int, n: int, conf: float = 0.99) -> tuple[float, float]:
    a = 1 - conf
    lo = 0.0 if k == 0 else float(beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi


def segments_spectra(x: np.ndarray, nseg: int, hop: int, w: np.ndarray) -> np.ndarray:
    starts = np.arange(0, x.size - nseg + 1, hop)
    frames = np.stack([w * x[s:s + nseg] for s in starts])
    return np.fft.rfft(frames, axis=1)


def main() -> int:
    root = C.label_root(LABEL)
    rng = np.random.default_rng(root)
    out: dict = {"claims": {}}
    ok = True
    nseg = 256
    interior = slice(4, nseg // 2 - 4)  # away from DC and Nyquist (pseudo-covariance term)
    rect = np.ones(nseg)
    hann = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(nseg) / nseg)

    # 1. exact chi-square law, non-overlapped rectangular
    rows1 = []
    trials = 120
    for nd in (8, 32):
        vals = []
        for _ in range(trials):
            X = segments_spectra(rng.standard_normal(nseg * nd), nseg, nseg, rect)
            G = np.mean(np.abs(X[:, interior]) ** 2, axis=0) / nseg  # E = 1 for unit white noise
            vals.append(G)
        g = np.concatenate(vals)
        nu = 2 * nd
        lo, hi = nu * g / chi2.ppf(0.975, nu), nu * g / chi2.ppf(0.025, nu)
        k = int(np.sum((lo <= 1.0) & (1.0 <= hi)))
        cp = clopper_pearson(k, g.size)
        row = {"n_d": nd, "n_values": int(g.size), "mean": float(g.mean()), "normalised_sd": float(g.std(ddof=1)),
               "predicted_sd": 1 / math.sqrt(nd), "coverage_95": k / g.size, "coverage_cp99": cp,
               "pass": cp[0] <= 0.95 <= cp[1]}
        ok &= row["pass"]
        rows1.append(row)
    out["claims"]["1_chi_square_exact"] = {"rows": rows1, "criterion": "0.95 inside the 99 % Clopper-Pearson interval",
                                           "note": "bins of one trial are independent (white Gaussian, rectangular)"}

    # 2. 50 % overlapped Hann: Welch variance ratio and effective dof
    rows2 = []
    hop = nseg // 2
    for K in (7, 31):
        rho = [float(np.sum(hann[:nseg - j * hop] * hann[j * hop:]) / np.sum(hann * hann)) if j * hop < nseg else 0.0
               for j in range(1, K)]
        ratio = (1 + 2 * sum((1 - j / K) * r * r for j, r in enumerate(rho, start=1))) / K
        nu_eff = 2 / ratio
        vals = []
        for _ in range(trials):
            X = segments_spectra(rng.standard_normal(hop * (K + 1)), nseg, hop, hann)
            vals.append(np.mean(np.abs(X[:, interior]) ** 2, axis=0) / np.sum(hann * hann))
        g = np.concatenate(vals)
        cover = {}
        for name, nu in (("naive_2K", 2 * K), ("welch_nu_eff", nu_eff)):
            lo, hi = nu * g / chi2.ppf(0.975, nu), nu * g / chi2.ppf(0.025, nu)
            k = int(np.sum((lo <= 1.0) & (1.0 <= hi)))
            cover[name] = {"nu": nu, "coverage_95": k / g.size, "cp99": clopper_pearson(k, g.size)}
        rows2.append({"K_segments": K, "rho_w_lag1": rho[0], "welch_variance_ratio": ratio, "nu_eff": nu_eff,
                      "mc_variance": float(g.var(ddof=1)), "mc_mean": float(g.mean()), "n_values": int(g.size),
                      "coverage": cover,
                      "note": "Hann bins are correlated with neighbours; the CP interval treats them as independent"})
    out["claims"]["2_overlap_effective_dof"] = {"rows": rows2}

    # 3. H1 random errors
    rows3 = []
    for nd in (8, 32):
        for g2 in (0.5, 0.9, 0.99):
            sn2 = 1 / g2 - 1  # y = x + n, var(n) = sn2 -> gamma^2 = 1/(1 + sn2)
            mag, ph, cov_true, cov_plug = [], [], 0, 0
            for _ in range(trials):
                x = rng.standard_normal(nseg * nd)
                y = x + math.sqrt(sn2) * rng.standard_normal(nseg * nd)
                X = segments_spectra(x, nseg, nseg, rect)[:, interior]
                Y = segments_spectra(y, nseg, nseg, rect)[:, interior]
                Gxx = np.mean(np.abs(X) ** 2, axis=0)
                Gyy = np.mean(np.abs(Y) ** 2, axis=0)
                Gxy = np.mean(np.conj(X) * Y, axis=0)
                H = Gxy / Gxx
                gh2 = np.abs(Gxy) ** 2 / (Gxx * Gyy)
                m = np.abs(H)
                mag.append(m)
                ph.append(np.angle(H))
                eps_t = math.sqrt(1 - g2) / (math.sqrt(g2) * math.sqrt(2 * nd))
                eps_p = np.sqrt(1 - gh2) / (np.sqrt(gh2) * math.sqrt(2 * nd))
                cov_true += int(np.sum(np.abs(m - 1) <= 1.96 * eps_t * m))
                cov_plug += int(np.sum(np.abs(m - 1) <= 1.96 * eps_p * m))
            mag = np.concatenate(mag)
            ph = np.concatenate(ph)
            nv = mag.size
            eps = math.sqrt(1 - g2) / (math.sqrt(g2) * math.sqrt(2 * nd))
            rows3.append({"n_d": nd, "gamma2": g2, "n_values": int(nv), "predicted_eps": eps,
                          "mc_rel_sd_magnitude": float(mag.std(ddof=1)), "mc_mean_magnitude": float(mag.mean()),
                          "mc_sd_phase_rad": float(ph.std(ddof=1)),
                          "ratio_mc_to_predicted_magnitude": float(mag.std(ddof=1)) / eps,
                          "ratio_mc_to_predicted_phase": float(ph.std(ddof=1)) / eps,
                          "coverage_nominal_95_true_gamma": cov_true / nv,
                          "coverage_nominal_95_plugin_gamma": cov_plug / nv,
                          "coverage_true_cp99": clopper_pearson(cov_true, nv)})
    out["claims"]["3_h1_random_error"] = {"rows": rows3, "note": "first-order formulas: ratios and coverages are "
                                          "reported as measurements of the approximation, not as pass/fail"}
    out["seed"] = {"label": LABEL, "root": root, "rule": "int(sha256(label).hexdigest()[:16], 16) % 2**63",
                   "generator": "numpy.random.default_rng(root) (PCG64)", "status": "spent (research round 1)"}
    out["exact_checks_pass"] = bool(ok)
    path = C.write_result("m2_10_spectral_random_error", out)
    print(f"wrote {path}; exact checks pass: {ok}; seed root {root}")
    for r in rows1:
        print("1", r["n_d"], round(r["normalised_sd"], 4), round(r["predicted_sd"], 4), r["coverage_95"], r["coverage_cp99"])
    for r in rows2:
        print("2", r["K_segments"], round(r["welch_variance_ratio"], 5), round(r["mc_variance"], 5), round(r["nu_eff"], 2),
              {k: round(v["coverage_95"], 4) for k, v in r["coverage"].items()})
    for r in rows3:
        print("3", r["n_d"], r["gamma2"], round(r["ratio_mc_to_predicted_magnitude"], 3),
              round(r["ratio_mc_to_predicted_phase"], 3), round(r["coverage_nominal_95_true_gamma"], 4),
              round(r["coverage_nominal_95_plugin_gamma"], 4))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
