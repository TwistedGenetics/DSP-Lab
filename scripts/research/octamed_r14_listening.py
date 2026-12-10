"""Round 14 (TASK.md section 8): a small listening set for the OctaMED-authentic experiment. Nothing here is a default.

Variants of the same two excerpts (identical instrument data, identical pattern):
  1_A500        product engine (read-only checkout, DSP-Lab driver scenario_render): A500, 8-BIT on, 8CH GRIT off
  2_8CH_GRIT    product engine: A500, 8-BIT on, 8CH GRIT on (the product's default A500 settings)
  3_OCTAMED_STD DSP-Lab model octamed_r14_model.py: split-channel mixing at period 227 (PAL, 15 625 Hz), volume A
  4_OCTAMED_HQ  the same model at period 124 (PAL, 28 604 Hz), volume A
and, model only, volume approach A (shared register per Paula channel) against B (independent track volume, a
modern departure) on a third excerpt whose paired tracks ask for different volumes.

All: 8 tracks, speed 6; product at 122 BPM, model at OctaMED tempo 6 (a 320-byte buffer per tick, 20.48 ms on PAL:
122.07 BPM-equivalent; HQ 584 bytes, 20.42 ms); stereo separation 0.2 (the product's default) applied after the mix;
the A500 output stage (product: its own; model: the documented RC 4.42 kHz and 5.2 Hz DC block). Every sample is
played at C-3 = PAL period 214 (16 574.27 Hz); the data are at 16 kHz, so everything sounds 0.61 semitones above the
recording, identically in every variant.

Gain matching: one static gain per file so that every file of the two 4-variant sets has the same ungated
K-weighted loudness over the whole file (ITU-R BS.1770 pre-filter and RLB weighting at 48 kHz, both channels'
mean squares summed); the common target is the highest that keeps every sample peak at or below -1 dBFS. The A/B
pair is NOT loudness-matched (its level difference is the effect under study): both get the same gain, the gain of
the matched E2 OctaMED standard file, lowered if a peak would pass -1 dBFS. No limiting, no compression, no
per-sample processing; 16-bit by rounding (no dither); 10 ms of digital silence added at each end; checked.

Material: CC0 samples bundled with Sonic Pi (etc/samples @ 33a17f5, CC0 1.0): loop_breakbeat, bass_dnb_f, bd_fat,
drum_snare_hard, drum_cymbal_closed, drum_cymbal_open (local only, never committed), and synthesised instruments
(Reese bass, sub, two pads; generated here, deterministic).

Usage: octamed_r14_listening.py <scenario_render> <CC0 dir (*.f32, 48 kHz)> <work dir> <out dir>
"""
from __future__ import annotations
import hashlib, json, os, struct, subprocess, sys
import numpy as np
from scipy.signal import lfilter, resample_poly

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import octamed_r14_model as M  # noqa: E402

SR = 48000
DATA_RATE = 16000                       # instrument data rate (the CC0 material resampled 48 kHz -> 16 kHz)
PLAY = M.CLOCK["PAL"] / 214             # C-3 on PAL: 16 574.27 Hz, the rate every variant plays the data at
LEAD = 0.02                             # silence before the first tick (all variants)
PAD = int(0.010 * SR)                   # digital silence added at each end of a file
CEIL = 10 ** (-1 / 20)                  # -1 dBFS sample-peak ceiling
CC0 = ["loop_breakbeat", "bass_dnb_f", "bd_fat", "drum_snare_hard", "drum_cymbal_closed", "drum_cymbal_open"]


def _env(n, att, rel):
    e = np.ones(n)
    a, r = int(att * PLAY), int(rel * PLAY)
    e[:a] = 0.5 - 0.5 * np.cos(np.pi * np.arange(a) / a)
    e[n - r:] = 0.5 + 0.5 * np.cos(np.pi * np.arange(r) / r)
    e[-1] = 0.0
    return e


def _saw(f, n, top):
    """band-limited saw (additive), time axis at the playback rate"""
    t = np.arange(n) / PLAY
    y = np.zeros(n)
    for k in range(1, int(top / f) + 1):
        y += np.sin(2 * np.pi * k * f * t) / k * (1.0 + (k * f / 1200.0) ** 2) ** -0.5
    return y


def _norm(x, peak=0.9):
    return peak * x / np.max(np.abs(x))


def materials(cc0_dir):
    """instrument number -> float data (-1..1) at DATA_RATE; numbers as used by the songs"""
    m = {}
    for k, n in enumerate(CC0, start=1):
        x = np.fromfile(os.path.join(cc0_dir, n + ".f32"), dtype="<f4").astype(np.float64)
        x = resample_poly(x, 1, 3)
        x[-1] = 0.0
        m[k] = 0.95 * x / np.max(np.abs(x))
    n29 = int(2.9 * PLAY)
    m[7] = _norm((_saw(55 * 0.994, n29, 5000) + _saw(55 * 1.006, n29, 5000)) * _env(n29, 0.008, 0.25))   # Reese
    t = np.arange(n29) / PLAY
    m[8] = _norm((np.sin(2 * np.pi * 55 * t) + 0.1 * np.sin(2 * np.pi * 110 * t)) * _env(n29, 0.008, 0.25))  # sub
    n56 = int(5.6 * PLAY)
    for k, chord in ((9, (110.0, 130.81, 164.81)), (10, (164.81, 220.0, 261.63))):                          # pads
        y = sum(_saw(f * d, n56, 4000) for f in chord for d in (0.996, 1.004))
        m[k] = _norm(y * _env(n56, 0.5, 1.2))
    return m


def songs():
    """three 8-track songs (events: line, track, instrument, semitones from C-3, 0C volume)"""
    e1 = []
    for bar in range(3):
        b = 16 * bar
        e1.append((b, 0, 1, 0, 64))                                         # break, Paula 0 (left)
        for ln, s in ((0, 0), (6, 0), (10, 3), (13, -2)):
            e1.append((b + ln, 4, 2, s if bar < 2 or ln < 10 else s + 2, 64))   # bass, Paula 0 (left)
        for ln in (0, 10):
            e1.append((b + ln, 1, 3, 0, 64))                                # kick, Paula 1 (right)
        for ln in (4, 12):
            e1.append((b + ln, 5, 4, 0, 64))                                # snare, Paula 1 (right)
        for ln in range(0, 16, 2):
            e1.append((b + ln, 2, 5, 0, 32))                                # hats, Paula 2 (right), quiet pair
        e1.append((b, 6, 6, 0, 32))                                         # open cymbal, Paula 2 (right)
    e2 = [(0, 0, 7, 0, 64), (24, 0, 7, -2, 64), (0, 4, 9, 0, 64),          # Reese + pad: Paula 0, both 64
          (0, 1, 8, 0, 16), (24, 1, 8, -2, 16), (0, 5, 10, 0, 16)]         # sub + pad: Paula 1, both 16
    e2 += [(ln, 2, 5, 0, 40) for ln in range(0, 48, 4)]                     # hats, Paula 2
    # E3: E2 with conflicting volumes on Paula 0: the pad asks for 24, the Reese for 64; the Reese's second note
    # re-sends its instrument number (no 0C); the pad fades out by 0C steps over the last bar
    e3 = [e for e in e2 if e[1] not in (0, 4)]
    e3 += [(0, 0, 7, 0, 64), (24, 0, 7, -2, None), (0, 4, 9, 0, 24)]
    e3 += [(ln, 4, 0, None, int(round(24 * (47 - ln) / 16))) for ln in range(32, 48)]
    base = dict(tracks=8, tempo=6, speed=6, lines=48)
    return {"E1_break_bass": dict(base, events=e1, seconds=6.6),
            "E2_sustained": dict(base, events=e2, seconds=6.6),
            "E3_volume_A_vs_B": dict(base, events=e3, seconds=6.6)}


def product(binary, work, mats, name, song, grit):
    d = f"{work}/{name}_grit{grit}"
    os.makedirs(d, exist_ok=True)
    lines = []
    for k, x in sorted(mats.items()):
        np.clip(np.round(x * 32767), -32768, 32767).astype("<i2").tofile(f"{d}/{k}.s16")
        lines.append(f"inst {k} {d}/{k}.s16 {PLAY:.4f}")
    ev = " ".join(f"p:{ln}:{t}:{i}:{-1 if v is None else v}:{37 + s}" for (ln, t, i, s, v) in song["events"])
    lines.append(f"render R A500 1 {grit} 0 122 {song['speed']} {song['tracks']} {song['seconds']} {ev}")
    open(d + "/s.txt", "w").write("\n".join(lines) + "\n")
    env = {**os.environ, "TT_SEP": "0.2"}
    for k in ("TT_RAW", "TT_TAIL", "TT_ZOH", "TT_LINES", "TT_BLOCK"):
        env.pop(k, None)
    subprocess.run(["nice", "-n", "10", binary, d + "/s.txt", d, str(SR)], check=True, env=env, stdout=subprocess.DEVNULL)
    b = open(d + "/R.wav", "rb").read()
    x = np.frombuffer(b[44:], "<f4").reshape(-1, 2).astype(np.float64)
    lead = np.zeros((int(round(LEAD * SR)), 2))
    return np.concatenate([lead, x])[:, 0], np.concatenate([lead, x])[:, 1]


def k_loudness(L, R):
    """ungated BS.1770 K-weighted loudness (LUFS-like) over the whole signal, 48 kHz coefficients"""
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    ms = sum(np.mean(lfilter(b2, a2, lfilter(b1, a1, x)) ** 2) for x in (L, R))
    return float(-0.691 + 10 * np.log10(ms))


def to_pcm16(L, R):
    """16-bit frames by rounding, with PAD frames of digital silence at each end"""
    s = np.stack([L, R], axis=1)
    q = np.clip(np.round(s * 32767), -32768, 32767).astype("<i2")
    z = np.zeros((PAD, 2), dtype="<i2")
    return np.concatenate([z, q, z])


def write_wav(path, frames):
    d = frames.astype("<i2").tobytes()
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(d)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 2, SR, SR * 4, 4, 16)
                + b"data" + struct.pack("<I", len(d)) + d)


def read_wav16(path):
    b = open(path, "rb").read()
    assert b[:4] == b"RIFF" and b[8:16] == b"WAVEfmt "
    ch, sr, bits = struct.unpack("<H", b[22:24])[0], struct.unpack("<I", b[24:28])[0], struct.unpack("<H", b[34:36])[0]
    return np.frombuffer(b[44:], "<i2").reshape(-1, ch), sr, bits


def ends_silent(frames):
    return bool(np.all(frames[0] == 0) and np.all(frames[-1] == 0))


def main(binary, cc0_dir, work, out):
    os.makedirs(work, exist_ok=True); os.makedirs(out, exist_ok=True)
    mats = materials(cc0_dir)
    S = songs()
    renders = {}
    for name in ("E1_break_bass", "E2_sustained"):
        song = S[name]
        renders[(name, "1_A500")] = product(binary, work, mats, name, song, 0)
        renders[(name, "2_8CH_GRIT")] = product(binary, work, mats, name, song, 1)
        for q, tag in (("standard", "3_OCTAMED_STD"), ("hq", "4_OCTAMED_HQ")):
            renders[(name, tag)] = M.render_song(dict(song, instruments=mats), quality=q, volume="A", lead=LEAD)
    for v in ("A", "B"):
        renders[("E3_volume_A_vs_B", f"{v}_{'shared_pair_volume' if v == 'A' else 'independent_track_volume'}")] = \
            M.render_song(dict(S["E3_volume_A_vs_B"], instruments=mats), quality="standard", volume=v, lead=LEAD)
    n = min(len(L) for (L, R) in renders.values())
    renders = {k: (L[:n], R[:n]) for k, (L, R) in renders.items()}
    loud = {k: k_loudness(*v) for k, v in renders.items()}
    peak = {k: float(max(np.max(np.abs(v[0])), np.max(np.abs(v[1])))) for k, v in renders.items()}
    matched = [k for k in renders if k[0] != "E3_volume_A_vs_B"]
    target = min(loud[k] + 20 * np.log10(CEIL / peak[k]) for k in matched)
    gain = {k: target - loud[k] for k in matched}
    ab = [k for k in renders if k[0] == "E3_volume_A_vs_B"]
    g_ab = min([gain[("E2_sustained", "3_OCTAMED_STD")]] + [20 * np.log10(CEIL / peak[k]) for k in ab])
    gain.update({k: g_ab for k in ab})
    rows = []
    for k, (L, R) in sorted(renders.items()):
        g = 10 ** (gain[k] / 20)
        frames = to_pcm16(L * g, R * g)
        tail = frames[PAD:-PAD][-int(0.1 * SR):].astype(np.float64) / 32768
        tail_db = 20 * np.log10(max(np.max(np.abs(tail)), 1e-12))
        assert ends_silent(frames), k
        assert tail_db < -60, (k, tail_db)
        os.makedirs(f"{out}/{k[0]}", exist_ok=True)
        rel = f"{k[0]}/{k[1]}.wav"
        write_wav(f"{out}/{rel}", frames)
        rows.append({"file": rel, "excerpt": k[0], "variant": k[1], "gain_db": round(gain[k], 2),
                     "loudness_before": round(loud[k], 2), "loudness_after": round(loud[k] + gain[k], 2),
                     "peak_after_dbfs": round(20 * np.log10(peak[k]) + gain[k], 2),
                     "last_100ms_peak_dbfs": round(tail_db, 1), "seconds": round(len(frames) / SR, 3),
                     "bytes": os.path.getsize(f"{out}/{rel}"),
                     "sha256": hashlib.sha256(open(f"{out}/{rel}", "rb").read()).hexdigest()})
    with open(f"{out}/files.tsv", "w") as f:
        f.write("\t".join(rows[0]) + "\n")
        for r in rows:
            f.write("\t".join(str(v) for v in r.values()) + "\n")
    json.dump({"target_loudness": round(target, 2), "rows": rows}, open(f"{work}/listening.json", "w"), indent=1)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(*sys.argv[1:5])
