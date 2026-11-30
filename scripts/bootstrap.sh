#!/usr/bin/env bash
# Reproducible install of DSP-Lab M1 into ./.venv (macOS Apple Silicon, Linux x64).
# Usage: scripts/bootstrap.sh            (uses python3.13 if present, else python3)
#        PYTHON=/path/to/python3.13 scripts/bootstrap.sh
#
# LAB-M1-009: CPython 3.13 is required; the reference patch release is in
#             .python-version (a different 3.13 patch is allowed but reported).
# LAB-M1-010: dependencies come only from the SHA-256 hashed lock files, as
#             published binary wheels (--require-hashes --only-binary=:all:).
#             pip refuses any file whose hash is not listed and any dependency
#             that is not pinned in the lock, so the environment is exactly the lock.
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-$(command -v python3.13 || command -v python3)}"
set -x   # echo every command (CI keeps this output as bootstrap.log)
"$PYTHON" scripts/check_python.py
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install --require-hashes --only-binary=:all: --no-input -r requirements/dev.lock.txt
# The lab itself (local source, no dependencies; setuptools comes from the lock).
.venv/bin/python -m pip install --no-deps --no-build-isolation --no-input -e .
.venv/bin/python -m pip check
.venv/bin/python -m dsp_lab env
