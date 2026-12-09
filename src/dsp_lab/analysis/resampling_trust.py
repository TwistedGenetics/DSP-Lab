"""Trusted-detection gate for route-B component lines (M2.4, CANDIDATE, opt-in; round 11, OWNER-029).

Normative: docs/M2_4_TRUSTED_DETECTION_GATE.md (committed before this module). Nothing calls this module by default:
``analysis.resampling`` is unchanged, and so is every existing record, default and lab case.

A *test* is a line of one capture that the declared model says holds no component: every unplanned bin (family U)
and every planned bin that the caller declares absent (family P). A test is a *trusted detection* when the
production decision says ``detected`` AND its p-value is strictly below alpha_trusted / m, with m = m_P + m_U the
number of tests of the capture (Bonferroni over both families and all bins: per-capture level <= alpha_trusted for
every weighting and dependence). A detection that is not trusted is a *candidate*: reported, never counted.

p-value: P(F(k, nu) > T / k) with T = ``detection_statistic`` and nu from the line record, k = 2 for an interior
line and k = 1 on DC and Nyquist (C16, C19); the law of ``analysis.lines``.

Measurement layer only (C9): the record is statistical evidence at a stated level. It holds no acceptance verdict,
and a trusted anomaly is not a defect classification (heritage policy). The AC-RS-7 count rule is not here.

INDEPENDENCE (C13): never imports ``dsp_lab.reference``, ``dsp_lab.signals`` or ``dsp_lab.runner``.
alpha_trusted is an explicit argument without default: no configuration key exists for it (candidate work).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence

from scipy import stats

from dsp_lab import errors
from dsp_lab.analysis import folding
from dsp_lab.analysis import resampling as _rs
from dsp_lab.errors import MeasurementError

METHOD_ID = "resampling.trusted_detection"
METHOD_REVISION = 1                       # candidate
CORRECTION = "bonferroni over m = m_planned_absent + m_unplanned tests of the capture"

# Trust statuses of one test (module constants, not registered codes).
TRUSTED = "trusted_detection"
CANDIDATE_NOT_TRUSTED = "candidate_not_trusted"
NOT_DETECTED = "not_detected"
TRUST_WITHHELD = "trust_withheld"

# Families.
FAMILY_UNPLANNED = "unplanned_anomaly"
FAMILY_PLANNED_ABSENT = "planned_absent"

# Reasons a capture is not evaluable (module constants).
NO_NOISE_REFERENCE = "no_noise_reference"
DECISION_WITHHELD = "decision_withheld"
NO_TESTS = "no_tests"


@dataclass(frozen=True)
class TrustedLine:
    """One test of the capture. ``p_value`` is None when the production record carries no statistic."""
    output_bin: int
    family: str
    kind: str
    line_kind: str
    dof_statistic: int
    p_value: float | None
    detected: bool | None
    trust: str


@dataclass(frozen=True)
class TrustedDetectionRecord:
    """Gate record of one capture (measurement only). ``capture_trusted`` is None when the capture is not
    evaluable: it is then neither "trusted report" nor "no report"."""
    alpha_trusted: float
    tests: int
    tests_planned_absent: int
    tests_unplanned: int
    per_test_level: float
    lines: tuple[TrustedLine, ...]
    trusted_bins: tuple[int, ...]
    candidate_bins: tuple[int, ...]
    evaluable: bool
    not_evaluable_reasons: tuple[str, ...]
    capture_trusted: bool | None
    correction: str = CORRECTION
    method: tuple[str, int] = (METHOD_ID, METHOD_REVISION)
    content: str = "statistical evidence at the stated level: no acceptance verdict, no defect classification"


def line_p_value(detection_statistic: float, nu: float, line_kind: str) -> float:
    """p = P(F(k, nu) > T / k), k = 2 for an interior line, 1 on DC and Nyquist. An infinite statistic gives 0."""
    k = 2 if line_kind == folding.INTERIOR else 1
    T = float(detection_statistic)
    if math.isnan(T) or T < 0 or not float(nu) > 0:
        raise MeasurementError(errors.BAD_ARGUMENT, "detection statistic must be >= 0 and nu > 0")
    if math.isinf(T):
        return 0.0
    return float(stats.f.sf(T / k, k, float(nu)))


def trusted_detections(line_set: Any, *, planned_absent_bins: Sequence[int],
                       alpha_trusted: float) -> TrustedDetectionRecord:
    """Classify every test of one capture (design note, section 1).

    ``line_set``: a ``ComponentLineSet`` of ``component_lines``. ``planned_absent_bins``: the planned output bins
    that the declared model says are absent (may be empty); each must be a planned bin of the set. Every unplanned
    bin is always a test. ``alpha_trusted``: the per-capture level, 0 < alpha_trusted < 1.

    Errors: BAD_ARGUMENT (wrong type, alpha out of range, a bin that is repeated, missing or not planned).
    """
    if not isinstance(line_set, _rs.ComponentLineSet):
        raise MeasurementError(errors.BAD_ARGUMENT, "line_set must be a ComponentLineSet (use component_lines)")
    if isinstance(alpha_trusted, bool) or not isinstance(alpha_trusted, (int, float)) \
            or not 0.0 < float(alpha_trusted) < 1.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"alpha_trusted must be in (0, 1), got {alpha_trusted!r}")
    if isinstance(planned_absent_bins, (str, bytes)) or not hasattr(planned_absent_bins, "__iter__"):
        raise MeasurementError(errors.BAD_ARGUMENT, "planned_absent_bins must be a sequence of output bins")
    absent = list(planned_absent_bins)
    if not all(_rs._is_int(b) for b in absent) or len(set(absent)) != len(absent):
        raise MeasurementError(errors.BAD_ARGUMENT, "planned_absent_bins: integers, each at most once")
    by_bin = line_set.by_bin()
    for b in absent:
        if int(b) not in by_bin or by_bin[int(b)].kind == _rs.UNPLANNED:
            raise MeasurementError(errors.BAD_ARGUMENT, f"bin {b} is not a planned bin of this capture",
                                   output_bin=int(b))
    absent_set = {int(b) for b in absent}
    tests = [(ln, FAMILY_UNPLANNED if ln.kind == _rs.UNPLANNED else FAMILY_PLANNED_ABSENT)
             for ln in line_set.lines if ln.kind == _rs.UNPLANNED or ln.output_bin in absent_set]
    m_p = len(absent_set)
    m = len(tests)
    alpha = float(alpha_trusted)
    level = alpha / m if m else math.nan
    reasons: list[str] = []
    if m == 0:
        reasons.append(NO_TESTS)
    out: list[TrustedLine] = []
    for ln, family in tests:
        k = 2 if ln.line_kind == folding.INTERIOR else 1
        if ln.detection_statistic is None or ln.nu is None:
            reason = NO_NOISE_REFERENCE if ln.status == _rs.DETECTION_WITHHELD else DECISION_WITHHELD
            p, trust = None, TRUST_WITHHELD
        else:
            p = line_p_value(ln.detection_statistic, ln.nu, ln.line_kind)
            if ln.detected is None:
                reason, trust = DECISION_WITHHELD, TRUST_WITHHELD
            elif not ln.detected:
                reason, trust = None, NOT_DETECTED
            else:
                reason, trust = None, (TRUSTED if p < level else CANDIDATE_NOT_TRUSTED)
        if reason and reason not in reasons:
            reasons.append(reason)
        out.append(TrustedLine(ln.output_bin, family, ln.kind, ln.line_kind, k, p, ln.detected, trust))
    evaluable = not reasons
    trusted = tuple(t.output_bin for t in out if t.trust == TRUSTED)
    return TrustedDetectionRecord(
        alpha_trusted=alpha, tests=m, tests_planned_absent=m_p, tests_unplanned=m - m_p, per_test_level=level,
        lines=tuple(out), trusted_bins=trusted,
        candidate_bins=tuple(t.output_bin for t in out if t.trust == CANDIDATE_NOT_TRUSTED),
        evaluable=evaluable, not_evaluable_reasons=tuple(reasons),
        capture_trusted=(bool(trusted) if evaluable else None))
