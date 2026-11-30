"""``transfer`` command: transfer function, phase, group delay and impulse
response of a device from a stimulus WAV and a capture WAV (M2.1).

The report is an ``analyse``-type report (schema dsp-lab.report/2, unchanged)
with one MEAS-TF record per measurement. Its verdict is NOT_EVALUATED (a
measurement, not a test) or ERROR when the measurement is invalid. Arrays
are written next to the JSON report as .npy files; each is listed with its
SHA-256, shape and dtype in measurements.artifacts.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import impulse, linearity, transfer
from dsp_lab.errors import MeasurementError
from dsp_lab.io import AudioFile
from dsp_lab.runner.analyse import _record, metric

MODES = ("aperiodic", "periodic", "cross-spectral", "impulse")


def _channel(af: AudioFile, ch: int, name: str) -> np.ndarray:
    if not 0 <= ch < af.channels:
        raise MeasurementError(errors.BAD_ARGUMENT, f"{name} has no channel {ch}")
    return np.asarray(af.samples[:, ch], dtype=np.float64)


def _save(out_dir: Path | None, stem: str, name: str, arr: np.ndarray, listing: list[dict[str, Any]]) -> None:
    if out_dir is None:
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    np.save(buf, np.ascontiguousarray(arr), allow_pickle=False)
    data = buf.getvalue()
    path = out_dir / f"{stem}.{name}.npy"
    path.write_bytes(data)
    listing.append({"name": name, "file": path.name, "sha256": hashlib.sha256(data).hexdigest(),
                    "shape": list(arr.shape), "dtype": str(arr.dtype)})


def _estimate(mode: str, x: np.ndarray, y: np.ndarray, fs: float, cfs: float, period: int | None,
              noise: np.ndarray | None) -> transfer.TransferEstimate:
    if mode in ("aperiodic", "impulse"):
        return transfer.estimate_aperiodic(x, y, fs, capture_fs=cfs, noise=noise)
    if mode == "periodic":
        if not period:
            raise MeasurementError(errors.BAD_ARGUMENT, "--period is required in periodic mode")
        if x.size < period:
            raise MeasurementError(errors.LENGTH_MISMATCH, "stimulus shorter than one period")
        return transfer.estimate_periodic(x[:period], y, fs, capture_fs=cfs)
    if mode == "cross-spectral":
        return transfer.estimate_cross_spectral(x, y, fs, capture_fs=cfs)
    raise MeasurementError(errors.BAD_ARGUMENT, f"unknown mode {mode!r}")


def analyse_transfer(stim: AudioFile, cap: AudioFile, *, mode: str = "aperiodic", channel: int = 0,
                     period: int | None = None, noise: AudioFile | None = None, repeat: AudioFile | None = None,
                     level_stimulus: AudioFile | None = None, level_capture: AudioFile | None = None,
                     beta: float | None = None, group_delay_method: str | None = None,
                     sweep_harmonics: bool = False, out_dir: str | Path | None = None,
                     stem: str = "transfer") -> list[dict[str, Any]]:
    out = Path(out_dir) if out_dir is not None else None

    def fn():
        fs, cfs = float(stim.sample_rate), float(cap.sample_rate)
        x = _channel(stim, channel, "stimulus")
        y = _channel(cap, channel, "capture")
        nz = None
        if noise is not None:
            if float(noise.sample_rate) != cfs:
                raise MeasurementError(errors.RATE_MISMATCH, "noise capture rate differs from the capture rate")
            nz = _channel(noise, channel, "noise capture")
        est = _estimate(mode, x, y, fs, cfs, period, nz)
        M, R = transfer.METHOD_ID, transfer.METHOD_REVISION
        listing: list[dict[str, Any]] = []
        gd = est.group_delay(group_delay_method)
        unw, runs = est.phase_unwrapped_rad()
        for name, arr in (("frequencies_hz", est.frequencies_hz), ("H", est.H), ("reasons", est.reasons),
                          ("excitation_db", est.excitation_db), ("magnitude_db", est.magnitude_db()),
                          ("phase_wrapped_rad", est.phase_wrapped_rad()), ("phase_unwrapped_rad", unw),
                          ("group_delay_samples", gd.samples), ("group_delay_seconds", gd.seconds)):
            _save(out, stem, name, np.asarray(arr), listing)
        if est.coherence is not None:
            _save(out, stem, "coherence", est.coherence, listing)
            _save(out, stem, "H2", est.H_alternative, listing)
        ms = [metric("n_fft", "samples", est.n_fft, M, R),
              metric("bin_width_hz", "Hz", est.sample_rate / est.n_fft, M, R),
              metric("magnitude_valid_bins", "bins", int(np.count_nonzero(est.magnitude_valid)), M, R),
              metric("phase_valid_bins", "bins", int(np.count_nonzero(est.phase_valid)), M, R),
              metric("phase_segments", "", len(runs), M, R),
              metric("group_delay_method", "", gd.method, M, R)]
        extra: dict[str, Any] = {"transfer": est.summary(), "artifacts": listing,
                                 "phase_segments_bins": runs[:200]}
        ir = None
        if mode == "impulse":
            ir = impulse.direct_impulse(x, y, fs, capture_fs=cfs, noise=nz)
        elif mode in ("aperiodic", "periodic"):
            ir = impulse.deconvolve(est, beta=beta)
        if ir is not None:
            MI, RI = impulse.METHOD_ID, impulse.METHOD_REVISION
            _save(out, stem, "ir_raw", ir.raw, listing)
            _save(out, stem, "ir_causal", ir.causal, listing)
            _save(out, stem, "ir_acausal", ir.acausal, listing)
            ms += [metric("ir_peak_time_samples", "samples", ir.diagnostics["peak_time_samples"], MI, RI),
                   metric("ir_peak_time_ms", "ms", ir.diagnostics["peak_time_s"] * 1e3, MI, RI),
                   metric("ir_peak_value", "", ir.diagnostics["peak_value"], MI, RI)]
            extra["impulse_response"] = ir.summary()
        evidence: dict[str, Any] = {}
        if repeat is not None:
            evidence["repeat_pair"] = (est, _estimate(mode, x, _channel(repeat, channel, "repeat capture"), fs,
                                                      float(repeat.sample_rate), period, None))
        if level_stimulus is not None and level_capture is not None:
            xb = _channel(level_stimulus, channel, "level stimulus")
            evidence["level_pair"] = (est, _estimate(mode, xb, _channel(level_capture, channel, "level capture"),
                                                     float(level_stimulus.sample_rate),
                                                     float(level_capture.sample_rate), period, None))
        if sweep_harmonics:
            # Opt-in: only meaningful for an exponential-sweep stimulus and a high-SNR capture, because
            # capture noise also appears at negative time after deconvolution (LIM-41).
            if mode != "aperiodic" or ir is None:
                raise MeasurementError(errors.BAD_ARGUMENT, "--sweep-harmonics needs aperiodic mode (sweep stimulus)")
            evidence["sweep_ir"] = ir
        assessment = linearity.assess(**evidence)
        est.applicability = assessment.classification
        extra["applicability"] = assessment.to_dict()
        ms.append(metric("applicability", "", assessment.classification, linearity.METHOD_ID,
                         linearity.METHOD_REVISION))
        return ms, [], {"measurements": extra,
                        "notes": [assessment.statement,
                                  "Bins that fail a validity mask carry no H, phase or group-delay value (NaN in the "
                                  "arrays) and a reason code in 'reasons' (" +
                                  ", ".join(f"{k} = {v}" for k, v in transfer.REASONS.items()) + ")."]}

    dsp_ids = ["DSP-001", "DSP-002", "DSP-004"] + (["DSP-003"] if mode != "cross-spectral" else [])
    return [_record("MEAS-TF", f"Transfer function and impulse response ({mode}), channel {channel}", "TF",
                    sorted(dsp_ids), channel, fn)]
