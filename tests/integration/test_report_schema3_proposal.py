"""Report schema dsp-lab.report/3 PROPOSAL (checkpoint 17 section 3; LIM-99): LAB-RS3-001..008.

The proposal is not active: the writer, the CLI, the HTML renderer and the comparator stay at schema 2 (they are
protected by the r2 baseline). These tests pin what the proposal claims: the proposed schema is a mechanical
derivation of schema 2; schema-2 reports are never modified or reinterpreted; only an explicit, recorded migration
yields a schema-3 document; a measurement-only report becomes NOT_EVALUATED; the comparator refuses schema 3 until
it is approved and extended."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import jsonschema
import numpy as np
import pytest

from dsp_lab.cli import main
from dsp_lab.io import write_wav_float32

ROOT = Path(__file__).resolve().parents[2]
SCHEMA2 = ROOT / "schemas" / "dsp-lab-report.schema.json"
SCHEMA2_SHA256 = hashlib.sha256(SCHEMA2.read_bytes()).hexdigest()


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RS3 = _load("report_schema3_proposal", "scripts/review/report_schema3_proposal.py")
CMP = _load("compare_platforms_rs3", "scripts/review/compare_platforms.py")
STORED = ROOT / "ci-evidence" / "run-46786927017-f34f0605aa891cf0bab96caf3958bbd192c5e969" / "m1-results-linux-x64" \
    / "validate-lab.json"


def _stored_schema2_reports(roots: tuple[str, ...]) -> list[Path]:
    out = []
    for root in roots:
        for f in sorted((ROOT / root).rglob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(d, dict) and d.get("schema_version") == "dsp-lab.report/2" and "summary" in d:
                out.append(f)
    return out


@pytest.fixture(scope="module")
def schema3():
    return RS3.derive()


@pytest.fixture()
def measurement_only(tmp_path):
    """A schema-2 measurement-only report written by the unchanged CLI: transfer of a padded noise burst."""
    rng = np.random.default_rng(1)
    x = np.concatenate([0.1 * rng.standard_normal(8192), np.zeros(8192)])
    y = 0.5 * np.concatenate([np.zeros(10), x[:-10]]) + 1e-6 * rng.standard_normal(x.size)
    n = 1e-6 * rng.standard_normal(x.size)
    for nm, a in (("x", x), ("y", y), ("n", n)):
        write_wav_float32(str(tmp_path / f"{nm}.wav"), a, 48000)
    code = main(["transfer", str(tmp_path / "x.wav"), str(tmp_path / "y.wav"), "--noise", str(tmp_path / "n.wav"),
                 "--json", str(tmp_path / "t.json"), "--html", str(tmp_path / "t.html")])
    return code, tmp_path / "t.json"


def test_proposed_schema_is_the_committed_mechanical_derivation(schema3):
    """LAB-RS3-001: the committed revision-1 proposal and the revision-2 candidate equal their derivations from the
    current schema 2; the candidate is a valid Draft 2020-12 schema and differs from schema 2 only in the declared
    places."""
    committed = json.loads((ROOT / "docs" / "proposals" / "dsp-lab-report-3.schema.proposed.json").read_text("utf-8"))
    assert committed == RS3.derive(1)                  # revision 1 (checkpoint 17) preserved and reproducible
    candidate = json.loads((ROOT / "schemas" / "candidates" / "dsp-lab-report-3.schema.json").read_text("utf-8"))
    assert candidate == schema3 == RS3.derive(2)       # revision 2 (checkpoint 18, D2)
    jsonschema.Draft202012Validator.check_schema(schema3)
    s2 = json.loads(SCHEMA2.read_text(encoding="utf-8"))
    assert schema3["properties"]["schema_version"] == {"const": "dsp-lab.report/3"}
    assert set(schema3["properties"]) - set(s2["properties"]) == {"migrated_from"}
    assert schema3["required"] == s2["required"]
    for k in s2["properties"]:
        if k not in ("schema_version", "summary"):
            assert schema3["properties"][k] == s2["properties"][k], k
    assert schema3["properties"]["summary"]["properties"]["overall"]["enum"] == \
        ["PASS", "FAIL", "ERROR", "NOT_EVALUATED"]


def test_proposal_is_not_active_and_schema2_is_untouched(measurement_only):
    """LAB-RS3-002: the writer still emits schema 2 with overall PASS for a measurement-only run (LIM-99 open), the
    console label mitigation is unchanged, and schema 2 itself is the archived content."""
    code, path = measurement_only
    rep = json.loads(path.read_text(encoding="utf-8"))
    assert code == 0 and rep["schema_version"] == "dsp-lab.report/2"
    assert rep["summary"]["overall"] == "PASS" and rep["summary"]["counts"]["NOT_EVALUATED"] == 1
    jsonschema.validate(rep, json.loads(SCHEMA2.read_text(encoding="utf-8")))
    assert "NOT_EVALUATED" not in json.loads(SCHEMA2.read_text(encoding="utf-8"))["properties"]["summary"][
        "properties"]["overall"]["enum"]
    assert SCHEMA2_SHA256 == hashlib.sha256(SCHEMA2.read_bytes()).hexdigest()


def test_measurement_only_report_migrates_to_not_evaluated(measurement_only, tmp_path):
    """LAB-RS3-003: explicit migration of a measurement-only schema-2 report yields overall NOT_EVALUATED, evaluated
    0, exit code 0, a provenance record with the original's SHA-256, and leaves the original byte-identical."""
    _, src = measurement_only
    before = src.read_bytes()
    out = RS3.migrate(src, tmp_path / "m" / "t3.json")
    assert src.read_bytes() == before
    assert out["schema_version"] == "dsp-lab.report/3"
    assert out["summary"]["overall"] == "NOT_EVALUATED" and out["summary"]["evaluated"] == 0
    assert out["summary"]["exit_code"] == 0
    assert out["migrated_from"] == {"schema_version": "dsp-lab.report/2",
                                    "sha256": hashlib.sha256(before).hexdigest(),
                                    "tool": RS3.TOOL, "tool_revision": RS3.TOOL_REVISION}
    assert RS3.check_semantics(out) == []
    orig = json.loads(before)
    for k in orig:
        if k not in ("schema_version", "summary"):
            assert out[k] == orig[k], k


def test_baseline_run_reports_migrate_without_changing_their_verdict(schema3, tmp_path):
    """LAB-RS3-004: every schema-2 report of the r2 baseline CI run (46786927017; all platforms and report kinds)
    migrates to a valid, arithmetically consistent schema-3 document whose overall and exit code are unchanged, and no
    original changes. The sweep over all stored reports is the recorded command ``report_schema3_proposal.py sweep``
    (about a minute; kept out of the billable CI suite)."""
    files = _stored_schema2_reports((str(STORED.parents[1].relative_to(ROOT)),))
    assert len(files) >= 9
    for i, f in enumerate(files):
        before = f.read_bytes()
        out = RS3.migrate(f, tmp_path / f"{i}.json")
        assert f.read_bytes() == before
        orig = json.loads(before)
        assert out["summary"]["overall"] == orig["summary"]["overall"], f
        assert out["summary"]["exit_code"] == orig["summary"]["exit_code"], f
        assert out["summary"]["evaluated"] > 0, f
        assert RS3.check_semantics(out) == [], f


def _doc3(schema3) -> dict:
    d = json.loads(STORED.read_text(encoding="utf-8"))
    d["schema_version"] = "dsp-lab.report/3"
    d["summary"]["evaluated"] = sum(d["summary"]["counts"][k] for k in RS3.EVALUATED_R2)
    jsonschema.validate(d, schema3)
    return d


@pytest.mark.parametrize("mutate", [
    pytest.param(lambda s: s.update(overall="NOT_EVALUATED"), id="not-evaluated-with-evaluated-checks"),
    pytest.param(lambda s: s.update(exit_code=1), id="pass-with-exit-1"),
    pytest.param(lambda s: s.update(exit_code=3), id="exit-3-without-not-evaluated"),
    pytest.param(lambda s: s.update(overall="FAIL"), id="fail-with-exit-0"),
    pytest.param(lambda s: s.pop("evaluated"), id="evaluated-missing"),
    pytest.param(lambda s: s.update(evaluated=0, counts={**s["counts"], "PASS": 0, "NOT_EVALUATED": s["total"]}),
                 id="nothing-evaluated-but-pass"),
])
def test_schema3_rejects_inconsistent_summaries(schema3, mutate):
    """LAB-RS3-005: the schema-3 conditionals reject a summary whose overall, exit code and evaluated count disagree,
    including the LIM-99 case (nothing evaluated, overall PASS)."""
    d = _doc3(schema3)
    mutate(d["summary"])
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(d, schema3)


def test_no_silent_cross_acceptance_between_schema_versions(schema3):
    """LAB-RS3-006: a schema-2 report is not a valid schema-3 document and vice versa; a reader must dispatch on
    schema_version, never reinterpret."""
    s2 = json.loads(SCHEMA2.read_text(encoding="utf-8"))
    rep2 = json.loads(STORED.read_text(encoding="utf-8"))
    jsonschema.validate(rep2, s2)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(rep2, schema3)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(_doc3(schema3), s2)


def test_migration_refusals(tmp_path, schema3):
    """LAB-RS3-007: migration never writes in place, never overwrites, refuses schema-3 or invalid input; an empty
    result set keeps ERROR; an internally inconsistent schema-2 summary is refused."""
    src = tmp_path / "in.json"
    src.write_bytes(STORED.read_bytes())
    with pytest.raises(SystemExit, match="in place"):
        RS3.migrate(src, src)
    (tmp_path / "exists.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="exists"):
        RS3.migrate(src, tmp_path / "exists.json")
    d3 = tmp_path / "d3.json"
    d3.write_text(json.dumps(_doc3(schema3)), encoding="utf-8")
    with pytest.raises(SystemExit, match="not dsp-lab.report/2"):
        RS3.migrate(d3, tmp_path / "o1.json")
    bad = json.loads(STORED.read_text(encoding="utf-8"))
    bad["summary"]["overall"] = "MAYBE"
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(jsonschema.ValidationError):
        RS3.migrate(tmp_path / "bad.json", tmp_path / "o2.json")
    assert not (tmp_path / "o1.json").exists() and not (tmp_path / "o2.json").exists()
    assert RS3.overall3({"PASS": 0, "FAIL": 0, "SKIP": 0, "ERROR": 0, "NOT_EVALUATED": 0}, "ERROR") == (0, "ERROR")
    with pytest.raises(ValueError, match="inconsistent"):
        RS3.overall3({"PASS": 0, "FAIL": 0, "SKIP": 0, "ERROR": 0, "NOT_EVALUATED": 2}, "ERROR")


def test_frozen_comparator_refuses_schema3_until_approved(schema3):
    """LAB-RS3-008: the r2-protected comparator does not know schema 3: a schema-3 report is INVALID_REPORT and a
    mixed schema-2/schema-3 pair is SCHEMA_MISMATCH, so no schema-3 evidence can be compared silently."""
    rep3 = _doc3(schema3)
    probs = CMP.guard_report_validity([{"dir": "p3", "report": rep3}], {})
    assert [p["code"] for p in probs] == ["INVALID_REPORT"] and "unknown schema_version" in probs[0]["message"]
    rep2 = json.loads(STORED.read_text(encoding="utf-8"))
    mixed = CMP.guard_schema([{"dir": "a", "report": rep2}, {"dir": "b", "report": copy.deepcopy(rep3)}], {})
    assert [p["code"] for p in mixed] == ["SCHEMA_MISMATCH"]
