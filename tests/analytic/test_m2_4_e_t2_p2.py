"""E-T2 package P2 script (scripts/m2_4/e_t2_p2.py; docs/M2_4_E_T2_PREREGISTRATION_P2.md; reviewer decision C9).

Every test carries a stable ID (M24-ET2P2-nn). No registered root draws a number. The end-to-end tests run the
script's rehearsal mode on the registration's throwaway test label (s4.3, root 1511315349492644234) with 2 captures
per family and stage, in a temporary directory, with the tree state replaced (the script refuses a dirty tree).
References: the registration and its round-15 exact computation (results/research/m2_4/e_t2_final_r15.json) for the
thresholds; the gate record of the same capture for q; an uninterrupted rehearsal for the resumed one. Tolerance:
none (exact integers, equal arrays) unless stated. PASS iff every assertion holds.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]


def _load():
    spec = importlib.util.spec_from_file_location("m2_4_e_t2_p2", REPO / "scripts/m2_4/e_t2_p2.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, mod)
    spec.loader.exec_module(mod)
    return mod


P = _load()
CLEAN = lambda: {"commit": "0" * 40, "clean": True}          # noqa: E731
DIRTY = lambda: {"commit": "0" * 40, "clean": False}         # noqa: E731
R15 = json.loads((REPO / "results/research/m2_4/e_t2_final_r15.json").read_text(encoding="utf-8"))["result"]
P2 = R15["packages"]["P2: (24, 52) + cap 18 + L3x"]["thresholds"]


def _rehearse(out: Path, **kw):
    return P.run(mode="rehearsal", label=P.TEST_LABEL, n1=2, n2=2, out_dir=out, git=CLEAN, **kw)


def _fam(name, trusted=0, q01=190, q001=19, hann=None):
    f = {"family": name, "trusted": trusted, "q_below": {"0.1": q01, "0.01": q001},
         "integrity": {"measurement_errors": 0, "not_evaluable": 0}}
    if name in P.HANN_FAMILIES:
        bins = {"noise-only": 9, "band-limited": 6, "transition-tone": 4}[name]
        f["hann"] = hann or {"trusted": 0, "p_below_per_bin": {"0.1": {str(b): 200 for b in range(bins)},
                                                                "0.01": {str(b): 20 for b in range(bins)}}}
    return f


def _s1(**over):
    out = [_fam(n) for n in P.FAMILIES]
    for i, kv in over.items():
        out[int(i[1:])].update(kv)
    return out


def test_m24_et2p2_01_thresholds_are_those_of_the_registration_and_package_p2():
    """M24-ET2P2-01. Quantity: decision integers. PASS iff T2-A (24, 52), the cap 18 and the L3x bands equal the
    round-15 exact computation of P2, L3 equals its registered bands, L1, L2, H1-H3 equal registration s5.3-s5.4,
    and the frozen registration text has its recorded SHA-256."""
    assert (P.STAGE1_REJECT_AT, P.STAGE2_REJECT_AT) == (P2["stage_1_reject_if_K1_at_least"],
                                                        P2["stage_2_reject_if_K1_plus_K2_at_least"]) == (24, 52)
    assert P.CAP_REJECT_AT == P2["per_family_cap_reject_if_count_at_least"] == 18
    assert {f: list(b) for f, b in P.L3X_BAND.items()} == P2["per_family_band_q_below_0.1_over_6000"]
    assert {f: list(b) for f, b in P.L3_BAND.items()} == P2["registered_L3_band_q_below_0.1_stage_1"]
    assert (P.L1_BAND, P.L2_BAND, P.H1_BAND, P.H2_BAND, P.H3_MAX) == ((1024, 1259), (82, 161), (147, 257), (5, 41), 16)
    assert P.registration_sha256() == P.REGISTRATION_SHA256
    assert {s: P.H.root(lb) for s, lb in P.STAGE_LABELS.items()} == P.STAGE_ROOTS
    assert P.H.root(P.TEST_LABEL) == P.TEST_ROOT
    assert not (set(P.STAGE_ROOTS.values()) | {P.TEST_ROOT}) & (P.H.SPENT_ROOTS | P.H.RESERVED_ROOTS)


def test_m24_et2p2_02_stage_one_outcomes():
    """M24-ET2P2-02. Quantity: outcome. Synthetic stage-1 counts. PASS iff K1 = 23 continues and 24 is FAIL (level)
    with the law and hann rules reported as descriptive (4a); one L3 band miss is FAIL (law) naming it; an H1 miss
    is FAIL (hann); both give FAIL (hann and law); an integrity count gives ERROR before any rule."""
    base = _s1()
    assert P.decide_stage1(base)["continue"] is True
    k23 = _s1(f0={"trusted": 23})
    assert P.decide_stage1(k23)["continue"] is True
    k24 = P.decide_stage1(_s1(f0={"trusted": 24}))
    assert k24["outcome"] == "FAIL (level)" and not k24["continue"] and "stage_1_rules_descriptive" in k24
    law = P.decide_stage1(_s1(f1={"q_below": {"0.1": 241, "0.01": 19}}))
    assert law["outcome"] == "FAIL (law)" and "L3 integer-delay" in law["reason"]
    bad_hann = copy.deepcopy(base)
    bad_hann[3]["hann"]["p_below_per_bin"]["0.1"]["0"] = 146
    assert P.decide_stage1(bad_hann)["outcome"] == "FAIL (hann)"
    bad_hann[0]["q_below"]["0.1"] = 143
    assert P.decide_stage1(bad_hann)["outcome"] == "FAIL (hann and law)"
    broken = _s1(f2={"integrity": {"measurement_errors": 1}, "trusted": 30})
    assert P.decide_stage1(broken)["outcome"] == "ERROR"


def test_m24_et2p2_03_final_outcomes_with_the_cap_and_l3x():
    """M24-ET2P2-03. Quantity: outcome. Synthetic counts over both stages. PASS iff K1 + K2 = 51 is PASS and 52 is
    FAIL (level); a family with 18 trusted of 6000 fails and 17 does not; a family with 483 (31-test) or 661 counts
    at q < 0.1 fails, 484 and 660 do not (483 passes for a 46-test family); both kinds are named together; an
    integrity count gives ERROR."""
    s1 = _s1()
    s2 = [_fam(n, q01=380) for n in P.FAMILIES]
    assert P.decide_final(s1, s2)["outcome"] == "PASS"
    for f, k in zip(s2, (9, 9, 9, 8, 8, 8)):                # 51 in all, no family near the cap
        f["trusted"] = k
    assert P.decide_final(s1, s2)["outcome"] == "PASS"
    s2[3]["trusted"] = 9                                       # 52
    assert P.decide_final(s1, s2)["outcome"] == "FAIL (level)"
    s2 = [_fam(n, q01=380) for n in P.FAMILIES]
    s2[0]["trusted"] = 51
    assert P.decide_final(s1, s2)["outcome"] == "FAIL (family: identity)"
    s2 = [_fam(n, q01=380) for n in P.FAMILIES]
    s2[1]["trusted"] = 17
    assert P.decide_final(s1, s2)["outcome"] == "PASS"
    s2[1]["trusted"] = 18
    assert P.decide_final(s1, s2)["outcome"] == "FAIL (family: integer-delay)"
    s2 = [_fam(n, q01=380) for n in P.FAMILIES]
    s2[0]["q_below"]["0.1"] = 483 - 190
    s2[4]["q_below"]["0.1"] = 483 - 190
    out = P.decide_final(s1, s2)
    assert out["families_failing_cap_or_L3x"] == ["identity"]
    s2[0]["q_below"]["0.1"] = 484 - 190
    s2[5]["q_below"]["0.1"] = 661 - 190
    for f, k in zip(s2, (9, 9, 9, 9, 8, 8)):
        f["trusted"] = k
    assert P.decide_final(s1, s2)["outcome"] == "FAIL (level; family: transition-tone)"
    s2[3]["integrity"] = {"measurement_errors": 1}
    assert P.decide_final(s1, s2)["outcome"] == "ERROR"


def test_m24_et2p2_04_a_rehearsal_runs_end_to_end_and_judges_nothing(tmp_path):
    """M24-ET2P2-04. Quantity: record, per-capture statistics. Rehearsal, test label, n = 2 per family and stage.
    PASS iff the outcome is NOT JUDGED, integrity is clean, stage 1 holds six families with the hann arm on three,
    every q equals m x the smallest p of the gate record of the same capture (recomputed here from the stored
    manifest's streams), and every checkpoint file has the SHA-256 recorded in the result."""
    res = _rehearse(tmp_path / "r")
    assert res["decision"]["outcome"].startswith("NOT JUDGED")
    assert P.integrity_ok(res["stage_1"]) and [f["family"] for f in res["stage_1"]] == list(P.FAMILIES)
    assert [f["family"] for f in res["stage_1"] if "hann" in f] == list(P.HANN_FAMILIES)
    ck = tmp_path / "r" / "checkpoints"
    for name, sha in res["checkpoint_files_sha256"].items():
        import hashlib
        assert hashlib.sha256((ck / name).read_bytes()).hexdigest() == sha
    with P.H.config.use(P.H.config.load(P.H.CFG)):
        fx = P.H.negative_control_fixtures()["noise-only"]
        child = P.H.streams(P.TEST_ROOT, 6, 3, 2)[1]
        rng = np.random.Generator(np.random.PCG64(child))
        y = fx.clean + P.H.SIGMA * rng.standard_normal(fx.n_out)
        ref = P.H.SIGMA * rng.standard_normal(P.H.N_REF)
        ls = P.H.RS.component_lines(y, fx.plan, fx.decl, settle_out_samples=0, noise_reference=ref,
                                    weights="rectangular")
        rec = P.H.GT.trusted_detections(ls, planned_absent_bins=fx.absent_bins, alpha_trusted=1e-3)
    q = np.load(ck / "stage1_3_noise-only_q.npy")
    assert q[1] == fx.m * min(t.p_value for t in rec.lines)
    assert np.load(ck / "stage1_3_noise-only_hann_p.npy").shape == (2, 9)


def test_m24_et2p2_05_an_interrupted_run_resumes_to_the_same_result(tmp_path):
    """M24-ET2P2-05. Quantity: per-capture statistics and counts. A rehearsal interrupted before stage-1 family 3,
    then resumed by the same call. PASS iff the interruption leaves no result.json, the resumed run gives the same
    stage counts and byte-identical q arrays as an uninterrupted run, and a third call is refused."""
    with pytest.raises(P.Interrupted):
        _rehearse(tmp_path / "a", interrupt_after=(1, 3))
    assert not (tmp_path / "a" / "result.json").exists()
    assert len(list((tmp_path / "a" / "checkpoints").glob("stage1_*.json"))) == 3
    a = _rehearse(tmp_path / "a")
    b = _rehearse(tmp_path / "b")
    strip = lambda s: [{k: v for k, v in f.items() if k != "seconds"} for f in s]   # noqa: E731
    assert strip(a["stage_1"]) == strip(b["stage_1"]) and strip(a["stage_2"] or []) == strip(b["stage_2"] or [])
    for p in (tmp_path / "b" / "checkpoints").glob("*.npy"):
        assert (tmp_path / "a" / "checkpoints" / p.name).read_bytes() == p.read_bytes()
    with pytest.raises(P.H.Refusal) as e:
        _rehearse(tmp_path / "a")
    assert e.value.code == "ALREADY_RUN"


def test_m24_et2p2_06_refusals(tmp_path, monkeypatch):
    """M24-ET2P2-06. Quantity: refusal code. PASS iff the script refuses: a dirty tree; the registered stage label in
    a rehearsal; a rehearsal without sizes; the registered run without an owner decision naming E-T2; a run with a
    rehearsal parameter; a resume on another commit; and a run when the registration's frozen text differs."""
    def code(fn):
        with pytest.raises(P.H.Refusal) as e:
            fn()
        return e.value.code
    assert code(lambda: P.run(mode="rehearsal", label=P.TEST_LABEL, n1=2, n2=2, out_dir=tmp_path / "x",
                              git=DIRTY)) == "DIRTY_TREE"
    assert code(lambda: P.run(mode="rehearsal", label=P.STAGE_LABELS[1], n1=2, n2=2, out_dir=tmp_path / "x",
                              git=CLEAN)) == "REGISTERED_PARAMETERS"
    assert code(lambda: P.run(mode="rehearsal", label=P.TEST_LABEL, n1=2, n2=None, out_dir=tmp_path / "x",
                              git=CLEAN)) == "REHEARSAL_PARAMETERS"
    assert code(lambda: P.run(mode="run", git=CLEAN)) == "NOT_AUTHORISED"
    assert code(lambda: P.run(mode="run", authorisation="OWNER-030", git=CLEAN)) == "NOT_AUTHORISED"
    assert code(lambda: P.run(mode="run", n1=2, git=CLEAN)) == "REGISTERED_PARAMETERS"
    with pytest.raises(P.Interrupted):
        _rehearse(tmp_path / "y", interrupt_after=(1, 1))
    assert code(lambda: P.run(mode="rehearsal", label=P.TEST_LABEL, n1=2, n2=2, out_dir=tmp_path / "y",
                              git=lambda: {"commit": "1" * 40, "clean": True})) == "RESUME_MISMATCH"
    monkeypatch.setattr(P, "REGISTRATION_SHA256", "0" * 64)
    assert code(lambda: _rehearse(tmp_path / "z")) == "FREEZE_MISMATCH"


def test_m24_et2p2_07_the_run_needs_a_matching_freeze_record(tmp_path, monkeypatch):
    """M24-ET2P2-07. Quantity: refusal code, freeze record. With a temporary results directory and an owner
    decision naming E-T2 in a temporary copy: PASS iff --run without a freeze record is refused, the freeze writes
    the hashes of all three frozen texts and every source, and a source whose hash differs from the record is refused.
    D-1 (round 16): the decision authorises only if it also names the freeze record's SHA-256."""
    repo = tmp_path / "repo"
    (repo / "docs" / "governance").mkdir(parents=True)
    owner = repo / "docs" / "governance" / "OWNER_DECISIONS.md"
    owner.write_text("| OWNER-099 | test row: E-T2 run authorised | test | in force |\n", encoding="utf-8")
    monkeypatch.setattr(P, "OUT_DIR", tmp_path / "e_t2")

    def never(*a, **k):                     # a bypassed check must fail here, before any registered number is drawn
        raise AssertionError("the run reached the drawing step")

    monkeypatch.setattr(P, "_stage", never)
    with pytest.raises(P.H.Refusal) as e:   # names E-T2, but there is no freeze record to name
        P.check_authorisation("OWNER-099", repo)
    assert e.value.code == "NOT_AUTHORISED"
    real_check = P.check_authorisation
    monkeypatch.setattr(P, "check_authorisation", lambda ref, repo=REPO: None)
    with pytest.raises(P.H.Refusal) as e:
        P.run(mode="run", authorisation="OWNER-099", git=CLEAN)
    assert e.value.code == "FREEZE_MISMATCH"
    rec = P.freeze(out_dir=tmp_path / "e_t2", git=CLEAN)
    assert rec["registration_sections_1_12_sha256_lf"] == P.REGISTRATION_SHA256
    assert "scripts/m2_4/e_t2_p2.py" in rec["sources_sha256_lf"] and "scripts/m2_4/binding_evaluation.py" in \
        rec["sources_sha256_lf"] and rec["revision_p2_sections_1_9_sha256_lf"] == P.revision_sha256()
    assert rec["revision_d1_sections_1_6_sha256_lf"] == P.revision_d1_sha256()
    with pytest.raises(P.H.Refusal) as e:   # still names E-T2 only
        real_check("OWNER-099", repo)
    assert e.value.code == "NOT_AUTHORISED"
    sha = P.H.lf_sha256(tmp_path / "e_t2" / P.FREEZE_FILE)
    owner.write_text(f"| OWNER-099 | test row: E-T2 run authorised, freeze record {sha} | test | in force |\n",
                     encoding="utf-8")
    real_check("OWNER-099", repo)           # names E-T2 and this freeze record: accepted
    changed = json.loads((tmp_path / "e_t2" / P.FREEZE_FILE).read_text(encoding="utf-8"))
    changed["sources_sha256_lf"]["scripts/m2_4/e_t2_p2.py"] = "0" * 64
    (tmp_path / "e_t2" / P.FREEZE_FILE).write_text(json.dumps(changed), encoding="utf-8")
    with pytest.raises(P.H.Refusal) as e:
        P.run(mode="run", authorisation="OWNER-099", git=CLEAN)
    assert e.value.code == "FREEZE_MISMATCH"


def test_m24_et2p2_08_the_revision_text_is_frozen_by_section():
    """M24-ET2P2-08. Quantity: SHA-256. PASS iff the P2 revision's frozen part runs from its line "## 1. " to its
    line "## 10. " (the header's mention of both markers is excluded) and a change outside it leaves the hash."""
    text = (REPO / P.REVISION).read_bytes().replace(b"\r\n", b"\n")
    start, end = text.index(b"\n## 1. ") + 1, text.index(b"\n## 10. ") + 1
    assert text[start:].startswith(b"## 1. Decision and scope") and text[end:].startswith(b"## 10. Freeze record")
    import hashlib
    assert P.revision_sha256() == hashlib.sha256(text[start:end]).hexdigest()


def test_m24_et2p2_09_checkpoints_of_another_run_or_damaged_are_refused(tmp_path):
    """M24-ET2P2-09. Quantity: refusal code. A rehearsal interrupted after two stage-1 families. PASS iff resuming
    is refused when a checkpoint's header names another commit (CHECKPOINT_MISMATCH) and when a stored q array
    differs from its recorded SHA-256 (CHECKPOINT_DAMAGED)."""
    out = tmp_path / "c"
    with pytest.raises(P.Interrupted):
        _rehearse(out, interrupt_after=(1, 2))
    ck = out / "checkpoints"
    meta = ck / "stage1_0_identity.json"
    good = meta.read_text(encoding="utf-8")
    other = json.loads(good)
    other["header"]["commit"] = "1" * 40
    meta.write_text(json.dumps(other), encoding="utf-8")
    with pytest.raises(P.H.Refusal) as e:
        _rehearse(out)
    assert e.value.code == "CHECKPOINT_MISMATCH"
    meta.write_text(good, encoding="utf-8")
    q = ck / "stage1_1_integer-delay_q.npy"
    q.write_bytes(q.read_bytes()[:-1] + b"\x01")
    with pytest.raises(P.H.Refusal) as e:
        _rehearse(out)
    assert e.value.code == "CHECKPOINT_DAMAGED"


def test_m24_et2p2_10_a_gate_decision_that_contradicts_q_is_an_integrity_failure(monkeypatch):
    """M24-ET2P2-10. Quantity: integrity count. Two rehearsal captures of the identity family with the gate's
    ``capture_trusted`` forced to True (q itself unchanged, far above alpha_T). PASS iff both captures count as
    q-rule mismatches (C-5a), so the stage would be ERROR, never a pass."""
    import dataclasses
    real = P.H.GT.trusted_detections

    def forced(*a, **k):
        return dataclasses.replace(real(*a, **k), capture_trusted=True)

    with P.H.config.use(P.H.config.load(P.H.CFG)):
        fx = P.H.negative_control_fixtures()["identity"]
        monkeypatch.setattr(P.H.GT, "trusted_detections", forced)
        r = P.run_family(fx, P.H.streams(P.TEST_ROOT, 6, 0, 2), hann=False, manifest=[])
    assert r["counts"]["integrity"]["q_rule_mismatch"] == 2 and not P.integrity_ok([r["counts"]])
