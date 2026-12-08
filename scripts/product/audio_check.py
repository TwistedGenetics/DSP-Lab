#!/usr/bin/env python3
"""Practical audio checks on rendered WAV files (product testing aid; measurement only, no verdict by default).

Works on WAV files only: nothing here reads or changes a product repository. Each channel is analysed separately.

  clicks      discontinuity events, dropouts and texture of a render; with --triggers the event at each trigger
  retrigger   behaviour of earlier voices at each retrigger, from a render, its trigger times and a single-hit
              template WAV (cut_fraction near 1: the sounding voice was cut in one sample)
  compare     audio regression: a render against a reference render (bit-exactness, largest difference, level of
              the difference, first differing sample; optional integer lag search)
  golden      record (or verify) a manifest of reference renders: SHA-256 of the samples, length, sample rate

Trigger times: seconds, or sample indices with --samples; comma-separated or one per line in a file (@file).
Exit codes: 0 measured; 2 input error. `compare --fail-above-db X` and `golden verify` exit 1 on a stated criterion
(the criterion is yours: this tool does not define what is acceptable). Heritage note: stepped, quantised or hold-
interpolated audio is described (texture), never reported as a defect; a tracker or vintage sampler that cuts voices
on retrigger does so by design, and the measurement only shows what happened.

  python scripts/product/audio_check.py clicks render.wav --triggers 0.5,1.0,1.5 --json out.json
  python scripts/product/audio_check.py retrigger render.wav --template one_hit.wav --triggers 0.5,1.0
  python scripts/product/audio_check.py compare reference.wav new.wav --max-lag 64
  python scripts/product/audio_check.py golden record renders/*.wav --manifest golden.json
  python scripts/product/audio_check.py golden verify renders/*.wav --manifest golden.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from dsp_lab import io  # noqa: E402
from dsp_lab.analysis import discontinuity as D  # noqa: E402
from dsp_lab.errors import MeasurementError  # noqa: E402


def _triggers(spec: str | None, fs: int, samples: bool) -> list[float]:
    if not spec:
        return []
    text = Path(spec[1:]).read_text(encoding="utf-8") if spec.startswith("@") else spec
    vals = [float(v) for v in text.replace("\n", ",").split(",") if v.strip()]
    return [v / fs for v in vals] if samples else vals


def _emit(rec: dict, path: str | None) -> None:
    text = json.dumps(rec, indent=1, default=float)
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")
    else:
        print(text)


def _provenance(*files: io.AudioFile) -> list[dict]:
    return [{"path": f.path, "file_sha256": f.file_sha256, "sample_rate": f.sample_rate, "frames": f.frames,
             "channels": int(f.samples.shape[1]), "source_dtype": f.source_dtype} for f in files]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clicks")
    c.add_argument("wav")
    c.add_argument("--threshold", type=float, default=D.DEFAULT_THRESHOLD)
    r = sub.add_parser("retrigger")
    r.add_argument("wav")
    r.add_argument("--template", required=True)
    for p in (c, r):
        p.add_argument("--triggers")
        p.add_argument("--samples", action="store_true", help="trigger values are sample indices")
        p.add_argument("--json")
    m = sub.add_parser("compare")
    m.add_argument("reference")
    m.add_argument("candidate")
    m.add_argument("--max-lag", type=int, default=0)
    m.add_argument("--fail-above-db", type=float, help="exit 1 if the difference re reference exceeds this (dB)")
    m.add_argument("--json")
    g = sub.add_parser("golden")
    g.add_argument("action", choices=("record", "verify"))
    g.add_argument("wavs", nargs="+")
    g.add_argument("--manifest", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "golden":
            man = Path(a.manifest)
            cur = {}
            for w in a.wavs:
                f = io.read_wav(w)
                cur[Path(w).name] = {"samples_sha256": io.sha256_samples(f.samples), "frames": f.frames,
                                     "sample_rate": f.sample_rate, "channels": int(f.samples.shape[1])}
            if a.action == "record":
                if man.exists():
                    print(f"refused: {man} exists (a golden manifest is never overwritten)", file=sys.stderr)
                    return 2
                man.write_text(json.dumps({"kind": "dsp-lab golden renders", "files": cur}, indent=1) + "\n", "utf-8")
                print(f"recorded {len(cur)} renders in {man}")
                return 0
            ref = json.loads(man.read_text(encoding="utf-8"))["files"]
            rows = {n: ("missing from manifest" if n not in ref else ("identical" if ref[n] == v else "DIFFERENT"))
                    for n, v in cur.items()}
            print(json.dumps(rows, indent=1))
            return 0 if all(v == "identical" for v in rows.values()) else 1
        if a.cmd == "compare":
            fr, fc = io.read_wav(a.reference), io.read_wav(a.candidate)
            if fr.sample_rate != fc.sample_rate or fr.samples.shape[1] != fc.samples.shape[1]:
                print("refused: sample rates or channel counts differ", file=sys.stderr)
                return 2
            ch = [D.compare(fr.samples[:, i], fc.samples[:, i], fr.sample_rate, max_lag=a.max_lag)
                  for i in range(fr.samples.shape[1])]
            _emit({"command": "compare", "files": _provenance(fr, fc), "channels": ch}, a.json)
            worst = max((x["difference_re_reference_db"] for x in ch
                         if x["difference_re_reference_db"] is not None), default=float("-inf"))
            return 1 if (a.fail_above_db is not None and worst > a.fail_above_db) else 0
        f = io.read_wav(a.wav)
        trig = _triggers(a.triggers, f.sample_rate, a.samples)
        out = {"command": a.cmd, "files": _provenance(f), "channels": []}
        if a.cmd == "clicks":
            for i in range(f.samples.shape[1]):
                s = D.scan(f.samples[:, i], f.sample_rate, threshold=a.threshold)
                if trig:
                    s["at_triggers"] = D.at_triggers(s, trig)
                out["channels"].append(s)
        else:
            t = io.read_wav(a.template)
            out["files"] += _provenance(t)
            if t.sample_rate != f.sample_rate or len(trig) < 2:
                print("refused: template sample rate differs, or fewer than two triggers given", file=sys.stderr)
                return 2
            ts = [int(round(v * f.sample_rate)) for v in trig]
            for i in range(f.samples.shape[1]):
                out["channels"].append(D.retrigger(f.samples[:, i], f.sample_rate, ts,
                                                   t.samples[:, min(i, t.samples.shape[1] - 1)]))
        _emit(out, a.json)
        return 0
    except (MeasurementError, OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
