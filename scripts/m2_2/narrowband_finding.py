#!/usr/bin/env python3
"""Finding F-M2.2-C1: narrow-band reconstructions (upper valid frequency below about 1.6 kHz) can miss a strong
echo and mis-estimate the main path while the analysis is reported as trusted.

Found during the M2.2 targeted closure (review document 13, section 10: identify, explain, list the affected
evidence, request a decision; the frozen implementation is not modified). Ground truth is the device definition:
main path at 40 samples (gain 1) plus one echo D samples later (gain g), white capture noise sigma, exponential sweep
of upper frequency f2 (scripts/m2_2/detection_statistics.py capture_sweep, configuration 7.0.0).

Outcome per case: the echo is detected when a trusted secondary arrival lies within 1.5 samples of D; the main path
is correct when its amplitude is within 1e-3 of 1 and its delay within 0.05 samples of 40. The mechanism record of
one case gives the residual and threshold at the echo and the measured mismatch of the main arrival.

  PYTHONPATH=src python scripts/m2_2/narrowband_finding.py --out results/m2.2/closure/narrowband_finding.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import secondary as S  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

_spec = importlib.util.spec_from_file_location("ds", ROOT / "scripts" / "m2_2" / "detection_statistics.py")
DS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DS)

CFG = "7.0.0"
MAIN_D = 40
F2S = (1000.0, 1100.0, 1200.0, 1300.0, 1500.0, 1600.0, 1700.0, 1800.0, 2000.0, 2200.0, 2500.0, 3000.0, 4000.0,
       5000.0, 7000.0, 10000.0, 15000.0, 20000.0)
DELAYS = (60, 120, 250, 400)
GAINS = (0.3, 0.1)
SIGMAS = (1e-5, 1e-3)
SEED = 7
MECHANISM_CASE = dict(f2=1200.0, D=250, g=0.3, sigma=1e-5)


def capture(f2: float, D: int, g: float, sigma: float, seed: int = SEED):
    return DS.capture_sweep(lambda s: P.echoes(P.delay(s, MAIN_D), [(D, g)]), np.random.default_rng(seed), sigma,
                            "white", f2=f2)


def evaluate(an: S.SecondaryPathAnalysis, D: int) -> dict:
    hit = [x for x in an.arrivals if x["interpretation"]["class"] == S.SECONDARY and x["trust"]["trusted"]
           and abs(x["estimate"]["delay_samples"] - D) <= 1.5]
    main_ok = abs(an.main["amplitude"] - 1.0) < 1e-3 and abs(an.main["time_samples"] - MAIN_D) < 0.05
    return {"echo_detected": bool(hit), "main_correct": bool(main_ok), "analysis_trusted": bool(an.trust["trusted"]),
            "main_amplitude": float(an.main["amplitude"]), "main_delay": float(an.main["time_samples"]),
            "arrivals": [(round(x["estimate"]["delay_samples"], 2), x["interpretation"]["class"],
                          x["trust"]["trusted"]) for x in an.arrivals][:6]}


def run_case(f2: float, D: int, g: float, sigma: float) -> dict:
    ir, est = capture(f2, D, g, sigma)
    an = S.analyse(ir, est)
    fhz = est.frequencies_hz
    kern = S.kernel_for(ir, est)[0]
    return {"f2": f2, "D": D, "g": g, "sigma": sigma,
            "upper_valid_hz": float(fhz[est.magnitude_valid].max()),
            "kernel_resolution_halfwidth": int(kern.resolution_halfwidth), **evaluate(an, D)}


def mechanism(captured=None) -> dict:
    """Mechanism record of MECHANISM_CASE; ``captured`` = (ir, est) of a stored capture of that case (the retained
    fixture), otherwise the capture is generated."""
    c = MECHANISM_CASE
    ir, est = captured if captured is not None else capture(c["f2"], c["D"], c["g"], c["sigma"])
    an = S.analyse(ir, est)
    kern = S.kernel_for(ir, est)[0]
    n = kern.n
    om = 2.0 * np.pi * np.arange(kern.K.size) / n
    exact = np.fft.irfft(kern.K * (np.exp(-1j * om * MAIN_D) + c["g"] * np.exp(-1j * om * (MAIN_D + c["D"]))), n)
    t = MAIN_D + c["D"]
    mm0 = an.thresholds["measured_mismatch"][0]
    return {
        "case": c, **evaluate(an, c["D"]),
        "exact_model_max_abs_error": float(np.max(np.abs(ir.validated - exact))),
        "exact_model_peak": float(np.max(np.abs(exact))),
        "kernel_tail_at_echo_lag_rel": float(kern.time[c["D"]] / kern.time[0]),
        "residual_at_echo": float(an.residual[t]), "threshold_at_echo": float(an.threshold[t]),
        "residual_over_threshold_at_echo": float(abs(an.residual[t]) / an.threshold[t]),
        "noise_threshold_at_echo": float(an.noise["z"] * an.noise_sigma[t]),
        "main_mismatch": {k: mm0[k] for k in ("coefficients", "standard_errors", "detected",
                                               "derivative_model_valid", "fit_residual_rel_noise")},
        "components": [list(x) for x in an.components],
        "explanation": (
            "An exact two-arrival model exists (the validated reconstruction equals K applied to the true response "
            "within the noise), but the pursuit models the main path first. The narrow-band kernel decays slowly "
            "(its value at the echo lag is a few per cent of its peak), so the unmodelled echo biases the main-path "
            "fit; the local residual of the main arrival then fails the derivative-expansion test, and its "
            "measured-mismatch term falls back to the dense-region leakage bound sum |m| |kappa|, which at the echo "
            "lag exceeds the echo itself. The echo never becomes a candidate, the main-path bias is never removed, "
            "and nothing in the trust summary reflects the invalid main-path model.")}


def _versions() -> dict:
    import scipy
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": platform.platform()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    t0 = time.time()
    with config.use(config.load(CFG)):
        cfg = {"version": CFG, "sha256": config.active().sha256}
        rows = [run_case(f2, D, g, s) for s in SIGMAS for f2 in F2S for D in DELAYS for g in GAINS]
        mech = mechanism()
    by_f2 = {}
    for s in SIGMAS:
        for f2 in F2S:
            sub = [r for r in rows if r["f2"] == f2 and r["sigma"] == s]
            by_f2[f"{f2:g} Hz, sigma {s:g}"] = {
                "cases": len(sub), "echo_missed": sum(not r["echo_detected"] for r in sub),
                "main_incorrect": sum(not r["main_correct"] for r in sub),
                "missed_or_incorrect_while_trusted": sum((not r["echo_detected"] or not r["main_correct"])
                                                         and r["analysis_trusted"] for r in sub),
                "upper_valid_hz": sub[0]["upper_valid_hz"]}
    validated = [r for r in rows if r["f2"] >= 2500.0]
    summary = {"validated_bandwidths_2500_to_20000_hz": {
                   "cases": len(validated), "echo_missed": sum(not r["echo_detected"] for r in validated),
                   "main_incorrect": sum(not r["main_correct"] for r in validated)},
               "below_2500_hz": {
                   "cases": len(rows) - len(validated),
                   "echo_missed": sum(not r["echo_detected"] for r in rows if r["f2"] < 2500.0),
                   "main_incorrect": sum(not r["main_correct"] for r in rows if r["f2"] < 2500.0)},
               "highest_f2_with_a_failure": max([r["f2"] for r in rows if not (r["echo_detected"]
                                                                                and r["main_correct"])],
                                                default=None)}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"purpose": __doc__.splitlines()[0], "finding": "F-M2.2-C1", "commit": commit,
                                       "method_revision": S.METHOD_REVISION, "configuration": cfg,
                                       "versions": _versions(), "seconds": round(time.time() - t0, 1),
                                       "summary": summary, "by_bandwidth": by_f2, "mechanism": mech,
                                       "rows": rows}, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
