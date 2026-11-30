"""``analyse`` and ``latency`` commands: measure captured audio files.

Every analysis group produces one result record per channel. Without
expectations a record's verdict is NOT_EVALUATED (a measurement, not a
test). With expectations it is PASS/FAIL. Any failed measurement is ERROR.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from dsp_lab.analysis import distortion, frequency, fundamental, latency, levels, spectrum, validation
from dsp_lab.errors import MeasurementError
from dsp_lab.io import AudioFile
from dsp_lab.runner import policy
from dsp_lab.runner.framework import Check, check, number_record
from dsp_lab.runner.policy import DRAFT_ACCEPTANCE_PROFILE, ERROR, Tolerance, draft_acceptance

GROUPS = ("integrity", "levels", "spectrum", "frequency", "distortion")
NOT_EVALUATED = "NOT_EVALUATED"
USER = "user-expectation (command line)"
NOT_ESTIMATED = {"status": "not_estimated", "note": "per-measurement uncertainty is M2 scope"}


@dataclass
class Expectations:
    frequency_hz: float | None = None
    tolerance_cents: float | None = None
    rms_dbfs: float | None = None
    tolerance_db: float | None = None
    max_thd_db: float | None = None
    max_thdn_db: float | None = None
    declared_latency: float | None = None
    tolerance_samples: float | None = None


def metric(name: str, unit: str, value: Any, method: str, revision: int, **extra: Any) -> dict[str, Any]:
    rec = {"metric": name, "unit": unit, **number_record(value), "method": method, "method_revision": revision,
           "window": None, "bandwidth_hz": None, "reference_level": None, "uncertainty": NOT_ESTIMATED}
    rec.update(extra)
    return rec


def _record(test_id: str, title: str, area: str, dsp_ids: list[str], channel: int | None,
            fn: Callable[[], tuple[list[dict[str, Any]], list[Check], dict[str, Any]]]) -> dict[str, Any]:
    t0 = time.perf_counter()
    rec: dict[str, Any] = {"test_id": test_id, "title": title, "area": area, "kind": "measurement",
                           "dsp_ids": dsp_ids, "provenance": "measurement of input file", "mandatory": True,
                           "channel": channel, "stimulus": {}, "stimulus_artifacts": {}, "notes": [],
                           "metrics": [], "checks": [], "measurements": {}, "error": None}
    try:
        metrics, checks, extra = fn()
        rec["metrics"] = metrics
        rec["checks"] = [c.to_dict() for c in checks]
        rec.update(extra)
        rec["verdict"] = policy.combine([c["verdict"] for c in rec["checks"]]) if checks else NOT_EVALUATED
    except MeasurementError as exc:
        rec["verdict"] = ERROR
        rec["error"] = {"type": "MeasurementError", **exc.to_dict()}
    except Exception as exc:  # unexpected: still an ERROR, never a pass
        import traceback
        rec["verdict"] = ERROR
        rec["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc(limit=8)}
    rec["duration_s"] = round(time.perf_counter() - t0, 6)
    return rec


def _decimate_for_plot(freqs: np.ndarray, values_db: np.ndarray, max_points: int = 1200) -> dict[str, Any]:
    """Peak-hold decimation over log-spaced frequency buckets (display only)."""
    f = freqs[1:]
    v = values_db[1:]
    if f.size <= max_points:
        xs, ys = f, v
    else:
        edges = np.geomspace(f[0], f[-1] * (1 + 1e-12), max_points + 1)
        idx = np.searchsorted(f, edges)
        xs, ys = [], []
        for a, b in zip(idx[:-1], idx[1:]):
            if b > a:
                k = a + int(np.argmax(v[a:b]))
                xs.append(f[k])
                ys.append(v[k])
        xs, ys = np.array(xs), np.array(ys)
    return {"x": xs.tolist(), "y": ys.tolist(), "x_unit": "Hz", "y_unit": "dBFS (peak amplitude)",
            "decimation": "peak-hold over log-spaced buckets; display only"}


def analyse_audio(af: AudioFile, *, groups: tuple[str, ...] = GROUPS, channels: list[int] | None = None,
                  window: str = "hann", band: tuple[float, float] | None = None, f0_hint: float | None = None,
                  max_harmonic: int | None = None, weighting: str | None = None, a4_hz: float = 440.0,
                  exp: Expectations | None = None, contract: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    exp = exp or Expectations()
    fs = float(af.sample_rate)
    results: list[dict[str, Any]] = []
    if contract:
        def contract_fn():
            validation.check_capture(af.samples, fs, expected_length=contract.get("length"),
                                     expected_channels=contract.get("channels"), expected_rate=contract.get("rate"))
            cks = []
            for key, actual in (("length", af.frames), ("channels", af.channels), ("rate", fs)):
                if contract.get(key) is not None:
                    want = float(contract[key]) if key == "rate" else int(contract[key])
                    cks.append(check(f"capture {key}", "", actual, want,
                                     Tolerance("exact", None, "", "Render contract: no silent truncation.", USER,
                                               "measurement_validity"), "contract"))
            return [], cks, {}
        results.append(_record("MEAS-CONTRACT", "Capture contract (length, channels, rate)", "INT", [], None, contract_fn))

    chans = list(range(af.channels)) if channels is None else channels
    for ch in chans:
        if not (0 <= ch < af.channels):
            raise MeasurementError("BAD_ARGUMENT", f"channel {ch} does not exist (file has {af.channels})")
        x = af.samples[:, ch]
        tag = f"ch{ch}"

        if "integrity" in groups:
            def integ(x=x):
                rep = validation.integrity_report(x, source_dtype=af.source_dtype)["channels"][0]
                ms = [metric(k, "count", v, validation.METHOD_ID, validation.METHOD_REVISION)
                      for k, v in rep.items() if k.endswith("_count") or k == "samples"]
                nonfinite = rep["nan_count"] + rep["inf_count"]
                cks = [check("non-finite samples", "count", nonfinite, None,
                             Tolerance("max", draft_acceptance()["invalid_samples"], "count",
                                       "ACCEPTANCE_CRITERIA.md: invalid samples zero in valid operating conditions.",
                                       DRAFT_ACCEPTANCE_PROFILE, "product_acceptance",
                                       "product_acceptance.profiles.transparent.invalid_samples"), "0")]
                return ms, cks, {}
            results.append(_record(f"MEAS-INT-{tag}", f"Sample integrity, channel {ch}", "INT", ["DSP-022"], ch, integ))

        if "levels" in groups:
            def lv(x=x):
                r = levels.measure_levels(x)
                M, R = levels.METHOD_ID, levels.METHOD_REVISION
                ms = [metric("rms", "FS", r.rms, M, R, reference_level="1.0 FS"),
                      metric("rms_dbfs", "dBFS", r.rms_dbfs, M, R, reference_level="20*log10(rms/1.0); full-scale sine = -3.01"),
                      metric("sample_peak", "FS", r.sample_peak, M, R, reference_level="1.0 FS"),
                      metric("sample_peak_dbfs", "dBFS", r.sample_peak_dbfs, M, R, reference_level="20*log10(peak/1.0); not true peak"),
                      metric("dc_mean", "FS", r.dc_mean, M, R),
                      metric("crest_factor_db", "dB", r.crest_factor_db, M, R)]
                cks = []
                if exp.rms_dbfs is not None:
                    cks.append(check("RMS level", "dBFS", r.rms_dbfs, exp.rms_dbfs,
                                     Tolerance("abs", exp.tolerance_db, "dB", "user-supplied tolerance", USER, "product_acceptance"),
                                     f"{exp.rms_dbfs} dBFS"))
                return ms, cks, {}
            results.append(_record(f"MEAS-LVL-{tag}", f"Levels, channel {ch}", "LVL", ["DSP-010"], ch, lv))

        if "spectrum" in groups:
            def sp(x=x):
                s = spectrum.amplitude_spectrum(x, fs, window)
                with np.errstate(divide="ignore"):
                    db = 20.0 * np.log10(s.values)
                db = np.where(np.isfinite(db), db, -400.0)
                k, f_pk, a_pk = spectrum.peak(s, f_min=s.bin_width_hz)
                M, R = spectrum.METHOD_ID, spectrum.METHOD_REVISION
                common = dict(window=window)
                ms = [metric("peak_bin_frequency_hz", "Hz", f_pk, M, R, **common),
                      metric("peak_bin_amplitude_dbfs", "dBFS", levels.amplitude_to_db(a_pk), M, R, **common),
                      metric("bin_width_hz", "Hz", s.bin_width_hz, M, R, **common),
                      metric("enbw_hz", "Hz", s.enbw_hz, M, R, **common),
                      metric("coherent_gain", "", s.coherent_gain, M, R, **common)]
                return ms, [], {"plot": _decimate_for_plot(s.frequencies_hz, db)}
            # No DSP-0xx mapping (LAB-M1-007): an output spectrum alone is not a measured
            # input/output transfer function, so it is not DSP-001 (frequency response).
            results.append(_record(f"MEAS-FFT-{tag}", f"Amplitude spectrum of the signal (not a transfer function), "
                                   f"channel {ch}", "FFT", [], ch, sp))

        if "frequency" in groups:
            def fq(x=x):
                # Dominant spectral component (largest sinusoid) - never hinted.
                r = frequency.estimate_frequency(x, fs, weighting=weighting)
                M, R = frequency.METHOD_ID, frequency.METHOD_REVISION
                MF, RF = fundamental.METHOD_ID, fundamental.METHOD_REVISION
                ms = [metric("dominant_frequency_hz", "Hz", r.frequency_hz, M, R, window=f"LS weights: {r.weighting}",
                             reference_level="largest spectral component; not necessarily the fundamental"),
                      metric("dominant_amplitude", "FS", r.amplitude, M, R),
                      metric("dominant_fit_snr_db", "dB", r.fit_snr_db, M, R),
                      metric("dominant_power_fraction", "", r.power_fraction, M, R)]
                extra: dict[str, Any] = {"frequency": r.to_dict()}
                fund_hz = None
                fund_reason = ""
                try:
                    fr = fundamental.infer_fundamental(x, fs, f0_hint=f0_hint, weighting=weighting)
                    extra["fundamental"] = fr.to_dict()
                    ms += [metric("fundamental_status", "", fr.status, MF, RF),
                           metric("fundamental_reliable", "", fr.reliable, MF, RF),
                           metric("fundamental_presence", "", fr.presence, MF, RF),
                           metric("strongest_harmonic_order", "", fr.strongest_harmonic_order, MF, RF),
                           metric("fundamental_alternatives", "count", len(fr.alternatives), MF, RF)]
                    if fr.reliable:
                        fund_hz = fr.fundamental_hz
                        p = frequency.nearest_note(fund_hz, a4_hz)
                        ms += [metric("fundamental_hz", "Hz", fund_hz, MF, RF),
                               metric("nearest_note", "", p.note_name, MF, RF, reference_level=f"A4 = {a4_hz} Hz, 12-TET"),
                               metric("cents_from_nearest_note", "cents", p.cents_from_nearest, MF, RF)]
                    else:
                        fund_reason = ("fundamental ambiguous: " + ", ".join(
                            f"{a['frequency_hz']:.6g} Hz" for a in fr.alternatives) + f" vs {fr.fundamental_hz:.6g} Hz; "
                            "use --fundamental to resolve")
                        ms += [metric("fundamental_hz", "Hz", None, MF, RF, reference_level=fund_reason)]
                except MeasurementError as exc:
                    fund_reason = f"fundamental unavailable: {exc.code}: {exc.message}"
                    extra["fundamental_error"] = exc.to_dict()
                    ms += [metric("fundamental_status", "", f"error {exc.code}", MF, RF),
                           metric("fundamental_hz", "Hz", None, MF, RF, reference_level=fund_reason)]
                cks = []
                if exp.frequency_hz is not None:
                    c = None if fund_hz is None else 1200.0 * math.log2(fund_hz / exp.frequency_hz)
                    cks.append(check("pitch error (inferred fundamental)", "cents", c, 0.0,
                                     Tolerance("abs", exp.tolerance_cents, "cents", "user-supplied tolerance", USER, "product_acceptance"),
                                     f"{exp.frequency_hz} Hz" + (f"; {fund_reason}" if fund_reason else "")))
                return ms, cks, {"measurements": extra}
            results.append(_record(f"MEAS-FRQ-{tag}", f"Frequency and pitch, channel {ch}", "FRQ", ["DSP-012"], ch, fq))

        if "distortion" in groups:
            def ds(x=x):
                r = distortion.measure_distortion(x, fs, band=band, f0_hint=f0_hint, max_harmonic=max_harmonic)
                M, R = distortion.METHOD_ID, distortion.METHOD_REVISION
                bw = list(r.band_hz)
                ms = [metric("fundamental_hz", "Hz", r.fundamental_hz, M, R),
                      metric("thd_ratio", "ratio", r.thd_ratio, M, R, bandwidth_hz=bw),
                      metric("thd_percent", "%", r.thd_percent, M, R, bandwidth_hz=bw),
                      metric("thd_db", "dB", r.thd_db, M, R, bandwidth_hz=bw, reference_level="fundamental RMS"),
                      metric("thdn_ratio", "ratio", r.thdn_ratio, M, R, bandwidth_hz=bw, window=r.residual_window),
                      metric("thdn_percent", "%", r.thdn_percent, M, R, bandwidth_hz=bw, window=r.residual_window),
                      metric("thdn_db", "dB", r.thdn_db, M, R, bandwidth_hz=bw, window=r.residual_window,
                             reference_level="fundamental RMS"),
                      metric("harmonics_counted", "count", r.harmonics_counted, M, R),
                      metric("harmonics_excluded_by_cap", "count", r.harmonics_excluded_by_cap, M, R),
                      metric("harmonics_in_band", "count", r.harmonics_in_band, M, R),
                      metric("thd_scope", "", r.thd_scope, M, R),
                      metric("thd_is_order_limited", "", r.thd_is_order_limited, M, R),
                      metric("excluded_harmonics_power_ratio", "ratio", r.excluded_harmonics_power_ratio, M, R,
                             reference_level="fundamental power; spectral estimate"),
                      metric("thd_full_band_estimate_ratio", "ratio", r.thd_full_band_estimate_ratio, M, R,
                             bandwidth_hz=bw, reference_level="ESTIMATE: fitted orders + spectral estimate of excluded "
                             f"orders; status {r.thd_full_band_estimate_status}"),
                      metric("thd_full_band_estimate_status", "", r.thd_full_band_estimate_status, M, R,
                             reference_level="; ".join(r.thd_full_band_estimate_reasons)),
                      metric("excluded_harmonics_noise_contamination", "ratio",
                             r.excluded_harmonics_noise_contamination, M, R,
                             reference_level="estimated noise / excluded-order estimate"),
                      metric("fundamental_status", "", r.fundamental_status, M, R),
                      metric("fundamental_presence", "", r.fundamental_presence, M, R),
                      metric("fit_condition_number", "", r.fit_diagnostics.get("condition_number"), M, R)]
                cks = []
                if exp.max_thd_db is not None:
                    cks.append(check("THD", "dB", r.thd_db, None,
                                     Tolerance("max", exp.max_thd_db, "dB", "user-supplied limit", USER, "product_acceptance"), f"<= {exp.max_thd_db} dB"))
                if exp.max_thdn_db is not None:
                    cks.append(check("THD+N", "dB", r.thdn_db, None,
                                     Tolerance("max", exp.max_thdn_db, "dB", "user-supplied limit", USER, "product_acceptance"), f"<= {exp.max_thdn_db} dB"))
                return ms, cks, {"measurements": {"distortion": r.to_dict()}}
            results.append(_record(f"MEAS-THD-{tag}", f"Harmonic distortion and THD+N, channel {ch}", "THD",
                                   ["DSP-005", "DSP-006"], ch, ds))
    return results


def analyse_latency(stim: AudioFile, resp: AudioFile, *, channel: int = 0, refine: bool = True,
                    exp: Expectations | None = None,
                    max_phase_residual_rad: float | None = None,
                    max_secondary_ratio: float | None = None) -> list[dict[str, Any]]:
    exp = exp or Expectations()

    def fn():
        from dsp_lab import errors
        if stim.sample_rate != resp.sample_rate:
            raise MeasurementError(errors.RATE_MISMATCH,
                                   f"stimulus {stim.sample_rate} Hz vs response {resp.sample_rate} Hz")
        for af, name in ((stim, "stimulus"), (resp, "response")):
            if not (0 <= channel < af.channels):
                raise MeasurementError(errors.BAD_ARGUMENT, f"{name} has no channel {channel}")
        r = latency.measure_latency(stim.samples[:, channel], resp.samples[:, channel], float(stim.sample_rate),
                                    refine=refine, max_phase_residual_rad=max_phase_residual_rad,
                                    max_secondary_ratio=max_secondary_ratio)
        M, R = latency.METHOD_ID, latency.METHOD_REVISION
        ms = [metric("latency_samples", "samples", r.latency_samples, M, R),
              metric("latency_ms", "ms", r.latency_seconds * 1e3, M, R),
              metric("integer_lag_samples", "samples", r.integer_lag_samples, M, R),
              metric("fractional_samples", "samples", r.fractional_samples, M, R),
              metric("correlation_coefficient", "", r.correlation_coefficient, M, R),
              metric("polarity", "", r.polarity, M, R),
              metric("secondary_peak_ratio", "", r.secondary_peak_ratio, M, R,
                     reference_level=f"ambiguous at >= {r.max_secondary_ratio}"),
              metric("stimulus_secondary_ratio", "", r.stimulus_secondary_ratio, M, R),
              metric("phase_residual_rms_rad", "rad", r.phase_residual_rms_rad, M, R,
                     reference_level=f"pure-delay model invalid above {r.max_phase_residual_rad} rad"),
              metric("reliable", "", r.reliable, M, R)]
        cks = []
        if exp.declared_latency is not None:
            cks.append(check("latency discrepancy vs declared", "samples", r.latency_samples - exp.declared_latency, 0.0,
                             Tolerance("abs", exp.tolerance_samples, "samples", "user-supplied tolerance", USER, "product_acceptance"),
                             f"declared {exp.declared_latency} samples"))
        return ms, cks, {"measurements": {"latency": r.to_dict()}}
    return [_record("MEAS-LAT", f"Processing latency, channel {channel}", "LAT", ["DSP-015"], channel, fn)]
