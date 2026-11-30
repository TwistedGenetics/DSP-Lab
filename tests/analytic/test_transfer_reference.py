"""M2.1 reference and independence tests.

The closed-form references in dsp_lab.reference.transfer are cross-checked
against each other (two independent forms of the same quantity), against a
numerical derivative, and against the time-domain mock processors. SciPy
appears here only as a third, independent implementation (never as the
expected value of a lab check)."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pytest
import scipy.signal as ss

from dsp_lab import config, errors
from dsp_lab.analysis import impulse, transfer
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import analytic as ref1
from dsp_lab.reference import transfer as R
from dsp_lab.runner import cases_m2_1 as tf
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

SRC = Path(__file__).resolve().parents[2] / "src" / "dsp_lab"
W = np.linspace(1e-3, math.pi - 1e-3, 2001)
FS = 48000.0


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.append(node.module)
    return out


# ----------------------------------------------------------------------- independence rules

def test_transfer_reference_imports_numpy_and_stdlib_only():
    names = _imports(SRC / "reference" / "transfer.py")
    assert not [n for n in names if n.startswith(("dsp_lab", "scipy"))], names


@pytest.mark.parametrize("module", ["transfer.py", "impulse.py", "linearity.py"])
def test_m2_1_analyzers_cannot_see_references_or_processors(module):
    names = _imports(SRC / "analysis" / module)
    assert not [n for n in names if n.startswith(("dsp_lab.reference", "dsp_lab.signals", "dsp_lab.runner"))], names


def test_processors_use_no_fft():
    """Mock devices are time-domain implementations: no numpy.fft / scipy.fft use."""
    tree = ast.parse((SRC / "signals" / "processors.py").read_text(encoding="utf-8"))
    attrs = [n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)]
    assert not [a for a in attrs if "fft" in a.lower()], attrs
    assert not [n for n in _imports(SRC / "signals" / "processors.py") if "fft" in n or n.startswith("scipy")]


# ----------------------------------------------------------------------- reference self-consistency

BIQ = [R.rbj_biquad(k, f, FS, q, g) for k, f, q, g in tf.BIQUADS] + [R.rbj_biquad("notch", 1000.0, FS, 5.0),
                                                                     R.rbj_biquad("lowpass", 2000.0, FS, 10.0)]


@pytest.mark.parametrize("ba", BIQ, ids=[f"biquad{i}" for i in range(len(BIQ))])
def test_coefficient_and_pole_zero_forms_agree(ba):
    b, a = ba
    z, p = R.quadratic_roots(b), R.quadratic_roots(a)
    H1 = R.rational_response(b, a, W)
    H2 = R.zpk_response(z, p, b[0], W)
    assert np.max(np.abs(H1 - H2)) <= 1e-12 * np.max(np.abs(H1))
    g1 = R.rational_group_delay(b, a, W)
    g2 = R.zpk_group_delay(z, p, W)
    ok = np.isfinite(g1) & (np.abs(H1) > 1e-6 * np.max(np.abs(H1)))
    assert np.max(np.abs(g1[ok] - g2[ok])) <= 1e-8 * max(1.0, float(np.max(np.abs(g1[ok]))))


@pytest.mark.parametrize("ba", BIQ[:4] + BIQ[5:], ids=[f"biquad{i}" for i in (0, 1, 2, 3, 5)])
def test_group_delay_formula_equals_numerical_derivative_of_phase(ba):
    b, a = ba
    h = 1e-6
    dphi = np.angle(R.rational_response(b, a, W + h) * np.conj(R.rational_response(b, a, W - h)))
    num = -dphi / (2 * h)
    ana = R.rational_group_delay(b, a, W)
    assert np.max(np.abs(num - ana)) <= 1e-5 * max(1.0, float(np.max(np.abs(ana))))


def test_first_order_closed_forms_equal_coefficient_forms():
    for a in (0.9, -0.5, 0.3):
        assert np.allclose(R.onepole_lowpass_response(a, W), R.rational_response([1 - a], [1, -a], W), rtol=0,
                           atol=1e-13)
        assert np.allclose(R.onepole_lowpass_group_delay(a, W), R.rational_group_delay([1 - a], [1, -a], W), atol=1e-11)
        b = [(1 + a) / 2, -(1 + a) / 2]
        assert np.allclose(R.onepole_highpass_response(a, W), R.rational_response(b, [1, -a], W), atol=1e-13)
        assert np.allclose(R.onepole_highpass_group_delay(a, W), R.rational_group_delay(b, [1, -a], W), atol=1e-9)
        assert np.allclose(R.allpass1_group_delay(a, W), R.rational_group_delay([a, 1.0], [1.0, a], W), atol=1e-11)
        assert np.allclose(ref1.allpass1_response(a, W), R.rational_response([a, 1.0], [1.0, a], W), atol=1e-13)


def test_impulse_responses_three_ways():
    """Partial fractions (reference) vs time-domain recursion (processor) vs scipy.lfilter (third party)."""
    x = np.zeros(800)
    x[0] = 1.0
    for b, a in BIQ:
        ref = R.rational_impulse_response(b, a, 800, poles=R.quadratic_roots(a))
        dev = P.iir_filter(b, a, x)
        third = ss.lfilter(b, a, x)
        assert np.max(np.abs(ref - dev)) <= 1e-12 and np.max(np.abs(dev - third)) <= 1e-13
    b = tf.IIR4_GAIN * R.poly_from_roots(tf.IIR4_ZEROS)
    a = R.poly_from_roots(tf.IIR4_POLES)
    ref = R.rational_impulse_response(b, a, 800, poles=tf.IIR4_POLES)
    dev = P.iir_filter(tf.IIR4_GAIN * P.expand_roots(tf.IIR4_ZEROS), P.expand_roots(tf.IIR4_POLES), x)
    assert np.max(np.abs(ref - dev)) <= 1e-12
    assert np.allclose(R.feedback_comb_impulse_response(50, 0.7, 800), P.feedback_comb(x, 50, 0.7), atol=1e-15)
    assert np.allclose(R.onepole_highpass_impulse_response(0.95, 800), P.onepole_highpass(x, 0.95), atol=1e-15)


def test_rational_impulse_response_with_direct_terms():
    """deg B >= deg A exercises the polynomial-division branch."""
    b = [1.0, 0.5, -0.25, 0.125]
    a = [1.0, -0.6]
    x = np.zeros(64)
    x[0] = 1.0
    assert np.max(np.abs(R.rational_impulse_response(b, a, 64) - ss.lfilter(b, a, x))) <= 1e-14


def test_repeated_or_unstable_poles_are_refused():
    with pytest.raises(ValueError):
        R.rational_impulse_response([1.0], [1.0, -1.0, 0.25], 10)      # double pole at 0.5 (np.roots)
    with pytest.raises(ValueError):
        R.rational_impulse_response([1.0], [1.0, -1.1], 10)


def test_numerically_split_double_pole_is_refused_on_every_platform():
    """Regression for finding F2: np.roots splits a double root by ~1e-8 on macOS (Accelerate)
    but not on Linux; the reference must refuse near-repeated poles independently of the
    LAPACK in use. The poles are given explicitly so the test is platform-independent."""
    a = R.poly_from_roots([0.5 + 1e-8, 0.5 - 1e-8])
    with pytest.raises(ValueError):
        R.rational_impulse_response([1.0], a, 10, poles=[0.5 + 1e-8, 0.5 - 1e-8])
    ok = [0.5 + 1e-3, 0.5 - 1e-3]                                    # well separated: accepted and accurate
    x = np.zeros(64)
    x[0] = 1.0
    h = R.rational_impulse_response([1.0], R.poly_from_roots(ok), 64, poles=ok)
    assert np.max(np.abs(h - ss.lfilter([1.0], R.poly_from_roots(ok), x))) <= 1e-10


# ----------------------------------------------------------------------- stimuli and processors

def test_schroeder_multisine_has_flat_spectrum_and_requested_rms():
    amp, ph = gen.multisine_components(1024, 1, None, rms=0.25)
    x = gen.multisine(1024, 1024, amp, ph)
    X = np.abs(np.fft.rfft(x))
    assert math.isclose(float(np.sqrt(np.mean(x * x))), 0.25, rel_tol=1e-12)
    assert np.ptp(X[1:-1]) <= 1e-10 * X[1]
    amp, ph = gen.multisine_components(1024, 1, None, rms=0.25, gap=(100, 200))
    X = np.abs(np.fft.rfft(gen.multisine(1024, 1024, amp, ph)))
    assert np.max(X[100:200]) <= 1e-10 * np.max(X)


def test_ideal_periodic_delay_is_a_time_shift_for_integer_delay():
    amp, ph = gen.multisine_components(256, 1, 127, rms=0.25)
    x = gen.multisine(256, 256, amp, ph)
    y = P.ideal_delay_periodic(256, amp, ph, 1, 5.0)
    assert np.max(np.abs(y - np.roll(x, 5))) <= 1e-12


# ----------------------------------------------------------------------- analyzer properties

def test_cross_spectral_averaging_matches_scipy_welch_and_csd():
    x = gen.white_noise(1 << 16, 0.25, 7)
    y = P.onepole_lowpass(x, 0.8) + gen.white_noise(1 << 16, 0.01, 8)
    with config.overridden({"measurement_validity.transfer.min_coherence": 1e-9}):
        est = transfer.estimate_cross_spectral(x, y, FS)
    _, pxy = ss.csd(x, y, fs=FS, window="hann", nperseg=4096, noverlap=2048, detrend=False)
    _, pxx = ss.welch(x, fs=FS, window="hann", nperseg=4096, noverlap=2048, detrend=False)
    _, pyy = ss.welch(y, fs=FS, window="hann", nperseg=4096, noverlap=2048, detrend=False)
    _, coh = ss.coherence(x, y, fs=FS, window="hann", nperseg=4096, noverlap=2048, detrend=False)
    v = est.phase_valid
    assert np.max(np.abs(est.H[v] - (pxy / pxx)[v]) / np.abs(est.H[v])) <= 1e-12
    assert np.max(np.abs(est.H_alternative[v] - (pyy / np.conj(pxy))[v]) / np.abs(est.H_alternative[v])) <= 1e-12
    assert np.max(np.abs(est.coherence[v] - coh[v])) <= 1e-12


def test_ir_ramp_uses_signed_time_for_noncausal_responses():
    """A zero-phase (symmetric about t = 0) response has group delay 0; an
    unsigned time index would report ~N/2 for its negative-time half."""
    n = 1024
    h = np.zeros(n)
    h[0], h[1], h[-1], h[2], h[-2] = 1.0, 0.3, 0.3, 0.1, 0.1
    H = np.fft.rfft(h)
    tau = transfer.group_delay_ir_ramp(H, np.zeros(H.size, dtype=np.uint8), n)
    assert np.max(np.abs(tau)) <= 1e-12


def test_ir_ramp_refuses_partially_valid_spectra():
    H = np.ones(513, dtype=complex)
    r = np.zeros(513, dtype=np.uint8)
    r[10] = transfer.NOT_EXCITED
    with pytest.raises(MeasurementError) as ei:
        transfer.group_delay_ir_ramp(H, r, 1024)
    assert ei.value.code == errors.NOT_APPLICABLE


def test_unwrap_never_crosses_an_invalid_bin_or_unresolved_step():
    H = np.exp(-1j * 0.1 * np.arange(20))
    valid = np.ones(20, dtype=bool)
    valid[7] = False
    H[14:] *= -1.0                               # a pi jump between bins 13 and 14
    unw, runs = transfer.unwrap_segments(H, valid, math.pi / 2)
    assert runs == [(0, 7), (8, 14), (14, 20)]
    assert np.isnan(unw[7])


def test_aperiodic_estimate_refuses_short_dft_and_short_capture():
    x = np.zeros(64)
    x[0] = 1.0
    with pytest.raises(MeasurementError) as ei:
        transfer.estimate_aperiodic(x, x, FS, n_fft=100)
    assert ei.value.code == errors.BAD_ARGUMENT
    with pytest.raises(MeasurementError) as ei:
        transfer.estimate_aperiodic(x, x[:32], FS)
    assert ei.value.code == errors.LENGTH_MISMATCH


def test_noise_reference_switches_the_truncation_rule_and_masks_low_snr():
    b, a = R.rbj_biquad("lowpass", 3000.0, FS, 0.7071)
    x = np.zeros(1 << 14)
    x[0] = 1.0
    noise = gen.white_noise(x.size, 1e-4, 3)
    y = P.iir_filter(b, a, x) + noise
    est = transfer.estimate_aperiodic(x, y, FS, noise=gen.white_noise(x.size, 1e-4, 4))
    assert "noise RMS" in est.diagnostics["tail"]["rule"] and not est.diagnostics["tail"]["truncated"]
    assert np.count_nonzero(est.reasons == transfer.LOW_SNR) > 0
    with pytest.raises(MeasurementError) as ei:     # without a noise reference the noisy tail looks truncated
        transfer.estimate_aperiodic(x, y, FS)
    assert ei.value.code == errors.CAPTURE_TRUNCATED


def test_direct_impulse_requires_a_single_impulse():
    x = np.zeros(64)
    x[0] = x[5] = 1.0
    with pytest.raises(MeasurementError) as ei:
        impulse.direct_impulse(x, x, FS)
    assert ei.value.code == errors.BAD_ARGUMENT


def test_unregularised_deconvolution_needs_full_excitation():
    amp, ph, xp = tf.multisine_period(gap=(300, 600))
    est = transfer.estimate_periodic(xp, np.tile(xp, 5), FS)
    with pytest.raises(MeasurementError) as ei:
        impulse.deconvolve(est, beta=0.0)
    assert ei.value.code == errors.INSUFFICIENT_EXCITATION
