"""Round 16 CP3 (R3-TB3; ROUND_16.md s10): offline STOP with reverb and delay, through the product engine.

DSP-Lab's side of "STOP with effects": does STOP (today, and with the experimental STOP release study at 2 and 3 ms)
keep the intentional reverb and delay tails, and what does the release change? Renders the production Player (mixer,
returns and safety limiter included) with the product's ready-made returns (A = reverb, B = delay) fed by post-fader
sends (scenario_render TT_SENDS). Synthetic material only; no listening claim.

Driver: scenario_render built against the read-only product at the Test Build 3 source (`411fc73`; app source =
`b93777f`) with TAIL_STUDY=ON (see the study document for the build lines).

Run: python scripts/product/twisted_tracker/pb008_r16_stop_effects.py <scenario_render> <work dir> <out.json>
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pb008_r15_engine as E  # noqa: E402

SR = 48000
LINE = 5760                     # 125 BPM, speed 6
STOP = 12 * LINE + 1237         # STOP between ticks, 1.47 s in: notes sounding, tails building
SECONDS = 6.0
STUDIES = {"off": {}, "stop2": {"TT_STOPREL": "2,0"}, "stop3": {"TT_STOPREL": "3,0"}}
SENDS = {"dry": "0:0:0,1:0:0", "reverb": "0:0.6:0,1:0.6:0", "delay": "0:0:0.6,1:0:0.6", "both": "0:0.6:0.3,1:0.3:0.6"}
WINDOWS_MS = ((0, 5), (5, 50), (50, 500), (500, 2000), (2000, 4000))


def instruments(d: pathlib.Path) -> list[str]:
    d.mkdir(parents=True, exist_ok=True)
    t = np.arange(2 * SR) / SR
    # 1: a sustained tone, looped (a pad held through STOP); 2: a short decaying hit (a drum), retriggered every line
    tone = 0.4 * np.sin(2 * np.pi * 220 * t) + 0.1 * np.sin(2 * np.pi * 660 * t)
    E.s16(tone).tofile(d / "tone.s16")
    rng = np.random.default_rng(20261211)      # fixture noise only (DSP-Lab study seed, not an experiment stream)
    hit = rng.standard_normal(SR // 4) * np.exp(-np.arange(SR // 4) / (0.03 * SR)) * 0.5
    E.s16(hit).tofile(d / "hit.s16")
    return [f"inst 1 {d}/tone.s16 {SR} loop=0:{2 * SR}", f"inst 2 {d}/hit.s16 {SR}"]


def line(model: str, stop: bool) -> str:
    ev = ["p:0:0:1:-1"] + [f"p:{k}:1:2:-1" for k in range(0, 15)]
    if stop:
        ev.append(f"s:{STOP}")
    return f"render r {model} -1 -1 0 125 6 2 {SECONDS} " + " ".join(ev)


def render(binary: str, d: pathlib.Path, model: str, sends: str, study: str, stop: bool = True,
           extra: dict | None = None) -> np.ndarray:
    env = dict(STUDIES[study], TT_SENDS=SENDS[sends], **(extra or {}))
    return E.run(binary, instruments(d), [line(model, stop)], str(d), env)[0]["r"]


def energy(x: np.ndarray, a_ms: float, b_ms: float) -> float:
    a, b = STOP + int(a_ms * SR / 1000), STOP + int(b_ms * SR / 1000)
    return float(np.sum(x[a:b] ** 2))


def db(a: float, b: float) -> float:
    return float(10 * np.log10(max(a, 1e-30) / max(b, 1e-30)))


def decay_ms(x: np.ndarray, below_db: float = -60.0) -> float | None:
    """Time after STOP until the 10 ms RMS stays below `below_db` relative to the 50 ms before STOP."""
    ref = np.sqrt(np.mean(x[STOP - SR // 20:STOP] ** 2))
    w = SR // 100
    env = np.array([np.sqrt(np.mean(x[i:i + w] ** 2)) for i in range(STOP, len(x) - w, w)])
    over = np.nonzero(20 * np.log10(np.maximum(env, 1e-30) / max(ref, 1e-30)) > below_db)[0]
    return None if len(over) == 0 else float((over[-1] + 1) * 10)


def sha(x: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(x, dtype="<f4").tobytes()).hexdigest()


def main(argv: list[str]) -> int:
    binary, work, out = argv[1], pathlib.Path(argv[2]), pathlib.Path(argv[3])
    res: dict = {"study": "R3-TB3 offline STOP with reverb and delay", "sr": SR, "stop_sample": STOP,
                 "windows_ms_after_stop": WINDOWS_MS, "sends": SENDS, "studies": STUDIES, "clean": {}, "heritage": {}}
    for sends in SENDS:
        row = {}
        for st in STUDIES:
            x = render(binary, work / f"clean_{sends}_{st}", "CLEAN", sends, st)
            row[st] = {"energy_after_stop": [energy(x, a, b) for a, b in WINDOWS_MS],
                       "decay_to_minus60_ms": decay_ms(x), "sha256": sha(x)}
        for st in ("stop2", "stop3"):
            row[st]["vs_off_db"] = [db(e, o) for e, o in zip(row[st]["energy_after_stop"], row["off"]["energy_after_stop"])]
        res["clean"][sends] = row
    # the wet tail itself: each send configuration against the dry render, window by window (today's STOP)
    dry = res["clean"]["dry"]
    for sends in ("reverb", "delay", "both"):
        for st in STUDIES:
            r = res["clean"][sends][st]
            r["over_dry_db"] = [db(e, d) for e, d in zip(r["energy_after_stop"], dry[st]["energy_after_stop"])]
    # host block size: the same renders with chunks of 1..512 samples from a fixed sequence (TT_BLOCKRND)
    res["varying_blocks"] = {}
    for st in ("off", "stop3"):
        fixed = render(binary, work / f"clean_both_{st}_fixed", "CLEAN", "both", st, extra={"TT_BLOCK": "512"})
        vary = render(binary, work / f"clean_both_{st}_vary", "CLEAN", "both", st,
                      extra={"TT_BLOCK": "512", "TT_BLOCKRND": "20261211"})
        res["varying_blocks"][st] = {"max_abs_diff": float(np.max(np.abs(fixed - vary))),
                                     "identical": bool(np.array_equal(fixed, vary))}
    # heritage protection: the study (heritage 0) must leave a heritage engine bit-identical, effects included
    for model in ("A1200", "S950"):
        h = {st: sha(render(binary, work / f"{model}_both_{st}", model, "both", st)) for st in STUDIES}
        res["heritage"][model] = {"sha256": h, "identical": len(set(h.values())) == 1}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    for sends, row in res["clean"].items():
        print(sends, {st: v["decay_to_minus60_ms"] for st, v in row.items()})
    print("varying blocks", res["varying_blocks"])
    print("heritage", {m: v["identical"] for m, v in res["heritage"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
