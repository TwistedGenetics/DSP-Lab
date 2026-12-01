#!/usr/bin/env python3
"""M2.5 verification V7: best linear approximation (BLA) under random-phase multisines, odd/even detection lines, and
the periodicity criterion separating nonlinear distortion from time variance and noise.

Claims (plan sections N3.6, N5.5, N5.7).
 (a) Exact finite-F BLA of a cubic. For g(x) = a1 x + a2 x^2 + a3 x^3 and an odd multisine of F equal-amplitude tones
     (amplitude A, independent uniform phases, excited bins odd, no DC or Nyquist), the expected output at an excited
     bin k, divided by the input line, is
         G_BLA = a1 + a3 A^2 (3F/2 - 3/4)
     (deterministic phase-cancelling combinations: the self term (3/4) a3 A^3 and the pair terms (3/2) a3 A^3 for
     each other tone; every other third-order combination has a random phase and zero mean; even-order terms of an
     odd multisine land on even bins only). Bussgang's theorem for Gaussian input gives a1 + 3 a3 sigma^2 with
     sigma^2 = F A^2 / 2, i.e. a1 + (3/2) a3 F A^2: the finite-F value differs by -(3/4) a3 A^2.
 (b) Parity of detection lines. Products of an odd number of odd bins are odd; of an even number, even. Hence for an
     odd multisine, even-order nonlinearity appears only at even bins (and DC), odd-order only at odd bins; odd bins
     left unexcited ("random-odd" design) detect odd-order distortion.
 (c) Periodicity. In steady state a time-invariant nonlinear system driven by a P-periodic input gives a P-periodic
     output: over M whole periods its DFT is zero (to rounding) at every bin that is not a multiple of M. Time
     variance not synchronous with the period and noise put energy there; time variance concentrates it near the
     excited lines (modulation sidebands), white noise spreads it uniformly.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/multisine_bla.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402

# Seed root for this research script only (not a DSP-Lab calibration or held-out root; see plan section N6).
SEED_ROOT = 0x4D325F35  # "M2_5"


def multisine(P, bins, amp, phases):
    n = np.arange(P, dtype=np.float64)
    x = np.zeros(P)
    for k, ph in zip(bins, phases):
        x += amp * np.cos(2.0 * math.pi * ((k * np.arange(P, dtype=np.int64)) % P) / P + ph)
    del n
    return x


def bla_check(rng, P, F, R, A=0.05):
    """Monte Carlo over R independent phase realisations; the realisation means of G over the F excited bins are
    independent, so the standard error of the grand mean is std(realisation means) / sqrt(R)."""
    bins = np.arange(1, 2 * F, 2)          # odd bins 1 .. 2F-1
    a1, a2, a3 = 1.0, 0.3, -2.0
    G = np.empty((R, F), dtype=np.complex128)
    for r in range(R):
        ph = rng.uniform(0.0, 2.0 * math.pi, F)
        x = multisine(P, bins, A, ph)
        y = a1 * x + a2 * x * x + a3 * x ** 3
        X = np.fft.rfft(x)[bins]
        Y = np.fft.rfft(y)[bins]
        G[r] = Y / X
    g_r = G.mean(axis=1)
    mean = complex(g_r.mean())
    se = float(np.std(g_r.real, ddof=1) / math.sqrt(R))
    exact = a1 + a3 * A * A * (1.5 * F - 0.75)
    bussgang = a1 + 1.5 * a3 * F * A * A
    se_bin = np.std(G.real, axis=0, ddof=1) / math.sqrt(R)
    z_bin = (G.real.mean(axis=0) - exact) / se_bin
    return {"P": P, "F": int(F), "A": A, "a": [a1, a2, a3], "realisations": R,
            "highest_third_order_bin": int(3 * bins[-1]), "no_fold": bool(3 * bins[-1] < P // 2),
            "G_exact_finite_F": exact, "G_bussgang_gaussian": bussgang,
            "finite_F_correction_predicted": -0.75 * a3 * A * A,
            "G_monte_carlo_mean": mean, "standard_error_real": se,
            "z_vs_exact": (mean.real - exact) / se, "z_vs_bussgang": (mean.real - bussgang) / se,
            "mean_imag": mean.imag,
            "per_bin_abs_z_max": float(np.max(np.abs(z_bin))),
            "per_bin_z_rms": float(np.sqrt(np.mean(z_bin * z_bin)))}


def parity_check(rng):
    P = 4096
    odd = np.arange(1, 402, 2)
    # random-odd design: in each group of 3 consecutive odd bins leave one out at random (detection line)
    groups = odd[: (odd.size // 3) * 3].reshape(-1, 3)
    drop = groups[np.arange(groups.shape[0]), rng.integers(0, 3, groups.shape[0])]
    excited = np.setdiff1d(odd, drop)
    ph = rng.uniform(0.0, 2.0 * math.pi, excited.size)
    x = multisine(P, excited, 0.05, ph)
    even_bins = np.arange(2, 2 * 401 + 1, 2)
    detect_odd = drop
    out = {}
    for name, (a2, a3) in {"even only (a2 = 0.3, a3 = 0)": (0.3, 0.0),
                           "odd only (a2 = 0, a3 = -2)": (0.0, -2.0),
                           "both": (0.3, -2.0), "linear": (0.0, 0.0)}.items():
        y = x + a2 * x * x + a3 * x ** 3
        Y = np.fft.rfft(y) * 2.0 / P
        out[name] = {"max_abs_even_bins": float(np.max(np.abs(Y[even_bins]))),
                     "max_abs_odd_detection_bins": float(np.max(np.abs(Y[detect_odd])))}
    noise = rng.standard_normal(P) * 1e-4
    Yn = np.fft.rfft(noise) * 2.0 / P
    out["white noise sigma 1e-4 (no device)"] = {
        "rms_even_bins": float(np.sqrt(np.mean(np.abs(Yn[even_bins]) ** 2))),
        "rms_odd_detection_bins": float(np.sqrt(np.mean(np.abs(Yn[detect_odd]) ** 2)))}
    return {"P": P, "excited": int(excited.size), "detection_lines_odd": int(drop.size), "results": out}


def periodicity_check(rng):
    P, M = 1024, 8
    N = P * M
    bins = np.arange(5, 206, 8)          # sparse: 26 tones, spacing 8 bins per period
    ph = rng.uniform(0.0, 2.0 * math.pi, bins.size)
    x1 = multisine(P, bins, 0.1, ph)
    x = np.tile(x1, M)
    n = np.arange(N, dtype=np.float64)
    tv_rate = 0.37 / P                   # 0.37 cycles per period: not synchronous with the period
    noise = rng.standard_normal(N) * 1e-3
    cases = {
        "cubic (time-invariant nonlinear)": x - 2.0 * x ** 3,
        "time-varying gain 1 + 0.05 sin (linear)": x * (1.0 + 0.05 * np.sin(2.0 * math.pi * tv_rate * n)),
        "white noise sigma 1e-3 added to a linear device": x + noise,
        "cubic + white noise": x - 2.0 * x ** 3 + noise,
        "cubic + time-varying gain": (x - 2.0 * x ** 3) * (1.0 + 0.05 * np.sin(2.0 * math.pi * tv_rate * n)),
    }
    k_all = np.arange(1, N // 2)
    inter = k_all[k_all % M != 0]
    lines = bins * M
    near = np.zeros(N // 2 + 1, dtype=bool)
    for b in lines:
        near[max(b - 4, 0): b + 5] = True
    near_inter = near[inter]
    bin_fraction = float(np.mean(near_inter))
    out = {}
    for name, y in cases.items():
        Y = np.fft.rfft(y)
        pw = np.abs(Y[inter]) ** 2
        tot = float(np.sum(np.abs(Y[1:N // 2]) ** 2))
        inter_frac = float(np.sum(pw)) / tot
        conc = (float(np.sum(pw[near_inter])) / float(np.sum(pw)) / bin_fraction) if np.sum(pw) > 0 else None
        per = y.reshape(M, P)
        var = float(np.max(np.std(per, axis=0)))
        out[name] = {"inter_harmonic_power_fraction": inter_frac,
                     "concentration_near_excited_lines": conc,
                     "max_period_to_period_std": var}
    return {"P": P, "periods": M, "tones": int(bins.size), "near_window_bins": 4,
            "inter_harmonic_bin_fraction_near_lines": bin_fraction, "results": out}


def main() -> None:
    rng = np.random.default_rng(SEED_ROOT)
    bla = [bla_check(rng, 64, 5, 20000), bla_check(rng, 256, 21, 4000), bla_check(rng, 4096, 201, 400)]
    par = parity_check(rng)
    per = periodicity_check(rng)
    payload = {
        "claim": "finite-F BLA of a cubic under random-phase odd multisines; parity of detection lines; "
                 "periodicity separates time-invariant nonlinear distortion from time variance and noise",
        "seed_root": SEED_ROOT, "numpy_bit_generator": "PCG64 (default_rng)",
        "bla": bla, "parity": par, "periodicity": per,
    }
    path = C.write_result("multisine_bla", payload)
    print("V7 multisine BLA, detection lines, periodicity criterion")
    for b in bla:
        print(f"  BLA F = {b['F']:>3} (P = {b['P']}, R = {b['realisations']}): exact {b['G_exact_finite_F']:.6f}, "
              f"Bussgang {b['G_bussgang_gaussian']:.6f}, Monte Carlo {b['G_monte_carlo_mean'].real:.6f} "
              f"(SE {b['standard_error_real']:.1e}); z vs exact {b['z_vs_exact']:+.2f}, z vs Bussgang "
              f"{b['z_vs_bussgang']:+.2f}; per-bin |z| max {b['per_bin_abs_z_max']:.2f}")
    for k, v in par["results"].items():
        print(f"  parity {k}: " + ", ".join(f"{a} {b:.2e}" for a, b in v.items()))
    print(f"  periodicity (M = {per['periods']} periods; inter-harmonic bins near lines: "
          f"{per['inter_harmonic_bin_fraction_near_lines']:.3f}):")
    for k, v in per["results"].items():
        conc = v["concentration_near_excited_lines"]
        print(f"    {k}: inter-harmonic power fraction {v['inter_harmonic_power_fraction']:.2e}, "
              f"concentration {conc if conc is None else round(conc, 2)}, period-to-period std "
              f"{v['max_period_to_period_std']:.1e}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
