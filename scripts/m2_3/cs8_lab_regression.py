"""CS-8 lab regression: revision 1's verdicts unchanged in every lab case (M2.3 final acceptance package, R4-M23).

Compares two ``python -m dsp_lab validate-lab --json`` reports exactly, case by case: the verdict, every check's
(metric, measured, expected, verdict) and the stimulus artifact hashes. Nothing is re-measured here and no tolerance
is applied: a difference in any compared field is a difference.

Usage:  python scripts/m2_3/cs8_lab_regression.py BASE.json NEW.json --base-commit C --new-commit C [--out FILE]
Exit 0 when every case is identical and both reports have no FAIL, ERROR or NOT_EVALUATED; 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path


def _key(check: dict) -> tuple:
    return (check.get("metric"), json.dumps(check.get("measured"), sort_keys=True),
            json.dumps(check.get("expected"), sort_keys=True), check.get("verdict"))


def _case(r: dict) -> dict:
    arts = r.get("stimulus_artifacts") or {}
    return {"verdict": r.get("verdict"), "checks": [_key(c) for c in r.get("checks") or []],
            "stimulus_hashes": {k: v.get("sha256_float64_le") for k, v in sorted(arts.items()) if isinstance(v, dict)}}


def compare(base: dict, new: dict) -> dict:
    b = {r["test_id"]: _case(r) for r in base["results"]}
    n = {r["test_id"]: _case(r) for r in new["results"]}
    differing = {}
    for t in sorted(set(b) & set(n)):
        diff = [f for f in ("verdict", "checks", "stimulus_hashes") if b[t][f] != n[t][f]]
        if diff:
            differing[t] = diff
    counts = lambda d: dict(Counter(c["verdict"] for c in d.values()))   # noqa: E731
    return {"identical_cases": len(set(b) & set(n)) - len(differing), "differing_cases": differing,
            "cases_only_in_base": sorted(set(b) - set(n)), "cases_only_in_new": sorted(set(n) - set(b)),
            "checks": {"base": sum(len(c["checks"]) for c in b.values()),
                       "new": sum(len(c["checks"]) for c in n.values())},
            "counts": {"base": counts(b), "new": counts(n)}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("base", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--base-commit", required=True)
    ap.add_argument("--new-commit", required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    base, new = (json.loads(p.read_text(encoding="utf-8")) for p in (a.base, a.new))
    res = compare(base, new)
    bad = lambda c: any(c.get(k, 0) for k in ("FAIL", "ERROR", "NOT_EVALUATED"))   # noqa: E731
    ok = (not res["differing_cases"] and not res["cases_only_in_base"] and not res["cases_only_in_new"]
          and not bad(res["counts"]["base"]) and not bad(res["counts"]["new"]))
    rec = {"purpose": "CS-8: revision 1's verdicts unchanged in all lab cases (M2.3 final acceptance package, R4-M23)",
           "method": "validate-lab --json on two clean trees; per case the verdict, every check's (metric, measured, "
                     "expected, verdict) and the stimulus artifact hashes compared exactly",
           "base": {"commit": a.base_commit, "report_sha256": hashlib.sha256(a.base.read_bytes()).hexdigest(),
                    "environment": {k: base["environment"].get(k) for k in ("python", "platform", "numpy", "scipy")
                                    if k in base["environment"]}},
           "new": {"commit": a.new_commit, "report_sha256": hashlib.sha256(a.new.read_bytes()).hexdigest()},
           **res, "all_identical": ok,
           "note": "reports not committed (about 2 MB each); their SHA-256 are recorded. One platform per comparison."}
    text = json.dumps(rec, indent=1) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    print(f"identical {res['identical_cases']}, differing {len(res['differing_cases'])}, counts {res['counts']}, "
          f"checks {res['checks']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
