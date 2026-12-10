"""M2.3 spectral claim scope on the opt-in measurement revision: requirements CS-1 to CS-7 (reviewer decision C8, round 16;
docs/M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md section 3). CS-8 (revision 1's 198 lab verdicts unchanged) is the
full lab regression, recorded in docs/M2_3_CLAIM_SCOPE_CS_R16.md.

``runner/claim_scope.identify`` (opt-in: the frozen entry point at gate revision 2.1, then labelled aggregates).
Every test carries a stable ID M23-CS-R16-nn.
Stimuli: the round-12 census fixture (1 kHz and 30 kHz tones, fs 48 kHz, N 4096, seeded noise; hann or rectangular;
with or without a noise reference), the captures of LAB-NLA-008 (r0, r1) and LAB-ALIAS-003 (three conditions) as
committed, re-evaluated with the claim scope in memory. References: the record's own lines and the revision-2.1
output of the same call. Tolerance: none (exact) unless stated. PASS iff every assertion holds.
"""
from __future__ import annotations

import json
import re
from fractions import Fraction as Fr
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import folding
from dsp_lab.errors import MeasurementError
from dsp_lab.runner import aliasing_entry as E, claim_scope as CS, framework as F, line_gate as G, line_scope as LS
from dsp_lab.runner import cases_m2_1 as C21, cases_m2_3_stage_c as SC, cases_m2_3_stage_e as SE

ROOT = Path(__file__).resolve().parents[2]
FS, N = Fr(48000), 4096
BARE_RESOLVED = re.compile(r"(?<![\w])resolved\b")


def _census(*, reference: bool, weighting: str | None = None, claim_scope: bool = True, revision: int = 3):
    r = np.random.default_rng(20261209)
    n = np.arange(N)
    x = (np.cos(2 * np.pi * float(Fr(1000) / FS) * n) + 0.1 * np.cos(2 * np.pi * float(Fr(30000) / FS) * n)
         + 1e-4 * r.standard_normal(N))
    comps = [folding.component(Fr(1000), 1.0, "tone 1"), folding.component(Fr(30000), 0.1, "tone 2")]
    fn = CS.identify if claim_scope else (lambda *a, **k: E.identify(*a, **k, gate_revision=revision))
    with config.use(config.load("8.0.0")):
        return fn(x, FS, comps, noise=1e-4 * r.standard_normal(N) if reference else None, weighting=weighting)


def _pinned(case_id: str):
    """The configuration the framework runs the case under (its pin, or the default)."""
    spec = next(s for s in F.REGISTRY if s.case_id == case_id)
    return config.use(config.load(spec.config)) if spec.config else config.use(config.load())


def _nla008():
    with _pinned("LAB-NLA-008"):
        mo = SE.os_poly_model(SE.F_NC, 8)
        x, nz = SE.with_noise(SE.os_poly_device(SE.F_NC, SE.N, 8), 8, 1)
        return [CS.identify(x, SE.FS, mo.components, noise=ref) for ref in (None, nz)]


@pytest.fixture(scope="module")
def nla008():
    return _nla008()


def _all_aggregates(res):
    return [res["aggregates"], *res["conditional_aggregates"].values()]


def _check_partition(res):
    """Every line with contributions is counted in exactly one aggregate or listed once as not counted."""
    counted = [e["observed_hz"] for a in _all_aggregates(res) for e in a["lines"]]
    listed = [e["observed_hz"] for e in res["claim_scope"]["not_counted"]]
    with_contrib = [ln["observed_hz"] for ln in res["lines"] if ln["contributions"]]
    assert sorted(counted + listed) == sorted(with_contrib)
    assert len(set(counted)) == len(counted) and not set(counted) & set(listed)


SETUPS = [(False, None), (True, None), (True, "rectangular"), (False, "rectangular")]


@pytest.mark.parametrize("reference,weighting", SETUPS)
def test_m23_cs_r16_01_every_aggregate_has_exactly_one_condition_and_every_line_one_place(reference, weighting):
    """M23-CS-R16-01 (CS-1, D3). Quantity: condition labels (set), line partition. PASS iff the result holds one
    unconditional and three conditional aggregates, each with exactly one ``condition`` from the four values, and
    every line with contributions is in exactly one aggregate or listed once with its reason."""
    res = _census(reference=reference, weighting=weighting)
    conds = [a["condition"] for a in _all_aggregates(res)]
    assert conds == list(CS.CLAIM_SCOPE_CONDITIONS) and res["aggregates"]["condition"] == CS.UNCONDITIONAL
    assert all(a["condition_text"] == CS.CONDITION_TEXT[a["condition"]] for a in _all_aggregates(res))
    _check_partition(res)


def test_m23_cs_r16_01b_where_each_census_line_goes():
    """M23-CS-R16-01b (CS-1, D6, D7). The four census setups. PASS iff: no reference -> both lines in white_noise;
    reference -> both unconditional; rectangular with reference -> both in leakage_not_bounded (revision 2.1 listed
    them, counted in nothing: rule R-2 replaced by the labelled aggregate); rectangular without reference -> both
    conditional on two conditions, so listed and counted nowhere."""
    def where(res):
        return {a["condition"]: len(a["lines"]) for a in _all_aggregates(res) if a["lines"]}
    assert where(_census(reference=False)) == {CS.WHITE_NOISE: 2}
    assert where(_census(reference=True)) == {CS.UNCONDITIONAL: 2}
    assert where(_census(reference=True, weighting="rectangular")) == {CS.LEAKAGE_NOT_BOUNDED: 2}
    both = _census(reference=False, weighting="rectangular")
    assert where(both) == {} and len(both["claim_scope"]["not_counted"]) == 2
    assert all("more than one condition" in e["why"] for e in both["claim_scope"]["not_counted"])


def test_m23_cs_r16_02_a_conditional_line_never_enters_the_unconditional_sum(monkeypatch):
    """M23-CS-R16-02 (CS-2). Fixture with ONE conditional line: the census record with a reference, whose alias line
    (30 kHz folded to 18 kHz) is made white-noise-conditional in the gate record (claims and condition code only).
    PASS iff the unconditional aggregate holds the intended power only (alias power 0, no alias line), the
    white-noise aggregate holds exactly the alias line with the same power as unconditionally before, and the
    revision-2.1 output of the same call still counts it (the claim scope is what changes it)."""
    plain = _census(reference=True)
    alias_hz = [e for e in plain["aggregates"]["lines"] if e["quantity"] == "identified_alias_power"][0]["observed_hz"]
    real = G.evaluate

    def one_conditional(m, **kw):
        out = real(m, **kw)
        for ln, cl in zip(m.lines, out["claims"]):
            if str(Fr(ln["frequency_hz"])) == alias_hz:
                cl["conditions"] = list(cl["conditions"]) + ["NOISE_MODEL_UNVERIFIED"]
                for k in ("presence", "amplitude_interval"):
                    cl[k]["status"] = G.CONDITIONAL
        return out

    monkeypatch.setattr(G, "evaluate", one_conditional)
    res = _census(reference=True)
    un, wn = res["aggregates"], res["conditional_aggregates"][CS.WHITE_NOISE]
    assert un["identified_alias_power"] == 0.0 and un["intended_power"] == plain["aggregates"]["intended_power"]
    assert [e["observed_hz"] for e in un["lines"]] != [] and alias_hz not in [e["observed_hz"] for e in un["lines"]]
    assert [e["observed_hz"] for e in wn["lines"]] == [alias_hz]
    assert wn["identified_alias_power"] == plain["aggregates"]["identified_alias_power"]
    assert _census(reference=True, claim_scope=False)["aggregates"]["identified_alias_power"] > 0.0


def test_m23_cs_r16_03_a_conditional_aggregate_is_never_printed_without_its_condition(nla008):
    """M23-CS-R16-03 (CS-3). Report text of LAB-NLA-008 r0 (``claim_scope_text``). PASS iff every aggregate line
    starts with its condition in brackets, the white-noise aggregate's values are printed beside "conditional on
    white noise", and the unconditional aggregate (empty) prints no number."""
    r0, _ = nla008
    text = CS.claim_scope_text(r0)
    agg_lines = [t for t in text if " = " in t]
    assert len(agg_lines) == 16
    allowed = {f"[{CS.CONDITION_TEXT[c]}]" for c in CS.CLAIM_SCOPE_CONDITIONS}
    assert all(t[:t.index("]") + 1] in allowed for t in agg_lines)
    white = [t for t in agg_lines if "power =" in t and "nothing counted" not in t]
    assert white and all(t.startswith("[conditional on white noise") for t in white)
    assert all("nothing counted" in t for t in agg_lines if t.startswith("[unconditional]"))


def test_m23_cs_r16_04_cell_content_is_labelled_a_sum_of_cell_quantities(monkeypatch):
    """M23-CS-R16-04 (CS-4). LAB-ALIAS-003's three captures (as committed: hann, N 8192, a noise reference),
    re-evaluated with the claim scope in memory. PASS iff every aggregate is labelled "sum of cell quantities", the
    counted ``cell`` lines are 2, 2 and 1 (the five of the round-13 census), all in intended power, and every other
    counted line is ``model_resolved``."""
    args = []
    real = E.identify

    def wrapped(*a, **k):
        args.append((a, k))
        return real(*a, **k)

    monkeypatch.setattr(E, "identify", wrapped)
    with _pinned("LAB-ALIAS-003"):
        body = SC.alias_sweep()
        monkeypatch.setattr(E, "identify", real)
        seen = [CS.identify(*a, **k) for a, k in args]
    assert all(c.verdict == "PASS" for c in body.checks) and len(seen) == 3
    cells = []
    for res in seen:
        assert all(a["scope"] == CS.CELL_SUM for a in _all_aggregates(res))
        un = res["aggregates"]
        cells.append(sum(e["label"] == LS.CELL for e in un["lines"]))
        assert all(e["quantity"] == "intended_power" for e in un["lines"] if e["label"] == LS.CELL)
        assert all(e["label"] in (LS.CELL, LS.MODEL_RESOLVED) for e in un["lines"])
        assert un["line_labels"][LS.CELL] == cells[-1]
    assert cells == [2, 2, 1]


def test_m23_cs_r16_05_resolved_alone_never_appears(nla008):
    """M23-CS-R16-05 (CS-5, D1). Text checks. PASS iff (a) ``line_scope.classify(claim_scope=True)`` emits
    ``model_resolved`` and never the label, reason or rule word "resolved" alone; (b) the claim-scope report text of
    four records contains no bare "resolved"; (c) in the report templates (src/dsp_lab/reporting) the only bare
    "resolved" is M2.1's fundamental-inference status vocabulary, which is not a line-claim label."""
    res = _census(reference=True)
    labels = {e["label"] for e in res["aggregates"]["lines"]}
    assert labels == {LS.MODEL_RESOLVED}
    for r in (res, _census(reference=False), *nla008):
        assert not any(BARE_RESOLVED.search(t) for t in CS.claim_scope_text(r))
    blob = json.dumps([e for e in res["aggregates"]["lines"]]) + json.dumps(res["claim_scope"])
    assert not BARE_RESOLVED.search(blob)
    allowed = "with status resolved / resolved_by_hint / ambiguous"
    for path in sorted((ROOT / "src" / "dsp_lab" / "reporting").glob("*.py")):
        text = path.read_text(encoding="utf-8").replace(allowed, "")
        assert not BARE_RESOLVED.search(text), path.name


def test_m23_cs_r16_05b_line_scope_claim_scope_labels():
    """M23-CS-R16-05b (CS-5). ``line_scope.classify`` on a revision-2.1 record. PASS iff the default output is
    unchanged (label ``resolved``) and ``claim_scope=True`` gives ``model_resolved`` with no bare "resolved" in any
    label, reason, count key or rule."""
    r = np.random.default_rng(20261209)
    n = np.arange(N)
    x = np.cos(2 * np.pi * float(Fr(1000) / FS) * n) + 1e-4 * r.standard_normal(N)
    from dsp_lab.analysis import aliasing as A
    with config.use(config.load("8.0.0")):
        rec = A.identify(x, FS, [folding.component(Fr(1000), 1.0, "tone")], noise=1e-4 * r.standard_normal(N))
        gate = G.evaluate(rec.measurement, noise=1e-4 * r.standard_normal(N), revision=3)
    old = LS.classify(rec.measurement, gate)
    new = LS.classify(rec.measurement, gate, claim_scope=True)
    assert old["lines"][0]["claims"]["amplitude_interval"]["label"] == LS.RESOLVED
    assert new["lines"][0]["claims"]["amplitude_interval"]["label"] == LS.MODEL_RESOLVED
    assert not BARE_RESOLVED.search(json.dumps(new))


def test_m23_cs_r16_06_a_verdict_on_a_conditional_aggregate_needs_the_declaration(nla008):
    """M23-CS-R16-06 (CS-6). PASS iff ``aggregate_for_verdict`` (a) refuses the white-noise aggregate of LAB-NLA-008
    r0 without a declaration (MeasurementError CONDITION_NOT_DECLARED) and returns it with one; (b) refuses any
    result without the claim scope (CLAIM_SCOPE_REQUIRED); and (c) a case whose verdict reads the conditional
    aggregate without declaring it is ERROR when run by the framework."""
    r0, _ = nla008
    with pytest.raises(MeasurementError) as e:
        CS.aggregate_for_verdict(r0, "intended_power", condition=CS.WHITE_NOISE)
    assert e.value.code == "CONDITION_NOT_DECLARED"
    v = CS.aggregate_for_verdict(r0, "intended_power", condition=CS.WHITE_NOISE, declared=[CS.WHITE_NOISE])
    assert v == r0["conditional_aggregates"][CS.WHITE_NOISE]["intended_power"] > 0
    with pytest.raises(MeasurementError) as e:
        CS.aggregate_for_verdict(_census(reference=True, claim_scope=False), "intended_power")
    assert e.value.code == "CLAIM_SCOPE_REQUIRED"

    def undeclared():
        value = CS.aggregate_for_verdict(r0, "intended_power", condition=CS.WHITE_NOISE)
        return F.CaseBody({}, [C21.exact("intended power", value, value)])

    out = F.run_case(F.CaseSpec("TEST-CS6", "undeclared condition", "test", "analytic", (), "test", undeclared,
                                config=next(s.config for s in F.REGISTRY if s.case_id == "LAB-NLA-008")))
    assert out["verdict"] == "ERROR" and out["error"]["code"] == "CONDITION_NOT_DECLARED"


def test_m23_cs_r16_07_lab_nla_008_r0_is_all_white_noise_and_equals_r1(nla008):
    """M23-CS-R16-07 (CS-7, D5). LAB-NLA-008's two calls on one capture: r0 without, r1 with a noise reference.
    PASS iff r0's unconditional aggregate counts no line and its powers are 0, and r0's white-noise aggregate equals
    r1's unconditional aggregate: the same lines, and alias, intended and image powers equal exactly."""
    r0, r1 = nla008
    assert r0["aggregates"]["lines"] == [] and r0["aggregates"]["intended_power"] == 0.0
    assert r0["aggregates"]["identified_image_power"] == 0.0 and r0["aggregates"]["identified_alias_power"] == 0.0
    w0, u1 = r0["conditional_aggregates"][CS.WHITE_NOISE], r1["aggregates"]
    assert [e["observed_hz"] for e in w0["lines"]] == [e["observed_hz"] for e in u1["lines"]] != []
    for q in ("identified_alias_power", "intended_power", "identified_image_power"):
        assert w0[q] == u1[q], q
    assert all(not a["lines"] for c, a in r1["conditional_aggregates"].items())


def test_m23_cs_r16_08_the_claim_scope_is_opt_in_and_changes_nothing_else(monkeypatch):
    """M23-CS-R16-08 (CS-8 at unit level; the full 198-case regression is in the CS report). PASS iff (a) the entry
    point has no claim-scope keyword and revision 1 is its default; (b) a claim-scope result has the same lines,
    claims and statuses as the revision-2.1 result of the same call, only the aggregation differs; (c) the
    second evaluation is checked: a gate that answers differently the second time is CLAIM_SCOPE_RECORD_MISMATCH."""
    assert "claim_scope" not in E.identify.__kwdefaults__ and E.identify.__kwdefaults__["gate_revision"] == 1
    for ref, w in SETUPS:
        a, b = _census(reference=ref, weighting=w), _census(reference=ref, weighting=w, claim_scope=False)
        assert json.dumps(a["lines"], sort_keys=True, default=repr) == json.dumps(b["lines"], sort_keys=True,
                                                                                    default=repr)
        assert a["gate"] == b["gate"] and a["gate_conditions"] == b["gate_conditions"]
    calls = []
    real = G.evaluate

    def second_differs(m, **kw):
        out = real(m, **kw)
        calls.append(1)
        if len(calls) == 2:
            out["claims"][0]["presence"]["status"] = G.WITHHELD
        return out

    monkeypatch.setattr(G, "evaluate", second_differs)
    with pytest.raises(MeasurementError) as e:
        _census(reference=True)
    assert e.value.code == "CLAIM_SCOPE_RECORD_MISMATCH"


def test_m23_cs_r16_09_an_empty_aggregate_is_never_a_pass(nla008):
    """M23-CS-R16-09 (reviewer principle S8, round 16 CP2). LAB-NLA-008 r0's unconditional aggregate counts no line
    (its stored powers are 0, M23-CS-R16-07). PASS iff ``aggregate_for_verdict`` refuses every quantity of it with
    MeasurementError NO_QUALIFYING_MEASUREMENTS instead of returning 0; a case whose verdict reads it (alias power at
    most 0) is ERROR, never PASS; and a non-empty aggregate still returns its value."""
    r0, r1 = nla008
    for q in ("identified_alias_power", "intended_power", "identified_image_power", "alias_to_signal_db"):
        with pytest.raises(MeasurementError) as e:
            CS.aggregate_for_verdict(r0, q)
        assert e.value.code == "NO_QUALIFYING_MEASUREMENTS", q

    def on_empty():
        value = CS.aggregate_for_verdict(r0, "identified_alias_power")
        return F.CaseBody({}, [C21.exact("identified alias power", value, 0.0)])

    out = F.run_case(F.CaseSpec("TEST-S8", "empty aggregate", "test", "analytic", (), "test", on_empty,
                                config=next(s.config for s in F.REGISTRY if s.case_id == "LAB-NLA-008")))
    assert out["verdict"] == "ERROR" and out["error"]["code"] == "NO_QUALIFYING_MEASUREMENTS"
    assert CS.aggregate_for_verdict(r1, "intended_power") == r1["aggregates"]["intended_power"] > 0
