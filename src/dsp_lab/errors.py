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
