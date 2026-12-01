"""The PROPOSED M2.2 baseline manifest (review document 13 section 11; not accepted, tag not created).

docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json pins the proposed baseline commit and the SHA-256 of
every evidence file and retained fixture as stored at that commit (scripts/review/m2_2_baseline_manifest.py, which uses
the M2.1 methodology of scripts/review/baseline_manifest.py unchanged). These tests fail if a listed file changes or
disappears, so the evidence submitted for acceptance cannot be overwritten silently, and they check that the manifest
claims no acceptance. If the owner asks for a new proposal, the manifest is regenerated, not edited.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "docs" / "governance" / "baselines" / "M2_2_BASELINE_MANIFEST.proposed.json"
_spec = importlib.util.spec_from_file_location("baseline_manifest_t22", REPO / "scripts" / "review" / "baseline_manifest.py")
BM = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BM)


def _m() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_is_a_proposal_only():
    """LAB-BL22-001: status proposed, no acceptance recorded, tag proposed and not created by the implementer."""
    m = _m()
    assert m["schema"] == BM.SCHEMA and m["baseline_id"] == "DSP-LAB-M2.2-BASELINE"
    assert m["status"] == "proposed" and m["accepted_by"] is None
    assert m["m2_2"]["proposed_tag"]["name"] == "m2.2-baseline"
    assert m["m2_2"]["proposed_tag"]["status"].startswith("proposed only; not created")
    assert m["m2_2"]["candidate_configuration"]["version"] == "7.0.0"
    assert m["m2_2"]["candidate_configuration"]["sha256"] == \
        "c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016"
    assert m["m2_2"]["candidate_configuration"]["default_configuration"] == "4.0.0"


def test_manifest_records_the_closure_evidence():
    """LAB-BL22-002: all 14 held-out criteria PASS, 10 of 10 mutations exposed, open findings listed, every platform
    of the CI run passed every case."""
    m = _m()["m2_2"]
    assert set(m["statistical_results"]["heldout"]["verdicts"].values()) == {"PASS"}
    assert len(m["statistical_results"]["heldout"]["verdicts"]) == 14
    assert m["mutation_evidence"]["exposed"] == m["mutation_evidence"]["mutations"] == 10
    assert set(m["open_findings"]) == {"F-M2.2-C1", "F-M2.1-A1", "F-M2.1-A2"}
    plats = _m()["platform_results"]
    assert set(plats) == {"linux-x64", "macos-arm64", "windows-x64"}
    for p in plats.values():
        assert p["cases"] == p["cases_pass"] and p["checks"] == p["checks_pass"]


@pytest.mark.parametrize("section", ["files", "fixtures"])
def test_every_listed_file_is_unchanged(section):
    """LAB-BL22-003: every evidence file and retained fixture listed is present and unchanged (LF-normalised SHA-256,
    committed content)."""
    m = _m()
    entries = m["files"] if section == "files" else [
        {"path": f["path"], "sha256_lf": f["sha256_lf"]} for f in m["m2_2"]["retained_fixtures"]["files"]]
    assert entries
    assert BM.check_files({"files": entries}) == []


def test_m1_and_m2_1_manifests_untouched():
    """LAB-BL22-004: the M2.1 baseline manifest is not among the files changed by the proposal (its own frozen hash is
    checked by tests/integration/test_m2_1_baseline.py)."""
    m = _m()
    assert "docs/governance/baselines/M2_1_BASELINE_MANIFEST.json" not in {f["path"] for f in m["files"]}
    assert (REPO / "docs" / "governance" / "baselines" / "M2_1_BASELINE_MANIFEST.json").is_file()
