#!/usr/bin/env python3
"""Complete and verify the M2.2 freeze record (results/m2.2/statistics/FROZEN_THRESHOLDS.json).

``detection_statistics.py freeze`` records the configuration hash, the thresholds, the held-out seed root and the
SHA-256 of the analyzer and of the statistics script (which holds the trial generation, the seeds and the acceptance
criteria). This script adds what the held-out phase does not itself check but the freeze must fix:

  python scripts/m2_2/freeze_record.py complete --calibration results/m2.2/statistics/calibration.json
      adds the source commit, the git tree of src/ (every module the measurement chain uses), the LAB-SP fixture
      module hash, the analyzer method revision, both seed roots, the acceptance criteria text and the SHA-256 of
      the calibration evidence the thresholds were established on;
  python scripts/m2_2/freeze_record.py verify RESULT.json
      checks that a phase result was produced at a commit whose src/ tree is the frozen one, with a clean working
      tree, under the frozen configuration and method revision.

Exit 0 = done / verified, 1 = verification differences, 2 = could not run.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT / "results" / "m2.2" / "statistics" / "FROZEN_THRESHOLDS.json"
FIXTURES = "src/dsp_lab/runner/cases_m2_2.py"


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def _lf_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _stats_module():
    spec = importlib.util.spec_from_file_location("detection_statistics", ROOT / "scripts" / "m2_2" /
                                                  "detection_statistics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def complete(calibration: str) -> int:
    rec = json.loads(FROZEN.read_text(encoding="utf-8"))
    if _git("status", "--porcelain", "--", "src", "scripts/m2_2"):
        print("refused: src/ or scripts/m2_2/ has uncommitted changes", file=sys.stderr)
        return 2
    D = _stats_module()
    from dsp_lab.analysis import secondary as S
    cal = ROOT / calibration
    cal_rec = json.loads(cal.read_text(encoding="utf-8"))
    rec["frozen_definitions"] = {
        "source_commit": _git("rev-parse", "HEAD"),
        "src_tree": _git("rev-parse", "HEAD:src"),
        "fixture_module_sha256_lf": {FIXTURES: _lf_sha256(ROOT / FIXTURES)},
        "method": {"id": S.METHOD_ID, "revision": S.METHOD_REVISION},
        "seed_roots": {"calibration": D.CALIBRATION_ROOT, "heldout": D.HELDOUT_ROOT},
        "acceptance_criteria": D.ACCEPTANCE,
        "mutations_required": list(D.MUTATIONS_REQUIRED),
        "calibration_evidence": {"path": calibration, "sha256_lf": _lf_sha256(cal),
                                 "provenance": cal_rec["provenance"],
                                 "verdicts": {k: v["verdict"] for k, v in cal_rec["acceptance"]["criteria"].items()}},
        "note": "src_tree is the git tree of src/ at the freeze; a held-out result is valid only if produced at a "
                "commit with the same src/ tree and a clean working tree (freeze_record.py verify)",
    }
    FROZEN.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rec["frozen_definitions"], indent=1))
    return 0


def verify(result: str) -> int:
    rec = json.loads(FROZEN.read_text(encoding="utf-8"))
    fd = rec["frozen_definitions"]
    res = json.loads((ROOT / result).read_text(encoding="utf-8"))
    prov = res["provenance"]
    problems = []
    tree = _git("rev-parse", f"{prov['commit']}:src")
    if tree != fd["src_tree"]:
        problems.append(f"src/ tree at {prov['commit']} is {tree}, frozen {fd['src_tree']}")
    if prov.get("working_tree_modified"):
        problems.append("the result was produced with a modified working tree")
    if prov["configuration"]["sha256"] != rec["configuration"]["sha256"]:
        problems.append("configuration hash differs from the frozen one")
    if prov["method"] != fd["method"]:
        problems.append(f"method {prov['method']} differs from the frozen {fd['method']}")
    if res.get("seed_root") is not None and res["phase"] == "heldout" and res["seed_root"] != fd["seed_roots"]["heldout"]:
        problems.append("held-out seed root differs from the frozen one")
    print(json.dumps({"result": result, "commit": prov["commit"], "src_tree": tree, "problems": problems}, indent=1))
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("complete")
    c.add_argument("--calibration", required=True)
    v = sub.add_parser("verify")
    v.add_argument("result")
    a = ap.parse_args(argv)
    try:
        return complete(a.calibration) if a.cmd == "complete" else verify(a.result)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
