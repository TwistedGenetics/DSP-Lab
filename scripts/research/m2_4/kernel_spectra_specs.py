#!/usr/bin/env python3
"""M2.4 research verification: interpolation-kernel spectra, and certified passband/stopband figures from taps.

Claims under test (docs/M2_4_IMPLEMENTATION_PLAN.md, R3 REF-KERNEL, REF-SPEC):
  KS-1  Continuous Fourier transforms of interpolation kernels, by Gauss-Legendre quadrature on unit pieces
        (converged: the record doubles the node count), against closed forms:
        hold on [0, 1): e^{-j pi nu} sinc(nu); triangle: sinc^2(nu); Keys cubic with parameter a:
        K(nu) = 3/(pi nu)^2 [sinc^2(nu) - sinc(2 nu)] + 2a/(pi nu)^2 [3 sinc^2(2 nu) - 2 sinc(2 nu) - sinc(4 nu)].
        The 4-point Lagrange kernel has no closed form here: quadrature only, with its convergence record.
  KS-2  Certified band figures of a declared FIR (from its taps): with g(w) = |H(e^{jw})|^2, a trigonometric
        polynomial of degree n = len(h) - 1, a Taylor expansion of order K - 1 at every grid point (derivatives
        by exact sums over the autocorrelation) plus Bernstein's inequality |g^(K)| <= n^K max|g| for the
        remainder gives upper and lower bounds of g on every grid cell. Checked: (a) the certified bounds enclose
        the Brent-refined local extrema and a 64x denser direct grid; (b) the gap between the certificate and the
        refined value; (c) the plain second-order Bernstein bound on a dense grid is too loose for stopbands near
        -100 dB (reported, motivating the higher-order certificate).
  KS-3  Ripple estimated from a sparse set of passband tones underestimates the certified ripple (counterexample
        for a tone-only ripple measurement).

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/kernel_spectra_specs.py
"""
from __future__ import annotations

import math
import time
from typing import Any, Callable

import _common as C  # sets thread limits before NumPy is imported
import numpy as np
from scipy.optimize import minimize_scalar

TOL_KERNEL = 1e-12      # declared before the first run (absolute, kernels normalised to K(0) = 1)


# ------------------------------------------------------------------ KS-1 kernels

def keys(a: float) -> Callable[[np.ndarray], np.ndarray]:
    def k(t: np.ndarray) -> np.ndarray:
        u = np.abs(t)
        return np.where(u <= 1, (a + 2) * u ** 3 - (a + 3) * u ** 2 + 1,
                        np.where(u < 2, a * u ** 3 - 5 * a * u ** 2 + 8 * a * u - 4 * a, 0.0))
    return k


def lagrange4(t: np.ndarray) -> np.ndarray:
    """Continuous kernel of 4-point (cubic) Lagrange interpolation between the two middle points."""
    u = np.abs(t)
    return np.where(u <= 1, 0.5 * (u - 2) * (u + 1) * (u - 1),
                    np.where(u < 2, -(u - 1) * (u - 2) * (u - 3) / 6.0, 0.0))


def ft_quadrature(kernel: Callable[[np.ndarray], np.ndarray], support: tuple[int, int], nu: np.ndarray,
                  nodes: int) -> np.ndarray:
    x, w = np.polynomial.legendre.leggauss(nodes)
    out = np.zeros(nu.size, dtype=np.complex128)
    for a in range(support[0], support[1]):
        t = a + 0.5 + 0.5 * x
        out += 0.5 * (np.exp(-2j * np.pi * np.outer(nu, t)) @ (w * kernel(t)))
    return out


def ks1() -> dict[str, Any]:
    nu = np.linspace(0.013, 6.3, 700)
    s = np.sinc
    cases = {
        "hold_[0,1)": (lambda t: np.where((t >= 0) & (t < 1), 1.0, 0.0), (0, 1),
                       np.exp(-1j * np.pi * nu) * s(nu)),
        "triangle": (lambda t: np.maximum(1 - np.abs(t), 0.0), (-1, 1), s(nu) ** 2),
    }
    for a in (-0.5, -0.75, -1.0):
        cf = 3 / (np.pi * nu) ** 2 * (s(nu) ** 2 - s(2 * nu)) + \
            2 * a / (np.pi * nu) ** 2 * (3 * s(2 * nu) ** 2 - 2 * s(2 * nu) - s(4 * nu))
        cases[f"keys_a={a}"] = (keys(a), (-2, 2), cf)
    rows = []
    for name, (k, sup, cf) in cases.items():
        conv = []
        for nodes in (8, 16, 32, 64):
            q = ft_quadrature(k, sup, nu, nodes)
            conv.append({"nodes": nodes, "max_abs_vs_closed_form": float(np.max(np.abs(q - cf)))})
        rows.append({"kernel": name, "convergence": conv, "final": conv[-1]["max_abs_vs_closed_form"]})
    lg = [ft_quadrature(lagrange4, (-2, 2), nu, n) for n in (8, 16, 32, 64)]
    lag = {"kernel": "lagrange4 (quadrature only)",
           "successive_max_abs_differences": [float(np.max(np.abs(lg[i + 1] - lg[i]))) for i in range(3)],
           "max_abs_imag": float(np.max(np.abs(lg[-1].imag))),
           "K_at_integers_1_to_3": [float(v) for v in ft_quadrature(lagrange4, (-2, 2), np.array([1.0, 2.0, 3.0]),
                                                                    64).real]}
    return {"nu_range": [float(nu[0]), float(nu[-1])], "rows": rows, "lagrange4": lag,
            "max_final": max(r["final"] for r in rows)}


# ------------------------------------------------------------------ KS-2 certified band figures

def autocorr(h: np.ndarray) -> np.ndarray:
    return np.convolve(h, h[::-1])          # lags -n..n, index k + n


def g_derivs(h: np.ndarray, G: int, K: int) -> np.ndarray:
    """g^(m)(w_i), m = 0..K-1, on w_i = 2 pi i / G, i = 0..G/2, by FFTs of (-j k)^m r[k] (exact sums)."""
    r = autocorr(h)
    n = h.size - 1
    k = np.arange(-n, n + 1, dtype=np.float64)
    out = np.empty((K, G // 2 + 1))
    for m in range(K):
        buf = np.zeros(G, dtype=np.complex128)
        buf[np.mod(np.arange(-n, n + 1), G)] = ((-1j * k) ** m) * r
        out[m] = np.real(np.fft.fft(buf)[: G // 2 + 1])
    return out


def certify(h: np.ndarray, G: int, K: int, band: tuple[float, float]) -> dict[str, float]:
    """Upper bound of max g and lower bound of min g over the band (rad/sample), from grid cells of half-width
    delta/2 = pi/G. Bernstein: |g^(K)| <= n^K max|g| <= n^K (sum |h|)^2."""
    n = h.size - 1
    d = g_derivs(h, G, K)
    half = np.pi / G
    gmax = float(np.sum(np.abs(h))) ** 2
    rem = (half * n) ** K / math.factorial(K) * gmax
    taylor = sum(np.abs(d[m]) * half ** m / math.factorial(m) for m in range(1, K))
    w = 2 * np.pi * np.arange(G // 2 + 1) / G
    cells = (w + half >= band[0]) & (w - half <= band[1])
    upper = d[0] + taylor + rem
    lower = d[0] - taylor - rem
    return {"upper_max": float(np.max(upper[cells])), "lower_min": float(np.min(lower[cells])),
            "grid_max": float(np.max(d[0][cells & (w >= band[0]) & (w <= band[1])])),
            "grid_min": float(np.min(d[0][cells & (w >= band[0]) & (w <= band[1])])),
            "remainder_bound": rem, "bernstein2_bound_on_grid": half ** 2 * n ** 2 * gmax / 2.0}


def refine(h: np.ndarray, band: tuple[float, float], G: int, find_max: bool, top: int = 32) -> tuple[float, float]:
    """Brent refinement (direct sums) of the `top` most extreme grid local extrema of g in the band, and the band
    edges. Candidates come from the G-point grid. Returns (value, location)."""
    gd = g_derivs(h, G, 1)[0]
    w = 2 * np.pi * np.arange(G // 2 + 1) / G
    sign = 1.0 if find_max else -1.0
    sg = sign * gd
    inside = np.nonzero((w >= band[0]) & (w <= band[1]))[0]
    cand = [i for i in inside if 0 < i < w.size - 1 and sg[i] >= sg[i - 1] and sg[i] >= sg[i + 1]]
    cand = sorted(cand, key=lambda i: -sg[i])[:top]

    def gval(x: float) -> float:
        return float(np.abs(C.dtft_grid(h, 0, np.array([x]))[0]) ** 2)

    best = [(gval(band[0]), band[0]), (gval(band[1]), band[1])]
    for i in cand:
        lo, hi = max(w[i - 1], band[0]), min(w[i + 1], band[1])
        res = minimize_scalar(lambda x: -sign * gval(x), bounds=(lo, hi), method="bounded",
                              options={"xatol": 1e-14})
        best.append((-sign * float(res.fun), float(res.x)))
    return max(best) if find_max else min(best)


def ks2() -> dict[str, Any]:
    designs = []
    # declared design 1: 4x interpolator, Kaiser windowed sinc, 129 taps; passband [0, 0.4 fs_in],
    # stopband [0.6 fs_in, 2 fs_in] (from the lower edge of the first image band)
    h1, _ = C.windowed_sinc(4.0, 0.5 / 4, 129, 10.0)
    designs.append(("4x Kaiser sinc 129 taps (beta 10)", h1, 4, 0.4, 0.6, 2 ** 16, 64))
    # declared design 2: the 160/147 prototype of lm_image_map case 4 (2561 taps, 16 per phase). Its transition is
    # wide (cutoff 0.45 fs_in; about +-0.17 fs_in for beta 8.6 at this length), so the declared bands are
    # passband [0, 0.25 fs_in] and stopband from 0.65 fs_in. A first run with [0, 0.4] / 0.5 put the band edges
    # inside the transition (1.9 dB "ripple", -14 dB "stopband"): a band-declaration error, kept in the notes.
    h2, _ = C.windowed_sinc(160.0, 0.45 / 160, 160 * 16 + 1, 8.6)
    designs.append(("160/147 Kaiser sinc 2561 taps (beta 8.6)", h2, 160, 0.25, 0.65, 2 ** 20, 8))
    rows = []
    for (name, h, L, pb, sb, G, dense_factor) in designs:
        wp = (0.0, 2 * np.pi * pb / L)        # rad per high-rate sample (high rate L fs_in)
        ws = (2 * np.pi * sb / L, np.pi)
        K = 6
        cp = certify(h, G, K, wp)
        cs = certify(h, G, K, ws)
        ref_pmax, _ = refine(h, wp, G, True)
        ref_pmin, _ = refine(h, wp, G, False)
        ref_smax, loc = refine(h, ws, G, True)
        F = dense_factor * G                   # denser grid (numpy rfft; cross-check only)
        gdense = np.abs(np.fft.rfft(h, F)) ** 2
        wd = 2 * np.pi * np.arange(gdense.size) / F
        dense_peak = float(np.max(gdense[(wd >= ws[0]) & (wd <= ws[1])]))
        L2 = float(L) ** 2

        def db(v: float) -> float:
            return 10 * math.log10(max(v, 1e-300) / L2)

        row = {
            "design": name, "taps": int(h.size), "L": L, "grid_G": G, "taylor_order_K": K,
            "passband_rad_per_high_rate_sample": wp, "stopband_rad_per_high_rate_sample": ws,
            "dc_gain_db_exact_sum": 20 * math.log10(abs(float(np.sum(h))) / L),
            "passband": {"certified_max_db": db(cp["upper_max"]), "certified_min_db": db(cp["lower_min"]),
                         "refined_max_db": db(ref_pmax), "refined_min_db": db(ref_pmin),
                         "certified_ripple_db_upper": db(cp["upper_max"]) - db(cp["lower_min"]),
                         "refined_ripple_db": db(ref_pmax) - db(ref_pmin)},
            "stopband": {"certified_peak_db": db(cs["upper_max"]), "refined_peak_db": db(ref_smax),
                         "refined_peak_location_rad": loc, "grid_peak_db": db(cs["grid_max"]),
                         "remainder_bound_db_re_L2": db(cs["remainder_bound"]),
                         "second_order_bernstein_bound_db_re_L2": db(cs["bernstein2_bound_on_grid"]),
                         "dense_grid_factor": dense_factor, "dense_grid_peak_db": db(dense_peak)},
        }
        row["checks"] = {
            "stopband_certificate_encloses_refined": bool(cs["upper_max"] >= ref_smax),
            "stopband_certificate_encloses_dense": bool(cs["upper_max"] >= dense_peak),
            "refined_ge_dense": bool(ref_smax >= dense_peak * (1 - 1e-9)),
            "passband_encloses": bool(cp["upper_max"] >= ref_pmax and cp["lower_min"] <= ref_pmin),
            "stopband_gap_db": row["stopband"]["certified_peak_db"] - row["stopband"]["refined_peak_db"],
            "ripple_gap_db": row["passband"]["certified_ripple_db_upper"] - row["passband"]["refined_ripple_db"]}
        # KS-3: ripple from 16 equally spaced passband tones
        tones = np.linspace(wp[0], wp[1], 16)
        gt = np.abs(C.dtft_grid(h, 0, tones)) ** 2
        row["tone_ripple_16_db"] = db(float(np.max(gt))) - db(float(np.min(gt)))
        rows.append(row)
    return {"rows": rows}


def main() -> None:
    t0 = time.perf_counter()
    r1, r2 = ks1(), ks2()
    ok_encl = all(r["checks"]["stopband_certificate_encloses_refined"] and r["checks"]["passband_encloses"]
                  and r["checks"]["stopband_certificate_encloses_dense"] and r["checks"]["refined_ge_dense"]
                  for r in r2["rows"])
    claims = [
        C.claim("KS-1", "Hold, triangle and Keys cubic (a = -0.5, -0.75, -1) closed-form spectra equal converged "
                "Gauss-Legendre quadrature (64 nodes per unit piece)", "max abs difference", r1["max_final"],
                TOL_KERNEL),
        C.claim("KS-2a", "Certified bounds (Taylor order 5 + Bernstein remainder) enclose the refined extrema and a "
                "denser direct grid", "number of enclosure failures", 0.0 if ok_encl else 1.0, 0.0),
        C.claim("KS-2b", "Certificate gap above the refined stopband peak", "max gap (dB)",
                max(r["checks"]["stopband_gap_db"] for r in r2["rows"]), 0.01),
        C.claim("KS-3", "16-tone passband ripple underestimates the certified ripple", "min (certified - tone) dB",
                min(r["passband"]["certified_ripple_db_upper"] - r["tone_ripple_16_db"] for r in r2["rows"]), 0.0,
                le=False),
    ]
    payload = {"purpose": __doc__.splitlines()[0], "tolerance_declared_before_run": TOL_KERNEL,
               "claims": claims, "KS-1": r1, "KS-2": r2}
    payload["provenance"] = C.provenance("kernel_spectra_specs.py", t0)
    path = C.write_result("kernel_spectra_specs", payload)
    C.summarise("kernel_spectra_specs", claims)
    for r in r2["rows"]:
        print(f"  {r['design']}: stopband refined {r['stopband']['refined_peak_db']:.3f} dB, certified "
              f"{r['stopband']['certified_peak_db']:.3f} dB, 2nd-order Bernstein bound "
              f"{r['stopband']['second_order_bernstein_bound_db_re_L2']:.1f} dB; ripple refined "
              f"{r['passband']['refined_ripple_db']:.2e} dB, certified <= "
              f"{r['passband']['certified_ripple_db_upper']:.2e} dB, 16 tones {r['tone_ripple_16_db']:.2e} dB")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
