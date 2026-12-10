"""Targeted review evidence for M2.5 Revision 5 decisions D2 and D7 (round 14, TASK.md section 13;
docs/M2_5_REVIEW_EVIDENCE_R14.md). Each test fills a gap found while mapping D1 to D7 onto the existing tests.

M25-REV-R14-01 (D1, D2): the A3 verdict reads t_cross alone; the unjudged statistics (the same-capture t and mean,
sd(e), the cross mean) cannot change any verdict, whatever their value. M25-REV-R14-02 (D6, D7): units stored by an
aborted run are resumed by a run with a different worker count (J is not part of a unit's key, by design) and give
the serial result and the uninterrupted unit log; a checkpoint of another block size is refused by name, and one of
another root is never read. Reference: the pre-registered rule (|t_cross| <= 3.2, R5-2) and the serial default path
on the same machine; tolerance none (equal verdicts; families equal as JSON text). Real A4 fixtures, n = 2, harness
test root. PASS iff every assertion holds. Nothing here is evidence for a criterion; no reserved root draws a number.
"""
from __future__ import annotations

import importlib
import importlib.util
import itertools
import json
import math
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation_r14", REPO / "scripts/m2_5/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load()
UNJUDGED = ("t", "mean_standardised_error", "sd_standardised_error", "mean_cross_standardised_error")
VALUES = (None, math.nan, math.inf, -math.inf, 0.0, 1e-300, 1.0, 1e300, -1e300)


def test_m25_rev_r14_01_unjudged_statistics_never_change_a_verdict():
    """M25-REV-R14-01. Quantity: verdicts (PASS/FAIL per part, overall). Two A3(b) families at the t_cross
    boundary (|t_cross| = 3.2, passes) and one just outside (3.2 + 1e-12, fails), each with every unjudged
    statistic set, alone and all together, to each of 9 values including None, NaN, +-inf and +-1e300. PASS iff
    every verdict equals the verdict with the unjudged statistics absent, and moving t_cross alone across 3.2
    flips it."""
    def fam(t_cross, **kw):
        return {"part": "A3ab", "complete": True, "covered": 1900, "t_cross": t_cross, **kw}

    for t_cross, expected in ((3.2, "PASS"), (-3.2, "PASS"), (3.2 + 1e-12, "FAIL"), (-3.2 - 1e-12, "FAIL")):
        base = H.evaluate("A3", [fam(t_cross)], 2000)
        assert base["parts"]["A3(b) bias"] == expected and base["outcome"] == expected
        for key, value in itertools.product(UNJUDGED, VALUES):
            assert H.evaluate("A3", [fam(t_cross, **{key: value})], 2000)["parts"] == base["parts"], (key, value)
        for value in VALUES:
            assert H.evaluate("A3", [fam(t_cross, **dict.fromkeys(UNJUDGED, value))], 2000) == base, value


@pytest.fixture
def importable(monkeypatch):
    """The harness under its file name, so that workers started afresh (spawn: macOS, Windows) can import it."""
    monkeypatch.syspath_prepend(str(REPO / "scripts" / "m2_5"))
    mod = importlib.import_module("binding_evaluation")
    try:
        yield mod
    finally:
        sys.modules.pop("binding_evaluation", None)


def test_m25_rev_r14_02_checkpoints_resume_under_another_worker_count_and_refuse_another_block_size(
        importable, monkeypatch, tmp_path):
    """M25-REV-R14-02. Quantity: units stored, resumed and computed (count); families and unit log (JSON text);
    refusal text. A4, n = 2, block size 1 (32 units). A run with --jobs 1 aborts at family 5 (10 units stored); the
    restart uses 2 real worker processes. PASS iff the restart resumes exactly the 10 stored units, computes the
    other 22, and its families and unit log equal those of an uninterrupted serial unit-mode run (families also
    equal to the serial default path); the same directory with block size 2 is refused as "another run"; and a run
    on another root reads none of the stored files."""
    B = importable
    header = {"git_head": "0" * 40, "harness_sha256_lf": "r14"}
    serial = []
    for f in B.families("A4"):
        r = B.run_family(("A4", f["index"], B.TEST_ROOT, 2, None))
        r.pop("seconds")
        serial.append(r)
    ref_fams, ref_log, _ = B.execute_units("A4", B.TEST_ROOT, 2, 1, jobs=1)
    assert json.dumps(B._jsonable(ref_fams)) == json.dumps(B._jsonable(serial))

    real = B.run_unit

    def fails_at_family_5(task):
        if task[1] == 5:
            raise ValueError("injected")
        return real(task)
    ck = tmp_path / "ck"
    monkeypatch.setattr(B, "run_unit", fails_at_family_5)
    with pytest.raises(B.Aborted, match="family 5 block 0"):
        B.execute_units("A4", B.TEST_ROOT, 2, 1, jobs=1, checkpoint_dir=ck, header=header)
    monkeypatch.setattr(B, "run_unit", real)
    assert len(list(ck.glob("*.json"))) == 10 and not list(ck.glob("*.tmp"))

    fams, log, timing = B.execute_units("A4", B.TEST_ROOT, 2, 1, jobs=2, checkpoint_dir=ck, header=header)
    assert len(timing["units_resumed"]) == 10 and len(timing["unit_seconds"]) == 32
    assert sorted(map(tuple, timing["units_resumed"])) == [(f, b) for f in range(5) for b in range(2)]
    assert json.dumps(B._jsonable(fams)) == json.dumps(B._jsonable(ref_fams)) and log == ref_log
    assert len(list(ck.glob("*.json"))) == 32

    with pytest.raises(B.Refusal, match="another run"):
        B.execute_units("A4", B.TEST_ROOT, 2, 2, jobs=1, checkpoint_dir=ck, header=header)
    other_root = B.TEST_ROOT + 1                    # neither reserved nor spent (asserted); throwaway, test only
    assert other_root not in B.RESERVED.values() and other_root not in B.SPENT_ROOTS
    before = sorted(p.name for p in ck.iterdir())
    _, _, other = B.execute_units("A4", other_root, 2, 1, jobs=1, checkpoint_dir=ck, header=header)
    assert other["units_resumed"] == [] and set(before) <= {p.name for p in ck.iterdir()}
