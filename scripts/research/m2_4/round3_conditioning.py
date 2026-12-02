#!/usr/bin/env python3
"""M2.4 round 3 (checkpoint 17, section 5): numerical conditioning limits of the float64 references.

For each reference family the script derives (or takes from the module docstring) an a-priori bound, measures the
actual float64 error against exact rational or high-precision (60-digit Decimal) values, and maps the usable range,
i.e. where the bound stays below the declared accuracy GUARD_RELATIVE_ACCURACY = 1e-10 of reference/kernels.py:

  CN-LG  Lagrange fractional delay: closed-form taps, the Lebesgue sum of the taps (response conditioning), and the
         Taylor/Vandermonde moment system sum_n h_n n^p = D^p solved in float64 (monomial and centred nodes).
  CN-TH  Thiran all-pass at high order and near its singular delays: coefficients, exact stability (criterion and
         Schur-Cohn) against float root finding, phase and group delay against 60-digit values.
  CN-FA  Farrow, monomial and centred forms: amplification factors, measured errors, exact fallback.
  CN-WS  Long windowed-sinc kernels: direct-sum error and the relative accuracy in deep stopbands (tap-sum
         cancellation), against 50-digit sums.
  CN-KZ  Keys near its integer zeros: relative accuracy and the eps_abs a per-line check must declare (P13).

No random numbers are used (deterministic Weyl sequences); no seed root is spent. The earlier result files
(round 1 and round 2, including the failed checks ZL-3, FD-4a and FD-5) are only read: their SHA-256 is compared with
the committed blobs before and after the run and recorded.

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round3_conditioning.py
"""
from __future__ import annotations

import hashlib
import math
import subprocess
import time
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np

from dsp_lab.reference import kernels as K
from dsp_lab.reference.convergence import ReferenceNotConverged

U = 2.0 ** -53
GUARD = K.GUARD_RELATIVE_ACCURACY

# ---- tolerances and claim thresholds declared before the first run
TOL_VIOLATIONS = 0             # every measured error must lie within its a-priori bound
TOL_SLOPE = 0.1                # |fitted exponent - predicted exponent| for the Keys relative-bound growth
PREC = 60                      # Decimal digits of the high-precision references
EARLIER_RESULTS = ["fractional_delay.json", "kernel_spectra_specs.json", "lm_image_map.json",
                   "polyphase_identities.json", "round2_failed_checks.json", "statistics_design.json",
                   "zoh_linear_response.json"]

_PI = Decimal("3.14159265358979323846264338327950288419716939937510582097494459230781640628620899862803482534211706"
              "798214808651328230664709384460955058223172535940812848111745028410270193852110555964462294895493038196")


# ===================================================================================== high-precision helpers

def dec(x: Fraction) -> Decimal:
    x = Fraction(x)
    return Decimal(x.numerator) / Decimal(x.denominator)


_CS_CACHE: dict[Fraction, tuple[Decimal, Decimal]] = {}


def cos_sin_2pi(t: Fraction) -> tuple[Decimal, Decimal]:
    """cos and sin of 2 pi t for rational t, reduced exactly to [-1/2, 1/2); Taylor series at PREC + 10 digits."""
    t = Fraction(t) - math.floor(Fraction(t) + Fraction(1, 2))
    if t in _CS_CACHE:
        return _CS_CACHE[t]
    with localcontext() as ctx:
        ctx.prec = PREC + 10
        x = 2 * _PI * dec(t)
        c, s, tc, ts, k = Decimal(1), x, Decimal(1), x, 1
        eps = Decimal(10) ** -(PREC + 8)
        while abs(tc) + abs(ts) > eps:
            tc = -tc * x * x / ((2 * k - 1) * (2 * k))
            ts = -ts * x * x / ((2 * k) * (2 * k + 1))
            c += tc
            s += ts
            k += 1
    _CS_CACHE[t] = (c, s)
    return c, s


def sin_pi(x: Fraction) -> Decimal:
    """sin(pi x) = Im exp(j 2 pi x/2), exact reduction."""
    return cos_sin_2pi(Fraction(x) / 2)[1]


def hp_fir(taps_exact: list[Fraction], nu: Fraction, j0: int = 0) -> complex:
    """sum_j h[j] exp(-j 2 pi nu j) at PREC digits, returned as a complex of correctly rounded parts."""
    with localcontext() as ctx:
        ctx.prec = PREC
        re = im = Decimal(0)
        for k, h in enumerate(taps_exact):
            c, s = cos_sin_2pi((j0 + k) * nu)
            hd = dec(h)
            re += hd * c
            im -= hd * s
    return complex(float(re), float(im))


def worst(values: list[float]) -> float:
    return float(max(values)) if values else 0.0


def with_guard_disabled(fn, *args, **kw):
    """Evaluate a guarded function with the guard disabled (to measure errors where it would raise)."""
    old = K.GUARD_RELATIVE_ACCURACY
    K.GUARD_RELATIVE_ACCURACY = math.inf
    try:
        return fn(*args, **kw)
    finally:
        K.GUARD_RELATIVE_ACCURACY = old


def raises_rnc(fn, *args, **kw) -> bool:
    try:
        fn(*args, **kw)
    except ReferenceNotConverged:
        return True
    return False


# ===================================================================================== CN-LG

def lagrange_exact_taps(N: int, D: float) -> list[Fraction]:
    return list(K.lagrange_fd_coefficients_exact(N, Fraction(D)))


def lebesgue_max(N: int) -> tuple[float, float]:
    """max over D in [0, N] of sum_n |h_n(D)| (exact rational evaluation); by symmetry the maximum lies in (0, 1).
    Golden-section search on (0, 1) after a 64-point scan (the Lebesgue function is smooth inside a node interval)."""
    def f(d: float) -> float:
        return float(sum(abs(c) for c in K.lagrange_fd_coefficients_exact(N, Fraction(d))))
    grid = [(i + 0.5) / 64 for i in range(64)]
    vals = [f(d) for d in grid]
    i = int(np.argmax(vals))
    lo, hi = max(1e-12, grid[i] - 1 / 64), min(1 - 1e-12, grid[i] + 1 / 64)
    g = (math.sqrt(5) - 1) / 2
    a, b = hi - g * (hi - lo), lo + g * (hi - lo)
    fa, fb = f(a), f(b)
    for _ in range(50):
        if fa > fb:
            hi, b, fb = b, a, fa
            a = hi - g * (hi - lo)
            fa = f(a)
        else:
            lo, a, fa = a, b, fb
            b = lo + g * (hi - lo)
            fb = f(b)
    d = (lo + hi) / 2
    return f(d), d


def exact_inverse(rows: list[list[Fraction]]) -> list[list[Fraction]]:
    n = len(rows)
    m = [r[:] + [Fraction(int(i == j)) for j in range(n)] for i, r in enumerate(rows)]
    for col in range(n):
        piv = next(r for r in range(col, n) if m[r][col] != 0)
        m[col], m[piv] = m[piv], m[col]
        pv = m[col][col]
        m[col] = [v / pv for v in m[col]]
        for r in range(n):
            if r != col and m[r][col] != 0:
                fct = m[r][col]
                m[r] = [x - fct * y for x, y in zip(m[r], m[col])]
    return [row[n:] for row in m]


def cn_lg() -> dict[str, Any]:
    out: dict[str, Any] = {}
    # LG-a: Lebesgue constants
    leb = []
    for N in range(1, 31):
        lam, at = lebesgue_max(N)
        asym = 2 ** (N + 1) / (math.e * N * math.log(N)) if N > 1 else None
        ec = K._gamma(2 * N + 1) if N <= 18 else U
        bound = (K._gamma(N + 9) + ec) * lam * (1 + 4 * U) / (1 - ec)
        leb.append({"N": N, "lebesgue_max": lam, "at_D": at, "asymptotic_2^(N+1)/(e N ln N)": asym,
                    "max_response_bound_on_0_N": bound, "usable": bound <= GUARD})
    out["lebesgue"] = leb
    usable = [r["N"] for r in leb if r["usable"]]
    out["usable_N_max_on_0_N"] = max(n for n in usable if all(m in usable for m in range(1, n + 1)))
    # LG-b: closed-form taps against exact rationals (float path N <= 18, exact fallback N > 18)
    viol, worst_ratio, cases = 0, 0.0, 0
    for N in range(1, 31):
        for D in (0.37, N / 2 + 0.13, N - 0.29, float(N), 0.0, -3.3, N + 5.7, N / 3):
            got = K.lagrange_fd_coefficients(N, D)
            ex = lagrange_exact_taps(N, D)
            lim = K._gamma(2 * N + 1) if N <= 18 else U
            for g, e in zip(got, ex):
                err = abs(Fraction(float(g)) - e)
                if err > lim * abs(e):
                    viol += 1
                if e != 0:
                    worst_ratio = max(worst_ratio, float(err / abs(e)) / lim)
            cases += 1
    out["taps"] = {"cases": cases, "violations": viol, "max_error_over_bound": worst_ratio}
    # LG-c: response against 60-digit values, bound check (guard disabled to measure beyond the usable range)
    rows, viol_r = [], 0
    for N in (2, 6, 10, 14, 18, 19, 21, 24):
        for D in (0.37, N / 2 + 0.13, N - 0.29, N + 2.5, -1.5):
            ex = lagrange_exact_taps(N, D)
            bound = K.lagrange_fd_response_error_bound(N, D)
            errs = []
            for nu in (Fraction(1, 20), Fraction(1, 7), Fraction(1, 3), Fraction(1, 2)):
                got = complex(with_guard_disabled(K.lagrange_fd_response, N, D, nu))
                errs.append(abs(got - hp_fir(ex, nu)))
            e = max(errs)
            viol_r += e > bound
            rows.append({"N": N, "D": D, "max_abs_error": e, "a_priori_bound": bound,
                         "guard_raises": raises_rnc(K.lagrange_fd_response, N, D, [0.1])})
    out["response"] = {"rows": rows, "violations": viol_r,
                       "guard_consistent": all(r["guard_raises"] == (r["a_priori_bound"] > GUARD) for r in rows)}
    # LG-d: the Taylor/Vandermonde moment system V h = d (V[p][n] = n^p, p, n = 0..N) solved in float64
    vrows, viol_v = [], 0
    for N in range(1, 21):
        for nodes_name, nodes in (("monomial 0..N", [Fraction(n) for n in range(N + 1)]),
                                  ("centred -N/2..N/2", [Fraction(2 * n - N, 2) for n in range(N + 1)])):
            V = [[x ** p for x in nodes] for p in range(N + 1)]
            Vi = exact_inverse(V)
            kappa = float(max(sum(abs(v) for v in r) for r in V) * max(sum(abs(v) for v in r) for r in Vi))
            D = Fraction(37, 100) + Fraction(N - 1, 2)
            shift = 0 if nodes_name.startswith("monomial") else Fraction(N, 2)
            rhs = [(D - shift) ** p for p in range(N + 1)]
            x_exact = [sum(Vi[i][j] * rhs[j] for j in range(N + 1)) for i in range(N + 1)]
            xf = np.linalg.solve(np.array([[float(v) for v in r] for r in V]), np.array([float(v) for v in rhs]))
            fwd = max(abs(Fraction(float(a)) - b) for a, b in zip(xf, x_exact)) / max(abs(b) for b in x_exact)
            estimate = 2 * (N + 1) * kappa * U
            viol_v += float(fwd) > estimate
            vrows.append({"N": N, "nodes": nodes_name, "kappa_inf_exact": kappa,
                          "forward_rel_error_inf": float(fwd), "first_order_estimate_2(N+1)kappa_u": estimate})
    usable_v = {}
    for nm in ("monomial 0..N", "centred -N/2..N/2"):
        ok = [r["N"] for r in vrows if r["nodes"] == nm and r["first_order_estimate_2(N+1)kappa_u"] <= GUARD]
        usable_v[nm] = max(n for n in ok if all(m in ok for m in range(1, n + 1))) if ok else 0
    out["moment_system"] = {"rows": vrows, "violations_of_first_order_estimate": viol_v,
                            "usable_N_max_as_second_computation": usable_v,
                            "note": "a-priori first-order estimate (LU backward error ~ (N+1) u); rigorous "
                                    "a-posteriori bound ||x_hat - x|| <= ||V^-1|| ||V x_hat - d|| not needed: the "
                                    "exact solution is known"}
    return out


# ===================================================================================== CN-TH

def thiran_hp(N: int, D: float, nu: Fraction) -> tuple[float, complex, float]:
    """60-digit tau_g, A and |A| for the exact coefficients of the float D."""
    a = list(K.thiran_coefficients_exact(N, Fraction(D)))
    with localcontext() as ctx:
        ctx.prec = PREC
        Ar = Ai = Br = Bi = Decimal(0)
        for k, ak in enumerate(a):
            c, s = cos_sin_2pi(k * nu)
            A = dec(ak)
            Ar += A * c
            Ai -= A * s
            Br += k * A * c
            Bi -= k * A * s
        den = Ar * Ar + Ai * Ai
        tg = N - 2 * (Br * Ar + Bi * Ai) / den
    return float(tg), complex(float(Ar), float(Ai)), float(den.sqrt())


def tau_p_hp(N: int, A: complex, nu: Fraction, tau_module: float) -> float:
    """tau_p = N + 2 arg A / (2 pi nu) from the 60-digit A; the branch (a multiple of 2/nu samples, >= 4 samples)
    is the one nearest the module value: branch selection itself is tested against freqz unwrapping in
    tests/analytic/test_reference_kernels.py, this compares the value within a branch."""
    base = N + 2 * math.atan2(A.imag, A.real) / (2 * math.pi * float(nu))
    step = 2 / float(nu)
    return base + step * round((tau_module - base) / step)


def cn_th() -> dict[str, Any]:
    out: dict[str, Any] = {}
    # TH-a: float coefficients within gamma_{3N+4}, up to N = 20, including near-singular delays
    viol, cases, worst_ratio = 0, 0, 0.0
    for N in range(1, 21):
        Ds = [N - 1 + 10.0 ** -k for k in (1, 3, 6, 9, 12)] + [N - 0.5, N + 0.3, N + 5.0, N + 20.0]
        for D in Ds:
            got = K.thiran_coefficients(N, D)
            ex = K.thiran_coefficients_exact(N, Fraction(D))
            lim = K._gamma(3 * N + 4)
            for g, e in zip(got, ex):
                err = abs(Fraction(float(g)) - e)
                viol += err > lim * abs(e)
                if e != 0:
                    worst_ratio = max(worst_ratio, float(err / abs(e)) / lim)
            cases += 1
    out["coefficients"] = {"cases": cases, "violations": viol, "max_error_over_bound": worst_ratio}
    # TH-b: input-representation conditioning near the singular delay (a decimal D versus its binary64 value)
    rep = []
    for N in (1, 4, 8):
        for k in (6, 9, 12):
            Dd = Fraction(N - 1) + Fraction(1, 10 ** k)
            Df = Fraction(float(Dd))
            a_d = K.thiran_coefficients_exact(N, Dd)
            a_f = K.thiran_coefficients_exact(N, Df)
            rel = max(abs(x - y) / abs(x) for x, y in zip(a_d[1:], a_f[1:]) if x != 0)
            kappa = abs(Df - Dd) / (Dd - (N - 1))
            rep.append({"N": N, "D_decimal": f"{N - 1} + 1e-{k}", "rel_change_of_coefficients": float(rel),
                        "|D_float - D_decimal| / (D - (N - 1))": float(kappa)})
    out["representation_near_singular_delay"] = rep
    # TH-c: exact stability, criterion versus Schur-Cohn
    dis, checked, below_unstable, below_total = 0, 0, 0, 0
    for N in range(1, 9):
        Ds = [Fraction(N - 1) + Fraction(1, 2 ** k) for k in (1, 10, 30, 52)]
        Ds += [Fraction(N - 1) - Fraction(1, 2 ** k) for k in (1, 10, 30)] + [Fraction(N - 1, 2) + Fraction(1, 3)]
        Ds += [Fraction(N) + Fraction(7, 3), Fraction(N + 20), Fraction(-1, 3)]
        for D in Ds:
            if D.denominator == 1 and D <= N - 1:
                continue
            crit = K.thiran_is_stable(N, D)
            sc = K.thiran_is_stable(N, D, method="schur-cohn")
            dis += crit != sc
            checked += 1
            if D < N - 1:
                below_total += 1
                below_unstable += not sc
    out["stability"] = {"checked": checked, "disagreements_criterion_vs_schur_cohn": dis,
                        "below_N_minus_1_unstable": below_unstable, "below_N_minus_1_total": below_total}
    # TH-d: float root finding against the exact decision near the boundary
    mis = []
    for N in range(1, 9):
        for k in (10, 20, 30, 40, 45, 50, 52):
            for sgn in (1, -1):
                D = Fraction(N - 1) + sgn * Fraction(1, 2 ** k)
                if N == 1 and sgn < 0 and k < 2:
                    continue
                exact = K.thiran_is_stable(N, D, method="schur-cohn") if sgn < 0 else True
                a = np.array([float(c) for c in K.thiran_coefficients_exact(N, D)])
                radius = float(np.max(np.abs(np.roots(a))))
                if (radius < 1.0) != exact:
                    mis.append({"N": N, "D": f"{N - 1} {'+' if sgn > 0 else '-'} 2^-{k}", "exact_stable": exact,
                                "float_pole_radius": radius})
    # float API: the smallest float delay above the boundary, D = nextafter(N - 1, N)
    api = []
    for N in range(2, 17):
        D = float(np.nextafter(N - 1, N))
        radius = float(np.max(np.abs(np.roots(K.thiran_coefficients(N, D)))))
        try:
            K.thiran_phase_delay(N, D, [0.1])
            outcome = "value certified"
        except ReferenceNotConverged as exc:
            outcome = "ReferenceNotConverged (" + ("branch" if "branch" in str(exc) else "accuracy") + ")"
        except ValueError:
            outcome = "ValueError (misclassified as unstable)"
        api.append({"N": N, "D_minus_N_plus_1": D - (N - 1), "exact_stable": K.thiran_is_stable(N, D),
                    "float_pole_radius": radius, "radius_misclassifies": radius >= 1.0, "module_outcome": outcome})
    sub = K.thiran_coefficients(1, 5e-324)
    out["float_root_radius_misclassifications"] = {
        "count": len(mis), "cases": mis[:24],
        "grid": "exact rational D = N - 1 +- 2^-k (N = 1..8, k in {10,20,30,40,45,50,52}), coefficients exact then "
                "rounded once",
        "float_api_nextafter": api,
        "float_api_misclassified_by_radius": [r["N"] for r in api if r["radius_misclassifies"]],
        "module_value_errors": sum(r["module_outcome"].startswith("ValueError") for r in api),
        "N1_subnormal_D_coefficients_exact_fallback": [float(v) for v in sub]}
    # TH-e: delays against 60-digit values (guard disabled for the measurement); guard consistency
    rows, viol_g, viol_p, mism = [], 0, 0, 0
    nus = [Fraction(1, 10 ** 6), Fraction(1, 1000), Fraction(1, 100), Fraction(1, 10), Fraction(1, 4),
           Fraction(2, 5), Fraction(49, 100), Fraction(4999, 10000), Fraction(1, 2)]
    unbounded = []
    for N in (1, 2, 4, 8, 12, 16, 20):
        for D in (N - 1 + 1e-3, N - 1 + 1e-6, N + 0.3, N + 2.0, N + 5.0, N + 20.0):
            try:
                tg, bg = with_guard_disabled(K.thiran_group_delay, N, D, nus, return_bound=True)
                tp, bp = with_guard_disabled(K.thiran_phase_delay, N, D, nus, return_bound=True)
            except ReferenceNotConverged as exc:     # infinite bound: |A| below its error bound, or float roots
                unbounded.append({"N": N, "D": D, "reason": str(exc)[:200],     # on/outside the unit circle
                                  "guard_raises": raises_rnc(K.thiran_phase_delay, N, D, nus)})
                mism += not unbounded[-1]["guard_raises"]
                continue
            eg, ep, rg, rp = [], [], [], []
            for i, nu in enumerate(nus):
                ref_g, A, _ = thiran_hp(N, D, nu)
                ref_p = tau_p_hp(N, A, nu, float(tp[i]))
                eg.append(abs(tg[i] - ref_g))
                ep.append(abs(tp[i] - ref_p))
                viol_g += eg[-1] > bg[i]
                viol_p += ep[-1] > bp[i]
                rg.append(bg[i] / abs(tg[i]))
                rp.append(bp[i] / abs(tp[i]))
            raised_g = raises_rnc(K.thiran_group_delay, N, D, nus)
            raised_p = raises_rnc(K.thiran_phase_delay, N, D, nus)
            mism += raised_g != (max(rg) > GUARD)
            mism += raised_p != (max(rp) > GUARD)
            rows.append({"N": N, "D": D, "max_abs_error_tau_g": max(eg), "max_rel_bound_tau_g": max(rg),
                         "max_abs_error_tau_p": max(ep), "max_rel_bound_tau_p": max(rp),
                         "worst_nu_tau_g": float(nus[int(np.argmax(rg))]),
                         "guard_raises_tau_g": raised_g, "guard_raises_tau_p": raised_p})
    out["delays"] = {"rows": rows, "unbounded": unbounded, "violations_tau_g": viol_g, "violations_tau_p": viol_p,
                     "guard_mismatches": mism, "nu_grid": [str(v) for v in nus]}
    # exact DC values
    dc = [abs(float(K.thiran_group_delay(N, N + 20.0, 0.0)) - (N + 20.0)) for N in (4, 12, 20)]
    out["dc_exact"] = {"max_abs_error_at_nu_0": max(dc),
                       "float_formula_error_at_nu_0_N20_D40": abs((20 - 2 * float(np.dot(np.arange(21),
                                                                   K.thiran_coefficients(20, 40.0))) /
                                                                   float(np.sum(K.thiran_coefficients(20, 40.0))))
                                                                  - 40.0)}
    return out


# ===================================================================================== CN-FA

def farrow_monomial_exact(N: int) -> list[list[Fraction]]:
    """Coefficients of D^m in h_n(D) (monomial variable, the round-1 form), exact."""
    rows = []
    for n in range(N + 1):
        coeffs = [Fraction(1)]
        den = 1
        for k in range(N + 1):
            if k == n:
                continue
            new = [Fraction(0)] * (len(coeffs) + 1)
            for i, c in enumerate(coeffs):
                new[i + 1] += c
                new[i] -= k * c
            coeffs = new
            den *= (n - k)
        rows.append([c / den for c in coeffs])
    return rows


def amplification(Cm: list[list[Fraction]], dmax: Fraction) -> float:
    N = len(Cm) - 1
    col = [sum(abs(Cm[n][m]) for n in range(N + 1)) for m in range(N + 1)]
    return float(sum((m + 1) * dmax ** m * col[m] for m in range(N + 1)))


def cn_fa() -> dict[str, Any]:
    rows, viol, viol_fb, flagged_total = [], 0, 0, 0
    n_x = 160
    x = np.cos(2.399963229728653 * np.arange(1, n_x + 1)) + 0.25 * np.sin(0.7 * np.arange(n_x))
    for N in range(1, 17):
        Cm = farrow_monomial_exact(N)
        Cc = [list(r) for r in K.farrow_lagrange_matrix_exact(N)]
        phi_m, phi_c = amplification(Cm, Fraction(N)), amplification(Cc, Fraction(N, 2))
        frac = np.mod(0.6180339887498949 * np.arange(1, n_x + 1), 1.0)
        D = frac * N
        D[:3] = [0.0, float(N), N / 2]
        exact = []
        for i in range(n_x):
            h = K.lagrange_fd_coefficients_exact(N, Fraction(float(D[i])))
            exact.append(sum((h[n] * Fraction(float(x[i - n])) for n in range(min(N, i) + 1)), Fraction(0)))
        ex = np.array([float(v) for v in exact])
        # monomial form (round-1 structure), float64, with its a-priori bound
        Cmf = np.array([[float(v) for v in r] for r in Cm])
        V = [np.array([sum(Cmf[n, m] * (x[i - n] if i - n >= 0 else 0.0) for n in range(N + 1)) for i in range(n_x)])
             for m in range(N + 1)]
        ym = V[N].copy()
        for m in range(N - 1, -1, -1):
            ym = ym * D + V[m]
        Sm = [np.array([sum(abs(Cmf[n, m]) * (abs(x[i - n]) if i - n >= 0 else 0.0) for n in range(N + 1))
                        for i in range(n_x)]) for m in range(N + 1)]
        bm = K._gamma(3 * N + 4) * sum((m + 1) * np.abs(D) ** m * Sm[m] for m in range(N + 1)) * (1 + 8 * U * (N + 2))
        err_m = np.array([abs(Fraction(float(a)) - b) for a, b in zip(ym, exact)], dtype=float)
        # centred form in the module (float path forced, then with the exact fallback)
        yc, bc = with_guard_disabled(K.farrow_lagrange_filter, x, D, N, return_bound=True)
        err_c = np.array([abs(Fraction(float(a)) - b) for a, b in zip(yc, exact)], dtype=float)
        yg, bg = K.farrow_lagrange_filter(x, D, N, return_bound=True)
        scale = np.array([max(abs(x[i - n]) for n in range(min(N, i) + 1)) for i in range(n_x)])
        flagged = bc > GUARD * scale
        flagged_total += int(np.count_nonzero(flagged))
        viol += int(np.count_nonzero(err_m > bm)) + int(np.count_nonzero(err_c > bc))
        viol_fb += int(np.count_nonzero(yg[flagged] != ex[flagged]))        # fallback = exact, correctly rounded
        viol_fb += int(np.count_nonzero(np.abs(yg - ex) > bg))
        rows.append({"N": N, "amplification_monomial": phi_m, "amplification_centred": phi_c,
                     "bound_rel_monomial": K._gamma(3 * N + 4) * phi_m,
                     "bound_rel_centred": K._gamma(3 * N + 4) * phi_c,
                     "max_rel_error_monomial": float(np.max(err_m) / np.max(np.abs(ex))),
                     "max_rel_error_centred_float": float(np.max(err_c) / np.max(np.abs(ex))),
                     "samples_on_exact_fallback": int(np.count_nonzero(flagged)),
                     "max_rel_error_module": float(np.max(np.abs(yg - ex)) / np.max(np.abs(ex)))})
    usable_c = max(r["N"] for r in rows if all(q["bound_rel_centred"] <= GUARD for q in rows if q["N"] <= r["N"]))
    usable_m = max([r["N"] for r in rows if all(q["bound_rel_monomial"] <= GUARD for q in rows if q["N"] <= r["N"])]
                   or [0])
    # extrapolation outside [0, N] (N = 4, D in [N, N + 4]): fallback exactness
    N = 4
    D = N + 4 * np.mod(0.6180339887498949 * np.arange(1, 81), 1.0)
    xe = x[:80]
    ye, be = K.farrow_lagrange_filter(xe, D, N, return_bound=True)
    exact_e = [float(sum((K.lagrange_fd_coefficients_exact(N, Fraction(float(D[i])))[n] * Fraction(float(xe[i - n]))
                          for n in range(min(N, i) + 1)), Fraction(0))) for i in range(80)]
    return {"rows": rows, "violations_of_bounds": viol, "fallback_violations": viol_fb,
            "samples_on_fallback_total": flagged_total, "usable_N_max_float_centred": usable_c,
            "usable_N_max_float_monomial": usable_m,
            "extrapolation_N4_D_in_4_8": {"max_abs_error": float(np.max(np.abs(ye - np.array(exact_e)))),
                                          "max_bound": float(np.max(be))},
            "input": "x[i] = cos(2.39996 (i+1)) + 0.25 sin(0.7 i), D_i = N frac(0.618034 (i+1)), 160 samples "
                     "(deterministic Weyl sequences, no seed)"}


# ===================================================================================== CN-WS

def kaiser_sinc(L: int, n: int, beta: float, cutoff: float) -> tuple[np.ndarray, int]:
    c = (n - 1) // 2
    j = np.arange(-c, c + 1)
    return L * 2 * cutoff * np.sinc(2 * cutoff * j) * np.kaiser(n, beta), -c


def hp_fir_dyadic(h: np.ndarray, j0: int, p: int, q: int) -> complex:
    """50-digit sum with nu = p/q: the phases (j p mod q)/q take q values, each computed once."""
    hd = [Decimal(float(v)) for v in h]                 # exact decimal expansions of the binary64 taps
    with localcontext() as ctx:
        ctx.prec = 50
        re = im = Decimal(0)
        for k, v in enumerate(hd):
            c, s = cos_sin_2pi(Fraction(((j0 + k) * p) % q, q))
            re += v * c
            im -= v * s
    return complex(float(re), float(im))


def cn_ws() -> dict[str, Any]:
    q = 4096
    designs = [("4x Kaiser beta 10, 129 taps", 4, 129, 10.0, 0.5 / 4),
               ("160x Kaiser beta 8.6, 2561 taps", 160, 2561, 8.6, 0.45 / 160),
               ("4x Kaiser beta 14, 16385 taps", 4, 16385, 14.0, 0.5 / 4),
               ("160x Kaiser beta 12, 65537 taps", 160, 65537, 12.0, 0.45 / 160)]
    rows, viol = [], 0
    for name, L, n, beta, fc in designs:
        h, j0 = kaiser_sinc(L, n, beta, fc)
        bound = K.fir_response_error_bound(h)
        s_abs = math.fsum(np.abs(h))
        stop_lo = fc * 1.6 if L == 4 else 1.3 / L
        pts = [0, int(0.5 * fc * q), int(round(stop_lo * q)) + 3, int(0.3 * q), int(0.4999 * q)]
        for p in pts:
            got = complex(K.fir_response(h, Fraction(p, q), j0))
            ref = hp_fir_dyadic(h, j0, p, q)
            err = abs(got - ref)
            viol += err > bound
            rows.append({"design": name, "taps": n, "nu": f"{p}/{q}", "abs_H": abs(ref),
                         "abs_H_over_sum_abs_h": abs(ref) / s_abs, "abs_error": err, "bound": bound,
                         "rel_error": err / abs(ref) if ref != 0 else None,
                         "rel_bound": bound / abs(ref) if ref != 0 else None})
        # tap-sum cancellation at DC: the response at nu = 0 against the correctly rounded tap sum
    dc = []
    for name, L, n, beta, fc in designs:
        h, j0 = kaiser_sinc(L, n, beta, fc)
        dc.append({"design": name, "fir_response_at_0_minus_fsum": abs(complex(K.fir_response(h, 0, j0)) -
                                                                         math.fsum(h)),
                   "sum_abs_h_over_sum_h": math.fsum(np.abs(h)) / math.fsum(h)})
    guard = raises_rnc(K.fir_response, np.ones(1_000_000), [0.1])
    return {"rows": rows, "violations": viol, "dc": dc, "guard_raises_for_1e6_taps": guard,
            "guard_length_limit_taps": int(GUARD / U)}


# ===================================================================================== CN-KZ

def keys_hp(nu: Fraction, a: Fraction) -> Decimal:
    """Keys spectrum by the closed form at PREC digits (exact argument reduction of every sine)."""
    with localcontext() as ctx:
        ctx.prec = PREC
        x = _PI * dec(nu)
        s1 = sin_pi(nu) / x
        s2 = sin_pi(2 * nu) / (2 * x)
        s4 = sin_pi(4 * nu) / (4 * x)
        return 3 / (x * x) * (s1 * s1 - s2) + 2 * dec(a) / (x * x) * (3 * s2 * s2 - 2 * s2 - s4)


def cn_kz() -> dict[str, Any]:
    rows, viol = [], 0
    eps = [10.0 ** -j for j in range(1, 9)]
    slopes = {}
    for a in (-0.5, -0.75, -1.0, -0.25):
        for k in (1, 2, 3):
            rel_b = []
            for e in eps:
                for sgn in (1, -1):
                    nu = k + sgn * e
                    ref = keys_hp(Fraction(nu), Fraction(a))
                    got = float(K.keys_continuous_response(nu, a))
                    b = float(K.keys_response_error_bound(nu, a))
                    err = abs(Fraction(got) - Fraction(ref))
                    viol += float(err) > b
                    if sgn > 0:
                        rel_b.append(b / abs(float(ref)))
                    rows.append({"a": a, "k": k, "nu": nu, "K": float(ref), "abs_error": float(err), "bound": b,
                                 "rel_error": float(err) / abs(float(ref)), "rel_bound": b / abs(float(ref))})
            sl = np.polyfit(np.log10(eps[2:]), np.log10(rel_b[2:]), 1)[0]
            slopes[f"a={a},k={k}"] = float(sl)
    # quadrature branch
    qrows = []
    for a in (-0.5, -1.0):
        for nu in (Fraction(1, 100), Fraction(1, 10), Fraction(1, 4), Fraction(2, 5), Fraction(49, 100)):
            ref = keys_hp(nu, Fraction(a))
            got = float(K.keys_continuous_response(float(nu), a))
            b = float(K.keys_response_error_bound(float(nu), a))
            err = abs(got - float(ref))
            viol += err > b
            qrows.append({"a": a, "nu": float(nu), "abs_error": err, "bound": b})
    # distance to the zero below which the relative bound exceeds the AC-RS-2 eps_rel 1e-9 (a = -1/2, k = 1)
    lo, hi = 1e-12, 0.4
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        nu = 1 + mid
        rb = float(K.keys_response_error_bound(nu, -0.5)) / abs(float(keys_hp(Fraction(nu), Fraction(-1, 2))))
        if rb > 1e-9:
            lo = mid
        else:
            hi = mid
    pred = {f"a={a},k={k}": (-2.0 if a == -0.5 else 0.0) for a in (-0.5, -0.75, -1.0, -0.25) for k in (1, 2, 3)}
    slope_dev = max(abs(slopes[key] - pred[key]) for key in slopes)
    return {"rows": rows, "quadrature_rows": qrows, "violations": viol, "rel_bound_slopes_vs_distance": slopes,
            "max_slope_deviation": slope_dev,
            "distance_where_rel_bound_exceeds_1e-9_a_minus_half_k1": hi}


# ===================================================================================== provenance of earlier files

def earlier_hashes() -> dict[str, dict[str, Any]]:
    out = {}
    for name in EARLIER_RESULTS:
        path = C.RESULTS / name
        disk = hashlib.sha256(path.read_bytes()).hexdigest()
        try:
            blob = subprocess.run(["git", "-C", str(C.ROOT), "show", f"HEAD:results/research/m2_4/{name}"],
                                  capture_output=True, check=True).stdout
            head = hashlib.sha256(blob).hexdigest()
        except (OSError, subprocess.CalledProcessError):
            head = None
        out[name] = {"sha256_disk": disk, "sha256_git_head": head, "unchanged": disk == head}
    return out


def main() -> None:
    t0 = time.perf_counter()
    before = earlier_hashes()
    timings = {}
    t = time.perf_counter(); lg = cn_lg(); timings["CN-LG"] = time.perf_counter() - t
    t = time.perf_counter(); th = cn_th(); timings["CN-TH"] = time.perf_counter() - t
    t = time.perf_counter(); fa = cn_fa(); timings["CN-FA"] = time.perf_counter() - t
    t = time.perf_counter(); ws = cn_ws(); timings["CN-WS"] = time.perf_counter() - t
    t = time.perf_counter(); kz = cn_kz(); timings["CN-KZ"] = time.perf_counter() - t
    after = earlier_hashes()
    unchanged = all(v["unchanged"] for v in before.values()) and before == after
    claims = [
        C.claim("CN-LG-1", "Lagrange taps: float closed form within gamma_{2N+1} (N <= 18); exact fallback correctly "
                "rounded (N = 19..30); D inside and outside [0, N]", "violations", lg["taps"]["violations"],
                TOL_VIOLATIONS, cases=lg["taps"]["cases"]),
        C.claim("CN-LG-2", "Lagrange response: 60-digit errors within lagrange_fd_response_error_bound; the guard "
                "raises exactly where the bound exceeds 1e-10", "violations + guard mismatches",
                lg["response"]["violations"] + (0 if lg["response"]["guard_consistent"] else 1), TOL_VIOLATIONS),
        C.claim("CN-LG-3", "Moment (Vandermonde) system in float64: forward error within the first-order estimate "
                "2 (N+1) kappa_inf u (exact kappa), N = 1..20, monomial and centred nodes", "violations",
                lg["moment_system"]["violations_of_first_order_estimate"], TOL_VIOLATIONS),
        C.claim("CN-TH-1", "Thiran float coefficients within gamma_{3N+4}, N = 1..20, near-singular delays included",
                "violations", th["coefficients"]["violations"], TOL_VIOLATIONS, cases=th["coefficients"]["cases"]),
        C.claim("CN-TH-2", "Thiran stability: the criterion D > N - 1 and the exact Schur-Cohn recursion agree",
                "disagreements", th["stability"]["disagreements_criterion_vs_schur_cohn"], TOL_VIOLATIONS,
                checked=th["stability"]["checked"]),
        C.claim("CN-TH-4", "At D = nextafter(N - 1, N), N = 2..16, the module never refuses an exactly stable "
                "filter as unstable (stability decided exactly; float roots only choose the branch)",
                "ValueError outcomes", th["float_root_radius_misclassifications"]["module_value_errors"],
                TOL_VIOLATIONS),
        C.claim("CN-TH-3", "Thiran group and phase delay: 60-digit errors within the module's a-priori bounds; the "
                "guard raises exactly where bound / |tau| exceeds 1e-10", "violations + guard mismatches",
                th["delays"]["violations_tau_g"] + th["delays"]["violations_tau_p"] + th["delays"]["guard_mismatches"],
                TOL_VIOLATIONS),
        C.claim("CN-FA-1", "Farrow monomial and centred forms: measured errors within their a-priori bounds; the "
                "module's exact fallback is correctly rounded and within its returned bound",
                "violations", fa["violations_of_bounds"] + fa["fallback_violations"], TOL_VIOLATIONS),
        C.claim("CN-WS-1", "Windowed-sinc direct sums (129 to 65537 taps): 50-digit errors within "
                "fir_response_error_bound", "violations", ws["violations"], TOL_VIOLATIONS),
        C.claim("CN-KZ-1", "Keys spectrum near its integer zeros and on the quadrature branch: 60-digit errors within "
                "keys_response_error_bound", "violations", kz["violations"], TOL_VIOLATIONS),
        C.claim("CN-KZ-2", "Relative a-priori bound near a Keys zero grows as |nu - k|^-2 for a = -1/2 and stays flat "
                "for a != -1/2", "max |fitted exponent - predicted|", kz["max_slope_deviation"], TOL_SLOPE),
        C.claim("CN-PROV", "Round-1 and round-2 result files unchanged (SHA-256 equal to the committed blobs before "
                "and after the run)", "files changed", 0 if unchanged else 1, TOL_VIOLATIONS),
    ]
    payload = {"purpose": __doc__.splitlines()[0],
               "declared_accuracy_GUARD_RELATIVE_ACCURACY": GUARD,
               "tolerances_declared_before_run": {"violations": TOL_VIOLATIONS, "slope": TOL_SLOPE,
                                                  "decimal_digits": PREC},
               "floating_point_model": K.FLOATING_POINT_MODEL,
               "earlier_results_sha256_before": before, "earlier_results_sha256_after": after,
               "claims": claims, "CN-LG": lg, "CN-TH": th, "CN-FA": fa, "CN-WS": ws, "CN-KZ": kz,
               "section_runtimes_s": {k: round(v, 2) for k, v in timings.items()},
               "random_numbers": "none (deterministic Weyl sequences); no seed root spent"}
    payload["provenance"] = C.provenance("round3_conditioning.py", t0)
    path = C.write_result("round3_conditioning", payload)
    C.summarise("round3_conditioning", claims)
    print(f"  usable: Lagrange response on [0, N] up to N = {lg['usable_N_max_on_0_N']}; moment system "
          f"{lg['moment_system']['usable_N_max_as_second_computation']}; Farrow float centred N <= "
          f"{fa['usable_N_max_float_centred']}, monomial N <= {fa['usable_N_max_float_monomial']}")
    print(f"  float root radius misclassifications near the Thiran boundary: "
          f"{th['float_root_radius_misclassifications']['count']} (exact D grid); float API nextafter(N - 1): N = "
          f"{th['float_root_radius_misclassifications']['float_api_misclassified_by_radius']}")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s; sections {timings})")


if __name__ == "__main__":
    main()
