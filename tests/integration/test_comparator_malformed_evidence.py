"""Evidence-comparator robustness (F-M2.1-A1 and F-M2.1-A2, corrected under review document 16 section 19 step 4).

Every malformed input is a coded rejection with exit status 2, never an uncaught exception and never status 1 (which
means a compatible comparison that disagrees): duplicate keys anywhere (DUPLICATE_KEY naming the file and field), wrong
types, nulls and wrong array or object structures in the evidence files (MALFORMED_EVIDENCE naming the field), an
invalid report (INVALID_REPORT, after which no other guard reads it), and any unexpected exception (INTERNAL_ERROR).
The exploratory type sweep over every field path (scripts/review/comparator_field_sweep.py) is recorded in
results/m2.1/maintenance/comparator_field_sweep.json (before the last fixes) and comparator_field_sweep_final.json
(1055 comparisons, all rejected with exit 2, none INTERNAL_ERROR).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from test_compare_platforms import PLATFORMS, REPO, _codes, _module

CURRENT = REPO / "ci-evidence" / "run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b"


@pytest.fixture(scope="module")
def cp():
    return _module()


def _copy(tmp: Path, manifest: bool = True) -> list[Path]:
    dst = tmp / CURRENT.name
    for p in PLATFORMS:
        shutil.copytree(CURRENT / p, dst / p)
    if manifest:
        shutil.copy2(CURRENT / "MANIFEST.json", dst / "MANIFEST.json")
    return [dst / p for p in PLATFORMS]


def _edit(path: Path, fn) -> None:
    obj = json.loads(path.read_text(encoding="utf-8"))
    obj = fn(obj)
    path.write_text(json.dumps(obj, indent=1), encoding="utf-8")


def _set(path_keys: tuple, value):
    def fn(o):
        if not path_keys:
            return value
        t = o
        for k in path_keys[:-1]:
            t = t[k]
        t[path_keys[-1]] = value
        return o
    return fn


def _rejected(cp, dirs, code: str, field: str | None = None) -> dict:
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2, (rc, out.get("status"), out.get("problems"))
    assert code in _codes(out), _codes(out)
    assert "INTERNAL_ERROR" not in _codes(out), out["problems"]
    assert "checks_compared" not in out
    if field is not None:
        assert any(p.get("field") == field for p in out["problems"] if p["code"] == code), out["problems"]
    return out


# ------------------------------------------------------------------------------------------ duplicate keys

@pytest.mark.parametrize("fname,old,new,field", [
    ("environment.json", '"commit":', '"commit": "0000000000000000000000000000000000000000", "commit":',
     "$.lab_revision.commit"),
    ("validate-lab.json", '"verdict":', '"verdict": "FAIL", "verdict":', None),
    ("ci-run.json", '"RUNNER_OS":', '"RUNNER_OS": "Other", "RUNNER_OS":', "$.RUNNER_OS"),
])
@pytest.mark.parametrize("manifest", [False, True])
def test_nested_duplicate_keys_are_rejected_with_the_field_named(cp, tmp_path, fname, old, new, field, manifest):
    """LAB-CMP-DUP-001: a duplicate key in a nested object (lab_revision.commit; a result's verdict; a CI variable),
    with or without a manifest, is DUPLICATE_KEY naming the file and the field."""
    dirs = _copy(tmp_path, manifest)
    p = dirs[1] / fname
    txt = p.read_text(encoding="utf-8")
    assert old in txt
    p.write_text(txt.replace(old, new, 1), encoding="utf-8")
    out = _rejected(cp, dirs, "DUPLICATE_KEY", field)
    assert any(q.get("file") == fname for q in out["problems"] if q["code"] == "DUPLICATE_KEY")


def test_duplicate_key_with_identical_values_is_still_rejected(cp, tmp_path):
    """LAB-CMP-DUP-002: duplication itself is the defect (parsers differ in which occurrence they keep), even when
    both values are equal."""
    dirs = _copy(tmp_path, manifest=False)
    p = dirs[0] / "environment.json"
    env = json.loads(p.read_text(encoding="utf-8"))
    txt = p.read_text(encoding="utf-8").replace('"lab_revision":', '"lab_revision": ' +
                                                json.dumps(env["lab_revision"]) + ', "lab_revision":', 1)
    p.write_text(txt, encoding="utf-8")
    _rejected(cp, dirs, "DUPLICATE_KEY", "$.lab_revision")


def test_duplicate_key_in_the_run_manifest_is_rejected(cp, tmp_path):
    """LAB-CMP-DUP-003: a duplicate key in MANIFEST.json is DUPLICATE_KEY (it was previously read silently)."""
    dirs = _copy(tmp_path, manifest=True)
    m = dirs[0].parent / "MANIFEST.json"
    m.write_text(m.read_text(encoding="utf-8").replace('"ref":', '"ref": "refs/heads/other", "ref":', 1),
                 encoding="utf-8")
    _rejected(cp, dirs, "DUPLICATE_KEY", "$.ref")


def test_duplicate_in_a_method_registry_keeps_its_accepted_code(cp, tmp_path):
    """LAB-CMP-DUP-004: a duplicate inside analyzer_methods is DUPLICATE_KEY and also METHOD_REGISTRY_INVALID (the
    accepted M2.1 code for that case)."""
    dirs = _copy(tmp_path, manifest=False)
    p = dirs[1] / "environment.json"
    txt = p.read_text(encoding="utf-8")
    p.write_text(txt.replace('"transfer.h-estimate": 4', '"transfer.h-estimate": 4, "transfer.h-estimate": 4', 1),
                 encoding="utf-8")
    out = _rejected(cp, dirs, "DUPLICATE_KEY", "$.analyzer_methods.transfer.h-estimate")
    assert "METHOD_REGISTRY_INVALID" in _codes(out)


# ------------------------------------------------------------------------------------------ malformed fields

MALFORMED = [
    # (file, key path, replacement, field named)
    ("environment.json", (), None, "$"),
    ("environment.json", (), [], "$"),
    ("environment.json", ("lab_revision",), None, "$.lab_revision"),
    ("environment.json", ("lab_revision",), ["x"], "$.lab_revision"),
    ("environment.json", ("lab_revision", "commit"), 12, "$.lab_revision.commit"),
    ("environment.json", ("analyzer_methods",), [], "$.analyzer_methods"),
    ("ci-run.json", (), None, "$"),
    ("ci-run.json", ("GITHUB_SHA",), None, "$.GITHUB_SHA"),
    ("ci-run.json", ("GITHUB_SHA",), "abc", "$.GITHUB_SHA"),
    ("ci-run.json", ("RUNNER_OS",), 3, "$.RUNNER_OS"),
    ("ci-run.json", ("run_url",), {"u": 1}, "$.run_url"),
    ("MANIFEST.json", (), None, "$"),
    ("MANIFEST.json", ("sha",), None, "$.sha"),
    ("MANIFEST.json", ("platforms",), "m1-results-linux-x64", "$.platforms"),
    ("MANIFEST.json", ("platforms",), [1], "$.platforms[0]"),
    ("MANIFEST.json", ("files",), {"a": 1}, "$.files"),
    ("MANIFEST.json", ("files",), [3], "$.files[0]"),
    ("MANIFEST.json", ("files",), [{"path": 3}], "$.files[0].path"),
    ("MANIFEST.json", ("files",), [{"path": "x", "sha256": "short"}], "$.files[0].sha256"),
    ("MANIFEST.json", ("total_bytes",), -1, "$.total_bytes"),
    ("MANIFEST.json", ("total_bytes",), "12", "$.total_bytes"),
    ("MANIFEST.json", ("run_id",), True, "$.run_id"),
]


@pytest.mark.parametrize("fname,keys,value,field", MALFORMED,
                         ids=[f"{f}:{'.'.join(map(str, k)) or '$'}={type(v).__name__}" for f, k, v, _ in MALFORMED])
def test_malformed_evidence_is_a_coded_rejection_naming_the_field(cp, tmp_path, fname, keys, value, field):
    """LAB-CMP-MAL-001: wrong types, nulls (including a file whose whole content is null), wrong array and object
    structures, missing required SHAs: exit 2, MALFORMED_EVIDENCE naming the field, no exception."""
    dirs = _copy(tmp_path, manifest=True)
    path = dirs[0].parent / fname if fname == "MANIFEST.json" else dirs[0] / fname
    _edit(path, _set(keys, value))
    _rejected(cp, dirs, "MALFORMED_EVIDENCE", field)


@pytest.mark.parametrize("keys,value", [
    ((), None), (("results",), {}), (("summary", "total"), "3"), (("environment", "lab_revision"), "x"),
    (("results", 0, "checks"), {"a": 1}), (("measurement_config",), None),
])
def test_malformed_report_is_invalid_report_and_no_later_guard_reads_it(cp, tmp_path, keys, value):
    """LAB-CMP-MAL-002: a report that is not valid against its schema is INVALID_REPORT; the comparison stops there
    (no later guard raises on the malformed fields)."""
    dirs = _copy(tmp_path, manifest=False)
    _edit(dirs[2] / "validate-lab.json", _set(keys, value))
    _rejected(cp, dirs, "INVALID_REPORT")


def test_unexpected_exception_is_internal_error_with_exit_2(cp, tmp_path, monkeypatch):
    """LAB-CMP-MAL-003: an exception inside any guard is INTERNAL_ERROR, exit 2 (not 1), from run() and from the
    command line, and the output files are still written."""
    dirs = _copy(tmp_path, manifest=False)

    def boom(plats, ctx):
        raise KeyError("simulated defect")
    monkeypatch.setattr(cp, "GUARDS", [("checks", boom)])
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2 and _codes(out) == {"INTERNAL_ERROR"}
    stem = tmp_path / "cmp"
    assert cp.main([*map(str, dirs), "--out", str(stem)]) == 2
    assert json.loads(stem.with_suffix(".json").read_text(encoding="utf-8"))["problems"][0]["code"] == "INTERNAL_ERROR"
    assert "INTERNAL_ERROR" in stem.with_suffix(".md").read_text(encoding="utf-8")


def test_accepted_evidence_is_still_compatible(cp):
    """LAB-CMP-MAL-004: the stricter loader accepts every stored CI evidence run that has three platforms (no false
    rejection of real evidence)."""
    runs = sorted(p for p in (REPO / "ci-evidence").glob("run-*") if all((p / q).is_dir() for q in PLATFORMS))
    assert runs
    for run in runs:
        rc, out = cp.run([str(run / q) for q in PLATFORMS], mode="same-revision")
        codes = _codes(out)
        assert not codes & {"DUPLICATE_KEY", "MALFORMED_EVIDENCE", "INTERNAL_ERROR"}, (run.name, out.get("problems"))


# ------------------------------------------------------------------------------------------ mutations

def test_mutation_without_the_duplicate_scan_accepts_ambiguous_json(cp, tmp_path, monkeypatch):
    """LAB-CMP-MAL-005 (mutation): with the duplicate-key scan removed, a conflicting first occurrence of lab_revision
    is accepted again (the F-M2.1-A1 behaviour); LAB-CMP-DUP-001's criterion detects it."""
    dirs = _copy(tmp_path, manifest=False)
    p = dirs[1] / "environment.json"
    p.write_text(p.read_text(encoding="utf-8").replace(
        '"commit":', '"commit": "0000000000000000000000000000000000000000", "commit":', 1), encoding="utf-8")
    monkeypatch.setattr(cp, "_duplicate_problems", lambda *a, **k: [])
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 0, out.get("problems")             # the ambiguous evidence is accepted: the defect is back


def test_mutation_without_the_shape_check_loses_the_coded_rejection(cp, tmp_path, monkeypatch):
    """LAB-CMP-MAL-006 (mutation): with the shape check removed, a string lab_revision is no longer
    MALFORMED_EVIDENCE (the safety net then reports INTERNAL_ERROR): LAB-CMP-MAL-001's criterion detects it."""
    dirs = _copy(tmp_path, manifest=True)
    _edit(dirs[0] / "environment.json", _set(("lab_revision",), "not an object"))
    monkeypatch.setattr(cp, "_shape_problems", lambda *a, **k: [])
    rc, out = cp.run([str(d) for d in dirs])
    assert "MALFORMED_EVIDENCE" not in _codes(out) and rc == 2 and "INTERNAL_ERROR" in _codes(out)


@pytest.mark.parametrize("keys,value,field", [
    (("schema_version",), ["dsp-lab.report/2"], None),
    (("environment", "platform", "platform_tag"), None, "$.environment.platform.platform_tag"),
    (("environment", "platform", "platform_tag"), 3.5, "$.environment.platform.platform_tag"),
    (("environment", "python", "version"), ["3.13"], "$.environment.python.version"),
    (("environment", "packages", "numpy"), 2, "$.environment.packages.numpy"),
    (("environment", "analyzer_methods"), "x", "$.environment.analyzer_methods"),
    (("measurement_config", "settings", "platform_numerical", "max_spread_fraction_of_tolerance"), "0.1",
     "$.measurement_config.settings.platform_numerical.max_spread_fraction_of_tolerance"),
])
def test_report_fields_the_schema_leaves_untyped_are_checked(cp, tmp_path, keys, value, field):
    """LAB-CMP-MAL-007: fields the comparator reads but the report schema does not type (found by the exploratory
    sweep, where they ended as INTERNAL_ERROR) are INVALID_REPORT naming the field."""
    dirs = _copy(tmp_path, manifest=False)
    _edit(dirs[1] / "validate-lab.json", _set(keys, value))
    _rejected(cp, dirs, "INVALID_REPORT", field)


@pytest.mark.parametrize("edit,field", [
    (lambda m: {**m, "files": [m["files"][0]["path"], *m["files"][1:]]}, "$.files"),
    (lambda m: {**m, "files": [{**m["files"][0], "bytes": "12"}, *m["files"][1:]]}, "$.files[0].bytes"),
    (lambda m: {**m, "files": [{**m["files"][0], "bytes": -1}, *m["files"][1:]]}, "$.files[0].bytes"),
])
def test_manifest_file_entries_are_homogeneous_and_typed(cp, tmp_path, edit, field):
    """LAB-CMP-MAL-008: a hashed manifest entry replaced by a bare path (losing its hash), or a wrong-typed or negative
    byte count, is MALFORMED_EVIDENCE (found by the exploratory sweep, where it was accepted)."""
    dirs = _copy(tmp_path, manifest=True)
    _edit(dirs[0].parent / "MANIFEST.json", edit)
    _rejected(cp, dirs, "MALFORMED_EVIDENCE", field)
