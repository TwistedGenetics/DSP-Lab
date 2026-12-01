"""Orchestration-layer runtime guard (review document 13 section 8): complete result or a visible timeout, never a
different result."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from dsp_lab import config
from dsp_lab.analysis import impulse, secondary as S, transfer
from dsp_lab.runner import runtime_guard as R

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "m2_2" / "retained"


def _capture(fid: str):
    e = next(x for x in json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))["fixtures"] if x["id"] == fid)
    with np.load(FIX / e["file"]) as z:
        x, y, ref = z["x"], z["y"], z["ref"]
    est = transfer.estimate_aperiodic(x, y, 48000.0, noise=ref, strict=False)
    return impulse.deconvolve(est, beta=1e-3), est


def test_budget_exceeded_is_a_visible_timeout_without_result():
    """LAB-RT-001: a run that exceeds its budget is stopped and reported as timeout, with no (partial) result."""
    g = R.run_guarded("time:sleep", (30,), budget_s=1.0)
    assert g.status == R.TIMEOUT and g.result is None
    assert 1.0 <= g.seconds < 15.0
    assert g.as_record()["status"] == "timeout"


def test_guarded_result_is_identical_to_the_direct_result_for_any_budget():
    """LAB-RT-002: the guard returns the complete analysis, identical to the direct call, whatever the budget (no
    wall-clock-dependent difference)."""
    ir, est = _capture("fp-03002")
    with config.use(config.load("7.0.0")):
        direct = S.analyse(ir, est)
    for budget in (60.0, 600.0):
        g = R.run_guarded("dsp_lab.analysis.secondary:analyse", (ir, est), budget_s=budget, config_version="7.0.0")
        assert g.status == R.COMPLETED, g.error
        an = g.result
        assert np.array_equal(an.threshold, direct.threshold) and np.array_equal(an.residual, direct.residual)
        assert json.dumps(an.arrivals, sort_keys=True, default=str) == json.dumps(direct.arrivals, sort_keys=True,
                                                                                  default=str)
        assert an.components == direct.components


def test_errors_are_reported_not_swallowed():
    """LAB-RT-003: an exception in the measurement is reported with its type and code; no result."""
    g = R.run_guarded("dsp_lab.config:load", ("99.0.0",), budget_s=60.0)
    assert g.status == R.FAILED and g.result is None and g.error["type"]


def test_provisional_budgets_are_the_adopted_targets():
    """LAB-RT-004: median 1 s, p99 10 s, 60 s safeguard, about 7000 captures in 30 min on two cores."""
    assert R.PROVISIONAL_BUDGETS == {"median_s": 1.0, "p99_s": 10.0, "safeguard_s": 60.0, "batch_captures": 7000,
                                     "batch_s": 1800.0, "batch_workers": 2}
