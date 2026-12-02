#!/usr/bin/env python3
"""Final manifest integrity verification of the proposed M2.2 baseline, revision 2 (checkpoint 18 section 1).

Checkpoint 18 recommends formal bounded engineering acceptance of baseline revision 2 "subject to final manifest
integrity verification and owner approval". This script performs that verification from git objects, without
regenerating or modifying anything, and writes one record:

  I-1  the revision-2 manifest is the committed file with the SHA-256 published in M2_2_BASELINE.proposed-r2.md,
       unchanged since the commit that added it (d3dd401);
  I-2  baseline commit 24f0de9 exists; its tree and its src/ tree equal the manifest; the implementation commit's
       src/ tree equals the baseline's;
  I-3  every evidence file (1302) has the recorded LF-normalised SHA-256 at the baseline commit AND at HEAD;
  I-4  the 22 retained fixtures and the 10 gate-enforcement files likewise;
  I-5  the nine frozen M2.2 sources match FROZEN.json at the baseline commit AND at HEAD;
  I-6  the held-out result is the same file as in revision 1, at the baseline commit and at HEAD (not rerun);
  I-7  revision 1's manifest is byte-identical to the hash recorded by revision 2;
  I-8  the CI evidence commit holds the run directory; each platform's validate-lab report at that commit has 146/146
       PASS with the recorded case verdicts;
  I-9  the configuration files 1.0.0-7.0.0 have the recorded canonical hashes at HEAD and the default is 4.0.0;
  I-10 the gate demonstration record met all 14 expected outcomes on a clean tree; F-M2.2-C1 is recorded open;
       the 2.5 kHz restriction is present in the enforcement code at HEAD;
  I-11 the proposed tag m2.2-baseline does not exist locally or on the remote (acceptance not pre-empted).

  python scripts/review/m2_2_acceptance_integrity.py --out results/m2.2/acceptance/manifest_integrity_r2.json
Exit 0 when every check holds, 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "review"))
import baseline_manifest as BM  # noqa: E402

R2 = "docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed-r2.json"
R2_MD = "docs/governance/baselines/M2_2_BASELINE.proposed-r2.md"
R1 = "docs/governance/baselines/M2_2_BASELINE_MANIFEST.proposed.json"
R2_PUBLISHED_SHA256 = "0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d"
R2_ADDED_AT = "d3dd401"
TAG = "m2.2-baseline"


def git(*a: str, check: bool = True) -> str:
    p = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise RuntimeError(f"git {' '.join(a)}: {p.stderr.strip()}")
    return p.stdout.strip()


def show(rev: str, path: str) -> bytes | None:
    p = subprocess.run(["git", "show", f"{rev}:{path}"], cwd=ROOT, capture_output=True)
    return p.stdout if p.returncode == 0 else None


def lf_entries(entries: list[dict], revs: tuple[str, ...]) -> dict:
    out = {}
    for rev in revs:
        data = BM.committed_contents([e["path"] for e in entries], ROOT, rev)
        bad = [e["path"] for e in entries if data[e["path"]] is None or BM.lf_sha256(data[e["path"]]) != e["sha256_lf"]]
        out[rev] = {"checked": len(entries), "mismatched": bad}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    head = git("rev-parse", "HEAD")
    clean = git("status", "--porcelain") == ""
    raw = show("HEAD", R2)
    m = json.loads(raw)
    s = m["m2_2"]
    base = m["commit"]
    checks: dict[str, dict] = {}

    md = show("HEAD", R2_MD).decode("utf-8")
    checks["I-1"] = {"sha256_head": hashlib.sha256(raw).hexdigest(), "published": R2_PUBLISHED_SHA256,
                     "published_in_md": R2_PUBLISHED_SHA256 in md,
                     "unchanged_since_added": show(R2_ADDED_AT, R2) == raw}
    checks["I-1"]["pass"] = (checks["I-1"]["sha256_head"] == R2_PUBLISHED_SHA256 and checks["I-1"]["published_in_md"]
                             and checks["I-1"]["unchanged_since_added"])

    tree, src_tree = git("rev-parse", f"{base}^{{tree}}"), git("rev-parse", f"{base}:src")
    impl_src = git("rev-parse", f"{m['implementation_commit']}:src")
    checks["I-2"] = {"baseline_commit": base, "tree": tree, "src_tree": src_tree, "implementation_src_tree": impl_src,
                     "pass": tree == m["tree"] and src_tree == m["baseline_source_tree"] == impl_src
                     == m["implementation_source_tree"]}

    ev = lf_entries(m["files"], (base, "HEAD"))
    checks["I-3"] = {"files": len(m["files"]), "result": ev,
                     "pass": len(m["files"]) == 1302 and not any(v["mismatched"] for v in ev.values())}

    fx = lf_entries(s["retained_fixtures"]["files"], (base, "HEAD"))
    enf = lf_entries(list(s["gate_enforcement"]["files"].values()), (base, "HEAD"))
    checks["I-4"] = {"retained_fixtures": fx, "enforcement_files": enf,
                     "pass": len(s["retained_fixtures"]["files"]) == 22 and len(s["gate_enforcement"]["files"]) == 10
                     and not any(v["mismatched"] for v in list(fx.values()) + list(enf.values()))}

    frozen = json.loads(show(base, "results/m2.2/cycle3/FROZEN.json"))["source_sha256_lf"]
    fz = {}
    for p, h in frozen.items():
        fz[p] = {"frozen": h, "baseline": BM.lf_sha256(show(base, p)), "head": BM.lf_sha256(show("HEAD", p))}
    checks["I-5"] = {"files": fz, "count": len(fz),
                     "pass": len(fz) == 9 and all(v["frozen"] == v["baseline"] == v["head"] for v in fz.values())
                     and s["frozen_source_verification"]["all_match"]}

    ho = s["statistical_results"]["heldout"]
    r1m = json.loads(show("HEAD", R1))
    r1_ho = r1m["m2_2"]["statistical_results"]["heldout"]["sha256_lf"]
    checks["I-6"] = {"path": ho["path"], "recorded": ho["sha256_lf"], "revision_1": r1_ho,
                     "baseline": BM.lf_sha256(show(base, ho["path"])), "head": BM.lf_sha256(show("HEAD", ho["path"])),
                     "verdicts": ho["verdicts"]}
    checks["I-6"]["pass"] = (ho["sha256_lf"] == r1_ho == checks["I-6"]["baseline"] == checks["I-6"]["head"]
                             and len(ho["verdicts"]) == 14 and set(ho["verdicts"].values()) == {"PASS"})

    sup = s["supersedes"]
    checks["I-7"] = {"recorded": sup["file_sha256"], "head": hashlib.sha256(show("HEAD", R1)).hexdigest()}
    checks["I-7"]["pass"] = checks["I-7"]["recorded"] == checks["I-7"]["head"]

    evc, run_dir = m["evidence_commit"], m["ci_run"]["evidence_directory"]
    plat = {}
    for name, pr in m["platform_results"].items():
        rep = json.loads(show(evc, pr["validate_lab_file"]))
        verdicts = {r["test_id"]: r["verdict"] for r in rep["results"]}
        plat[name] = {"cases": len(verdicts), "pass": sum(v == "PASS" for v in verdicts.values()),
                      "verdicts_match_manifest": verdicts == pr["case_verdicts"],
                      "file_under_run_dir": pr["validate_lab_file"].startswith(run_dir + "/")}
    checks["I-8"] = {"evidence_commit": evc, "run_dir_present": bool(git("ls-tree", "-d", evc, run_dir)),
                     "platforms": plat}
    checks["I-8"]["pass"] = checks["I-8"]["run_dir_present"] and len(plat) == 3 and all(
        p["cases"] == p["pass"] == 146 and p["verdicts_match_manifest"] and p["file_under_run_dir"]
        for p in plat.values())

    from dsp_lab import config
    cfg = {v: {"recorded": h, "head": config.load(v).sha256} for v, h in m["measurement_configurations"]["versions"].items()}
    default = json.loads(show("HEAD", "src/dsp_lab/configs/index.json")).get("default")
    checks["I-9"] = {"versions": cfg, "default_head": default,
                     "pass": all(v["recorded"] == v["head"] for v in cfg.values()) and default == "4.0.0"
                     and m["measurement_configurations"]["default"] == "4.0.0"}

    demo = s["gate_enforcement"]["demonstration"]
    gate_src = show("HEAD", "src/dsp_lab/runner/measurement_gate.py").decode("utf-8")
    xfail_src = show("HEAD", "tests/negative/test_narrowband_finding.py").decode("utf-8")
    limits = show("HEAD", "docs/LIMITATIONS_REGISTER.md").decode("utf-8")
    checks["I-10"] = {"demonstration_outcomes": len(demo["expected_outcomes_met"]),
                      "all_met": demo["all_expected_outcomes_met"], "clean_tree": demo["working_tree_clean"],
                      "F-M2.2-C1": s["open_findings"]["F-M2.2-C1"],
                      "restriction_in_gate": "MIN_VALIDATED_UPPER_HZ = 2500.0" in gate_src
                      and "OUTSIDE_VALIDATED_BANDWIDTH" in gate_src,
                      "strict_expected_failure_retained": "strict=True" in xfail_src and "F-M2.2-C1" in xfail_src,
                      "LIM-95_open_in_register": "| LIM-95 |" in limits.split("## Open: environment")[0]}
    checks["I-10"]["pass"] = (len(demo["expected_outcomes_met"]) == 14 and demo["all_expected_outcomes_met"]
                              and demo["working_tree_clean"] and checks["I-10"]["restriction_in_gate"]
                              and checks["I-10"]["strict_expected_failure_retained"]
                              and checks["I-10"]["LIM-95_open_in_register"])

    local_tag = git("tag", "-l", TAG)
    remote = subprocess.run(["git", "ls-remote", "--tags", "origin", TAG], cwd=ROOT, capture_output=True, text=True)
    checks["I-11"] = {"local": local_tag or None, "remote_query_ok": remote.returncode == 0,
                      "remote": remote.stdout.strip() or None}
    checks["I-11"]["pass"] = not local_tag and remote.returncode == 0 and not remote.stdout.strip()

    ok = all(c["pass"] for c in checks.values())
    rec = {"purpose": __doc__.splitlines()[0], "commit": head, "working_tree_clean": clean, "manifest": R2,
           "baseline_commit": base, "checks": checks, "all_pass": ok,
           "note": "verification only: nothing regenerated, rerun or modified; acceptance is the owner's decision"}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v["pass"] for k, v in checks.items()} | {"all_pass": ok, "clean": clean}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
