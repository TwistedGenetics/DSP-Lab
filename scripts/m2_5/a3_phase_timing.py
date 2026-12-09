"""Measured cost of one A3 phase unit (docs/M2_5_A3_REVISION_5.md, section 7). Timing only: no statistic is
computed or stored, the measurements are discarded. Not binding; never evidence. Frozen code is not changed.

One "phase unit" = one capture of each of the 24 A3 families (18 A3(a, b) + 6 A3(c)) through the harness's own
`trial` (noise draw, production `thd_plus_noise`, comparison with the truth). A binding phase is 2000 units plus
the deterministic gate.

Usage: python scripts/m2_5/a3_phase_timing.py   (writes results/m2.5/a3_revision5/A3_phase_timing_<root>.json once)
"""
from __future__ import annotations

import importlib.util
import json
import os
import statistics
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))
LABEL = "DSP-LAB M2.5 A3 phase unit timing (throwaway, timing only, round 11)"
ROOT = 3220195012613365584
CAPTURES = {2 ** 14: 12, 2 ** 16: 6}                     # captures timed per family
N_FULL = 2000


def main() -> int:
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation", REPO / "scripts/m2_5/binding_evaluation.py")
    be = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = be
    spec.loader.exec_module(be)
    from dsp_lab import config
    if be.label_root(LABEL) != ROOT or ROOT in be.RESERVED.values() or ROOT in be.recorded_spent(be.RESULTS_DIR):
        print("REFUSED: the timing root is reserved or already used by a record", file=sys.stderr)
        return 2
    out = REPO / "results" / "m2.5" / "a3_revision5" / f"A3_phase_timing_{ROOT}.json"
    head, dirty = be.tree_state()
    if out.exists():
        print(f"REFUSED: {out} exists", file=sys.stderr)
        return 2
    load0 = os.getloadavg()
    t0 = time.perf_counter()
    gate = be.deterministic_gate()
    gate_s = time.perf_counter() - t0
    fams = be.families("A3")
    rows = []
    with config.use(config.load(be.CFG)):
        for fam in fams:
            tp = time.perf_counter()
            prep = be.prepare(fam)
            prep_s = time.perf_counter() - tp
            rng = np.random.default_rng(np.random.SeedSequence(ROOT).spawn(len(fams))[fam["index"]])
            secs, errors = [], 0
            for _ in range(CAPTURES[fam["n_samples"]]):
                tc = time.perf_counter()
                r = be.trial(fam, prep, rng)             # result discarded: timing only
                secs.append(time.perf_counter() - tc)
                errors += int("error" in r)
            rows.append({"name": fam["name"], "captures_timed": len(secs), "analyser_errors": errors,
                         "prepare_seconds": prep_s, "seconds_per_capture_mean": statistics.fmean(secs),
                         "seconds_per_capture_median": statistics.median(secs),
                         "seconds_per_capture_min": min(secs), "seconds_per_capture_max": max(secs)})
            print(f"  {fam['name']:60s} mean {rows[-1]['seconds_per_capture_mean'] * 1e3:8.1f} ms  median "
                  f"{rows[-1]['seconds_per_capture_median'] * 1e3:8.1f} ms  min "
                  f"{rows[-1]['seconds_per_capture_min'] * 1e3:8.1f} ms", flush=True)
    load1 = os.getloadavg()
    unit = {k: sum(r[f"seconds_per_capture_{k}"] for r in rows) for k in ("mean", "median", "min")}
    prep_total = sum(r["prepare_seconds"] for r in rows)
    rec = {"content": "A3 phase unit timing (timing only; no statistic; not binding; never evidence)",
           "label": LABEL, "root": ROOT, "root_used": True, "git_head": head, "tree_dirty": dirty,
           "environment": be.environment(), "cpu_count": os.cpu_count(),
           "load_average_before": list(load0), "load_average_after": list(load1),
           "deterministic_gate_seconds": gate_s, "deterministic_gate_all_pass": all(v == "PASS" for v in gate.values()),
           "prepare_seconds_all_families": prep_total,
           "phase_unit_seconds": unit,
           "phase_seconds_one_worker_n2000": {k: N_FULL * v + gate_s + prep_total for k, v in unit.items()},
           "phase_hours_one_worker_n2000": {k: (N_FULL * v + gate_s + prep_total) / 3600.0 for k, v in unit.items()},
           "note": "one worker, as loaded as the machine was (see the load averages); 'min' is the sum of the "
                   "fastest capture of each family, the closest figure to an idle core; --jobs 2 on two free cores "
                   "roughly halves the wall time",
           "families": rows}
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(be._jsonable(rec), indent=1) + "\n")
    print(json.dumps({k: rec[k] for k in ("phase_unit_seconds", "phase_hours_one_worker_n2000",
                                          "deterministic_gate_seconds", "load_average_before",
                                          "load_average_after")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
