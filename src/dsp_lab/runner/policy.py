"""Policy evaluation: measured value + expectation + tolerance -> verdict.

Measurement is kept separate from policy (MASTER_SPECIFICATION "Contracts").
Rules: invalid thresholds and missing / non-finite measurements are ERROR,
never PASS (AGENTS.md rule 5, ACCEPTANCE_CRITERIA.md).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Any

from dsp_lab import config

PASS = "PASS"
FAIL = "FAIL"
SKIP = "SKIP"
ERROR = "ERROR"
VERDICTS = (PASS, FAIL, SKIP, ERROR)

TOLERANCE_KINDS = ("abs", "rel", "max", "min", "exact")

# Profiles referenced by results. The lab profile holds the numerical
# tolerances used to validate the analyzers themselves. The draft acceptance
# profile mirrors docs/ACCEPTANCE_CRITERIA.md and is NOT owner-approved.
LAB_PROFILE = "lab-selftest-m1-v1"
DRAFT_ACCEPTANCE_PROFILE = "acceptance-draft-0.1 (proposed; owner approval required)"
DRAFT_ACCEPTANCE_KEYS = ("gain_db", "tuning_cents", "latency_discrepancy_samples", "clean_oscillator_dbc",
                         "invalid_samples")


def draft_acceptance() -> dict[str, Any]:
    """Provisional transparent-mode targets of the active measurement
    configuration (product_acceptance.profiles.transparent; 1.0.0: gain
    +/-0.01 dB, tuning +/-0.1 cent, latency discrepancy 0 samples, clean
    oscillator -90 dBc, invalid samples 0). Not owner-approved."""
    prof = config.active().get("product_acceptance", "profiles", "transparent")
    return {k: prof[k] for k in DRAFT_ACCEPTANCE_KEYS}


@dataclass(frozen=True)
class Tolerance:
    kind: str            # abs | rel | max | min | exact
    value: Any           # bound (abs/rel/max/min) or None for exact
    unit: str
    justification: str
    profile: str = LAB_PROFILE
    # LAB-M1-012: which kind of threshold this is (config.CATEGORIES) and, when
    # the bound comes from the measurement configuration, which setting.
    category: str = "analyzer_tolerance"
    config_key: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def evaluate(measured: Any, expected: Any, tol: Tolerance) -> tuple[str, float | None, str]:
    """Returns (verdict, deviation, reason). deviation = measured - expected for
    abs/rel, measured - bound for max/min, None for exact."""
    if tol.kind not in TOLERANCE_KINDS:
        return ERROR, None, f"BAD_THRESHOLD: unknown tolerance kind {tol.kind!r}"
    if tol.category not in config.CATEGORIES:
        return ERROR, None, f"BAD_THRESHOLD: unknown tolerance category {tol.category!r}"
    if tol.kind == "exact":
        if measured is None:
            return ERROR, None, "missing measurement"
        if _is_number(measured) and math.isnan(float(measured)):
            return ERROR, None, "measurement is NaN"
        ok = measured == expected
        return (PASS if ok else FAIL), None, ("equal" if ok else f"{measured!r} != {expected!r}")

    bound = tol.value
    if not _is_number(bound) or not math.isfinite(float(bound)):
        return ERROR, None, f"BAD_THRESHOLD: bound {bound!r} is not a finite number"
    bound = float(bound)
    if tol.kind in ("abs", "rel") and bound < 0:
        return ERROR, None, f"BAD_THRESHOLD: {tol.kind} tolerance {bound} is negative"
    if measured is None:
        return ERROR, None, "missing measurement"
    if not _is_number(measured) or not math.isfinite(float(measured)):
        return ERROR, None, f"measurement {measured!r} is not a finite number"
    m = float(measured)

    if tol.kind in ("abs", "rel"):
        if not _is_number(expected) or not math.isfinite(float(expected)):
            return ERROR, None, f"expected value {expected!r} is not a finite number"
        e = float(expected)
        dev = m - e
        limit = bound if tol.kind == "abs" else bound * abs(e)
        if tol.kind == "rel" and e == 0.0:
            return ERROR, dev, "BAD_THRESHOLD: relative tolerance with expected value 0"
        ok = abs(dev) <= limit
        return (PASS if ok else FAIL), dev, f"|{dev:.6g}| {'<=' if ok else '>'} {limit:.6g} {tol.unit}"
    if tol.kind == "max":
        ok = m <= bound
        return (PASS if ok else FAIL), m - bound, f"{m:.6g} {'<=' if ok else '>'} {bound:.6g} {tol.unit}"
    ok = m >= bound  # min
    return (PASS if ok else FAIL), m - bound, f"{m:.6g} {'>=' if ok else '<'} {bound:.6g} {tol.unit}"


def combine(verdicts: list[str]) -> str:
    """Case verdict: any ERROR -> ERROR; else any FAIL -> FAIL; else any SKIP -> SKIP
    (incomplete evidence is never a pass); else PASS. An empty list is an ERROR."""
    if not verdicts:
        return ERROR
    if ERROR in verdicts:
        return ERROR
    if FAIL in verdicts:
        return FAIL
    if SKIP in verdicts:
        return SKIP
    return PASS


def exit_code(results: list[dict[str, Any]]) -> int:
    """0 = all mandatory PASS; 1 = FAIL (or mandatory SKIP) and no ERROR; 2 = any ERROR.
    An empty result set is an ERROR."""
    if not results:
        return 2
    verdicts = [r["verdict"] for r in results]
    if ERROR in verdicts:
        return 2
    if FAIL in verdicts:
        return 1
    if any(r["verdict"] == SKIP and r.get("mandatory", True) for r in results):
        return 1
    return 0
