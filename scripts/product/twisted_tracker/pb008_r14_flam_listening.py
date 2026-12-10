"""PB-008 round 14: a listening set for the slice-point "flam" (TASK.md sections 2 and 6), rendered by the PRODUCT's
engine (read-only checkout b3.1/checkpoint-5 ea44c8c, its own test-only release tail, TT_TAIL="<ms>,1" raised cosine).

The events are the worst of pb008_r14_flam.py's slice-point events with the product's OWN slice points (prv::detectSlices),
chosen at 2 ms: the 8 re-chops ('other', the largest peak change), the 4 in-order joints ('same', PLAY THRU), the 4
note-offs at a slice point ('off', the most high-frequency energy added). Each event is a render of its own: the break
from 120 ms before the slice point (PLAY THRU on), and on the next line (exactly at the slice point: 125 BPM speed 6,
5 760 samples a line, the instrument at 48 kHz so C-3 plays one frame a sample) the incoming slice, or a note-off.

Every file: the same 16 events in the same order, 16-bit mono WAV, 48 kHz, no gain change (the material is at a peak of
0.5, as in round 13). Each excerpt: 120 ms before the cut and 250 ms after, a 10 ms raised-cosine fade in and out at the
excerpt's ends (at least 110 ms from the cut), 300 ms of digital silence between excerpts and at both ends of the file.

Usage: pb008_r14_flam_listening.py <scenario_render (TAIL_STUDY)> <CC0 dir> <flam_rows.json> <out dir> <work dir>
"""
from __future__ import annotations
import json, os, subprocess, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pb008_r13_release as r13  # noqa: E402
import pb008_r14_flam as fl  # noqa: E402

SR = 48000
LINE = 5760
PRE, POST = int(0.120 * SR), int(0.250 * SR)
FADE = int(0.010 * SR)
GAP = int(0.300 * SR)
LENGTHS = ((0.0, "hard_cut"), (0.5, "0p5ms"), (2.0, "2ms"), (3.0, "3ms"))


def pick(rows):
    sel = [r for r in rows if r["placement"] == "product" and r["release_ms"] == 2.0]
    other = sorted([r for r in sel if r["incoming"] == "other"], key=lambda r: -r["peak_re_today_db"])[:8]
    same = sorted([r for r in sel if r["incoming"] == "same"], key=lambda r: -r["peak_re_today_db"])[:4]
    off = sorted([r for r in sel if r["incoming"] == "off"], key=lambda r: -r["added_hf_re_cut_db"])[:4]
    return other + same + off


def render_events(binary, cc0, events, work, ms):
    real, _ = r13.load_real(cc0)
    os.makedirs(work, exist_ok=True)
    insts, renders, k = [], [], 0
    for e in events:
        x = real[e["loop"]]
        pts = [p for p in fl.product_slices(x, os.environ["TT_SLICER"]) if p > 0]
        pts = [0] + pts
        b = e["slice_point"]
        i = pts.index(b)
        c = pts[i + 1] if i + 1 < len(pts) else b
        raw = os.path.join(work, e["loop"] + ".s16")
        if not os.path.exists(raw):
            np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2").tofile(raw)
        k += 1
        # slices: 0, the old note's start (one line before the slice point), the slice point, the re-chop's slice
        sl = sorted({0, b - LINE, b, c})
        insts.append(f"inst {k} {raw} {SR} slices={','.join(map(str, sl))} keys=1 thru=1")
        old_note = 37 + sl.index(b - LINE)
        if e["incoming"] == "off":
            ev = f"p:0:0:{k}:-1:{old_note} x:1:0"
        else:
            new_note = 37 + sl.index(b if e["incoming"] == "same" else c)
            ev = f"p:0:0:{k}:-1:{old_note} p:1:0:{k}:-1:{new_note}"
        renders.append(f"render ev{len(renders):02d} CLEAN 0 -1 0 125 6 1 0.40 {ev}")
    lines = []
    for ins, rnd in zip(insts, renders):
        lines += [ins, rnd]
    open(os.path.join(work, "s.txt"), "w").write("\n".join(lines) + "\n")
    env = {k2: v for k2, v in os.environ.items() if not k2.startswith("TT_")}
    env.update(TT_RAW="1", TT_LINES="64")
    if ms > 0:
        env["TT_TAIL"] = f"{ms},1"
    subprocess.run([binary, os.path.join(work, "s.txt"), work, str(SR)], check=True, env=env, capture_output=True)
    return [np.fromfile(os.path.join(work, f"ev{j:02d}.f32"), dtype="<f4").astype(np.float64) for j in range(len(renders))]


def excerpt(y):
    seg = y[LINE - PRE: LINE + POST].copy()
    w = 0.5 - 0.5 * np.cos(np.pi * np.arange(FADE) / FADE)
    seg[:FADE] *= w; seg[-FADE:] *= w[::-1]
    seg[0] = 0.0; seg[-1] = 0.0
    return seg


def write_wav(path, x):
    s = np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR); f.writeframes(s.tobytes())
    return s


def main(argv):
    binary, cc0, rows_json, out, work = argv[1:6]
    os.makedirs(out, exist_ok=True)
    events = pick(json.load(open(rows_json)))
    index = {"events": [{k: e[k] for k in ("loop", "slice_point", "incoming", "peak_re_today_db", "carried_db") if k in e}
                        | ({"added_hf_re_cut_db": e["added_hf_re_cut_db"]} if "added_hf_re_cut_db" in e else {}) for e in events],
             "files": {}}
    renders = {}
    for ms, tag in LENGTHS:
        ys = render_events(binary, cc0, events, os.path.join(work, tag), ms)
        renders[tag] = ys
        parts = [np.zeros(GAP)]
        for y in ys:
            parts += [excerpt(y), np.zeros(GAP)]
        x = np.concatenate(parts)
        name = f"pb008_r14_flam_{tag}.wav"
        s = write_wav(os.path.join(out, name), x)
        index["files"][name] = {"release_ms": ms, "seconds": round(s.size / SR, 3), "first_sample": int(s[0]), "last_sample": int(s[-1]),
                                "peak_dbfs": float(20 * np.log10(max(np.max(np.abs(s)), 1) / 32768.0))}
    # the product's renders against hard cut: peak in the 10 ms from the cut, per event (cf. the reconstruction's)
    hc = renders["hard_cut"]
    for tag in ("0p5ms", "2ms", "3ms"):
        index[f"product_peak_re_hard_cut_db_{tag}"] = [
            round(float(20 * np.log10(np.max(np.abs(y[LINE: LINE + 480])) / max(np.max(np.abs(h[LINE: LINE + 480])), 1e-9))), 2)
            if np.max(np.abs(h[LINE: LINE + 480])) > 1e-6 else None for y, h in zip(renders[tag], hc)]
    json.dump(index, open(os.path.join(out, "flam_listening_index.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
