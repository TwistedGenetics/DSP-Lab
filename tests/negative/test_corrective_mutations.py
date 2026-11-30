"""Mutation tests for the M2.1 corrective actions: each correction is reverted
(to the eec62d4 behaviour, or switched off through an UNVALIDATED
configuration override) and the fixture that closes the finding must then
FAIL or ERROR. The unmutated fixture must PASS first, so a mutation that is
not detected is a real gap, not a broken fixture."""

from __future__ import annotations

import math

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import impulse, linearity, transfer
from dsp_lab.runner import cases  # noqa: F401  (registers every case)
from dsp_lab.runner.framework import REGISTRY, run_case
from dsp_lab.signals import generators as gen


def _run(case_id: str) -> dict:
    return run_case(next(c for c in REGISTRY if c.case_id == case_id))


ORIG_AMB = transfer.TransferEstimate.delay_ambiguity
ORIG_VALIDATE = transfer.validate_periodic_stimulus
ORIG_PEAK = impulse._peak_with_trust


def _always_absolute(self, method):                       # LAB-M2-001: modulo-P delay presented as absolute
    a = ORIG_AMB(self, method)
    a.update(absolute=True, modulus_samples=None)
    return a


def _old_signed_index(n_fft):                              # LAB-M2-002: eec62d4 index (wrong for odd N)
    t = np.arange(n_fft, dtype=np.float64)
    t[n_fft // 2:] -= n_fft
    return t


def _first_period_only(x, period, capture_length=None):    # LAB-M2-004: eec62d4 used x[:period] unchecked
    x = np.asarray(x, dtype=np.float64)
    if x.size < period:
        return ORIG_VALIDATE(x, period, capture_length)
    return x[:int(period)].copy()


def _no_stimulus_check(xa, xb, **kw):                     # LAB-M2-005: level evidence accepted unchecked
    return {"status": linearity.EVALUATED, "reasons": [], "level_difference_db": 0.0}


def _whole_tail_window(v, w):                              # LAB-M2-007: short-window statistic removed
    return math.sqrt(float(np.mean(v * v)))


def _raw_peak(validated_causal, raw_causal, diag, fs):     # LAB-M2-008: raw content sets the reported peak
    out = ORIG_PEAK(validated_causal, raw_causal, diag, fs)
    out.update(impulse._peak(raw_causal, fs))
    return out


MUTATIONS = [
    ("periodic delay reported as absolute", "LAB-TF-026",
     [(transfer.TransferEstimate, "delay_ambiguity", _always_absolute)]),
    ("phase-difference range ignored (always absolute)", "LAB-TF-027",
     [(transfer.TransferEstimate, "delay_ambiguity", _always_absolute)]),
    ("eec62d4 signed index for odd N", "LAB-TF-028", [(transfer, "centred_time_index", _old_signed_index)]),
    ("periodic stimulus taken as its first period, unchecked", "LAB-TF-N06",
     [(transfer, "validate_periodic_stimulus", _first_period_only)]),
    ("level evidence accepted without stimulus check", "LAB-TF-N07",
     [(linearity, "stimulus_level_evidence", _no_stimulus_check)]),
    ("short-window tail statistic replaced by the whole-tail RMS", "LAB-TF-N09",
     [(transfer, "_max_window_rms", _whole_tail_window)]),
    ("raw IR peak reported instead of the validated one", "LAB-TF-N10",
     [(impulse, "_peak_with_trust", _raw_peak)]),
]


@pytest.mark.parametrize("name,case_id,patches", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_corrective_mutation_is_caught(monkeypatch, name, case_id, patches):
    assert _run(case_id)["verdict"] == "PASS"
    for obj, attr, repl in patches:
        monkeypatch.setattr(obj, attr, repl)
    mutated = _run(case_id)
    assert mutated["verdict"] in ("FAIL", "ERROR"), (name, mutated["verdict"])


@pytest.mark.parametrize("setting,value,case_id", [
    # LAB-M2-003: per-bin (and global) period consistency switched off
    ("measurement_validity.transfer.max_period_deviation_db", 1000.0, "LAB-TF-029"),
    # LAB-M2-007: tail-peak rule switched off (revision-1 RMS rule only)
    ("measurement_validity.transfer.capture_tail_peak_max_db", 0.0, "LAB-TF-N08"),
    # LAB-M2-005: level-difference requirement switched off (identical stimuli accepted)
    ("measurement_validity.transfer.min_level_difference_db", 0.0, "LAB-TF-N07"),
    # LAB-M2-005: stimulus-shape requirement switched off (a different stimulus accepted as level evidence)
    ("measurement_validity.transfer.max_stimulus_shape_deviation", 1e9, "LAB-TF-N07"),
])
def test_disabled_corrective_threshold_is_caught(setting, value, case_id):
    assert _run(case_id)["verdict"] == "PASS"
    with config.overridden({setting: value}, validate=False):
        mutated = _run(case_id)
    assert mutated["verdict"] in ("FAIL", "ERROR"), (setting, mutated["verdict"])


# --------------------------------------------------------------------------- direct regressions

def test_odd_period_multisine_has_the_requested_rms_and_no_false_nyquist_bin():
    """F3 (found while reproducing LAB-M2-002, recorded under LAB-M2-009): for odd P the generator
    treated bin (P - 1) / 2 as a Nyquist bin (phase 0, mean square A^2 instead of A^2 / 2)."""
    for p in (1001, 4095, 7):
        amp, ph = gen.multisine_components(p, 1, None, rms=0.25)
        x = gen.multisine(p, p, amp, ph)
        assert abs(math.sqrt(float(np.mean(x * x))) - 0.25) < 1e-12
        k = (p - 1) // 2
        count = (p - 1) // 2
        assert ph[k] == pytest.approx(-math.pi * k * (k - 1) / count)
    amp, ph = gen.multisine_components(1024, 1, None, rms=0.25)       # even P: Nyquist bin real, phase 0
    assert ph[512] == 0.0


def test_bit_identical_repeat_estimate_is_not_time_invariance_evidence():
    x = np.zeros(4096)
    x[0] = 1.0
    e = transfer.estimate_aperiodic(x, x, 48000.0)
    a = linearity.assess(repeat_pair=(e, e))
    assert a.tests["repeat"]["status"] == linearity.UNVERIFIED
    assert a.classification == linearity.INSUFFICIENT_EVIDENCE      # eec62d4: not_evaluated, counted as passed


def test_no_common_band_is_insufficient_not_time_varying():
    x = np.zeros(4096)
    x[0] = 1.0
    e = transfer.estimate_aperiodic(x, x, 48000.0)
    e2 = transfer.estimate_aperiodic(x, x, 48000.0)
    e2.reasons[:] = transfer.NOT_EXCITED                  # no bin valid in the second estimate
    e2.H[:] = np.nan
    a = linearity.assess(repeat_pair=(e, e2))
    assert a.tests["repeat"]["status"] == linearity.INSUFFICIENT
    assert a.classification == linearity.INSUFFICIENT_EVIDENCE      # eec62d4: time_varying


def test_transfer_methods_need_configuration_3_0_0():
    """Revision-2 transfer methods read keys introduced in 3.0.0; under the approved 2.0.0 they stop with
    CONFIG_INVALID instead of running with hidden defaults (2.0.0 results reproduce at eec62d4)."""
    from dsp_lab.errors import MeasurementError
    x = np.zeros(1024)
    x[0] = 1.0
    with config.use(config.load("2.0.0")):
        with pytest.raises(MeasurementError) as exc:
            transfer.estimate_aperiodic(x, x, 48000.0)
    assert exc.value.code == "CONFIG_INVALID" and "tail_window_samples" in exc.value.message
