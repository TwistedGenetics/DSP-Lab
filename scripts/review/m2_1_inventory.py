#!/usr/bin/env python3
"""Inventories for the retrospective M2.1 verification package (review document 9, sections 3, 9, 10, 11, 15).

  python scripts/review/m2_1_inventory.py --out results/m2.1/verification/inventory.json

Reads git objects and committed CI evidence only (no code under test is imported). Writes:
  * commits after the M2.1 baseline implementation 7349a3c and in the final corrective range, classified by the
    paths they touch (source / tests / configuration / CI / scripts / evidence / documentation);
  * the file inventory of 7349a3c by category, with blob ids;
  * measurement methods and revisions at 7349a3c and at HEAD;
  * test inventories (pytest functions, lab case identifiers) at fc6cf25 (M1 accepted), 420ac01, 7349a3c and HEAD,
    with the identifiers added and removed between them;
  * import independence of the reference and mock-processor modules;
  * the per-platform summary of the committed CI evidence of run 46544972242 (evidence commit cf27cfc).
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "7349a3cfeae556eaab136eb15af413d25dab8e02"
POINTS = {"M1 accepted (fc6cf25)": "fc6cf25e823c71c442b27934051f2e9a8fc2b979",
          "M2.1 conditional (420ac01)": "420ac013e2e4daec27f6c6634734af66e41c53d9",
          "M2.1 baseline (7349a3c)": BASE, "current HEAD": "HEAD"}
EVIDENCE = "ci-evidence/run-46544972242-7349a3cfeae556eaab136eb15af413d25dab8e02"


def git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def category(path: str) -> str:
    if path.startswith("src/dsp_lab/configs/"):
        return "configuration"
    if path.startswith("src/dsp_lab/runner/cases"):
        return "lab cases (fixtures)"
    if path.startswith("src/dsp_lab/reference/"):
        return "reference implementations"
    if path.startswith("src/dsp_lab/signals/"):
        return "stimulus generators / mock processors"
    if path.startswith("src/"):
        return "production source"
    if path.startswith("tests/"):
        return "tests"
    if path.startswith(".github/"):
        return "CI workflows"
    if path.startswith("scripts/"):
        return "scripts"
    if path.startswith(("results/", "ci-evidence/")):
        return "generated evidence"
    if path.startswith("docs/") or path.endswith(".md"):
        return "documentation"
    if path.startswith("schemas/"):
        return "schemas"
    return "build and metadata"


def commits(rng: str) -> list[dict]:
    out = []
    for line in git("log", "--reverse", "--format=%H%x09%cI%x09%s", rng).splitlines():
        sha, date, subj = line.split("\t", 2)
        files = [f for f in git("show", "--name-only", "--format=", sha).splitlines() if f]
        cats = sorted({category(f) for f in files})
        out.append({"commit": sha, "date": date, "subject": subj, "files": len(files), "categories": cats,
                    "touches_source": any(c in ("production source", "configuration", "lab cases (fixtures)",
                                                "reference implementations", "stimulus generators / mock processors")
                                          for c in cats)})
    return out


def file_inventory(rev: str) -> dict:
    inv: dict = {}
    for line in git("ls-tree", "-r", rev).splitlines():
        meta, path = line.split("\t", 1)
        blob = meta.split()[2]
        inv.setdefault(category(path), []).append({"path": path, "blob": blob})
    return {k: {"count": len(v), "files": v if k != "generated evidence" else v[:0]} | (
        {"note": "listed by count only; see docs/governance/baselines/M2_1_BASELINE_MANIFEST.json"}
        if k == "generated evidence" else {}) for k, v in sorted(inv.items())}


def methods(rev: str) -> dict:
    out = {}
    for path in git("ls-tree", "-r", "--name-only", rev, "src/dsp_lab/analysis").split():
        if not path.endswith(".py"):
            continue
        t = git("show", f"{rev}:{path}")
        mid = re.search(r'^METHOD_ID\s*=\s*"([^"]+)"', t, re.M)
        rev_ = re.search(r"^METHOD_REVISION\s*=\s*(\d+)", t, re.M)
        if mid:
            out[mid.group(1)] = {"file": path, "revision": int(rev_.group(1)) if rev_ else None}
    return out


def tests_at(rev: str) -> dict:
    fns, cases = [], set()
    for path in git("ls-tree", "-r", "--name-only", rev, "tests").split():
        if path.endswith(".py") and Path(path).name.startswith("test_"):
            tree = ast.parse(git("show", f"{rev}:{path}"))
            fns += [f"{path}::{n.name}" for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    for path in git("ls-tree", "-r", "--name-only", rev, "src/dsp_lab/runner").split():
        if path.endswith(".py"):
            cases |= set(re.findall(r'@(?:case|sp)\(\s*"(LAB-[A-Z0-9]+-[A-Z0-9]+)"', git("show", f"{rev}:{path}")))
    return {"pytest_functions": sorted(fns), "lab_cases": sorted(cases)}


def independence(rev: str) -> dict:
    out = {}
    for path in ("src/dsp_lab/reference/analytic.py", "src/dsp_lab/reference/transfer.py",
                 "src/dsp_lab/signals/generators.py", "src/dsp_lab/signals/processors.py"):
        tree = ast.parse(git("show", f"{rev}:{path}"))
        imps = sorted({(n.module or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} |
                      {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names})
        out[path] = {"imports": imps, "imports_analysis_under_test": any("analysis" in i for i in imps)}
    prov = {}
    for path in git("ls-tree", "-r", "--name-only", rev, "src/dsp_lab/runner").split():
        if Path(path).name.startswith("cases") and path.endswith(".py"):
            t = git("show", f"{rev}:{path}")
            for m in re.finditer(r'@case\(\s*"(LAB-(?:TF)-(?:0(?:2[6-9]|3\d|40)|N\d\d))".*?provenance="([^"]*)"', t, re.S):
                prov[m.group(1)] = m.group(2)
    out["corrective_action_case_provenance"] = prov
    return out


def ci_summary() -> dict:
    out = {}
    for d in sorted((ROOT / EVIDENCE).glob("m1-results-*")):
        env = json.loads((d / "environment.json").read_text())
        run = json.loads((d / "ci-run.json").read_text())
        vl = json.loads((d / "validate-lab.json").read_text())
        res = vl["results"]
        ju = ET.parse(d / "pytest-junit.xml").getroot()
        ts = ju if ju.tag == "testsuite" else ju.find("testsuite")
        pip = (d / "pip-freeze.txt").read_text().split()
        out[d.name.replace("m1-results-", "")] = {
            "commit": run["GITHUB_SHA"], "run": run["GITHUB_RUN_ID"], "image": f"{run.get('ImageOS')} {run.get('ImageVersion')}",
            "python": env["python"]["version"], "dependencies": pip,
            "configuration": {k: vl.get("measurement_config", {}).get(k) for k in ("version", "sha256")},
            "analyzer_methods": env.get("analyzer_methods"),
            "pytest": {k: int(ts.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")},
            "validate_lab": {"cases": len(res), "checks": sum(len(r.get("checks", [])) for r in res),
                             "not_pass": [r["test_id"] for r in res if r.get("verdict") != "PASS"]},
            "exit_codes": (d / "exit-codes.txt").read_text().strip()}
    cmp = json.loads((ROOT / EVIDENCE / "comparison" / "cross_platform_comparison.json").read_text())
    out["comparison"] = {k: cmp.get(k) for k in cmp if not isinstance(cmp.get(k), (list, dict)) or k in (
        "verdict", "summary", "compatible")}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    head = git("rev-parse", "HEAD").strip()
    t = {k: tests_at(v) for k, v in POINTS.items()}
    keys = list(POINTS)
    diffs = {}
    for x, y in zip(keys[:-1], keys[1:]):
        diffs[f"{x} -> {y}"] = {
            kind: {"added": sorted(set(t[y][kind]) - set(t[x][kind])), "removed": sorted(set(t[x][kind]) - set(t[y][kind]))}
            for kind in ("pytest_functions", "lab_cases")}
    res = {"head": head, "baseline": BASE,
           "commits_after_baseline": commits(f"{BASE}..HEAD"),
           "commits_final_corrective_range": commits(f"420ac013e2e4daec27f6c6634734af66e41c53d9..{BASE}"),
           "file_inventory_baseline": file_inventory(BASE),
           "methods": {"baseline": methods(BASE), "head": methods("HEAD")},
           "test_inventory_counts": {k: {kk: len(vv) for kk, vv in v.items()} for k, v in t.items()},
           "test_inventory_diffs": diffs,
           "test_inventory": t,
           "reference_independence": independence(BASE),
           "ci_evidence_46544972242": ci_summary()}
    Path(a.out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"head": head[:7], "after_baseline": len(res["commits_after_baseline"]),
                      "counts": res["test_inventory_counts"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
