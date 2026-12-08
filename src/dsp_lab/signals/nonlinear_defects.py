"""Nonlinear DEFECT fixtures (M2.5; pre-registration section 2, class D, and R2-5).

Kept apart from dsp_lab.signals.nonlinear (characteristic fixtures, class I) as the Heritage DSP Protection Policy
requires. A defect fixture is a stated deviation from a DECLARED model: what makes it a defect is the declaration
it contradicts, never the amount of distortion. The measurement layer does not use these labels; only fixture
generators and the evaluation layer do.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.errors import MeasurementError

DEFECT = "defect"

#: Declared model and actual behaviour of every defect fixture.
SPEC: dict[str, dict[str, str]] = {
    "unintended_cubic": {
        "id": "D-NL-05",
        "declared": "linear gain y = x",
        "equation": "y = x + epsilon x^3",
        "arithmetic": "float64: x + epsilon * (x * x * x)",
        "harmonics": "exact: b_1 = A + (3/4) epsilon A^3, b_3 = (1/4) epsilon A^3; third harmonic at "
                     "20 log10(|b_3| / |b_1|) dBc",
        "class": DEFECT,
    },
}


def unintended_cubic(x: Any, epsilon: float) -> np.ndarray:
    """y = x + epsilon x^3 where y = x is declared (SPEC['unintended_cubic'], D-NL-05)."""
    a = np.asarray(x, dtype=np.float64)
    e = float(epsilon)
    if a.ndim != 1:
        raise MeasurementError(errors.BAD_SHAPE, "x must be one-dimensional")
    if not np.all(np.isfinite(a)) or not math.isfinite(e):
        raise MeasurementError(errors.NON_FINITE, "x and epsilon must be finite")
    return a + e * (a * a * a)


def cubic_epsilon_for_level(dbc: float, amplitude: float) -> float:
    """epsilon that puts the third harmonic of x + epsilon x^3 at ``dbc`` (dB re the fundamental, < 0) for a drive
    of peak ``amplitude``: r = 10^(dbc/20) = (epsilon A^2 / 4) / (1 + 3 epsilon A^2 / 4), so
    epsilon = 4 r / (A^2 (1 - 3 r))."""
    r = 10.0 ** (float(dbc) / 20.0)
    a = float(amplitude)
    if not (0.0 < r < 1.0 / 3.0) or not math.isfinite(a) or a <= 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, "need dbc < 20 log10(1/3) and amplitude > 0")
    return 4.0 * r / (a * a * (1.0 - 3.0 * r))
