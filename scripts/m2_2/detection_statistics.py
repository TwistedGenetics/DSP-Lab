"""M2.2 statistical acceptance: false positives, false negatives, detection probability, estimation errors,
resolution, noise and bandwidth dependence of the secondary-path detector (M2.2 authorisation, section 6).

Two phases with independent seed roots (numpy SeedSequence):

* ``calibration`` (root CALIBRATION_ROOT): used to establish and justify the detection thresholds of
  configuration 5.0.0 before any held-out result exists.
* ``heldout`` (root HELDOUT_ROOT): the final independent validation set. It runs only when configuration 5.0.0
  has exactly the frozen hash recorded in results/m2.2/statistics/FROZEN_THRESHOLDS.json (written by
  ``freeze`` after calibration) AND the analyzer and this script are byte-identical (LF-normalised SHA-256) to
  the frozen ones, so neither a threshold nor the detector nor the trial generation can be tuned against it.

Families (each trial draws its own device, noise and level from its seed; echo-free and echo-containing
families are generated independently):

* FP  echo-free: identity, pure delay, linear-phase FIR, high-Q biquad, all-pass, minimum-phase FIR, 2x
      oversampling round trip; white Gaussian, coloured (AR(1)), hum + white, 16-bit quantisation; direct impulse
      capture and masked-band sweep (beta 1e-3).
* FN  one echo of known delay, level and polarity at a/sigma in LEVELS; direct (closed-form detection
      probability Q(z - a/s) + Q(z + a/s) for a full-band kernel) and sweep.
* RES two arrivals (1 and 0.5) separated by 1..12 samples; full-band and band-limited kernels.
* BW  echo at a/sigma = 10 measured with sweeps of upper frequency 2.5, 5, 10, 20 kHz: delay and level error.
* MUT mutations of the detector (shape test disabled, kernel-model term disabled, regularisation weight left out of
      the kernel) on echo-free sweep responses: the set must expose each one (false-positive rate above P_FA).

Acceptance criteria (ACCEPTANCE, below) are fixed in this script before the freeze, evaluated by ``evaluate`` in both
phases and binding for the held-out phase only; the verdicts are evidence for the owner, not an approval.

Usage:
  python scripts/m2_2/detection_statistics.py calibration --out results/m2.2/statistics/calibration.json
  python scripts/m2_2/detection_statistics.py freeze      --out results/m2.2/statistics/FROZEN_THRESHOLDS.json
  python scripts/m2_2/detection_statistics.py heldout     --out results/m2.2/statistics/heldout.json
  (--scale 0.2 runs a fifth of the trials, for CI)
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import subprocess
import sys
import time
from pathlib import Path
from statistics import NormalDist
from typing import Any, Callable

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, secondary as S, transfer  # noqa: E402
from dsp_lab.reference import transfer as R  # noqa: E402
from dsp_lab.signals import generators as gen  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

FS = 48000.0
CFG = "5.0.0"
CALIBRATION_ROOT = 20261201_01
HELDOUT_ROOT = 20261201_99
FROZEN = ROOT / "results" / "m2.2" / "statistics" / "FROZEN_THRESHOLDS.json"
L = 1 << 12                                  # direct capture length
SW_N, SW_PAD = 1 << 13, 2048                 # sweep length and capture padding
LEVELS = (3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 10.0, 15.0, 20.0)   # echo amplitude / noise sigma (direct)


def clopper_pearson(k: int, n: int, conf: float = 0.95) -> list[float]:
    a = 1.0 - conf
    lo = 0.0 if k == 0 else float(stats.beta.ppf(a / 2.0, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(1.0 - a / 2.0, k + 1, n - k))
    return [lo, hi]


def rate(k: int, n: int) -> dict[str, Any]:
    return {"count": k, "trials": n, "rate": (k / n) if n else None, "ci95": clopper_pearson(k, n) if n else None}


# ============================================================================ devices and noise

def _rng(seed: np.random.SeedSequence) -> np.random.Generator:
    return np.random.default_rng(seed)


def _round_trip(h2: np.ndarray) -> Callable[[np.ndarray], np.ndarray]:
    def dev(x: np.ndarray) -> np.ndarray:                      # 2x zero-stuffing, lowpass at the doubled rate, decimate
        u = np.zeros(2 * x.size)
        u[::2] = x
        return 2.0 * P.fir_filter(h2, u)[::2]
    return dev


def echo_free_device(rng: np.random.Generator) -> tuple[str, Callable[[np.ndarray], np.ndarray]]:
    kind = rng.choice(["identity", "delay", "linear_phase_fir", "high_q", "allpass", "min_phase", "oversampling"])
    if kind == "min_phase":
        nz = int(rng.integers(2, 5))
        zs: list[complex] = []
        for _ in range(nz):
            z = float(rng.uniform(0.3, 0.9)) * np.exp(1j * float(rng.uniform(0.05, 0.95)) * np.pi)
            zs += [z, np.conj(z)]
        taps = P.expand_roots(zs).real
        return f"minimum-phase FIR {taps.size} taps", lambda s: P.fir_filter(taps, s)
    if kind == "oversampling":
        taps2 = int(rng.integers(32, 96)) * 2 + 1
        h2 = P.hann_windowed_sinc(taps2, 0.25)
        return f"oversampling 2x round trip {taps2} taps", _round_trip(h2)
    if kind == "identity":
        return "identity", lambda s: s
    if kind == "delay":
        d = int(rng.integers(1, 200))
        return f"delay {d}", lambda s: P.delay(s, d)
    if kind == "linear_phase_fir":
        taps = int(rng.integers(8, 40)) * 2 + 1
        fc = float(rng.uniform(0.1, 0.45))
        h = P.hann_windowed_sinc(taps, fc)
        return f"linear-phase FIR {taps} taps fc {fc:.3f}", lambda s: P.fir_filter(h, s)
    if kind == "high_q":
        f0, q = float(rng.uniform(300.0, 5000.0)), float(rng.uniform(2.0, 10.0))
        b, a = R.rbj_biquad("peaking", f0, FS, q, float(rng.uniform(3.0, 12.0)))
        return f"peaking {f0:.0f} Hz Q {q:.1f}", lambda s: P.iir_filter(b, a, s)
    c = float(rng.uniform(0.3, 0.95))
    return f"all-pass a {c:.3f}", lambda s: P.allpass1(s, c)


def noise(rng: np.random.Generator, n: int, sigma: float, kind: str) -> np.ndarray:
    seed = int(rng.integers(0, 2 ** 31))
    if kind == "white":
        return gen.white_noise(n, sigma, seed)
    if kind == "coloured":
        pole = float(rng.uniform(0.5, 0.95))
        w = gen.white_noise(n + 1024, 1.0, seed)
        c = P.iir_filter([1.0], [1.0, -pole], w)[1024:]
        return sigma * c / float(np.sqrt(np.mean(c * c)))
    if kind == "hum":
        t = np.arange(n) / FS
        f = float(rng.choice([50.0, 60.0]))
        ph = rng.uniform(0, 2 * math.pi, 3)
        hum = sum(3.0 * sigma * 0.5 ** k * np.sin(2 * math.pi * f * (k + 1) * t + ph[k]) for k in range(3))
        return hum + gen.white_noise(n, sigma, seed)
    raise ValueError(kind)


def quantise(y: np.ndarray, rng: np.random.Generator, bits: int = 16) -> np.ndarray:
    q = 2.0 ** (1 - bits)
    d = (rng.random(y.size) - rng.random(y.size)) * q
    return np.round((y + d) / q) * q


def sweep_stimulus(f2: float = 10000.0) -> np.ndarray:
    return gen.faded_exponential_sweep(FS, SW_N, 100.0, f2, 0.5, 1024)


# ============================================================================ one measurement

def measure_direct(dev, rng, sigma: float, nkind: str, **kw) -> S.SecondaryPathAnalysis:
    x = gen.impulse(L)
    y = dev(x) + noise(rng, L, sigma, nkind)
    ref = noise(rng, L, sigma, nkind)
    ir = impulse.direct_impulse(x, y, FS, noise=ref, strict=False)
    return S.analyse(ir, noise=ref, **kw)


def measure_sweep(dev, rng, sigma: float, nkind: str, f2: float = 10000.0, beta: float = 1e-3,
                  mutation: str | None = None) -> S.SecondaryPathAnalysis:
    x = sweep_stimulus(f2)
    xp = np.concatenate([x, np.zeros(SW_PAD)])
    if nkind == "quantisation":
        y = quantise(dev(xp), rng)
        ref = quantise(np.zeros(xp.size), rng)
    else:
        y = dev(xp) + noise(rng, xp.size, sigma, nkind)
        ref = noise(rng, xp.size, sigma, nkind)
    est = transfer.estimate_aperiodic(x, y, FS, noise=ref, strict=False)
    ir = impulse.deconvolve(est, beta=beta)
    return S.analyse(ir, est, **_mutation_kwargs(mutation, ir, est))


MUTATIONS = {
    "shape test disabled": "min_arrival_shape_similarity -> 1e-9 (an isolated cluster of any shape is an arrival)",
    "kernel-model term disabled": "kernel_model_margin_db -> -300 dB (the arrival model is trusted exactly)",
    "regularisation weight left out of the kernel": "arrival model K = M instead of K = M W (R13-1)",
}


def _mutation_kwargs(mutation: str | None, ir, est) -> dict[str, Any]:
    if mutation is None:
        return {}
    if mutation == "shape test disabled":
        return {"min_arrival_shape_similarity": 1e-9}
    if mutation == "kernel-model term disabled":
        return {"kernel_model_margin_db": -300.0}
    if mutation == "regularisation weight left out of the kernel":
        kern, _h, _s = S.kernel_for(ir, est)
        return {"_model_kernel": S.Kernel(kern.n, est.magnitude_valid.astype(float), "mutation: K = M", kern.beta,
                                          kern.masked_bins)}
    raise ValueError(mutation)


# ============================================================================ families

def fp_family(ss: np.random.SeedSequence, n_direct: int, n_sweep: int) -> dict[str, Any]:
    rows = []
    kids = ss.spawn(n_direct + n_sweep)
    for i, child in enumerate(kids):
        rng = _rng(child)
        name, dev = echo_free_device(rng)
        mode = "direct" if i < n_direct else "sweep"
        if mode == "direct":
            nkind = str(rng.choice(["white", "coloured", "hum"]))
            sigma = float(10 ** rng.uniform(-4.5, -2.5))
            try:
                an = measure_direct(dev, rng, sigma, nkind)
            except Exception as exc:                                # recorded, never dropped
                rows.append({"mode": mode, "device": name, "noise": nkind, "error": str(exc)})
                continue
        else:
            nkind = str(rng.choice(["white", "coloured", "quantisation"]))
            sigma = float(10 ** rng.uniform(-5.0, -3.5))
            try:
                an = measure_sweep(dev, rng, sigma, nkind)
            except Exception as exc:
                rows.append({"mode": mode, "device": name, "noise": nkind, "error": str(exc)})
                continue
        det = an.detections()
        rows.append({"mode": mode, "device": name, "noise": nkind, "sigma": sigma, "status": an.status,
                     "false_detections": len(det), "ambiguous": len(an.by_class(S.AMBIGUOUS)),
                     "levels_db": [a["estimate"]["level_db_re_main"] for a in det],
                     "noise_method": an.noise.get("method")})
    return {"rows": rows, "summary": _fp_summary(rows)}


def _fp_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in rows if "error" not in r and r.get("status") == "assessed"]
    out: dict[str, Any] = {"responses": len(rows), "assessed": len(ok),
                           "errors": len([r for r in rows if "error" in r]),
                           "fpr_per_response": rate(sum(r["false_detections"] > 0 for r in ok), len(ok)),
                           "ambiguous_per_response": rate(sum(r["ambiguous"] > 0 for r in ok), len(ok))}
    for key in ("mode", "noise"):
        out[f"by_{key}"] = {}
        for v in sorted({r[key] for r in ok}):
            sub = [r for r in ok if r[key] == v]
            out[f"by_{key}"][v] = rate(sum(r["false_detections"] > 0 for r in sub), len(sub))
    devs: dict[str, list] = {}
    for r in ok:
        devs.setdefault(r["device"].split(" ")[0], []).append(r)
    out["by_device"] = {k: rate(sum(r["false_detections"] > 0 for r in v), len(v)) for k, v in sorted(devs.items())}
    return out


def fn_family(ss: np.random.SeedSequence, n_per_level: int, n_sweep_per_level: int) -> dict[str, Any]:
    pfa = float(config.active().validity("secondary_paths", "false_alarm_probability"))
    z = NormalDist().inv_cdf(1.0 - pfa / (2.0 * L))
    q = lambda v: 1.0 - NormalDist().cdf(v)                                     # noqa: E731
    out: dict[str, Any] = {"direct": {}, "sweep": {}}
    kids = iter(ss.spawn(len(LEVELS) * (n_per_level + n_sweep_per_level)))
    for lvl in LEVELS:
        for mode, count in (("direct", n_per_level), ("sweep", n_sweep_per_level)):
            hits, derr, lerr, classes, actual = 0, [], [], {}, []
            for _ in range(count):
                rng = _rng(next(kids))
                d = int(rng.integers(5, 1500))
                pol = float(rng.choice([-1.0, 1.0]))
                if mode == "direct":
                    sigma = 1e-3
                    a = pol * lvl * sigma
                    an = measure_direct(lambda s: P.echoes(s, [(d, a)]), rng, sigma, "white")
                else:
                    peak, sv = sweep_profile()
                    sigma = SWEEP_SIGMA
                    a = pol * lvl * sigma * float(sv[d]) / peak     # a x kernel peak = lvl x IR noise rms at d
                    an = measure_sweep(lambda s: P.echoes(s, [(d, a)]), rng, sigma, "white")
                hit = [x for x in an.arrivals if abs(x["estimate"]["delay_samples"] - d) <= 1.0]
                cls = hit[0]["interpretation"]["class"] if hit else "missed"
                classes[cls] = classes.get(cls, 0) + 1
                if an.noise_sigma is not None and an.main is not None:
                    sg = float(an.noise_sigma[int(round(an.main["time_samples"] + d)) % an.noise_sigma.size])
                    peak_ = 1.0 if mode == "direct" else sweep_profile()[0]
                    if sg > 0:
                        actual.append(abs(a) * peak_ / sg)       # vs the analysis's (upper-bound) noise rms
                if hit and cls == S.SECONDARY:
                    hits += 1
                    derr.append(hit[0]["estimate"]["delay_samples"] - d)
                    lerr.append(hit[0]["estimate"]["level_db_re_main"] - 20.0 * math.log10(abs(a)))
            rec = {"a_over_sigma": lvl, "detected": rate(hits, count), "classes": classes,
                   "a_over_sigma_actual_median": float(np.median(actual)) if actual else None,
                   "delay_error_rms_samples": float(np.sqrt(np.mean(np.square(derr)))) if derr else None,
                   "delay_error_max_samples": float(np.max(np.abs(derr))) if derr else None,
                   "level_error_rms_db": float(np.sqrt(np.mean(np.square(lerr)))) if lerr else None,
                   "level_error_max_db": float(np.max(np.abs(lerr))) if lerr else None}
            if mode == "direct":
                pd = q(z - lvl) + q(z + lvl)
                rec["pd_theory_single_sample"] = pd
                lo, hi = (float(stats.binom.ppf(0.0005, count, pd)), float(stats.binom.ppf(0.9995, count, pd)))
                rec["theory_99.9pct_count_interval"] = [lo, hi]
                rec["consistent_with_theory"] = bool(lo <= hits <= hi)
            out[mode][f"{lvl:g}"] = rec
    out["z_direct"] = z
    return out


_PROFILE: dict[float, tuple[float, np.ndarray]] = {}


def sweep_profile(f2: float = 10000.0) -> tuple[float, np.ndarray]:
    """(kernel peak, sqrt(v1(t))) of the noiseless sweep reconstruction (beta 1e-3): an arrival of amplitude a appears
    with peak a x kernel peak, and white capture noise of rms s gives an IR noise rms s sqrt(v1(t)) at time t. Used to
    set the echo amplitude for a requested a/sigma in the reconstruction (the analysis records the actual value)."""
    if f2 not in _PROFILE:
        x = sweep_stimulus(f2)
        est = transfer.estimate_aperiodic(x, np.concatenate([x, np.zeros(SW_PAD)]), FS)
        ir = impulse.deconvolve(est, beta=1e-3)
        kern, _h, search = S.kernel_for(ir, est)
        _PROFILE[f2] = (kern.peak, np.sqrt(S.noise_profile(ir, est, kern, search)))
    return _PROFILE[f2]


SWEEP_SIGMA = 3e-4            # capture noise of the sweep families (most bins stay valid)


def resolution_family(ss: np.random.SeedSequence, n_per_sep: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    kids = iter(ss.spawn(2 * 12 * n_per_sep))
    for mode in ("full band (direct)", "band-limited (sweep 100 Hz - 10 kHz)"):
        out[mode] = {}
        for sep in range(1, 13):
            ok, wrong, classes = 0, 0, {}
            for _ in range(n_per_sep):
                rng = _rng(next(kids))
                frac = float(rng.uniform(-0.3, 0.3)) if mode.startswith("band") else 0.0
                taps = [(sep, 0.5)]
                if mode.startswith("full"):
                    an = measure_direct(lambda s: P.echoes(s, taps), rng, 1e-4, "white")
                else:
                    an = measure_sweep(lambda s: P.echoes(s, taps), rng, 1e-6, "white")
                hit = [x for x in an.arrivals if abs(x["estimate"]["delay_samples"] - sep) <= 0.5]
                cls = hit[0]["interpretation"]["class"] if hit else "missed"
                classes[cls] = classes.get(cls, 0) + 1
                if hit and abs(hit[0]["estimate"]["amplitude_rel"] - 0.5) <= 0.01:
                    ok += 1
                elif hit and cls == S.SECONDARY:
                    wrong += 1                     # claimed as a secondary arrival but its amplitude is > 1 % off
            out[mode][str(sep)] = {"resolved_within_1pct": rate(ok, n_per_sep), "classes": classes,
                                   "secondary_with_amplitude_error_above_1pct": wrong}
    return out


def bandwidth_family(ss: np.random.SeedSequence, n_per_bw: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    kids = iter(ss.spawn(4 * n_per_bw))
    for f2 in (2500.0, 5000.0, 10000.0, 20000.0):
        derr, lerr, hw, classes = [], [], None, {}
        peak, sv = sweep_profile(f2)
        for _ in range(n_per_bw):
            rng = _rng(next(kids))
            d = int(rng.integers(20, 1000))
            amp = 10.0 * SWEEP_SIGMA * float(sv[d]) / peak                 # a/sigma = 10 in the reconstruction
            an = measure_sweep(lambda s: P.echoes(s, [(d, amp)]), rng, SWEEP_SIGMA, "white", f2=f2)
            hw = an.kernel["main_lobe_halfwidth_samples"]
            near_ = [x for x in an.arrivals if abs(x["estimate"]["delay_samples"] - d) <= 1.0]
            cls = near_[0]["interpretation"]["class"] if near_ else "missed"
            classes[cls] = classes.get(cls, 0) + 1
            hit = [x for x in an.detections() if abs(x["estimate"]["delay_samples"] - d) <= 1.0]
            if hit:
                derr.append(hit[0]["estimate"]["delay_samples"] - d)
                lerr.append(hit[0]["estimate"]["level_db_re_main"] - 20.0 * math.log10(amp))
        out[f"{f2:g} Hz"] = {"kernel_main_lobe_halfwidth": hw, "detected": rate(len(derr), n_per_bw), "classes": classes,
                             "delay_error_rms_samples": float(np.sqrt(np.mean(np.square(derr)))) if derr else None,
                             "level_error_rms_db": float(np.sqrt(np.mean(np.square(lerr)))) if lerr else None}
    return out


def mutation_family(ss: np.random.SeedSequence, n_each: int) -> dict[str, Any]:
    """Echo-free sweep responses analysed by mutated detectors (each mutation its own draws)."""
    out: dict[str, Any] = {}
    for name, child in zip(MUTATIONS, ss.spawn(len(MUTATIONS))):
        k_fp, k_ok = 0, 0
        for g in child.spawn(n_each):
            rng = _rng(g)
            _dname, dev = echo_free_device(rng)
            nkind = str(rng.choice(["white", "coloured", "quantisation"]))
            sigma = float(10 ** rng.uniform(-5.0, -3.5))
            an = measure_sweep(dev, rng, sigma, nkind, mutation=name)
            if an.status == "assessed":
                k_ok += 1
                k_fp += bool(an.detections())
        out[name] = {"mutation": MUTATIONS[name], "fpr_per_response": rate(k_fp, k_ok)}
    return out


# ============================================================================ pre-registered acceptance criteria

ACCEPTANCE = {
    "FP-1": "false secondary arrivals in echo-free responses (all): count <= binomial (1 - alpha) quantile at P_FA",
    "FP-2": "the same test for each capture mode (direct, sweep)",
    "FP-3": "the same test for each noise kind (white, coloured, hum, quantisation)",
    "FP-4": "no analysis error in the echo-free family",
    "PD-1": "direct (full band): detected count at every a/sigma within the two-sided 99.9 % binomial interval of the "
            "closed-form single-sample detection probability",
    "PD-2": "sweep (100 Hz - 10 kHz): pooled detection as secondary_arrival at a/sigma >= 8 has a Clopper-Pearson 95 % "
            "lower bound >= 0.95",
    "EST-1": "level error rms at every a/sigma >= 8 <= 1.5 x (20/ln 10) / (a/sigma) dB (1.5 x the first-order noise "
             "limit), direct and sweep",
    "EST-2": "delay error rms at every a/sigma >= 8 <= 0.5 samples, direct and sweep",
    "RES-1": "resolution family: no secondary_arrival whose amplitude is more than 1 % wrong (unresolved arrivals must "
             "be ambiguous, never a confident wrong estimate)",
    "MUT-1": "every mutation gives a false-positive rate whose Clopper-Pearson 95 % lower bound exceeds P_FA",
}


def evaluate(res: dict[str, Any]) -> dict[str, Any]:
    alpha = config.active().analyzer_tolerance("detection_test_alpha")
    pfa = res["false_alarm_probability"]
    out: dict[str, Any] = {"alpha": alpha, "criteria": {}}

    def put(cid: str, ok: bool, detail: Any) -> None:
        out["criteria"][cid] = {"rule": ACCEPTANCE[cid], "verdict": "PASS" if ok else "FAIL", "detail": detail}

    def fp_ok(r: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        lim = int(stats.binom.ppf(1.0 - alpha, r["trials"], pfa))
        return r["count"] <= lim, {"count": r["count"], "trials": r["trials"], "limit": lim}

    s = res["fp"]["summary"]
    ok, d = fp_ok(s["fpr_per_response"])
    put("FP-1", ok, d)
    det = {m: fp_ok(r) for m, r in s["by_mode"].items()}
    put("FP-2", all(v[0] for v in det.values()), {m: v[1] for m, v in det.items()})
    det = {m: fp_ok(r) for m, r in s["by_noise"].items()}
    put("FP-3", all(v[0] for v in det.values()), {m: v[1] for m, v in det.items()})
    put("FP-4", s["errors"] == 0, {"errors": s["errors"]})
    d1 = {k: v["consistent_with_theory"] for k, v in res["fn"]["direct"].items()}
    put("PD-1", all(d1.values()), d1)
    hi = [v for k, v in res["fn"]["sweep"].items() if float(k) >= 8.0]
    kk, nn = sum(v["detected"]["count"] for v in hi), sum(v["detected"]["trials"] for v in hi)
    lo = clopper_pearson(kk, nn)[0] if nn else 0.0
    put("PD-2", nn > 0 and lo >= 0.95, {"count": kk, "trials": nn, "cp95_lower": lo})
    e1, e2 = {}, {}
    for mode in ("direct", "sweep"):
        for k, v in res["fn"][mode].items():
            if float(k) >= 8.0:
                lim = 1.5 * (20.0 / math.log(10.0)) / float(k)
                e1[f"{mode} {k}"] = {"rms_db": v["level_error_rms_db"], "limit_db": lim}
                e2[f"{mode} {k}"] = v["delay_error_rms_samples"]
    put("EST-1", all(x["rms_db"] is not None and x["rms_db"] <= x["limit_db"] for x in e1.values()), e1)
    put("EST-2", all(x is not None and x <= 0.5 for x in e2.values()), e2)
    wrong = {f"{m} {sep}": v["secondary_with_amplitude_error_above_1pct"]
             for m, seps in res["resolution"].items() for sep, v in seps.items()}
    put("RES-1", sum(wrong.values()) == 0, {k: v for k, v in wrong.items() if v})
    mut = {k: {"count": v["fpr_per_response"]["count"], "trials": v["fpr_per_response"]["trials"],
               "cp95_lower": (v["fpr_per_response"]["ci95"] or [0.0])[0]} for k, v in res["mutations"].items()}
    put("MUT-1", all(x["cp95_lower"] > pfa for x in mut.values()), mut)
    out["all_pass"] = all(c["verdict"] == "PASS" for c in out["criteria"].values())
    out["binding"] = res["phase"] == "heldout"
    return out


# ============================================================================ phases

def _provenance() -> dict[str, Any]:
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "src", "scripts"], cwd=ROOT,
                                    capture_output=True, text=True).stdout.strip())
    except OSError:
        commit, dirty = None, None
    cfg = config.active()
    return {"commit": commit, "working_tree_modified": dirty, "configuration": {"version": cfg.version,
            "sha256": cfg.sha256}, "python": sys.version.split()[0], "numpy": np.__version__,
            "platform": f"{sys.platform}-{platform.machine().lower()}", "method": {"id": S.METHOD_ID,
            "revision": S.METHOD_REVISION}}


FROZEN_SOURCES = ("src/dsp_lab/analysis/secondary.py", "scripts/m2_2/detection_statistics.py")


def source_hashes() -> dict[str, str]:
    import hashlib
    return {f: hashlib.sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in FROZEN_SOURCES}


def run_phase(phase: str, scale: float) -> dict[str, Any]:
    root = CALIBRATION_ROOT if phase == "calibration" else HELDOUT_ROOT
    ss = np.random.SeedSequence(root)
    fam = ss.spawn(5)
    k = lambda n: max(2, int(round(n * scale)))                                  # noqa: E731
    t0 = time.time()
    res = {"phase": phase, "seed_root": root, "scale": scale, "provenance": _provenance(),
           "false_alarm_probability": float(config.active().validity("secondary_paths", "false_alarm_probability")),
           "fp": fp_family(fam[0], k(1500), k(300)),
           "fn": fn_family(fam[1], k(200), k(40)),
           "resolution": resolution_family(fam[2], k(20)),
           "bandwidth": bandwidth_family(fam[3], k(40)),
           "mutations": mutation_family(fam[4], k(150))}
    res["seconds"] = round(time.time() - t0, 1)
    res["acceptance"] = evaluate(res)
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phase", choices=["calibration", "freeze", "heldout"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args(argv)
    cfg = config.load(CFG)
    config.set_active(cfg)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.phase == "freeze":
        rec = {"configuration": {"version": cfg.version, "sha256": cfg.sha256},
               "thresholds": cfg.get("measurement_validity", "secondary_paths"),
               "method_defaults": cfg.get("method_defaults", "secondary_paths"),
               "heldout_seed_root": HELDOUT_ROOT, "source_sha256_lf": source_hashes(),
               "provenance": _provenance(),
               "rule": "the held-out phase runs only with this configuration hash and these source hashes"}
        out.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(rec, indent=2))
        return 0
    if a.phase == "heldout":
        frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
        if frozen["configuration"]["sha256"] != cfg.sha256:
            print(f"refused: configuration {cfg.sha256} is not the frozen {frozen['configuration']['sha256']}",
                  file=sys.stderr)
            return 2
        changed = [f for f, h in source_hashes().items() if frozen.get("source_sha256_lf", {}).get(f) != h]
        if changed:
            print(f"refused: changed since the freeze: {', '.join(changed)}", file=sys.stderr)
            return 2
    res = run_phase(a.phase, a.scale)
    out.write_text(json.dumps(res, indent=1, allow_nan=False, default=float) + "\n", encoding="utf-8")
    fp = res["fp"]["summary"]["fpr_per_response"]
    print(json.dumps({"phase": a.phase, "fpr": fp, "seconds": res["seconds"],
                      "fn_direct": {k: v["detected"]["rate"] for k, v in res["fn"]["direct"].items()},
                      "acceptance": {k: v["verdict"] for k, v in res["acceptance"]["criteria"].items()}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
