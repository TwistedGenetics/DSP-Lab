"""Round 16 s4 (PB-008): project replacement while release tails sound, through the product engine.

Two driver builds of scenario_render (see PRODUCT_TEST_TWISTED_TRACKER_09.md s10 for the build):
  cp6  = checkpoint 6 / Test Build 2 engine (b3.1/checkpoint-7 has the same engine), the tail study as shipped
  c15  = the same with round15_candidate.diff (setSong drops every tail and take-over fade)
Scenario events (scenario_render.cpp, round 16): n:<sample>:<k>:<mode> replaces the project as the app's
replaceSong/exchangeSong do (stop, all keys off, swap, setSong); i:<sample>:<slot>:<k> replaces one instrument's
data in place, without setSong.

Run: python scripts/product/twisted_tracker/pb008_r16_song_replacement.py <cp6 scenario_render> <c15 scenario_render>
         <work dir> <out.json>
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pb008_r15_engine as E  # noqa: E402

SR = 48000
AT = 5760 + 48        # 1 ms after line 1 (125 BPM, speed 6: a line is 5760 samples), where line 1's retrigger made a tail
REPLAY = AT + 480     # the new song played 10 ms after the load
ONE = "render r CLEAN -1 -1 0 125 6 1 0.3 p:0:0:1:-1 p:1:0:1:-1 "
TWO = "render r CLEAN -1 -1 0 125 6 2 0.5 p:0:0:1:-1 p:1:0:1:-1 p:0:1:2:-1 p:2:1:2:-1 "
MODES = {0: "every instrument with data plays the other sample", 1: "an empty project",
         2: "the instruments used are missing", 3: "every sample 64 frames long (shorter than the tail's position)",
         4: "16 instruments with data (more than before)"}
STUDIES = {"off": {}, "tail400": {"TT_TAIL": "400,1"}, "tail2_skip": {"TT_TAIL": "2,1", "TT_TAILOPT": "1,0"},
           "tail400_stop3": {"TT_TAIL": "400,1", "TT_STOPREL": "3,0"}}


def instruments(d: pathlib.Path) -> list[str]:
    d.mkdir(parents=True, exist_ok=True)
    t = np.arange(2 * SR) / SR
    E.s16(0.5 * np.sin(2 * np.pi * 55 * t)).tofile(d / "a.s16")
    E.s16(0.5 * np.sin(2 * np.pi * 1000 * t)).tofile(d / "b.s16")
    return [f"inst 1 {d}/a.s16 {SR}", f"inst 2 {d}/b.s16 {SR}"]


def render(binary: str, d: pathlib.Path, line: str, study: str) -> np.ndarray:
    return E.run(binary, instruments(d), [line], str(d), STUDIES[study])[0]["r"]


def scenarios() -> dict[str, tuple[str, str]]:
    """name -> (line with the tail sounding at the load, the same with the song stopped long before: no tail at the load)"""
    s = {f"mode{m}": (ONE + f"n:{AT}:2:{m}", None) for m in MODES}
    s["rapid"] = (ONE + f"n:{AT}:2 n:{AT + 1}:1:3 n:{AT + 64}:2:4", None)
    s["stop_then_load"] = (ONE + f"s:{AT - 48} n:{AT}:2", None)
    for m in (0, 1, 3, 4):
        s[f"replay_mode{m}"] = (TWO + f"n:{AT}:2:{m} y:{REPLAY}", TWO + f"s:100 n:{AT}:2:{m} y:{REPLAY}")
    s["in_place_instrument"] = (ONE + f"i:{AT}:0:2", None)
    return s


def measure(cp6: str, c15: str, work: pathlib.Path) -> dict:
    out = {}
    for name, (line, control) in scenarios().items():
        row = {}
        for study in STUDIES:
            for b, path in (("cp6", cp6), ("c15", c15)):
                if study == "tail400_stop3" and b == "cp6":
                    continue   # (checkpoint 6 has no STOP study)
                d = work / f"{name}_{b}_{study}"
                x = render(path, d, line, study)
                r = {"after_load_peak": float(np.max(np.abs(x[AT:]))), "first_10ms_peak": float(np.max(np.abs(x[AT: AT + 480])))}
                if control:
                    y = render(path, work / f"{name}_{b}_{study}_ctl", control, study)
                    r["max_diff_vs_no_tail_at_load"] = float(np.max(np.abs(x[AT:] - y[AT:])))
                row[f"{b}/{study}"] = r
                if study == "off" and b == "c15":
                    row["off_bit_identical_cp6_c15"] = bool(np.array_equal(x, render(cp6, work / f"{name}_cp6_off_re", line, "off")))
        out[name] = row
    return out


def main() -> None:
    cp6, c15, work, dst = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]), pathlib.Path(sys.argv[4])
    res = {"modes": MODES, "load_at_sample": AT, "replay_at_sample": REPLAY, "studies": STUDIES, "results": measure(cp6, c15, work)}
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(res, indent=1) + "\n")
    for name, row in res["results"].items():
        print(f"{name:20s} " + "  ".join(f"{k} {v['after_load_peak']:.4f}" + (f"/{v['max_diff_vs_no_tail_at_load']:.4f}" if "max_diff_vs_no_tail_at_load" in v else "")
                                         for k, v in row.items() if isinstance(v, dict)) + f"  off-identical {row['off_bit_identical_cp6_c15']}")


if __name__ == "__main__":
    main()
