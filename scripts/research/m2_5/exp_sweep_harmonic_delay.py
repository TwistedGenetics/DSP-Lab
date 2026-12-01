#!/usr/bin/env python3
"""M2.5 verification V4: exponential swept-sine harmonic separation (delay formula and synchronisation condition).

Claims (plan section N3.5).
 (a) For the exponential sweep x(t) = sin(phi(t)), phi(t) = 2 pi f1 L (e^{t/L} - 1), L = T / ln(f2/f1) (Farina 2000),
     the instantaneous frequency is f1 e^{t/L}, and k f1 e^{t/L} = f1 e^{(t + L ln k)/L}: the k-th harmonic follows the
     fundamental's frequency trajectory advanced by
         Delta t_k = L ln k = T ln(k) / ln(f2/f1).
     After deconvolution by the sweep, the k-th harmonic response therefore appears at time -Delta t_k.
 (b) Phase: k phi(t) = phi(t + Delta t_k) - 2 pi f1 L (k - 1). The harmonic copies are phase-synchronised with the
     fundamental for every k if and only if f1 L is an integer (the synchronised swept-sine of Novak et al. 2015;
     the rounding of L in Novak et al., DAFx-09). Otherwise harmonic k carries the extra phase -2 pi f1 L (k - 1)
     (mod 2 pi), and harmonic phases read from the deconvolved responses are wrong by that amount.

Checks:
 1. identity (b) on the sample grid, synchronised (f1 L = 17) and not (f1 L = 17.37): max |sin(k phi(t)) -
    sin(phi(t + Delta t_k) - 2 pi f1 L (k-1))| (must be rounding) and max |sin(k phi(t)) - sin(phi(t + Delta t_k))|
    (rounding only when synchronised);
 2. deconvolution: y = x + a2 x^2 + a3 x^3 (static polynomial; for a sine drive, x^2 = 1/2 - cos(2 phi)/2 and
    x^3 = (3 sin phi - sin 3 phi)/4); regularised spectral division in a tapered band; analytic (one-sided) impulse
    response; location of the envelope peaks for k = 2, 3 (fine evaluation of the band-limited response) against
    -Delta t_k; complex gain at each peak against the Chebyshev prediction, for the synchronised and the
    non-synchronised sweep (the latter must show the phase error -2 pi f1 L (k-1));
 3. source observation: the repository generator dsp_lab.signals.generators.exponential_sweep implements the Farina
    form with T = n / fs (compared to rounding here) and is not synchronised for the M2.1 fixture parameters
    (f1 L reported). The generator is a stimulus generator, not an analyser; dsp_lab.analysis is not imported.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/exp_sweep_harmonic_delay.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402

FS = 48000.0


def phase(t, f1, L):
    return 2.0 * math.pi * f1 * L * np.expm1(t / L)


def identity_check(f1, L, kmax=5, fs=FS):
    T = L * math.log(100.0)
    t = np.arange(int(T * fs)) / fs
    out = []
    for k in range(2, kmax + 1):
        dk = L * math.log(k)
        lhs = np.sin(k * phase(t, f1, L))
        with_offset = np.sin(phase(t + dk, f1, L) - 2.0 * math.pi * f1 * L * (k - 1))
        plain = np.sin(phase(t + dk, f1, L))
        theta = math.remainder(2.0 * math.pi * f1 * L * (k - 1), 2.0 * math.pi)
        out.append({"k": k, "delta_t_s": dk, "delta_t_samples": dk * fs,
                    "max_abs_identity_with_phase_term": float(np.max(np.abs(lhs - with_offset))),
                    "max_abs_identity_without_phase_term": float(np.max(np.abs(lhs - plain))),
                    "predicted_phase_offset_rad": -theta})
    return out


def deconvolution_check(f1, f2, L, a2, a3, fs=FS):
    T = L * math.log(f2 / f1)
    ns = int(math.floor(T * fs))
    t = np.arange(ns) / fs
    x = np.sin(phase(t, f1, L))
    y = x + a2 * x * x + a3 * x ** 3
    nfft = 1 << int(math.ceil(math.log2(4 * ns)))
    X = np.fft.rfft(x, nfft)
    Y = np.fft.rfft(y, nfft)
    f = np.arange(X.size) * fs / nfft
    # tapered analysis band inside [3 f1, f2] (overlap of the k <= 3 harmonic trajectories with the sweep band)
    lo, hi, taper = 4.0 * f1, 0.8 * f2, 0.15
    w = np.zeros_like(f)
    inb = (f >= lo) & (f <= hi)
    z = (f[inb] - lo) / (hi - lo)
    w[inb] = np.where(z < taper, 0.5 - 0.5 * np.cos(math.pi * z / taper),
                      np.where(z > 1 - taper, 0.5 - 0.5 * np.cos(math.pi * (1 - z) / taper), 1.0))
    beta = 1e-12 * np.max(np.abs(X)) ** 2
    H = w * Y * np.conj(X) / (np.abs(X) ** 2 + beta)
    idx = np.nonzero(w)[0]
    Hb, fb = H[idx], f[idx]
    p0 = 2.0 * np.sum(w) / nfft                       # analytic pulse peak value for a unit flat gain

    def h_analytic(tau):
        """Analytic band-limited response at times tau (s): (2/N) sum_{f>0} H(f) e^{j 2 pi f tau}, evaluated by
        direct summation in chunks of 64 time points (bounded memory)."""
        tau = np.atleast_1d(np.asarray(tau, dtype=np.float64))
        out = np.empty(tau.size, dtype=np.complex128)
        for s0 in range(0, tau.size, 64):
            tt = tau[s0:s0 + 64]
            out[s0:s0 + 64] = (2.0 / nfft) * (np.exp(2j * math.pi * np.outer(tt, fb)) @ Hb)
        return out

    # the same response on the sample grid by one inverse FFT (negative times wrap to the end of the buffer)
    Z = np.zeros(nfft, dtype=np.complex128)
    Z[idx] = 2.0 * Hb
    h_grid = np.fft.ifft(Z)

    # predicted complex gains for a sine drive (Chebyshev, sine convention converted to the analytic pulse):
    # sin(phi) -> +1; -cos(2 phi) = -sin(2phi + pi/2) -> -j... : the cos term maps to a factor j relative to sin.
    pred = {1: complex(1.0 + 0.75 * a3, 0.0), 2: -0.5 * a2 * 1j, 3: complex(-0.25 * a3, 0.0)}
    rows = []
    for k in (1, 2, 3):
        dk = L * math.log(k)
        theta = 2.0 * math.pi * f1 * L * (k - 1)
        expected_gain = pred[k] * complex(math.cos(-theta), math.sin(-theta))
        # coarse search on the sample grid over the region between neighbouring harmonic responses
        lo_t = -(L * math.log(k + 0.5))
        hi_t = -(L * math.log(k - 0.5)) if k > 1 else 0.5 * L * math.log(1.5)
        n_lo, n_hi = math.ceil(lo_t * fs), math.floor(hi_t * fs)
        n_idx = np.arange(n_lo, n_hi + 1)
        hv = np.abs(h_grid[n_idx % nfft])
        t0 = n_idx[int(np.argmax(hv))] / fs
        # fine search: +-1.5 samples at 0.01 sample, then +-0.01 sample at 1e-4 sample, then parabolic refinement
        fine = t0 + np.arange(-150, 151) * 1e-2 / fs
        t1 = fine[int(np.argmax(np.abs(h_analytic(fine))))]
        fine = t1 + np.arange(-100, 101) * 1e-4 / fs
        hv = np.abs(h_analytic(fine))
        i = int(np.argmax(hv))
        i = min(max(i, 1), fine.size - 2)
        den = hv[i - 1] - 2 * hv[i] + hv[i + 1]
        frac = 0.5 * (hv[i - 1] - hv[i + 1]) / den if den != 0 else 0.0
        t_peak = fine[i] + frac * 1e-4 / fs
        g = complex(h_analytic(t_peak)[0]) / p0
        rows.append({"k": k, "predicted_peak_time_s": -dk, "measured_peak_time_s": t_peak,
                     "peak_time_error_samples": (t_peak + dk) * fs,
                     "predicted_complex_gain": expected_gain, "measured_complex_gain": g,
                     "gain_relative_error": abs(g - expected_gain) / abs(expected_gain),
                     "phase_error_rad": C.wrap_pi(math.atan2(g.imag, g.real)
                                                  - math.atan2(expected_gain.imag, expected_gain.real)),
                     "predicted_phase_offset_from_sync_rad": -math.remainder(theta, 2 * math.pi)})
    return {"f1_hz": f1, "f2_hz": f2, "L_s": L, "f1_L": f1 * L, "T_s": T, "samples": ns, "nfft": nfft,
            "analysis_band_hz": [lo, hi], "taper_fraction": taper, "a2": a2, "a3": a3, "harmonics": rows}


def repository_generator_check():
    from dsp_lab.signals import generators as gen  # stimulus generator only (not dsp_lab.analysis)

    n, f1, f2 = 1 << 15, 50.0, 20000.0
    T = n / FS
    L = T / math.log(f2 / f1)
    t = np.arange(n) / FS
    mine = np.sin(2.0 * math.pi * f1 * T / math.log(f2 / f1) * (np.exp(t * math.log(f2 / f1) / T) - 1.0))
    theirs = gen.exponential_sweep(FS, n, f1, f2, 1.0)
    fixtures = []
    for (nn, a, b, where) in [(1 << 16, 100.0, 10000.0, "cases_m2_1._sweep default (LAB-TF-019 ff.)"),
                              (1 << 15, 50.0, 20000.0, "cases_m2_1._sweep_level_stimuli / _sweep_pair"),
                              (1 << 14, 50.0, 20000.0, "cases_m2_1_ca._sweep"),
                              (16384, 20.0, 20000.0, "cases.py exponential sweep 20 Hz-20 kHz")]:
        LL = (nn / FS) / math.log(b / a)
        fixtures.append({"where": where, "n": nn, "f1_hz": a, "f2_hz": b, "f1_L": a * LL,
                         "synchronised": abs(a * LL - round(a * LL)) < 1e-9})
    return {"max_abs_difference_vs_farina_form": float(np.max(np.abs(mine - theirs))),
            "checked_parameters": {"n": n, "f1_hz": f1, "f2_hz": f2, "L_s": L},
            "m2_1_fixture_sweeps": fixtures}


def main() -> None:
    f1, f2, T_hat = 40.0, 4000.0, 2.0
    r = math.log(f2 / f1)
    L_sync = round(f1 * T_hat / r) / f1
    L_nosync = (round(f1 * T_hat / r) + 0.37) / f1
    ident = {"synchronised": identity_check(f1, L_sync), "not_synchronised": identity_check(f1, L_nosync)}
    a2, a3 = 0.1, -0.2
    dec = {"synchronised": deconvolution_check(f1, f2, L_sync, a2, a3),
           "not_synchronised": deconvolution_check(f1, f2, L_nosync, a2, a3)}
    repo = repository_generator_check()
    worst_id = max(row["max_abs_identity_with_phase_term"] for v in ident.values() for row in v)
    sync_plain = max(row["max_abs_identity_without_phase_term"] for row in ident["synchronised"])
    nosync_plain = min(row["max_abs_identity_without_phase_term"] for row in ident["not_synchronised"])
    worst_dt = max(abs(h["peak_time_error_samples"]) for v in dec.values() for h in v["harmonics"])
    sync_phase = max(abs(h["phase_error_rad"]) for h in dec["synchronised"]["harmonics"])
    nosync_phase = max(abs(h["phase_error_rad"]) for h in dec["not_synchronised"]["harmonics"])
    sync_gain = max(h["gain_relative_error"] for h in dec["synchronised"]["harmonics"])
    payload = {
        "claim": "exponential-sweep harmonic delay Delta t_k = T ln k / ln(f2/f1) = L ln k; harmonic phases "
                 "synchronised iff f1 L is an integer",
        "identity": ident, "deconvolution": dec, "repository_generator": repo,
        "summary": {"max_abs_identity_with_phase_term": worst_id,
                    "synchronised_max_abs_identity_without_phase_term": sync_plain,
                    "not_synchronised_min_abs_identity_without_phase_term": nosync_plain,
                    "max_abs_peak_time_error_samples": worst_dt,
                    "synchronised_max_abs_phase_error_rad": sync_phase,
                    "not_synchronised_max_abs_phase_error_rad_after_predicted_offset": nosync_phase,
                    "synchronised_max_gain_relative_error": sync_gain},
    }
    path = C.write_result("exp_sweep_harmonic_delay", payload)
    print("V4 exponential-sweep harmonic delay and synchronisation")
    print(f"  identity k phi(t) = phi(t + L ln k) - 2 pi f1 L (k-1): max residual {worst_id:.2e}")
    print(f"  without the phase term: synchronised (f1 L = {f1 * L_sync:g}) {sync_plain:.2e}; "
          f"not synchronised (f1 L = {f1 * L_nosync:g}) >= {nosync_plain:.2f}")
    for name, v in dec.items():
        print(f"  deconvolution, {name} (f1 L = {v['f1_L']:g}, T = {v['T_s']:.4f} s, band {v['analysis_band_hz']} Hz):")
        for h in v["harmonics"]:
            print(f"    k = {h['k']}: peak at {h['measured_peak_time_s'] * FS:+.4f} samples, predicted "
                  f"{h['predicted_peak_time_s'] * FS:+.4f} (error {h['peak_time_error_samples']:+.2e}); "
                  f"gain rel. error {h['gain_relative_error']:.2e}; phase error vs prediction incl. sync term "
                  f"{h['phase_error_rad']:+.2e} rad (sync term {h['predicted_phase_offset_from_sync_rad']:+.3f})")
    print(f"  repository generator vs Farina form: max |diff| {repo['max_abs_difference_vs_farina_form']:.2e}")
    for fx in repo["m2_1_fixture_sweeps"]:
        print(f"    {fx['where']}: f1 L = {fx['f1_L']:.4f} (synchronised: {fx['synchronised']})")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
