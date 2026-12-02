"""Tests of the independent kernel reference ``dsp_lab.reference.kernels`` (contract C16; owner M2.4, C13).

Every public function is checked by (C13, review document 16 section 7):
* unit tests against closed forms or exact rational values;
* boundary tests (nu = 0, Nyquist, D at the ends of its range, N = 1, Q = 1, L = 1);
* a second, mathematically distinct computation: SciPy (``freqz``, ``group_delay``, ``quad``, ``upfirdn``,
  ``minimize_scalar``; allowed in tests only), exact rational solves of the defining linear systems, high-precision
  Decimal series with exact rational moments, or a naive direct-sum converter;
* mutation tests: a deliberately perturbed formula must be rejected by the same criterion that accepts the real
  function. Line checks are per line and relative to each line's own level (P13).

Tolerances are a-priori rounding bounds (u = 2**-53 times a stated growth factor), declared here before the run.
Run single-threaded: ``OMP_NUM_THREADS=1 PYTHONPATH=src python -m pytest -q tests/analytic/test_reference_kernels.py``.
"""

from __future__ import annotations

import ast
import inspect
import math
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
import scipy.integrate as si
import scipy.optimize as so
import scipy.signal as ss

from dsp_lab.reference import kernels as K

U = 2.0 ** -53
KERNELS_PY = Path(K.__file__)

# 200 digits of pi (independent of NumPy's constant)
_PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620899862803482534211706"
              "798214808651328230664709384460955058223172535940812848111745028410270193852110555964462294895493038196")


# ===================================================================================== independent helpers

def _dec(x: F) -> Decimal:
    return Decimal(x.numerator) / Decimal(x.denominator)


def _dec_sin(x: Decimal) -> Decimal:
    term, s, k = x, x, 1
    while abs(term) > Decimal(10) ** -70:
        term = -term * x * x / ((2 * k) * (2 * k + 1))
        s += term
        k += 1
    return s


def sinpi_hp(x: float | F) -> float:
    """sin(pi x) in 80-digit Decimal arithmetic, reduction in exact rationals (independent of NumPy)."""
    fr = F(x)
    n = round(fr)
    with localcontext() as c:
        c.prec = 80
        v = _dec_sin(_PI * _dec(fr - n))
    return float(v) * (1 if n % 2 == 0 else -1)


def keys_moments(a: float, count: int = 420) -> list[F]:
    """Exact even moments mu_2p = integral t^(2p) k(t) dt of the Keys kernel (a converted exactly)."""
    a = F(a)
    out = []
    for p in range(count):
        q = 2 * p
        m1 = (a + 2) / (q + 4) - (a + 3) / (q + 3) + F(1, q + 1)
        m2 = a * (F(2 ** (q + 4) - 1, q + 4) - 5 * F(2 ** (q + 3) - 1, q + 3) + 8 * F(2 ** (q + 2) - 1, q + 2)
                  - 4 * F(2 ** (q + 1) - 1, q + 1))
        out.append(2 * (m1 + m2))
    return out


def keys_series(nu: float, mu: list[F]) -> float:
    """K(nu) = sum_p (-1)^p (2 pi nu)^(2p) / (2p)! mu_2p in 130-digit Decimal arithmetic (exact moments)."""
    with localcontext() as c:
        c.prec = 130
        x = 2 * _PI * _dec(F(nu))
        x2 = x * x
        term, s = Decimal(1), Decimal(0)
        for p in range(len(mu)):
            if p:
                term = -term * x2 / ((2 * p - 1) * (2 * p))
            s += term * _dec(mu[p])
            if p > 10 and abs(term) * 2 ** (2 * p + 2) < Decimal(10) ** -40:
                break
        else:
            raise AssertionError("series did not converge")
        return float(s)


def solve_exact(rows: list[list[F]], rhs: list[F]) -> tuple[list[F] | None, int, bool]:
    """Gauss-Jordan elimination in exact rationals (over-determined allowed): (solution, rank, consistent)."""
    m = [r[:] + [b] for r, b in zip(rows, rhs)]
    n_unk = len(rows[0])
    piv_row, pivots = 0, []
    for col in range(n_unk):
        sel = next((r for r in range(piv_row, len(m)) if m[r][col] != 0), None)
        if sel is None:
            continue
        m[piv_row], m[sel] = m[sel], m[piv_row]
        pv = m[piv_row][col]
        m[piv_row] = [v / pv for v in m[piv_row]]
        for r in range(len(m)):
            if r != piv_row and m[r][col] != 0:
                f = m[r][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[piv_row])]
        pivots.append(col)
        piv_row += 1
    consistent = all(m[r][n_unk] == 0 for r in range(piv_row, len(m)))
    if piv_row < n_unk or not consistent:
        return None, piv_row, consistent
    sol = [F(0)] * n_unk
    for r, col in enumerate(pivots):
        sol[col] = m[r][n_unk]
    return sol, piv_row, consistent


def freqz_at(taps: np.ndarray, j0: int, nu: np.ndarray) -> np.ndarray:
    """SciPy response of taps on indices j0.. at nu (cycles/sample): exp(-j w j0) * freqz(taps)."""
    w = 2 * np.pi * np.asarray(nu, dtype=float)
    _, H = ss.freqz(taps, 1.0, worN=w)
    return H * np.exp(-1j * w * j0)


def lm_direct(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int) -> np.ndarray:
    """Naive polyphase converter on a periodic input: y[n] = sum_j h[j - j0] x[(nM - j)/L mod N] over j = nM mod L."""
    N = x.size
    y = np.zeros(n_out)
    j = np.arange(j0, j0 + h.size)
    for n in range(n_out):
        J = n * M - j
        ok = np.mod(J, L) == 0
        y[n] = float(np.dot(h[ok], x[np.mod(J[ok] // L, N)]))
    return y


def synthesise(cs: K.ImageComponentSet, n_out: int, rate_hz: F) -> np.ndarray:
    """sum_i Re{s_i exp(j 2 pi g_i n / rate)} with the phase g_i n / rate reduced exactly (no folding)."""
    y = np.zeros(n_out)
    n = np.arange(n_out)
    for c in cs.components:
        nu = c.frequency_hz / rate_hz
        ph = np.array([float((nu * k) % 1) for k in n])
        y += np.real(c.amplitude * np.exp(2j * np.pi * ph))
    return y


def kaiser_sinc(L: int, taps: int, beta: float, cutoff: float | None = None) -> tuple[np.ndarray, int]:
    c = (taps - 1) // 2
    j = np.arange(-c, c + 1)
    fc = 0.5 / L if cutoff is None else cutoff
    return L * 2 * fc * np.sinc(2 * fc * j) * np.kaiser(taps, beta), -c


# ===================================================================================== module-level contract

PUBLIC_FUNCS = [n for n in K.__all__ if inspect.isfunction(getattr(K, n))]


def test_module_imports_only_numpy_and_stdlib():
    tree = ast.parse(KERNELS_PY.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    # round 3: the shared record and exception of reference/convergence.py (reference-to-reference import, decided
    # under review document 16; no cycle: convergence.py imports only the standard library)
    allowed = {"__future__", "math", "dataclasses", "fractions", "typing", "numpy", "dsp_lab.reference.convergence"}
    assert set(names) <= allowed, names


def test_module_never_calls_an_fft():
    tree = ast.parse(KERNELS_PY.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr != "fft", "reference kernels must not call an FFT (C1)"


@pytest.mark.parametrize("name", PUBLIC_FUNCS)
def test_every_public_function_documents_units_phase_and_exactness(name):
    doc = inspect.getdoc(getattr(K, name)) or ""
    assert "Units" in doc, name
    assert "Phase convention" in doc, name
    assert "Exactness (C10)" in doc, name
    assert "Smoothness class" in doc or "smoothness class" in doc, name
    assert name in K.EXACTNESS
    assert K.EXACTNESS[name].startswith(("exact", "certified bound"))


def test_exactness_table_covers_exactly_the_public_functions():
    assert set(K.EXACTNESS) == set(PUBLIC_FUNCS)


def test_deterministic_bitwise():
    nu = np.linspace(0, 3, 97)
    h, j0 = kaiser_sinc(4, 65, 8.0)
    first = (K.keys_continuous_response(nu, -0.75), K.fir_response(h, nu / 4, j0),
             K.thiran_phase_delay(4, 4.3, nu / 6), K.certified_power_bound(h, (0.15, 0.5)).upper)
    second = (K.keys_continuous_response(nu, -0.75), K.fir_response(h, nu / 4, j0),
              K.thiran_phase_delay(4, 4.3, nu / 6), K.certified_power_bound(h, (0.15, 0.5)).upper)
    for p, q in zip(first, second):
        assert np.array_equal(p, q)


# ===================================================================================== exact argument reduction (P12)

SINPI_POINTS = [0.0, 0.25, 0.5, 1.0, -2.5, 3.0 + 2.0 ** -30, 1e6 + 2.0 ** -20, -(2.0 ** 40) - 0.5 + 2.0 ** -12,
                12345.678, 0.1, 1e-300, 7.0 - 2.0 ** -40]


def _sinpi_criterion(fn) -> float:
    """Max relative error of fn(x) against the 80-digit reference (absolute where the reference is 0)."""
    worst = 0.0
    for x in SINPI_POINTS:
        ref = sinpi_hp(x)
        got = float(fn(np.array([x]))[0])
        worst = max(worst, abs(got - ref) / abs(ref) if ref != 0 else abs(got))
    return worst


def test_sinpi_exact_reduction_against_high_precision():
    assert _sinpi_criterion(K._sinpi) <= 4 * U


def test_sinpi_and_cospi_exact_zeros_and_fraction_inputs():
    assert np.all(K._sinpi(np.array([0.0, 1.0, -7.0, 2.0 ** 40])) == 0.0)
    assert np.all(K._cospi(np.array([0.5, -1.5, 2.0 ** 40 + 0.5])) == 0.0)
    assert K._sinpi(F(1, 6)) == pytest.approx(0.5, abs=2 * U)
    assert float(K._sinpi([F(10 ** 30 + 1, 6)])[0]) == pytest.approx(sinpi_hp(F(10 ** 30 + 1, 6)), rel=4 * U)


def test_mutation_sinpi_without_reduction_is_detected():
    def naive(x):
        return np.sin(np.pi * np.asarray(x, dtype=float))
    assert _sinpi_criterion(naive) > 1e-6


def test_frac_of_products_exact_for_float_and_rational():
    j = np.array([-3_000_000, -1, 0, 1, 17, 2_999_999, 50_000_000], dtype=np.int64)
    for nu in (0.1234567891234, 0.5 - 2.0 ** -40, 3.0e-9, 0.4999999):
        t = K._frac_of_products(j, np.array([nu]), False)[0]
        ref = np.array([float((int(jj) * F(nu)) - round(int(jj) * F(nu))) for jj in j])
        assert np.max(np.abs(t - ref)) <= 2 * U
    t = K._frac_of_products(j, K._objects([F(355, 113)]), True)[0]
    ref = np.array([float(int(jj) * F(355, 113) - round(int(jj) * F(355, 113))) for jj in j])
    assert np.max(np.abs(t - ref)) <= U


# ===================================================================================== zero-order hold

def _quad_complex(fun, a: float, b: float, nu: float) -> complex:
    w = 2 * np.pi * nu
    # absolute tolerance only: a relative one is unattainable where an integral vanishes (QUADPACK warns)
    re, _ = si.quad(lambda t: fun(t) * math.cos(w * t), a, b, epsabs=1e-13, epsrel=0.0, limit=400)
    im, _ = si.quad(lambda t: fun(t) * math.sin(w * t), a, b, epsabs=1e-13, epsrel=0.0, limit=400)
    return complex(re, -im)


NU_CONT = np.concatenate([np.linspace(0.013, 6.3, 41), [0.5, 1.5, 2.25]])


def _hold_cont_criterion(fn) -> float:
    ref = np.array([_quad_complex(lambda t: 1.0, 0.0, 1.0, v) for v in NU_CONT])
    return float(np.max(np.abs(fn(NU_CONT) - ref)))


def test_hold_continuous_against_quadrature():
    assert _hold_cont_criterion(K.hold_continuous_response) <= 1e-14


def test_hold_continuous_boundaries():
    v = K.hold_continuous_response([0, 1, 2, -3, F(1, 2)])
    assert v[0] == 1.0
    assert np.all(v[1:4] == 0.0)
    assert v[4] == pytest.approx(-2j / np.pi, abs=2 * U)          # Nyquist of the hold rate: -j 2/pi
    assert np.array_equal(K.hold_continuous_response(F(1, 3)), K.hold_continuous_response(1 / 3))


def test_mutation_hold_continuous_phase_sign_is_detected():
    def mutant(nu):
        return np.conj(K.hold_continuous_response(nu))           # exp(+j pi nu): wrong sign of the delay
    assert _hold_cont_criterion(mutant) > 1e-3


HOLD_Q = (1, 2, 3, 4, 8, 64)
NU_TABLE = np.concatenate([np.linspace(-9.0, 9.0, 361), [0.5, 1.0, 2.0, 4.0, 8.0]])
# freqz evaluates exp(-j w k) without argument reduction: its own rounding is about u (|w| k + 1) per term, so the
# comparison tolerance (normalised response) is 8 u (2 pi max|nu| + 8): a rounding-level bound for the SciPy side.
TOL_FREQZ_TABLE = 8 * U * (2 * np.pi * np.max(np.abs(NU_TABLE)) + 8)


def _hold_disc_criterion(fn, Q: int) -> float:
    ref = freqz_at(np.ones(Q), 0, NU_TABLE / Q) / Q
    return float(np.max(np.abs(fn(NU_TABLE, Q) - ref)))


@pytest.mark.parametrize("Q", HOLD_Q)
def test_hold_discrete_against_freqz(Q):
    assert _hold_disc_criterion(K.hold_discrete_response, Q) <= TOL_FREQZ_TABLE


@pytest.mark.parametrize("Q", HOLD_Q)
def test_hold_discrete_boundaries_and_exact_values(Q):
    nu = np.array([0.0, Q, 2 * Q, -Q, Q / 2])
    v = K.hold_discrete_response(nu, Q)
    assert np.all(v[:4] == 1.0)
    # high-rate Nyquist nu = Q/2: (1/Q) sum_j (-1)^j = 0 (even Q) or 1/Q (odd Q)
    assert abs(v[4] - (0.0 if Q % 2 == 0 else 1.0 / Q)) <= 4 * U
    if Q > 1:
        assert np.all(K.hold_discrete_response(np.array([1.0, 2.0, -1.0]) if Q > 2 else np.array([1.0, -1.0]), Q) == 0)
    fr = K.hold_discrete_response([F(1, 3), F(7, 2), F(-11, 5)], Q)
    fl = K.hold_discrete_response(np.array([1 / 3, 3.5, -2.2]), Q)
    assert np.max(np.abs(fr - fl)) <= 8 * U


def test_hold_q1_is_identity():
    assert np.all(K.hold_discrete_response(np.linspace(-3, 3, 13), 1) == 1.0)
    assert np.all(K.linear_discrete_response(np.linspace(-3, 3, 13), 1) == 1.0)


@pytest.mark.parametrize("Q", (2, 3, 4, 8, 64, 147))
def test_hold_discrete_over_continuous_is_exactly_x_over_sin_x(Q):
    """ZL-3x: |H_Q(nu)| / |K_hold(nu)| = x / sin x, x = pi nu / Q (exact relation of the two references)."""
    nu = np.array([0.3, 0.7, 1.3, 2.6, 0.01, Q / 2 - 0.25])
    x = np.pi * nu / Q
    ratio = np.abs(K.hold_discrete_response(nu, Q)) / np.abs(K.hold_continuous_response(nu))
    assert np.max(np.abs(ratio / np.abs(x / np.sin(x)) - 1)) <= 16 * U


@pytest.mark.parametrize("Q", (2, 4, 8))
def test_hold_image_ratio_closed_form(Q):
    """REF-ZOH: image k +- nu over intended: |sin(pi nu/Q) / sin(pi (k +- nu)/Q)|."""
    nu = 37 / 256
    for k in range(1, Q // 2 + 1):
        for s in (-1, 1):
            r = abs(K.hold_discrete_response(k + s * nu, Q) / K.hold_discrete_response(nu, Q))
            cf = abs(math.sin(math.pi * nu / Q) / math.sin(math.pi * (k + s * nu) / Q))
            assert r == pytest.approx(cf, rel=16 * U)


def test_mutation_continuous_hold_used_for_discrete_is_detected():
    """C16: the continuous form errs by up to 10.2 dB at Q = 2; the criterion must reject it."""
    def mutant(nu, Q):
        return K.hold_continuous_response(nu)
    worst = _hold_disc_criterion(mutant, 2)
    assert worst > 0.1
    # the magnitude error of the continuous form is 20 log10 |x / sin x|, x = pi nu / Q: 2.4 dB at nu = 0.8,
    # 13.6 dB at nu = 2.7 (Q = 2), unbounded as nu -> Q (C16 quotes 10.2 dB: the ZL-6c half-value comparison)
    nu = np.array([0.8, 2.7])
    db = 20 * np.log10(np.abs(K.hold_discrete_response(nu, 2)) / np.abs(K.hold_continuous_response(nu)))
    x = np.pi * nu / 2
    assert db == pytest.approx(20 * np.log10(np.abs(x / np.sin(x))), abs=1e-12)
    assert db[0] == pytest.approx(2.420, abs=1e-3) and db[1] == pytest.approx(13.552, abs=1e-3)


def test_mutation_hold_delay_q_over_2_is_detected():
    def mutant(nu, Q):
        return K.hold_discrete_response(nu, Q) * np.exp(-1j * np.pi * np.asarray(nu) / Q)   # delay Q/2, not (Q-1)/2
    assert _hold_disc_criterion(mutant, 4) > 1e-3


# ===================================================================================== linear interpolation

def test_linear_continuous_against_quadrature():
    ref = np.array([_quad_complex(lambda t: 1.0 - abs(t), -1.0, 1.0, v) for v in NU_CONT])
    got = K.linear_continuous_response(NU_CONT)
    assert np.max(np.abs(ref.imag)) <= 1e-14
    assert np.max(np.abs(got - ref.real)) <= 1e-14


def test_linear_continuous_boundaries():
    v = K.linear_continuous_response([0, 1, -2, 3, F(1, 2)])
    assert v[0] == 1.0 and np.all(v[1:4] == 0.0)
    assert v[4] == pytest.approx(4 / np.pi ** 2, rel=4 * U)
    assert np.all(K.linear_continuous_response(np.linspace(-5, 5, 101)) >= 0)


@pytest.mark.parametrize("Q", HOLD_Q)
def test_linear_discrete_against_freqz_and_taps(Q):
    h, j0 = K.linear_taps(Q)
    assert j0 == -(Q - 1) and h.size == 2 * Q - 1 and math.fsum(h) == Q
    ref = freqz_at(h, j0, NU_TABLE / Q) / Q
    got = K.linear_discrete_response(NU_TABLE, Q)
    assert np.max(np.abs(ref.imag)) <= 2 * TOL_FREQZ_TABLE
    assert np.max(np.abs(got - ref)) <= 2 * TOL_FREQZ_TABLE


@pytest.mark.parametrize("Q", (2, 3, 8))
def test_linear_discrete_poisson_sum_with_tail_bound(Q):
    """Third computation: sum_t sinc^2(nu + tQ) over |t| <= T equals the discrete form; the omitted tail is below
    2 sum_{t > T} 1/(pi (tQ - |nu|))^2 <= 2 / (pi^2 Q (TQ - |nu| - Q))."""
    T = 4000
    nu = np.array([0.15, 0.45, 0.8, 1.3])
    t = np.arange(-T, T + 1)[:, None]
    s = np.sum(K.linear_continuous_response(nu[None, :] + t * Q), axis=0)
    tail = 2.0 / (np.pi ** 2 * Q * (T * Q - np.max(nu) - Q))
    assert np.max(np.abs(s - K.linear_discrete_response(nu, Q))) <= tail + 1e-13


def test_mutation_linear_power_and_normalisation_are_detected():
    ref = np.array([_quad_complex(lambda t: 1.0 - abs(t), -1.0, 1.0, v) for v in NU_CONT]).real
    sinc_only = np.sinc(NU_CONT)                                   # wrong power (hold magnitude)
    assert np.max(np.abs(sinc_only - ref)) > 0.1
    h, j0 = K.linear_taps(4)
    raw = freqz_at(h, j0, NU_TABLE / 4)                            # missing 1/Q normalisation
    assert np.max(np.abs(K.linear_discrete_response(NU_TABLE, 4) * 4 - raw)) <= 1e-13
    assert np.max(np.abs(K.linear_discrete_response(NU_TABLE, 4) - raw)) > 1.0


# ===================================================================================== Keys cubic

KEYS_A = (-0.5, -0.75, -1.0, -0.25, 0.0)
KEYS_NU = np.concatenate([np.linspace(0, 8, 65)[1:], [1e-6, 1e-4, 1e-3, 1 / 64, 0.2, 0.4999, 0.5, 0.5001, 0.999,
                                                      1.001, 1.999, 3.5]])


@pytest.fixture(scope="module")
def keys_reference():
    out = {}
    for a in KEYS_A:
        mu = keys_moments(a)
        out[a] = np.array([keys_series(v, mu) for v in KEYS_NU])
    return out


def _keys_criterion(fn, a: float, ref: np.ndarray) -> float:
    """Max of |K - K_ref| / max(|K_ref|, 1e-3): relative where the spectrum is not near a zero."""
    got = fn(KEYS_NU, a)
    return float(np.max(np.abs(got - ref) / np.maximum(np.abs(ref), 1e-3)))


@pytest.mark.parametrize("a", KEYS_A)
def test_keys_against_exact_moment_series(a, keys_reference):
    """Second computation: Taylor series with exact rational moments in 130-digit arithmetic, over both the
    quadrature (|nu| < 1/2) and the closed-form (|nu| >= 1/2) branches."""
    ref = keys_reference[a]
    got = K.keys_continuous_response(KEYS_NU, a)
    assert np.max(np.abs(got - ref)) <= 8 * U
    assert _keys_criterion(K.keys_continuous_response, a, ref) <= 1e-14


@pytest.mark.parametrize("a", (-0.5, -0.75))
def test_keys_against_scipy_quad(a):
    nu = np.linspace(0.05, 6.0, 25)

    def q(v):
        f = (lambda t: float(K.keys_kernel(t, a)) * math.cos(2 * math.pi * v * t))
        return 2 * (si.quad(f, 0, 1, epsabs=1e-14, epsrel=1e-14, limit=200)[0]
                    + si.quad(f, 1, 2, epsabs=1e-14, epsrel=1e-14, limit=200)[0])
    ref = np.array([q(v) for v in nu])
    assert np.max(np.abs(K.keys_continuous_response(nu, a) - ref)) <= 1e-14


@pytest.mark.parametrize("a", KEYS_A)
def test_keys_boundaries(a):
    v = K.keys_continuous_response([0, 1, 2, -3, F(5)], a)
    assert v[0] == pytest.approx(1.0, abs=4 * U)
    assert np.all(v[1:] == 0.0)                                   # exact zeros at the non-zero integers
    # nu = 1/2 (Nyquist of the table): K(1/2) = 3/(pi/2)^2 (4/pi^2) + 2a/(pi/2)^2 (0 - 0 - 0) = 48/pi^4
    assert K.keys_continuous_response(F(1, 2), a) == pytest.approx(48 / np.pi ** 4, rel=8 * U)
    assert K.keys_continuous_response(0.5, a) == pytest.approx(48 / np.pi ** 4, rel=8 * U)
    # switch continuity: both branches agree with the series either side of 1/2 (tested above); and symmetry
    assert np.array_equal(K.keys_continuous_response(-KEYS_NU, a), K.keys_continuous_response(KEYS_NU, a))


def test_keys_quadrature_bound_is_negligible():
    for a in KEYS_A:
        assert K.keys_quadrature_remainder_bound(a) < 1e-30
    # the bound grows with nu_max: at nu_max = 4 sixteen nodes would no longer certify rounding-level accuracy
    assert K.keys_quadrature_remainder_bound(-0.5, nu_max=4.0) > 1e-16


@pytest.mark.parametrize("nodes", (2, 3, 4, 5, 6, 8))
def test_keys_quadrature_bound_holds_where_the_truncation_error_is_measurable(nodes, monkeypatch):
    """With few nodes the Gauss-Legendre truncation error is far above rounding, so the a-priori bound can be
    checked against the exact-moment series: it must hold, and it is not vacuous (within a factor 100)."""
    nu = np.array([0.1, 0.3, 0.49])
    for a in (-0.5, -1.0):
        mu = keys_moments(a)
        ref = np.array([keys_series(v, mu) for v in nu])
        monkeypatch.setattr(K, "_KEYS_NODES", nodes)
        err = float(np.max(np.abs(K.keys_continuous_response(nu, a) - ref)))
        bound = K.keys_quadrature_remainder_bound(a, nu_max=0.49, nodes=nodes)
        assert err <= bound
        assert bound <= 100 * err


def test_keys_kernel_and_taps_exact():
    for a in KEYS_A:
        assert K.keys_kernel(np.array([0.0, 1.0, -1.0, 2.0, -2.0, 2.5]), a).tolist() == [1, 0, 0, 0, 0, 0]
        af = F(a)
        for Q in (1, 2, 3, 5, 8):
            h, j0 = K.keys_taps(Q, a)
            assert j0 == -(2 * Q - 1) and h.size == 4 * Q - 1
            exact = [K._keys_exact(F(j, Q), af) for j in range(j0, 2 * Q)]
            assert h.tolist() == [float(v) for v in exact]           # correctly rounded
            # partition of unity per phase: sum_m k(p/Q - m) = 1 exactly
            for p in range(Q):
                assert sum(K._keys_exact(F(p, Q) - m, af) for m in range(-3, 4)) == 1
        t = np.linspace(-2.5, 2.5, 101)
        exact = np.array([float(K._keys_exact(F(v), af)) for v in t])
        assert np.max(np.abs(K.keys_kernel(t, a) - exact)) <= 16 * U * 10


def test_keys_taps_response_matches_poisson_sum_of_continuous_kernel():
    """Taps h[j] = k(j/Q): (1/Q) sum_j h[j] e^{-j 2 pi nu j / Q} = sum_t K(nu + tQ) (Poisson); the tail of the
    Keys spectrum decays as nu^-4 (C^1 kernel), so |t| <= 2000 leaves < 1e-12."""
    Q, a = 4, -0.5
    h, j0 = K.keys_taps(Q, a)
    nu = np.array([0.1, 0.35, 0.8, 1.7])
    disc = K.fir_response(h, nu / Q, j0) / Q
    T = 20000
    t = np.arange(-T, T + 1)
    pois = np.array([math.fsum(K.keys_continuous_response(v + t * Q, a)) for v in nu])
    # |K(nu)| <= c / |nu|^3 for |nu| >= 1 with c = 3/(2 pi^3) + 4|a|/pi^3 (closed form, sinc bounds); tail of both
    # sides beyond T: <= 2 c / (2 Q^3 (T - 1)^2)
    c = 3 / (2 * np.pi ** 3) + 4 * abs(a) / np.pi ** 3
    tail = 2 * c / (2 * Q ** 3 * (T - 1) ** 2) * 8
    assert np.max(np.abs(disc - pois)) <= tail + 1e-13


@pytest.mark.parametrize("mutant_name", ["wrong_a", "sign_of_a_term", "a_not_doubled", "no_quadrature_switch"])
def test_mutation_keys_is_detected(mutant_name, keys_reference, monkeypatch):
    a = -0.75
    ref = keys_reference[a]
    if mutant_name == "wrong_a":
        def fn(nu, aa):
            return K.keys_continuous_response(nu, -0.5)
    elif mutant_name in ("sign_of_a_term", "a_not_doubled"):
        def fn(nu, aa):
            nu = np.asarray(nu, float)
            out = np.empty_like(nu)
            s = np.sinc
            c = -2.0 if mutant_name == "sign_of_a_term" else 1.0
            pv2 = (np.pi * nu) ** 2
            with np.errstate(divide="ignore", invalid="ignore"):
                out = 3 / pv2 * (s(nu) ** 2 - s(2 * nu)) + c * aa / pv2 * (3 * s(2 * nu) ** 2 - 2 * s(2 * nu)
                                                                         - s(4 * nu))
            return np.where(nu == 0, 1.0, out)
    else:
        monkeypatch.setattr(K, "KEYS_QUADRATURE_SWITCH_NU", 0.0)    # closed form everywhere (cancels near 0)
        fn = K.keys_continuous_response
        got = fn(np.array([1e-6, 1e-4, 1e-3]), a)
        small_ref = ref[np.isin(KEYS_NU, [1e-6, 1e-4, 1e-3])]
        assert np.max(np.abs(got - small_ref)) > 1e-10
    assert _keys_criterion(fn, a, ref) > 1e-9


# ===================================================================================== Lagrange fractional delay

LAG_CASES = [(N, D) for N in range(1, 9) for D in (F(0), F(N), F(N, 2), F(37, 100) + F(N - 1, 2), F(1, 10),
                                                       F(81, 100) + F(N - 1, 2))]


def _lagrange_moment_solution(N: int, D: F) -> list[F]:
    rows = [[F(n) ** p for n in range(N + 1)] for p in range(N + 1)]
    sol, rank, _ = solve_exact(rows, [D ** p for p in range(N + 1)])
    assert rank == N + 1
    return sol


@pytest.mark.parametrize("N,D", LAG_CASES)
def test_lagrange_exact_equals_moment_system(N, D):
    assert list(K.lagrange_fd_coefficients_exact(N, D)) == _lagrange_moment_solution(N, D)


@pytest.mark.parametrize("N,D", LAG_CASES)
def test_lagrange_float_within_a_priori_bound(N, D):
    exact = K.lagrange_fd_coefficients_exact(N, D)
    got = K.lagrange_fd_coefficients(N, float(D))
    Df = F(float(D))                                                   # the float input, exactly
    exact_f = K.lagrange_fd_coefficients_exact(N, Df)
    bound = K._gamma(2 * N + 1)
    for g, e in zip(got, exact_f):
        assert abs(F(g) - e) <= bound * abs(e)
    assert np.max(np.abs(got - np.array([float(e) for e in exact]))) <= 4 * bound * max(1.0, max(map(abs, exact)))


def test_lagrange_boundaries():
    for N in range(1, 9):
        assert K.lagrange_fd_coefficients(N, 0.0).tolist() == [1.0] + [0.0] * N
        assert K.lagrange_fd_coefficients(N, float(N)).tolist() == [0.0] * N + [1.0]
        for m in range(N + 1):
            e = [0.0] * (N + 1)
            e[m] = 1.0
            assert K.lagrange_fd_coefficients(N, float(m)).tolist() == e
    assert K.lagrange_fd_coefficients(1, 0.3).tolist() == pytest.approx([0.7, 0.3], abs=U)
    # odd N, D = N/2: symmetric taps (FD-3)
    for N in (1, 3, 5, 7):
        h = K.lagrange_fd_coefficients_exact(N, F(N, 2))
        assert list(h) == list(h[::-1])


@pytest.mark.parametrize("N", (1, 2, 3, 5, 8))
def test_lagrange_response_against_freqz_and_exact_nyquist(N):
    D = 0.37 + (N - 1) / 2
    nu = np.linspace(0, 0.5, 257)
    h = K.lagrange_fd_coefficients(N, D)
    assert np.max(np.abs(K.lagrange_fd_response(N, D, nu) - freqz_at(h, 0, nu))) <= 1e-14
    Dq = F(37, 100) + F(N - 1, 2)
    he = K.lagrange_fd_coefficients_exact(N, Dq)
    nyq = sum((-1) ** n * c for n, c in enumerate(he))                # H(1/2) exactly
    assert K.lagrange_fd_response(N, float(Dq), F(1, 2)) == pytest.approx(float(nyq), abs=64 * U)
    assert K.lagrange_fd_response(N, D, 0.0) == pytest.approx(1.0, abs=8 * N * U)


def test_lagrange_error_slope():
    """FD-2: |H - e^{-j 2 pi nu D}| ~ nu^(N+1) at small nu."""
    nu = np.logspace(-4, -0.5, 80)
    for N in (1, 2, 3, 4, 6):
        D = 0.37 + (N - 1) / 2
        e = np.abs(K.lagrange_fd_response(N, D, nu) - np.exp(-2j * np.pi * nu * D))
        keep = (e > 1e-10) & (e < 1e-3)                     # above rounding, inside the asymptotic range
        slope = np.polyfit(np.log(nu[keep][:12]), np.log(e[keep][:12]), 1)[0]
        assert abs(slope - (N + 1)) <= 0.05


@pytest.mark.parametrize("mutant_name", ["centre_origin", "sign_in_product"])
def test_mutation_lagrange_is_detected(mutant_name):
    def mutant(N, D):
        if mutant_name == "centre_origin":
            return K.lagrange_fd_coefficients_exact(N, D - F(N, 2))    # delay measured from the centre
        out = []
        for n in range(N + 1):
            v = F(1)
            for k in range(N + 1):
                if k != n:
                    v *= (D + k) / (n - k)
            out.append(v)
        return tuple(out)
    failures = sum(list(mutant(N, D)) != _lagrange_moment_solution(N, D) for N, D in LAG_CASES)
    assert failures >= len(LAG_CASES) // 2


# ============================================================================ direct FIR response (windowed sinc)

def test_fir_response_against_freqz_and_exact_rational_path():
    h, j0 = kaiser_sinc(4, 129, 10.0)
    nu = np.linspace(0, 0.5, 513)
    got = K.fir_response(h, nu, j0)
    assert np.max(np.abs(got - freqz_at(h, j0, nu))) <= 1e-13
    q = [F(k, 1024) for k in range(0, 513, 7)]
    ex = K.fir_response(h, q, j0)
    fl = K.fir_response(h, np.array([float(v) for v in q]), j0)
    assert np.max(np.abs(ex - fl)) <= 64 * U * np.sum(np.abs(h))


def _dec_cos_sin_2pi(t: F) -> tuple[Decimal, Decimal]:
    """cos and sin of 2 pi t for rational t, 60 digits (t reduced exactly to [-1/2, 1/2))."""
    t = t - round(t)
    x = 2 * _PI * _dec(t)
    c, s, term_c, term_s, k = Decimal(1), x, Decimal(1), x, 1
    while abs(term_c) + abs(term_s) > Decimal(10) ** -62:
        term_c = -term_c * x * x / ((2 * k - 1) * (2 * k))
        term_s = -term_s * x * x / ((2 * k) * (2 * k + 1))
        c += term_c
        s += term_s
        k += 1
    return c, s


def test_fir_response_within_stated_rounding_bound():
    """The docstring bound |error| <= gamma_{len+8} sum|h|, against a 60-digit evaluation with exact taps."""
    h, j0 = kaiser_sinc(4, 129, 10.0)
    bound = K._gamma(h.size + 8) * float(np.sum(np.abs(h)))
    for nu in (F(0), F(3, 101), F(1, 4), F(37, 160), F(1, 2), F(2, 7)):
        with localcontext() as ctx:
            ctx.prec = 60
            re = im = Decimal(0)
            for k, c in enumerate(h):
                cs, sn = _dec_cos_sin_2pi((j0 + k) * nu)
                re += _dec(F(c)) * cs
                im -= _dec(F(c)) * sn
        got = K.fir_response(h, nu, j0)
        assert abs(got - complex(float(re), float(im))) <= bound
        got_f = K.fir_response(h, float(nu), j0)              # float input: nu itself rounded once
        assert abs(got_f - complex(float(re), float(im))) <= bound + 2 * np.pi * U * float(
            np.sum(np.abs(h) * np.abs(np.arange(j0, j0 + h.size))))


def test_fir_response_boundaries():
    h, j0 = kaiser_sinc(4, 65, 8.0)
    v = K.fir_response(h, [F(0), F(1, 2)], j0)
    assert v[0] == pytest.approx(math.fsum(h), abs=64 * U * np.sum(np.abs(h)))
    nyq = math.fsum(c * (-1) ** j for c, j in zip(h, range(j0, j0 + h.size)))
    assert v[1] == pytest.approx(nyq, abs=64 * U * np.sum(np.abs(h)))
    assert K.fir_response([2.5], [0.0, 0.25, 0.5], 0).tolist() == [2.5, 2.5, 2.5]


LARGE_J0 = 3_000_000


def _large_index_criterion() -> float:
    """Taps far from the time origin: H(nu) = e^{-j 2 pi nu j0} H_0(nu); reference phase j0*nu reduced exactly in
    rationals (the float nu taken exactly)."""
    h = np.array([0.25, 0.5, 0.25])
    worst = 0.0
    for nu in (0.1234567891234, 0.3, 0.4999999):
        ref = 0.0
        for k, c in enumerate(h):
            t = (LARGE_J0 + k) * F(nu)
            ref += c * complex(math.cos(-2 * math.pi * float(t % 1)), math.sin(-2 * math.pi * float(t % 1)))
        worst = max(worst, abs(K.fir_response(h, np.array([nu]), LARGE_J0)[0] - ref))
    return worst


def test_fir_response_exact_phase_reduction_for_large_indices():
    assert _large_index_criterion() <= 1e-15


def test_mutation_fir_without_exact_reduction_is_detected(monkeypatch):
    def naive(j, nu, exact):
        t = np.asarray(nu, dtype=float).reshape(-1, 1) * np.asarray(j, dtype=float)[None, :]
        return t - np.rint(t)                                          # j*nu rounded before reduction
    monkeypatch.setattr(K, "_frac_of_products", naive)
    assert _large_index_criterion() > 1e-11


def test_mutation_fir_conjugated_phase_is_detected():
    h = np.array([1.0, -0.3, 0.2, 0.05])
    nu = np.linspace(0, 0.5, 33)
    assert np.max(np.abs(np.conj(K.fir_response(h, nu, 0)) - freqz_at(h, 0, nu))) > 0.1


# ===================================================================================== Thiran all-pass

THIRAN_EXACT = [(N, D) for N in range(1, 9) for D in (F(2 * N - 1, 2), N + F(3, 10), N + F(17, 10), N + F(7, 3))]


def _taylor_solution(N: int, D: F) -> tuple[list[F] | None, int, bool]:
    rows, rhs = [], []
    for p in range(1, 2 * N + 1):
        row = [F((N - k) ** p) - (D + k) ** p for k in range(N + 1)]
        rows.append(row[1:])
        rhs.append(-row[0])
    return solve_exact(rows, rhs)


@pytest.mark.parametrize("N,D", THIRAN_EXACT)
def test_thiran_exact_equals_taylor_system(N, D):
    """FD-4x: the closed form is the unique exact rational solution of the 2N x N Taylor system."""
    sol, rank, consistent = _taylor_solution(N, D)
    assert consistent and rank == N
    assert list(K.thiran_coefficients_exact(N, D)[1:]) == sol


@pytest.mark.parametrize("N,D", THIRAN_EXACT)
def test_thiran_dc_group_delay_is_exactly_D(N, D):
    a = K.thiran_coefficients_exact(N, D)
    assert N - 2 * sum(k * c for k, c in enumerate(a)) / sum(a) == D


@pytest.mark.parametrize("N,D", THIRAN_EXACT)
def test_thiran_float_within_a_priori_bound(N, D):
    Df = F(float(D))
    exact = K.thiran_coefficients_exact(N, Df)
    got = K.thiran_coefficients(N, float(D))
    bound = K._gamma(3 * N + 4)
    for g, e in zip(got, exact):
        assert abs(F(g) - e) <= bound * abs(e)


def test_thiran_boundaries():
    for D in np.linspace(0.05, 3.0, 60):
        assert K.thiran_coefficients(1, D)[1] == pytest.approx((1 - D) / (1 + D), abs=2 * U)
    for N in range(1, 9):
        assert list(K.thiran_coefficients_exact(N, N)) == [1] + [0] * N        # D = N: pure delay
        assert np.all(K.thiran_coefficients(N, float(N))[1:] == 0.0)
        with pytest.raises(ValueError):
            K.thiran_coefficients(N, float(N - 1))                            # singular end of the range
        lo = K.thiran_coefficients(N, N - 1 + 1e-3)                            # just inside the stable range
        assert np.max(np.abs(np.roots(lo))) < 1.0
        hi = K.thiran_coefficients(N, N + 20.0)
        assert np.max(np.abs(np.roots(hi))) < 1.0
    unstable = K.thiran_coefficients(4, 4 - 1.3)                               # D < N - 1 (LAB-RS-N07)
    assert np.max(np.abs(np.roots(unstable))) > 1.0
    with pytest.raises(ValueError):
        K.thiran_phase_delay(4, 4 - 1.3, [0.1])


THIRAN_FLOAT = [(1, 0.3), (1, 1.5), (2, 1.2), (3, 3.3), (4, 3.05), (6, 6.7), (8, 9.1)]
W_DENSE = np.linspace(1e-4, np.pi, 4096)


def _thiran_phase_criterion(fn, N: int, D: float) -> float:
    a = K.thiran_coefficients(N, D)
    _, H = ss.freqz(a[::-1], a, worN=W_DENSE)
    ref = -np.unwrap(np.angle(H)) / W_DENSE
    return float(np.max(np.abs(fn(N, D, W_DENSE / (2 * np.pi)) - ref)))


@pytest.mark.parametrize("N,D", THIRAN_FLOAT)
def test_thiran_phase_delay_against_freqz_unwrap(N, D):
    assert _thiran_phase_criterion(K.thiran_phase_delay, N, D) <= 1e-12


@pytest.mark.parametrize("N,D", THIRAN_FLOAT)
def test_thiran_group_delay_and_response_against_scipy(N, D):
    a = K.thiran_coefficients(N, D)
    _, gd = ss.group_delay((a[::-1], a), w=W_DENSE)
    assert np.max(np.abs(K.thiran_group_delay(N, D, W_DENSE / (2 * np.pi)) - gd)) <= 1e-10
    _, H = ss.freqz(a[::-1], a, worN=W_DENSE)
    got = K.thiran_response(N, D, W_DENSE / (2 * np.pi))
    assert np.max(np.abs(got - H)) <= 1e-13
    assert np.max(np.abs(np.abs(got) - 1.0)) <= 1e-14


@pytest.mark.parametrize("N,D", THIRAN_FLOAT)
def test_thiran_delay_boundaries(N, D):
    tp = K.thiran_phase_delay(N, D, [0.0, 1e-9, F(1, 2), -0.2, 0.2])
    assert tp[0] == pytest.approx(D, abs=1e-12)                    # nu = 0: maximally flat at D
    assert tp[1] == pytest.approx(D, abs=1e-9)
    assert tp[2] == pytest.approx(N, abs=1e-12)                    # Nyquist: arg A(-1) = 0, so tau_p = N
    assert tp[3] == tp[4]
    assert K.thiran_group_delay(N, D, 0.0) == pytest.approx(D, abs=1e-12)


def test_thiran_group_delay_flatness_order():
    """FD-4b: tau_g - D ~ nu^(2N)."""
    nu = np.logspace(-2.2, -1.6, 10)
    for N, D in ((1, 1.3), (2, 2.3), (3, 3.3)):
        e = np.abs(K.thiran_group_delay(N, D, nu) - D)
        assert abs(np.polyfit(np.log(nu), np.log(e), 1)[0] - 2 * N) <= 0.1


@pytest.mark.parametrize("mutant_name", ["sign", "D_offset", "missing_conjugation"])
def test_mutation_thiran_is_detected(mutant_name):
    if mutant_name in ("sign", "D_offset"):
        fails = 0
        for N, D in THIRAN_EXACT:
            if mutant_name == "sign":                                  # (-1)^(k+1) instead of (-1)^k
                a = [F(1)] + [-c for c in K.thiran_coefficients_exact(N, D)[1:]]
            else:                                                       # delay off by one sample
                a = list(K.thiran_coefficients_exact(N, D + 1))
            sol, _, _ = _taylor_solution(N, D)
            fails += a[1:] != sol
        assert fails == len(THIRAN_EXACT)
    else:
        def mutant(N, D, nu):                                       # H = e^{-jwN} A / A: phase delay N
            a = K.thiran_coefficients(N, D)
            A = K.fir_response(a, nu, 0)
            ph = np.unwrap(np.angle(np.exp(-2j * np.pi * np.asarray(nu) * N) * A / A))
            return -ph / (2 * np.pi * np.asarray(nu))
        assert _thiran_phase_criterion(mutant, 3, 3.3) > 0.1


# ===================================================================================== Farrow (centred variable)

@pytest.mark.parametrize("N", range(1, 9))
def test_farrow_matrix_reproduces_lagrange_taps_exactly(N):
    C = K.farrow_lagrange_matrix_exact(N)
    for D in (F(0), F(N), F(N, 2), F(1, 3), F(7, 5), F(2 * N + 1, 3)):
        d = D - F(N, 2)
        taps = [sum(c * d ** m for m, c in enumerate(C[n])) for n in range(N + 1)]
        assert taps == list(K.lagrange_fd_coefficients_exact(N, D))


def _farrow_exact_output(x: np.ndarray, D: np.ndarray, N: int) -> np.ndarray:
    xs = [F(v) for v in x]
    y = []
    for i in range(x.size):
        h = K.lagrange_fd_coefficients_exact(N, F(D[i]))
        y.append(float(sum(h[n] * xs[i - n] for n in range(N + 1) if i - n >= 0)))
    return np.array(y)


@pytest.fixture(scope="module")
def farrow_data():
    rng = np.random.default_rng(20261202)                    # research seed (deterministic fixture, not statistics)
    out = {}
    for N in range(1, 9):
        x = rng.standard_normal(160)
        D = rng.uniform(0.0, float(N), size=x.size)
        D[:4] = [0.0, float(N), N / 2, 0.0]                 # ends of the range and the centre
        out[N] = (x, D, _farrow_exact_output(x, D, N))
    return out


@pytest.mark.parametrize("N", range(1, 9))
def test_farrow_against_exact_rational_output_within_bound(N, farrow_data):
    x, D, yex = farrow_data[N]
    y, bound = K.farrow_lagrange_filter(x, D, N, return_bound=True)
    assert np.all(np.abs(y - yex) <= bound)
    assert np.max(np.abs(y - yex)) / np.max(np.abs(yex)) <= 5e-14      # centred form: rounding level for N <= 8
    assert np.max(bound) / np.max(np.abs(yex)) <= 1e-11


def test_farrow_constant_delay_equals_fir_and_n1_is_linear():
    x = np.cos(0.3 * np.arange(64)) + 0.2 * np.sin(1.1 * np.arange(64))
    for N in (1, 3, 5):
        D = 0.37 + (N - 1) / 2
        y = K.farrow_lagrange_filter(x, D, N)
        ref = np.convolve(x, K.lagrange_fd_coefficients(N, D))[:x.size]
        assert np.max(np.abs(y - ref)) <= 1e-14
    y = K.farrow_lagrange_filter(x, 0.25, 1)
    assert np.max(np.abs(y[1:] - (0.75 * x[1:] + 0.25 * x[:-1]))) <= 2 * U * 4
    y0, b0 = K.farrow_lagrange_filter(x, 0.0, 4, return_bound=True)                     # D = 0 (d = -N/2)
    assert np.all(np.abs(y0 - x) <= b0)
    y4, b4 = K.farrow_lagrange_filter(x, 4.0, 4, return_bound=True)                     # D = N (d = +N/2)
    assert np.all(np.abs(y4[4:] - x[:-4]) <= b4[4:])


@pytest.mark.parametrize("mutant_name", ["monomial_variable", "one_coefficient"])
def test_mutation_farrow_is_detected(mutant_name, farrow_data, monkeypatch):
    N = 5
    x, D, yex = farrow_data[N]
    _, bound = K.farrow_lagrange_filter(x, D, N, return_bound=True)     # criterion of the real function
    if mutant_name == "monomial_variable":
        def mutant(x, delay, N, return_bound=False):                   # centred coefficients, Horner in D
            C = K.farrow_lagrange_matrix(N)
            V = [np.convolve(x, C[:, m])[:x.size] for m in range(N + 1)]
            y = V[N].copy()
            for m in range(N - 1, -1, -1):
                y = y * delay + V[m]
            return y
        y = mutant(x, D, N)
    else:
        real = K.farrow_lagrange_matrix

        def perturbed(n):
            C = real(n).copy()
            C[2, 3] *= 1 + 1e-6                                          # LAB-RS-N08 analogue
            return C
        monkeypatch.setattr(K, "farrow_lagrange_matrix", perturbed)
        y = K.farrow_lagrange_filter(x, D, N)
    assert np.any(np.abs(y - yex) > bound)


def test_farrow_float_matrix_is_correctly_rounded():
    for N in (1, 4, 8):
        ex = K.farrow_lagrange_matrix_exact(N)
        assert K.farrow_lagrange_matrix(N).tolist() == [[float(v) for v in row] for row in ex]


def test_input_validation():
    with pytest.raises(ValueError):
        K.hold_discrete_response([0.1], 0)
    with pytest.raises(ValueError):
        K.keys_taps(0)
    with pytest.raises(ValueError):
        K.lagrange_fd_coefficients(0, 0.5)
    with pytest.raises(ValueError):
        K.lagrange_fd_coefficients_exact(3, 0.5)              # float D refused by the exact form
    with pytest.raises(ValueError):
        K.thiran_coefficients_exact(3, F(2))                  # singular integer D <= N - 1
    with pytest.raises(ValueError):
        K.fir_response([], [0.1])
    with pytest.raises(ValueError):
        K.fir_response([1.0], [np.nan])
    with pytest.raises(ValueError):
        K.hold_continuous_response([True])
    with pytest.raises(ValueError):
        K.hold_continuous_response([1 + 1j])
    with pytest.raises(ValueError):
        K.thiran_phase_delay(2, 2.3, [0.6])


def test_fir_response_rational_path_with_large_denominator():
    h = np.array([0.3, -0.2, 0.7, 0.1])
    nu = F(1, 3 ** 40) + F(1, 7)                              # q >= 2**53: Python-integer fallback
    assert K.fir_response(h, nu, 5) == pytest.approx(K.fir_response(h, float(nu), 5), abs=1e-15)


# ===================================================================================== L/M image components

FS = F(48000)


def _tone(n_in: int, c: int, amp: float, phase: float) -> np.ndarray:
    k = np.arange(n_in)
    return amp * np.cos(2 * np.pi * (np.mod(c * k, n_in) / n_in) + phase)


LM_CASES = [
    # (L, M, n_in, tone bin, taps kind)
    (1, 1, 64, 7, "kaiser"),
    (2, 1, 64, 7, "hold"),
    (3, 2, 96, 13, "linear"),
    (2, 3, 96, 13, "kaiser"),
    (5, 4, 80, 9, "keys"),
    (4, 1, 64, 7, "kaiser"),
    (160, 147, 294, 37, "kaiser"),
    (3, 2, 96, 0, "kaiser"),          # DC input
    (3, 2, 96, 48, "kaiser"),         # input at its Nyquist frequency
]


def _taps(kind: str, L: int) -> tuple[np.ndarray, int]:
    if kind == "hold":
        return K.hold_taps(L)
    if kind == "linear":
        return K.linear_taps(L)
    if kind == "keys":
        return K.keys_taps(L, -0.5)
    if L == 160:
        return kaiser_sinc(160, 160 * 16 + 1, 8.6, cutoff=0.45 / 160)
    return kaiser_sinc(L, 32 * L + 1, 10.0)


@pytest.mark.parametrize("L,M,n_in,c,kind", LM_CASES)
def test_lm_components_synthesise_the_direct_sum_converter(L, M, n_in, c, kind):
    """Second computation: the naive direct-sum converter on a periodic input (time domain, no spectra); the
    unfolded components are summed in the time domain at the output rate with exact phase reduction (no fold)."""
    h, j0 = _taps(kind, L)
    amp, phase = 0.8, 0.4
    x = _tone(n_in, c, amp, phase)
    n_out = n_in * L // M
    y = lm_direct(x, h, j0, L, M, n_out)
    cs = K.lm_image_components(F(c, n_in) * FS, FS, L, M, h, j0=j0, amplitude=amp, phase_rad=phase)
    assert len(cs.components) == L
    assert [comp.frequency_hz for comp in cs.components] == [F(c, n_in) * FS + i * FS for i in range(L)]
    assert cs.fs_out_hz == FS * L / M and cs.fs_high_hz == FS * L
    yhat = synthesise(cs, n_out, cs.fs_out_hz)
    assert np.max(np.abs(y - yhat)) <= 1e-12 * max(1.0, float(np.sum(np.abs(h))) / L)


def test_lm_direct_sum_matches_upfirdn():
    """Validates the test's own converter against scipy.signal.upfirdn (third computation)."""
    for L, M in ((3, 2), (2, 3), (5, 4)):
        h, _ = kaiser_sinc(L, 16 * L + 1, 8.0)
        n_in = 24 * M
        x = _tone(n_in, 5, 1.0, 0.3)
        reps = np.tile(x, 8)
        up = ss.upfirdn(h, reps, up=L, down=M)
        n_out = n_in * L // M
        y = lm_direct(x, h, 0, L, M, n_out)
        start = 4 * n_out                                         # steady state, aligned to a period
        assert np.max(np.abs(up[start:start + n_out] - y)) <= 1e-13


def _per_line(cs: K.ImageComponentSet, v: np.ndarray) -> np.ndarray:
    """Measured s_i from the complex DFT of the high-rate record (M = 1): s_i = 2 X[b_i] / N_h."""
    n_h = v.size
    X = np.fft.fft(v)
    out = []
    for comp in cs.components:
        b = comp.nu_high * n_h
        assert b.denominator == 1
        out.append(2 * X[int(b)] / n_h)
    return np.array(out)


@pytest.fixture(scope="module")
def image_case():
    L, n_in, c = 4, 64, 7
    h, j0 = kaiser_sinc(L, 129, 12.0)
    x = _tone(n_in, c, 1.0, 0.25)
    v = lm_direct(x, h, j0, L, 1, n_in * L)
    return L, n_in, c, h, j0, v


def _line_errors(cs: K.ImageComponentSet, image_case) -> tuple[float, float]:
    """(max per-line relative error, max absolute error / A) against the measured lines."""
    *_, v = image_case
    meas = _per_line(cs, v)
    pred = np.array([comp.amplitude for comp in cs.components])
    rel = np.abs(meas - pred) / np.abs(meas)
    return float(np.max(rel)), float(np.max(np.abs(meas - pred)))


def test_lm_components_per_line_relative(image_case):
    """P13: each line relative to its own level (images here at -129 to -159 dB re the intended line)."""
    L, n_in, c, h, j0, v = image_case
    cs = K.lm_image_components(F(c, n_in) * FS, FS, L, 1, h, j0=j0, amplitude=1.0, phase_rad=0.25)
    rel, _ = _line_errors(cs, image_case)
    levels = 20 * np.log10(np.abs([comp.amplitude for comp in cs.components]))
    assert np.min(levels) < -90.0
    assert rel <= 1e-6


def test_lm_components_boundaries():
    h, j0 = kaiser_sinc(4, 65, 8.0)
    one = K.lm_image_components(F(1000), FS, 1, 1, h, j0=j0, amplitude=0.5, phase_rad=-1.0)
    assert len(one.components) == 1
    assert one.components[0].amplitude == pytest.approx(0.5 * np.exp(-1j) * K.fir_response(h, F(1000) / FS, j0),
                                                        abs=1e-15)
    hh, hj0 = K.hold_taps(4)
    hold = K.lm_image_components(F(37, 256) * FS, FS, 4, 1, hh, j0=hj0)
    for comp in hold.components:                                  # hold taps: s_i = H_Q(nu + i)
        assert comp.amplitude == pytest.approx(K.hold_discrete_response(F(37, 256) + comp.index, 4), abs=1e-15)
    with pytest.raises(ValueError):
        K.lm_image_components(1000.0, FS, 2, 1, h)                # float frequency refused (C2)
    with pytest.raises(ValueError):
        K.lm_image_components(F(-1), FS, 2, 1, h)
    with pytest.raises(ValueError):
        K.lm_image_components(F(1), FS, 0, 1, h)


@pytest.mark.parametrize("mutant_name", ["off_by_one_image_index", "mirrored_image_index", "missing_1_over_L",
                                          "conjugated_phase", "dropped_component", "index_range_1_to_L"])
def test_mutation_lm_components_is_detected(mutant_name, image_case):
    L, n_in, c, h, j0, v = image_case
    f = F(c, n_in) * FS
    real = K.lm_image_components(f, FS, L, 1, h, j0=j0, amplitude=1.0, phase_rad=0.25)
    comps = list(real.components)
    if mutant_name == "off_by_one_image_index":      # component i uses H at g_{i+1} (cyclic)
        Hs = [comp.amplitude for comp in comps]
        comps = [K.ImageComponent(i, comps[i].frequency_hz, comps[i].nu_high, Hs[(i + 1) % L]) for i in range(L)]
    elif mutant_name == "mirrored_image_index":      # image i uses H at g_{L-i} (index arithmetic -i mod L)
        Hs = [comp.amplitude for comp in comps]
        comps = [comps[0]] + [K.ImageComponent(i, comps[i].frequency_hz, comps[i].nu_high, Hs[L - i])
                              for i in range(1, L)]
    elif mutant_name == "missing_1_over_L":
        comps = [K.ImageComponent(x.index, x.frequency_hz, x.nu_high, x.amplitude * L) for x in comps]
    elif mutant_name == "conjugated_phase":
        ph = np.exp(-2j * 0.25)
        comps = [K.ImageComponent(x.index, x.frequency_hz, x.nu_high, x.amplitude * ph) for x in comps]
    elif mutant_name == "dropped_component":
        comps = comps[:-1]
    else:                                             # loop i = 1..L instead of 0..L-1 (each label with its own H)
        comps = []
        for i in range(1, L + 1):
            g = f + i * FS
            nu = (g / (L * FS)) % 1
            s_i = np.exp(0.25j) / L * K.fir_response(h, nu, j0)
            comps.append(K.ImageComponent(i, g, nu, complex(s_i)))
        mutant = K.ImageComponentSet(**{**real.__dict__, "components": tuple(comps)})
        # an equivalent mutant at the high rate (f + L fs_in aliases to f there): the signal is identical ...
        assert np.max(np.abs(synthesise(mutant, v.size, FS * L) - v)) <= 1e-12
        # ... and only the label contract (g_0 = f, g_i = f + i fs_in) exposes it
        assert [x.frequency_hz for x in mutant.components] != [f + i * FS for i in range(L)]
        return
    mutant = K.ImageComponentSet(**{**real.__dict__, "components": tuple(comps)})
    if mutant_name == "dropped_component":
        assert np.max(np.abs(synthesise(mutant, v.size, FS * L) - v)) > 1e-9
        return
    rel, absolute = _line_errors(mutant, image_case)
    assert rel > 1e-3                                  # the per-line criterion (P13) exposes it
    if mutant_name == "mirrored_image_index":
        assert absolute < 1e-6                         # an absolute 1e-6 A criterion would miss it (P13 finding)


# ===================================================================================== certified power bound

@pytest.fixture(scope="module")
def design1():
    h, _ = kaiser_sinc(4, 129, 10.0)
    return h


def _refined_extreme(h: np.ndarray, band: tuple[float, float], find_max: bool, G: int) -> float:
    """Dense grid (SciPy freqz, 64x denser than the certificate) and Brent refinement of the 24 most extreme
    local extrema (second computation)."""
    w = np.linspace(2 * np.pi * band[0], 2 * np.pi * band[1], 64 * G // 2 + 1)
    _, H = ss.freqz(h, 1.0, worN=w)
    g = np.abs(H) ** 2
    sgn = 1.0 if find_max else -1.0
    s = sgn * g
    cand = [i for i in range(1, w.size - 1) if s[i] >= s[i - 1] and s[i] >= s[i + 1]]
    cand = sorted(cand, key=lambda i: -s[i])[:24]
    best = [s[0], s[-1]] + [s[i] for i in cand]

    def gval(x):
        _, Hx = ss.freqz(h, 1.0, worN=np.array([x]))
        return -sgn * float(np.abs(Hx[0]) ** 2)
    for i in cand:
        r = so.minimize_scalar(gval, bounds=(w[i - 1], w[i + 1]), method="bounded", options={"xatol": 1e-13})
        best.append(-float(r.fun))
    return sgn * max(best)


@pytest.mark.parametrize("band,G", [((0.15, 0.5), None), ((0.0, 0.1), None), ((0.15, 0.5), 1024)])
def test_certified_bound_encloses_refined_extrema(design1, band, G):
    b = K.certified_power_bound(design1, band, grid_size=G)
    Gr = b.record["grid_size"]
    ref_max = _refined_extreme(design1, band, True, min(Gr, 4096))
    ref_min = _refined_extreme(design1, band, False, min(Gr, 4096))
    assert b.bound_type == "certified_bound"
    assert b.upper >= ref_max >= b.grid_max * (1 - 1e-12)
    assert b.lower <= ref_min
    if G is None:
        gap_db = 10 * math.log10(b.upper / ref_max)
        assert gap_db <= 0.01
        if band[0] > 0:
            assert 10 * math.log10(ref_max / 16.0) < -99.0           # stopband near -100 dB re L^2 = 16


def test_certified_bound_boundaries():
    b = K.certified_power_bound([0.7], (0.0, 0.5))                   # n = 0: constant, remainder 0
    assert b.record["remainder_bound"] == 0.0
    assert b.lower <= 0.49 <= b.upper and b.upper - b.lower <= 1e-14
    b2 = K.certified_power_bound([1.0, 1.0], (0.0, 0.5), grid_size=64)  # g = 2 + 2 cos w: max 4 (w=0), min 0 (pi)
    assert b2.upper >= 4.0 and b2.lower == 0.0
    b3 = K.certified_power_bound([1.0, 1.0], (0.5, 0.5), grid_size=64)  # Nyquist only
    assert b3.lower == 0.0 and b3.upper >= 0.0
    with pytest.raises(ValueError):
        K.certified_power_bound([1.0], (0.2, 0.6))
    with pytest.raises(ValueError):
        K.certified_power_bound([1.0, 2.0], (0.0, 0.5), grid_size=100)


def test_certified_bound_record_contents(design1):
    b = K.certified_power_bound(design1, (0.15, 0.5))
    rec = b.record
    for key in ("grid_size", "taylor_order_K", "remainder_bound", "rounding_bounds", "half_cell_rad",
                "floating_point_model", "degree_n"):
        assert key in rec
    assert rec["degree_n"] == 128 and rec["grid_size"] == 2 ** 15
    assert rec["remainder_bound"] < 1e-3 * b.grid_max


def _comb(sign: float) -> np.ndarray:
    """h = [1, 0 ... 0, sign], n = 64: g = 2 + 2 sign cos(64 w). On the grid G = 64 every grid point sees the same
    value (an aliasing grid): g = 0 there for sign = -1 (true max 4 between grid points), 4 for sign = +1 (true
    min 0). Adversarial case for the remainder term."""
    h = np.zeros(65)
    h[0], h[-1] = 1.0, sign
    return h


@pytest.mark.parametrize("K_order", (1, 2, 3, 6))
def test_certified_bound_encloses_an_aliasing_grid(K_order):
    up = K.certified_power_bound(_comb(-1.0), (0.0, 0.5), grid_size=64, taylor_order=K_order)
    assert up.grid_max <= 1e-12 and up.upper >= 4.0              # grid sees only zeros; bound still >= true max
    lo = K.certified_power_bound(_comb(1.0), (0.0, 0.5), grid_size=64, taylor_order=K_order)
    assert lo.grid_min >= 4.0 - 1e-12 and lo.lower <= 0.0         # grid sees only maxima; bound still <= true min


@pytest.mark.parametrize("mutant_name", ["grid_maximum_only", "remainder_omitted", "bernstein_degree_omitted"])
def test_mutation_certified_bound_is_detected(mutant_name, design1, monkeypatch):
    if mutant_name == "grid_maximum_only":            # R10: stopband from the grid maximum, no certificate
        band, G = (0.15, 0.5), 256
        ref_max = _refined_extreme(design1, band, True, G)
        monkeypatch.setattr(K, "_bernstein_remainder", lambda *a: 0.0)
        b = K.certified_power_bound(design1, band, grid_size=G, taylor_order=1)
        assert b.upper < ref_max                    # the enclosure criterion rejects it
        return
    real = K._bernstein_remainder
    if mutant_name == "remainder_omitted":
        monkeypatch.setattr(K, "_bernstein_remainder", lambda *a: 0.0)
    else:                                             # n^K missing from Bernstein's inequality
        monkeypatch.setattr(K, "_bernstein_remainder", lambda d, hw, o, sup: real(d, hw, o, sup) / d ** o)
    up = K.certified_power_bound(_comb(-1.0), (0.0, 0.5), grid_size=64, taylor_order=2)
    lo = K.certified_power_bound(_comb(1.0), (0.0, 0.5), grid_size=64, taylor_order=2)
    assert up.upper < 4.0 and lo.lower > 0.0       # both enclosures fail on the aliasing grid
    # on a well-sampled smooth design the same mutation is NOT exposed (the absolute Taylor terms over-cover):
    b = K.certified_power_bound(design1, (0.15, 0.5), taylor_order=6)
    assert b.upper >= _refined_extreme(design1, (0.15, 0.5), True, 4096)
