"""M2.4 mock sample-rate converters: specified templates, named defects and heritage fixtures
(docs/M2_4_PRODUCTION_INTERFACE.md section 3; docs/M2_4_PRODUCTION_INCREMENT_1.md).

Origin: the template block below (``SPEC`` to ``mock_polyphase_n03_branch_order_reversed``) is MOVED, unchanged, from
``tests/analytic/m2_4_mock_converters.py`` (round 4), itself the round-3 templates of
``tests/analytic/test_reference_kernels_validation.py``. Bitwise identity with the frozen round-3 templates is tested
in ``tests/analytic/test_m2_4_production_increment_1.py``. The fixture module stays in place (round-3/4 evidence).

Fixture contract (every function):
* direct time-domain sums in float64 with plain loops, in a fixed summation order (``SPEC``);
* NumPy and the standard library only: no FFT, no SciPy, no import of ``dsp_lab`` (enforced by a test);
* periodic steady state: the input x is one period and x[k] means x[k mod N] (no start-up transient);
* time origin C15: output sample n sits at input time n M / L; t = 0 is input sample 0;
* prototype indexing: taps h[j] on high-rate indices j0 .. j0 + len(h) - 1; raw gain L (no 1/L in the taps).

Three registries keep the fixture classes apart (Heritage DSP Protection Policy):
* ``TEMPLATES``: correct converters (their behaviour is their declared kernel);
* ``DEFECTS``: named mutations N01-N11 of a template (implementation errors);
* ``HERITAGE``: characteristic fixtures H01-H05 (documented vintage playback models). A heritage fixture is NOT a
  defect: it is a correct implementation of its declared kernel, and no code here or in ``analysis`` classes it as
  defective. No historical hardware claim is made.
No random numbers are used anywhere in this module.
"""

from __future__ import annotations

import math
from fractions import Fraction as F
from typing import Callable

import numpy as np

U = 2.0 ** -53

#: Specification of every template: equation, summation order, arithmetic, a-priori bound (eps_abs_measurement).
SPEC: dict[str, dict[str, str]] = {
    "tone_input": {
        "equation": "x[k] = sum_t A_t cos(2 pi ((c_t k) mod N_in) / N_in + phi_t), k = 0..N_in-1",
        "order": "tones in declaration order",
        "arithmetic": "float64; phase reduced exactly in integers before the float division",
        "bound": "|x_hat - x| <= gamma_{T+16} S_x, S_x = sum_t |A_t| (cos within 4 ulp, as kernels.FLOATING_POINT_MODEL)",
    },
    "mock_fd": {
        "equation": "y[n] = sum_{k=0}^{len(h)-1} h[k] x[(n - k) mod N] (circular FIR, L = M = 1)",
        "order": "k ascending",
        "arithmetic": "float64, one product and one addition per term",
        "bound": "gamma_{len(h)+T+16} sum|h| S_x",
    },
    "mock_polyphase": {
        "equation": "y[n] = sum_k x[k mod N] h[n M - k L - j0] over the k with a tap (L/M polyphase, periodic)",
        "order": "k ascending from ceil((n M - j0 - len(h) + 1)/L) to floor((n M - j0)/L)",
        "arithmetic": "float64, one product and one addition per term",
        "bound": "gamma_{len(h)+T+16} G S_x, G = max_r sum_{j = r mod L} |h[j]| (largest branch sum)",
    },
    "mock_playback": {
        "equation": "y[n] = sum_m x[m mod N] k(n P / Q - m), read increment rho = P/Q input samples per output "
                    "sample (L = Q, M = P)",
        "order": "m ascending from floor(t) - support to floor(t) + support + 1",
        "arithmetic": "kernel argument exact (Fraction), kernel value correctly rounded, float64 accumulation",
        "bound": "gamma_{2 support + T + 18} max_t sum_m |k(t - m)| S_x",
    },
}


def tone_input(n_in: int, tones: list[tuple[int, float, float]]) -> np.ndarray:
    """x[k] = sum_t A_t cos(2 pi c_t k / N_in + phi_t), the phase (c_t k mod N_in)/N_in reduced exactly."""
    k = np.arange(n_in, dtype=np.int64)
    x = np.zeros(n_in)
    for c, a, phi in tones:
        x += a * np.cos(2.0 * np.pi * (np.mod(c * k, n_in) / n_in) + phi)
    return x


def mock_fd(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Circular FIR: y[n] = sum_k h[k] x[(n - k) mod N] (periodic steady state), plain loops."""
    n_x = x.size
    y = np.zeros(n_x)
    for n in range(n_x):
        acc = 0.0
        for k in range(h.size):
            acc += h[k] * x[(n - k) % n_x]
        y[n] = acc
    return y


def mock_polyphase(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int) -> np.ndarray:
    """Periodic polyphase converter: y[n] = sum_k x[k mod N] h[nM - kL - j0] over the k with a tap, plain loops."""
    n_x = x.size
    y = np.zeros(n_out)
    for n in range(n_out):
        k_hi = (n * M - j0) // L
        k_lo = -((-(n * M - j0 - h.size + 1)) // L)
        acc = 0.0
        for k in range(k_lo, k_hi + 1):
            acc += x[k % n_x] * h[n * M - k * L - j0]
        y[n] = acc
    return y


def linear_exact(t: F) -> F:
    return max(F(0), 1 - abs(t))


def keys_exact(t: F, a: F) -> F:
    """Keys (1981) cubic kernel in exact rationals (written here, independently of reference/kernels)."""
    s = abs(t)
    if s <= 1:
        return (a + 2) * s ** 3 - (a + 3) * s ** 2 + 1
    if s < 2:
        return a * s ** 3 - 5 * a * s ** 2 + 8 * a * s - 4 * a
    return F(0)


def mock_playback(x: np.ndarray, kernel: Callable[[F], F], support: int, P: int, Q: int, n_out: int) -> np.ndarray:
    """Table playback at read increment rho = P/Q input samples per output sample:
    y[n] = sum_m x[m mod N] k(nP/Q - m), the kernel argument exact and the kernel value correctly rounded."""
    n_x = x.size
    y = np.zeros(n_out)
    for n in range(n_out):
        t = F(n * P, Q)
        acc = 0.0
        for m in range(math.floor(t) - support, math.floor(t) + support + 2):
            w = kernel(t - m)
            if w:
                acc += x[m % n_x] * float(w)
        y[n] = acc
    return y


# ===================================================================================== a-priori device bound

def _gamma(k: int) -> float:
    return k * U / (1.0 - k * U)


def device_rounding_bound(template: str, taps: np.ndarray, L: int, j0: int, tones) -> float:
    """eps_abs contribution of the device output (SPEC[template]["bound"]); the round-3 ``eps_abs`` construction.
    Units: the amplitude unit of x (peak). For ``mock_fd`` pass L = 1 and j0 = 0."""
    s_x = sum(abs(a) for _, a, _ in tones)
    h = np.abs(np.asarray(taps, dtype=np.float64))
    branch = max(math.fsum(h[(np.arange(h.size) + j0) % L == r]) for r in range(L))
    return _gamma(h.size + len(tones) + 16) * branch * s_x


# ===================================================================================== named defect (fixture test)

def mock_polyphase_n03_branch_order_reversed(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int,
                                            n_out: int) -> np.ndarray:
    """LAB-RS-N03 template: the polyphase branch r is read as branch (L - 1 - r) (branches in the wrong order)."""
    hp = np.empty_like(h)
    idx = np.arange(h.size) + j0
    for r in range(L):
        src = np.flatnonzero(idx % L == (L - 1 - r) % L)
        dst = np.flatnonzero(idx % L == r)
        m = min(src.size, dst.size)
        hp[dst] = 0.0
        hp[dst[:m]] = h[src[:m]]
    return mock_polyphase(x, hp, j0, L, M, n_out)


# ===================================================================================== added templates (increment 1)

def hold_exact(t: F) -> F:
    """Zero-order-hold kernel for ``mock_playback`` (support 0 or more): k(t) = 1 for 0 <= t < 1, else 0, so that
    y[n] = x[floor(n P / Q)] (the sample at or before the read position)."""
    return F(1) if 0 <= t < 1 else F(0)


def hold_prototype(L: int) -> tuple[np.ndarray, int]:
    """Declared polyphase prototype of a hold by L: (ones(L), j0 = 0); raw DC gain L. With ``mock_polyphase`` and
    M = 1 it repeats every input sample L times; with M = P it is drop-sample playback at rho = P / L."""
    if int(L) < 1:
        raise ValueError("L must be >= 1")
    return np.ones(int(L), dtype=np.float64), 0


def linear_prototype(L: int) -> tuple[np.ndarray, int]:
    """Declared polyphase prototype of linear interpolation by L: h[j] = (L - |j|) / L for j = -(L-1) .. L-1
    (each tap the correctly rounded rational), j0 = -(L - 1); raw DC gain L."""
    if int(L) < 1:
        raise ValueError("L must be >= 1")
    L = int(L)
    return np.array([float(F(L - abs(j), L)) for j in range(-(L - 1), L)], dtype=np.float64), -(L - 1)


SPEC["hold_prototype"] = {
    "equation": "h[j] = 1, j = 0..L-1 (j0 = 0)", "order": "n/a (declaration)", "arithmetic": "exact",
    "bound": "0 (exact taps)"}
SPEC["linear_prototype"] = {
    "equation": "h[j] = (L - |j|)/L, j = -(L-1)..L-1 (j0 = -(L-1))", "order": "n/a (declaration)",
    "arithmetic": "exact rational, correctly rounded once", "bound": "u |h[j]| per tap"}


# ===================================================================================== defects N01-N11 (increment 1)
# Each is a named mutation of a template. Written in increment 1: N01, N03 (above), N04, N05, N06, N09, N11.

def mock_zero_stuff(x: np.ndarray, L: int) -> np.ndarray:
    """LAB-RS-N01: interpolation by L with NO anti-imaging filter (the prototype is the single tap [1] at j0 = 0):
    y[nL] = x[n], every other output sample 0. Every image of a tone A is at A/L, exactly."""
    x = np.asarray(x, dtype=np.float64)
    return mock_polyphase(x, np.array([1.0]), 0, int(L), 1, x.size * int(L))


def mock_polyphase_gain(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int,
                        gain: float) -> np.ndarray:
    """LAB-RS-N04: gain normalisation error; the taps are multiplied by ``gain`` (1/L or L for the documented
    defect) before the template runs. Level error 20 log10(gain) dB on every line."""
    return mock_polyphase(x, np.asarray(h, dtype=np.float64) * float(gain), j0, L, M, n_out)


def mock_decimate_no_filter(x: np.ndarray, M: int) -> np.ndarray:
    """LAB-RS-N05: decimation by M with NO anti-alias filter: y[n] = x[nM] (prototype [1], L = 1). Every input
    tone above fs_out / 2 aliases at its full level."""
    x = np.asarray(x, dtype=np.float64)
    if x.size % int(M):
        raise ValueError("the input period must be a multiple of M")
    return mock_polyphase(x, np.array([1.0]), 0, 1, int(M), x.size // int(M))


def mock_polyphase_perturbed_tap(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int,
                                 tap_index: int, delta: float) -> np.ndarray:
    """LAB-RS-N06: one prototype tap multiplied by (1 + delta); ``tap_index`` counts from the first tap (0-based,
    high-rate index j0 + tap_index)."""
    hp = np.array(h, dtype=np.float64, copy=True)
    hp[int(tap_index)] = hp[int(tap_index)] * (1.0 + float(delta))
    return mock_polyphase(x, hp, j0, L, M, n_out)


def mock_polyphase_fixed_point(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int,
                               bits: int) -> np.ndarray:
    """LAB-RS-N09: fixed-point rounding inside the converter: every output sample of the template is rounded to
    the grid 2^-(bits-1) (round half to even, no dither, no saturation). The error is a deterministic function of
    the signal, so it appears as lines that the linear L/M map does not explain."""
    q = 2.0 ** (int(bits) - 1)
    return np.rint(mock_polyphase(x, h, j0, L, M, n_out) * q) / q


def mock_drop_samples(y: np.ndarray, every: int) -> np.ndarray:
    """LAB-RS-N11: every ``every``-th output sample (indices every-1, 2 every-1, ...) is dropped, so the output
    length is inconsistent with L/M."""
    y = np.asarray(y, dtype=np.float64)
    keep = (np.arange(y.size) + 1) % int(every) != 0
    return y[keep].copy()


# ===================================================================================== heritage H01-H05 (increment 1)
# Characteristic fixtures: documented playback models (plan R13). They are correct implementations of their declared
# kernels and are kept apart from DEFECTS. Written in increment 1: H02, H03.

def heritage_drop_sample_playback(x: np.ndarray, P: int, Q: int, n_out: int) -> np.ndarray:
    """LAB-RS-H02: drop-sample (nearest-earlier-sample) table playback at read increment rho = P / Q input samples
    per output sample: y[n] = x[floor(n P / Q) mod N]. Declared kernel: hold (``hold_prototype(Q)``, L = Q, M = P)."""
    return mock_playback(x, hold_exact, 0, P, Q, n_out)


def heritage_linear_playback(x: np.ndarray, P: int, Q: int, n_out: int) -> np.ndarray:
    """LAB-RS-H03: linear-interpolation table playback at rho = P / Q. Declared kernel: triangle
    (``linear_prototype(Q)``, L = Q, M = P)."""
    return mock_playback(x, linear_exact, 1, P, Q, n_out)


# ===================================================================================== registries

#: Correct converters and declarations.
TEMPLATES: dict[str, Callable] = {
    "tone_input": tone_input, "mock_fd": mock_fd, "mock_polyphase": mock_polyphase, "mock_playback": mock_playback,
    "hold_prototype": hold_prototype, "linear_prototype": linear_prototype,
}

#: Named defects (implementation errors), by LAB-RS identifier.
DEFECTS: dict[str, Callable] = {
    "N01": mock_zero_stuff,
    "N03": mock_polyphase_n03_branch_order_reversed,
    "N04": mock_polyphase_gain,
    "N05": mock_decimate_no_filter,
    "N06": mock_polyphase_perturbed_tap,
    "N09": mock_polyphase_fixed_point,
    "N11": mock_drop_samples,
}

#: Characteristic (heritage) fixtures, by LAB-RS identifier. Never a member of DEFECTS.
HERITAGE: dict[str, Callable] = {
    "H02": heritage_drop_sample_playback,
    "H03": heritage_linear_playback,
}


# ===================================================================================== increment 2: single-rate fixtures
# docs/M2_4_PRODUCTION_INCREMENT_2.md. Templates: mock_thiran (stable D), mock_farrow, mock_round_trip.
# Defects: N02, N07, N08, N10. Heritage: H01, H04, H05. Device bounds: section 4 (T3) of that note.

def thiran_coefficients_fixture(N: int, D) -> tuple[F, ...]:
    """Denominator a_0..a_N of the order-N Thiran all-pass in exact rationals (written here, independently of
    reference/kernels): a_k = (-1)^k C(N, k) prod_{n=0}^{N} (D - N + n) / (D - N + k + n). A float D is taken
    exactly. No stability check: a device does not know whether its delay is admissible."""
    N, D = int(N), F(D)
    out = [F(1)]
    for k in range(1, N + 1):
        p = F(1)
        for n in range(N + 1):
            p *= (D - N + n) / (D - N + k + n)
        out.append((-1) ** k * math.comb(N, k) * p)
    return tuple(out)


def mock_thiran(x: np.ndarray, N: int, D) -> np.ndarray:
    """Thiran all-pass fractional delay, direct form, zero initial state (NOT periodic steady state: the caller
    tiles warm-up periods): y[n] = sum_{k=0}^{N} a_{N-k} x[n-k] - sum_{k=1}^{N} a_k y[n-k], coefficients the
    correctly rounded exact rationals, k ascending, the feed-forward sum first."""
    a = [float(c) for c in thiran_coefficients_fixture(N, D)]
    N = int(N)
    x = np.asarray(x, dtype=np.float64)
    y = np.zeros(x.size)
    with np.errstate(over="ignore", invalid="ignore"):
        for n in range(x.size):
            acc = 0.0
            for k in range(min(N, n) + 1):
                acc += a[N - k] * x[n - k]
            for k in range(1, min(N, n) + 1):
                acc -= a[k] * y[n - k]
            y[n] = acc
    return y


def thiran_inverse_denominator_response(N: int, D, n: int) -> np.ndarray:
    """First n samples of the impulse response g of 1/A(z) (the recursion alone), binary64."""
    a = [float(c) for c in thiran_coefficients_fixture(N, D)]
    g = np.zeros(int(n))
    for i in range(int(n)):
        acc = 1.0 if i == 0 else 0.0
        for k in range(1, min(int(N), i) + 1):
            acc -= a[k] * g[i - k]
        g[i] = acc
    return g


def thiran_device_bound(N: int, D, tones_count: int, peak: float, start: int, n_max: int = 1 << 16) -> dict:
    """Declared-arithmetic bound of ``mock_thiran`` (note, T3): rounding e = S_A gamma (sum|b| + sum|a|) peak /
    (1 - S_A gamma sum|a|), gamma = gamma_{2N+T+18}, and the start-up transient after ``start`` samples,
    peak sum|b| sum_{n >= start} |g[n]|. S_A = sum|g| is a CONVERGED SUM (64 consecutive terms below 2^-60 of the
    running sum), not a certificate: the bound is first-order and provisional. ``peak`` >= max(|x|, |y|)."""
    a = [abs(float(c)) for c in thiran_coefficients_fixture(N, D)]
    g = np.abs(thiran_inverse_denominator_response(N, D, n_max))
    run, quiet, stop = 0.0, 0, None
    for i, v in enumerate(g):
        run += v
        quiet = quiet + 1 if v <= run * 2.0 ** -60 else 0
        if quiet >= 64:
            stop = i
            break
    if stop is None or not math.isfinite(run):
        return {"converged": False, "rounding": math.inf, "transient": math.inf, "s_a": math.inf}
    gam = _gamma(2 * int(N) + int(tones_count) + 18)
    sa, sb = math.fsum(a[1:]), math.fsum(a)
    den = 1.0 - run * gam * sa
    tail = float(np.sum(g[min(int(start), g.size):stop + 1])) if start <= stop else 0.0
    return {"converged": True, "s_a": run, "terms": stop + 1,
            "rounding": run * gam * (sb + sa) * float(peak) / den, "transient": float(peak) * sb * tail}


def farrow_matrix_fixture(N: int) -> list[list[F]]:
    """C[k][p], exact: the Lagrange coefficient h_k(D) = prod_{m != k} (D - m)/(k - m) = sum_p C[k][p] d^p in the
    centred variable d = D - N/2 (written here, independently of reference/kernels)."""
    N = int(N)
    C = []
    for k in range(N + 1):
        poly = [F(1)]
        for m in range(N + 1):
            if m == k:
                continue
            c0, sc = F(N, 2) - m, F(1, k - m)                    # (d + N/2 - m) / (k - m)
            nxt = [F(0)] * (len(poly) + 1)
            for p, v in enumerate(poly):
                nxt[p] += v * c0 * sc
                nxt[p + 1] += v * sc
            poly = nxt
        C.append(poly)
    return C


def mock_farrow(x: np.ndarray, delays, N: int, coefficient_error: tuple[int, int, float] | None = None
                ) -> np.ndarray:
    """Farrow-structure Lagrange fractional delay, periodic steady state: y[i] = sum_p d_i^p v_p[i],
    v_p[i] = sum_k C[k][p] x[(i - k) mod n], d_i = D_i - N/2, Horner in d_i from p = N down; k ascending.
    ``delays``: a scalar (constant delay) or one value per output sample, in samples from tap 0.
    ``coefficient_error`` = (k, p, delta) multiplies C[k][p] by (1 + delta) (LAB-RS-N08); None is the template."""
    N = int(N)
    C = [[float(v) for v in row] for row in farrow_matrix_fixture(N)]
    if coefficient_error is not None:
        k, p, delta = coefficient_error
        C[int(k)][int(p)] = C[int(k)][int(p)] * (1.0 + float(delta))
    x = np.asarray(x, dtype=np.float64)
    n_x = x.size
    D = np.broadcast_to(np.asarray(delays, dtype=np.float64), (n_x,))
    y = np.zeros(n_x)
    for i in range(n_x):
        d = D[i] - N / 2.0
        acc = 0.0
        for p in range(N, -1, -1):
            v = 0.0
            for k in range(N + 1):
                v += C[k][p] * x[(i - k) % n_x]
            acc = acc * d + v
        y[i] = acc
    return y


def farrow_device_bound(N: int, D: float, tones) -> float:
    """Declared-arithmetic bound of ``mock_farrow`` at a constant delay (note, T3):
    gamma_{3N+T+20} sum_p |d|^p sum_k |C[k][p]| S_x."""
    N = int(N)
    C = farrow_matrix_fixture(N)
    d = abs(F(float(D)) - F(N, 2))
    amp = sum((d ** p * sum(abs(C[k][p]) for k in range(N + 1)) for p in range(N + 1)), F(0))
    s_x = sum(abs(a) for _, a, _ in tones)
    return _gamma(3 * N + len(tones) + 20) * float(amp) * (1.0 + 4.0 * U) * s_x


def mock_farrow_n08(x: np.ndarray, delays, N: int, k: int, p: int, delta: float) -> np.ndarray:
    """LAB-RS-N08: Farrow structure with one wrong coefficient, C[k][p] (1 + delta)."""
    return mock_farrow(x, delays, N, (k, p, delta))


def mock_thiran_n07(x: np.ndarray, N: int, D) -> np.ndarray:
    """LAB-RS-N07: Thiran all-pass with a delay below the admissible range (D < N - 1, exact): unstable."""
    if not F(D) < int(N) - 1:
        raise ValueError("N07 is the Thiran all-pass with D < N - 1")
    return mock_thiran(x, N, D)


def mock_round_trip(x: np.ndarray, h: np.ndarray, g: np.ndarray, L: int, h_j0: int = 0, g_j0: int = 0
                    ) -> np.ndarray:
    """Round trip up L, h, g, down L in periodic steady state, as two ``mock_polyphase`` stages:
    v = polyphase(x, h, h_j0, L, 1), y = polyphase(v, g, g_j0, 1, L). Output at the input rate, not compensated."""
    x = np.asarray(x, dtype=np.float64)
    L = int(L)
    v = mock_polyphase(x, np.asarray(h, dtype=np.float64), int(h_j0), L, 1, x.size * L)
    return mock_polyphase(v, np.asarray(g, dtype=np.float64), int(g_j0), 1, L, x.size)


def round_trip_device_bound(h: np.ndarray, g: np.ndarray, L: int, h_j0: int, tones) -> float:
    """Declared-arithmetic bound of ``mock_round_trip``: stage 2 rounding on a signal bounded by G_h S_x, plus the
    stage 1 error amplified by sum|g|: (gamma_{len g + T + 16} + gamma_{len h + T + 16}(1 + ...)) sum|g| G_h S_x."""
    ha, ga = np.abs(np.asarray(h, dtype=np.float64)), np.abs(np.asarray(g, dtype=np.float64))
    s_x = sum(abs(a) for _, a, _ in tones)
    branch = max(math.fsum(ha[(np.arange(ha.size) + h_j0) % L == r]) for r in range(L))
    sg = math.fsum(ga)
    g1, g2 = _gamma(ha.size + len(tones) + 16), _gamma(ga.size + len(tones) + 16)
    return (g1 + g2 * (1.0 + g1)) * sg * branch * s_x


def round_trip_integer_compensation_samples(len_h: int, len_g: int, L: int, h_j0: int = 0, g_j0: int = 0) -> int:
    """The whole-sample compensation of the N02 device: floor(tau + 1/2), tau = (m_first + m_last)/2 the centre of
    the round-trip taps (input samples)."""
    s = int(h_j0) + int(g_j0)
    e = s + int(len_h) + int(len_g) - 2
    m_first, m_last = -((-s) // int(L)), e // int(L)
    return (m_first + m_last + 1) // 2


def mock_round_trip_integer_compensation(x: np.ndarray, h: np.ndarray, g: np.ndarray, L: int, h_j0: int = 0,
                                         g_j0: int = 0) -> np.ndarray:
    """LAB-RS-N02: the round trip with its latency compensated by a WHOLE number of samples
    (z[n] = wet[n + floor(tau + 1/2)], periodic). Correct when tau is an integer; when the round trip has a
    half-sample latency the output is misaligned by half a sample against the dry signal."""
    wet = mock_round_trip(x, h, g, L, h_j0, g_j0)
    d = round_trip_integer_compensation_samples(len(h), len(g), L, h_j0, g_j0)
    return np.roll(wet, -d)


def mock_playback_jitter(x: np.ndarray, kernel: Callable[[F], F], support: int, P: int, Q: int, n_out: int,
                         weyl_step: F, amplitude: F) -> np.ndarray:
    """LAB-RS-N10: table playback whose read position carries a deterministic jitter (a Weyl sequence, no seed):
    t_n = n P / Q + amplitude (frac(n weyl_step) - 1/2), exact rationals; otherwise ``mock_playback``."""
    n_x = x.size
    y = np.zeros(n_out)
    step, amp = F(weyl_step), F(amplitude)
    for n in range(n_out):
        w = n * step
        t = F(n * P, Q) + amp * (w - math.floor(w) - F(1, 2))
        acc = 0.0
        for m in range(math.floor(t) - support, math.floor(t) + support + 2):
            kv = kernel(t - m)
            if kv:
                acc += x[m % n_x] * float(kv)
        y[n] = acc
    return y


def heritage_hold_reconstruction(x: np.ndarray, L: int) -> np.ndarray:
    """LAB-RS-H01: hold reconstruction (no anti-imaging filter) by L: every input sample repeated L times.
    Declared kernel: ``hold_prototype(L)`` (L/1). The images are the characteristic of the model."""
    x = np.asarray(x, dtype=np.float64)
    h, j0 = hold_prototype(L)
    return mock_polyphase(x, h, j0, int(L), 1, x.size * int(L))


def heritage_hold_reconstruction_capture(x: np.ndarray, L: int) -> np.ndarray:
    """LAB-RS-H04: the H01 capture, to be characterised once and evaluated under two profiles (the evaluation is
    not part of ``analysis``). Identical to H01 by construction."""
    return heritage_hold_reconstruction(x, L)


def heritage_playback_bit_depth(x: np.ndarray, P: int, Q: int, n_out: int, bits: int) -> np.ndarray:
    """LAB-RS-H05: linear-interpolation table playback at rho = P / Q with a DECLARED output word length: every
    output sample rounded to the grid 2^-(bits-1) (round half to even). Declared model: the triangle kernel
    (``linear_prototype(Q)``) followed by that quantiser; |error| <= 2^-bits per sample."""
    q = 2.0 ** (int(bits) - 1)
    return np.rint(mock_playback(x, linear_exact, 1, P, Q, n_out) * q) / q


SPEC["mock_thiran"] = {
    "equation": "y[n] = sum_{k=0}^{N} a_{N-k} x[n-k] - sum_{k=1}^{N} a_k y[n-k], zero initial state",
    "order": "feed-forward k ascending, then feedback k ascending",
    "arithmetic": "float64; coefficients the correctly rounded exact rationals",
    "bound": "thiran_device_bound (first-order, S_A a converged sum: provisional)"}
SPEC["mock_farrow"] = {
    "equation": "y[i] = sum_p d_i^p sum_k C[k][p] x[(i-k) mod n], d_i = D_i - N/2",
    "order": "Horner from p = N; k ascending", "arithmetic": "float64; C the correctly rounded exact rationals",
    "bound": "gamma_{3N+T+20} sum_p |d|^p sum_k |C[k][p]| S_x (constant delay)"}
SPEC["mock_round_trip"] = {
    "equation": "y = polyphase(polyphase(x, h, L/1), g, 1/L)", "order": "as mock_polyphase, twice",
    "arithmetic": "float64", "bound": "round_trip_device_bound"}

TEMPLATES.update({"mock_thiran": mock_thiran, "mock_farrow": mock_farrow, "mock_round_trip": mock_round_trip})
DEFECTS.update({"N02": mock_round_trip_integer_compensation, "N07": mock_thiran_n07, "N08": mock_farrow_n08,
                "N10": mock_playback_jitter})
HERITAGE.update({"H01": heritage_hold_reconstruction, "H04": heritage_hold_reconstruction_capture,
                 "H05": heritage_playback_bit_depth})
