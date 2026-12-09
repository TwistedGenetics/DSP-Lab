"""PB-008 round 12: listening files from the renders of pb008_render.py and the browser replica of pb008_study.py.

Rules (OWNER-030): identical material, timing and gain in every file; unity gain (no normalisation, no limiting);
16-bit PCM mono WAV, 48 kHz; every file starts and ends in silence (checked); separate files per candidate; a blind
A/B set with its key in a separate folder.

Usage: pb008_listening.py <work dir> <out dir>
"""
from __future__ import annotations
import json, os, struct, sys
import numpy as np

SR = 48000
CANDS = [("hard_cut", "1_hard_cut_today"), ("cosine_0p5ms", "2_cosine_0.5ms"), ("cosine_1ms", "3_cosine_1ms"),
         ("cosine_2ms", "4_cosine_2ms"), ("cosine_3ms", "5_cosine_3ms"), ("cosine_5ms", "6_cosine_5ms")]
SETS = [("A_termination", "A_termination"), ("B_bass_retrigger", "B_bass_retrigger"), ("C_drums", "C_drums"),
        ("D_jungle_170", "D_jungle_170bpm"), ("E1_keyboard_audition", "E1_keyboard_audition")]


def wav16(path, x):
    if np.max(np.abs(x)) >= 1.0:
        raise ValueError(f"{path}: would clip (peak {np.max(np.abs(x)):.3f}); unity gain must not clip")
    d = np.round(x * 32767).astype("<i2").tobytes()
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(d)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, SR, SR * 2, 2, 16) + b"data" + struct.pack("<I", len(d)) + d)


def silent_ends(x, n=480):
    return float(np.max(np.abs(x[:n]))) < 1e-4 and float(np.max(np.abs(x[-n:]))) < 1e-4


def main(work, out):
    R = np.load(work + "/renders.npz"); B = np.load(work + "/browser.npz")
    study = json.load(open(work + "/study.json")); meta = json.load(open(work + "/renders.json"))
    os.makedirs(out, exist_ok=True); made = {}

    def put(rel, x, what):
        os.makedirs(os.path.dirname(f"{out}/{rel}") or out, exist_ok=True)
        x = np.asarray(x, dtype=np.float64)
        assert silent_ends(x), f"{rel} does not start and end in silence"
        wav16(f"{out}/{rel}", x)
        made[rel] = {"what": what, "seconds": round(x.size / SR, 2), "peak": round(float(np.max(np.abs(x))), 3)}

    # 1. the main sets: the product's own test-only tail (CLEAN, 16-bit, envelope off)
    for key, label in SETS:
        for c, cl in CANDS:
            put(f"{label}/{label}_{cl}.wav", R[f"CLEAN16|{c}|{key}"], f"engine render, CLEAN 16-bit, envelope off, product release tail: {cl}")
    # 2. browser: replica of the product's browser player, release reconstructed by DSP-Lab (no product implementation)
    for c, cl in CANDS:
        put(f"E2_browser_audition_REPLICA/E2_browser_audition_REPLICA_{cl}.wav", B[c],
            f"NOT an engine render: browser player replicated from source reading; release reconstructed: {cl}")
    # 3. extras: envelope ON, and the A500 model (heritage: optional protection, off by default)
    for key, label in (("B_bass_retrigger", "B_bass_retrigger"), ("C_drums", "C_drums")):
        for c, cl in CANDS[:1] + CANDS[2:4]:
            put(f"extra_envelope_ON/{label}_envelopeON_{cl}.wav", R[f"CLEAN16|{c}|{key}_envON"], f"CLEAN 16-bit, instrument envelope ON: {cl}")
    for key, label in (("B_bass_retrigger", "B_bass_retrigger"), ("D_jungle_170", "D_jungle_170bpm")):
        for c, cl in (CANDS[0], CANDS[2], CANDS[3], CANDS[5]):
            put(f"extra_A500/A500_{label}_{cl}.wav", R[f"A500|{c}|{key}"], f"A500 model, product defaults (8-bit, 8CH GRIT): {cl}")
    # 4. natural end with a guard (DSP-Lab reconstruction: the last 2 ms before the sample's own end faded)
    x = R["CLEAN16|hard_cut|A_termination"].astype(np.float64).copy()
    ne = next(r for r in study["natural_end"] if r["material"] == "SUBNZ")
    k = next(int(k2.split("|")[2]) for k2, v in meta["solo"].items() if k2.startswith("solo|A_termination|") and v[2] == "SUBNZ")
    solo = R[f"solo|A_termination|{k}"].astype(np.float64)
    on = int(round(ne["onset_s"] * SR)); end = on + int(round(ne["expected_samples"])); n = int(0.002 * SR)
    g = solo.copy(); g[end:] = 0.0; g[end - n: end] *= 0.5 + 0.5 * np.cos(np.pi * (np.arange(n) + 1) / n)
    put("extra_natural_end/A_termination_end_guard_2ms_RECONSTRUCTION.wav", x - solo + g,
        "A_termination, hard cut, with the sub that ends away from zero given a 2 ms fade before its own end (DSP-Lab reconstruction)")
    # 5. blind A/B: each tested candidate against 5 ms; excerpts 0 to 6.2 s with the same 50 ms fade-out at the end
    rng = np.random.default_rng(20261209)
    fade = np.ones(int(6.2 * SR)); m = int(0.05 * SR); fade[-m:] = 0.5 + 0.5 * np.cos(np.pi * (np.arange(m) + 1) / m)
    pairs = [(key, label, c) for key, label in (("B_bass_retrigger", "B_bass_retrigger"), ("D_jungle_170", "D_jungle_170bpm"))
             for c in ("hard_cut", "cosine_0p5ms", "cosine_1ms", "cosine_2ms", "cosine_3ms")]
    order = rng.permutation(len(pairs)); key_rows = []
    for i, j in enumerate(order):
        key, label, c = pairs[j]
        a = R[f"CLEAN16|{c}|{key}"][: fade.size] * fade; b = R[f"CLEAN16|cosine_5ms|{key}"][: fade.size] * fade
        swap = bool(rng.integers(2))
        first, second = (b, a) if swap else (a, b)
        put(f"blind_AB/blind_{i + 1:02d}.wav", np.concatenate((first, np.zeros(int(1.5 * SR)), second, np.zeros(int(0.3 * SR)))),
            "blind pair: A (0 to 6.2 s), silence, B (7.7 to 13.9 s), 0.3 s silence")
        key_rows.append({"file": f"blind_{i + 1:02d}.wav", "material": label, "A": "cosine_5ms" if swap else c, "B": c if swap else "cosine_5ms"})
    os.makedirs(f"{out}/blind_AB_answer_key", exist_ok=True)
    with open(f"{out}/blind_AB_answer_key/BLIND_AB_ANSWER_KEY.md", "w") as f:
        f.write("# Blind A/B answer key (do not open until you have listened)\n\nOrder and A/B sides drawn with seed 20261209.\n\n| File | Material | A | B |\n|---|---|---|---|\n")
        for r in key_rows:
            f.write(f"| {r['file']} | {r['material']} | {r['A']} | {r['B']} |\n")
    json.dump({"files": made, "blind_key": key_rows}, open(f"{out}/manifest.json", "w"), indent=1)
    print(len(made), "files; largest peak", max(v["peak"] for v in made.values()))


if __name__ == "__main__":
    main(*sys.argv[1:])
