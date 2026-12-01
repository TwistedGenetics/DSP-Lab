"""impulse.secondary-paths revision 2 (M2.2 corrective action F-M2.2-5, review document 11 sections 5, 7 and 8).

Development regression fixtures: the cycle-1 held-out misses (2.5 kHz, a/sigma = 10, 60 ... 121 samples from the main
path) become permanent development fixtures here, with their own seeds; they are not held-out evidence."""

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
_spec = importlib.util.spec_from_file_location("ds_rev2", REPO / "scripts" / "m2_2" / "detection_statistics.py")
DS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DS)


@pytest.fixture(autouse=True)
def cfg6():
    with config.use(config.load("6.0.0")):
        yield


def _weak_echo(d: int, f2: float = 2500.0, seed: int = 0):
    peak, sv = DS.sweep_profile(f2)
    amp = 10.0 * DS.SWEEP_SIGMA * float(sv[d]) / peak
    rng = np.random.default_rng(1000 + d + seed)
    return DS.capture_sweep(lambda s: P.echoes(s, [(d, amp)]), rng, DS.SWEEP_SIGMA, "white", f2=f2)


def _near(an, d, tol):
    return [a for a in an.detections() if abs(a["estimate"]["delay_samples"] - d) <= tol]


def test_revision_and_configuration_selection():
    assert S.METHOD_REVISION >= 2          # revision 3 keeps the revision-2 behaviour under 6.0.0
    ir, est = _weak_echo(300, 10000.0)
    an6 = S.analyse(ir, est)
    assert an6.settings["kernel_model_term"] == "measured_mismatch"
    assert an6.thresholds["kernel_model_term"] == "measured_mismatch" and an6.thresholds["measured_mismatch"]
    with config.use(config.load("5.0.0")):
        an5 = S.analyse(ir, est)
    assert "kernel_model_term" not in an5.settings and an5.thresholds["kernel_model_margin_db"] == -40.0
    fixed6 = S.analyse(ir, est, kernel_model_term="fixed_margin")       # the revision-1 rule, selected explicitly
    assert np.array_equal(fixed6.threshold, an5.threshold) and np.array_equal(fixed6.residual, an5.residual)


def test_invalid_selection_is_rejected():
    ir, est = _weak_echo(300, 10000.0)
    with pytest.raises(MeasurementError):
        S.analyse(ir, est, kernel_model_term="guess")
    with pytest.raises(MeasurementError):
        S.analyse(ir, est, kernel_model_term="fixed_margin", _mismatch_variant="disable")


@pytest.mark.parametrize("d", [60, 95, 121])
def test_f_m2_2_5_weak_echo_near_the_main_path_is_detected(d):
    """Cycle-1 held-out misses (2.5 kHz): masked by the fixed -40 dB kernel-model margin, detected with the measured
    model mismatch (the main path is exact here, so its measured mismatch is zero)."""
    ir, est = _weak_echo(d)
    hl = S.kernel_for(ir, est)[0].resolution_halfwidth
    assert len(_near(S.analyse(ir, est), d, hl)) == 1
    assert not _near(S.analyse(ir, est, kernel_model_term="fixed_margin"), d, hl)     # the defect, documented


@pytest.mark.parametrize("taps", [[0.25, 0.5, 0.25], [0.6, 0.3, 0.1]])
def test_dispersive_echo_is_one_secondary_arrival_and_disabling_the_term_is_exposed(taps):
    rng = np.random.default_rng(7)
    ir, est = DS.capture_sweep(lambda s: s + 0.5 * P.fir_filter(np.asarray(taps), P.delay(s, 300)), rng, 1e-4,
                               "white", f2=10000.0)
    an = S.analyse(ir, est)
    assert len(an.detections()) == 1 and abs(an.detections()[0]["estimate"]["delay_samples"] - 300.5) <= 1.0
    info = [m for m in an.thresholds["measured_mismatch"] if abs(m["delay"] - an.main["time_samples"] - 300.5) < 2]
    assert info and any(info[0]["detected"][2:]), "the dispersion is a measured second/third-order mismatch"
    dis = S.analyse(ir, est, _mismatch_variant="disable")
    assert len(dis.detections()) != 1 or len(dis.arrivals) > len(an.arrivals)


def test_paired_echoes_of_a_linear_phase_fir_are_ambiguous_not_secondary():
    """The end taps of a linear-phase FIR appear as arrivals at +/- tau about the main path (paired echoes of its
    passband ripple). The +tau one is ambiguous; the mutation that promotes ambiguous arrivals reports it."""
    h = P.hann_windowed_sinc(33, 0.336)
    rng = np.random.default_rng(11)
    ir, est = DS.capture_sweep(lambda s: P.fir_filter(h, s), rng, 1e-6, "white", f2=10000.0)
    an = S.analyse(ir, est)
    paired = [a for a in an.arrivals if any("paired" in r or "mirror" in r for r in a["interpretation"]["reasons"])]
    assert not an.detections()
    assert paired and all(a["interpretation"]["class"] == S.AMBIGUOUS for a in paired)
    assert S.analyse(ir, est, _mismatch_variant="promote_ambiguous").detections()


def test_mismatch_report_fields():
    ir, est = _weak_echo(95)
    m = S.analyse(ir, est).thresholds["measured_mismatch"][0]
    for key in ("coefficients", "standard_errors", "detected", "upper_bounds", "derivative_model_valid",
                "undetected_bound_max_rel_noise_threshold", "fit_residual_rel_noise"):
        assert key in m
    assert m["derivative_model_valid"] and not any(m["detected"])   # exact main path: no measured mismatch
