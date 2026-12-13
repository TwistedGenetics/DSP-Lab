"""M2.3 V1.0 acceptance readiness (V1.0 direction s3, 2026-12-13): M23-V1-01..05.

Empty aggregates never produce a passing verdict at any level (opt-in claim scope, case, run), the unsupported
measurement conditions of the opt-in revision are declared explicitly, and the opt-in revision needs no change to any
existing configuration or report. Synthetic aggregates are built with the module's own empty-aggregate constructor, so
the tests do not depend on a stimulus. F-V1-2 (found here): before the fix, ``aggregate_for_verdict`` returned 0.0 for
``identified_alias_power_below`` when no counted alias line lay below the declared frequency (an empty sub-aggregate),
and returned the empty list or zero-count dictionary for a non-numeric field.
"""
from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from dsp_lab import config
from dsp_lab.errors import MeasurementError
from dsp_lab.reporting import report as R
from dsp_lab.runner import claim_scope as CS, claim_scope_domain as CD, policy

ROOT = Path(__file__).resolve().parents[2]
BELOW = Fraction(1000)
NUMERIC = ("identified_alias_power", "intended_power", "identified_image_power", "alias_to_signal_db",
           "image_to_signal_db", "identified_alias_power_below", "alias_to_signal_below_db")


def _result(below: Fraction | None = BELOW) -> dict:
    """A claim-scope result whose every aggregate is empty, with the derived fields filled as ``identify`` does."""
    aggs = {c: CS._empty_aggregate(c, below) for c in CS.CLAIM_SCOPE_CONDITIONS}
    for agg in aggs.values():
        agg["alias_to_signal_db"] = agg["image_to_signal_db"] = None
        if below is not None:
            agg["alias_to_signal_below_db"] = None
    return {"claim_scope": {"id": CS.CLAIM_SCOPE_ID}, "aggregates": aggs.pop(CS.UNCONDITIONAL),
            "conditional_aggregates": aggs}


def _agg(res: dict, condition: str) -> dict:
    return res["aggregates"] if condition == CS.UNCONDITIONAL else res["conditional_aggregates"][condition]


def _add_line(agg: dict, quantity: str, hz: str, power: float, below: Fraction | None = BELOW) -> None:
    agg[quantity] += power
    agg["lines"].append({"observed_hz": hz, "quantity": quantity, "label": "model_resolved", "amplitude": power ** .5})
    if quantity == "identified_alias_power" and below is not None and Fraction(hz) < below:
        agg["identified_alias_power_below"] += power


@pytest.mark.parametrize("condition", CS.CLAIM_SCOPE_CONDITIONS)
def test_m23_v1_01_every_empty_aggregate_refuses_every_quantity(condition):
    """M23-V1-01 (S8 for every condition and every verdict quantity). PASS iff, for the unconditional aggregate and
    each of the three conditional ones (declared), every numeric quantity of an empty aggregate is refused with
    NO_QUALIFYING_MEASUREMENTS, including ``identified_alias_power_below`` whose stored value is 0.0 (F-V1-2)."""
    res = _result()
    assert _agg(res, condition)["identified_alias_power_below"] == 0.0        # the stored zero a threshold could pass
    for q in NUMERIC:
        with pytest.raises(MeasurementError) as e:
            CS.aggregate_for_verdict(res, q, condition=condition, declared=(condition,))
        assert e.value.code == "NO_QUALIFYING_MEASUREMENTS", (condition, q)


def test_m23_v1_02_an_empty_sub_aggregate_below_the_declared_frequency_is_refused():
    """M23-V1-02 (F-V1-2 reproduction). Alias lines are counted, but none lies below the declared frequency: the
    below-frequency sum rests on no line. PASS iff it is refused (NO_QUALIFYING_MEASUREMENTS) while the full alias
    power, which rests on one line, is returned; and with one line below, the below sum is returned. Fails before the
    fix: the stored 0.0 was returned."""
    res = _result()
    agg = res["aggregates"]
    _add_line(agg, "identified_alias_power", "5000", 1e-6)
    _add_line(agg, "intended_power", "1000", 0.5)
    assert CS.aggregate_for_verdict(res, "identified_alias_power") == pytest.approx(1e-6)
    assert agg["identified_alias_power_below"] == 0.0
    for q in ("identified_alias_power_below", "alias_to_signal_below_db"):
        with pytest.raises(MeasurementError) as e:
            CS.aggregate_for_verdict(res, q)
        assert e.value.code == "NO_QUALIFYING_MEASUREMENTS", q
    _add_line(agg, "identified_alias_power", "500", 2e-6)
    assert CS.lines_counted(agg)["identified_alias_power_below"] == 1
    assert CS.aggregate_for_verdict(res, "identified_alias_power_below") == pytest.approx(2e-6)
    # no declared frequency: the below quantities do not exist and are refused, never read as zero
    res2 = _result(below=None)
    _add_line(res2["aggregates"], "identified_alias_power", "500", 2e-6, below=None)
    with pytest.raises(MeasurementError) as e:
        CS.aggregate_for_verdict(res2, "identified_alias_power_below")
    assert e.value.code == "NO_QUALIFYING_MEASUREMENTS"


@pytest.mark.parametrize("field", ["lines", "image_lines", "line_labels", "excluded_lines", "note", "below_hz"])
def test_m23_v1_03_a_non_verdict_field_is_not_a_verdict_quantity(field):
    """M23-V1-03 (F-V1-2, second part). A list, count table or text field of an aggregate is not a verdict quantity:
    an empty list or a table of zeros must never be returned to a check that could pass on it. PASS iff every
    non-verdict field is refused with ValueError (a programming error, like an unknown condition), and every verdict
    quantity is listed in ``VERDICT_QUANTITIES``."""
    with pytest.raises(ValueError):
        CS.aggregate_for_verdict(_result(), field)
    assert set(NUMERIC) | {"worst_identified_alias"} == set(CS.VERDICT_QUANTITIES)


def test_m23_v1_04_empty_cases_and_empty_runs_are_errors(tmp_path):
    """M23-V1-04 (missing data never passes, AGENTS.md rule 5, at case and run level). PASS iff a case with no checks
    is ERROR, a run with no results is ERROR with exit code 2, a report whose records were all NOT_EVALUATED is never
    displayed as PASS, and ``validate-lab`` with a selection matching no case exits 2 with overall ERROR."""
    assert policy.combine([]) == policy.ERROR
    assert policy.exit_code([]) == 2
    s = R.summarize([])
    assert s["overall"] == policy.ERROR and s["exit_code"] == 2 and s["total"] == 0
    assert R.overall_label({"overall": "PASS", "counts": {"NOT_EVALUATED": 3}}) == "NOT_EVALUATED"
    out = tmp_path / "r.json"
    p = subprocess.run([sys.executable, "-m", "dsp_lab", "validate-lab", "--select", "NO-SUCH-CASE-*", "--json",
                        str(out)], capture_output=True, text=True, cwd=ROOT,
                       env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert p.returncode == 2, p.stderr
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["summary"]["overall"] == "ERROR" and rep["summary"]["total"] == 0


def test_m23_v1_05_unsupported_conditions_are_declared_and_assessed():
    """M23-V1-05 (V1.0 direction s3: unsupported measurement conditions identified explicitly; M23-L3). PASS iff the
    declaration names exactly the four conditions of the R15 package s4 (residual-check calibration, coloured noise,
    window choice beyond the two contract weightings, N > 4096), each with a stable ID and whether it can be detected
    from a call's inputs; ``assess`` flags N > 4096 and an unknown weighting from the inputs, always lists the two
    conditions it cannot detect as NOT_DETERMINABLE, and never reports a condition as supported."""
    ids = [c["id"] for c in CD.UNSUPPORTED_CONDITIONS]
    assert ids == ["M23-UC-1", "M23-UC-2", "M23-UC-3", "M23-UC-4"]
    assert all(c["claimed"] is False and c["limitation"] == "M23-L3" for c in CD.UNSUPPORTED_CONDITIONS)
    small = {a["id"]: a["applies"] for a in CD.assess(n_samples=4096, weighting="hann")}
    assert small == {"M23-UC-1": "NOT_DETERMINABLE", "M23-UC-2": "NOT_DETERMINABLE", "M23-UC-3": False,
                     "M23-UC-4": False}
    big = {a["id"]: a["applies"] for a in CD.assess(n_samples=8192, weighting="hann")}
    assert big["M23-UC-4"] is True
    assert {a["id"]: a["applies"] for a in CD.assess(n_samples=1024, weighting=None)}["M23-UC-3"] is False
    assert {a["id"]: a["applies"] for a in CD.assess(n_samples=1024, weighting="blackman")}["M23-UC-3"] is True
    assert all(a["applies"] in (True, False, "NOT_DETERMINABLE") for a in CD.assess(n_samples=1, weighting="hann"))


def test_m23_v1_06_opt_in_needs_no_configuration_or_report_change():
    """M23-V1-06 (compatibility with existing configurations and reports). PASS iff every committed measurement
    configuration verifies against its recorded hash, the index default is still 4.0.0 (revision 1 measurements
    unchanged; a default switch would need a new configuration, MG-7), the claim-scope module reads no configuration
    setting of its own, and the report schema in use is still dsp-lab.report/2."""
    for v in ("1.0.0", "2.0.0", "3.0.0", "4.0.0", "5.0.0", "6.0.0", "7.0.0", "8.0.0"):
        config.load(v)
    assert config.default_version() == "4.0.0"
    src = (ROOT / "src/dsp_lab/runner/claim_scope.py").read_text(encoding="utf-8")
    assert "config." not in src and "mconfig" not in src
    assert R.SCHEMA_VERSION == "dsp-lab.report/2"
