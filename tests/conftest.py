"""Shared fixtures. Tests never edit expected values to match outputs: every
expected value comes from dsp_lab.reference (closed form / direct summation)
or from construction."""

from __future__ import annotations

import json
from pathlib import Path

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
