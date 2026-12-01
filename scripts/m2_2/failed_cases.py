#!/usr/bin/env python3
"""List every failed case of an M2.2 statistical phase by replaying its trials with the frozen code.

The phase results keep counts; this replay regenerates, trial by trial, the draws of the same seed root with the
same (frozen) functions of detection_statistics.py and lists:
  * every false-positive response of the echo-free family (device, noise, level, delay of each false arrival);
  * every echo that was not detected as a secondary arrival at a/sigma >= 7 (direct and sweep), where the
    single-sample detection probability is >= 0.97, and every miss of the bandwidth family (a/sigma = 10);
  * for the low levels (a/sigma 3 ... 6) the counts only (misses are expected there; Pd is reported).
For each bandwidth miss the same response is also analysed with the kernel-model term disabled, as a diagnostic of
why it was missed (never used to change a threshold).
It changes nothing and is valid only at the frozen src/ tree (checked with freeze_record.py verify on the phase
result first).

  python scripts/m2_2/failed_cases.py heldout --out results/m2.2/statistics/heldout_failed_cases.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1].parent
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import secondary as S  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402


def _stats():
    spec = importlib.util.spec_from_file_location("detection_statistics", ROOT / "scripts" / "m2_2" /
                                                  "detection_statistics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _arrivals(an, d: int | None = None) -> list[dict]:
    out = []
    for a in an.arrivals:
        e = a["estimate"]
        if d is not None and abs(e["delay_samples"] - d) > 40:
            continue
        out.append({"class": a["interpretation"]["class"], "delay_samples": e["delay_samples"],
                    "level_db_re_main": e["level_db_re_main"],
                    "level_over_noise_threshold_db": a["observation"].get("level_over_noise_threshold_db"),
                    "reasons": a["interpretation"].get("reasons", [])[:2]})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["calibration", "heldout"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    D = _stats()
    config.set_active(config.load("5.0.0"))
    res = json.loads((ROOT / "results" / "m2.2" / "statistics" / f"{a.phase}.json").read_text(encoding="utf-8"))
    root = D.CALIBRATION_ROOT if a.phase == "calibration" else D.HELDOUT_ROOT
    fam = np.random.SeedSequence(root).spawn(5)
    k = lambda n: max(2, int(round(n * res["scale"])))                     # noqa: E731
    out: dict = {"phase": a.phase, "seed_root": root, "result_commit": res["provenance"]["commit"],
                 "false_positive_responses": [], "missed_echoes_high_level": [], "bandwidth_misses": [],
                 "low_level_counts": {}}
    # false positives: the rows already identify them; replay to list each false arrival
    n_direct, n_sweep = k(1500), k(300)
    kids = fam[0].spawn(n_direct + n_sweep)
    for i, row in enumerate(res["fp"]["rows"]):
        if not row.get("false_detections"):
            continue
        rng = D._rng(kids[i])
        name, dev = D.echo_free_device(rng)
        nkind = str(rng.choice(["white", "coloured", "hum"] if i < n_direct else
                               ["white", "coloured", "quantisation"]))
        sigma = float(10 ** (rng.uniform(-4.5, -2.5) if i < n_direct else rng.uniform(-5.0, -3.5)))
        an = (D.measure_direct(dev, rng, sigma, nkind) if i < n_direct else D.measure_sweep(dev, rng, sigma, nkind))
        out["false_positive_responses"].append({
            "index": i, "mode": row["mode"], "device": name, "noise": nkind, "sigma": sigma,
            "replay_matches_row": (name == row["device"] and nkind == row["noise"] and sigma == row["sigma"]
                                   and len(an.detections()) == row["false_detections"]),
            "false_arrivals": [x for x in _arrivals(an) if x["class"] == S.SECONDARY],
            "noise_method": an.noise.get("method")})
    # missed echoes (FN family); same trial order as fn_family
    n_lvl, n_sw = k(200), k(40)
    kids = iter(fam[1].spawn(len(D.LEVELS) * (n_lvl + n_sw)))
    for lvl in D.LEVELS:
        for mode, count in (("direct", n_lvl), ("sweep", n_sw)):
            misses = 0
            for _ in range(count):
                g = next(kids)
                if lvl < 7.0:
                    continue
                rng = D._rng(g)
                d = int(rng.integers(5, 1500))
                pol = float(rng.choice([-1.0, 1.0]))
                if mode == "direct":
                    amp = pol * lvl * 1e-3
                    an = D.measure_direct(lambda s: P.echoes(s, [(d, amp)]), rng, 1e-3, "white")
                else:
                    peak, sv = D.sweep_profile()
                    amp = pol * lvl * D.SWEEP_SIGMA * float(sv[d]) / peak
                    an = D.measure_sweep(lambda s: P.echoes(s, [(d, amp)]), rng, D.SWEEP_SIGMA, "white")
                hit = [x for x in an.detections() if abs(x["estimate"]["delay_samples"] - d) <= 1.0]
                if not hit:
                    misses += 1
                    sg = float(an.noise_sigma[int(round(an.main["time_samples"] + d)) % an.noise_sigma.size])
                    pk = 1.0 if mode == "direct" else D.sweep_profile()[0]
                    out["missed_echoes_high_level"].append({
                        "mode": mode, "a_over_sigma_nominal": lvl, "delay_samples": d, "amplitude": amp,
                        "a_over_sigma_vs_analysis_noise": abs(amp) * pk / sg if sg > 0 else None,
                        "nearby_reported": _arrivals(an, d)})
            if lvl < 7.0:
                out["low_level_counts"][f"{mode} {lvl:g}"] = res["fn"][mode][f"{lvl:g}"]["classes"]
    # bandwidth family; same trial order as bandwidth_family
    nb = k(40)
    kids = iter(fam[3].spawn(4 * nb))
    for f2 in (2500.0, 5000.0, 10000.0, 20000.0):
        peak, sv = D.sweep_profile(f2)
        for _ in range(nb):
            rng = D._rng(next(kids))
            d = int(rng.integers(20, 1000))
            amp = 10.0 * D.SWEEP_SIGMA * float(sv[d]) / peak
            ir, est = D.capture_sweep(lambda s: P.echoes(s, [(d, amp)]), rng, D.SWEEP_SIGMA, "white", f2=f2)
            an = S.analyse(ir, est)
            if not [x for x in an.detections() if abs(x["estimate"]["delay_samples"] - d) <= 1.0]:
                # Diagnostic only (explains the miss; the frozen thresholds are not changed): the same response
                # analysed with the kernel-model term disabled.
                diag = S.analyse(ir, est, kernel_model_margin_db=-300.0)
                out["bandwidth_misses"].append({"f2_hz": f2, "delay_samples": d, "amplitude": amp,
                                                "diagnostic_kernel_model_term_disabled": _arrivals(diag, d),
                                                "kernel": {k_: an.kernel[k_] for k_ in (
                                                    "main_lobe_halfwidth_samples",
                                                    "resolution_lobe_halfwidth_samples")},
                                                "nearby_reported": _arrivals(an, d)})
    Path(a.out).write_text(json.dumps(out, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps({"fp": len(out["false_positive_responses"]), "missed_high": len(out["missed_echoes_high_level"]),
                      "bandwidth_misses": len(out["bandwidth_misses"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
