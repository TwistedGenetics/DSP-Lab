"""E-T2 deviation D-1 remediation (docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md; round 16 CP2 reviewer direction R-D1).

Stable IDs M24-ET2D1-nn. Deterministic: no test draws a number from a registered, reserved or retired root; the
mutant tests prove that the drawing step is refused before `SeedSequence` is built. References: the harness's root
rule (SHA-256 of the label), the committed superseded freeze record, the frozen texts. Tolerance: none (exact).
PASS iff every assertion holds.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import os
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
OLD_ROOTS = {1: 583969405450107196, 2: 1733417345344713010}
NEW_ROOTS = {1: 909210084152639390, 2: 6826032830462266669}
SUPERSEDED_SHA256 = "49b52d08d827dc98ff214cd85eee472352433c41aa421795a1d6be63f4f367d6"
D1_FREEZE_SHA256 = "c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5"   # superseded by F-R16-8 option B
D1_RECORD_SOURCES = 14                                     # the D-1 record's manifest: harness SOURCES + the script
F_R16_8_FILES = {"src/dsp_lab/__init__.py", "src/dsp_lab/analysis/__init__.py", "src/dsp_lab/reference/__init__.py",
                 "src/dsp_lab/signals/__init__.py", "src/dsp_lab/analysis/validation.py", "src/dsp_lab/config.py",
                 "src/dsp_lab/errors.py"}                  # named by the round 17 direction s2
CONFIG_READ_AT_LOAD = {"src/dsp_lab/configs/index.json", "src/dsp_lab/configs/approvals.json"}  # found by the audit
P2_REVISION_SHA256 = "afe65c2a5f291160db8049cb3a3cd340c9417fd9b3366d15e7f7fb290133a9ff"
DEV_UNIT_TEST_ROOT = 7837581508907984706     # M2.4 development unit tests: drawn by design, never evidence


def test_m24_et2d1_01_replacement_roots_follow_the_documented_procedure():
    """M24-ET2D1-01. Quantity: roots. PASS iff each replacement root is the harness root of its committed label, the
    labels and roots are those of the D-1 revision s4, and no replacement root is spent, reserved, retired or the
    test root."""
    assert P.STAGE_ROOTS == NEW_ROOTS
    assert {s: P.H.root(lb) for s, lb in P.STAGE_LABELS.items()} == NEW_ROOTS
    assert {s: P.H.root(lb) for s, lb in P.RETIRED_LABELS.items()} == OLD_ROOTS
    assert P.RETIRED_ROOTS == frozenset(OLD_ROOTS.values())
    text = (REPO / P.REVISION_D1).read_text(encoding="utf-8")
    for s in (1, 2):
        assert str(NEW_ROOTS[s]) in text and str(OLD_ROOTS[s]) in text
    new = set(NEW_ROOTS.values())
    assert not new & (P.H.SPENT_ROOTS | P.H.RESERVED_ROOTS | P.RETIRED_ROOTS | {P.TEST_ROOT})


def test_m24_et2d1_02_retired_roots_are_refused_in_every_mode(tmp_path):
    """M24-ET2D1-02. Quantity: refusal code. PASS iff a rehearsal on a retired label is refused before any stream,
    and the drawing guard refuses a retired root even in the registered run mode."""
    for lb in P.RETIRED_LABELS.values():
        with pytest.raises(P.H.Refusal) as e:
            P.run(mode="rehearsal", label=lb, n1=2, n2=2, out_dir=tmp_path / "x", git=CLEAN)
        assert e.value.code == "RETIRED_ROOT"
    for r in OLD_ROOTS.values():
        for mode in ("run", "rehearsal"):
            with pytest.raises(P.H.Refusal) as e:
                P.assert_drawable(r, mode)
            assert e.value.code == "RETIRED_ROOT"


def _d1_mutant_run(tmp_path, monkeypatch):
    """The D-1 situation: owner check bypassed, a valid freeze record in a temporary results directory, so the
    registered run reaches its drawing step inside pytest. Refuses to start unless the suite guard is active, so even
    a mutated conftest cannot let these tests draw a registered stream."""
    conftest = importlib.import_module("conftest")
    if np.random.SeedSequence is not conftest._GuardedSeedSequence or conftest._refuse_protected is None:
        pytest.fail("the test-suite stream guard is not active; the mutant run is not started")
    with pytest.raises(AssertionError):
        conftest._refuse_protected(NEW_ROOTS[1])
    monkeypatch.setattr(P, "OUT_DIR", tmp_path / "e_t2_d1")
    monkeypatch.setattr(P, "check_authorisation", lambda ref, repo=REPO: None)
    P.freeze(out_dir=tmp_path / "e_t2_d1", git=CLEAN)
    families: list = []

    def evaluated(*a, **k):
        families.append(1)
        raise AssertionError("a family was evaluated")

    monkeypatch.setattr(P, "run_family", evaluated)
    return families


def test_m24_et2d1_03_a_mutant_run_stops_before_the_registered_stream(tmp_path, monkeypatch):
    """M24-ET2D1-03. Quantity: refusal code, calls. With the owner check bypassed and a matching freeze record (the
    D-1 mutant): PASS iff the registered run is refused with PROTECTED_STREAM at its drawing step, no stream is built
    and no family is evaluated."""
    families = _d1_mutant_run(tmp_path, monkeypatch)
    built: list = []
    real_streams = P.H.streams
    monkeypatch.setattr(P.H, "streams", lambda *a, **k: built.append(a[0]) or real_streams(*a, **k))
    with pytest.raises(P.H.Refusal) as e:
        P.run(mode="run", authorisation="OWNER-099", git=CLEAN)
    assert e.value.code == "PROTECTED_STREAM"
    assert built == [] and families == []


def test_m24_et2d1_04_the_suite_guard_stops_a_mutant_that_removes_the_script_guard(tmp_path, monkeypatch):
    """M24-ET2D1-04. Quantity: exception type, calls. As 03, with the script's own drawing guard also removed:
    PASS iff the test-suite guard (tests/conftest.py) refuses the registered root when SeedSequence is built, and no
    family is evaluated."""
    families = _d1_mutant_run(tmp_path, monkeypatch)
    monkeypatch.setattr(P, "assert_drawable", lambda root, mode: None)
    with pytest.raises(AssertionError) as e:
        P.run(mode="run", authorisation="OWNER-099", git=CLEAN)
    assert type(e.value).__name__ == "ProtectedStreamError" and str(NEW_ROOTS[1]) in str(e.value)
    assert families == []


def test_m24_et2d1_05_authorisation_names_the_verified_freeze_record():
    """M24-ET2D1-05. Quantity: refusal code. PASS iff OWNER-031 (P5a: conditional on the reviewer's verification)
    and the earlier decisions do not authorise the run, because none names the freeze record's SHA-256."""
    for ref in ("OWNER-031", "OWNER-030"):
        with pytest.raises(P.H.Refusal) as e:
            P.check_authorisation(ref)
        assert e.value.code == "NOT_AUTHORISED"


def test_m24_et2d1_06_superseded_record_kept_and_design_unchanged():
    """M24-ET2D1-06. Quantity: SHA-256 (CRLF -> LF). PASS iff both superseded freeze records are unchanged (the round-13
    one with the old roots; the D-1 one, c530bc23..., with the replacement roots, superseded by F-R16-8 option B);
    the registration's sections 1-12, the P2 revision's sections 1-9 and the D-1 sections 1-6 keep their frozen hashes
    in all three records (the statistical design is unchanged); and the current freeze record records the replacement
    roots, the retired ones, both superseded records' hashes and the current frozen hashes."""
    old = P.SUPERSEDED_FREEZE
    assert P.H.lf_sha256(old) == SUPERSEDED_SHA256      # CRLF -> LF: a Windows checkout converts line endings
    rec_old = json.loads(old.read_text(encoding="utf-8"))
    assert rec_old["stage_roots"] == {str(k): v for k, v in OLD_ROOTS.items()}
    assert rec_old["revision_p2_sections_1_9_sha256_lf"] == P2_REVISION_SHA256 == P.revision_sha256()
    assert P.registration_sha256() == P.REGISTRATION_SHA256 == rec_old["registration_sections_1_12_sha256_lf"]
    d1 = P.SUPERSEDED_D1_FREEZE
    assert P.H.lf_sha256(d1) == D1_FREEZE_SHA256 and d1 != P.OUT_DIR / P.FREEZE_FILE
    rec_d1 = json.loads(d1.read_text(encoding="utf-8"))
    assert rec_d1["stage_roots"] == {str(k): v for k, v in NEW_ROOTS.items()}
    assert len(rec_d1["sources_sha256_lf"]) == D1_RECORD_SOURCES
    new = P.OUT_DIR / P.FREEZE_FILE
    assert new.exists(), "the F-R16-8 freeze record is committed with the option B re-freeze"
    rec = json.loads(new.read_text(encoding="utf-8"))
    assert rec["stage_roots"] == {str(k): v for k, v in NEW_ROOTS.items()}
    assert rec["retired_roots"] == sorted(OLD_ROOTS.values())
    assert [(x["freeze_record"], x["sha256_lf"]) for x in rec["supersedes"]] == [
        ("results/m2.4/e_t2/freeze_record.json", SUPERSEDED_SHA256),
        ("results/m2.4/e_t2_d1/freeze_record.json", D1_FREEZE_SHA256)]
    for k in ("registration_sections_1_12_sha256_lf", "revision_p2_sections_1_9_sha256_lf"):
        assert rec[k] == rec_d1[k] == rec_old[k]
    assert rec["revision_d1_sections_1_6_sha256_lf"] == rec_d1["revision_d1_sections_1_6_sha256_lf"] == \
        P.revision_d1_sha256()
    assert rec["revision_p2_sections_1_9_sha256_lf"] == P2_REVISION_SHA256
    # F-V1-1 option B (V1.0 RC1 final direction s2): E-T2 runs only from the dedicated checkout pinned at 569b620,
    # where every frozen hash is checked byte-exact (ET2-ISO-01; the script itself). This development tree must equal
    # the record in everything except the package version line of src/dsp_lab/__init__.py (ET2-ISO-03).
    here = P.frozen_hashes()
    assert {k: rec[k] for k in here if k != "sources_sha256_lf"} == {k: v for k, v in here.items()
                                                                     if k != "sources_sha256_lf"}
    differing = {f for f, h in rec["sources_sha256_lf"].items() if here["sources_sha256_lf"].get(f) != h}
    assert differing <= {"src/dsp_lab/__init__.py"} and set(here["sources_sha256_lf"]) == set(rec["sources_sha256_lf"])
    for f in differing:
        I = _isolation_module()
        assert I.lf_sha256(I.version_normalised((REPO / f).read_bytes())) == rec["sources_sha256_lf"][f]
    # F-R16-8 option B adds files and changes only the script's hash among those already frozen
    assert set(rec_d1["sources_sha256_lf"]) < set(rec["sources_sha256_lf"])
    assert {f for f, h in rec_d1["sources_sha256_lf"].items() if rec["sources_sha256_lf"][f] != h} == \
        {"scripts/m2_4/e_t2_p2.py"}
    assert set(rec["sources_sha256_lf"]) - set(rec_d1["sources_sha256_lf"]) == F_R16_8_FILES | CONFIG_READ_AT_LOAD


def test_m24_et2d1_07_suite_guard_covers_the_scripts_and_refuses_protected_seeds():
    """M24-ET2D1-07. Quantity: set inclusion, exception type. PASS iff the test-suite list covers the E-T2 stage and
    retired roots and every harness-reserved root except the development unit-test root; the protection variable is
    set for child processes; SeedSequence and default_rng refuse a protected root; an unprotected root still builds
    and spawns normally."""
    conftest = sys.modules.get("conftest") or importlib.import_module("conftest")
    guarded = conftest.PROTECTED_EXPERIMENT_ROOTS
    assert set(P.STAGE_ROOTS.values()) | P.RETIRED_ROOTS <= guarded
    assert set(P.H.RESERVED_ROOTS) - {DEV_UNIT_TEST_ROOT} <= guarded
    assert P.TEST_ROOT not in guarded and os.environ.get(P.PROTECT_ENV) == "1"
    # never try a protected root unless the guard is installed (a mutated conftest must not build one)
    assert np.random.SeedSequence is conftest._GuardedSeedSequence
    assert np.random.default_rng is conftest._guarded_default_rng
    for r in (NEW_ROOTS[1], OLD_ROOTS[1], 5275324496601373807):
        with pytest.raises(AssertionError):
            np.random.SeedSequence(r)
        with pytest.raises(AssertionError):
            np.random.default_rng(r)
    kids = np.random.SeedSequence(P.TEST_ROOT).spawn(6)[2].spawn(3)
    assert len(kids) == 3 and isinstance(kids[0], conftest._RealSeedSequence)


def _audit_module():
    spec = importlib.util.spec_from_file_location("e_t2_closure_audit", REPO / "scripts/m2_4/e_t2_closure_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _isolation_module():
    spec = importlib.util.spec_from_file_location("e_t2_isolation", REPO / "scripts/m2_4/e_t2_isolation.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_m24_et2d1_08_freeze_manifest_covers_the_transitive_closure():
    """M24-ET2D1-08 (F-R16-8 option B). Quantity: sets of repository files, exact. The closure audit walks every import
    statically and records, in a child process under the outer stream guard, every repository file opened while the
    script's paths run (frozen_hashes, freeze into a temporary directory, the registered run up to its authorisation
    refusal, a two-stage rehearsal on the throwaway test label). PASS iff every audit check passes (no file outside
    the manifest except section-frozen texts, the authorisation input and the freeze records; no unresolved dynamic
    import; no guard event; the canary positive control logged once); the manifest contains the seven files named
    by the direction and the two configuration files read at load; and, as a known-defect control, the D-1 record's
    manifest leaves exactly those nine files unfrozen (the audit detects F-R16-8)."""
    A = _audit_module()
    res = A.audit()
    assert res["all_pass"], {k: v for k, v in res["checks"].items() if not v} | {"not_frozen": res["not_frozen"]}
    assert F_R16_8_FILES | CONFIG_READ_AT_LOAD <= set(P.EXTRA_SOURCES) <= set(res["frozen_sources"])
    rec_d1 = json.loads(P.SUPERSEDED_D1_FREEZE.read_text(encoding="utf-8"))
    _, missed = A.classify(res["touched_files"], set(rec_d1["sources_sha256_lf"]))
    assert set(missed) == F_R16_8_FILES | CONFIG_READ_AT_LOAD
    # CI's layout (F-R17-3): a virtual environment inside the checkout is environment, not repository content; an
    # untracked file elsewhere in the checkout is a shadowing risk and is reported
    tracked, env, other = A.split_touched(
        [".venv/lib/python3.13/site-packages/numpy/__init__.py", "src/dsp_lab/config.py", "src/dsp_lab/shadow.py"],
        {"src/dsp_lab/config.py"})
    assert (tracked, env, other) == (["src/dsp_lab/config.py"], [".venv/lib/python3.13/site-packages/numpy/__init__.py"],
                                     ["src/dsp_lab/shadow.py"])


def test_m24_et2d1_09_closure_audit_reports_posix_paths():
    """M24-ET2D1-09 (F-V1-12; D6 run 49271596935, M24-ET2D1-08 on the Windows runner). Quantity: the audit's
    repository-relative path strings. The freeze record keys are POSIX ("src/dsp_lab/config.py"); on Windows the
    audit wrote str() of a relative path ("src\\dsp_lab\\config.py"), so every touched file looked unfrozen. PASS iff
    the static closure and the runtime path normaliser return POSIX strings that are freeze-record keys, here and on
    every platform (on Windows this test runs with real Windows paths). Known-defect control: str() of the same
    relative path in Windows form is not a key."""
    import pathlib
    A = _audit_module()
    frozen = set(json.loads((REPO / "results/m2.4/e_t2_d1/freeze_record_f_r16_8.json").read_text(encoding="utf-8"))
                 ["sources_sha256_lf"])
    files = A.static_closure()["files"]
    assert files and all("\\" not in f and pathlib.PurePosixPath(f).as_posix() == f for f in files), files[:5]
    rel = A._repo_rel(str(REPO / "src" / "dsp_lab" / "config.py"), None)
    assert rel == "src/dsp_lab/config.py"
    assert rel in frozen and str(pathlib.PureWindowsPath("src", "dsp_lab", "config.py")) not in frozen
