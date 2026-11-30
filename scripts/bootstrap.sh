#!/usr/bin/env bash
# Reproducible install of DSP-Lab M1 into ./.venv (macOS Apple Silicon, Linux).
# Usage: scripts/bootstrap.sh            (uses python3.13 if present, else python3)
#        PYTHON=/path/to/python3.13 scripts/bootstrap.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-$(command -v python3.13 || command -v python3)}"
"$PYTHON" -c 'import sys; assert sys.version_info >= (3, 12), "Python >= 3.12 required, got " + sys.version'
"$PYTHON" -m venv .venv
# Wheels only: numpy/scipy must never be compiled from source here, so every
# platform gets the published binary for the exact locked version.
.venv/bin/python -m pip install --only-binary=:all: -r requirements/dev.lock.txt
.venv/bin/python -m pip install --no-deps --no-build-isolation -e .
.venv/bin/python -m pip check
.venv/bin/python -m dsp_lab env
