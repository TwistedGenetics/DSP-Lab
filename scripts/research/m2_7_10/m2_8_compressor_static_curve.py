#!/usr/bin/env python3
"""M2.8 research check V8-1: compressor static curve with a quadratic soft knee, and one-pole time-constant
conventions (deterministic, exact rational arithmetic where possible; no seeds).

Static curve (gain computer, dB domain), as reproduced from Giannoulis, Massberg and Reiss (JAES 60(6), 2012) by the
MathWorks "Dynamic Range Control" documentation (the paper itself was not read: AES paywall), threshold T (dB),
ratio R, knee width W (dB):
    y = x                                       for 2 (x - T) <  -W
    y = x + (1/R - 1) (x - T + W/2)^2 / (2 W)   for 2 |x - T| <=  W
    y = T + (x - T) / R                         for 2 (x - T) >   W

Claims checked (plan docs/M2_8_RESEARCH_PLAN.md, sections 2 and 6):
 1. Value and slope continuity at both knee edges, in exact rationals, for several (T, R, W), including R = infinity
    (limiter, 1/R = 0); expanders and gates are outside this check.
 2. Independent derivation: the knee segment equals the unique quadratic that matches value and slope of the two
    asymptotes at x = T -/+ W/2 (four conditions, three unknowns; the system is consistent), solved in exact rationals.
 3. Measurable identities used to define parameters from a measured curve: the asymptotes intersect at x = T
    (threshold = asymptote intersection, independent of W); the curve at x = T lies (1/R - 1) W / 8 dB below the
    lower asymptote; gain reduction starts at T - W/2 (onset is NOT the threshold); the knee curvature is
    (1/R - 1) / W per dB. Parameter recovery from exact samples by these identities.
 4. One-pole smoother y[n] = a y[n-1] + (1 - a) x[n], y[-1] = 0, unit step: y[n] = 1 - a^(n+1) exactly.
    With a = exp(-1/(tau fs)) the 63.2 % (1 - 1/e) point is at tau; the 10-90 % rise is tau ln 9; with
    a = exp(-ln 9 / (t fs)) (the 10-90 % convention of the MathWorks page) the 10-90 % rise is t. A crossing criterion
    "within delta dB of the final gain" applied to a gain step of D dB smoothed in the dB domain is reached after
    tau ln(D / delta): it depends on the step size, so an attack time is defined only together with its step and
    criterion (ANSI S3.22-2003 6.15.2 uses a 55 -> 90 dB SPL step and 3 dB for attack, 4 dB for release).

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_7_10/m2_8_compressor_static_curve.py
"""
from __future__ import annotations

import math
import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402


def gc(x: F, T: F, inv_r: F, W: F) -> F:
    """Static curve with 1/R given (inv_r = 0 for a limiter)."""
    if W == 0:
        return x if x <= T else T + (x - T) * inv_r
    if 2 * (x - T) < -W:
        return x
    if 2 * (x - T) > W:
        return T + (x - T) * inv_r
    return x + (inv_r - 1) * (x - T + W / 2) ** 2 / (2 * W)


def knee_piece(x: F, T: F, inv_r: F, W: F) -> F:
    return x + (inv_r - 1) * (x - T + W / 2) ** 2 / (2 * W)


def dknee(x: F, T: F, inv_r: F, W: F) -> F:
    return 1 + (inv_r - 1) * (x - T + W / 2) / W


def solve3(A: list[list[F]], b: list[F]) -> list[F]:
    """Exact Gaussian elimination for a 3x3 rational system."""
    M = [row[:] + [bi] for row, bi in zip(A, b)]
    for c in range(3):
        p = next(i for i in range(c, 3) if M[i][c] != 0)
        M[c], M[p] = M[p], M[c]
        for i in range(3):
            if i != c and M[i][c] != 0:
                f = M[i][c] / M[c][c]
                M[i] = [a - f * bc for a, bc in zip(M[i], M[c])]
    return [M[i][3] / M[i][i] for i in range(3)]


def hermite_quadratic(T: F, inv_r: F, W: F) -> tuple[list[F], F]:
    """Quadratic q(x) = c0 + c1 x + c2 x^2 with q(x0) = x0, q'(x0) = 1, q'(x1) = 1/R (three equations), then the
    residual of the fourth condition q(x1) = T + (x1 - T)/R (must be exactly 0 for consistency)."""
    x0, x1 = T - W / 2, T + W / 2
    A = [[F(1), x0, x0 * x0], [F(0), F(1), 2 * x0], [F(0), F(1), 2 * x1]]
    b = [x0, F(1), inv_r]
    c = solve3(A, b)
    resid = (c[0] + c[1] * x1 + c[2] * x1 * x1) - (T + (x1 - T) * inv_r)
    return c, resid


def main() -> int:
    ok = True
    out: dict = {"claims": {}}
    params = [(F(-20), F(1, 4), F(6)), (F(-12), F(1, 2), F(10)), (F(-30), F(1, 10), F(1, 2)),
              (F(-6), F(0), F(4)), (F(-18), F(2, 3), F(20))]  # (T dB, 1/R, W dB); 1/R = 0 is a limiter

    rows = []
    for T, inv_r, W in params:
        x0, x1 = T - W / 2, T + W / 2
        cont = {
            "value_lower_edge": knee_piece(x0, T, inv_r, W) - x0,
            "value_upper_edge": knee_piece(x1, T, inv_r, W) - (T + (x1 - T) * inv_r),
            "slope_lower_edge": dknee(x0, T, inv_r, W) - 1,
            "slope_upper_edge": dknee(x1, T, inv_r, W) - inv_r,
        }
        c, resid = hermite_quadratic(T, inv_r, W)
        # compare the Hermite quadratic with the knee formula at 7 rational points inside the knee
        pts = [x0 + W * F(i, 6) for i in range(7)]
        herm_diff = max(abs((c[0] + c[1] * x + c[2] * x * x) - knee_piece(x, T, inv_r, W)) for x in pts)
        # identities
        at_T_dev = gc(T, T, inv_r, W) - T
        at_T_pred = (inv_r - 1) * W / 8
        curvature = 2 * c[2]
        # parameter recovery from exact samples: slope above, asymptote intersection, deviation at T
        xa, xb = T + W, T + 2 * W
        slope_above = (gc(xb, T, inv_r, W) - gc(xa, T, inv_r, W)) / (xb - xa)
        intercept_above = gc(xa, T, inv_r, W) - slope_above * xa
        T_rec = intercept_above / (1 - slope_above)  # intersection with y = x
        W_rec = 8 * (gc(T_rec, T, inv_r, W) - T_rec) / (slope_above - 1)
        row = {"T_db": T, "inv_R": inv_r, "W_db": W, "continuity_residuals": cont,
               "hermite_coefficients": c, "hermite_fourth_condition_residual": resid,
               "hermite_vs_knee_max_abs_diff": herm_diff, "deviation_at_T_db": at_T_dev,
               "deviation_at_T_predicted_db": at_T_pred, "knee_curvature_per_db": curvature,
               "knee_curvature_predicted": (inv_r - 1) / W, "onset_of_gain_reduction_db": x0,
               "recovered": {"inv_R": slope_above, "T_db": T_rec, "W_db": W_rec}}
        row["pass"] = (all(v == 0 for v in cont.values()) and resid == 0 and herm_diff == 0
                       and at_T_dev == at_T_pred and curvature == (inv_r - 1) / W
                       and slope_above == inv_r and T_rec == T and W_rec == W)
        ok &= row["pass"]
        rows.append(row)
    out["claims"]["1_2_3_static_curve_exact"] = {"criterion": "exact rational equality (no tolerance)", "rows": rows}

    # 4: one-pole time-constant conventions (float64 recursion against the closed form)
    fs = 48000
    tau = 0.010
    n = 4 * int(tau * fs)
    a = math.exp(-1.0 / (tau * fs))
    y = np.empty(n)
    acc = 0.0
    for i in range(n):
        acc = a * acc + (1.0 - a) * 1.0
        y[i] = acc
    closed = -np.expm1((np.arange(n) + 1) * math.log(a))
    rec_err = float(np.max(np.abs(y - closed)))

    def first_at_or_above(level: float) -> int:
        return int(np.nonzero(y >= level)[0][0])

    i63 = first_at_or_above(1 - math.exp(-1))
    i10, i90 = first_at_or_above(0.1), first_at_or_above(0.9)
    # continuous-time predictions in samples (n + 1 = t fs), compared to within one sample of quantisation
    pred63 = tau * fs - 1
    pred_1090 = tau * fs * math.log(9)
    a9 = math.exp(-math.log(9) / (tau * fs))
    i10b = int(math.ceil(math.log(0.9) / math.log(a9) - 1))
    i90b = int(math.ceil(math.log(0.1) / math.log(a9) - 1))
    crossings = []
    for D, delta in ((35.0, 3.0), (35.0, 4.0), (20.0, 3.0), (10.0, 3.0), (6.0, 3.0)):
        # gain error in dB after a step of D dB smoothed in the dB domain: D a^(n+1); first n with D a^(n+1) <= delta
        n_cross = int(math.ceil(math.log(delta / D) / math.log(a) - 1))
        crossings.append({"step_db": D, "criterion_db": delta, "crossing_samples": n_cross,
                          "crossing_over_tau": (n_cross + 1) / (tau * fs), "predicted_ln_D_over_delta": math.log(D / delta)})
    tc = {"fs_hz": fs, "tau_s": tau, "recursion_vs_closed_max_abs": rec_err,
          "first_sample_at_63_2_percent": i63, "predicted_tau_fs_minus_1": pred63,
          "rise_10_90_samples": i90 - i10, "predicted_tau_fs_ln9": pred_1090,
          "ln9_convention_rise_10_90_samples": i90b - i10b, "ln9_convention_target_samples": tau * fs,
          "ratio_of_conventions_ln9": math.log(9), "step_size_dependent_crossings": crossings}
    tc["pass"] = (rec_err < 1e-12 and abs(i63 - pred63) <= 1 and abs((i90 - i10) - pred_1090) <= 1
                  and abs((i90b - i10b) - tau * fs) <= 1
                  and all(abs(c["crossing_over_tau"] - c["predicted_ln_D_over_delta"]) <= 1 / (tau * fs)
                          for c in crossings))
    ok &= tc["pass"]
    out["claims"]["4_time_constant_conventions"] = tc
    out["all_checks_pass"] = bool(ok)
    path = C.write_result("m2_8_compressor_static_curve", out)
    print(f"wrote {path}; all checks pass: {ok}")
    for r in rows:
        print(f"T={float(r['T_db'])} 1/R={float(r['inv_R'])} W={float(r['W_db'])}: pass={r['pass']}, "
              f"deviation at T={float(r['deviation_at_T_db']):.4f} dB")
    print({k: tc[k] for k in ("first_sample_at_63_2_percent", "rise_10_90_samples", "predicted_tau_fs_ln9")})
    print([(c["step_db"], c["criterion_db"], round(c["crossing_over_tau"], 4)) for c in crossings])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
