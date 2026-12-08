"""Independent evaluation of a drum re-hit correction on roll renders (drum_rolls driver). Measurement only.

For every ringing drum, roll interval, velocity pattern and decay setting, and for each way of handling a repeated hit
that the build offers (hard / tail3 / ramp1 / build), this reports:

  peak_db_over_single     roll peak over the same drum's single-hit peak (left channel)
  peak_abs                absolute roll peak (1.0 = full scale per channel at the synth output, before the mixer)
  worst_step_over_onset   largest sample-to-sample step at a repeated hit (repeat_hit_steps) over the onset step of
                          the same drum's single full-velocity hit
  attack_step_ratio_min   smallest such ratio: below 1 means a repeated hit has less edge than the drum's own attack
  attack_corr_min         lowest normalised correlation between the 4 ms after a repeated hit and the single hit's
                          first 4 ms (only for intervals of at least 5.5 ms and flat velocity)
  bass_db_re_hard         energy below 150 Hz over the whole render, relative to the hard mode
  energy_db_re_hard       total energy relative to the hard mode
  level_spread_db         spread of the per-hit peak level over hits 4..16 (flat velocity; intervals >= 5.5 ms)
  hf_burst_db_over_single energy above 4 kHz in the 5 ms around a repeated hit (1 ms before to 4 ms after, Hann
                          window), largest over the repeated hits, relative to the same window of the single
                          full-velocity hit: a broadband measure of an added edge, independent of the step measure
                          (intervals >= 5.5 ms)

    python measure_rolls.py --rolls DIR --out results.json
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "src"))
from dsp_lab.analysis import discontinuity as D  # noqa: E402

BASS_HZ = 150.0
HF_HZ = 4000.0


def _hf(x: np.ndarray, at: int, sr: int) -> float:
    a, b = at - int(0.001 * sr), at + int(0.004 * sr)
    seg = x[a:b] * np.hanning(b - a)
    X = np.abs(np.fft.rfft(seg)) ** 2
    f = np.fft.rfftfreq(seg.size, 1.0 / sr)
    return float(X[f >= HF_HZ].sum())


def _left(p: pathlib.Path) -> tuple[int, np.ndarray]:
    sr, x = wavfile.read(p)
    return int(sr), x[:, 0].astype(np.float64)


def _db(v: float) -> float | None:
    return 20.0 * math.log10(v) if v > 0 else None


def _bass_energy(x: np.ndarray, sr: int) -> tuple[float, float]:
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(x.size, 1.0 / sr)
    p = np.abs(X) ** 2
    return float(p[f < BASS_HZ].sum()), float(p.sum())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rolls", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--meta", default="{}")
    a = ap.parse_args()
    idx = {}
    for line in (a.rolls / "rolls_index.tsv").read_text().splitlines():
        name, sr, lat, hits = line.split("\t")
        idx[name] = (int(sr), int(lat), [tuple(int(v) for v in h.split(":")) for h in hits.strip(",").split(",")])
    singles = {}
    for name in idx:
        if name.endswith("_single"):
            sr, x = _left(a.rolls / f"{name}.wav")
            at = idx[name][2][0][0] + idx[name][1]
            onset = float(np.abs(np.diff(x))[at - 7:at + 9].max())
            singles[name[: -len("_single")]] = (float(np.abs(x).max()), x[at:at + int(0.004 * sr)].copy(), onset, _hf(x, at, sr))
    rows = []
    for name in sorted(n for n in idx if "_roll" in n):
        sr, lat, hits = idx[name]
        head, rest = name.split("_roll")
        gap_us, pattern, decay = rest.split("_")
        gap_us = int(gap_us[:-2])
        machine, drum_mode = head.split("_", 1)
        drum, mode = drum_mode.rsplit("_", 1)
        _, x = _left(a.rolls / f"{name}.wav")
        peak1, att1, on1, hf1 = singles[head]
        pos = [h[0] + lat for h in hits]
        rec = {"file": name, "machine": machine, "drum": drum, "mode": mode, "gap_us": gap_us, "pattern": pattern,
               "decay": decay, "peak_abs": float(np.abs(x).max()),
               "peak_db_over_single": _db(float(np.abs(x).max()) / peak1) if decay == "default" else None}
        gap = pos[1] - pos[0]
        if gap >= 17:                                  # the step window (16 samples) must not span two hits
            r = D.repeat_hit_steps(x, pos)
            # reference: the onset step of the single full-velocity hit, so that quieter first hits (accent and
            # crescendo patterns) do not inflate the ratio
            ratios = [v / on1 for v in r["repeat_steps"]]
            rec["worst_step_over_onset"] = max(ratios)
            rec["attack_step_ratio_min"] = min(ratios)
        else:                                          # hits closer than the window: the largest step anywhere in the roll
            d = np.abs(np.diff(x))
            rec["worst_step_over_onset"] = float(d[pos[0] + 9:pos[-1] + 16].max()) / on1
            rec["attack_step_ratio_min"] = None
        n4 = att1.size
        if gap >= int(0.0055 * sr) - 1 and hf1 > 0:
            rec["hf_burst_db_over_single"] = 10.0 * math.log10(max(max(_hf(x, p, sr) for p in pos[1:]), 1e-300) / hf1)
        if pattern == "flat" and gap >= n4 and decay == "default":
            cs = []
            for p in pos[1:]:
                seg = x[p:p + n4]
                den = float(np.linalg.norm(seg) * np.linalg.norm(att1))
                cs.append(float(seg @ att1) / den if den > 0 else 0.0)
            rec["attack_corr_min"] = min(cs)
            pk = [float(np.abs(x[p:p + gap]).max()) for p in pos[3:]]
            rec["level_spread_db"] = _db(max(pk) / min(pk))
        b, e = _bass_energy(x, sr)
        rec["_bass"], rec["_energy"] = b, e
        rows.append(rec)
    key = lambda r: (r["machine"], r["drum"], r["gap_us"], r["pattern"], r["decay"])
    hard = {key(r): r for r in rows if r["mode"] == "hard"}
    for r in rows:
        h = hard.get(key(r))
        if h is not None:
            r["bass_db_re_hard"] = 10.0 * math.log10(r["_bass"] / h["_bass"]) if h["_bass"] > 0 and r["_bass"] > 0 else None
            r["energy_db_re_hard"] = 10.0 * math.log10(r["_energy"] / h["_energy"]) if h["_energy"] > 0 else None
    for r in rows:
        del r["_bass"], r["_energy"]
    rt = []
    f = a.rolls / "realtime.tsv"
    if f.exists():
        lines = f.read_text().splitlines()
        cols = lines[0].split("\t")
        rt = [dict(zip(cols, l.split("\t"))) for l in lines[1:]]
    a.out.write_text(json.dumps({"purpose": "drum re-hit correction, independent evaluation on roll renders; measurement only, no verdict",
                                 "meta": json.loads(a.meta), "bass_limit_hz": BASS_HZ, "rolls": rows, "realtime": rt}, indent=1) + "\n")
    print(len(rows), "rolls;", len(rt), "real-time rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
