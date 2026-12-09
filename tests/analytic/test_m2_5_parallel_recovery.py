"""Failure recovery of the unit mode of scripts/m2_5/binding_evaluation.py (round 13, TASK.md section 12;
docs/M2_5_PARALLEL_EXECUTION.md section 8).

Round 13 measured that the round-12 unit mode waited forever when a worker process died (``multiprocessing.Pool``
loses the unit of a dead worker). The pool is now a ``ProcessPoolExecutor``: a dead worker or a unit that raises
aborts the run at once with exit code 3 and no record; units already delivered stay in the checkpoint directory,
each with a SHA-256 of its content; a restart with the same arguments resumes and gives the uninterrupted result.

Every test carries a stable ID (M25-PAR-R13-nn). Reference: the serial default path (``run_family``, one family
after another) on the same machine, harness test root, real A4 fixtures, n = 2 captures per family (32 units at
block size 1). Tolerance: none; the families must be equal as JSON text (bit for bit). Time limit of a driver run:
300 s; exceeding it is the hang this file guards against and is a FAIL. PASS iff every assertion holds. No reserved
root draws a number; nothing here is evidence for a criterion.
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
DRIVER = Path(__file__).with_name("m2_5_unit_fault_driver.py")
LIMIT_S = 300
N, CRIT = 2, "A4"


def _load():
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation_r13",
                                                  REPO / "scripts/m2_5/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load()
_SERIAL: list[str] = []


def _serial_text() -> str:
    """The reference: the serial default path on this machine."""
    if not _SERIAL:
        out = []
        for f in H.families(CRIT):
            r = H.run_family((CRIT, f["index"], H.TEST_ROOT, N, None))
            r.pop("seconds")
            out.append(r)
        _SERIAL.append(json.dumps(H._jsonable(out)))
    return _SERIAL[0]


def _env(fault: str = "") -> dict[str, str]:
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONPATH=str(REPO / "src"))
    env.pop("M25_FAULT", None)
    if fault:
        env["M25_FAULT"] = fault
    return env


def _drive(tmp: Path, name: str, *, block=1, jobs=2, ck: Path | None = None, start="-", fault=""):
    out = tmp / f"{name}.json"
    cmd = [sys.executable, str(DRIVER), CRIT, str(N), str(block), str(jobs), str(ck) if ck else "-", start, str(out)]
    return cmd, out, _env(fault)


def _run(tmp: Path, name: str, **kw) -> tuple[int, dict, float]:
    cmd, out, env = _drive(tmp, name, **kw)
    t0 = time.monotonic()
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=LIMIT_S)
    seconds = time.monotonic() - t0
    assert out.is_file(), proc.stderr[-2000:]
    return proc.returncode, json.loads(out.read_text(encoding="utf-8")), seconds


def _units_stored(ck: Path) -> int:
    return len(list(ck.glob("*.json"))) if ck.is_dir() else 0


@pytest.mark.parametrize("fault", ["exit:9/1", "raise:9/1"])
def test_m25_par_r13_01_a_dead_or_failing_worker_aborts_and_a_restart_resumes_to_the_serial_result(tmp_path, fault):
    """M25-PAR-R13-01. Quantity: exit code (dimensionless), driver wall time (s), units stored and resumed
    (count), families (JSON text). A worker process that dies abruptly (os._exit, as if killed) or a unit that
    raises, in a run with 2 workers and a checkpoint directory. PASS iff the run ends within 300 s with exit code
    3 and no result, at least one and fewer than 32 units are stored, no temporary file is left, and a restart
    without the fault resumes the stored units, computes only the rest and equals the serial reference as text."""
    ck = tmp_path / "ck"
    code, res, seconds = _run(tmp_path, "faulty", ck=ck, fault=fault)
    assert code == 3 and res["outcome"] == "aborted" and seconds < LIMIT_S
    assert ("worker process died" in res["message"]) if fault.startswith("exit") else ("9 block 1" in res["message"])
    stored = _units_stored(ck)
    assert 1 <= stored < 32 and not list(ck.glob("*.tmp"))
    code, res, _ = _run(tmp_path, "resumed", ck=ck)
    assert code == 0 and res["outcome"] == "done"
    assert len(res["resumed"]) == stored and _units_stored(ck) == 32
    assert json.dumps(res["families"]) == _serial_text()


@pytest.mark.skipif(not hasattr(os, "killpg"), reason="SKIP: needs POSIX process groups (os.killpg)")
def test_m25_par_r13_02_a_run_killed_as_a_whole_resumes_to_the_serial_result(tmp_path):
    """M25-PAR-R13-02. Quantity: units stored before the kill (count), families (JSON text). The parent and its
    workers are killed together (SIGKILL to the process group: a lost session or machine) while unit (15, 1) is
    held back for 60 s. PASS iff at least 3 and fewer than 32 units were stored, and a restart resumes them and
    equals the serial reference as text."""
    ck = tmp_path / "ck"
    cmd, out, env = _drive(tmp_path, "killed", ck=ck, fault="sleep:15/1:60")
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)
    try:
        deadline = time.monotonic() + LIMIT_S
        while _units_stored(ck) < 3 and proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        assert proc.poll() is None, "the run ended before it could be killed"
        os.killpg(proc.pid, signal.SIGKILL)
    finally:
        proc.wait(timeout=60)
    assert proc.returncode == -signal.SIGKILL and not out.exists()
    stored = _units_stored(ck)
    assert 3 <= stored < 32
    code, res, _ = _run(tmp_path, "resumed", ck=ck)
    assert code == 0 and len(res["resumed"]) == stored
    assert json.dumps(res["families"]) == _serial_text()


def test_m25_par_r13_03_workers_started_afresh_give_the_serial_result(tmp_path):
    """M25-PAR-R13-03. Quantity: families and unit log (JSON text). Workers started with the ``spawn`` method
    (the default on macOS and Windows: nothing is inherited from the parent) at 2 workers and block sizes 1 and 2.
    PASS iff both equal the serial reference as text and the run reports the start method ``spawn``."""
    for block in (1, 2):
        code, res, _ = _run(tmp_path, f"spawn{block}", block=block, start="spawn")
        assert code == 0 and res["start_method"] == "spawn"
        assert json.dumps(res["families"]) == _serial_text(), block


def test_m25_par_r13_04_stale_temporary_files_and_damaged_checkpoints(tmp_path):
    """M25-PAR-R13-04. Quantity: refusal text, families (JSON text). In process (one worker, injected mapper):
    a temporary file left by a parent killed while writing a unit is harmless; a checkpoint that is not a unit,
    belongs to another unit or fails its checksum is refused by name; removing the named file recomputes that one
    unit. PASS iff each refusal names its cause and every completed run equals the serial reference as text."""
    header = {"git_head": "0" * 40, "harness_sha256_lf": "h"}
    ck = tmp_path / "ck"
    computed: list = []

    def counting(fn, tasks):
        for t in tasks:
            computed.append(t)
            yield fn(t)
    ck.mkdir()
    (ck / f"{CRIT}_{H.TEST_ROOT}_f03_b00001.tmp").write_text("{\"partial", encoding="utf-8")
    fams, log, _ = H.execute_units(CRIT, H.TEST_ROOT, N, 1, mapper=counting, checkpoint_dir=ck, header=header)
    assert json.dumps(H._jsonable(fams)) == _serial_text() and len(computed) == 32
    victim = ck / f"{CRIT}_{H.TEST_ROOT}_f03_b00001.json"
    good = victim.read_text(encoding="utf-8")
    stored = json.loads(good)
    for text, cause in ((json.dumps([1, 2]), "not a unit checkpoint"),
                        (json.dumps(dict(stored, unit=dict(stored["unit"], block=0))), "another run"),
                        (json.dumps(dict(stored, unit_sha256="0" * 64)), "damaged"),
                        (good.replace("\"truth\": ", "\"truth\": 1"), "damaged")):
        victim.write_text(text, encoding="utf-8")
        with pytest.raises(H.Refusal, match=cause):
            H.execute_units(CRIT, H.TEST_ROOT, N, 1, mapper=counting, checkpoint_dir=ck, header=header)
    victim.unlink()
    computed.clear()
    fams, log2, timing = H.execute_units(CRIT, H.TEST_ROOT, N, 1, mapper=counting, checkpoint_dir=ck, header=header)
    assert json.dumps(H._jsonable(fams)) == _serial_text() and log2 == log
    assert [t[1:3] for t in computed] == [(3, 1)] and len(timing["units_resumed"]) == 31


def test_m25_par_r13_05_the_command_line_aborts_with_exit_code_3_and_writes_no_record(tmp_path, monkeypatch, capsys):
    """M25-PAR-R13-05. Quantity: exit code, files written (count), record (JSON). A unit that raises in a
    unit-mode rehearsal (one worker, harness test root, n = 2, real A3 fixtures shortened as in the harness tests).
    PASS iff main returns 3 with "ABORTED" on stderr and no record file, the units before the failure are stored,
    and the restart writes the same record as the serial default path apart from the timing and parallel blocks."""
    monkeypatch.setattr(H, "RESULTS_DIR", tmp_path / "m2.5")
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, False))
    monkeypatch.setattr(H, "deterministic_gate", lambda: {f"LAB-NL-00{i}": "PASS" for i in range(1, 7)})
    monkeypatch.setattr(H, "PLANS", {2 ** 10: 37, 2 ** 11: 101})
    monkeypatch.setattr(H, "A3_DEVICES", {k: (v[0], min(v[1], 5), v[2]) for k, v in H.A3_DEVICES.items()})
    real = H.run_unit

    def fails_at_family_5(task):
        if task[1] == 5:
            raise ValueError("injected")
        return real(task)

    def main(out, *extra):
        return H.main(["--criterion", "A3", "--rehearsal", "--root", str(H.TEST_ROOT), "--reduced-n", "2",
                       "--out-dir", str(out), *extra])
    ck = tmp_path / "ck"
    monkeypatch.setattr(H, "run_unit", fails_at_family_5)
    assert main(tmp_path / "u", "--block-size", "1", "--checkpoint-dir", str(ck)) == 3
    err = capsys.readouterr().err
    assert "ABORTED" in err and "family 5 block 0" in err
    assert not (tmp_path / "u").exists() and _units_stored(ck) == 10           # families 0-4, two blocks each
    monkeypatch.setattr(H, "run_unit", real)
    assert main(tmp_path / "u", "--block-size", "1", "--checkpoint-dir", str(ck)) in (0, 1)
    assert main(tmp_path / "s") in (0, 1)
    name = f"A3_rehearsal_{H.TEST_ROOT}.json"
    unit = json.loads((tmp_path / "u" / name).read_text(encoding="utf-8"))
    serial = json.loads((tmp_path / "s" / name).read_text(encoding="utf-8"))
    assert len(unit["timing"]["units_resumed"]) == 10
    for r in (unit, serial):
        r.pop("timing")
    unit.pop("parallel")
    assert unit == serial
