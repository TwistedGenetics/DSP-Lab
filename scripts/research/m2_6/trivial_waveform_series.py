"""M2.6 research verification: Fourier series of trivial waveforms, the step-plus-ramp formula, and sampling.

Waveforms have period 1 and are written x(t) = sum_k c_k exp(j 2 pi k t) (contract C3: the one-sided component k is
Re{2 c_k exp(j 2 pi k t)}, peak amplitude 2|c_k|, cosine phase arg c_k).

Claims checked (docs/M2_6_IMPLEMENTATION_PLAN.md, R3 rows marked "Verified here"):

V-TW-1  Closed forms: saw 2t - 1 on [0, 1): c_k = j/(pi k); square (+1 on (0, 1/2), -1 on (1/2, 1)): c_k = -2j/(pi k),
        k odd; triangle 1 - 4|t| on [-1/2, 1/2): c_k = 4/(pi^2 k^2), k odd; centred unipolar pulse of duty D:
        c_k = sin(pi k D)/(pi k). Checked against direct Gauss-Legendre quadrature of the waveform (no integration
        by parts), with a quadrature convergence record.
V-TW-2  Step-plus-ramp (jump and slope-change) formula for any piecewise-linear periodic waveform:
        c_k = sum_i [dJ_i / (j 2 pi k) + dS_i / (j 2 pi k)^2] exp(-j 2 pi k t_i), k != 0,
        with dJ_i the jump and dS_i the slope change at breakpoint t_i. Checked against the same quadrature for the
        four waveforms above and for a hard-synced saw (slave/master ratio 17/10) and an asymmetric triangle.
V-TW-3  Sampling convention: the M-point DFT of a waveform sampled with the half-jump value at a sample that falls
        exactly on a discontinuity equals the folded Fourier series sum_r c_{k + r M} exactly (closed forms: saw
        (j/M) cot(pi k/M); triangle 4 / (M^2 sin^2(pi k/M)), k odd). With the one-sided value at the jump the DFT
        differs from it by exactly the half-jump impulse, and the fine-grid convergence order drops from M^-2 to M^-1
        (measured for M = 2^10 ... 2^20).
V-TW-4  A naive saw at a coherent audio-rate frequency (P periods in N samples, gcd(P, N) = 1) has the exact DFT
        X[b] = j cot(pi k0 / N), k0 = b P^-1 mod N (all aliases included), with the half-jump value at n = 0.
V-TW-5  Gibbs overshoot of the ideal band-limited square tends to (Si(pi)/pi - 1/2) of the jump (0.0895):
        tabulated for 8 ... 2048 odd harmonics. It is a property of the ideal band-limited reference, not a defect.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/trivial_waveform_series.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: three agents share a 2-CPU machine

import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction  # noqa: E402

import numpy as np  # noqa: E402
import scipy.optimize  # noqa: E402
import scipy.special  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import direct_dft_bins, max_abs, write_json  # noqa: E402

KS = np.array([1, 2, 3, 4, 5, 7, 8, 15, 16, 31, 32, 63, 64])


class PWL:
    """Periodic piecewise-linear waveform on [0, 1): breakpoints t_i (Fractions, t_0 = 0) with value just after the
    breakpoint and slope on the following segment."""

    def __init__(self, name: str, breaks: list[Fraction], values: list[float], slopes: list[float]):
        self.name = name
        self.t = breaks
        self.v = values
        self.s = slopes

    def seg(self, i: int) -> tuple[float, float]:
        a = float(self.t[i])
        b = float(self.t[i + 1]) if i + 1 < len(self.t) else 1.0
        return a, b

    def value(self, t: np.ndarray) -> np.ndarray:
        out = np.empty_like(t)
        for i in range(len(self.t)):
            a, b = self.seg(i)
            m = (t >= a) & (t < b)
            out[m] = self.v[i] + self.s[i] * (t[m] - a)
        return out

    def left_limit(self, i: int) -> tuple[float, float]:
        """value and slope just before breakpoint i (periodic)."""
        j = i - 1 if i > 0 else len(self.t) - 1
        a, b = self.seg(j)
        return self.v[j] + self.s[j] * (b - a), self.s[j]

    def jumps(self) -> list[tuple[float, float, float]]:
        out = []
        for i in range(len(self.t)):
            lv, ls = self.left_limit(i)
            out.append((float(self.t[i]), self.v[i] - lv, self.s[i] - ls))
        return out

    def step_ramp_coeffs(self, ks: np.ndarray) -> np.ndarray:
        c = np.zeros(ks.size, dtype=np.complex128)
        for ti, dj, ds in self.jumps():
            w = 2j * np.pi * ks
            c += (dj / w + ds / w ** 2) * np.exp(-2j * np.pi * ks * ti)
        return c

    def quadrature_coeffs(self, ks: np.ndarray, sub: int, nodes: int) -> np.ndarray:
        """c_k = int_0^1 x(t) exp(-j 2 pi k t) dt by composite Gauss-Legendre on every segment."""
        xg, wg = np.polynomial.legendre.leggauss(nodes)
        c = np.zeros(ks.size, dtype=np.complex128)
        for i in range(len(self.t)):
            a, b = self.seg(i)
            edges = np.linspace(a, b, sub + 1)
            for lo, hi in zip(edges[:-1], edges[1:]):
                tt = 0.5 * (hi - lo) * xg + 0.5 * (hi + lo)
                ww = 0.5 * (hi - lo) * wg
                xv = self.v[i] + self.s[i] * (tt - a)
                c += (np.exp(-2j * np.pi * np.outer(ks, tt)) * (xv * ww)) .sum(axis=1)
        return c

    def sample(self, M: int, convention: str) -> np.ndarray:
        """x[m] = x(m/M); a sample exactly on a jump takes the half-jump value (convention 'midpoint') or the value
        after the jump ('one_sided')."""
        x = self.value(np.arange(M) / M)
        if convention == "midpoint":
            for i, tb in enumerate(self.t):
                q = tb * M
                if q.denominator == 1:
                    lv, _ = self.left_limit(i)
                    x[int(q) % M] = 0.5 * (lv + self.v[i])
        return x


def waveforms() -> tuple[list[PWL], dict]:
    F = Fraction
    saw = PWL("saw", [F(0)], [-1.0], [2.0])
    square = PWL("square", [F(0), F(1, 2)], [1.0, -1.0], [0.0, 0.0])
    tri = PWL("triangle", [F(0), F(1, 2)], [1.0, -1.0], [-4.0, 4.0])
    D = F(1, 4)
    pulse = PWL("pulse_D_1_4", [F(0), D / 2, 1 - D / 2], [1.0, 0.0, 1.0], [0.0, 0.0, 0.0])
    D2 = F(1, 10)  # edges at 1/20 and 19/20: not on any dyadic grid
    pulse2 = PWL("pulse_D_1_10", [F(0), D2 / 2, 1 - D2 / 2], [1.0, 0.0, 1.0], [0.0, 0.0, 0.0])
    r = F(17, 10)  # hard sync: slave saw at r times the master rate, reset at t = 0
    br = [F(0)] + [F(i) / r for i in range(1, math.ceil(r)) if F(i) / r < 1]
    sync = PWL("hard_sync_saw_r_17_10", br, [-1.0] * len(br), [2.0 * float(r)] * len(br))
    asym = PWL("asymmetric_triangle_peak_at_3_10", [F(0), F(3, 10)], [-1.0, 1.0], [2.0 / 0.3, -2.0 / 0.7])
    closed = {
        "saw": lambda k: 1j / (np.pi * k),
        "square": lambda k: np.where(k % 2 == 1, -2j / (np.pi * k), 0.0),
        "triangle": lambda k: np.where(k % 2 == 1, 4.0 / (np.pi ** 2 * k ** 2), 0.0),
        "pulse_D_1_4": lambda k: np.sin(np.pi * k * 0.25) / (np.pi * k),
        "pulse_D_1_10": lambda k: np.sin(np.pi * k * 0.1) / (np.pi * k),
    }
    return [saw, square, tri, pulse, pulse2, sync, asym], closed


def check_series(wfs: list[PWL], closed: dict) -> list[dict]:
    rows = []
    ks = np.arange(1, 65)
    for w in wfs:
        q1 = w.quadrature_coeffs(ks, sub=64, nodes=16)
        q2 = w.quadrature_coeffs(ks, sub=128, nodes=16)
        sr = w.step_ramp_coeffs(ks)
        row = {"waveform": w.name, "orders": "1..64",
               "quadrature_convergence_max_abs_diff_sub64_vs_sub128": max_abs(q1 - q2),
               "max_abs_step_ramp_minus_quadrature": max_abs(sr - q2)}
        if w.name in closed:
            cf = closed[w.name](ks.astype(np.float64))
            row["max_abs_closed_form_minus_quadrature"] = max_abs(cf - q2)
            row["max_abs_closed_form_minus_step_ramp"] = max_abs(cf - sr)
        rows.append(row)
        print(f"  {w.name:34s} quad conv {row['quadrature_convergence_max_abs_diff_sub64_vs_sub128']:.1e}, "
              f"step-ramp vs quad {row['max_abs_step_ramp_minus_quadrature']:.1e}"
              + (f", closed vs quad {row['max_abs_closed_form_minus_quadrature']:.1e}" if w.name in closed else ""))
    return rows


def check_sampling(wfs: list[PWL], closed: dict) -> list[dict]:
    rows = []
    Ms = [1 << e for e in range(10, 21, 2)]
    for w in wfs:
        exact = w.step_ramp_coeffs(KS.astype(np.float64))  # verified against quadrature in V-TW-2
        rec = {"waveform": w.name, "orders": KS.tolist(), "grid": []}
        for M in Ms:
            ent = {"M": M}
            for conv in ("midpoint", "one_sided"):
                x = w.sample(M, conv)
                C = direct_dft_bins(x, KS) / M
                ent[f"max_abs_error_vs_series_{conv}"] = max_abs(C - exact)
                if conv == "midpoint":
                    if w.name == "saw":
                        ent["max_abs_dft_minus_folded_closed_form"] = max_abs(C - 1j / M / np.tan(np.pi * KS / M))
                    if w.name == "triangle":
                        fold = np.where(KS % 2 == 1, 4.0 / (M * M * np.sin(np.pi * KS / M) ** 2), 0.0)
                        ent["max_abs_dft_minus_folded_closed_form"] = max_abs(C - fold)
                    Cm = C
                else:
                    # one-sided minus midpoint = half-jump impulse at each on-grid jump: sum (dJ/2)/M e^{-j2pi k m/M}
                    imp = np.zeros(KS.size, dtype=np.complex128)
                    for tb, (_, dj, _) in zip(w.t, w.jumps()):
                        q = tb * M  # exact rational breakpoint times M
                        if dj != 0.0 and q.denominator == 1:
                            imp += (dj / 2) / M * np.exp(-2j * np.pi * ((KS * int(q)) % M) / M)
                    ent["max_abs_onesided_minus_midpoint_minus_half_jump_impulse"] = max_abs(C - Cm - imp)
            rec["grid"].append(ent)
        for conv in ("midpoint", "one_sided"):
            e = [g[f"max_abs_error_vs_series_{conv}"] for g in rec["grid"]]
            rec[f"observed_order_{conv}"] = [math.log(a / b, 4) if b > 0 and a > 0 else None for a, b in zip(e[:-1], e[1:])]
        rows.append(rec)
        print(f"  {w.name:34s} order(midpoint) {[round(v, 2) if v else v for v in rec['observed_order_midpoint']]} "
              f"order(one-sided) {[round(v, 2) if v else v for v in rec['observed_order_one_sided']]}")
    return rows


def coherent_naive_saw() -> dict:
    N = 4096
    out = []
    for P in (93, 1001, 2047):
        n = np.arange(N, dtype=np.int64)
        ph = np.mod(n * P, N)
        x = 2.0 * ph / N - 1.0
        x[ph == 0] = 0.0  # half-jump value on the sample that falls exactly on the jump (only n = 0)
        b = np.arange(1, N // 2 + 1)
        X = direct_dft_bins(x, b)
        Pinv = pow(P, -1, N)
        k0 = np.mod(b * Pinv, N)
        k0s = np.where(k0 > N // 2, k0 - N, k0)  # cot has period pi: a small argument avoids rounding near pi
        pred = 1j / np.tan(np.pi * k0s / N)
        x1 = x.copy()
        x1[ph == 0] = -1.0  # one-sided value: the DFT changes by exactly -1 in every bin
        X1 = direct_dft_bins(x1, b)
        out.append({"N": N, "periods_P": P, "max_abs_dft_minus_closed_form": max_abs(X - pred),
                    "max_abs_dft_bin": max_abs(X),
                    "max_abs_onesided_shift_minus_minus1": max_abs((X1 - X) + 1.0)})
        print(f"  naive saw P={P}: max |DFT - j cot(pi k0/N)| = {out[-1]['max_abs_dft_minus_closed_form']:.2e} "
              f"(max |X| {out[-1]['max_abs_dft_bin']:.1f}); one-sided shift error "
              f"{out[-1]['max_abs_onesided_shift_minus_minus1']:.1e}")
    return {"cases": out}


def gibbs() -> dict:
    si_pi = float(scipy.special.sici(np.pi)[0])
    limit = si_pi / np.pi - 0.5
    rows = []
    for n in (8, 32, 128, 512, 2048):
        kk = 2 * np.arange(1, n + 1) - 1

        def neg_partial(t: float) -> float:
            return -(4.0 / np.pi) * float(np.sum(np.sin(2 * np.pi * kk * t) / kk))

        res = scipy.optimize.minimize_scalar(neg_partial, bounds=(0.5 / (4 * n), 1.5 / (4 * n)), method="bounded",
                                             options={"xatol": 1e-15})
        overshoot = (-res.fun - 1.0) / 2.0  # fraction of the jump (2)
        rows.append({"odd_harmonics": n, "peak_location_t": float(res.x), "predicted_first_peak_t": 1 / (4 * n),
                     "overshoot_fraction_of_jump": overshoot, "minus_limit": overshoot - limit})
    print(f"  Gibbs: limit {limit:.7f}; overshoot at 8/2048 odd harmonics {rows[0]['overshoot_fraction_of_jump']:.7f} / "
          f"{rows[-1]['overshoot_fraction_of_jump']:.7f}")
    return {"limit_si_pi_over_pi_minus_half": limit, "rows": rows}


def main() -> None:
    started = time.perf_counter()
    print("M2.6 research: trivial waveform Fourier series, step-plus-ramp formula, sampling convention")
    wfs, closed = waveforms()
    print("V-TW-1/2 series against quadrature")
    ser = check_series(wfs, closed)
    print("V-TW-3 fine-grid DFT convergence (M = 2^10..2^20)")
    smp = check_sampling(wfs, closed)
    print("V-TW-4 coherent naive saw")
    cns = coherent_naive_saw()
    print("V-TW-5 Gibbs")
    gb = gibbs()
    path = write_json("trivial_waveform_series", {
        "claims": ["V-TW-1", "V-TW-2", "V-TW-3", "V-TW-4", "V-TW-5"],
        "convention": "x(t) = sum_k c_k exp(j 2 pi k t); one-sided peak amplitude 2|c_k|, cosine phase arg c_k",
        "series_vs_quadrature": ser, "sampling_convergence": smp, "coherent_naive_saw": cns, "gibbs": gb,
    }, __file__, started)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
