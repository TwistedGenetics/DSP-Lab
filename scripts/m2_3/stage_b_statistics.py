#!/usr/bin/env python3
"""M2.3 Stage B statistical study (pre-registered: docs/M2_3_STAGE_B_PREREGISTRATION.md section 4; run once).

Criteria ST-1 .. ST-6 (SB-11) and the runtime criterion SB-10, exactly as pre-registered, with amendment 1 (which does
not touch this study). The seed root is derived from the commit that first added the pre-registration document; the
spent-root list is checked. Configuration 8.0.0 (candidate) is active throughout. Run on a clean committed tree:

  python scripts/m2_3/stage_b_statistics.py --out results/m2.3/stage_b/statistics.json

A failed criterion is reported as failed; the study is not rerun with other seeds or thresholds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import scipy  # noqa: E402
from scipy import optimize, stats  # noqa: E402

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import lines as L  # noqa: E402
from dsp_lab.reference import folding as RF  # noqa: E402

PREREG = "docs/M2_3_STAGE_B_PREREGISTRATION.md"
LABEL = "DSP-LAB M2.3 Stage B validation|"
SPENT_LISTED = [6811335227627918038, 8688658170942165211, 1309319215251134699, 20261202, 2026120402, 2026120403]
FS = F(48000)
N = 4096
SIGMA = 0.01
PFA = 0.01
ALPHA = 0.001


def _git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def seed_root() -> dict:
    commit = _git("log", "--diff-filter=A", "--format=%H", "--", PREREG).splitlines()[-1]
    fz = json.loads((ROOT / "results/m2.2/cycle3/FROZEN.json").read_text(encoding="utf-8"))
    spent = set(SPENT_LISTED) | {int(fz["calibration_seed_root"])} | {int(r) for r in fz["spent_roots"]}
    label = LABEL + commit
    root = int.from_bytes(hashlib.sha256(label.encode()).digest()[:8], "big") >> 1
    if root in spent:
        label += "|1"
        root = int.from_bytes(hashlib.sha256(label.encode()).digest()[:8], "big") >> 1
    return {"preregistration_commit": commit, "label": label, "root": root, "spent_checked": sorted(spent)}


def cp(k: int, n: int, alpha: float, side: str) -> tuple[float, float]:
    """Clopper-Pearson: two-sided (alpha split) or one-sided upper/lower bound at level 1 - alpha."""
    if side == "two":
        lo = 0.0 if k == 0 else float(stats.beta.ppf(alpha / 2, k, n - k + 1))
        hi = 1.0 if k == n else float(stats.beta.ppf(1 - alpha / 2, k + 1, n - k))
        return lo, hi
    if side == "upper":
        return 0.0, 1.0 if k == n else float(stats.beta.ppf(1 - alpha, k + 1, n - k))
    return (0.0 if k == 0 else float(stats.beta.ppf(alpha, k, n - k + 1))), 1.0


def cplx(a: float, ph: float) -> complex:
    return a * complex(math.cos(ph), math.sin(ph))


FAMILIES = {
    "A": {"weighting": "rectangular", "noise": "reference",
          "lines": [(F(0), 0.05 + 0j), (F(37, N) * FS, cplx(1.0, 0.3)), (F(203, N) * FS, cplx(0.3, -1.1)),
                    (F(811, N) * FS, cplx(0.1, 2.0)), (FS / 2, -0.02 + 0j)]},
    "B": {"weighting": "rectangular", "noise": "reference",
          "lines": [(F(373, 10 * N) * FS, cplx(1.0, 0.3)), (F(20371, 100 * N) * FS, cplx(0.3, -1.1)),
                    (F(81145, 100 * N) * FS, cplx(0.1, 2.0)), (F(15002, 10 * N) * FS, cplx(0.05, -2.5))]},
}
FAMILIES["C"] = {**FAMILIES["B"], "weighting": "hann"}
FAMILIES["D"] = {"weighting": "hann", "noise": "reference",
                 "lines": [(F(3002, 10 * N) * FS, cplx(0.5, 0.7)), (F(3017, 10 * N) * FS, cplx(0.2, -0.4)),
                           (F(373, 10 * N) * FS, cplx(1.0, 0.3)), (F(81145, 100 * N) * FS, cplx(0.1, 2.0))]}
FAMILIES["E"] = {**FAMILIES["C"], "noise": "residual"}
FAM_INDEX = {k: i for i, k in enumerate("ABCDE")}


def run_family(root: int, fam: str, n_trials: int, zero: bool = False, extra=None, stream: int = 0):
    """Yield measurements of n_trials noisy captures of family ``fam`` (amplitudes 0 when ``zero``)."""
    spec = FAMILIES[fam]
    comps = [(f, 0j if zero else c) for f, c in spec["lines"]]
    x0 = RF.sampled(comps + (extra or []), FS, N)
    freqs = [f for f, _ in spec["lines"]]
    for t in range(n_trials):
        rng = np.random.default_rng([root, FAM_INDEX[fam] + 10 * stream, t])
        e = SIGMA * rng.standard_normal(N)
        nr = SIGMA * rng.standard_normal(N)
        yield L.measure(x0 + e, FS, freqs, weighting=spec["weighting"],
                        noise=nr if spec["noise"] == "reference" else None), comps


def st1_st2(root: int, n: int) -> dict:
    out, ztests, cover = {}, [], []
    for fam in "ABCDE":
        thetas, coverage, G, kinds, truth = [], None, None, None, None
        for m, comps in run_family(root, fam, n):
            if G is None:
                G = m.covariance / m.noise["sigma2"]
                kinds = [r["kind"] for r in m.lines]
                truth = []
                for (_, c), k in zip(comps, kinds):
                    truth += [c.real] if k != "interior" else [c.real, c.imag]
                truth = np.array(truth)
                coverage = [0] * len(m.lines)
            thetas.append(m.theta.copy())
            for i, (rec, (_, c)) in enumerate(zip(m.lines, comps)):
                if rec["amplitude_interval"]["low"] <= abs(c) <= rec["amplitude_interval"]["high"]:
                    coverage[i] += 1
        th = np.array(thetas)
        sd = np.sqrt(SIGMA ** 2 * np.diag(G))
        z = (th - truth) / sd
        s2 = z.var(axis=0, ddof=1)
        ztests += [(fam, j, float(v)) for j, v in enumerate(s2)]
        # u of |c| with the true sigma (delta method), for the |c|/u >= 10 selection of ST-2
        for i, (_f, c) in enumerate(comps):
            idx = [j for j, (li, _) in enumerate(m.columns) if li == i]
            C = SIGMA ** 2 * G[np.ix_(idx, idx)]
            if len(idx) == 2:
                g = np.array([c.real, c.imag]) / abs(c)
                u = math.sqrt(g @ C @ g)
            else:
                u = math.sqrt(C[0, 0])
            cover.append((fam, i, abs(c) / u, coverage[i]))
        out[fam] = {"coefficient_variance_ratio": [float(v) for v in s2]}
    K = len(ztests)
    a = ALPHA / K
    lo, hi = stats.chi2.ppf(a / 2, n - 1) / (n - 1), stats.chi2.ppf(1 - a / 2, n - 1) / (n - 1)
    st1_fail = [t for t in ztests if not (lo <= t[2] <= hi)]
    sel = [c for c in cover if c[2] >= 10]
    Lc = len(sel)
    st2_rows = []
    for fam, i, snr, k in sel:
        clo, chi = cp(k, n, ALPHA / Lc, "two")
        st2_rows.append({"family": fam, "line": i, "snr_true": snr, "covered": k, "n": n, "cp_interval": [clo, chi],
                         "pass": clo <= 0.95 <= chi})
    return {"ST-1": {"tests": K, "alpha_per_test": a, "variance_ratio_interval": [lo, hi],
                     "families": out, "failures": st1_fail, "pass": not st1_fail},
            "ST-2": {"lines_tested": Lc, "alpha_per_line": ALPHA / Lc, "rows": st2_rows,
                     "excluded_low_snr": [c[:3] for c in cover if c[2] < 10],
                     "pass": all(r["pass"] for r in st2_rows)}}


def st3(root: int, n: int) -> dict:
    rows = {}
    for fam in "ABCE":
        k = 0
        for m, _ in run_family(root, fam, n, zero=True, stream=1):
            k += any(r["detection"]["detected"] for r in m.lines)
        lo, hi = cp(k, n, ALPHA, "upper")
        rows[fam] = {"noise_model": FAMILIES[fam]["noise"], "false_alarm_captures": k, "n": n, "rate": k / n,
                     "cp_upper": hi, "pass": hi <= 2 * PFA}
    return {"ST-3": {"rows": rows, "criterion": "one-sided CP upper bound (alpha 0.001) <= 0.02",
                     "pass": all(r["pass"] for r in rows.values())}}


def st4(root: int, n: int) -> dict:
    f = F(20371, 100 * N) * FS
    ph = -1.1
    m0 = L.measure(np.random.default_rng(0).standard_normal(N), FS, [f], weighting="hann",
                   noise=np.random.default_rng(1).standard_normal(N))
    G = m0.covariance / m0.noise["sigma2"]
    u = np.array([math.cos(ph), math.sin(ph)])
    q = float(u @ np.linalg.solve(G, u)) / SIGMA ** 2      # lambda = A^2 q
    nu = N - 1
    thr = stats.f.isf(PFA, 2, nu)
    rows = {}
    for target in (0.5, 0.9):
        lam = optimize.brentq(lambda l_: stats.ncf.sf(thr, 2, nu, l_) - target, 1e-6, 500.0, xtol=1e-12)
        A = math.sqrt(lam / q)
        x0 = RF.sampled([(f, cplx(A, ph))], FS, N)
        k = 0
        for t in range(n):
            rng = np.random.default_rng([root, 100 + int(target * 10), t])
            e = SIGMA * rng.standard_normal(N)
            nr = SIGMA * rng.standard_normal(N)
            m = L.measure(x0 + e, FS, [f], weighting="hann", noise=nr)
            k += bool(m.lines[0]["detection"]["detected"])
        lo, hi = cp(k, n, ALPHA / 2, "two")
        rows[str(target)] = {"amplitude": A, "noncentrality": lam, "detected": k, "n": n, "rate": k / n,
                             "cp_interval": [lo, hi], "pass": lo <= target <= hi}
    return {"ST-4": {"rows": rows, "pass": all(r["pass"] for r in rows.values())}}


def st5_st6(root: int, n5: int, n6: int) -> dict:
    rows = {}
    for fam in "BC":
        k = 0
        for m, _ in run_family(root, fam, n5, stream=2):
            k += m.status == L.UNMODELLED
        lo, hi = cp(k, n5, ALPHA, "upper")
        rows[fam] = {"flagged": k, "n": n5, "rate": k / n5, "cp_upper": hi, "pass": hi <= 0.005}
    k = 0
    for m, _ in run_family(root, "C", n6, extra=[(F(12036, 10 * N) * FS, SIGMA + 0j)], stream=3):
        k += m.status == L.UNMODELLED
    lo, _hi = cp(k, n6, ALPHA, "lower")
    return {"ST-5": {"rows": rows, "pass": all(r["pass"] for r in rows.values())},
            "ST-6": {"flagged": k, "n": n6, "rate": k / n6, "cp_lower": lo, "pass": lo >= 0.95}}


def sb10() -> dict:
    n = 65536
    rng = np.random.default_rng(12345)
    bins = sorted({F(int(b), 10) for b in rng.choice(np.arange(200, 320000, 50), 64, replace=False)})
    freqs = [b / n * FS for b in bins]
    x = rng.standard_normal(n)
    times = []
    for _ in range(5):
        t = time.perf_counter()
        L.measure(x, FS, freqs, weighting="hann")
        times.append(time.perf_counter() - t)
    med = sorted(times)[2]
    return {"SB-10": {"n": n, "lines": len(freqs), "seconds": times, "median_s": med, "pass": med <= 5.0}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--smoke", action="store_true",
                    help="mechanics check only: unregistered root 1 and 20 trials per family; NOT evidence")
    a = ap.parse_args(argv)
    head, clean = _git("rev-parse", "HEAD"), _git("status", "--porcelain") == ""
    seeds = {"root": 1, "smoke": True, "note": "unregistered root; not evidence"} if a.smoke else seed_root()
    k = 100 if a.smoke else 1                       # sample-size divisor for the smoke check
    t0 = time.perf_counter()
    with config.use(config.load("8.0.0")):
        res = {}
        res.update(st1_st2(seeds["root"], 2000 // k))
        res.update(st3(seeds["root"], 4000 // k))
        res.update(st4(seeds["root"], 2000 // k))
        res.update(st5_st6(seeds["root"], 4000 // k, 2000 // k))
        res.update(sb10())
    rec = {"purpose": __doc__.splitlines()[0] + (" - SMOKE CHECK, NOT EVIDENCE" if a.smoke else ""),
           "provenance": {"commit": head, "working_tree_clean": clean, "configuration": "8.0.0",
                          "configuration_sha256": config.load("8.0.0").sha256, "python": platform.python_version(),
                          "numpy": np.__version__, "scipy": scipy.__version__,
                          "platform": f"{sys.platform}-{platform.machine()}",
                          "threads": "OMP_NUM_THREADS / OPENBLAS_NUM_THREADS as set by the caller"},
           "seeds": seeds, "results": res, "seconds": round(time.perf_counter() - t0, 1)}
    rec["SB-11_pass"] = all(res[k]["pass"] for k in ("ST-1", "ST-2", "ST-3", "ST-4", "ST-5", "ST-6"))
    rec["SB-10_pass"] = res["SB-10"]["pass"]
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"commit": head, "clean": clean, "root": seeds["root"],
                      **{k: res[k]["pass"] for k in res}, "seconds": rec["seconds"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
