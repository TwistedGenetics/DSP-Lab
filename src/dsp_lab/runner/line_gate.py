"""Line-claim gate: LIM-101 enforcement for line measurements (M2.3 Stage C; contract C20; gate revision 1).

Normative definition: docs/M2_3_STAGE_C_DESIGN.md section 6. Applies to any Stage B line measurement
(dsp_lab.analysis.lines.LineMeasurement). For every line it decides three claims:

  presence            "detected" may be stated (permitted / conditional / withheld)
  amplitude_interval  the confidence interval may be stated (permitted / conditional / approximate / withheld)
  non_detection       "not detected; detection limit A90" may be stated (permitted / conditional / withheld);
                      never "absent"

A withheld claim states nothing about the line. A withheld measurement is never read as an absent spectral
component. The r2-protected runner/measurement_gate.py is not modified; this is a separate gate.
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


def evaluate(m: L.LineMeasurement, *, noise: Any = None) -> dict[str, Any]:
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
