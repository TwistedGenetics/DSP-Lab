"""Every negative lab fixture (LAB-*-Nxx) must PASS, i.e. the analyzer must
detect the deliberate defect: raise the expected ERROR code, or quantify the
defect correctly and have the draft policy classify it as FAIL."""

import pytest

from dsp_lab.runner import cases  # noqa: F401
from dsp_lab.runner.framework import REGISTRY, run_case

NEGATIVE = [c for c in REGISTRY if c.kind == "negative"]


def test_negative_fixtures_cover_every_area():
    areas = {c.area for c in NEGATIVE}
    assert {"INT", "LVL", "FRQ", "THD", "LAT", "IO"} <= areas


@pytest.mark.parametrize("spec", NEGATIVE, ids=[c.case_id for c in NEGATIVE])
def test_negative_case_detects_defect(spec):
    result = run_case(spec)
    detail = "\n".join(f"{c['verdict']}: {c['metric']}: {c['reason']}" for c in result["checks"]
                       if c["verdict"] != "PASS")
    assert result["verdict"] == "PASS", (result.get("error") or {}).get("traceback", "") + detail
