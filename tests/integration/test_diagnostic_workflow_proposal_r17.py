"""Proposed platform-diagnostic workflow (round 17 direction s11, R4-CI): input validation and static safety.

Stable IDs CI-DIAG-R17-01..02. Deterministic, no network. References: the direction's requirements (manual platform
selection, targeted selection, one platform, diagnostic-only, no evidence promotion, no replacement of binding
validation, no shell injection through inputs, existing workflows unchanged). PASS iff every assertion holds.
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
yaml = pytest.importorskip("yaml")
_spec = importlib.util.spec_from_file_location("diagnostic_inputs", REPO / "scripts/review/diagnostic_inputs.py")
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)
PROPOSAL = REPO / "docs/ci/proposed/m1-diagnostic.yml"
GOOD = "tests/analytic/test_m2_3_cs8_lab_regression_r17.py::test_m23_cs8_r17_01_comparator_detects_every_single_change"


def test_ci_diag_r17_01_inputs_are_validated_and_hostile_values_refused():
    """CI-DIAG-R17-01. PASS iff valid node IDs pass unchanged and every hostile or malformed value is refused: shell
    metacharacters, command substitution, options, paths outside tests/, missing files, too many IDs, unknown
    platform, non-ASCII."""
    assert D.validate("windows-x64", f"{GOOD} tests/analytic/test_m2_7_m2_10_questions_r17.py") == [
        GOOD, "tests/analytic/test_m2_7_m2_10_questions_r17.py"]
    hostile = ["tests/x.py; rm -rf /", "$(curl evil)", "`id`", "-k anything", "--rootdir=/", "../etc/passwd.py",
               "tests/../../x.py", "tests/does_not_exist.py", "tests/analytic/test_m2_3_cs8_lab_regression_r17.py|sh",
               " ".join([GOOD] * 21), "tests/analytic/tëst.py", "", "tests/a.py::t[$(x)]"]
    for value in hostile:
        with pytest.raises(D.InputRefused):
            D.validate("linux-x64", value)
    with pytest.raises(D.InputRefused):
        D.validate("linux-x64; id", GOOD)


def test_ci_diag_r17_02_workflow_is_manual_read_only_diagnostic_and_never_expands_inputs_in_shell():
    """CI-DIAG-R17-02. PASS iff the proposal is not active (not under .github/workflows), parses, triggers only on
    workflow_dispatch with a choice platform, has read-only permissions and no evidence or comparison job, never
    writes `${{ inputs.` or `${{ github.event.inputs.` inside a `run:` block, pins every action to a full SHA used by
    m1-core, and m1-core itself has no diagnostic input (existing behaviour unchanged)."""
    assert not (REPO / ".github/workflows/m1-diagnostic.yml").exists()
    wf = yaml.safe_load(PROPOSAL.read_text(encoding="utf-8"))
    assert set(wf[True]) == {"workflow_dispatch"}
    assert wf[True]["workflow_dispatch"]["inputs"]["platform"]["options"] == list(D.PLATFORMS)
    assert wf["permissions"] == {"contents": "read"}
    assert list(wf["jobs"]) == ["diagnostic"]
    steps = wf["jobs"]["diagnostic"]["steps"]
    for st in steps:
        run = st.get("run", "")
        assert not re.search(r"\$\{\{[^}]*inputs\.", run), st.get("name")
    uses = [st["uses"] for st in steps if "uses" in st]
    core = (REPO / ".github/workflows/m1-ci.yml").read_text(encoding="utf-8")
    assert uses and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u) and u in core for u in uses)
    assert "diagnostic" not in core.lower()
