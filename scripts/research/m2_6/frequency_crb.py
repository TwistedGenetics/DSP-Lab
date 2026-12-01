"""M2.6 research verification: CRB-referenced confidence for oscillator frequency (tuning in cents).

Exploratory Monte Carlo evidence for a specification decision. It is NOT calibration or held-out evidence: the seed
root below is a research root and must be refused by any later pre-registered M2.6 statistics run.

Claims checked (docs/M2_6_IMPLEMENTATION_PLAN.md, R3 / R5.1 rows marked "Verified here"):

V-CRB-1  For a harmonic oscillator s[n] = c0 + sum_k a_k cos(2 pi k f n/fs) + b_k sin(2 pi k f n/fs) in white Gaussian
         noise, the exact Cramer-Rao bound of f (Fisher information J^T J / sigma^2 over all 2K + 2 parameters) is
         close to the asymptotic harmonic bound var(omega_0) = 24 sigma^2 / (N (N^2 - 1) sum_k k^2 A_k^2)
         (single tone: Rife and Boorstyn 1974; harmonic: the same Fisher information summed over harmonics).
V-CRB-2  An unweighted harmonic nonlinear least-squares estimator (written here, independent of dsp_lab.analysis)
         attains the exact CRB at 20 dB per-sample SNR, N = 4096 (empirical variance / CRB with a chi-square CI).
V-CRB-3  A Hann-weighted estimator (the M1 default weighting) does NOT attain the CRB; its variance matches the
         sandwich covariance (J^T W J)^-1 (J^T W^2 J) (J^T W J)^-1 sigma^2. Confidence intervals must therefore use
         the estimator's own covariance, with the CRB reported as an efficiency reference.
V-CRB-4  Plug-in 95 % intervals f^ +- 1.96 sigma^_f (sigma^ from the residual, amplitudes from the fit, covariance of the
         estimator actually used) have empirical coverage consistent with 95 % (Clopper-Pearson 95 % interval).
         The tuning standard deviation in cents is 1200 / ln 2 * sigma_f / f.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/frequency_crb.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: three agents share a 2-CPU machine

import hashlib  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import scipy.optimize  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import write_json  # noqa: E402

SEED_LABEL = "DSP-LAB M2.6 research frequency-CRB exploratory (not pre-registered)"
SEED_ROOT = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63)

FS = 48000.0
N = 4096
F0 = 441.3  # 37.65 bins: not coherent
SIGMA = math.sqrt(1.0 / (2 * 100.0))  # unit fundamental at 20 dB per-sample SNR
TRIALS = 300


def design(f: float, K: int) -> np.ndarray:
    n = np.arange(N, dtype=np.float64)
    cols = [np.ones(N)]
    for k in range(1, K + 1):
        c = (k * f / FS) * n
        th = 2 * np.pi * (c - np.floor(c))
        cols += [np.cos(th), np.sin(th)]
    return np.column_stack(cols)


def jacobian(f: float, coef: np.ndarray, K: int) -> np.ndarray:
    n = np.arange(N, dtype=np.float64)
    A = design(f, K)
    d = np.zeros(N)
    for k in range(1, K + 1):
        a, b = coef[2 * k - 1], coef[2 * k]
        c = (k * f / FS) * n
        th = 2 * np.pi * (c - np.floor(c))
        d += (2 * np.pi * k * n / FS) * (-a * np.sin(th) + b * np.cos(th))
    return np.column_stack([A, d])


def freq_std(f: float, coef: np.ndarray, K: int, sigma: float, w: np.ndarray | None) -> float:
    J = jacobian(f, coef, K)
    if w is None:
        M = J.T @ J
        return math.sqrt(np.linalg.inv(M)[-1, -1]) * sigma
    JW = J * w[:, None]
    Mi = np.linalg.inv(J.T @ JW)
    S = JW.T @ JW
    return math.sqrt((Mi @ S @ Mi)[-1, -1]) * sigma


def wrss(y: np.ndarray, f: float, K: int, sw: np.ndarray | None) -> float:
    A = design(f, K)
    if sw is not None:
        A = A * sw[:, None]
        y = y * sw
    Q, _ = np.linalg.qr(A)
    r = y - Q @ (Q.T @ y)
    return float(r @ r)


def estimate(y: np.ndarray, K: int, w: np.ndarray | None) -> tuple[float, np.ndarray, float]:
    sw = None if w is None else np.sqrt(w)
    df = FS / N
    grid = F0 + df * np.linspace(-0.5, 0.5, 21)
    vals = [wrss(y, f, K, sw) for f in grid]
    i = int(np.argmin(vals))
    lo, hi = grid[max(i - 1, 0)], grid[min(i + 1, grid.size - 1)]
    res = scipy.optimize.minimize_scalar(lambda f: wrss(y, f, K, sw), bounds=(lo, hi), method="bounded",
                                         options={"xatol": 1e-7 * df})
    fh = float(res.x)
    A = design(fh, K)
    if sw is None:
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    else:
        coef, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
    r = y - A @ coef
    s2 = float(r @ r) / (N - (2 * K + 2))  # unweighted residual variance estimate
    return fh, coef, math.sqrt(s2)


def run(model: str, weighting: str, rng_root: np.random.SeedSequence) -> dict:
    K = 1 if model == "single_tone" else 8
    amps = np.array([1.0 / k for k in range(1, K + 1)])
    w = None if weighting == "none" else np.sin(np.pi * np.arange(N) / N) ** 2
    n = np.arange(N, dtype=np.float64)
    errs, z_true, cover, crbs, preds = [], [], [], [], []
    for child in rng_root.spawn(TRIALS):
        rng = np.random.default_rng(child)
        ph = rng.uniform(0, 2 * np.pi, K)
        coef = np.zeros(2 * K + 2)
        coef[1::2][:K] = amps * np.sin(ph)  # cos column: A sin(phi); sin column: A cos(phi) => A sin(theta + phi)
        coef[2::2][:K] = amps * np.cos(ph)
        y = design(F0, K) @ coef[:-1] + SIGMA * rng.standard_normal(N)
        fh, ch, sh = estimate(y, K, w)
        crb = freq_std(F0, coef[:-1], K, SIGMA, None)  # exact CRB at the true parameters
        pred = freq_std(F0, coef[:-1], K, SIGMA, w)  # predicted std of THIS estimator (sandwich for weights)
        plug = freq_std(fh, ch, K, sh, w)  # plug-in std from the data alone
        errs.append(fh - F0)
        crbs.append(crb)
        preds.append(pred)
        z_true.append((fh - F0) / pred)
        cover.append(abs(fh - F0) <= 1.959963984540054 * plug)
    errs = np.array(errs)
    T = len(errs)
    var_emp = float(np.var(errs, ddof=1))
    crb_mean = float(np.mean(np.square(crbs)))
    pred_mean = float(np.mean(np.square(preds)))
    lo_q, hi_q = scipy.stats.chi2.ppf([0.975, 0.025], T - 1)
    ratio_ci = [var_emp * (T - 1) / lo_q, var_emp * (T - 1) / hi_q]
    c = int(np.sum(cover))
    cp = [float(scipy.stats.beta.ppf(0.025, c, T - c + 1)) if c > 0 else 0.0,
          float(scipy.stats.beta.ppf(0.975, c + 1, T - c)) if c < T else 1.0]
    asym = math.sqrt(24 * SIGMA ** 2 / (N * (N * N - 1) * float(np.sum((np.arange(1, K + 1) * amps) ** 2)))) * FS / (2 * np.pi)
    out = {
        "model": model, "harmonics": K, "weighting": weighting, "trials": T,
        "f0_hz": F0, "fs_hz": FS, "N": N, "sigma": SIGMA, "amplitudes": amps.tolist(),
        "crb_std_hz_exact_mean": math.sqrt(crb_mean), "crb_std_hz_asymptotic": asym,
        "crb_exact_over_asymptotic": math.sqrt(crb_mean) / asym,
        "predicted_std_hz_of_estimator": math.sqrt(pred_mean),
        "empirical_std_hz": math.sqrt(var_emp),
        "empirical_mean_error_hz": float(np.mean(errs)),
        "variance_ratio_empirical_over_crb": var_emp / crb_mean,
        "variance_ratio_empirical_over_crb_95ci": [v / crb_mean for v in ratio_ci],
        "variance_ratio_empirical_over_predicted": var_emp / pred_mean,
        "variance_ratio_empirical_over_predicted_95ci": [v / pred_mean for v in ratio_ci],
        "standardised_error_std": float(np.std(z_true, ddof=1)),
        "coverage_95_plug_in": c / T, "coverage_clopper_pearson_95": cp,
        "empirical_std_cents": 1200 / math.log(2) * math.sqrt(var_emp) / F0,
        "crb_std_cents": 1200 / math.log(2) * math.sqrt(crb_mean) / F0,
    }
    print(f"  {model:11s} {weighting:4s}: std {out['empirical_std_hz']:.3e} Hz ({out['empirical_std_cents']:.4f} c); "
          f"CRB {out['crb_std_hz_exact_mean']:.3e} (asym ratio {out['crb_exact_over_asymptotic']:.4f}); "
          f"var/CRB {out['variance_ratio_empirical_over_crb']:.3f} [{out['variance_ratio_empirical_over_crb_95ci'][0]:.3f},"
          f"{out['variance_ratio_empirical_over_crb_95ci'][1]:.3f}]; var/pred {out['variance_ratio_empirical_over_predicted']:.3f}"
          f"; coverage {c}/{T} CP [{cp[0]:.3f},{cp[1]:.3f}]")
    return out


def main() -> None:
    started = time.perf_counter()
    print(f"M2.6 research: frequency CRB (seed root {SEED_ROOT}, exploratory)")
    root = np.random.SeedSequence(SEED_ROOT)
    fams = root.spawn(4)
    rows = []
    for fam, (model, wt) in zip(fams, [("single_tone", "none"), ("single_tone", "hann"),
                                       ("harmonic_8", "none"), ("harmonic_8", "hann")]):
        rows.append(run(model, wt, fam))
    path = write_json("frequency_crb", {
        "claims": ["V-CRB-1", "V-CRB-2", "V-CRB-3", "V-CRB-4"],
        "seed_label": SEED_LABEL, "seed_root": SEED_ROOT,
        "seed_status": "exploratory research root; spent; must be refused by pre-registered M2.6 statistics",
        "estimator": "harmonic NLS: 21-point grid over +-0.5 bin around the nominal f0, then bounded Brent "
                     "(xatol 1e-7 bin); linear parameters by least squares; written independently of dsp_lab.analysis",
        "rows": rows,
    }, __file__, started)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
