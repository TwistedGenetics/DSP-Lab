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

Revision 2 (LAB-M2-008, LAB-M2-001): reconstruction policy for bins that fail
the validity masks. Regularisation bounds inverse amplification but does not
make low-SNR, low-coherence or non-stationary data reliable. Therefore:
* ``raw``: the regularised reconstruction over ALL bins (unchanged; kept).
* ``validated``: the reconstruction from the magnitude-valid bins only,
  h_v = IDFT(H_reg M). It equals the true response convolved (circularly) with
  the masking kernel k = IDFT(M); the kernel's peak sidelobe level, reported,
  is the masking-induced ringing relative to each response component.
* ``invalid_bin_contribution`` c = IDFT(H_reg (1 - M)) = raw - validated; its
  maximum magnitude is the **trust floor** of the raw IR: a raw feature not
  above it cannot be told from invalid-bin content (for example a weak "echo"
  produced by interference in masked bins). Its energy ratio is reported too.
* The reported peak (time, value) is that of the validated reconstruction, so
  masked-bin content can never become the reported arrival; the raw peak is
  reported beside it with ``raw_peak_above_trust_floor``.
* With a noise reference, ``valid_bin_noise_bound_rel`` = 10^(-min_snr_db/20)
  bounds (statistically) the noise left in each valid bin relative to |H|.
* Revision 3 (LAB-M2-013, M2.1 part): a response with no non-zero sample has
  an explicitly absent peak (``peak_present: false``, no time or value)
  instead of an apparent arrival at t = 0; raw and validated peaks are
  reported separately.
* Peak times carry ``peak_time_absolute``: True for direct impulses and
  aperiodic deconvolution (absolute capture window), False for periodic
  deconvolution, where time is known only modulo the period.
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
METHOD_REVISION = 3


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
    validated: np.ndarray | None = None          # reconstruction from valid bins only (deconvolution)
    invalid_contribution: np.ndarray | None = None  # raw - validated (content from masked bins)

    def region(self, buf: np.ndarray, kind: str) -> np.ndarray:
        """Causal or acausal part of a deconvolution buffer of the same length as ``raw``,
        split exactly as ``raw`` was (``kind`` is "causal" or "acausal")."""
        if kind not in ("causal", "acausal"):
            raise ValueError(kind)
        if self.method == "direct-impulse":
            raise ValueError("region() applies to deconvolution buffers only")
        if self.circular:
            return buf.copy() if kind == "causal" else np.zeros(0)
        if kind == "causal":
            return buf[:self.causal.size].copy()
        n_ac = self.acausal.size
        return buf[buf.size - n_ac:].copy() if n_ac else np.zeros(0)

    def summary(self) -> dict[str, Any]:
        return {"method": self.method, "sample_rate": self.sample_rate, "raw_samples": int(self.raw.size),
                "raw_t0_index": self.raw_t0_index, "causal_samples": int(self.causal.size),
                "acausal_samples": int(self.acausal.size), "circular": self.circular,
                "settings": self.settings, "diagnostics": self.diagnostics,
                "method_id": {"id": METHOD_ID, "revision": METHOD_REVISION}}


def _energy(v: np.ndarray) -> float:
    return float(np.dot(v, v))


def _peak(causal: np.ndarray, fs: float) -> dict[str, Any]:
    """Largest-magnitude sample of a response, or an explicitly absent peak (LAB-M2-013): a response with no
    non-zero finite sample has no arrival, and argmax of zeros must not report one at t = 0."""
    a = np.abs(np.asarray(causal, dtype=np.float64))
    if a.size == 0 or not np.any(np.isfinite(a) & (a > 0.0)):
        return {"peak_present": False, "peak_time_samples": None, "peak_time_s": None, "peak_value": None,
                "peak_note": "no non-zero sample: the peak is absent (no arrival measured), not an arrival at t = 0"}
    i = int(np.nanargmax(np.where(np.isfinite(a), a, -1.0)))
    return {"peak_present": True, "peak_time_samples": i, "peak_time_s": i / fs, "peak_value": float(causal[i])}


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
    diag = {"tail": tail, **_peak(causal, fs), "peak_time_absolute": True,
            "reconstruction_policy": "direct capture: no spectral reconstruction, no masks",
            "pre_stimulus_energy_ratio": (_energy(pre) / total) if total > 0 else None,
            "ir_tail_db_re_peak": _tail_level_db(causal, settings["tail_fraction"])}
    if nz is not None:
        n_rms = math.sqrt(float(np.mean(nz * nz))) / abs(amp)
        pv = diag["peak_value"]
        diag["noise_floor_db_re_peak"] = (None if not diag["peak_present"] else
                                          20.0 * math.log10(n_rms / abs(pv)) if n_rms > 0 else -math.inf)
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
    # Reconstruction policy (LAB-M2-008): raw = all bins; validated = valid bins only; difference = masked content.
    Mv = valid.astype(np.float64)
    hv = np.fft.irfft(Hreg * Mv, N)
    c = h - hv
    tot_raw = _energy(h)
    kernel = np.fft.irfft(Mv, N)
    diag: dict[str, Any] = {
        "regularization_bias_max_valid": float(np.max(bias[valid])) if np.any(valid) else None,
        "reconstruction_policy": ("raw = regularised reconstruction over all bins (kept); validated = reconstruction "
                                  "from magnitude-valid bins only; raw features not above the trust floor "
                                  "(max |raw - validated|; with a noise reference also the raw noise-IR floor + min_snr_db) cannot be "
                                  "distinguished from masked-bin content or noise; the reported peak is the validated "
                                  "reconstruction's, compared with its own noise-IR floor"),
        "masked_bins": int(np.count_nonzero(~valid)),
        "invalid_bin_energy_ratio": (_energy(c) / tot_raw) if tot_raw > 0 else None,
        "invalid_bin_contribution_max_abs": float(np.max(np.abs(c))),
        "invalid_bin_contribution_peak_index": int(np.argmax(np.abs(c))),
        "masking_kernel_peak_sidelobe_db": _kernel_sidelobe_db(kernel),
        "peak_source": "validated reconstruction (identical to raw when no bin is masked)",
    }
    if est.noise_spectrum is not None and "min_snr_db" in est.settings:
        # Noise contamination (LAB-M2-008): the noise-only capture passed through the same reconstruction gives the
        # IR noise floor of the raw and of the validated reconstruction. A time-domain feature is trusted only when
        # it exceeds the floor by min_snr_db (the per-bin SNR criterion, applied in the time domain). Statistical:
        # the reference is another realisation of the noise unless the noise is deterministic.
        margin_db = float(est.settings["min_snr_db"])
        Nr = est.noise_spectrum * np.conj(X) / denom
        diag["valid_bin_noise_bound_rel"] = 10.0 ** (-margin_db / 20.0)
        diag["noise_ir_max_abs_raw"] = float(np.max(np.abs(np.fft.irfft(Nr, N))))
        diag["noise_ir_max_abs_validated"] = float(np.max(np.abs(np.fft.irfft(Nr * Mv, N))))
        diag["noise_trust_margin_db"] = margin_db
    if est.estimator == "periodic":
        causal = h.copy()
        nt = max(1, int(round(frac * N)))
        tot = _energy(h)
        diag.update(_peak_with_trust(hv, causal, diag, est.sample_rate))
        diag["peak_time_absolute"] = False
        diag["peak_time_modulus_samples"] = int(N)
        diag["time_aliasing_tail_energy_ratio"] = (_energy(h[-nt:]) / tot) if tot > 0 else None
        diag["note"] = ("circular IR of one period: time is known only modulo the period; an absolute delay needs an "
                        "aperiodic capture")
        return ImpulseResponse("periodic-deconvolution", est.sample_rate, h, 0, causal, np.zeros(0), True,
                               settings, diag, validated=hv, invalid_contribution=c)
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
    diag.update(_peak_with_trust(hv[:ny], causal, diag, est.sample_rate))
    diag["peak_time_absolute"] = True
    diag.update({
        "acausal_energy_ratio": (_energy(acausal) / tot) if tot > 0 else None,
        "acausal_energy_ratio_beyond_guard": (_energy(far) / tot) if tot > 0 else None,
        "acausal_guard_samples": guard,
        "unused_buffer_energy_ratio": (_energy(h[ny:N - nx]) / tot) if tot > 0 and N - nx > ny else 0.0,
        "ir_tail_db_re_peak": _tail_level_db(causal, frac),
    })
    return ImpulseResponse("deconvolution", est.sample_rate, h, 0, causal, acausal, False, settings, diag,
                           validated=hv, invalid_contribution=c)


def _peak_with_trust(validated_causal: np.ndarray, raw_causal: np.ndarray, diag: dict[str, Any],
                     fs: float) -> dict[str, Any]:
    """Peak of the validated reconstruction (LAB-M2-008: masked-bin content can never set the reported peak),
    plus the raw peak and whether each rises above its trust floor:
    raw: above max |raw - validated| and (with a noise reference) above the raw noise floor + margin;
    validated: (with a noise reference) above the validated noise floor + margin."""
    out = _peak(validated_causal, fs)
    rp = _peak(raw_causal, fs)
    m = 10.0 ** (float(diag.get("noise_trust_margin_db", 0.0)) / 20.0)
    raw_floor = float(diag.get("invalid_bin_contribution_max_abs", 0.0))
    if "noise_ir_max_abs_raw" in diag:
        raw_floor = max(raw_floor, m * diag["noise_ir_max_abs_raw"])
    out.update({"raw_peak_present": rp["peak_present"], "raw_peak_time_samples": rp["peak_time_samples"],
                "raw_peak_value": rp["peak_value"], "raw_trust_floor": raw_floor,
                "raw_peak_above_trust_floor": bool(rp["peak_present"] and abs(rp["peak_value"]) > raw_floor)})
    if "noise_ir_max_abs_validated" in diag:
        vf = m * diag["noise_ir_max_abs_validated"]
        out.update({"validated_trust_floor": vf,
                    "peak_above_trust_floor": bool(out["peak_present"] and abs(out["peak_value"]) > vf)})
    return out


def _kernel_sidelobe_db(k: np.ndarray) -> float | None:
    """Peak sidelobe of the (zero-phase) masking kernel relative to its peak at t = 0:
    the main lobe extends from t = 0 while |k| does not increase (both directions,
    circularly). None when no bin is masked (k is a unit impulse, no masking
    ringing) or when no bin is valid (k = 0)."""
    a = np.abs(k)
    if a[0] <= 0.0:
        return None
    n = a.size
    i = 1
    while i < n // 2 and a[i] <= a[i - 1]:
        i += 1
    j = n - 1
    while j > n // 2 and a[j] <= a[(j + 1) % n]:
        j -= 1
    side = a[i:j + 1] if j >= i else np.zeros(0)
    m = float(np.max(side)) if side.size else 0.0
    return 20.0 * math.log10(m / a[0]) if m > 0.0 else None
