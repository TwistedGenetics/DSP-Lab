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

Revision 2 (M2.1 corrective actions LAB-M2-001, 002, 003, 007, D6):
* Delay ambiguity (LAB-M2-001). Periodic and Welch data determine delay only
  modulo the period (segment) length: D, D + P, D + 2P give identical data.
  Every group-delay result therefore carries ``absolute`` (bool),
  ``modulus_samples`` and ``representative_range_samples``. Aperiodic
  estimates use N >= 4 max(len x, len y) (power of two), so the capture window
  t in [-len x, len y) lies inside the phase-difference representative range
  [-N/4, N/4) and the IR-ramp time index is the window time itself: both
  methods are then absolute for a complete capture. A smaller explicit n_fft
  makes the phase-difference result modulo N.
* Signed circular time index (LAB-M2-002): t = n for n < ceil(N/2), else n - N
  (the numpy.fft.fftfreq convention); for even N the midpoint sample N/2 is
  assigned -N/2, an inherent ambiguity that is reported when it carries energy.
* Per-bin stationarity (LAB-M2-003): in periodic mode each bin's RMS deviation
  across the analysed periods, relative to max(|Ybar_k|, the response-null
  floor), above max_period_deviation_db marks the bin ``non_stationary``. The
  global RMS check (ERROR NON_STATIONARY) is kept. A noise-only capture gives
  a per-bin SNR mask (LAB-M2-010).
* Truncation (LAB-M2-007): besides the tail RMS, the tail peak and the largest
  short-window RMS (tail_window_samples) are checked, each against the capture
  peak or, with a noise capture, against the noise. A capture-convergence
  diagnostic (change of H when the final tail is removed) is reported. A finite
  capture cannot prove that nothing arrives after its end.
* Both group-delay methods are reported where applicable (D6, OWNER-020).

Revision 3 (engineering decisions E2, E3; configuration 4.0.0):
* Every group delay carries an ``error_budget`` that separates implementation
  error, discretisation error and total measurement error (the last is not
  estimated, and no accuracy is claimed).
* IR-ramp values from circular (periodic or Welch) data are qualified per bin
  by the wrap bound w_k = N ||h(|t| > N/4)||_1 / |H_k| >= the wrap sensitivity
  s_k (ir_ramp_wrap_sensitivity, ir_ramp_wrap_bound). Bins with w_k above
  max_ir_ramp_wrap_sensitivity_samples carry no value (NaN); the raw values,
  s_k and w_k are kept. A qualification criterion, not an error bound.

Revision 4 (M2.1 acceptance review, LAB-M2-011, LAB-M2-012):
* Phase-difference group delay from two independently resolved adjacent
  increments (no re-wrapping of the two-bin angle); representative range
  |tau| <= max_phase_step_rad N / (2 pi) reported from the configured step.
* Periodic stationarity distinguishes a silent capture, zero-mean periods with
  variation (the periods cancel: NON_STATIONARY) and ordinary periods, both
  globally and per bin.

Thresholds and method parameters come from the active measurement
configuration (measurement_validity.transfer, method_defaults.transfer;
configuration 3.0.0 for revision 2, 4.0.0 for revisions 3 to 5); explicit
arguments override them and every value used is recorded in ``settings``.

Revision 5 (M2.1 maintenance V-1, diagnostics only; every measured value and
every valid-bin decision is that of revision 4): when fewer usable bins than
``min_valid_bins`` remain, the error names the cause with per-reason bin counts
and a primary reason chosen by a documented precedence (``_require_valid_bins``),
instead of always reporting INSUFFICIENT_EXCITATION.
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
METHOD_REVISION = 5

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
    time_window: tuple[int, int] | None = None   # aperiodic: absolute window [-len x, len y)
    period: int | None = None                    # periodic: P; Welch: segment length (delay modulus)
    noise_spectrum: np.ndarray | None = None     # noise-only capture on the same grid (aperiodic: N; periodic: mean
                                                 # over the analysed periods), for the IR noise floor (LAB-M2-008)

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

    def time_index(self) -> np.ndarray:
        """Time (samples) of each sample of the circular IR buffer of length n_fft.
        Aperiodic: the absolute capture window (t = n for n < N - len x, else n - N).
        Periodic / Welch: the centred convention (numpy.fft.fftfreq order)."""
        if self.time_window is not None:
            nx = -int(self.time_window[0])
            t = np.arange(self.n_fft, dtype=np.float64)
            t[self.n_fft - nx:] -= self.n_fft
            return t
        return centred_time_index(self.n_fft)

    def delay_ambiguity(self, method: str) -> dict[str, Any]:
        """Unambiguous range and modulus of a group-delay estimate (LAB-M2-001)."""
        N = self.n_fft
        res = {"bin_width_hz": self.sample_rate / N, "bin_width_rad_per_sample": 2.0 * math.pi / N}
        if method == "phase-difference":
            ms = self.max_phase_step_rad
            r = ms * N / (2.0 * math.pi)
            rng = (-r, r)
            res["representative_range_basis"] = (f"|tau| <= max_phase_step_rad N / (2 pi) = {ms:.6g} x {N} / (2 pi) "
                                                 f"= {r:g} samples: each adjacent principal step must satisfy "
                                                 "|step| <= max_phase_step_rad (< pi); the derivative is the mean of "
                                                 "the two resolved adjacent increments, never re-wrapped")
            res["max_phase_step_rad"] = ms
            res["resolution_note"] = ("central difference over two bins from two independently resolved adjacent "
                                      "increments; discretisation error (dw^2/6) x third derivative of the phase, and "
                                      "no value where an adjacent phase step exceeds max_phase_step_rad")
        else:
            t = self.time_index()
            rng = (float(t.min()), float(t.max()) + 1.0)
            res["resolution_note"] = ("exact for a response inside the buffer; needs every bin valid; rounding error "
                                      "grows near response nulls (about 1/|H|^2), so a finer grid with a bin closer to a null "
                                      "shows a larger error there")
        if self.time_window is not None:
            lo, hi = self.time_window
            inside = rng[0] <= lo and hi <= rng[1]
            res.update({"absolute": bool(inside), "modulus_samples": None if inside else float(N),
                        "representative_range_samples": list(rng), "capture_window_samples": [lo, hi],
                        "basis": ("aperiodic linear deconvolution: every component of a complete capture lies in the "
                                  "window [-len x, len y), which lies inside the representative range" if inside else
                                  "the capture window extends beyond the representative range of this method at this "
                                  "DFT length: values are known only modulo N")})
        else:
            mod = float(self.period or N)
            res.update({"absolute": False, "modulus_samples": mod, "representative_range_samples": list(rng),
                        "capture_window_samples": None,
                        "basis": (f"{self.estimator} estimate: steady-state data determine delay only modulo "
                                  f"{mod:g} samples (D, D + {mod:g}, D + {2 * mod:g} are indistinguishable); an "
                                  "absolute delay needs time-domain evidence from an aperiodic capture")})
        if method == "ir-ramp" and N % 2 == 0 and self.time_window is None:
            res["midpoint_sample"] = {"index": N // 2, "assigned_time": -N // 2,
                                      "note": "for even N the sample at N/2 is equally +N/2 or -N/2"}
        res["error_budget"] = _error_budget(method, N)
        return res

    def group_delay(self, method: str | None = None) -> "GroupDelay":
        method = method or _method("group_delay_method")
        if method == "phase-difference":
            tau = group_delay_phase_difference(self.H, self.phase_valid, self.n_fft, self.max_phase_step_rad)
        elif method == "ir-ramp":
            tau = group_delay_ir_ramp(self.H, self.reasons, self.n_fft, self.time_index())
        else:
            raise MeasurementError(errors.BAD_ARGUMENT, f"unknown group-delay method {method!r}")
        amb = self.delay_ambiguity(method)
        raw = tau.copy()
        sens = None
        bound = None
        if method == "ir-ramp" and self.time_window is None:
            ti = self.time_index()
            sens = ir_ramp_wrap_sensitivity(self.H, self.reasons, self.n_fft, ti, tau)
            bound = ir_ramp_wrap_bound(self.H, self.n_fft, ti)
            bound[~np.isfinite(raw)] = np.nan
            ok = np.isfinite(sens)
            amb["wrap_sensitivity_samples"] = float(np.max(sens[ok])) if np.any(ok) else None
            amb["wrap_sensitivity_note"] = ("per bin |tau(centred) - tau(samples beyond N/4 moved by one period)| "
                                            "<= wrap bound N ||h(|t| > N/4)||_1 / |H_k|; qualification diagnostics, "
                                            "not error bounds")
            qual, tau = qualify_ir_ramp(raw, bound)
        elif method == "ir-ramp":
            qual = {"status": "not_required", "basis": "aperiodic linear deconvolution: the capture window is an "
                    "absolute time axis, so there is no circular assignment to qualify"}
        else:
            qual = {"status": "not_required", "basis": "phase-difference values exist only where every adjacent "
                    "phase step is resolved (|tau| < N/4); outside that range no value is reported"}
        amb["qualification"] = qual
        if method == "ir-ramp" and "midpoint_sample" in amb:
            h = np.fft.irfft(np.where(np.isfinite(self.H), self.H, 0.0), self.n_fft)
            e = float(np.dot(h, h))
            amb["midpoint_sample"]["energy_fraction"] = float(h[self.n_fft // 2] ** 2 / e) if e > 0 else 0.0
        return GroupDelay(method, tau, tau / self.sample_rate, self.sample_rate, bool(amb["absolute"]),
                          amb["modulus_samples"], tuple(amb["representative_range_samples"]), amb,
                          raw_samples=raw, wrap_sensitivity_samples=sens, wrap_bound_samples=bound)

    def group_delays(self) -> dict[str, Any]:
        """Both group-delay methods where applicable (D6): GroupDelay, or a record of why not."""
        out: dict[str, Any] = {}
        for m in ("phase-difference", "ir-ramp"):
            try:
                out[m] = self.group_delay(m)
            except MeasurementError as exc:
                out[m] = {"applicable": False, "code": exc.code, "reason": exc.message}
        return out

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
            "group_delay_methods": {m: (g.metadata() if isinstance(g, GroupDelay) else g)
                                    for m, g in self.group_delays().items()},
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
    absolute: bool = False                     # True only when the delay is not modulo anything
    modulus_samples: float | None = None       # delay known only modulo this (None when absolute)
    representative_range_samples: tuple[float, float] = (0.0, 0.0)
    ambiguity: dict[str, Any] = field(default_factory=dict)
    raw_samples: np.ndarray | None = None              # every computed value, before qualification (E3: kept)
    wrap_sensitivity_samples: np.ndarray | None = None  # per bin (IR ramp on periodic / Welch data)
    wrap_bound_samples: np.ndarray | None = None        # per bin upper bound of the sensitivity (qualification)

    @property
    def qualification(self) -> dict[str, Any]:
        return self.ambiguity.get("qualification", {"status": "not_required"})

    def metadata(self) -> dict[str, Any]:
        v = self.samples[np.isfinite(self.samples)]
        return {"method": self.method, "applicable": True, "bins_reported": int(v.size),
                "absolute": self.absolute, "modulus_samples": self.modulus_samples,
                "representative_range_samples": list(self.representative_range_samples),
                "min_samples": float(v.min()) if v.size else None, "max_samples": float(v.max()) if v.size else None,
                **{k: val for k, val in self.ambiguity.items()
                   if k not in ("absolute", "modulus_samples", "representative_range_samples")}}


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
    """Central difference of the phase from two independently resolved adjacent increments (revision 4,
    LAB-M2-011): tau_k = -(d_{k-1} + d_k) / (2 dw), d_j = angle(H_{j+1} conj(H_j)) the principal-value step,
    used only where |d_{k-1}| <= max_step and |d_k| <= max_step, with 0 < max_step < pi.

    Each accepted increment is then the true adjacent increment of any response whose true steps lie in
    [-max_step, max_step], and their sum is never wrapped again. Revisions 1-3 took the principal angle of
    H_{k+1} conj(H_{k-1}); two accepted steps of up to max_step can add to more than pi, so for max_step > pi/2
    that angle wraps (N = 4096, D = 1536, steps -135 deg: -270 deg wraps to +90 deg, tau = -512), and at
    max_step = pi/2 a combined step of exactly -pi rounds to +pi or -pi (D = N/4 gave +N/4 and -N/4).
    Representative range: |tau| <= max_step N / (2 pi) (N/4 at the default pi/2)."""
    tau = np.full(H.size, np.nan)
    v = np.asarray(valid, dtype=bool)
    if H.size < 3:
        return tau
    d = phase_steps(H)
    with np.errstate(invalid="ignore"):
        res = np.abs(np.nan_to_num(d, nan=np.inf)) <= max_step   # step k -> k+1 resolved
    inner = v[1:-1] & v[:-2] & v[2:] & res[:-1] & res[1:]
    k = np.nonzero(inner)[0] + 1
    dw = 2.0 * math.pi / float(n_fft)
    tau[k] = -(d[k - 1] + d[k]) / (2.0 * dw)
    return tau


def centred_time_index(n_fft: int) -> np.ndarray:
    """Signed circular index t = n for n < ceil(N/2), else n - N (numpy.fft.fftfreq order):
    N = 5 -> [0, 1, 2, -2, -1]; N = 4 -> [0, 1, -2, -1] (midpoint N/2 assigned -N/2)."""
    t = np.arange(n_fft, dtype=np.float64)
    t[(n_fft + 1) // 2:] -= n_fft
    return t


def group_delay_ir_ramp(H: np.ndarray, reasons: np.ndarray, n_fft: int,
                        time_index: np.ndarray | None = None) -> np.ndarray:
    """Smith's method on the one-sided spectrum of a real response. Needs every
    bin valid (the circular IR is otherwise unknown). ``time_index`` assigns a
    time to each circular sample (default: centred convention).

    Numerical resolution: rounding error of order eps sum|t h[t]| / |H| (plus a
    1/|H|^2 term from the denominator) - it grows near response nulls, where a
    finer frequency grid places bins closer to the null."""
    if np.any((reasons != VALID) & (reasons != RESPONSE_NULL)):
        raise MeasurementError(errors.NOT_APPLICABLE,
                               "ir-ramp group delay needs a fully excited, fully valid spectrum; "
                               "use the phase-difference method")
    h = np.fft.irfft(H, n_fft)
    n = centred_time_index(n_fft) if time_index is None else np.asarray(time_index, dtype=np.float64)
    if n.size != n_fft:
        raise MeasurementError(errors.BAD_ARGUMENT, "time index length differs from the DFT length")
    G = np.fft.rfft(n * h, n_fft)
    tau = np.full(H.size, np.nan)
    ok = reasons == VALID
    with np.errstate(divide="ignore", invalid="ignore"):
        tau[ok] = np.real(G[ok] / H[ok])
    return tau


def _error_budget(method: str, n_fft: int) -> dict[str, Any]:
    """What each error component of a group delay is, and which are estimated (engineering decision E2). The
    analyzer claims no measurement accuracy: uncertainty is not estimated until M2.10."""
    total = {"definition": "implementation + discretisation + measurement noise, bias and drift", "estimated": False,
             "note": "no measurement accuracy is claimed by the analyzer (uncertainty not_estimated; M2.10)"}
    if method == "phase-difference":
        return {"implementation": {"definition": "computed central difference minus the exact central difference "
                                                 "of the phase of H on the same grid",
                                   "phase_error_sensitivity_samples_per_rad": n_fft / (2.0 * math.pi),
                                   "note": "a phase error of d rad per bin moves tau by up to d N / (2 pi) samples, "
                                           "so a finer grid is more sensitive to the same phase error"},
                "discretisation": {"definition": "exact central difference minus the true derivative: "
                                                 "(dw^2 / 6) x (third derivative of the phase) + O(dw^4), dw = 2 pi / N", "estimated": False},
                "total": total}
    return {"implementation": {"definition": "rounding of Re{DFT(t h) / DFT(h)}, of order eps sum|t h(t)| / |H| "
                                             "plus a 1/|H|^2 term; largest near response nulls"},
            "discretisation": {"definition": "none for a response inside the buffer (exact logarithmic derivative)"},
            "time_aliasing": {"definition": "periodic and Welch data: response beyond the buffer folds onto it; see "
                                            "the qualification (wrap sensitivity)"},
            "total": total}


def ir_ramp_wrap_sensitivity(H: np.ndarray, reasons: np.ndarray, n_fft: int, time_index: np.ndarray,
                             tau: np.ndarray | None = None) -> np.ndarray:
    """Per-bin wrap sensitivity of the IR-ramp group delay on circular (periodic or Welch) data (E3).

    Circular data do not say whether a sample at |t| > N/4 belongs at t or at t -/+ N. Let t' equal t except
    that those samples are moved by one period (t' = t - sign(t) N). Because e^{-j w_k t} has period N on the DFT
    grid, the ramp numerator changes by -N sum_{|t| > N/4} sign(t) h(t) e^{-j w_k t} while H_k is unchanged, so
        s_k = |tau_k(t) - tau_k(t')| = N |Re{ sum_{|t| > N/4} sign(t) h(t) e^{-j w_k t} / H_k }|
    (an identity up to rounding). s_k measures how much the result depends on an assignment the data cannot
    decide. It is NOT an error bound: content that has folded by a whole period into |t| < N/4 (for example an
    arrival at P + 100) leaves s_k unchanged, and genuine content at N/4 < |t| < N/2 raises s_k although the
    centred assignment may be right. NaN where tau is not computed."""
    if tau is None:
        tau = group_delay_ir_ramp(H, reasons, n_fft, time_index)
    t2 = np.asarray(time_index, dtype=np.float64).copy()
    outer = np.abs(t2) > n_fft / 4.0
    t2[outer] -= np.sign(t2[outer]) * n_fft
    tau2 = group_delay_ir_ramp(H, reasons, n_fft, t2)
    return np.abs(tau - tau2)


def ir_ramp_wrap_bound(H: np.ndarray, n_fft: int, time_index: np.ndarray) -> np.ndarray:
    """Per-bin upper bound of the wrap sensitivity (E3): w_k = N ||h_outer||_1 / |H_k|, where h_outer is the
    circular IR on |t| > N/4. By the triangle inequality s_k <= w_k for every bin (see
    ir_ramp_wrap_sensitivity), so a small w_k cannot arise from a chance cancellation in one bin, as s_k can.
    It is still not an error bound for the IR-ramp value (whole-period folds and noise inside |t| < N/4 are not
    in it). NaN where H is not finite or zero."""
    Hf = np.where(np.isfinite(H), H, 0.0)
    h = np.fft.irfft(Hf, n_fft)
    t = np.asarray(time_index, dtype=np.float64)
    l1 = float(np.sum(np.abs(h[np.abs(t) > n_fft / 4.0])))
    mag = np.abs(H)
    with np.errstate(divide="ignore", invalid="ignore"):
        w = n_fft * l1 / mag
    w[~(np.isfinite(H) & (mag > 0.0))] = np.nan
    return w


def qualify_ir_ramp(raw: np.ndarray, sens: np.ndarray, limit: float | None = None
                    ) -> tuple[dict[str, Any], np.ndarray]:
    """Qualification of IR-ramp values from circular data (E3, configuration 4.0.0).

    ``sens`` is the per-bin qualification statistic (the wrap bound w_k of ir_ramp_wrap_bound). A bin is
    qualified when it is at most max_ir_ramp_wrap_sensitivity_samples; unqualified bins carry no group-delay value
    in the result (NaN) and keep their raw value in ``raw_samples``. The limit is a qualification criterion - a
    value that may depend on an undecidable time assignment by more than the accuracy claimed for the method is
    not trusted - not a guaranteed error bound."""
    lim = float(_validity("max_ir_ramp_wrap_sensitivity_samples") if limit is None else limit)
    if not (math.isfinite(lim) and lim >= 0.0):
        raise MeasurementError(errors.BAD_THRESHOLD, f"max_ir_ramp_wrap_sensitivity_samples {lim} must be >= 0")
    ev = np.isfinite(raw)
    q = ev & np.isfinite(sens) & (sens <= lim)
    n_ev, n_q = int(np.count_nonzero(ev)), int(np.count_nonzero(q))
    if n_ev == 0:
        status = "not_evaluated"
    elif n_q == n_ev:
        status = "qualified"
    elif n_q == 0:
        status = "unqualified"
    else:
        status = "partially_qualified"
    out = {"status": status,
           "criterion": "wrap bound N ||h(|t| > N/4)||_1 / |H_k| <= max_ir_ramp_wrap_sensitivity_samples",
           "limit_samples": lim, "bins_evaluated": n_ev, "bins_qualified": n_q, "bins_unqualified": n_ev - n_q,
           "max_wrap_bound_samples": float(np.max(sens[ev & np.isfinite(sens)])) if np.any(ev & np.isfinite(sens))
           else None,
           "statement": ("qualification criterion, not an error bound: unqualified bins carry no group-delay value "
                         "(raw values kept); qualified bins can still be wrong by a whole-period fold, which the data "
                         "cannot reveal (absolute: false)")}
    return out, np.where(q, raw, np.nan)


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


# Loss reasons of excited bins, in tie-break order (V-1): time variance invalidates the estimator's model of a
# periodic steady state; low coherence means noise or non-linearity the estimate cannot separate; low SNR means the
# excitation is weak relative to the noise reference.
_LOSS_PRECEDENCE = (NON_STATIONARY, LOW_COHERENCE, LOW_SNR)
_LOSS_CODES = {NON_STATIONARY: errors.NON_STATIONARY, LOW_COHERENCE: errors.LOW_COHERENCE, LOW_SNR: errors.LOW_SNR}
_LOSS_TEXT = {NON_STATIONARY: "vary between the analysed periods (time variance, clock offset, unsettled response "
                              "or excessive noise)",
              LOW_COHERENCE: "are below the coherence limit (noise or non-linearity the estimate cannot separate)",
              LOW_SNR: "are below the SNR limit against the noise reference (excitation too weak relative to the "
                       "noise)"}
DIAGNOSTIC_PRECEDENCE = (
    "1 non-finite input: NON_FINITE (input validation, before estimation); 2 stimulus without energy: "
    "INSUFFICIENT_EXCITATION; 3 silent capture: no error, H = 0 with response nulls and the 'silent' stationarity "
    "state; 4 fewer excited bins than min_valid_bins: INSUFFICIENT_EXCITATION; 5 otherwise the reason that removed "
    "the most excited bins: NON_STATIONARY, LOW_COHERENCE or LOW_SNR, ties broken in that order. Response-null bins "
    "are usable (magnitude valid) and never a cause")


def bin_reason_counts(reasons: np.ndarray) -> dict[str, int]:
    return {name: int(np.count_nonzero(reasons == code)) for code, name in REASONS.items()}


def _require_valid_bins(reasons: np.ndarray, min_bins: int) -> None:
    """ERROR when fewer than ``min_bins`` bins are usable (valid or response null), naming the cause (V-1)."""
    n = int(np.count_nonzero((reasons == VALID) | (reasons == RESPONSE_NULL)))
    if n >= min_bins:
        return
    counts = bin_reason_counts(reasons)
    excited = int(reasons.size - counts["not_excited"])
    lost = {r: int(np.count_nonzero(reasons == r)) for r in _LOSS_PRECEDENCE}
    details = {"valid_bins": n, "minimum": min_bins, "excited_bins": excited, "reason_counts": counts,
               "precedence": DIAGNOSTIC_PRECEDENCE}
    if excited < min_bins or not any(lost.values()):
        raise MeasurementError(errors.INSUFFICIENT_EXCITATION,
                               f"only {n} valid frequency bins (minimum {min_bins}); the stimulus excites only "
                               f"{excited} bins: it does not excite the device adequately",
                               primary_reason=REASONS[NOT_EXCITED], **details)
    primary = max(_LOSS_PRECEDENCE, key=lambda r: (lost[r], -_LOSS_PRECEDENCE.index(r)))
    raise MeasurementError(_LOSS_CODES[primary],
                           f"only {n} valid frequency bins (minimum {min_bins}): {lost[primary]} of the {excited} "
                           f"excited bins {_LOSS_TEXT[primary]}; the stimulus itself excites enough bins",
                           primary_reason=REASONS[primary], **details)


def check_rates(fs: Any, capture_fs: Any | None) -> float:
    fs = require_sample_rate(fs)
    if capture_fs is not None:
        cfs = require_sample_rate(capture_fs)
        if cfs != fs:
            raise MeasurementError(errors.RATE_MISMATCH,
                                   f"capture sample rate {cfs:g} Hz differs from the stimulus rate {fs:g} Hz; "
                                   "the analyzer does not resample", actual=cfs, expected=fs)
    return fs


def _db(num: float, den: float) -> float:
    if num <= 0.0:
        return -math.inf
    if den <= 0.0:
        return math.inf
    return 20.0 * math.log10(num / den)


def _max_window_rms(v: np.ndarray, w: int) -> float:
    w = max(1, min(int(w), v.size))
    c = np.concatenate([[0.0], np.cumsum(v * v)])
    return math.sqrt(max(0.0, float(np.max(c[w:] - c[:-w])) / w))


def tail_diagnostic(y: np.ndarray, settings: dict[str, Any], noise: np.ndarray | None,
                    tail_fraction: float | None, tail_max_db: float | None,
                    tail_above_noise_max_db: float | None) -> dict[str, Any]:
    """Truncation check on the last ``tail_fraction`` of the capture (LAB-M2-007).

    Three statistics of the tail, each judged against the capture peak (no
    noise reference) or against the same statistic of the noise-only capture's
    final window (noise reference):
      * RMS of the whole tail (revision 1);
      * peak |y| in the tail: an isolated late arrival that the RMS dilutes;
      * largest RMS over short windows of ``tail_window_samples``.
    Any one above its limit marks the capture truncated. Passing proves only
    that no response energy above these limits is present near the capture
    end; it cannot prove that nothing arrives after the capture ends."""
    frac = _threshold(tail_fraction, "tail_fraction", settings, _method)
    if not 0.0 < frac < 1.0:
        raise MeasurementError(errors.BAD_THRESHOLD, f"tail_fraction {frac} must be in (0, 1)")
    win = int(_threshold(None, "tail_window_samples", settings, _method))
    if win < 1:
        raise MeasurementError(errors.BAD_THRESHOLD, f"tail_window_samples {win} must be >= 1")
    nt = max(1, int(round(frac * y.size)))
    tail = y[-nt:]
    peak = float(np.max(np.abs(y)))
    t_rms = math.sqrt(float(np.mean(tail * tail)))
    t_peak = float(np.max(np.abs(tail)))
    t_win = _max_window_rms(tail, win)
    out: dict[str, Any] = {"tail_samples": nt, "tail_window_samples": min(win, nt),
                           "tail_rms_db_re_peak": _db(t_rms, peak), "tail_peak_db_re_peak": _db(t_peak, peak),
                           "tail_window_rms_max_db_re_peak": _db(t_win, peak),
                           "statement": "a finite capture cannot prove that no response arrives after its end"}
    failed = []
    if noise is not None:
        if not np.any(noise):
            raise MeasurementError(errors.BAD_ARGUMENT, "noise-only capture is silent; cannot use it as a reference")
        ntail = noise[-nt:]
        if not np.any(ntail):
            # Digital silence over the final window: no noise level to refer the tail to there. The capture-peak
            # rule below applies instead (the noise capture still serves the per-bin SNR mask).
            out["noise_reference_note"] = ("the noise capture is digitally silent over the final window; the "
                                           "capture-peak truncation rule was applied")
            noise = None
    if noise is not None:
        lim = _threshold(tail_above_noise_max_db, "tail_above_noise_max_db", settings)
        plim = _threshold(None, "tail_peak_above_noise_max_db", settings)
        n_rms = math.sqrt(float(np.mean(ntail * ntail)))
        n_peak = float(np.max(np.abs(ntail)))
        n_win = _max_window_rms(ntail, win)
        out.update({"noise_rms_db_re_peak": _db(n_rms, peak), "tail_re_noise_db": _db(t_rms, n_rms),
                    "tail_peak_re_noise_peak_db": _db(t_peak, n_peak),
                    "tail_window_rms_re_noise_window_rms_db": _db(t_win, n_win)})
        if out["tail_re_noise_db"] > lim:
            failed.append(f"tail RMS {out['tail_re_noise_db']:.1f} dB above the noise RMS (limit {lim:g})")
        if out["tail_peak_re_noise_peak_db"] > plim:
            failed.append(f"tail peak {out['tail_peak_re_noise_peak_db']:.1f} dB above the noise peak (limit {plim:g})")
        if out["tail_window_rms_re_noise_window_rms_db"] > lim:
            failed.append(f"short-window tail RMS {out['tail_window_rms_re_noise_window_rms_db']:.1f} dB above the "
                          f"noise (limit {lim:g})")
        out["rule"] = (f"tail RMS and short-window RMS <= noise RMS + {lim:g} dB; tail peak <= noise peak + "
                       f"{plim:g} dB (same final window of the noise capture)")
    else:
        lim = _threshold(tail_max_db, "capture_tail_max_db", settings)
        plim = _threshold(None, "capture_tail_peak_max_db", settings)
        if out["tail_rms_db_re_peak"] > lim:
            failed.append(f"tail RMS {out['tail_rms_db_re_peak']:.1f} dB re peak (limit {lim:g})")
        if out["tail_peak_db_re_peak"] > plim:
            failed.append(f"tail peak {out['tail_peak_db_re_peak']:.1f} dB re peak (limit {plim:g})")
        if out["tail_window_rms_max_db_re_peak"] > lim:
            failed.append(f"short-window tail RMS {out['tail_window_rms_max_db_re_peak']:.1f} dB re peak "
                          f"(limit {lim:g})")
        out["rule"] = (f"tail RMS and short-window RMS <= {lim:g} dB, tail peak <= {plim:g} dB re capture peak "
                       "(no noise reference supplied)")
    out["truncated"] = bool(failed)
    out["failed_criteria"] = failed
    return out


def validate_periodic_stimulus(x: Any, period: int, capture_length: int | None = None) -> np.ndarray:
    """Periodic stimulus contract (LAB-M2-004). ``x`` is either exactly one period
    (a template) or the complete played stream: a whole number of periods, each
    equal to the first within max_stimulus_period_deviation of the stimulus
    peak, and as long as the capture. Returns the one-period template.
    Violations are ERROR STIMULUS_NOT_PERIODIC or LENGTH_MISMATCH, so a malformed
    stimulus is never attributed to the device."""
    x = as_mono_float64(x, name="stimulus", min_length=1)
    P = int(period)
    if P < 4:
        raise MeasurementError(errors.BAD_ARGUMENT, f"period {P} must be >= 4 samples")
    if x.size < P:
        raise MeasurementError(errors.LENGTH_MISMATCH, f"stimulus ({x.size}) is shorter than one period ({P})",
                               actual=x.size, expected=P)
    if x.size == P:
        return x.copy()
    if x.size % P != 0:
        raise MeasurementError(errors.STIMULUS_NOT_PERIODIC,
                               f"stimulus length {x.size} is not a whole number of {P}-sample periods "
                               "(incomplete period or wrong period length)", actual=x.size, expected=P)
    if capture_length is not None and int(capture_length) != x.size:
        raise MeasurementError(errors.LENGTH_MISMATCH,
                               f"the stimulus stream ({x.size}) and the capture ({capture_length}) differ in length; "
                               "supply the played stream and its full capture, or a one-period template",
                               actual=int(capture_length), expected=x.size)
    lim = float(_validity("max_stimulus_period_deviation"))
    per = x.reshape(-1, P)
    peak = float(np.max(np.abs(x)))
    dev = float(np.max(np.abs(per - per[0]))) / peak if peak > 0 else math.inf
    if not dev <= lim:
        worst = int(np.argmax(np.max(np.abs(per - per[0]), axis=1)))
        raise MeasurementError(errors.STIMULUS_NOT_PERIODIC,
                               f"stimulus period {worst} differs from period 0 by {dev:.3g} of the stimulus peak "
                               f"(limit {lim:g}): the supplied stimulus is not periodic with period {P} (wrong period, "
                               "or inconsistent amplitude or phase between periods)", deviation=dev, limit=lim,
                               period_index=worst)
    return per[0].copy()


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
    # Revision 2 (LAB-M2-001): N >= 4 max(len x, len y) puts the whole capture window [-len x, len y) inside the
    # phase-difference representative range [-N/4, N/4), so both group-delay methods are absolute by default.
    N = next_pow2(max(need, 4 * max(x.size, y.size))) if n_fft is None else int(n_fft)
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
                               "response energy is present near the end of the capture: "
                               + "; ".join(diag["tail"]["failed_criteria"]) + " (" + diag["tail"]["rule"] + ")",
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
    # Capture-length convergence (LAB-M2-007): how much H changes when the final tail is removed.
    nt = int(diag["tail"]["tail_samples"])
    yt = y.copy()
    yt[-nt:] = 0.0
    dY = Y - np.fft.rfft(yt, N)
    mv = (reasons == VALID) | (reasons == RESPONSE_NULL)
    href = float(np.max(np.abs(H[mv]))) if np.any(mv) else 0.0
    diag["capture_convergence_rel"] = (float(np.max(np.abs(dY[mv] / X[mv]))) / href) if href > 0 else None
    diag["capture_convergence_note"] = ("max |H(full) - H(capture without its final tail)| / max |H| on valid bins; "
                                        "a small value supports, but cannot prove, a complete capture")
    return TransferEstimate("aperiodic-division", fs, N, H, reasons, exc_db, settings, diag,
                            stimulus_spectrum=X, response_spectrum=Y, time_window=(-int(x.size), int(y.size)),
                            noise_spectrum=Nn if nz is not None else None)


def estimate_periodic(x_period: Any, y: Any, fs: float, *, capture_fs: float | None = None,
                      warmup_periods: int | None = None, excitation_threshold_db: float | None = None,
                      response_null_db: float | None = None, min_valid_bins: int | None = None,
                      max_period_deviation_db: float | None = None, noise: Any = None,
                      min_snr_db: float | None = None, strict: bool = True) -> TransferEstimate:
    """Periodic steady-state estimate. Revision 2: per-bin period consistency
    (bins whose RMS deviation across periods exceeds max_period_deviation_db
    relative to max(|Ybar_k|, the response-null floor) are masked
    ``non_stationary``; the global RMS check remains an ERROR), and an optional
    noise-only capture (same length) giving a per-bin SNR mask against the
    noise power of the period mean, mean_p |N_p|^2 / M."""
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
    nz = None
    if noise is not None:
        nz = as_mono_float64(noise, name="noise capture", min_length=2)
        if nz.size != y.size:
            raise MeasurementError(errors.LENGTH_MISMATCH, "noise capture length must equal the capture length",
                                   actual=nz.size, expected=y.size)
    seg = y[W * P:].reshape(M, P)
    ybar = seg.mean(axis=0)
    rms_mean = math.sqrt(float(np.mean(ybar * ybar)))
    dev = [math.sqrt(float(np.mean((s - ybar) ** 2))) for s in seg]
    mdev = max(dev)
    # Global period consistency (LAB-M2-012): three distinct states.
    if rms_mean > 0.0:
        state = "nonzero_mean"                    # ordinary: deviation relative to the mean period
        dev_db = 20.0 * math.log10(mdev / rms_mean) if mdev > 0.0 else -math.inf
    elif mdev > 0.0:
        state = "zero_mean_with_variation"        # the analysed periods cancel: not a periodic steady state
        dev_db = math.inf
    else:
        state = "silent"                          # every analysed period is exactly zero: nothing to assess
        dev_db = None
    diag: dict[str, Any] = {"periods_analysed": M, "warmup_periods": W, "period_samples": P,
                            "max_period_deviation_db": dev_db,
                            "stationarity": {"global_state": state, "mean_period_rms": rms_mean,
                                             "max_period_deviation_rms": mdev,
                                             "note": {"nonzero_mean": "deviation relative to the mean period",
                                                      "zero_mean_with_variation": "the analysed periods cancel: "
                                                      "their mean is zero while each period carries signal",
                                                      "silent": "every analysed period is exactly zero: "
                                                      "stationarity is not assessable"}[state]}}
    if strict and dev_db is not None and dev_db > dev_lim:
        what = (f"analysed periods differ by {dev_db:.1f} dB re the mean (limit {dev_lim} dB)" if math.isfinite(dev_db)
                else "the analysed periods cancel (zero mean) while each period carries signal")
        raise MeasurementError(errors.NON_STATIONARY,
                               f"{what}: the capture is not in a periodic steady state (time variance, clock offset, "
                               "unsettled response or excessive noise)", max_period_deviation_db=dev_db,
                               limit_db=dev_lim, global_state=state)
    X = np.fft.rfft(xp)
    Ys = np.fft.rfft(seg, axis=1)
    Y = Ys.mean(axis=0)
    exc_db, excited = _excitation(X, thr)
    reasons = np.where(excited, VALID, NOT_EXCITED).astype(np.uint8)
    # Per-bin period consistency (LAB-M2-003). The reference level is |Ybar_k|, floored at the response-null
    # level of the strongest excited bin, so rounding-level variation in a null is not called non-stationary.
    exc_idx = reasons == VALID
    ymax = float(np.max(np.abs(Y[exc_idx]))) if np.any(exc_idx) else 0.0
    floor = ymax * 10.0 ** (null_db / 20.0)
    bin_dev = np.sqrt(np.mean(np.abs(Ys - Y) ** 2, axis=0))
    ref = np.maximum(np.abs(Y), floor)
    # Same three states per bin as globally (LAB-M2-012): ref > 0 -> ratio; ref = 0 with variation -> +inf
    # (non-stationary); ref = 0 and no variation -> silent bin, not assessable.
    silent_bin = exc_idx & (ref == 0.0) & (bin_dev == 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        bin_dev_db = np.where(ref > 0.0, 20.0 * np.log10(bin_dev / np.where(ref > 0.0, ref, 1.0)),
                              np.where(bin_dev > 0.0, np.inf, np.nan))
    bad = exc_idx & (bin_dev_db > dev_lim)
    reasons[bad] = NON_STATIONARY
    below_floor = exc_idx & (np.abs(Y) < floor)
    assessable = exc_idx & ~bad & ~np.isnan(bin_dev_db)      # -inf (no variation at all) is assessable
    diag["per_bin_stationarity"] = {
        "bins_non_stationary": int(np.count_nonzero(bad)),
        "bins_at_null_floor": int(np.count_nonzero(below_floor & ~bad)),
        "bins_silent": int(np.count_nonzero(silent_bin)),
        "max_bin_deviation_db_on_valid": float(np.max(bin_dev_db[assessable])) if np.any(assessable) else None,
        "limit_db": dev_lim, "periods_analysed": M,
        "evidence": (f"evaluated per bin over {M} analysed periods; variation slower than the analysed span or "
                     "identical in every analysed period cannot be detected; bins at the null floor are not "
                     "assessable (their variation is below the floor)")}
    Nbar = None
    if nz is not None:
        snr_min = _threshold(min_snr_db, "min_snr_db", settings)
        Ns = np.fft.rfft(nz[W * P:].reshape(M, P), axis=1)
        Nbar = Ns.mean(axis=0)
        noise_mean_power = np.mean(np.abs(Ns) ** 2, axis=0) / M
        with np.errstate(divide="ignore", invalid="ignore"):
            snr = 10.0 * np.log10(np.abs(Y) ** 2 / noise_mean_power)
        reasons[(reasons == VALID) & ~(snr >= snr_min)] = LOW_SNR
        diag["snr_db_median_valid"] = float(np.median(snr[reasons == VALID])) if np.any(reasons == VALID) else None
        diag["noise_reference"] = "per-bin SNR of the period mean against mean_p |N_p|^2 / M"
    H = np.full(X.size, np.nan + 1j * np.nan)
    ok = reasons == VALID
    H[ok] = Y[ok] / X[ok]
    _response_null(H, reasons, null_db)
    _require_valid_bins(reasons, minb)
    return TransferEstimate("periodic", fs, P, H, reasons, exc_db, settings, diag,
                            stimulus_spectrum=X, response_spectrum=Y, period=P, noise_spectrum=Nbar)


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
    est = TransferEstimate("h1", fs, L, H, reasons, exc_db, settings, diag, coherence=coh, H_alternative=H2,
                           period=L)
    return est
