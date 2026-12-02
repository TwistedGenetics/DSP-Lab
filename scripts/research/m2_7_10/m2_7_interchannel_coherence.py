#!/usr/bin/env python3
"""M2.7 research check V7-1: inter-channel correlation, mid/side and coherence of known mixtures.

Claims checked (plan docs/M2_7_RESEARCH_PLAN.md, sections 2 and 6):

 Part A (deterministic, exact orthogonality; no seeds). s, u, v are unit-power multisines on pairwise disjoint sets of
 DFT bins of one period N, so they are exactly orthogonal over the period. For L = a s + b u and R = c s + d v:
  A1. zero-lag correlation coefficient rho = sum(L R) / sqrt(sum(L^2) sum(R^2)) = a c / sqrt((a^2 + b^2)(c^2 + d^2));
  A2. mid/side powers P_M = (P_L + P_R + 2 C) / 4 and P_S = (P_L + P_R - 2 C) / 4 with M = (L + R)/2, S = (L - R)/2,
      C = rho sqrt(P_L P_R); mono-sum change 10 log10(P_{L+R} / (P_L + P_R)) = 10 log10(1 + 2 C / (P_L + P_R));
      anti-phase (c = -a, b = d = 0) cancels in the mono sum to rounding;
  A3. circular delay of D samples of a multisine between channels: zero-lag rho = sum_k P_k cos(omega_k D) / sum_k P_k,
      and the circular cross-correlation peaks at lag D.

 Part B (Monte Carlo with a label-derived seed root; white Gaussian sources, flat mixing). True magnitude-squared
 coherence (MSC) gamma^2 = rho^2 at every frequency. Welch MSC with n_d non-overlapped segments of N_seg samples:
  B1. bias of the MSC estimate: E[gamma_hat^2] = 1/n_d exactly when gamma = 0 (Gaussian data, independent segments),
      and approximately gamma^2 + (1 - gamma^2)^2 / n_d otherwise (first-order; Carter, Knapp and Nuttall 1973 give
      the exact distribution, not re-derived here); compared within the Monte Carlo standard error;
  B2. inter-channel delay misalignment: with R = s delayed by D samples (a true delay, not circular) and gamma = 1, the
      expected cross-spectrum is scaled by the normalised window autocorrelation rho_w(D) = sum w[n] w[n+D] / sum w^2
      (rectangular: 1 - D/N_seg), so gamma_hat^2 is approximately rho_w(D)^2 for large n_d. Checked for rectangular
      and Hann segments. scipy.signal.coherence is run once as a third, independent cross-check of the Welch code.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_7_10/m2_7_interchannel_coherence.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402

LABEL = "DSP-Lab research M2.7-M2.10 round 1: V7-1 inter-channel coherence"


def multisine(N: int, bins: np.ndarray, phases: np.ndarray) -> np.ndarray:
    """Unit-power multisine sum_k A cos(2 pi k n / N + phi_k), argument reduced exactly modulo N."""
    n = np.arange(N, dtype=np.int64)
    x = np.zeros(N)
    for k, ph in zip(bins, phases):
        x += np.cos(2.0 * np.pi * ((int(k) * n) % N).astype(np.float64) / N + ph)
    return x / math.sqrt(len(bins) / 2.0)


def welch_msc(x: np.ndarray, y: np.ndarray, nseg: int, window: np.ndarray, hop: int) -> np.ndarray:
    starts = range(0, x.size - nseg + 1, hop)
    Sxx = Syy = 0.0
    Sxy = 0.0j
    for s0 in starts:
        X = np.fft.rfft(window * x[s0:s0 + nseg])
        Y = np.fft.rfft(window * y[s0:s0 + nseg])
        Sxx = Sxx + np.abs(X) ** 2
        Syy = Syy + np.abs(Y) ** 2
        Sxy = Sxy + np.conj(X) * Y
    return np.abs(Sxy) ** 2 / (Sxx * Syy)


def main() -> int:
    ok = True
    out: dict = {"claims": {}}

    # ---------------- Part A: deterministic ----------------
    N = 4096
    idx = np.arange(1, N // 2)  # interior bins
    s_bins, u_bins, v_bins = idx[0::3][:200], idx[1::3][:200], idx[2::3][:200]
    ph = lambda m, k: (2.0 * np.pi * ((m * 7919 + 104729 * np.arange(k)) % 1000) / 1000.0)  # fixed, not random
    s = multisine(N, s_bins, ph(1, 200))
    u = multisine(N, u_bins, ph(2, 200))
    v = multisine(N, v_bins, ph(3, 200))
    a_rows = []
    for a, b, c, d in ((1.0, 0.0, 1.0, 0.0), (1.0, 0.5, 0.8, 0.3), (1.0, 1.0, 1.0, 1.0), (0.7, 0.2, -0.7, 0.2),
                       (1.0, 0.0, -1.0, 0.0), (1.0, 0.0, 0.0, 1.0), (0.3, 1.0, 1.2, 0.1)):
        L = a * s + b * u
        R = c * s + d * v
        PL, PR = math.fsum(L * L) / N, math.fsum(R * R) / N
        Cv = math.fsum(L * R) / N
        rho = Cv / math.sqrt(PL * PR)
        rho_pred = a * c / math.sqrt((a * a + b * b) * (c * c + d * d))
        M, S = (L + R) / 2, (L - R) / 2
        PM, PS = math.fsum(M * M) / N, math.fsum(S * S) / N
        mono = L + R
        Pmono = math.fsum(mono * mono) / N
        row = {"a": a, "b": b, "c": c, "d": d, "rho": rho, "rho_predicted": rho_pred,
               "abs_err_rho": abs(rho - rho_pred),
               "mid_power": PM, "mid_power_predicted": (PL + PR + 2 * Cv) / 4,
               "side_power": PS, "side_power_predicted": (PL + PR - 2 * Cv) / 4,
               "mono_sum_power": Pmono}
        pred_mono = (a + c) ** 2 + b * b + d * d
        row["mono_sum_power_predicted"] = pred_mono
        row["mono_change_db"] = (10 * math.log10(Pmono / (PL + PR))) if Pmono > 0 else "-inf"
        row["pass"] = (abs(rho - rho_pred) < 1e-12 and abs(PM - row["mid_power_predicted"]) < 1e-12
                       and abs(PS - row["side_power_predicted"]) < 1e-12 and abs(Pmono - pred_mono) < 1e-12)
        ok &= row["pass"]
        a_rows.append(row)
    # A3: circular delay of a multisine
    d_rows = []
    for D in (0, 1, 3, 10, 48):
        Rd = np.roll(s, D)  # Rd[n] = s[n - D] circularly
        rho = math.fsum(s * Rd) / math.sqrt(math.fsum(s * s) * math.fsum(Rd * Rd))
        pred = float(np.mean(np.cos(2 * np.pi * s_bins * D / N)))  # equal powers per line
        xc = np.fft.irfft(np.conj(np.fft.rfft(s)) * np.fft.rfft(Rd), N)
        d_rows.append({"delay_samples": D, "rho_zero_lag": rho, "rho_predicted": pred,
                       "abs_err": abs(rho - pred), "xcorr_peak_lag": int(np.argmax(xc))})
        ok &= abs(rho - pred) < 1e-12 and int(np.argmax(xc)) == D
    out["claims"]["A_deterministic"] = {
        "N": N, "criterion": "absolute error < 1e-12 (a-priori: float64 sums of 4096 O(1) terms)",
        "mixtures": a_rows, "circular_delay": d_rows}

    # ---------------- Part B: Monte Carlo ----------------
    root = C.label_root(LABEL)
    rng = np.random.default_rng(root)
    nseg, nd = 512, 16
    rect = np.ones(nseg)
    hann = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(nseg) / nseg)  # periodic Hann (contract C5)
    interior = slice(1, nseg // 2)
    b1 = []
    trials = 40
    for g2 in (0.0, 0.25, 0.5, 0.9):
        vals = []
        for _ in range(trials):
            sr = rng.standard_normal(nseg * nd)
            ur = rng.standard_normal(nseg * nd)
            vr = rng.standard_normal(nseg * nd)
            # L = s + k u, R = s + k v (unit-variance sources): rho = 1/(1 + k^2); k chosen so that rho^2 = g2
            if g2 == 0.0:
                L, R = ur, vr
            else:
                rho = math.sqrt(g2)
                k = math.sqrt(1.0 / rho - 1.0)
                L, R = sr + k * ur, sr + k * vr
            vals.append(welch_msc(L, R, nseg, rect, nseg)[interior])
        vals = np.concatenate(vals)
        mean, se = float(vals.mean()), float(vals.std(ddof=1) / math.sqrt(vals.size))
        pred = g2 + (1 - g2) ** 2 / nd if g2 > 0 else 1.0 / nd
        z = (mean - pred) / se
        b1.append({"gamma2_true": g2, "n_d": nd, "n_values": int(vals.size), "mean_gamma2_hat": mean,
                   "mc_standard_error": se, "predicted_mean": pred,
                   "predicted_kind": "exact" if g2 == 0 else "first-order approximation", "z": z})
    # bins within one trial are independent for white Gaussian data and a rectangular window; the trials are independent
    out["claims"]["B1_msc_bias"] = {"rows": b1, "window": "rectangular, non-overlapped",
                                    "note": "z reported; |z| <= 3 expected for the exact case, approximation shown"}

    b2 = []
    total = nseg * 64
    for wname, w in (("rectangular", rect), ("hann", hann)):
        for D in (0, 16, 64, 128, 256):
            x = rng.standard_normal(total + D)
            L = x[D:]            # L[n] = x[n + D]
            R = x[:total]        # R[n] = x[n] = L[n - D]: R lags L by D samples
            msc = welch_msc(L, R, nseg, w, nseg)[interior]
            rw = float(np.sum(w[:nseg - D] * w[D:]) / np.sum(w * w))
            pred1 = rw * rw + (1 - rw * rw) ** 2 / (total // nseg)
            se = float(msc.std(ddof=1) / math.sqrt(msc.size))
            b2.append({"window": wname, "delay_samples": D, "n_d": total // nseg, "mean_gamma2_hat": float(msc.mean()),
                       "mc_standard_error": se, "rho_w": rw, "predicted_rho_w_squared": rw * rw,
                       "predicted_with_first_order_bias": pred1,
                       "z_vs_first_order": (float(msc.mean()) - pred1) / se if se > 0 else None,
                       "note": "Hann bins are correlated with their neighbours, so se understates the error"
                               if wname == "hann" else "rectangular bins independent for white Gaussian data"})
    # independent cross-check of the Welch code by scipy (one case)
    from scipy.signal import coherence

    x = rng.standard_normal(nseg * 32)
    y = 0.6 * x + 0.8 * rng.standard_normal(nseg * 32)
    _, cs = coherence(x, y, window="boxcar", nperseg=nseg, noverlap=0, detrend=False)
    own = welch_msc(x, y, nseg, rect, nseg)
    scipy_diff = float(np.max(np.abs(cs[1:-1] - own[1:-1])))
    ok &= scipy_diff < 1e-12
    out["claims"]["B2_delay_misalignment"] = {"rows": b2, "scipy_cross_check_max_abs_diff": scipy_diff}
    out["seed"] = {"label": LABEL, "root": root, "rule": "int(sha256(label).hexdigest()[:16], 16) % 2**63",
                   "generator": "numpy.random.default_rng(root) (PCG64)", "status": "spent (research round 1)"}
    out["deterministic_checks_pass"] = bool(ok)
    path = C.write_result("m2_7_interchannel_coherence", out)
    print(f"wrote {path}; deterministic checks pass: {ok}; seed root {root}")
    for r in b1:
        print("B1", r["gamma2_true"], round(r["mean_gamma2_hat"], 5), round(r["predicted_mean"], 5), round(r["z"], 2))
    for r in b2:
        print("B2", r["window"], r["delay_samples"], round(r["mean_gamma2_hat"], 4), round(r["predicted_rho_w_squared"], 4),
              round(r["predicted_with_first_order_bias"], 4))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
