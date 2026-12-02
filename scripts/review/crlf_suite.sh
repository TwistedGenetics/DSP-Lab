#!/usr/bin/env bash
# Run the pytest suite on a checkout with CRLF line endings (git core.autocrlf=true), as a Windows checkout has.
#
# Why: two binding CI runs (46874452029, 46895070009) failed on Windows x64 only, because a test hashed the raw bytes
# of a committed text file; the Linux regression cannot see that. This reproduces the Windows bytes on any platform
# (checked: the CRLF checkout gives the same SHA-256 values the Windows runner reported), so the defect class is
# found before a billable binding run. It does not replace the binding run.
#
#   scripts/review/crlf_suite.sh [DIR]        PYTHON=/path/to/python overrides .venv/bin/python
set -uo pipefail
cd "$(dirname "$0")/../.."
PY="${PYTHON:-$(pwd)/.venv/bin/python}"
DIR="${1:-/tmp/dsp-lab-crlf}"
git -c core.autocrlf=true worktree add -q --detach "$DIR" HEAD || exit 2
( cd "$DIR" && OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH="$DIR/src" "$PY" -m pytest -q -p no:cacheprovider )
rc=$?
git worktree remove --force "$DIR"
exit $rc
