"""E-T2 isolation in a dedicated pinned checkout (F-V1-1 option B, V1.0 RC1 final direction s2).

Stimulus: the pinned commit's git objects, this working tree and synthetic change lists. Reference: the committed
freeze record ``freeze_record_f_r16_8.json`` (SHA-256 LF ``b71d6f34...``) and its two superseded records. Tolerance:
exact hashes and exact sets. No test here imports the harness for a run or builds a random stream.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, REPO / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


I = _load("m2_4_e_t2_isolation", "scripts/m2_4/e_t2_isolation.py")


def _pin_present() -> bool:
    return subprocess.run(["git", "cat-file", "-e", f"{I.PIN_COMMIT}^{{commit}}"], cwd=REPO,
                          capture_output=True).returncode == 0


def test_et2_iso_01_the_pinned_commit_holds_the_frozen_experiment():
    """ET2-ISO-01. Quantity: SHA-256 (CRLF -> LF) of git blobs at the pin, exact. PASS iff the pinned commit exists
    with its recorded tree, its freeze record is b71d6f34..., both superseded records are intact and all 23 frozen
    files match the record. SKIP (stated) only when the pin is not in this clone's history (CI fetches it all)."""
    if not _pin_present():
        pytest.skip(f"pinned commit {I.PIN_COMMIT[:7]} not in this clone's history (shallow); CI uses fetch-depth 0")
    checks = I.pin_checks(REPO)
    assert [c["id"] for c in checks] == ["P1", "P2", "P3", "P4"]
    assert all(c["pass"] for c in checks), [c for c in checks if not c["pass"]]


def test_et2_iso_02_negative_controls():
    """ET2-ISO-02. Known-defect controls for the isolation checks. PASS iff (a) only a modified authorisation input
    and new files in the output directory are permitted after the pin (a modified or re-added freeze record, an edited
    frozen source, a deletion, a rename entry or a file elsewhere are each refused); (b) the version normalisation
    refuses a file with no or two version lines; (c) a non-version edit of the package file is still a mismatch after
    normalisation, while a version-only edit is not."""
    ok = [["M", I.AUTHORISATION_INPUT], ["A", I.OUTPUT_DIR + "started.json"], ["A", I.OUTPUT_DIR + "result.json"]]
    assert I.illegal_changes(ok) == []
    bad = [["M", I.FREEZE_RECORD], ["A", I.FREEZE_RECORD], ["M", "results/m2.4/e_t2_d1/freeze_record.json"],
           ["M", "src/dsp_lab/config.py"], ["D", I.AUTHORISATION_INPUT], ["A", "results/m2.4/elsewhere.json"],
           ["M", "scripts/m2_4/e_t2_p2.py"], ["R100", I.AUTHORISATION_INPUT, "x"]]
    assert I.illegal_changes(bad) == bad
    frozen = json.loads((REPO / I.FREEZE_RECORD).read_text(encoding="utf-8"))["sources_sha256_lf"][I.VERSION_FILE]
    text = (REPO / I.VERSION_FILE).read_bytes()
    assert I.lf_sha256(I.version_normalised(text)) == frozen                     # the version line is the only change
    # The control removes the line from the LF form: on a CRLF checkout (Windows) VERSION_LINE does not match the raw
    # bytes ('"' is followed by '\r'), so removing it from `text` changed nothing and the control could not fail
    # (F-V1-10, found by scripts/review/crlf_suite.sh). The removal is checked, so the control cannot be vacuous.
    no_line = I.VERSION_LINE.sub(b"", text.replace(b"\r\n", b"\n"))
    assert not I.VERSION_LINE.search(no_line)
    with pytest.raises(ValueError):
        I.version_normalised(no_line)
    with pytest.raises(ValueError):
        I.version_normalised(text + b'\n__version__ = "9"\n')
    assert I.lf_sha256(I.version_normalised(text.replace(b'__all__', b'__all__ ', 1))) != frozen
    swapped = I.VERSION_LINE.sub(b'__version__ = "7.7.7"', text.replace(b"\r\n", b"\n"))
    assert I.lf_sha256(I.version_normalised(swapped)) == frozen


def test_et2_iso_03_the_development_checkout_cannot_run_e_t2():
    """ET2-ISO-03. Quantity: SHA-256 (CRLF -> LF) of the working tree against the freeze record, exact sets. PASS iff
    the freeze record and both superseded records are preserved here; no frozen file differs except
    src/dsp_lab/__init__.py, which equals its frozen content once its version line is set back to 0.3.0.dev1; and the
    E-T2 script's own freeze predicate (run(): record vs frozen_hashes()) reports a mismatch on exactly that source,
    so `--run` from this checkout refuses with FREEZE_MISMATCH (F-V1-1 option B)."""
    checks = [c for c in I.development_checks(REPO) if c["id"].startswith("D")]
    assert [c["id"] for c in checks] == ["D1", "D2", "D3"] and all(c["pass"] for c in checks), checks
    assert not I.development_can_run(REPO)
    P = _load("m2_4_e_t2_p2", "scripts/m2_4/e_t2_p2.py")
    rec = json.loads((P.OUT_DIR / P.FREEZE_FILE).read_text(encoding="utf-8"))
    here = P.frozen_hashes()
    assert {k: rec.get(k) for k in here} != here                       # the script's FREEZE_MISMATCH condition
    assert {f for f, h in here["sources_sha256_lf"].items() if rec["sources_sha256_lf"][f] != h} == {I.VERSION_FILE}
    assert P.H.lf_sha256(P.OUT_DIR / P.FREEZE_FILE) == I.FREEZE_SHA256_LF
