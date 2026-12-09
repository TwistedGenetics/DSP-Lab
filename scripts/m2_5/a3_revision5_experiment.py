"""Exploratory validation experiment E-A3R5 (docs/M2_5_A3_REVISION_5.md, section 5). Not binding; never evidence.

  python scripts/m2_5/a3_revision5_experiment.py           the experiment, once, clean tree; writes
                                                           results/m2.5/a3_revision5/E-A3R5_<root>.json
  python scripts/m2_5/a3_revision5_experiment.py --pilot   1/50 of the sizes on the pilot root; prints run times and
                                                           the equality check only (no statistic); writes nothing

p_harmonic and standard_error are recomputed by the replica of scripts/m2_5/a3_bias_experiment.py (the production
arithmetic on the rfft bin powers) and the interval bounds by the production expression; all four numbers must
equal production exactly, as floats, on every capture that production also measures.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

LABEL = "DSP-LAB M2.5 A3 Revision 5 validation exploratory experiment E-A3R5 (round 11)"
PILOT_LABEL = "DSP-LAB M2.5 A3 Revision 5 E-A3R5 pilot (throwaway, timing only)"
ROOTS = {LABEL: 3256987080092290939, PILOT_LABEL: 1187236936843757767}
ANALYTIC = REPO / "results" / "m2.5" / "a3_revision5" / "analytic.json"
OUT_DIR = REPO / "results" / "m2.5" / "a3_revision5"
#: (device, N, SNR, blocks, captures also measured by production)
CELLS = (("P-a3", 2 ** 14, 0.1, 150, 2000), ("tanh dA=2", 2 ** 14, 0.1, 75, 300),
         ("clip c=0.5", 2 ** 14, 10.0, 75, 200), ("P-a3", 2 ** 16, 0.1, 30, 300))
BLOCK = 2000
SE_FACTORS = ("0.9", "0.95", "1.0", "1.05", "1.1")
BIASES = ("0.05", "0.075", "0.1")
ALPHA, M_CHECKS = 0.01, 70
LEVEL = 1.0 - ALPHA / M_CHECKS
Z_C = float(stats.norm.ppf(1.0 - ALPHA / M_CHECKS / 2.0))
T_LIMIT, T_AUX, REGION = 3.2, 1.96, (1870, 1928)
SD_LIMITS = (0.951, 1.052)                               # descriptive only (design note, [open] 2)


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def run_cell(be, replica_cls, index: int, root: int, scale: int, z: float) -> dict:
    dev, n, snr, blocks, n_prod = CELLS[index]
    n_trials, n_prod = blocks * BLOCK // scale, max(n_prod // scale, 2)      # the pilot forms no block
    fam = next(f for f in be.families("A3") if f["part"] == "A3ab" and f["device"] == dev
               and f["n_samples"] == n and f["snr"] == snr)
    prep = be.prepare(fam)
    lo, hi = math.ceil(be.BAND[0] * n / be.FS), math.floor(be.BAND[1] * n / be.FS)
    rep = replica_cls(n, be.PLANS[n], prep["K"], (lo, hi))
    truth, sigma = prep["truth"], prep["sigma"]
    u = sigma ** 2 / n
    se0 = u * math.sqrt(2.0 * rep.w_t + 4.0 * truth / u + 2.0 * rep.w_t ** 2 / rep.dof)
    rng = np.random.default_rng(np.random.SeedSequence(root).spawn(len(CELLS))[index])
    p = np.empty(n_trials)
    se = np.empty(n_trials)
    unequal, errors, t_prod, t0 = 0, {}, 0.0, time.time()
    for i in range(n_trials):
        y = prep["y"] + sigma * rng.standard_normal(n)
        p[i], se[i] = rep(y)
        if i < n_prod:
            tp = time.time()
            try:
                r = be.NL.thd_plus_noise(y, be.FS, prep["f0"], be.BAND, prep["K"])
                iv = r["p_harmonic_interval"]
                if (iv is None or r["p_harmonic"] != p[i] or iv["standard_error"] != se[i]
                        or iv["low"] != p[i] - z * se[i] or iv["high"] != p[i] + z * se[i]):
                    unequal += 1
            except be.MeasurementError as exc:
                errors[exc.code] = errors.get(exc.code, 0) + 1
            t_prod += time.time() - tp
    return {"index": index, "name": fam["name"], "device": dev, "n_samples": n, "snr": snr, "blocks": blocks,
            "n": n_trials, "n_production": min(n_prod, n_trials), "replica_unequal_to_production": unequal,
            "errors": errors, "seconds": time.time() - t0, "seconds_production": t_prod,
            "truth": truth, "se0": se0, "p": p, "se": se}


def _cp(be, k: int, n: int, stated: float) -> dict:
    lo, hi = be.cp_two_sided(k, n, LEVEL)
    return {"count": int(k), "of": int(n), "rate": k / n, "cp_low": lo, "cp_high": hi, "stated": stated,
            "holds": bool(lo <= stated <= hi)}


def analyse(be, cell: dict, stated: dict, z: float) -> tuple[dict, list[dict]]:
    p, se, truth, se0 = cell.pop("p"), cell.pop("se"), cell.pop("truth"), cell.pop("se0")
    B, n = cell["blocks"], cell["n"]
    d = p - truth
    checks: list[dict] = []

    def add(group: int, what: str, holds: bool, **kw) -> None:
        checks.append({"group": group, "cell": cell["index"], "check": what, "holds": bool(holds), **kw})

    db, sb = d.reshape(B, BLOCK), se.reshape(B, BLOCK)
    st = [be.a3_bias_statistics(db[k], sb[k]) for k in range(B)]
    t_x = np.array([s["t_cross"] for s in st], dtype=np.float64)
    t_same = np.array([s["t"] for s in st], dtype=np.float64)
    sd_e = np.array([s["sd_standardised_error"] for s in st], dtype=np.float64)
    e = d / se
    ex = np.concatenate([be.cross_standardised(db[k], sb[k]) for k in range(B)])
    z0 = float(np.mean(e) / (np.std(e, ddof=1) / math.sqrt(n)))
    zx = float(np.mean(ex) / (np.std(ex, ddof=1) / math.sqrt(n)))
    if cell["index"] in (0, 1):
        add(1, "pooled same-capture z0 < -z_c", z0 < -Z_C, z0=z0)
    add(2, "pooled |z_cross| <= z_c", abs(zx) <= Z_C, z_cross=zx)
    n2 = stated["n2000"]
    add(3, "block rate |t_cross| > 3.2", **(_cp(be, int(np.sum(np.abs(t_x) > T_LIMIT)), B,
                                                     n2["p_abs_t_above_3.2"]["cross"])))
    add(3, "block rate |t_cross| > 1.96", **(_cp(be, int(np.sum(np.abs(t_x) > T_AUX)), B,
                                                      n2["p_abs_t_cross_above_1.96"])))
    t_of_mean = float(np.mean(t_x) / (np.std(t_x, ddof=1) / math.sqrt(B)))
    t_crit = float(stats.t.ppf(1.0 - ALPHA / M_CHECKS / 2.0, B - 1))
    add(3, "mean of block t_cross is zero (Student, B - 1)", abs(t_of_mean) <= t_crit, t_of_mean=t_of_mean,
        critical=t_crit, mean_block_t_cross=float(np.mean(t_x)), sd_block_t_cross=float(np.std(t_x, ddof=1)))
    dispersion = {}
    max_dt = 0.0
    for c in SE_FACTORS:
        cf = float(c)
        covered = (p - z * se <= truth) & (truth <= p + z * se) if c == "1.0" else \
            (p - z * (cf * se) <= truth) & (truth <= p + z * (cf * se))
        counts = covered.reshape(B, BLOCK).sum(axis=1)
        rejected = int(np.sum((counts < REGION[0]) | (counts > REGION[1])))
        g = 4 if c == "1.0" else 5
        add(g, f"pooled coverage, SE x{c}", **(_cp(be, int(covered.sum()), n,
                                                        stated["coverage_by_se_factor"][c])))
        add(g, f"block rate A3(a) rejects, SE x{c}", **(_cp(be, rejected, B,
                                                                 n2["p_A3a_rejects_by_se_factor"][c])))
        t_c = np.array([be.a3_bias_statistics(db[k], cf * sb[k])["t_cross"] for k in range(B)])
        max_dt = max(max_dt, float(np.max(np.abs(t_c - t_x))))
        dispersion[c] = int(np.sum((sd_e / cf < SD_LIMITS[0]) | (sd_e / cf > SD_LIMITS[1])))
    for b in BIASES:
        t_b = np.array([be.a3_bias_statistics(db[k] + float(b) * se0, sb[k])["t_cross"] for k in range(B)])
        add(6, f"block rate |t_cross| > 3.2, bias {b} SE0", **(_cp(be, int(np.sum(np.abs(t_b) > T_LIMIT)), B,
                                                                        n2["p_abs_t_cross_above_3.2_by_bias"][b])))
    cell.update({"z0_same_capture": z0, "mean_e": float(np.mean(e)), "mean_e_exact": stated["same_capture"]["mean"],
                 "z_cross": zx, "mean_e_cross": float(np.mean(ex)), "sd_e_cross": float(np.std(ex, ddof=1)),
                 "descriptive": {
                     "block_t_R4_5_mean": float(np.mean(t_same)),
                     "block_t_R4_5_expected_mean": math.sqrt(BLOCK) * stated["same_capture"]["mean"]
                     / stated["same_capture"]["sd"],
                     "blocks_abs_t_R4_5_above_3.2": int(np.sum(np.abs(t_same) > T_LIMIT)),
                     "blocks_abs_t_cross_above_3.2": int(np.sum(np.abs(t_x) > T_LIMIT)),
                     "block_sd_e_mean": float(np.mean(sd_e)), "block_sd_e_min": float(np.min(sd_e)),
                     "block_sd_e_max": float(np.max(sd_e)),
                     "blocks_sd_e_outside_0.951_1.052_by_se_factor": dispersion,
                     "max_abs_change_of_t_cross_under_se_factor": max_dt},
                 "block_t_cross": t_x.tolist(), "block_t_R4_5": t_same.tolist()})
    return cell, checks


def main(argv: list[str]) -> int:
    pilot = "--pilot" in argv
    be = _load("scripts/m2_5/binding_evaluation.py", "m2_5_binding_evaluation")
    replica_cls = _load("scripts/m2_5/a3_bias_experiment.py", "m2_5_a3_bias_experiment").Replica
    from dsp_lab import config
    label = PILOT_LABEL if pilot else LABEL
    root = be.label_root(label)
    if root != ROOTS[label] or root in be.RESERVED.values() or root in be.recorded_spent(be.RESULTS_DIR):
        print(f"REFUSED: root {root} is reserved, already used by a record, or does not derive from its label",
              file=sys.stderr)
        return 2
    head, dirty = be.tree_state()
    out = OUT_DIR / f"E-A3R5_{root}.json"
    if not pilot and (dirty or out.exists()):
        print("REFUSED: the experiment runs once, on a clean committed tree", file=sys.stderr)
        return 2
    scale = 50 if pilot else 1
    t0 = time.time()
    cells = []
    with config.use(config.load(be.CFG)):
        z = float(stats.norm.ppf(0.5 + float(config.active().method("lines", "ci_level")) / 2.0))
        for i in range(len(CELLS)):
            c = run_cell(be, replica_cls, i, root, scale, z)
            cells.append(c)
            print(f"  cell {i} {c['name']}: {c['n']} captures ({c['n_production']} production) in "
                  f"{c['seconds']:.1f} s (production {c['seconds_production']:.1f} s); unequal "
                  f"{c['replica_unequal_to_production']}; errors {c['errors']}", flush=True)
    if pilot:
        rep_s = sum((c["seconds"] - c["seconds_production"]) * CELLS[c["index"]][3] * BLOCK / c["n"] for c in cells)
        prod_s = sum(c["seconds_production"] * CELLS[c["index"]][4] / c["n_production"] for c in cells)
        print(f"pilot: predicted full size {rep_s / 60:.1f} min replica + {prod_s / 60:.1f} min production "
              f"cross-check = {(rep_s + prod_s) / 60:.1f} min")
        return 0
    analytic = {f["name"]: f for f in json.loads(ANALYTIC.read_text(encoding="utf-8"))["families"]}
    valid = all(c["replica_unequal_to_production"] == 0 and not c["errors"] for c in cells)
    checks: list[dict] = []
    if valid:
        done = []
        for c in cells:
            c2, ch = analyse(be, c, analytic[c["name"]], z)
            done.append(c2)
            checks += ch
        cells = done
    else:
        for c in cells:
            for k in ("p", "se", "truth", "se0"):
                c.pop(k)
    failed = [c for c in checks if not c["holds"]]
    if not valid:
        outcome = "INVALID (replica)"
    elif len(checks) == M_CHECKS and not failed:
        outcome = "VALIDATED"
    else:
        outcome = "NOT VALIDATED"
    rec = {"content": "E-A3R5: exploratory validation of pre-registration Revision 5 (A3(b) on the cross-capture "
                      "standardised error); not binding; never evidence for a criterion",
           "label": label, "root": root, "root_used": True, "git_head": head, "tree_dirty": dirty,
           "environment": be.environment(), "configuration": be.CFG,
           "decision": {"alpha": ALPHA, "checks_registered": M_CHECKS, "checks_made": len(checks),
                        "level_per_check": LEVEL, "z_c": Z_C, "replica_valid": valid,
                        "failed_checks": failed, "outcome": outcome},
           "checks": checks, "cells": cells, "total_seconds": time.time() - t0}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(out, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(be._jsonable(rec), indent=1) + "\n")
    for c in checks:
        extra = {k: (round(v, 5) if isinstance(v, float) else v) for k, v in c.items()
                 if k not in ("group", "cell", "check", "holds")}
        print(f"  [{'ok' if c['holds'] else 'FAILED'}] group {c['group']} cell {c['cell']}: {c['check']} {extra}")
    print(f"E-A3R5 outcome: {outcome} ({len(checks)} checks, {len(failed)} failed; replica valid: {valid}); "
          f"{rec['total_seconds']:.0f} s; {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
