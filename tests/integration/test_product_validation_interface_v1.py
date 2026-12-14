"""Shared product validation interface tg.product-validation/1 (V1.0 direction s6): INT-PVI-01..07.

The isolated reference integration (scripts/integration/reference_integration.py) is run end to end into a temporary
directory: a closed-form engine renders DSP-Lab stimuli, DSP-Lab measures them, a manifest is written and validated
with every evidence hash recomputed. Planted defects check each rule a partial, unsupported or mislabelled result
could slip through. The published JSON Schema is checked against the standard-library validator. Deterministic; no
product repository is read or changed.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from dsp_lab import config
from dsp_lab.integration.cli import main as cli
from dsp_lab.integration import manifest as M

REPO = Path(__file__).resolve().parents[2]
DEMO = REPO / "scripts" / "integration" / "reference_integration.py"
TB3_V0 = REPO / "docs" / "integration" / "examples" / "twisted_tracker_tb3_example.json"
ENV = {**os.environ, "PYTHONPATH": str(REPO / "src")}


@pytest.fixture(scope="module")
def ref(tmp_path_factory):
    out = tmp_path_factory.mktemp("ref")
    p = subprocess.run([sys.executable, str(DEMO), "--out", str(out)], capture_output=True, text=True, env=ENV,
                       cwd=REPO)
    assert p.returncode == 0, p.stdout[-800:] + p.stderr[-800:]
    return out, json.loads((out / "manifest.json").read_text(encoding="utf-8"))


def _errors(m: dict, root: Path | None = None) -> list[str]:
    return M.validate(m, evidence_root=root)["errors"]


def test_int_pvi_01_reference_integration_validates_end_to_end(ref):
    """INT-PVI-01. PASS iff the reference integration's manifest is valid with every evidence hash recomputed, its
    derived status is PASS from three PASS results (level, latency, bit identity) and a complete collection, the
    impulse render is independently 0.25 at sample 103 and zero elsewhere, and the manifest records the DSP-Lab
    version and the released hash of the measurement configuration it used."""
    out, m = ref
    res = M.validate(m, evidence_root=out)
    assert res["valid"] and res["derived_status"] == "PASS" and m["acceptance"]["status"] == "PASS", res
    assert [r["verdict"] for r in m["regression"]["results"]] == ["PASS", "PASS", "PASS"]
    from dsp_lab.io import read_wav
    import numpy as np
    x = read_wav(out / "impulse_render.wav").samples[:, 0]
    assert list(np.flatnonzero(x)) == [103] and x[103] == 0.25
    cfg = config.load(m["measurement"]["configuration_version"])
    assert m["measurement"]["configuration_sha256"] == cfg.sha256


def test_int_pvi_02_negative_control_a_broken_engine_fails_and_cannot_be_declared_pass(tmp_path):
    """INT-PVI-02. With the engine's gain at 0.501 the level check and the bit identity fail: PASS iff the derived
    status is FAIL, the manifest is still valid as a record of a failure, and declaring PASS on it is rejected."""
    p = subprocess.run([sys.executable, str(DEMO), "--out", str(tmp_path), "--break-engine"], capture_output=True,
                       text=True, env=ENV, cwd=REPO)
    assert p.returncode == 0, p.stderr[-800:]
    m = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert M.validate(m, evidence_root=tmp_path)["derived_status"] == "FAIL"
    m["acceptance"]["status"] = "PASS"
    assert any("declared PASS but the results give FAIL" in e for e in _errors(m, tmp_path))


def _defects(m: dict) -> dict[str, dict]:
    d: dict[str, dict] = {}

    def mk(name, fn):
        x = copy.deepcopy(m)
        fn(x)
        d[name] = x
    mk("decision without state", lambda x: x["decisions"]["release_approval"].pop("state"))
    mk("mutable collection", lambda x: x["regression"]["reference_collections"][0].update(immutable=False))
    mk("profile P5", lambda x: x["engines"][0].update(profile="P5"))
    mk("non-hex evidence hash", lambda x: x["evidence"][0].update(sha256="Z" * 64))
    mk("engine without version", lambda x: x["engines"][0].pop("version"))
    mk("no measurement configuration", lambda x: x.pop("measurement"))
    mk("unknown member", lambda x: x.update(extra=1))
    return d


RULE_DEFECTS = {
    "heritage engine under P1": (lambda x: x["engines"][0].update(heritage=True), "heritage engine under P1"),
    "P2 declared not heritage": (lambda x: x["engines"][0].update(profile="P2"), "heritage must be true"),
    "partial suite declared PASS": (lambda x: x["regression"]["results"][1].update(verdict="NOT_RUN"),
                                    "declared PASS but the results give INCOMPLETE"),
    "unsupported counted as pass": (lambda x: x["regression"]["results"][0].update(verdict="UNSUPPORTED"),
                                    "results give INCOMPLETE"),
    "collection not fully accounted": (lambda x: x["regression"]["reference_collections"][0].update(count=2),
                                       "results give INCOMPLETE"),
    "acceptance on a partial result": (lambda x: (x["regression"]["results"][1].update(verdict="SKIP"),
                                                  x["acceptance"].update(status="INCOMPLETE"),
                                                  x["decisions"].update(verified_acceptance={
                                                      "state": "given", "by": "reviewer", "date": "2026-12-14",
                                                      "reference": "R"})),
                                       "cannot be accepted as complete"),
    "release without owner": (lambda x: x["decisions"].update(
        verified_acceptance={"state": "given", "by": "reviewer", "date": "2026-12-14", "reference": "R"},
        release_approval={"state": "given", "by": "owner", "date": "2026-12-14", "reference": "R"}),
        "without both verified acceptance and owner authorisation"),
    "given without reference": (lambda x: x["decisions"].update(owner_authorisation={"state": "given"}),
                                "needs 'by', 'date' and 'reference'"),
    "native metrics not measured": (lambda x: x["native_performance"].update(
        state="not_measured", metrics={k: 1 for k in M.NATIVE_METRICS}), "never claimed without a measurement"),
    "native measured without metrics": (lambda x: x["native_performance"].update(state="measured", label="verified"),
                                        "measured performance needs metrics"),
    "budget without domain": (lambda x: x["uncertainty"].update(status="budget"), "validated domain"),
    "unlisted evidence": (lambda x: x["regression"]["results"][0].update(evidence="other.json"),
                          "referenced but not listed"),
    "wrong configuration hash": (lambda x: x["measurement"].update(configuration_sha256="0" * 64),
                                 "differs from the released hash"),
    "tampered evidence": (lambda x: x["evidence"][0].update(sha256="1" * 64), "SHA-256 differs from the manifest"),
    "evidence outside the root": (lambda x: (x["evidence"].append({"path": "../../x.json", "sha256": "2" * 64,
                                                                   "label": "verified"})),
                                  "leaves the evidence root"),
}


def test_int_pvi_03_planted_defects_are_rejected(ref):
    """INT-PVI-03. PASS iff each structural defect (7) and each rule defect (15: heritage under P1, a heritage profile
    not marked heritage, a partial suite, an unsupported result or an unaccounted collection declared PASS,
    acceptance on a partial result, release without owner, a decision without its reference, native metrics without
    a measurement or a measurement without metrics, a budget without a domain, unlisted, tampered or escaping
    evidence, a wrong configuration hash) makes the manifest invalid with the expected message, and the unmodified
    manifest is valid."""
    out, m = ref
    assert not _errors(m, out)
    for name, bad in _defects(m).items():
        assert _errors(bad, out), name
    for name, (fn, text) in RULE_DEFECTS.items():
        x = copy.deepcopy(m)
        fn(x)
        errs = _errors(x, out)
        assert any(text in e for e in errs), (name, errs)


def test_int_pvi_04_the_derived_status_never_passes_missing_data():
    """INT-PVI-04. PASS iff: no result and no collection is NOT_EVALUATED; one NOT_RUN, SKIP or UNSUPPORTED among
    passes is INCOMPLETE; a collection with members not run, or counts that do not add up, or a count of 0 is
    INCOMPLETE; any FAIL (a result or a collection member) is FAIL; an ERROR without FAIL is ERROR; only complete
    passes are PASS; and (F-V1-6) a PASS result without evidence, or evidence that was not verified, is INCOMPLETE
    and a verified DSP-Lab report's verdict replaces the declared one."""
    def m(verdicts=(), colls=(), evidence=True):
        return {"regression": {"results": [{"test_id": str(i), "verdict": v, **({"evidence": f"e{i}.json"} if evidence
                                                                                 else {})}
                                           for i, v in enumerate(verdicts)],
                               "reference_collections": list(colls)}}
    c = lambda count, p, f, n: {"count": count, "passed": p, "failed": f, "not_run": n}  # noqa: E731
    assert M.derive_status(m()) == "NOT_EVALUATED"
    for v in ("NOT_RUN", "SKIP", "UNSUPPORTED"):
        assert M.derive_status(m(("PASS", v))) == "INCOMPLETE", v
    assert M.derive_status(m(("PASS",), (c(3, 2, 0, 1),))) == "INCOMPLETE"
    assert M.derive_status(m(("PASS",), (c(3, 2, 0, 0),))) == "INCOMPLETE"
    assert M.derive_status(m(("PASS",), (c(0, 0, 0, 0),))) == "INCOMPLETE"
    assert M.derive_status(m(("PASS", "ERROR", "FAIL"))) == "FAIL"
    assert M.derive_status(m(("PASS",), (c(2, 1, 1, 0),))) == "FAIL"
    assert M.derive_status(m(("PASS", "ERROR", "NOT_RUN"))) == "ERROR"
    assert M.derive_status(m(("PASS", "PASS"), (c(2, 2, 0, 0),))) == "PASS"
    assert M.derive_status(m(("PASS", "PASS"), evidence=False)) == "INCOMPLETE"
    assert M.derive_status(m(("PASS", "PASS")), evidence_verified=False) == "INCOMPLETE"
    assert M.derive_status(m(("PASS", "PASS")), report_verdicts={1: "FAIL"}) == "FAIL"
    assert M.derive_status(m(("PASS", "PASS")), report_verdicts={0: "NOT_RUN"}) == "INCOMPLETE"


def test_int_pvi_05_compatibility_and_migration_from_v0(tmp_path, capsys):
    """INT-PVI-05. PASS iff the round 17 /0 example still validates as /0 (structure only, with the superseded
    warning and no status); `dsp-lab-product migrate` writes a /1 draft that lists what is missing and invents
    nothing (status NOT_EVALUATED, no results, no versions); the draft is invalid until completed; an unknown schema
    version is refused with exit 2."""
    res = M.validate(TB3_V0)
    assert res["valid"] and res["derived_status"] is None and "superseded" in res["warnings"][0]
    draft = tmp_path / "draft.json"
    assert cli(["migrate", str(TB3_V0), "--out", str(draft)]) == 0
    printed = capsys.readouterr().out
    assert "$.measurement" in printed and "$.engines[0].version" in printed and "regression.results" in printed
    d = json.loads(draft.read_text(encoding="utf-8"))
    assert d["schema_version"] == M.SCHEMA_V1 and d["migrated_from"] == M.SCHEMA_V0
    assert d["acceptance"]["status"] == "NOT_EVALUATED" and d["regression"]["results"] == []
    assert all("version" not in e for e in d["engines"]) and "measurement" not in d
    assert not M.validate(d)["valid"]
    bad = tmp_path / "v9.json"
    bad.write_text(json.dumps({"schema_version": "tg.product-validation/9"}), encoding="utf-8")
    assert cli(["validate", str(bad)]) == 2


def test_int_pvi_06_published_schema_agrees_with_the_validator(ref):
    """INT-PVI-06. PASS iff the published JSON Schema is a valid draft 2020-12 schema, accepts the reference manifest
    and rejects every structural defect of INT-PVI-03, exactly as the standard-library validator does."""
    jsonschema = pytest.importorskip("jsonschema", reason="jsonschema is a pinned dev dependency")
    schema = json.loads(M.schema_path().read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    v = jsonschema.Draft202012Validator(schema)
    _, m = ref
    assert not list(v.iter_errors(m))
    for name, bad in _defects(m).items():
        assert list(v.iter_errors(bad)), name
        assert M.validate(bad)["errors"], name


def test_int_pvi_07_command_line_exit_codes(ref, tmp_path, capsys):
    """INT-PVI-07. PASS iff `dsp-lab-product validate` exits 0 for the valid manifest (hashes recomputed), 1 for an
    invalid one, 2 for an unreadable file, writes its result as JSON on request, and `dsp-lab-product schema` prints
    the published schema unchanged."""
    out, m = ref
    assert cli(["validate", str(out / "manifest.json"), "--evidence-root", str(out), "--json",
                str(tmp_path / "r.json")]) == 0
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["valid"] is True
    bad = copy.deepcopy(m)
    bad["acceptance"]["status"] = "FAIL"
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    assert cli(["validate", str(tmp_path / "bad.json")]) == 1
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    assert cli(["validate", str(tmp_path / "broken.json")]) == 2
    capsys.readouterr()
    assert cli(["schema"]) == 0
    assert json.loads(capsys.readouterr().out) == json.loads(M.schema_path().read_text(encoding="utf-8"))


def test_int_pvi_08_a_supplied_pass_never_overrides_failed_or_missing_evidence(ref, tmp_path, capsys):
    """INT-PVI-08 (F-V1-6, V1.0 RC1 final direction s6; each case reproduced before the fix, when all four were VALID
    with derived PASS). On the reference integration's valid PASS manifest: (a) one PASS result without its evidence,
    (b) a DSP-Lab report whose own overall verdict is FAIL under a result declared PASS (hash updated, so integrity
    holds), (c) no evidence root, and (d) no evidence root with a listed file that does not exist. PASS iff each is
    INVALID with a derived status other than PASS and the command exits 1, while the unchanged manifest with its
    evidence root stays VALID PASS (exit 0)."""
    import copy
    import hashlib
    import shutil
    root, m = ref
    assert M.validate(m, root)["valid"] and M.validate(m, root)["derived_status"] == "PASS"
    a = copy.deepcopy(m)
    a["regression"]["results"][0].pop("evidence")
    d = tmp_path / "ev"
    shutil.copytree(root, d)
    rep = json.loads((d / "analyse.json").read_text(encoding="utf-8"))
    rep["summary"]["overall"] = "FAIL"
    (d / "analyse.json").write_text(json.dumps(rep), encoding="utf-8")
    b = copy.deepcopy(m)
    for e in b["evidence"]:
        if e["path"] == "analyse.json":
            e["sha256"] = hashlib.sha256((d / "analyse.json").read_bytes()).hexdigest()
    c4 = copy.deepcopy(m)
    c4["evidence"][0]["path"] = "missing.json"
    for t in c4["regression"]["results"]:
        if t.get("evidence") == m["evidence"][0]["path"]:
            t["evidence"] = "missing.json"
    cases = {"a": (a, root, "INCOMPLETE"), "b": (b, d, "FAIL"), "c": (m, None, "INCOMPLETE"),
             "d": (c4, None, "INCOMPLETE")}
    for name, (man, r, want) in cases.items():
        res = M.validate(man, r)
        assert not res["valid"] and res["derived_status"] == want, (name, res)
        f = tmp_path / f"{name}.json"
        f.write_text(json.dumps(man), encoding="utf-8")
        args = ["validate", str(f)] + (["--evidence-root", str(r)] if r is not None else [])
        assert cli(args) == 1, name
    assert any("reports FAIL" in e for e in M.validate(b, d)["errors"])
    capsys.readouterr()
