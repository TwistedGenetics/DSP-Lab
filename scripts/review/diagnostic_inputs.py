"""Input validation for the proposed platform-diagnostic workflow (round 17 direction s11, R4-CI).

The workflow passes its inputs only through environment variables; this script is the single place they are read.
It accepts a platform from a fixed set and up to MAX_TESTS pytest node IDs under tests/ (file path, optionally
``::test_name`` and a parametrisation in brackets), writes them one per line to the output file, and refuses anything
else with exit 2. pytest later reads that file as arguments (no shell expansion anywhere), so an input can never
become a shell command, an option (nothing may start with ``-``), or a path outside tests/.

Usage (in the workflow):  python scripts/review/diagnostic_inputs.py --out selection.txt
Environment: DIAG_PLATFORM, DIAG_TESTS (space-separated node IDs), DIAG_REASON (free text, recorded only: 1 to 200
printable ASCII characters without backticks, so it cannot leave the code fence it is printed in; V1.0 review).
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PLATFORMS = ("linux-x64", "macos-arm64", "windows-x64")
MAX_TESTS = 20
MAX_LEN = 2000
MAX_REASON = 200
NODE = re.compile(r"tests/[A-Za-z0-9_][A-Za-z0-9_/]*\.py(::[A-Za-z_][A-Za-z0-9_]*(\[[A-Za-z0-9_.,=-]{1,80}\])?)?")


class InputRefused(ValueError):
    pass


def validate(platform: str, tests: str, repo: Path = REPO) -> list[str]:
    if platform not in PLATFORMS:
        raise InputRefused(f"platform must be one of {PLATFORMS}")
    if not tests or len(tests) > MAX_LEN or not tests.isascii():
        raise InputRefused(f"tests must be 1 to {MAX_LEN} ASCII characters")
    ids = tests.split()
    if not ids or len(ids) > MAX_TESTS:
        raise InputRefused(f"between 1 and {MAX_TESTS} node IDs")
    for t in ids:
        if not NODE.fullmatch(t):
            raise InputRefused(f"not a pytest node ID under tests/: {t!r}")
        path = t.split("::", 1)[0]
        if ".." in Path(path).parts or not (repo / path).is_file():
            raise InputRefused(f"no such test file: {path!r}")
    return ids


def validate_reason(reason: str) -> str:
    """The reason is only printed into the step summary inside a code fence (never a shell argument); it is still
    limited to printable ASCII without backticks so it cannot close the fence and add markup (V1.0 review, s9)."""
    if not reason or len(reason) > MAX_REASON or not reason.isascii() or not reason.isprintable() or "`" in reason:
        raise InputRefused(f"reason must be 1 to {MAX_REASON} printable ASCII characters without backticks")
    return reason


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        ids = validate(os.environ.get("DIAG_PLATFORM", ""), os.environ.get("DIAG_TESTS", ""))
        validate_reason(os.environ.get("DIAG_REASON", ""))
    except InputRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    a.out.write_text("\n".join(ids) + "\n", encoding="utf-8")
    print(f"diagnostic selection ({len(ids)}): DIAGNOSTIC ONLY, never binding, never evidence")
    return 0


if __name__ == "__main__":
    sys.exit(main())
