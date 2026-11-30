"""Check the closed-form references themselves against brute-force summation
with math.fsum (exactly rounded sums), so a wrong formula cannot hide."""

import math

import numpy as np
import pytest
import scipy.signal.windows as sw

from dsp_lab.reference import analytic as ref


@pytest.mark.parametrize("a,b,n", [(0.37, 0.2, 1000), (2 * math.pi * 997.3 / 48000, 1.1, 65536),
                                   (0.0, 0.4, 17), (2 * math.pi, 0.3, 9), (math.pi, 0.0, 10)])
def test_dirichlet_cos_sum_matches_fsum(a, b, n):
    brute = math.fsum(math.cos(a * k + b) for k in range(n))
    assert ref.dirichlet_cos_sum(a, b, n) == pytest.approx(brute, rel=1e-9, abs=1e-9)


def test_sine_mean_square_matches_fsum():
    A, f, fs, n, ph, dc = 0.5, 997.3, 48000.0, 20000, 0.3, 0.01
    brute = math.fsum((A * math.sin(2 * math.pi * f / fs * k + ph) + dc) ** 2 for k in range(n)) / n
    assert ref.sine_mean_square(A, f, fs, n, ph, dc) == pytest.approx(brute, rel=1e-11)


def test_multitone_mean_square_matches_fsum():
    fr, am, ph, fs, n = [440.0, 1234.5, 5000.25], [0.3, 0.2, 0.1], [0.0, 0.5, 1.0], 48000.0, 9000
    brute = math.fsum(sum(a * math.sin(2 * math.pi * f / fs * k + p) for f, a, p in zip(fr, am, ph)) ** 2
                      for k in range(n)) / n
    assert ref.multitone_mean_square(fr, am, ph, fs, n) == pytest.approx(brute, rel=1e-10)


def test_window_closed_forms_against_scipy_windows():
    for coeffs, w in ((ref.HANN, sw.hann(1000, sym=False)),
                      (ref.BLACKMAN_HARRIS_4_HARRIS_1978, sw.blackmanharris(1000, sym=False))):
        s1, s2 = ref.cosine_sum_window_sums(coeffs, 1000)
        assert s1 == pytest.approx(math.fsum(w), rel=1e-12)
        assert s2 == pytest.approx(math.fsum(w * w), rel=1e-12)
    # Published ENBW (Harris 1978 / Heinzel et al. 2002): Hann 1.50 bins, BH4 (-92 dB) 2.0044 bins
    assert ref.enbw_bins(ref.HANN) == 1.5
    assert ref.enbw_bins(ref.BLACKMAN_HARRIS_4_HARRIS_1978) == pytest.approx(2.0044, abs=5e-5)


def test_direct_dft_matches_definition_small():
    x = np.array([1.0, -2.0, 0.5, 3.0, 0.25])
    n = x.size
    for k in range(n):
        re = math.fsum(x[m] * math.cos(2 * math.pi * k * m / n) for m in range(n))
        im = -math.fsum(x[m] * math.sin(2 * math.pi * k * m / n) for m in range(n))
        assert ref.direct_dft(x)[k] == pytest.approx(complex(re, im), abs=1e-12)


def test_dft_of_cosine_integer_bin_is_n_over_2():
    assert ref.dft_of_cosine(5.0, 64, 5) == pytest.approx(32.0, abs=1e-9)
    assert abs(ref.dft_of_cosine(5.0, 64, 6)) < 1e-9


def test_periodic_projection_of_known_harmonics():
    p = 48
    m = np.arange(p)
    x = 0.7 * np.sin(2 * np.pi * m / p) + 0.1 * np.sin(2 * np.pi * 3 * m / p + 0.4)
    amps = ref.periodic_harmonic_amplitudes(x, 5)
    assert amps[0] == pytest.approx(0.7, abs=1e-14)
    assert amps[2] == pytest.approx(0.1, abs=1e-14)
    assert amps[1] < 1e-14 and amps[3] < 1e-14


def test_weighted_fit_std_reduces_to_crlb_when_unweighted():
    crlb = ref.sine_frequency_crlb_std_hz(0.5, 1e-3, 4096, 48000.0)
    unw = ref.weighted_sine_fit_frequency_std_hz(0.5, 1234.567, 0.7, 1e-3, 4096, 48000.0, "none")
    assert unw == pytest.approx(crlb, rel=0.02)  # 3-parameter CRLB vs 4-parameter model: asymptotically equal
    hann = ref.weighted_sine_fit_frequency_std_hz(0.5, 1234.567, 0.7, 1e-3, 4096, 48000.0, "hann")
    assert hann > unw  # weighting can only lose efficiency in white noise
