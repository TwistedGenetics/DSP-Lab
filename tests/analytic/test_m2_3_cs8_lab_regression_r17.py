"""CS-8 lab-regression comparator (scripts/m2_3/cs8_lab_regression.py; M2.3 final acceptance package, R4-M23).

Stable ID M23-CS8-R17-01. Deterministic, no stimulus: synthetic validate-lab report fragments. Reference: exact
equality of the compared fields. Tolerance: none. PASS iff identical reports compare identical and each single
change (verdict, one check's measured value, a stimulus hash, a missing case) is reported against the right case.
"""
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("cs8_lab_regression", REPO / "scripts/m2_3/cs8_lab_regression.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)


def _report() -> dict:
    def case(i: int) -> dict:
        return {"test_id": f"LAB-X-{i:03d}", "verdict": "PASS",
                "stimulus_artifacts": {"s": {"sha256_float64_le": f"{i:064x}", "samples": 8}},
                "checks": [{"metric": "m", "measured": {"value": 1.0 + i, "value_status": "finite"},
                            "expected": {"value": None, "value_status": "unavailable"}, "verdict": "PASS"}]}
    return {"results": [case(i) for i in range(3)]}


def test_m23_cs8_r17_01_comparator_detects_every_single_change():
    """M23-CS8-R17-01. Quantity: case sets. PASS iff identical -> 3 identical, 0 differing; a changed verdict, a changed
    measured value, a changed stimulus hash and a removed case are each reported for exactly that case."""
    base = _report()
    res = C.compare(base, copy.deepcopy(base))
    assert res["identical_cases"] == 3 and not res["differing_cases"] and res["checks"] == {"base": 3, "new": 3}
    for mutate, field in ((lambda r: r["results"][0].update(verdict="FAIL"), "verdict"),
                          (lambda r: r["results"][1]["checks"][0]["measured"].update(value=2.5), "checks"),
                          (lambda r: r["results"][2]["stimulus_artifacts"]["s"].update(sha256_float64_le="0" * 64),
                           "stimulus_hashes")):
        new = copy.deepcopy(base)
        mutate(new)
        res = C.compare(base, new)
        assert res["identical_cases"] == 2 and list(res["differing_cases"].values()) == [[field]]
    new = copy.deepcopy(base)
    new["results"].pop()
    assert C.compare(base, new)["cases_only_in_base"] == ["LAB-X-002"]
