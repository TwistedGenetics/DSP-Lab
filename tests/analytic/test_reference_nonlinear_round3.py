"""Round-3 tests of ``dsp_lab.reference.nonlinear`` (M2.5 workstream; checkpoint 17).

Shared-record mapping (round-2 decision of the integration authority): ``QuadratureRecord`` maps onto
``dsp_lab.reference.convergence.ConvergenceRecord`` (one shared record per line), and ``nonlinear.ReferenceNotConverged``
is the shared exception. Every expected value comes from a second, independent computation: the per-grid values are
recomputed with the trapezoid rule at each recorded grid, and the record rules are those of ``convergence.record``.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from dsp_lab.reference import convergence as RC
from dsp_lab.reference import nonlinear as nl


# ============================================================================================ shared exception

def test_reference_not_converged_is_the_shared_exception():
    """The local name is the shared class itself: one type, one code, catchable either way."""
    assert nl.ReferenceNotConverged is RC.ReferenceNotConverged
    assert issubclass(nl.ReferenceNotConverged, ArithmeticError)
    assert nl.ReferenceNotConverged.code == RC.REFERENCE_NOT_CONVERGED == "REFERENCE_NOT_CONVERGED"
    assert (nl.EXACT, nl.CERTIFIED_BOUND, nl.CONVERGED) == (RC.EXACT, RC.CERTIFIED, RC.CONVERGED)


def test_non_convergence_raises_the_shared_exception_with_a_failed_shared_record():
    """tanh(8x) with K = 31 starts at 64 points and cannot reach 1e-14 within 256 (round 1, V5: 256 points are
    needed for the error itself): the shared exception carries a shared record of the binding order, not accepted,
    whose last difference exceeds the tolerance."""
    with pytest.raises(RC.ReferenceNotConverged) as exc:
        nl.smooth_saturation_coefficients(lambda x: np.tanh(8.0 * x), 1.0, 31, max_points=256)
    rec = exc.value.record
    assert isinstance(rec, RC.ConvergenceRecord)
    assert not rec.accepted and rec.reasons
    assert rec.exactness == RC.CONVERGED and rec.smoothness_class == "analytic"
    assert rec.parameters == [64.0, 128.0, 256.0]
    assert rec.successive_differences[-1] > 1e-14
    assert exc.value.code == "REFERENCE_NOT_CONVERGED"


def test_non_convergence_before_any_doubling_carries_no_record():
    """Only one grid computed (max_points below the first doubling): no record can be formed (it needs two values)."""
    with pytest.raises(nl.ReferenceNotConverged) as exc:
        nl.smooth_saturation_coefficients(lambda x: np.tanh(8.0 * x), 1.0, 31, max_points=64, initial_points=64)
    assert exc.value.record is None


# ============================================================================================ record mapping

@pytest.mark.parametrize("drive", (0.5, 2.0, 8.0))
def test_quadrature_record_maps_onto_shared_records_per_line(drive):
    """One shared record per order; parameters are the recorded grids; values are b_k at each grid, recomputed here
    independently by the trapezoid rule; per-order successive differences maximise to the sup-norm record; every
    record is accepted as 'converged with record' with the same declared accuracy."""
    K = 9
    b, rec = nl.tanh_saturation_coefficients(drive, 1.0, K)
    shared = rec.to_convergence_records()
    assert len(shared) == K + 1
    g = (lambda x, d=drive: np.tanh(d * x))
    recomputed = [nl.periodic_trapezoid_cosine_coefficients(g, 1.0, L, K) for L in rec.points]
    for k, r in enumerate(shared):
        assert r.parameters == [float(L) for L in rec.points]
        assert r.values == [row[k] for row in recomputed]
        assert r.values[-1] == b[k]
        assert r.smoothness_class == "analytic" and r.parameter == rec.parameter == "quadrature_points"
        assert r.exactness == RC.CONVERGED and r.accepted and not r.reasons
        assert r.declared_accuracy == rec.declared_accuracy
        assert r.quantity.startswith(f"b_{k} ")
        assert "periodic trapezoid" in r.quantity and "strip half-width" in r.quantity
    for i, d in enumerate(rec.successive_differences):
        assert max(r.successive_differences[i] for r in shared) == d
    binding = rec.to_convergence_record()
    assert binding.successive_differences[-1] == rec.successive_differences[-1] and binding.accepted


def test_mapping_of_a_zero_drive_uses_a_true_positive_accuracy():
    """A = 0: every value is exactly 0 and the declared accuracy is 0; the shared record requires accuracy > 0, so
    the mapping declares the smallest positive float, which still bounds the (zero) error."""
    b, rec = nl.tanh_saturation_coefficients(3.0, 0.0, 4)
    assert rec.declared_accuracy == 0.0
    shared = rec.to_convergence_records()
    assert all(r.declared_accuracy == math.ulp(0.0) and r.accepted for r in shared)
    assert all(v == 0.0 for r in shared for v in r.values)


def test_mapping_refuses_records_without_history():
    """A record built by older code (no coefficient history) cannot be mapped; it says so instead of inventing
    values."""
    _, rec = nl.tanh_saturation_coefficients(2.0, 1.0, 5)
    old = nl.QuadratureRecord(rule=rec.rule, smoothness_class=rec.smoothness_class, parameter=rec.parameter,
                              points=rec.points, successive_differences=rec.successive_differences,
                              strip_halfwidth=rec.strip_halfwidth, strip_halfwidth_source=rec.strip_halfwidth_source,
                              tolerance=rec.tolerance, declared_accuracy=rec.declared_accuracy,
                              converged=rec.converged)
    assert old.coefficient_history is None and old.exactness == nl.CONVERGED
    with pytest.raises(ValueError):
        old.to_convergence_records()


def test_mapping_withholds_acceptance_when_the_geometric_condition_fails():
    """The analytic criterion also needs e^{-eta L/2} <= 1/2. A record whose last grid violates it is not accepted
    by the mapping, although its successive differences alone would pass the shared rule."""
    _, rec = nl.tanh_saturation_coefficients(2.0, 1.0, 5)
    eta_bad = 2.0 * math.log(2.0) / rec.points[-1] / 2.0     # e^{-eta L/2} = 2^{-1/2} > 1/2
    bad = nl.QuadratureRecord(**{**rec.__dict__, "strip_halfwidth": eta_bad})
    shared = bad.to_convergence_records()
    assert not any(r.accepted for r in shared)
    assert all("geometric condition" in r.reasons[0] for r in shared)
    assert not bad.to_convergence_record().accepted


def test_mutation_mapping_with_shifted_orders_is_detected(monkeypatch):
    """Mutation: a mapping that takes the values of order k + 1 for order k. The independent recomputation of b_k at
    each grid detects it; the unmutated mapping passes the same check."""
    K = 6
    _, rec = nl.tanh_saturation_coefficients(2.0, 1.0, K)
    g = (lambda x: np.tanh(2.0 * x))
    recomputed = [nl.periodic_trapezoid_cosine_coefficients(g, 1.0, L, K) for L in rec.points]

    def check(records):
        return all(r.values == [row[k] for row in recomputed] for k, r in enumerate(records))

    assert check(rec.to_convergence_records())
    original = RC.record

    def shifted(quantity, cls, parameter, parameters, values, declared, **kw):
        k = int(quantity.split()[0][2:])
        vals = [row[min(k + 1, K)] for row in rec.coefficient_history]
        return original(quantity, cls, parameter, parameters, vals, declared, **kw)

    monkeypatch.setattr(nl._conv, "record", shifted)
    assert not check(rec.to_convergence_records())


def test_mutation_accepting_a_failed_quadrature_is_detected():
    """Mutation guard: a non-converged QuadratureRecord must never map onto an accepted shared record, even when its
    last difference would satisfy the shared rule."""
    _, rec = nl.tanh_saturation_coefficients(2.0, 1.0, 5)
    failed = nl.QuadratureRecord(**{**rec.__dict__, "converged": False})
    assert not any(r.accepted for r in failed.to_convergence_records())
    assert all("did not converge" in r.reasons[0] for r in failed.to_convergence_records())


def test_existing_public_names_still_work():
    """Round-2 public names and fields are unchanged; the new field has a default."""
    b, rec = nl.smooth_saturation_coefficients(lambda x: np.arctan(2.0 * x), 1.0, 7,
                                               strip_halfwidth_rad=math.asinh(0.5), strip_halfwidth_source="test")
    for field in ("rule", "smoothness_class", "parameter", "points", "successive_differences", "strip_halfwidth",
                  "strip_halfwidth_source", "tolerance", "declared_accuracy", "converged", "exactness"):
        assert hasattr(rec, field)
    assert rec.converged and rec.exactness == nl.CONVERGED and len(b) == 8
    assert len(rec.coefficient_history) == len(rec.points)
