"""Music Production Mode guard (checkpoint 17 section 7, checkpoint 18 section 8; mandatory on the MacBook):
LAB-MPM-001..013.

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
    assert PG.permit(check=lambda: PG.status(NONE))[0]
    t0 = time.monotonic()
    import threading
    threading.Timer(1.5, lambda: _flag(clean_home)).start()
    code, st, out = PG.run_guarded([sys.executable, "-c", script], poll_s=0.3, capture=True,
                                   check=lambda: PG.status(NONE), grace_s=2.0)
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
    assert PG.permit(check=lambda: PG.status(NONE))[0]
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


def test_persistent_mode_and_manual_permission_lifecycle(clean_home):
    """LAB-MPM-008: no permission on a fresh machine; permit grants it; `enter` creates a flag that persists (a new
    load of the module, as after a restart, still sees it) and revokes the permission; `leave` removes the flag but
    does NOT restore the permission; only a new `permit` does."""
    clear = lambda: PG.status(NONE)  # noqa: E731
    assert not PG.permission()[0]
    assert PG.permit(check=clear)[0] and PG.permission()[0]
    f = PG.enter("session")
    assert f.exists() and not PG.permission()[0]
    PG2 = _load("production_guard_restart", "scripts/local/production_guard.py")
    assert PG2.status(NONE).active and not PG2.permission()[0]
    assert PG.leave() and not f.exists()
    assert not PG.permission()[0]
    assert PG.permit(check=clear)[0] and PG.permission()[0]


def test_permission_refused_while_production_mode_is_active(clean_home):
    """LAB-MPM-009: `permit` is refused while the flag exists or a music application runs."""
    _flag(clean_home)
    ok, why = PG.permit(check=lambda: PG.status(NONE))
    assert not ok and "flag file" in why
    (clean_home / ".config" / "twisted-genetics" / "music-production-mode").unlink()
    ok, why = PG.permit(check=lambda: PG.status(lambda: ["Live"]))
    assert not ok and "Live" in why


def test_stop_revokes_permission_and_request_is_requeued(clean_home, tmp_path):
    """LAB-MPM-010: a workload stopped by production mode is preserved in the queue as interrupted with its command
    and directory, the stop revokes the permission, and after leave + permit the request is requeued and completes."""
    clear = lambda: PG.status(NONE)  # noqa: E731
    assert PG.permit(check=clear)[0]
    marker = tmp_path / "done"
    cmd = [sys.executable, "-c", f"import time, pathlib; time.sleep(3); pathlib.Path({str(marker)!r}).touch()"]
    import threading
    threading.Timer(0.8, lambda: PG.enter("test")).start()
    code, st, _ = PG.run_guarded(cmd, cwd=str(tmp_path), poll_s=0.2, check=clear, grace_s=1.0)
    assert code == PG.EX_PRODUCTION and st.action == "stopped" and not marker.exists()
    q = PG.list_queue()
    assert len(q) == 1 and q[0]["status"] == "interrupted" and q[0]["command"] == cmd and q[0]["cwd"] == str(tmp_path)
    assert not PG.permission()[0]
    code, st, _ = PG.run_guarded(cmd, cwd=str(tmp_path), check=clear, request_id=q[0]["id"])
    assert code == PG.EX_PRODUCTION                    # still in production mode: refused, still queued
    PG.leave()
    code, st, _ = PG.run_guarded(cmd, cwd=str(tmp_path), check=clear, request_id=q[0]["id"])
    assert code == PG.EX_NOPERM and st.action == "awaiting_permission"   # leave alone does not resume
    assert PG.permit(check=clear)[0]
    code, st, _ = PG.run_guarded(cmd, cwd=str(tmp_path), check=clear, request_id=q[0]["id"])
    assert code == 0 and marker.exists()
    rec = PG.list_queue()[0]
    assert rec["status"] == "completed" and [h["status"] for h in rec["history"]] == [
        "interrupted", "refused", "awaiting_permission", "completed"]
    assert PG.drop(rec["id"]) and PG.list_queue() == []


def test_unpermitted_request_is_refused_and_kept(clean_home, tmp_path):
    """LAB-MPM-011: without permission the workload never starts (exit 77) and the request is kept in the queue."""
    marker = tmp_path / "ran"
    code, st, _ = PG.run_guarded([sys.executable, "-c", f"open({str(marker)!r}, 'w').close()"],
                                 check=lambda: PG.status(NONE))
    assert code == PG.EX_NOPERM and not marker.exists()
    assert [q["status"] for q in PG.list_queue()] == ["awaiting_permission"]


def test_protected_audio_locations_are_refused(clean_home, tmp_path):
    """LAB-MPM-012: a command naming a path inside a protected audio, plug-in or driver location is refused before
    anything runs (exit 73), even with permission; so is a benchmark whose output is there."""
    assert PG.permit(check=lambda: PG.status(NONE))[0]
    target = PG.protected_roots()[0] / "Plug-Ins" / "dsp-lab-test.out"
    code, st, _ = PG.run_guarded([sys.executable, "-c", "pass", f"--out={target}"], check=lambda: PG.status(NONE))
    assert code == PG.EX_PROTECTED and st.action == "protected_path"
    code, st, _ = PG.run_guarded([sys.executable, "-c", "pass", str(target)], check=lambda: PG.status(NONE))
    assert code == PG.EX_PROTECTED
    assert PG.protected_hits([str(tmp_path / "ok.json")]) == []
    bench = _load("benchmark_scaling_p", "scripts/review/benchmark_scaling.py")
    assert bench.main(["--archive", str(tmp_path), "--workers", "1", "--out", str(target)]) == PG.EX_PROTECTED


def test_no_background_processes_or_threads_remain(clean_home):
    """LAB-MPM-013: the guard is a wrapper only: after a run no watchdog thread is left, and nothing is written
    outside its own state directory."""
    import threading
    assert PG.permit(check=lambda: PG.status(NONE))[0]
    before = threading.active_count()
    code, _, _ = PG.run_guarded([sys.executable, "-c", "pass"], check=lambda: PG.status(NONE), poll_s=0.1)
    assert code == 0 and threading.active_count() == before
    written = {p.relative_to(clean_home).parts[:3] for p in clean_home.rglob("*") if p.is_file()}
    assert written <= {(".config", "twisted-genetics", "dsp-lab")}



@pytest.mark.parametrize("how", ["interrupt", "terminate"])
def test_cancelling_the_guard_stops_its_workload_first(clean_home, tmp_path, how):
    """LAB-MPM-014 (round 16 CP2 s5): the guard running a workload is cancelled by the owner (POSIX: SIGINT as from
    Ctrl+C, or SIGTERM; Windows: CTRL_BREAK_EVENT to the guard's own process group). PASS iff the guard exits 130,
    the workload and the process it started are dead (the workload never outlives its guard), the request is kept
    in the queue as interrupted, and the permission is revoked (status 77)."""
    guard = ROOT / "scripts" / "local" / "production_guard.py"
    env = dict(os.environ)
    assert subprocess.run([sys.executable, str(guard), "permit"], env=env, capture_output=True).returncode == 0
    pids = tmp_path / "pids.txt"
    work = (f"import os, subprocess, sys, time; c = subprocess.Popen([sys.executable, '-c', 'import time; "
            f"time.sleep(120)']); open({str(pids)!r}, 'w').write(f'{{os.getpid()}} {{c.pid}}'); time.sleep(120)")
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {}
    g = subprocess.Popen([sys.executable, str(guard), "run", "--poll-s", "0.5", "--", sys.executable, "-c", work],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **kw)
    try:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and not (pids.exists() and len(pids.read_text().split()) == 2):
            time.sleep(0.2)
        assert pids.exists(), g.communicate(timeout=30)
        time.sleep(0.5)
        if os.name == "nt":
            g.send_signal(__import__("signal").CTRL_BREAK_EVENT)
        else:
            import signal as _s
            g.send_signal(_s.SIGINT if how == "interrupt" else _s.SIGTERM)
        out, err = g.communicate(timeout=60)
    finally:
        if g.poll() is None:
            g.kill()
    assert g.returncode == PG.EX_CANCELLED, (g.returncode, err[-600:])
    work_pid, child_pid = (int(x) for x in pids.read_text().split())
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and (_alive(work_pid) or _alive(child_pid)):
        time.sleep(0.2)
    assert not _alive(work_pid) and not _alive(child_pid), "the workload outlived its guard"
    assert any(q["status"] == "interrupted" for q in PG.list_queue())
    assert PG.permission()[0] is False


@pytest.mark.skipif(os.name == "nt", reason="POSIX signal delivery; the Windows path defers CTRL_BREAK the same way "
                                            "and is exercised at D6 by LAB-MPM-014")
def test_lab_mpm_016_a_cancel_while_the_workload_starts_still_stops_it(clean_home, monkeypatch):
    """LAB-MPM-016 (F-V1-8, RC2 review: cancellation during workload start). Ctrl+C reaches the guard just after the
    workload process was created and before the guard holds it (reproduced before the fix: the interrupt escaped
    and the workload, in its own session, kept running). PASS iff the guard returns EX_CANCELLED with action
    "cancelled", the workload ends within 15 s, and the request is kept as interrupted."""
    import signal as _s
    real, started = subprocess.Popen, []

    def popen(*a, **k):
        p = real(*a, **k)
        if "time.sleep(60)" in " ".join(map(str, a[0] if a else k.get("args", []))):   # the workload only
            started.append(p)
            os.kill(os.getpid(), _s.SIGINT)                # the owner's Ctrl+C, at the worst moment
        return p
    assert PG.permit(check=lambda: PG.status(NONE))[0]
    monkeypatch.setattr(PG.subprocess, "Popen", popen)
    try:
        code, st, _ = PG.run_guarded([sys.executable, "-c", "import time; time.sleep(60)"],
                                     check=lambda: PG.status(NONE), poll_s=0.1, grace_s=2.0)
    except KeyboardInterrupt:
        pytest.fail("the cancel escaped while the workload was starting")
    finally:
        monkeypatch.setattr(PG.subprocess, "Popen", real)
        for p in started:
            if p.poll() is None and not _wait_dead(p, 15.0):
                p.kill()
                pytest.fail("the workload outlived the cancelled guard")
    assert code == PG.EX_CANCELLED and st is not None and st.action == "cancelled", (code, st)
    assert any(q["status"] == "interrupted" for q in PG.list_queue())


def _wait_dead(p: subprocess.Popen, timeout: float) -> bool:
    try:
        p.wait(timeout=timeout)
        return True
    except subprocess.TimeoutExpired:
        return False
