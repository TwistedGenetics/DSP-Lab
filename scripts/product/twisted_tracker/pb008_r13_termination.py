"""PB-008 round 13 (TASK.md section 3): the end-of-sample guard, through the product's own engine.

Every case is one note rendered alone through the product's Player (read-only checkout; DSP-Lab driver
scenario_render.cpp), 48 kHz, instruments at 48 kHz (C-3 plays at 1 source frame per output sample), unity volume.
The product has no guard. A guard is reproduced by giving the engine a COPY of the sample whose last N played frames
are faded (raised cosine, Player::fadeGain's shape); the original data is never changed. N is either
  source  a fixed number of source frames (1 or 2 ms at the sample's own rate), or
  output  the frames the voice crosses in G ms of OUTPUT time at that pitch: N = G * 48 * 2^((note - 37) / 12), or
  outcap  output time (2 ms), but at most a quarter of the frames the note plays (for very short samples).
At a constant pitch an output-time guard inside the engine and this copy fade the same frames. Two differences are
NOT reproduced and are stated in the report: in an 8- or 12-bit model the engine quantises the faded copy (a guard in
the engine would scale after quantisation), and a pitch that moves during the guard (slides, vibrato).

Guard conditions compared (decided from the sample and the note, as a player could at trigger time):
  always     every one-shot that terminates
  last       |the last played frame| > 0.001 (-60 dBFS)   (round 12's reconstruction)
  window     RMS of the frames the guard would cover > 0.001 (-60 dBFS): "the sound has not died away by its end"
Looped voices never terminate, so no condition applies to them (checked: a looped note still sounds at the end).

Measures:
  end_hf_2k_re_note_db  energy above 2 kHz in a 1024-sample Hann window (-768..+256 around the last non-zero
                        output sample) re the whole energy of the note in the same window length ending 1024 samples
                        earlier ("the click re the note": round 12's measure)
  end_step_re_peak_db   the largest output step in the last 64 samples re the note's peak
  changed_energy_db     energy of (guarded - unguarded) re the note's whole energy: how much of the sound the guard
                        alters (-inf: unchanged)
  played_samples        non-zero output samples (a premature stop would show)

Usage: pb008_r13_termination.py <scenario_render> <real sample dir> <work dir> <out json>
"""
from __future__ import annotations
import json, os, subprocess, sys
import numpy as np

SR = 48000
WIN = np.hanning(1024)
NOTES = [13, 25, 37, 49, 61]                    # C-1 .. C-5: -24 .. +24 semitones
MODES = {"CLEAN_blep": ("CLEAN", 0, None), "CLEAN_linear": ("CLEAN", 0, "0"), "S950_stepped12": ("S950", -1, None),
         "S1000_linear": ("S1000", -1, None), "A500_blep8": ("A500", 1, None)}


def rc_fade(n):
    """Player::fadeGain raised cosine over n frames, 1 -> just above 0 (the frame after the last is silence)."""
    x = (n - np.arange(n)) / n
    return 0.5 - 0.5 * np.cos(np.pi * x)


EXT = 4800                                      # frames of natural continuation in each reference


def materials(real_dir):
    """name -> (data, continued): continued is the same sound carrying on EXT frames past where data ends (before
    where it starts, for the reverse case), or None for a real sample that has died away by its end."""
    def ending(f, n, phase_end, amp=0.5):
        k = np.arange(n + EXT) - (n - 1)        # the last frame of data has cos phase phase_end
        full = amp * np.cos(2 * np.pi * f * k / SR + phase_end)
        return full[:n], full
    m = {}
    n = int(0.6 * SR)
    m["sub_end_pos_crest"] = ending(55, n, 0.0)
    m["sub_end_neg_crest"] = ending(55, n, np.pi)
    m["sub_end_zero"] = ending(55, n, -np.pi / 2)
    k = np.arange(-EXT, n)
    full = 0.5 * np.cos(2 * np.pi * 55 * k / SR)                    # FIRST frame of data +0.5
    m["sub_start_crest"] = (full[EXT:], full)
    m["tone1k_end_zero_steep"] = ending(1000, int(0.3 * SR), -np.pi / 2)
    m["tone1k_end_near_zero"] = ending(1000, int(0.3 * SR), -np.pi / 2 + 0.04)
    for ms in (1, 3, 10):
        m[f"short_{ms}ms_end_crest"] = ending(1000, 48 * ms, 0.0)
    for nm in ("bd_808", "drum_snare_hard", "drum_cymbal_open", "bass_dnb_f", "loop_breakbeat"):
        x = np.fromfile(os.path.join(real_dir, nm + ".f32"), dtype="<f4").astype(np.float64)
        x = 0.5 * x / np.max(np.abs(x))
        m["real_" + nm] = (x, x if nm == "loop_breakbeat" else None)
    return m


def s16(x):
    return np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")


def cases(m):
    """(name, material, inst options, note command, played range (lo, hi) in frames, reverse)"""
    out = []
    for name in m:
        if name in ("real_loop_breakbeat", "sub_start_crest"):
            continue
        out.append((name, name, {}, None, (0, m[name][0].size), False))
    # START / END: the break with END placed inside a hit (mid-sound), START at 0.25 s
    end = int(0.62 * SR)
    out.append(("break_END_mid_sound", "real_loop_breakbeat", {"start": int(0.25 * SR), "end": end}, None, (int(0.25 * SR), end), False))
    # reverse: plays from the end back to the start; this sub BEGINS at a crest, so reversed it ENDS at a crest
    out.append(("sub_reverse_ends_at_crest", "sub_start_crest", {}, ("U", 0x01), (0, m["sub_start_crest"][0].size), True))
    # a looped sub (loop over 4 periods at its end): never terminates
    n = m["sub_end_zero"][0].size
    out.append(("sub_looped", "sub_end_zero", {"loop": (n - 1 - 873 * 4, 873 * 4)}, None, None, False))
    return out


def run(binary, inst_lines, renders, d, zoh=None):
    os.makedirs(d, exist_ok=True)
    open(d + "/s.txt", "w").write("\n".join(inst_lines + renders) + "\n")
    env = {**os.environ, "TT_RAW": "1", "TT_LINES": "64"}
    env.pop("TT_TAIL", None); env.pop("TT_ZOH", None)
    if zoh is not None:
        env["TT_ZOH"] = zoh
    subprocess.run([binary, d + "/s.txt", d, str(SR)], check=True, env=env)


def hf(x, t, fmin):
    a = t - 768
    seg = np.zeros(1024)
    lo, hi = max(a, 0), min(a + 1024, x.size)
    seg[lo - a: hi - a] = x[lo: hi]
    X = np.abs(np.fft.rfft(seg * WIN)) ** 2
    return float(X[np.fft.rfftfreq(1024, 1 / SR) >= fmin].sum())


def db(a, b):
    return float(10 * np.log10(max(a, 1e-30) / max(b, 1e-30)))


def note_level(x):
    """energy of the loudest 1024-sample window of the note (hop 256)"""
    e = np.convolve(x * x, np.ones(1024), "valid")[::256] if x.size >= 1024 else np.array([np.sum(x * x)])
    return float(np.max(e))


def measure(x, te, xc=None, fmin=2000.0):
    """te: the output sample of the note's last played frame. xc: the render of the sound carrying on. fmin: the
    band's lower edge (above the sound's own content where it is known, so its own energy is not counted)."""
    lvl = note_level(x)
    r = {"end_sample": int(te),
         "end_step_re_peak_db": float(20 * np.log10(max(np.max(np.abs(np.diff(x[max(te - 64, 0): te + 64]))), 1e-12) / np.max(np.abs(x))))}
    if xc is not None:
        r["click_excess_re_note_db"] = db(max(hf(x, te, fmin) - hf(xc, te, fmin), 1e-30), lvl)
        r["band_hz"] = fmin
    return r


def guard_frames(kind, G, note):
    inc = 2.0 ** ((note - 37) / 12.0)
    return max(1, int(round(G * 48 * (inc if kind in ("output", "outcap") else 1.0))))


def apply_guard(x, rng, reverse, n):
    y = x.copy()
    lo, hi = rng
    n = min(n, hi - lo)
    if reverse:
        y[lo: lo + n] = x[lo: lo + n] * rc_fade(n)[::-1]
    else:
        y[hi - n: hi] = x[hi - n: hi] * rc_fade(n)
    return y


def conditions(x, rng, reverse, n, inc=1.0):
    """last: |last frame| > 0.001; window: RMS over the guard's frames > 0.001; edge: |last frame| > 0.001 OR the
    last step per OUTPUT sample (frame step x increment) > 0.01 - the value or the slope the ending cuts."""
    lo, hi = rng
    last, prev = (x[lo], x[lo + 1]) if reverse else (x[hi - 1], x[hi - 2])
    seg = x[lo: lo + n] if reverse else x[hi - n: hi]
    return {"always": True, "last": bool(abs(last) > 0.001), "window": bool(np.sqrt(np.mean(seg ** 2)) > 0.001),
            "edge": bool(abs(last) > 0.001 or abs(last - prev) * inc > 0.01)}


def main(binary, real_dir, work, out_json):
    m = materials(real_dir)
    C = cases(m)
    guards = [("none", 0.0), ("cont", 0.0)] + [(k, G) for k in ("source", "output") for G in (1.0, 2.0)] + [("outcap", 2.0)]
    rows = []
    for mk, (model, eight, zoh) in MODES.items():
        inst, renders, meta = [], [], []
        idx = 0
        for (cname, mat, opts, cmd, rng, rev) in C:
            data, cont = m[mat]
            for note in NOTES:
                for gk, G in guards:
                    if (rng is None and gk != "none") or (gk == "cont" and cont is None):
                        continue
                    n = guard_frames(gk, G, note) if gk in ("source", "output", "outcap") else 0
                    if gk == "outcap":                     # output time, at most a quarter of the frames played
                        n = max(1, min(n, (rng[1] - rng[0]) // 4))
                    y = cont if gk == "cont" else (apply_guard(data, rng, rev, n) if n else data)
                    idx += 1
                    path = f"{work}/{mk}_{idx}.s16"
                    s16(y).tofile(path)
                    extra = ""
                    if "start" in opts:
                        extra += f" start={opts['start']} end={opts['end'] + (EXT if gk == 'cont' else 0)}"
                    if "loop" in opts:
                        extra += f" loop={opts['loop'][0]}:{opts['loop'][1]}"
                    k = len(inst) + 1                      # (instrument numbers 1..60 within each batch: a song has 63)
                    inst.append(f"inst {k} {path} {SR}{extra}")
                    ev = f"q:0:0:{k}:{cmd[0]}:{cmd[1]:x}:{note}" if cmd else f"p:0:0:{k}:-1:{note}"
                    secs = min(8.0, 0.25 + (rng[1] - rng[0] if rng else SR) / SR / 2.0 ** ((note - 37) / 12) + 0.2)
                    renders.append(f"render r{idx} {model} {eight} -1 0 125 6 1 {secs:.3f} {ev}")
                    cond = conditions(data, rng, rev, max(n, 1), 2.0 ** ((note - 37) / 12)) if rng else {}
                    meta.append((mk, idx, cname, note, gk, G, n, cond, (rng[1] - rng[0]) if rng else None, f"{work}/{mk}_{idx}"))
                    if len(inst) == 60:
                        run(binary, inst, renders, f"{work}/{mk}_{idx}", zoh); fix_dirs(meta, f"{work}/{mk}_{idx}"); rows += meta; inst, renders, meta = [], [], []
        if inst:
            run(binary, inst, renders, f"{work}/{mk}_{idx}", zoh); fix_dirs(meta, f"{work}/{mk}_{idx}"); rows += meta
    files = {(r[0], r[2], r[3], r[4], r[5]): f"{r[9]}/r{r[1]}.f32" for r in rows}
    out = []
    for (mk, idx, cname, note, gk, G, n, cond, played, d) in rows:
        if gk == "cont":
            continue
        x = np.fromfile(f"{d}/r{idx}.f32", dtype="<f4").astype(np.float64)
        r = {"mode": mk, "case": cname, "note": note, "guard": gk, "G_ms": G, "frames": n, "cond": cond,
             "still_sounding_at_end": bool(np.max(np.abs(x[-480:])) > 1e-4)}
        nz = np.nonzero(np.abs(x) > 1e-7)[0]
        if played is not None and nz.size:
            r["expected_out_samples"] = played / 2.0 ** ((note - 37) / 12.0)
            # band-limited-step models output every level change 29 samples late (measured: a 9600-frame note at
            # C-3 spans 9658 non-zero samples in CLEAN_blep, from sample 0)
            H = 29 if "blep" in mk else 0
            te = int(nz[0] + H + round(r["expected_out_samples"])) - 1
            cf = files.get((mk, cname, note, "cont", 0.0))
            xc = np.fromfile(cf, dtype="<f4").astype(np.float64) if cf else None
            f0 = 55.0 if cname.startswith("sub") else 1000.0 if (cname.startswith("tone") or cname.startswith("short")) else 0.0
            r.update(measure(x, te, xc, max(2000.0, 4 * f0 * 2.0 ** ((note - 37) / 12.0))))
            if gk != "none":
                ref = np.fromfile(files[(mk, cname, note, "none", 0.0)], dtype="<f4").astype(np.float64)
                r["changed_energy_db"] = db(float(np.sum((x - ref) ** 2)), float(np.sum(ref ** 2)))
        out.append({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    json.dump({"notes": NOTES, "modes": list(MODES), "rows": out}, open(out_json, "w"), indent=0)
    print(len(out), "rows")


def fix_dirs(meta, d):
    for j, t in enumerate(meta):
        meta[j] = t[:9] + (d,)


if __name__ == "__main__":
    main(*sys.argv[1:5])
