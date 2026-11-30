"""LAB-M1-003: harmonic model observation count, effective observations, rank and conditioning."""

from __future__ import annotations

import math

import pytest

from dsp_lab import errors
from dsp_lab.analysis import distortion, frequency, fundamental
from dsp_lab.errors import MeasurementError
from dsp_lab.signals import generators as gen

FS = 48000.0


def _code(fn):
    with pytest.raises(MeasurementError) as ei:
        fn()
    return ei.value.code


@pytest.mark.parametrize("n,k", [(20, 15), (30, 15), (2, 1)])
def test_underdetermined(n, k):
    assert _code(lambda: frequency.fit_at_frequency(gen.sine(FS, n, 1000.0), FS, 1000.0, k)) == errors.UNDERDETERMINED


def test_effective_observation_boundary_unweighted():
    p = 2 * 10 + 1
    x = gen.sine(FS, 2 * p, 2000.0)
    fit, _, _ = frequency.fit_at_frequency(x, FS, 2000.0, 10, full_check=False)  # N = 2p: allowed
    assert fit.diagnostics.effective_observations == 2 * p
    assert _code(lambda: frequency.fit_at_frequency(x[:-1], FS, 2000.0, 10)) == errors.INSUFFICIENT_OBSERVATIONS


def test_hann_effective_observations_are_two_thirds_of_n():
    n = 3000
    assert frequency.effective_observations(n, frequency.fit_weights("hann", n)) == pytest.approx(2 * n / 3, rel=1e-12)


def test_short_capture_large_model_rejected():
    x = gen.sine(FS, 128, 375.0)
    assert _code(lambda: frequency.fit_at_frequency(x, FS, 375.0, 40, frequency.fit_weights("hann", 128))) == \
        errors.INSUFFICIENT_OBSERVATIONS


def test_rank_deficient_zero_frequency():
    assert _code(lambda: frequency.fit_at_frequency(gen.sine(FS, 4096, 1000.0), FS, 0.0, 1)) == errors.RANK_DEFICIENT


@pytest.mark.parametrize("weights", [None, "hann"])
def test_nyquist_harmonic_ill_conditioned(weights):
    w = None if weights is None else frequency.fit_weights("hann", 4096)
    assert _code(lambda: frequency.fit_at_frequency(gen.sine(FS, 4096, 8000.0), FS, 8000.0, 3, w)) == \
        errors.ILL_CONDITIONED


@pytest.mark.parametrize("f0", [0.001, 0.01])
def test_fraction_of_a_cycle_ill_conditioned(f0):
    assert _code(lambda: frequency.fit_at_frequency(gen.sine(FS, 4096, 1000.0), FS, f0, 1)) == errors.ILL_CONDITIONED


def test_near_nyquist_harmonic_is_reported_not_hidden():
    # 7th harmonic 2e-9 (relative) below Nyquist: conditioned enough to fit, and the
    # condition number is reported rather than normalised away.
    f0 = FS / 2 / 7 * (1 - 2e-9)
    d = distortion.measure_distortion(gen.harmonic_series(FS, 65536, f0, [1.0, 0.01]), FS, band=(20.0, FS / 2))
    assert 1e3 < d.fit_diagnostics["condition_number"] < 1e6
    assert d.thd_ratio == pytest.approx(0.01, rel=1e-6)


def test_diagnostics_reported_by_every_analyzer():
    x = gen.harmonic_series(FS, 65536, 440.0, [1.0, 0.1, 0.05])
    for diag in (frequency.estimate_frequency(x, FS).fit_diagnostics,
                 fundamental.infer_fundamental(x, FS).fit_diagnostics,
                 distortion.measure_distortion(x, FS).fit_diagnostics):
        assert diag["rank"] == diag["parameters"]
        assert diag["effective_observations"] >= 2 * diag["parameters"]
        assert 1.0 <= diag["condition_number"] < 1.01


def test_condition_number_of_orthogonal_design_is_one():
    A = frequency.harmonic_design_matrix(4800, 1000.0, FS, 5)  # coherent: exactly orthogonal columns
    assert frequency.condition_number(A, None) == pytest.approx(1.0, abs=1e-9)
    assert math.isinf(frequency.condition_number(frequency.harmonic_design_matrix(64, 0.0, FS, 1)[:, :2] * [1, 0], None))
