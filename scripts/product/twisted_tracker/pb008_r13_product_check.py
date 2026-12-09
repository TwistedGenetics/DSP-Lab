"""PB-008 round 13: does pb008_r13_release.py's reconstruction stand for the product's own release tail on REAL material?

Renders a subset of the round-13 events through the product's engine (Player, test-only setTailStudy; read-only
checkout, built by this directory's CMakeLists with TAIL_STUDY=ON) and measures them with the reconstruction's own
measure(), then the same events reconstructed. CLEAN 16-bit, 48 kHz, instruments at 48 kHz played at C-3, tempo 125
speed 6 (one line = 5760 samples).
  today   the study off
  cand    TT_TAIL="<ms>,1" (raised cosine)
  ref     the old note on track 1 and the new note on track 2: nothing is cut
  new     the new note alone, in place
The cut sample is found as the first sample where today and ref differ.

Usage: pb008_r13_product_check.py <scenario_render> <real sample dir> <work dir> <out json>
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pb008_r13_release as R  # noqa: E402

LINE = 5760
OLDS = ["bass_dnb_f", "bass_hard_c", "bd_boom", "drum_cymbal_open", "loop_breakbeat", "sine_41"]
NEWS = {"kick": "bd_fat", "off": None}
CUT_LINES = [1, 2, 3]
LENGTHS = [0.0, 1.0, 2.0, 3.0]


def s16(x):
    return np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")


def render(binary, inst_lines, renders, out, tail):
    os.makedirs(out, exist_ok=True)
    open(out + "/s.txt", "w").write("\n".join(inst_lines + renders) + "\n")
    env = {**os.environ, "TT_RAW": "1", "TT_LINES": "64"}
    env.pop("TT_TAIL", None)
    if tail:
        env["TT_TAIL"] = tail
    subprocess.run([binary, out + "/s.txt", out, str(R.SR)], check=True, env=env)


def main(binary, real_dir, work, out_json):
    real, _ = R.load_real(real_dir)
    synth = R.load_synth()
    mats = {**real, **synth}
    names = OLDS + [v for v in NEWS.values() if v]
    inst = []
    os.makedirs(work, exist_ok=True)
    for k, n in enumerate(names):
        s16(mats[n]).tofile(f"{work}/{n}.s16"); inst.append(f"inst {k + 1} {work}/{n}.s16 {R.SR}")
    secs = 2.0
    lines_cut, lines_ref, lines_new, keys = [], [], [], []
    for o in OLDS:
        io = names.index(o) + 1
        for inc, nn in NEWS.items():
            for ln in CUT_LINES:
                key = f"{o}__{inc}__{ln}"; keys.append((key, o, inc, ln))
                if nn:
                    ii = names.index(nn) + 1
                    lines_cut.append(f"render {key} CLEAN 0 -1 0 125 6 4 {secs} p:0:0:{io}:-1 p:{ln}:0:{ii}:-1")
                    lines_ref.append(f"render {key} CLEAN 0 -1 0 125 6 4 {secs} p:0:0:{io}:-1 p:{ln}:1:{ii}:-1")
                    lines_new.append(f"render {key} CLEAN 0 -1 0 125 6 4 {secs} p:{ln}:1:{ii}:-1")
                else:
                    lines_cut.append(f"render {key} CLEAN 0 -1 0 125 6 4 {secs} p:0:0:{io}:-1 x:{ln}:0")
                    lines_ref.append(f"render {key} CLEAN 0 -1 0 125 6 4 {secs} p:0:0:{io}:-1")
                    lines_new.append(f"render {key} CLEAN 0 -1 0 125 6 4 {secs}")
    runs = {}
    for L in LENGTHS:
        d = f"{work}/cut_{L:g}"; render(binary, inst, lines_cut, d, None if L == 0 else f"{L:g},1"); runs[L] = d
    render(binary, inst, lines_ref, work + "/ref", None)
    render(binary, inst, lines_new, work + "/new", None)
    ld = lambda d, k: np.fromfile(f"{d}/{k}.f32", dtype="<f4").astype(np.float64)
    rows = []
    for key, o, inc, ln in keys:
        today = ld(runs[0.0], key); ref = ld(work + "/ref", key); new = ld(work + "/new", key)
        diff = np.nonzero(np.abs(today - ref) > 1e-7)[0]
        if diff.size == 0:
            continue
        te = int(diff[0])
        # product: put the event buffers in the reconstruction's frame (cut at PRE)
        sl = slice(te - R.PRE, te + R.POST)
        o_prod = ref[sl] - new[sl]          # the old sound carrying on, as the product plays it
        i_prod = new[sl]
        for L in LENGTHS[1:]:
            x = ld(runs[L], key)[sl]
            tdy = today[sl]
            # the product's measures, from its own renders (measure() is fed the product's old/new so that only the
            # ending differs; the candidate render replaces the reconstructed ending)
            pr = measure_on(x, o_prod, i_prod, tdy)
            rc, _ = R.measure(o_prod, i_prod, L, tdy)
            rows.append({"event": key, "old": o, "incoming": inc, "cut_line": ln, "cut_sample": te, "L_ms": L,
                         "product": {k: round(v, 3) for k, v in pr.items() if isinstance(v, float)},
                         "reconstruction": {k: round(v, 3) for k, v in rc.items() if isinstance(v, float)},
                         "max_abs_diff_product_vs_reconstruction": round(float(np.max(np.abs(x - recon(o_prod, i_prod, L)))), 6),
                         "old_peak": round(float(np.max(np.abs(o_prod))), 4)})
    summ = {}
    for m in ("heard_hf_db_5000", "edge_excess_db", "peak_re_louder_db", "step_ratio"):
        d = [r["product"][m] - r["reconstruction"][m] for r in rows if m in r["product"] and m in r["reconstruction"]
             and np.isfinite(r["product"][m]) and np.isfinite(r["reconstruction"][m])]
        summ[m] = {"n": len(d), "median_diff": round(float(np.median(d)), 3), "min_diff": round(float(np.min(d)), 3),
                   "max_diff": round(float(np.max(d)), 3)}
    summ["max_abs_sample_diff"] = max(r["max_abs_diff_product_vs_reconstruction"] for r in rows)
    json.dump({"rows": rows, "summary": summ}, open(out_json, "w"), indent=1)
    print(json.dumps(summ, indent=1))


def recon(o, i, L):
    w = R.gain(L)
    end = o.copy(); end[R.PRE:] = 0.0; end[R.PRE: R.PRE + w.size] = o[R.PRE: R.PRE + w.size] * w
    return end + i


def measure_on(x, o, i, today):
    """R.measure's measures on a given candidate render x (instead of a reconstructed one)."""
    te = R.PRE
    ref = o + i
    end = x - i
    span = slice(te - 2, te + 300)
    r = {"step_ratio": float(np.max(np.abs(np.diff(x[span]))) / max(np.max(np.abs(np.diff(ref[span]))), 1e-12))}
    r["heard_hf_db_5000"] = R.db(R.hf(x, te, 5000), R.hf(ref, te, 5000))
    r["edge_excess_db"] = float(R.click_db(end, te - 2, te + 288) - R.click_db(o, te - 2, te + 288))
    if np.any(i):
        p = np.max(np.abs(x[te: te + 480]))
        louder = max(np.max(np.abs(o[te - 480: te])), np.max(np.abs(i[te: te + 480])))
        r["peak_re_louder_db"] = float(20 * np.log10(p / max(louder, 1e-12)))
    return r


if __name__ == "__main__":
    main(*sys.argv[1:5])
