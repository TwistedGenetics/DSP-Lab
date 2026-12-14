#!/usr/bin/env bash
# Isolated install of a DSP-Lab release-candidate bundle (V1.0 direction s7). macOS arm64, Linux x64.
#
#   ./install.sh --prefix ~/dsp-lab/1.0.0rc2 [--python python3.13] [--with-tests]
#
# Run from the unpacked bundle directory (the one holding SHA256SUMS.txt). Steps, each refused on failure:
#   1. every file of the bundle matches SHA256SUMS.txt;
#   2. the interpreter is CPython 3.13 (check_python.py; another 3.13 patch is reported, not refused);
#   3. a new virtual environment at --prefix (which must not exist yet: an install never overwrites another);
#   4. dependencies only from the hashed lock (--require-hashes, binary wheels only): runtime.lock.txt, or
#      dev.lock.txt with --with-tests (pytest and jsonschema for the regression suite in the source archive);
#   5. the DSP-Lab wheel, without dependencies and without an index;
#   6. pip check, `dsp-lab --version`, `dsp-lab config verify` and a short validate-lab smoke run.
# Nothing is written outside --prefix. Uninstall: delete the --prefix directory. Upgrade and rollback: install the new
# bundle under a new prefix; the old prefix stays usable until you delete it (docs/INSTALL_V1.md).
set -euo pipefail
PREFIX="" PY="${PYTHON:-}" LOCK="runtime.lock.txt"
while [ $# -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX="$2"; shift 2 ;;
    --python) PY="$2"; shift 2 ;;
    --with-tests) LOCK="dev.lock.txt"; shift ;;
    *) echo "unknown argument: $1" >&2; exit 64 ;;
  esac
done
[ -n "$PREFIX" ] || { echo "--prefix DIR is required" >&2; exit 64; }
cd "$(dirname "$0")"
[ -e "$PREFIX" ] && { echo "REFUSED: $PREFIX already exists; choose a new prefix (an install never overwrites)" >&2; exit 73; }
if command -v sha256sum >/dev/null 2>&1; then sha256sum -c --strict SHA256SUMS.txt
else shasum -a 256 -c SHA256SUMS.txt; fi
WHEEL=$(ls dsp_lab-*-py3-none-any.whl)
[ "$(printf '%s\n' "$WHEEL" | wc -l)" -eq 1 ] || { echo "REFUSED: exactly one wheel expected" >&2; exit 65; }
PY="${PY:-$(command -v python3.13 || command -v python3)}"
"$PY" check_python.py
"$PY" -m venv "$PREFIX"
"$PREFIX/bin/python" -m pip install --require-hashes --only-binary=:all: --no-input -r "$LOCK"
"$PREFIX/bin/python" -m pip install --no-deps --no-index --no-input "$WHEEL"
"$PREFIX/bin/python" -m pip check
"$PREFIX/bin/dsp-lab" --version
"$PREFIX/bin/dsp-lab" config verify
"$PREFIX/bin/dsp-lab" validate-lab --select 'LAB-FFT-*' --out-dir "$PREFIX/install-smoke"
echo "DSP-Lab installed in $PREFIX (run: $PREFIX/bin/dsp-lab --help)"
