"""File I/O normalisation and generator determinism."""

import numpy as np
import pytest
import scipy.io.wavfile

from dsp_lab.io import read_wav, sha256_samples, write_wav_float32
from dsp_lab.signals import generators as gen


@pytest.mark.parametrize("dtype,scale", [(np.int16, 32768.0), (np.int32, 2147483648.0)])
def test_integer_pcm_normalisation(tmp_path, dtype, scale):
    raw = np.array([0, 1, -1, np.iinfo(dtype).max, np.iinfo(dtype).min], dtype=dtype)
    p = tmp_path / "pcm.wav"
    scipy.io.wavfile.write(p, 44100, raw)
    af = read_wav(p)
    assert af.sample_rate == 44100 and af.source_dtype == str(np.dtype(dtype))
    np.testing.assert_array_equal(af.samples[:, 0], raw.astype(np.float64) / scale)


def test_stereo_shape(tmp_path):
    x = np.stack([np.zeros(100), np.ones(100) * 0.5], axis=1).astype(np.float32)
    p = tmp_path / "st.wav"
    scipy.io.wavfile.write(p, 48000, x)
    af = read_wav(p)
    assert af.samples.shape == (100, 2) and af.channels == 2


def test_write_refuses_non_finite(tmp_path):
    from dsp_lab.errors import MeasurementError
    with pytest.raises(MeasurementError):
        write_wav_float32(tmp_path / "x.wav", [0.0, float("nan")], 48000)


def test_generators_are_deterministic_and_hashable():
    a = gen.white_noise(1000, 0.1, seed=5)
    b = gen.white_noise(1000, 0.1, seed=5)
    assert sha256_samples(a) == sha256_samples(b)
    assert sha256_samples(a) != sha256_samples(gen.white_noise(1000, 0.1, seed=6))


def test_coherent_sine_exact_periodicity():
    x = gen.coherent_sine(4800, 100, 0.5)
    np.testing.assert_array_equal(x[:48], x[48:96])


def test_gaussian_burst_delay_is_continuous_time_shift():
    kw = dict(fs=48000.0, n=2048, center=512.0, sigma=20.0, carriers_hz=[2000.0], amplitudes=[1.0])
    a = gen.gaussian_burst(**kw, delay=10.0)
    b = gen.gaussian_burst(**kw)
    np.testing.assert_allclose(a[10:], b[:-10], atol=1e-15)
