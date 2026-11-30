"""``validate-lab``: run the registered lab self-validation cases."""

from __future__ import annotations

import fnmatch
from typing import Any

from dsp_lab.runner import cases as _cases  # noqa: F401  (registers the cases)
from dsp_lab.runner.framework import REGISTRY, CaseSpec, run_case


def select(patterns: list[str] | None = None) -> list[CaseSpec]:
    if not patterns:
        return list(REGISTRY)
    return [c for c in REGISTRY if any(fnmatch.fnmatchcase(c.case_id, p) for p in patterns)]


def run(patterns: list[str] | None = None) -> list[dict[str, Any]]:
    return [run_case(c) for c in select(patterns)]


def catalogue() -> list[dict[str, Any]]:
    return [{"test_id": c.case_id, "title": c.title, "area": c.area, "kind": c.kind,
             "dsp_ids": list(c.dsp_ids), "provenance": c.provenance, "mandatory": c.mandatory} for c in REGISTRY]
