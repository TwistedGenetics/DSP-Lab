"""M2.6 round 6, experiment E6-LP: validation of the coloured-noise procedure LP (local probes).

Pre-registration: docs/M2_6_IMPLEMENTATION_PLAN.md section 6.1, committed (d8cac93) before the LP reference function,
its tests and this script. Exploratory research, NOT pre-registered binding evidence.

Design (fixed there): record = one line (true SNR 20, phase 0.7) + stationary Gaussian noise; noise models white,
AR(1) 0.5, AR(1) 0.9, resonant AR(2) (poles 0.95 exp(+-j 2 pi 0.2)); N = 256, 1024, 4096; line at f_A = 13713/102400
or f_B = 21037/100000 cycles per sample: 24 cells, T trials each. For every cell the design-level withhold rule
(W1, W2) and every prediction are computed from the exact law BEFORE any random number is drawn. Each trial calls
the reference function ``dsp_lab.reference.estimators.local_probe_estimate``.

Rules A1-A4 as registered (family-wise 0.05 per rule; per-cell level 1 - 0.05/24; Clopper-Pearson intervals from
``dsp_lab.reference.distributions.clopper_pearson``, cross-checked here against scipy.stats.beta).

Seed root 6243691988499733736 (reserved for this experiment in the Round-6 decisions; spent by this run); streams
SeedSequence(root, spawn_key=(6, cell index)). ``--pilot`` times 50 trials per cell on the THROWAWAY root
2439252599816443446, evaluates no rule and writes no result.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round6_local_probe_validation.py
The script refuses to overwrite an existing result file.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import hashlib  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction as F  # noqa: E402

import numpy as np  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import RESULTS, write_json  # noqa: E402

from dsp_lab.reference import distributions as D  # noqa: E402
from dsp_lab.reference import estimators as E  # noqa: E402

NAME = "round6_local_probe_validation"
SEED_ROOT = 6243691988499733736
SEED_LABEL = ("DSP-LAB M2.6 research round 5b local-probe coloured-noise covariance (checkpoint 19; exploratory, "
              "not pre-registered evidence)")
PILOT_LABEL = "DSP-LAB M2.6 research round 6 local-probe pilot timing (throwaway; not evidence)"
PILOT_ROOT = int(hashlib.sha256(PILOT_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63)
# docs/MATHEMATICAL_CONTRACTS.md "Seeds" (rounds 2-6) and the two pre-registrations
SPENT = {2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
         424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
         1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
         1309319215251134699, 569177142998195345, 3476959494557341653,
         6720007954351585845, 6578885290113052349, 7532007681253041688, 4369278130279365780,
         4946591704028248134, 1058174003571135471, 3236298130695892696, 5357519435059469170}
RESERVED = {837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906, 8456843351981038264,
            1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
            491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
            7232007805453073452, 6276149275515170723, 7837581508907984706}
assert int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63) == SEED_ROOT
assert SEED_ROOT not in SPENT | RESERVED and PILOT_ROOT == 2439252599816443446
assert PILOT_ROOT not in SPENT | RESERVED | {SEED_ROOT}

LEVEL = 0.95
TRIALS = 2000
PILOT_TRIALS = 50
PSI = 0.7
SNR = 20.0
A1, A2 = 1.9 * math.cos(0.4 * math.pi), -0.9025
MODELS = (("white", ("ar1", 0.0)), ("ar1_0.5", ("ar1", 0.5)), ("ar1_0.9", ("ar1", 0.9)), ("ar2_resonant", ("ar2", A1, A2)))
LENGTHS = (256, 1024, 4096)
LINES = (("f_A", F(13713, 102400)), ("f_B", F(21037, 100000)))
CELLS = [(m, n, ln) for m in MODELS for n in LENGTHS for ln in LINES]
CELL_LEVEL = 1.0 - 0.05 / len(CELLS)
Z_A2 = float(scipy.stats.norm.ppf(1.0 - 0.05 / (2 * len(CELLS))))
BAND = (LEVEL - 0.005, LEVEL + 0.005)
LINES_OUT: list[str] = []


def log(msg: str) -> None:
    print(msg, flush=True)
    LINES_OUT.append(msg)


def autocovariance(model: tuple, n: int) -> np.ndarray:
    return E.ar1_autocovariance(n, model[1]) if model[0] == "ar1" else E.ar2_autocovariance(n, model[1], model[2])


def draw_noise(model: tuple, n: int, trials: int, rng: np.random.Generator) -> np.ndarray:
    """Exact stationary Gaussian draws: the first one or two samples from the stationary covariance, then the
    recursion with unit-variance innovations."""
    u = rng.standard_normal((trials, n))
    if model[0] == "ar1":
        phi = model[1]
        if phi == 0.0:
            return u
        e = np.empty_like(u)
        e[:, 0] = u[:, 0] / math.sqrt(1.0 - phi * phi)
        for k in range(1, n):
            e[:, k] = phi * e[:, k - 1] + u[:, k]
        return e
    a1, a2 = model[1], model[2]
    r = E.ar2_autocovariance(2, a1, a2)
    chol = np.linalg.cholesky(np.array([[r[0], r[1]], [r[1], r[0]]]))
    e = np.empty_like(u)
    e[:, :2] = u[:, :2] @ chol.T
    for k in range(2, n):
        e[:, k] = a1 * e[:, k - 1] + a2 * e[:, k - 2] + u[:, k]
    return e


def cp(k: int, n: int, level: float, side: str = "two-sided") -> tuple[float, float]:
    lo, hi = D.clopper_pearson(k, n, level, side)
    a = (1.0 - level) / 2.0 if side == "two-sided" else 1.0 - level       # cross-check against SciPy
    if side != "upper" and k > 0:
        assert abs(lo - scipy.stats.beta.ppf(a, k, n - k + 1)) < 1e-10
    if side != "lower" and k < n:
        assert abs(hi - scipy.stats.beta.ppf(1.0 - a, k + 1, n - k)) < 1e-10
    return lo, hi


def prepare(model: tuple, n: int, f: F) -> dict:
    """Everything deterministic for one cell: design, exact law, classification, amplitude, predictions."""
    design = E.local_probe_design(n, 1, [f], "hann", 0, level=LEVEL)
    r = autocovariance(model, n)
    check = E.local_probe_declared_check(design, r)
    out = {"design": design, "pairs": len(design.pairs), "computable": design.estimator is not None,
           "withhold": check.withhold, "reasons": list(check.reasons)}
    if not out["computable"]:
        return out
    law = check.law
    sigma = E.wls_covariance_coloured(n, 1, list(design.joint_freqs), "hann", r)
    rows = list(design.line_rows)
    s_ll = sigma[np.ix_(rows, rows)]
    amp = SNR * math.sqrt(float(np.linalg.eigvalsh(s_ll)[-1]))
    d = np.array([math.cos(PSI), math.sin(PSI)])
    true_var = float(d @ s_ll @ d)
    white_var = float(d @ design.g_line @ d)
    kappa_d = true_var / (law.mean * white_var)
    out.update({
        "amplitude": amp, "true_amplitude_sd": math.sqrt(true_var), "white_structure": white_var,
        "law_mean": law.mean, "satterthwaite_dof": law.satterthwaite_dof, "design_dof": law.design_dof,
        "ratio_min": law.covariance_ratio_min, "ratio_max": law.covariance_ratio_max, "kappa_direction": kappa_d,
        "line_probe_correlation": law.line_probe_correlation,
        "coverage_at_ratio_min": check.coverage_at_ratio_min, "coverage_at_ratio_max": check.coverage_at_ratio_max,
        "predicted_coverage": E.local_probe_predicted_coverage(kappa_d, law.satterthwaite_dof, law.design_dof, LEVEL),
        "a2_tolerance": Z_A2 * math.sqrt(2.0 / (law.satterthwaite_dof * TRIALS)),
    })
    return out


def simulate(model: tuple, n: int, f: F, prep: dict, trials: int, rng: np.random.Generator) -> dict:
    design, amp = prep["design"], prep["amplitude"]
    t = np.arange(n)
    signal = amp * np.cos(2.0 * math.pi * float(f) * t + PSI)
    x = draw_noise(model, n, trials, rng) + signal
    cover = np.zeros(trials, dtype=bool)
    rej = np.zeros((trials, 3), dtype=bool)
    g = np.empty(trials)
    hw = np.empty(trials)
    for i in range(trials):
        res = E.local_probe_estimate(x[i], design)
        cover[i] = abs(res.amplitude - amp) <= res.amplitude_half_width
        rej[i] = (res.slope_rejects, res.curvature_rejects, res.contamination_rejects)
        g[i], hw[i] = res.noise_scale, res.amplitude_half_width
    anyrej = rej.any(axis=1)
    kept = int(np.count_nonzero(~anyrej))
    return {"covered": int(cover.sum()), "mean_noise_scale": float(g.mean()),
            "mean_half_width": float(hw.mean()), "rejected_any": int(anyrej.sum()),
            "rejected_slope": int(rej[:, 0].sum()), "rejected_curvature": int(rej[:, 1].sum()),
            "rejected_contamination": int(rej[:, 2].sum()),
            "kept": kept, "covered_among_kept": int(np.count_nonzero(cover & ~anyrej))}


def main() -> None:
    started = time.perf_counter()
    pilot = "--pilot" in sys.argv[1:]
    if not pilot and (RESULTS / f"{NAME}.json").exists():
        raise SystemExit("result exists: results are never overwritten")
    root, trials = (PILOT_ROOT, PILOT_TRIALS) if pilot else (SEED_ROOT, TRIALS)
    log(f"E6-LP {'PILOT (throwaway root, no rule, no result file)' if pilot else 'evidence run'}; root {root}; "
        f"T = {trials} per cell; per-cell level {CELL_LEVEL:.6f}")

    # ---- deterministic part: classification and predictions for all 24 cells, before any random number
    preps = []
    for (mname, model), n, (lname, f) in CELLS:
        p = prepare(model, n, f)
        preps.append(p)
        if p["computable"]:
            log(f"  law {mname:13s} N={n:5d} {lname}: pairs {p['pairs']} ratio [{p['ratio_min']:.4f}, "
                f"{p['ratio_max']:.4f}] dof {p['satterthwaite_dof']:.2f}/{p['design_dof']:.2f} predicted "
                f"{p['predicted_coverage']:.4f} -> {'WITHHOLD' if p['withhold'] else 'allowed'}")
        else:
            log(f"  law {mname:13s} N={n:5d} {lname}: pairs {p['pairs']} -> WITHHOLD (not computable)")
    t_det = time.perf_counter() - started
    delta20 = E.delta_method_coverage(SNR, LEVEL)

    # ---- simulation
    rows = []
    t_sim = time.perf_counter()
    for idx, (((mname, model), n, (lname, f)), p) in enumerate(zip(CELLS, preps)):
        row = {"cell": idx, "model": mname, "n": n, "line": lname, "line_frequency": f, "line_bin": float(f * n),
               **{k: v for k, v in p.items() if k != "design"}}
        if p["computable"]:
            rng = np.random.default_rng(np.random.SeedSequence(root, spawn_key=(6, idx)))
            row.update(simulate(model, n, f, p, trials, rng))
        rows.append(row)
    sim_time = time.perf_counter() - t_sim
    if pilot:
        log(f"pilot: deterministic part {t_det:.1f} s (not scaled by T); simulation {sim_time:.1f} s for "
            f"{trials} trials per cell -> extrapolated {t_det + sim_time * TRIALS / trials:.0f} s at T = {TRIALS}")
        return

    # ---- rules, as registered
    a1, a2, a3, a4 = [], [], [], []
    for row in rows:
        if not row["computable"]:
            continue
        k = row["covered"]
        lo, hi = cp(k, trials, CELL_LEVEL)
        row.update({"coverage": k / trials, "coverage_cp": [lo, hi],
                    "noise_scale_over_law": row["mean_noise_scale"] / row["law_mean"],
                    "reported_over_true_variance": row["mean_noise_scale"] * row["white_structure"]
                    / row["true_amplitude_sd"] ** 2,
                    "reported_over_true_variance_exact": 1.0 / row["kappa_direction"],
                    "half_width_over_known_covariance_half_width": row["mean_half_width"]
                    / (float(scipy.stats.norm.ppf(0.975)) * row["true_amplitude_sd"]),
                    "rejection_rate_any": row["rejected_any"] / trials,
                    "coverage_among_kept": row["covered_among_kept"] / row["kept"] if row["kept"] else "nan"})
        row["A2_pass"] = abs(row["noise_scale_over_law"] - 1.0) <= row["a2_tolerance"]
        a2.append(row["A2_pass"])
        row["A3_pass"] = lo <= row["predicted_coverage"] <= hi
        a3.append(row["A3_pass"])
        if not row["withhold"]:
            row["A1_pass"] = lo <= BAND[1] and hi >= BAND[0]
            a1.append(row["A1_pass"])
        if row["model"] == "white":
            low = cp(row["rejected_any"], trials, 1.0 - 0.05 / 6, "lower")[0]
            row["rejection_rate_cp_lower"] = low
            row["A4_pass"] = low <= 3 * E.LP_COLOUR_ALPHA
            a4.append(row["A4_pass"])
        log(f"  sim {row['model']:13s} N={row['n']:5d} {row['line']}: {'WITHHOLD' if row['withhold'] else 'allowed '} "
            f"coverage {row['coverage']:.4f} [{lo:.4f}, {hi:.4f}] predicted {row['predicted_coverage']:.4f}; "
            f"g/law {row['noise_scale_over_law']:.4f} (tol {row['a2_tolerance']:.4f}); reported/true var "
            f"{row['reported_over_true_variance']:.4f} (exact {row['reported_over_true_variance_exact']:.4f}); "
            f"rejects s/c/k {row['rejected_slope']}/{row['rejected_curvature']}/{row['rejected_contamination']}")
    counts = [k for k in range(trials + 1) if cp(k, trials, CELL_LEVEL)[0] <= BAND[1]
              and cp(k, trials, CELL_LEVEL)[1] >= BAND[0]] if trials <= 2000 else []
    verdict = {"A1": bool(a1) and all(a1), "A2": all(a2), "A3": all(a3), "A4": all(a4)}
    verdict["PASS"] = all(verdict.values())
    log(f"allowed cells {len(a1)}; computable {len(a2)}; verdicts {verdict}; simulation {sim_time:.1f} s")
    payload = {
        "purpose": __doc__.splitlines()[0],
        "status": "exploratory research; pre-registered in plan section 6.1 (commit d8cac93); single run",
        "design": {"level": LEVEL, "trials_per_cell": trials, "snr": SNR, "phase_rad": PSI,
                   "models": {"white": "sigma^2 = 1", "ar1_0.5": 0.5, "ar1_0.9": 0.9,
                              "ar2_resonant": {"a1": A1, "a2": A2, "pole_radius": 0.95, "resonance": 0.2}},
                   "lengths": LENGTHS, "lines": {k: v for k, v in LINES},
                   "layout": {"weights": "hann", "guard_bins": E.LP_GUARD_BINS, "step_bins": E.LP_STEP_BINS,
                              "max_pairs": E.LP_MAX_PAIRS, "min_pairs": E.LP_MIN_PAIRS, "edge_bins": E.LP_EDGE_BINS,
                              "colour_alpha": E.LP_COLOUR_ALPHA},
                   "delta_method_coverage_at_snr_20_known_sigma": delta20},
        "rules": {"per_cell_level": CELL_LEVEL, "band": BAND, "a2_normal_quantile": Z_A2,
                  "a1_count_range_at_T": [counts[0], counts[-1]] if counts else None,
                  "coverage_tolerance": E.LP_COVERAGE_TOLERANCE},
        "seed": {"label": SEED_LABEL, "root": SEED_ROOT, "streams": "SeedSequence(root, spawn_key=(6, cell index))",
                 "pilot_root_throwaway": PILOT_ROOT, "pilot_label": PILOT_LABEL,
                 "refused_spent": sorted(SPENT), "refused_reserved": sorted(RESERVED)},
        "verdict": verdict, "allowed_cells": len(a1), "computable_cells": len(a2),
        "cells": rows, "simulation_time_s": round(sim_time, 2),
    }
    log(f"wrote {write_json(NAME, payload, __file__, started)}")
    (RESULTS / f"{NAME}_run1.log").write_text("\n".join(LINES_OUT) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
