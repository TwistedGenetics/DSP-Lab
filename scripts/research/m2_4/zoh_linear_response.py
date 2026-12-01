#!/usr/bin/env python3
"""M2.4 research verification: zero-order hold (ZOH) and linear-interpolation responses, variable-rate playback.

Claims under test (docs/M2_4_IMPLEMENTATION_PLAN.md, R3 REF-ZOH, REF-LIN, REF-PLAYBACK):
  ZL-1  Discrete hold by Q (h = ones(Q)): H(e^{jw}) = e^{-jw(Q-1)/2} sin(wQ/2) / sin(w/2)  (Dirichlet form).
  ZL-2  Discrete linear interpolation by Q (centred triangle, 2Q - 1 taps, h[j] = 1 - |j|/Q):
        H(e^{jw}) = (1/Q) (sin(wQ/2) / sin(w/2))^2  (real; zero phase about the centre).
  ZL-3  Continuous limits: (1/Q)|H_hold(2 pi nu / Q)| -> |sinc(nu)| and (1/Q) H_lin(2 pi nu / Q) -> sinc^2(nu), with
        relative magnitude error (pi nu / Q)/sin(pi nu / Q) - 1 (hold) and its square minus one (linear): order Q^-2.
  ZL-4  Image-to-intended amplitude ratio of a hold by Q, image order k: |sin(pi nu/Q) / sin(pi (k +- nu)/Q)|
        (continuous limit nu / (k +- nu)), checked against the measured lines of the hold device.
  ZL-5  Variable-rate playback of a periodic loop at a rational ratio rho = P/Q (read positions n rho), evaluated
        sample by sample with drop-sample (ZOH) and linear interpolation, is identical to the L/M converter with
        L = Q, M = P and prototype h[j] = k_c(j/Q); its lines follow the exact L/M image map.
  ZL-6  Poisson summation: Q sum_t K(nu + tQ) (symmetric partial sums) equals the DTFT of the kernel sampled at 1/Q:
        for the triangle exactly (1/Q) sin^2(pi nu)/sin^2(pi nu/Q); for the hold only with half-value end taps
        [1/2, 1, ..., 1, 1/2]: e^{-j pi nu} sin(pi nu) cot(pi nu / Q). The device hold ones(Q) differs from the
        half-value form by the factor 1/cos(pi nu / Q) in magnitude (mutation counterexample: a sinc model of a
        discrete hold).

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/zoh_linear_response.py
"""
from __future__ import annotations

import time
from fractions import Fraction
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np

import lm_image_map as LM  # exact L/M map (same directory; provisional research reference)

TOL_REL = 1e-12            # closed forms against direct sums (declared before the first run)
TOL_ORDER = 0.05           # |observed convergence order - 2| for ZL-3
TOL_LINES = 1e-11          # measured lines against the map, relative to A (as LM-1)


def nonzero_grid(n: int) -> np.ndarray:
    w = np.linspace(0.0, 2 * np.pi, n, endpoint=False)[1:]
    return w[np.abs(np.sin(w / 2)) > 1e-3]


def zl1_zl2() -> dict[str, Any]:
    rows = []
    for Q in (2, 3, 4, 8, 64, 147):
        w = nonzero_grid(4096)
        hold = np.ones(Q)
        d_hold = C.dtft_grid(hold, 0, w)
        cf_hold = np.exp(-1j * w * (Q - 1) / 2) * np.sin(w * Q / 2) / np.sin(w / 2)
        j = np.arange(-(Q - 1), Q)
        tri = 1.0 - np.abs(j) / Q
        d_lin = C.dtft_grid(tri, -(Q - 1), w)
        cf_lin = (np.sin(w * Q / 2) / np.sin(w / 2)) ** 2 / Q
        rows.append({"Q": Q, "hold_rel": float(np.max(np.abs(d_hold - cf_hold)) / Q),
                     "linear_rel": float(np.max(np.abs(d_lin - cf_lin)) / Q),
                     "linear_max_imag": float(np.max(np.abs(d_lin.imag)) / Q)})
    return {"rows": rows, "max": max(max(r["hold_rel"], r["linear_rel"]) for r in rows)}


def zl3() -> dict[str, Any]:
    nus = np.array([0.3, 0.7, 1.3, 2.6])
    Qs = [8, 16, 32, 64, 128, 256, 512]
    err_hold, err_lin = [], []
    for Q in Qs:
        w = 2 * np.pi * nus / Q
        hold = np.abs(np.sin(w * Q / 2) / np.sin(w / 2)) / Q
        lin = (np.sin(w * Q / 2) / np.sin(w / 2)) ** 2 / Q / Q
        s = np.sinc(nus)
        err_hold.append(np.abs(hold / np.abs(s) - 1))
        err_lin.append(np.abs(lin / s ** 2 - 1))
        # closed-form error, for comparison
    eh, el = np.array(err_hold), np.array(err_lin)
    order_h = np.log2(eh[:-1] / eh[1:])
    order_l = np.log2(el[:-1] / el[1:])
    pred_h = (np.pi * nus / Qs[-1]) / np.sin(np.pi * nus / Qs[-1]) - 1
    # exact error formulas at every (Q, nu): hold x/sin(x) - 1, linear (x/sin(x))^2 - 1, x = pi nu / Q
    xq = np.pi * nus[None, :] / np.array(Qs, dtype=float)[:, None]
    cf_h = xq / np.sin(xq) - 1
    cf_l = (xq / np.sin(xq)) ** 2 - 1
    exact_match = float(max(np.max(np.abs(eh - cf_h) / cf_h), np.max(np.abs(el - cf_l) / cf_l)))
    # order restricted to the asymptotic regime x = pi nu / Q_small <= 0.1 (scope added after the first run)
    asym = xq[:-1] <= 0.1
    order_dev_asym = float(max(np.max(np.abs(order_h - 2)[asym]), np.max(np.abs(order_l - 2)[asym])))
    return {"exact_error_formula_max_rel_mismatch": exact_match, "order_deviation_where_x_le_0.1": order_dev_asym,
            "n_pairs_where_x_le_0.1": int(np.count_nonzero(asym)),"nu": nus.tolist(), "Q": Qs, "hold_rel_error": eh.tolist(), "linear_rel_error": el.tolist(),
            "hold_order": order_h.tolist(), "linear_order": order_l.tolist(),
            "hold_error_closed_form_at_Qmax": pred_h.tolist(),
            "hold_error_closed_form_match_at_Qmax": float(np.max(np.abs(eh[-1] - pred_h) / pred_h)),
            "max_order_deviation": float(max(np.max(np.abs(order_h - 2)), np.max(np.abs(order_l - 2))))}


def zl4() -> dict[str, Any]:
    """Hold by Q as the L/M converter L = Q, M = 1: measured image lines against the closed-form ratio."""
    rows = []
    fs = Fraction(48000)
    for (Q, n_in, c) in [(2, 256, 37), (4, 256, 37), (8, 128, 21)]:
        h = np.ones(Q)
        x = np.cos(2 * np.pi * np.mod(c * np.arange(n_in), n_in) / n_in)
        y = C.lm_direct(x, h, 0, Q, 1, n_in * Q, periodic=True)
        meas = C.measured_lines(y)
        nu = c / n_in
        worst_closed, worst_limit = 0.0, 0.0
        for k in range(1, Q // 2 + 1):
            for sgn in (-1, +1):
                b = k * n_in + sgn * c
                if not 0 < b < n_in * Q / 2:
                    continue
                ratio_meas = abs(meas[b]) / abs(meas[c])
                ratio_cf = abs(np.sin(np.pi * nu / Q) / np.sin(np.pi * (k + sgn * nu) / Q))
                ratio_lim = nu / (k + sgn * nu)
                worst_closed = max(worst_closed, abs(ratio_meas - ratio_cf) / ratio_cf)
                worst_limit = max(worst_limit, abs(ratio_meas - ratio_lim) / ratio_lim)
        rows.append({"Q": Q, "nu": nu, "max_rel_error_discrete_closed_form": worst_closed,
                     "max_rel_deviation_from_continuous_limit": worst_limit})
    return {"rows": rows, "max": max(r["max_rel_error_discrete_closed_form"] for r in rows)}


def playback(x: np.ndarray, P: int, Q: int, n_out: int, kind: str) -> np.ndarray:
    """Naive sampler playback of a periodic loop: read position t_n = n P / Q (exact integer arithmetic)."""
    n = np.arange(n_out, dtype=np.int64)
    i = np.floor_divide(n * P, Q)
    frac = np.mod(n * P, Q) / Q
    N = x.size
    if kind == "drop_sample":
        return x[np.mod(i, N)]
    return (1.0 - frac) * x[np.mod(i, N)] + frac * x[np.mod(i + 1, N)]


def zl5() -> dict[str, Any]:
    rows = []
    fs = Fraction(48000)
    for kind in ("drop_sample", "linear"):
        for (P, Q, n_in, tones) in [(7, 5, 7 * 40, [(37, 1.0, 0.4)]), (3, 8, 3 * 96, [(53, 1.0, -0.2), (90, 0.5, 1.0)]),
                                    (5, 4, 5 * 64, [(101, 1.0, 0.0)])]:
            n_out = n_in * Q // P
            k = np.arange(n_in)
            x = sum(a * np.cos(2 * np.pi * np.mod(c * k, n_in) / n_in + p) for c, a, p in tones)
            y_play = playback(x, P, Q, n_out, kind)
            if kind == "drop_sample":
                h, j0 = np.ones(Q), 0
            else:
                j = np.arange(-(Q - 1), Q)
                h, j0 = 1.0 - np.abs(j) / Q, -(Q - 1)
            y_lm = C.lm_direct(x, h, j0, Q, P, n_out, periodic=True)
            meas = C.measured_lines(y_play)
            pred, table = LM.predict(Q, P, fs, n_in, tones, h, j0)
            a = max(t[1] for t in tones)
            pb = sorted(pred)
            other = np.ones(meas.size, bool)
            other[pb] = False
            rows.append({"kind": kind, "rho": f"{P}/{Q}", "n_in": n_in, "n_out": n_out,
                         "tones": [t[0] for t in tones],
                         "playback_vs_LM_max_abs": float(np.max(np.abs(y_play - y_lm))),
                         "lines_max_abs_error_rel_A": max(abs(meas[b] - pred[b]) for b in pb) / a,
                         "other_bins_max_rel_A": float(np.max(np.abs(meas[other]))) / a if other.any() else 0.0,
                         "n_components": len(table), "n_bins": len(pb),
                         "largest_non_intended_db_re_A": float(20 * np.log10(max(
                             t["abs_amplitude"] for t in table if t["class"] != "intended") / a))})
    return {"rows": rows,
            "max_identity": max(r["playback_vs_LM_max_abs"] for r in rows),
            "max_lines": max(max(r["lines_max_abs_error_rel_A"], r["other_bins_max_rel_A"]) for r in rows)}


def zl6() -> dict[str, Any]:
    nus = np.array([0.15, 0.45, 0.8, 1.3, 2.7])
    out: dict[str, Any] = {"nu": nus.tolist(), "rows": []}
    worst_id = 0.0
    for Q in (2, 4, 8, 64):
        w = 2 * np.pi * nus / Q
        # sampled kernels
        hold_dev = C.dtft_grid(np.ones(Q), 0, w)                                  # device hold
        halfend = np.ones(Q + 1)
        halfend[0] = halfend[-1] = 0.5
        hold_he = C.dtft_grid(halfend, 0, w)
        cf_he = np.exp(-1j * np.pi * nus) * np.sin(np.pi * nus) / np.tan(np.pi * nus / Q)
        j = np.arange(-(Q - 1), Q)
        lin = C.dtft_grid(1.0 - np.abs(j) / Q, -(Q - 1), w)
        cf_lin = np.sin(np.pi * nus) ** 2 / np.sin(np.pi * nus / Q) ** 2 / Q
        conv = []
        for T in (2 ** 6, 2 ** 9, 2 ** 12, 2 ** 15):
            t = np.arange(-T, T + 1)[:, None]
            v = nus[None, :] + t * Q
            K_hold = np.exp(-1j * np.pi * v) * np.sinc(v)
            K_lin = np.sinc(v) ** 2
            S_hold = Q * K_hold.sum(axis=0)
            S_lin = Q * K_lin.sum(axis=0)
            conv.append({"T": T, "hold_halfend_err": float(np.max(np.abs(S_hold - hold_he))),
                         "linear_err": float(np.max(np.abs(S_lin - lin)))})
        id_err = max(float(np.max(np.abs(hold_he - cf_he))), float(np.max(np.abs(lin - cf_lin))))
        worst_id = max(worst_id, id_err / Q)
        ratio = np.abs(hold_dev) / np.abs(hold_he)
        out["rows"].append({
            "Q": Q, "closed_forms_vs_direct_rel": id_err / Q, "poisson_partial_sums": conv,
            "device_hold_over_halfend_magnitude": ratio.tolist(),
            "predicted_factor_1_over_cos": (1 / np.abs(np.cos(np.pi * nus / Q))).tolist(),
            "factor_match_rel": float(np.max(np.abs(ratio - 1 / np.abs(np.cos(np.pi * nus / Q))))),
            "max_device_vs_sinc_model_db": float(np.max(np.abs(20 * np.log10(ratio))))})
    out["closed_forms_max_rel"] = worst_id
    out["poisson_final_max_err"] = max(max(r["poisson_partial_sums"][-1]["hold_halfend_err"],
                                           r["poisson_partial_sums"][-1]["linear_err"]) for r in out["rows"])
    out["factor_match_max"] = max(r["factor_match_rel"] for r in out["rows"])
    return out


def main() -> None:
    t0 = time.perf_counter()
    r12, r3, r4, r5, r6 = zl1_zl2(), zl3(), zl4(), zl5(), zl6()
    claims = [
        C.claim("ZL-1/2", "Hold (Dirichlet) and linear-interpolation (squared Dirichlet / Q) closed forms equal the "
                "direct DTFT of their taps", "max relative difference", r12["max"], TOL_REL),
        C.claim("ZL-3", "Continuous limits sinc and sinc^2 approached with order Q^-2 (pre-declared scope: Q >= 8, "
                "nu up to 2.6)", "max |observed order - 2|", r3["max_order_deviation"], TOL_ORDER,
                note="fails: at Q = 8, nu = 2.6 (x = pi nu/Q = 1.02) the error is pre-asymptotic; scope mis-specified "
                     "before the first run. Kept as recorded; see ZL-3x and ZL-3o"),
        C.claim("ZL-3x", "Exact relative magnitude errors x/sin(x) - 1 (hold) and (x/sin(x))^2 - 1 (linear), "
                "x = pi nu/Q, at every tested Q and nu (added after the first run)", "max relative mismatch",
                r3["exact_error_formula_max_rel_mismatch"], 1e-6),
        C.claim("ZL-3o", "Order 2 within 0.05 where x <= 0.1 (scope added after the first run)",
                "max |observed order - 2|", r3["order_deviation_where_x_le_0.1"], TOL_ORDER),
        C.claim("ZL-4", "Hold image-to-intended ratio |sin(pi nu/Q)/sin(pi(k+-nu)/Q)| matches measured lines",
                "max relative error", r4["max"], 1e-9),
        C.claim("ZL-5a", "Rational-ratio playback (drop-sample, linear) == L/M converter with h[j] = k_c(j/Q)",
                "max abs difference", r5["max_identity"], 1e-13),
        C.claim("ZL-5b", "Playback lines follow the exact L/M map; nothing else present",
                "max error relative to A", r5["max_lines"], TOL_LINES),
        C.claim("ZL-6a", "Half-value hold and triangle: closed forms equal direct DTFT", "max relative difference",
                r6["closed_forms_max_rel"], TOL_REL),
        C.claim("ZL-6b", "Poisson partial sums (T = 2^15) converge to the sampled-kernel DTFT",
                "max abs difference at T = 2^15", r6["poisson_final_max_err"], 1e-3,
                note="the hold sum converges as 1/T (conditionally); see the convergence record"),
        C.claim("ZL-6c", "Device hold / half-value hold magnitude = 1/|cos(pi nu/Q)|", "max abs difference",
                r6["factor_match_max"], 1e-12),
    ]
    payload = {"purpose": __doc__.splitlines()[0], "tolerances_declared_before_run": {
        "closed_form_rel": TOL_REL, "order": TOL_ORDER, "lines_rel_A": TOL_LINES}, "claims": claims,
        "ZL-1/2": r12, "ZL-3": r3, "ZL-4": r4, "ZL-5": r5, "ZL-6": r6}
    payload["provenance"] = C.provenance("zoh_linear_response.py", t0)
    path = C.write_result("zoh_linear_response", payload)
    C.summarise("zoh_linear_response", claims)
    for r in r6["rows"]:
        print(f"  Q={r['Q']}: device hold vs sinc (half-value) model differs by up to "
              f"{r['max_device_vs_sinc_model_db']:.2f} dB at the tested nu")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
