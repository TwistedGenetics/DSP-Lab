"""M2.4 binding harness (scripts/m2_4/binding_evaluation.py): refusals, records and determinism.

docs/M2_4_PREREGISTRATION.md Revision 4 (R4-4, R4-6, R4-7) and AC-RS-13 ("the held-out tool refuses a source
mismatch, a spent root and a second run; each refusal is demonstrated once on a scratch copy").

No reserved root is used and no binding experiment is run here: every test that names a reserved root asserts that
the harness refuses it BEFORE a random number is drawn. Random numbers come only from the throwaway label
``H.TEST_LABEL`` (root 8808193930090881426 and roots derived from it with the family suffixes; never evidence), with
tiny trial counts through ``n_trials``, which binding mode refuses.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("m2_4_binding_evaluation",
                                               REPO / "scripts" / "m2_4" / "binding_evaluation.py")
H = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = H
_spec.loader.exec_module(H)

COMMIT = "0" * 40                        # a fake freeze commit for scratch runs
CLEAN = lambda: {"commit": COMMIT, "clean": True}          # noqa: E731
DIRTY = lambda: {"commit": COMMIT, "clean": False}         # noqa: E731
REHEARSAL_COMMIT = "4b32c50d21a9ec07e8aad16f5d7e388080023bd2"      # freeze commit of the committed rehearsal
REHEARSAL_ROOTS = {H.root(f"{H.REHEARSAL_LABEL} calibration-analogue line-coverage"),
                   H.root(f"{H.REHEARSAL_LABEL} calibration-analogue detection"),
                   H.root(f"{H.REHEARSAL_LABEL} held-out-analogue line-coverage {REHEARSAL_COMMIT}"),
                   H.root(f"{H.REHEARSAL_LABEL} held-out-analogue detection {REHEARSAL_COMMIT}")}
ROUND9 = REHEARSAL_ROOTS | {H.root(H.TEST_LABEL)}


def code_of(fn, *a, **k) -> str | None:
    try:
        fn(*a, **k)
    except H.Refusal as r:
        return r.code
    return None


def _core(statements):
    drop = ("seconds",)
    return [{k: v for k, v in s.items() if k not in drop} for s in statements]


# ===================================================================================== roots and design values

def test_roots_are_the_documented_ones_and_no_list_overlaps():
    assert H.root(H.CALIBRATION_LABELS["line-coverage"]) == 5275324496601373807
    assert H.root(H.CALIBRATION_LABELS["detection"]) == 4867512506078119994
    assert H.BINDING_CALIBRATION_ROOTS == {k: H.root(v) for k, v in H.CALIBRATION_LABELS.items()}
    assert H.root("DSP-LAB M2.4 pre-registration v1 calibration negative-controls") == 837007940343446286
    assert H.root(f"{H.REHEARSAL_LABEL} calibration-analogue line-coverage") == 923852291546843184
    assert H.root(f"{H.REHEARSAL_LABEL} calibration-analogue detection") == 852371388743903204
    assert H.root(H.TEST_LABEL) == 8808193930090881426
    assert H.root("DSP-LAB M2.4 lab cases (deterministic fixtures, not statistical evidence)") == 3126500631285872118
    assert H.root("DSP-LAB M2.3 Stage D lab cases (deterministic fixtures, not statistical evidence)") in H.SPENT_ROOTS
    assert not H.SPENT_ROOTS & H.RESERVED_ROOTS
    assert REHEARSAL_ROOTS <= H.SPENT_ROOTS and len(REHEARSAL_ROOTS) == 4          # spent by the rehearsal
    assert REHEARSAL_ROOTS == {923852291546843184, 852371388743903204, 8746668928324912774, 1536611007344007054}
    assert H.root(H.TEST_LABEL) not in (H.SPENT_ROOTS | H.RESERVED_ROOTS)
    assert not ROUND9 & H.RESERVED_ROOTS
    assert len(H.RESERVED_ROOTS) == 18 and 0x4D325F35 in H.SPENT_ROOTS


def test_every_root_in_the_contracts_and_both_preregistrations_is_in_the_harness_lists():
    known = H.SPENT_ROOTS | H.RESERVED_ROOTS | ROUND9
    for doc in ("MATHEMATICAL_CONTRACTS.md", "M2_4_PREREGISTRATION.md", "M2_5_PREREGISTRATION.md"):
        text = (REPO / "docs" / doc).read_text(encoding="utf-8")
        found = {int(m) for m in re.findall(r"(?<![\d.,])\d{15,19}(?!\d)", text)}
        assert found and found <= known, (doc, sorted(found - known))


def test_bands_and_pd_reproduce_the_preregistered_numbers_and_the_quadrature_agrees():
    assert H.band(2000, 0.95, 0.99) == (1874, 1924)                            # AC-RS-8 coverage band
    assert H.band(2000, 0.2300, 0.999) == (399, 523)                           # round-3 bands (nu -> infinity)
    assert H.band(2000, 0.6555, 0.999) == (1241, 1380)
    assert abs(H.prob_inside(2000, 0.95, 1874, 1924) - 0.9912) < 5e-5
    table = {50: (0.1781, 0.5535, 0.9493, 0.99992), 100: (0.2026, 0.6049, 0.9664, 0.99997),
             1000: (0.2271, 0.6505, 0.9774, 0.99999)}                         # R2-4
    for nu, row in table.items():
        for snr, want in zip(H.SNR_DB, row):
            a, b = H.pd_ncf(snr, nu), H.pd_quadrature(snr, nu)
            assert abs(a - want) < (6e-5 if want < 0.999 else 6e-6), (nu, snr, a)
            assert abs(a - b) <= H.PD_QUADRATURE_TOLERANCE, (nu, snr, a, b)
    d = H.design()
    assert d["quadrature_agrees"] and d["line-coverage"]["band"] == [1874, 1924] and d["pre_registered_size"]
    assert d["chance_failure_of_a_correct_system_on_the_five_statements"] <= 0.0088 + 4 * 0.001 + 5e-5
    # mutation of the reference value: the Marcum-Q (nu -> infinity) band differs from the nu = 1000 band
    assert tuple(d["detection-6dB"]["band"]) != (399, 523)


def test_fixtures_are_the_preregistered_ones():
    with H.config.use(H.config.load(H.CFG)):
        fx = H.fixtures()
    cov = fx["line-coverage"]
    assert (cov.L, cov.M, cov.u, cov.n_out, cov.weights, cov.bin, len(cov.planned_bins)) == (3, 2, 32, 96, "hann",
                                                                                              3, 9)
    for d in H.SNR_DB:
        f = fx[f"detection-{d}dB"]
        assert (f.L, f.M, f.u, f.n_out, f.weights, f.bin, len(f.planned_bins)) == (5, 1, 16, 80, "rectangular", 3, 10)
        assert abs(f.snr_realised / 10 ** (d / 10) - 1) < 1e-12
    assert 0.01 / 10 == H.P_FA                    # configuration 8.0.0 union bound over 10 planned lines
    assert H.N_REF - 1 == 1000 and H.N_TRIALS == 2000 and H.SIGMA == 0.05


# ===================================================================================== refusals

def test_reserved_roots_are_refused_without_binding_and_spent_roots_always():
    cal = dict(H.BINDING_CALIBRATION_ROOTS)
    assert code_of(H.check_roots, cal, binding=False) == "RESERVED_ROOT"
    assert code_of(H.check_roots, cal, binding=True) is None
    swapped = {"line-coverage": cal["detection"], "detection": cal["line-coverage"]}
    assert code_of(H.check_roots, swapped, binding=True) == "RESERVED_ROOT"
    for other in (837007940343446286, 4394108686856909906, 8456843351981038264, 7837581508907984706,
                  1237220207295204858):
        assert code_of(H.check_roots, {"line-coverage": other, "detection": 1}, binding=True) == "RESERVED_ROOT"
        assert code_of(H.check_roots, {"line-coverage": other, "detection": 1}, binding=False) == "RESERVED_ROOT"
    for spent in (20261202, 2439252599816443446, 3126500631285872118):
        for binding in (False, True):
            assert code_of(H.check_roots, {"line-coverage": spent, "detection": 1}, binding=binding) == "SPENT_ROOT"
    assert code_of(H.check_roots, {"line-coverage": 7, "detection": 8}, binding=False, recorded={8}) == "SPENT_ROOT"
    assert code_of(H.check_roots, {"line-coverage": 7, "detection": 7}, binding=False) == "ROOT_COLLISION"
    assert code_of(H.check_roots, {"line-coverage": 7, "detection": 8}, binding=False) is None


def test_no_random_number_is_drawn_from_a_refused_root(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a stream was created from a refused root")
    monkeypatch.setattr(H, "streams", boom)
    cal = dict(H.BINDING_CALIBRATION_ROOTS)
    assert code_of(H.run_statements, cal, 2, binding=False, with_mutants=False) == "RESERVED_ROOT"
    assert code_of(H.run_statements, cal, 2, binding=True, with_mutants=False) == "TRIAL_COUNT"
    assert code_of(H.run_statements, {"line-coverage": 20261202, "detection": 3}, 2, binding=False,
                   with_mutants=False) == "SPENT_ROOT"


def test_binding_mode_refuses_test_parameters_a_dirty_tree_and_another_directory(tmp_path, monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("binding mode reached the generator in a test")
    monkeypatch.setattr(H, "run_statements", boom)
    assert code_of(H.run, "binding", n_trials=5, git=CLEAN) == "TRIAL_COUNT"
    assert code_of(H.run, "binding", git=DIRTY) == "DIRTY_TREE"
    assert code_of(H.run, "binding", out_dir=tmp_path, git=CLEAN) == "BINDING_PARAMETERS"
    assert code_of(H.freeze, "binding", git=DIRTY) == "DIRTY_TREE"
    assert code_of(H.freeze, "binding", n_trials=5, git=CLEAN) == "BINDING_PARAMETERS"
    assert code_of(H.freeze, "binding", label="x", git=CLEAN) == "BINDING_PARAMETERS"
    assert code_of(H.freeze, "binding", out_dir=tmp_path, git=CLEAN) == "BINDING_PARAMETERS"
    assert code_of(H.run, "rehearsal", out_dir=tmp_path, git=DIRTY) == "DIRTY_TREE"
    assert code_of(H.run, "rehearsal", out_dir=tmp_path, git=CLEAN) == "NO_FREEZE_RECORD"
    for argv in (["--binding", "--test-trials", "5"], ["--binding", "--label", "x"], ["--binding", "--rehearsal"],
                 ["--binding", "--out-dir", str(tmp_path)], ["--freeze", "--test-trials", "5"], []):
        assert H.main(argv) == 2
    assert "REFUSED" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


# ===================================================================================== scratch runs (throwaway roots)

def _scratch(out: Path, n: int = 3):
    H.freeze("rehearsal", out_dir=out, git=CLEAN, label=H.TEST_LABEL, n_trials=n)
    return H.run("rehearsal", out_dir=out, git=CLEAN, n_trials=n)


@pytest.fixture(scope="module")
def scratch(tmp_path_factory):
    base = tmp_path_factory.mktemp("m2_4_harness")
    a, b = base / "a" / "run", base / "b" / "run"
    return a, _scratch(a), b, _scratch(b)


def test_same_root_gives_the_same_result_and_the_record_is_complete(scratch):
    a, ra, b, rb = scratch
    assert _core(ra["statements"]) == _core(rb["statements"])                       # determinism
    assert ra["roots"] == rb["roots"] and ra["manifest_sha256"] == rb["manifest_sha256"]
    ca = json.loads((a / "calibration_run_001.json").read_text(encoding="utf-8"))
    cb = json.loads((b / "calibration_run_001.json").read_text(encoding="utf-8"))
    assert _core(ca["statements"]) == _core(cb["statements"])
    assert (a / "held_out_manifest.txt").read_bytes() == (b / "held_out_manifest.txt").read_bytes()
    assert [s["statement"] for s in ra["statements"]] == list(H.STATEMENTS)       # pre-registered order
    assert ra["evidence"] is False and ra["mode"] == "rehearsal" and ra["pre_registered_size"] is False
    assert all(s["n_trials"] == 3 and s["records_without_nu_1000"] == 0 and not s["measurement_errors"]
               for s in ra["statements"])
    assert all(s["decision_cross_check_disagreements"] == 0 for s in ra["statements"][1:])
    assert len((a / "held_out_manifest.txt").read_text().splitlines()) == 5 * 3    # one line per capture
    fr = json.loads((a / "freeze_record.json").read_text(encoding="utf-8"))
    assert fr["freeze_commit"] == COMMIT and set(fr["source_sha256_lf"]) == set(H.SOURCES)
    assert fr["source_sha256_lf"] == H.source_hashes() and fr["configuration"]["version"] == "8.0.0"
    assert fr["runnable_table"]["AC-RS-7"]["class"] == "not runnable" and len(fr["runnable_table"]) == 14
    assert fr["design"]["quadrature_agrees"] and fr["declared_nu_per_detection_fixture"] == 1000.0
    held = fr["roots"]["held_out"]
    assert held["labels"]["detection"] == f"{H.TEST_LABEL} held-out-analogue detection {COMMIT}"
    assert held["roots"]["detection"] == H.root(held["labels"]["detection"]) == ra["roots"]["detection"]
    assert not set(ra["roots"].values()) & (H.RESERVED_ROOTS | H.SPENT_ROOTS)
    # outcomes: a partly runnable criterion is never PASS; the unevaluated ones stay UNEVALUATED
    assert ra["outcomes"]["AC-RS-8"] in ("UNEVALUATED (partial)", "FAIL")
    assert ra["outcomes"]["AC-RS-7"] == "UNEVALUATED" and ra["outcomes"]["AC-RS-10"] == "UNEVALUATED"


def test_second_run_overwrite_spent_root_and_source_mismatch_are_refused(scratch, monkeypatch):
    a, ra, _, _ = scratch
    before = {p.name: p.read_bytes() for p in a.iterdir()}
    assert code_of(H.run, "rehearsal", out_dir=a, git=CLEAN, n_trials=3) == "SECOND_RUN"
    assert code_of(H.freeze, "rehearsal", out_dir=a, git=CLEAN, label=H.TEST_LABEL, n_trials=3) in (
        "ALREADY_WRITTEN", "SPENT_ROOT")
    # the roots of run a are now recorded as spent: a sibling directory cannot use them again
    sib = a.parent / "again"
    assert code_of(H.freeze, "rehearsal", out_dir=sib, git=CLEAN, label=H.TEST_LABEL, n_trials=3) == "SPENT_ROOT"
    assert {p.name: p.read_bytes() for p in a.iterdir()} == before                  # nothing was overwritten
    # source mismatch: a freeze record whose hash of one source differs
    c = a.parent.parent / "c" / "run"
    H.freeze("rehearsal", out_dir=c, git=CLEAN, label=H.TEST_LABEL + " mismatch", n_trials=3)
    rec = json.loads((c / "freeze_record.json").read_text(encoding="utf-8"))
    rec["source_sha256_lf"]["src/dsp_lab/analysis/resampling.py"] = "0" * 64
    (c / "freeze_record.json").write_text(json.dumps(rec), encoding="utf-8")
    monkeypatch.setattr(H, "run_statements", lambda *a_, **k: pytest.fail("ran despite a source mismatch"))
    assert code_of(H.run, "rehearsal", out_dir=c, git=CLEAN, n_trials=3) == "FREEZE_MISMATCH"
    assert code_of(H.run, "rehearsal", out_dir=c, git=CLEAN, n_trials=4) == "FREEZE_MISMATCH"
    rec["mode"] = "binding"
    (c / "freeze_record.json").write_text(json.dumps(rec), encoding="utf-8")
    assert code_of(H.run, "rehearsal", out_dir=c, git=CLEAN, n_trials=3) == "FREEZE_MISMATCH"
    assert not (c / "held_out_started.json").exists()


def test_an_interrupted_held_out_phase_cannot_be_repeated(tmp_path, monkeypatch):
    out = tmp_path / "d" / "run"
    H.freeze("rehearsal", out_dir=out, git=CLEAN, label=H.TEST_LABEL + " interrupted", n_trials=2)
    real, calls = H.run_statements, []

    def flaky(roots, n, **k):
        calls.append(1)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(roots, n, **k)
    monkeypatch.setattr(H, "run_statements", flaky)
    with pytest.raises(KeyboardInterrupt):
        H.run("rehearsal", out_dir=out, git=CLEAN, n_trials=2)
    assert (out / "held_out_started.json").exists() and not (out / "held_out_result.json").exists()
    monkeypatch.setattr(H, "run_statements", real)
    assert code_of(H.run, "rehearsal", out_dir=out, git=CLEAN, n_trials=2) == "SECOND_RUN"


def test_statement_level_determinism_on_the_documented_test_root():
    roots = {"line-coverage": H.root(H.TEST_LABEL), "detection": H.root(H.TEST_LABEL + " detection")}
    one = H.run_statements(roots, 3, binding=False, with_mutants=True)
    two = H.run_statements(roots, 3, binding=False, with_mutants=True)
    assert _core(one) == _core(two) and all("mutant_count" in s for s in one)
    other = H.run_statements({"line-coverage": roots["detection"], "detection": roots["line-coverage"]}, 3,
                             binding=False, with_mutants=False)
    assert [s["arrays_sha256_chain"] for s in other] != [s["arrays_sha256_chain"] for s in one]


# ===================================================================================== decisions and hashes

def test_judge_and_criterion_outcome_never_turn_missing_or_partial_evidence_into_pass():
    d = H.design()
    base = {"statement": "line-coverage", "n_trials": 2000, "records_without_nu_1000": 0, "measurement_errors": {}}
    assert H.judge(dict(base, count=1874), d)["verdict"] == "PASS"
    assert H.judge(dict(base, count=1924), d)["verdict"] == "PASS"
    assert H.judge(dict(base, count=1873), d)["verdict"] == "FAIL"
    assert H.judge(dict(base, count=1925), d)["verdict"] == "FAIL"
    assert H.judge(dict(base, count=1900, records_without_nu_1000=1), d)["verdict"] == "ERROR"
    assert H.judge(dict(base, count=1900, measurement_errors={"X": 1}), d)["verdict"] == "ERROR"
    det = dict(base, statement="detection-9dB", count=d["detection-9dB"]["band"][0])
    assert H.judge(det, d)["verdict"] == "PASS"
    assert H.judge(dict(det, decision_cross_check_disagreements=1), d)["verdict"] == "ERROR"
    assert H.judge(dict(base, count=1900, mutant_count=1600), d)["mutant_exposed"] is True
    ok = [{"statement": s, "verdict": "PASS"} for s in H.STATEMENTS]
    assert H.criterion_outcome(ok)["AC-RS-8"] == "UNEVALUATED (partial)"
    assert H.criterion_outcome(ok[:4] + [{"statement": "x", "verdict": "FAIL"}])["AC-RS-8"] == "FAIL"
    assert H.criterion_outcome(ok[:4] + [{"statement": "x", "verdict": "ERROR"}])["AC-RS-8"] == "ERROR"
    assert all(v[0] != "runnable" for k, v in H.RUNNABLE.items() if k in ("AC-RS-7", "AC-RS-8", "AC-RS-10"))


def test_the_committed_rehearsal_cannot_be_repeated_and_its_record_is_consistent():
    d = REPO / "results" / "m2.4" / "rehearsal"
    if not (d / "held_out_result.json").is_file():
        pytest.skip("the rehearsal result is not in this checkout")
    res = json.loads((d / "held_out_result.json").read_text(encoding="utf-8"))
    fr = json.loads((d / "freeze_record.json").read_text(encoding="utf-8"))
    assert res["evidence"] is False and res["mode"] == "rehearsal" and res["n_trials"] == 2000
    assert fr["freeze_commit"] == res["freeze_commit"] == REHEARSAL_COMMIT
    assert set(res["roots"].values()) | set(fr["roots"]["calibration"]["roots"].values()) == REHEARSAL_ROOTS
    assert [s["statement"] for s in res["statements"]] == list(H.STATEMENTS)
    for s in res["statements"]:                                  # the recorded verdict follows from the count
        lo, hi = s["band"]
        assert s["band"] == fr["design"][s["statement"]]["band"] and s["n_trials"] == 2000
        assert s["verdict"] == ("PASS" if lo <= s["count"] <= hi else "FAIL")
    assert res["outcomes"]["AC-RS-8"] != "PASS" and res["outcomes"]["AC-RS-7"] == "UNEVALUATED"
    assert code_of(H.run, "rehearsal", git=CLEAN) in ("SECOND_RUN", "FREEZE_MISMATCH")


def test_source_hashes_do_not_depend_on_line_endings(tmp_path):
    lf, crlf = tmp_path / "lf.txt", tmp_path / "crlf.txt"
    lf.write_bytes(b"a\nb\n")
    crlf.write_bytes(b"a\r\nb\r\n")
    assert H.lf_sha256(lf) == H.lf_sha256(crlf)
    assert all((REPO / s).is_file() for s in H.SOURCES)
