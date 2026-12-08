"""M2.5 round 5 (checkpoint 19 section 7): exposure of the statistical mutants M-A6a, M-A6b, M-A8c and M-A8d.

Research script: reference-side PROTOTYPES of the A6 parameter fit and of the A8 detectors (no production code exists
and none is imported). Everything except section 5 is deterministic. Rules: results/research/m2_5/round5_preregistration.md
(committed before this script). Nothing is evaluated against A1-A10 and no reserved root is used.

  1. A6 prototype: weighted least squares of the closed-form clip / tanh lines b_k (k = 0..K) at one level; linearised
     covariance (J' W J)^-1 with the exact line covariance of the coherent rectangular estimator
     (reference/estimators.wls_covariance; reused, not duplicated).
  2. M-A6a (symmetric model forced): pseudo-true parameter, coverage of the true levels, exposure by A6(a) and A6(b).
  3. M-A6b (interval without noise scaling): coverage as a function of the interval scale ratio r; two readings.
  4. A6(b) feasibility: SE of the clip level at SNR 40 dB against the 0.0078 condition of R2-2(j).
  5. R5-MC: the only Monte Carlo (exploratory root 4369278130279365780, n = 4000) checks the linearised SE.
  6. M-A8c (leakage floor ignored): exact leakage bias of an unmodelled non-coherent tone (estimators.wls_bias_matrix)
     against the noise threshold; capture false-claim rate and exposure for stated fixture parameters.
  7. M-A8d (alias floor omitted from the memory phase test): exact sampled-line phase deviation of the aliasing
     asymmetric clip against the phase interval; exposure against SNR and plan.

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round5_mutation_exposure.py
"""
from __future__ import annotations

import hashlib
import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import round4_preregistration_package as R4  # noqa: E402  (read-only: spent and reserved root lists)

import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

from dsp_lab.reference import estimators as EST  # noqa: E402
from dsp_lab.reference import nonlinear as NL  # noqa: E402

LABEL = "DSP-LAB M2.5 round 5 exploratory A6 linearised standard error check (checkpoint 19 section 7)"
ROOT_EXPECTED = 4369278130279365780
ROUND4_SPENT = [6720007954351585845, 6578885290113052349, 7532007681253041688, 7837581508907984706,
                4946591704028248134, 1058174003571135471]          # contracts, round-4 "Seeds"
FS = Fraction(48000)
N1, C1 = 1 << 14, 37
K_CLIP, K_TANH = 41, 31
SNR_DB = 40.0
Z95 = float(stats.norm.ppf(0.975))
Z999 = float(stats.norm.ppf(0.9995))


# ------------------------------------------------------------------------------------------------ seeds
def root_check() -> dict:
    root = int(hashlib.sha256(LABEL.encode()).hexdigest()[:16], 16) % 2 ** 63
    known = set(R4.SPENT_CP18) | set(R4.M24_RESERVED) | set(R4.DOC_ROOTS.values()) | set(ROUND4_SPENT)
    assert root == ROOT_EXPECTED and root not in known
    return {"label": LABEL, "root": root, "collides_with_known_root": root in known, "known_roots_checked": len(known)}


# ------------------------------------------------------------------------------------- A6 prototype (reference side)
def line_variances(n: int, c: int, kmax: int, sigma2: float) -> np.ndarray:
    """Variance of the real (cosine) part of each coherent rectangular line k = 0..kmax (exact; M2.6 reference)."""
    freqs = [k * c * FS / n for k in range(kmax + 1)]
    V = EST.wls_covariance(n, FS, freqs, "rectangular", sigma2)
    layout = EST.coefficient_layout(FS, freqs)
    idx = [i for i, (_line, part) in enumerate(layout) if part in ("a", "dc", "real", "nyquist")]
    if len(idx) != kmax + 1:                       # fall back on the documented layout: first coefficient of each line
        seen, idx = set(), []
        for i, (line, _part) in enumerate(layout):
            if line not in seen:
                seen.add(line)
                idx.append(i)
    return np.array([float(V[i, i]) for i in idx])


def clip_model(theta, kind: str) -> np.ndarray:
    if kind == "symmetric":
        return np.array(NL.clip_cosine_coefficients(1.0, theta[0], theta[0], K_CLIP))
    if kind == "asymmetric":
        return np.array(NL.clip_cosine_coefficients(1.0, theta[0], theta[1], K_CLIP))
    if kind == "one_sided":
        return np.array(NL.clip_cosine_coefficients(1.0, theta[0], math.inf, K_CLIP))
    raise ValueError(kind)


def tanh_model(theta, kind: str) -> np.ndarray:
    bias = theta[1] if kind == "tanh_biased" else 0.0
    b, _rec = NL.tanh_saturation_coefficients(theta[0], 1.0, K_TANH, bias=bias)
    return np.array(b)


def model(theta, kind: str) -> np.ndarray:
    return tanh_model(theta, kind) if kind.startswith("tanh") else clip_model(theta, kind)


def jacobian(theta, kind: str, h: float = 1e-6) -> np.ndarray:
    theta = np.asarray(theta, dtype=float)
    cols = []
    for i in range(theta.size):
        d = np.zeros_like(theta)
        d[i] = h
        cols.append((model(theta + d, kind) - model(theta - d, kind)) / (2 * h))
    return np.stack(cols, axis=1)


def mean_square(theta, kind: str) -> float:
    """Mean square of the noise-free output from the lines (Parseval over k <= K; the tail is < 1e-4 of it)."""
    b = model(theta, kind)
    return float(b[0] ** 2 + 0.5 * np.sum(b[1:] ** 2))


def linearised(theta, kind: str, n: int = N1, c: int = C1, snr_db: float = SNR_DB) -> dict:
    sigma2 = mean_square(theta, kind) * 10 ** (-snr_db / 10)
    var = line_variances(n, c, len(model(theta, kind)) - 1, sigma2)
    J = jacobian(theta, kind)
    cov = np.linalg.inv(J.T @ (J / var[:, None]))
    return {"sigma2": sigma2, "var": var, "J": J, "cov": cov, "se": np.sqrt(np.diag(cov))}


def gauss_newton(y: np.ndarray, start, kind: str, var: np.ndarray, iters: int = 4) -> np.ndarray:
    th = np.asarray(start, dtype=float).copy()
    for _ in range(iters):
        J = jacobian(th, kind)
        r = y - model(th, kind)
        th = th + np.linalg.solve(J.T @ (J / var[:, None]), J.T @ (r / var))
    return th


_REGION: dict = {}


def _region(families: int, n: int) -> tuple[int, int]:
    if (families, n) not in _REGION:
        lvl = 0.05 / families
        x = np.arange(n + 1)
        lo_b = np.where(x > 0, stats.beta.ppf(lvl / 2, np.maximum(x, 1), n - x + 1), 0.0)
        hi_b = np.where(x < n, stats.beta.ppf(1 - lvl / 2, x + 1, np.maximum(n - x, 1)), 1.0)
        ok = x[(lo_b <= 0.95) & (0.95 <= hi_b)]
        _REGION[(families, n)] = (int(ok[0]), int(ok[-1]))
    return _REGION[(families, n)]


def exposure_coverage(cov: float, families: int = 8, n: int = 2000):
    """P(the A6(a) two-sided CP rule at level 1 - 0.05/families rejects) for a true coverage ``cov``."""
    lo, hi = _region(families, n)
    return float(stats.binom.cdf(lo - 1, n, cov) + stats.binom.sf(hi, n, cov)), (lo, hi)


def a6_section() -> dict:
    fams = {"symmetric clip c=0.5": ([0.5], "symmetric"), "asymmetric clip (0.6, 0.9)": ([0.6, 0.9], "asymmetric"),
            "one-sided clip c+=0.3": ([0.3], "one_sided"), "tanh d=2": ([2.0], "tanh"),
            "biased tanh d=2, beta=0.3": ([2.0, 0.3], "tanh_biased"),
            "D-NL-01 actual (0.5, 0.55)": ([0.5, 0.55], "asymmetric"), "D-NL-02 actual c=0.45": ([0.45], "symmetric")}
    out: dict = {"definition": ("single level A = 1, phase 0, plan P1 (N = 2^14, c = 37), lines k = 0..41 (clip) or 0..31 "
                                "(tanh); SNR 40 dB = noise variance 1e-4 x mean square of the noise-free output "
                                "(the pre-registration does not define the SNR reference: stated assumption)"),
                 "families": {}}
    for name, (theta, kind) in fams.items():
        L = linearised(theta, kind)
        out["families"][name] = {"theta": theta, "se": L["se"], "sigma": math.sqrt(L["sigma2"]),
                                 "corr": (float(L["cov"][0, 1] / (L["se"][0] * L["se"][1])) if len(theta) == 2 else None)}
    # ---- A6(b) feasibility (R2-2(j)): SE <= 0.0078 and per-capture exposure of the declared value
    feas = {}
    for name, declared, idx in (("D-NL-01 actual (0.5, 0.55)", 0.5, 1), ("D-NL-02 actual c=0.45", 0.5, 0)):
        theta, kind = fams[name]
        se = float(linearised(theta, kind)["se"][idx])
        delta = abs(theta[idx] - declared)
        p_exp = float(stats.norm.sf(Z999 - delta / se) + stats.norm.cdf(-Z999 - delta / se))
        snr_limit = SNR_DB - 20 * math.log10(0.0078 / se)        # SE scales with sigma
        feas[name] = {"se": se, "delta": delta, "delta_over_se": delta / se, "required_delta_over_se": 6.38,
                      "per_capture_exposure": p_exp, "se_condition_0p0078_met": se <= 0.0078,
                      "snr_db_at_which_se_reaches_0p0078": snr_limit}
    out["A6b_feasibility"] = feas
    # ---- M-A6a: symmetric model forced on the asymmetric class-I family
    th_true, kind = fams["asymmetric clip (0.6, 0.9)"]
    L = linearised(th_true, kind)
    y0 = model(th_true, kind)
    c_star = float(gauss_newton(y0, [0.75], "symmetric", L["var"], iters=30)[0])
    Jm = jacobian([c_star], "symmetric")
    se_claim = float(1 / math.sqrt(Jm[:, 0] @ (Jm[:, 0] / L["var"])))
    a6a = {"pseudo_true_c": c_star, "claimed_se": se_claim, "parameters": {}}
    for nm, tv in (("c_plus", th_true[0]), ("c_minus", th_true[1])):
        d = (tv - c_star) / se_claim
        cov = float(stats.norm.cdf(d + Z95) - stats.norm.cdf(d - Z95))
        ex, region = exposure_coverage(cov)
        a6a["parameters"][nm] = {"bias_in_se": -d, "coverage": cov, "exposure_by_A6a": ex}
    a6a["acceptance_region_n2000_8_families"] = region
    # smallest asymmetry for which A6(a) exposes the mutant with probability >= 0.99 (c+ = 0.6 fixed)
    scan = []
    for dlt in (1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 3e-3, 1e-2):
        tt = [0.6, 0.6 + dlt]
        Ls = linearised(tt, "asymmetric")
        cs = float(gauss_newton(model(tt, "asymmetric"), [0.6 + dlt / 2], "symmetric", Ls["var"], iters=30)[0])
        Jc = jacobian([cs], "symmetric")
        se = float(1 / math.sqrt(Jc[:, 0] @ (Jc[:, 0] / Ls["var"])))
        worst = 0.0
        for tv in tt:
            d = (tv - cs) / se
            worst = max(worst, exposure_coverage(float(stats.norm.cdf(d + Z95) - stats.norm.cdf(d - Z95)))[0])
        scan.append({"asymmetry": dlt, "pseudo_true_c": cs, "se": se, "exposure_best_parameter": worst})
    a6a["asymmetry_scan"] = scan
    # the same mutant on D-NL-01 through A6(b): is the declared 0.5 still excluded? (R2-2(h))
    tt, _ = fams["D-NL-01 actual (0.5, 0.55)"]
    Ld = linearised(tt, "asymmetric")
    cs = float(gauss_newton(model(tt, "asymmetric"), [0.52], "symmetric", Ld["var"], iters=30)[0])
    Jc = jacobian([cs], "symmetric")
    se = float(1 / math.sqrt(Jc[:, 0] @ (Jc[:, 0] / Ld["var"])))
    d = (cs - 0.5) / se
    a6a["D-NL-01_via_A6b"] = {"pseudo_true_c": cs, "claimed_se": se, "declared_minus_fit_in_se": -d,
                              "per_capture_declared_excluded": float(stats.norm.sf(Z999 - d) + stats.norm.cdf(-Z999 - d)),
                              "conclusion": "the forced symmetric fit still excludes the declared value: A6(b) does "
                                            "NOT expose M-A6a (confirms R2-2(h)); A6(a) does"}
    out["M-A6a"] = a6a
    # ---- M-A6b: interval scale ratio r = claimed SE / true SE
    def cov_r(r):
        return float(2 * stats.norm.cdf(Z95 * r) - 1)
    rs = [0.5, 0.8, 0.9, 0.95, 1.0, 1.05, 1.1, 1.25, 2.0]
    table = [{"r": r, "coverage": cov_r(r), "exposure_by_A6a": exposure_coverage(cov_r(r))[0]} for r in rs]
    grid = np.linspace(0.5, 2.0, 3001)
    expo = np.array([exposure_coverage(cov_r(float(r)))[0] for r in grid[::10]])
    g = grid[::10]
    blind = g[expo < 0.99]
    sigma_line = math.sqrt(float(L["var"][1]))
    # reading (i): sigma^2 omitted (unit variance per sample): claimed SE = true SE / sigma
    r_i = 1.0 / math.sqrt(L["sigma2"])
    # reading (ii): all lines given the same variance (the DC line has half the variance of the others): unweighted fit
    J = L["J"]
    A = np.linalg.inv(J.T @ J) @ J.T
    true_cov = A @ np.diag(L["var"]) @ A.T
    claim_cov = L["var"][1] * np.linalg.inv(J.T @ J)
    r_ii = [float(math.sqrt(claim_cov[i, i] / true_cov[i, i])) for i in range(2)]
    out["M-A6b"] = {
        "table": table, "r_band_with_exposure_below_0p99": [float(blind.min()), float(blind.max())],
        "reading_i_sigma2_omitted": {"r": r_i, "coverage": cov_r(r_i), "exposure_by_A6a": exposure_coverage(cov_r(r_i))[0]},
        "reading_ii_equal_line_variance": {"r_c_plus_c_minus": r_ii, "coverage": [cov_r(r) for r in r_ii],
                                           "exposure_by_A6a": [exposure_coverage(cov_r(r))[0] for r in r_ii]},
        "line_sigma": sigma_line,
        "note": "exposure depends only on r (Gaussian linear regime); a mis-scaling inside the band is not exposed "
                "with probability >= 0.99 by A6(a) at n = 2000"}
    return out


def monte_carlo(root: int, n: int = 4000) -> dict:
    theta, kind = [0.6, 0.9], "asymmetric"
    L = linearised(theta, kind)
    y0 = model(theta, kind)
    rng = np.random.default_rng(np.random.SeedSequence(root))
    noise = rng.standard_normal((n, y0.size)) * np.sqrt(L["var"])
    est = np.empty((n, 2))
    for i in range(n):
        est[i] = gauss_newton(y0 + noise[i], theta, kind, L["var"], iters=3)
    s = est.std(axis=0, ddof=1)
    chi = (n - 1) * s ** 2 / L["se"] ** 2
    lo, hi = stats.chi2.ppf(0.005, n - 1), stats.chi2.ppf(0.995, n - 1)
    covered = (np.abs(est - np.array(theta)) <= Z95 * L["se"]).sum(axis=0)
    cp = [(float(stats.beta.ppf(0.005, x, n - x + 1)), float(stats.beta.ppf(0.995, x + 1, n - x))) for x in covered]
    a = bool(np.all((chi >= lo) & (chi <= hi)))
    b = all(lo_ <= 0.95 <= hi_ for lo_, hi_ in cp)
    return {"n": n, "root": root, "empirical_sd": s, "linearised_se": L["se"], "sd_ratio": s / L["se"],
            "sd_ratio_standard_error": 1 / math.sqrt(2 * (n - 1)), "chi2_statistic": chi, "chi2_99_interval": [lo, hi],
            "mean_error_in_se": (est.mean(axis=0) - np.array(theta)) / (L["se"] / math.sqrt(n)),
            "covered": covered, "coverage": covered / n,
            "coverage_standard_error": math.sqrt(0.95 * 0.05 / n), "coverage_cp99": cp,
            "R5-MC-a": "SUPPORTED" if a else "NOT SUPPORTED", "R5-MC-b": "SUPPORTED" if b else "NOT SUPPORTED"}


# ------------------------------------------------------------------------------------------------ A8
def x_min_a8(n: int = 1000) -> int:
    return min(x for x in range(1, n + 1) if stats.beta.ppf(0.05, x, n - x + 1) > 0.01)


def exposure_a8(rate: float, n: int = 1000) -> float:
    return float(stats.binom.sf(x_min_a8(n) - 1, n, min(max(rate, 0.0), 1.0)))


def a8c_section(m_lines: int = 40, alpha_capture: float = 1e-3) -> dict:
    """Leakage control: a tone at bin c + 1/2 (non-coherent, worst case) through a linear gain; the analyser tests the
    harmonic frequencies k f0, k = 2..41 (M = 40). Prototype detectors:
      L1: the harmonic lines are fitted WITHOUT the fundamental in the model (single-line / DFT-style product test):
          the fundamental leaks into every tested line with the exact bias B a (estimators.wls_bias_matrix);
      L2: the fundamental is fitted jointly at its exact frequency: the bias is exactly zero.
    The mutant ignores the leakage floor and applies the noise threshold alone."""
    n, a_line = 1 << 12, alpha_capture / m_lines
    thr = -2.0 * math.log(a_line)                      # chi^2_2 quantile at 1 - a_line
    out = {"model": a8c_section.__doc__, "N": n, "M": m_lines, "alpha_capture": alpha_capture,
           "x_min_of_1000_for_CP_lower_above_1pct": x_min_a8(), "cases": []}
    need = None
    for cbin in (37, 301):
        f0 = Fraction(2 * cbin + 1, 2) * FS / n
        freqs = [k * f0 for k in range(2, 2 + m_lines)]
        assert max(freqs) < FS / 2 or cbin > 40
        freqs = [f for f in freqs if f < FS / 2]
        for w in ("rectangular", "hann"):
            Bm = np.asarray(EST.wls_bias_matrix(n, FS, freqs, w, [f0]), dtype=float)
            bias = Bm @ np.array([1.0, 0.0])                       # unit-amplitude cosine tone
            leak = np.hypot(bias[0::2], bias[1::2])                # leaked amplitude per tested line (re tone)
            V1 = np.asarray(EST.wls_covariance(n, FS, freqs, w, 1.0), dtype=float)
            for snr_db in (40.0, 60.0, 80.0, 100.0, 120.0):
                sigma2 = 0.5 * 10 ** (-snr_db / 10)
                lam = np.array([bias[2 * i:2 * i + 2] @ np.linalg.solve(sigma2 * V1[2 * i:2 * i + 2, 2 * i:2 * i + 2],
                                                                        bias[2 * i:2 * i + 2])
                                for i in range(len(freqs))])
                p = stats.ncx2.sf(thr, 2, np.maximum(lam, 1e-300))
                rate = float(1 - np.prod(1 - p))
                out["cases"].append({"tone_bin": cbin + 0.5, "weights": w, "snr_db": snr_db, "lines_tested": len(freqs),
                                     "max_leak_dbc": float(20 * np.log10(leak.max())),
                                     "max_noncentrality": float(lam.max()),
                                     "capture_false_claim_rate_L1_mutant": rate,
                                     "exposure_L1": exposure_a8(rate)})
    # noncentrality needed on ONE line for exposure >= 0.99
    lo, hi = 0.0, 200.0
    target_rate = next(r for r in np.linspace(0.011, 0.06, 4901) if exposure_a8(float(r)) >= 0.99)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if stats.ncx2.sf(thr, 2, mid) < target_rate:
            lo = mid
        else:
            hi = mid
    need = {"capture_rate_for_exposure_0p99": float(target_rate), "single_line_noncentrality": hi,
            "leak_over_component_sigma": math.sqrt(hi), "threshold_over_component_sigma": math.sqrt(thr)}
    out["exposure_condition"] = need
    out["L2_joint_fit"] = {"bias": 0.0, "capture_false_claim_rate_mutant": 1 - (1 - a_line) ** m_lines,
                           "exposure": exposure_a8(1 - (1 - a_line) ** m_lines),
                           "conclusion": "with the fundamental fitted jointly at its exact frequency the leakage floor "
                                         "is never used: M-A8c is an EQUIVALENT mutant for that analyser and family"}
    return out


def sampled_clip_lines(n: int, c: int, phi: float, cp: float, cm: float, kmax: int) -> np.ndarray:
    idx = np.arange(n, dtype=np.int64)
    x = np.cos(2.0 * np.pi * ((c * idx) % n) / n + phi)
    y = np.minimum(np.maximum(x, -cm), cp)
    bins = [(k * c) % n for k in range(kmax + 1)]
    X = C.direct_dft_bins(y, bins)
    return np.array([X[0] / n] + [2 * X[k] / n for k in range(1, kmax + 1)])


def a8d_section(alpha_capture: float = 1e-3) -> dict:
    """Aliasing asymmetric clip (0.6, 0.9), A = 1, phi = 1.3 rad. Memory phase test (N5.6): dist(psi_k, {0, pi}) against
    z sigma_psi (+ the alias floor in the conforming analyser; omitted by the mutant). delta_k is the exact phase
    deviation of the noise-free sampled lines (direct-sum DFT), i.e. the expectation the test sees."""
    cp, cm, phi, kmax = 0.6, 0.9, 1.3, 41
    b = np.array(NL.clip_cosine_coefficients(1.0, cp, cm, kmax))
    ms = NL.clip_mean_square(1.0, cp, cm)
    V = NL.clip_derivative_variation(1.0, cp, cm)
    out = {"model": a8d_section.__doc__, "plans": {}}
    for name, (n, c) in {"P1 (2^14, 37)": (1 << 14, 37), "P2 (2^16, 101)": (1 << 16, 101), "P3 (2^14, 1001)": (1 << 14, 1001),
                         "small (2^10, 37)": (1 << 10, 37), "small (2^8, 37)": (1 << 8, 37)}.items():
        ks = [k for k in range(2, kmax + 1) if 2 * k < n and abs(b[k]) >= 1e-4 * abs(b[1])]
        cl = sampled_clip_lines(n, c, phi, cp, cm, kmax)
        psi = np.array([C.wrap_pi(np.angle(cl[k]) - k * np.angle(cl[1])) for k in ks])
        delta = np.minimum(np.abs(psi), np.pi - np.abs(psi))
        alias = np.array([NL.kink_trapezoid_error_bound(V, n, k) for k in range(kmax + 1) if 2 * k < n])
        floor = np.array([alias[k] / abs(b[k]) + k * alias[1] / abs(b[1]) for k in ks])
        z = float(stats.norm.ppf(1 - alpha_capture / len(ks) / 2))
        rows, snr_ok = [], None
        for snr_db in (40, 60, 80, 100, 120, 140, 160):
            s2 = 2 * ms * 10 ** (-snr_db / 10) / n                       # per-component line variance
            sig = np.sqrt(np.array([s2 / b[k] ** 2 + k * k * s2 / b[1] ** 2 for k in ks]))
            p_mut = stats.norm.sf(z - delta / sig) + stats.norm.cdf(-z - delta / sig)
            p_conf = stats.norm.sf(z + (floor - delta) / sig) + stats.norm.cdf(-z - (floor + delta) / sig)
            rate_m, rate_c = float(1 - np.prod(1 - p_mut)), float(1 - np.prod(1 - p_conf))
            rows.append({"snr_db": snr_db, "max_delta_over_sigma_psi": float((delta / sig).max()),
                         "mutant_capture_rate": rate_m, "mutant_exposure": exposure_a8(rate_m),
                         "conforming_capture_rate": rate_c})
            if snr_ok is None and exposure_a8(rate_m) >= 0.99:
                snr_ok = snr_db
        out["plans"][name] = {"lines_tested": len(ks), "z": z, "max_delta_rad": float(delta.max()),
                              "max_alias_floor_rad": float(floor.max()),
                              "delta_within_floor": bool(np.all(delta <= floor)),
                              "lowest_tabulated_snr_db_with_exposure_0p99": snr_ok, "by_snr": rows}
    return out


def main() -> None:
    res = {"title": "M2.5 round 5: exposure of M-A6a, M-A6b, M-A8c, M-A8d (prototype estimators; exploratory)",
           "rules": "results/research/m2_5/round5_preregistration.md",
           "root": root_check()}
    res["A6"] = a6_section()
    res["R5-MC"] = monte_carlo(res["root"]["root"])
    res["M-A8c"] = a8c_section()
    res["M-A8d"] = a8d_section()
    path = C.write_result("round5_mutation_exposure", res)
    a6 = res["A6"]
    print("SE:", {k: [float(x) for x in v["se"]] for k, v in a6["families"].items()})
    print("A6b feasibility:", a6["A6b_feasibility"])
    print("M-A6a:", {k: v for k, v in a6["M-A6a"].items() if k != "asymmetry_scan"})
    print("M-A6a scan:", [(s["asymmetry"], round(s["exposure_best_parameter"], 4)) for s in a6["M-A6a"]["asymmetry_scan"]])
    print("M-A6b:", a6["M-A6b"])
    print("MC:", res["R5-MC"])
    for cse in res["M-A8c"]["cases"]:
        print("A8c", cse)
    print("A8c cond", res["M-A8c"]["exposure_condition"], res["M-A8c"]["L2_joint_fit"]["exposure"])
    for nm, pl in res["M-A8d"]["plans"].items():
        print("A8d", nm, pl["lines_tested"], pl["max_delta_rad"], pl["max_alias_floor_rad"], pl["delta_within_floor"],
              pl["lowest_tabulated_snr_db_with_exposure_0p99"],
              [(r["snr_db"], round(r["mutant_capture_rate"], 5), round(r["conforming_capture_rate"], 6)) for r in pl["by_snr"]])
    print("wrote", path)


if __name__ == "__main__":
    main()
