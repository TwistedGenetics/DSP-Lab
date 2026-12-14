"""Summarise a binding run's committed evidence per platform (pytest, lab, smoke, selected safeguard tests, step
records) and the cross-platform comparison. Usage: d6_summary.py RUN_DIR RUN_ID SOURCE_COMMIT OUT.json"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

D, run, commit, out_path = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], Path(sys.argv[4])
out = {"run": run, "source_commit": commit, "legs": {}}
for leg in ("linux-x64", "macos-arm64", "windows-x64"):
    L = D / f"m1-results-{leg}"
    r = {}
    log = (L / "pytest.log").read_text(encoding="utf-8", errors="replace")
    m = re.findall(r"=+ (.*?) in [0-9.]+s", log)
    r["pytest"] = m[-1] if m else None
    r["exit_codes"] = (L / "exit-codes.txt").read_text(encoding="utf-8-sig").strip()
    v = json.loads((L / "validate-lab.json").read_text(encoding="utf-8"))
    r["validate_lab"] = v.get("summary")
    s = json.loads((L / "release-smoke/smoke.json").read_text(encoding="utf-8"))
    r["smoke"] = {"passed": s["passed"], "total": s["total"], "verdict": s["verdict"]}
    man = json.loads((L / "release-smoke/RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    r["bundle"] = {k: man[k] for k in ("label", "package_version", "source_commit")}
    r["ci_run_sha"] = json.loads((L / "ci-run.json").read_text(encoding="utf-8"))["GITHUB_SHA"]
    r["step_records"] = sorted(p.name for p in L.glob("*.json"))
    t = ET.parse(L / "pytest-junit.xml").getroot()
    sel, fails = {}, []
    for tc in t.iter("testcase"):
        n = tc.get("name")
        st = "passed"
        for ch in tc:
            if ch.tag in ("failure", "error"):
                st = ch.tag
                fails.append({"test": n, "kind": ch.tag, "message": (ch.get("message") or "")[:600]})
            elif ch.tag == "skipped" and st == "passed":
                st = "skipped: " + (ch.get("message") or "")[:120]
        if re.match(r"test_(crl|lab_mpm|scl|int_pvi|rel_|et2_iso|m24_et2d1|wf_)", n):
            sel[n] = st
    r["selected_tests"] = sel
    r["failures"] = fails
    out["legs"][leg] = r
c = json.loads((D / "comparison/cross_platform_comparison.json").read_text(encoding="utf-8"))
out["cross_platform"] = {k: c.get(k) for k in ("status", "checks_compared", "checks_bitwise_identical",
                                                "checks_differing", "case_verdicts_equal",
                                                "spread_within_platform_tolerance",
                                                "largest_cross_platform_difference_over_tolerance")}
out_path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
for leg, r in out["legs"].items():
    print(leg, "|", r["pytest"], "|", r["exit_codes"], "| smoke", r["smoke"], "| lab", r["validate_lab"]["counts"],
          "| sha", r["ci_run_sha"][:7], r["bundle"]["source_commit"][:7])
    print("   failures:", [f["test"] for f in r["failures"]])
    print("   records:", r["step_records"])
print(out["cross_platform"])
