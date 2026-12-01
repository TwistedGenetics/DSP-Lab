#!/usr/bin/env python3
"""Retrospective M2.1 verification matrices (review document 9) against the frozen M2.1 baseline 7349a3c.

Run with the BASELINE tree on the path, never the current one:
  git worktree add --detach /tmp/m21base 7349a3cfeae556eaab136eb15af413d25dab8e02
  PYTHONPATH=/tmp/m21base/src python scripts/review/m2_1_verification.py --out results/m2.1/verification/matrices.json

References are independent of the implementation under test: closed-form phase and group delay of pure (integer
and fractional) delays, of a first-order all-pass and of a two-path comb; period statistics computed here from
their definitions with numpy; argument outcomes from the documented contract. The analyzer is only called, never
copied. Exit 0 = written (findings are data, not a verdict).
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

import dsp_lab
from dsp_lab import config
from dsp_lab.analysis import impulse, transfer as T
from dsp_lab.errors import MeasurementError
from dsp_lab.io import write_wav_float32
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

FS = 48000.0
STEP_KEY = "measurement_validity.transfer.max_phase_step_rad"
NUM_REQ = 1e-6          # gd_absolute_numerical_accuracy_samples of configuration 4.0.0 (E2)


def _j(v):
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return f if math.isfinite(f) else str(f)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, dict):
        return {str(k): _j(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_j(x) for x in v]
    return v


# ------------------------------------------------------------------ LAB-M2-011: group delay

def _w(n: int) -> np.ndarray:
    return 2.0 * np.pi * np.arange(n // 2 + 1) / n


def _rep(d: float, n: int) -> float:
    """Representative of a delay modulo N in (-N/2, N/2] (periodic data determine D only modulo N)."""
    r = d - n * round(d / n)
    return r + n if r <= -n / 2 else r


def _gd_case(H, valid, n, ms, ref_tau, label, extra=None):
    tau = T.group_delay_phase_difference(H, valid, n, ms)
    acc = np.isfinite(tau)
    err = np.abs(tau[acc] - ref_tau[acc]) if np.any(acc) else np.zeros(0)
    # agreement with the derivative of the implementation's own unwrapped phase (central difference inside runs)
    ph, runs = T.unwrap_segments(H, valid, ms)
    cd = np.full(H.size, np.nan)
    for a, b in runs:
        if b - a >= 3:
            cd[a + 1:b - 1] = -(ph[a + 2:b] - ph[a:b - 2]) / (2.0 * 2.0 * np.pi / n)
    both = acc & np.isfinite(cd)
    rec = {"label": label, "N": n, "max_phase_step_rad": ms, "representative_range_samples": ms * n / (2 * np.pi),
           "bins": int(H.size), "accepted": int(acc.sum()),
           "max_abs_error_samples": float(err.max()) if err.size else None,
           "wrong_values_over_requirement": int((err > NUM_REQ).sum()),
           "wrong_sign": int(np.sum(np.sign(tau[acc]) != np.sign(ref_tau[acc]))) if np.any(acc) else 0,
           "unwrapped_phase_derivative_max_diff": float(np.max(np.abs(tau[both] - cd[both]))) if np.any(both) else None,
           "bins_with_value_but_no_unwrapped_derivative": int(np.sum(acc & ~np.isfinite(cd)))}
    if extra:
        rec.update(extra)
    return rec


def gd_matrix() -> dict:
    out: dict = {"pure_delays": [], "nonlinear_phase": [], "masks_and_nulls": [], "full_path": {}}
    sizes = (1024, 4096, 4097, 16384)
    steps = (0.5, math.pi / 2, 2.4, 3.0)
    for n in sizes:
        w = _w(n)
        for ms in steps:
            r = ms * n / (2 * math.pi)
            ds = [0.0, 1.0, -1.0, 37.0, -37.0, 100.37, -100.37, n / 4, -n / 4, r - 1.0, -(r - 1.0), r + 1.0,
                  -(r + 1.0), r * (1 - 1e-9), r * (1 + 1e-9), float(n - 10), float(-(n - 10)), n / 2 - 3.0]
            for d in ds:
                rep = _rep(d, n)
                H = np.exp(-1j * w * d)
                inside = abs(rep) < r * (1 - 1e-12)
                outside = abs(rep) > r * (1 + 1e-12)
                rec = _gd_case(H, np.ones(H.size, bool), n, ms, np.full(H.size, rep), f"D={d:g}",
                               {"D": d, "D_modulo_N": rep,
                                "expected": "all interior bins" if inside else ("no bin" if outside else "boundary")})
                rec["interior_bins"] = int(H.size - 2)
                rec["matches_expected_acceptance"] = (rec["accepted"] == H.size - 2 if inside else
                                                      rec["accepted"] == 0 if outside else None)
                out["pure_delays"].append(rec)
    # nonlinear phase: first-order all-pass H = (a + z^-1)/(1 + a z^-1), phi = -w + 2 atan2(a sin w, 1 + a cos w),
    # tau = (1 - a^2) / (1 + 2 a cos w + a^2)
    for n in (1024, 4096):
        w = _w(n)
        dw = 2 * np.pi / n
        for a in (0.3, -0.6, 0.9):
            z = np.exp(-1j * w)
            H = (a + z) / (1 + a * z)
            phi = lambda x: -x + 2 * np.arctan2(a * np.sin(x), 1 + a * np.cos(x))          # noqa: E731
            ref_cd = -(phi(w + dw) - phi(w - dw)) / (2 * dw)
            tau_true = (1 - a * a) / (1 + 2 * a * np.cos(w) + a * a)
            rec = _gd_case(H, np.ones(H.size, bool), n, math.pi / 2, ref_cd, f"all-pass a={a}")
            t2 = T.group_delay_phase_difference(H, np.ones(H.size, bool), n, math.pi / 2)
            ok = np.isfinite(t2)
            # discretisation bound (dw^2/6) max|tau''| on a fine grid around each bin
            wf = np.linspace(0, np.pi, 200001)
            tf = (1 - a * a) / (1 + 2 * a * np.cos(wf) + a * a)
            d2 = np.max(np.abs(np.gradient(np.gradient(tf, wf), wf)))
            rec.update({"vs_closed_form_tau_max_abs": float(np.max(np.abs(t2[ok] - tau_true[ok]))),
                        "discretisation_bound_dw2_over_6_max_tau2": float(dw * dw / 6 * d2)})
            out["nonlinear_phase"].append(rec)
    # sparse excitation / invalid bins / discontinuous segments; nulls and phase discontinuities
    rng = np.random.default_rng(11)
    n = 4096
    w = _w(n)
    H = np.exp(-1j * w * 300.25)
    for label, valid in (("random 20 % invalid bins", rng.random(H.size) > 0.2),
                         ("two separated valid bands", (np.arange(H.size) > 100) & (np.arange(H.size) < 600) |
                          (np.arange(H.size) > 1200) & (np.arange(H.size) < 1900)),
                         ("sparse: every 3rd bin valid", np.arange(H.size) % 3 == 0)):
        rec = _gd_case(H, valid, n, math.pi / 2, np.full(H.size, 300.25), label)
        tau = T.group_delay_phase_difference(H, valid, n, math.pi / 2)
        acc = np.isfinite(tau)
        k = np.nonzero(acc)[0]
        rec["accepted_bins_with_an_invalid_neighbour"] = int(np.sum(~valid[k - 1] | ~valid[k] | ~valid[np.minimum(k + 1, H.size - 1)]))
        out["masks_and_nulls"].append(rec)
    for M in (16, 100):
        Hc = np.exp(-1j * w * 40.0) * (1 + np.exp(-1j * w * M))     # nulls at w = (2m+1) pi / M, sign flips there
        valid = np.abs(Hc) > 1e-9
        ref = np.full(Hc.size, 40.0 + M / 2.0)
        rec = _gd_case(Hc, valid, n, math.pi / 2, ref, f"two-path comb, nulls every {n // M} bins (M = {M})")
        tau = T.group_delay_phase_difference(Hc, valid, n, math.pi / 2)
        acc = np.isfinite(tau)
        k = np.nonzero(acc)[0]
        flips = np.sign(np.cos(w * M / 2))                          # real amplitude 2 cos(wM/2) changes sign at nulls
        rec["accepted_bins_spanning_a_sign_flip"] = int(np.sum((flips[k - 1] != flips[k]) | (flips[k] != flips[np.minimum(k + 1, Hc.size - 1)])))
        out["masks_and_nulls"].append(rec)
    Hj = np.exp(-1j * w * 10.0)
    Hj[1000:] *= -1.0                                               # an explicit phase discontinuity of pi
    rec = _gd_case(Hj, np.ones(Hj.size, bool), n, math.pi / 2, np.full(Hj.size, 10.0), "phase jump of pi at bin 1000")
    tau = T.group_delay_phase_difference(Hj, np.ones(Hj.size, bool), n, math.pi / 2)
    rec["values_at_bins_999_1000"] = [None if not np.isfinite(t) else float(t) for t in tau[999:1001]]
    out["masks_and_nulls"].append(rec)
    out["full_path"] = gd_full_path()
    return out


def _period(p: int, k1: int = 1, k2: int | None = None) -> np.ndarray:
    amp, ph = gen.multisine_components(p, k1, k2 or p // 2, rms=0.25, include_dc=True)
    return gen.multisine(p, p, amp, ph)


def gd_full_path() -> dict:
    res = {}

    def run(per, d, xp=None, ms=None):
        xp = _period(per) if xp is None else xp
        y = P.delay(np.tile(xp, 7), d % per + per)[per:per + 5 * per]
        ctx = config.overridden({STEP_KEY: ms}) if ms is not None else contextlib.nullcontext()
        with ctx:
            est = T.estimate_periodic(xp, y, FS, warmup_periods=1)
            g = est.group_delay("phase-difference")
        v = g.samples[np.isfinite(g.samples)]
        rep = _rep(float(d), per)
        return {"period": per, "D": d, "D_modulo_P": rep, "max_phase_step_rad": est.max_phase_step_rad,
                "bins_reported": int(v.size), "valid_bins": int(np.count_nonzero(est.phase_valid)),
                "max_abs_error_samples": float(np.max(np.abs(v - rep))) if v.size else None,
                "representative_range_samples": list(g.representative_range_samples), "absolute": g.absolute,
                "modulus_samples": g.modulus_samples}
    res["review counterexample N=4096 D=1536 step 2.4"] = run(4096, 1536, ms=2.4)
    res["N=4096 D=1536 default step"] = run(4096, 1536)
    for d in (0, 37, -37, 1023, 1024, 1025, -1023, -1024, -1025):
        res[f"N=4096 D={d}"] = run(4096, d)
    try:
        res["odd period N=4095 D=100"] = run(4095, 100)
    except MeasurementError as exc:
        res["odd period N=4095 D=100"] = {"outcome": "ERROR", "code": exc.code, "message": exc.message[:200]}
    res["sparse excitation (bins 100..300) N=4096 D=200"] = run(4096, 200, xp=_period(4096, 100, 300))
    return res


# ------------------------------------------------------------------ LAB-M2-012: periodic stationarity

def _ref_state(seg: np.ndarray) -> dict:
    ybar = seg.mean(axis=0)
    rms = math.sqrt(float(np.mean(ybar * ybar)))
    mdev = max(math.sqrt(float(np.mean((s - ybar) ** 2))) for s in seg)
    state = "nonzero_mean" if rms > 0 else ("zero_mean_with_variation" if mdev > 0 else "silent")
    return {"state": state, "deviation_db": (20 * math.log10(mdev / rms) if rms > 0 and mdev > 0 else
                                             (-math.inf if rms > 0 else (math.inf if mdev > 0 else None)))}


def stationarity_matrix() -> dict:
    per = 2048
    xp = _period(per)
    rng = np.random.default_rng(5)
    lo = np.fft.irfft(np.where(np.arange(per // 2 + 1) < 200, np.fft.rfft(xp), 0), per)
    hi = xp - lo
    fixtures = {
        "identical periods": np.tile(xp, 5),
        "alternating sign, 4 analysed periods (even)": np.tile(xp, 5) * np.repeat([1, 1, -1, 1, -1], per),
        "alternating sign, 5 analysed periods (odd)": np.tile(xp, 6) * np.repeat([1, 1, -1, 1, -1, 1], per),
        "silent": np.zeros(5 * per),
        "near-silent (1e-12 x identical periods)": 1e-12 * np.tile(xp, 5),
        "near-silent noise (1e-12 rms)": 1e-12 * rng.standard_normal(5 * per),
        "small nonzero mean, large variation (1, -0.9, 1, -0.9)": np.tile(xp, 5) * np.repeat([1, 1, -0.9, 1, -0.9], per),
        "amplitude modulation (1, 0.9, 1.1, 1.0)": np.tile(xp, 5) * np.repeat([1, 1, 0.9, 1.1, 1.0], per),
        "phase modulation (period shifted by 0, 1, 0, 1 samples)": np.concatenate(
            [xp, xp, np.roll(xp, 1), xp, np.roll(xp, 1)]),
        "random noise only": 0.1 * rng.standard_normal(5 * per),
        "intermittent (x, 0, x, 0)": np.concatenate([xp, xp, np.zeros(per), xp, np.zeros(per)]),
        "time-varying gain ramp (1 -> 0.5)": np.tile(xp, 5) * np.linspace(1.0, 0.5, 5 * per),
        "stable linear processor (8-tap FIR, steady state)": P.fir_filter(np.array(
            [0.5, 0.3, -0.2, 0.1, 0.05, -0.02, 0.01, 0.005]), np.tile(xp, 5)),
        "frequency-dependent cancellation (low band steady, high band alternating)": np.tile(lo, 5) +
            np.tile(hi, 5) * np.repeat([1, 1, -1, 1, -1], per),
    }
    out = {}
    for name, y in fixtures.items():
        seg = y[per:].reshape(-1, per)
        ref = _ref_state(seg)
        Ys = np.fft.rfft(seg, axis=1)
        Yb = Ys.mean(axis=0)
        ref_bins_zero_mean_var = int(np.sum((np.abs(Yb) == 0) & (np.sqrt(np.mean(np.abs(Ys - Yb) ** 2, axis=0)) > 0)))
        rec = {"reference": ref, "reference_bins_zero_mean_with_variation": ref_bins_zero_mean_var}
        try:
            est = T.estimate_periodic(xp, y, FS, strict=False)
            d = est.diagnostics
            st = d.get("stationarity", {})
            pb = {k: v for k, v in (d.get("per_bin_stationarity") or {}).items() if k != "evidence"}
            rec.update({"outcome": "estimate", "global_state": st.get("global_state"),
                        "max_period_deviation_db": d.get("max_period_deviation_db"), "per_bin": pb,
                        "valid_bins": int(np.count_nonzero(est.phase_valid))})
            rec["state_matches_reference"] = st.get("global_state") == ref["state"]
        except MeasurementError as exc:
            rec.update({"outcome": "ERROR", "code": exc.code, "message": exc.message[:200]})
        try:
            T.estimate_periodic(xp, y, FS, strict=True)
            rec["strict"] = "accepted"
        except MeasurementError as exc:
            rec["strict"] = f"ERROR {exc.code}"
        out[name] = rec
    return out


# ------------------------------------------------------------------ LAB-M2-013: impulse-response peaks

def peak_matrix() -> dict:
    L = 4096
    x = np.zeros(L)
    x[0] = 1.0
    rng = np.random.default_rng(13)
    lp = P.hann_windowed_sinc(63, 0.25)
    fixtures = {
        "silent": np.zeros(L), "positive impulse at 0": x.copy(), "negative impulse at 0": -x,
        "delayed arrival 37": P.delay(x, 37), "fractional delay 37.5 (ideal)": np.fft.irfft(
            np.fft.rfft(x) * np.exp(-1j * _w(L) * 37.5), L),
        "two equal peaks (0.5 at 10 and 30)": P.echoes(np.zeros(L), []) + 0.5 * (P.delay(x, 10) + P.delay(x, 30)),
        "noise only (rms 1e-3)": 1e-3 * rng.standard_normal(L), "very low amplitude (1e-300 at 5)": 1e-300 * P.delay(x, 5),
        "pre-ringing (63-tap linear-phase FIR)": P.fir_filter(lp, x),
    }
    out = {"direct": {}, "deconvolution": {}}
    for name, y in fixtures.items():
        rec = {}
        for nz in (None, "noise reference rms 1e-3"):
            try:
                ir = impulse.direct_impulse(x, y, FS, noise=None if nz is None else 1e-3 * rng.standard_normal(L),
                                            strict=False)
                dg = ir.diagnostics
                t = dg.get("peak_time_samples")
                rec[nz or "no noise reference"] = {
                    "peak_present": dg.get("peak_present"), "peak_time_samples": t, "peak_value": dg.get("peak_value"),
                    "value_consistent_with_response": (None if t is None else bool(
                        float(ir.causal[int(t)]) == dg["peak_value"])),
                    "peak_is_largest_magnitude": (None if t is None else bool(
                        abs(dg["peak_value"]) == float(np.max(np.abs(ir.causal))))),
                    "trust": {k: dg.get(k) for k in dg if "trust" in k or "above" in k}}
            except MeasurementError as exc:
                rec[nz or "no noise reference"] = {"outcome": "ERROR", "code": exc.code}
            except Exception as exc:                                       # recorded, never hidden
                rec[nz or "no noise reference"] = {"outcome": "EXCEPTION", "type": type(exc).__name__,
                                                   "message": str(exc)[:200]}
        out["direct"][name] = rec
    # deconvolution paths: periodic (band-limited and full), aperiodic regularised
    per = 2048
    for label, xp, dev in (("periodic, full band, delay 37", _period(per), lambda s: P.delay(s, 37)),
                           ("periodic, band-limited (bins 100..400), delay 37", _period(per, 100, 400),
                            lambda s: P.delay(s, 37)),
                           ("periodic, silent capture", _period(per), lambda s: 0.0 * s)):
        y = dev(np.tile(xp, 5))
        try:
            ir = impulse.deconvolve(T.estimate_periodic(xp, y, FS, strict=False))
            out["deconvolution"][label] = {k: ir.diagnostics.get(k) for k in (
                "peak_present", "peak_time_samples", "peak_value", "raw_peak_present", "raw_peak_time_samples")}
        except MeasurementError as exc:
            out["deconvolution"][label] = {"outcome": "ERROR", "code": exc.code}
    sw = gen.faded_exponential_sweep(FS, 8192, 100.0, 10000.0, 0.5)
    if sw is not None:
        for beta in (1e-10, 1e-3):
            y = P.delay(np.concatenate([sw, np.zeros(2048)]), 37)
            try:
                ir = impulse.deconvolve(T.estimate_aperiodic(sw, y, FS, strict=False), beta=beta)
                out["deconvolution"][f"aperiodic sweep, beta {beta:g}, delay 37"] = {k: ir.diagnostics.get(k) for k in (
                    "peak_present", "peak_time_samples", "peak_value", "raw_peak_present", "raw_peak_time_samples")}
            except MeasurementError as exc:
                out["deconvolution"][f"aperiodic sweep, beta {beta:g}"] = {"outcome": "ERROR", "code": exc.code}
    out["cli_json_vs_metrics"] = _cli_peak()
    return out


def _cli(args: list[str], d: Path) -> dict:
    from dsp_lab.cli import main
    js = d / "r.json"
    if js.exists():
        js.unlink()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        code = main(args + ["--json", str(js)])
    rec = json.loads(js.read_text())["results"][0] if js.exists() else {}
    return {"exit": code, "verdict": rec.get("verdict"), "error": (rec.get("error") or {}).get("code"),
            "message": ((rec.get("error") or {}).get("message") or "")[:200], "metrics": rec.get("metrics"),
            "measurements": rec.get("measurements")}


def _cli_peak() -> dict:
    out = {}
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        xi = np.zeros(8192)
        xi[0] = 1.0
        write_wav_float32(d / "s.wav", xi, FS)
        for name, y in (("silent", np.zeros(8192)), ("delay 5", P.delay(xi, 5))):
            write_wav_float32(d / "c.wav", y, FS)
            r = _cli(["transfer", str(d / "s.wav"), str(d / "c.wav"), "--mode", "impulse"], d)
            m = {x.get("metric"): {"value": x.get("value"), "value_status": x.get("value_status")}
                 for x in (r.get("metrics") or []) if isinstance(x, dict)}
            meas = r.get("measurements") or {}
            dg = (meas.get("impulse_response") or {}).get("diagnostics") or {}
            jpk = {k: v for k, v in dg.items() if "peak" in k}
            mpk = {k: v for k, v in m.items() if k and "peak" in k}
            agree = (mpk.get("ir_peak_present", {}).get("value") == dg.get("peak_present"))
            out[name] = {"exit": r["exit"], "verdict": r["verdict"], "cli_metrics_with_peak": mpk,
                         "json_impulse_response_diagnostics_peak": jpk, "metric_agrees_with_json": agree}
    return out


# ------------------------------------------------------------------ LAB-M2-014: arguments

def argument_matrix() -> dict:
    out = {}
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        xi = np.zeros(8192)
        xi[0] = 1.0
        write_wav_float32(d / "si.wav", xi, FS)
        write_wav_float32(d / "ci.wav", P.delay(xi, 5), FS)
        xp = _period(2048)
        write_wav_float32(d / "sp.wav", xp, FS)
        write_wav_float32(d / "cp.wav", np.tile(xp, 5), FS)
        rng = np.random.default_rng(2)
        xn = 0.25 * rng.standard_normal(1 << 15)
        write_wav_float32(d / "sn.wav", xn, FS)
        write_wav_float32(d / "cn.wav", xn, FS)
        cases = {
            "impulse --beta 0": (["si", "ci", "--mode", "impulse", "--beta", "0"], "UNSUPPORTED_ARGUMENT"),
            "impulse --beta 0.0": (["si", "ci", "--mode", "impulse", "--beta", "0.0"], "UNSUPPORTED_ARGUMENT"),
            "cross-spectral --beta 0.0": (["sn", "cn", "--mode", "cross-spectral", "--beta", "0.0"],
                                          "UNSUPPORTED_ARGUMENT"),
            "aperiodic --beta 0 (valid zero regularisation)": (["si", "ci", "--beta", "0"], "applied 0"),
            "aperiodic --beta 0.0 (valid zero regularisation)": (["si", "ci", "--beta", "0.0"], "applied 0"),
            "aperiodic --beta -1": (["si", "ci", "--beta", "-1"], "rejected by the parser (exit 2)"),
            "aperiodic --period 0": (["si", "ci", "--period", "0"], "UNSUPPORTED_ARGUMENT"),
            "impulse --period 0": (["si", "ci", "--mode", "impulse", "--period", "0"], "UNSUPPORTED_ARGUMENT"),
            "periodic --period 0": (["sp", "cp", "--mode", "periodic", "--period", "0"], "BAD_ARGUMENT"),
            "periodic --period 1": (["sp", "cp", "--mode", "periodic", "--period", "1"], "BAD_ARGUMENT"),
            "periodic --period -5": (["sp", "cp", "--mode", "periodic", "--period", "-5"], "BAD_ARGUMENT"),
            "periodic --period 2048 (valid)": (["sp", "cp", "--mode", "periodic", "--period", "2048"], "estimate"),
            "periodic without --period": (["sp", "cp", "--mode", "periodic"], "BAD_ARGUMENT or documented default"),
            "impulse --sweep-harmonics (boolean flag supplied)": (["si", "ci", "--mode", "impulse",
                                                                   "--sweep-harmonics"], "UNSUPPORTED_ARGUMENT"),
            "impulse, --sweep-harmonics omitted (False, not supplied)": (["si", "ci", "--mode", "impulse"], "estimate"),
        }
        for name, (args, expected) in cases.items():
            full = ["transfer", *[str(d / f"{a}.wav") if a in ("si", "ci", "sp", "cp", "sn", "cn") else a for a in args]]
            try:
                r = _cli(full, d)
            except SystemExit as exc:                                     # argparse rejection
                r = {"exit": exc.code, "verdict": None, "error": "argparse", "message": "", "measurements": None}
            st = (r.get("measurements") or {}).get("settings", {}) if r.get("measurements") else {}
            out[name] = {"expected": expected, "exit": r["exit"], "verdict": r["verdict"], "error": r["error"],
                         "message": r["message"][:160], "supplied": st.get("supplied"),
                         "applied_beta": (st.get("applied") or {}).get("beta")}
    return out


# ------------------------------------------------------------------ LIM-64: boundary rounding

def boundary_matrix() -> dict:
    n = 4096
    w = _w(n)
    rng = np.random.default_rng(64)
    out = {"perturbation": "phase of each bin moved by e, e uniform in +/- 4 ulp of pi (a model of platform rounding "
                           "of the spectrum's phase)", "cases": []}
    ms = math.pi / 2
    r = ms * n / (2 * math.pi)
    for d in (0.0, 100.0, 512.5, 1000.0, 1023.0, 1023.999, 1023.999999, 1024.0, -1024.0, 1024.000001, 1025.0):
        H = np.exp(-1j * w * d)
        base = np.isfinite(T.group_delay_phase_difference(H, np.ones(H.size, bool), n, ms))
        flips = 0
        for _ in range(20):
            e = (rng.random(H.size) - 0.5) * 8 * np.finfo(float).eps * math.pi
            t = T.group_delay_phase_difference(H * np.exp(1j * e), np.ones(H.size, bool), n, ms)
            flips = max(flips, int(np.sum(np.isfinite(t) != base)))
        step = 2 * math.pi * abs(d) / n
        out["cases"].append({"D": d, "margin_to_boundary_rad": ms - step, "margin_samples": r - abs(d),
                             "accepted_unperturbed": int(base.sum()), "max_acceptance_flips_over_20_perturbations": flips})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    src = Path(dsp_lab.__file__).resolve().parents[1]
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=src, capture_output=True, text=True).stdout.strip()
    res = {"source_tree": str(src), "source_commit": commit,
           "configuration": {"version": config.active().version, "sha256": config.active().sha256},
           "method_revisions": {"transfer.h-estimate": T.METHOD_REVISION,
                                "impulse.response": getattr(impulse, "METHOD_REVISION", None)}}
    for key, fn in (("LAB-M2-011", gd_matrix), ("LAB-M2-012", stationarity_matrix), ("LAB-M2-013", peak_matrix),
                    ("LAB-M2-014", argument_matrix), ("LIM-64", boundary_matrix)):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            res[key] = fn()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(_j(res), indent=1) + "\n", encoding="utf-8")
    print(f"wrote {a.out} ({commit[:7]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
