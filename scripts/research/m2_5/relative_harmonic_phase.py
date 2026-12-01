#!/usr/bin/env python3
"""M2.5 verification V6: relative harmonic phase and level dependence as memory (dynamic-nonlinearity) indicators.

Claims (plan section N5.6).
 (a) For a memoryless nonlinearity g driven by x = A cos(w n + p) the cosine-phase complex amplitudes are
     c_k = b_k e^{j k p} with real b_k (V1, V2, V5), so the relative harmonic phase
         psi_k = arg c_k - k arg c_1   (mod 2 pi)
     is 0 or pi. It is invariant under the drive phase and under any pure delay d (integer or fractional), before or
     after g, because a delay multiplies c_k by e^{-j k w d}. A value of psi_k outside {0, pi} (beyond its
     uncertainty) is therefore evidence of memory other than a pure delay.
 (b) The converse fails: psi_k in {0, pi} does not prove memorylessness. A Wiener system (linear filter, then g)
     driven by one tone is a memoryless g driven by a tone of changed amplitude and phase, so psi_k stays in {0, pi};
     a linear-phase filter after g (symmetric FIR with non-negative response) also keeps it. Both are detected by the
     frequency dependence of the harmonic levels at a fixed drive level.
 (c) In the M1 sine-phase convention the same quantity is psi_k^sin = psi_k - (k - 1) pi / 2 (mod 2 pi); the two
     conventions must never be mixed in one relative phase.
 (d) Static-curve loop area: for x = A cos(theta), the area enclosed by the (x, y) trajectory over one period is
     oint y dx = +pi A Im(c_1) (time-ordered trajectory) -- only the quadrature part of the fundamental contributes, so a pure delay produces a
     loop exactly as a linear filter does; delay must be aligned before a static curve is estimated.

Systems: polynomial, tanh, asymmetric hard clip (memoryless); the same with pure delays; Hammerstein (tanh then
one-pole low-pass); Wiener (one-pole low-pass then tanh); tanh then symmetric FIR [1/4, 1/2, 1/4]; a slew-rate
limiter (dynamic nonlinearity). Coherent design: N = 8192, cycles c = 37 and 101 (gcd(c, N) = 1), so folds of
harmonics do not land on intended harmonic bins below order N - K (M2.3 section 4.1); periodic steady state is
computed exactly (DFT-domain filtering) or by iterating whole periods until the period-to-period change is below
1e-15.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/relative_harmonic_phase.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402  (also puts this directory on sys.path for the sibling V2 module)

import numpy as np  # noqa: E402

N = 8192
K = 7


def tone(c, amp, p, delay=0.0):
    n = np.arange(N, dtype=np.float64) - delay
    return amp * np.cos(2.0 * math.pi * c * n / N + p)


def periodic_filter(v, H):
    """Exact periodic steady state of an LTI filter with frequency response H(w) on the N-point grid."""
    V = np.fft.rfft(v)
    w = 2.0 * math.pi * np.arange(V.size) / N
    Hw = H(w)
    Hw[-1] = Hw[-1].real  # Nyquist bin of a real periodic signal is real (contract C1)
    return np.fft.irfft(V * Hw, N)


def onepole(a):
    return lambda w: (1.0 - a) / (1.0 - a * np.exp(-1j * w))


def frac_delay(d):
    return lambda w: np.exp(-1j * w * d)


def fir_sym(w):
    return 0.25 + 0.5 * np.exp(-1j * w) + 0.25 * np.exp(-2j * w)


def slew_limiter(x, s):
    y = np.zeros_like(x)
    prev = 0.0
    for _ in range(200):
        old = y.copy()
        for i in range(x.size):
            step = min(max(x[i] - prev, -s), s)
            prev = prev + step
            y[i] = prev
        if np.max(np.abs(y - old)) < 1e-15:
            break
    return y


def harmonics(y, c):
    X = np.fft.rfft(y)
    return [complex(2.0 * X[k * c] / N) for k in range(1, K + 1)]


def rel_phases(cs, convention="cosine"):
    a1 = math.atan2(cs[0].imag, cs[0].real)
    out = []
    for k, ck in enumerate(cs, start=1):
        if abs(ck) < 1e-12 * abs(cs[0]):
            out.append(None)
            continue
        psi = C.wrap_pi(math.atan2(ck.imag, ck.real) - k * a1)
        out.append(psi)
    if convention == "sine":
        out = [None if v is None else C.wrap_pi(v - (k - 1) * math.pi / 2) for k, v in enumerate(out, start=1)]
    return out


def dist_to_0_pi(psi):
    return min(abs(psi), abs(abs(psi) - math.pi))


def systems():
    poly = lambda x: x + 0.2 * x * x - 0.3 * x ** 3  # noqa: E731
    th = lambda x: np.tanh(2.0 * x)  # noqa: E731
    clip = lambda x: np.minimum(np.maximum(x, -0.9), 0.6)  # noqa: E731
    return {
        "polynomial (memoryless)": lambda c, A, p: poly(tone(c, A, p)),
        "tanh (memoryless)": lambda c, A, p: th(tone(c, A, p)),
        "asymmetric hard clip (memoryless)": lambda c, A, p: clip(tone(c, A, p)),
        "tanh, fractional delay 3.37 samples before": lambda c, A, p: th(tone(c, A, p, delay=3.37)),
        "tanh, fractional delay 5.81 samples after": lambda c, A, p: periodic_filter(th(tone(c, A, p)),
                                                                                      frac_delay(5.81)),
        "Wiener: one-pole low-pass (a = 0.9) then tanh": lambda c, A, p: th(periodic_filter(tone(c, A, p),
                                                                                             onepole(0.9))),
        "tanh then symmetric FIR [1/4, 1/2, 1/4] (linear phase)": lambda c, A, p: periodic_filter(th(tone(c, A, p)),
                                                                                                  fir_sym),
        "Hammerstein: tanh then one-pole low-pass (a = 0.9)": lambda c, A, p: periodic_filter(th(tone(c, A, p)),
                                                                                             onepole(0.9)),
        "slew-rate limiter (dynamic nonlinearity), max step 0.02": lambda c, A, p: slew_limiter(tone(c, A, p),
                                                                                                0.02),
    }


def clip_alias_floor(A: float) -> list[dict]:
    """The asymmetric clip has 1/k^2 harmonics, so harmonics j = mN +- k fold onto harmonic bin k (gcd(c, N) = 1) and
    perturb psi_k. A-priori bound on that perturbation: |delta psi_k| <= asin(min(1, e_k / |b_k|)) with
    e_k = (V / pi) sum_{m>=1} [1/(mN - k)^2 + 1/(mN + k)^2], V = 4A (total variation of the derivative, V2), and
    |b_k| from the closed form (V2). Reported for N = 8192, 32768, 131072."""
    global N
    from hard_clip_harmonics import clip_coeffs

    b = clip_coeffs(A, 0.6, 0.9, K)
    out = []
    n_saved = N
    try:
        for n_try in (8192, 32768, 131072):
            N = n_try
            f = systems()["asymmetric hard clip (memoryless)"]
            worst_ratio = 0.0
            worst = 0.0
            for c in (37, 101):
                for p in (0.0, 1.3):
                    psi = rel_phases(harmonics(f(c, A, p), c))
                    for k in range(2, K + 1):
                        if psi[k - 1] is None:
                            continue
                        m = np.arange(1, 20001, dtype=np.float64)
                        e_k = 4.0 * A / math.pi * float(np.sum(1.0 / (m * N - k) ** 2 + 1.0 / (m * N + k) ** 2))
                        # perturbation of c_1 as well: |delta arg c_1| <= e_1/|b_1|, times k in psi_k
                        e_1 = 4.0 * A / math.pi * float(np.sum(1.0 / (m * N - 1) ** 2 + 1.0 / (m * N + 1) ** 2))
                        bound = (math.asin(min(1.0, e_k / abs(b[k]))) + k * math.asin(min(1.0, e_1 / abs(b[1]))))
                        d = dist_to_0_pi(psi[k - 1])
                        worst = max(worst, d)
                        worst_ratio = max(worst_ratio, d / bound)
            out.append({"N": n_try, "max_dist_psi_to_0_or_pi_rad": worst,
                        "max_ratio_to_alias_bound": worst_ratio, "within_bound": worst_ratio <= 1.0})
    finally:
        N = n_saved
    return out


def main() -> None:
    A = 0.8
    rows = []
    for name, sysf in systems().items():
        per_c = {}
        for c in (37, 101):
            for p in (0.0, 1.3):
                cs = harmonics(sysf(c, A, p), c)
                psi = rel_phases(cs)
                psi_sin = rel_phases(cs, "sine")
                # check (c): sine relative phase from M1-convention phases computed directly
                a_sin = [math.atan2(ck.imag, ck.real) + math.pi / 2 for ck in cs]
                psi_sin_direct = [None if psi[k - 1] is None else C.wrap_pi(a_sin[k - 1] - k * a_sin[0])
                                  for k in range(1, K + 1)]
                conv_err = max((abs(C.wrap_pi(a - b)) for a, b in zip(psi_sin, psi_sin_direct)
                                if a is not None), default=0.0)
                per_c[f"c={c},p={p}"] = {
                    "abs_c_k_db_re_c1": [None if abs(ck) == 0 else 20 * math.log10(abs(ck) / abs(cs[0]))
                                         for ck in cs],
                    "psi_cos_rad": psi, "psi_sin_rad": psi_sin, "sine_convention_formula_error_rad": conv_err,
                    "max_dist_psi_to_0_or_pi_rad": max((dist_to_0_pi(v) for v in psi[1:] if v is not None),
                                                       default=0.0)}
        # frequency dependence of harmonic levels at fixed drive: max over k of | |c_k|(c=37) - |c_k|(c=101) | / |c_1|
        a37 = harmonics(sysf(37, A, 0.0), 37)
        a101 = harmonics(sysf(101, A, 0.0), 101)
        freq_dep = max(abs(abs(x) - abs(y)) for x, y in zip(a37[1:], a101[1:])) / abs(a37[0])
        # loop area check (d): oint y dx over one period vs -pi A Im(c1) (c = 37, p = 0), trapezoidal rule on the sample grid
        y = sysf(37, A, 0.0)
        x = tone(37, A, 0.0)
        Y = np.fft.rfft(y)
        # oint y dx = integral over one period of y(theta) dx/dtheta; for x = A cos(theta): dx = -A sin(theta) dtheta;
        # with y = |c1| cos(theta + alpha) + (orthogonal harmonics) this is +pi A |c1| sin(alpha) = pi A Im(c1)
        th = 2.0 * math.pi * 37 * np.arange(N) / N
        area_num = float(np.sum(y * (-A * np.sin(th)))) * (2.0 * math.pi * 37 / N) / 37
        c1 = 2.0 * Y[37] / N
        area_pred = math.pi * A * c1.imag
        rows.append({"system": name, "per_condition": per_c,
                     "max_dist_psi_to_0_or_pi_rad": max(v["max_dist_psi_to_0_or_pi_rad"] for v in per_c.values()),
                     "max_sine_convention_formula_error_rad": max(v["sine_convention_formula_error_rad"]
                                                                  for v in per_c.values()),
                     "harmonic_level_frequency_dependence_re_c1": freq_dep,
                     "loop_area_numeric": area_num, "loop_area_predicted_from_c1": area_pred,
                     "loop_area_abs_error": abs(area_num - area_pred), "x_samples_used": int(x.size)})
    payload = {
        "claim": "relative harmonic phase (cosine convention) is 0 or pi for memoryless nonlinearities and invariant "
                 "to delay; deviations indicate memory; Wiener and linear-phase post-filters need the level-versus-"
                 "frequency test; loop area reflects only the fundamental's quadrature part",
        "N": N, "K": K, "drive_amplitude": A, "systems": rows,
        "summary": [{"system": r["system"], "max_dist_psi_to_0_or_pi_rad": r["max_dist_psi_to_0_or_pi_rad"],
                     "harmonic_level_frequency_dependence_re_c1": r["harmonic_level_frequency_dependence_re_c1"],
                     "loop_area_numeric": r["loop_area_numeric"], "loop_area_abs_error": r["loop_area_abs_error"]}
                    for r in rows],
        "max_sine_convention_formula_error_rad": max(r["max_sine_convention_formula_error_rad"] for r in rows),
        "asymmetric_clip_alias_floor": clip_alias_floor(A),
    }
    path = C.write_result("relative_harmonic_phase", payload)
    print("V6 relative harmonic phase and level dependence (memory indicators)")
    for r in rows:
        print(f"  {r['system']}:\n      max dist(psi_k, {{0, pi}}) = {r['max_dist_psi_to_0_or_pi_rad']:.2e} rad; "
              f"level change c=37 vs 101 = {r['harmonic_level_frequency_dependence_re_c1']:.2e} re |c1|; "
              f"loop area {r['loop_area_numeric']:+.3e} (pred. err {r['loop_area_abs_error']:.1e})")
    print(f"  sine-convention formula psi_sin = psi - (k-1) pi/2: max error "
          f"{payload['max_sine_convention_formula_error_rad']:.2e} rad")
    for r in payload["asymmetric_clip_alias_floor"]:
        print(f"  asymmetric clip alias floor N = {r['N']}: max dist {r['max_dist_psi_to_0_or_pi_rad']:.2e} rad, "
              f"<= a-priori alias bound: {r['within_bound']} (max ratio {r['max_ratio_to_alias_bound']:.3f})")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
