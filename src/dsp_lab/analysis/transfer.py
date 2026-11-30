"""Transfer-function estimation: frequency, magnitude and phase response and
group delay (DSP-001, DSP-002, DSP-004), with explicit validity masks.

Method (revision 1); full derivations in docs/MEASUREMENT_MATHEMATICS.md, "M2.1".

Estimators
* ``estimate_aperiodic``: deterministic stimulus x and complete capture y
  (the response has decayed inside the capture). DFT length N >= len(x) +
  len(y), rounded up to a power of two, so linear convolution never wraps:
  Y[k] = H(e^{jw_k}) X[k] exactly for an LTI device. H[k] = Y[k] / X[k] ONLY on
  bins that pass the masks below; other bins are NaN with a reason code.
* ``estimate_periodic``: periodic stimulus (one period x_P, P samples) and a
  capture of W warm-up periods followed by M >= 2 analysed periods. The
  analysed periods are averaged synchronously and H[k] = mean_p Y_p[k] / X_P[k]
  (P-point DFTs). Exact in steady state for any LTI device whose response
  decays within the warm-up (infinite responses and ideal fractional delays
  included). The period-to-period deviation is a non-stationarity diagnostic
  (time variance, clock offset, unsettled response, noise).
* ``estimate_cross_spectral``: Welch-averaged spectra (periodic Hann window,
  stated overlap): H1 = Gxy/Gxx (unbiased for output noise only),
  H2 = Gyy/Gyx (unbiased for input-measurement noise only), coherence
  |Gxy|^2/(Gxx Gyy). Coherence is a validity indicator, NOT a proof of
  linearity (a nonlinear device driven deterministically can show
  coherence 1).

Masks (reason codes in ``REASONS``): not excited (|X|^2 below
excitation_threshold_db re max), low SNR (noise-only capture supplied), low
coherence, non-stationary (periodic), response null (|H| below
response_null_db re max|H|: magnitude kept, phase and group delay masked).

Phase: wrapped in (-pi, pi]; unwrapped ONLY within contiguous runs of
phase-valid bins, never across an invalid bin (the jump inside an unmeasured
region is unknown, e.g. pi at a unit-circle zero). A run is also split where
the principal-value step between adjacent bins exceeds max_phase_step_rad
(default pi/2): such a step means the phase is not resolved at this
frequency resolution (a zero on or very near the unit circle between the
bins, or a group delay beyond N/4 samples), so the direction of the jump is
unknown and connecting across it would be a guess. Each run starts at its
wrapped value; run boundaries are reported.

Group delay tau = -dphi/dw in samples and seconds (tau_s = tau / Fs):
* "phase-difference": central difference of the phase,
  tau[k] = -angle(H[k+1] conj(H[k-1])) / (2 dw), dw = 2 pi / N, only where
  bins k-1, k, k+1 are phase-valid and both single steps are resolved
  (|step| <= max_phase_step_rad); segment edges are not extrapolated.
  Discretisation error (dw^2/6) phi'''(w) + O(dw^4).
* "ir-ramp" (J. O. Smith, Introduction to Digital Filters, "Numerical
  Computation of Group Delay"): tau = Re{DFT(n h[n]) / DFT(h[n])} with the
  signed circular time index n. Exact for a finite response inside the
  buffer; requires every bin to be valid, otherwise NOT_APPLICABLE.

Thresholds and method parameters come from the active measurement
configuration (measurement_validity.transfer, method_defaults.transfer;
configuration 2.0.0 or later); explicit arguments override them and every
value used is recorded in ``settings``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from dsp_lab import config, errors
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "transfer.h-estimate"
METHOD_REVISION = 1

# Per-bin reason codes (uint8). 0 = valid for magnitude AND phase.
VALID = 0
NOT_EXCITED = 1
LOW_SNR = 2
LOW_COHERENCE = 3
NON_STATIONARY = 4
RESPONSE_NULL = 5  # magnitude valid, phase / group delay not
REASONS = {VALID: "valid", NOT_EXCITED: "not_excited", LOW_SNR: "low_snr", LOW_COHERENCE: "low_coherence",
           NON_STATIONARY: "non_stationary", RESPONSE_NULL: "response_null"}


def _validity(key: str) -> Any:
    return config.active().validity("transfer", key)


def _method(key: str) -> Any:
    return config.active().method("transfer", key)


def next_pow2(n: int) -> int:
    return 1 << max(0, int(n - 1).bit_length())


@dataclass
class TransferEstimate:
    estimator: str
    sample_rate: float
    n_fft: int                      # DFT length (aperiodic: zero-padded length; periodic: P; Welch: segment)
    H: np.ndarray                   # complex, NaN where not computed
    reasons: np.ndarray             # uint8 per bin (REASONS)
    excitation_db: np.ndarray       # 10 log10(|X|^2 / max |X|^2)
    settings: dict[str, Any]
    diagnostics: dict[str, Any] = field(default_factory=dict)
    coherence: np.ndarray | None = None
    H_alternative: np.ndarray | None = None   # H2 when estimator == "h1"
    applicability: str = "not_evaluated"      # set by dsp_lab.analysis.linearity
    stimulus_spectrum: np.ndarray | None = None  # X (aperiodic / periodic), for deconvolution
    response_spectrum: np.ndarray | None = None  # Y (or mean Y)

    # ---------------------------------------------------------------- views
    @property
    def bins(self) -> int:
        return self.H.size

    @property
    def omega(self) -> np.ndarray:
        return 2.0 * math.pi * np.arange(self.bins, dtype=np.float64) / float(self.n_fft)

    @property
    def frequencies_hz(self) -> np.ndarray:
        return np.arange(self.bins, dtype=np.float64) * self.sample_rate / float(self.n_fft)

    @property
    def magnitude_valid(self) -> np.ndarray:
        return (self.reasons == VALID) | (self.reasons == RESPONSE_NULL)

    @property
    def phase_valid(self) -> np.ndarray:
        return self.reasons == VALID

    def magnitude_db(self) -> np.ndarray:
        out = np.full(self.bins, np.nan)
        m = self.magnitude_valid
        with np.errstate(divide="ignore"):
            out[m] = 20.0 * np.log10(np.abs(self.H[m]))
        return out

    def phase_wrapped_rad(self) -> np.ndarray:
        out = np.full(self.bins, np.nan)
        m = self.phase_valid
        out[m] = np.angle(self.H[m])
        return out

    @property
    def max_phase_step_rad(self) -> float:
        return float(self.settings["max_phase_step_rad"])

    def phase_unwrapped_rad(self) -> tuple[np.ndarray, list[tuple[int, int]]]:
        return unwrap_segments(self.H, self.phase_valid, self.max_phase_step_rad)

    def group_delay(self, method: str | None = None) -> "GroupDelay":
        method = method or _method("group_delay_method")
        if method == "phase-difference":
            tau = group_delay_phase_difference(self.H, self.phase_valid, self.n_fft, self.max_phase_step_rad)
        elif method == "ir-ramp":
            tau = group_delay_ir_ramp(self.H, self.reasons, self.n_fft)
        else:
            raise MeasurementError(errors.BAD_ARGUMENT, f"unknown group-delay method {method!r}")
        return GroupDelay(method, tau, tau / self.sample_rate, self.sample_rate)

    def valid_ranges_hz(self) -> list[tuple[float, float]]:
        f = self.frequencies_hz
        return [(float(f[a]), float(f[b - 1])) for a, b in segments(self.magnitude_valid)]

    def summary(self) -> dict[str, Any]:
        counts = {name: int(np.count_nonzero(self.reasons == code)) for code, name in REASONS.items()}
        return {
            "estimator": self.estimator,
            "sample_rate": self.sample_rate,
            "n_fft": self.n_fft,
            "bins": self.bins,
            "bin_width_hz": self.sample_rate / self.n_fft,
            "bin_reasons": counts,
            "magnitude_valid_bins": int(np.count_nonzero(self.magnitude_valid)),
            "phase_valid_bins": int(np.count_nonzero(self.phase_valid)),
            "valid_ranges_hz": self.valid_ranges_hz()[:50],
            "phase_segments": len(self.phase_unwrapped_rad()[1]),
            "applicability": self.applicability,
            "settings": self.settings,
            "diagnostics": self.diagnostics,
            "method": {"id": METHOD_ID, "revision": METHOD_REVISION},
        }


@dataclass
class GroupDelay:
    method: str
    samples: np.ndarray   # NaN where not evaluated
    seconds: np.ndarray
    sample_rate: float


# ------------------------------------------------------------------ helpers

def segments(mask: np.ndarray) -> list[tuple[int, int]]:
    """Contiguous runs [start, stop) of True in a boolean mask."""
    m = np.asarray(mask, dtype=bool)
    if m.size == 0:
        return []
    d = np.diff(np.concatenate([[0], m.astype(np.int8), [0]]))
    starts = np.nonzero(d == 1)[0]
    stops = np.nonzero(d == -1)[0]
    return list(zip(starts.tolist(), stops.tolist()))


def phase_steps(H: np.ndarray) -> np.ndarray:
    """Principal-value phase step from bin k to k+1 (length bins - 1)."""
    return np.angle(H[1:] * np.conj(H[:-1]))


def unwrap_segments(H: np.ndarray, valid: np.ndarray, max_step: float = math.pi / 2
                    ) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Unwrapped phase inside each contiguous valid run; NaN elsewhere. Each
    step adds the principal value of angle(H[k+1] conj(H[k])); runs are split
    at unresolved steps (|step| > max_step)."""
    out = np.full(H.size, np.nan)
    v = np.asarray(valid, dtype=bool)
    runs = []
    for a, b in segments(v):
        st = np.abs(np.nan_to_num(phase_steps(H[a:b]), nan=np.inf))
        cuts = [a] + [a + 1 + i for i in np.nonzero(st > max_step)[0].tolist()] + [b]
        runs += [(c0, c1) for c0, c1 in zip(cuts[:-1], cuts[1:]) if c1 > c0]
    for a, b in runs:
        seg = H[a:b]
        steps = np.angle(seg[1:] * np.conj(seg[:-1]))
        out[a] = np.angle(seg[0])
        if b - a > 1:
            out[a + 1:b] = out[a] + np.cumsum(steps)
    return out, runs


def group_delay_phase_difference(H: np.ndarray, valid: np.ndarray, n_fft: int,
                                 max_step: float = math.pi / 2) -> np.ndarray:
    tau = np.full(H.size, np.nan)
    v = np.asarray(valid, dtype=bool)
    if H.size < 3:
        return tau
    with np.errstate(invalid="ignore"):
        res = np.abs(np.nan_to_num(phase_steps(H), nan=np.inf)) <= max_step   # step k -> k+1 resolved
    inner = v[1:-1] & v[:-2] & v[2:] & res[:-1] & res[1:]
    k = np.nonzero(inner)[0] + 1
    dw = 2.0 * math.pi / float(n_fft)
    tau[k] = -np.angle(H[k + 1] * np.conj(H[k - 1])) / (2.0 * dw)
    return tau


def group_delay_ir_ramp(H: np.ndarray, reasons: np.ndarray, n_fft: int) -> np.ndarray:
    """Smith's method on the one-sided spectrum of a real response. Needs every
    bin valid (the circular IR is otherwise unknown)."""
    if np.any((reasons != VALID) & (reasons != RESPONSE_NULL)):
        raise MeasurementError(errors.NOT_APPLICABLE,
                               "ir-ramp group delay needs a fully excited, fully valid spectrum; "
                               "use the phase-difference method")
    h = np.fft.irfft(H, n_fft)
    n = np.arange(n_fft, dtype=np.float64)
    n[n_fft // 2:] -= n_fft  # signed circular time index
    G = np.fft.rfft(n * h, n_fft)
    tau = np.full(H.size, np.nan)
    ok = reasons == VALID
    with np.errstate(divide="ignore", invalid="ignore"):
        tau[ok] = np.real(G[ok] / H[ok])
    return tau


def _threshold(value: Any, key: str, settings: dict[str, Any], getter=_validity) -> float:
    v = getter(key) if value is None else value
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise MeasurementError(errors.BAD_THRESHOLD, f"{key} = {v!r} is not a number") from None
    if not math.isfinite(f):
        raise MeasurementError(errors.BAD_THRESHOLD, f"{key} = {v!r} is not finite")
    settings[key] = f
    return f


def _step_setting(settings: dict[str, Any]) -> None:
    v = _threshold(None, "max_phase_step_rad", settings)
    if not 0.0 < v < math.pi:
        raise MeasurementError(errors.BAD_THRESHOLD, f"max_phase_step_rad {v} must be in (0, pi)")


def _excitation(X: np.ndarray, thr_db: float) -> tuple[np.ndarray, np.ndarray]:
    p = np.abs(X) ** 2
    pmax = float(np.max(p))
    if not pmax > 0.0:
        raise MeasurementError(errors.INSUFFICIENT_EXCITATION, "stimulus has no energy")
    with np.errstate(divide="ignore"):
        exc_db = 10.0 * np.log10(p / pmax)
    return exc_db, exc_db >= thr_db


def _response_null(H: np.ndarray, reasons: np.ndarray, null_db: float) -> None:
    ok = reasons == VALID
    if not np.any(ok):
        return
    mag = np.abs(H[ok])
    ref = float(np.max(mag))
    if not ref > 0.0:
        reasons[ok] = RESPONSE_NULL
        return
    lim = ref * 10.0 ** (null_db / 20.0)
    idx = np.nonzero(ok)[0]
    reasons[idx[mag < lim]] = RESPONSE_NULL


def _require_valid_bins(reasons: np.ndarray, min_bins: int) -> None:
    n = int(np.count_nonzero((reasons == VALID) | (reasons == RESPONSE_NULL)))
    if n < min_bins:
        raise MeasurementError(errors.INSUFFICIENT_EXCITATION,
                               f"only {n} valid frequency bins (minimum {min_bins}); the stimulus does not "
                               "excite the device adequately", valid_bins=n, minimum=min_bins)


def check_rates(fs: Any, capture_fs: Any | None) -> float:
    fs = require_sample_rate(fs)
    if capture_fs is not None:
        cfs = require_sample_rate(capture_fs)
        if cfs != fs:
            raise MeasurementError(errors.RATE_MISMATCH,
                                   f"capture sample rate {cfs:g} Hz differs from the stimulus rate {fs:g} Hz; "
                                   "the analyzer does not resample", actual=cfs, expected=fs)
    return fs


def tail_diagnostic(y: np.ndarray, settings: dict[str, Any], noise: np.ndarray | None,
                    tail_fraction: float | None, tail_max_db: float | None,
                    tail_above_noise_max_db: float | None) -> dict[str, Any]:
    """Truncation check: RMS of the last ``tail_fraction`` of the capture,
    relative to the capture peak (no noise reference) or to the RMS of a
    noise-only capture."""
    frac = _threshold(tail_fraction, "tail_fraction", settings, _method)
    if not 0.0 < frac < 1.0:
        raise MeasurementError(errors.BAD_THRESHOLD, f"tail_fraction {frac} must be in (0, 1)")
    nt = max(1, int(round(frac * y.size)))
    tail = y[-nt:]
    tail_rms = math.sqrt(float(np.mean(tail * tail)))
    peak = float(np.max(np.abs(y)))
    out: dict[str, Any] = {"tail_samples": nt}
    with np.errstate(divide="ignore"):
        out["tail_rms_db_re_peak"] = 20.0 * math.log10(tail_rms / peak) if tail_rms > 0 and peak > 0 else -math.inf
    if noise is not None:
        lim = _threshold(tail_above_noise_max_db, "tail_above_noise_max_db", settings)
        n_rms = math.sqrt(float(np.mean(noise * noise)))
        if not n_rms > 0.0:
            raise MeasurementError(errors.BAD_ARGUMENT, "noise-only capture is silent; cannot use it as a reference")
        out["noise_rms_db_re_peak"] = 20.0 * math.log10(n_rms / peak) if peak > 0 else -math.inf
        out["tail_re_noise_db"] = 20.0 * math.log10(tail_rms / n_rms) if tail_rms > 0 else -math.inf
        out["truncated"] = bool(out["tail_re_noise_db"] > lim)
        out["rule"] = f"tail RMS <= noise RMS + {lim} dB"
    else:
        lim = _threshold(tail_max_db, "capture_tail_max_db", settings)
        out["truncated"] = bool(out["tail_rms_db_re_peak"] > lim)
        out["rule"] = f"tail RMS <= {lim} dB re capture peak (no noise reference supplied)"
    return out


# ------------------------------------------------------------------ estimators

def estimate_aperiodic(x: Any, y: Any, fs: float, *, capture_fs: float | None = None, noise: Any = None,
                       n_fft: int | None = None, excitation_threshold_db: float | None = None,
                       response_null_db: float | None = None, min_snr_db: float | None = None,
                       min_valid_bins: int | None = None, tail_fraction: float | None = None,
                       capture_tail_max_db: float | None = None, tail_above_noise_max_db: float | None = None,
                       strict: bool = True) -> TransferEstimate:
    fs = check_rates(fs, capture_fs)
    x = as_mono_float64(x, name="stimulus", min_length=2)
    y = as_mono_float64(y, name="capture", min_length=2)
    if y.size < x.size:
        raise MeasurementError(errors.LENGTH_MISMATCH,
                               f"capture ({y.size}) is shorter than the stimulus ({x.size}); the response "
                               "cannot be complete", actual=y.size, expected=x.size)
    nz = None
    if noise is not None:
        nz = as_mono_float64(noise, name="noise capture", min_length=2)
        if nz.size != y.size:
            raise MeasurementError(errors.LENGTH_MISMATCH, "noise capture length must equal the capture length",
                                   actual=nz.size, expected=y.size)
    settings: dict[str, Any] = {}
    thr = _threshold(excitation_threshold_db, "excitation_threshold_db", settings)
    null_db = _threshold(response_null_db, "response_null_db", settings)
    minb = int(_threshold(min_valid_bins, "min_valid_bins", settings))
    _step_setting(settings)
    need = x.size + y.size
    N = next_pow2(need) if n_fft is None else int(n_fft)
    if N < need:
        raise MeasurementError(errors.BAD_ARGUMENT,
                               f"n_fft {N} < len(stimulus) + len(capture) = {need}: circular wrap would corrupt "
                               "the estimate")
    settings["n_fft"] = N
    diag: dict[str, Any] = {"stimulus_samples": int(x.size), "capture_samples": int(y.size),
                            "tail": tail_diagnostic(y, settings, nz, tail_fraction, capture_tail_max_db,
                                                    tail_above_noise_max_db)}
    if diag["tail"]["truncated"] and strict:
        raise MeasurementError(errors.CAPTURE_TRUNCATED,
                               "the capture ends before the response has decayed (" + diag["tail"]["rule"] + "; "
                               f"tail {diag['tail'].get('tail_rms_db_re_peak', float('nan')):.1f} dB re peak)",
                               **{k: v for k, v in diag["tail"].items() if isinstance(v, (int, float, bool))})
    X = np.fft.rfft(x, N)
    Y = np.fft.rfft(y, N)
    exc_db, excited = _excitation(X, thr)
    reasons = np.where(excited, VALID, NOT_EXCITED).astype(np.uint8)
    if nz is not None:
        snr_min = _threshold(min_snr_db, "min_snr_db", settings)
        Nn = np.fft.rfft(nz, N)
        with np.errstate(divide="ignore", invalid="ignore"):
            snr = 10.0 * np.log10(np.abs(Y) ** 2 / np.abs(Nn) ** 2)
        reasons[(reasons == VALID) & ~(snr >= snr_min)] = LOW_SNR
        diag["snr_db_median_valid"] = float(np.median(snr[reasons == VALID])) if np.any(reasons == VALID) else None
    H = np.full(X.size, np.nan + 1j * np.nan)
    ok = reasons == VALID
    H[ok] = Y[ok] / X[ok]
    _response_null(H, reasons, null_db)
    _require_valid_bins(reasons, minb)
    return TransferEstimate("aperiodic-division", fs, N, H, reasons, exc_db, settings, diag,
                            stimulus_spectrum=X, response_spectrum=Y)


def estimate_periodic(x_period: Any, y: Any, fs: float, *, capture_fs: float | None = None,
                      warmup_periods: int | None = None, excitation_threshold_db: float | None = None,
                      response_null_db: float | None = None, min_valid_bins: int | None = None,
                      max_period_deviation_db: float | None = None, strict: bool = True) -> TransferEstimate:
    fs = check_rates(fs, capture_fs)
    xp = as_mono_float64(x_period, name="stimulus period", min_length=4)
    y = as_mono_float64(y, name="capture", min_length=2)
    settings: dict[str, Any] = {}
    P = xp.size
    W = int(_threshold(warmup_periods, "warmup_periods", settings, _method))
    thr = _threshold(excitation_threshold_db, "excitation_threshold_db", settings)
    null_db = _threshold(response_null_db, "response_null_db", settings)
    minb = int(_threshold(min_valid_bins, "min_valid_bins", settings))
    dev_lim = _threshold(max_period_deviation_db, "max_period_deviation_db", settings)
    _step_setting(settings)
    if W < 1:
        raise MeasurementError(errors.BAD_ARGUMENT, "at least one warm-up period is required")
    if y.size % P != 0:
        raise MeasurementError(errors.LENGTH_MISMATCH,
                               f"capture length {y.size} is not a whole number of periods of {P} samples",
                               actual=y.size, expected=P * (y.size // P))
    M = y.size // P - W
    if M < 2:
        raise MeasurementError(errors.TOO_SHORT, f"need >= 2 analysed periods after {W} warm-up period(s), have {M}")
    seg = y[W * P:].reshape(M, P)
    ybar = seg.mean(axis=0)
    rms_mean = math.sqrt(float(np.mean(ybar * ybar)))
    dev = [math.sqrt(float(np.mean((s - ybar) ** 2))) for s in seg]
    with np.errstate(divide="ignore"):
        dev_db = 20.0 * math.log10(max(dev) / rms_mean) if rms_mean > 0 and max(dev) > 0 else -math.inf
    diag: dict[str, Any] = {"periods_analysed": M, "warmup_periods": W, "period_samples": P,
                            "max_period_deviation_db": dev_db}
    if dev_db > dev_lim and strict:
        raise MeasurementError(errors.NON_STATIONARY,
                               f"analysed periods differ by {dev_db:.1f} dB re the mean (limit {dev_lim} dB): the "
                               "capture is not in a periodic steady state (time variance, clock offset, unsettled "
                               "response or excessive noise)", max_period_deviation_db=dev_db, limit_db=dev_lim)
    X = np.fft.rfft(xp)
    Ys = np.fft.rfft(seg, axis=1)
    Y = Ys.mean(axis=0)
    exc_db, excited = _excitation(X, thr)
    reasons = np.where(excited, VALID, NOT_EXCITED).astype(np.uint8)
    H = np.full(X.size, np.nan + 1j * np.nan)
    ok = reasons == VALID
    H[ok] = Y[ok] / X[ok]
    _response_null(H, reasons, null_db)
    _require_valid_bins(reasons, minb)
    return TransferEstimate("periodic", fs, P, H, reasons, exc_db, settings, diag,
                            stimulus_spectrum=X, response_spectrum=Y)


def _periodic_hann(n: int) -> np.ndarray:
    k = np.arange(n, dtype=np.float64)
    return 0.5 - 0.5 * np.cos(2.0 * math.pi * k / n)


def estimate_cross_spectral(x: Any, y: Any, fs: float, *, capture_fs: float | None = None,
                            segment: int | None = None, overlap: float | None = None,
                            excitation_threshold_db: float | None = None, min_coherence: float | None = None,
                            response_null_db: float | None = None, min_valid_bins: int | None = None
                            ) -> TransferEstimate:
    """Welch H1 (primary, ``H``) and H2 (``H_alternative``) with coherence."""
    fs = check_rates(fs, capture_fs)
    x = as_mono_float64(x, name="stimulus", min_length=2)
    y = as_mono_float64(y, name="capture", min_length=2)
    if x.size != y.size:
        raise MeasurementError(errors.LENGTH_MISMATCH, "cross-spectral estimation needs equal lengths",
                               actual=y.size, expected=x.size)
    settings: dict[str, Any] = {}
    L = int(_threshold(segment, "welch_segment", settings, _method))
    ov = _threshold(overlap, "welch_overlap", settings, _method)
    thr = _threshold(excitation_threshold_db, "excitation_threshold_db", settings)
    gmin = _threshold(min_coherence, "min_coherence", settings)
    null_db = _threshold(response_null_db, "response_null_db", settings)
    minb = int(_threshold(min_valid_bins, "min_valid_bins", settings))
    _step_setting(settings)
    if not (8 <= L <= x.size) or not (0.0 <= ov < 1.0):
        raise MeasurementError(errors.BAD_ARGUMENT, f"segment {L} / overlap {ov} invalid for {x.size} samples")
    step = max(1, int(round(L * (1.0 - ov))))
    starts = range(0, x.size - L + 1, step)
    w = _periodic_hann(L)
    gxx = np.zeros(L // 2 + 1)
    gyy = np.zeros(L // 2 + 1)
    gxy = np.zeros(L // 2 + 1, dtype=np.complex128)
    count = 0
    for s in starts:
        X = np.fft.rfft(w * x[s:s + L])
        Y = np.fft.rfft(w * y[s:s + L])
        gxx += (X.conj() * X).real
        gyy += (Y.conj() * Y).real
        gxy += X.conj() * Y
        count += 1
    if count < 2:
        raise MeasurementError(errors.TOO_SHORT, "cross-spectral estimation needs at least two segments")
    settings["segments_averaged"] = count
    settings["window"] = "hann (periodic)"
    exc_db, excited = _excitation(np.sqrt(gxx), thr)
    reasons = np.where(excited, VALID, NOT_EXCITED).astype(np.uint8)
    with np.errstate(divide="ignore", invalid="ignore"):
        coh = np.abs(gxy) ** 2 / (gxx * gyy)
        h1 = gxy / gxx
        h2 = gyy / np.conj(gxy)
    reasons[(reasons == VALID) & ~(coh >= gmin)] = LOW_COHERENCE
    H = np.full(gxx.size, np.nan + 1j * np.nan)
    H2 = np.full(gxx.size, np.nan + 1j * np.nan)
    ok = reasons == VALID
    H[ok] = h1[ok]
    H2[ok] = h2[ok]
    _response_null(H, reasons, null_db)
    _require_valid_bins(reasons, minb)
    diag = {"noise_assumptions": {
        "H1": "unbiased when extraneous noise is only on the output and uncorrelated with the input; "
              "biased low by 1/(1 + Gnn_x/Gxx) with input-measurement noise",
        "H2": "unbiased when extraneous noise is only on the input measurement; "
              "biased high by (1 + Gnn_y/(|H|^2 Gxx)) with output noise",
        "coherence": "validity indicator only; reduced by noise, nonlinearity, time variance and window bias; "
                     "not a proof of linearity"},
        "coherence_median_valid": float(np.median(coh[ok])) if np.any(ok) else None}
    est = TransferEstimate("h1", fs, L, H, reasons, exc_db, settings, diag, coherence=coh, H_alternative=H2)
    return est
