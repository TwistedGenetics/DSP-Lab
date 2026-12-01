#!/usr/bin/env python3
"""M2.2 detection statistics, cycle 2 (review document 11, sections 6, 7 and 10): candidate configuration 6.0.0.

Stages: A development (not this script) -> B calibration (new seed root) -> C freeze -> D fresh held-out.
  python scripts/m2_2/detection_statistics_v2.py calibration --out results/m2.2/cycle2/calibration.json
  python scripts/m2_2/detection_statistics_v2.py freeze      --out results/m2.2/cycle2/FROZEN.json
  python scripts/m2_2/detection_statistics_v2.py heldout     --out results/m2.2/cycle2/heldout.json
  python scripts/m2_2/detection_statistics_v2.py routine     --out <dir>/statistics-routine.json   (CI, small)

Separation (section 6):
  detection     per response and per arrival: TP (a reference arrival associated with a reported secondary
                arrival), FP (a reported secondary arrival associated with no reference), FN (a reference arrival
                with no associated secondary arrival), ambiguous (a reference arrival whose nearest report is
                ambiguous), untrusted (a reported arrival with trusted = false), errors (analysis exceptions);
  association   one-to-one (scipy.optimize.linear_sum_assignment on |delay error|): one measured arrival satisfies at
                most one reference. A pair is admissible when |error| <= the kernel's resolution half-width
                (-20 dB, at least 1 sample): farther away it would be another lobe, not the same arrival. This gate
                is the physical resolution of the reconstruction, not a tolerance chosen from results;
  localisation  for every associated pair: signed and absolute error in samples, seconds and relative to the
                resolution half-width; the error standardised by its Cramer-Rao standard deviation
                sigma_d (crb_delay: exact for white capture noise through the deconvolution, at the true
                amplitude); RMS, median, max and percentiles.
The cycle-1 seed roots (2026120101, 2026120199) are not used: 2026120199 is spent. The calibration root of cycle 2 is
CALIBRATION_ROOT. The held-out root is derived from the commit that records the freeze (FROZEN.json), so it cannot
be chosen after seeing results: int(sha256("DSP-LAB M2.2 cycle 2 held-out " + commit)[:16], 16) mod 2**63.
Cycle-1 helper functions are reused unchanged from detection_statistics.py (frozen).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, secondary as S  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

CFG = "6.0.0"
CALIBRATION_ROOT = 20261202_01            # cycle 2 calibration; recorded here before any cycle-2 run
SPENT_ROOTS = (20261201_01, 20261201_99)
OUTDIR = ROOT / "results" / "m2.2" / "cycle2"
FROZEN = OUTDIR / "FROZEN.json"
FROZEN_SOURCES = ("src/dsp_lab/analysis/secondary.py", "src/dsp_lab/analysis/impulse.py",
                  "src/dsp_lab/analysis/transfer.py", "scripts/m2_2/detection_statistics.py",
                  "scripts/m2_2/detection_statistics_v2.py")
SIZES = {"fp_direct": 800, "fp_sweep": 800, "bandwidth": 60, "multi": 80, "fn_direct": 200, "fn_sweep": 40,
         "resolution": 20, "mutation": 150}
ROUTINE_SCALE = 0.05
BANDWIDTHS = (1250.0, 2500.0, 5000.0, 10000.0, 20000.0)
CRITERION_BANDWIDTHS = (2500.0, 5000.0, 10000.0, 20000.0)       # 1.25 kHz: characterisation only


def _load_ds():
    spec = importlib.util.spec_from_file_location("detection_statistics",
                                                  ROOT / "scripts" / "m2_2" / "detection_statistics.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DS = _load_ds()
FS = DS.FS


def digest(*arrays: np.ndarray) -> str:
    h = hashlib.sha256()
    for a in arrays:
        a = np.ascontiguousarray(np.asarray(a, dtype=np.float64))
        h.update(a.tobytes())
    return h.hexdigest()


# ============================================================================ association and localisation

def crb_delay(est, sigma: float, amp: float) -> float:
    """Cramer-Rao standard deviation of a delay estimate (samples) for an arrival of amplitude amp, white capture
    noise of rms sigma and the deconvolution of est: H_k = a K_k e^{-j w d} + G_k N_k with E|N_k|^2 = n sigma^2 and
    K = G X M, so I_d = sum_k 2 a^2 w_k^2 K_k^2 / (|G_k|^2 n sigma^2) = (2 a^2 / (n sigma^2)) sum_k w_k^2 |X_k|^2 M_k
    (bins 1 ... n/2 - 1; independent of the regularisation)."""
    n = int(est.n_fft)
    X = np.asarray(est.stimulus_spectrum)
    M = np.asarray(est.magnitude_valid, dtype=float)
    k = np.arange(1, n // 2)
    w = 2.0 * np.pi * k / n
    info = 2.0 * amp * amp / (n * sigma * sigma) * float(np.sum(w * w * np.abs(X[k]) ** 2 * M[k]))
    return 1.0 / math.sqrt(info) if info > 0.0 else math.inf


def associate(an: S.SecondaryPathAnalysis, truth: list[float], crb: list[float] | None = None) -> dict[str, Any]:
    """One-to-one association of reported arrivals (secondary or ambiguous) with the reference delays."""
    hl = max(1, int(an.kernel.get("resolution_lobe_halfwidth_samples") or 0)) if an.kernel else 1
    reports = [a for a in an.arrivals if a["interpretation"]["class"] in (S.SECONDARY, S.AMBIGUOUS)]
    pairs: list[tuple[int, int]] = []
    if reports and truth:
        cost = np.array([[abs(r["estimate"]["delay_samples"] - t) for t in truth] for r in reports])
        big = 1e9
        c2 = np.where(cost <= hl, cost, big)
        ri, ti = linear_sum_assignment(c2)
        pairs = [(int(i), int(j)) for i, j in zip(ri, ti) if c2[i, j] < big]
    used_r = {i for i, _ in pairs}
    used_t = {j for _, j in pairs}
    tp, amb, loc = [], [], []
    d1n = None
    for i, j in pairs:
        r = reports[i]
        cls = r["interpretation"]["class"]
        err = float(r["estimate"]["delay_samples"] - truth[j])
        if cls == S.SECONDARY:
            tp.append(j)
            sd = crb[j] if crb else _crb_delay(an, r, d1n)
            loc.append({"error_samples": err, "error_s": err / FS, "error_rel_resolution": err / hl,
                        "crb_sd_samples": sd, "standardised": (err / sd) if sd else None,
                        "trusted": bool(r["trust"]["trusted"])})
        else:
            amb.append(j)
    fps = [reports[i] for i in range(len(reports)) if i not in used_r and
           reports[i]["interpretation"]["class"] == S.SECONDARY]
    return {"gate_samples": hl, "truth": truth, "tp": len(tp), "ambiguous": len(amb),
            "fn": len(truth) - len(used_t), "fp": len(fps), "fp_trusted": sum(bool(f["trust"]["trusted"]) for f in fps),
            "fp_delays": [round(float(f["estimate"]["delay_samples"]), 3) for f in fps],
            "untrusted_reports": sum(not r["trust"]["trusted"] for r in reports if
                                     r["interpretation"]["class"] == S.SECONDARY),
            "localisation": loc}


def _crb_delay(an: S.SecondaryPathAnalysis, r: dict, _cache) -> float | None:
    k = int(r["observation"]["peak_time_samples"])
    sig = float(an.noise_sigma[k]) if an.noise_sigma is not None else 0.0
    a = abs(float(r["estimate"]["amplitude_rel"]) * float(an.main["amplitude"]))
    n = int(an.kernel["n_fft"])
    if sig <= 0.0 or a <= 0.0:
        return None
    d1 = an.thresholds.get("kernel_derivative_norm")          # ||d kappa_d / dd||, recorded by revision 2
    return sig / (a * d1) if d1 else None


# ============================================================================ trial generators

NOISE_KINDS = ("white", "coloured", "quantisation", "hum", "misestimated")


def _capture_sweep(dev, rng, sigma: float, nkind: str, f2: float):
    """Sweep capture; 'misestimated': the noise reference has the wrong level (x 0.7 or x 1.4)."""
    x = DS.sweep_stimulus(f2)
    xp = np.concatenate([x, np.zeros(DS.SW_PAD)])
    if nkind == "quantisation":
        y = DS.quantise(dev(xp), rng)
        ref = DS.quantise(np.zeros(xp.size), rng)
    elif nkind == "misestimated":
        y = dev(xp) + DS.noise(rng, xp.size, sigma, "white")
        ref = float(rng.choice([0.7, 1.4])) * DS.noise(rng, xp.size, sigma, "white")
    else:
        y = dev(xp) + DS.noise(rng, xp.size, sigma, nkind)
        ref = DS.noise(rng, xp.size, sigma, nkind)
    est = DS.transfer.estimate_aperiodic(x, y, FS, noise=ref, strict=False)
    return impulse.deconvolve(est, beta=1e-3), est, digest(y, ref)


def _main_path_device(rng):
    kind = str(rng.choice(["composite", "high_q_strong", "resampler"]))
    if kind == "composite":
        g = float(rng.uniform(0.3, 0.8))
        return f"composite main (1 + {g:.2f} at 1 sample)", lambda s: P.echoes(s, [(1, g)])
    if kind == "high_q_strong":
        f0, q = float(rng.uniform(500.0, 4000.0)), float(rng.uniform(10.0, 30.0))
        b, a = DS.R.rbj_biquad("peaking", f0, FS, q, float(rng.uniform(6.0, 15.0)))
        return f"high-Q peaking {f0:.0f} Hz Q {q:.0f}", lambda s: P.iir_filter(b, a, s)
    taps2 = int(rng.integers(32, 96)) * 2 + 1
    return f"resampler 2x {taps2} taps", DS._round_trip(P.hann_windowed_sinc(taps2, 0.24))


def fp_trial(args) -> dict[str, Any]:
    seed, mode = args
    rng = np.random.default_rng(seed)
    with config.use(config.load(CFG)):
        try:
            if rng.random() < 0.2:
                dname, dev = _main_path_device(rng)
            else:
                dname, dev = DS.echo_free_device(rng)
            sigma = float(10 ** rng.uniform(-5.0, -3.5))
            if mode == "direct":
                nkind = str(rng.choice(["white", "coloured", "hum", "misestimated"]))
                x = DS.gen.impulse(DS.L)
                nk = "white" if nkind == "misestimated" else nkind
                y = dev(x) + DS.noise(rng, DS.L, sigma, nk)
                ref = DS.noise(rng, DS.L, sigma, nk) * (float(rng.choice([0.7, 1.4])) if nkind == "misestimated" else 1.0)
                ir = impulse.direct_impulse(x, y, FS, noise=ref, strict=False)
                an = S.analyse(ir, noise=ref)
                dg, band = digest(y, ref), "full"
            else:
                nkind = str(rng.choice(NOISE_KINDS))
                f2 = float(rng.choice([2500.0, 5000.0, 10000.0, 10000.0, 20000.0]))
                ir, est, dg = _capture_sweep(dev, rng, sigma, nkind, f2)
                an = S.analyse(ir, est)
                band = f"{f2:g}"
            asc = associate(an, [])
            return {"seed": int(seed), "mode": mode, "band": band, "device": dname, "noise": nkind, "sigma": sigma,
                    "input_sha256": dg, "status": an.status, "fp": asc["fp"], "fp_trusted": asc["fp_trusted"],
                    "fp_delays": asc["fp_delays"], "untrusted_reports": asc["untrusted_reports"], "error": None}
        except Exception as exc:                                   # an analysis error is counted, never hidden
            return {"seed": int(seed), "mode": mode, "error": f"{type(exc).__name__}: {exc}"}


def echo_trial(args) -> dict[str, Any]:
    seed, family, f2 = args
    rng = np.random.default_rng(seed)
    with config.use(config.load(CFG)):
        peak, sv = DS.sweep_profile(f2)
        kern_hl = None
        try:
            if family == "bandwidth":
                snr = 10.0
                sign = float(rng.choice([1.0, -1.0]))
                d = int(rng.integers(30, 1000))
                amp = sign * snr * DS.SWEEP_SIGMA * float(sv[d]) / peak
                taps = [(d, amp)]
            else:                                                  # multi: 2-3 echoes, a/sigma 10-20, spread out
                m = int(rng.integers(2, 4))
                ds_ = sorted(int(v) for v in rng.choice(np.arange(60, 1000, 40), size=m, replace=False))
                taps = [(d, float(rng.choice([1.0, -1.0])) * float(rng.uniform(10.0, 20.0)) * DS.SWEEP_SIGMA
                         * float(sv[d]) / peak) for d in ds_]
            ir, est, dg = _capture_sweep(lambda s: P.echoes(s, taps), rng, DS.SWEEP_SIGMA, "white", f2)
            an = S.analyse(ir, est)
            kern_hl = an.kernel.get("resolution_lobe_halfwidth_samples")
            asc = associate(an, [float(d) for d, _a in taps], [crb_delay(est, DS.SWEEP_SIGMA, abs(a_)) for _d, a_ in taps])
            return {"seed": int(seed), "family": family, "f2": f2, "truth": [list(t) for t in taps],
                    "input_sha256": dg, "resolution_halfwidth": kern_hl, **asc, "error": None}
        except Exception as exc:
            return {"seed": int(seed), "family": family, "f2": f2, "error": f"{type(exc).__name__}: {exc}"}


# ============================================================================ summaries

def rate(k: int, n: int) -> dict[str, Any]:
    return DS.rate(k, n)


def fp_summary(rows: list[dict]) -> dict[str, Any]:
    ok = [r for r in rows if r.get("error") is None and r.get("status") == "assessed"]
    out = {"responses": len(rows), "assessed": len(ok), "errors": sum(r.get("error") is not None for r in rows),
           "fpr_trusted": rate(sum(r["fp_trusted"] > 0 for r in ok), len(ok)),
           "fpr_any": rate(sum(r["fp"] > 0 for r in ok), len(ok)),
           "untrusted_reports_responses": sum(r["untrusted_reports"] > 0 for r in ok)}
    for key in ("mode", "band", "noise"):
        out[f"by_{key}"] = {}
        for v in sorted({str(r[key]) for r in ok}):
            sub = [r for r in ok if str(r[key]) == v]
            out[f"by_{key}"][v] = rate(sum(r["fp_trusted"] > 0 for r in sub), len(sub))
    out["input_digest"] = hashlib.sha256("".join(r.get("input_sha256", "") for r in rows).encode()).hexdigest()
    return out


def echo_summary(rows: list[dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for f2 in sorted({r["f2"] for r in rows}):
        sub = [r for r in rows if r["f2"] == f2 and r.get("error") is None]
        n_ref = sum(len(r["truth"]) for r in sub)
        loc = [x for r in sub for x in r["localisation"]]
        err = np.array([x["error_samples"] for x in loc]) if loc else np.zeros(0)
        std = np.array([x["standardised"] for x in loc if x["standardised"] is not None])
        out[f"{f2:g}"] = {
            "trials": len(sub), "errors": sum(r.get("error") is not None for r in rows if r["f2"] == f2),
            "reference_arrivals": n_ref, "tp": rate(sum(r["tp"] for r in sub), n_ref),
            "ambiguous": sum(r["ambiguous"] for r in sub), "fn": sum(r["fn"] for r in sub),
            "fp_reports": sum(r["fp"] for r in sub), "fp_trusted": sum(r["fp_trusted"] for r in sub),
            "resolution_halfwidth": next((r["resolution_halfwidth"] for r in sub), None),
            "localisation": None if not loc else {
                "n": int(err.size), "mean_signed": float(np.mean(err)), "median_signed": float(np.median(err)),
                "rms": float(np.sqrt(np.mean(err ** 2))), "median_abs": float(np.median(np.abs(err))),
                "max_abs": float(np.max(np.abs(err))),
                "p90_abs": float(np.percentile(np.abs(err), 90)), "p95_abs": float(np.percentile(np.abs(err), 95)),
                "rms_s": float(np.sqrt(np.mean(err ** 2))) / FS,
                "rms_rel_resolution": float(np.sqrt(np.mean(err ** 2))) / max(1, out_hl(sub)),
                "standardised": None if std.size == 0 else {
                    "n": int(std.size), "mean": float(np.mean(std)), "rms": float(np.sqrt(np.mean(std ** 2))),
                    "p95_abs": float(np.percentile(np.abs(std), 95))}},
            "input_digest": hashlib.sha256("".join(r.get("input_sha256", "") for r in sub).encode()).hexdigest()}
    return out


def out_hl(sub: list[dict]) -> int:
    return int(next((r["resolution_halfwidth"] for r in sub if r.get("resolution_halfwidth") is not None), 1) or 1)


# ============================================================================ pre-registered criteria (cycle 2)

ACCEPTANCE_V2 = {
    "FP-1": "echo-free responses with a trusted false secondary arrival (all modes): count <= binomial "
            "(1 - alpha) quantile at P_FA",
    "FP-2": "the same test per capture mode (direct, sweep) and per sweep bandwidth (2.5, 5, 10, 20 kHz)",
    "FP-3": "the same test per noise kind (white, coloured, quantisation, hum, misestimated reference)",
    "FP-4": "no analysis error in the echo-free family",
    "PD-1": "direct (full band): detected count at every a/sigma within the two-sided 99.9 % binomial interval of the "
            "closed-form single-sample detection probability (cycle-1 family function, unchanged)",
    "PD-2": "sweep 100 Hz - 10 kHz: pooled detection at a/sigma >= 8 has a Clopper-Pearson 95 % lower bound >= 0.95 "
            "(cycle-1 family function, unchanged)",
    "PD-3": "bandwidth family (one echo, a/sigma = 10, 30 ... 1000 samples, either polarity): per bandwidth 2.5, 5, 10 "
            "and 20 kHz, reference arrivals associated with a secondary arrival (TP) have a Clopper-Pearson 95 % lower "
            "bound >= 0.85; 1.25 kHz is reported, not judged",
    "ASSOC-1": "multi-arrival family (2-3 echoes, a/sigma 10-20, >= 40 samples apart, 2.5-20 kHz pooled): TP rate of "
               "the reference arrivals has a Clopper-Pearson 95 % lower bound >= 0.85, and no trusted false arrival "
               "in more than 2 % of the trials",
    "LOC-1": "associated TPs of the bandwidth and multi families: the 95th percentile of |delay error| / its "
             "Cramer-Rao standard deviation <= 3 (errors consistent with an efficient estimator), per bandwidth",
    "LOC-2": "no localisation bias: |mean standardised error| <= 3 / sqrt(n), per bandwidth",
    "EST-1": "level error rms at every a/sigma >= 8 <= 1.5 x (20/ln 10) / (a/sigma) dB, direct and sweep (cycle-1 "
             "family function, unchanged)",
    "RES-1": "resolution family: no secondary_arrival whose amplitude is more than 1 % wrong (cycle-1 family "
             "function, unchanged)",
    "MUT-1": "the noise-reference-biased-low mutation is exposed (one-sided exact McNemar p <= 0.01; cycle-1 family "
             "function, unchanged)",
}


def evaluate(res: dict[str, Any]) -> dict[str, Any]:
    alpha = config.active().analyzer_tolerance("detection_test_alpha")
    pfa = res["false_alarm_probability"]
    out: dict[str, Any] = {"alpha": alpha, "criteria": {}}

    def put(cid: str, ok: bool, detail: Any) -> None:
        out["criteria"][cid] = {"rule": ACCEPTANCE_V2[cid], "verdict": "PASS" if ok else "FAIL", "detail": detail}

    def fp_ok(r: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        lim = int(stats.binom.ppf(1.0 - alpha, r["trials"], pfa))
        return r["count"] <= lim, {"count": r["count"], "trials": r["trials"], "limit": lim}

    s = res["fp"]
    ok, d = fp_ok(s["fpr_trusted"])
    put("FP-1", ok, d)
    det = {f"mode {m}": fp_ok(r) for m, r in s["by_mode"].items()}
    det.update({f"band {m}": fp_ok(r) for m, r in s["by_band"].items() if m != "full"})
    put("FP-2", all(v[0] for v in det.values()), {m: v[1] for m, v in det.items()})
    det = {m: fp_ok(r) for m, r in s["by_noise"].items()}
    put("FP-3", all(v[0] for v in det.values()), {m: v[1] for m, v in det.items()})
    put("FP-4", s["errors"] == 0, {"errors": s["errors"]})
    d1 = {k: v["consistent_with_theory"] for k, v in res["fn"]["direct"].items()}
    put("PD-1", all(d1.values()), d1)
    hi = [v for k, v in res["fn"]["sweep"].items() if float(k) >= 8.0]
    kk, nn = sum(v["detected"]["count"] for v in hi), sum(v["detected"]["trials"] for v in hi)
    lo = DS.clopper_pearson(kk, nn)[0] if nn else 0.0
    put("PD-2", nn > 0 and lo >= 0.95, {"count": kk, "trials": nn, "cp95_lower": lo})
    bw = res["bandwidth"]
    d3 = {b: {"tp": bw[f"{b:g}"]["tp"], "cp95_lower": bw[f"{b:g}"]["tp"]["ci95"][0]} for b in CRITERION_BANDWIDTHS}
    put("PD-3", all(v["cp95_lower"] >= 0.85 for v in d3.values()), d3)
    mu = res["multi"]
    k_tp = sum(v["tp"]["count"] for v in mu.values())
    n_ref = sum(v["reference_arrivals"] for v in mu.values())
    trials = sum(v["trials"] for v in mu.values())
    fp_tr = res["multi_trials_with_trusted_fp"]
    lo = DS.clopper_pearson(k_tp, n_ref)[0] if n_ref else 0.0
    put("ASSOC-1", lo >= 0.85 and fp_tr <= 0.02 * trials,
        {"tp": k_tp, "reference_arrivals": n_ref, "cp95_lower": lo, "trials": trials,
         "trials_with_trusted_fp": fp_tr})
    l1, l2 = {}, {}
    for name in ("bandwidth", "multi"):
        for b, v in res[name].items():
            st = (v.get("localisation") or {}).get("standardised")
            if st:
                l1[f"{name} {b}"] = {"p95_abs_standardised": st["p95_abs"], "n": st["n"]}
                l2[f"{name} {b}"] = {"mean": st["mean"], "limit": 3.0 / math.sqrt(st["n"])}
    put("LOC-1", bool(l1) and all(v["p95_abs_standardised"] <= 3.0 for v in l1.values()), l1)
    put("LOC-2", bool(l2) and all(abs(v["mean"]) <= v["limit"] for v in l2.values()), l2)
    e1 = {}
    for mode in ("direct", "sweep"):
        for k, v in res["fn"][mode].items():
            if float(k) >= 8.0:
                e1[f"{mode} {k}"] = {"rms_db": v["level_error_rms_db"],
                                     "limit_db": 1.5 * (20.0 / math.log(10.0)) / float(k)}
    put("EST-1", all(x["rms_db"] is not None and x["rms_db"] <= x["limit_db"] for x in e1.values()), e1)
    wrong = {f"{m} {sep}": v["secondary_with_amplitude_error_above_1pct"]
             for m, seps in res["resolution"].items() for sep, v in seps.items()}
    put("RES-1", sum(wrong.values()) == 0, {k: v for k, v in wrong.items() if v})
    mut = res["mutations"]["noise reference biased low"]
    put("MUT-1", mut["mcnemar_one_sided_p"] <= 0.01,
        {"only_mutated": mut["discordant_only_mutated"], "only_unmutated": mut["discordant_only_unmutated"],
         "p": mut["mcnemar_one_sided_p"]})
    out["all_pass"] = all(c["verdict"] == "PASS" for c in out["criteria"].values())
    out["binding"] = res["phase"] == "heldout"
    return out


# ============================================================================ phases

def source_hashes() -> dict[str, str]:
    return {f: hashlib.sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in FROZEN_SOURCES}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def provenance() -> dict[str, Any]:
    import platform
    cfg = config.active()
    return {"commit": git("rev-parse", "HEAD"), "worktree_clean": git("status", "--porcelain", "--untracked-files=no") == "",
            "configuration": {"version": cfg.version, "sha256": cfg.sha256}, "python": sys.version.split()[0],
            "numpy": np.__version__, "platform": f"{sys.platform}-{platform.machine().lower()}",
            "method": {"id": S.METHOD_ID, "revision": S.METHOD_REVISION}}


def heldout_root(commit: str) -> int:
    return int(hashlib.sha256(f"DSP-LAB M2.2 cycle 2 held-out {commit}".encode()).hexdigest()[:16], 16) % (2 ** 63)


def run_phase(phase: str, root: int, scale: float, workers: int) -> dict[str, Any]:
    if root in SPENT_ROOTS:
        raise SystemExit(f"refused: seed root {root} is spent (cycle 1)")
    k = lambda n: max(2, int(round(n * scale)))                                  # noqa: E731
    fam = np.random.SeedSequence(root).spawn(8)
    t0 = time.time()
    seeds = lambda ss, n: [int(s.generate_state(1, dtype=np.uint64)[0] % (2 ** 63)) for s in ss.spawn(n)]  # noqa
    fp_jobs = [(s, "direct") for s in seeds(fam[0], k(SIZES["fp_direct"]))] + \
              [(s, "sweep") for s in seeds(fam[1], k(SIZES["fp_sweep"]))]
    bw_jobs = [(s, "bandwidth", f2) for i, f2 in enumerate(BANDWIDTHS)
               for s in seeds(fam[2].spawn(len(BANDWIDTHS))[i], k(SIZES["bandwidth"]))]
    mu_bands = (2500.0, 5000.0, 10000.0, 20000.0)
    mu_jobs = [(s, "multi", f2) for i, f2 in enumerate(mu_bands)
               for s in seeds(fam[3].spawn(len(mu_bands))[i], k(SIZES["multi"]) // len(mu_bands) + 1)]
    with Pool(workers) as pool:
        fp_rows = pool.map(fp_trial, fp_jobs, chunksize=4)
        bw_rows = pool.map(echo_trial, bw_jobs, chunksize=2)
        mu_rows = pool.map(echo_trial, mu_jobs, chunksize=2)
    with config.use(config.load(CFG)):
        res = {"phase": phase, "seed_root": root, "scale": scale, "provenance": provenance(),
               "false_alarm_probability": float(config.active().validity("secondary_paths",
                                                                         "false_alarm_probability")),
               "fp": fp_summary(fp_rows), "bandwidth": echo_summary(bw_rows), "multi": echo_summary(mu_rows),
               "multi_trials_with_trusted_fp": sum(r.get("fp_trusted", 0) > 0 for r in mu_rows),
               "fn": DS.fn_family(fam[4], k(SIZES["fn_direct"]), k(SIZES["fn_sweep"])),
               "resolution": DS.resolution_family(fam[5], k(SIZES["resolution"])),
               "mutations": {"noise reference biased low": DS.mutation_family(
                   fam[6], lambda n: k(SIZES["mutation"]))["noise reference biased low"]}}
        res["seconds"] = round(time.time() - t0, 1)
        res["acceptance"] = evaluate(res)
    res["trials"] = {"fp": fp_rows, "bandwidth": bw_rows, "multi": mu_rows}
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phase", choices=["calibration", "freeze", "heldout", "routine"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--scale", type=float, default=None)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    cfg = config.load(CFG)
    config.set_active(cfg)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if a.phase == "freeze":
        calib = OUTDIR / "calibration.json"
        rec = {"stage": "C freeze (review document 11 section 10)",
               "configuration": {"version": cfg.version, "sha256": cfg.sha256},
               "thresholds": cfg.get("measurement_validity", "secondary_paths"),
               "method_defaults": cfg.get("method_defaults", "secondary_paths"),
               "method": {"id": S.METHOD_ID, "revision": S.METHOD_REVISION},
               "source_sha256_lf": source_hashes(), "criteria": ACCEPTANCE_V2,
               "criteria_sha256": hashlib.sha256(json.dumps(ACCEPTANCE_V2, sort_keys=True).encode()).hexdigest(),
               "sample_sizes": SIZES, "bandwidths": BANDWIDTHS, "association": "one-to-one Hungarian, gate = "
               "resolution half-width (>= 1 sample)", "ci_method": "Clopper-Pearson exact binomial; binomial quantile "
               "tests at alpha = detection_test_alpha; exact one-sided McNemar; trials are independent draws "
               "(one response per seed), arrivals within a multi-arrival response are not independent and are "
               "pooled only for ASSOC-1 (reported per bandwidth as well)",
               "calibration_seed_root": CALIBRATION_ROOT,
               "calibration_result_sha256": hashlib.sha256(calib.read_bytes()).hexdigest() if calib.is_file() else None,
               "heldout_seed_rule": "int(sha256('DSP-LAB M2.2 cycle 2 held-out ' + commit)[:16], 16) mod 2**63, "
                                    "commit = the commit that adds this file",
               "provenance": provenance(),
               "rule": "the held-out phase runs once, only with this configuration hash and these source hashes; no "
                       "change after the held-out result is inspected"}
        out.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: rec[k] for k in ("configuration", "criteria_sha256", "calibration_seed_root")}, indent=1))
        return 0
    if a.phase == "heldout":
        frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
        if frozen["configuration"]["sha256"] != cfg.sha256:
            print("refused: configuration differs from the frozen one", file=sys.stderr)
            return 2
        changed = [f for f, h in source_hashes().items() if frozen["source_sha256_lf"].get(f) != h]
        if changed:
            print(f"refused: changed since the freeze: {changed}", file=sys.stderr)
            return 2
        fc = git("log", "-1", "--format=%H", "--", str(FROZEN.relative_to(ROOT)))
        if not fc or git("status", "--porcelain", "--untracked-files=no"):
            print("refused: the freeze record is not committed, or the working tree is modified", file=sys.stderr)
            return 2
        root, scale = heldout_root(fc), 1.0
        print(f"held-out root {root} from freeze commit {fc}")
    elif a.phase == "routine":
        root, scale = CALIBRATION_ROOT, a.scale or ROUTINE_SCALE
    else:
        root, scale = CALIBRATION_ROOT, a.scale or 1.0
    res = run_phase(a.phase, root, scale, a.workers)
    if a.phase == "heldout":
        res["freeze_commit"] = fc
    out.write_text(json.dumps(res, indent=1, allow_nan=False, default=float) + "\n", encoding="utf-8")
    print(json.dumps({"phase": a.phase, "seconds": res["seconds"], "fpr_trusted": res["fp"]["fpr_trusted"],
                      "verdicts": {c: v["verdict"] for c, v in res["acceptance"]["criteria"].items()}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
