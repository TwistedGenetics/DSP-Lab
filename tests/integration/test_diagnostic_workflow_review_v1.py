"""Diagnostic workflow review at V1.0 (V1.0 direction s9): CI-DIAG-V1-03. The proposal stays inactive; this checks
the one change made by the review: the free-text reason is validated too, so it cannot close the code fence it is
printed in. The workflow file is still only a proposal under docs/ci/proposed/ (no .github/workflows/m1-diagnostic.yml).
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("diag_inputs_v1", REPO / "scripts/review/diagnostic_inputs.py")
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)
GOOD = "tests/integration/test_m2_5_cpu_ceiling.py::test_crl_s4_profiles"


def test_ci_diag_v1_03_reason_is_validated_and_the_workflow_stays_inactive(tmp_path):
    """CI-DIAG-V1-03. PASS iff a plain reason is accepted; an empty or over-long reason, one with a backtick, a
    newline, another control character or non-ASCII text is refused; main() refuses (exit 2) and writes no
    selection when the reason is hostile; and no diagnostic workflow is active."""
    assert D.validate_reason("CRL-T1..T6 on Windows (V1.0 s5)") == "CRL-T1..T6 on Windows (V1.0 s5)"
    for bad in ("", "x" * 201, "```\n# injected", "a`b", "line\nbreak", "tab\there", "café"):
        with pytest.raises(D.InputRefused):
            D.validate_reason(bad)
    out = tmp_path / "sel.txt"
    env = {**os.environ, "DIAG_PLATFORM": "linux-x64", "DIAG_TESTS": GOOD, "DIAG_REASON": "```\n# x"}
    r = subprocess.run([sys.executable, str(REPO / "scripts/review/diagnostic_inputs.py"), "--out", str(out)],
                       env=env, capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 2 and not out.exists()
    env["DIAG_REASON"] = "targeted Windows check"
    r = subprocess.run([sys.executable, str(REPO / "scripts/review/diagnostic_inputs.py"), "--out", str(out)],
                       env=env, capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0 and out.read_text().split() == [GOOD]
    assert not (REPO / ".github/workflows/m1-diagnostic.yml").exists()
