"""Command line of the shared product validation interface (tg.product-validation/1; V1.0 direction s6).

    dsp-lab-product validate MANIFEST.json [--evidence-root DIR] [--json RESULT.json]   0 valid, 1 invalid, 2 unreadable
    dsp-lab-product migrate OLD_V0.json --out DRAFT_V1.json                              writes a /1 draft (0)
    dsp-lab-product schema                                                               prints the JSON Schema (0)

Also ``python -m dsp_lab.integration``. A separate entry point from ``dsp-lab``: ``src/dsp_lab/cli.py`` is an M2.2
baseline gate-enforcement file (LAB-BL22R2-005) and changes only in a new, reviewed baseline revision (F-V1-4).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dsp_lab import __version__
from dsp_lab.integration import manifest as M

EXIT_VALID, EXIT_INVALID, EXIT_UNREADABLE = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dsp-lab-product",
                                description="Shared product validation manifests (tg.product-validation/1).")
    p.add_argument("--version", action="version", version=f"dsp-lab-product {__version__} ({M.SCHEMA_V1})")
    sub = p.add_subparsers(dest="action", required=True)
    v = sub.add_parser("validate", help="check a manifest: exit 0 valid, 1 invalid, 2 unreadable")
    v.add_argument("manifest")
    v.add_argument("--evidence-root", help="directory the manifest's evidence paths are relative to; every listed "
                                           "SHA-256 is recomputed (without it the hashes are not checked)")
    v.add_argument("--json", help="write the validation result as JSON")
    m = sub.add_parser("migrate", help="write a tg.product-validation/1 draft of a /0 manifest")
    m.add_argument("manifest")
    m.add_argument("--out", required=True)
    sub.add_parser("schema", help="print the tg.product-validation/1 JSON Schema")
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if a.action == "schema":
        print(M.schema_path().read_text(encoding="utf-8"), end="")
        return EXIT_VALID
    try:
        data = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"ERROR manifest not readable: {type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_UNREADABLE
    if a.action == "migrate":
        if not isinstance(data, dict) or data.get("schema_version") != M.SCHEMA_V0:
            print(f"ERROR only {M.SCHEMA_V0} manifests are migrated", file=sys.stderr)
            return EXIT_UNREADABLE
        draft, todo = M.migrate_v0(data)
        Path(a.out).write_text(json.dumps(draft, indent=1) + "\n", encoding="utf-8")
        print(f"draft {M.SCHEMA_V1} written to {a.out}; complete before it validates:")
        for t in todo:
            print(f"  - {t}")
        return EXIT_VALID
    res = M.validate(data, evidence_root=a.evidence_root)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(f"{'VALID' if res['valid'] else 'INVALID'}  {res['schema_version']}  derived status: "
          f"{res['derived_status'] or 'n/a'}")
    for e in res["errors"]:
        print(f"  error: {e}")
    for w in res["warnings"]:
        print(f"  warning: {w}")
    if res["schema_version"] not in M.READABLE:
        return EXIT_UNREADABLE
    return EXIT_VALID if res["valid"] else EXIT_INVALID


if __name__ == "__main__":
    sys.exit(main())
