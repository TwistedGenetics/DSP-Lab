"""Round 16 TASK.md s3 / decision sheet C14 (PB-008): an instrument's data replaced in place while its release tails
sound, through the product engine: today's behaviour (the tail reads the new data) against the dropTailsOf candidate.

Builds (scenario_render; round 16 driver: i:<sample>:<slot>:<k>:<mode>, TT_DROPOF):
  head = Paula-s-Revenge f80ab40 (b3.1/checkpoint-7: round 15 candidate in, no dropTailsOf) - today's behaviour
  c14  = head + c14_droptailsof_candidate.diff, run with TT_DROPOF=1 - the candidate
  (optional) asan = c14 built with -fsanitize=address,undefined: every scenario run with and without TT_DROPOF

Track 0 plays instrument 1 (a 55 Hz sub) on line 0 and instrument 2 (a saw) on line 1: line 1's retrigger leaves a
tail of instrument 1 while the track's own voice plays instrument 2. Instrument 1's data is then replaced in place
(slot 0), so production output is unchanged by the replacement and only the tail can differ.
D = on - off (the study's whole contribution). The ideal tail reads the old data: D_ideal comes from the same render
without the replacement. err = D - D_ideal after the replacement: wrong audio (today) or the missing rest of the fade
(dropped). "added step" is the largest change of the sample-to-sample difference around the replacement against off.
A second scenario retriggers instrument 1 itself, so the production voice reads the new data too (today's behaviour,
unchanged by any study): its own step is reported for comparison.

Run: python scripts/product/twisted_tracker/pb008_r16_c14_instrument_replace.py <head scenario_render>
         <c14 scenario_render> <work dir> <out.json> [<asan scenario_render>]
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
RATES = (48000, 192000)
MODES = {"other": (4, 0), "empty": (4, 1), "short64": (4, 2), "stereo": (4, 3), "identical": (1, 0)}   # (k, driver mode)
STUDIES = {"r2": {"TT_TAIL": "2,1", "TT_TAILOPT": "1,0"}, "r3": {"TT_TAIL": "3,1", "TT_TAILOPT": "1,0"},
           "fade400": {"TT_TAIL": "400,1", "TT_TAILOPT": "1,0"},
           "stop3": {"TT_TAIL": "3,1", "TT_TAILOPT": "1,0", "TT_STOPREL": "3,0"}}


def s16(x):
    return np.clip(np.round(np.asarray(x) * 32767.0), -32768, 32767).astype("<i2")


def material(d: pathlib.Path) -> list[str]:
    d.mkdir(parents=True, exist_ok=True)
    t = np.arange(2 * MAT_SR) / MAT_SR
    s16(0.5 * np.sin(2 * np.pi * 55 * t)).tofile(d / "sub.s16")
    s16(0.35 * (2.0 * ((220 * t) % 1.0) - 1.0)).tofile(d / "saw.s16")
    s16(0.4 * np.sin(2 * np.pi * 1000 * t)).tofile(d / "tone.s16")
    return [f"inst 1 {d}/sub.s16 {MAT_SR}", f"inst 2 {d}/saw.s16 {MAT_SR}", f"inst 4 {d}/tone.s16 {MAT_SR}"]


def offsets(study: str, sr: int) -> dict:
    o = {"1 sample": 1, "1 ms": round(0.001 * sr)}
    if study == "fade400":
        o["100 ms"] = round(0.1 * sr)
    return o


def lines(sr: int, study: str) -> dict:
    """name -> (render line, tail start, replacement sample or None)"""
    line = round(0.12 * sr)
    out = {}
    for scen, notes in (("other_on_track", "p:0:0:1:-1 p:1:0:2:-1"), ("same_on_track", "p:0:0:1:-1 p:1:0:1:-1")):
        e = line
        extra = ""
        if study == "stop3":          # the tail is STOP's release: STOP 30 ms into line 1's note
            e = line + round(0.03 * sr)
            extra = f" s:{e}"
        base = f"CLEAN -1 -1 0 125 6 1 0.6 {notes}{extra}"
        out[f"{scen}__none"] = (f"render {scen}__none {base}", e, None)
        for oname, off in offsets(study, sr).items():
            for mname, (k, mode) in MODES.items():
                n = f"{scen}__{mname}__{oname.replace(' ', '')}"
                out[n] = (f"render {n} {base} i:{e + off}:0:{k}:{mode}", e, e + off)
    return out


def run(binary: str, insts: list[str], rl: list[str], d: pathlib.Path, sr: int, env: dict, expect_ok: bool = True) -> tuple[dict, str, int]:
    d.mkdir(parents=True, exist_ok=True)
    (d / "s.txt").write_text("\n".join(insts + rl) + "\n")
    e = {k: v for k, v in os.environ.items() if not k.startswith("TT_")}
    e.update({"TT_LINES": "64", "TT_SEP": "0"})
    e.update(env)
    p = subprocess.run([binary, str(d / "s.txt"), str(d), str(sr)], env=e, capture_output=True, text=True)
    if expect_ok and p.returncode != 0:
        raise RuntimeError(p.stderr[-2000:])
    out = {}
    for ln in rl:
        n = ln.split()[1]
        f = d / f"{n}.wav"
        if f.exists():
            out[n] = np.fromfile(f, dtype="<f4", offset=44).reshape(-1, 2).astype(np.float64)
    shutil.rmtree(d)
    return out, p.stderr, p.returncode


def added_step(on: np.ndarray, off: np.ndarray, at: int) -> float:
    a, b = np.diff(on[at - 3: at + 4], axis=0), np.diff(off[at - 3: at + 4], axis=0)
    return float(np.max(np.abs(a - b)))


def measure(head: str, c14: str, insts: list[str], work: pathlib.Path) -> dict:
    res = {}
    for sr in RATES:
        for study, env in STUDIES.items():
            L = lines(sr, study)
            rl = [v[0] for v in L.values()]
            off, _, _ = run(head, insts, rl, work / "off", sr, {})
            today, _, _ = run(head, insts, rl, work / "today", sr, env)
            dropped, err_txt, _ = run(c14, insts, rl, work / "drop", sr, {**env, "TT_DROPOF": "1"})
            c14_nodrop, _, _ = run(c14, insts, rl, work / "c14_nodrop", sr, env)
            row = {"c14_without_dropof_equals_head": all(np.array_equal(c14_nodrop[n], today[n]) for n in today)}
            for n, (_line, e, r) in L.items():
                if r is None:
                    continue
                scen = n.split("__")[0]
                ideal = today[f"{scen}__none"] - off[f"{scen}__none"]
                span = slice(r, min(off[n].shape[0], e + round((0.4 if study == "fade400" else 0.003) * sr) + 200))
                e_ideal = float(np.sum(ideal[span] ** 2))
                rr = {"production_step_off": float(np.max(np.abs(np.diff(off[n][r - 3: r + 4], axis=0)))),
                      "tail_left_at_replacement": float(np.max(np.abs(ideal[r]))),
                      "ideal_energy_after": e_ideal}
                for tag, y in (("today", today[n]), ("dropTailsOf", dropped[n])):
                    d = y - off[n]
                    err = d - ideal
                    rr[tag] = {"err_peak": float(np.max(np.abs(err[span]))),
                               "err_db_re_tail": float(10 * np.log10(np.sum(err[span] ** 2) / e_ideal)) if e_ideal > 0 and np.any(err[span]) else None,
                               "added_step": added_step(y, off[n], r),
                               "before_replacement_identical": bool(np.array_equal(y[:r], today[n][:r]))}
                row[n] = rr
            res[f"{sr}/{study}"] = row
            print(sr, study, flush=True)
    return res


def sanitizer(asan: str, insts: list[str], work: pathlib.Path) -> dict:
    out = {}
    for sr in RATES:
        for study, env in STUDIES.items():
            rl = [v[0] for v in lines(sr, study).values()]
            for tag, extra in (("today", {}), ("dropTailsOf", {"TT_DROPOF": "1"})):
                _r, err, code = run(asan, insts, rl, work / "asan", sr, {**env, **extra,
                                    "ASAN_OPTIONS": "detect_leaks=0:halt_on_error=0", "UBSAN_OPTIONS": "print_stacktrace=1"}, expect_ok=False)
                reports = [ln for ln in err.splitlines() if "ERROR: AddressSanitizer" in ln or "runtime error:" in ln]
                out[f"{sr}/{study}/{tag}"] = {"renders": len(rl), "exit": code, "reports": reports[:10], "report_count": len(reports)}
    # the s5 preservation scenarios too (round 15 candidate paths: tails, STOP release, bursts, stealing, same-sample order)
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import pb008_r16_release_preservation as P   # noqa: E402
    pin = P.material(work / "material_s5")
    for model in ("CLEAN", "A500"):
        for sr in RATES:
            for cfg in ("r0.5_stop", "r3_stop"):
                rl = P.render_lines(model, sr)
                _r, err, code = run(asan, pin, rl, work / "asan_s5", sr, {**P.configs("head")[cfg], "TT_SEP": "1",
                                    "ASAN_OPTIONS": "detect_leaks=0:halt_on_error=0", "UBSAN_OPTIONS": "print_stacktrace=1"}, expect_ok=False)
                reports = [ln for ln in err.splitlines() if "ERROR: AddressSanitizer" in ln or "runtime error:" in ln]
                out[f"s5/{model}/{sr}/{cfg}"] = {"renders": len(rl), "exit": code, "reports": reports[:10], "report_count": len(reports)}
    return out


def main(argv: list[str]) -> int:
    head, c14, work, outp = argv[1], argv[2], pathlib.Path(argv[3]), pathlib.Path(argv[4])
    insts = material(work / "material")
    result = {"builds": {"head": "Paula-s-Revenge f80ab40 (today: the tail reads the new data)",
                         "c14": "f80ab40 + c14_droptailsof_candidate.diff, TT_DROPOF=1"},
              "modes": {k: f"instrument 4's data, driver mode {m}" if k != "identical" else "instrument 1's own data again" for k, (_x, m) in MODES.items()},
              "measure": measure(head, c14, insts, work)}
    if len(argv) > 5 and not argv[5].startswith("--"):
        result["sanitizer"] = sanitizer(argv[5], insts, work)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(result, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
