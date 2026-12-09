"""Synthetic test materials and scenario files for the outgoing-voice anti-click study (product test 05).

Deterministic; no owner material is used. Every material is 16-bit mono at RATE (the instrument's C-3 rate).
  BASS   55 Hz sine, sustained 1.5 s (5 ms raised-cosine ends)
  BASSH  55 Hz with 12 harmonics at 1/k (a bright sustained bass)
  KICK   180 -> 48 Hz sweep, 220 ms, starts at zero
  SNARE  190 Hz body + noise, 180 ms
  BREAK  one synthetic bar (kick, hats, snare, ghost notes), 1.45 s
  CHOPA  the break from the middle of its first kick (starts away from zero)
  CHOPB  the break from the middle of its first snare (starts away from zero)
"""
from __future__ import annotations
import sys
import numpy as np

RATE = 32000
NAMES = ["BASS", "BASSH", "KICK", "SNARE", "BREAK", "CHOPA", "CHOPB"]
MODELS = {"CLEAN": ("CLEAN", -1, -1), "CLEAN16": ("CLEAN", 0, -1), "A500": ("A500", -1, -1), "A500NOGRIT": ("A500", -1, 0),
          "A1200": ("A1200", -1, -1), "S950": ("S950", -1, -1), "S1000": ("S1000", -1, -1)}


def _ends(x, n):
    w = 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n)
    x = x.copy(); x[:n] *= w; x[-n:] *= w[::-1]
    return x


def kick(rng):
    t = np.arange(int(0.22 * RATE)) / RATE
    f = 48 + 132 * np.exp(-t / 0.03)
    ph = 2 * np.pi * np.cumsum(f) / RATE
    x = np.sin(ph) * np.exp(-t / 0.07)
    x[: int(0.002 * RATE)] += 0.25 * rng.standard_normal(int(0.002 * RATE)) * np.linspace(1, 0, int(0.002 * RATE))
    x[0] = 0.0
    return x


def snare(rng):
    t = np.arange(int(0.18 * RATE)) / RATE
    n = rng.standard_normal(t.size)
    n = n - np.concatenate(([0.0], n[:-1])) * 0.85
    x = 0.6 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.035) + 0.5 * n * np.exp(-t / 0.05)
    x[0] = 0.0
    return x


def hat(rng):
    t = np.arange(int(0.04 * RATE)) / RATE
    n = rng.standard_normal(t.size)
    n = n - np.concatenate(([0.0], n[:-1]))
    return 0.25 * n * np.exp(-t / 0.008)


def materials():
    rng = np.random.default_rng(20261209)
    t = np.arange(int(1.5 * RATE)) / RATE
    out = {}
    out["BASS"] = _ends(np.sin(2 * np.pi * 55 * t), int(0.005 * RATE))
    h = sum(np.sin(2 * np.pi * 55 * k * t) / k for k in range(1, 13))
    out["BASSH"] = _ends(h / np.max(np.abs(h)), int(0.005 * RATE))
    out["KICK"] = kick(rng); out["SNARE"] = snare(rng)
    slot = int(0.18 * RATE)
    br = np.zeros(8 * slot + int(0.01 * RATE))
    k, s = out["KICK"], out["SNARE"]
    for i, what in enumerate("K.S..KS."):
        hh = hat(rng); br[i * slot: i * slot + hh.size] += hh
        src = k if what == "K" else s if what == "S" else None
        if src is not None:
            n = min(src.size, br.size - i * slot); br[i * slot: i * slot + n] += src[:n]
    out["BREAK"] = br
    out["CHOPA"] = br[int(0.0125 * RATE):]              # inside the first kick, near a crest
    out["CHOPB"] = br[2 * slot + int(0.004 * RATE):]    # inside the first snare
    res = {}
    for n in NAMES:
        x = 0.8 * out[n] / np.max(np.abs(out[n]))
        res[n] = np.round(x * 32767).astype("<i2")
    return res


def main(out):
    m = materials()
    lines = []
    for i, n in enumerate(NAMES):
        m[n].tofile(f"{out}/mat/{n}.s16"); lines.append(f"inst {i + 1} {out}/mat/{n}.s16 {RATE}")
    stems = list(lines); val = list(lines)
    for mk, (model, eight, grit) in MODELS.items():
        for env in (0, 1):
            for i, n in enumerate(NAMES):
                stems.append(f"render P_{mk}_e{env}_{n} {model} {eight} {grit} {env} 125 6 8 2.3 p:4:0:{i + 1}:-1")
                stems.append(f"render J_{mk}_e{env}_{n} {model} {eight} {grit} {env} 125 6 8 2.3 j:4800:37:{i + 1}")
            # what the engine does today (hard cut), for validating the composition
            val.append(f"render V1_{mk}_e{env} {model} {eight} {grit} {env} 125 6 8 2.3 p:4:0:1:-1 p:6:0:3:-1 p:8:0:4:-1")
            val.append(f"render V2_{mk}_e{env} {model} {eight} {grit} {env} 125 1 8 2.3 " + " ".join(f"p:{8 + 2 * k}:0:3:-1" for k in range(8)))
            val.append(f"render V3_{mk}_e{env} {model} {eight} {grit} {env} 125 6 8 2.3 p:4:0:5:-1 p:6:0:6:-1 p:7:0:7:-1 p:8:0:2:-1")
            val.append(f"render V4_{mk}_e{env} {model} {eight} {grit} {env} 125 6 8 2.3 j:4800:37:1 o:14400:37")
            val.append(f"render V5_{mk}_e{env} {model} {eight} {grit} {env} 125 6 8 2.3 " + " ".join(f"j:{4800 + 2880 * k}:{37 + k}:2" for k in range(6)))
            val.append(f"render V6_{mk}_e{env} {model} {eight} {grit} {env} 125 6 8 2.3 j:4800:37:1 a:14400")
            val.append(f"render V7_{mk}_e{env} {model} {eight} {grit} {env} 125 6 8 2.3 p:4:0:1:-1 s:38400")
    open(f"{out}/stems.txt", "w").write("\n".join(stems) + "\n")
    open(f"{out}/val.txt", "w").write("\n".join(val) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
