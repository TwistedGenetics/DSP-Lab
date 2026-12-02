#!/usr/bin/env python3
"""M2.4 round 4: design calculations for the AC-RS-1...14 pre-registration package (checkpoint 18 section 4).

Design only. Nothing here evaluates a production converter, runs a calibration or held-out population, or draws a
random number. It computes, for docs/M2_4_PREREGISTRATION.md revision 2:
  S1  sample sizes and power of the stochastic criteria (AC-RS-7, AC-RS-8), exact binomial; the detection Pd under
      the C19 F(2, nu) statistic against the round-3 chi-square (Marcum Q) value; minimum detectable effects at
      power 0.8; family-wise operating characteristics;
  S2  the minimum detectable effect (MDE) of the deterministic per-line criterion (AC-RS-2) on the round-3
      validation templates, and the number of reference_limited lines under the round-3 decision of the
      integration authority (eps_abs = line scale x the reference's own bound) - from PREDICTIONS ONLY (no device
      output is computed);
  S3  certification (conditioning) of the AC-RS-5 fixture ranges: every grid point of LAB-RS-010/011/012 evaluated
      by the guarded references; a raise would make the fixture range inadmissible;
  S4  seed roots: re-check of the five round-3 calibration roots and one new development root against the full
      spent list and the reserved M2.5 roots;
  S5  mutation coverage map: every (criterion, mutant, test) entry is checked to exist in the test sources (AST);
  S6  reference independence: the import graph of every reference module named as an expected-value source;
  S7  provenance: SHA-256 of every earlier result file against its committed blob, before and after the run.
Claims and tolerances are declared below before the first run.

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round4_preregistration_package.py
"""
from __future__ import annotations

import ast
import hashlib
import math
import subprocess
import sys
import time
from fractions import Fraction
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
import numpy as np
from scipy import stats

sys.path.insert(0, str(C.ROOT / "tests" / "analytic"))
import test_reference_kernels_validation as V  # noqa: E402  (fixture definitions and predictions only)

from dsp_lab.reference import folding as FOLD  # noqa: E402
from dsp_lab.reference import kernels as K  # noqa: E402
from dsp_lab.reference import multirate as MR  # noqa: E402
from dsp_lab.reference.convergence import ReferenceNotConverged  # noqa: E402

# ------------------------------------------------------------------ declared design constants (round 3, unchanged)
ALPHA = 0.05
FAMILIES_FP = 6
P0_FP = 0.01
N_FP = 2000
N_COV = 2000
COVERAGE_NOMINAL = 0.95
COVERAGE_BAND = 0.99
N_DET = 2000
PD_BAND = 0.999
P_FA = 1e-3
SNRS_DB = (6.0, 9.0, 12.0, 15.0)
NU_DET = (50, 100, 1000, 10000)         # degrees of freedom of sigma-hat (C19); infinity = known sigma (round 3)
EPS_REL = 1e-9                          # AC-RS-2 (round 3)
TARGET_POWER = 0.8

# ------------------------------------------------------------------ seeds
SPENT_ROOTS = {
    2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
    424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
    1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
    1309319215251134699, 569177142998195345, 3476959494557341653,
}
RESERVED_M2_5 = {  # docs/M2_5_PREREGISTRATION.md section 5 (calibration and held-out, A3-A9)
    1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
    491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
    7232007805453073452, 6276149275515170723,
}
ROUND3_CALIBRATION = {
    "negative-controls": 837007940343446286, "line-coverage": 5275324496601373807,
    "detection": 4867512506078119994, "latency-coverage": 4394108686856909906,
    "ripple-coverage": 8456843351981038264,
}
DEVELOPMENT_LABEL = "DSP-LAB M2.4 pre-registration revision 2 development unit-tests"

# ------------------------------------------------------------------ mutation coverage map (criterion -> mutant -> test)
KT = "tests/analytic/test_reference_kernels.py"
KC = "tests/analytic/test_reference_kernels_conditioning.py"
KV = "tests/analytic/test_reference_kernels_validation.py"
MT = "tests/analytic/test_reference_multirate.py"
M4 = "tests/analytic/test_reference_multirate_round4.py"
FX = "tests/analytic/test_m2_4_mock_converter_fixtures.py"
MUTATION_MAP: list[tuple[str, str, str, str]] = [
    ("AC-RS-2", "wrong image index (cyclic)", KV, "test_mutation_is_rejected_by_the_per_line_criterion"),
    ("AC-RS-2", "mirrored image index", KV, "test_mirrored_image_index_needs_the_per_line_criterion"),
    ("AC-RS-2", "missing 1/L", KV, "test_mutation_is_rejected_by_the_per_line_criterion"),
    ("AC-RS-2", "missing conjugation", KV, "test_mutation_is_rejected_by_the_per_line_criterion"),
    ("AC-RS-2", "image-component mutants of lm_image_components", KT, "test_mutation_lm_components_is_detected"),
    ("AC-RS-2", "unfolded bin c + iLu; dropped conjugation flag", MT, "test_mutation_tone_output_bins_are_detected"),
    ("AC-RS-2", "equivalent mutants identified (L = 1; L = M = 1)", KV,
     "test_equivalent_mutants_are_identified_not_counted"),
    ("AC-RS-2", "float-evaluated per-line decision", M4, "test_mutant_float_decision_is_exposed"),
    ("AC-RS-2", "relative-only tolerance", M4, "test_mutant_relative_only_tolerance_is_exposed"),
    ("AC-RS-2", "reference_limited counted as pass", M4, "test_mutant_reference_limited_counted_as_pass_is_exposed"),
    ("AC-RS-2", "limitation judged on total eps_abs", M4,
     "test_mutant_limitation_judged_on_total_eps_abs_is_exposed"),
    ("AC-RS-3", "k0 L with the wrong sign", MT, "test_mutation_prototype_index_sign_is_detected"),
    ("AC-RS-3", "spacing S != 1 (mod M); spacing too short", MT,
     "test_mutation_spacing_not_one_mod_m_or_too_short_is_detected"),
    ("AC-RS-3", "branches in the wrong order (N03 template)", FX, "test_n03_branch_order_defect_is_rejected_per_line"),
    ("AC-RS-4", "grid maximum only; remainder omitted; Bernstein degree omitted", KT,
     "test_mutation_certified_bound_is_detected"),
    ("AC-RS-5", "Thiran sign, D offset, missing conjugation", KT, "test_mutation_thiran_is_detected"),
    ("AC-RS-5", "Lagrange centre origin, sign in product", KT, "test_mutation_lagrange_is_detected"),
    ("AC-RS-5", "Farrow monomial variable, one coefficient x (1 + 1e-6)", KT, "test_mutation_farrow_is_detected"),
    ("AC-RS-5", "round-trip rule without the single-tap exception", MT,
     "test_mutation_round_trip_rule_without_single_tap_exception_is_detected"),
    ("AC-RS-5", "round-trip taps sampled at mL + 1", MT, "test_mutation_round_trip_sampling_phase_is_detected"),
    ("AC-RS-5", "float Thiran DC formula", KC, "test_mutation_thiran_float_dc_formula_is_detected"),
    ("AC-RS-5", "Thiran guard disabled", KC, "test_mutation_thiran_guard_is_load_bearing"),
    ("AC-RS-5", "Lagrange guard disabled", KC, "test_mutation_lagrange_guard_is_load_bearing"),
    ("AC-RS-5", "Farrow fallback disabled", KC, "test_mutation_farrow_without_fallback_is_uncertified"),
    ("AC-RS-5", "latency in output samples where input samples are meant", MT,
     "test_latency_against_measured_line_phase"),
    ("AC-RS-6", "N07 Thiran D < N - 1 (exact criterion vs Schur-Cohn)", M4,
     "test_thiran_criterion_is_exact_at_the_ac_rs_5_and_n07_fixtures"),
    ("AC-RS-9", "power sum instead of coherent sum (collision)", MT, "test_plan_collisions_finding_f_lm_1"),
    ("AC-RS-1", "sin(pi x) without exact reduction", KT, "test_mutation_sinpi_without_reduction_is_detected"),
    ("AC-RS-1", "FIR without exact phase reduction", KT, "test_mutation_fir_without_exact_reduction_is_detected"),
    ("AC-RS-1", "Keys kernel mutants", KT, "test_mutation_keys_is_detected"),
    ("AC-RS-1", "relative-only tolerance near a Keys zero", KC,
     "test_mutation_relative_only_tolerance_fails_near_a_keys_zero"),
]

# ------------------------------------------------------------------ declared tolerances of the claims
TOL = {
    "PK-FP": 0.05,      # family-wise size of AC-RS-7 at the boundary p = 0.01 must be <= alpha
    "PK-COV": 0.80,     # power of each coverage family against 0.93 must be >= 0.8
    "PK-DET": 0.80,     # power of each detection SNR (6, 9 dB) against Pd - 0.05 must be >= 0.8, at every nu
    "PK-MDE": 1e-8,     # AC-RS-2 exposes with certainty any change of an intended (largest) line >= 1e-8 relative
    "PK-COND": 0,       # ReferenceNotConverged raises on the AC-RS-5 fixture grids
    "PK-SEED": 0,       # collisions of the M2.4 roots with spent or reserved roots
    "PK-MUT": 0,        # mutation-map entries whose test is missing
    "PK-IND": 0,        # forbidden imports in the expected-value reference modules
    "PK-PROV": 0,       # earlier result files that differ from their committed blobs
}


def root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % (1 << 63)


# ================================================================== S1 power

def cp_upper(k: int, n: int, alpha: float) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(1 - alpha, k + 1, n - k))


def max_passing_count(n: int, alpha: float, p0: float) -> int:
    k = -1
    while cp_upper(k + 1, n, alpha) < p0:
        k += 1
    return k


def _bisect(fun, lo: float, hi: float, target: float) -> float:
    """fun monotone on [lo, hi]; returns x with fun(x) = target (60 halvings)."""
    flo = fun(lo) - target
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if (fun(mid) - target) * flo > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def s1_power() -> dict[str, Any]:
    a_f = ALPHA / FAMILIES_FP
    k = max_passing_count(N_FP, a_f, P0_FP)
    size = float(stats.binom.cdf(k, N_FP, P0_FP))
    power = {f"{p}": float(stats.binom.cdf(k, N_FP, p)) for p in (0.001, 0.002, 0.003, 0.004, 0.005)}
    p80 = _bisect(lambda p: float(stats.binom.cdf(k, N_FP, p)), 1e-6, P0_FP, TARGET_POWER)
    fp = {"n_per_family": N_FP, "families": FAMILIES_FP, "alpha_per_family": a_f, "pass_iff_count_le": k,
          "cp_upper_at_threshold": cp_upper(k, N_FP, a_f), "size_per_family_at_p0": size,
          "familywise_size_bound_at_p0": FAMILIES_FP * size,
          "familywise_size_exact_independent_at_p0": 1 - (1 - size) ** FAMILIES_FP,
          "power_per_family": power, "true_rate_with_power_0.8": p80,
          "probability_all_six_pass_at_0.001": power["0.001"] ** FAMILIES_FP,
          "probability_all_six_pass_at_0.003": power["0.003"] ** FAMILIES_FP,
          "trial_unit": "one capture; Bernoulli(at least one trusted false report); captures independent "
                        "(SeedSequence spawn)"}

    lo = int(stats.binom.ppf((1 - COVERAGE_BAND) / 2, N_COV, COVERAGE_NOMINAL))
    hi = int(stats.binom.isf((1 - COVERAGE_BAND) / 2, N_COV, COVERAGE_NOMINAL))

    def rej(p: float) -> float:
        return 1 - float(stats.binom.cdf(hi, N_COV, p) - stats.binom.cdf(lo - 1, N_COV, p))
    inside = 1 - rej(COVERAGE_NOMINAL)
    cov = {"n_per_family": N_COV, "band": [lo, hi], "probability_inside_at_0.95": inside,
           "probability_all_three_inside_at_0.95": inside ** 3,
           "P_reject": {f"{p}": rej(p) for p in (0.92, 0.93, 0.94, 0.96, 0.97, 0.98)},
           "coverage_with_power_0.8_low": _bisect(rej, 0.85, COVERAGE_NOMINAL, TARGET_POWER),
           "coverage_with_power_0.8_high": _bisect(rej, COVERAGE_NOMINAL, 0.999, TARGET_POWER),
           "trial_unit": "one capture, one pre-designated quantity per family: the joint F(2, nu) 95 % region of "
                         "the designated line (C19) for line coverage; the latency interval; the ripple interval"}

    det_rows = []
    chi_thr = -2.0 * math.log(P_FA)
    for snr_db in SNRS_DB:
        lam = 2.0 * 10 ** (snr_db / 10)
        variants = [("inf", float(stats.ncx2.sf(chi_thr, 2, lam)))]
        for nu in NU_DET:
            f_thr = float(stats.f.isf(P_FA, 2, nu))
            variants.append((str(nu), float(stats.ncf.sf(f_thr, 2, nu, lam))))
        for nu, pd in variants:
            blo = int(stats.binom.ppf((1 - PD_BAND) / 2, N_DET, pd))
            bhi = int(stats.binom.isf((1 - PD_BAND) / 2, N_DET, pd))

            def drej(p: float, blo=blo, bhi=bhi) -> float:
                p = min(max(p, 1e-12), 1 - 1e-12)
                return 1 - float(stats.binom.cdf(bhi, N_DET, p) - stats.binom.cdf(blo - 1, N_DET, p))
            det_rows.append({"snr_db": snr_db, "noncentrality": lam, "nu": nu, "Pd_theory": pd, "band": [blo, bhi],
                             "P_reject_if_Pd_minus_0.05": drej(pd - 0.05),
                             "P_reject_if_Pd_minus_0.03": drej(pd - 0.03),
                             "P_reject_if_Pd_plus_0.03": drej(pd + 0.03)})
    shift = {}
    for snr_db in SNRS_DB:
        inf = next(r for r in det_rows if r["snr_db"] == snr_db and r["nu"] == "inf")
        shift[str(snr_db)] = {r["nu"]: r["Pd_theory"] - inf["Pd_theory"] for r in det_rows
                              if r["snr_db"] == snr_db and r["nu"] != "inf"}
        # is the chi-square band wrong for the F statistic? (fraction of the F-statistic mass outside the chi band)
        for r in det_rows:
            if r["snr_db"] == snr_db and r["nu"] != "inf":
                lo_b, hi_b = inf["band"]
                p = r["Pd_theory"]
                r["P_outside_chi_square_band_if_true_Pd_is_this"] = 1 - float(
                    stats.binom.cdf(hi_b, N_DET, p) - stats.binom.cdf(lo_b - 1, N_DET, p))
    det = {"n_per_snr": N_DET, "P_FA_per_line": P_FA, "band_level": PD_BAND, "rows": det_rows,
           "Pd_shift_F_minus_chi_square": shift,
           "statistic": "T = theta_hat' Sigma_hat^-1 theta_hat / 2 ~ F(2, nu; lambda), lambda = 2 SNR; nu = inf is "
                        "the round-3 chi-square (Marcum Q) value",
           "trial_unit": "one capture, one designated line per capture"}
    return {"false_reports": fp, "coverage": cov, "detection": det}


# ================================================================== S2 AC-RS-2 MDE and reference_limited lines

def s2_mde() -> dict[str, Any]:
    cases = []
    for case in V.CASES:
        bound = K.fir_response_error_bound(case.taps)
        eps_ref: dict[Fraction, float] = {}
        comps_all = []
        for c, a, phi in case.tones:
            cs = K.lm_image_components(Fraction(c, case.n_in) * V.FS_IN, V.FS_IN, case.L, case.M, case.taps,
                                       j0=case.j0, amplitude=a, phase_rad=phi)
            for comp in cs.components:
                fa, _, _ = FOLD.zone_fold(comp.frequency_hz, case.fs_out)
                eps_ref[fa] = eps_ref.get(fa, 0.0) + (abs(a) / case.L) * bound   # the reference's own bound (decision)
                comps_all.append((comp.frequency_hz, complex(comp.amplitude), comp.index))
        pred = V.fold_brute(comps_all, case.fs_out, case.n_out)
        eps_total = V.eps_abs(case)
        rows = []
        for f, cp in pred.items():
            e_ref = eps_ref.get(f, 0.0)
            chk = MR.per_line_check(cp, cp, eps_rel=EPS_REL, eps_abs_reference=e_ref,
                                    eps_abs_measurement=max(eps_total - e_ref, 0.0))
            mde = EPS_REL + eps_total / abs(cp) if cp != 0 else math.inf
            rows.append({"f_hz": f, "abs_c": abs(cp), "eps_ref": e_ref, "reference_limited": chk["reference_limited"],
                         "mde_relative": mde})
        mags = [r["abs_c"] for r in rows if r["abs_c"] > 0]
        cases.append({"case": case.name, "L_over_M": f"{case.L}/{case.M}", "lines": len(rows),
                      "reference_limited_lines": sum(r["reference_limited"] for r in rows),
                      "certified_lines": sum(not r["reference_limited"] for r in rows),
                      "eps_abs_total": eps_total, "eps_ref_max": max(eps_ref.values()),
                      "max_abs_c": max(mags), "min_abs_c": min(mags),
                      "mde_relative_at_largest_line": min(r["mde_relative"] for r in rows),
                      "mde_relative_at_smallest_line": max(r["mde_relative"] for r in rows if r["abs_c"] > 0),
                      "smallest_certifiable_abs_c": max(eps_ref.values()) / EPS_REL})
    return {"eps_rel": EPS_REL, "cases": cases,
            "rule": "reference_limited iff eps_ref > eps_rel |c_pred| (decided exactly by multirate.per_line_check); "
                    "eps_ref = sum over the line's components of (|A_t|/L) fir_response_error_bound(h) (no margin: the "
                    "margin belongs to the tolerance, not to the classification); MDE = "
                    "smallest relative change of one line that the per-line criterion exposes with certainty: "
                    "eps_rel + eps_abs/|c|",
            "smallest_round3_mutant_excess": 1.4e5,
            "note": "predictions only; no device output is computed here"}


# ================================================================== S3 certification of the AC-RS-5 fixture ranges

def s3_conditioning() -> dict[str, Any]:
    nu = np.concatenate([[0.0, 1e-6, 1e-3], np.linspace(0.01, 0.5, 30)])
    out: dict[str, Any] = {"nu_grid_points": int(nu.size)}
    lag = {"raises": 0, "points": 0, "max_bound": 0.0}
    for N in range(1, 8):
        for D in np.linspace(0.0, float(N), 4 * N + 1):
            lag["points"] += 1
            try:
                K.lagrange_fd_response(N, float(D), nu)
                lag["max_bound"] = max(lag["max_bound"], K.lagrange_fd_response_error_bound(N, float(D)))
            except ReferenceNotConverged:
                lag["raises"] += 1
    out["LAB-RS-010 Lagrange N=1..7, D in [0, N] (step 1/4)"] = lag
    th = {"raises": 0, "points": 0, "max_relative_bound_phase": 0.0, "max_relative_bound_group": 0.0,
          "max_response_bound": 0.0}
    for N in range(1, 7):
        for D in np.concatenate([[N - 1 + 1e-3], np.linspace(N - 1 + 0.125, N + 2, 24)]):
            th["points"] += 1
            try:
                tp, bp = K.thiran_phase_delay(N, float(D), nu, return_bound=True)
                tg, bg = K.thiran_group_delay(N, float(D), nu, return_bound=True)
                _, br = K.thiran_response(N, float(D), nu, return_bound=True)
                th["max_relative_bound_phase"] = max(th["max_relative_bound_phase"],
                                                     float(np.max(np.asarray(bp) / np.abs(tp))))
                th["max_relative_bound_group"] = max(th["max_relative_bound_group"],
                                                     float(np.max(np.asarray(bg) / np.abs(tg))))
                th["max_response_bound"] = max(th["max_response_bound"], float(np.max(br)))
            except ReferenceNotConverged:
                th["raises"] += 1
    out["LAB-RS-011 Thiran N=1..6, D in [N-1+1e-3, N+2]"] = th
    fa = {"raises": 0, "max_relative_bound": 0.0}
    k = np.arange(256)
    x = np.cos(2 * np.pi * ((7 * k) % 256) / 256) + 0.5 * np.cos(2 * np.pi * ((31 * k) % 256) / 256 + 0.3)
    for N in (3, 5):
        d = (np.mod(k * 0.6180339887498949, 1.0) * N)            # Weyl sequence over [0, N): D changes every sample
        try:
            _, b = K.farrow_lagrange_filter(x, d, N, return_bound=True)
            fa["max_relative_bound"] = max(fa["max_relative_bound"], float(np.max(b) / np.max(np.abs(x))))
        except ReferenceNotConverged:
            fa["raises"] += 1
    out["LAB-RS-012 Farrow N=3,5, D in [0, N) every sample"] = fa
    fir = {}
    for n in (129, 1281, 2561):
        g = K._gamma(n + 8)
        fir[str(n)] = {"gamma_len_plus_8": g, "certified_relative_to_sum_abs_h": g <= K.GUARD_RELATIVE_ACCURACY}
    out["fir_response lengths (LAB-RS-003, template, LAB-RS-005)"] = fir
    out["total_raises"] = lag["raises"] + th["raises"] + fa["raises"]
    out["GUARD_RELATIVE_ACCURACY"] = K.GUARD_RELATIVE_ACCURACY
    return out


# ================================================================== S4 seeds

def s4_seeds() -> dict[str, Any]:
    rows = {}
    for fam, r in ROUND3_CALIBRATION.items():
        label = f"DSP-LAB M2.4 pre-registration v1 calibration {fam}"
        rows[fam] = {"label": label, "root": root(label), "matches_round3": root(label) == r}
    dev = root(DEVELOPMENT_LABEL)
    rows["development"] = {"label": DEVELOPMENT_LABEL, "root": dev, "use": "production unit tests and debugging "
                           "only; never evidence for any AC-RS criterion"}
    ours = [v["root"] for v in rows.values()]
    collisions = [r for r in ours if r in SPENT_ROOTS or r in RESERVED_M2_5]
    return {"roots": rows, "distinct": len(set(ours)) == len(ours), "collisions": collisions,
            "spent_checked": sorted(SPENT_ROOTS), "reserved_m2_5_checked": sorted(RESERVED_M2_5),
            "held_out_label_template": "DSP-LAB M2.4 held-out <family> <freeze commit, 40 hex digits>",
            "stream_rule": "SeedSequence(root).spawn(F)[f].spawn(n)[i] for family f (fixed order) and capture i"}


# ================================================================== S5 mutation map, S6 independence, S7 provenance

def _test_names(path: str) -> set[str]:
    tree = ast.parse((C.ROOT / path).read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}


def s5_mutations() -> dict[str, Any]:
    cache: dict[str, set[str]] = {}
    rows, missing = [], 0
    for crit, mutant, path, test in MUTATION_MAP:
        names = cache.setdefault(path, _test_names(path))
        ok = test in names
        missing += not ok
        rows.append({"criterion": crit, "mutant": mutant, "test": f"{path}::{test}", "exists": ok})
    return {"entries": rows, "missing": missing}


def _imports(path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return sorted(set(names))


def s6_independence() -> dict[str, Any]:
    ref = C.ROOT / "src" / "dsp_lab" / "reference"
    out, bad = {}, 0
    for name in ("kernels", "multirate", "folding", "convergence"):
        imps = _imports(ref / f"{name}.py")
        forbidden = [i for i in imps if i.startswith(("dsp_lab.analysis", "dsp_lab.runner", "dsp_lab.signals",
                                                      "scipy"))]
        bad += len(forbidden)
        out[f"reference/{name}.py"] = {"imports": imps, "forbidden": forbidden}
    fx = _imports(C.ROOT / "tests" / "analytic" / "m2_4_mock_converters.py")
    out["tests/analytic/m2_4_mock_converters.py"] = {"imports": fx}
    out["analysis/resampling.py exists"] = (C.ROOT / "src" / "dsp_lab" / "analysis" / "resampling.py").exists()
    out["signals/resamplers.py exists"] = (C.ROOT / "src" / "dsp_lab" / "signals" / "resamplers.py").exists()
    return {"modules": out, "forbidden_imports": bad}


def _earlier_results() -> dict[str, str]:
    files = sorted(p for p in C.RESULTS.glob("*.json") if p.name != "round4_preregistration_package.json")
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def _committed(name: str) -> str | None:
    try:
        blob = subprocess.run(["git", "-C", str(C.ROOT), "show", f"HEAD:results/research/m2_4/{name}"],
                              capture_output=True, check=True).stdout
    except subprocess.CalledProcessError:
        return None
    return hashlib.sha256(blob).hexdigest()


def main() -> None:
    t0 = time.perf_counter()
    before = _earlier_results()
    payload: dict[str, Any] = {"purpose": __doc__.splitlines()[0], "declared_tolerances": TOL}
    payload["S1_power"] = s1_power()
    payload["S2_ac_rs_2_mde"] = s2_mde()
    payload["S3_conditioning"] = s3_conditioning()
    payload["S4_seeds"] = s4_seeds()
    payload["S5_mutation_map"] = s5_mutations()
    payload["S6_independence"] = s6_independence()
    after = _earlier_results()
    changed = [n for n in before if before[n] != after.get(n) or _committed(n) != before[n]]
    payload["S7_provenance"] = {"earlier_results_sha256": before, "changed_or_uncommitted": changed}

    fp, cov, det = (payload["S1_power"][k] for k in ("false_reports", "coverage", "detection"))
    weak = [r for r in det["rows"] if r["snr_db"] in (6.0, 9.0)]
    mde = payload["S2_ac_rs_2_mde"]
    claims = [
        C.claim("PK-FP", "AC-RS-7 family-wise size at p = 0.01 (Bonferroni bound) <= alpha", "6 x size",
                fp["familywise_size_bound_at_p0"], TOL["PK-FP"]),
        C.claim("PK-COV", "AC-RS-8 coverage power against 0.93 >= 0.8", "P(reject | 0.93)",
                cov["P_reject"]["0.93"], TOL["PK-COV"], le=False),
        C.claim("PK-DET", "AC-RS-8 detection power against Pd - 0.05 >= 0.8 at 6 and 9 dB for every nu",
                "min P(reject | Pd - 0.05)", min(r["P_reject_if_Pd_minus_0.05"] for r in weak), TOL["PK-DET"],
                le=False),
        C.claim("PK-MDE", "AC-RS-2 exposes any change of the largest line of every template by >= 1e-8 relative",
                "max MDE at the largest line", max(c["mde_relative_at_largest_line"] for c in mde["cases"]),
                TOL["PK-MDE"]),
        C.claim("PK-COND", "AC-RS-5 fixture grids certified (no ReferenceNotConverged)", "raises",
                payload["S3_conditioning"]["total_raises"], TOL["PK-COND"]),
        C.claim("PK-SEED", "M2.4 roots distinct and not spent or reserved elsewhere", "collisions",
                len(payload["S4_seeds"]["collisions"]) + (not payload["S4_seeds"]["distinct"]), TOL["PK-SEED"]),
        C.claim("PK-MUT", "every mutation-map test exists", "missing", payload["S5_mutation_map"]["missing"],
                TOL["PK-MUT"]),
        C.claim("PK-IND", "expected-value references import no analyser, runner, signals or SciPy",
                "forbidden imports", payload["S6_independence"]["forbidden_imports"], TOL["PK-IND"]),
        C.claim("PK-PROV", "earlier result files equal their committed blobs before and after", "changed",
                len(changed), TOL["PK-PROV"]),
    ]
    payload["claims"] = claims
    payload["status"] = "design calculation only; nothing evaluated against AC-RS criteria; no random numbers drawn"
    payload["provenance"] = C.provenance("round4_preregistration_package.py", t0)
    path = C.write_result("round4_preregistration_package", payload)
    C.summarise("round4_preregistration_package", claims)
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
