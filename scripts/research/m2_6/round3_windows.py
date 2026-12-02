"""M2.6 research, round 3 (checkpoint 17 §5): weighting selection for the known-frequency weighted least-squares line
estimator (non-coherent lines). Information for the integration authority's open item "window for non-coherent line
estimation" (docs/MATHEMATICAL_CONTRACTS.md, Open items); a recommendation, not a decision.

Deterministic: every number is computed by the independent reference ``dsp_lab.reference.estimators`` (closed-form
Gram sums; no random numbers, no production code).

Metrics per weighting (all for the WLS estimator with known frequencies, white noise):
W-1  Variance ratio against rectangular, var_w / var_rect, for an isolated interior line (finite N and the asymptote
     N sum w^2 / (sum w)^2, the ENBW in bins); the ratio for unknown frequency (round-2 R(w)) for context.
W-2  Bias from one unmodelled line d bins away, relative to its level: the worst case over the unmodelled phase is the
     largest singular value of the 2 x 2 block of M^-1 X'W X_u (``wls_bias_matrix``), maximised over the position
     delta of the modelled line within a bin; reported as a function of d and as its envelope max_{d' >= d}; the
     asymptotic decay in dB per octave.
W-3  Dependence of two modelled lines against their spacing: the canonical correlation rho (integration-authority
     definition), worst over the position delta; the resolution limit as the smallest spacing beyond which
     rho <= 0.9 (and <= 0.5); the variance inflation of each line against the isolated line.
W-4  Condition number kappa(X'WX) against the spacing.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round3_windows.py
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402

import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import write_json  # noqa: E402

from dsp_lab.reference import estimators as E  # noqa: E402

FS = 1                          # normalised: frequencies in cycles per sample
N = 4096
K0 = 1000                       # modelled line near bin 1000 (nu ~ 0.244): far from 0 and fs/2
DELTAS = (F(0), F(1, 4), F(37, 100), F(1, 2))      # position of the modelled line within a bin
WEIGHTINGS = [
    ("rectangular", "rectangular"),
    ("tukey(0.25)", ("tukey", {"alpha": F(1, 4)})),
    ("tukey(0.5)", ("tukey", {"alpha": F(1, 2)})),
    ("hann", "hann"),
    ("kaiser(8)", ("kaiser", {"beta": 8.0})),
    ("blackman_harris4", "blackman_harris4"),
]


def bins(x) -> F:
    return F(x) / N


def variance_ratios() -> dict:
    rows = {}
    for label, w in WEIGHTINGS:
        r = {}
        for n in (64, 256, 4096):
            f0 = F(n // 4, n) + F(37, 100 * n)
            vw = E.wls_covariance(n, FS, [f0], w, 1.0)
            vr = E.wls_covariance(n, FS, [f0], "rectangular", 1.0)
            r[str(n)] = float(np.mean(np.diag(vw) / np.diag(vr)))
        wv = E.weights(w, N) if isinstance(w, str) else E.weights(w[0], N, **w[1])
        enbw = N * float(np.sum(wv ** 2)) / float(np.sum(wv)) ** 2
        fr = E.efficiency_ratio(N, FS, [bins(K0) + F(37, 100 * N)], w, amplitudes=[0.6 + 0.3j])
        rows[label] = {"var_ratio_vs_rectangular_by_N": r, "enbw_bins_asymptote": enbw,
                       "unknown_frequency_var_over_crb_N4096": float(fr[-1]),
                       "std_ratio_vs_rectangular": math.sqrt(enbw)}
        print(f"  W-1 {label:17s} var ratio N=64 {r['64']:.4f} 256 {r['256']:.4f} 4096 {r['4096']:.4f} "
              f"ENBW {enbw:.4f} | unknown-f var/CRB {float(fr[-1]):.4f}")
    return rows


# Separation grid in bins: every 1/8 bin from 0.25 to 12, then whole sidelobes [m, m + 1) sampled every 1/8 bin at
# geometric base offsets m. (A first draft sampled single geometric points; an integer separation such as d = 400
# falls on an exact zero of the rectangular and hann leakage, which corrupted the envelope and slope at the grid end.)
SIDELOBE_BASES = (12, 14, 16, 20, 25, 32, 40, 50, 64, 80, 100, 128, 160, 200, 256, 320, 400)
D_GRID = sorted({*(F(k, 8) for k in range(2, 97)), *(F(8 * m + k, 8) for m in SIDELOBE_BASES for k in range(8))})


def bias_curves() -> dict:
    out = {}
    for label, w in WEIGHTINGS:
        t0 = time.perf_counter()
        gains = []
        for d in D_GRID:
            g = 0.0
            for delta in DELTAS:
                f0 = bins(K0) + delta / N
                fu = f0 + d / N
                B = E.wls_bias_matrix(N, FS, [f0], w, [fu])
                g = max(g, float(np.linalg.svd(B, compute_uv=False)[0]))
            gains.append(g)
        g = np.array(gains)
        env = np.maximum.accumulate(g[::-1])[::-1]
        db = 20 * np.log10(np.maximum(g, 1e-300))
        env_db = 20 * np.log10(np.maximum(env, 1e-300))
        dg = np.array([float(v) for v in D_GRID])
        pick = {}
        for dd in (1, 1.5, 2, 3, 4, 5, 6, 8, 10, 12, 20, 50, 100, 200, 400):
            i = int(np.argmin(np.abs(dg - dd)))
            pick[str(dd)] = {"d_bins": float(dg[i]), "gain_db": float(db[i]), "envelope_db": float(env_db[i])}
        # sidelobe peaks: the maximum over [m, m + 1) for each base m; decay fitted between m = 50 and m = 400
        peaks = {m: float(np.max(db[(dg >= m) & (dg < m + 1)])) for m in SIDELOBE_BASES}
        slope = (peaks[400] - peaks[50]) / math.log2(400 / 50)
        slope_lo = (peaks[100] - peaks[12]) / math.log2(100 / 12)
        # first d beyond which the envelope (max over all sampled d' >= d, up to 401 bins) stays below a level
        reach = {}
        for lev in (-20, -40, -60, -80, -100):
            ok = np.where(env_db <= lev)[0]
            # a crossing inside the last sampled sidelobe [400, 401) is a grid-end effect, not a crossing
            reach[str(lev)] = float(dg[ok[0]]) if ok.size and dg[ok[0]] < 400 else None
        out[label] = {"d_bins": dg.tolist(), "worst_gain_db": db.tolist(), "envelope_db": env_db.tolist(),
                      "at": pick, "sidelobe_peak_db": {str(m): v for m, v in peaks.items()},
                      "sidelobe_decay_db_per_octave_50_to_400": float(slope),
                      "sidelobe_decay_db_per_octave_12_to_100": float(slope_lo),
                      "envelope_note": "envelope = max over sampled d' >= d up to d = 401 bins (grid end); a "
                                       "level first reached inside the last sidelobe [400, 401) is reported as null",
                      "d_bins_for_envelope_below_db": reach, "wall_time_s": round(time.perf_counter() - t0, 2)}
        print(f"  W-2 {label:17s} env dB @2 {pick['2']['envelope_db']:7.1f} @4 {pick['4']['envelope_db']:7.1f} "
              f"@10 {pick['10']['envelope_db']:7.1f} @100 {pick['100']['envelope_db']:7.1f} decay "
              f"{slope_lo:6.1f} / {slope:6.1f} dB/oct; below -60 dB from d = {reach['-60']} "
              f"[{out[label]['wall_time_s']} s]")
    return out


S_GRID = [round(v, 3) for v in np.arange(0.05, 8.0001, 0.05)]


def close_lines() -> dict:
    out = {}
    for label, w in WEIGHTINGS:
        t0 = time.perf_counter()
        rho_w, vif_w, kap_w = [], [], []
        for s in S_GRID:
            rmax, vmax, kmax = 0.0, 0.0, 0.0
            for delta in DELTAS:
                f0 = bins(K0) + delta / N
                f1 = f0 + F(s).limit_denominator(1000) / N
                try:
                    rho = float(E.line_correlation(N, FS, [f0, f1], w)[0, 1])
                    V2 = E.wls_covariance(N, FS, [f0, f1], w, 1.0)
                    kap = E.wls_condition_number(N, FS, [f0, f1], w)
                except E.ReferenceNotConverged:
                    rho, V2, kap = 1.0, None, math.inf
                V1 = E.wls_covariance(N, FS, [f0], w, 1.0)
                vif = float(np.max(np.diag(V2)[:2] / np.diag(V1))) if V2 is not None else math.inf
                rmax, vmax, kmax = max(rmax, rho), max(vmax, vif), max(kmax, kap)
            rho_w.append(rmax)
            vif_w.append(vmax)
            kap_w.append(kmax)
        rho_a = np.array(rho_w)
        lim = {}
        for thr in (0.9, 0.5, 0.1):
            bad = np.where(rho_a > thr)[0]
            lim[str(thr)] = float(S_GRID[bad[-1] + 1]) if bad.size and bad[-1] + 1 < len(S_GRID) else (
                S_GRID[0] if not bad.size else None)
        pick = {}
        for s in (0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0):
            i = S_GRID.index(round(s, 3))
            pick[str(s)] = {"rho_canonical": rho_w[i], "variance_inflation": vif_w[i], "kappa": kap_w[i]}
        out[label] = {"spacing_bins": S_GRID, "rho_canonical_worst": rho_w, "variance_inflation_worst": vif_w,
                      "kappa_worst": kap_w, "resolution_limit_bins": lim, "at": pick,
                      "wall_time_s": round(time.perf_counter() - t0, 2)}
        print(f"  W-3 {label:17s} limit rho<=0.9: {lim['0.9']} bins, <=0.5: {lim['0.5']}, <=0.1: {lim['0.1']} | "
              f"rho@1 {pick['1.0']['rho_canonical']:.3f} @2 {pick['2.0']['rho_canonical']:.3f} | VIF@1 "
              f"{pick['1.0']['variance_inflation']:.2f} @2 {pick['2.0']['variance_inflation']:.3f} | kappa@1 "
              f"{pick['1.0']['kappa']:.3g} @2 {pick['2.0']['kappa']:.3g} [{out[label]['wall_time_s']} s]")
    return out


def short_record_correlation() -> dict:
    """The same canonical correlation at N = 64 (fewer bins, both lines near bin 16), spacing 1, 2 and 4 bins."""
    out = {}
    for label, w in WEIGHTINGS:
        row = {}
        for s in (1, 2, 4):
            r = 0.0
            for delta in DELTAS:
                f0 = F(16, 64) + delta / 64
                r = max(r, float(E.line_correlation(64, FS, [f0, f0 + F(s, 64)], w)[0, 1]))
            row[str(s)] = r
        out[label] = row
    return out


def recommendation(vr: dict, bc: dict, cl: dict) -> dict:
    """Recommendation text for the integration authority, with every number taken from the computed metrics."""
    def v(lab):
        return vr[lab]["enbw_bins_asymptote"]

    def reach(lab, lev):
        r = bc[lab]["d_bins_for_envelope_below_db"][str(lev)]
        return "beyond 400 bins" if r is None else f"{r:g} bins"

    def lim(lab, thr):
        return cl[lab]["resolution_limit_bins"][str(thr)]

    labs = [lab for lab, _ in WEIGHTINGS]
    return {
        "status": "recommendation for the integration authority; not a decision",
        "all_components_modelled": (
            "Use rectangular (unweighted) least squares. With a complete model it is the BLUE and attains the CRB "
            "(var/CRB = 1). Every taper inflates the variance by its ENBW: "
            + ", ".join(f"{lab} {v(lab):.4f}" for lab in labs[1:])
            + ". It also has the smallest canonical correlation between close lines (rho <= 0.5 beyond "
            + f"{lim('rectangular', 0.5)} bins, against hann {lim('hann', 0.5)} and blackman_harris4 "
            + f"{lim('blackman_harris4', 0.5)}). Valid only when the model is complete (DC, every in-band harmonic, "
            "known spurs, folded images) and the residual check passes; its bias from anything unmodelled falls only "
            + f"{abs(bc['rectangular']['sidelobe_decay_db_per_octave_12_to_100']):.1f} dB/octave "
            + f"(envelope {bc['rectangular']['at']['10']['envelope_db']:.1f} dB at 10 bins)."),
        "unmodelled_content_expected": (
            "Choose the taper by the separation d of the nearest possible unmodelled line and the bias level that "
            "is tolerable relative to that line's level. Separation needed for an envelope below -60 / -80 / -100 dB: "
            + "; ".join(f"{lab} {reach(lab, -60)} / {reach(lab, -80)} / {reach(lab, -100)}" for lab in labs)
            + ". Hann is the moderate choice (variance x1.5, steady "
            + f"{abs(bc['hann']['sidelobe_decay_db_per_octave_50_to_400']):.1f} dB/octave decay); blackman_harris4 when the "
            "bias must be about -90 dB from a few bins (variance x2.0); kaiser(8) is strong close in but decays "
            + f"only {abs(bc['kaiser(8)']['sidelobe_decay_db_per_octave_50_to_400']):.1f} dB/octave far out (edge "
            "discontinuity). Tukey windows keep the variance low but need larger separations. Rectangular is "
            "unsuitable here."),
        "close_lines": (
            "Model both lines. The canonical correlation is governed mainly by the spacing: rho <= 0.9 beyond "
            + ", ".join(f"{lab} {lim(lab, 0.9)}" for lab in labs)
            + " bins. Variance inflation and kappa grow quickly below one bin for every weighting. Prefer rectangular "
            "when nothing else is unmodelled; otherwise hann. Report a pair as not separately resolvable when the "
            "canonical rho exceeds the declared limit (0.9 proposed)."),
        "caveats": "N = 4096, one or two lines near nu = 0.244 (far from 0 and fs/2), worst case over 4 positions "
                   "within a bin and over the unmodelled phase; white noise; weights in the midpoint convention. "
                   "Near DC or Nyquist the image terms add to both bias and correlation.",
    }


def main() -> None:
    started = time.perf_counter()
    print(f"M2.6 round 3: weighting selection for known-frequency WLS (N = {N}, deterministic)")
    vr = variance_ratios()
    bc = bias_curves()
    cl = close_lines()
    sr = short_record_correlation()
    for label, row in sr.items():
        print(f"  W-3s N=64 {label:17s} rho@1 {row['1']:.3f} @2 {row['2']:.3f} @4 {row['4']:.3f}")
    path = write_json("round3_windows", {
        "claims": ["W-1", "W-2", "W-3", "W-4"],
        "authority": "checkpoint 17 §5 (M2.6: investigate non-coherent window selection); contract open item "
                     "'window for non-coherent line estimation in M2.3'",
        "deterministic": True,
        "design": {"N": N, "fs": "1 (normalised)", "modelled_line_bin": K0, "positions_within_bin": DELTAS,
                   "weightings": [lab for lab, _ in WEIGHTINGS], "weight_convention": "midpoint t = (n + 1/2)/N",
                   "worst_case": "over the unmodelled phase (largest singular value) and over the positions delta"},
        "variance_ratio": vr, "bias_unmodelled_line": bc, "close_lines": cl,
        "close_lines_short_record_N64": sr, "recommendation": recommendation(vr, bc, cl),
    }, __file__, started)
    print(f"wrote {path} in {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
