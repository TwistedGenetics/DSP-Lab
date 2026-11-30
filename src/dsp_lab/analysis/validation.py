"""Input validation shared by all analyzers.

Rules (MEASUREMENT_MATHEMATICS.md, AGENTS.md rule 5): explicit sample rate,
finite checks, float64 analysis, missing or malformed data is an ERROR.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.errors import MeasurementError

METHOD_ID = "integrity"
METHOD_REVISION = 1


def require_sample_rate(fs: Any) -> float:
    try:
        value = float(fs)
    except (TypeError, ValueError):
        raise MeasurementError(errors.BAD_SAMPLE_RATE, f"sample rate {fs!r} is not a number") from None
    if not math.isfinite(value) or value <= 0.0:
        raise MeasurementError(errors.BAD_SAMPLE_RATE, f"sample rate must be finite and > 0, got {fs!r}")
    return value


def as_mono_float64(x: Any, *, name: str = "signal", min_length: int = 1) -> np.ndarray:
    """Return a contiguous 1-D float64 copy of ``x`` after validation.

    Raises MeasurementError for empty, non-1-D, non-numeric or non-finite input.
    """
    try:
        arr = np.asarray(x)
    except Exception as exc:  # pragma: no cover - defensive
        raise MeasurementError(errors.BAD_SHAPE, f"{name}: cannot convert to array ({exc})") from None
    if arr.dtype.kind not in "fiu":
        raise MeasurementError(errors.BAD_SHAPE, f"{name}: dtype {arr.dtype} is not real numeric")
    if arr.ndim != 1:
        raise MeasurementError(errors.BAD_SHAPE, f"{name}: expected 1-D samples, got shape {arr.shape}")
    if arr.size == 0:
        raise MeasurementError(errors.EMPTY, f"{name}: no samples")
    arr = np.ascontiguousarray(arr, dtype=np.float64)
    finite = np.isfinite(arr)
    if not finite.all():
        bad = np.flatnonzero(~finite)
        raise MeasurementError(
            errors.NON_FINITE,
            f"{name}: {bad.size} non-finite sample(s); first at index {int(bad[0])}",
            count=int(bad.size),
            first_index=int(bad[0]),
            nan_count=int(np.isnan(arr).sum()),
            inf_count=int(np.isinf(arr).sum()),
        )
    if arr.size < min_length:
        raise MeasurementError(
            errors.TOO_SHORT, f"{name}: {arr.size} samples, at least {min_length} required",
            length=int(arr.size), required=int(min_length),
        )
    return arr


def integrity_report(x: Any, *, source_dtype: str | None = None, full_scale: float = 1.0) -> dict[str, Any]:
    """Sample-integrity counts. Does not raise on non-finite values: it counts them.

    ``subnormal_count`` is relative to ``source_dtype`` (e.g. float32 for a
    float32 WAV), because that is where denormals cost CPU in production code.
    """
    arr = np.asarray(x)
    if arr.ndim == 1:
        arr = arr[:, None]
    if arr.ndim != 2:
        raise MeasurementError(errors.BAD_SHAPE, f"expected (samples,) or (samples, channels), got {arr.shape}")
    dtype = np.dtype(source_dtype) if source_dtype else arr.dtype
    channels = []
    for ch in range(arr.shape[1]):
        col = np.asarray(arr[:, ch], dtype=np.float64)
        finite = np.isfinite(col)
        absval = np.abs(col[finite])
        if dtype.kind == "f":
            tiny = float(np.finfo(dtype).tiny)
            subnormal = int(np.count_nonzero((absval > 0) & (absval < tiny)))
        else:
            subnormal = 0
        channels.append({
            "channel": ch,
            "samples": int(col.size),
            "nan_count": int(np.isnan(col).sum()),
            "inf_count": int(np.isinf(col).sum()),
            "subnormal_count": subnormal,
            "at_or_over_full_scale_count": int(np.count_nonzero(absval >= full_scale)),
            "over_full_scale_count": int(np.count_nonzero(absval > full_scale)),
        })
    return {
        "method": METHOD_ID,
        "method_revision": METHOD_REVISION,
        "source_dtype": str(dtype),
        "full_scale": full_scale,
        "channels": channels,
    }


def check_capture(
    x: Any,
    fs: float,
    *,
    expected_length: int | None = None,
    expected_channels: int | None = None,
    expected_rate: float | None = None,
) -> None:
    """Render/capture contract check (MASTER_SPECIFICATION: fail on malformed
    output, no silent truncation). Raises MeasurementError on mismatch."""
    arr = np.asarray(x)
    n = arr.shape[0] if arr.ndim >= 1 else 0
    channels = 1 if arr.ndim == 1 else (arr.shape[1] if arr.ndim == 2 else -1)
    if arr.ndim not in (1, 2):
        raise MeasurementError(errors.BAD_SHAPE, f"capture has shape {arr.shape}")
    if expected_rate is not None and float(fs) != float(expected_rate):
        raise MeasurementError(errors.RATE_MISMATCH, f"sample rate {fs} != expected {expected_rate}",
                               actual=float(fs), expected=float(expected_rate))
    if expected_length is not None and n != int(expected_length):
        raise MeasurementError(errors.LENGTH_MISMATCH, f"length {n} != expected {expected_length}",
                               actual=int(n), expected=int(expected_length))
    if expected_channels is not None and channels != int(expected_channels):
        raise MeasurementError(errors.CHANNEL_MISMATCH, f"channels {channels} != expected {expected_channels}",
                               actual=int(channels), expected=int(expected_channels))
