"""Case framework for the lab self-validation suite (``dsp-lab validate-lab``).

A case has a stable ID, title, kind (analytic | negative), DSP-0xx mapping,
provenance of its expected values, and produces one or more checks. Each
check records metric, unit, measured, expected, tolerance (with
justification and profile), verdict and reason. Exceptions are caught and
reported as ERROR with the traceback; nothing is ever silently dropped.
"""

from __future__ import annotations

import math
import time
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

from dsp_lab.errors import MeasurementError
from dsp_lab.io import sha256_samples
from dsp_lab.runner import policy
from dsp_lab.runner.policy import ERROR, Tolerance


def number_record(v: Any) -> dict[str, Any]:
    """JSON-safe numeric value with explicit status for non-finite numbers."""
    if v is None:
        return {"value": None, "value_status": "unavailable"}
    if isinstance(v, (bool, str)):
        return {"value": v, "value_status": "categorical"}
    if isinstance(v, (int, np.integer)):
        return {"value": int(v), "value_status": "finite"}
    f = float(v)
    if math.isnan(f):
        return {"value": None, "value_status": "nan"}
    if math.isinf(f):
        return {"value": None, "value_status": "-inf" if f < 0 else "+inf"}
    return {"value": f, "value_status": "finite"}


@dataclass
class Check:
    metric: str
    unit: str
    measured: Any
    expected: Any
    tolerance: Tolerance
    reference: str
    verdict: str = ERROR
    deviation: float | None = None
    reason: str = ""

    def evaluate(self) -> "Check":
        self.verdict, self.deviation, self.reason = policy.evaluate(self.measured, self.expected, self.tolerance)
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric,
            "unit": self.unit,
            "measured": number_record(self.measured),
            "expected": number_record(self.expected),
            "deviation": number_record(self.deviation),
            "tolerance": self.tolerance.to_dict(),
            "reference": self.reference,
            "verdict": self.verdict,
            "reason": self.reason,
        }


@dataclass
class CaseBody:
    """What a case function returns."""
    stimulus: dict[str, Any]
    checks: list[Check]
    arrays: dict[str, np.ndarray] = field(default_factory=dict)
    measurements: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CaseSpec:
    case_id: str
    title: str
    area: str
    kind: str                       # "analytic" | "negative"
    dsp_ids: tuple[str, ...]
    provenance: str
    func: Callable[[], CaseBody]
    mandatory: bool = True


REGISTRY: list[CaseSpec] = []


def case(case_id: str, title: str, *, area: str, kind: str, dsp_ids: tuple[str, ...] = (),
         provenance: str, mandatory: bool = True) -> Callable[[Callable[[], CaseBody]], Callable[[], CaseBody]]:
    if kind not in ("analytic", "negative"):
        raise ValueError(kind)

    def deco(fn: Callable[[], CaseBody]) -> Callable[[], CaseBody]:
        if any(c.case_id == case_id for c in REGISTRY):
            raise ValueError(f"duplicate case id {case_id}")
        REGISTRY.append(CaseSpec(case_id, title, area, kind, tuple(dsp_ids), provenance, fn, mandatory))
        return fn
    return deco


def check(metric: str, unit: str, measured: Any, expected: Any, tol: Tolerance, reference: str) -> Check:
    return Check(metric, unit, measured, expected, tol, reference).evaluate()


def expect_error(metric: str, fn: Callable[[], Any], code: str, reference: str) -> Check:
    """Negative check: ``fn`` must raise MeasurementError with ``code``.
    Returning normally means the analyzer accepted defective input -> FAIL."""
    tol = Tolerance("exact", None, "error code",
                    "Analyzer must reject the defective input with this exact error code.")
    try:
        fn()
    except MeasurementError as exc:
        c = Check(metric, "error code", exc.code, code, tol, reference).evaluate()
        c.reason += f" ({exc.message})"
        return c
    return Check(metric, "error code", "NO_ERROR_RAISED", code, tol, reference).evaluate()


def stimulus_hashes(arrays: dict[str, np.ndarray]) -> dict[str, dict[str, Any]]:
    """SHA-256 of each stimulus as contiguous little-endian float64 bytes
    (NaN/Inf included as their IEEE-754 bit patterns)."""
    out = {}
    for name, arr in arrays.items():
        a = np.asarray(arr, dtype=np.float64)
        out[name] = {
            "sha256_float64_le": sha256_samples(a),
            "samples": int(a.size),
            "all_finite": bool(np.all(np.isfinite(a))),
        }
    return out


def run_case(spec: CaseSpec) -> dict[str, Any]:
    t0 = time.perf_counter()
    base = {
        "test_id": spec.case_id,
        "title": spec.title,
        "area": spec.area,
        "kind": spec.kind,
        "dsp_ids": list(spec.dsp_ids),
        "provenance": spec.provenance,
        "mandatory": spec.mandatory,
    }
    try:
        body = spec.func()
        checks = [c.to_dict() for c in body.checks]
        verdict = policy.combine([c["verdict"] for c in checks])
        base.update({
            "verdict": verdict,
            "stimulus": body.stimulus,
            "stimulus_artifacts": stimulus_hashes(body.arrays),
            "checks": checks,
            "measurements": body.measurements,
            "notes": body.notes,
            "error": None,
        })
    except Exception as exc:  # any unexpected failure is an ERROR, never a pass
        base.update({
            "verdict": ERROR,
            "stimulus": {},
            "stimulus_artifacts": {},
            "checks": [],
            "measurements": {},
            "notes": [],
            "error": {
                "type": type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(limit=8),
                **({"code": exc.code} if isinstance(exc, MeasurementError) else {}),
            },
        })
    base["duration_s"] = round(time.perf_counter() - t0, 6)
    return base
