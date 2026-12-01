#!/usr/bin/env python3
"""M2.5 verification V3: two-tone intermodulation products of polynomial nonlinearities (exact combinatorics).

Claim (plan section N3.4). For g(x) = sum_n a_n x^n and x = A1 cos(u1 + p1) + A2 cos(u2 + p2), writing
cos v = (e^{jv} + e^{-jv}) / 2, the term x^n is
    sum over (r1, s1, r2, s2) >= 0 with r1 + s1 + r2 + s2 = n of
        n! / (r1! s1! r2! s2!) (A1/2)^{r1+s1} (A2/2)^{r2+s2} e^{j[(r1-s1)(u1+p1) + (r2-s2)(u2+p2)]}.
Grouping by (m1, m2) = (r1 - s1, r2 - s2) gives the coefficient E(m1, m2) of e^{j(m1 u1 + m2 u2)}; the product at
f = m1 f1 + m2 f2 > 0 has the cosine-phase complex amplitude (contract C3) c = 2 E(m1, m2) e^{j(m1 p1 + m2 p2)}
(the conjugate pair (-m1, -m2) carries the conjugate). The order of the product is |m1| + |m2|; a term a_n x^n
contributes only to orders q <= n with q = n (mod 2), with an amplitude proportional to A1^{n1} A2^{n2}, n1 + n2 = n.
Coefficients are exact rationals for rational A1, A2, a_n.

Checks:
 1. a coherent plan (integer bins k1, k2 on an N-point grid, rectangular window) in which every product of order
    <= the polynomial degree lies on a distinct bin strictly between DC and Nyquist (verified in exact integer
    arithmetic before use); the exact complex amplitudes against a direct (own-code) DFT and numpy.fft.rfft;
 2. the familiar closed forms for a cubic (IM2 a2 A1 A2; IM3 (3/4) a3 A1^2 A2; compression and cross-compression of the
    fundamental a3((3/4)A1^3 + (3/2)A1 A2^2); DC a2 (A1^2 + A2^2) / 2);
 3. level dependence: the 2f1 - f2 product of a quintic has slope 3 dB/dB only asymptotically at low level
    (a5 contributes A^5 terms); slopes are reported at several levels;
 4. configuration examples with the SMPTE RP 120 frequencies (60 Hz and 7 kHz, high tone 12 dB below the low tone) and an
    equal-level close pair (19 and 20 kHz, the twin-tone layout described for CCIF and difference-frequency methods)
    on a coherent 1 Hz grid at fs = 48 kHz; the products are listed with the predicted levels for a stated cubic. The
    standards' own IMD ratio definitions are NOT verified here (AES17 and IEC 60268-3 texts not read).

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/two_tone_imd_polynomial.py
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from fractions import Fraction
from math import factorial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402


def product_table(coeffs: list[Fraction], A1: Fraction, A2: Fraction) -> dict[tuple[int, int], Fraction]:
    """E(m1, m2): exact coefficient of exp(j(m1 u1 + m2 u2)) in g(x)."""
    E: dict[tuple[int, int], Fraction] = defaultdict(Fraction)
    for n, a_n in enumerate(coeffs):
        if a_n == 0:
            continue
        for r1 in range(n + 1):
            for s1 in range(n + 1 - r1):
                for r2 in range(n + 1 - r1 - s1):
                    s2 = n - r1 - s1 - r2
                    mult = factorial(n) // (factorial(r1) * factorial(s1) * factorial(r2) * factorial(s2))
                    E[(r1 - s1, r2 - s2)] += a_n * mult * (A1 / 2) ** (r1 + s1) * (A2 / 2) ** (r2 + s2)
    return dict(E)


def positive_products(E, f1, f2):
    """Map positive-frequency products to their complex-amplitude magnitude coefficient 2 E (exact) and order."""
    out = {}
    for (m1, m2), e in E.items():
        f = m1 * f1 + m2 * f2
        if f > 0 and e != 0:
            out[(m1, m2)] = {"f": f, "c_abs_exact": 2 * e, "order": abs(m1) + abs(m2)}
        elif f == 0 and (m1, m2) == (0, 0):
            out[(0, 0)] = {"f": 0, "c_abs_exact": e, "order": 0}
    return out


def plan_collision_free(k1: int, k2: int, n: int, order: int) -> dict:
    """Every (m1, m2) with |m1| + |m2| <= order and positive frequency maps to a distinct bin in (0, N/2)."""
    seen = {}
    problems = []
    for m1 in range(-order, order + 1):
        for m2 in range(-order, order + 1):
            if abs(m1) + abs(m2) > order or (m1, m2) == (0, 0):
                continue
            b = m1 * k1 + m2 * k2
            if b <= 0:
                if b == 0:
                    problems.append(("zero", m1, m2))
                continue
            if b >= n // 2:
                problems.append(("at_or_above_nyquist", m1, m2, b))
            if b in seen:
                problems.append(("collision", seen[b], (m1, m2), b))
            seen[b] = (m1, m2)
    return {"ok": not problems, "problems": problems[:10], "distinct_bins": len(seen)}


def run_case(name, coeffs, A1, A2, p1, p2, k1, k2, n):
    deg = len(coeffs) - 1
    plan = plan_collision_free(k1, k2, n, deg)
    if not plan["ok"]:
        raise SystemExit(f"plan not collision-free for {name}: {plan['problems']}")
    m = np.arange(n, dtype=np.int64)
    u1 = 2.0 * math.pi * ((k1 * m) % n).astype(np.float64) / n
    u2 = 2.0 * math.pi * ((k2 * m) % n).astype(np.float64) / n
    x = float(A1) * np.cos(u1 + p1) + float(A2) * np.cos(u2 + p2)
    y = np.zeros(n)
    for a in reversed([float(c) for c in coeffs]):
        y = y * x + a
    E = product_table(coeffs, A1, A2)
    prods = positive_products(E, k1, k2)
    bins = sorted({v["f"] for v in prods.values()})
    Xd = dict(zip(bins, C.direct_dft_bins(y, bins)))
    Xf = np.fft.rfft(y)
    worst_d = worst_f = 0.0
    table = []
    for (m1, m2), v in sorted(prods.items(), key=lambda kv: kv[1]["f"]):
        b = v["f"]
        expected = float(v["c_abs_exact"]) * complex(math.cos(m1 * p1 + m2 * p2), math.sin(m1 * p1 + m2 * p2))
        got_d = C.complex_amplitude_from_bin(Xd[b], n, b)
        got_f = C.complex_amplitude_from_bin(Xf[b], n, b)
        worst_d = max(worst_d, abs(got_d - expected))
        worst_f = max(worst_f, abs(got_f - expected))
        table.append({"m1": m1, "m2": m2, "order": v["order"], "bin": b, "c_abs_exact": v["c_abs_exact"],
                      "expected": expected, "direct_dft": got_d})
    # energy outside predicted bins (must be rounding only)
    mask = np.ones(Xf.size, dtype=bool)
    mask[bins] = False
    leak = float(np.max(np.abs(Xf[mask]))) * 2.0 / n
    return {"name": name, "coefficients": coeffs, "A1": A1, "A2": A2, "phases_rad": [p1, p2],
            "bins": [k1, k2], "N": n, "plan": plan, "n_products": len(table),
            "max_abs_error_direct_dft": worst_d, "max_abs_error_numpy_rfft": worst_f,
            "max_amplitude_outside_predicted_bins": leak, "products": table}


def cubic_closed_forms() -> dict:
    a1, a2, a3 = Fraction(1), Fraction(1, 7), Fraction(-2, 9)
    A1, A2 = Fraction(1, 3), Fraction(1, 5)
    E = product_table([Fraction(0), a1, a2, a3], A1, A2)
    c = lambda m1, m2: 2 * E[(m1, m2)]  # noqa: E731
    checks = {
        "IM2 f2-f1 = a2 A1 A2": c(-1, 1) == a2 * A1 * A2,
        "IM2 f1+f2 = a2 A1 A2": c(1, 1) == a2 * A1 * A2,
        "H2 2f1 = a2 A1^2 / 2": c(2, 0) == a2 * A1 ** 2 / 2,
        "IM3 2f1-f2 = (3/4) a3 A1^2 A2": c(2, -1) == Fraction(3, 4) * a3 * A1 ** 2 * A2,
        "IM3 2f2-f1 = (3/4) a3 A1 A2^2": c(-1, 2) == Fraction(3, 4) * a3 * A1 * A2 ** 2,
        "IM3 2f1+f2 = (3/4) a3 A1^2 A2": c(2, 1) == Fraction(3, 4) * a3 * A1 ** 2 * A2,
        "H3 3f1 = a3 A1^3 / 4": c(3, 0) == a3 * A1 ** 3 / 4,
        "fundamental f1 = a1 A1 + a3 ((3/4) A1^3 + (3/2) A1 A2^2)":
            c(1, 0) == a1 * A1 + a3 * (Fraction(3, 4) * A1 ** 3 + Fraction(3, 2) * A1 * A2 ** 2),
        "DC = a2 (A1^2 + A2^2) / 2": E[(0, 0)] == a2 * (A1 ** 2 + A2 ** 2) / 2,
    }
    return {"a": [a1, a2, a3], "A1": A1, "A2": A2, "checks": checks, "all_true": all(checks.values())}


def level_slopes() -> dict:
    """2f1 - f2 product of g = x - (1/3) x^3 + (1/5) x^5 for equal tones A: slope d(20 log10|c|)/d(20 log10 A)."""
    coeffs = [Fraction(0), Fraction(1), Fraction(0), Fraction(-1, 3), Fraction(0), Fraction(1, 5)]
    out = []
    for A in (Fraction(1, 1000), Fraction(1, 100), Fraction(1, 10), Fraction(3, 10), Fraction(1, 2)):
        h = A / 1000
        c0 = abs(float(2 * product_table(coeffs, A, A)[(2, -1)]))
        c1 = abs(float(2 * product_table(coeffs, A + h, A + h)[(2, -1)]))
        slope = (math.log(c1) - math.log(c0)) / (math.log(float(A + h)) - math.log(float(A)))
        out.append({"A": float(A), "im3_abs": c0, "slope_db_per_db": slope})
    return {"polynomial": coeffs, "product": "2f1 - f2", "rows": out}


def folded_prediction(E, k1, k2, p1, p2, n):
    """PROVISIONAL research fold calculation (M2.3 owns the production fold calculator, contract C13): every
    product at unfolded bin b = m1 k1 + m2 k2 > 0 (plus DC) is folded to |r|, r = b - N round(b/N); it contributes
    its complex amplitude c if r > 0 and conj(c) if r < 0 (contract C3, M2.3 section 3.1); r = 0 or |r| = N/2 keeps
    Re(c) only. Contributions on one bin add coherently."""
    pred = defaultdict(complex)
    sources = defaultdict(list)
    for (m1, m2), e in E.items():
        b = m1 * k1 + m2 * k2
        if b < 0 or (b == 0 and (m1, m2) != (0, 0)) or e == 0:
            continue
        if (m1, m2) == (0, 0):
            pred[0] += float(e)
            sources[0].append((0, 0))
            continue
        c = 2.0 * float(e) * complex(math.cos(m1 * p1 + m2 * p2), math.sin(m1 * p1 + m2 * p2))
        m = round(b / n)
        r = b - m * n
        k = abs(r)
        if r == 0 or 2 * k == n:
            pred[k] += c.real
        else:
            pred[k] += c if r > 0 else c.conjugate()
        sources[k].append((m1, m2))
    return pred, sources


def standard_layouts() -> dict:
    """Coherent 1 Hz grids for two layouts, products of a stated cubic listed with exact levels. Where products
    exceed fs/2 they are folded with the provisional calculation above and collisions are listed."""
    a = [Fraction(0), Fraction(1), Fraction(1, 50), Fraction(-1, 20)]
    layouts = [
        ("SMPTE RP 120 frequencies: 60 Hz + 7 kHz, high tone 12.04 dB below (amplitude ratio 4:1), fs 48 kHz",
         60, 7000, Fraction(4, 10), Fraction(1, 10), 48000),
        ("close equal-level pair 19 kHz + 20 kHz, fs 192 kHz (every product of order <= 3 below fs/2)",
         19000, 20000, Fraction(1, 4), Fraction(1, 4), 192000),
        ("close equal-level pair 19 kHz + 20 kHz, fs 48 kHz (products above fs/2 fold)",
         19000, 20000, Fraction(1, 4), Fraction(1, 4), 48000),
    ]
    out = {}
    p1, p2 = 0.4, -1.1
    for name, f1, f2, A1, A2, fs in layouts:
        n = fs  # 1 Hz bins
        E = product_table(a, A1, A2)
        plan = plan_collision_free(f1, f2, n, 3)
        pred, sources = folded_prediction(E, f1, f2, p1, p2, n)
        m = np.arange(n, dtype=np.int64)
        x = (float(A1) * np.cos(2 * math.pi * ((f1 * m) % n) / n + p1)
             + float(A2) * np.cos(2 * math.pi * ((f2 * m) % n) / n + p2))
        y = x + float(a[2]) * x ** 2 + float(a[3]) * x ** 3
        bins = sorted(pred)
        Xd = C.direct_dft_bins(y, bins)
        err = max(abs(C.complex_amplitude_from_bin(Xd[i], n, b) - pred[b]) for i, b in enumerate(bins))
        out_f2 = abs(2.0 * float(E[(0, 1)]))
        rows = []
        for (m1, m2), e in sorted(E.items()):
            fb = m1 * f1 + m2 * f2
            if fb <= 0 or abs(m1) + abs(m2) < 2 or e == 0:
                continue
            r = fb - round(fb / n) * n
            rows.append({"m1": m1, "m2": m2, "order": abs(m1) + abs(m2), "f_unfolded_hz": fb,
                         "f_observed_hz": abs(r), "folded": abs(r) != fb, "signed_residual_hz": r,
                         "amplitude_exact": abs(2 * e),
                         "level_db_re_output_f2": 20 * math.log10(abs(float(2 * e)) / out_f2)})
        collisions = {b: src for b, src in sources.items() if len(src) > 1}
        out[name] = {"f1_hz": f1, "f2_hz": f2, "A1": A1, "A2": A2, "fs_hz": fs, "N": n,
                     "unfolded_plan_collision_free_below_nyquist": plan["ok"],
                     "max_abs_error_direct_dft_vs_folded_coherent_prediction": err,
                     "observed_bins_with_several_products": {str(b): v for b, v in collisions.items()},
                     "products_order_ge_2": rows}
    return out


def main() -> None:
    F = Fraction
    n = 4096
    k1, k2 = 263, 331   # every product up to order 5 on a distinct interior bin (checked by plan_collision_free)
    cases = [
        run_case("cubic a = (0, 1, 1/7, -2/9), A1 = 1/3, A2 = 1/5", [F(0), F(1), F(1, 7), F(-2, 9)],
                 F(1, 3), F(1, 5), 0.3, -1.2, k1, k2, n),
        run_case("quintic a = (0, 1, 0, -1/3, 0, 1/5), A1 = A2 = 1/2", [F(0), F(1), F(0), F(-1, 3), F(0), F(1, 5)],
                 F(1, 2), F(1, 2), 1.0, 2.0, k1, k2, n),
        run_case("asymmetric quintic a = (1/20, 1, 1/4, -1/6, 1/8, -1/20), A1 = 3/5, A2 = 1/5",
                 [F(1, 20), F(1), F(1, 4), F(-1, 6), F(1, 8), F(-1, 20)], F(3, 5), F(1, 5), -0.5, 0.9, k1, k2, n),
    ]
    closed = cubic_closed_forms()
    slopes = level_slopes()
    layouts = standard_layouts()
    worst_d = max(c["max_abs_error_direct_dft"] for c in cases)
    worst_f = max(c["max_abs_error_numpy_rfft"] for c in cases)
    leak = max(c["max_amplitude_outside_predicted_bins"] for c in cases)
    payload = {
        "claim": "exact multinomial enumeration gives the frequencies, orders and complex amplitudes of every "
                 "two-tone product of a polynomial nonlinearity",
        "cases": cases, "cubic_closed_forms": closed, "level_slopes_quintic_im3": slopes,
        "standard_layout_examples": layouts,
        "summary": {"max_abs_error_direct_dft": worst_d, "max_abs_error_numpy_rfft": worst_f,
                    "max_amplitude_outside_predicted_bins": leak, "cubic_closed_forms_all_true": closed["all_true"],
                    "im3_slopes_db_per_db": [r["slope_db_per_db"] for r in slopes["rows"]]},
    }
    path = C.write_result("two_tone_imd_polynomial", payload)
    print("V3 two-tone IMD of polynomial nonlinearities")
    for c in cases:
        print(f"  {c['name']}: {c['n_products']} products, plan ok {c['plan']['ok']}, "
              f"max err direct {c['max_abs_error_direct_dft']:.2e}, rfft {c['max_abs_error_numpy_rfft']:.2e}, "
              f"outside bins {c['max_amplitude_outside_predicted_bins']:.1e}")
    print(f"  cubic closed forms all exact: {closed['all_true']}")
    print("  quintic IM3 (2f1 - f2) level slope [dB/dB] at A = "
          + ", ".join(f"{r['A']:g}: {r['slope_db_per_db']:.4f}" for r in slopes["rows"]))
    for name, v in layouts.items():
        print(f"  layout '{name}':\n      unfolded plan ok {v['unfolded_plan_collision_free_below_nyquist']}, "
              f"max err vs coherent folded prediction "
              f"{v['max_abs_error_direct_dft_vs_folded_coherent_prediction']:.2e}, "
              f"observed bins carrying several products: {v['observed_bins_with_several_products'] or 'none'}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
