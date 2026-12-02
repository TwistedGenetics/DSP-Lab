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


# ================================================================================================= ADAA1

from fractions import Fraction as F  # noqa: E402

ADAA_POLYS = {
    "linear": [0, 1],
    "cubic": [0, 1, 0, F(-1, 5)],
    "asymmetric quintic": [F(1, 100), 1, F(1, 20), F(-1, 10), F(1, 50), F(1, 100)],
}


def _direct_lines(y: list[float], c: int, n_lines: int) -> list[complex]:
    """Cosine-phase lines of a coherent record (bin m c for line m) by direct summation with exact argument
    reduction (C1, C4): c_0 = X[0]/N, c_m = 2 X[m c]/N."""
    N = len(y)
    yy = np.asarray(y, dtype=np.float64)
    n = np.arange(N, dtype=np.int64)
    out = []
    for m in range(n_lines):
        arg = 2 * math.pi * ((m * c * n) % N).astype(np.float64) / N
        X = complex(math.fsum((yy * np.cos(arg)).tolist()), -math.fsum((yy * np.sin(arg)).tolist()))
        out.append(X / N if m == 0 else 2 * X / N)
    return out


def _adaa1_exact_division(coeffs, x: list[float]) -> list[float]:
    """The ADAA1 processor in its DIVISION form, (F(x[n]) - F(x[n-1]))/(x[n] - x[n-1]) on the periodic record, in
    exact rational arithmetic on the float samples (no cancellation, no fallback needed: consecutive samples of these
    records are never equal). A second computation, distinct from the kernel expansion."""
    fr = [F(v) for v in x]
    cs = [F(a) for a in coeffs]

    def Fanti(v):
        return sum(a * v ** (n + 1) / (n + 1) for n, a in enumerate(cs))

    out = []
    for i in range(len(fr)):
        a, b = fr[i], fr[i - 1]                     # periodic: x[-1] is the last sample (steady state)
        assert a != b
        out.append(float((Fanti(a) - Fanti(b)) / (a - b)))
    return out


@pytest.mark.parametrize("nu", (F(0), F(1, 1000), F(61, 500), F(1, 4), F(183, 500), F(1, 2), 0.3, -0.25))
def test_adaa1_linear_response_closed_form(nu):
    """H = (1 + e^{-j 2 pi nu})/2 = e^{-j pi nu} cos(pi nu): checked against the second form, magnitude and phase."""
    H = nl.adaa1_linear_response(nu)
    v = float(nu)
    assert abs(H - (1 + complex(math.cos(2 * math.pi * v), -math.sin(2 * math.pi * v))) / 2) < 1e-15
    assert abs(abs(H) - abs(math.cos(math.pi * v))) < 1e-15
    if math.cos(math.pi * v) > 1e-12:
        assert abs(math.atan2(H.imag, H.real) + math.pi * v) < 1e-14


def test_adaa1_linear_response_droop_values_round1():
    """Round 1 (V8) droop: -0.001, -0.656, -3.014 and -7.793 dB at the coherent frequencies of that check,
    f/fs = 37, 1001, 2049 and 3001 cycles per 8192 samples (the plan rounds them to 0.0045, 0.122, 0.250, 0.366;
    the first version of this test used the rounded values and failed at 0.122 by 1.8e-3 dB)."""
    for nu, db in ((F(37, 8192), -0.001), (F(1001, 8192), -0.656), (F(2049, 8192), -3.014), (F(3001, 8192), -7.793)):
        assert 20 * math.log10(abs(nl.adaa1_linear_response(nu))) == pytest.approx(db, abs=5e-4)


@pytest.mark.parametrize("name", sorted(ADAA_POLYS))
def test_adaa1_kernel_equals_exact_divided_difference(name):
    """Exact rational equality with (F(a) - F(b))/(a - b) at distinct rational points; symmetry; limit a = b is f(a)."""
    coeffs = [F(c) for c in ADAA_POLYS[name]]
    K = nl.adaa1_polynomial_kernel(coeffs)
    assert all(K[(p, q)] == K[(q, p)] for (p, q) in K)

    def Fanti(v):
        return sum(a * v ** (n + 1) / (n + 1) for n, a in enumerate(coeffs))

    pts = [F(3, 7), F(-2, 5), F(9, 10), F(-1, 3), F(1, 9)]
    for a in pts:
        for b in pts:
            kern = sum(c * a ** p * b ** q for (p, q), c in K.items())
            if a != b:
                assert kern == (Fanti(a) - Fanti(b)) / (a - b)
            else:
                assert kern == sum(c * a ** n for n, c in enumerate(coeffs))


@pytest.mark.parametrize("name", sorted(ADAA_POLYS))
@pytest.mark.parametrize("c", (3, 11, 25))
@pytest.mark.parametrize("phase", (0.0, 1.3))
def test_adaa1_lines_against_exact_division_form_and_direct_dft(name, c, phase):
    """Second computation: the ADAA1 division form in exact rationals on a coherent record (N = 256, bin c, no fold
    for degree <= 5 since 5 c < 128), then a direct DFT. Per line (P13): |delta c| <= 1e-12 |c| + 1e-14."""
    N, A = 256, 0.8
    coeffs = ADAA_POLYS[name]
    x = [A * math.cos(2 * math.pi * ((c * n) % N) / N + phase) for n in range(N)]
    y = _adaa1_exact_division(coeffs, x)
    got = nl.adaa1_polynomial_lines(coeffs, A, F(c, N), phase)
    ref = _direct_lines(y, c, len(got))
    for m, (g, r) in enumerate(zip(got, ref)):
        assert abs(g - r) <= 1e-12 * abs(r) + 1e-14, (name, c, phase, m, g, r)


@pytest.mark.parametrize("name", sorted(ADAA_POLYS))
def test_adaa1_lines_at_zero_frequency_are_the_static_lines(name):
    """At nu = 0, x[n-1] = x[n] and the kernel is f itself: the lines equal the Chebyshev coefficients of f."""
    coeffs = ADAA_POLYS[name]
    got = nl.adaa1_polynomial_lines(coeffs, F(3, 5), 0)
    ref = nl.chebyshev_cosine_coefficients(coeffs, F(3, 5))
    assert all(abs(g - float(r)) <= 1e-15 for g, r in zip(got, ref))


@pytest.mark.parametrize("nu", (F(1, 100), F(61, 500), F(3, 10)))
def test_adaa1_relative_phases_are_zero_or_pi_and_linear_case_matches(nu):
    """psi_m in {0, pi} for every line (the kernel is symmetric; V8); f = x gives c_1 = A H(nu)."""
    for name, coeffs in ADAA_POLYS.items():
        lines = nl.adaa1_polynomial_lines(coeffs, 0.7, nu, 0.4)
        a1 = math.atan2(lines[1].imag, lines[1].real)
        for m, cm in enumerate(lines[2:], start=2):
            if abs(cm) > 1e-12:
                psi = math.remainder(math.atan2(cm.imag, cm.real) - m * a1, 2 * math.pi)
                assert min(abs(psi), abs(abs(psi) - math.pi)) < 1e-12, (name, m, psi)
    lin = nl.adaa1_polynomial_lines([0, 1], 0.7, nu, 0.0)
    assert abs(lin[1] - 0.7 * nl.adaa1_linear_response(nu)) < 1e-15 and lin[0] == 0


def test_adaa1_boundaries():
    """Constant f gives DC only; A = 0 gives f(0) at DC; float nu is accepted exactly; bool is rejected."""
    assert nl.adaa1_polynomial_lines([F(1, 4)], 0.9, F(1, 8)) == [complex(0.25, 0.0)]
    z = nl.adaa1_polynomial_lines(ADAA_POLYS["asymmetric quintic"], 0, F(1, 8))
    assert z[0] == complex(0.01, 0.0) and all(v == 0 for v in z[1:])
    assert nl.adaa1_linear_response(0) == 1 and abs(nl.adaa1_linear_response(F(1, 2))) < 1e-16
    with pytest.raises(TypeError):
        nl.adaa1_linear_response(True)


def test_mutation_adaa1_missing_antiderivative_factor_is_detected(monkeypatch):
    """Mutation: the kernel without the 1/(n + 1) of the antiderivative. The exact division form exposes it; the
    unmutated kernel passes the same check."""
    coeffs = ADAA_POLYS["cubic"]
    N, A, c = 256, 0.8, 11
    x = [A * math.cos(2 * math.pi * ((c * n) % N) / N) for n in range(N)]
    ref = _direct_lines(_adaa1_exact_division(coeffs, x), c, 4)

    def ok():
        got = nl.adaa1_polynomial_lines(coeffs, A, F(c, N))
        return all(abs(g - r) <= 1e-12 * abs(r) + 1e-14 for g, r in zip(got, ref))

    assert ok()
    original = nl.adaa1_polynomial_kernel

    def mutated(poly):
        return {pq: v * (pq[0] + pq[1] + 1) for pq, v in original(poly).items()}

    monkeypatch.setattr(nl, "adaa1_polynomial_kernel", mutated)
    assert not ok()


def test_mutation_adaa1_delay_sign_is_detected(monkeypatch):
    """Mutation: the previous sample taken as x[n+1] (e^{+j omega/2} rotation). The direct DFT of the exact division
    form exposes the conjugated phase; the unmutated reference passes."""
    coeffs = ADAA_POLYS["cubic"]
    N, A, c = 256, 0.8, 11
    x = [A * math.cos(2 * math.pi * ((c * n) % N) / N) for n in range(N)]
    ref = _direct_lines(_adaa1_exact_division(coeffs, x), c, 4)
    original = nl.adaa1_polynomial_lines

    def mutated(poly, amplitude, nu, phase_rad=0.0):
        return [v.conjugate() for v in original(poly, amplitude, nu, phase_rad)]

    monkeypatch.setattr(nl, "adaa1_polynomial_lines", mutated)
    got = nl.adaa1_polynomial_lines(coeffs, A, F(c, N))
    assert any(abs(g - r) > 1e-6 for g, r in zip(got, ref))
