#!/usr/bin/env python3
"""Report schema dsp-lab.report/3: PROPOSAL tooling (checkpoint 17 section 3; LIM-99). Not active.

The writer (dsp_lab.reporting.report) stays at schema dsp-lab.report/2 until the owner approves schema 3. This
script only prepares the proposal:

  derive   write docs/proposals/dsp-lab-report-3.schema.proposed.json, derived mechanically from schema 2:
           schema_version "dsp-lab.report/3"; summary.overall gains "NOT_EVALUATED"; summary gains the required
           count "evaluated" (PASS + FAIL + ERROR + SKIP records); a conditional makes overall NOT_EVALUATED exactly
           when evaluated = 0; optional top-level "migrated_from" (provenance of an explicit migration).
  migrate  explicit migration of ONE schema-2 report into a NEW schema-3 document (never in place): validates the
           input against schema 2, recomputes overall by the schema-3 rule, records migrated_from (schema version,
           SHA-256 of the original bytes, tool, revision). Refuses: an output path equal to the input, an existing
           output, input that is not a valid schema-2 report, and input that is already schema 3.

Schema-2 reports are never modified or reinterpreted: a reader dispatches on schema_version; only an explicit,
recorded migration produces a schema-3 document.

  python scripts/review/report_schema3_proposal.py derive
  python scripts/review/report_schema3_proposal.py migrate IN.json OUT.json
  python scripts/review/report_schema3_proposal.py sweep --out results/proposals/report_schema3_migration_sweep.json

  sweep    migrate every stored schema-2 report under ci-evidence/, results/ and docs/reports/ into a temporary
           directory and record, per report, the original SHA-256, the overall before and after and the semantic
           check; originals are re-hashed afterwards to show that none changed.
"""
from __future__ import annotations

import argparse
import copy
import functools
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import jsonschema

ROOT = Path(__file__).resolve().parents[2]
SCHEMA2 = ROOT / "schemas" / "dsp-lab-report.schema.json"
PROPOSED = ROOT / "docs" / "proposals" / "dsp-lab-report-3.schema.proposed.json"        # revision 1, preserved
CANDIDATE = ROOT / "schemas" / "candidates" / "dsp-lab-report-3.schema.json"              # revision 2 (checkpoint 18)
TOOL = "scripts/review/report_schema3_proposal.py"
TOOL_REVISION = 2
EVALUATED = ("PASS", "FAIL", "ERROR", "SKIP")          # revision 1 definition of "evaluated"
EVALUATED_R2 = ("PASS", "FAIL", "ERROR")               # revision 2: records with a verdict (a SKIP is not one)


def derive(revision: int = 2) -> dict[str, Any]:
    """The proposed schema. Revision 1 (checkpoint 17) is reproduced exactly; revision 2 (checkpoint 18, D2) is the
    candidate: PASS needs at least one PASS record, so a report in which nothing applicable passed (only
    NOT_EVALUATED and optional SKIP records) is NOT_EVALUATED, never PASS."""
    if revision == 2:
        return _derive_r2()
    s2 = json.loads(SCHEMA2.read_text(encoding="utf-8"))
    s3 = copy.deepcopy(s2)
    s3["$id"] = "https://github.com/TwistedGenetics/DSP-Lab/docs/proposals/dsp-lab-report-3.schema.proposed.json"
    s3["title"] = "DSP-Lab report, schema 3 (PROPOSED; not active)"
    s3["description"] = ("PROPOSAL (checkpoint 17 section 3, LIM-99). Schema 2 with an explicit NOT_EVALUATED overall "
                         "status: a report in which no check was evaluated is never PASS. Not used by the writer until "
                         "approved. Schema-2 reports stay valid schema-2 documents and are never reinterpreted.")
    s3["properties"]["schema_version"] = {"const": "dsp-lab.report/3"}
    summ = s3["properties"]["summary"]
    summ["required"] = sorted(set(summ["required"]) | {"evaluated"})
    summ["properties"]["evaluated"] = {"type": "integer", "minimum": 0,
                                       "description": "records with verdict PASS, FAIL, ERROR or SKIP"}
    summ["properties"]["overall"] = {"enum": ["PASS", "FAIL", "ERROR", "NOT_EVALUATED"]}
    summ["properties"]["exit_code"] = {"enum": [0, 1, 2, 3],
                                       "description": "3 only for NOT_EVALUATED under --require-evaluation (proposal D3)"}

    def when(cond: dict, then: dict) -> dict:
        return {"if": {"properties": cond, "required": sorted(cond)}, "then": {"properties": then}}

    ne_present = {"counts": {"properties": {"NOT_EVALUATED": {"minimum": 1}}, "required": ["NOT_EVALUATED"]}}
    summ["allOf"] = [
        # nothing evaluated but something measured -> NOT_EVALUATED (an empty result set stays ERROR, exit 2)
        when({"evaluated": {"const": 0}, **ne_present}, {"overall": {"const": "NOT_EVALUATED"}}),
        when({"overall": {"const": "NOT_EVALUATED"}},
             {"evaluated": {"const": 0}, "exit_code": {"enum": [0, 3]}, **ne_present}),
        when({"overall": {"const": "PASS"}}, {"exit_code": {"const": 0}}),
        when({"overall": {"const": "FAIL"}}, {"exit_code": {"const": 1}}),
        when({"overall": {"const": "ERROR"}}, {"exit_code": {"const": 2}}),
        when({"exit_code": {"const": 3}}, {"overall": {"const": "NOT_EVALUATED"}}),
    ]
    s3["properties"]["migrated_from"] = {
        "type": "object", "additionalProperties": False,
        "required": ["schema_version", "sha256", "tool", "tool_revision"],
        "properties": {"schema_version": {"const": "dsp-lab.report/2"},
                       "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                       "tool": {"type": "string"}, "tool_revision": {"type": "integer", "minimum": 1}}}
    return s3


def _derive_r2() -> dict[str, Any]:
    s2 = json.loads(SCHEMA2.read_text(encoding="utf-8"))
    s3 = copy.deepcopy(s2)
    s3["$id"] = "https://github.com/TwistedGenetics/DSP-Lab/schemas/candidates/dsp-lab-report-3.schema.json"
    s3["title"] = "DSP-Lab report, schema 3 (CANDIDATE, revision 2; not active)"
    s3["description"] = ("CANDIDATE (checkpoint 18 section 3: D1 adopt, D2 no PASS without an applicable PASS, D3 "
                         "option A, D4 versioned activation with a new baseline revision, D5 on-demand migration; "
                         "owner approval pending). Not used by the writer until activated. Schema-2 reports stay "
                         "valid schema-2 documents and are never reinterpreted.")
    s3["properties"]["schema_version"] = {"const": "dsp-lab.report/3"}
    summ = s3["properties"]["summary"]
    summ["required"] = sorted(set(summ["required"]) | {"evaluated"})
    summ["properties"]["evaluated"] = {"type": "integer", "minimum": 0,
                                       "description": "records with a verdict: PASS, FAIL or ERROR (revision 2)"}
    summ["properties"]["evaluation_required"] = {
        "type": "boolean", "description": "the run required evaluation (--require-evaluation): NOT_EVALUATED exits 3"}
    summ["properties"]["overall"] = {"enum": ["PASS", "FAIL", "ERROR", "NOT_EVALUATED"]}
    summ["properties"]["exit_code"] = {"enum": [0, 1, 2, 3],
                                       "description": "3 only for NOT_EVALUATED when evaluation was required (D3)"}

    def when(cond: dict, then: dict) -> dict:
        return {"if": {"properties": cond, "required": sorted(cond)}, "then": {"properties": then,
                                                                              "required": sorted(then)}}

    zero = {"const": 0}
    no_verdict = {"counts": {"properties": {"PASS": zero, "FAIL": zero, "ERROR": zero},
                             "required": ["PASS", "FAIL", "ERROR"]}}
    summ["allOf"] = [
        when({"overall": {"const": "PASS"}},
             {"exit_code": {"const": 0}, "counts": {"properties": {"PASS": {"minimum": 1}}, "required": ["PASS"]}}),
        when({"overall": {"const": "FAIL"}}, {"exit_code": {"const": 1}}),
        when({"overall": {"const": "ERROR"}}, {"exit_code": {"const": 2}}),
        when({"overall": {"const": "NOT_EVALUATED"}},
             {"exit_code": {"enum": [0, 3]}, "total": {"minimum": 1}, "evaluated": zero, **no_verdict}),
        when({"exit_code": {"const": 3}}, {"overall": {"const": "NOT_EVALUATED"},
                                           "evaluation_required": {"const": True}}),
        # nothing applicable passed and nothing failed: NOT_EVALUATED, or FAIL (a mandatory SKIP)
        when({"total": {"minimum": 1}, **no_verdict}, {"overall": {"enum": ["NOT_EVALUATED", "FAIL"]}}),
    ]
    s3["properties"]["migrated_from"] = {
        "type": "object", "additionalProperties": False,
        "required": ["schema_version", "sha256", "tool", "tool_revision"],
        "properties": {"schema_version": {"const": "dsp-lab.report/2"},
                       "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                       "tool": {"type": "string"}, "tool_revision": {"type": "integer", "minimum": 1}}}
    return s3


@functools.lru_cache(maxsize=None)
def _validator(version: int) -> jsonschema.Draft202012Validator:
    schema = json.loads(SCHEMA2.read_text(encoding="utf-8")) if version == 2 else derive()
    return jsonschema.Draft202012Validator(schema)


def overall3(counts: dict[str, int], overall2: str) -> tuple[int, str]:
    """Schema-3 overall from a schema-2 summary (revision 2, D2): NOT_EVALUATED exactly when schema 2 says PASS but no
    record passed (only NOT_EVALUATED and optional SKIP records); an empty result set keeps ERROR (exit 2)."""
    c = {k: int(counts.get(k, 0)) for k in ("PASS", "FAIL", "SKIP", "ERROR", "NOT_EVALUATED")}
    evaluated = c["PASS"] + c["FAIL"] + c["ERROR"]
    total = sum(c.values())
    if total > 0 and evaluated == 0 and overall2 == "ERROR":
        raise ValueError(f"inconsistent schema-2 summary: no ERROR record but overall {overall2!r}")
    if overall2 == "PASS" and c["PASS"] == 0:
        if total == 0:
            raise ValueError("inconsistent schema-2 summary: an empty result set is ERROR, not PASS")
        return evaluated, "NOT_EVALUATED"
    return evaluated, overall2


def check_semantics(doc: dict[str, Any]) -> list[str]:
    """Arithmetic a JSON Schema cannot express (revision 2). Returns the violations, empty when none."""
    s, out = doc["summary"], []
    c = s["counts"]
    if s["total"] != sum(int(v) for v in c.values()):
        out.append(f"total {s['total']} != sum of counts {sum(c.values())}")
    if s["total"] != len(doc["results"]):
        out.append(f"total {s['total']} != number of results {len(doc['results'])}")
    tally = {k: 0 for k in c}
    for r in doc["results"]:
        tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
    if tally != c:
        out.append(f"counts {c} != verdict tally {tally}")
    if s.get("evaluated") != sum(int(c.get(k, 0)) for k in EVALUATED_R2):
        out.append(f"evaluated {s.get('evaluated')} != PASS+FAIL+ERROR")
    if s["overall"] == "FAIL" and c.get("FAIL", 0) == 0 and c.get("ERROR", 0) == 0 and not any(
            r["verdict"] == "SKIP" and r.get("mandatory", True) for r in doc["results"]):
        out.append("overall FAIL without a FAIL record or a mandatory SKIP")
    return out


def migrate(src: Path, dst: Path) -> dict[str, Any]:
    if src.resolve() == dst.resolve():
        raise SystemExit("refused: migration never writes in place")
    if dst.exists():
        raise SystemExit(f"refused: {dst} exists")
    raw = src.read_bytes()
    doc = json.loads(raw)
    if doc.get("schema_version") != "dsp-lab.report/2":
        raise SystemExit(f"refused: input schema_version is {doc.get('schema_version')!r}, not dsp-lab.report/2")
    err = jsonschema.exceptions.best_match(_validator(2).iter_errors(doc))
    if err is not None:
        raise err
    out = copy.deepcopy(doc)
    out["schema_version"] = "dsp-lab.report/3"
    ev, ov = overall3(doc["summary"]["counts"], doc["summary"]["overall"])
    out["summary"]["evaluated"] = ev
    out["summary"]["overall"] = ov
    out["summary"]["evaluation_required"] = False
    out["migrated_from"] = {"schema_version": "dsp-lab.report/2", "sha256": hashlib.sha256(raw).hexdigest(),
                            "tool": TOOL, "tool_revision": TOOL_REVISION}
    err = jsonschema.exceptions.best_match(_validator(3).iter_errors(out))
    if err is not None:
        raise err
    bad = check_semantics(out)
    if bad:
        raise SystemExit("refused: inconsistent report: " + "; ".join(bad))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def sweep() -> dict[str, Any]:
    import subprocess
    import tempfile
    rows, changed = [], []
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout)
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(sorted(p for r in ("ci-evidence", "results", "docs/reports")
                                     for p in (ROOT / r).rglob("*.json"))):
            raw = f.read_bytes()
            try:
                doc = json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                continue
            if not (isinstance(doc, dict) and doc.get("schema_version") == "dsp-lab.report/2" and "summary" in doc):
                continue
            row = {"path": str(f.relative_to(ROOT)), "sha256": hashlib.sha256(raw).hexdigest(),
                   "overall_2": doc["summary"]["overall"], "exit_code": doc["summary"]["exit_code"]}
            try:
                out = migrate(f, Path(tmp) / f"{i}.json")
                row.update(overall_3=out["summary"]["overall"], evaluated=out["summary"]["evaluated"], ok=True)
            except (SystemExit, jsonschema.ValidationError, ValueError) as e:
                row.update(ok=False, error=str(e)[:300])
            if hashlib.sha256(f.read_bytes()).hexdigest() != row["sha256"]:
                changed.append(row["path"])
            rows.append(row)
    return {"purpose": "report schema 3 proposal: migration sweep over all stored schema-2 reports (not active)",
            "commit": head, "working_tree_clean": not dirty, "tool": TOOL, "tool_revision": TOOL_REVISION,
            "proposed_schema_revision": 2,
            "proposed_schema_sha256": hashlib.sha256((json.dumps(derive(2), indent=2) + "\n").encode()).hexdigest(),
            "reports": len(rows), "migrated": sum(r["ok"] for r in rows),
            "overall_changed": sorted(r["path"] for r in rows if r.get("ok") and r["overall_2"] != r["overall_3"]),
            "originals_changed": changed, "rows": rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("derive")
    sw = sub.add_parser("sweep")
    sw.add_argument("--out", type=Path, required=True)
    m = sub.add_parser("migrate")
    m.add_argument("src", type=Path)
    m.add_argument("dst", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "derive":
        s3 = derive(2)
        jsonschema.Draft202012Validator.check_schema(s3)
        CANDIDATE.parent.mkdir(parents=True, exist_ok=True)
        CANDIDATE.write_text(json.dumps(s3, indent=2) + "\n", encoding="utf-8")
        print(CANDIDATE)
        return 0
    if a.cmd == "sweep":
        rec = sweep()
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: rec[k] for k in ("reports", "migrated", "overall_changed", "originals_changed")}))
        return 0 if rec["migrated"] == rec["reports"] and not rec["originals_changed"] else 1
    out = migrate(a.src, a.dst)
    print(json.dumps({"overall": out["summary"]["overall"], "evaluated": out["summary"]["evaluated"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
