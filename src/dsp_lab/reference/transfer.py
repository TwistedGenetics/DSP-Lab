"""Closed-form transfer-function references for M2.1 (frequency response,
phase, group delay and impulse response of known linear systems).

INDEPENDENCE RULE (as dsp_lab.reference.analytic): this module imports only
the standard library and NumPy. It must not import dsp_lab.analysis,
dsp_lab.runner, dsp_lab.signals or SciPy. Expected values are computed from
the mathematics of the system: by direct summation of the defining
polynomials, by pole-zero products, by first-order closed forms, or by
partial-fraction expansion. They are never computed by running the
time-domain recursion that the mock processors use.

Conventions: omega in rad/sample (omega = 2 pi f / Fs). A rational system is
H(z) = B(z)/A(z) with B(z) = sum_n b[n] z^-n and A(z) = sum_m a[m] z^-m, and
H(e^{jw}) is H evaluated on the unit circle. Group delay
tau(w) = -d arg H(e^{jw}) / dw in samples.

Provenance:
* Group delay of a polynomial C(z) = sum c[n] z^-n:
  tau_C(w) = Re{ sum n c[n] e^{-jwn} / sum c[n] e^{-jwn} }, and for B/A,
  tau = tau_B - tau_A (logarithmic derivative). J. O. Smith III,
  Introduction to Digital Filters, "Numerical Computation of Group Delay".
* First-order factor F(w) = 1 - c e^{-jw}: -d arg F/dw = -Re{c e^{-jw} / (1 - c e^{-jw})}
  (same logarithmic derivative applied to one factor). A pole factor
  contributes the negative of that.
* Partial fractions for distinct poles: H(z) = sum_j r_j / (1 - p_j z^-1)
  (+ direct terms when deg B >= deg A), r_j = R(p_j) / (a0 prod_{l != j} (1 - p_l / p_j)),
  h[n] = sum_j r_j p_j^n. Standard z-transform result.
"""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np


# --------------------------------------------------------------- grids

def rfft_omega(n_fft: int) -> np.ndarray:
    """rad/sample of the one-sided DFT bins k = 0..n_fft//2 (2 pi k / n_fft)."""
    k = np.arange(n_fft // 2 + 1, dtype=np.float64)
    return 2.0 * math.pi * k / float(n_fft)


# --------------------------------------------------------------- polynomials

def _taps(c: Sequence[float]) -> tuple[np.ndarray, np.ndarray]:
    c = np.asarray(c, dtype=np.float64)
    idx = np.nonzero(c)[0]
    return idx.astype(np.float64), c[idx]


def poly_response(c: Sequence[float], omega: np.ndarray) -> np.ndarray:
    """C(e^{jw}) = sum_n c[n] e^{-jwn} by direct summation over the non-zero taps."""
    n, v = _taps(c)
    w = np.asarray(omega, dtype=np.float64)
    if n.size == 0:
        return np.zeros(w.shape, dtype=np.complex128)
    return np.exp(-1j * np.outer(w, n)) @ v


def poly_ramp_response(c: Sequence[float], omega: np.ndarray) -> np.ndarray:
    """sum_n n c[n] e^{-jwn} (j times the derivative of C with respect to w)."""
    n, v = _taps(c)
    w = np.asarray(omega, dtype=np.float64)
    if n.size == 0:
        return np.zeros(w.shape, dtype=np.complex128)
    return np.exp(-1j * np.outer(w, n)) @ (n * v)


def rational_response(b: Sequence[float], a: Sequence[float], omega: np.ndarray) -> np.ndarray:
    return poly_response(b, omega) / poly_response(a, omega)


def rational_group_delay(b: Sequence[float], a: Sequence[float], omega: np.ndarray) -> np.ndarray:
    """tau = Re{B_ramp / B} - Re{A_ramp / A} samples. Undefined (inf/nan) where
    B or A vanishes on the unit circle."""
    with np.errstate(divide="ignore", invalid="ignore"):
        tb = np.real(poly_ramp_response(b, omega) / poly_response(b, omega))
        ta = np.real(poly_ramp_response(a, omega) / poly_response(a, omega))
    return tb - ta


# --------------------------------------------------------------- pole-zero form

def zpk_response(zeros: Sequence[complex], poles: Sequence[complex], gain: float, omega: np.ndarray,
                 delay: float = 0.0) -> np.ndarray:
    """g e^{-jw delay} prod_i (1 - z_i e^{-jw}) / prod_j (1 - p_j e^{-jw})."""
    e = np.exp(-1j * np.asarray(omega, dtype=np.float64))
    h = np.full(e.shape, complex(gain), dtype=np.complex128)
    for z in zeros:
        h = h * (1.0 - complex(z) * e)
    for p in poles:
        h = h / (1.0 - complex(p) * e)
    if delay:
        h = h * np.exp(-1j * np.asarray(omega, dtype=np.float64) * delay)
    return h


def zpk_group_delay(zeros: Sequence[complex], poles: Sequence[complex], omega: np.ndarray,
                    delay: float = 0.0) -> np.ndarray:
    """delay + sum over zeros of -Re{c e^{-jw}/(1 - c e^{-jw})} + sum over poles of +Re{...}."""
    e = np.exp(-1j * np.asarray(omega, dtype=np.float64))
    tau = np.full(e.shape, float(delay))
    with np.errstate(divide="ignore", invalid="ignore"):
        for z in zeros:
            q = complex(z) * e
            tau = tau - np.real(q / (1.0 - q))
        for p in poles:
            q = complex(p) * e
            tau = tau + np.real(q / (1.0 - q))
    return tau


def poly_from_roots(roots: Sequence[complex]) -> np.ndarray:
    """Coefficients c of prod_i (1 - r_i z^-1) = sum_n c[n] z^-n (real when the
    roots come in conjugate pairs; the imaginary residue is checked)."""
    c = np.array([1.0 + 0.0j])
    for r in roots:
        c = np.concatenate([c, [0.0]]) - complex(r) * np.concatenate([[0.0], c])
    if np.max(np.abs(c.imag), initial=0.0) > 1e-12 * max(1.0, float(np.max(np.abs(c.real)))):
        raise ValueError("roots are not closed under conjugation")
    return c.real.copy()


# --------------------------------------------------------------- impulse responses

POLE_SEPARATION_MIN = 1e-6

def rational_impulse_response(b: Sequence[float], a: Sequence[float], n: int,
                              poles: Sequence[complex] | None = None) -> np.ndarray:
    """h[0..n-1] of B(z)/A(z) by polynomial division in z^-1 (direct terms) and
    partial fractions over distinct poles: h[k] = q[k] + sum_j r_j p_j^k.

    ``poles`` may be given in closed form; otherwise they are the roots of A.
    Requires distinct poles inside the unit circle (stable system)."""
    b = np.asarray(b, dtype=np.float64)
    a = np.asarray(a, dtype=np.float64)
    a0 = a[0]
    m = a.size - 1
    if m == 0:
        h = np.zeros(n)
        h[: min(n, b.size)] = b[:n] / a0
        return h
    p = np.asarray(np.roots(a) if poles is None else poles, dtype=np.complex128)
    if p.size != m:
        raise ValueError(f"expected {m} poles, got {p.size}")
    if np.any(np.abs(p) >= 1.0):
        raise ValueError("unstable or marginal pole")
    # A root finder splits an m-fold root by ~eps^(1/m) (about 1.5e-8 for a double root; LAPACK
    # implementations differ, e.g. Accelerate on macOS vs OpenBLAS: finding F2), and residues grow
    # as 1/separation. Poles closer than 1e-6 are therefore treated as repeated and refused.
    d = np.abs(p[:, None] - p[None, :]) + np.eye(m)
    if np.min(d) < POLE_SEPARATION_MIN:
        raise ValueError("repeated (or numerically near-repeated) poles are not supported by this reference")
    # polynomial division in z^-1: B = Q A + R with len(R) <= m
    rem = b.copy()
    q = np.zeros(max(b.size - m, 0))
    for k in range(q.size):
        q[k] = rem[k] / a0
        rem[k: k + m + 1] -= q[k] * a
    r_poly = rem[q.size:] if q.size else rem
    r_poly = r_poly[:m] if r_poly.size > m else r_poly
    shift = q.size  # R(z) z^-shift in the original indexing
    res = []
    for j in range(m):
        pj = p[j]
        num = np.sum(r_poly * pj ** (-np.arange(r_poly.size, dtype=np.float64)))
        den = a0 * np.prod([1.0 - p[l] / pj for l in range(m) if l != j])
        res.append(num / den)
    k_idx = np.arange(n, dtype=np.float64)
    h = np.zeros(n, dtype=np.complex128)
    for rj, pj in zip(res, p):
        h = h + rj * pj ** k_idx
    if shift:
        # remainder terms were R(z) z^-shift: shift the modal part
        h = np.concatenate([np.zeros(shift), h[: n - shift]]) if n > shift else np.zeros(n)
        h[: min(n, q.size)] += q[: min(n, q.size)]
    hr = h.real.copy()
    if np.max(np.abs(h.imag), initial=0.0) > 1e-9 * max(1.0, float(np.max(np.abs(hr), initial=0.0))):
        raise ValueError("impulse response is not real: poles not closed under conjugation")
    return hr


# --------------------------------------------------------------- first-order closed forms

def onepole_lowpass_response(a: float, omega: np.ndarray) -> np.ndarray:
    """y[n] = (1-a) x[n] + a y[n-1]:  H = (1-a) / (1 - a e^{-jw})."""
    return (1.0 - a) / (1.0 - a * np.exp(-1j * np.asarray(omega, dtype=np.float64)))


def onepole_lowpass_group_delay(a: float, omega: np.ndarray) -> np.ndarray:
    c = np.cos(np.asarray(omega, dtype=np.float64))
    return (a * c - a * a) / (1.0 - 2.0 * a * c + a * a)


def onepole_lowpass_impulse_response(a: float, n: int) -> np.ndarray:
    return (1.0 - a) * a ** np.arange(n, dtype=np.float64)


def onepole_highpass_response(a: float, omega: np.ndarray) -> np.ndarray:
    """y[n] = ((1+a)/2)(x[n] - x[n-1]) + a y[n-1]:  H = ((1+a)/2)(1 - e^{-jw}) / (1 - a e^{-jw}).
    Unity gain at Nyquist, zero at DC."""
    e = np.exp(-1j * np.asarray(omega, dtype=np.float64))
    return 0.5 * (1.0 + a) * (1.0 - e) / (1.0 - a * e)


def onepole_highpass_group_delay(a: float, omega: np.ndarray) -> np.ndarray:
    """The unit-circle zero at DC contributes exactly 1/2 sample for w != 0
    (-Re{e^{-jw}/(1 - e^{-jw})} = 1/2); the pole adds the low-pass term."""
    return 0.5 + onepole_lowpass_group_delay(a, omega)


def onepole_highpass_impulse_response(a: float, n: int) -> np.ndarray:
    h = np.empty(n)
    h[0] = 0.5 * (1.0 + a)
    if n > 1:
        h[1:] = 0.5 * (1.0 + a) * (a - 1.0) * a ** np.arange(0, n - 1, dtype=np.float64)
    return h


def allpass1_group_delay(a: float, omega: np.ndarray) -> np.ndarray:
    """H = (a + e^{-jw}) / (1 + a e^{-jw}):  tau = (1 - a^2) / (1 + 2 a cos w + a^2)."""
    c = np.cos(np.asarray(omega, dtype=np.float64))
    return (1.0 - a * a) / (1.0 + 2.0 * a * c + a * a)


# --------------------------------------------------------------- delays and echoes

def delay_response(d: float, omega: np.ndarray) -> np.ndarray:
    """Ideal (band-limited) delay of d samples: e^{-jwd}; tau = d."""
    return np.exp(-1j * np.asarray(omega, dtype=np.float64) * float(d))


def echo_coefficients(echoes: Sequence[tuple[int, float]], direct: float = 1.0) -> np.ndarray:
    """b for y = direct x + sum_i g_i x[n - D_i]."""
    length = max([0] + [int(dly) for dly, _ in echoes]) + 1
    b = np.zeros(length)
    b[0] = direct
    for dly, g in echoes:
        b[int(dly)] += float(g)
    return b


def feedback_comb_impulse_response(delay: int, g: float, n: int) -> np.ndarray:
    """y = x + g y[n-D]:  h[mD] = g^m, zero elsewhere."""
    h = np.zeros(n)
    m = np.arange(0, (n - 1) // delay + 1)
    h[m * delay] = float(g) ** m
    return h


# --------------------------------------------------------------- RBJ cookbook (W3C Note 2021)

def rbj_biquad(kind: str, f0: float, fs: float, q: float, gain_db: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Coefficients (b, a), normalised to a[0] = 1, from the Audio EQ Cookbook
    formulas (R. Bristow-Johnson, W3C Working Group Note, 8 June 2021). These
    formulas DEFINE the fixtures; the reference then evaluates the resulting
    coefficients by direct summation and by the closed-form poles below."""
    w0 = 2.0 * math.pi * f0 / fs
    cw, sw = math.cos(w0), math.sin(w0)
    alpha = sw / (2.0 * q)
    A = 10.0 ** (gain_db / 40.0)
    if kind == "lowpass":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "highpass":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "bandpass":  # constant 0 dB peak gain
        b = [alpha, 0.0, -alpha]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "notch":
        b = [1.0, -2 * cw, 1.0]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "peaking":
        b = [1 + alpha * A, -2 * cw, 1 - alpha * A]
        a = [1 + alpha / A, -2 * cw, 1 - alpha / A]
    else:
        raise ValueError(kind)
    a0 = a[0]
    return np.array(b) / a0, np.array(a) / a0


def quadratic_roots(c: Sequence[float]) -> np.ndarray:
    """Roots p of c0 + c1 z^-1 + c2 z^-2 = 0 (i.e. c0 p^2 + c1 p + c2 = 0), closed form."""
    c0, c1, c2 = (complex(v) for v in c)
    disc = np.sqrt(c1 * c1 - 4.0 * c0 * c2 + 0j)
    return np.array([(-c1 + disc) / (2.0 * c0), (-c1 - disc) / (2.0 * c0)])
