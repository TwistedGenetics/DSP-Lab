"""PB-008 round 12: measurements on the renders made by pb008_render.py (product test 06).

All renders are the product's engine (b3.1/checkpoint-3, read only) with its own test-only release tail
(Player::setTailStudy) at each candidate; nothing in this file changes a render.

Per event (a note cut by a note on its track, a note-off, a key release, a key-voice take-over), CLEAN 16-bit:
  heard_hf_db_F     energy above F Hz in a 1024-sample Hann window (-256..+768 samples around the event), re the
                    same for the reference "the music without this cut" (every note alone, added, with the note that
                    ends here left to play on). 0 dB: the event adds nothing above F
  outgoing_hf_db_F  the same for the outgoing note alone (as if the incoming note were silent): the worst case
  step_ratio        largest sample-to-sample step from 2 samples before to 300 after the event, re the same span of
                    the reference (1: no edge beyond the music's own)
  peak_db           peak from the event to 15 ms after it, re the hard cut (only where a new note follows)
  added_hf_re_music_db_F  the energy above F that the event adds (render minus reference), re the whole energy of the
                    reference in the window: the level of the click against the music around it
Other models: the same window's energy above F re the hard cut (the reduction), and the peaks.

Usage: pb008_study.py <work dir> <out json>
"""
from __future__ import annotations
import json, sys
import numpy as np

SR = 48000
CANDS = ["hard_cut", "cosine_0p1ms", "cosine_0p25ms", "cosine_0p5ms", "cosine_1ms", "cosine_2ms", "cosine_3ms", "cosine_5ms",
         "linear_1ms", "linear_2ms", "linear_5ms"]
MS = {"hard_cut": 0.0, "cosine_0p1ms": 0.1, "cosine_0p25ms": 0.25, "cosine_0p5ms": 0.5, "cosine_1ms": 1.0, "cosine_2ms": 2.0, "cosine_3ms": 3.0,
      "cosine_5ms": 5.0, "linear_1ms": 1.0, "linear_2ms": 2.0, "linear_5ms": 5.0}
WIN = np.hanning(1024)


def tail_len(c):
    return max(1, int(round(SR * MS[c] / 1000))) if MS[c] > 0 else 0


def product_window(c):
    """The gain the product's tail applies (Player::fadeGain): sample j of L gets x = (L - j) / L, linear x or
    0.5 - 0.5 cos(pi x) for the raised cosine; zero from sample L."""
    L = tail_len(c)
    if L == 0:
        return np.zeros(0)
    x = (L - np.arange(L)) / L
    return x if c.startswith("linear") else 0.5 - 0.5 * np.cos(np.pi * x)


def hf(x, t, fmin):
    a = t - 256
    seg = np.zeros(1024)
    lo, hi = max(a, 0), min(a + 1024, x.size)
    seg[lo - a: hi - a] = x[lo: hi]
    X = np.abs(np.fft.rfft(seg * WIN)) ** 2
    return float(X[np.fft.rfftfreq(1024, 1 / SR) >= fmin].sum())


def db(a, b):
    return float(10 * np.log10(max(a, 1e-30) / max(b, 1e-30)))


def note_spans(meta, R, name):
    """Per pattern note: (index, onset, cut sample or None for a natural end, cause). The cut sample is where the
    renders with and without the product's 1 ms tail first differ (the engine's own event time)."""
    st = meta["sets"][name]; ev = st["events"]
    tick = SR * 2.5 / st["tempo"]; line = tick * st["speed"]
    hard, c1 = R[f"CLEAN16|hard_cut|{name}"], R[f"CLEAN16|cosine_1ms|{name}"]
    diff = np.abs(c1.astype(np.float64) - hard)
    out = []
    pats = [(k, e) for k, e in enumerate(ev) if e[0] in ("p", "x")]
    for i, (k, e) in enumerate(pats):
        if e[0] != "p":
            continue
        solo = R[f"solo|{name}|{k}"].astype(np.float64)
        nz = np.flatnonzero(np.abs(solo) > 0)
        onset = int(nz[0]) if nz.size else None
        nxt = next(((k2, e2) for k2, e2 in pats[i + 1:] if e2[2] == e[2]), None)
        cut, cause = None, "natural end"
        if nxt is not None:
            t_exp = int(round(nxt[1][1] * line))
            lo, hi = max(t_exp - 96, 0), min(t_exp + 96, diff.size)
            d = np.flatnonzero(diff[lo:hi] > 1e-7)
            if d.size:
                cut = lo + int(d[0]); cause = "note-off" if nxt[1][0] == "x" else "cut by a note on its track"
        out.append((k, onset, cut, cause))
    return out


def key_spans(meta, R):
    """Keyboard set: per key note (index, onset, end sample, cause). Four key voices, used in turn."""
    name = "E1_keyboard_audition"; ev = meta["sets"][name]["events"]
    jams = [(k, e) for k, e in enumerate(ev) if e[0] == "j"]
    slots = [None] * 4; nxt = 0; out = {}
    order = sorted([(int(round(e[1] * SR)), 0 if e[0] == "o" else 1, k, e) for k, e in enumerate(ev)])
    for t, _, k, e in order:
        if e[0] == "o":
            for s, occ in enumerate(slots):
                if occ is not None and ev[occ][2] == e[2] and occ not in out:
                    out[occ] = (t, "key released"); slots[s] = None
        else:
            s = nxt; nxt = (nxt + 1) % 4
            if slots[s] is not None and slots[s] not in out:
                out[slots[s]] = (t, "key voice taken over by a new key")
            slots[s] = k
    res = []
    for k, e in jams:
        onset = int(round(e[1] * SR))
        end, cause = out.get(k, (None, "natural end"))
        res.append((k, onset, end, cause))
    return res


def measure_set(meta, R, name, spans, solo_key):
    hard = R[f"CLEAN16|hard_cut|{name}"].astype(np.float64)
    events = sorted({cut for _, _, cut, _ in spans if cut is not None})
    rows, ident = [], {}
    for c in CANDS:
        x = R[f"CLEAN16|{c}|{name}"].astype(np.float64)
        w = product_window(c); L = w.size
        # the reconstruction: every note alone, ended at its event with the product's window
        recon = np.zeros_like(x)
        for k, onset, cut, _ in spans:
            s = R[solo_key(k)].astype(np.float64).copy()
            if cut is not None:
                seg = s[cut: cut + L].copy(); s[cut:] = 0.0; s[cut: cut + L] = seg * w[: seg.size]
            recon += s
        ident[c] = {"max_abs_diff": float(np.max(np.abs(x - recon))), "peak": float(np.max(np.abs(x)))}
        for te in events:
            ref = np.zeros_like(x); old = np.zeros_like(x)
            for k, onset, cut, cause in spans:
                s = R[solo_key(k)].astype(np.float64)
                if cut == te:
                    ref += s; old += s
                elif cut is None:
                    ref += s
                else:
                    t2 = s.copy(); t2[cut:] = 0.0; ref += t2
            old_c = old.copy(); seg = old[te: te + L].copy(); old_c[te:] = 0.0; old_c[te: te + L] = seg * w[: seg.size]
            span = slice(te - 2, te + 300)
            r = {"set": name, "cand": c, "t": round(te / SR, 4), "cause": next(cs for _, _, cut, cs in spans if cut == te),
                 "step_ratio": float(np.max(np.abs(np.diff(x[span]))) / max(np.max(np.abs(np.diff(ref[span]))), 1e-12)),
                 }
            if r["cause"] == "cut by a note on its track":
                r["peak_db"] = 20 * np.log10(np.max(np.abs(x[te: te + 720])) / max(np.max(np.abs(hard[te: te + 720])), 1e-12))
            tot = float(np.sum((ref[te - 256: te + 768] * WIN) ** 2))
            for f in (2000, 5000):
                r[f"heard_hf_db_{f}"] = db(hf(x, te, f), hf(ref, te, f))
                r[f"outgoing_hf_db_{f}"] = db(hf(old_c, te, f), hf(old, te, f))
                r[f"added_hf_re_music_db_{f}"] = db(max(hf(x, te, f) - hf(ref, te, f), 1e-30), tot)
            rows.append({a: (round(b, 3) if isinstance(b, float) else b) for a, b in r.items()})
    return rows, ident


def natural_end(meta, R):
    """Set A: what a sample's own end does (the study tail does not act there)."""
    name = "A_termination"; ev = meta["sets"][name]["events"]; out = []
    from pb008_material import RATE, materials
    mats = materials()
    for k, e in enumerate(ev):
        if e[0] != "p":
            continue
        solo = R[f"solo|{name}|{k}"].astype(np.float64)
        nz = np.flatnonzero(np.abs(solo) > 1e-7)
        on, end = int(nz[0]), int(nz[-1]) + 1
        expected = mats[e[3]].size * SR / RATE
        r = {"material": e[3], "onset_s": round(on / SR, 4), "played_samples": end - on, "expected_samples": round(expected, 1),
             "last_source_value": round(float(mats[e[3]][-1]) / 32768, 4)}
        # was it ended by a note-off? then it is not a natural end
        nxt = next((e2 for e2 in ev[k + 1:] if e2[0] in ("p", "x") and e2[2] == e[2]), None)
        tick = SR * 2.5 / meta["sets"][name]["tempo"] * meta["sets"][name]["speed"]
        if nxt is not None and nxt[1] * tick < end:
            continue
        end = on + int(round(expected))          # where the source data runs out (the engine's ringing follows it)
        r["played_to_expected_end"] = bool(np.max(np.abs(solo[end - 48: end - 1])) > 0 or mats[e[3]][-24:].max() == 0)
        own = float(np.sum(solo[max(end - 2400 - 1024, 0): end - 2400] ** 2))
        r["end_step_re_peak_db"] = round(20 * np.log10(max(np.max(np.abs(np.diff(solo[end - 60: end + 60]))), 1e-12) / np.max(np.abs(solo))), 2)
        r["end_hf_2k_re_note_db"] = round(db(hf(solo, end, 2000), own), 2)
        for mk in ("CLEAN", "A500", "S950"):
            x = R[f"{mk}|hard_cut|{name}"].astype(np.float64)
            own_m = float(np.sum(x[max(end - 2400 - 1024, 0): end - 2400] ** 2))
            r[f"end_hf_2k_re_note_db_{mk}"] = round(db(hf(x, end, 2000), own_m), 2)
        # a guard applied before a sample's own end (DSP-Lab reconstruction: the last N ms of the note faded, so that
        # nothing is left to step at the end)
        for ms in (0.5, 1, 2, 5):
            n = int(round(SR * ms / 1000)); g = solo.copy(); g[end:] = 0.0
            g[end - n: end] *= 0.5 + 0.5 * np.cos(np.pi * (np.arange(n) + 1) / n)
            r[f"guard_{ms}ms_end_hf_2k_re_note_db"] = round(db(hf(g, end, 2000), own), 2)
        out.append(r)
    return out


def other_models(meta, R, name, spans):
    events = sorted({cut for _, _, cut, _ in spans if cut is not None})
    res = {}
    for mk in ("CLEAN", "A500", "S950"):
        h = R[f"{mk}|hard_cut|{name}"].astype(np.float64)
        for c in ("cosine_1ms", "cosine_2ms", "cosine_5ms"):
            x = R[f"{mk}|{c}|{name}"].astype(np.float64)
            red = [db(hf(x, te, 2000), hf(h, te, 2000)) for te in events]
            res[f"{mk}|{c}"] = {"hf_2k_re_hard_cut_db_median": round(float(np.median(red)), 2), "worst": round(float(max(red)), 2),
                                "best": round(float(min(red)), 2), "peak_db_re_hard": round(20 * np.log10(np.max(np.abs(x)) / np.max(np.abs(h))), 2)}
    return res


def forced(R):
    out = {}
    base = R["CLEAN16|5,1|F_forced_interruption"].astype(np.float64)
    tick = SR * 2.5 / 255
    for t in ("30,1", "5,1", "1,1", "off"):
        x = R[f"CLEAN16|{t}|F_forced_interruption"].astype(np.float64)
        steps = [float(np.max(np.abs(np.diff(x[int(round((4 + k) * tick)) - 4: int(round((4 + k) * tick)) + 120])))) for k in range(1, 24)]
        out[t] = {"stolen": int(R[f"CLEAN16|{t}|F_forced_interruption|stolen"][0]) if f"CLEAN16|{t}|F_forced_interruption|stolen" in R.files else 0,
                  "largest_step_at_a_note": round(max(steps), 4), "median_step_at_a_note": round(float(np.median(steps)), 4),
                  "peak": round(float(np.max(np.abs(x))), 4)}
    return out


def browser_set():
    """Set E2: the sample browser's player, REPLICATED from the product source by reading it
    (Source/PluginProcessor.cpp renderPreview: linear interpolation at the file's rate, previewGain 0.8, no model,
    no fade; stop, pause and a new sample take effect at once). Not an engine render: the product has no
    implementation of a browser fade; the candidates here are DSP-Lab's reconstruction of one."""
    from pb008_material import RATE, materials
    m = materials()

    def play(name, start=0):
        x = m[name].astype(np.float64) / 32768.0
        inc = RATE / SR; n = int((x.size - 1 - start) / inc)
        p = start + inc * np.arange(n); k = p.astype(np.int64); f = p - k; k2 = np.minimum(k + 1, x.size - 1)
        return (x[k] + (x[k2] - x[k]) * f) * 0.8
    # (time s, action, sample, start position in the file): play / stop / pause / switch (= a new sample at once)
    script = [(0.3, "play", "SUB", 0), (1.15, "stop", None, 0), (2.0, "play", "REESE", 0), (2.9, "switch", "CYM", 0),
              (3.25, "switch", "SUB", 0), (4.1, "pause", None, 0), (5.0, "play", "BREAK", 0), (5.62, "switch", "BREAK", 0),
              (6.4, "play", "SUB", int(0.4 * RATE)), (7.05, "stop", None, 0), (8.0, "play", "K808", 0), (8.18, "switch", "K808", 0),
              (8.36, "switch", "K808", 0), (9.2, "play", "CYM", 0), (9.6, "stop", None, 0)]
    secs = 11.0; n = int(secs * SR)
    events = [int(round(t * SR)) for t, a, _, _ in script if a in ("stop", "pause", "switch")]
    outs = {}
    for c in ("hard_cut", "cosine_0p5ms", "cosine_1ms", "cosine_2ms", "cosine_3ms", "cosine_5ms"):
        y = np.zeros(n); cur = None
        for t, a, name, start in script + [(secs, "end", None, 0)]:
            i = int(round(t * SR))
            if cur is not None:
                s0, x = cur; L = tail_len(c); w = product_window(c)
                seg = x[: max(0, min(i - s0, x.size))]
                y[s0: s0 + seg.size] += seg
                if a in ("stop", "pause", "switch") and L and i - s0 < x.size:
                    tl = x[i - s0: i - s0 + L]; y[i: i + tl.size] += tl * w[: tl.size]
                cur = None
            if a in ("play", "switch"):
                cur = (i, play(name, start))
        outs[c] = y
    return outs, script, events


def main(work, out_json):
    meta = json.load(open(work + "/renders.json"))
    R = np.load(work + "/renders.npz")
    res = {"sets": {}, "identity": {}, "other_models": {}}
    rows = []
    for name in ("A_termination", "B_bass_retrigger", "C_drums", "D_jungle_170"):
        sp = note_spans(meta, R, name)
        r, ident = measure_set(meta, R, name, sp, lambda k, name=name: f"solo|{name}|{k}")
        rows += r; res["identity"][name] = ident; res["other_models"][name] = other_models(meta, R, name, sp)
        res["sets"][name] = [{"note": k, "onset_s": round(on / SR, 4) if on is not None else None, "end_s": round(c / SR, 4) if c else None, "cause": cs} for k, on, c, cs in sp]
    sp = key_spans(meta, R)
    r, ident = measure_set(meta, R, "E1_keyboard_audition", sp, lambda k: f"ksolo|E1_keyboard_audition|{k}")
    rows += r; res["identity"]["E1_keyboard_audition"] = ident
    res["sets"]["E1_keyboard_audition"] = [{"note": k, "onset_s": round(on / SR, 4), "end_s": round(c / SR, 4) if c else None, "cause": cs} for k, on, c, cs in sp]
    # envelope on (B and C): the product's tail with the instrument envelope on
    for name in ("B_bass_retrigger", "C_drums"):
        h = R[f"CLEAN16|hard_cut|{name}_envON"].astype(np.float64)
        ev = sorted({c for _, _, c, _ in note_spans(meta, R, name) if c is not None})
        for c in ("cosine_1ms", "cosine_2ms"):
            x = R[f"CLEAN16|{c}|{name}_envON"].astype(np.float64)
            red = [db(hf(x, te, 2000), hf(h, te, 2000)) for te in ev]
            res.setdefault("envelope_on", {})[f"{name}|{c}"] = {"hf_2k_re_hard_cut_envON_db_median": round(float(np.median(red)), 2), "worst": round(float(max(red)), 2)}
        e0 = R[f"CLEAN16|hard_cut|{name}"].astype(np.float64)
        res.setdefault("envelope_on", {})[f"{name}|hard_cut_envON_vs_envOFF"] = {
            "hf_2k_db_median": round(float(np.median([db(hf(h, te, 2000), hf(e0, te, 2000)) for te in ev])), 2)}
    res["events"] = rows
    res["natural_end"] = natural_end(meta, R)
    res["forced_interruption"] = forced(R)
    outs, script, bev = browser_set()
    brow = []
    for c, y in outs.items():
        if c == "hard_cut":
            continue
        h = outs["hard_cut"]
        brow.append({"cand": c, "hf_2k_re_hard_db": [round(db(hf(y, te, 2000), hf(h, te, 2000)), 1) for te in bev],
                     "hf_5k_re_hard_db": [round(db(hf(y, te, 5000), hf(h, te, 5000)), 1) for te in bev]})
    res["browser"] = {"script": script, "event_s": [round(t / SR, 3) for t in bev], "rows": brow}
    peaks = {}
    for name in ("A_termination", "B_bass_retrigger", "C_drums", "D_jungle_170", "E1_keyboard_audition"):
        h = R[f"CLEAN16|hard_cut|{name}"].astype(np.float64)
        for c in CANDS:
            x = R[f"CLEAN16|{c}|{name}"].astype(np.float64)
            peaks[f"{name}|{c}"] = {"peak": round(float(np.max(np.abs(x))), 4), "peak_db_re_hard": round(20 * np.log10(np.max(np.abs(x)) / np.max(np.abs(h))), 2),
                                    "rms_db_re_hard": round(10 * np.log10(np.mean(x ** 2) / np.mean(h ** 2)), 3)}
    res["peaks"] = peaks
    json.dump(res, open(out_json, "w"), indent=0)
    np.savez_compressed(work + "/browser.npz", **outs)


if __name__ == "__main__":
    main(*sys.argv[1:])
