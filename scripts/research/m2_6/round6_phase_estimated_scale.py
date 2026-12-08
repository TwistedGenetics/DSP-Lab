"""M2.6 round 6, experiment E6-T: coverage of the calibrated arcsin phase interval with an estimated noise scale.

Pre-registration: docs/M2_6_IMPLEMENTATION_PLAN.md section 6.2 (commit 26ae100), before this script. Exploratory
research, NOT pre-registered binding evidence.

Model: c_hat = rho exp(j psi) + (n1 + j n2), n ~ N(0, 1); s_hat^2 = chi^2_nu/nu independent; the reference function
``calibrated_phase_ci_estimated_scale`` receives the covariance s_hat^2 I and nu. nu in {4, 16, 32} x rho in
{0.5, 2, 4, 8}; T = 4000 per cell. Predictions (SciPy chi density, normal law, adaptive quadrature over the scale:
distinct from the reference) are computed before any random number is drawn. Rules T1-T4 as registered.

Seed root 5390672648421093896; streams SeedSequence(root, spawn_key=(7, cell index)).

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round6_phase_estimated_scale.py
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

import numpy as np  # noqa: E402
import scipy.integrate  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import RESULTS, write_json  # noqa: E402

from dsp_lab.reference import distributions as D  # noqa: E402
from dsp_lab.reference import estimators as E  # noqa: E402

NAME = "round6_phase_estimated_scale"
SEED_LABEL = ("DSP-LAB M2.6 research round 6 estimated-scale phase-interval coverage (exploratory, not "
              "pre-registered binding evidence)")
SEED_ROOT = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % (1 << 63)
SPENT = {2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
         424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
         1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
         1309319215251134699, 569177142998195345, 3476959494557341653,
         6720007954351585845, 6578885290113052349, 7532007681253041688, 4369278130279365780,
         4946591704028248134, 1058174003571135471, 3236298130695892696, 5357519435059469170,
         6243691988499733736, 2439252599816443446}                      # the last two: E6-LP and its pilot
RESERVED = {837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906, 8456843351981038264,
            1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
            491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
            7232007805453073452, 6276149275515170723, 7837581508907984706}
assert SEED_ROOT == 5390672648421093896 and SEED_ROOT not in SPENT | RESERVED

LEVEL = 0.95
TRIALS = 4000
PSI = 0.7
NUS = (4.0, 16.0, 32.0)
RHOS = (0.5, 2.0, 4.0, 8.0)
CELLS = [(nu, rho) for nu in NUS for rho in RHOS]
CELL_LEVEL = 1.0 - 0.05 / len(CELLS)
_T, _W = np.polynomial.legendre.leggauss(240)
_TT, _WW = 0.5 * math.pi * _T, 0.5 * math.pi * _W
LINES_OUT: list[str] = []


def log(msg: str) -> None:
    print(msg, flush=True)
    LINES_OUT.append(msg)


def predict(rho: float, nu: float, q: float) -> float:
    """1 - E_U[miss(q U, rho)]: SciPy chi density, SciPy normal law, adaptive quadrature over the scale."""
    def miss(qq: float) -> float:
        y, root = qq * np.sin(_TT), qq * np.cos(_TT)
        inner = float(np.sum(_WW * scipy.stats.norm.pdf(y) * scipy.stats.norm.cdf(-root - rho) * root))
        return 2.0 * float(scipy.stats.norm.sf(qq)) + inner
    val = scipy.integrate.quad(lambda u: scipy.stats.chi.pdf(u, nu, scale=1.0 / math.sqrt(nu)) * miss(q * u),
                               0.0, 1.0 + 9.0 * math.sqrt(2.0 / nu), epsabs=1e-12, epsrel=1e-11, limit=200)[0]
    return 1.0 - val


def cp(k: int, n: int, level: float, side: str = "two-sided") -> tuple[float, float]:
    lo, hi = D.clopper_pearson(k, n, level, side)
    a = (1.0 - level) / 2.0 if side == "two-sided" else 1.0 - level
    if side != "upper" and k > 0:
        assert abs(lo - scipy.stats.beta.ppf(a, k, n - k + 1)) < 1e-10
    if side != "lower" and k < n:
        assert abs(hi - scipy.stats.beta.ppf(1.0 - a, k + 1, n - k)) < 1e-10
    return lo, hi


def main() -> None:
    started = time.perf_counter()
    if (RESULTS / f"{NAME}.json").exists():
        raise SystemExit("result exists: results are never overwritten")
    log(f"E6-T estimated-scale phase interval; seed root {SEED_ROOT}; T = {TRIALS} per cell")
    q0 = E.calibrated_phase_quantile(LEVEL)
    rows = []
    for nu, rho in CELLS:                                   # deterministic part first
        qn = E.calibrated_phase_quantile_estimated_scale(nu, LEVEL)
        rows.append({"nu": nu, "rho": rho, "q_nu": qn, "predicted": predict(rho, nu, qn),
                     "predicted_reference": E.calibrated_phase_coverage_estimated_scale(rho, nu, LEVEL)[0],
                     "predicted_known_scale_quantile": predict(rho, nu, q0)})
        log(f"  nu={nu:4.0f} rho={rho:3.1f}: q_nu {qn:.4f} predicted {rows[-1]['predicted']:.5f} (reference "
            f"{rows[-1]['predicted_reference']:.5f}); with q = {q0:.4f}: {rows[-1]['predicted_known_scale_quantile']:.5f}")
    for i, row in enumerate(rows):
        nu, rho = row["nu"], row["rho"]
        g = np.random.default_rng(np.random.SeedSequence(SEED_ROOT, spawn_key=(7, i)))
        a = rho * math.cos(PSI) + g.standard_normal(TRIALS)
        b = rho * math.sin(PSI) + g.standard_normal(TRIALS)
        s2 = g.chisquare(nu, TRIALS) / nu
        cov = full = cov0 = 0
        hw_sum = 0.0
        for j in range(TRIALS):
            C = s2[j] * np.eye(2)
            ci = E.calibrated_phase_ci_estimated_scale(a[j], b[j], C, nu, level=LEVEL)
            err = abs(math.remainder(ci.estimate - PSI, 2.0 * math.pi))
            cov += err <= ci.half_width
            full += ci.full_circle
            hw_sum += ci.half_width
            cov0 += err <= E.calibrated_phase_ci(a[j], b[j], C, level=LEVEL).half_width
        lo, hi = cp(cov, TRIALS, CELL_LEVEL)
        up = cp(cov, TRIALS, CELL_LEVEL, "upper")[1]
        row.update({"covered": cov, "coverage": cov / TRIALS, "cp_two_sided": [lo, hi], "cp_upper_one_sided": up,
                    "full_circle_fraction": full / TRIALS, "mean_half_width_rad": hw_sum / TRIALS,
                    "known_scale_quantile_coverage": cov0 / TRIALS,
                    "T1_pass": row["predicted"] >= LEVEL - 1e-9, "T2_pass": up >= LEVEL,
                    "T3_pass": lo <= row["predicted"] <= hi})
        log(f"  nu={nu:4.0f} rho={rho:3.1f}: coverage {row['coverage']:.4f} [{lo:.4f}, {hi:.4f}] predicted "
            f"{row['predicted']:.4f}; full circle {row['full_circle_fraction']:.3f}; hw {row['mean_half_width_rad']:.3f}; "
            f"known-scale q: {row['known_scale_quantile_coverage']:.4f} (predicted "
            f"{row['predicted_known_scale_quantile']:.4f})")
    t4 = [r["predicted_known_scale_quantile"] < 0.945 for r in rows if r["rho"] == 0.5 and r["nu"] in (4.0, 16.0)]
    verdict = {"T1": all(r["T1_pass"] for r in rows), "T2": all(r["T2_pass"] for r in rows),
               "T3": all(r["T3_pass"] for r in rows), "T4": len(t4) == 2 and all(t4)}
    verdict["PASS"] = all(verdict.values())
    log(f"verdicts {verdict}")
    payload = {"purpose": __doc__.splitlines()[0],
               "status": "exploratory research; pre-registered in plan section 6.2 (commit 26ae100); single run",
               "design": {"level": LEVEL, "trials_per_cell": TRIALS, "psi_rad": PSI, "nus": NUS, "rhos": RHOS,
                          "per_cell_level": CELL_LEVEL, "known_scale_quantile": q0},
               "seed": {"label": SEED_LABEL, "root": SEED_ROOT,
                        "streams": "SeedSequence(root, spawn_key=(7, cell index))",
                        "refused_spent": sorted(SPENT), "refused_reserved": sorted(RESERVED)},
               "verdict": verdict, "cells": rows}
    log(f"wrote {write_json(NAME, payload, __file__, started)}")
    (RESULTS / f"{NAME}_run1.log").write_text("\n".join(LINES_OUT) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
