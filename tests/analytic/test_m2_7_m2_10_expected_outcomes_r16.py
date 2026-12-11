"""M2.7-M2.10 expected outcomes (docs/M2_7_M2_10_CONTRACTS_R16.md s3; round 16 CP3 R3-M27): MX-EO-01.

Every expected value of the contract document is reproduced by an independent direct computation within its a-priori
bound (scripts/research/m2_7_m2_10_expected_outcomes_r16.py). Deterministic: no random number is drawn.
"""
from __future__ import annotations

import importlib.util
import pathlib

_P = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "research" / "m2_7_m2_10_expected_outcomes_r16.py"
_spec = importlib.util.spec_from_file_location("m2_7_m2_10_expected_outcomes_r16", _P)
X = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(X)


def test_mx_eo_01_every_expected_outcome_reproduced():
    rows = X.e7() + X.e8() + X.e9() + X.e10()
    assert len(rows) == 22
    bad = [r["id"] for r in rows if abs(r["expected"] - r["direct"]) > r["bound"] + 1e-15 * max(1.0, abs(r["expected"]))]
    assert not bad, bad
