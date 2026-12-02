#!/usr/bin/env python3
"""M2.4 round 3: design calculations for the AC-RS pre-registration proposal (docs/M2_4_PREREGISTRATION.md).

Design only: binomial and Clopper-Pearson operating characteristics, acceptance bands, and the derivation of the
proposed calibration seed roots from stated labels. Nothing is simulated, no measurement is evaluated, no
calibration data exist. The roots are derived here only so that the reviewer can check them against the spent
list; no random number is drawn from them.

  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round3_preregistration_power.py
"""
from __future__ import annotations

import hashlib
import time
from typing import Any

import _common as C  # sets thread limits before NumPy is imported
from scipy import stats

ALPHA_FP = 0.05                  # one-sided level of each false-report claim before multiplicity
FAMILIES_FP = 6                  # negative-control families of AC-RS-7 (Bonferroni)
P0_FP = 0.01                     # the claimed bound on the false-report rate
COVERAGE_NOMINAL = 0.95
COVERAGE_BAND = 0.99             # central binomial acceptance band per coverage family
PD_BAND = 0.999                  # central binomial band for Pd against theory (as M2.2 PD-1)

SPENT_ROOTS = {
    # M2.2 (docs/reports/M2_2_*; scripts/m2_2)
    2026120101, 2026120199, 2026120201, 2026120260, 424242, 515151, 616161, 8621589100574668733, 202612039001,
    6811335227627918038,
    # M2.4 research (rounds 1-2; contracts "Round-2 decisions"; plan R6, AC-RS-13)
    2026120401, 2026120402, 2026120403, 20261202,
    # M2.5 research (0x4D325F35), M2.6 research (rounds 1 and 2)
    0x4D325F35, 8688658170942165211, 1309319215251134699,
}
CALIBRATION_FAMILIES = ["negative-controls", "line-coverage", "detection", "latency-coverage", "ripple-coverage"]


def root(label: str) -> int:
    """The M2.2 cycle-3 / M2.6 round-2 derivation: int(sha256(label).hexdigest()[:16], 16) mod 2^63."""
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % (1 << 63)


def cp_upper(k: int, n: int, alpha: float) -> float:
    """One-sided Clopper-Pearson upper bound at level 1 - alpha."""
    return 1.0 if k >= n else float(stats.beta.ppf(1 - alpha, k + 1, n - k))


def max_passing_count(n: int, alpha: float, p0: float) -> int:
    k = -1
    while cp_upper(k + 1, n, alpha) < p0:
        k += 1
    return k


def fp_design() -> dict[str, Any]:
    alpha = ALPHA_FP / FAMILIES_FP
    rows = []
    for n in (500, 1000, 1500, 2000):
        k = max_passing_count(n, alpha, P0_FP)
        row = {"n": n, "alpha_per_family": alpha, "max_count_passing": k,
               "cp_upper_at_max_count": cp_upper(k, n, alpha) if k >= 0 else None,
               "size_at_p0": float(stats.binom.cdf(k, n, P0_FP)) if k >= 0 else 0.0}
        for p in (0.001, 0.002, 0.003, 0.005):
            row[f"power_at_{p}"] = float(stats.binom.cdf(k, n, p)) if k >= 0 else 0.0
        rows.append(row)
    unadj = []
    for n in (299, 1000):
        k = max_passing_count(n, ALPHA_FP, P0_FP)
        unadj.append({"n": n, "alpha": ALPHA_FP, "max_count_passing": k,
                      "power_at_0.001": float(stats.binom.cdf(k, n, 0.001))})
    return {"bonferroni_families": FAMILIES_FP, "rows": rows, "unadjusted_reference": unadj}


def band(n: int, p: float, level: float) -> tuple[int, int]:
    lo = int(stats.binom.ppf((1 - level) / 2, n, p))
    hi = int(stats.binom.isf((1 - level) / 2, n, p))
    return lo, hi


def coverage_design() -> dict[str, Any]:
    rows = []
    for n in (500, 1000, 2000):
        lo, hi = band(n, COVERAGE_NOMINAL, COVERAGE_BAND)
        prob_in = float(stats.binom.cdf(hi, n, COVERAGE_NOMINAL) - stats.binom.cdf(lo - 1, n, COVERAGE_NOMINAL))
        row = {"n": n, "band": [lo, hi], "probability_inside_at_0.95": prob_in}
        for p in (0.90, 0.92, 0.93, 0.94, 0.96, 0.97, 0.98):
            row[f"P(reject)_at_{p}"] = 1 - float(stats.binom.cdf(hi, n, p) - stats.binom.cdf(lo - 1, n, p))
        rows.append(row)
    return {"rows": rows, "level": COVERAGE_BAND}


def detection_design() -> dict[str, Any]:
    """Pd of a single line with unknown phase in complex Gaussian noise (Rayleigh / Rice): threshold from P_FA,
    Pd = Q1(sqrt(2 snr), sqrt(-2 ln P_FA)) = ncx2.sf(-2 ln P_FA, 2, 2 snr), snr = |c|^2 / (2 sigma_line^2)
    per line (Marcum Q of order 1). Acceptance: the observed detection count lies in the central 99.9 % binomial
    band at the theoretical Pd; power against a shifted true Pd."""
    pfa = 1e-3
    rows = []
    for snr_db in (6.0, 9.0, 12.0, 15.0):
        snr = 10 ** (snr_db / 10)
        pd = float(stats.ncx2.sf(-2 * __import__("math").log(pfa), 2, 2 * snr))
        for n in (400, 2000):
            lo, hi = band(n, pd, PD_BAND)
            row = {"snr_db": snr_db, "P_FA": pfa, "Pd_theory": pd, "n": n, "band": [lo, hi]}
            for shift in (-0.05, -0.03, 0.03):
                p = min(max(pd + shift, 1e-9), 1 - 1e-9)
                row[f"P(reject)_if_Pd_{shift:+.2f}"] = 1 - float(stats.binom.cdf(hi, n, p) -
                                                               stats.binom.cdf(lo - 1, n, p))
            rows.append(row)
    return {"rows": rows, "level": PD_BAND}


def seeds() -> dict[str, Any]:
    out = {}
    for fam in CALIBRATION_FAMILIES:
        label = f"DSP-LAB M2.4 pre-registration v1 calibration {fam}"
        r = root(label)
        out[fam] = {"label": label, "root": r, "in_spent_list": r in SPENT_ROOTS}
    return {"calibration": out,
            "held_out_label_template": "DSP-LAB M2.4 held-out <family> <freeze commit, 40 hex digits>",
            "derivation": "int(sha256(label).hexdigest()[:16], 16) mod 2^63; per-capture streams "
                          "SeedSequence(root).spawn(n) in a fixed order",
            "spent_roots_excluded": sorted(SPENT_ROOTS),
            "collisions": sum(v["in_spent_list"] for v in out.values())}


def main() -> None:
    t0 = time.perf_counter()
    payload = {"purpose": __doc__.splitlines()[0],
               "constants": {"ALPHA_FP": ALPHA_FP, "FAMILIES_FP": FAMILIES_FP, "P0_FP": P0_FP,
                             "COVERAGE_NOMINAL": COVERAGE_NOMINAL, "COVERAGE_BAND": COVERAGE_BAND,
                             "PD_BAND": PD_BAND},
               "false_reports": fp_design(), "coverage": coverage_design(), "detection": detection_design(),
               "seeds": seeds(),
               "status": "design calculation only; nothing evaluated; no random numbers drawn"}
    payload["provenance"] = C.provenance("round3_preregistration_power.py", t0)
    path = C.write_result("round3_preregistration_power", payload)
    fp = payload["false_reports"]["rows"]
    print("[round3_preregistration_power]")
    for r in fp:
        print(f"  FP n={r['n']}: pass if count <= {r['max_count_passing']} (alpha/family {r['alpha_per_family']:.4f});"
              f" size {r['size_at_p0']:.4f}; power at 0.1 % {r['power_at_0.001']:.3f}, 0.3 % {r['power_at_0.003']:.3f}")
    for r in payload["coverage"]["rows"]:
        print(f"  coverage n={r['n']}: band {r['band']}, P(in | 0.95) = {r['probability_inside_at_0.95']:.4f}, "
              f"P(reject | 0.93) = {r['P(reject)_at_0.93']:.3f}, P(reject | 0.97) = {r['P(reject)_at_0.97']:.3f}")
    for r in payload["detection"]["rows"]:
        print(f"  detection {r['snr_db']} dB: Pd {r['Pd_theory']:.4f}, band {r['band']} of {r['n']}, "
              f"P(reject | Pd - 0.05) = {r['P(reject)_if_Pd_-0.05']:.3f}")
    print(f"  seeds: {payload['seeds']['calibration']}; collisions with spent roots: {payload['seeds']['collisions']}")
    print(f"  wrote {path.relative_to(C.ROOT)} ({payload['provenance']['runtime_s']} s)")


if __name__ == "__main__":
    main()
