"""Outgoing-voice release study, step 1: render through the product engine (read only) and reduce.

For an outgoing note cut at sample tc, the product today removes the voice at once. A release of N samples applied to
the outgoing voice BEFORE the model's output filters cannot be produced from outside the product, but it can be
computed exactly from renders the unmodified engine can make, because every stage after the voice gain is linear and
time-invariant in the configurations used here (8CH GRIT off; levels below the safety limiter):

    faded(t) = sum_{j=0..N} a_j * G_j(t),   a_j = w_{j-1} - w_j,  w_{-1} = 1,  w_N = 0

where G_j is the engine's render of the outgoing note removed at exactly sample tc + j (stop() for pattern notes, key
up for keyboard notes with the envelope off) and w_j is the release gain at sample tc + j. One family of G_j
(j = 0..240, 5 ms at 48 kHz) serves every duration and shape. The identity is checked against a direct
gain-times-stem composition in CLEAN, which has no output filter (the two must agree to rounding).

Usage: anticlick_families.py <scenario_render binary> <work dir> [quick]
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np
from anticlick_materials import MODELS, NAMES, RATE, materials

SR = 48000
T0P = 5760          # pattern note on line 1 (tempo 125, speed 6: 5760 samples a line at 48 kHz)
T0J = 4800          # key down
K = 240             # 5 ms
PRE, POST = 512, 14400
DUR_MS = [0.0, 0.1, 0.25, 0.5, 1.0, 2.0, 3.0, 5.0]
SHAPES = ["linear", "cosine"]


def window(shape, n):
    """Release gains w_0..w_{n-1} (sample tc+j), zero from tc+n."""
    j = np.arange(n, dtype=np.float64)
    u = (j + 1) / (n + 1)
    return 1 - u if shape == "linear" else 0.5 * (1 + np.cos(np.pi * u))


def weights(w):
    full = np.concatenate(([1.0], w, [0.0]))
    return full[:-1] - full[1:]          # a_0..a_n


def run(binary, lines, out):
    os.makedirs(out, exist_ok=True)
    open(out + "/s.txt", "w").write("\n".join(lines) + "\n")
    subprocess.run([binary, out + "/s.txt", out, str(SR)], check=True, env={**os.environ, "TT_RAW": "1"})


def load(out, name):
    return np.fromfile(f"{out}/{name}.f32", dtype="<f4").astype(np.float64)


def main(binary, work, quick):
    os.makedirs(work + "/mat", exist_ok=True)
    m = materials(); inst = []
    for i, n in enumerate(NAMES):
        m[n].tofile(f"{work}/mat/{n}.s16"); inst.append(f"inst {i + 1} {work}/mat/{n}.s16 {RATE}")
    models = ["CLEAN16", "CLEAN", "A500NOGRIT", "S950"] if quick else [k for k in MODELS if k not in ("A500", "A1200")] + ["A1200NOGRIT"]
    MODELS["A1200NOGRIT"] = ("A1200", -1, 0)
    # stems: one note alone, never cut
    lines = list(inst)
    for mk in models:
        model, eight, grit = MODELS[mk]
        for env in (0, 1):
            for i, n in enumerate(NAMES):
                lines.append(f"render P_{mk}_e{env}_{n} {model} {eight} {grit} {env} 125 6 8 2.0 p:1:0:{i + 1}:-1")
                lines.append(f"render J_{mk}_e{env}_{n} {model} {eight} {grit} {env} 125 6 8 2.0 j:{T0J}:37:{i + 1}")
    run(binary, lines, work + "/stems")
    stems = {}
    for mk in models:
        for env in (0, 1):
            for n in NAMES:
                stems[f"P_{mk}_e{env}_{n}"] = load(work + "/stems", f"P_{mk}_e{env}_{n}")[T0P:].astype(np.float32)
                stems[f"J_{mk}_e{env}_{n}"] = load(work + "/stems", f"J_{mk}_e{env}_{n}")[T0J:].astype(np.float32)
    np.savez_compressed(work + "/stems.npz", **stems)
    # cut offsets: the tick (960 samples) between 60 and 240 ms at which the outgoing note is largest (CLEAN16, no envelope)
    cuts = {}
    for n in ("BASS", "BASSH", "KICK", "SNARE", "BREAK"):
        s = stems[f"P_CLEAN16_e0_{n}"]
        cand = [k * 960 for k in range(3, 13)]
        cuts[n] = int(max(cand, key=lambda c: abs(float(s[c]))))
    roll_ms = [1, 2, 3, 5, 10, 20, 40, 80]
    fams = []
    for mk in models:
        for n in cuts:
            for env in (0, 1):
                fams.append(("seq", mk, env, n, cuts[n]))
            fams.append(("key", mk, 0, n, cuts[n]))
    for mk in [x for x in ("CLEAN16", "CLEAN", "A500NOGRIT", "S950") if x in models]:
        for n in ("KICK", "SNARE", "BASS", "CHOPA"):
            for ms in roll_ms:
                fams.append(("seq", mk, 0, n, ms * 48))
    fams = list(dict.fromkeys(fams))
    meta = {"sr": SR, "K": K, "pre": PRE, "post": POST, "cuts": cuts, "roll_ms": roll_ms, "models": models, "families": []}
    red = {}
    for fi, (path, mk, env, n, off) in enumerate(fams):
        model, eight, grit = MODELS[mk]
        i = NAMES.index(n) + 1
        t0 = T0P if path == "seq" else T0J
        tc = t0 + off
        secs = (tc + K + POST + 64) / SR
        lines = list(inst)
        for j in range(K + 1):
            ev = f"p:1:0:{i}:-1 s:{tc + j}" if path == "seq" else f"j:{T0J}:37:{i} o:{tc + j}:37"
            lines.append(f"render g{j} {model} {eight} {grit} {env} 125 6 8 {secs:.5f} {ev}")
        out = work + "/fam"
        run(binary, lines, out)
        G = np.stack([load(out, f"g{j}")[tc - PRE: tc + POST] for j in range(K + 1)])
        key = f"{path}_{mk}_e{env}_{n}_{off}"
        for shape in SHAPES:
            for d in DUR_MS:
                nn = int(round(d * SR / 1000))
                if nn == 0 and shape == "cosine":
                    continue
                a = weights(window(shape, nn))
                red[f"{key}|{shape}|{d}"] = (a[:, None] * G[: nn + 1]).sum(axis=0).astype(np.float32)
                # one tail slot: the release is dropped when the next note arrives `off` samples later (rolls only)
                if nn > off:
                    w = window(shape, nn); w[off:] = 0.0
                    red[f"{key}|{shape}|{d}|slot"] = (weights(w)[:, None] * G[: nn + 1]).sum(axis=0).astype(np.float32)
        red[f"{key}|uncut"] = G[K][: PRE + K].astype(np.float32)   # (intact up to tc + K)
        meta["families"].append({"key": key, "path": path, "model": mk, "env": env, "old": n, "offset": off})
        print(fi + 1, len(fams), key, flush=True)
        if (fi + 1) % 20 == 0:
            np.savez_compressed(work + "/families.npz", **red)
    np.savez_compressed(work + "/families.npz", **red)
    json.dump(meta, open(work + "/families.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], len(sys.argv) > 3)
