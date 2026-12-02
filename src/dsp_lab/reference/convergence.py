"""Convergence records for numerical references (contract C10 with P6; shared infrastructure owned by the integration
authority, C13).

A numerical reference states how its accuracy is known. Three exactness classes:

  exact                    closed form or exact rational arithmetic (float64 rounding only)
  certified bound          the error is enclosed by a proven bound (a priori tail bound, Taylor-Bernstein enclosure)
  converged with record    a parameter (oversampling L, quadrature points, series order K) was doubled and successive
                           differences recorded; accepted only for smooth classes (analytic, C^k with k >= 2)

Smoothness classes: analytic, C^k (k >= 0), kink (C^0, a derivative jumps), jump (discontinuous). For a kink or a jump,
successive differences alone are not accepted (P6): a record of that class is accepted only with an a priori tail bound,
a closed form or a certified enclosure. A high oversampling factor is never accepted as accuracy by itself.

NumPy and the standard library only (C13).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Sequence

REFERENCE_NOT_CONVERGED = "REFERENCE_NOT_CONVERGED"


class ReferenceNotConverged(ArithmeticError):
    """A reference could not reach its declared accuracy. The shared code REFERENCE_NOT_CONVERGED is carried in
    ``code`` so that references signal it without importing dsp_lab.errors (C13 independence); the evaluation layer
    maps it to its stable error code."""

    code = REFERENCE_NOT_CONVERGED

    def __init__(self, message: str, record: "ConvergenceRecord | None" = None) -> None:
        super().__init__(message)
        self.record = record


EXACT, CERTIFIED, CONVERGED = "exact", "certified bound", "converged with record"
EXACTNESS_CLASSES = (EXACT, CERTIFIED, CONVERGED)
ANALYTIC, KINK, JUMP = "analytic", "kink", "jump"


def smoothness(cls: str) -> str:
    """Validate a smoothness class: 'analytic', 'kink', 'jump' or 'C^k' with k a non-negative integer."""
    if cls in (ANALYTIC, KINK, JUMP):
        return cls
    if cls.startswith("C^") and cls[2:].isdigit():
        return cls
    raise ValueError(f"unknown smoothness class {cls!r}: analytic, C^k, kink or jump")


def _smooth_enough(cls: str) -> bool:
    """Successive differences may be accepted alone only for analytic or C^k with k >= 2."""
    if cls == ANALYTIC:
        return True
    return cls.startswith("C^") and int(cls[2:]) >= 2


@dataclass
class ConvergenceRecord:
    quantity: str
    smoothness_class: str
    parameter: str                       # the parameter doubled: "L", "points", "K", ...
    parameters: list[float]
    values: list[float]
    successive_differences: list[float]
    declared_accuracy: float             # epsilon_ref claimed for the final value
    a_priori_bound: float | None = None  # tail bound or certified enclosure, when available
    bound_kind: str | None = None        # "tail bound", "Taylor-Bernstein enclosure", "closed form", ...
    accepted: bool = False
    exactness: str = CONVERGED
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def record(quantity: str, smoothness_class: str, parameter: str, parameters: Sequence[float],
           values: Sequence[float], declared_accuracy: float, *, a_priori_bound: float | None = None,
           bound_kind: str | None = None) -> ConvergenceRecord:
    """Build and judge a convergence record. Parameters must double (each value twice the previous); the record is
    accepted when the declared accuracy is supported:
      * with an a priori bound: bound <= declared accuracy (exactness 'certified bound');
      * without one: only for analytic or C^k (k >= 2) classes, and the last successive difference <= declared
        accuracy (exactness 'converged with record').
    A kink or jump class without a bound is never accepted (P6)."""
    cls = smoothness(smoothness_class)
    ps, vs = [float(p) for p in parameters], [float(v) for v in values]
    if len(ps) != len(vs) or len(vs) < 2:
        raise ValueError("a convergence record needs at least two (parameter, value) pairs of equal length")
    if any(not math.isfinite(v) for v in vs) or not (declared_accuracy > 0 and math.isfinite(declared_accuracy)):
        raise ValueError("values and the declared accuracy must be finite (accuracy > 0)")
    if any(b != 2.0 * a for a, b in zip(ps, ps[1:])):
        raise ValueError(f"the parameter must double at each step, got {ps}")
    diffs = [abs(b - a) for a, b in zip(vs, vs[1:])]
    rec = ConvergenceRecord(quantity, cls, parameter, ps, vs, diffs, float(declared_accuracy),
                            None if a_priori_bound is None else float(a_priori_bound), bound_kind)
    if a_priori_bound is not None:
        rec.exactness = CERTIFIED
        rec.accepted = float(a_priori_bound) <= declared_accuracy
        if not rec.accepted:
            rec.reasons.append(f"a priori bound {a_priori_bound:.3g} exceeds the declared accuracy {declared_accuracy:.3g}")
        return rec
    if not _smooth_enough(cls):
        rec.reasons.append(f"smoothness class {cls}: successive differences alone are not accepted (contract C10, P6); "
                           "an a priori tail bound, closed form or certified enclosure is required")
        return rec
    rec.accepted = diffs[-1] <= declared_accuracy
    if not rec.accepted:
        rec.reasons.append(f"last successive difference {diffs[-1]:.3g} exceeds the declared accuracy "
                           f"{declared_accuracy:.3g}")
    return rec


def reference_adequate(reference_accuracy: float, device_error: float, tolerance: float) -> dict[str, Any]:
    """C10 adequacy rule: the reference is >= 20 dB more accurate than the device under test and >= 10x more accurate
    than the measurement tolerance (Proposed values, M2.3 plan section 6.4)."""
    margin_db = 20.0 * math.log10(device_error / reference_accuracy) if reference_accuracy > 0 and device_error > 0 \
        else math.inf
    ok = margin_db >= 20.0 and tolerance >= 10.0 * reference_accuracy
    return {"adequate": ok, "margin_db_re_device": margin_db, "tolerance_over_reference": tolerance /
            reference_accuracy if reference_accuracy > 0 else math.inf}
