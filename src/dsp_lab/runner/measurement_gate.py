"""Measurement-validity gate for secondary-path analyses (M2.2 targeted closure, review document 13 section 6).

Orchestration layer. The gate reads a finished ``SecondaryPathAnalysis`` (and the transfer estimate of a
deconvolution), never changes it, and states which claims a downstream acceptance may draw from it. The frozen
measurement algorithm (configuration 7.0.0, method revision 3) is not modified: the gate enforces the accepted
limitations as scope restrictions after the measurement.

Status: ``valid`` (every claim permitted), ``restricted`` (some claims withheld; the measurement is reported) or
``invalid`` (no claim permitted). Claims:
  absence    "no secondary path above the threshold" (a negative result)
  presence   "a secondary path is present" (from trusted secondary arrivals)
  estimates  delays, levels and the main-path estimate used quantitatively
  cause      a physical-cause attribution of an arrival

Conditions (code -> limitation; effect):
  NOT_ASSESSED, ANALYSIS_UNTRUSTED       invalid
  PURSUIT_LIMIT                          LIM-90; invalid (the result stopped at its iteration or component limit)
  OUTSIDE_VALIDATED_BANDWIDTH            F-M2.2-C1; upper valid frequency below 2.5 kHz: no claim
  RESTRICTED_SENSITIVITY                 LIM-86; threshold >= 20 dB above the noise threshold somewhere in the
                                         searched region: absence withheld; regions and levels reported
  AMBIGUOUS_OR_UNTRUSTED_ARRIVALS        LIM-88/LIM-87; absence withheld (an unresolved observation is not absence);
                                         those arrivals support no presence or cause claim
  PRE_MAIN_TRUSTED_ARRIVAL               LIM-88; a trusted arrival before the main path (a truncated-FIR end feature
                                         can appear as one): cause withheld for it
  ILL_CONDITIONED_PAIR                   LIM-93; near-coincident opposite-sign components: estimates withheld

``gate_verdict`` maps a policy verdict through the gate: a verdict that rests on a withheld claim, or on an invalid
measurement, becomes ERROR (never PASS), following the policy rule that invalid measurements are ERROR.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from dsp_lab.runner.policy import ERROR, SKIP

GATE_REVISION = 1
VALID, RESTRICTED, INVALID = "valid", "restricted", "invalid"
CLAIMS = ("absence", "presence", "estimates", "cause")

MIN_VALIDATED_UPPER_HZ = 2500.0      # lowest upper sweep frequency of the validated statistical population
SENSITIVITY_RESTRICTION_DB = 20.0    # threshold this far above the noise threshold restricts sensitivity
PAIR_SEPARATION_SAMPLES = 1.0        # LIM-93: components closer than this ...
PAIR_CANCELLATION = 0.5              # ... with |a_i + a_j| < this x max(|a_i|, |a_j|)

SECONDARY, AMBIGUOUS = "secondary_arrival", "ambiguous"


@dataclass
class Condition:
    code: str
    limitation: str
    withheld: tuple[str, ...]
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "limitation": self.limitation, "withheld": list(self.withheld),
                "detail": self.detail}


@dataclass
class Validity:
    status: str
    conditions: list[Condition]
    sensitivity: dict[str, Any]
    upper_valid_hz: float | None
    gate_revision: int = GATE_REVISION

    def permits(self, claim: str) -> bool:
        if claim not in CLAIMS:
            raise ValueError(f"unknown claim {claim!r}: one of {CLAIMS}")
        if self.status == INVALID:
            return False
        return not any(claim in c.withheld for c in self.conditions)

    @property
    def codes(self) -> list[str]:
        return [c.code for c in self.conditions]

    def as_dict(self) -> dict[str, Any]:
        return {"gate_revision": self.gate_revision, "status": self.status,
                "permitted_claims": [c for c in CLAIMS if self.permits(c)],
                "conditions": [c.as_dict() for c in self.conditions], "sensitivity": self.sensitivity,
                "upper_valid_hz": self.upper_valid_hz}


def _upper_valid_hz(an, est) -> float | None:
    if est is None:                                   # direct capture: full band (K = 1)
        return float(an.sample_rate) / 2.0
    mv = np.asarray(est.magnitude_valid)
    if not np.any(mv):
        return None
    return float(np.asarray(est.frequencies_hz)[mv].max())


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    cuts = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate([[idx[0]], idx[cuts + 1]])
    ends = np.concatenate([idx[cuts], [idx[-1]]])
    return [(int(a), int(b)) for a, b in zip(starts, ends)]


def sensitivity(an) -> dict[str, Any]:
    """Threshold relative to the noise threshold (or the numerical floor where the noise is zero) over the searched
    region outside the main lobe; the minimum detectable level relative to the main path; the restricted regions."""
    th = np.asarray(an.threshold, dtype=np.float64)
    n = th.size
    a0 = abs(float(an.main["amplitude"]))
    peak = float(an.main["kernel_peak_value"]) / float(an.main["amplitude"]) if an.main["amplitude"] else 1.0
    floor = a0 * 10.0 ** (float(an.thresholds["numerical_db_re_main"]) / 20.0)
    ref = np.maximum(float(an.noise.get("z", 0.0)) * np.asarray(an.noise_sigma, dtype=np.float64), floor)
    search = np.asarray(an.search, dtype=bool).copy()
    d0 = int(round(float(an.main["time_samples"])))
    hw = int(an.kernel.get("main_lobe_halfwidth_samples") or 0)
    search[(d0 + np.arange(-hw, hw + 1)) % n] = False
    ok = search & (ref > 0.0)
    if not np.any(ok):
        return {"assessed": False}
    ratio_db = np.full(n, -np.inf)
    ratio_db[ok] = 20.0 * np.log10(th[ok] / ref[ok])
    restricted = ok & (ratio_db >= SENSITIVITY_RESTRICTION_DB)
    level_db = np.full(n, np.inf)
    level_db[ok] = 20.0 * np.log10(th[ok] / (a0 * abs(peak)))
    regions = []
    for a, b in _runs(restricted):
        regions.append({"from_samples_re_main": a - d0, "to_samples_re_main": b - d0,
                        "max_threshold_over_noise_db": float(np.max(ratio_db[a:b + 1])),
                        "min_detectable_level_db_re_main": float(np.max(level_db[a:b + 1]))})
    regions.sort(key=lambda r: -r["max_threshold_over_noise_db"])
    return {"assessed": True, "searched_samples": int(np.count_nonzero(ok)),
            "restricted_samples": int(np.count_nonzero(restricted)),
            "restricted_fraction": float(np.count_nonzero(restricted) / np.count_nonzero(ok)),
            "max_threshold_over_noise_db": float(np.max(ratio_db[ok])),
            "min_detectable_level_db_re_main_worst": float(np.max(level_db[ok])),
            "min_detectable_level_db_re_main_best": float(np.min(level_db[ok])),
            "restriction_rule_db": SENSITIVITY_RESTRICTION_DB, "restricted_regions": regions[:8],
            "restricted_region_count": len(regions)}


def _ill_conditioned_pairs(components: list[tuple[float, float]]) -> list[dict[str, Any]]:
    out = []
    for i in range(len(components)):
        for j in range(i + 1, len(components)):
            (ai, di), (aj, dj) = components[i], components[j]
            if abs(di - dj) < PAIR_SEPARATION_SAMPLES and ai * aj < 0.0 \
                    and abs(ai + aj) < PAIR_CANCELLATION * max(abs(ai), abs(aj)):
                out.append({"components": [i, j], "delays": [di, dj], "amplitudes": [ai, aj]})
    return out


def assess(an, est=None) -> Validity:
    """Validity of one secondary-path analysis for downstream claims."""
    if an.status != "assessed" or an.main is None:
        return Validity(INVALID, [Condition("NOT_ASSESSED", "-", CLAIMS, {"status": an.status})], {}, None)
    conds: list[Condition] = []
    invalid = False
    if not an.trust.get("trusted", False):
        invalid = True
        conds.append(Condition("ANALYSIS_UNTRUSTED", "-", CLAIMS, {"reasons": list(an.trust.get("reasons", []))}))
    pursuit = an.diagnostics.get("pursuit") or {}
    limited = bool(an.diagnostics.get("residual_summary", {}).get("component_limit_reached")) \
        or pursuit.get("limit") is not None
    if limited:
        invalid = True
        conds.append(Condition("PURSUIT_LIMIT", "LIM-90", CLAIMS,
                               {"limit": pursuit.get("limit") or "components", "iterations": pursuit.get("iterations"),
                                "statement": "the analysis stopped at its limit: not converged, not trusted"}))
    upper = _upper_valid_hz(an, est)
    if upper is not None and upper < MIN_VALIDATED_UPPER_HZ:
        conds.append(Condition("OUTSIDE_VALIDATED_BANDWIDTH", "F-M2.2-C1", CLAIMS,
                               {"upper_valid_hz": upper, "minimum_validated_hz": MIN_VALIDATED_UPPER_HZ}))
    sens = sensitivity(an)
    if sens.get("assessed") and sens["restricted_samples"] > 0:
        conds.append(Condition("RESTRICTED_SENSITIVITY", "LIM-86", ("absence",),
                               {"restricted_fraction": sens["restricted_fraction"],
                                "max_threshold_over_noise_db": sens["max_threshold_over_noise_db"],
                                "regions": sens["restricted_regions"][:3]}))
    unresolved = [a for a in an.arrivals if a["interpretation"]["class"] in (SECONDARY, AMBIGUOUS)
                  and not a["trust"]["trusted"]]
    if unresolved:
        conds.append(Condition("AMBIGUOUS_OR_UNTRUSTED_ARRIVALS", "LIM-87/LIM-88", ("absence",),
                               {"arrivals": [round(float(a["estimate"]["delay_samples"]), 3) for a in unresolved][:16],
                                "statement": "reported, not claimed: no presence or cause claim rests on them"}))
    pre = [a for a in an.arrivals if a["interpretation"]["class"] == SECONDARY and a["trust"]["trusted"]
           and float(a["estimate"]["delay_samples"]) < 0.0]
    if pre:
        conds.append(Condition("PRE_MAIN_TRUSTED_ARRIVAL", "LIM-88", ("cause",),
                               {"arrivals": [round(float(a["estimate"]["delay_samples"]), 3) for a in pre],
                                "statement": "a trusted arrival before the main path may be a filter end feature"}))
    pairs = _ill_conditioned_pairs([tuple(map(float, c)) for c in an.components])
    if pairs:
        conds.append(Condition("ILL_CONDITIONED_PAIR", "LIM-93", ("estimates",), {"pairs": pairs[:8]}))
    status = INVALID if invalid else (RESTRICTED if conds else VALID)
    return Validity(status, conds, sens, upper)


def supporting_arrivals(an, validity: Validity) -> list[dict[str, Any]]:
    """Trusted secondary arrivals a presence claim may rest on: after the main path (LIM-88) and not part of an
    ill-conditioned pair (LIM-93)."""
    paired = [d for c in validity.conditions if c.code == "ILL_CONDITIONED_PAIR"
              for p in c.detail["pairs"] for d in p["delays"]]
    d0 = float(an.main["time_samples"])

    def in_pair(a) -> bool:            # reported (weighted) estimates differ slightly from the fitted components
        t = d0 + float(a["estimate"]["delay_samples"])
        return any(abs(t - d) < 0.5 for d in paired)
    return [a for a in an.arrivals if a["interpretation"]["class"] == SECONDARY and a["trust"]["trusted"]
            and float(a["estimate"]["delay_samples"]) >= 0.0 and not in_pair(a)]


def presence_supported(an, validity: Validity) -> bool:
    """A presence claim needs a gate that permits presence and at least one supporting arrival."""
    return validity.permits("presence") and bool(supporting_arrivals(an, validity))


def gate_verdict(verdict: str, validity: Validity, claim: str, an=None) -> tuple[str, str | None]:
    """Policy verdict after the gate: ERROR when the measurement is invalid or the claim the verdict rests on is
    withheld (never PASS from an invalid measurement or an uncertain negative). A presence claim also needs a
    supporting arrival (pass the analysis as ``an``). SKIP is kept."""
    if verdict == SKIP:
        return verdict, None
    if validity.status == INVALID:
        return ERROR, f"measurement invalid ({', '.join(validity.codes)})"
    if not validity.permits(claim):
        why = [c.code for c in validity.conditions if claim in c.withheld]
        return ERROR, f"claim '{claim}' withheld by the measurement gate ({', '.join(why)})"
    if claim == "presence":
        if an is None:
            return ERROR, "a presence claim needs the analysis to identify its supporting arrivals"
        if not supporting_arrivals(an, validity):
            return ERROR, "no supporting arrival: no trusted secondary arrival after the main path outside an " \
                          "ill-conditioned pair"
    return verdict, None


# ----------------------------------------------------------------------------- LIM-94: identical inputs

def capture_digest(*arrays: np.ndarray) -> str:
    """SHA-256 over the little-endian float64 bytes of the arrays, each prefixed by its length."""
    h = hashlib.sha256()
    for a in arrays:
        b = np.ascontiguousarray(a, dtype="<f8").tobytes()
        h.update(len(b).to_bytes(8, "little"))
        h.update(b)
    return h.hexdigest()


class DigestRequired(ValueError):
    """An identical-input claim was made without the digests that establish it."""


def identical_inputs(a: dict[str, Any], b: dict[str, Any], key: str = "input_sha256") -> bool:
    """Inputs are identical only when both records carry a digest and the digests are equal. A record without a
    digest cannot support the claim: DigestRequired is raised rather than an assumption made."""
    da, db = a.get(key), b.get(key)
    if not (isinstance(da, str) and isinstance(db, str) and len(da) == 64 and len(db) == 64):
        raise DigestRequired(f"identical-input comparison needs '{key}' (SHA-256) in both records")
    return da == db
