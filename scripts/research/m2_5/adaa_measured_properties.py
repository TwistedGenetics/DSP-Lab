#!/usr/bin/env python3
"""M2.5 verification V8: measurable properties of first-order antiderivative antialiasing (ADAA1).

ADAA1 of a memoryless f with antiderivative F (Parker, Zavalishin and Le Bivic 2016; Bilbao, Esqueda, Parker and
Valimaki 2017):
    y[n] = (F(x[n]) - F(x[n-1])) / (x[n] - x[n-1]),   and f((x[n] + x[n-1]) / 2) when |x[n] - x[n-1]| < eps.
Claims (plan section N3.7):
 (a) on any interval where f is linear (f(x) = g x + h), ADAA1 is exactly the two-tap average g (x[n] + x[n-1]) / 2 + h:
     an LTI filter H(w) = e^{-j w/2} cos(w/2) -- a half-sample delay and a magnitude droop of 20 log10 cos(pi f / fs)
     dB (-3.01 dB at fs/4). An ADAA processor therefore has a measurable linear response even at small signal levels,
     which a comparison with the ideal static f must model (or the "nonlinear error" is dominated by it);
 (b) for f(x) = x^3, the divided difference is exact: y = (x[n]^3 + x[n]^2 x[n-1] + x[n] x[n-1]^2 + x[n-1]^3) / 4, a
     symmetric two-sample kernel; for a sinusoid it produces harmonics 1 and 3 only (no new orders), with exact
     complex amplitudes from multinomial enumeration;
 (c) because the kernel is symmetric in (x[n], x[n-1]), the relative harmonic phase psi_k (V6) stays in {0, pi}; its
     memory shows only as frequency-dependent harmonic levels at a fixed drive;
 (d) the division form loses accuracy as |x[n] - x[n-1]| -> 0 (catastrophic cancellation); the error of the division
     form against the exact kernel is reported as a function of the per-sample increment.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/adaa_measured_properties.py
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from fractions import Fraction
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402

N = 8192


def adaa1(x, f, F, eps):
    xp = np.roll(x, 1)                     # periodic steady state: x[-1] = x[N-1]
    d = x - xp
    out = np.empty_like(x)
    small = np.abs(d) < eps
    out[~small] = (F(x[~small]) - F(xp[~small])) / d[~small]
    out[small] = f(0.5 * (x[small] + xp[small]))
    return out


def tone(c, amp, p=0.0):
    return amp * np.cos(2.0 * math.pi * ((c * np.arange(N, dtype=np.int64)) % N) / N + p)


def line(y, c):
    return complex(2.0 * np.fft.rfft(y)[c] / N)


def exact_cubic_adaa(amp: Fraction, w: float) -> dict[int, complex]:
    """Harmonic complex amplitudes (cosine phase, drive phase 0) of (x0^3 + x0^2 x1 + x0 x1^2 + x1^3)/4 with
    x0 = A cos(t), x1 = A cos(t - w): exact rational multinomial coefficients times e^{-j m1 w}."""
    acc: dict[int, complex] = defaultdict(complex)
    for a in range(4):
        b = 3 - a
        for r0 in range(a + 1):            # x0^a = (A/2)^a sum_r C(a, r) e^{j (2r - a) t}
            for r1 in range(b + 1):
                m0, m1 = 2 * r0 - a, 2 * r1 - b
                coef = Fraction(comb(a, r0) * comb(b, r1)) * (amp / 2) ** 3 / 4
                k = m0 + m1
                acc[k] += float(coef) * complex(math.cos(-m1 * w), math.sin(-m1 * w))
    return {k: 2.0 * v for k, v in acc.items() if k > 0}


def main() -> None:
    ident = (lambda x: x)  # noqa: E731
    ident_F = (lambda x: 0.5 * x * x)  # noqa: E731
    clip = (lambda x: np.clip(x, -1.0, 1.0))  # noqa: E731
    clip_F = (lambda x: np.where(np.abs(x) <= 1.0, 0.5 * x * x, np.abs(x) - 0.5))  # noqa: E731
    cube = (lambda x: x ** 3)  # noqa: E731
    cube_F = (lambda x: 0.25 * x ** 4)  # noqa: E731

    lin_rows = []
    for c in (37, 1001, 2049, 3001):
        w = 2.0 * math.pi * c / N
        Hpred = complex(math.cos(-w / 2), math.sin(-w / 2)) * math.cos(w / 2)
        r = {"cycles": c, "f_over_fs": c / N, "H_predicted": Hpred}
        for name, f, F in (("identity", ident, ident_F), ("hard clip at 1, drive 0.5 (linear region)", clip, clip_F)):
            y = adaa1(tone(c, 0.5), f, F, 1e-9)
            Hm = line(y, c) / 0.5
            r[name] = {"H_measured": Hm, "abs_error": abs(Hm - Hpred),
                       "magnitude_db": 20 * math.log10(abs(Hm)), "delay_samples": -math.atan2(Hm.imag, Hm.real) / w}
        lin_rows.append(r)

    cubic_rows = []
    A = Fraction(4, 5)
    for c in (37, 1001, 2049):
        w = 2.0 * math.pi * c / N
        x = tone(c, float(A))
        xp = np.roll(x, 1)
        y_kernel = (x ** 3 + x * x * xp + x * xp * xp + xp ** 3) / 4.0
        exact = exact_cubic_adaa(A, w)
        meas = {k: line(y_kernel, k * c) for k in (1, 2, 3, 4, 5) if k * c < N // 2}
        err = max(abs(meas[k] - exact.get(k, 0.0)) for k in meas)
        # relative phases (cosine convention) of k = 3 re k = 1
        psi3 = C.wrap_pi(math.atan2(meas[3].imag, meas[3].real) - 3 * math.atan2(meas[1].imag, meas[1].real)) \
            if 3 in meas else None
        cubic_rows.append({"cycles": c, "f_over_fs": c / N, "max_abs_error_kernel_vs_exact": err,
                           "harmonic_amplitudes": {k: abs(v) for k, v in meas.items()},
                           "psi3_rad": psi3,
                           "dist_psi3_to_0_or_pi": None if psi3 is None else min(abs(psi3), abs(abs(psi3) - math.pi)),
                           "static_cubic_reference": {"c1": 0.75 * float(A) ** 3, "c3": 0.25 * float(A) ** 3}})

    # (d) division form versus exact kernel, against the per-sample increment
    div_rows = []
    for c in (1, 3, 37, 1001):
        x = tone(c, 0.8)
        xp = np.roll(x, 1)
        y_exact = (x ** 3 + x * x * xp + x * xp * xp + xp ** 3) / 4.0
        for eps in (0.0, 1e-6, 1e-3):
            with np.errstate(divide="ignore", invalid="ignore"):
                y_div = adaa1(x, cube, cube_F, eps) if eps > 0 else (cube_F(x) - cube_F(xp)) / (x - xp)
            finite = np.isfinite(y_div)
            div_rows.append({"cycles": c, "min_abs_increment": float(np.min(np.abs(x - xp))), "eps": eps,
                             "non_finite_outputs": int(np.count_nonzero(~finite)),
                             "max_abs_error_finite": float(np.max(np.abs(y_div[finite] - y_exact[finite])))})

    payload = {
        "claim": "ADAA1 has a measurable linear response e^{-jw/2} cos(w/2); for polynomial f it adds no new harmonic "
                 "orders, keeps psi_k in {0, pi}, and its division form is ill-conditioned for small increments",
        "linear_response": lin_rows, "cubic": cubic_rows, "division_form": div_rows,
        "summary": {
            "max_abs_error_linear_response": max(max(r[k]["abs_error"] for k in r if isinstance(r[k], dict)
                                                     and "abs_error" in r[k]) for r in lin_rows),
            "delay_samples": [r["identity"]["delay_samples"] for r in lin_rows],
            "magnitude_db": [r["identity"]["magnitude_db"] for r in lin_rows],
            "max_abs_error_cubic_kernel_vs_exact": max(r["max_abs_error_kernel_vs_exact"] for r in cubic_rows),
            "max_dist_psi3_to_0_or_pi": max(r["dist_psi3_to_0_or_pi"] for r in cubic_rows
                                            if r["dist_psi3_to_0_or_pi"] is not None)},
    }
    path = C.write_result("adaa_measured_properties", payload)
    s = payload["summary"]
    print("V8 ADAA1 measured properties")
    print(f"  linear region: max |H - e^(-jw/2) cos(w/2)| = {s['max_abs_error_linear_response']:.2e}; delay "
          + ", ".join(f"{d:.6f}" for d in s["delay_samples"]) + " samples; magnitude "
          + ", ".join(f"{m:.3f}" for m in s["magnitude_db"]) + " dB at f/fs = "
          + ", ".join(f"{r['f_over_fs']:.4f}" for r in lin_rows))
    print(f"  cubic: max |kernel - exact enumeration| = {s['max_abs_error_cubic_kernel_vs_exact']:.2e}; "
          f"max dist(psi3, {{0, pi}}) = {s['max_dist_psi3_to_0_or_pi']:.2e} rad")
    for r in cubic_rows:
        c3 = r["harmonic_amplitudes"].get(3)
        c3_txt = f"{c3:.6f}" if c3 is not None else "not evaluated (3f above fs/2: folded, M2.3)"
        print(f"    f/fs = {r['f_over_fs']:.4f}: |c1| = {r['harmonic_amplitudes'][1]:.6f}, |c3| = {c3_txt} "
              f"(static cubic: 0.384000, 0.128000)")
    for r in div_rows:
        print(f"    division form c = {r['cycles']}, eps = {r['eps']:g}: min |dx| {r['min_abs_increment']:.1e}, "
              f"non-finite {r['non_finite_outputs']}, max err {r['max_abs_error_finite']:.1e}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
