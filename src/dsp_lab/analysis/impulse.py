"""Impulse-response estimation (DSP-003): direct impulse capture and
regularised deconvolution, with the raw and processed responses preserved.

Method (revision 1); derivations in docs/MEASUREMENT_MATHEMATICS.md, "M2.1".

* ``direct_impulse``: the stimulus is one non-zero sample of amplitude A at
  index n0. raw[n] = y[n] / A over the whole capture with time index
  t = n - n0. causal = raw[n0:] (t >= 0), pre-stimulus = raw[:n0] (t < 0) is
  kept and reported, never dropped. The response is NOT shifted to its peak:
  processing latency stays visible as the peak time.
* ``deconvolve``: from a transfer estimate (aperiodic or periodic) with its
  stimulus and response spectra:
      H_reg[k] = Y[k] conj(X[k]) / (|X[k]|^2 + beta max|X|^2),   h = IDFT(H_reg).
  Tikhonov (zeroth-order) regularisation after Kirkeby & Nelson (JAES 1999).
  beta = 0 is allowed only when every bin passes the validity masks. The
  regularisation bias max |beta max|X|^2 / (|X|^2 + beta max|X|^2)| over the
  valid bins is reported, so a regularised IR is never presented as unbiased.
  Aperiodic estimates use N >= len(x) + len(y), so the circular buffer splits
  into causal time t in [0, len(y)) and negative time t in [-len(x), 0):
  nothing from the causal response wraps into negative time. Under an
  exponential sweep, harmonic-distortion responses of a nonlinear device
  appear at negative time (Farina 2000). The acausal-energy ratio (energy at
  t < -guard over the total) is the diagnostic. The guard excludes the
  pre-ringing of the band-limiting regularisation kernel near t = 0.
  Periodic estimates give a circular (period-length) IR; the energy in its
  last tail_fraction is the time-aliasing indicator (a response longer than
  the period wraps onto its start).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import transfer
from dsp_lab.analysis.validation import as_mono_float64
from dsp_lab.errors import MeasurementError

METHOD_ID = "impulse.response"
METHOD_REVISION = 1


@dataclass
class ImpulseResponse:
    method: str
    sample_rate: float
    raw: np.ndarray             # direct: y/A over the capture; deconvolution: full circular buffer
    raw_t0_index: int           # index in ``raw`` of time t = 0 (stimulus time origin)
    causal: np.ndarray          # t = 0, 1, ...
    acausal: np.ndarray         # t = -len(acausal) .. -1 (pre-stimulus / negative time); empty if circular
    circular: bool              # periodic IR: time is modulo the period
    settings: dict[str, Any]
    diagnostics: dict[str, Any] = field(default_factory=dict)

    def summary(self) -> dict[str, Any]:
        return {"method": self.method, "sample_rate": self.sample_rate, "raw_samples": int(self.raw.size),
                "raw_t0_index": self.raw_t0_index, "causal_samples": int(self.causal.size),
                "acausal_samples": int(self.acausal.size), "circular": self.circular,
                "settings": self.settings, "diagnostics": self.diagnostics,
                "method_id": {"id": METHOD_ID, "revision": METHOD_REVISION}}


def _energy(v: np.ndarray) -> float:
    return float(np.dot(v, v))


def _peak(causal: np.ndarray, fs: float) -> dict[str, Any]:
    i = int(np.argmax(np.abs(causal)))
    return {"peak_time_samples": i, "peak_time_s": i / fs, "peak_value": float(causal[i])}


def _tail_level_db(causal: np.ndarray, frac: float) -> float:
    nt = max(1, int(round(frac * causal.size)))
    tail = causal[-nt:]
    rms = math.sqrt(float(np.mean(tail * tail)))
    peak = float(np.max(np.abs(causal)))
    if rms == 0.0 or peak == 0.0:
        return -math.inf
    return 20.0 * math.log10(rms / peak)


def direct_impulse(x: Any, y: Any, fs: float, *, capture_fs: float | None = None, noise: Any = None,
                   tail_fraction: float | None = None, capture_tail_max_db: float | None = None,
                   tail_above_noise_max_db: float | None = None, strict: bool = True) -> ImpulseResponse:
    fs = transfer.check_rates(fs, capture_fs)
    x = as_mono_float64(x, name="stimulus", min_length=1)
    y = as_mono_float64(y, name="capture", min_length=1)
    nzs = np.nonzero(x)[0]
    if nzs.size != 1:
        raise MeasurementError(errors.BAD_ARGUMENT,
                               f"direct impulse capture needs a single non-zero stimulus sample, found {nzs.size}")
    if y.size < x.size:
        raise MeasurementError(errors.LENGTH_MISMATCH, "capture shorter than the stimulus",
                               actual=y.size, expected=x.size)
    n0 = int(nzs[0])
    amp = float(x[n0])
    nz = None if noise is None else as_mono_float64(noise, name="noise capture", min_length=1)
    settings: dict[str, Any] = {"stimulus_index": n0, "stimulus_amplitude": amp}
    tail = transfer.tail_diagnostic(y, settings, nz, tail_fraction, capture_tail_max_db, tail_above_noise_max_db)
    if tail["truncated"] and strict:
        raise MeasurementError(errors.CAPTURE_TRUNCATED, "the capture ends before the impulse response has "
                               "decayed (" + tail["rule"] + ")")
    raw = y / amp
    causal = raw[n0:].copy()
    pre = raw[:n0].copy()
    total = _energy(raw)
    diag = {"tail": tail, **_peak(causal, fs),
            "pre_stimulus_energy_ratio": (_energy(pre) / total) if total > 0 else None,
            "ir_tail_db_re_peak": _tail_level_db(causal, settings["tail_fraction"])}
    if nz is not None:
        n_rms = math.sqrt(float(np.mean(nz * nz))) / abs(amp)
        diag["noise_floor_db_re_peak"] = (20.0 * math.log10(n_rms / abs(diag["peak_value"]))
                                          if n_rms > 0 and diag["peak_value"] != 0 else -math.inf)
    return ImpulseResponse("direct-impulse", fs, raw, n0, causal, pre, False, settings, diag)


def deconvolve(est: transfer.TransferEstimate, *, beta: float | None = None,
               acausal_guard_ms: float | None = None, tail_fraction: float | None = None) -> ImpulseResponse:
    if est.stimulus_spectrum is None or est.response_spectrum is None:
        raise MeasurementError(errors.NOT_APPLICABLE, f"estimator {est.estimator!r} carries no stimulus/response "
                               "spectra; deconvolution needs an aperiodic or periodic estimate")
    settings: dict[str, Any] = {}
    b = transfer._threshold(beta, "regularization_beta", settings, transfer._method)
    frac = transfer._threshold(tail_fraction, "tail_fraction", settings, transfer._method)
    if b < 0.0:
        raise MeasurementError(errors.BAD_THRESHOLD, f"regularization_beta {b} must be >= 0")
    X = est.stimulus_spectrum
    Y = est.response_spectrum
    p = np.abs(X) ** 2
    pmax = float(np.max(p))
    if b == 0.0 and not np.all(est.magnitude_valid):
        # Not merely |X| == 0: a masked bin may hold rounding-level stimulus energy (~1e-14 of
        # the maximum), and dividing by it would turn rounding noise into the IR (finding F1).
        raise MeasurementError(errors.INSUFFICIENT_EXCITATION,
                               "unregularised deconvolution (beta = 0) needs every bin validly excited; "
                               f"{int(np.count_nonzero(~est.magnitude_valid))} bins are masked; use beta > 0")
    denom = p + b * pmax
    Hreg = Y * np.conj(X) / denom
    valid = est.magnitude_valid
    bias = (b * pmax) / denom
    N = est.n_fft
    h = np.fft.irfft(Hreg, N)
    diag: dict[str, Any] = {"regularization_bias_max_valid": float(np.max(bias[valid])) if np.any(valid) else None}
    if est.estimator == "periodic":
        causal = h.copy()
        nt = max(1, int(round(frac * N)))
        tot = _energy(h)
        diag.update(_peak(causal, est.sample_rate))
        diag["time_aliasing_tail_energy_ratio"] = (_energy(h[-nt:]) / tot) if tot > 0 else None
        diag["note"] = "circular IR of one period; time origin modulo the period"
        return ImpulseResponse("periodic-deconvolution", est.sample_rate, h, 0, causal, np.zeros(0), True,
                               settings, diag)
    nx = int(est.diagnostics.get("stimulus_samples", 0))
    ny = int(est.diagnostics.get("capture_samples", 0))
    if nx <= 0 or ny <= 0 or nx + ny > N:
        raise MeasurementError(errors.NOT_APPLICABLE, "aperiodic estimate lacks stimulus/capture lengths")
    guard_ms = transfer._threshold(acausal_guard_ms, "acausal_guard_ms", settings, transfer._method)
    guard = int(round(guard_ms * 1e-3 * est.sample_rate))
    causal = h[:ny].copy()
    acausal = h[N - nx:].copy()
    tot = _energy(h)
    far = acausal[: max(0, nx - guard)]
    diag.update(_peak(causal, est.sample_rate))
    diag.update({
        "acausal_energy_ratio": (_energy(acausal) / tot) if tot > 0 else None,
        "acausal_energy_ratio_beyond_guard": (_energy(far) / tot) if tot > 0 else None,
        "acausal_guard_samples": guard,
        "unused_buffer_energy_ratio": (_energy(h[ny:N - nx]) / tot) if tot > 0 and N - nx > ny else 0.0,
        "ir_tail_db_re_peak": _tail_level_db(causal, frac),
    })
    return ImpulseResponse("deconvolution", est.sample_rate, h, 0, causal, acausal, False, settings, diag)
