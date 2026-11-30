"""Every analytic lab case (LAB-*-NNN) must PASS against its independent reference."""

import pytest

from dsp_lab.runner import cases  # noqa: F401  (registers cases)
from dsp_lab.runner.framework import REGISTRY, run_case

ANALYTIC = [c for c in REGISTRY if c.kind == "analytic"]


def _explain(result):
    lines = [f"{result['test_id']} -> {result['verdict']}"]
    if result.get("error"):
        lines.append(result["error"].get("traceback") or result["error"]["message"])
    for c in result["checks"]:
        if c["verdict"] != "PASS":
            lines.append(f"  {c['verdict']}: {c['metric']}: {c['reason']}")
    return "\n".join(lines)


def test_registry_has_stable_unique_ids():
    ids = [c.case_id for c in REGISTRY]
    assert len(ids) == len(set(ids))
    assert len(ANALYTIC) >= 25


@pytest.mark.parametrize("spec", ANALYTIC, ids=[c.case_id for c in ANALYTIC])
def test_analytic_case_passes(spec):
    result = run_case(spec)
    assert result["verdict"] == "PASS", _explain(result)
    assert result["checks"], "a case without checks can never pass"
    for c in result["checks"]:
        assert c["tolerance"]["justification"], "every tolerance carries a justification"
