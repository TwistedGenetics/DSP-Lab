"""Round-3 tests of ``dsp_lab.reference.kernels``: usable ranges, guards, exact fallbacks, a-priori error bounds and
the shared-record adapter (checkpoint 17 section 5; study: scripts/research/m2_4/round3_conditioning.py).

* Each a-priori bound is checked against high-precision values (60-digit Decimal with exact phase reduction, exact
  rational taps of the float inputs) at points chosen to be ill-conditioned.
* Each guard is checked on both sides: it raises ``convergence.ReferenceNotConverged`` (code
  REFERENCE_NOT_CONVERGED, record exactness "certified bound", accepted False) where the bound exceeds
  GUARD_RELATIVE_ACCURACY, and not inside the usable range; each fallback returns the exact value correctly rounded.
* Mutation tests show that each guard or exact path is load-bearing: without it the reference returns a value whose
  error, or whose uncertified bound, exceeds the declared accuracy.

No random numbers (deterministic Weyl sequences). Tolerances are the a-priori bounds themselves (declared in the
module) or exact equality.
Run: ``OMP_NUM_THREADS=1 PYTHONPATH=src python -m pytest -q tests/analytic/test_reference_kernels_conditioning.py``.
"""

from __future__ import annotations

import math
from decimal import Decimal, localcontext
from fractions import Fraction as F

import numpy as np
import pytest
import scipy.signal as ss

from dsp_lab.reference import convergence as CV
from dsp_lab.reference import kernels as K

U = 2.0 ** -53
GUARD = K.GUARD_RELATIVE_ACCURACY
_PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620899862803482534211706"
              "798214808651328230664709384460955058223172535940812848111745028410270193852110555964462294895493038196")


# ===================================================================================== high-precision helpers

def _dec(x) -> Decimal:
    x = F(x)
    return Decimal(x.numerator) / Decimal(x.denominator)


def _cs(t: F) -> tuple[Decimal, Decimal]:
    """cos and sin of 2 pi t, t rational reduced exactly, 70 digits."""
    t = F(t) - math.floor(F(t) + F(1, 2))
    with localcontext() as ctx:
        ctx.prec = 70
        x = 2 * _PI * _dec(t)
        c, s, tc, ts, k = Decimal(1), x, Decimal(1), x, 1
        while abs(tc) + abs(ts) > Decimal(10) ** -68:
            tc = -tc * x * x / ((2 * k - 1) * (2 * k))
            ts = -ts * x * x / ((2 * k) * (2 * k + 1))
            c += tc
            s += ts
            k += 1
    return c, s


def hp_fir(taps, nu: F, j0: int = 0) -> complex:
    with localcontext() as ctx:
        ctx.prec = 60
        re = im = Decimal(0)
        cache: dict[F, tuple[Decimal, Decimal]] = {}
        for k, h in enumerate(taps):
            t = ((j0 + k) * F(nu)) % 1
            if t not in cache:
                cache[t] = _cs(t)
            c, s = cache[t]
            re += _dec(h) * c
            im -= _dec(h) * s
    return complex(float(re), float(im))


def hp_thiran_group_delay(N: int, D: float, nu: F) -> float:
    a = K.thiran_coefficients_exact(N, F(D))
    with localcontext() as ctx:
        ctx.prec = 60
        Ar = Ai = Br = Bi = Decimal(0)
        for k, ak in enumerate(a):
            c, s = _cs(k * F(nu))
            A = _dec(ak)
            Ar, Ai, Br, Bi = Ar + A * c, Ai - A * s, Br + k * A * c, Bi - k * A * s
        return float(N - 2 * (Br * Ar + Bi * Ai) / (Ar * Ar + Ai * Ai))


def hp_keys(nu: F, a: F) -> float:
    def sinpi(x: F) -> Decimal:
        return _cs(F(x) / 2)[1]
    with localcontext() as ctx:
        ctx.prec = 60
        x = _PI * _dec(nu)
        s1, s2, s4 = sinpi(nu) / x, sinpi(2 * nu) / (2 * x), sinpi(4 * nu) / (4 * x)
        return float(3 / (x * x) * (s1 * s1 - s2) + 2 * _dec(a) / (x * x) * (3 * s2 * s2 - 2 * s2 - s4))


def assert_rnc(fn, *args, **kw) -> CV.ReferenceNotConverged:
    with pytest.raises(CV.ReferenceNotConverged) as info:
        fn(*args, **kw)
    exc = info.value
    assert exc.code == "REFERENCE_NOT_CONVERGED"
    rec = exc.record
    assert isinstance(rec, CV.ConvergenceRecord)
    assert rec.exactness == CV.CERTIFIED and rec.accepted is False
    assert rec.a_priori_bound > rec.declared_accuracy or not math.isfinite(rec.a_priori_bound)
    assert "binary64" in rec.bound_kind
    return exc


# ===================================================================================== Lagrange

@pytest.mark.parametrize("N", (19, 20, 23, 26))
def test_lagrange_taps_exact_fallback_above_18(N):
    """Round 2 raised ValueError for N > 18; round 3 falls back to exact rationals, correctly rounded."""
    for D in (0.37, N / 2 + 0.13, float(N), -2.25, N + 3.5):
        got = K.lagrange_fd_coefficients(N, D)
        assert got.tolist() == [float(c) for c in K.lagrange_fd_coefficients_exact(N, F(D))]


def test_lagrange_taps_overflow_raises():
    assert_rnc(K.lagrange_fd_coefficients, 4, 1e300)
    assert_rnc(K.lagrange_fd_coefficients, 20, 1e300)


@pytest.mark.parametrize("N,D", [(3, 0.37), (3, 6.5), (12, 0.37), (12, 6.13), (21, 0.37), (21, 20.71)])
def test_lagrange_response_within_a_priori_bound(N, D):
    taps = K.lagrange_fd_coefficients_exact(N, F(D))
    bound = K.lagrange_fd_response_error_bound(N, D)
    for nu in (F(1, 20), F(1, 3), F(1, 2)):
        assert abs(complex(K.lagrange_fd_response(N, D, nu)) - hp_fir(taps, nu)) <= bound


def test_lagrange_response_usable_range_and_guard():
    """Usable on [0, N] up to N = 21 (round-3 study CN-LG); raises beyond and for extrapolation far outside [0, N]."""
    for N in (18, 21):
        for D in (0.37, N - 0.37, N / 2):
            K.lagrange_fd_response(N, D, [0.1, 0.4])
    exc = assert_rnc(K.lagrange_fd_response, 22, 0.37, [0.1])
    assert "Lebesgue" in str(exc)
    assert_rnc(K.lagrange_fd_response, 18, 20.5, [0.1])
    assert_rnc(K.lagrange_fd_response, 4, 40.0, [0.1])


def test_mutation_lagrange_guard_is_load_bearing(monkeypatch):
    """Without the guard, N = 24 at D = 23.71 returns a response whose error bound is 5e-10 > 1e-10: uncertified."""
    monkeypatch.setattr(K, "GUARD_RELATIVE_ACCURACY", math.inf)
    K.lagrange_fd_response(24, 23.71, [0.1])                      # no exception without the guard ...
    assert K.lagrange_fd_response_error_bound(24, 23.71) > GUARD   # ... although the bound exceeds the accuracy


# ===================================================================================== FIR (windowed sinc)

def kaiser_sinc(L: int, n: int, beta: float, cutoff: float) -> tuple[np.ndarray, int]:
    c = (n - 1) // 2
    j = np.arange(-c, c + 1)
    return L * 2 * cutoff * np.sinc(2 * cutoff * j) * np.kaiser(n, beta), -c


def test_fir_error_bound_formula_and_validity():
    h, j0 = kaiser_sinc(160, 2561, 8.6, 0.45 / 160)
    b = K.fir_response_error_bound(h)
    assert b == K._gamma(h.size + 8) * math.fsum(np.abs(h)) * (1 + 4 * U)
    for nu in (F(0), F(5, 4096), F(1228, 4096), F(2047, 4096)):
        assert abs(complex(K.fir_response(h, nu, j0)) - hp_fir(h, nu, j0)) <= b
    with pytest.raises(ValueError):
        K.fir_response_error_bound([])


def test_fir_relative_accuracy_in_a_deep_stopband_is_bound_limited():
    """CN-WS: the certified bound is absolute (gamma_{len+8} sum|h|); relative to a deep stopband line it is large.
    The per-line check must declare eps_abs from it (P13): here bound / |H| > 1e-6 while the passband is at 1e-12."""
    h, j0 = kaiser_sinc(160, 2561, 8.6, 0.45 / 160)
    b = K.fir_response_error_bound(h)
    stop = abs(complex(K.fir_response(h, F(2047, 4096), j0)))
    passband = abs(complex(K.fir_response(h, F(5, 4096), j0)))
    assert b / stop > 1e-6 and b / passband < 1e-12


def test_fir_length_guard():
    assert_rnc(K.fir_response, np.ones(1_000_000), [0.1])
    K.fir_response(np.ones(800_000) / 800_000, [0.0])              # below the limit gamma_{n+8} <= 1e-10


# ===================================================================================== Keys near its zeros

@pytest.mark.parametrize("a", (-0.5, -0.75, -1.0))
def test_keys_error_bound_holds_near_zeros_and_on_the_quadrature_branch(a):
    pts = [k + s * 10.0 ** -j for k in (1, 2, 3) for s in (1, -1) for j in (1, 3, 5, 7)] + [0.01, 0.25, 0.49]
    got = K.keys_continuous_response(pts, a)
    bound = K.keys_response_error_bound(pts, a)
    for nu, g, b in zip(pts, got, bound):
        assert abs(g - hp_keys(F(nu), F(a))) <= b


def test_keys_relative_accuracy_is_lost_only_for_a_minus_half():
    """CN-KZ: near the zero at nu = 1 the relative bound grows as |nu - 1|^-2 for a = -1/2 (zero of order 3) and is
    flat for a != -1/2 (simple zero)."""
    eps = np.array([1e-3, 1e-4, 1e-5, 1e-6])
    for a, slope in ((-0.5, -2.0), (-0.75, 0.0)):
        rel = [float(K.keys_response_error_bound(1 + e, a)) / abs(hp_keys(F(1 + e), F(a))) for e in eps]
        assert abs(np.polyfit(np.log10(eps), np.log10(rel), 1)[0] - slope) <= 0.05


def test_mutation_relative_only_tolerance_fails_near_a_keys_zero():
    """P13: a purely relative tolerance (64 u |K|) is violated near the order-3 zero of a = -1/2; the declared
    eps_abs = keys_response_error_bound is what makes the per-line check valid there."""
    nu = 1 + 1e-7
    err = abs(float(K.keys_continuous_response(nu, -0.5)) - hp_keys(F(nu), F(-1, 2)))
    k = abs(hp_keys(F(nu), F(-1, 2)))
    assert err > 64 * U * k
    assert err <= float(K.keys_response_error_bound(nu, -0.5))


# ===================================================================================== Thiran

def test_thiran_stability_criterion_agrees_with_exact_schur_cohn():
    for N in range(1, 7):
        for D in [F(N - 1) + F(1, 2 ** k) for k in (1, 8, 30)] + [F(N - 1) - F(1, 2 ** k) for k in (1, 8)] + \
                 [F(N) + F(7, 3), F(N + 15), F(2 * N - 3, 4), F(-1, 3)]:
            if D.denominator == 1 and D <= N - 1:
                continue
            exact = K.thiran_is_stable(N, D, method="schur-cohn")
            assert K.thiran_is_stable(N, D) == exact
            assert exact == (D > N - 1)                       # Thiran's criterion, both directions on this grid


def test_thiran_stability_input_validation():
    with pytest.raises(ValueError):
        K.thiran_is_stable(3, 2)                              # singular integer D <= N - 1
    with pytest.raises(ValueError):
        K.thiran_is_stable(3, 4.5, method="roots")


def test_thiran_unstable_delay_is_refused_exactly():
    with pytest.raises(ValueError):
        K.thiran_phase_delay(4, 2.7, [0.0])                   # nu = 0 also checks stability now
    with pytest.raises(ValueError):
        K.thiran_phase_delay(4, 3 - 2.0 ** -40, [0.1])


def test_thiran_at_the_float_boundary_is_not_silently_misclassified():
    """CN-TH-d: at the smallest float delay above the boundary, D = nextafter(N - 1, N), the filter is exactly
    stable, but float root finding can place a pole at radius >= 1 (observed on Linux x64 for N = 11 and 12:
    1 + 2.2e-16 and 1 + 6.7e-16). Round 2 decided stability from that radius and would have refused the delay as
    unstable. Round 3 decides it exactly and never raises ValueError here: the value is certified or
    ReferenceNotConverged is raised (platform-independent statement; the observed radii are in the study)."""
    for N in range(2, 13):
        D = float(np.nextafter(N - 1, N))
        assert K.thiran_is_stable(N, D)
        if N <= 6:
            assert K.thiran_is_stable(N, D, method="schur-cohn")
        try:
            tau = K.thiran_phase_delay(N, D, [0.1])
            assert np.all(np.isfinite(tau))
        except CV.ReferenceNotConverged:
            pass
    # N = 1 with a subnormal D: the float closed form overflowed (round 2: inf); the exact fallback gives 1.0
    assert K.thiran_coefficients(1, 5e-324).tolist() == [1.0, 1.0]
    assert K.thiran_coefficients(1, 1e-310).tolist() == [1.0, float((1 - F(1e-310)) / (1 + F(1e-310)))]
    assert_rnc(K.thiran_phase_delay, 1, 5e-324, [0.1])           # pole on the unit circle in float


def test_thiran_dc_value_is_exact():
    for N, D in ((4, 24.0), (12, 32.0), (20, 40.0), (3, 3.3)):
        assert K.thiran_group_delay(N, D, 0.0) == D
        assert K.thiran_phase_delay(N, D, [0.0])[0] == D


def test_mutation_thiran_float_dc_formula_is_detected():
    """The round-2 float DC formula N - 2 sum k a_k / sum a_k cancels when |A(0)| << sum|a_k|: 3e-7 at N = 20,
    D = 40 (CN-TH), far outside the declared accuracy; the exact path returns D."""
    a = K.thiran_coefficients(20, 40.0)
    old = 20 - 2 * float(np.dot(np.arange(21), a)) / float(np.sum(a))
    assert abs(old - 40.0) > GUARD * 40
    assert K.thiran_group_delay(20, 40.0, 0.0) == 40.0


@pytest.mark.parametrize("N,D,nus", [(20, 40.0, [1e-6, 0.1]), (12, 32.0, [0.01]), (4, 3 + 1e-6, [0.5]),
                                     (20, 19 + 1e-6, [0.45, 0.5])])
def test_thiran_delay_guards_raise_outside_the_usable_range(N, D, nus):
    assert_rnc(K.thiran_group_delay, N, D, nus)
    assert_rnc(K.thiran_phase_delay, N, D, nus)


@pytest.mark.parametrize("N,D", [(1, 0.3), (4, 3.001), (8, 9.1), (8, 13.0), (20, 25.0), (20, 20.3)])
def test_thiran_delays_inside_the_usable_range_within_their_bounds(N, D):
    nus = [F(1, 10 ** 6), F(1, 100), F(1, 4), F(49, 100), F(1, 2)]
    tg, bg = K.thiran_group_delay(N, D, nus, return_bound=True)
    for t, b, nu in zip(tg, bg, nus):
        assert abs(t - hp_thiran_group_delay(N, D, nu)) <= b
        assert b <= GUARD * abs(t)


def test_mutation_thiran_guard_is_load_bearing(monkeypatch):
    """Without the guard, N = 20, D = 40 returns tau_g(1e-6) off by 6e-7 samples (relative 1.5e-8 > 1e-10)."""
    monkeypatch.setattr(K, "GUARD_RELATIVE_ACCURACY", math.inf)
    nu = F(1, 10 ** 6)
    got = float(K.thiran_group_delay(20, 40.0, nu))
    assert abs(got - hp_thiran_group_delay(20, 40.0, nu)) > GUARD * 40


def test_thiran_response_guard_near_the_singular_delay():
    assert_rnc(K.thiran_response, 1, 1e-6, [0.5])
    H, b = K.thiran_response(1, 1e-3, [0.1, 0.5], return_bound=True)
    assert np.all(b <= GUARD) and np.max(np.abs(np.abs(H) - 1)) <= 1e-14


# ===================================================================================== Farrow

def _farrow_exact(x: np.ndarray, D: np.ndarray, N: int) -> np.ndarray:
    out = []
    for i in range(x.size):
        h = K.lagrange_fd_coefficients_exact(N, F(float(D[i])))
        out.append(float(sum((h[n] * F(float(x[i - n])) for n in range(min(N, i) + 1)), F(0))))
    return np.array(out)


@pytest.mark.parametrize("N,lo,hi", [(10, 0.0, 10.0), (13, 0.0, 13.0), (4, 4.0, 8.0), (4, -3.0, 0.0)])
def test_farrow_fallback_is_exact_and_bounded(N, lo, hi):
    n_x = 96
    x = np.cos(2.399963229728653 * np.arange(1, n_x + 1)) + 0.25 * np.sin(0.7 * np.arange(n_x))
    D = lo + (hi - lo) * np.mod(0.6180339887498949 * np.arange(1, n_x + 1), 1.0)
    y, b = K.farrow_lagrange_filter(x, D, N, return_bound=True)
    ex = _farrow_exact(x, D, N)
    assert np.all(np.abs(y - ex) <= b)
    scale = np.array([max(abs(x[i - n]) for n in range(min(N, i) + 1)) for i in range(n_x)])
    assert np.all(b <= GUARD * scale)                             # every returned value is certified


def test_mutation_farrow_without_fallback_is_uncertified(monkeypatch):
    """Without the fallback (N = 13 on [0, N]) the float path's a-priori bound exceeds the declared accuracy on some
    samples (the values themselves happen to be accurate: the bound is pessimistic, CN-FA), so the reference could
    not certify them."""
    n_x = 64
    x = np.cos(2.399963229728653 * np.arange(1, n_x + 1))
    D = 13 * np.mod(0.6180339887498949 * np.arange(1, n_x + 1), 1.0)
    monkeypatch.setattr(K, "GUARD_RELATIVE_ACCURACY", math.inf)
    _, b = K.farrow_lagrange_filter(x, D, 13, return_bound=True)
    scale = np.array([max(abs(x[i - n]) for n in range(min(13, i) + 1)) for i in range(n_x)])
    assert np.any(b > GUARD * scale)


# ===================================================================================== shared-record adapter

def _refined_max(h: np.ndarray, band: tuple[float, float]) -> float:
    w = np.linspace(2 * np.pi * band[0], 2 * np.pi * band[1], 200001)
    _, H = ss.freqz(h, 1.0, worN=w)
    return float(np.max(np.abs(H) ** 2))


def test_certified_power_bound_maps_onto_the_shared_record():
    h, _ = kaiser_sinc(4, 129, 10.0, 0.125)
    cert = K.certified_power_bound(h, (0.15, 0.5))
    rec = cert.as_convergence_record("max")
    assert isinstance(rec, CV.ConvergenceRecord)
    assert rec.exactness == CV.CERTIFIED and CV.smoothness(rec.smoothness_class) == "analytic"
    assert rec.values == [cert.upper] and rec.parameter == "grid_size" and rec.parameters == [2.0 ** 15]
    assert rec.successive_differences == [] and "Taylor-Bernstein" in rec.bound_kind and "binary64" in rec.bound_kind
    assert rec.accepted and rec.declared_accuracy == rec.a_priori_bound
    # the record's bound encloses the refined maximum: upper - bound <= max <= upper
    ref = _refined_max(h, (0.15, 0.5))
    assert cert.upper - rec.a_priori_bound <= ref <= cert.upper
    lo = cert.as_convergence_record("min")
    assert lo.values == [cert.lower] and lo.a_priori_bound >= 0
    assert set(rec.as_dict()) >= {"quantity", "exactness", "a_priori_bound", "bound_kind", "accepted"}


def test_certified_record_judges_a_declared_accuracy():
    h, _ = kaiser_sinc(4, 129, 10.0, 0.125)
    cert = K.certified_power_bound(h, (0.15, 0.5))
    width = cert.as_convergence_record("max").a_priori_bound
    assert cert.as_convergence_record("max", declared_accuracy=2 * width).accepted
    tight = cert.as_convergence_record("max", declared_accuracy=width / 2)
    assert not tight.accepted and tight.reasons
    with pytest.raises(ValueError):
        cert.as_convergence_record("mean")
    with pytest.raises(ValueError):
        cert.as_convergence_record("max", declared_accuracy=0.0)


def test_existing_certificate_fields_are_unchanged():
    """Non-breaking: the round-2 fields and names still work as before."""
    h, _ = kaiser_sinc(4, 129, 10.0, 0.125)
    cert = K.certified_power_bound(h, (0.15, 0.5))
    e0 = cert.record["rounding_bounds"][0]                        # grid_min is a rounded point value (can be < 0)
    assert cert.bound_type == "certified_bound" and cert.upper >= cert.grid_max and cert.lower <= cert.grid_min + e0
    assert {"grid_size", "remainder_bound", "rounding_bounds", "floating_point_model"} <= set(cert.record)
    assert hasattr(K, "CertifiedPowerBound") and hasattr(K, "certified_power_bound")
