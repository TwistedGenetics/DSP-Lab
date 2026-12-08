"""Retrigger measurements on headless renders of Twisted Tracker (formerly Paula's Revenge).

Reads the WAV files written by drum_render / player_render (baseline and candidate builds) and writes one JSON record.
Measurement only: no verdict. The statistic is deliberately simple and independent of the product code: the largest
sample-to-sample step in a short window at each repeated hit, compared with the same drum's first-hit onset step.

    python measure.py --drums DIR --drums-candidate DIR --player DIR --player-candidate DIR --out results.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

import numpy as np
from scipy.io import wavfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "src"))
from dsp_lab.analysis import discontinuity as D  # noqa: E402

LINE_S = 6 * 2.5 / 170.0          # one pattern line at 170 BPM, speed 6 (a 16th)
VARIANTS = ("retrig16", "retrig16_long", "retrig32_long", "retrig16_accent_long")


def _left(path: pathlib.Path) -> tuple[int, np.ndarray]:
    sr, x = wavfile.read(path)
    return int(sr), x[:, 0].astype(float)


def _index(d: pathlib.Path) -> dict[str, tuple[int, int, list[int]]]:
    rows = {}
    for line in (d / "index.tsv").read_text().splitlines():
        name, sr, lat, hits = line.split("\t")
        rows[name] = (int(sr), int(lat), [int(q.split(":")[0]) for q in hits.strip(",").split(",")])
    return rows


def _steps(d: pathlib.Path, name: str, rows) -> tuple[np.ndarray, list[float]]:
    sr, lat, hits = rows[name]
    _, x = _left(d / f"{name}.wav")
    dd = np.abs(np.diff(x))
    return x, [float(dd[at + lat - 6: at + lat + 10].max()) for at in hits]


def drums(d: pathlib.Path) -> list[dict]:
    rows = _index(d)
    out = []
    for name in sorted(n for n in rows if n.endswith("_single")):
        base = name[: -len("_single")]
        machine, sr, drum = base.split("_", 2)
        x, r0 = _steps(d, name, rows)
        scan = D.scan(x, float(sr))
        rec = {"machine": machine, "fs_hz": int(sr), "drum": drum, "peak_left": float(np.abs(x).max()),
               "first_hit_onset_step": r0[0],
               "single_within_signal_events": sum(e["class"] == "within_signal" for e in scan["events"])}
        for v in VARIANTS:
            _, r = _steps(d, f"{base}_{v}", rows)
            rec[f"{v}_worst_step"] = max(r[1:])
            rec[f"{v}_worst_step_over_onset"] = max(r[1:]) / r0[0]
        out.append(rec)
    return out


def player(d: pathlib.Path) -> list[dict]:
    out = []
    for f in sorted(d.glob("*_single.wav")):
        base = f.name[: -len("_single.wav")]
        model, source = base.split("_", 1)
        sr, x1 = _left(f)
        _, x = _left(d / f"{base}_retrig16.wav")
        first = int(np.argmax(np.abs(x1) > 1e-4))
        dd, d1 = np.abs(np.diff(x)), np.abs(np.diff(x1))
        onset = float(d1[first - 2: first + 40].max())
        steps = [float(dd[first + round(j * LINE_S * sr) - 12: first + round(j * LINE_S * sr) + 40].max()) for j in range(1, 8)]
        out.append({"model": model, "source": source, "fs_hz": sr, "peak_left": float(np.abs(x).max()),
                    "first_hit_onset_step": onset, "single_hit_largest_step": float(d1.max()),
                    "retrig16_worst_step": max(steps), "retrig16_worst_step_over_onset": max(steps) / onset})
    return out


def manifest(d: pathlib.Path) -> dict[str, str]:
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(d.glob("*.wav"))}


def main() -> int:
    ap = argparse.ArgumentParser()
    for a in ("drums", "drums-candidate", "player", "player-candidate"):
        ap.add_argument(f"--{a}", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--meta", default="{}")
    a = ap.parse_args()
    b, c = manifest(a.drums), manifest(a.drums_candidate)
    rec = {"purpose": "retrigger step measurements, Twisted Tracker headless renders; measurement only, no verdict",
           "meta": json.loads(a.meta), "method": {"statistic": "largest |x[n]-x[n-1]| at each repeated hit over the first-hit onset step",
                                                    "scan": {"id": D.METHOD_ID, "revision": D.METHOD_REVISION}},
           "drums_baseline": drums(a.drums), "drums_candidate": drums(a.drums_candidate),
           "player_baseline": player(a.player), "player_candidate": player(a.player_candidate),
           "single_hits_identical_baseline_vs_candidate": {
               "files": sum(n.endswith("_single.wav") for n in b),
               "identical": sum(b[n] == c[n] for n in b if n.endswith("_single.wav"))},
           "baseline_render_sha256": {"drums": b, "player": manifest(a.player)}}
    a.out.write_text(json.dumps(rec, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
