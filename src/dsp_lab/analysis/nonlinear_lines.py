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

Not implemented in this increment: thd_plus_noise (criterion A3).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

import numpy as np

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
    "floor_plus_margin": "registered (plan N5.3): floor * 10^(margin_db / 20)",
    "additive_union": "proposed (pre-registration R3-2), not adopted: B + s * sqrt(2 ln(M / alpha_capture))",
}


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


def claim_threshold(bias_floor: float, sigma: float, lines: int, *, rule: str = "floor_plus_margin",
                    margin_db: float | None = None, alpha_capture: float | None = None) -> dict[str, Any]:
    """Amplitude above which a line may be claimed, in the units of ``bias_floor`` and ``sigma``.

    ``rule='floor_plus_margin'`` (default; the registered rule of plan N5.3): bias_floor * 10^(margin_db / 20).
    ``rule='additive_union'`` (PROPOSED in pre-registration R3-2, not adopted; never selected implicitly):
    bias_floor + sigma * sqrt(2 ln(lines / alpha_capture)), with bias_floor the summed certified bias floors B,
    sigma the standard deviation s of the line estimate and ``lines`` the number M of lines tested in the capture.
    A pure formula: measure_harmonics does not use it (detection there is the lines.py statistic)."""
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
        rec.update({"alpha_capture": alpha, "alpha_source": src, "sigma_factor": factor,
                    "threshold": b + s * factor})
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
