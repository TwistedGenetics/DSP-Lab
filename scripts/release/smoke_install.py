#!/usr/bin/env python3
"""Clean-installation and command-line smoke test of a DSP-Lab release-candidate bundle (V1.0 direction s7, s8, s15).

    python3.13 scripts/release/smoke_install.py --bundle DIR --work DIR [--record FILE]

Installs the bundle with its own installer (install.sh, or install.ps1 on Windows) into a NEW prefix under --work,
unpacks the bundle's source archive there, then runs every command documented in docs/OPERATIONS_GUIDE_V1.md section 3
with the installed interpreter and checks each exit code (and, where stated, the output). Writes a JSON record (one
row per command: argv, expected and actual exit code, PASS/FAIL, output tail) and exits 0 only if every row passes.
Only for an authorised environment (this workspace, a GitHub-hosted runner); never on the owner's machines.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tarfile
from pathlib import Path

WINDOWS = os.name == "nt"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bundle", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True, help="an empty or new directory")
    ap.add_argument("--record", type=Path)
    ap.add_argument("--python", default=sys.executable, help="CPython 3.13 used to create the environment")
    a = ap.parse_args(argv)
    bundle, work = a.bundle.resolve(), a.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if any(work.iterdir()):
        print(f"REFUSED: {work} is not empty", file=sys.stderr)
        return 2
    prefix = work / "prefix"
    rows: list[dict] = []

    def run(name: str, args: list[str], expect: int = 0, cwd: Path = work, contains: str | None = None) -> None:
        r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace")
        out = r.stdout + r.stderr
        ok = r.returncode == expect and (contains is None or contains in out)
        rows.append({"name": name, "argv": [str(x) for x in args], "expected_exit": expect, "exit": r.returncode,
                     "expected_text": contains, "verdict": "PASS" if ok else "FAIL", "output_tail": out[-800:]})
        print(f"{'PASS' if ok else 'FAIL'}  {name}  (exit {r.returncode}, expected {expect})", flush=True)

    if WINDOWS:
        run("install (install.ps1)", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                      str(bundle / "install.ps1"), "-Prefix", str(prefix), "-Python", a.python,
                                      "-WithTests"], cwd=bundle)
        py, exe = prefix / "Scripts" / "python.exe", prefix / "Scripts" / "dsp-lab.exe"
        pexe = prefix / "Scripts" / "dsp-lab-product.exe"
    else:
        run("install (install.sh)", ["bash", str(bundle / "install.sh"), "--prefix", str(prefix), "--python",
                                     a.python, "--with-tests"], cwd=bundle)
        py, exe = prefix / "bin" / "python", prefix / "bin" / "dsp-lab"
        pexe = prefix / "bin" / "dsp-lab-product"
    run("install refuses an existing prefix",
        (["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(bundle / "install.ps1"), "-Prefix",
          str(prefix)] if WINDOWS else ["bash", str(bundle / "install.sh"), "--prefix", str(prefix)]),
        expect=1 if WINDOWS else 73, cwd=bundle)
    src_tgz = next(bundle.glob("dsp-lab-*-source.tar.gz"))
    with tarfile.open(src_tgz) as t:
        t.extractall(work / "source", filter="data")
    src = next((work / "source").iterdir())
    d = work / "cmd"
    d.mkdir()
    D = lambda *p: str(d.joinpath(*p))  # noqa: E731
    version = json.loads((bundle / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))["package_version"]
    run("version", [str(exe), "--version"], contains=f"dsp-lab {version}")   # the manifest's version exactly
    run("environment", [str(exe), "env"], contains='"numpy"')
    run("configurations listed", [str(exe), "config", "list"], contains="* 4.0.0")
    run("configurations verified", [str(exe), "config", "verify"], contains="OK     8.0.0")
    run("lab cases listed", [str(exe), "validate-lab", "--list"], contains="LAB-LVL-001")
    run("lab subset", [str(exe), "validate-lab", "--select", "LAB-LVL-*", "--out-dir", D("lab")],
        contains="Overall: PASS")
    run("no matching case is an ERROR", [str(exe), "validate-lab", "--select", "NO-SUCH-*", "--json",
                                          D("empty.json")], expect=2)
    run("generate sine", [str(exe), "generate", "sine", "--out", D("s.wav"), "--frequency", "1000", "--amplitude",
                          "0.5", "--duration", "1.0"])
    run("analyse with expectations", [str(exe), "analyse", D("s.wav"), "--expect-frequency", "1000",
                                      "--tolerance-cents", "0.5", "--max-thd-db", "-100", "--json", D("a.json"),
                                      "--html", D("a.html")], contains="Overall: PASS")
    run("analyse a failing expectation", [str(exe), "analyse", D("s.wav"), "--expect-frequency", "1010",
                                          "--tolerance-cents", "0.5", "--json", D("af.json")], expect=1)
    run("analyse a missing file", [str(exe), "analyse", D("missing.wav")], expect=2)
    run("generate impulse", [str(exe), "generate", "impulse", "--out", D("i.wav"), "--index", "100", "--amplitude",
                             "0.5", "--samples", "4800"])
    run("latency of an identical response", [str(exe), "latency", "--stimulus", D("i.wav"), "--response", D("i.wav"),
                                             "--declared-latency", "0", "--tolerance-samples", "0.01", "--json",
                                             D("l.json")], contains="Overall: PASS")
    run("report re-rendered", [str(exe), "report", D("a.json"), "--html", D("a2.html")])
    run("product schema", [str(pexe), "schema"], contains="tg.product-validation/1")
    run("reference integration", [str(py), str(src / "scripts/integration/reference_integration.py"), "--out",
                                  D("ri")], contains="derived status: PASS")
    run("product validate", [str(pexe), "validate", D("ri", "manifest.json"), "--evidence-root", D("ri")],
        contains="VALID")
    run("product migrate", [str(pexe), "migrate",
                            str(src / "docs/integration/examples/twisted_tracker_tb3_example.json"), "--out",
                            D("draft.json")], contains="complete before it validates")
    run("product validate a draft is invalid", [str(pexe), "validate", D("draft.json")], expect=1)
    run("guard status", [str(py), str(src / "scripts/local/production_guard.py"), "status"],
        expect=77, contains="boot_identity_available")
    run("tests importable (pytest from the dev lock)", [str(py), "-m", "pytest", "--version"], cwd=src)
    rec = {"bundle": str(bundle), "python": platform.python_version(), "platform": platform.platform(),
           "machine": platform.machine(), "rows": rows, "passed": sum(r["verdict"] == "PASS" for r in rows),
           "total": len(rows)}
    rec["verdict"] = "PASS" if rec["passed"] == rec["total"] else "FAIL"
    if a.record:
        a.record.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(f"smoke: {rec['verdict']} ({rec['passed']}/{rec['total']})")
    return 0 if rec["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
