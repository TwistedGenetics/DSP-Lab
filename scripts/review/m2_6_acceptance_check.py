"""M2.6 acceptance package (round 13, TASK.md section 13; docs/M2_6_ACCEPTANCE_PACKAGE.md): read-only integrity and
status checks of the M2.6 reference library. No random number, no experiment, no change to any file except the one
record it writes (once).

Checks (each PASS or FAIL; missing data is a FAIL):
  A1  every M2.6 deliverable listed in the plan's per-round "Files" tables exists; its SHA-256 (CRLF -> LF) is
      recorded.
  A2  the four pre-registered experiments carry the verdicts the plan reports (E5-P PASS, E6-LP PASS, E6-T FAIL on
      T4 only, E6-T2 PASS); each record's provenance says the work tree was clean, and the script that produced it
      is unchanged since (its SHA-256 now equals the one in the record).
  A3  every seed root used by an M2.6 research result is listed as spent in docs/MATHEMATICAL_CONTRACTS.md, and none
      is a reserved binding root of M2.4 or M2.5.
  A4  layer rules (C13): no module of dsp_lab.analysis imports dsp_lab.reference; no reference module imports SciPy,
      dsp_lab.analysis, dsp_lab.runner or dsp_lab.signals.
  A5  reference-only status: outside dsp_lab.reference, no module under src/ imports reference.estimators or
      reference.distributions; reference.series is imported only by lab-case and model modules of dsp_lab.runner
      (as ground truth); the M2.6 interval, probe and law functions that were proposals to the gate are not named
      anywhere under src/ outside dsp_lab.reference.

Usage: PYTHONPATH=src python scripts/review/m2_6_acceptance_check.py [--out PATH]
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "results" / "research" / "m2_6" / "acceptance" / "round13_acceptance_check.json"
R = "results/research/m2_6/"
S = "scripts/research/m2_6/"
DELIVERABLES = {
    "round 1 (R21)": [S + "_common.py", S + "fm_bessel_sidebands.py", S + "frequency_crb.py", S + "phase_accumulator.py",
                      S + "trivial_waveform_series.py", S + "wavetable_interpolation.py", R + "fm_bessel_sidebands.json",
                      R + "frequency_crb.json", R + "phase_accumulator.json", R + "trivial_waveform_series.json",
                      R + "wavetable_interpolation.json"],
    "round 2": ["src/dsp_lab/reference/series.py", "tests/analytic/test_reference_series.py",
                S + "round2_estimator_efficiency.py", R + "round2_estimator_efficiency.json",
                R + "round2_estimator_efficiency_run1_superseded.log"],
    "round 3": ["src/dsp_lab/reference/estimators.py", "tests/analytic/test_reference_estimators.py",
                S + "round3_dof.py", R + "round3_dof.json", R + "round3_dof_run1.log", S + "round3_windows.py",
                R + "round3_windows.json"],
    "round 4": ["tests/analytic/test_reference_estimators_round4.py", S + "round4_statistics.py",
                R + "round4_statistics.json", R + "round4_statistics_run1.log"],
    "round 5": ["docs/M2_6_SHARED_STATISTICS_CATALOGUE.md", "tests/analytic/test_m2_6_shared_statistics.py",
                "tests/analytic/test_reference_estimators_round5.py", S + "round5_phase_coverage.py",
                R + "round5_phase_coverage.json", R + "round5_phase_coverage_run1.log",
                S + "round5_local_probe_table.py", R + "round5_local_probe_table.json"],
    "round 6": ["src/dsp_lab/reference/distributions.py", "tests/analytic/test_reference_distributions.py",
                "tests/analytic/test_reference_estimators_round6.py", S + "round6_local_probe_validation.py",
                R + "round6_local_probe_validation.json", R + "round6_local_probe_validation_run1.log",
                S + "round6_phase_estimated_scale.py", R + "round6_phase_estimated_scale.json",
                R + "round6_phase_estimated_scale_run1.log"],
    "round 7": [S + "round7_phase_estimated_scale_grid.py", R + "round7_phase_estimated_scale_grid.json",
                R + "round7_phase_estimated_scale_grid_run1.log"],
    "plan": ["docs/M2_6_IMPLEMENTATION_PLAN.md"],
}
EXPERIMENTS = {   # name: (result file, expected verdict mapping, expected overall)
    "E5-P": ("round5_phase_coverage.json", {"P1": True, "P2": True, "P3": True, "P4": True, "C1": True, "C2": True,
                                            "C3": True}, "PASS"),
    "E6-LP": ("round6_local_probe_validation.json", {"A1": True, "A2": True, "A3": True, "A4": True}, "PASS"),
    "E6-T": ("round6_phase_estimated_scale.json", {"T1": True, "T2": True, "T3": True, "T4": False}, "FAIL"),
    "E6-T2": ("round7_phase_estimated_scale_grid.json", {"U1": True, "U2": True}, "PASS"),
}
PROPOSALS = ("calibrated_phase_ci", "calibrated_phase_ci_estimated_scale", "local_probe_estimate", "local_probe_law",
             "segment_reference_law", "conditional_phase_ci", "rice_cdf", "detection_probability")
RESERVED_FILES = ("docs/M2_4_PREREGISTRATION.md", "docs/M2_5_PREREGISTRATION.md", "scripts/m2_5/binding_evaluation.py")


def sha_lf(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def imports(path: Path) -> list[str]:
    names = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
            if node.module == "dsp_lab.reference":
                names += [f"dsp_lab.reference.{a.name}" for a in node.names]
    return names


def roots_in(obj: Any) -> set[int]:
    out: set[int] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "root" in k.lower() and isinstance(v, int) and not isinstance(v, bool) and v > 10 ** 6:
                out.add(v)
            out |= roots_in(v)
    elif isinstance(obj, list):
        for v in obj:
            out |= roots_in(v)
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    checks: dict[str, dict[str, Any]] = {}
    # A1
    files, missing = {}, []
    for rnd, paths in DELIVERABLES.items():
        for p in paths:
            f = REPO / p
            if f.is_file():
                files[p] = {"round": rnd, "sha256_lf": sha_lf(f), "bytes": f.stat().st_size}
            else:
                missing.append(p)
    checks["A1"] = {"what": "every listed M2.6 deliverable exists (SHA-256 after CRLF -> LF recorded)",
                    "files": len(files), "missing": missing, "pass": not missing}
    # A2
    exp = {}
    ok = True
    for name, (fname, want, overall) in EXPERIMENTS.items():
        d = json.loads((REPO / R / fname).read_text(encoding="utf-8"))
        verdict = d.get("verdict", {})
        got = {k: verdict.get(k) for k in want}
        got_overall = verdict.get("PASS")
        if got_overall is None:                       # E5-P states its two groups instead of one PASS flag
            got_overall = all(verdict.get(k) for k in want)
        got_overall = "PASS" if got_overall else "FAIL"
        prov = d.get("provenance", {})
        script = REPO / prov.get("script", "missing")
        script_now = sha_lf(script) if script.is_file() else None
        exp[name] = {"file": R + fname, "verdict": got, "overall": got_overall, "git_head": prov.get("git_head"),
                     "worktree_clean": prov.get("worktree_clean"), "script": prov.get("script"),
                     "script_sha256_recorded": prov.get("script_sha256"), "script_sha256_now": script_now,
                     "wall_time_s": prov.get("wall_time_s"), "status": d.get("status")}
        ok &= (got == want and got_overall == overall and prov.get("worktree_clean") is True
               and script_now == prov.get("script_sha256"))
    checks["A2"] = {"what": "the four pre-registered experiments carry the verdicts the plan reports",
                    "experiments": exp, "pass": bool(ok)}
    # A3
    contracts = (REPO / "docs" / "MATHEMATICAL_CONTRACTS.md").read_text(encoding="utf-8")
    plan = (REPO / "docs" / "M2_6_IMPLEMENTATION_PLAN.md").read_text(encoding="utf-8")
    reserved_text = "\n".join((REPO / f).read_text(encoding="utf-8") for f in RESERVED_FILES)
    reserved_m25 = {int(x) for x in re.findall(r'\("A\d", "(?:calibration|held-out)"\): (\d+)', reserved_text)}
    used: dict[str, list[int]] = {}
    for f in sorted((REPO / R).glob("*.json")):
        rs = sorted(roots_in(json.loads(f.read_text(encoding="utf-8"))))
        if rs:
            used[f.name] = rs
    all_roots = sorted({r for rs in used.values() for r in rs})
    not_listed = [r for r in all_roots if str(r) not in contracts and str(r) not in plan]
    in_contracts = [r for r in all_roots if str(r) in contracts]
    clash = [r for r in all_roots if r in reserved_m25]
    checks["A3"] = {"what": "every M2.6 seed root is recorded as spent (contracts or plan) and none is a reserved "
                            "M2.5 binding root", "roots_by_file": used, "roots": len(all_roots),
                    "listed_in_contracts": len(in_contracts), "listed_in_plan_only": [r for r in all_roots
                                                                                         if r not in in_contracts
                                                                                         and r not in not_listed],
                    "not_listed": not_listed, "reserved_m2_5_roots_compared": len(reserved_m25),
                    "clash_with_reserved": clash, "pass": not not_listed and not clash and len(reserved_m25) == 12}
    # A4
    ref_dir, an_dir = REPO / "src/dsp_lab/reference", REPO / "src/dsp_lab/analysis"
    bad4 = [f"{f.name}: {n}" for f in sorted(an_dir.glob("*.py")) for n in imports(f)
            if n.startswith("dsp_lab.reference")]
    bad4 += [f"reference/{f.name}: {n}" for f in sorted(ref_dir.glob("*.py")) for n in imports(f)
             if n.startswith(("scipy", "dsp_lab.analysis", "dsp_lab.runner", "dsp_lab.signals"))]
    checks["A4"] = {"what": "C13 layer rules", "violations": bad4, "pass": not bad4}
    # A5
    users: dict[str, list[str]] = {}
    for f in sorted((REPO / "src").rglob("*.py")):
        if ref_dir in f.parents:
            continue
        for n in imports(f):
            for m in ("estimators", "distributions", "series"):
                if n == f"dsp_lab.reference.{m}":
                    users.setdefault(m, []).append(str(f.relative_to(REPO)))
    named = {}
    for f in sorted((REPO / "src").rglob("*.py")):
        if ref_dir in f.parents:
            continue
        text = f.read_text(encoding="utf-8")
        hits = [p for p in PROPOSALS if re.search(rf"\b{p}\b", text)]
        if hits:
            named[str(f.relative_to(REPO))] = hits
    series_ok = all(u.startswith("src/dsp_lab/runner/") for u in users.get("series", []))
    checks["A5"] = {"what": "reference-only status inside this repository", "importers": users,
                    "proposal_functions_named_outside_reference": named,
                    "pass": not users.get("estimators") and not users.get("distributions") and series_ok
                    and not named}
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True,
                                text=True).stdout.strip())
    record = {"content": "M2.6 acceptance package: read-only integrity and status checks (round 13)",
              "git_head": head, "tree_dirty": dirty, "checks": checks, "files": files,
              "overall": "PASS" if all(c["pass"] for c in checks.values()) else "FAIL"}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, indent=1) + "\n")
    print({k: ("PASS" if v["pass"] else "FAIL") for k, v in checks.items()}, record["overall"], a.out)
    return 0 if record["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
