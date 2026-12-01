#!/usr/bin/env python3
"""Mutation suite of the kernel-model (model-accuracy) term (review document 11, section 8).

Each of the ten mutations is a deliberately wrong model-accuracy term or kernel model. Every response of a fixed
panel is analysed by the candidate detector (configuration 6.0.0, measured mismatch) and by each mutated detector,
on identical inputs (paired). An item is WORSE for a mutant when the mutant reports a false arrival or misses a
reference arrival that the candidate did not (either direction: a permissive defect can also lose a genuine echo,
for example by splitting a dispersive echo into fragments). A mutation is EXPOSED when worse items outnumber
better ones with a one-sided exact McNemar p < 0.05. The intended direction of each defect (permissive or
conservative) is recorded; the suite must expose mutations of both kinds. Mutations it does not expose are reported
as such (a limitation of the panel), never hidden.

Panel (development fixtures, seeds fixed here; not held-out evidence):
  weak_near_main   2.5 kHz sweep, one echo at a/sigma = 10 and 40...150 samples (the held-out misses of cycle 1)
  isolated         10 kHz sweep, one echo at a/sigma = 10, 200...900 samples
  dispersive       echoes through short filters (2.5, 5, 10 and 20 kHz; 12 fixed and 12 random dispersions)
  composite        one echo made of two taps 1-2 samples apart (one arrival expected, within resolution)
  close_pair       two echoes 3 x the resolution half-width apart (10 kHz)
  echo_free        echo-free devices of the statistics family (sweep), 120 responses
  regularised      echo-free and one-echo sweeps with beta = 0.1 (W shapes the kernel)
  band_masked      echo-free and one-echo sweeps through a device with a deep notch (M masks bins)
For the kernel mutations (ignore W, ignore M) the arrival model of the analysis is built from K = M or K = W alone.

  python scripts/m2_2/kernel_model_mutations.py --out results/m2.2/cycle2/kernel_model_mutations.json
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
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import secondary as S  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

CFG = "6.0.0"
ROOT_SEED = 2026120260
MUTATIONS = {
    "disable": ("permissive", "the model-accuracy term is zero"),
    "underestimate": ("permissive", "the measured term x 0.1 (-20 dB)"),
    "overestimate": ("conservative", "the measured term x 10 (+20 dB)"),
    "ignore_amplitude": ("permissive", "amplitude-error coefficient c_0 ignored"),
    "ignore_delay": ("permissive", "delay-error coefficient c_1 ignored"),
    "ignore_W": ("permissive", "arrival model K = M (the regularisation weight W ignored)"),
    "ignore_M": ("permissive", "arrival model K = W (the validity mask M ignored)"),
    "sidelobes_as_arrivals": ("permissive", "the term truncated to the main lobe: sidelobe leakage unbounded"),
    "suppress_genuine": ("conservative", "each arrival's whole kernel envelope treated as its model error (0 dB "
                                         "margin): genuine echoes inside it are suppressed"),
    "promote_ambiguous": ("permissive", "ambiguous arrivals reported as trusted secondary arrivals"),
}


def _ds():
    spec = importlib.util.spec_from_file_location("detection_statistics",
                                                  ROOT / "scripts" / "m2_2" / "detection_statistics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DS = _ds()


def _notch(s: np.ndarray) -> np.ndarray:
    b, a = DS.R.rbj_biquad("notch", 3000.0, DS.FS, 2.0, 0.0)
    return P.iir_filter(b, a, s)


def panel() -> list[dict]:
    """(name, kind, truth) items with their generator arguments; drawn once from ROOT_SEED."""
    rng = np.random.default_rng(ROOT_SEED)
    items: list[dict] = []
    for d in (40, 60, 95, 121, 150):
        for rep in range(2):
            items.append({"family": "weak_near_main", "f2": 2500.0, "echo": [d, 10.0], "seed": int(rng.integers(2**31))})
    for _ in range(10):
        items.append({"family": "isolated", "f2": 10000.0, "echo": [int(rng.integers(200, 900)), 10.0],
                      "seed": int(rng.integers(2**31))})
    for f2 in (2500.0, 5000.0, 10000.0, 20000.0):
        for taps in ([0.25, 0.5, 0.25], [0.6, 0.3, 0.1], [0.5, 0.3, 0.15, 0.05]):
            items.append({"family": "dispersive", "f2": f2, "taps": taps, "seed": int(rng.integers(2**31))})
    for _ in range(12):                                       # random short dispersions, high SNR
        m = int(rng.integers(2, 6))
        taps = list(np.round(np.abs(rng.normal(size=m)) + 0.05, 3))
        items.append({"family": "dispersive", "f2": float(rng.choice([2500.0, 5000.0, 10000.0])), "taps": taps,
                      "seed": int(rng.integers(2**31))})
    for _ in range(12):                                       # composite arrival: two taps 1-2 samples apart
        items.append({"family": "composite", "f2": float(rng.choice([5000.0, 10000.0])),
                      "gap": int(rng.integers(1, 3)), "ratio": float(rng.uniform(0.3, 0.8)),
                      "seed": int(rng.integers(2**31))})
    for _ in range(6):
        items.append({"family": "close_pair", "f2": 10000.0, "seed": int(rng.integers(2**31))})
    for _ in range(120):
        items.append({"family": "echo_free", "seed": int(rng.integers(2**31))})
    for k in range(10):
        items.append({"family": "regularised", "echo": [int(rng.integers(200, 900)), 10.0] if k % 2 else None,
                      "seed": int(rng.integers(2**31))})
    for k in range(10):
        items.append({"family": "band_masked", "echo": [int(rng.integers(200, 900)), 10.0] if k % 2 else None,
                      "seed": int(rng.integers(2**31))})
    return items


def _capture(item: dict):
    rng = np.random.default_rng(item["seed"])
    fam = item["family"]
    truth: list[float] = []
    if fam in ("weak_near_main", "isolated"):
        d, snr = item["echo"]
        peak, sv = DS.sweep_profile(item["f2"])
        amp = snr * DS.SWEEP_SIGMA * float(sv[d]) / peak
        ir, est = DS.capture_sweep(lambda s: P.echoes(s, [(d, amp)]), rng, DS.SWEEP_SIGMA, "white", f2=item["f2"])
        truth = [float(d)]
    elif fam == "dispersive":
        taps = np.asarray(item["taps"])
        dev = lambda s: s + 0.5 * P.fir_filter(taps, P.delay(s, 300))     # noqa: E731
        ir, est = DS.capture_sweep(dev, rng, 1e-4, "white", f2=item["f2"])
        truth = [300.0 + float(np.sum(taps * np.arange(taps.size)) / np.sum(taps))]
    elif fam == "composite":
        d = int(rng.integers(200, 700))
        g, q = item["gap"], item["ratio"]
        ir, est = DS.capture_sweep(lambda s: P.echoes(s, [(d, 0.4), (d + g, 0.4 * q)]), rng, 1e-4, "white",
                                   f2=item["f2"])
        truth = [float(d + g * q / (1.0 + q))]                 # one arrival is expected (within resolution)
    elif fam == "close_pair":
        d = int(rng.integers(200, 700))
        ir, est = DS.capture_sweep(lambda s: P.echoes(s, [(d, 0.3), (d + 6, 0.2)]), rng, 1e-4, "white",
                                   f2=item["f2"])
        truth = [float(d), float(d + 6)]
    elif fam == "echo_free":
        _name, dev = DS.echo_free_device(rng)
        nkind = str(rng.choice(["white", "coloured", "quantisation"]))
        ir, est = DS.capture_sweep(dev, rng, float(10 ** rng.uniform(-5.0, -3.5)), nkind)
    elif fam in ("regularised", "band_masked"):
        base = _notch if fam == "band_masked" else (lambda s: s)
        if item["echo"]:
            d, snr = item["echo"]
            amp = 0.01
            dev = lambda s: base(P.echoes(s, [(d, amp)]))     # noqa: E731
            truth = [float(d)]
        else:
            dev = base
        ir, est = DS.capture_sweep(dev, rng, 1e-4, "white", beta=0.1 if fam == "regularised" else 1e-3)
    else:
        raise ValueError(fam)
    return ir, est, truth


def _outcome(an, truth: list[float]) -> dict:
    det = an.detections()
    hits = sum(1 for t in truth if any(abs(a["estimate"]["delay_samples"] - t) <= 2.0 for a in det))
    extra = sum(1 for a in det if not any(abs(a["estimate"]["delay_samples"] - t) <= 2.0 for t in truth))
    return {"detections": len(det), "hits": hits, "missed": len(truth) - hits, "extra": extra}


def _kernel_variant(ir, est, which: str) -> S.Kernel:
    kern, _h, _s = S.kernel_for(ir, est)
    p = np.abs(est.stimulus_spectrum) ** 2
    beta = float(ir.settings.get("regularization_beta", 0.0))
    W = np.where(p > 0.0, p / (p + beta * float(np.max(p))), 0.0)
    M = est.magnitude_valid.astype(np.float64)
    K = M if which == "ignore_W" else W
    return S.Kernel(kern.n, K, f"mutation {which}", kern.beta, kern.masked_bins)


def run_item(item: dict) -> dict:
    with config.use(config.load(CFG)):
        ir, est, truth = _capture(item)
        out = {"item": item, "truth": truth, "reference": _outcome(S.analyse(ir, est), truth)}
        for m in MUTATIONS:
            if m in ("ignore_W", "ignore_M"):
                an = S.analyse(ir, est, _model_kernel=_kernel_variant(ir, est, m))
            else:
                an = S.analyse(ir, est, _mismatch_variant=m)
            out[m] = _outcome(an, truth)
    return out


def summarise(rows: list[dict]) -> dict:
    res = {}
    for m, (direction, what) in MUTATIONS.items():
        worse = better = 0              # an item is worse when the mutant adds a false or a missed arrival
        changed = 0
        by_family: dict[str, dict] = {}
        for r in rows:
            ref, mut = r["reference"], r[m]
            bad_ref = ref["extra"] > 0 or ref["missed"] > 0
            bad_mut = mut["extra"] > 0 or mut["missed"] > 0
            worse += bad_mut and not bad_ref
            better += bad_ref and not bad_mut
            changed += ref != mut
            f = by_family.setdefault(r["item"]["family"], {"items": 0, "worse": 0, "better": 0, "changed": 0})
            f["items"] += 1
            f["worse"] += bad_mut and not bad_ref
            f["better"] += bad_ref and not bad_mut
            f["changed"] += ref != mut
        disc = worse + better
        p = float(stats.binom.sf(worse - 1, disc, 0.5)) if disc else 1.0
        res[m] = {"direction": direction, "mutation": what, "items": len(rows), "items_worse": worse,
                  "items_better": better, "items_changed": changed, "mcnemar_one_sided_p": p,
                  "exposed": bool(worse > better and p < 0.05), "by_family": by_family}
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    t0 = time.time()
    items = panel()
    with Pool(a.workers) as pool:
        rows = pool.map(run_item, items, chunksize=1)
    summ = summarise(rows)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    clean = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True,
                           text=True).stdout.strip() == ""
    out = {"purpose": __doc__.splitlines()[0], "configuration": CFG, "seed_root": ROOT_SEED, "commit": commit,
           "worktree_clean": clean, "python": sys.version.split()[0], "numpy": np.__version__,
           "method_revision": S.METHOD_REVISION, "seconds": round(time.time() - t0, 1), "items": len(rows),
           "summary": summ, "all_exposed": all(v["exposed"] for v in summ.values()),
           "exposed_permissive": sorted(k for k, v in summ.items() if v["exposed"] and v["direction"] == "permissive"),
           "exposed_conservative": sorted(k for k, v in summ.items() if v["exposed"] and v["direction"] == "conservative"),
           "rows": rows}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    for k, v in summ.items():
        print(f"{k:24s} {v['direction']:12s} worse {v['items_worse']:3d} better {v['items_better']:3d} "
              f"changed {v['items_changed']:3d} p {v['mcnemar_one_sided_p']:.3g} exposed {v['exposed']}")
    print(json.dumps({k: out[k] for k in ("items", "seconds", "all_exposed")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
