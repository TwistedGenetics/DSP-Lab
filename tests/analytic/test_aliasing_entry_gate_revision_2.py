"""Opt-in gate revision 2 in the aliasing entry point (runner/aliasing_entry.py, keyword ``gate_revision``).

Default (1): the output is the same JSON text, key order included, as the entry point frozen at commit df9acef
(tests/analytic/aliasing_entry_frozen_df9acef.py), on every fixture here. Opt-in (2): no claim of absence anywhere;
``below_noise_floor`` only for a permitted non-detection with its limit (conditional and not-assessed ones are
withheld); image lines in an aggregate of their own and never counted as alias; never a claim that revision 1 does
not make. Nine source-level mutations (M1 to M9), each exposed by one of the checks.

Noise draws use a label-derived fixture root (deterministic fixtures, not statistical evidence). Expected values come
from the gate records, from nonlinear_models.role_summary (Stage E) and from sums written here."""
from __future__ import annotations

import functools
import hashlib
import json
import math
import types
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest

import aliasing_entry_frozen_df9acef as FROZEN
from dsp_lab import config
from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.reference import series
from dsp_lab.runner import aliasing_entry as E, cases_m2_3_stage_e as C, line_gate as G, nonlinear_models as M
from dsp_lab.signals import oscillators as O

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT / "src" / "dsp_lab" / "runner" / "aliasing_entry.py"
FS = F(48000)
N = 8192
SEED_LABEL = "DSP-LAB M2.3 gate revision 2 entry-point opt-in test fixtures (deterministic, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63
SIG = 1e-4
AMPS = series.saw_series(np.arange(1, 20))
F0 = F(1997)
# phrases in which the words may occur: each denies a claim of absence
DENIALS = ("not detected at the stated detection limit (not absent)", "not detected (not absent)",
           "(not absent)", "withheld is never absence", "withheld is not absence", "never absence",
           "no statement about presence or absence", "never as absent", "none is treated as absent",
           "never treated as absent", "(never absent)")


def _cfg():
    return config.use(config.load("8.0.0"))


@pytest.fixture(autouse=True)
def cfg():
    with _cfg():
        yield


def rng(*k: int) -> np.random.Generator:
    return np.random.default_rng([SEED, *k])


def saw_model(f0: F = F0, K: int = 19) -> list[folding.Component]:
    return [folding.component(k * f0, complex(AMPS[k - 1]), f"harmonic {k}") for k in range(1, K + 1)]


@functools.cache
def fixtures() -> dict[str, tuple[tuple, dict]]:
    """name -> (positional arguments, keyword arguments) of identify."""
    out: dict[str, tuple[tuple, dict]] = {}
    r = rng(0)
    x, nz = O.additive(F0, FS, N, AMPS) + SIG * r.standard_normal(N), SIG * r.standard_normal(N)
    out["saw"] = ((x, FS, saw_model()), {"probes": [F(7001)], "noise": nz, "below_hz": 12000})
    out["saw_rectangular"] = ((x, FS, saw_model()), {"probes": [F(7001)], "noise": nz, "weighting": "rectangular"})
    out["saw_residual_noise"] = ((x, FS, saw_model()), {"probes": [F(7001)]})
    r = rng(1)
    out["noise_only"] = ((SIG * r.standard_normal(N), FS, saw_model()), {"noise": SIG * r.standard_normal(N)})
    r = rng(2)
    fl = F(10003, 10)
    xs = O.static_line(fl, FS, 256, 0.5j) + SIG * r.standard_normal(256)
    out["short_record"] = ((xs, FS, [folding.component(fl, 0.5j, "sine")]),
                           {"probes": [F(5000), F(15001, 2)], "noise": SIG * r.standard_normal(2048)})
    y, m, fs_out, _ = C.converter("linear 3/2")
    r = rng(3)
    out["images"] = ((y + SIG * r.standard_normal(y.size), fs_out, m.components),
                     {"noise": SIG * r.standard_normal(y.size)})
    wrong = [type(c)(c.frequency, c.amplitude * (1.5 if c.origin == "image 2" else 1.0), c.origin)
             for c in m.components]
    out["images_one_inconsistent"] = ((out["images"][0][0], fs_out, wrong), dict(out["images"][1]))
    r = rng(4)
    bins = FS / N
    spur = O.static_line(3 * F0 + F(5, 2) * bins, FS, N, 0.02)           # unmodelled, 2.5 bins from harmonic 3
    out["unmodelled_neighbour"] = ((x + spur, FS, saw_model()), {"noise": nz})
    return out


def run(name: str, module: types.ModuleType = E, **extra) -> dict:
    args, kw = fixtures()[name]
    with _cfg():
        return module.identify(*args, **kw, **extra)


def sweep_conditions() -> list[dict]:
    conds = []
    for i, f0 in enumerate((F(1997), F(2003), F(2011))):
        r = rng(10 + i)
        x = O.additive(f0, FS, N, AMPS) + O.static_line(F(15001, 2), FS, N, 0.01) + SIG * r.standard_normal(N)
        conds.append({"f0": f0, "x": x, "components": saw_model(f0), "noise": SIG * r.standard_normal(N)})
    return conds


def text(obj) -> str:
    return json.dumps(obj, default=repr)


def strings(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from strings(v)
    elif isinstance(obj, str):
        yield obj


def claims_of_absence(res: dict) -> list[str]:
    bad = []
    for s in strings(res):
        t = s.lower()
        for d in DENIALS:
            t = t.replace(d, "")
        if "absen" in t or "not present" in t or "does not exist" in t:
            bad.append(s)
    return bad


def check_r2(res: dict) -> None:
    """Invariants of an opt-in result; raises AssertionError."""
    assert res["gate"] == {"id": G.GATE_ID, "revision": 2}
    assert not claims_of_absence(res)
    ag = res["aggregates"]
    alias = image = intended = 0.0
    for ln in res["lines"]:
        cl, st = ln["claims"], ln["status"]
        nd = cl["non_detection"]
        assert st != "absent"
        if st == A.BELOW_FLOOR:
            lim = nd["detection_limit_amplitude"]
            assert nd["status"] == G.PERMITTED and isinstance(lim, float) and math.isfinite(lim) and lim > 0
            assert nd["statement"] == "not detected at the stated detection limit (not absent)"
        if nd["status"] in (G.CONDITIONAL, G.NOT_ASSESSED, G.WITHHELD) and ln["status_ungated"] == A.BELOW_FLOOR:
            assert st == E.WITHHELD
        if cl["phase_interval"]["status"] in (G.WITHHELD, G.NOT_APPLICABLE):
            assert ln["phase_rad"] is None and ln["u_phase_rad"] is None
        roles = {c["role"] for c in ln["contributions"]}
        det = ln["claims"]["presence"]["value"] == "detected"
        if ln["amplitude"] is None or not det or not roles:
            continue
        p = 0.5 * ln["amplitude"] ** 2 if ln["kind"] == folding.INTERIOR else ln["amplitude"] ** 2
        if roles == {A.ALIAS} and st in (A.MODEL_CONSISTENT, A.COLLISION):
            alias += p
        elif roles == {A.IMAGE} and st == A.MODEL_CONSISTENT:
            image += p
        elif roles == {A.INTENDED} and st != E.WITHHELD:
            intended += p
    assert ag["identified_alias_power"] == pytest.approx(alias, rel=1e-12, abs=0.0)
    assert ag["identified_image_power"] == pytest.approx(image, rel=1e-12, abs=0.0)
    assert ag["intended_power"] == pytest.approx(intended, rel=1e-12, abs=0.0)
    image_hz = {ln["observed_hz"] for ln in res["lines"] if {c["role"] for c in ln["contributions"]} == {A.IMAGE}}
    listed = {e["observed_hz"] for e in ag["image_lines"]} | {e["observed_hz"] for e in ag["excluded_image_lines"]}
    assert listed == image_hz
    assert not image_hz & {e["observed_hz"] for e in ag["excluded_lines"]}
    assert ag["worst_identified_alias"] is None or ag["worst_identified_alias"]["observed_hz"] not in image_hz
    assert not any("mixed or edge" in e["why"] for e in ag["excluded_image_lines"])


# -------------------------------------------------------------------------------------------- default unchanged
@pytest.mark.parametrize("name", sorted(fixtures()))
def test_default_output_is_the_frozen_entry_point_output(name):
    """gate_revision omitted, and gate_revision=1 given: the same JSON text as the entry point at df9acef."""
    want = text(run(name, FROZEN))
    assert text(run(name)) == want
    assert text(run(name, gate_revision=1)) == want
    assert json.loads(want)["gate"]["revision"] == 1


def test_default_sweep_is_the_frozen_sweep():
    conds = sweep_conditions()
    want = text(FROZEN.identify_sweep(conds, FS, probes=[F(15001, 2)]))
    assert text(E.identify_sweep(conds, FS, probes=[F(15001, 2)])) == want
    assert text(E.identify_sweep(conds, FS, probes=[F(15001, 2)], gate_revision=1)) == want
    assert "gate" not in json.loads(want)


def test_frozen_copy_is_the_committed_source_apart_from_its_notice():
    """The helper holds the df9acef text: every line of it after the notice is a line of that file, in order; the
    current entry point differs from it (so the comparison above is not a comparison of a file with itself)."""
    frozen = (ROOT / "tests" / "analytic" / "aliasing_entry_frozen_df9acef.py").read_text(encoding="utf-8")
    frozen = frozen.replace("\r\n", "\n")
    body = frozen[frozen.index("from __future__ import annotations"):]
    assert "gate_revision" not in body and "G.evaluate(rec.measurement, noise=noise)\n" in body
    assert hashlib.sha256(body.encode()).hexdigest() == \
        "825797f65e5f592d6266f5c464b9b2d4b734af872e319f45b1a9e06846f40b43"
    assert "gate_revision" in ENTRY.read_text(encoding="utf-8")


def test_unknown_revision_is_refused():
    args, kw = fixtures()["saw"]
    for bad in (0, 4, "2", True, None, 2.5):          # 3 is revision 2.1 since round 10
        with pytest.raises(ValueError, match="gate revision"):
            E.identify(*args, **kw, gate_revision=bad)
        with pytest.raises(ValueError, match="gate revision"):
            E.identify_sweep(sweep_conditions()[:0], FS, gate_revision=bad)


# ------------------------------------------------------------------------------------------------- opt-in path
@pytest.mark.parametrize("name", sorted(fixtures()))
def test_opt_in_invariants_and_never_a_claim_that_revision_1_does_not_make(name):
    r1, r2 = run(name), run(name, gate_revision=2)
    check_r2(r2)
    assert not claims_of_absence(r1)
    for a, b in zip(r1["lines"], r2["lines"]):
        assert a["observed_hz"] == b["observed_hz"] and a["status_ungated"] == b["status_ungated"]
        assert b["status"] in (a["status"], E.WITHHELD)
        if a["amplitude"] is None:
            assert b["amplitude"] is None
    assert r2["aggregates"]["identified_alias_power"] <= r1["aggregates"]["identified_alias_power"]
    assert r2["aggregates"]["intended_power"] <= r1["aggregates"]["intended_power"]
    assert set(r2["gate_revision_2"]) == {"residual_check", "separation", "record", "rules", "non_detection_rule"}
    json.dumps(r2, default=repr)


def test_permitted_non_detections_keep_their_limit():
    r2 = run("noise_only", gate_revision=2)
    assert [ln["status"] for ln in r2["lines"]].count(A.BELOW_FLOOR) == 19
    assert all(ln["claims"]["non_detection"]["detection_limit_amplitude"] < 1e-3 for ln in r2["lines"])
    assert r2["aggregates"]["identified_alias_power"] == 0.0 and r2["aggregates"]["worst_identified_alias"] is None


def test_conditional_non_detection_is_withheld_not_below_the_noise_floor():
    """N = 256: the neighbour check cannot run, so gate revision 2 makes the non-detections conditional. Revision 1
    reports the probes below the noise floor; the opt-in path reports them withheld."""
    r1, r2 = run("short_record"), run("short_record", gate_revision=2)
    p1 = [ln for ln in r1["lines"] if ln["role"] == A.PROBE]
    p2 = [ln for ln in r2["lines"] if ln["role"] == A.PROBE]
    assert [ln["status"] for ln in p1] == [A.BELOW_FLOOR] * 2
    assert [ln["claims"]["non_detection"]["status"] for ln in p2] == [G.CONDITIONAL] * 2
    assert [ln["status"] for ln in p2] == [E.WITHHELD] * 2
    assert all("not reported as below the noise floor" in ln["reason"] for ln in p2)
    assert any(c["code"] == "NEIGHBOUR_CHECK_NOT_ASSESSED" for c in r2["gate_conditions"])


def test_not_assessed_non_detection_is_withheld(monkeypatch):
    """No detection limit can be computed: the gate says not_assessed and the entry point reports withheld. Under
    revision 1 the same line is reported below the noise floor with no limit (the defect revision 2 removes)."""
    monkeypatch.setattr(G, "detection_limit", lambda *a, **k: None)
    r1, r2 = run("noise_only"), run("noise_only", gate_revision=2)
    assert {ln["status"] for ln in r1["lines"]} == {A.BELOW_FLOOR}
    assert all(ln["claims"]["non_detection"]["detection_limit_amplitude"] is None for ln in r1["lines"])
    assert {ln["claims"]["non_detection"]["status"] for ln in r2["lines"]} == {G.NOT_ASSESSED}
    assert {ln["status"] for ln in r2["lines"]} == {E.WITHHELD}
    assert all("not assessed" in ln["reason"] for ln in r2["lines"])
    check_r2(r2)


def test_image_lines_have_their_own_aggregate_and_are_never_alias():
    r1, r2 = run("images"), run("images", gate_revision=2)
    ag = r2["aggregates"]
    assert [ln["role"] for ln in r2["lines"]] == [A.INTENDED, A.IMAGE, A.IMAGE]
    assert ag["identified_alias_power"] == 0.0 and ag["worst_identified_alias"] is None
    assert ag["excluded_lines"] == [] and ag["excluded_image_lines"] == []
    assert [e["folded"] for e in ag["image_lines"]] == [[True], [True]]
    summary = M.role_summary(r2)                                        # Stage E's own aggregate of the same result
    assert ag["identified_image_power"] == pytest.approx(summary["identified_image_power"], rel=1e-14)
    assert ag["identified_image_power"] == pytest.approx(M.role_summary(r1)["identified_image_power"], rel=1e-14)
    assert ag["image_to_signal_db"] == pytest.approx(summary["image_to_signal_db"], rel=1e-12)
    # revision 1 lists the same lines under the mixed/edge wording (LIM-110); the opt-in path does not
    assert [e["role"] for e in r1["aggregates"]["excluded_lines"]] == [A.IMAGE, A.IMAGE]
    assert "identified_image_power" not in r1["aggregates"]


def test_image_line_that_is_not_consistent_is_listed_not_counted():
    r2 = run("images_one_inconsistent", gate_revision=2)
    ag = r2["aggregates"]
    st = {ln["observed_hz"]: ln["status"] for ln in r2["lines"] if ln["role"] == A.IMAGE}
    assert sorted(st.values()) == [A.MODEL_CONSISTENT, A.MODEL_INCONSISTENT]
    assert len(ag["image_lines"]) == 1 and len(ag["excluded_image_lines"]) == 1
    assert st[ag["excluded_image_lines"][0]["observed_hz"]] == A.MODEL_INCONSISTENT
    assert ag["identified_image_power"] == pytest.approx(M.role_summary(r2)["identified_image_power"], rel=1e-14)
    assert 0.0 < ag["identified_image_power"] < run("images", gate_revision=2)["aggregates"]["identified_image_power"]
    assert ag["identified_alias_power"] == 0.0


def test_unmodelled_neighbour_withholds_the_line_under_revision_2_only():
    """A component that is not in the model, 2.5 bins from harmonic 3: revision 1 keeps a claim on harmonic 3,
    the opt-in path withholds it and says nothing about the origin of the excess."""
    r1, r2 = run("unmodelled_neighbour"), run("unmodelled_neighbour", gate_revision=2)
    h1, h2 = r1["lines"][2], r2["lines"][2]
    assert h1["contributions"][0]["origin"] == "harmonic 3" and h1["status"] != E.WITHHELD
    assert h2["status"] == E.WITHHELD and h2["amplitude"] is None
    assert "UNMODELLED_NEIGHBOUR_SUSPECTED" in h2["claims"]["conditions"]
    assert 2 in r2["gate_revision_2"]["residual_check"]["excess_lines"]
    assert not any("alias" in c["detail"] for c in r2["gate_conditions"]
                   if c["code"] == "UNMODELLED_NEIGHBOUR_SUSPECTED")


def test_phase_is_reported_only_where_the_gate_states_it():
    hann, rect = run("saw", gate_revision=2), run("saw_rectangular", gate_revision=2)
    stated = [ln for ln in hann["lines"] if ln["phase_rad"] is not None]
    assert len(stated) >= 15 and all(ln["claims"]["phase_interval"]["status"] == G.APPROXIMATE for ln in stated)
    assert all(ln["u_phase_rad"] > 0 for ln in stated)
    withheld = [ln for ln in rect["lines"] if ln["claims"]["phase_interval"]["status"] == G.WITHHELD]
    assert withheld and all(ln["phase_rad"] is None for ln in withheld)
    assert "phase_rad" not in run("saw")["lines"][0]


def test_opt_in_sweep_uses_revision_2_in_every_condition():
    conds = sweep_conditions()
    s1 = E.identify_sweep(conds, FS, probes=[F(15001, 2)])
    s2 = E.identify_sweep(conds, FS, probes=[F(15001, 2)], gate_revision=2)
    assert s2["gate"] == {"id": G.GATE_ID, "revision": 2}
    assert [c["gate"]["revision"] for c in s2["conditions"]] == [2, 2, 2]
    for c in s2["conditions"]:
        check_r2(c)
    for o, a in s2["attributions"].items():                           # never an attribution revision 1 does not make
        assert a["status"] in (s1["attributions"][o]["status"], "not_attributed")
    assert sorted(s2["attributions"]) == sorted(s1["attributions"])


# --------------------------------------------------------------------------------------------------- mutations
def mutant(old: str, new: str) -> types.ModuleType:
    src = ENTRY.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert src.count(old) == 1, f"mutation site not unique or missing: {old!r}"
    mod = types.ModuleType("aliasing_entry_mutant")
    exec(compile(src.replace(old, new), "aliasing_entry_mutant", "exec"), mod.__dict__)   # noqa: S102 - test only
    return mod


def test_m1_revision_1_status_mapping_used_with_the_revision_2_gate():
    m = mutant("if gate_revision == 2 and st == A.BELOW_FLOOR:", "if False and st == A.BELOW_FLOOR:")
    check_r2(run("short_record", gate_revision=2))
    with pytest.raises(AssertionError):
        check_r2(run("short_record", m, gate_revision=2))


def test_m2_not_assessed_accepted_as_a_non_detection(monkeypatch):
    m = mutant('if nd["status"] == G.PERMITTED and _has_limit(nd):',
               'if nd["status"] in (G.PERMITTED, G.NOT_ASSESSED):')
    monkeypatch.setattr(G, "detection_limit", lambda *a, **k: None)
    check_r2(run("noise_only", gate_revision=2))
    with pytest.raises(AssertionError):
        check_r2(run("noise_only", m, gate_revision=2))


def test_m3_conditional_non_detection_accepted():
    m = mutant('if nd["status"] == G.PERMITTED and _has_limit(nd):',
               'if nd["status"] in (G.PERMITTED, G.CONDITIONAL) and _has_limit(nd):')
    with pytest.raises(AssertionError):
        check_r2(run("short_record", m, gate_revision=2))


def test_m4_image_lines_counted_as_alias():
    m = mutant("if roles == {A.ALIAS}:", "if roles <= {A.ALIAS, A.IMAGE}:")
    bad = run("images", m, gate_revision=2)
    assert bad["aggregates"]["identified_alias_power"] > 1e-4
    with pytest.raises(AssertionError):
        check_r2(bad)


def test_m5_image_lines_left_under_the_mixed_edge_wording():
    m = mutant("elif r2 and roles == {A.IMAGE}:", "elif False:")
    bad = run("images", m, gate_revision=2)
    assert bad["aggregates"]["identified_image_power"] == 0.0
    with pytest.raises(AssertionError):
        check_r2(bad)


def test_m6_image_aggregate_counts_a_line_that_is_not_consistent():
    m = mutant("if counted and gst == A.MODEL_CONSISTENT:", "if counted:")
    bad = run("images_one_inconsistent", m, gate_revision=2)
    assert bad["aggregates"]["identified_image_power"] > M.role_summary(bad)["identified_image_power"]
    with pytest.raises(AssertionError):
        check_r2(bad)


def test_m7_sweep_does_not_pass_the_revision_on():
    m = mutant("noise=c.get(\"noise\"), weighting=weighting, gate_revision=2))",
               "noise=c.get(\"noise\"), weighting=weighting))")
    with _cfg():
        s = m.identify_sweep(sweep_conditions(), FS, probes=[F(15001, 2)], gate_revision=2)
    assert [c["gate"]["revision"] for c in s["conditions"]] == [1, 1, 1]            # the test above requires 2


def test_m8_phase_reported_although_the_gate_withholds_it():
    m = mutant('ph_ok = amp_ok and cl["phase_interval"]["status"] not in (G.WITHHELD, G.NOT_APPLICABLE)',
               "ph_ok = amp_ok")
    with pytest.raises(AssertionError):
        check_r2(run("saw_rectangular", m, gate_revision=2))


def test_m9_default_switched_to_revision_2():
    m = mutant('below_hz: Any = None,\n             gate_revision: int = 1) -> dict[str, Any]:',
               'below_hz: Any = None,\n             gate_revision: int = 2) -> dict[str, Any]:')
    assert text(run("short_record", m)) != text(run("short_record", FROZEN))
    assert run("short_record", m)["gate"]["revision"] == 2
