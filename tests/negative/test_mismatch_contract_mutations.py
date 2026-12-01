"""Contract-level exposure of ignore_amplitude, ignore_delay and ignore_M (review document 13, section 4; LIM-85).

The expected values come from scripts/m2_2/mutation_contract.py, which derives them independently of the analyser:
the kernel K = M W from the stimulus spectrum and validity mask, the derivative basis by direct cosine summation
(checked against finite differences), the local mismatch from the fixture's true response, and the Taylor moments of
the true arrivals. The classification-level fixtures that did not expose these mutations
(tests/negative/test_kernel_model_mutation_fixtures.py, results/m2.2/cycle3/mutation_fixtures.json) are unchanged.
"""
from __future__ import annotations

import functools
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("mutation_contract", ROOT / "scripts" / "m2_2" / "mutation_contract.py")
MC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MC)

MASKS = tuple(MC._mask_definitions(np.zeros(1), np.ones(1, dtype=bool), 1.0))
EXTENSIVE = tuple(m for m in MASKS if m not in MC.NEGATIVE_CONTROLS)


@functools.lru_cache(maxsize=None)
def _amp_delay(name: str) -> dict:
    with config.use(config.load(MC.CFG)):
        return MC.amp_delay_case(name)


@functools.lru_cache(maxsize=None)
def _kernel_case(mask: str, beta: float) -> dict:
    with config.use(config.load(MC.CFG)):
        return MC.kernel_contract_case(lambda s: MC.P.delay(s, MC.MAIN_D), [(1.0, MC.MAIN_D)], mask, beta, 1e-9)


@functools.lru_cache(maxsize=None)
def _e2e(mask: str, beta: float) -> dict:
    with config.use(config.load(MC.CFG)):
        return MC.end_to_end_case(mask, beta)


# ----------------------------------------------------------------------------- basis (sections 4.1, 4.2)

def test_derivative_basis_matches_direct_summation_and_finite_differences():
    """LAB-SP-MC-001: D_k (k = 0..3) of the analyser equals the direct cosine summation at positive and negative
    fractional delays; k = 1..3 agree in sign and scale with central finite differences of kappa_d; the shift
    envelopes Env_k follow their documented definition."""
    with config.use(config.load(MC.CFG)):
        b = MC.basis_case()
    for r in b["rows"]:
        assert r["production_vs_direct_rel"] < 1e-12, r
        assert r["envelope_rel"] < 1e-12, r
        if r["order"] > 0:
            assert r["finite_difference_rel"] < 1e-3, r
            assert r["sign_agrees"], r


# ----------------------------------------------------------------------------- coefficients, uncertainty

@pytest.mark.parametrize("name", list(MC.AMP_DELAY_FIXTURES))
def test_mismatch_record_matches_independent_derivation(name):
    """LAB-SP-MC-002: coefficients c_0..c_3 of the composite arrival agree with the least-squares projection of the
    independently rebuilt local mismatch (within 4 standard errors) and with the Taylor moments of the true arrivals
    (within 5 %); the delay coefficient has the sign of the side of the weaker arrival; standard errors, detection,
    expansion validity and upper bounds follow the documented definitions."""
    r = _amp_delay(name)
    assert max(abs(x) for x in r["coefficient_deviation_in_se"]) <= MC.COEF_TOL_SE, r["coefficient_deviation_in_se"]
    assert max(abs(x) for x in r["taylor_relative_deviation"]) <= MC.TAYLOR_REL_TOL, r["taylor_relative_deviation"]
    assert r["standard_error_max_relative_deviation"] < 1e-9
    rep, exp = r["reported"], r["expected"]
    assert rep["detected"] == exp["detected"] == [True, True, True, True]
    assert rep["derivative_model_valid"] is exp["derivative_model_valid"] is True
    side = np.sign(r["spec"]["taps"][1][0] - r["spec"]["taps"][0][0])
    assert np.sign(rep["coefficients"][1]) == np.sign(exp["coefficients"][1]) == side
    assert rep["coefficients"][0] > 0.0          # the modelled amplitude is below the sum of the true arrivals
    z = r["z"]
    for c, se, u in zip(rep["coefficients"], rep["standard_errors"], rep["upper_bounds"]):
        assert u == pytest.approx(abs(c) + z * se, rel=1e-12)


@pytest.mark.parametrize("name", list(MC.AMP_DELAY_FIXTURES))
def test_correct_threshold_satisfies_documented_bound(name):
    """LAB-SP-MC-003: theta(t) >= sum_k u_k Env_k(t - d) outside the arrival's main lobe (within the statistical
    tolerance of the coefficients) for the correct analyser."""
    r = _amp_delay(name)
    assert r["correct_satisfies"], r["variants"]["correct"]
    assert r["variants"]["correct"]["samples_below_bound_beyond_tolerance"] == 0


# ----------------------------------------------------------------------------- the two mutants

@pytest.mark.parametrize("name", MC.EXPOSING_AMP_DELAY)
@pytest.mark.parametrize("mutation", ["ignore_amplitude", "ignore_delay"])
def test_mutant_violates_documented_bound_materially(name, mutation):
    """LAB-SP-MC-004: with the same arrival model, the mutant's threshold lies below the documented bound by at least
    ten noise-detection thresholds and by at least 1 % of the bound next to the arrival, and its reported upper bound
    of the dropped coefficient is zero although the coefficient is detected (contract violation). The classification
    of this fixture is not changed (recorded: contract-level exposure only)."""
    r = _amp_delay(name)
    v = r["variants"][mutation]
    k = MC.MUTATION_INDEX[mutation]
    assert v["same_model"]
    assert v["exposed_at_contract_level"], v
    assert v["max_excess_over_tolerance_in_z_sigma"] >= MC.MATERIAL_Z
    assert v["max_relative_shortfall"] >= MC.MATERIAL_REL
    assert v["reported_detected"][k] is True and v["reported_upper_bounds"][k] == 0.0
    assert r["variants"]["correct"]["reported_upper_bounds"][k] > 0.0


# ----------------------------------------------------------------------------- kernel contract (section 4.3)

@pytest.mark.parametrize("beta", MC.E2E_BETAS)
@pytest.mark.parametrize("mask", MASKS)
def test_kernel_contract_identities(mask, beta):
    """LAB-SP-MC-005: for every mask (all active, default, contiguous hole, discontinuous, deep notch, asymmetric
    bands, random) and regularisation, the analyser's kernel is K = M W, its masked-bin count, time representation and
    peak normalisation are those of K, and the validated reconstruction of a pure delay is irfft(K e^{-jwD}) with no
    content in the masked bins."""
    r = _kernel_case(mask, beta)
    assert r["kernel_max_abs_error"] <= 1e-15
    assert r["masked_bins_reported"] == r["masked_bins"]
    assert r["kernel_time_max_abs_error"] <= 1e-15
    assert r["peak_reported"] == pytest.approx(r["peak_expected"], rel=1e-12)
    assert r["validated_rel_error"] < 1e-6
    assert r["validated_masked_content_rel"] < 1e-12


@pytest.mark.parametrize("beta", MC.E2E_BETAS)
@pytest.mark.parametrize("mask", EXTENSIVE)
def test_ignore_M_violates_kernel_contract(mask, beta):
    """LAB-SP-MC-006: the ignore_M kernel is non-zero on masked bins and its model of the validated reconstruction is
    wrong by at least 1 % (relative L2) for every extensive mask."""
    r = _kernel_case(mask, beta)
    assert r["mutant_kernel_on_masked_bins_max"] > 0.3
    assert r["mutant_model_rel_error"] >= MC.MODEL_ERROR_MATERIAL


@pytest.mark.parametrize("beta", MC.E2E_BETAS)
@pytest.mark.parametrize("mask", MC.NEGATIVE_CONTROLS)
def test_ignore_M_not_observable_without_masked_excited_bins(mask, beta):
    """LAB-SP-MC-007 (negative control): with no masked bin, or only bins the stimulus does not excite, the mutant's
    model error is below 0.1 %: the mutation needs masked, excited bins to be observable."""
    r = _kernel_case(mask, beta)
    assert r["mutant_model_rel_error"] < 1e-3


@pytest.mark.parametrize("beta", MC.E2E_BETAS)
@pytest.mark.parametrize("mask", MC.E2E_MASKS)
def test_ignore_M_end_to_end(mask, beta):
    """LAB-SP-MC-008: main path plus an echo (gain 0.3, 250 samples later), sigma 1e-5, extensive mask: the correct
    analyser reports exactly one trusted secondary arrival at the echo; the ignore_M mutant does not (classification
    level)."""
    r = _e2e(mask, beta)
    assert r["correct_meets"], r["correct_arrivals"]
    assert not r["mutant_meets"], r["mutant_arrivals"]
