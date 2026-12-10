"""Round 16 s5 (PB-008) and TASK.md s3: the fixed anti-click release candidates (0.5 / 2 / 3 ms, raised cosine,
skipUnsounded) against ROUND_16.md s5's preservation list, through the product engine, by build.

Builds (scenario_render, PRODUCT_TEST_TWISTED_TRACKER_09.md s10; round 16 driver hooks TT_BLOCKRND, TT_ALLOC, TT_STATS):
  base = Paula-s-Revenge 7657b14 (checkpoint 7 before f741f1f: the checkpoint 6 / Test Build 2 engine, 24 quick slots)
  head = Paula-s-Revenge f80ab40 (b3.1/checkpoint-7 now: f741f1f put round15_candidate.diff in, byte-identical)

Method. For each scenario, model and rate, "off" (no study: production) and "on" (a release length) are rendered.
D = on - off is everything the study adds. The incoming note is preserved exactly (timing, attack, pitch, amplitude, no
gain reduction) when D does not depend on it: the same scenario is rendered with different incoming notes (X) and D_X
is compared across X. In CLEAN, D must also be zero outside each release window [e - 2, e + L + 2 ms]. Other checks:
repeat renders bit-identical; same-sample event order has the same effect with and without the study; on renders
bit-identical over block sizes and varying blocks (live) against 1024 (Bounce.cpp's offline block); no allocation,
free, mutex lock or write() inside Player::render (glibc interposition; spin locks and other syscalls are not seen).

Run: python scripts/product/twisted_tracker/pb008_r16_release_preservation.py <base scenario_render> <head scenario_render>
         <work dir> <out.json> [--quick]
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np

MAT_SR = 48000
RATES = (44100, 48000, 96000, 192000)
MODELS = {"CLEAN": "CLEAN -1 -1", "A500": "A500 -1 -1", "A500_grit_off": "A500 -1 0", "S950": "S950 -1 -1"}   # model eight grit
LIMIT = 0.9             # Player::outputStage's safety limiter acts above this peak (instant down, back over ~150 ms)
RELEASES = (0.5, 2.0, 3.0)
TOL_IND = 1e-6          # float32 summation rounding at these levels is below 1e-7; -120 dBFS
SECONDS = 0.6


def s16(x):
    return np.clip(np.round(np.asarray(x) * 32767.0), -32768, 32767).astype("<i2")


def material(d: pathlib.Path) -> list[str]:
    """1 sub (55 Hz), 2 saw (220 Hz, naive), 3 noise hit (seeded, 60 ms decay), 4 tone (1 kHz); 2 s at 48 kHz."""
    d.mkdir(parents=True, exist_ok=True)
    t = np.arange(2 * MAT_SR) / MAT_SR
    rng = np.random.default_rng(20261210)
    s16(0.5 * np.sin(2 * np.pi * 55 * t)).tofile(d / "sub.s16")
    s16(0.35 * (2.0 * ((220 * t) % 1.0) - 1.0)).tofile(d / "saw.s16")
    s16(0.5 * rng.standard_normal(t.size).clip(-2, 2) / 2 * np.exp(-t / 0.06)).tofile(d / "hit.s16")
    s16(0.4 * np.sin(2 * np.pi * 1000 * t)).tofile(d / "tone.s16")
    return [f"inst {k} {d}/{n}.s16 {MAT_SR}" for k, n in ((1, "sub"), (2, "saw"), (3, "hit"), (4, "tone"))]


def scenarios(sr: int) -> dict:
    """name -> (tracks, event list with {X} for the incoming instrument, tail event samples, incoming variants, kind)."""
    line = round(0.12 * sr)                       # tempo 125, speed 6
    t0, t1 = round(0.01 * sr) + 3, round(0.2 * sr) + 37
    ts = line + 1234
    burst_a = " ".join(f"p:0:{k}:{k % 3 + 1}:-1" for k in range(16))
    burst_b = " ".join(f"p:1:{k}:{{X}}:-1" for k in range(16))
    quiet_a = " ".join(f"p:0:{k}:{k % 3 + 1}:3" for k in range(16))     # (volume 3 of 64: the mix stays below the limiter)
    quiet_b = " ".join(f"p:1:{k}:{{X}}:3" for k in range(16))
    held = f"j:{t0}:37:1 j:{t0 + 101}:41:2"
    return {
        "seq_retrigger": (1, "p:0:0:1:-1 p:1:0:{X}:-1", [line], (1, 2, 4), "retrigger"),
        "seq_noteoff": (1, "p:0:0:1:-1 x:1:0 p:2:0:{X}:-1", [line], (1, 2, 4), "note-off"),
        "jam_noteoff_new": (1, f"j:{t0}:37:1 o:{t1}:37 j:{t1}:49:{{X}}", [t1], (1, 2, 4), "note-off"),
        "jam_steal": (1, f"{held} j:{t0 + 203}:44:3 j:{t0 + 307}:46:1 j:{t1}:49:{{X}}", [t1], (1, 2, 4), "voice stealing"),
        "seq_burst16": (16, f"{burst_a} {burst_b}", [line], (1, 2, 4), "retrigger"),
        "seq_burst16_quiet": (16, f"{quiet_a} {quiet_b}", [line], (1, 2, 4), "retrigger"),
        "jam_order_a": (1, f"{held} o:{t1}:37 j:{t1}:49:{{X}}", [t1], (2, 4), "same-sample order"),
        "jam_order_b": (1, f"{held} j:{t1}:49:{{X}} o:{t1}:37", [t1], (2, 4), "same-sample order"),
        "stop_mid_line": (2, f"p:0:0:1:-1 p:0:1:2:-1 s:{ts}", [ts], (0,), "STOP"),
    }


def run(binary: str, insts: list[str], lines: list[str], d: pathlib.Path, sr: int, env: dict) -> dict:
    d.mkdir(parents=True, exist_ok=True)
    (d / "s.txt").write_text("\n".join(insts + lines) + "\n")
    e = {k: v for k, v in os.environ.items() if not k.startswith("TT_")}
    e.update({"TT_LINES": "64", "TT_SEP": "1", "TT_STATS": "1", "TT_ALLOC": "1"})
    e.update(env)
    subprocess.run([binary, str(d / "s.txt"), str(d), str(sr)], check=True, env=e)
    out = {}
    for ln in lines:
        n = ln.split()[1]
        raw = np.fromfile(d / f"{n}.wav", dtype="<f4", offset=44)
        st = [int(v) for v in (d / f"{n}.stats").read_text().split()] if (d / f"{n}.stats").exists() else None
        al = [int(v) for v in (d / f"{n}.alloc").read_text().split()] if (d / f"{n}.alloc").exists() else None
        out[n] = {"lr": raw.reshape(-1, 2), "stats": st, "alloc": al}
    shutil.rmtree(d)
    return out


def render_lines(model: str, sr: int, only: tuple[str, ...] | None = None) -> list[str]:
    lines = []
    for name, (tracks, ev, _e, xs, _k) in scenarios(sr).items():
        if only and name not in only:
            continue
        for x in xs:
            lines.append(f"render {name}__X{x} {MODELS[model]} 0 125 6 {tracks} {SECONDS} " + ev.replace("{X}", str(x)))
    return lines


def configs(build: str) -> dict:
    c = {"off": {}}
    for ms in RELEASES:
        c[f"r{ms:g}"] = {"TT_TAIL": f"{ms:g},1", "TT_TAILOPT": "1,0"}
        if build == "head":
            c[f"r{ms:g}_stop"] = {"TT_TAIL": f"{ms:g},1", "TT_TAILOPT": "1,0", "TT_STOPREL": f"{ms:g},0"}
    return c


def support_check(d: np.ndarray, events: list[int], L: int, sr: int) -> dict:
    nz = np.nonzero(np.any(d != 0.0, axis=1))[0]
    if nz.size == 0:
        return {"exercised": False}
    allow = np.zeros(d.shape[0], bool)
    slack = round(0.002 * sr)
    for e in events:
        allow[max(0, e - 2): min(d.shape[0], e + L + slack + 1)] = True
    outside = nz[~allow[nz]]
    return {"exercised": True, "first_rel": int(nz[0] - events[0]), "last_rel": int(nz[-1] - events[-1]),
            "overshoot_samples": int(nz[-1] - events[-1] - L), "outside_count": int(outside.size),
            "outside_max": float(np.max(np.abs(d[outside]))) if outside.size else 0.0}


def analyse(build: str, model: str, sr: int, R: dict) -> dict:
    """R: config -> render name -> render."""
    res = {}
    sc = scenarios(sr)
    for cfg in R:
        if cfg == "off":
            continue
        ms = float(cfg[1:].split("_")[0])
        L = max(1, round(sr * ms / 1000.0))
        row = {}
        for name, (_t, _ev, events, xs, kind) in sc.items():
            if name == "stop_mid_line" and not cfg.endswith("_stop"):
                continue
            ds = {x: R[cfg][f"{name}__X{x}"]["lr"].astype(np.float64) - R["off"][f"{name}__X{x}"]["lr"].astype(np.float64) for x in xs}
            ref = ds[xs[0]]
            r = {"kind": kind, "tail_stats": R[cfg][f"{name}__X{xs[0]}"]["stats"]}
            first = events[0]
            r["pre_identical"] = bool(np.all(ref[: max(0, first - 2)] == 0.0))
            r["exercised"] = bool(np.any(ref != 0.0))
            w = min(ref.shape[0], events[-1] + L + round(0.002 * sr) + 1)
            if len(xs) > 1:
                r["independence_max"] = float(max(np.max(np.abs(ds[x] - ref)) for x in xs[1:]))
                r["independence_in_window"] = float(max(np.max(np.abs(ds[x][:w] - ref[:w])) for x in xs[1:]))
                r["independence_after_window"] = float(max(np.max(np.abs(ds[x][w:] - ref[w:]), initial=0.0) for x in xs[1:]))
            pk = max(max(np.max(np.abs(R[c][f"{name}__X{x}"]["lr"][max(0, first - 2): w])) for c in ("off", cfg)) for x in xs)
            r["at_limiter"] = bool(pk >= LIMIT - 1e-6)
            if model.startswith("CLEAN"):
                r["support"] = support_check(ref, events, L, sr)
            else:   # heritage output filters spread D; report how fast it decays
                tail = np.max(np.abs(ref[events[-1] + L + round(0.010 * sr):]), initial=0.0)
                r["after_10ms_max"] = float(tail)
            r["peak_D"] = float(np.max(np.abs(ref)))
            r["alloc_on"] = [R[cfg][f"{name}__X{x}"]["alloc"] for x in xs]
            row[name] = r
        a = {x: R[cfg][f"jam_order_a__X{x}"]["lr"].astype(np.float64) for x in (2, 4)}
        b = {x: R[cfg][f"jam_order_b__X{x}"]["lr"].astype(np.float64) for x in (2, 4)}
        oa = {x: R["off"][f"jam_order_a__X{x}"]["lr"].astype(np.float64) for x in (2, 4)}
        ob = {x: R["off"][f"jam_order_b__X{x}"]["lr"].astype(np.float64) for x in (2, 4)}
        row["order_effect_unchanged_max"] = float(max(np.max(np.abs((a[x] - b[x]) - (oa[x] - ob[x]))) for x in (2, 4)))
        row["order_effect_off_max"] = float(max(np.max(np.abs(oa[x] - ob[x])) for x in (2, 4)))
        res[cfg] = row
    res["alloc_off"] = sorted({tuple(v["alloc"][:4]) for v in R["off"].values()})
    return res


def live_offline(binary: str, insts: list[str], work: pathlib.Path, model: str, sr: int, cfg_env: dict) -> dict:
    """on renders at many chunkings against 1024 (Bounce.cpp's offline block)."""
    lines = render_lines(model, sr)
    ref = run(binary, insts, lines, work / "lo_ref", sr, {**cfg_env, "TT_BLOCK": "1024"})
    out = {}
    for tag, env in (("block1", {"TT_BLOCK": "1"}), ("block64", {"TT_BLOCK": "64"}), ("block512", {"TT_BLOCK": "512"}),
                     ("block4096", {"TT_BLOCK": "4096"}), ("vary512_s1", {"TT_BLOCK": "512", "TT_BLOCKRND": "1"}),
                     ("vary2048_s2", {"TT_BLOCK": "2048", "TT_BLOCKRND": "2"}), ("repeat1024", {"TT_BLOCK": "1024"})):
        r = run(binary, insts, lines, work / f"lo_{tag}", sr, {**cfg_env, **env})
        diff = [n for n in ref if not np.array_equal(ref[n]["lr"].view(np.uint32), r[n]["lr"].view(np.uint32))]
        out[tag] = {"renders": len(ref), "not_bit_identical": diff,
                    "alloc_nonzero": sorted({n for n in r if r[n]["alloc"] and any(r[n]["alloc"][:4])})}
    return out


def main(argv: list[str]) -> int:
    base, head, work, outp = argv[1], argv[2], pathlib.Path(argv[3]), pathlib.Path(argv[4])
    quick = "--quick" in argv
    insts = material(work / "material")
    rates = (48000,) if quick else RATES
    result = {"limiter": LIMIT, "builds": {"base": "Paula-s-Revenge 7657b14 (checkpoint 6 / Test Build 2 engine)",
                         "head": "Paula-s-Revenge f80ab40 (b3.1/checkpoint-7; f741f1f = round15_candidate.diff)"},
              "rates": rates, "models": MODELS, "releases_ms": RELEASES, "tolerance_independence": TOL_IND,
              "analysis": {}, "live_offline": {}, "base_vs_head_on": {}}
    keep = {}
    for build, binary in (("base", base), ("head", head)):
        for model in MODELS:
            for sr in rates:
                R = {cfg: run(binary, insts, render_lines(model, sr), work / f"{build}_{model}_{sr}_{cfg}", sr, env)
                     for cfg, env in configs(build).items()}
                result["analysis"][f"{build}/{model}/{sr}"] = analyse(build, model, sr, R)
                keep[(build, model, sr)] = {c: {n: v["lr"] for n, v in R[c].items()} for c in R if not c.endswith("_stop")}
                print(build, model, sr, flush=True)
    for model in MODELS:
        for sr in rates:
            b, h = keep[("base", model, sr)], keep[("head", model, sr)]
            result["base_vs_head_on"][f"{model}/{sr}"] = {
                c: [n for n in b[c] if not np.array_equal(b[c][n].view(np.uint32), h[c][n].view(np.uint32))] for c in b}
    for model in ("CLEAN", "A500"):
        for sr in ((48000,) if quick else (48000, 192000)):
            for cfg in ("r0.5_stop", "r2_stop", "r3_stop"):
                result["live_offline"][f"head/{model}/{sr}/{cfg}"] = live_offline(head, insts, work, model, sr, configs("head")[cfg])
            result["live_offline"][f"base/{model}/{sr}/r2"] = live_offline(base, insts, work, model, sr, configs("base")["r2"])
            print("live/offline", model, sr, flush=True)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
