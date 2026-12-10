"""PB-008 round 14 (TASK.md section 4): the active-tail candidate (tail_active_candidate.diff) under saturation, and its
worst-case processing cost.

Product: Twisted Tracker b3.1/checkpoint-5 ea44c8c, read only; candidates are DSP-Lab diffs on scratch copies.
Voices: 16 sequencer tracks + 4 key voices = 20; tails: 2 a voice = 40; quick take-over slots: 24 (1 ms each).
A tail is taken over when its voice is interrupted while both its tails still sound; it then fades over 1 ms in a quick
slot. Only when all 24 quick slots are busy is one cut (Player::tailsCut). The tempo is 32..255, so a sequencer track
can be interrupted at most about once every 9.8 ms (one tick); MIDI key events have no such limit.

Part A, saturation (`saturation`): when does tailsCut become non-zero, and what does a cut change? Each scenario is
rendered by the candidate (24 quick slots) and by the same candidate built with 32 (the masks' limit): the difference
between the two is exactly what the cuts change. Material: a sustained (looped) 55 Hz sub at 0.5, CLEAN, 48 kHz.

Part B, worst-case cost (`cost`): per-block wall time of Player::render (DSP-Lab driver, TT_TIMING), every block of a
1 s render, repeated; for each block the MINIMUM over the repeats is kept (the block's own deterministic cost; a shared
machine only ever adds time), then the worst block and the mean are reported re the block's real-time duration.
Configurations: sample rate x largest block x load, each with the study off (unmodified product), the product's own study,
the candidate, and the candidate with the end guard (end_guard_candidate.diff, 2 ms) as well.
  idle     20 voices sounding (16 tracks + 4 keys, sustained), nothing retriggered
  anticlick  16 tracks retriggered every tick at tempo 255 (9.8 ms), 2 ms tails; keys held
  long     the same with 400 ms tails (PF-007's longest fade): all 40 tails busy, 16 take-overs every tick
  saturated  long + a 32-key chord every 8 ticks: every quick slot busy, and cuts
The machine is a shared 2-CPU Linux container (load reported), not the product's real-time thread under a host.

Usage: pb008_r14_tail_worst.py <base> <candidate> <candidate q32> <candidate+guard> <work> <out json> [repeats]
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np

SR0 = 48000
TICK = 2.5 * SR0 / 255.0                     # samples a tick at tempo 255 (48 kHz)


def sub_file(work):
    n = SR0                                   # one second = 55 whole periods of 55 Hz: a seamless loop
    x = 0.5 * np.sin(2 * np.pi * 55 * np.arange(n) / SR0)
    p = os.path.join(work, "sub.s16")
    np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tofile(p)
    return p, n


def run(binary, scen, d, env_extra, sr=SR0):
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "s.txt"), "w").write(scen)
    env = {k: v for k, v in os.environ.items() if not k.startswith("TT_")}
    env.update(TT_RAW="1", TT_LINES="64"); env.update(env_extra)
    subprocess.run([binary, os.path.join(d, "s.txt"), d, str(sr)], check=True, env=env, capture_output=True)


def read_int(path):
    return int(open(path).read()) if os.path.exists(path) else None


# ---------------------------------------------------------------- part A
def scenarios(n_samples):
    """name -> (tracks, seconds, events, tail ms). Key events: j:<sample>:<note>:<instr>."""
    sc = {}
    hold = " ".join(f"j:{int(0.1 * SR0)}:{37 + k}:1" for k in range(4))          # the four key voices sounding
    for F in (2, 400):
        for N in (4, 8, 16, 24, 32, 40, 48, 64):
            t = int(0.3 * SR0)
            sc[f"chord_N{N}_F{F}"] = (1, 0.8, hold + " " + " ".join(f"j:{t}:{45 + k}:1" for k in range(N)), F)
        for dt in (1, 2, 12, 48):
            t = int(0.3 * SR0)
            sc[f"burst64_every{dt}smp_F{F}"] = (1, 0.8, hold + " " + " ".join(f"j:{t + k * dt}:{45 + (k % 24)}:1" for k in range(64)), F)
    sc["keys_20_per_s_F400"] = (1, 2.2, hold + " " + " ".join(f"j:{int(0.2 * SR0) + k * 2400}:{45 + (k % 12)}:1" for k in range(40)), 400)
    seq = " ".join(f"p:{ln}:{tr}:1:-1:37" for ln in range(64) for tr in range(16))
    sc["tracks16_every_tick_F400"] = (16, 0.6, seq + " " + hold, 400)
    for N in (4, 8, 9, 12, 16):
        t = int(round(20 * TICK)) + 1
        sc[f"tracks16_every_tick_plus_chord{N}_F400"] = (16, 0.6, seq + " " + hold + " " + " ".join(f"j:{t}:{45 + k}:1" for k in range(N)), 400)
    return sc


def saturation(cand, q32, work):
    os.makedirs(work, exist_ok=True)
    sub, n = sub_file(work)
    res = {}
    for name, (tracks, secs, ev, F) in scenarios(n).items():
        scen = f"inst 1 {sub} {SR0} loop=0:{n}\nrender {name} CLEAN 0 -1 0 255 1 {tracks} {secs} {ev}\n"
        out = {}
        for tag, b in (("q24", cand), ("q32", q32)):
            d = os.path.join(work, tag, name)
            run(b, scen, d, {"TT_TAIL": f"{F},1"})
            y = np.fromfile(os.path.join(d, name + ".f32"), dtype="<f4").astype(np.float64)
            out[tag] = (y, read_int(os.path.join(d, name + ".tailscut")), read_int(os.path.join(d, name + ".tails")))
        y24, cut24, st24 = out["q24"]; y32, cut32, _ = out["q32"]
        diff = y24 - y32
        pk = max(np.max(np.abs(y32)), 1e-12)
        res[name] = {"tails_taken_over": st24, "tails_cut_q24": cut24, "tails_cut_q32": cut32,
                     "cut_effect_peak_re_mix_db": float(20 * np.log10(max(np.max(np.abs(diff)), 1e-12) / pk)) if np.any(diff) else None,
                     "largest_step_q24_re_mix_db": float(20 * np.log10(max(np.max(np.abs(np.diff(y24))), 1e-12) / pk)),
                     "largest_step_q32_re_mix_db": float(20 * np.log10(max(np.max(np.abs(np.diff(y32))), 1e-12) / pk))}
    return res


# ---------------------------------------------------------------- part B
def cost_loads(n):
    seq_hold = " ".join(f"p:0:{tr}:1:-1:37" for tr in range(16))
    seq_tick = " ".join(f"p:{ln}:{tr}:1:-1:37" for ln in range(64) for tr in range(16))
    keys = " ".join(f"j:0:{37 + k}:1" for k in range(4))
    chords = " ".join(f"j:{int(round(t * TICK)) + 1}:{45 + k}:1" for t in range(4, 100, 8) for k in range(32))
    return {"idle": (seq_hold + " " + keys, 2), "anticlick": (seq_tick + " " + keys, 2),
            "long": (seq_tick + " " + keys, 400), "saturated": (seq_tick + " " + keys + " " + chords, 400)}


def block_times(path):
    raw = open(path, "rb").read()
    rec = np.frombuffer(raw, dtype=np.dtype([("n", "<i4"), ("ns", "<i8")]))
    return rec["n"].astype(np.int64), rec["ns"].astype(np.float64)


def cost(builds, work, repeats=3):
    os.makedirs(work, exist_ok=True)
    sub, n = sub_file(work)
    loads = cost_loads(n)
    grid = [(48000, 16), (48000, 256), (96000, 64), (192000, 16), (192000, 256)]
    settings = [("off", "base", None, None), ("product_study", "base", "tail", None),
                ("candidate", "cand", "tail", None), ("candidate_guard", "both", "tail", "2,0,1")]
    res = {"load_average_before": os.getloadavg()}
    for sr, blk in grid:
        for lname, (ev, F) in loads.items():
            scen = f"inst 1 {sub} {SR0} loop=0:{n}\nrender c CLEAN 0 -1 0 255 1 16 1.0 {ev}\n"
            per = {}
            for rep in range(repeats):
                for sname, bkey, tail, guard in settings:     # interleaved: every setting once per repeat
                    d = os.path.join(work, f"{sr}_{blk}_{lname}_{sname}")
                    tf = os.path.join(d, f"t{rep}.bin")
                    os.makedirs(d, exist_ok=True)
                    if os.path.exists(tf):
                        os.unlink(tf)
                    env = {"TT_BLOCK": str(blk), "TT_TIMING": tf}
                    if tail:
                        env["TT_TAIL"] = f"{F},1"
                    if guard:
                        env["TT_GUARD"] = guard
                    run(builds[bkey], scen, d, env, sr)
                    nn, ns = block_times(tf)
                    per.setdefault(sname, []).append((nn, ns))
            row = {}
            for sname, runs in per.items():
                nn = runs[0][0]
                same = all(np.array_equal(r[0], nn) for r in runs)
                ns = np.min(np.vstack([r[1] for r in runs]), axis=0) if same else runs[0][1]
                dur = nn / sr * 1e9
                big = nn >= max(1, blk // 2)               # blocks of at least half the largest size
                row[sname] = {"blocks": int(nn.size), "same_blocks_each_repeat": bool(same),
                              "mean_cpu_re_realtime": float(ns.sum() / dur.sum()),
                              "worst_block_re_its_duration": float(np.max(ns[big] / dur[big])) if np.any(big) else None,
                              "p99_block_re_its_duration": float(np.percentile(ns[big] / dur[big], 99)) if np.any(big) else None}
            res[f"{sr}/{blk}/{lname}"] = row
    res["load_average_after"] = os.getloadavg()
    return res


def main(argv):
    base, cand, q32, both, work, out_json = argv[1:7]
    reps = int(argv[7]) if len(argv) > 7 else 3
    res = {"saturation": saturation(cand, q32, os.path.join(work, "sat")),
           "cost": cost({"base": base, "cand": cand, "both": both}, os.path.join(work, "cost"), reps),
           "provenance": {"script": "pb008_r14_tail_worst.py", "product": "b3.1/checkpoint-5 ea44c8c (scratch copies)",
                          "diffs": ["tail_active_candidate.diff", "end_guard_candidate.diff"], "nproc": os.cpu_count()}}
    json.dump(res, open(out_json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
