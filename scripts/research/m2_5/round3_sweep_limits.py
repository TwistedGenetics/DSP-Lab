#!/usr/bin/env python3
"""M2.5 round 3: limitations of exponential-sweep deconvolution (checkpoint 17 section 5), with derivations verified.

These are rules for LABORATORY STIMULI only (stimulus design, band plan, evaluation), never requirements on a device.
Notation as round 2 (``round2_sweep_k2.py``) and round 3 C2 (``round3_c2.py``): x = sin phi(t), phi = 2 pi f1 L
(e^{t/L} - 1), ns samples, T_e = ns/fs, f_T = f1 e^{T_e/L}, |X_s(f)| = sqrt(L/f)/2, analysis band [lo, hi] with
raised-cosine tapers of a fraction tau of the band (integral of w = (hi - lo)(1 - tau)), tau_k = -L ln k.

S1  H-END leakage of order j into the analysis point of order k < j (first order). Stationary phase gives
        P(k, j) = w(f*) |E(f*)| / |X_s(f*)| sqrt(f*/L) / int(w),   f* = f_T k/j,
    with E the end-truncation term (phase phi_T). Bounding |E| over phi_T by (1/(4 pi)) 2 f_T/(f_T^2 - f^2) gives
        B(k, j) = w(f_T k/j) . j k / (pi L (j^2 - k^2) int(w))        (f_T enters only through w(f_T k/j)),
    and for a polynomial output the relative error of order k is at most sum_{j>k} B(k, j) |b_j|/|b_k| plus the
    non-H-END floor.
S2  Stimulus end fade (raised cosine from instantaneous frequency f_a to the end; duration D = L ln(f_T/f_a)). The
    second derivative of the envelope jumps by (pi/D)^2/2 at both ends, so the end term becomes
        |E_b(f)| <= (1/4)(pi/D)^2 [ (2 pi (f_b - f))^-3 + (2 pi (f_b + f))^-3 ],  b in {fade start f_a, end f_T},
    each read at f* = f_b k/j with the S1 stationary-phase factor; P_fade(k, j) is the sum of the two.
S3  Onset (sweep start f1; lower band edge lo). Order k starts at f_on = k f1. If f_on > lo, the band weight below the
    onset is missing: self-error ~ W(f_on)/int(w), W(f) = int_lo^f w. If f_on <= lo, a residual onset echo remains at
    the band edge (C2 hypothesis H1).
S4  Record length: B is proportional to 1/L. FFT length: circular wrap of the deconvolution unless nfft >= 2 ns.
S5  Alignment: (a) tau_k is not on the sample grid; the response at tau_k + delta is u g(delta),
    g(delta) = sum w e^{j 2 pi f delta}/sum w, with arg g ~ 2 pi m1 delta and 1 - |g| ~ 2 pi^2 s^2 delta^2 (m1, s^2 the
    w-weighted mean and variance of f); (b) a peak search moves the evaluation point (descriptive); (c) f1 L not an
    integer: order k carries the phase -2 pi f1 L (k - 1) (round 1, V4; re-checked at exact tau_k with the fade).
S6  DC: a constant output a0 over the record is a rectangle; its echo at tau_k is second order (C2 hypothesis H2 for
    a step): ON(rect) x END(X) plus END(rect) x ON(X), both stationary at f** = sqrt(k f1 f_T), with levels L1 and L2
    (stationary phase, phi'' = 4 pi L/f); |L1 - L2| <= |echo| <= L1 + L2. The even-order DC shift b0 of a polynomial
    output does not produce it (its step cancels against the even-order cosine components, y(0) = g(0)).

Verification criteria, fixed in this docstring before the first run of this script (factors are generous, not fitted;
V6b was formulated after the round-3 C2 run had printed DC-rectangle values for the faded stimulus, so it is a
consistency check, not a blind prediction):
  V1a  every flat-band (w(f*) = 1) S1 point: measured <= B(k, j).
  V1b  every flat-band S1 point: measured/P(k, j) within [1/1.5, 1.5].
  V1c  polynomial outputs (cubic and quartic) at exact tau_k: relative error <= sum_{j>k} B(k,j)|b_j|/|b_k| + 2e-6.
  V2a  every fade start: measured max upper-triangle leakage <= 1.5 max P_fade + 2e-8 (floor allowance from the C2
       residual 9.7e-9).
  V2b  fade starts with max P_fade >= 1e-7: measured/predicted within [1/3, 1.5].
  V3a  onset inside the band with prediction >= 1e-5: measured/(W(f_on)/int w) within [1/1.5, 1.5].
  V3b  onset at or below the lower band edge: measured self-error <= 1e-6.
  V4a  measured (k=2, j=3) leakage x L varies by < 15 % over f1 L in {9, 17, 34}.
  V4b  polynomial gain errors at exact tau_k agree within 1e-9 for nfft multipliers 2, 4 and 8.
  V5a  |h(tau_k + delta) - u g(delta)| <= 1e-6 at the nearest-sample delta (k = 2, 3).
  V5b  moment approximations: |arg g - 2 pi m1 delta| <= 0.01 |2 pi m1 delta| and
       |(1 - |g|) - 2 pi^2 s^2 delta^2| <= 0.1 . 2 pi^2 s^2 delta^2.
  V5c  f1 L = 17.37 (fade on): |h(tau_k) - e^{-j 2 pi f1 L (k-1)}| <= 1e-6, k = 2, 3 (sine-type unit components).
  V6a  DC rectangle, abrupt stimulus, k = 1..4: |L1 - L2|/1.5 <= measured <= 1.5 (L1 + L2).
  V6b  DC rectangle with the stimulus end fade, k = 1..3: measured/L2 within [1/1.5, 1.5].

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round3_sweep_limits.py
"""
from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402  (pins thread counts before NumPy)
import round2_sweep_k2 as R2  # noqa: E402  (the V4 peak-search procedure, used read-only in S5b)

import numpy as np  # noqa: E402

from dsp_lab.reference import nonlinear as NL  # noqa: E402

FS = 48000.0
F1 = 40.0


def phase(t, f1, L):
    return 2.0 * math.pi * f1 * L * np.expm1(t / L)


class Sweep:
    """Deconvolution as round 2 (same band weight, regularisation and response), with the sweep, band, fade start,
    sample rate and FFT length as parameters. The stimulus fade (if any) is applied to the stimulus; components are
    env^j . sin(j phi) or cos(j phi), as a polynomial device would produce them."""

    def __init__(self, f1=F1, f2=4000.0, f1L=17.0, band=None, taper=0.15, fade_from_hz=None, fs=FS, nfft_mult=4,
                 beta_factor=1e-12):
        self.f1, self.f2, self.fs, self.taper = f1, f2, fs, taper
        self.L = f1L / f1
        L = self.L
        self.T = L * math.log(f2 / f1)
        self.ns = int(math.floor(self.T * fs))
        self.t = np.arange(self.ns) / fs
        self.phi = phase(self.t, f1, L)
        env = np.ones(self.ns)
        self.fade_from_hz = fade_from_hz
        if fade_from_hz is not None:
            t_a = L * math.log(fade_from_hz / f1)
            z = np.clip((self.t - t_a) / (self.T - t_a), 0.0, 1.0)
            env = 0.5 + 0.5 * np.cos(math.pi * z)
        self.env = env
        self.x = env * np.sin(self.phi)
        self.nfft = 1 << int(math.ceil(math.log2(nfft_mult * self.ns)))
        self.X = np.fft.rfft(self.x, self.nfft)
        self.f = np.arange(self.X.size) * fs / self.nfft
        lo, hi = band if band is not None else (4.0 * f1, 0.8 * f2)
        self.band = (lo, hi)
        w = np.zeros_like(self.f)
        inb = (self.f >= lo) & (self.f <= hi)
        z = (self.f[inb] - lo) / (hi - lo)
        w[inb] = np.where(z < taper, 0.5 - 0.5 * np.cos(math.pi * z / taper),
                          np.where(z > 1 - taper, 0.5 - 0.5 * np.cos(math.pi * (1 - z) / taper), 1.0))
        self.w = w
        self.beta = beta_factor * np.max(np.abs(self.X)) ** 2
        self.idx = np.nonzero(w)[0]
        self.p0 = 2.0 * np.sum(w) / self.nfft
        self.int_w = float(np.sum(w)) * fs / self.nfft
        self.T_e = self.ns / fs
        self.f_T = f1 * math.exp(self.T_e / L)
        self.phi_T = 2.0 * math.pi * f1 * L * math.expm1(self.T_e / L)

    # ----------------------------------------------------------------------------------------- deconvolution
    def response(self, y, tau):
        Y = np.fft.rfft(y, self.nfft)
        Hb = (self.w * Y * np.conj(self.X) / (np.abs(self.X) ** 2 + self.beta))[self.idx]
        fb = self.f[self.idx]
        tau = np.atleast_1d(np.asarray(tau, dtype=np.float64))
        out = np.empty(tau.size, dtype=np.complex128)
        for s0 in range(0, tau.size, 64):
            out[s0:s0 + 64] = (2.0 / self.nfft) * (np.exp(2j * math.pi * np.outer(tau[s0:s0 + 64], fb)) @ Hb)
        return out / self.p0

    def tau(self, k):
        return -self.L * math.log(k)

    def unit(self, kind, j):
        theta = 2.0 * math.pi * self.f1 * self.L * (j - 1)
        return complex(math.cos(-theta), math.sin(-theta)) * (1.0 if kind == "sin" else 1j)

    def component(self, kind, j):
        fn = np.sin if kind == "sin" else np.cos
        return self.env ** j * fn(j * self.phi)

    # ------------------------------------------------------------------------------------------------ models
    def wf(self, f):
        return float(np.interp(f, self.f, self.w))

    def xs(self, f):
        return 0.5 * math.sqrt(self.L / f)

    def e_end(self, f):
        return abs(complex(math.cos(self.phi_T), math.sin(self.phi_T)) / (self.f_T - f)
                   + complex(math.cos(self.phi_T), -math.sin(self.phi_T)) / (self.f_T + f)) / (4.0 * math.pi)

    def p_hend(self, k, j):
        fs_ = self.f_T * k / j
        return self.wf(fs_) * self.e_end(fs_) / self.xs(fs_) * math.sqrt(fs_ / self.L) / self.int_w

    def p_hend_midpoint(self, k, j):
        """POST HOC (added after V1b failed in run 1; not a decision quantity): P(k, j) with the end phase and
        frequency taken at (ns - 1/2)/fs, the continuous end time to which the sampled sum corresponds under the
        midpoint rule, instead of the round-2 convention ns/fs."""
        t_end = (self.ns - 0.5) / self.fs
        f_T = self.f1 * math.exp(t_end / self.L)
        phi_T = 2.0 * math.pi * self.f1 * self.L * math.expm1(t_end / self.L)
        fs_ = f_T * k / j
        e = abs(complex(math.cos(phi_T), math.sin(phi_T)) / (f_T - fs_)
                + complex(math.cos(phi_T), -math.sin(phi_T)) / (f_T + fs_)) / (4.0 * math.pi)
        return self.wf(fs_) * e / self.xs(fs_) * math.sqrt(fs_ / self.L) / self.int_w

    def b_hend(self, k, j):
        return self.wf(self.f_T * k / j) * j * k / (math.pi * self.L * (j * j - k * k) * self.int_w)

    def p_fade(self, k, j):
        """S2: sum over the fade start and the end of the stationary-phase echo level of the env'' jump terms."""
        D = self.L * math.log(self.f_T / self.fade_from_hz)
        jump = 0.5 * (math.pi / D) ** 2
        total = 0.0
        for fb in (self.fade_from_hz, self.f_T):
            fs_ = fb * k / j
            e = 0.5 * jump * ((2 * math.pi * (fb - fs_)) ** -3 + (2 * math.pi * (fb + fs_)) ** -3)
            total += self.wf(fs_) * e / self.xs(fs_) * math.sqrt(fs_ / self.L) / self.int_w
        return total

    def second_order(self, k, t_on_fn):
        """Stationary-phase level of a second-order echo (t_on_fn(f) x E or a step x T_on,X) at tau_k, f** as C2."""
        fss = self.f1 * math.exp((self.T_e - self.tau(k)) / (2.0 * self.L))
        return fss, self.wf(fss) * t_on_fn(fss) / self.xs(fss) ** 2 * math.sqrt(fss / (2.0 * self.L)) / self.int_w

    def band_weight_below(self, f):
        sel = self.f < f
        return float(np.sum(self.w[sel])) * self.fs / self.nfft

    def moments(self):
        fb, wb = self.f[self.idx], self.w[self.idx]
        m1 = float(np.sum(wb * fb) / np.sum(wb))
        var = float(np.sum(wb * (fb - m1) ** 2) / np.sum(wb))
        return m1, var

    # ----------------------------------------------------------------------------------- polynomial outputs
    def poly_errors(self, coeffs, kmax):
        """Relative gain error at exact tau_k (no peak search) of y = sum a_n x^n (V4 operation order)."""
        x = self.x
        y = np.zeros_like(x)
        for n, a in enumerate(coeffs):
            if n == 0:
                y = y + a
            elif n == 1:
                y = y + (x if a == 1.0 else a * x)
            elif n == 2:
                y = y + a * x * x
            else:
                y = y + a * x ** n
        b = NL.chebyshev_cosine_coefficients([Fraction(a) for a in coeffs], 1)
        taus = [self.tau(k) for k in range(1, kmax + 1)]
        h = self.response(y, taus)
        out = {}
        for k in range(1, kmax + 1):
            gain = float(b[k]) * complex(math.cos(-(k - 1) * math.pi / 2), math.sin(-(k - 1) * math.pi / 2))
            theta = 2.0 * math.pi * self.f1 * self.L * (k - 1)
            expected = gain * complex(math.cos(-theta), math.sin(-theta))
            out[k] = {"relative_error": abs(h[k - 1] - expected) / abs(expected) if expected != 0 else None,
                      "b_k": float(b[k])}
        return out, [float(v) for v in b]


def s1_hend():
    configs = {"f1L17_f2_4k": dict(), "f1L17_f2_5k": dict(f2=5000.0, band=(160.0, 3200.0)),
               "f1L17_f2_6k": dict(f2=6000.0, band=(160.0, 3200.0)), "f1L9_f2_4k": dict(f1L=9.0),
               "f1L34_f2_4k": dict(f1L=34.0), "f1L17_f2_4k_hi2400": dict(band=(160.0, 2400.0))}
    rows, sweeps = [], {}
    for name, kw in configs.items():
        S = Sweep(**kw)
        sweeps[name] = S
        for j in range(2, 6):
            ks = list(range(1, min(j, 5)))
            h = S.response(S.component("sin", j), [S.tau(k) for k in ks])
            for k, v in zip(ks, h):
                fs_ = S.f_T * k / j
                rows.append({"config": name, "k": k, "j": j, "f_star_hz": fs_, "weight": S.wf(fs_),
                             "measured": abs(v), "P": S.p_hend(k, j), "B": S.b_hend(k, j),
                             "P_midpoint_post_hoc": S.p_hend_midpoint(k, j)})
    flat = [r for r in rows if r["weight"] == 1.0]
    v1a = all(r["measured"] <= r["B"] for r in flat)
    v1b = all(1 / 1.5 <= r["measured"] / r["P"] <= 1.5 for r in flat)
    # V1c: polynomial outputs at exact tau_k
    S = sweeps["f1L17_f2_4k"]
    poly = {}
    v1c = True
    for pname, coeffs in (("cubic (V4)", [0.0, 1.0, 0.1, -0.2]), ("quartic", [0.0, 1.0, 0.1, -0.2, 0.2])):
        errs, b = S.poly_errors(coeffs, len(coeffs) - 1)
        top = len(coeffs) - 1
        prow = {}
        for k in range(1, top):
            bound = sum(S.b_hend(k, j) * abs(b[j]) / abs(b[k]) for j in range(k + 1, top + 1)) + 2e-6
            ok = errs[k]["relative_error"] <= bound
            v1c = v1c and ok
            prow[k] = {"relative_error_exact_tau": errs[k]["relative_error"], "bound": bound, "holds": ok}
        poly[pname] = prow
    return {"rows": rows, "flat_band_ratio_measured_over_B": [min(r["measured"] / r["B"] for r in flat),
                                                              max(r["measured"] / r["B"] for r in flat)],
            "flat_band_ratio_measured_over_P": [min(r["measured"] / r["P"] for r in flat),
                                                max(r["measured"] / r["P"] for r in flat)],
            "flat_band_points": len(flat), "polynomial_bound": poly,
            "post_hoc_flat_band_ratio_measured_over_P_midpoint": {
                name: [min(r["measured"] / r["P_midpoint_post_hoc"] for r in flat if r["config"] == name),
                       max(r["measured"] / r["P_midpoint_post_hoc"] for r in flat if r["config"] == name)]
                for name in configs},
            "flat_band_ratio_measured_over_P_by_config": {
                name: [min(r["measured"] / r["P"] for r in flat if r["config"] == name),
                       max(r["measured"] / r["P"] for r in flat if r["config"] == name)] for name in configs},
            "V1a": v1a, "V1b": v1b, "V1c": v1c}, sweeps


def s2_fade():
    out, v2a, v2b = [], True, True
    for fa in (3250.0, 3300.0, 3400.0, 3600.0, 3800.0, 3950.0):
        S = Sweep(fade_from_hz=fa)
        meas, pred = 0.0, 0.0
        for j in range(2, 5):
            ks = list(range(1, j))
            h = S.response(S.component("sin", j), [S.tau(k) for k in ks])
            for k, v in zip(ks, h):
                meas = max(meas, abs(v))
                pred = max(pred, S.p_fade(k, j))
        D = S.L * math.log(S.f_T / fa)
        ok_a = meas <= 1.5 * pred + 2e-8
        ok_b = (1 / 3 <= meas / pred <= 1.5) if pred >= 1e-7 else None
        v2a = v2a and ok_a
        if ok_b is not None:
            v2b = v2b and ok_b
        out.append({"fade_from_hz": fa, "fade_duration_s": D, "measured_max_upper": meas,
                    "predicted_max_upper": pred, "V2a_holds": ok_a, "V2b_holds": ok_b})
    abrupt = Sweep()
    meas = max(abs(v) for j in range(2, 5)
               for v in abrupt.response(abrupt.component("sin", j), [abrupt.tau(k) for k in range(1, j)]))
    return {"rows": out, "abrupt_max_upper": meas, "V2a": v2a, "V2b": v2b}


def s3_onset():
    rows, v3a, v3b = [], True, True
    cases = [(lo, 4) for lo in (100.0, 120.0, 140.0, 150.0, 155.0, 160.0, 170.0, 180.0, 200.0, 240.0)] + [(160.0, 5)]
    for lo, k in cases:
        S = Sweep(band=(lo, 3200.0), fade_from_hz=3400.0)
        f_on = k * S.f1
        h = S.response(S.component("sin", k), [S.tau(k)])[0]
        meas = abs(h - S.unit("sin", k))
        pred = S.band_weight_below(f_on) / S.int_w
        if f_on > lo and pred >= 1e-5:
            ok = 1 / 1.5 <= meas / pred <= 1.5
            v3a = v3a and ok
        elif f_on <= lo:
            ok = meas <= 1e-6
            v3b = v3b and ok
        else:
            ok = None
        rows.append({"band_low_hz": lo, "order": k, "onset_hz": f_on, "onset_minus_low_hz": f_on - lo,
                     "fresnel_width_hz": math.sqrt(f_on / S.L), "measured_self_error": meas,
                     "predicted_missing_band_fraction": pred, "check_holds": ok})
    return {"rows": rows, "V3a": v3a, "V3b": v3b}


def s4_length(sweeps):
    vals = {}
    for name in ("f1L9_f2_4k", "f1L17_f2_4k", "f1L34_f2_4k"):
        S = sweeps[name]
        m = abs(S.response(S.component("sin", 3), [S.tau(2)])[0])
        vals[name] = {"L_s": S.L, "measured_k2_j3": m, "measured_times_L": m * S.L, "B_k2_j3": S.b_hend(2, 3)}
    prods = [v["measured_times_L"] for v in vals.values()]
    v4a = max(prods) / min(prods) < 1.15
    nf = {}
    for mult in (1, 2, 4, 8):
        S = Sweep(nfft_mult=mult)
        errs, _ = S.poly_errors([0.0, 1.0, 0.1, -0.2], 3)
        nf[mult] = {"nfft": S.nfft, "two_ns": 2 * S.ns,
                    "relative_errors": {k: v["relative_error"] for k, v in errs.items()}}
    v4b = all(abs(nf[m]["relative_errors"][k] - nf[4]["relative_errors"][k]) <= 1e-9 for m in (2, 8) for k in (1, 2, 3))
    return {"L_scaling": vals, "nfft": nf, "V4a": v4a, "V4b": v4b}


def s5_alignment():
    S = Sweep(fade_from_hz=3400.0)
    m1, var = S.moments()
    fb, wb = S.f[S.idx], S.w[S.idx]
    rows, v5a, v5b = [], True, True
    for k in (2, 3):
        tau = S.tau(k)
        delta = round(tau * S.fs) / S.fs - tau
        h = S.response(S.component("sin", k), [tau + delta])[0]
        g = complex(np.sum(wb * np.exp(2j * math.pi * fb * delta)) / np.sum(wb))
        u = S.unit("sin", k)
        dev = abs(h - u * g)
        ph_lin = 2 * math.pi * m1 * delta
        mag_quad = 2 * math.pi ** 2 * var * delta ** 2
        ok_a = dev <= 1e-6
        ok_b = (abs(math.atan2(g.imag, g.real) - ph_lin) <= 0.01 * abs(ph_lin)
                and abs((1 - abs(g)) - mag_quad) <= 0.1 * mag_quad)
        v5a, v5b = v5a and ok_a, v5b and ok_b
        rows.append({"k": k, "delta_samples": delta * S.fs, "phase_error_rad_nearest_sample": C.wrap_pi(
            math.atan2(h.imag, h.real) - math.atan2(u.imag, u.real)), "magnitude_loss": 1 - abs(h),
            "dev_from_pulse_model": dev, "predicted_phase_2pi_m1_delta": ph_lin, "predicted_loss": mag_quad})
    # (b) peak search versus exact tau_k (V4 cubic, round-2 procedure for the peak search)
    D2 = R2.Deconvolver()
    peak = {r["k"]: r["gain_relative_error"] for r in D2.measure([0.0, 1.0, 0.1, -0.2], 3)}
    exact, _ = Sweep().poly_errors([0.0, 1.0, 0.1, -0.2], 3)
    # (c) non-synchronised sweep: phase offset of order k
    N = Sweep(f1L=17.37, fade_from_hz=3400.0)
    sync = {}
    v5c = True
    for k in (2, 3):
        h = N.response(N.component("sin", k), [N.tau(k)])[0]
        dev = abs(h - N.unit("sin", k))
        sync[k] = {"predicted_phase_rad": C.wrap_pi(-2 * math.pi * N.f1 * N.L * (k - 1)),
                   "measured_phase_rad": math.atan2(h.imag, h.real), "deviation": dev}
        v5c = v5c and dev <= 1e-6
    return {"pulse_moments": {"m1_hz": m1, "std_hz": math.sqrt(var)}, "nearest_sample": rows,
            "peak_search_vs_exact_tau_relative_error": {k: {"peak_search": peak[k],
                                                            "exact_tau": exact[k]["relative_error"]} for k in peak},
            "not_synchronised_f1L_17_37": sync, "V5a": v5a, "V5b": v5b, "V5c": v5c}


def s6_dc():
    rows, v6a, v6b = [], True, True
    A = Sweep()
    Fd = Sweep(fade_from_hz=3400.0)

    def t_on_x(S):
        return lambda f: (1 / (4 * math.pi)) * 2 * S.f1 / (f * f - S.f1 ** 2)

    for k in range(1, 5):
        meas = abs(A.response(np.ones(A.ns), [A.tau(k)])[0])
        fss, l1 = A.second_order(k, lambda f: (1 / (2 * math.pi * f)) * A.e_end(f))
        _, l2 = A.second_order(k, lambda f, g=t_on_x(A): (1 / (2 * math.pi * f)) * g(f))
        ok_a = abs(l1 - l2) / 1.5 <= meas <= 1.5 * (l1 + l2)
        v6a = v6a and ok_a
        meas_f = abs(Fd.response(np.ones(Fd.ns), [Fd.tau(k)])[0])
        _, l2f = Fd.second_order(k, lambda f, g=t_on_x(Fd): (1 / (2 * math.pi * f)) * g(f))
        ok_b = (1 / 1.5 <= meas_f / l2f <= 1.5) if k <= 3 else None
        if ok_b is not None:
            v6b = v6b and ok_b
        rows.append({"k": k, "f_double_star_hz": fss, "measured_abrupt": meas, "L1_on_rect_x_end_X": l1,
                     "L2_end_rect_x_on_X": l2, "V6a_holds": ok_a, "measured_with_end_fade": meas_f,
                     "L2_with_end_fade": l2f, "V6b_holds": ok_b})
    # even-order DC shift of a polynomial (descriptive): x^2 = 1/2 - cos(2 phi)/2 against its isolated cosine part.
    # Run 1 computed this with the end fade only, where neither has an ON x END echo, so it did not discriminate;
    # from run 2 the abrupt stimulus is used as well.
    even = {}
    for label, S in (("abrupt", A), ("end_fade", Fd)):
        exp2 = -0.5 * S.unit("cos", 2)
        h_poly = S.response(S.x * S.x, [S.tau(2)])[0]
        iso = abs(S.response(-0.5 * S.component("cos", 2), [S.tau(2)])[0] - exp2)
        even[label] = {"x_squared_error_at_tau2": abs(h_poly - exp2), "isolated_cos_part_error_at_tau2": iso}
    return {"rows": rows, "V6a": v6a, "V6b": v6b, "even_order_dc_shift_descriptive": even}


def main() -> None:
    s1, sweeps = s1_hend()
    s2 = s2_fade()
    s3 = s3_onset()
    s4 = s4_length(sweeps)
    s5 = s5_alignment()
    s6 = s6_dc()
    checks = {k: v for part in (s1, s2, s3, s4, s5, s6) for k, v in part.items() if k[:2] in ("V1", "V2", "V3", "V4",
                                                                                               "V5", "V6")}
    payload = {"claim": "limitations of exponential-sweep deconvolution for laboratory stimuli (derived, verified)",
               "scope": "laboratory stimulus design and evaluation only; never a requirement on a device",
               "S1_hend_leakage": s1, "S2_fade": s2, "S3_onset_lower_edge": s3, "S4_record_length": s4,
               "S5_alignment": s5, "S6_dc": s6, "checks": checks, "all_checks_pass": all(checks.values()),
               "run_history": [
                   "run 1: V1b FAILED (flat-band measured/P down to 0.616, all failing points at f2 = 6 kHz); V1a and "
                   "every other check passed. The criterion was not changed and stays failed",
                   "run 1 -> run 2 changes (no V-criterion, threshold or configuration changed): a labelled post-hoc "
                   "diagnostic of V1b (P with the end phase at (ns - 1/2)/fs) and per-configuration ratio ranges were "
                   "added; the descriptive even-order DC check, which in run 1 used only the faded stimulus and so "
                   "could not discriminate, now also uses the abrupt stimulus",
                   "run 2: the outcome recorded in this file; every V-check value equals run 1"]}
    path = C.write_result("round3_sweep_limits", payload)
    print("Round 3: sweep deconvolution limitations")
    print(f"  S1 flat-band measured/B {s1['flat_band_ratio_measured_over_B']}, measured/P "
          f"{s1['flat_band_ratio_measured_over_P']} ({s1['flat_band_points']} points)")
    for p, rows in s1["polynomial_bound"].items():
        print(f"     {p}: " + "; ".join(f"k={k} {v['relative_error_exact_tau']:.2e} <= {v['bound']:.2e}"
                                         for k, v in rows.items()))
    for r in s2["rows"]:
        print(f"  S2 fade from {r['fade_from_hz']:.0f} Hz (D {r['fade_duration_s'] * 1e3:.1f} ms): measured "
              f"{r['measured_max_upper']:.2e}, predicted {r['predicted_max_upper']:.2e}")
    print(f"     abrupt: {s2['abrupt_max_upper']:.2e}")
    for r in s3["rows"]:
        print(f"  S3 lo {r['band_low_hz']:5.0f} order {r['order']} onset {r['onset_hz']:.0f}: measured "
              f"{r['measured_self_error']:.2e}, missing-band prediction {r['predicted_missing_band_fraction']:.2e}")
    for n, v in s4["L_scaling"].items():
        print(f"  S4 {n}: (2,3) {v['measured_k2_j3']:.3e}, x L {v['measured_times_L']:.3e}, B {v['B_k2_j3']:.3e}")
    for m, v in s4["nfft"].items():
        print(f"     nfft x{m} ({v['nfft']}, 2 ns = {v['two_ns']}): {v['relative_errors']}")
    print(f"  S5 {s5['pulse_moments']}; nearest sample: {s5['nearest_sample']}")
    print(f"     peak search vs exact tau: {s5['peak_search_vs_exact_tau_relative_error']}")
    print(f"     not synchronised: {s5['not_synchronised_f1L_17_37']}")
    for r in s6["rows"]:
        print(f"  S6 k={r['k']} f** {r['f_double_star_hz']:.0f}: measured {r['measured_abrupt']:.2e} "
              f"(L1 {r['L1_on_rect_x_end_X']:.2e}, L2 {r['L2_end_rect_x_on_X']:.2e}); faded "
              f"{r['measured_with_end_fade']:.2e} vs L2 {r['L2_with_end_fade']:.2e}")
    print(f"     even-order DC shift (descriptive): {s6['even_order_dc_shift_descriptive']}")
    print(f"  S1 post hoc, measured/P by config: {s1['flat_band_ratio_measured_over_P_by_config']}")
    print(f"     midpoint end convention: {s1['post_hoc_flat_band_ratio_measured_over_P_midpoint']}")
    for k, v in checks.items():
        print(f"  [{'PASS' if v else 'FAIL'}] {k}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
