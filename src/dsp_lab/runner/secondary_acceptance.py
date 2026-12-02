"""Sanctioned acceptance entry point for secondary-path measurements (review document 16, section 19 step 2).

The secondary-path analysis (dsp_lab.analysis.secondary, frozen candidate 7.0.0, method revision 3) produces raw
observations. Every production path that turns it into a reported measurement, a claim or a verdict goes through
this module:

* the ``transfer --secondary-paths`` command (dsp_lab.runner.transfer_cmd) uses ``analyse_and_gate``;
* report generation renders the gate record this module writes (and marks a secondary-path result without one as
  UNGATED; dsp_lab.reporting.html);
* evidence comparison requires the gate record and identical gate outcomes across platforms
  (scripts/review/compare_platforms.py, guard_secondary_validity);
* a future product-validation adapter obtains verdicts only through ``claim_check``, ``absence_check`` and
  ``presence_check``, which route every verdict through measurement_gate.gate_verdict.

The analysis itself stays accessible for research (``GatedSecondaryResult.analysis``) and its summary is still
written to reports, labelled as raw observations; no claim the gate withholds appears as an accepted measurement,
and no verdict resting on a withheld claim or an invalid measurement can be PASS. The lab self-validation cases
(dsp_lab.runner.cases_m2_2) are exempt: they compare the analyser with constructed ground truth and make no claim
about a device. tests/integration/test_secondary_acceptance.py enforces that no other production module calls the
analysis directly.

Claim outcomes:
  absence   established | not_established (an arrival was observed) | withheld
  presence  established (a supporting arrival exists) | not_established | withheld
  estimates the main path and the supporting arrivals, or withheld
  cause     never established by one measurement; per-arrival statuses are passed through only when permitted
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from dsp_lab.analysis import secondary
from dsp_lab.runner import measurement_gate as gate
from dsp_lab.runner.framework import Check, check
from dsp_lab.runner.policy import ERROR, Tolerance

ACCEPTANCE_ID = "secondary-path-acceptance"
ACCEPTANCE_REVISION = 1
GATE_ID = "measurement-validity-gate"

ESTABLISHED, NOT_ESTABLISHED, WITHHELD = "established", "not_established", "withheld"
OBSERVATION = "observation"
RAW_LABEL = ("raw observations of the secondary-path analysis: accessible for research; the claims a measurement "
             "supports are in secondary_paths_validity")


@dataclass
class GatedSecondaryResult:
    """A secondary-path analysis with the claims the measurement-validity gate permits."""
    analysis: Any                      # SecondaryPathAnalysis: raw observations (research access)
    validity: gate.Validity
    absence: str
    presence: str
    supporting: list[dict[str, Any]]
    declared: list[dict[str, Any]]

    def withheld_by(self, claim: str) -> list[str]:
        if self.validity.status == gate.INVALID:
            return self.validity.codes
        return [c.code for c in self.validity.conditions if claim in c.withheld]

    @property
    def estimates(self) -> dict[str, Any] | None:
        """Main-path and supporting-arrival estimates, or None when the gate withholds estimates."""
        if not self.validity.permits("estimates"):
            return None
        m = self.analysis.main
        return {"main": {"time_samples": m["time_samples"], "amplitude": m["amplitude"]},
                "arrivals": [{"delay_samples": a["estimate"]["delay_samples"],
                              "amplitude_rel": a["estimate"]["amplitude_rel"],
                              "level_db_re_main": a["estimate"]["level_db_re_main"]} for a in self.supporting]}

    def record(self) -> dict[str, Any]:
        """JSON record written beside the raw summary (measurements.secondary_paths_validity)."""
        sens = self.validity.sensitivity or {}
        return {"acceptance": ACCEPTANCE_ID, "acceptance_revision": ACCEPTANCE_REVISION,
                **self.validity.as_dict(),
                "claims": {"absence": self.absence, "presence": self.presence,
                           "estimates": ESTABLISHED if self.estimates is not None else WITHHELD,
                           "cause": "not_established_by_one_measurement" if self.validity.permits("cause")
                           else WITHHELD},
                "withheld_by": {c: self.withheld_by(c) for c in gate.CLAIMS if self.withheld_by(c)},
                "supporting_arrivals": [round(float(a["estimate"]["delay_samples"]), 6) for a in self.supporting]
                if self.presence == ESTABLISHED else [],
                "estimates": self.estimates,
                "minimum_detectable_level_db_re_main_worst": sens.get("min_detectable_level_db_re_main_worst"),
                "declared_paths": self.declared,
                "scope": scope_statement(self.validity)}


def scope_statement(v: gate.Validity) -> str:
    if v.status == gate.INVALID:
        return "invalid: no claim is permitted (" + ", ".join(v.codes) + ")"
    if "OUTSIDE_VALIDATED_BANDWIDTH" in v.codes:
        return (f"outside the validated scope: upper valid frequency {v.upper_valid_hz:g} Hz is below "
                f"{gate.MIN_VALIDATED_UPPER_HZ:g} Hz (F-M2.2-C1); observations only, no claim")
    if v.status == gate.RESTRICTED:
        return "restrictions " + ", ".join(v.codes)
    return "within the validated scope"


def _declared(an, v: gate.Validity, supporting: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sup = {id(a) for a in supporting}
    out = []
    for dp in an.declared_paths:
        rec = {"name": dp["name"], "raw_status": dp["status"]}
        if dp["status"] == "detected":
            arr = an.arrivals[dp["matched_arrival"]]
            if not v.permits("presence"):
                rec.update(claim=WITHHELD, withheld_by=[c.code for c in v.conditions if "presence" in c.withheld]
                           or v.codes)
            elif id(arr) in sup:
                rec.update(claim="presence_established")
            else:
                rec.update(claim="observed_only", reason="the matched arrival is not a supporting arrival (untrusted, "
                                                         "ambiguous, before the main path or in an ill-conditioned "
                                                         "pair)")
        elif dp["status"] == "not_detected":
            if v.permits("absence"):
                rec.update(claim="absence_established_below_bound",
                           upper_bound_db_re_main=dp.get("upper_bound_db_re_main"))
            else:
                rec.update(claim=WITHHELD, withheld_by=[c.code for c in v.conditions if "absence" in c.withheld]
                           or v.codes)
        else:
            rec.update(claim="not_assessable")
        out.append(rec)
    return out


def evaluate(an, est=None) -> GatedSecondaryResult:
    """Gate a finished analysis. ``est`` is the transfer estimate of a deconvolution (None for a direct impulse
    response, whose band is the full band)."""
    v = gate.assess(an, est)
    if not v.permits("absence"):
        absence = WITHHELD
    elif any(a["interpretation"]["class"] in (secondary.SECONDARY, secondary.AMBIGUOUS) for a in an.arrivals):
        absence = NOT_ESTABLISHED
    else:
        absence = ESTABLISHED
    supporting = gate.supporting_arrivals(an, v) if v.status != gate.INVALID else []
    if not v.permits("presence"):
        presence = WITHHELD
    else:
        presence = ESTABLISHED if supporting else NOT_ESTABLISHED
    return GatedSecondaryResult(an, v, absence, presence, supporting, _declared(an, v, supporting))


def analyse_and_gate(ir, est=None, **kwargs: Any) -> GatedSecondaryResult:
    """Run the frozen analysis and the gate together: the only production call of secondary.analyse."""
    return evaluate(secondary.analyse(ir, est, **kwargs), est)


# ----------------------------------------------------------------------------------------------- reporting

def metrics(res: GatedSecondaryResult, metric) -> list[dict[str, Any]]:
    """Report metrics. Observation counts are labelled observations; estimates the gate withholds carry no value
    (value_status 'withheld') and keep the observed value as raw_value; the claim outcomes are explicit."""
    an, v = res.analysis, res.validity
    MS, RS = secondary.METHOD_ID, secondary.METHOD_REVISION
    tag = {"gate_status": v.status}
    out = [metric("secondary_paths_status", "", an.status, MS, RS, claim=OBSERVATION, **tag),
           metric("secondary_paths_validity", "", v.status, GATE_ID, gate.GATE_REVISION, claim="validity", **tag),
           metric("secondary_paths_restrictions", "", ",".join(v.codes) or "none", GATE_ID, gate.GATE_REVISION,
                  claim="validity", **tag),
           metric("secondary_paths_absence", "", res.absence, ACCEPTANCE_ID, ACCEPTANCE_REVISION, claim="absence",
                  withheld_by=res.withheld_by("absence"), **tag),
           metric("secondary_paths_presence", "", res.presence, ACCEPTANCE_ID, ACCEPTANCE_REVISION, claim="presence",
                  withheld_by=res.withheld_by("presence"), **tag)]
    if an.status != "assessed":
        return out
    summ = an.summary()
    cc = summ["class_counts"]
    trusted = [a for a in an.detections() if a["trust"]["trusted"]]
    out += [metric("secondary_arrivals", "arrivals", cc[secondary.SECONDARY], MS, RS, claim=OBSERVATION, **tag),
            metric("secondary_arrivals_trusted", "arrivals", len(trusted), MS, RS, claim=OBSERVATION, **tag),
            metric("supporting_secondary_arrivals", "arrivals",
                   len(res.supporting) if res.presence == ESTABLISHED else None, ACCEPTANCE_ID, ACCEPTANCE_REVISION,
                   claim="presence", **tag),
            metric("ambiguous_arrivals", "arrivals", cc[secondary.AMBIGUOUS], MS, RS, claim=OBSERVATION, **tag),
            metric("reconstruction_artifacts", "features", cc[secondary.ARTIFACT], MS, RS, claim=OBSERVATION, **tag)]
    st = max(an.detections(), key=lambda a: abs(a["estimate"]["amplitude_rel"]), default=None)
    permitted = res.estimates is not None and st is not None and any(st is a for a in res.supporting)
    for name, unit, key in (("strongest_secondary_arrival_db_re_main", "dB", "level_db_re_main"),
                            ("strongest_secondary_arrival_delay_samples", "samples", "delay_samples")):
        raw = st["estimate"][key] if st else None
        if permitted or st is None:
            out.append(metric(name, unit, raw, MS, RS, claim="estimates", **tag))
        else:
            rec = metric(name, unit, None, MS, RS, claim="estimates", raw_value=raw,
                         withheld_by=res.withheld_by("estimates") or ["NOT_A_SUPPORTING_ARRIVAL"], **tag)
            rec["value_status"] = "withheld"
            out.append(rec)
    return out


def notes(res: GatedSecondaryResult) -> list[str]:
    """Report notes, the gate statement first. No unqualified absence or presence statement is produced."""
    an, v = res.analysis, res.validity
    head = {gate.VALID: "SECONDARY PATHS (measurement-validity gate): valid within the validated scope.",
            gate.RESTRICTED: "SECONDARY PATHS RESTRICTED (measurement-validity gate): ",
            gate.INVALID: "SECONDARY PATHS INVALID (measurement-validity gate): "}[v.status]
    if v.status != gate.VALID:
        withheld = [c for c in gate.CLAIMS if not v.permits(c)]
        head += scope_statement(v) + "; claims withheld: " + (", ".join(withheld) or "none") + \
            ". Observations below are reported, not accepted."
    out = [head]
    if an.status != "assessed":
        out.append("Secondary paths: not assessable (" + "; ".join(an.trust.get("reasons", [])) + ").")
        return out
    obs = []
    for a in an.arrivals:
        c = a["interpretation"]["class"]
        if c in (secondary.SECONDARY, secondary.AMBIGUOUS):
            e = a["estimate"]
            obs.append(f"{c.replace('_', ' ')} at {e['delay_samples']:+.3f} samples, {e['level_db_re_main']:.1f} dB re "
                       f"main ({'trusted' if a['trust']['trusted'] else 'diagnostic only'})")
    if obs:
        out.append("Secondary paths observed: " + "; ".join(obs[:8]) + (" ..." if len(obs) > 8 else "") + ".")
    if res.absence == ESTABLISHED:
        lvl = (v.sensitivity or {}).get("min_detectable_level_db_re_main_worst")
        out.append("Secondary paths: no arrival above the detection threshold; absence established within the "
                   "validated scope" + (f" down to {lvl:.1f} dB re main (worst case over the searched range)"
                                        if lvl is not None else "") + ".")
    elif res.absence == WITHHELD and not obs:
        out.append("Secondary paths: no arrival was detected, but absence is NOT established (withheld by "
                   + ", ".join(res.withheld_by("absence")) + ").")
    out.append("Presence of a secondary path: " + {
        ESTABLISHED: f"established by {len(res.supporting)} supporting arrival(s).",
        NOT_ESTABLISHED: "not established (no trusted arrival after the main path outside an ill-conditioned pair).",
        WITHHELD: "withheld by " + ", ".join(res.withheld_by("presence")) + "."}[res.presence])
    out.append("The physical cause of an arrival is not established from one measurement (echo, reflection and "
               "delayed parallel path give the same impulse response).")
    return out


# ------------------------------------------------------------------------------------------- verdicts

def claim_check(res: GatedSecondaryResult, label: str, claim: str, unit: str, measured: Any, expected: Any,
                tol: Tolerance, reference: str) -> Check:
    """A policy check whose verdict rests on ``claim``: evaluated normally, then mapped through the gate (ERROR when
    the measurement is invalid or the claim is withheld; never PASS)."""
    c = check(label, unit, measured, expected, tol, reference)
    verdict, why = gate.gate_verdict(c.verdict, res.validity, claim, res.analysis)
    if verdict != c.verdict:
        c.verdict, c.reason = verdict, f"{why} (ungated result: {c.verdict}: {c.reason})"
    return c


_EXACT = Tolerance("exact", None, "claim", "The claim must be established by the gated measurement.",
                   category="analyzer_tolerance")


def absence_check(res: GatedSecondaryResult, label: str, reference: str) -> Check:
    """PASS only when absence is established; FAIL when an arrival was observed; ERROR when withheld."""
    c = claim_check(res, label, "absence", "claim", res.absence, ESTABLISHED, _EXACT, reference)
    if res.absence == WITHHELD:
        c.verdict = ERROR
    return c


def presence_check(res: GatedSecondaryResult, label: str, reference: str) -> Check:
    """PASS only when presence is established by a supporting arrival; FAIL when not established; ERROR when
    withheld."""
    c = claim_check(res, label, "presence", "claim", res.presence, ESTABLISHED, _EXACT, reference)
    if res.presence == WITHHELD:
        c.verdict = ERROR
    return c


# ------------------------------------------------------------------------------------------- report audit

def ungated_records(report: dict[str, Any]) -> list[str]:
    """Test ids of report records carrying a secondary-path result without a gate record (produced before the gate
    or by a path that bypassed it): such results are rendered as UNGATED observations."""
    return [str(r.get("test_id")) for r in report.get("results", [])
            if isinstance(r, dict) and isinstance(r.get("measurements"), dict)
            and "secondary_paths" in r["measurements"] and "secondary_paths_validity" not in r["measurements"]]
