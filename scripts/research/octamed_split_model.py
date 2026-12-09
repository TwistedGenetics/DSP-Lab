"""EXPERIMENTAL reference model of OctaMED's 5-8 channel ("split channel") playback, for TASK.md section 6.

Reference only: DSP-Lab research code, not a product algorithm, not integrated anywhere. It exists to compare an
OctaMED-authentic mix against Twisted Tracker's 8CH GRIT (unchanged) and its A500 model.

Every behaviour is tagged with its evidence:
  [P] primary documentation: OctaMED V4 manual (RBF Software; channel splitting, pp. 25-27) and the OctaMED V2.0
      document read in round 12: pairs (0-4) (1-5) (2-6) (3-7) share one Paula channel and one volume register;
      5ch splits only the 0-4 pair, 6ch adds 1-5, 7ch adds 2-6, 8ch splits all four; samples are halved on load in
      5-8 channel modes; 4ch mode does no software mixing; HQ "enhanced sound quality ... the playing speed slows".
  [S] secondary text of the OctaMED Soundstudio manual (AmigaGuide, read through search indexing of two mirrors, not
      in full): "5 - 8 channel mode uses a frequency of 15768 Hz in non-HQ mode, and 28867 Hz in HQ mode".
  [D] derived here: 15768 Hz and 28867 Hz are the NTSC Paula clock 3 579 545 Hz divided by periods 227 and 124
      (15 769 Hz, 28 867 Hz). A PAL Amiga (3 546 895 Hz) at the same periods would mix at 15 625 Hz and 28 604 Hz.
  [A] assumption, not documented: the mixer reads each split track with no interpolation (truncating position,
      as 68000 mixers did); halving is an arithmetic shift (floor); the pair's 7-bit values add exactly in 8 bits;
      Paula's volume (0..64) scales the 8-bit DAC output linearly with no further quantisation; an unsplit channel
      plays its (halved) sample by DMA at the note's own period.

Model: per Paula channel, either the DMA path (one track, its own volume) or the split path (two tracks resampled
to the mixing rate, 7-bit + 7-bit = 8-bit sum, ONE shared volume applied by Paula AFTER the sum). Each Paula channel
is a zero-order hold at its own rate, rendered at OS x 48 kHz and decimated to 48 kHz with a long low-pass (so the
staircase's images above 24 kHz do not fold back), then put hard left or right. No output filter (compare like
with like before any A500 filter).
"""
from __future__ import annotations
import numpy as np
from scipy.signal import resample_poly

NTSC, PAL = 3579545.0, 3546895.0
MIX_PERIOD = {"standard": 227, "hq": 124}        # [D]
PAIRS = [(0, 4), (1, 5), (2, 6), (3, 7)]         # [P]
SPLIT_BY_MODE = {4: [], 5: [0], 6: [0, 1], 7: [0, 1, 2], 8: [0, 1, 2, 3]}   # Paula channels split per mode [P]
SIDE = {0: "L", 1: "R", 2: "R", 3: "L"}          # Amiga L-R-R-L by Paula channel (hardware)
OS = 8
FS = 48000


def staircase(values, rate, n_out):
    """values held at `rate` Hz, sampled at OS * FS (sample-and-hold), n_out samples at FS after decimation"""
    t = np.arange(n_out * OS) / (FS * OS)
    idx = np.minimum((t * rate).astype(np.int64), len(values) - 1)
    hi = values[idx].astype(np.float64)
    return resample_poly(hi, 1, OS, window=("kaiser", 12.0))[:n_out]


def read_track(x, step, n):
    """n values of a sample read with no interpolation at `step` source frames per mix sample [A]"""
    pos = np.arange(n) * step
    out = np.zeros(n, dtype=np.float64)
    ok = pos < len(x)
    out[ok] = x[pos[ok].astype(np.int64)]
    return out


def load(x, halved, quantise):
    """a sample (float, -1..1) as the player holds it, in 8-bit units: rounded to 8 bits [A: nearest] and, if halved,
    shifted right one bit [A: floor]; quantise=False: the same scaling in floating point (the error-free reference)"""
    if quantise:
        s8 = to_s8(x).astype(np.int16)
        return (np.right_shift(s8, 1) if halved else s8).astype(np.float64)
    return x * 127.0 / (2.0 if halved else 1.0)


def render(tracks, mode=8, quality="standard", clock=NTSC, seconds=1.0, halve_unsplit=True, quantise=True):
    """tracks: dict track -> (float sample -1..1, note_rate_hz, volume 0..64). Returns (L, R) at 48 kHz.
    quantise=False: the same path in floating point (no 8-bit rounding, no floor): the model's own reference."""
    n_out = int(seconds * FS)
    L, R = np.zeros(n_out), np.zeros(n_out)
    fmix = clock / MIX_PERIOD[quality]
    for ch, (a, b) in enumerate(PAIRS):
        split = ch in SPLIT_BY_MODE[mode]
        if split:
            nmix = int(seconds * fmix) + 2
            acc = np.zeros(nmix)
            vols = []
            for t in (a, b):
                if t not in tracks:
                    continue
                x, rate, vol = tracks[t]
                acc += read_track(load(x, True, quantise), rate / fmix, nmix)   # 7 + 7 bits: exact in 8 [A]
                vols.append(vol)
            if not vols:
                continue
            vol = vols[-1]                               # [P] one register for the pair: the last one set wins
            y = staircase(acc / 128.0, fmix, n_out) * (vol / 64.0)
        else:
            if a not in tracks:
                continue
            x, rate, vol = tracks[a]
            y = staircase(load(x, halve_unsplit and mode > 4, quantise) / 128.0, rate, n_out) * (vol / 64.0)
        if SIDE[ch] == "L":
            L += y
        else:
            R += y
    return L, R


def to_s8(x):
    """float in -1..1 to the 8-bit sample an Amiga would hold (round to nearest)"""
    return np.clip(np.round(x * 127.0), -128, 127).astype(np.int8)
