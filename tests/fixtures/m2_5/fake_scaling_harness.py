"""Stand-in for scripts/m2_5/binding_evaluation.py in the scaling-package safeguard tests (SCL-01..05). Draws no
random number and computes nothing: it starts --jobs worker processes that only sleep (or hold memory), writes their
PIDs and its own into FAKE_PID_DIR, and stays alive until it is stopped (or, with FAKE_FINISH_S, writes a record and
exits 0 after that many seconds). Never evidence for anything."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

# The harness records each worker's PID itself, right after starting it (F-R17-2). Before that fix only the worker
# wrote its PID, after allocating its memory, so a memory-limit stop could end a worker before its PID was recorded and
# SCL-01 saw fewer processes than it started (CI 48793301214). FAKE_PID_FROM_WORKER_ONLY=1 restores that old order and
# FAKE_WORKER_PID_DELAY_S widens its window; both exist only for the regression test SCL-01b.
WORKER = ("import os, sys, time\n"
          "mb = int(sys.argv[2])\n"
          "hold = b'\\x01' * (mb * 2**20) if mb else b''\n"
          "time.sleep(float(os.environ.get('FAKE_WORKER_PID_DELAY_S', '0')))\n"
          "open(sys.argv[1], 'w').write(str(os.getpid()))\n"
          "while True:\n"
          "    time.sleep(0.2)\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--checkpoint-dir", type=Path, required=True)
    a, _ = ap.parse_known_args()
    pid_dir = Path(os.environ["FAKE_PID_DIR"])
    pid_dir.mkdir(parents=True, exist_ok=True)
    (pid_dir / f"harness_{os.getpid()}.pid").write_text(str(os.getpid()))
    mb = int(os.environ.get("FAKE_ALLOC_MB", "0"))
    kids = []
    for i in range(a.jobs):
        path = pid_dir / f"worker_{i}_{os.getpid()}.pid"
        kids.append(subprocess.Popen([sys.executable, "-c", WORKER, str(path), str(mb)]))
        if not os.environ.get("FAKE_PID_FROM_WORKER_ONLY"):
            path.write_text(str(kids[-1].pid))              # recorded before the worker can allocate anything
    a.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    finish = float(os.environ.get("FAKE_FINISH_S", "0"))
    t0, i = time.monotonic(), 0
    while not finish or time.monotonic() - t0 < finish:
        time.sleep(0.5)
        (a.checkpoint_dir / f"unit_{i}.json").write_text("{}")
        i += 1
    for k in kids:
        k.kill()
        k.wait()
    a.out_dir.mkdir(parents=True, exist_ok=True)
    (a.out_dir / "record.json").write_text(json.dumps({"fake": True, "jobs": a.jobs, "environment": {}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
