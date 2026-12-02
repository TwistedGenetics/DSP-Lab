#!/usr/bin/env python3
"""Music Production Mode guard for local DSP-Lab workloads (checkpoint 17 section 7; mandatory on the MacBook).

DSP-Lab never competes with music production. Before a heavy local workload starts, and every few seconds while it
runs, the guard checks whether production mode is active. If it is, the workload is refused, or stopped together with
all of its processes; a stopped run's results are discarded, never kept as partial evidence. Workloads run at low
priority (nice 10; on macOS also `taskpolicy -c utility`; on Windows BELOW_NORMAL priority).

Production mode is active when ANY of these holds (fail-safe: anything uncertain counts as active):
  1. the flag file exists: ~/.config/twisted-genetics/music-production-mode (always checked), or the path named by
     DSPLAB_PRODUCTION_MODE_FLAG (checked in addition, never instead);
  2. DSPLAB_MUSIC_PRODUCTION_MODE or MUSIC_PRODUCTION_MODE is 1/true/yes/on;
  3. a music-production application is running (built-in list below, plus names added one per line in
     ~/.config/twisted-genetics/production-apps.txt; additions only);
  4. the running processes cannot be listed (the guard cannot show that no music application is running).

The guard has no switch that disables it: setting a variable to 0 does not clear a flag file or a running application.
How the owner's shared Local/Cloud/Hybrid build infrastructure sets production mode is not defined in DSP-Lab; the
flag file and the variable are the interface offered for it (to be confirmed by the owner).

  python scripts/local/production_guard.py status            exit 0 clear, 75 active (JSON on stdout)
  python scripts/local/production_guard.py run -- CMD ...    run CMD under the guard: exit 75 if refused or stopped,
                                                             otherwise CMD's own exit code
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

EX_PRODUCTION = 75   # EX_TEMPFAIL: refused or stopped because production mode is active; try again later
TRUE = {"1", "true", "yes", "on"}
ENV_VARS = ("DSPLAB_MUSIC_PRODUCTION_MODE", "MUSIC_PRODUCTION_MODE")
# Matched case-insensitively against the process name (basename): exact names, then prefixes.
APPS_EXACT = {"live", "reaper", "reason", "renoise", "mpc", "mainstage", "logic pro", "logic pro x", "garageband",
              "ableton live", "bitwig studio", "cubase", "nuendo", "studio one", "pro tools", "fl studio",
              "maschine 2", "serato dj pro", "traktor", "audio hijack"}
APPS_PREFIX = ("ableton live", "logic pro", "bitwig", "cubase", "nuendo", "studio one", "pro tools", "fl studio",
               "fl64", "maschine", "mpc ", "reaper", "renoise", "mainstage")
POLL_S = 5.0


def config_dir() -> Path:
    return Path.home() / ".config" / "twisted-genetics"


def flag_paths() -> list[Path]:
    paths = [config_dir() / "music-production-mode"]
    extra = os.environ.get("DSPLAB_PRODUCTION_MODE_FLAG")
    if extra:
        paths.append(Path(extra).expanduser())
    return paths


def app_names() -> tuple[set[str], tuple[str, ...]]:
    exact, prefix = set(APPS_EXACT), list(APPS_PREFIX)
    extra = config_dir() / "production-apps.txt"
    if extra.is_file():
        for line in extra.read_text(encoding="utf-8", errors="replace").splitlines():
            name = line.strip().lower()
            if name and not name.startswith("#"):
                exact.add(name)
                prefix.append(name)
    return exact, tuple(prefix)


def list_processes() -> list[str]:
    """Names of the running processes. Raises on failure (the caller treats that as production mode)."""
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=20,
                             check=True).stdout
        names = [ln.split('","')[0].strip('"') for ln in out.splitlines() if ln.strip()]
        return [n[:-4] if n.lower().endswith(".exe") else n for n in names]
    args = ["ps", "-axco", "comm="] if sys.platform == "darwin" else ["ps", "-eo", "comm="]
    out = subprocess.run(args, capture_output=True, text=True, timeout=20, check=True).stdout
    names = [os.path.basename(ln.strip()) for ln in out.splitlines() if ln.strip()]
    if not names:
        raise RuntimeError("empty process list")
    return names


@dataclass
class Status:
    active: bool
    reasons: list[str] = field(default_factory=list)
    platform: str = sys.platform
    checked_utc: str = ""
    action: str = ""          # set by run_guarded: "refused" (never started) or "stopped" (terminated while running)


def status(processes: Callable[[], list[str]] = list_processes) -> Status:
    reasons = []
    for p in flag_paths():
        if p.exists():
            reasons.append(f"flag file present: {p}")
    for v in ENV_VARS:
        if os.environ.get(v, "").strip().lower() in TRUE:
            reasons.append(f"environment: {v}={os.environ[v]}")
    exact, prefix = app_names()
    try:
        for name in processes():
            low = name.strip().lower()
            if low in exact or low.startswith(prefix):
                reasons.append(f"music application running: {name}")
    except Exception as e:  # fail-safe: an unverifiable state counts as production mode
        reasons.append(f"running processes could not be listed ({type(e).__name__}: {e})")
    return Status(active=bool(reasons), reasons=sorted(set(reasons)),
                  checked_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))


# ------------------------------------------------------------------ resources

def _sysctl(name: str) -> int | None:
    try:
        return int(subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, timeout=10,
                                  check=True).stdout.strip())
    except Exception:
        return None


def physical_memory_bytes() -> int | None:
    if sys.platform == "darwin":
        return _sysctl("hw.memsize")
    if os.name == "nt":
        import ctypes

        class _MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        ms = _MS()
        ms.dwLength = ctypes.sizeof(_MS)
        return int(ms.ullTotalPhys) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)) else None
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        return None


def memory_budget_bytes() -> int | None:
    """Half of physical memory; DSPLAB_MEMORY_BUDGET_GIB may lower it, never raise it."""
    phys = physical_memory_bytes()
    if phys is None:
        return None
    budget = phys // 2
    env = os.environ.get("DSPLAB_MEMORY_BUDGET_GIB")
    if env:
        try:
            budget = min(budget, int(float(env) * 2**30))
        except ValueError:
            pass
    return budget


def max_workers() -> int:
    """Worker cap. macOS: the performance-core count (Apple silicon: hw.perflevel0.physicalcpu), so efficiency cores
    stay free; elsewhere the logical CPU count."""
    cpus = os.cpu_count() or 1
    if sys.platform == "darwin":
        p = _sysctl("hw.perflevel0.physicalcpu")
        return max(1, min(cpus, p if p else cpus - 2))
    return cpus


NICE = 10
# Sets the niceness in the workload's own process (setpriority, then exec), so the result does not depend on how an
# external `nice` interacts with other launchers; on macOS the external chain `taskpolicy -c utility nice -n 10`
# left the workload at niceness 0 (CI runs 46874452029 and 46878161358).
_LAUNCHER = ("import os, sys\n"
             "try:\n"
             f"    os.setpriority(os.PRIO_PROCESS, 0, max({NICE}, os.getpriority(os.PRIO_PROCESS, 0)))\n"
             "except (OSError, AttributeError) as e:\n"
             "    sys.stderr.write('production_guard: low priority not applied: %s\\n' % e)\n"
             "os.execvp(sys.argv[1], sys.argv[1:])\n")


def low_priority_prefix() -> list[str]:
    """POSIX: a launcher that sets niceness NICE in the process itself and execs the workload; macOS additionally the
    `utility` QoS clamp (taskpolicy) around it. Windows: none (BELOW_NORMAL priority class at creation)."""
    if os.name == "nt":
        return []
    pre = [sys.executable, "-c", _LAUNCHER]
    if sys.platform == "darwin" and Path("/usr/sbin/taskpolicy").exists():
        pre = ["/usr/sbin/taskpolicy", "-c", "utility"] + pre
    return pre


def low_priority_description() -> str:
    if os.name == "nt":
        return "Windows priority class BELOW_NORMAL"
    d = f"setpriority(PRIO_PROCESS) niceness {NICE} in the workload process"
    if sys.platform == "darwin" and Path("/usr/sbin/taskpolicy").exists():
        d = "taskpolicy -c utility (QoS clamp); " + d
    return d


# ------------------------------------------------------------------ guarded execution

def _kill_tree(p: subprocess.Popen) -> None:
    if p.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        return
    try:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_guarded(cmd: list[str], *, env: dict | None = None, cwd: str | None = None, poll_s: float = POLL_S,
                capture: bool = False, check: Callable[[], Status] = status) -> tuple[int, Status | None, str]:
    """Run ``cmd`` at low priority under the guard. Returns (exit code, the Status that refused or stopped it or None,
    captured stdout). Exit code EX_PRODUCTION when refused or stopped."""
    st = check()
    if st.active:
        st.action = "refused"
        return EX_PRODUCTION, st, ""
    kw: dict = {"env": env, "cwd": cwd}
    if capture:
        kw["stdout"] = subprocess.PIPE
        kw["text"] = True
    if os.name == "nt":
        kw["creationflags"] = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    p = subprocess.Popen(low_priority_prefix() + list(cmd), **kw)
    tripped: list[Status] = []
    done = threading.Event()

    def watch() -> None:
        while not done.wait(poll_s):
            s = check()
            if s.active:
                s.action = "stopped"
                tripped.append(s)
                _kill_tree(p)
                return

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    out = p.communicate()[0] if capture else None
    p.wait()
    done.set()
    t.join(timeout=poll_s + 10)
    if tripped:
        return EX_PRODUCTION, tripped[0], ""
    return p.returncode, None, out or ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    r = sub.add_parser("run")
    r.add_argument("--poll-s", type=float, default=POLL_S)
    r.add_argument("command", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    if a.cmd == "status":
        st = status()
        rec = {**asdict(st), "max_workers": max_workers(), "memory_budget_bytes": memory_budget_bytes()}
        print(json.dumps(rec, indent=1))
        return EX_PRODUCTION if st.active else 0
    cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
    if not cmd:
        ap.error("run needs a command after --")
    code, st, _ = run_guarded(cmd, poll_s=a.poll_s)
    if st is not None:
        print(f"MUSIC PRODUCTION MODE: workload {st.action}; nothing from it is kept. " + "; ".join(st.reasons),
              file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
