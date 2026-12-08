"""Characterisation of the discontinuity scan (time.discontinuities revision 1) for LIM-105. Exploratory, descriptive.

Declared before the first run (this file is committed before it is run; the result is recorded once):

Q1  False events. On clean synthetic material with no inserted jump, how many `within_signal` events per second does
    the scan report at the provisional threshold 4?
Q2  Detection. A step of size r x (RMS of the preceding 5 ms) is added from a random sample onward. For
    r in {0.01, 0.03, 0.1, 0.3, 1, 3}, in what fraction of 200 trials is an event reported within 3 samples of it?

Material classes (48 kHz, 2 s): steady sines (5 frequencies), a decaying pitch-dropping drum tone, white Gaussian
noise, low-passed noise, a band-limited saw, a naive saw (its own resets are real discontinuities: characteristic
texture), and 8-bit sample-and-hold playback of a sine and of noise at about 8.3 kHz (Amiga-style stepping:
characteristic texture).

There is NO acceptance rule: nothing passes or fails. The numbers describe the tool, so that LIM-105 can state what
it does and does not find. The threshold is not changed by this script. Expected in advance (recorded so that
surprises are visible): stepped and naive-saw material hides small jumps (the method's stated blind spot); smooth
material shows steps of r >= 0.1.

Seed: exploratory root from the label below (see docs/MATHEMATICAL_CONTRACTS.md for spent roots).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "src"))
from dsp_lab.analysis import discontinuity as D  # noqa: E402

LABEL = "DSP-LAB product audio click calibration round 1 (exploratory)"
ROOT = int(hashlib.sha256(LABEL.encode()).hexdigest()[:16], 16) % 2 ** 63
FS, N, TRIALS = 48000, 96000, 200
RATIOS = (0.01, 0.03, 0.1, 0.3, 1.0, 3.0)


def material(rng: np.random.Generator) -> dict[str, np.ndarray]:
    t = np.arange(N) / FS
    out = {f"sine_{f}Hz": 0.5 * np.sin(2 * np.pi * f * t) for f in (55, 220, 1000, 5000, 12000)}
    out["drum_tone"] = np.tile(0.8 * np.sin(2 * np.pi * (50 * t[:24000] + 5 * (1 - np.exp(-30 * t[:24000])))) * np.exp(-6 * t[:24000]), 4)
    w = rng.standard_normal(N)
    out["white_noise"] = 0.2 * w
    k = np.exp(-np.arange(64) / 6.0)
    out["lowpassed_noise"] = 0.2 * np.convolve(w, k / np.sqrt(np.sum(k ** 2)), mode="same")
    f0 = 110.0
    h = np.arange(1, int(0.45 * FS / f0))
    out["bandlimited_saw"] = 0.4 * (2 / np.pi) * np.sum(np.sin(2 * np.pi * f0 * np.outer(t, h)) / h * (-1.0) ** (h + 1), axis=1)
    out["naive_saw"] = 0.4 * (2 * ((f0 * t) % 1.0) - 1)
    held = np.floor(np.arange(N) * 8287.0 / FS).astype(int)                 # sample-and-hold at 8287 Hz
    src_t = np.arange(held.max() + 1) / 8287.0
    q = lambda v: np.round(v * 127) / 127                                   # 8 bits
    out["8bit_hold_sine"] = q(0.5 * np.sin(2 * np.pi * 220 * src_t))[held]
    out["8bit_hold_noise"] = q(np.clip(0.2 * rng.standard_normal(src_t.size), -1, 1))[held]
    return out


def main() -> int:
    rng = np.random.default_rng(ROOT)
    mats = material(rng)
    rows = []
    for name, x in mats.items():
        clean = D.scan(x, FS)
        within = [e for e in clean["events"] if e["class"] == D.WITHIN]
        row = {"material": name, "clean_within_signal_events_per_second": len(within) / (N / FS),
               "clean_max_score": clean["max_score"], "detection": {}}
        clean_at = np.array([e["sample"] for e in clean["events"]], dtype=int)
        pos = rng.integers(FS // 10, N - FS // 10, size=TRIALS)
        for r in RATIOS:
            hit = 0
            for p in pos:
                rms = float(np.sqrt(np.mean(x[p - 240:p] ** 2)))
                y = x.copy()
                y[p:] += r * rms
                ev = D.scan(y, FS)["events"]
                near = [e for e in ev if abs(e["sample"] - p) <= 3]
                # an event the clean material already has at that place does not count as a detection
                if near and not np.any(np.abs(clean_at - p) <= 3):
                    hit += 1
            row["detection"][str(r)] = hit / TRIALS
        rows.append(row)
        print(name, round(row["clean_within_signal_events_per_second"], 2), row["detection"], flush=True)
    out = pathlib.Path(__file__).resolve().parents[3] / "results" / "research" / "product_audio" / "click_calibration_round1.json"
    out.write_text(json.dumps({"label": LABEL, "root": ROOT, "fs_hz": FS, "samples": N, "trials_per_cell": TRIALS,
                               "threshold": D.DEFAULT_THRESHOLD, "method": {"id": D.METHOD_ID, "revision": D.METHOD_REVISION},
                               "step_definition": "added from a random sample onward; size = ratio x RMS of the preceding 5 ms",
                               "acceptance_rule": None, "rows": rows}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
