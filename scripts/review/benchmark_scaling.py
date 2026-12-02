#!/usr/bin/env python3
"""Measure the scaling of archived secondary-path analysis with the number of worker processes.

Owner directive 15 (accelerated parallel programme), sections 6, 7 and 10. For each worker count the analysis of the
same verified archive (or its first --limit captures) runs in a fresh child interpreter with the numerical-library
thread pools pinned (--blas-threads, default 1) so that worker processes do not oversubscribe the CPU. The script
records wall time, captures per second, speed-up relative to the first worker count, and a digest of every outcome:
the outcomes must be identical for every worker count (parallelism must not change results), otherwise the run is
reported as NOT REPRODUCIBLE and exits 1.

Measurements are of this machine only. Do not transfer the numbers to another machine; run the script there.

  python scripts/review/benchmark_scaling.py --archive <v3 archive> [--workers 1 2 4 6 8] \
      [--limit 400] [--blas-threads 1] [--start-method spawn] --out results/benchmarks/<machine>.json

The archive is produced and verified by scripts/m2_2/detection_statistics_v3.py (generate / verify); it is only
read here. Configuration 7.0.0 (the frozen M2.2 candidate) is analysed with its defaults; nothing is modified.

Review document 16 (section 19 step 10): the default worker counts are 1, 2, 4, 6 and 8; worker counts above the
logical CPU count are refused (no oversubscription) unless --allow-oversubscription is given, and such runs are labelled.
Worker processes use the 'spawn' start method by default on every platform (the only method on Windows), so a Linux or
macOS run exercises the Windows process model. The child is a file (benchmark_child.py) so that spawned workers can
import the task. Each run records the peak resident memory of the parent and of the largest worker
(peak_rss_*_bytes; estimated_peak_total_bytes = parent + workers x largest worker, an upper estimate because the peaks
need not coincide) and the archive size on disk.

Checkpoint 18 section 8 (revision 3): the owner's permission is required before any worker count runs (exit 77), a
refused or interrupted benchmark is kept in the guard's queue, and a stop revokes the permission.
Checkpoint 17 section 7 (revision 2 of this script): every worker count runs under the Music Production Mode guard
(scripts/local/production_guard.py). The benchmark is refused when production mode is active, and stopped, with nothing
written, if it becomes active during a run (exit 75). On macOS worker counts are capped at the performance-core count.
Memory is controlled: before each worker count the total is projected from the largest worker measured so far, and
worker counts whose projection (or measured total) exceeds the budget (half of physical memory, lower with
DSPLAB_MEMORY_BUDGET_GIB) are not run; the skipped counts are recorded. The guard status is recorded.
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

CHILD = ROOT / "scripts" / "review" / "benchmark_child.py"
sys.path.insert(0, str(ROOT / "scripts" / "local"))
import production_guard as PG  # noqa: E402
REVISION = 3
DEFAULT_WORKERS = (1, 2, 4, 6, 8)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--archive", required=True, type=Path)
    ap.add_argument("--workers", type=int, nargs="+", default=list(DEFAULT_WORKERS))
    ap.add_argument("--start-method", choices=["spawn", "fork", "forkserver"], default="spawn")
    ap.add_argument("--allow-oversubscription", action="store_true",
                    help="permit worker counts above the logical CPU count (runs are labelled oversubscribed)")
    ap.add_argument("--limit", type=int, default=0, help="first N captures of the archive (0: all)")
    ap.add_argument("--blas-threads", type=int, default=1)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    own_cmd = [sys.executable, str(Path(__file__).resolve()), *(sys.argv[1:] if argv is None else argv)]
    hits = PG.protected_hits([str(a.out), str(a.archive)])
    if hits:
        print(f"refused: protected audio location named: {hits}", file=sys.stderr)
        return PG.EX_PROTECTED
    st = PG.status()
    if st.active:
        rid = PG.queue_request(own_cmd, os.getcwd(), "refused", "; ".join(st.reasons))
        print(f"refused: music production mode is active (request {rid} kept in the queue): "
              + "; ".join(st.reasons), file=sys.stderr)
        return PG.EX_PRODUCTION
    ok, why = PG.permission()
    if not ok:
        rid = PG.queue_request(own_cmd, os.getcwd(), "awaiting_permission", why)
        print(f"refused: {why} (request {rid} kept in the queue)", file=sys.stderr)
        return PG.EX_NOPERM
    cap = PG.max_workers()
    if sys.platform == "darwin" and max(a.workers) > cap:
        print(f"refused: worker counts above {cap} (the performance cores of this Mac) are not run on macOS",
              file=sys.stderr)
        return 2
    budget = PG.memory_budget_bytes()
    cpus = os.cpu_count() or 1
    over = [w for w in a.workers if w * a.blas_threads > cpus]
    if over and not a.allow_oversubscription:
        print(f"refused: worker counts {over} x {a.blas_threads} BLAS thread(s) exceed the {cpus} logical CPUs of this "
              "machine (oversubscription); run them on a larger machine or pass --allow-oversubscription",
              file=sys.stderr)
        return 2
    env = dict(os.environ)
    for v in THREAD_VARS:
        env[v] = str(a.blas_threads)
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    runs, skipped = [], []
    for w in a.workers:
        worst = max((r.get("peak_rss_worker_max_bytes") or r.get("peak_rss_parent_bytes") or 0) for r in runs) \
            if runs else 0
        parent = max((r.get("peak_rss_parent_bytes") or 0) for r in runs) if runs else 0
        if budget and runs and parent + w * worst > budget:
            skipped.append({"workers": w, "reason": f"projected memory {(parent + w * worst) / 2**30:.1f} GiB exceeds "
                                                   f"the budget {budget / 2**30:.1f} GiB"})
            print(f"workers {w:3d}: not run ({skipped[-1]['reason']})", flush=True)
            continue
        code, tripped, stdout = PG.run_guarded(
            [sys.executable, str(CHILD), str(a.archive), str(w), str(a.limit), a.start_method],
            env=env, capture=True, record=False)
        if tripped is not None:
            if tripped.action == "stopped":
                PG._event("stopped", command=own_cmd, reasons=tripped.reasons)
            rid = PG.queue_request(own_cmd, os.getcwd(), "interrupted" if tripped.action == "stopped"
                                   else tripped.action, "; ".join(tripped.reasons))
            print(f"DSP-Lab guard: benchmark {tripped.action}; nothing written; request {rid} kept in the queue. "
                  + "; ".join(tripped.reasons), file=sys.stderr)
            return code
        if code != 0:
            print(stdout, file=sys.stderr)
            return 2
        r = json.loads(stdout.strip().splitlines()[-1])
        r["workers"] = w
        r["oversubscribed"] = w * a.blas_threads > cpus
        pk, wk = r.get("peak_rss_parent_bytes"), r.get("peak_rss_worker_max_bytes")
        r["estimated_peak_total_bytes"] = (pk or 0) + (w * wk if (w > 1 and wk) else 0) if pk else None
        r["within_memory_budget"] = None if not (budget and r["estimated_peak_total_bytes"]) else \
            r["estimated_peak_total_bytes"] <= budget
        runs.append(r)
        mem = r["estimated_peak_total_bytes"]
        mem_txt = f"; peak memory <= {mem / 2**20:.0f} MiB" if mem else "; peak memory not available"
        print(f"workers {w:3d}: {r['captures']} captures in {r['wall_s']:.1f} s "
              f"({r['captures'] / r['wall_s']:.2f}/s){mem_txt}", flush=True)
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
               (a.archive / "manifest.json").read_bytes()).hexdigest(), "limit": a.limit,
               "bytes_on_disk": sum(f.stat().st_size for f in a.archive.rglob("*") if f.is_file())},
           "start_method": a.start_method, "logical_cpus": cpus,
           "thread_pinning": {v: str(a.blas_threads) for v in THREAD_VARS},
           "runs": runs, "skipped_worker_counts": skipped, "script_revision": REVISION,
           "guard": {"status_at_start": {"active": st.active, "reasons": st.reasons, "checked_utc": st.checked_utc},
                     "max_workers": cap, "memory_budget_bytes": budget, "poll_s": PG.POLL_S,
                     "low_priority": PG.low_priority_description()},
           "worker_counts_compared": len(runs),
           "outcomes_identical_across_worker_counts": reproducible if len(runs) > 1 else None}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print("outcomes identical across worker counts:", reproducible if len(runs) > 1 else "not evaluated (one count)")
    return 0 if reproducible else 1


if __name__ == "__main__":
    sys.exit(main())
