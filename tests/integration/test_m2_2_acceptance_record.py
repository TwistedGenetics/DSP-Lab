"""M2.2 acceptance record prepared for owner approval (checkpoint 18 section 1): LAB-ACR-001..002.

The record must not pre-empt the owner: it states PREPARED, NOT ACCEPTED until the owner completes it, the manifest
stays a proposal with no acceptor, and the integrity verification it cites holds and was produced on a clean tree."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REC = ROOT / "docs" / "governance" / "baselines" / "M2_2_ACCEPTANCE_RECORD.md"
R2 = ROOT / "docs" / "governance" / "baselines" / "M2_2_BASELINE_MANIFEST.proposed-r2.json"
INTEG = ROOT / "results" / "m2.2" / "acceptance" / "manifest_integrity_r2.json"


def _lf(p: Path) -> bytes:
    return p.read_bytes().replace(b"\r\n", b"\n")


def test_record_does_not_preempt_the_owner():
    """LAB-ACR-001: until the owner fills section 6 the record says PREPARED, NOT ACCEPTED; the manifest is still a
    proposal with accepted_by null; the record cites the manifest's actual SHA-256 and the baseline commit."""
    text = REC.read_text(encoding="utf-8")
    m = json.loads(R2.read_text(encoding="utf-8"))
    owner = text.split("## 6. Owner decision", 1)[1]
    filled = re.search(r"\| Owner \| *([^|\s][^|]*)\|", owner)
    if filled is None:  # owner has not signed
        assert "**Status: PREPARED, NOT ACCEPTED.**" in text
        assert m["status"] == "proposed" and m["accepted_by"] is None
    assert hashlib.sha256(_lf(R2)).hexdigest() in text
    assert m["commit"] in text


def test_cited_integrity_verification_holds():
    """LAB-ACR-002: the integrity record cited by the acceptance record has all 11 checks holding, was produced on a
    clean tree, and verified 1302 evidence files at both the baseline commit and the head of its run."""
    r = json.loads(INTEG.read_text(encoding="utf-8"))
    assert r["all_pass"] and r["working_tree_clean"]
    assert sorted(r["checks"]) == sorted(f"I-{i}" for i in range(1, 12))
    assert all(c["pass"] for c in r["checks"].values())
    ev = r["checks"]["I-3"]["result"]
    assert r["checks"]["I-3"]["files"] == 1302 and len(ev) == 2 and all(v["mismatched"] == [] for v in ev.values())
