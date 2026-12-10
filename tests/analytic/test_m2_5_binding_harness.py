"""Safety and determinism of scripts/m2_5/binding_evaluation.py (pre-registration Revision 4, round-9 rules).

No reserved root is ever used to draw a number here: every binding-mode test ends in a refusal, and the population
generator is replaced by a function that fails the test if it is reached. Runs use the label root
"DSP-LAB M2.5 binding harness tests (throwaway, never evidence)" with tiny --reduced-n, in a temporary directory.
Hashes of text files are taken after replacing CRLF with LF.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path

import pytest

from dsp_lab import config
from dsp_lab.analysis import nonlinear_lines as NL

REPO = Path(__file__).resolve().parents[2]
TEST_LABEL = "DSP-LAB M2.5 binding harness tests (throwaway, never evidence)"


def _load():
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation", REPO / "scripts/m2_5/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load()


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    """Result directories in a temporary folder, a clean tree, a passing gate, and a generator that must not run."""
    monkeypatch.setattr(H, "RESULTS_DIR", tmp_path / "m2.5")
    monkeypatch.setattr(H, "BINDING_DIR", tmp_path / "m2.5" / "binding")
    monkeypatch.setattr(H, "REHEARSAL_DIR", tmp_path / "m2.5" / "rehearsal")
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, False))
    monkeypatch.setattr(H, "deterministic_gate", lambda: {f"LAB-NL-00{i}": "PASS" for i in range(1, 7)})
    return tmp_path


def _forbid_generation(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("a population was generated in a test that must end in a refusal")
    monkeypatch.setattr(H, "run_family", boom)


def _refused(argv, capsys, text):
    assert H.main(argv) == 2
    err = capsys.readouterr().err
    assert "REFUSED" in err and text in err, err


def _rehearse(out, crit="A4", n="3", extra=()):
    return H.main(["--criterion", crit, "--rehearsal", "--root", str(H.TEST_ROOT), "--reduced-n", n, "--out-dir",
                   str(out), *extra])


def test_roots_labels_and_regions_are_the_preregistered_ones():
    assert H.label_root(TEST_LABEL) == H.TEST_ROOT == 4075218614699075053
    assert H.label_root(H.REHEARSAL_LABEL) == 5349649809043244092
    H.check_roots()
    values = list(H.RESERVED.values())
    assert len(set(values)) == 12 and not set(values) & H.SPENT_ROOTS
    assert H.label_root(H.REHEARSAL_LABEL) not in H.SPENT_ROOTS | set(values)
    text = (REPO / "docs/M2_5_PREREGISTRATION.md").read_text(encoding="utf-8")
    for r in values + [H.TEST_ROOT, H.label_root(H.REHEARSAL_LABEL)]:
        assert str(r) in text                                   # section 5 and Revision 4 R4-8 list every root
    H.check_preregistered_regions()                             # recomputed Clopper-Pearson regions = Revision 2
    assert H.regions(2000)["A3a"] == (1870, 1928) and H.regions(2000)["A4c"][0.5] == (944, 1056)


def test_family_counts_and_order_are_the_preregistered_ones():
    a3, a4 = H.families("A3"), H.families("A4")
    assert [f["part"] for f in a3] == ["A3ab"] * 18 + ["A3c"] * 6
    assert [f["part"] for f in a4] == ["A4b"] * 12 + ["A4c"] * 4
    assert a3[0]["device"] == "P-a3" and a3[0]["snr"] == 10.0 and a3[1]["n_samples"] == 2 ** 16
    assert [f["pd"] for f in a4[12:]] == [0.2, 0.5, 0.8, 0.95]
    with pytest.raises(H.Refusal):
        H.families("A8")


def test_marcum_levels_and_the_adopted_threshold_rule():
    with config.use(config.load("8.0.0")):
        rec = NL.claim_threshold(0.0, 1.0, 40)
    assert rec["rule"] == "additive_union" and round(rec["sigma_factor"], 2) == 4.60
    assert round(rec["detection_limit_sigma_factor"], 2) == 5.79          # A_90 of R3-2 / R4-2
    assert round(NL.detection_limit_factor(rec["sigma_factor"], 0.5), 2) == 4.49
    # the harness solves the same equation with a different root finder
    assert H.marcum_level(rec["sigma_factor"], 0.9) == pytest.approx(rec["detection_limit_sigma_factor"], rel=1e-9)
    # exactness of the bound: with no signal the claim probability per line is alpha_capture / M
    assert math.exp(-rec["sigma_factor"] ** 2 / 2) == pytest.approx(1e-3 / 40, rel=1e-12)
    for bad in ((0.0, 0.5), (4.6, 1.0), (4.6, 1e-9)):
        with pytest.raises(Exception) as e:
            NL.detection_limit_factor(*bad)
        assert getattr(e.value, "code", None) == "BAD_ARGUMENT"


def test_a_reserved_root_is_refused_without_binding(sandbox, monkeypatch, capsys):
    _forbid_generation(monkeypatch)
    for root in H.RESERVED.values():
        _refused(["--criterion", "A3", "--rehearsal", "--root", str(root), "--reduced-n", "2", "--out-dir",
                  str(sandbox)], capsys, "reserved binding root")
    assert not list(sandbox.rglob("*.json"))


def test_binding_mode_refuses_test_parameters_dirty_tree_and_missing_freeze(sandbox, monkeypatch, capsys):
    _forbid_generation(monkeypatch)
    base = ["--criterion", "A3", "--phase", "calibration", "--binding"]
    for extra in (["--reduced-n", "5"], ["--time-budget-s", "1"], ["--label", "x"], ["--root", "7"],
                  ["--out-dir", str(sandbox)]):
        _refused(base + extra, capsys, "binding mode refuses")
    _refused(["--criterion", "A3", "--binding"], capsys, "needs --phase")
    _refused(base, capsys, "no freeze record")                       # clean tree, but nothing frozen
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, True))
    _refused(base, capsys, "clean committed tree")
    _refused(["--criterion", "A8", "--phase", "held-out", "--binding"], capsys, "not runnable")
    _refused(["--criterion", "A3", "--binding", "--rehearsal"], capsys, "exactly one")
    assert not list(sandbox.rglob("*.json"))


def test_freeze_record_is_written_once_and_a_changed_file_or_spent_root_is_refused(sandbox, monkeypatch, capsys):
    _forbid_generation(monkeypatch)
    assert H.main(["--freeze"]) == 0
    path = H.BINDING_DIR / H.FREEZE_NAME
    rec = json.loads(path.read_text(encoding="utf-8"))
    doc = (REPO / "docs/M2_5_PREREGISTRATION.md").read_bytes().replace(b"\r\n", b"\n")
    assert rec["files_sha256_lf"]["docs/M2_5_PREREGISTRATION.md"] == hashlib.sha256(doc).hexdigest()
    assert set(rec["files_sha256_lf"]) == set(H.FROZEN_FILES) and rec["root_used"] is False
    assert rec["reserved_roots_to_be_used"] == {"A3 calibration": 1237220207295204858,
                                                "A3 held-out": 1371141928125753100,
                                                "A4 calibration": 3639307289535041094,
                                                "A4 held-out": 3908729496994581303}
    _refused(["--freeze"], capsys, "written once")
    H.verify_freeze(H.BINDING_DIR)
    base = ["--criterion", "A4", "--phase", "held-out", "--binding"]
    _refused(base, capsys, "calibration result of the same criterion first")
    # a root that a record reports as used is spent, in binding mode too
    cal = H.BINDING_DIR / "elsewhere.json"
    cal.write_text(json.dumps({"root": H.RESERVED[("A4", "calibration")], "root_used": True}), encoding="utf-8")
    _refused(["--criterion", "A4", "--phase", "calibration", "--binding"], capsys, "recorded as spent")
    cal.unlink()
    # an existing result file is never overwritten
    (H.BINDING_DIR / "A4_calibration.json").write_text("{}", encoding="utf-8")
    _refused(["--criterion", "A4", "--phase", "calibration", "--binding"], capsys, "written once")
    # a frozen file that changed stops the run
    monkeypatch.setattr(H, "file_hashes", lambda: {f: "0" * 64 for f in H.FROZEN_FILES})
    _refused(["--criterion", "A3", "--phase", "calibration", "--binding"], capsys, "frozen hashes do not match")
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, True))
    _refused(["--freeze"], capsys, "clean committed tree")


def test_rehearsal_is_deterministic_written_once_and_then_its_root_is_spent(sandbox, capsys):
    a, b = sandbox / "a", sandbox / "b"
    assert _rehearse(a) in (0, 1) and _rehearse(b) in (0, 1)     # tiny n: the verdict itself means nothing
    ra = json.loads((a / f"A4_rehearsal_{H.TEST_ROOT}.json").read_text(encoding="utf-8"))
    rb = json.loads((b / f"A4_rehearsal_{H.TEST_ROOT}.json").read_text(encoding="utf-8"))
    for r in (ra, rb):
        r.pop("timing")
    assert ra == rb
    assert ra["root_used"] is True and ra["reduced"] is True and ra["evidence"].startswith("none")
    assert "A8 gate unevaluated" in ra["qualifier"] and ra["mode"] == "rehearsal"
    assert len(ra["families"]) == 16 and all(f["trials_done"] == 3 and not f["errors"] for f in ra["families"])
    assert set(ra["parts"]) == {"A4(b) coverage", "A4(c) detection"}
    text = json.dumps(ra).lower()
    assert "defect" not in text
    _refused(["--criterion", "A4", "--rehearsal", "--root", str(H.TEST_ROOT), "--reduced-n", "3", "--out-dir",
              str(a)], capsys, "written once")
    # the test root is refused outside the tests' explicit form; any other spent root always
    _refused(["--criterion", "A4", "--rehearsal", "--root", str(H.TEST_ROOT)], capsys, "harness tests only")
    _refused(["--criterion", "A4", "--rehearsal", "--root", "20261202", "--reduced-n", "2", "--out-dir",
              str(a)], capsys, "recorded as spent")
    # a record under the results directory makes its root spent
    H.RESULTS_DIR.mkdir(parents=True)
    (H.RESULTS_DIR / "x.json").write_text(json.dumps({"root": 123456789, "root_used": True}), encoding="utf-8")
    _refused(["--criterion", "A4", "--rehearsal", "--root", "123456789", "--reduced-n", "2", "--out-dir",
              str(a)], capsys, "recorded as spent")


def test_a3_rehearsal_runs_every_family_and_a_failed_gate_stops_before_any_population(sandbox, monkeypatch, capsys):
    monkeypatch.setattr(H, "PLANS", {2 ** 10: 37, 2 ** 11: 101})         # short records: the rules, not the sizes
    monkeypatch.setattr(H, "A3_DEVICES", {k: (v[0], min(v[1], 5), v[2]) for k, v in H.A3_DEVICES.items()})
    assert _rehearse(sandbox / "a3", "A3", "4") in (0, 1)
    r = json.loads((sandbox / "a3" / f"A3_rehearsal_{H.TEST_ROOT}.json").read_text(encoding="utf-8"))
    assert len(r["families"]) == 24 and all(f["complete"] and not f["errors"] for f in r["families"])
    assert set(r["parts"]) == {"A3(a) coverage", "A3(b) bias", "A3(c) null validity"}
    assert all(f["truth"] == 0.0 for f in r["families"][18:]) and all(f["truth"] > 0 for f in r["families"][:18])
    # time budget: families that did not complete have no verdict and the outcome is not a pass; exit code 4
    # (incomplete evaluation: reviewer C10, round 16; until then 1)
    assert _rehearse(sandbox / "budget", "A4", "3", ("--time-budget-s", "0")) == 4
    rb = json.loads((sandbox / "budget" / f"A4_rehearsal_{H.TEST_ROOT}.json").read_text(encoding="utf-8"))
    assert rb["outcome"] == "INCOMPLETE" and all(f["pass"] is None for f in rb["families"])
    # a deterministic failure stops before any draw; the root is not spent
    monkeypatch.setattr(H, "deterministic_gate", lambda: {"LAB-NL-001": "FAIL"})
    _forbid_generation(monkeypatch)
    assert _rehearse(sandbox / "gate") == 1
    rg = json.loads((sandbox / "gate" / f"A4_rehearsal_{H.TEST_ROOT}.json").read_text(encoding="utf-8"))
    assert rg["outcome"] == "STOPPED" and rg["root_used"] is False


def test_evaluation_rules_on_both_sides_of_each_boundary():
    def fam(part, **kw):
        return {"part": part, "complete": True, **kw}
    # Revision 5 (R5-2): A3(b) is judged on t_cross; the same-capture t of R4-5 is reported and not judged
    fams = [fam("A3ab", covered=1870, t_cross=3.2, t=-9.0), fam("A3ab", covered=1928, t_cross=-3.2),
            fam("A3c", valid=124)]
    assert H.evaluate("A3", fams, 2000)["outcome"] == "PASS"
    for bad in (fam("A3ab", covered=1869, t_cross=0.0), fam("A3ab", covered=1929, t_cross=0.0),
                fam("A3ab", covered=1900, t_cross=3.21), fam("A3ab", covered=1900, t_cross=None),
                fam("A3ab", covered=1900, t=0.0), fam("A3c", valid=125)):
        assert H.evaluate("A3", [bad], 2000)["outcome"] == "FAIL"
    ok = [fam("A4b", covered=1871), fam("A4b", covered=1927), fam("A4c", claimed=356, theoretical_pd=0.2),
          fam("A4c", claimed=1924, theoretical_pd=0.95)]
    assert H.evaluate("A4", ok, 2000)["parts"] == {"A4(b) coverage": "PASS", "A4(c) detection": "PASS"}
    for bad in (fam("A4b", covered=1870), fam("A4b", covered=1928), fam("A4c", claimed=355, theoretical_pd=0.2),
                fam("A4c", claimed=1057, theoretical_pd=0.5)):
        assert H.evaluate("A4", [bad], 2000)["outcome"] == "FAIL"
    part = {"part": "A4b", "complete": False, "covered": 0}
    assert H.evaluate("A4", [part], 2000)["outcome"] == "INCOMPLETE"
    assert H.evaluate("A4", [part, fam("A4b", covered=0)], 2000)["outcome"] == "FAIL"
