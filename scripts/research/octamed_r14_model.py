"""EXPERIMENTAL reference model of OctaMED's 5-8 channel ("split channel") playback, round 14 (TASK.md section 8).

Reference only: DSP-Lab research code. Not a product algorithm, not a default, not integrated anywhere; Twisted
Tracker's 8CH GRIT is unchanged. It refines round 13's model (octamed_split_model.py, kept as it was) with what the
player's own source code shows.

Evidence tags (details and URLs: docs/OCTAMED_AUTHENTIC_EXPERIMENT_R14.md):
  [V]  VERIFIED by reading the player source: "pro8player.a" 6.0 (08.03.1995, Teijo Kinnunen / RBF Software, the
       5-8 channel routine shipped to programmers), cross-checked where possible against the 1992 OctaMED 8-channel
       routine in Bryan Ford's MultiPlayer (med8play.asm). Read, not executed: no hardware or emulator run.
  [M]  primary manual text (OctaMED V4 manual pp. 25-27; OctaMED V2.0 doc), as cited in round 13.
  [H]  Amiga Hardware Reference Manual clock constants (PAL 3 546 895, NTSC 3 579 545 ticks per second).
  [D]  derived here by arithmetic from [V]/[H] values.
  [A]  assumption (not documented anywhere found): stated where used.
  [B]  approach B: a deliberate modern departure (independent track volume), not historical.

Split channel (one Paula channel playing a pair of tracks), as pro8player does it:
  - Paula plays a software buffer at period 227 (standard) or 124 (HQ)  [V]; the rate is clock / period, so it
    differs between PAL and NTSC  [H][D].
  - one buffer per player tick; its length in bytes comes from the song tempo 1..10: standard 2*(110..200),
    HQ 4*(101..183), SLOWHQ (V2-4 compatibility flag) 4*(110..200)  [V].
  - each track is read with NO interpolation: a 16.16 position, step = 4 * floor(P * 16384 / note period) / 65536
    (P = 227 or 124)  [V]; the fractional position is dropped at the end of every buffer  [V].
  - if a buffer would reach the sample's last byte, the WHOLE buffer is silent and the note stops (one-shot), or the
    buffer starts again at the repeat start (looped)  [V].
  - the two bytes are added with an 8-bit add that wraps (no saturation)  [V]; samples are halved when loaded in
    5-8 channel mode  [M]; the halving's rounding is [A] (floor by default; "nearest" and "trunc" selectable).
  - ONE volume byte per Paula channel, shared by both tracks of the pair, written to AUDxVOL once per buffer  [V].
    A new instrument number sets it to 64 (instruments' default volumes are ignored)  [V][M]; command 0C sets it  [V].
    Row order  [V]: instrument numbers of all tracks first (each writes 64), then the row's commands for all tracks in
    track order, so a 0C beats an instrument reset on the same row and the higher track's 0C wins.
  - Paula's volume scales the 8-bit output linearly, 0..64  [A: ideal linear, as emulators assume].
Unsplit channel (DMA): one track, its own period, the sample bytes as stored (halved if loaded in 5-8 mode)  [V][M].
4-channel songs use the 4-channel player: no mixing, no halving, a volume per track  [M].

Not modelled  [A]: the player's fixed latency (state of tick k is heard one to two buffers later, and split channels
lag DMA channels by about a buffer); Paula's volume PWM; memory beyond a sample's end (read as zeros); volume slides
(the slide's starting value differs between the two source versions as read: UNKNOWN, see the doc); MIDI, synth and
hybrid instruments; finetune; 0C hex/decimal parameter encoding (volumes are given as plain numbers here).

Output: each Paula channel as a zero-order hold at its own rate, rendered at OS x 48 kHz and decimated to 48 kHz;
Amiga L-R-R-L sides; stereo narrowing after the mix (the product's formula, separation 0..1); optionally the A500
output stage (RC low-pass 4.42 kHz, first order, plus a 5.2 Hz DC block), implemented here from the documented
values (Richter, "Amiga Paula vs. System Theory") so that the model can be heard next to the product's A500 output.
"""
from __future__ import annotations
import numpy as np
from scipy.signal import bilinear, lfilter, resample_poly

CLOCK = {"PAL": 3546895.0, "NTSC": 3579545.0}                       # [H]
MIX_PERIOD = {"standard": 227, "hq": 124}                           # [V] pro8player 6.0; 227 also in the 1992 routine
SIZES_STD = (110, 120, 130, 140, 150, 160, 170, 180, 190, 200)      # [V] buffer bytes / 2, tempo 1..10
SIZES_HQ = (101, 110, 119, 128, 137, 146, 156, 165, 174, 183)       # [V] buffer bytes / 4, tempo 1..10 (HQ)
PAIRS = [(0, 4), (1, 5), (2, 6), (3, 7)]                            # [M] tracks sharing a Paula channel
SPLIT_BY_MODE = {4: [], 5: [0], 6: [0, 1], 7: [0, 1, 2], 8: [0, 1, 2, 3]}   # [M] split Paula channels per mode
SIDE = {0: "L", 1: "R", 2: "R", 3: "L"}                              # Amiga L-R-R-L (hardware)
# ProTracker / MED period table, finetune 0, C-1..B-3 (semitone -24..+11 from C-3)
PT_PERIODS = (856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453,
              428, 404, 381, 360, 339, 320, 302, 285, 269, 254, 240, 226,
              214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113)
FS = 48000
OS = 8


def period_of(semis):
    """note period for a semitone offset from C-3 (-24..+11)"""
    return PT_PERIODS[semis + 24]


def tempo_index(tempo):
    """[V] _SetTempo: tempo <= 0 or > 9 is treated as 10"""
    return tempo if 1 <= tempo <= 9 else 10


def buffer_bytes(tempo, quality="standard", slowhq=False):
    """[V] mix buffer length in bytes (= mix samples) for one tick"""
    i = tempo_index(tempo) - 1
    if quality == "standard":
        return 2 * SIZES_STD[i]
    return 4 * (SIZES_STD[i] if slowhq else SIZES_HQ[i])


def mix_rate(quality="standard", clock="PAL"):
    return CLOCK[clock] / MIX_PERIOD[quality]


def tick_seconds(tempo, quality="standard", clock="PAL", slowhq=False):
    return buffer_bytes(tempo, quality, slowhq) / mix_rate(quality, clock)


def step16(period, quality="standard"):
    """[V] per-mix-sample step in 16.16 fixed point: divu gives floor(P*16384/period), then * 4"""
    return 4 * ((MIX_PERIOD[quality] * 16384) // int(period))


def advance(period, quality, nbytes):
    """[V] whole source bytes consumed by one buffer (the fraction is dropped at the buffer's end)"""
    return (step16(period, quality) * nbytes) >> 16


def to_s8(x):
    """float -1..1 to the 8-bit sample an Amiga holds (round to nearest) [A]"""
    return np.clip(np.round(np.asarray(x, dtype=np.float64) * 127.0), -128, 127).astype(np.int16)


def halve(s8, rounding="floor"):
    """[M] halved on load in 5-8 channel mode; the rounding is [A]: floor (arithmetic shift), nearest, or trunc"""
    s8 = np.asarray(s8, dtype=np.int16)
    if rounding == "floor":
        return np.right_shift(s8, 1)
    if rounding == "trunc":
        return (np.sign(s8) * (np.abs(s8) // 2)).astype(np.int16)
    if rounding == "nearest":
        return np.floor(s8 / 2.0 + 0.5).astype(np.int16)
    raise ValueError(rounding)


def wrap8(v):
    """[V] the 8-bit add: two's-complement wrap-around, no saturation"""
    return ((np.asarray(v, dtype=np.int32) + 128) % 256) - 128


def fill_split(data, pos, period, quality, nbytes, loop=None):
    """One buffer of one track on a split channel, as pro8player's fillbuf reads it [V].
    data: the stored sample bytes (int); pos: start index (None = not playing); loop: (start, length) or None.
    Returns (bytes read, new position or None)."""
    if pos is None or not period:
        return np.zeros(nbytes, dtype=np.int32), None
    st = step16(period, quality)
    adv = (st * nbytes) >> 16
    end = (loop[0] + loop[1]) if loop else len(data) - 1
    if pos + adv - end >= 0:                     # this buffer would reach the end
        if not loop:
            return np.zeros(nbytes, dtype=np.int32), None     # the whole buffer is silent; the note stops
        pos = loop[0]
    idx = pos + ((np.arange(nbytes, dtype=np.int64) * st) >> 16)
    ext = np.concatenate([np.asarray(data, dtype=np.int32), np.zeros(int(idx[-1]) + 2, dtype=np.int32)])   # [A] zeros past the end
    return ext[idx], pos + adv


def _hold(values, rate, n_hi, start_hi=0):
    """values held at `rate` Hz from hi-res index start_hi, n_hi samples at OS*FS"""
    out = np.zeros(n_hi)
    t = np.arange(n_hi - start_hi) / (FS * OS)
    idx = (t * rate).astype(np.int64)
    ok = idx < len(values)
    out[start_hi:][ok] = values[idx[ok]]
    return out


def _decimate(hi, n_out):
    return resample_poly(hi, 1, OS, window=("kaiser", 12.0))[:n_out]


def a500_stage(L, R):
    """A500 output stage as documented (RC low-pass 4.42 kHz, first order; 5.2 Hz one-pole DC block); bilinear,
    no prewarping. An independent implementation of the documented values, not the product's code."""
    b, a = bilinear([1.0], [1.0 / (2 * np.pi * 4420.0), 1.0], fs=FS)
    k = 1.0 - np.exp(-2 * np.pi * 5.2 / FS)
    out = []
    for x in (L, R):
        y = lfilter(b, a, x)
        lp = lfilter([k], [1.0, -(1.0 - k)], y)
        out.append(y - lp)
    return out


def render_song(song, quality="standard", clock="PAL", volume="A", rounding="floor", halve_unsplit=True,
                sep=0.2, output="a500", quantise=True, lead=0.02, slowhq=False, trace=None):
    """Render a song through the model. Returns (L, R) at 48 kHz.

    song: dict(tracks=4..8, tempo=1..10, speed=ticks per line, lines=int, seconds=float,
               instruments={k: float array -1..1 (or (array, (loop_start, loop_len)))},
               events=[(line, track, instr or 0, semitone offset from C-3 or None, volume 0..64 or None)])
    volume: "A" = one shared register per Paula channel [V]; "B" = each track's own volume, applied in software to
            its halved 7-bit value before the 8-bit pair sum (rounded to nearest), Paula register fixed at 64 [B].
    quantise=False: the same path without 8-bit rounding, halving rounding, wrap or volume rounding (the model's own
            error-free reference; timing, buffers and reads identical).
    trace: optional dict filled with per-tick register / track volumes ("vol_A": {ch: [...]}, "track_vol": {t: [...]}).
    """
    mode = int(song["tracks"])
    split = SPLIT_BY_MODE[mode]
    fmix = mix_rate(quality, clock)
    nb = buffer_bytes(song["tempo"], quality, slowhq)
    tick_s = nb / fmix
    n_out = int(round((song["seconds"] + lead) * FS))
    n_hi = n_out * OS
    lead_hi = int(round(lead * FS * OS))
    n_ticks = int(np.ceil(song["seconds"] / tick_s))

    cache = {}

    def stored(k, halved):
        if (k, halved) in cache:
            return cache[(k, halved)]
        x = song["instruments"][k]
        x, lp = (x if isinstance(x, tuple) else (x, None))
        if quantise:
            s8 = to_s8(x)
            cache[(k, halved)] = ((halve(s8, rounding) if halved else s8).astype(np.int32), lp)
        else:
            cache[(k, halved)] = (np.asarray(x, dtype=np.float64) * 127.0 / (2.0 if halved else 1.0), lp)
        return cache[(k, halved)]

    ev = {}
    for e in song["events"]:
        ev.setdefault(e[0], []).append(e)
    for v in ev.values():
        v.sort(key=lambda e: e[1])
    st = {t: {"instr": 0, "pos": None, "period": 0, "vol": 64, "start_tick": None} for t in range(8)}
    reg = {ch: 64 for ch in range(4)}
    if trace is not None:
        trace.update({"vol_A": {ch: [] for ch in range(4)}, "track_vol": {t: [] for t in range(8)}})
    mixed = {ch: [] for ch in split}
    vols = {ch: [] for ch in split}
    dma_notes = {t: [] for t in range(8)}          # (tick, instr, period) per unsplit track
    dma_vols = {t: [] for t in range(8)}
    for k in range(n_ticks):
        if k % song["speed"] == 0 and (k // song["speed"]) in ev:
            row = ev[k // song["speed"]]
            for (_, t, ins, semis, vol) in row:      # [V] instrument numbers first, all tracks
                if ins:
                    st[t]["instr"] = ins
                    st[t]["vol"] = 64
                    reg[t % 4] = 64
            for (_, t, ins, semis, vol) in row:      # [V] then the row's commands, in track order
                if vol is not None:
                    st[t]["vol"] = int(vol)
                    reg[t % 4] = int(vol)
            for (_, t, ins, semis, vol) in row:      # then the notes
                if semis is not None and st[t]["instr"]:
                    st[t]["pos"], st[t]["period"], st[t]["start_tick"] = 0, period_of(semis), k
                    dma_notes[t].append((k, st[t]["instr"], period_of(semis)))
        if trace is not None:
            for ch in range(4):
                trace["vol_A"][ch].append(reg[ch])
            for t in range(8):
                trace["track_vol"][t].append(st[t]["vol"])
        for t in range(8):
            dma_vols[t].append(reg[t % 4] if volume == "A" else st[t]["vol"])
        for ch in split:
            acc = np.zeros(nb)
            for t in PAIRS[ch]:
                s = st[t]
                if s["pos"] is None or not s["instr"]:
                    continue
                data, lp = stored(s["instr"], True)
                b, s["pos"] = fill_split(data, s["pos"], s["period"], quality, nb, lp) if quantise else \
                    _fill_float(data, s["pos"], s["period"], quality, nb, lp)
                if volume == "B":
                    b = np.round(b * s["vol"] / 64.0) if quantise else b * s["vol"] / 64.0   # [B]
                acc = acc + b
            mixed[ch].append(wrap8(acc) if quantise else acc)
            vols[ch].append(np.full(nb, reg[ch] if volume == "A" else 64))
    L, R = np.zeros(n_out), np.zeros(n_out)
    for ch in range(4):
        if ch in split:
            y = np.concatenate(mixed[ch]).astype(np.float64) / 128.0 * np.concatenate(vols[ch]) / 64.0
            hi = _hold(y, fmix, n_hi, lead_hi)
        else:
            hi = np.zeros(n_hi)
            t = PAIRS[ch][0]
            notes = dma_notes[t]
            for j, (k0, ins, per) in enumerate(notes):
                k1 = notes[j + 1][0] if j + 1 < len(notes) else n_ticks
                data, lp = stored(ins, halve_unsplit and mode > 4)
                h0 = lead_hi + int(round(k0 * tick_s * FS * OS))
                h1 = min(n_hi, lead_hi + int(round(k1 * tick_s * FS * OS)))
                seg = _hold(np.asarray(data, dtype=np.float64) / 128.0, CLOCK[clock] / per, h1 - h0)
                hi[h0:h1] = seg
            gain = np.ones(n_hi)
            for kk in range(n_ticks):
                a0 = lead_hi + int(round(kk * tick_s * FS * OS)); a1 = min(n_hi, lead_hi + int(round((kk + 1) * tick_s * FS * OS)))
                gain[a0:a1] = dma_vols[t][kk] / 64.0
            hi = hi * gain
        y = _decimate(hi, n_out)
        pos = (-1.0 if SIDE[ch] == "L" else 1.0) * sep
        L += y * (1.0 - pos) * 0.5
        R += y * (1.0 + pos) * 0.5
    if output == "a500":
        L, R = a500_stage(L, R)
    return L, R


def _fill_float(data, pos, period, quality, nbytes, loop=None):
    """fill_split without integer data (the reference path): identical positions, no rounding"""
    if pos is None or not period:
        return np.zeros(nbytes), None
    st = step16(period, quality)
    adv = (st * nbytes) >> 16
    end = (loop[0] + loop[1]) if loop else len(data) - 1
    if pos + adv - end >= 0:
        if not loop:
            return np.zeros(nbytes), None
        pos = loop[0]
    idx = pos + ((np.arange(nbytes, dtype=np.int64) * st) >> 16)
    ext = np.concatenate([np.asarray(data, dtype=np.float64), np.zeros(int(idx[-1]) + 2)])
    return ext[idx], pos + adv
