"""PB-008 round 15 (TASK.md sections 2 and 16): a listening pair for the slicer-correction question.

One re-ordered chop of the CC0 `loop_breakbeat` (Sonic Pi etc/samples @ 33a17f5; the file itself is never committed,
only this render of it), played by the product's own engine (b3.1/checkpoint-6, read only; `scenario_render` built by
DSP-Lab) in its DEFAULT slice playback (SLICE TO KEYS, no PLAY THRU: each slice stops at its own end; no tail study, no
guard: the app's sound). Two files differ ONLY in the slice points:
  A  the product's points (prv::detectSlices, sensitivity 0.5)
  B  the same points after the round 15 candidate's refineSliceOnsets (23 of 24 moved, 6.5-8.3 ms earlier)
The order of slices is a fixed permutation (seed 15), one slice a line at tempo 127, speed 4 (78.7 ms a line, the loop's
own slice spacing), 32 lines, CLEAN, mono, 48 kHz. The same gain for both (the loop scaled to 0.5 peak, as every round
13-15 study). Each file starts and ends with 300 ms of digital silence; the render ends after the last slice has ended.
Nothing is normalised per file. Nothing has been heard.

Usage: pb008_r15_slice_listening.py <scenario_render> <slicer_points with refine> <CC0 dir> <work> <out dir>
"""
from __future__ import annotations
import json, os, subprocess, sys, wave
import numpy as np

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pb008_r15_engine as E  # noqa: E402


def points(slicer, path, refine):
    out = subprocess.run([slicer, path, str(SR), "0.5", "64", "1" if refine else "0"], check=True, capture_output=True, text=True).stdout
    return [int(v) for v in out.split()]


def write_wav(path, x):
    s = np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes(s.tobytes())
    return s


def main(argv):
    binary, slicer, cc0, work, out = argv[1:6]
    os.makedirs(work, exist_ok=True); os.makedirs(out, exist_ok=True)
    x = np.fromfile(os.path.join(cc0, "loop_breakbeat.f32"), dtype="<f4").astype(np.float64)
    x = 0.5 * x / np.max(np.abs(x))
    raw = os.path.join(work, "break.s16")
    E.s16(x).tofile(raw)
    pa, pb = points(slicer, raw, False), points(slicer, raw, True)
    assert len(pa) == len(pb)
    order = np.random.default_rng(15).permutation(np.resize(np.arange(len(pa)), 32))
    ev = " ".join(f"p:{ln}:0:1:-1:{37 + int(order[ln])}" for ln in range(32))
    res, idx = {}, {"material": "Sonic Pi loop_breakbeat @ 33a17f5 (CC0 1.0), decoded ffmpeg -ac 1 -ar 48000, 0.5 peak",
                    "engine": "Twisted Tracker b3.1/checkpoint-6 (c4ec656) through DSP-Lab scenario_render; default slice playback",
                    "order": [int(v) for v in order], "points_product": pa, "points_refined": pb, "files": {}}
    for tag, pts in (("A_product_points", pa), ("B_refined_points", pb)):
        insts = [f"inst 1 {raw} {SR} slices={','.join(map(str, pts))} keys=1"]
        r = E.run(binary, insts, [f"render s CLEAN -1 -1 0 127 4 1 3.0 {ev}"], os.path.join(work, tag))[0]["s"]
        last = int(np.flatnonzero(np.abs(r) > 0)[-1]) + 1
        y = np.concatenate([np.zeros(int(0.3 * SR)), r[:last], np.zeros(int(0.3 * SR))])
        name = f"pb008_r15_slices_{tag}.wav"
        s = write_wav(os.path.join(out, name), y)
        res[tag] = s
        idx["files"][name] = {"samples": int(s.size), "first_nonzero": int(np.flatnonzero(s)[0]), "last_nonzero": int(np.flatnonzero(s)[-1]),
                              "starts_and_ends_silent": bool(s[:4800].max() == 0 and s[-4800:].max() == 0 and s[:4800].min() == 0 and s[-4800:].min() == 0),
                              "peak_dbfs": float(20 * np.log10(np.max(np.abs(s)) / 32768.0))}
    with open(os.path.join(out, "slice_listening_index.json"), "w") as f:
        json.dump(idx, f, indent=1)
    print(json.dumps(idx["files"], indent=1))


if __name__ == "__main__":
    main(sys.argv)
