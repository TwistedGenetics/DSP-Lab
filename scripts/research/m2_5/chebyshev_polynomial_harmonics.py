#!/usr/bin/env python3
"""M2.5 verification V1: harmonic amplitudes of a polynomial nonlinearity driven by a sinusoid (Chebyshev expansion).

Claim (plan section N3.1). For g(x) = sum_n a_n x^n and x = A cos(theta + phi),
    cos^n(u) = 2^-n sum_{j=0..n} C(n, j) cos((n - 2j) u)            (binomial expansion of ((e^{ju}+e^{-ju})/2)^n)
so g(A cos u) = sum_k b_k cos(k u) with, for k >= 1,
    b_k = sum_{n >= k, n - k even} a_n A^n 2^{1-n} C(n, (n - k)/2),     and the DC term b_0 = sum_{n even} a_n A^n 2^-n C(n, n/2).
The cosine-phase complex amplitude (contract C3) of harmonic k is c_k = b_k e^{j k phi}. The expansion is finite (order
<= deg g) and exact; it is evaluated here in exact rational arithmetic (fractions.Fraction).

Checks:
 1. exact b_k against a direct (own-code, math.fsum) DFT of one period sampled at P > 2 deg g points, for several
    amplitudes, drive phases and polynomials (cubic, quintic, asymmetric with DC shift, the Chebyshev waveshaper T_5);
    numpy.fft.rfft as a third implementation;
 2. sine-phase conversion phi_sin = arg c + pi/2 (contract C3) for a sine drive;
 3. sampling condition: with P = 2 deg g samples per period the top harmonic lands on Nyquist and the DFT no longer
    recovers it (folding, owned by M2.3); P = 2 deg g + 1 is exact.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/chebyshev_polynomial_harmonics.py
"""
from __future__ import annotations

import math
import sys
from fractions import Fraction
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402  (sets thread environment before NumPy)

import numpy as np  # noqa: E402


def chebyshev_harmonics(coeffs: list[Fraction], amp: Fraction) -> list[Fraction]:
    """b_0..b_D (exact) of g(A cos u) = sum_k b_k cos(k u), g(x) = sum_n coeffs[n] x^n."""
    deg = len(coeffs) - 1
    b = [Fraction(0)] * (deg + 1)
    for n, a_n in enumerate(coeffs):
        if a_n == 0:
            continue
        scale = a_n * amp ** n
        for j in range(n + 1):
            k = abs(n - 2 * j)
            # cos^n = 2^-n sum_j C(n,j) cos((n-2j)u); terms j and n-j give the same |k|; k = 0 counted once.
            b[k] += scale * Fraction(comb(n, j), 2 ** n)
    return b


def poly_eval(coeffs, x):
    y = np.zeros_like(x)
    for a_n in reversed([float(c) for c in coeffs]):
        y = y * x + a_n
    return y


def chebyshev_T(n: int) -> list[Fraction]:
    """Power-basis coefficients of T_n (recurrence T_{n+1} = 2x T_n - T_{n-1}), exact."""
    t0, t1 = [Fraction(1)], [Fraction(0), Fraction(1)]
    if n == 0:
        return t0
    for _ in range(n - 1):
        t2 = [Fraction(0)] + [2 * c for c in t1]
        for i, c in enumerate(t0):
            t2[i] -= c
        t0, t1 = t1, t2
    return t1


def check_case(name: str, coeffs: list[Fraction], amps, phases, period: int) -> dict:
    deg = len(coeffs) - 1
    worst_direct = worst_fft = worst_sine_phase = 0.0
    rows = []
    for amp in amps:
        b = chebyshev_harmonics(coeffs, Fraction(amp))
        for phi in phases:
            m = np.arange(period, dtype=np.int64)
            u = 2.0 * math.pi * m.astype(np.float64) / period
            y = poly_eval(coeffs, float(amp) * np.cos(u + phi))
            bins = list(range(0, deg + 1))
            Xd = C.direct_dft_bins(y, bins)
            Xf = np.fft.rfft(y)[: deg + 1]
            for k in bins:
                expected = complex(float(b[k])) * complex(math.cos(k * phi), math.sin(k * phi))
                got_d = C.complex_amplitude_from_bin(Xd[k], period, k)
                got_f = C.complex_amplitude_from_bin(Xf[k], period, k)
                ed, ef = abs(got_d - expected), abs(got_f - expected)
                worst_direct, worst_fft = max(worst_direct, ed), max(worst_fft, ef)
                if k >= 1 and abs(float(b[k])) > 1e-9 and abs(phi + math.pi / 2) < 1e-15:
                    # sine drive A sin(u) = A cos(u - pi/2): contract C3 conversion phi_sin = arg c + pi/2.
                    # Expected sine-phase representation of b_k cos(k(u - pi/2)) = b_k sin(k u + pi/2 - k pi/2).
                    phi_sin_measured = C.wrap_pi(math.atan2(got_d.imag, got_d.real) + math.pi / 2)
                    s = 1.0 if b[k] > 0 else -1.0
                    phi_sin_expected = C.wrap_pi(math.pi / 2 - k * math.pi / 2 + (0.0 if s > 0 else math.pi))
                    worst_sine_phase = max(worst_sine_phase, abs(C.wrap_pi(phi_sin_measured - phi_sin_expected)))
            rows.append({"amplitude": amp, "phase_rad": phi,
                         "b_exact": [b_k for b_k in b],
                         "b_float": [float(b_k) for b_k in b]})
    return {"name": name, "coefficients": coeffs, "degree": deg, "period_samples": period,
            "max_abs_error_direct_dft": worst_direct, "max_abs_error_numpy_rfft": worst_fft,
            "max_sine_phase_conversion_error_rad": worst_sine_phase, "table": rows}


def sampling_condition(coeffs: list[Fraction], amp: Fraction) -> dict:
    """Top harmonic recovered exactly only when P > 2 deg."""
    deg = len(coeffs) - 1
    b = chebyshev_harmonics(coeffs, amp)
    out = {}
    for period in (2 * deg, 2 * deg + 1):
        m = np.arange(period)
        y = poly_eval(coeffs, float(amp) * np.cos(2 * math.pi * m / period + 0.3))
        X = C.direct_dft_bins(y, [deg])
        got = C.complex_amplitude_from_bin(X[0], period, deg)
        expected = float(b[deg]) * complex(math.cos(deg * 0.3), math.sin(deg * 0.3))
        out[f"P={period}"] = {"top_order": deg, "measured": got, "expected_unfolded": expected,
                              "abs_error": abs(got - expected)}
    return out


def main() -> None:
    F = Fraction
    cases = [
        ("cubic g = x - (3/10) x^3", [F(0), F(1), F(0), F(-3, 10)]),
        ("asymmetric cubic g = x + (1/5) x^2 - (3/10) x^3", [F(0), F(1), F(1, 5), F(-3, 10)]),
        ("quintic g = x - (1/3) x^3 + (1/5) x^5", [F(0), F(1), F(0), F(-1, 3), F(0), F(1, 5)]),
        ("asymmetric quintic with offset g = 1/10 + x + (1/4) x^2 - (1/6) x^3 + (1/8) x^4 - (1/20) x^5",
         [F(1, 10), F(1), F(1, 4), F(-1, 6), F(1, 8), F(-1, 20)]),
        ("Chebyshev waveshaper g = T_5", chebyshev_T(5)),
    ]
    amps = [F(1, 4), F(1, 2), F(1), F(3, 2)]
    phases = [0.0, 0.7, -math.pi / 2]
    results = [check_case(n, c, amps, phases, period=64) for n, c in cases]

    # Closed-form spot checks (Established identities, recomputed):
    cubic = chebyshev_harmonics([F(0), F(0), F(0), F(1)], F(1))       # cos^3 = 3/4 cos + 1/4 cos 3u
    square = chebyshev_harmonics([F(0), F(0), F(1)], F(1))             # cos^2 = 1/2 + 1/2 cos 2u
    t5_at_1 = chebyshev_harmonics(chebyshev_T(5), F(1))                # T_5(cos u) = cos 5u
    t5_at_half = chebyshev_harmonics(chebyshev_T(5), F(1, 2))
    spot = {
        "cos^3: (b1, b3) == (3/4, 1/4)": (cubic[1], cubic[3]) == (F(3, 4), F(1, 4)),
        "cos^2: (b0, b2) == (1/2, 1/2)": (square[0], square[2]) == (F(1, 2), F(1, 2)),
        "T5 at A=1 is a pure 5th harmonic": t5_at_1 == [F(0)] * 5 + [F(1)],
        "T5 at A=1/2 (not pure; Le Brun waveshaping is amplitude dependent)": [str(v) for v in t5_at_half],
        "DC shift of x^2 term at amplitude A is A^2/2 (asymmetric cubic, A=1: 1/10)":
            chebyshev_harmonics([F(0), F(1), F(1, 5), F(-3, 10)], F(1))[0] == F(1, 10),
    }
    sampling = sampling_condition([F(0), F(1), F(1, 5), F(-3, 10)], F(1))

    worst_d = max(r["max_abs_error_direct_dft"] for r in results)
    worst_f = max(r["max_abs_error_numpy_rfft"] for r in results)
    worst_p = max(r["max_sine_phase_conversion_error_rad"] for r in results)
    payload = {
        "claim": "Chebyshev (binomial) expansion gives exact harmonic complex amplitudes of polynomial nonlinearities "
                 "driven by a sinusoid; cosine-phase convention C3",
        "cases": results, "spot_checks": spot, "sampling_condition": sampling,
        "summary": {"max_abs_error_direct_dft": worst_d, "max_abs_error_numpy_rfft": worst_f,
                    "max_sine_phase_conversion_error_rad": worst_p,
                    "spot_checks_all_true": all(v is True for v in spot.values() if isinstance(v, bool))},
    }
    path = C.write_result("chebyshev_polynomial_harmonics", payload)
    print("V1 Chebyshev harmonics of polynomial nonlinearities")
    print(f"  cases: {len(results)} polynomials x {len(amps)} amplitudes x {len(phases)} phases, P = 64")
    print(f"  max |c_k(exact) - c_k(direct DFT)| = {worst_d:.3e}; vs numpy rfft = {worst_f:.3e}")
    print(f"  max sine-phase conversion error = {worst_p:.3e} rad")
    print(f"  spot checks all true: {payload['summary']['spot_checks_all_true']}")
    for k, v in sampling.items():
        print(f"  sampling {k}: top-order error {v['abs_error']:.3e}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
