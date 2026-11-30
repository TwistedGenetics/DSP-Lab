"""Processing latency (DSP-015).

Method (revision 1):
1. Integer lag: full linear cross-correlation r[l] = sum_n y[n] x[n-l] via
   zero-padded FFT (length >= len(x)+len(y)-1); lag = argmax |r[l]|.
   Polarity = sign(r[lag]). Normalised peak rho = |r[lag]| / sqrt(Ex*Ey)
   must be >= ``min_correlation`` or the measurement is an ERROR (the
   stimulus is not identifiable in the response).
2. Optional fractional refinement (``refine=True``): cross-spectrum
   G[k] = Y[k] conj(X[k]) exp(+j w_k lag) has phase -w_k * d for a pure
   delay lag + d. With |d| <= 0.5 sample the phase stays inside (-pi/2, pi/2]
   so no unwrapping is needed. d is the |G|-weighted least-squares slope
   through the origin over bins with |G| >= max|G| * 10^(threshold_db/20),
   excluding DC and Nyquist. Valid for (approximately) pure-delay,
   band-limited responses; this is processing latency, not "musical" delay.
3. Independent integer cross-check: impulse-peak method
   argmax|y| - argmax|x| (for impulse stimuli).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Any

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "latency.xcorr-phase-slope"
METHOD_REVISION = 1
DEFAULT_MIN_CORRELATION = 0.5
DEFAULT_REFINE_THRESHOLD_DB = -20.0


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
    method: str = METHOD_ID
    method_revision: int = METHOD_REVISION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _next_pow2(n: int) -> int:
    return 1 << (int(n) - 1).bit_length()


def fractional_from_phase(omega: np.ndarray, phase: np.ndarray, weights: np.ndarray) -> float:
    """Weighted LS slope through the origin of phase = -omega * d; returns d (samples)."""
    return float(-np.sum(weights * omega * phase) / np.sum(weights * omega * omega))


def measure_latency(
    stimulus: Any,
    response: Any,
    fs: float,
    *,
    refine: bool = True,
    min_correlation: float = DEFAULT_MIN_CORRELATION,
    refine_threshold_db: float = DEFAULT_REFINE_THRESHOLD_DB,
    max_lag: int | None = None,
) -> LatencyResult:
    fs = require_sample_rate(fs)
    x = as_mono_float64(stimulus, name="stimulus")
    y = as_mono_float64(response, name="response")
    ex = float(x @ x)
    ey = float(y @ y)
    if ex == 0.0:
        raise MeasurementError(errors.NO_CORRELATION, "stimulus is digital silence")
    if ey == 0.0:
        raise MeasurementError(errors.NO_CORRELATION, "response is digital silence")
    if not (0.0 < min_correlation <= 1.0):
        raise MeasurementError(errors.BAD_THRESHOLD, f"min_correlation must be in (0, 1], got {min_correlation!r}")

    m = _next_pow2(x.size + y.size - 1)
    X = np.fft.rfft(x, m)
    Y = np.fft.rfft(y, m)
    G = Y * np.conj(X)
    r = np.fft.irfft(G, m)
    # Valid lags: -(len(x)-1) .. len(y)-1. Index l >= 0 -> lag l; index m+l -> lag l < 0.
    lags = np.concatenate([np.arange(0, y.size), np.arange(-(x.size - 1), 0)])
    vals = np.concatenate([r[: y.size], r[m - (x.size - 1):]]) if x.size > 1 else r[: y.size]
    if max_lag is not None:
        keep = np.abs(lags) <= int(max_lag)
        lags, vals = lags[keep], vals[keep]
        if lags.size == 0:
            raise MeasurementError(errors.BAD_ARGUMENT, f"max_lag={max_lag} leaves no candidate lags")
    i = int(np.argmax(np.abs(vals)))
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

    frac = 0.0
    used = 0
    if refine:
        k = np.arange(G.size, dtype=np.float64)
        w = 2.0 * np.pi * k / m
        H = polarity * G * np.exp(1j * w * lag)
        mag = np.abs(H)
        thr = float(np.max(mag[1:-1])) * 10.0 ** (refine_threshold_db / 20.0) if G.size > 2 else math.inf
        sel = np.zeros(G.size, dtype=bool)
        sel[1:-1] = mag[1:-1] >= thr
        used = int(np.count_nonzero(sel))
        if used < 2:
            raise MeasurementError(errors.REFINEMENT_FAILED, "too few significant bins for fractional refinement",
                                   bins=used)
        phi = np.angle(H[sel])
        ws = w[sel]
        weights = mag[sel]
        frac = fractional_from_phase(ws, phi, weights)
        if not math.isfinite(frac) or abs(frac) > 0.5 + 1e-6:
            raise MeasurementError(
                errors.REFINEMENT_FAILED,
                f"fractional refinement {frac!r} outside +/-0.5 sample; response is not a pure delay of the stimulus",
                fractional=frac,
            )
    total = lag + frac
    return LatencyResult(
        latency_samples=float(total),
        latency_seconds=float(total) / fs,
        integer_lag_samples=lag,
        fractional_samples=frac,
        refined=bool(refine),
        refine_bins_used=used,
        correlation_coefficient=float(rho),
        polarity=polarity,
        sample_rate=fs,
        stimulus_samples=int(x.size),
        response_samples=int(y.size),
    )


def impulse_peak_latency(stimulus: Any, response: Any) -> int:
    """Integer latency = argmax|response| - argmax|stimulus| (first occurrence)."""
    x = as_mono_float64(stimulus, name="stimulus")
    y = as_mono_float64(response, name="response")
    if not np.any(x):
        raise MeasurementError(errors.NO_CORRELATION, "stimulus is digital silence")
    if not np.any(y):
        raise MeasurementError(errors.NO_CORRELATION, "response is digital silence")
    return int(np.argmax(np.abs(y))) - int(np.argmax(np.abs(x)))
