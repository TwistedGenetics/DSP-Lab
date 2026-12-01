"""``transfer`` command: transfer function, phase, group delay and impulse
response of a device from a stimulus WAV and a capture WAV (M2.1).

The report is an ``analyse``-type report (schema dsp-lab.report/2, unchanged)
with one MEAS-TF record per measurement. Its verdict is NOT_EVALUATED (a
measurement, not a test) or ERROR when the measurement is invalid. Arrays
are written next to the JSON report as .npy files; each is listed with its
SHA-256, shape and dtype in measurements.artifacts.

M2.1 corrective actions:
* LAB-M2-004: in periodic mode the stimulus must be one period (a template) or
  the complete played stream, every period identical to the first
  (transfer.validate_periodic_stimulus); anything else is ERROR
  STIMULUS_NOT_PERIODIC or LENGTH_MISMATCH. The template is never just the
  first ``period`` samples of an unchecked stream.
* LAB-M2-005: repeat and level evidence is validated (linearity method
  revision 2). Evidence that is not what the option means (the capture file
  itself as its repeat; a level stimulus that is not a scaled copy of the
  stimulus or has no measurable level difference; a different frequency grid)
  is ERROR INVALID_EVIDENCE. Valid but undecidable evidence gives the
  classification ``insufficient_evidence``.
* LAB-M2-006: the applicability is decided before any summary is written, so
  the JSON (measurements.applicability, measurements.transfer.applicability),
  the metrics, the artifact listing and the HTML carry one classification and
  one interpretation; a time-varying result is marked diagnostic-only.
* LAB-M2-010: every option is either applied in the selected mode or rejected
  with ERROR UNSUPPORTED_ARGUMENT (table SUPPORTED); the report records the
  supplied and the applied settings.
* D6 (OWNER-020): both group-delay methods are reported where applicable, each
  with its validity range, modulus and absolute/ambiguous status.

M2.2 (opt-in, needs configuration 5.0.0 or later): ``--secondary-paths`` runs
dsp_lab.analysis.secondary on the impulse response (impulse, aperiodic and
periodic modes) and adds measurements.secondary_paths with every arrival's
observation, estimate, interpretation, physical-cause status and trust, the
ringing characterisation, the noise model and the thresholds; the model,
residual and threshold arrays are saved beside the other arrays.
``--declared-path NAME=DELAY[:TOL]`` declares an expected parallel path.
"""

from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import impulse, linearity, secondary, transfer
from dsp_lab.errors import MeasurementError
from dsp_lab.io import AudioFile
from dsp_lab.runner.analyse import _record, metric

MODES = ("aperiodic", "periodic", "cross-spectral", "impulse")

# Options applied in each mode (LAB-M2-010). Anything supplied outside this table is rejected.
SUPPORTED: dict[str, frozenset[str]] = {
    "aperiodic": frozenset({"noise", "repeat", "level", "beta", "sweep_harmonics", "group_delay_method",
                            "secondary_paths", "declared_paths"}),
    "impulse": frozenset({"noise", "repeat", "level", "group_delay_method", "secondary_paths", "declared_paths"}),
    "periodic": frozenset({"period", "noise", "repeat", "level", "beta", "group_delay_method", "secondary_paths",
                           "declared_paths"}),
    "cross-spectral": frozenset({"repeat", "level", "group_delay_method"}),
}
UNSUPPORTED_WHY = {
    "period": "only periodic mode has a period (aperiodic and impulse modes analyse one finite record; "
              "cross-spectral mode uses Welch segments, method_defaults.transfer.welch_segment)",
    "noise": "cross-spectral mode judges noise through the coherence mask; a noise-only capture is not used",
    "beta": "regularisation applies only to deconvolved impulse responses (aperiodic and periodic modes); impulse "
            "mode reads the response directly and cross-spectral mode computes none",
    "sweep_harmonics": "the negative-time harmonic test needs an exponential-sweep stimulus in aperiodic mode",
    "secondary_paths": "cross-spectral mode computes no impulse response",
    "declared_paths": "cross-spectral mode computes no impulse response",
}
OPTION_FLAGS = {"period": "--period", "noise": "--noise", "repeat": "--repeat",
                "level": "--level-stimulus/--level-capture", "beta": "--beta",
                "sweep_harmonics": "--sweep-harmonics", "group_delay_method": "--group-delay-method",
                "secondary_paths": "--secondary-paths", "declared_paths": "--declared-path"}


def _channel(af: AudioFile, ch: int, name: str) -> np.ndarray:
    if not 0 <= ch < af.channels:
        raise MeasurementError(errors.BAD_ARGUMENT, f"{name} has no channel {ch}")
    return np.asarray(af.samples[:, ch], dtype=np.float64)


def _save(out_dir: Path | None, stem: str, name: str, arr: np.ndarray, listing: list[dict[str, Any]],
          **meta: Any) -> None:
    if out_dir is None:
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    np.save(buf, np.ascontiguousarray(arr), allow_pickle=False)
    data = buf.getvalue()
    path = out_dir / f"{stem}.{name}.npy"
    path.write_bytes(data)
    listing.append({"name": name, "file": path.name, "sha256": hashlib.sha256(data).hexdigest(),
                    "shape": list(arr.shape), "dtype": str(arr.dtype), **meta})


def _same_file(a: AudioFile, b: AudioFile) -> bool:
    try:
        return os.path.samefile(a.path, b.path)
    except (OSError, TypeError, ValueError):
        return bool(a.path) and a.path == b.path


def is_supplied(v: Any) -> bool:
    """An option counts as supplied unless it is absent (None) or a boolean flag left off (False). Numeric zero
    is a supplied value (LAB-M2-014): ``0 in (None, False)`` is True in Python because 0 == False, so a
    membership test must not be used here."""
    return v is not None and v is not False


def check_supported(mode: str, supplied: dict[str, Any]) -> None:
    """ERROR UNSUPPORTED_ARGUMENT for every supplied option the mode does not apply (LAB-M2-010, LAB-M2-014)."""
    if mode not in SUPPORTED:
        raise MeasurementError(errors.BAD_ARGUMENT, f"unknown mode {mode!r}")
    bad = [k for k, v in supplied.items() if is_supplied(v) and k not in SUPPORTED[mode]]
    if bad:
        raise MeasurementError(errors.UNSUPPORTED_ARGUMENT,
                               f"{mode} mode does not apply " + ", ".join(OPTION_FLAGS[k] for k in bad) + ": " +
                               "; ".join(UNSUPPORTED_WHY.get(k, "not supported in this mode") for k in bad),
                               mode=mode, unsupported=[OPTION_FLAGS[k] for k in bad])
    if mode == "periodic":
        per = supplied.get("period")
        if not is_supplied(per):
            raise MeasurementError(errors.BAD_ARGUMENT, "--period is required in periodic mode")
        if isinstance(per, bool) or not isinstance(per, (int, np.integer)) or per < 2:
            raise MeasurementError(errors.BAD_ARGUMENT, f"--period {per!r} is not a valid period: it must be an "
                                   "integer number of samples >= 2", period=per)


def _secondary_note(an: secondary.SecondaryPathAnalysis) -> str:
    if an.status != "assessed":
        return "Secondary paths: not assessable (" + "; ".join(an.trust.get("reasons", [])) + ")."
    parts = []
    for a in an.arrivals:
        c = a["interpretation"]["class"]
        if c in (secondary.SECONDARY, secondary.AMBIGUOUS):
            e = a["estimate"]
            parts.append(f"{c.replace('_', ' ')} at {e['delay_samples']:+.3f} samples, {e['level_db_re_main']:.1f} dB "
                         f"re main ({'trusted' if a['trust']['trusted'] else 'diagnostic only'})")
    head = ("Secondary paths: " + ("; ".join(parts[:8]) + (" ..." if len(parts) > 8 else "") if parts else
                                  "no secondary arrival above the detection threshold"))
    return head + (". The physical cause of an arrival is not established from one measurement (echo, reflection "
                   "and delayed parallel path give the same impulse response).")


def _stimulus(mode: str, x: np.ndarray, period: int | None, capture_len: int) -> np.ndarray:
    """The stimulus the estimator uses: periodic mode -> the validated one-period template (LAB-M2-004)."""
    if mode == "periodic":
        return transfer.validate_periodic_stimulus(x, int(period), capture_length=capture_len)
    return x


def _estimate(mode: str, x: np.ndarray, y: np.ndarray, fs: float, cfs: float, period: int | None,
              noise: np.ndarray | None, n_fft: int | None = None) -> transfer.TransferEstimate:
    if mode in ("aperiodic", "impulse"):
        return transfer.estimate_aperiodic(x, y, fs, capture_fs=cfs, noise=noise, n_fft=n_fft)
    if mode == "periodic":
        return transfer.estimate_periodic(_stimulus(mode, x, period, y.size), y, fs, capture_fs=cfs, noise=noise)
    if mode == "cross-spectral":
        return transfer.estimate_cross_spectral(x, y, fs, capture_fs=cfs)
    raise MeasurementError(errors.BAD_ARGUMENT, f"unknown mode {mode!r}")


def _evidence_estimate(what: str, mode: str, x: np.ndarray, y: np.ndarray, fs: float, cfs: float,
                       period: int | None, primary: transfer.TransferEstimate) -> transfer.TransferEstimate:
    """Estimate for repeat / level evidence on the primary estimate's frequency grid; any failure is
    INVALID_EVIDENCE (the evidence, not the device measurement, is at fault)."""
    try:
        return _estimate(mode, x, y, fs, cfs, period, None,
                         n_fft=primary.n_fft if mode in ("aperiodic", "impulse") else None)
    except MeasurementError as exc:
        raise MeasurementError(errors.INVALID_EVIDENCE, f"{what} cannot be analysed on the primary estimate's "
                               f"grid: {exc.code}: {exc.message}", evidence=what, cause=exc.code) from None


def analyse_transfer(stim: AudioFile, cap: AudioFile, *, mode: str = "aperiodic", channel: int = 0,
                     period: int | None = None, noise: AudioFile | None = None, repeat: AudioFile | None = None,
                     level_stimulus: AudioFile | None = None, level_capture: AudioFile | None = None,
                     beta: float | None = None, group_delay_method: str | None = None,
                     sweep_harmonics: bool = False, secondary_paths: bool = False,
                     declared_paths: list[dict[str, Any]] | None = None, out_dir: str | Path | None = None,
                     stem: str = "transfer") -> list[dict[str, Any]]:
    out = Path(out_dir) if out_dir is not None else None

    def fn():
        supplied = {"period": period, "noise": noise.path if noise is not None else None,
                    "repeat": repeat.path if repeat is not None else None,
                    "level": ([level_stimulus.path, level_capture.path]
                              if level_stimulus is not None and level_capture is not None else None),
                    "beta": beta, "sweep_harmonics": bool(sweep_harmonics), "group_delay_method": group_delay_method,
                    "secondary_paths": bool(secondary_paths), "declared_paths": declared_paths or None}
        if declared_paths and not secondary_paths:
            raise MeasurementError(errors.BAD_ARGUMENT, "--declared-path needs --secondary-paths")
        if (level_stimulus is None) != (level_capture is None):
            raise MeasurementError(errors.BAD_ARGUMENT, "--level-stimulus and --level-capture must be given together")
        check_supported(mode, supplied)
        fs, cfs = float(stim.sample_rate), float(cap.sample_rate)
        x = _channel(stim, channel, "stimulus")
        y = _channel(cap, channel, "capture")
        nz = None
        if noise is not None:
            if float(noise.sample_rate) != cfs:
                raise MeasurementError(errors.RATE_MISMATCH, "noise capture rate differs from the capture rate")
            nz = _channel(noise, channel, "noise capture")
        if repeat is not None and _same_file(repeat, cap):
            raise MeasurementError(errors.INVALID_EVIDENCE, "the repeat capture is the capture file itself: a repeat "
                                   "must be a second capture of the same stimulus", evidence="repeat")
        est = _estimate(mode, x, y, fs, cfs, period, nz)
        M, R = transfer.METHOD_ID, transfer.METHOD_REVISION
        gd_method = group_delay_method or transfer._method("group_delay_method")

        # -- applicability first (LAB-M2-006): every later summary reads the final classification
        evidence: dict[str, Any] = {}
        provenance: dict[str, Any] = {}
        if repeat is not None:
            yr = _channel(repeat, channel, "repeat capture")
            evidence["repeat_pair"] = (est, _evidence_estimate("repeat capture", mode, x, yr, fs,
                                                               float(repeat.sample_rate), period, est))
            provenance["repeat"] = {"file_sha256": repeat.file_sha256,
                                    "identical_content_to_capture": repeat.file_sha256 == cap.file_sha256}
        if level_stimulus is not None and level_capture is not None:
            xb = _channel(level_stimulus, channel, "level stimulus")
            yb = _channel(level_capture, channel, "level capture")
            eb = _evidence_estimate("level capture", mode, xb, yb, float(level_stimulus.sample_rate),
                                    float(level_capture.sample_rate), period, est)
            evidence["level_pair"] = (est, eb)
            xa_t = _stimulus(mode, x, period, y.size)
            try:
                xb_t = _stimulus(mode, xb, period, yb.size)
            except MeasurementError as exc:
                raise MeasurementError(errors.INVALID_EVIDENCE, f"level stimulus: {exc.code}: {exc.message}",
                                       evidence="level", cause=exc.code) from None
            evidence["level_stimuli"] = (xa_t, xb_t)
            provenance["level"] = {"stimulus_file_sha256": level_stimulus.file_sha256,
                                   "capture_file_sha256": level_capture.file_sha256}
        ir = None
        sp_note = None
        if mode == "impulse":
            ir = impulse.direct_impulse(x, y, fs, capture_fs=cfs, noise=nz)
        elif mode in ("aperiodic", "periodic"):
            ir = impulse.deconvolve(est, beta=beta)
        if sweep_harmonics:
            # Opt-in (OWNER-018 / D4): only meaningful for an exponential-sweep stimulus and a high-SNR capture,
            # because capture noise also appears at negative time after deconvolution (LIM-41).
            evidence["sweep_ir"] = ir
        assessment = linearity.assess(**evidence)
        rejected = {k: t for k, t in assessment.tests.items() if t.get("status") == linearity.REJECTED}
        if rejected:
            raise MeasurementError(errors.INVALID_EVIDENCE, "; ".join(
                f"{k} evidence rejected: " + "; ".join(t.get("reasons", [])) for k, t in rejected.items()),
                evidence=sorted(rejected))
        est.applicability = assessment.classification
        interp = assessment.interpretation
        diag_only = assessment.diagnostic_only
        tag = {"interpretation": interp, "diagnostic_only": diag_only}

        # -- arrays
        listing: list[dict[str, Any]] = []
        gd_all = est.group_delays()
        gd = est.group_delay(gd_method)
        unw, runs = est.phase_unwrapped_rad()
        for name, arr in (("frequencies_hz", est.frequencies_hz), ("H", est.H), ("reasons", est.reasons),
                          ("excitation_db", est.excitation_db), ("magnitude_db", est.magnitude_db()),
                          ("phase_wrapped_rad", est.phase_wrapped_rad()), ("phase_unwrapped_rad", unw),
                          ("group_delay_samples", gd.samples), ("group_delay_seconds", gd.seconds)):
            _save(out, stem, name, np.asarray(arr), listing, **tag)
        for m_name, g in gd_all.items():
            if isinstance(g, transfer.GroupDelay):
                mn = m_name.replace('-', '_')
                _save(out, stem, f"group_delay_{mn}_samples", g.samples, listing,
                      group_delay_method=m_name, absolute=g.absolute, modulus_samples=g.modulus_samples,
                      qualification=g.qualification.get("status"), **tag)
                if g.wrap_sensitivity_samples is not None:
                    # E3: raw diagnostic results are preserved beside the qualified values
                    _save(out, stem, f"group_delay_{mn}_raw_samples", g.raw_samples, listing,
                          group_delay_method=m_name, content="every computed value, before qualification", **tag)
                    _save(out, stem, f"{mn}_wrap_sensitivity_samples", g.wrap_sensitivity_samples, listing,
                          group_delay_method=m_name, content="per-bin wrap sensitivity (diagnostic, not an error "
                          "bound)", **tag)
                    _save(out, stem, f"{mn}_wrap_bound_samples", g.wrap_bound_samples, listing,
                          group_delay_method=m_name, content="per-bin wrap bound N ||h(|t| > N/4)||_1 / |H| "
                          "(qualification statistic, not an error bound)", **tag)
        if est.coherence is not None:
            _save(out, stem, "coherence", est.coherence, listing, **tag)
            _save(out, stem, "H2", est.H_alternative, listing, **tag)
        ms = [metric("n_fft", "samples", est.n_fft, M, R),
              metric("bin_width_hz", "Hz", est.sample_rate / est.n_fft, M, R),
              metric("magnitude_valid_bins", "bins", int(np.count_nonzero(est.magnitude_valid)), M, R),
              metric("phase_valid_bins", "bins", int(np.count_nonzero(est.phase_valid)), M, R),
              metric("phase_segments", "", len(runs), M, R),
              metric("group_delay_method", "", gd.method, M, R),
              metric("group_delay_absolute", "", gd.absolute, M, R),
              metric("group_delay_modulus_samples", "samples", gd.modulus_samples, M, R),
              metric("group_delay_qualification", "", gd.qualification.get("status"), M, R)]
        applied: dict[str, Any] = {"mode": mode, "channel": channel, "n_fft": est.n_fft,
                                   "group_delay_method": gd.method,
                                   "group_delay_method_source": "argument" if group_delay_method else "configuration",
                                   "period": est.period if mode == "periodic" else None,
                                   "noise_reference": None, "beta": None, "sweep_harmonics": bool(sweep_harmonics),
                                   "evidence": sorted(k for k in evidence if k != "level_stimuli")}
        if nz is not None:
            applied["noise_reference"] = {
                "aperiodic": "per-bin SNR mask and noise-referenced truncation check (primary capture only)",
                "impulse": "per-bin SNR mask, noise-referenced truncation check and direct-IR noise floor "
                           "(primary capture only)",
                "periodic": "per-bin SNR mask of the period mean (primary capture only)"}[mode]
        if mode == "periodic":
            applied["stimulus_contract"] = ("one-period template" if x.size == est.period else
                                            f"played stream of {x.size // est.period} identical periods (validated)")
        extra: dict[str, Any] = {"transfer": est.summary(), "artifacts": listing,
                                 "phase_segments_bins": runs[:200],
                                 "group_delay": {"selected": gd.method,
                                                 "methods": {k: (g.metadata() if isinstance(g, transfer.GroupDelay)
                                                                 else g) for k, g in gd_all.items()}}}
        if ir is not None:
            MI, RI = impulse.METHOD_ID, impulse.METHOD_REVISION
            applied["beta"] = ir.settings.get("regularization_beta")
            _save(out, stem, "ir_raw", ir.raw, listing, **tag)
            _save(out, stem, "ir_causal", ir.causal, listing, **tag)
            _save(out, stem, "ir_acausal", ir.acausal, listing, **tag)
            if ir.validated is not None:
                _save(out, stem, "ir_validated", ir.validated, listing,
                      reconstruction="valid bins only (LAB-M2-008)", **tag)
                _save(out, stem, "ir_invalid_bin_contribution", ir.invalid_contribution, listing,
                      reconstruction="raw minus validated: content from masked bins", **tag)
            dg = ir.diagnostics
            ms += [metric("ir_peak_present", "", dg.get("peak_present"), MI, RI),
                   metric("ir_peak_time_samples", "samples", dg["peak_time_samples"], MI, RI),
                   metric("ir_peak_time_ms", "ms", dg["peak_time_s"] * 1e3 if dg["peak_time_s"] is not None else None,
                          MI, RI),
                   metric("ir_peak_time_absolute", "", dg.get("peak_time_absolute"), MI, RI),
                   metric("ir_peak_value", "", dg["peak_value"], MI, RI)]
            if "invalid_bin_contribution_max_abs" in dg:
                ms.append(metric("ir_trust_floor", "signal units", dg["invalid_bin_contribution_max_abs"], MI, RI))
            extra["impulse_response"] = ir.summary()
            if secondary_paths:
                an = secondary.analyse(ir, est if mode != "impulse" else None, noise=nz if mode == "impulse" else None,
                                       declared_paths=declared_paths,
                                       time_variance_detected=True if assessment.diagnostic_only else None)
                MS, RS = secondary.METHOD_ID, secondary.METHOD_REVISION
                summ = an.summary()
                cc = summ["class_counts"]
                trusted = [a for a in an.detections() if a["trust"]["trusted"]]
                ms += [metric("secondary_paths_status", "", an.status, MS, RS),
                       metric("secondary_arrivals", "arrivals", cc[secondary.SECONDARY], MS, RS),
                       metric("secondary_arrivals_trusted", "arrivals", len(trusted), MS, RS),
                       metric("ambiguous_arrivals", "arrivals", cc[secondary.AMBIGUOUS], MS, RS),
                       metric("reconstruction_artifacts", "features", cc[secondary.ARTIFACT], MS, RS)]
                if an.main is not None:
                    st = max((a for a in an.detections()), key=lambda a: abs(a["estimate"]["amplitude_rel"]),
                             default=None)
                    ms.append(metric("strongest_secondary_arrival_db_re_main", "dB",
                                     st["estimate"]["level_db_re_main"] if st else None, MS, RS))
                    ms.append(metric("strongest_secondary_arrival_delay_samples", "samples",
                                     st["estimate"]["delay_samples"] if st else None, MS, RS))
                    for name, arr in (("model", an.model), ("residual", an.residual), ("threshold", an.threshold)):
                        _save(out, stem, f"secondary_{name}", arr, listing,
                              content=f"secondary-path analysis {name} on the analysis buffer", **tag)
                extra["secondary_paths"] = summ
                sp_note = _secondary_note(an)
        ms += [metric("applicability", "", assessment.classification, linearity.METHOD_ID, linearity.METHOD_REVISION),
               metric("result_interpretation", "", interp, linearity.METHOD_ID, linearity.METHOD_REVISION),
               metric("diagnostic_only", "", diag_only, linearity.METHOD_ID, linearity.METHOD_REVISION)]
        extra["applicability"] = {**assessment.to_dict(), "evidence_provenance": provenance}
        extra["settings"] = {"supplied": supplied, "applied": applied}
        notes = [assessment.statement] + ([sp_note] if sp_note else [])
        if diag_only:
            notes.insert(0, "DIAGNOSTIC ONLY: the device is time-varying; H, phase, group delay and impulse "
                            "response describe this capture only and are not a transfer function of the device.")
        if ir is not None and not ir.diagnostics.get("peak_present", True):
            notes.append("Impulse response: no non-zero sample, so no arrival was measured (peak absent).")
        qs = gd.qualification
        if qs.get("status") in ("unqualified", "partially_qualified"):
            notes.append(f"Group delay ({gd.method}) {qs['status'].replace('_', ' ')}: {qs['bins_unqualified']} of "
                         f"{qs['bins_evaluated']} bins have a wrap bound above {qs['limit_samples']:g} samples "
                         "and carry no group-delay value; their raw values are kept in the *_raw_samples artifact. "
                         "The criterion is a qualification, not an error bound.")
        notes += [f"Group delay ({gd.method}): " + (
            "absolute (time origin known)." if gd.absolute else
            f"known only modulo {gd.modulus_samples:g} samples; not an absolute latency."),
            "Bins that fail a validity mask carry no H, phase or group-delay value (NaN in the arrays) and a reason "
            "code in 'reasons' (" + ", ".join(f"{k} = {v}" for k, v in transfer.REASONS.items()) + ")."]
        return ms, [], {"measurements": extra, "notes": notes}

    dsp_ids = ["DSP-001", "DSP-002", "DSP-004"] + (["DSP-003"] if mode != "cross-spectral" else [])
    return [_record("MEAS-TF", f"Transfer function and impulse response ({mode}), channel {channel}", "TF",
                    sorted(dsp_ids), channel, fn)]
