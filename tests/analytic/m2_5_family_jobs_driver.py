"""Driver for tests/analytic/test_m2_5_family_jobs.py (round 14): runs the DEFAULT path of the M2.5 harness
(scripts/m2_5/binding_evaluation.py, ``main`` without --block-size) in a fresh interpreter as a rehearsal on the
harness test root, with family-level ``--jobs J`` and real worker processes, optionally with one injected fault. Not
a test module (no ``test_`` prefix); never evidence for a criterion.

    python m2_5_family_jobs_driver.py CRITERION N JOBS START_METHOD|- SANDBOX_DIR

The harness writes its own write-once rehearsal record to SANDBOX_DIR/out; SANDBOX_DIR/m2.5 stands in for
results/m2.5. As in M25-PAR-R13-05, the deterministic gate (about 25 s here; it runs before any population and does
not depend on --jobs) is replaced by six PASS verdicts and the tree state by a clean dummy commit. Environment
``M25_FAULT`` = ``exit:F`` (the worker running family F dies at once, as if killed), ``raise:F`` (family F raises)
or ``sleep:F:S`` (family F waits S seconds first, so that the families complete out of order). The faulty function
is defined at the top level of this file, so a worker started afresh (``spawn``) finds it as well as a forked one.
Exit code: that of the harness's ``main`` (0 PASS, 1 FAIL or an uncaught exception, 2 refused, 3 aborted).
"""
from __future__ import annotations

import multiprocessing
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "m2_5"))
import binding_evaluation as B  # noqa: E402

REAL_RUN_FAMILY = B.run_family
FAULT = os.environ.get("M25_FAULT", "")


def faulty_family(task: tuple) -> dict:
    kind, _, rest = FAULT.partition(":")
    family, _, arg = rest.partition(":")
    if family == str(task[1]):
        if kind == "exit":
            os._exit(9)                      # abrupt death of the worker process: no exception, no clean-up
        if kind == "raise":
            raise RuntimeError(f"injected failure of family {family}")
        if kind == "sleep":
            time.sleep(float(arg))
    return REAL_RUN_FAMILY(task)


def main(argv: list[str]) -> int:
    crit, n, jobs, start, sandbox = argv
    if start != "-":
        multiprocessing.set_start_method(start, force=True)
    if FAULT:
        B.run_family = faulty_family         # _run looks run_family up in the module at call time
    B.RESULTS_DIR = Path(sandbox) / "m2.5"
    B.tree_state = lambda: ("0" * 40, False)
    B.deterministic_gate = lambda: {f"LAB-NL-00{i}": "PASS" for i in range(1, 7)}
    return B.main(["--criterion", crit, "--rehearsal", "--root", str(B.TEST_ROOT), "--reduced-n", n,
                   "--out-dir", str(Path(sandbox) / "out"), "--jobs", jobs])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
