"""The accepted M2.1 baseline is immutable and its evidence is preserved
(M2.1 acceptance and M2.2 authorisation, 2026-12-01, sections 1 and 8).

docs/governance/baselines/M2_1_BASELINE_MANIFEST.json pins the baseline to
commit 7e20703 (implementation 7349a3c, CI run 46544972242) and records the
SHA-256 of every evidence file (CI evidence, results, reports, archived
reviews) as stored at that commit. These tests fail if the manifest itself, or
any file it lists, is changed or removed, so historical evidence cannot be
overwritten silently. Hashes are of LF-normalised content (Windows autocrlf).
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from dsp_lab import config

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "docs" / "governance" / "baselines" / "M2_1_BASELINE_MANIFEST.json"
# Frozen: SHA-256 (LF-normalised) of the manifest as written when the baseline was established.
MANIFEST_SHA256_LF = "81211580e68728595619400f85005c54996fd24e6217249671f4d69d7866380b"
BASELINE_COMMIT = "7e2070371702822b2221e01a7bb9db6dc348d028"
IMPLEMENTATION_COMMIT = "7349a3cfeae556eaab136eb15af413d25dab8e02"


def _lf_sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_is_unchanged():
    assert _lf_sha256(MANIFEST) == MANIFEST_SHA256_LF


def test_manifest_identifies_the_accepted_baseline():
    m = _manifest()
    assert m["baseline_id"] == "DSP-LAB-M2.1-BASELINE"
    assert m["commit"] == BASELINE_COMMIT
    assert m["implementation_commit"] == IMPLEMENTATION_COMMIT
    assert m["ci_run"]["id"] == "46544972242"
    # The report commit changed no source: the baseline's src tree is the implementation's.
    assert m["baseline_source_tree"] == m["implementation_source_tree"]
    assert m["measurement_configurations"]["default"] == "4.0.0"
    for label, r in m["platform_results"].items():
        assert (r["cases"], r["cases_pass"], r["checks"], r["checks_pass"]) == (117, 117, 884, 884), label
        assert r["measurement_config"]["version"] == "4.0.0", label
        assert r["lab_revision"] == IMPLEMENTATION_COMMIT, label
    assert sorted(m["platform_results"]) == ["linux-x64", "macos-arm64", "windows-x64"]


def test_every_baseline_evidence_file_is_preserved():
    m = _manifest()
    assert len(m["files"]) == 636
    missing = [f["path"] for f in m["files"] if not (REPO / f["path"]).is_file()]
    changed = [f["path"] for f in m["files"]
               if (REPO / f["path"]).is_file() and _lf_sha256(REPO / f["path"]) != f["sha256_lf"]]
    assert missing == [] and changed == []


def test_baseline_configurations_are_still_released_unchanged():
    released = {e["version"]: e["sha256"] for e in config.read_index()["versions"]}
    for version, digest in _manifest()["measurement_configurations"]["versions"].items():
        assert released[version] == digest
        assert config.load(version).sha256 == digest


def test_baseline_commit_and_tree_match_git_history_when_available():
    m = _manifest()
    try:
        tree = subprocess.run(["git", "rev-parse", f"{m['commit']}^{{tree}}"], cwd=REPO, capture_output=True,
                              text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git is not available")
    if tree.returncode != 0:
        pytest.skip("baseline commit not in this clone's history (shallow checkout)")
    assert tree.stdout.strip() == m["tree"]
    src = subprocess.run(["git", "rev-parse", f"{m['implementation_commit']}:src"], cwd=REPO, capture_output=True,
                         text=True, timeout=30)
    assert src.returncode == 0 and src.stdout.strip() == m["implementation_source_tree"]
