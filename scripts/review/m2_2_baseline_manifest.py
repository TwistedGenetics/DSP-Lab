#!/usr/bin/env python3
"""Write the PROPOSED M2.2 baseline manifest (review document 13, section 11).

Follows the M2.1 baseline methodology: the core manifest is produced by scripts/review/baseline_manifest.py (unchanged;
commit, tree, implementation and baseline source trees, evidence commit, CI run, configuration hashes, per-platform
results, LF-normalised SHA-256 of every evidence file read from git objects at the baseline commit). This script adds
the M2.2 sections that review document 13 section 11 asks for, all read from git objects at the same commit:

  candidate configuration 7.0.0 (hash, status), the method registry, the pre-registered criteria (FROZEN.json and
  its criteria hash), statistical result hashes and verdicts, the test inventory hash, retained-fixture hashes, the
  limitations register hash and the M2.2 rows, mutation evidence, performance evidence, compatibility statements,
  the open findings, and a PROPOSED tag (not created).

The manifest is a proposal for owner review: "status" is "proposed", "accepted_by" is null. It does not modify the
M1 or M2.1 manifests.

  python scripts/review/m2_2_baseline_manifest.py --commit SHA --implementation SHA --evidence-commit SHA \
      --ci-run ID --out docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1].parent
_spec = importlib.util.spec_from_file_location("baseline_manifest_m22", ROOT / "scripts" / "review" / "baseline_manifest.py")
BM = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BM)

BASELINE_ID = "DSP-LAB-M2.2-BASELINE"
PROPOSED_TAG = "m2.2-baseline"
CANDIDATE = "7.0.0"
FIXTURE_ROOT = "tests/fixtures/m2_2/retained"


def _show(commit: str, path: str) -> bytes:
    return BM._git("show", f"{commit}:{path}")


def _json(commit: str, path: str):
    return json.loads(_show(commit, path))


def _lf(commit: str, path: str) -> str:
    return BM.lf_sha256(_show(commit, path))


def _ls(commit: str, root: str) -> list[str]:
    out = BM._git("ls-tree", "-r", "--name-only", commit, "--", root).decode("utf-8")
    return sorted(p for p in out.splitlines() if p)


def m2_2_sections(commit: str) -> dict:
    index = _json(commit, "src/dsp_lab/configs/index.json")
    cand = next(e for e in index["versions"] if e["version"] == CANDIDATE)
    frozen = _json(commit, "results/m2.2/cycle3/FROZEN.json")
    held = _json(commit, "results/m2.2/cycle3/heldout.json")
    calib = _json(commit, "results/m2.2/cycle3/calibration.json")
    mc = _json(commit, "results/m2.2/closure/mutation_closure_matrix.json")
    perf = _json(commit, "results/m2.2/cycle3/performance.json")
    nb = _json(commit, "results/m2.2/closure/narrowband_finding.json")
    fixtures = [{"path": p, "sha256_lf": _lf(commit, p)} for p in _ls(commit, FIXTURE_ROOT)]
    registry = {}
    for p in _ls(commit, "src/dsp_lab"):
        if p.endswith(".py"):
            for line in _show(commit, p).decode("utf-8").splitlines():
                if line.startswith("METHOD_REVISION ="):
                    registry[p] = int(line.split("=")[1].split("#")[0].strip())

    def verdicts(r):
        return {k: v.get("verdict") for k, v in r["acceptance"]["criteria"].items()}

    return {
        "candidate_configuration": {"version": CANDIDATE, "sha256": cand["sha256"],
                                    "status": "candidate: not approved, not the default, not promoted",
                                    "default_configuration": index["default"]},
        "method_registry": {"method_revision_constants": registry,
                            "note": "METHOD_REVISION per analysis module at the baseline commit; the per-platform "
                                    "analyzer_methods registry is in the CI evidence (environment.json)"},
        "frozen_sources": {"record": "results/m2.2/cycle3/FROZEN.json", "record_sha256_lf":
                           _lf(commit, "results/m2.2/cycle3/FROZEN.json"),
                           "provenance": frozen.get("provenance"),
                           "criteria_sha256": frozen.get("criteria_sha256")},
        "statistical_results": {
            "calibration": {"path": "results/m2.2/cycle3/calibration.json",
                            "sha256_lf": _lf(commit, "results/m2.2/cycle3/calibration.json"),
                            "verdicts": verdicts(calib)},
            "heldout": {"path": "results/m2.2/cycle3/heldout.json",
                        "sha256_lf": _lf(commit, "results/m2.2/cycle3/heldout.json"),
                        "seed_root": held["seed_root"], "freeze_commit": held.get("freeze_commit"),
                        "verdicts": verdicts(held), "runtime": held.get("runtime", {}).get("seconds")},
            "capture_digests": {p: _lf(commit, p) for p in _ls(commit, "results/m2.2/cycle3/archive")}},
        "test_inventory": {"path": "docs/TEST_INVENTORY.md", "sha256_lf": _lf(commit, "docs/TEST_INVENTORY.md")},
        "retained_fixtures": {"root": FIXTURE_ROOT, "files": fixtures},
        "limitations": {"path": "docs/LIMITATIONS_REGISTER.md",
                        "sha256_lf": _lf(commit, "docs/LIMITATIONS_REGISTER.md"),
                        "m2_2_rows": [f"LIM-{i}" for i in range(73, 98)],
                        "enforced_by": "src/dsp_lab/runner/measurement_gate.py (gate revision 1)"},
        "mutation_evidence": {"matrix": "results/m2.2/closure/mutation_closure_matrix.json",
                              "exposed": mc["exposed"], "mutations": mc["mutations"],
                              "levels": {r["mutation"]: r["level"] for r in mc["rows"]}},
        "performance_evidence": {"path": "results/m2.2/cycle3/performance.json",
                                 "worst_case": perf.get("worst_case_rev3"),
                                 "policy": "docs/governance/RUNTIME_POLICY.md (provisional budgets)"},
        "compatibility": {
            "configurations_1_0_0_to_6_0_0": "byte-identical; 5.0.0 / 6.0.0 outputs bitwise identical to revisions "
                                             "1 / 2 (results/m2.2/cycle3/equivalence/)",
            "m2_1_valid_estimates": "16/16 bitwise identical (results/m2.1/maintenance/v1_valid_estimates_equivalence.json)",
            "m2_1_evidence_comparator": "28/28 injected defects rejected (results/m2.1/maintenance/)",
            "m1_and_m2_1_baselines": "manifests unchanged (tests/integration/test_m2_1_baseline.py)"},
        "open_findings": {
            "F-M2.2-C1": {"limitation": "LIM-95", "evidence": "results/m2.2/closure/narrowband_finding.json",
                          "summary": nb["summary"], "enforced_scope": "OUTSIDE_VALIDATED_BANDWIDTH (< 2.5 kHz)"},
            "F-M2.1-A1": {"limitation": "LIM-96", "evidence": "tests/integration/test_m2_1_closure_addendum.py"},
            "F-M2.1-A2": {"limitation": "LIM-97", "evidence": "tests/integration/test_m2_1_closure_addendum.py"}},
        "proposed_tag": {"name": PROPOSED_TAG, "target": commit,
                         "status": "proposed only; not created (owner action after acceptance)"},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--commit", required=True)
    ap.add_argument("--implementation", required=True)
    ap.add_argument("--evidence-commit", required=True)
    ap.add_argument("--ci-run", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as td:
        core = Path(td) / "core.json"
        rc = BM.main(["write", "--commit", a.commit, "--implementation", a.implementation, "--evidence-commit",
                      a.evidence_commit, "--ci-run", a.ci_run, "--baseline-id", BASELINE_ID, "--title",
                      "M2.2 proposed development baseline (secondary paths and residual echoes; candidate 7.0.0)",
                      "--accepted-by", "PROPOSED - not accepted", "--acceptance-record",
                      "pending: independent review and owner decision (review document 13 s.22)", "--out", str(core)])
        if rc != 0:
            return rc
        m = json.loads(core.read_text(encoding="utf-8"))
    m["accepted_by"] = None
    m["status"] = "proposed"
    m["m2_2"] = m2_2_sections(m["commit"])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"baseline_id": m["baseline_id"], "commit": m["commit"], "files": len(m["files"]),
                      "fixtures": len(m["m2_2"]["retained_fixtures"]["files"]), "status": m["status"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
