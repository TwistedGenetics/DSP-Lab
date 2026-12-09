"""Exploratory experiment E-A3B (docs/M2_5_A3_BIAS_INVESTIGATION.md, section 3). Not binding; never evidence.

  python scripts/m2_5/a3_bias_experiment.py            the experiment, once, clean tree; writes
                                                       results/m2.5/a3_bias/E-A3B_<root>.json (exclusive create)
  python scripts/m2_5/a3_bias_experiment.py --pilot    1/40 of the sizes on the pilot root; prints run times and the
                                                       equality check only (no mean); writes nothing

The replica below repeats the arithmetic of analysis/nonlinear_lines.thd_plus_noise for p_harmonic and its
standard_error (functions of the rfft bin powers) and is required to equal production exactly, as floats, on
every capture that production also measures.
"""
from __future__ import annotations

import hashlib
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

LABEL = "DSP-LAB M2.5 A3(b) bias investigation exploratory experiment E-A3B (round 10)"
PILOT_LABEL = "DSP-LAB M2.5 A3(b) bias investigation E-A3B pilot (throwaway, timing only)"
ANALYTIC = REPO / "results" / "m2.5" / "a3_bias" / "analytic.json"
#: (device, N, SNR, n, captures also measured by production)
CELLS = (("P-a3", 2 ** 14, 0.1, 40000, 40000), ("tanh dA=2", 2 ** 14, 0.1, 40000, 1500),
         ("P-a3", 2 ** 16, 0.1, 40000, 1000), ("tanh dA=2", 2 ** 16, 0.1, 40000, 100),
         ("tanh dA=2", 2 ** 14, 1.0, 40000, 200), ("tanh dA=2", 2 ** 14, 10.0, 40000, 200),
         ("P-a3", 2 ** 14, 1.0, 40000, 5000), ("P-a3", 2 ** 14, 10.0, 40000, 5000))
PRIMARY_Z0 = (0, 1)
TESTS = len(PRIMARY_Z0) + len(CELLS)
ALPHA = 0.01
Z_C = float(stats.norm.ppf(1.0 - ALPHA / TESTS / 2.0))
BLOCK = 2000


def harness():
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation", REPO / "scripts/m2_5/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def label_root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % 2 ** 63


class Replica:
    """p_harmonic and standard_error of thd_plus_noise (noise source: inter-harmonic bins), same operations."""

    def __init__(self, n: int, cycles: int, K: int, band_bins: tuple[int, int]) -> None:
        self.n = n
        w = np.full(n // 2 + 1, 2.0)
        w[0] = 1.0
        w[-1] = 1.0
        counted = np.zeros(n // 2 + 1, dtype=bool)
        counted[band_bins[0]:band_bins[1] + 1] = True
        counted[0] = False
        counted[cycles] = False
        harmonic = np.zeros(n // 2 + 1, dtype=bool)
        harmonic[[k * cycles for k in range(2, K + 1)]] = True
        self.w, self.counted, self.noise_bins = w, counted, counted & ~harmonic
        self.w_counted = float(np.sum(w[counted]))
        self.dof = float(np.sum(w[self.noise_bins]))
        self.w_t = float(np.sum(w[harmonic]))

    def __call__(self, a: np.ndarray) -> tuple[float, float]:
        n = self.n
        power = self.w * np.abs(np.fft.rfft(a) / n) ** 2
        p_band = float(np.sum(power[self.counted]))
        sigma2 = n * float(np.sum(power[self.noise_bins])) / self.dof
        unit = sigma2 / n
        p_h = p_band - unit * self.w_counted
        lam = max(p_h, 0.0) / unit if unit > 0.0 else 0.0
        se = unit * math.sqrt(2.0 * self.w_t + 4.0 * lam + 2.0 * self.w_t * self.w_t / self.dof)
        return p_h, se


def run_cell(be, index: int, root: int, scale: int) -> dict:
    dev, n, snr, n_trials, n_prod = CELLS[index]
    n_trials, n_prod = n_trials // scale, max(n_prod // scale, 2)
    fam = next(f for f in be.families("A3") if f["part"] == "A3ab" and f["device"] == dev
               and f["n_samples"] == n and f["snr"] == snr)
    prep = be.prepare(fam)
    lo, hi = math.ceil(be.BAND[0] * n / be.FS), math.floor(be.BAND[1] * n / be.FS)
    rep = Replica(n, be.PLANS[n], prep["K"], (lo, hi))
    truth, sigma = prep["truth"], prep["sigma"]
    u = sigma ** 2 / n
    se0 = u * math.sqrt(2.0 * rep.w_t + 4.0 * truth / u + 2.0 * rep.w_t ** 2 / rep.dof)
    z95 = float(stats.norm.ppf(0.975))
    rng = np.random.default_rng(np.random.SeedSequence(root).spawn(len(CELLS))[index])
    e = np.empty(n_trials)
    e0 = np.empty(n_trials)
    unequal, errors, t_prod, t0 = 0, {}, 0.0, time.time()
    for i in range(n_trials):
        y = prep["y"] + sigma * rng.standard_normal(n)
        p_h, se = rep(y)
        e[i] = (p_h - truth) / se
        e0[i] = (p_h - truth) / se0
        if i < n_prod:
            tp = time.time()
            try:
                r = be.NL.thd_plus_noise(y, be.FS, prep["f0"], be.BAND, prep["K"])
                iv = r["p_harmonic_interval"]
                if iv is None or r["p_harmonic"] != p_h or iv["standard_error"] != se:
                    unequal += 1
            except be.MeasurementError as exc:
                errors[exc.code] = errors.get(exc.code, 0) + 1
            t_prod += time.time() - tp
    return {"index": index, "name": fam["name"], "device": dev, "n_samples": n, "snr": snr, "n": n_trials,
            "n_production": n_prod, "replica_unequal_to_production": unequal, "errors": errors,
            "seconds": time.time() - t0, "seconds_production": t_prod, "e": e, "e0": e0, "z95": z95}


def summarise(cell: dict, mu: float, cov_exact: float, valid: bool) -> dict:
    e, e0 = cell.pop("e"), cell.pop("e0")
    z95 = cell.pop("z95")
    if not valid:                                # reduced evaluation: production captures only
        e, e0 = e[:cell["n_production"]], e0[:cell["n_production"]]
    n = e.size
    m, s = float(np.mean(e)), float(np.std(e, ddof=1) / math.sqrt(n))
    blocks = [e[i:i + BLOCK] for i in range(0, n - BLOCK + 1, BLOCK)]
    bt = [float(np.mean(b) / (np.std(b, ddof=1) / math.sqrt(b.size))) for b in blocks]
    cell.update({"n_in_mean": int(n), "mean_e": m, "sd_e": float(np.std(e, ddof=1)), "se_mean": s,
                 "mu_exact": mu, "z0": m / s, "z1": (m - mu) / s,
                 "mean_e_true_se": float(np.mean(e0)),
                 "z_true_se": float(np.mean(e0) / (np.std(e0, ddof=1) / math.sqrt(n))),
                 "covered": int(np.sum(np.abs(e) <= z95)), "coverage": float(np.mean(np.abs(e) <= z95)),
                 "coverage_exact": cov_exact,
                 "block_t_n2000": bt, "block_t_mean": float(np.mean(bt)) if bt else None,
                 "block_t_expected_mean": math.sqrt(BLOCK) * mu,
                 "blocks_abs_t_above_3.2": int(sum(abs(t) > 3.2 for t in bt))})
    return cell


def main(argv: list[str]) -> int:
    pilot = "--pilot" in argv
    be = harness()
    from dsp_lab import config
    label = PILOT_LABEL if pilot else LABEL
    root = label_root(label)
    spent = be.recorded_spent(be.RESULTS_DIR)
    if root in be.RESERVED.values() or root in be.SPENT_ROOTS or root in spent:
        print(f"REFUSED: root {root} is reserved or spent", file=sys.stderr)
        return 2
    head, dirty = be.tree_state()
    out = REPO / "results" / "m2.5" / "a3_bias" / f"E-A3B_{root}.json"
    if not pilot and (dirty or out.exists()):
        print("REFUSED: the experiment runs once, on a clean committed tree", file=sys.stderr)
        return 2
    scale = 40 if pilot else 1
    t0 = time.time()
    cells = []
    with config.use(config.load(be.CFG)):
        for i in range(len(CELLS)):
            c = run_cell(be, i, root, scale)
            cells.append(c)
            print(f"  cell {i} {c['name']}: {c['n']} captures ({c['n_production']} production) in "
                  f"{c['seconds']:.1f} s (production {c['seconds_production']:.1f} s); unequal "
                  f"{c['replica_unequal_to_production']}; errors {c['errors']}", flush=True)
    if pilot:
        total = sum(c["seconds"] for c in cells)
        print(f"pilot total {total:.1f} s at 1/{scale} size -> about {total * scale / 60:.1f} min at full size")
        return 0
    analytic = {f["name"]: f for f in json.loads(ANALYTIC.read_text(encoding="utf-8"))["families"]}
    valid = all(c["replica_unequal_to_production"] == 0 and not c["errors"] for c in cells)
    cells = [summarise(c, analytic[c["name"]]["exact"]["mean_e"], analytic[c["name"]]["coverage_exact"], valid)
             for c in cells]
    z0 = [cells[i]["z0"] for i in PRIMARY_Z0]
    z1 = [c["z1"] for c in cells]
    if any(z < -Z_C for z in z1):
        outcome = "L: bias beyond the analysis"
    elif all(z < -Z_C for z in z0) and all(abs(z) <= Z_C for z in z1):
        outcome = "S: H2' confirmed"
    elif all(abs(z) <= Z_C for z in z0) and any(z1[i] > Z_C for i in PRIMARY_Z0):
        outcome = "C: no bias; the analysis is wrong"
    else:
        outcome = "inconclusive"
    rec = {"content": "E-A3B: exploratory experiment on the mean standardised error of A3(b) (not binding; never "
                      "evidence for a criterion)",
           "label": label, "root": root, "root_used": True, "git_head": head, "tree_dirty": dirty,
           "environment": be.environment(), "configuration": be.CFG,
           "decision": {"alpha_familywise": ALPHA, "tests": TESTS, "z_c": Z_C, "primary_z0_cells": list(PRIMARY_Z0),
                        "replica_valid": valid, "evaluated_on": "all captures" if valid else "production captures only",
                        "outcome": outcome},
           "cells": cells, "total_seconds": time.time() - t0}
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(be._jsonable(rec), indent=1) + "\n")
    for c in cells:
        print(f"  {c['name']}: mean e {c['mean_e']:+.5f} (exact {c['mu_exact']:+.5f}), z0 {c['z0']:+.2f}, "
              f"z1 {c['z1']:+.2f}, true-SE z {c['z_true_se']:+.2f}, coverage {c['coverage']:.4f}")
    print(f"E-A3B outcome: {outcome} (z_c = {Z_C:.4f}, replica valid: {valid}); {rec['total_seconds']:.0f} s; {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
