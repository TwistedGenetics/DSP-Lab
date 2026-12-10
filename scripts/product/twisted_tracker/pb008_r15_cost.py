"""PB-008 round 15 (TASK.md section 4): the measurement matrix for the next scheduled Twisted Tracker native build, and an
indicative run of it here.

What it measures, per sample rate x largest block x load x setting (round 14's per-block method, pb008_r14_tail_worst):
  worst_block_re_its_duration   the slowest block's processing time re the block's real-time length (1.0 = the deadline)
  p99_block_re_its_duration     the 99th percentile of the same
  mean_cpu_re_realtime          all processing time re all audio time
  missed_deadlines              blocks that took longer than their own duration (each block's MINIMUM over the repeats, so
                                a shared machine's scheduling is removed as far as it can be; natively, run on the
                                product's real-time thread and read the driver's own dropout count as well)
  stats                         the candidate's counters (round15_candidate.diff): stolen, cut, shortened, guards, STOP
                                releases, peak quick slots of 32, peak tails of 40
Rates 44.1, 48, 96 and 192 kHz; blocks 32 (small) and 256 / 512 (normal); 16 tracks + 4 keys (the maximum).
Loads:
  idle        20 voices sounding, nothing retriggered
  anticlick   16 tracks retriggered every tick at tempo 255 (9.8 ms), 2 ms tails, keys held
  long        the same with 400 ms tails (PF-007's longest creative fade): every tail busy, 16 take-overs a tick
  burst       long + 32 keys at one sample every 8 ticks (simultaneous MIDI events)
  flood       long + 64 keys at one sample every 8 ticks (with skipUnsounded no key is heard, so none leaves a tail)
  spread      long + 64 keys one sample apart every 8 ticks (each key sounds one sample: forces cuts)
  stop        long, then STOP at 0.6 s with every tail busy (the STOP study, 3 ms)
Settings: off (the study off: today's engine) and candidate (tails on, skipUnsounded on, the end guard at 2 ms, the
STOP study at 3 ms).

Usage: pb008_r15_cost.py <scenario_render built on the test build> <work> <out json> [repeats] [--quick]
       --quick: rates 48 and 192 kHz, blocks 32 and 256 only (the indicative run here)
"""
from __future__ import annotations
import json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pb008_r14_tail_worst as tw  # noqa: E402

SR0 = tw.SR0
TICK = tw.TICK


def loads(sr=SR0):
    seq_hold = " ".join(f"p:0:{tr}:1:-1:37" for tr in range(16))
    seq_tick = " ".join(f"p:{ln}:{tr}:1:-1:37" for ln in range(64) for tr in range(16))
    keys = " ".join(f"j:0:{37 + k}:1" for k in range(4))
    chord = lambda n: " ".join(f"j:{int(round(t * TICK * sr / SR0)) + 1}:{30 + (k % 64)}:1" for t in range(4, 100, 8) for k in range(n))
    spread = lambda n: " ".join(f"j:{int(round(t * TICK * sr / SR0)) + 1 + k}:{30 + (k % 64)}:1" for t in range(4, 100, 8) for k in range(n))
    return {"idle": (seq_hold + " " + keys, 2), "anticlick": (seq_tick + " " + keys, 2), "long": (seq_tick + " " + keys, 400),
            "burst": (seq_tick + " " + keys + " " + chord(32), 400), "flood": (seq_tick + " " + keys + " " + chord(64), 400),
            "spread": (seq_tick + " " + keys + " " + spread(64), 400),
            "stop": (seq_tick + " " + keys + " s:{STOP}", 400)}


def measure(binary, work, out_json, repeats=3, quick=False):
    os.makedirs(work, exist_ok=True)
    sub, n = tw.sub_file(work)
    grid = [(sr, b) for sr in ((48000, 192000) if quick else (44100, 48000, 96000, 192000)) for b in ((32, 256) if quick else (32, 256, 512))]
    res = {"binary": binary, "repeats": repeats, "load_average_before": os.getloadavg(), "rows": {}}
    for sr, blk in grid:
        for lname, (ev, F) in loads(sr).items():
            ev = ev.replace("{STOP}", str(int(0.6 * sr)))
            scen = f"inst 1 {sub} {SR0} loop=0:{n}\nrender c CLEAN 0 -1 0 255 1 16 1.0 {ev}\n"
            per, stats = {}, {}
            for rep in range(repeats):
                for sname in ("off", "candidate"):
                    d = os.path.join(work, f"{sr}_{blk}_{lname}_{sname}")
                    tf = os.path.join(d, f"t{rep}.bin")
                    os.makedirs(d, exist_ok=True)
                    if os.path.exists(tf):
                        os.unlink(tf)
                    env = {"TT_BLOCK": str(blk), "TT_TIMING": tf}
                    if sname == "candidate":
                        env.update(TT_TAIL=f"{F},1", TT_TAILOPT="1,0", TT_GUARD6="2,0", TT_STOPREL="3,0")
                    tw.run(binary, scen, d, env, sr)
                    nn, ns = tw.block_times(tf)
                    per.setdefault(sname, []).append((nn, ns))
                    sp = os.path.join(d, "c.stats")
                    if os.path.exists(sp):
                        with open(sp) as f:
                            stats[sname] = [int(v) for v in f.read().split()]
            row = {}
            for sname, runs in per.items():
                nn = runs[0][0]
                same = all(np.array_equal(r[0], nn) for r in runs)
                ns = np.min(np.vstack([r[1] for r in runs]), axis=0) if same else runs[0][1]
                dur = nn / sr * 1e9
                big = nn >= max(1, blk // 2)
                ratio = ns / dur
                row[sname] = {"blocks": int(nn.size), "same_blocks_each_repeat": bool(same),
                              "mean_cpu_re_realtime": float(ns.sum() / dur.sum()),
                              "worst_block_re_its_duration": float(np.max(ratio[big])) if np.any(big) else None,
                              "p99_block_re_its_duration": float(np.percentile(ratio[big], 99)) if np.any(big) else None,
                              "missed_deadlines": int(np.sum(ratio[big] > 1.0)) if np.any(big) else None,
                              "stats": dict(zip(("stolen", "cut", "shortened", "guards", "stops", "quick_peak", "tail_peak"), stats.get(sname, [])))}
            res["rows"][f"{sr}/{blk}/{lname}"] = row
    res["load_average_after"] = os.getloadavg()
    if os.path.exists("/proc/cpuinfo"):
        with open("/proc/cpuinfo") as f:
            res["cpu"] = f.read().split("model name")[1].split("\n")[0].strip(": \t")
    res["cpus"] = os.cpu_count()
    with open(out_json, "w") as f:
        json.dump(res, f, indent=1)
    return res


if __name__ == "__main__":
    a = [v for v in sys.argv[1:] if not v.startswith("--")]
    r = measure(a[0], a[1], a[2], int(a[3]) if len(a) > 3 else 3, "--quick" in sys.argv)
    for k, v in r["rows"].items():
        print(k, " ".join(f"{s}: worst {x['worst_block_re_its_duration']:.2f} p99 {x['p99_block_re_its_duration']:.2f} mean {x['mean_cpu_re_realtime']:.3f} missed {x['missed_deadlines']}"
                          f" {x['stats'] if s == 'candidate' else ''}" for s, x in v.items()))
