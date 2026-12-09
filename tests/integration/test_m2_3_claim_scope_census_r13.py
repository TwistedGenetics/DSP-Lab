"""Read-only review helper scripts/review/m2_3_claim_scope_census_r13.py (round 13): its counting rules on real
revision-2.1 records (the fixture of the round-12 census test, reused: no new seed), a mutation, and the committed
result. Each test: stable ID, units, reference, tolerance; PASS iff every assertion holds.

  M23-SC-01  no noise reference: both counted lines are labelled conditional and make up the whole of each aggregate
             (labels exact; power fraction exactly 1; the composition adds up to the printed aggregate, rel 1e-12)
  M23-SC-02  with a noise reference: both counted lines are labelled resolved; fraction 0 (exact)
  M23-SC-03  mutation: a printed aggregate that differs from the sum of its counted lines is refused (exception)
  M23-SC-04  a record of another revision is refused (exception)
  M23-SC-05  committed result: summary recomputed from the rows (exact), clean tree, 36 gated calls (the round-12
             count), no error, only LAB-NLA-008 has a conditional line in an aggregate
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from dsp_lab import config
from dsp_lab.analysis import aliasing as A
from dsp_lab.runner import aliasing_entry as E, line_gate as G, line_scope as S

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


SC = _load("m2_3_claim_scope_census_r13", ROOT / "scripts" / "review" / "m2_3_claim_scope_census_r13.py")
R12T = _load("r12_census_test", ROOT / "tests" / "integration" / "test_m2_3_conditional_claim_census.py")


def _call(reference: bool) -> dict:
    """The round-12 census fixture (seed 20261209 of that test file), evaluated by the helper."""
    captured = {}

    real = E.identify

    def fake_identify(*a, **k):
        captured["a"], captured["k"] = a, k
        return real(*a, **k)

    try:
        E.identify = fake_identify
        R12T._record(reference=reference, revision=1)
    finally:
        E.identify = real
    with config.use(config.load("8.0.0")):
        return SC.evaluate_call(E.identify, captured["a"], {**captured["k"], "gate_revision": 1})


def test_M23_SC_01_no_reference_lines_are_conditional_and_fill_the_aggregates():
    row = _call(reference=False)
    assert row["white_noise_conditional_lines"] == 2
    assert row["amplitude_claim_labels"]["conditional"] == 2
    for a in ("identified_alias_power", "intended_power"):
        agg = row["aggregates"][a]
        assert agg["lines"]["conditional"] == 1 and agg["fraction_not_resolved"] == 1.0
        assert agg["total"] == pytest.approx(agg["printed"], rel=1e-12)
    assert "lines_detail" in row


def test_M23_SC_02_reference_makes_the_lines_resolved():
    row = _call(reference=True)
    assert row["white_noise_conditional_lines"] == 0
    assert row["amplitude_claim_labels"]["resolved"] == 2
    assert row["aggregates"]["identified_alias_power"]["fraction_not_resolved"] == 0.0
    assert row["aggregates"]["intended_power"]["fraction_not_resolved"] == 0.0


def _records(reference: bool):
    captured = {}

    real = E.identify

    def fake_identify(*a, **k):
        captured["a"], captured["k"] = a, k
        return real(*a, **k)

    try:
        E.identify = fake_identify
        R12T._record(reference=reference, revision=1)
    finally:
        E.identify = real
    a, k = captured["a"], captured["k"]
    with config.use(config.load("8.0.0")):
        res3 = E.identify(*a, **{**k, "gate_revision": 3})
        rec = A.identify(a[0], a[1], a[2], noise=k.get("noise"), weighting=k.get("weighting"))
        gate = G.evaluate(rec.measurement, noise=k.get("noise"), revision=3)
        return res3, S.classify(rec.measurement, gate), gate


def test_M23_SC_03_mutation_printed_aggregate_mismatch_is_refused():
    res3, scope, gate = _records(reference=True)
    res3["aggregates"]["intended_power"] *= 1.001
    with pytest.raises(AssertionError):
        SC.call_summary(res3, scope, gate)


def test_M23_SC_04_other_revisions_are_refused():
    res3, scope, gate = _records(reference=True)
    res3["gate"] = dict(res3["gate"], revision=2)
    with pytest.raises(ValueError):
        SC.call_summary(res3, scope, gate)


def test_M23_SC_05_committed_result_is_self_consistent():
    p = ROOT / "results" / "research" / "m2_3" / "claim_scope_census_r13.json"
    if not p.exists():
        pytest.skip("census not yet run (SKIP: no committed result)")
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["summary"] == SC.summarise(d["rows"])
    s = d["summary"]
    assert d["provenance"]["worktree_clean"] and s["errors"] == 0 and s["all_pass_as_committed"]
    assert s["gated_calls"] == 36
    assert s["cases_with_a_conditional_line_in_an_aggregate"] == ["LAB-NLA-008"]
