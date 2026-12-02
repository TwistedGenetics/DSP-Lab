#!/usr/bin/env python3
"""M2.5 round 2: source-level mutants of ``dsp_lab/reference/nonlinear.py`` against its test file.

The test file already contains in-process mutation tests (``monkeypatch``), which show that each check CAN catch its
mutation. This script adds the complementary evidence: each mutant is a copy of the source tree with ONE formula
perturbed, and the whole unmodified test file is run against it. A mutant is "killed" when at least one test fails.
An unmutated copy is run first as the control (it must pass completely).

The worktree's pyproject puts ``src`` first on ``sys.path`` (``pythonpath = ["src"]``), which would shadow the mutant
copy; each run therefore uses ``-c /dev/null`` with ``-W error`` (the project's "warnings are errors" setting) and
``--rootdir`` at the copy. Copies live in a temporary directory that is deleted afterwards.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round2_reference_mutants.py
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
TESTS = C.ROOT / "tests" / "analytic" / "test_reference_nonlinear.py"

MUTANTS = {
    "wrong Chebyshev coefficient (C(3,1) + 1)": (
        "return Fraction(comb(n, j), 1 << n)",
        "return Fraction(comb(n, j) + (1 if (n, j) == (3, 1) else 0), 1 << n)"),
    "missing Chebyshev DC term": (
        "            b[abs(n - 2 * j)] += scale * _cos_power_weight(n, j)",
        "            if n != 2 * j:\n                b[abs(n - 2 * j)] += scale * _cos_power_weight(n, j)"),
    "missing clip DC term": (
        "    out[0] = _pulse_dc(amplitude, t)",
        "    out[0] = 0.0"),
    "sign error in asymmetric clipping ((-1)^k -> +1)": (
        "    return -1 if k % 2 else 1",
        "    return 1"),
    "missing multinomial factor": (
        "    return factorial(n) // (factorial(r1) * factorial(s1) * factorial(r2) * factorial(s2))",
        "    return 1"),
    "IMD one-sided factor 2 missing": (
        "            coef = 2 * e\n",
        "            coef = e\n"),
    "quantiser threshold sign lost": (
        "    angles = [_crossing_angle(tau, amp) for tau in th]",
        "    angles = [_crossing_angle(abs(tau), amp) for tau in th]"),
    "trapezoid factor 2 missing (k >= 1)": (
        "        out.append(2.0 * math.fsum((y * np.cos(arg)).tolist()) / L)",
        "        out.append(math.fsum((y * np.cos(arg)).tolist()) / L)"),
    "tanh strip half-width without the factor 2": (
        "complex(-beta, math.pi / (2.0 * d)), complex(-beta, -math.pi / (2.0 * d))",
        "complex(-beta, math.pi / d), complex(-beta, -math.pi / d)"),
    "clip derivative variation 4A -> 2A": (
        "        return 4.0 * amp\n    return 4.0 * amp * max",
        "        return 2.0 * amp\n    return 4.0 * amp * max"),
}


def run(tree: Path) -> dict:
    env = dict(os.environ, PYTHONPATH=str(tree / "src"))
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-c", os.devnull, "-W", "error",
           "--rootdir", str(tree), str(TESTS)]
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(tree))
    lines = [ln for ln in r.stdout.splitlines() if " passed" in ln or " failed" in ln]
    failed = sorted({ln.split("::")[-1].split(" ")[0].split("[")[0] for ln in r.stdout.splitlines()
                     if ln.startswith("FAILED")})
    m_f = re.search(r"(\d+) failed", lines[-1]) if lines else None
    m_p = re.search(r"(\d+) passed", lines[-1]) if lines else None
    return {"summary": lines[-1] if lines else (r.stdout[-400:] + r.stderr[-400:]), "exit_code": r.returncode,
            "failed": int(m_f.group(1)) if m_f else 0, "passed": int(m_p.group(1)) if m_p else 0,
            "failing_tests": failed}


def main() -> None:
    src = SOURCE.read_text(encoding="utf-8")
    rows = {}
    with tempfile.TemporaryDirectory(prefix="m25_mutants_") as tmp:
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
    killed = {name: r["failed"] > 0 for name, r in rows.items() if name != "control (unmutated)"}
    payload = {
        "claim": "every source-level mutant of reference/nonlinear.py is killed by the unmodified test file; the "
                 "unmutated control passes",
        "test_file": str(TESTS.relative_to(C.ROOT)), "mutants": {k: {"from": v[0], "to": v[1]}
                                                                  for k, v in MUTANTS.items()},
        "runs": rows,
        "summary": {"control_passed": rows["control (unmutated)"]["failed"] == 0
                    and rows["control (unmutated)"]["exit_code"] == 0,
                    "mutants": len(killed), "killed": sum(killed.values()),
                    "survivors": [k for k, v in killed.items() if not v]},
    }
    path = C.write_result("round2_reference_mutants", payload)
    print("Round 2: source-level mutants of reference/nonlinear.py")
    for name, r in rows.items():
        print(f"  {name:50s} {r['summary']}")
    s = payload["summary"]
    print(f"  control passed: {s['control_passed']}; killed {s['killed']}/{s['mutants']}; survivors {s['survivors']}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
