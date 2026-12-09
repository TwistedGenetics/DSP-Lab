"""Outgoing-voice release study, step 2: measurements (product test 05). Reads the output of anticlick_families.py.

For each path (sequencer, keyboard), model, envelope state, outgoing material, incoming material, release duration
and shape it reports, all on the left channel at 48 kHz:

  step_db          largest sample-to-sample step from the cut to the end of the release (+60 samples), dB re the
                   outgoing note's peak
  step_ratio       the same step divided by the largest step that the two notes make on their own in that span
                   (1 = the event adds no step beyond the material's own waveform)
  hf_excess_db_F   energy above F Hz in a 1024-sample Hann window around the event, re the sum of the same quantity
                   for the outgoing note left to play and the incoming note alone (0 dB = nothing added)
  hf_re_signal_db_2000  energy above 2 kHz in that window, re the whole energy of the outgoing note left to play in
                   the same window (an absolute level for the event when nothing loud follows)
  attack_peak_db   peak of the first 5 ms after the new note starts, re the new note alone
  tail_to_new_db   energy of the release tail in those 5 ms, re the energy of the new note alone there
The incoming note is never altered (its samples are added unchanged at its own start), so its timing is preserved
exactly by construction; `onset_shift` records that as 0.

Usage: anticlick_study.py <work dir> <out json> [listening dir]
"""
from __future__ import annotations
import json, sys
import numpy as np

SR = 48000
BANDS = (2000, 5000, 10000)
PAIRS = [("BASS", "KICK"), ("BASS", "BASS"), ("BASSH", "SNARE"), ("KICK", "KICK"), ("SNARE", "SNARE"), ("BREAK", "CHOPA"),
         ("BREAK", "CHOPB"), ("BASS", None), ("BASSH", None), ("KICK", None), ("SNARE", None), ("BREAK", None)]


def hf(x, c, fmin):
    seg = x[c - 256: c + 768] * np.hanning(1024)
    X = np.abs(np.fft.rfft(seg)) ** 2
    f = np.fft.rfftfreq(1024, 1 / SR)
    return float(X[f >= fmin].sum())


def db(a, b):
    return float(10 * np.log10(max(a, 1e-30) / max(b, 1e-30)))


def measure(y, old_uncut, new, pre, n_rel):
    """y: composed; old_uncut: the outgoing note left to play (same frame, valid to pre + 240); new: incoming alone
    (starting at index 0) or None; pre: index of the cut in the frame; n_rel: release length in samples."""
    span = slice(pre - 2, pre + n_rel + 60)
    ref = old_uncut[: pre + 240 + 2].copy()
    base = np.zeros_like(y); base[: ref.size] = ref
    own = float(np.max(np.abs(np.diff(ref[pre - 2: pre + 240]))))
    nw = np.zeros_like(y)
    if new is not None:
        n = min(new.size, y.size - pre); nw[pre: pre + n] = new[:n]
        own = max(own, float(np.max(np.abs(np.diff(nw[pre - 1: pre + n_rel + 61])))))
    step = float(np.max(np.abs(np.diff(y[span]))))
    out = {"step": step, "step_ratio": step / max(own, 1e-12)}
    for b in BANDS:
        e_old = hf(old_uncut[: y.size], pre, b)
        out[f"hf_excess_db_{b}"] = db(hf(y, pre, b), e_old + hf(nw, pre, b))
    out["hf_re_signal_db_2000"] = db(hf(y, pre, 2000), hf(old_uncut[: y.size], pre, 0.0))
    if new is not None:
        w = slice(pre, pre + 240)
        out["attack_peak_db"] = 20 * np.log10(np.max(np.abs(y[w])) / np.max(np.abs(nw[w])))
        tail = y[w] - nw[w]
        out["tail_to_new_db"] = db(float(np.sum(tail ** 2)), float(np.sum(nw[w] ** 2)))
        out["onset_shift"] = 0
    return out


def browser_replica(data, rate, start=0, gain=0.8):
    """The sample browser's audition player, replicated from the product source by reading it
    (Source/PluginProcessor.cpp, renderPreview: linear interpolation, one gain, no playback model, no fade). It is
    NOT an engine render: the processor is a JUCE plug-in class that DSP-Lab does not build."""
    x = data.astype(np.float64) / 32768.0
    inc = rate / SR
    n = int((x.size - 1 - start) / inc)
    pos = start + inc * np.arange(n)
    k = pos.astype(np.int64); f = pos - k
    k2 = np.minimum(k + 1, x.size - 1)
    return (x[k] + (x[k2] - x[k]) * f) * gain


def release(old, pre, shape, n):
    """old with a release of n samples starting at index pre (gain applied directly: exact where nothing follows
    the gain, as in the browser player and in CLEAN)."""
    from anticlick_families import window
    y = old.copy(); y[pre + n:] = 0.0
    y[pre: pre + n] *= window(shape, n)
    return y


def _wav16(path, x):
    import struct
    d = np.round(np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(d)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, SR, SR * 2, 2, 16) + b"data" + struct.pack("<I", len(d)) + d)


def listening(work, out, meta, fam, stems, today):
    """Listening ladders (16-bit mono, 48 kHz, CLEAN 16-bit model, envelope off). Each example is followed by 0.35 s
    of silence. The assistant cannot listen: these files are for the owner."""
    import os
    os.makedirs(out, exist_ok=True)
    pre = meta["pre"]; gap = np.zeros(int(0.35 * SR)); mk = "CLEAN16"; readme = {}

    def pair(old, new, shape, d, lead=0.25, tail=0.25):
        c = meta["cuts"][old]
        full = stems[f"P_{mk}_e0_{old}"].astype(np.float64); nw = stems[f"P_{mk}_e0_{new}"].astype(np.float64)
        fr = fam[f"seq_{mk}_e0_{old}_{c}|{shape}|{d}"].astype(np.float64).copy()
        n = min(nw.size, fr.size - pre); fr[pre: pre + n] += nw[:n]
        return np.concatenate((full[: c - pre], fr[: pre + int(tail * SR)]))
    ladder = [("linear", 0.0), ("linear", 0.1), ("linear", 0.25), ("linear", 0.5), ("linear", 1.0), ("linear", 2.0), ("linear", 3.0), ("linear", 5.0),
              ("cosine", 0.1), ("cosine", 0.25), ("cosine", 0.5), ("cosine", 1.0), ("cosine", 2.0), ("cosine", 3.0), ("cosine", 5.0)]
    for fn, old, new in (("1_bass_cut_by_kick_ladder.wav", "BASS", "KICK"), ("2_bass_retriggered_ladder.wav", "BASS", "BASS"),
                         ("3_break_cut_by_chop_ladder.wav", "BREAK", "CHOPA")):
        x = np.concatenate([np.concatenate((pair(old, new, sh, d), gap)) for sh, d in ladder])
        _wav16(f"{out}/{fn}", 1.6 * x)
        readme[fn] = f"{old} cut by {new} on one track, 15 examples in this order: " + ", ".join(f"{sh} {d} ms" if d else "cut at once (0 ms)" for sh, d in ladder)
    json.dump({"note": "CLEAN, 16-bit, envelope off, 48 kHz; level raised by 4 dB for listening; synthetic material", "files": readme},
              open(f"{out}/README.json", "w"), indent=1)


def main(work, out_json, listen=None):
    meta = json.load(open(work + "/families.json"))
    fam = np.load(work + "/families.npz")
    stems = np.load(work + "/stems.npz")
    pre, K = meta["pre"], meta["K"]
    rows = []
    for f in meta["families"]:
        if f["offset"] != meta["cuts"].get(f["old"]):
            continue
        key, path, mk, env, old, off = f["key"], f["path"], f["model"], f["env"], f["old"], f["offset"]
        kind = "P" if path == "seq" else "J"
        full = stems[f"{kind}_{mk}_e{env}_{old}"].astype(np.float64)
        frame_n = fam[f"{key}|linear|0.0"].size
        start = off - pre
        uncut = full[start: start + frame_n]
        peak = float(np.max(np.abs(full)))
        for o2, new_name in PAIRS:
            if o2 != old:
                continue
            new = None if new_name is None else stems[f"{kind}_{mk}_e{env}_{new_name}"].astype(np.float64)
            for k in fam.files:
                if not k.startswith(key + "|") or k.endswith("uncut") or k.endswith("slot"):
                    continue
                _, shape, d = k.split("|")
                y = fam[k].astype(np.float64).copy()
                if new is not None:
                    n = min(new.size, y.size - pre); y[pre: pre + n] += new[:n]
                n_rel = int(round(float(d) * SR / 1000))
                m = measure(y, uncut, new, pre, n_rel)
                m["step_db"] = 20 * np.log10(max(m.pop("step"), 1e-12) / peak)
                rows.append({"path": path, "model": mk, "env": env, "old": old, "new": new_name or "-", "shape": shape,
                             "ms": float(d), **{a: (round(float(b), 2) if isinstance(b, float) else b) for a, b in m.items()}})
    # the browser audition player (replica): stop, replay from the start, and play from a point inside the sample
    from anticlick_families import DUR_MS, SHAPES
    from anticlick_materials import RATE, materials
    mats = materials()
    for old in ("BASS", "BASSH", "KICK", "SNARE", "BREAK"):
        full = browser_replica(mats[old], RATE)
        c = meta["cuts"][old]
        frame = np.concatenate((full, np.zeros(20000)))[c - pre: c - pre + 15000]
        peak = float(np.max(np.abs(full)))
        for new_name, new in (("-", None), ("replay", full), ("from-middle", browser_replica(mats[old], RATE, start=int(c * RATE / SR)))):
            for shape in SHAPES:
                for d in DUR_MS:
                    n_rel = int(round(d * SR / 1000))
                    if n_rel == 0 and shape == "cosine":
                        continue
                    y = release(frame, pre, shape, n_rel)
                    if new is not None:
                        n = min(new.size, y.size - pre); y[pre: pre + n] += new[:n]
                    m = measure(y, frame, new, pre, n_rel)
                    m["step_db"] = 20 * np.log10(max(m.pop("step"), 1e-12) / peak)
                    rows.append({"path": "browser", "model": "none", "env": 0, "old": old, "new": new_name, "shape": shape,
                                 "ms": float(d), **{a: (round(float(b), 2) if isinstance(b, float) else b) for a, b in m.items()}})
    # what the product does today, from its own renders: same-track retrigger (T) and envelope release on key up (R)
    today = np.load(work + "/today.npz")
    trows = []
    for name in today.files:
        kind, mk, e, old, *rest = name.split("_")
        env = int(e[1]); c = meta["cuts"][old]
        if kind == "T":
            new_name = rest[0]; t_old = 6 * 960; tc = t_old + c
            if mk in ("A500", "A1200"):          # 8CH GRIT on: no stems (not linear); report the step only
                y = today[name].astype(np.float64)
                st = float(np.max(np.abs(np.diff(y[tc - 2: tc + 60])))); pk = float(np.max(np.abs(y[t_old: tc])))
                trows.append({"path": "seq", "model": mk, "env": env, "old": old, "new": new_name, "step_db": round(20 * np.log10(st / pk), 2)})
                continue
            full = stems[f"P_{mk}_e{env}_{old}"].astype(np.float64); new = stems[f"P_{mk}_e{env}_{new_name}"].astype(np.float64)
            y = today[name].astype(np.float64)[tc - pre: tc - pre + 15000]
            uncut = full[c - pre: c - pre + 15000]
            m = measure(y, uncut, new, pre, 0)
            m["step_db"] = 20 * np.log10(max(m.pop("step"), 1e-12) / float(np.max(np.abs(full))))
            trows.append({"path": "seq", "model": mk, "env": env, "old": old, "new": new_name, **{a: round(float(b), 2) for a, b in m.items()}})
        elif kind == "R" and mk not in ("A500", "A1200"):
            full = stems[f"J_{mk}_e{env}_{old}"].astype(np.float64)
            from anticlick_families import T0J
            tc = T0J + c
            y = today[name].astype(np.float64)[tc - pre: tc - pre + 15000]
            m = measure(y, full[c - pre: c - pre + 15000], None, pre, 240)
            m["step_db"] = 20 * np.log10(max(m.pop("step"), 1e-12) / float(np.max(np.abs(full))))
            trows.append({"path": "key", "model": mk, "env": env, "old": old, "new": "-", **{a: round(float(b), 2) for a, b in m.items()}})
    # rapid retriggers of one note: 12 hits, spacing S, every release duration and shape; one tail slot or unlimited
    rolls = []
    for f in meta["families"]:
        if f["path"] != "seq" or f["env"] != 0 or f["offset"] // 48 not in meta["roll_ms"] or f["offset"] % 48:
            continue
        key, mk, old, off = f["key"], f["model"], f["old"], f["offset"]
        if f"{key}|linear|0.0" not in fam.files or old not in ("KICK", "SNARE", "BASS", "CHOPA"):
            continue
        full = stems[f"P_{mk}_e0_{old}"].astype(np.float64)
        single_peak = float(np.max(np.abs(full)))
        hits = 12; n_out = 11 * off + 30000

        def roll(frame):
            one = np.zeros(off + frame.size - pre)
            m0 = max(0, off - pre)
            one[:m0] = full[:m0]; one[m0:] = frame[pre - (off - m0):]
            y = np.zeros(n_out)
            for k in range(hits - 1):
                n = min(one.size, n_out - k * off); y[k * off: k * off + n] += one[:n]
            n = min(full.size, n_out - (hits - 1) * off); y[(hits - 1) * off: (hits - 1) * off + n] += full[:n]
            return y
        hard = roll(fam[f"{key}|linear|0.0"].astype(np.float64))
        span = slice(0, hits * off)
        for k in fam.files:
            if not k.startswith(key + "|") or k.endswith("uncut"):
                continue
            parts = k.split("|")
            y = roll(fam[k].astype(np.float64))
            cut_step = max(float(np.max(np.abs(np.diff(y[j * off - 2: j * off + 60])))) for j in range(1, hits))
            rolls.append({"model": mk, "old": old, "spacing_ms": off // 48, "shape": parts[1], "ms": float(parts[2]),
                          "tails": "one slot" if len(parts) > 3 else "all",
                          "peak_db_re_single": round(20 * np.log10(np.max(np.abs(y[span])) / single_peak), 2),
                          "rms_db_re_hard_cut": round(10 * np.log10(np.mean(y[span] ** 2) / np.mean(hard[span] ** 2)), 2),
                          "step_db": round(20 * np.log10(cut_step / single_peak), 2)})
    json.dump({"sr": SR, "cuts": meta["cuts"], "rows": rows, "today": trows, "rolls": rolls}, open(out_json, "w"), indent=0)
    if listen:
        listening(work, listen, meta, fam, stems, today)
    print(len(rows), "rows")


if __name__ == "__main__":
    main(*sys.argv[1:])
