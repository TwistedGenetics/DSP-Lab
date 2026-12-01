"""Check-by-check comparison of two validate-lab JSON reports.

Used for LAB-M1-012 to show that moving the lab tolerances into the versioned
measurement configuration changed no tolerance (kind, bound, unit), no
expected value and no verdict. Measured values are compared separately and
reported as the largest absolute difference (platform/CPU rounding may differ
between the machine that produced each report).

Usage:
  python scripts/review/compare_lab_checks.py BEFORE.json AFTER.json [--out RESULT.json]
Exit 0 when every check present in BEFORE is present in AFTER with identical
tolerance, expected value and verdict; 1 otherwise. With
--require-identical-measurements (same-machine regression against an accepted
baseline), every measured value must also be identical (same status and, for
numbers, bit-identical).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def _rows(report: dict) -> dict[tuple[str, str, int], dict]:
    out: dict[tuple[str, str, int], dict] = {}
    seen: dict[tuple[str, str], int] = defaultdict(int)
    for r in report["results"]:
        for c in r["checks"]:
            key = (r["test_id"], c["metric"])
            out[(r["test_id"], c["metric"], seen[key])] = c
            seen[key] += 1
    return out


def _num(rec: dict):
    return rec.get("value") if isinstance(rec, dict) else rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--out")
    ap.add_argument("--require-identical-measurements", action="store_true")
    a = ap.parse_args(argv)
    before = json.loads(Path(a.before).read_text(encoding="utf-8"))
    after = json.loads(Path(a.after).read_text(encoding="utf-8"))
    rb, ra = _rows(before), _rows(after)
    missing, changed = [], []
    max_meas = 0.0
    meas_compared = 0
    meas_changed = []
    for k, cb in rb.items():
        ca = ra.get(k)
        if ca is None:
            missing.append(list(k))
            continue
        tb, ta = cb["tolerance"], ca["tolerance"]
        fields = {
            "tolerance.kind": (tb["kind"], ta["kind"]),
            "tolerance.value": (tb["value"], ta["value"]),
            "tolerance.unit": (tb["unit"], ta["unit"]),
            "expected": (_num(cb["expected"]), _num(ca["expected"])),
            "verdict": (cb["verdict"], ca["verdict"]),
        }
        diffs = {f: v for f, v in fields.items() if v[0] != v[1]}
        if diffs:
            changed.append({"check": list(k), "differences": {f: list(v) for f, v in diffs.items()}})
        mb, ma = _num(cb["measured"]), _num(ca["measured"])
        sb = cb["measured"].get("value_status") if isinstance(cb["measured"], dict) else None
        sa = ca["measured"].get("value_status") if isinstance(ca["measured"], dict) else None
        if (mb, sb) != (ma, sa):
            meas_changed.append({"check": list(k), "measured": [mb, ma], "status": [sb, sa]})
        if isinstance(mb, (int, float)) and isinstance(ma, (int, float)) and not isinstance(mb, bool):
            if math.isfinite(mb) and math.isfinite(ma):
                max_meas = max(max_meas, abs(ma - mb))
                meas_compared += 1
    added = sorted({k[0] for k in ra} - {k[0] for k in rb})
    result = {
        "before": {"file": str(a.before), "commit": before["environment"]["lab_revision"].get("commit"),
                   "platform": before["environment"]["platform"]["platform_tag"],
                   "schema_version": before["schema_version"]},
        "after": {"file": str(a.after), "commit": after["environment"]["lab_revision"].get("commit"),
                  "platform": after["environment"]["platform"]["platform_tag"],
                  "schema_version": after["schema_version"],
                  "measurement_config": {k: after.get("measurement_config", {}).get(k)
                                         for k in ("config_id", "version", "sha256")}},
        "checks_before": len(rb),
        "checks_after": len(ra),
        "checks_compared": len(rb) - len(missing),
        "checks_with_changed_tolerance_expected_or_verdict": len(changed),
        "missing_in_after": missing,
        "changed": changed,
        "cases_added_in_after": added,
        "numeric_measurements_compared": meas_compared,
        "max_abs_measured_difference": max_meas,
        "measurements_not_identical": len(meas_changed),
        "measurement_differences": meas_changed[:200],
        "require_identical_measurements": bool(a.require_identical_measurements),
    }
    text = json.dumps(result, indent=2)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    ok = not missing and not changed and not (a.require_identical_measurements and meas_changed)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
