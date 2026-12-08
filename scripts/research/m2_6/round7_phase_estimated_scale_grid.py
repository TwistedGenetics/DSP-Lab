"""M2.6 round 7, experiment E6-T2: coverage of the calibrated arcsin phase interval with an estimated noise scale,
on a 48-cell SNR by degrees-of-freedom grid.

Pre-registration: docs/M2_6_IMPLEMENTATION_PLAN.md section 7.1 (commit d7ae9f9), before this script. A NEW experiment:
E6-T (section 6.2) failed as registered on its rule T4 and stays recorded as failed. Exploratory research, NOT
pre-registered binding evidence.

Model: c_hat = rho exp(j psi) + (n1 + j n2), n ~ N(0, 1); s_hat^2 = chi^2_nu/nu independent; the reference function
``calibrated_phase_ci_estimated_scale`` receives the covariance s_hat^2 I and nu. Rules U1 (simulated, covering count
>= k_min in every cell) and U2 (deterministic prediction >= level). Comparison intervals are reported, never judged.

Seed root 4363811741964249049; streams SeedSequence(root, spawn_key=(8, cell index)).
Pilot (timing only; nothing simulated is printed or stored): --pilot, throwaway root 5095159411090736761.

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round7_phase_estimated_scale_grid.py
The script refuses to overwrite an existing result file.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import hashlib  # noqa: E402
import math  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

import numpy as np  # noqa: E402
import scipy.integrate  # noqa: E402
import scipy.stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import RESULTS, ROOT, write_json  # noqa: E402

from dsp_lab.reference import distributions as D  # noqa: E402
from dsp_lab.reference import estimators as E  # noqa: E402

NAME = "round7_phase_estimated_scale_grid"
SEED_LABEL = ("DSP-LAB M2.6 research round 7 experiment E6-T2 estimated-scale phase-interval coverage grid "
              "(exploratory, OWNER-027; not binding evidence)")
PILOT_LABEL = "DSP-LAB M2.6 research round 7 E6-T2 pilot timing (throwaway; not evidence)"


def _root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % (1 << 63)


SEED_ROOT, PILOT_ROOT = _root(SEED_LABEL), _root(PILOT_LABEL)
# spent and reserved lists carried by the E6-T script (rounds 2-7), plus its own root and the round-8 fixture roots
SPENT = {2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
         424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201,
         1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211,
         1309319215251134699, 569177142998195345, 3476959494557341653,
         6720007954351585845, 6578885290113052349, 7532007681253041688, 4369278130279365780,
         4946591704028248134, 1058174003571135471, 3236298130695892696, 5357519435059469170,
         6243691988499733736, 2439252599816443446, 5390672648421093896, 7750783221241440966, 7840993215975546327}
RESERVED = {837007940343446286, 5275324496601373807, 4867512506078119994, 4394108686856909906, 8456843351981038264,
            1237220207295204858, 1371141928125753100, 3639307289535041094, 3908729496994581303, 705931587789708071,
            491674386282860425, 6946862995386537270, 3292170249665418337, 752266532224825752, 2183645625617922479,
            7232007805453073452, 6276149275515170723, 7837581508907984706}
SEED_DOCS = ("docs/MATHEMATICAL_CONTRACTS.md", "docs/M2_4_PREREGISTRATION.md", "docs/M2_5_PREREGISTRATION.md",
             "docs/PARALLEL_PROGRAMME.md")


def listed_roots() -> set[int]:
    out: set[int] = set()
    for rel in SEED_DOCS:
        out.update(int(s) for s in re.findall(r"(?<![\d.])\d{6,19}(?![\d.])", (ROOT / rel).read_text(encoding="utf-8")))
    return out


assert SEED_ROOT == 4363811741964249049 and PILOT_ROOT == 5095159411090736761 and SEED_ROOT != PILOT_ROOT
for _r in (SEED_ROOT, PILOT_ROOT):
    assert _r not in SPENT | RESERVED and _r not in listed_roots(), "root already spent or reserved"

LEVEL = 0.95
TRIALS = 10000
PILOT_TRIALS = 200
BUDGET_S = 150.0
PSI = 0.7
NUS = (4.0, 8.0, 16.0, 32.0, 50.0, 100.0)
RHOS = (0.0, 0.5, 1.0, 2.0, 3.0, 4.0, 5.5, 8.0)
CELLS = [(nu, rho) for nu in NUS for rho in RHOS]
CELL_ALPHA = 0.05 / len(CELLS)
CELL_LEVEL = 1.0 - CELL_ALPHA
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


def k_min(trials: int) -> int:
    """Smallest covering count whose one-sided Clopper-Pearson upper bound at 1 - alpha_c reaches the level."""
    lo, hi = 0, trials
    while lo < hi:                                           # the upper bound is increasing in k
        mid = (lo + hi) // 2
        if D.clopper_pearson(mid, trials, CELL_LEVEL, "upper")[1] >= LEVEL:
            hi = mid
        else:
            lo = mid + 1
    assert scipy.stats.binom.cdf(lo, trials, LEVEL) > CELL_ALPHA >= scipy.stats.binom.cdf(lo - 1, trials, LEVEL)
    return lo


def simulate(root: int, i: int, nu: float, rho: float, trials: int, q0: float) -> dict[str, float]:
    g = np.random.default_rng(np.random.SeedSequence(root, spawn_key=(8, i)))
    a = rho * math.cos(PSI) + g.standard_normal(trials)
    b = rho * math.sin(PSI) + g.standard_normal(trials)
    s2 = g.chisquare(nu, trials) / nu
    tq = float(scipy.stats.t.ppf(0.5 + LEVEL / 2.0, nu))
    cov = full = cov_known = full_known = cov_delta = 0
    hw = hw_known = hw_delta = 0.0
    for j in range(trials):
        C = s2[j] * np.eye(2)
        ci = E.calibrated_phase_ci_estimated_scale(a[j], b[j], C, nu, level=LEVEL)
        err = abs(math.remainder(ci.estimate - PSI, 2.0 * math.pi))
        cov += err <= ci.half_width
        full += ci.full_circle
        hw += ci.half_width
        ck = E.calibrated_phase_ci(a[j], b[j], C, level=LEVEL)
        cov_known += err <= ck.half_width
        full_known += ck.full_circle
        hw_known += ck.half_width
        hd = tq * math.sqrt(s2[j]) / math.hypot(a[j], b[j])
        cov_delta += err <= hd
        hw_delta += min(hd, math.pi)
    return {"covered": int(cov), "full": int(full), "hw": hw / trials, "covered_known": int(cov_known),
            "full_known": int(full_known), "hw_known": hw_known / trials, "covered_delta": int(cov_delta),
            "hw_delta": hw_delta / trials}


def main() -> None:
    started = time.perf_counter()
    pilot = "--pilot" in sys.argv[1:]
    if pilot:
        t0 = time.perf_counter()
        for i, (nu, rho) in enumerate(CELLS):
            simulate(PILOT_ROOT, i, nu, rho, PILOT_TRIALS, 2.2668)
        dt = time.perf_counter() - t0
        print(f"pilot (throwaway root {PILOT_ROOT}; nothing simulated is reported): {dt:.2f} s for {PILOT_TRIALS} "
              f"trials per cell; extrapolated {dt * TRIALS / PILOT_TRIALS:.1f} s at T = {TRIALS}")
        return
    if (RESULTS / f"{NAME}.json").exists():
        raise SystemExit("result exists: results are never overwritten")
    trials = TRIALS
    if "--trials" in sys.argv[1:]:                           # only for the registered run-time clause
        trials = int(sys.argv[sys.argv.index("--trials") + 1])
        assert trials % 1000 == 0 and 0 < trials <= TRIALS
    km = k_min(trials)
    log(f"E6-T2 estimated-scale phase interval, 48 cells; seed root {SEED_ROOT}; T = {trials} per cell; "
        f"k_min = {km} (tolerance {LEVEL - km / trials:.4f})")
    q0 = E.calibrated_phase_quantile(LEVEL)
    rows = []
    for nu, rho in CELLS:                                   # deterministic part first
        qn = E.calibrated_phase_quantile_estimated_scale(nu, LEVEL)
        rows.append({"nu": nu, "rho": rho, "q_nu": qn, "predicted": predict(rho, nu, qn),
                     "predicted_reference": E.calibrated_phase_coverage_estimated_scale(rho, nu, LEVEL)[0],
                     "predicted_known_scale_quantile": predict(rho, nu, q0)})
        rows[-1]["U2_pass"] = rows[-1]["predicted"] >= LEVEL - 1e-9
        log(f"  nu={nu:4.0f} rho={rho:3.1f}: q_nu {qn:.4f} predicted {rows[-1]['predicted']:.5f} (reference "
            f"{rows[-1]['predicted_reference']:.5f}); with q = {q0:.4f} (reported only): "
            f"{rows[-1]['predicted_known_scale_quantile']:.5f}")
    for i, row in enumerate(rows):
        s = simulate(SEED_ROOT, i, row["nu"], row["rho"], trials, q0)
        lo, hi = D.clopper_pearson(s["covered"], trials, CELL_LEVEL)
        row.update({"covered": s["covered"], "coverage": s["covered"] / trials, "cp_two_sided": [lo, hi],
                    "cp_upper_one_sided": D.clopper_pearson(s["covered"], trials, CELL_LEVEL, "upper")[1],
                    "U1_pass": s["covered"] >= km,
                    "reported_only": {
                        "cp_contains_prediction": lo <= row["predicted"] <= hi,
                        "full_circle_fraction": s["full"] / trials, "mean_half_width_rad": s["hw"],
                        "known_scale_quantile": {"coverage": s["covered_known"] / trials,
                                                 "full_circle_fraction": s["full_known"] / trials,
                                                 "mean_half_width_rad": s["hw_known"]},
                        "delta_t": {"coverage": s["covered_delta"] / trials,
                                    "mean_half_width_rad_capped_at_pi": s["hw_delta"]}}})
        r = row["reported_only"]
        log(f"  nu={row['nu']:4.0f} rho={row['rho']:3.1f}: covered {s['covered']} ({row['coverage']:.4f}) "
            f"[{lo:.4f}, {hi:.4f}] predicted {row['predicted']:.4f} U1 {'pass' if row['U1_pass'] else 'FAIL'}; "
            f"full {r['full_circle_fraction']:.3f} hw {s['hw']:.3f} | reported only: known-scale q "
            f"{r['known_scale_quantile']['coverage']:.4f}, delta-t {r['delta_t']['coverage']:.4f}")
    verdict = {"U1": all(r["U1_pass"] for r in rows), "U2": all(r["U2_pass"] for r in rows)}
    verdict["PASS"] = all(verdict.values())
    n_contain = sum(r["reported_only"]["cp_contains_prediction"] for r in rows)
    log(f"verdicts {verdict}; reported only: {n_contain} of {len(rows)} Clopper-Pearson intervals contain the "
        f"prediction; minimum covering count {min(r['covered'] for r in rows)}")
    payload = {"purpose": __doc__.splitlines()[0] + " " + __doc__.splitlines()[1],
               "status": "exploratory research; pre-registered in plan section 7.1 (commit d7ae9f9); single run; "
                         "E6-T (round 6) stays recorded as failed on T4",
               "design": {"level": LEVEL, "trials_per_cell": trials, "registered_trials": TRIALS, "psi_rad": PSI,
                          "nus": NUS, "rhos": RHOS, "per_cell_alpha": CELL_ALPHA, "k_min": km,
                          "tolerance": LEVEL - km / trials, "known_scale_quantile": q0},
               "seed": {"label": SEED_LABEL, "root": SEED_ROOT, "pilot_label": PILOT_LABEL, "pilot_root": PILOT_ROOT,
                        "streams": "SeedSequence(root, spawn_key=(8, cell index))",
                        "refused_spent": sorted(SPENT), "refused_reserved": sorted(RESERVED),
                        "refused_listed_in": list(SEED_DOCS)},
               "verdict": verdict, "reported_only_summary": {"cp_contains_prediction": n_contain, "cells": len(rows)},
               "cells": rows}
    log(f"wrote {write_json(NAME, payload, __file__, started)}")
    (RESULTS / f"{NAME}_run1.log").write_text("\n".join(LINES_OUT) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
