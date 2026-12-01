#!/usr/bin/env python3
"""Verification of the localisation bound (review document 12, section 5.4) with an independent reference estimator.

Observation model (capture domain, the deconvolution does not add information): with the stimulus spectrum X_k, the
validity mask M_k, and a main path plus one echo,
    Y_k = X_k (a0 e^{-j w_k d0} + a1 e^{-j w_k d1}) + N_k,   E|N_k|^2 = v_k = n S_k   (rfft convention),
for the valid bins k (M_k = 1, k = 1 ... n/2 - 1). The parameters theta = (a0, d0, a1, d1) are all unknown: the
amplitudes are signed (polarity is the sign), the delays fractional. The Fisher information is
    I_ij = sum_k (2 / v_k) Re( dmu_k/dtheta_i conj(dmu_k/dtheta_j) ),
and the bound on the RELATIVE delay d1 - d0 (what the analysis reports) is g^T I^-1 g with g = (0, -1, 0, 1).
It is compared with the single-parameter bound used in cycle 2 (1 / I_d1d1).

The reference estimator is independent of the production code: nonlinear weighted least squares in the capture
domain (scipy.optimize.least_squares, residuals (Y_k - mu_k) / sqrt(v_k)), started at the truth, so it measures
efficiency, not detection. Noise kinds: white, and AR(1) coloured with a known spectrum. Weighted with the true
spectrum, with a misestimated spectrum (x 0.5 to x 2 tilt), unweighted in the capture domain, and unweighted in the
reconstruction domain (equivalent to capture-domain weights |G_k|^2: the cycle-2 production situation).

  python scripts/m2_2/crb_verification.py --out results/m2.2/cycle3/crb_verification.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
_spec = importlib.util.spec_from_file_location("ds", ROOT / "scripts" / "m2_2" / "detection_statistics.py")
DS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DS)

FS = DS.FS


def setup(f2: float):
    """Stimulus, its spectrum on the analysis DFT grid, and the valid-bin mask of the production estimate."""
    x = DS.sweep_stimulus(f2)
    xp = np.concatenate([x, np.zeros(DS.SW_PAD)])
    est = DS.transfer.estimate_aperiodic(x, xp, FS)              # noiseless: the mask of excited bins
    n = int(est.n_fft)
    X = np.fft.rfft(xp, n)
    M = np.asarray(est.magnitude_valid, dtype=bool).copy()
    M[0] = False
    M[-1] = False                                               # DC and Nyquist excluded (real-valued bins)
    return xp, X, M, n


def mu(theta, X, w):
    a0, d0, a1, d1 = theta
    return X * (a0 * np.exp(-1j * w * d0) + a1 * np.exp(-1j * w * d1))


def jac(theta, X, w):
    a0, d0, a1, d1 = theta
    e0, e1 = np.exp(-1j * w * d0), np.exp(-1j * w * d1)
    return np.stack([X * e0, -1j * w * a0 * X * e0, X * e1, -1j * w * a1 * X * e1], axis=1)


def fisher(theta, X, w, v):
    J = jac(theta, X, w)
    return 2.0 * np.real((J.conj().T * (1.0 / v)) @ J)


def rel_bound(I):
    g = np.array([0.0, -1.0, 0.0, 1.0])
    try:
        return float(np.sqrt(g @ np.linalg.solve(I, g)))
    except np.linalg.LinAlgError:
        return float("nan")


def ar1_psd(pole: float, n: int) -> np.ndarray:
    k = np.arange(n // 2 + 1)
    return 1.0 / np.abs(1.0 - pole * np.exp(-2j * np.pi * k / n)) ** 2


def fit(Y, X, w, v, theta0):
    sv = np.sqrt(v)

    def res(t):
        r = (Y - mu(t, X, w)) / sv
        return np.concatenate([r.real, r.imag])
    sol = least_squares(res, theta0, method="lm", xtol=1e-14, ftol=1e-14, gtol=1e-14, max_nfev=200)
    return sol.x, bool(sol.success)


def run(f2: float, d1: int, snr: float, noise: str, trials: int, seed: int) -> dict:
    xp, X, M, n = setup(f2)
    k = np.flatnonzero(M)
    w = 2.0 * np.pi * k / n
    Xk = X[k]
    sigma = DS.SWEEP_SIGMA
    peak, sv = DS.sweep_profile(f2)
    a1 = snr * sigma * float(sv[d1]) / peak                          # a/sigma = snr in the reconstruction
    theta = np.array([1.0, 0.0, a1, float(d1)])
    pole = 0.8
    S = np.ones(n // 2 + 1) if noise == "white" else ar1_psd(pole, n)
    var_time = 1.0 if noise == "white" else 1.0 / (1.0 - pole ** 2)
    S = S / var_time                                                 # unit time-domain variance, scaled below
    v = n * sigma ** 2 * S[k]
    I = fisher(theta, Xk, w, v)
    bound_full = rel_bound(I)
    bound_single = float(1.0 / np.sqrt(I[3, 3]))
    rng = np.random.default_rng(seed)
    errs = {"weighted_true": [], "weighted_misestimated": [], "unweighted": [], "reconstruction_unweighted": []}
    pk = np.abs(X) ** 2
    G2 = (np.abs(Xk) / (np.abs(Xk) ** 2 + 1e-3 * pk.max())) ** 2      # |G|^2 of the beta = 1e-3 deconvolution
    fails = {key: 0 for key in errs}
    tilt = np.linspace(0.5, 2.0, k.size)                              # a misestimated spectrum (x 0.5 ... x 2)
    t0 = time.time()
    for _ in range(trials):
        e = rng.standard_normal(xp.size + 1024)
        if noise != "white":
            from scipy.signal import lfilter
            e = lfilter([1.0], [1.0, -pole], e)[1024:] * np.sqrt(1.0 - pole ** 2)
        else:
            e = e[1024:]
        y = DS.P.echoes(xp, [(d1, a1)]) + sigma * e
        Y = np.fft.rfft(y, n)[k]
        for key, vv in (("weighted_true", v), ("weighted_misestimated", v * tilt), ("unweighted", np.full(k.size, v.mean())),
                        ("reconstruction_unweighted", v.mean() / (G2 / G2.mean()))):
            est, ok = fit(Y, Xk, w, vv, theta)
            fails[key] += not ok
            errs[key].append((est[3] - est[1]) - (theta[3] - theta[1]))
    out = {"f2_hz": f2, "delay_samples": d1, "a_over_sigma": snr, "noise": noise, "trials": trials,
           "valid_bins": int(k.size), "n_fft": n,
           "bound_relative_delay_full_fisher": bound_full, "bound_single_parameter": bound_single,
           "full_over_single": bound_full / bound_single, "seconds": round(time.time() - t0, 1)}
    for key, ev in errs.items():
        ev = np.asarray(ev)
        z = ev / bound_full
        out[key] = {"bias": float(ev.mean()), "sd": float(ev.std(ddof=1)), "rms": float(np.sqrt(np.mean(ev ** 2))),
                    "median_abs": float(np.median(np.abs(ev))), "p95_abs": float(np.percentile(np.abs(ev), 95)),
                    "max_abs": float(np.max(np.abs(ev))), "sd_over_bound": float(ev.std(ddof=1) / bound_full),
                    "p95_abs_standardised": float(np.percentile(np.abs(z), 95)), "fit_failures": fails[key]}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--trials", type=int, default=200)
    a = ap.parse_args(argv)
    rows = []
    seed = 2026120301
    for f2 in (1250.0, 2500.0, 5000.0, 10000.0):
        for d1 in (40, 300):
            for noise in ("white", "coloured"):
                rows.append(run(f2, d1, 10.0, noise, a.trials, seed))
                seed += 1
                r = rows[-1]
                print(f"{f2:6g} d={d1:4d} {noise:8s} full/single {r['full_over_single']:.3f} "
                      f"sd/bound: true {r['weighted_true']['sd_over_bound']:.3f} mis "
                      f"{r['weighted_misestimated']['sd_over_bound']:.3f} unw {r['unweighted']['sd_over_bound']:.3f} "
                      f"recon-unw {r['reconstruction_unweighted']['sd_over_bound']:.3f}")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"purpose": __doc__.splitlines()[0], "commit": commit, "seed_start": 2026120301,
                                       "python": sys.version.split()[0], "numpy": np.__version__, "rows": rows},
                                      indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
