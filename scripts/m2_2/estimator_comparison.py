#!/usr/bin/env python3
"""Arrival-estimator comparison (review document 12, section 5.5): revision 1, revision 2, revision 3 (noise-weighted
fit) and an independent reference estimator, on identical captures.

Captures: 100 Hz - f2 faded exponential sweep (detection_statistics.py generator), one echo at a/sigma = 10 at 60 or
300 samples, capture noise:
  white          white noise, white noise reference;
  coloured       AR(1) noise (pole 0.8), reference of the same kind;
  misestimated   AR(1) noise (pole 0.8), WHITE reference (the noise model used for weighting is wrong).
Estimators (production, configuration 6.0.0 plus keyword selection):
  rev1   kernel_model_term fixed_margin, uniform fit;
  rev2   measured_mismatch, uniform fit;
  rev3   the selections of configuration 7.0.0 (noise_weighted estimates, symmetric mirror, bounded search);
  ref    independent capture-domain weighted least squares (scipy least_squares over main and echo amplitude and
         delay, weights from the true noise spectrum), started at the truth: the attainable spread.
The error of the relative delay is standardised by the full-Fisher bound (all four parameters unknown, true noise
spectrum; crb_verification.py). Production errors are conditional on the echo being reported as a secondary arrival
within the resolution half-width (selection is reported as the detection count).

  python scripts/m2_2/estimator_comparison.py --out results/m2.2/cycle3/estimator_comparison.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, secondary as S  # noqa: E402


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "m2_2" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CRB = _load("crb_verification", "crb_verification.py")
DS = CRB.DS
POLE = 0.8
ESTIMATORS = {"rev1": dict(kernel_model_term="fixed_margin", arrival_fit_weighting="uniform"),
              "rev2": dict(kernel_model_term="measured_mismatch", arrival_fit_weighting="uniform"),
              "rev3": dict(kernel_model_term="measured_mismatch", arrival_fit_weighting="noise_weighted",
                           paired_response_rule="symmetric_mirror", pruned_arrival_reentry="excluded_on_repeat")}


def _noise(rng, n, sigma, coloured):
    e = rng.standard_normal(n + 1024)
    if coloured:
        e = lfilter([1.0], [1.0, -POLE], e) * np.sqrt(1.0 - POLE ** 2)
    return sigma * e[1024:]


def trial(args):
    f2, d1, cond, seed = args
    rng = np.random.default_rng(seed)
    xp, X, M, n = CRB.setup(f2)
    k = np.flatnonzero(M)
    w = 2 * np.pi * k / n
    sigma = DS.SWEEP_SIGMA
    peak, sv = DS.sweep_profile(f2)
    a1 = 10.0 * sigma * float(sv[d1]) / peak
    coloured = cond != "white"
    y = DS.P.echoes(xp, [(d1, a1)]) + _noise(rng, xp.size, sigma, coloured)
    ref = _noise(rng, xp.size, sigma, cond == "coloured")
    x = DS.sweep_stimulus(f2)
    out = {"f2": f2, "d": d1, "noise": cond, "seed": seed}
    with config.use(config.load("6.0.0")):
        est = DS.transfer.estimate_aperiodic(x, y, DS.FS, noise=ref, strict=False)
        ir = impulse.deconvolve(est, beta=1e-3)
        hl = None
        for name, kw in ESTIMATORS.items():
            t0 = time.perf_counter()
            try:
                an = S.analyse(ir, est, **kw)
                dt = time.perf_counter() - t0
                hl = hl or max(1, int(an.kernel["resolution_lobe_halfwidth_samples"] or 0))
                hit = [a for a in an.detections() if abs(a["estimate"]["delay_samples"] - d1) <= hl]
                out[name] = {"error": (hit[0]["estimate"]["delay_samples"] - d1) if hit else None,
                             "seconds": dt, "failure": None}
            except Exception as exc:                      # counted, never hidden
                out[name] = {"error": None, "seconds": time.perf_counter() - t0, "failure": repr(exc)}
    S_true = np.ones(n // 2 + 1) if not coloured else CRB.ar1_psd(POLE, n) * (1 - POLE ** 2)
    v = n * sigma ** 2 * S_true[k]
    theta = np.array([1.0, 0.0, a1, float(d1)])
    out["bound"] = CRB.rel_bound(CRB.fisher(theta, X[k], w, v))
    Y = np.fft.rfft(y, n)[k]
    t0 = time.perf_counter()
    th, ok = CRB.fit(Y, X[k], w, v, theta)
    out["ref"] = {"error": (th[3] - th[1]) - d1, "seconds": time.perf_counter() - t0,
                  "failure": None if ok else "least_squares did not converge"}
    return out


def summarise(rows):
    res = {}
    keys = sorted({(r["f2"], r["d"], r["noise"]) for r in rows})
    for key in keys:
        sub = [r for r in rows if (r["f2"], r["d"], r["noise"]) == key]
        entry = {"trials": len(sub), "bound_median": float(np.median([r["bound"] for r in sub]))}
        for est in list(ESTIMATORS) + ["ref"]:
            e = np.array([r[est]["error"] for r in sub if r[est]["error"] is not None])
            zz = np.array([r[est]["error"] / r["bound"] for r in sub if r[est]["error"] is not None])
            entry[est] = {"reported": int(e.size), "failures": sum(r[est]["failure"] is not None for r in sub),
                          "seconds_median": float(np.median([r[est]["seconds"] for r in sub]))}
            if e.size:
                entry[est].update({"bias": float(e.mean()), "sd": float(e.std(ddof=1)) if e.size > 1 else None,
                                   "rms": float(np.sqrt(np.mean(e ** 2))), "median_abs": float(np.median(np.abs(e))),
                                   "p95_abs": float(np.percentile(np.abs(e), 95)), "max_abs": float(np.max(np.abs(e))),
                                   "standardised_rms": float(np.sqrt(np.mean(zz ** 2))),
                                   "standardised_p95_abs": float(np.percentile(np.abs(zz), 95)),
                                   "standardised_mean": float(zz.mean())})
        res[f"{key[0]:g} Hz, d={key[1]}, {key[2]}"] = entry
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--trials", type=int, default=60)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--bands", type=float, nargs="*", default=[1250.0, 2500.0, 5000.0, 10000.0])
    a = ap.parse_args(argv)
    jobs, seed = [], 2026120310
    for f2 in a.bands:
        for d1 in (60, 300):
            for cond in ("white", "coloured", "misestimated"):
                for _ in range(a.trials):
                    jobs.append((f2, d1, cond, seed))
                    seed += 1
    t0 = time.time()
    with Pool(a.workers) as pool:
        rows = pool.map(trial, jobs, chunksize=4)
    summ = summarise(rows)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    clean = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True,
                           text=True).stdout.strip() == ""
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"purpose": __doc__.splitlines()[0], "commit": commit, "worktree_clean": clean,
                                       "method_revision": S.METHOD_REVISION, "seconds": round(time.time() - t0, 1),
                                       "summary": summ, "rows": rows}, indent=1, default=float) + "\n",
                           encoding="utf-8")
    for k, v in summ.items():
        print(k, {e: (v[e]["reported"], round(v[e].get("standardised_rms", float("nan")), 2),
                      round(v[e].get("standardised_p95_abs", float("nan")), 2)) for e in list(ESTIMATORS) + ["ref"]})
    return 0


if __name__ == "__main__":
    sys.exit(main())
