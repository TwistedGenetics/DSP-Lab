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
    """CI-DIAG-R17-02. Text checks (no YAML parser: PyYAML is not a pinned dependency). PASS iff the proposal is not
    active (not under .github/workflows); its only trigger is workflow_dispatch with a choice platform of the three;
    permissions are exactly contents: read with no write anywhere; it has one job and no evidence or comparison job;
    every `${{ ... inputs. ... }}` expression sits on an allow-listed non-shell line (name, runs-on, concurrency group,
    the three DIAG_* environment entries, the artifact name), so none is expanded inside a `run:` script; every action
    is pinned to a full SHA that m1-core already uses; and m1-core has no diagnostic input (behaviour unchanged)."""
    assert not (REPO / ".github/workflows/m1-diagnostic.yml").exists()
    text = PROPOSAL.read_text(encoding="utf-8")
    lines = text.splitlines()
    top = [ln for ln in lines if re.match(r"^[A-Za-z]", ln)]
    assert top == ["name: m1-diagnostic", "on:", "permissions:", "concurrency:", "jobs:"]
    on_block = text[text.index("\non:\n"):text.index("\npermissions:\n")]
    assert re.findall(r"^  ([a-z_]+):", on_block, re.M) == ["workflow_dispatch"]
    assert "options: [linux-x64, macos-arm64, windows-x64]" in on_block and list(D.PLATFORMS) == [
        "linux-x64", "macos-arm64", "windows-x64"]
    assert "permissions:\n  contents: read\n" in text and "write" not in text.replace("write_text", "")
    jobs_block = text[text.index("\njobs:\n"):]
    assert re.findall(r"^  ([A-Za-z_-]+):$", jobs_block, re.M) == ["diagnostic"]
    allowed = ("name:", "runs-on:", "group:", "DIAG_PLATFORM:", "DIAG_TESTS:", "DIAG_REASON:")
    for ln in lines:
        if re.search(r"\$\{\{[^}]*inputs\.", ln):
            assert ln.strip().startswith(allowed), ln
    core = (REPO / ".github/workflows/m1-ci.yml").read_text(encoding="utf-8")
    uses = re.findall(r"uses: ([\w./-]+@[0-9a-f]+)", text)
    assert uses and all(re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", u) and u in core for u in uses)
    assert "diagnostic" not in core.lower()
