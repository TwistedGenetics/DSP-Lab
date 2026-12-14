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

Safeguards (round 16 CP2 direction s5, R-I9; docs/M2_5_SCALING_PACKAGE_R16.md):
  preflight      refuses (exit 2) before anything runs unless: production mode is clear and the owner has permitted
                 local computing (scripts/local/production_guard.py status / permit); the interpreter is 64-bit
                 CPython 3.13 with the locked NumPy and SciPy; the process listing works (Windows: PowerShell CIM)
                 and taskkill exists; enough logical CPUs, memory and disk; the scratch directory is empty, outside
                 the repository, outside a cloud-sync folder and outside protected audio locations.
                 --preflight-only prints the checks and stops.
  watchdog       every 5 s during each harness run the package itself checks production mode (independently of the
                 guard that wraps it) and stops the run when it is active
  memory limit   the harness's process tree is stopped if its resident memory exceeds --max-memory-gb (default: the
                 guard's budget, half of physical memory)
  cancellation   SIGINT, SIGTERM and (Windows) CTRL_BREAK / CTRL_C on the package stop the current harness tree first
  cleanup        after every harness run, any process of its tree still alive is killed and counted; a leftover is
                 a failure
  priority       the harness runs at low priority (Windows BELOW_NORMAL, inherited by its workers; POSIX niceness 10)
  job object     (Windows; V1.0 direction s5, docs/M2_5_CPU_RESOURCE_CEILING_R17.md) the harness runs inside a job
                 object created and limited before it starts (scripts/local/job_control.py): the profile's hard CPU
                 ceiling, the memory limit as a hard job memory limit, an active-process limit of the largest worker
                 count + 4, BELOW_NORMAL for every process, no breakaway, kill-on-close, race-free start through a
                 trampoline; a stop ends with TerminateJobObject; job accounting is recorded per run
  profiles       --profile BENCH-LP (no CPU ceiling; scaling benchmarks: a point whose CPU share reaches the cap less 2
                 points is invalid) or SAFE-n (hard ceiling n %, 5..100; timings never compared with BENCH-LP).
                 Default SAFE-50 on Windows, BENCH-LP elsewhere, where a CPU ceiling is not enforceable and SAFE-n is
                 refused by the preflight (exit 2). The record keeps system-relative CPU, worker-relative CPU
                 (approximate on hybrid processors) and the priority apart
Exit codes: 0 PASS; 1 FAIL; 2 refused by the preflight; 3 ABORTED (cancelled, production mode or memory limit; the
partial result file says which; never evidence); 4 the package itself crashed (its harness trees are stopped first).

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
import importlib.util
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
from typing import Any, Callable

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "scripts" / "m2_5" / "binding_evaluation.py"
LABEL = "DSP-LAB M2.5 round 16 scaling package (throwaway; never evidence for a criterion)"
WINDOWS = os.name == "nt"
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
EXIT_PASS, EXIT_FAIL, EXIT_REFUSED, EXIT_ABORTED, EXIT_CRASH = 0, 1, 2, 3, 4
STOP_GRACE_S = 10.0
WATCH_EVERY = 5                    # samples (about 1 s each) between production-mode checks
GIB = 2**30
SYNC_FOLDERS = ("onedrive", "dropbox", "icloud", "google drive", "googledrive")


def _load_guard():
    spec = importlib.util.spec_from_file_location("dsp_lab_production_guard", REPO / "scripts" / "local" /
                                                  "production_guard.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


GUARD = _load_guard()
JC = GUARD.JC                      # scripts/local/job_control.py, loaded once by the guard


class Abort(Exception):
    """The package was asked to stop: cancelled by a signal, production mode, or the memory limit."""


_STATE: dict[str, Any] = {"proc": None, "seen": {}, "abort": None, "job": None, "limits": None}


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


def estimated_peak_gib(workers: int) -> float:
    """Conservative peak resident memory of one harness run: 0.4 GiB + 0.45 GiB a worker. From the round 16 mechanics
    test (Linux, n = 4: 0.42, 1.14 and 1.78 GB at 1, 2 and 4 workers), rounded up; not a measurement of the i9."""
    return 0.4 + 0.45 * workers


def _available_memory_bytes() -> int | None:
    if WINDOWS:
        import ctypes

        class _MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        ms = _MS()
        ms.dwLength = ctypes.sizeof(_MS)
        return int(ms.ullAvailPhys) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)) else None
    if sys.platform == "darwin":                 # macOS has no SC_AVPHYS_PAGES: free + inactive + speculative pages
        try:
            return darwin_available_bytes(subprocess.run(["vm_stat"], capture_output=True, text=True,
                                                         timeout=20).stdout)
        except (OSError, subprocess.SubprocessError, ValueError):
            return None
    if sys.platform.startswith("linux"):         # MemAvailable, not free pages (F-V1-11): see linux_available_bytes
        try:
            avail = linux_available_bytes(Path("/proc/meminfo").read_text(encoding="ascii"))
        except (OSError, ValueError):
            avail = None
        if avail is not None:
            return avail
    try:                                         # other POSIX, or a kernel without MemAvailable: free pages only
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        return None


def linux_available_bytes(meminfo: str) -> int | None:
    """Available memory on Linux: ``MemAvailable`` of /proc/meminfo (kB), the kernel's estimate of memory available
    for a new workload without swapping, which counts reclaimable page cache as Windows' ullAvailPhys and the macOS
    free + inactive + speculative estimate do. ``SC_AVPHYS_PAGES`` is free pages only: after heavy file I/O the page
    cache holds most of RAM, and the preflight refused with 2.2 GiB "available" on a 16 GB runner (D6 run 49271596935,
    SCL-05; F-V1-11). None when the field is missing or not in kB (the caller then falls back to free pages)."""
    import re
    m = re.search(r"^MemAvailable:\s+(\d+) kB$", meminfo, re.M)
    return int(m.group(1)) * 1024 if m else None


def darwin_available_bytes(vm_stat: str) -> int | None:
    """Available memory from `vm_stat` output: (free + inactive + speculative) pages x the page size it states.
    None if any of them is missing (the preflight then refuses: fail-safe)."""
    import re
    size = re.search(r"page size of (\d+) bytes", vm_stat)
    pages = {k: re.search(rf"^Pages {k}:\s+(\d+)\.", vm_stat, re.M) for k in ("free", "inactive", "speculative")}
    if size is None or any(m is None for m in pages.values()):
        return None
    return int(size.group(1)) * sum(int(m.group(1)) for m in pages.values())


def _locked_versions() -> dict[str, str]:
    out = {}
    for line in (REPO / "requirements" / "runtime.lock.txt").read_text(encoding="utf-8").splitlines():
        for name in ("numpy", "scipy"):
            if line.startswith(f"{name}=="):
                out[name] = line.split("==", 1)[1].split()[0].rstrip("\\").strip()
    return out


def preflight(scratch: Path, workers: list[int], max_memory_gib: float,
              guard_status: Callable[[], Any] | None = None, guard_permission: Callable[[], tuple] | None = None,
              procs: Callable[[], dict] | None = None, limits: Any = None) -> dict[str, dict[str, Any]]:
    """Every check: {"ok": bool, "detail": str}. Nothing is started or written."""
    c: dict[str, dict[str, Any]] = {}
    ok_ceiling, why_ceiling = JC.probe(limits if limits is not None else JC.Limits())
    c["resource_ceiling"] = {"ok": ok_ceiling, "detail": why_ceiling}

    def check(name: str, ok: bool, detail: str) -> None:
        c[name] = {"ok": bool(ok), "detail": detail}

    st = (guard_status or GUARD.status)()
    check("production_mode_clear", not st.active, "; ".join(st.reasons) or "clear")
    ok, why = (guard_permission or GUARD.permission)()
    check("owner_permission", ok, why)
    check("python_64bit_3_13", sys.maxsize > 2**32 and sys.version_info[:2] == (3, 13),
          f"{platform.python_implementation()} {platform.python_version()} {platform.architecture()[0]}")
    locked, have = _locked_versions(), {}
    for name in ("numpy", "scipy"):
        try:
            have[name] = importlib.import_module(name).__version__
        except Exception as e:                                              # noqa: BLE001 - reported
            have[name] = f"not importable ({type(e).__name__})"
    check("locked_numpy_scipy", have == locked, f"have {have}, lock {locked}")
    try:
        listing = (procs or processes)()
        mine = listing.get(os.getpid())
        check("process_listing", mine is not None and mine[1] > 0,
              f"{len(listing)} processes; this process {'seen' if mine else 'NOT seen'}"
              + (" (PowerShell CIM)" if WINDOWS else " (ps)"))
    except Exception as e:                                                  # noqa: BLE001 - reported
        check("process_listing", False, f"{type(e).__name__}: {e}")
    if WINDOWS:
        check("taskkill_available", shutil.which("taskkill") is not None, str(shutil.which("taskkill")))
    cpus = os.cpu_count() or 1
    check("logical_cpus", max(workers) <= cpus, f"{cpus} logical CPUs; largest worker count {max(workers)}")
    need = estimated_peak_gib(max(workers))
    budget = GUARD.memory_budget_bytes()
    check("memory_limit_within_budget", budget is not None and max_memory_gib * GIB <= budget,
          f"limit {max_memory_gib:.1f} GiB; guard budget {budget / GIB if budget else float('nan'):.1f} GiB")
    check("estimate_within_limit", need <= max_memory_gib,
          f"estimated peak {need:.1f} GiB at {max(workers)} workers; limit {max_memory_gib:.1f} GiB")
    avail = _available_memory_bytes()
    check("memory_available", avail is not None and avail >= (need + 2.0) * GIB,
          f"available {avail / GIB if avail else float('nan'):.1f} GiB; needed {need + 2.0:.1f} GiB (estimate + 2)")
    s = scratch.resolve()
    check("scratch_outside_repository", REPO.resolve() not in (s, *s.parents), str(s))
    check("scratch_empty", not s.exists() or not any(s.iterdir()), str(s))
    check("scratch_not_cloud_synced", not any(f in str(s).lower() for f in SYNC_FOLDERS), str(s))
    hits = GUARD.protected_hits([str(s)])
    check("scratch_not_protected", not hits, ", ".join(hits) or "none")
    probe = s if s.exists() else next((p for p in s.parents if p.exists()), s.anchor)
    free = shutil.disk_usage(probe).free
    check("disk_free", free >= 2 * GIB, f"{free / GIB:.1f} GiB free on {probe}")
    return c


def _signal_stop(signum, frame) -> None:                                    # noqa: ARG001
    _STATE["abort"] = _STATE["abort"] or f"SIGNAL {signal.Signals(signum).name}"
    if _STATE["proc"] is not None:
        stop_tree(_STATE["proc"])
    raise Abort(_STATE["abort"])


def install_signal_handlers() -> None:
    sigs = [signal.SIGINT, signal.SIGTERM] + ([signal.SIGBREAK] if WINDOWS else [])
    for s in sigs:
        signal.signal(s, _signal_stop)


def stop_tree(proc: subprocess.Popen, grace_s: float = STOP_GRACE_S, job: Any = None) -> None:
    """Ask the harness's process group to stop, wait, then force (Windows with a job: TerminateJobObject); then kill
    any process of its tree still alive."""
    job = job if job is not None else _STATE.get("job")
    if WINDOWS and job is not None:
        if proc.poll() is None:
            try:
                proc.send_signal(signal.CTRL_BREAK_EVENT)
                proc.wait(timeout=grace_s)
            except (subprocess.TimeoutExpired, OSError, ValueError):
                pass
        job.terminate(1)
        JC.wait_gone(job, grace_s)
        kill_leftovers(proc.pid)
        return
    if proc.poll() is None:
        try:
            if WINDOWS:
                proc.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=grace_s)
        except (subprocess.TimeoutExpired, OSError, ValueError):
            pass
        if proc.poll() is None:
            if WINDOWS:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
            else:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            try:
                proc.wait(timeout=grace_s)
            except subprocess.TimeoutExpired:
                pass
    kill_leftovers(proc.pid)


def survivors(root_pid: int) -> list[int]:
    """Processes of the harness's tree still alive: POSIX, every member of its process group; Windows, every process
    seen in its tree that still exists with the same parent (a re-used PID has another parent)."""
    if WINDOWS:
        now = processes()
        return [p for p, pp in _STATE["seen"].items() if p != os.getpid() and p in now and now[p][0] == pp]
    txt = subprocess.run(["ps", "-A", "-o", "pid=,pgid=,stat="], capture_output=True, text=True).stdout
    return [int(f[0]) for f in (ln.split() for ln in txt.splitlines()) if len(f) >= 3 and int(f[1]) == root_pid
            and int(f[0]) != os.getpid() and not f[2].startswith("Z")]             # a zombie is already dead


def kill_leftovers(root_pid: int) -> list[int]:
    left = survivors(root_pid)
    for p in left:
        if WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p)], capture_output=True)
        else:
            try:
                os.kill(p, signal.SIGKILL)
            except ProcessLookupError:
                pass
    return left


def canonical_sha(record: dict[str, Any]) -> str:
    r = {k: v for k, v in record.items() if k not in ("timing", "parallel")}
    env = dict(r.get("environment", {}))
    env.pop("platform", None)
    r["environment"] = env
    return hashlib.sha256(json.dumps(r, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def run_harness(args: list[str], out_dir: Path, ck: Path, *, kill_worker_at: float | None = None,
                cancel_at: float | None = None, total_units: int = 0, max_memory_bytes: int | None = None,
                guard_status: Callable[[], Any] | None = None) -> dict[str, Any]:
    if _STATE["abort"]:
        raise Abort(_STATE["abort"])
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"), **{v: "1" for v in THREADS})
    cmd = [sys.executable, str(HARNESS), *args, "--out-dir", str(out_dir), "--checkpoint-dir", str(ck)]
    kw: dict[str, Any] = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.BELOW_NORMAL_PRIORITY_CLASS}
                          if WINDOWS else {"start_new_session": True})
    t0 = time.monotonic()
    # output to files and a short polling loop (not communicate): the main thread stays responsive to SIGBREAK /
    # SIGTERM on every platform, and no pipe can fill up
    log_out, log_err = out_dir.parent / f"{out_dir.name}.stdout.txt", out_dir.parent / f"{out_dir.name}.stderr.txt"
    log_out.parent.mkdir(parents=True, exist_ok=True)
    fo, fe = open(log_out, "w", encoding="utf-8"), open(log_err, "w", encoding="utf-8")
    limits, job = _STATE.get("limits"), None
    # F-V1-8 (RC2 review): a stop signal during the start is deferred until the harness is registered, then handled
    # by the usual handler (stop the tree, abort), so the harness never outlives the package
    deferred = GUARD._defer_cancel()                                     # noqa: SLF001 - shared guard helper
    try:
        if WINDOWS and limits is not None:
            try:
                proc, job = JC.launch_in_job(cmd, limits, cwd=REPO, env=env, stdout=fo, stderr=fe, text=True)
            except JC.JobError as e:
                fo.close()
                fe.close()
                raise Abort(f"RESOURCE_CEILING job object refused: {e}") from e
        else:
            proc = subprocess.Popen(GUARD.low_priority_prefix() + cmd, cwd=REPO, env=env, stdout=fo, stderr=fe,
                                    text=True, **kw)
        _STATE["proc"], _STATE["seen"], _STATE["job"] = proc, {}, job
    finally:
        pending = deferred()
    if pending:
        try:
            _signal_stop(pending[0], None)                               # stops the registered tree, raises Abort
        finally:
            fo.close()
            fe.close()
            if job is not None:
                job.close()                                              # kill on close: nothing of it survives
    peak, cpu, done = 0, 0.0, {"killed": None, "cancelled": False, "abort": None}
    out_lines: list[str] = []
    check_mode = guard_status or GUARD.status

    def sample() -> None:
        nonlocal peak, cpu
        k = 0
        while proc.poll() is None:
            procs = processes()
            pids = tree(proc.pid, procs)
            _STATE["seen"].update({p: procs[p][0] for p in pids})
            peak = max(peak, sum(procs[p][1] for p in pids))
            k += 1
            if max_memory_bytes is not None and peak > max_memory_bytes and done["abort"] is None:
                done["abort"] = f"MEMORY_LIMIT {peak / GIB:.2f} GiB > {max_memory_bytes / GIB:.2f} GiB"
            if job is not None and done["abort"] is None:
                viol = job.limit_violations()
                if "JOB_MEMORY_LIMIT" in viol:
                    done["abort"] = "MEMORY_LIMIT job memory limit reached (allocation refused inside the job)"
                elif "ACTIVE_PROCESS_LIMIT" in viol:
                    done["abort"] = "WORKER_LIMIT job active-process limit reached (a process was refused)"
            if k % WATCH_EVERY == 0 and done["abort"] is None:
                st = check_mode()
                if st.active:
                    done["abort"] = "PRODUCTION_MODE " + "; ".join(st.reasons)
            if done["abort"] is not None:
                _STATE["abort"] = _STATE["abort"] or done["abort"]
                stop_tree(proc)
                return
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
    try:
        while proc.poll() is None:
            time.sleep(0.2)
    finally:
        th.join(timeout=STOP_GRACE_S + 5)
        left = kill_leftovers(proc.pid)
        acct = None
        if job is not None:
            acct = job.accounting()
            if acct["active_processes"]:                # anything of the tree still alive: end it, count it
                job.terminate(1)
                JC.wait_gone(job)
            if done["abort"] is None and job.limit_violations():
                done["abort"] = "JOB_LIMIT " + ", ".join(job.limit_violations())
            job.close()
        _STATE["proc"], _STATE["job"] = None, None
        fo.close()
        fe.close()
    wall = time.monotonic() - t0
    out = log_out.read_text(encoding="utf-8", errors="replace")
    err = log_err.read_text(encoding="utf-8", errors="replace")
    if acct is not None:
        cpu = acct["user_s"] + acct["kernel_s"]                         # job accounting: the whole tree, exact
    elif not WINDOWS:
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
            "cancelled": done["cancelled"], "aborted": done["abort"], "leftover_processes_killed": left,
            "job_accounting": acct, "job_leftover_processes": acct["active_processes"] if acct else None,
            "stderr_tail": err[-600:], "stdout_tail": out_lines[-3:]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scratch", type=Path, required=True, help="a directory OUTSIDE the repository")
    ap.add_argument("--criterion", default="A3", choices=("A3", "A4"))
    ap.add_argument("--n", type=int, default=40, help="captures per family (reduced; never evidence)")
    ap.add_argument("--block-size", type=int, default=2)
    ap.add_argument("--workers", default="1,2,4,8")
    budget = GUARD.memory_budget_bytes()
    ap.add_argument("--max-memory-gb", type=float, default=(budget / GIB) if budget else 4.0,
                    help="stop a harness run whose process tree exceeds this resident memory (default: the guard's "
                         "budget, half of physical memory; DSPLAB_MEMORY_BUDGET_GIB lowers it)")
    ap.add_argument("--profile", default=JC.DEFAULT_PROFILE if WINDOWS else JC.BENCH,
                    help="BENCH-LP (no CPU ceiling; scaling benchmarks) or SAFE-n (hard CPU ceiling n %% of all "
                         "logical processors, 5..100; Windows only). Default: SAFE-50 on Windows, BENCH-LP elsewhere")
    ap.add_argument("--preflight-only", action="store_true", help="print the checks and stop")
    a = ap.parse_args(argv)
    scratch = a.scratch.resolve()
    workers = [int(w) for w in a.workers.split(",")]
    try:
        a.profile, cap = JC.parse_profile(a.profile)
    except ValueError as e:
        print(f"REFUSED: {e}; nothing was started", file=sys.stderr)
        return EXIT_REFUSED
    limits = JC.Limits(cpu_cap_percent=cap, max_memory_bytes=int(a.max_memory_gb * GIB),
                       max_active_processes=max(workers) + 4)
    _STATE["limits"] = limits
    checks = preflight(scratch, workers, a.max_memory_gb, limits=limits)
    for name, v in checks.items():
        print(f"preflight {'ok  ' if v['ok'] else 'FAIL'} {name}: {v['detail']}", flush=True)
    if not all(v["ok"] for v in checks.values()):
        print("REFUSED by the preflight; nothing was started", file=sys.stderr)
        return EXIT_REFUSED
    if a.preflight_only:
        return EXIT_PASS
    scratch.mkdir(parents=True, exist_ok=True)
    install_signal_handlers()
    try:
        return _run_all(a, scratch, workers, checks)
    except Abort as e:
        if _STATE["proc"] is not None:
            stop_tree(_STATE["proc"])
        _write_partial(scratch, "ABORTED", str(e), checks)
        print(f"ABORTED: {e}; every harness process stopped; partial result is not evidence", file=sys.stderr)
        return EXIT_ABORTED
    except Exception as e:                                                  # noqa: BLE001 - crash: stop, then 4
        if _STATE["proc"] is not None:
            stop_tree(_STATE["proc"])
        _write_partial(scratch, "CRASHED", f"{type(e).__name__}: {e}", checks)
        raise


_ROWS: list[dict[str, Any]] = []


def _write_partial(scratch: Path, outcome: str, reason: str, checks: dict) -> None:
    (scratch / "scaling_package_result.json").write_text(json.dumps({
        "purpose": __doc__.splitlines()[0], "outcome": outcome, "reason": reason, "preflight": checks,
        "rows_completed_before_stop": _ROWS, "pass": False,
        "note": "stopped before the end: never evidence; send this file back"}, indent=1, default=str) + "\n",
        encoding="utf-8")


def _run_all(a: argparse.Namespace, scratch: Path, workers: list[int], checks: dict) -> int:
    limit = int(a.max_memory_gb * GIB)
    cap = _STATE["limits"].cpu_cap_percent if _STATE.get("limits") is not None else 100
    base = ["--criterion", a.criterion, "--rehearsal", "--label", LABEL, "--reduced-n", str(a.n),
            "--block-size", str(a.block_size)]
    families = 24 if a.criterion == "A3" else 16
    units = families * -(-a.n // a.block_size)
    ncpu = os.cpu_count() or 1
    rows = _ROWS
    rows.clear()
    for j in workers:
        r = run_harness(base + ["--jobs", str(j)], scratch / f"out_j{j}", scratch / f"ck_j{j}", total_units=units,
                        max_memory_bytes=limit)
        if r["aborted"]:
            raise Abort(r["aborted"])
        r["workers"] = j
        before = rows[-1]["cpu_seconds_cumulative"] if rows and not WINDOWS else 0.0   # POSIX rusage accumulates
        r["cpu_utilisation"] = (r["cpu_seconds_cumulative"] - before) / (r["wall_seconds"] * ncpu)
        r["resource_profile"] = a.profile
        r.update(JC.cpu_shares(r["cpu_seconds_cumulative"] - before, r["wall_seconds"], j, ncpu,
                               cap if WINDOWS else None))
        r["valid_for_scaling"] = a.profile == JC.BENCH and not r["cap_bound"]
        rows.append(r)
        print(f"workers {j}: exit {r['exit_code']} wall {r['wall_seconds']} s peak {r['peak_rss_mb']} MB "
              f"cpu {r['cpu_utilisation']:.2f} hash {str(r['record_sha256'])[:12]}", flush=True)
    jmax, ref = max(workers), rows[0]["record_sha256"]
    rec = {}
    for name, kw in (("worker_failure", {"kill_worker_at": 0.4}), ("cancellation", {"cancel_at": 0.4})):
        out, ck = scratch / f"out_{name}", scratch / f"ck_{name}"
        first = run_harness(base + ["--jobs", str(jmax)], out, ck, total_units=units, max_memory_bytes=limit, **kw)
        if first["aborted"]:
            raise Abort(first["aborted"])
        again = run_harness(base + ["--jobs", str(jmax)], out, ck, total_units=units, max_memory_bytes=limit)
        if again["aborted"]:
            raise Abort(again["aborted"])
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
              "preflight": checks, "max_memory_gb": a.max_memory_gb, "rows": rows, "recovery": rec,
              "resource_profile": a.profile, "resource_limits": _STATE["limits"].describe(),
              "priority": GUARD.low_priority_description(), "cpu_topology": JC.cpu_topology(),
              "timings_comparable_with_bench_lp": a.profile == JC.BENCH,
              "record_hash_identity": len(complete) == len(rows) and len({r["record_sha256"] for r in rows}) == 1,
              "no_crash": all(r["exit_code"] != 4 for r in rows),
              "no_leftover_processes": all(not r["leftover_processes_killed"] and not r["job_leftover_processes"]
                                           for r in rows) and all(
                  not v[k]["leftover_processes_killed"] and not v[k]["job_leftover_processes"]
                  for v in rec.values() for k in ("interrupted", "restart")),
              "note": "throwaway label, reduced n: never evidence for a criterion; send this file back"}
    result["outcome"] = "COMPLETE"
    result["scaling_points_valid"] = (all(r["valid_for_scaling"] for r in rows) if a.profile == JC.BENCH
                                      else "not applicable (SAFE profile: timings not comparable)")
    result["pass"] = bool(result["record_hash_identity"] and result["no_crash"] and result["no_leftover_processes"]
                          and all(v["pass"] for v in rec.values()) and result["scaling_points_valid"] is not False)
    (scratch / "scaling_package_result.json").write_text(json.dumps(result, indent=1, default=str) + "\n",
                                                         encoding="utf-8")
    print(f"overall: {'PASS' if result['pass'] else 'FAIL'}; {scratch / 'scaling_package_result.json'}")
    return EXIT_PASS if result["pass"] else EXIT_FAIL


if __name__ == "__main__":
    raise SystemExit(main())
