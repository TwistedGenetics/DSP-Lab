"""PB-008 round 12: render the listening sets through the product's engine with its own test-only release tail
(Player::setTailStudy, b3.1/checkpoint-3; read only), plus each note alone in place for the measurements.

Usage: pb008_render.py <scenario_render built with TAIL_STUDY> <work dir>
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np
from pb008_material import NAMES, RATE, materials, sets

SR = 48000
CANDIDATES = {"hard_cut": None, "cosine_0p5ms": "0.5,1", "cosine_1ms": "1,1", "cosine_2ms": "2,1", "cosine_3ms": "3,1", "cosine_5ms": "5,1",
              "cosine_0p1ms": "0.1,1", "cosine_0p25ms": "0.25,1", "linear_1ms": "1,0", "linear_2ms": "2,0", "linear_5ms": "5,0"}
MODELS = {"CLEAN16": ("CLEAN", 0, -1), "CLEAN": ("CLEAN", -1, -1), "A500": ("A500", -1, -1), "S950": ("S950", -1, -1)}


def event_text(e):
    if e[0] == "p":
        return f"p:{e[1]}:{e[2]}:{NAMES.index(e[3]) + 1}:-1:{e[4]}"
    if e[0] == "x":
        return f"x:{e[1]}:{e[2]}"
    if e[0] == "j":
        return f"j:{int(round(e[1] * SR))}:{e[2]}:{NAMES.index(e[3]) + 1}" + (f":{e[4]}" if len(e) > 4 else "")
    return f"o:{int(round(e[1] * SR))}:{e[2]}"


def run(binary, lines, out, tail=None):
    os.makedirs(out, exist_ok=True)
    open(out + "/s.txt", "w").write("\n".join(lines) + "\n")
    env = {**os.environ, "TT_RAW": "1", "TT_LINES": "256"}
    env.pop("TT_TAIL", None)
    if tail:
        env["TT_TAIL"] = tail
    subprocess.run([binary, out + "/s.txt", out, str(SR)], check=True, env=env)


def load(out, name):
    return np.fromfile(f"{out}/{name}.f32", dtype="<f4")


def main(binary, work):
    os.makedirs(work + "/mat", exist_ok=True)
    m = materials(); inst = []
    for i, n in enumerate(NAMES):
        m[n].tofile(f"{work}/mat/{n}.s16"); inst.append(f"inst {i + 1} {work}/mat/{n}.s16 {RATE}")
    S = sets(); out = {}
    for mk, (model, eight, grit) in MODELS.items():
        for cand, tail in CANDIDATES.items():
            if mk != "CLEAN16" and cand not in ("hard_cut", "cosine_1ms", "cosine_2ms", "cosine_5ms"):
                continue
            lines = list(inst)
            for name, (tempo, speed, secs, ev, _) in S.items():
                if name.startswith("F_"):
                    continue
                lines.append(f"render {name} {model} {eight} {grit} 0 {tempo} {speed} 8 {secs} " + " ".join(event_text(e) for e in ev))
                if mk == "CLEAN16" and name in ("B_bass_retrigger", "C_drums") and cand in ("hard_cut", "cosine_1ms", "cosine_2ms"):
                    lines.append(f"render {name}_envON {model} {eight} {grit} 1 {tempo} {speed} 8 {secs} " + " ".join(event_text(e) for e in ev))
            d = f"{work}/r_{mk}_{cand}"; run(binary, lines, d, tail)
            for name in S:
                if name.startswith("F_"):
                    continue
                out[f"{mk}|{cand}|{name}"] = load(d, name)
                if os.path.exists(f"{d}/{name}_envON.f32"):
                    out[f"{mk}|{cand}|{name}_envON"] = load(d, name + "_envON")
                tf = f"{d}/{name}.tails"
                if os.path.exists(tf):
                    out[f"{mk}|{cand}|{name}|stolen"] = np.array([int(open(tf).read())])
    # forced interruption: the product's tail at 30 ms (a length no candidate has) against 1 and 5 ms
    for tail in ("30,1", "5,1", "1,1", None):
        tempo, speed, secs, ev, _ = S["F_forced_interruption"]
        d = f"{work}/forced_{tail or 'off'}".replace(",", "_")
        run(binary, inst + [f"render F CLEAN 0 -1 0 {tempo} {speed} 8 {secs} " + " ".join(event_text(e) for e in ev)], d, tail)
        out[f"CLEAN16|{tail or 'off'}|F_forced_interruption"] = load(d, "F")
        if os.path.exists(f"{d}/F.tails"):
            out[f"CLEAN16|{tail or 'off'}|F_forced_interruption|stolen"] = np.array([int(open(f"{d}/F.tails").read())])
    # live against offline: the same renders with the largest block 32 and 1024 samples (default 256)
    for blk in ("32", "1024"):
        for cand in ("hard_cut", "cosine_1ms", "cosine_5ms"):
            lines = list(inst)
            for name in ("D_jungle_170", "E1_keyboard_audition"):
                tempo, speed, secs, ev, _ = S[name]
                lines.append(f"render {name} CLEAN 0 -1 0 {tempo} {speed} 8 {secs} " + " ".join(event_text(e) for e in ev))
            d = f"{work}/blk{blk}_{cand}"; os.environ["TT_BLOCK"] = blk
            try:
                run(binary, lines, d, CANDIDATES[cand])
            finally:
                os.environ.pop("TT_BLOCK")
            for name in ("D_jungle_170", "E1_keyboard_audition"):
                out[f"block{blk}|{cand}|{name}"] = load(d, name)
    # each pattern note alone, in place (CLEAN16, study off): what the note would do if nothing cut it
    lines = list(inst); idx = {}
    for name, (tempo, speed, secs, ev, _) in S.items():
        if name.startswith("F_"):
            continue
        for k, e in enumerate(ev):
            if e[0] != "p":
                continue
            lines.append(f"render solo_{name}_{k} CLEAN 0 -1 0 {tempo} {speed} 8 {secs} {event_text(e)}")
            idx[f"solo|{name}|{k}"] = [e[1], e[2], e[3], e[4]]
    # each key note alone (key down, never released), CLEAN 16-bit, study off
    tempo, speed, secs, ev, _ = S["E1_keyboard_audition"]
    for k, e in enumerate(ev):
        if e[0] == "j":
            lines.append(f"render ksolo_{k} CLEAN 0 -1 0 {tempo} {speed} 8 {secs} {event_text(e)}")
            idx[f"ksolo|E1_keyboard_audition|{k}"] = [e[1], e[2], e[3]]
    run(binary, lines, work + "/solo")
    for key in idx:
        kind, name, k = key.split("|")
        out[key] = load(work + "/solo", f"solo_{name}_{k}" if kind == "solo" else f"ksolo_{k}")
    np.savez_compressed(work + "/renders.npz", **out)
    json.dump({"sr": SR, "solo": idx, "sets": {k: {"tempo": v[0], "speed": v[1], "seconds": v[2], "events": v[3], "description": v[4]} for k, v in S.items()}},
              open(work + "/renders.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
