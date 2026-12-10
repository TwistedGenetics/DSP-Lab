"""PB-008 round 16 (ROUND_16.md s7; TASK.md s2 "Complete slice-onset false-association testing"): can the round 15
candidate `refineSliceOnsets` move a slice point onto a SEPARATE preceding event?

A = the product's detectSlices, B = detectSlices + refineSliceOnsets (both the product's own code, Source/engine/Slicer.cpp
at d1067b2, built read-only into `slicer_points_r16`), B2 = a DSP-Lab revision of B (below), for comparison only.

Material: DSP-Lab's own synthetic breaks (written here; independent of the product's slicing study generator), so that
every true onset is known to the sample. Nothing recorded is used or committed. Seven patterns, each two bars:
  ride-wash   a ride on every eighth (600 ms metallic decay) under kick and snare: the next hit rises out of a wash
  kick-tail   kicks with a 350 ms low-end decay, a snare a sixteenth after: the snare rises out of the kick
  ghost-roll  -22 dB ghost snares on sixteenths between the main hits
  flam-close  flams (3, 8, 15 ms) and a 32nd-note roll
  quiet-pre   a separate -30 dB hat 8 to 15 ms before each main hit (a quiet preceding attack)
  two-stage   a stick tick 3 to 5 ms before each snare body (the tick is the true onset)
  room        ride-wash through a 400 ms room tail at -18 dB (every hit overlaps the previous one's room)
Each at 170 and 87 BPM; 44.1, 48 and 96 kHz; noise floors -90, -60 and -45 dBFS; stereo (hats and ride right of centre);
sensitivity 0.5 (the default) and 0.8. Seeded (numpy PCG64, root below); nothing judged against a threshold that was
chosen after seeing results: the counts are descriptive and the thresholds are stated before the run.

Per detected point (point 0 excluded), matched to the nearest true onset within 25 ms (unmatched points are counted):
  error_ms      point - true onset (negative = early)
  late          error > +1 ms: the point is inside its hit (attack loss)
  attack_db     energy of the hit's isolated signal before the point, re its first 20 ms (only for late points)
  early5        error < -5 ms: the slice starts with at least 5 ms before its hit (at 170 BPM an audible lag)
  false_move    B moved a point that A had at or before its onset (error_A <= +1 ms) at least 2 ms further back: the
                refinement associated material before the onset (a preceding event's tail or attack) with the hit
  lead_db       energy of the mix in [point, onset) re the hit's first 20 ms (what the slice carries of the past)
B2 (DSP-Lab revision, for the reviewer; not a product change): the same 0.25 ms blocks, but a point moves only if it is
INSIDE a rise: the block ending at the point is more than 6 dB above the quietest block in the 5 ms before it. It then
moves to the end of that quietest block (never more than 5 ms back, never closer than 2.5 ms to the previous point), then
to the sample in the 0.5 ms at or before it with the smallest |L| + |R| (both channels). A point already at its rise
stays. The Python port of B used to build B2 must reproduce the product's B exactly on every file (checked).
B3 (DSP-Lab revision, POST HOC: added after a trial run of this script showed that B2's 5 ms cap leaves late points late;
exploratory, for the reviewer): walk back up to 20 ms keeping the quietest block and stop where the level climbs 3 dB
above it (a preceding event); move only if the point's own block is more than 6 dB above that valley, to the end of the
latest block within 3 dB of it, then as B2. Points matching no event within 25 ms are counted, split into points on a
non-target event (the ride, the quiet hats) and points on no event (inside a decay).

Usage: pb008_r16_slice_false_association.py <slicer_points_r16 binary> <out json>
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT_LABEL = "DSP-LAB round 16 PB-008 slice false-association material (throwaway; never evidence for a criterion)"
ROOT = int(hashlib.sha256(ROOT_LABEL.encode()).hexdigest()[:16], 16) % 2**63
PATTERNS = ("ride-wash", "kick-tail", "ghost-roll", "flam-close", "quiet-pre", "two-stage", "room")
TEMPOS, RATES, FLOORS_DB, SENS = (170.0, 87.0), (44100, 48000, 96000), (-90.0, -60.0, -45.0), (0.5, 0.8)
MATCH_MS, LATE_MS, EARLY_MS, MOVE_MS = 25.0, 1.0, -5.0, 2.0


# ----------------------------------------------------------------------------------------------- synthesis
def _env(n, fs, tau_ms):
    return np.exp(-np.arange(n) / (fs * tau_ms / 1000.0))


def voice(kind, fs, rng):
    """One isolated hit (mono) whose first sample is its true onset, and its pan (-1 left .. +1 right)."""
    if kind == "kick":
        n = int(0.45 * fs)
        t = np.arange(n) / fs
        f = 50 + 100 * np.exp(-t / 0.03)
        body = np.sin(2 * np.pi * np.cumsum(f) / fs) * _env(n, fs, 120)
        click = np.zeros(n)
        m = int(0.002 * fs)
        click[:m] = rng.standard_normal(m) * np.linspace(1, 0, m) * 0.5
        return 0.9 * body + click, 0.0
    if kind == "kick-long":                       # the low end rings for 350 ms
        x, p = voice("kick", fs, rng)
        n = int(0.6 * fs)
        y = np.zeros(n)
        y[:len(x)] += x
        y += 0.35 * np.sin(2 * np.pi * 48 * np.arange(n) / fs) * _env(n, fs, 350)
        return y, p
    if kind in ("snare", "ghost"):
        n = int(0.3 * fs)
        tone = np.sin(2 * np.pi * 190 * np.arange(n) / fs) * _env(n, fs, 60)
        nz = rng.standard_normal(n)
        nz = np.convolve(nz, np.ones(3) / 3, mode="same") * _env(n, fs, 150)
        x = 0.5 * tone + 0.45 * nz
        return (x * 10 ** (-22 / 20) if kind == "ghost" else x), 0.1
    if kind == "hat":
        n = int(0.06 * fs)
        nz = rng.standard_normal(n)
        hp = np.diff(nz, prepend=0.0)
        return 0.25 * hp * _env(n, fs, 25), 0.6
    if kind == "quiet-hat":
        x, p = voice("hat", fs, rng)
        return x * 10 ** (-30 / 20) / 0.25, 0.6
    if kind == "ride":
        n = int(0.9 * fs)
        t = np.arange(n) / fs
        part = sum(np.sin(2 * np.pi * f * t + ph) for f, ph in ((3150, 0.3), (4720, 1.1), (5830, 2.0), (7410, 0.7)))
        nz = np.diff(rng.standard_normal(n), prepend=0.0)
        return (0.08 * part + 0.05 * nz) * _env(n, fs, 600), 0.4
    if kind == "two-stage":                       # a stick tick, then the body 3 to 5 ms later
        lag = int(fs * (3 + 2 * rng.random()) / 1000)
        s, p = voice("snare", fs, rng)
        y = np.zeros(lag + len(s))
        m = int(0.001 * fs)
        y[:m] = 10 ** (-12 / 20) * rng.standard_normal(m) * np.linspace(1, 0.2, m)
        y[lag:] += s
        return y, p
    raise ValueError(kind)


def pattern_events(name, bpm, fs):
    """(onset sample, kind, is_target) for two bars; targets are the hits a slicer should find."""
    six = 60.0 / bpm / 4                          # a sixteenth, seconds
    ev = []
    for bar in range(2):
        b0 = bar * 16 * six
        main = [(0, "kick"), (4, "snare"), (7, "kick"), (10, "kick"), (12, "snare")]
        if name == "kick-tail":
            main = [(0, "kick-long"), (1, "snare"), (8, "kick-long"), (9, "snare"), (12, "snare")]
        if name == "two-stage":
            main = [(k, "two-stage" if s == "snare" else s) for k, s in main]
        for k, s in main:
            ev.append((b0 + k * six, s, True))
        if name in ("ride-wash", "room"):
            ev += [(b0 + k * six, "ride", False) for k in range(0, 16, 2)]
        if name == "ghost-roll":
            ev += [(b0 + k * six, "ghost", True) for k in (2, 6, 9, 14)]
        if name == "flam-close":
            ev += [(b0 + 4 * six - d, "snare", True) for d in (0.003, 0.015)]   # grace notes before the backbeat
            ev += [(b0 + 12 * six + 0.008, "snare", True)]
            ev += [(b0 + 14 * six + j * six / 2, "snare", True) for j in range(3)]  # a 32nd-note roll
        if name == "quiet-pre":
            ev += [(b0 + k * six - (0.008 + 0.007 * (k % 2)), "quiet-hat", False) for k, _ in main]
    return sorted((int(round(t * fs)), s, tgt) for t, s, tgt in ev if t >= 0)        # no event before the file


def render(name, bpm, fs, floor_db, seed):
    rng = np.random.Generator(np.random.PCG64(seed))
    events = pattern_events(name, bpm, fs)
    n = int(2 * 16 * (60.0 / bpm / 4) * fs) + int(0.7 * fs)
    mix = np.zeros((n, 2))
    iso = []
    for onset, kind, tgt in events:
        x, pan = voice(kind, fs, rng)
        x = x[:max(0, n - onset)]
        gl, gr = np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)
        mix[onset:onset + len(x), 0] += gl * x
        mix[onset:onset + len(x), 1] += gr * x
        iso.append((onset, kind, tgt, x))
    if name == "room":
        m = int(0.4 * fs)
        ir = rng.standard_normal(m) * _env(m, fs, 120) * 10 ** (-18 / 20) / np.sqrt(fs * 0.06)
        for c in range(2):
            mix[:, c] += np.convolve(mix[:, c], ir)[:n]
    mix += 10 ** (floor_db / 20) * rng.standard_normal(mix.shape)
    peak = np.max(np.abs(mix))
    g = 0.7 / peak
    pcm = np.clip(np.round(mix * g * 32767), -32768, 32767).astype(np.int16)
    return pcm, [(o, k, t, x * g) for o, k, t, x in iso]


# ------------------------------------------------------------------------------------------------- slicers
def _block_db(L, R, a, blk):
    x, y = L[a:a + blk] / 32768.0, R[a:a + blk] / 32768.0
    return 10 * np.log10(np.sum(0.5 * (x * x + y * y)) / blk + 1e-12)


def _zc(L, i):
    return (L[i - 1] <= 0) != (L[i] <= 0)


def refine_b_port(L, R, fs, pts):
    """A line-by-line port of the product's refineSliceOnsets (stereo), to check the block machinery of B2."""
    n, out = len(L), list(pts)
    blk = max(1, int(round(fs * 0.00025)))
    back, ahead, gap = int(round(fs * 0.020)), int(round(fs * 0.010)), int(round(fs * 0.0025))
    for k in range(1, len(out)):
        p, prev = out[k], out[k - 1]
        lo = max(p - back, prev + gap, 0)
        if p - lo < blk or p + ahead > n:
            continue
        pk = max(_block_db(L, R, a, blk) for a in range(p, p + ahead - blk + 1, blk))
        q = -1
        nb = (p - lo) // blk
        for b in range(nb - 1, -1, -1):
            if _block_db(L, R, lo + b * blk, blk) < pk - 20.0:
                q = lo + (b + 1) * blk
                break
        if q < 0 or q >= p:
            continue
        for i in range(q, max(q - gap, prev + 1), -1):
            if _zc(L, i):
                q = i
                break
        out[k] = min(q, p)
    return out


def refine_b2(L, R, fs, pts, cap_ms=5.0, rise_db=6.0):
    """DSP-Lab revision B2 (module docstring): move only a point inside a rise, at most cap_ms back."""
    out = list(pts)
    blk = max(1, int(round(fs * 0.00025)))
    cap, gap, zwin = int(round(fs * cap_ms / 1000)), int(round(fs * 0.0025)), int(round(fs * 0.0005))
    for k in range(1, len(out)):
        p, prev = out[k], out[k - 1]
        lo = max(p - cap, prev + gap, 0)
        nb = (p - lo) // blk
        if nb < 2:
            continue
        starts = [p - (j + 1) * blk for j in range(nb)]                # blocks ending at p, p - blk, ...
        lev = [_block_db(L, R, a, blk) for a in starts]
        j = int(np.argmin(lev))
        if lev[0] - lev[j] <= rise_db:
            continue                                                  # not inside a rise: stays
        q = starts[j] + blk                                           # the end of the quietest block
        win = range(max(q - zwin, prev + 1), q + 1)
        q = min(win, key=lambda i: (abs(int(L[i])) + abs(int(R[i])), -i))
        out[k] = min(q, p)
    return out


def refine_b3(L, R, fs, pts, back_ms=20.0, rise_db=6.0, climb_db=3.0, near_db=3.0):
    """DSP-Lab revision B3 (module docstring): walk back from the point over 0.25 ms blocks (at most back_ms, never
    closer than 2.5 ms to the previous point) keeping the quietest block, and stop as soon as a block is climb_db above
    that minimum (the walk has passed the valley and is climbing into a preceding event). A point moves only if its own
    block is more than rise_db above the valley (it is inside a rise); it then moves to the end of the LATEST block
    within near_db of the valley (the end of the quiet before the rise), then to the smallest |L| + |R| in the 0.5 ms
    at or before it."""
    out = list(pts)
    blk = max(1, int(round(fs * 0.00025)))
    back, gap, zwin = int(round(fs * back_ms / 1000)), int(round(fs * 0.0025)), int(round(fs * 0.0005))
    for k in range(1, len(out)):
        p, prev = out[k], out[k - 1]
        lo = max(p - back, prev + gap, 0)
        nb = (p - lo) // blk
        if nb < 2:
            continue
        lev, vmin = [], None
        for j in range(nb):
            v = _block_db(L, R, p - (j + 1) * blk, blk)
            if vmin is not None and v > vmin + climb_db:
                break
            lev.append(v)
            vmin = v if vmin is None else min(vmin, v)
        if lev[0] - vmin <= rise_db:
            continue                                                  # not inside a rise: stays
        j = next(j for j, v in enumerate(lev) if v <= vmin + near_db)  # the latest quiet block
        q = p - j * blk                                               # its end
        win = range(max(q - zwin, prev + 1), q + 1)
        q = min(win, key=lambda i: (abs(int(L[i])) + abs(int(R[i])), -i))
        out[k] = min(q, p)
    return out


# ------------------------------------------------------------------------------------------------- analysis
def match(points, onsets, fs):
    """For each point (excluding 0): the nearest true onset within MATCH_MS, or None."""
    win = MATCH_MS * fs / 1000
    out = []
    for p in points[1:]:
        d = [(abs(p - o), o) for o in onsets]
        best = min(d) if d else (None, None)
        out.append(best[1] if best[0] is not None and best[0] <= win else None)
    return out


def point_measures(p, o, hit, mix, fs):
    e20 = np.sum(hit[:int(0.02 * fs)] ** 2) + 1e-20
    err = (p - o) * 1000 / fs
    m = {"error_ms": err}
    if err > LATE_MS:
        m["attack_db"] = 10 * np.log10(np.sum(hit[:p - o] ** 2) / e20 + 1e-20)
    if p < o:
        seg = mix[p:o].astype(float) / 32768.0
        m["lead_db"] = 10 * np.log10(np.sum(0.5 * (seg[:, 0] ** 2 + seg[:, 1] ** 2)) / e20 + 1e-20)
    return m


def run(binary, out_path):
    t0 = time.time()
    rows, port_mismatch = [], 0
    combos = [(pat, bpm, fs, fl) for pat in PATTERNS for bpm in TEMPOS for fs in RATES for fl in FLOORS_DB]
    ss = np.random.SeedSequence(ROOT).spawn(len(combos))
    with tempfile.TemporaryDirectory() as td:
        for (pat, bpm, fs, fl), s in zip(combos, ss):
            pcm, iso = render(pat, bpm, fs, fl, s)
            path = os.path.join(td, "x.s16")
            pcm.tofile(path)
            L, R = pcm[:, 0].astype(np.int32), pcm[:, 1].astype(np.int32)
            targets = [(o, x) for o, k, t, x in iso if t]
            onsets = [o for o, _ in targets]
            hit_of = dict(targets)
            for sens in SENS:
                lines = subprocess.run([binary, path, str(fs), "2", str(sens)], capture_output=True, text=True,
                                       check=True).stdout.split()
                a = [int(v) for v in lines[0::2]]
                b = [int(v) for v in lines[1::2]]
                port_mismatch += refine_b_port(L, R, fs, a) != b
                b2 = refine_b2(L, R, fs, a)
                b3 = refine_b3(L, R, fs, a)
                ma = match(a, onsets, fs)
                others = [o for o, k, tg, x in iso if not tg]
                rec_other = sum(o is None and n is not None for o, n in zip(ma, match(a, others, fs)))
                rec = {"pattern": pat, "bpm": bpm, "fs": fs, "floor_db": fl, "sensitivity": sens,
                       "targets": len(onsets), "points": len(a) - 1, "unmatched_points": sum(o is None for o in ma),
                       "points_on_a_non_target_event": rec_other,
                       "per_point": []}
                for i, o in enumerate(ma):
                    if o is None:
                        continue
                    hit = hit_of[o]
                    rec["per_point"].append({"onset": o, **{m: point_measures(v[i + 1], o, hit, pcm, fs)
                                                            for m, v in (("A", a), ("B", b), ("B2", b2), ("B3", b3))}})
                rows.append(rec)
    summary = summarise(rows)
    out = {"purpose": __doc__.splitlines()[0], "root_label": ROOT_LABEL, "root": ROOT,
           "product_source": "Paula-s-Revenge d1067b2 Source/engine/Slicer.cpp (read only)",
           "thresholds_stated_before_the_run": {"match_ms": MATCH_MS, "late_ms": LATE_MS, "early_ms": EARLY_MS,
                                                "false_move_ms": MOVE_MS},
           "port_of_B_mismatches": port_mismatch, "files": len(combos), "summary": summary, "rows": rows,
           "seconds": round(time.time() - t0, 1), "numpy": np.__version__, "python": sys.version.split()[0]}
    with open(out_path, "x", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=lambda v: v.item() if hasattr(v, "item") else str(v))
    return out


def summarise(rows):
    def agg(sel):
        pts = [p for r in rows if sel(r) for p in r["per_point"]]
        out = {"points": len(pts)}
        for m in ("A", "B", "B2", "B3"):
            e = np.array([p[m]["error_ms"] for p in pts]) if pts else np.zeros(0)
            late = [p for p in pts if p[m]["error_ms"] > LATE_MS]
            out[m] = {"median_error_ms": float(np.median(e)) if len(e) else None,
                      "p95_abs_error_ms": float(np.percentile(np.abs(e), 95)) if len(e) else None,
                      "late": len(late), "late_losing_over_10pc": int(sum(p[m]["attack_db"] > -10 for p in late)),
                      "early_over_5ms": int(np.sum(e < EARLY_MS)),
                      "lead_over_minus20db": sum(p[m].get("lead_db", -99) > -20 for p in pts)}
            if m != "A":
                out[m]["false_moves"] = sum(p["A"]["error_ms"] <= LATE_MS
                                            and p[m]["error_ms"] < p["A"]["error_ms"] - MOVE_MS for p in pts)
                out[m]["largest_false_move_ms"] = max([p["A"]["error_ms"] - p[m]["error_ms"] for p in pts
                                                       if p["A"]["error_ms"] <= LATE_MS] or [0.0])
                out[m]["late_fixed"] = sum(p["A"]["error_ms"] > LATE_MS and abs(p[m]["error_ms"]) <= LATE_MS
                                           for p in pts)
        out["unmatched_points"] = sum(r["unmatched_points"] for r in rows if sel(r))
        out["points_on_a_non_target_event"] = sum(r["points_on_a_non_target_event"] for r in rows if sel(r))
        return out
    s = {"all": agg(lambda r: True)}
    for sens in SENS:
        s[f"sensitivity {sens}"] = agg(lambda r, sens=sens: r["sensitivity"] == sens)
    for pat in PATTERNS:
        s[pat] = agg(lambda r, pat=pat: r["pattern"] == pat and r["sensitivity"] == 0.5)
    for fs in RATES:
        s[f"{fs} Hz"] = agg(lambda r, fs=fs: r["fs"] == fs and r["sensitivity"] == 0.5)
    for fl in FLOORS_DB:
        s[f"floor {fl:g} dB"] = agg(lambda r, fl=fl: r["floor_db"] == fl and r["sensitivity"] == 0.5)
    for bpm in TEMPOS:
        s[f"{bpm:g} BPM"] = agg(lambda r, bpm=bpm: r["bpm"] == bpm and r["sensitivity"] == 0.5)
    return s


if __name__ == "__main__":
    res = run(sys.argv[1], sys.argv[2])
    print(json.dumps({k: res[k] for k in ("port_of_B_mismatches", "files", "seconds")}))
    print(json.dumps(res["summary"]["all"], indent=1, default=lambda v: v.item()))
