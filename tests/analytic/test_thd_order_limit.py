"""LAB-M1-005: limited-order THD is labelled as such and the excluded orders are reported."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest
import scipy.io.wavfile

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
