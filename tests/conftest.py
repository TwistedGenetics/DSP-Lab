"""Shared fixtures. Tests never edit expected values to match outputs: every
expected value comes from dsp_lab.reference (closed form / direct summation)
or from construction."""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
SCHEMA_PATH = REPO / "schemas" / "dsp-lab-report.schema.json"


@pytest.fixture(scope="session")
def schema_validator():
    jsonschema = pytest.importorskip("jsonschema", reason="jsonschema is a pinned dev dependency")
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema)


def strict_json_load(path: Path):
    """Parse JSON rejecting NaN/Infinity literals (which json.loads would accept)."""
    def bad_constant(name):
        raise ValueError(f"non-standard JSON constant {name}")
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=bad_constant)


@pytest.fixture(scope="session")
def strict_json():
    return strict_json_load


@pytest.fixture(scope="session")
def full_validate_lab(tmp_path_factory):
    """One complete `validate-lab` run through the CLI entry point."""
    from dsp_lab.cli import main
    out = tmp_path_factory.mktemp("validate-lab")
    code = main(["validate-lab", "--out-dir", str(out)])
    report = strict_json_load(out / "validate-lab.json")
    return code, report, out


# ------------------------------------------------------------------------------------------- stream protection
# Round 16 CP2 reviewer direction R-D1 and the CLAUDE.md standing rule: no test, and no mutant of an experiment script
# under test, may draw a registered, reserved or retired experiment stream. This layer is independent of the scripts
# (docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md s5): the roots are written out here, and tests/analytic/
# test_m2_4_e_t2_d1.py checks that they cover the scripts' own lists. Changing this list is a reviewed event.
PROTECTED_EXPERIMENT_ROOTS = frozenset({
    909210084152639390, 6826032830462266669,                         # E-T2 P2 stage roots (D-1 replacement)
    583969405450107196, 1733417345344713010,                         # E-T2 round-13 roots, retired after D-1
    5275324496601373807, 4867512506078119994,                       # M2.4 binding calibration (R4-7)
    837007940343446286, 4394108686856909906, 8456843351981038264,   # M2.4 negative controls, latency, ripple
    1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
    491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
    7232007805453073452, 6276149275515170723,                       # the twelve M2.5 roots
})
PROTECT_ENV = "DSP_LAB_PROTECT_EXPERIMENT_STREAMS"


class ProtectedStreamError(AssertionError):
    """A test tried to build a random stream from a protected experiment root."""


def _refuse_protected(seed) -> None:
    try:
        values = [int(seed)] if isinstance(seed, (int, np.integer)) else \
            [int(s) for s in seed] if isinstance(seed, (list, tuple)) else []
    except (TypeError, ValueError):
        values = []
    hit = PROTECTED_EXPERIMENT_ROOTS.intersection(values)
    if hit:
        raise ProtectedStreamError(f"protected experiment root {sorted(hit)} drawn under test")


_RealSeedSequence = np.random.SeedSequence
_real_default_rng = np.random.default_rng


class _GuardedSeedSequence(_RealSeedSequence):
    def __init__(self, entropy=None, *args, **kwargs):
        _refuse_protected(entropy)
        super().__init__(entropy, *args, **kwargs)


def _guarded_default_rng(seed=None):
    _refuse_protected(seed)
    return _real_default_rng(seed)


np.random.SeedSequence = _GuardedSeedSequence     # whole session, before any test module imports a script
np.random.default_rng = _guarded_default_rng
os.environ[PROTECT_ENV] = "1"                     # child processes: the E-T2 script refuses protected roots
