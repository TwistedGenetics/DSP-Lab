"""Shared product validation manifest, candidate schema tg.product-validation/0 (round 17 direction s14, R4-INT).

Stable ID INT-PVM-R17-01. Deterministic. Reference: JSON Schema draft 2020-12 (pinned jsonschema). PASS iff the
schema is a valid schema, the Twisted Tracker example validates, and each of four planted defects is rejected: a
decision without its state (the four-way separation), a mutable reference collection, an undefined profile P5 and a
non-hex evidence hash.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
jsonschema = pytest.importorskip("jsonschema", reason="jsonschema is a pinned dev dependency")


def test_int_pvm_r17_01_example_validates_and_planted_defects_are_rejected():
    schema = json.loads((REPO / "schemas/candidates/product-validation-manifest-0.schema.json").read_text("utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    v = jsonschema.Draft202012Validator(schema)
    example = json.loads((REPO / "docs/integration/examples/twisted_tracker_tb3_example.json").read_text("utf-8"))
    assert not list(v.iter_errors(example))
    defects = []
    m = copy.deepcopy(example); del m["decisions"]["release_approval"]["state"]; defects.append(m)
    m = copy.deepcopy(example); m["regression"]["reference_collections"][0]["immutable"] = False; defects.append(m)
    m = copy.deepcopy(example); m["engines"][0]["profile"] = "P5"; defects.append(m)
    m = copy.deepcopy(example); m["evidence"][0]["sha256"] = "Z" * 64; defects.append(m)
    assert all(list(v.iter_errors(d)) for d in defects)
