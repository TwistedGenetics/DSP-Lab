"""Report schema dsp-lab.report/3: controlled implementation, INACTIVE (checkpoint 18 section 3).

Recommended decisions (owner approval pending): D1 adopt schema 3; D2 no PASS unless an applicable check passed (a
report in which nothing passed and nothing failed is NOT_EVALUATED); D3 option A (measurement-only runs exit 0;
exit 3 when evaluation is required but absent); D4 versioned activation with a new baseline revision; D5 migration
on demand only.

ACTIVE is False: the writer (dsp_lab.reporting.report), the console (dsp_lab.cli), the HTML renderer
(dsp_lab.reporting.html) and the comparator are r2-protected and stay at schema 2. This module holds the schema-3
semantics so that activation is a small, reviewed change: those files would call ``upgrade`` and ``display_overall``
behind a released tool version and a new baseline revision. Candidate schema: schemas/candidates/
dsp-lab-report-3.schema.json (revision 2). Historical schema-2 reports are never modified or reinterpreted:
``display_overall`` dispatches on schema_version.

Explicit evaluation (checkpoint 18): product acceptance and certification-related workflows must run with
``require_evaluation=True`` (CLI: --require-evaluation at activation), so a run in which nothing applicable passed can
never exit 0 there.
"""
from __future__ import annotations

import copy
from typing import Any, Sequence

ACTIVE = False
SCHEMA_VERSION = "dsp-lab.report/3"
SCHEMA2_VERSION = "dsp-lab.report/2"
PASS, FAIL, SKIP, ERROR, NOT_EVALUATED = "PASS", "FAIL", "SKIP", "ERROR", "NOT_EVALUATED"
VERDICTS = (PASS, FAIL, SKIP, ERROR, NOT_EVALUATED)
EXIT = {PASS: 0, FAIL: 1, ERROR: 2}
EXIT_NOT_EVALUATED_REQUIRED = 3
REQUIRE_EVALUATION_WORKFLOWS = ("acceptance", "certification", "binding CI validation (validate-lab)")


def summarize(results: Sequence[dict[str, Any]], *, require_evaluation: bool = False) -> dict[str, Any]:
    """Schema-3 summary (proposal section 2.2, revision 2). First matching rule:
    empty -> ERROR (2); any ERROR -> ERROR (2); any FAIL or mandatory SKIP -> FAIL (1); no PASS -> NOT_EVALUATED
    (0, or 3 when evaluation is required); otherwise PASS (0)."""
    counts = {v: 0 for v in VERDICTS}
    for r in results:
        v = r["verdict"]
        if v not in counts:
            raise ValueError(f"unknown verdict {v!r}")
        counts[v] += 1
    if not results or counts[ERROR]:
        overall = ERROR
    elif counts[FAIL] or any(r["verdict"] == SKIP and r.get("mandatory", True) for r in results):
        overall = FAIL
    elif counts[PASS] == 0:
        overall = NOT_EVALUATED
    else:
        overall = PASS
    code = (EXIT_NOT_EVALUATED_REQUIRED if require_evaluation else 0) if overall == NOT_EVALUATED else EXIT[overall]
    return {"total": len(results), "counts": counts, "evaluated": counts[PASS] + counts[FAIL] + counts[ERROR],
            "evaluation_required": bool(require_evaluation), "overall": overall, "exit_code": code}


def upgrade(report2: dict[str, Any], *, require_evaluation: bool = False) -> dict[str, Any]:
    """A just-written schema-2 report as a native schema-3 document (no migrated_from). The schema-2 summary must be
    consistent with its results; the input is not modified."""
    if report2.get("schema_version") != SCHEMA2_VERSION:
        raise ValueError(f"upgrade takes a {SCHEMA2_VERSION} report, got {report2.get('schema_version')!r}")
    s3 = summarize(report2["results"], require_evaluation=require_evaluation)
    s2 = report2["summary"]
    if s2["counts"] != s3["counts"] or s2["total"] != s3["total"]:
        raise ValueError("schema-2 summary does not match its results")
    out = copy.deepcopy(report2)
    out["schema_version"] = SCHEMA_VERSION
    out["summary"] = s3
    return out


def display_overall(doc: dict[str, Any]) -> str:
    """What a console or HTML headline shows. Schema 3: the stored overall. Schema 2 (historical): the stored value,
    except that a report in which nothing passed and nothing failed is shown as NOT_EVALUATED with the stored value
    named; the stored file is never changed."""
    s = doc["summary"]
    if doc.get("schema_version") == SCHEMA_VERSION:
        return str(s["overall"])
    c = s.get("counts", {})
    if s.get("overall") == PASS and int(c.get(PASS, 0) or 0) == 0 and s.get("total", 0) > 0:
        return "NOT_EVALUATED (schema 2 stores PASS)"
    return str(s.get("overall", ERROR))
