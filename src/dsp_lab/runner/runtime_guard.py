"""Orchestration-layer runtime guard (M2.2 targeted closure, review document 13 section 8).

One measurement runs in a separate process with a wall-clock budget. Either the child's complete result comes
back, or the process is stopped and the run is reported as ``timeout`` with no result. The measurement never reads
the clock, so the budget cannot change a result: it can only withhold it, visibly. No partial or fallback result is
produced (no wall-clock-dependent silent differences). The child computes the same outcome as a direct call; its
arrays agree to rounding, not necessarily bit for bit, because NumPy's SIMD reductions may round differently for
differently aligned arrays in another process (macOS ARM64; LIM-98).

Provisional budgets (owner-adopted targets, docs/governance/RUNTIME_POLICY.md): median <= 1 s, p99 <= 10 s per
capture, 60 s safeguard per capture, about 7000 captures in <= 30 min on two cores.

The target is named "module:function" so that it can be imported in the child process under every start method
(spawn on Windows and macOS, fork on Linux). The child activates the named configuration before the call.
"""
from __future__ import annotations

import importlib
import multiprocessing as mp
import time
from dataclasses import dataclass
from typing import Any

PROVISIONAL_BUDGETS = {"median_s": 1.0, "p99_s": 10.0, "safeguard_s": 60.0,
                       "batch_captures": 7000, "batch_s": 1800.0, "batch_workers": 2}
COMPLETED, TIMEOUT, FAILED = "completed", "timeout", "error"


@dataclass
class GuardedResult:
    status: str                      # completed | timeout | error
    result: Any
    seconds: float
    budget_s: float
    error: dict[str, Any] | None = None

    def as_record(self) -> dict[str, Any]:
        """Run record without the result object (for reports)."""
        return {"status": self.status, "seconds": round(self.seconds, 3), "budget_s": self.budget_s,
                "error": self.error}


def _resolve(target: str):
    mod, _, name = target.partition(":")
    if not mod or not name:
        raise ValueError(f"target {target!r} must be 'module:function'")
    return getattr(importlib.import_module(mod), name)


def _child(target: str, args: tuple, kwargs: dict, cfg: str | None, conn) -> None:
    try:
        fn = _resolve(target)
        if cfg is None:
            out = fn(*args, **kwargs)
        else:
            from dsp_lab import config
            with config.use(config.load(cfg)):
                out = fn(*args, **kwargs)
        conn.send((COMPLETED, out, None))
    except BaseException as exc:      # reported, never swallowed
        conn.send((FAILED, None, {"type": type(exc).__name__, "message": str(exc),
                                  "code": getattr(exc, "code", None)}))
    finally:
        conn.close()


def run_guarded(target: str, args: tuple = (), kwargs: dict | None = None, *, budget_s: float | None = None,
                config_version: str | None = None) -> GuardedResult:
    """Run ``target(*args, **kwargs)`` in a child process; stop it after ``budget_s`` seconds (default: the 60 s
    safeguard). Returns the complete result, or status ``timeout`` / ``error`` with no result."""
    budget = float(PROVISIONAL_BUDGETS["safeguard_s"] if budget_s is None else budget_s)
    if not budget > 0.0:
        raise ValueError(f"budget_s must be positive, got {budget_s!r}")
    _resolve(target)                  # fail early in the parent for a bad target
    parent, child = mp.Pipe(duplex=False)
    p = mp.Process(target=_child, args=(target, tuple(args), dict(kwargs or {}), config_version, child), daemon=True)
    t0 = time.perf_counter()
    p.start()
    child.close()
    status, out, err = TIMEOUT, None, None
    if parent.poll(budget):
        try:
            status, out, err = parent.recv()
        except EOFError:
            status, err = FAILED, {"type": "EOFError", "message": "the child process ended without a result",
                                   "code": None}
    seconds = time.perf_counter() - t0
    if p.is_alive():
        p.terminate()
    p.join(5.0)
    parent.close()
    return GuardedResult(status, out if status == COMPLETED else None, seconds, budget, err)
