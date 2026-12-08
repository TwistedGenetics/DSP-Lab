"""M2.5 round 5 (checkpoint 19 section 7): numbers behind docs/M2_5_ENGINEERING_RECOMMENDATIONS.md and the C21 /
CQ-R4-2 review. Deterministic; no random numbers; no production code. Rules: round5_preregistration.md
(R5-C21-a and R5-ALIAS-a are evaluated here; R5-C21-b is NOT run in this round and is reported as not run).

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round5_recommendations.py
"""
from __future__ import annotations

import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

import numpy as np  # noqa: E402
from scipy import optimize, stats  # noqa: E402

from dsp_lab.reference import folding as FOLD  # noqa: E402
from dsp_lab.reference import nonlinear as NL  # noqa: E402

FS = Fraction(48000)


def cp_upper(x, n, level=0.95):
    return 1.0 if x >= n else float(stats.beta.ppf(level, x + 1, n - x))


def a8_target(families=12, m_lines=40):
    out = {"by_n": {}}
    for n in (500, 1000, 2000):
        kmax = max(x for x in range(n) if cp_upper(x, n) < 0.01)
        p95 = optimize.brentq(lambda p: stats.binom.cdf(kmax, n, p) ** families - 0.95, 1e-6, 0.02)
        out["by_n"][n] = {"max_events": kmax, "per_capture_rate_for_all_families_pass_0p95": p95,
                          "pass_all": {str(p): float(stats.binom.cdf(kmax, n, p) ** families)
                                       for p in (2.5e-4, 5e-4, 1e-3, 2e-3)},
                          "pass_one_family_at_1pct": float(stats.binom.cdf(kmax, n, 0.01)),
                          "pass_one_family_at_2pct": float(stats.binom.cdf(kmax, n, 0.02))}
    t = {a: math.sqrt(2 * math.log(m_lines / a)) for a in (5e-4, 1e-3, 2e-3)}
    out["threshold_in_sigma"] = t
    out["sensitivity_cost_db_re_1e-3"] = {str(a): 20 * math.log10(v / t[1e-3]) for a, v in t.items()}
    out["alpha_line"] = 1e-3 / m_lines
    return out


def thresholds(m_lines=40, alpha=1e-3):
    """Per-line statistic: |c_hat| Rice(L, s) with a deterministic bias of modulus L <= B (leakage, alias, impurity)."""
    a_line = alpha / m_lines
    t = math.sqrt(-2 * math.log(a_line))
    Ls = np.linspace(0, 12, 2401)
    fp_6db = stats.ncx2.sf(np.maximum(t, 2 * Ls) ** 2, 2, np.maximum(Ls ** 2, 1e-300))     # 'floor + 6 dB' rule
    fp_add = stats.ncx2.sf((t + Ls) ** 2, 2, np.maximum(Ls ** 2, 1e-300))                  # additive rule
    i = int(np.argmax(fp_6db))
    a90 = optimize.brentq(lambda a: stats.ncx2.sf(t * t, 2, a * a) - 0.9, 0.1, 30)
    a50 = optimize.brentq(lambda a: stats.ncx2.sf(t * t, 2, a * a) - 0.5, 0.1, 30)
    fin = {nu: math.sqrt(2 * stats.f.ppf(1 - a_line, 2, nu)) for nu in (50, 200, 1000)}
    return {"alpha_line": a_line, "t_over_s": t,
            "floor_plus_6dB_rule": {"worst_L_over_s": float(Ls[i]), "worst_line_false_claim": float(fp_6db[i]),
                                    "inflation_over_alpha_line": float(fp_6db[i] / a_line),
                                    "capture_rate_if_one_line_at_worst": float(fp_6db[i])},
            "additive_rule_B_plus_t": {"max_line_false_claim": float(fp_add.max()),
                                       "bounded_by_alpha_line": bool(fp_add.max() <= a_line * (1 + 1e-9))},
            "detection_limit_over_s": {"A50": a50, "A90": a90},
            "A90_dbc_at_N_2^14_for_snr_db": {str(snr): 20 * math.log10(a90 * math.sqrt(2 / 2 ** 14) * 10 ** (-snr / 20) / math.sqrt(2))
                                             for snr in (40, 60, 80, 96)},
            "finite_dof_threshold_over_s": fin}


def sample_sizes():
    out = {"coverage": {}, "false_positive": {}}
    for n in (1000, 2000, 4000):
        for m in (18,):
            lvl = 0.05 / m
            x = np.arange(n + 1)
            lo_b = np.where(x > 0, stats.beta.ppf(lvl / 2, np.maximum(x, 1), n - x + 1), 0.0)
            hi_b = np.where(x < n, stats.beta.ppf(1 - lvl / 2, x + 1, np.maximum(n - x, 1)), 1.0)
            ok = x[(lo_b <= 0.95) & (0.95 <= hi_b)]
            lo, hi = int(ok[0]), int(ok[-1])
            rej = lambda p: float(stats.binom.cdf(lo - 1, n, p) + stats.binom.sf(hi, n, p))  # noqa: E731
            out["coverage"][n] = {"families": m, "accept": [lo, hi], "type_I": rej(0.95),
                                  "power": {str(p): rej(p) for p in (0.90, 0.92, 0.93, 0.94, 0.97)}}
    return out


def uncertainty():
    z = float(stats.norm.ppf(0.975))
    rows = []
    for r in (0.0, 0.25, 0.5, 1.0, 2.0):         # r = B/s
        rows.append({"B_over_s": r, "coverage_bias_at_bound": float(stats.norm.cdf(z + 2 * r) - stats.norm.cdf(-z)),
                     "coverage_no_bias": float(2 * stats.norm.cdf(z + r) - 1),
                     "coverage_if_bound_omitted_bias_at_bound": float(stats.norm.cdf(z - r) - stats.norm.cdf(-z - r)),
                     "coverage_if_rss_combined": float(stats.norm.cdf(math.hypot(z, r) - r) - stats.norm.cdf(-math.hypot(z, r) - r))})
    tur = {}
    for k in (2, 4, 10):                          # U95 = T/k
        u = 1 / (k * z)
        tur[k] = {"P_reported_outside_T_for_true_0p5T": float(stats.norm.sf((1 - 0.5) / u) + stats.norm.cdf((-1 - 0.5) / u)),
                  "P_reported_outside_T_for_true_0p9T": float(stats.norm.sf((1 - 0.9) / u) + stats.norm.cdf((-1 - 0.9) / u)),
                  "P_reported_inside_T_for_true_1p25T": float(stats.norm.cdf((1 - 1.25) / u) - stats.norm.cdf((-1 - 1.25) / u))}
    return {"interval_z_s_plus_B": rows, "test_uncertainty_ratio": tur}


def quantiser(bits, amp, rule="mid-tread", kmax=41):
    th, lv = NL.uniform_quantiser_staircase(2.0 / 2 ** bits, amp, rule)
    b = np.array(NL.staircase_cosine_coefficients(th, lv, amp, kmax))
    ms = NL.staircase_mean_square(th, lv, amp)
    return th, lv, b, ms


def profiles():
    amp = 0.9
    out = {"amplitude": amp, "quantiser_distortion_power_dbc": {}}
    for bits in (7, 8, 9, 11, 12, 13):
        _, _, b, ms = quantiser(bits, amp)
        out["quantiser_distortion_power_dbc"][bits] = 10 * math.log10((ms - b[0] ** 2 - 0.5 * b[1] ** 2) / (0.5 * b[1] ** 2))
    _, _, bt, _ = quantiser(8, amp)
    _, _, br, _ = quantiser(8, amp, "mid-rise")
    out["8bit_mid_tread_vs_mid_rise"] = {"dc_difference": float(br[0] - bt[0]), "max_line_difference": float(np.abs(br - bt).max()),
                                         "fundamental_difference": float(br[1] - bt[1])}
    # separation between declared and nearest alternative, in units of the noise-limited SE of one harmonic line
    line_sigma = lambda snr_db, n: math.sqrt(2 / n) * amp / math.sqrt(2) * 10 ** (-snr_db / 20)  # noqa: E731
    out["line_sigma_re_fullscale"] = {f"N=2^14, SNR {s} dB": line_sigma(s, 2 ** 14) for s in (40, 60, 96)}
    out["required_separation_in_se"] = float(stats.norm.ppf(0.9995) + stats.norm.ppf(0.999))
    return out


def sampled_lines(y, n, c, kmax, fsum=True):
    bins = [(k * c) % n for k in range(kmax + 1)]
    X = C.direct_dft_bins(y, bins)
    return np.array([X[0] / n] + [2 * X[k] / n for k in range(1, kmax + 1)])


def drive(n, c, phi):
    idx = np.arange(n, dtype=np.int64)
    return np.cos(2.0 * np.pi * ((c * idx) % n) / n + phi)


def alias_search():
    rows, worst = [], 0.0
    clips = {"sym 0.5": (0.5, 0.5), "asym (0.6, 0.9)": (0.6, 0.9), "one-sided 0.3": (0.3, math.inf), "sym 0.9": (0.9, 0.9)}
    for name, (cp, cm) in clips.items():
        V = NL.clip_derivative_variation(1.0, cp, cm)
        for n in (256, 1024, 4096, 16384):
            for c in (37, 101, 1001):
                if c >= n:
                    continue
                for phi in (0.0, 1.3):
                    kmax = min(41, n // 2 - 1)
                    b = np.array(NL.clip_cosine_coefficients(1.0, cp, cm, kmax))
                    y = np.minimum(np.maximum(drive(n, c, phi), -cm), cp)
                    cl = sampled_lines(y, n, c, kmax)
                    ref = b * np.exp(1j * phi * np.arange(kmax + 1))
                    al = np.array([NL.kink_trapezoid_error_bound(V, n, k) for k in range(kmax + 1)])
                    r = np.abs(cl - ref) / (al + 1e-13)
                    worst = max(worst, float(r.max()))
                    rows.append({"fixture": name, "N": n, "c": c, "phi": phi, "max_r": float(r.max()), "median_r": float(np.median(r)),
                                 "max_alpha_over_line": float((al[1:] / np.maximum(np.abs(b[1:]), 1e-300)).max()),
                                 "min_alpha_over_line": float((al[1:] / np.maximum(np.abs(b[1:]), 1e-300)).min())})
    q_rows, q_worst = [], 0.0
    amp = 0.9
    for bits in (8, 12):
        th, lv, b, _ = quantiser(bits, amp, kmax=25)
        Vq, sup = NL.staircase_variation(th, lv, amp), max(abs(min(lv)), abs(max(lv)))
        step = 2.0 / 2 ** bits
        for n in (1024, 16384):
            for c in (37, 1001):
                if c >= n:
                    continue
                for phi in (0.3, 1.3):
                    x = amp * drive(n, c, phi)
                    guard = float(np.min(np.abs(x / step - np.floor(x / step) - 0.5)) * step)
                    y = step * np.floor(x / step + 0.5)
                    cl = sampled_lines(y, n, c, 25)
                    ref = b * np.exp(1j * phi * np.arange(26))
                    off = (phi * n / (2 * math.pi)) % 1.0
                    al = np.array([NL.bounded_variation_trapezoid_error_bound(Vq, sup, n, k, off) for k in range(26)])
                    r = np.abs(cl - ref) / (al + 1e-13)
                    q_worst = max(q_worst, float(r.max()))
                    y_rise = step * (np.floor(x / step) + 0.5)
                    d = np.abs(sampled_lines(y_rise, n, c, 25) - cl)
                    q_rows.append({"bits": bits, "N": n, "c": c, "phi": phi, "min_distance_to_threshold": guard, "max_r": float(r.max()),
                                   "alpha_k0": float(al[0]), "alpha_k1": float(al[1]), "alpha_k25": float(al[25]), "max_line": float(np.abs(b[2:]).max()),
                                   "mid_rise_error_over_alpha_max": float((d / al).max()),
                                   "mid_rise_error_detected_by_cross_check": bool(np.any(d > 2 * al))})
    # generator error: clip level off by 1e-6 against the closed-form cross-check at P1
    n, c, phi = 1 << 14, 37, 1.3
    V = NL.clip_derivative_variation(1.0, 0.5, 0.5)
    b = np.array(NL.clip_cosine_coefficients(1.0, 0.5, 0.5, 41))
    y = np.clip(drive(n, c, phi), -0.5 - 1e-6, 0.5 + 1e-6)
    cl = sampled_lines(y, n, c, 41)
    al = np.array([NL.kink_trapezoid_error_bound(V, n, k) for k in range(42)])
    err = np.abs(cl - b * np.exp(1j * phi * np.arange(42)))
    # rounding of the binding reference: folding.dft_line (np.sum) against the exactly rounded sum (math.fsum)
    y = np.minimum(np.maximum(drive(1 << 16, 101, 1.3), -0.9), 0.6)
    ex = sampled_lines(y, 1 << 16, 101, 41)
    f0 = Fraction(101) * FS / (1 << 16)
    dl = np.array([FOLD.dft_line(y, FOLD.zone_fold(k * f0, FS)[0], FS) for k in range(42)])
    sgn = [FOLD.zone_fold(k * f0, FS)[1] for k in range(42)]
    dl = np.array([d if s >= 0 else np.conj(d) for d, s in zip(dl, sgn)])
    return {"clip": {"rows": rows, "worst_r": worst, "R5-ALIAS-a": "HOLDS" if worst <= 1 else "COUNTER-EXAMPLE"},
            "quantiser": {"rows": q_rows, "worst_r": q_worst, "R5-ALIAS-a": "HOLDS" if q_worst <= 1 else "COUNTER-EXAMPLE"},
            "generator_error_clip_level_1e-6": {"max_error_over_alpha": float((err / al).max()), "detected": bool(np.any(err > al))},
            "direct_sum_rounding_N_2^16": {"max_abs_difference_np_sum_vs_fsum_re_c1": float(np.abs(dl - ex).max() / abs(ex[1])),
                                          "a_priori_bound_re_c1": float((2 * math.pi + 3) * np.finfo(float).eps * np.mean(np.abs(y)) * 2 / abs(ex[1])),
                                          "eps": float(np.finfo(float).eps)}}


def c21_identity():
    worst = 0.0
    for om in np.linspace(0.02, 6.2, 310):
        for ns in (7, 100, 4801, 65536):
            n = np.arange(ns)
            s = complex(math.fsum(np.cos(om * n)), math.fsum(np.sin(om * n)))
            integral = (np.exp(1j * om * (ns - 0.5)) - np.exp(-0.5j * om)) / (1j * om)
            model = integral * (om / 2) / math.sin(om / 2)
            end_scale = 1 / (2 * abs(math.sin(om / 2)))
            worst = max(worst, abs(s - model) / end_scale)
    ratio = {str(f): {"phase_error_ns_convention_rad": math.pi * f, "magnitude_factor": (math.pi * f) / math.sin(math.pi * f)}
             for f in (0.01, 0.05, 0.125, 0.25, 0.4, 0.45)}
    return {"max_error_re_end_term": worst, "R5-C21-a": "ESTABLISHED" if worst <= 1e-9 else "REFUTED",
            "R5-C21-b": "NOT RUN (scope narrowed by the coordinator; the first-order chirp correction is a derivation only)",
            "by_normalised_frequency_offset": ratio}


def main():
    res = {"title": "M2.5 round 5: engineering-recommendation numbers and C21 / CQ-R4-2 checks",
           "A8_target": a8_target(), "detection_thresholds": thresholds(), "sample_sizes": sample_sizes(),
           "uncertainty": uncertainty(), "profiles": profiles(), "alias": alias_search(), "C21": c21_identity()}
    path = C.write_result("round5_recommendations", res)
    import json
    slim = dict(res)
    slim["alias"] = {k: ({kk: vv for kk, vv in v.items() if kk != "rows"} if isinstance(v, dict) else v) for k, v in res["alias"].items()}
    print(json.dumps(C.to_jsonable(slim), indent=1))
    al = res["alias"]
    print("clip alpha/line range", min(r["min_alpha_over_line"] for r in al["clip"]["rows"] if r["N"] == 16384),
          max(r["max_alpha_over_line"] for r in al["clip"]["rows"] if r["N"] == 16384))
    for r in al["quantiser"]["rows"]:
        print(r)
    print("wrote", path)


if __name__ == "__main__":
    main()
