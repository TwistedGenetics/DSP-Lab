"""Reproduce the M2.1 review findings LAB-M2-001..010 against a given source tree.

The same script runs unchanged against the reviewed code and the corrected
code, so its two outputs are the before-and-after evidence of the corrective-
action report. It uses only interfaces present in both versions; new result
fields are read with defaults.

Usage:
  PYTHONPATH=<tree>/src python scripts/review/m2_1_corrective_reproduction.py --label before --out FILE.json
The JSON records, per finding, what the code under test actually did.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

import numpy as np

import dsp_lab
from dsp_lab import config
from dsp_lab.analysis import impulse, linearity, transfer
from dsp_lab.errors import MeasurementError
from dsp_lab.io import write_wav_float32
from dsp_lab.reference import transfer as R
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

FS = 48000.0


def _jsonable(v):
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return f if math.isfinite(f) else str(f)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    return v


def guarded(fn):
    def run():
        try:
            return fn()
        except MeasurementError as exc:
            return {"outcome": "ERROR", "code": exc.code, "message": exc.message[:300]}
        except Exception as exc:  # recorded, never hidden
            return {"outcome": "EXCEPTION", "type": type(exc).__name__, "message": str(exc)[:300],
                    "traceback": traceback.format_exc(limit=3)}
    run.__name__ = fn.__name__
    return run


def _ms(period, nyquist=True, dc=True):
    k_hi = period // 2 if nyquist else period // 2 - 1
    amp, ph = gen.multisine_components(period, 1, k_hi, rms=0.25, include_dc=dc)
    return amp, ph, gen.multisine(period, period, amp, ph)


def _gd_meta(est, method):
    try:
        g = est.group_delay(method)
    except MeasurementError as exc:
        return {"method": method, "outcome": "ERROR", "code": exc.code}
    v = g.samples[np.isfinite(g.samples)]
    return {"method": method, "median_samples": float(np.median(v)) if v.size else None,
            "bins_reported": int(v.size),
            "absolute": getattr(g, "absolute", "field absent (no ambiguity metadata)"),
            "modulus_samples": getattr(g, "modulus_samples", "field absent")}


# ---------------------------------------------------------------------------- LAB-M2-001

@guarded
def lab_m2_001():
    """Periodic delays D, D+P, D+2P give identical steady-state data."""
    p = 4096
    amp, ph, xp = _ms(p)
    out = {}
    for d in (37, 37 + p, 37 + 2 * p):
        x = np.tile(xp, 6)
        y = P.delay(x, d)
        est = transfer.estimate_periodic(xp, y, FS, warmup_periods=3)
        ir = impulse.deconvolve(est, beta=0.0)
        out[f"D={d}"] = {"phase_difference": _gd_meta(est, "phase-difference"), "ir_ramp": _gd_meta(est, "ir-ramp"),
                         "ir_peak_time_samples": ir.diagnostics["peak_time_samples"],
                         "ir_peak_time_absolute": ir.diagnostics.get("peak_time_absolute", "field absent")}
    L = 1 << 15
    xi = np.zeros(L)
    xi[0] = 1.0
    for d in (37, 20000):
        est = transfer.estimate_aperiodic(xi, P.delay(xi, d), FS)
        out[f"aperiodic D={d}"] = {"n_fft": est.n_fft, "phase_difference": _gd_meta(est, "phase-difference"),
                                   "ir_ramp": _gd_meta(est, "ir-ramp")}
    return out


# ---------------------------------------------------------------------------- LAB-M2-002

@guarded
def lab_m2_002():
    out = {}
    for n, t in ((5, 2), (7, 3), (1001, 500), (8, 3), (8, 4)):
        h = np.zeros(n)
        h[t] = 1.0
        H = np.fft.rfft(h)
        tau = transfer.group_delay_ir_ramp(H, np.zeros(H.size, dtype=np.uint8), n)
        out[f"N={n}, impulse at index {t}"] = {"tau_samples": float(np.median(tau)),
                                               "centred_representative": t if t < (n + 1) // 2 else t - n}
    amp, ph = gen.multisine_components(1001, 1, None, rms=0.25)
    x = gen.multisine(1001, 1001, amp, ph)
    out["odd-period multisine generator (P=1001): rms requested 0.25"] = {
        "rms": float(np.sqrt(np.mean(x * x))), "phase_of_bin_500": float(ph[500])}
    return out


# ---------------------------------------------------------------------------- LAB-M2-003

@guarded
def lab_m2_003():
    """Strong stationary multisine plus a weak component at bin 300 that changes every period."""
    p, w, m = 4096, 1, 4
    amp, ph, xp = _ms(p)
    x = np.tile(xp, w + m)
    y = x.copy()
    n = np.arange(p)
    c = 0.0006
    for q in range(w + m):
        y[q * p:(q + 1) * p] += c * (q + 1) * np.cos(2 * np.pi * 300 * n / p)
    seg = y[w * p:].reshape(m, p)
    ybar = seg.mean(axis=0)
    glob = 20 * math.log10(max(math.sqrt(np.mean((s - ybar) ** 2)) for s in seg) / math.sqrt(np.mean(ybar ** 2)))
    est = transfer.estimate_periodic(xp, y, FS)
    return {"global_period_deviation_db": glob,
            "bin_300_reason": transfer.REASONS[int(est.reasons[300])],
            "bin_300_H": [float(np.real(est.H[300])), float(np.imag(est.H[300]))] if np.isfinite(est.H[300]) else None,
            "bin_300_error_vs_device_gain_1": float(abs(est.H[300] - 1.0)) if np.isfinite(est.H[300]) else None,
            "bins_flagged_non_stationary": int(np.count_nonzero(est.reasons == getattr(transfer, "NON_STATIONARY", 4)))}


# ---------------------------------------------------------------------------- CLI helpers

def _cli(args):
    from dsp_lab.cli import main
    return main(args)


def _report(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------- LAB-M2-004

@guarded
def lab_m2_004():
    p = 2048
    amp, ph, xp = _ms(p)
    good = np.tile(xp, 5)
    bad = good.copy()
    bad[:p] *= 0.5                      # first period malformed (half amplitude)
    out = {}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for name, stim in (("first period at half amplitude", bad), ("well-formed stream", good)):
            write_wav_float32(d / "s.wav", stim, FS)
            # the device sees what was actually played
            write_wav_float32(d / "c.wav", stim.astype(np.float32).astype(np.float64), FS)
            rc = _cli(["transfer", str(d / "s.wav"), str(d / "c.wav"), "--mode", "periodic", "--period", str(p),
                       "--json", str(d / "r.json")])
            rec = _report(d / "r.json")["results"][0]
            entry = {"exit_code": rc, "verdict": rec["verdict"], "error": (rec.get("error") or {}).get("code")}
            if rc == 0:
                H = np.load(d / next(a["file"] for a in rec["measurements"]["artifacts"] if a["name"] == "H"))
                entry["median_abs_H_for_a_unity_device"] = float(np.nanmedian(np.abs(H)))
            out[name] = entry
        write_wav_float32(d / "s.wav", good, FS)
        write_wav_float32(d / "c.wav", good, FS)
        rc = _cli(["transfer", str(d / "s.wav"), str(d / "c.wav"), "--mode", "periodic", "--period", str(p - 48),
                   "--json", str(d / "r.json")])
        rec = _report(d / "r.json")["results"][0]
        out["declared period 2000 for a 2048-sample periodic stimulus"] = {
            "exit_code": rc, "verdict": rec["verdict"], "error": (rec.get("error") or {}).get("code")}
    return out


# ---------------------------------------------------------------------------- LAB-M2-005 / 006

def _sweep():
    return np.concatenate([gen.faded_exponential_sweep(FS, 1 << 15, 50.0, 20000.0, 0.5, 1024), np.zeros(1 << 13)])


@guarded
def lab_m2_005():
    """Identical capture submitted as both repeat and level evidence for a NONLINEAR device."""
    x = _sweep()
    xq = x.astype(np.float32).astype(np.float64)
    y = P.soft_clip(xq, 2.0)
    out = {}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        write_wav_float32(d / "s.wav", x, FS)
        write_wav_float32(d / "c.wav", y, FS)
        rc = _cli(["transfer", str(d / "s.wav"), str(d / "c.wav"), "--repeat", str(d / "c.wav"),
                   "--level-stimulus", str(d / "s.wav"), "--level-capture", str(d / "c.wav"),
                   "--json", str(d / "r.json")])
        rec = _report(d / "r.json")["results"][0]
        out["tanh device, identical files as repeat and level evidence"] = {
            "exit_code": rc, "verdict": rec["verdict"], "error": (rec.get("error") or {}).get("code"),
            "classification": ((rec.get("measurements") or {}).get("applicability") or {}).get("classification")}
    est = transfer.estimate_aperiodic(xq, y, FS)
    a = linearity.assess(repeat_pair=(est, est), level_pair=(est, est))
    out["library: assess(repeat=(e, e), level=(e, e)) for the tanh device"] = {"classification": a.classification}
    return out


@guarded
def lab_m2_006():
    x = _sweep()
    xq = x.astype(np.float32).astype(np.float64)
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    y = P.iir_filter(b, a, xq)
    lo = 0.25 * xq
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        write_wav_float32(d / "s.wav", x, FS)
        write_wav_float32(d / "c.wav", y, FS)
        write_wav_float32(d / "c2.wav", P.iir_filter(b, a, xq), FS)
        write_wav_float32(d / "sl.wav", lo, FS)
        write_wav_float32(d / "cl.wav", P.iir_filter(b, a, lo.astype(np.float32).astype(np.float64)), FS)
        rc = _cli(["transfer", str(d / "s.wav"), str(d / "c.wav"), "--repeat", str(d / "c2.wav"),
                   "--level-stimulus", str(d / "sl.wav"), "--level-capture", str(d / "cl.wav"),
                   "--json", str(d / "r.json")])
        rec = _report(d / "r.json")["results"][0]
    m = rec.get("measurements") or {}
    places = {"measurements.applicability.classification": (m.get("applicability") or {}).get("classification"),
              "measurements.transfer.applicability": (m.get("transfer") or {}).get("applicability"),
              "metric applicability": next((x["value"] for x in rec.get("metrics", []) if x["metric"] == "applicability"),
                                           None)}
    return {"exit_code": rc, "places": places, "consistent": len(set(places.values())) == 1}


# ---------------------------------------------------------------------------- LAB-M2-007

@guarded
def lab_m2_007():
    n = 200000
    x = np.zeros(n)
    x[0] = 1.0
    y = x.copy()
    y[195000] = 0.0005                   # -66 dB late arrival inside the final 5 % (10,000 samples)
    tail = y[-10000:]
    out = {"tail_rms_db_re_peak": 20 * math.log10(math.sqrt(np.mean(tail ** 2))),
           "tail_peak_db_re_peak": 20 * math.log10(np.max(np.abs(tail)))}
    try:
        est = transfer.estimate_aperiodic(x, y, FS)
        out["estimate"] = {"outcome": "accepted", "tail": est.diagnostics.get("tail")}
    except MeasurementError as exc:
        out["estimate"] = {"outcome": "ERROR", "code": exc.code}
    return out


# ---------------------------------------------------------------------------- LAB-M2-008

@guarded
def lab_m2_008():
    """Identity device plus a recurring 18 kHz interference burst at t = 500 that is also present in the
    noise-only capture: its bins are masked LOW_SNR, yet the regularised IR shows a -30 dB 'echo'."""
    L = 1 << 14
    x = np.zeros(L)
    x[0] = 1.0
    n = np.arange(L)
    burst = 0.03 * np.exp(-0.5 * ((n - 500) / 50.0) ** 2) * np.cos(2 * np.pi * 18000 * n / FS)
    y = x + burst
    est = transfer.estimate_aperiodic(x, y, FS, noise=burst)
    ir = impulse.deconvolve(est)
    masked = int(np.count_nonzero(~est.magnitude_valid))
    return {"bins_masked": masked, "reasons": est.summary()["bin_reasons"],
            "raw_ir_abs_at_500": float(abs(ir.causal[500])),
            "raw_ir_peak_outside_t0_db": 20 * math.log10(float(np.max(np.abs(ir.causal[100:L])))),
            "trust_floor": ir.diagnostics.get("invalid_bin_contribution_max_abs", "field absent"),
            "raw_trust_floor_with_noise_margin": ir.diagnostics.get("raw_trust_floor", "field absent"),
            "reported_peak_time_samples": ir.diagnostics.get("peak_time_samples"),
            "reported_peak_source": ir.diagnostics.get("peak_source", "raw (field absent)"),
            "validated_ir_abs_at_500": (float(abs(ir.validated[500])) if getattr(ir, "validated", None) is not None
                                        else "no validated reconstruction"),
            "policy": ir.diagnostics.get("reconstruction_policy", "field absent"),
            "strong interference (burst amplitude 2.0, direct path 1.0)": _strong_burst(x, n)}


def _strong_burst(x, n):
    burst = 2.0 * np.exp(-0.5 * ((n - 500) / 50.0) ** 2) * np.cos(2 * np.pi * 18000 * n / FS)
    est = transfer.estimate_aperiodic(x, x + burst, FS, noise=burst)
    ir = impulse.deconvolve(est)
    return {"reported_peak_time_samples": ir.diagnostics.get("peak_time_samples"),
            "reported_peak_value": ir.diagnostics.get("peak_value"),
            "reported_peak_source": ir.diagnostics.get("peak_source", "raw (field absent)"),
            "raw_peak_above_trust_floor": ir.diagnostics.get("raw_peak_above_trust_floor", "field absent")}


# ---------------------------------------------------------------------------- LAB-M2-009

@guarded
def lab_m2_009():
    out = {}
    for p in (1001, 4095, 4800, 3000):
        try:
            amp, ph = gen.multisine_components(p, 1, None, rms=0.25, include_dc=True)
            xp = gen.multisine(p, p, amp, ph)
            est = transfer.estimate_periodic(xp, P.delay(np.tile(xp, 5), 11), FS)
            g = est.group_delay("ir-ramp").samples
            out[f"P={p}"] = {"rms": float(np.sqrt(np.mean(xp ** 2))),
                             "ir_ramp_median": float(np.nanmedian(g)),
                             "max_complex_error": float(np.nanmax(np.abs(est.H - R.delay_response(11, est.omega))))}
        except Exception as exc:
            out[f"P={p}"] = {"outcome": type(exc).__name__, "message": str(exc)[:200]}
    for fs in (44100.0, 96000.0, 192000.0):
        x = np.zeros(1 << 13)
        x[0] = 1.0
        est = transfer.estimate_aperiodic(x, P.delay(x, 10), fs)
        g = est.group_delay("phase-difference")
        out[f"fs={fs:g}"] = {"gd_seconds_median": float(np.nanmedian(g.seconds)), "expected": 10 / fs}
    return out


# ---------------------------------------------------------------------------- LAB-M2-010

@guarded
def lab_m2_010():
    out = {}
    p = 2048
    amp, ph, xp = _ms(p)
    x = np.tile(xp, 5)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        write_wav_float32(d / "s.wav", x, FS)
        write_wav_float32(d / "c.wav", x, FS)
        write_wav_float32(d / "n.wav", gen.white_noise(x.size, 1e-4, 3), FS)
        xi = np.zeros(4096)
        xi[0] = 1.0
        write_wav_float32(d / "si.wav", xi, FS)
        write_wav_float32(d / "ci.wav", xi, FS)
        cases = {"periodic + --noise": (["--mode", "periodic", "--period", str(p), "--noise", str(d / "n.wav")], "s", "c"),
                 "cross-spectral + --noise": (["--mode", "cross-spectral", "--noise", str(d / "n.wav")], "s", "c"),
                 "aperiodic (impulse stimulus) + --period": (["--period", str(p)], "si", "ci"),
                 "impulse + --beta": (["--mode", "impulse", "--beta", "1e-6"], "si", "ci")}
        for name, (extra, s_, c_) in cases.items():
            rc = _cli(["transfer", str(d / f"{s_}.wav"), str(d / f"{c_}.wav"), *extra, "--json", str(d / "r.json")])
            try:
                rec = _report(d / "r.json")["results"][0]
                out[name] = {"exit_code": rc, "verdict": rec["verdict"], "error": (rec.get("error") or {}).get("code"),
                             "settings": (rec.get("measurements") or {}).get("settings",
                                                                              "no supplied/applied record")}
            except Exception as exc:
                out[name] = {"exit_code": rc, "report": f"none ({type(exc).__name__})"}
    return out


FINDINGS = [lab_m2_001, lab_m2_002, lab_m2_003, lab_m2_004, lab_m2_005, lab_m2_006, lab_m2_007, lab_m2_008,
            lab_m2_009, lab_m2_010]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    src = Path(dsp_lab.__file__).resolve().parents[1]
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = "unknown"
    res = {"label": a.label, "source_tree": str(src), "source_commit": commit, "dsp_lab_version": dsp_lab.__version__,
           "configuration": {"version": config.active().version, "sha256": config.active().sha256}, "findings": {}}
    import io
    import contextlib
    for f in FINDINGS:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            res["findings"][f.__name__.upper().replace("_", "-")] = f()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(_jsonable(res), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {a.out} ({a.label}, {commit[:7]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
