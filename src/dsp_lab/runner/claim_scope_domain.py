"""Unsupported measurement conditions of the opt-in spectral claim scope (M2.3; V1.0 direction s3; limitation M23-L3).

The opt-in revision (``claim_scope``) was studied and is offered only inside the domain of the round-15 decision
package (``docs/M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md`` s4, "still open and not authorised"). Outside it nothing is
claimed. This module names those conditions with stable IDs and says, for a given call, whether each one applies:
True or False where the call's inputs decide it, NOT_DETERMINABLE where they cannot (the condition is then listed,
never treated as absent). It changes no measurement, aggregate or verdict; MG-4 (before any default switch) requires
these conditions to be studied under a reviewed plan or reported as UNSUPPORTED/ERROR.
"""
from __future__ import annotations

from typing import Any

NOT_DETERMINABLE = "NOT_DETERMINABLE"
CONTRACT_WEIGHTINGS = ("rectangular", "hann")      # the line-measurement contract's weightings (analysis.lines)
MAX_STUDIED_N = 4096

UNSUPPORTED_CONDITIONS: tuple[dict[str, Any], ...] = (
    {"id": "M23-UC-1", "condition": "residual (neighbour) check used as a calibrated test",
     "why": "its a50 is not a proof; no calibration study was authorised", "detectable_from_inputs": False,
     "claimed": False, "limitation": "M23-L3"},
    {"id": "M23-UC-2", "condition": "coloured (non-white) noise population",
     "why": "the gate was characterised for white noise only; the white-noise aggregate is conditional on it",
     "detectable_from_inputs": False, "claimed": False, "limitation": "M23-L3"},
    {"id": "M23-UC-3", "condition": "window choice outside the contract weightings, or a coherent rectangular design",
     "why": "window choice and coherent rectangular designs were not studied", "detectable_from_inputs": True,
     "claimed": False, "limitation": "M23-L3"},
    {"id": "M23-UC-4", "condition": f"record length N > {MAX_STUDIED_N} samples",
     "why": f"only N <= {MAX_STUDIED_N} was studied", "detectable_from_inputs": True, "claimed": False,
     "limitation": "M23-L3"},
)


def assess(*, n_samples: int, weighting: str | None) -> list[dict[str, Any]]:
    """Each unsupported condition with ``applies`` for a call with ``n_samples`` samples and ``weighting`` (None is
    the configured contract default). A coherent rectangular design cannot be recognised from these inputs, so a
    rectangular call is NOT_DETERMINABLE for M23-UC-3 rather than False."""
    out = []
    for c in UNSUPPORTED_CONDITIONS:
        if c["id"] == "M23-UC-4":
            applies: Any = int(n_samples) > MAX_STUDIED_N
        elif c["id"] == "M23-UC-3":
            if weighting is not None and weighting not in CONTRACT_WEIGHTINGS:
                applies = True
            elif weighting == "rectangular":
                applies = NOT_DETERMINABLE
            else:
                applies = False
        else:
            applies = NOT_DETERMINABLE
        out.append({"id": c["id"], "condition": c["condition"], "applies": applies})
    return out
