"""M2.5 CPU resource ceiling (docs/M2_5_CPU_RESOURCE_CEILING_R17.md s6; V1.0 direction s5): CRL-T1..T8 and CRL-S1..S4.

CRL-T1..T6 exercise Windows job objects and run ONLY on Windows (a GitHub-hosted Windows runner: the diagnostic
workflow once approved, or the consolidated binding run, owner D6). Elsewhere they are reported as SKIPPED with the
reason "NOT RUN", never as passed (design s7 step 2). CRL-T7, CRL-S1..S4 run everywhere; CRL-T8 runs on POSIX only.
Each Windows check has a negative control where a job setting can be removed (T1 rate control, T3 breakaway, T4
kill-on-close, T6 memory limit): the same check without the setting must fail. T2 is itself T1's control; T5's
forced stop ends in TerminateJobObject, whose effect T4's control isolates; T7 and T8 are refusals whose control is
the accepted valid profile. The stand-in (tests/fixtures/m2_5/crl_standin.py) is pure Python, computes nothing and
draws no random number. Never run on the owner's machines.
"""
from __future__ import annotations

import ctypes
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
STANDIN = REPO / "tests" / "fixtures" / "m2_5" / "crl_standin.py"
FAKE = REPO / "tests" / "fixtures" / "m2_5" / "fake_scaling_harness.py"
JC_PATH = REPO / "scripts" / "local" / "job_control.py"
GUARD = REPO / "scripts" / "local" / "production_guard.py"
WINDOWS = os.name == "nt"
L = os.cpu_count() or 1
MB = 2**20
windows_only = pytest.mark.skipif(not WINDOWS, reason="NOT RUN: Windows job objects (CRL design s6); runs on a "
                                                       "GitHub-hosted Windows runner only")


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


JC = _load("dsp_lab_job_control", JC_PATH)
SP = _load("m2_5_scaling_package", REPO / "scripts" / "m2_5" / "scaling_package.py")


def _alive(pid: int) -> bool:
    if WINDOWS:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True,
                             text=True).stdout
        return f'"{pid}"' in out
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(st) and not st.startswith("Z")


def _wait_for(pred, timeout: float) -> bool:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if pred():
            return True
        time.sleep(0.1)
    return False


def _kill(pid: int) -> None:
    if WINDOWS:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _run_in_job(args: list[str], limits, timeout: float = 120.0):
    t0 = time.monotonic()
    p, job = JC.launch_in_job([sys.executable, str(STANDIN), *args], limits)
    try:
        rc = p.wait(timeout=timeout)
        wall = time.monotonic() - t0
        return rc, wall, job.accounting(), job.limit_violations()
    finally:
        job.terminate(1)
        job.close()


# ------------------------------------------------------------------ everywhere

def test_crl_s1_structure_layouts_match_windows_x64():
    """CRL-S1. The ctypes layouts are those of the Windows x64 headers (fixed-width types, so the check is valid on
    any 64-bit platform): basic limits 64 bytes, I/O counters 48, extended limits 144, CPU rate control 8, basic
    accounting 48, completion-port association 16; the breakaway flags are never part of the applied flags."""
    assert [ctypes.sizeof(c) for c in (JC.JOBOBJECT_BASIC_LIMIT_INFORMATION, JC.IO_COUNTERS,
                                       JC.JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
                                       JC.JOBOBJECT_CPU_RATE_CONTROL_INFORMATION,
                                       JC.JOBOBJECT_BASIC_ACCOUNTING_INFORMATION,
                                       JC.JOBOBJECT_ASSOCIATE_COMPLETION_PORT)] == [64, 48, 144, 8, 48, 16]
    assert JC.JOBOBJECT_EXTENDED_LIMIT_INFORMATION.JobMemoryLimit.offset == 120
    src = JC_PATH.read_text(encoding="utf-8")
    applied = src[src.index("def _limit"):src.index("def _associate_port")]
    assert "BREAKAWAY" not in applied.replace("# breakaway flags never set", "")


def test_crl_s2_trampoline_runs_nothing_before_the_release_line(tmp_path):
    """CRL-S2 (race-free attachment, every platform). PASS iff the trampoline has run nothing 1 s after it started;
    after exactly the release line it runs the command and returns its exit code (7); end of input without the line,
    or any other line, exits 2 and never runs the command."""
    def start(marker: Path):
        code = f"open(r'{marker}', 'w').close(); raise SystemExit(7)"
        return subprocess.Popen(JC.trampoline_argv([sys.executable, "-c", code]), stdin=subprocess.PIPE)
    m1, m2, m3 = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    p = start(m1)
    time.sleep(1.0)
    assert p.poll() is None and not m1.exists()
    p.stdin.write(JC.RELEASE_LINE)
    p.stdin.close()
    assert p.wait(timeout=60) == 7 and m1.exists()
    p2 = start(m2)
    p2.stdin.close()
    assert p2.wait(timeout=60) == JC.REFUSED_BY_TRAMPOLINE and not m2.exists()
    p3 = start(m3)
    p3.stdin.write(b"go now\n")
    p3.stdin.close()
    assert p3.wait(timeout=60) == JC.REFUSED_BY_TRAMPOLINE and not m3.exists()


def test_crl_s5_the_trampoline_verifies_its_own_job_and_avoids_the_venv_redirector(tmp_path, monkeypatch):
    """CRL-S5 (F-V1-7, RC2 review of the race-free attachment). PASS iff (a) a trampoline given a job name runs
    nothing after the release line when it cannot verify that it is in that job (here: not Windows): exit 2, the
    command never ran; (b) the job name is passed as the trampoline's last argument; (c) in a Windows venv the
    trampoline runs on the base interpreter (sys._base_executable), never on the venv's redirector python.exe, which
    starts the real interpreter as a child possibly before the job assignment; outside a venv, or off Windows,
    sys.executable."""
    marker = tmp_path / "ran"
    code = f"open(r'{marker}', 'w').close()"
    argv = JC.trampoline_argv([sys.executable, "-c", code], job_name="Local\\dsplab-job-test")
    assert argv[-1] == "Local\\dsplab-job-test" and argv[-2] == json.dumps([sys.executable, "-c", code])
    if not WINDOWS:
        p = subprocess.Popen(argv, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        _, err = p.communicate(JC.RELEASE_LINE, timeout=60)
        assert p.returncode == JC.REFUSED_BY_TRAMPOLINE and not marker.exists() and b"REFUSED" in err
    base = tmp_path / "base-python.exe"
    base.write_bytes(b"")
    monkeypatch.setattr(sys, "_base_executable", str(base), raising=False)
    monkeypatch.setattr(JC, "WINDOWS", True)
    assert JC.trampoline_python() == str(base) and JC.trampoline_argv(["x"])[0] == str(base)
    monkeypatch.setattr(sys, "_base_executable", sys.executable, raising=False)
    assert JC.trampoline_python() == sys.executable
    monkeypatch.setattr(sys, "_base_executable", str(base), raising=False)
    monkeypatch.setattr(JC, "WINDOWS", False)
    assert JC.trampoline_python() == sys.executable


@windows_only
def test_crl_t9_a_trampoline_outside_its_job_runs_nothing(tmp_path):
    """CRL-T9 (F-V1-7). A trampoline started outside the job it is told to check (the situation a venv redirector
    can create) is released: PASS iff it exits 2 and the command never ran. Positive control: the same command
    through launch_in_job runs (exit 0, marker written)."""
    marker = tmp_path / "ran"
    code = f"open(r'{marker}', 'w').close()"
    with JC.Job(JC.Limits()) as job:
        p = subprocess.Popen(JC.trampoline_argv([sys.executable, "-c", code], job_name=job.name),
                             stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        _, err = p.communicate(JC.RELEASE_LINE, timeout=60)
    assert p.returncode == JC.REFUSED_BY_TRAMPOLINE and not marker.exists() and b"not in its job" in err
    p, job = JC.launch_in_job([sys.executable, "-c", code], JC.Limits())
    try:
        assert p.wait(timeout=60) == 0 and marker.exists()
    finally:
        job.close()


def test_crl_s3_the_three_cpu_quantities_are_kept_apart():
    """CRL-S3 (design s2). 8 CPU-seconds in 10 s on 16 logical processors with 4 workers: system-relative 5 %,
    worker-relative 20 %; a 25 % cap is not bound; 4 CPU-seconds a second on 16 is 25 %, bound by a 25 % cap
    (>= cap - 2 points); no cap (POSIX) is never bound; degenerate inputs give None, never a number."""
    r = JC.cpu_shares(8.0, 10.0, 4, 16, 25)
    assert r == {"system_relative_cpu_percent": 5.0, "worker_relative_cpu_percent": 20.0, "cap_bound": False}
    assert JC.cpu_shares(40.0, 10.0, 16, 16, 25)["cap_bound"] is True
    assert JC.cpu_shares(40.0, 10.0, 16, 16, None)["cap_bound"] is False
    assert JC.cpu_shares(1.0, 0.0, 1, 16, 25)["cap_bound"] is None


def test_crl_s4_profiles():
    """CRL-S4. BENCH-LP is cap 100 (no rate control); SAFE-n is cap n for 5 <= n <= 100; anything else is refused."""
    assert JC.parse_profile("BENCH-LP") == ("BENCH-LP", 100)
    assert JC.parse_profile("SAFE-50") == ("SAFE-50", 50) and JC.parse_profile("SAFE-5") == ("SAFE-5", 5)
    for bad in ("SAFE-0", "SAFE-4", "SAFE-101", "SAFE-x", "SAFE--5", "bench-lp", "", "SAFE-50 "):
        with pytest.raises(ValueError):
            JC.parse_profile(bad)
    assert JC.DEFAULT_PROFILE == "SAFE-50"


class _St:
    active, reasons = False, []


def test_crl_t7_invalid_cap_or_unavailable_rate_control_is_refused_before_anything_starts(tmp_path, monkeypatch):
    """CRL-T7 (every platform). PASS iff the scaling package refuses (exit 2) a cap of 0, 101 or a malformed profile
    without creating its scratch directory, and the preflight fails on its own `resource_ceiling` check when the job
    (rate control) cannot be created."""
    for bad in ("SAFE-0", "SAFE-101", "SAFE-x"):
        scratch = tmp_path / f"never_{bad}"
        assert SP.main(["--scratch", str(scratch), "--workers", "1", "--profile", bad]) == SP.EXIT_REFUSED
        assert not scratch.exists()
    ok = dict(guard_status=lambda: _St(), guard_permission=lambda: (True, "test"))
    budget = SP.GUARD.memory_budget_bytes() / SP.GIB
    base = {k for k, v in SP.preflight(tmp_path / "s", [1], budget, **ok).items() if not v["ok"]}
    monkeypatch.setattr(SP.JC, "probe", lambda limits: (False, "SetInformationJobObject(CPU rate control) failed"))
    after = {k for k, v in SP.preflight(tmp_path / "s", [1], budget, **ok).items() if not v["ok"]}
    assert after - base == {"resource_ceiling"}


@pytest.mark.skipif(WINDOWS, reason="CRL-T8 is the POSIX refusal; Windows enforces the ceiling (CRL-T1)")
def test_crl_t8_posix_refuses_a_cpu_ceiling_and_says_so(tmp_path):
    """CRL-T8 (POSIX). PASS iff a SAFE-n profile fails the scaling package's preflight with "not enforceable on this
    platform", the guard refuses `run --profile SAFE-50` with exit 78 without starting the command, the default
    BENCH-LP records the ceiling as not enforceable, and BENCH-LP itself passes the check (the control)."""
    ok = dict(guard_status=lambda: _St(), guard_permission=lambda: (True, "test"))
    budget = SP.GUARD.memory_budget_bytes() / SP.GIB
    c = SP.preflight(tmp_path / "s", [1], budget, limits=JC.Limits(cpu_cap_percent=50), **ok)
    assert not c["resource_ceiling"]["ok"] and JC.NOT_ENFORCEABLE in c["resource_ceiling"]["detail"]
    c = SP.preflight(tmp_path / "s", [1], budget, limits=JC.Limits(cpu_cap_percent=100), **ok)
    assert c["resource_ceiling"]["ok"]
    assert JC.Limits().describe()["cpu_ceiling"] == JC.NOT_ENFORCEABLE
    home = tmp_path / "home"
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    assert subprocess.run([sys.executable, str(GUARD), "permit"], env=env, capture_output=True).returncode == 0
    marker = tmp_path / "ran"
    r = subprocess.run([sys.executable, str(GUARD), "run", "--profile", "SAFE-50", "--", sys.executable, "-c",
                        f"open(r'{marker}', 'w').close()"], env=env, capture_output=True, text=True)
    assert r.returncode == 78 and not marker.exists() and JC.NOT_ENFORCEABLE in r.stderr
    r = subprocess.run([sys.executable, str(GUARD), "run", "--", sys.executable, "-c",
                        f"open(r'{marker}', 'w').close()"], env=env, capture_output=True, text=True)
    assert r.returncode == 0 and marker.exists()


# ------------------------------------------------------------------ Windows (job objects)

@windows_only
def test_crl_t1_cap_25_binds_with_every_processor_busy():
    """CRL-T1. Cap 25 % with W = L busy processes for 10 s: PASS iff system-relative CPU <= 25 % + 3 points and the cap
    is recorded as bound. Negative control: the same workload with rate control removed (cap 100) exceeds 28 %."""
    rc, wall, acct, _ = _run_in_job(["busy", str(L), "10"], JC.Limits(cpu_cap_percent=25))
    r = JC.cpu_shares(acct["user_s"] + acct["kernel_s"], wall, L, L, 25)
    assert rc == 0 and r["system_relative_cpu_percent"] <= 28.0 and r["cap_bound"] is True, (r, acct)
    rc, wall, acct, _ = _run_in_job(["busy", str(L), "10"], JC.Limits(cpu_cap_percent=100))
    ctrl = JC.cpu_shares(acct["user_s"] + acct["kernel_s"], wall, L, L, 100)
    assert rc == 0 and ctrl["system_relative_cpu_percent"] > 28.0, ("negative control did not exceed", ctrl)


@windows_only
def test_crl_t2_cap_100_with_one_worker_is_not_bound():
    """CRL-T2. Cap 100 % (BENCH-LP) with W = 1 for 5 s: PASS iff the cap is not bound and the system-relative CPU is
    about 1/L of the machine (between 0.4/L and 1.2/L)."""
    rc, wall, acct, _ = _run_in_job(["busy", "1", "5"], JC.Limits(cpu_cap_percent=100))
    r = JC.cpu_shares(acct["user_s"] + acct["kernel_s"], wall, 1, L, 100)
    assert rc == 0 and r["cap_bound"] is False, r
    assert 40.0 / L <= r["system_relative_cpu_percent"] <= 120.0 / L, r


def _open_query(pid: int):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype, k.OpenProcess.argtypes = ctypes.c_void_p, [ctypes.c_uint32, ctypes.c_int32, ctypes.c_uint32]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k.OpenProcess(0x1000, 0, pid)                                     # PROCESS_QUERY_LIMITED_INFORMATION
    assert h, f"OpenProcess({pid}) failed: {ctypes.get_last_error()}"
    return k, h


def _tree(tmp_path: Path, limits, flags_extra: int = 0, monkeypatch=None, python: str | None = None) -> dict:
    """The stand-in's process tree in a job. ``python`` starts the stand-in: by default ``sys.executable`` (in a
    Windows venv, the venv redirector, which runs the base interpreter in its own job with silent breakaway nested
    inside ours: F-V1-14); ``JC.trampoline_python()`` gives the base interpreter, with no job but ours. Records whether
    the child and, if one started, the CREATE_BREAKAWAY_FROM_JOB process are in our job."""
    if flags_extra:
        monkeypatch.setattr(JC, "LIMIT_KILL_ON_JOB_CLOSE", JC.LIMIT_KILL_ON_JOB_CLOSE | flags_extra)
    pidfile = tmp_path / "tree.json"
    p, job = JC.launch_in_job([python or sys.executable, str(STANDIN), "tree", str(pidfile)], limits)
    try:
        assert _wait_for(lambda: pidfile.exists() and pidfile.stat().st_size > 0, 60.0), "stand-in never wrote"
        time.sleep(0.2)
        info = json.loads(pidfile.read_text(encoding="utf-8"))
        for key, pid_key in (("self_in_job", "self"), ("parent_in_job", "parent"), ("child_in_job", "child"),
                             ("breakaway_in_job", "breakaway_pid")):
            if info.get(pid_key):                # IsProcessInJob against OUR job handle, not "any job" (D6b review)
                try:
                    k, h = _open_query(info[pid_key])
                except AssertionError:           # the process is already gone (cannot be opened): not in our job
                    info[key] = None
                    continue
                try:
                    info[key] = job.contains(h)
                finally:
                    k.CloseHandle(h)
        return info
    finally:
        job.terminate(1)
        job.close()
        try:                                     # reap the launcher's Popen (D6: an unreaped Popen raised a
            p.wait(timeout=30)                   # ResourceWarning at teardown, F-V1-14)
        except subprocess.TimeoutExpired:
            pass


@windows_only
def test_crl_t3_a_grandchild_is_in_the_job_and_cannot_break_away(tmp_path, monkeypatch):
    """CRL-T3. The stand-in starts a grandchild normally and tries a second with CREATE_BREAKAWAY_FROM_JOB: PASS iff
    the grandchild is in the job (IsProcessInJob) and the breakaway is refused. Negative control: with BREAKAWAY_OK
    set on the job the breakaway is not refused (if an enclosing job of the runner itself forbids breakaway, the
    control is inconclusive and reported as skipped, never as passed)."""
    # The stand-in runs on the base interpreter, so the only job is ours (F-V1-14: through the venv redirector it ran
    # inside the redirector's own silent-breakaway job, and the breakaway was granted by that inner job; CRL-T3b)
    base = JC.trampoline_python()
    info = _tree(tmp_path, JC.Limits(), python=base)
    if info.get("breakaway_pid"):
        _kill(info["breakaway_pid"])
    assert info["child_in_job"] is True and info["breakaway"] == "refused", info
    (tmp_path / "ctrl").mkdir()
    ctrl = _tree(tmp_path / "ctrl", JC.Limits(), JC.LIMIT_BREAKAWAY_OK, monkeypatch, python=base)
    if ctrl.get("breakaway_pid"):
        _kill(ctrl["breakaway_pid"])
    if ctrl["breakaway"] == "refused":
        pytest.skip("negative control inconclusive: an enclosing job forbids breakaway (" +
                    ctrl.get("breakaway_error", "") + ")")
    assert ctrl["breakaway"] == "started", ctrl


@windows_only
def test_crl_t3b_through_the_venv_redirector_every_descendant_stays_in_the_job(tmp_path):
    """CRL-T3b (F-V1-14; D6 run 49271596935; D6b review). The production-like path: the stand-in is started with
    sys.executable, which in a Windows venv is the redirector; the redirector runs the base interpreter in its own job
    (kill on close, silent breakaway), nested inside ours. Quantities: IsProcessInJob against OUR job handle (the
    specific controlling job, not any job) for the stand-in, its parent (the redirector, when there is one), the
    ordinary grandchild and, if CREATE_BREAKAWAY_FROM_JOB was granted by the inner job, that process; then, after our
    job is terminated and closed (kill on close), whether any of them is still alive. PASS iff every one is in our
    job and none survives. An escaped or surviving descendant is a containment failure (release-blocking), never a
    skip; every process it started is reaped or killed before the test ends."""
    info = _tree(tmp_path, JC.Limits())
    pids = [info[k] for k in ("self", "parent", "child", "breakaway_pid") if info.get(k)]
    survivors = [] if _wait_for(lambda: not any(_alive(x) for x in pids), 10.0) else [x for x in pids if _alive(x)]
    for x in survivors:                          # cleanup first, then the verdict (never leave an escaped process)
        _kill(x)
    # the parent is the redirector (in a venv) or the trampoline: either way it must be in our job; a process that
    # could not be opened (None) is not evidence of containment
    assert all(info.get(k) is True for k in ("self_in_job", "parent_in_job", "child_in_job")), info
    assert info["breakaway"] == "refused" or info.get("breakaway_in_job") is True, info
    assert not survivors, {"survivors": survivors, **info}


LAUNCHER = ("import importlib.util, sys, time\n"
            "spec = importlib.util.spec_from_file_location('dsp_lab_job_control', sys.argv[1])\n"
            "jc = importlib.util.module_from_spec(spec); sys.modules['dsp_lab_job_control'] = jc\n"
            "spec.loader.exec_module(jc)\n"
            "if sys.argv[4] == 'no-kill-on-close':\n"
            "    jc.LIMIT_KILL_ON_JOB_CLOSE = 0          # negative control only\n"
            "p, job = jc.launch_in_job([sys.executable, sys.argv[2], 'tree', sys.argv[3]], jc.Limits())\n"
            "time.sleep(120)\n")


def _abrupt(tmp_path: Path, mode: str) -> tuple[list[int], float]:
    pidfile = tmp_path / f"{mode}.json"
    launcher = subprocess.Popen([sys.executable, "-c", LAUNCHER, str(JC_PATH), str(STANDIN), str(pidfile), mode],
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    assert _wait_for(lambda: pidfile.exists() and pidfile.stat().st_size > 0, 60.0), "stand-in never wrote"
    time.sleep(0.2)
    info = json.loads(pidfile.read_text(encoding="utf-8"))
    pids = [info["self"], info["child"]]
    t0 = time.monotonic()
    launcher.kill()                                                        # TerminateProcess: no cleanup code runs
    launcher.wait()
    gone = _wait_for(lambda: not any(_alive(p) for p in pids), 2.0)
    return (pids if not gone else []), time.monotonic() - t0


@windows_only
def test_crl_t4_the_whole_job_ends_when_its_launcher_is_killed(tmp_path):
    """CRL-T4. The launcher (the package's role) is killed abruptly with TerminateProcess: PASS iff the stand-in and
    its grandchild are gone within 2 s (KILL_ON_JOB_CLOSE). Negative control: without KILL_ON_JOB_CLOSE they
    survive the launcher (then they are killed by the test)."""
    left, t = _abrupt(tmp_path, "normal")
    assert left == [], f"survivors {left} after {t:.2f} s"
    left, _ = _abrupt(tmp_path, "no-kill-on-close")
    for p in left:
        _kill(p)
    assert left, "negative control: processes should outlive the launcher without KILL_ON_JOB_CLOSE"


@windows_only
def test_crl_t5_ctrl_break_to_the_package_during_a_capped_run_aborts_it(tmp_path):
    """CRL-T5. The scaling package runs the stand-in harness under SAFE-25 and receives CTRL_BREAK: PASS iff it exits 3
    (ABORTED) with a SIGNAL reason and no pass, the harness and its worker are dead, and the time to stop (watchdog
    latency under the cap; the package itself is outside the job) is recorded and below the grace period + 10 s."""
    home, pid_dir = tmp_path / "home", tmp_path / "pids"
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), FAKE_PID_DIR=str(pid_dir))
    assert subprocess.run([sys.executable, str(GUARD), "permit", "--note", "CRL-T5"], env=env,
                          capture_output=True).returncode == 0
    code = ("import importlib.util, sys; from pathlib import Path\n"
            f"spec = importlib.util.spec_from_file_location('sp', r'{REPO / 'scripts/m2_5/scaling_package.py'}')\n"
            "sp = importlib.util.module_from_spec(spec); sys.modules['sp'] = sp; spec.loader.exec_module(sp)\n"
            f"sp.HARNESS = Path(r'{FAKE}'); sp.STOP_GRACE_S = 5.0\n"
            f"sys.exit(sp.main(['--scratch', r'{tmp_path / 'scratch'}', '--workers', '1', '--profile', 'SAFE-25']))\n")
    pkg = subprocess.Popen([sys.executable, "-c", code], env=env, cwd=REPO, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    pids = lambda: [int(p.read_text()) for p in pid_dir.glob("*.pid") if p.read_text().strip()]  # noqa: E731
    try:
        assert _wait_for(lambda: len(pids()) >= 2 or pkg.poll() is not None, 90.0), "the harness never started"
        assert pkg.poll() is None, pkg.communicate()
        time.sleep(1.0)
        t0 = time.monotonic()
        pkg.send_signal(signal.CTRL_BREAK_EVENT)
        out, err = pkg.communicate(timeout=90)
        stop_s = time.monotonic() - t0
    finally:
        if pkg.poll() is None:
            pkg.kill()
    assert pkg.returncode == SP.EXIT_ABORTED, (pkg.returncode, err[-600:])
    res = json.loads((tmp_path / "scratch" / "scaling_package_result.json").read_text(encoding="utf-8"))
    assert res["outcome"] == "ABORTED" and res["reason"].startswith("SIGNAL") and res["pass"] is False
    assert _wait_for(lambda: not any(_alive(p) for p in pids()), 15.0), [p for p in pids() if _alive(p)]
    print(f"CRL-T5 time to stop under SAFE-25: {stop_s:.2f} s")
    assert stop_s < 5.0 + 10.0


@windows_only
def test_crl_t6_the_job_memory_limit_refuses_an_allocation(tmp_path, monkeypatch):
    """CRL-T6. Job memory limit 256 MB; the stand-in allocates 512 MB: PASS iff the allocation fails inside the job
    (stand-in exit 4) and the job reports JOB_MEMORY_LIMIT; through the scaling package (sampled limit disabled, so
    only the job limit can act) the run is aborted with MEMORY_LIMIT. Negative control: without the job memory limit
    the same allocation succeeds (exit 0, no violation)."""
    rc, _, acct, viol = _run_in_job(["alloc", "512"], JC.Limits(max_memory_bytes=256 * MB))
    assert rc == 4 and "JOB_MEMORY_LIMIT" in viol, (rc, viol, acct)
    rc, _, _, viol = _run_in_job(["alloc", "512"], JC.Limits())
    assert rc == 0 and not viol, ("negative control", rc, viol)
    pid_dir = tmp_path / "pids"
    monkeypatch.setenv("FAKE_PID_DIR", str(pid_dir))
    monkeypatch.setenv("FAKE_ALLOC_MB", "512")
    monkeypatch.setattr(SP, "HARNESS", FAKE)
    monkeypatch.setattr(SP, "STOP_GRACE_S", 5.0)
    monkeypatch.setitem(SP._STATE, "abort", None)
    monkeypatch.setitem(SP._STATE, "limits", JC.Limits(cpu_cap_percent=100, max_memory_bytes=256 * MB,
                                                        max_active_processes=8))
    r = SP.run_harness(["--jobs", "1"], tmp_path / "out", tmp_path / "ck", max_memory_bytes=None,
                       guard_status=lambda: _St())
    assert r["aborted"] and r["aborted"].startswith("MEMORY_LIMIT"), r
    assert not r["job_leftover_processes"], r
