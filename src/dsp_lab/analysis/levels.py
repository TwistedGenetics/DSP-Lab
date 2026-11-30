"""RMS, sample peak, DC and dB conversions (MEASUREMENT_MATHEMATICS.md).

Conventions (stated explicitly in every report):
* RMS = sqrt(mean(x^2)), float64, NumPy pairwise summation.
* Sample peak = max(|x|). This is NOT true peak (DSP-023, not in M1).
* dBFS amplitude = 20*log10(A / 1.0); dBFS power = 10*log10(P / 1.0).
  Hence a full-scale sine has RMS = -3.0103 dBFS under this convention
  (this is not the AES17 "RMS dBFS" convention, which adds +3.01 dB).
* 0 maps to minus infinity, returned as ``-math.inf`` and serialised with an
  explicit status, never as invalid JSON.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Any

import numpy as np

from dsp_lab.analysis.validation import as_mono_float64

METHOD_ID = "levels"
METHOD_REVISION = 1


def _rms_float64(a: np.ndarray) -> float:
    """sqrt(mean(a^2)); rescales by the peak only if a^2 under/overflows."""
    ms = float(np.mean(a * a))
    if math.isfinite(ms) and (ms > 0.0 or not np.any(a)):
        return math.sqrt(ms)
    p = float(np.max(np.abs(a)))
    b = a / p
    return p * math.sqrt(float(np.mean(b * b)))


def rms(x: Any) -> float:
    return _rms_float64(as_mono_float64(x))


def mean_square(x: Any) -> float:
    a = as_mono_float64(x)
    return float(np.mean(a * a))


def sample_peak(x: Any) -> float:
    a = as_mono_float64(x)
    return float(np.max(np.abs(a)))


def dc_mean(x: Any) -> float:
    a = as_mono_float64(x)
    return float(np.mean(a))


def amplitude_to_db(a: float, reference: float = 1.0) -> float:
    """20*log10(a/reference); exact 0 -> -inf. Negative input is invalid."""
    if not (math.isfinite(a) and a >= 0.0):
        raise ValueError(f"amplitude must be finite and >= 0, got {a!r}")
    if a == 0.0:
        return -math.inf
    return 20.0 * math.log10(a / reference)


def power_to_db(p: float, reference: float = 1.0) -> float:
    if not (math.isfinite(p) and p >= 0.0):
        raise ValueError(f"power must be finite and >= 0, got {p!r}")
    if p == 0.0:
        return -math.inf
    return 10.0 * math.log10(p / reference)


@dataclass(frozen=True)
class LevelResult:
    samples: int
    rms: float
    rms_dbfs: float
    sample_peak: float
    sample_peak_dbfs: float
    dc_mean: float
    crest_factor_db: float | None  # peak/RMS in dB; None = undefined (digital silence)
    method: str = METHOD_ID
    method_revision: int = METHOD_REVISION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def measure_levels(x: Any) -> LevelResult:
    a = as_mono_float64(x)
    r = _rms_float64(a)
    p = float(np.max(np.abs(a)))
    # For finite data r == 0 implies every sample is 0, so the ratio is 0/0.
    crest = None if r == 0.0 else amplitude_to_db(p / r)
    return LevelResult(
        samples=int(a.size),
        rms=r,
        rms_dbfs=amplitude_to_db(r),
        sample_peak=p,
        sample_peak_dbfs=amplitude_to_db(p),
        dc_mean=float(np.mean(a)),
        crest_factor_db=crest,
    )
