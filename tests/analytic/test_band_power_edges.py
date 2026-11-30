"""LAB-M1-006: band-power accuracy at bin and band boundaries, across FFT
lengths, sample rates and windows. Expected values: exact estimator mean and
variance from reference.analytic.white_noise_band_power_stats."""

from __future__ import annotations

import math

import numpy as np
import pytest

from dsp_lab.analysis import spectrum
from dsp_lab.analysis.spectrum import COSINE_SUM_COEFFICIENTS
from dsp_lab.reference import analytic as ref
from dsp_lab.signals import generators as gen


@pytest.mark.parametrize("n,fs", [(1024, 44100.0), (4096, 48000.0), (8192, 96000.0)])
@pytest.mark.parametrize("window", ["rectangular", "hann", "blackman-harris-4"])
@pytest.mark.parametrize("edges", [(100.0, 110.0), (100.37, 113.81), (40.5, 41.5)])
def test_noise_band_power_matches_exact_estimator_statistics(n, fs, window, edges):
    df = fs / n
    lo, hi = edges[0] * df, edges[1] * df
    seeds = 400
    for edge in ("fractional", "inclusive"):
        vals = [spectrum.band_power(spectrum.power_spectral_density(gen.white_noise(n, 1.0, seed=1000 + s), fs, window),
                                    lo, hi, edge=edge) for s in range(seeds)]
        mu, var = ref.white_noise_band_power_stats(n, fs, 1.0, lo, hi, edge, COSINE_SUM_COEFFICIENTS[window])
        assert abs(np.mean(vals) - mu) <= 5 * math.sqrt(var / seeds), (edge, np.mean(vals), mu)
    mu_frac, _ = ref.white_noise_band_power_stats(n, fs, 1.0, lo, hi, "fractional", COSINE_SUM_COEFFICIENTS[window])
    assert mu_frac == pytest.approx((hi - lo) / (fs / 2), rel=1e-12)  # fractional rule is unbiased


def test_inclusive_bias_is_the_bin_count_error():
    n, fs = 4096, 48000.0
    df = fs / n
    mu, _ = ref.white_noise_band_power_stats(n, fs, 1.0, 1000 * df, 1010 * df, "inclusive")
    assert mu / (10 * df / (fs / 2)) == pytest.approx(1.1, rel=1e-12)  # 11 bins counted for a 10-bin band


@pytest.mark.parametrize("window,on_edge_frac,on_edge_incl", [
    ("hann", 0.5, 5.0 / 6.0),
    ("rectangular", 0.5, 1.0),
])
def test_coherent_tone_exactly_on_edge(window, on_edge_frac, on_edge_incl):
    n, fs = 4096, 48000.0
    df = fs / n
    p = spectrum.power_spectral_density(gen.coherent_sine(n, 1010, 1.0), fs, window)
    assert spectrum.band_power(p, 1000 * df, 1010 * df, edge="fractional") / 0.5 == pytest.approx(on_edge_frac, abs=1e-12)
    assert spectrum.band_power(p, 1000 * df, 1010 * df, edge="inclusive") / 0.5 == pytest.approx(on_edge_incl, abs=1e-12)


@pytest.mark.parametrize("window,clear_bins", [("rectangular", None), ("hann", 3), ("blackman-harris-4", 5)])
def test_non_coherent_tone_transition_width(window, clear_bins):
    """Tones further than `clear_bins` from an edge are counted to within 1e-3 of
    fully in/out (Hann, Blackman-Harris); the rectangular window never settles
    within 6 bins because of its 1/d^2 leakage (documented limitation)."""
    n, fs = 4096, 48000.0
    df = fs / n
    lo, hi = 1000.0 * df, 1100.0 * df
    errs = []
    for d in np.arange(-6.0, 6.01, 0.37):
        f = hi + d * df
        p = spectrum.power_spectral_density(gen.sine(fs, n, f, 1.0), fs, window)
        frac = spectrum.band_power(p, lo, hi) / spectrum.band_power(p, 0.0, fs / 2)
        target = 1.0 if d < 0 else 0.0
        errs.append((abs(d), abs(frac - target)))
    if clear_bins is None:
        assert max(e for a, e in errs if a > 5) > 1e-3
    else:
        assert max(e for a, e in errs if a > clear_bins) < 1e-3


def test_bad_edge_mode_rejected():
    from dsp_lab.errors import MeasurementError
    p = spectrum.power_spectral_density(gen.white_noise(1024, 1.0, seed=1), 48000.0)
    with pytest.raises(MeasurementError):
        spectrum.band_power(p, 100.0, 200.0, edge="nearest")
