"""Music Production Mode guard (checkpoint 17 section 7; mandatory on the MacBook): LAB-MPM-001..007.

The guard is exercised on this platform with injected process lists and a temporary home directory; the macOS-only
parts (taskpolicy, performance-core count) are covered by the same code paths and must be confirmed on the Mac itself
(docs/governance/LOCAL_COMPUTE_ENVIRONMENT.md, section 8)."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


PG = _load("production_guard_t", "scripts/local/production_guard.py")
NONE = lambda: ["bash", "python3", "sshd"]  # noqa: E731


@pytest.fixture(autouse=True)
def clean_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    for v in PG.ENV_VARS + ("DSPLAB_PRODUCTION_MODE_FLAG", "DSPLAB_MEMORY_BUDGET_GIB"):
        monkeypatch.delenv(v, raising=False)
    return tmp_path


def _flag(home: Path) -> Path:
    f = home / ".config" / "twisted-genetics" / "music-production-mode"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("on\n", encoding="utf-8")
    return f


def test_each_signal_activates_the_guard(clean_home, monkeypatch):
    """LAB-MPM-001: clear with no signal; active with the flag file, an extra flag path, either variable, or a running
    music application (exact name, prefix, owner-added name)."""
    assert not PG.status(NONE).active
    f = _flag(clean_home)
    assert PG.status(NONE).active and str(f) in PG.status(NONE).reasons[0]
    f.unlink()
    extra = clean_home / "other-flag"
    extra.touch()
    monkeypatch.setenv("DSPLAB_PRODUCTION_MODE_FLAG", str(extra))
    assert PG.status(NONE).active
    monkeypatch.delenv("DSPLAB_PRODUCTION_MODE_FLAG")
    for v in PG.ENV_VARS:
        monkeypatch.setenv(v, "yes")
        assert PG.status(NONE).active
        monkeypatch.delenv(v)
    for app in ("Live", "Logic Pro X", "Bitwig Studio 5", "REAPER", "Ableton Live 12 Suite", "MPC"):
        assert PG.status(lambda a=app: ["bash", a]).active, app
    assert not PG.status(lambda: ["Livestream-helper-not", "mpcd"]).active
    (clean_home / ".config" / "twisted-genetics" / "production-apps.txt").write_text("# mine\nMyDAW\n", "utf-8")
    assert PG.status(lambda: ["MyDAW"]).active


def test_fail_safe_and_no_disable_switch(clean_home, monkeypatch):
    """LAB-MPM-002: a process list that cannot be read counts as production mode; a variable set to 0 does not clear
    a flag file or a running application, and the command line offers no disabling option."""
    def broken():
        raise OSError("ps unavailable")
    st = PG.status(broken)
    assert st.active and "could not be listed" in st.reasons[0]
    _flag(clean_home)
    for v in PG.ENV_VARS:
        monkeypatch.setenv(v, "0")
    assert PG.status(NONE).active
    assert PG.status(lambda: ["Live"]).active
    help_text = subprocess.run([sys.executable, str(ROOT / "scripts" / "local" / "production_guard.py"), "run", "-h"],
                               capture_output=True, text=True).stdout.lower()
    assert "disable" not in help_text and "force" not in help_text and "override" not in help_text


def test_real_process_listing_works_here():
    """LAB-MPM-003: the platform's own process listing (ps / tasklist) runs and returns names on this platform, so
    the fail-safe does not fire spuriously on CI runners."""
    names = PG.list_processes()
    assert names and all(isinstance(n, str) for n in names)


def test_refused_workload_never_starts(clean_home, tmp_path):
    """LAB-MPM-004: with production mode active the workload is refused (exit 75) and never runs."""
    _flag(clean_home)
    marker = tmp_path / "ran"
    code, st, _ = PG.run_guarded([sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"],
                                 check=lambda: PG.status(NONE))
    assert code == PG.EX_PRODUCTION and st.action == "refused" and not marker.exists()


def test_running_workload_is_stopped_with_its_children(clean_home, tmp_path):
    """LAB-MPM-005: production mode switched on during a run stops the workload and the processes it started within
    a polling interval or two; the exit code is 75 and nothing is returned."""
    pidfile = tmp_path / "child.pid"
    script = (f"import subprocess, sys, time; c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
              f" open({str(pidfile)!r}, 'w').write(str(c.pid)); print('started', flush=True); time.sleep(60)")
    t0 = time.monotonic()
    import threading
    threading.Timer(1.5, lambda: _flag(clean_home)).start()
    code, st, out = PG.run_guarded([sys.executable, "-c", script], poll_s=0.3, capture=True,
                                   check=lambda: PG.status(NONE))
    assert code == PG.EX_PRODUCTION and st.action == "stopped" and out == ""
    assert time.monotonic() - t0 < 20
    pid = int(pidfile.read_text())
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and _alive(pid):
        time.sleep(0.2)
    assert not _alive(pid), "grandchild survived"


def _alive(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/fi", f"PID eq {pid}", "/fo", "csv", "/nh"], capture_output=True,
                             text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # a zombie awaiting reaping by its new parent is not running
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(stat) and not stat.startswith("Z")


def test_clear_workload_runs_at_low_priority_and_returns_its_code(clean_home):
    """LAB-MPM-006: a clear run returns the workload's own exit code and output; on POSIX it runs under nice 10. The
    niceness is read with getpriority: os.nice(0) returns 0 on macOS (BSD nice() semantics), CI run 46874452029."""
    code, st, out = PG.run_guarded([sys.executable, "-c", "import os, sys; print(os.getpriority(os.PRIO_PROCESS, 0) "
                                    "if hasattr(os, 'getpriority') else 'nt'); sys.exit(3)"],
                                   capture=True, check=lambda: PG.status(NONE))
    assert code == 3 and st is None
    if os.name != "nt":
        assert int(out.strip()) >= PG.NICE, f"niceness {out.strip()}; {_priority_diagnostics()}"


def _priority_diagnostics() -> str:
    """Niceness seen by a child under each launcher variant (reported in the failure message, so one CI run shows
    which part of the chain loses the setting)."""
    probe = [sys.executable, "-c", "import os; print(os.getpriority(os.PRIO_PROCESS, 0))"]
    tp = ["/usr/sbin/taskpolicy", "-c", "utility"] if Path("/usr/sbin/taskpolicy").exists() else []
    variants = {"nice -n 10": ["nice", "-n", "10"], "taskpolicy + nice": tp + ["nice", "-n", "10"],
                "launcher": [sys.executable, "-c", PG._LAUNCHER], "taskpolicy + launcher": tp + [sys.executable, "-c",
                                                                                                PG._LAUNCHER],
                "taskpolicy only": tp}
    out = {}
    for k, pre in variants.items():
        try:
            out[k] = subprocess.run(pre + probe, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception as e:  # diagnostics only
            out[k] = f"{type(e).__name__}: {e}"
    return f"platform {sys.platform}; " + "; ".join(f"{k}: {v}" for k, v in out.items())


def test_resource_limits_and_benchmark_refusal(clean_home, monkeypatch, tmp_path):
    """LAB-MPM-007: the memory budget is at most half of physical memory and the variable only lowers it; the worker
    cap is within the logical CPUs; the scaling benchmark is refused (exit 75, no output) in production mode."""
    phys = PG.physical_memory_bytes()
    assert phys and PG.memory_budget_bytes() == phys // 2
    monkeypatch.setenv("DSPLAB_MEMORY_BUDGET_GIB", "1")
    assert PG.memory_budget_bytes() == min(phys // 2, 2**30)
    monkeypatch.setenv("DSPLAB_MEMORY_BUDGET_GIB", str(10 * phys / 2**30))
    assert PG.memory_budget_bytes() == phys // 2
    assert 1 <= PG.max_workers() <= (os.cpu_count() or 1)
    monkeypatch.setenv("DSPLAB_MUSIC_PRODUCTION_MODE", "1")
    bench = _load("benchmark_scaling_t", "scripts/review/benchmark_scaling.py")
    out = tmp_path / "b.json"
    assert bench.main(["--archive", str(tmp_path), "--workers", "1", "--out", str(out)]) == PG.EX_PRODUCTION
    assert not out.exists()
