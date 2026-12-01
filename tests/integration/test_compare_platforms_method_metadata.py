"""M2.1 maintenance V-2 (review document 11 section 4.2, decision Q-2): the comparator cross-checks method
revisions within each evidence directory - environment.json, the report registry, the method fields embedded in
results and the committed run manifest - before any comparison.

Positive fixtures are committed CI evidence (with and without a run manifest, current and legacy schema). Negative
fixtures are copies with exactly one defect. The mutation test disables the guard and shows the defects pass, so
each negative test depends on it."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from test_compare_platforms import PLATFORMS, REPO, _codes, _edit_report, _module, assert_rejected

CURRENT = REPO / "ci-evidence" / "run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b"
BASELINE = REPO / "ci-evidence" / "run-46544972242-7349a3cfeae556eaab136eb15af413d25dab8e02"
LEGACY = REPO / "ci-evidence" / "run-46443199131-614ab9054a2ce95536d663688dadac5842984917"
PRE_REGISTRY = REPO / "ci-evidence" / "run-46461359176-fc6cf25e823c71c442b27934051f2e9a8fc2b979"


@pytest.fixture()
def cp():
    return _module()


def _dirs(run: Path) -> list[Path]:
    return [run / p for p in PLATFORMS]


def _copy_run(tmp_path: Path, src: Path = CURRENT, manifest: bool = True) -> list[Path]:
    """Copy the platform directories (and, if wanted, the run manifest beside them)."""
    dst = tmp_path / src.name
    for p in PLATFORMS:
        shutil.copytree(src / p, dst / p)
    if manifest:
        shutil.copy2(src / "MANIFEST.json", dst / "MANIFEST.json")
    return _dirs(dst)


def _edit_env(d: Path, fn) -> None:
    p = d / "environment.json"
    env = json.loads(p.read_text(encoding="utf-8"))
    fn(env)
    p.write_text(json.dumps(env, indent=2), encoding="utf-8")


def _set(key: str, value):
    return lambda reg: reg.__setitem__(key, value)


# ------------------------------------------------------------------ positive

@pytest.mark.parametrize("run", [CURRENT, BASELINE], ids=["current-with-manifest", "m2.1-baseline-with-manifest"])
def test_committed_evidence_with_manifest_is_consistent(cp, run):
    rc, out = cp.run([str(d) for d in _dirs(run)])
    assert rc == 0, out.get("problems")
    assert not any("V-2" in n for n in out["notes"])


def test_crlf_checkout_of_committed_evidence_is_consistent(cp, tmp_path):
    """Regression (CI run 46640883585, Windows): git autocrlf turns LF into CRLF in the checked-out evidence; the
    manifest hashes were computed on LF content, so the comparison normalises CRLF to LF before hashing."""
    dirs = _copy_run(tmp_path)
    for d in dirs:
        for name in ("environment.json", "validate-lab.json"):
            p = d / name
            p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 0, out.get("problems")


def test_evidence_without_manifest_is_checked_without_it(cp, tmp_path):
    rc, out = cp.run([str(d) for d in _copy_run(tmp_path, manifest=False)])
    assert rc == 0, out.get("problems")


def test_legacy_evidence_keeps_its_handling_and_is_noted(cp):
    rc, out = cp.run([str(d) for d in _dirs(LEGACY)], allow_legacy=True, legacy_config="1.0.0")
    assert rc == 0, out.get("problems")
    assert any("legacy evidence" in n for n in out["notes"]) and any("no file hashes" in n for n in out["notes"])
    rc, out = cp.run([str(d) for d in _dirs(PRE_REGISTRY)])
    assert rc == 0, out.get("problems")
    assert any("Method metadata (V-2)" in n for n in out["notes"])


# ------------------------------------------------------------------ negative

def test_environment_revision_mismatch_is_rejected(cp, tmp_path):
    """The defect of the retrospective package (transfer.h-estimate 4 -> 3 in one environment.json)."""
    dirs = _copy_run(tmp_path, manifest=False)
    _edit_env(dirs[1], lambda e: e["analyzer_methods"].__setitem__("transfer.h-estimate", 3))
    out = assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")
    assert any("transfer.h-estimate" in p["message"] for p in out["problems"])


def test_report_revision_mismatch_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path, manifest=False)
    _edit_report(dirs[2], lambda r: r["environment"]["analyzer_methods"].__setitem__("impulse.response", 2))
    assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")


@pytest.mark.parametrize("where", ["environment", "report"])
def test_registry_missing_on_one_side_is_rejected(cp, tmp_path, where):
    dirs = _copy_run(tmp_path, manifest=False)
    if where == "environment":
        _edit_env(dirs[0], lambda e: e.pop("analyzer_methods"))
    else:
        _edit_report(dirs[0], lambda r: r["environment"].pop("analyzer_methods"))
    assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")


def test_extra_method_in_one_registry_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path, manifest=False)
    _edit_env(dirs[0], lambda e: e["analyzer_methods"].__setitem__("transfer.unknown", 1))
    assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")


def test_duplicate_identifier_in_environment_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path, manifest=False)
    p = dirs[1] / "environment.json"
    text = p.read_text(encoding="utf-8")
    # JSON parsers keep the last duplicate silently; the first entry here is the true revision, the last a stale one
    text = text.replace('"transfer.h-estimate": 4', '"transfer.h-estimate": 4, "transfer.h-estimate": 4', 1)
    assert text.count('"transfer.h-estimate"') == 2
    p.write_text(text, encoding="utf-8")
    out = assert_rejected(cp, dirs, "METHOD_REGISTRY_INVALID")
    assert any("more than once" in q["message"] for q in out["problems"])


def test_duplicate_embedded_identifier_with_different_revisions_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path, src=LEGACY, manifest=False)

    def dup(r):
        res = next(x for x in r["results"] if x["test_id"] == "LAB-THD-001")
        res["measurements"]["distortion_copy"] = {**res["measurements"]["distortion"], "method_revision": 2}
    _edit_report(dirs[0], dup)
    out = assert_rejected(cp, dirs, "METHOD_REGISTRY_INVALID", allow_legacy=True, legacy_config="1.0.0")
    assert any("several revisions" in q["message"] for q in out["problems"])


@pytest.mark.parametrize("value", [0, -1, "4", 4.0, True, None], ids=["zero", "negative", "string", "float", "bool",
                                                                      "null"])
def test_unsupported_revision_is_rejected(cp, tmp_path, value):
    dirs = _copy_run(tmp_path, manifest=False)
    for d in dirs:   # the same in both files of every directory, so only the revision itself is wrong
        _edit_env(d, lambda e: e["analyzer_methods"].__setitem__("levels", value))
        _edit_report(d, lambda r: r["environment"]["analyzer_methods"].__setitem__("levels", value))
    assert_rejected(cp, dirs, "METHOD_REGISTRY_INVALID")


def test_unsupported_embedded_revision_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path, manifest=False)
    for d in dirs:
        _edit_report(d, lambda r: next(x for x in r["results"] if x["test_id"] == "LAB-THD-001")
                     ["measurements"]["distortion"].__setitem__("method_revision", 0))
    assert_rejected(cp, dirs, "METHOD_REGISTRY_INVALID")


def test_embedded_revision_disagreeing_with_the_registry_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path, manifest=False)
    for d in dirs:   # every platform alike, so the cross-platform method guard alone would accept it
        _edit_report(d, lambda r: next(x for x in r["results"] if x["test_id"] == "LAB-THD-001")
                     ["measurements"]["distortion"].__setitem__("method_revision", 2))
    out = assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")
    assert "METHOD_REVISION_MISMATCH" not in _codes(out)


def test_environment_edited_after_the_run_manifest_is_rejected(cp, tmp_path):
    """Same revision in both files, but environment.json no longer matches the committed manifest."""
    dirs = _copy_run(tmp_path)
    _edit_env(dirs[0], lambda e: e.update(note="edited after the run"))
    out = assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")
    assert any("differs from the run manifest" in q["message"] for q in out["problems"])


def test_manifest_commit_mismatch_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path)
    m = dirs[0].parent / "MANIFEST.json"
    data = json.loads(m.read_text(encoding="utf-8"))
    data["sha"] = "0" * 40
    m.write_text(json.dumps(data), encoding="utf-8")
    assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")


def test_manifest_method_registry_mismatch_is_rejected(cp, tmp_path):
    dirs = _copy_run(tmp_path)
    m = dirs[0].parent / "MANIFEST.json"
    data = json.loads(m.read_text(encoding="utf-8"))
    env = json.loads((dirs[0] / "environment.json").read_text(encoding="utf-8"))
    data["analyzer_methods"] = {p: dict(env["analyzer_methods"]) for p in PLATFORMS}
    data["analyzer_methods"][PLATFORMS[0]]["transfer.h-estimate"] = 3
    m.write_text(json.dumps(data), encoding="utf-8")
    out = assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")
    assert any("run manifest records different method revisions" in q["message"] for q in out["problems"])
    data["analyzer_methods"][PLATFORMS[0]]["transfer.h-estimate"] = 4
    m.write_text(json.dumps(data), encoding="utf-8")
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 0, out.get("problems")


# ------------------------------------------------------------------ mutation

def test_disabling_the_method_metadata_guard_lets_the_defects_through(cp, tmp_path, monkeypatch):
    dirs = _copy_run(tmp_path, manifest=False)
    _edit_env(dirs[1], lambda e: e["analyzer_methods"].__setitem__("transfer.h-estimate", 3))
    assert_rejected(cp, dirs, "METHOD_METADATA_INCONSISTENT")
    monkeypatch.setattr(cp, "GUARDS", [(n, g) for n, g in cp.GUARDS if n != "method_metadata"])
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 0 and "METHOD_METADATA_INCONSISTENT" not in _codes(out)
