"""E-T2 round-15 final comparison: the registered design against the supplementary per-family options.

NOT the E-T2 experiment. Exact arithmetic only: no capture, no DSP code path, no random number, no root, no seed.
Nothing is adopted. The registration (docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md, sections 1 to 12) is frozen
and unchanged; every package other than "registered" is EXPLORATORY and would need a new registration (frozen hash)
before any run. Report: docs/M2_4_E_T2_FINAL_COMPARISON_R15.md.

    PYTHONPATH=src nice -n 10 python scripts/m2_4/e_t2_final_r15.py          # print
    PYTHONPATH=src nice -n 10 python scripts/m2_4/e_t2_final_r15.py write    # write once, on a clean tree

It reuses round 14's exact building blocks (scripts/m2_4/e_t2_power_r14.py: binomial laws by recurrence, the per-capture
rate by quadrature, the exact two-stage law with a per-family cap) and adds, for each package:
  - the exact decision thresholds (integers);
  - the probability of a false rejection at H0: T2-A with the cap exactly (joint), then the union bound with the
    registered law (L1-L3) and hann (H1-H3) sizes and the per-family law bands;
  - per family: the probability that a rule naming that family fires at H0 (the registered L3 band, the cap's tail
    over both stages, and the option's band), and its union;
  - power against inflation confined to one family (x1.5 to x10), and against each one-family defect sized to double
    that family's rate at alpha_T (noise scale, planned-fit scale, reference degrees of freedom, rare anomaly). For
    a package whose rules are T2-A(+cap) and bands (the registered L3 and the option's L3x), the exact joint is not
    computed (the bands count q < 0.1, which contains every q < alpha_T capture); the lower bound max(...) and the
    upper bound min(1, sum) are given;
  - expected captures at H0 and at a global doubling (stage 2 drawn or not), and CPU minutes at the registered
    per-capture rates.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e_t2_power_r14 as R  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "results" / "research" / "m2_4" / "e_t2_final_r15.json"
LAW_REG, HANN_REG = 0.001846, 0.001323            # registered sizes (registration section 6), not recomputed
L3X_SIZE = 1e-4                                   # each per-family band of options B / P1 / P2
RATIOS = (1.5, 2.0, 3.0, 4.0, 5.0, 10.0)

PACKAGES = {   # name -> (r1, r2, cap or None, per-family band or not, registered?)
    "registered (23, 52)": (23, 52, None, False, True),
    "(24, 52)": (24, 52, None, False, False),
    "A: (23, 52) + scope statement and per-family upper bounds reported": (23, 52, None, False, False),
    "B: (23, 52) + L3x": (23, 52, None, True, False),
    "C: (24, 52) + cap 17": (24, 52, 17, False, False),
    "P1: (24, 52) + cap 17 + L3x": (24, 52, 17, True, False),
    "P2: (24, 52) + cap 18 + L3x": (24, 52, 18, True, False),
}


def compute() -> dict:
    out: dict = {"status": "exact arithmetic for review; not E-T2; nothing adopted; no root, no seed, no capture",
                 "registered_package": "registered (23, 52)",
                 "exploratory_packages": [k for k, v in PACKAGES.items() if not v[4]]}
    p0 = R.null_rates(R.ALPHA_T)
    r01 = R.null_rates(0.1)
    bands = {f: R.central_band(R.binom_pmf(R.N1 + R.N2, r01[f]), L3X_SIZE) for f in R.FAMILIES}
    band_size = {f: R.outside(R.binom_pmf(R.N1 + R.N2, r01[f]), bands[f]) for f in R.FAMILIES}
    # the REGISTERED per-family law band L3 (q < 0.1, stage 1, size 2.5e-4 each; part of L1-L3 in every package)
    l3 = {f: R.central_band(R.binom_pmf(R.N1, r01[f]), R.LAW_SIZE_EACH) for f in R.FAMILIES}
    l3_size = {f: R.outside(R.binom_pmf(R.N1, r01[f]), l3[f]) for f in R.FAMILIES}
    defects = {}
    for kind in ("scale", "planned_scale", "nu_true", "contamination"):
        fams = R.PLANNED if kind == "planned_scale" else tuple(R.FAMILIES)
        defects[kind] = {f: R.doubling_defect(f, kind) for f in fams}
    ms_total = sum(R.MS_PER_CAPTURE.values()) / 6.0          # mean ms a capture over the six families

    pk_out = {}
    for name, (r1, r2, cap, band, registered) in PACKAGES.items():
        h0 = R.two_stage(p0, r1, r2, cap)
        g2 = R.two_stage({f: 2 * v for f, v in p0.items()}, r1, r2, cap)
        band_total = sum(band_size.values()) if band else 0.0
        row = {"registered": registered,
               "thresholds": {"stage_1_reject_if_K1_at_least": r1, "stage_2_reject_if_K1_plus_K2_at_least": r2,
                              "per_family_cap_reject_if_count_at_least": cap,
                              "per_family_band_q_below_0.1_over_6000": ({f: list(b) for f, b in bands.items()} if band else None),
                              "registered_L3_band_q_below_0.1_stage_1": {f: list(b) for f, b in l3.items()},
                              "registered_law_and_hann_rules": "L1-L3 and H1-H3 as registered (section 6), unchanged"},
               "false_rejection": {"T2A_plus_cap_joint_exact": h0["reject"], "at_stage_1": h0["reject_at_stage_1"],
                                   "law_L1_L3_registered": LAW_REG, "hann_H1_H3_registered": HANN_REG,
                                   "per_family_bands_sum": band_total,
                                   "overall_union_bound": h0["reject"] + LAW_REG + HANN_REG + band_total},
               "per_family_false_rejection": {}, "power_global": {}, "power_one_family": {},
               "power_one_family_defect": {},
               "captures": {"expected_H0": h0["expected_captures"], "expected_all_doubled": g2["expected_captures"],
                            "maximum": 6 * (R.N1 + R.N2),
                            "cpu_minutes_H0_registered_rates": h0["expected_captures"] * ms_total / 6e4,
                            "cpu_minutes_maximum_registered_rates": 6 * (R.N1 + R.N2) * ms_total / 6e4,
                            "added_by_the_option": 0}}
        for f, p in p0.items():
            capf = R.tail(R.binom_pmf(R.N1 + R.N2, p), cap) if cap is not None else 0.0
            bf = band_size[f] if band else 0.0
            row["per_family_false_rejection"][f] = {"registered_L3": l3_size[f], "cap_alone": capf, "band": bf,
                                                    "union": min(1.0, l3_size[f] + capf + bf)}
        for ratio in (1.5, 2.0, 3.0):
            row["power_global"][str(ratio)] = R.two_stage({f: ratio * v for f, v in p0.items()}, r1, r2, cap)["reject"]
        for ratio in RATIOS:
            row["power_one_family"][str(ratio)] = R.minmax([R.two_stage(R.one_family(p0, f, ratio), r1, r2, cap)["reject"]
                                                            for f in R.FAMILIES])
        for kind, fams in defects.items():
            lows, highs, t2s, bs, ls = [], [], [], [], []
            for f, dfx in fams.items():
                ra, rq = R.rate(f, R.ALPHA_T, **dfx), R.rate(f, 0.1, **dfx)
                t2 = R.two_stage({g: (ra if g == f else v) for g, v in p0.items()}, r1, r2, cap)["reject"]
                b = R.outside(R.binom_pmf(R.N1 + R.N2, rq), bands[f]) if band else 0.0
                lr = R.outside(R.binom_pmf(R.N1, rq), l3[f])
                t2s.append(t2); bs.append(b); ls.append(lr)
                lows.append(max(t2, b, lr)); highs.append(min(1.0, t2 + b + lr))
            row["power_one_family_defect"][kind] = {"T2A_plus_cap": R.minmax(t2s), "band": R.minmax(bs),
                                                    "registered_L3": R.minmax(ls),
                                                    "package_lower_bound": R.minmax(lows),
                                                    "package_upper_bound": R.minmax(highs)}
        pk_out[name] = row
    out["packages"] = pk_out
    out["defects_doubling_one_family"] = {k: {f: v for f, v in d.items()} for k, d in defects.items()}
    out["null_rate_at_alpha_T"] = p0
    out["hann_arm"] = {"registered": "H1 per planned-absent bin p < 0.1 in [147, 257]; H2 p < 0.01 in [5, 41]; H3 hann "
                                     "trusted captures <= 16 of 6000; size <= 0.001323 (registered)"}
    # H3 against one family's hann rate multiplied (the other two at alpha_T), as round 14
    out["hann_arm"]["H3_power_one_family_rate_multiplied"] = {
        str(r): R.tail(np.convolve(np.convolve(R.binom_pmf(R.N1, r * R.ALPHA_T), R.binom_pmf(R.N1, R.ALPHA_T)),
                                   R.binom_pmf(R.N1, R.ALPHA_T)), 17) for r in (1.0, 2.0, 3.0, 5.0)}
    return out


def provenance() -> dict:
    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, check=False).stdout.strip()
    return {"git_head": git("rev-parse", "HEAD"), "worktree_clean": git("status", "--porcelain") == "",
            "python": sys.version.split()[0], "numpy": np.__version__, "scipy": __import__("scipy").__version__,
            "loadavg": Path("/proc/loadavg").read_text().split()[:3] if Path("/proc/loadavg").exists() else None,
            "command": "PYTHONPATH=src nice -n 10 python scripts/m2_4/e_t2_final_r15.py write"}


def main(argv: list[str]) -> int:
    t0 = time.perf_counter()
    res = compute()
    res["seconds"] = time.perf_counter() - t0
    if len(argv) > 1 and argv[1] == "write":
        if OUT.exists():
            raise SystemExit("result exists: never overwritten")
        prov = provenance()
        if not prov["worktree_clean"]:
            raise SystemExit("written on a clean committed tree only")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({"result": res, "provenance": prov}, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
