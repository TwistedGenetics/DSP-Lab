"""Outgoing-voice release study: what the product does today on a same-track retrigger (engine renders, read only).

The outgoing note on line 6 and the incoming note on a later line of the same track (tempo 125, speed 1: 960
samples a line at 48 kHz), for every pair, model and envelope state of the study. Also the envelope's own release
on a keyboard note (key up), which the owner reports removes the audition click.

Usage: anticlick_today.py <scenario_render binary> <work dir>
"""
from __future__ import annotations
import json, sys
import numpy as np
from anticlick_families import MODELS, NAMES, RATE, SR, T0J, load, run
from anticlick_study import PAIRS


def main(binary, work):
    meta = json.load(open(work + "/families.json"))
    inst = [f"inst {i + 1} {work}/mat/{n}.s16 {RATE}" for i, n in enumerate(NAMES)]
    MODELS["A1200NOGRIT"] = ("A1200", -1, 0)
    lines, names = list(inst), []
    for mk in meta["models"] + ["A500", "A1200"]:
        model, eight, grit = MODELS[mk]
        for env in (0, 1):
            for old, new in PAIRS:
                if new is None:
                    continue
                c = meta["cuts"][old]
                nm = f"T_{mk}_e{env}_{old}_{new}"
                lines.append(f"render {nm} {model} {eight} {grit} {env} 125 1 8 1.2 p:6:0:{NAMES.index(old) + 1}:-1 p:{6 + c // 960}:0:{NAMES.index(new) + 1}:-1")
                names.append(nm)
            for old in meta["cuts"]:
                c = meta["cuts"][old]
                nm = f"R_{mk}_e{env}_{old}"
                lines.append(f"render {nm} {model} {eight} {grit} {env} 125 6 8 1.2 j:{T0J}:37:{NAMES.index(old) + 1} o:{T0J + c}:37")
                names.append(nm)
    run(binary, lines, work + "/today")
    np.savez_compressed(work + "/today.npz", **{n: load(work + "/today", n).astype(np.float32) for n in names})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
