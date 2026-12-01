#!/usr/bin/env python3
"""Output-equivalence check of impulse.secondary-paths between two source trees (review document 12, section 9).

  python scripts/m2_2/equivalence_check.py --tree A --out a.json      (run once per tree, e.g. a git worktree)
  python scripts/m2_2/equivalence_check.py --compare a.json b.json

For each panel case and analyser setting it records SHA-256 digests of: the threshold, residual, model and noise
sigma arrays, the components (amplitude, delay), the arrivals (classification, trust, estimates, reasons), the
threshold summary, the trust record and any error raised. Identical digests mean bitwise-identical outputs. The
compare mode lists every difference; where arrays differ, it records the largest absolute difference so that a
tolerance-based judgement (with unchanged classifications) can be made explicitly instead of silently.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import inspect
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def _digest(a) -> str:
    return hashlib.sha256(np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes()).hexdigest()


def _jdigest(o) -> str:
    return hashlib.sha256(json.dumps(o, sort_keys=True, default=float).encode()).hexdigest()


def run(tree: Path, out: Path) -> int:
    sys.path.insert(0, str(tree / "src"))
    from dsp_lab import config
    from dsp_lab.analysis import secondary as S
    from dsp_lab.signals import processors as P
    assert Path(S.__file__).resolve().is_relative_to(tree.resolve()), S.__file__
    spec = importlib.util.spec_from_file_location("ds", ROOT / "scripts" / "m2_2" / "detection_statistics.py")
    ds = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ds)
    rng0 = np.random.default_rng(2026120270)
    many = [(int(d), float(a)) for d, a in zip(rng0.choice(np.arange(40, 1500, 7), 30, replace=False),
                                                 rng0.uniform(0.01, 0.3, 30))]
    fir = P.hann_windowed_sinc(61, 0.311)
    bq, aq = ds.R.rbj_biquad("peaking", 1000.0, ds.FS, 30.0, 15.0)
    cases = [("sweep 2.5 kHz echo", 2500.0, lambda s: P.echoes(s, [(300, 0.01)]), "white"),
             ("sweep 10 kHz echo", 10000.0, lambda s: P.echoes(s, [(300, 0.01)]), "white"),
             ("sweep 10 kHz dense", 10000.0, lambda s: P.echoes(s, many), "white"),
             ("sweep 10 kHz FIR 61", 10000.0, lambda s: P.fir_filter(fir, s), "white"),
             ("sweep 5 kHz dispersive", 5000.0, lambda s: s + 0.5 * P.fir_filter([0.5, 0.3, 0.15, 0.05], P.delay(s, 300)), "white"),
             ("sweep 10 kHz coloured", 10000.0, lambda s: P.echoes(s, [(500, 0.003)]), "coloured"),
             ("sweep 10 kHz high-Q Q 30", 10000.0, lambda s: P.iir_filter(bq, aq, s), "white")]
    rev3 = {"arrival_fit_weighting": "noise_weighted", "paired_response_rule": "symmetric_mirror"}
    settings = [("5.0.0", {}), ("6.0.0", {}), ("6.0.0", rev3)]
    if "pruned_arrival_reentry" in inspect.signature(S.analyse).parameters:    # trees from revision 3 with the guard
        settings.append(("6.0.0", {**rev3, "pruned_arrival_reentry": "excluded_on_repeat"}))
    res = {}
    for name, f2, dev, nk in cases:
        rng = np.random.default_rng(7)
        ir, est = ds.capture_sweep(dev, rng, 1e-4, nk, f2=f2)
        for cfg, kw in settings:
            key = f"{name} | {cfg} {json.dumps(kw, sort_keys=True)}"
            with config.use(config.load(cfg)):
                t0 = time.perf_counter()
                try:
                    an = S.analyse(ir, est, **kw)
                except Exception as exc:                          # recorded, compared
                    res[key] = {"error": repr(exc)}
                    continue
                dt = time.perf_counter() - t0
            thr = dict(an.thresholds)
            res[key] = {"threshold": _digest(an.threshold), "residual": _digest(an.residual), "model": _digest(an.model),
                        "noise_sigma": _digest(an.noise_sigma), "components": _jdigest(an.components),
                        "arrivals": _jdigest(an.arrivals), "thresholds": _jdigest(thr), "trust": _jdigest(an.trust),
                        "diagnostics": _jdigest(an.diagnostics),
                        "classes": [a["interpretation"]["class"] for a in an.arrivals],
                        "trusted": [a["trust"]["trusted"] for a in an.arrivals], "seconds": round(dt, 3),
                        "_arrays": {"threshold": an.threshold.tolist(), "residual": an.residual.tolist()}}
    out.write_text(json.dumps(res) + "\n", encoding="utf-8")
    print(json.dumps({k: v.get("seconds") for k, v in res.items()}, indent=0))
    return 0


def compare(a: Path, b: Path) -> int:
    A, B = json.loads(a.read_text()), json.loads(b.read_text())
    report, ok = {}, True
    for k in sorted(set(A) | set(B)):
        if k not in A or k not in B:                              # a setting one of the trees does not support
            report[k] = {"identical": None, "only_in": "first" if k in A else "second"}
            continue
        diffs = [f for f in ("error", "threshold", "residual", "model", "noise_sigma", "components", "arrivals",
                             "thresholds", "trust", "diagnostics") if A[k].get(f) != B[k].get(f)]
        entry = {"identical": not diffs, "differs": diffs, "seconds": [A[k].get("seconds"), B[k].get("seconds")]}
        if diffs and "_arrays" in A[k] and "_arrays" in B[k]:
            for f in ("threshold", "residual"):
                x, y = np.array(A[k]["_arrays"][f]), np.array(B[k]["_arrays"][f])
                entry[f"max_abs_diff_{f}"] = float(np.max(np.abs(x - y))) if x.shape == y.shape else None
            entry["classes_equal"] = A[k]["classes"] == B[k]["classes"] and A[k]["trusted"] == B[k]["trusted"]
        ok &= not diffs
        report[k] = entry
    print(json.dumps(report, indent=1))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tree")
    ap.add_argument("--out")
    ap.add_argument("--compare", nargs=2)
    a = ap.parse_args(argv)
    if a.compare:
        return compare(Path(a.compare[0]), Path(a.compare[1]))
    return run(Path(a.tree), Path(a.out))


if __name__ == "__main__":
    sys.exit(main())
