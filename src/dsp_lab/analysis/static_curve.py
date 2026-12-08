"""Level sweep, memory tests, static transfer curve and gain compression (M2.5; interface spec section 3; A5).

Normative text: docs/M2_5_PRODUCTION_INTERFACE_SPEC.md sections 0 and 3 and docs/M2_5_PRODUCTION_INCREMENT_1.md.
It measures; it never judges. A curve, a compression point or a DC shift is a measured property of the device: no
record calls any of them a fault, and nothing here recommends a flatter curve (Heritage DSP Protection Policy).
dsp_lab.reference, dsp_lab.runner and dsp_lab.signals are never imported.

Model. A memoryless device g driven by A cos(u) has the output sum_k b_k(A) cos(k u) with real b_k, and
g(x) = sum_k b_k(A) T_k(x / A) on |x| <= A exactly (T_k the Chebyshev polynomials: T_k(cos u) = cos k u). From the
measured lines c_k (dsp_lab.analysis.nonlinear_lines; cosine phase, peak, output units),

    b_k = Re{c_k exp(-j k arg c_1)} = |c_k| cos(psi_k)   (k >= 1),      b_0 = c_0 (signed DC),

so b_1 = |c_1| > 0 by construction. Polarity: the capture holds the output only, so the drive phase is taken from
the fundamental. A device with negative fundamental gain is therefore reported as its mirror image g(-x); every
record states this (``polarity``).

The curve is given only when the memory tests report 'memory_not_detected'; otherwise it is 'withheld' with the
reason, and the field is present (None), never absent. 'memory_not_detected' is not a statement that the device is
memoryless. The truncation of the sum at K is not bounded by the analyser (``truncation.status = 'not_bounded'``).

Units: ``input_peak`` and x in input units; b_k and g in output units; ``level_db`` = 20 log10(input_peak /
full_scale); gains are dimensionless amplitude ratios with separate ``*_db`` fields.

Uncertainties are delta-method values from the lines.py covariance. Their coverage is NOT validated in this
increment (criterion A5(b) is statistical and has not been run).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np
from scipy import optimize, stats

from dsp_lab import errors
from dsp_lab.analysis import folding
from dsp_lab.analysis import nonlinear_lines as nl
from dsp_lab.errors import MeasurementError

METHOD_ID = "nonlinear.static-curve"
METHOD_REVISION = 1

# Proposed code of interface spec 0.1, not yet registered in dsp_lab.errors (protected file).
LEVEL_SWEEP_INSUFFICIENT = "LEVEL_SWEEP_INSUFFICIENT"

MEMORY_DETECTED = "memory_detected"
MEMORY_NOT_DETECTED = "memory_not_detected"
MEMORY_NOT_TESTED = "memory_not_tested"
NON_MONOTONIC = "level_dependence_non_monotonic"
NOT_REACHED = "not_reached"
OK, WITHHELD = nl.OK, nl.WITHHELD
POLARITY = ("fundamental taken as positive (b_1 = |c_1|): the drive phase is not observable from the output, so a "
            "device with negative fundamental gain is reported as g(-x)")
UNCERTAINTY_NOTE = "delta method from the lines.py covariance; coverage not validated in this increment"


@dataclass(frozen=True)
class LevelCapture:
    input_peak: float            # declared stimulus peak A (input units), from the stimulus plan
    x: Any                       # captured output (output units)


@dataclass(frozen=True)
class Level:
    """One level of a sweep: the measurement, or the error code that excluded it."""
    input_peak: float
    level_db: float
    valid: bool
    measurement: nl.HarmonicMeasurement | None = field(repr=False)
    error: dict[str, Any] | None

    def to_dict(self) -> dict[str, Any]:
        return {"input_peak": self.input_peak, "level_db": self.level_db, "valid": self.valid, "error": self.error,
                "measurement": None if self.measurement is None else self.measurement.to_dict()}


@dataclass(frozen=True)
class LevelSweep:
    fs_hz: Any
    f0_hz: Any
    max_order: int
    full_scale: float
    levels: tuple[Level, ...]            # sorted by input_peak
    settings: dict[str, Any]

    @property
    def valid_levels(self) -> tuple[Level, ...]:
        return tuple(lv for lv in self.levels if lv.valid)

    def to_dict(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "fs_hz": str(self.fs_hz),
                "f0_hz": str(self.f0_hz), "max_order": self.max_order, "full_scale": self.full_scale,
                "settings": self.settings, "status": OK, "levels": [lv.to_dict() for lv in self.levels],
                "excluded": [{"input_peak": lv.input_peak, "code": lv.error["code"]} for lv in self.levels
                             if not lv.valid], "content": nl.CONTENT}


def level_sweep(captures: Sequence[LevelCapture], fs: Any, f0: Any, max_order: int, *, noise: Any = None,
                full_scale: float = 1.0, min_level_steps: int | None = None, weighting: str | None = None,
                phase_threshold: float | None = None) -> LevelSweep:
    """measure_harmonics per level, sorted by ``input_peak``. A level whose measurement raises is kept with its
    error code and excluded. LEVEL_SWEEP_INSUFFICIENT if fewer than ``min_level_steps`` levels remain."""
    need, src = nl.setting("measurement_validity", "min_level_steps", min_level_steps)
    if isinstance(need, bool) or not isinstance(need, int) or need < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"min_level_steps must be an integer >= 1, got {need!r}")
    fsc = float(full_scale)
    if not math.isfinite(fsc) or fsc <= 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"full_scale must be finite and > 0, got {full_scale!r}")
    caps = list(captures)
    peaks = []
    for c in caps:
        if not isinstance(c, LevelCapture):
            raise MeasurementError(errors.BAD_ARGUMENT, f"captures must be LevelCapture, got {type(c).__name__}")
        a = float(c.input_peak)
        if not math.isfinite(a) or a <= 0.0:
            raise MeasurementError(errors.BAD_ARGUMENT, f"input_peak must be finite and > 0, got {c.input_peak!r}")
        peaks.append(a)
    if len(set(peaks)) != len(peaks):
        raise MeasurementError(errors.BAD_ARGUMENT, "two captures declare the same input_peak")
    fs_q, f0_q = folding.rational(fs, "sample rate"), folding.rational(f0, "fundamental")
    levels = []
    for a, c in sorted(zip(peaks, caps), key=lambda t: t[0]):
        db = 20.0 * math.log10(a / fsc)
        try:
            m = nl.measure_harmonics(c.x, fs_q, f0_q, max_order, noise=noise, weighting=weighting,
                                     phase_threshold=phase_threshold)
            levels.append(Level(a, db, True, m, None))
        except MeasurementError as e:
            levels.append(Level(a, db, False, None, {"code": e.code, "message": e.message}))
    valid = sum(lv.valid for lv in levels)
    if valid < need:
        raise MeasurementError(LEVEL_SWEEP_INSUFFICIENT, f"{valid} valid levels; at least {need} are required",
                               valid=valid, min_level_steps=need,
                               excluded=[{"input_peak": lv.input_peak, "code": lv.error["code"]} for lv in levels
                                         if not lv.valid])
    return LevelSweep(fs_q, f0_q, int(max_order), fsc, tuple(levels),
                      {"min_level_steps": need, "min_level_steps_source": src, "polarity": POLARITY})


# ------------------------------------------------------------------------------ signed cosine coefficients

def signed_coefficients(m: nl.HarmonicMeasurement) -> dict[str, Any]:
    """b_k = Re{c_k exp(-j k arg c_1)} (b_0 = signed DC) for k = 0..K with the Jacobian with respect to the
    lines.py coefficients, or the orders that make it unavailable (collided, at Nyquist, not resolvable)."""
    K = m.plan.max_order
    missing = [{"order": o["order"], "status": o["status"]} for o in m.orders
               if o["order"] not in m.columns
               or o["status"] in (nl.COLLISION_UNRESOLVED, nl.NOT_SEPARATELY_RESOLVABLE, nl.NOT_IDENTIFIABLE)]
    if not m.fundamental_detected or m.columns.get(1, (0, None, 1.0))[1] is None:
        return {"available": False, "reason": "no_fundamental", "orders": missing}
    if missing:
        return {"available": False, "reason": "orders_not_available", "orders": missing}
    theta = m.lines_measurement.theta
    ia1, ib1, s1 = m.columns[1]
    a1, b1 = float(theta[ia1]), s1 * float(theta[ib1])
    amp1 = math.hypot(a1, b1)
    phi1 = math.atan2(b1, a1)
    dphi = np.zeros(theta.size)
    dphi[ia1], dphi[ib1] = -b1 / amp1 ** 2, s1 * a1 / amp1 ** 2
    b = np.zeros(K + 1)
    J = np.zeros((K + 1, theta.size))
    ia0 = m.columns[0][0]
    b[0] = float(theta[ia0])
    J[0, ia0] = 1.0
    for k in range(1, K + 1):
        ia, ib, s = m.columns[k]
        ak, bk = float(theta[ia]), s * float(theta[ib])
        ck, sk = math.cos(k * phi1), math.sin(k * phi1)
        b[k] = ak * ck + bk * sk
        J[k, ia] += ck
        J[k, ib] += s * sk
        J[k] += k * (bk * ck - ak * sk) * dphi
    cov = J @ m.lines_measurement.covariance @ J.T
    return {"available": True, "b": b, "covariance": 0.5 * (cov + cov.T)}


def _chebyshev(t: np.ndarray, K: int) -> np.ndarray:
    """T_k(t) for k = 0..K on |t| <= 1, rows = abscissae (T_k(cos u) = cos k u)."""
    u = np.arccos(np.clip(t, -1.0, 1.0))
    return np.cos(np.outer(u, np.arange(K + 1)))


def _floor_rel(m: nl.HarmonicMeasurement) -> float:
    return float(m.numerical_floor)


# ----------------------------------------------------------------------------------------- memory tests

@dataclass(frozen=True)
class MemoryTest:
    status: str                  # memory_detected | memory_not_detected | memory_not_tested
    reason: str | None
    phase: dict[str, Any]
    level: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "status": self.status,
                "statuses": sorted({self.status, self.phase["status"], self.level["status"]}),
                "reason": self.reason, "phase": self.phase, "level": self.level,
                "note": "'memory_not_detected' is the absence of evidence in these two tests, not a statement "
                        "that the device is memoryless; neither test compares two drive frequencies",
                "content": nl.CONTENT}


def _alpha(key: str, override: float | None, sweep: LevelSweep) -> tuple[float, str]:
    if override is None:
        try:
            v, src = nl.setting("measurement_validity", key, None)
        except KeyError:
            m = sweep.valid_levels[0].measurement
            v = m.lines_measurement.settings["false_alarm_probability"]
            src = "provisional: reuses measurement_validity.lines.false_alarm_probability"
    else:
        v, src = override, "argument"
    v = float(v)
    if not 0.0 < v < 1.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"{key} must be in (0, 1), got {v!r}")
    return v, src


def _tail_p(z: float, nu: float) -> float:
    if z <= 0.0:
        return 1.0
    if not math.isfinite(z):
        return 0.0
    return float(2.0 * stats.t.sf(z, nu)) if math.isfinite(nu) else float(2.0 * stats.norm.sf(z))


def memory_tests(sweep: LevelSweep, *, truncation_bound: float | None = None, alias_floor_rad: float = 0.0,
                 phase_alpha: float | None = None, level_alpha: float | None = None, x_fraction: float = 0.95,
                 points: int = 65) -> MemoryTest:
    """The two memory tests of plan N5.6 as specified in interface spec section 3.

    (i) Phase: every meaningful psi_k (k >= 2) lies within its uncertainty of {0, pi}, after a floor made of the
        numerical accuracy of the solution and the caller's ``alias_floor_rad`` (the phase error that folded
        orders of the declared plan can cause; 0 if none is declared).
    (ii) Level consistency: the Chebyshev inversions of adjacent levels agree on the smaller level's range within
        2 * ``truncation_bound`` (output units; the caller's bound on sum_{k>K} |b_k| at every level) plus the
        numerical floor and the uncertainty. The analyser cannot bound the truncation itself, so without a
        declared bound this test is 'memory_not_tested'.
    Overall: 'memory_detected' if either test detects; 'memory_not_detected' only if both ran and neither
    detected; otherwise 'memory_not_tested' with the reason."""
    if not isinstance(sweep, LevelSweep):
        raise MeasurementError(errors.BAD_ARGUMENT, "memory_tests needs a LevelSweep")
    af = float(alias_floor_rad)
    if not math.isfinite(af) or af < 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, "alias_floor_rad must be finite and >= 0")
    if not 0.0 < float(x_fraction) <= 1.0 or isinstance(points, bool) or not isinstance(points, int) or points < 2:
        raise MeasurementError(errors.BAD_ARGUMENT, "x_fraction must be in (0, 1] and points an integer >= 2")
    levels = sweep.valid_levels
    a_ph, a_ph_src = _alpha("memory_phase_false_alarm_probability", phase_alpha, sweep)
    a_lv, a_lv_src = _alpha("memory_level_false_alarm_probability", level_alpha, sweep)

    # (i) relative-phase test
    worst: dict[str, Any] | None = None
    tested, p_min = 0, 1.0
    for lv in levels:
        m = lv.measurement
        nu = float(m.lines_measurement.noise["dof"])
        amp1 = float(m.orders[1]["amplitude"])
        for o in m.orders[2:]:
            if o["phase_status"] != OK:
                continue
            tested += 1
            psi = float(o["relative_phase_rad"])
            dist = min(abs(psi), math.pi - abs(psi))
            floor = _floor_rel(m) * (1.0 / o["amplitude"] + o["order"] / amp1) + af
            excess = max(0.0, dist - floor)
            u = float(o["u_relative_phase_rad"])
            z = (excess / u) if u > 0.0 else (math.inf if excess > 0.0 else 0.0)
            p = _tail_p(z, nu)
            if worst is None or z > worst["statistic"]:
                worst = {"statistic": z, "input_peak": lv.input_peak, "order": o["order"],
                         "distance_rad": dist, "floor_rad": floor, "u_relative_phase_rad": u}
            p_min = min(p_min, p)
    if tested:
        p_ph = min(1.0, tested * p_min)
        phase = {"status": MEMORY_DETECTED if p_ph < a_ph else MEMORY_NOT_DETECTED, "reason": None,
                 "statistic": worst["statistic"], "p_value": p_ph, "alpha": a_ph, "alpha_source": a_ph_src,
                 "phases_tested": tested, "multiplicity": "Bonferroni over the tested phases", "worst": worst,
                 "alias_floor_rad": af, "uncertainty": UNCERTAINTY_NOTE}
    else:
        phase = {"status": MEMORY_NOT_TESTED, "reason": "no meaningful relative phase of an order >= 2",
                 "statistic": None, "p_value": None, "alpha": a_ph, "alpha_source": a_ph_src, "phases_tested": 0,
                 "alias_floor_rad": af}

    # (ii) level consistency of the Chebyshev inversion
    level: dict[str, Any] = {"status": MEMORY_NOT_TESTED, "reason": None, "statistic": None, "p_value": None,
                             "alpha": a_lv, "alpha_source": a_lv_src, "truncation_bound": truncation_bound,
                             "pairs_tested": 0}
    coeffs = [signed_coefficients(lv.measurement) for lv in levels]
    if truncation_bound is None:
        level["reason"] = "no truncation bound declared: the analyser cannot bound sum_{k>K} |b_k|"
    elif not math.isfinite(float(truncation_bound)) or float(truncation_bound) < 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, "truncation_bound must be finite and >= 0")
    elif len(levels) < 2:
        level["reason"] = "fewer than two valid levels"
    elif not all(c["available"] for c in coeffs):
        level["reason"] = "orders_not_available"
        level["orders"] = [c.get("orders") for c in coeffs if not c["available"]]
    else:
        K = sweep.max_order
        tb = float(truncation_bound)
        z_max, p_min, w = 0.0, 1.0, None
        for i in range(len(levels) - 1):
            lo, hi = levels[i], levels[i + 1]
            x = np.linspace(-1.0, 1.0, points) * float(x_fraction) * lo.input_peak
            t_lo, t_hi = _chebyshev(x / lo.input_peak, K), _chebyshev(x / hi.input_peak, K)
            d = np.abs(t_lo @ coeffs[i]["b"] - t_hi @ coeffs[i + 1]["b"])
            var = (np.einsum("ij,jk,ik->i", t_lo, coeffs[i]["covariance"], t_lo)
                   + np.einsum("ij,jk,ik->i", t_hi, coeffs[i + 1]["covariance"], t_hi))
            allowed = 2.0 * tb + (K + 1) * (_floor_rel(lo.measurement) + _floor_rel(hi.measurement))
            excess = np.maximum(d - allowed, 0.0)
            sd = np.sqrt(np.maximum(var, 0.0))
            with np.errstate(divide="ignore", invalid="ignore"):
                z = np.where(excess > 0.0, excess / sd, 0.0)
            j = int(np.argmax(z))
            nu = min(float(lo.measurement.lines_measurement.noise["dof"]),
                     float(hi.measurement.lines_measurement.noise["dof"]))
            p_min = min(p_min, _tail_p(float(z[j]), nu))
            if w is None or float(z[j]) > z_max:
                z_max = float(z[j])
                w = {"statistic": z_max, "input_peaks": [lo.input_peak, hi.input_peak], "x": float(x[j]),
                     "difference": float(d[j]), "allowed": float(allowed)}
        tests = (len(levels) - 1) * points
        p_lv = min(1.0, tests * p_min)
        level.update({"status": MEMORY_DETECTED if p_lv < a_lv else MEMORY_NOT_DETECTED, "statistic": z_max,
                      "p_value": p_lv, "pairs_tested": len(levels) - 1, "points": points,
                      "multiplicity": "Bonferroni over pairs and abscissae", "worst": w,
                      "uncertainty": UNCERTAINTY_NOTE})

    detected = [n for n, t in (("phase", phase), ("level", level)) if t["status"] == MEMORY_DETECTED]
    if detected:
        return MemoryTest(MEMORY_DETECTED, " and ".join(detected) + " test", phase, level)
    if phase["status"] == MEMORY_NOT_DETECTED and level["status"] == MEMORY_NOT_DETECTED:
        return MemoryTest(MEMORY_NOT_DETECTED, None, phase, level)
    why = "; ".join(f"{n} test: {t['reason']}" for n, t in (("phase", phase), ("level", level))
                    if t["status"] == MEMORY_NOT_TESTED)
    return MemoryTest(MEMORY_NOT_TESTED, why, phase, level)


# ------------------------------------------------------------------------------------------ static curve

@dataclass(frozen=True)
class StaticCurve:
    status: str                              # ok | withheld
    reason: str | None
    input_peak: float | None
    x: tuple[float, ...] | None              # input units
    g: tuple[float, ...] | None              # output units
    u_g: tuple[float, ...] | None
    coefficients: tuple[float, ...] | None   # b_0..b_K, output units
    u_coefficients: tuple[float, ...] | None
    truncation: dict[str, Any] | None
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "status": self.status,
                "statuses": [self.status], "reason": self.reason, "input_peak": self.input_peak,
                "x": None if self.x is None else list(self.x), "g": None if self.g is None else list(self.g),
                "u_g": None if self.u_g is None else list(self.u_g),
                "coefficients": None if self.coefficients is None else list(self.coefficients),
                "u_coefficients": None if self.u_coefficients is None else list(self.u_coefficients),
                "truncation": self.truncation, "polarity": POLARITY, "uncertainty": UNCERTAINTY_NOTE,
                "units": {"x": "input units", "g": "output units"}, **self.details, "content": nl.CONTENT}


def _withheld(reason: str, **details: Any) -> StaticCurve:
    return StaticCurve(WITHHELD, reason, None, None, None, None, None, None, None, details)


def static_curve(sweep: LevelSweep, memory: MemoryTest, *, x_fraction: float = 0.95, points: int = 257,
                 level: int | None = None) -> StaticCurve:
    """g(x) = sum_{k<=K} b_k(A) T_k(x / A) on |x| <= x_fraction * A at ``points`` abscissae, from one level
    (``level`` indexes the valid levels; default: the highest, which spans the widest range). Withheld, with the
    reason, unless ``memory.status == 'memory_not_detected'``."""
    if not isinstance(sweep, LevelSweep) or not isinstance(memory, MemoryTest):
        raise MeasurementError(errors.BAD_ARGUMENT, "static_curve needs a LevelSweep and its MemoryTest")
    if not 0.0 < float(x_fraction) <= 1.0 or isinstance(points, bool) or not isinstance(points, int) or points < 2:
        raise MeasurementError(errors.BAD_ARGUMENT, "x_fraction must be in (0, 1] and points an integer >= 2")
    levels = sweep.valid_levels
    idx = len(levels) - 1 if level is None else level
    if isinstance(idx, bool) or not isinstance(idx, int) or not 0 <= idx < len(levels):
        raise MeasurementError(errors.BAD_ARGUMENT, f"level must index the {len(levels)} valid levels")
    if memory.status != MEMORY_NOT_DETECTED:
        return _withheld(memory.status, memory_reason=memory.reason)
    lv = levels[idx]
    c = signed_coefficients(lv.measurement)
    if not c["available"]:
        return _withheld(c["reason"], orders=c["orders"])
    K = sweep.max_order
    x = np.linspace(-1.0, 1.0, points) * float(x_fraction) * lv.input_peak
    T = _chebyshev(x / lv.input_peak, K)
    g = T @ c["b"]
    u_g = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", T, c["covariance"], T), 0.0))
    last = [k for k in (K - 1, K) if k >= 0]
    trunc = {"status": "not_bounded", "last_orders": [{"order": k, "coefficient": float(c["b"][k])} for k in last],
             "note": "sum_{k>K} |b_k| is a property of the device model; the analyser does not certify it"}
    return StaticCurve(OK, None, lv.input_peak, tuple(map(float, x)), tuple(map(float, g)), tuple(map(float, u_g)),
                       tuple(map(float, c["b"])),
                       tuple(float(v) for v in np.sqrt(np.maximum(np.diag(c["covariance"]), 0.0))), trunc,
                       {"max_order": K, "x_fraction": float(x_fraction), "level_db": lv.level_db})


# ------------------------------------------------------------------------------------------- compression

def fritsch_carlson_slopes(x: Sequence[float], y: Sequence[float]) -> list[float]:
    """Node slopes of the monotone cubic Hermite interpolant (Fritsch and Carlson 1980): secants d_i; interior
    slope the mean of the adjacent secants, 0 where they differ in sign or one is 0; end slopes the end secants;
    then, for i ascending, with a = m_i / d_i and b = m_{i+1} / d_i, if a^2 + b^2 > 9 both are scaled by
    3 / sqrt(a^2 + b^2)."""
    n = len(x)
    d = [(y[i + 1] - y[i]) / (x[i + 1] - x[i]) for i in range(n - 1)]
    m = [d[0]] + [0.0 if d[i - 1] * d[i] <= 0.0 else 0.5 * (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]
    for i in range(n - 1):
        if d[i] == 0.0:
            m[i] = m[i + 1] = 0.0
            continue
        a, b = m[i] / d[i], m[i + 1] / d[i]
        s = a * a + b * b
        if s > 9.0:
            tau = 3.0 / math.sqrt(s)
            m[i], m[i + 1] = tau * a * d[i], tau * b * d[i]
    return m


def _hermite(x0: float, x1: float, y0: float, y1: float, m0: float, m1: float, x: float) -> float:
    h = x1 - x0
    t = (x - x0) / h
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * y0 + (t ** 3 - 2 * t ** 2 + t) * h * m0
            + (-2 * t ** 3 + 3 * t ** 2) * y1 + (t ** 3 - t ** 2) * h * m1)


@dataclass(frozen=True)
class Compression:
    status: str                       # ok | not_reached | level_dependence_non_monotonic
    compression_db: float
    compression_point: dict[str, Any] | None
    levels: tuple[dict[str, Any], ...]
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "status": self.status,
                "statuses": [self.status], "compression_db": self.compression_db,
                "compression_point": self.compression_point, "levels": list(self.levels),
                "uncertainty": UNCERTAINTY_NOTE, **self.details, "content": nl.CONTENT}


def compression(sweep: LevelSweep, *, compression_db: float = 1.0) -> Compression:
    """G(A) = |c_1(A)| / A relative to the lowest valid level, ``gain_db`` per level with its interval, the DC
    shift b_0(A) - b_0(A_min), and the input level at which the gain has fallen by ``compression_db`` (the 1 dB
    point), from the Fritsch-Carlson monotone cubic of gain_db against level_db.

    Status 'ok' (the point is given), 'not_reached' (the gain never falls that far in the sweep) or
    'level_dependence_non_monotonic' (the gain both rises and falls beyond its uncertainty; no point is given).
    Compression is a measured property; nothing here ranks one curve above another."""
    if not isinstance(sweep, LevelSweep):
        raise MeasurementError(errors.BAD_ARGUMENT, "compression needs a LevelSweep")
    target = float(compression_db)
    if not math.isfinite(target) or target <= 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"compression_db must be finite and > 0, got {target!r}")
    levels = sweep.valid_levels
    ref = levels[0]
    k_db = 20.0 / math.log(10.0)

    def gain(lv: Level) -> tuple[float, float, float]:
        o = lv.measurement.orders[1]
        return float(o["amplitude"]) / lv.input_peak, float(o["u_amplitude"]) / float(o["amplitude"]), \
            _floor_rel(lv.measurement) / float(o["amplitude"])

    g_ref, r_ref, f_ref = gain(ref)
    dc_ref = float(ref.measurement.orders[0]["signed_value"])
    u_dc_ref = float(ref.measurement.orders[0]["u_amplitude"])
    rows, xs, ys, tol = [], [], [], []
    for lv in levels:
        g, r, f = gain(lv)
        m = lv.measurement
        level_ci = float(m.lines_measurement.settings["ci_level"])
        nu = float(m.lines_measurement.noise["dof"])
        q = float(stats.t.ppf(0.5 + level_ci / 2.0, nu))
        gdb = k_db * math.log(g / g_ref)
        u = 0.0 if lv is ref else k_db * math.hypot(r, r_ref)
        dc = float(m.orders[0]["signed_value"])
        rows.append({"input_peak": lv.input_peak, "level_db": lv.level_db, "gain": g, "relative_gain": g / g_ref,
                     "gain_db": gdb, "u_gain_db": u,
                     "gain_db_interval": {"level": level_ci, "low": gdb - q * u, "high": gdb + q * u,
                                          "method": "delta (t, nu)"},
                     "dc_shift": dc - dc_ref,
                     "u_dc_shift": 0.0 if lv is ref else math.hypot(float(m.orders[0]["u_amplitude"]), u_dc_ref)})
        xs.append(lv.level_db)
        ys.append(gdb)
        tol.append(q * u + k_db * (f + f_ref))
    details = {"reference_level": {"input_peak": ref.input_peak, "level_db": ref.level_db, "gain": g_ref},
               "interpolation": "Fritsch-Carlson monotone cubic of gain_db against level_db",
               "full_scale": sweep.full_scale}
    rises = any(ys[i + 1] - ys[i] > tol[i] + tol[i + 1] for i in range(len(ys) - 1))
    falls = any(ys[i] - ys[i + 1] > tol[i] + tol[i + 1] for i in range(len(ys) - 1))
    if rises and falls:
        return Compression(NON_MONOTONIC, target, None, tuple(rows),
                           {**details, "reason": "the gain rises and falls beyond its uncertainty"})
    hit = next((i for i in range(1, len(ys)) if ys[i] <= -target), None)
    if hit is None or len(ys) < 2:
        return Compression(NOT_REACHED, target, None, tuple(rows),
                           {**details, "reason": f"the gain does not fall by {target} dB within the sweep"})
    slopes = fritsch_carlson_slopes(xs, ys)
    i = hit - 1

    def f(x: float) -> float:
        return _hermite(xs[i], xs[i + 1], ys[i], ys[i + 1], slopes[i], slopes[i + 1], x) + target

    root = xs[i + 1] if f(xs[i + 1]) == 0.0 else float(optimize.brentq(f, xs[i], xs[i + 1], xtol=1e-15,
                                                                      rtol=8.9e-16))
    point = {"input_level_db": root, "input_peak": sweep.full_scale * 10.0 ** (root / 20.0),
             "bracket_level_db": [xs[i], xs[i + 1]], "interval": None, "interval_status": WITHHELD,
             "interval_reason": "the interval of the interpolated point is not validated (criterion A5(b) not run)"}
    return Compression(OK, target, point, tuple(rows), details)
