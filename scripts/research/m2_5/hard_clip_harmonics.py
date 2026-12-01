#!/usr/bin/env python3
"""M2.5 verification V2: closed-form harmonics of a hard-clipped (symmetric and asymmetric) sinusoid.

Derivation (plan section N3.2). Let x = A cos(u), clip(x) = min(max(x, -c_minus), c_plus) with 0 < c_plus, c_minus.
Write clip(x) = x - (x - c_plus)_+ + (-x - c_minus)_+, where (v)_+ = max(v, 0). For a clip level c < A, define the
clipping angle t = arccos(c / A) in (0, pi/2]; for c >= A the pulse is zero. The cosine-series coefficients of the
pulse p(u) = (A cos u - c)_+ (even in u; DC term p_0, harmonics p_k) are
    p_0 = (A / pi) (sin t - t cos t)
    p_1 = (A / pi) (t - sin t cos t)
    p_k = (2A / pi) [ sin((k-1)t) / (2(k-1)) + sin((k+1)t) / (2(k+1)) - cos t sin(k t) / k ],   k >= 2,
and (-x - c_minus)_+ is the same pulse shifted by pi, so its coefficients are (-1)^k p_k(t_minus). Hence
    DC    = -p_0(t_plus) + p_0(t_minus)                    (the DC shift of asymmetric clipping)
    b_1   = A - p_1(t_plus) - p_1(t_minus)
    b_k   = -p_k(t_plus) + (-1)^k p_k(t_minus),  k >= 2.
For symmetric clipping (t_plus = t_minus = t) even orders vanish and, for odd k >= 3,
    b_k = (2A / pi) [ sin((k+1)t) / (k(k+1)) - sin((k-1)t) / (k(k-1)) ],
with b_1 = (A / pi)(pi - 2t - sin 2t) + (4c / pi) sin t. Coefficients decay as 1/k^2 (slope discontinuity).

Checks:
 1. closed form against adaptive quadrature (scipy.integrate.quad with the kinks as break points), k = 0..41;
 2. symmetric compact formula against the general formula;
 3. limits: c -> 0 gives the square wave 4c/(pi k)(-1)^((k-1)/2) at small c relative; c >= A gives the identity;
 4. convergence of the periodic trapezoidal rule (an L-point DFT of one period), which for a kink converges only
    algebraically (order 2), unlike the geometric convergence for analytic nonlinearities (V5). The observed order p
    and the ratio of the true error of a(2L) to the successive difference |a(L) - a(2L)| are reported: they decide
    how a convergence record (contract C10) must be read for non-smooth references.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/hard_clip_harmonics.py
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


def pulse_coeff(amp: float, c: float, k: int) -> float:
    """Cosine coefficient k (k = 0: mean) of (A cos u - c)_+."""
    if c >= amp:
        return 0.0
    t = math.acos(c / amp)
    if k == 0:
        return amp / math.pi * (math.sin(t) - t * math.cos(t))
    if k == 1:
        return amp / math.pi * (t - math.sin(t) * math.cos(t))
    return 2.0 * amp / math.pi * (math.sin((k - 1) * t) / (2 * (k - 1)) + math.sin((k + 1) * t) / (2 * (k + 1))
                                  - math.cos(t) * math.sin(k * t) / k)


def clip_coeffs(amp: float, c_plus: float, c_minus: float, kmax: int) -> list[float]:
    out = [-pulse_coeff(amp, c_plus, 0) + pulse_coeff(amp, c_minus, 0)]
    for k in range(1, kmax + 1):
        v = -pulse_coeff(amp, c_plus, k) + (-1) ** k * pulse_coeff(amp, c_minus, k)
        if k == 1:
            v += amp
        out.append(v)
    return out


def symmetric_compact(amp: float, c: float, k: int) -> float:
    t = math.acos(min(c / amp, 1.0))
    if k % 2 == 0:
        return 0.0
    if k == 1:
        return amp / math.pi * (math.pi - 2 * t - math.sin(2 * t)) + 4 * c / math.pi * math.sin(t)
    return 2 * amp / math.pi * (math.sin((k + 1) * t) / (k * (k + 1)) - math.sin((k - 1) * t) / (k * (k - 1)))


def clip(x, c_plus, c_minus):
    return np.minimum(np.maximum(x, -c_minus), c_plus)


def trapezoid_alias_bound(variation: float, L: int, kmax: int) -> float:
    """A-priori bound on the trapezoidal (L-point DFT) error of every coefficient k <= kmax of a periodic function
    whose derivative has total variation V over one period: |b_j| <= V / (pi j^2) (two integrations by parts), and
    the L-point rule aliases b_{mL-k} and b_{mL+k}, m >= 1, onto b_k. Sum to m = 10^5 plus an integral tail."""
    m = np.arange(1, 100001, dtype=np.float64)
    worst = 0.0
    for k in range(kmax + 1):
        s = math.fsum(1.0 / (m * L - k) ** 2 + 1.0 / (m * L + k) ** 2)
        s += 2.0 / (L * L * 100000.0)  # tail: sum_{m > M} 2/(mL)^2 <= 2/(L^2 M), k << L
        worst = max(worst, variation / math.pi * s)
    return worst


QUAD_WARNINGS = []


def quad_coeffs(amp: float, c_plus: float, c_minus: float, kmax: int) -> list[float]:
    pts = []
    if c_plus < amp:
        pts.append(math.acos(c_plus / amp))
    if c_minus < amp:
        pts.append(math.pi - math.acos(c_minus / amp))
    out = []
    for k in range(kmax + 1):
        f = (lambda u, k=k: float(clip(amp * math.cos(u), c_plus, c_minus)) * math.cos(k * u))
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            val, est = integrate.quad(f, 0.0, math.pi, points=pts or None, limit=500, epsabs=1e-15, epsrel=1e-13)
        if w:
            QUAD_WARNINGS.append({"k": k, "c_plus": c_plus, "c_minus": c_minus, "quad_error_estimate": est,
                                  "warning": str(w[0].message).split(".")[0]})
        out.append(val / math.pi if k == 0 else 2.0 * val / math.pi)
    return out


def dft_coeffs(amp, c_plus, c_minus, L, kmax, offset=0.123456789):
    """Periodic trapezoidal rule: L samples per period at u_m = 2 pi (m + offset) / L (offset avoids sampling the
    kink at the same grid position for every L)."""
    u = 2.0 * math.pi * (np.arange(L) + offset) / L
    y = clip(amp * np.cos(u), c_plus, c_minus)
    X = np.fft.rfft(y)
    ph = np.exp(-1j * 2.0 * math.pi * np.arange(kmax + 1) * offset / L)  # undo the grid offset
    c = X[: kmax + 1] * ph
    out = [float(c[0].real) / L] + [2.0 * float(c[k].real) / L for k in range(1, kmax + 1)]
    return out


def main() -> None:
    kmax = 41
    configs = [
        ("symmetric c = 0.9 A", 1.0, 0.9, 0.9),
        ("symmetric c = 0.5 A", 1.0, 0.5, 0.5),
        ("symmetric c = 0.1 A", 1.0, 0.1, 0.1),
        ("asymmetric c+ = 0.6 A, c- = 0.9 A", 1.0, 0.6, 0.9),
        ("one-sided c+ = 0.3 A, c- = 2 A (no negative clipping)", 1.0, 0.3, 2.0),
        ("no clipping c = 1.2 A", 1.0, 1.2, 1.2),
    ]
    cases = []
    worst_quad = worst_compact = 0.0
    for name, amp, cp, cm in configs:
        cf = clip_coeffs(amp, cp, cm, kmax)
        q = quad_coeffs(amp, cp, cm, kmax)
        e_quad = max(abs(a - b) for a, b in zip(cf, q))
        worst_quad = max(worst_quad, e_quad)
        e_comp = None
        if cp == cm:
            e_comp = max(abs(cf[k] - symmetric_compact(amp, cp, k)) for k in range(1, kmax + 1))
            worst_compact = max(worst_compact, e_comp)
        # convergence of the trapezoidal (DFT) rule
        conv = []
        Ls = [2 ** p for p in range(7, 17)]
        prev = None
        for L in Ls:
            d = dft_coeffs(amp, cp, cm, L, 15)
            err = max(abs(a - b) for a, b in zip(d, cf[:16]))
            # total variation of the derivative of the clipped cosine over one period is 4A (see plan N3.2)
            row = {"L": L, "max_abs_error_k_le_15": err,
                   "a_priori_bound_k_le_15": trapezoid_alias_bound(4.0 * amp, L, 15)}
            row["within_bound"] = err <= row["a_priori_bound_k_le_15"]
            if prev is not None:
                row["successive_difference"] = max(abs(a - b) for a, b in zip(d, prev))
            conv.append(row)
            prev = d
        orders = [math.log2(conv[i]["max_abs_error_k_le_15"] / conv[i + 1]["max_abs_error_k_le_15"])
                  for i in range(len(conv) - 1)
                  if conv[i + 1]["max_abs_error_k_le_15"] > 0 and conv[i]["max_abs_error_k_le_15"] > 1e-15]
        ratios = [conv[i]["max_abs_error_k_le_15"] / conv[i]["successive_difference"]
                  for i in range(1, len(conv)) if conv[i].get("successive_difference", 0) > 0
                  and conv[i]["max_abs_error_k_le_15"] > 1e-15]
        cases.append({"name": name, "amplitude": amp, "c_plus": cp, "c_minus": cm,
                      "dc_shift_closed_form": cf[0], "coefficients_closed_form": cf,
                      "max_abs_error_vs_quad": e_quad, "max_abs_error_compact_vs_general": e_comp,
                      "even_orders_max_abs": max(abs(cf[k]) for k in range(2, kmax + 1, 2)),
                      "trapezoid_convergence": conv,
                      "observed_order_p": orders,
                      "error_of_a2L_over_successive_difference": ratios})

    # square-wave limit: c -> 0, b_k / c -> 4/(pi k) (-1)^((k-1)/2)
    c_small = 1e-6
    sq = clip_coeffs(1.0, c_small, c_small, 9)
    sq_err = max(abs(sq[k] / c_small - 4 / (math.pi * k) * (-1) ** ((k - 1) // 2)) for k in (1, 3, 5, 7, 9))

    # 1/k^2 envelope: k^2 |b_k| bounded for symmetric c = 0.5
    cf = clip_coeffs(1.0, 0.5, 0.5, 401)
    env = max(k * k * abs(cf[k]) for k in range(3, 402, 2))

    payload = {
        "claim": "closed-form Fourier coefficients of the hard-clipped sinusoid (symmetric and asymmetric, with DC "
                 "shift); trapezoidal-rule convergence order for a kink",
        "cases": cases,
        "square_wave_limit_max_rel_error": sq_err,
        "max_k2_abs_bk_symmetric_c0p5_k_le_401": env,
        "bound_4A_over_pi": 4.0 / math.pi,
        "quad_roundoff_warnings": QUAD_WARNINGS,
        "summary": {"max_abs_error_closed_form_vs_quad": worst_quad,
                    "max_abs_error_compact_vs_general": worst_compact,
                    "square_wave_limit_max_rel_error": sq_err,
                    "trapezoid_error_within_a_priori_bound_all": all(r["within_bound"] for cs in cases
                                                                     for r in cs["trapezoid_convergence"]),
                    "max_error_of_a2L_over_successive_difference": max(
                        (max(cs["error_of_a2L_over_successive_difference"]) for cs in cases
                         if cs["error_of_a2L_over_successive_difference"]), default=None)},
    }
    path = C.write_result("hard_clip_harmonics", payload)
    print("V2 hard-clip closed-form harmonics")
    print(f"  max |closed form - adaptive quadrature| (6 configurations, k <= {kmax}) = {worst_quad:.3e}")
    print(f"  max |symmetric compact - general| = {worst_compact:.3e}; square-wave limit rel. error = {sq_err:.3e}")
    for cs in cases:
        p = cs["observed_order_p"]
        r = cs["error_of_a2L_over_successive_difference"]
        ptxt = f"{min(p):.2f}..{max(p):.2f}" if p else "n/a (exact)"
        rtxt = f"{min(r):.2f}..{max(r):.2f}" if r else "n/a"
        print(f"  {cs['name']}: DC {cs['dc_shift_closed_form']:+.6f}; trapezoid order p = {ptxt}; "
              f"err(a_2L)/|a_L - a_2L| = {rtxt}")
    print(f"  max k^2 |b_k| (c = 0.5, odd k <= 401) = {env:.4f} <= 4/pi = {4 / math.pi:.4f}")
    print(f"  trapezoid error within the a-priori V/(pi k^2) aliasing bound in every row: "
          f"{payload['summary']['trapezoid_error_within_a_priori_bound_all']}")
    print(f"  quad round-off warnings (recorded): {len(QUAD_WARNINGS)}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
