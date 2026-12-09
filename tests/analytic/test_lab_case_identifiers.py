"""Every registered lab case identifier matches the report schema's pattern (fast guard).

Regression for round 9: two M2.4 heritage cases were registered as LAB-RS-H02 and LAB-RS-H03; validate-lab passed, and
only the schema validation of the full report (a slow integration test) rejected them."""
from __future__ import annotations

import json
import pathlib
import re

import dsp_lab.runner.cases  # noqa: F401  (registration by import)
import dsp_lab.runner.cases_m2_1  # noqa: F401
import dsp_lab.runner.cases_m2_1_ca  # noqa: F401
from dsp_lab.runner import framework

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _ids() -> list[str]:
    reg = getattr(framework, "REGISTRY", None) or getattr(framework, "_REGISTRY", None) or getattr(framework, "CASES", None)
    assert reg, "case registry not found"
    return [c if isinstance(c, str) else getattr(c, "id", getattr(c, "case_id", None)) for c in (reg.keys() if hasattr(reg, "keys") else reg)]


def _patterns() -> list[str]:
    found = []
    for f in sorted((ROOT / "schemas").rglob("*.json")):
        found += re.findall(r'"pattern"\s*:\s*"(\^\(LAB-[^"]+)"', f.read_text(encoding="utf-8"))
    return [json.loads(f'"{p}"') for p in found]


def test_registered_case_identifiers_match_the_report_schema():
    ids, pats = _ids(), _patterns()
    assert len(ids) >= 198 and all(isinstance(i, str) for i in ids) and len(set(ids)) == len(ids)
    assert pats, "no case-identifier pattern found in the schemas"
    for p in pats:
        bad = [i for i in ids if not re.match(p, i)]
        assert not bad, (p, bad)


def test_the_guard_rejects_the_round_9_identifiers():
    for p in _patterns():
        assert not re.match(p, "LAB-RS-H02") and re.match(p, "LAB-RSH-002")
