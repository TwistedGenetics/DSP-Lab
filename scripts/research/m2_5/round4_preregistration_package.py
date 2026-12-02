#!/usr/bin/env python3
"""M2.5 round 4: numbers for the A1-A10 pre-registration package, Revision 2 (checkpoint 18 section 5).

Extends ``round3_preregistration_numbers.py`` (whose result file stays byte-identical) with every item the review
package needs per criterion, computed reproducibly:

  1. seed roots: the twelve reserved round-3 roots re-derived from their labels and checked against the full spent
     list of checkpoint 18 and the reserved M2.4 calibration roots; no new root is derived or spent;
  2. statistical design (exact binomial, Clopper-Pearson): acceptance regions, per-family type-I error, power against
     stated alternatives, and the probability that a conforming analyser passes ALL families of a criterion;
     the A3(b) bias t-test (exact Student t); the redefined A3(c) null-validity test; A6(b) the required CI scale;
  3. deterministic sample sizes: the exact fixture grid of Revision 2 (captures and lines per criterion);
  4. mutation coverage of the deterministic criteria: for each mutant, its effect on the exact reference lines of the
     grid divided by the per-line tolerance (margin), and the number of exposing lines;
  5. statistical mutants: exposure probability under stated analytic models;
  6. reference independence: a static import scan of the reference modules each criterion uses.
No random numbers are drawn and nothing is evaluated against an analyser or a device (no production code exists).
SciPy is used for distributions here (research script), never inside a reference.

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round4_preregistration_package.py
"""
from __future__ import annotations

import ast
import hashlib
import math
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402
import round3_preregistration_numbers as R3N  # noqa: E402  (read-only: plan functions and the round-3 label)

from scipy import stats  # noqa: E402

from dsp_lab.reference import folding as FOLD  # noqa: E402
from dsp_lab.reference import nonlinear as NL  # noqa: E402

# ----------------------------------------------------------------------------------------------------- 1. roots
SPENT_CP18 = [2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390,
              2026120408, 424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
              1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
              1309319215251134699, 569177142998195345, 3476959494557341653]
M24_RESERVED = [837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906,
                8456843351981038264]
DOC_ROOTS = {"A3 calibration": 1237220207295204858, "A3 held-out": 1371141928125753100,
             "A4 calibration": 3639307289535041094, "A4 held-out": 3908729496994581303,
             "A5 calibration": 705931587789708071, "A5 held-out": 491674386282860425,
             "A6 calibration": 6946862995386537270, "A6 held-out": 3292170249665418337,
             "A8 calibration": 752266532224825752, "A8 held-out": 2183645625617922479,
             "A9 calibration": 7232007805453073452, "A9 held-out": 6276149275515170723}


def roots_check() -> dict:
    derived = {}
    for key, value in DOC_ROOTS.items():
        crit, phase = key.split(" ", 1)
        label = R3N.LABEL.format(criterion=crit, phase=phase)
        derived[key] = {"label": label, "root": R3N.root(label), "equals_document": R3N.root(label) == value}
    vals = [d["root"] for d in derived.values()]
    excluded = set(SPENT_CP18) | set(M24_RESERVED) | set(R3N.SPENT.values())
    return {"roots": derived, "all_equal_document": all(d["equals_document"] for d in derived.values()),
            "all_distinct": len(set(vals)) == len(vals),
            "collisions_with_spent_or_reserved": [k for k, d in derived.items() if d["root"] in excluded],
            "checked_against": {"spent_checkpoint_18": SPENT_CP18, "m2_4_reserved_calibration": M24_RESERVED,
                                "round3_script_list": sorted(R3N.SPENT.values())},
            "new_roots_derived_this_round": 0}


# ------------------------------------------------------------------------------------------ 2. statistical design
def with_familywise(plan: dict) -> dict:
    m = plan["families"]
    plan = dict(plan)
    plan["probability_conforming_passes_all_families"] = (1.0 - plan["type_I_per_family"]) ** m
    return plan


def bias_t_test(n: int = 2000, families: int = 18, threshold: float = 3.2) -> dict:
    """A3(b): |t| <= threshold, t = mean(e)/(sd(e)/sqrt(n)) of the standardised errors, one test per family."""
    df = n - 1
    p_fail = 2.0 * stats.t.sf(threshold, df)

    def pw(nc):
        lower = stats.nct.cdf(-threshold, df, nc)   # NaN for large nc in SciPy 1.18 (value ~0): taken as 0
        return float(stats.nct.sf(threshold, df, nc) + (0.0 if math.isnan(lower) else lower))
    bonf = float(stats.t.ppf(1 - 0.05 / (2 * families), df))
    power = {}
    for d in (0.025, 0.05, 0.075, 0.1):
        power[str(d)] = pw(d * math.sqrt(n))
    # smallest standardised bias with power 0.8 and 0.95 (bisection on the noncentral t)
    def solve(target):
        lo, hi = 0.0, 0.5
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            p = pw(mid * math.sqrt(n))
            lo, hi = (lo, mid) if p >= target else (mid, hi)
        return hi
    return {"n": n, "families": families, "threshold": threshold, "type_I_per_family": float(p_fail),
            "familywise_type_I_bound": min(1.0, families * float(p_fail)),
            "bonferroni_quantile_at_0.05": bonf,
            "note": "3.2 exceeds the Bonferroni quantile for 18 families (round-3 text said they were equal); the "
                    "threshold 3.2 is kept and its family-wise type-I is stated instead",
            "power_vs_standardised_bias": power, "bias_for_power_0.8": solve(0.8), "bias_for_power_0.95": solve(0.95)}


def null_validity_plan(n: int = 2000, families: int = 6, nominal: float = 0.05,
                       alternatives=(0.03, 0.05, 0.07, 0.08, 0.10)) -> dict:
    """A3(c) (Revision 2): rate of 'valid' THD+N claims in null families (true harmonic power 0). Reject iff the
    one-sided CP lower bound at level 1 - 0.05/families exceeds the nominal 0.05."""
    a = 0.05 / families

    def cp_lower(x):
        return 0.0 if x == 0 else float(stats.beta.ppf(a, x, n - x + 1))
    x_max = max(x for x in range(n + 1) if cp_lower(x) <= nominal)
    p_pass = {str(p): float(stats.binom.cdf(x_max, n, p)) for p in alternatives}
    return {"n": n, "families": families, "alpha_per_family": a, "max_valid_claims_to_pass": x_max,
            "max_rate_to_pass": x_max / n, "probability_of_passing": p_pass,
            "type_I_per_family_at_nominal": 1.0 - p_pass[str(nominal)],
            "probability_conforming_passes_all_families_at_nominal": p_pass[str(nominal)] ** families}


def detection_both_sides(n: int = 2000, m: int = 4, pd_values=(0.2, 0.5, 0.8, 0.95), shift: float = 0.05) -> dict:
    a = 0.05 / m
    out = {}
    for pd in pd_values:
        acc = [x for x in range(n + 1) if R3N.cp_interval(x, n, a)[0] <= pd <= R3N.cp_interval(x, n, a)[1]]
        lo, hi = min(acc), max(acc)
        row = {"accept_count_range": [lo, hi],
               "type_I": float(stats.binom.cdf(lo - 1, n, pd) + stats.binom.sf(hi, n, pd))}
        for q in (pd - shift, pd + shift):
            if 0.0 < q < 1.0:
                row[f"power_vs_pd_{q:.2f}"] = float(stats.binom.cdf(lo - 1, n, q) + stats.binom.sf(hi, n, q))
        out[str(pd)] = row
    p_all = 1.0
    for r in out.values():
        p_all *= 1.0 - r["type_I"]
    return {"n": n, "levels": m, "alpha_per_level": a, "by_pd": out, "probability_conforming_passes_all_levels": p_all}


def fp_with_familywise(n: int = 1000, families: int = 12) -> dict:
    plan = R3N.fp_plan(n, rates=(0.0005, 0.001, 0.002, 0.005, 0.01, 0.02))
    plan["families"] = families
    plan["type_I_pass_at_rate_0.01_per_family"] = plan["probability_of_passing"]["0.01"]
    plan["probability_conforming_passes_all_families"] = {
        r: p ** families for r, p in plan["probability_of_passing"].items() if float(r) <= 0.002}
    plan["design_target"] = ("per-capture false-claim probability <= 1e-3 (union bound over the lines tested in a "
                             "capture), giving P(all 12 families pass) >= "
                             f"{plan['probability_of_passing']['0.001'] ** families:.3f}")
    return plan


def exposure_requirement() -> dict:
    """A6(b): exposure per capture = P(declared value outside the 99.9 % CI). With a Gaussian estimator of standard
    error s and a defect of size Delta, P ~ Phi(Delta/s - z_0.9995). Per-capture exposure >= 0.999 needs
    Delta/s >= z_0.9995 + z_0.999."""
    z1, z2 = float(stats.norm.ppf(0.9995)), float(stats.norm.ppf(0.999))
    delta = 0.05
    return {"z_0.9995": z1, "z_0.999": z2, "required_delta_over_se": z1 + z2,
            "D_NL_01_delta": delta, "D_NL_02_delta": delta, "required_standard_error_max": delta / (z1 + z2),
            "exposure_plan": R3N.exposure_plan(2000)}


# ----------------------------------------------------------------------------------- 3. deterministic fixture grid
EPS_REL = 1e-9
PLANS = {"P1": (1 << 14, 37), "P2": (1 << 16, 101), "P3": (1 << 14, 1001)}   # (N, c); P3 folds (Revision 2)
PHASES = (0.0, 1.3)
POLYS = {"P-c3": [0, 1, 0, Fraction(-1, 5)], "P-a3": [0, 1, Fraction(1, 10), Fraction(-1, 5)],
         "P-q5": [0, 1, 0, Fraction(-1, 3), 0, Fraction(1, 5)],
         "P-a5": [Fraction(1, 100), 1, Fraction(1, 20), Fraction(-1, 10), Fraction(1, 50), Fraction(1, 100)]}
LEVELS = (Fraction(1, 10), Fraction(3, 10), Fraction(3, 5), Fraction(9, 10))


def fixture_grid() -> list[dict]:
    """Every A1 capture of Revision 2 with its exact reference coefficients b_k and per-order alias bound alpha_k."""
    caps = []
    for name, poly in POLYS.items():
        for A in LEVELS:
            b = [float(v) for v in NL.chebyshev_cosine_coefficients(poly, A)]
            for plan in ("P1", "P2"):
                caps.append({"fixture": f"F-NL-01 {name} A={float(A)}", "class": "I", "plan": plan, "b": b,
                             "alpha": [0.0] * len(b), "eps_ref": 0.0})
    for n_t in (3, 5):
        cheb = NL.chebyshev_t_power_coefficients(n_t)
        for A in (Fraction(1), Fraction(1, 2)):
            b = [float(v) for v in NL.chebyshev_cosine_coefficients(cheb, A)]
            for plan in ("P1", "P2"):
                caps.append({"fixture": f"F-NL-02 T{n_t} A={float(A)}", "class": "I", "plan": plan, "b": b,
                             "alpha": [0.0] * len(b), "eps_ref": 0.0})
    clips = [(0.9, 0.9), (0.5, 0.5), (0.1, 0.1), (0.6, 0.9), (0.3, math.inf)]
    for cp, cm in clips:
        b = NL.clip_cosine_coefficients(1.0, cp, cm, 41)
        V = NL.clip_derivative_variation(1.0, cp, cm)
        for plan in ("P1", "P2", "P3"):
            N = PLANS[plan][0]
            alpha = [NL.kink_trapezoid_error_bound(V, N, k) for k in range(len(b))]
            caps.append({"fixture": f"F-NL-03 clip ({cp}, {cm})", "class": "I", "plan": plan, "b": b,
                         "alpha": alpha, "eps_ref": 0.0})
    for d, beta in ((0.5, 0.0), (2.0, 0.0), (8.0, 0.0), (2.0, 0.3)):
        b, _rec = NL.tanh_saturation_coefficients(d, 1.0, 31, bias=beta)
        for plan in ("P1", "P2", "P3"):
            caps.append({"fixture": f"F-NL-04 tanh d={d} beta={beta}", "class": "I", "plan": plan, "b": b,
                         "alpha": [0.0] * len(b), "eps_ref": 1e-14})
    th, lv = NL.uniform_quantiser_staircase(2.0 / 256, 0.9, "mid-tread")
    b8 = NL.staircase_cosine_coefficients(th, lv, 0.9, 25)
    V8 = NL.staircase_variation(th, lv, 0.9)
    th12, lv12 = NL.uniform_quantiser_staircase(2.0 / 4096, 1.0, "mid-tread", min_level=-0.8, max_level=0.8)
    b12 = NL.staircase_cosine_coefficients(th12, lv12, 1.0, 25)
    V12 = NL.staircase_variation(th12, lv12, 1.0)
    for name, b, V, sup in (("H-NL-01 8-bit mid-tread A=0.9", b8, V8, 0.9), ("H-NL-03 12-bit after clip 0.8", b12,
                                                                              V12, 0.8)):
        for plan in ("P1", "P2", "P3"):
            N = PLANS[plan][0]
            alpha = [NL.bounded_variation_trapezoid_error_bound(V, sup, N, k) for k in range(len(b))]
            caps.append({"fixture": name, "class": "I (Heritage characteristic)", "plan": plan, "b": b,
                         "alpha": alpha, "eps_ref": 0.0})
    return caps


def lines_of(cap: dict, phi: float):
    c = NL.complex_amplitudes(cap["b"], phi)
    c1 = abs(c[1]) if len(c) > 1 else 0.0
    # Revision 2: a fixture without a fundamental (F-NL-02 T_n at A = 1) takes the floor relative to max |c_k|, and
    # its psi_k is not compared (undefined, C3).
    scale = c1 if c1 > 0.0 else max(abs(x) for x in c)
    out = []
    for k, ck in enumerate(c):
        eps_abs = 1e-13 * scale + 4.0 * cap["alpha"][k] + 4.0 * cap["eps_ref"]
        tol = EPS_REL * abs(ck) + eps_abs
        out.append((k, ck, tol, eps_abs))
    return c, c1, out


def phase_tol(k, ck, c1, eps_abs):
    return 2.0 * (EPS_REL + eps_abs / abs(ck)) + 2.0 * k * (EPS_REL + eps_abs / c1)


def folded_residue(k: int, plan: str) -> tuple[int, bool]:
    N, c = PLANS[plan]
    r = (k * c) % N
    return (N - r, True) if r > N // 2 else (r, False)


def deterministic_mutation_margins(caps: list[dict]) -> dict:
    res = {m: {"exposing_lines": 0, "max_margin": 0.0, "min_positive_margin": math.inf, "lines_examined": 0,
               "captures_exposing": 0, "_seen": set()}
           for m in ("M-A1a", "M-A1b", "M-A1c", "M-A1d", "M-A1e", "M-A1f", "M-A2a", "M-A2b")}
    counts = {"captures": 0, "lines": 0, "folded_lines_P1_P2": 0, "lines_with_meaningful_phase": 0, "folded_lines_P3": 0,
              "folded_conjugated_lines_P3": 0, "by_fixture_kind": {}}

    def note(m, effect, tol):
        r = res[m]
        r["lines_examined"] += 1
        if effect <= 0.0:
            return
        margin = effect / tol if tol > 0 else math.inf
        r["max_margin"] = max(r["max_margin"], margin)
        r["min_positive_margin"] = min(r["min_positive_margin"], margin)
        if margin >= 10.0:
            r["exposing_lines"] += 1
            r["_seen"].add(capture_id[0])

    capture_id = [0]
    for cap in caps:
        for phi in PHASES:
            capture_id[0] += 1
            counts["captures"] += 1
            kind = cap["fixture"].split(" ")[0]
            counts["by_fixture_kind"][kind] = counts["by_fixture_kind"].get(kind, 0) + 1
            c, c1, lines = lines_of(cap, phi)
            bins = {}
            for k, ck, tol, eps_abs in lines:
                r, conj = folded_residue(k, cap["plan"]) if k > 0 else (0, False)
                bins[r] = ck.conjugate() if conj else ck
            for k, ck, tol, eps_abs in lines:
                counts["lines"] += 1
                if k == 0:
                    note("M-A1b", abs(ck), tol)            # DC doubled: error |c0|
                    continue
                note("M-A1a", abs(ck) / 2.0, tol)          # |X|/N instead of 2|X|/N
                note("M-A1c", math.sqrt(2.0) * abs(ck), tol)   # cosine phase reported as sine phase
                if c1 > 0.0 and abs(ck) >= 1e-4 * c1 and k >= 2:
                    counts["lines_with_meaningful_phase"] += 1
                    eff = abs(C.wrap_pi((k - 1) * math.atan2(c[1].imag, c[1].real)))
                    note("M-A1d", eff, phase_tol(k, ck, c1, eps_abs))
                if cap["plan"] != "P3" and k * PLANS[cap["plan"]][1] > PLANS[cap["plan"]][0] // 2:
                    counts["folded_lines_P1_P2"] += 1
                if cap["plan"] == "P3":
                    N, cc = PLANS["P3"]
                    raw = (k * cc) % N
                    if k * cc > N // 2:
                        counts["folded_lines_P3"] += 1
                        # M-A1e: wraps modulo N/2 instead of reflecting: reads the bin raw mod N/2
                        wrong_bin = raw % (N // 2)
                        true_r, conj = folded_residue(k, "P3")
                        truth = ck.conjugate() if conj else ck
                        note("M-A1e", abs(bins.get(wrong_bin, 0.0) - truth) if wrong_bin != true_r else 0.0, tol)
                        if conj:
                            counts["folded_conjugated_lines_P3"] += 1
                            note("M-A1f", abs(ck - ck.conjugate()), tol)
            # A2: THD over orders 2..K, DC excluded (the M1 definitions)
            p_h = math.fsum(abs(x) ** 2 for x in c[2:]) / 2.0
            p_1 = abs(c[1]) ** 2 / 2.0
            if p_1 > 0 and p_h > 0:
                thd = math.sqrt(p_h / p_1)
                note("M-A2a", abs(thd - math.sqrt(p_h / (2.0 * p_1))), EPS_REL * thd)   # fundamental as |c1|^2
                thd_dc = math.sqrt((p_h + abs(c[0]) ** 2) / p_1)
                note("M-A2b", abs(thd_dc - thd), EPS_REL * thd)                         # DC counted as harmonic
    for r in res.values():
        r["captures_exposing"] = len(r.pop("_seen"))
        if r["min_positive_margin"] == math.inf:
            r["min_positive_margin"] = None
        r["exposed_by_construction"] = r["exposing_lines"] >= 1
    return {"margins": res, "counts": counts}


def defect_d_nl_05() -> dict:
    """D-NL-05 (Revision 2 assigns it to A1(D)): declared linear gain g(x) = x at A = 0.9; actual x + e x^3 with the
    third harmonic at -100 dBc: e A^3/4 = 1e-5 A."""
    A = Fraction(9, 10)
    e = Fraction(4, 10 ** 5) / (A * A)
    b_decl = [float(v) for v in NL.chebyshev_cosine_coefficients([0, 1], A)] + [0.0, 0.0]
    b_act = [float(v) for v in NL.chebyshev_cosine_coefficients([0, 1, 0, e], A)]
    c1 = abs(b_act[1])
    tol3 = EPS_REL * abs(b_decl[3]) + 1e-13 * c1
    tol1 = EPS_REL * abs(b_decl[1]) + 1e-13 * c1
    return {"third_harmonic_dbc": 20 * math.log10(abs(b_act[3]) / c1),
            "margin_k3": abs(b_act[3] - b_decl[3]) / tol3, "margin_k1": abs(b_act[1] - b_decl[1]) / tol1,
            "exposed_by_A1D": abs(b_act[3] - b_decl[3]) / tol3 >= 10}


def reference_limited_counts(caps: list[dict]) -> dict:
    """Lines whose a-priori reference bound (alpha_k + eps_ref, the closed form's distance from the sampled capture)
    exceeds eps_rel |c_k| are `reference_limited` under the contract's round-3 P13 decision (never PASS). Counted per
    fixture kind and plan, over lines with |c_k| > 0 (run 2 addition)."""
    out = {}
    for cap in caps:
        kind = cap["fixture"].split(" ")[0] + " " + cap["plan"]
        row = out.setdefault(kind, {"lines": 0, "reference_limited": 0, "max_alpha": 0.0})
        for k, bk in enumerate(cap["b"]):
            if bk == 0.0:
                continue
            row["lines"] += 1
            bound = cap["alpha"][k] + cap["eps_ref"]
            row["max_alpha"] = max(row["max_alpha"], cap["alpha"][k])
            if bound > EPS_REL * abs(bk):
                row["reference_limited"] += 1
    return out


# --------------------------------------------------------------------------------------------------------- A4 / A5 / A7
def imd_margins() -> dict:
    out = {}
    A = Fraction(2, 5)
    for name in ("P-c3", "P-q5", "P-a5"):
        two = NL.two_tone_products(POLYS[name], 263, 331, A, A)
        one = NL.two_tone_products(POLYS[name], 263, 331, A, 0)
        c1_two = next(p.amplitude for p in two if (p.m1, p.m2) == (1, 0))
        c1_one = next(p.amplitude for p in one if (p.m1, p.m2) == (1, 0))
        out[f"M-A4b {name}"] = {"effect": abs(c1_two - c1_one), "margin": abs(c1_two - c1_one) /
                                (EPS_REL * abs(c1_two) + 1e-13 * abs(c1_two))}
    # folded and colliding layouts (19 + 20 kHz at 192 kHz and at 48 kHz); phases fixed by Revision 2
    for fs, label in ((192000, "192k"), (48000, "48k")):
        prods = NL.two_tone_products(POLYS["P-a5"], 19000, 20000, A, A, 0.4, 1.1, max_order=5)
        c_f1 = next(abs(p.amplitude) for p in prods if (p.m1, p.m2) == (1, 0))
        groups, folded_conj, margins_conj = {}, 0, []
        for p in prods:
            fa, direction, _zone = FOLD.zone_fold(p.frequency, fs)
            amp = p.amplitude.conjugate() if direction < 0 else p.amplitude
            groups.setdefault(fa, []).append(amp)
            if direction < 0 and p.frequency > Fraction(fs, 2):
                folded_conj += 1
                tol = EPS_REL * abs(p.amplitude) + 1e-13 * c_f1
                margins_conj.append(abs(p.amplitude - p.amplitude.conjugate()) / tol)
        coll = {fa: v for fa, v in groups.items() if len(v) > 1}
        power_sum_margins = []
        for v in coll.values():
            coh = abs(sum(v))
            pw = math.sqrt(math.fsum(abs(x) ** 2 for x in v))
            power_sum_margins.append(abs(coh - pw) / (EPS_REL * max(coh, 1e-300) + 1e-13 * c_f1))
        out[f"layout 19+20 kHz at {label}"] = {
            "products": len(prods), "folded_and_conjugated": folded_conj,
            "M-A4c_max_margin": max(margins_conj) if margins_conj else None,
            "M-A4c_exposing": sum(1 for m in margins_conj if m >= 10),
            "colliding_bins": len(coll),
            "colliding_groups": {str(fa): [f"({p.m1},{p.m2}) order {p.order} at {p.frequency} Hz" for p in prods
                                           if FOLD.zone_fold(p.frequency, fs)[0] == fa] for fa in coll},
            "M-A4d_max_margin": max(power_sum_margins) if power_sum_margins else None,
            "M-A4e_exposed_structurally": len(coll) >= 1}
    return out


def a5_truncation() -> dict:
    """M-A5c: the truncation bound T_K must be part of the A5(a) tolerance; exposure needs T_K >> 1e-9 max|g|."""
    V = NL.clip_derivative_variation(1.0, 0.5, 0.5)
    tk = math.fsum(NL.coefficient_decay_bound(V, k, "kink") for k in range(42, 200000))
    return {"clip_c0.5_K41_T_K_partial_sum_to_2e5": tk, "margin_vs_1e-9_max_g": tk / (1e-9 * 0.5)}


def a7_margins() -> dict:
    out = {}
    for num in (37, 1001, 2049, 3001):
        nu = Fraction(num, 8192)
        h = NL.adaa1_linear_response(nu)
        out[f"nu={num}/8192"] = {"M-A7a_effect": abs(h - 1.0), "M-A7a_margin": abs(h - 1.0) / 1e-9}
    out["M-A7c_latency_margin"] = 0.5 / 1e-9
    return out


# ------------------------------------------------------------------------------------- 5. statistical mutants (A9)
def statistical_mutants() -> dict:
    out = {}
    cov = R3N.coverage_plan(2000, 18)
    lo, hi = cov["accept_count_range"]

    def p_reject(p):
        return float(stats.binom.cdf(lo - 1, 2000, p) + stats.binom.sf(hi, 2000, p))
    z = float(stats.norm.ppf(0.975))
    model = ("Gaussian model of the noise-subtracted harmonic power: B in-band bins of white noise (B = 6800 for "
             "N = 2^14, 20 Hz-20 kHz), noise estimated from B inter-harmonic bins; var(P_band) = P_n^2 (1 + 2 SNR)/B, "
             "var(P_noise) = P_n^2/B")
    B = 6800
    for snr in (10.0, 1.0, 0.1):
        s = math.sqrt((1 + 2 * snr) / B + 1 / B)            # SE in units of P_n
        cov_a = float(stats.norm.cdf(z - 0.75 / s) - stats.norm.cdf(-z - 0.75 / s))
        cov_c = float(stats.norm.cdf(z - 1.0 / s) - stats.norm.cdf(-z - 1.0 / s))
        s_claim = math.sqrt((1 + 2 * snr) / B + 2 / B)      # dof halved: noise-estimate variance doubled
        cov_b = float(2 * stats.norm.cdf(z * s_claim / s) - 1)
        out[f"SNR {snr}"] = {"M-A3a_coverage": cov_a, "M-A3a_exposure": p_reject(cov_a),
                             "M-A3b_coverage": cov_b, "M-A3b_exposure": p_reject(cov_b),
                             "M-A3c_coverage": cov_c, "M-A3c_exposure": p_reject(cov_c)}
    res = {"A3_model": model, "A3_by_family_snr": out}
    # A8 detection mutants: per-line statistic |X|^2/sigma^2 ~ Exp(1) under H0; union bound over M lines
    M, a_cap = 40, 1e-3
    a_line = a_cap / M
    fp = R3N.fp_plan(1000)
    k_max = fp["max_events_to_pass"]

    def exposure_fp(rate):
        """P(one-sided 95 % CP LOWER bound > 1 %) with n = 1000 (the A8 mutation rule)."""
        x_min = min(x for x in range(1, 1001) if stats.beta.ppf(0.05, x, 1000 - x + 1) > 0.01)
        return float(stats.binom.sf(x_min - 1, 1000, rate)), x_min
    rate_a = 1 - (1 - a_line ** 0.25) ** M                      # sigma^2 underestimated 4x
    rate_b = 1 - (1 - a_cap) ** M                               # union bound omitted
    zq = float(stats.norm.ppf(1 - a_line))
    rate_f = 1 - (1 - math.exp(-zq * zq / 2)) ** M              # signed-normal threshold
    ea, x_min = exposure_fp(rate_a)
    res["A8_model"] = (f"per-line Exp(1) statistic, M = {M} lines per capture, design alpha_capture = {a_cap}, "
                       f"alpha_line = {a_line}; A8 mutation rule: CP lower bound > 1 % needs >= {x_min} of 1000")
    res["M-A8a"] = {"capture_fp_rate": rate_a, "exposure": ea}
    res["M-A8b"] = {"capture_fp_rate": rate_b, "exposure": exposure_fp(rate_b)[0]}
    res["M-A4f_via_A8"] = {"capture_fp_rate": rate_f, "exposure": exposure_fp(rate_f)[0]}
    res["A8_conforming_pass_probability_per_family_at_design"] = float(stats.binom.cdf(k_max, 1000, a_cap))
    # M-A4f via A4(c): Pd under the lowered threshold at the levels where the theoretical Pd is 0.2..0.95
    thr = 2.0 * (-math.log(a_line))                              # on 2|X|^2/sigma^2 ~ ncx2(2, lambda)
    thr_mut = zq * zq
    det = detection_both_sides()
    a4f = {}
    for pd in (0.2, 0.5, 0.8, 0.95):
        lo_l, hi_l = 0.0, 400.0
        for _ in range(100):
            mid = 0.5 * (lo_l + hi_l)
            lo_l, hi_l = (mid, hi_l) if stats.ncx2.sf(thr, 2, mid) < pd else (lo_l, mid)
        lam = 0.5 * (lo_l + hi_l)
        pd_mut = float(stats.ncx2.sf(thr_mut, 2, lam))
        lo_x, hi_x = det["by_pd"][str(pd)]["accept_count_range"]
        a4f[str(pd)] = {"pd_mutant": pd_mut, "exposure": float(stats.binom.cdf(lo_x - 1, 2000, pd_mut)
                                                              + stats.binom.sf(hi_x, 2000, pd_mut))}
    res["M-A4f_via_A4c"] = a4f
    res["M-A4f_exposed_by_at_least_one_level"] = 1 - math.prod(1 - v["exposure"] for v in a4f.values())
    return res


# ------------------------------------------------------------------------------------- 6. reference independence
REF_MODULES = {"A1": ["nonlinear", "folding", "convergence"], "A2": ["nonlinear"], "A3": ["nonlinear"],
               "A4": ["nonlinear", "folding"], "A5": ["nonlinear", "convergence"], "A6": ["nonlinear"],
               "A7": ["nonlinear", "kernels"], "A8": [], "A9": [], "A10": []}


def import_scan() -> dict:
    ref_dir = C.ROOT / "src" / "dsp_lab" / "reference"
    out = {}
    for mod in sorted({m for v in REF_MODULES.values() for m in v}):
        tree = ast.parse((ref_dir / f"{mod}.py").read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module)
        third = sorted(n for n in names if n.split(".")[0] not in sys.stdlib_module_names)
        bad = [n for n in third if not (n == "numpy" or n.startswith("numpy.") or n.startswith("dsp_lab.reference"))]
        out[mod] = {"non_stdlib_imports": third, "violations": bad,
                    "sha256": hashlib.sha256((ref_dir / f"{mod}.py").read_bytes()).hexdigest()}
    return {"modules": out, "by_criterion": REF_MODULES, "all_clean": all(not v["violations"] for v in out.values())}


def main() -> None:
    roots = roots_check()
    if roots["collisions_with_spent_or_reserved"] or not roots["all_distinct"] or not roots["all_equal_document"]:
        raise SystemExit(f"root check failed: {roots}")
    design = {
        "A3a coverage": with_familywise(R3N.coverage_plan(2000, 18, alternatives=(0.90, 0.92, 0.93, 0.97, 0.98))),
        "A3b bias t-test": bias_t_test(),
        "A3c null validity (Revision 2)": null_validity_plan(),
        "A4b coverage": with_familywise(R3N.coverage_plan(2000, 12, alternatives=(0.90, 0.92, 0.93, 0.97, 0.98))),
        "A4c detection": detection_both_sides(),
        "A5b coverage": with_familywise(R3N.coverage_plan(2000, 6, alternatives=(0.90, 0.92, 0.93, 0.97, 0.98))),
        "A6a coverage": with_familywise(R3N.coverage_plan(2000, 8, alternatives=(0.90, 0.92, 0.93, 0.97, 0.98))),
        "A6b exposure": exposure_requirement(),
        "A8 false positives": fp_with_familywise(),
    }
    caps = fixture_grid()
    det = deterministic_mutation_margins(caps)
    payload = {
        "claim": "A1-A10 pre-registration package numbers, Revision 2 (proposal for review; nothing evaluated)",
        "roots": roots, "statistical_design": design,
        "deterministic_grid": det["counts"], "deterministic_mutation_margins": det["margins"],
        "reference_limited_under_P13": reference_limited_counts(caps),
        "run_history": ["run 1 (commit 60a57c0, result 88d8a7d): all values except reference_limited_under_P13",
                        "run 2: adds reference_limited_under_P13 (the contract's round-3 P13 decision applied to the "
                        "A1 grid); every run-1 value is unchanged (checked key by key)"],
        "defect_D_NL_05": defect_d_nl_05(), "imd": imd_margins(), "a5_truncation": a5_truncation(),
        "a7": a7_margins(), "statistical_mutants": statistical_mutants(), "reference_independence": import_scan(),
        "plans": {k: {"N": v[0], "c": v[1]} for k, v in PLANS.items()}, "phases_rad": PHASES,
        "round3_numbers_file_sha256": hashlib.sha256(
            (C.ROOT / "results/research/m2_5/round3_preregistration_numbers.json").read_bytes()).hexdigest(),
    }
    path = C.write_result("round4_preregistration_package", payload)
    print("roots ok:", roots["all_equal_document"], roots["all_distinct"], roots["collisions_with_spent_or_reserved"])
    for k, v in design.items():
        print(f"  {k}: {v}")
    print("  grid:", det["counts"])
    for k, v in det["margins"].items():
        print(f"  {k}: {v}")
    for key in ("defect_D_NL_05", "imd", "a5_truncation", "a7", "statistical_mutants", "reference_independence"):
        print(f"  {key}: {payload[key]}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
