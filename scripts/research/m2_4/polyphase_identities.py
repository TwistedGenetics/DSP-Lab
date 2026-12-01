#!/usr/bin/env python3
"""M2.4 research verification: polyphase and noble identities, the Nyquist(L) property, and prototype recovery.

Claims under test (docs/M2_4_IMPLEMENTATION_PLAN.md, R3):
  PP-1  The polyphase direct sum y[n] = sum_k x[k] h[nM - kL] equals zero-stuffing by L, convolution with h and
        keeping every M-th sample (and scipy.signal.upfirdn as a third, independent implementation).
  PP-2  Noble identities: (G(z^M) then down M) == (down M then G(z)); (up L then G(z^L)) == (G(z) then up L).
  PP-3  Up L, H, G, down L is LTI with taps p[m] = (h * g)[mL]; its response is
        P(e^{jw}) = (1/L) sum_{k=0}^{L-1} Q(e^{j(w - 2 pi k)/L}),  Q = H G.
  PP-4  Nyquist(L) property of a windowed sinc with cutoff 1/(2L) cycles per sample and centre tap 1:
        h[c + mL] = 0 (m != 0); sum_{k=0}^{L-1} H(e^{j(w - 2 pi k/L)}) = L h[c] e^{-j w c}; an interpolator built on it
        passes the input samples unchanged (y[nL + c] = x[n]).
  PP-5  The prototype h of an L/M converter (gcd(L, M) = 1) is recovered exactly from M impulse responses whose
        input positions cover every residue mod M (separate captures, or one capture with spaced impulses).
  PP-6  The round-trip taps of symmetric h and g are symmetric (exact linear phase) iff L divides lh + lg - 2
        (or the round trip has a single tap, lh + lg - 1 <= L).
Also recorded (observation, no claim): the round-trip group delay against (tau_h + tau_g)/L in the passband, with
the level of the aliased terms of PP-3 that cause the deviation.

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/polyphase_identities.py
"""
from __future__ import annotations

import time
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np
from scipy.signal import upfirdn

TOL_REL = 1e-12          # declared before the first run: relative to the largest output magnitude
RNG_SEED = 2026120401    # research seed; not a statistical root of any milestone


def up(x: np.ndarray, L: int) -> np.ndarray:
    u = np.zeros(x.size * L)
    u[::L] = x
    return u


def rel(a: np.ndarray, b: np.ndarray) -> float:
    n = min(a.size, b.size)
    scale = max(float(np.max(np.abs(a[:n]))), 1e-300)
    return float(np.max(np.abs(a[:n] - b[:n]))) / scale


def pp1(rng: np.random.Generator) -> dict[str, Any]:
    rows = []
    for (L, M, lh) in [(2, 1, 31), (1, 2, 31), (3, 2, 49), (2, 3, 37), (5, 7, 71), (160, 147, 2561), (147, 160, 2561)]:
        x = rng.standard_normal(300)
        h = rng.standard_normal(lh)
        v = np.convolve(up(x, L), h)[::M]
        y = C.lm_direct(x, h, 0, L, M, v.size, periodic=False)
        w = upfirdn(h, x, up=L, down=M)
        rows.append({"L": L, "M": M, "taps": lh, "n_out": int(v.size), "direct_vs_stuff_convolve": rel(v, y),
                     "direct_vs_scipy_upfirdn": rel(w, y), "length_scipy": int(w.size)})
    return {"rows": rows, "max": max(max(r["direct_vs_stuff_convolve"], r["direct_vs_scipy_upfirdn"]) for r in rows)}


def pp2(rng: np.random.Generator) -> dict[str, Any]:
    rows = []
    for (R, lg) in [(2, 17), (3, 25), (7, 40)]:
        x = rng.standard_normal(500)
        g = rng.standard_normal(lg)
        # decimation: G(z^R) then down R  vs  down R then G(z)
        d1 = np.convolve(x, up(g, R)[: (lg - 1) * R + 1])[::R]
        d2 = np.convolve(x[::R], g)
        # interpolation: up R then G(z^R)  vs  G(z) then up R
        i1 = np.convolve(up(x, R), up(g, R)[: (lg - 1) * R + 1])
        i2 = up(np.convolve(x, g), R)
        rows.append({"R": R, "taps": lg, "decimation": rel(d1, d2), "interpolation": rel(i1, i2)})
    return {"rows": rows, "max": max(max(r["decimation"], r["interpolation"]) for r in rows)}


def group_delay_poly(c: np.ndarray, omega: np.ndarray) -> np.ndarray:
    """Re{sum n c[n] e^{-jwn} / sum c[n] e^{-jwn}} by direct summation (logarithmic derivative)."""
    n = np.arange(c.size, dtype=np.float64)
    E = np.exp(-1j * np.outer(omega, n))
    return np.real((E @ (n * c)) / (E @ c))


def pp3(rng: np.random.Generator) -> dict[str, Any]:
    rows = []
    for (L, lh, lgg, beta) in [(2, 31, 33, 8.0), (2, 31, 31, 8.0), (4, 63, 65, 9.0), (3, 49, 52, 8.0)]:
        # declared fixture filters: Kaiser windowed sincs with cutoff 0.45/L, gain sqrt(L) each (overall L)
        def ws(n: int) -> np.ndarray:
            j = np.arange(n) - (n - 1) / 2.0
            return np.sqrt(L) * 2 * (0.45 / L) * np.sinc(2 * (0.45 / L) * j) * np.kaiser(n, beta)
        h, g = ws(lh), ws(lgg)
        q = np.convolve(h, g)
        p = q[::L]
        x = rng.standard_normal(400)
        rt = np.convolve(np.convolve(up(x, L), h), g)[::L]
        lti = np.convolve(x, p)
        omega = np.linspace(1e-3, np.pi - 1e-3, 1501)
        P = C.dtft_grid(p, 0, omega)
        Qsum = sum(C.dtft_grid(q, 0, (omega - 2 * np.pi * k) / L) for k in range(L)) / L
        # observation: passband group delay versus (tau_h + tau_g)/L
        wp = omega[omega <= 0.8 * np.pi]
        tau_p = group_delay_poly(p, wp)
        tau_expected = ((lh - 1) / 2 + (lgg - 1) / 2) / L
        alias = sum(np.abs(C.dtft_grid(q, 0, (wp - 2 * np.pi * k) / L)) for k in range(1, L))
        main = np.abs(C.dtft_grid(q, 0, wp / L))
        rows.append({"L": L, "taps_h": lh, "taps_g": lgg, "time_domain_rel": rel(rt, lti),
                     "spectral_identity_rel": float(np.max(np.abs(P - Qsum)) / np.max(np.abs(P))),
                     "observation": {
                         "expected_round_trip_delay_input_samples": tau_expected,
                         "passband_w_max_rad": float(wp[-1]),
                         "max_abs_group_delay_deviation_samples": float(np.max(np.abs(tau_p - tau_expected))),
                         "max_aliased_term_rel_db": float(20 * np.log10(np.max(alias / main)))}})
    return {"rows": rows, "max": max(max(r["time_domain_rel"], r["spectral_identity_rel"]) for r in rows)}


def pp6(rng: np.random.Generator) -> dict[str, Any]:
    """Rule: with symmetric h (length lh) and g (length lg), the round-trip taps p[m] = (h*g)[mL] are symmetric
    (exact linear phase, delay (lh + lg - 2)/(2L) input samples) iff L divides lh + lg - 2, or the round trip has a
    single tap (lh + lg - 1 <= L, trivially symmetric). Exhaustive over
    L = 2..6 and lh, lg = 3..24 with random symmetric taps."""
    checked = disagreements = 0
    for L in range(2, 7):
        for lh in range(3, 25):
            for lg in range(3, 25):
                a = rng.standard_normal(lh)
                b = rng.standard_normal(lg)
                h = a + a[::-1]
                g = b + b[::-1]
                pr = np.convolve(h, g)[::L]
                sym = bool(np.allclose(pr, pr[::-1], rtol=0, atol=1e-12 * np.max(np.abs(pr))))
                checked += 1
                single_tap = lh + lg - 1 <= L          # degenerate: one tap is trivially symmetric
                disagreements += int(sym != ((lh + lg - 2) % L == 0 or single_tap))
    return {"checked": checked, "disagreements": disagreements,
            "scope": "L = 2..6; lh, lg = 3..24; random symmetric taps (seeded)"}


def pp4(rng: np.random.Generator) -> dict[str, Any]:
    rows = []
    for (L, half) in [(2, 24), (3, 24), (4, 32), (8, 40)]:
        n = 2 * half * L + 1
        c = (n - 1) // 2
        j = np.arange(n) - c
        h = L * (1.0 / L) * np.sinc(j / L) * np.kaiser(n, 8.0)     # cutoff 1/(2L) cycles/sample, gain L, h[c] = 1
        m_idx = np.arange(c % L, n, L)
        zero_taps = np.abs(h[m_idx[m_idx != c]])
        omega = np.linspace(0.0, 2 * np.pi, 2001)
        lhs = sum(C.dtft_grid(h, 0, omega - 2 * np.pi * k / L) for k in range(L))
        rhs = L * h[c] * np.exp(-1j * omega * c)
        x = rng.standard_normal(200)
        y = np.convolve(up(x, L), h)
        passed = y[c::L][: x.size]
        rows.append({"L": L, "taps": n, "centre_tap": float(h[c]), "max_abs_zero_tap": float(np.max(zero_taps)),
                     "frequency_identity_rel": float(np.max(np.abs(lhs - rhs)) / L),
                     "input_samples_passed_max_abs_error": float(np.max(np.abs(passed - x)))})
    return {"rows": rows, "max": max(max(r["max_abs_zero_tap"], r["frequency_identity_rel"],
                                         r["input_samples_passed_max_abs_error"]) for r in rows)}


def pp5(rng: np.random.Generator) -> dict[str, Any]:
    rows = []
    for (L, M, lh) in [(3, 2, 49), (2, 3, 37), (160, 147, 2561), (147, 160, 2561), (5, 7, 71)]:
        h = rng.standard_normal(lh)
        # separate captures: impulse at input k0 = 0 .. M-1; y[n] = h[nM - k0 L]
        rec = np.full(lh, np.nan)
        for k0 in range(M):
            x = np.zeros(k0 + 1)
            x[k0] = 1.0
            n_out = (k0 * L + lh) // M + 2
            y = C.lm_direct(x, h, 0, L, M, n_out, periodic=False)
            n = np.arange(n_out)
            jj = n * M - k0 * L
            ok = (jj >= 0) & (jj < lh)
            rec[jj[ok]] = y[ok]
        sep_exact = bool(np.array_equal(rec, h))
        # one capture: impulses at p = k0 S, S = 1 (mod M), S L > lh, so responses do not overlap
        S = M * (-(-lh // (L * M)) + 1) + 1
        pos = [k0 * S for k0 in range(M)]
        x = np.zeros(pos[-1] + 1)
        x[pos] = 1.0
        n_out = (pos[-1] * L + lh) // M + 2
        y = C.lm_direct(x, h, 0, L, M, n_out, periodic=False)
        rec1 = np.full(lh, np.nan)
        for p in pos:
            n = np.arange(n_out)
            jj = n * M - p * L
            ok = (jj >= 0) & (jj < lh)
            rec1[jj[ok]] = y[ok]
        rows.append({"L": L, "M": M, "taps": lh, "separate_captures_bitwise_equal": sep_exact,
                     "single_capture_spacing_S": S, "single_capture_bitwise_equal": bool(np.array_equal(rec1, h)),
                     "taps_recovered": int(np.count_nonzero(~np.isnan(rec1)))})
    return {"rows": rows, "failures": sum((not r["separate_captures_bitwise_equal"])
                                          + (not r["single_capture_bitwise_equal"]) for r in rows)}


def main() -> None:
    t0 = time.perf_counter()
    rng = np.random.default_rng(RNG_SEED)
    r1, r2, r3, r4, r5, r6 = pp1(rng), pp2(rng), pp3(rng), pp4(rng), pp5(rng), pp6(rng)
    claims = [
        C.claim("PP-1", "Polyphase direct sum == zero-stuff, convolve, decimate == scipy.signal.upfirdn",
                "max relative difference", r1["max"], TOL_REL),
        C.claim("PP-2", "Noble identities for decimation and interpolation", "max relative difference",
                r2["max"], TOL_REL),
        C.claim("PP-3", "Up L, H, G, down L is LTI with p[m] = (h*g)[mL]; P = (1/L) sum_k Q((w - 2 pi k)/L)",
                "max relative difference (time and frequency)", r3["max"], TOL_REL),
        C.claim("PP-4", "Nyquist(L) property of a windowed sinc with cutoff 1/(2L) and centre tap 1",
                "max of zero-tap magnitude, frequency-identity error, passed-sample error", r4["max"], TOL_REL),
        C.claim("PP-5", "Prototype recovered exactly (bitwise) from M impulse phases", "number of failures",
                float(r5["failures"]), 0.0),
        C.claim("PP-6", "Round-trip taps (h*g)[mL] of symmetric h, g are symmetric (exact linear phase) iff L "
                "divides lh + lg - 2 (or lh + lg - 1 <= L, a single tap)", "number of disagreements (exhaustive small parameters)",
                float(r6["disagreements"]), 0.0, checked=r6["checked"]),
    ]
    payload = {"purpose": __doc__.splitlines()[0], "tolerance_declared_before_run": TOL_REL, "seed": RNG_SEED,
               "claims": claims, "PP-1": r1, "PP-2": r2, "PP-3": r3, "PP-4": r4, "PP-5": r5, "PP-6": r6}
    payload["provenance"] = C.provenance("polyphase_identities.py", t0)
    path = C.write_result("polyphase_identities", payload)
    C.summarise("polyphase_identities", claims)
    for r in r3["rows"]:
        o = r["observation"]
        print(f"  round trip L={r['L']} taps {r['taps_h']}/{r['taps_g']}: expected delay "
              f"{o['expected_round_trip_delay_input_samples']} samples, passband deviation "
              f"{o['max_abs_group_delay_deviation_samples']:.2e}, aliased terms {o['max_aliased_term_rel_db']:.1f} dB")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
