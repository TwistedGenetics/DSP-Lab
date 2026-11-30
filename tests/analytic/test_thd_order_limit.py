"""LAB-M1-005: limited-order THD is labelled as such and the excluded orders are reported."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest
import scipy.io.wavfile

from dsp_lab import config
from dsp_lab.analysis import distortion
from dsp_lab.cli import main
from dsp_lab.reference import analytic as ref
from dsp_lab.signals import generators as gen

FS = 48000.0
N = 65536
AMPS = [1.0 / k for k in range(1, 301)]


@pytest.fixture(scope="module")
def saw55():
    return gen.harmonic_series(FS, N, 55.0, AMPS)


def test_default_cap_flags_order_limit(saw55):
    d = distortion.measure_distortion(saw55, FS)
    assert d.thd_is_order_limited and d.thd_order_limit == 50
    assert d.harmonics_in_band == int(20000 // 55) - 1 and d.harmonics_excluded_by_cap == int(20000 // 55) - 50
    assert d.thd_ratio == pytest.approx(ref.thd_ratio(AMPS[:50]), rel=1e-9)
    assert d.thd_ratio < ref.thd_ratio(AMPS) * 0.99  # limited-order THD under-reports here
    assert d.thd_full_band_estimate_ratio == pytest.approx(ref.thd_ratio(AMPS), rel=1e-5)
    assert d.thdn_ratio == pytest.approx(ref.thd_ratio(AMPS), rel=1e-8)
    assert "limited by max_harmonic=50" in d.thd_scope


def test_raising_the_cap_removes_the_limit(saw55):
    d = distortion.measure_distortion(saw55[:16384], FS, max_harmonic=400)
    assert not d.thd_is_order_limited and d.excluded_harmonics_power_ratio == 0.0
    assert d.thd_full_band_estimate_ratio == d.thd_ratio
    assert d.thd_ratio == pytest.approx(ref.thd_ratio(AMPS), rel=1e-6)


def test_high_fundamental_not_limited():
    d = distortion.measure_distortion(gen.harmonic_series(FS, N, 1000.37, [1.0, 0.01, 0.005]), FS)
    assert not d.thd_is_order_limited and d.harmonics_in_band == 18 and "all in-band orders" in d.thd_scope


def test_machine_readable_in_analyse_report(tmp_path, saw55):
    wav = tmp_path / "saw.wav"
    scipy.io.wavfile.write(wav, 48000, (0.4 * saw55 / np.max(np.abs(saw55))).astype(np.float32))
    js = tmp_path / "a.json"
    assert main(["analyse", str(wav), "--metrics", "distortion", "--json", str(js)]) == 0
    rec = json.loads(js.read_text())["results"][0]
    m = {x["metric"]: x["value"] for x in rec["metrics"]}
    assert m["thd_is_order_limited"] is True and m["harmonics_excluded_by_cap"] > 0
    assert m["thd_full_band_estimate_ratio"] > m["thd_ratio"]
    assert rec["measurements"]["distortion"]["thd_scope"].startswith("orders 2..50")


# ---- full-band estimate labelling (M1 acceptance response) --------------------------

def _independent_noise_ratio(noise, n, fs, f0, lo, hi, half, integrated_bins, fund_rms):
    """Noise power the estimator should attribute to the integration windows,
    computed from the noise alone with NumPy's FFT and a periodic Hann window
    built from its definition (no dsp_lab.analysis code)."""
    m = np.arange(n)
    w = 0.5 - 0.5 * np.cos(2.0 * np.pi * m / n)
    X = np.fft.rfft(noise * w)
    p = 2.0 * np.abs(X) ** 2 / (fs * np.sum(w * w))
    df = fs / n
    k = np.arange(p.size)
    mask = (k * df >= lo) & (k * df <= hi) & (k > 0)
    for h in range(1, int(math.floor(hi / f0)) + 2):
        kc = int(round(h * f0 / df))
        mask[max(kc - half, 0):kc + half + 1] = False
    return float(np.mean(p[mask])) * df * integrated_bins / (fund_rms * fund_rms)


def test_full_band_estimate_status_exact_without_excluded_orders():
    d = distortion.measure_distortion(gen.harmonic_series(FS, N, 1000.0, [1.0, 0.01, 0.005]), FS)
    assert not d.thd_is_order_limited
    assert d.thd_full_band_estimate_status == "exact" and d.thd_full_band_estimate_ratio == d.thd_ratio
    assert d.excluded_harmonics_noise_contamination is None


def test_full_band_estimate_noise_term_equals_independent_noise_floor():
    n, f0 = 48000, 200.0
    amps = [1.0 / k for k in range(1, 101)]
    noise = gen.white_noise(n, 0.05, seed=4242)
    d = distortion.measure_distortion(gen.harmonic_series(FS, n, f0, amps) + noise, FS)
    assert d.thd_is_order_limited and d.harmonics_excluded_by_cap == 50
    expected = _independent_noise_ratio(noise, n, FS, d.fundamental_hz, 20.0, 20000.0, 3, 50 * 7, d.fundamental_rms)
    # The fit removes noise only within +/-1 bin of the fitted (coherent) harmonics, all of
    # which are excluded from the floor estimate, so the two agree to rounding.
    assert d.excluded_harmonics_noise_power_ratio == pytest.approx(expected, rel=1e-6)
    assert d.excluded_harmonics_noise_contamination == pytest.approx(
        d.excluded_harmonics_noise_power_ratio / d.excluded_harmonics_power_ratio, rel=1e-12)


@pytest.mark.parametrize("sigma,status", [(0.0, "estimate"), (0.01, "estimate"), (0.5, "not_valid")])
def test_full_band_estimate_status_follows_noise_contamination(sigma, status):
    n = 48000
    x = gen.harmonic_series(FS, n, 200.0, [1.0 / k for k in range(1, 101)])
    if sigma:
        x = x + gen.white_noise(n, sigma, seed=4243)
    d = distortion.measure_distortion(x, FS)
    assert d.thd_full_band_estimate_status == status
    limit = config.active().validity("thd_full_band_estimate", "max_noise_contamination")
    assert (d.excluded_harmonics_noise_contamination <= limit) == (status == "estimate")
    if status == "not_valid":
        assert any(r.startswith("noise contamination") for r in d.thd_full_band_estimate_reasons)


def test_full_band_estimate_not_valid_when_harmonics_are_unresolved():
    # 10 Hz bins, f0 = 50 Hz: 5-bin spacing < 2*3+1, windows shrink to +/-2 bins.
    d = distortion.measure_distortion(gen.harmonic_series(FS, 4800, 50.0, [1.0 / k for k in range(1, 101)]), FS,
                                      f0_hint=50.0)
    assert d.harmonic_spacing_bins == pytest.approx(5.0, rel=1e-5)
    assert d.thd_full_band_estimate_status == "not_valid"
    assert any(r.startswith("harmonics not resolved") for r in d.thd_full_band_estimate_reasons)
    assert "+/-2 bins" in d.excluded_harmonics_estimate_method


def test_noise_does_not_change_the_limited_order_thd_label_or_value_scope():
    amps = [1.0 / k for k in range(1, 101)]
    clean = distortion.measure_distortion(gen.harmonic_series(FS, 48000, 200.0, amps), FS)
    assert clean.thd_ratio == pytest.approx(ref.thd_ratio(amps[:50]), rel=1e-9)
    assert clean.thd_scope.startswith("orders 2..50 of 100")
