"""Check-by-check comparison of the M2.1 lab cases between two validate-lab
reports (M2.1 corrective actions: eec62d4 CI evidence versus the corrected
code). Lists every check whose measured value or tolerance changed, with the
tolerance's configuration key, so derived bounds that scale with the DFT grid
are visible.

Usage: python scripts/review/m2_1_case_diff.py OLD.json NEW.json --out diff.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    old = json.loads(Path(a.old).read_text(encoding="utf-8"))
    new = json.loads(Path(a.new).read_text(encoding="utf-8"))
    o = {r["test_id"]: r for r in old["results"]}
    n = {r["test_id"]: r for r in new["results"]}
    out = {"old": {"file": a.old, "commit": old.get("environment", {}).get("git_commit"),
                   "config": old.get("measurement_config", {}).get("version")},
           "new": {"file": a.new, "commit": new.get("environment", {}).get("git_commit"),
                   "config": new.get("measurement_config", {}).get("version")},
           "cases_added": sorted(set(n) - set(o)), "cases_removed": sorted(set(o) - set(n)), "cases": {}}
    for cid in sorted(set(o) & set(n)):
        ca = {c["metric"]: c for c in o[cid]["checks"]}
        cb = {c["metric"]: c for c in n[cid]["checks"]}
        rows = []
        for m in sorted(set(ca) | set(cb)):
            x, y = ca.get(m), cb.get(m)
            if x is None or y is None:
                rows.append({"check": m, "change": "added" if x is None else "removed"})
                continue
            mv_o, mv_n = x["measured"].get("value"), y["measured"].get("value")
            tol_o, tol_n = x["tolerance"], y["tolerance"]
            if mv_o != mv_n or tol_o != tol_n or x["verdict"] != y["verdict"]:
                rows.append({"check": m, "verdict": [x["verdict"], y["verdict"]], "measured": [mv_o, mv_n],
                             "bound": [tol_o.get("value"), tol_n.get("value")],
                             "bound_key": [tol_o.get("config_key"), tol_n.get("config_key")]})
        out["cases"][cid] = {"verdict": [o[cid]["verdict"], n[cid]["verdict"]], "checks": len(cb), "changed": rows}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    ch = {k: len(v["changed"]) for k, v in out["cases"].items() if v["changed"]}
    print(json.dumps({"cases_added": out["cases_added"], "changed_checks_per_case": ch,
                      "verdict_changes": [k for k, v in out["cases"].items() if v["verdict"][0] != v["verdict"][1]]},
                     indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
