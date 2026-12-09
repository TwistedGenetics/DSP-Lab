"""8CH GRIT in the product (measured, engine renders, read only) against a documented model of OctaMED's 5 to 8
channel playback (computed here; NOT a hardware measurement and NOT taken from any product render).

Product side: for the A500 model, the error that 8CH GRIT adds is the difference between a render with 8CH GRIT on
and the same render with it off; its level is given as a signal-to-error ratio (dB) on each output side, for a
single note at several note volumes, three stereo separations, 4 and 8 tracks, and a mixed pair.

Reference side (model R, stated assumptions from the published descriptions listed in the report): in 5 to 8 channel
mode two tracks share one Paula channel; each 8-bit sample byte is used at half amplitude (7 bits) so that the sum of
two fits 8 bits; the byte sum is what the hardware channel plays; note volume is the hardware channel's volume
register, applied after the 8-bit sum (and shared by the pair); the channel is hard left or right, and any stereo
narrowing happens after the converter. Under model R the signal-to-error ratio of the halving does not depend on
note volume, on stereo separation, or on whether the partner track is silent. A four-channel song is not mixed in
software at all (no halving).

Usage: amiga_grit_study.py <scenario_render binary> <work dir> <out json>
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np
from anticlick_materials import NAMES, RATE, materials


def rd(p):
    b = open(p, "rb").read()
    return np.frombuffer(b[44:], "<f4").reshape(-1, 2).astype(np.float64)


def ratio(sig, err):
    s, e = np.sqrt(np.mean(sig ** 2)), np.sqrt(np.mean(err ** 2))
    return None if s < 1e-9 else round(float(20 * np.log10(s / max(e, 1e-12))), 1)


def model_r(a16, b16=None):
    """Signal-to-error ratio (dB) of model R for one voice, or for the sum of two, re the unhalved 8-bit data."""
    a8 = (a16.astype(np.int32) >> 8)
    ideal = a8 / 2.0
    got = (a8 >> 1).astype(np.float64)
    if b16 is not None:
        n = min(a16.size, b16.size); b8 = (b16[:n].astype(np.int32) >> 8)
        ideal = ideal[:n] + b8 / 2.0; got = got[:n] + (b8 >> 1)
    return ratio(ideal, got - ideal)


def main(binary, work, out_json):
    os.makedirs(work + "/mat", exist_ok=True)
    m = materials(); inst = []
    for i, n in enumerate(NAMES):
        m[n].tofile(f"{work}/mat/{n}.s16"); inst.append(f"inst {i + 1} {work}/mat/{n}.s16 {RATE}")
    res = {"product": {}, "model_R": {}}
    seg = slice(5760 + 2400, 5760 + 48000)
    for sep in (0.0, 0.2, 1.0):
        L = []
        for mat, i in (("BASS", 1), ("BASSH", 2)):
            for g, gn in ((1, "on"), (0, "off")):
                for vol in (64, 32, 16, 8, 4):
                    L.append(f"render v_{mat}_{vol}_{gn} A500 -1 {g} 0 125 6 8 1.2 p:1:0:{i}:{vol}")
                for nt in (4, 8):
                    L.append(f"render nt{nt}_{mat}_{gn} A500 -1 {g} 0 125 6 {nt} 1.2 p:1:0:{i}:-1")
                L.append(f"render pair_{mat}_{gn} A500 -1 {g} 0 125 6 8 1.2 p:1:0:{i}:-1 p:1:4:{3 - i}:-1")
                L.append(f"render pairq_{mat}_{gn} A500 -1 {g} 0 125 6 8 1.2 p:1:0:{i}:8 p:1:4:{3 - i}:-1")
        d = f"{work}/sep{sep}"; os.makedirs(d, exist_ok=True)
        open(d + "/s.txt", "w").write("\n".join(inst + L) + "\n")
        subprocess.run([binary, d + "/s.txt", d, "48000"], check=True, env={**os.environ, "TT_SEP": str(sep)})

        def snr(name):
            a, b = rd(f"{d}/{name}_on.wav"), rd(f"{d}/{name}_off.wav")
            return [ratio(b[seg, ch], a[seg, ch] - b[seg, ch]) for ch in (0, 1)]
        for mat in ("BASS", "BASSH"):
            for vol in (64, 32, 16, 8, 4):
                res["product"][f"sep {sep}|{mat}|one note|volume {vol}"] = snr(f"v_{mat}_{vol}")
            for nt in (4, 8):
                res["product"][f"sep {sep}|{mat}|one note|{nt} tracks"] = snr(f"nt{nt}_{mat}")
            res["product"][f"sep {sep}|{mat}|pair, both at 64 (ratio for the sum)"] = snr(f"pair_{mat}")
            res["product"][f"sep {sep}|{mat}|pair, this note at 8, partner at 64 (ratio for the sum)"] = snr(f"pairq_{mat}")
    for mat in ("BASS", "BASSH"):
        res["model_R"][f"{mat}|one note, any volume, any separation"] = model_r(m[mat])
    res["model_R"]["BASS+BASSH|pair (ratio for the sum)"] = model_r(m["BASS"], m["BASSH"])
    res["model_R"]["four-channel song"] = "no software mixing: no halving error"
    json.dump(res, open(out_json, "w"), indent=1)
    for k, v in res["model_R"].items():
        print(k, v)


if __name__ == "__main__":
    main(*sys.argv[1:])
