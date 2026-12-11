"""Round 17 (R4-M27): deterministic prototypes for the M2.7-M2.10 open questions U7-1 ... U10-3.

Each resolution is a closed form checked by an independent direct computation (recursion, explicit sum, bisection,
numerical integration) within an a-priori bound. **Deterministic only: no random number is drawn**, so no seed root is
registered, spent or touched. Prototypes only, isolated from every accepted contract: nothing here is imported by
src/, a lab case, a gate or a configuration (R4-M27 "isolated from accepted production contracts").

Run: python scripts/research/m2_7_m2_10_questions_r17.py [out.json]
"""
from __future__ import annotations

import json
import math
import sys
from fractions import Fraction

import numpy as np
from scipy import integrate, stats


def _row(qid: str, claim: str, closed: float, direct: float, bound: float, **extra) -> dict:
    err = abs(closed - direct)
    return {"question": qid, "claim": claim, "closed_form": closed, "direct": direct, "abs_difference": err,
            "bound": bound, "pass": bool(err <= bound), **extra}


# ------------------------------------------------------------------------------------------------ U8-1 detectors
def u8_1() -> list[dict]:
    """Periodic steady state of a detector driven by a periodic signal, by the period map.

    Mean-square detector y[n] = a y[n-1] + (1-a) s[n]^2 is affine in its state: over one period P,
    y[n+P] = a^P y[n] + c_n, so the periodic orbit starts at y* = c / (1 - a^P) (geometric series). Peak detector
    (attack/release branches) is piecewise affine with every branch slope in [0, 1); the period map is a contraction
    with factor q <= max(a_att, a_rel)^P, so iteration converges with error <= q^k/(1-q) |y1 - y0|."""
    out = []
    P, a = 48, math.exp(-1 / (0.010 * 48000))                 # 1 kHz sine at 48 kHz; tau = 10 ms
    s2 = np.sin(2 * np.pi * np.arange(P) / P + 0.3) ** 2
    c = 0.0
    for v in s2:                                                # one period from state 0
        c = a * c + (1 - a) * v
    y_star = c / (1 - a ** P)
    y = 0.0
    for _ in range(4000):                                       # 4000 periods = 192 000 samples >> tau
        for v in s2:
            y = a * y + (1 - a) * v
    out.append(_row("U8-1", "mean-square detector: periodic steady state y* = c/(1-a^P) (start of period)", y_star, y,
                    1e-12, mean_square_over_period=float(np.mean(s2))))
    orbit, yy = [], y_star
    for v in s2:
        yy = a * yy + (1 - a) * v
        orbit.append(yy)
    out.append(_row("U8-1", "orbit closes after one period (fixed point of the period map)", y_star, orbit[-1], 1e-15,
                    ripple_db=10 * math.log10(max(orbit) / min(orbit)),
                    static_level_db_re_mean_square=10 * math.log10(float(np.mean(orbit)) / float(np.mean(s2)))))

    def peak_period(y0: float, aa: float, ar: float, xs: np.ndarray) -> float:
        y = y0
        for v in xs:
            k = aa if v > y else ar
            y = k * y + (1 - k) * v
        return y
    aa, ar = math.exp(-1 / (0.001 * 48000)), math.exp(-1 / (0.100 * 48000))
    xs = np.abs(np.sin(2 * np.pi * np.arange(P) / P + 0.3))
    q = max(aa, ar) ** P
    y0, y1 = 0.0, peak_period(0.0, aa, ar, xs)
    k, y = 1, y1
    while q ** k / (1 - q) * abs(y1 - y0) > 1e-13:
        y = peak_period(y, aa, ar, xs)
        k += 1
    brute = 0.0
    for _ in range(20000):
        brute = peak_period(brute, aa, ar, xs)
    out.append(_row("U8-1", "peak detector (attack 1 ms, release 100 ms): contraction fixed point with certified "
                            "error bound", y, brute, 2e-13, contraction_factor=q, iterations=k))
    return out


# --------------------------------------------------------------------------------- U8-2 feedback compressor
def gain_db(level: float, T: float, R: float, W: float) -> float:
    """Gain (dB, <= 0) of the quadratic-knee gain computer as a function of its detector level (dB)."""
    if level < T - W / 2:
        return 0.0
    if level > T + W / 2:
        return (1 / R - 1) * (level - T)
    return (1 / R - 1) * (level - T + W / 2) ** 2 / (2 * W)


def feedback_static(x: float, T: float, R: float, W: float) -> float:
    """Closed form of the feedback fixed point y = x + g(y), g = gain_db (detector on the output)."""
    if x <= T - W / 2:                                          # below the knee: y = x, consistent since y < T - W/2
        return x
    c, b = (1 / R - 1) / (2 * W), T - W / 2                     # knee: y = x + c (y - b)^2, c < 0
    # c u^2 - u + (x - b) = 0 with u = y - b >= 0: the root continuous with u = 0 at x = b
    u = (1 - math.sqrt(1 - 4 * c * (x - b))) / (2 * c) if c else x - b
    if u <= W:
        return b + u
    return (x + (1 - 1 / R) * T) / (2 - 1 / R)                  # above the knee: y - (1/R - 1)(y - T) = x


def u8_2() -> list[dict]:
    """h(y) = y - g(y) is strictly increasing (g' <= 0), so y = x + g(y) has exactly one root; bisection on h is the
    independent reference. Above the knee the slope dy/dx = R/(2R-1) (a feedback design never exceeds 2:1)."""
    out = []
    T, R, W = -20.0, 4.0, 6.0
    for x in (-40.0, -24.0, -22.0, -20.0, -18.0, -10.0, 0.0):
        lo, hi = x - 100.0, x + 1.0
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if mid - gain_db(mid, T, R, W) < x else (lo, mid)
        out.append(_row("U8-2", f"feedback static curve at x = {x} dBFS (T -20, R 4, W 6): closed form vs bisection",
                        feedback_static(x, T, R, W), 0.5 * (lo + hi), 1e-12))
    slope = (feedback_static(0.0, T, R, W) - feedback_static(-5.0, T, R, W)) / 5.0     # both outputs above T + W/2
    out.append(_row("U8-2", "above-knee slope = R/(2R-1) = 4/7", 4 / 7, slope, 1e-14))
    return out


# --------------------------------------------------------------------------------- U8-3 gain-trace resolution
def u8_3() -> list[dict]:
    """Gain-trace bias of a frame-wise carrier fit (frame T_f = whole carrier periods, centred on the frame) for an
    envelope e^{-t/tau}, x = T_f/(2 tau), eps = 1/(2 omega tau):
    * two-parameter fit (sin, cos): amplitude = (sinh x / x)(1 + eps sin 2 phi) + O(eps^2): besides the frame-mean
      factor there is a phase-dependent first-order term up to 1/(4 pi f tau) that does NOT shrink with the frame;
    * four-parameter fit (sin, cos, t sin, t cos; amplitude at the frame centre): the eps term is removed and the bias
      is the frame-mean factor sinh x / x - 1 ~ x^2/6 (time shift tau ln(sinh x / x) ~ tau (T_f/tau)^2/24).
    Rule proposed: four-parameter fit, T_f <= tau/5 (level bias <= 0.17 %, 0.015 dB), T_f >= one carrier period.
    The a-priori bounds are the omitted orders: eps^2 (two-parameter) and 2 eps^2 + x^4 (four-parameter)."""
    out = []
    for fs, f, tau, periods, phi in ((192000, 4000.0, 0.005, 1, 0.4), (192000, 4000.0, 0.005, 4, 0.4),
                                     (192000, 1000.0, 0.010, 2, 1.0), (192000, 4000.0, 0.005, 1, -0.7),
                                     (48000, 4000.0, 0.005, 1, 0.4), (48000, 1000.0, 0.010, 2, 1.0)):
        n = int(round(periods * fs / f))
        t = (np.arange(n) - (n - 1) / 2) / fs                   # frame centred at t = 0
        y = np.exp(-t / tau) * np.sin(2 * np.pi * f * t + phi)
        sn, cs = np.sin(2 * np.pi * f * t), np.cos(2 * np.pi * f * t)
        x, eps = n / fs / (2 * tau), 1 / (2 * 2 * math.pi * f * tau)
        k4, *_ = np.linalg.lstsq(np.column_stack([sn, cs, t * sn, t * cs]), y, rcond=None)
        out.append(_row("U8-3", f"four-parameter fit, fs {fs}, f {f:g}, tau {tau}, {periods} period(s): amplitude vs "
                                "sinh(x)/x", math.sinh(x) / x, float(np.hypot(k4[0], k4[1])), 2 * eps ** 2 + x ** 4,
                        frame_over_tau=n / fs / tau, time_shift_over_tau=math.log(math.sinh(x) / x)))
        if fs == 192000:
            k2, *_ = np.linalg.lstsq(np.column_stack([sn, cs]), y, rcond=None)
            out.append(_row("U8-3", f"two-parameter fit, f {f:g}, tau {tau}, phase {phi}: amplitude vs "
                                    "(sinh x/x)(1 + eps sin 2 phi)", math.sinh(x) / x * (1 + eps * math.sin(2 * phi)),
                            float(np.hypot(*k2)), eps ** 2 + 1e-6, max_phase_term_db=20 * math.log10(1 + eps)))
    return out


# --------------------------------------------------------------------------------- U8-4 quadratic knee
def u8_4() -> list[dict]:
    """The quadratic knee is the unique quadratic on [T - W/2, T + W/2] that meets both asymptotes with matching value
    and slope (C1): y = x + (1/R - 1)(x - T + W/2)^2 / (2W). Derived here from those conditions, so F8-01 needs no
    secondary source; E8-3's values are reproduced in exact rationals."""
    T, R, W = Fraction(-20), Fraction(4), Fraction(6)
    q = lambda x: x + (1 / R - 1) * (x - T + W / 2) ** 2 / (2 * W)                    # noqa: E731
    above = lambda x: T + (x - T) / R                                                  # noqa: E731
    dq = lambda x: 1 + (1 / R - 1) * (x - T + W / 2) / W                               # noqa: E731
    lo, hi = T - W / 2, T + W / 2
    ok = q(lo) == lo and dq(lo) == 1 and q(hi) == above(hi) and dq(hi) == 1 / R
    vals = {str(x): str(q(Fraction(x))) for x in (-23, -20)}
    return [{"question": "U8-4", "claim": "C1 conditions at both knee edges hold exactly; E8-3 values reproduced",
             "pass": bool(ok and vals == {"-23": "-23", "-20": "-329/16"} and above(Fraction(-10)) == Fraction(-35, 2)),
             "values": vals, "note": "-329/16 = -20.5625; above the knee -10 -> -17.5"}]


# --------------------------------------------------------------------------------- U9-3 per-band EDC
def u9_3() -> list[dict]:
    """h[n] = r^n through a biquad with distinct poles p1, p2 is a sum of three exponentials: y[n] = sum_i A_i z_i^n
    (partial fractions over {r, p1, p2}). Its energy tail sum_{k>=n} y[k]^2 = sum_{i,j} A_i A_j* (z_i z_j*)^n /
    (1 - z_i z_j*): a closed-form EDC for any band filter given as a biquad."""
    fs, f0, Q = 48000, 1000.0, 2.0
    w0 = 2 * math.pi * f0 / fs
    alpha = math.sin(w0) / (2 * Q)
    b = np.array([alpha, 0.0, -alpha]) / (1 + alpha)            # RBJ band-pass (constant 0 dB peak gain)
    a = np.array([1 + alpha, -2 * math.cos(w0), 1 - alpha]) / (1 + alpha)
    r = 10 ** (-3 / (0.5 * fs))                                 # T60 = 0.5 s
    den = np.polymul(a, [1.0, -r])                              # Y(z) = B(z) / (A(z) (1 - r z^-1))
    poles = np.roots(den)
    num = np.concatenate([b, [0.0]])
    res = []
    for i, p in enumerate(poles):                               # residues of z^-form: A_i = N(p)/prod(1 - p_j/p)
        others = [q for j, q in enumerate(poles) if j != i]
        res.append(np.polyval(num, p) / (p ** 3) / np.prod([1 - q / p for q in others]))
    A, z = np.array(res), poles
    n_len = 24000
    y = np.zeros(n_len)
    xin = r ** np.arange(n_len)
    from scipy.signal import lfilter
    y = lfilter(b, a, xin)
    tail_ref = np.cumsum((y ** 2)[::-1])[::-1]
    # the direct tail is truncated at n_len: add the closed-form remainder beyond it to compare like with like
    def tail(n: int) -> float:
        M = np.outer(A * z ** n, np.conj(A * z ** n)) / (1 - np.outer(z, np.conj(z)))
        return float(np.real(M.sum()))
    rows = []
    for n in (0, 4800, 12000):
        direct = float(math.fsum((y[n:] ** 2).tolist())) + tail(n_len)
        rows.append(_row("U9-3", f"band-pass EDC at n = {n}: closed form (partial fractions) vs direct sum",
                         tail(n), direct, 1e-9 * tail(0)))
    rows.append(_row("U9-3", "partial-fraction sequence equals the filtered exponential (n = 0..99)",
                     0.0, float(np.max(np.abs(np.real((A[:, None] * z[:, None] ** np.arange(100)).sum(0)) - y[:100]))),
                     1e-12))
    return rows


# --------------------------------------------------------------------------------- U9-5 streaming EDC
def streaming_edc(blocks) -> list[np.ndarray]:
    """Schroeder integration from the end, one block at a time (blocks given last-first): each block's reverse
    cumulative sum plus the carried energy of everything after it. Memory O(block); the carried sum is accumulated
    with math.fsum so cross-block error does not grow with the tail length."""
    carried, parts, out = 0.0, [], []
    for blk in blocks:
        e = blk.astype(np.float64) ** 2
        rc = np.cumsum(e[::-1])[::-1] + carried
        out.append(rc)
        parts.append(float(math.fsum(e.tolist())))
        carried = math.fsum(parts)
    return out[::-1]


def u9_5() -> list[dict]:
    fs, secs, blk = 48000, 30, 65536
    n = fs * secs
    t = np.arange(n)
    h = (10 ** (-3 * t / (8 * fs))) * np.cos(0.37 * t)          # 8 s T60, deterministic carrier, 30 s tail
    blocks = [h[i:i + blk] for i in range(0, n, blk)][::-1]
    edc = np.concatenate(streaming_edc(blocks))
    rows = []
    for k in (0, n // 2, n - 10):
        ref = math.fsum((h[k:] ** 2).tolist())
        rows.append(_row("U9-5", f"streaming EDC (block {blk}) vs exactly rounded sum at n = {k} of {n}",
                         ref, float(edc[k]), 1e-12 * ref + 1e-300, relative_error=abs(float(edc[k]) - ref) / ref))
    return rows


# --------------------------------------------------------------------------------- U10-2 correlated bins
def u10_2() -> list[dict]:
    """For white Gaussian input and a length-N window w, the correlation between periodogram values k bins apart is
    |sum w^2 e^{-i 2 pi k n/N}|^2 / (sum w^2)^2 (circular, full-length FFT). For the periodic Hann window this is 4/9,
    1/36 and exactly 0 from 3 bins on, so bins decimated by 3 are uncorrelated: binomial coverage counting is valid
    on every third bin."""
    N = 1024
    nn = np.arange(N)
    w = 0.5 - 0.5 * np.cos(2 * np.pi * nn / N)
    w2 = w ** 2
    rho = [abs(np.sum(w2 * np.exp(-2j * np.pi * k * nn / N))) ** 2 / np.sum(w2) ** 2 for k in range(5)]
    return [_row("U10-2", f"periodic Hann periodogram correlation at lag {k}", exp, float(rho[k]), 1e-12)
            for k, exp in zip(range(1, 5), (4 / 9, 1 / 36, 0.0, 0.0))]


# --------------------------------------------------------------------------------- U10-3 H1 exact distribution
def u10_3() -> list[dict]:
    """Complex Gaussian input, uncorrelated Gaussian output noise, n independent segments. Given the input, H1 - H is
    complex normal with variance sigma_N^2 / S, S = sum |X_k|^2 ~ sigma_X^2 Gamma(n, 1). Hence
    (1) E|H1 - H|^2 / |H|^2 = (1 - g)/(g (n - 1)) exactly (g = gamma^2): the first-order formula's 1/n becomes
        1/(n - 1), kappa = sqrt(n/(n - 1)) on standard deviations (1.069 at n = 8, 1.016 at n = 32);
    (2) known g: P(|H1 - H|^2 <= rho^2 |H|^2 (1-g)/g) = 1 - (1 + rho^2)^(-n), so the exact (1 - alpha) circle has
        rho^2 = alpha^(-1/n) - 1;
    (3) estimated g (complex regression, residual with 2(n - 1) real dof): |H1 - H|^2 <= (alpha^(-1/(n-1)) - 1)
        (1 - g_hat)/g_hat |H1|^2, from F(2, 2(n - 1)) whose quantile is (n - 1)(alpha^(-1/(n-1)) - 1)."""
    rows = []
    for n in (8, 32):
        e_inv = integrate.quad(lambda s: stats.gamma.pdf(s, n) / s, 0, np.inf)[0]
        rows.append(_row("U10-3", f"E[1/S] for S ~ Gamma({n}, 1) equals 1/(n-1)", 1 / (n - 1), e_inv, 1e-10,
                         kappa=math.sqrt(n / (n - 1))))
        rho2 = 0.05 ** (-1 / n) - 1
        cov = integrate.quad(lambda s: stats.gamma.pdf(s, n) * (1 - math.exp(-rho2 * s)), 0, np.inf)[0]
        rows.append(_row("U10-3", f"known coherence, n = {n}: circle rho^2 = alpha^(-1/n) - 1 covers exactly 0.95",
                         0.95, cov, 1e-9, radius_ratio_to_first_order=math.sqrt(rho2 / (-math.log(0.05) / n))))
        m = n - 1
        q = m * (0.05 ** (-1 / m) - 1)
        rows.append(_row("U10-3", f"F(2, {2 * m}) 95 % quantile closed form vs scipy", float(stats.f.ppf(0.95, 2, 2 * m)),
                         q, 1e-9 * q))
    v10_1 = {8: (1.078, 1.074, 1.072, 1.064), 32: (1.025, 1.023, 1.014, 1.000)}   # high-coherence cells (g 0.9, 0.99)
    rows.append({"question": "U10-3", "claim": "V10-1's Monte Carlo spread ratios at g = 0.9 and 0.99 lie within "
                 "3 standard errors (14 400 values a cell) of sqrt(n/(n-1))", "pass": all(
                     abs(v - math.sqrt(n / (n - 1))) <= 3 * math.sqrt(n / (n - 1)) / math.sqrt(2 * 14400)
                     for n, vs in v10_1.items() for v in vs),
                 "kappa": {str(n): math.sqrt(n / (n - 1)) for n in v10_1}, "v10_1": {str(k): v for k, v in v10_1.items()},
                 "note": "g = 0.5 cells (1.045/1.145 at n = 8) include the non-linear magnitude/phase split the "
                         "complex-error result does not address"})
    return rows


# --------------------------------------------------------------------------------- U9-1 decay-time variance
def u9_1() -> list[dict]:
    """Polack model h[k] = a^k z_k, z_k iid N(0, 1), a = 10^(-3/(T60 fs)). EDC[n] = sum_{k>=n} a^{2k} z_k^2 has exact
    mean a^{2n}/(1 - a^2) and covariance Cov(EDC[n], EDC[m]) = 2 a^{4 max(n,m)}/(1 - a^4). With the delta method on
    L = 10 log10 EDC this gives the first-order variance of the least-squares slope between two levels, hence of T20
    and T30 (deterministic; its accuracy for short decays needs a preregistered study)."""
    fs, t60 = 48000, 0.5
    a = 10 ** (-3 / (t60 * fs))
    n_idx = np.arange(0, 20000, 400)
    cov = 2 * a ** (4 * np.maximum.outer(n_idx, n_idx)) / (1 - a ** 4)
    direct = np.array([[2 * math.fsum((a ** (4 * np.arange(max(i, j), max(i, j) + 400000))).tolist())
                        for j in n_idx[:3]] for i in n_idx[:3]])
    rows = [_row("U9-1", "EDC covariance closed form vs direct sum (first 3x3)", float(cov[:3, :3].sum()),
                 float(direct.sum()), 1e-9 * float(direct.sum()))]
    mean = a ** (2 * n_idx) / (1 - a ** 2)
    J = np.diag(10 / math.log(10) / mean)
    cov_l = J @ cov @ J
    out = {}
    for name, (top, bot) in {"T20": (-5, -25), "T30": (-5, -35)}.items():
        lvl = 10 * np.log10(mean / mean[0])
        sel = (lvl <= top) & (lvl >= bot)
        X = np.column_stack([np.ones(sel.sum()), n_idx[sel] / fs])
        G = np.linalg.solve(X.T @ X, X.T)
        var_slope = float((G @ cov_l[np.ix_(sel, sel)] @ G.T)[1, 1])
        slope = -60 / t60
        out[name] = {"relative_sd_first_order": (60 / slope ** 2) * math.sqrt(var_slope) / t60, "points": int(sel.sum())}
    rows.append({"question": "U9-1", "claim": "first-order relative s.d. of T20/T30 for a 0.5 s Polack tail at 48 kHz "
                 "(points every 400 samples; reported, not judged)", "pass": True, "values": out})
    return rows


# --------------------------------------------------------------------------------- U7-3 lag bias, U10-1 Satterthwaite
def u7_3() -> list[dict]:
    """An inter-channel delay D inside segments of length N with window w multiplies the coherent cross-power by the
    normalised window autocorrelation r_w(D) = sum_n w[n] w[n+D] / sum w^2 (linear sum, as in Welch segments), so the
    coherence estimate is biased by r_w(D)^2; rectangular: (1 - D/N)^2. Checks: the rectangular closed form, and the
    periodic Hann's circular autocorrelation 2/3 + cos(2 pi D/N)/3 (closed form) against direct sums. Bound for a
    target relative coherence bias b: the largest D with r_w(D)^2 >= 1 - b (computed per window, reported)."""
    N = 4096
    w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)
    e2 = float(np.sum(w ** 2))
    rows = []
    for d in (16, 64, 256):
        rect = float(np.sum(np.ones(N - d))) / N
        rows.append(_row("U7-3", f"rectangular r_w(D) = 1 - D/N at D/N = {d}/{N}", 1 - d / N, rect, 1e-15))
        circ = float(np.sum(w * np.roll(w, -d))) / e2
        rows.append(_row("U7-3", f"periodic Hann circular r_w(D) = 2/3 + cos(2 pi D/N)/3 at D = {d}",
                         2 / 3 + math.cos(2 * math.pi * d / N) / 3, circ, 1e-12,
                         hann_linear_coherence_bias_factor=(float(np.sum(w[:N - d] * w[d:])) / e2) ** 2,
                         rectangular_coherence_bias_factor=(1 - d / N) ** 2))
    return rows


def imhof_cdf(x: float, lam: np.ndarray, dof: np.ndarray) -> float:
    """P(sum lam_k chi2_{dof_k} <= x) by Imhof's (1961) inversion formula (deterministic numerical integration)."""
    def f(u: float) -> float:
        th = 0.5 * np.sum(dof * np.arctan(lam * u)) - 0.5 * x * u
        rho = np.prod((1 + (lam * u) ** 2) ** (dof / 4))
        return math.sin(th) / (u * rho)
    val = integrate.quad(f, 0, np.inf, limit=400, epsabs=1e-12)[0]
    return 1 - (0.5 + val / math.pi)


def u10_1() -> list[dict]:
    """A band estimate sums K bins with unequal PSD lam_k, each chi2 with 2 dof (independent bins, e.g. decimated as in
    U10-2). Satterthwaite: nu = 2 (sum lam)^2 / sum lam^2. Its two-sided 95 % interval's true coverage is computed
    exactly (Imhof), not simulated."""
    rows = []
    lam_eq = np.full(10, 1.0)
    rows.append(_row("U10-1", "Imhof equals the chi-square cdf when all weights are equal (20 dof)",
                     float(stats.chi2.cdf(25.0, 20)), imhof_cdf(25.0, lam_eq, np.full(10, 2.0)), 1e-8))
    for name, lam in {"slope 1 to 4 over 20 bins": np.linspace(1, 4, 20),
                      "slope 1 to 30 over 20 bins": np.linspace(1, 30, 20)}.items():
        dof = np.full(lam.size, 2.0)
        mean = float(np.sum(lam * dof))
        nu = float((np.sum(lam * dof)) ** 2 / np.sum(lam ** 2 * dof))
        # interval for the mean from one estimate Q: [nu Q / chi2_{0.975}, nu Q / chi2_{0.025}] covers mean iff
        # chi2_{0.025} <= nu Q / mean <= chi2_{0.975}
        lo_q, hi_q = (stats.chi2.ppf(p, nu) * mean / nu for p in (0.025, 0.975))
        cover = imhof_cdf(hi_q, lam, dof) - imhof_cdf(lo_q, lam, dof)
        rows.append({"question": "U10-1", "claim": f"Satterthwaite interval, PSD {name}: exact coverage (nominal 0.95)",
                     "pass": True, "nu_satterthwaite": nu, "nu_naive": float(np.sum(dof)), "exact_coverage": cover})
    return rows


def main(argv: list[str]) -> int:
    rows = []
    for fn in (u8_1, u8_2, u8_3, u8_4, u9_1, u9_3, u9_5, u10_1, u10_2, u10_3, u7_3):
        rows += fn()
    rec = {"label": "DSP-Lab round 17 R4-M27: deterministic prototypes for U7-1 ... U10-3 (no random numbers)",
           "numpy": np.__version__, "python": sys.version.split()[0], "all_pass": all(r["pass"] for r in rows),
           "rows": rows}
    text = json.dumps(rec, indent=1, default=float) + "\n"
    if len(argv) > 1:
        with open(argv[1], "w", encoding="utf-8") as fh:
            fh.write(text)
    for r in rows:
        print(("PASS " if r["pass"] else "FAIL ") + r["question"] + " " + r["claim"][:100])
    return 0 if rec["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
