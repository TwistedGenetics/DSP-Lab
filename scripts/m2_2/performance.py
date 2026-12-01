#!/usr/bin/env python3
"""Performance of impulse.secondary-paths, revision 2 (review document 11, section 12).

For each representative and worst-case response it records:
- wall time (median of 3 runs) and peak Python heap (tracemalloc) of one analysis;
- the FFT size and the number of modelled components, clusters and dense clusters;
- the noise passes (the outer convergence loop) and the measured-mismatch windows using the dense-region fallback.
It records them for revision 1 (fixed margin), revision 2 (measured mismatch) and revision 3 (measured mismatch,
noise-weighted final refinement, symmetric-mirror rule), on identical inputs. No dependency is added.

  python scripts/m2_2/performance.py --out results/m2.2/cycle2/performance.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, secondary as S  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

_spec = importlib.util.spec_from_file_location("ds", ROOT / "scripts" / "m2_2" / "detection_statistics.py")
DS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DS)


def cases():
    rng = np.random.default_rng(2026120270)
    many = [(int(d), float(a)) for d, a in zip(rng.choice(np.arange(40, 1500, 7), 30, replace=False),
                                                 rng.uniform(0.01, 0.3, 30))]
    b, a = DS.R.rbj_biquad("peaking", 1000.0, DS.FS, 30.0, 15.0)
    yield "direct, 4096 samples, one echo", "direct", lambda s: P.echoes(s, [(300, 0.1)]), None
    yield "direct, dense (30 echoes)", "direct", lambda s: P.echoes(s, many), None
    for f2 in (1250.0, 2500.0, 10000.0, 20000.0):
        yield f"sweep {f2:g} Hz, one echo", "sweep", lambda s: P.echoes(s, [(300, 0.01)]), f2
    yield "sweep 10 kHz, dense (30 echoes)", "sweep", lambda s: P.echoes(s, many), 10000.0
    yield "sweep 10 kHz, high-Q peaking Q 30", "sweep", lambda s: P.iir_filter(b, a, s), 10000.0
    yield "sweep 10 kHz, linear-phase FIR 81 taps", "sweep", lambda s: P.fir_filter(P.hann_windowed_sinc(81, 0.3), s), 10000.0
    yield "sweep 2.5 kHz, dispersive echo", "sweep", lambda s: s + 0.5 * P.fir_filter([0.5, 0.3, 0.15, 0.05], P.delay(s, 300)), 2500.0
    yield "sweep 10 kHz, coloured noise with a white reference (misestimated)", "misestimated", lambda s: P.echoes(s, [(300, 0.003)]), 10000.0


TERMS = {"rev1": dict(kernel_model_term="fixed_margin"),
         "rev2": dict(kernel_model_term="measured_mismatch"),
         "rev3": dict(kernel_model_term="measured_mismatch", arrival_fit_weighting="noise_weighted",
                      paired_response_rule="symmetric_mirror", pruned_arrival_reentry="excluded_on_repeat")}


def measure(mode, dev, f2, term):
    rng = np.random.default_rng(7)
    if mode == "direct":
        x = DS.gen.impulse(DS.L)
        y = dev(x) + DS.noise(rng, DS.L, 1e-4, "white")
        ref = DS.noise(rng, DS.L, 1e-4, "white")
        ir = impulse.direct_impulse(x, y, DS.FS, noise=ref, strict=False)
        run = lambda: S.analyse(ir, noise=ref, **TERMS[term])               # noqa: E731
    elif mode == "misestimated":
        from scipy.signal import lfilter
        x = DS.sweep_stimulus(f2)
        xp = np.concatenate([x, np.zeros(DS.SW_PAD)])
        e = lfilter([1.0], [1.0, -0.8], rng.standard_normal(xp.size + 1024))[1024:] * 0.6
        y = dev(xp) + 1e-4 * e
        est = DS.transfer.estimate_aperiodic(x, y, DS.FS, noise=1e-4 * rng.standard_normal(xp.size), strict=False)
        ir = impulse.deconvolve(est, beta=1e-3)
        run = lambda: S.analyse(ir, est, **TERMS[term])                     # noqa: E731
    else:
        ir, est = DS.capture_sweep(dev, rng, 1e-4, "white", f2=f2)
        run = lambda: S.analyse(ir, est, **TERMS[term])                     # noqa: E731
    times = []
    for _ in range(3):
        t0 = time.perf_counter()
        an = run()
        times.append(time.perf_counter() - t0)
    tracemalloc.start()
    run()
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    mm = an.thresholds.get("measured_mismatch") or []
    return {"seconds_median": float(np.median(times)), "seconds_max": float(np.max(times)),
            "peak_heap_mib": peak / 2 ** 20, "n_fft": an.kernel["n_fft"],
            "modelled_arrivals": an.diagnostics.get("modelled_arrivals"), "clusters": an.diagnostics.get("clusters"),
            "dense_clusters": an.diagnostics.get("dense_clusters"), "noise_passes": an.diagnostics.get("noise_passes"),
            "component_limit_reached": an.diagnostics["residual_summary"]["component_limit_reached"],
            "mismatch_windows": len(mm),
            "mismatch_fallback_windows": sum(1 for m in mm if m.get("derivative_model_valid") is False),
            "detections": len(an.detections())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rows = []
    with config.use(config.load("6.0.0")):
        for name, mode, dev, f2 in cases():
            row = {"case": name}
            for term in TERMS:
                row[term] = measure(mode, dev, f2, term)
            rows.append(row)
            print(name, {t: round(row[t]["seconds_median"], 3) for t in TERMS}, flush=True)
    worst = max(rows, key=lambda r: r["rev3"]["seconds_median"])
    out = {"purpose": __doc__.splitlines()[0],
           "commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
           "python": sys.version.split()[0], "numpy": np.__version__, "machine": platform.machine(),
           "platform": platform.platform(), "rows": rows,
           "worst_case_rev3": {"case": worst["case"], **worst["rev3"]}}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
