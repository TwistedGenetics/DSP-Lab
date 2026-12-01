"""M2.1 maintenance V-2: the hardened comparator on every committed CI evidence set.

For each ci-evidence/run-*/ directory, runs scripts/review/compare_platforms.py (current code) on the platform
directories listed in its MANIFEST.json, exactly as committed (with the manifest beside them), and records the exit
code, status, problem codes and V-2 notes next to the status the comparison of that run recorded at the time
(comparison/cross_platform_comparison.json). A guard that rejected accepted evidence, or changed any verdict, would
show here.

  python scripts/review/m2_1_maintenance_comparator.py --out results/m2.1/maintenance/comparator_all_evidence.json
Exit 0 = every run gives the status recorded at the time, 1 = a difference.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    spec = importlib.util.spec_from_file_location("compare_platforms", ROOT / "scripts" / "review" /
                                                  "compare_platforms.py")
    cp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cp)
    rows = []
    for run in sorted((ROOT / "ci-evidence").glob("run-*")):
        man = json.loads((run / "MANIFEST.json").read_text(encoding="utf-8"))
        dirs = [run / p for p in man["platforms"]]
        legacy = json.loads((dirs[0] / "validate-lab.json").read_text(encoding="utf-8"))["schema_version"] \
            == "dsp-lab.report/1"
        rc, out = cp.run([str(d) for d in dirs], allow_legacy=legacy, legacy_config="1.0.0" if legacy else None)
        stored = run / "comparison" / "cross_platform_comparison.json"
        then = json.loads(stored.read_text(encoding="utf-8")).get("status") if stored.is_file() else None
        rows.append({"run": run.name, "matrix_result_then": man.get("matrix_result"), "status_then": then,
                     "exit_now": rc, "status_now": out.get("status"),
                     "problem_codes_now": sorted({p["code"] for p in out.get("problems", [])}),
                     "v2_notes": [n for n in out.get("notes", []) if "V-2" in n],
                     "legacy_options": legacy,
                     "same_status": then is None or then == out.get("status")})
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    clean = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True,
                           text=True).stdout.strip() == ""
    res = {"purpose": __doc__.splitlines()[0], "comparator_commit": commit, "worktree_clean": clean,
           "python": sys.version.split()[0], "runs": len(rows),
           "runs_with_recorded_status": sum(r["status_then"] is not None for r in rows),
           "all_same_status": all(r["same_status"] for r in rows), "rows": rows}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    for r in rows:
        print(f"{r['run'][:30]}  then={r['status_then']!s:52}  now={r['exit_now']} {r['status_now']}")
    print(json.dumps({k: res[k] for k in ("runs", "runs_with_recorded_status", "all_same_status")}))
    return 0 if res["all_same_status"] else 1


if __name__ == "__main__":
    sys.exit(main())
