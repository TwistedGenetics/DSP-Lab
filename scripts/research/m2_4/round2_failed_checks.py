#!/usr/bin/env python3
"""M2.4 round 2 (review document 16, section 9): investigation of the failed round-1 checks ZL-3, FD-4a and FD-5.

The round-1 failures and their result files (results/research/m2_4/zoh_linear_response.json, fractional_delay.json)
are retained unchanged. This script reproduces each failure by calling the unchanged round-1 functions (their
``main`` is never run, so the round-1 JSON is not rewritten), then establishes the cause numerically:

  ZL-3   pre-declared: observed convergence order of the hold/linear continuous limits within 0.05 of 2 for Q >= 8
         and nu up to 2.6. Cause examined: the pre-asymptotic regime. The relative errors are exactly
         e_h(x) = x/sin x - 1 and e_l(x) = (x/sin x)^2 - 1 with x = pi nu / Q, so the observed order between Q and
         2Q is exactly p(x) = log2(e(x) / e(x/2)) = 2 + c x^2 + O(x^4), c_h = 7/(80 ln 2), c_l = 3/(20 ln 2).
  FD-4a  pre-declared: Thiran closed form equal to the float64 least-squares solution of the Taylor system within
         1e-8. Cause examined: the conditioning of the float64 Taylor system (2-norm condition numbers).
  FD-5   pre-declared: Farrow (monomial variable D in [0, N]) equal to the direct Lagrange FIR within 1e-13
         relative, float64. Cause examined: conditioning of the monomial Farrow form against the centred form
         d = D - N/2 (Vandermonde condition numbers, evaluation amplification factors, a-priori rounding bounds).

Tolerances below were declared before the first run of this script. Exact quantities use fractions.Fraction and
50-digit decimal arithmetic; the reference implementations come from dsp_lab.reference.kernels (centred Farrow,
exact Thiran and Lagrange) and are compared with independent constructions written here (monomial Farrow, Taylor
system).

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round2_failed_checks.py
"""
from __future__ import annotations

import math
import time
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np

import fractional_delay as FD          # round-1 functions, unchanged (main() not called)
import zoh_linear_response as ZL       # round-1 functions, unchanged (main() not called)
from dsp_lab.reference import kernels as K

U = 2.0 ** -53
SEED_EXTENDED = 2026120403             # research seed for the extended FD-5 sample (N = 1..8); exclude from
                                       # future calibration and held-out phases
# ---- tolerances declared before the first run
TOL_ORDER_MATCH = 1e-6                 # |observed order - exact p(x)| (rounding of e(x) at small x is ~1e-10)
TOL_SERIES_COEFF = 1e-3                # relative error of (p(x) - 2)/x^2 at x = 1e-3 against c
ZL3X_FACTOR = 16                       # float64 relative error of e(x) <= ZL3X_FACTOR u / e(x)
LS_DIM_FACTOR = 2                      # ||a_ls - a||_2 / ||a||_2 <= LS_DIM_FACTOR * (2N) * kappa_2 * u
TOL_CENTRED = 1e-13                    # the original FD-5 tolerance, applied to the centred form, N <= 8

_PI = Decimal("3.1415926535897932384626433832795028841971693993751058209749445923078164062862089986280348253421")


# ===================================================================================== ZL-3

def _dsin(x: Decimal) -> Decimal:
    term, s, k = x, x, 1
    while abs(term) > Decimal(10) ** -60:
        term = -term * x * x / ((2 * k) * (2 * k + 1))
        s += term
        k += 1
    return s


def _e_exact(x: Decimal, kind: str) -> Decimal:
    r = x / _dsin(x)
    return r - 1 if kind == "hold" else r * r - 1


def _order_exact(x: float, kind: str) -> float:
    with localcontext() as c:
        c.prec = 50
        xd = Decimal(Fraction(x).numerator) / Decimal(Fraction(x).denominator)
        q = _e_exact(xd, kind) / _e_exact(xd / 2, kind)
        return float(q.ln() / Decimal(2).ln())


def _threshold(kind: str, dev: float) -> float:
    """x* with p(x*) - 2 = dev (p increases with x on (0, pi/2)), by bisection on the exact order."""
    lo, hi = 1e-3, 1.5
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _order_exact(mid, kind) - 2 > dev:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def zl3_investigation() -> dict[str, Any]:
    r1 = ZL.zl3()                                    # round-1 computation, reproduced
    nus, Qs = r1["nu"], r1["Q"]
    rows, worst_match, mism, pred_fail, obs_fail = [], 0.0, 0, [], []
    for i, Q in enumerate(Qs[:-1]):
        for j, nu in enumerate(nus):
            x = math.pi * nu / Q
            for kind, key in (("hold", "hold_order"), ("linear", "linear_order")):
                obs = r1[key][i][j]
                ex = _order_exact(x, kind)
                worst_match = max(worst_match, abs(obs - ex))
                p_fail = abs(ex - 2) > 0.05
                o_fail = abs(obs - 2) > 0.05
                mism += int(p_fail != o_fail)
                if p_fail:
                    pred_fail.append([kind, Q, nu])
                if o_fail:
                    obs_fail.append([kind, Q, nu])
                rows.append({"kind": kind, "Q_small": Q, "nu": nu, "x": x, "observed_order": obs,
                             "exact_order_p_x": ex, "deviation_from_2": ex - 2})
    c_h, c_l = 7 / (80 * math.log(2)), 3 / (20 * math.log(2))
    xs = 1e-3
    coeff = {"hold": {"exact": c_h, "measured_at_x_1e-3": (_order_exact(xs, "hold") - 2) / xs ** 2},
             "linear": {"exact": c_l, "measured_at_x_1e-3": (_order_exact(xs, "linear") - 2) / xs ** 2}}
    coeff_err = max(abs(v["measured_at_x_1e-3"] / v["exact"] - 1) for v in coeff.values())
    thresholds = {kind: {"x_star_dev_0.05": _threshold(kind, 0.05), "x_star_dev_0.01": _threshold(kind, 0.01)}
                  for kind in ("hold", "linear")}
    # ZL-3x: float64 cancellation of e(x) at small x (round-1 mismatch 1.97e-10)
    viol, worst_rel, worst_scaled = 0, 0.0, 0.0
    for i, Q in enumerate(Qs):
        for j, nu in enumerate(nus):
            x = math.pi * nu / Q
            with localcontext() as c:
                c.prec = 50
                xd = Decimal(Fraction(x).numerator) / Decimal(Fraction(x).denominator)
                eh, el = float(_e_exact(xd, "hold")), float(_e_exact(xd, "linear"))
            for e_float, e_true in ((r1["hold_rel_error"][i][j], eh), (r1["linear_rel_error"][i][j], el)):
                rel = abs(e_float - e_true) / e_true
                worst_rel = max(worst_rel, rel)
                worst_scaled = max(worst_scaled, rel * e_true / U)
                viol += int(rel > ZL3X_FACTOR * U / e_true)
    return {
        "round1_reproduced": {"max_order_deviation": r1["max_order_deviation"],
                              "order_deviation_where_x_le_0.1": r1["order_deviation_where_x_le_0.1"]},
        "observed_vs_exact_order_max_abs": worst_match,
        "failing_pairs_predicted_by_exact_order": pred_fail,
        "failing_pairs_observed": obs_fail,
        "prediction_mismatches": mism,
        "series_coefficients": coeff, "series_coefficient_max_rel_error": coeff_err,
        "thresholds": thresholds,
        "zl3x_float_cancellation": {"max_rel_error_of_float64_e_x": worst_rel,
                                    "max_rel_error_times_e_over_u": worst_scaled,
                                    "violations_of_16u_over_e": viol},
        "rows": rows,
    }


# ===================================================================================== FD-4a

def _scaled_taylor(N: int, D: float) -> np.ndarray:
    """The round-1 matrix (thiran_taylor): rows p = 1..2N, ((N-k)/s)^p - ((D+k)/s)^p over p!, s = max(N, D+N)."""
    k = np.arange(N + 1, dtype=np.float64)
    s = max(N, D + N)
    return np.array([(((N - k) / s) ** p - ((D + k) / s) ** p) / math.factorial(p) for p in range(1, 2 * N + 1)])


def fd4a_investigation() -> dict[str, Any]:
    r1 = FD.thiran_checks()                          # round-1 computation, reproduced
    rows, viol_ls, viol_cf = [], 0, 0
    for N in range(1, 9):
        for D in (N - 0.5, N + 0.3, N + 1.7):
            A = _scaled_taylor(N, D)
            B = A[:, 1:]
            a_ls, resid = FD.thiran_taylor(N, D)
            exact = K.thiran_coefficients_exact(N, Fraction(D))      # the float D, exactly
            a_ex = np.array([float(v) for v in exact])
            x_ex = a_ex[1:]
            fwd2 = float(np.linalg.norm(a_ls[1:] - x_ex) / np.linalg.norm(x_ex))
            fwd_inf = float(np.max(np.abs(a_ls - a_ex)))
            sv = np.linalg.svd(B, compute_uv=False)
            kappa = float(sv[0] / sv[-1])
            # unscaled system and column equilibration (diagonal scaling that minimises the condition number
            # approximately): neither removes the ill-conditioning
            k = np.arange(N + 1, dtype=np.float64)
            Bu = np.array([((N - k) ** p - (D + k) ** p) for p in range(1, 2 * N + 1)])[:, 1:]
            Bc = B / np.linalg.norm(B, axis=0)
            kappa_u = float(np.linalg.cond(Bu))
            kappa_c = float(np.linalg.cond(Bc))
            pred = LS_DIM_FACTOR * 2 * N * kappa * U
            viol_ls += int(fwd2 > pred)
            cf = K.thiran_coefficients(N, D)
            cf_err = max(abs(Fraction(c) - e) / abs(e) for c, e in zip(cf, exact) if e != 0)
            viol_cf += int(cf_err > K._gamma(3 * N + 4))
            rows.append({"N": N, "D": D, "kappa2_scaled_round1": kappa, "kappa2_unscaled": kappa_u,
                         "kappa2_column_equilibrated": kappa_c, "ls_forward_error_rel_2norm": fwd2,
                         "ls_forward_error_max_abs": fwd_inf, "predicted_rel_bound_2N_kappa_u_x2": pred,
                         "ls_scaled_residual": resid, "digits_left_log10_1_over_kappa_u": -math.log10(kappa * U),
                         "closed_form_float_max_rel_error": float(cf_err),
                         "closed_form_a_priori_gamma_3N_plus_4": K._gamma(3 * N + 4)})
    # growth of the condition number per order N (geometric mean over D)
    by_n = {}
    for r in rows:
        by_n.setdefault(r["N"], []).append(math.log10(r["kappa2_scaled_round1"]))
    mean_log = {n: sum(v) / len(v) for n, v in by_n.items()}
    ns = sorted(mean_log)
    slope = float(np.polyfit(ns, [mean_log[n] for n in ns], 1)[0])
    return {"round1_reproduced_max_closed_vs_taylor": r1["max_closed_vs_taylor"],
            "round1_reproduced_max_taylor_residual": r1["max_taylor_residual"],
            "rows": rows, "ls_bound_violations": viol_ls, "closed_form_bound_violations": viol_cf,
            "log10_kappa_growth_per_order": slope,
            "N_where_kappa_u_exceeds_1e-8": sorted({r["N"] for r in rows if r["kappa2_scaled_round1"] * U > 1e-8})}


# ===================================================================================== FD-5

def _monomial_exact(N: int) -> list[list[Fraction]]:
    """C[n][m]: coefficient of D^m in the Lagrange tap h_n(D) (independent construction)."""
    out = []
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
            coeffs, den = new, den * (n - k)
        out.append([c / den for c in coeffs])
    return out


def _horner_form(x: np.ndarray, var: np.ndarray, Cf: np.ndarray, N: int) -> tuple[np.ndarray, np.ndarray]:
    """Farrow output with branch matrix Cf in variable var (fixed summation order) and its a-priori bound."""
    n_x = x.size
    sh = np.zeros((N + 1, n_x))
    for n in range(N + 1):
        sh[n, n:] = x[:n_x - n]
    V = np.zeros((N + 1, n_x))
    S = np.zeros((N + 1, n_x))
    for m in range(N + 1):
        for n in range(N + 1):
            V[m] = V[m] + Cf[n, m] * sh[n]
            S[m] = S[m] + abs(Cf[n, m]) * np.abs(sh[n])
    y = V[N].copy()
    for m in range(N - 1, -1, -1):
        y = y * var + V[m]
    bound = sum((m + 1) * np.abs(var) ** m * S[m] for m in range(N + 1))
    return y, K._gamma(3 * N + 4) * bound * (1 + 8 * U * (N + 2))


def _exact_output(x: np.ndarray, D: np.ndarray, N: int) -> np.ndarray:
    xs = [Fraction(v) for v in x]
    out = []
    for i in range(x.size):
        h = K.lagrange_fd_coefficients_exact(N, Fraction(D[i]))
        out.append(float(sum(h[n] * xs[i - n] for n in range(N + 1) if i - n >= 0)))
    return np.array(out)


def fd5_investigation() -> dict[str, Any]:
    r1 = FD.farrow_checks(np.random.default_rng(FD.RNG_SEED))   # round-1 computation and seed, reproduced
    rng = np.random.default_rng(SEED_EXTENDED)
    rows, viol = [], 0
    centred_max = 0.0
    for N in range(1, 9):
        Cm_ex = _monomial_exact(N)
        Cc_ex = K.farrow_lagrange_matrix_exact(N)
        Cm = np.array([[float(v) for v in r] for r in Cm_ex])
        Cc = K.farrow_lagrange_matrix(N)
        nodes = np.arange(N + 1, dtype=np.float64)
        Vm = nodes[None, :] ** np.arange(N + 1)[:, None]
        Vc = (nodes - N / 2)[None, :] ** np.arange(N + 1)[:, None]
        Dg = np.linspace(0.0, float(N), 2001)
        phi_m = np.array([sum(abs(D) ** m * float(np.sum(np.abs(Cm[:, m]))) for m in range(N + 1)) for D in Dg])
        phi_c = np.array([sum(abs(D - N / 2) ** m * float(np.sum(np.abs(Cc[:, m]))) for m in range(N + 1))
                          for D in Dg])
        lebesgue = np.array([float(np.sum(np.abs(K.lagrange_fd_coefficients(N, D)))) for D in Dg])
        x = rng.standard_normal(400)
        D = rng.uniform(0.0, float(N), size=x.size)
        yex = _exact_output(x, D, N)
        ym, bm = _horner_form(x, D, Cm, N)
        yc, bc = _horner_form(x, D - N / 2, Cc, N)
        yk = K.farrow_lagrange_filter(x, D, N)
        scale = float(np.max(np.abs(yex)))
        em, ec = np.abs(ym - yex), np.abs(yc - yex)
        viol += int(np.any(em > bm)) + int(np.any(ec > bc))
        centred_max = max(centred_max, float(np.max(ec)) / scale)
        rows.append({
            "N": N,
            "kappa2_vandermonde_monomial": float(np.linalg.cond(Vm)),
            "kappa2_vandermonde_centred": float(np.linalg.cond(Vc)),
            "max_amplification_monomial": float(np.max(phi_m)),
            "max_amplification_centred": float(np.max(phi_c)),
            "max_lebesgue_sum_abs_taps": float(np.max(lebesgue)),
            "amplification_ratio_monomial_over_centred": float(np.max(phi_m) / np.max(phi_c)),
            "measured_max_rel_error_monomial": float(np.max(em)) / scale,
            "measured_max_rel_error_centred": float(np.max(ec)) / scale,
            "a_priori_max_rel_bound_monomial": float(np.max(bm)) / scale,
            "a_priori_max_rel_bound_centred": float(np.max(bc)) / scale,
            "module_equals_local_centred_form": bool(np.array_equal(yk, yc)),
        })
    return {"round1_reproduced_max_rel": r1["max"], "round1_reproduced_max_centred": r1["max_centred"],
            "round1_rows": r1["rows"], "seed_extended": SEED_EXTENDED, "rows": rows,
            "bound_violations": viol, "centred_max_rel_error_N_le_8": centred_max,
            "first_N_monomial_exceeds_1e-13": next((r["N"] for r in rows
                                                     if r["measured_max_rel_error_monomial"] > 1e-13), None)}


# ===================================================================================== main

def main() -> None:
    t0 = time.perf_counter()
    z, f4, f5 = zl3_investigation(), fd4a_investigation(), fd5_investigation()
    claims = [
        C.claim("R2-ZL3-a", "Round-1 ZL-3 failure reproduced (max |order - 2| over the pre-declared scope)",
                "max |observed order - 2|", z["round1_reproduced"]["max_order_deviation"], 0.05, le=False,
                note="reproduction of a failure: verified means the failure is reproduced (value >= 0.05)"),
        C.claim("R2-ZL3-b", "Every observed round-1 order equals the exact pre-asymptotic order "
                "p(x) = log2(e(x)/e(x/2)), x = pi nu / Q", "max |observed - exact|",
                z["observed_vs_exact_order_max_abs"], TOL_ORDER_MATCH),
        C.claim("R2-ZL3-c", "The exact order predicts exactly which (kind, Q, nu) pairs fail the 0.05 criterion",
                "number of mismatches", float(z["prediction_mismatches"]), 0.0),
        C.claim("R2-ZL3-d", "Leading pre-asymptotic coefficients c_h = 7/(80 ln 2), c_l = 3/(20 ln 2)",
                "max relative error at x = 1e-3", z["series_coefficient_max_rel_error"], TOL_SERIES_COEFF),
        C.claim("R2-ZL3-e", "The ZL-3x mismatch (1.97e-10) is float64 cancellation in e(x): relative error "
                "<= 16 u / e(x) at every pair", "number of violations",
                float(z["zl3x_float_cancellation"]["violations_of_16u_over_e"]), 0.0),
        C.claim("R2-FD4a-a", "Round-1 FD-4a failure reproduced", "max |closed form - float64 LS|",
                f4["round1_reproduced_max_closed_vs_taylor"], 1e-8, le=False,
                note="reproduction of a failure: verified means the failure is reproduced (value >= 1e-8)"),
        C.claim("R2-FD4a-b", "LS forward error explained by conditioning: ||a_ls - a||/||a|| <= 2 (2N) kappa_2 u",
                "number of violations (N = 1..8, 24 cases)", float(f4["ls_bound_violations"]), 0.0),
        C.claim("R2-FD4a-c", "The float64 closed form is within gamma_{3N+4} of the exact rational coefficients",
                "number of violations (N = 1..8, 24 cases)", float(f4["closed_form_bound_violations"]), 0.0),
        C.claim("R2-FD5-a", "Round-1 FD-5 failure reproduced (same seed)", "max relative difference",
                f5["round1_reproduced_max_rel"], 1e-13, le=False,
                note="reproduction of a failure: verified means the failure is reproduced (value >= 1e-13)"),
        C.claim("R2-FD5-b", "Measured errors of both Farrow forms lie within their a-priori rounding bounds",
                "number of violations (N = 1..8, two forms)", float(f5["bound_violations"]), 0.0),
        C.claim("R2-FD5-c", "Centred form meets the original FD-5 tolerance for N = 1..8", "max relative error",
                f5["centred_max_rel_error_N_le_8"], TOL_CENTRED),
    ]
    payload = {"purpose": __doc__.splitlines()[0],
               "tolerances_declared_before_run": {"order_match": TOL_ORDER_MATCH, "series_coeff": TOL_SERIES_COEFF,
                                                  "zl3x_factor_u_over_e": ZL3X_FACTOR,
                                                  "ls_dimension_factor": LS_DIM_FACTOR, "centred": TOL_CENTRED},
               "round1_files_unchanged": ["results/research/m2_4/zoh_linear_response.json",
                                          "results/research/m2_4/fractional_delay.json"],
               "claims": claims, "ZL-3": z, "FD-4a": f4, "FD-5": f5}
    payload["provenance"] = C.provenance("round2_failed_checks.py", t0)
    path = C.write_result("round2_failed_checks", payload)
    C.summarise("round2_failed_checks", claims)
    print(f"  ZL-3 thresholds x*(0.05): {z['thresholds']}")
    print(f"  FD-4a log10 kappa growth per order: {f4['log10_kappa_growth_per_order']:.3f}; "
          f"N with kappa u > 1e-8: {f4['N_where_kappa_u_exceeds_1e-8']}")
    for r in f5["rows"]:
        print(f"  FD-5 N={r['N']}: kappa mono {r['kappa2_vandermonde_monomial']:.2e} centred "
              f"{r['kappa2_vandermonde_centred']:.2e}; amplification {r['max_amplification_monomial']:.2e} / "
              f"{r['max_amplification_centred']:.2e}; err {r['measured_max_rel_error_monomial']:.1e} / "
              f"{r['measured_max_rel_error_centred']:.1e}")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
