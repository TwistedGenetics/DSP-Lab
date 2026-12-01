"""Same-machine equivalence check for LAB-M1-012.

Runs `validate-lab` with the code of a commit that predates the versioned
measurement configuration (default 614ab90) in a temporary git worktree, using
the current interpreter and installed dependencies, then compares it check by
check with a validate-lab report of the current code
(scripts/review/compare_lab_checks.py). Every check of the old run must have
an identical tolerance (kind, bound, unit), expected value and verdict.

Usage:
  python scripts/review/pre_config_equivalence.py CURRENT_VALIDATE_LAB.json --out RESULT.json [--commit SHA]
Exit 0 = equivalent, 1 = differences, 2 = could not run.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COMMIT = "614ab9054a2ce95536d663688dadac5842984917"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("current")
    ap.add_argument("--out", required=True)
    ap.add_argument("--commit", default=DEFAULT_COMMIT)
    ap.add_argument("--require-identical-measurements", action="store_true",
                    help="also require every measured value to be identical (regression against a baseline)")
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="dsp-lab-pre-config-") as tmp:
        old = Path(tmp) / "tree"
        r = subprocess.run(["git", "worktree", "add", "--detach", str(old), a.commit], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr, file=sys.stderr)
            return 2
        try:
            env = {**os.environ, "PYTHONPATH": str(old / "src")}
            probe = subprocess.run([sys.executable, "-c", "import dsp_lab; print(dsp_lab.__file__)"], cwd=old,
                                   env=env, capture_output=True, text=True)
            imported = Path(probe.stdout.strip()).resolve()
            if probe.returncode != 0 or old.resolve() not in imported.parents:
                print(f"old code not imported (got {probe.stdout.strip()!r}): {probe.stderr}", file=sys.stderr)
                return 2
            old_json = Path(tmp) / "validate-lab-pre-config.json"
            run = subprocess.run([sys.executable, "-m", "dsp_lab", "validate-lab", "--json", str(old_json)], cwd=old,
                                 env=env, capture_output=True, text=True)
            if run.returncode != 0 or not old_json.is_file():
                print(run.stdout[-3000:] + run.stderr[-3000:], file=sys.stderr)
                return 2
            cmp = subprocess.run([sys.executable, str(ROOT / "scripts" / "review" / "compare_lab_checks.py"),
                                  str(old_json), a.current, "--out", a.out]
                                 + (["--require-identical-measurements"] if a.require_identical_measurements else []),
                                 capture_output=True, text=True)
            result = json.loads(Path(a.out).read_text(encoding="utf-8"))
            result["method"] = (f"validate-lab of commit {a.commit} (temporary git worktree, PYTHONPATH) and of the "
                                "current code, same interpreter and dependencies, same machine")
            result["old_code_imported_from"] = "worktree of " + a.commit
            Path(a.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(json.dumps({k: result[k] for k in ("checks_compared",
                                                     "checks_with_changed_tolerance_expected_or_verdict",
                                                     "max_abs_measured_difference", "measurements_not_identical",
                                                     "cases_added_in_after")}))
            return cmp.returncode
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(old)], cwd=ROOT, capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
