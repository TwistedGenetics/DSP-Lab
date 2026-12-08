"""Intermodulation products of a device driven by two sines (M2.5; interface spec section 2; criterion A4).

Normative text: docs/M2_5_PRODUCTION_INTERFACE_SPEC.md sections 0 and 2 and docs/M2_5_PRODUCTION_INCREMENT_2.md
(committed before this module). It measures; it never judges. No record holds a verdict, and an intermodulation
product is reported as a measurement: intentional distortion is never labelled by this module (Heritage DSP
Protection Policy). dsp_lab.reference, dsp_lab.runner and dsp_lab.signals are never imported.

Conventions (contracts C3, C16, C17). The output is y[n] = sum Re{c(m1, m2) exp(j 2 pi (m1 f1 + m2 f2) n / fs)} +
e[n], frame origin n = 0 at the first analysed sample. c(m1, m2) is the cosine-phase complex amplitude of the
UNFOLDED product at m1 f1 + m2 f2 >= 0, |c| its peak amplitude in output units. Each conjugate pair is listed once:
positive frequency, or at 0 Hz the label with m1 > 0 (or m1 = 0 and m2 > 0); (0, 0) is DC, real and signed. Where
the product folds with a negative residual the sampled line is conj(c); the measured line is conjugated back and
the off-diagonal of its covariance changes sign. psi = wrap(arg c - m1 arg c(f1) - m2 arg c(f2)) to (-pi, pi].

Shared primitives: folds and collisions come from dsp_lab.analysis.folding and every line from ONE call of
dsp_lab.analysis.lines.measure (revision 1). For a coherent plan the weighting defaults to 'rectangular' (the
exact DFT bin of each line), otherwise the configured weighting.

What a fold means here: the plan states where each REQUESTED product is observed. Nothing measured is classified
as aliasing or as intermodulation: a line that is not a requested product is not examined. Products that share
one observed frequency are reported 'collision_unresolved' with the contributors and no attribution.

Named aggregates (SMPTE, CCIF/DFD, ...) are not formed: the interface specification defines none and claims no
standard conformance. The record says so in ``named_aggregates`` (status 'withheld').
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import folding
from dsp_lab.analysis import lines as lines_mod
from dsp_lab.analysis import nonlinear_lines as nl
from dsp_lab.errors import MeasurementError

METHOD_ID = "nonlinear.imd-products"
METHOD_REVISION = 1

NONLINEAR_PLAN_INFEASIBLE = nl.NONLINEAR_PLAN_INFEASIBLE      # proposed code; a module constant (not in errors.py)

NAMED_AGGREGATES = {"status": nl.WITHHELD, "value": None,
                    "reason": "the interface specification defines no named aggregate (SMPTE, CCIF/DFD, ...) and "
                              "claims no standard conformance; only per-product measurements are reported"}


@dataclass(frozen=True)
class Product:
    """One requested product of the plan."""
    m1: int
    m2: int
    order: int                    # |m1| + |m2|
    label: str                    # for example "2f1-f2"
    frequency_hz: Fraction        # m1 f1 + m2 f2 >= 0 (unfolded)
    observed_hz: Fraction         # where the sampled line of this product is observed
    kind: str                     # "dc" | "interior" | "nyquist" (of the observed line)
    conjugated: bool              # the fold conjugates (interior line, residual < 0)
    m: int                        # folding multiple: observed = |frequency - m fs|
    collision_group: int | None   # index into ProductPlan.collisions, or None


@dataclass(frozen=True)
class ProductPlan:
    f1_hz: Fraction
    f2_hz: Fraction
    fs_hz: Fraction
    n: int
    max_order: int
    coherent: bool                                           # f1 n / fs and f2 n / fs are integers
    products: tuple[Product, ...]                            # sorted by (frequency, order, m1, m2)
    collisions: tuple[tuple[tuple[int, int], ...], ...]      # groups of (m1, m2) observed at one frequency

    def product(self, m1: int, m2: int) -> Product:
        for p in self.products:
            if (p.m1, p.m2) == (m1, m2):
                return p
        raise MeasurementError(errors.BAD_ARGUMENT, f"({m1}, {m2}) is not a product of this plan (each conjugate "
                                                    "pair is listed once, by its non-negative frequency)")

    def to_dict(self) -> dict[str, Any]:
        return {"f1_hz": str(self.f1_hz), "f2_hz": str(self.f2_hz), "fs_hz": str(self.fs_hz), "n": self.n,
                "max_order": self.max_order, "coherent": self.coherent,
                "collisions": [[list(k) for k in g] for g in self.collisions],
                "products": [{"m1": p.m1, "m2": p.m2, "order": p.order, "label": p.label,
                              "frequency_hz": str(p.frequency_hz), "observed_hz": str(p.observed_hz),
                              "kind": p.kind, "conjugated": p.conjugated, "m": p.m,
                              "collision_group": p.collision_group} for p in self.products],
                "note": "where each requested product is observed; a plan, not a classification of measured "
                        "content"}


def product_label(m1: int, m2: int) -> str:
    """Text label of (m1, m2): 'dc', 'f1', '2f1-f2', 'f2-f1', ... (the positive term first)."""
    if (m1, m2) == (0, 0):
        return "dc"
    terms = [(m, name) for m, name in ((m1, "f1"), (m2, "f2")) if m != 0]
    terms.sort(key=lambda t: t[0] < 0)                       # stable: a positive term first
    out = ""
    for i, (m, name) in enumerate(terms):
        sign = "-" if m < 0 else ("+" if i else "")
        out += f"{sign}{'' if abs(m) == 1 else abs(m)}{name}"
    return out


def _is_representative(m1: int, m2: int, freq: Fraction) -> bool:
    if (m1, m2) == (0, 0):
        return True
    return freq > 0 or (freq == 0 and (m1 > 0 or (m1 == 0 and m2 > 0)))


def _key(origin: str) -> tuple[int, int]:
    a, b = origin.split(" ")[1:]
    return int(a), int(b)


def _components(f1: Fraction, f2: Fraction, max_order: int) -> list[folding.Component]:
    out = []
    for m1 in range(-max_order, max_order + 1):
        rest = max_order - abs(m1)
        for m2 in range(-rest, rest + 1):
            freq = m1 * f1 + m2 * f2
            if _is_representative(m1, m2, freq):
                out.append(folding.component(freq, 1.0, f"IMD {m1} {m2}"))
    return out


def product_plan(f1: Any, f2: Any, fs: Any, n: int, max_order: int, *, require_coherent: bool = True
                 ) -> ProductPlan:
    """Alias-aware plan of every product (m1, m2), |m1| + |m2| <= max_order, of two tones f1 and f2 in an n-sample
    record at fs (exact rationals, Hz).

    Raises NONLINEAR_PLAN_INFEASIBLE if a tone is observed together with another requested product, if a tone is
    not observed as an interior line, or if the plan is not coherent while ``require_coherent``."""
    f1 = folding.rational(f1, "f1")
    f2 = folding.rational(f2, "f2")
    fs = folding.rational(fs, "sample rate")
    if fs <= 0 or f1 <= 0 or f2 <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"f1, f2 and fs must be positive, got {f1}, {f2}, {fs}")
    if f1 == f2:
        raise MeasurementError(errors.BAD_ARGUMENT, f"the two tones must differ, got f1 = f2 = {f1}")
    n = nl._int(n, "n", 1)
    max_order = nl._int(max_order, "max_order", 2)
    coherent = (f1 * n / fs).denominator == 1 and (f2 * n / fs).denominator == 1
    if require_coherent and not coherent:
        raise MeasurementError(NONLINEAR_PLAN_INFEASIBLE, f"f1 n / fs = {f1 * n / fs} and f2 n / fs = "
                                                          f"{f2 * n / fs} must be integers: the plan is not "
                                                          "coherent", f1_hz=str(f1), f2_hz=str(f2), n=n)
    observed = folding.lines(_components(f1, f2, max_order), fs)
    groups = tuple(tuple(sorted(_key(c["origin"]) for c in ln.contributions)) for ln in observed if ln.collision)
    group_of = {k: gi for gi, g in enumerate(groups) for k in g}
    products = []
    for ln in observed:
        for c in ln.contributions:
            m1, m2 = _key(c["origin"])
            products.append(Product(m1, m2, abs(m1) + abs(m2), product_label(m1, m2), c["frequency_hz"],
                                    ln.observed, ln.kind, bool(c["conjugated"]), int(c["m"]),
                                    group_of.get((m1, m2))))
    products.sort(key=lambda p: (p.frequency_hz, p.order, p.m1, p.m2))
    plan = ProductPlan(f1, f2, fs, n, max_order, coherent, tuple(products), groups)
    for tone in ((1, 0), (0, 1)):
        p = plan.product(*tone)
        if tone in group_of:
            raise MeasurementError(NONLINEAR_PLAN_INFEASIBLE, f"the tone {p.label} is observed at {p.observed_hz} "
                                                              f"Hz together with {list(groups[group_of[tone]])}",
                                   collision=[list(k) for k in groups[group_of[tone]]])
        if p.kind != folding.INTERIOR:
            raise MeasurementError(NONLINEAR_PLAN_INFEASIBLE, f"the tone {p.label} is observed at {p.kind} "
                                                              f"({p.observed_hz} Hz), not as an interior line")
    return plan


@dataclass(frozen=True)
class ImdMeasurement:
    """Measurement record (no verdict). ``products`` follows the order of ``plan.products``."""
    plan: ProductPlan
    products: tuple[dict[str, Any], ...]
    status: str
    statuses: tuple[str, ...]
    numerical_floor: float                 # output units: a-priori accuracy of the solution (lines.py record)
    settings: dict[str, Any]
    lines_measurement: lines_mod.LineMeasurement = field(repr=False)

    def product(self, m1: int, m2: int) -> dict[str, Any]:
        for r in self.products:
            if (r["m1"], r["m2"]) == (m1, m2):
                return r
        raise MeasurementError(errors.BAD_ARGUMENT, f"({m1}, {m2}) is not a product of this measurement")

    def to_dict(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "fs_hz": str(self.plan.fs_hz),
                "n": self.plan.n, "f1_hz": str(self.plan.f1_hz), "f2_hz": str(self.plan.f2_hz),
                "settings": self.settings, "status": self.status, "statuses": list(self.statuses),
                "numerical_floor": self.numerical_floor, "plan": self.plan.to_dict(),
                "products": list(self.products), "named_aggregates": dict(NAMED_AGGREGATES),
                "units": {"amplitude": "output units, peak", "phase": "rad, cosine phase at n = 0",
                          "frequency": "Hz"},
                "lines_measurement": self.lines_measurement.summary(), "content": nl.CONTENT}


def measure_products(x: Any, fs: Any, f1: Any, f2: Any, max_order: int, *, noise: Any = None,
                     weighting: str | None = None, phase_threshold: float | None = None,
                     require_coherent: bool = True) -> ImdMeasurement:
    """Lines of every product (m1, m2), |m1| + |m2| <= max_order, of the tones f1 and f2 in the capture x (output
    units), each reported for its unfolded product (module docstring). ``noise``: a noise-only capture (otherwise
    the residual gives sigma^2). Raises NO_FUNDAMENTAL if either tone is not detected."""
    x = nl._signal(x)
    plan = product_plan(f1, f2, fs, int(x.size), max_order, require_coherent=require_coherent)
    thr, thr_source = nl.setting("method_defaults", "phase_threshold", phase_threshold)
    thr = float(thr)
    if not math.isfinite(thr) or thr <= 0.0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"phase_threshold must be finite and > 0, got {thr!r}")
    if weighting is None and plan.coherent:
        weighting = "rectangular"
    observed = folding.lines(_components(plan.f1_hz, plan.f2_hz, plan.max_order), plan.fs_hz)
    meas = lines_mod.measure(x, plan.fs_hz, lines_mod.requests_from_lines(observed), noise=noise,
                             weighting=weighting)
    index_of = {ln.observed: i for i, ln in enumerate(observed)}
    cols: dict[int, list[int]] = {}
    for c, (li, _) in enumerate(meas.columns):
        cols.setdefault(li, []).append(c)
    theta, cov = meas.theta, meas.covariance
    floor = float(meas.numerical["a_priori_relative_accuracy"]) * float(np.linalg.norm(theta))

    # the two tones first: every relative phase refers to them
    tones = []
    for key in ((1, 0), (0, 1)):
        p = plan.product(*key)
        r = meas.lines[index_of[p.observed_hz]]
        if r["detection"]["detected"] is not True or r["amplitude"] <= floor:
            raise MeasurementError(errors.NO_FUNDAMENTAL, f"the tone {p.label} at {p.observed_hz} Hz is not "
                                                          f"detected (amplitude {r['amplitude']:.3g}, p = "
                                                          f"{r['detection']['p_value']:.3g})",
                                   tone=p.label, amplitude=r["amplitude"], numerical_floor=floor)
        ia, ib = cols[index_of[p.observed_hz]]
        sgn = -1.0 if p.conjugated else 1.0
        a, b = float(theta[ia]), sgn * float(theta[ib])
        amp = math.hypot(a, b)
        grad = np.zeros(theta.size)
        grad[ia], grad[ib] = -b / amp ** 2, sgn * a / amp ** 2
        tones.append({"amplitude": amp, "phase": math.atan2(b, a), "grad": grad,
                      "resolved": r["resolution"] == lines_mod.RESOLVED})
    t1, t2 = tones
    tone_ref = max(t1["amplitude"], t2["amplitude"])
    tones_ok = t1["resolved"] and t2["resolved"]

    out: list[dict[str, Any]] = []
    for p in plan.products:
        li = index_of[p.observed_hz]
        r = meas.lines[li]
        rec: dict[str, Any] = {"m1": p.m1, "m2": p.m2, "order": p.order, "label": p.label,
                               "frequency_hz": str(p.frequency_hz), "observed_hz": str(p.observed_hz),
                               "kind": p.kind, "conjugated": p.conjugated, "complex_amplitude": None,
                               "amplitude": None, "signed_value": None, "phase_rad": None,
                               "relative_phase_rad": None, "phase_status": nl.PHASE_NOT_MEANINGFUL,
                               "u_amplitude": None, "u_phase_rad": None, "u_relative_phase_rad": None,
                               "amplitude_interval": None, "detection": r["detection"], "status": nl.OK}
        if p.collision_group is not None:
            rec.update({"status": nl.COLLISION_UNRESOLVED,
                        "contributors": [list(k) for k in plan.collisions[p.collision_group]],
                        "attributed_products": [],
                        "observed_line": {"observed_hz": str(p.observed_hz), "kind": p.kind,
                                          "amplitude": r["amplitude"], "u_amplitude": r["u_amplitude"],
                                          "note": "the coherent sum of the contributors at this frequency"},
                        "peak_amplitude_bounds": None,
                        "peak_amplitude_bounds_status": nl.WITHHELD,
                        "peak_amplitude_bounds_reason": "the folding bounds need the contributors' magnitudes, "
                                                        "which one steady-state line does not give"})
            out.append(rec)
            continue
        low = r["detection"]["detected"] is not True or r["amplitude"] <= floor
        if r["resolution"] != lines_mod.RESOLVED:
            rec["status"] = nl.NOT_SEPARATELY_RESOLVABLE
        elif low:
            rec["status"] = nl.BELOW_NOISE_FLOOR
        if p.kind != folding.INTERIOR:
            signed = float(theta[cols[li][0]])
            rec.update({"signed_value": signed, "u_amplitude": r["u_amplitude"]})
            if p.kind == folding.DC:
                rec.update({"complex_amplitude": [signed, 0.0], "amplitude": abs(signed),
                            "amplitude_interval": r["amplitude_interval"]})
            else:
                rec.update({"status": nl.NOT_IDENTIFIABLE,
                            "status_reason": "a product observed at Nyquist gives only Re(c); |c| and arg c are "
                                             "not identifiable from this capture"})
            out.append(rec)
            continue
        ia, ib = cols[li]
        sgn = -1.0 if p.conjugated else 1.0
        a, b = float(theta[ia]), sgn * float(theta[ib])
        amp = math.hypot(a, b)
        rec.update({"complex_amplitude": [a, b], "amplitude": amp, "u_amplitude": r["u_amplitude"],
                    "u_phase_rad": r["u_phase_rad"], "amplitude_interval": r["amplitude_interval"]})
        if amp > 0.0:
            rec["phase_rad"] = math.atan2(b, a)
        if tones_ok and rec["status"] == nl.OK and amp >= thr * tone_ref and amp > 0.0:
            psi = nl._wrap(rec["phase_rad"] - p.m1 * t1["phase"] - p.m2 * t2["phase"])
            g = -p.m1 * t1["grad"] - p.m2 * t2["grad"]
            g[ia] += -b / amp ** 2
            g[ib] += sgn * a / amp ** 2
            rec.update({"relative_phase_rad": psi, "phase_status": nl.OK,
                        "u_relative_phase_rad": float(math.sqrt(max(float(g @ cov @ g), 0.0)))})
        out.append(rec)

    statuses = sorted({r["status"] for r in out} | {r["phase_status"] for r in out})
    settings = {"phase_threshold": thr, "phase_threshold_source": thr_source,
                "phase_threshold_reference": "max(|c(f1)|, |c(f2)|)",
                "weighting": meas.weighting, "require_coherent": bool(require_coherent),
                "phase_convention": "cosine, frame origin n = 0 (C3); psi = wrap(arg c - m1 arg c(f1) - "
                                    "m2 arg c(f2)) (C17)",
                "detection": "unknown-phase statistic of lines.py with its union bound over all requested lines",
                "configuration": meas.settings["configuration"]}
    return ImdMeasurement(plan, tuple(out), meas.status, tuple(statuses), floor, settings, meas)
