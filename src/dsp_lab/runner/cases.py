"""Lab self-validation registry: analytic reference cases and negative fixtures.

Stable IDs: LAB-<AREA>-<NNN> for analytic cases, LAB-<AREA>-N<NN> for negative
fixtures (deliberately defective signals, captures or thresholds). AREA is
FFT, LVL, FRQ, THD, LAT, INT (input integrity) or IO.

Expected values come only from dsp_lab.reference.analytic (closed forms or
independent direct summation), from construction (known delays, injected
defects), or from SciPy's separate window implementation. Tolerances are
fixed a priori with the justification recorded in every result.
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

import numpy as np
import scipy.signal as ssig
import scipy.signal.windows as sw

from dsp_lab import config as mconfig
from dsp_lab import errors
from dsp_lab.analysis import distortion, frequency, fundamental, latency, levels, spectrum, validation
from dsp_lab.io import read_wav, write_wav_float32
from dsp_lab.reference import analytic as ref
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.runner.policy import (DRAFT_ACCEPTANCE_PROFILE, FAIL, LAB_PROFILE, PASS, Tolerance, draft_acceptance,
                                   evaluate)
from dsp_lab.signals import defects
from dsp_lab.signals import generators as gen

FS = 48000.0
N = 65536

# ---------------------------------------------------------------------------
# A-priori tolerance justifications (lab profile)
# ---------------------------------------------------------------------------
EPS = float(np.finfo(np.float64).eps)
J_SUM = ("float64 summation of N terms with pairwise summation: error ~ log2(N)*eps*|sum| "
         "(~4e-15 for N=65536); bound set ~25x above that.")
J_PHASE = ("Generator phase-argument rounding is <= ulp(f*N/Fs) cycles (<= 7.3e-12 cycles here), "
           "giving worst-case sample error ~5e-11*A; bound covers fully coherent accumulation.")
J_FFT = ("Direct O(N^2) DFT summation error <= N*eps*max|x|*~4 (~5e-13 for N=512, |x|<~4); "
         "bound 1e-10 leaves margin for libm cos/sin differences across platforms.")
J_FREQ = ("Noiseless least-squares fit: numerical floor ~1e-10 relative (~2e-7 cent). Bound 1e-4 cent "
          "is 1000x tighter than the draft +/-0.1 cent tuning target.")
J_FLOOR = ("Absolute floor set by the frequency search tolerance (xatol = 1e-10 bin): worst-case f0 "
           "error 1e-10*Fs/N leaves a centred phase-ramp residual of 2*pi*df*T/sqrt(12) ~ 2e-10 of the "
           "fundamental RMS; floor 1e-9 (5x).")
J_THD = ("Noiseless Hann-weighted joint harmonic fit. " + J_FLOOR + " Bound 1e-9 + 1e-9 x THD (ratio).")
J_THDN = ("THD+N = fitted in-band harmonics plus Hann-PSD band integral of the remainder. " + J_FLOOR
          + " Bound 1e-9 + 1e-8 x THD+N (ratio).")


def thd_tol(expected: float) -> Tolerance:
    return T("abs", K("thd_floor_ratio") + K("thd_relative") * expected, "ratio", J_THD,
             key="thd_floor_ratio + thd_relative * expected")


def thdn_tol(expected: float) -> Tolerance:
    return T("abs", K("thd_floor_ratio") + K("thdn_relative") * expected, "ratio", J_THDN,
             key="thd_floor_ratio + thdn_relative * expected")
J_LAT_INT = "Integer delay by construction; correlation peak is exact. Fractional part must be 0 to 1e-9."
J_LAT_FRAC = ("Gaussian pulse tails truncated below exp(-40) and spectrum negligible at Fs/2, so the "
              "DTFT phase is an exact linear function of delay; bound 1e-6 sample (21 ps at 48 kHz).")
J_EXACT = "Categorical or exactly representable result; must match exactly."


def K(key: str) -> float:
    """Analyzer mathematical tolerance from the active measurement configuration
    (analyzer_tolerances.values.<key>; LAB-M1-012)."""
    return mconfig.active().analyzer_tolerance(key)


def T(kind: str, value, unit: str, why: str, profile: str | None = None, *, key: str | None = None) -> Tolerance:
    return Tolerance(kind, value, unit, why, profile or LAB_PROFILE, "analyzer_tolerance",
                     None if key is None else f"analyzer_tolerances.values: {key}")


def TK(kind: str, key: str, unit: str, why: str) -> Tolerance:
    """Tolerance whose bound is exactly the configured analyzer tolerance ``key``."""
    return T(kind, K(key), unit, why, key=key)


def DRAFT(kind: str, key: str, unit: str, why: str) -> Tolerance:
    """Provisional product acceptance target (not owner-approved)."""
    return Tolerance(kind, draft_acceptance()[key], unit, why, DRAFT_ACCEPTANCE_PROFILE, "product_acceptance",
                     f"product_acceptance.profiles.transparent.{key}")


def policy_check(metric: str, unit: str, measured: float, tol: Tolerance, expected_verdict: str,
                 expected_value: float | None = None) -> "object":
    """Apply a (draft) acceptance policy to a defect measurement and check the
    policy outcome is the expected one (discrimination check)."""
    verdict, _, reason = evaluate(measured, expected_value, tol)
    c = check(f"policy verdict: {metric}", "verdict", verdict, expected_verdict,
              T("exact", None, "verdict", "Draft policy must classify the injected defect correctly."),
              f"{tol.profile} [{tol.category}; {tol.config_key}]: {tol.kind} {tol.value} {tol.unit} ({reason})")
    return c


# ===========================================================================
# FFT / spectral analysis
# ===========================================================================

@case("LAB-FFT-001", "FFT equals independent direct DFT (even and odd N)", area="FFT", kind="analytic",
      dsp_ids=(), provenance="reference.analytic.direct_dft (naive O(N^2) summation)")
def fft_vs_direct() -> CaseBody:
    checks = []
    arrays = {}
    for n in (512, 511):
        x = gen.white_noise(n, 1.0, seed=20261130 + n)
        arrays[f"noise_N{n}"] = x
        X = np.fft.rfft(x * spectrum.window("rectangular", n))
        D = ref.direct_dft(x)[: X.size]
        err = float(np.max(np.abs(X - D)))
        checks.append(check(f"max |rfft - direct DFT|, N={n}", "signal units", err, None,
                            TK("max", "direct_dft_abs", "signal units", J_FFT), "direct DFT summation"))
    return CaseBody({"signal": "seeded white noise", "rms": 1.0, "lengths": [512, 511]}, checks, arrays)


@case("LAB-FFT-002", "FFT of off-bin cosine equals closed-form Dirichlet kernel (all bins)", area="FFT",
      kind="analytic", dsp_ids=(), provenance="reference.analytic.dft_of_cosine (closed form)")
def fft_vs_dirichlet() -> CaseBody:
    n, nu = 1024, 37.3
    m = np.arange(n, dtype=np.int64)
    x = np.cos(2.0 * np.pi * nu * m / n)
    X = np.fft.rfft(x)
    D = np.array([ref.dft_of_cosine(nu, n, k) for k in range(X.size)])
    err = float(np.max(np.abs(X - D)))
    return CaseBody({"signal": "cos(2 pi nu m / N)", "N": n, "nu_bins": nu},
                    [check("max |rfft - closed form|", "signal units", err, None,
                           TK("max", "dirichlet_closed_form_abs", "signal units", "Closed-form evaluation error ~N*eps*|sin(pi v)/sin(pi v/N)| "
                             "(<1e-11); bound 1e-9."), "Dirichlet-kernel closed form")],
                    {"cosine": x})


@case("LAB-FFT-003", "Window sums, coherent gain and ENBW equal cosine-sum closed forms", area="FFT",
      kind="analytic", dsp_ids=(),
      provenance="reference.analytic.cosine_sum_window_sums / enbw_bins; Harris (1978) BH4 coefficients")
def window_closed_forms() -> CaseBody:
    checks = []
    for name, coeffs in (("rectangular", ref.RECTANGULAR), ("hann", ref.HANN),
                         ("blackman-harris-4", ref.BLACKMAN_HARRIS_4_HARRIS_1978)):
        p = spectrum.window_properties(name, N, FS)
        s1, s2 = ref.cosine_sum_window_sums(coeffs, N)
        checks.append(check(f"{name} sum(w)", "", p.sum_w, s1, TK("rel", "float64_sum_rel_tight", "relative", J_SUM), "N*a0"))
        checks.append(check(f"{name} sum(w^2)", "", p.sum_w2, s2, TK("rel", "float64_sum_rel_tight", "relative", J_SUM),
                            "N*(a0^2 + sum a_j^2/2)"))
        checks.append(check(f"{name} coherent gain", "", p.coherent_gain, coeffs[0],
                            TK("rel", "float64_sum_rel_tight", "relative", J_SUM), "a0"))
        checks.append(check(f"{name} ENBW", "bins", p.enbw_bins, ref.enbw_bins(coeffs),
                            TK("rel", "float64_sum_rel_tight", "relative", J_SUM), "(a0^2 + sum a_j^2/2)/a0^2"))
        checks.append(check(f"{name} ENBW", "Hz", p.enbw_hz, ref.enbw_bins(coeffs) * FS / N,
                            TK("rel", "float64_sum_rel_tight", "relative", J_SUM), "ENBW_bins * Fs/N"))
    return CaseBody({"N": N, "Fs": FS, "windows": ["rectangular", "hann", "blackman-harris-4"]}, checks)


@case("LAB-FFT-004", "Windows equal SciPy's independent periodic window implementations", area="FFT",
      kind="analytic", dsp_ids=(), provenance="scipy.signal.windows (sym=False), independent implementation")
def windows_vs_scipy() -> CaseBody:
    checks = []
    for n in (4096, 4095):
        for name, theirs in (("hann", sw.hann(n, sym=False)), ("blackman-harris-4", sw.blackmanharris(n, sym=False)),
                             ("flattop", sw.flattop(n, sym=False))):
            err = float(np.max(np.abs(spectrum.window(name, n) - theirs)))
            checks.append(check(f"max |{name} - scipy|, N={n}", "", err, None,
                                TK("max", "window_vs_scipy_abs", "absolute", "Same cosine-sum definition; only cos() rounding "
                                  "differs (few ulp)."), "scipy.signal.windows"))
    return CaseBody({"lengths": [4096, 4095]}, checks)


@case("LAB-FFT-005", "Amplitude spectrum scaling: interior, DC and Nyquist bins", area="FFT", kind="analytic",
      dsp_ids=(), provenance="construction: coherent sine amplitude, constant DC, alternating Nyquist sequence")
def amplitude_scaling() -> CaseBody:
    checks, arrays = [], {}
    a = 0.5
    x = gen.coherent_sine(N, 1000, a, 0.4)
    arrays["coherent_sine"] = x
    for w in ("rectangular", "hann", "blackman-harris-4", "flattop"):
        spec = spectrum.amplitude_spectrum(x, FS, w)
        checks.append(check(f"{w}: amplitude at bin 1000", "FS", float(spec.values[1000]), a,
                            TK("rel", "float64_sum_rel", "relative", J_SUM), "A (coherent tone)"))
    dc = gen.dc_signal(N, 0.25)
    arrays["dc"] = dc
    checks.append(check("hann: DC bin amplitude", "FS", float(spectrum.amplitude_spectrum(dc, FS, "hann").values[0]),
                        0.25, TK("rel", "float64_sum_rel", "relative", J_SUM), "constant value"))
    nyq = 0.3 * np.where(np.arange(N) % 2 == 0, 1.0, -1.0)
    arrays["nyquist"] = nyq
    checks.append(check("rectangular: Nyquist bin amplitude", "FS",
                        float(spectrum.amplitude_spectrum(nyq, FS, "rectangular").values[-1]), 0.3,
                        TK("rel", "float64_sum_rel", "relative", J_SUM), "alternating +/-A sequence"))
    return CaseBody({"N": N, "Fs": FS, "tone_bin": 1000, "tone_amplitude": a, "dc": 0.25, "nyquist_amplitude": 0.3},
                    checks, arrays)


@case("LAB-FFT-006", "PSD normalisation: Parseval (rectangular) and coherent sine power (Hann)", area="FFT",
      kind="analytic", dsp_ids=(), provenance="Parseval's theorem; A^2/2 for a sine")
def psd_normalisation() -> CaseBody:
    noise = gen.white_noise(N, 0.1, seed=7)
    p_rect = spectrum.power_spectral_density(noise, FS, "rectangular")
    total = float(np.sum(p_rect.values) * p_rect.bin_width_hz)
    ms = float(np.mean(noise * noise))
    x = gen.coherent_sine(N, 3001, 0.8, 1.1)
    p_hann = spectrum.power_spectral_density(x, FS, "hann")
    sine_p = float(np.sum(p_hann.values) * p_hann.bin_width_hz)
    band = spectrum.band_power(p_hann, 3001 * FS / N - 10 * FS / N, 3001 * FS / N + 10 * FS / N)
    return CaseBody(
        {"noise": "seeded white noise rms 0.1, seed 7", "sine": "coherent bin 3001, A=0.8", "N": N, "Fs": FS},
        [check("rectangular PSD integral vs mean(x^2)", "FS^2", total, ms, TK("rel", "float64_sum_rel", "relative", J_SUM),
               "Parseval (independent mean of squares)"),
         check("Hann PSD integral of sine", "FS^2", sine_p, 0.8 ** 2 / 2, TK("rel", "float64_sum_rel", "relative", J_SUM), "A^2/2"),
         check("Hann band power +/-10 bins around sine", "FS^2", band, 0.8 ** 2 / 2,
               TK("rel", "float64_sum_rel", "relative", J_SUM), "A^2/2 (Hann leakage spans +/-1 bin)")],
        {"noise": noise, "sine": x})


# ===========================================================================
# Levels: RMS, peak, DC
# ===========================================================================

@case("LAB-LVL-001", "RMS of coherent sine equals A/sqrt(2)", area="LVL", kind="analytic",
      provenance="closed form A/sqrt(2) for an integer number of cycles")
def rms_coherent() -> CaseBody:
    x = gen.coherent_sine(48000, 1000, 0.5, 0.0)
    return CaseBody({"N": 48000, "cycles": 1000, "A": 0.5},
                    [check("RMS", "FS", levels.rms(x), 0.5 / math.sqrt(2), TK("rel", "float64_sum_rel_tight", "relative", J_SUM),
                           "A/sqrt(2)")], {"sine": x})


@case("LAB-LVL-002", "RMS of non-coherent sine with DC equals Dirichlet closed form", area="LVL", kind="analytic",
      provenance="reference.analytic.sine_mean_square (finite-length Dirichlet sums)")
def rms_noncoherent() -> CaseBody:
    f, a, ph, dc = 997.3, 0.5, 0.3, 0.01
    x = gen.sine(FS, N, f, a, ph, dc)
    expected = math.sqrt(ref.sine_mean_square(a, f, FS, N, ph, dc))
    return CaseBody({"Fs": FS, "N": N, "f_hz": f, "A": a, "phase_rad": ph, "dc": dc},
                    [check("RMS", "FS", levels.rms(x), expected, TK("rel", "phase_rounding_rel", "relative", J_PHASE),
                           "sqrt(sine_mean_square)")], {"sine": x})


@case("LAB-LVL-003", "Sample peak: exact peak sample and sample-peak below continuous peak", area="LVL",
      kind="analytic", provenance="closed form: Fs/4 tone hits +/-A; Fs/8 tone at pi/8 phase peaks at A*cos(pi/8)")
def sample_peak() -> CaseBody:
    x1 = gen.sine(FS, 4096, FS / 4, 0.8, math.pi / 2)
    x2 = gen.sine(FS, 4096, FS / 8, 1.0, math.pi / 8)
    p2 = levels.sample_peak(x2)
    return CaseBody(
        {"tone1": "Fs/4, A=0.8, phase pi/2", "tone2": "Fs/8, A=1, phase pi/8", "N": 4096},
        [check("sample peak, Fs/4 tone", "FS", levels.sample_peak(x1), 0.8, TK("abs", "exact_float_abs", "FS", J_EXACT), "A"),
         check("sample peak, Fs/8 tone", "FS", p2, math.cos(math.pi / 8), TK("abs", "exact_float_abs", "FS", J_EXACT),
               "A*cos(pi/8) (samples at pi/8 + k*pi/4)"),
         check("sample-peak deficit vs continuous peak", "dB", levels.amplitude_to_db(p2), 20 * math.log10(math.cos(math.pi / 8)),
               TK("abs", "db_conversion_abs", "dB", J_EXACT), "20*log10(cos(pi/8)) = -0.688 dB: sample peak is not true peak")],
        {"tone1": x1, "tone2": x2},
        notes=["Sample peak is reported; true peak (DSP-023) is not implemented in M1."])


@case("LAB-LVL-004", "dBFS conventions, DC and digital silence (-inf represented explicitly)", area="LVL",
      kind="analytic", dsp_ids=("DSP-010",), provenance="MEASUREMENT_MATHEMATICS.md dBFS definitions")
def dbfs_conventions() -> CaseBody:
    fs_sine = gen.coherent_sine(48000, 1000, 1.0, 0.0)
    r = levels.measure_levels(fs_sine)
    dc = levels.measure_levels(gen.dc_signal(1000, 0.125))
    sil = levels.measure_levels(gen.silence(1000))
    return CaseBody(
        {"full_scale_sine": "A=1, 1000 cycles in 48000", "dc": 0.125, "silence_samples": 1000},
        [check("full-scale sine RMS", "dBFS", r.rms_dbfs, 20 * math.log10(1 / math.sqrt(2)),
               TK("abs", "db_conversion_abs", "dB", J_SUM), "20*log10(1/sqrt(2)) = -3.0103 dBFS (not AES17)"),
         check("full-scale sine sample peak", "dBFS", r.sample_peak_dbfs, 0.0, TK("abs", "db_conversion_abs", "dB", J_SUM), "0 dBFS"),
         check("DC mean", "FS", dc.dc_mean, 0.125, TK("abs", "bit_exact", "FS", J_EXACT), "constant 0.125"),
         check("DC RMS", "FS", dc.rms, 0.125, TK("abs", "bit_exact", "FS", J_EXACT), "constant 0.125"),
         check("silence RMS", "dBFS", sil.rms_dbfs, -math.inf, T("exact", None, "dBFS", J_EXACT), "-inf (explicit)"),
         check("silence crest factor defined", "bool", sil.crest_factor_db is not None, False,
               T("exact", None, "bool", J_EXACT), "0/0 is undefined; reported as unavailable")],
        {"full_scale_sine": fs_sine})


@case("LAB-LVL-005", "RMS of float32-quantised sine within float32 rounding bound", area="LVL", kind="analytic",
      provenance="|rms(q)-rms(x)| <= rms(q-x) <= 2^-24 * max|x| (triangle inequality)")
def rms_float32() -> CaseBody:
    a = 0.7
    x = gen.coherent_sine(48000, 1000, a, 0.1)
    q = x.astype(np.float32).astype(np.float64)
    return CaseBody({"N": 48000, "cycles": 1000, "A": a, "quantisation": "float32 round-to-nearest"},
                    [check("RMS of float32 samples", "FS", levels.rms(q), a / math.sqrt(2),
                           T("abs", K("float32_unit_roundoff") * a, "FS", "Triangle inequality bound 2^-24*A on RMS error.",
                             key="float32_unit_roundoff * A"),
                           "A/sqrt(2)")], {"float32_sine": q})


# ===========================================================================
# Frequency and pitch
# ===========================================================================

@case("LAB-FRQ-001", "Frequency of off-bin tones across the audio band", area="FRQ", kind="analytic",
      dsp_ids=("DSP-012",), provenance="construction: tone generated at the stated frequency")
def freq_offbin() -> CaseBody:
    checks, arrays = [], {}
    for f in (27.5, 440.0, 997.3, 4186.009044809578, 15000.37, 21600.123):
        x = gen.sine(FS, N, f, 0.5, 1.0)
        arrays[f"tone_{f}"] = x
        m = frequency.estimate_frequency(x, FS).frequency_hz
        checks.append(check(f"error at {f} Hz", "cents", ref.cents(m, f), 0.0, TK("abs", "frequency_cents", "cents", J_FREQ),
                            f"{f} Hz"))
    return CaseBody({"Fs": FS, "N": N, "A": 0.5, "phase_rad": 1.0}, checks, arrays)


@case("LAB-FRQ-002", "Frequency across sample rates 44.1-192 kHz", area="FRQ", kind="analytic", dsp_ids=("DSP-012",),
      provenance="construction")
def freq_rates() -> CaseBody:
    checks = []
    f = 1000.37
    for fs in (44100.0, 48000.0, 88200.0, 96000.0, 176400.0, 192000.0):
        x = gen.sine(fs, N, f, 0.25, 0.2)
        m = frequency.estimate_frequency(x, fs).frequency_hz
        checks.append(check(f"error at Fs={fs:g}", "cents", ref.cents(m, f), 0.0, TK("abs", "frequency_cents", "cents", J_FREQ),
                            f"{f} Hz"))
    return CaseBody({"f_hz": f, "N": N, "A": 0.25, "rates": [44100, 48000, 88200, 96000, 176400, 192000]}, checks)


@case("LAB-FRQ-003", "Pitch: nearest 12-TET note and cents offset (A4 = 440 Hz)", area="FRQ", kind="analytic",
      dsp_ids=("DSP-012",), provenance="12-TET: f = 440 * 2^((midi-69)/12); cents = 1200*log2(f/f_ref)")
def pitch_names() -> CaseBody:
    checks = []
    for f, name, c in ((440.0, "A4", 0.0), (440.0 * 2 ** (-9 / 12), "C4", 0.0), (27.5, "A0", 0.0),
                       (440.0 * 2 ** (39 / 12), "C8", 0.0), (440.0 * 2 ** (0.5 / 1200), "A4", 0.5),
                       (440.0 * 2 ** (-37.25 / 1200), "A4", -37.25)):
        x = gen.sine(FS, N, f, 0.5, 0.0)
        p = frequency.nearest_note(frequency.estimate_frequency(x, FS).frequency_hz)
        checks.append(check(f"note name for {f:.6f} Hz", "", p.note_name, name, T("exact", None, "", J_EXACT), name))
        checks.append(check(f"cents for {f:.6f} Hz", "cents", p.cents_from_nearest, c, TK("abs", "frequency_cents", "cents", J_FREQ),
                            f"{c} cents"))
    return CaseBody({"Fs": FS, "N": N, "A4_hz": 440.0}, checks)


@case("LAB-FRQ-004", "Frequency in white noise (60 dB SNR) within 5x the estimator's theoretical std", area="FRQ",
      kind="analytic", dsp_ids=("DSP-012",),
      provenance="reference.analytic.weighted_sine_fit_frequency_std_hz (sandwich covariance); CRLB (Kay 1993)")
def freq_noise() -> CaseBody:
    a, f = 0.5, 1234.567
    sigma = a / math.sqrt(2.0 * 1e6)  # SNR = A^2/(2 sigma^2) = 60 dB
    x = gen.sine(FS, N, f, a, 0.7) + gen.white_noise(N, sigma, seed=1234)
    m_hann = frequency.estimate_frequency(x, FS).frequency_hz
    m_none = frequency.estimate_frequency(x, FS, weighting="none").frequency_hz
    crlb = ref.sine_frequency_crlb_std_hz(a, sigma, N, FS)
    std_hann = ref.weighted_sine_fit_frequency_std_hz(a, f, 0.7, sigma, N, FS, "hann")
    std_none = ref.weighted_sine_fit_frequency_std_hz(a, f, 0.7, sigma, N, FS, "none")
    return CaseBody({"Fs": FS, "N": N, "f_hz": f, "A": a, "phase_rad": 0.7, "noise_sigma": sigma, "seed": 1234,
                     "snr_db": 60.0},
                    [check("frequency error, Hann-weighted fit (default)", "Hz", m_hann - f, 0.0,
                           T("abs", K("statistical_k_sigma") * std_hann, "Hz", f"5 x asymptotic std of the Hann-weighted LS estimator "
                             f"({std_hann:.3e} Hz = {std_hann / crlb:.3f} x CRLB {crlb:.3e} Hz).", key="statistical_k_sigma * std"), f"{f} Hz"),
                     check("frequency error, unweighted fit", "Hz", m_none - f, 0.0,
                           T("abs", K("statistical_k_sigma") * std_none, "Hz", f"5 x asymptotic std of the unweighted LS estimator "
                             f"({std_none:.3e} Hz; equals the 4-parameter CRLB).", key="statistical_k_sigma * std"), f"{f} Hz")],
                    {"noisy_tone": x},
                    measurements={"crlb_std_hz": crlb, "hann_weighted_std_hz": std_hann, "unweighted_std_hz": std_none})


@case("LAB-FRQ-005", "Frequency of harmonic-rich and low-cycle tones", area="FRQ", kind="analytic", dsp_ids=("DSP-012",),
      provenance="construction")
def freq_hard() -> CaseBody:
    f0 = 220.5
    amps = [1.0 / k for k in range(1, 11)]
    saw = gen.harmonic_series(FS, N, f0, amps)
    m1 = frequency.estimate_frequency(saw, FS).frequency_hz
    m10 = frequency.estimate_frequency(saw, FS, n_harmonics=10).frequency_hz
    m_unweighted = frequency.estimate_frequency(saw, FS, weighting="none").frequency_hz
    low = gen.sine(FS, 24000, 20.0, 0.5, 0.3)  # 10 cycles
    ml = frequency.estimate_frequency(low, FS).frequency_hz
    return CaseBody({"harmonic_tone": "A_k = 1/k, k=1..10, f0=220.5 Hz", "low_tone": "20 Hz, 10 cycles (N=24000)"},
                    [check("harmonic-rich, default Hann-weighted one-tone fit", "cents", ref.cents(m1, f0), 0.0,
                           TK("abs", "frequency_cents", "cents", J_FREQ + " Hann-weighted leakage from H2 (301 bins away) < 1e-8."),
                           f"{f0} Hz"),
                     check("harmonic-rich, joint 10-harmonic fit", "cents", ref.cents(m10, f0), 0.0,
                           TK("abs", "frequency_cents", "cents", J_FREQ), f"{f0} Hz"),
                     check("20 Hz, 10 cycles", "cents", ref.cents(ml, 20.0), 0.0, TK("abs", "frequency_cents", "cents", J_FREQ), "20 Hz")],
                    {"harmonic_tone": saw, "low_tone": low},
                    measurements={"unweighted_one_tone_fit_error_cents": ref.cents(m_unweighted, f0)},
                    notes=["Unweighted one-tone fits are biased by strong harmonics (rectangular leakage); the "
                           "measured bias is recorded under measurements and is why Hann weighting is the default."])


# ===========================================================================
# Harmonic distortion
# ===========================================================================

@case("LAB-THD-001", "THD and THD+N of a known non-coherent harmonic mix", area="THD", kind="analytic",
      dsp_ids=("DSP-005", "DSP-006"), provenance="reference.analytic.thd_ratio (definition)")
def thd_mix() -> CaseBody:
    amps = [1.0, 0.01, 0.005, 0.001]
    x = gen.harmonic_series(FS, N, 1000.37, amps, [0.0, 0.5, 1.0, 1.5])
    d = distortion.measure_distortion(x, FS)
    e = ref.thd_ratio(amps)
    return CaseBody({"Fs": FS, "N": N, "f0_hz": 1000.37, "amplitudes": amps, "band_hz": [20, 20000]},
                    [check("THD", "ratio", d.thd_ratio, e, thd_tol(e), "sqrt(sum A_k^2)/A_1"),
                     check("THD+N (no noise)", "ratio", d.thdn_ratio, e, thdn_tol(e),
                           "= THD when no other in-band content"),
                     check("H2 level", "dBc", d.harmonics[1].level_dbc, 20 * math.log10(0.01), TK("abs", "harmonic_level_db", "dB", J_THD), "-40 dBc")],
                    {"harmonic_mix": x}, measurements={"distortion": d.to_dict()})


@case("LAB-THD-002", "Pure sine: THD and THD+N at numerical floor", area="THD", kind="analytic",
      dsp_ids=("DSP-005", "DSP-006"), provenance="construction (no harmonics)")
def thd_pure() -> CaseBody:
    x = gen.coherent_sine(N, 1365, 0.5, 0.25)
    d = distortion.measure_distortion(x, FS)
    return CaseBody({"Fs": FS, "N": N, "cycles": 1365, "A": 0.5},
                    [check("THD", "ratio", d.thd_ratio, None, TK("max", "thd_floor_ratio", "ratio", J_FLOOR), "0"),
                     check("THD+N", "ratio", d.thdn_ratio, None, TK("max", "thd_floor_ratio", "ratio", J_FLOOR), "0")],
                    {"sine": x}, measurements={"thd_db": d.thd_db, "thdn_db": d.thdn_db})


@case("LAB-THD-003", "THD+N with deterministic inharmonic and out-of-band tones", area="THD", kind="analytic",
      dsp_ids=("DSP-006",), provenance="reference.analytic.thdn_ratio_deterministic")
def thdn_deterministic() -> CaseBody:
    f0 = 1000.37
    harm = [1.0, 0.002, 0.001]
    x = (gen.harmonic_series(FS, N, f0, harm, [0.0, 0.3, 0.6])
         + gen.multitone(FS, N, [1234.5, 7777.7, 21000.0], [0.001, 0.0005, 0.01], [0.1, 0.2, 0.3]))
    d = distortion.measure_distortion(x, FS)
    e = ref.thdn_ratio_deterministic(1.0, [0.002, 0.001, 0.001, 0.0005])
    return CaseBody({"Fs": FS, "N": N, "f0_hz": f0, "harmonics": harm,
                     "inharmonic_in_band": {"1234.5": 0.001, "7777.7": 0.0005}, "out_of_band": {"21000": 0.01},
                     "band_hz": [20, 20000]},
                    [check("THD+N", "ratio", d.thdn_ratio, e,
                           TK("rel", "inharmonic_leakage_rel", "relative", "Hann-weighted fit: leakage of non-harmonic tones >= 230 Hz "
                             "(>= 320 bins) away into the fitted harmonics is < 1e-10 relative. Bound 1e-5 relative "
                             "(unchanged since the first run, where the unweighted fit exceeded it)."),
                           "in-band residual tones only; 21 kHz excluded by band"),
                     check("THD", "ratio", d.thd_ratio, ref.thd_ratio(harm),
                           TK("rel", "inharmonic_leakage_rel", "relative", "As above (same bound as first run)."), "harmonics only")],
                    {"stimulus": x})


@case("LAB-THD-004", "THD+N of sine plus seeded white noise within statistical bound", area="THD", kind="analytic",
      dsp_ids=("DSP-006",), provenance="reference.analytic.white_noise_band_power; Hann periodogram variance")
def thdn_noise() -> CaseBody:
    sigma = 1e-4
    lo, hi = 20.0, 20000.0
    x = gen.sine(FS, N, 1000.37, 1.0, 0.0) + gen.white_noise(N, sigma, seed=99)
    d = distortion.measure_distortion(x, FS, band=(lo, hi))
    pn = ref.white_noise_band_power(sigma, FS, lo, hi)
    e = ref.thdn_ratio_deterministic(1.0, [], pn)
    rel_amp_std = 0.5 * ref.hann_band_power_relative_std(N, (hi - lo) / (FS / 2))
    return CaseBody({"Fs": FS, "N": N, "f0_hz": 1000.37, "A": 1.0, "noise_sigma": sigma, "seed": 99, "band_hz": [lo, hi]},
                    [check("THD+N", "ratio", d.thdn_ratio, e,
                           T("rel", K("statistical_k_sigma") * rel_amp_std, "relative",
                             f"5 sigma statistical bound; sigma_rel(amplitude) = {rel_amp_std:.3e} from Hann periodogram variance.",
                               key="statistical_k_sigma * std"),
                           "sqrt(sigma^2 (hi-lo)/(Fs/2)) / (A/sqrt(2))")],
                    {"stimulus": x}, measurements={"expected_noise_band_power": pn, "sigma_rel_amplitude": rel_amp_std})


@case("LAB-THD-005", "THD of a hard-clipped coherent sine equals direct Fourier projection", area="THD", kind="analytic",
      dsp_ids=("DSP-005", "DSP-006"),
      provenance="reference.analytic.periodic_harmonic_amplitudes (direct projection over one exact period, math.fsum)")
def thd_clipped() -> CaseBody:
    period = 48
    x = defects.hard_clip(gen.coherent_sine(48000, 1000, 1.0, 0.0), 0.7)
    amps = ref.periodic_harmonic_amplitudes(x[:period], 20)  # harmonics up to 20 kHz
    e = ref.thd_ratio(amps)
    d = distortion.measure_distortion(x, FS)
    return CaseBody({"Fs": FS, "N": 48000, "f0_hz": 1000.0, "A": 1.0, "clip_level": 0.7, "band_hz": [20, 20000]},
                    [check("THD", "ratio", d.thd_ratio, e, thd_tol(e), "direct projection"),
                     check("THD+N", "ratio", d.thdn_ratio, e, thdn_tol(e),
                           "= THD (all residual in band is harmonic)"),
                     check("harmonics counted", "count", d.harmonics_counted, 19, T("exact", None, "", J_EXACT), "H2..H20")],
                    {"clipped_sine": x}, measurements={"reference_amplitudes": amps})


@case("LAB-THD-006", "Band edge: harmonic at band edge counted, aliased harmonic excluded", area="THD", kind="analytic",
      dsp_ids=("DSP-005", "DSP-006"), provenance="definition; alias frequency |((f + Fs/2) mod Fs) - Fs/2|")
def thd_band_edge() -> CaseBody:
    amps = [1.0, 0.003, 0.002, 0.001, 0.01]  # H5 = 25 kHz > Fs/2 folds to 23 kHz
    x = gen.harmonic_series(FS, 48000, 5000.0, amps)
    d = distortion.measure_distortion(x, FS)
    e = ref.thd_ratio(amps[:4])
    alias = abs(((5 * 5000.0 + FS / 2) % FS) - FS / 2)
    return CaseBody({"Fs": FS, "N": 48000, "f0_hz": 5000.0, "amplitudes": amps, "band_hz": [20, 20000],
                     "h5_alias_hz": alias},
                    [check("harmonics counted", "count", d.harmonics_counted, 3, T("exact", None, "", J_EXACT), "H2,H3,H4 (H4 = 20 kHz edge)"),
                     check("THD", "ratio", d.thd_ratio, e, thd_tol(e), "H2..H4 only"),
                     check("THD+N", "ratio", d.thdn_ratio, e, thdn_tol(e),
                           "20 kHz harmonic fully counted; 23 kHz alias outside 20 kHz band")],
                    {"stimulus": x})


# ===========================================================================
# Latency
# ===========================================================================

@case("LAB-LAT-001", "Integer latency of delayed Kronecker impulses (two independent methods)", area="LAT",
      kind="analytic", dsp_ids=("DSP-015",), provenance="construction: impulse moved by d samples")
def lat_impulse() -> CaseBody:
    checks = []
    x = gen.impulse(2048, 10)
    for d in (0, 1, 64, 1023):
        y = defects.delay_integer(x, d)
        r = latency.measure_latency(x, y, FS)
        checks.append(check(f"xcorr latency, d={d}", "samples", r.latency_samples, float(d),
                            TK("abs", "latency_integer_samples", "samples", J_LAT_INT), f"{d}"))
        checks.append(check(f"impulse-peak latency, d={d}", "samples", latency.impulse_peak_latency(x, y), d,
                            T("exact", None, "samples", J_EXACT), f"{d}"))
    return CaseBody({"impulse_index": 10, "length": 2048, "delays": [0, 1, 64, 1023]}, checks, {"impulse": x})


@case("LAB-LAT-002", "Integer latency of delayed seeded white noise", area="LAT", kind="analytic", dsp_ids=("DSP-015",),
      provenance="construction")
def lat_noise() -> CaseBody:
    x = gen.white_noise(8192, 0.3, seed=42)
    y = defects.delay_integer(x, 480, length=8192 + 480 + 16)
    r = latency.measure_latency(x, y, FS)
    return CaseBody({"stimulus": "white noise rms 0.3 seed 42, 8192 samples", "delay": 480},
                    [check("latency", "samples", r.latency_samples, 480.0, TK("abs", "latency_integer_samples", "samples", J_LAT_INT), "480"),
                     check("latency", "ms", r.latency_seconds * 1e3, 10.0, TK("abs", "latency_integer_ms", "ms", J_LAT_INT), "10 ms at 48 kHz"),
                     check("correlation coefficient", "", r.correlation_coefficient, 1.0,
                           TK("abs", "correlation_coefficient_abs", "", "Exact delayed copy: normalised correlation 1."), "1")],
                    {"noise": x})


@case("LAB-LAT-003", "Fractional latency of band-limited pulses", area="LAT", kind="analytic", dsp_ids=("DSP-015",),
      provenance="construction: same continuous-time Gaussian pulse evaluated at t - D")
def lat_fractional() -> CaseBody:
    # Corrected for LAB-M1-004: the original stimulus (Gaussian burst with carriers at
    # 1, 3, 6, 10, 15 kHz) has a 0.65 secondary autocorrelation peak and is now
    # correctly rejected as ambiguous (LAB-LAT-N05). A baseband Gaussian pulse has a
    # single-lobed autocorrelation and keeps this case about fractional precision.
    kw = dict(fs=FS, n=4096, center=1024.0, sigma=2.5, carriers_hz=[0.0], amplitudes=[1.0])
    x = gen.gaussian_burst(**kw)
    checks = []
    for D in (0.25, 0.5, 37.75, 100.125):
        y = gen.gaussian_burst(**kw, delay=D)
        r = latency.measure_latency(x, y, FS)
        checks.append(check(f"latency D={D}", "samples", r.latency_samples, D, TK("abs", "latency_fractional_samples", "samples", J_LAT_FRAC), f"{D}"))
        checks.append(check(f"phase residual D={D}", "rad", r.phase_residual_rms_rad, None,
                            TK("max", "phase_residual_exact_rad", "rad", "Exact delayed copy: residual at float64 floor (~1e-15)."), "0"))
    return CaseBody({"pulse": "baseband Gaussian pulse, sigma 2.5 samples (spectrum < 1e-8 at Fs/2)",
                     "delays": [0.25, 0.5, 37.75, 100.125]}, checks, {"pulse": x})


@case("LAB-LAT-004", "Latency of linear-phase FIR processors equals (L-1)/2", area="LAT", kind="analytic",
      dsp_ids=("DSP-015",), provenance="symmetric FIR of length L has constant group delay (L-1)/2 samples")
def lat_fir() -> CaseBody:
    x = gen.white_noise(16384, 0.3, seed=5)
    checks = []
    for taps in (63, 64):
        n = np.arange(taps) - (taps - 1) / 2.0
        h = 0.5 * np.sinc(0.5 * n) * (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(taps) / (taps - 1)))  # symmetric
        y = np.convolve(x, h)
        r = latency.measure_latency(x, y, FS)
        checks.append(check(f"latency, {taps}-tap linear-phase FIR", "samples", r.latency_samples, (taps - 1) / 2.0,
                            TK("abs", "latency_fractional_samples", "samples", "Exact linear phase in the selected passband bins; "
                              "only rounding error remains."), f"{(taps - 1) / 2}"))
    return CaseBody({"stimulus": "white noise rms 0.3 seed 5, 16384 samples",
                     "processor": "symmetric Hann-windowed sinc lowpass (cutoff Fs/4), 63 and 64 taps"}, checks, {"noise": x})


@case("LAB-LAT-005", "Inverted-polarity response: latency and polarity reported", area="LAT", kind="analytic",
      dsp_ids=("DSP-015",), provenance="construction")
def lat_polarity() -> CaseBody:
    x = gen.white_noise(4096, 0.3, seed=11)
    y = defects.invert_polarity(defects.delay_integer(x, 17))
    r = latency.measure_latency(x, y, FS)
    return CaseBody({"delay": 17, "polarity": -1},
                    [check("latency", "samples", r.latency_samples, 17.0, TK("abs", "latency_integer_samples", "samples", J_LAT_INT), "17"),
                     check("polarity", "", r.polarity, -1, T("exact", None, "", J_EXACT), "-1")], {"noise": x})


# ===========================================================================
# File I/O
# ===========================================================================

@case("LAB-IO-001", "float32 WAV round trip is bit-exact", area="IO", kind="analytic", provenance="IEEE float WAV format")
def io_roundtrip() -> CaseBody:
    x = gen.sine(FS, 4800, 1000.0, 0.5, 0.1)
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "rt.wav"
        write_wav_float32(p, x, FS)
        af = read_wav(p)
    x32 = x.astype(np.float32).astype(np.float64)
    return CaseBody({"Fs": FS, "N": 4800},
                    [check("max |read - float32(x)|", "FS", float(np.max(np.abs(af.samples[:, 0] - x32))), 0.0,
                           TK("abs", "bit_exact", "FS", J_EXACT), "bit exact"),
                     check("sample rate", "Hz", af.sample_rate, 48000, T("exact", None, "Hz", J_EXACT), "48000"),
                     check("source dtype", "", af.source_dtype, "float32", T("exact", None, "", J_EXACT), "float32")],
                    {"sine": x})


@case("LAB-IO-N01", "Missing and malformed WAV files are ERRORs", area="IO", kind="negative",
      provenance="MASTER_SPECIFICATION: fail on malformed outputs")
def io_negative() -> CaseBody:
    with tempfile.TemporaryDirectory() as td:
        missing = Path(td) / "does-not-exist.wav"
        bad = Path(td) / "garbage.wav"
        bad.write_bytes(b"RIFF\x00\x00\x00\x00NOTAWAVEFILE" + bytes(64))
        c1 = expect_error("missing file", lambda: read_wav(missing), errors.FILE_NOT_FOUND, "file absent")
        c2 = expect_error("malformed file", lambda: read_wav(bad), errors.BAD_FILE, "invalid RIFF/WAVE header")
    return CaseBody({"files": ["absent path", "88 bytes of non-WAV data"]}, [c1, c2])


# ===========================================================================
# Negative fixtures: input integrity
# ===========================================================================

def _all_analyzers():
    return {
        "levels": lambda s: levels.measure_levels(s),
        "spectrum": lambda s: spectrum.amplitude_spectrum(s, FS),
        "frequency": lambda s: frequency.estimate_frequency(s, FS),
        "distortion": lambda s: distortion.measure_distortion(s, FS),
        "latency(response)": lambda s: latency.measure_latency(gen.impulse(s.size, 0), s, FS),
    }


@case("LAB-INT-N01", "NaN in signal: every analyzer returns ERROR NON_FINITE", area="INT", kind="negative",
      dsp_ids=("DSP-022",), provenance="AGENTS.md rule 5: missing data never passes")
def neg_nan() -> CaseBody:
    x = defects.inject_value(gen.sine(FS, 8192, 1000.0, 0.5), 4000, float("nan"))
    checks = [expect_error(f"{name} on NaN", (lambda f=f: f(x)), errors.NON_FINITE, "1 NaN at index 4000")
              for name, f in _all_analyzers().items()]
    return CaseBody({"defect": "NaN at sample 4000 of a 1 kHz sine"}, checks, {"defective": x})


@case("LAB-INT-N02", "+Inf / -Inf in signal: every analyzer returns ERROR NON_FINITE", area="INT", kind="negative",
      dsp_ids=("DSP-022",), provenance="AGENTS.md rule 5")
def neg_inf() -> CaseBody:
    x = defects.inject_value(defects.inject_value(gen.sine(FS, 8192, 1000.0, 0.5), 10, math.inf), 20, -math.inf)
    checks = [expect_error(f"{name} on Inf", (lambda f=f: f(x)), errors.NON_FINITE, "+Inf at 10, -Inf at 20")
              for name, f in _all_analyzers().items()]
    return CaseBody({"defect": "+Inf at sample 10, -Inf at sample 20"}, checks, {"defective": x})


@case("LAB-INT-N03", "Empty signal, wrong shape and invalid sample rates are ERRORs", area="INT", kind="negative",
      provenance="MEASUREMENT_MATHEMATICS.md: explicit sample rate and finite checks")
def neg_shape_rate() -> CaseBody:
    tone = gen.sine(FS, 4096, 1000.0, 0.5)
    checks = [
        expect_error("levels on empty", lambda: levels.measure_levels(np.array([])), errors.EMPTY, "0 samples"),
        expect_error("frequency on 2-D array", lambda: frequency.estimate_frequency(np.zeros((4096, 2)), FS),
                     errors.BAD_SHAPE, "(4096, 2)"),
        expect_error("frequency, Fs = 0", lambda: frequency.estimate_frequency(tone, 0.0), errors.BAD_SAMPLE_RATE, "0"),
        expect_error("frequency, Fs < 0", lambda: frequency.estimate_frequency(tone, -48000.0), errors.BAD_SAMPLE_RATE, "-48000"),
        expect_error("frequency, Fs = NaN", lambda: frequency.estimate_frequency(tone, float("nan")), errors.BAD_SAMPLE_RATE, "NaN"),
        expect_error("frequency on 32 samples", lambda: frequency.estimate_frequency(tone[:32], FS), errors.TOO_SHORT, "32 < 64"),
    ]
    return CaseBody({"defects": ["empty", "2-D", "Fs=0", "Fs<0", "Fs=NaN", "too short"]}, checks)


@case("LAB-INT-N04", "Render contract: truncated length, wrong channels, wrong rate are ERRORs", area="INT",
      kind="negative", dsp_ids=(), provenance="MASTER_SPECIFICATION: no silent truncation")
def neg_contract() -> CaseBody:
    full = gen.sine(FS, 48000, 1000.0, 0.5)
    short = defects.truncate(full, 47999)
    checks = [
        expect_error("truncated render (47999 of 48000)",
                     lambda: validation.check_capture(short, FS, expected_length=48000), errors.LENGTH_MISMATCH, "48000"),
        expect_error("mono where stereo expected",
                     lambda: validation.check_capture(full, FS, expected_channels=2), errors.CHANNEL_MISMATCH, "2"),
        expect_error("44.1 kHz where 48 kHz expected",
                     lambda: validation.check_capture(full, 44100.0, expected_rate=FS), errors.RATE_MISMATCH, "48000"),
    ]
    validation.check_capture(full, FS, expected_length=48000, expected_channels=1, expected_rate=FS)  # control must not raise
    return CaseBody({"expected": {"length": 48000, "channels": 1, "rate": FS}}, checks, {"short": short})


@case("LAB-INT-N05", "Invalid thresholds and missing measurements are ERROR, never PASS", area="INT", kind="negative",
      provenance="ACCEPTANCE_CRITERIA.md: missing or erroneous measurements are ERROR")
def neg_thresholds() -> CaseBody:
    cases = [
        ("NaN tolerance", 1.0, 1.0, Tolerance("abs", float("nan"), "dB", "defective")),
        ("negative tolerance", 1.0, 1.0, Tolerance("abs", -0.1, "dB", "defective")),
        ("infinite tolerance", 1.0, 1.0, Tolerance("rel", math.inf, "", "defective")),
        ("unknown tolerance kind", 1.0, 1.0, Tolerance("approx", 0.1, "", "defective")),
        ("missing measurement", None, 1.0, Tolerance("abs", 0.1, "dB", "valid")),
        ("NaN measurement", float("nan"), 1.0, Tolerance("abs", 0.1, "dB", "valid")),
        ("Inf measurement", math.inf, 1.0, Tolerance("max", 0.1, "dB", "valid")),
        ("relative tolerance vs expected 0", 0.0, 0.0, Tolerance("rel", 0.1, "", "valid")),
    ]
    checks = []
    for name, m, e, tol in cases:
        verdict, _, reason = evaluate(m, e, tol)
        checks.append(check(f"policy on {name}", "verdict", verdict, "ERROR", T("exact", None, "verdict", J_EXACT), reason))
    return CaseBody({"cases": [c[0] for c in cases]}, checks)


@case("LAB-INT-N06", "Integrity counts: NaN, Inf, float32 subnormals, over-full-scale samples", area="INT",
      kind="negative", dsp_ids=("DSP-022",), provenance="construction: injected counts")
def neg_integrity() -> CaseBody:
    x = gen.sine(FS, 4096, 1000.0, 0.5)
    for i in (5, 6, 7):
        x[i] = math.nan
    x[100], x[101] = math.inf, -math.inf
    tiny32 = float(np.finfo(np.float32).tiny)
    for i in range(200, 205):
        x[i] = tiny32 / 4.0
    for i, v in zip(range(300, 304), (1.5, -1.25, 2.0, -3.0)):
        x[i] = v
    rep = validation.integrity_report(x, source_dtype="float32")["channels"][0]
    exact = T("exact", None, "count", J_EXACT)
    return CaseBody({"injected": {"nan": 3, "inf": 2, "float32_subnormal": 5, "over_full_scale": 4}},
                    [check("NaN count", "count", rep["nan_count"], 3, exact, "3"),
                     check("Inf count", "count", rep["inf_count"], 2, exact, "2"),
                     check("float32 subnormal count", "count", rep["subnormal_count"], 5, exact, "5"),
                     check("over full scale count", "count", rep["over_full_scale_count"], 4, exact, "4")],
                    {"defective": x})


# ===========================================================================
# Negative fixtures: defects that must be measured and classified
# ===========================================================================

@case("LAB-LVL-N01", "Gain errors: 0.05 dB detected (FAIL), 0.005 dB within draft tolerance (PASS)", area="LVL",
      kind="negative", provenance="construction: gain applied in dB; draft acceptance +/-0.01 dB")
def neg_gain() -> CaseBody:
    base = 0.5
    ref_rms_db = 20 * math.log10(base / math.sqrt(2))
    checks, arrays = [], {}
    for g_db, verdict in ((0.05, FAIL), (0.005, PASS), (-0.05, FAIL)):
        x = defects.apply_gain_db(gen.coherent_sine(48000, 1000, base, 0.0), g_db)
        arrays[f"gain_{g_db}"] = x
        err = levels.measure_levels(x).rms_dbfs - ref_rms_db
        checks.append(check(f"measured gain error ({g_db:+} dB injected)", "dB", err, g_db,
                            TK("abs", "level_error_db", "dB", J_SUM), f"{g_db} dB"))
        checks.append(policy_check(f"gain {g_db:+} dB", "dB", err,
                                   DRAFT("abs", "gain_db", "dB", "ACCEPTANCE_CRITERIA.md gain target"),
                                   verdict, 0.0))
    return CaseBody({"reference_level_dbfs": ref_rms_db, "injected_gain_db": [0.05, 0.005, -0.05]}, checks, arrays)


@case("LAB-LVL-N02", "Incorrect scaling (unnormalised int16) detected", area="LVL", kind="negative",
      provenance="construction: samples multiplied by 32768")
def neg_scaling() -> CaseBody:
    x = defects.unnormalised_int16_scaling(gen.coherent_sine(48000, 1000, 0.5, 0.0))
    lv = levels.measure_levels(x)
    err = lv.rms_dbfs - 20 * math.log10(0.5 / math.sqrt(2))
    over = validation.integrity_report(x)["channels"][0]["over_full_scale_count"]
    return CaseBody({"defect": "x * 32768"},
                    [check("measured level error", "dB", err, 20 * math.log10(32768.0), TK("abs", "level_error_db", "dB", J_SUM), "+90.309 dB"),
                     policy_check("level with scaling defect", "dB", err,
                                  DRAFT("abs", "gain_db", "dB", "gain target"), FAIL, 0.0),
                     check("over-full-scale samples present", "bool", over > 0, True, T("exact", None, "", J_EXACT), "> 0")],
                    {"defective": x})


@case("LAB-LVL-N03", "DC offset defect quantified exactly", area="LVL", kind="negative", dsp_ids=("DSP-010",),
      provenance="construction: +0.001 added to a coherent sine (zero mean)")
def neg_dc() -> CaseBody:
    x = defects.add_dc(gen.coherent_sine(48000, 1000, 0.5, 0.0), 0.001)
    return CaseBody({"defect": "DC +0.001 FS"},
                    [check("DC mean", "FS", levels.dc_mean(x), 0.001, TK("abs", "exact_float_abs", "FS", J_SUM), "0.001")], {"defective": x})


@case("LAB-FRQ-N01", "Detuning: +0.5 cent detected (FAIL), +0.05 cent within draft tolerance (PASS)", area="FRQ",
      kind="negative", dsp_ids=("DSP-012",), provenance="construction: f = 440 * 2^(c/1200); draft +/-0.1 cent")
def neg_detune() -> CaseBody:
    checks = []
    for c, verdict in ((0.5, FAIL), (0.05, PASS), (-0.2, FAIL)):
        f = 440.0 * 2 ** (c / 1200)
        x = gen.sine(FS, N, f, 0.5, 0.0)
        m = ref.cents(frequency.estimate_frequency(x, FS).frequency_hz, 440.0)
        checks.append(check(f"measured detune ({c:+} cent injected)", "cents", m, c, TK("abs", "frequency_cents", "cents", J_FREQ), f"{c}"))
        checks.append(policy_check(f"tuning {c:+} cent", "cents", m,
                                   DRAFT("abs", "tuning_cents", "cents", "ACCEPTANCE_CRITERIA.md tuning target"),
                                   verdict, 0.0))
    return CaseBody({"reference_hz": 440.0, "injected_cents": [0.5, 0.05, -0.2]}, checks)


@case("LAB-FRQ-N02", "Wrong declared sample rate (48 kHz audio analysed as 44.1 kHz) detected", area="FRQ",
      kind="negative", dsp_ids=("DSP-012",), provenance="measured f scales by Fs_declared/Fs_true")
def neg_wrong_rate() -> CaseBody:
    x = gen.sine(48000.0, N, 1000.0, 0.5, 0.0)
    m = frequency.estimate_frequency(x, 44100.0).frequency_hz
    err = ref.cents(m, 1000.0)
    exp = ref.cents(44100.0 / 48000.0, 1.0)
    return CaseBody({"true_rate": 48000, "declared_rate": 44100, "tone_hz": 1000.0},
                    [check("measured pitch error", "cents", err, exp, TK("abs", "frequency_cents", "cents", J_FREQ), "1200*log2(44100/48000)"),
                     policy_check("pitch with wrong rate", "cents", err,
                                  DRAFT("abs", "tuning_cents", "cents", "tuning target"), FAIL, 0.0)],
                    {"tone": x})


@case("LAB-FRQ-N03", "No tone: silence, DC only and white noise return ERROR NO_FUNDAMENTAL", area="FRQ",
      kind="negative", dsp_ids=("DSP-012",), provenance="no sinusoid present by construction")
def neg_no_tone() -> CaseBody:
    noise = gen.white_noise(N, 0.1, seed=3)
    checks = [
        expect_error("frequency of silence", lambda: frequency.estimate_frequency(gen.silence(N), FS), errors.NO_FUNDAMENTAL, "silence"),
        expect_error("frequency of DC", lambda: frequency.estimate_frequency(gen.dc_signal(N, 0.3), FS), errors.NO_FUNDAMENTAL, "DC"),
        expect_error("frequency of white noise", lambda: frequency.estimate_frequency(noise, FS), errors.NO_FUNDAMENTAL, "noise"),
    ]
    return CaseBody({"signals": ["silence", "DC 0.3", "white noise seed 3"]}, checks, {"noise": noise})


@case("LAB-THD-N01", "Injected -60 dBc third harmonic quantified and fails -90 dBc draft target", area="THD",
      kind="negative", dsp_ids=("DSP-005",), provenance="construction; ACCEPTANCE_CRITERIA.md clean oscillator -90 dBc")
def neg_h3() -> CaseBody:
    x = gen.harmonic_series(FS, N, 997.3, [0.5, 0.0, 0.0005], [0.0, 0.0, 0.7])
    d = distortion.measure_distortion(x, FS)
    return CaseBody({"defect": "H3 at -60 dBc on 997.3 Hz, A=0.5"},
                    [check("THD", "dB", d.thd_db, -60.0, TK("abs", "thd_db_abs", "dB", J_THD), "-60 dBc"),
                     policy_check("THD vs clean-oscillator target", "dBc", d.thd_db,
                                  DRAFT("max", "clean_oscillator_dbc", "dBc", "investigate above -90 dBc"),
                                  FAIL)],
                    {"defective": x})


@case("LAB-THD-N02", "Slight clipping (0.99 FS) quantified and fails -90 dBc draft target", area="THD",
      kind="negative", dsp_ids=("DSP-005",), provenance="reference.analytic.periodic_harmonic_amplitudes")
def neg_clip() -> CaseBody:
    x = defects.hard_clip(gen.coherent_sine(48000, 1000, 1.0, 0.0), 0.99)
    e = ref.thd_ratio(ref.periodic_harmonic_amplitudes(x[:48], 20))
    d = distortion.measure_distortion(x, FS)
    return CaseBody({"defect": "full-scale 1 kHz sine clipped at 0.99"},
                    [check("THD", "ratio", d.thd_ratio, e, thd_tol(e), "direct projection"),
                     policy_check("THD vs clean-oscillator target", "dBc", d.thd_db,
                                  DRAFT("max", "clean_oscillator_dbc", "dBc", "investigate above -90 dBc"),
                                  FAIL)],
                    {"defective": x}, measurements={"thd_db": d.thd_db})


@case("LAB-THD-N03", "THD without a valid fundamental is ERROR (noise only, out-of-band tone)", area="THD",
      kind="negative", dsp_ids=("DSP-005", "DSP-006"), provenance="construction")
def neg_thd_invalid() -> CaseBody:
    noise = gen.white_noise(N, 0.1, seed=8)
    hf = gen.sine(FS, N, 21000.0, 0.5)
    return CaseBody({"signals": ["white noise seed 8", "21 kHz tone with 20-20k band"]},
                    [expect_error("THD of noise", lambda: distortion.measure_distortion(noise, FS), errors.NO_FUNDAMENTAL, "noise"),
                     expect_error("THD of 21 kHz tone, band 20-20k", lambda: distortion.measure_distortion(hf, FS),
                                  errors.OUT_OF_BAND, "21 kHz > 20 kHz")],
                    {"noise": noise, "hf": hf})


@case("LAB-LAT-N01", "Off-by-one latency vs declared latency fails zero-discrepancy draft target", area="LAT",
      kind="negative", dsp_ids=("DSP-015",), provenance="construction: actual 65, declared 64")
def neg_latency_off_by_one() -> CaseBody:
    x = gen.white_noise(8192, 0.3, seed=21)
    y = defects.delay_integer(x, 65)
    r = latency.measure_latency(x, y, FS)
    disc = r.latency_samples - 64.0
    return CaseBody({"declared_latency": 64, "actual_delay": 65},
                    [check("discrepancy vs declared", "samples", disc, 1.0, TK("abs", "latency_integer_samples", "samples", J_LAT_INT), "+1"),
                     policy_check("latency discrepancy", "samples", disc,
                                  DRAFT("abs", "latency_discrepancy_samples", "samples",
                                        "ACCEPTANCE_CRITERIA.md: zero sample discrepancy"), FAIL, 0.0)],
                    {"stimulus": x})


@case("LAB-LAT-N02", "Response without the stimulus is ERROR NO_CORRELATION", area="LAT", kind="negative",
      dsp_ids=("DSP-015",), provenance="construction: independent noise / silence")
def neg_latency_uncorrelated() -> CaseBody:
    x = gen.white_noise(8192, 0.3, seed=31)
    other = gen.white_noise(8192, 0.3, seed=32)
    return CaseBody({"stimulus_seed": 31, "response": ["independent noise seed 32", "silence"]},
                    [expect_error("latency, uncorrelated response", lambda: latency.measure_latency(x, other, FS),
                                  errors.NO_CORRELATION, "independent noise"),
                     expect_error("latency, silent response", lambda: latency.measure_latency(x, gen.silence(8192), FS),
                                  errors.NO_CORRELATION, "silence")],
                    {"stimulus": x, "other": other})



# ===========================================================================
# Cases added for the M1 independent review (LAB-M1-001 ... LAB-M1-006)
# ===========================================================================

J_FUND = ("Noiseless harmonic signal: the comb inference is refined by a Hann-weighted variable-projection "
          "fit, numerical floor ~1e-10 cent. Bound 1e-4 cent (as LAB-FRQ-001).")
EXACT = T("exact", None, "", J_EXACT)


def _saw(f0: float, n_harm: int, n: int = N) -> np.ndarray:
    return gen.harmonic_series(FS, n, f0, [1.0 / k for k in range(1, n_harm + 1)])


def _square(f0: float, n_harm: int) -> np.ndarray:
    return gen.harmonic_series(FS, N, f0, [1.0 / k if k % 2 else 0.0 for k in range(1, n_harm + 1)])


def _triangle(f0: float, n_harm: int) -> np.ndarray:
    amps = [1.0 / k ** 2 if k % 2 else 0.0 for k in range(1, n_harm + 1)]
    phases = [math.pi if (k % 4 == 3) else 0.0 for k in range(1, n_harm + 1)]
    return gen.harmonic_series(FS, N, f0, amps, phases)


AMBIGUOUS_TONES = ([200.0, 400.0, 300.0], [1.0, 0.8, 0.15])


@case("LAB-FRQ-006", "Weak fundamental: H2 or H3 strongest - dominant frequency and fundamental reported separately",
      area="FRQ", kind="analytic", dsp_ids=("DSP-012", "DSP-005"),
      provenance="construction: harmonic series with stated amplitudes; THD by definition")
def frq_weak_fundamental() -> CaseBody:
    checks, arrays = [], {}
    for amps, strongest in (([0.3, 1.0, 0.5], 2), ([0.2, 0.3, 1.0, 0.4], 3)):
        x = gen.harmonic_series(FS, N, 220.0, amps, [0.0, 0.4, 0.8, 1.2][: len(amps)])
        tag = f"H{strongest} strongest"
        arrays[tag] = x
        dom = frequency.estimate_frequency(x, FS).frequency_hz
        fr = fundamental.infer_fundamental(x, FS)
        checks += [
            check(f"{tag}: dominant frequency", "cents", ref.cents(dom, strongest * 220.0), 0.0,
                  TK("abs", "frequency_cents", "cents", J_FREQ), f"{strongest * 220.0} Hz (harmonic {strongest})"),
            check(f"{tag}: inferred fundamental", "cents", ref.cents(fr.fundamental_hz, 220.0), 0.0,
                  TK("abs", "frequency_cents", "cents", J_FUND), "220 Hz"),
            check(f"{tag}: status", "", fr.status, "resolved", EXACT, "resolved"),
            check(f"{tag}: presence", "", fr.presence, "weak", EXACT, "weak (fundamental below the strongest harmonic)"),
            check(f"{tag}: strongest harmonic order", "", fr.strongest_harmonic_order, strongest, EXACT, str(strongest)),
        ]
        e = ref.thd_ratio(amps)
        checks.append(check(f"{tag}: THD relative to the true fundamental", "ratio",
                            distortion.measure_distortion(x, FS).thd_ratio, e, thd_tol(e), f"{e:.6f} (> 1: harmonics exceed fundamental)"))
    return CaseBody({"f0_hz": 220.0, "signals": {"H2 strongest": [0.3, 1.0, 0.5], "H3 strongest": [0.2, 0.3, 1.0, 0.4]}},
                    checks, arrays)


@case("LAB-FRQ-007", "Harmonic-rich oscillators: sawtooth, square and triangle fundamentals", area="FRQ",
      kind="analytic", dsp_ids=("DSP-012",), provenance="construction: band-limited Fourier series")
def frq_oscillators() -> CaseBody:
    checks, arrays = [], {}
    for name, f0, x in (("sawtooth 55 Hz (100 harmonics)", 55.0, _saw(55.0, 100)),
                        ("square 110 Hz (odd harmonics to 59)", 110.0, _square(110.0, 59)),
                        ("triangle 440 Hz (odd harmonics to 49)", 440.0, _triangle(440.0, 49))):
        arrays[name] = x
        fr = fundamental.infer_fundamental(x, FS)
        checks += [check(f"{name}: fundamental", "cents", ref.cents(fr.fundamental_hz, f0), 0.0,
                         TK("abs", "frequency_cents", "cents", J_FUND), f"{f0} Hz"),
                   check(f"{name}: status", "", fr.status, "resolved", EXACT, "resolved"),
                   check(f"{name}: presence", "", fr.presence, "dominant", EXACT, "dominant")]
    return CaseBody({"Fs": FS, "N": N}, checks, arrays)


@case("LAB-FRQ-008", "Missing fundamental inferred from H2..H6 and reported as missing", area="FRQ",
      kind="analytic", dsp_ids=("DSP-012",), provenance="construction: harmonics 2..6 of 110 Hz, no energy at 110 Hz")
def frq_missing_fundamental() -> CaseBody:
    x = gen.harmonic_series(FS, N, 110.0, [0.0, 1.0, 0.8, 0.6, 0.4, 0.3])
    fr = fundamental.infer_fundamental(x, FS)
    dom = frequency.estimate_frequency(x, FS).frequency_hz
    return CaseBody({"f0_hz": 110.0, "amplitudes": [0.0, 1.0, 0.8, 0.6, 0.4, 0.3]},
                    [check("inferred fundamental", "cents", ref.cents(fr.fundamental_hz, 110.0), 0.0,
                           TK("abs", "frequency_cents", "cents", J_FUND), "110 Hz"),
                     check("presence", "", fr.presence, "missing", EXACT, "missing"),
                     check("status", "", fr.status, "resolved", EXACT, "resolved"),
                     check("dominant frequency is the 2nd harmonic", "cents", ref.cents(dom, 220.0), 0.0,
                           TK("abs", "frequency_cents", "cents", J_FREQ), "220 Hz")],
                    {"stimulus": x})


@case("LAB-FRQ-009", "Interfering inharmonic tone: fundamental unaffected, interferer reported as unexplained",
      area="FRQ", kind="analytic", dsp_ids=("DSP-012",), provenance="construction")
def frq_interferer() -> CaseBody:
    f_int = 1234.5678
    x = _saw(220.0, 20) + gen.sine(FS, N, f_int, 0.3, 0.4)
    fr = fundamental.infer_fundamental(x, FS)
    unexplained = [p["frequency_hz"] for p in fr.unexplained_peaks]
    nearest = min(unexplained, key=lambda f: abs(f - f_int)) if unexplained else None
    return CaseBody({"oscillator": "sawtooth 220 Hz, 20 harmonics", "interferer_hz": f_int, "interferer_amplitude": 0.3},
                    [check("fundamental", "cents", ref.cents(fr.fundamental_hz, 220.0), 0.0,
                           TK("abs", "frequency_cents", "cents", J_FUND), "220 Hz"),
                     check("status", "", fr.status, "resolved", EXACT, "resolved"),
                     check("interferer listed as unexplained peak", "Hz", nearest, f_int,
                           T("abs", K("peak_interpolation_bins") * FS / N, "Hz", "Peak interpolation, within 1/4 bin.",
                             key="peak_interpolation_bins * Fs/N"), f"{f_int} Hz")],
                    {"stimulus": x})


@case("LAB-FRQ-010", "Explicit fundamental hint resolves an octave-ambiguous spectrum", area="FRQ", kind="analytic",
      dsp_ids=("DSP-012",), provenance="construction: tones 200 Hz (1.0), 400 Hz (0.8), 300 Hz (0.15)")
def frq_hint() -> CaseBody:
    x = gen.multitone(FS, N, *AMBIGUOUS_TONES)
    checks = []
    for hint, expect, presence in ((200.0, 200.0, "dominant"), (100.0, 100.0, "missing")):
        fr = fundamental.infer_fundamental(x, FS, f0_hint=hint)
        checks += [check(f"hint {hint:g} Hz: fundamental", "cents", ref.cents(fr.fundamental_hz, expect), 0.0,
                         TK("abs", "frequency_cents", "cents", J_FUND), f"{expect} Hz"),
                   check(f"hint {hint:g} Hz: status", "", fr.status, "resolved_by_hint", EXACT, "resolved_by_hint"),
                   check(f"hint {hint:g} Hz: presence", "", fr.presence, presence, EXACT, presence)]
    d = distortion.measure_distortion(x, FS, f0_hint=200.0)
    checks.append(check("THD with hint 200 Hz", "ratio", d.thd_ratio, 0.8, thd_tol(0.8),
                        "0.8 (400 Hz is H2; 300 Hz is not a harmonic of 200 Hz)"))
    return CaseBody({"tones_hz": AMBIGUOUS_TONES[0], "amplitudes": AMBIGUOUS_TONES[1]}, checks, {"stimulus": x})


@case("LAB-FRQ-N04", "Octave-ambiguous spectrum is reported as ambiguous, never silently resolved", area="FRQ",
      kind="negative", dsp_ids=("DSP-012", "DSP-005"),
      provenance="construction: 100 Hz (missing-fundamental reading) and 200 Hz both explain >= 98 % of peak power")
def frq_ambiguous() -> CaseBody:
    x = gen.multitone(FS, N, *AMBIGUOUS_TONES)
    fr = fundamental.infer_fundamental(x, FS)
    alts = [a["frequency_hz"] for a in fr.alternatives]
    return CaseBody({"tones_hz": AMBIGUOUS_TONES[0], "amplitudes": AMBIGUOUS_TONES[1]},
                    [check("status", "", fr.status, "ambiguous", EXACT, "ambiguous"),
                     check("reliable", "", fr.reliable, False, EXACT, "False"),
                     check("200 Hz listed as competing fundamental", "", any(abs(a - 200.0) < 0.01 for a in alts), True,
                           EXACT, "True"),
                     expect_error("THD without a hint", lambda: distortion.measure_distortion(x, FS),
                                  errors.AMBIGUOUS_FUNDAMENTAL, "ambiguous fundamental")],
                    {"stimulus": x})


@case("LAB-FRQ-N05", "Missing fundamental makes THD an ERROR; an inconsistent hint is an ERROR", area="FRQ",
      kind="negative", dsp_ids=("DSP-012", "DSP-005"), provenance="construction")
def frq_fundamental_errors() -> CaseBody:
    missing = gen.harmonic_series(FS, N, 110.0, [0.0, 1.0, 0.8, 0.6, 0.4, 0.3])
    saw = _saw(220.0, 20)
    return CaseBody({"missing": "harmonics 2..6 of 110 Hz", "hint_case": "sawtooth 220 Hz with hint 150 Hz"},
                    [expect_error("THD of a missing-fundamental signal", lambda: distortion.measure_distortion(missing, FS),
                                  errors.NO_FUNDAMENTAL, "THD undefined without a fundamental"),
                     expect_error("hint 150 Hz on a 220 Hz sawtooth", lambda: fundamental.infer_fundamental(saw, FS, f0_hint=150.0),
                                  errors.HINT_INCONSISTENT, "no harmonic series near the hint")],
                    {"missing": missing})


# ---- LAB-M1-002 / LAB-M1-004: latency validity and ambiguity -------------------

def _echoes(x: np.ndarray, taps: list[tuple[int, float]]) -> np.ndarray:
    y = np.zeros(x.size + max(d for d, _ in taps) + 1)
    for d, g in taps:
        y[d:d + x.size] += g * x
    return y


@case("LAB-LAT-006", "All-pass response: fitted delay and phase residual equal the closed-form values", area="LAT",
      kind="analytic", dsp_ids=("DSP-015",),
      provenance="reference.analytic.allpass1_impulse_response / allpass1_response / pure_delay_fit_from_response")
def lat_allpass_metric() -> CaseBody:
    a = 0.5
    h = ref.allpass1_impulse_response(a, 4096)
    r = latency.measure_latency(gen.impulse(4096, 0), h, FS, strict=False)
    m = 8192
    om = 2.0 * np.pi * np.arange(m // 2 + 1) / m
    d_ref, res_ref = ref.pure_delay_fit_from_response(ref.allpass1_response(a, om), om, r.integer_lag_samples)
    tol = TK("abs", "closed_form_metric_abs", "", "Closed-form response vs FFT of the closed-form impulse response; float64 floor.")
    return CaseBody({"filter": "first-order all-pass a = 0.5", "stimulus": "unit impulse", "fft_length": m},
                    [check("integer lag", "samples", r.integer_lag_samples, 1, EXACT, "argmax |h| = 1 (h[1] = 0.75)"),
                     check("fitted fractional part", "samples", r.fractional_samples, d_ref, tol, "closed form"),
                     check("weighted RMS phase residual", "rad", r.phase_residual_rms_rad, res_ref, tol, "closed form"),
                     check("reliable", "", r.reliable, False, EXACT, "False (residual far above 0.05 rad)")],
                    {"impulse_response": h})


@case("LAB-LAT-007", "Broadband stimuli give a unique, reliable latency (noise, exponential sweep)", area="LAT",
      kind="analytic", dsp_ids=("DSP-015",), provenance="construction: exact integer delays")
def lat_broadband() -> CaseBody:
    checks, arrays = [], {}
    for name, x, d in (("white noise", gen.white_noise(16384, 0.3, seed=77), 333),
                       ("exponential sweep 20 Hz-20 kHz", gen.exponential_sweep(FS, 16384, 20.0, 20000.0, 0.5), 123)):
        arrays[name] = x
        r = latency.measure_latency(x, defects.delay_integer(x, d), FS)
        checks += [check(f"{name}: latency", "samples", r.latency_samples, float(d), TK("abs", "latency_integer_samples", "samples", J_LAT_INT), str(d)),
                   check(f"{name}: secondary peak ratio", "", r.secondary_peak_ratio, None,
                         TK("max", "broadband_secondary_ratio_max", "", "Broadband stimulus: sidelobes far below the 0.5 ambiguity limit."), "< 0.25"),
                   check(f"{name}: phase residual", "rad", r.phase_residual_rms_rad, None,
                         TK("max", "phase_residual_exact_rad", "rad", "Exact delayed copy."), "0")]
    return CaseBody({"stimuli": list(arrays)}, checks, arrays)


@case("LAB-LAT-N03", "Dispersive responses (all-pass, Butterworth IIR) are ERROR LATENCY_MODEL_INVALID", area="LAT",
      kind="negative", dsp_ids=("DSP-015",), provenance="non-linear phase by construction (group delay varies with frequency)")
def lat_dispersive() -> CaseBody:
    x = gen.white_noise(16384, 0.3, seed=5)
    b, a = ssig.butter(4, 0.5)
    return CaseBody({"stimulus": "white noise rms 0.3 seed 5", "filters": ["all-pass a=0.5", "Butterworth 4th order, Fs/4"]},
                    [expect_error("first-order all-pass a = 0.5", lambda: latency.measure_latency(x, ssig.lfilter([0.5, 1.0], [1.0, 0.5], x), FS),
                                  errors.LATENCY_MODEL_INVALID, "group delay 1/3 .. 3 samples"),
                     expect_error("4th-order Butterworth low-pass", lambda: latency.measure_latency(x, ssig.lfilter(b, a, x), FS),
                                  errors.LATENCY_MODEL_INVALID, "minimum-phase IIR")],
                    {"stimulus": x})


@case("LAB-LAT-N04", "Comb filtering and multiple delayed components are rejected", area="LAT", kind="negative",
      dsp_ids=("DSP-015",), provenance="construction: y = sum g_i x[n - d_i]")
def lat_multipath() -> CaseBody:
    x = gen.white_noise(16384, 0.3, seed=5)
    cases_ = [("comb g = 0.1 at 37", [(0, 1.0), (37, 0.1)], errors.LATENCY_MODEL_INVALID),
              ("comb g = 0.3 at 37", [(0, 1.0), (37, 0.3)], errors.LATENCY_MODEL_INVALID),
              ("comb g = 0.7 at 37", [(0, 1.0), (37, 0.7)], errors.LATENCY_AMBIGUOUS),
              ("echoes 1.0 at 20, 0.95 at 83", [(20, 1.0), (83, 0.95)], errors.LATENCY_AMBIGUOUS),
              ("echoes 1.0 at 20, 0.3 at 83", [(20, 1.0), (83, 0.3)], errors.LATENCY_MODEL_INVALID)]
    checks = [expect_error(name, (lambda t=taps: latency.measure_latency(x, _echoes(x, t), FS)), code, name)
              for name, taps, code in cases_]
    return CaseBody({"stimulus": "white noise rms 0.3 seed 5", "responses": [c[0] for c in cases_]}, checks, {"stimulus": x})


@case("LAB-LAT-N05", "Periodic and sparse-spectrum stimuli are ERROR LATENCY_AMBIGUOUS", area="LAT", kind="negative",
      dsp_ids=("DSP-015",), provenance="construction: exact delays; stimulus autocorrelation has repeated peaks")
def lat_ambiguous_stimuli() -> CaseBody:
    sine = gen.sine(FS, 8192, 1000.0, 0.5)
    train = np.zeros(800)
    train[::100] = 1.0
    kw = dict(fs=FS, n=4096, center=1024.0, sigma=32.0, carriers_hz=[1000, 3000, 6000, 10000, 15000],
              amplitudes=[1.0, 0.8, 0.6, 0.5, 0.4], phases=[0.0, 0.4, 0.8, 1.2, 1.6])
    burst = gen.gaussian_burst(**kw)
    ck = dict(fs=FS, n=4096, center=1024.0, sigma=64.0, f_start=1000.0, f_end=15000.0)
    chirp = gen.gaussian_chirp(**ck)
    checks = [
        expect_error("1 kHz sine delayed 10", lambda: latency.measure_latency(sine, defects.delay_integer(sine, 10), FS),
                     errors.LATENCY_AMBIGUOUS, "period 48 samples"),
        expect_error("impulse train (period 100) delayed 33", lambda: latency.measure_latency(train, defects.delay_integer(train, 33), FS),
                     errors.LATENCY_AMBIGUOUS, "period 100 samples"),
        expect_error("former LAB-LAT-003 multi-carrier burst delayed 37.75",
                     lambda: latency.measure_latency(burst, gen.gaussian_burst(**kw, delay=37.75), FS),
                     errors.LATENCY_AMBIGUOUS, "carriers at multiples of 1 kHz"),
        expect_error("band-pass Gaussian chirp 1-15 kHz delayed 12.5",
                     lambda: latency.measure_latency(chirp, gen.gaussian_chirp(**ck, delay=12.5), FS),
                     errors.LATENCY_AMBIGUOUS, "carrier-cycle ambiguity (no energy below 1 kHz)"),
    ]
    return CaseBody({"stimuli": ["sine 1 kHz", "impulse train period 100", "5-carrier Gaussian burst", "Gaussian chirp 1-15 kHz"]},
                    checks, {"sine": sine, "train": train, "burst": burst, "chirp": chirp})


# ---- LAB-M1-003: harmonic model identifiability and conditioning ---------------

@case("LAB-FIT-001", "Well-posed harmonic fits report rank, effective observations and condition number",
      area="FIT", kind="analytic", provenance="Hann: (sum w)^2 / sum w^2 = 2N/3 exactly; orthogonal columns give cond = 1")
def fit_diagnostics_ok() -> CaseBody:
    x = gen.harmonic_series(FS, N, 1000.37, [1.0, 0.01, 0.005])
    fit, _, _ = frequency.fit_at_frequency(x, FS, 1000.37, 19, frequency.fit_weights("hann", N))
    dg = fit.diagnostics
    return CaseBody({"f0_hz": 1000.37, "harmonics": 19, "N": N, "weights": "hann"},
                    [check("parameters", "", dg.parameters, 39, EXACT, "2K+1"),
                     check("rank", "", dg.rank, 39, EXACT, "full rank"),
                     check("effective observations", "", dg.effective_observations, 2 * N / 3,
                           TK("rel", "float64_sum_rel", "relative", J_SUM), "2N/3"),
                     check("condition number", "", dg.condition_number, 1.0,
                           TK("abs", "condition_number_abs", "", "Columns 1000 bins apart: near-orthogonal; measured ~1 + 1e-10."), "1")],
                    {"stimulus": x})


@case("LAB-FIT-N01", "Underdetermined and observation-starved harmonic models are ERRORs", area="FIT",
      kind="negative", provenance="identifiability: N >= p and N_eff >= 2p, p = 2K + 1")
def fit_underdetermined() -> CaseBody:
    s20 = gen.sine(FS, 20, 1000.0, 0.5)
    s128 = gen.sine(FS, 128, 375.0, 0.5)
    return CaseBody({"cases": ["K=15 on 20 samples", "K=40 on 128 samples (Hann and unweighted)"]},
                    [expect_error("K=15 (31 coefficients) on 20 samples",
                                  lambda: frequency.fit_at_frequency(s20, FS, 1000.0, 15), errors.UNDERDETERMINED, "31 > 20"),
                     expect_error("K=40 on 128 samples, Hann (N_eff 85.3 < 162)",
                                  lambda: frequency.fit_at_frequency(s128, FS, 375.0, 40, frequency.fit_weights("hann", 128)),
                                  errors.INSUFFICIENT_OBSERVATIONS, "85.3 < 162"),
                     expect_error("K=40 on 128 samples, unweighted (128 < 162)",
                                  lambda: frequency.fit_at_frequency(s128, FS, 375.0, 40), errors.INSUFFICIENT_OBSERVATIONS,
                                  "128 < 162")],
                    {"s20": s20, "s128": s128})


@case("LAB-FIT-N02", "Rank-deficient and ill-conditioned harmonic models are ERRORs", area="FIT", kind="negative",
      provenance="f0 = 0 duplicates the DC column; sin(pi n) column at Nyquist is numerically null; "
                 "0.001 Hz over 4096 samples makes cos nearly constant")
def fit_ill_conditioned() -> CaseBody:
    x = gen.sine(FS, 4096, 1000.0, 0.5)
    return CaseBody({"cases": ["f0 = 0", "3rd harmonic of 8 kHz at Nyquist", "f0 = 0.001 Hz on 4096 samples",
                               "2nd harmonic 2e-15 below Nyquist in a distortion measurement"]},
                    [expect_error("f0 = 0 Hz (cos column equals DC column)",
                                  lambda: frequency.fit_at_frequency(x, FS, 0.0, 1), errors.RANK_DEFICIENT, "rank 2 < 3"),
                     expect_error("harmonic exactly at Nyquist (f0 = 8 kHz, K = 3)",
                                  lambda: frequency.fit_at_frequency(x, FS, 8000.0, 3), errors.ILL_CONDITIONED, "null sine column"),
                     expect_error("f0 = 0.001 Hz on 4096 samples (8.5e-5 cycle)",
                                  lambda: frequency.fit_at_frequency(x, FS, 0.001, 1), errors.ILL_CONDITIONED,
                                  "cos column ~ constant")],
                    {"stimulus": x})


# ---- LAB-M1-005: limited-order THD ------------------------------------------------

@case("LAB-THD-007", "Low-frequency sawtooth with energy above harmonic 50: limited-order THD flagged, full-band "
      "estimate and THD+N match analytic values", area="THD", kind="analytic", dsp_ids=("DSP-005", "DSP-006"),
      provenance="reference.analytic.thd_ratio over orders 2..50 and 2..300; reference.analytic.hann_energy_outside")
def thd_order_limited() -> CaseBody:
    f0, n_harm = 55.0, 300
    amps = [1.0 / k for k in range(1, n_harm + 1)]
    x = gen.harmonic_series(FS, N, f0, amps)
    d = distortion.measure_distortion(x, FS)
    e_lim = ref.thd_ratio(amps[:50])
    e_full = ref.thd_ratio(amps)
    leak = ref.hann_energy_outside(3)
    excl = math.fsum(a * a for a in amps[50:])
    k_band = int(math.floor(20000.0 / f0))
    rel_full = leak * excl / (2.0 * e_full * e_full)
    return CaseBody({"f0_hz": f0, "harmonics": n_harm, "amplitudes": "1/k", "band_hz": [20, 20000], "max_harmonic": 50},
                    [check("limited-order THD (orders 2..50)", "ratio", d.thd_ratio, e_lim, thd_tol(e_lim), "sqrt(sum_{2..50} 1/k^2)"),
                     check("thd_is_order_limited", "", d.thd_is_order_limited, True, EXACT, "True"),
                     check("harmonics in band", "count", d.harmonics_in_band, k_band - 1, EXACT, f"floor(20000/55) - 1 = {k_band - 1}"),
                     check("harmonics excluded by cap", "count", d.harmonics_excluded_by_cap, k_band - 50, EXACT, str(k_band - 50)),
                     check("excluded harmonic power ratio", "ratio", d.excluded_harmonics_power_ratio, excl,
                           T("rel", K("estimate_leakage_factor") * leak, "relative", f"Hann energy outside +/-3 bins <= {leak:.3g} (direct DFT); bound 10x.",
                             key="estimate_leakage_factor * leakage"),
                           "sum_{51..300} 1/k^2"),
                     check("full-band THD estimate", "ratio", d.thd_full_band_estimate_ratio, e_full,
                           T("rel", max(K("estimate_leakage_factor") * rel_full, K("estimate_rel_floor")), "relative",
                             f"Excluded-order leakage {leak:.3g} of {excl:.4g} gives {rel_full:.2g} relative; bound 10x.",
                               key="max(estimate_leakage_factor * leakage, estimate_rel_floor)"),
                           "sqrt(sum_{2..300} 1/k^2)"),
                     check("THD+N (all orders, in band)", "ratio", d.thdn_ratio, e_full, thdn_tol(e_full),
                           "= full-order THD (no noise)")],
                    {"stimulus": x}, measurements={"limited_minus_full_ratio": d.thd_ratio - e_full})


# ---- LAB-M1-006: band power at band edges ----------------------------------------

@case("LAB-FFT-007", "Band power edge rule: fractional weighting is unbiased for white noise; a tone on the edge "
      "counts half", area="FFT", kind="analytic", dsp_ids=(),
      provenance="reference.analytic.hann_white_noise_band_power_stats (exact mean and variance); Hann coherent leakage 1/6, 4/6, 1/6")
def fft_band_edges() -> CaseBody:
    n, seeds = 4096, 2000
    df = FS / n
    lo, hi = 1000 * df, 1010 * df
    checks = []
    means = {}
    for edge in ("fractional", "inclusive"):
        vals = [spectrum.band_power(spectrum.power_spectral_density(gen.white_noise(n, 1.0, seed=s), FS, "hann"),
                                    lo, hi, edge=edge) for s in range(seeds)]
        mu, var = ref.hann_white_noise_band_power_stats(n, FS, 1.0, lo, hi, edge)
        se = math.sqrt(var / seeds)
        means[edge] = float(np.mean(vals))
        checks.append(check(f"{edge}: mean band power over {seeds} seeds", "FS^2", means[edge], mu,
                            T("abs", K("statistical_k_sigma") * se, "FS^2", f"5 standard errors from the exact estimator variance (se {se:.3g}).",
                              key="statistical_k_sigma * standard_error"),
                            f"{mu:.6g}"))
    cont = (hi - lo) / (FS / 2)
    checks.append(check("fractional expectation equals sigma^2 (hi-lo)/(Fs/2)", "FS^2",
                        ref.hann_white_noise_band_power_stats(n, FS, 1.0, lo, hi, "fractional")[0], cont,
                        TK("rel", "float64_sum_rel", "relative", J_SUM), "unbiased"))
    tone = gen.coherent_sine(n, 1010, 1.0)
    p = spectrum.power_spectral_density(tone, FS, "hann")
    checks += [check("tone on the upper edge, fractional", "fraction", spectrum.band_power(p, lo, hi, edge="fractional") / 0.5,
                     0.5, TK("abs", "band_edge_fraction_abs", "", J_SUM), "1/6 + (4/6)/2 = 1/2"),
               check("tone on the upper edge, inclusive", "fraction", spectrum.band_power(p, lo, hi, edge="inclusive") / 0.5,
                     5.0 / 6.0, TK("abs", "band_edge_fraction_abs", "", J_SUM), "1/6 + 4/6 = 5/6"),
               check("tone 3 bins inside", "fraction",
                     spectrum.band_power(spectrum.power_spectral_density(gen.coherent_sine(n, 1007, 1.0), FS, "hann"), lo, hi) / 0.5,
                     1.0, TK("abs", "band_edge_fraction_abs", "", J_SUM), "1"),
               check("tone 3 bins outside", "fraction",
                     spectrum.band_power(spectrum.power_spectral_density(gen.coherent_sine(n, 1013, 1.0), FS, "hann"), lo, hi) / 0.5,
                     0.0, TK("abs", "band_edge_fraction_abs", "", J_SUM), "0")]
    return CaseBody({"N": n, "Fs": FS, "band_bins": [1000, 1010], "seeds": seeds, "window": "hann"}, checks,
                    measurements={"mean_ratio_fractional": means["fractional"] / cont,
                                  "mean_ratio_inclusive": means["inclusive"] / cont})


# ---- M1 acceptance response: band power at DC and Nyquist ------------------------

J_EDGE = ("A band edge on a bin boundary near Fs/2 is computed in float64 both as the band limit and as the bin "
          "interval limit; they can differ by ~2 ulp(Fs/2), so the adjacent bin may be counted with a fraction up to "
          "~2 ulp(Fs/2)/df (about 6e-13 at N = 4097). Bound 4 ulp(Fs/2)/df of that bin's power plus the zero floor.")
J_ZERO = ("Off-bin leakage of a coherent unit-scale signal is FFT rounding, |X_k| ~ N*eps*|x| (power ~1e-26 at "
          "N = 1025); bound 1e-24 FS^2 (-240 dBFS), far below any meaningful power.")


@case("LAB-FFT-008", "Band power at DC and Nyquist (even and odd N): full-band conservation, additivity, narrow "
      "endpoint bands, DC-only and Nyquist-only signals", area="FFT", kind="analytic", dsp_ids=(),
      provenance="construction (mean square of constant, alternating and highest-bin cosine signals); "
                 "reference.analytic.windowed_mean_square (time-domain Parseval, sum(w^2 x^2)/sum(w^2))")
def fft_band_endpoints() -> CaseBody:
    """Bin k represents [f_k - df/2, f_k + df/2] clipped to [0, Fs/2]: the DC bin
    and (even N) the Nyquist bin are half-width, and for odd N the last bin is a
    full-width interval ending at Fs/2. The checks pin that definition with
    signals whose power lies entirely in an endpoint bin."""
    checks = []
    arrays = {}
    nyq = FS / 2.0
    for n in (1024, 1025):
        df = FS / n
        parity = "even" if n % 2 == 0 else "odd"
        x = gen.white_noise(n, 1.0, seed=20261201 + n)
        arrays[f"noise_N{n}"] = x
        rect = spectrum.power_spectral_density(x, FS, "rectangular")
        hann = spectrum.power_spectral_density(x, FS, "hann")
        full = spectrum.band_power(hann, 0.0, nyq)
        checks += [
            check(f"N={n}: rectangular PSD over [0, Fs/2] vs mean(x^2)", "FS^2", spectrum.band_power(rect, 0.0, nyq),
                  float(np.mean(x * x)), TK("rel", "float64_sum_rel", "relative", J_SUM), "Parseval"),
            check(f"N={n}: Hann PSD over [0, Fs/2] vs sum(w^2 x^2)/sum(w^2)", "FS^2", full,
                  ref.windowed_mean_square(x, ref.HANN), TK("rel", "float64_sum_rel", "relative", J_SUM),
                  "windowed Parseval"),
        ]
        for label, f in (("inside the DC bin (df/4)", df / 4.0), ("at the DC bin edge (df/2)", df / 2.0),
                         ("inside the last bin (Fs/2 - df/4)", nyq - df / 4.0)):
            checks.append(check(f"N={n}: [0, f] + [f, Fs/2] with f {label}", "FS^2",
                                spectrum.band_power(hann, 0.0, f) + spectrum.band_power(hann, f, nyq), full,
                                TK("rel", "float64_sum_rel", "relative", J_SUM), "additivity"))
        c = 0.25
        dc = gen.dc_signal(n, c)
        arrays[f"dc_N{n}"] = dc
        p = spectrum.power_spectral_density(dc, FS, "rectangular")
        checks += [
            check(f"N={n}: DC signal, band [0, df/2] (whole DC bin)", "FS^2", spectrum.band_power(p, 0.0, df / 2.0),
                  c * c, TK("rel", "float64_sum_rel", "relative", J_SUM), "c^2"),
            check(f"N={n}: DC signal, band [0, df/4] (half the DC bin interval)", "FS^2",
                  spectrum.band_power(p, 0.0, df / 4.0), c * c / 2.0, TK("rel", "float64_sum_rel", "relative", J_SUM),
                  "c^2 / 2"),
            check(f"N={n}: DC signal, band [df/2, Fs/2]", "FS^2", spectrum.band_power(p, df / 2.0, nyq), None,
                  TK("max", "zero_power_abs", "FS^2", J_ZERO), "0"),
        ]
        a = 0.5
        m = np.arange(n)
        if n % 2 == 0:
            top = a * np.where(m % 2 == 0, 1.0, -1.0)   # a (-1)^n: Nyquist bin only
            power, width, what = a * a, df / 2.0, "Nyquist signal a(-1)^n; Nyquist bin is half-width"
        else:
            k = (n - 1) // 2                            # highest bin; full-width interval ending at Fs/2
            top = a * np.cos(2.0 * np.pi * ((k * m) % n) / n)
            power, width, what = a * a / 2.0, df, "highest-bin cosine; last bin is full-width (odd N)"
        arrays[f"top_N{n}"] = top
        p = spectrum.power_spectral_density(top, FS, "rectangular")
        checks += [
            check(f"N={n} ({parity}): {what}: whole last bin", "FS^2", spectrum.band_power(p, nyq - width, nyq),
                  power, TK("rel", "float64_sum_rel", "relative", J_SUM), f"{power:g}"),
            check(f"N={n} ({parity}): last bin, upper half of its interval", "FS^2",
                  spectrum.band_power(p, nyq - width / 2.0, nyq), power / 2.0,
                  TK("rel", "float64_sum_rel", "relative", J_SUM), f"{power / 2.0:g}"),
            check(f"N={n} ({parity}): everything below the last bin", "FS^2", spectrum.band_power(p, 0.0, nyq - width),
                  None, T("max", K("edge_rounding_ulps") * math.ulp(nyq) / df * power + K("zero_power_abs"), "FS^2",
                          J_EDGE, key="edge_rounding_ulps * ulp(Fs/2) / df * P + zero_power_abs"), "0"),
        ]
    return CaseBody({"N": [1024, 1025], "Fs": FS, "edge": "fractional", "dc_value": 0.25, "top_amplitude": 0.5},
                    checks, arrays)


# ---- M1 acceptance response: full-band THD estimate labelling ---------------------

@case("LAB-THD-008", "Full-band THD estimate is labelled: exact without excluded orders, estimate when resolved and "
      "clean, not_valid when noise-dominated or unresolved", area="THD", kind="analytic", dsp_ids=("DSP-005",),
      provenance="construction (order cap, harmonic spacing, injected noise); white-noise power per Hann bin "
                 "2 sigma^2 / N and reference.analytic.hann_band_power_relative_std")
def thd_full_band_estimate_labels() -> CaseBody:
    n = 48000
    f0 = 200.0                                         # 1 Hz bins: harmonic spacing 200 bins
    amps = [1.0 / k for k in range(1, 101)]            # orders up to 20 kHz; cap 50 excludes 51..100
    x = gen.harmonic_series(FS, n, f0, amps)
    clean = distortion.measure_distortion(x, FS)
    sigma_low, sigma_high = 0.01, 0.5
    low = distortion.measure_distortion(x + gen.white_noise(n, sigma_low, seed=20261202), FS)
    high = distortion.measure_distortion(x + gen.white_noise(n, sigma_high, seed=20261203), FS)
    # Expected noise inside the 50 x 7 integrated bins, relative to the fundamental power 1/2:
    # each Hann-PSD bin holds 2 sigma^2 / N on average.
    integrated = 50 * 7
    e_noise = integrated * 2.0 * sigma_low ** 2 / n / 0.5
    df = FS / n
    noise_bins = sum(1 for k in range(int(math.ceil(20.0 / df)), int(20000.0 / df) + 1)
                     if min(abs(k - h * f0 / df) for h in range(1, 102)) > 3)
    rel_std = ref.hann_band_power_relative_std(n, noise_bins / (n / 2))
    # unresolved: 10 Hz bins and f0 = 50 Hz -> spacing 5 bins < 7
    x_u = gen.harmonic_series(FS, 4800, 50.0, amps)
    unres = distortion.measure_distortion(x_u, FS, f0_hint=50.0)
    single = distortion.measure_distortion(gen.harmonic_series(FS, n, 1000.0, [1.0, 0.01, 0.005]), FS)
    J_LAB = "Categorical label fixed by construction (order cap, spacing, injected noise level)."
    lab = T("exact", None, "", J_LAB)
    checks = [
        check("no excluded orders: status", "", single.thd_full_band_estimate_status, "exact", lab, "exact"),
        check("clean, resolved, orders 51..100 excluded: status", "", clean.thd_full_band_estimate_status, "estimate",
              lab, "estimate"),
        check("clean: noise contamination of the estimate", "ratio", clean.excluded_harmonics_noise_contamination, None,
              TK("max", "numerical_contamination_max", "ratio",
                 "Noiseless synthesis: remainder floor is float64 rounding (~1e-21 measured); bound 1e-12."), "0"),
        check(f"sigma {sigma_low}: status", "", low.thd_full_band_estimate_status, "estimate", lab,
              f"contamination ~{e_noise / low.excluded_harmonics_power_ratio:.2g} < 0.1"),
        check(f"sigma {sigma_low}: noise power in the integration windows", "ratio",
              low.excluded_harmonics_noise_power_ratio, e_noise,
              T("rel", K("statistical_k_sigma") * rel_std, "relative",
                f"5 x approximate relative std of the Hann noise-floor mean over {noise_bins} bins ({rel_std:.3g}).",
                key="statistical_k_sigma * std"), "350 x 2 sigma^2 / N / (1/2)"),
        check(f"sigma {sigma_high}: status", "", high.thd_full_band_estimate_status, "not_valid", lab, "not_valid"),
        check(f"sigma {sigma_high}: reason names noise contamination", "", any(
            r.startswith("noise contamination") for r in high.thd_full_band_estimate_reasons), True, lab, "True"),
        check("spacing 5 bins: status", "", unres.thd_full_band_estimate_status, "not_valid", lab, "not_valid"),
        check("spacing 5 bins: reason names unresolved harmonics", "", any(
            r.startswith("harmonics not resolved") for r in unres.thd_full_band_estimate_reasons), True, lab, "True"),
        check("labelling does not change limited-order THD", "ratio", clean.thd_ratio, ref.thd_ratio(amps[:50]),
              thd_tol(ref.thd_ratio(amps[:50])), "sqrt(sum_{2..50} 1/k^2)"),
    ]
    return CaseBody({"f0_hz": f0, "N": n, "amplitudes": "1/k, k = 1..100", "max_harmonic": 50,
                     "noise_sigma": [sigma_low, sigma_high], "unresolved": {"N": 4800, "f0_hz": 50.0}},
                    checks, {"stimulus": x, "unresolved": x_u},
                    measurements={"contamination_low": low.excluded_harmonics_noise_contamination,
                                  "contamination_high": high.excluded_harmonics_noise_contamination,
                                  "noise_ratio_low_over_expected": low.excluded_harmonics_noise_power_ratio / e_noise})


# M2.1 cases (transfer functions and impulse responses) register into the same registry.
from dsp_lab.runner import cases_m2_1 as _cases_m2_1  # noqa: E402,F401
