#!/usr/bin/env bash
# Runs the complete M1 evidence set and writes it to results/m1/<platform-tag>/.
# Never masks failures: the script exits non-zero if pytest or validate-lab do.
# Usage: scripts/run_m1_checks.sh                 (after scripts/bootstrap.sh)
#        PYTHON=python3 PYTHONPATH=src scripts/run_m1_checks.sh   (no venv)
set -uo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
TAG="$("$PY" -c 'import sys, platform; print(f"{sys.platform}-{platform.machine().lower()}")')"
OUT="results/m1/${TAG}"
mkdir -p "$OUT"
"$PY" -m dsp_lab env > "$OUT/environment.json"
"$PY" -m pip freeze --all > "$OUT/pip-freeze.txt" 2>/dev/null || echo "pip freeze unavailable" > "$OUT/pip-freeze.txt"
"$PY" -m pytest --junitxml="$OUT/pytest-junit.xml" 2>&1 | tee "$OUT/pytest.log"
PYTEST_RC=${PIPESTATUS[0]}
"$PY" -m dsp_lab validate-lab --out-dir "$OUT" 2>&1 | tee "$OUT/validate-lab.log"
VAL_RC=${PIPESTATUS[0]}
echo "pytest exit=${PYTEST_RC} validate-lab exit=${VAL_RC}" | tee "$OUT/exit-codes.txt"
if [ "$PYTEST_RC" -ne 0 ] || [ "$VAL_RC" -ne 0 ]; then exit 1; fi
