"""Round 16 CP3 (R3-M27): expected outcomes for the M2.7-M2.10 reference signals that earlier rounds did not compute.

Each value is obtained twice, from its closed form and by an independent direct computation (time-domain recursion,
explicit DFT or direct sum), and the two must agree within the stated a-priori bound. Deterministic only: no random
number is drawn, so no seed root is registered, spent or touched. Results already verified in round 1 (V7-1, V8-1,
V9-1, V10-1) are cited, not recomputed.

Run: python scripts/research/m2_7_m2_10_expected_outcomes_r16.py [out.json]
"""
from __future__ import annotations

import json
import math
import sys
from fractions import Fraction

import numpy as np

FS = 48000


def multisine(n: int, bins: list[int]) -> np.ndarray:
    t = np.arange(n)
    return sum(np.cos(2 * np.pi * k * t / n + 0.3 * k) for k in bins)


def e7() -> list[dict]:
    out = []
    n, bins = 4800, list(range(5, 400, 7))
    x = multisine(n, bins)
    # E7-1 gain mismatch 0.5 dB on identical content: mono-sum change 10 log10((1+g)^2/(1+g^2))
    g = 10 ** (0.5 / 20)
    closed = 10 * math.log10((1 + g) ** 2 / (1 + g * g))
    direct = 10 * math.log10(np.sum((x + g * x) ** 2) / (np.sum(x ** 2) + np.sum((g * x) ** 2)))
    out.append({"id": "E7-1", "fixture": "F7-03", "quantity": "mono_sum_change_db (identical content, R = 0.5 dB louder)",
                "expected": closed, "direct": direct, "bound": 1e-12})
    # E7-2 Haas widener, D = 48 samples at 48 kHz: |H_mono(f)| = |cos(pi f D / fs)|; -3.0103 dB at 250 Hz, notches at
    # (2k+1) fs / (2D) = 500, 1500, ... Hz. Direct: DFT of the mono impulse response (delta + delayed delta)/2.
    d, nfft = 48, 48000
    h = np.zeros(nfft); h[0] += 0.5; h[d] += 0.5
    mag = np.abs(np.fft.rfft(h))
    out.append({"id": "E7-2", "fixture": "F7-10", "quantity": "mono magnitude at 250 Hz (dB)",
                "expected": 20 * math.log10(abs(math.cos(math.pi * 250 * d / FS))), "direct": 20 * math.log10(mag[250]),
                "bound": 1e-9})
    out.append({"id": "E7-3", "fixture": "F7-10", "quantity": "first mono notch (Hz)", "expected": FS / (2 * d),
                "direct": float(np.argmin(mag[:1000])), "bound": 0.0})
    # E7-4 M/S processor, side +6 dB (x2): W_S/M rises by 20 log10 2 on any material with S != 0
    y = multisine(n, [b + 3 for b in bins])
    L, R = x + 0.4 * y, x - 0.4 * y
    M, S = (L + R) / 2, (L - R) / 2
    w0 = 10 * math.log10(np.sum(S ** 2) / np.sum(M ** 2))
    L2, R2 = M + 2 * S, M - 2 * S
    w1 = 10 * math.log10(np.sum(((L2 - R2) / 2) ** 2) / np.sum(((L2 + R2) / 2) ** 2))
    out.append({"id": "E7-4", "fixture": "F7-09", "quantity": "width change (dB)", "expected": 20 * math.log10(2),
                "direct": w1 - w0, "bound": 1e-12})
    return out


def e8() -> list[dict]:
    out = []
    tau = 0.010
    a = math.exp(-1 / (tau * FS))
    # E8-1 one-pole step response, 10-90 % rise in samples: tau fs ln 9 (closed) against the recursion's crossings
    n10, n90, v = None, None, 0.0
    for k in range(20000):
        v = a * v + (1 - a)
        if n10 is None and v >= 0.1:
            n10 = k
        if v >= 0.9:
            n90 = k
            break
    out.append({"id": "E8-1", "fixture": "F8-04", "quantity": "10-90 % rise (samples), tau = 10 ms",
                "expected": tau * FS * math.log(9), "direct": float(n90 - n10), "bound": 1.0})
    # E8-2 dB-domain smoother, step of D = 35 dB, settle within 3 dB: tau fs ln(35/3)
    D, delta, g, k = 35.0, 3.0, 0.0, 0
    while True:
        g = a * g + (1 - a) * D
        if D - g <= delta:
            break
        k += 1
    out.append({"id": "E8-2", "fixture": "F8-01", "quantity": "settling to 3 dB of a 35 dB step (samples)",
                "expected": tau * FS * math.log(D / delta), "direct": float(k), "bound": 1.0})
    # E8-3 quadratic knee (formula as reproduced; primary source not read): T = -20, R = 4, W = 6, exact rationals
    T, Rr, W = Fraction(-20), Fraction(4), Fraction(6)

    def knee(x: Fraction) -> Fraction:
        if 2 * (x - T) < -W:
            return x
        if 2 * abs(x - T) <= W:
            return x + (1 / Rr - 1) * (x - T + W / 2) ** 2 / (2 * W)
        return T + (x - T) / Rr
    for xin, exp in ((-30, -30), (-20, Fraction(-329, 16)), (-10, Fraction(-35, 2)), (-23, -23)):
        out.append({"id": f"E8-3[{xin}]", "fixture": "F8-01", "quantity": f"static output at {xin} dBFS (dB)",
                    "expected": float(exp), "direct": float(knee(Fraction(xin))), "bound": 0.0})
    # E8-4 RMS detector on a sine reads 10 log10(1/2) below the peak
    t = np.arange(FS) / FS
    s = np.sin(2 * np.pi * 1000 * t)
    out.append({"id": "E8-4", "fixture": "F8-04", "quantity": "RMS re peak of a sine (dB)",
                "expected": 10 * math.log10(0.5), "direct": 20 * math.log10(np.sqrt(np.mean(s ** 2))), "bound": 1e-9})
    return out


def e9() -> list[dict]:
    out = []
    # E9-1 feedback comb y[n] = x[n] + g y[n-D], D = 1103, g = 0.7: T60 = -3 D / (fs log10 g); direct: the IR's
    # pole radius |g|^(1/D) gives the 60 dB time -3 / (fs log10 r)
    D, g = 1103, 0.7
    h = np.zeros(D * 40); h[0] = 1.0
    for n in range(D, len(h)):
        h[n] += g * h[n - D]
    r = (h[D * 30] / h[0]) ** (1 / (D * 30))
    out.append({"id": "E9-1", "fixture": "F9-05", "quantity": "comb T60 (s)", "expected": -3 * D / (FS * math.log10(g)),
                "direct": -3 / (FS * math.log10(r)), "bound": 1e-9})
    # E9-2 tempo-synced delay taps, exact rationals: dotted 1/8 at 125 BPM = 0.36 s
    for fs in (44100, 48000, 96000, 192000):
        taps = Fraction(3, 4) * Fraction(60, 125) * fs
        out.append({"id": f"E9-2[{fs}]", "fixture": "F9-09/F9-10", "quantity": "dotted 1/8 at 125 BPM (samples)",
                    "expected": float(taps), "direct": 0.36 * fs, "bound": 1e-9})
    # E9-3 FDN delay gain for uniform T60 = 1 s, m = 1031 samples: 10^(-3 m / (T60 fs)); direct: 60 dB over T60 fs/m
    m = 1031
    gi = 10 ** (-3 * m / FS)
    out.append({"id": "E9-3", "fixture": "F9-06", "quantity": "delay-line gain, m = 1031, T60 = 1 s",
                "expected": gi, "direct": 10 ** (-60 / 20 / (FS / m)), "bound": 1e-15})
    # E9-4 echo-density normaliser: P(|z| > 1) for a Gaussian = erfc(1/sqrt 2); direct: numerical integral
    zz = np.linspace(1, 12, 2_000_001)
    tail = 2 * np.trapezoid(np.exp(-zz ** 2 / 2) / math.sqrt(2 * math.pi), zz)
    out.append({"id": "E9-4", "fixture": "echo density", "quantity": "Gaussian fraction beyond 1 sigma",
                "expected": math.erfc(1 / math.sqrt(2)), "direct": float(tail), "bound": 1e-9})
    return out


def e10() -> list[dict]:
    out = []
    # E10-1 sample-quantised crossing time: uniform +-1/2 sample, u = 1/sqrt 12 samples; direct: grid variance
    q = (np.arange(1_000_000) + 0.5) / 1_000_000 - 0.5
    out.append({"id": "E10-1", "fixture": "resolution component", "quantity": "u of +-1/2 sample (samples)",
                "expected": 1 / math.sqrt(12), "direct": float(np.sqrt(np.mean(q ** 2))), "bound": 1e-9})
    # E10-2 Welch 1967, periodic Hann, 50 % overlap, K = 15 segments: nu_eff = 2 / ratio (closed) against the
    # window autocorrelation computed by direct sum from the window coefficients
    N = 1024
    w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)
    rho1 = float(np.sum(w[:N // 2] * w[N // 2:]) / np.sum(w * w))
    K = 15
    ratio = (1 + 2 * (1 - 1 / K) * rho1 ** 2) / K
    ratio_closed = (1 + 2 * (1 - 1 / K) / 36) / K
    out.append({"id": "E10-2", "fixture": "Welch dof", "quantity": "nu_eff, Hann 50 %, K = 15",
                "expected": 2 / ratio_closed, "direct": 2 / ratio, "bound": 1e-9})
    # E10-3 Currie (1968), known constant sigma, alpha = beta = 0.05: L_C = z sigma, L_D = 2 z sigma
    # closed: the tabulated one-sided 5 % normal quantile; direct: bisection of 0.5 erfc(z / sqrt 2) = 0.05
    lo, hi = 0.0, 5.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if 0.5 * math.erfc(mid / math.sqrt(2)) > 0.05 else (lo, mid)
    out.append({"id": "E10-3", "fixture": "detection limit", "quantity": "L_D / sigma (alpha = beta = 0.05)",
                "expected": 2 * 1.6448536269514722, "direct": 2 * lo, "bound": 1e-12})
    # E10-4 difference of two correlated results: u_diff^2 = u1^2 + u2^2 - 2 r u1 u2; u1 = u2 = 0.1 dB, r = 0.5
    u_diff = math.sqrt(0.01 + 0.01 - 2 * 0.5 * 0.1 * 0.1)
    out.append({"id": "E10-4", "fixture": "heritage regression", "quantity": "u_diff (dB), r = 0.5",
                "expected": 0.1, "direct": u_diff, "bound": 1e-15})
    return out


def main(argv: list[str]) -> int:
    rows = e7() + e8() + e9() + e10()
    for r in rows:
        r["pass"] = abs(r["expected"] - r["direct"]) <= r["bound"] + 1e-15 * max(1.0, abs(r["expected"]))
    res = {"study": "M2.7-M2.10 expected outcomes (R3-M27); deterministic; no random draws",
           "numpy": np.__version__, "python": sys.version.split()[0], "all_pass": all(r["pass"] for r in rows),
           "rows": rows}
    if len(argv) > 1:
        with open(argv[1], "w", encoding="utf-8") as f:
            f.write(json.dumps(res, indent=1) + "\n")
    for r in rows:
        print(("PASS " if r["pass"] else "FAIL ") + f'{r["id"]:12s} {r["expected"]:.10g} vs {r["direct"]:.10g}')
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
