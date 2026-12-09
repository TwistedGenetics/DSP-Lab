"""Sample-event measurements on renders from the sample_trigger driver. Measurement only: no verdict.

Per render (left channel):
  onset_step_db      largest sample-to-sample step in the 2 ms after the first non-zero sample, dB re the render's peak
  end_step_db        the same in the 2 ms before the last non-zero sample
  dc_db              mean level of the sounding part (whole render between first and last non-zero), dBFS, with sign
  mark_steps_db      largest step from 16 samples before to 1.5 ms after each event mark (retrigger, key press,
                     release), dB re peak
  isolated_events    within-signal events of the discontinuity scan that do not recur at an audio-rate period
    python measure_triggers.py --renders DIR --out results.json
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


def _db(v: float) -> float | None:
    return 20.0 * math.log10(v) if v > 0 else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--renders", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--meta", default="{}")
    a = ap.parse_args()
    rows = []
    for line in (a.renders / "trigger_index.tsv").read_text().splitlines():
        name, sr, marks = line.split("\t")
        sr = int(sr)
        marks = [int(m) for m in marks.strip(",").split(",") if m]
        _, x = wavfile.read(a.renders / f"{name}.wav")
        x = x[:, 0].astype(np.float64)
        setup, kind, event = name.rsplit("_", 2)
        rec = {"file": name, "setup": setup, "sample": kind, "event": event, "fs_hz": sr, "peak": float(np.abs(x).max())}
        nz = np.flatnonzero(np.abs(x) > 0)
        if nz.size and rec["peak"] > 0:
            first, last = int(nz[0]), int(nz[-1])
            d = np.abs(np.diff(x))
            w = int(0.002 * sr)
            rec["first_nonzero"], rec["last_nonzero"] = first, last
            rec["onset_step_db"] = _db(float(d[max(0, first - 1): first + w].max()) / rec["peak"])
            rec["end_step_db"] = _db(float(d[max(0, last - w): min(d.size, last + 1)].max()) / rec["peak"])
            m = float(np.mean(x[first:last + 1]))
            rec["dc"] = m
            rec["dc_db"] = _db(abs(m))
            rec["mark_steps_db"] = [_db(float(d[max(0, mk - 16): mk + int(0.0015 * sr)].max()) / rec["peak"]) for mk in marks if mk + int(0.0015 * sr) < d.size]
            scan = D.scan(x, float(sr))
            rr = D.recurring(scan)
            rec["isolated_events"] = [{"sample": e["sample"], "score": round(e["score"], 1)} for e in rr["isolated_within_signal"]]
            rec["recurring_events"] = rr["counts"]["recurring"]
        rows.append(rec)
    a.out.write_text(json.dumps({"purpose": "sample-event measurements; measurement only, no verdict", "meta": json.loads(a.meta), "renders": rows}, indent=1) + "\n")
    print(len(rows), "renders")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
