"""PB-008 round 13 (TASK.md section 2): can ONE fixed release length serve representative material, or does the
release need a conditional length?

DSP-Lab reconstruction, independent of the product's code. Each event is the old sound carrying on past the cut,
multiplied by the release gain (raised cosine, Player::fadeGain's formula, written out here), plus the incoming sound
from the cut sample on. Product test 06 (section 4) found the product's own tail within -0.6 to +2.5 dB of this
reconstruction; `pb008_r13_product_check.py` re-checks it on the real material below with the product engine.
The incoming sound is never touched: no fade-in, no limiting, no timing change.

Material (all at 48 kHz, mono):
  real   CC0 samples bundled with Sonic Pi (freesound uploads, licence CC0 1.0 per Sonic Pi's LICENSE.md), decoded with
         ffmpeg to float32. Used locally, NEVER committed; their SHA-256 are recorded in the output. Each is scaled
         to a peak of 0.5 (study material, not output normalisation).
  synth  pure sines at 41, 55, 110 and 220 Hz (the product's own checkpoint-4 cases) and round 12's synthetic
         SUB, REESE, K808 and CYM (pb008_material.py).

Old sounds (the sound that is cut) by class; incoming sounds: kick, snare, hat, the same sound retriggered, the next
slice of the same break, and nothing (note-off). Cut points: 12 per old sound spread over its body (deterministic
jitter, seed 13); breaks: each detected onset ("slice point") and a point inside each slice ("mid-sound").

Measures per event (window -256..+768 samples around the cut, Hann, as round 12):
  step_ratio            largest sample step from 2 before to 300 after the cut, re the same span with no cut
  heard_hf_db_5000      energy above 5 kHz re the same with no cut (the round-12 provisional criterion: <= +3 dB)
  added_hf_re_music_db_5000  energy above 5 kHz that the event adds, re the whole energy with no cut
  edge_excess_db        the product's checkpoint-4 measure (Tests/VoiceReplaceStudy.cpp clickDb): mean squared second
                        difference of the old sound's ending over 6 ms from the cut, minus the same of the old sound
                        simply carrying on
  peak_re_today_db      sample peak in the 10 ms from the cut re today's hard cut (incoming sounds only)
  peak_re_louder_db     the same re the louder of the two sounds alone (old: 10 ms before; new: 10 ms after)
  level2ms_re_today_db  RMS over the first 2 ms re today's
  f_est_hz              the old sound's zero-crossing rate over the 20 ms before the cut, /2 (what a player could know)
Provisional pass (round 12, NOT validated by listening): step_ratio <= 2 and heard_hf_db_5000 <= +3 dB.

Rules compared: fixed lengths; "pitch2" (0.5 ms if f_est > 200 Hz, else 2 ms: the product session's suggestion);
"pitchk" (0.1 of the old sound's period, clamped to 0.5..3 ms); "gate2" (hard cut if the old sound's last 2 ms are below
-60 dBFS RMS, else 2 ms: a cost gate, not a sound rule).

Usage: pb008_r13_release.py <real sample dir with *.f32> <out json>
"""
from __future__ import annotations
import hashlib, json, os, sys
import numpy as np
from scipy.signal import resample_poly

SR = 48000
WIN = np.hanning(1024)
PRE = 4800                      # the cut sits here in every event buffer
POST = 2400
LENGTHS = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0]

REAL = {  # name -> (class, role)
    "bass_dnb_f": ("bass", "old"), "bass_hard_c": ("bass", "old"), "bass_voxy_c": ("bass", "old"),
    "bd_808": ("long_kick", "old"), "bd_boom": ("long_kick", "old"),
    "drum_cymbal_open": ("cymbal", "old"), "ride_tri": ("cymbal", "old"), "ride_via": ("cymbal", "old"),
    "drum_snare_hard": ("snare", "both"), "bd_fat": ("kick", "new"), "drum_cymbal_closed": ("hat", "new"),
    "loop_breakbeat": ("break", "loop"), "loop_compus": ("break", "loop"), "loop_mika": ("break", "loop"),
    "loop_garzul": ("break", "loop"),
}


def gain(L):
    """Player::fadeGain, raised cosine: sample j of n gets 0.5 - 0.5 cos(pi (n - j) / n)."""
    n = int(round(SR * L / 1000.0))
    if n <= 0:
        return np.zeros(0)
    x = (n - np.arange(n)) / n
    return 0.5 - 0.5 * np.cos(np.pi * x)


def hf(x, t, fmin):
    a = t - 256
    seg = np.zeros(1024)
    lo, hi = max(a, 0), min(a + 1024, x.size)
    seg[lo - a: hi - a] = x[lo: hi]
    X = np.abs(np.fft.rfft(seg * WIN)) ** 2
    return float(X[np.fft.rfftfreq(1024, 1 / SR) >= fmin].sum())


def db(a, b):
    return float(10 * np.log10(max(a, 1e-30) / max(b, 1e-30)))


def click_db(v, a, b):
    d = v[a: b] - 2 * v[a - 1: b - 1] + v[a - 2: b - 2]
    return 10 * np.log10(np.mean(d * d) + 1e-20)


def load_real(d):
    mats, hashes = {}, {}
    for n in REAL:
        x = np.fromfile(os.path.join(d, n + ".f32"), dtype="<f4").astype(np.float64)
        mats[n] = 0.5 * x / np.max(np.abs(x))
        flac = os.path.join(d, "..", "sonic-pi", "etc", "samples", n + ".flac")
        if os.path.exists(flac):
            hashes[n] = hashlib.sha256(open(flac, "rb").read()).hexdigest()
    return mats, hashes


def load_synth():
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    from pb008_material import RATE, materials
    m = materials()
    out = {}
    for n in ("SUB", "REESE", "K808", "CYM"):
        x = resample_poly(m[n].astype(np.float64) / 32768.0, SR, RATE)
        out["synth_" + n] = 0.5 * x / np.max(np.abs(x))
    t = np.arange(SR) / SR
    for f in (41, 55, 110, 220):
        out[f"sine_{f}"] = 0.5 * np.sin(2 * np.pi * f * t)
    return out


def onsets(x):
    """Slice points of a break: 5 ms frames of the high-passed signal, a rise of 9 dB over the frame 15 ms before,
    at least 70 ms apart; each placed at the first sample above 10 % of the frame's peak."""
    h = np.diff(x, prepend=0.0)
    fr = 240
    e = np.array([np.sum(h[i: i + fr] ** 2) for i in range(0, h.size - fr, fr)]) + 1e-12
    out, last = [], -10 ** 9
    for k in range(3, e.size):
        if 10 * np.log10(e[k] / e[k - 3]) > 9 and e[k] > 1e-3 * e.max() and k * fr - last > int(0.07 * SR):
            seg = np.abs(x[k * fr - fr: k * fr + fr])
            j = int(np.argmax(seg > 0.1 * seg.max())) + k * fr - fr
            out.append(j); last = j
    return out


def build_events(real, synth):
    rng = np.random.default_rng(13)
    olds = {n: (c, real[n]) for n, (c, r) in REAL.items() if r in ("old", "both")}
    for n, x in synth.items():
        c = {"synth_SUB": "sub", "synth_REESE": "bass", "synth_K808": "long_kick", "synth_CYM": "cymbal",
             "sine_41": "sub", "sine_55": "sub", "sine_110": "bass", "sine_220": "bass"}[n]
        olds[n] = (c, x)
    news = {"kick": real["bd_fat"], "snare": real["drum_snare_hard"], "hat": real["drum_cymbal_closed"]}
    ev = []
    for n, (c, x) in olds.items():
        lo, hi = int(0.03 * SR), min(x.size - POST - 1, int(0.5 * SR))
        cuts = np.linspace(lo, hi, 12) + rng.uniform(-0.4, 0.4, 12) * (hi - lo) / 12
        for tc in cuts.astype(int):
            for inc in ("kick", "snare", "hat", "self", "off"):
                new = x if inc == "self" else news.get(inc)
                ev.append((n, c, "body", inc, x, int(tc), new))
    for n, (c, r) in REAL.items():
        if r != "loop":
            continue
        x = real[n]; on = onsets(x)
        for k in range(len(on) - 1):
            a, b = on[k], on[k + 1]
            old = x[a:]
            nxt = x[on[(k + 2) % len(on)]:]
            if b - a > POST:
                ev.append((n, "break", "slice_point", "next_slice", old, b - a, nxt))
            mid = int((b - a) * rng.uniform(0.3, 0.8))
            if mid > 400 and old.size > mid + POST:
                ev.append((n, "break", "mid_sound", "next_slice", old, mid, nxt))
    return ev


def place(old, tc, new):
    """Event buffers: the old sound carrying on (cut at PRE) and the incoming sound from PRE."""
    o = np.zeros(PRE + POST)
    a = tc - PRE
    src = old[max(a, 0): tc + POST]
    o[max(-a, 0): max(-a, 0) + src.size] = src
    i = np.zeros(PRE + POST)
    if new is not None:
        s = new[:POST]; i[PRE: PRE + s.size] = s
    return o, i


def measure(o, i, L, today=None):
    w = gain(L)
    end = o.copy(); end[PRE:] = 0.0; end[PRE: PRE + w.size] = o[PRE: PRE + w.size] * w
    x = end + i
    ref = o + i
    te = PRE
    span = slice(te - 2, te + 300)
    r = {"step_ratio": float(np.max(np.abs(np.diff(x[span]))) / max(np.max(np.abs(np.diff(ref[span]))), 1e-12))}
    tot = float(np.sum((ref[te - 256: te + 768] * WIN) ** 2))
    r["heard_hf_db_5000"] = db(hf(x, te, 5000), hf(ref, te, 5000))
    r["added_hf_re_music_db_5000"] = db(max(hf(x, te, 5000) - hf(ref, te, 5000), 1e-30), tot)
    r["edge_excess_db"] = float(click_db(end, te - 2, te + 288) - click_db(o, te - 2, te + 288))
    if np.any(i):
        tdy = today if today is not None else x
        p = np.max(np.abs(x[te: te + 480]))
        r["peak_re_today_db"] = float(20 * np.log10(p / max(np.max(np.abs(tdy[te: te + 480])), 1e-12)))
        louder = max(np.max(np.abs(o[te - 480: te])), np.max(np.abs(i[te: te + 480])))
        r["peak_re_louder_db"] = float(20 * np.log10(p / max(louder, 1e-12)))
        r["level2ms_re_today_db"] = float(10 * np.log10(np.mean(x[te: te + 96] ** 2) / max(np.mean(tdy[te: te + 96] ** 2), 1e-20)))
    r["pass"] = bool(r["step_ratio"] <= 2.0 and r["heard_hf_db_5000"] <= 3.0)
    return r, x


def f_est(o):
    seg = o[PRE - 960: PRE]
    zc = np.count_nonzero(np.signbit(seg[1:]) != np.signbit(seg[:-1]))
    return zc / 2 / 0.02


def rules(fe, o):
    loud = np.sqrt(np.mean(o[PRE - 96: PRE] ** 2))
    return {"pitch2": 0.5 if fe > 200 else 2.0,
            "pitchk": float(np.clip(0.1 * 1000.0 / max(fe, 1.0), 0.5, 3.0)),
            "gate2": 0.0 if loud < 1e-3 else 2.0}


def summarise(rows, key):
    out = {}
    for r in rows:
        out.setdefault(r[key], []).append(r)
    res = {}
    for k, rs in sorted(out.items()):
        def stat(m, f):
            v = [x[m] for x in rs if m in x]
            return round(float(f(v)), 2) if v else None
        res[k] = {"n": len(rs), "pass": sum(x["pass"] for x in rs),
                  "added_hf_5k_worst": stat("added_hf_re_music_db_5000", np.max),
                  "added_hf_5k_median": stat("added_hf_re_music_db_5000", np.median),
                  "heard_hf_5k_worst": stat("heard_hf_db_5000", np.max),
                  "edge_excess_worst": stat("edge_excess_db", np.max),
                  "edge_excess_median": stat("edge_excess_db", np.median),
                  "peak_re_today_worst": stat("peak_re_today_db", np.max),
                  "peak_re_today_median": stat("peak_re_today_db", np.median),
                  "peak_re_louder_worst": stat("peak_re_louder_db", np.max),
                  "level2ms_re_today_worst": stat("level2ms_re_today_db", np.max),
                  "peak_rise_over_1db": sum(1 for x in rs if x.get("peak_re_today_db", 0) > 1.0),
                  "peak_rise_over_3db": sum(1 for x in rs if x.get("peak_re_today_db", 0) > 3.0)}
    return res


def main(real_dir, out_json):
    real, hashes = load_real(real_dir)
    synth = load_synth()
    events = build_events(real, synth)
    rows = []
    for (n, c, where, inc, old, tc, new) in events:
        o, i = place(old, tc, new)
        fe = f_est(o)
        today, xt = measure(o, i, 0.0)
        choices = {f"fixed_{L:g}ms": L for L in LENGTHS}
        choices.update(rules(fe, o))
        cache = {}
        for rule, L in choices.items():
            if L not in cache:
                cache[L] = measure(o, i, L, xt)[0]
            r = dict(cache[L])
            r.update({"old": n, "class": c, "where": where, "incoming": inc, "cut_s": round(tc / SR, 4), "rule": rule,
                      "L_ms": round(L, 3), "f_est_hz": round(fe, 1)})
            rows.append(r)
    by_rule = summarise(rows, "rule")
    by_class = {}
    for r in rows:
        r["class_inc_rule"] = f"{r['class']}|{r['incoming']}|{r['rule']}"
    by_class = summarise(rows, "class_inc_rule")
    for r in rows:
        r.pop("class_inc_rule")
    json.dump({"events": len(events), "sample_sha256": hashes, "lengths_ms": LENGTHS, "by_rule": by_rule,
               "by_class_incoming_rule": by_class,
               "rows": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]},
              open(out_json, "w"), indent=0)
    print(f"{len(events)} events, {len(rows)} rows")
    for k, v in by_rule.items():
        print(f"{k:12s} pass {v['pass']:4d}/{v['n']}  addedHF5k worst {v['added_hf_5k_worst']}  edge worst {v['edge_excess_worst']}"
              f"  peak>1dB {v['peak_rise_over_1db']}  >3dB {v['peak_rise_over_3db']}  peak worst {v['peak_re_today_worst']}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
