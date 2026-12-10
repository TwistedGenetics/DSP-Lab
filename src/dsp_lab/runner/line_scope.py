"""Descriptive scope labels for the claims of a line-claim gate record of revision 2.1 (opt-in; M2.3; OWNER-029).

Normative definition: docs/M2_3_GATE_SCOPE_REVIEW.md section 6. PURELY DESCRIPTIVE: classify() reads a line
measurement and its revision-2.1 gate record and returns a new structure. It changes neither, decides no claim, and
no gate or entry-point function calls it. It uses only what the gate already has: the weighting, the exact spacing
of the modelled lines (and of each line to its own image) in bins of fs/N, the claim statuses and condition codes,
and the residual check outcome.

Labels, per line and per claim:
  conditional  the status is ``conditional``: valid only under the listed condition(s), which the record cannot check
  cell         stated (permitted or approximate); a modelled line or the line's own image lies closer than twice the
               main-lobe half-width, so the line's resolution cell overlaps the cell of another modelled component
  resolved     stated; no modelled component that close: the line is a resolved component RELATIVE TO THE MODEL
  not_stated   withheld, not assessed or not applicable: the claim states nothing and has no scope

Every stated claim, ``resolved`` or ``cell``, concerns the content of the line's resolution cell: unmodelled content
inside the cell is not excluded by the record (``unresolved_content_excluded`` is always False). ``resolved`` is
never a statement that the cell holds a single component.

``claim_scope=True`` (opt-in, reviewer decision C8, round 16; docs/M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md D1, CS-5)
names the label ``model_resolved`` instead of ``resolved``, in the label, its reason, the counts and the rule. Without
it the output is exactly as before (the committed round-13 census reads ``resolved``).
"""
from __future__ import annotations

from fractions import Fraction
from typing import Any

from dsp_lab.analysis import folding, lines as L
from dsp_lab.runner import line_gate as G

RESOLVED, CELL, CONDITIONAL, NOT_STATED = "resolved", "cell", "conditional", "not_stated"
LABELS = (RESOLVED, CELL, CONDITIONAL, NOT_STATED)
MODEL_RESOLVED = "model_resolved"                      # D1: the claim-scope name of RESOLVED (C8, CS-5)
LABELS_CLAIM_SCOPE = (MODEL_RESOLVED, CELL, CONDITIONAL, NOT_STATED)
DISJOINT_CELL_FACTOR = 2          # cells of half-width h are disjoint when the centres are >= 2 h apart (derived)
STATED = (G.PERMITTED, G.APPROXIMATE)
CELL_STATEMENT = ("the claim concerns the content of the line's resolution cell; unmodelled content inside it is not "
                  "excluded by the record")
CONDITION_TEXT = {
    G.LEAKAGE_NOT_BOUNDED: "no unmodelled component (weighting without a leakage bound)",
    G.NEIGHBOUR_CHECK_NOT_ASSESSED: "no unmodelled neighbouring component (residual check not feasible)",
    "NOISE_MODEL_UNVERIFIED": "white noise (noise model not verified)",
}
STATUS = "descriptive labels (docs/M2_3_GATE_SCOPE_REVIEW.md section 6); provisional; used by no gate rule"


def resolved_spacing(weighting: str) -> Fraction | None:
    """Spacing in bins from which two resolution cells are disjoint: twice the main-lobe half-width (hann: 4);
    None when the weighting is not characterised."""
    hw = G.main_lobe_half_width(weighting)
    return None if hw is None else DISJOINT_CELL_FACTOR * hw


def nearest_modelled(m: L.LineMeasurement) -> list[dict[str, Any]]:
    """For every line: the exact spacing in bins of fs/N to the nearest other modelled line or to the line's own
    image (interior lines), and which of the two it is. ``spacing_bins`` is None for a single line with no image."""
    fs = folding.rational(m.fs, "sample rate")
    f = [Fraction(r["frequency_hz"]) for r in m.lines]
    out = []
    for i, r in enumerate(m.lines):
        best: tuple[Fraction, str, int | None] | None = None
        for j in range(len(f)):
            if j != i:
                sp = abs(f[i] - f[j]) * m.n / fs
                if best is None or sp < best[0]:
                    best = (sp, "modelled line", m.lines[j]["index"])
        if r["kind"] == folding.INTERIOR:
            sp = 2 * min(f[i], fs / 2 - f[i]) * m.n / fs
            if best is None or sp < best[0]:
                best = (sp, "own image", None)
        out.append({"index": r["index"], "spacing_bins": None if best is None else best[0],
                    "kind": None if best is None else best[1], "other": None if best is None else best[2]})
    return out


def _conditional_reason(codes: list[str]) -> str:
    named = [f"{c}: {CONDITION_TEXT[c]}" for c in codes if c in CONDITION_TEXT]
    if not named:
        return "conditional (condition codes: " + ", ".join(codes) + ")"
    return "valid only if " + "; ".join(named) + " (the record cannot check this)"


def classify(m: L.LineMeasurement, record: dict[str, Any], *, claim_scope: bool = False) -> dict[str, Any]:
    """Scope labels for a revision-2.1 gate record of the measurement ``m`` (see the module docstring). Neither
    argument is modified. Raises ValueError for a record of another revision or of another measurement.
    ``claim_scope``: name ``model_resolved`` instead of ``resolved`` (module docstring)."""
    resolved = MODEL_RESOLVED if claim_scope else RESOLVED
    gate = record.get("gate", {})
    if gate.get("id") != G.GATE_ID or gate.get("revision") != G.REVISION_2_1:
        raise ValueError("line_scope.classify needs a line-claim gate record of revision 2.1 (code revision "
                         f"{G.REVISION_2_1}); got {gate!r}")
    if [c["index"] for c in record["claims"]] != [r["index"] for r in m.lines]:
        raise ValueError("line_scope.classify: the gate record does not belong to this measurement")
    hw = G.main_lobe_half_width(m.weighting)
    limit = resolved_spacing(m.weighting)
    rc = record["residual_check"]
    flagged = set(rc.get("excess_lines", [])) if rc.get("feasible") else set()
    lines = []
    counts = {k: {lab: 0 for lab in (LABELS_CLAIM_SCOPE if claim_scope else LABELS)} for k in G._ALL_CLAIMS}
    for pos, (near, cl) in enumerate(zip(nearest_modelled(m), record["claims"])):
        sp = near["spacing_bins"]
        check = "not_feasible" if not rc.get("feasible") else ("excess" if pos in flagged else "passed")
        labels = {}
        for k in G._ALL_CLAIMS:
            st = cl[k]["status"]
            if st == G.CONDITIONAL:
                lab = {"label": CONDITIONAL, "reason": _conditional_reason(list(cl["conditions"]))}
            elif st in STATED:
                if limit is None or not G.leakage_bounded(m.weighting) or check != "passed":
                    raise RuntimeError(f"line scope: line {cl['index']} has a stated {k} claim without a bounded "
                                       "weighting and a passed residual check; not a revision-2.1 record")
                if sp is not None and sp < limit:
                    lab = {"label": CELL,
                           "reason": f"{near['kind']} at {float(sp):.6g} bins, closer than {limit} bins (twice the "
                                     f"main-lobe half-width {hw}, {m.weighting}): the resolution cells overlap"}
                else:
                    where = "no other modelled component" if sp is None else \
                        f"nearest modelled component ({near['kind']}) at {float(sp):.6g} bins"
                    why = (f"model_resolved at >= {limit} bins ({m.weighting}), relative to the declared model "
                           "only" if claim_scope else f"resolved relative to the model at >= {limit} bins "
                           f"({m.weighting})")
                    lab = {"label": resolved,
                           "reason": f"{where}; {why}; not a statement that the cell holds a single component"}
                lab["unresolved_content_excluded"] = False
                lab["statement"] = CELL_STATEMENT
            else:
                lab = {"label": NOT_STATED, "reason": f"status {st}: the claim states nothing"}
            lab["status"] = st
            counts[k][lab["label"]] += 1
            labels[k] = lab
        lines.append({"index": cl["index"], "claims": labels, "residual_check": check,
                      "nearest_modelled": {"spacing_bins": None if sp is None else str(sp),
                                           "spacing_bins_float": None if sp is None else float(sp),
                                           "kind": near["kind"], "other": near["other"]}})
    return {"scope": {"id": "line-claim-scope", "gate_revision": G.REVISION_2_1, "gate_label": G.REVISION_2_1_LABEL,
                      "status": STATUS},
            "weighting": m.weighting, "main_lobe_half_width_bins": None if hw is None else str(hw),
            "resolved_spacing_bins": None if limit is None else str(limit),
            "rule": f"{resolved} and cell both concern the resolution cell; unmodelled content inside the cell is "
                    "never excluded by the record; a label states nothing about absence",
            "lines": lines, "counts": counts}
