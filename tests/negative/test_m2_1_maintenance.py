"""M2.1 maintenance (review document 11, section 4): V-1 cause of too few usable bins, V-2 comparator method metadata.

V-1 changes diagnostics only (transfer.h-estimate revision 5): every valid-bin decision and every measured value is
that of revision 4; only the error raised when fewer than min_valid_bins usable bins remain names its cause."""

from __future__ import annotations

import numpy as np
import pytest

from dsp_lab import errors
from dsp_lab.analysis import transfer as T
from dsp_lab.errors import MeasurementError
from dsp_lab.signals import generators as gen

FS = 48000.0
PER = 2048


def _xp(per: int = PER) -> np.ndarray:
    amp, ph = gen.multisine_components(per, 1, per // 2, rms=0.25, include_dc=True)
    return gen.multisine(per, per, amp, ph)


def _reasons(**counts) -> np.ndarray:
    codes = {"valid": T.VALID, "not_excited": T.NOT_EXCITED, "low_snr": T.LOW_SNR, "low_coherence": T.LOW_COHERENCE,
             "non_stationary": T.NON_STATIONARY, "response_null": T.RESPONSE_NULL}
    return np.concatenate([np.full(n, codes[k], dtype=np.uint8) for k, n in counts.items()])


def _raise(reasons: np.ndarray, minimum: int = 16) -> MeasurementError:
    with pytest.raises(MeasurementError) as e:
        T._require_valid_bins(reasons, minimum)
    return e.value


# ------------------------------------------------------------------ V-1: unit level (precedence)

def test_enough_usable_bins_raise_nothing_and_response_nulls_are_usable():
    T._require_valid_bins(_reasons(valid=10, response_null=6, non_stationary=500), 16)


@pytest.mark.parametrize("counts,code,primary", [
    (dict(not_excited=1000, valid=3), errors.INSUFFICIENT_EXCITATION, "not_excited"),
    (dict(valid=3, non_stationary=1022), errors.NON_STATIONARY, "non_stationary"),
    (dict(valid=3, low_snr=1022), errors.LOW_SNR, "low_snr"),
    (dict(valid=3, low_coherence=1022), errors.LOW_COHERENCE, "low_coherence"),
    (dict(non_stationary=300, low_snr=500, valid=2), errors.LOW_SNR, "low_snr"),               # largest count wins
    (dict(non_stationary=400, low_snr=400, low_coherence=400), errors.NON_STATIONARY, "non_stationary"),  # tie
    (dict(low_snr=400, low_coherence=400), errors.LOW_COHERENCE, "low_coherence"),           # tie order
    (dict(not_excited=1015, non_stationary=10), errors.INSUFFICIENT_EXCITATION, "not_excited"),  # < min excited
])
def test_primary_reason_follows_the_documented_precedence(counts, code, primary):
    e = _raise(_reasons(**counts))
    assert e.code == code and e.details["primary_reason"] == primary
    rc = e.details["reason_counts"]
    assert sum(rc.values()) == sum(counts.values())
    assert all(rc[k] == v for k, v in counts.items())
    assert e.details["excited_bins"] == sum(counts.values()) - counts.get("not_excited", 0)
    assert e.details["precedence"] == T.DIAGNOSTIC_PRECEDENCE


# ------------------------------------------------------------------ V-1: full measurement path

def test_non_strict_time_variance_is_non_stationary_not_insufficient_excitation():
    xp = _xp()
    for gains in ([1, 1, -1, 1, -1], [1, 1, 0.9, 1.1, 1.0], [1, 1, 0, 1, 0]):
        with pytest.raises(MeasurementError) as e:
            T.estimate_periodic(xp, np.tile(xp, 5) * np.repeat(gains, PER), FS, strict=False)
        assert e.value.code == errors.NON_STATIONARY, gains
        assert e.value.details["reason_counts"]["non_stationary"] == e.value.details["excited_bins"]


def test_strict_path_is_unchanged():
    xp = _xp()
    with pytest.raises(MeasurementError) as e:
        T.estimate_periodic(xp, np.tile(xp, 5) * np.repeat([1, 1, -1, 1, -1], PER), FS)
    assert e.value.code == errors.NON_STATIONARY and "cancel" in e.value.message


def test_low_snr_and_low_coherence_are_named():
    xp = _xp()
    rng = np.random.default_rng(3)
    with pytest.raises(MeasurementError) as e:
        T.estimate_periodic(xp, np.tile(xp, 5) * 1e-4, FS, noise=rng.standard_normal(5 * PER))
    assert e.value.code == errors.LOW_SNR
    with pytest.raises(MeasurementError) as e:
        T.estimate_cross_spectral(rng.standard_normal(1 << 15), rng.standard_normal(1 << 15), FS)
    assert e.value.code == errors.LOW_COHERENCE
    burst = np.zeros(1 << 15)
    burst[:8192] = rng.standard_normal(8192)
    with pytest.raises(MeasurementError) as e:
        T.estimate_aperiodic(burst, 1e-6 * burst, FS, noise=rng.standard_normal(burst.size))
    assert e.value.code == errors.LOW_SNR and e.value.details["primary_reason"] == "low_snr"


def test_mixed_gap_and_time_variance_and_genuine_insufficient_excitation():
    amp, ph = gen.multisine_components(PER, 1, PER // 2, rms=0.25, include_dc=True)
    amp = np.array(amp)
    amp[300:600] = 0.0
    xg = gen.multisine(PER, PER, tuple(amp), ph)
    with pytest.raises(MeasurementError) as e:
        T.estimate_periodic(xg, np.tile(xg, 5) * np.repeat([1, 1, -1, 1, -1], PER), FS, strict=False)
    assert e.value.code == errors.NON_STATIONARY
    assert e.value.details["reason_counts"]["not_excited"] >= 299
    at, pt = gen.multisine_components(PER, 100, 100, rms=0.25, include_dc=False)
    xt = gen.multisine(PER, PER, at, pt)
    with pytest.raises(MeasurementError) as e:
        T.estimate_periodic(xt, np.tile(xt, 5), FS)
    assert e.value.code == errors.INSUFFICIENT_EXCITATION


def test_valid_estimates_and_silent_captures_are_unaffected():
    xp = _xp()
    est = T.estimate_periodic(xp, np.tile(xp, 5), FS)
    assert np.all(est.reasons == T.VALID) and np.allclose(est.H, 1.0, atol=1e-12)
    silent = T.estimate_periodic(xp, np.zeros(5 * PER), FS)
    assert silent.diagnostics["stationarity"]["global_state"] == "silent"
    assert T.METHOD_REVISION == 5


def test_mutation_revision_4_diagnostic_is_caught(monkeypatch):
    """The revision-4 rule (every shortfall is INSUFFICIENT_EXCITATION) must fail the V-1 tests."""
    def rev4(reasons, min_bins):
        n = int(np.count_nonzero((reasons == T.VALID) | (reasons == T.RESPONSE_NULL)))
        if n < min_bins:
            raise MeasurementError(errors.INSUFFICIENT_EXCITATION, f"only {n} valid frequency bins")
    monkeypatch.setattr(T, "_require_valid_bins", rev4)
    with pytest.raises(AssertionError):
        test_non_strict_time_variance_is_non_stationary_not_insufficient_excitation()
    with pytest.raises(AssertionError):
        test_low_snr_and_low_coherence_are_named()
