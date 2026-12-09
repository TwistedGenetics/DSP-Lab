"""M2.5 unit mode, round 13: hand-mutation check of the parallel and recovery tests (docs/M2_5_PARALLEL_EXECUTION.md
section 9). Each mutation is one exact text replacement in a COPY of the harness inside a scratch copy of the
repository; the two test files are run against that copy; a mutation is "caught" iff at least one test fails (or
the run exceeds its time limit). The repository itself is never modified. Never evidence for a criterion.

Usage: PYTHONPATH=src python scripts/m2_5/parallel_mutations.py --scratch DIR [--only M01,M02]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HARNESS = "scripts/m2_5/binding_evaluation.py"
TESTS = ["tests/analytic/test_m2_5_parallel.py", "tests/analytic/test_m2_5_parallel_recovery.py"]
OUT = REPO / "results" / "m2.5" / "parallel" / "round13_mutations.json"
LIMIT_S = 1200
MUTATIONS = [
    ("M01", "assembly in delivery order instead of plan order",
     "    for f, b, start, count in plan:                              # canonical order, never completion order",
     "    for f, b, start, count in sorted(plan, key=lambda t: list(by_key).index((t[0], t[1]))):"),
    ("M02", "a unit positioned one capture too early",
     "    for _ in range(start):\n        rng.standard_normal(size)",
     "    for _ in range(max(start - 1, 0)):\n        rng.standard_normal(size)"),
    ("M03", "a new spawned stream per block instead of a slice of the family's stream",
     "    rng = np.random.default_rng(np.random.SeedSequence(root).spawn(len(families(criterion)))[index])\n"
     "    for _ in range(start):",
     "    rng = np.random.default_rng(np.random.SeedSequence(root).spawn(len(families(criterion)))[index]"
     ".spawn(start + 1)[start])\n    for _ in range(0):"),
    ("M04", "a duplicated unit is accepted", 'raise Refusal(f"unit {key} was delivered twice")', "continue"),
    ("M05", "a missing unit is accepted", "    if set(by_key) != planned:", "    if set(by_key) - planned:"),
    ("M06", "the stream chain is not checked",
     'if previous is not None and previous["family"] == f and previous["stream_end"] != u["stream_start"]:',
     "if False:"),
    ("M07", "the planned extent of a unit is not checked",
     'if (u["start"], u["count"]) != (start, count) or len(u["rows"]) != count:', "if False:"),
    ("M08", "two units starting at one state are accepted",
     'if len({e["stream_start"] for e in log}) != len(log):', "if False:"),
    ("M09", "the checkpoint header (another run) is not checked",
     'if stored.get("header") != header or (stored["unit"].get("family")',
     'if (stored["unit"].get("family")'),
    ("M10", "the checkpoint checksum is not checked",
     'if stored.get("unit_sha256") != unit_digest(stored["unit"]):', "if False:"),
    ("M11", "the round-12 pool (a dead worker makes the parent wait forever)",
     "        collect(_pool_results(todo, jobs))",
     "        collect(multiprocessing.Pool(jobs).imap_unordered(run_unit, todo, chunksize=1))"),
    ("M12", "a unit that raises in a worker is not turned into an abort",
     'raise Aborted(f"unit family {key[0]} block {key[1]} failed in a worker:',
     'raise RuntimeError(f"unit family {key[0]} block {key[1]} failed in a worker:'),
    ("M13", "a unit that raises in the parent is skipped",
     'raise Aborted(f"unit family {t[1]} block {t[2]} failed: {type(exc).__name__}: {exc}") from None',
     "continue"),
    ("M14", "checkpoints are stored without their checksum",
     '"unit_sha256": unit_digest(u)})', '"unit_sha256": None})'),
    ("M15", "unit mode with several workers accepts multi-threaded BLAS",
     'if a.jobs > 1 and any(v != "1" for v in threads.values()):', "if False:"),
    ("M16", "unit mode accepts --time-budget-s",
     "        if a.time_budget_s is not None:\n            raise Refusal(\"unit mode refuses --time-budget-s",
     "        if False:\n            raise Refusal(\"unit mode refuses --time-budget-s"),
]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--scratch", type=Path, required=True)
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    if a.scratch.resolve().is_relative_to(REPO):
        raise SystemExit("--scratch must lie outside the repository")
    original = (REPO / HARNESS).read_text(encoding="utf-8")
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True,
                                text=True).stdout.strip())
    copy = a.scratch / "repo"
    if copy.exists():
        shutil.rmtree(copy)
    for d in ("src", "scripts", "tests", "docs"):            # docs: the harness hashes the pre-registration
        shutil.copytree(REPO / d, copy / d, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "pyproject.toml", copy / "pyproject.toml")
    env = dict(os.environ, PYTHONPATH=str(copy / "src"), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    only = set(filter(None, a.only.split(",")))
    rows = []
    for mid, what, old, new in [("M00", "none (the unmodified harness)", "", "")] + MUTATIONS:
        if only and mid not in only and mid != "M00":
            continue
        if old:
            assert original.count(old) == 1, f"{mid}: the text to mutate occurs {original.count(old)} times"
            text = original.replace(old, new)
        else:
            text = original
        (copy / HARNESS).write_text(text, encoding="utf-8", newline="\n")
        t0 = time.monotonic()
        try:
            r = subprocess.run([sys.executable, "-m", "pytest", *TESTS, "-q", "-p", "no:cacheprovider", "-x",
                                "--no-header", "-rf"], cwd=copy, env=env, capture_output=True, text=True,
                               timeout=LIMIT_S)
            out, timed_out = r.stdout, False
        except subprocess.TimeoutExpired as exc:
            out, timed_out = (exc.stdout or b"").decode() if isinstance(exc.stdout, bytes) else (exc.stdout or ""), True
        failed = sorted(set(re.findall(r"^FAILED (\S+)", out, flags=re.M)))
        summary = (re.findall(r"^(?:=+ )?(\d+ (?:passed|failed).*?)(?: =+)?$", out, flags=re.M) or [""])[-1]
        caught = bool(failed) or timed_out
        rows.append({"id": mid, "mutation": what, "caught": caught, "first_failing_test": failed[:1],
                     "timed_out": timed_out, "pytest_summary": summary, "seconds": round(time.monotonic() - t0, 1)})
        print(f"{mid} caught={caught} {failed[:1]} {summary} ({rows[-1]['seconds']} s)", flush=True)
    (copy / HARNESS).write_text(original, encoding="utf-8", newline="\n")
    ok = rows[0]["id"] == "M00" and not rows[0]["caught"] and all(r["caught"] for r in rows[1:])
    record = {"content": "M2.5 unit mode: hand-mutation check of the parallel and recovery tests (round 13)",
              "git_head": head, "tree_dirty": dirty, "tests": TESTS, "pytest_options": "-x (stops at the first "
              "failing test, so only the first is named)", "rows": rows,
              "outcome": "PASS: the unmodified harness passes and every mutation is caught" if ok else "FAIL"}
    if not only:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with open(OUT, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(record, indent=1) + "\n")
    print(record["outcome"])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
