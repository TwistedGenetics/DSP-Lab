"""Interpreter policy check used by the bootstrap scripts (LAB-M1-009).

CPython 3.13 is the only supported series. The reference patch release is
recorded in .python-version; another 3.13 patch is accepted with a warning
(results record the actual version) but is not a reference environment.
Exit 1 for an unsupported interpreter."""

from __future__ import annotations

import platform
import sys
from pathlib import Path


def main() -> int:
    here = Path(__file__).resolve().parent                  # a release bundle keeps .python-version beside this file
    ref_file = here / ".python-version" if (here / ".python-version").is_file() else here.parent / ".python-version"
    ref = ref_file.read_text(encoding="utf-8").strip()
    version = platform.python_version()
    if platform.python_implementation() != "CPython":
        print(f"ERROR: CPython required, got {platform.python_implementation()}", file=sys.stderr)
        return 1
    if sys.version_info[:2] != (3, 13):
        print(f"ERROR: DSP-Lab M1 supports CPython 3.13 only (reference {ref}); got {version}", file=sys.stderr)
        return 1
    if version != ref:
        print(f"WARNING: Python {version} is not the reference patch release {ref}; results record the actual "
              "version, but this is not a reference environment.", file=sys.stderr)
    else:
        print(f"Python {version} (reference patch release)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
