"""M2.2 accepted baseline record (round 16 CP2 direction s3, OWNER-031 P4): LAB-ACR-003..004.

The immutable record M2_2_BASELINE.md is pinned by its own SHA-256, cites the manifest it accepts by that manifest's
actual hash, and keeps the measurement restrictions. The manifest itself stays as it was hashed (never edited)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs" / "governance" / "baselines"
RECORD = BASE / "M2_2_BASELINE.md"
ACCEPT = BASE / "M2_2_ACCEPTANCE_RECORD.md"
R2 = BASE / "M2_2_BASELINE_MANIFEST.proposed-r2.json"

RECORD_SHA256 = "c93e7fe8d859306414221e344c6d9c50f43ea75a8ad36accaf601b4b6c18c472"
MANIFEST_SHA256 = "0e61ac9231c417dd7a1998f3359c98b416a22c13dd593bc8c10e7dd7b0b85d5d"
BASELINE_COMMIT = "24f0de92deacfdaada02533f63b147bdf906277d"


def _lf(p: Path) -> bytes:
    return p.read_bytes().replace(b"\r\n", b"\n")


def test_baseline_record_is_immutable_and_cites_the_manifest():
    """LAB-ACR-003: the record's LF SHA-256 is pinned; the manifest's actual hash is the one accepted, unchanged and
    still unsigned (never edited); the record names the baseline commit, the restrictions and that no tag exists."""
    assert hashlib.sha256(_lf(RECORD)).hexdigest() == RECORD_SHA256, "M2_2_BASELINE.md is immutable"
    assert hashlib.sha256(_lf(R2)).hexdigest() == MANIFEST_SHA256
    m = json.loads(R2.read_text(encoding="utf-8"))
    assert m["commit"] == BASELINE_COMMIT and m["status"] == "proposed" and m["accepted_by"] is None
    text = RECORD.read_text(encoding="utf-8")
    for needle in (MANIFEST_SHA256, BASELINE_COMMIT, "OWNER-031", "2.5 kHz", "F-M2.2-C1", "strict",
                   "UNGATED", "not created"):
        assert needle in text, needle


def test_acceptance_record_matches_the_baseline_record():
    """LAB-ACR-004: once the owner field of section 6 is filled, the acceptance record states ACCEPTED (bounded),
    points to M2_2_BASELINE.md, keeps the 2.5 kHz and F-M2.2-C1 restrictions, and leaves the tag to the owner."""
    text = ACCEPT.read_text(encoding="utf-8")
    owner = text.split("## 6. Owner decision", 1)[1]
    assert "OWNER-031" in owner
    assert "**Status: ACCEPTED (bounded engineering baseline)" in text
    assert "M2_2_BASELINE.md" in text and "PREPARED, NOT ACCEPTED" not in text
    assert "2.5 kHz" in owner and "F-M2.2-C1" in owner and "not created" in owner
