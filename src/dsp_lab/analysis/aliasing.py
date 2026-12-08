"""Aliasing identification (M2.3 Stage C, revision 1; contract C20).

Normative definition: docs/M2_3_STAGE_C_DESIGN.md (committed before this module). Production module owned by the
integration authority (C13). It characterises; it never judges: no verdict, no claim. Claims (presence, interval,
non-detection) are decided afterwards by the line-claim gate (dsp_lab.runner.line_gate) in the entry point
(dsp_lab.runner.aliasing_entry). This module imports neither dsp_lab.runner nor dsp_lab.reference.

Inputs: a capture, an exact sample rate, and the caller's declared device model as exact real components
(folding.Component: unfolded frequency, cosine-phase complex amplitude, origin). The analyser never derives a model.
Stage A folds and groups the components (C2, C16); Stage B measures every observed line (C19); each line gets a role
(intended / alias / edge), a model-consistency test, and a status (section 4 of the design).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Iterable, Sequence

import numpy as np
from scipy import stats

from dsp_lab import errors
from dsp_lab.analysis import folding, lines as L
from dsp_lab.errors import MeasurementError

METHOD_ID = "aliasing.identify"
METHOD_REVISION = 1
CONSISTENCY_ALPHA = 0.01          # provisional method constant (design section 4); Bonferroni over predicted lines

INTENDED, ALIAS, EDGE, PROBE = "intended", "alias", "edge", "probe"
IMAGE = "image"                   # Stage E (docs/M2_3_STAGE_E_DESIGN.md section 4): declared, never measured
MODEL_CONSISTENT, MODEL_INCONSISTENT = "model_consistent", "model_inconsistent"
COLLISION, NOT_IDENTIFIABLE = "collision_unresolved", "not_identifiable"
BELOW_FLOOR, BLACK_BOX = "below_noise_floor", "black_box_anomaly"
STATUSES = (MODEL_CONSISTENT, MODEL_INCONSISTENT, COLLISION, NOT_IDENTIFIABLE, BELOW_FLOOR, BLACK_BOX)


def contribution_role(frequency: Fraction, fs: Fraction, observed_kind: str) -> str:
    """Role of one contribution (design section 2): intended below fs/2, alias above, edge at fs/2 exactly or when a
    folded component is observed at 0 Hz or fs/2 (fold direction undefined)."""
    if 2 * frequency == fs:
        return EDGE
    if 2 * frequency < fs:
        return INTENDED
    return EDGE if observed_kind != folding.INTERIOR else ALIAS


@dataclass(frozen=True)
class ImageComponent(folding.Component):
    """A component that the caller declares to be an image of a declared sample-rate conversion kernel (M2.3
    Stage E, docs/M2_3_STAGE_E_DESIGN.md sections 3 and 4). No new field: the type is the declaration. In ``plan``
    its contribution has the role IMAGE unless the Stage C rule gives EDGE. A model of plain folding.Component
    records is planned exactly as before."""


@dataclass
class PlannedLine:
    observed: Fraction
    kind: str
    predicted: complex
    contributions: list[dict[str, Any]]
    roles: list[str]

    @property
    def role(self) -> str:
        r = set(self.roles)
        return r.pop() if len(r) == 1 else "mixed(" + "+".join(sorted(r)) + ")"


def plan(components: Sequence[folding.Component], fs: Any) -> list[PlannedLine]:
    """Fold and group the declared components (Stage A) and assign roles. Sorted by observed frequency.
    Contributions of ImageComponent records get the role IMAGE (Stage E), edges excepted."""
    fs = folding.rational(fs, "sample rate")
    if not components:
        raise MeasurementError(errors.BAD_ARGUMENT, "the declared device model has no component")
    out = []
    declared: dict[Fraction, list[bool]] = {}
    if any(isinstance(c, ImageComponent) for c in components):       # Stage E path; never taken by plain components
        for c in components:
            declared.setdefault(folding.fold(c.frequency, fs).observed, []).append(isinstance(c, ImageComponent))
    for ln in folding.lines(components, fs):
        roles = [contribution_role(c["frequency_hz"], fs, ln.kind) for c in ln.contributions]
        if declared:
            roles = [IMAGE if (img and r != EDGE) else r for r, img in zip(roles, declared[ln.observed])]
        out.append(PlannedLine(ln.observed, ln.kind, ln.amplitude, ln.contributions, roles))
    return out


def _theta(kind: str, c: complex) -> np.ndarray:
    return np.array([c.real, c.imag]) if kind == folding.INTERIOR else np.array([c.real])


def _consistency_p(D: float, k: int, nu: float) -> float:
    """p-value of the model-consistency statistic D under F(k, nu) (design section 4)."""
    return float(stats.f.sf(D, k, nu))


@dataclass
class AliasingRecord:
    """Ungated characterisation (design section 4). ``lines`` holds the predicted lines then the probes."""
    fs: Fraction
    n: int
    planned: list[PlannedLine]
    probes: list[Fraction]
    measurement: L.LineMeasurement
    lines: list[dict[str, Any]]
    constants: dict[str, Any]
    ungated: bool = True
    notes: list[str] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION}, "fs_hz": str(self.fs), "n": self.n,
                "ungated": self.ungated, "constants": self.constants, "lines": self.lines,
                "line_measurement": self.measurement.summary(),
                "content": "characterisation only: no claim and no verdict (contract C20); claims come from the "
                           "line-claim gate"}


def identify(x: Any, fs: Any, components: Sequence[folding.Component], *, probes: Iterable[Any] = (),
             noise: Any = None, weighting: str | None = None) -> AliasingRecord:
    """Measure and characterise every predicted line and every probe (design sections 2-4). Raises the C19 errors."""
    fs = folding.rational(fs, "sample rate")
    pl = plan(components, fs)
    predicted = {p.observed for p in pl}
    probe_list = []
    for f in probes:
        fr = folding.rational(f, "probe frequency")
        if fr < 0 or 2 * fr > fs:
            raise MeasurementError(errors.BAD_ARGUMENT, f"probe {fr} Hz is outside [0, fs/2]")
        if fr in predicted:
            raise MeasurementError(errors.BAD_ARGUMENT, f"probe {fr} Hz coincides with a predicted line")
        if fr in probe_list:
            raise MeasurementError(errors.BAD_ARGUMENT, f"probe {fr} Hz given twice")
        probe_list.append(fr)
    reqs = [L.request(p.observed, " + ".join(c["origin"] for c in p.contributions)) for p in pl]
    reqs += [L.request(f, "probe") for f in probe_list]
    m = L.measure(x, fs, reqs, noise=noise, weighting=weighting)
    nu = float(m.noise["dof"])
    alpha_c = CONSISTENCY_ALPHA / len(pl)
    out = []
    for i, p in enumerate(pl):
        rec = m.lines[i]
        idx = [k for k, (li, _) in enumerate(m.columns) if li == i]
        th, C = m.theta[idx], m.covariance[np.ix_(idx, idx)]
        k = len(idx)
        d = th - _theta(p.kind, p.predicted)
        try:
            D = float(d @ np.linalg.solve(C, d)) / k
            pc = _consistency_p(D, k, nu)
        except np.linalg.LinAlgError:
            D, pc = math.inf, 0.0
        consistent = pc >= alpha_c
        detected = rec["detection"]["detected"]
        if rec["resolution"] != L.RESOLVED or EDGE in p.roles:
            status, why = NOT_IDENTIFIABLE, ("unresolved (C19)" if rec["resolution"] != L.RESOLVED
                                             else "edge: fold direction undefined at 0 Hz or fs/2")
        elif len(p.contributions) > 1:
            status, why = COLLISION, f"{len(p.contributions)} contributions at one observed frequency"
        elif not detected:
            status, why = BELOW_FLOOR, "not detected (not absent)"
        elif consistent:
            status, why = MODEL_CONSISTENT, "detected; level consistent with the declared model"
        else:
            status, why = MODEL_INCONSISTENT, "detected; the declared model does not explain the level"
        out.append({"index": i, "observed_hz": str(p.observed), "observed_hz_float": float(p.observed),
                    "kind": p.kind, "role": p.role,
                    "contributions": [{"origin": c["origin"], "frequency_hz": str(c["frequency_hz"]), "m": c["m"],
                                       "direction": c["direction"], "conjugated": c["conjugated"], "role": r}
                                      for c, r in zip(p.contributions, p.roles)],
                    "predicted": [p.predicted.real, p.predicted.imag], "predicted_amplitude": abs(p.predicted),
                    "measurement": rec,
                    "consistency": {"statistic": D, "distribution": f"F({k}, nu)", "p_value": pc,
                                    "alpha": alpha_c, "consistent": consistent},
                    "status": status, "reason": why})
    for j, f in enumerate(probe_list):
        rec = m.lines[len(pl) + j]
        det = rec["detection"]["detected"]
        if rec["resolution"] != L.RESOLVED:
            status, why = NOT_IDENTIFIABLE, "unresolved (C19)"
        elif det:
            status, why = BLACK_BOX, "unexplained line detected; no claim of aliasing"
        else:
            status, why = BELOW_FLOOR, "not detected (not absent)"
        out.append({"index": len(pl) + j, "observed_hz": str(f), "observed_hz_float": float(f), "kind": rec["kind"],
                    "role": PROBE, "contributions": [], "predicted": None, "predicted_amplitude": None,
                    "measurement": rec, "consistency": None, "status": status, "reason": why})
    return AliasingRecord(fs, int(m.n), pl, probe_list, m, out,
                          {"consistency_alpha": CONSISTENCY_ALPHA, "consistency_alpha_per_line": alpha_c,
                           "status": "provisional method constant (design section 4)"})


# ------------------------------------------------------------------------------- reference-based spectral error

def spectral_error(x: Any, fs: Any, f0: Any, intended: Sequence[folding.Component], *, noise: Any = None,
                   weighting: str | None = None) -> dict[str, Any]:
    """Reference-based spectral error for a coherent fundamental f0 = (p/q) fs (design section 8).

    Every line j fs/q in [0, fs/2] is measured; E_j = c_hat_j - c_intended_j, where c_intended_j is the coherent sum
    of the declared intended components on that line (components must lie below fs/2 and on the q grid). No line is
    attributed: every line of a q-periodic sampled waveform is a collision of infinitely many harmonics."""
    fs = folding.rational(fs, "sample rate")
    f0 = folding.rational(f0, "fundamental")
    if f0 <= 0:
        raise MeasurementError(errors.BAD_ARGUMENT, f"fundamental must be positive, got {f0}")
    q = (f0 / fs).denominator
    grid = [Fraction(j, q) * fs for j in range(q // 2 + 1)]
    gridset = set(grid)
    for c in intended:
        if 2 * c.frequency >= fs:
            raise MeasurementError(errors.BAD_ARGUMENT, f"intended component {c.origin} at {c.frequency} Hz is not "
                                                        "below fs/2")
        if c.frequency not in gridset:
            raise MeasurementError(errors.BAD_ARGUMENT, f"intended component {c.origin} at {c.frequency} Hz is not "
                                                        f"on the line grid fs/{q}")
    want: dict[Fraction, complex] = {}
    for ln in folding.lines(intended, fs) if intended else []:
        want[ln.observed] = ln.amplitude
    m = L.measure(x, fs, [L.request(f, f"line {j}") for j, f in enumerate(grid)], noise=noise, weighting=weighting)
    rows, err_pow, err_pow_corr, int_pow = [], 0.0, 0.0, 0.0
    for j, f in enumerate(grid):
        idx = [k for k, (li, _) in enumerate(m.columns) if li == j]
        th, C = m.theta[idx], m.covariance[np.ix_(idx, idx)]
        kind = m.lines[j]["kind"]
        ci = want.get(f, 0j)
        e = th - _theta(kind, ci)
        scale = 0.5 if kind == folding.INTERIOR else 1.0
        p_e = scale * float(e @ e)
        p_c = max(0.0, p_e - scale * float(np.trace(C)))
        err_pow += p_e
        err_pow_corr += p_c
        int_pow += scale * float(_theta(kind, ci) @ _theta(kind, ci))
        rows.append({"line": j, "frequency_hz": str(f), "kind": kind,
                     "measured": th.tolist(), "intended": _theta(kind, ci).tolist(), "error": e.tolist(),
                     "error_power": p_e, "covariance": C.tolist()})
    ratio_db = 10 * math.log10(err_pow / int_pow) if err_pow > 0 and int_pow > 0 else None
    return {"method": {"id": METHOD_ID, "revision": METHOD_REVISION, "mode": "reference-based spectral error"},
            "fs_hz": str(fs), "f0_hz": str(f0), "q": q, "lines": rows,
            "error_power": err_pow, "error_power_noise_corrected": err_pow_corr, "intended_power": int_pow,
            "error_to_intended_db": ratio_db, "line_measurement": m.summary(), "attribution": None,
            "content": "spectral error against the declared intended signal; every line is a collision, so no line "
                       "is attributed (plan section 7, reference-based spectral error); no verdict"}
