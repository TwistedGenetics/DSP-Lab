#!/usr/bin/env python3
"""Write the REGENERATED proposed M2.2 baseline manifest, revision 2 (checkpoint 17, section 1).

Checkpoint 17 asks for the proposed M2.2 baseline to be regenerated so that it includes the production
measurement-validity gate enforcement, while the previous proposal and all historical evidence are preserved. This
script:

* produces the core manifest with scripts/review/baseline_manifest.py and the M2.2 sections with
  scripts/review/m2_2_baseline_manifest.py (both unchanged, so revision 1 stays reproducible), all read from git
  objects at the baseline commit;
* updates the sections that changed since revision 1: the limitations rows (LIM-73..100), the open findings
  (F-M2.1-A1/A2 corrected; F-M2.2-C1 open);
* adds:
  - ``supersedes``: revision 1 (path, file SHA-256 and baseline commit), preserved byte-identical;
  - ``gate_enforcement``: the enforcement modules, tests and comparator with their hashes at the baseline commit, and
    the demonstration record (results/m2.2/acceptance/gate_enforcement_demonstration.json) with its outcome;
  - ``frozen_source_verification``: the nine frozen sources recomputed from git objects at the baseline commit against
    results/m2.2/cycle3/FROZEN.json;
  - ``m2_1_corrections``: the A1/A2 correction evidence;
  - ``checkpoint_17_conditions``: each condition of checkpoint 17 section 1 and the evidence that it holds.

The manifest is a proposal: status "proposed", accepted_by null, the tag proposed and not created.

  python scripts/review/m2_2_baseline_manifest_r2.py --commit SHA --implementation SHA --evidence-commit SHA \
      --ci-run ID --out docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed-r2.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R1 = _load("m2_2_baseline_r1", "scripts/review/m2_2_baseline_manifest.py")
BM = R1.BM
REVISION = 2
R1_PATH = "docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json"
DEMO = "results/m2.2/acceptance/gate_enforcement_demonstration.json"
ENFORCEMENT_FILES = {
    "entry_point": "src/dsp_lab/runner/secondary_acceptance.py",
    "gate": "src/dsp_lab/runner/measurement_gate.py",
    "cli_transfer_command": "src/dsp_lab/runner/transfer_cmd.py",
    "cli_summary": "src/dsp_lab/cli.py",
    "report_display": "src/dsp_lab/reporting/report.py",
    "html_rendering": "src/dsp_lab/reporting/html.py",
    "evidence_comparator": "scripts/review/compare_platforms.py",
    "tests_gate_enforcement": "tests/integration/test_secondary_acceptance.py",
    "tests_comparator_malformed": "tests/integration/test_comparator_malformed_evidence.py",
    "tests_gate": "tests/integration/test_measurement_gate.py",
}


def _sha_file(commit: str, path: str) -> str:
    return hashlib.sha256(R1._show(commit, path)).hexdigest()


def r2_sections(commit: str) -> dict:
    fz = R1._json(commit, "results/m2.2/cycle3/FROZEN.json")
    frozen = {p: {"frozen": h, "at_baseline": R1._lf(commit, p)} for p, h in fz["source_sha256_lf"].items()}
    for v in frozen.values():
        v["match"] = v["frozen"] == v["at_baseline"]
    demo = R1._json(commit, DEMO)
    r1 = R1._json(commit, R1_PATH)
    return {
        "revision": REVISION,
        "supersedes": {"path": R1_PATH, "file_sha256": _sha_file(commit, R1_PATH), "revision": 1,
                       "baseline_commit": r1["commit"], "implementation_commit": r1["implementation_commit"],
                       "ci_run": r1["ci_run"]["id"],
                       "status": "superseded proposal, preserved byte-identical (checkpoint 17 section 1)",
                       "reason": "revision 1 predates the production enforcement of the measurement-validity gate "
                                 "(review document 16 section 19 step 2)"},
        "gate_enforcement": {
            "files": {k: {"path": p, "sha256_lf": R1._lf(commit, p)} for k, p in ENFORCEMENT_FILES.items()},
            "paths_enforced": ["Python API (dsp_lab.runner.secondary_acceptance)", "CLI (transfer --secondary-paths)",
                               "reporting (JSON gate record, HTML validity block, UNGATED marking, NOT_EVALUATED "
                               "display)", "evidence comparison (UNGATED_RESULT, GATE_MISMATCH)",
                               "source tree (no direct secondary.analyse call outside the entry point and the "
                               "ground-truth lab cases)"],
            "demonstration": {"path": DEMO, "sha256_lf": R1._lf(commit, DEMO),
                              "produced_at": demo["provenance"]["commit"],
                              "working_tree_clean": demo["provenance"]["working_tree_clean"],
                              "expected_outcomes_met": demo["expected_outcomes_met"],
                              "all_expected_outcomes_met": demo["all_expected_outcomes_met"]},
            "limitations": ["LIM-99 (overall display of measurement-only reports; schema change proposed)",
                            "LIM-100 (enforcement is architectural, not language-level)"]},
        "frozen_source_verification": {"record": "results/m2.2/cycle3/FROZEN.json", "files": frozen,
                                       "all_match": all(v["match"] for v in frozen.values())},
        "m2_1_corrections": {
            "F-M2.1-A1": "corrected: DUPLICATE_KEY anywhere, nested included, with or without a manifest",
            "F-M2.1-A2": "corrected: MALFORMED_EVIDENCE / INVALID_REPORT naming the field; INTERNAL_ERROR exit 2",
            "records": {p: R1._lf(commit, p) for p in (
                "docs/reports/M2_1_COMPARATOR_CORRECTION.md",
                "results/m2.1/maintenance/a1_a2_fix_demonstration_xpass.txt",
                "results/m2.1/maintenance/comparator_field_sweep.json",
                "results/m2.1/maintenance/comparator_field_sweep_final.json")},
            "original_failing_evidence_preserved": {p: R1._lf(commit, p) for p in (
                "docs/reports/M2_1_MAINTENANCE_ADDENDUM.md",
                "results/m2.1/maintenance/comparator_closure_b4ea68b.json",
                "results/m2.1/maintenance/v1_v2_closure_tests.txt")},
            "m2_1_numerical_baseline": "unchanged (comparator only; tests/integration/test_m2_1_baseline.py)"},
        "checkpoint_17_conditions": {
            "includes_gate_enforcement": "gate_enforcement section; implementation tree equals baseline tree",
            "previous_proposal_preserved": "supersedes.file_sha256 (checked at HEAD by LAB-BL22R2-002)",
            "historical_evidence_preserved": "revision 1 LAB-BL22-003 still passes; every evidence file listed here",
            "frozen_hashes_verified": "frozen_source_verification.all_match",
            "heldout_results_preserved_not_rerun": "statistical_results.heldout (hash identical to revision 1)",
            "enforcement_demonstrated": "gate_enforcement.demonstration (API, CLI, reporting, comparison)",
            "F-M2.2-C1_open_scope_restricted": "open_findings.F-M2.2-C1; strict expected failure retained",
            "bandwidth_restriction_2_5_khz": "OUTSIDE_VALIDATED_BANDWIDTH below 2500 Hz (measurement_gate)",
            "7_0_0_not_promoted": "candidate_configuration.status",
            "4_0_0_default": "candidate_configuration.default_configuration"},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("--commit", "--implementation", "--evidence-commit", "--ci-run", "--out"):
        ap.add_argument(k, required=True)
    a = ap.parse_args(argv)
    with tempfile.TemporaryDirectory() as td:
        core = Path(td) / "core.json"
        rc = BM.main(["write", "--commit", a.commit, "--implementation", a.implementation, "--evidence-commit",
                      a.evidence_commit, "--ci-run", a.ci_run, "--baseline-id", R1.BASELINE_ID, "--title",
                      "M2.2 proposed development baseline, revision 2 (secondary paths and residual echoes; "
                      "candidate 7.0.0; production gate enforcement included)",
                      "--accepted-by", "PROPOSED - not accepted", "--acceptance-record",
                      "pending: review of the regenerated baseline and owner decision (checkpoint 17 section 1)",
                      "--out", str(core)])
        if rc != 0:
            return rc
        m = json.loads(core.read_text(encoding="utf-8"))
    if m["implementation_source_tree"] != m["baseline_source_tree"]:
        print("refused: the implementation source tree differs from the baseline source tree", file=sys.stderr)
        return 2
    m["accepted_by"] = None
    m["status"] = "proposed"
    sec = R1.m2_2_sections(m["commit"])
    sec["limitations"]["m2_2_rows"] = [f"LIM-{i}" for i in range(73, 101)]
    sec["limitations"]["enforced_by"] = ("src/dsp_lab/runner/measurement_gate.py (gate revision 1) through "
                                         "src/dsp_lab/runner/secondary_acceptance.py")
    sec["open_findings"] = {
        "F-M2.2-C1": sec["open_findings"]["F-M2.2-C1"],
        "F-M2.1-A1": {"limitation": "LIM-96", "status": "corrected (review document 16)",
                      "evidence": "tests/integration/test_m2_1_closure_addendum.py; "
                                  "tests/integration/test_comparator_malformed_evidence.py"},
        "F-M2.1-A2": {"limitation": "LIM-97", "status": "corrected (review document 16)",
                      "evidence": "tests/integration/test_comparator_malformed_evidence.py; "
                                  "results/m2.1/maintenance/comparator_field_sweep_final.json"}}
    sec["compatibility"]["m2_1_evidence_comparator"] = ("28/28 injected defects rejected; 1055/1055 malformed-field "
                                                        "replacements rejected with exit 2 "
                                                        "(results/m2.1/maintenance/comparator_field_sweep_final.json)")
    sec.update(r2_sections(m["commit"]))
    m["m2_2"] = sec
    if not (sec["frozen_source_verification"]["all_match"]
            and sec["gate_enforcement"]["demonstration"]["all_expected_outcomes_met"]):
        print("refused: frozen sources changed or the demonstration did not meet every expected outcome",
              file=sys.stderr)
        return 2
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"baseline_id": m["baseline_id"], "revision": REVISION, "commit": m["commit"],
                      "files": len(m["files"]), "fixtures": len(sec["retained_fixtures"]["files"]),
                      "status": m["status"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
