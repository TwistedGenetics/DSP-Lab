"""Harmonic lines of a device driven by one sine (M2.5; interface spec section 1; criteria A1, A2).

Normative text: docs/M2_5_PRODUCTION_INTERFACE_SPEC.md sections 0 and 1 and docs/M2_5_PRODUCTION_INCREMENT_1.md
(committed before this module). It measures; it never judges. No record holds a verdict, and distortion is reported
as a measurement: an intentional characteristic (saturation, bit reduction, deliberate aliasing) is never labelled
by this module (Heritage DSP Protection Policy). dsp_lab.reference, dsp_lab.runner and dsp_lab.signals are never
imported.

Conventions (contracts C3, C16, C17). The output is y[n] = sum_k Re{c_k exp(j 2 pi k f0 n / fs)} + e[n], frame
origin n = 0 at the first analysed sample. c_k is the cosine-phase complex amplitude of the UNFOLDED order k, |c_k|
its peak amplitude in output units, arg c_k its phase in radians at n = 0. Order 0 (DC) is real and signed. Where
k f0 folds with a negative residual the sampled line is conj(c_k); the measured line is conjugated back and the
off-diagonal of its covariance changes sign. psi_k = wrap(arg c_k - k arg c_1) to (-pi, pi]. Contract C21 (end time
of a sampled truncation) is not used here: a steady-state line has no truncation model, and the start-time
extension is not adopted.

Shared primitives: folds and collisions come from dsp_lab.analysis.folding and every line from ONE call of
dsp_lab.analysis.lines.measure (revision 1). For a coherent plan the weighting defaults to 'rectangular', for which
the least-squares solution is the exact DFT bin of each line (plan N5.2); otherwise the configured weighting.

What a fold means here: the plan states where each REQUESTED order is observed. Nothing measured is classified as
aliasing. Orders that share one observed frequency are reported 'collision_unresolved' with the contributors and no
attribution, because one steady-state line cannot separate them.

thd_plus_noise (increment 2, docs/M2_5_PRODUCTION_INCREMENT_2.md section 3) is implemented for coherent plans; its
interval and validity decision are computed but not validated (criterion A3 is statistical and deferred).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

import numpy as np
from scipy import stats

from dsp_lab import config, errors
from dsp_lab.analysis import folding
from dsp_lab.analysis import lines as lines_mod
from dsp_lab.errors import MeasurementError

METHOD_ID = "nonlinear.harmonic-lines"
METHOD_REVISION = 1

# Proposed codes of interface spec 0.1, not yet registered in dsp_lab.errors (protected file).
NONLINEAR_PLAN_INFEASIBLE = "NONLINEAR_PLAN_INFEASIBLE"

# Statuses (interface spec 0.2).
OK = "ok"
COLLISION_UNRESOLVED = "collision_unresolved"
BELOW_NOISE_FLOOR = "below_noise_floor"
NOT_SEPARATELY_RESOLVABLE = "not_separately_resolvable"
NOT_IDENTIFIABLE = "not_identifiable"
PHASE_NOT_MEANINGFUL = "phase_not_meaningful"
PHASE_UNDEFINED_NO_FUNDAMENTAL = "phase_undefined_no_fundamental"
ESTIMATE = "estimate"
WITHHELD = "withheld"

CONTENT = "measurement only: no acceptance verdict"

#: Settings that no released configuration holds yet (plan N8). Used only when the keyword argument is None and
#: the active configuration has no such key. Every value is cited or provisional; none is tuned on data.
PROVISIONAL_SETTINGS: dict[str, tuple[Any, str]] = {
    "phase_threshold": (1e-4, "contract C3: a phase is meaningful where |c_k| >= 1e-4 |c_1|"),
    "leakage_margin_db": (6.0, "plan N5.3 / N8 (registered 'floor + 6 dB' rule)"),
    "alpha_capture": (1e-3, "pre-registration R2-2(i): per-capture false-claim design target"),
    "min_level_steps": (3, "provisional: the fewest levels for which a monotone cubic differs from a line"),
}

THRESHOLD_RULES = {
    "floor_plus_margin": "superseded (plan N5.3; kept by name): floor * 10^(margin_db / 20)",
    "additive_union": "adopted (pre-registration Revision 4, R4-2): B + s * sqrt(2 ln(M / alpha_capture))",
}
#: The rule used when none is named (pre-registration Revision 4, R4-2; before that revision: 'floor_plus_margin').
DEFAULT_THRESHOLD_RULE = "additive_union"
DETECTION_LIMIT_PROBABILITY = 0.9      # A_90 of R4-2: the amplitude claimed with probability 0.9


def setting(section: str, key: str, override: Any = None) -> tuple[Any, str]:
    """(value, source) of a nonlinear setting: the argument, else the active configuration, else
    PROVISIONAL_SETTINGS."""
    if override is not None:
        return override, "argument"
    c = config.active()
    try:
        return c.get(section, "nonlinear", key), f"configuration {c.version}: {section}.nonlinear.{key}"
    except MeasurementError:
        value, source = PROVISIONAL_SETTINGS[key]
        return value, f"module default ({source})"


def detection_limit_factor(sigma_factor: float, probability: float) -> float:
    """a / s at which a line of amplitude a (unknown phase, circular Gaussian error of standard deviation s per
    component, no bias) exceeds the threshold ``sigma_factor`` * s with the given probability: the root of
    P(chi-square(2, non-centrality (a/s)^2) > sigma_factor^2) = probability (the Marcum-Q function Q_1)."""
    t2, p = float(sigma_factor) ** 2, float(probability)
    if not (math.isfinite(t2) and t2 > 0.0) or not math.exp(-t2 / 2.0) < p < 1.0:
        raise MeasurementError(errors.BAD_ARGUMENT, "need sigma_factor > 0 and exp(-sigma_factor^2 / 2) < "
                                                    f"probability < 1, got ({sigma_factor!r}, {probability!r})")
    lo, hi = 0.0, math.sqrt(t2) + 40.0
    for _ in range(200):                                     # bisection: the survival function increases with a/s
        mid = 0.5 * (lo + hi)
        if float(stats.ncx2.sf(t2, 2, mid * mid)) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def claim_threshold(bias_floor: float, sigma: float, lines: int, *, rule: str = DEFAULT_THRESHOLD_RULE,
                    margin_db: float | None = None, alpha_capture: float | None = None) -> dict[str, Any]:
    """Amplitude above which a line may be claimed, in the units of ``bias_floor`` and ``sigma``.

    ``rule='additive_union'`` (default; adopted by pre-registration Revision 4, R4-2):
    bias_floor + sigma * sqrt(2 ln(lines / alpha_capture)), with bias_floor the summed certified bias floors B,
    sigma the standard deviation s of one component of the line estimate and ``lines`` the number M of lines
    tested in the capture. The record also gives ``detection_limit_90`` = B + s sqrt(lambda), lambda the
    non-centrality at which a chi-square variable with 2 degrees of freedom exceeds the squared factor with
    probability 0.9 (reported with every non-claim).
    ``rule='floor_plus_margin'`` (the earlier rule of plan N5.3, superseded; available by name only):
    bias_floor * 10^(margin_db / 20).
    A pure formula: measure_harmonics does not use it (its 'detection' field is the lines.py statistic)."""
    if rule not in THRESHOLD_RULES:
        raise MeasurementError(errors.BAD_ARGUMENT, f"unknown threshold rule {rule!r}; one of "
                                                    f"{sorted(THRESHOLD_RULES)}")
    b, s = float(bias_floor), float(sigma)
    if not (math.isfinite(b) and math.isfinite(s)) or b < 0.0 or s < 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, "bias_floor and sigma must be finite and >= 0")
    if isinstance(lines, bool) or not isinstance(lines, int) or lines < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, f"lines must be an integer >= 1, got {lines!r}")
    rec: dict[str, Any] = {"rule": rule, "rule_status": THRESHOLD_RULES[rule], "bias_floor": b, "sigma": s,
                           "lines": lines}
    if rule == "floor_plus_margin":
        margin, src = setting("measurement_validity", "leakage_margin_db", margin_db)
        margin = float(margin)
        if not math.isfinite(margin) or margin < 0.0:
            raise MeasurementError(errors.BAD_ARGUMENT, f"margin_db must be finite and >= 0, got {margin!r}")
        rec.update({"margin_db": margin, "margin_source": src, "threshold": b * 10.0 ** (margin / 20.0)})
    else:
        alpha, src = setting("measurement_validity", "alpha_capture", alpha_capture)
        alpha = float(alpha)
        if not 0.0 < alpha < 1.0:
            raise MeasurementError(errors.BAD_ARGUMENT, f"alpha_capture must be in (0, 1), got {alpha!r}")
        factor = math.sqrt(2.0 * math.log(lines / alpha))
        limit = detection_limit_factor(factor, DETECTION_LIMIT_PROBABILITY)
        rec.update({"alpha_capture": alpha, "alpha_source": src, "sigma_factor": factor,
                    "threshold": b + s * factor, "detection_limit_probability": DETECTION_LIMIT_PROBABILITY,
                    "detection_limit_sigma_factor": limit, "detection_limit_90": b + s * limit})
    return rec


# ------------------------------------------------------------------------------------------------- the plan

@dataclass(frozen=True)
class HarmonicOrder:
    """One requested order of the plan."""
    order: int                    # k >= 0
    frequency_hz: Fraction        # k f0 (unfolded)
    observed_hz: Fraction         # where the sampled line of this order is observed
    kind: str                     # "dc" | "interior" | "nyquist" (of the observed line)
    conjugated: bool              # the fold conjugates (interior line, residual < 0)
    m: int                        # folding multiple: observed = |k f0 - m fs|
    collision_group: int | None   # index into HarmonicPlan.collisions, or None


@dataclass(frozen=True)
class HarmonicPlan:
    f0_hz: Fraction
    fs_hz: Fraction
    n: int
    max_order: int
    coherent: bool                               # f0 n / fs is an integer
    orders: tuple[HarmonicOrder, ...]
    collisions: tuple[tuple[int, ...], ...]      # groups of orders observed at one frequency

    def to_dict(self) -> dict[str, Any]:
        return {"f0_hz": str(self.f0_hz), "fs_hz": str(self.fs_hz), "n": self.n, "max_order": self.max_order,
                "coherent": self.coherent, "collisions": [list(g) for g in self.collisions],
                "orders": [{"order": o.order, "frequency_hz": str(o.frequency_hz),
                            "observed_hz": str(o.observed_hz), "kind": o.kind, "conjugated": o.conjugated,
                            "m": o.m, "collision_group": o.collision_group} for o in self.orders],
                "note": "where each requested order is observed; a plan, not a classification of measured content"}


def _int(v: Any, name: str, minimum: int) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
        raise MeasurementError(errors.BAD_ARGUMENT, f"{name} must be an integer >= {minimum}, got {v!r}")
    return v


def _folded(f0: Fraction, fs: Fraction, max_order: int) -> list[folding.Line]:
    """Observed lines of the orders 0..K (unit amplitudes: only the structure is used)."""
    return folding.lines(folding.harmonics(f0, [1.0] * (max_order + 1), start=0), fs)


def _order_of(origin: str) -> int:
    return int(origin.rsplit(" ", 1)[1])


def harmonic_plan(f0: Any, fs: Any, n: int, max_order: int, *, require_coherent: bool = True) -> HarmonicPlan:
    """Alias-aware plan of the orders 0..max_order of f0 in an n-sample record at fs (exact rationals, Hz).

    Raises NONLINEAR_PLAN_INFEASIBLE if order 1 shares its observed frequency with another requested order, or if
    the plan is not coherent while ``require_coherent``."""
    f0 = folding.rational(f0, "fundamental")
    fs = folding.rational(fs, "sample rate")
    if fs <= 0 or f0 <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"f0 and fs must be positive, got f0 = {f0}, fs = {fs}")
    n = _int(n, "n", 1)
    max_order = _int(max_order, "max_order", 1)
    coherent = (f0 * n / fs).denominator == 1
    if require_coherent and not coherent:
        raise MeasurementError(NONLINEAR_PLAN_INFEASIBLE, f"f0 n / fs = {f0 * n / fs} is not an integer: the plan "
                                                          "is not coherent", f0_hz=str(f0), fs_hz=str(fs), n=n)
    observed = _folded(f0, fs, max_order)
    groups = tuple(tuple(sorted(_order_of(c["origin"]) for c in ln.contributions))
                   for ln in observed if ln.collision)
    # the same structure from the closed-form primitive (orders >= 1), as a consistency condition
    pairs = {(a, b) for g in groups for i, a in enumerate(g) for b in g[i + 1:] if a >= 1}
    if pairs != set(folding.harmonic_collisions(f0, fs, max_order)["coincident"]):
        raise MeasurementError(errors.BAD_ARGUMENT, "folding.lines and folding.harmonic_collisions disagree")
    group_of = {k: gi for gi, g in enumerate(groups) for k in g}
    orders: dict[int, HarmonicOrder] = {}
    for ln in observed:
        for c in ln.contributions:
            k = _order_of(c["origin"])
            orders[k] = HarmonicOrder(k, c["frequency_hz"], ln.observed, ln.kind, bool(c["conjugated"]), int(c["m"]),
                                      group_of.get(k))
    if 1 in group_of:
        raise MeasurementError(NONLINEAR_PLAN_INFEASIBLE, f"order 1 is observed at {orders[1].observed_hz} Hz "
                                                          f"together with orders {list(groups[group_of[1]])}",
                               collision=list(groups[group_of[1]]))
    return HarmonicPlan(f0, fs, n, max_order, coherent, tuple(orders[k] for k in range(max_order + 1)), groups)


# ------------------------------------------------------------------------------------------ the measurement

@dataclass(frozen=True)
class HarmonicMeasurement:
    """Measurement record (no verdict). ``orders[k]`` is the record of order k (spec section 1)."""
    plan: HarmonicPlan
    orders: tuple[dict[str, Any], ...]
    status: str
    statuses: tuple[str, ...]
    fundamental_detected: bool
    numerical_floor: float                 # output units: a-priori accuracy of the solution (lines.py record)
    settings: dict[str, Any]
    lines_measurement: lines_mod.LineMeasurement = field(repr=False)
    columns: dict[int, tuple[int, int | None, float]] = field(repr=False)   # order -> (a column, b column, sign)

    def to_dict(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "fs_hz": str(self.plan.fs_hz),
                "n": self.plan.n, "f0_hz": str(self.plan.f0_hz), "settings": self.settings, "status": self.status,
                "statuses": list(self.statuses), "fundamental_detected": self.fundamental_detected,
                "numerical_floor": self.numerical_floor, "plan": self.plan.to_dict(), "orders": list(self.orders),
                "units": {"amplitude": "output units, peak", "phase": "rad, cosine phase at n = 0",
                          "frequency": "Hz"},
                "lines_measurement": self.lines_measurement.summary(), "content": CONTENT}


def _wrap(angle: float) -> float:
    """Wrap to (-pi, pi]."""
    r = math.remainder(angle, 2.0 * math.pi)
    return math.pi if r <= -math.pi else r


def _signal(x: Any) -> np.ndarray:
    a = np.asarray(x, dtype=np.float64)
    if a.ndim != 1:
        raise MeasurementError(errors.BAD_SHAPE, f"signal must be one-dimensional, got {a.ndim} dimensions")
    if not np.all(np.isfinite(a)):
        raise MeasurementError(errors.NON_FINITE, "signal contains non-finite samples")
    return a


def measure_harmonics(x: Any, fs: Any, f0: Any, max_order: int, *, noise: Any = None, weighting: str | None = None,
                      phase_threshold: float | None = None, require_coherent: bool = True,
                      require_fundamental: bool = True) -> HarmonicMeasurement:
    """Lines of the orders 0..max_order of f0 in the capture x (output units), each reported for its unfolded
    order (module docstring). ``noise``: a noise-only capture (otherwise the residual gives sigma^2).

    ``require_fundamental=False`` keeps a capture without a detected fundamental (for example the Chebyshev shaper
    T_3 at full drive): every relative phase then has ``phase_status = 'phase_undefined_no_fundamental'``."""
    x = _signal(x)
    plan = harmonic_plan(f0, fs, int(x.size), max_order, require_coherent=require_coherent)
    thr, thr_source = setting("method_defaults", "phase_threshold", phase_threshold)
    thr = float(thr)
    if not math.isfinite(thr) or thr <= 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"phase_threshold must be finite and > 0, got {thr!r}")
    if weighting is None and plan.coherent:
        weighting = "rectangular"
    observed = _folded(plan.f0_hz, plan.fs_hz, plan.max_order)
    meas = lines_mod.measure(x, plan.fs_hz, lines_mod.requests_from_lines(observed), noise=noise,
                             weighting=weighting)
    index_of = {ln.observed: i for i, ln in enumerate(observed)}
    cols: dict[int, list[int]] = {}
    for c, (li, _) in enumerate(meas.columns):
        cols.setdefault(li, []).append(c)
    theta, cov = meas.theta, meas.covariance
    floor = float(meas.numerical["a_priori_relative_accuracy"]) * float(np.linalg.norm(theta))

    # the fundamental first: every relative phase refers to it
    o1 = plan.orders[1]
    r1 = meas.lines[index_of[o1.observed_hz]]
    fundamental = r1["detection"]["detected"] is True and r1["amplitude"] > floor
    if not fundamental and require_fundamental:
        raise MeasurementError(errors.NO_FUNDAMENTAL, f"the fundamental at {o1.observed_hz} Hz is not detected "
                                                      f"(amplitude {r1['amplitude']:.3g}, p = "
                                                      f"{r1['detection']['p_value']:.3g})",
                               amplitude=r1["amplitude"], numerical_floor=floor)
    phase_ok_1 = fundamental and o1.kind == folding.INTERIOR and r1["resolution"] == lines_mod.RESOLVED
    grad1 = np.zeros(theta.size)
    amp1, phase1 = float(r1["amplitude"]), None
    if o1.kind == folding.INTERIOR and amp1 > 0.0:
        ia, ib = cols[index_of[o1.observed_hz]]
        sgn1 = -1.0 if o1.conjugated else 1.0
        a1, b1 = float(theta[ia]), sgn1 * float(theta[ib])
        phase1 = math.atan2(b1, a1)
        grad1[ia], grad1[ib] = -b1 / amp1 ** 2, sgn1 * a1 / amp1 ** 2

    out: list[dict[str, Any]] = []
    columns: dict[int, tuple[int, int | None, float]] = {}
    for o in plan.orders:
        li = index_of[o.observed_hz]
        r = meas.lines[li]
        rec: dict[str, Any] = {"order": o.order, "frequency_hz": str(o.frequency_hz),
                               "observed_hz": str(o.observed_hz), "kind": o.kind, "conjugated": o.conjugated,
                               "complex_amplitude": None, "amplitude": None, "signed_value": None,
                               "phase_rad": None, "relative_phase_rad": None, "phase_status": PHASE_NOT_MEANINGFUL,
                               "u_amplitude": None, "u_phase_rad": None, "u_relative_phase_rad": None,
                               "amplitude_interval": None, "detection": r["detection"], "status": OK}
        if o.collision_group is not None:
            rec.update({"status": COLLISION_UNRESOLVED,
                        "contributors": list(plan.collisions[o.collision_group]), "attributed_orders": [],
                        "observed_line": {"observed_hz": str(o.observed_hz), "kind": o.kind,
                                          "amplitude": r["amplitude"], "u_amplitude": r["u_amplitude"],
                                          "note": "the coherent sum of the contributors at this frequency"},
                        "peak_amplitude_bounds": None,
                        "peak_amplitude_bounds_status": WITHHELD,
                        "peak_amplitude_bounds_reason": "the folding bounds need the contributors' magnitudes, "
                                                        "which one steady-state line does not give"})
            out.append(rec)
            continue
        low = r["detection"]["detected"] is not True or r["amplitude"] <= floor
        if r["resolution"] != lines_mod.RESOLVED:
            rec["status"] = NOT_SEPARATELY_RESOLVABLE
        elif low:
            rec["status"] = BELOW_NOISE_FLOOR
        if o.kind != folding.INTERIOR:
            ia = cols[li][0]
            signed = float(theta[ia])
            columns[o.order] = (ia, None, 1.0)
            rec.update({"signed_value": signed, "u_amplitude": r["u_amplitude"]})
            if o.order == 0:
                rec.update({"complex_amplitude": [signed, 0.0], "amplitude": abs(signed),
                            "amplitude_interval": r["amplitude_interval"]})
            else:
                # a harmonic folded exactly onto Nyquist: the sampled line holds only |c| cos(arg c)
                rec.update({"status": NOT_IDENTIFIABLE,
                            "status_reason": "an order observed at Nyquist gives only Re(c_k); |c_k| and arg c_k "
                                             "are not identifiable from this capture"})
            out.append(rec)
            continue
        ia, ib = cols[li]
        sgn = -1.0 if o.conjugated else 1.0
        a, b = float(theta[ia]), sgn * float(theta[ib])
        columns[o.order] = (ia, ib, sgn)
        amp = math.hypot(a, b)
        rec.update({"complex_amplitude": [a, b], "amplitude": amp, "u_amplitude": r["u_amplitude"],
                    "u_phase_rad": r["u_phase_rad"], "amplitude_interval": r["amplitude_interval"]})
        if amp > 0.0:
            rec["phase_rad"] = math.atan2(b, a)
        if not fundamental:
            rec["phase_status"] = PHASE_UNDEFINED_NO_FUNDAMENTAL
        elif (phase_ok_1 and phase1 is not None and rec["status"] == OK and amp >= thr * amp1 and amp > 0.0):
            psi = _wrap(rec["phase_rad"] - o.order * phase1)
            g = -o.order * grad1
            g[ia] += -b / amp ** 2
            g[ib] += sgn * a / amp ** 2
            rec.update({"relative_phase_rad": psi, "phase_status": OK,
                        "u_relative_phase_rad": float(math.sqrt(max(float(g @ cov @ g), 0.0)))})
        out.append(rec)

    statuses = sorted({r["status"] for r in out} | {r["phase_status"] for r in out})
    settings = {"phase_threshold": thr, "phase_threshold_source": thr_source,
                "weighting": meas.weighting, "require_coherent": bool(require_coherent),
                "require_fundamental": bool(require_fundamental),
                "phase_convention": "cosine, frame origin n = 0 (C3); psi_k = wrap(arg c_k - k arg c_1) (C17)",
                "configuration": meas.settings["configuration"]}
    return HarmonicMeasurement(plan, tuple(out), meas.status, tuple(statuses), bool(fundamental), floor, settings,
                               meas, columns)


# -------------------------------------------------------------------------------------------------- THD

def thd(measurement: HarmonicMeasurement, max_order: int | None = None) -> dict[str, Any]:
    """Limited-order THD_K = sqrt(sum_{k=2..K} |c_k|^2) / |c_1| (M1 definition; DC excluded; a dimensionless
    amplitude ratio) with its delta-method uncertainty. ``withheld`` (with the reason and the orders) when the
    fundamental or any order 2..K is not available. The full-order value is an estimate only: the analyser cannot
    certify the tail beyond K. A large THD is a measured property, not a fault."""
    if not isinstance(measurement, HarmonicMeasurement):
        raise MeasurementError(errors.BAD_ARGUMENT, "thd needs a HarmonicMeasurement")
    top = measurement.plan.max_order
    K = top if max_order is None else _int(max_order, "max_order", 1)
    if K > top:
        raise MeasurementError(errors.BAD_ARGUMENT, f"max_order = {K} exceeds the measured order {top}")
    used = list(range(2, K + 1))
    rec: dict[str, Any] = {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "max_order": K,
                           "orders_used": used, "dc_excluded": True, "thd_ratio": None, "thd_db": None,
                           "u_thd_ratio": None, "status": OK, "reason": None, "withheld_orders": [],
                           "definition": "sqrt(sum_{k=2..K} |c_k|^2) / |c_1| (amplitude ratio)",
                           "full_order_thd": {"thd_ratio": None, "status": WITHHELD,
                                              "reason": "limited-order THD withheld"},
                           "content": CONTENT}
    orders = measurement.orders
    blocked = [k for k in used if orders[k]["amplitude"] is None
               or orders[k]["status"] in (COLLISION_UNRESOLVED, NOT_SEPARATELY_RESOLVABLE, NOT_IDENTIFIABLE)]
    if not measurement.fundamental_detected or orders[1]["amplitude"] is None:
        rec.update({"status": WITHHELD, "reason": "no_fundamental"})
        return rec
    if blocked:
        rec.update({"status": WITHHELD, "reason": "orders_not_available", "withheld_orders":
                    [{"order": k, "status": orders[k]["status"]} for k in blocked]})
        return rec
    amp1 = float(orders[1]["amplitude"])
    total = math.sqrt(math.fsum(float(orders[k]["amplitude"]) ** 2 for k in used))
    value = total / amp1
    g = np.zeros(measurement.lines_measurement.theta.size)
    theta = measurement.lines_measurement.theta
    for k in [1] + used:
        ia, ib, _ = measurement.columns[k]
        scale = -total / amp1 ** 3 if k == 1 else (1.0 / (total * amp1) if total > 0.0 else 0.0)
        g[ia] += scale * float(theta[ia])
        g[ib] += scale * float(theta[ib])
    u = float(math.sqrt(max(float(g @ measurement.lines_measurement.covariance @ g), 0.0)))
    tail = [k for k in (K - 1, K) if k >= 2]
    rec.update({"thd_ratio": value, "thd_db": 20.0 * math.log10(value) if value > 0.0 else None,
                "u_thd_ratio": u,
                "full_order_thd": {"thd_ratio": value, "status": ESTIMATE,
                                   "tail_indicator": {"orders": tail,
                                                      "amplitudes": [orders[k]["amplitude"] for k in tail]},
                                   "note": "orders above K are not measured; the tail is a property of the "
                                           "device model and is not certified by the analyser"}})
    return rec


# ------------------------------------------------------------------------------------------------ THD+N

#: One-sided level of the noise bound that a noise-subtracted harmonic power must exceed to be 'valid'
#: (plan N5.3; pre-registration R2-2(e): "the one-sided 95 % noise upper bound").
THDN_VALIDITY_LEVEL = 0.95
INTER_HARMONIC_BINS, REFERENCE = "inter_harmonic_bins", "reference"


@dataclass(frozen=True)
class ThdnMeasurement:
    """THD+N record (no verdict). ``values`` holds the fields of interface spec section 1; ``harmonics`` the
    line measurement that gave the fundamental."""
    values: dict[str, Any]
    harmonics: HarmonicMeasurement = field(repr=False)

    def __getitem__(self, key: str) -> Any:
        return self.values[key]

    def to_dict(self) -> dict[str, Any]:
        return dict(self.values)


def _bin_powers(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(P_b, w_b) for b = 0..floor(N/2): one-sided mean-square power per DFT bin (sum = mean square of the
    record) and the number of real noise degrees of freedom of the bin (2 interior, 1 at DC and Nyquist)."""
    n = a.size
    w = np.full(n // 2 + 1, 2.0)
    w[0] = 1.0
    if n % 2 == 0:
        w[-1] = 1.0
    return w * np.abs(np.fft.rfft(a) / n) ** 2, w


def _band_bins(lo: Fraction, hi: Fraction, fs: Fraction, n: int) -> tuple[int, int]:
    """First and last bin b with lo <= b fs / n <= hi (exact; edges inclusive)."""
    return math.ceil(lo * n / fs), math.floor(hi * n / fs)


def thd_plus_noise(x: Any, fs: Any, f0: Any, band_hz: tuple[Any, Any], max_order: int, *, noise: Any = None
                   ) -> ThdnMeasurement:
    """THD+N of a coherent capture in the band ``band_hz`` = (lo, hi) (exact rationals, Hz, edges inclusive), with
    the noise separated from the harmonic power of the orders 2..max_order (plan N5.3; definitions in
    docs/M2_5_PRODUCTION_INCREMENT_2.md section 3).

    Powers are mean squares in output units squared. The counted bins are the band bins except DC and the
    fundamental. The noise level comes from the counted bins that hold no requested order ('inter_harmonic_bins',
    2 degrees of freedom per interior bin) or from ``noise``, a noise-only capture ('reference'). White noise
    only. ``thdn_ratio`` = sqrt(p_band) / (|c_1| / sqrt 2) is the M1 definition (harmonics and noise);
    ``p_harmonic`` = p_band - p_noise_band is 'valid' only above the one-sided 95 % bound of what noise alone
    leaves after the subtraction. The interval and the validity decision are not validated (criterion A3 is
    deferred). A large value is a measured property, not a fault."""
    a = _signal(x)
    fs_q = folding.rational(fs, "sample rate")
    f0_q = folding.rational(f0, "fundamental")
    K = _int(max_order, "max_order", 1)
    if not isinstance(band_hz, (tuple, list)) or len(band_hz) != 2:
        raise MeasurementError(errors.BAD_ARGUMENT, f"band_hz must be (lo, hi), got {band_hz!r}")
    lo, hi = folding.rational(band_hz[0], "band edge"), folding.rational(band_hz[1], "band edge")
    if fs_q <= 0 or f0_q <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"f0 and fs must be positive, got f0 = {f0_q}, fs = {fs_q}")
    if not (0 <= lo < hi and 2 * hi <= fs_q):
        raise MeasurementError(errors.BAD_ARGUMENT, f"band [{lo}, {hi}] Hz must satisfy 0 <= lo < hi <= fs / 2")
    if not (lo <= f0_q and K * f0_q <= hi):
        raise MeasurementError(errors.BAD_ARGUMENT, f"band [{lo}, {hi}] Hz does not contain the orders 1..{K} of "
                                                    f"f0 = {f0_q} Hz", f0_hz=str(f0_q), max_order=K)
    n = int(a.size)
    m = measure_harmonics(a, fs_q, f0_q, K, noise=noise, weighting="rectangular", require_coherent=True)
    cycles = int(f0_q * n / fs_q)
    power, weight = _bin_powers(a)
    b_lo, b_hi = _band_bins(lo, hi, fs_q, n)
    counted = np.zeros(power.size, dtype=bool)
    counted[b_lo:b_hi + 1] = True
    counted[0] = False                          # DC is not distortion or noise (M1 definition)
    counted[cycles] = False                     # the fundamental
    harmonic = np.zeros(power.size, dtype=bool)
    harmonic[[k * cycles for k in range(2, K + 1)]] = True
    noise_bins = counted & ~harmonic
    p_band = float(np.sum(power[counted]))
    w_counted = float(np.sum(weight[counted]))
    amp1 = float(m.orders[1]["amplitude"])
    line_amps = [m.orders[k]["amplitude"] for k in range(2, K + 1)]
    p_lines = None if any(v is None for v in line_amps) else math.fsum(float(v) ** 2 / 2.0 for v in line_amps)
    ratio = math.sqrt(p_band) / (amp1 / math.sqrt(2.0))
    level = float(config.active().method("lines", "ci_level"))
    rec: dict[str, Any] = {
        "method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "fs_hz": str(fs_q), "n": n,
        "f0_hz": str(f0_q), "max_order": K, "band_hz": [str(lo), str(hi)], "band_edges": "inclusive, exact",
        "band_bins": [b_lo, b_hi], "counted_bins": int(np.sum(counted)), "counted_weight": w_counted,
        "excluded_from_band": ["dc", "fundamental"], "p_band": p_band, "p_noise_band": None,
        "noise_source": None, "noise_dof": None, "noise_sigma2": None, "noise_model": "white",
        "p_harmonic": None, "p_harmonic_lines": p_lines,
        "p_harmonic_interval": None, "valid": None, "validity_level": THDN_VALIDITY_LEVEL,
        "noise_excess_upper_bound": None, "p_harmonic_upper_bound": None,
        "fundamental_amplitude": amp1, "thdn_ratio": ratio,
        "thdn_ratio_db": 20.0 * math.log10(ratio) if ratio > 0.0 else None,
        "definition": "thdn_ratio = sqrt(p_band) / (|c_1| / sqrt 2): harmonics 2..K and noise in the band, DC and "
                      "the fundamental excluded (M1 definition); p_harmonic = p_band - p_noise_band",
        "units": {"power": "output units squared (mean square)", "frequency": "Hz", "ratio": "dimensionless"},
        "validation": "interval coverage and validity rate not validated (criterion A3 deferred)",
        "status": OK, "reason": None,
        "settings": {"weighting": "rectangular", "ci_level": level,
                     "configuration": m.settings["configuration"]},
        "content": CONTENT}
    if noise is None:
        source, dof = INTER_HARMONIC_BINS, float(np.sum(weight[noise_bins]))
        sigma2 = n * float(np.sum(power[noise_bins])) / dof if dof > 0 else None
        tested = harmonic
    else:
        r = _signal(noise)
        rp, rw = _bin_powers(r)
        r_lo, r_hi = _band_bins(lo, hi, fs_q, int(r.size))
        sel = np.zeros(rp.size, dtype=bool)
        sel[r_lo:r_hi + 1] = True
        sel[0] = False
        source, dof = REFERENCE, float(np.sum(rw[sel]))
        sigma2 = int(r.size) * float(np.sum(rp[sel])) / dof if dof > 0 else None
        tested = counted
    rec.update({"noise_source": source, "noise_dof": dof})
    w_t = float(np.sum(weight[tested]))
    if sigma2 is None or w_t <= 0:
        rec.update({"status": WITHHELD, "reason": "no_noise_bins_in_band" if sigma2 is None
                    else "no_harmonic_order_requested"})
        if sigma2 is not None:
            rec.update({"noise_sigma2": sigma2, "p_noise_band": sigma2 * w_counted / n,
                        "p_harmonic": p_band - sigma2 * w_counted / n})
        return ThdnMeasurement(rec, m)
    unit = sigma2 / n                                        # noise power per unit weight
    p_noise = unit * w_counted
    p_h = p_band - p_noise
    excess = unit * w_t * (float(stats.f.ppf(THDN_VALIDITY_LEVEL, w_t, dof)) - 1.0)
    valid = bool(p_h > excess)
    lam = max(p_h, 0.0) / unit if unit > 0.0 else 0.0
    se = unit * math.sqrt(2.0 * w_t + 4.0 * lam + 2.0 * w_t * w_t / dof)
    z = float(stats.norm.ppf(0.5 + level / 2.0))
    rec.update({"noise_sigma2": sigma2, "p_noise_band": p_noise, "p_harmonic": p_h, "tested_weight": w_t,
                "noise_excess_upper_bound": excess, "valid": valid,
                "p_harmonic_interval": {"level": level, "low": p_h - z * se, "high": p_h + z * se,
                                        "standard_error": se,
                                        "method": "normal approximation from the moments of the window sums "
                                                  "(non-central chi-square of the tested window, chi-square of "
                                                  "the noise estimate); coverage not validated"},
                "status": OK if valid else BELOW_NOISE_FLOOR})
    if not valid:
        rec.update({"p_harmonic_upper_bound": max(p_h, 0.0) + excess,
                    "p_harmonic_upper_bound_note": "provisional formula: max(p_harmonic, 0) + "
                                                   "noise_excess_upper_bound; not validated",
                    "reason": "p_harmonic does not exceed the one-sided bound of the noise contribution"})
    return ThdnMeasurement(rec, m)
