"""Inferred musical fundamental versus dominant spectral frequency (LAB-M1-001).

``frequency.estimate_frequency`` measures the DOMINANT sinusoid. When the
2nd or 3rd harmonic is stronger than the fundamental, or the fundamental is
missing, that is the wrong octave for a musical fundamental. This module
infers the fundamental from the harmonic structure of the spectrum and
reports how certain that inference is.

Method (revision 1):
1. Spectral peaks: local maxima of the mean-removed 4-term Blackman-Harris
   amplitude spectrum at or above ``peak_threshold_db`` relative to the
   strongest peak (sidelobes are -92 dB, so no window artefacts pass), at
   least 4 bins from DC and more than 4 bins from any stronger peak; frequency and
   amplitude by log-parabolic interpolation; at most ``max_peaks`` peaks.
2. Candidates: f_p / k for the 8 strongest peaks and k = 1..``max_divisor``
   (plus f_p / round(f_p / hint) with a hint), within [f_min, f_max].
   Each candidate is iterated three times: peaks within ``match_tol_bins``
   of an integer multiple h*c are matched, then c is refitted by power-
   weighted least squares over the matched peaks (c = sum A^2 h f / sum A^2 h^2).
   E(c) = matched peak power / total peak power.
3. Selection (no hint): candidates with E >= E_max - ``tie_margin`` explain
   essentially all the explainable power; the HIGHEST such frequency is
   chosen (every sub-multiple c/m explains the same peaks, so choosing the
   lowest would always report a sub-octave). If E_max < ``min_explained``
   there is no harmonic structure: ERROR NO_FUNDAMENTAL.
4. Ambiguity: any candidate at an integer multiple m >= 2 of the choice whose
   E is within ``ambiguity_margin`` of the choice's E is a competing
   hypothesis (e.g. "missing fundamental" vs "the octave above"). The result
   is then ``status = "ambiguous"``, ``reliable = False``, with the
   alternatives listed. It is never silently resolved.
5. Hint: candidates are restricted to within ``hint_tolerance`` (relative)
   of the hint; the best one must explain >= ``min_explained`` of the peak
   power, else ERROR HINT_INCONSISTENT. ``status = "resolved_by_hint"``.
6. Refinement and presence: Hann-weighted variable-projection fit of DC plus
   the matched harmonic orders (strongest 20, always including order 1)
   within +/-0.25/h_s bin, h_s = order of the strongest matched peak. The
   fitted order-1 amplitude A_1 is compared with the strongest fitted
   harmonic A_s: presence "dominant" (A_1 is the strongest), "weak"
   (below A_s but above ``missing_level_db``), or "missing".

Limitations: the inference is a harmonic-comb model. It assumes harmonic
(not stretched/inharmonic) partials; a spectrum whose partials are all even
multiples of f is indistinguishable from one with fundamental 2f (reported
as resolved to the higher candidate unless an odd component makes a lower
one explain more power, in which case it is reported as ambiguous); it is
not a perceptual or polyphonic pitch model.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from dsp_lab import config, errors
from dsp_lab.analysis.frequency import (COARSE_GUARD_BINS, COARSE_WINDOW, MIN_SAMPLES, default_weighting,
                                        fit_at_frequency, fit_weights, refine_frequency)
from dsp_lab.analysis.spectrum import amplitude_spectrum
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "fundamental.harmonic-comb"
METHOD_REVISION = 1

PARAMETERS = ("peak_threshold_db", "max_peaks", "max_divisor", "match_tol_bins", "tie_margin", "ambiguity_margin",
              "min_explained", "hint_tolerance", "missing_level_db", "max_refine_orders")


def defaults() -> dict[str, Any]:
    """Inference parameters of the active measurement configuration
    (measurement_validity.fundamental_inference). Configuration 1.0.0:
    peak_threshold_db -60, max_peaks 40, max_divisor 10, match_tol_bins 0.25,
    tie_margin 0.01, ambiguity_margin 0.2, min_explained 0.5, hint_tolerance
    0.03, missing_level_db -60, max_refine_orders 20."""
    group = config.active().section_values("measurement_validity", "fundamental_inference")
    return {k: group[k] for k in PARAMETERS}


@dataclass(frozen=True)
class SpectralPeak:
    frequency_hz: float
    amplitude: float
    bin: int


def find_spectral_peaks(x: np.ndarray, fs: float, *, threshold_db: float = -60.0, max_peaks: int = 40,
                        f_min: float | None = None) -> list[SpectralPeak]:
    """Significant spectral peaks, strongest first (BH4 window, interpolated)."""
    spec = amplitude_spectrum(x - np.mean(x), fs, COARSE_WINDOW)
    mags = spec.values
    df = spec.bin_width_hz
    lo_bin = COARSE_GUARD_BINS if f_min is None else max(COARSE_GUARD_BINS, int(math.ceil(f_min / df)))
    if lo_bin >= mags.size - 1:
        return []
    k = np.arange(lo_bin, mags.size - 1)
    is_max = (mags[k] > mags[k - 1]) & (mags[k] >= mags[k + 1])
    k = k[is_max]
    if k.size == 0:
        return []
    top = float(np.max(mags[k]))
    if top <= 0.0:
        return []
    k = k[mags[k] >= top * 10.0 ** (threshold_db / 20.0)]
    k = k[np.argsort(-mags[k], kind="stable")]
    chosen: list[int] = []
    for kk in k:
        if all(abs(int(kk) - c) > COARSE_GUARD_BINS for c in chosen):
            chosen.append(int(kk))
        if len(chosen) >= max_peaks:
            break
    peaks = []
    for kk in chosen:
        al, be, ga = math.log(mags[kk - 1]), math.log(mags[kk]), math.log(mags[kk + 1])
        den = al - 2.0 * be + ga
        d = 0.5 * (al - ga) / den if den != 0 else 0.0
        d = max(-0.5, min(0.5, d))
        amp = math.exp(be - 0.25 * (al - ga) * d)
        peaks.append(SpectralPeak((kk + d) * df, amp, kk))
    return peaks


@dataclass
class Candidate:
    frequency_hz: float
    explained: float
    orders: tuple[int, ...]
    matched: tuple[int, ...]  # indices into the peak list


def _evaluate(c0: float, peaks: list[SpectralPeak], tol_hz: float, total: float) -> Candidate | None:
    c = c0
    matched: list[tuple[int, int]] = []
    for it in range(3):
        matched = []
        for i, p in enumerate(peaks):
            h = int(round(p.frequency_hz / c))
            if h >= 1 and abs(p.frequency_hz - h * c) <= tol_hz:
                matched.append((i, h))
        if not matched:
            return None
        if it < 2:
            num = sum(peaks[i].amplitude ** 2 * h * peaks[i].frequency_hz for i, h in matched)
            den = sum(peaks[i].amplitude ** 2 * h * h for i, h in matched)
            c = num / den
    e = sum(peaks[i].amplitude ** 2 for i, _ in matched) / total
    return Candidate(c, e, tuple(sorted({h for _, h in matched})), tuple(i for i, _ in matched))


def _is_integer_ratio(r: float, tol: float = 0.01) -> int:
    m = int(round(r))
    return m if m >= 2 and abs(r - m) <= tol * m else 0


@dataclass(frozen=True)
class FundamentalResult:
    fundamental_hz: float
    status: str                      # resolved | resolved_by_hint | ambiguous
    reliable: bool
    presence: str                    # dominant | weak | missing
    fundamental_amplitude: float
    strongest_harmonic_order: int
    strongest_harmonic_amplitude: float
    fundamental_level_db_re_strongest: float | None
    strongest_peak_hz: float
    explained_power_fraction: float
    matched_orders: list[int]
    unexplained_peaks: list[dict[str, float]]
    alternatives: list[dict[str, float]]
    hint_hz: float | None
    peaks_considered: int
    refinement_orders: list[int]
    search_iterations: int
    fit_diagnostics: dict[str, Any]
    parameters: dict[str, Any]
    sample_rate: float
    samples: int
    method: str = METHOD_ID
    method_revision: int = METHOD_REVISION
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def infer_fundamental(x: Any, fs: float, *, f0_hint: float | None = None, f_min: float = 20.0,
                      f_max: float | None = None, weighting: str | None = None, **params: Any) -> FundamentalResult:
    cfg = {**defaults(), **params}
    unknown = set(params) - set(PARAMETERS)
    if weighting is None:
        weighting = default_weighting()
    if unknown:
        raise MeasurementError(errors.BAD_ARGUMENT, f"unknown parameters {sorted(unknown)}")
    fs = require_sample_rate(fs)
    a = as_mono_float64(x, min_length=MIN_SAMPLES)
    n = a.size
    df = fs / n
    lo = max(float(f_min), COARSE_GUARD_BINS * df)
    hi = fs / 2.0 if f_max is None else min(float(f_max), fs / 2.0)
    if f0_hint is not None and not (math.isfinite(f0_hint) and lo <= f0_hint <= hi):
        raise MeasurementError(errors.BAD_ARGUMENT, f"fundamental hint {f0_hint!r} Hz outside [{lo:.6g}, {hi:.6g}] Hz")

    peaks = find_spectral_peaks(a, fs, threshold_db=cfg["peak_threshold_db"], max_peaks=cfg["max_peaks"])
    if not peaks:
        raise MeasurementError(errors.NO_FUNDAMENTAL, "no spectral peaks (silence or DC only)")
    total = sum(p.amplitude ** 2 for p in peaks)
    tol_hz = cfg["match_tol_bins"] * df

    seeds = set()
    for p in peaks[:8]:
        for k in range(1, cfg["max_divisor"] + 1):
            seeds.add(p.frequency_hz / k)
    if f0_hint is not None:
        for p in peaks:
            h = int(round(p.frequency_hz / f0_hint))
            if h >= 1:
                seeds.add(p.frequency_hz / h)
    cands: list[Candidate] = []
    for c0 in sorted(seeds):
        if not (lo * 0.99 <= c0 <= hi * 1.01):
            continue
        cand = _evaluate(c0, peaks, tol_hz, total)
        if cand is None or not (lo <= cand.frequency_hz <= hi):
            continue
        if any(abs(cand.frequency_hz - o.frequency_hz) <= 1e-6 * cand.frequency_hz for o in cands):
            continue
        cands.append(cand)
    if not cands:
        raise MeasurementError(errors.NO_FUNDAMENTAL, "no candidate fundamental within the search range")
    e_max = max(c.explained for c in cands)

    notes: list[str] = []
    alternatives: list[dict[str, float]] = []
    if f0_hint is not None:
        near = [c for c in cands if abs(c.frequency_hz / f0_hint - 1.0) <= cfg["hint_tolerance"]]
        best = max(near, key=lambda c: (c.explained, c.frequency_hz)) if near else None
        if best is None or best.explained < cfg["min_explained"]:
            raise MeasurementError(
                errors.HINT_INCONSISTENT,
                f"no harmonic series near the {f0_hint:g} Hz hint explains >= {cfg['min_explained']:g} of the peak power",
                best_explained=None if best is None else best.explained)
        chosen = best
        status = "resolved_by_hint"
        unhinted = max((c for c in cands if c.explained >= e_max - cfg["tie_margin"]), key=lambda c: c.frequency_hz)
        if abs(unhinted.frequency_hz / chosen.frequency_hz - 1.0) > 1e-3:
            alternatives.append({"frequency_hz": unhinted.frequency_hz, "explained_power_fraction": unhinted.explained,
                                 "ratio_to_selected": unhinted.frequency_hz / chosen.frequency_hz,
                                 "role": "selection without hint"})
    else:
        if e_max < cfg["min_explained"]:
            raise MeasurementError(errors.NO_FUNDAMENTAL,
                                   f"best harmonic series explains only {e_max:.3f} of the peak power "
                                   f"(< {cfg['min_explained']:g}); no harmonic structure", explained=e_max)
        pool = [c for c in cands if c.explained >= e_max - cfg["tie_margin"]]
        chosen = max(pool, key=lambda c: c.frequency_hz)
        for c in cands:
            m = _is_integer_ratio(c.frequency_hz / chosen.frequency_hz)
            if m and c.explained >= chosen.explained - cfg["ambiguity_margin"]:
                alternatives.append({"frequency_hz": c.frequency_hz, "explained_power_fraction": c.explained,
                                     "ratio_to_selected": c.frequency_hz / chosen.frequency_hz,
                                     "role": "competing higher fundamental"})
        status = "ambiguous" if alternatives else "resolved"

    # Refinement with the strongest matched orders (order 1 always included).
    order_power: dict[int, float] = {}
    for i in chosen.matched:
        h = int(round(peaks[i].frequency_hz / chosen.frequency_hz))
        order_power[h] = order_power.get(h, 0.0) + peaks[i].amplitude ** 2
    nyq_orders = [h for h in sorted(order_power, key=lambda h: -order_power[h]) if h * chosen.frequency_hz < fs / 2 * (1 - 1e-6)]
    orders = sorted(set([1] + nyq_orders[: cfg["max_refine_orders"] - 1]))
    h_s = max(order_power, key=lambda h: order_power[h])
    w = fit_weights(weighting, n)
    f0, iters = refine_frequency(a, fs, chosen.frequency_hz, orders, w, 0.25 / h_s)
    fit, _, _ = fit_at_frequency(a, fs, f0, orders, w)
    amps = dict(zip(fit.orders, fit.amplitudes))
    a1 = amps[1]
    s_order = max(amps, key=lambda h: amps[h])
    a_s = amps[s_order]
    level = None if a1 <= 0 or a_s <= 0 else 20.0 * math.log10(a1 / a_s)
    if s_order == 1:
        presence = "dominant"
    elif level is None or level < cfg["missing_level_db"]:
        presence = "missing"
    else:
        presence = "weak"
    if presence != "dominant":
        notes.append(f"strongest component is harmonic {s_order} ({s_order * f0:.6g} Hz); "
                     f"fundamental is {presence}")
    unexplained = [{"frequency_hz": p.frequency_hz, "level_db_re_strongest": 20.0 * math.log10(p.amplitude / peaks[0].amplitude)}
                   for i, p in enumerate(peaks) if i not in set(chosen.matched)]
    return FundamentalResult(
        fundamental_hz=float(f0),
        status=status,
        reliable=status != "ambiguous",
        presence=presence,
        fundamental_amplitude=float(a1),
        strongest_harmonic_order=int(s_order),
        strongest_harmonic_amplitude=float(a_s),
        fundamental_level_db_re_strongest=level,
        strongest_peak_hz=peaks[0].frequency_hz,
        explained_power_fraction=float(chosen.explained),
        matched_orders=list(chosen.orders),
        unexplained_peaks=unexplained,
        alternatives=alternatives,
        hint_hz=None if f0_hint is None else float(f0_hint),
        peaks_considered=len(peaks),
        refinement_orders=list(orders),
        search_iterations=iters,
        fit_diagnostics=fit.diagnostics.to_dict() if fit.diagnostics else {},
        parameters=dict(cfg, f_min=lo, f_max=hi, weighting=weighting),
        sample_rate=fs,
        samples=n,
        notes=notes,
    )
