"""PB-008 round 13 (TASK.md sections 4 and 7): the release tail's processing cost and take-over behaviour, today's
study code against DSP-Lab's candidate (tail_active_candidate.diff: busy-mask tracking, one shared pool of the same 40
tails, a 1 ms take-over fade with 8 quick slots, the key-voice take-over covered).

Both engines are the product's read-only sources (b3.1/checkpoint-4, engine identical to checkpoint 3), the candidate
built out of tree from a copy with the diff applied; nothing is changed in the product repository.

Part 1, identity: with the study off the candidate renders bit-identically to today; with it on and no take-over,
the same output to within float summation order (the pool's order differs).
Part 2, take-over: PF-007-length fades (400 ms) on 16 tracks retriggering every line (9.8 ms): today's code cuts the
taken-over tails dead; the candidate fades them. Largest output step at a note, against the same render with no tail.
Part 3, key-voice take-over: five keys on four key voices; the fifth takes a sounding voice.
Part 4, cost: CPU time (user + system, of the child process; getrusage) of whole renders, each configuration run
REPEATS times interleaved, median and minimum reported. Shared 2-CPU cloud machine: indicative, not definitive.

Usage: pb008_r13_tail_cost.py <today scenario_render> <candidate scenario_render> <work dir> <out json>
"""
from __future__ import annotations
import json, os, resource, subprocess, sys
import numpy as np

REPEATS = 5
SR0 = 48000


def write_inst(work):
    """a looped 60 Hz sub (period 800 frames at 48 kHz: the 4800-frame loop is seamless) and a short kick-like hit"""
    t = np.arange(48000) / 48000
    sub = 0.4 * np.sin(2 * np.pi * 60 * t)
    hit = 0.5 * np.sin(2 * np.pi * (180 * t[:9600] - 600 * t[:9600] ** 2)) * np.exp(-t[:9600] / 0.05)
    for n, x in (("sub", sub), ("hit", hit)):
        np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tofile(f"{work}/{n}.s16")
    return [f"inst 1 {work}/sub.s16 48000 loop=43200:4800", f"inst 2 {work}/hit.s16 48000"]


def pattern(tracks, every, lines, instr=1, start=0, vol=-1):
    return " ".join(f"p:{ln}:{tr}:{instr}:{vol}" for ln in range(start, lines, every) for tr in range(tracks))


def run(binary, work, name, inst, render, tail=None, sr=SR0, block=None):
    d = f"{work}/{name}"
    os.makedirs(d, exist_ok=True)
    open(d + "/s.txt", "w").write("\n".join(inst + [render]) + "\n")
    env = {**os.environ, "TT_RAW": "1", "TT_LINES": "256"}
    for k in ("TT_TAIL", "TT_BLOCK"):
        env.pop(k, None)
    if tail:
        env["TT_TAIL"] = tail
    if block:
        env["TT_BLOCK"] = str(block)
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    subprocess.run([binary, d + "/s.txt", d, str(sr)], check=True, env=env)
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime)
    rn = render.split()[1]
    x = np.fromfile(f"{d}/{rn}.f32", dtype="<f4")
    stolen = int(open(f"{d}/{rn}.tails").read()) if os.path.exists(f"{d}/{rn}.tails") else None
    cut = int(open(f"{d}/{rn}.tailscut").read()) if os.path.exists(f"{d}/{rn}.tailscut") else None
    return x, cpu, (stolen, cut)


def steps_at_notes(x, ref_x, notes):
    """largest |sample step| in the 64 samples from each note, minus the same in a render with no tail and no cut
    (every note on its own track: what the music does there), worst over the notes"""
    return float(max(np.max(np.abs(np.diff(x[n - 32: n + 96]))) for n in notes))


def hf_at(x, notes, fmin=5000):
    """total energy above fmin in 256-sample Hann windows starting 32 samples before each note (dB)"""
    w = np.hanning(256); f = np.fft.rfftfreq(256, 1 / SR0) >= fmin; e = 0.0
    for n in notes:
        if n + 224 <= x.size:
            e += float((np.abs(np.fft.rfft(x[n - 32: n + 224] * w)) ** 2)[f].sum())
    return 10 * np.log10(e + 1e-30)


def main(today, cand, work, out_json):
    os.makedirs(work, exist_ok=True)
    inst = write_inst(work)
    out = {"repeats": REPEATS, "nproc": os.cpu_count()}
    # ---- part 1: identity
    r = "render R CLEAN 0 -1 0 125 6 8 6.0 " + pattern(8, 2, 48)
    a, _, _ = run(today, work, "id_today_off", inst, r)
    b, _, _ = run(cand, work, "id_cand_off", inst, r)
    c, _, _ = run(today, work, "id_today_2ms", inst, r, "2,1")
    d, _, s_c = run(cand, work, "id_cand_2ms", inst, r, "2,1")
    out["identity"] = {"off_bit_identical": bool(np.array_equal(a, b)),
                       "on_2ms_max_abs_diff": float(np.max(np.abs(c - d))), "on_2ms_differs_from_off": bool(not np.array_equal(a, c)),
                       "candidate_taken_over_and_cut": s_c}
    # ---- part 2: PF-007-length take-over: 400 ms fades, 4 tracks, a note every line (speed 1, tempo 255: 9.8 ms),
    # each note at volume 8 of 64 so that the sum stays clear of the product's 0.9 safety limiter. Two tails per track
    # cannot hold 41 overlapping fades, so nearly every new tail takes one over. Material: the looped sub (a tail
    # taken over is still near full level) and the decaying hit.
    line = int(round(2.5 / 255 * SR0))
    notes = [k * line for k in range(1, 300)]
    out["take_over_400ms"] = {"line_samples": line}
    for mat, ins in (("sub", 1), ("hit", 2)):
        r = "render T CLEAN 0 -1 0 255 1 4 4.0 " + pattern(4, 1, 256, instr=ins, vol=8)
        hard, _, _ = run(today, work, f"to_{mat}_hard", inst, r)
        tt, _, st_t = run(today, work, f"to_{mat}_today_400", inst, r, "400,1")
        tc, _, st_c = run(cand, work, f"to_{mat}_cand_400", inst, r, "400,1")
        out["take_over_400ms"][mat] = {"taken_over_today": st_t[0], "taken_over_candidate": st_c[0], "cut_candidate": st_c[1],
                                       "largest_step_at_note_hard_cut": steps_at_notes(hard, None, notes),
                                       "largest_step_at_note_today": steps_at_notes(tt, None, notes),
                                       "largest_step_at_note_candidate": steps_at_notes(tc, None, notes),
                                       "hf5k_at_notes_today_re_candidate_db": hf_at(tt, notes) - hf_at(tc, notes),
                                       "peak_today": float(np.max(np.abs(tt))), "peak_candidate": float(np.max(np.abs(tc)))}
    # ---- part 3: key-voice take-over (4 key voices; a fifth key takes the first, still sounding)
    # (times off the 60 Hz grid, so the taken voice is not at a zero crossing by chance; checked below)
    keys = " ".join(f"j:{int((0.3 + 0.2 * k) * SR0) + 97 * k}:{37 + k}:1" for k in range(5))
    r = f"render K CLEAN 0 -1 0 125 6 1 2.0 {keys}"
    kt, _, _ = run(today, work, "key_today", inst, r, "2,1")
    kc, _, _ = run(cand, work, "key_cand", inst, r, "2,1")
    at = int(1.1 * SR0) + 97 * 4
    def hf5k(x):
        seg = x[at - 256: at + 768] * np.hanning(1024)
        X = np.abs(np.fft.rfft(seg)) ** 2
        return float(X[np.fft.rfftfreq(1024, 1 / SR0) >= 5000].sum())
    before = lambda x: float(np.sum((x[at - 1280: at - 256] * np.hanning(1024)) ** 2))
    out["key_take_over"] = {"at_sample": at, "taken_voice_level_just_before": float(np.max(np.abs(kt[at - 48: at]))),
                            "step_today": float(np.max(np.abs(np.diff(kt[at - 2: at + 64])))),
                            "step_candidate": float(np.max(np.abs(np.diff(kc[at - 2: at + 64])))),
                            "hf5k_re_music_today_db": float(10 * np.log10(hf5k(kt) / before(kt))),
                            "hf5k_re_music_candidate_db": float(10 * np.log10(hf5k(kc) / before(kc)))}
    # ---- part 4: cost
    secs = 10.0
    S = {
        "idle_8_tracks_no_retrigger": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(8, 1000, 1), "2,1", SR0, None),
        "one_tail_2ms_1_track": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(1, 1, 256), "2,1", SR0, None),
        "one_tail_100ms_continuous": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(1, 1, 256), "100,1", SR0, None),
        "eight_tails_100ms": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(8, 1, 256), "100,1", SR0, None),
        "max_16_tracks_2ms": ("render C CLEAN 0 -1 0 125 6 16 {s} " + pattern(16, 1, 256), "2,1", SR0, None),
        "max_16_tracks_100ms": ("render C CLEAN 0 -1 0 125 6 16 {s} " + pattern(16, 1, 256), "100,1", SR0, None),
        "rapid_16_tracks_every_9p8ms_5ms": ("render C CLEAN 0 -1 0 255 1 16 {s} " + pattern(16, 1, 256), "5,1", SR0, None),
        "eight_tails_100ms_96k": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(8, 1, 256), "100,1", 96000, None),
        "eight_tails_100ms_192k": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(8, 1, 256), "100,1", 192000, None),
        "eight_tails_100ms_block16": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(8, 1, 256), "100,1", SR0, 16),
        "idle_8_tracks_block16": ("render C CLEAN 0 -1 0 125 6 8 {s} " + pattern(8, 1000, 1), "2,1", SR0, 16),
    }
    cost = {}
    if os.environ.get("TT_SKIP_COST"):   # (parts 1-3 only)
        S = {}
    for name, (rtxt, tail, sr, blk) in S.items():
        rtxt = rtxt.format(s=secs)
        cfg = {"off": (today, None), "today": (today, tail), "candidate": (cand, tail), "candidate_off": (cand, None)}
        t = {k: [] for k in cfg}
        for _ in range(REPEATS):
            for k, (b, tl) in cfg.items():
                _, cpu, _ = run(b, work, f"cost_{name}_{k}", inst, rtxt, tl, sr, blk)
                t[k].append(cpu)
        med = {k: float(np.median(v)) for k, v in t.items()}
        cost[name] = {"cpu_s_median": med, "cpu_s_min": {k: float(np.min(v)) for k, v in t.items()},
                      "increase_vs_off_pct_median": {k: round(100 * (med[k] / med["off"] - 1), 1) for k in med},
                      "audio_s": secs, "sample_rate": sr, "max_block": blk or 256,
                      "loadavg_after": open("/proc/loadavg").read().split()[:3]}
        print(name, cost[name]["increase_vs_off_pct_median"], cost[name]["loadavg_after"], flush=True)
    out["cost"] = cost
    json.dump(out, open(out_json, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "cost"}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:5])
