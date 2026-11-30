#!/usr/bin/env bash
# Runs the complete M1 evidence set and writes it to results/m1/<platform-tag>/.
# Never masks failures: the script exits non-zero if pytest or validate-lab do.
# Usage: scripts/run_m1_checks.sh                 (after scripts/bootstrap.sh)
#        OUT_DIR=results/m1/acceptance/x scripts/run_m1_checks.sh   (custom output directory)
#        PYTHON=python3 PYTHONPATH=src scripts/run_m1_checks.sh   (no venv)
set -uo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-.venv/bin/python}"
TAG="$("$PY" -c 'import sys, platform; print(f"{sys.platform}-{platform.machine().lower()}")')"
OUT="${OUT_DIR:-results/m1/${TAG}}"   # OUT_DIR overrides (keeps earlier evidence intact)
mkdir -p "$OUT"
"$PY" -m dsp_lab env > "$OUT/environment.json"
"$PY" -m pip freeze --all > "$OUT/pip-freeze.txt" 2>/dev/null || echo "pip freeze unavailable" > "$OUT/pip-freeze.txt"
"$PY" -m dsp_lab config verify > "$OUT/config-verify.txt" 2>&1
CFG_RC=$?
"$PY" scripts/deps/check_locks.py > "$OUT/lock-check.txt" 2>&1
LOCK_RC=$?
"$PY" scripts/deps/license_inventory.py --out "$OUT/license-inventory.json" > "$OUT/license-inventory.txt" 2>&1
LIC_RC=$?
"$PY" -m pytest --junitxml="$OUT/pytest-junit.xml" 2>&1 | tee "$OUT/pytest.log"
PYTEST_RC=${PIPESTATUS[0]}
"$PY" -m dsp_lab validate-lab --out-dir "$OUT" 2>&1 | tee "$OUT/validate-lab.log"
VAL_RC=${PIPESTATUS[0]}
echo "pytest exit=${PYTEST_RC} validate-lab exit=${VAL_RC} config-verify exit=${CFG_RC} lock-check exit=${LOCK_RC} license-inventory exit=${LIC_RC}" | tee "$OUT/exit-codes.txt"
if [ "$PYTEST_RC" -ne 0 ] || [ "$VAL_RC" -ne 0 ] || [ "$CFG_RC" -ne 0 ] || [ "$LOCK_RC" -ne 0 ] || [ "$LIC_RC" -ne 0 ]; then exit 1; fi
