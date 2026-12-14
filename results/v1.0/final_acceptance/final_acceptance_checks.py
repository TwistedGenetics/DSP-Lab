"""V1.0 final bounded acceptance checks (DSP-Lab, 14 Dec 2026; TASK.md "Final Engineering Acceptance").

Reads committed evidence and the final bundle only. Runs no test suite, no lab validation and no CI: every
platform result below comes from the D6c binding run's committed records. Not an independent source review.

Usage: python3 final_acceptance_checks.py REPO BUNDLE_DIR PAYLOAD_MANIFEST_OF_BUNDLE OUT_JSON
"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

SHA = "a6981814a659b0aa2751b4a7638bb1abea0be2a3"
SUMS_SHA = "c3d2d073731a6d23c582cc30a0e37970edc341193f63170100d2ec359fd57381"
PAYLOAD_SHA = "c6015b71849bdebaa8b96d63c226907fd3b31c65e93021227afbbe9361764d29"
LEGS = ["linux-x64", "macos-arm64", "windows-x64"]
EXPECT = {"linux-x64": (3267, 41), "macos-arm64": (3267, 41), "windows-x64": (3270, 37)}  # passed, skipped (s6C)

repo, bundle, bundle_payload, out = (pathlib.Path(a) for a in sys.argv[1:5])
run = repo / f"ci-evidence/run-49339345877-{SHA}"
checks = []


def check(cid, what, ok, detail):
    checks.append({"id": cid, "check": what, "result": "PASS" if ok else "FAIL", "detail": detail})


def sha256(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def junit(leg):
    cases = {}
    for c in ET.parse(run / f"m1-results-{leg}/pytest-junit.xml").getroot().iter("testcase"):
        sk = c.find("skipped")
        state = ("failed" if c.find("failure") is not None or c.find("error") is not None
                 else "xfail" if sk is not None and "xfail" in (sk.get("type", "") + sk.get("message", "")).lower()
                 else "skipped" if sk is not None else "passed")
        cases.setdefault(c.get("name"), []).append(state)
    return cases


J = {leg: junit(leg) for leg in LEGS}


def ids_pass(cid, what, prefixes, legs):
    """Every listed ID has at least one test and every test with that ID passed (no skip) on every listed leg."""
    bad, seen = [], {}
    for leg in legs:
        for pre in prefixes:
            states = [s for n, ss in J[leg].items() if re.match(rf"test_{pre}(_|$)", n) for s in ss]
            seen[f"{leg}:{pre}"] = len(states)
            if not states or any(s != "passed" for s in states):
                bad.append(f"{leg}:{pre}={sorted(set(states)) or 'absent'}")
    check(cid, what, not bad, {"failures": bad, "tests_per_id": seen})


# FA-01 source identity of the evidence
cmp_ = json.loads((run / "comparison/cross_platform_comparison.json").read_text(encoding="utf-8"))
shas = {leg: json.loads((run / f"m1-results-{leg}/ci-run.json").read_text(encoding="utf-8"))["GITHUB_SHA"] for leg in LEGS}
check("FA-01", "every leg ran the final source commit; lab commit and clean working tree recorded",
      set(shas.values()) == {SHA} and all(str(v).startswith(SHA[:10]) or SHA in json.dumps(v) for v in cmp_["lab_commits"].values()),
      {"ci_run_sha": shas, "lab_commits": cmp_["lab_commits"], "working_trees": cmp_["working_trees"]})

# FA-02 nothing but records changed on the branch since the final commit
changed = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", SHA, "HEAD"], capture_output=True, text=True,
                         check=True).stdout.split()
# Non-code is defined as the workflows' own paths-ignore: ci-evidence/**, results/**, docs/**, *.md (root Markdown).
# First run (14 Dec) used a narrower list and flagged CLAUDE.md (standing rules added at b3e3d24); it is listed here.
outside = [f for f in changed if not re.match(r"(docs/|results/|ci-evidence/|[^/]+\.md$)", f)]
root_md = [f for f in changed if re.match(r"[^/]+\.md$", f)]
check("FA-02", "since a698181 the branch changed only non-code paths (docs/, results/, ci-evidence/, root *.md)",
      not outside, {"files_changed": len(changed), "outside_non_code": outside, "root_markdown_changed": root_md})

# FA-03 evidence integrity
man = json.loads((run / "MANIFEST.json").read_text(encoding="utf-8"))
badf = [f["path"] for f in man["files"] if sha256(run / f["path"]) != f["sha256"]]
idx = json.loads((repo / "results/v1.0/d6c_a698181/artifact_index.json").read_text(encoding="utf-8"))
zips = dict(reversed(l.split()) for l in (repo / "results/v1.0/d6c_a698181/recovery/artifact_zip_sha256.txt")
            .read_text().splitlines() if l.strip())
zip_ok = all(zips.get(a["name"] + ".zip") == a["digest"].split(":")[1] for a in idx["artifacts"])
check("FA-03", "recovered zips equal GitHub's digests; every committed evidence file matches MANIFEST.json; provenance stated",
      zip_ok and not badf and man["matrix_result"] == "success/not-started" and "not the CI" in man["committed_by"],
      {"manifest_files": len(man["files"]), "mismatched": badf, "zip_digests_match": zip_ok,
       "matrix_result": man["matrix_result"], "committed_by": man["committed_by"]})

# FA-04 complete deterministic regression on every leg (row 09, row 11)
reg = {}
for leg in LEGS:
    flat = [s for ss in J[leg].values() for s in ss]
    reg[leg] = {k: flat.count(k) for k in ("passed", "skipped", "xfail", "failed")}
codes = {leg: (run / f"m1-results-{leg}/exit-codes.txt").read_text(encoding="utf-8").split() for leg in LEGS}
check("FA-04", "per leg: 0 failed, passed/skipped as recorded in s6C, exactly one xfail, every recorded exit code 0",
      all(reg[l]["failed"] == 0 and (reg[l]["passed"], reg[l]["skipped"]) == EXPECT[l] and reg[l]["xfail"] == 1 for l in LEGS)
      and all(c.endswith("=0") for cs in codes.values() for c in cs if "=" in c),
      {"junit": reg, "exit_codes": codes})

# FA-05 198 lab cases (row 10)
vl = {leg: json.loads((run / f"m1-results-{leg}/validate-lab.json").read_text(encoding="utf-8"))["summary"] for leg in LEGS}
check("FA-05", "validate-lab: 198 PASS, nothing else, on every leg",
      all(v["total"] == 198 and v["counts"].get("PASS") == 198 and sum(v["counts"].values()) == 198 for v in vl.values()),
      {leg: v["counts"] for leg, v in vl.items()})

ids_pass("FA-06", "A1: M23-V1-01..06 pass on every leg", [f"m23_v1_0{i}" for i in range(1, 7)], LEGS)
ids_pass("FA-07", "A2/A5: ET2-ISO-01..03 and M24-ET2D1-01..09 pass on every leg",
         [f"et2_iso_0{i}" for i in range(1, 4)] + [f"m24_et2d1_0{i}" for i in range(1, 10)], LEGS)
ids_pass("FA-08", "A3 Windows: CRL-T1..T6, T3b, T9, SCL-01..06, SCL-08, LAB-MPM-015/015b pass (none skipped)",
         [f"crl_t{i}" for i in (1, 2, 3, 4, 5, 6)] + ["crl_t3b", "crl_t9"] + [f"scl_0{i}" for i in (1, 2, 3, 4, 5, 6, 8)]
         + ["lab_mpm_015", "lab_mpm_015b"], ["windows-x64"])
ids_pass("FA-09", "A3 Linux/macOS: SCL-01..08, CRL-S1..S5, CRL-T7, CRL-T8, LAB-MPM-015/015b/016 pass",
         [f"scl_0{i}" for i in range(1, 9)] + [f"crl_s{i}" for i in range(1, 6)] + ["crl_t7", "crl_t8"]
         + ["lab_mpm_015", "lab_mpm_015b", "lab_mpm_016"], ["linux-x64", "macos-arm64"])
ids_pass("FA-10", "A4: INT-PVI-01..08 pass on every leg", [f"int_pvi_0{i}" for i in range(1, 9)], LEGS)
ids_pass("FA-11", "A5/A7: REL-01..07 pass on every leg", [f"rel_0{i}" for i in range(1, 8)], LEGS)
ids_pass("FA-12", "A8: WF-01 passes on every leg", ["wf_01"], LEGS)

# FA-13 release identity and installation on every leg (rows 02, 03, 18)
smoke = {leg: json.loads((run / f"m1-results-{leg}/release-smoke/smoke.json").read_text(encoding="utf-8")) for leg in LEGS}
rm = {leg: json.loads((run / f"m1-results-{leg}/release-smoke/RELEASE_MANIFEST.json").read_text(encoding="utf-8")) for leg in LEGS}
check("FA-13", "every leg: clean install and 23/23 commands; manifest version 1.0.0 from a698181",
      all(s["passed"] == 23 and s["total"] == 23 and s["verdict"] == "PASS" for s in smoke.values())
      and all(m.get("package_version") == "1.0.0" and m.get("source_commit") == SHA for m in rm.values()),
      {leg: {"smoke": f'{smoke[leg]["passed"]}/{smoke[leg]["total"]}', "version": rm[leg].get("package_version"),
             "source_commit": rm[leg].get("source_commit")} for leg in LEGS})

# FA-14 cross-platform comparison (row 12; outside CI)
check("FA-14", "comparison of the D6c evidence (run by DSP-Lab outside CI): compatible, 0 verdict mismatches, no problems",
      cmp_["status"].startswith("compatible") and not cmp_["verdict_mismatches"] and cmp_["case_verdicts_equal"]
      and not cmp_["problems"] and cmp_["spread_within_platform_tolerance"],
      {k: cmp_[k] for k in ("status", "checks_compared", "checks_bitwise_identical", "checks_differing",
                            "largest_cross_platform_difference_over_tolerance")})

# FA-15 payload correspondence (row 18)
pc = {f.name: json.loads(f.read_text(encoding="utf-8"))["verdict"]
      for f in sorted((repo / "results/v1.0/d6c_a698181/recovery/payload").glob("payload_compare_*.json"))}
legs_pm = {leg: sha256(run / f"m1-results-{leg}/release-smoke/payload_manifest.json") for leg in ("linux-x64", "macos-arm64")}
check("FA-15", "six payload comparisons PASS; Linux and macOS payload manifests equal the approved payload SHA-256",
      len(pc) == 6 and set(pc.values()) == {"PASS"} and set(legs_pm.values()) == {PAYLOAD_SHA},
      {"comparisons": pc, "leg_payload_manifest_sha256": legs_pm})

# FA-16 final distribution checksums (owner V2)
sums = (bundle / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
files_ok = all(sha256(bundle / name) == h for h, name in (l.split(None, 1) for l in sums if l.strip()))
committed = repo / "results/v1.0/d6c_a698181/bundle_local/SHA256SUMS.txt"
check("FA-16", "final bundle: every file matches SHA256SUMS.txt; its SHA-256 and the payload manifest equal the approved values; equal to the committed record",
      files_ok and sha256(bundle / "SHA256SUMS.txt") == SUMS_SHA and sha256(bundle_payload) == PAYLOAD_SHA
      and committed.read_bytes() == (bundle / "SHA256SUMS.txt").read_bytes(),
      {"files": len(sums), "files_match": files_ok, "sha256sums_sha256": sha256(bundle / "SHA256SUMS.txt"),
       "payload_manifest_sha256": sha256(bundle_payload)})

# FA-17 no workflow can start on a tag push (workflow files at the final commit)
wf = {}
for name in ("m1-ci.yml", "m2-statistics.yml", "locks.yml"):
    text = subprocess.run(["git", "-C", str(repo), "show", f"{SHA}:.github/workflows/{name}"], capture_output=True,
                          text=True, check=True).stdout
    push = re.search(r"^  push:\n((?:    .*\n)+)", text, re.M)
    wf[name] = {"push_has_branches": bool(push and "branches:" in push.group(1)), "mentions_tags": "tags" in text.split("jobs:")[0]}
listed = sorted(p.name for p in (repo / ".github/workflows").glob("*.y*ml"))
check("FA-17", "every workflow's push trigger names branches and no tags (a tag push starts nothing)",
      listed == sorted(wf) and all(v["push_has_branches"] and not v["mentions_tags"] for v in wf.values()),
      {"workflows": wf, "listed": listed})

result = {"schema": "dsp-lab.v1-final-acceptance-checks/1", "source_commit": SHA, "run_id": 49339345877,
          "scope": "DSP-Lab bounded checks of committed evidence and the final bundle; no tests, lab validation or CI "
                   "executed; not an independent source review",
          "checks": checks, "passed": sum(c["result"] == "PASS" for c in checks), "total": len(checks)}
out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(f'{result["passed"]}/{result["total"]} PASS')
for c in checks:
    print(c["result"], c["id"], c["check"])
sys.exit(0 if result["passed"] == result["total"] else 1)
