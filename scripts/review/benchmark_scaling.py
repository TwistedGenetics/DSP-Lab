#!/usr/bin/env python3
"""Measure the scaling of archived secondary-path analysis with the number of worker processes.

Owner directive 15 (accelerated parallel programme), sections 6, 7 and 10. For each worker count the analysis of the
same verified archive (or its first --limit captures) runs in a fresh child interpreter with the numerical-library
thread pools pinned (--blas-threads, default 1) so that worker processes do not oversubscribe the CPU. The script
records wall time, captures per second, speed-up relative to the first worker count, and a digest of every outcome:
the outcomes must be identical for every worker count (parallelism must not change results), otherwise the run is
reported as NOT REPRODUCIBLE and exits 1.

Measurements are of this machine only. Do not transfer the numbers to another machine; run the script there.

  python scripts/review/benchmark_scaling.py --archive <v3 archive> --workers 1 2 4 8 16 \
      [--limit 400] [--blas-threads 1] --out results/benchmarks/<machine>.json

The archive is produced and verified by scripts/m2_2/detection_statistics_v3.py (generate / verify); it is only
read here. Configuration 7.0.0 (the frozen M2.2 candidate) is analysed with its defaults; nothing is modified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
               "NUMEXPR_NUM_THREADS")

_CHILD = r"""
import hashlib, importlib.util, json, sys, time
from multiprocessing import Pool
from pathlib import Path
root, archive, workers, limit = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
sys.path.insert(0, str(root / "src"))
spec = importlib.util.spec_from_file_location("v3", root / "scripts" / "m2_2" / "detection_statistics_v3.py")
V3 = importlib.util.module_from_spec(spec); sys.modules["v3"] = V3; spec.loader.exec_module(V3)
man, problems = V3.verify_archive(archive)
if problems:
    print(json.dumps({"error": "archive does not verify", "problems": problems[:5]})); sys.exit(2)
caps = man["captures"][:limit] if limit > 0 else man["captures"]
by_shard = {}
for c in caps:
    by_shard.setdefault(c["arrays"]["y"]["shard"], []).append(c)
stim_keys = {st["sha256"]: st["key"] for st in man["stimuli"]["arrays"]}
tasks = [(str(archive), s, by_shard[s["file"]], man["stimuli"]["file"], stim_keys, {}, V3.CFG)
         for s in man["shards"] if s["file"] in by_shard]
t0 = time.perf_counter()
if workers == 1:
    rows = [r for t in tasks for r in V3._shard_task(t)]
else:
    with Pool(workers) as pool:
        rows = [r for part in pool.imap(V3._shard_task, tasks) for r in part]
wall = time.perf_counter() - t0
def outcome(r):
    return [r["id"], r.get("status"), r.get("trusted"), [[a[0], a[1]] for a in r.get("arrivals", [])], r.get("error")]
digest = hashlib.sha256(json.dumps(sorted(outcome(r) for r in rows), sort_keys=True).encode()).hexdigest()
print(json.dumps({"captures": len(rows), "wall_s": wall, "outcome_digest": digest,
                  "per_capture_median_s": sorted(r["seconds"] for r in rows)[len(rows) // 2]}))
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--archive", required=True, type=Path)
    ap.add_argument("--workers", type=int, nargs="+", required=True)
    ap.add_argument("--limit", type=int, default=0, help="first N captures of the archive (0: all)")
    ap.add_argument("--blas-threads", type=int, default=1)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    env = dict(os.environ)
    for v in THREAD_VARS:
        env[v] = str(a.blas_threads)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    runs = []
    for w in a.workers:
        p = subprocess.run([sys.executable, "-c", _CHILD, str(ROOT), str(a.archive), str(w), str(a.limit)],
                           env=env, capture_output=True, text=True)
        if p.returncode != 0:
            print(p.stdout + p.stderr, file=sys.stderr)
            return 2
        r = json.loads(p.stdout.strip().splitlines()[-1])
        r["workers"] = w
        runs.append(r)
        print(f"workers {w:3d}: {r['captures']} captures in {r['wall_s']:.1f} s "
              f"({r['captures'] / r['wall_s']:.2f}/s)", flush=True)
    base = runs[0]["wall_s"]
    for r in runs:
        r["captures_per_s"] = r["captures"] / r["wall_s"]
        r["speedup_vs_first"] = base / r["wall_s"]
    reproducible = len({r["outcome_digest"] for r in runs}) == 1
    import numpy as np
    import scipy
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    rec = {"purpose": __doc__.splitlines()[0], "commit": commit,
           "machine": {"platform": platform.platform(), "processor": platform.processor(), "machine": platform.machine(),
                       "logical_cpus": os.cpu_count(), "python": platform.python_version(), "numpy": np.__version__,
                       "scipy": scipy.__version__},
           "archive": {"path": str(a.archive), "manifest_sha256": hashlib.sha256(
               (a.archive / "manifest.json").read_bytes()).hexdigest(), "limit": a.limit},
           "thread_pinning": {v: str(a.blas_threads) for v in THREAD_VARS},
           "runs": runs, "outcomes_identical_across_worker_counts": reproducible}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print("outcomes identical across worker counts:", reproducible)
    return 0 if reproducible else 1


if __name__ == "__main__":
    sys.exit(main())
