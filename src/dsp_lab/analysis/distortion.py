"""Harmonic distortion (DSP-005) and THD+N (DSP-006).

Method (revision 1):
* f0 is the INFERRED fundamental from :func:`dsp_lab.analysis.fundamental.infer_fundamental`
  (LAB-M1-001), not the dominant spectral component: a signal whose 2nd or 3rd
  harmonic is the strongest component is analysed relative to its true
  fundamental (THD may exceed 100 %). An ambiguous inference is an ERROR
  (AMBIGUOUS_FUNDAMENTAL) unless resolved with ``f0_hint``; an absent
  fundamental (missing-fundamental signal) is an ERROR (NO_FUNDAMENTAL)
  because THD is undefined without a fundamental. f0 is then refined by a
  Hann-weighted joint fit of fundamental + all counted harmonics.
* Harmonic amplitudes A_k from one Hann-weighted linear least-squares fit of
  DC plus harmonics k = 1..K at the fixed f0, where K counts harmonics with
  k*f0 <= band upper edge and k*f0 < Fs/2 (capped by ``max_harmonic``).
  Coherent sampling is not required. Hann weighting keeps leakage from other
  tones out of the harmonic amplitudes (development finding F2).
* THD = sqrt(sum_{k=2..K} A_k^2) / A_1   (ratio of RMS values).
* THD+N = RMS of everything except the fundamental within the band, divided
  by the fundamental RMS A_1/sqrt(2) (MEASUREMENT_MATHEMATICS.md). Computed
  as sqrt(sum_{k=2..K} A_k^2/2 + P_band(r)) / (A_1/sqrt(2)), where
  r = x - (fitted DC + all K fitted harmonics) and P_band is the Hann-window
  one-sided PSD of r integrated over [band_lo, band_hi] Hz. Counting the
  in-band harmonics from the fit avoids the partial counting of a harmonic
  that sits within one window main lobe of a band edge (development finding
  F3); components of r (noise, non-harmonic tones) within ~2 bins of a band
  edge are still counted partially.

Order limit (LAB-M1-005): THD is LIMITED-ORDER THD over orders 2..K. When the
cap ``max_harmonic`` excludes in-band orders, the result says so explicitly
(``thd_is_order_limited``, ``thd_scope``, ``harmonics_in_band``,
``harmonics_excluded_by_cap``) and reports a spectral estimate of the power in
the excluded orders (Hann PSD of the fit remainder integrated over +/-3 bins
around each excluded k*f0, never overlapping the neighbouring order) and the
derived ``thd_full_band_estimate_ratio``. THD+N is always full-order within
the band: excluded harmonics remain in the remainder and are band-integrated.

Harmonics above the band or Nyquist are not counted in THD; their aliases,
if any, fall wherever they fold and are counted only in THD+N if in band.
Alias identification is M2 scope.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Any

from dsp_lab import errors
from dsp_lab.analysis.frequency import fit_at_frequency, fit_weights, refine_frequency
from dsp_lab.analysis.fundamental import infer_fundamental
from dsp_lab.analysis.spectrum import DEFAULT_EDGE_MODE, band_power, power_spectral_density
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "distortion.harmonic-ls"
METHOD_REVISION = 1
DEFAULT_BAND = (20.0, 20000.0)
DEFAULT_MAX_HARMONIC = 50
THDN_WINDOW = "hann"
FIT_WEIGHTING = "hann"
EDGE_REL_TOL = 1e-9
EXCLUDED_ORDER_HALF_WIDTH_BINS = 3


@dataclass(frozen=True)
class HarmonicLevel:
    order: int
    frequency_hz: float
    amplitude: float
    level_dbc: float | None  # None when amplitude is exactly 0 (-inf dBc)


@dataclass(frozen=True)
class DistortionResult:
    fundamental_hz: float
    fundamental_amplitude: float
    fundamental_rms: float
    harmonics: list[HarmonicLevel]
    harmonics_counted: int
    harmonics_excluded_by_cap: int
    thd_ratio: float
    thd_percent: float
    thd_db: float
    thdn_ratio: float
    thdn_percent: float
    thdn_db: float
    band_hz: tuple[float, float]
    thd_scope: str
    thd_order_limit: int
    harmonics_in_band: int
    thd_is_order_limited: bool
    excluded_harmonics_power_ratio: float
    excluded_harmonics_estimate_method: str
    thd_full_band_estimate_ratio: float
    thd_full_band_estimate_db: float
    fundamental_status: str
    fundamental_presence: str
    strongest_harmonic_order: int
    band_edge_mode: str
    fit_diagnostics: dict
    fundamental_inference: dict
    remainder_band_power: float
    fit_weighting: str
    residual_window: str
    sample_rate: float
    samples: int
    method: str = METHOD_ID
    method_revision: int = METHOD_REVISION

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["band_hz"] = list(self.band_hz)
        return d


def _ratio_db(r: float) -> float:
    return -math.inf if r == 0.0 else 20.0 * math.log10(r)


def thd_from_amplitudes(amplitudes: tuple[float, ...]) -> float:
    """sqrt(sum_{k>=2} A_k^2) / A_1 (peak amplitudes; ratio of RMS values)."""
    return math.sqrt(math.fsum(v * v for v in amplitudes[1:])) / amplitudes[0]


def thdn_from_parts(amplitudes: tuple[float, ...], remainder_band_power: float) -> float:
    """sqrt(sum_{k>=2} A_k^2/2 + P_rest) / (A_1/sqrt(2))."""
    harm_power = math.fsum(v * v for v in amplitudes[1:]) / 2.0
    return math.sqrt(harm_power + remainder_band_power) / (amplitudes[0] / math.sqrt(2.0))


def measure_distortion(
    x: Any,
    fs: float,
    *,
    band: tuple[float, float] | None = None,
    f0_hint: float | None = None,
    max_harmonic: int = DEFAULT_MAX_HARMONIC,
    edge_mode: str = DEFAULT_EDGE_MODE,
) -> DistortionResult:
    fs = require_sample_rate(fs)
    a = as_mono_float64(x, min_length=64)
    lo, hi = band if band is not None else (DEFAULT_BAND[0], min(DEFAULT_BAND[1], fs / 2.0))
    if not (math.isfinite(lo) and math.isfinite(hi) and 0.0 <= lo < hi <= fs / 2.0):
        raise MeasurementError(errors.BAD_ARGUMENT, f"band [{lo}, {hi}] Hz must satisfy 0 <= lo < hi <= Fs/2")
    if not (isinstance(max_harmonic, int) and max_harmonic >= 2):
        raise MeasurementError(errors.BAD_ARGUMENT, f"max_harmonic must be an integer >= 2, got {max_harmonic!r}")

    # Stage 1: infer the fundamental from the harmonic structure (not the dominant peak).
    fund = infer_fundamental(a, fs, f0_hint=f0_hint, f_min=0.0, weighting=FIT_WEIGHTING)
    if fund.status == "ambiguous":
        raise MeasurementError(
            errors.AMBIGUOUS_FUNDAMENTAL,
            f"fundamental is ambiguous: {fund.fundamental_hz:.6g} Hz vs "
            + ", ".join(f"{alt['frequency_hz']:.6g} Hz" for alt in fund.alternatives)
            + "; supply a fundamental hint",
            selected_hz=fund.fundamental_hz, alternatives=fund.alternatives)
    if fund.presence == "missing":
        raise MeasurementError(
            errors.NO_FUNDAMENTAL,
            f"fundamental {fund.fundamental_hz:.6g} Hz is absent (missing-fundamental signal, level "
            f"{fund.fundamental_level_db_re_strongest} dB re strongest harmonic); THD is undefined",
            inferred_fundamental_hz=fund.fundamental_hz)
    f0 = fund.fundamental_hz
    if not (lo <= f0 <= hi):
        raise MeasurementError(errors.OUT_OF_BAND, f"fundamental {f0:.6g} Hz outside band [{lo}, {hi}] Hz",
                               fundamental_hz=f0)

    # Edge-inclusive band test with a 1e-9 relative allowance, so a harmonic that
    # lies exactly on the band edge is not dropped because f0 is estimated a few
    # ulp high (development finding F6). Harmonics at or within 1e-9 of Nyquist
    # are excluded (their sine column vanishes).
    k_band = 1
    while (k_band + 1) * f0 <= hi * (1.0 + EDGE_REL_TOL) and (k_band + 1) * f0 < (fs / 2.0) * (1.0 - EDGE_REL_TOL):
        k_band += 1
    k_used = min(k_band, max_harmonic)
    w = fit_weights(FIT_WEIGHTING, a.size)
    # Stage 2: joint fundamental + counted harmonics fit (f0 is already accurate to
    # far better than the +/-0.25/K bin search window).
    if k_used > 1:
        f0, _ = refine_frequency(a, fs, f0, k_used, w, 0.25 / k_used)
    fit, coef, rest = fit_at_frequency(a, fs, f0, k_used, w)

    a1 = fit.amplitudes[0]
    if a1 <= 0.0:
        raise MeasurementError(errors.NO_FUNDAMENTAL, "fitted fundamental amplitude is zero")
    harmonics = []
    for k, amp in enumerate(fit.amplitudes, start=1):
        harmonics.append(HarmonicLevel(order=k, frequency_hz=k * f0, amplitude=amp,
                                       level_dbc=None if amp == 0.0 else 20.0 * math.log10(amp / a1)))
    thd = thd_from_amplitudes(fit.amplitudes)

    # THD+N: fitted in-band harmonics plus band-integrated remainder.
    psd = power_spectral_density(rest, fs, THDN_WINDOW)
    p_rest = band_power(psd, lo, hi, edge=edge_mode)
    fund_rms = a1 / math.sqrt(2.0)
    thdn = thdn_from_parts(fit.amplitudes, p_rest)

    # Orders excluded by the cap: spectral estimate of their power (LAB-M1-005).
    excluded_power = 0.0
    df = fs / a.size
    half = min(EXCLUDED_ORDER_HALF_WIDTH_BINS, max(0, int((f0 / df - 1.0) // 2)))
    for k in range(k_used + 1, k_band + 1):
        kc = int(round(k * f0 / df))
        lo_b, hi_b = max(kc - half, 0), min(kc + half, psd.values.size - 1)
        excluded_power += float(sum(psd.values[lo_b:hi_b + 1])) * df
    excluded_ratio = excluded_power / (fund_rms * fund_rms)
    thd_full = math.sqrt(thd * thd + excluded_ratio)
    limited = k_band > k_used

    return DistortionResult(
        fundamental_hz=f0,
        fundamental_amplitude=a1,
        fundamental_rms=fund_rms,
        harmonics=harmonics,
        harmonics_counted=k_used - 1,
        harmonics_excluded_by_cap=k_band - k_used,
        thd_ratio=thd,
        thd_percent=100.0 * thd,
        thd_db=_ratio_db(thd),
        thdn_ratio=thdn,
        thdn_percent=100.0 * thdn,
        thdn_db=_ratio_db(thdn),
        band_hz=(float(lo), float(hi)),
        thd_scope=(f"orders 2..{k_used} of {k_band} in-band orders" + (f" (limited by max_harmonic={max_harmonic})"
                                                                         if limited else " (all in-band orders)")),
        thd_order_limit=k_used,
        harmonics_in_band=k_band - 1,
        thd_is_order_limited=limited,
        excluded_harmonics_power_ratio=excluded_ratio,
        excluded_harmonics_estimate_method=(f"Hann PSD of fit remainder integrated over +/-{half} bins around "
                                            f"each excluded order" if limited else "none excluded"),
        thd_full_band_estimate_ratio=thd_full,
        thd_full_band_estimate_db=_ratio_db(thd_full),
        fundamental_status=fund.status,
        fundamental_presence=fund.presence,
        strongest_harmonic_order=fund.strongest_harmonic_order,
        band_edge_mode=edge_mode,
        fit_diagnostics=fit.diagnostics.to_dict() if fit.diagnostics else {},
        fundamental_inference={k: v for k, v in fund.to_dict().items() if k not in ("parameters",)},
        remainder_band_power=p_rest,
        fit_weighting=FIT_WEIGHTING,
        residual_window=THDN_WINDOW,
        sample_rate=fs,
        samples=int(a.size),
    )
