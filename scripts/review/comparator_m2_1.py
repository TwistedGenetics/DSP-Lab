#!/usr/bin/env python3
"""LAB-M1-013 after the M2.1 additions: inject each defect of tests/integration/test_compare_platforms.py, plus
defects in M2.1-only checks, into a copy of the committed CI evidence of run 46544972242 (7349a3c) and record that
the comparator of 7349a3c rejects it with the expected code before any numerical comparison.

  python scripts/review/comparator_m2_1.py --base /tmp/m21base --out results/m2.1/verification/comparator_7349a3c.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVID = ROOT / "ci-evidence" / "run-46544972242-7349a3cfeae556eaab136eb15af413d25dab8e02"
PLATFORMS = ("m1-results-macos-arm64", "m1-results-windows-x64", "m1-results-linux-x64")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="scripts/review/compare_platforms.py at 7349a3c",
                    help="comparator description recorded in the output (the maintenance re-run names its commit)")
    a = ap.parse_args(argv)
    base = Path(a.base)
    cp = _load("compare_platforms_base", base / "scripts" / "review" / "compare_platforms.py")
    tm = _load("test_compare_platforms_base", base / "tests" / "integration" / "test_compare_platforms.py")

    def tf_expected(d: Path):
        tm._edit_report(d, lambda r: tm._first_check(r, "LAB-TF-040")["expected"].update(
            value=(tm._first_check(r, "LAB-TF-040")["expected"].get("value") or 0) + 1))

    def tf_tolerance(d: Path):
        tm._edit_report(d, lambda r: tm._first_check(r, "LAB-TF-N11")["tolerance"].update(value=1.0))

    def tf_missing(d: Path):
        def f(r):
            res = next(x for x in r["results"] if x["test_id"] == "LAB-TF-040")
            res["checks"].pop()
        tm._edit_report(d, f)

    def dup_ids(d: Path):
        tm._edit_report(d, lambda r: r["results"].append(dict(r["results"][0])))

    def transfer_revision(d: Path):
        env = json.loads((d / "environment.json").read_text(encoding="utf-8"))
        env["analyzer_methods"]["transfer.h-estimate"] = 3
        (d / "environment.json").write_text(json.dumps(env), encoding="utf-8")

    cases = list(tm.NEGATIVE) + [
        ("M2.1 check expected value (LAB-TF-040)", tf_expected, "EXPECTED_MISMATCH"),
        ("M2.1 check tolerance (LAB-TF-N11)", tf_tolerance, "TOLERANCE_MISMATCH"),
        ("M2.1 check missing (LAB-TF-040)", tf_missing, "MISSING_CHECKS"),
        ("duplicate test identifiers", dup_ids, "INVALID_REPORT"),
        ("transfer.h-estimate revision 4 -> 3 in one environment", transfer_revision, None)]
    out = {"evidence": EVID.name, "comparator": a.label, "cases": []}
    with tempfile.TemporaryDirectory() as td:
        rc, res = cp.run([str(EVID / p) for p in PLATFORMS])
        out["unmodified"] = {"exit": rc, "status": res.get("status"), "checks_compared": res.get("checks_compared")}
        for name, fn, code in cases:
            work = Path(td) / name.replace(" ", "_").replace("/", "_")
            dirs = []
            for p in PLATFORMS:
                shutil.copytree(EVID / p, work / p)
                dirs.append(work / p)
            fn(dirs[1])
            rc, res = cp.run([str(x) for x in dirs])
            codes = sorted({q["code"] for q in res.get("problems", [])})
            out["cases"].append({"defect": name, "expected_code": code, "exit": rc, "codes": codes,
                                 "rejected": rc == 2, "expected_code_reported": code is None or code in codes,
                                 "numerical_comparison_performed": "checks_compared" in res})
    out["all_rejected"] = all(c["rejected"] for c in out["cases"])
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"unmodified": out["unmodified"], "rejected": sum(c["rejected"] for c in out["cases"]),
                      "of": len(out["cases"]), "not_rejected": [c["defect"] for c in out["cases"] if not c["rejected"]],
                      "unexpected_code": [c["defect"] for c in out["cases"] if not c["expected_code_reported"]]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
