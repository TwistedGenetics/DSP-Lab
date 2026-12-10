"""E-T2 round-14 clarifications: per-family protection and provisional supplementary per-family criteria.

NOT the E-T2 experiment. Exact arithmetic only: no capture, no DSP code path, no random number, no root, no seed.
Nothing here is adopted; every rule below marked "option" is a provisional proposal for the independent reviewer.
The registration (docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md, sections 1 to 12) is frozen and not changed.
Report: docs/M2_4_E_T2_CLARIFICATIONS_R14.md.

    PYTHONPATH=src nice -n 10 python scripts/m2_4/e_t2_power_r14.py          # print the result
    PYTHONPATH=src nice -n 10 python scripts/m2_4/e_t2_power_r14.py write    # write the result file once (clean tree)

Written for round 14 without importing scripts/m2_4/e_t2_design_check.py or trusted_gate_power.py: binomial laws
by a ratio recurrence from the mode, normalised (no scipy.stats.binom, no lgamma sums); the per-capture rate by
scipy.integrate.quad over the chi-square law of nu * s (the registered scripts integrate over the gamma law of s).
The model is the registered one (design note docs/M2_4_TRUSTED_DETECTION_GATE.md section 2): m_U unplanned tests (two of them DC and Nyquist, F(1, nu)), m_P
planned-absent interior tests (F(2, nu)), one shared reference scale s = chi2_nu / nu, tests independent given s;
q = m * min p. Defects confined to ONE family are added here: unplanned and planned scales g_U, g_P (the statistic
of a test multiplied by g), a reference with nu_true dof, and contamination (a fraction of captures always trusted).

The two-stage count T2-A with an optional per-family cap ("reject if any family's count over both stages >= c") is
computed exactly by a two-dimensional convolution over families of the joint law of (stage-1 count, total count),
truncated to the non-rejection region.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from scipy import integrate, optimize, signal, special, stats

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "results" / "research" / "m2_4" / "e_t2_power_r14.json"
NU = 1000.0
ALPHA_T = 1e-3
# R5-3 order: family -> (m_U, m_P). Same table as the registration, section 3.
FAMILIES = {"identity": (31, 0), "integer-delay": (31, 0), "single-rate-filter": (31, 0),
            "noise-only": (40, 9), "band-limited": (40, 6), "transition-tone": (43, 4)}
PLANNED = ("noise-only", "band-limited", "transition-tone")
N1, N2 = 2000, 4000                                   # per family, stages 1 and 2 (registered)
REGISTERED = (23, 52)
ALTERNATIVE = (24, 52)
LAW_SIZE_EACH = 0.00025                               # registered size of each law-check band (L1 to L3)
# measured per-capture cost, ms, rectangular, R5-3 order (registration section 11; load 1 to 2) and E-T1's rate
MS_PER_CAPTURE = {"identity": 26.4, "integer-delay": 38.4, "single-rate-filter": 38.4, "noise-only": 47.7,
                  "band-limited": 49.7, "transition-tone": 61.9}
MS_E_T1_LOAD_4 = 69.1


# ------------------------------------------------------------------------------------------------ binomial laws

def binom_pmf(n: int, p: float) -> np.ndarray:
    """Exact Bin(n, p) pmf: ratio recurrence outwards from the mode (every ratio < 1, so no overflow; the far tails
    underflow to 0), then normalised to total mass 1. Relative error about 1e-14 near the bulk; independent of
    scipy.stats.binom (log-space gammaln sums lose about 1e-11 at n = 6000 and are not used)."""
    out = np.zeros(n + 1)
    if p <= 0.0:
        out[0] = 1.0
        return out
    m = min(n, int((n + 1) * p))
    r = p / (1.0 - p)
    out[m] = 1.0
    k = np.arange(m, n, dtype=np.float64)                       # k -> k + 1
    out[m + 1:] = np.cumprod((n - k) / (k + 1.0) * r)
    if m > 0:
        k = np.arange(m, 0, -1, dtype=np.float64)               # k -> k - 1
        out[m - 1::-1] = np.cumprod(k / ((n - k + 1.0) * r))
    return out / math.fsum(out)


def tail(pmf: np.ndarray, k: int) -> float:
    """P(K >= k)."""
    return float(np.sum(pmf[max(k, 0):])) if k < len(pmf) else 0.0


def pooled(rates: dict[str, float], n: int) -> np.ndarray:
    out = np.array([1.0])
    for p in rates.values():
        out = np.convolve(out, binom_pmf(n, p))
    return out


def central_band(pmf: np.ndarray, size: float) -> tuple[int, int]:
    c = np.cumsum(pmf)
    lo = int(np.searchsorted(c, size / 2.0, side="right"))
    up = np.cumsum(pmf[::-1])[::-1]
    hi = int(np.argmax(up <= size / 2.0)) - 1
    return lo, hi


def outside(pmf: np.ndarray, band: tuple[int, int]) -> float:
    lo, hi = band
    return float(np.sum(pmf[:lo])) + tail(pmf, hi + 1)


# ------------------------------------------------------------------------------------------------ per-capture rate

def rate(fam: str, a: float, **defect) -> float:
    """P(q < a) for one capture of family `fam`; q = m * min p over its m = m_U + m_P tests."""
    m_u, m_p = FAMILIES[fam]
    return capture_rate(m_u, m_p, a, **defect)


def capture_rate(m_u: int, m_p: int, a: float, *, n_real: int = 2, g_u: float = 1.0, g_p: float = 1.0,
                 nu_true: float = NU, contamination: float = 0.0) -> float:
    """P(q < a): m_u unplanned tests (n_real of them DC/Nyquist, F(1, nu)), m_p planned-absent interior tests."""
    t = a / (m_u + m_p)
    c2, c1 = float(stats.f.isf(t, 2, NU)), float(stats.f.isf(t, 1, NU))

    def log_none_below(s: float) -> float:
        """log P(no p-value below t | s): an interior test exceeds c*s/g with probability exp(-c*s/g) (chi2_2/2);
        DC and Nyquist (chi2_1) stay below c*s/g with probability erf(sqrt(c*s/(2g)))."""
        lg = (m_u - n_real) * math.log(-math.expm1(-c2 * s / g_u))
        if n_real:
            lg += n_real * math.log(special.erf(math.sqrt(c1 * s / g_u / 2.0)))
        if m_p:
            lg += m_p * math.log(-math.expm1(-c2 * s / g_p))
        return lg

    if math.isinf(nu_true):
        val = -math.expm1(log_none_below(1.0))
    else:
        law = stats.chi2(nu_true)                     # x = nu_true * s
        sd = math.sqrt(2.0 * nu_true)
        lo, hi = max(1e-9, nu_true - 14.0 * sd), nu_true + 16.0 * sd
        val, _ = integrate.quad(lambda x: -math.expm1(log_none_below(x / nu_true)) * law.pdf(x), lo, hi,
                                points=[nu_true], epsabs=0.0, epsrel=1e-11, limit=400)
    return val + contamination * (1.0 - val)


def null_rates(a: float) -> dict[str, float]:
    return {f: rate(f, a) for f in FAMILIES}


def doubling_defect(fam: str, kind: str) -> dict:
    """The defect, confined to `fam`, that doubles that family's rate at alpha_T."""
    base = rate(fam, ALPHA_T)
    if kind == "scale":
        g = optimize.brentq(lambda x: rate(fam, ALPHA_T, g_u=x, g_p=x) - 2 * base, 1.0, 1.5, xtol=1e-12)
        return {"g_u": g, "g_p": g}
    if kind == "planned_scale":
        g = optimize.brentq(lambda x: rate(fam, ALPHA_T, g_p=x) - 2 * base, 1.0, 3.0, xtol=1e-12)
        return {"g_p": g}
    if kind == "nu_true":
        v = optimize.brentq(lambda x: rate(fam, ALPHA_T, nu_true=x) - 2 * base, 20.0, 999.0, xtol=1e-9)
        return {"nu_true": v}
    if kind == "contamination":
        return {"contamination": base / (1.0 - base)}
    raise ValueError(kind)


# ------------------------------------------------------------------------------------------------ T2-A (+ cap)

def two_stage(p_at_alpha: dict[str, float], r1: int, r2: int, cap: int | None = None) -> dict[str, float]:
    """Exact P(reject) of: reject iff K1 >= r1; else reject iff K1 + K2 >= r2 or (cap given) any family's
    stage-1 + stage-2 count >= cap. Families independent; per family Bin(N1, p) then Bin(N2, p)."""
    acc = np.zeros((1, 1))
    acc[0, 0] = 1.0
    for p in p_at_alpha.values():
        b1, b2 = binom_pmf(N1, p)[:r1], binom_pmf(N2, p)[:r2]
        g = np.zeros((r1, r2))                         # g[a1, t] = P(A1 = a1, A1 + A2 = t)
        for a1 in range(r1):
            g[a1, a1:] = b1[a1] * b2[:r2 - a1]
        if cap is not None:
            g[:, cap:] = 0.0
        acc = signal.convolve2d(acc, g)[:r1, :r2]
    s1 = pooled(p_at_alpha, N1)
    stop = tail(s1, r1)
    accept = float(acc.sum())
    return {"reject": 1.0 - accept, "reject_at_stage_1": stop, "reject_at_stage_2": 1.0 - accept - stop,
            "continue_to_stage_2": 1.0 - stop, "expected_captures": 6 * N1 + 6 * N2 * (1.0 - stop)}


def one_family(p0: dict[str, float], fam: str, ratio: float) -> dict[str, float]:
    return {f: (ratio * v if f == fam else v) for f, v in p0.items()}


def minmax(values: list[float]) -> list[float]:
    return [min(values), max(values)]


# ------------------------------------------------------------------------------------------------ the tables

def compute() -> dict:
    out: dict = {"status": "exact arithmetic for review; not E-T2; nothing adopted; no root, no seed, no capture"}
    p0 = null_rates(ALPHA_T)
    out["null_rate_at_alpha_T"] = p0

    # 1. thresholds (23, 52) against (24, 52), all families scaled together
    designs = {}
    for r1, r2 in (REGISTERED, ALTERNATIVE):
        d = {}
        for ratio in (1.0, 1.5, 2.0, 3.0):
            d[str(ratio)] = two_stage({f: ratio * v for f, v in p0.items()}, r1, r2)
        d["one_family_doubled"] = {f: two_stage(one_family(p0, f, 2.0), r1, r2)["reject"] for f in FAMILIES}
        designs[f"({r1}, {r2})"] = d
    out["designs"] = designs

    # 2. power against inflation confined to one family (T2-A alone), ratio grid
    ratios = (1.5, 2.0, 3.0, 4.0, 5.0, 10.0)
    out["one_family_T2A_power"] = {str(r): minmax([two_stage(one_family(p0, f, r), *REGISTERED)["reject"]
                                                   for f in FAMILIES]) for r in ratios}

    # 3. which defects confined to one family do the registered rules see? (each sized to double that family at
    #    alpha_T; L3 = registered per-family band at q < 0.1 on stage 1)
    rates_01 = null_rates(0.1)
    rates_001 = null_rates(0.01)
    bands = {}
    for f in FAMILIES:
        bands[f] = {"L3_stage1_q0.1": central_band(binom_pmf(N1, rates_01[f]), LAW_SIZE_EACH),
                    "L3x_both_q0.1": central_band(binom_pmf(N1 + N2, rates_01[f]), LAW_SIZE_EACH),
                    "L3x_both_q0.1_size_1e-4": central_band(binom_pmf(N1 + N2, rates_01[f]), 1e-4),
                    "L4x_both_q0.01": central_band(binom_pmf(N1 + N2, rates_001[f]), LAW_SIZE_EACH)}
    out["per_family_law_bands"] = {f: {k: list(v) for k, v in b.items()} for f, b in bands.items()}
    law_n = {"L3_stage1_q0.1": (N1, rates_01), "L3x_both_q0.1": (N1 + N2, rates_01),
             "L3x_both_q0.1_size_1e-4": (N1 + N2, rates_01), "L4x_both_q0.01": (N1 + N2, rates_001)}
    out["per_family_law_band_sizes"] = {
        f: {k: outside(binom_pmf(law_n[k][0], law_n[k][1][f]), band) for k, band in b.items()}
        for f, b in bands.items()}

    caps = (15, 16, 17, 18)
    defects = {}
    for kind in ("scale", "planned_scale", "nu_true", "contamination"):
        fams = PLANNED if kind == "planned_scale" else tuple(FAMILIES)
        rows = {}
        for f in fams:
            dfx = doubling_defect(f, kind)
            ra, r01, r001 = rate(f, ALPHA_T, **dfx), rate(f, 0.1, **dfx), rate(f, 0.01, **dfx)
            pa = {g: (ra if g == f else v) for g, v in p0.items()}
            rows[f] = {"defect": dfx, "ratio_at_alpha_T": ra / p0[f], "ratio_at_0.1": r01 / rates_01[f],
                       "ratio_at_0.01": r001 / rates_001[f],
                       "T2A": two_stage(pa, *REGISTERED)["reject"],
                       "L3_stage1_q0.1": outside(binom_pmf(N1, r01), bands[f]["L3_stage1_q0.1"]),
                       "L3x_both_q0.1": outside(binom_pmf(N1 + N2, r01), bands[f]["L3x_both_q0.1"]),
                       "L3x_both_q0.1_size_1e-4": outside(binom_pmf(N1 + N2, r01),
                                                          bands[f]["L3x_both_q0.1_size_1e-4"]),
                       "L4x_both_q0.01": outside(binom_pmf(N1 + N2, r001), bands[f]["L4x_both_q0.01"]),
                       "cap_alone": {str(c): tail(binom_pmf(N1 + N2, ra), c) for c in caps}}
        defects[kind] = rows
    out["one_family_defects"] = defects

    # 4. option C: a per-family cap on the count at alpha_T over both stages, with T2-A, exact
    cap_tab = {}
    for r1, r2 in (REGISTERED, ALTERNATIVE):
        for c in caps:
            key = f"({r1}, {r2}) + cap {c}"
            row = {"size_joint": two_stage(p0, r1, r2, c)["reject"],
                   "cap_size_alone_any_family": 1.0 - float(np.prod([1.0 - tail(binom_pmf(N1 + N2, v), c)
                                                                     for v in p0.values()])),
                   "power_all_doubled": two_stage({f: 2 * v for f, v in p0.items()}, r1, r2, c)["reject"]}
            for r in ratios:
                row[f"power_one_family_{r}"] = minmax([two_stage(one_family(p0, f, r), r1, r2, c)["reject"]
                                                       for f in FAMILIES])
            cap_tab[key] = row
    out["option_cap"] = cap_tab

    # 5. what a per-family test at alpha_T with power 0.8 against a doubled family would need (one-sided,
    #    Bonferroni 0.01/6 per family), fixed n per family; cost at the measured rates
    need = {}
    for level, target in ((0.01 / 6, 0.8), (0.01 / 6, 0.95)):
        pm = max(p0.values())
        n = 1000
        while True:
            b0 = binom_pmf(n, pm)
            up = np.cumsum(b0[::-1])[::-1]
            c = int(np.argmax(up <= level))
            pw = min(tail(binom_pmf(n, 2 * p0[f]), c) for f in FAMILIES)
            if pw >= target:
                break
            n += 1000
        minutes = n * sum(MS_PER_CAPTURE.values()) / 6e4
        need[f"level {level:.6f}, power {target}"] = {
            "n_per_family": n, "critical_count": c, "power_min_over_families": pw, "captures_total": 6 * n,
            "cpu_minutes_measured_rate": minutes, "cpu_minutes_E_T1_rate": 6 * n * MS_E_T1_LOAD_4 / 6e4}
    out["per_family_alpha_T_test_requirement"] = need

    # 6. hann arm H3 (registered: reject iff >= 17 of the 6000 hann captures, three families) when one family's
    #    hann capture rate is doubled; the other two at alpha_T (the upper end of their null)
    out["hann_H3_one_family"] = {str(r): tail(np.convolve(np.convolve(binom_pmf(N1, r * ALPHA_T),
                                                                      binom_pmf(N1, ALPHA_T)),
                                                          binom_pmf(N1, ALPHA_T)), 17) for r in (1.0, 2.0, 3.0, 5.0)}

    # 7. overall false-rejection probability (union bound), registered and with the options
    law_reg, hann_reg = 0.001846, 0.001323            # registered sizes (registration section 6), not recomputed
    sizes = out["per_family_law_band_sizes"]
    l3x = sum(v["L3x_both_q0.1"] for v in sizes.values())
    l3x_small = sum(v["L3x_both_q0.1_size_1e-4"] for v in sizes.values())
    t2a = {k: designs[k]["1.0"]["reject"] for k in designs}
    packages = {
        "registered (23, 52)": t2a["(23, 52)"] + law_reg + hann_reg,
        "(24, 52)": t2a["(24, 52)"] + law_reg + hann_reg,
        "(24, 52) + cap 17": cap_tab["(24, 52) + cap 17"]["size_joint"] + law_reg + hann_reg,
        "(24, 52) + cap 17 + L3x (1e-4 each)": cap_tab["(24, 52) + cap 17"]["size_joint"] + law_reg + hann_reg
        + l3x_small,
        "(24, 52) + cap 17 + L3x (2.5e-4 each)": cap_tab["(24, 52) + cap 17"]["size_joint"] + law_reg + hann_reg
        + l3x,
        "(24, 52) + cap 18 + L3x (1e-4 each)": cap_tab["(24, 52) + cap 18"]["size_joint"] + law_reg + hann_reg
        + l3x_small,
        "(23, 52) + L3x (1e-4 each)": t2a["(23, 52)"] + law_reg + hann_reg + l3x_small,
    }
    out["overall_union_bound"] = {"packages": packages, "L3x_sum_of_six_sizes": {"2.5e-4": l3x, "1e-4": l3x_small},
                                  "law_and_hann_parts": {"law_L1_L3": law_reg, "hann_H1_H3": hann_reg,
                                                         "note": "registered sizes (registration section 6)"}}
    return out


def provenance() -> dict:
    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, check=False).stdout.strip()
    return {"git_head": git("rev-parse", "HEAD"), "worktree_clean": git("status", "--porcelain") == "",
            "python": sys.version.split()[0], "numpy": np.__version__, "scipy": __import__("scipy").__version__,
            "loadavg": Path("/proc/loadavg").read_text().split()[:3] if Path("/proc/loadavg").exists() else None,
            "command": "PYTHONPATH=src nice -n 10 python scripts/m2_4/e_t2_power_r14.py write"}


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
        OUT.write_text(json.dumps({"result": res, "provenance": prov}, indent=1, default=float) + "\n",
                       encoding="utf-8")
    print(json.dumps(res, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
