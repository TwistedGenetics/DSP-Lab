"""Frequency and pitch measurement (DSP-012).

Method (revision 1):
1. Coarse estimate: mean-removed, 4-term Blackman-Harris amplitude spectrum;
   largest bin in the search band; parabolic interpolation of the log
   magnitude over the peak bin and its neighbours.
2. Gate: the tone fitted at the coarse frequency must carry at least
   ``min_power_fraction`` of the AC power, otherwise NO_FUNDAMENTAL (ERROR).
3. Refinement: weighted least-squares sinusoid fit by variable projection.
   For a trial frequency f the model c0 + sum_k a_k cos(k theta) + b_k sin(k theta),
   theta = 2 pi f n / Fs, is solved linearly with sample weights w[n]; the
   weighted residual sum of squares is minimised over f with bounded Brent
   search within +/-0.5 FFT bin of the coarse estimate.
   * weighting="hann" (default): periodic Hann weights. Leakage from other
     components decays ~18 dB/octave instead of ~6 dB/octave, so harmonics
     and other tones do not bias the estimate (see development finding F1 in
     docs/reports/M1_COMPLETION_REPORT.md). Costs some efficiency in white
     noise (variance inflation, quantified in LAB-FRQ-004).
   * weighting="none": classical unweighted four-parameter sine fit (IEEE Std
     1057 style), the maximum-likelihood estimator for one tone in white
     Gaussian noise, but biased by strong harmonics/interferers (rectangular
     leakage).

Scope: ``estimate_frequency`` returns the frequency of the DOMINANT
sinusoidal component (largest spectral peak). That is not necessarily the
musical fundamental: when the 2nd or 3rd harmonic is the strongest component
it returns that harmonic. Use :mod:`dsp_lab.analysis.fundamental` for the
inferred fundamental (LAB-M1-001). Cents = 1200 * log2(f / f_ref).

Model validity (LAB-M1-003): every least-squares fit checks the observation
count N >= p (p = 2K+1 coefficients for K harmonics), the effective number of
weighted observations N_eff = (sum w)^2 / sum w^2 >= 2p, the numerical rank
(LAPACK gelsy) and, for the final fit, the 2-norm condition number of the
weighted design matrix with columns scaled to their nominal norms (<= 1e6). Violations raise
UNDERDETERMINED, INSUFFICIENT_OBSERVATIONS, RANK_DEFICIENT or ILL_CONDITIONED.
The limits (2 and 1e6), the dominant-tone power gate (0.1) and the default
fit weighting are read from the active measurement configuration
(dsp_lab.config, LAB-M1-012) at call time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field
from typing import Any

import numpy as np
import scipy.linalg
import scipy.optimize

from dsp_lab import config, errors
from dsp_lab.analysis.spectrum import amplitude_spectrum
from dsp_lab.analysis.validation import as_mono_float64, require_sample_rate
from dsp_lab.errors import MeasurementError

METHOD_ID = "frequency.weighted-vp-sine-fit"
METHOD_REVISION = 1
WEIGHTINGS = ("hann", "none")

MIN_SAMPLES = 64
COARSE_WINDOW = "blackman-harris-4"
COARSE_GUARD_BINS = 4  # BH4 main-lobe half width; DC lobe is excluded below this


def cond_max() -> float:
    """Conditioning limit (measurement_validity.harmonic_fit.max_condition_number,
    1e6 in configuration 1.0.0): with float64 the relative coefficient error is
    bounded by roughly cond * eps (~2e-10 at 1e6), consistent with the lab's
    1e-9 floors."""
    return float(config.active().validity("harmonic_fit", "max_condition_number"))


def min_effective_obs_factor() -> float:
    """Weighted observations must be at least this multiple of the coefficient
    count (measurement_validity.harmonic_fit.min_effective_observation_factor,
    2 in configuration 1.0.0), leaving at least as many residual degrees of
    freedom as parameters."""
    return float(config.active().validity("harmonic_fit", "min_effective_observation_factor"))


def default_weighting() -> str:
    return str(config.active().method("harmonic_fit", "weighting"))

NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def _phase_cycles(n: int, f: float, fs: float) -> np.ndarray:
    """f*n/fs reduced to [0, 1) cycles."""
    c = (f / fs) * np.arange(n, dtype=np.float64)
    return c - np.floor(c)


def _orders(n_harmonics_or_orders: Any) -> tuple[int, ...]:
    if isinstance(n_harmonics_or_orders, (int, np.integer)):
        return tuple(range(1, int(n_harmonics_or_orders) + 1))
    orders = tuple(int(k) for k in n_harmonics_or_orders)
    if not orders or min(orders) < 1 or len(set(orders)) != len(orders):
        raise MeasurementError(errors.BAD_ARGUMENT, f"harmonic orders must be distinct integers >= 1, got {orders}")
    return orders


def harmonic_design_matrix(n: int, f: float, fs: float, n_harmonics: Any) -> np.ndarray:
    """Columns: [1, cos(k1 theta), sin(k1 theta), cos(k2 theta), sin(k2 theta), ...]
    for harmonic orders 1..K (int) or an explicit sequence of orders."""
    base = (f / fs) * np.arange(n, dtype=np.float64)
    cols = [np.ones(n)]
    for k in _orders(n_harmonics):
        c = k * base
        theta = 2.0 * np.pi * (c - np.floor(c))
        cols.append(np.cos(theta))
        cols.append(np.sin(theta))
    return np.column_stack(cols)


def _design_fast(n: int, f: float, fs: float, orders: tuple[int, ...]) -> np.ndarray:
    """Same columns as harmonic_design_matrix, generated with the angle-addition
    recurrence (rounding error grows with k). Used only inside
    the frequency search; final fits use the exactly reduced matrix. Measured
    difference from the exact matrix: 1.5e-12 at K = 50, N = 65536."""
    base = (f / fs) * np.arange(n, dtype=np.float64)
    theta = 2.0 * np.pi * (base - np.floor(base))
    c1, s1 = np.cos(theta), np.sin(theta)
    kmax = max(orders)
    want = set(orders)
    cols = [np.ones(n)]
    ck, sk = c1.copy(), s1.copy()
    for k in range(1, kmax + 1):
        if k > 1:
            ck, sk = ck * c1 - sk * s1, sk * c1 + ck * s1
        if k in want:
            cols.append(ck.copy())
            cols.append(sk.copy())
    # columns must follow the order of ``orders``
    if list(orders) != sorted(orders):
        idx = {k: i for i, k in enumerate(sorted(orders))}
        reordered = [cols[0]]
        for k in orders:
            reordered += [cols[1 + 2 * idx[k]], cols[2 + 2 * idx[k]]]
        cols = reordered
    return np.column_stack(cols)


def _wrss_fast(A: np.ndarray, x: np.ndarray, weights: np.ndarray | None) -> float:
    """Weighted RSS via Cholesky normal equations with an explicitly computed
    residual (no cancellation); falls back to the checked QR path if the Gram
    matrix is not numerically positive definite."""
    n, p = A.shape
    check_observations(n, p, weights)
    B = A if weights is None else A * np.sqrt(weights)[:, None]
    xb = x if weights is None else x * np.sqrt(weights)
    try:
        cf = scipy.linalg.cho_factor(B.T @ B, check_finite=False)
        c = scipy.linalg.cho_solve(cf, B.T @ xb, check_finite=False)
    except np.linalg.LinAlgError:
        return _solve_checked(A, x, weights, full_check=False)[2]
    r = x - A @ c
    return float(r @ r) if weights is None else float(np.sum(weights * r * r))


def fit_weights(weighting: str, n: int) -> np.ndarray | None:
    """Sample weights for the least-squares fit (None = unweighted)."""
    if weighting == "none":
        return None
    if weighting == "hann":
        k = np.arange(n, dtype=np.int64)
        return 0.5 - 0.5 * np.cos(2.0 * np.pi * k.astype(np.float64) / n)
    raise MeasurementError(errors.BAD_ARGUMENT, f"unknown weighting {weighting!r}; choose from {WEIGHTINGS}")


def effective_observations(n: int, weights: np.ndarray | None) -> float:
    """Kish effective sample size (sum w)^2 / sum w^2; equals N when unweighted."""
    if weights is None:
        return float(n)
    s1 = float(np.sum(weights))
    s2 = float(np.sum(weights * weights))
    return 0.0 if s2 == 0.0 else s1 * s1 / s2


@dataclass(frozen=True)
class FitDiagnostics:
    observations: int
    effective_observations: float
    parameters: int
    rank: int
    condition_number: float | None  # None when not evaluated (inner search iterations)
    condition_limit: float
    min_effective_obs_factor: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def check_observations(n: int, p: int, weights: np.ndarray | None) -> float:
    """Raise if the model cannot be identified from the data (before solving)."""
    if n < p:
        raise MeasurementError(errors.UNDERDETERMINED,
                               f"{p} model coefficients but only {n} samples (needs N >= 2K+1)",
                               observations=n, parameters=p)
    n_eff = effective_observations(n, weights)
    factor = min_effective_obs_factor()
    if n_eff < factor * p:
        raise MeasurementError(errors.INSUFFICIENT_OBSERVATIONS,
                               f"{n_eff:.1f} effective weighted observations < {factor:g} x {p} coefficients",
                               observations=n, effective_observations=n_eff, parameters=p,
                               min_effective_obs_factor=factor)
    return n_eff


def condition_number(A: np.ndarray, weights: np.ndarray | None) -> float:
    """2-norm condition number of the weighted design matrix after scaling each
    column by its NOMINAL norm (sqrt(sum w) for the DC column, sqrt(sum w / 2)
    for a unit sinusoid), computed from the Gram eigenvalues:
    cond = sqrt(lambda_max / lambda_min). Nominal (not actual) scaling keeps a
    numerically null column - e.g. a sine column at exactly Nyquist, whose
    samples are sin(pi n) ~ 1e-16 - visible as a huge condition number; a well
    separated harmonic design gives cond ~ 1. Values above ~1e8 are lower bounds
    (Gram eigenvalues lose precision)."""
    B = A if weights is None else A * np.sqrt(weights)[:, None]
    s_w = float(A.shape[0]) if weights is None else float(np.sum(weights))
    if s_w <= 0.0:
        return math.inf
    scale = np.full(A.shape[1], math.sqrt(s_w / 2.0))
    scale[0] = math.sqrt(s_w)
    B = B / scale
    ev = np.linalg.eigvalsh(B.T @ B)
    lo, hi = float(ev[0]), float(ev[-1])
    if lo <= 0.0 or hi <= 0.0:
        return math.inf
    return math.sqrt(hi / lo)


def _lstsq(A: np.ndarray, x: np.ndarray, weights: np.ndarray | None) -> tuple[np.ndarray, np.ndarray, float, int]:
    """Returns (coefficients, unweighted residual x - A c, weighted RSS, numerical rank)."""
    if weights is None:
        coef, _, rank, _ = scipy.linalg.lstsq(A, x, lapack_driver="gelsy", check_finite=False)
        resid = x - A @ coef
        return coef, resid, float(resid @ resid), int(rank)
    sw = np.sqrt(weights)
    coef, _, rank, _ = scipy.linalg.lstsq(A * sw[:, None], x * sw, lapack_driver="gelsy", check_finite=False)
    resid = x - A @ coef
    return coef, resid, float(np.sum(weights * resid * resid)), int(rank)


def _solve_checked(A: np.ndarray, x: np.ndarray, weights: np.ndarray | None, *, full_check: bool
                   ) -> tuple[np.ndarray, np.ndarray, float, FitDiagnostics]:
    n, p = A.shape
    n_eff = check_observations(n, p, weights)
    coef, resid, wrss, rank = _lstsq(A, x, weights)
    if rank < p:
        raise MeasurementError(errors.RANK_DEFICIENT, f"design matrix rank {rank} < {p} coefficients",
                               rank=rank, parameters=p)
    cond = None
    limit = cond_max()
    if full_check:
        cond = condition_number(A, weights)
        if not cond <= limit:
            raise MeasurementError(errors.ILL_CONDITIONED,
                                   f"design matrix condition number {cond:.3g} exceeds {limit:g}",
                                   condition_number=cond if math.isfinite(cond) else None, parameters=p,
                                   condition_limit=limit)
    return coef, resid, wrss, FitDiagnostics(n, n_eff, p, rank, cond, limit, min_effective_obs_factor())


@dataclass(frozen=True)
class HarmonicFit:
    f0_hz: float
    dc: float
    amplitudes: tuple[float, ...]   # peak amplitude per order, in ``orders`` order
    phases_rad: tuple[float, ...]   # sine-phase convention: A sin(k theta + phi)
    residual_rms: float
    n_harmonics: int
    orders: tuple[int, ...] = ()
    diagnostics: FitDiagnostics | None = None


def fit_at_frequency(x: np.ndarray, fs: float, f0: float, n_harmonics: Any,
                     weights: np.ndarray | None = None, *, full_check: bool = True
                     ) -> tuple[HarmonicFit, np.ndarray, np.ndarray]:
    """(Weighted) linear LS fit of DC + harmonics at a fixed fundamental, with
    identifiability and conditioning checks. ``n_harmonics`` is K (orders 1..K)
    or an explicit sequence of orders. Returns (fit, coef, unweighted residual)."""
    x = np.asarray(x, dtype=np.float64)
    orders = _orders(n_harmonics)
    A = harmonic_design_matrix(x.size, f0, fs, orders)
    coef, resid, _, diag = _solve_checked(A, x, weights, full_check=full_check)
    a = coef[1::2]
    b = coef[2::2]
    fit = HarmonicFit(
        f0_hz=float(f0),
        dc=float(coef[0]),
        amplitudes=tuple(float(v) for v in np.hypot(a, b)),
        phases_rad=tuple(float(v) for v in np.arctan2(a, b)),
        residual_rms=float(np.sqrt(np.mean(resid * resid))),
        n_harmonics=len(orders),
        orders=orders,
        diagnostics=diag,
    )
    return fit, coef, resid


def refine_frequency(x: np.ndarray, fs: float, f_init: float, n_harmonics: Any, weights: np.ndarray | None,
                     bound_bins: float) -> tuple[float, int]:
    """Minimise the weighted RSS of the harmonic model over f in
    f_init +/- bound_bins * Fs/N (bounded Brent, xatol 1e-10 bin)."""
    n = x.size
    df = fs / n
    orders = _orders(n_harmonics)

    def wrss(u: float) -> float:
        return _wrss_fast(_design_fast(n, f_init + u * df, fs, orders), x, weights)

    res = scipy.optimize.minimize_scalar(wrss, bounds=(-bound_bins, bound_bins), method="bounded",
                                         options={"xatol": 1e-10, "maxiter": 200})
    if not res.success:
        raise MeasurementError(errors.REFINEMENT_FAILED, f"frequency refinement did not converge: {res.message}")
    if abs(float(res.x)) > 0.998 * bound_bins:
        raise MeasurementError(errors.REFINEMENT_FAILED,
                               f"refined frequency hit the +/-{bound_bins:.3g} bin search bound; estimate is not reliable",
                               initial_hz=f_init, refined_hz=f_init + float(res.x) * df)
    return f_init + float(res.x) * df, int(res.nfev)


def coarse_frequency(x: np.ndarray, fs: float, f_min: float | None = None, f_max: float | None = None) -> tuple[float, float]:
    """Interpolated BH4 FFT peak. Returns (frequency_hz, bin_width_hz)."""
    spec = amplitude_spectrum(x - np.mean(x), fs, COARSE_WINDOW)
    df = spec.bin_width_hz
    lo = COARSE_GUARD_BINS * df if f_min is None else max(f_min, COARSE_GUARD_BINS * df)
    hi = fs / 2.0 if f_max is None else min(f_max, fs / 2.0)
    f = spec.frequencies_hz
    idx = np.flatnonzero((f >= lo) & (f <= hi))
    if idx.size == 0:
        raise MeasurementError(errors.OUT_OF_BAND, f"search band [{lo:.6g}, {hi:.6g}] Hz contains no usable FFT bins",
                               f_min=lo, f_max=hi, bin_width_hz=df)
    mags = spec.values
    k = int(idx[np.argmax(mags[idx])])
    if mags[k] <= 0.0:
        raise MeasurementError(errors.NO_FUNDAMENTAL, "spectrum is zero in the search band (silence?)")
    if 0 < k < mags.size - 1 and mags[k - 1] > 0 and mags[k + 1] > 0:
        al, be, ga = np.log(mags[k - 1]), np.log(mags[k]), np.log(mags[k + 1])
        denom = al - 2.0 * be + ga
        delta = 0.5 * (al - ga) / denom if denom != 0 else 0.0
        delta = float(np.clip(delta, -0.5, 0.5))
    else:
        delta = 0.0
    return (k + delta) * df, df


@dataclass(frozen=True)
class FrequencyResult:
    frequency_hz: float
    amplitude: float
    phase_rad: float
    dc: float
    coarse_frequency_hz: float
    residual_rms: float
    fit_snr_db: float | None
    power_fraction: float
    search_iterations: int
    harmonics_in_model: int
    weighting: str
    sample_rate: float
    samples: int
    fit_diagnostics: dict = field(default_factory=dict)
    method: str = METHOD_ID
    method_revision: int = METHOD_REVISION
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def estimate_frequency(
    x: Any,
    fs: float,
    *,
    f_min: float | None = None,
    f_max: float | None = None,
    f0_hint: float | None = None,
    min_power_fraction: float | None = None,
    refine: bool = True,
    n_harmonics: int = 1,
    weighting: str | None = None,
) -> FrequencyResult:
    """Frequency of the dominant sinusoid. Raises MeasurementError (-> ERROR)
    for silence, noise-only or out-of-band input.

    ``n_harmonics`` > 1 fits the fundamental jointly with its harmonics
    (needed for unweighted fits of harmonic-rich tones; optional with Hann
    weighting). ``weighting`` selects the least-squares sample weights.
    ``min_power_fraction`` and ``weighting`` default to the active measurement
    configuration."""
    if min_power_fraction is None:
        min_power_fraction = float(config.active().validity("dominant_frequency", "min_power_fraction"))
    if weighting is None:
        weighting = default_weighting()
    fs = require_sample_rate(fs)
    a = as_mono_float64(x, min_length=MIN_SAMPLES)
    n = a.size
    if f0_hint is not None:
        if not (math.isfinite(f0_hint) and 0 < f0_hint < fs / 2):
            raise MeasurementError(errors.BAD_ARGUMENT, f"f0_hint must be in (0, Fs/2), got {f0_hint!r}")
        span = max(COARSE_GUARD_BINS * fs / n, f0_hint * (2 ** (100 / 1200) - 1))
        f_min = max(f_min or 0.0, f0_hint - span)
        f_max = min(f_max or fs / 2, f0_hint + span)
    f_c, df = coarse_frequency(a, fs, f_min, f_max)
    if not (isinstance(n_harmonics, int) and n_harmonics >= 1):
        raise MeasurementError(errors.BAD_ARGUMENT, f"n_harmonics must be an integer >= 1, got {n_harmonics!r}")
    # Only harmonics that stay below Nyquist for every trial frequency.
    k_max = max(1, int(math.floor((fs / 2.0 - 1e-9) / (f_c + 0.5 * df))))
    n_harm = min(n_harmonics, k_max)

    w = fit_weights(weighting, n)
    ac = a - np.mean(a)
    ac_power = float(np.mean(ac * ac))

    def power_fraction(f: float) -> float:
        fit_f, _, _ = fit_at_frequency(a, fs, f, 1, w, full_check=False)
        return (fit_f.amplitudes[0] ** 2 / 2.0) / ac_power if ac_power > 0 else 0.0

    # Gate before refinement: is there a tone at all?
    fraction_coarse = power_fraction(f_c)
    if ac_power == 0.0 or fraction_coarse < min_power_fraction:
        raise MeasurementError(
            errors.NO_FUNDAMENTAL,
            f"strongest spectral component carries {fraction_coarse:.3g} of AC power (< {min_power_fraction}); "
            "no reliable tone",
            power_fraction=fraction_coarse,
        )

    iterations = 0
    f_est = f_c
    if refine:
        f_est, iterations = refine_frequency(a, fs, f_c, n_harm, w, 0.5)
    fit, _, resid = fit_at_frequency(a, fs, f_est, n_harm, w)
    tone_power = fit.amplitudes[0] ** 2 / 2.0
    fraction = tone_power / ac_power
    if fraction < min_power_fraction:
        raise MeasurementError(
            errors.NO_FUNDAMENTAL,
            f"fitted tone carries {fraction:.3g} of AC power (< {min_power_fraction}); no reliable frequency",
            power_fraction=fraction,
        )
    resid_ms = float(np.mean(resid * resid))
    snr = None if resid_ms == 0.0 else 10.0 * math.log10(tone_power / resid_ms)
    return FrequencyResult(
        frequency_hz=float(f_est),
        amplitude=fit.amplitudes[0],
        phase_rad=fit.phases_rad[0],
        dc=fit.dc,
        coarse_frequency_hz=float(f_c),
        residual_rms=fit.residual_rms,
        fit_snr_db=snr,
        power_fraction=float(fraction),
        search_iterations=iterations,
        harmonics_in_model=n_harm,
        weighting=weighting,
        fit_diagnostics=fit.diagnostics.to_dict() if fit.diagnostics else {},
        sample_rate=fs,
        samples=n,
    )


def cents(f: float, f_ref: float) -> float:
    if not (math.isfinite(f) and math.isfinite(f_ref) and f > 0 and f_ref > 0):
        raise MeasurementError(errors.BAD_ARGUMENT, f"cents requires positive finite frequencies, got {f!r}, {f_ref!r}")
    return 1200.0 * math.log2(f / f_ref)


@dataclass(frozen=True)
class PitchResult:
    frequency_hz: float
    midi_note: int
    note_name: str
    nearest_note_hz: float
    cents_from_nearest: float
    a4_hz: float


def nearest_note(f: float, a4_hz: float = 440.0) -> PitchResult:
    """12-TET nearest note (MIDI 69 = A4 = a4_hz) and signed cents offset."""
    c_a4 = cents(f, a4_hz)
    midi = int(round(69 + c_a4 / 100.0))
    ref = a4_hz * 2.0 ** ((midi - 69) / 12.0)
    name = f"{NOTE_NAMES[midi % 12]}{midi // 12 - 1}"
    return PitchResult(
        frequency_hz=float(f),
        midi_note=midi,
        note_name=name,
        nearest_note_hz=float(ref),
        cents_from_nearest=cents(f, ref),
        a4_hz=float(a4_hz),
    )
