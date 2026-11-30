"""LAB-M1-002 and LAB-M1-004: pure-delay validity and peak ambiguity."""

from __future__ import annotations

import numpy as np
import pytest
import scipy.signal as ssig

from dsp_lab import errors
from dsp_lab.analysis import latency
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import analytic as ref
from dsp_lab.signals import defects
from dsp_lab.signals import generators as gen

FS = 48000.0
X = gen.white_noise(16384, 0.3, seed=5)


def _echoes(x, taps):
    y = np.zeros(x.size + max(d for d, _ in taps) + 1)
    for d, g in taps:
        y[d:d + x.size] += g * x
    return y


def _code(fn):
    with pytest.raises(MeasurementError) as ei:
        fn()
    return ei.value


@pytest.mark.parametrize("d", [0, 1, 17, 480])
def test_pure_integer_delay_is_reliable(d):
    r = latency.measure_latency(X, defects.delay_integer(X, d), FS)
    assert r.reliable and r.latency_samples == pytest.approx(d, abs=1e-9)
    assert r.phase_residual_rms_rad < 1e-9 and r.secondary_peak_ratio < 0.2


@pytest.mark.parametrize("D", [0.1, 0.5, 13.37])
def test_fractional_delay_is_reliable(D):
    kw = dict(fs=FS, n=4096, center=1024.0, sigma=2.5, carriers_hz=[0.0], amplitudes=[1.0])
    r = latency.measure_latency(gen.gaussian_burst(**kw), gen.gaussian_burst(**kw, delay=D), FS)
    assert r.reliable and r.latency_samples == pytest.approx(D, abs=1e-6)


def test_linear_phase_fir_is_a_valid_delay():
    taps = 64
    n = np.arange(taps) - (taps - 1) / 2.0
    h = 0.5 * np.sinc(0.5 * n) * (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(taps) / (taps - 1)))
    r = latency.measure_latency(X, np.convolve(X, h), FS)
    assert r.latency_samples == pytest.approx(31.5, abs=1e-6) and r.phase_residual_rms_rad < 1e-9


@pytest.mark.parametrize("a", [0.3, 0.5, -0.4])
def test_allpass_is_model_invalid_and_matches_closed_form(a):
    h = ref.allpass1_impulse_response(a, 4096)
    exc = _code(lambda: latency.measure_latency(gen.impulse(4096, 0), h, FS))
    assert exc.code == errors.LATENCY_MODEL_INVALID
    diag = exc.details["diagnostics"]
    m = 8192
    om = 2 * np.pi * np.arange(m // 2 + 1) / m
    d_ref, res_ref = ref.pure_delay_fit_from_response(ref.allpass1_response(a, om), om, diag["integer_lag_samples"])
    assert diag["phase_residual_rms_rad"] == pytest.approx(res_ref, abs=1e-9)
    assert diag["fractional_samples"] == pytest.approx(d_ref, abs=1e-9)


def test_dispersive_iir_is_model_invalid():
    b, a = ssig.butter(4, 0.5)
    assert _code(lambda: latency.measure_latency(X, ssig.lfilter(b, a, X), FS)).code == errors.LATENCY_MODEL_INVALID


@pytest.mark.parametrize("taps,code", [
    ([(0, 1.0), (37, 0.1)], errors.LATENCY_MODEL_INVALID),
    ([(0, 1.0), (37, 0.3)], errors.LATENCY_MODEL_INVALID),
    ([(0, 1.0), (37, 0.7)], errors.LATENCY_AMBIGUOUS),
    ([(20, 1.0), (83, 0.95)], errors.LATENCY_AMBIGUOUS),
    ([(20, 1.0), (83, 0.3)], errors.LATENCY_MODEL_INVALID),
    ([(10, 1.0), (50, -0.9)], errors.LATENCY_AMBIGUOUS),
])
def test_multipath_rejected(taps, code):
    assert _code(lambda: latency.measure_latency(X, _echoes(X, taps), FS)).code == code


def test_small_echo_below_limits_is_documented_as_accepted():
    # A -34 dB echo (g = 0.02) stays below both limits: documented limitation.
    r = latency.measure_latency(X, _echoes(X, [(0, 1.0), (37, 0.02)]), FS)
    assert r.reliable and r.phase_residual_rms_rad < 0.05


@pytest.mark.parametrize("name", ["sine", "train", "burst", "chirp"])
def test_ambiguous_stimuli(name):
    if name == "sine":
        x = gen.sine(FS, 8192, 1000.0, 0.5)
        y = defects.delay_integer(x, 10)
    elif name == "train":
        x = np.zeros(800)
        x[::100] = 1.0
        y = defects.delay_integer(x, 33)
    elif name == "burst":
        kw = dict(fs=FS, n=4096, center=1024.0, sigma=32.0, carriers_hz=[1000, 3000, 6000, 10000, 15000],
                  amplitudes=[1.0, 0.8, 0.6, 0.5, 0.4])
        x, y = gen.gaussian_burst(**kw), gen.gaussian_burst(**kw, delay=37.75)
    else:
        kw = dict(fs=FS, n=4096, center=1024.0, sigma=64.0, f_start=1000.0, f_end=15000.0)
        x, y = gen.gaussian_chirp(**kw), gen.gaussian_chirp(**kw, delay=12.5)
    exc = _code(lambda: latency.measure_latency(x, y, FS))
    assert exc.code == errors.LATENCY_AMBIGUOUS
    diag = exc.details["diagnostics"]
    assert diag["correlation_coefficient"] > 0.8  # high correlation, yet not unique
    assert diag["secondary_peak_ratio"] >= 0.5
    assert diag["stimulus_secondary_ratio"] >= 0.5  # the ambiguity is inherent in the stimulus


def test_non_strict_mode_reports_reasons_instead_of_raising():
    r = latency.measure_latency(X, _echoes(X, [(20, 1.0), (83, 0.95)]), FS, strict=False)
    assert not r.reliable and len(r.validity_reasons) == 2


def test_integer_only_mode_still_checks_model():
    h = ref.allpass1_impulse_response(0.5, 4096)
    assert _code(lambda: latency.measure_latency(gen.impulse(4096, 0), h, FS, refine=False)).code == \
        errors.LATENCY_MODEL_INVALID


@pytest.mark.parametrize("kw", [dict(max_secondary_ratio=0.0), dict(max_secondary_ratio=1.5),
                                dict(max_phase_residual_rad=0.0), dict(max_phase_residual_rad=float("nan"))])
def test_invalid_limits_are_threshold_errors(kw):
    assert _code(lambda: latency.measure_latency(X, X, FS, **kw)).code == errors.BAD_THRESHOLD


def test_cli_latency_ambiguous_exit_2_with_diagnostics(tmp_path):
    import json
    import scipy.io.wavfile
    from dsp_lab.cli import main
    s = gen.sine(FS, 8192, 1000.0, 0.5)
    scipy.io.wavfile.write(tmp_path / "s.wav", 48000, s.astype(np.float32))
    scipy.io.wavfile.write(tmp_path / "r.wav", 48000, np.concatenate([np.zeros(10), s]).astype(np.float32))
    js = tmp_path / "l.json"
    assert main(["latency", "--stimulus", str(tmp_path / "s.wav"), "--response", str(tmp_path / "r.wav"),
                 "--json", str(js)]) == 2
    rec = json.loads(js.read_text())["results"][0]
    assert rec["verdict"] == "ERROR" and rec["error"]["code"] == "LATENCY_AMBIGUOUS"
    assert rec["error"]["details"]["diagnostics"]["secondary_peak_ratio"] > 0.9
