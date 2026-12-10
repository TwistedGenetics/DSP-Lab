"""PB-008 round 14 (TASK.md section 2): the short "flam" at a slice point.

Round 13 (product test 07, section 2) found that at a breakbeat slice point the release also carries the first
milliseconds of the old loop's NEXT hit, which starts there. This script measures that carried onset and asks when it
can arise in the product at all.

When it can arise (product source, read only, b3.1/checkpoint-5 ea44c8c, Player.cpp lines 593-603, 932-957, 1108-1112):
  * A slice note (SLICE TO KEYS or Sxx) plays its region [slice start, next slice point) and stops there, unless
    PLAY THRU is on. With PLAY THRU off, a voice retriggered at the next slice point has already ended, so no release
    carries the next hit (checked on the product engine by `--engine`, below).
  * With PLAY THRU on, a 9xx offset, or a whole loop retriggered at a hit, the old voice is still sounding the next
    hit when the new note arrives: that is the case measured here.

Placement of the slice points matters, so both are measured:
  r13      DSP-Lab's round 13 detector (pb008_r13_release.onsets): the first sample above 10 % of the frame's peak,
           i.e. slightly INSIDE the attack;
  product  the product's own prv::detectSlices (Slicer.cpp, sensitivity 0.5, at most 64 - the BREAK tools' setting),
           run through the DSP-Lab driver slicer_points.cpp: the start of the loudness rise, then back to the zero
           crossing before it, i.e. slightly BEFORE the attack.

Events (DSP-Lab reconstruction, as round 13; the incoming sound is never touched): the loop from slice k playing on,
cut at slice k+1, released over L ms (raised cosine, Player::fadeGain's formula), plus the incoming sound:
  same   slice k+1 itself: the break played in order;
  other  slice k+2: a different hit replaces the next one (a re-chop);
  off    nothing (a note-off at the slice point).

Measures:
  att_old_ms     where the old loop's next hit reaches 10 % of its 20 ms peak, after the cut (ms)
  g_att_db       the release gain at that instant (dB; -120 when the release is over by then)
  carried_db     energy of the carried old sound over the release, re the incoming sound's first 10 ms (same, other)
                 or re the old sound's last 10 ms before the cut (off)
  async_ms       att_old_ms minus the incoming hit's own att (other): > 0 the carried onset comes after the new one
  peak_re_today_db  sample peak in the 10 ms from the cut re the hard cut (same, other)
  added_hf_re_cut_db  (off) energy above 5 kHz in the 10 ms from the cut, re the old sound's last 10 ms before the cut,
                 minus the same for the hard cut: what the release adds to a note-off
Nothing here says what is audible: the assistant cannot listen.

Usage: pb008_r14_flam.py <CC0 dir with *.f32> <slicer_points binary> <out json> [--engine <scenario_render>]
"""
from __future__ import annotations
import json, os, subprocess, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pb008_r13_release as r13  # noqa: E402

SR = r13.SR
LOOPS = ("loop_breakbeat", "loop_compus", "loop_mika", "loop_garzul")
LENGTHS = (0.0, 0.5, 1.0, 2.0, 3.0)
W10 = int(0.010 * SR)
W20 = int(0.020 * SR)


def product_slices(x, slicer):
    s16 = np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")
    with tempfile.NamedTemporaryFile(suffix=".s16", delete=False) as f:
        f.write(s16.tobytes()); path = f.name
    try:
        out = subprocess.run([slicer, path, str(SR), "0.5", "64"], check=True, capture_output=True, text=True).stdout
    finally:
        os.unlink(path)
    return [int(v) for v in out.split()]


def attack(y, pre=None):
    """Onset of the next hit, after the cut: the first sample where the 0.25 ms running peak of |y| exceeds twice
    (+6 dB) its largest value over the 5 ms before the cut (`pre`). None when nothing rises that much within 20 ms.
    Without `pre` (a sound starting from silence): where |y| first reaches 10 % of its 20 ms peak (round 13's rule)."""
    seg = np.abs(y[:W20])
    if seg.size == 0 or seg.max() <= 0:
        return None
    if pre is None:
        return int(np.argmax(seg >= 0.1 * seg.max()))
    k = 12
    env = np.array([seg[max(0, i - k + 1): i + 1].max() for i in range(seg.size)])
    p = np.abs(pre[-240:]); ref = max(np.array([p[max(0, i - k + 1): i + 1].max() for i in range(p.size)]).max(), 1e-6)
    hit = np.flatnonzero(env > 2.0 * ref)
    return int(hit[0]) if hit.size else None


def db(a, b):
    return float(10 * np.log10(max(a, 1e-30) / max(b, 1e-30)))


def hf_energy(y, fmin=5000.0):
    Y = np.abs(np.fft.rfft(y * np.hanning(y.size))) ** 2
    return float(Y[np.fft.rfftfreq(y.size, 1 / SR) >= fmin].sum())


def event(x, a, b, inc, L):
    """old = x[a:] cut at b (PLAY THRU), released over L ms; incoming from b. Returns measures."""
    tc = b - a
    o = x[a: b + W20]
    pre = o[tc - W10: tc]
    after = o[tc: tc + W20]
    w = r13.gain(L)
    carried = np.zeros(W20); carried[: min(w.size, after.size)] = after[: w.size] * w[: after.size]
    new = np.zeros(W20) if inc is None else np.pad(inc[:W20], (0, max(0, W20 - inc[:W20].size)))
    out = carried + new
    today = new
    ao = attack(after, o[:tc])
    r = {"att_old_ms": None if ao is None else ao * 1000.0 / SR}
    if ao is None or ao >= w.size:
        r["g_att_db"] = -120.0
    else:
        r["g_att_db"] = float(20 * np.log10(max(w[ao], 1e-6)))
    e_car = float(np.sum(carried ** 2))
    if inc is not None:
        r["carried_db"] = db(e_car, float(np.sum(new[:W10] ** 2)))
        an = attack(new)
        r["async_ms"] = None if (ao is None or an is None) else (ao - an) * 1000.0 / SR
        r["peak_re_today_db"] = float(20 * np.log10(np.max(np.abs(out[:W10])) / max(np.max(np.abs(today[:W10])), 1e-12)))
    else:
        r["carried_db"] = db(e_car, float(np.sum(pre ** 2)))
        span = np.concatenate([pre, out[:W10]])
        span0 = np.concatenate([pre, np.zeros(W10)])
        r["added_hf_re_cut_db"] = db(max(hf_energy(span) - hf_energy(span0), 1e-30), float(np.sum(pre ** 2)))
    return r


def study(cc0, slicer):
    real, hashes = r13.load_real(cc0)
    rows, points = [], {}
    for n in LOOPS:
        x = real[n]
        for placement, pts in (("r13", r13.onsets(x)), ("product", product_slices(x, slicer))):
            pts = [p for p in pts if p > 0] if placement == "product" else pts
            points[f"{n}/{placement}"] = pts
            for k in range(len(pts) - 2):
                a, b, c = pts[k], pts[k + 1], pts[k + 2]
                if b - a <= r13.POST or b + W20 > x.size:
                    continue
                for kind, inc in (("same", x[b:]), ("other", x[c:]), ("off", None)):
                    for L in LENGTHS:
                        r = event(x, a, b, inc, L)
                        r.update(loop=n, placement=placement, k=k, slice_point=b, incoming=kind, release_ms=L)
                        rows.append(r)
    return rows, points, hashes


def q(v, p):
    v = [u for u in v if u is not None]
    return None if not v else float(np.percentile(v, p))


def summarise(rows):
    out = {}
    for pl in ("r13", "product"):
        for kind in ("same", "other", "off"):
            for L in LENGTHS:
                sel = [r for r in rows if r["placement"] == pl and r["incoming"] == kind and r["release_ms"] == L]
                if not sel:
                    continue
                d = {"n": len(sel)}
                for m in ("att_old_ms", "g_att_db", "carried_db", "async_ms", "peak_re_today_db", "added_hf_re_cut_db"):
                    vals = [r.get(m) for r in sel]
                    if any(v is not None for v in vals):
                        d[m] = {"p10": q(vals, 10), "median": q(vals, 50), "p90": q(vals, 90), "max": q(vals, 100)}
                out[f"{pl}/{kind}/{L}"] = d
    return out


def engine_check(scenario_render, cc0, work):
    """Product engine (read only): a slice note with PLAY THRU off stops at its slice end; with it on, it plays on.
    One loop, slice 2 (index 1) of the product's own points, CLEAN, 48 kHz, played alone."""
    real, _ = r13.load_real(cc0)
    x = real["loop_breakbeat"]
    pts = product_slices(x, os.environ.get("TT_SLICER", ""))
    s16 = np.clip(np.round(x * 32767.0), -32768, 32767).astype("<i2")
    os.makedirs(work, exist_ok=True)
    raw = os.path.join(work, "brk.s16"); s16.tofile(raw)
    sl = ",".join(str(p) for p in pts)
    scen = os.path.join(work, "scen.txt")
    with open(scen, "w") as f:
        f.write(f"inst 1 {raw} 48000 slices={sl} keys=1\n")
        f.write("render region CLEAN -1 -1 0 125 6 1 2.0 p:0:0:1:-1:38\n")
        f.write(f"inst 1 {raw} 48000 slices={sl} keys=1 thru=1\n")
        f.write("render thru CLEAN -1 -1 0 125 6 1 2.0 p:0:0:1:-1:38\n")
    env = dict(os.environ, TT_RAW="1", TT_LINES="256")
    subprocess.run([scenario_render, scen, work], check=True, env=env)
    a, b = pts[1], pts[2]
    res = {"slice": [a, b], "length": b - a}
    for name in ("region", "thru"):
        y = np.fromfile(os.path.join(work, name + ".f32"), dtype="<f4").astype(np.float64)
        nz = np.flatnonzero(np.abs(y) > 0)
        res[name] = {"last_nonzero": int(nz[-1]) if nz.size else None,
                     "energy_after_slice_end_re_slice_db": db(float(np.sum(y[b - a:] ** 2)), float(np.sum(y[: b - a] ** 2)))}
    return res


def main(argv):
    cc0, slicer, out_json = argv[1], argv[2], argv[3]
    rows, points, hashes = study(cc0, slicer)
    res = {"summary": summarise(rows), "slice_points": points, "sample_sha256": hashes,
           "rows_file": os.path.basename(out_json).replace(".json", "_rows.json"),
           "provenance": {"script": "pb008_r14_flam.py", "product": "b3.1/checkpoint-5 ea44c8c (Slicer.cpp, Player.cpp)",
                          "material": "Sonic Pi etc/samples @ 33a17f5 (CC0 1.0), local only"}}
    if "--engine" in argv:
        os.environ["TT_SLICER"] = slicer
        res["engine_check"] = engine_check(argv[argv.index("--engine") + 1], cc0, os.path.join(os.path.dirname(out_json) or ".", "flam_engine"))
    with open(out_json, "w") as f:
        json.dump(res, f, indent=1)
    with open(os.path.join(os.path.dirname(out_json) or ".", res["rows_file"]), "w") as f:
        json.dump(rows, f)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))


# ---- part 2: slices played in order in REGION mode (PLAY THRU off), each new note exactly at the old slice's end ----
# Today the joint is seamless: the old voice stops at its region end and the next slice starts there, so the output is
# the original loop. A release at retrigger never acts (the old voice has already ended). An end-of-sample guard (round
# 13's proposal: raised cosine over the last G ms of output time, at most a quarter of the played length, only when the
# end's value or slope trips the `edge` thresholds) WOULD act on every slice end that trips it, and cut a dip into the
# loop just before each joint. Measured here: how many joints trip `edge`, and the dip, re the original loop.
EDGE_VALUE = 10 ** (-60 / 20)    # |last value| > -60 dBFS
EDGE_STEP = 10 ** (-40 / 20)     # or |last step| > -40 dBFS per sample


def guard_gain(n_played, G):
    n = min(int(round(SR * G / 1000.0)), n_played // 4)
    if n <= 0:
        return np.ones(0)
    j = np.arange(n)
    return 0.5 + 0.5 * np.cos(np.pi * (j + 1) / n)          # falls from ~1 to 0 at the last sample


def inorder(cc0, slicer):
    real, _ = r13.load_real(cc0)
    out = {}
    for G in (1.0, 2.0):
        trips, dips, n_all = [], [], 0
        for name in LOOPS:
            x = real[name]
            pts = [p for p in product_slices(x, slicer) if p > 0]
            pts = [0] + pts
            for a, b in zip(pts[:-1], pts[1:]):
                n_all += 1
                seg = x[a:b]
                last, step = abs(seg[-1]), abs(seg[-1] - seg[-2])
                if not (last > EDGE_VALUE or step > EDGE_STEP):
                    continue
                g = guard_gain(seg.size, G)
                tail = seg[-g.size:]
                e0 = float(np.sum(tail ** 2)); e1 = float(np.sum((tail * g) ** 2))
                trips.append(1); dips.append(db(e1, e0))
        out[f"G{G}"] = {"joints": n_all, "edge_trips": len(trips),
                        "dip_db": {"median": q(dips, 50), "p10": q(dips, 10), "min": q(dips, 0)}}
    return out


def placement(cc0, slicer):
    """Where the product's slice points sit relative to the hit they start: the 1 ms RMS rise over the 20 ms around."""
    real, _ = r13.load_real(cc0)
    late, early, unclear, n = [], [], 0, 0
    for name in LOOPS:
        x = real[name]
        for b in [p for p in product_slices(x, slicer) if p > W20 and p + W20 < x.size]:
            n += 1
            env = np.array([10 * np.log10(np.mean(x[b + i * 48: b + (i + 1) * 48] ** 2) + 1e-12) for i in range(-20, 20)])
            jump = np.diff(env)
            k = int(np.argmax(jump))           # the largest 1 ms rise within +-20 ms
            t = (k + 1 - 20)                    # ms re the slice point (start of the louder millisecond)
            if jump[k] < 6.0:
                unclear += 1
            elif t <= 0:
                late.append(-t)
            else:
                early.append(t)
    return {"points": n, "rise_before_point_ms": {"count": len(late), "median": q(late, 50), "max": q(late, 100)},
            "rise_after_point_ms": {"count": len(early), "median": q(early, 50), "min": q(early, 0)},
            "no_rise_6db": unclear}


if __name__ == "__main__" and "--inorder" in sys.argv:
    pass


def joint_hf(cc0, slicer, G=2.0, gap_ms=5.0):
    """Energy above 5 kHz that each treatment adds at a slice end, re the music there (Hann 1024 round the end, as
    round 13's `added_hf_re_music_db_5000`). Two situations at every slice end that trips `edge`:
      joint  the next slice starts exactly there (in order): today = the original loop; guard = the dip;
      gap    the next note comes gap_ms later: today = hard stop then silence; guard = faded stop then silence."""
    real, _ = r13.load_real(cc0)
    res = {"joint_guard": [], "gap_today": [], "gap_guard": []}
    for name in LOOPS:
        x = real[name]
        pts = [0] + [p for p in product_slices(x, slicer) if p > 0]
        for a, b in zip(pts[:-1], pts[1:]):
            if b - 2048 < 0 or b + 2048 > x.size:
                continue
            seg = x[a:b]
            if not (abs(seg[-1]) > EDGE_VALUE or abs(seg[-1] - seg[-2]) > EDGE_STEP):
                continue
            g = guard_gain(seg.size, G)
            ref = x.copy()
            jg = x.copy(); jg[b - g.size: b] *= g
            gap = int(SR * gap_ms / 1000)
            gt = x.copy(); gt[b: b + gap] = 0.0
            gg = gt.copy(); gg[b - g.size: b] *= g
            tot = float(np.sum((ref[b - 256: b + 768] * r13.WIN) ** 2))
            for key, y in (("joint_guard", jg), ("gap_today", gt), ("gap_guard", gg)):
                d = y - ref
                res[key].append(db(r13.hf(d, b, 5000), tot))
    return {k: {"n": len(v), "median": q(v, 50), "p90": q(v, 90), "max": q(v, 100)} for k, v in res.items()}
