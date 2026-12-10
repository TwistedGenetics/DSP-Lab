"""E-T2 D-1 replacement roots (docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md s3). Draws no random number.

Computes each replacement root once from its committed label with the harness's root rule, applying the
deterministic collision rule against the harness's spent, reserved, retired and test roots and every 6-19 digit
number in the repository's tracked text **at the commit that fixed the labels** (10ba87d), so the result does not
change once the roots themselves are recorded. Usage:
    python scripts/m2_4/e_t2_d1_roots.py [--at COMMIT]
Prints one line per candidate (the first non-colliding one per stage is used). Exit 0.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LABEL_COMMIT = "10ba87d"
TEMPLATE = ("DSP-LAB M2.4 round 16 E-T2 P2 tail calibration stage {s}, D-1 replacement (exploratory; never evidence "
            "for AC-RS-7)")
RETIRED = (583969405450107196, 1733417345344713010)
TEST_ROOT = 1511315349492644234


def _harness():
    spec = importlib.util.spec_from_file_location("m2_4_binding_evaluation", REPO / "scripts/m2_4/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


def numbers_in_tree(commit: str) -> set[int]:
    out = subprocess.run(["git", "grep", "-I", "-h", "-o", "-E", "[0-9]{6,}", commit], cwd=REPO,
                         capture_output=True, text=True, check=True).stdout
    return {int(m) for m in re.findall(r"(?<![0-9])[0-9]{6,19}(?![0-9])", out)}


def compute(commit: str = LABEL_COMMIT) -> list[dict]:
    H = _harness()
    banned = set(H.SPENT_ROOTS) | set(H.RESERVED_ROOTS) | set(RETIRED) | {TEST_ROOT}
    nums = numbers_in_tree(commit)
    lines = []
    for s in (1, 2):
        k = 0
        while True:
            label = TEMPLATE.format(s=s) + ("" if k == 0 else f" (collision {k})")
            r = H.root(label)
            why = "harness spent/reserved/retired/test root" if r in banned else \
                "number in the tracked text" if r in nums else None
            lines.append({"stage": s, "k": k, "label": label, "root": r, "collision": why})
            if why is None:
                break
            k += 1
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--at", default=LABEL_COMMIT)
    a = ap.parse_args(argv)
    for ln in compute(a.at):
        print(f"stage {ln['stage']} k={ln['k']} root={ln['root']} collision={ln['collision']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
