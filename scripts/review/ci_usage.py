#!/usr/bin/env python3
"""Estimate the GitHub Actions spend of this repository from job timings (checkpoint 17 section 7).

The repository is private, so hosted-runner minutes are billed. Account billing endpoints are not reachable from the
development session, and the run-timing endpoint reports no billable time, so the spend is ESTIMATED: every job's
duration (completed_at - started_at, from the REST jobs API) is rounded up to a whole minute, as GitHub bills, and
multiplied by the published per-minute rate of its runner. Included plan allowances are not subtracted (the plan is
the owner's). Runs are classed as binding ("[evidence]" or "[full-ci]" in the head commit message, a manual run, a
pull request or a push to main) or routine, and the m1-core cost is re-estimated under the routine-tier policy
(routine pushes: Linux x64 job only). Cancellation savings are not modelled.

  python scripts/review/ci_usage.py --out results/ci/ci_usage_YYYY-MM-DD.json [--pages 3]

Requires the GitHub CLI (gh) authenticated for the repository; uses REST only.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import math
import subprocess
import sys
from pathlib import Path

REPO = "TwistedGenetics/DSP-Lab"
# docs.github.com "Actions runner pricing" / "GitHub Actions billing", read 2026-12-02 (rates in force since 2026-01-01).
RATES_USD_PER_MIN = {"ubuntu": 0.006, "windows": 0.010, "macos": 0.062}
RATES_SOURCE = "https://docs.github.com/en/billing/reference/actions-runner-pricing (read 2026-12-02)"
INCLUDED_USD = {"GitHub Free": 12.0, "GitHub Pro": 18.0}


def gh(path: str):
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(f"gh api {path} failed: {out.stderr.strip()[:300]}")
    return json.loads(out.stdout)


def binding(run: dict) -> bool:
    msg = ((run.get("head_commit") or {}).get("message") or "")
    return (run["event"] != "push" or run.get("head_branch") == "main" or "[evidence]" in msg or "[full-ci]" in msg)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pages", type=int, default=3, help="pages of 100 runs to read (newest first)")
    a = ap.parse_args(argv)
    runs = []
    for page in range(1, a.pages + 1):
        batch = gh(f"repos/{REPO}/actions/runs?per_page=100&page={page}")["workflow_runs"]
        runs += batch
        if len(batch) < 100:
            break
    jobs_out, per_run = [], []
    for r in runs:
        if r.get("conclusion") == "skipped":
            continue
        jobs = gh(f"repos/{REPO}/actions/runs/{r['id']}/jobs?per_page=100&filter=all")["jobs"]
        cost = collections.Counter()
        linux_m1 = 0.0
        for j in jobs:
            if not j.get("started_at") or not j.get("completed_at"):
                continue
            s = dt.datetime.fromisoformat(j["started_at"].replace("Z", "+00:00"))
            e = dt.datetime.fromisoformat(j["completed_at"].replace("Z", "+00:00"))
            sec = (e - s).total_seconds()
            labels = ",".join(j.get("labels") or [])
            kind = next((k for k in RATES_USD_PER_MIN if k in labels), None)
            if sec <= 0 or kind is None:
                continue
            minutes = math.ceil(sec / 60)
            usd = minutes * RATES_USD_PER_MIN[kind]
            cost[kind + "_min"] += minutes
            cost["usd"] += usd
            if r["name"] == "m1-core" and j["name"] == "linux-x64":
                linux_m1 = usd
            jobs_out.append({"run": r["id"], "job": j["name"], "runner": kind, "seconds": sec, "minutes": minutes,
                             "usd": round(usd, 4)})
        if cost["usd"] == 0:
            continue
        per_run.append({"run": r["id"], "workflow": r["name"], "event": r["event"], "created_at": r["created_at"],
                        "conclusion": r.get("conclusion"), "binding": binding(r), "usd": round(cost["usd"], 4),
                        "minutes": {k[:-4]: v for k, v in cost.items() if k.endswith("_min")},
                        "usd_under_routine_tier": round(cost["usd"] if (binding(r) or r["name"] != "m1-core")
                                                        else linux_m1, 4)})
    months = collections.defaultdict(lambda: {"runs": 0, "usd": 0.0, "usd_under_routine_tier": 0.0})
    for p in per_run:
        m = months[p["created_at"][:7]]
        m["runs"] += 1
        m["usd"] = round(m["usd"] + p["usd"], 4)
        m["usd_under_routine_tier"] = round(m["usd_under_routine_tier"] + p["usd_under_routine_tier"], 4)
    m1 = [p for p in per_run if p["workflow"] == "m1-core"]

    def mean(xs):
        xs = list(xs)
        return round(sum(xs) / len(xs), 4) if xs else None

    repo = gh(f"repos/{REPO}")
    rec = {"purpose": __doc__.splitlines()[0], "repository": REPO, "estimated": True,
           "visibility": repo.get("visibility"), "visibility_checked_utc": dt.datetime.now(dt.timezone.utc).strftime(
               "%Y-%m-%dT%H:%M:%SZ"),
           "definitions": {
               "usd": "ESTIMATED GROSS USAGE at list rates (job minutes rounded up x published rate), before the "
                      "plan's included allowance; this is NOT the actual charge",
               "actual_charges": "not readable from the development session; the owner's GitHub billing page is the "
                                 "record (spending protection and email notifications configured by the owner, "
                                 "checkpoint 18 section 9)",
               "public_repositories": "standard GitHub-hosted runners are free for public repositories; this "
                                      "repository's visibility is recorded above and is never changed here"},
           "generated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "rates_usd_per_min": RATES_USD_PER_MIN, "rates_source": RATES_SOURCE,
           "included_compute_usd_per_month": INCLUDED_USD, "rounding": "each job rounded up to a whole minute",
           "first_run_utc": min((p["created_at"] for p in per_run), default=None),
           "last_run_utc": max((p["created_at"] for p in per_run), default=None),
           "by_month": dict(sorted(months.items())),
           "m1_core": {"runs": len(m1), "binding_runs": sum(p["binding"] for p in m1),
                       "mean_usd_binding_run": mean(p["usd"] for p in m1 if p["binding"]),
                       "mean_usd_routine_run_as_run": mean(p["usd"] for p in m1 if not p["binding"]),
                       "mean_usd_routine_run_under_tier": mean(p["usd_under_routine_tier"] for p in m1
                                                               if not p["binding"])},
           "runs": per_run, "jobs": jobs_out,
           "limitations": ["estimate from job durations, not the billing record",
                           "included plan allowance not subtracted; the plan is not visible from this session",
                           "cancellation of superseded routine runs is not modelled",
                           "storage (artifacts, cache) is not included"]}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: rec[k] for k in ("first_run_utc", "last_run_utc", "by_month", "m1_core")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
