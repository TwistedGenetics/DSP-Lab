"""Applicability of a transfer-function measurement: linear time-invariant,
level-dependent (nonlinear) or time-varying.

Method (revision 1). A transfer function measured on a nonlinear device is
the best linear approximation (BLA) for the stimulus class and level used
(Pintelon & Schoukens, System Identification, 2nd ed., 2012; Schoukens,
Vaes & Pintelon, IEEE CSM 2016). It is not a universal property of the
device. The assessment therefore needs evidence, and reports exactly which
evidence it had:

* repeat test: two captures of the same stimulus at the same level, taken at
  different times (or different processing start points). The deviation is
      d_rep = max_k |H_1[k] - H_2[k]| / max_k |H_1[k]|
  over bins valid in both. d_rep > max_repeat_deviation -> ``time_varying``.
* level test: captures at two stimulus levels. A linear device has the same
  H at both: d_lvl = max_k |H_a - H_b| / max |H_a| > max_level_deviation ->
  ``level_dependent``.
* sweep harmonic test (optional): the negative-time (acausal) energy of an
  exponential-sweep deconvolution, beyond the guard region, above
  max_acausal_energy_ratio -> ``level_dependent`` (harmonic responses,
  Farina 2000).

Order: time variance is checked first, because level differences of a
time-varying device are confounded with its variation. ``lti_consistent``
requires BOTH the repeat and the level test, and it means "consistent with
LTI within the tested levels, stimulus and repeats", not proof of
linearity. Missing evidence gives ``not_evaluated``.

Coherence is deliberately NOT used as linearity evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from dsp_lab import config
from dsp_lab.analysis import transfer
from dsp_lab.analysis.impulse import ImpulseResponse

METHOD_ID = "transfer.linearity-assessment"
METHOD_REVISION = 1

LTI_CONSISTENT = "lti_consistent"
LEVEL_DEPENDENT = "level_dependent"
TIME_VARYING = "time_varying"
NOT_EVALUATED = "not_evaluated"

STATEMENTS = {
    LTI_CONSISTENT: "Consistent with a linear time-invariant device within the tested levels, stimulus and repeats. "
                    "This is not a proof of linearity.",
    LEVEL_DEPENDENT: "The device response depends on level (nonlinear). The reported H is the best linear "
                     "approximation for the stated stimulus and level only; harmonic distortion must be reported "
                     "separately. It is not a universal transfer function.",
    TIME_VARYING: "The device response changes between captures at the same level. No single transfer function "
                  "describes it; only the measured variation is reported.",
    NOT_EVALUATED: "Linearity and time invariance were not tested (level pair and repeat pair not both supplied). "
                   "H is reported under an unverified LTI assumption.",
}


@dataclass
class LinearityAssessment:
    classification: str
    statement: str
    tests: dict[str, Any] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"classification": self.classification, "statement": self.statement, "tests": self.tests,
                "settings": self.settings, "method": {"id": METHOD_ID, "revision": METHOD_REVISION}}


def response_deviation(a: transfer.TransferEstimate, b: transfer.TransferEstimate) -> dict[str, Any]:
    if a.n_fft != b.n_fft or a.sample_rate != b.sample_rate or a.bins != b.bins:
        from dsp_lab import errors
        from dsp_lab.errors import MeasurementError
        raise MeasurementError(errors.BAD_ARGUMENT, "estimates use different frequency grids")
    both = a.magnitude_valid & b.magnitude_valid
    if not np.any(both):
        return {"deviation": None, "common_bins": 0}
    ref = float(np.max(np.abs(a.H[both])))
    d = np.abs(a.H[both] - b.H[both])
    k = int(np.argmax(d))
    return {"deviation": float(d[k] / ref) if ref > 0 else None, "common_bins": int(np.count_nonzero(both)),
            "at_hz": float(a.frequencies_hz[np.nonzero(both)[0][k]])}


def assess(*, repeat_pair: tuple[transfer.TransferEstimate, transfer.TransferEstimate] | None = None,
           level_pair: tuple[transfer.TransferEstimate, transfer.TransferEstimate] | None = None,
           levels_db: tuple[float, float] | None = None, sweep_ir: ImpulseResponse | None = None,
           max_repeat_deviation: float | None = None, max_level_deviation: float | None = None,
           max_acausal_energy_ratio: float | None = None) -> LinearityAssessment:
    cfg = config.active()
    settings = {
        "max_repeat_deviation": float(cfg.validity("transfer", "max_repeat_deviation")
                                      if max_repeat_deviation is None else max_repeat_deviation),
        "max_level_deviation": float(cfg.validity("transfer", "max_level_deviation")
                                     if max_level_deviation is None else max_level_deviation),
        "max_acausal_energy_ratio": float(cfg.validity("transfer", "max_acausal_energy_ratio")
                                          if max_acausal_energy_ratio is None else max_acausal_energy_ratio),
    }
    tests: dict[str, Any] = {}
    time_varying = level_dep = False
    if repeat_pair is not None:
        r = response_deviation(*repeat_pair)
        r["limit"] = settings["max_repeat_deviation"]
        r["exceeded"] = r["deviation"] is None or r["deviation"] > r["limit"]
        tests["repeat"] = r
        time_varying = r["exceeded"]
    if level_pair is not None:
        r = response_deviation(*level_pair)
        r["limit"] = settings["max_level_deviation"]
        r["levels_db"] = list(levels_db) if levels_db is not None else None
        r["exceeded"] = r["deviation"] is None or r["deviation"] > r["limit"]
        tests["level"] = r
        level_dep = r["exceeded"]
    if sweep_ir is not None:
        v = sweep_ir.diagnostics.get("acausal_energy_ratio_beyond_guard")
        exceeded = v is None or v > settings["max_acausal_energy_ratio"]
        tests["sweep_harmonics"] = {"acausal_energy_ratio_beyond_guard": v,
                                    "limit": settings["max_acausal_energy_ratio"], "exceeded": exceeded}
        level_dep = level_dep or exceeded
    if time_varying:
        cls = TIME_VARYING
    elif level_dep:
        cls = LEVEL_DEPENDENT
    elif "repeat" in tests and "level" in tests:
        cls = LTI_CONSISTENT
    else:
        cls = NOT_EVALUATED
    return LinearityAssessment(cls, STATEMENTS[cls], tests, settings)
