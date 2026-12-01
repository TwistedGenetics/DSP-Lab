#!/usr/bin/env python3
"""Filter ringing versus genuine secondary arrivals (review document 12, section 6).

Fixture families (deterministic seeds; development fixtures, not held-out evidence), each echo-free and with a
genuine echo superimposed on the filter's response (a/sigma 15 in the reconstruction) at three positions:
  inside   - inside the filter's extent (its half-extent minus 3 samples after the main arrival);
  end      - exactly at the last tap (half-extent after the main arrival): a symmetric-mirror rule must not turn it
             into a silent loss - it may only become ambiguous when an equal mirror feature exists;
  beyond   - well beyond the filter's extent (half-extent + 40 samples after the main arrival).
Families: linear-phase windowed-sinc FIR (Hann), truncated (rectangular) sinc FIR, weak-outer-tap FIR (Blackman),
minimum-phase FIR, short symmetric IR, asymmetric (exponential) IR, high-Q peaking (Q 10-20), first-order all-pass,
2x oversampling round trip, 3/2 polyphase resampling round trip (scipy.signal.resample_poly), and the linear-phase
FIR with coloured (AR(1)) noise and a noise reference of the same kind (asymmetric noise contamination).
Analysers: revision 2 (configuration 6.0.0 defaults) and revision 3 with the selections of configuration 7.0.0
(noise-weighted fit, symmetric-mirror rule, bounded pursuit search).
A detection is a reported secondary arrival; a trusted false positive is a trusted secondary arrival farther than
the resolution half-width from every genuine arrival.

  python scripts/m2_2/ringing_fixtures.py --out results/m2.2/cycle3/ringing_fixtures.json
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
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import secondary as S  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

_spec = importlib.util.spec_from_file_location("ds", ROOT / "scripts" / "m2_2" / "detection_statistics.py")
DS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DS)

ANALYSERS = {"rev2": dict(arrival_fit_weighting="uniform", paired_response_rule="reported_pairs"),
             "rev3": dict(arrival_fit_weighting="noise_weighted", paired_response_rule="symmetric_mirror",
                          pruned_arrival_reentry="excluded_on_repeat")}     # the selections of 7.0.0


def _sinc(taps: int, fc: float, window: str) -> np.ndarray:
    t = np.arange(taps) - (taps - 1) / 2.0
    h = 2.0 * fc * np.sinc(2.0 * fc * t)
    w = {"hann": np.hanning(taps + 2)[1:-1], "rect": np.ones(taps), "blackman": np.blackman(taps + 2)[1:-1]}[window]
    h = h * w
    return h / h.sum()


def family(name: str, rng: np.random.Generator):
    """(device, centre delay of the main arrival, half extent of the filter's response) in samples."""
    if name in ("linear_phase", "truncated", "weak_outer", "coloured_noise"):
        taps = int(rng.integers(20, 40)) * 2 + 1
        win = {"linear_phase": "hann", "coloured_noise": "hann", "truncated": "rect", "weak_outer": "blackman"}[name]
        h = _sinc(taps, float(rng.uniform(0.2, 0.4)), win)
        return (lambda s: P.fir_filter(h, s)), (taps - 1) // 2, (taps - 1) // 2
    if name == "minimum_phase":
        zs = []
        for _ in range(int(rng.integers(2, 5))):
            z = float(rng.uniform(0.3, 0.9)) * np.exp(1j * float(rng.uniform(0.05, 0.95)) * np.pi)
            zs += [z, np.conj(z)]
        h = P.expand_roots(zs).real
        return (lambda s: P.fir_filter(h, s)), 0, h.size
    if name == "short_symmetric":
        h = np.array([0.1, 0.3, 1.0, 0.3, 0.1])
        return (lambda s: P.fir_filter(h, s)), 2, 2
    if name == "asymmetric":
        h = np.exp(-np.arange(12) / float(rng.uniform(1.5, 4.0)))
        return (lambda s: P.fir_filter(h / h.sum(), s)), 0, 12
    if name == "high_q":
        b, a = DS.R.rbj_biquad("peaking", float(rng.uniform(500, 4000)), DS.FS, float(rng.uniform(10, 20)),
                               float(rng.uniform(6, 12)))
        return (lambda s: P.iir_filter(b, a, s)), 0, 60
    if name == "allpass":
        c = float(rng.uniform(0.3, 0.9))
        return (lambda s: P.allpass1(s, c)), 0, 10
    if name == "oversampling":
        taps2 = int(rng.integers(32, 96)) * 2 + 1
        return DS._round_trip(P.hann_windowed_sinc(taps2, 0.25)), taps2 // 4, taps2 // 4
    if name == "polyphase":
        return (lambda s: resample_poly(resample_poly(s, 3, 2), 2, 3)[:s.size]), 0, 15
    raise ValueError(name)


FAMILIES = ("linear_phase", "truncated", "weak_outer", "coloured_noise", "minimum_phase", "short_symmetric",
            "asymmetric", "high_q", "allpass", "oversampling", "polyphase")


def trial(args):
    fam, pos, seed, f2 = args
    rng = np.random.default_rng(seed)
    dev, centre, half = family(fam, rng)
    peak, sv = DS.sweep_profile(f2)
    truth: list[float] = []
    if pos != "none":
        d = centre + {"inside": max(half - 3, 4), "end": half, "beyond": half + 40}[pos]
        amp = 15.0 * DS.SWEEP_SIGMA * float(sv[d]) / peak
        base = dev
        dev = lambda s: base(s) + amp * P.delay(s, d)     # noqa: E731 - a genuine path that bypasses the filter
        truth = [float(d)]
    nkind = "coloured" if fam == "coloured_noise" else "white"
    out = {"family": fam, "echo": pos, "seed": seed, "f2": f2, "truth": truth}
    with config.use(config.load("6.0.0")):
        ir, est = DS.capture_sweep(dev, rng, DS.SWEEP_SIGMA, nkind, f2=f2)
        for name, kw in ANALYSERS.items():
            t0 = time.perf_counter()
            an = S.analyse(ir, est, **kw)
            d0 = 0.0
            hl = max(1, int(an.kernel["resolution_lobe_halfwidth_samples"] or 0))
            dets = an.detections()
            # the echo bypasses the filter, so its delay relative to the filter's main arrival is d - half (FIRs
            # centred at half); report both raw delays and classes for the record
            rows = [{"delay": round(float(a["estimate"]["delay_samples"]), 3),
                     "trusted": bool(a["trust"]["trusted"])} for a in dets]
            amb = [round(float(a["estimate"]["delay_samples"]), 3) for a in an.by_class(S.AMBIGUOUS)]
            main_t = float(an.main["time_samples"]) if an.main else 0.0
            abs_truth = [t - main_t for t in truth]                  # truth relative to the measured main arrival
            hit = [r for r in rows if any(abs(r["delay"] - t) <= hl for t in abs_truth)]
            amb_hit = [x for x in amb if any(abs(x - t) <= hl for t in abs_truth)]
            fps = [r for r in rows if not any(abs(r["delay"] - t) <= hl for t in abs_truth)]
            out[name] = {"detections": rows, "ambiguous": amb, "tp": len(hit) > 0, "truth_ambiguous": len(amb_hit) > 0,
                         "fp_trusted": sum(r["trusted"] for r in fps), "fp_any": len(fps),
                         "seconds": round(time.perf_counter() - t0, 3), "main_time": main_t, "d0": d0}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    jobs, seed = [], 2026120330
    for fam in FAMILIES:
        for pos in ("none", "inside", "end", "beyond"):
            for f2 in (5000.0, 10000.0):
                for _ in range(a.seeds):
                    jobs.append((fam, pos, seed, f2))
                    seed += 1
    t0 = time.time()
    with Pool(a.workers) as pool:
        rows = pool.map(trial, jobs, chunksize=2)
    summ = {}
    for fam in FAMILIES:
        for pos in ("none", "inside", "end", "beyond"):
            sub = [r for r in rows if r["family"] == fam and r["echo"] == pos]
            summ[f"{fam}/{pos}"] = {k: {"trials": len(sub), "fp_trusted_responses": sum(r[k]["fp_trusted"] > 0 for r in sub),
                                        "fp_any_responses": sum(r[k]["fp_any"] > 0 for r in sub),
                                        "echo_detected": sum(r[k]["tp"] for r in sub) if pos != "none" else None,
                                        "echo_ambiguous": sum(r[k]["truth_ambiguous"] and not r[k]["tp"] for r in sub)
                                        if pos != "none" else None,
                                        "seconds_median": float(np.median([r[k]["seconds"] for r in sub]))}
                                    for k in ANALYSERS}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"purpose": __doc__.splitlines()[0], "commit": commit,
                                       "method_revision": S.METHOD_REVISION, "seconds": round(time.time() - t0, 1),
                                       "summary": summ, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    for k, v in summ.items():
        print(f"{k:28s}", {n: (v[n]["fp_trusted_responses"], v[n]["echo_detected"], v[n]["echo_ambiguous"]) for n in ANALYSERS})
    return 0


if __name__ == "__main__":
    sys.exit(main())
