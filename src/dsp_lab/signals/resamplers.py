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
