"""Non-zero failure status (M1 exit criterion) and verdict semantics."""

from __future__ import annotations

import math

import pytest

from dsp_lab.cli import main
from dsp_lab.runner import framework, policy
from dsp_lab.runner.framework import CaseBody, CaseSpec, check
from dsp_lab.runner.policy import Tolerance


@pytest.mark.parametrize("verdicts,expected", [
    (["PASS", "PASS"], "PASS"), (["PASS", "FAIL"], "FAIL"), (["FAIL", "ERROR"], "ERROR"),
    (["PASS", "SKIP"], "SKIP"), (["SKIP"], "SKIP"), ([], "ERROR"),
])
def test_combine(verdicts, expected):
    assert policy.combine(verdicts) == expected


@pytest.mark.parametrize("verdicts,code", [
    (["PASS"], 0), (["PASS", "FAIL"], 1), (["FAIL", "ERROR"], 2), (["SKIP"], 1), ([], 2), (["NOT_EVALUATED"], 0),
])
def test_exit_code(verdicts, code):
    assert policy.exit_code([{"verdict": v, "mandatory": True} for v in verdicts]) == code


def test_non_mandatory_skip_does_not_fail():
    assert policy.exit_code([{"verdict": "PASS"}, {"verdict": "SKIP", "mandatory": False}]) == 0


@pytest.mark.parametrize("measured,expected,tol,verdict", [
    (1.0, 1.0, Tolerance("abs", 0.0, "", "x"), "PASS"),
    (1.0 + 1e-9, 1.0, Tolerance("abs", 0.0, "", "x"), "FAIL"),
    (None, 1.0, Tolerance("abs", 0.1, "", "x"), "ERROR"),
    (math.nan, 1.0, Tolerance("abs", 0.1, "", "x"), "ERROR"),
    (1.0, 1.0, Tolerance("abs", math.nan, "", "x"), "ERROR"),
    (1.0, 1.0, Tolerance("abs", -1.0, "", "x"), "ERROR"),
    (1.0, 1.0, Tolerance("abs", None, "", "x"), "ERROR"),
    (-math.inf, -math.inf, Tolerance("exact", None, "", "x"), "PASS"),
    (math.nan, math.nan, Tolerance("exact", None, "", "x"), "ERROR"),
    (-95.0, None, Tolerance("max", -90.0, "dB", "x"), "PASS"),
    (-85.0, None, Tolerance("max", -90.0, "dB", "x"), "FAIL"),
    (True, True, Tolerance("bogus", 1, "", "x"), "ERROR"),
])
def test_policy_evaluate(measured, expected, tol, verdict):
    assert policy.evaluate(measured, expected, tol)[0] == verdict


def _fake_case(case_id, verdict_kind):
    def fn():
        if verdict_kind == "raise":
            raise RuntimeError("deliberate internal error")
        measured = 1.0 if verdict_kind == "pass" else 2.0
        return CaseBody({}, [check("m", "", measured, 1.0, Tolerance("abs", 0.0, "", "deliberate"), "1")])
    return CaseSpec(case_id, f"synthetic {verdict_kind}", "INT", "analytic", (), "synthetic", fn)


@pytest.mark.parametrize("kind,code", [("pass", 0), ("fail", 1), ("raise", 2)])
def test_validate_lab_exit_status_propagates(monkeypatch, tmp_path, kind, code):
    spec = _fake_case("LAB-INT-099", kind)
    monkeypatch.setattr(framework, "REGISTRY", framework.REGISTRY + [spec])
    from dsp_lab.runner import selftest
    monkeypatch.setattr(selftest, "REGISTRY", framework.REGISTRY)
    assert main(["validate-lab", "--select", "LAB-INT-099", "--out-dir", str(tmp_path)]) == code


def test_empty_selection_is_error(tmp_path):
    assert main(["validate-lab", "--select", "NO-SUCH-ID", "--out-dir", str(tmp_path)]) == 2
