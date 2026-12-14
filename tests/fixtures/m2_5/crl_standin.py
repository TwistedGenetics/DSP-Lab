"""Stand-in workload for the CPU resource ceiling checks CRL-T1..T8 (docs/M2_5_CPU_RESOURCE_CEILING_R17.md s6).
Pure Python, no install, no random number, never evidence for anything. Modes:

  busy W SECONDS        W processes (itself and W - 1 children) spin for SECONDS, then exit 0
  tree PIDFILE          start one child that sleeps, try a second child with CREATE_BREAKAWAY_FROM_JOB (Windows), write
                        {"self", "parent", "child", "breakaway": "refused" | "started" | "not windows", "breakaway_pid"} to
                        PIDFILE, then sleep 120 s
  alloc MB              allocate and touch MB MiB: exit 0 if it succeeded, 4 on MemoryError
  sleep SECONDS         sleep, then exit 0
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

SPIN = "import time\nt = time.monotonic() + {s}\nwhile time.monotonic() < t:\n    pass\n"


def main() -> int:
    mode = sys.argv[1]
    if mode == "busy":
        w, s = int(sys.argv[2]), float(sys.argv[3])
        kids = [subprocess.Popen([sys.executable, "-c", SPIN.format(s=s)]) for _ in range(w - 1)]
        exec(SPIN.format(s=s))                                                    # noqa: S102 - fixed text above
        return max([k.wait() for k in kids], default=0)
    if mode == "tree":
        out = {"self": os.getpid(), "parent": os.getppid()}       # parent: the venv redirector, if one started us
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        out["child"] = child.pid
        if os.name == "nt":
            try:
                b = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"],
                                     creationflags=0x01000000)                    # CREATE_BREAKAWAY_FROM_JOB
                out["breakaway"], out["breakaway_pid"] = "started", b.pid
            except OSError as e:
                out["breakaway"], out["breakaway_error"] = "refused", f"{type(e).__name__}: {e}"
        else:
            out["breakaway"] = "not windows"
        with open(sys.argv[2], "w", encoding="utf-8") as fh:
            json.dump(out, fh)
        time.sleep(120)
        return 0
    if mode == "alloc":
        try:
            buf = bytearray(int(sys.argv[2]) * 2**20)
            for i in range(0, len(buf), 4096):
                buf[i] = 1
        except MemoryError:
            return 4
        return 0
    if mode == "sleep":
        time.sleep(float(sys.argv[2]))
        return 0
    return 64


if __name__ == "__main__":
    sys.exit(main())
