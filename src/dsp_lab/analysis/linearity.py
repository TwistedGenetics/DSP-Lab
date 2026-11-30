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

Revision 2 (LAB-M2-005): evidence integrity. Each supplied test now has a
status, and only an ``evaluated`` test can support a classification:

* ``evaluated``: the evidence is valid and its deviation was compared with the
  limit.
* ``rejected``: the evidence is not what the test needs (frequency grids
  differ; the level stimulus is not the primary stimulus scaled by a constant
  gain, shape residual r = ||x_b - g x_a|| / ||g x_a|| above
  max_stimulus_shape_deviation with g = <x_a, x_b> / <x_a, x_a>; or the level
  difference |20 log10 |g|| is below min_level_difference_db, which includes
  identical stimuli submitted as level evidence).
* ``insufficient``: the evidence is valid but cannot decide (no bin valid in
  both estimates, or common coverage |valid_a and valid_b| / |valid_a| below
  min_common_coverage; zero IR energy for the sweep test).
* ``unverified``: the evidence cannot be checked (level stimuli not supplied,
  so neither the level difference nor stimulus equivalence is known; or a
  repeat estimate bit-identical to the primary one, which cannot be told
  apart from one capture submitted twice).

In revision 1 a missing common band counted as ``exceeded`` (so insufficient
evidence was reported as time variance or nonlinearity) and identical
stimuli passed as a level test. Classification order: time_varying (repeat
evaluated and exceeded) > level_dependent (level or sweep test evaluated and
exceeded) > lti_consistent (repeat AND level evaluated, neither exceeded) >
insufficient_evidence (some supplied test not evaluated) > not_evaluated.
``insufficient_evidence`` is not evidence of nonlinearity or time variance.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from dsp_lab import config
from dsp_lab.analysis import transfer
from dsp_lab.analysis.impulse import ImpulseResponse
from dsp_lab.errors import MeasurementError

METHOD_ID = "transfer.linearity-assessment"
METHOD_REVISION = 2

LTI_CONSISTENT = "lti_consistent"
LEVEL_DEPENDENT = "level_dependent"
TIME_VARYING = "time_varying"
NOT_EVALUATED = "not_evaluated"
INSUFFICIENT_EVIDENCE = "insufficient_evidence"

EVALUATED, REJECTED, INSUFFICIENT, UNVERIFIED = "evaluated", "rejected", "insufficient", "unverified"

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
    INSUFFICIENT_EVIDENCE: "Linearity and time invariance could not be established: evidence was supplied but was "
                           "rejected, insufficient or unverifiable (see each test's status and reasons). This is not "
                           "evidence of nonlinearity or time variance; H is reported under an unverified LTI "
                           "assumption.",
}

# How the transfer-function result may be used, by classification (LAB-M2-006).
INTERPRETATION = {
    LTI_CONSISTENT: "transfer_function",
    LEVEL_DEPENDENT: "best_linear_approximation",
    TIME_VARYING: "diagnostic_only",
    NOT_EVALUATED: "unverified_lti_assumption",
    INSUFFICIENT_EVIDENCE: "unverified_lti_assumption",
}


@dataclass
class LinearityAssessment:
    classification: str
    statement: str
    tests: dict[str, Any] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=dict)
    caveats: list[str] = field(default_factory=list)

    @property
    def interpretation(self) -> str:
        return INTERPRETATION[self.classification]

    @property
    def diagnostic_only(self) -> bool:
        return self.classification == TIME_VARYING

    def to_dict(self) -> dict[str, Any]:
        return {"classification": self.classification, "statement": self.statement,
                "interpretation": self.interpretation, "diagnostic_only": self.diagnostic_only,
                "tests": self.tests, "settings": self.settings, "caveats": self.caveats,
                "method": {"id": METHOD_ID, "revision": METHOD_REVISION}}


def response_deviation(a: transfer.TransferEstimate, b: transfer.TransferEstimate) -> dict[str, Any]:
    if a.n_fft != b.n_fft or a.sample_rate != b.sample_rate or a.bins != b.bins:
        from dsp_lab import errors
        from dsp_lab.errors import MeasurementError
        raise MeasurementError(errors.BAD_ARGUMENT, "estimates use different frequency grids")
    both = a.magnitude_valid & b.magnitude_valid
    na = int(np.count_nonzero(a.magnitude_valid))
    cov = (int(np.count_nonzero(both)) / na) if na else 0.0
    if not np.any(both):
        return {"deviation": None, "common_bins": 0, "coverage": cov}
    ref = float(np.max(np.abs(a.H[both])))
    d = np.abs(a.H[both] - b.H[both])
    k = int(np.argmax(d))
    return {"deviation": float(d[k] / ref) if ref > 0 else None, "common_bins": int(np.count_nonzero(both)),
            "coverage": cov, "at_hz": float(a.frequencies_hz[np.nonzero(both)[0][k]])}


def _db20(v: float) -> float | None:
    return 20.0 * math.log10(v) if v > 0.0 else None


def stimulus_level_evidence(xa: Any, xb: Any, *, min_level_difference_db: float | None = None,
                            max_stimulus_shape_deviation: float | None = None) -> dict[str, Any]:
    """Check that ``xb`` is ``xa`` scaled by a constant gain g (least squares,
    g = <xa, xb> / <xa, xa>) with a measurable level difference |20 log10 |g||.
    Returns the measured levels (dBFS, RMS re full scale 1.0), the gain, the
    shape residual and a status (``evaluated`` when valid, else ``rejected``)."""
    cfg = config.active()
    lmin = float(cfg.validity("transfer", "min_level_difference_db")
                 if min_level_difference_db is None else min_level_difference_db)
    smax = float(cfg.validity("transfer", "max_stimulus_shape_deviation")
                 if max_stimulus_shape_deviation is None else max_stimulus_shape_deviation)
    a = np.asarray(xa, dtype=np.float64).ravel()
    b = np.asarray(xb, dtype=np.float64).ravel()
    out: dict[str, Any] = {"min_level_difference_db": lmin, "max_stimulus_shape_deviation": smax, "reasons": []}
    if a.size != b.size:
        out.update(status=REJECTED, reasons=[f"level stimulus length {b.size} differs from the primary stimulus "
                                             f"length {a.size}: it is not the same stimulus at another level"])
        return out
    ea, eb = float(np.dot(a, a)), float(np.dot(b, b))
    out["levels_dbfs_rms"] = [_db20(math.sqrt(ea / a.size)), _db20(math.sqrt(eb / b.size))]
    if ea <= 0.0 or eb <= 0.0:
        out.update(status=REJECTED, reasons=["a stimulus is silent"])
        return out
    g = float(np.dot(a, b)) / ea
    out["gain"] = g
    if g == 0.0:
        out.update(status=REJECTED, reasons=["level stimulus is orthogonal to the primary stimulus"])
        return out
    r = float(np.linalg.norm(b - g * a) / np.linalg.norm(g * a))
    dl = 20.0 * math.log10(abs(g))
    out.update(shape_residual=r, level_difference_db=dl)
    if not r <= smax:
        out["reasons"].append(f"level stimulus is not the primary stimulus scaled by a constant gain (shape residual "
                              f"{r:.3g} > {smax:g}): a response difference could not be attributed to level")
    if not abs(dl) >= lmin:
        out["reasons"].append(f"no measurable level difference (|{dl:.3g}| dB < {lmin:g} dB): equal-level stimuli "
                              "(for example the primary stimulus submitted again) cannot test level dependence")
    out["status"] = REJECTED if out["reasons"] else EVALUATED
    return out


def _pair_test(pair: tuple[transfer.TransferEstimate, transfer.TransferEstimate], limit: float,
               min_cov: float) -> dict[str, Any]:
    try:
        r = response_deviation(*pair)
    except MeasurementError as exc:
        return {"status": REJECTED, "reasons": [exc.message], "limit": limit, "exceeded": None}
    r.update(limit=limit, min_common_coverage=min_cov, reasons=[])
    if r["deviation"] is None:
        r["reasons"].append("no bin is valid in both estimates" if r["common_bins"] == 0
                            else "zero reference response")
    elif not r["coverage"] >= min_cov:
        r["reasons"].append(f"common valid bins cover {r['coverage']:.3g} of the primary estimate's valid bins "
                            f"(< {min_cov:g})")
    r["status"] = INSUFFICIENT if r["reasons"] else EVALUATED
    r["exceeded"] = bool(r["deviation"] > limit) if r["status"] == EVALUATED else None
    return r


def assess(*, repeat_pair: tuple[transfer.TransferEstimate, transfer.TransferEstimate] | None = None,
           level_pair: tuple[transfer.TransferEstimate, transfer.TransferEstimate] | None = None,
           levels_db: tuple[float, float] | None = None, sweep_ir: ImpulseResponse | None = None,
           level_stimuli: tuple[Any, Any] | None = None,
           max_repeat_deviation: float | None = None, max_level_deviation: float | None = None,
           max_acausal_energy_ratio: float | None = None, min_level_difference_db: float | None = None,
           max_stimulus_shape_deviation: float | None = None,
           min_common_coverage: float | None = None) -> LinearityAssessment:
    """Classify the applicability of H from the supplied evidence (see module
    docstring). ``level_stimuli`` = (x_a, x_b): the stimuli of the two level
    captures; without them the level test is ``unverified``. ``levels_db`` is
    recorded as declared; the measured levels come from ``level_stimuli``."""
    cfg = config.active()
    settings = {
        "max_repeat_deviation": float(cfg.validity("transfer", "max_repeat_deviation")
                                      if max_repeat_deviation is None else max_repeat_deviation),
        "max_level_deviation": float(cfg.validity("transfer", "max_level_deviation")
                                     if max_level_deviation is None else max_level_deviation),
        "max_acausal_energy_ratio": float(cfg.validity("transfer", "max_acausal_energy_ratio")
                                          if max_acausal_energy_ratio is None else max_acausal_energy_ratio),
        "min_common_coverage": float(cfg.validity("transfer", "min_common_coverage")
                                     if min_common_coverage is None else min_common_coverage),
    }
    tests: dict[str, Any] = {}
    if repeat_pair is not None:
        r = _pair_test(repeat_pair, settings["max_repeat_deviation"], settings["min_common_coverage"])
        a, b = repeat_pair
        if a is b or (a.H.shape == b.H.shape and np.array_equal(a.H, b.H, equal_nan=True)):
            r["status"], r["exceeded"] = UNVERIFIED, None
            r["reasons"].append("the repeat estimate is bit-identical to the primary estimate: it cannot be told "
                                "apart from one capture submitted twice, so it is no evidence of time invariance")
        tests["repeat"] = r
    if level_pair is not None:
        r = _pair_test(level_pair, settings["max_level_deviation"], settings["min_common_coverage"])
        r["levels_db_declared"] = list(levels_db) if levels_db is not None else None
        if level_stimuli is None:
            r["stimulus_evidence"] = None
            r["reasons"].append("level stimuli not supplied: the level difference and the stimulus equivalence "
                                "cannot be verified")
            if r["status"] == EVALUATED:
                r["status"] = UNVERIFIED
        else:
            ev = stimulus_level_evidence(level_stimuli[0], level_stimuli[1],
                                         min_level_difference_db=min_level_difference_db,
                                         max_stimulus_shape_deviation=max_stimulus_shape_deviation)
            r["stimulus_evidence"] = ev
            r["levels_dbfs_rms"] = ev.get("levels_dbfs_rms")
            r["level_difference_db"] = ev.get("level_difference_db")
            if ev["status"] == REJECTED:
                r["reasons"] = ev["reasons"] + r["reasons"]
                r["status"] = REJECTED
        if r["status"] != EVALUATED:
            r["exceeded"] = None
        tests["level"] = r
    if sweep_ir is not None:
        v = sweep_ir.diagnostics.get("acausal_energy_ratio_beyond_guard")
        st = EVALUATED if v is not None else INSUFFICIENT
        tests["sweep_harmonics"] = {"acausal_energy_ratio_beyond_guard": v,
                                    "limit": settings["max_acausal_energy_ratio"], "status": st,
                                    "reasons": [] if v is not None else ["impulse response has no energy"],
                                    "exceeded": bool(v > settings["max_acausal_energy_ratio"]) if v is not None
                                    else None}

    def hit(name: str) -> bool:
        t = tests.get(name)
        return bool(t and t["status"] == EVALUATED and t["exceeded"])

    def ok(name: str) -> bool:
        t = tests.get(name)
        return bool(t and t["status"] == EVALUATED and not t["exceeded"])

    if hit("repeat"):
        cls = TIME_VARYING
    elif hit("level") or hit("sweep_harmonics"):
        cls = LEVEL_DEPENDENT
    elif ok("repeat") and ok("level"):
        cls = LTI_CONSISTENT
    elif any(t["status"] != EVALUATED for t in tests.values()):
        cls = INSUFFICIENT_EVIDENCE
    else:
        cls = NOT_EVALUATED
    caveats = []
    if cls == LEVEL_DEPENDENT and not ok("repeat"):
        caveats.append("repeat test not evaluated: a level-test deviation shows the device is not LTI, but time "
                       "variance has not been excluded as its cause")
    return LinearityAssessment(cls, STATEMENTS[cls], tests, settings, caveats)
