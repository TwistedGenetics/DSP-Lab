"""Spectral claim scope on the opt-in measurement revision (M2.3; reviewer decision C8, round 16; requirements CS-1
to CS-7 of docs/M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md section 3). OPT-IN: no lab case, gate or default calls it.

``identify()`` evaluates the gated entry point at gate revision 2.1 (``aliasing_entry.identify(..., gate_revision=3)``,
whose source and outputs are unchanged) and replaces revision 2.1's aggregation by labelled aggregates:
  * ``aggregates`` holds only lines stated WITHOUT condition (``condition: none``); every other counted line is in
    exactly one labelled aggregate of ``conditional_aggregates`` (white_noise, leakage_not_bounded,
    neighbour_check_not_assessed), never added to the unconditional one (CS-1, CS-2; D3, D6, D7: rule R-2's
    "listed, not counted" becomes the two labelled aggregates of its conditions);
  * a line conditional on more than one of these is listed with its reason and counted in none (implementer's
    choice S7: no aggregate carries two conditions);
  * every aggregate is labelled "sum of cell quantities" with the count of its model_resolved, cell and
    conditional lines (CS-4, CS-5; ``line_scope.classify(claim_scope=True)``);
  * ``claim_scope_text`` prints every aggregate with its condition beside it (CS-3);
  * ``aggregate_for_verdict`` is the only reader for a verdict: a conditional aggregate needs the case to declare
    its condition, otherwise MeasurementError, so the case is ERROR (CS-6); and a quantity whose aggregate counts
    no qualifying line is MeasurementError NO_QUALIFYING_MEASUREMENTS, never a value of 0 that a threshold could
    pass (reviewer principle S8, round 16 CP2; the stored aggregate fields are unchanged).
The analysis and the gate are evaluated a second time here to reach the line measurement (the frozen entry point
does not return it); the two gate records are compared and must be identical, otherwise MeasurementError.
Revision 1 stays the default everywhere (CS-8).
"""
from __future__ import annotations

import json
import math
from fractions import Fraction
from typing import Any, Sequence

from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.errors import MeasurementError
from dsp_lab.runner import aliasing_entry as E, line_gate as G, line_scope as LS

CLAIM_SCOPE_ID, CLAIM_SCOPE_REVISION = "spectral-claim-scope", 1
UNCONDITIONAL, WHITE_NOISE, LEAKAGE_NOT_BOUNDED, NEIGHBOUR_NOT_ASSESSED = (
    "none", "white_noise", "leakage_not_bounded", "neighbour_check_not_assessed")
CLAIM_SCOPE_CONDITIONS = (UNCONDITIONAL, WHITE_NOISE, LEAKAGE_NOT_BOUNDED, NEIGHBOUR_NOT_ASSESSED)
CONDITION_OF_CODE = {"NOISE_MODEL_UNVERIFIED": WHITE_NOISE, G.LEAKAGE_NOT_BOUNDED: LEAKAGE_NOT_BOUNDED,
                     G.NEIGHBOUR_CHECK_NOT_ASSESSED: NEIGHBOUR_NOT_ASSESSED}
CONDITION_TEXT = {UNCONDITIONAL: "unconditional",
                  WHITE_NOISE: "conditional on white noise (noise model not verified)",
                  LEAKAGE_NOT_BOUNDED: "conditional on no unmodelled component (weighting without a leakage bound)",
                  NEIGHBOUR_NOT_ASSESSED: "conditional on no unmodelled neighbouring component (residual check not "
                                          "feasible)"}
CELL_SUM = "sum of cell quantities"
CLAIM_SCOPE_RULE = ("an aggregate printed or used without a condition contains only claims stated without condition; "
                    "every counted line is in exactly one labelled aggregate; every other line is listed with its "
                    "reason and never treated as absent; a verdict may use a conditional aggregate only if the case "
                    "declares the condition; every aggregate is a sum of cell quantities")
SEVERAL_CONDITIONS = "conditional on more than one condition ({}): listed, counted in no aggregate (never absent)"
# The only aggregate fields a verdict may read (F-V1-2): every other field (lists, label counts, text) is refused, so
# an empty list or a table of zeros can never reach a check that could pass on it.
VERDICT_QUANTITIES = ("identified_alias_power", "intended_power", "identified_image_power", "alias_to_signal_db",
                      "image_to_signal_db", "identified_alias_power_below", "alias_to_signal_below_db",
                      "worst_identified_alias")


def identify(x: Any, fs: Any, components: Sequence[folding.Component], *, probes: Sequence[Any] = (),
             noise: Any = None, weighting: str | None = None, below_hz: Any = None) -> dict[str, Any]:
    """``aliasing_entry.identify`` at gate revision 2.1 with the claim-scope aggregates (module docstring)."""
    res = E.identify(x, fs, components, probes=probes, noise=noise, weighting=weighting, below_hz=below_hz,
                     gate_revision=3)
    rec = A.identify(x, fs, components, probes=probes, noise=noise, weighting=weighting)
    gate = G.evaluate(rec.measurement, noise=noise, revision=3)
    if (json.dumps(gate["claims"], sort_keys=True, default=repr)
            != json.dumps([ln["claims"] for ln in res["lines"]], sort_keys=True, default=repr)
            or [ln["observed_hz"] for ln in rec.lines] != [ln["observed_hz"] for ln in res["lines"]]):
        raise MeasurementError("CLAIM_SCOPE_RECORD_MISMATCH", "the second evaluation of the analysis and the gate "
                               "differs from the entry point's record")
    below = folding.rational(below_hz, "declared frequency") if below_hz is not None else None
    _apply_claim_scope(res, rec, gate, below)
    return res




def line_condition(claim: dict[str, Any]) -> list[str]:
    """The claim-scope conditions (CLAIM_SCOPE_CONDITIONS without ``none``) a line's claims rest on. A claim with
    status ``conditional`` but none of the three known codes is a contract error (missing data never passes)."""
    conds = sorted({CONDITION_OF_CODE[c] for c in claim["conditions"] if c in CONDITION_OF_CODE})
    if not conds and any(claim[k]["status"] == G.CONDITIONAL for k in G._ALL_CLAIMS):
        raise MeasurementError("CLAIM_SCOPE_UNKNOWN_CONDITION",
                               f"line {claim['index']}: a conditional claim without a known condition "
                               f"(conditions {claim['conditions']})")
    return conds


def _empty_aggregate(condition: str, below: Fraction | None) -> dict[str, Any]:
    return {"condition": condition, "condition_text": CONDITION_TEXT[condition], "scope": CELL_SUM,
            "identified_alias_power": 0.0, "intended_power": 0.0, "identified_image_power": 0.0,
            "below_hz": str(below) if below is not None else None,
            "identified_alias_power_below": 0.0 if below is not None else None,
            "worst_identified_alias": None, "image_lines": [], "lines": [],
            "line_labels": {lab: 0 for lab in (LS.MODEL_RESOLVED, LS.CELL, LS.CONDITIONAL)},
            "excluded_lines": [], "excluded_image_lines": []}


def _apply_claim_scope(res: dict[str, Any], rec: Any, gate: dict[str, Any], below: Fraction | None) -> None:
    """Replace revision 2.1's aggregates by the labelled aggregates of the claim scope (module docstring)."""
    labels = LS.classify(rec.measurement, gate, claim_scope=True)["lines"]
    aggs = {c: _empty_aggregate(c, below) for c in CLAIM_SCOPE_CONDITIONS}
    not_counted: list[dict[str, Any]] = []
    for pos, (ln, cl, out) in enumerate(zip(rec.lines, gate["claims"], res["lines"])):
        if not ln["contributions"]:
            continue
        gst, meas = out["status"], ln["measurement"]
        roles = {c["role"] for c in ln["contributions"]}
        amp_ok = cl["amplitude_interval"]["status"] != G.WITHHELD and cl["presence"]["status"] != G.WITHHELD
        counted = amp_ok and meas["detection"]["detected"] is True and gst != E.WITHHELD
        conds = line_condition(cl) if counted else []
        entry = {"observed_hz": ln["observed_hz"], "status": gst, "role": ln["role"], "conditions": conds}
        if roles == {A.ALIAS} and counted and gst in (A.MODEL_CONSISTENT, A.COLLISION):
            quantity = "identified_alias_power"
        elif roles == {A.INTENDED} and counted:
            quantity = "intended_power"
        elif roles == {A.IMAGE} and counted and gst == A.MODEL_CONSISTENT:
            quantity = "identified_image_power"
        else:
            why = ("mixed or edge line: contributions of different roles cannot be separated"
                   if len(roles) > 1 or not roles <= {A.ALIAS, A.INTENDED, A.IMAGE}
                   else "not counted: claim withheld, not detected, collision or inconsistent (never absent)")
            not_counted.append({**entry, "why": why})
            continue
        if len(conds) > 1:
            not_counted.append({**entry, "why": SEVERAL_CONDITIONS.format(", ".join(conds))})
            continue
        agg = aggs[conds[0] if conds else UNCONDITIONAL]
        power = 0.5 * meas["amplitude"] ** 2 if ln["kind"] == folding.INTERIOR else meas["amplitude"] ** 2
        agg[quantity] += power
        label = labels[pos]["claims"]["amplitude_interval"]["label"]
        if label not in agg["line_labels"]:
            raise MeasurementError("CLAIM_SCOPE_NOT_STATED", f"line {cl['index']} is counted but its amplitude claim "
                                   f"states nothing (scope label {label!r})")
        agg["line_labels"][label] += 1
        agg["lines"].append({**entry, "quantity": quantity, "label": label, "amplitude": meas["amplitude"]})
        if quantity == "identified_alias_power":
            if below is not None and Fraction(ln["observed_hz"]) < below:
                agg["identified_alias_power_below"] += power
            w = agg["worst_identified_alias"]
            if w is None or meas["amplitude"] > w["amplitude"]:
                agg["worst_identified_alias"] = {"observed_hz": ln["observed_hz"], "amplitude": meas["amplitude"],
                                                 "origins": [c["origin"] for c in ln["contributions"]],
                                                 "status": gst}
        elif quantity == "identified_image_power":
            agg["image_lines"].append({"observed_hz": ln["observed_hz"], "amplitude": meas["amplitude"],
                                       "origins": [c["origin"] for c in ln["contributions"]],
                                       "folded": [c["m"] != 0 for c in ln["contributions"]]})

    def db(a: float, b: float) -> float | None:
        return 10 * math.log10(a / b) if a > 0 and b > 0 else None

    for c, agg in aggs.items():
        agg["alias_to_signal_db"] = db(agg["identified_alias_power"], agg["intended_power"])
        agg["image_to_signal_db"] = db(agg["identified_image_power"], agg["intended_power"])
        if below is not None:
            agg["alias_to_signal_below_db"] = db(agg["identified_alias_power_below"], agg["intended_power"])
        elsewhere = [{**e, "why": f"counted in the aggregate {CONDITION_TEXT[e2]}"}
                     for e2, a2 in aggs.items() if e2 != c for e in a2["lines"]]
        listed = elsewhere + not_counted
        agg["excluded_lines"] = [e for e in listed if e["role"] != A.IMAGE]
        agg["excluded_image_lines"] = [e for e in listed if e["role"] == A.IMAGE]
        agg["note"] = (f"{CONDITION_TEXT[c]}; {CELL_SUM}; lines of other conditions and lines not counted are "
                       "listed, none is treated as absent")
        agg["image_note"] = E.IMAGE_POWER_NOTE
    res["aggregates"] = aggs.pop(UNCONDITIONAL)
    res["conditional_aggregates"] = aggs
    res["gate_revision_2_1"]["aggregate_rule"] = CLAIM_SCOPE_RULE
    res["claim_scope"] = {"id": CLAIM_SCOPE_ID, "revision": CLAIM_SCOPE_REVISION,
                          "status": "opt-in (reviewer decision C8, round 16); the default entry point is unchanged",
                          "conditions": list(CLAIM_SCOPE_CONDITIONS), "rule": CLAIM_SCOPE_RULE,
                          "not_counted": not_counted}


def aggregate_for_verdict(res: dict[str, Any], quantity: str, *, condition: str = UNCONDITIONAL,
                          declared: Sequence[str] = ()) -> Any:
    """The value of one aggregate quantity for a VERDICT (CS-6). Only a claim-scope result can be used; a
    conditional aggregate needs its condition among ``declared`` (the case's declaration). Otherwise
    MeasurementError, so the case is ERROR: missing data never passes."""
    if "claim_scope" not in res:
        raise MeasurementError("CLAIM_SCOPE_REQUIRED", "a verdict on an aggregate needs a claim-scope result "
                               "(claim_scope.identify)")
    if condition not in CLAIM_SCOPE_CONDITIONS:
        raise ValueError(f"unknown aggregate condition {condition!r}; one of {CLAIM_SCOPE_CONDITIONS}")
    if quantity not in VERDICT_QUANTITIES:
        raise ValueError(f"{quantity!r} is not a verdict quantity; one of {VERDICT_QUANTITIES}")
    if condition != UNCONDITIONAL and condition not in declared:
        raise MeasurementError("CONDITION_NOT_DECLARED", f"the aggregate {quantity!r} {CONDITION_TEXT[condition]} "
                               "is used by a verdict, but the case does not declare that condition")
    agg = res["aggregates"] if condition == UNCONDITIONAL else res["conditional_aggregates"][condition]
    counted = lines_counted(agg)
    if counted.get(quantity, 1) == 0 or agg.get(quantity) is None:     # worst_identified_alias: None when empty
        raise MeasurementError("NO_QUALIFYING_MEASUREMENTS",
                               f"the aggregate {quantity!r} {CONDITION_TEXT[condition]} contains no qualifying "
                               "measurement: not a pass and not zero (S8)")
    return agg[quantity]


def lines_counted(agg: dict[str, Any]) -> dict[str, int]:
    """How many counted lines each aggregate quantity rests on (a ratio rests on the smaller of its two sums)."""
    c = {q: sum(e["quantity"] == q for e in agg["lines"])
         for q in ("identified_alias_power", "intended_power", "identified_image_power")}
    c["alias_to_signal_db"] = min(c["identified_alias_power"], c["intended_power"])
    c["image_to_signal_db"] = min(c["identified_image_power"], c["intended_power"])
    # F-V1-2: the below-frequency sum rests only on the alias lines below the declared frequency (none without one)
    below = agg.get("below_hz")
    c["identified_alias_power_below"] = (0 if below is None else
                                         sum(e["quantity"] == "identified_alias_power"
                                             and Fraction(e["observed_hz"]) < Fraction(below) for e in agg["lines"]))
    c["alias_to_signal_below_db"] = min(c["identified_alias_power_below"], c["intended_power"])
    return c


def claim_scope_text(res: dict[str, Any]) -> list[str]:
    """Report lines for the aggregates of a claim-scope result: every aggregate is printed with its condition
    beside it and its scope (CS-3, CS-4); no line says "resolved" alone (CS-5)."""
    if "claim_scope" not in res:
        raise ValueError("claim_scope_text needs a claim-scope result")
    out = []
    names = (("identified_alias_power", "identified alias power"), ("intended_power", "intended power"),
             ("identified_image_power", "identified image power"), ("alias_to_signal_db", "alias to signal (dB)"))
    for agg in [res["aggregates"], *res["conditional_aggregates"].values()]:
        lab = agg["line_labels"]
        scope = (f"{agg['scope']}: {lab[LS.MODEL_RESOLVED]} model_resolved, {lab[LS.CELL]} cell, "
                 f"{lab[LS.CONDITIONAL]} conditional lines")
        counted = lines_counted(agg)
        for key, name in names:
            v = agg[key]
            shown = ("n/a" if v is None else format(v, ".6g")) if counted[key] else \
                "nothing counted (not a statement of absence)"
            out.append(f"[{agg['condition_text']}] {name} = {shown} ({scope})")
    for e in res["claim_scope"]["not_counted"]:
        out.append(f"listed, not counted: {e['observed_hz']} Hz ({e['role']}): {e['why']}")
    return out
