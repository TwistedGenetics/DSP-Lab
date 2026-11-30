"""Closed-form and direct-summation reference values.

INDEPENDENCE RULE: this module must not import ``dsp_lab.analysis``. Values
here are derived from the mathematics of the stimulus, or by deliberately
naive direct summation, so that an analyzer error cannot also corrupt its
own expected value.

Provenance of formulas:
* Finite geometric/trigonometric (Dirichlet) sums:
  sum_{n=0}^{N-1} cos(a n + b) = sin(N a / 2) / sin(a / 2) * cos(b + (N - 1) a / 2).
  Standard identity; see J. O. Smith, Mathematics of the DFT / Spectral Audio
  Signal Processing (CCRMA), "geometric series" and "Dirichlet kernel".
* Cosine-sum window sums for N > 2J:  sum w = N a_0,
  sum w^2 = N (a_0^2 + 1/2 sum_{j>=1} a_j^2), by orthogonality of
  cos(2 pi j n / N) over a full period.
* THD / THD+N ratios: definitions in docs/MEASUREMENT_MATHEMATICS.md.
"""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np

# --- literature window coefficients (kept separately from the analyzer copy) ---
# F. J. Harris, "On the use of windows for harmonic analysis with the discrete
# Fourier transform", Proc. IEEE 66(1), 1978: 4-term Blackman-Harris (-92 dB).
BLACKMAN_HARRIS_4_HARRIS_1978 = (0.35875, 0.48829, 0.14128, 0.01168)
HANN = (0.5, 0.5)
RECTANGULAR = (1.0,)


def dirichlet_cos_sum(a: float, b: float, n: int) -> float:
    """sum_{k=0}^{n-1} cos(a k + b) in closed form."""
    s = math.sin(a / 2.0)
    if abs(s) < 1e-12:
        # a is (numerically) a multiple of 2*pi: every term equals cos(b)
        return n * math.cos(b)
    return math.sin(n * a / 2.0) / s * math.cos(b + (n - 1) * a / 2.0)


def dirichlet_sin_sum(a: float, b: float, n: int) -> float:
    """sum_{k=0}^{n-1} sin(a k + b) in closed form."""
    return dirichlet_cos_sum(a, b - math.pi / 2.0, n)


def sine_mean_square(amplitude: float, frequency: float, fs: float, n: int,
                     phase: float = 0.0, dc: float = 0.0) -> float:
    """Exact mean of (A sin(w k + phi) + c)^2 over k = 0..n-1, w = 2 pi f / Fs."""
    w = 2.0 * math.pi * frequency / fs
    sum_sin2 = n / 2.0 - 0.5 * dirichlet_cos_sum(2.0 * w, 2.0 * phase, n)
    sum_sin = dirichlet_sin_sum(w, phase, n)
    total = amplitude * amplitude * sum_sin2 + 2.0 * amplitude * dc * sum_sin + n * dc * dc
    return total / n


def multitone_mean_square(frequencies: Sequence[float], amplitudes: Sequence[float],
                          phases: Sequence[float], fs: float, n: int, dc: float = 0.0) -> float:
    """Exact mean square of dc + sum_i A_i sin(w_i k + phi_i), including all cross terms:
    sin(x) sin(y) = [cos(x - y) - cos(x + y)] / 2."""
    w = [2.0 * math.pi * f / fs for f in frequencies]
    total = n * dc * dc
    for i in range(len(w)):
        total += 2.0 * dc * amplitudes[i] * dirichlet_sin_sum(w[i], phases[i], n)
        for j in range(len(w)):
            cross = 0.5 * (dirichlet_cos_sum(w[i] - w[j], phases[i] - phases[j], n)
                           - dirichlet_cos_sum(w[i] + w[j], phases[i] + phases[j], n))
            total += amplitudes[i] * amplitudes[j] * cross
    return total / n


def cosine_sum_window_sums(coefficients: Sequence[float], n: int) -> tuple[float, float]:
    """(sum w, sum w^2) for a periodic cosine-sum window, valid for n > 2J."""
    if n <= 2 * (len(coefficients) - 1):
        raise ValueError("closed form requires N > 2J")
    a0 = coefficients[0]
    s1 = n * a0
    s2 = n * (a0 * a0 + 0.5 * sum(c * c for c in coefficients[1:]))
    return s1, s2


def enbw_bins(coefficients: Sequence[float]) -> float:
    """Equivalent noise bandwidth in bins of a periodic cosine-sum window (N > 2J)."""
    a0 = coefficients[0]
    return (a0 * a0 + 0.5 * sum(c * c for c in coefficients[1:])) / (a0 * a0)


def direct_dft(x: Sequence[float]) -> np.ndarray:
    """Naive O(N^2) DFT X[k] = sum_n x[n] exp(-j 2 pi k n / N) with exact
    integer reduction of k*n mod N. Independent of any FFT algorithm."""
    x = np.asarray(x, dtype=np.float64)
    n = x.size
    idx = np.arange(n, dtype=np.int64)
    kn = np.outer(idx, idx) % n
    arg = 2.0 * np.pi * kn.astype(np.float64) / n
    return (np.cos(arg) @ x) - 1j * (np.sin(arg) @ x)


def dft_of_cosine(nu: float, n: int, k: int) -> complex:
    """Closed-form DFT bin k of x[m] = cos(2 pi nu m / N), nu in (possibly
    fractional) bins: X[k] = (D(nu - k) + D(-nu - k)) / 2 with
    D(v) = sum_m exp(j 2 pi v m / N) = exp(j pi v (N-1)/N) sin(pi v) / sin(pi v / N)."""
    def D(v: float) -> complex:
        s = math.sin(math.pi * v / n)
        if abs(s) < 1e-15:
            # v is a multiple of N: every term exp(j 2 pi (v/N) m) equals 1
            return complex(n, 0.0)
        mag = math.sin(math.pi * v) / s
        ph = math.pi * v * (n - 1) / n
        return complex(mag * math.cos(ph), mag * math.sin(ph))
    return 0.5 * (D(nu - k) + D(-nu - k))


def periodic_harmonic_amplitudes(x_one_period: Sequence[float], max_order: int) -> list[float]:
    """Peak amplitudes A_k, k = 1..max_order, of a sequence that is exactly
    periodic with P = len(x_one_period) samples, by direct projection:
    A_k = (2/P) |sum_n x[n] exp(-j 2 pi k n / P)|  (0 < k < P/2), summed with math.fsum."""
    x = [float(v) for v in x_one_period]
    p = len(x)
    out = []
    for k in range(1, max_order + 1):
        if not (0 < k < p / 2):
            raise ValueError(f"order {k} not strictly between 0 and P/2 = {p / 2}")
        re = math.fsum(x[m] * math.cos(2.0 * math.pi * ((k * m) % p) / p) for m in range(p))
        im = math.fsum(x[m] * math.sin(2.0 * math.pi * ((k * m) % p) / p) for m in range(p))
        out.append(2.0 / p * math.hypot(re, im))
    return out


def thd_ratio(amplitudes: Sequence[float]) -> float:
    """sqrt(sum_{k>=2} A_k^2) / A_1 for peak amplitudes A_1..A_K (in-band harmonics)."""
    return math.sqrt(math.fsum(a * a for a in amplitudes[1:])) / amplitudes[0]


def thdn_ratio_deterministic(fundamental_amplitude: float, other_in_band_amplitudes: Sequence[float],
                             in_band_noise_power: float = 0.0) -> float:
    """sqrt(sum_i A_i^2 / 2 + P_noise) / (A_1 / sqrt(2))."""
    p = math.fsum(a * a / 2.0 for a in other_in_band_amplitudes) + in_band_noise_power
    return math.sqrt(p) / (fundamental_amplitude / math.sqrt(2.0))


def white_noise_band_power(sigma: float, fs: float, f_lo: float, f_hi: float) -> float:
    """Expected power of white noise (variance sigma^2, flat to Fs/2) in [f_lo, f_hi]."""
    return sigma * sigma * (f_hi - f_lo) / (fs / 2.0)


def hann_band_power_relative_std(n: int, band_fraction: float) -> float:
    """Approximate relative standard deviation of Hann-window periodogram band
    power for Gaussian white noise: full band = sqrt(2 sum w^4) / sum w^2 =
    sqrt(2 * 35/128 * N) / (3N/8); scaled by 1/sqrt(band_fraction)."""
    full = math.sqrt(2.0 * 35.0 / 128.0 * n) / (3.0 * n / 8.0)
    return full / math.sqrt(band_fraction)


def cents(f: float, f_ref: float) -> float:
    return 1200.0 * math.log2(f / f_ref)


def sine_frequency_crlb_std_hz(amplitude: float, sigma: float, n: int, fs: float) -> float:
    """Cramer-Rao lower bound (std, Hz) for the frequency of a single real
    sinusoid in white Gaussian noise (Rife & Boorstyn 1974; Kay 1993):
    var(w) >= 12 / (eta N (N^2 - 1)) [rad/sample]^2 with eta = A^2 / (2 sigma^2),
    i.e. var(w) >= 24 sigma^2 / (A^2 N (N^2 - 1))."""
    var_w = 24.0 * sigma * sigma / (amplitude * amplitude * n * (n * n - 1.0))
    return math.sqrt(var_w) * fs / (2.0 * math.pi)


def weighted_sine_fit_frequency_std_hz(amplitude: float, frequency: float, phase: float, sigma: float,
                                       n: int, fs: float, weights: str = "hann") -> float:
    """Asymptotic standard deviation (Hz) of the frequency estimated by a
    weighted least-squares fit of c0 + a cos(w k) + b sin(w k) in white
    Gaussian noise of variance sigma^2 (sandwich covariance):
        Cov = (J^T W J)^-1 (J^T W^2 J) (J^T W J)^-1 sigma^2,
    J = d model / d(c0, a, b, w) at the true parameters. With W = I this is
    the Cramer-Rao bound of the four-parameter model. Hann weights here are
    computed independently as sin^2(pi k / N)."""
    k = np.arange(n, dtype=np.float64)
    w_rad = 2.0 * np.pi * frequency / fs
    a = amplitude * math.sin(phase)
    b = amplitude * math.cos(phase)
    th = w_rad * k
    J = np.column_stack([np.ones(n), np.cos(th), np.sin(th), k * (-a * np.sin(th) + b * np.cos(th))])
    if weights == "hann":
        W = np.sin(np.pi * k / n) ** 2
    elif weights == "none":
        W = np.ones(n)
    else:
        raise ValueError(weights)
    JW = J * W[:, None]
    M = J.T @ JW
    S = JW.T @ JW
    Minv = np.linalg.inv(M)
    cov = Minv @ S @ Minv * sigma * sigma
    return math.sqrt(cov[3, 3]) * fs / (2.0 * math.pi)
