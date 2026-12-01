#!/usr/bin/env python3
"""Re-introduce each original LAB-M2-011..014 defect into a copy of the frozen M2.1 baseline (7349a3c) and record
which tests and lab cases detect it (retrospective verification, review document 9 section 10).

  python scripts/review/m2_1_mutations.py --base /tmp/m21base --work /tmp/m21mut --out results/m2.1/verification/mutations_7349a3c.json [--jobs 2]

Each mutation is a literal source replacement in a fresh copy of the baseline tree (the replaced text must occur
exactly once). The full pytest suite (junit XML) and the full validate-lab run of each copy are recorded; a
mutation that no test and no lab case detects is reported as undetected.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

CONTROL = "control: unmodified copy (environment failures of a copy without .git, results and ci-evidence)"

MUTATIONS = {
    CONTROL: (None, None, None),
    "LAB-M2-011 re-wrapped combined phase step (revision 3 behaviour)": (
        "src/dsp_lab/analysis/transfer.py",
        "    tau[k] = -(d[k - 1] + d[k]) / (2.0 * dw)\n",
        "    tau[k] = -np.angle(H[k + 1] * np.conj(H[k - 1])) / (2.0 * dw)\n"),
    "LAB-M2-012 cancelling periods treated as negligible deviation (global)": (
        "src/dsp_lab/analysis/transfer.py",
        '        state = "zero_mean_with_variation"        # the analysed periods cancel: not a periodic steady state\n'
        "        dev_db = math.inf\n",
        '        state = "zero_mean_with_variation"        # the analysed periods cancel: not a periodic steady state\n'
        "        dev_db = -math.inf\n"),
    "LAB-M2-012 cancelling bins treated as negligible deviation (per bin)": (
        "src/dsp_lab/analysis/transfer.py",
        "np.where(bin_dev > 0.0, np.inf, np.nan))",
        "np.where(bin_dev > 0.0, -np.inf, np.nan))"),
    "LAB-M2-013 all-zero response reports a peak at t = 0": (
        "src/dsp_lab/analysis/impulse.py",
        "    if a.size == 0 or not np.any(np.isfinite(a) & (a > 0.0)):\n",
        "    if a.size == 0:\n"),
    "LAB-M2-014 numeric zero treated as not supplied": (
        "src/dsp_lab/runner/transfer_cmd.py",
        "    return v is not None and v is not False\n",
        "    return v not in (None, False)\n"),
}


def run_one(name: str, spec, base: Path, work: Path, py: str) -> dict:
    rel, old, new = spec
    tag = "".join(c if c.isalnum() else "_" for c in name)[:60]
    tree = work / tag
    if tree.exists():
        shutil.rmtree(tree)
    shutil.copytree(base, tree, ignore=shutil.ignore_patterns(".git", "__pycache__", "results", "ci-evidence"))
    if rel is not None:
        f = tree / rel
        text = f.read_text(encoding="utf-8")
        if text.count(old) != 1:
            return {"mutation": name, "error": f"replacement target found {text.count(old)} times in {rel}"}
        f.write_text(text.replace(old, new), encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(tree / "src"))
    junit = tree / "junit.xml"
    subprocess.run([py, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={junit}"], cwd=tree, env=env,
                   capture_output=True, text=True, timeout=3000)
    failed, total = [], 0
    if junit.exists():
        for tc in ET.parse(junit).getroot().iter("testcase"):
            total += 1
            if tc.find("failure") is not None or tc.find("error") is not None:
                failed.append(f"{tc.get('classname')}::{tc.get('name')}")
    vl = tree / "vl.json"
    subprocess.run([py, "-m", "dsp_lab", "validate-lab", "--json", str(vl)], cwd=tree, env=env, capture_output=True,
                   text=True, timeout=3000)
    cases = []
    if vl.exists():
        for r in json.loads(vl.read_text())["results"]:
            if r.get("verdict") != "PASS":
                cases.append({"case": r["test_id"], "verdict": r.get("verdict"),
                              "failed_checks": [c.get("metric") for c in r.get("checks", [])
                                                if c.get("verdict") not in ("PASS", None)][:6]})
    return {"mutation": name, "file": rel, "replaced": old and old.strip(), "with": new and new.strip(),
            "pytest_total": total,
            "pytest_failed": failed, "lab_cases_failed": cases,
            "detected": bool(failed or cases)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--only", help="run only mutations whose name contains this text; merge into --out")
    a = ap.parse_args(argv)
    base, work = Path(a.base), Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=base, capture_output=True, text=True).stdout.strip()
    todo = {n: s for n, s in MUTATIONS.items() if not a.only or a.only in n}
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        futs = {ex.submit(run_one, n, s, base, work, sys.executable): n for n, s in todo.items()}
        res = [f.result() for f in cf.as_completed(futs)]
    if a.only and Path(a.out).exists():
        old_res = [r for r in json.loads(Path(a.out).read_text())["mutations"] if r["mutation"] not in todo]
        res = old_res + res
    res.sort(key=lambda r: r["mutation"])
    ctrl = next((r for r in res if r["mutation"] == CONTROL), None)
    if ctrl:
        cset = set(ctrl["pytest_failed"])
        ccases = {c["case"] for c in ctrl["lab_cases_failed"]}
        for r in res:
            if r["mutation"] != CONTROL:
                r["pytest_failed_beyond_control"] = sorted(set(r["pytest_failed"]) - cset)
                r["lab_cases_failed_beyond_control"] = sorted({c["case"] for c in r["lab_cases_failed"]} - ccases)
                r["detected"] = bool(r["pytest_failed_beyond_control"] or r["lab_cases_failed_beyond_control"])
    Path(a.out).write_text(json.dumps({"base_commit": commit, "mutations": res}, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({r["mutation"]: (len(r.get("pytest_failed", [])), len(r.get("lab_cases_failed", [])))
                      for r in res}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
