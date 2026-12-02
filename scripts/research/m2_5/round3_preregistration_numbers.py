#!/usr/bin/env python3
"""M2.5 round 3: numbers for the A1-A10 pre-registration proposal (``docs/M2_5_PREREGISTRATION.md``).

Computes, reproducibly:
  1. the proposed seed roots, root = int(SHA-256(label)[:16 hex], 16) mod 2^63 (the M2.6 round-2 rule), for every
     statistical criterion and phase, checked against every spent or refused root recorded in the repository and
     against each other;
  2. the acceptance regions and power of the proposed statistical procedures (exact binomial / Clopper-Pearson):
     coverage (two-sided CP interval at family-wise alpha with Bonferroni), false-positive rate (one-sided CP upper
     bound below 1 %), and detection probability (two-sided CP interval containing the theoretical Pd).
No random numbers are drawn here; nothing is evaluated against a device. SciPy is used for the binomial and beta
distributions (research script, not the reference library).

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round3_preregistration_numbers.py
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

from scipy import stats  # noqa: E402

LABEL = "DSP-LAB M2.5 pre-registration proposal (checkpoint 17 section 5) {criterion} {phase}"
CRITERIA = ("A3", "A4", "A5", "A6", "A8", "A9")
PHASES = ("calibration", "held-out")

# Every root recorded as spent or refused in the repository (docs/MATHEMATICAL_CONTRACTS.md round-2 decisions and
# round-1 list; docs/M2_6_IMPLEMENTATION_PLAN.md R6; scripts/m2_2/*; scripts/research/*), plus the fixed seeds of
# M2.2 fixture and mutation scripts, which are also excluded.
SPENT = {
    "M2.2 cycle 1 calibration": 2026120101, "M2.2 cycle 1 held-out": 2026120199,
    "M2.2 cycle 2 calibration": 2026120201, "M2.2 cycle 2 held-out": 8621589100574668733,
    "M2.2 cycle 3 calibration": 202612039001, "M2.2 cycle 3 held-out": 6811335227627918038,
    "M2.2 kernel_model_mutations": 2026120260, "M2.2 crb_verification": 2026120301,
    "M2.2 estimator_comparison": 2026120310, "M2.2 ringing_fixtures": 2026120330,
    "M2.2 retain_fixtures (inside)": 2026120390, "M2.2 retain_fixtures (end)": 2026120408,
    "M2.3 fold_reference default": 20261201,
    "M2.4 Farrow test fixture": 20261202, "M2.4 polyphase_identities": 2026120401,
    "M2.4 fractional_delay": 2026120402, "M2.4 FD-5 extension": 2026120403,
    "M2.5 round-1 V7": 0x4D325F35,
    "M2.6 round-1 V-CRB": 8688658170942165211, "M2.6 round-2 estimator efficiency": 1309319215251134699,
}


def root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % (1 << 63)


def cp_interval(x: int, n: int, alpha: float) -> tuple[float, float]:
    lo = 0.0 if x == 0 else stats.beta.ppf(alpha / 2, x, n - x + 1)
    hi = 1.0 if x == n else stats.beta.ppf(1 - alpha / 2, x + 1, n - x)
    return float(lo), float(hi)


def cp_upper_one_sided(x: int, n: int, alpha: float) -> float:
    return 1.0 if x == n else float(stats.beta.ppf(1 - alpha, x + 1, n - x))


def coverage_plan(n: int, m: int, alpha_fw: float = 0.05, nominal: float = 0.95,
                  alternatives=(0.90, 0.92, 0.93, 0.97)) -> dict:
    """Pass iff the two-sided CP interval at level 1 - alpha_fw/m contains the nominal coverage."""
    a = alpha_fw / m
    accept = [x for x in range(n + 1) if cp_interval(x, n, a)[0] <= nominal <= cp_interval(x, n, a)[1]]
    lo_x, hi_x = min(accept), max(accept)
    p_fail_h0 = float(stats.binom.cdf(lo_x - 1, n, nominal) + stats.binom.sf(hi_x, n, nominal))
    power = {str(p): float(stats.binom.cdf(lo_x - 1, n, p) + stats.binom.sf(hi_x, n, p)) for p in alternatives}
    return {"n": n, "families": m, "alpha_per_family": a, "accept_count_range": [lo_x, hi_x],
            "accept_rate_range": [lo_x / n, hi_x / n], "type_I_per_family": p_fail_h0,
            "familywise_type_I_bound": min(1.0, m * p_fail_h0), "power_to_reject": power}


def fp_plan(n: int, limit: float = 0.01, alpha: float = 0.05, rates=(0.0, 0.001, 0.002, 0.005, 0.02)) -> dict:
    """Pass iff the one-sided (1 - alpha) CP upper bound of the false-positive rate is below `limit`."""
    k_max = max(k for k in range(0, n + 1) if cp_upper_one_sided(k, n, alpha) < limit) \
        if cp_upper_one_sided(0, n, alpha) < limit else -1
    p_pass = {str(p): (float(stats.binom.cdf(k_max, n, p)) if k_max >= 0 else 0.0) for p in rates}
    return {"n": n, "max_events_to_pass": k_max, "cp_upper_at_max": cp_upper_one_sided(max(k_max, 0), n, alpha),
            "probability_of_passing": p_pass}


def exposure_plan(n: int, limit: float = 0.99, alpha: float = 0.05, rates=(1.0, 0.999, 0.995, 0.99, 0.97)) -> dict:
    """Defect exposure: pass iff the one-sided (1 - alpha) CP lower bound of the exposure rate is at least `limit`."""
    def cp_lower(x):
        return 0.0 if x == 0 else float(stats.beta.ppf(alpha, x, n - x + 1))
    x_min = min(x for x in range(n + 1) if cp_lower(x) >= limit)
    return {"n": n, "min_exposures_to_pass": x_min, "max_misses_to_pass": n - x_min,
            "cp_lower_at_min": cp_lower(x_min),
            "probability_of_passing": {str(r): float(stats.binom.sf(x_min - 1, n, r)) for r in rates}}


def detection_plan(n: int, m: int, pd_values=(0.2, 0.5, 0.8, 0.95), shift: float = 0.05,
                   alpha_fw: float = 0.05) -> dict:
    """Pass iff the two-sided CP interval (level 1 - alpha_fw/m) of the empirical Pd contains the theoretical Pd;
    power against an estimator whose true Pd is shifted by -shift."""
    a = alpha_fw / m
    out = {}
    for pd in pd_values:
        accept = [x for x in range(n + 1) if cp_interval(x, n, a)[0] <= pd <= cp_interval(x, n, a)[1]]
        lo_x, hi_x = min(accept), max(accept)
        q = pd - shift
        out[str(pd)] = {"accept_count_range": [lo_x, hi_x],
                        "type_I": float(stats.binom.cdf(lo_x - 1, n, pd) + stats.binom.sf(hi_x, n, pd)),
                        f"power_vs_pd_minus_{shift}": float(stats.binom.cdf(lo_x - 1, n, q) + stats.binom.sf(hi_x, n, q))}
    return {"n": n, "levels": m, "alpha_per_level": a, "by_pd": out}


def main() -> None:
    roots = {}
    for c in CRITERIA:
        for ph in PHASES:
            label = LABEL.format(criterion=c, phase=ph)
            roots[f"{c} {ph}"] = {"label": label, "root": root(label)}
    values = [r["root"] for r in roots.values()]
    spent_values = set(SPENT.values())
    collisions = [k for k, r in roots.items() if r["root"] in spent_values]
    distinct = len(set(values)) == len(values)
    if collisions or not distinct:
        raise SystemExit(f"root collision: {collisions}, distinct {distinct}")

    plans = {
        "A3 coverage (18 families, n = 2000)": coverage_plan(2000, 18),
        "A4 coverage (12 families, n = 2000)": coverage_plan(2000, 12),
        "A5 coverage (6 families, n = 2000)": coverage_plan(2000, 6),
        "A6 coverage (8 families, n = 2000)": coverage_plan(2000, 8),
        "A8 false positives (n = 1000 per family)": fp_plan(1000),
        "A8 false positives (n = 299 per family, zero-event design)": fp_plan(299),
        "A4 detection (4 levels, n = 2000 per level)": detection_plan(2000, 4),
        "A6 defect exposure (n = 2000 per defect)": exposure_plan(2000),
    }
    payload = {"claim": "seed roots and statistical design numbers proposed for the M2.5 A1-A10 pre-registration "
                        "(proposal for review; nothing evaluated)",
               "root_rule": "int(SHA-256(label)[:16 hex], 16) mod 2^63; label template: " + LABEL,
               "roots": roots, "spent_roots_checked": SPENT, "collisions": collisions, "all_distinct": distinct,
               "plans": plans}
    path = C.write_result("round3_preregistration_numbers", payload)
    print("Seed roots (none collides with a spent root; all distinct):")
    for k, r in roots.items():
        print(f"  {k:16s} {r['root']}")
    for k, v in plans.items():
        print(f"  {k}: {v}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
