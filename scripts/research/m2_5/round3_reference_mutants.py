#!/usr/bin/env python3
"""M2.5 round 3: source-level mutants of the round-3 additions to ``dsp_lab/reference/nonlinear.py`` (shared-record
mapping, shared exception, ADAA1 references), run against BOTH unmodified test files (round 2 and round 3).

Same harness as ``round2_reference_mutants.py``: each mutant is a copy of ``src/`` with ONE change; the copy is put
first on ``sys.path`` and the project's ``pythonpath = ["src"]`` is neutralised with ``-c /dev/null`` (round-2
finding: without it the unmutated source shadows the copy). ``-W error`` reproduces the project's warnings-as-errors.
The unmutated control runs first and must pass completely.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round3_reference_mutants.py
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

SOURCE = C.ROOT / "src" / "dsp_lab" / "reference" / "nonlinear.py"
TESTS = [C.ROOT / "tests" / "analytic" / "test_reference_nonlinear.py",
         C.ROOT / "tests" / "analytic" / "test_reference_nonlinear_round3.py"]

MUTANTS = {
    "ADAA1 kernel without 1/(n+1)": (
        "        w = a_n / (n + 1)\n",
        "        w = a_n\n"),
    "ADAA1 lines: half-sample rotation sign": (
        "        cr, sr = _cos_sin_pi(-m * v)",
        "        cr, sr = _cos_sin_pi(m * v)"),
    "ADAA1 linear response: delay sign": (
        "    return complex((1.0 + c2) / 2.0, -s2 / 2.0)",
        "    return complex((1.0 + c2) / 2.0, s2 / 2.0)"),
    "ADAA1 lines: DC doubled": (
        "            out.append(complex(real, 0.0))\n            continue",
        "            out.append(complex(2.0 * real, 0.0))\n            continue"),
    "record mapping: values of the next order": (
        "                               [row[k] for row in hist], declared)",
        "                               [row[min(k + 1, len(row) - 1)] for row in hist], declared)"),
    "record mapping: geometric condition ignored": (
        "            elif not self._geometric_ok():",
        "            elif False:"),
    "record mapping: non-convergence ignored": (
        "            if not self.converged:\n                rec.accepted = False",
        "            if False:\n                rec.accepted = False"),
    "shared exception raised without its record": (
        "                failed.to_convergence_record() if len(points) >= 2 else None)",
        "                None)"),
    "coefficient history not recorded after the first grid": (
        "        history.append(tuple(float(v) for v in cur))\n",
        "        pass\n"),
    "zero declared accuracy passed to the shared record": (
        "        declared = self.declared_accuracy if self.declared_accuracy > 0.0 else math.ulp(0.0)",
        "        declared = self.declared_accuracy"),
}


def run(tree: Path) -> dict:
    env = dict(os.environ, PYTHONPATH=str(tree / "src"))
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-c", os.devnull, "-W", "error",
           "--rootdir", str(tree), *[str(t) for t in TESTS]]
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(tree))
    lines = [ln for ln in r.stdout.splitlines() if " passed" in ln or " failed" in ln or " error" in ln]
    failed = sorted({ln.split("::")[-1].split(" ")[0].split("[")[0] for ln in r.stdout.splitlines()
                     if ln.startswith(("FAILED", "ERROR"))})
    last = lines[-1] if lines else ""
    m_f = re.search(r"(\d+) failed", last)
    m_e = re.search(r"(\d+) error", last)
    m_p = re.search(r"(\d+) passed", last)
    return {"summary": last or (r.stdout[-400:] + r.stderr[-400:]), "exit_code": r.returncode,
            "failed": (int(m_f.group(1)) if m_f else 0) + (int(m_e.group(1)) if m_e else 0),
            "passed": int(m_p.group(1)) if m_p else 0, "failing_tests": failed}


def main() -> None:
    src = SOURCE.read_text(encoding="utf-8")
    rows = {}
    with tempfile.TemporaryDirectory(prefix="m25r3_mutants_") as tmp:
        control = Path(tmp) / "control"
        shutil.copytree(C.ROOT / "src", control / "src")
        rows["control (unmutated)"] = run(control)
        for name, (old, new) in MUTANTS.items():
            if src.count(old) != 1:
                raise SystemExit(f"mutant '{name}': target text found {src.count(old)} times")
            tree = Path(tmp) / re.sub(r"\W+", "_", name)
            shutil.copytree(C.ROOT / "src", tree / "src")
            (tree / "src" / "dsp_lab" / "reference" / "nonlinear.py").write_text(src.replace(old, new),
                                                                                  encoding="utf-8")
            rows[name] = run(tree)
    killed = {name: r["failed"] > 0 or r["exit_code"] != 0 for name, r in rows.items()
              if name != "control (unmutated)"}
    payload = {
        "claim": "every source-level mutant of the round-3 additions to reference/nonlinear.py is killed by the "
                 "unmodified test files; the unmutated control passes",
        "test_files": [str(t.relative_to(C.ROOT)) for t in TESTS],
        "mutants": {k: {"from": v[0], "to": v[1]} for k, v in MUTANTS.items()}, "runs": rows,
        "summary": {"control_passed": rows["control (unmutated)"]["failed"] == 0
                    and rows["control (unmutated)"]["exit_code"] == 0,
                    "mutants": len(killed), "killed": sum(killed.values()),
                    "survivors": [k for k, v in killed.items() if not v]},
    }
    path = C.write_result("round3_reference_mutants", payload)
    print("Round 3: source-level mutants of the round-3 additions")
    for name, r in rows.items():
        print(f"  {name:55s} {r['summary']}")
    s = payload["summary"]
    print(f"  control passed: {s['control_passed']}; killed {s['killed']}/{s['mutants']}; survivors {s['survivors']}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
