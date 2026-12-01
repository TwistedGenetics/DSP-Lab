"""M2.6 research verification: wavetable interpolation error spectra (kernel images) against direct computation.

A table of L samples holds one period of a band-limited waveform, T[m] = sum_{|k| <= K} T^_k exp(j 2 pi k m / L).
Reading it with an interpolation kernel h gives the continuous-phase function g(phi) = sum_m T[m mod L] h(phi - m),
whose Fourier series in the table phase is

    g(phi) = sum_p G_p exp(j 2 pi p phi / L),   G_p = T^_{p mod L} H(p / L),   H(nu) = int h(x) exp(-j 2 pi nu x) dx.

So the interpolated oscillator has (i) in-band harmonics k scaled by H(k/L) (passband droop and phase), and (ii)
"images": spurious HARMONICS of the same fundamental at p = k + r L (r != 0) with amplitude T^_k H((k + r L)/L). Images
below fs/2 are in-band spurious harmonics (M2.6); images above fs/2 fold (M2.3).

Claims checked (docs/M2_6_IMPLEMENTATION_PLAN.md, R3 rows marked "Verified here"):

V-WT-1  G_p = T^_{p mod L} H(p/L) for drop-sample (H = sinc(nu) e^{-j pi nu}), nearest (sinc), linear (sinc^2),
        Keys cubic a = -1/2 and 4-point Lagrange kernels, |p| <= 4L, against direct Gauss-Legendre quadrature of g
        (with a quadrature convergence record). H itself from (a) closed forms and (b) the generic derivative-jump
        formula H = sum_i sum_q dh^(q)_i e^{-j 2 pi nu x_i} / (j 2 pi nu)^(q+1).
V-WT-2  Keys (1981) cubic: the closed form of Park and Schowengerdt (1983) for H is compared with the jump formula
        and the quadrature (reported as agreeing or not; it is cited only if it agrees).
V-WT-3  End to end, linear interpolation: the direct DFT of an actual coherent table readout (P periods in N output
        samples, gcd(P, N) = 1, exact integer phase) equals the closed-form sum of ALL images folded onto each bin,
            X[b] = T^_{p0} L^2 sin^2(pi p0/L) / (N sin^2(pi p0/N)),  p0 = b P^-1 mod N  (L | N),
        and for drop-sample readout X[b] = T^_{p0} L sin(pi p0/L) e^{-j pi p0/L} cot(pi p0/N) plus the exact
        half-jump correction at samples landing on a table boundary. Mutant predictions (no kernel response; droop
        but no images) disagree. Keys cubic end to end with a truncated image sum and an explicit tail bound.
V-WT-4  The time-domain RMS interpolation error equals the spectral prediction (Parseval) for the same readout.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/wavetable_interpolation.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: three agents share a 2-CPU machine

import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
from numpy.polynomial import Polynomial as Poly  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import direct_dft_bins, max_abs, write_json  # noqa: E402

L = 64
K = 20


def sinc(v: np.ndarray) -> np.ndarray:
    return np.sinc(v)  # sin(pi v)/(pi v), with sinc(0) = 1


# kernels as piecewise polynomials: list of (lo, hi, Polynomial in x) on [lo, hi)
A_KEYS = -0.5
KERNELS = {
    "drop_sample": [(0.0, 1.0, Poly([1.0]))],
    "nearest": [(-0.5, 0.5, Poly([1.0]))],
    "linear": [(-1.0, 0.0, Poly([1.0, 1.0])), (0.0, 1.0, Poly([1.0, -1.0]))],
    "keys_cubic_a_-0.5": [
        (-2.0, -1.0, Poly([-4 * A_KEYS, -8 * A_KEYS, -5 * A_KEYS, -A_KEYS])),
        (-1.0, 0.0, Poly([1.0, 0.0, -(A_KEYS + 3), -(A_KEYS + 2)])),
        (0.0, 1.0, Poly([1.0, 0.0, -(A_KEYS + 3), (A_KEYS + 2)])),
        (1.0, 2.0, Poly([-4 * A_KEYS, 8 * A_KEYS, -5 * A_KEYS, A_KEYS])),
    ],
    "lagrange_4pt": [
        (-2.0, -1.0, Poly.fromroots([-3, -2, -1]) / 6.0),
        (-1.0, 0.0, -Poly.fromroots([-2, -1, 1]) / 2.0),
        (0.0, 1.0, Poly.fromroots([-1, 1, 2]) / 2.0),
        (1.0, 2.0, -Poly.fromroots([1, 2, 3]) / 6.0),
    ],
}


def kernel_eval(name: str, x: np.ndarray) -> np.ndarray:
    out = np.zeros_like(x)
    for lo, hi, p in KERNELS[name]:
        m = (x >= lo) & (x < hi)
        out[m] = p(x[m])
    return out


def kernel_jump_spectrum(name: str, nu: np.ndarray) -> np.ndarray:
    """H(nu) = sum_i sum_q dh^(q)(x_i) exp(-j 2 pi nu x_i) / (j 2 pi nu)^(q+1), nu != 0 (derivative-jump formula)."""
    pieces = KERNELS[name]
    edges = sorted({e for lo, hi, _ in pieces for e in (lo, hi)})
    w = 2j * np.pi * nu
    H = np.zeros(nu.size, dtype=np.complex128)
    for xe in edges:
        right = next((p for lo, hi, p in pieces if lo == xe), None)
        left = next((p for lo, hi, p in pieces if hi == xe), None)
        for q in range(4):
            r = right.deriv(q)(xe) if right is not None else 0.0
            lft = left.deriv(q)(xe) if left is not None else 0.0
            d = r - lft
            if d != 0.0:
                H += d * np.exp(-1j * 2 * np.pi * nu * xe) / w ** (q + 1)
    return H


def kernel_quadrature_spectrum(name: str, nu: np.ndarray, sub: int = 64, nodes: int = 16) -> np.ndarray:
    xg, wg = np.polynomial.legendre.leggauss(nodes)
    H = np.zeros(nu.size, dtype=np.complex128)
    for lo, hi, p in KERNELS[name]:
        e = np.linspace(lo, hi, sub + 1)
        for a, b in zip(e[:-1], e[1:]):
            x = 0.5 * (b - a) * xg + 0.5 * (b + a)
            H += (np.exp(-2j * np.pi * np.outer(nu, x)) * (p(x) * 0.5 * (b - a) * wg)).sum(axis=1)
    return H


def kernel_spectrum(name: str, nu: np.ndarray) -> np.ndarray:
    """H(nu) for the predictions: quadrature for |nu| < 4, where the 1/nu^(q+1) terms of the jump formula cancel
    (rounding up to ~1e-11 measured), and the jump formula above, where quadrature would need ever more nodes."""
    H = np.ones(nu.size, dtype=np.complex128)
    small = np.abs(nu) < 4
    if small.any():
        H[small] = kernel_quadrature_spectrum(name, nu[small])
    big = ~small
    if big.any():
        H[big] = kernel_jump_spectrum(name, nu[big])
    return H


def closed_form_spectrum(name: str, nu: np.ndarray) -> np.ndarray | None:
    if name == "drop_sample":
        return sinc(nu) * np.exp(-1j * np.pi * nu)
    if name == "nearest":
        return sinc(nu).astype(np.complex128)
    if name == "linear":
        return (sinc(nu) ** 2).astype(np.complex128)
    if name.startswith("keys"):
        # Park and Schowengerdt (1983), as recalled; verified (or not) below, nu != 0
        a = A_KEYS
        pv2 = (np.pi * nu) ** 2
        return ((3.0 / pv2) * (sinc(nu) ** 2 - sinc(2 * nu))
                + (2.0 * a / pv2) * (3 * sinc(2 * nu) ** 2 - 2 * sinc(2 * nu) - sinc(4 * nu))).astype(np.complex128)
    return None


def table() -> tuple[np.ndarray, dict[int, complex]]:
    That = {}
    for k in range(1, K + 1):
        c = (0.5 / k) * complex(math.cos(0.37 * k * k), math.sin(0.37 * k * k))
        That[k] = c
        That[-k] = c.conjugate()
    m = np.arange(L)
    T = np.zeros(L)
    for k, c in That.items():
        T += (c * np.exp(2j * np.pi * ((k * m) % L) / L)).real
    return T, That


def That_of(That: dict[int, complex], p: np.ndarray) -> np.ndarray:
    k = np.mod(p + L // 2, L) - L // 2
    return np.array([That.get(int(v), 0j) for v in k])


def g_eval(T: np.ndarray, name: str, phi: np.ndarray) -> np.ndarray:
    fl = np.floor(phi).astype(np.int64)
    out = np.zeros_like(phi)
    for d in range(-2, 3):
        m = fl + d
        out += T[np.mod(m, L)] * kernel_eval(name, phi - m)
    return out


def continuous_check(T: np.ndarray, That: dict[int, complex]) -> list[dict]:
    rows = []
    ps = np.arange(-4 * L, 4 * L + 1)
    nu = ps / L
    nz = ps != 0
    xg, wg = np.polynomial.legendre.leggauss(16)
    for name in KERNELS:
        G = {}
        for sub in (4, 8):
            edges = np.arange(0, 2 * L * sub + 1) / (2 * sub)  # aligned to integer and half-integer breakpoints
            a, b = edges[:-1], edges[1:]
            phi = (0.5 * (b - a))[:, None] * xg[None, :] + (0.5 * (b + a))[:, None]
            wts = (0.5 * (b - a))[:, None] * wg[None, :]
            phi = phi.ravel()
            wts = wts.ravel()
            gv = g_eval(T, name, phi) * wts
            G[sub] = np.array([(gv * np.exp(-2j * np.pi * ((p * phi) % L) / L)).sum() for p in ps]) / L
        Hj = np.ones(ps.size, dtype=np.complex128)
        Hj[nz] = kernel_jump_spectrum(name, nu[nz])
        Hq = kernel_quadrature_spectrum(name, nu)
        pred = That_of(That, ps) * kernel_spectrum(name, nu)
        row = {"kernel": name, "harmonic_range": "|p| <= 4L",
               "g_quadrature_convergence_max_abs": max_abs(G[4] - G[8]),
               "max_abs_G_minus_That_H": max_abs(G[8] - pred),
               "max_abs_G_minus_That_H_jump_formula_only": max_abs(G[8] - That_of(That, ps) * Hj),
               "max_abs_H_jump_minus_H_quadrature": max_abs(Hj - Hq),
               "max_abs_H_jump_minus_H_quadrature_for_abs_nu_ge_1": max_abs((Hj - Hq)[np.abs(nu) >= 1]),
               "max_abs_G": max_abs(G[8])}
        Hc = closed_form_spectrum(name, nu[nz])
        if Hc is not None:
            row["max_abs_H_closed_form_minus_H_jump"] = max_abs(Hc - Hj[nz])
            row["max_abs_H_closed_form_minus_H_quadrature"] = max_abs(Hc - Hq[nz])
        # passband droop and first images (relative to the source harmonic)
        kk = np.array([1, 5, 10, 20])
        Hk = Hj[np.searchsorted(ps, kk)]
        Him = Hj[np.searchsorted(ps, kk - L)]
        row["passband_gain_db_at_k"] = {int(k): 20 * math.log10(abs(h)) for k, h in zip(kk, Hk)}
        row["passband_phase_rad_at_k"] = {int(k): float(np.angle(h)) for k, h in zip(kk, Hk)}
        row["image_k_minus_L_level_db_re_source_at_k"] = {int(k): 20 * math.log10(abs(hi) / abs(h))
                                                          for k, h, hi in zip(kk, Hk, Him)}
        rows.append(row)
        print(f"  {name:18s} |G - T^H| {row['max_abs_G_minus_That_H']:.1e} (quad conv "
              f"{row['g_quadrature_convergence_max_abs']:.1e}); |H_jump - H_quad| {row['max_abs_H_jump_minus_H_quadrature']:.1e}"
              + (f"; |H_closed - H_quad| {row['max_abs_H_closed_form_minus_H_quadrature']:.1e}" if Hc is not None else "")
              + f"; droop k=20 {row['passband_gain_db_at_k'][20]:.3f} dB")
    return rows


def readout(T: np.ndarray, name: str, N: int, P: int) -> np.ndarray:
    n = np.arange(N, dtype=np.int64)
    num = n * P * L  # phase in table samples = num / N, exactly
    i = np.mod(num // N, L)
    frac = np.mod(num, N) / N
    if name == "drop_sample":
        return T[i]
    if name == "linear":
        return (1 - frac) * T[i] + frac * T[np.mod(i + 1, L)]
    if name.startswith("keys"):
        y = np.zeros(N)
        for d in (-1, 0, 1, 2):
            y += T[np.mod(i + d, L)] * kernel_eval(name, frac - d)
        return y
    raise ValueError(name)


def end_to_end(T: np.ndarray, That: dict[int, complex]) -> list[dict]:
    N = 4096
    assert N % L == 0 and (N // L) % 2 == 0
    rows = []
    for P in (37, 173, 1001):
        assert math.gcd(P, N) == 1
        b_all = np.arange(N)
        p0 = np.mod(b_all * pow(P, -1, N), N)
        p0s = np.where(p0 > N // 2, p0 - N, p0)  # trig with period pi: small arguments
        Th = That_of(That, p0s)
        nz = p0s != 0
        # ideal readout: only the table's own harmonics, unity gain
        n = np.arange(N, dtype=np.int64)
        ideal = np.zeros(N)
        for k, c in That.items():
            ideal += (c * np.exp(2j * np.pi * np.mod(k * P * n, N) / N)).real
        for name in ("linear", "drop_sample", "keys_cubic_a_-0.5"):
            y = readout(T, name, N, P)
            X = direct_dft_bins(y, b_all)
            pred = np.zeros(N, dtype=np.complex128)
            info = {}
            if name == "linear":
                pred[nz] = Th[nz] * L * L * np.sin(np.pi * p0s[nz] / L) ** 2 / (N * np.sin(np.pi * p0s[nz] / N) ** 2)
                info["prediction"] = "exact closed-form sum over all images"
            elif name == "drop_sample":
                pred[nz] = (Th[nz] * L * np.sin(np.pi * p0s[nz] / L) * np.exp(-1j * np.pi * p0s[nz] / L)
                            / np.tan(np.pi * p0s[nz] / N))
                # samples whose table phase is an exact integer take T[i] (value after the jump); the Fourier series
                # converges to the half-jump value there: add the difference explicitly
                on_jump = np.mod(n * P * L, N) == 0
                i = np.mod(n * P * L // N, L)
                corr = np.where(on_jump, 0.5 * (T[i] - T[np.mod(i - 1, L)]), 0.0)
                pred += direct_dft_bins(corr, b_all)
                info["prediction"] = "exact closed-form sum over all images + half-jump correction"
                info["samples_on_table_boundaries"] = int(on_jump.sum())
            else:
                S = 400
                s = np.arange(-S, S + 1)
                for c0 in range(0, N, 256):  # chunked over bins to bound memory
                    pp = p0s[c0:c0 + 256, None] + N * s[None, :]
                    nu = (pp / L).ravel()
                    Hs = kernel_spectrum(name, nu)
                    pred[c0:c0 + 256] = N * (Th[c0:c0 + 256, None] * Hs.reshape(pp.shape)).sum(axis=1)
                # tail bound: |H(nu)| <= A/(2 pi nu)^3 + B/(2 pi nu)^4 (C1 kernel), |p0 + sN| >= (|s| - 1/2) N
                pieces = KERNELS[name]
                edges = sorted({e for lo, hi, _ in pieces for e in (lo, hi)})
                A = B = 0.0
                for xe in edges:
                    rp = next((p for lo, hi, p in pieces if lo == xe), None)
                    lp = next((p for lo, hi, p in pieces if hi == xe), None)
                    A += abs((rp.deriv(2)(xe) if rp else 0.0) - (lp.deriv(2)(xe) if lp else 0.0))
                    B += abs((rp.deriv(3)(xe) if rp else 0.0) - (lp.deriv(3)(xe) if lp else 0.0))
                tmax = max(abs(c) for c in That.values())
                ss = np.arange(S + 1, S + 2_000_001, dtype=np.float64)
                v = 2 * np.pi * (ss - 0.5) * N / L
                tail = N * tmax * 2 * float(np.sum(A / v ** 3 + B / v ** 4))
                info["prediction"] = f"image sum truncated at |s| <= {S}"
                info["image_tail_bound_abs"] = tail
            err = X - pred
            # mutants: (a) ideal readout (no kernel, no images); (b) droop applied, images omitted
            Xid = direct_dft_bins(ideal, b_all)
            inband = np.abs(p0s) <= K
            Hk = kernel_spectrum(name, p0s / L)
            mut_b = np.where(inband, N * Th * Hk, 0)
            # Parseval: time-domain RMS error versus spectral prediction
            rms_time = float(np.sqrt(np.mean((y - ideal) ** 2)))
            rms_spec = float(np.sqrt(np.sum(np.abs(pred - Xid) ** 2)) / N)
            row = {"kernel": name, "N": N, "periods_P": P, "increment_table_samples_per_output_sample": P * L / N,
                   **info,
                   "max_abs_dft_minus_prediction": max_abs(err),
                   "max_abs_dft": max_abs(X),
                   "mutant_no_kernel_no_images_max_abs_error": max_abs(X - Xid),
                   "mutant_droop_without_images_max_abs_error": max_abs(X - mut_b),
                   "rms_error_time_domain": rms_time, "rms_error_spectral_prediction": rms_spec,
                   "rms_error_relative_difference": abs(rms_time - rms_spec) / rms_time,
                   "rms_ideal": float(np.sqrt(np.mean(ideal ** 2)))}
            rows.append(row)
            print(f"  P={P:4d} inc={P * L / N:6.3f} {name:18s} max|DFT-pred| {row['max_abs_dft_minus_prediction']:.1e} "
                  f"(max|X| {row['max_abs_dft']:.0f}); mutants {row['mutant_no_kernel_no_images_max_abs_error']:.1e} / "
                  f"{row['mutant_droop_without_images_max_abs_error']:.1e}; rms time {rms_time:.4e} spec {rms_spec:.4e}")
    return rows


def main() -> None:
    started = time.perf_counter()
    print(f"M2.6 research: wavetable interpolation spectra (L = {L}, K = {K})")
    T, That = table()
    print("V-WT-1/2 continuous kernel spectra")
    cont = continuous_check(T, That)
    print("V-WT-3/4 end-to-end coherent readout")
    e2e = end_to_end(T, That)
    path = write_json("wavetable_interpolation", {
        "claims": ["V-WT-1", "V-WT-2", "V-WT-3", "V-WT-4"],
        "table": {"L": L, "K": K, "coefficients": "T^_k = (0.5/k) exp(j 0.37 k^2), T^_{-k} = conj"},
        "kernel_definitions": {k: [(lo, hi, list(p.coef)) for lo, hi, p in v] for k, v in KERNELS.items()},
        "continuous": cont, "end_to_end": e2e,
    }, __file__, started)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
