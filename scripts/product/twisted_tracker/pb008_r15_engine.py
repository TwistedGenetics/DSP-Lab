"""PB-008 round 15 (TASK.md sections 2, 3, 4 and 6): the round 15 candidate in the product's own engine.

The candidate (`round15_candidate.diff`) is a DSP-Lab diff against Twisted Tracker b3.1/checkpoint-6 (code c4ec656),
built from a scratch copy; the product repository is read only and is not changed. It keeps every checkpoint 6 study
(active tails, skipUnsounded, stopAtOnset, the end guard) and adds, all off unless a study hook sets them:
  - round 14's 32 quick take-over slots, with the full-mask test that never shifts by 32;
  - the counters published once a block for Diagnostics (tailStats: stolen, cut, shortened, guards, STOP releases,
    peak quick slots, peak tails);
  - the end guard's region-end switch (off) and short-note rule (0: checkpoint 6's quarter cap, 1: none under 4 G);
  - the STOP study: on stop(), or a restart over sounding voices, each sounding track voice ends over the release;
  - setSong drops every tail (a tail would otherwise play the next song's data at its old position).

Parts (each compares two renders made by the product engine; nothing is estimated):
  A  bit identity: the candidate with every new study off against checkpoint 6, and with checkpoint 6's tail study on
  B  bursts at one sample: checkpoint 6's skipUnsounded, independently (exact comparison with the study off)
  C  STOP: clicks, delayed notes, repeated STOP, STOP/PLAY, restart, project replacement, heritage, saturation
  D  end guard: A500 at C-1/C-2, very short percussion, stereo channels that end differently, band-limited settling

Usage: pb008_r15_engine.py <cp6 scenario_render> <candidate scenario_render> <CC0 dir> <work dir> <out json>
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
LINE = 5760          # tempo 125, speed 6: 20 ms a tick, 120 ms a line, at 48 kHz


def s16(x):
    return np.clip(np.round(np.asarray(x) * 32767.0), -32768, 32767).astype("<i2")


def run(binary, insts, renders, d, env=None, stereo=False):
    """Render scenario lines; returns {name: left channel} (or (left, right) with stereo) and {name: stats}."""
    os.makedirs(d, exist_ok=True)
    with open(d + "/s.txt", "w") as f:
        f.write("\n".join(insts + renders) + "\n")
    e = {k: v for k, v in os.environ.items() if not k.startswith("TT_")}
    e["TT_LINES"] = "64"
    if not stereo:
        e["TT_RAW"] = "1"
    else:
        e["TT_SEP"] = "1"
    e.update(env or {})
    subprocess.run([binary, d + "/s.txt", d], check=True, env=e)
    out, st = {}, {}
    for r in renders:
        n = r.split()[1]
        if stereo:
            raw = np.fromfile(f"{d}/{n}.wav", dtype="<f4", offset=44).astype(np.float64)
            out[n] = (raw[0::2], raw[1::2])
        else:
            out[n] = np.fromfile(f"{d}/{n}.f32", dtype="<f4").astype(np.float64)
            if os.path.exists(f"{d}/{n}.stats"):
                with open(f"{d}/{n}.stats") as f:
                    st[n] = [int(v) for v in f.read().split()]
    return out, st


def db(a, b):
    return float(10 * np.log10(max(a, 1e-30) / max(b, 1e-30)))


def hf(x, a, b, fmin):
    """energy above fmin in x[a:b] (Hann window)"""
    seg = x[max(a, 0): b]
    if len(seg) < 8:
        return 0.0
    w = np.hanning(len(seg))
    S = np.abs(np.fft.rfft(seg * w)) ** 2
    f = np.fft.rfftfreq(len(seg), 1 / SR)
    return float(np.sum(S[f >= fmin]))


def level(x):
    """energy of the loudest 1024-sample window (hop 256)"""
    return max(float(np.sum(x[i: i + 1024] ** 2)) for i in range(0, max(1, len(x) - 1024), 256))


def click(x, xc, t, fmin):
    """click at sample t: energy above fmin round t that x has beyond the same sound carrying on (xc), re the sound"""
    return db(max(hf(x, t - 128, t + 640, fmin) - hf(xc, t - 128, t + 640, fmin), 1e-30), level(xc))


def stop_click(x, xc, t, fmin):
    """the click a stop at t adds: energy above fmin round t of x minus the same sound faded smoothly (a 20 ms raised
    cosine from t), re the sound. A hard cut leaves the whole step; a short release leaves only its own deviation."""
    n = 960
    ideal = xc.copy()
    g = 0.5 + 0.5 * np.cos(np.pi * np.arange(n) / n)
    ideal[t: t + n] *= g[: len(ideal[t: t + n])]
    ideal[t + n:] = 0.0
    return db(hf(x - ideal, t - 128, t + 640, fmin), level(xc))


def stop_step(x, xc, t):
    """largest sample step from 2 before t to 300 after, re the largest step of the sound carrying on in that span"""
    a, b = t - 2, t + 300
    return float(20 * np.log10(max(np.max(np.abs(np.diff(x[a:b]))), 1e-12) / max(np.max(np.abs(np.diff(xc[a:b]))), 1e-12)))


def mats(cc0):
    t = np.arange(int(2.5 * SR)) / SR
    m = {"sub55": 0.5 * np.sin(2 * np.pi * 55 * t),
         "reese": 0.25 * sum((np.sin(2 * np.pi * 55 * k * t) + np.sin(2 * np.pi * 55.6 * k * t + 0.7 * k)) / k ** 1.2 for k in range(1, 20)) / 2.2}
    for n in ("bass_voxy_c", "loop_amen", "bd_808"):
        x = np.fromfile(f"{cc0}/{n}.f32", dtype="<f4").astype(np.float64)
        m[n] = 0.5 * x / np.max(np.abs(x))
    m["tone1k"] = 0.5 * np.sin(2 * np.pi * 1000 * t)
    return m


def inst_lines(m, d, names, extra=None):
    os.makedirs(d, exist_ok=True)
    lines = []
    for k, n in enumerate(names, 1):
        s16(m[n]).tofile(f"{d}/{n}.s16")
        lines.append(f"inst {k} {d}/{n}.s16 {SR} " + ((extra or {}).get(n, "")))
    return lines


# ---------------------------------------------------------------------------------------------------------------- A
def part_a(cp6, c15, m, w):
    names = ["sub55", "reese", "loop_amen", "bd_808", "tone1k"]
    I = inst_lines(m, w + "/mat", names)
    R = []
    for model, eight in (("CLEAN", -1), ("A500", -1), ("A1200", -1), ("S950", -1), ("S1000", -1), ("A500", 0)):
        tag = f"{model}{'' if eight < 0 else '_8off'}"
        notes = " ".join(f"p:{ln}:{tr}:{1 + (ln + tr) % 4}:-1:{25 + 12 * (tr % 3)}" for ln in range(0, 12) for tr in range(4))
        R.append(f"render A_seq_{tag} {model} {eight} -1 0 125 6 4 2.5 {notes} s:{5 * LINE + 333} y:{6 * LINE + 77} n:{10 * LINE + 900}:5")
        keys = " ".join(f"j:{2000 + 7 * i}:{37 + i % 12}:{1 + i % 4}" for i in range(40))
        R.append(f"render A_keys_{tag} {model} {eight} -1 0 125 6 4 1.0 {keys} a:30000")
        R.append(f"render A_restart_{tag} {model} {eight} -1 0 125 6 4 1.5 p:0:0:1:-1 p:0:1:3:-1 y:{LINE + 123} s:{4 * LINE}")
    out = {}
    for mode, env in (("studies_off", {}), ("cp6_tail_study_2ms", {"TT_TAIL": "2,1", "TT_TAILOPT": "1,0"})):
        a, _ = run(cp6, I, R, f"{w}/A_{mode}_cp6", env)
        b, _ = run(c15, I, R, f"{w}/A_{mode}_c15", env)
        rows = {}
        for n in a:
            d = np.abs(a[n] - b[n])
            # the project replacement (event n) is the one place the candidate differs on purpose: tails are dropped
            n_at = 10 * LINE + 900 if n.startswith("A_seq") else None
            before = float(np.max(d[:n_at])) if n_at else float(np.max(d))
            rows[n] = {"max_abs_diff": float(np.max(d)), "max_abs_diff_before_project_replacement": before}
        out[mode] = {"renders": len(rows), "identical": sum(r["max_abs_diff"] == 0.0 for r in rows.values()),
                     "identical_before_replacement": sum(r["max_abs_diff_before_project_replacement"] == 0.0 for r in rows.values()),
                     "rows": rows}
    return out


# ---------------------------------------------------------------------------------------------------------------- B
def part_b(cp6, c15, m, w):
    I = inst_lines(m, w + "/mat", ["bd_808", "sub55"])
    R = []
    for inst, nm in ((1, "kick"), (2, "sub")):
        for N in (1, 2, 4, 8, 16, 24, 32, 33, 40, 64):
            ev = " ".join(f"j:4800:{37 + (i % 24)}:{inst}" for i in range(N))
            R.append(f"render B_{nm}_N{N} CLEAN -1 -1 0 125 6 4 0.4 {ev}")
    res = {}
    for label, binary, env in (("off", c15, {}), ("cp6_tail", cp6, {"TT_TAIL": "2,1", "TT_TAILOPT": "0,0"}),
                               ("cp6_tail_skip", cp6, {"TT_TAIL": "2,1", "TT_TAILOPT": "1,0"}),
                               ("c15_tail", c15, {"TT_TAIL": "2,1", "TT_TAILOPT": "0,0"}),
                               ("c15_tail_skip", c15, {"TT_TAIL": "2,1", "TT_TAILOPT": "1,0"})):
        res[label] = run(binary, I, R, f"{w}/B_{label}", env)
    rows = {}
    for r in R:
        n = r.split()[1]
        one = n.rsplit("_N", 1)[0] + "_N1"
        pk1 = np.max(np.abs(res["off"][0][one][4800:4800 + 480]))
        row = {}
        for label in res:
            x = res[label][0][n]
            row[label] = {"peak_re_one_key_db": float(20 * np.log10(np.max(np.abs(x[4800:4800 + 480])) / pk1)),
                          "max_abs_diff_vs_off": float(np.max(np.abs(x - res["off"][0][n]))),
                          "stats": res[label][1].get(n)}
        rows[n] = row
    return rows


# ---------------------------------------------------------------------------------------------------------------- C
def part_c(cp6, c15, m, w):
    names = ["sub55", "reese", "bass_voxy_c", "loop_amen", "tone1k"]
    I = inst_lines(m, w + "/mat", names)
    out = {}
    # C1: STOP over a sounding note, 12 stop points, three releases; the reference is the note carrying on
    stops = [int(0.21 * SR + k * 0.083 * SR) + 37 * k for k in range(12)]
    R, keys = [], []
    for k, nm in enumerate(names[:4], 1):
        R.append(f"render C1_{nm}_cont CLEAN -1 -1 0 125 6 1 1.6 p:0:0:{k}:-1")
        for j, s in enumerate(stops):
            R.append(f"render C1_{nm}_{j} CLEAN -1 -1 0 125 6 1 1.6 p:0:0:{k}:-1 s:{s}")
            keys.append((nm, j, s))
    rel = {}
    for ms in (0, 0.5, 2, 3):
        env = {"TT_STOPREL": f"{ms},0"} if ms else {}
        rel[ms] = run(c15, I, R, f"{w}/C1_{ms}", env)[0]
    c1 = {}
    for nm in names[:4]:
        fmin = 5000.0 if nm == "loop_amen" else 2000.0
        row = {}
        for ms in rel:
            xc = rel[ms][f"C1_{nm}_cont"]
            cl, stp, after, same = [], [], [], True
            for (n2, j, s) in keys:
                if n2 != nm:
                    continue
                x = rel[ms][f"C1_{nm}_{j}"]
                cl.append(stop_click(x, xc, s, fmin))
                stp.append(stop_step(x, xc, s))
                after.append(float(np.max(np.abs(x[s + int(round(ms * 48)) + 1:]))))
                same = same and bool(np.array_equal(x[:s], rel[0][f"C1_{nm}_{j}"][:s]))
            row[f"{ms}ms"] = {"click_vs_20ms_fade_db_median": float(np.median(cl)), "click_vs_20ms_fade_db_worst": float(np.max(cl)),
                              "step_re_sound_db_median": float(np.median(stp)), "step_re_sound_db_worst": float(np.max(stp)),
                              "max_abs_after_release": float(max(after)), "identical_before_stop": same}
        c1[nm] = row
    out["C1_stop_click"] = c1
    # C2: a delayed note (EDx, Mxx) pending at STOP never starts; the old note it would replace is released
    R2 = []
    for tag, q in (("ED3", "q:1:0:5:E:D3:37"), ("M40", "q:1:0:5:M:40:37")):
        R2.append(f"render C2_{tag}_with CLEAN -1 -1 0 125 6 1 0.6 p:0:0:1:-1 {q} s:{LINE + 1500}")
        R2.append(f"render C2_{tag}_without CLEAN -1 -1 0 125 6 1 0.6 p:0:0:1:-1 s:{LINE + 1500}")
    r2 = run(c15, I, R2, f"{w}/C2", {"TT_STOPREL": "3,0"})[0]
    out["C2_delayed_note"] = {tag: {"max_abs_diff_with_vs_without_pending_note": float(np.max(np.abs(r2[f"C2_{tag}_with"] - r2[f"C2_{tag}_without"]))),
                                    "max_abs_after_release": float(np.max(np.abs(r2[f"C2_{tag}_with"][LINE + 1500 + 145:])))}
                              for tag in ("ED3", "M40")}
    # C3: repeated STOP equals one STOP
    s0 = 30000
    R3 = [f"render C3_once CLEAN -1 -1 0 125 6 2 1.0 p:0:0:1:-1 p:0:1:2:-1 s:{s0}",
          f"render C3_thrice CLEAN -1 -1 0 125 6 2 1.0 p:0:0:1:-1 p:0:1:2:-1 s:{s0} s:{s0 + 48} s:{s0 + 96}",
          f"render C3_twice_same_block CLEAN -1 -1 0 125 6 2 1.0 p:0:0:1:-1 p:0:1:2:-1 s:{s0} s:{s0 + 1}"]
    r3, st3 = run(c15, I, R3, f"{w}/C3", {"TT_STOPREL": "3,0"})
    out["C3_repeated_stop"] = {"thrice_vs_once_max_abs_diff": float(np.max(np.abs(r3["C3_thrice"] - r3["C3_once"]))),
                               "twice_vs_once_max_abs_diff": float(np.max(np.abs(r3["C3_twice_same_block"] - r3["C3_once"]))),
                               "stop_releases": {k: v[4] for k, v in st3.items()}}
    # C4: STOP then PLAY after d samples, and PLAY over a playing song (restart): the new playback is untouched
    R4 = []
    for d in (0, 1, 48, 240, 960):
        R4.append(f"render C4_stopplay_{d} CLEAN -1 -1 0 125 6 2 1.2 p:0:0:1:-1 p:0:1:4:-1 s:{s0} y:{s0 + d}")
    R4.append(f"render C4_restart CLEAN -1 -1 0 125 6 2 1.2 p:0:0:1:-1 p:0:1:4:-1 y:{s0}")
    a4 = run(c15, I, R4, f"{w}/C4_off")[0]
    b4, st4 = run(c15, I, R4, f"{w}/C4_on", {"TT_STOPREL": "3,0"})
    c4 = {}
    for n in a4:
        d = b4[n] - a4[n]
        c4[n] = {"max_abs_diff_after_release": float(np.max(np.abs(d[s0 + 145:]))),
                 "release_peak": float(np.max(np.abs(d[s0: s0 + 145]))), "identical_before": bool(np.array_equal(a4[n][:s0], b4[n][:s0])),
                 "stop_releases": st4[n][4]}
    out["C4_stop_play_restart"] = c4
    # C5: project replacement 1 ms after a retrigger left a tail sounding (tail study on, as checkpoint 6 runs it)
    nloop = 2 * LINE + 48
    R5 = [f"render C5_replace CLEAN -1 -1 0 125 6 1 0.6 p:0:0:1:-1 p:1:0:1:-1 n:{LINE + 48}:5",
          f"render C5_replace_400 CLEAN -1 -1 0 125 6 1 0.6 p:0:0:1:-1 p:1:0:1:-1 n:{LINE + 2400}:5"]
    c5 = {}
    for label, binary, env in (("cp6_tail_2ms", cp6, {"TT_TAIL": "2,1"}), ("c15_tail_2ms", c15, {"TT_TAIL": "2,1"}),
                               ("cp6_tail_400ms", cp6, {"TT_TAIL": "400,1"}), ("c15_tail_400ms", c15, {"TT_TAIL": "400,1"}),
                               ("c15_tail_2ms_stop3ms", c15, {"TT_TAIL": "2,1", "TT_STOPREL": "3,0"}), ("off", c15, {})):
        r5 = run(binary, I, R5, f"{w}/C5_{label}", env)[0]
        row = {}
        for n, at in (("C5_replace", LINE + 48), ("C5_replace_400", LINE + 2400)):
            x = r5[n][at:]
            spec = np.abs(np.fft.rfft(x[:4800] * np.hanning(4800))) if len(x) >= 4800 else None
            f = np.fft.rfftfreq(4800, 1 / SR)
            k1 = float(spec[(f > 900) & (f < 1100)].sum() / max(spec.sum(), 1e-30)) if spec is not None and spec.sum() > 0 else 0.0
            row[n] = {"energy_after_replacement_re_note_db": db(float(np.sum(x ** 2)), level(r5[n][:at])),
                      "max_abs_after": float(np.max(np.abs(x))), "share_of_new_song_1kHz": k1}
        c5[label] = row
    out["C5_project_replacement"] = c5
    # C6: heritage models: STOP study on without the heritage switch is bit-identical to today
    R6 = [f"render C6_{mo} {mo} -1 -1 0 125 6 1 0.8 p:0:0:1:-1 s:{s0}" for mo in ("A500", "A1200", "A4000", "S950", "S1000")]
    a6 = run(c15, I, R6, f"{w}/C6_off")[0]
    b6 = run(c15, I, R6, f"{w}/C6_on", {"TT_STOPREL": "3,0"})[0]
    h6 = run(c15, I, R6, f"{w}/C6_her", {"TT_STOPREL": "3,1"})[0]
    out["C6_heritage"] = {n: {"study_on_heritage_off_identical": bool(np.array_equal(a6[n], b6[n])),
                              "heritage_on_changed": not bool(np.array_equal(a6[n], h6[n]))} for n in a6}
    # C7: STOP with every track's tail busy (400 ms creative fades, 16 tracks retriggered every tick)
    ev = " ".join(f"q:{ln}:{tr}:{1 + tr % 4}:0:00:37" for ln in range(0, 6) for tr in range(16))
    R7 = [f"render C7_16tracks CLEAN -1 -1 0 125 1 16 1.2 {ev} s:{2 * 960 + 500}"]
    c7 = {}
    for label, binary in (("cp6", cp6), ("c15", c15)):
        env = {"TT_TAIL": "400,1"}
        if label == "c15":
            env["TT_STOPREL"] = "3,0"
        _, st7 = run(binary, I, R7, f"{w}/C7_{label}", env)
        c7[label] = dict(zip(("stolen", "cut", "shortened", "guards", "stops", "quick_peak", "tail_peak"), st7["C7_16tracks"]))
    out["C7_stop_saturation"] = c7
    # C8: STOP during a long creative fade (a 400 ms tail running): without the study the tail plays on for up to 400 ms
    # after STOP; with it, the tail finishes within the release from the gain it has
    R8 = [f"render C8_long CLEAN -1 -1 0 125 6 1 0.8 p:0:0:1:-1 p:1:0:1:-1 s:{LINE + 2240}"]
    c8 = {}
    for label, env in (("tail400_only", {"TT_TAIL": "400,1"}), ("tail400_stop3", {"TT_TAIL": "400,1", "TT_STOPREL": "3,0"})):
        x = run(c15, I, R8, f"{w}/C8_{label}", env)[0]["C8_long"]
        s8 = LINE + 2240
        c8[label] = {"max_abs_after_stop_plus_4ms": float(np.max(np.abs(x[s8 + 200:]))),
                     "largest_step_after_stop": float(np.max(np.abs(np.diff(x[s8 - 2: s8 + 200])))),
                     "largest_step_300_before": float(np.max(np.abs(np.diff(x[s8 - 300: s8]))))}
    out["C8_stop_long_fade"] = c8
    return out


# ---------------------------------------------------------------------------------------------------------------- D
def part_d(c15, cc0, w):
    """Round 14's measures (pb008_r14_guard.metrics: click excess above 2 kHz beyond the sound carrying on, re the
    note) on checkpoint 6's own guard with the round 15 options, for the cases round 14 left open."""
    sys.path.insert(0, HERE)
    import pb008_r13_termination as r13t
    import pb008_r14_guard as g14
    out = {}
    # D1: what leaves A500's residue at C-1/C-2 (round 14: -25 to -34 dB): 8-bit data, stepped (band-limited) output,
    # or the model's output stage? The same crest-ending sub through each variant, guard 1 and 2 ms
    m = r13t.materials(cc0)
    data, cont = m["sub_end_pos_crest"]
    os.makedirs(w + "/matD", exist_ok=True)
    s16(data).tofile(w + "/matD/d.s16")
    s16(cont).tofile(w + "/matD/c.s16")
    I = [f"inst 1 {w}/matD/d.s16 {SR}", f"inst 2 {w}/matD/c.s16 {SR}"]
    variants = {"CLEAN_stepped": ("CLEAN", -1, None), "A500_8bit_stepped": ("A500", -1, None), "A500_16bit_stepped": ("A500", 0, None),
                "A500_8bit_linear": ("A500", -1, "0"), "A500_16bit_linear": ("A500", 0, "0"), "A1200_8bit_stepped": ("A1200", -1, None),
                "A4000_8bit_stepped": ("A4000", -1, None)}
    d1 = {}
    for vn, (model, eight, zoh) in variants.items():
        R = []
        for note in (13, 25, 37):
            R.append(f"render D1d_{note} {model} {eight} -1 0 125 6 1 3.0 p:0:0:1:-1:{note}")
            R.append(f"render D1c_{note} {model} {eight} -1 0 125 6 1 3.0 p:0:0:2:-1:{note}")
        rr = {}
        for g in ("off", "1", "2"):
            env = {} if g == "off" else {"TT_GUARD6": f"{g},1", "TT_GUARDOPT": "0,1"}
            if zoh is not None:
                env["TT_ZOH"] = zoh
            rr[g] = run(c15, I, R, f"{w}/D1_{vn}_{g}", env)[0]
        row = {}
        for note in (13, 25, 37):
            x0, xc = rr["off"][f"D1d_{note}"], rr["off"][f"D1c_{note}"]
            row[f"n{note}"] = {g: g14.metrics(rr[g][f"D1d_{note}"], x0, xc)["click_excess_re_note_db"] for g in ("off", "1", "2")}
            row[f"n{note}"]["after_end_re_note_db_2ms"] = g14.metrics(rr["2"][f"D1d_{note}"], x0, xc)["after_end_re_note_db"]
        d1[vn] = row
    out["D1_low_notes_by_variant"] = d1
    # D2: very short percussion: decaying noise hits cut at a non-zero value, 1-16 ms long, at C-3 and C-5; the
    # quarter cap (rule 0, checkpoint 6) against no guard under 4 G (rule 1, round 14)
    rng = np.random.default_rng(15)
    D2m = {}
    for L in (1, 2, 4, 8, 16):
        k = int(L * 48)
        x = rng.standard_normal(k + 9600) * np.exp(-np.arange(k + 9600) / (k * 0.6)) * 0.3
        x[:24] *= np.linspace(0, 1, 24)
        D2m[f"hit{L}"], D2m[f"hit{L}c"] = x[:k], x
    names = list(D2m)
    I2 = inst_lines(D2m, w + "/matD2", names)
    R2 = [f"render D2_{nm}_{note} CLEAN -1 -1 0 125 6 1 0.5 p:0:0:{i}:-1:{note}" for i, nm in enumerate(names, 1) for note in (37, 61)]
    base = run(c15, I2, R2, f"{w}/D2_off")[0]
    D2 = {}
    for rule in (0, 1):
        for g in (1, 2):
            r = run(c15, I2, R2, f"{w}/D2_{rule}_{g}", {"TT_GUARD6": f"{g},0", "TT_GUARDOPT": f"0,{rule}"})[0]
            for L in (1, 2, 4, 8, 16):
                for note in (37, 61):
                    inc = 2.0 ** ((note - 37) / 12.0)
                    x, x0, xc = r[f"D2_hit{L}_{note}"], base[f"D2_hit{L}_{note}"], base[f"D2_hit{L}c_{note}"]
                    key = f"{L}ms_at_note{note}"
                    m0 = g14.metrics(x0, x0, xc, 5000.0)
                    D2.setdefault(key, {"played_ms": L / inc, "off": m0["click_excess_re_note_db"], "off_end_step_re_peak_db": m0["end_step_re_peak_db"]})
                    mt = g14.metrics(x, x0, xc, 5000.0)
                    D2[key][f"rule{rule}_G{g}"] = {"click_db": mt["click_excess_re_note_db"], "end_step_re_peak_db": mt["end_step_re_peak_db"],
                                                   "changed_energy_db": mt["changed_energy_db"],
                                                   "guarded": not bool(np.array_equal(x, x0))}
    out["D2_short_percussion"] = D2
    return out


def main(argv):
    cp6, c15, cc0, w, out_json = argv[1:6]
    m = mats(cc0)
    res = {"meta": {"engine_cp6": "Twisted Tracker b3.1/checkpoint-6 (code c4ec656), read only",
                    "candidate": "round15_candidate.diff on a scratch copy of it",
                    "material": "synthetic + Sonic Pi etc/samples @ 33a17f5 (CC0 1.0), local only", "rate": SR}}
    parts = argv[6:] or ["A", "B", "C", "D"]
    if "A" in parts:
        res["A_identity"] = part_a(cp6, c15, m, w)
    if "B" in parts:
        res["B_bursts"] = part_b(cp6, c15, m, w)
    if "C" in parts:
        res["C_stop"] = part_c(cp6, c15, m, w)
    if "D" in parts:
        res["D_guard"] = part_d(c15, cc0, w)
    with open(out_json, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "B_bursts"}, indent=1)[:6000])


if __name__ == "__main__":
    main(sys.argv)
