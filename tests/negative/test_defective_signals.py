"""Direct negative tests on analyzers with deliberately defective signals."""

import math

import numpy as np
import pytest

from dsp_lab import errors
from dsp_lab.analysis import distortion, frequency, latency, levels, spectrum, validation
from dsp_lab.errors import MeasurementError
from dsp_lab.signals import defects
from dsp_lab.signals import generators as gen

FS = 48000.0


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("fn", [
    lambda x: levels.rms(x),
    lambda x: levels.sample_peak(x),
    lambda x: spectrum.power_spectral_density(x, FS),
    lambda x: frequency.estimate_frequency(x, FS),
    lambda x: distortion.measure_distortion(x, FS),
    lambda x: latency.measure_latency(x, x, FS),
], ids=["rms", "peak", "psd", "frequency", "distortion", "latency"])
def test_non_finite_is_error(fn, bad):
    x = defects.inject_value(gen.sine(FS, 4096, 1000.0, 0.5), 123, bad)
    with pytest.raises(MeasurementError) as ei:
        fn(x)
    assert ei.value.code == errors.NON_FINITE
    assert ei.value.details["first_index"] == 123


def test_single_nan_at_last_sample_detected():
    x = defects.inject_value(gen.sine(FS, 4096, 1000.0, 0.5), 4095, math.nan)
    with pytest.raises(MeasurementError) as ei:
        levels.rms(x)
    assert ei.value.details["first_index"] == 4095


def test_hard_clipping_raises_thd_by_the_reference_amount():
    from dsp_lab.reference import analytic as ref
    clean = gen.coherent_sine(48000, 1000, 1.0)
    clipped = defects.hard_clip(clean, 0.9)
    d_clean = distortion.measure_distortion(clean, FS)
    d_clip = distortion.measure_distortion(clipped, FS)
    expected = ref.thd_ratio(ref.periodic_harmonic_amplitudes(clipped[:48], 20))
    assert d_clean.thd_ratio < 1e-9
    assert d_clip.thd_ratio == pytest.approx(expected, rel=1e-6)
    assert d_clip.thd_db > -40.0


def test_dc_offset_does_not_corrupt_frequency_or_thd():
    x = defects.add_dc(gen.sine(FS, 65536, 997.3, 0.5), 0.25)
    assert frequency.estimate_frequency(x, FS).frequency_hz == pytest.approx(997.3, rel=1e-10)
    assert distortion.measure_distortion(x, FS).thd_ratio < 1e-8


def test_truncated_capture_never_silently_accepted():
    x = gen.sine(FS, 1000, 1000.0)
    with pytest.raises(MeasurementError) as ei:
        validation.check_capture(defects.truncate(x, 999), FS, expected_length=1000)
    assert ei.value.code == errors.LENGTH_MISMATCH


def test_latency_rejects_response_that_lost_the_stimulus():
    x = gen.impulse(1024, 0)
    y = defects.truncate(defects.delay_integer(x, 2000), 1024)  # impulse pushed past the end
    with pytest.raises(MeasurementError) as ei:
        latency.measure_latency(x, y, FS)
    assert ei.value.code == errors.NO_CORRELATION


def test_latency_rejects_non_delay_processing_for_fractional_refinement():
    # A response that is the stimulus plus a strong independent echo at a non-delay
    # relationship still correlates, but a time-reversed response does not.
    x = gen.white_noise(4096, 0.3, seed=1)
    with pytest.raises(MeasurementError):
        latency.measure_latency(x, x[::-1].copy(), FS)


def test_noise_only_has_no_frequency():
    with pytest.raises(MeasurementError) as ei:
        frequency.estimate_frequency(gen.white_noise(65536, 0.1, seed=12), FS)
    assert ei.value.code == errors.NO_FUNDAMENTAL


def test_two_equal_tones_have_no_dominant_tone_or_report_one_of_them():
    # Defined behaviour: either an explicit ERROR or exactly one of the two tones; never a value in between.
    x = gen.multitone(FS, 65536, [1000.0, 1500.0], [0.5, 0.5])
    try:
        f = frequency.estimate_frequency(x, FS).frequency_hz
    except MeasurementError as exc:
        assert exc.code == errors.NO_FUNDAMENTAL
    else:
        assert min(abs(f - 1000.0), abs(f - 1500.0)) < 1e-6
