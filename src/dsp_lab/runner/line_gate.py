"""Line-claim gate: LIM-101 enforcement for line measurements (M2.3 Stage C; contract C20; gate revisions 1 and 2).

Normative definition: docs/M2_3_STAGE_C_DESIGN.md section 6. Applies to any Stage B line measurement
(dsp_lab.analysis.lines.LineMeasurement). For every line it decides three claims:

  presence            "detected" may be stated (permitted / conditional / withheld)
  amplitude_interval  the confidence interval may be stated (permitted / conditional / approximate / withheld)
  non_detection       "not detected; detection limit A90" may be stated (permitted / conditional / withheld);
                      never "absent"

A withheld claim states nothing about the line. A withheld measurement is never read as an absent spectral
component. The r2-protected runner/measurement_gate.py is not modified; this is a separate gate.

Revision 2 (docs/M2_3_GATE_REVISION_2_DESIGN.md; evaluate(..., revision=2)) adds a fourth claim, phase_interval, and
restrictions on overlapping lines, unmodelled neighbours, the model-check margin and the detection limit. It starts
from the revision-1 record and only restricts it. Revision 1 is the default and is unchanged.

Revision 2.1 (docs/M2_3_GATE_REVISION_2_CORRECTION.md; evaluate(..., revision=3)) starts from the revision-2 record
and only restricts it: with a weighting whose leakage is not bounded (rectangular) every claim is at best
conditional on no unmodelled component. Revision 2 is unchanged.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

import numpy as np
from scipy import optimize, stats

from dsp_lab.analysis import folding, lines as L

GATE_ID = "line-claims"
GATE_REVISION = 1
MIN_RESIDUAL_MARGIN = 50          # N - 2p for a residual-based sigma (round-3 decision, CQ-12)
MIN_NOISE_DOF = 50                # SHORT_RECORD below this noise dof (any source)
LOW_SNR_RATIO_DEFAULT = 3.0       # delta-method validity (M2.6 round 3: DELTA_METHOD_MIN_SNR); config low_snr_ratio
COLOUR_ALPHA = 0.001              # two-sided, Bonferroni over the lines
COLOUR_HALF_BINS = 4
COLOUR_MAX_SEGMENT = 1024
COLOUR_MIN_SEGMENT = 32
DETECTION_LIMIT_PD = 0.9

PERMITTED, CONDITIONAL, APPROXIMATE, WITHHELD, NOT_APPLICABLE = (
    "permitted", "conditional", "approximate", "withheld", "not_applicable")
CONSTANTS = {"min_residual_margin": MIN_RESIDUAL_MARGIN, "min_noise_dof": MIN_NOISE_DOF,
             "colour_alpha": COLOUR_ALPHA, "colour_half_bins": COLOUR_HALF_BINS,
             "colour_segment": [COLOUR_MIN_SEGMENT, COLOUR_MAX_SEGMENT], "detection_limit_pd": DETECTION_LIMIT_PD,
             "status": "provisional gate constants (design section 6); configuration candidate at plan R15 step 10"}

_RANK = {PERMITTED: 0, APPROXIMATE: 1, CONDITIONAL: 2, WITHHELD: 3}


@dataclass(frozen=True)
class Condition:
    code: str
    limitation: str
    lines: tuple[int, ...] | None          # None: every line
    effect: str
    detail: str

    def record(self) -> dict[str, Any]:
        return {"code": self.code, "limitation": self.limitation,
                "lines": "all" if self.lines is None else list(self.lines), "effect": self.effect,
                "detail": self.detail}


def colour_test(noise: Any, fs: Any, freqs: list, alpha: float) -> dict[str, Any]:
    """Local-to-mean PSD ratio of a noise reference at each line (design section 6.1). Under white Gaussian noise the
    ratio is F(dof_local, dof_mean); two-sided p-value. Returns {'feasible': False} when the reference is too short."""
    n = np.asarray(noise, dtype=np.float64).ravel()
    fs = folding.rational(fs, "sample rate")
    seg = 2 ** int(math.floor(math.log2(max(n.size / 16, 1))))
    seg = min(seg, COLOUR_MAX_SEGMENT)
    if seg < COLOUR_MIN_SEGMENT:
        return {"feasible": False, "reason": f"noise reference of {n.size} samples is too short for segments of "
                                             f">= {COLOUR_MIN_SEGMENT}"}
    S = n.size // seg
    P = (np.abs(np.fft.rfft(n[:S * seg].reshape(S, seg), axis=1)) ** 2).sum(axis=0)   # pooled over segments
    half = seg // 2
    # P[b] (2 / (seg sigma^2)) ~ chi^2_{2S} for interior bins; P[b] / (seg sigma^2) ~ chi^2_S at DC and Nyquist
    dof = np.full(half + 1, 2.0 * S)
    dof[0] = dof[half] = float(S)
    wP = (dof / S) * P                     # sum over bins of wP / (seg sigma^2) is chi^2 with sum(dof) dof
    rows = []
    for f in freqs:
        c = int(round(float(Fraction(str(f))) * seg / float(fs)))
        lo, hi = max(0, c - COLOUR_HALF_BINS), min(half, c + COLOUR_HALF_BINS)
        local = list(range(lo, hi + 1))
        rest = [b for b in range(1, half) if b < lo or b > hi]
        dl, dm = float(dof[local].sum()), float(dof[rest].sum())
        num, den = float(wP[local].sum()) / dl, float(wP[rest].sum()) / dm
        ratio = num / den if den > 0 else math.inf
        cdf = float(stats.f.cdf(ratio, dl, dm))
        pv = 2.0 * min(cdf, 1.0 - cdf)
        rows.append({"frequency_hz": str(f), "bins": [lo, hi], "ratio": ratio, "dof": [dl, dm], "p_value": pv,
                     "coloured": pv < alpha})
    return {"feasible": True, "segment": seg, "segments": S, "alpha": alpha, "lines": rows}


def detection_limit(k: int, cov: np.ndarray, nu: float, alpha: float, pd: float = DETECTION_LIMIT_PD) -> float | None:
    """Worst-phase amplitude whose detection probability is pd at alpha (non-central F; design section 6)."""
    if not (math.isfinite(nu) and nu > 0) or alpha <= 0:
        return None
    fcrit = float(stats.f.isf(alpha, k, nu))

    def g(lam: float) -> float:
        return float(stats.ncf.sf(fcrit, k, nu, lam)) - pd

    hi = 1.0
    while g(hi) < 0:
        hi *= 2.0
        if hi > 1e9:
            return None
    lam = float(optimize.brentq(g, 0.0, hi, xtol=1e-10, rtol=1e-12))
    s = float(np.linalg.eigvalsh(np.atleast_2d(cov)).max())
    return math.sqrt(lam * s)


def _low_snr_lines(m: L.LineMeasurement) -> tuple[int, ...]:
    return tuple(r["index"] for r in m.lines if r["amplitude_interval"]["low_snr"])


def evaluate(m: L.LineMeasurement, *, noise: Any = None, revision: int = 1) -> dict[str, Any]:
    """Conditions and per-line claims for a line measurement. ``revision`` 1 (default): design section 6 of
    docs/M2_3_STAGE_C_DESIGN.md, unchanged. ``revision`` 2: docs/M2_3_GATE_REVISION_2_DESIGN.md (never less
    restrictive than revision 1). ``revision`` 3: "revision 2.1", docs/M2_3_GATE_REVISION_2_CORRECTION.md (never
    less restrictive than revision 2)."""
    if revision == 1:
        return _evaluate_r1(m, noise=noise)
    if revision == 2:
        return _evaluate_r2(m, noise=noise)
    if revision == 3:
        return _evaluate_r3(m, noise=noise)
    raise ValueError(f"unknown line-claim gate revision {revision!r}; 1, 2 or 3 (3 is revision 2.1)")


def _evaluate_r1(m: L.LineMeasurement, *, noise: Any = None) -> dict[str, Any]:
    """Conditions and per-line claims for a line measurement (design section 6)."""
    nl = len(m.lines)
    p = len(m.columns)
    conds: list[Condition] = []
    src = m.noise["source"]
    nu = float(m.noise["dof"])
    unresolved = tuple(r["index"] for r in m.lines if r["resolution"] != L.RESOLVED)
    if unresolved:
        conds.append(Condition("UNRESOLVED_COMPONENT", "LIM-101", unresolved, "all claims withheld for these lines",
                               "canonical correlation above max_line_correlation (C19); withheld is not absence"))
    colour = None
    if src == "residual":
        conds.append(Condition("NOISE_MODEL_UNVERIFIED", "LIM-101", None,
                               "non_detection withheld; presence and interval conditional on white noise",
                               "no noise reference: the white-noise model is assumed, not checked"))
        if m.n - 2 * p < MIN_RESIDUAL_MARGIN:
            conds.append(Condition("RESIDUAL_DOF_INSUFFICIENT", "LIM-101", None, "all claims withheld",
                                   f"residual noise with N - 2p = {m.n - 2 * p} < {MIN_RESIDUAL_MARGIN}"))
        if m.weighting != "rectangular":
            conds.append(Condition("DOF_APPROXIMATE", "LIM-101", None, "interval and detection approximate",
                                   "residual noise with non-0/1 weights: estimate and residual are dependent; "
                                   "Satterthwaite nu is a two-moment approximation"))
    else:
        if noise is None:
            conds.append(Condition("NOISE_MODEL_UNVERIFIED", "LIM-101", None,
                                   "non_detection withheld; presence and interval conditional on white noise",
                                   "the noise reference array was not supplied to the gate: whiteness not checked"))
        else:
            colour = colour_test(noise, m.fs, [r["frequency_hz"] for r in m.lines], COLOUR_ALPHA / nl)
            if not colour["feasible"]:
                conds.append(Condition("NOISE_MODEL_UNVERIFIED", "LIM-101", None,
                                       "non_detection withheld; presence and interval conditional on white noise",
                                       colour["reason"]))
            else:
                bad = tuple(i for i, r in enumerate(colour["lines"]) if r["coloured"])
                if bad:
                    conds.append(Condition("COLOURED_NOISE_AT_LINE", "LIM-101", bad,
                                           "all claims withheld for these lines",
                                           "local noise PSD differs from the mean: the white-noise covariance "
                                           "mis-states the uncertainty by about the PSD ratio"))
    if nu < MIN_NOISE_DOF:
        conds.append(Condition("SHORT_RECORD", "LIM-101", None, "amplitude_interval and non_detection withheld",
                               f"noise dof {nu:.3g} < {MIN_NOISE_DOF}"))
    if m.model_check and m.model_check.get("unmodelled_content_suspected"):
        conds.append(Condition("UNMODELLED_CONTENT", "LIM-101", None,
                               "non_detection withheld; intervals labelled model incomplete",
                               "model check (C19) flags unmodelled content"))
    low = float(m.settings.get("low_snr_ratio", LOW_SNR_RATIO_DEFAULT))
    lows = _low_snr_lines(m)
    if lows:
        conds.append(Condition("LOW_SNR", "LIM-101", lows, "amplitude_interval withheld for these lines",
                               f"|c|/u < {low:g}: the delta-method interval is not valid"))

    def applies(c: Condition, i: int) -> bool:
        return c.lines is None or i in c.lines

    claims = []
    for r in m.lines:
        i = r["index"]
        pres, intv, nond = PERMITTED, PERMITTED, PERMITTED
        quals = []
        here = [c for c in conds if applies(c, i)]
        for c in here:
            if c.code in ("UNRESOLVED_COMPONENT", "COLOURED_NOISE_AT_LINE", "RESIDUAL_DOF_INSUFFICIENT"):
                pres = intv = nond = WITHHELD
            elif c.code == "NOISE_MODEL_UNVERIFIED":
                nond = WITHHELD
                pres = max(pres, CONDITIONAL, key=_RANK.get)
                intv = max(intv, CONDITIONAL, key=_RANK.get)
                quals.append("conditional on white noise")
            elif c.code == "SHORT_RECORD":
                intv = nond = WITHHELD
            elif c.code == "DOF_APPROXIMATE":
                pres = max(pres, APPROXIMATE, key=_RANK.get)
                intv = max(intv, APPROXIMATE, key=_RANK.get)
                quals.append("approximate (Satterthwaite dof, dependent residual)")
            elif c.code == "UNMODELLED_CONTENT":
                nond = WITHHELD
                quals.append("model incomplete")
            elif c.code == "LOW_SNR":
                intv = WITHHELD
        det = r["detection"]["detected"]
        if det is True:
            presence = {"status": pres, "value": "detected" if pres != WITHHELD else None}
            non_det = {"status": NOT_APPLICABLE, "detection_limit_amplitude": None}
        else:
            presence = {"status": pres, "value": None}
            lim = None
            if nond != WITHHELD and det is False:
                idx = [k for k, (li, _) in enumerate(m.columns) if li == i]
                lim = detection_limit(len(idx), m.covariance[np.ix_(idx, idx)], nu,
                                      float(r["detection"]["alpha_per_line"]))
            non_det = {"status": nond if det is False else WITHHELD,
                       "statement": "not detected (not absent)" if (det is False and nond != WITHHELD) else None,
                       "detection_limit_amplitude": lim, "detection_limit_pd": DETECTION_LIMIT_PD}
        claims.append({"index": i, "presence": presence, "amplitude_interval": {"status": intv},
                       "non_detection": non_det, "qualifiers": sorted(set(quals)),
                       "conditions": [c.code for c in here]})
    return {"gate": {"id": GATE_ID, "revision": GATE_REVISION}, "constants": CONSTANTS,
            "conditions": [c.record() for c in conds], "colour_test": colour, "claims": claims,
            "rule": "a withheld claim states nothing about the line; withheld is never absence"}


# ----------------------------------------------------------------------------------------------- revision 2
# Normative definition: docs/M2_3_GATE_REVISION_2_DESIGN.md. Every constant is cited there.
PHASE_MIN_SNR = 5.5               # delta phase interval within 0.95 +- 0.005 from rho = 5.44 (M2.6 round 4 L; LIM-104)
PHASE_MAX_ANISOTROPY = 1e-3       # phase coverage shown for an isotropic block only (M2.6 round 4 L flag value)
MAIN_LOBE_HALF_WIDTH_BINS = {"rectangular": Fraction(1), "hann": Fraction(2)}   # first zero of the weight transform
NOT_ASSESSED = "not_assessed"
NOT_ASSESSED_STATEMENT = "not assessed (no statement about presence or absence)"
NOT_DETECTED_STATEMENT = "not detected at the stated detection limit (not absent)"
RULES_R2 = ("a withheld claim states nothing about the line; withheld is never absence",
            "a line that is not detected is reported with its detection limit, or as not assessed; never as absent",
            "an unexplained component is not classified by this gate; its origin is not stated",
            "every claim is at least as restrictive as in gate revision 1")
CONSTANTS_R2 = {"phase_min_snr": PHASE_MIN_SNR, "phase_max_anisotropy": PHASE_MAX_ANISOTROPY,
                "main_lobe_half_width_bins": {k: str(v) for k, v in MAIN_LOBE_HALF_WIDTH_BINS.items()},
                "status": "proposed (docs/M2_3_GATE_REVISION_2_DESIGN.md); from committed M2.6 round-4 evidence"}
_ALL_CLAIMS = ("presence", "amplitude_interval", "phase_interval", "non_detection")


def main_lobe_half_width(weighting: str) -> Fraction | None:
    """First zero of the weight transform in bins of fs/N (design section 3.1); None when not characterised."""
    return MAIN_LOBE_HALF_WIDTH_BINS.get(weighting)


def overlapping_lines(m: L.LineMeasurement, half_width: Fraction) -> tuple[tuple[int, ...], list[dict[str, Any]]]:
    """Lines closer than the main-lobe half-width to another modelled line or to their own image (exact rationals;
    strict inequality). Returns (line indices, records)."""
    fs = folding.rational(m.fs, "sample rate")
    f = [Fraction(r["frequency_hz"]) for r in m.lines]
    hit: set[int] = set()
    recs = []
    for i in range(len(f)):
        for j in range(i + 1, len(f)):
            sp = abs(f[i] - f[j]) * m.n / fs
            if sp < half_width:
                hit.update((i, j))
                recs.append({"lines": [i, j], "kind": "modelled pair", "spacing_bins": float(sp)})
        if m.lines[i]["kind"] == folding.INTERIOR:
            sp = 2 * min(f[i], fs / 2 - f[i]) * m.n / fs
            if sp < half_width:
                hit.add(i)
                recs.append({"lines": [i], "kind": "own image", "spacing_bins": float(sp)})
    return tuple(sorted(hit)), recs


def _residual_excess(row: dict[str, Any], alpha: float) -> bool:
    return bool(row["ratio"] > 1.0 and row["p_value"] < alpha)


def residual_check(m: L.LineMeasurement, alpha: float) -> dict[str, Any]:
    """Local-to-mean PSD of the fit residual at every line (design section 3.2): the revision-1 statistic applied to
    the residual. An excess flags a suspected unmodelled neighbour; its origin is not classified."""
    r = np.asarray(m.residual, dtype=np.float64)
    freqs = [x["frequency_hz"] for x in m.lines]
    if not np.any(r):
        return {"feasible": True, "alpha": alpha, "excess_lines": [], "lines": [],
                "note": "residual is identically zero: nothing to test"}
    ct = colour_test(r, m.fs, freqs, alpha)
    if not ct["feasible"]:
        return {"feasible": False, "reason": ct["reason"].replace("noise reference", "residual")}
    ct["excess_lines"] = [i for i, row in enumerate(ct["lines"]) if _residual_excess(row, alpha)]
    ct["note"] = "a passed check is not evidence that no unmodelled component exists"
    return ct


def _phase_snr(r: dict[str, Any]) -> tuple[float, float]:
    """(|c| / sqrt(lambda_max), lambda_max / lambda_min - 1) of an interior line's 2 x 2 covariance block."""
    ev = np.linalg.eigvalsh(np.asarray(r["covariance"], dtype=np.float64))
    lo, hi = float(ev[0]), float(ev[-1])
    if not (math.isfinite(lo) and math.isfinite(hi)) or lo <= 0.0:
        return (math.inf if hi == 0.0 and math.isfinite(lo) else 0.0), math.inf
    return float(r["amplitude"]) / math.sqrt(hi), hi / lo - 1.0


def _restrict(status: str, to: str) -> str:
    """The more restrictive of two statuses; not_applicable stays not_applicable."""
    return status if status == NOT_APPLICABLE else max(status, to, key=_RANK.get)


def _finite(v: float) -> float | None:
    return float(v) if math.isfinite(v) else None


def check_output_r2(res: dict[str, Any]) -> None:
    """Invariants of a revision-2 record (design section 3.5); raises RuntimeError when one is broken."""
    for c in res["claims"]:
        nd = c["non_detection"]
        lim = nd.get("detection_limit_amplitude")
        ok_lim = lim is not None and math.isfinite(lim) and lim > 0.0
        if nd["status"] in (PERMITTED, CONDITIONAL):
            good = nd.get("statement") == NOT_DETECTED_STATEMENT and ok_lim
        elif nd["status"] == NOT_ASSESSED:
            good = nd.get("statement") == NOT_ASSESSED_STATEMENT and lim is None
        else:
            good = nd.get("statement") is None and lim is None
        if not good:
            raise RuntimeError(f"line-claim gate revision 2: non-detection record of line {c['index']} breaks the "
                               "rule 'a limit or not assessed; a withheld claim states nothing'")
        if c["presence"]["status"] == WITHHELD and c["presence"]["value"] is not None:
            raise RuntimeError(f"line-claim gate revision 2: withheld presence of line {c['index']} carries a value")


def _evaluate_r2(m: L.LineMeasurement, *, noise: Any = None) -> dict[str, Any]:
    """Revision 2: the revision-1 record, restricted further (docs/M2_3_GATE_REVISION_2_DESIGN.md)."""
    r1 = _evaluate_r1(m, noise=noise)
    nl, p = len(m.lines), len(m.columns)
    nu = float(m.noise["dof"])
    margin = m.n - 2 * p
    conds: list[Condition] = []

    hw = main_lobe_half_width(m.weighting)
    if hw is None:
        conds.append(Condition("WINDOW_NOT_CHARACTERISED", "LIM-101", None, "all claims withheld",
                               f"no main-lobe width is known for weighting {m.weighting!r}"))
        separation: dict[str, Any] = {"weighting": m.weighting, "main_lobe_half_width_bins": None, "overlaps": []}
    else:
        over, recs = overlapping_lines(m, hw)
        separation = {"weighting": m.weighting, "main_lobe_half_width_bins": str(hw), "overlaps": recs,
                      "rule": "spacing in bins of fs/N strictly below the half-width: every claim withheld"}
        if over:
            conds.append(Condition("OVERLAPPING_COMPONENTS", "LIM-101", over, "all claims withheld for these lines",
                                   f"closer than the main-lobe half-width ({hw} bins, {m.weighting}) to another "
                                   "modelled line or to the line's own image; withheld is not absence"))

    rc = residual_check(m, COLOUR_ALPHA / nl)
    if not rc["feasible"]:
        conds.append(Condition("NEIGHBOUR_CHECK_NOT_ASSESSED", "LIM-101", None,
                               "every claim conditional on no unmodelled neighbouring component", rc["reason"]))
    elif rc["excess_lines"]:
        conds.append(Condition("UNMODELLED_NEIGHBOUR_SUSPECTED", "LIM-101", tuple(rc["excess_lines"]),
                               "all claims withheld for these lines",
                               "local residual power in excess: unmodelled neighbouring component or locally "
                               "coloured noise suspected; origin not classified"))

    if m.noise["source"] != "residual" and margin < MIN_RESIDUAL_MARGIN:
        conds.append(Condition("MODEL_CHECK_UNSUPPORTED", "LIM-101", None,
                               "non_detection withheld; intervals labelled model check not supported",
                               f"N - 2p = {margin} < {MIN_RESIDUAL_MARGIN}: the residual law of the model check is "
                               "outside the evidenced range, so unmodelled content cannot be excluded"))

    phase_meta: dict[int, dict[str, Any]] = {}
    low, aniso_bad = [], []
    for r in m.lines:
        if r["kind"] != folding.INTERIOR:
            continue
        snr, an = _phase_snr(r)
        phase_meta[r["index"]] = {"snr": _finite(snr), "anisotropy": _finite(an)}
        if snr < PHASE_MIN_SNR:
            low.append(r["index"])
        if an > PHASE_MAX_ANISOTROPY:
            aniso_bad.append(r["index"])
    if low:
        conds.append(Condition("PHASE_LOW_SNR", "LIM-104", tuple(low), "phase_interval withheld for these lines",
                               f"|c|/sqrt(lambda_max) < {PHASE_MIN_SNR:g}: the delta-method phase interval "
                               "under-covers (0.933 at 3)"))
    if aniso_bad:
        conds.append(Condition("PHASE_COVERAGE_NOT_SHOWN", "LIM-104", tuple(aniso_bad),
                               "phase_interval withheld for these lines",
                               f"covariance anisotropy > {PHASE_MAX_ANISOTROPY:g}: phase coverage was shown for an "
                               "isotropic block only"))

    level = float(m.settings.get("ci_level", 0.95))
    claims = []
    no_limit: list[int] = []
    for r, c1 in zip(m.lines, r1["claims"]):
        i = r["index"]
        interior = r["kind"] == folding.INTERIOR
        st = {"presence": c1["presence"]["status"], "amplitude_interval": c1["amplitude_interval"]["status"],
              "non_detection": c1["non_detection"]["status"]}
        st["phase_interval"] = _restrict(st["amplitude_interval"], APPROXIMATE) if interior else NOT_APPLICABLE
        quals = list(c1["qualifiers"])
        if interior:
            quals.append("phase coverage shown for a known noise level; estimated-sigma effect not evaluated")
        here = [c for c in conds if c.lines is None or i in c.lines]
        for c in here:
            if c.code in ("WINDOW_NOT_CHARACTERISED", "OVERLAPPING_COMPONENTS", "UNMODELLED_NEIGHBOUR_SUSPECTED"):
                st = {k: _restrict(v, WITHHELD) for k, v in st.items()}
            elif c.code == "NEIGHBOUR_CHECK_NOT_ASSESSED":
                st = {k: _restrict(v, CONDITIONAL) for k, v in st.items()}
                quals.append("conditional on no unmodelled neighbouring component")
            elif c.code == "MODEL_CHECK_UNSUPPORTED":
                st["non_detection"] = _restrict(st["non_detection"], WITHHELD)
                quals.append("model check not supported")
            elif c.code in ("PHASE_LOW_SNR", "PHASE_COVERAGE_NOT_SHOWN"):
                st["phase_interval"] = _restrict(st["phase_interval"], WITHHELD)
        det = r["detection"]["detected"]
        codes = list(c1["conditions"]) + [c.code for c in here]
        presence = {"status": st["presence"],
                    "value": "detected" if (det is True and st["presence"] != WITHHELD) else None}
        if det is True:
            non_det: dict[str, Any] = {"status": NOT_APPLICABLE, "statement": None,
                                       "detection_limit_amplitude": None}
        elif det is False and st["non_detection"] != WITHHELD:
            idx = [k for k, (li, _) in enumerate(m.columns) if li == i]
            alpha = float(r["detection"]["alpha_per_line"])
            lim = detection_limit(len(idx), m.covariance[np.ix_(idx, idx)], nu, alpha)
            if lim is None or not math.isfinite(lim) or lim <= 0.0:
                no_limit.append(i)
                codes.append("DETECTION_LIMIT_NOT_COMPUTABLE")
                non_det = {"status": NOT_ASSESSED, "statement": NOT_ASSESSED_STATEMENT,
                           "detection_limit_amplitude": None}
            else:
                non_det = {"status": st["non_detection"], "statement": NOT_DETECTED_STATEMENT,
                           "detection_limit_amplitude": lim, "detection_limit_pd": DETECTION_LIMIT_PD,
                           "alpha_per_line": alpha, "dof": [len(idx), nu],
                           "basis": "worst phase; white-noise model; marginal covariance of the line"}
        else:
            non_det = {"status": WITHHELD, "statement": None, "detection_limit_amplitude": None}
        phase = {"status": st["phase_interval"]}
        if interior:
            phase.update({"method": "delta (t, nu) on u_phase_rad", "level": level, "min_snr": PHASE_MIN_SNR,
                          "max_anisotropy": PHASE_MAX_ANISOTROPY, **phase_meta[i]})
        claims.append({"index": i, "presence": presence, "amplitude_interval": {"status": st["amplitude_interval"]},
                       "phase_interval": phase, "non_detection": non_det, "qualifiers": sorted(set(quals)),
                       "conditions": codes})
    if no_limit:
        conds.append(Condition("DETECTION_LIMIT_NOT_COMPUTABLE", "LIM-101", tuple(no_limit),
                               "non_detection reported as not assessed for these lines",
                               "no positive finite detection limit: the line is not reported as not detected"))
    res = {"gate": {"id": GATE_ID, "revision": 2}, "constants": {**CONSTANTS, "revision_2": CONSTANTS_R2},
           "conditions": r1["conditions"] + [c.record() for c in conds], "colour_test": r1["colour_test"],
           "residual_check": rc, "separation": separation,
           "record": {"n": m.n, "coefficients": p, "residual_margin": margin, "noise_dof": nu,
                      "noise_source": m.noise["source"], "min_residual_margin": MIN_RESIDUAL_MARGIN,
                      "min_noise_dof": MIN_NOISE_DOF},
           "claims": claims, "rule": r1["rule"], "rules": list(RULES_R2)}
    check_output_r2(res)
    return res


# ------------------------------------------------------------------------------- revision 2.1 (code revision 3)
# Normative definition: docs/M2_3_GATE_REVISION_2_CORRECTION.md. No threshold: one table of weightings.
REVISION_2_1 = 3
REVISION_2_1_LABEL = "2.1"
LEAKAGE_BOUNDED_WEIGHTINGS = frozenset({"hann"})      # side lobes fall faster than 1/spacing (correction section 2)
LEAKAGE_NOT_BOUNDED = "LEAKAGE_NOT_BOUNDED"
NEIGHBOUR_CHECK_NOT_ASSESSED = "NEIGHBOUR_CHECK_NOT_ASSESSED"
UNMODELLED_CONDITIONAL_CODES = (LEAKAGE_NOT_BOUNDED, NEIGHBOUR_CHECK_NOT_ASSESSED)   # R-2: listed, never counted
LEAKAGE_QUALIFIER = ("conditional on no unmodelled component (rectangular weighting: leakage bias not bounded by "
                     "the record)")
RULES_R3 = RULES_R2 + ("every claim is at least as restrictive as in gate revision 2",
                       "a stated claim concerns the content of the line's resolution cell (main lobe); an unmodelled "
                       "component inside it is not separable from the line by the record")


def leakage_bounded(weighting: str) -> bool:
    """True when the weighting is in the table of weightings whose leakage beyond the main lobe is bounded."""
    return weighting in LEAKAGE_BOUNDED_WEIGHTINGS


def conditional_on_no_unmodelled_component(claim: dict[str, Any]) -> bool:
    """R-2 (correction section 3.2): the claim's validity rests on a condition the record cannot check."""
    return any(c in UNMODELLED_CONDITIONAL_CODES for c in claim["conditions"])


def _evaluate_r3(m: L.LineMeasurement, *, noise: Any = None) -> dict[str, Any]:
    """Revision 2.1: the revision-2 record, restricted further (docs/M2_3_GATE_REVISION_2_CORRECTION.md)."""
    res = _evaluate_r2(m, noise=noise)
    hw = main_lobe_half_width(m.weighting)
    unbounded = hw is not None and not leakage_bounded(m.weighting)
    if unbounded:
        cond = Condition(LEAKAGE_NOT_BOUNDED, "LIM-101", None,
                         "every claim conditional on no unmodelled component",
                         f"weighting {m.weighting!r}: side lobes fall as 1/spacing, so an unmodelled component "
                         "that the residual check does not flag can bias the estimate by more than its standard "
                         "deviation; origin not classified")
        res["conditions"] = res["conditions"] + [cond.record()]
        for c in res["claims"]:
            for k in _ALL_CLAIMS:
                st = c[k]["status"]
                if st in (PERMITTED, APPROXIMATE):
                    c[k]["status"] = CONDITIONAL
            c["qualifiers"] = sorted(set(c["qualifiers"]) | {LEAKAGE_QUALIFIER})
            c["conditions"] = list(c["conditions"]) + [LEAKAGE_NOT_BOUNDED]
    res["gate"] = {"id": GATE_ID, "revision": REVISION_2_1, "label": REVISION_2_1_LABEL, "base_revision": 2}
    res["constants"] = {**res["constants"],
                        "revision_2_1": {"leakage_bounded_weightings": sorted(LEAKAGE_BOUNDED_WEIGHTINGS),
                                         "status": "proposed (docs/M2_3_GATE_REVISION_2_CORRECTION.md)"}}
    res["scope"] = {"weighting": m.weighting, "resolution_cell_half_width_bins": None if hw is None else str(hw),
                    "leakage_bounded": bool(hw is not None and not unbounded),
                    "statement": "a stated claim concerns the content of the line's resolution cell; a passed "
                                 "residual check is not evidence that no unmodelled component exists"}
    res["rules"] = list(RULES_R3)
    check_output_r2(res)
    return res
