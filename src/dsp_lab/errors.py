"""Error types. Every MeasurementError maps to the ERROR verdict, never PASS."""

from __future__ import annotations

from typing import Any

# Stable error codes (reported in JSON; tests match on these).
NON_FINITE = "NON_FINITE"
EMPTY = "EMPTY"
BAD_SHAPE = "BAD_SHAPE"
BAD_SAMPLE_RATE = "BAD_SAMPLE_RATE"
TOO_SHORT = "TOO_SHORT"
LENGTH_MISMATCH = "LENGTH_MISMATCH"
CHANNEL_MISMATCH = "CHANNEL_MISMATCH"
RATE_MISMATCH = "RATE_MISMATCH"
NO_FUNDAMENTAL = "NO_FUNDAMENTAL"
OUT_OF_BAND = "OUT_OF_BAND"
NO_CORRELATION = "NO_CORRELATION"
REFINEMENT_FAILED = "REFINEMENT_FAILED"
BAD_THRESHOLD = "BAD_THRESHOLD"
BAD_ARGUMENT = "BAD_ARGUMENT"
FILE_NOT_FOUND = "FILE_NOT_FOUND"
BAD_FILE = "BAD_FILE"
# Added in response to the M1 independent review
AMBIGUOUS_FUNDAMENTAL = "AMBIGUOUS_FUNDAMENTAL"
HINT_INCONSISTENT = "HINT_INCONSISTENT"
UNDERDETERMINED = "UNDERDETERMINED"
INSUFFICIENT_OBSERVATIONS = "INSUFFICIENT_OBSERVATIONS"
RANK_DEFICIENT = "RANK_DEFICIENT"
ILL_CONDITIONED = "ILL_CONDITIONED"
LATENCY_MODEL_INVALID = "LATENCY_MODEL_INVALID"
LATENCY_AMBIGUOUS = "LATENCY_AMBIGUOUS"
# Added for the versioned measurement configuration (LAB-M1-012)
CONFIG_INVALID = "CONFIG_INVALID"
# Added for M2.1 (transfer functions and impulse responses)
INSUFFICIENT_EXCITATION = "INSUFFICIENT_EXCITATION"
CAPTURE_TRUNCATED = "CAPTURE_TRUNCATED"
NON_STATIONARY = "NON_STATIONARY"
NOT_APPLICABLE = "NOT_APPLICABLE"
# Added for the M2.1 corrective actions (LAB-M2-004, 005, 010)
STIMULUS_NOT_PERIODIC = "STIMULUS_NOT_PERIODIC"
INVALID_EVIDENCE = "INVALID_EVIDENCE"
UNSUPPORTED_ARGUMENT = "UNSUPPORTED_ARGUMENT"
# Added by the M2.1 maintenance revision (V-1): the cause when too few frequency bins remain usable
LOW_SNR = "LOW_SNR"
LOW_COHERENCE = "LOW_COHERENCE"


class MeasurementError(Exception):
    """A measurement could not be made validly (invalid input, missing data,
    estimator failure or invalid threshold). Always reported as ERROR."""

    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "details": self.details}
