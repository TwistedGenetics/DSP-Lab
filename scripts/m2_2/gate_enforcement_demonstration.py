#!/usr/bin/env python3
"""Measurement-validity gate enforcement demonstration for the regenerated M2.2 baseline (checkpoint 17, section 1).

Exercises the four enforcement paths on recorded inputs and writes one record:

1. Python API: dsp_lab.runner.secondary_acceptance on the retained F-M2.2-C1 capture (1.2 kHz band, echo of gain 0.3
   at 250 samples). The raw analysis reports no secondary arrival (a naive absence check would PASS). The gated result
   withholds every claim, and absence_check is ERROR. An in-scope control (the same device measured to 5 kHz) is valid
   and its presence check PASSes.
2. CLI: `dsp-lab transfer --secondary-paths` on the same capture, written to WAV. The JSON gate record, the first note,
   the claim metrics, the HTML restriction banner and the console overall line are recorded.
3. Reporting: the same report with its gate record removed renders as UNGATED.
4. Evidence comparison: scripts/review/compare_platforms.py rejects a secondary-path result without a gate record
   (UNGATED_RESULT) and different gate outcomes between platforms (GATE_MISMATCH).

It also re-verifies the nine frozen M2.2 sources against results/m2.2/cycle3/FROZEN.json. No statistic is computed and no
held-out data is used. The configuration is the frozen candidate 7.0.0, read-only.

  python scripts/m2_2/gate_enforcement_demonstration.py --out results/m2.2/acceptance/gate_enforcement_demonstration.json
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, secondary as S, transfer  # noqa: E402
from dsp_lab.cli import main as cli  # noqa: E402
from dsp_lab.io import write_wav_float32  # noqa: E402
from dsp_lab.reporting import html as H  # noqa: E402
from dsp_lab.reporting.report import overall_label  # noqa: E402
from dsp_lab.runner import secondary_acceptance as A  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

CFG, FS = "7.0.0", 48000.0
FIX = ROOT / "tests" / "fixtures" / "m2_2" / "retained"
REF = "checkpoint 17 section 1 (gate enforcement demonstration)"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def _lf(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def frozen_verification() -> dict:
    fz = json.loads((ROOT / "results/m2.2/cycle3/FROZEN.json").read_text(encoding="utf-8"))
    rows = {p: {"frozen": h, "now": _lf(ROOT / p), "match": _lf(ROOT / p) == h} for p, h in fz["source_sha256_lf"].items()}
    return {"record": "results/m2.2/cycle3/FROZEN.json", "files": rows, "all_match": all(r["match"] for r in rows.values())}


def _c1():
    e = next(x for x in json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))["fixtures"]
             if x["id"] == "finding-F-M2.2-C1")
    with np.load(FIX / e["file"]) as z:
        return z["x"], z["y"], z["ref"], e


def api_path() -> dict:
    x, y, ref, e = _c1()
    with config.use(config.load(CFG)):
        est = transfer.estimate_aperiodic(x, y, FS, noise=ref, strict=False)
        res = A.analyse_and_gate(impulse.deconvolve(est, beta=e["beta"]), est)
    raw_secondary = [a for a in res.analysis.arrivals if a["interpretation"]["class"] == S.SECONDARY]
    naive_absence = "PASS" if not raw_secondary else "FAIL"
    DS = _load("ds_demo", "scripts/m2_2/detection_statistics.py")
    dev = lambda s: P.echoes(P.delay(s, 40), [(250, 0.3)])  # noqa: E731
    with config.use(config.load(CFG)):
        ir, est5 = DS.capture_sweep(dev, np.random.default_rng(7), 1e-5, "white", f2=5000.0)
        ok = A.analyse_and_gate(ir, est5)
    return {"fixture": {"id": e["id"], "file": e["file"], "sha256": _lf(FIX / e["file"]),
                        "device_truth": "main path + echo gain 0.3 at 250 samples; stimulus band 1.2 kHz"},
            "raw_secondary_arrivals_reported": len(raw_secondary),
            "naive_ungated_absence_check": naive_absence,
            "gated": {"status": res.validity.status, "codes": res.validity.codes,
                      "upper_valid_hz": res.validity.upper_valid_hz, "claims": res.record()["claims"],
                      "absence_check": A.absence_check(res, "no secondary path", REF).verdict,
                      "presence_check": A.presence_check(res, "echo present", REF).verdict,
                      "scope": res.record()["scope"]},
            "in_scope_control_5khz": {"status": ok.validity.status, "presence": ok.presence,
                                      "supporting_arrivals": ok.record()["supporting_arrivals"],
                                      "presence_check": A.presence_check(ok, "echo present", REF).verdict}}


def cli_and_report_paths(tmp: Path) -> dict:
    x, y, ref, e = _c1()
    paths = []
    for name, a in (("x", x), ("y", y), ("n", ref)):
        write_wav_float32(str(tmp / f"{name}.wav"), np.asarray(a, dtype=np.float64), FS)
        paths.append(str(tmp / f"{name}.wav"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli(["--config", CFG, "transfer", *paths[:2], "--noise", paths[2], "--secondary-paths", "--beta",
                    str(e["beta"]), "--json", str(tmp / "t.json"), "--html", str(tmp / "t.html")])
    rep = json.loads((tmp / "t.json").read_text(encoding="utf-8"))
    html = (tmp / "t.html").read_text(encoding="utf-8")
    r = rep["results"][0]
    v = r["measurements"]["secondary_paths_validity"]
    m = {x["metric"]: x for x in r["metrics"]}
    console = [ln for ln in out.getvalue().splitlines() if ln.startswith("Overall:")]
    ungated = json.loads(json.dumps(rep))
    del ungated["results"][0]["measurements"]["secondary_paths_validity"]
    return {"cli": {"exit_code": code, "record_verdict": r["verdict"], "gate_status": v["status"],
                    "conditions": [c["code"] for c in v["conditions"]], "claims": v["claims"],
                    "permitted_claims": v["permitted_claims"], "first_note": r["notes"][0],
                    "metric_absence": m["secondary_paths_absence"]["value"],
                    "metric_presence": m["secondary_paths_presence"]["value"],
                    "any_metric_states_established": any(x.get("value") == "established" for x in r["metrics"]),
                    "json_summary_overall": rep["summary"]["overall"],
                    "displayed_overall": overall_label(rep["summary"]), "console_overall_line": console},
            "html": {"restriction_banner": "Secondary paths RESTRICTED" in html,
                     "condition_shown": "OUTSIDE_VALIDATED_BANDWIDTH" in html, "ungated_marker": "UNGATED" in html},
            "reporting_ungated": {"ungated_records": A.ungated_records(ungated),
                                  "rendered_as_ungated": "UNGATED secondary-path result" in H.render(ungated)}}


def comparator_path(tmp: Path) -> dict:
    cp = _load("cp_demo", "scripts/review/compare_platforms.py")
    run = ROOT / "ci-evidence" / "run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b"
    plats = ("m1-results-macos-arm64", "m1-results-windows-x64", "m1-results-linux-x64")

    def case(gates, sub):
        dirs = []
        for p, g in zip(plats, gates):
            shutil.copytree(run / p, tmp / sub / p)
            f = tmp / sub / p / "validate-lab.json"
            rep = json.loads(f.read_text(encoding="utf-8"))
            mm = rep["results"][0].setdefault("measurements", {})
            mm["secondary_paths"] = {"status": "assessed", "arrivals": []}
            if g is not None:
                mm["secondary_paths_validity"] = g
            f.write_text(json.dumps(rep, indent=1), encoding="utf-8")
            dirs.append(str(tmp / sub / p))
        rc, out = cp.run(dirs)
        return {"exit_code": rc, "codes": sorted({q["code"] for q in out.get("problems", [])})}

    def g(status="valid", codes=(), claims=None):
        return {"gate_revision": 1, "status": status, "permitted_claims": [], "conditions": [{"code": c} for c in codes],
                "claims": claims or {"absence": "established"}}
    return {"source_evidence": run.name,
            "ungated_result": case([g(), None, g()], "a"),
            "gate_mismatch": case([g(), g("restricted", ["RESTRICTED_SENSITIVITY"], {"absence": "withheld"}), g()], "b"),
            "consistent_gates": case([g(), g(), g()], "c")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    head, clean = _git("rev-parse", "HEAD"), _git("status", "--porcelain") == ""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        rec = {"purpose": __doc__.splitlines()[0],
               "provenance": {"commit": head, "working_tree_clean": clean, "configuration": CFG,
                              "configuration_sha256": config.load(CFG).sha256,
                              "python": platform.python_version(), "numpy": np.__version__,
                              "platform": f"{sys.platform}-{platform.machine()}"},
               "frozen_sources": frozen_verification(),
               "python_api": api_path(), **cli_and_report_paths(tmp), "evidence_comparison": comparator_path(tmp)}
    api, cli_r, cmp_ = rec["python_api"], rec["cli"], rec["evidence_comparison"]
    rec["expected_outcomes_met"] = {
        "frozen_sources_unchanged": rec["frozen_sources"]["all_match"],
        "api_raw_reads_as_absence": api["raw_secondary_arrivals_reported"] == 0 and api["naive_ungated_absence_check"] == "PASS",
        "api_gated_withholds_all": set(api["gated"]["claims"].values()) == {"withheld"},
        "api_absence_check_error": api["gated"]["absence_check"] == "ERROR",
        "api_in_scope_valid_and_pass": api["in_scope_control_5khz"]["status"] == "valid"
        and api["in_scope_control_5khz"]["presence_check"] == "PASS",
        "cli_restricted_out_of_scope": cli_r["gate_status"] == "restricted"
        and "OUTSIDE_VALIDATED_BANDWIDTH" in cli_r["conditions"] and cli_r["permitted_claims"] == [],
        "cli_gate_note_first": cli_r["first_note"].startswith("SECONDARY PATHS RESTRICTED"),
        "cli_no_established_claim": not cli_r["any_metric_states_established"],
        "cli_never_displayed_pass": cli_r["displayed_overall"] == "NOT_EVALUATED",
        "html_shows_restriction": rec["html"]["restriction_banner"] and rec["html"]["condition_shown"],
        "reporting_marks_ungated": rec["reporting_ungated"]["rendered_as_ungated"],
        "comparator_rejects_ungated": cmp_["ungated_result"]["exit_code"] == 2
        and "UNGATED_RESULT" in cmp_["ungated_result"]["codes"],
        "comparator_rejects_mismatch": cmp_["gate_mismatch"]["exit_code"] == 2
        and "GATE_MISMATCH" in cmp_["gate_mismatch"]["codes"],
        "comparator_accepts_consistent": not {"UNGATED_RESULT", "GATE_MISMATCH"} & set(cmp_["consistent_gates"]["codes"]),
    }
    rec["all_expected_outcomes_met"] = all(rec["expected_outcomes_met"].values())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"commit": head, "clean": clean, "all_expected_outcomes_met": rec["all_expected_outcomes_met"],
                      "failed": [k for k, v in rec["expected_outcomes_met"].items() if not v]}, indent=1))
    return 0 if rec["all_expected_outcomes_met"] else 1


if __name__ == "__main__":
    sys.exit(main())
