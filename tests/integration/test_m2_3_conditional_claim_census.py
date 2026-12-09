"""Read-only review helper scripts/review/m2_3_conditional_claim_census.py (round 12): its counting rules, on one real
revision-2.1 record with and without a noise reference, on a rectangular record, and on the committed result."""
from __future__ import annotations

import importlib.util
import json
from fractions import Fraction as Fr
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import folding
from dsp_lab.runner import aliasing_entry as E

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("census", ROOT / "scripts" / "review" / "m2_3_conditional_claim_census.py")
CS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CS)
FS, N = Fr(48000), 4096


def _record(*, reference: bool, weighting: str | None = None, revision: int = 3):
    r = np.random.default_rng(20261209)
    f1, f2 = Fr(1000), Fr(30000)                    # f2 folds to 18 kHz: one intended line and one alias line
    n = np.arange(N)
    x = (np.cos(2 * np.pi * float(f1 / FS) * n) + 0.1 * np.cos(2 * np.pi * float(f2 / FS) * n)
         + 1e-4 * r.standard_normal(N))
    comps = [folding.component(f1, 1.0, "tone 1"), folding.component(f2, 0.1, "tone 2")]
    with config.use(config.load("8.0.0")):
        return E.identify(x, FS, comps, noise=1e-4 * r.standard_normal(N) if reference else None,
                          weighting=weighting, gate_revision=revision)


def test_no_reference_makes_every_line_white_noise_conditional_and_counted():
    c = CS.census_of_result(_record(reference=False))
    assert c["weighting"] == "hann" and c["lines"] == 2
    assert c["lines_with_white_noise_conditional_claim"] == 2
    assert c["white_noise_conditional_lines_counted"] == 2          # revision 2.1 still counts them (the open question)
    assert c["aggregates_containing_a_white_noise_conditional_line"] == ["identified_alias_power", "intended_power"]
    assert c["lines_listed_not_counted_by_rule_r2"] == 0


def test_reference_removes_the_white_noise_condition():
    c = CS.census_of_result(_record(reference=True))
    assert c["lines_with_white_noise_conditional_claim"] == 0
    assert c["aggregates_containing_a_white_noise_conditional_line"] == []
    assert c["counted_lines_by_aggregate"]["identified_alias_power"] == 1
    assert c["counted_lines_by_aggregate"]["intended_power"] == 1


def test_rectangular_lines_are_listed_by_rule_r2_and_not_counted():
    c = CS.census_of_result(_record(reference=True, weighting="rectangular"))
    assert c["lines_conditional_on_no_unmodelled_component"] == 2
    assert c["lines_listed_not_counted_by_rule_r2"] == 2
    assert sum(c["counted_lines_by_aggregate"].values()) == 0
    assert c["lines_with_white_noise_conditional_claim"] == 0


def test_other_revisions_are_refused():
    with pytest.raises(ValueError):
        CS.census_of_result(_record(reference=True, revision=1))


def test_mutation_dropping_the_status_test_is_detected():
    """A census that ignored the claim status would call a withheld line conditional: the rule needs both."""
    res = _record(reference=False)
    for k in CS.CLAIMS:
        res["lines"][0]["claims"][k]["status"] = "withheld"
    assert CS.census_of_result(res)["lines_with_white_noise_conditional_claim"] == 1


def test_committed_result_is_self_consistent():
    p = ROOT / "results" / "research" / "m2_3" / "conditional_claim_census_r12.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert d["summary"] == CS.summarise(d["rows"])
    assert d["summary"]["cases"] == len(d["rows"]) == 198 and d["summary"]["cases_all_pass_as_committed"]
    assert d["provenance"]["worktree_clean"] and d["summary"]["calls_whose_revision_2_1_evaluation_raised"] == 0
