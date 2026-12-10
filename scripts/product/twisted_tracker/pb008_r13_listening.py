"""PB-008 round 13: a small listening set on REAL material (TASK.md section 5), through the product's engine with its
own test-only release tail (read-only checkout; scenario_render built with TAIL_STUDY=ON). It adds to round 12's 61
files; it does not replace them.

Material: CC0 samples bundled with Sonic Pi (freesound uploads, CC0 1.0 per Sonic Pi's LICENSE.md): loop_breakbeat,
bass_dnb_f, bd_fat, drum_snare_hard. CC0, so the renders may be shared; the source files are not committed.

  F_real_break_chops  a two-bar 170 BPM jungle chop of loop_breakbeat on ONE track: each line starts a slice with 9xx
                      (offset xx * 256 frames, the slice points found by pb008_r13_release.onsets), so each new line
                      cuts the chop before it, mid-sound or at a hit. Kick and snare on their own tracks for context.
  G_real_bass         bass_dnb_f retriggered every second line on one track (four notes), kick and snare on their own
                      tracks: the bass is cut by its own retrigger.
Each set as four files: hard cut (today), raised cosine 0.5, 2 and 3 ms. CLEAN 16-bit, 48 kHz, unity gain, no
normalisation, no limiting; 16-bit mono WAV; every file starts and ends in silence (checked).

Usage: pb008_r13_listening.py <scenario_render> <real sample dir> <work dir> <out dir>
"""
from __future__ import annotations
import os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pb008_r13_release as REL  # noqa: E402
from pb008_listening import silent_ends, wav16  # noqa: E402

SR = 48000
CANDS = [(None, "1_hard_cut_today"), ("0.5,1", "2_cosine_0.5ms"), ("2,1", "3_cosine_2ms"), ("3,1", "4_cosine_3ms")]
PAD = int(0.3 * SR)


def main(binary, real_dir, work, out):
    os.makedirs(work, exist_ok=True); os.makedirs(out, exist_ok=True)
    real, _ = REL.load_real(real_dir)
    names = ["loop_breakbeat", "bass_dnb_f", "bd_fat", "drum_snare_hard"]
    inst = []
    for k, n in enumerate(names):
        np.clip(np.round(real[n] * 32767), -32768, 32767).astype("<i2").tofile(f"{work}/{n}.s16")
        inst.append(f"inst {k + 1} {work}/{n}.s16 {SR}")
    on = [o for o in REL.onsets(real["loop_breakbeat"]) if o // 256 <= 255][:8]
    offs = [o // 256 for o in on]
    order = [0, 1, 2, 3, 0, 1, 4, 5, 2, 3, 6, 7, 4, 5, 6, 7] * 2
    # (9xx with xx = 0 repeats the previous offset, so a slice at the start of the loop is a plain note)
    pick = lambda ln: offs[order[ln] % len(offs)]
    chops = " ".join((f"q:{ln}:0:1:9:{pick(ln):x}:37" if pick(ln) else f"p:{ln}:0:1:-1") for ln in range(32))
    drums = " ".join([f"p:{ln}:1:3:-1" for ln in range(0, 32, 8)] + [f"p:{ln}:2:4:-1" for ln in range(4, 32, 8)])
    bass = " ".join(f"p:{ln}:0:2:-1:{n}" for ln, n in zip(range(0, 8, 2), (37, 37, 40, 35)))
    bdrums = " ".join([f"p:{ln}:1:3:-1" for ln in (0, 4)] + [f"p:{ln}:2:4:-1" for ln in (2, 6)])
    sets = {"F_real_break_chops": f"render S CLEAN 0 -1 0 170 6 4 5.0 {chops} {drums}",
            "G_real_bass": f"render S CLEAN 0 -1 0 170 6 4 2.4 {bass} {bdrums}"}
    lines = []
    for sname, r in sets.items():
        for tail, cname in CANDS:
            d = f"{work}/{sname}_{cname}"
            os.makedirs(d, exist_ok=True)
            open(d + "/s.txt", "w").write("\n".join(inst + [r]) + "\n")
            env = {**os.environ, "TT_RAW": "1", "TT_LINES": "64"}
            for k in ("TT_TAIL", "TT_ZOH", "TT_SEP", "TT_BLOCK"):
                env.pop(k, None)
            if tail:
                env["TT_TAIL"] = tail
            subprocess.run([binary, d + "/s.txt", d, str(SR)], check=True, env=env)
            x = np.fromfile(f"{d}/S.f32", dtype="<f4").astype(np.float64)
            y = np.concatenate([np.zeros(PAD), x, np.zeros(PAD)])
            assert silent_ends(y), f"{sname} {cname}: does not start and end in silence"
            os.makedirs(f"{out}/{sname}", exist_ok=True)
            wav16(f"{out}/{sname}/{sname}_{cname}.wav", y)
            lines.append(f"{sname}/{sname}_{cname}.wav\t{y.size / SR:.2f} s\tpeak {np.max(np.abs(y)):.3f}")
    open(f"{out}/files.tsv", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("slice offsets (x 256 frames):", offs)


if __name__ == "__main__":
    main(*sys.argv[1:5])
