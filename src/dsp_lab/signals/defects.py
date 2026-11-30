"""Deliberate defect injectors for negative fixtures.

Each returns a new array; inputs are never modified in place. The defect
magnitude is known by construction so that analyzers can be checked for
both detection and correct quantification.
"""

from __future__ import annotations

import numpy as np


def inject_value(x: np.ndarray, index: int, value: float) -> np.ndarray:
    """Overwrite one sample (e.g. NaN or Inf) to emulate a corrupted render."""
    y = np.array(x, dtype=np.float64, copy=True)
    y[int(index)] = value
    return y


def hard_clip(x: np.ndarray, level: float) -> np.ndarray:
    return np.clip(np.asarray(x, dtype=np.float64), -abs(level), abs(level))


def apply_gain_db(x: np.ndarray, gain_db: float) -> np.ndarray:
    return np.asarray(x, dtype=np.float64) * (10.0 ** (gain_db / 20.0))


def add_dc(x: np.ndarray, value: float) -> np.ndarray:
    return np.asarray(x, dtype=np.float64) + float(value)


def delay_integer(x: np.ndarray, samples: int, length: int | None = None) -> np.ndarray:
    """Shift right by ``samples`` with zero fill; output length defaults to len(x)+samples."""
    x = np.asarray(x, dtype=np.float64)
    d = int(samples)
    if d < 0:
        raise ValueError("delay must be >= 0")
    out_len = x.size + d if length is None else int(length)
    y = np.zeros(out_len, dtype=np.float64)
    m = max(0, min(x.size, out_len - d))
    y[d:d + m] = x[:m]
    return y


def truncate(x: np.ndarray, length: int) -> np.ndarray:
    return np.array(np.asarray(x, dtype=np.float64)[: int(length)], copy=True)


def unnormalised_int16_scaling(x: np.ndarray) -> np.ndarray:
    """Emulates a capture where int16 PCM was not divided by 32768."""
    return np.asarray(x, dtype=np.float64) * 32768.0


def invert_polarity(x: np.ndarray) -> np.ndarray:
    return -np.asarray(x, dtype=np.float64)

