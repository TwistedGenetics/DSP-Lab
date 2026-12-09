"""Compare the same small sample songs rendered by several versions of the product (paula_history driver).

For every render and version: peak, RMS, DC, and for the sine material the level of everything that is not the sine
(noise plus distortion, 20 Hz to 20 kHz, relative to the sine). Between consecutive versions: bit identity and the
largest sample difference. Measurement only: a difference is a change, not a verdict.

    python compare_history.py --root DIR --versions v014 v022 ... --out results.json     (renders in DIR/hist_<version>)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib

import numpy as np
from scipy.io import wavfile


def _db(v: float) -> float | None:
    return 20.0 * math.log10(v) if v > 0 else None


def _residual_db(x: np.ndarray, sr: int) -> tuple[float | None, float | None]:
    """Level of the strongest line and of everything else in 20 Hz..20 kHz (Hann, steady middle second)."""
    a, b = int(0.75 * sr), int(1.15 * sr)
    seg = x[a:b]
    if not np.any(seg):
        return None, None
    X = np.abs(np.fft.rfft(seg * np.hanning(seg.size))) ** 2
    f = np.fft.rfftfreq(seg.size, 1.0 / sr)
    band = (f >= 20) & (f <= 20000)
    k = int(np.argmax(np.where(band, X, 0)))
    line = float(X[max(0, k - 4):k + 5].sum())
    rest = float(X[band].sum() - line)
    return float(f[k]), (10.0 * math.log10(rest / line) if rest > 0 and line > 0 else None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=pathlib.Path, required=True)
    ap.add_argument("--versions", nargs="+", required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--meta", default="{}")
    a = ap.parse_args()
    names = sorted(f.stem for f in (a.root / f"hist_{a.versions[0]}").glob("*.wav"))
    out = {"purpose": "the same sample songs across product versions; measurement only, no verdict", "meta": json.loads(a.meta),
           "versions": a.versions, "renders": {}}
    for n in names:
        rows, prev = [], None
        for v in a.versions:
            f = a.root / f"hist_{v}" / f"{n}.wav"
            if not f.exists():
                rows.append({"version": v, "missing": True})
                continue
            sr, x = wavfile.read(f)
            x = x.astype(np.float64)
            l = x[:, 0]
            freq, resid = _residual_db(l, int(sr)) if "SINE" in n or "QUIET" in n else (None, None)
            rec = {"version": v, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()[:16], "peak_left": float(np.abs(l).max()),
                   "peak_right": float(np.abs(x[:, 1]).max()), "rms_left_dbfs": _db(float(np.sqrt(np.mean(l ** 2)))),
                   "dc_left": float(np.mean(l)), "line_hz": freq, "not_the_sine_db_re_sine": resid}
            if prev is not None:
                rec["identical_to_previous"] = bool(np.array_equal(prev, x))
                rec["max_abs_difference_to_previous"] = float(np.abs(prev - x).max()) if prev.shape == x.shape else None
            prev = x
            rows.append(rec)
        out["renders"][n] = rows
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    for n in names:
        r = out["renders"][n]
        print(f"{n:18s} " + " | ".join(f"{q['version']} pk {q.get('peak_left', 0):.4f} res {q.get('not_the_sine_db_re_sine') if q.get('not_the_sine_db_re_sine') is None else round(q['not_the_sine_db_re_sine'], 1)} {'=' if q.get('identical_to_previous') else ('' if 'identical_to_previous' not in q else 'CHG %.3g' % (q.get('max_abs_difference_to_previous') or 0))}" for q in r if not q.get("missing")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
