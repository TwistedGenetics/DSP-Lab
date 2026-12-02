"""M2.1 maintenance addendum (review document 13, section 5; corrected under review document 16, section 19 step 4).

The comparator records keys given more than once in every JSON object (``_Obj.duplicate_keys``). Until review
document 16 it rejected them only in the method registry: for evidence without a manifest, a duplicate key whose FIRST
occurrence carries a conflicting value (the parser keeps the last, the original) was accepted (finding F-M2.1-A1). A
field of the wrong type (an object replaced by a string) made the comparator raise an uncaught exception and exit
with status 1, the documented code of a compatible comparison that DISAGREES (finding F-M2.1-A2). Review document 16
authorised the targeted corrections: duplicate keys are rejected wherever they occur (DUPLICATE_KEY, naming the file
and field), malformed fields are coded rejections (MALFORMED_EVIDENCE) and any unexpected exception is INTERNAL_ERROR
with exit status 2. The former strict expected failures passed before their markers were removed
(results/m2.1/maintenance/a1_a2_fix_demonstration_xpass.txt) and are now regression tests. Further malformed-evidence
cases: tests/integration/test_comparator_malformed_evidence.py.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from test_compare_platforms import PLATFORMS, REPO, _codes, _module

CURRENT = REPO / "ci-evidence" / "run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b"


def _copy(tmp_path: Path, manifest: bool) -> list[Path]:
    dst = tmp_path / CURRENT.name
    for p in PLATFORMS:
        shutil.copytree(CURRENT / p, dst / p)
    if manifest:
        shutil.copy2(CURRENT / "MANIFEST.json", dst / "MANIFEST.json")
    return [dst / p for p in PLATFORMS]


def _inject_duplicate(path: Path, key: str, where: str) -> None:
    """Add ``key`` a second time to the top-level object with a conflicting value, before ("first") or after
    ("last") the original occurrence. The original occurrence is left as it is."""
    txt = path.read_text(encoding="utf-8")
    value = json.loads(txt)[key]
    if isinstance(value, dict):                  # same type, conflicting content
        bad = json.dumps({**value, "commit": "0" * 40} if "commit" in value else {**value, "conflicting": True})
    elif isinstance(value, str):
        bad = json.dumps(value + " (conflicting)")
    else:
        bad = json.dumps(value + 1 if isinstance(value, int) and not isinstance(value, bool) else "conflicting")
    if where == "first":
        new = txt.replace("{", "{" + json.dumps(key) + ": " + bad + ", ", 1)
    else:
        body = txt.rstrip()
        new = body[:-1].rstrip() + ", " + json.dumps(key) + ": " + bad + "\n}\n"
    path.write_text(new, encoding="utf-8")


CASES = [("environment.json", "lab_revision"), ("validate-lab.json", "schema_version")]


@pytest.mark.parametrize("where", ["first", "last"])
@pytest.mark.parametrize("fname,key", CASES)
def test_duplicate_key_in_manifest_protected_evidence_is_rejected(tmp_path, fname, key, where):
    """LAB-M1-013-A1: with a manifest, any duplicate key (conflicting value first or last) is rejected before any
    numerical comparison."""
    cp = _module()
    dirs = _copy(tmp_path, manifest=True)
    _inject_duplicate(dirs[0] / fname, key, where)
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2 and _codes(out), out.get("status")
    assert "checks_compared" not in out


@pytest.mark.parametrize("fname,key", CASES)
def test_duplicate_key_with_conflicting_last_value_is_rejected_without_manifest(tmp_path, fname, key):
    """LAB-M1-013-A2: without a manifest, a duplicate key whose last (effective) value conflicts is rejected."""
    cp = _module()
    dirs = _copy(tmp_path, manifest=False)
    _inject_duplicate(dirs[0] / fname, key, "last")
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2 and _codes(out)


@pytest.mark.parametrize("fname,key", CASES)
def test_f_m2_1_a1_duplicate_key_with_conflicting_first_value_without_manifest(tmp_path, fname, key):
    """LAB-M1-013-A3 (F-M2.1-A1, corrected): a duplicate key is ambiguous JSON (parsers differ in which value they
    keep); the comparator rejects it wherever it occurs, with DUPLICATE_KEY naming the file and the field."""
    cp = _module()
    dirs = _copy(tmp_path, manifest=False)
    _inject_duplicate(dirs[0] / fname, key, "first")
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2, out.get("status")
    dup = [p for p in out["problems"] if p["code"] == "DUPLICATE_KEY"]
    assert dup and dup[0]["file"] == fname and dup[0]["field"] == f"$.{key}"
    assert "checks_compared" not in out


def test_f_m2_1_a2_wrong_typed_field_is_a_coded_rejection(tmp_path):
    """LAB-M1-013-A4 (F-M2.1-A2, corrected): an object field replaced by a string gives exit status 2 with the stable
    code MALFORMED_EVIDENCE naming the field, not an uncaught exception."""
    cp = _module()
    dirs = _copy(tmp_path, manifest=True)
    p = dirs[0] / "environment.json"
    env = json.loads(p.read_text(encoding="utf-8"))
    env["lab_revision"] = "not an object"
    p.write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2 and _codes(out) == {"MALFORMED_EVIDENCE"}
    assert out["problems"][0]["field"] == "$.lab_revision" and out["problems"][0]["file"] == "environment.json"
