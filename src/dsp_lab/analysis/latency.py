"""Processing latency (DSP-015).

Method (revision 1):
1. Integer lag: full linear cross-correlation r[l] = sum_n y[n] x[n-l] via
   zero-padded FFT (length >= len(x)+len(y)-1); lag = argmax |r[l]|.
   Polarity = sign(r[lag]). Normalised peak rho = |r[lag]| / sqrt(Ex*Ey)
   must be >= ``min_correlation`` or the measurement is an ERROR (the
   stimulus is not identifiable in the response).
2. Uniqueness (LAB-M1-004): a high rho does not make the lag unique. The
   main lobe of |r| around the peak is the contiguous region where |r| does
   not increase moving away from the peak; the secondary-peak ratio is the
   largest |r| outside that lobe divided by |r[lag]|. A ratio >=
   ``max_secondary_ratio`` (default 0.5, i.e. less than 6 dB peak-to-sidelobe
   margin) means another delay hypothesis is nearly as strong (periodic
   stimuli, repeated impulses, strong echoes, sparse-spectrum stimuli):
   ERROR LATENCY_AMBIGUOUS. The stimulus' own autocorrelation ratio is
   reported to show whether the ambiguity comes from the stimulus or from
   the response.
3. Pure-delay model check and fractional refinement (LAB-M1-002): the
   cross-spectrum G[k] = Y[k] conj(X[k]) exp(+j w_k lag) has phase
   -w_k * d for a pure delay lag + d. Over bins with
   |G| >= max|G| * 10^(threshold_db/20) (excluding DC and Nyquist), d is the
   |G|-weighted least-squares slope through the origin and the weighted RMS
   phase residual sqrt(sum |G| (phi + w d)^2 / sum |G|) measures how far the
   response departs from a (gain-shaped, linear-phase) pure delay. A residual
   above ``max_phase_residual_rad`` (default 0.05 rad), or |d| > 0.5, means
   the response is dispersive or multi-path (all-pass, IIR, comb, multiple
   echoes): ERROR LATENCY_MODEL_INVALID. A single latency number would be
   meaningless there; group delay versus frequency is M2 scope.
   The check is applied whether or not the fractional part is reported
   (``refine=False`` reports the integer lag only).
4. Independent integer cross-check: impulse-peak method
   argmax|y| - argmax|x| (for impulse stimuli).

``strict=False`` returns the result with ``reliable=False`` and the reasons
instead of raising, for diagnostics; the CLI and lab cases use strict mode.

Thresholds: ``min_correlation`` (0.5), ``max_secondary_ratio`` (0.5),
``max_phase_residual_rad`` (0.05) and the phase-fit bin threshold (-20 dB)
default to the active measurement configuration (dsp_lab.config,
measurement-config 1.0.0 values shown); explicit arguments override them and
the values used are recorded in every result.

Scope (accepted M1 limitation): this is a bulk-latency estimator with
validity checks, not an echo or impulse-response analyzer. Echoes, delayed
leakage, secondary paths or ringing weaker than the thresholds above (about
-30 dB for a single echo) are NOT detected. An independent impulse-response
and residual-echo analyzer is an M2 requirement (docs/M2_BACKLOG.md, M2-REQ-001).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

from dsp_lab import config, errors
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "latency.xcorr-phase-slope"
METHOD_REVISION = 1


def validity_defaults() -> dict[str, float]:
    """Latency thresholds of the active measurement configuration."""
    cfg = config.active()
    return {
        "min_correlation": float(cfg.validity("latency", "min_correlation")),
        "max_secondary_ratio": float(cfg.validity("latency", "max_secondary_ratio")),
        "max_phase_residual_rad": float(cfg.validity("latency", "max_phase_residual_rad")),
        "refine_threshold_db": float(cfg.method("latency", "phase_fit_threshold_db")),
    }


@dataclass(frozen=True)
class LatencyResult:
    latency_samples: float
    latency_seconds: float
    integer_lag_samples: int
    fractional_samples: float
    refined: bool
    refine_bins_used: int
    correlation_coefficient: float
    polarity: int  # +1 or -1
    sample_rate: float
    stimulus_samples: int
    response_samples: int
    phase_residual_rms_rad: float
    max_phase_residual_rad: float
    secondary_peak_ratio: float
    secondary_peak_lag: int | None
    max_secondary_ratio: float
    stimulus_secondary_ratio: float
    main_lobe_lags: tuple[int, int]
    reliable: bool
    min_correlation: float
    refine_threshold_db: float
    validity_reasons: list[str] = field(default_factory=list)
    method: str = METHOD_ID
    method_revision: int = METHOD_REVISION

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["main_lobe_lags"] = list(self.main_lobe_lags)
        return d


def _next_pow2(n: int) -> int:
    return 1 << (int(n) - 1).bit_length()


def fractional_from_phase(omega: np.ndarray, phase: np.ndarray, weights: np.ndarray) -> float:
    """Weighted LS slope through the origin of phase = -omega * d; returns d (samples)."""
    return float(-np.sum(weights * omega * phase) / np.sum(weights * omega * omega))


def phase_residual_rms(omega: np.ndarray, phase: np.ndarray, weights: np.ndarray, d: float) -> float:
    """sqrt(sum w (phi + omega d)^2 / sum w), radians."""
    r = phase + omega * d
    return float(math.sqrt(np.sum(weights * r * r) / np.sum(weights)))


def secondary_peak(lags_sorted: np.ndarray, mag_sorted: np.ndarray, i0: int) -> tuple[float, int | None, int, int]:
    """Largest |r| outside the main lobe around index i0, relative to |r[i0]|.
    The main lobe extends while |r| does not increase (within 1e-12 of the peak).
    Returns (ratio, lag of the secondary peak, main-lobe first lag, last lag)."""
    peak = float(mag_sorted[i0])
    eps = 1e-12 * peak
    left = i0
    while left > 0 and mag_sorted[left - 1] <= mag_sorted[left] + eps:
        left -= 1
    right = i0
    while right < mag_sorted.size - 1 and mag_sorted[right + 1] <= mag_sorted[right] + eps:
        right += 1
    outside = np.concatenate([mag_sorted[:left], mag_sorted[right + 1:]])
    if outside.size == 0 or peak == 0.0:
        return 0.0, None, int(lags_sorted[left]), int(lags_sorted[right])
    j = int(np.argmax(outside))
    lag_j = int(lags_sorted[j] if j < left else lags_sorted[right + 1 + (j - left)])
    return float(outside[j] / peak), lag_j, int(lags_sorted[left]), int(lags_sorted[right])


def measure_latency(
    stimulus: Any,
    response: Any,
    fs: float,
    *,
    refine: bool = True,
    min_correlation: float | None = None,
    refine_threshold_db: float | None = None,
    max_lag: int | None = None,
    max_phase_residual_rad: float | None = None,
    max_secondary_ratio: float | None = None,
    strict: bool = True,
) -> LatencyResult:
    defaults = validity_defaults()
    min_correlation = defaults["min_correlation"] if min_correlation is None else min_correlation
    refine_threshold_db = defaults["refine_threshold_db"] if refine_threshold_db is None else refine_threshold_db
    max_phase_residual_rad = (defaults["max_phase_residual_rad"] if max_phase_residual_rad is None
                              else max_phase_residual_rad)
    max_secondary_ratio = defaults["max_secondary_ratio"] if max_secondary_ratio is None else max_secondary_ratio
    fs = require_sample_rate(fs)
    x = as_mono_float64(stimulus, name="stimulus")
    y = as_mono_float64(response, name="response")
    ex = float(x @ x)
    ey = float(y @ y)
    if ex == 0.0:
        raise MeasurementError(errors.NO_CORRELATION, "stimulus is digital silence")
    if ey == 0.0:
        raise MeasurementError(errors.NO_CORRELATION, "response is digital silence")
    for name, v, ok in (("min_correlation", min_correlation, 0.0 < min_correlation <= 1.0),
                        ("max_secondary_ratio", max_secondary_ratio, 0.0 < max_secondary_ratio <= 1.0),
                        ("max_phase_residual_rad", max_phase_residual_rad,
                         math.isfinite(max_phase_residual_rad) and max_phase_residual_rad > 0.0)):
        if not ok:
            raise MeasurementError(errors.BAD_THRESHOLD, f"{name} out of range: {v!r}")

    m = _next_pow2(x.size + y.size - 1)
    X = np.fft.rfft(x, m)
    Y = np.fft.rfft(y, m)
    G = Y * np.conj(X)
    r = np.fft.irfft(G, m)
    # Lags -(len(x)-1) .. len(y)-1 in ascending order.
    neg = r[m - (x.size - 1):] if x.size > 1 else r[:0]
    vals = np.concatenate([neg, r[: y.size]])
    lags = np.arange(-(x.size - 1), y.size)
    if max_lag is not None:
        keep = np.abs(lags) <= int(max_lag)
        lags, vals = lags[keep], vals[keep]
        if lags.size == 0:
            raise MeasurementError(errors.BAD_ARGUMENT, f"max_lag={max_lag} leaves no candidate lags")
    mag = np.abs(vals)
    i = int(np.argmax(mag))
    lag = int(lags[i])
    peak = float(vals[i])
    rho = abs(peak) / math.sqrt(ex * ey)
    polarity = 1 if peak >= 0 else -1
    if rho < min_correlation:
        raise MeasurementError(
            errors.NO_CORRELATION,
            f"normalised cross-correlation peak {rho:.4f} < {min_correlation}; stimulus not identifiable in response",
            correlation_coefficient=rho, best_lag=lag,
        )

    sec_ratio, sec_lag, lobe_l, lobe_r = secondary_peak(lags, mag, i)
    # Stimulus self-ambiguity (diagnostic only): autocorrelation of x.
    rxx = np.fft.irfft(X * np.conj(X), m)
    acf = np.abs(np.concatenate([rxx[m - (x.size - 1):] if x.size > 1 else rxx[:0], rxx[: x.size]]))
    stim_ratio, _, _, _ = secondary_peak(np.arange(-(x.size - 1), x.size), acf, x.size - 1)

    k = np.arange(G.size, dtype=np.float64)
    w = 2.0 * np.pi * k / m
    H = polarity * G * np.exp(1j * w * lag)
    hmag = np.abs(H)
    sel = np.zeros(G.size, dtype=bool)
    if G.size > 2:
        thr = float(np.max(hmag[1:-1])) * 10.0 ** (refine_threshold_db / 20.0)
        sel[1:-1] = hmag[1:-1] >= thr
    used = int(np.count_nonzero(sel))
    if used < 2:
        raise MeasurementError(errors.REFINEMENT_FAILED, "too few significant bins for the phase fit", bins=used)
    phi = np.angle(H[sel])
    ws = w[sel]
    weights = hmag[sel]
    frac = fractional_from_phase(ws, phi, weights)
    resid = phase_residual_rms(ws, phi, weights, frac)

    reasons = []
    if sec_ratio >= max_secondary_ratio:
        reasons.append(f"ambiguous: secondary correlation peak at lag {sec_lag} is {sec_ratio:.3f} of the main peak "
                       f"(limit {max_secondary_ratio}); stimulus autocorrelation ratio {stim_ratio:.3f}")
    if not math.isfinite(frac) or abs(frac) > 0.5 + 1e-6:
        reasons.append(f"fractional part {frac!r} outside +/-0.5 sample")
    if not resid <= max_phase_residual_rad:
        reasons.append(f"not a pure delay: weighted RMS phase residual {resid:.4g} rad > {max_phase_residual_rad} rad "
                       "(dispersive or multi-path response)")
    reliable = not reasons
    total = lag + (frac if refine else 0.0)
    result = LatencyResult(
        latency_samples=float(total),
        latency_seconds=float(total) / fs,
        integer_lag_samples=lag,
        fractional_samples=frac if refine else 0.0,
        refined=bool(refine),
        refine_bins_used=used,
        correlation_coefficient=float(rho),
        polarity=polarity,
        sample_rate=fs,
        stimulus_samples=int(x.size),
        response_samples=int(y.size),
        phase_residual_rms_rad=resid,
        max_phase_residual_rad=float(max_phase_residual_rad),
        secondary_peak_ratio=sec_ratio,
        secondary_peak_lag=sec_lag,
        max_secondary_ratio=float(max_secondary_ratio),
        stimulus_secondary_ratio=stim_ratio,
        main_lobe_lags=(lobe_l, lobe_r),
        reliable=reliable,
        min_correlation=float(min_correlation),
        refine_threshold_db=float(refine_threshold_db),
        validity_reasons=reasons,
    )
    if strict and not reliable:
        code = errors.LATENCY_AMBIGUOUS if sec_ratio >= max_secondary_ratio else errors.LATENCY_MODEL_INVALID
        raise MeasurementError(code, "; ".join(reasons), diagnostics=result.to_dict())
    return result


def impulse_peak_latency(stimulus: Any, response: Any) -> int:
    """Integer latency = argmax|response| - argmax|stimulus| (first occurrence)."""
    x = as_mono_float64(stimulus, name="stimulus")
    y = as_mono_float64(response, name="response")
    if not np.any(x):
        raise MeasurementError(errors.NO_CORRELATION, "stimulus is digital silence")
    if not np.any(y):
        raise MeasurementError(errors.NO_CORRELATION, "response is digital silence")
    return int(np.argmax(np.abs(y))) - int(np.argmax(np.abs(x)))
