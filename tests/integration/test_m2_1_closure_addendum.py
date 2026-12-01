"""M2.1 maintenance addendum (review document 13, section 5): duplicate-key rejection of the evidence comparator.

The comparator records keys given more than once in every JSON object (``_Obj.duplicate_keys``) but rejects them
only in the method registry (tests/integration/test_compare_platforms_method_metadata.py). Every file of evidence
with a MANIFEST.json is hash-protected, so any duplicate key injected there is rejected by manifest integrity. For
evidence without a manifest, a duplicate key whose FIRST occurrence carries a conflicting value (the parser keeps the
last, the original) is accepted: finding F-M2.1-A1. A field of the wrong type (an object replaced by a string) makes
the comparator raise an uncaught exception and exit with status 1, the documented code of a compatible comparison
that DISAGREES, instead of a coded rejection (status 2): finding F-M2.1-A2. Both fail closed (no acceptance) and are
recorded as strict expected failures. M2.1 is not reopened and the accepted comparator is not changed; a decision is
requested in docs/reports/M2_2_TARGETED_CLOSURE_REPORT.md.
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


@pytest.mark.xfail(strict=True, reason="F-M2.1-A1: duplicate keys outside the method registry are not rejected in "
                                       "evidence without a manifest; decision requested (closure report)")
@pytest.mark.parametrize("fname,key", CASES)
def test_f_m2_1_a1_duplicate_key_with_conflicting_first_value_without_manifest(tmp_path, fname, key):
    """LAB-M1-013-A3 (known gap): a duplicate key is ambiguous JSON (parsers differ in which value they keep); the
    comparator must reject it wherever it occurs."""
    cp = _module()
    dirs = _copy(tmp_path, manifest=False)
    _inject_duplicate(dirs[0] / fname, key, "first")
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2, out.get("status")


@pytest.mark.xfail(strict=True, reason="F-M2.1-A2: a wrong-typed evidence field raises an uncaught exception instead "
                                       "of a coded rejection; decision requested (closure report)")
def test_f_m2_1_a2_wrong_typed_field_is_a_coded_rejection(tmp_path):
    """LAB-M1-013-A4 (known gap): an object field replaced by a string must give exit status 2 with a stable code."""
    cp = _module()
    dirs = _copy(tmp_path, manifest=True)
    p = dirs[0] / "environment.json"
    env = json.loads(p.read_text(encoding="utf-8"))
    env["lab_revision"] = "not an object"
    p.write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 2 and _codes(out)
