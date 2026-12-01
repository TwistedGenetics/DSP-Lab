"""Targeted deterministic counterexamples for the model-accuracy term mutations (review document 12 section 8).

For each mutation that a targeted fixture exposes (results/m2.2/cycle3/mutation_fixtures.json, configuration 7.0.0),
the correct analyser meets the pre-registered expectation and the mutant violates it. Ground truth comes from the
device definition in scripts/m2_2/mutation_fixtures.py, never from the analyser. The mutations no fixture exposes
(ignore_amplitude, ignore_delay, ignore_M) are documented in docs/reports/M2_2_MUTATION_VALIDATION.md for a
specification decision; they are not tested here as exposed.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from dsp_lab import config
from dsp_lab.analysis import secondary as S

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("mutation_fixtures_t", REPO / "scripts" / "m2_2" / "mutation_fixtures.py")
MF = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MF)

# (mutation, fixture id, how the mutant fails on it - observed in the cycle-3 run, recorded for the reviewer)
COUNTEREXAMPLES = [
    ("disable", "dispersive 3 taps #0 5000 Hz sigma 0.0001",
     "the dispersive echo becomes ambiguous (untrusted) instead of one trusted secondary arrival"),
    ("underestimate", "dispersive 3 taps #0 5000 Hz sigma 0.0001",
     "the dispersive echo becomes ambiguous (untrusted) instead of one trusted secondary arrival"),
    ("overestimate", "dispersive #0 + echo 0.005 60 later 5000 Hz",
     "ten times the measured term masks the genuine weak echo 60 samples after the dispersive echo"),
    ("ignore_W", "beta 0.1, echo at 250", "the regularised echo is no longer detected"),
    ("sidelobes_as_arrivals", "dispersive 3 taps #0 5000 Hz sigma 0.0001",
     "the dispersive echo becomes ambiguous (untrusted) instead of one trusted secondary arrival"),
    ("suppress_genuine", "2.5 kHz weak echo at 60", "the genuine weak echo is suppressed"),
    ("promote_ambiguous", "FIR 61 taps, seed 60", "filter end taps are promoted to trusted secondary arrivals"),
]


@pytest.fixture(scope="module")
def fixtures():
    return {(m, fid): (build, truth, kind, tol) for m, fid, build, truth, kind, tol in MF.fixtures()}


@pytest.mark.slow
@pytest.mark.parametrize("mutation,fixture_id,failure", COUNTEREXAMPLES, ids=[c[0] for c in COUNTEREXAMPLES])
def test_targeted_counterexample_exposes_the_mutation(fixtures, mutation, fixture_id, failure):
    build, truth, kind, tol = fixtures[(mutation, fixture_id)]
    with config.use(config.load("7.0.0")):
        row = MF.run_one(mutation, fixture_id, build, truth, kind, tol)
    assert row["correct_meets"], f"the correct analyser must meet '{kind}' on {fixture_id}"
    assert not row["mutant_meets"], f"mutation {mutation} must fail '{kind}' on {fixture_id}: {failure}"


def test_every_mutation_has_a_stated_condition_and_the_set_is_the_section_8_set():
    assert set(MF.CONDITIONS) == set(S.MISMATCH_VARIANTS) | {"ignore_W", "ignore_M"}
    assert {c[0] for c in COUNTEREXAMPLES} == set(MF.CONDITIONS) - {"ignore_amplitude", "ignore_delay", "ignore_M"}
