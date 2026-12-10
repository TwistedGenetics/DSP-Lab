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
    """M24-ET2D1-06. Quantity: SHA-256 (CRLF -> LF). PASS iff the superseded freeze record is unchanged, with the old roots;
    the registration's sections 1-12 and the P2 revision's sections 1-9 keep their frozen hashes (the statistical
    design is unchanged); and the revised freeze record, if present, records the new roots, the retired ones, the
    superseded record's hash and the current frozen hashes."""
    old = P.SUPERSEDED_FREEZE
    assert P.H.lf_sha256(old) == SUPERSEDED_SHA256      # CRLF -> LF: a Windows checkout converts line endings
    rec_old = json.loads(old.read_text(encoding="utf-8"))
    assert rec_old["stage_roots"] == {str(k): v for k, v in OLD_ROOTS.items()}
    assert rec_old["revision_p2_sections_1_9_sha256_lf"] == P2_REVISION_SHA256 == P.revision_sha256()
    assert P.registration_sha256() == P.REGISTRATION_SHA256 == rec_old["registration_sections_1_12_sha256_lf"]
    new = P.OUT_DIR / P.FREEZE_FILE
    assert new.exists(), "the revised freeze record is committed with the D-1 remediation"
    rec = json.loads(new.read_text(encoding="utf-8"))
    assert rec["stage_roots"] == {str(k): v for k, v in NEW_ROOTS.items()}
    assert rec["retired_roots"] == sorted(OLD_ROOTS.values())
    assert rec["supersedes"]["sha256"] == SUPERSEDED_SHA256
    assert rec["revision_p2_sections_1_9_sha256_lf"] == P2_REVISION_SHA256
    assert rec["revision_d1_sections_1_6_sha256_lf"] == P.revision_d1_sha256()
    assert {k: rec[k] for k in P.frozen_hashes()} == P.frozen_hashes()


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
