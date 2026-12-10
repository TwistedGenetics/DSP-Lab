"""PB-008 round 14 (TASK.md section 3): the end-of-sample guard INSIDE the engine (end_guard_candidate.diff).

Round 13 reproduced a guard with faded copies of the sample, exact only at a constant pitch in 16-bit models. Here the
guard runs in the product's Player itself (a DSP-Lab diff on a scratch copy of b3.1/checkpoint-5 ea44c8c; the product
repository is not changed): a voice gain over the last G ms of OUTPUT time, read each output sample at the voice's
current speed, applied after the 8/12-bit data conversion, decided once when the window opens (value or slope of the
end frame, either channel, round 13's `edge` thresholds -60 dBFS / -40 dBFS a sample), never on a looping voice.

Each case is one note alone, 48 kHz, instruments at 48 kHz (C-3 = one frame an output sample), unity volume, envelope
off, rendered by the guard build with the guard off and on. The guard build with the guard off is compared with the
unmodified product build (bit identity). Measures (round 13's, pb008_r13_termination.measure):
  click_excess_re_note_db  energy above the band edge round the end, beyond the sound carrying on, re the note
  end_step_re_peak_db      largest output step round the end re the note's peak
  changed_energy_db        energy of (guard on - guard off) re the note: how much of the sound the guard alters
  after_end_re_note_db     energy after the last played frame re the note (band-limited step settling)
  guards                   voices the guard faded (Player::guardsApplied)

Usage: pb008_r14_guard.py <guard scenario_render> <base scenario_render> <CC0 dir> <work dir> <out json>
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pb008_r13_termination as r13t  # noqa: E402

SR = 48000
MODES = {"CLEAN_blep": ("CLEAN", 0, None), "CLEAN_linear": ("CLEAN", 0, "0"), "S950_stepped12": ("S950", -1, None),
         "S1000_linear": ("S1000", -1, None), "A500_blep8": ("A500", 1, None)}
NOTES = (13, 25, 37, 49, 61)
MOVES = {  # moving pitch during the end: (cmd, param) on the note
    "porta_up_fast": ("1", 0x20), "porta_down_fast": ("2", 0x20), "vibrato_slow": ("4", 0x46),
    "vibrato_deep_fast": ("4", 0xFF), "arpeggio_0_7_12": ("0", 0x7C), "porta_down_slow": ("2", 0x04)}
GUARDS = ("off", "1,0,1", "2,0,1", "2,0,0")       # TT_GUARD: ms, region ends, short rule (1: skip < 4 G; 0: quarter cap)


def read(path):
    return np.fromfile(path, dtype="<f4").astype(np.float64)


def read_wav(path):
    raw = np.fromfile(path, dtype="<f4", offset=44).astype(np.float64)
    return raw[0::2], raw[1::2]


def write_s16(path, x):
    r13t.s16(x).tofile(path)


def render(binary, insts, renders, d, guard, zoh=None, stereo=False):
    os.makedirs(d, exist_ok=True)
    open(d + "/s.txt", "w").write("\n".join(insts + renders) + "\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("TT_")}
    env["TT_LINES"] = "64"
    if not stereo:
        env["TT_RAW"] = "1"
    else:
        env["TT_SEP"] = "1"   # (full separation: each output side carries its own channel)
    if guard != "off":
        env["TT_GUARD"] = guard
    if zoh is not None:
        env["TT_ZOH"] = zoh
    subprocess.run([binary, d + "/s.txt", d, str(SR)], check=True, env=env, capture_output=True)


def last_played(x):
    nz = np.flatnonzero(np.abs(x) > 1e-4 * max(np.max(np.abs(x)), 1e-12))
    return int(nz[-1]) if nz.size else 0


def guards_of(d, name):
    p = os.path.join(d, name + ".guards")
    return int(open(p).read()) if os.path.exists(p) else None


def end_of(x0, xc):
    """The last output sample before the note and the sound carrying on part (exact in every model: the two renders
    are identical until the sample ends). Falls back to the last non-negligible sample when there is no continuation."""
    if xc is not None and xc is not x0:
        n = min(x0.size, xc.size)
        d = np.flatnonzero(np.abs(x0[:n] - xc[:n]) > 1e-7)
        if d.size:
            return int(max(d[0] - 1, 0))
    return last_played(x0)


def metrics(x, x0, xc, fmin=2000.0):
    """x: guard on; x0: guard off; xc: the sound carrying on (guard off). te from x0 against xc."""
    te = end_of(x0, xc)
    lvl = r13t.note_level(x0)
    r = {"click_excess_re_note_db": r13t.db(max(r13t.hf(x, te, fmin) - r13t.hf(xc, te, fmin), 1e-30), lvl),
         "end_step_re_peak_db": float(20 * np.log10(max(np.max(np.abs(np.diff(x[max(te - 64, 0): te + 64]))), 1e-12) / max(np.max(np.abs(x0)), 1e-12))),
         "changed_energy_db": r13t.db(float(np.sum((x - x0) ** 2)), float(np.sum(x0 ** 2))) if np.any(x != x0) else None}
    r["end_sample"] = te
    t1 = te + 1
    r["after_end_re_note_db"] = r13t.db(float(np.sum(x[t1: t1 + 2400] ** 2)), lvl) if np.any(x[t1: t1 + 2400]) else None
    return r


def constant_and_moving(gbin, bbin, m, work):
    """Constant pitch C-1..C-5 and moving pitch, every model, sub / 1 kHz / break END / reverse / looped / decayed."""
    files, insts = {}, []
    names = ["sub_end_pos_crest", "tone1k_end_zero_steep", "sub_end_zero", "sub_start_crest",
             "real_bd_808", "real_drum_snare_hard", "real_drum_cymbal_open", "real_bass_dnb_f", "real_loop_breakbeat"]
    k = 0
    for nm in names:
        data, cont = m[nm]
        for tag, x in (("d", data), ("c", cont if cont is not None else data)):
            k += 1
            p = os.path.join(work, f"{nm}_{tag}.s16"); write_s16(p, x)
            files[(nm, tag)] = k
            opts = ""
            if nm == "real_loop_breakbeat":
                opts = f" start={int(0.25 * SR)} end={int(0.62 * SR) if tag == 'd' else int(0.62 * SR) + 4800}"
            insts.append(f"inst {k} {p} {SR}{opts}")
    # a looped sub: loop over 4 periods at its end
    n = m["sub_end_zero"][0].size
    k += 1; lp = os.path.join(work, "sub_looped.s16"); write_s16(lp, m["sub_end_zero"][0])
    insts.append(f"inst {k} {lp} {SR} loop={n - 1 - 873 * 4}:{873 * 4}"); files[("sub_looped", "d")] = files[("sub_looped", "c")] = k
    renders, meta = [], []
    for nm in names + ["sub_looped"]:
        rev = nm == "sub_start_crest"
        variants = [(f"n{nt}", None, nt) for nt in NOTES]
        if nm in ("sub_end_pos_crest", "tone1k_end_zero_steep"):
            variants += [(mv, MOVES[mv], 37) for mv in MOVES]
        for vname, mv, nt in variants:
            for tag in ("d", "c"):
                ins = files[(nm, tag)]
                secs = 3.0 if nt <= 25 else (2.5 if mv is not None else 1.0)
                if rev:
                    ev = f"q:0:0:{ins}:U:01:{nt}"
                elif mv is not None:
                    ev = f"q:0:0:{ins}:{mv[0]}:{mv[1]:x}:{nt}"
                else:
                    ev = f"p:0:0:{ins}:-1:{nt}"
                nmr = f"{nm}__{vname}__{tag}"
                renders.append((nmr, secs, ev)); meta.append((nm, vname, tag, nmr))
    out = {}
    for mode, (model, eight, zoh) in MODES.items():
        rl = [f"render {n} {model} {eight} -1 0 125 6 1 {s} {e}" for n, s, e in renders]
        for g in GUARDS:
            render(gbin, insts, rl, os.path.join(work, mode, g.replace(",", "_")), g, zoh)
        render(bbin, insts, rl, os.path.join(work, mode, "base"), "off", zoh)
        for nm, vname, tag, nmr in meta:
            if tag != "d":
                continue
            dd = lambda g: os.path.join(work, mode, g.replace(",", "_"))
            x0 = read(os.path.join(dd("off"), nmr + ".f32"))
            xb = read(os.path.join(dd("base"), nmr + ".f32"))
            xc = read(os.path.join(dd("off"), nmr.replace("__d", "__c") + ".f32"))
            row = {"bit_identical_off_vs_product": bool(np.array_equal(x0, xb)), "off": metrics(x0, x0, xc)}
            for g in GUARDS[1:]:
                x = read(os.path.join(dd(g), nmr + ".f32"))
                row[g] = metrics(x, x0, xc); row[g]["guards"] = guards_of(dd(g), nmr)
            out[f"{mode}/{nm}/{vname}"] = row
    return out


def short_samples(gbin, work):
    """Very short one-shots: a 1 kHz tone ending at a crest, and a decaying noise tick ending above zero."""
    rng = np.random.default_rng(14)
    insts, renders, k = [], [], 0
    lengths = (0.5, 1, 2, 3, 5, 8, 12, 20)
    names = []
    for kind in ("tone_crest", "noise_tick"):
        for ms in lengths:
            n = int(round(48 * ms))
            if kind == "tone_crest":
                x = 0.5 * np.cos(2 * np.pi * 1000 * (np.arange(n) - (n - 1)) / SR)
            else:
                x = 0.5 * rng.uniform(-1, 1, n) * np.exp(-np.arange(n) / max(n / 2.0, 1.0))
            k += 1; p = os.path.join(work, f"short_{kind}_{ms}.s16"); write_s16(p, x)
            insts.append(f"inst {k} {p} {SR}")
            nm = f"short_{kind}_{ms}ms"; names.append(nm)
            renders.append(f"render {nm} CLEAN 0 -1 0 125 6 1 0.2 p:0:0:{k}:-1:37")
    res = {}
    for g in GUARDS:
        render(gbin, insts, renders, os.path.join(work, "short", g.replace(",", "_")), g)
    for nm in names:
        x0 = read(os.path.join(work, "short", "off", nm + ".f32"))
        row = {"off": {"end_step_re_peak_db": metrics(x0, x0, x0)["end_step_re_peak_db"]}}
        for g in GUARDS[1:]:
            d = os.path.join(work, "short", g.replace(",", "_"))
            x = read(os.path.join(d, nm + ".f32"))
            mm = metrics(x, x0, x0)
            row[g] = {"end_step_re_peak_db": mm["end_step_re_peak_db"], "changed_energy_db": mm["changed_energy_db"],
                      "energy_change_db": r13t.db(float(np.sum(x ** 2)), float(np.sum(x0 ** 2))), "guards": guards_of(d, nm)}
        res[nm] = row
    return res


def stereo(gbin, m, work):
    """Stereo sample, channels ending differently: left at a crest, right at zero (and swapped)."""
    a, b = m["sub_end_pos_crest"][0], m["sub_end_zero"][0]
    pa, pb = os.path.join(work, "st_a.s16"), os.path.join(work, "st_b.s16")
    write_s16(pa, a); write_s16(pb, b)
    insts = [f"inst 1 {pa} {SR} right={pb}", f"inst 2 {pb} {SR} right={pa}"]
    renders = ["render st_left_crest CLEAN 0 -1 0 125 6 1 1.0 p:0:0:1:-1:37",
               "render st_right_crest CLEAN 0 -1 0 125 6 1 1.0 p:0:0:2:-1:37"]
    res = {}
    for g in ("off", "2,0,1"):
        render(gbin, insts, renders, os.path.join(work, "stereo", g.replace(",", "_")), g, stereo=True)
    for nm in ("st_left_crest", "st_right_crest"):
        L0, R0 = read_wav(os.path.join(work, "stereo", "off", nm + ".wav"))
        L1, R1 = read_wav(os.path.join(work, "stereo", "2_0_1", nm + ".wav"))
        te = last_played(L0 + R0)
        res[nm] = {ch: {"end_step_re_peak_db_off": float(20 * np.log10(max(np.max(np.abs(np.diff(y0[te - 64: te + 64]))), 1e-12) / np.max(np.abs(y0)))),
                        "end_step_re_peak_db_on": float(20 * np.log10(max(np.max(np.abs(np.diff(y1[te - 64: te + 64]))), 1e-12) / np.max(np.abs(y0)))),
                        "changed_energy_db": r13t.db(float(np.sum((y1 - y0) ** 2)), float(np.sum(y0 ** 2)))}
                   for ch, y0, y1 in (("L", L0, L1), ("R", R0, R1))}
    return res


def regions(gbin, bbin, cc0, work, slicer):
    """A slice note (region mode) ending inside the break: region ends off (default) must equal the product; on fades."""
    import pb008_r14_flam as fl
    x = np.fromfile(os.path.join(cc0, "loop_breakbeat.f32"), dtype="<f4").astype(np.float64)
    x = 0.5 * x / np.max(np.abs(x))
    pts = [p for p in fl.product_slices(x, slicer)]
    p = os.path.join(work, "brk.s16"); write_s16(p, x)
    sl = ",".join(str(v) for v in pts)
    insts = [f"inst 1 {p} {SR} slices={sl} keys=1"]
    renders = [f"render slice{i} CLEAN 0 -1 0 125 6 1 0.6 p:0:0:1:-1:{37 + i}" for i in range(1, 9)]
    res = {}
    for g in ("off", "2,0,1", "2,1,1"):
        render(gbin, insts, renders, os.path.join(work, "region", g.replace(",", "_")), g)
    render(bbin, insts, renders, os.path.join(work, "region", "base"), "off")
    for i in range(1, 9):
        nm = f"slice{i}"
        y = {g: read(os.path.join(work, "region", g.replace(",", "_"), nm + ".f32")) for g in ("off", "2,0,1", "2,1,1", "base")}
        res[nm] = {"off_equals_product": bool(np.array_equal(y["off"], y["base"])),
                   "regions_off_equals_product": bool(np.array_equal(y["2,0,1"], y["base"])),
                   "regions_on_changed_energy_db": r13t.db(float(np.sum((y["2,1,1"] - y["off"]) ** 2)), float(np.sum(y["off"] ** 2))) if np.any(y["2,1,1"] != y["off"]) else None,
                   "regions_on_end_step_re_peak_db": float(20 * np.log10(max(np.max(np.abs(np.diff(y["2,1,1"][last_played(y["off"]) - 64: last_played(y["off"]) + 64]))), 1e-12) / np.max(np.abs(y["off"])))),
                   "off_end_step_re_peak_db": float(20 * np.log10(max(np.max(np.abs(np.diff(y["off"][last_played(y["off"]) - 64: last_played(y["off"]) + 64]))), 1e-12) / np.max(np.abs(y["off"])))),
                   "guards_regions_on": guards_of(os.path.join(work, "region", "2_1_1"), nm)}
    return res


def main(argv):
    gbin, bbin, cc0, work, out_json = argv[1:6]
    slicer = argv[6] if len(argv) > 6 else None
    os.makedirs(work, exist_ok=True)
    m = r13t.materials(cc0)
    res = {"constant_and_moving": constant_and_moving(gbin, bbin, m, work),
           "short": short_samples(gbin, work), "stereo": stereo(gbin, m, work)}
    if slicer:
        res["regions"] = regions(gbin, bbin, cc0, work, slicer)
    res["provenance"] = {"script": "pb008_r14_guard.py", "diff": "end_guard_candidate.diff",
                         "product": "b3.1/checkpoint-5 ea44c8c (scratch copy, read only)", "guards": list(GUARDS)}
    with open(out_json, "w") as f:
        json.dump(res, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
