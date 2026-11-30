"""Render a validate-lab JSON report as a Markdown table (for review documents).

Usage: python scripts/validate_lab_to_markdown.py results/m1/<platform>/validate-lab.json
Every number is read from the JSON report; nothing is recomputed.
"""

from __future__ import annotations

import json
import sys


def margin(check: dict) -> float | None:
    """|deviation| / allowed bound for abs/rel checks, measured/bound for max checks."""
    tol = check["tolerance"]
    dev = check["deviation"]["value"]
    meas = check["measured"]["value"]
    exp = check["expected"]["value"]
    if tol["kind"] == "abs" and isinstance(dev, (int, float)) and isinstance(tol["value"], (int, float)):
        return abs(dev) / tol["value"] if tol["value"] else (0.0 if dev == 0 else float("inf"))
    if tol["kind"] == "rel" and isinstance(dev, (int, float)) and isinstance(exp, (int, float)) and exp:
        return abs(dev) / (tol["value"] * abs(exp))
    if tol["kind"] == "max" and isinstance(meas, (int, float)) and isinstance(tol["value"], (int, float)) and tol["value"] > 0:
        return max(meas, 0.0) / tol["value"]
    return None


def main(path: str) -> int:
    rep = json.load(open(path, encoding="utf-8"))
    print("| Test ID | Kind | DSP IDs | Title | Checks passed | Worst margin* | Verdict |")
    print("|---|---|---|---|---|---|---|")
    for r in rep["results"]:
        ms = [m for m in (margin(c) for c in r["checks"]) if m is not None]
        worst = f"{max(ms):.2g}" if ms else "exact"
        npass = sum(c["verdict"] == "PASS" for c in r["checks"])
        print(f"| `{r['test_id']}` | {r['kind']} | {', '.join(r['dsp_ids']) or '-'} | {r['title']} | "
              f"{npass}/{len(r['checks'])} | {worst} | {r['verdict']} |")
    s = rep["summary"]
    print(f"\n*Worst margin = largest |deviation| / allowed bound over the case's numeric checks "
          f"(1.0 would be exactly at the limit). Summary: {s['counts']}, exit code {s['exit_code']}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
