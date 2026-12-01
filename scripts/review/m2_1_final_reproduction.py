"""Reproduce the M2.1 acceptance-review findings LAB-M2-011..014 against a given source tree.

Runs unchanged against the reviewed code (420ac01) and the corrected code; new
result fields are read with defaults. Usage:
  PYTHONPATH=<tree>/src python scripts/review/m2_1_final_reproduction.py --label before --out FILE.json
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import subprocess
import tempfile
import traceback
from pathlib import Path

import numpy as np

import dsp_lab
from dsp_lab import config
from dsp_lab.analysis import impulse, transfer
from dsp_lab.errors import MeasurementError
from dsp_lab.io import write_wav_float32
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

FS = 48000.0
STEP_KEY = "measurement_validity.transfer.max_phase_step_rad"


def _j(v):
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return f if math.isfinite(f) else str(f)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, dict):
        return {str(k): _j(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_j(x) for x in v]
    return v


def guarded(fn):
    def run():
        try:
            return fn()
        except MeasurementError as exc:
            return {"outcome": "ERROR", "code": exc.code, "message": exc.message[:300]}
        except Exception as exc:
            return {"outcome": "EXCEPTION", "type": type(exc).__name__, "message": str(exc)[:300],
                    "traceback": traceback.format_exc(limit=3)}
    run.__name__ = fn.__name__
    return run


def _period(p: int) -> np.ndarray:
    amp, ph = gen.multisine_components(p, 1, p // 2, rms=0.25, include_dc=True)
    return gen.multisine(p, p, amp, ph)


def _pd_summary(est) -> dict:
    g = est.group_delay("phase-difference")
    v = g.samples[np.isfinite(g.samples)]
    out = {"bins_reported": int(v.size)}
    if v.size:
        u = np.unique(np.round(v, 6))
        out.update(min=float(v.min()), max=float(v.max()), median=float(np.median(v)),
                   distinct_values_rounded=[float(x) for x in u[:6]], n_distinct=int(u.size))
    out["representative_range_samples"] = getattr(g, "representative_range_samples", "field absent")
    return out


def _delay_est(per: int, d: int):
    xp = _period(per)
    # steady state of a delay d (taken modulo P): one warm-up period, four analysed periods
    return transfer.estimate_periodic(xp, P.delay(np.tile(xp, 7), d % per + per)[per:per + 5 * per], FS,
                                      warmup_periods=1)


@guarded
def lab_m2_011():
    per = 4096
    res = {"N": per}
    # review counterexample: D = 1536, adjacent step -135 deg, combined -270 deg -> principal +90 deg
    with config.overridden({STEP_KEY: 2.4}):          # 137.5 deg, inside the permitted (0, pi)
        res["D=1536, max_phase_step_rad=2.4"] = _pd_summary(_delay_est(per, 1536))
    res["D=1536, default max_phase_step_rad"] = _pd_summary(_delay_est(per, 1536))
    for d in (1023, 1024, 1025, -1023, -1024, -1025):
        res[f"D={d}, default (pi/2)"] = _pd_summary(_delay_est(per, d))
    return res


@guarded
def lab_m2_012():
    per = 2048
    xp = _period(per)
    sign = np.repeat([1.0, -1.0, 1.0, -1.0, 1.0], per)          # warm-up + four opposing analysed periods
    out = {}
    for name, y in (("opposing analysed periods (mean zero)", np.tile(xp, 5) * sign),
                    ("silent capture", np.zeros(5 * per)),
                    ("ordinary", np.tile(xp, 5))):
        try:
            est = transfer.estimate_periodic(xp, y, FS)
            d = est.diagnostics
            out[name] = {"outcome": "estimate", "max_period_deviation_db": d.get("max_period_deviation_db"),
                         "per_bin_stationarity": {k: v for k, v in (d.get("per_bin_stationarity") or {}).items()
                                                  if k != "evidence"},
                         "bin_reasons": est.summary().get("bin_reasons"),
                         "stationarity": d.get("stationarity", "field absent")}
        except MeasurementError as exc:
            out[name] = {"outcome": "ERROR", "code": exc.code, "message": exc.message[:200]}
    return out


@guarded
def lab_m2_013():
    out = {}
    x = np.zeros(4096)
    x[0] = 1.0
    for name, fn in (("direct impulse, silent capture", lambda: impulse.direct_impulse(x, np.zeros(4096), FS)),):
        try:
            ir = fn()
            dg = ir.diagnostics
            out[name] = {"outcome": "ir", "peak_time_samples": dg.get("peak_time_samples"),
                         "peak_value": dg.get("peak_value"), "peak_present": dg.get("peak_present", "field absent"),
                         "raw_energy": float(np.dot(ir.raw, ir.raw))}
        except MeasurementError as exc:
            out[name] = {"outcome": "ERROR", "code": exc.code, "message": exc.message[:200]}
    # periodic deconvolution of a silent capture (a muted device): H = 0, zero-energy IR
    xp = _period(2048)
    try:
        est = transfer.estimate_periodic(xp, np.zeros(5 * 2048), FS)
        ir = impulse.deconvolve(est)
        out["periodic deconvolution, silent capture"] = {
            "outcome": "ir", "raw_energy": float(np.dot(ir.raw, ir.raw)),
            "peak": {k: ir.diagnostics.get(k, "field absent") for k in (
                "peak_present", "peak_time_samples", "peak_value", "raw_peak_present", "raw_peak_time_samples")}}
    except MeasurementError as exc:
        out["periodic deconvolution, silent capture"] = {"outcome": "ERROR", "code": exc.code,
                                                         "message": exc.message[:200]}
    # the peak helper itself on an all-zero response
    pk = impulse._peak(np.zeros(16), FS)
    out["_peak(all zeros)"] = {k: pk.get(k) for k in ("peak_time_samples", "peak_value", "peak_present")}
    return out


@guarded
def lab_m2_014():
    from dsp_lab.cli import main
    out = {}
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        xi = np.zeros(8192)
        xi[0] = 1.0
        write_wav_float32(d / "si.wav", xi, FS)
        write_wav_float32(d / "ci.wav", P.delay(xi, 5), FS)
        xp = _period(2048)
        write_wav_float32(d / "sp.wav", np.tile(xp, 4), FS)
        write_wav_float32(d / "cp.wav", np.tile(xp, 4), FS)
        rng = np.random.default_rng(2)
        xn = 0.25 * rng.standard_normal(1 << 15)
        write_wav_float32(d / "sn.wav", xn, FS)
        write_wav_float32(d / "cn.wav", xn, FS)
        for name, args in (("impulse --beta 0", ["si.wav", "ci.wav", "--mode", "impulse", "--beta", "0"]),
                           ("cross-spectral --beta 0", ["sn.wav", "cn.wav", "--mode", "cross-spectral", "--beta", "0"]),
                           ("aperiodic --period 0", ["si.wav", "ci.wav", "--period", "0"]),
                           ("impulse --period 0", ["si.wav", "ci.wav", "--mode", "impulse", "--period", "0"]),
                           ("periodic --period 0", ["sp.wav", "cp.wav", "--mode", "periodic", "--period", "0"]),
                           ("aperiodic --beta 0", ["si.wav", "ci.wav", "--beta", "0"])):
            js = d / "r.json"
            if js.exists():
                js.unlink()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = main(["transfer", *[str(d / a) if a.endswith(".wav") else a for a in args], "--json",
                             str(js)])
            rec = json.loads(js.read_text())["results"][0] if js.exists() else {}
            st = (rec.get("measurements") or {}).get("settings", {})
            out[name] = {"exit": code, "verdict": rec.get("verdict"),
                         "error": (rec.get("error") or {}).get("code"),
                         "message": ((rec.get("error") or {}).get("message") or "")[:160],
                         "supplied": st.get("supplied"), "applied_beta": (st.get("applied") or {}).get("beta")}
    return out


FINDINGS = [lab_m2_011, lab_m2_012, lab_m2_013, lab_m2_014]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    src = Path(dsp_lab.__file__).resolve().parents[1]
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True, text=True).stdout.strip()
    res = {"label": a.label, "source_tree": str(src), "source_commit": commit,
           "configuration": {"version": config.active().version, "sha256": config.active().sha256},
           "method_revision_transfer": transfer.METHOD_REVISION, "findings": {}}
    for f in FINDINGS:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            res["findings"][f.__name__.upper().replace("_", "-")] = f()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(_j(res), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {a.out} ({a.label}, {commit[:7]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
