#!/usr/bin/env python3
"""M2.5 round 2, open item 8 (plan N18.8): why is the k = 2 response of the synchronised exponential sweep (V4) two to
three orders of magnitude less accurate than k = 1 and k = 3?

Round 1 (V4, ``exp_sweep_harmonic_delay.py``) measured, for y = x + a2 x^2 + a3 x^3 (a2 = 0.1, a3 = -0.2), f1 = 40 Hz,
f2 = 4 kHz, f1 L = 17, analysis band 160 Hz - 3.2 kHz: relative gain errors 7.9e-6 (k = 1), 5.6e-4 (k = 2) and
1.1e-6 (k = 3). Round 1 named a hypothesis (the onset step of the cosine-type k = 2 component, cos 2 phi(0) = 1) and
did not establish a cause.

Hypothesis tested here (H-END), formed from exploratory runs (scratch scripts, not kept) before this script was
written. The deconvolution divides by X(f), the spectrum of the stimulus truncated at time T, where its instantaneous
frequency is f_T (about f2). Near the top of the analysis band X carries the end-truncation term
    E(f) = e^{-j 2 pi f T} / (j 4 pi) [e^{j phi_T}/(f_T - f) + e^{-j phi_T}/(f_T + f)]
(integration by parts at t = T; phi_T = phi(T)). The harmonic copy of order j is the stimulus trajectory shifted by
Delta_j = L ln j and continues to j f_T, so it does NOT share this truncation: Y_j/X = e^{j 2 pi f Delta_j}(1 - E/X_s)
+ (terms located at positive times). Hence order j leaves a chirped secondary arrival at times
tau = T - t_X(f) - Delta_j, and at the analysis point tau_k = -L ln k of a LOWER order k < j it reads the ripple at
f* = f_T k / j. Stationary phase gives its level relative to a unit pulse:
    leak(k, j) = w(f*) |E(f*)| / |X_s(f*)| sqrt(f*/L) / integral(w df),   |X_s(f)| = sqrt(L/f)/2.
Order 1 is the stimulus itself (Y_1 = X), so it leaks nowhere. For the V4 cubic, point k = 2 receives the k = 3 echo at
f* = 2 f_T/3 = 2.67 kHz, inside the flat band; point k = 3 receives nothing (no order 4); point k = 1 receives the
k = 2 and k = 3 echoes, but relative to a fundamental about 17 times larger.

Experiments:
 E0  reproduce V4 with its own function, and with the generalised procedure used below (identical numbers);
 E1  linearity decomposition: the response of each pure component (sin j phi, cos j phi, j = 1..5; the DC rectangle)
     at every point tau_k (k = 1..5): the leakage matrix;
 E2  the H-END prediction for every upper-triangle entry, and along a time profile around tau_2 for j = 3;
 E3  interventions, each changing one factor of V4 (generalised V4 procedure, peak search included):
       a3 = 0 (no order above 2); an added quartic term (order 4 present); f2 raised to 8 kHz with the band fixed
       (the truncation moves away from the band); a raised-cosine fade over the out-of-band end of the stimulus
       (smooth truncation); and controls expected NOT to matter: DC term removed, FFT length x2, regularisation
       x1e-3 and x1e3, the non-synchronised sweep;
 E4  decision against criteria fixed in this script before it was run (listed in ``criteria``). The thresholds were
     chosen after the exploratory runs, which is recorded here; they are generous factors (10x, 1.5x), not fitted.

The predictions of the harmonic gains use the new reference ``dsp_lab.reference.nonlinear``
(``chebyshev_cosine_coefficients``); ``dsp_lab.analysis`` is not imported.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round2_sweep_k2.py
"""
from __future__ import annotations

import json
import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402  (pins thread counts before NumPy)
import exp_sweep_harmonic_delay as V4  # noqa: E402

import numpy as np  # noqa: E402

from dsp_lab.reference import nonlinear as NL  # noqa: E402

FS = 48000.0
F1, F2 = 40.0, 4000.0
L_SYNC = 17.0 / F1
L_NOSYNC = 17.37 / F1
A2, A3 = 0.1, -0.2


def phase(t, f1, L):
    return 2.0 * math.pi * f1 * L * np.expm1(t / L)


class Deconvolver:
    """The V4 deconvolution (regularised spectral division in a raised-cosine-tapered band, analytic one-sided
    response), parameterised. With the V4 parameters it performs the same operations as
    ``exp_sweep_harmonic_delay.deconvolution_check``."""

    def __init__(self, f1=F1, f2=F2, L=L_SYNC, band=None, taper=0.15, nfft_mult=4, beta_factor=1e-12,
                 fade_from_hz=None):
        self.f1, self.f2, self.L = f1, f2, L
        self.T = L * math.log(f2 / f1)
        self.ns = int(math.floor(self.T * FS))
        self.t = np.arange(self.ns) / FS
        self.phi = phase(self.t, f1, L)
        env = np.ones(self.ns)
        if fade_from_hz is not None:   # raised-cosine fade where the instantaneous frequency exceeds fade_from_hz
            t_a = L * math.log(fade_from_hz / f1)
            z = np.clip((self.t - t_a) / (self.T - t_a), 0.0, 1.0)
            env = 0.5 + 0.5 * np.cos(math.pi * z)
        self.env = env
        self.x = env * np.sin(self.phi)
        self.nfft = 1 << int(math.ceil(math.log2(nfft_mult * self.ns)))
        self.X = np.fft.rfft(self.x, self.nfft)
        self.f = np.arange(self.X.size) * FS / self.nfft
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

    def H(self, y):
        Y = np.fft.rfft(y, self.nfft)
        return self.w * Y * np.conj(self.X) / (np.abs(self.X) ** 2 + self.beta)

    def response(self, y, tau):
        """Analytic band-limited response at times tau (s), normalised to the unit pulse peak p0."""
        Hb, fb = self.H(y)[self.idx], self.f[self.idx]
        tau = np.atleast_1d(np.asarray(tau, dtype=np.float64))
        out = np.empty(tau.size, dtype=np.complex128)
        for s0 in range(0, tau.size, 64):
            out[s0:s0 + 64] = (2.0 / self.nfft) * (np.exp(2j * math.pi * np.outer(tau[s0:s0 + 64], fb)) @ Hb)
        return out / self.p0

    def measure(self, coeffs, kmax, drop_dc=False):
        """The V4 measurement for y = sum_n a_n x^n: coarse peak on the sample grid in the k-th window, fine search to
        1e-4 sample with parabolic refinement, complex gain at the peak; predicted gain from the Chebyshev reference
        (sine drive: order k carries b_k e^{-j (k-1) pi/2}, times the synchronisation term e^{-j 2 pi f1 L (k-1)})."""
        x = self.x
        # V4's operation order (x + a2 * x * x + a3 * x ** 3, summed left to right), not Horner's rule: the first run
        # of this script used Horner's rule and differed from V4 by 4.8e-11 in the k = 2 error (criterion C1)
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
        if drop_dc:
            y = y - float(b[0]) * self.env
        Hb, fb = self.H(y)[self.idx], self.f[self.idx]
        Z = np.zeros(self.nfft, dtype=np.complex128)
        Z[self.idx] = 2.0 * Hb
        h_grid = np.fft.ifft(Z)

        def h_analytic(tau):
            tau = np.atleast_1d(np.asarray(tau, dtype=np.float64))
            out = np.empty(tau.size, dtype=np.complex128)
            for s0 in range(0, tau.size, 64):
                out[s0:s0 + 64] = (2.0 / self.nfft) * (np.exp(2j * math.pi * np.outer(tau[s0:s0 + 64], fb)) @ Hb)
            return out

        L = self.L
        rows = []
        for k in range(1, kmax + 1):
            dk = L * math.log(k)
            theta = 2.0 * math.pi * self.f1 * L * (k - 1)
            gain = float(b[k]) * complex(math.cos(-(k - 1) * math.pi / 2), math.sin(-(k - 1) * math.pi / 2))
            expected = gain * complex(math.cos(-theta), math.sin(-theta))
            lo_t = -(L * math.log(k + 0.5))
            hi_t = -(L * math.log(k - 0.5)) if k > 1 else 0.5 * L * math.log(1.5)
            n_idx = np.arange(math.ceil(lo_t * FS), math.floor(hi_t * FS) + 1)
            t0 = n_idx[int(np.argmax(np.abs(h_grid[n_idx % self.nfft])))] / FS
            fine = t0 + np.arange(-150, 151) * 1e-2 / FS
            t1 = fine[int(np.argmax(np.abs(h_analytic(fine))))]
            fine = t1 + np.arange(-100, 101) * 1e-4 / FS
            hv = np.abs(h_analytic(fine))
            i = min(max(int(np.argmax(hv)), 1), fine.size - 2)
            den = hv[i - 1] - 2 * hv[i] + hv[i + 1]
            frac = 0.5 * (hv[i - 1] - hv[i + 1]) / den if den != 0 else 0.0
            t_peak = fine[i] + frac * 1e-4 / FS
            g = complex(h_analytic(t_peak)[0]) / self.p0
            zero = expected == 0   # an order the polynomial does not produce: only an absolute error is meaningful
            rows.append({"k": k, "peak_time_error_samples": None if zero else (t_peak + dk) * FS,
                         "predicted_complex_gain": expected, "measured_complex_gain": g,
                         "gain_absolute_error": abs(g - expected),
                         "gain_relative_error": None if zero else abs(g - expected) / abs(expected),
                         "phase_error_rad": None if zero else C.wrap_pi(math.atan2(g.imag, g.real)
                                                                        - math.atan2(expected.imag, expected.real))})
        return rows

    def end_term_leak(self, f_star):
        """H-END: stationary-phase level, relative to a unit pulse, of the end-truncation echo read at f_star."""
        T_end = self.ns / FS
        f_T = self.f1 * math.exp(T_end / self.L)
        phi_T = 2.0 * math.pi * self.f1 * self.L * math.expm1(T_end / self.L)
        E = abs(complex(math.cos(phi_T), math.sin(phi_T)) / (f_T - f_star)
                + complex(math.cos(phi_T), -math.sin(phi_T)) / (f_T + f_star)) / (4.0 * math.pi)
        Xs = 0.5 * math.sqrt(self.L / f_star)
        w = float(np.interp(f_star, self.f, self.w))
        integral_w = float(np.sum(self.w)) * FS / self.nfft
        return w * E / Xs * math.sqrt(f_star / self.L) / integral_w, f_T


def leakage_matrix(D: Deconvolver, K: int = 5):
    """|response of a pure unit component at tau_k| minus the expected unit gain on the diagonal (k = j)."""
    taus = np.array([-D.L * math.log(k) for k in range(1, K + 1)])
    out = {}
    for kind in ("sin", "cos"):
        M = np.zeros((K, K))
        for j in range(1, K + 1):
            comp = np.sin(j * D.phi) if kind == "sin" else np.cos(j * D.phi)
            v = D.response(D.env ** j * comp, taus)   # unfaded stimulus: env = 1
            theta = 2.0 * math.pi * D.f1 * D.L * (j - 1)
            unit = complex(math.cos(-theta), math.sin(-theta)) * (1.0 if kind == "sin" else 1j)
            for k in range(1, K + 1):
                M[k - 1, j - 1] = abs(v[k - 1] - (unit if k == j else 0.0))
        out[kind] = M
    dc = np.abs(D.response(np.ones(D.ns), taus))
    return out, dc


def summary_of(rows):
    return {r["k"]: {"gain_relative_error": r["gain_relative_error"], "gain_absolute_error": r["gain_absolute_error"],
                     "phase_error_rad": r["phase_error_rad"],
                     "peak_time_error_samples": r["peak_time_error_samples"]} for r in rows}


def main() -> None:
    V4_COEFFS = [0.0, 1.0, A2, A3]

    # ---------------------------------------------------------------- E0: reproduction
    v4 = V4.deconvolution_check(F1, F2, L_SYNC, A2, A3)
    base = Deconvolver()
    mine = base.measure(V4_COEFFS, 3)
    stored = json.loads((C.OUT_DIR / "exp_sweep_harmonic_delay.json").read_text(encoding="utf-8"))
    stored_rows = stored["deconvolution"]["synchronised"]["harmonics"]
    e0 = {"v4_function_now": {h["k"]: h["gain_relative_error"] for h in v4["harmonics"]},
          "v4_round1_json": {h["k"]: h["gain_relative_error"] for h in stored_rows},
          "generalised_procedure": {r["k"]: r["gain_relative_error"] for r in mine},
          "max_abs_difference_generalised_vs_v4_gain_error": max(
              abs(r["gain_relative_error"] - h["gain_relative_error"]) for r, h in zip(mine, v4["harmonics"])),
          "max_abs_difference_v4_now_vs_round1_json": max(
              abs(a["gain_relative_error"] - b["gain_relative_error"]) for a, b in zip(v4["harmonics"], stored_rows))}

    # ---------------------------------------------------------------- E1: leakage matrix
    mats, dc = leakage_matrix(base)
    K = 5
    # Criteria use orders j <= KC = 4 only: their copies start at j f1 <= 160 Hz, the lower band edge, so their in-band
    # trajectories are complete. Order 5 starts at 200 Hz, inside the band taper (its own onset truncation is then in
    # band); its row and column are reported for information. Fixed before the first run of this script.
    KC = 4
    upper = [(k, j) for k in range(1, KC + 1) for j in range(1, KC + 1) if j > k]
    lower = [(k, j) for k in range(1, KC + 1) for j in range(1, KC + 1) if j < k]
    sin_m, cos_m = mats["sin"], mats["cos"]
    e1 = {"rows_point_k_cols_component_j": "entry (k, j): |response of unit component j at tau_k = -L ln k| "
                                           "(diagonal: minus the expected unit gain)",
          "sin_components": sin_m, "cos_components": cos_m, "dc_rectangle_at_tau_k": dc,
          "criteria_orders": f"1..{KC}",
          "max_diagonal": float(max(max(sin_m[i, i], cos_m[i, i]) for i in range(KC))),
          "max_diagonal_cell": max(((kind, i + 1) for kind in ("sin", "cos") for i in range(KC)),
                                   key=lambda c: mats[c[0]][c[1] - 1, c[1] - 1]),
          "max_lower_triangle": float(max(max(sin_m[k - 1, j - 1], cos_m[k - 1, j - 1]) for k, j in lower)),
          "min_upper_triangle": float(min(min(sin_m[k - 1, j - 1], cos_m[k - 1, j - 1]) for k, j in upper)),
          "sin_over_cos_upper": {f"{k},{j}": float(sin_m[k - 1, j - 1] / cos_m[k - 1, j - 1]) for k, j in upper},
          "max_dc_rectangle": float(np.max(dc))}

    # ---------------------------------------------------------------- E2: H-END prediction
    pred_rows = []
    for k, j in upper:
        f_star = base.f1 * math.exp(base.ns / FS / base.L) * k / j
        p, f_T = base.end_term_leak(f_star)
        meas = float(sin_m[k - 1, j - 1])
        pred_rows.append({"k": k, "j": j, "f_star_hz": f_star,
                          "taper_weight": float(np.interp(f_star, base.f, base.w)), "measured": meas, "predicted": p,
                          "ratio_measured_over_predicted": meas / p if p > 0 else None})
    in_flat = [r for r in pred_rows if r["taper_weight"] == 1.0]
    in_taper = [r for r in pred_rows if 0.0 < r["taper_weight"] < 1.0]
    # time profile of the j = 3 echo around tau_2
    taus = -base.L * np.log(np.linspace(1.6, 2.6, 41))
    prof = np.abs(base.response(np.sin(3 * base.phi), taus))
    f_T = base.f1 * math.exp(base.ns / FS / base.L)
    profile = []
    for tau, m in zip(taus, prof):
        f_star = f_T * math.exp(-(tau + base.L * math.log(3)) / base.L)
        p = base.end_term_leak(f_star)[0] if base.band[0] < f_star < base.band[1] else 0.0
        profile.append({"tau_over_L": tau / base.L, "f_star_hz": f_star, "measured": float(m), "predicted": p})
    prof_flat = [r for r in profile if r["predicted"] > 0 and float(np.interp(r["f_star_hz"], base.f, base.w)) == 1.0]
    e2 = {"f_T_hz": f_T, "upper_triangle": pred_rows,
          "flat_band_ratio_range": [min(r["ratio_measured_over_predicted"] for r in in_flat),
                                    max(r["ratio_measured_over_predicted"] for r in in_flat)],
          "taper_region_ratio_range": ([min(r["ratio_measured_over_predicted"] for r in in_taper),
                                        max(r["ratio_measured_over_predicted"] for r in in_taper)]
                                       if in_taper else None),
          "outside_band_entries": [r for r in pred_rows if r["taper_weight"] == 0.0],
          "profile_j3_around_tau2": profile,
          "profile_flat_band_ratio_range": [min(r["measured"] / r["predicted"] for r in prof_flat),
                                            max(r["measured"] / r["predicted"] for r in prof_flat)]}

    # ---------------------------------------------------------------- E3: interventions (V4 procedure)
    A4 = 0.2
    cases = {
        "baseline (V4)": (base, V4_COEFFS, 3, False),
        "a3 = 0 (no order above 2)": (base, [0.0, 1.0, A2, 0.0], 3, False),
        "quartic a4 = 0.2 added (order 4 present)": (base, [0.0, 1.0, A2, A3, A4], 4, False),
        "f2 = 8 kHz, band fixed 160-3200 Hz": (Deconvolver(f2=8000.0, band=(160.0, 3200.0)), V4_COEFFS, 3, False),
        "raised-cosine fade above 3.4 kHz (out of band)": (Deconvolver(fade_from_hz=3400.0), V4_COEFFS, 3, False),
        "control: DC term removed": (base, V4_COEFFS, 3, True),
        "control: FFT length x2": (Deconvolver(nfft_mult=8), V4_COEFFS, 3, False),
        "control: regularisation x1e-3": (Deconvolver(beta_factor=1e-15), V4_COEFFS, 3, False),
        "control: regularisation x1e3": (Deconvolver(beta_factor=1e-9), V4_COEFFS, 3, False),
        "control: not synchronised (f1 L = 17.37)": (Deconvolver(L=L_NOSYNC), V4_COEFFS, 3, False),
    }
    e3 = {}
    for name, (D, coeffs, kmax, drop_dc) in cases.items():
        e3[name] = summary_of(D.measure(coeffs, kmax, drop_dc=drop_dc))
    fade_mats, _ = leakage_matrix(cases["raised-cosine fade above 3.4 kHz (out of band)"][0])
    ext_mats, _ = leakage_matrix(cases["f2 = 8 kHz, band fixed 160-3200 Hz"][0])
    e3_leak = {"f2_8khz_max_upper": float(max(ext_mats["sin"][k - 1, j - 1] for k, j in upper)),
               "fade_max_upper": float(max(fade_mats["sin"][k - 1, j - 1] for k, j in upper)),
               "baseline_max_upper": float(max(sin_m[k - 1, j - 1] for k, j in upper))}

    # ---------------------------------------------------------------- E4: decision
    g = (lambda case, k: e3[case][k]["gain_relative_error"])
    b2 = g("baseline (V4)", 2)
    criteria = {
        "C1 V4 k = 2 error reproduced (generalised procedure equals V4 within 1e-12)":
            e0["max_abs_difference_generalised_vs_v4_gain_error"] <= 1e-12,
        "C2 leakage is one-sided (orders 1..4): diagonal and lower triangle <= 1e-6, upper triangle >= 1e-5":
            e1["max_diagonal"] <= 1e-6 and e1["max_lower_triangle"] <= 1e-6 and e1["min_upper_triangle"] >= 1e-5,
        "C3 sine- and cosine-type components leak equally (ratio within 1 +- 0.02): the onset value does not matter":
            all(abs(v - 1.0) <= 0.02 for v in e1["sin_over_cos_upper"].values()),
        "C4 H-END predicts every flat-band upper-triangle entry and the j = 3 time profile within a factor 1.5":
            (1 / 1.5 <= e2["flat_band_ratio_range"][0] and e2["flat_band_ratio_range"][1] <= 1.5
             and 1 / 1.5 <= e2["profile_flat_band_ratio_range"][0] and e2["profile_flat_band_ratio_range"][1] <= 1.5),
        "C5a removing order 3 reduces the k = 2 error >= 10x": g("a3 = 0 (no order above 2)", 2) * 10 <= b2,
        "C5b adding order 4 raises the k = 3 error >= 10x":
            g("quartic a4 = 0.2 added (order 4 present)", 3) >= 10 * g("baseline (V4)", 3),
        "C5c moving the truncation away (f2 = 8 kHz) reduces the k = 2 error >= 10x":
            g("f2 = 8 kHz, band fixed 160-3200 Hz", 2) * 10 <= b2,
        "C5d a smooth out-of-band fade reduces the k = 2 error >= 10x":
            g("raised-cosine fade above 3.4 kHz (out of band)", 2) * 10 <= b2,
        "C6 controls (DC removed, FFT x2, regularisation x1e-3 and x1e3) change the k = 2 error by < 10 %":
            all(abs(g(c, 2) / b2 - 1.0) < 0.10 for c in ("control: DC term removed", "control: FFT length x2",
                                                        "control: regularisation x1e-3",
                                                        "control: regularisation x1e3")),
    }
    # ---------------------------------------------------------------- E5: POST HOC (after C2 failed in the first run)
    # Not part of the decision. The isolated cosine-type order-4 component starts with a step (cos 4 phi(0) = 1) at
    # 4 f1 = 160 Hz, the lower band edge; its self-response is examined against the lower band edge.
    e5 = []
    for lo in (160.0, 200.0, 240.0, 320.0):
        D = Deconvolver(band=(lo, 0.8 * F2))
        tau4 = -D.L * math.log(4)
        row = {"band_low_hz": lo}
        for kind, fn, unit in (("sin", np.sin, 1.0), ("cos", np.cos, 1j)):
            row[f"{kind}_order4_self_error"] = float(abs(D.response(fn(4 * D.phi), [tau4])[0] - unit))
        e5.append(row)

    established = all(criteria.values())
    failed = [name for name, ok in criteria.items() if not ok]
    mechanism = ("the k = 2 inaccuracy of V4 is leakage of the k = 3 response through the stimulus end-truncation "
                 "term of X(f): order j leaves a chirped echo at tau = T - t_X(f) - L ln j, read at the point of "
                 "order k < j at f* = f_T k/j. It is not specific to even orders or to the cosine-type onset: it hits "
                 "the orders below the highest order present, scales with the higher order's amplitude, and "
                 "vanishes when the stimulus truncation is moved away from the band or made smooth.")
    if established:
        conclusion = "ESTABLISHED (pre-set rule met): " + mechanism
    elif all(name.startswith("C2") for name in failed):
        cell = e1["max_diagonal_cell"]
        conclusion = (
            "NOT ESTABLISHED under the pre-set rule, because C2 failed: the largest self-response error over orders "
            f"1..4 is {e1['max_diagonal']:.2e} ({cell[0]}-type order {cell[1]}) against the 1e-6 threshold. Every "
            "other criterion, including every one aimed at the k = 2 mechanism (C1, C3, C4, C5a-d, C6), passed. The "
            "failing cell is outside the k = 2 mechanism. A post-hoc check (E5, not part of the decision) shows that "
            f"raising the lower band edge from 160 to 200 Hz lowers it from {e5[0]['cos_order4_self_error']:.2e} to "
            f"{e5[1]['cos_order4_self_error']:.2e}, while isolated cosine-type components keep a floor of about "
            f"{min(r['cos_order4_self_error'] for r in e5[1:]):.1e}; its cause is therefore not established either "
            "(a candidate is the onset step of an isolated cosine-type component, which a polynomial's output does "
            "not contain because its DC step cancels it). The criterion is reported, not relaxed. Supported "
            "mechanism, for the reviewer's decision: " + mechanism)
    else:
        conclusion = "NOT ESTABLISHED: pre-set criteria failed (" + "; ".join(failed) + "); no cause is claimed."
    run_history = [
        "run 1: C1 failed (generalised procedure vs V4 4.8e-11 > 1e-12) because the procedure evaluated the "
        "polynomial by Horner's rule while V4 uses explicit powers; the procedure was corrected to V4's operation "
        "order, which its docstring already claimed; C1's threshold was not changed",
        "run 1: C2 failed (diagonal 1.25e-6, cosine-type order 4); the threshold was not changed; E5 was added "
        "afterwards as a labelled post-hoc check",
    ]
    payload = {
        "claim": "cause of the k = 2 accuracy deficit of the synchronised exponential sweep (round 1 V4, open item 8)",
        "parameters": {"fs_hz": FS, "f1_hz": F1, "f2_hz": F2, "f1_L_sync": F1 * L_SYNC, "f1_L_nosync": F1 * L_NOSYNC,
                       "a2": A2, "a3": A3, "a4_intervention": A4, "band_hz": list(base.band), "taper_fraction": 0.15,
                       "nfft": base.nfft, "samples": base.ns},
        "E0_reproduction": e0, "E1_leakage_matrix": e1, "E2_end_truncation_model": e2,
        "E3_interventions": e3, "E3_leakage_after_intervention": e3_leak,
        "E5_post_hoc_order4_onset_vs_band_edge": e5, "run_history": run_history,
        "criteria": criteria, "criteria_note": "thresholds fixed in this script before its first run, after "
                                               "exploratory scratch runs (not kept); factors are generous, not fitted; "
                                               "C2-C4 use orders 1..4 (complete in-band trajectories), decided before "
                                               "the first run on the argument stated at E1",
        "cause_established": established, "failed_criteria": failed, "conclusion": conclusion,
    }
    path = C.write_result("round2_sweep_k2", payload)

    print("Round 2: sweep k = 2 accuracy (open item 8)")
    print(f"  E0 V4 reproduced: generalised vs V4 max |diff| "
          f"{e0['max_abs_difference_generalised_vs_v4_gain_error']:.1e}; V4 now vs round-1 JSON "
          f"{e0['max_abs_difference_v4_now_vs_round1_json']:.1e}")
    print("  E1 leakage matrix (sin components), rows tau_k, columns order j:")
    for i in range(K):
        print("     " + "  ".join(f"{v:8.1e}" for v in sin_m[i]))
    print(f"     diagonal max {e1['max_diagonal']:.1e}; lower max {e1['max_lower_triangle']:.1e}; upper min "
          f"{e1['min_upper_triangle']:.1e}; DC rectangle max {e1['max_dc_rectangle']:.1e}")
    print(f"     sin/cos leakage ratio (upper): {min(e1['sin_over_cos_upper'].values()):.4f}.."
          f"{max(e1['sin_over_cos_upper'].values()):.4f}")
    print(f"  E2 H-END model: measured/predicted in the flat band {e2['flat_band_ratio_range'][0]:.3f}.."
          f"{e2['flat_band_ratio_range'][1]:.3f}; taper region {e2['taper_region_ratio_range']}; "
          f"j = 3 profile {e2['profile_flat_band_ratio_range'][0]:.3f}..{e2['profile_flat_band_ratio_range'][1]:.3f}")
    for r in pred_rows:
        print(f"     (k={r['k']}, j={r['j']}) f* {r['f_star_hz']:7.1f} Hz w {r['taper_weight']:.3f}: measured "
              f"{r['measured']:.2e} predicted {r['predicted']:.2e}")
    print("  E3 relative gain error per order:")
    for name, rows in e3.items():
        print(f"     {name:50s} " + "  ".join(
            f"k={k}: {v['gain_relative_error']:.1e}" if v["gain_relative_error"] is not None
            else f"k={k}: abs {v['gain_absolute_error']:.1e}" for k, v in rows.items()))
    print(f"     max upper-triangle leakage: baseline {e3_leak['baseline_max_upper']:.1e}, f2 = 8 kHz "
          f"{e3_leak['f2_8khz_max_upper']:.1e}, fade {e3_leak['fade_max_upper']:.1e}")
    print("  E5 (post hoc, not part of the decision) order-4 self-response error vs lower band edge:")
    for r in e5:
        print(f"     band low {r['band_low_hz']:5.0f} Hz: sin {r['sin_order4_self_error']:.2e}, "
              f"cos {r['cos_order4_self_error']:.2e}")
    for name, ok in criteria.items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print(f"  cause established (pre-set rule): {established}")
    print(f"  {conclusion}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
