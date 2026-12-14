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

Checkpoint 18 section 8 (revision 2). The owner-controlled persistent mode is the primary protection; detection of a
running music application is supplementary:
  persistent mode     `enter` creates the flag file, which survives restarts until `leave` removes it
  manual permission   local computing never resumes by itself: after `leave`, after `enter`, after any stop and on a
                      machine with no record, a workload is refused (exit 77) until the owner runs `permit`
  safe stopping       SIGTERM to the workload's process group (Windows: CTRL_BREAK_EVENT) with a grace period, then
                      SIGKILL (Windows: taskkill /T /F); the stop is recorded and revokes the permission
  owner cancel        Ctrl+C, or SIGTERM / SIGHUP (Windows: CTRL_BREAK) sent to the guard, stops the workload the same
                      way before the guard exits (130); the workload never outlives its guard (round 16 CP2 s5)
  requests kept       a refused or interrupted request is preserved in the queue (command, directory, commit); `queue`
                      lists it, `requeue ID` runs it again under the guard after permission, `drop ID` removes it
  protected paths     a command naming a path inside an audio plug-in, driver or application location is refused
                      (exit 73): DSP-Lab never writes to Ableton, Core Audio, interface drivers or production plug-ins
  no background work  no daemon, no service, no runner: the guard runs only while it wraps a workload
  boot binding (G-1)  the permission is bound to the current boot (Linux boot_id, macOS boot session UUID, Windows
                      kernel boot time and boot counter): a restart revokes it, and a permission or boot identity that
                      cannot be verified counts as NOT permitted (fail closed; V1.0 direction s5, LAB-MPM-015)
  Windows job object  on Windows every workload runs inside a job object (scripts/local/job_control.py): process-tree
                      containment without breakaway, kill-on-close, BELOW_NORMAL priority for every process, the
                      memory budget as a hard job memory limit, and with `--profile SAFE-n` a hard CPU-rate ceiling of
                      n % of all logical processors (default BENCH-LP: no CPU ceiling, so a wrapped package that sets
                      its own ceiling is not throttled). POSIX: a CPU ceiling is not enforceable and is refused (exit
                      78), never claimed
State: ~/.config/twisted-genetics/dsp-lab/ (state.json, events.jsonl, queue/). Exit codes: 0 or the workload's own
code; 73 protected path; 75 production mode (refused or stopped); 77 awaiting the owner's permission (also: boot
identity changed or unverifiable); 78 a requested resource ceiling cannot be applied here (refused, nothing started);
130 cancelled by the owner.

  python scripts/local/production_guard.py status            exit 0 clear and permitted, 75 active, 77 not permitted
  python scripts/local/production_guard.py enter [--reason TEXT] | leave | permit [--note TEXT]
  python scripts/local/production_guard.py run [--profile BENCH-LP|SAFE-n] -- CMD ...    run CMD under the guard
  python scripts/local/production_guard.py queue | requeue ID | drop ID
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

EX_PRODUCTION = 75   # EX_TEMPFAIL: refused or stopped because production mode is active; try again later
EX_NOPERM = 77       # EX_NOPERM: the owner has not permitted local computing since the last mode change or stop
EX_PROTECTED = 73    # EX_CANTCREAT: the command names a protected audio location
EX_CONFIG = 78       # EX_CONFIG: a requested resource ceiling cannot be applied on this platform; nothing started
EX_CANCELLED = 130   # the owner cancelled the guard (Ctrl+C, or SIGTERM / SIGHUP / CTRL_BREAK to the guard): the
                     # workload and its processes are stopped first; the stop revokes the permission
STOP_GRACE_S = 10.0
TRUE = {"1", "true", "yes", "on"}
ENV_VARS = ("DSPLAB_MUSIC_PRODUCTION_MODE", "MUSIC_PRODUCTION_MODE")
# Matched case-insensitively against the process name (basename): exact names, then prefixes.
APPS_EXACT = {"live", "reaper", "reason", "renoise", "mpc", "mainstage", "logic pro", "logic pro x", "garageband",
              "ableton live", "bitwig studio", "cubase", "nuendo", "studio one", "pro tools", "fl studio",
              "maschine 2", "serato dj pro", "traktor", "audio hijack"}
APPS_PREFIX = ("ableton live", "logic pro", "bitwig", "cubase", "nuendo", "studio one", "pro tools", "fl studio",
               "fl64", "maschine", "mpc ", "reaper", "renoise", "mainstage")
POLL_S = 5.0


def _load_job_control():
    """scripts/local/job_control.py, loaded by path (the guard runs without an install)."""
    name = "dsp_lab_job_control"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().with_name("job_control.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod                                     # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


JC = _load_job_control()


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


# ------------------------------------------------------------------ persistent mode, permission, queue

def state_dir() -> Path:
    return config_dir() / "dsp-lab"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _stamp() -> float:
    return time.time()


def _load_state() -> dict[str, Any]:
    f = state_dir() / "state.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_STATE_LOCK = threading.Lock()


def _save_state(st: dict[str, Any]) -> None:
    """Atomic write of state.json. Each write has its own temporary file in the same directory, so concurrent writers
    (threads, or the guard and a workload in two processes) cannot rename each other's file away (regression test
    tests/integration/test_production_guard_state_race.py; CI run 48412739918). Last writer wins."""
    d = state_dir()
    d.mkdir(parents=True, exist_ok=True)
    with _STATE_LOCK:
        fd, name = tempfile.mkstemp(prefix="state.json.", suffix=".tmp", dir=d)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(st, indent=1) + "\n")
            for attempt in range(50):
                try:
                    os.replace(name, d / "state.json")
                    break
                except PermissionError:          # Windows: another process is replacing or reading it this instant
                    if attempt == 49:
                        raise
                    time.sleep(0.01)
        finally:
            if os.path.exists(name):
                os.remove(name)


def _event(name: str, **kw: Any) -> None:
    d = state_dir()
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "events.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"utc": _now(), "event": name, **kw}) + "\n")
    st = _load_state()
    st[name + "_at"] = _stamp()
    st[name + "_utc"] = _now()
    _save_state(st)


def enter(reason: str = "") -> Path:
    """Persistent Music Production Mode: create the flag file (survives restarts) and revoke the permission."""
    f = flag_paths()[0]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"entered_utc": _now(), "reason": reason}) + "\n", encoding="utf-8")
    _event("entered", reason=reason)
    return f


def leave() -> bool:
    """Leave the persistent mode (remove the flag file). Local computing stays refused until ``permit``."""
    f = flag_paths()[0]
    existed = f.exists()
    if existed:
        f.unlink()
    _event("left", flag_existed=existed)
    return existed


def _windows_boot_identity() -> str | None:
    """Kernel boot time (NtQuerySystemInformation, SystemTimeOfDayInformation; whole seconds) plus the boot counter
    (registry PrefetchParameters BootId) when readable. A clock step that moves the recorded boot time revokes the
    permission too: fail closed. Windows Fast Startup "Shut down" resumes the same kernel session, so it is not a
    new boot (documented limitation; a Restart is)."""
    import ctypes

    class _TOD(ctypes.Structure):
        _fields_ = [("BootTime", ctypes.c_int64), ("CurrentTime", ctypes.c_int64), ("TimeZoneBias", ctypes.c_int64),
                    ("TimeZoneId", ctypes.c_uint32), ("Reserved", ctypes.c_uint32), ("BootTimeBias", ctypes.c_uint64),
                    ("SleepTimeBias", ctypes.c_uint64)]
    tod, n = _TOD(), ctypes.c_uint32(0)
    nt = ctypes.WinDLL("ntdll")                                             # type: ignore[attr-defined]
    nt.NtQuerySystemInformation.restype = ctypes.c_int32
    nt.NtQuerySystemInformation.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32,
                                            ctypes.POINTER(ctypes.c_uint32)]
    if nt.NtQuerySystemInformation(3, ctypes.byref(tod), ctypes.sizeof(tod), ctypes.byref(n)) != 0 or not tod.BootTime:
        return None
    ident = f"windows-boot-time:{tod.BootTime // 10_000_000}"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager"
                                                       r"\Memory Management\PrefetchParameters") as k:
            ident += f";boot-id:{int(winreg.QueryValueEx(k, 'BootId')[0])}"
    except (OSError, ValueError):
        pass
    return ident


def boot_id() -> str | None:
    """Identity of the current boot (guard gap G-1), or None when it cannot be determined (callers fail closed)."""
    try:
        if sys.platform.startswith("linux"):
            v = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
            return f"linux-boot-id:{v}" if v else None
        if sys.platform == "darwin":
            v = subprocess.run(["sysctl", "-n", "kern.bootsessionuuid"], capture_output=True, text=True,
                               timeout=10).stdout.strip()
            if v:
                return f"darwin-boot-session:{v}"
            import re
            m = re.search(r"sec = (\d+), usec = (\d+)", subprocess.run(["sysctl", "-n", "kern.boottime"],
                                                                         capture_output=True, text=True,
                                                                         timeout=10).stdout)
            return f"darwin-boot-time:{m.group(1)}.{m.group(2)}" if m else None
        if os.name == "nt":
            return _windows_boot_identity()
    except Exception:                                                       # noqa: BLE001 - fail closed
        return None
    return None


def permit(note: str = "", check: Callable[[], "Status"] | None = None) -> tuple[bool, str]:
    """Owner's permission to resume local computing, bound to the current boot (G-1). Refused while production mode
    is active, and refused when the boot identity cannot be determined (fail closed)."""
    st = (check or status)()
    if st.active:
        return False, "production mode is active: " + "; ".join(st.reasons)
    bid = boot_id()
    if bid is None:
        return False, "the boot identity of this machine cannot be determined: local computing stays refused (G-1)"
    _event("permitted", note=note, boot_id=bid)
    st2 = _load_state()
    st2["permitted_boot_id"] = bid
    _save_state(st2)
    return True, "local computing permitted until the next restart, stop or mode change"


def permission() -> tuple[bool, str]:
    """Permitted iff a permission exists, is later than the last entry, leave and stop, was given in THIS boot
    (G-1), and the boot identity can be verified now. Anything unverifiable is not permitted (fail closed)."""
    st = _load_state()
    p = st.get("permitted_at")
    if p is None:
        return False, "no permission recorded on this machine: run `production_guard.py permit`"
    later = {k: st[k] for k in ("entered_at", "left_at", "stopped_at") if k in st and st[k] >= p}
    if later:
        return False, f"permission predates {', '.join(sorted(k[:-3] for k in later))}: run `production_guard.py permit`"
    granted = st.get("permitted_boot_id")
    if not granted:
        return False, "the permission is not bound to a boot (recorded before G-1): run `production_guard.py permit`"
    now = boot_id()
    if now is None:
        return False, "the boot identity cannot be verified now (fail closed): run `production_guard.py permit`"
    if now != granted:
        return False, "the machine has restarted since the permission: run `production_guard.py permit`"
    return True, f"permitted at {st.get('permitted_utc')} (this boot)"


_ENV_KEEP = ("OMP_", "OPENBLAS_", "MKL_", "VECLIB_", "NUMEXPR_", "DSPLAB_", "PYTHONPATH")


def queue_request(cmd: list[str], cwd: str | None, status_: str, reason: str) -> str:
    """Preserve a refused or interrupted request (no secrets: only numerical-library and DSP-Lab variables)."""
    import uuid
    rid = uuid.uuid4().hex[:12]
    d = state_dir() / "queue"
    d.mkdir(parents=True, exist_ok=True)
    wd = cwd or os.getcwd()
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=wd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        commit = subprocess.CompletedProcess([], 1, "", "")
    rec = {"id": rid, "created_utc": _now(), "command": list(cmd), "cwd": wd,
           "git_commit": commit.stdout.strip() if commit.returncode == 0 else None,
           "env": {k: v for k, v in os.environ.items() if k.startswith(_ENV_KEEP)},
           "status": status_, "reason": reason, "history": [{"utc": _now(), "status": status_, "reason": reason}]}
    (d / f"{rid}.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return rid


def list_queue() -> list[dict[str, Any]]:
    d = state_dir() / "queue"
    if not d.is_dir():
        return []
    return sorted((json.loads(f.read_text(encoding="utf-8")) for f in d.glob("*.json")),
                  key=lambda r: r["created_utc"])


def _update_request(rid: str, status_: str, reason: str) -> None:
    f = state_dir() / "queue" / f"{rid}.json"
    rec = json.loads(f.read_text(encoding="utf-8"))
    rec["status"] = status_
    rec["reason"] = reason
    rec["history"].append({"utc": _now(), "status": status_, "reason": reason})
    f.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


def drop(rid: str) -> bool:
    f = state_dir() / "queue" / f"{rid}.json"
    if f.exists():
        f.unlink()
        return True
    return False


def protected_roots() -> list[Path]:
    """Audio applications, plug-ins, drivers and system locations that DSP-Lab never writes to."""
    h = Path.home()
    if sys.platform == "darwin":
        roots = ["/Library/Audio", str(h / "Library/Audio"), "/Library/Application Support/Avid/Audio",
                 "/Library/Application Support/Ableton", str(h / "Library/Application Support/Ableton"),
                 str(h / "Music/Ableton"), "/Applications", "/System", "/Library/Extensions",
                 "/Library/DriverExtensions", "/Library/Preferences/Audio"]
    elif os.name == "nt":
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pfx = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        cf = os.environ.get("CommonProgramFiles", pf + r"\Common Files")
        app = os.environ.get("APPDATA", str(h / "AppData/Roaming"))
        win = os.environ.get("SystemRoot", r"C:\Windows")
        roots = [cf + r"\VST3", cf + r"\Avid", pf + r"\VSTPlugins", pf + r"\Steinberg", pfx + r"\VSTPlugins",
                 pf + r"\Ableton", app + r"\Ableton", str(h / "Documents/Ableton"), win]
    else:
        roots = [str(h / ".vst"), str(h / ".vst3"), str(h / ".lv2"), "/usr/lib/vst3", "/usr/lib/lv2", "/usr/lib/vst",
                 "/etc", "/boot", "/lib/modules"]
    return [Path(r) for r in roots]


def protected_hits(args: list[str], cwd: str | None = None) -> list[str]:
    """Arguments (or the value after '=') that resolve inside a protected location."""
    base = Path(cwd or os.getcwd())
    roots = [r.resolve() for r in protected_roots()]
    hits = []
    for a in args:
        for part in ([a] + ([a.split("=", 1)[1]] if a.startswith("-") and "=" in a else [])):
            if not part or part.startswith("-") or ("/" not in part and "\\" not in part):
                continue
            try:
                p = (base / part).resolve() if not Path(part).is_absolute() else Path(part).resolve()
            except (OSError, ValueError):
                continue
            if any(p == r or r in p.parents for r in roots):
                hits.append(part)
    return hits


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

def _kill_tree(p: subprocess.Popen, grace_s: float = STOP_GRACE_S, job: Any = None) -> None:
    """Safe stop: ask the whole process group to terminate, wait up to grace_s, then force (Windows with a job:
    TerminateJobObject, which ends every process of the tree, including any that left the process group)."""
    if os.name == "nt":
        if p.poll() is None:
            try:
                p.send_signal(signal.CTRL_BREAK_EVENT)
                p.wait(timeout=grace_s)
            except (subprocess.TimeoutExpired, OSError, ValueError):
                pass
        if job is not None:
            job.terminate(1)
            JC.wait_gone(job, grace_s)
        elif p.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        return
    if p.poll() is not None:
        return
    try:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.wait(timeout=grace_s)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _wait_interruptibly(p: subprocess.Popen, capture: bool) -> str | None:
    """Wait in short slices, so Ctrl+C and stop signals reach the guard while its workload runs (an untimed wait is
    not interruptible on Windows)."""
    while True:
        try:
            if capture:
                return p.communicate(timeout=0.5)[0]
            p.wait(timeout=0.5)
            return None
        except subprocess.TimeoutExpired:
            continue


def _raise_interrupt(signum, frame) -> None:                                # noqa: ARG001
    raise KeyboardInterrupt(f"signal {signum}")


def install_cancel_handlers() -> None:
    """SIGTERM and SIGHUP (POSIX) or SIGBREAK (Windows) to the guard cancel like Ctrl+C."""
    for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
        s = getattr(signal, name, None)
        if s is not None:
            try:
                signal.signal(s, _raise_interrupt)
            except (ValueError, OSError):           # not the main thread, or not supported here
                pass


def _defer_cancel() -> Callable[[], list[int]]:
    """Until the returned function is called, record (instead of raising) Ctrl+C and the cancel signals; the call
    restores the previous handlers and returns the signals received. Off the main thread nothing is deferred."""
    got: list[int] = []
    saved: dict[int, Any] = {}
    if threading.current_thread() is threading.main_thread():
        for name in ("SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK"):
            s = getattr(signal, name, None)
            if s is not None:
                try:
                    saved[s] = signal.signal(s, lambda signum, frame: got.append(signum))
                except (ValueError, OSError):
                    pass

    def restore() -> list[int]:
        for s, h in saved.items():
            signal.signal(s, h)
        return list(got)
    return restore


def default_limits(profile: str = "BENCH-LP") -> Any:
    """The guard's job limits: the profile's CPU cap; Windows additionally the memory budget as a hard job memory
    limit (POSIX: no job; the budget is reported, not enforced by the guard)."""
    _, cap = JC.parse_profile(profile)
    return JC.Limits(cpu_cap_percent=cap, max_memory_bytes=memory_budget_bytes() if os.name == "nt" else None)


def run_guarded(cmd: list[str], *, env: dict | None = None, cwd: str | None = None, poll_s: float = POLL_S,
                capture: bool = False, check: Callable[[], Status] = status, require_permission: bool = True,
                record: bool = True, grace_s: float = STOP_GRACE_S,
                request_id: str | None = None, limits: Any = None) -> tuple[int, Status | None, str]:
    """Run ``cmd`` at low priority under the guard. Returns (exit code, the Status that refused or stopped it or None,
    captured stdout). Exit codes: EX_PRODUCTION refused or stopped by production mode; EX_NOPERM no permission;
    EX_PROTECTED protected path; EX_CONFIG a requested resource ceiling cannot be applied (nothing started). With
    ``record`` a refused or stopped request is preserved in the queue and a stop revokes the permission. Windows:
    the workload runs in a job object with ``limits`` (default ``default_limits()``)."""
    limits = default_limits() if limits is None else limits
    def keep(status_: str, reason: str) -> None:
        if not record:
            return
        if request_id is None:
            queue_request(cmd, cwd, status_, reason)
        else:
            _update_request(request_id, status_, reason)

    hits = protected_hits(list(cmd), cwd)
    if hits:
        st = Status(active=False, reasons=[f"protected audio location named: {h}" for h in hits],
                    checked_utc=_now(), action="protected_path")
        if record:
            _event("refused_protected_path", command=list(cmd), paths=hits)
        return EX_PROTECTED, st, ""
    why_not = JC.refuse_on_posix(limits)
    if why_not:
        return EX_CONFIG, Status(active=False, reasons=[why_not], checked_utc=_now(), action="refused_ceiling"), ""
    st = check()
    if st.active:
        st.action = "refused"
        keep("refused", "; ".join(st.reasons))
        return EX_PRODUCTION, st, ""
    if require_permission:
        ok, why = permission()
        if not ok:
            st = Status(active=False, reasons=[why], checked_utc=_now(), action="awaiting_permission")
            keep("awaiting_permission", why)
            return EX_NOPERM, st, ""
    kw: dict = {"env": env, "cwd": cwd}
    if capture:
        kw["stdout"] = subprocess.PIPE
        kw["text"] = True
    job = None
    # F-V1-8 (RC2 review: cancellation during workload start): a cancel that arrives while the workload is being
    # started is deferred until the process is known, then handled like any other cancel, so the workload never
    # outlives the guard. Handlers, not the signal mask, so the workload does not inherit blocked signals.
    deferred = _defer_cancel()
    try:
        if os.name == "nt":
            try:
                p, job = JC.launch_in_job(list(cmd), limits, **kw)      # BELOW_NORMAL + new process group + job
            except JC.JobError as e:
                return EX_CONFIG, Status(active=False, reasons=[f"job object: {e}"], checked_utc=_now(),
                                         action="refused_ceiling"), ""
        else:
            kw["start_new_session"] = True
            p = subprocess.Popen(low_priority_prefix() + list(cmd), **kw)
    finally:
        pending = deferred()
    if pending:
        _kill_tree(p, grace_s, job)
        if job is not None:
            job.close()
        why = f"cancelled by the owner while the workload was starting (signal {pending[0]})"
        if record:
            _event("stopped", command=list(cmd), reasons=[why])
        keep("interrupted", why)
        return EX_CANCELLED, Status(active=False, reasons=[why], checked_utc=_now(), action="cancelled"), ""
    tripped: list[Status] = []
    done = threading.Event()

    def watch() -> None:
        while not done.wait(poll_s):
            s = check()
            if s.active:
                s.action = "stopped"
                tripped.append(s)
                _kill_tree(p, grace_s, job)
                return

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    try:
        out = _wait_interruptibly(p, capture)
    except KeyboardInterrupt:
        done.set()
        _kill_tree(p, grace_s, job)
        t.join(timeout=poll_s + 10)
        if job is not None:
            job.close()
        why = "cancelled by the owner (Ctrl+C or a stop signal to the guard)"
        if record:
            _event("stopped", command=list(cmd), reasons=[why])
        keep("interrupted", why)
        return EX_CANCELLED, Status(active=False, reasons=[why], checked_utc=_now(), action="cancelled"), ""
    p.wait()
    done.set()
    t.join(timeout=poll_s + 10)
    if job is not None:                       # cleanup: nothing of the tree may outlive the workload (kill on close)
        acct = job.accounting()
        if acct["active_processes"]:
            job.terminate(1)
            JC.wait_gone(job)
        if record and (acct["active_processes"] or job.limit_violations()):
            _event("job_cleanup", command=list(cmd), leftover_processes=acct["active_processes"],
                   limit_violations=job.limit_violations())
        job.close()
    if tripped:
        if record:
            _event("stopped", command=list(cmd), reasons=tripped[0].reasons)
        keep("interrupted", "; ".join(tripped[0].reasons))
        return EX_PRODUCTION, tripped[0], ""
    if request_id is not None and record:
        _update_request(request_id, "completed" if p.returncode == 0 else f"exited {p.returncode}", "")
    return p.returncode, None, out or ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    e = sub.add_parser("enter")
    e.add_argument("--reason", default="")
    sub.add_parser("leave")
    pm = sub.add_parser("permit")
    pm.add_argument("--note", default="")
    r = sub.add_parser("run")
    r.add_argument("--poll-s", type=float, default=POLL_S)
    r.add_argument("--profile", default="BENCH-LP",
                   help="resource profile: BENCH-LP (no CPU ceiling) or SAFE-n (hard CPU ceiling of n %% of all "
                        "logical processors, 5 <= n <= 100; Windows only, refused elsewhere)")
    r.add_argument("command", nargs=argparse.REMAINDER)
    sub.add_parser("queue")
    rq = sub.add_parser("requeue")
    rq.add_argument("id")
    dr = sub.add_parser("drop")
    dr.add_argument("id")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        st = status()
        ok, why = permission()
        rec = {**asdict(st), "permitted": ok, "permission": why, "boot_identity_available": boot_id() is not None,
               "max_workers": max_workers(), "memory_budget_bytes": memory_budget_bytes(),
               "cpu_ceiling": "Windows job object (run --profile SAFE-n)" if os.name == "nt" else JC.NOT_ENFORCEABLE,
               "queued_requests": len(list_queue())}
        print(json.dumps(rec, indent=1))
        return EX_PRODUCTION if st.active else (0 if ok else EX_NOPERM)
    if a.cmd == "enter":
        print(f"Music Production Mode ON (persistent): {enter(a.reason)}")
        return 0
    if a.cmd == "leave":
        leave()
        print("Music Production Mode flag removed. Local computing stays OFF until `permit`.")
        return 0
    if a.cmd == "permit":
        ok, why = permit(a.note)
        print(why, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else (EX_PRODUCTION if why.startswith("production mode") else EX_NOPERM)
    if a.cmd == "queue":
        print(json.dumps(list_queue(), indent=1))
        return 0
    if a.cmd == "drop":
        return 0 if drop(a.id) else 1
    if a.cmd == "requeue":
        recs = [q for q in list_queue() if q["id"] == a.id]
        if not recs:
            print(f"no queued request {a.id}", file=sys.stderr)
            return 1
        cmd, cwd = recs[0]["command"], recs[0]["cwd"]
        install_cancel_handlers()
        code, st, _ = run_guarded(cmd, cwd=cwd, request_id=a.id)
    else:
        cmd = a.command[1:] if a.command[:1] == ["--"] else a.command
        if not cmd:
            ap.error("run needs a command after --")
        try:
            limits = default_limits(a.profile)
        except ValueError as e:
            print(f"DSP-Lab guard: {e}; nothing started", file=sys.stderr)
            return EX_CONFIG
        install_cancel_handlers()
        code, st, _ = run_guarded(cmd, limits=limits)
    if st is not None and st.action == "refused_ceiling":
        print("DSP-Lab guard: refused, nothing started: " + "; ".join(st.reasons), file=sys.stderr)
    elif st is not None:
        print(f"DSP-Lab guard: workload {st.action}; nothing from it is kept; the request is preserved in the queue. "
              + "; ".join(st.reasons), file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
