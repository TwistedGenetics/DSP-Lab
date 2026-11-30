"""Band power at the spectrum endpoints (M1 acceptance response, additional
mathematical checks): DC and Nyquist bins for odd and even N, full-band power
conservation, additivity, narrow endpoint bands, DC-only and Nyquist-only
signals.

Expected values come from construction and from the time-domain Parseval
identity sum(w^2 x^2) / sum(w^2), with windows taken from SciPy (an
implementation independent of dsp_lab.analysis)."""

from __future__ import annotations

import math

import numpy as np
import pytest
import scipy.signal.windows as sw

from dsp_lab.analysis import spectrum
from dsp_lab.reference import analytic as ref
from dsp_lab.signals import generators as gen

FS = 48000.0
NYQ = FS / 2.0
SIZES = (8, 9, 64, 65, 1024, 1025, 4097)
SCIPY_WINDOWS = {
    "rectangular": lambda n: np.ones(n),
    "hann": lambda n: sw.hann(n, sym=False),
    "blackman-harris-4": lambda n: sw.blackmanharris(n, sym=False),
    "flattop": lambda n: sw.flattop(n, sym=False),
}
REL = 1e-12      # float64 summation over <= 4097 terms (same bound as analyzer_tolerances.float64_sum_rel)
ZERO = 1e-24     # FFT rounding floor for coherent unit-scale signals (analyzer_tolerances.zero_power_abs)


def _bp(x, window, lo, hi):
    return spectrum.band_power(spectrum.power_spectral_density(x, FS, window), lo, hi, edge="fractional")


@pytest.mark.parametrize("n", SIZES)
@pytest.mark.parametrize("window", list(SCIPY_WINDOWS))
def test_full_band_equals_time_domain_parseval(n, window):
    x = gen.white_noise(n, 1.0, seed=7000 + n)
    w = SCIPY_WINDOWS[window](n)
    expected = math.fsum(w * w * x * x) / math.fsum(w * w)
    assert _bp(x, window, 0.0, NYQ) == pytest.approx(expected, rel=REL)


@pytest.mark.parametrize("n", SIZES)
def test_band_power_is_additive_across_any_split(n):
    x = gen.white_noise(n, 1.0, seed=7100 + n)
    psd = spectrum.power_spectral_density(x, FS, "hann")
    full = spectrum.band_power(psd, 0.0, NYQ)
    df = FS / n
    for f in (df / 8, df / 4, df / 2, 0.7 * df, 1.5 * df, 0.37 * NYQ, NYQ - 1.5 * df, NYQ - df / 2, NYQ - df / 4,
              NYQ - df / 8):
        assert spectrum.band_power(psd, 0.0, f) + spectrum.band_power(psd, f, NYQ) == pytest.approx(full, rel=REL)


@pytest.mark.parametrize("n", SIZES)
def test_dc_only_signal_rectangular(n):
    c, df = 0.25, FS / n
    x = gen.dc_signal(n, c)
    assert _bp(x, "rectangular", 0.0, df / 2) == pytest.approx(c * c, rel=REL)
    assert _bp(x, "rectangular", 0.0, df / 4) == pytest.approx(c * c / 2, rel=REL)   # DC bin is half-width
    assert _bp(x, "rectangular", 0.0, df / 8) == pytest.approx(c * c / 4, rel=REL)
    assert _bp(x, "rectangular", df / 2, NYQ) <= ZERO


@pytest.mark.parametrize("n", SIZES)
def test_dc_only_signal_hann_main_lobe_split(n):
    """Hann (a0 = a1 = 1/2) puts a0^2 / (a0^2 + a1^2/2) = 2/3 of a constant's
    power in bin 0 and 1/3 in bin 1."""
    c, df = 0.25, FS / n
    x = gen.dc_signal(n, c)
    assert _bp(x, "hann", 0.0, df / 2) == pytest.approx(2 * c * c / 3, rel=REL)
    assert _bp(x, "hann", 0.0, df / 4) == pytest.approx(c * c / 3, rel=REL)
    assert _bp(x, "hann", 0.0, 3 * df / 2) == pytest.approx(c * c, rel=REL)


@pytest.mark.parametrize("n", [s for s in SIZES if s % 2 == 0])
def test_nyquist_only_signal_even_n(n):
    a, df = 0.5, FS / n
    x = a * np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    assert _bp(x, "rectangular", NYQ - df / 2, NYQ) == pytest.approx(a * a, rel=REL)     # Nyquist bin: half-width
    assert _bp(x, "rectangular", NYQ - df / 4, NYQ) == pytest.approx(a * a / 2, rel=REL)
    assert _bp(x, "rectangular", 0.0, NYQ - df / 2) <= ZERO
    assert _bp(x, "hann", NYQ - df / 2, NYQ) == pytest.approx(2 * a * a / 3, rel=REL)   # same split as DC
    assert _bp(x, "hann", NYQ - 3 * df / 2, NYQ) == pytest.approx(a * a, rel=REL)


@pytest.mark.parametrize("n", [s for s in SIZES if s % 2 == 1])
def test_highest_bin_signal_odd_n(n):
    """Odd N has no Nyquist bin: the last bin k = (N-1)/2 sits at Fs/2 - df/2
    and represents the full-width interval [Fs/2 - df, Fs/2]."""
    a, df = 0.5, FS / n
    k = (n - 1) // 2
    m = np.arange(n)
    x = a * np.cos(2.0 * np.pi * ((k * m) % n) / n)
    p = a * a / 2
    assert _bp(x, "rectangular", NYQ - df, NYQ) == pytest.approx(p, rel=REL)
    assert _bp(x, "rectangular", NYQ - df / 2, NYQ) == pytest.approx(p / 2, rel=REL)
    assert _bp(x, "rectangular", NYQ - df / 4, NYQ) == pytest.approx(p / 4, rel=REL)
    # The band edge NYQ - df coincides with the last bin's lower interval limit; the two
    # float64 computations may differ by ~2 ulp(Fs/2), i.e. a fraction ~2 ulp(Fs/2)/df of
    # that bin (LAB-FFT-008, J_EDGE).
    assert _bp(x, "rectangular", 0.0, NYQ - df) <= 4 * math.ulp(NYQ) / df * p + ZERO


@pytest.mark.parametrize("n", (1024, 1025))
def test_narrow_endpoint_bands_match_the_reference_weights(n):
    """Narrow bands at both ends against the independent per-bin weight
    definition (reference.analytic.band_edge_weights)."""
    df = FS / n
    psd = spectrum.power_spectral_density(gen.white_noise(n, 1.0, seed=7200 + n), FS, "hann")
    for lo, hi in ((0.0, df / 10), (df / 10, df / 3), (0.0, df), (NYQ - df / 10, NYQ), (NYQ - df, NYQ - df / 3)):
        w = ref.band_edge_weights(n, FS, lo, hi, "fractional")
        expected = math.fsum(psd.values * w) * df
        assert spectrum.band_power(psd, lo, hi) == pytest.approx(expected, rel=REL, abs=ZERO)


def test_full_band_estimate_of_white_noise_band_is_unbiased_at_the_endpoints():
    """The expectation of the fractional estimator equals sigma^2 (hi - lo)/(Fs/2)
    for bands that touch DC or Nyquist, for even and odd N (exact mean)."""
    for n in (1024, 1025):
        df = FS / n
        for lo, hi in ((0.0, df / 4), (0.0, 2.5 * df), (NYQ - df / 4, NYQ), (NYQ - 2.5 * df, NYQ), (0.0, NYQ)):
            mu, _ = ref.white_noise_band_power_stats(n, FS, 1.0, lo, hi, "fractional", ref.RECTANGULAR)
            assert mu == pytest.approx((hi - lo) / NYQ, rel=REL)
