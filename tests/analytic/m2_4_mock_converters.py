"""Specified test fixtures: M2.4 mock converters (round 4, checkpoint 18). NOT a test module (no ``test_`` prefix).

These are the round-3 test-local templates of ``tests/analytic/test_reference_kernels_validation.py`` (``tone_input``,
``mock_fd``, ``mock_polyphase``, ``linear_exact``, ``keys_exact``, ``mock_playback``), declared here as the
specified fixtures from which production ``signals/resamplers.py`` is to be created by MOVING this code (copy plus
the bitwise-equality test retargeted), never by importing ``dsp_lab.reference`` (docs/M2_4_PRODUCTION_INTERFACE.md
section 3). The round-3 file is frozen and keeps its own copies; ``test_m2_4_mock_converter_fixtures.py`` proves
that both copies give bitwise-identical outputs on every round-3 validation case.

Fixture contract (every function):
* direct time-domain sums in float64 with plain loops, in a fixed summation order (stated per function);
* no FFT, no SciPy, no import of ``dsp_lab`` (enforced by the fixture test);
* periodic steady state: the input x is one period and x[k] means x[k mod N] (no start-up transient);
* time origin C15: output sample n sits at input time n M / L; t = 0 is input sample 0;
* the a-priori rounding bound of each device output is ``device_rounding_bound`` (used as eps_abs_measurement,
  together with the line-read bound, in ``reference.multirate.per_line_check``).

Defective converters N01-N11 are specified (docs/M2_4_PRODUCTION_INTERFACE.md section 3.3) as named mutations of
these templates; only the ones needed by the fixture test are written here.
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
