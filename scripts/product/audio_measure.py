#!/usr/bin/env python3
"""Spectral measurements on rendered WAV files (product testing aid; measurement only, no verdict).

Works on WAV files only: nothing here reads or changes a product repository. Each channel is analysed separately.
This is wiring of existing DSP-Lab analysis (no new mathematics): exact folding (analysis/folding.py), line
measurement at exact frequencies (analysis/lines.py, candidate configuration 8.0.0), the line-claim gate revision 1
(runner/line_gate.py, LIM-101) and the M1 distortion measures (analysis/distortion.py).

  aliasing    steady tone with a declared fundamental: lines at the harmonics of f0, lines at the frequencies where
              harmonics above Nyquist fold to (predicted alias frequencies), and residual spectral peaks that match
              neither ("unexplained": never called aliasing). Levels in dB relative to the fundamental.
  distortion  sine render: THD and THD+N (M1 method distortion.harmonic-ls) with the harmonic levels.
  resample    sine passed through a sample-rate converter or pitched sample playback: level of the wanted tone
              (and its error when the input level is declared), image and alias lines at the predicted frequencies
              j * F_src +/- f, folded about the output Nyquist frequency; unexplained residual peaks separately.

Frequencies are exact: integers, decimals ("440.5") or ratios ("11025/8"). A line is measured at exactly the
declared frequency, so the declared values must be the ones the device realises (see the f0 check in the output).

Every line claim goes through the line-claim gate. A claim the gate withholds is reported as "withheld": it states
nothing about that line and is never read as absence. A render has no separate noise capture, so the gate can
never permit a "not detected" statement here (NOISE_MODEL_UNVERIFIED): a line that is not detected is "withheld".

Heritage note: aliasing, imaging and quantisation distortion can be intentional character (Amiga, Akai and 8-bit
playback). This tool reports what is there. It gives no verdict and has no pass/fail exit code.
Exit codes: 0 measured; 2 input error.

  python scripts/product/audio_measure.py aliasing saw_1k.wav --f0 1000 --json out/alias.json
  python scripts/product/audio_measure.py distortion sine_1k.wav --f0 1000 --json out/thd.json
  python scripts/product/audio_measure.py resample out_48k.wav --f-in 1000 --ratio 160/147 --amplitude-in 0.5
  python scripts/product/audio_measure.py resample pitched.wav --f-in 440 --source-rate 22050 --ratio 2/1
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from dsp_lab import config, io  # noqa: E402
from dsp_lab.analysis import aliasing as A, distortion as DIST, folding, frequency as FREQ  # noqa: E402
from dsp_lab.analysis import lines as L, spectrum as SP  # noqa: E402
from dsp_lab.errors import MeasurementError  # noqa: E402
from dsp_lab.runner import line_gate as G, oscillator_models as OM  # noqa: E402

TOOL = "audio_measure"
TOOL_REVISION = 1
LINES_CONFIG = "8.0.0"            # candidate configuration that carries the line-measurement settings (not approved)
CONTENT = "measurement only: no verdict"
CHARACTERISTIC_NOTE = ("Aliasing, imaging and quantisation distortion can be intentional character (Amiga, Akai and "
                       "8-bit playback). Their presence alone does not mean anything is wrong; whether a level is "
                       "wanted is a product decision under the Heritage DSP Protection Policy, not a measurement.")
WITHHELD_RULE = "a withheld claim states nothing about the line; withheld is never absence"

# Provisional method constants of this tool (display and search only; none is an acceptance criterion).
DEFAULT_SAMPLES = 32768           # analysed samples per channel (cost grows with samples * lines^2)
DEFAULT_MAX_HARMONICS = 256       # cap on the default harmonic count (configuration allows 512 lines)
DEFAULT_IMAGES = 8                # image orders j = 1..J in `resample`
REPORTING_FLOOR_DB = -120.0       # dB re the reference tone: nothing below it is listed as an unexplained peak
PEAK_OVER_MEDIAN = 10.0           # a residual peak is listed when >= 10 x the median residual bin amplitude (20 dB)
MAX_UNEXPLAINED = 16
HANN_SCALLOP_DB = 20.0 * math.log10(0.5 * (math.sin(math.pi / 2) / (math.pi / 2)) / (1.0 - 0.25))   # -1.42 dB

HARMONIC, PREDICTED_ALIAS, COLLISION, EDGE = "harmonic", "predicted_alias", "collision", "edge"
WANTED, IMAGE, INPUT_ALIAS = "wanted", "predicted_image", "predicted_alias_of_input"
DETECTED, WITHHELD = "detected", "withheld"


# ------------------------------------------------------------------------------------------------- small seams
# (kept as separate functions so that the mutation tests can replace exactly one of them)

def _fold(f: Fraction, fs: Fraction) -> folding.Fold:
    """Fold of a real component about Nyquist (analysis/folding.py, contract C2)."""
    return folding.fold(f, fs)


def _orders(count: int) -> list[int]:
    """Harmonic orders measured: k = 1 (the fundamental) .. count."""
    return list(range(1, int(count) + 1))


def _db(amplitude: float | None, reference: float | None) -> float | None:
    """Level of an amplitude relative to a reference amplitude, in dB (20 log10 of the amplitude ratio)."""
    if amplitude is None or reference is None or amplitude <= 0 or reference <= 0:
        return None
    return 20.0 * math.log10(amplitude / reference)


def _state(detected: bool | None, claim: dict[str, Any]) -> tuple[str, bool, str]:
    """(state, amplitude may be stated, reason) from the gate's claims for one line.

    detected + presence not withheld -> "detected"; everything else -> "withheld". A not-detected line would be
    "not_detected" only if the gate permitted the non-detection claim, which needs a noise reference."""
    pres, intv = claim["presence"]["status"], claim["amplitude_interval"]["status"]
    if detected is True and pres != G.WITHHELD:
        ok = intv != G.WITHHELD
        return DETECTED, ok, ("" if ok else f"level withheld by the gate ({', '.join(claim['conditions'])})")
    if detected is False and claim["non_detection"]["status"] != G.WITHHELD:
        return "not_detected", False, "not detected (not absent); see detection_limit_db"
    return WITHHELD, False, f"claim withheld by the gate ({', '.join(claim['conditions'])}); not absent"


def _source_rate_in_output_time(fs_out: Fraction, ratio: Fraction) -> Fraction:
    """F_src: source samples consumed per second of output, for `ratio` output samples per source sample."""
    return fs_out / ratio


# ------------------------------------------------------------------------------------------------------ helpers

def exact(text: Any, name: str) -> Fraction:
    """Exact rational from an int, a Fraction or text such as "440", "440.5" or "11025/8" (never from a float)."""
    if isinstance(text, bool) or isinstance(text, float):
        raise ValueError(f"{name} must be given exactly (integer, decimal text or P/Q), not as a float")
    try:
        v = Fraction(text) if not isinstance(text, str) else Fraction(text.strip())
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"{name}: cannot read {text!r} as an exact number (use 440, 440.5 or 11025/8)") from None
    return v


def _segment(x: np.ndarray, fs: int, start_s: float, samples: int | None) -> tuple[np.ndarray, dict[str, Any]]:
    s0 = int(round(start_s * fs))
    if s0 < 0 or s0 >= x.size:
        raise ValueError(f"--start {start_s} s is outside the render ({x.size / fs:.3f} s)")
    n = min(x.size - s0, DEFAULT_SAMPLES if samples is None else int(samples))
    if n < 256:
        raise ValueError(f"only {n} samples to analyse; at least 256 are needed")
    return x[s0:s0 + n], {"start_sample": s0, "samples": n, "bin_width_hz": fs / n}


def _weighting_gain_db(bins: float, weighting: str) -> float | None:
    """Level read by a least-squares line fit placed `bins` away from a tone's true frequency, relative to the
    tone (window transform ratio; large-N form): rectangular sinc(b); Hann sinc(b) / (1 - b^2)."""
    b = abs(float(bins))
    if b == 0:
        return 0.0
    s = math.sin(math.pi * b) / (math.pi * b)
    if weighting == "hann":
        s = 0.5 if abs(b - 1.0) < 1e-12 else s / (1.0 - b * b)
    return 20.0 * math.log10(abs(s)) if s != 0 else None


def _frequency_check(x: np.ndarray, fs: int, f_declared: Fraction, weighting: str, highest_order: int
                     ) -> dict[str, Any]:
    """Compare the declared frequency of the strongest expected tone with an estimate (analysis/frequency.py)."""
    try:
        est = FREQ.estimate_frequency(x, float(fs), f0_hint=float(f_declared)).frequency_hz
    except (MeasurementError, ValueError) as e:
        return {"estimated_hz": None, "reason": f"frequency estimate not available: {e}"}
    off = (est - float(f_declared)) * x.size / fs
    return {"declared_hz": float(f_declared), "estimated_hz": est, "offset_bins": off,
            "offset_bins_at_highest_order": off * highest_order,
            "predicted_level_bias_db": _weighting_gain_db(off, weighting),
            "predicted_level_bias_db_at_highest_order": _weighting_gain_db(off * highest_order, weighting),
            "note": "lines are measured at exactly the declared frequencies; an offset of b bins makes a line read "
                    "low by the stated amount (order k is off by k times the fundamental's offset)"}


def _measure_lines(x: np.ndarray, fs: int, comps: list[folding.Component], weighting: str | None
                   ) -> tuple[list[A.PlannedLine], L.LineMeasurement, dict[str, Any]]:
    """Fold and group the components (Stage A), measure every observed line (Stage B), gate the claims."""
    lines_ = _planned(comps, Fraction(fs))
    reqs = [L.request(p.observed, " + ".join(c["origin"] for c in p.contributions)) for p in lines_]
    with config.use(config.load(LINES_CONFIG)):
        m = L.measure(x, Fraction(fs), reqs, weighting=weighting)
        gate = G.evaluate(m)
    return lines_, m, gate


def _planned(comps: list[folding.Component], fs: Fraction) -> list[A.PlannedLine]:
    """Group components by observed frequency using the tool's fold (so that the fold used is the one reported)."""
    out: dict[Fraction, A.PlannedLine] = {}
    for c in comps:
        fo = _fold(c.frequency, fs)
        p = out.setdefault(fo.observed, A.PlannedLine(fo.observed, fo.kind, 0j, [], []))
        p.contributions.append({"origin": c.origin, "frequency_hz": c.frequency, "m": fo.m,
                                "direction": fo.direction})
        p.roles.append(A.contribution_role(c.frequency, fs, fo.kind))
    return [out[k] for k in sorted(out)]


def _line_row(p: A.PlannedLine, rec: dict[str, Any], claim: dict[str, Any]) -> dict[str, Any]:
    state, amp_ok, why = _state(rec["detection"]["detected"], claim)
    iv = rec["amplitude_interval"]
    return {"observed_hz": float(p.observed), "observed_hz_exact": str(p.observed), "kind": p.kind,
            "contributions": [{"origin": c["origin"], "frequency_hz": float(c["frequency_hz"]),
                               "frequency_hz_exact": str(c["frequency_hz"]), "fold_m": c["m"]}
                              for c in p.contributions],
            "state": state, "reason": why,
            "amplitude": rec["amplitude"] if amp_ok else None,
            "amplitude_interval": [iv["low"], iv["high"]] if amp_ok else None,
            "gate": {"presence": claim["presence"]["status"], "amplitude_interval": claim["amplitude_interval"]["status"],
                     "non_detection": claim["non_detection"]["status"], "conditions": claim["conditions"],
                     "qualifiers": claim["qualifiers"]},
            "resolution": rec["resolution"], "bin": rec["bin"]}


def _unexplained(m: L.LineMeasurement, fs: int, reference: float | None, floor_db: float) -> dict[str, Any]:
    """Residual spectral peaks after removing every fitted line (Hann amplitude spectrum, analysis/spectrum.py).

    These are spectral-peak estimates, not gated line claims: the frequency is known only to the bin and the level
    is approximate. They are listed as unexplained and are never attributed to aliasing or imaging."""
    spec = SP.amplitude_spectrum(m.residual, float(fs), "hann")
    v = spec.values
    med = float(np.median(v[1:-1])) if v.size > 2 else 0.0
    rms = float(np.sqrt(np.mean(m.residual ** 2)))
    out = {"method": "local maxima of the Hann amplitude spectrum of the fit residual",
           "claim": "ungated spectral-peak estimate (frequency to the bin; no line claim; never called aliasing)",
           "level_accuracy": f"reads up to {abs(HANN_SCALLOP_DB):.2f} dB low between bins (Hann scalloping)",
           "listing_rule": f"peak >= {PEAK_OVER_MEDIAN:g} x median residual bin and >= {floor_db:g} dB re the "
                           "reference tone (provisional display constants, not criteria)",
           "bin_width_hz": spec.bin_width_hz, "residual_rms": rms,
           "residual_rms_db": _db(rms * math.sqrt(2.0), reference), "peaks": [], "more_peaks_not_listed": 0}
    if reference is None or med <= 0 or v.size < 5:
        out["note"] = "no peaks listed: no reference level or an empty residual"
        return out
    k = np.flatnonzero((v[1:-1] > v[:-2]) & (v[1:-1] >= v[2:])) + 1
    k = k[(v[k] >= PEAK_OVER_MEDIAN * med) & (v[k] >= reference * 10.0 ** (floor_db / 20.0))]
    k = k[np.argsort(-v[k], kind="stable")]
    out["more_peaks_not_listed"] = int(max(0, k.size - MAX_UNEXPLAINED))
    for i in k[:MAX_UNEXPLAINED]:
        out["peaks"].append({"frequency_hz": float(spec.frequencies_hz[i]), "level_db": _db(float(v[i]), reference),
                             "amplitude": float(v[i]), "role": "unexplained"})
    return out


def _gate_summary(gate: dict[str, Any], m: L.LineMeasurement) -> dict[str, Any]:
    return {"gate": gate["gate"], "conditions": gate["conditions"], "rule": WITHHELD_RULE,
            "line_method": {"id": L.METHOD_ID, "revision": L.METHOD_REVISION}, "weighting": m.weighting,
            "noise": {k: m.noise[k] for k in ("source", "sigma2", "dof")},
            "unresolved_pairs": [{"lines_hz": [m.lines[i]["frequency_hz_float"] for i in pr["lines"]],
                                  "spacing_bins": pr["spacing_bins"]} for pr in m.pairs],
            "configuration": m.settings["configuration"] | {"status": "candidate (not approved)"}}


# ----------------------------------------------------------------------------------------------------- aliasing

def default_harmonics(f0: Fraction, fs: Fraction) -> tuple[int, str]:
    """Default harmonic count: every line of the grid when f0/fs = p/q is coherent with a small q, otherwise the
    harmonics up to twice the sample rate; capped at DEFAULT_MAX_HARMONICS."""
    q = (f0 / fs).denominator
    if 2 <= q // 2 <= DEFAULT_MAX_HARMONICS:
        return q // 2, f"q // 2 with f0/fs = p/{q}: harmonics 1..{q // 2} fold onto every line of the fs/{q} grid once"
    n = int(2 * fs / f0)
    if n > DEFAULT_MAX_HARMONICS:
        return DEFAULT_MAX_HARMONICS, f"capped at {DEFAULT_MAX_HARMONICS} (harmonics up to 2 fs would need {n})"
    return max(n, 1), "harmonics up to twice the sample rate"


def measure_aliasing(x: Any, fs: int, f0: Any, *, harmonics: int | None = None, weighting: str | None = None,
                     floor_db: float = REPORTING_FLOOR_DB) -> dict[str, Any]:
    """Harmonic lines, predicted alias lines and unexplained residual peaks of a steady tone (one channel)."""
    x = np.asarray(x, dtype=np.float64)
    f0q, fsq = exact(f0, "f0"), Fraction(int(fs))
    if not 0 < f0q < fsq / 2:
        raise ValueError(f"f0 {f0q} Hz must lie between 0 and fs/2 = {fsq / 2} Hz")
    count, why = (int(harmonics), "given") if harmonics is not None else default_harmonics(f0q, fsq)
    if count < 1:
        raise ValueError("--harmonics must be at least 1")
    comps = [folding.component(k * f0q, 1.0, f"harmonic {k}") for k in _orders(count)]
    planned, m, gate = _measure_lines(x, fs, comps, weighting)
    rows = []
    for p, rec, cl in zip(planned, m.lines, gate["claims"]):
        r = _line_row(p, rec, cl)
        roles = set(p.roles)
        r["role"] = (EDGE if A.EDGE in roles else HARMONIC if roles == {A.INTENDED} else
                     PREDICTED_ALIAS if roles == {A.ALIAS} else COLLISION)
        r["orders"] = [int(c["origin"].split()[1]) for c in p.contributions]
        rows.append(r)
    fund = next((r for r in rows if 1 in r["orders"]), None)
    ref = fund["amplitude"] if fund and fund["state"] == DETECTED else None
    ref_note = ("fundamental line" if ref is not None else
                "no reference: the fundamental was not measured as a detected line with a permitted level, so no "
                "level in dB is stated")
    if fund is not None and fund["role"] != HARMONIC:
        ref_note += f" (role {fund['role']}: other harmonics fold onto the fundamental's frequency)"
    for r in rows:
        r["level_db"] = _db(r["amplitude"], ref)
        r["above_reporting_floor"] = None if r["level_db"] is None else bool(r["level_db"] >= floor_db)
    groups = {g: [r for r in rows if r["role"] == g] for g in (HARMONIC, PREDICTED_ALIAS, COLLISION, EDGE)}
    alias_seen = [r for r in groups[PREDICTED_ALIAS] if r["state"] == DETECTED and r["above_reporting_floor"]]
    strongest = max(alias_seen, key=lambda r: r["level_db"], default=None)
    alias_power = math.fsum(r["amplitude"] ** 2 for r in alias_seen)
    ratio = f0q / fsq
    return {"f0_hz": float(f0q), "f0_hz_exact": str(f0q), "sample_rate": int(fs), "samples": int(x.size),
            "harmonics_requested": count, "harmonics_rule": why,
            "coherence": {"p": ratio.numerator, "q": ratio.denominator,
                          "note": "f0/fs = p/q: harmonics k and k' with k' = +/-k mod q are observed at one "
                                  "frequency. Only the orders up to harmonics_requested are listed; a line's level "
                                  "is the coherent sum of every harmonic that folds onto it, including higher "
                                  "orders that are not listed (one steady render cannot separate them)"},
            "reference": {"amplitude": ref, "note": ref_note, "unit": "dB re the fundamental's peak amplitude"},
            "reporting_floor_db": floor_db,
            "frequency_check": _frequency_check(x, fs, f0q, m.weighting, count),
            "harmonic_lines": groups[HARMONIC], "predicted_alias_lines": groups[PREDICTED_ALIAS],
            "collision_lines": groups[COLLISION], "edge_lines": groups[EDGE],
            "unexplained": _unexplained(m, fs, ref, floor_db),
            "summary": {"harmonic_lines": len(groups[HARMONIC]),
                        "predicted_alias_lines_measured": len(groups[PREDICTED_ALIAS]),
                        "predicted_alias_lines_detected_above_floor": len(alias_seen),
                        "predicted_alias_lines_withheld": sum(r["state"] == WITHHELD for r in groups[PREDICTED_ALIAS]),
                        "strongest_predicted_alias": None if strongest is None else
                        {"observed_hz": strongest["observed_hz"], "level_db": strongest["level_db"],
                         "orders": strongest["orders"]},
                        "detected_alias_lines_power_sum_db": _db(math.sqrt(alias_power), ref) if alias_seen else None,
                        "note": "sums and counts use only detected lines with a permitted level; withheld lines "
                                "are excluded and are not absent"},
            "gate": _gate_summary(gate, m)}


# --------------------------------------------------------------------------------------------------- distortion

def measure_thd(x: Any, fs: int, f0: Any, *, max_harmonic: int | None = None,
                band: tuple[float, float] | None = None) -> dict[str, Any]:
    """THD and THD+N of a sine render with the M1 method (analysis/distortion.py), f0 given as the hint."""
    f0q = exact(f0, "f0")
    r = DIST.measure_distortion(np.asarray(x, dtype=np.float64), float(fs), f0_hint=float(f0q),
                                max_harmonic=max_harmonic, band=band)
    d = r.to_dict()
    cfg = config.active()
    return {"f0_declared_hz": float(f0q), "fundamental_hz": r.fundamental_hz,
            "fundamental_amplitude": r.fundamental_amplitude, "sample_rate": int(fs), "samples": r.samples,
            "thd_ratio": r.thd_ratio, "thd_percent": r.thd_percent, "thd_db": r.thd_db,
            "thdn_ratio": r.thdn_ratio, "thdn_percent": r.thdn_percent, "thdn_db": r.thdn_db,
            "band_hz": list(r.band_hz), "thd_scope": r.thd_scope, "thd_is_order_limited": r.thd_is_order_limited,
            "thd_full_band_estimate_db": r.thd_full_band_estimate_db,
            "thd_full_band_estimate_status": r.thd_full_band_estimate_status,
            "harmonics": [{"order": h["order"], "frequency_hz": h["frequency_hz"], "amplitude": h["amplitude"],
                           "level_db": h["level_dbc"]} for h in d["harmonics"]],
            "unit": "harmonic levels in dB re the fundamental; THD and THD+N as amplitude (RMS) ratios",
            "method": {"id": r.method, "revision": r.method_revision, "fit_weighting": r.fit_weighting},
            "configuration": {"version": cfg.version, "sha256": cfg.sha256},
            "notes": ["THD counts the harmonics below Nyquist and inside the band only; harmonics above Nyquist "
                      "fold and are counted in THD+N if they land in the band (use `aliasing` to see them)",
                      "THD+N includes everything in the band except the fundamental: noise, quantisation "
                      "distortion, aliases and images"]}


# ----------------------------------------------------------------------------------------------------- resample

def resample_plan(f_in: Any, fs_out: int, ratio: Any, *, source_rate: Any = None, images: int = DEFAULT_IMAGES
                  ) -> dict[str, Any]:
    """Exact frequencies of the wanted tone and of the images j * F_src +/- f_w (before folding).

    ratio = output samples per source sample (fs_out / fs_in for a converter; 1 / step for pitched playback), so
    the source is consumed at F_src = fs_out / ratio samples per second of output. With `source_rate` (the rate the
    source was recorded at) the wanted tone is f_w = f_in * F_src / source_rate (pitched playback); without it the
    source is taken to be at F_src and f_w = f_in (sample-rate conversion)."""
    fso, rq, fq = Fraction(int(fs_out)), exact(ratio, "ratio"), exact(f_in, "f-in")
    if rq <= 0 or fq <= 0:
        raise ValueError("--ratio and --f-in must be positive")
    f_src = _source_rate_in_output_time(fso, rq)
    nominal = f_src if source_rate is None else exact(source_rate, "source-rate")
    if not 0 < fq < nominal / 2:
        raise ValueError(f"--f-in {fq} Hz must lie below half the source rate ({nominal / 2} Hz)")
    f_w = fq * f_src / nominal
    comps = [(f_w, 0, 0, "input tone")]
    for j in range(1, int(images) + 1):
        comps += [(j * f_src - f_w, j, -1, f"image {j} F_src - f"), (j * f_src + f_w, j, 1, f"image {j} F_src + f")]
    return {"fs_out": fso, "ratio": rq, "source_rate_nominal": nominal, "source_rate_in_output_time": f_src,
            "f_in": fq, "f_wanted": f_w, "components": comps}


def measure_resample(x: Any, fs: int, f_in: Any, ratio: Any, *, source_rate: Any = None,
                     images: int = DEFAULT_IMAGES, amplitude_in: float | None = None, kernel: str | None = None,
                     weighting: str | None = None, floor_db: float = REPORTING_FLOOR_DB) -> dict[str, Any]:
    """Wanted tone, predicted image/alias lines and unexplained residual peaks of a resampled sine (one channel)."""
    x = np.asarray(x, dtype=np.float64)
    pl = resample_plan(f_in, fs, ratio, source_rate=source_rate, images=images)
    f_src, f_w, fsq = pl["source_rate_in_output_time"], pl["f_wanted"], pl["fs_out"]
    meta = {name: (j, s if j else 1) for _, j, s, name in pl["components"]}     # input tone: nu = +f_w / F_src
    comps = [folding.component(f, 1.0, name) for f, _, _, name in pl["components"]]
    planned, m, gate = _measure_lines(x, fs, comps, weighting)
    representable = 2 * f_w < fsq
    rows = []
    for p, rec, cl in zip(planned, m.lines, gate["claims"]):
        r = _line_row(p, rec, cl)
        names = [c["origin"] for c in p.contributions]
        if p.kind != folding.INTERIOR:
            r["role"] = EDGE
        elif len(names) > 1:
            r["role"] = COLLISION
        elif names[0] == "input tone":
            r["role"] = WANTED if representable else INPUT_ALIAS
        else:
            r["role"] = IMAGE
        r["kernel_prediction_db_re_input"] = None
        if kernel is not None and len(names) == 1:
            j, s = meta[names[0]]
            nu = float(j + s * f_w / f_src)                      # cycles per source sample
            r["kernel_prediction_db_re_input"] = _db(abs(OM.kernel_spectrum(kernel, nu)), 1.0)
        rows.append(r)
    tone = next(r for r in rows if any(c["origin"] == "input tone" for c in r["contributions"]))
    ref = tone["amplitude"] if tone["state"] == DETECTED else None
    for r in rows:
        r["level_db"] = _db(r["amplitude"], ref)
        r["level_db_re_input"] = _db(r["amplitude"], amplitude_in)
        r["above_reporting_floor"] = None if r["level_db"] is None else bool(r["level_db"] >= floor_db)
    if amplitude_in is None:
        err, err_note = None, "not computed: the input tone's peak amplitude was not declared (--amplitude-in)"
    elif ref is None:
        err, err_note = None, "not stated: the tone's line was not measured as detected with a permitted level"
    else:
        err, err_note = _db(ref, amplitude_in), "20 log10(measured peak amplitude / declared input peak amplitude)"
    others = [r for r in rows if r is not tone]
    seen = [r for r in others if r["state"] == DETECTED and r["above_reporting_floor"]]
    strongest = max(seen, key=lambda r: r["level_db"], default=None)
    return {"sample_rate": int(fs), "samples": int(x.size),
            "f_in_hz": float(pl["f_in"]), "ratio": str(pl["ratio"]),
            "ratio_meaning": "output samples per source sample (fs_out / fs_in; 1 / step for pitched playback)",
            "source_rate_nominal_hz": float(pl["source_rate_nominal"]),
            "source_rate_in_output_time_hz": float(f_src), "source_rate_in_output_time_hz_exact": str(f_src),
            "wanted_tone_hz": float(f_w), "wanted_tone_hz_exact": str(f_w),
            "wanted_tone_representable": representable,
            "wanted_tone_note": ("below the output Nyquist frequency" if representable else
                                 "at or above the output Nyquist frequency: the input tone itself folds; the "
                                 "measured line is an alias of the input tone, and there is no wanted tone"),
            "images_requested": int(images), "kernel_declared": kernel,
            "kernel_note": (None if kernel is None else
                            f"kernel_prediction_db_re_input is |K(nu)| of the continuous {kernel} interpolation "
                            "kernel at nu cycles per source sample (reference/kernels.py); given for comparison "
                            "only, single-contribution lines only"),
            "reference": {"amplitude": ref, "unit": "level_db is dB re the measured tone's peak amplitude"},
            "wanted_tone": tone, "level_error_db": err, "level_error_note": err_note,
            "amplitude_in_declared": amplitude_in, "reporting_floor_db": floor_db,
            "frequency_check": _frequency_check(x, fs, Fraction(tone["observed_hz_exact"]),
                                                m.weighting, 1),
            "predicted_lines": [r for r in others if r["role"] in (IMAGE, INPUT_ALIAS)],
            "collision_lines": [r for r in others if r["role"] == COLLISION],
            "edge_lines": [r for r in others if r["role"] == EDGE],
            "unexplained": _unexplained(m, fs, ref, floor_db),
            "summary": {"predicted_lines_measured": len(others), "predicted_lines_detected_above_floor": len(seen),
                        "predicted_lines_withheld": sum(r["state"] == WITHHELD for r in others),
                        "strongest_predicted_line": None if strongest is None else
                        {"observed_hz": strongest["observed_hz"], "level_db": strongest["level_db"],
                         "origin": [c["origin"] for c in strongest["contributions"]]},
                        "note": "images beyond images_requested are not fitted: where present they appear among "
                                "the unexplained residual peaks, which this tool does not attribute"},
            "gate": _gate_summary(gate, m)}


# ------------------------------------------------------------------------------------------------- text summary

def _f(v: float | None, unit: str = " dB", spec: str = "+.2f") -> str:
    return "not stated" if v is None else f"{v:{spec}}{unit}"


def _line_text(r: dict[str, Any], label: str) -> str:
    lvl = _f(r["level_db"]) if r["state"] == DETECTED else "withheld (not absent)"
    return f"    {r['observed_hz']:>11.3f} Hz  {lvl:>22}  {label}"


def summary_text(rec: dict[str, Any]) -> str:
    out = [f"audio_measure {rec['command']}: {CONTENT}"]
    for f in rec["files"]:
        out.append(f"file {f['path']} ({f['sample_rate']} Hz, {f['frames']} frames, {f['source_dtype']})")
    for i, ch in enumerate(rec["channels"]):
        out.append(f"channel {i}: {ch['samples']} samples analysed")
        if rec["command"] == "distortion":
            out.append(f"  fundamental {ch['fundamental_hz']:.4f} Hz; THD {_f(ch['thd_db'])} ({ch['thd_percent']:.5f} %)"
                       f"; THD+N {_f(ch['thdn_db'])} ({ch['thdn_percent']:.5f} %); {ch['thd_scope']}")
            for h in ch["harmonics"][1:9]:
                out.append(f"    harmonic {h['order']:>2}  {h['frequency_hz']:>11.3f} Hz  {_f(h['level_db'])}")
            continue
        s = ch["summary"]
        if rec["command"] == "aliasing":
            out.append(f"  f0 {ch['f0_hz']:.4f} Hz, harmonics 1..{ch['harmonics_requested']}; levels in dB re the "
                       f"fundamental ({ch['reference']['note']})")
            out.append(f"  harmonic lines {s['harmonic_lines']}; predicted alias lines measured "
                       f"{s['predicted_alias_lines_measured']}, detected above the reporting floor "
                       f"{s['predicted_alias_lines_detected_above_floor']}, withheld "
                       f"{s['predicted_alias_lines_withheld']} (withheld is not absence); collisions "
                       f"{len(ch['collision_lines'])}")
            top = sorted((r for r in ch["predicted_alias_lines"] if r["level_db"] is not None),
                         key=lambda r: -r["level_db"])[:8]
            out += [_line_text(r, f"predicted alias of harmonic {r['orders'][0]}") for r in top]
        else:
            out.append(f"  tone at {ch['wanted_tone_hz']:.4f} Hz ({ch['wanted_tone_note']}); level error "
                       f"{_f(ch['level_error_db'], spec='+.4f')} ({ch['level_error_note']})")
            out.append(f"  predicted image/alias lines measured {s['predicted_lines_measured']}, detected above the "
                       f"reporting floor {s['predicted_lines_detected_above_floor']}, withheld "
                       f"{s['predicted_lines_withheld']} (withheld is not absence); levels in dB re the tone")
            top = sorted((r for r in ch["predicted_lines"] + ch["collision_lines"] if r["level_db"] is not None),
                         key=lambda r: -r["level_db"])[:8]
            out += [_line_text(r, " + ".join(c["origin"] for c in r["contributions"])) for r in top]
        fc = ch["frequency_check"]
        if fc.get("estimated_hz") is not None:
            out.append(f"  frequency check: estimated {fc['estimated_hz']:.5f} Hz, {fc['offset_bins']:+.4f} bins from "
                       f"the declared value (level bias {_f(fc['predicted_level_bias_db'], spec='+.3f')})")
        u = ch["unexplained"]
        out.append(f"  unexplained residual peaks (not attributed, approximate): {len(u['peaks'])} listed, "
                   f"{u['more_peaks_not_listed']} more not listed; residual RMS {_f(u['residual_rms_db'])}")
        out += [f"    {p['frequency_hz']:>11.3f} Hz  {_f(p['level_db']):>22}  unexplained" for p in u["peaks"][:8]]
        out.append("  gate conditions: " + (", ".join(c["code"] for c in ch["gate"]["conditions"]) or "none"))
    out.append(f"note: {CHARACTERISTIC_NOTE}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------------------- CLI

def _provenance(f: io.AudioFile) -> dict[str, Any]:
    return {"path": f.path, "file_sha256": f.file_sha256, "sample_rate": f.sample_rate, "frames": f.frames,
            "channels": int(f.samples.shape[1]), "source_dtype": f.source_dtype}


def _clean(o: Any) -> Any:
    """Strict JSON: non-finite floats become null; NumPy scalars become Python numbers."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return float(o) if math.isfinite(float(o)) else None
    return o


def run(argv: list[str] | None = None) -> tuple[int, dict[str, Any] | None]:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("aliasing", help="harmonic, predicted alias and unexplained lines of a steady tone")
    a_.add_argument("wav")
    a_.add_argument("--f0", required=True, help="declared fundamental in Hz, exact (440, 440.5 or 11025/8)")
    a_.add_argument("--harmonics", type=int, help="highest harmonic order whose (folded) line is measured")
    d_ = sub.add_parser("distortion", help="THD and THD+N of a sine render")
    d_.add_argument("wav")
    d_.add_argument("--f0", required=True, help="declared fundamental in Hz (used as the hint)")
    d_.add_argument("--max-harmonic", type=int, help="highest order counted in THD (configuration default 50)")
    r_ = sub.add_parser("resample", help="wanted tone, image and alias lines of a resampled sine")
    r_.add_argument("wav")
    r_.add_argument("--f-in", required=True, help="frequency of the sine in the source, exact, in Hz")
    r_.add_argument("--ratio", help="output samples per source sample, P/Q (fs_out/fs_in; 1/step for pitching)")
    r_.add_argument("--rate-in", help="input sample rate of a converter in Hz (alternative to --ratio)")
    r_.add_argument("--source-rate", help="pitched playback: the rate the source sample was recorded at, in Hz")
    r_.add_argument("--images", type=int, default=DEFAULT_IMAGES, help="image orders j = 1..J measured")
    r_.add_argument("--amplitude-in", type=float, help="peak amplitude of the input sine (full scale = 1)")
    r_.add_argument("--kernel", choices=("hold", "linear"), help="declared interpolation, for comparison only")
    for p in (a_, d_, r_):
        p.add_argument("--start", type=float, default=0.0, help="start of the analysed segment in seconds")
        p.add_argument("--samples", type=int, help=f"samples analysed (default {DEFAULT_SAMPLES}, or what there is)")
        p.add_argument("--json", help="write the JSON record here (otherwise it is printed)")
        p.add_argument("--summary", help="write the plain-text summary here as well")
    for p in (a_, r_):
        p.add_argument("--weighting", choices=L.WEIGHTINGS, help="line-fit weighting (configuration default: hann)")
        p.add_argument("--floor-db", type=float, default=REPORTING_FLOOR_DB,
                       help="reporting floor in dB re the reference tone (display only)")
    a = ap.parse_args(argv)
    try:
        f = io.read_wav(a.wav)
        fs = f.sample_rate
        rec: dict[str, Any] = {"tool": TOOL, "tool_revision": TOOL_REVISION, "command": a.cmd, "content": CONTENT,
                               "characteristic_note": CHARACTERISTIC_NOTE, "files": [_provenance(f)],
                               "channels": []}
        if a.cmd == "resample":
            if (a.ratio is None) == (a.rate_in is None):
                raise ValueError("give exactly one of --ratio P/Q or --rate-in HZ")
            ratio = exact(a.ratio, "ratio") if a.ratio is not None else Fraction(fs) / exact(a.rate_in, "rate-in")
        for i in range(f.samples.shape[1]):
            seg, where = _segment(f.samples[:, i], fs, a.start, a.samples)
            if a.cmd == "aliasing":
                ch = measure_aliasing(seg, fs, a.f0, harmonics=a.harmonics, weighting=a.weighting,
                                      floor_db=a.floor_db)
            elif a.cmd == "distortion":
                ch = measure_thd(seg, fs, a.f0, max_harmonic=a.max_harmonic)
            else:
                ch = measure_resample(seg, fs, a.f_in, ratio, source_rate=a.source_rate, images=a.images,
                                      amplitude_in=a.amplitude_in, kernel=a.kernel, weighting=a.weighting,
                                      floor_db=a.floor_db)
            rec["channels"].append({"channel": i, "segment": where, **ch})
    except (MeasurementError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2, None
    rec = _clean(rec)
    text = json.dumps(rec, indent=1, allow_nan=False)
    summ = summary_text(rec)
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(text + "\n", encoding="utf-8")
        print(summ, end="")
    else:
        print(text)
        print(summ, end="", file=sys.stderr)
    if a.summary:
        Path(a.summary).parent.mkdir(parents=True, exist_ok=True)
        Path(a.summary).write_text(summ, encoding="utf-8")
    return 0, rec


def main(argv: list[str] | None = None) -> int:
    return run(argv)[0]


if __name__ == "__main__":
    sys.exit(main())
