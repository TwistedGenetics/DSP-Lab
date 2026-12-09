"""Gated entry point for aliasing identification (M2.3 Stage C; contract C20; design sections 5 and 7).

identify()        analysis (dsp_lab.analysis.aliasing) -> line-claim gate (LIM-101) -> gated statuses and aggregates
identify_sweep()  several fundamentals of one declared model family -> fold-origin attribution (design section 5)

Only gated results carry claims. A withheld claim states nothing about the line; a withheld measurement is never
reported as an absent component, never enters an aggregate, and is listed explicitly.

``gate_revision`` (keyword of both public functions; default 1) selects the line-claim gate revision. With 1 every
output is exactly what it was before the keyword existed. With 2 (opt-in; docs/M2_3_GATE_REVISION_2_DESIGN.md
section 5, Round-6 and Round-8 decisions) the entry point uses gate revision 2 and:
  * keeps ``below_noise_floor`` only for a non-detection that the gate permits with its detection limit; a
    ``conditional`` or ``not_assessed`` non-detection is reported as withheld, never as below the noise floor;
  * reports lines whose contributions are all declared images in an aggregate of their own (never as alias power,
    never under the mixed/edge wording);
  * reports the phase estimate next to the amplitude when the gate states the phase claim (no aggregate uses phase).
With 3 (opt-in; "revision 2.1", docs/M2_3_GATE_REVISION_2_CORRECTION.md) everything is as with 2, on gate
revision 2.1, and in addition a line whose amplitude claim is conditional on no unmodelled component (rectangular
weighting, or a record too short for the residual check) is listed and never counted in an aggregate.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Any, Sequence

from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.runner import line_gate as G

WITHHELD = "withheld"
FOLD_ORIGIN = "fold_origin_attribution"


GATE_REVISIONS = (1, 2, 3)
CONDITIONAL_NOT_COUNTED = ("amplitude claim conditional on no unmodelled component: listed, not counted (no "
                           "statement that the line is missing)")
IMAGE_POWER_NOTE = ("image power is kept apart from alias power; an image line that is not counted is listed, never "
                    "treated as missing from the signal; no verdict")


def _check_revision(gate_revision: int) -> None:
    if isinstance(gate_revision, bool) or gate_revision not in GATE_REVISIONS:
        raise ValueError(f"unknown line-claim gate revision {gate_revision!r}; one of {GATE_REVISIONS}")


def _has_limit(non_detection: dict[str, Any]) -> bool:
    lim = non_detection.get("detection_limit_amplitude")
    return isinstance(lim, float) and math.isfinite(lim) and lim > 0.0


def _gated_status(line: dict[str, Any], claim: dict[str, Any], gate_revision: int = 1) -> tuple[str, list[str]]:
    st = line["status"]
    why: list[str] = []
    name = "2.1" if gate_revision == 3 else "2"
    if gate_revision == 3:                       # revision 2.1 maps a non-detection exactly as revision 2 does
        gate_revision = 2
    if gate_revision == 2 and st == A.BELOW_FLOOR:
        nd = claim["non_detection"]
        if nd["status"] == G.PERMITTED and _has_limit(nd):
            return st, why
        if nd["status"] == G.NOT_ASSESSED:
            return WITHHELD, ["non_detection not assessed: no detection limit, so no statement about the line "
                              f"(conditions {claim['conditions']})"]
        if nd["status"] == G.CONDITIONAL:
            return WITHHELD, [f"non_detection is conditional under gate revision {name}, so it is not reported as "
                              "below "
                              f"the noise floor (conditions {claim['conditions']}; no statement about the line)"]
        return WITHHELD, [f"non_detection withheld by {claim['conditions']} (no statement about the line)"]
    if st in (A.MODEL_CONSISTENT, A.MODEL_INCONSISTENT):
        if claim["presence"]["status"] == G.WITHHELD or claim["amplitude_interval"]["status"] == G.WITHHELD:
            why = [f"{st} requires presence and amplitude_interval; withheld by {claim['conditions']}"]
            return WITHHELD, why
    elif st == A.BELOW_FLOOR:
        if claim["non_detection"]["status"] == G.WITHHELD:
            return WITHHELD, [f"non_detection withheld by {claim['conditions']} (not absent)"]
    elif st == A.BLACK_BOX:
        if claim["presence"]["status"] == G.WITHHELD:
            return WITHHELD, [f"presence withheld by {claim['conditions']}"]
    return st, why


def identify(x: Any, fs: Any, components: Sequence[folding.Component], *, probes: Sequence[Any] = (),
             noise: Any = None, weighting: str | None = None, below_hz: Any = None,
             gate_revision: int = 1) -> dict[str, Any]:
    """Gated aliasing identification at one fundamental (design section 7). ``gate_revision`` 1 (default): the
    output is unchanged. 2: gate revision 2, with the differences listed in the module docstring."""
    _check_revision(gate_revision)
    r2 = gate_revision in (2, 3)
    r3 = gate_revision == 3
    rec = A.identify(x, fs, components, probes=probes, noise=noise, weighting=weighting)
    gate = (G.evaluate(rec.measurement, noise=noise, revision=gate_revision) if r2
            else G.evaluate(rec.measurement, noise=noise))
    fs_q = rec.fs
    below = folding.rational(below_hz, "declared frequency") if below_hz is not None else None
    lines, excluded = [], []
    alias_p = alias_p_below = int_p = 0.0
    worst = None
    image_p = 0.0
    image_lines: list[dict[str, Any]] = []
    image_excluded: list[dict[str, Any]] = []
    for ln, cl in zip(rec.lines, gate["claims"]):
        gst, why = _gated_status(ln, cl, gate_revision) if r2 else _gated_status(ln, cl)
        meas = ln["measurement"]
        amp_ok = cl["amplitude_interval"]["status"] != G.WITHHELD and cl["presence"]["status"] != G.WITHHELD
        out = {"index": ln["index"], "observed_hz": ln["observed_hz"], "observed_hz_float": ln["observed_hz_float"],
               "kind": ln["kind"], "role": ln["role"], "contributions": ln["contributions"],
               "predicted": ln["predicted"], "status_ungated": ln["status"], "status": gst,
               "reason": ln["reason"] if not why else "; ".join(why), "claims": cl,
               "amplitude": meas["amplitude"] if amp_ok else None,
               "value": (meas.get("complex_amplitude", [meas.get("signed_value")]) if amp_ok else None),
               "u_amplitude": meas["u_amplitude"] if amp_ok else None,
               "amplitude_interval": meas["amplitude_interval"] if amp_ok else None,
               "consistency": ln["consistency"]}
        if r2:
            ph_ok = amp_ok and cl["phase_interval"]["status"] not in (G.WITHHELD, G.NOT_APPLICABLE)
            out["phase_rad"] = meas.get("phase_rad") if ph_ok else None
            out["u_phase_rad"] = meas.get("u_phase_rad") if ph_ok else None
        lines.append(out)
        roles = {c["role"] for c in ln["contributions"]}
        if not ln["contributions"]:
            continue
        power_line = 0.5 * meas["amplitude"] ** 2 if ln["kind"] == folding.INTERIOR else meas["amplitude"] ** 2
        counted = amp_ok and meas["detection"]["detected"] is True and gst != WITHHELD
        if (r3 and counted and len(roles) == 1 and roles <= {A.ALIAS, A.INTENDED, A.IMAGE}
                and G.conditional_on_no_unmodelled_component(cl)):
            (image_excluded if roles == {A.IMAGE} else excluded).append(
                {"observed_hz": ln["observed_hz"], "status": gst, "role": ln["role"], "why": CONDITIONAL_NOT_COUNTED})
            continue
        if roles == {A.ALIAS}:
            if counted and gst in (A.MODEL_CONSISTENT, A.COLLISION):
                alias_p += power_line
                if below is not None and Fraction(ln["observed_hz"]) < below:
                    alias_p_below += power_line
                if worst is None or meas["amplitude"] > worst["amplitude"]:
                    worst = {"observed_hz": ln["observed_hz"], "amplitude": meas["amplitude"],
                             "origins": [c["origin"] for c in ln["contributions"]], "status": gst}
            else:
                excluded.append({"observed_hz": ln["observed_hz"], "status": gst, "role": ln["role"],
                                 "why": "not counted: claim withheld, not detected, or inconsistent (never absent)"})
        elif roles == {A.INTENDED}:
            if counted:
                int_p += power_line
            else:
                excluded.append({"observed_hz": ln["observed_hz"], "status": gst, "role": ln["role"],
                                 "why": "intended line not counted (claim withheld or not detected)"})
        elif r2 and roles == {A.IMAGE}:
            if counted and gst == A.MODEL_CONSISTENT:
                image_p += power_line
                image_lines.append({"observed_hz": ln["observed_hz"], "amplitude": meas["amplitude"],
                                    "origins": [c["origin"] for c in ln["contributions"]],
                                    "folded": [c["m"] != 0 for c in ln["contributions"]]})
            else:
                image_excluded.append({"observed_hz": ln["observed_hz"], "status": gst, "role": ln["role"],
                                       "why": "image line not counted (claim withheld, not detected, collision or "
                                              "inconsistent); no statement that it is missing"})
        elif r2:
            excluded.append({"observed_hz": ln["observed_hz"], "status": gst, "role": ln["role"],
                             "why": f"mixed or edge line ({ln['role']}): contributions of different roles cannot "
                                    "be separated"})
        else:
            excluded.append({"observed_hz": ln["observed_hz"], "status": gst, "role": ln["role"],
                             "why": "mixed or edge line: alias and intended content cannot be separated"})

    def db(a: float, b: float) -> float | None:
        return 10 * math.log10(a / b) if a > 0 and b > 0 else None

    res = {"method": {"id": A.METHOD_ID, "revision": A.METHOD_REVISION}, "gate": gate["gate"],
           "fs_hz": str(fs_q), "n": rec.n, "lines": lines, "gate_conditions": gate["conditions"],
           "colour_test": gate["colour_test"], "constants": {"method": rec.constants, "gate": gate["constants"]},
           "aggregates": {"identified_alias_power": alias_p, "intended_power": int_p,
                          "alias_to_signal_db": db(alias_p, int_p),
                          "below_hz": str(below) if below is not None else None,
                          "identified_alias_power_below": alias_p_below if below is not None else None,
                          "alias_to_signal_below_db": db(alias_p_below, int_p) if below is not None else None,
                          "worst_identified_alias": worst, "excluded_lines": excluded,
                          "note": "aggregates use only lines whose amplitude claim is permitted; excluded lines are "
                                  "listed, none is treated as absent"},
           "line_measurement": rec.measurement.summary(),
           "rule": "withheld is never absence; no verdict (verdicts belong to lab cases and the evaluation layer)"}
    if r2:
        res["aggregates"].update({"identified_image_power": image_p, "image_to_signal_db": db(image_p, int_p),
                                  "image_lines": image_lines, "excluded_image_lines": image_excluded,
                                  "image_note": IMAGE_POWER_NOTE})
        res["gate_revision_2"] = {"residual_check": gate["residual_check"], "separation": gate["separation"],
                                  "record": gate["record"], "rules": gate["rules"],
                                  "non_detection_rule": "below_noise_floor only for a permitted non-detection "
                                                        "with its detection limit; conditional and not-assessed "
                                                        "non-detections are reported as withheld"}
    if r3:
        res["gate_revision_2_1"] = {"scope": gate["scope"],
                                    "aggregate_rule": "a line whose amplitude claim is conditional on no "
                                                      "unmodelled component is listed and never counted"}
    return res


def identify_sweep(conditions: Sequence[dict[str, Any]], fs: Any, *, origins: Sequence[str] | None = None,
                   probes: Sequence[Any] = (), weighting: str | None = None,
                   gate_revision: int = 1) -> dict[str, Any]:
    """Fold-origin attribution over several fundamentals (design section 5, amendment 1).

    Each condition: {"f0": exact fundamental, "x": capture, "components": declared model, "noise": optional}.
    Probes at every other condition's observed frequency of each candidate origin are added automatically where free
    (supplementary static-spur evidence). ``probes``: further frequencies measured in every condition (for example
    a suspected static spur, so that it is modelled and reported as a black-box anomaly). ``gate_revision``: as in
    ``identify`` (default 1: unchanged output)."""
    _check_revision(gate_revision)
    fs = folding.rational(fs, "sample rate")
    if len(conditions) < 2:
        return {"attributions": {}, "conditions": [], "note": "a sweep needs at least two fundamentals"}
    plans = [A.plan(c["components"], fs) for c in conditions]
    single: list[dict[str, Any]] = []
    for pl in plans:
        d = {}
        for p in pl:
            if len(p.contributions) == 1 and p.roles == [A.ALIAS]:
                d[p.contributions[0]["origin"]] = p
        single.append(d)
    cand = sorted(set.intersection(*(set(d) for d in single))) if origins is None else list(origins)
    results = []
    for i, c in enumerate(conditions):
        occupied = {p.observed for p in plans[i]}
        extra = {folding.rational(f, "probe frequency") for f in probes} - occupied
        cross = {single[j][o].observed for o in cand for j in range(len(conditions))
                 if j != i and o in single[j] and single[j][o].observed not in occupied}
        if gate_revision == 3:
            results.append(identify(c["x"], fs, c["components"], probes=sorted(extra | cross),
                                    noise=c.get("noise"), weighting=weighting, gate_revision=3))
            continue
        if gate_revision == 2:
            results.append(identify(c["x"], fs, c["components"], probes=sorted(extra | cross),
                                    noise=c.get("noise"), weighting=weighting, gate_revision=2))
            continue
        results.append(identify(c["x"], fs, c["components"], probes=sorted(extra | cross), noise=c.get("noise"),
                                weighting=weighting))
    attributions: dict[str, Any] = {}
    f0s = [folding.rational(c["f0"], "fundamental") for c in conditions]
    for o in cand:
        reasons = []
        if not _distinct_fundamentals(f0s):
            reasons.append("fewer than two distinct fundamentals")
        rows = []
        for i, res in enumerate(results):
            p = single[i].get(o)
            if p is None:
                reasons.append(f"condition {i}: not a single-contribution alias line")
                continue
            ln = next(x for x in res["lines"] if Fraction(x["observed_hz"]) == p.observed and x["contributions"])
            rows.append({"condition": i, "f0_hz": str(f0s[i]), "observed_hz": ln["observed_hz"], "status": ln["status"],
                         "m": p.contributions[0]["m"], "direction": p.contributions[0]["direction"]})
            if ln["status"] != A.MODEL_CONSISTENT:
                reasons.append(f"condition {i}: gated status {ln['status']}")
            for j in range(len(conditions)):
                if j == i or o not in single[j]:
                    continue
                fj = single[j][o].observed
                pr = [x for x in res["lines"] if x["role"] == A.PROBE and Fraction(x["observed_hz"]) == fj]
                if pr and pr[0]["status"] != A.BELOW_FLOOR:
                    reasons.append(f"condition {i}: probe at condition {j}'s frequency {fj} Hz is {pr[0]['status']} "
                                   "(static content not excluded)")
        if len({(r["m"], r["direction"]) for r in rows}) > 1:
            reasons.append("fold zone or direction differs between conditions")
        k = _harmonic(o)
        if k is not None and len(rows) >= 2:
            for a, b in zip(rows, rows[1:]):
                df0 = Fraction(b["f0_hz"]) - Fraction(a["f0_hz"])
                dfa = Fraction(b["observed_hz"]) - Fraction(a["observed_hz"])
                if df0 != 0 and dfa / df0 != k * a["direction"]:
                    reasons.append(f"slope {dfa / df0} != k sign(r) = {k * a['direction']}")
        attributions[o] = {"status": FOLD_ORIGIN if not reasons else "not_attributed", "conditions": rows,
                           "reasons": reasons}
    out = {"method": {"id": A.METHOD_ID, "revision": A.METHOD_REVISION, "mode": "sweep"},
           "fs_hz": str(fs), "f0_hz": [str(f) for f in f0s], "attributions": attributions, "conditions": results}
    if gate_revision == 2:
        out["gate"] = {"id": G.GATE_ID, "revision": 2}
    elif gate_revision == 3:
        out["gate"] = {"id": G.GATE_ID, "revision": 3, "label": G.REVISION_2_1_LABEL}
    return out


def _distinct_fundamentals(f0s: Sequence[Fraction]) -> bool:
    return len(set(f0s)) >= 2 and len(set(f0s)) == len(f0s)


def _harmonic(origin: str) -> int | None:
    parts = origin.split()
    if len(parts) == 2 and parts[0] == "harmonic" and parts[1].isdigit():
        return int(parts[1])
    return None


