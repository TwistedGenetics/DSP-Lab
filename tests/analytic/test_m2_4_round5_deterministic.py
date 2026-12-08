"""M2.4 round 5 (checkpoint 19 section 6): deterministic development checks through the specified mock converters.

No statistics, no seed, no random number. Each test drives a mock converter of ``m2_4_mock_converters`` (direct
time-domain sums) and compares its output with an exact or certified reference. Only the section-6 items that had
no deterministic check THROUGH A DEVICE against a certified band bound are covered here (the reference-only checks
are in the round-2 to round-4 files; map: docs/M2_4_MATHEMATICAL_REVIEW.md section 5):

* anti-imaging and anti-aliasing: image and alias lines of a device against ``kernels.certified_power_bound``;
* passband ripple and stopband attenuation: device tone gains inside the certified enclosure; the enclosure
  against an independent dense evaluation (plain NumPy sum written here);
* phase response, group delay and latency in the four C15 units: phase slope between two device tones and the
  device impulse response against ``multirate.linear_phase_prototype_latency`` (exact rationals);
* round-trip accuracy: up L then down L through two mock converters against ``multirate.round_trip_taps`` and the
  Nyquist(L) residual bound;
* numerical conditioning: the device's a-priori rounding bound against the exact rational value of its sums.

Line tolerances are a-priori rounding bounds (the round-3 ``eps_abs`` construction: device sum, line read and
prediction, factor 2); nothing is tuned. Each mutant is a wrong device or a wrong record, and must be rejected.
"""
from __future__ import annotations

import math
from fractions import Fraction as F

import numpy as np
import pytest

import m2_4_mock_converters as MC
from dsp_lab.reference import folding as FOLD
from dsp_lab.reference import kernels as K
from dsp_lab.reference import multirate as MR

FS_IN = F(48000)


def kaiser_sinc(L: int, n: int, beta: float, cutoff: float) -> np.ndarray:
    """Declared fixture taps (odd length, symmetric). The design only generates the declaration."""
    c = (n - 1) // 2
    j = np.arange(-c, c + 1)
    return L * 2 * cutoff * np.sinc(2 * cutoff * j) * np.kaiser(n, beta)


def line(y: np.ndarray, b: int) -> complex:
    """Cosine-phase line at output bin b by the brute-force DFT of reference/folding (direct sum, exact phase)."""
    return FOLD.dft_line(y, F(b, y.size), F(1))


def eps_abs(h: np.ndarray, L: int, j0: int, tones, n_out: int) -> float:
    """Round-3 eps_abs: 2 x (device sum + line read + prediction), all a priori."""
    s_x = sum(abs(a) for _, a, _ in tones)
    habs = np.abs(h)
    branch = max(math.fsum(habs[(np.arange(h.size) + j0) % L == r]) for r in range(L))
    device = MC.device_rounding_bound("mock_polyphase", h, L, j0, tones)
    read = K._gamma(n_out + 16) * 2 * branch * s_x
    return 2.0 * (device + read + s_x * K.fir_response_error_bound(h))


def dense_power(h: np.ndarray, lo: float, hi: float, points: int = 20001) -> np.ndarray:
    """|H|^2 on a dense grid by a plain NumPy sum (independent of kernels.fir_response: no exact reduction)."""
    nu = np.linspace(lo, hi, points)
    out = np.empty(points)
    j = np.arange(h.size)
    for s in range(0, points, 2000):
        out[s:s + 2000] = np.abs(np.exp(-2j * np.pi * np.outer(nu[s:s + 2000], j)) @ h) ** 2
    return out


# ------------------------------------------------------------------ fixtures (declared before the first run)
INTERP_L, INTERP_TAPS = 4, kaiser_sinc(4, 129, 10.0, 0.45 / 4)
INTERP_J0 = -64
INTERP_PASS = (0.0, 0.08)          # cycles per high-rate sample (input tones up to 0.32 fs_in)
INTERP_STOP = (0.15, 0.5)
INTERP_N_IN = 16
INTERP_BINS = (1, 3, 5)

DECIM_M, DECIM_TAPS = 3, kaiser_sinc(1, 49, 8.0, 0.45 / 3)
DECIM_J0 = -24
DECIM_STOP = (0.25, 0.5)           # cycles per input sample
DECIM_N_IN = 48
DECIM_BIN = 14                     # 14/48 = 0.2917 fs_in, above fs_out/2 = fs_in/6: aliases onto output bin 2


@pytest.fixture(scope="module")
def interp():
    cert_p = K.certified_power_bound(INTERP_TAPS, INTERP_PASS)
    cert_s = K.certified_power_bound(INTERP_TAPS, INTERP_STOP)
    runs = {}
    for c in INTERP_BINS:
        tones = [(c, 1.0, 0.3)]
        x = MC.tone_input(INTERP_N_IN, tones)
        y = MC.mock_polyphase(x, INTERP_TAPS, INTERP_J0, INTERP_L, 1, INTERP_L * INTERP_N_IN)
        runs[c] = (y, eps_abs(INTERP_TAPS, INTERP_L, INTERP_J0, tones, y.size))
    return cert_p, cert_s, runs


# ===================================================================================== anti-imaging, ripple

def test_anti_imaging_and_passband_gain_are_inside_the_certified_bounds(interp):
    cert_p, cert_s, runs = interp
    n_out = INTERP_L * INTERP_N_IN
    for c, (y, eps) in runs.items():
        images = {INTERP_N_IN + c, 2 * INTERP_N_IN - c, INTERP_N_IN - c}        # c + 16 i folded at fs_out / 2
        for b in range(n_out // 2 + 1):
            mag = abs(line(y, b))
            if b == c:                                                           # intended line: (A/L) |H|
                assert math.sqrt(cert_p.lower) / INTERP_L - eps <= mag <= math.sqrt(cert_p.upper) / INTERP_L + eps
            elif b in images:                                                    # image: (A/L) |H| in the stopband
                assert mag <= math.sqrt(cert_s.upper) / INTERP_L + eps
                assert mag > eps, "the image must be a real line of this device, not rounding"
            else:
                assert mag <= eps
    # certified image rejection (dB re the intended line) is a statement about the taps: positive and finite
    rejection_db = 10.0 * math.log10(cert_p.lower / cert_s.upper)
    assert rejection_db > 0.0


def test_measured_passband_ripple_is_within_the_certified_ripple(interp):
    cert_p, _, runs = interp
    gains = [abs(line(y, c)) * INTERP_L for c, (y, _) in runs.items()]
    eps = max(e for _, e in runs.values()) * INTERP_L
    measured_db = 20.0 * math.log10((max(gains) + eps) / (min(gains) - eps))
    certified_db = 10.0 * math.log10(cert_p.upper / cert_p.lower)
    assert measured_db <= certified_db + 20.0 * math.log10((1 + 2 * eps) / (1 - 2 * eps))


@pytest.mark.parametrize("taps,band", [(INTERP_TAPS, INTERP_PASS), (INTERP_TAPS, INTERP_STOP),
                                       (DECIM_TAPS, DECIM_STOP)], ids=["interp_pass", "interp_stop", "decim_stop"])
def test_certified_band_enclosure_against_an_independent_dense_evaluation(taps, band):
    cert = K.certified_power_bound(taps, band)
    dense = dense_power(taps, *band)
    slack = 64 * taps.size * 2.0 ** -53 * float(np.sum(np.abs(taps))) ** 2      # rounding of the plain dense sum
    assert dense.max() <= cert.upper + slack
    assert dense.min() >= cert.lower - slack
    # grid_max and grid_min are computed POINT values (not bounds): at a stopband zero grid_min can be a few
    # 1e-15 below 0 by rounding (inside E_0), while ``lower`` is clamped at 0. Only the enclosure is asserted.
    assert cert.grid_max <= cert.upper and cert.lower >= 0.0
    assert cert.grid_min >= cert.lower - float(cert.record["rounding_bounds"][0])


def test_passband_certificate_gap_meets_the_ac_rs_4_threshold(interp):
    cert_p, _, _ = interp
    assert 10.0 * math.log10(cert_p.upper / cert_p.grid_max) <= 0.01          # certificate_max_gap_db (AC-RS-4)
    assert 10.0 * math.log10(cert_p.grid_min / cert_p.lower) <= 0.01


# ===================================================================================== anti-aliasing

def _decimate(taps: np.ndarray, j0: int):
    tones = [(DECIM_BIN, 1.0, -1.1)]
    x = MC.tone_input(DECIM_N_IN, tones)
    y = MC.mock_polyphase(x, taps, j0, 1, DECIM_M, DECIM_N_IN // DECIM_M)
    return y, eps_abs(taps, 1, j0, tones, y.size)


def test_anti_aliasing_alias_line_is_below_the_certified_stopband_bound():
    cert = K.certified_power_bound(DECIM_TAPS, DECIM_STOP)
    y, eps = _decimate(DECIM_TAPS, DECIM_J0)
    n_out = y.size
    alias_bin = n_out - DECIM_BIN % n_out                                       # 14 -> 16 - 14 = 2 (conjugated)
    assert alias_bin == 2
    mag = abs(line(y, alias_bin))
    assert eps < mag <= math.sqrt(cert.upper) + eps
    # exact value: A |H(14/48)| (the certified bound is an enclosure of this point)
    exact = abs(K.fir_response(DECIM_TAPS, F(DECIM_BIN, DECIM_N_IN), DECIM_J0))
    assert abs(mag - exact) <= eps
    assert all(abs(line(y, b)) <= eps for b in range(n_out // 2 + 1) if b != alias_bin)


def test_mutation_unfiltered_decimator_violates_the_certified_alias_bound():
    cert = K.certified_power_bound(DECIM_TAPS, DECIM_STOP)
    y, eps = _decimate(np.array([1.0]), 0)                                      # N-type defect: no anti-alias filter
    assert abs(line(y, 2)) > math.sqrt(cert.upper) + eps
    assert abs(abs(line(y, 2)) - 1.0) <= eps                                    # the alias at full amplitude


# ===================================================================================== phase, group delay, latency

LAT_L, LAT_M, LAT_J0 = 3, 2, -40
LAT_TAPS = kaiser_sinc(3, 97, 10.0, 0.45 / 3)
LAT_N_IN = 32


def _lat_line(c: int) -> tuple[complex, float]:
    tones = [(c, 1.0, 0.0)]
    x = MC.tone_input(LAT_N_IN, tones)
    y = MC.mock_polyphase(x, LAT_TAPS, LAT_J0, LAT_L, LAT_M, LAT_N_IN * LAT_L // LAT_M)
    return line(y, c), eps_abs(LAT_TAPS, LAT_L, LAT_J0, tones, y.size)


def test_phase_response_group_delay_and_latency_in_c15_units():
    rec = MR.linear_phase_prototype_latency(LAT_TAPS.size, LAT_J0, L=LAT_L, M=LAT_M, fs_in_hz=FS_IN)
    assert rec["latency_high_rate_samples"] == F(8)
    assert rec["latency_in_samples"] == F(8, 3)
    assert rec["latency_out_samples"] == F(4)
    assert rec["latency_s"] == F(1, 18000)
    tau_in = float(rec["latency_in_samples"])
    lines = {c: _lat_line(c) for c in (3, 4)}
    for c, (v, eps) in lines.items():
        # phase response: exactly linear, arg = -2 pi f tau (H of the centred symmetric prototype is real > 0 here)
        want = -2.0 * math.pi * (c / LAT_N_IN) * tau_in
        err = math.remainder(math.atan2(v.imag, v.real) - want, 2.0 * math.pi)
        assert abs(err) <= 2.0 * eps / abs(v)
    # group delay from the device: -d(phase)/d(omega) between adjacent bins (exact for a linear phase; the phase
    # step is -pi/6, far from the +-pi ambiguity)
    (v3, e3), (v4, e4) = lines[3], lines[4]
    step = math.atan2((v4 * v3.conjugate()).imag, (v4 * v3.conjugate()).real)
    measured_in = -step * LAT_N_IN / (2.0 * math.pi)
    tol_in = 2.0 * (e3 / abs(v3) + e4 / abs(v4)) * LAT_N_IN / (2.0 * math.pi)
    assert abs(measured_in - tau_in) <= tol_in
    for unit in MR.LATENCY_UNITS:
        got = MR.convert_delay(measured_in, "in_samples", unit, L=LAT_L, M=LAT_M, fs_in_hz=FS_IN)
        scale = float(rec[f"latency_{unit}"]) / tau_in
        assert abs(got - float(rec[f"latency_{unit}"])) <= tol_in * scale * (1 + 1e-12)
    # mutation: the latency reported in output samples where input samples are meant (factor L/M)
    assert abs(measured_in - float(rec["latency_out_samples"])) > 1e6 * tol_in


def test_impulse_latency_is_the_prototype_centre_bitwise():
    x = np.zeros(64)
    x[0] = 1.0
    y = MC.mock_polyphase(x, LAT_TAPS, LAT_J0, LAT_L, LAT_M, 96)
    rec = MR.linear_phase_prototype_latency(LAT_TAPS.size, LAT_J0, L=LAT_L, M=LAT_M, fs_in_hz=FS_IN)
    n_peak = int(rec["latency_out_samples"])
    assert int(np.argmax(np.abs(y))) == n_peak
    assert y[n_peak] == LAT_TAPS[(LAT_TAPS.size - 1) // 2]                      # one product by 1.0: bitwise
    for d in range(1, 8):                                                       # symmetric about the latency
        assert y[n_peak + d] == y[n_peak - d]


# ===================================================================================== round trip

RT_L = 2
RT_H = kaiser_sinc(2, 63, 8.0, 0.25)       # Nyquist(2) up to the rounding of sinc at the integers
RT_J0 = -31
RT_TONES = [(3, 0.5, 0.3), (7, 0.25, -1.1), (11, 0.125, 2.0)]
RT_N = 32


def _round_trip(h: np.ndarray, g: np.ndarray, g_j0: int) -> tuple[np.ndarray, np.ndarray]:
    x = MC.tone_input(RT_N, RT_TONES)
    up = MC.mock_polyphase(x, h, RT_J0, RT_L, 1, RT_L * RT_N)
    return x, MC.mock_polyphase(up, g, g_j0, 1, RT_L, RT_N)


def _rt_bound(h: np.ndarray, g: np.ndarray) -> float:
    s_x = sum(a for _, a, _ in RT_TONES)
    return 4.0 * K._gamma(h.size + g.size + len(RT_TONES) + 32) * float(np.sum(np.abs(h))) \
        * float(np.sum(np.abs(g))) * s_x


def test_round_trip_through_two_mock_converters_equals_the_reference_taps():
    g = RT_H / RT_L
    x, y = _round_trip(RT_H, g, RT_J0)
    p, m_first = MR.round_trip_taps(RT_H, g, RT_L, h_j0=RT_J0, g_j0=RT_J0)
    want = np.roll(MC.mock_fd(x, p), m_first)                                  # y[n] = sum_i p[i] x[n - m_first - i]
    assert np.max(np.abs(y - want)) <= _rt_bound(RT_H, g)
    lp = MR.round_trip_linear_phase(RT_H.size, g.size, RT_L, h_j0=RT_J0, g_j0=RT_J0)
    assert lp["linear_phase"] and lp["delay_in_samples"] == 0
    assert np.array_equal(p, p[::-1])
    # mutation: the down-conversion taken one high-rate sample late (taps (h * g)[mL + 1]) is not this round trip
    _, y_bad = _round_trip(RT_H, g, RT_J0 - 1)
    assert np.max(np.abs(y_bad - want)) > 1e6 * _rt_bound(RT_H, g)


def test_round_trip_accuracy_of_a_nyquist_prototype_is_bounded_by_its_residual():
    g = np.array([1.0])
    x, y = _round_trip(RT_H, g, 0)
    res = MR.nyquist_taps_residual(RT_H, RT_J0, RT_L, 0)
    s_x = sum(a for _, a, _ in RT_TONES)
    bound = res["taps_checked"] * res["max_abs_off_centre_tap"] * s_x * (1 + 2.0 ** -40) + _rt_bound(RT_H, g)
    assert res["centre_tap"] == 1.0 and res["taps_checked"] == 30
    assert np.max(np.abs(y - res["centre_tap"] * x)) <= bound
    assert bound < 1e-12                                                        # the bound is at rounding level
    # mutation: a prototype that is not Nyquist(L) (cutoff 0.2 instead of 1/(2L)) does not pass the samples
    _, y_bad = _round_trip(kaiser_sinc(2, 63, 8.0, 0.2), g, 0)
    assert np.max(np.abs(y_bad - x)) > 1e6 * bound


# ===================================================================================== numerical conditioning

def _exact_polyphase(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int) -> list[F]:
    """The device equation in exact rationals (every float taken as its exact value)."""
    out = []
    for n in range(n_out):
        k_hi = (n * M - j0) // L
        k_lo = -((-(n * M - j0 - h.size + 1)) // L)
        out.append(sum((F(float(x[k % x.size])) * F(float(h[n * M - k * L - j0])) for k in range(k_lo, k_hi + 1)),
                       F(0)))
    return out


def test_device_rounding_bound_holds_against_exact_rational_sums():
    tones = [(3, 0.5, 0.3), (5, 0.25, -1.1), (6, 0.125, 2.0)]
    x = MC.tone_input(LAT_N_IN, tones)
    n_out = LAT_N_IN * LAT_L // LAT_M
    y = MC.mock_polyphase(x, LAT_TAPS, LAT_J0, LAT_L, LAT_M, n_out)
    exact = _exact_polyphase(x, LAT_TAPS, LAT_J0, LAT_L, LAT_M, n_out)
    bound = MC.device_rounding_bound("mock_polyphase", LAT_TAPS, LAT_L, LAT_J0, tones)
    worst = max(abs(F(float(v)) - e) for v, e in zip(y, exact))
    assert worst <= F(bound)
    # mutation: a device that keeps its taps in binary32 is outside its declared binary64 bound
    y32 = MC.mock_polyphase(x, LAT_TAPS.astype(np.float32).astype(np.float64), LAT_J0, LAT_L, LAT_M, n_out)
    assert max(abs(F(float(v)) - e) for v, e in zip(y32, exact)) > 1000 * F(bound)
