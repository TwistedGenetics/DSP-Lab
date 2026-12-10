"""M2.5: compare harness records of one configuration made on several platforms (round 15, TASK.md section 12).

Prepared for the next justified binding run; NOT run in CI and not wired into any workflow (no CI change was made).
`docs/M2_5_ACCEPTANCE_EVIDENCE_R15.md` section 4 gives the step to add when that run is authorised.

Each record is the JSON that scripts/m2_5/binding_evaluation.py writes (one criterion, one root, one n). Every input is
first classified, so an incomplete scientific run can never be read as a valid completed one:
  COMPLETE    outcome PASS or FAIL, root used, every family complete (trials_done == n)
  STOPPED     outcome STOPPED (a deterministic criterion failed before any population was drawn)
  INCOMPLETE  anything else: no outcome, a family not complete, a missing field
  MISSING     the file does not exist or is not JSON (a run that aborted writes no record: exit code 3)
Only COMPLETE records are compared. The first COMPLETE record is the reference; each other one is
  IDENTICAL         the canonical text without `timing`, `parallel` and `environment.platform` is byte-identical
  WITHIN_TOLERANCE  same structure, every integer, string, boolean and verdict exact, every float within 1e-8
                    relative (LIM-21: 1e-15 to 1e-8 between machines)
  DIFFERENT         anything else (named: the first differing path)
Exit code: 0 all COMPLETE and none DIFFERENT; 1 a DIFFERENT pair; 2 an input not COMPLETE (STOPPED, INCOMPLETE or
MISSING), whatever the comparisons say; 4 the comparison itself crashed (an uncaught exception, for example a
malformed argument; reviewer C10, round 16: until then 1, which read as DIFFERENT).

Usage: compare_platform_records.py <label>=<record.json> ... [--out <json>]
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

VOLATILE = ("timing", "parallel")
REL = 1e-8


def load(path: str) -> dict[str, Any] | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def classify(rec: dict[str, Any] | None) -> str:
    if rec is None:
        return "MISSING"
    out = rec.get("outcome")
    if out == "STOPPED":
        return "STOPPED"
    fams = rec.get("families")
    if out not in ("PASS", "FAIL") or rec.get("root_used") is not True or not isinstance(fams, list) or not fams:
        return "INCOMPLETE"
    for f in fams:
        if not isinstance(f, dict) or f.get("complete") is not True or f.get("trials_done") != f.get("n"):
            return "INCOMPLETE"
    return "COMPLETE"


def strip(rec: dict[str, Any]) -> dict[str, Any]:
    r = {k: v for k, v in rec.items() if k not in VOLATILE}
    if isinstance(r.get("environment"), dict):
        r["environment"] = {k: v for k, v in r["environment"].items() if k != "platform"}
    return r


def canonical_sha(rec: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(strip(rec), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def first_difference(a: Any, b: Any, path: str = "") -> str | None:
    """None when equal within the tolerance; otherwise the path of the first difference."""
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str) or isinstance(b, str):
        return None if a == b and type(a) is type(b) else path or "/"
    if isinstance(a, int) and isinstance(b, int):
        return None if a == b else path or "/"
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) != isinstance(b, int):
            return path or "/"
        fa, fb = float(a), float(b)
        if math.isnan(fa) or math.isnan(fb):
            return None if math.isnan(fa) and math.isnan(fb) else path or "/"
        if fa == fb or abs(fa - fb) <= REL * max(abs(fa), abs(fb)):
            return None
        return path or "/"
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return f"{path}/{{keys}}"
        for k in sorted(a):
            d = first_difference(a[k], b[k], f"{path}/{k}")
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{path}/[len]"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_difference(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    return path or "/"


def compare(inputs: dict[str, str]) -> dict[str, Any]:
    recs = {lab: load(p) for lab, p in inputs.items()}
    cls = {lab: classify(r) for lab, r in recs.items()}
    complete = [lab for lab in inputs if cls[lab] == "COMPLETE"]
    res: dict[str, Any] = {"inputs": inputs, "classification": cls, "reference": complete[0] if complete else None,
                           "comparisons": {}, "tolerance_rel": REL}
    if complete:
        ref = strip(recs[complete[0]])
        ref_sha = canonical_sha(recs[complete[0]])
        res["reference_sha256"] = ref_sha
        for lab in complete[1:]:
            sha = canonical_sha(recs[lab])
            if sha == ref_sha:
                res["comparisons"][lab] = {"status": "IDENTICAL", "sha256": sha}
                continue
            d = first_difference(ref, strip(recs[lab]))
            res["comparisons"][lab] = {"status": "WITHIN_TOLERANCE" if d is None else "DIFFERENT", "sha256": sha,
                                       "first_difference": d}
    if any(c != "COMPLETE" for c in cls.values()):
        res["overall"], res["exit_code"] = "NOT COMPARABLE: an input is not a complete record", 2
    elif any(c["status"] == "DIFFERENT" for c in res["comparisons"].values()):
        res["overall"], res["exit_code"] = "DIFFERENT", 1
    else:
        res["overall"], res["exit_code"] = "CONSISTENT", 0
    return res


def main(argv: list[str]) -> int:
    try:
        return _main(argv)
    except Exception as exc:                                    # noqa: BLE001 - C10: a crash is 4, never 1
        print(f"CRASHED (no comparison made, exit code 4): {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4


def _main(argv: list[str]) -> int:
    out = None
    if "--out" in argv:
        i = argv.index("--out"); out = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    inputs = dict(a.split("=", 1) for a in argv)
    if len(inputs) < 2:
        print(__doc__.strip().split("\n")[-1]); return 2
    res = compare(inputs)
    text = json.dumps(res, indent=1)
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return res["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
