"""LAB-M1-008: compare validate-lab reports and JUnit results across platforms.

Usage:
  python scripts/review/compare_platforms.py DIR [DIR ...] --out results/m1/review/cross_platform_comparison
Each DIR holds one platform's evidence (validate-lab.json, pytest-junit.xml,
environment.json, exit-codes.txt, pip-freeze.txt, ci-run.json if from CI).
Writes <out>.json and <out>.md. Every number comes from the input files.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path


def load(d: Path) -> dict:
    rep = json.loads((d / "validate-lab.json").read_text(encoding="utf-8"))
    junit = ET.parse(d / "pytest-junit.xml").getroot()
    suite = junit if junit.tag == "testsuite" else junit.find("testsuite")
    ci = json.loads((d / "ci-run.json").read_text()) if (d / "ci-run.json").is_file() else {}
    freeze = {}
    if (d / "pip-freeze.txt").is_file():
        for line in (d / "pip-freeze.txt").read_text(encoding="utf-8", errors="replace").splitlines():
            if "==" in line:
                k, v = line.split("==", 1)
                freeze[k.strip().lower()] = v.strip()
    tag = rep["environment"]["platform"]["platform_tag"] + (" (CI)" if ci else " (local)")
    return {
        "dir": str(d),
        "tag": tag,
        "report": rep,
        "junit": {k: suite.get(k) for k in ("tests", "failures", "errors", "skipped", "time")},
        "exit_codes": (d / "exit-codes.txt").read_text().strip() if (d / "exit-codes.txt").is_file() else None,
        "ci": ci,
        "freeze": freeze,
    }


def _bound(c: dict) -> float | None:
    t = c["tolerance"]
    v = t.get("value")
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return None
    if t["kind"] == "rel":
        e = c["expected"]["value"]
        return v * abs(e) if isinstance(e, (int, float)) else None
    return float(v) if t["kind"] in ("abs", "max") else None


def values(rep: dict) -> dict[tuple[str, str], tuple]:
    out = {}
    for r in rep["results"]:
        seen: dict[str, int] = {}
        for c in r["checks"]:
            label = f"{c['metric']} [{c['unit']}]" if c["unit"] else c["metric"]
            seen[label] = seen.get(label, 0) + 1
            if seen[label] > 1:
                label = f"{label} #{seen[label]}"
            out[(r["test_id"], label)] = (c["measured"]["value"], c["measured"]["value_status"], c["verdict"], _bound(c))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    plats = [load(Path(d)) for d in args.dirs]
    tags = [p["tag"] for p in plats]
    vals = {p["tag"]: values(p["report"]) for p in plats}
    keys = sorted(set().union(*[set(v) for v in vals.values()]))
    verdict_mismatch, missing, diffs = [], [], []
    identical = 0
    for k in keys:
        rows = [vals[t].get(k) for t in tags]
        if any(r is None for r in rows):
            missing.append({"check": list(k), "present_on": [t for t, r in zip(tags, rows) if r is not None]})
            continue
        if len({r[2] for r in rows}) > 1:
            verdict_mismatch.append({"check": list(k), "verdicts": {t: r[2] for t, r in zip(tags, rows)}})
        nums = [r[0] for r in rows]
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in nums):
            if len(set(nums)) == 1:
                identical += 1
            else:
                a = max(abs(x - y) for x, y in itertools.combinations(nums, 2))
                scale = max(abs(v) for v in nums)
                bound = rows[0][3]
                diffs.append({"check": list(k), "max_abs_diff": a, "max_rel_diff": a / scale if scale else math.inf,
                              "diff_over_tolerance": (a / bound) if bound else None,
                              "values": dict(zip(tags, nums))})
        elif len({repr(v) for v in nums}) == 1:
            identical += 1
        else:
            diffs.append({"check": list(k), "max_abs_diff": None, "max_rel_diff": None, "diff_over_tolerance": None,
                          "values": dict(zip(tags, nums))})
    diffs.sort(key=lambda d: -(d["diff_over_tolerance"] if d["diff_over_tolerance"] is not None else math.inf))
    worst_frac = max((d["diff_over_tolerance"] for d in diffs if d["diff_over_tolerance"] is not None), default=0.0)
    case_verdicts = {p["tag"]: {r["test_id"]: r["verdict"] for r in p["report"]["results"]} for p in plats}
    # LAB-M1-012: platform numerical tolerances come from the measurement configuration
    # recorded in the reports (all platforms must have used the same configuration).
    cfgs = {json.dumps(p["report"].get("measurement_config", {}).get("settings", {}).get("platform_numerical"),
                       sort_keys=True) for p in plats}
    pn = json.loads(next(iter(cfgs))) if len(cfgs) == 1 else None
    if pn is None:
        pn = {"require_identical_verdicts": True, "max_spread_fraction_of_tolerance": 0.1,
              "source": "fallback (reports predate measurement_config or disagree)"}
    within = worst_frac <= float(pn["max_spread_fraction_of_tolerance"])
    summary = {
        "platforms": tags,
        "lab_commits": {p["tag"]: p["report"]["environment"]["lab_revision"].get("commit") for p in plats},
        "working_trees": {p["tag"]: p["report"]["environment"]["lab_revision"].get("working_tree") for p in plats},
        "environments": {p["tag"]: {"python": p["report"]["environment"]["python"]["version"],
                                    "numpy": p["report"]["environment"]["packages"]["numpy"],
                                    "scipy": p["report"]["environment"]["packages"]["scipy"],
                                    "os": f"{p['report']['environment']['platform']['system']} "
                                          f"{p['report']['environment']['platform']['release']}",
                                    "runner_image": (f"{p['ci'].get('ImageOS')} {p['ci'].get('ImageVersion')}"
                                                     if p["ci"] else "not CI"),
                                    "run_url": p["ci"].get("run_url")} for p in plats},
        "dependency_versions": {p["tag"]: {k: p["freeze"].get(k) for k in ("numpy", "scipy", "pytest", "jsonschema")}
                                for p in plats},
        "validate_lab_summary": {p["tag"]: p["report"]["summary"] for p in plats},
        "junit": {p["tag"]: p["junit"] for p in plats},
        "exit_codes": {p["tag"]: p["exit_codes"] for p in plats},
        "checks_compared": len(keys),
        "checks_bitwise_identical": identical,
        "checks_differing": len(diffs),
        "largest_cross_platform_difference_over_tolerance": worst_frac,
        "verdict_mismatches": verdict_mismatch,
        "checks_missing_on_some_platform": missing,
        "case_verdicts_equal": len({json.dumps(v, sort_keys=True) for v in case_verdicts.values()}) == 1,
        "measurement_configs": {p["tag"]: {k: p["report"].get("measurement_config", {}).get(k)
                                           for k in ("version", "sha256")} for p in plats},
        "platform_numerical_settings": pn,
        "spread_within_platform_tolerance": within,
        "largest_differences": diffs[:25],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    md = ["# Cross-platform comparison (LAB-M1-008)", "",
          f"Platforms: {', '.join(tags)}. Generated by `scripts/review/compare_platforms.py` from the evidence files listed below.", "",
          "| Platform | lab commit | Python | NumPy | SciPy | OS / runner image | validate-lab | pytest (tests/fail/err/skip) | exit codes |",
          "|---|---|---|---|---|---|---|---|---|"]
    for p in plats:
        e, s, j = summary["environments"][p["tag"]], p["report"]["summary"], p["junit"]
        md.append(f"| {p['tag']} | `{(summary['lab_commits'][p['tag']] or '')[:10]}` | {e['python']} | {e['numpy']} | {e['scipy']} | "
                  f"{e['os']} / {e['runner_image']} | {s['counts']['PASS']}/{s['total']} PASS, exit {s['exit_code']} | "
                  f"{j['tests']}/{j['failures']}/{j['errors']}/{j['skipped']} | {p['exit_codes']} |")
    md += ["", f"- Checks compared: {len(keys)}; bitwise identical measured values: {identical}; differing: {len(diffs)}.",
           f"- Case verdicts identical on all platforms: {summary['case_verdicts_equal']}; "
           f"check-level verdict mismatches: {len(verdict_mismatch)}; checks missing somewhere: {len(missing)}.", "",
           f"- Largest spread of a measured value across platforms, as a fraction of that check's tolerance: {worst_frac:.3g} "
           f"(platform_numerical limit {pn['max_spread_fraction_of_tolerance']}: "
           f"{'within' if within else 'EXCEEDED'}).", "",
           "Measured values that differ between platforms, largest spread relative to the check's tolerance first "
           "(the relative column is relative to the largest magnitude, which is meaningless for values that are errors near 0):", "",
           "| Test ID | Check | max abs diff | diff / tolerance | max rel diff |", "|---|---|---|---|---|"]
    for d in diffs[:25]:
        a = "n/a" if d["max_abs_diff"] is None else f"{d['max_abs_diff']:.3g}"
        r = "n/a" if d["max_rel_diff"] is None else f"{d['max_rel_diff']:.3g}"
        f = "n/a" if d["diff_over_tolerance"] is None else f"{d['diff_over_tolerance']:.3g}"
        md.append(f"| `{d['check'][0]}` | {d['check'][1]} | {a} | {f} | {r} |")
    md += ["", "Evidence directories: " + ", ".join(f"`{p['dir']}`" for p in plats)]
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:12]))
    ok = summary["case_verdicts_equal"] and not verdict_mismatch and not missing and within
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
