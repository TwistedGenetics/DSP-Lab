"""Child process of scripts/review/benchmark_scaling.py (one worker count per invocation).

A file, not ``python -c``: worker processes started with the 'spawn' method (the only method on Windows, the default on
macOS) re-import the main module and must be able to import the task function by name. The archive analysis is
scripts/m2_2/detection_statistics_v3.py (frozen; imported read-only by name). Prints one JSON line: captures, wall time,
outcome digest, per-capture median, and peak resident memory of this process and of every worker process.

  python scripts/review/benchmark_child.py ARCHIVE WORKERS LIMIT START_METHOD
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "m2_2"))

import detection_statistics_v3 as V3  # noqa: E402  (importable by name in every spawned worker)


def peak_rss_bytes() -> int | None:
    """Peak resident set size of the calling process: getrusage on POSIX (kB on Linux, bytes on macOS),
    GetProcessMemoryInfo.PeakWorkingSetSize on Windows; None where neither is available."""
    try:
        import resource
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(r) if sys.platform == "darwin" else int(r) * 1024
    except ImportError:
        pass
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class _PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        pmc = _PMC()
        pmc.cb = ctypes.sizeof(_PMC)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
            return int(pmc.PeakWorkingSetSize)
    return None


def task(t):
    rows = V3._shard_task(t)
    return rows, os.getpid(), peak_rss_bytes()


def outcome(r: dict) -> list:
    return [r["id"], r.get("status"), r.get("trusted"), [[a[0], a[1]] for a in r.get("arrivals", [])], r.get("error")]


def main() -> int:
    archive, workers, limit, method = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    man, problems = V3.verify_archive(archive)
    if problems:
        print(json.dumps({"error": "archive does not verify", "problems": problems[:5]}))
        return 2
    caps = man["captures"][:limit] if limit > 0 else man["captures"]
    by_shard: dict[str, list] = {}
    for c in caps:
        by_shard.setdefault(c["arrays"]["y"]["shard"], []).append(c)
    stim_keys = {st["sha256"]: st["key"] for st in man["stimuli"]["arrays"]}
    tasks = [(str(archive), s, by_shard[s["file"]], man["stimuli"]["file"], stim_keys, {}, V3.CFG)
             for s in man["shards"] if s["file"] in by_shard]
    worker_peaks: dict[int, int | None] = {}
    t0 = time.perf_counter()
    if workers == 1:
        rows = []
        for t in tasks:
            part, pid, pk = task(t)
            rows += part
            worker_peaks[pid] = pk
    else:
        with get_context(method).Pool(workers) as pool:
            rows = []
            for part, pid, pk in pool.imap(task, tasks):
                rows += part
                worker_peaks[pid] = max(pk or 0, worker_peaks.get(pid) or 0) or pk
    wall = time.perf_counter() - t0
    digest = hashlib.sha256(json.dumps(sorted(outcome(r) for r in rows), sort_keys=True).encode()).hexdigest()
    peaks = [v for v in worker_peaks.values() if v]
    print(json.dumps({"captures": len(rows), "wall_s": wall, "outcome_digest": digest,
                      "per_capture_median_s": sorted(r["seconds"] for r in rows)[len(rows) // 2],
                      "start_method": method if workers > 1 else "in-process",
                      "worker_processes_seen": len(worker_peaks),
                      "peak_rss_parent_bytes": peak_rss_bytes(),
                      "peak_rss_worker_max_bytes": max(peaks) if peaks else None}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
