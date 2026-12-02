#!/usr/bin/env python3
"""Comparator support for report schema 3: PROTOTYPE of the comparator revision (checkpoint 18 section 3; INACTIVE).

scripts/review/compare_platforms.py is r2-protected and stays unchanged. This wrapper runs it with schema 3 added,
for the compatibility tests of the controlled implementation; at activation the same rules move into a new revision
of the comparator under a new baseline revision (proposal D4).

Added to the unchanged comparator:
  - schema dsp-lab.report/3 (candidate, schemas/candidates/dsp-lab-report-3.schema.json) in SCHEMAS;
  - guard "schema3_semantics": the arithmetic of proposal section 2.1 (INVALID_REPORT);
  - guard "migration": native and migrated documents, or migrations by different tool revisions, are never compared
    with each other (MIGRATION_MISMATCH, exit 2);
  - the platform_numerical shape check of schema 2, applied to schema 3 as well.
SCHEMA_MISMATCH between schema 2 and schema 3 is unchanged. Schema-2 comparisons behave exactly as before.

  python scripts/review/compare_platforms_s3.py DIR DIR DIR [--out PREFIX]
"""
from __future__ import annotations

import contextlib
import importlib.util
import sys
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / "schemas" / "candidates" / "dsp-lab-report-3.schema.json"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


CP = _load("compare_platforms_for_s3", "scripts/review/compare_platforms.py")
RS3 = _load("report_schema3_for_s3", "scripts/review/report_schema3_proposal.py")
V3 = "dsp-lab.report/3"


def guard_schema3_semantics(plats: list[dict], ctx: dict) -> list:
    out = []
    for p in plats:
        rep = p["report"]
        if rep.get("schema_version") != V3:
            continue
        bad = RS3.check_semantics(rep)
        if bad:
            out.append(CP.Problem("INVALID_REPORT", f"{p['dir']}: schema-3 summary inconsistent: {'; '.join(bad)}",
                                  dir=p["dir"]))
        pn = (((rep.get("measurement_config") or {}).get("settings") or {}).get("platform_numerical") or {})
        v = pn.get("max_spread_fraction_of_tolerance") if isinstance(pn, dict) else None
        if not (isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0):
            out.append(CP.Problem("INVALID_REPORT", f"{p['dir']}: platform_numerical.max_spread_fraction_of_tolerance "
                                                    f"is {v!r}", dir=p["dir"]))
    return out


def guard_migration(plats: list[dict], ctx: dict) -> list:
    kinds = set()
    for p in plats:
        rep = p["report"]
        if rep.get("schema_version") != V3:
            return []
        mf = rep.get("migrated_from")
        kinds.add("native" if mf is None else f"migrated by {mf['tool']} revision {mf['tool_revision']}")
    if len(kinds) > 1:
        return [CP.Problem("MIGRATION_MISMATCH", f"native and migrated schema-3 reports, or different migration tool "
                                                 f"revisions, are not compared: {sorted(kinds)}")]
    return []


@contextlib.contextmanager
def schema3_enabled() -> Iterator[None]:
    """Temporarily extend the unchanged comparator (in this process only)."""
    schemas, guards = dict(CP.SCHEMAS), list(CP.GUARDS)
    CP.SCHEMAS[V3] = CANDIDATE
    i = [n for n, _ in CP.GUARDS].index("report_validity") + 1
    CP.GUARDS[i:i] = [("schema3_semantics", guard_schema3_semantics), ("migration", guard_migration)]
    try:
        yield
    finally:
        CP.SCHEMAS.clear()
        CP.SCHEMAS.update(schemas)
        CP.GUARDS[:] = guards


def run(dirs: list[str], mode: str = "same-revision") -> tuple[int, dict[str, Any]]:
    with schema3_enabled():
        return CP.run(dirs, mode)


def main(argv=None) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--mode", default="same-revision")
    a = ap.parse_args(argv)
    code, out = run(a.dirs, a.mode)
    print(json.dumps({"status": out.get("status"), "problems": out.get("problems")}, indent=1, default=str))
    return code


if __name__ == "__main__":
    sys.exit(main())
