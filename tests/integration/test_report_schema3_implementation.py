"""Report schema 3: controlled implementation and compatibility tests, INACTIVE (checkpoint 18 section 3):
LAB-RS3I-001..006.

Recommended decisions D1-D5 (owner approval pending). The writer, console, HTML and comparator stay at schema 2
(r2-protected); dsp_lab.reporting.schema3 holds the schema-3 semantics and scripts/review/compare_platforms_s3.py the
comparator prototype. These tests show the implementation is ready and compatible without activating it."""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import jsonschema
import numpy as np
import pytest

from dsp_lab.cli import main
from dsp_lab.io import write_wav_float32
from dsp_lab.reporting import schema3 as S3

ROOT = Path(__file__).resolve().parents[2]
CAND = json.loads((ROOT / "schemas" / "candidates" / "dsp-lab-report-3.schema.json").read_text(encoding="utf-8"))
RUN = sorted((ROOT / "ci-evidence").glob("run-46881590286-*"))[0]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


W = _load("compare_platforms_s3_t", "scripts/review/compare_platforms_s3.py")
RS3 = W.RS3


def _valid3(doc: dict) -> None:
    jsonschema.validate(doc, CAND)
    assert RS3.check_semantics(doc) == []


def _r(v: str, mandatory: bool = True) -> dict:
    return {"verdict": v, "mandatory": mandatory}


def test_inactive_and_cli_unchanged(tmp_path):
    """LAB-RS3I-001: not active: the writer still emits schema 2, the CLI has no --require-evaluation yet, and the
    module declares itself inactive."""
    assert S3.ACTIVE is False
    out = tmp_path / "v.json"
    code = main(["validate-lab", "--select", "LAB-FFT-001", "--json", str(out)])
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert code == 0 and rep["schema_version"] == "dsp-lab.report/2"
    with pytest.raises(SystemExit):
        main(["validate-lab", "--require-evaluation", "--select", "LAB-FFT-001", "--json", str(out)])


@pytest.mark.parametrize("results,req,overall,code", [
    ([], False, "ERROR", 2),
    ([_r("PASS"), _r("ERROR")], False, "ERROR", 2),
    ([_r("PASS"), _r("FAIL")], False, "FAIL", 1),
    ([_r("PASS"), _r("SKIP", True)], False, "FAIL", 1),
    ([_r("PASS"), _r("SKIP", False)], False, "PASS", 0),
    ([_r("NOT_EVALUATED")], False, "NOT_EVALUATED", 0),
    ([_r("NOT_EVALUATED")], True, "NOT_EVALUATED", 3),
    ([_r("SKIP", False), _r("SKIP", False)], False, "NOT_EVALUATED", 0),      # D2: nothing applicable passed
    ([_r("SKIP", False), _r("NOT_EVALUATED")], True, "NOT_EVALUATED", 3),
], ids=["empty", "error", "fail", "mandatory-skip", "optional-skip", "measurement", "measurement-required",
        "all-optional-skip", "skip-and-measurement-required"])
def test_overall_and_exit_rules(results, req, overall, code):
    """LAB-RS3I-002: section 2.2 revision 2 (D2, D3): no PASS unless an applicable check passed; exit 3 only when
    evaluation is required and nothing was evaluated."""
    s = S3.summarize(results, require_evaluation=req)
    assert (s["overall"], s["exit_code"]) == (overall, code)
    assert s["evaluated"] == sum(1 for r in results if r["verdict"] in ("PASS", "FAIL", "ERROR"))


def test_native_reports_validate_against_the_candidate(tmp_path):
    """LAB-RS3I-003: reports written by the unchanged writer upgrade to valid schema-3 documents: a lab run is PASS;
    a measurement-only transfer report is NOT_EVALUATED (exit 0, or 3 when evaluation is required); the schema-2
    input is not modified."""
    out = tmp_path / "v.json"
    main(["validate-lab", "--select", "LAB-FFT-00*", "--json", str(out)])
    rep = json.loads(out.read_text(encoding="utf-8"))
    before = json.dumps(rep, sort_keys=True)
    u = S3.upgrade(rep)
    _valid3(u)
    assert u["summary"]["overall"] == "PASS" and json.dumps(rep, sort_keys=True) == before
    rng = np.random.default_rng(1)
    x = np.concatenate([0.1 * rng.standard_normal(8192), np.zeros(8192)])
    y = 0.5 * np.concatenate([np.zeros(10), x[:-10]]) + 1e-6 * rng.standard_normal(x.size)
    for nm, a in (("x", x), ("y", y), ("n", 1e-6 * rng.standard_normal(x.size))):
        write_wav_float32(str(tmp_path / f"{nm}.wav"), a, 48000)
    main(["transfer", str(tmp_path / "x.wav"), str(tmp_path / "y.wav"), "--noise", str(tmp_path / "n.wav"),
          "--json", str(tmp_path / "t.json"), "--html", str(tmp_path / "t.html")])
    t = json.loads((tmp_path / "t.json").read_text(encoding="utf-8"))
    for req, code in ((False, 0), (True, 3)):
        u = S3.upgrade(t, require_evaluation=req)
        _valid3(u)
        assert (u["summary"]["overall"], u["summary"]["exit_code"]) == ("NOT_EVALUATED", code)
    assert S3.display_overall(t) == "NOT_EVALUATED (schema 2 stores PASS)" and t["summary"]["overall"] == "PASS"


def test_native_upgrade_equals_migration_for_stored_reports(tmp_path):
    """LAB-RS3I-004: for every report of binding run 46881590286 the native upgrade equals the explicit migration
    (apart from migrated_from), so native and migrated documents carry the same verdicts."""
    files = sorted(RUN.rglob("validate-lab*.json"))
    assert len(files) >= 9
    for i, f in enumerate(files):
        rep = json.loads(f.read_text(encoding="utf-8"))
        mig = RS3.migrate(f, tmp_path / f"{i}.json")
        nat = S3.upgrade(rep)
        mig.pop("migrated_from")
        assert nat == mig, f


def test_comparator_prototype(tmp_path):
    """LAB-RS3I-005: the comparator prototype accepts three migrated schema-3 platform reports of one run
    (compatible, exit 0, the same agreement as schema 2); refuses a native/migrated mix (MIGRATION_MISMATCH) and an
    inconsistent schema-3 summary (INVALID_REPORT); the unchanged comparator still refuses schema 3; schema-2
    comparisons are unchanged through the prototype."""
    dirs = []
    for p in ("linux-x64", "macos-arm64", "windows-x64"):
        d = tmp_path / p
        shutil.copytree(RUN / f"m1-results-{p}", d)
        dirs.append(str(d))
    c2, o2 = W.CP.run(dirs)
    c2w, o2w = W.run(dirs)
    assert c2 == c2w == 0 and o2["checks_compared"] == o2w["checks_compared"]
    for d in dirs:
        RS3.migrate(Path(d) / "validate-lab.json", Path(d) / "v3.json")
        (Path(d) / "v3.json").replace(Path(d) / "validate-lab.json")
    c3, o3 = W.run(dirs)
    assert c3 == 0 and o3["checks_compared"] == o2["checks_compared"]
    assert W.CP.run(dirs)[0] == 2                      # the protected comparator does not know schema 3
    f = Path(dirs[0]) / "validate-lab.json"
    doc = json.loads(f.read_text(encoding="utf-8"))
    doc.pop("migrated_from")
    f.write_text(json.dumps(doc), encoding="utf-8")
    c, o = W.run(dirs)
    assert c == 2 and "MIGRATION_MISMATCH" in [p["code"] for p in o["problems"]]
    doc["migrated_from"] = json.loads((Path(dirs[1]) / "validate-lab.json").read_text("utf-8"))["migrated_from"]
    doc["summary"]["evaluated"] += 1
    f.write_text(json.dumps(doc), encoding="utf-8")
    c, o = W.run(dirs)
    assert c == 2 and "INVALID_REPORT" in [p["code"] for p in o["problems"]]


def test_display_dispatches_on_schema_version():
    """LAB-RS3I-006: schema-3 documents show their stored overall; historical schema-2 documents keep their stored
    value and are only labelled in the display (never rewritten)."""
    s2 = {"schema_version": "dsp-lab.report/2", "summary": {"overall": "PASS", "total": 2,
                                                            "counts": {"PASS": 0, "NOT_EVALUATED": 2}}}
    assert S3.display_overall(s2) == "NOT_EVALUATED (schema 2 stores PASS)"
    s2b = {"schema_version": "dsp-lab.report/2", "summary": {"overall": "PASS", "total": 2, "counts": {"PASS": 2}}}
    assert S3.display_overall(s2b) == "PASS"
    s3 = {"schema_version": "dsp-lab.report/3", "summary": {"overall": "NOT_EVALUATED"}}
    assert S3.display_overall(s3) == "NOT_EVALUATED"
