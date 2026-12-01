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
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

from dsp_lab import config

_spec = importlib.util.spec_from_file_location(
    "baseline_manifest", Path(__file__).resolve().parents[2] / "scripts" / "review" / "baseline_manifest.py")
BM = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BM)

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


def _git_ok(root: Path) -> bool:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def test_every_baseline_evidence_file_is_preserved():
    """Checks the committed content (HEAD) when git is available, else the working tree. CI writes its own run
    output into results/m1/<platform-tag>/ of its workspace (LAB-M2-015); that output is never committed."""
    m = _manifest()
    assert len(m["files"]) == 636
    assert BM.check_files(m, "head" if _git_ok(REPO) else "worktree", REPO) == []


def test_lab_m2_015_preservation_check_reads_commits_not_ci_output(tmp_path):
    """Regression for LAB-M2-015: on Linux CI, scripts/run_m1_checks.sh writes environment.json, pip-freeze.txt and
    pytest.log into results/m1/linux-x86_64/ - a directory of committed evidence - before pytest finishes, and the
    working-tree check reported the run's own output as changed evidence. The HEAD check must ignore uncommitted
    workspace output but still detect a committed change or removal."""
    if not _git_ok(REPO):
        pytest.skip("git is not available")
    git = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)  # noqa: E731
    git("init", "-q")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    ev = tmp_path / "results" / "m1" / "linux-x86_64"
    ev.mkdir(parents=True)
    (ev / "environment.json").write_bytes(b"{}\r\n")
    (ev / "pytest.log").write_bytes(b"1 passed\n")
    git("add", "-A")
    git("commit", "-q", "-m", "evidence")
    m = {"files": [{"path": "results/m1/linux-x86_64/environment.json", "sha256_lf": BM.lf_sha256(b"{}\n")},
                   {"path": "results/m1/linux-x86_64/pytest.log", "sha256_lf": BM.lf_sha256(b"1 passed\n")}]}
    assert BM.check_files(m, "head", tmp_path) == [] and BM.check_files(m, "worktree", tmp_path) == []
    (ev / "environment.json").write_text('{"ci": true}')            # CI workspace output, not committed
    assert BM.check_files(m, "head", tmp_path) == []
    assert BM.check_files(m, "worktree", tmp_path) == ["changed: results/m1/linux-x86_64/environment.json"]
    git("commit", "-q", "-am", "overwrite")                         # a committed change is detected
    git("rm", "-q", "results/m1/linux-x86_64/pytest.log")
    git("commit", "-q", "-m", "remove")
    assert BM.check_files(m, "head", tmp_path) == ["changed: results/m1/linux-x86_64/environment.json",
                                                    "missing: results/m1/linux-x86_64/pytest.log"]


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
