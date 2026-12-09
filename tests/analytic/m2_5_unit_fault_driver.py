"""Driver for tests/analytic/test_m2_5_parallel_recovery.py (round 13): runs the unit mode of the M2.5 harness
(scripts/m2_5/binding_evaluation.py, ``execute_units``) in a fresh interpreter with real worker processes, optionally
with one injected fault. Not a test module (no ``test_`` prefix); never evidence for a criterion.

    python m2_5_unit_fault_driver.py CRITERION N BLOCK JOBS CHECKPOINT_DIR|- START_METHOD|- OUT_JSON

Environment ``M25_FAULT`` = ``exit:F/B`` (the worker running unit (F, B) dies at once, as if killed), ``raise:F/B``
(that unit raises) or ``sleep:F/B:S`` (that unit waits S seconds first, so that a test can kill the run while it is
in progress). The faulty function is defined at the top level of this file, so a worker that is started afresh
(``spawn``: the default on macOS and Windows) finds it as well as a forked one. Exit code 0 with the families, the
unit log and the resumed units in OUT_JSON; 3 when the run was aborted (OUT_JSON says why).
"""
from __future__ import annotations

import json
import multiprocessing
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")              # before NumPy is loaded (one thread per worker)
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "m2_5"))
import binding_evaluation as B  # noqa: E402

REAL_RUN_UNIT = B.run_unit
FAULT = os.environ.get("M25_FAULT", "")


def faulty_unit(task: tuple) -> dict:
    kind, _, rest = FAULT.partition(":")
    key, _, arg = rest.partition(":")
    if key == f"{task[1]}/{task[2]}":
        if kind == "exit":
            os._exit(9)                      # abrupt death of the worker process: no exception, no clean-up
        if kind == "raise":
            raise RuntimeError(f"injected failure of unit {key}")
        if kind == "sleep":
            time.sleep(float(arg))
    return REAL_RUN_UNIT(task)


def main(argv: list[str]) -> int:
    crit, n, block, jobs, ck, start, out = argv
    if start != "-":
        multiprocessing.set_start_method(start, force=True)
    if FAULT:
        B.run_unit = faulty_unit             # execute_units submits the module's run_unit
    header = {"git_head": "0" * 40, "harness_sha256_lf": "driver"}
    try:
        fams, log, timing = B.execute_units(crit, B.TEST_ROOT, int(n), int(block), jobs=int(jobs),
                                            checkpoint_dir=None if ck == "-" else Path(ck), header=header)
    except B.Aborted as exc:
        Path(out).write_text(json.dumps({"outcome": "aborted", "message": str(exc)}), encoding="utf-8")
        return 3
    Path(out).write_text(json.dumps({"outcome": "done", "families": B._jsonable(fams), "log": log,
                                     "resumed": timing["units_resumed"],
                                     "start_method": multiprocessing.get_start_method()}), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
