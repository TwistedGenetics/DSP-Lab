"""M2.5 scaling package safeguards (round 16 CP2 direction s5, R-I9; docs/M2_5_SCALING_PACKAGE_R16.md): SCL-01..05.

A stand-in harness (tests/fixtures/m2_5/fake_scaling_harness.py) starts worker processes that only sleep or hold
memory; nothing is computed and no random number is drawn. Each test checks that the package stops the harness and
every worker (no survivor, zombies counted as dead) and reports the stop. On Windows CI these tests execute the
package's Windows paths (PowerShell CIM listing, CTRL_BREAK_EVENT, taskkill). The owner's guard state is redirected
to a temporary HOME. Quantities: exit codes, abort reasons, process liveness. Tolerance: none. PASS iff every
assertion holds.
"""
from __future__ import annotations

import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FAKE = REPO / "tests" / "fixtures" / "m2_5" / "fake_scaling_harness.py"
WINDOWS = os.name == "nt"


def _load():
    spec = importlib.util.spec_from_file_location("m2_5_scaling_package", REPO / "scripts/m2_5/scaling_package.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


SP = _load()


class _St:
    def __init__(self, active: bool):
        self.active, self.reasons = active, (["test: production mode"] if active else [])


def alive(pid: int) -> bool:
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True,
                             text=True).stdout
        return f'"{pid}"' in out
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(out) and not out.startswith("Z")


def _pids(d: Path) -> list[int]:
    return [int(p.read_text()) for p in d.glob("*.pid") if p.read_text().strip()]


def _wait_for(pred, timeout: float = 60.0) -> bool:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if pred():
            return True
        time.sleep(0.2)
    return False


@pytest.fixture
def fake(tmp_path, monkeypatch):
    monkeypatch.setattr(SP, "HARNESS", FAKE)
    monkeypatch.setattr(SP, "STOP_GRACE_S", 5.0)
    monkeypatch.setitem(SP._STATE, "abort", None)
    monkeypatch.setitem(SP._STATE, "proc", None)
    pid_dir = tmp_path / "pids"
    monkeypatch.setenv("FAKE_PID_DIR", str(pid_dir))
    yield pid_dir
    for p in _pids(pid_dir):                       # belt and braces: never leave a test process behind
        if alive(p):
            if WINDOWS:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p)], capture_output=True)
            else:
                os.kill(p, signal.SIGKILL)


def _all_dead(pid_dir: Path, n_expected: int) -> None:
    pids = _pids(pid_dir)
    assert len(pids) == n_expected, pids
    assert _wait_for(lambda: not any(alive(p) for p in pids), 15.0), [p for p in pids if alive(p)]


def test_scl_01_memory_limit_stops_the_whole_tree(fake, tmp_path, monkeypatch):
    """SCL-01. Two workers each holding 120 MiB against a 100 MiB limit: PASS iff the run is stopped with
    MEMORY_LIMIT, no record is produced, and the harness and both workers are dead."""
    monkeypatch.setenv("FAKE_ALLOC_MB", "120")
    r = SP.run_harness(["--jobs", "2"], tmp_path / "out", tmp_path / "ck", total_units=100,
                       max_memory_bytes=100 * 2**20, guard_status=lambda: _St(False))
    assert r["aborted"] and r["aborted"].startswith("MEMORY_LIMIT") and r["record_sha256"] is None
    _all_dead(fake, 3)


def test_scl_01b_every_started_process_is_recorded_before_a_memory_stop(fake, tmp_path, monkeypatch):
    """SCL-01b (F-R17-2). The stand-in's workers allocate, then wait 10 s before writing their own PID. PASS iff, with
    the harness recording each worker's PID when it starts it (the fix), all three processes are recorded and dead
    after the MEMORY_LIMIT stop; and, with the old order restored (worker-only PID files), fewer than three are
    recorded, i.e. the race CI 48793301214 hit is real and the fix is what removes it."""
    monkeypatch.setenv("FAKE_ALLOC_MB", "120")
    monkeypatch.setenv("FAKE_WORKER_PID_DELAY_S", "10")
    r = SP.run_harness(["--jobs", "2"], tmp_path / "out", tmp_path / "ck", total_units=100,
                       max_memory_bytes=100 * 2**20, guard_status=lambda: _St(False))
    assert r["aborted"] and r["aborted"].startswith("MEMORY_LIMIT")
    _all_dead(fake, 3)
    legacy = tmp_path / "legacy_pids"
    monkeypatch.setitem(SP._STATE, "abort", None)                # a fresh package state for the second run
    monkeypatch.setitem(SP._STATE, "proc", None)
    monkeypatch.setenv("FAKE_PID_DIR", str(legacy))
    monkeypatch.setenv("FAKE_PID_FROM_WORKER_ONLY", "1")
    r = SP.run_harness(["--jobs", "2"], tmp_path / "out2", tmp_path / "ck2", total_units=100,
                       max_memory_bytes=100 * 2**20, guard_status=lambda: _St(False))
    assert r["aborted"] and r["aborted"].startswith("MEMORY_LIMIT")
    pids = _pids(legacy)
    assert len(pids) < 3, pids
    assert _wait_for(lambda: not any(alive(p) for p in pids), 15.0)


def test_scl_02_production_mode_during_a_run_stops_it(fake, tmp_path, monkeypatch):
    """SCL-02. Production mode becomes active while the harness runs (the package's own watchdog, independent of the
    guard around it): PASS iff the run is stopped with PRODUCTION_MODE and every process of its tree is dead."""
    monkeypatch.setattr(SP, "WATCH_EVERY", 1)
    calls = {"n": 0}

    def mode():
        calls["n"] += 1
        return _St(calls["n"] >= 3)

    r = SP.run_harness(["--jobs", "2"], tmp_path / "out", tmp_path / "ck", total_units=100,
                       max_memory_bytes=None, guard_status=mode)
    assert r["aborted"] and r["aborted"].startswith("PRODUCTION_MODE") and r["record_sha256"] is None
    _all_dead(fake, 3)


def test_scl_03_a_completed_run_leaves_nothing_behind(fake, tmp_path, monkeypatch):
    """SCL-03. The stand-in finishes by itself after 1.5 s: PASS iff exit 0, a record hash, no abort and no leftover
    process."""
    monkeypatch.setenv("FAKE_FINISH_S", "1.5")
    r = SP.run_harness(["--jobs", "2"], tmp_path / "out", tmp_path / "ck", total_units=100,
                       max_memory_bytes=None, guard_status=lambda: _St(False))
    assert r["exit_code"] == 0 and r["record_sha256"] and r["aborted"] is None
    assert r["leftover_processes_killed"] == []
    _all_dead(fake, 3)


def test_scl_04_preflight_refuses_unsafe_starts(tmp_path, monkeypatch):
    """SCL-04. PASS iff the preflight fails, each on its own check: production mode active; no owner permission;
    more workers than logical CPUs; a scratch directory inside the repository, in a cloud-sync folder or not empty; a
    memory limit above the guard's budget; an estimate above the limit. And main() refuses (exit 2) without starting
    anything when no permission is recorded."""
    ok = (lambda: _St(False)), (lambda: (True, "test"))
    budget = SP.GUARD.memory_budget_bytes() / SP.GIB

    def failed(scratch=tmp_path / "s", workers=(1,), limit=budget, st=ok[0], perm=ok[1]):
        c = SP.preflight(Path(scratch), list(workers), limit, guard_status=st, guard_permission=perm)
        return {k for k, v in c.items() if not v["ok"]}

    base = failed()
    assert failed(st=lambda: _St(True)) - base == {"production_mode_clear"}
    assert failed(perm=lambda: (False, "no")) - base == {"owner_permission"}
    assert "logical_cpus" in failed(workers=(1, (os.cpu_count() or 1) + 1)) - base
    assert failed(scratch=REPO / "scratch-x") - base == {"scratch_outside_repository"}
    assert failed(scratch=tmp_path / "OneDrive" / "s") - base == {"scratch_not_cloud_synced"}
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "x").write_text("x")
    assert failed(scratch=tmp_path / "full") - base == {"scratch_empty"}
    assert "memory_limit_within_budget" in failed(limit=budget * 2 + 1) - base
    assert failed(limit=0.5) - base >= {"estimate_within_limit"}
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    assert SP.main(["--scratch", str(tmp_path / "never"), "--workers", "1"]) == SP.EXIT_REFUSED
    assert not (tmp_path / "never").exists()


def test_scl_05_cancelling_the_package_stops_its_harness(fake, tmp_path):
    """SCL-05. The package runs in its own process with the stand-in harness (one worker) and is then stopped the
    way the guard stops it (POSIX SIGTERM to the package; Windows CTRL_BREAK_EVENT to its process group): PASS iff
    the package exits 3 (ABORTED), its partial result says SIGNAL and is not a pass, and the harness and the worker
    are dead."""
    home = tmp_path / "home"
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), FAKE_PID_DIR=str(fake))
    guard = REPO / "scripts" / "local" / "production_guard.py"
    assert subprocess.run([sys.executable, str(guard), "permit", "--note", "SCL-05"], env=env,
                          capture_output=True).returncode == 0
    code = ("import importlib.util, sys; from pathlib import Path\n"
            f"spec = importlib.util.spec_from_file_location('sp', r'{REPO / 'scripts/m2_5/scaling_package.py'}')\n"
            "sp = importlib.util.module_from_spec(spec); sys.modules['sp'] = sp; spec.loader.exec_module(sp)\n"
            f"sp.HARNESS = Path(r'{FAKE}'); sp.STOP_GRACE_S = 5.0\n"
            f"sys.exit(sp.main(['--scratch', r'{tmp_path / 'scratch'}', '--workers', '1']))\n")
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WINDOWS else {}
    pkg = subprocess.Popen([sys.executable, "-c", code], env=env, cwd=REPO, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, **kw)
    try:
        assert _wait_for(lambda: len(_pids(fake)) >= 2 or pkg.poll() is not None, 90.0), "the harness never started"
        if pkg.poll() is not None:
            o, e = pkg.communicate()
            pytest.fail(f"the package ended before the stop (exit {pkg.returncode}): "
                        f"{[ln for ln in o.splitlines() if ln.startswith('preflight FAIL')]} {e[-400:]}")
        time.sleep(1.0)
        pkg.send_signal(signal.CTRL_BREAK_EVENT if WINDOWS else signal.SIGTERM)
        out, err = pkg.communicate(timeout=90)
    finally:
        if pkg.poll() is None:
            pkg.kill()
    fails = [ln for ln in out.splitlines() if ln.startswith("preflight FAIL")]
    assert pkg.returncode == SP.EXIT_ABORTED, (pkg.returncode, fails, err[-600:])
    res = json.loads((tmp_path / "scratch" / "scaling_package_result.json").read_text(encoding="utf-8"))
    assert res["outcome"] == "ABORTED" and res["reason"].startswith("SIGNAL") and res["pass"] is False
    _all_dead(fake, 2)


def test_scl_06_macos_available_memory_from_vm_stat():
    """SCL-06. macOS has no SC_AVPHYS_PAGES (the cause of SCL-05's refusal on the macOS runner, binding run
    48667778828). PASS iff the vm_stat parser returns (free + inactive + speculative) x page size for a real-format
    sample, and None (so the preflight refuses) when a field or the page size is missing; on macOS the live value is
    a positive number."""
    sample = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
              "Pages free:                               10000.\n"
              "Pages active:                             50000.\n"
              "Pages inactive:                           20000.\n"
              "Pages speculative:                         3000.\n"
              "Pages wired down:                         40000.\n")
    assert SP.darwin_available_bytes(sample) == 16384 * 33000
    assert SP.darwin_available_bytes(sample.replace("Pages speculative", "Pages other")) is None
    assert SP.darwin_available_bytes(sample.replace("page size of 16384 bytes", "")) is None
    if sys.platform == "darwin":
        assert (SP._available_memory_bytes() or 0) > 0


def test_scl_08_linux_available_memory_is_memavailable_not_free_pages(monkeypatch):
    """SCL-08 (F-V1-11; D6 run 49271596935, SCL-05 on the Linux runner). Quantity: the preflight's available memory on
    Linux. PASS iff the /proc/meminfo parser returns MemAvailable x 1024 for a real-format sample, None when the field
    is missing or not in kB; and the Linux path reports MemAvailable, not free pages, when the page cache holds most
    of RAM (sample: MemFree 2 GiB, MemAvailable 12 GiB). Known-defect control: the free-pages value the preflight used
    before (SC_AVPHYS_PAGES, which is MemFree) would be 2 GiB and refuse a run that needs 2.9 GiB. Without
    MemAvailable the path falls back to free pages (conservative)."""
    sample = ("MemTotal:       16374420 kB\nMemFree:         2097152 kB\nMemAvailable:   12582912 kB\n"
              "Buffers:          123456 kB\nCached:         10000000 kB\n")
    assert SP.linux_available_bytes(sample) == 12582912 * 1024
    assert SP.linux_available_bytes(sample.replace("MemAvailable", "MemAvail")) is None
    assert SP.linux_available_bytes(sample.replace("12582912 kB", "12582912 MB")) is None
    monkeypatch.setattr(SP, "WINDOWS", False)
    monkeypatch.setattr(SP.sys, "platform", "linux")
    monkeypatch.setattr(SP.os, "sysconf", lambda name: {"SC_PAGE_SIZE": 4096, "SC_AVPHYS_PAGES": 2097152 // 4}[name],
                        raising=False)                                   # os.sysconf does not exist on Windows
    real_read_text = Path.read_text
    for meminfo, expected in ((sample, 12582912 * 1024), (sample.replace("MemAvailable", "MemAvail"), 2097152 * 1024)):
        monkeypatch.setattr(Path, "read_text", lambda self, *a, _m=meminfo, **k:
                            _m if self.as_posix() == "/proc/meminfo" else real_read_text(self, *a, **k))
        assert SP._available_memory_bytes() == expected
    assert 2097152 * 1024 < (SP.estimated_peak_gib(1) + 2.0) * SP.GIB <= 12582912 * 1024   # the D6 refusal, now passed


@pytest.mark.skipif(WINDOWS, reason="POSIX signal delivery; the Windows CTRL_BREAK path is deferred the same way and "
                                    "exercised at D6 by SCL-05")
def test_scl_07_a_stop_signal_while_the_harness_starts_still_stops_it(fake, tmp_path, monkeypatch):
    """SCL-07 (F-V1-8, RC2 review: cancellation during workload start). SIGTERM reaches the package just after the
    harness process was created and before the package registered it (reproduced before the fix: the handler found
    no process to stop, aborted, and the harness, in its own session, kept running). PASS iff the run aborts with
    SIGNAL and the harness ends within 15 s."""
    real, started = subprocess.Popen, []

    def popen(*a, **k):
        p = real(*a, **k)
        if str(FAKE) in " ".join(map(str, a[0] if a else k.get("args", []))):
            started.append(p)
            os.kill(os.getpid(), signal.SIGTERM)           # the guard's stop, at the worst moment
        return p
    saved = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    SP.install_signal_handlers()
    monkeypatch.setattr(SP.subprocess, "Popen", popen)
    try:
        with pytest.raises(SP.Abort, match="SIGNAL"):
            SP.run_harness(["--jobs", "1"], tmp_path / "out", tmp_path / "ck", total_units=10,
                           guard_status=lambda: _St(False))
    finally:
        monkeypatch.setattr(SP.subprocess, "Popen", real)
        for s, h in saved.items():
            signal.signal(s, h)
        for p in started:
            try:
                p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                p.kill()
                pytest.fail("the harness outlived the stopped package")
    assert started
