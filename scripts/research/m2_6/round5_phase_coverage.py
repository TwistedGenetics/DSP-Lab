"""M2.6 round 5, experiment E5-P: coverage of phase intervals at low SNR (LIM-104).

Pre-registration: docs/M2_6_IMPLEMENTATION_PLAN.md section 5.3 (commit 93595d7) and its amendment 1 (commit 52332c9),
both committed before this script was written. Rules P1-P4 (conditional interval and the delta-method defect) and
C1-C3 (calibrated arcsin interval) are evaluated exactly as registered. Exploratory research: not binding evidence.

Model: c_hat = rho e^{j psi} + (n1 + j n2), n1, n2 ~ N(0, 1) independent; psi = 0.7 rad; T = 4000 trials per SNR; the
same draws for every interval. The reference functions are called with the identity covariance.

Predictions are computed before any random number is drawn:
- delta: E.phase_interval_coverage(rho, 0.95, "delta") (round 4);
- conditional: Rice-density quadrature in r = r0 + v^2 with SciPy's Rice and von Mises laws, half-width h(r) from the
  reference function (Gauss-Legendre 48 and 96 nodes; the difference is recorded);
- calibrated: 2 Phi(q) - 1 - int_{-q}^{q} phi(y) Phi(-sqrt(q^2 - y^2) - rho) dy by scipy.integrate.quad.

Seed root 3236298130695892696 = int(SHA-256(SEED_LABEL)[:16 hex], 16) mod 2^63; streams SeedSequence(root,
spawn_key=(2, i)), i the SNR index. Run once on a clean committed tree:
  OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round5_phase_coverage.py
The script refuses to overwrite an existing result file.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"  # forced: several processes share a 2-CPU machine

import hashlib  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import scipy.integrate  # noqa: E402
import scipy.special  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import RESULTS, write_json  # noqa: E402

from dsp_lab.reference import estimators as E  # noqa: E402

NAME = "round5_phase_coverage"
SEED_LABEL = ("DSP-LAB M2.6 research round 5b phase-interval coverage at low SNR (checkpoint 19; exploratory, "
              "not pre-registered evidence)")
SEED_ROOT = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63)
# docs/MATHEMATICAL_CONTRACTS.md "Seeds" (rounds 2-5, C-E research list) and the two pre-registrations
SPENT = {2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
         424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
         1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
         1309319215251134699, 569177142998195345, 3476959494557341653,
         6720007954351585845, 6578885290113052349, 7532007681253041688, 4369278130279365780,      # rounds 4 and 5
         4946591704028248134, 1058174003571135471}                                               # fixture roots
RESERVED = {837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906, 8456843351981038264,
            1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
            491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
            7232007805453073452, 6276149275515170723, 7837581508907984706}
assert SEED_ROOT == 3236298130695892696 and SEED_ROOT not in SPENT | RESERVED

LEVEL = 0.95
SNRS = (1.5, 2.0, 3.0, 4.0, 5.5, 8.0)
TRIALS = 4000
PSI = 0.7
I2 = np.eye(2)
A_SNR = E.PHASE_CONDITIONAL_SNR_FRACTION * (1 - LEVEL)
A_PH = (1 - LEVEL) - A_SNR


def log(msg: str) -> None:
    print(msg, flush=True)


def cp_two_sided(k: int, n: int, level: float) -> list[float]:
    a = 1 - level
    lo = float(scipy.stats.beta.ppf(a / 2, k, n - k + 1)) if k > 0 else 0.0
    hi = float(scipy.stats.beta.ppf(1 - a / 2, k + 1, n - k)) if k < n else 1.0
    return [lo, hi]


def cp_upper(k: int, n: int, level: float) -> float:
    return 1.0 if k >= n else float(scipy.stats.beta.ppf(level, k + 1, n - k))


def predict_conditional(rho: float, npts: int) -> float:
    r0 = math.sqrt(-2 * math.log(A_SNR))
    vmax = math.sqrt(max(rho, r0) + 10.0 - r0)
    t, w = np.polynomial.legendre.leggauss(npts)
    v, wv = 0.5 * vmax * (t + 1.0), 0.5 * vmax * w
    total = float(scipy.stats.rice.cdf(r0, rho))
    for vi, wi in zip(v.tolist(), wv.tolist()):
        r = r0 + vi * vi
        h = E.conditional_phase_ci(r, 0.0, I2, level=LEVEL).half_width
        dens = r * math.exp(-0.5 * (r - rho) ** 2) * float(scipy.special.i0e(r * rho))
        total += wi * 2.0 * vi * dens * (1.0 - 2.0 * float(scipy.stats.vonmises.sf(h, r * rho)))
    return total


def predict_calibrated(rho: float) -> float:
    q = E.calibrated_phase_quantile(LEVEL)
    integral = scipy.integrate.quad(
        lambda y: scipy.stats.norm.pdf(y) * scipy.stats.norm.cdf(-math.sqrt(max(q * q - y * y, 0.0)) - rho),
        -q, q, epsabs=1e-13, epsrel=1e-13, limit=200)[0]
    return float(2 * scipy.stats.norm.cdf(q) - 1 - integral)


def main() -> None:
    started = time.perf_counter()
    out_path = RESULTS / f"{NAME}.json"
    if out_path.exists():
        raise SystemExit(f"{out_path} exists: results are never overwritten")
    log(f"E5-P phase-interval coverage; seed root {SEED_ROOT}; T = {TRIALS} per SNR")

    # ---- predictions first (no random numbers yet)
    pred = []
    for rho in SNRS:
        c48, c96 = predict_conditional(rho, 48), predict_conditional(rho, 96)
        pred.append({"snr": rho,
                     "delta": E.phase_interval_coverage(rho, LEVEL, "delta")[0],
                     "arcsin_context": E.phase_interval_coverage(rho, LEVEL, "arcsin")[0],
                     "projected_context": E.phase_interval_coverage(rho, LEVEL, "projected")[0],
                     "conditional": c96, "conditional_48_nodes": c48, "conditional_quadrature_difference": abs(c96 - c48),
                     "calibrated": predict_calibrated(rho),
                     "calibrated_module_value": E.calibrated_phase_coverage(rho, LEVEL)[0]})
        log(f"  predicted rho={rho}: delta {pred[-1]['delta']:.5f}  conditional {c96:.5f} (48/96 diff "
            f"{abs(c96 - c48):.1e})  calibrated {pred[-1]['calibrated']:.5f}")
    log(f"  predictions in {time.perf_counter() - started:.1f} s")

    # ---- Monte Carlo
    methods = ("delta", "conditional", "calibrated", "arcsin", "projected")
    rows = []
    for i, rho in enumerate(SNRS):
        g = np.random.default_rng(np.random.SeedSequence(SEED_ROOT, spawn_key=(2, i)))
        z = g.standard_normal((TRIALS, 2))
        a = rho * math.cos(PSI) + z[:, 0]
        b = rho * math.sin(PSI) + z[:, 1]
        hits = {m: 0 for m in methods}
        full = {m: 0 for m in methods}
        width = {m: 0.0 for m in methods}
        for ai, bi in zip(a.tolist(), b.tolist()):
            err = abs(math.remainder(math.atan2(bi, ai) - PSI, 2 * math.pi))
            cis = {"delta": E.phase_ci(ai, bi, I2, level=LEVEL, method="delta"),
                   "arcsin": E.phase_ci(ai, bi, I2, level=LEVEL, method="arcsin"),
                   "projected": E.phase_ci(ai, bi, I2, level=LEVEL, method="projected"),
                   "conditional": E.conditional_phase_ci(ai, bi, I2, level=LEVEL),
                   "calibrated": E.calibrated_phase_ci(ai, bi, I2, level=LEVEL)}
            for m, ci in cis.items():
                hits[m] += err <= ci.half_width
                full[m] += ci.half_width >= math.pi
                width[m] += min(ci.half_width, math.pi)
        row = {"snr": rho, "trials": TRIALS, "spawn_key": [2, i]}
        for m in methods:
            row[m] = {"covered": int(hits[m]), "coverage": hits[m] / TRIALS,
                      "mc_se": math.sqrt(max(hits[m] * (TRIALS - hits[m]), 1) / TRIALS ** 3),
                      "full_circle_fraction": full[m] / TRIALS, "mean_half_width_rad": width[m] / TRIALS}
        rows.append(row)
        log(f"  rho={rho}: " + "  ".join(f"{m} {row[m]['coverage']:.4f}" for m in methods)
            + f"   ({time.perf_counter() - started:.1f} s)")

    # ---- rules, exactly as registered
    def cell(i: int, m: str, level: float) -> dict:
        k = rows[i][m]["covered"]
        ci = cp_two_sided(k, TRIALS, level)
        return {"snr": SNRS[i], "interval": m, "observed": k / TRIALS, "predicted": pred[i][m], "cp": ci,
                "cp_level": level, "contains_prediction": bool(ci[0] <= pred[i][m] <= ci[1])}

    def upper(i: int, m: str) -> dict:
        u = cp_upper(rows[i][m]["covered"], TRIALS, 1 - 0.05 / 6)
        return {"snr": SNRS[i], "observed": rows[i][m]["coverage"], "cp_upper_one_sided": u, "level": 1 - 0.05 / 6,
                "ok": bool(u >= LEVEL)}

    p1 = [{"snr": p["snr"], "predicted": p["conditional"], "ok": bool(p["conditional"] >= LEVEL)} for p in pred]
    p2 = [upper(i, "conditional") for i in range(6)]
    p3 = [cell(i, m, 1 - 0.05 / 12) for i in range(6) for m in ("delta", "conditional")]
    p4 = [{"snr": p["snr"], "predicted_delta": p["delta"],
           "ok": bool(p["delta"] < 0.945) if p["snr"] <= 4.0 else bool(abs(p["delta"] - LEVEL) <= 0.005)} for p in pred]
    c1 = [{"snr": p["snr"], "predicted": p["calibrated"], "ok": bool(p["calibrated"] >= LEVEL)} for p in pred]
    c2 = [upper(i, "calibrated") for i in range(6)]
    c3 = [cell(i, "calibrated", 1 - 0.05 / 6) for i in range(6)]
    verdict = {
        "P1": all(r["ok"] for r in p1), "P2": all(r["ok"] for r in p2),
        "P3": all(r["contains_prediction"] for r in p3), "P4": all(r["ok"] for r in p4),
        "C1": all(r["ok"] for r in c1), "C2": all(r["ok"] for r in c2),
        "C3": all(r["contains_prediction"] for r in c3)}
    verdict["conditional_interval_P1_to_P4"] = "PASS" if all(verdict[k] for k in ("P1", "P2", "P3", "P4")) else "FAIL"
    verdict["calibrated_interval_C1_to_C3"] = "PASS" if all(verdict[k] for k in ("C1", "C2", "C3")) else "FAIL"
    for k, v in verdict.items():
        log(f"  {k}: {v}")

    payload = {
        "purpose": "E5-P: coverage of the delta-method, conditional and calibrated phase intervals at low SNR (LIM-104)",
        "preregistration": {"document": "docs/M2_6_IMPLEMENTATION_PLAN.md section 5.3 and amendment 1",
                            "commits": ["93595d7", "52332c9"]},
        "status": "exploratory research; not binding evidence",
        "design": {"level": LEVEL, "snrs": list(SNRS), "trials_per_snr": TRIALS, "psi_rad": PSI,
                   "covariance": "identity (isotropic, known)", "conditional_alpha_snr": A_SNR,
                   "conditional_alpha_phase": A_PH, "calibrated_quantile": E.calibrated_phase_quantile(LEVEL)},
        "seed": {"label": SEED_LABEL, "root": SEED_ROOT, "streams": "SeedSequence(root, spawn_key=(2, snr index))",
                 "refused_spent": sorted(SPENT), "refused_reserved": sorted(RESERVED)},
        "predictions": pred, "monte_carlo": rows,
        "rules": {"P1": p1, "P2": p2, "P3": p3, "P4": p4, "C1": c1, "C2": c2, "C3": c3},
        "verdict": verdict,
    }
    path = write_json(NAME, payload, __file__, started)
    log(f"wrote {path} in {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
