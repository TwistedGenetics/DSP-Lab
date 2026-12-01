#!/usr/bin/env python3
"""M2.4 research verification: Lagrange and Thiran fractional-delay closed forms, and the Farrow structure.

Claims under test (docs/M2_4_IMPLEMENTATION_PLAN.md, R3 REF-LAGRANGE, REF-THIRAN, REF-FARROW):
  FD-1  Lagrange FIR fractional delay of order N, delay D: the closed form h[n] = prod_{k != n} (D - k)/(n - k)
        equals the solution of the maximal-flatness (moment) system sum_n h[n] n^p = D^p, p = 0..N, solved directly.
  FD-2  Its error |H(e^{jw}) - e^{-jwD}| decays as w^{N+1} at small w (observed log-log slope).
  FD-3  For odd N and D = N/2 the Lagrange taps are symmetric (exact linear phase, delay N/2).
  FD-4  Thiran all-pass of order N, H(z) = z^{-N} A(z^{-1}) / A(z), with the closed form
        a_k = (-1)^k C(N, k) prod_{n=0}^{N} (D - N + n) / (D - N + k + n):
        (a) equals the solution of the Taylor-coefficient system (float64 least squares; and, added after the first
            run, exactly in rational arithmetic: FD-4x) sum_k a_k [(N - k)^p - (D + k)^p] = 0, p = 1..2N
            (phase error O(w^{2N+1})), solved directly by least squares, with a zero residual;
        (b) has group delay D at w = 0 (independent logarithmic-derivative formula) and tau(w) - D ~ w^{2N};
        (c) first order: a_1 = (1 - D)/(1 + D);
        (d) poles inside the unit circle for D > N - 1 on the tested grid.
  FD-5  The Farrow structure with branch filters from the Lagrange polynomials in D (Horner in D) equals the direct
        Lagrange FIR for every D, including a delay that changes at every output sample.

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/fractional_delay.py
"""
from __future__ import annotations

import math
import time
from fractions import Fraction
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np

RNG_SEED = 2026120402   # research seed; not a statistical root of any milestone
TOL_TAPS = 1e-10        # declared before the first run (Vandermonde solve conditioning grows with N)
TOL_SLOPE = 0.1


def lagrange_closed(N: int, D: float) -> np.ndarray:
    h = np.ones(N + 1)
    for n in range(N + 1):
        for k in range(N + 1):
            if k != n:
                h[n] *= (D - k) / (n - k)
    return h


def lagrange_moments(N: int, D: float) -> np.ndarray:
    n = np.arange(N + 1, dtype=np.float64)
    V = n[None, :] ** np.arange(N + 1)[:, None]
    return np.linalg.solve(V, D ** np.arange(N + 1, dtype=np.float64))


def thiran_closed(N: int, D: float) -> np.ndarray:
    a = np.ones(N + 1)
    for k in range(1, N + 1):
        p = 1.0
        for n in range(N + 1):
            p *= (D - N + n) / (D - N + k + n)
        a[k] = (-1) ** k * math.comb(N, k) * p
    return a


def thiran_taylor(N: int, D: float) -> tuple[np.ndarray, float]:
    """Direct computation: a_0 = 1 and sum_k a_k [(N-k)^p - (D+k)^p] = 0 for p = 1..2N (rows scaled by 1/p! and
    by a common power of the largest abscissa), least squares; returns (a, max |scaled residual|)."""
    k = np.arange(N + 1, dtype=np.float64)
    s = max(N, D + N)
    rows = []
    for p in range(1, 2 * N + 1):
        rows.append((((N - k) / s) ** p - ((D + k) / s) ** p) / math.factorial(p))
    A = np.array(rows)
    sol, *_ = np.linalg.lstsq(A[:, 1:], -A[:, 0], rcond=None)
    a = np.concatenate([[1.0], sol])
    return a, float(np.max(np.abs(A @ a)))


def thiran_closed_exact(N: int, D: Fraction) -> list[Fraction]:
    a = [Fraction(1)]
    for k in range(1, N + 1):
        p = Fraction(1)
        for n in range(N + 1):
            p *= (D - N + n) / (D - N + k + n)
        a.append((-1) ** k * math.comb(N, k) * p)
    return a


def solve_exact(rows: list[list[Fraction]], rhs: list[Fraction]) -> tuple[list[Fraction] | None, int, bool]:
    """Gauss-Jordan elimination in exact rational arithmetic on an over-determined system.
    Returns (solution or None, rank, consistent)."""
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
                m[r] = [a - f * b for a, b in zip(m[r], m[piv_row])]
        pivots.append(col)
        piv_row += 1
    rank = piv_row
    consistent = all(all(v == 0 for v in m[r][:n_unk]) and m[r][n_unk] == 0 for r in range(rank, len(m)))
    if rank < n_unk or not consistent:
        return None, rank, consistent
    sol = [Fraction(0)] * n_unk
    for r, col in enumerate(pivots):
        sol[col] = m[r][n_unk]
    return sol, rank, consistent


def thiran_exact_checks() -> dict[str, Any]:
    """Exact version of FD-4a (added after the first run): the 2N x N Taylor system in rational arithmetic."""
    rows_out, mism = [], 0
    for N in range(1, 9):
        for D in (Fraction(2 * N - 1, 2), N + Fraction(3, 10), N + Fraction(17, 10), N + Fraction(7, 3)):
            A, rhs = [], []
            for p in range(1, 2 * N + 1):
                row = [Fraction((N - k) ** p) - (D + k) ** p for k in range(N + 1)]
                A.append(row[1:])
                rhs.append(-row[0])
            sol, rank, consistent = solve_exact(A, rhs)
            ref = thiran_closed_exact(N, D)[1:]
            equal = sol is not None and sol == ref
            mism += int(not equal)
            rows_out.append({"N": N, "D": D, "rank": rank, "consistent": consistent, "exactly_equal": equal})
    return {"rows": rows_out, "mismatches": mism}


def farrow_exact_checks() -> dict[str, Any]:
    """Exact Farrow identity (added after the first run): sum_m c[n, m] D^m == Lagrange tap h_n(D), Fractions."""
    mism = checked = 0
    for N in range(1, 9):
        for n in range(N + 1):
            # c[n, :] from the expanded numerator prod_{k != n} (D - k), divided by prod_{k != n} (n - k)
            coeffs = [Fraction(1)]
            den = Fraction(1)
            for k in range(N + 1):
                if k == n:
                    continue
                coeffs = [Fraction(0)] + coeffs           # multiply by D
                for i in range(len(coeffs) - 1):
                    coeffs[i] -= k * coeffs[i + 1]         # ... minus k
                den *= (n - k)
            c = [v / den for v in coeffs]
            for D in (Fraction(0), Fraction(1, 3), Fraction(7, 5), Fraction(N, 2), Fraction(2 * N + 1, 3)):
                tap = Fraction(1)
                for k in range(N + 1):
                    if k != n:
                        tap *= (D - k) / Fraction(n - k)
                checked += 1
                mism += int(sum(cm * D ** m for m, cm in enumerate(c)) != tap)
    return {"checked": checked, "mismatches": mism}


def gd_rational(b: np.ndarray, a: np.ndarray, w: np.ndarray) -> np.ndarray:
    def ramp(c: np.ndarray) -> np.ndarray:
        n = np.arange(c.size, dtype=np.float64)
        E = np.exp(-1j * np.outer(w, n))
        return np.real((E @ (n * c)) / (E @ c))
    return ramp(b) - ramp(a)


def slope(w: np.ndarray, e: np.ndarray, lo: float, hi: float, npts: int) -> float:
    keep = (e > lo) & (e < hi)
    ww, ee = w[keep][:npts], e[keep][:npts]
    if ww.size < 4:
        return float("nan")            # no resolvable error (e.g. integer D: the filter is an exact delay)
    return float(np.polyfit(np.log(ww), np.log(ee), 1)[0])


def lagrange_checks() -> dict[str, Any]:
    rows = []
    w = np.logspace(-3, 0, 600)
    for N in range(1, 9):
        for D in (0.37 + (N - 1) / 2, N / 2, 0.81 + (N - 1) / 2, 0.1):
            hc, hm = lagrange_closed(N, D), lagrange_moments(N, D)
            H = C.dtft_grid(hc, 0, w)
            err = np.abs(H - np.exp(-1j * w * D))
            sl = slope(w, err, 1e-10, 1e-3, 12)
            rows.append({"N": N, "D": D, "taps_closed_vs_moments_max_abs": float(np.max(np.abs(hc - hm))),
                         "error_slope": sl, "expected_slope": N + 1, "max_error_on_grid": float(np.max(err)),
                         "symmetric_case": bool(N % 2 == 1 and D == N / 2),
                         "max_asymmetry": float(np.max(np.abs(hc - hc[::-1])))})
    sym = [r for r in rows if r["symmetric_case"]]
    return {"rows": rows, "max_taps": max(r["taps_closed_vs_moments_max_abs"] for r in rows),
            "max_slope_dev": max(abs(r["error_slope"] - r["expected_slope"]) for r in rows
                                 if not math.isnan(r["error_slope"])),
            "integer_D_cases_max_error": max([r["max_error_on_grid"] for r in rows if math.isnan(r["error_slope"])]
                                             + [0.0]),
            "max_asymmetry_symmetric_cases": max(r["max_asymmetry"] for r in sym)}


def thiran_checks() -> dict[str, Any]:
    rows = []
    w = np.logspace(-3, np.log10(2.0), 800)
    for N in range(1, 7):
        for D in (N - 0.5, N + 0.3, N + 1.7):
            ac = thiran_closed(N, D)
            at, resid = thiran_taylor(N, D)
            b = ac[::-1]
            tau = gd_rational(b, ac, w)
            dev = np.abs(tau - D)
            sl = slope(w, dev, 1e-10, 1e-3, 12)
            tau0 = float(gd_rational(b, ac, np.array([0.0]))[0])
            poles = np.roots(ac)
            mag = np.abs(C.dtft_grid(b, 0, w) / C.dtft_grid(ac, 0, w))
            rows.append({"N": N, "D": D, "closed_vs_taylor_max_abs": float(np.max(np.abs(ac - at))),
                         "taylor_scaled_residual": resid, "tau0_minus_D": tau0 - D, "gd_error_slope": sl,
                         "expected_slope": 2 * N, "max_pole_radius": float(np.max(np.abs(poles))),
                         "allpass_max_abs_mag_error": float(np.max(np.abs(mag - 1)))})
    first = max(abs(thiran_closed(1, D)[1] - (1 - D) / (1 + D)) for D in np.linspace(0.05, 3.0, 60))
    stab = []
    for N in range(1, 7):
        for D in np.linspace(N - 1 + 1e-3, N + 4, 41):
            stab.append(float(np.max(np.abs(np.roots(thiran_closed(N, D))))))
    below = {}
    for N in range(2, 7):
        D = N - 1.3
        below[str(N)] = {"D": D, "max_pole_radius": float(np.max(np.abs(np.roots(thiran_closed(N, D)))))}
    return {"rows": rows, "first_order_max_abs": first, "stability_grid_max_radius": max(stab),
            "stability_grid": "N = 1..6, D in (N - 1, N + 4], 41 points each",
            "observation_D_below_N_minus_1": below,
            "max_closed_vs_taylor": max(r["closed_vs_taylor_max_abs"] for r in rows),
            "max_taylor_residual": max(r["taylor_scaled_residual"] for r in rows),
            "max_tau0_dev": max(abs(r["tau0_minus_D"]) for r in rows),
            "max_slope_dev": max(abs(r["gd_error_slope"] - r["expected_slope"]) for r in rows
                                 if not math.isnan(r["gd_error_slope"])),
            "n_slope_unresolved": sum(math.isnan(r["gd_error_slope"]) for r in rows)}


def farrow_checks(rng: np.random.Generator) -> dict[str, Any]:
    rows = []
    for N in (1, 2, 3, 4, 5, 7):
        # branch-filter matrix c[n, m]: coefficient of D^m in the Lagrange tap h_n(D)
        Cm = np.zeros((N + 1, N + 1))
        for n in range(N + 1):
            roots = [k for k in range(N + 1) if k != n]
            den = np.prod([n - k for k in roots], dtype=np.float64)
            Cm[n, :] = np.poly(roots)[::-1] / den if roots else np.array([1.0])
        x = rng.standard_normal(400)
        D_t = rng.uniform(0.0, float(N), size=x.size)             # a new delay at every output sample
        i = np.arange(N, x.size)
        Xmat = np.stack([x[i - n] for n in range(N + 1)], axis=1)  # x[i - n]
        V = Xmat @ Cm                                               # branch outputs v_m[i]
        y_farrow = np.zeros(i.size)
        for m in range(N, -1, -1):                                  # Horner in D
            y_farrow = y_farrow * D_t[i] + V[:, m]
        y_direct = np.array([lagrange_closed(N, D_t[t]) @ Xmat[r] for r, t in enumerate(i)])
        # observation: the same structure in the centred variable d = D - N/2 (coefficients re-expanded)
        Cc = np.zeros_like(Cm)
        for n in range(N + 1):
            roots = [k - N / 2 for k in range(N + 1) if k != n]
            den = np.prod([n - k for k in range(N + 1) if k != n], dtype=np.float64)
            Cc[n, :] = np.poly(roots)[::-1] / den if roots else np.array([1.0])
        Vc = Xmat @ Cc
        y_c = np.zeros(i.size)
        for m in range(N, -1, -1):
            y_c = y_c * (D_t[i] - N / 2) + Vc[:, m]
        rows.append({"N": N, "max_abs_diff": float(np.max(np.abs(y_farrow - y_direct))),
                     "max_abs_diff_centred_variable": float(np.max(np.abs(y_c - y_direct))),
                     "max_abs_output": float(np.max(np.abs(y_direct)))})
    return {"rows": rows, "max": max(r["max_abs_diff"] / r["max_abs_output"] for r in rows),
            "max_centred": max(r["max_abs_diff_centred_variable"] / r["max_abs_output"] for r in rows)}


def main() -> None:
    t0 = time.perf_counter()
    rng = np.random.default_rng(RNG_SEED)
    lg, th, fa = lagrange_checks(), thiran_checks(), farrow_checks(rng)
    thx, fax = thiran_exact_checks(), farrow_exact_checks()
    claims = [
        C.claim("FD-1", "Lagrange closed form == direct solution of the moment system (N = 1..8)",
                "max abs tap difference", lg["max_taps"], TOL_TAPS),
        C.claim("FD-2", "Lagrange error |H - e^{-jwD}| ~ w^{N+1}", "max |slope - (N+1)|", lg["max_slope_dev"],
                TOL_SLOPE),
        C.claim("FD-3", "Odd N, D = N/2: Lagrange taps symmetric", "max |h - reversed h|",
                lg["max_asymmetry_symmetric_cases"], 1e-14),
        C.claim("FD-4a", "Thiran closed form == least-squares solution of the Taylor system (N = 1..6), float64",
                "max abs coefficient difference", th["max_closed_vs_taylor"], 1e-8,
                taylor_residual=th["max_taylor_residual"],
                note="fails at N = 6 (1e-6) by conditioning of the monomial Taylor system in float64, with a "
                     "residual at rounding level; kept as recorded; see FD-4x"),
        C.claim("FD-4x", "Thiran closed form == unique exact solution of the 2N x N Taylor system (rational "
                "arithmetic, N = 1..8, consistent, rank N; added after the first run)", "number of mismatches",
                float(thx["mismatches"]), 0.0),
        C.claim("FD-4b1", "Thiran group delay at w = 0 equals D", "max |tau(0) - D|", th["max_tau0_dev"], 1e-12),
        C.claim("FD-4b2", "Thiran group-delay error ~ w^{2N}", "max |slope - 2N|", th["max_slope_dev"], TOL_SLOPE),
        C.claim("FD-4c", "First-order Thiran a_1 = (1 - D)/(1 + D)", "max abs difference",
                th["first_order_max_abs"], 1e-15),
        C.claim("FD-4d", "Thiran stable for D > N - 1 (tested grid)", "max pole radius",
                th["stability_grid_max_radius"], 1.0 - 1e-12),
        C.claim("FD-5", "Farrow (Lagrange branch filters, Horner in D) == direct Lagrange, delay varying per sample "
                "(float64, D in [0, N], N up to 7)", "max relative difference", fa["max"], 1e-13,
                note="fails for N >= 5 (rounding growth of the monomial form in D in [0, N]); kept as recorded; see "
                     "FD-5x for the exact identity and farrow.max_centred for the centred variable"),
        C.claim("FD-5x", "Farrow branch coefficients reproduce the Lagrange taps exactly (rational arithmetic, "
                "N = 1..8; added after the first run)", "number of mismatches", float(fax["mismatches"]), 0.0,
                checked=fax["checked"]),
    ]
    payload = {"purpose": __doc__.splitlines()[0], "seed": RNG_SEED,
               "tolerances_declared_before_run": {"taps": TOL_TAPS, "slope": TOL_SLOPE}, "claims": claims,
               "lagrange": lg, "thiran": th, "farrow": fa,
               "thiran_exact": thx, "farrow_exact": fax}
    payload["provenance"] = C.provenance("fractional_delay.py", t0)
    path = C.write_result("fractional_delay", payload)
    C.summarise("fractional_delay", claims)
    print(f"  Thiran below D = N - 1 (observation): {th['observation_D_below_N_minus_1']}")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
