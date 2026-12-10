"""Family-level ``--jobs`` of the default path of scripts/m2_5/binding_evaluation.py (round 14, TASK.md section 13;
docs/M2_5_PARALLEL_EXECUTION.md section 11).

Round 14 reproduced the hang left open in round 13: with ``--jobs J > 1`` and no ``--block-size`` the default path
ran the families on ``multiprocessing.Pool(J).map``. When a worker process dies abruptly (killed, out of memory),
``Pool`` starts a replacement process but loses the family the dead worker held, and ``map`` waits for it forever.
The families now run on a ``concurrent.futures.ProcessPoolExecutor``, as unit mode does since round 13: a dead worker
aborts the run at once with exit code 3 and no record. A family that raises an exception ends the run with exit
code 4 (CRASHED; reviewer C10, round 16), exactly as with ``--jobs 1`` (no record either way).

Every test carries a stable ID (M25-PAR-R14-nn). Stimulus: the harness's own command line in a fresh interpreter
(``m2_5_family_jobs_driver.py``: rehearsal, harness test root, real A4 fixtures, n = 2 captures per family, real
worker processes; deterministic gate and tree state replaced as in M25-PAR-R13-05). Reference: the serial default
path (``--jobs 1``) on the same machine. Tolerance: none (records equal as JSON apart from ``timing``). Time limit
of a driver run: 120 s (about 3 s are needed here); exceeding it is the hang this file guards against and is a FAIL,
after which the driver's whole process group is killed so that no worker is left behind. PASS iff every assertion
holds. No reserved root draws a number; nothing here is evidence for a criterion.
"""
from __future__ import annotations

import json
import multiprocessing
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
DRIVER = Path(__file__).with_name("m2_5_family_jobs_driver.py")
LIMIT_S = 120
CRIT, N = "A4", "2"
RECORD = "A4_rehearsal_{root}.json"


def _drive(sandbox: Path, jobs: int, fault: str = "", start: str = "-") -> tuple[int | None, str, float]:
    """Run the driver; return (exit code, or None if it exceeded the limit; stderr; seconds)."""
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"))
    env.pop("M25_FAULT", None)
    if fault:
        env["M25_FAULT"] = fault
    cmd = [sys.executable, str(DRIVER), CRIT, N, str(jobs), start, str(sandbox)]
    posix = hasattr(os, "killpg")
    t0 = time.monotonic()
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=posix)
    try:
        _, err = proc.communicate(timeout=LIMIT_S)
        code: int | None = proc.returncode
    except subprocess.TimeoutExpired:
        if posix:
            os.killpg(proc.pid, signal.SIGKILL)       # the driver and every worker it started
        else:
            proc.kill()
        _, err = proc.communicate(timeout=60)
        code = None
    return code, err, time.monotonic() - t0


def _record(sandbox: Path) -> dict | None:
    files = list((sandbox / "out").glob("*.json")) if (sandbox / "out").is_dir() else []
    assert len(files) <= 1, files
    return json.loads(files[0].read_text(encoding="utf-8")) if files else None


def test_m25_par_r14_01_a_dead_worker_in_family_level_jobs_aborts_with_exit_code_3_and_no_record(tmp_path):
    """M25-PAR-R14-01. Quantity: exit code (dimensionless), driver wall time (s), records written (count). The
    worker running family 9 of 16 dies abruptly (os._exit, as if killed) in a default-path run with --jobs 2.
    PASS iff the run ends within 120 s with exit code 3, stderr says "ABORTED (no record written)" and that a worker
    process died, and no record is written. Before the round-14 fix the run was still waiting at the limit (FAIL)."""
    code, err, seconds = _drive(tmp_path, 2, fault="exit:9")
    assert code is not None, f"still waiting after {LIMIT_S} s: the family-level --jobs hang"
    assert code == 3, err[-2000:]
    assert "ABORTED (no record written)" in err and "worker process died" in err, err[-2000:]
    assert _record(tmp_path) is None and seconds < LIMIT_S


def test_m25_par_r14_02_a_family_that_raises_writes_no_record_as_with_one_job(tmp_path):
    """M25-PAR-R14-02. Quantity: exit code, records written (count). Family 9 raises RuntimeError, once with
    --jobs 2 and once with --jobs 1 (the serial default). PASS iff both runs end within 120 s with exit code 4
    (CRASHED: reviewer decision C10, round 16; until then Python's own 1 for an uncaught exception), "CRASHED" and
    the injected message on stderr and no record: the serial path and the family-level path end alike."""
    for jobs in (2, 1):
        sandbox = tmp_path / f"j{jobs}"
        code, err, _ = _drive(sandbox, jobs, fault="raise:9")
        assert code == 4, (jobs, code, err[-2000:])
        assert "CRASHED" in err and "RuntimeError: injected failure of family 9" in err, err[-2000:]
        assert _record(sandbox) is None, jobs


@pytest.mark.parametrize("start", [m for m in ("fork", "spawn") if m in multiprocessing.get_all_start_methods()])
def test_m25_par_r14_03_family_level_jobs_gives_the_serial_record_in_any_completion_order(tmp_path, start):
    """M25-PAR-R14-03. Quantity: record (JSON text apart from ``timing``). --jobs 2 with workers started by
    ``fork`` (Linux default) and ``spawn`` (macOS and Windows default); family 0 is held back 2 s so that it
    completes after the others. PASS iff the record equals that of --jobs 1 (serial default, no delay) as JSON text
    apart from the ``timing`` block, the run is a complete PASS or FAIL record (exit 0 or 1) and timing names 2
    jobs and all 16 families."""
    code1, err1, _ = _drive(tmp_path / "serial", 1)
    code2, err2, _ = _drive(tmp_path / "jobs2", 2, fault="sleep:0:2", start=start)
    assert code1 in (0, 1) and code2 == code1, (code1, code2, err1[-1000:], err2[-1000:])
    serial, parallel = _record(tmp_path / "serial"), _record(tmp_path / "jobs2")
    assert serial is not None and parallel is not None
    assert parallel["timing"]["jobs"] == 2 and len(parallel["timing"]["family_seconds"]) == 16
    serial.pop("timing")
    parallel.pop("timing")
    assert json.dumps(parallel, sort_keys=True) == json.dumps(serial, sort_keys=True)
