#!/usr/bin/env python3
"""M2.5 verification V5: quadrature reference for smooth saturation (tanh), convergence and coefficient decay.

Claim (plan section N3.3). For an analytic memoryless g and x = A cos u, the harmonic coefficients b_k of g(A cos u)
are computed by the periodic trapezoidal rule (an L-point DFT of one period). Its error is the aliasing sum
sum_{m>=1} (b_{mL-k} + b_{mL+k}), so it converges geometrically at the rate of the coefficient decay. For
g(x) = tanh(d x), g(A cos u) is analytic in the strip |Im u| < eta, where the nearest singularity solves
d A cos(u) = +- j pi/2, i.e. eta = asinh(pi / (2 d A)); hence |b_k| = O(e^{-(eta - eps) k}) for every eps > 0
(Paley-Wiener-type bound for periodic analytic functions; see e.g. Trefethen and Weideman 2014 for the
trapezoidal rule). Checks:
 1. trapezoidal coefficients at L = 8 ... 4096 against adaptive quadrature (scipy.integrate.quad), k <= 31;
 2. successive differences |b(L) - b(2L)| against the true error (geometric convergence: the difference is a
    reliable error estimate, unlike the kink case of V2);
 3. fitted decay rate of |b_k| (odd k) against eta, drives d A = 0.5, 2, 8;
 4. odd symmetry: even harmonics and DC vanish to rounding for tanh; a biased tanh, tanh(d(x + beta)) - tanh(d beta),
    produces DC and even harmonics (asymmetric saturation).

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/smooth_saturation_quadrature.py
"""
from __future__ import annotations

import math
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402
from scipy import integrate  # noqa: E402


def trap_coeffs(g, amp: float, L: int, kmax: int) -> np.ndarray:
    u = 2.0 * math.pi * np.arange(L) / L
    X = np.fft.rfft(g(amp * np.cos(u)))
    b = np.empty(kmax + 1)
    b[0] = X[0].real / L
    b[1:] = 2.0 * X[1: kmax + 1].real / L
    return b


def quad_coeffs(g, amp: float, kmax: int) -> tuple[np.ndarray, int]:
    out = np.empty(kmax + 1)
    n_warn = 0
    for k in range(kmax + 1):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            val, _ = integrate.quad(lambda u: float(g(np.array(amp * math.cos(u)))) * math.cos(k * u),
                                    0.0, math.pi, limit=400, epsabs=1e-16, epsrel=1e-14)
        n_warn += len(w)
        out[k] = val / math.pi if k == 0 else 2.0 * val / math.pi
    return out, n_warn


def main() -> None:
    kmax = 31
    rows = []
    for dA in (0.5, 2.0, 8.0):
        d, amp = dA, 1.0
        g = (lambda x, d=d: np.tanh(d * x))
        eta = math.asinh(math.pi / (2.0 * d * amp))
        q, n_warn = quad_coeffs(g, amp, kmax)
        conv = []
        prev = None
        b_ref = trap_coeffs(g, amp, 1 << 14, kmax)
        for p in range(3, 13):
            L = 1 << p
            if L <= 2 * kmax:
                continue
            b = trap_coeffs(g, amp, L, kmax)
            row = {"L": L, "max_abs_error_vs_quad": float(np.max(np.abs(b - q))),
                   "max_abs_error_vs_L16384": float(np.max(np.abs(b - b_ref)))}
            if prev is not None:
                row["successive_difference"] = float(np.max(np.abs(b - prev)))
            conv.append(row)
            prev = b
        # decay of odd coefficients from a long trapezoid (L = 16384): fit log|b_k| over the range where
        # |b_k| > 1e-13 (above the rounding floor), k odd >= 5
        bl = trap_coeffs(g, amp, 1 << 14, 1 << 12)
        ks = np.arange(5, bl.size, 2)
        sel = ks[np.abs(bl[ks]) > 1e-13]
        slope = float(np.polyfit(sel, np.log(np.abs(bl[sel])), 1)[0]) if sel.size >= 4 else float("nan")
        rows.append({"drive_dA": dA, "eta_predicted": eta, "decay_rate_fitted": -slope,
                     "decay_fit_k_range": [int(sel.min()), int(sel.max())] if sel.size else None,
                     "max_abs_trap_L16384_vs_quad": float(np.max(np.abs(b_ref - q))),
                     "quad_warnings": n_warn,
                     "max_abs_even_and_dc": float(max(abs(b_ref[0]), np.max(np.abs(b_ref[2::2])))),
                     "b_1": float(b_ref[1]), "b_3": float(b_ref[3]), "b_5": float(b_ref[5]),
                     "convergence": conv})

    # biased tanh: asymmetric saturation, DC and even orders present
    d, beta = 2.0, 0.3
    gb = (lambda x: np.tanh(d * (x + beta)) - math.tanh(d * beta))
    bb = trap_coeffs(gb, 1.0, 1 << 12, 8)
    qb, _ = quad_coeffs(gb, 1.0, 8)
    biased = {"d": d, "beta": beta, "dc": float(bb[0]), "b2": float(bb[2]), "b4": float(bb[4]),
              "max_abs_error_vs_quad": float(np.max(np.abs(bb - qb)))}

    payload = {
        "claim": "periodic trapezoidal quadrature converges geometrically for tanh saturation at the rate "
                 "eta = asinh(pi/(2 d A)); successive differences estimate its error; odd symmetry removes even "
                 "orders, a bias restores them with a DC shift",
        "tanh": rows, "biased_tanh": biased,
        "summary": {
            "max_abs_trap_vs_quad": max(r["max_abs_trap_L16384_vs_quad"] for r in rows),
            "decay_rate_vs_eta": [{"dA": r["drive_dA"], "eta": r["eta_predicted"],
                                   "fitted": r["decay_rate_fitted"]} for r in rows],
            "max_even_dc_symmetric_tanh": max(r["max_abs_even_and_dc"] for r in rows),
        },
    }
    path = C.write_result("smooth_saturation_quadrature", payload)
    print("V5 tanh quadrature reference")
    for r in rows:
        conv = r["convergence"]
        first_ok = next((c["L"] for c in conv if c["max_abs_error_vs_quad"] < 1e-14), None)
        print(f"  dA = {r['drive_dA']:>4}: eta = {r['eta_predicted']:.4f}, fitted decay = {r['decay_rate_fitted']:.4f}"
              f" (k {r['decay_fit_k_range']}); |trap - quad| < 1e-14 from L = {first_ok}; "
              f"even/DC max {r['max_abs_even_and_dc']:.1e}")
        for c in conv[:6]:
            sd = c.get("successive_difference")
            print(f"      L = {c['L']:>5}: err {c['max_abs_error_vs_L16384']:.3e}"
                  + (f", |b(L/2) - b(L)| {sd:.3e}" if sd is not None else ""))
    print(f"  biased tanh: DC {biased['dc']:+.6f}, b2 {biased['b2']:+.6f}, |trap - quad| "
          f"{biased['max_abs_error_vs_quad']:.2e}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
