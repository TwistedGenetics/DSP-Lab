"""impulse.secondary-paths revision 3: noise-weighted arrival fit (review document 12 section 5, LOC-1)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import secondary as S
from dsp_lab.errors import MeasurementError
from dsp_lab.signals import processors as P

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("ds_rev3", REPO / "scripts" / "m2_2" / "detection_statistics.py")
DS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DS)


@pytest.fixture(autouse=True)
def cfg6():
    with config.use(config.load("6.0.0")):
        yield


def _capture(seed: int, f2: float = 2500.0, d: int = 300):
    peak, sv = DS.sweep_profile(f2)
    amp = 10.0 * DS.SWEEP_SIGMA * float(sv[d]) / peak
    rng = np.random.default_rng(seed)
    ir, est = DS.capture_sweep(lambda s: P.echoes(s, [(d, amp)]), rng, DS.SWEEP_SIGMA, "white", f2=f2)
    return ir, est, amp


def test_uniform_is_the_default_and_unchanged():
    ir, est, _ = _capture(1)
    a = S.analyse(ir, est)
    b = S.analyse(ir, est, arrival_fit_weighting="uniform")
    assert S.METHOD_REVISION == 3 and "arrival_fit_weighting" not in a.settings
    assert np.array_equal(a.threshold, b.threshold) and a.components == b.components
    with pytest.raises(MeasurementError):
        S.analyse(ir, est, arrival_fit_weighting="guess")


def test_weighted_fit_reports_its_basis_and_keeps_the_detection():
    ir, est, _ = _capture(2)
    an = S.analyse(ir, est, arrival_fit_weighting="noise_weighted")
    info = an.thresholds["arrival_fit_weighting"]
    assert info["applied"] and info["noise_spectrum"].startswith("noise reference") and info["weight_dynamic_range_db"] > 0
    assert an.settings["arrival_fit_weighting"] == "noise_weighted"
    assert len([a for a in an.detections() if abs(a["estimate"]["delay_samples"] - 300) <= 9]) == 1


def test_weighted_fit_is_more_efficient_than_the_uniform_fit():
    """LOC-1 root cause: the standardised delay spread of the uniform fit is ~1.8 at 2.5 kHz (cycle 2); the weighted
    fit approaches the bound (crb_verification.py). 24 paired trials; the weighted spread must be the smaller one and
    below 1.5 (the uniform fit's theoretical 1.76)."""
    sys_path = REPO / "scripts" / "m2_2" / "detection_statistics_v2.py"
    spec = importlib.util.spec_from_file_location("v2_rev3", sys_path)
    v2 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v2)
    zu, zw = [], []
    for t in range(24):
        ir, est, amp = _capture(100 + t)
        sd = v2.crb_delay(est, DS.SWEEP_SIGMA, amp)
        for mode, acc in (("uniform", zu), ("noise_weighted", zw)):
            hit = [a for a in S.analyse(ir, est, arrival_fit_weighting=mode).detections()
                   if abs(a["estimate"]["delay_samples"] - 300) <= 9]
            acc.append((hit[0]["estimate"]["delay_samples"] - 300) / sd)
    assert np.std(zw) < np.std(zu) and np.std(zw) < 1.5


def test_direct_capture_without_reference_keeps_the_uniform_fit_with_reason():
    x = DS.gen.impulse(DS.L)
    y = P.echoes(x, [(300, 0.1)]) + DS.noise(np.random.default_rng(3), DS.L, 1e-4, "white")
    ir = DS.impulse.direct_impulse(x, y, DS.FS, strict=False)
    an = S.analyse(ir, arrival_fit_weighting="noise_weighted")
    info = an.thresholds["arrival_fit_weighting"]
    assert info["applied"] is False and "white capture noise" in info["reason"]


def test_zero_noise_reference_power_falls_back_with_reason():
    """A noise reference with no power (digital silence) gives no defensible weights: uniform fit, reason recorded."""
    x = DS.gen.impulse(DS.L)
    y = P.echoes(x, [(300, 0.1)]) + DS.noise(np.random.default_rng(4), DS.L, 1e-4, "white")
    ir = DS.impulse.direct_impulse(x, y, DS.FS, noise=DS.noise(np.random.default_rng(5), DS.L, 1e-4, "white"),
                                   strict=False)
    an = S.analyse(ir, noise=np.zeros(DS.L), arrival_fit_weighting="noise_weighted")
    info = an.thresholds["arrival_fit_weighting"]
    assert info["applied"] is False and "not defensible" in info["reason"]
