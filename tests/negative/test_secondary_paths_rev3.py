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


# ------------------------------------------------------------------ symmetric-mirror rule (review document 12 s.6)

def _fir_capture(seed: int, echo: tuple[int, float] | None = None, pre: tuple[int, float] | None = None):
    h = P.hann_windowed_sinc(61, 0.311)
    rng = np.random.default_rng(seed)

    def dev(s):
        y = P.delay(P.fir_filter(h, s), 200)                      # main arrival of the FIR at 230
        if echo:
            y = y + echo[1] * P.delay(s, 230 + echo[0])
        if pre:
            y = y + pre[1] * P.delay(s, 230 - pre[0])
        return y
    return DS.capture_sweep(dev, rng, 1e-5, "white", f2=10000.0)


R3 = dict(arrival_fit_weighting="noise_weighted", paired_response_rule="symmetric_mirror")


def test_fir_end_taps_are_not_trusted_secondary_arrivals_with_the_mirror_rule():
    ir, est = _fir_capture(1)
    an = S.analyse(ir, est, **R3)
    assert not [a for a in an.detections() if a["trust"]["trusted"]]
    assert an.settings["paired_response_rule"] == "symmetric_mirror"


def test_genuine_echo_beyond_the_filter_extent_stays_a_secondary_arrival():
    ir, est = _fir_capture(2, echo=(120, 0.01))
    an = S.analyse(ir, est, **R3)
    assert [a for a in an.detections() if abs(a["estimate"]["delay_samples"] - 120) <= 2 and a["trust"]["trusted"]]


def test_genuine_echo_with_an_equal_symmetric_counterpart_is_ambiguous_not_dropped():
    """Symmetry is not proof of filter ringing: an echo with an equal pre-echo is kept, as ambiguous, with both
    hypotheses."""
    ir, est = _fir_capture(3, echo=(120, 0.01), pre=(120, 0.01))
    an = S.analyse(ir, est, **R3)
    near = [a for a in an.arrivals if abs(abs(a["estimate"]["delay_samples"]) - 120) <= 2]
    assert near and all(a["interpretation"]["class"] == S.AMBIGUOUS for a in near)
    assert all(any("pre- and post-echo pair" in h for h in a["interpretation"]["hypotheses"]) for a in near)


def test_mirror_rule_is_not_the_default_of_configuration_6():
    ir, est = _fir_capture(1)
    assert "paired_response_rule" not in S.analyse(ir, est).settings
    with pytest.raises(MeasurementError):
        S.analyse(ir, est, paired_response_rule="guess")


# ------------------------------------------------------------------ configuration 7.0.0 and the bounded pursuit search

def _v3():
    spec = importlib.util.spec_from_file_location("v3_rev3", REPO / "scripts" / "m2_2" / "detection_statistics_v3.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _cycling_capture():
    """Development fixture fp-00727 of the inspected cycle-2 calibration root (2026120201, scale 0.25): an echo-free
    minimum-phase FIR (5 taps), 2.5 kHz sweep, 16-bit quantisation. Under revision 2 the matching pursuit prunes and
    re-adds an arrival in the same resolution lobe until the component limit (20 s); review document 12 section 9."""
    v3 = _v3()
    meta, x, y, ref = v3.generate_one({"id": "fp-00727", "family": "fp", "seed": 1698313930033831325, "mode": "sweep"})
    assert meta["device"] == "minimum-phase FIR 5 taps" and meta["noise"] == "quantisation"
    est = v3.transfer.estimate_aperiodic(x, y, v3.FS, noise=ref, strict=False)
    return v3.impulse.deconvolve(est, beta=1e-3), est


def test_configuration_7_selects_the_revision_3_behaviour():
    ir, est, _ = _capture(5)
    with config.use(config.load("7.0.0")):
        a = S.analyse(ir, est)
    b = S.analyse(ir, est, **R3, pruned_arrival_reentry="excluded_on_repeat")
    assert {k: a.settings[k] for k in ("arrival_fit_weighting", "paired_response_rule", "pruned_arrival_reentry")} == {
        "arrival_fit_weighting": "noise_weighted", "paired_response_rule": "symmetric_mirror",
        "pruned_arrival_reentry": "excluded_on_repeat"}
    assert np.array_equal(a.threshold, b.threshold) and a.components == b.components
    assert a.diagnostics["pursuit"]["limit"] is None


def test_repeat_prune_guard_is_not_the_default_of_configuration_6():
    ir, est, _ = _capture(6)
    an = S.analyse(ir, est)
    assert "pruned_arrival_reentry" not in an.settings and "pursuit" not in an.diagnostics
    with pytest.raises(MeasurementError):
        S.analyse(ir, est, pruned_arrival_reentry="excluded")


@pytest.mark.slow
def test_repeat_prune_guard_bounds_a_cycling_pursuit():
    ir, est = _cycling_capture()
    old = S.analyse(ir, est, **R3)                                  # revision-2 search: cycles to the limit
    assert old.diagnostics["residual_summary"]["component_limit_reached"]
    new = S.analyse(ir, est, **R3, pruned_arrival_reentry="excluded_on_repeat")
    p = new.diagnostics["pursuit"]
    assert p["limit"] is None and p["lobes_excluded_after_repeated_prune"] >= 1 and p["iterations"] < 4 * 64
    assert not new.diagnostics["residual_summary"]["component_limit_reached"]
    assert not [a for a in new.detections() if a["trust"]["trusted"]]          # echo-free: nothing trusted


def _allpass_capture(seed: int, f2: float):
    """Ringing fixture 'allpass / beyond' (scripts/m2_2/ringing_fixtures.py, development seeds 2026120750...): a
    first-order all-pass main path and a genuine echo (a/sigma 15) 50 samples after it, bypassing the all-pass."""
    spec = importlib.util.spec_from_file_location("ringing_rev3", REPO / "scripts" / "m2_2" / "ringing_fixtures.py")
    rf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rf)
    rng = np.random.default_rng(seed)
    dev, centre, half = rf.family("allpass", rng)
    d = centre + half + 40
    peak, sv = DS.sweep_profile(f2)
    amp = 15.0 * DS.SWEEP_SIGMA * float(sv[d]) / peak
    return DS.capture_sweep(lambda s: dev(s) + amp * P.delay(s, d), rng, DS.SWEEP_SIGMA, "white", f2=f2), d


@pytest.mark.parametrize("seed", [2026120750, 2026120751])
def test_weighted_estimates_do_not_change_the_classification(seed):
    """Cycle-3 development finding: classifying on the residual of the noise-weighted fit raised the main-path
    background term and turned genuine echoes beyond an all-pass response into ambiguous (5 of 12). The weighted fit
    now gives the reported estimates only; detection and classification use the uniform fit."""
    (ir, est), d = _allpass_capture(seed, 5000.0)
    with config.use(config.load("7.0.0")):
        an = S.analyse(ir, est)
    uni = S.analyse(ir, est, **{**R3, "arrival_fit_weighting": "uniform"}, pruned_arrival_reentry="excluded_on_repeat")
    hit = [a for a in an.detections() if abs(a["estimate"]["delay_samples"] - d) <= 2 and a["trust"]["trusted"]]
    assert hit and hit[0]["estimate"]["fit"] == "noise_weighted"
    assert [a["interpretation"]["class"] for a in an.arrivals] == [a["interpretation"]["class"] for a in uni.arrivals]
    assert [a["trust"]["trusted"] for a in an.arrivals] == [a["trust"]["trusted"] for a in uni.arrivals]
    assert np.array_equal(an.threshold, uni.threshold) and an.components == uni.components
    assert an.thresholds["arrival_fit_weighting"]["stage"].startswith("final joint re-estimation")
