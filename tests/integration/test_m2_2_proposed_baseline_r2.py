"""Regenerated proposed M2.2 baseline, revision 2 (checkpoint 17, section 1).

The revision-2 manifest (docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed-r2.json) includes the production
measurement-validity gate enforcement. Revision 1 is preserved byte-identical and keeps its own tests
(tests/integration/test_m2_2_proposed_baseline.py). These tests protect revision 2's evidence the same way: every
listed file must stay unchanged at the committed head.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
R2 = REPO / "docs" / "governance" / "baselines" / "M2_2_BASELINE_MANIFEST.proposed-r2.json"
R1 = REPO / "docs" / "governance" / "baselines" / "M2_2_BASELINE_MANIFEST.proposed.json"
_spec = importlib.util.spec_from_file_location("baseline_manifest_r2t", REPO / "scripts" / "review" /
                                               "baseline_manifest.py")
BM = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BM)


def _m() -> dict:
    return json.loads(R2.read_text(encoding="utf-8"))


def test_revision_2_is_a_proposal_including_the_gate_enforcement():
    """LAB-BL22R2-001: proposal only (no acceptance, tag not created); 7.0.0 candidate, 4.0.0 default; implementation
    source tree equals the baseline source tree; the gate enforcement and its demonstration are recorded and every
    expected outcome was met on a clean tree."""
    m = _m()
    s = m["m2_2"]
    assert m["status"] == "proposed" and m["accepted_by"] is None and s["revision"] == 2
    assert s["proposed_tag"]["status"].startswith("proposed only; not created")
    assert s["candidate_configuration"]["version"] == "7.0.0"
    assert s["candidate_configuration"]["sha256"] == "c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016"
    assert s["candidate_configuration"]["default_configuration"] == "4.0.0"
    assert m["implementation_source_tree"] == m["baseline_source_tree"]
    d = s["gate_enforcement"]["demonstration"]
    assert d["all_expected_outcomes_met"] and d["working_tree_clean"] and all(d["expected_outcomes_met"].values())
    assert len(s["gate_enforcement"]["paths_enforced"]) == 5


def test_revision_1_is_preserved_byte_identical():
    """LAB-BL22R2-002: the superseded proposal is unchanged (file SHA-256 at HEAD equals the one recorded). The hash is
    of the content with CRLF normalised to LF (the manifests' hash rule, baseline_manifest.lf_sha256), so it verifies
    on a Windows checkout with git autocrlf; the committed file has LF endings, so the recorded value is unchanged."""
    sup = _m()["m2_2"]["supersedes"]
    assert sup["path"] == "docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json"
    assert BM.lf_sha256(R1.read_bytes()) == sup["file_sha256"]
    crlf = R1.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")   # the Windows checkout, on every platform
    assert BM.lf_sha256(crlf) == sup["file_sha256"]
    assert sup["baseline_commit"] == "92e0fffdbe52c64dbeeb52ce9d0f8b8f2064e09c"


def test_frozen_sources_heldout_and_open_findings():
    """LAB-BL22R2-003: the nine frozen sources match FROZEN.json at the baseline commit; the held-out result is the same
    file as in revision 1 (not rerun) with all 14 criteria PASS; F-M2.2-C1 stays open and scope-restricted; A1/A2 are
    recorded as corrected with their original failing evidence preserved."""
    s = _m()["m2_2"]
    r1 = json.loads(R1.read_text(encoding="utf-8"))["m2_2"]
    assert s["frozen_source_verification"]["all_match"] and len(s["frozen_source_verification"]["files"]) == 9
    assert s["statistical_results"]["heldout"]["sha256_lf"] == r1["statistical_results"]["heldout"]["sha256_lf"]
    assert s["statistical_results"]["heldout"]["seed_root"] == r1["statistical_results"]["heldout"]["seed_root"]
    assert set(s["statistical_results"]["heldout"]["verdicts"].values()) == {"PASS"}
    assert s["open_findings"]["F-M2.2-C1"]["enforced_scope"].startswith("OUTSIDE_VALIDATED_BANDWIDTH")
    assert s["open_findings"]["F-M2.1-A1"]["status"].startswith("corrected")
    assert "docs/reports/M2_1_MAINTENANCE_ADDENDUM.md" in s["m2_1_corrections"]["original_failing_evidence_preserved"]


def test_platform_results_of_the_binding_run():
    """LAB-BL22R2-004: CI run 46786927017 passed every case and check on the three platforms."""
    m = _m()
    assert m["ci_run"]["id"] == "46786927017"
    assert set(m["platform_results"]) == {"linux-x64", "macos-arm64", "windows-x64"}
    for p in m["platform_results"].values():
        assert p["cases"] == p["cases_pass"] == 146 and p["checks"] == p["checks_pass"] == 1291


@pytest.mark.parametrize("section", ["files", "fixtures", "enforcement"])
def test_every_listed_file_is_unchanged(section):
    """LAB-BL22R2-005: every evidence file, retained fixture and enforcement file listed in revision 2 is present and
    unchanged at the committed head (LF-normalised SHA-256). Enforcement source files may change only in a new,
    reviewed baseline revision."""
    m = _m()
    s = m["m2_2"]
    if section == "files":
        entries = m["files"]
    elif section == "fixtures":
        entries = [{"path": f["path"], "sha256_lf": f["sha256_lf"]} for f in s["retained_fixtures"]["files"]]
    else:
        entries = [{"path": f["path"], "sha256_lf": f["sha256_lf"]} for f in s["gate_enforcement"]["files"].values()]
    assert entries
    assert BM.check_files({"files": entries}) == []
