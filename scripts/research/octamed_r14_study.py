"""Round 14 (TASK.md section 8): what the OctaMED 5-8 channel player's own source implies, computed from the verified
constants and the experimental model (octamed_r14_model.py). Model and arithmetic only: no hardware, no emulator, and
nothing here is a measurement of a real Amiga.

R1  mixing rates: period 227 / 124 on the PAL and NTSC clocks.
R2  timing: buffer bytes per tempo 1..10 (standard, HQ, SLOWHQ); tick rate and BPM-equivalent (tick Hz * 2.5) on PAL
    and NTSC; compared with the 8-channel tempo table that libxmp and OpenMPT use for these songs
    (179, 164, 152, 141, 131, 123, 116, 110, 104, 99).
R3  pitch of a split track against the same note by DMA: the 16.16 step (two low bits zero) and the fraction dropped
    at every buffer end, in cents, for the 36 periods C-1..B-3, tempo 6, standard and HQ, PAL.
R4  one-shot ends: a buffer that would reach the last byte is silent, so up to one buffer of the sample is not played;
    for the listening instruments at the notes used: the part not played (ms of the sample) and its peak (dBFS).
R5  volume approaches A and B on the E3 song: per tick, the gain each track of Paula channel 0 gets against the
    volume its own track asks for (dB), summarised by line range; ticks on which paired tracks ask for different volumes.
R6  quantisation against volume, approach A against B: a pair (sub + pad, the E2 material) at volumes 64..4, and one
    case with different volumes (64 and 8; A cannot play it: the register gives both the same); signal-to-error ratio
    (dB) of the 8-bit path against the same path without rounding (model output before the A500 stage).
R7  halving: the same pair (break + bass of E1, both full scale) halved and not halved: the share of mixed bytes whose
    8-bit sum wraps.

Usage: octamed_r14_study.py <CC0 dir (*.f32, 48 kHz)> <out json>
"""
from __future__ import annotations
import json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import octamed_r14_model as M  # noqa: E402
import octamed_r14_listening as LS  # noqa: E402

REPLAYER_8CH_TEMPOS = (179, 164, 152, 141, 131, 123, 116, 110, 104, 99)   # libxmp mmd_common.c; OpenMPT Load_med.cpp


def r1():
    return {f"{q}_{c}": round(M.mix_rate(q, c), 2) for q in ("standard", "hq") for c in ("PAL", "NTSC")}


def r2():
    rows = []
    for t in range(1, 11):
        row = {"tempo": t, "bytes_standard": M.buffer_bytes(t), "bytes_hq": M.buffer_bytes(t, "hq"),
               "bytes_slowhq": M.buffer_bytes(t, "hq", True), "replayer_bpm": REPLAYER_8CH_TEMPOS[t - 1]}
        for c in ("PAL", "NTSC"):
            row[f"bpm_standard_{c}"] = round(2.5 / M.tick_seconds(t, "standard", c), 3)
        row["hq_tick_re_standard_pct"] = round(100 * (M.tick_seconds(t, "hq") / M.tick_seconds(t) - 1), 3)
        row["slowhq_tick_re_standard_pct"] = round(100 * (M.tick_seconds(t, "hq", "PAL", True) / M.tick_seconds(t) - 1), 3)
        rows.append(row)
    match = {c: sum(int(round(r[f"bpm_standard_{c}"])) == r["replayer_bpm"] for r in rows) for c in ("PAL", "NTSC")}
    return {"rows": rows, "replayer_table_matches_of_10": match,
            "pal_tick_re_ntsc_pct": round(100 * (M.CLOCK["NTSC"] / M.CLOCK["PAL"] - 1), 3)}


def r3(tempo=6):
    out = {}
    for q in ("standard", "hq"):
        nb = M.buffer_bytes(tempo, q)
        c = []
        for p in M.PT_PERIODS:
            ideal = nb * M.MIX_PERIOD[q] / p                 # source bytes a DMA channel would play in the same time
            c.append(1200 * np.log2(M.advance(p, q, nb) / ideal))
        c = np.array(c)
        out[q] = {"cents_min": round(float(c.min()), 2), "cents_max": round(float(c.max()), 2),
                  "cents_mean": round(float(c.mean()), 2),
                  "C-3_cents": round(float(c[24]), 2), "B-3_cents": round(float(c[35]), 2), "C-1_cents": round(float(c[0]), 2)}
    return out


def r4(mats, tempo=6):
    out = []
    S = LS.songs()
    used = sorted({(i, s) for name in ("E1_break_bass", "E2_sustained") for (_, _, i, s, _) in S[name]["events"] if i})
    for q in ("standard", "hq"):
        nb = M.buffer_bytes(tempo, q)
        for (ins, s) in used:
            data = M.halve(M.to_s8(mats[ins]))
            p = M.period_of(s)
            pos, played = 0, 0
            while pos is not None:
                _, new = M.fill_split(data, pos, p, q, nb)
                if new is not None:
                    played = new
                pos = new
            rest = data[played:]
            out.append({"quality": q, "instrument": ins, "semitones": s, "sample_ms": round(1000 * len(data) * p / M.CLOCK["PAL"], 1),
                        "not_played_ms": round(1000 * len(rest) * p / M.CLOCK["PAL"], 2),
                        "not_played_peak_dbfs": round(float(20 * np.log10(max(np.max(np.abs(rest)), 0.5) / 64.0)), 1) if len(rest) else None,
                        "first_byte_not_played_dbfs": round(float(20 * np.log10(max(abs(int(rest[0])), 0.5) / 64.0)), 1) if len(rest) else None})
    return out


def r5(mats):
    song = dict(LS.songs()["E3_volume_A_vs_B"], instruments=mats)
    tr = {}
    M.render_song(song, volume="A", trace=tr, output="none")
    regA = np.array(tr["vol_A"][0], dtype=float)
    asked = {t: np.array(tr["track_vol"][t], dtype=float) for t in (0, 4)}
    spd = song["speed"]

    def db(a, b):
        return None if b == 0 else (-200.0 if a == 0 else round(float(20 * np.log10(a / b)), 2))
    ranges = [(0, 23), (24, 31), (32, 39), (40, 47)]
    rows = []
    for (a, b) in ranges:
        k0, k1 = a * spd, (b + 1) * spd
        for t in (0, 4):
            g = [db(regA[k], asked[t][k]) for k in range(k0, k1)]
            g = [x for x in g if x is not None]
            rows.append({"lines": f"{a}-{b}", "track": t + 1, "asked_min": int(asked[t][k0:k1].min()), "asked_max": int(asked[t][k0:k1].max()),
                         "A_register_min": int(regA[k0:k1].min()), "A_register_max": int(regA[k0:k1].max()),
                         "A_gain_re_asked_db_min": min(g) if g else None, "A_gain_re_asked_db_max": max(g) if g else None})
    conflicts = int(np.sum(asked[0] != asked[4]))
    return {"rows": rows, "ticks": int(regA.size), "ticks_pair_asks_differ": conflicts,
            "B": "each track gets exactly the volume it asks for (gain re asked 0 dB) by construction"}


def r6(mats):
    def ser(vol_sub, vol_pad, approach):
        song = dict(tracks=8, tempo=6, speed=6, lines=16, seconds=2.0, instruments={8: mats[8], 10: mats[10]},
                    events=[(0, 1, 8, 0, vol_sub), (0, 5, 10, 0, vol_pad)])
        Lq, Rq = M.render_song(song, volume=approach, output="none", sep=1.0)
        Lf, Rf = M.render_song(song, volume=approach, output="none", sep=1.0, quantise=False)
        return round(float(10 * np.log10(np.sum(Rf ** 2) / np.sum((Rq - Rf) ** 2))), 2)
    rows = []
    for v in (64, 32, 16, 8, 4):
        rows.append({"sub": v, "pad": v, "A_ser_db": ser(v, v, "A"), "B_ser_db": ser(v, v, "B")})
    rows.append({"sub": 64, "pad": 8, "A_ser_db": "not playable (one register: the later track's 8 wins, both at 8)",
                 "B_ser_db": ser(64, 8, "B")})
    return rows


def r7(mats):
    out = {}
    for halved in (True, False):
        a = M.to_s8(mats[1]).astype(np.int32); b = M.to_s8(mats[2]).astype(np.int32)
        if halved:
            a, b = M.halve(a), M.halve(b)
        nb = M.buffer_bytes(6)
        pa = pb = 0
        tot = wraps = 0
        while pa is not None and pb is not None:
            xa, pa = M.fill_split(a, pa, M.period_of(0), "standard", nb)
            xb, pb = M.fill_split(b, pb, M.period_of(0), "standard", nb)
            s = xa + xb
            tot += nb; wraps += int(np.sum((s > 127) | (s < -128)))
        out["halved" if halved else "not_halved"] = {"mixed_bytes": tot, "wrapped": wraps, "share_pct": round(100 * wraps / tot, 3)}
    return out


def main(cc0, out_json):
    mats = LS.materials(cc0)
    res = {"R1_mix_rates_hz": r1(), "R2_timing": r2(), "R3_pitch_cents": r3(), "R4_oneshot_ends": r4(mats),
           "R5_volume_A_vs_B": r5(mats), "R6_ser_A_vs_B": r6(mats), "R7_halving_wrap": r7(mats)}
    json.dump(res, open(out_json, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
