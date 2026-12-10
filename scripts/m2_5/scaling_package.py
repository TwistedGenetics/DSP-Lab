"""M2.5 multicore scaling package (round 16, TASK.md s4 M2.5), prepared for the owner's Windows i9. PORTABLE (Windows,
macOS, Linux), standard library only (no install), and NEVER evidence for a criterion: one throwaway label, reduced n,
records written to a scratch directory OUTSIDE the repository.

It runs the harness's own command line (scripts/m2_5/binding_evaluation.py, opt-in unit mode) with 1, 2, 4 and 8
workers and reports, per worker count:
  record_sha256        SHA-256 of the record's canonical JSON without `timing`, `parallel` and the platform string;
                       identity across worker counts is required (record-hash identity)
  wall_seconds         the run's wall-clock duration
  peak_rss_mb          the largest total resident memory of the harness and all its workers (sampled every second)
  cpu_utilisation      CPU time of the process tree / (wall time x logical CPUs) (POSIX: from the children's rusage;
                       Windows: from the sampled process times)
  exit_code            0 or 1 complete (the outcome is in the record); 2, 3, 4 incomplete (round 16 table)
and two recovery checks at the largest worker count, each followed by a restart on the same checkpoints:
  worker_failure       one worker process is killed when about 40 % of the units are stored: exit 3, no record; the
                       restart resumes and its record hash equals the 1-worker record
  cancellation         the whole run is cancelled (POSIX SIGTERM to its process group; Windows CTRL_BREAK_EVENT) at
                       about 40 %: no record; the restart resumes and its record hash equals the 1-worker record
PASS iff every completed record hash is identical, both recoveries behave as stated, and no run crashes (exit 4).

Run it ONLY after the owner's permission (decision P5) and ONLY under the Music Production Mode guard:
    python scripts/local/production_guard.py permit --note "M2.5 scaling package (P5)"
    python scripts/local/production_guard.py run -- python scripts/m2_5/scaling_package.py --scratch D:/dsplab-scratch
With PYTHONPATH=src, the pinned environment (requirements/runtime.lock.txt) and OMP / OPENBLAS / MKL threads = 1 (set
here for the children). Output: <scratch>/scaling_package_result.json (send it back; it is not written into the
repository by this script). Expected cost with the defaults (A3, n = 40, block 2): a few minutes per worker count on an
8-core machine. Larger --n gives steadier timings at proportionally larger cost.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "scripts" / "m2_5" / "binding_evaluation.py"
LABEL = "DSP-LAB M2.5 round 16 scaling package (throwaway; never evidence for a criterion)"
WINDOWS = os.name == "nt"
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def processes() -> dict[int, tuple[int, int, float]]:
    """pid -> (parent pid, resident bytes, CPU seconds so far) for every process the user can see."""
    out: dict[int, tuple[int, int, float]] = {}
    if WINDOWS:
        ps = ("Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId) $($_.ParentProcessId) "
              "$($_.WorkingSetSize) $([double]$_.UserModeTime + [double]$_.KernelModeTime)\" }")
        txt = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
        for line in txt.splitlines():
            f = line.split()
            if len(f) == 4:
                out[int(f[0])] = (int(f[1]), int(float(f[2])), float(f[3]) / 1e7)       # 100 ns units
    else:
        txt = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,rss=,time="], capture_output=True, text=True).stdout
        for line in txt.splitlines():
            f = line.split()
            if len(f) == 4:
                t = [float(x) for x in f[3].replace("-", ":").split(":")]
                sec = sum(v * m for v, m in zip(reversed(t), (1, 60, 3600, 86400)))
                out[int(f[0])] = (int(f[1]), int(f[2]) * 1024, sec)
    return out


def tree(root: int, procs: dict[int, tuple[int, int, float]]) -> list[int]:
    kids, todo = [], [root]
    while todo:
        p = todo.pop()
        kids.append(p)
        todo += [c for c, (pp, _, _) in procs.items() if pp == p and c != p]
    return [p for p in kids if p in procs]


def canonical_sha(record: dict[str, Any]) -> str:
    r = {k: v for k, v in record.items() if k not in ("timing", "parallel")}
    env = dict(r.get("environment", {}))
    env.pop("platform", None)
    r["environment"] = env
    return hashlib.sha256(json.dumps(r, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run_harness(args: list[str], out_dir: Path, ck: Path, *, kill_worker_at: float | None = None,
                cancel_at: float | None = None, total_units: int = 0) -> dict[str, Any]:
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"), **{v: "1" for v in THREADS})
    cmd = [sys.executable, str(HARNESS), *args, "--out-dir", str(out_dir), "--checkpoint-dir", str(ck)]
    kw: dict[str, Any] = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {"start_new_session": True}
    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)
    peak, cpu, done = 0, 0.0, {"killed": None, "cancelled": False}
    out_lines: list[str] = []

    def sample() -> None:
        nonlocal peak, cpu
        while proc.poll() is None:
            procs = processes()
            pids = tree(proc.pid, procs)
            peak = max(peak, sum(procs[p][1] for p in pids))
            if WINDOWS:
                cpu = max(cpu, sum(procs[p][2] for p in pids))
            stored = len(list(ck.glob("*.json"))) if ck.is_dir() else 0
            frac = stored / total_units if total_units else 0.0
            if kill_worker_at is not None and done["killed"] is None and frac >= kill_worker_at:
                workers = [p for p in pids if p != proc.pid]
                if workers:
                    done["killed"] = workers[-1]
                    if WINDOWS:
                        subprocess.run(["taskkill", "/F", "/PID", str(workers[-1])], capture_output=True)
                    else:
                        os.kill(workers[-1], signal.SIGKILL)
            if cancel_at is not None and not done["cancelled"] and frac >= cancel_at:
                done["cancelled"] = True
                if WINDOWS:
                    proc.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    os.killpg(proc.pid, signal.SIGTERM)
            time.sleep(1.0)

    th = threading.Thread(target=sample, daemon=True)
    th.start()
    out, err = proc.communicate()
    th.join(timeout=5)
    wall = time.monotonic() - t0
    if not WINDOWS:
        try:
            import resource                                                 # (POSIX only: children's rusage)
            r = resource.getrusage(resource.RUSAGE_CHILDREN)
            cpu = r.ru_utime + r.ru_stime                                   # cumulative over every child so far
        except Exception:                                                   # noqa: BLE001 - reported as unknown
            cpu = float("nan")
    out_lines = out.splitlines()
    recs = sorted(out_dir.glob("*.json")) if out_dir.is_dir() else []
    rec = json.loads(recs[0].read_text(encoding="utf-8")) if recs else None
    return {"args": args, "exit_code": proc.returncode, "wall_seconds": round(wall, 2), "peak_rss_mb": round(peak / 2**20, 1),
            "cpu_seconds_cumulative": cpu, "record_sha256": canonical_sha(rec) if rec else None,
            "units_stored": len(list(ck.glob("*.json"))) if ck.is_dir() else 0, "killed_pid": done["killed"],
            "cancelled": done["cancelled"], "stderr_tail": err[-600:], "stdout_tail": out_lines[-3:]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scratch", type=Path, required=True, help="a directory OUTSIDE the repository")
    ap.add_argument("--criterion", default="A3", choices=("A3", "A4"))
    ap.add_argument("--n", type=int, default=40, help="captures per family (reduced; never evidence)")
    ap.add_argument("--block-size", type=int, default=2)
    ap.add_argument("--workers", default="1,2,4,8")
    a = ap.parse_args(argv)
    scratch = a.scratch.resolve()
    if REPO.resolve() in (scratch, *scratch.parents):
        print("REFUSED: --scratch must lie outside the repository", file=sys.stderr)
        return 2
    if scratch.exists() and any(scratch.iterdir()):
        print("REFUSED: --scratch must be empty (each run starts clean)", file=sys.stderr)
        return 2
    scratch.mkdir(parents=True, exist_ok=True)
    workers = [int(w) for w in a.workers.split(",")]
    base = ["--criterion", a.criterion, "--rehearsal", "--label", LABEL, "--reduced-n", str(a.n),
            "--block-size", str(a.block_size)]
    families = 24 if a.criterion == "A3" else 16
    units = families * -(-a.n // a.block_size)
    ncpu = os.cpu_count() or 1
    rows = []
    for j in workers:
        r = run_harness(base + ["--jobs", str(j)], scratch / f"out_j{j}", scratch / f"ck_j{j}", total_units=units)
        r["workers"] = j
        before = rows[-1]["cpu_seconds_cumulative"] if rows and not WINDOWS else 0.0   # POSIX rusage accumulates
        r["cpu_utilisation"] = (r["cpu_seconds_cumulative"] - before) / (r["wall_seconds"] * ncpu)
        rows.append(r)
        print(f"workers {j}: exit {r['exit_code']} wall {r['wall_seconds']} s peak {r['peak_rss_mb']} MB "
              f"cpu {r['cpu_utilisation']:.2f} hash {str(r['record_sha256'])[:12]}", flush=True)
    jmax, ref = max(workers), rows[0]["record_sha256"]
    rec = {}
    for name, kw in (("worker_failure", {"kill_worker_at": 0.4}), ("cancellation", {"cancel_at": 0.4})):
        out, ck = scratch / f"out_{name}", scratch / f"ck_{name}"
        first = run_harness(base + ["--jobs", str(jmax)], out, ck, total_units=units, **kw)
        again = run_harness(base + ["--jobs", str(jmax)], out, ck, total_units=units)
        ok_first = first["record_sha256"] is None and (first["exit_code"] == 3 if name == "worker_failure"
                                                        else first["exit_code"] not in (0, 1))
        rec[name] = {"interrupted": first, "restart": again, "pass": bool(
            ok_first and first["units_stored"] > 0 and again["exit_code"] in (0, 1) and again["record_sha256"] == ref)}
        print(f"{name}: {'PASS' if rec[name]['pass'] else 'FAIL'}", flush=True)
    complete = [r for r in rows if r["exit_code"] in (0, 1)]
    result = {"purpose": __doc__.splitlines()[0], "label": LABEL, "criterion": a.criterion, "n": a.n,
              "block_size": a.block_size, "units": units, "logical_cpus": ncpu,
              "environment": {"python": platform.python_version(), "platform": platform.platform(),
                              "machine": platform.machine(), "processor": platform.processor()},
              "rows": rows, "recovery": rec,
              "record_hash_identity": len(complete) == len(rows) and len({r["record_sha256"] for r in rows}) == 1,
              "no_crash": all(r["exit_code"] != 4 for r in rows),
              "note": "throwaway label, reduced n: never evidence for a criterion; send this file back"}
    result["pass"] = bool(result["record_hash_identity"] and result["no_crash"] and all(v["pass"] for v in rec.values()))
    (scratch / "scaling_package_result.json").write_text(json.dumps(result, indent=1, default=str) + "\n",
                                                         encoding="utf-8")
    print(f"overall: {'PASS' if result['pass'] else 'FAIL'}; {scratch / 'scaling_package_result.json'}")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
