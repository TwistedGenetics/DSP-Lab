#!/usr/bin/env python3
"""Targeted mutation counterexamples for the model-accuracy term (review document 12, section 8).

For each of the ten mutations this script states the mathematical condition under which the defect becomes
observable, builds deterministic fixtures in which that condition holds (ground truth = the device definition, never
the analyser), and checks a pre-registered expectation with the correct candidate analyser (configuration 7.0.0:
measured mismatch, noise-weighted final refinement, symmetric mirror, bounded pursuit search) and with the mutant. Every candidate fixture of
the defined set is run and recorded - not only the one that exposes the mutation - so that the choice of
counterexample is visible. A mutation is EXPOSED by a fixture when the correct analyser meets the expectation and
the mutant violates it. A mutation no fixture of its set exposes is reported as such, with the reason, for a
specification decision; it is not claimed as exposed.

Expectations (truth from the device):
  one_secondary(d, tol)   exactly one reported secondary arrival, within tol of d, and it is trusted;
  detected(d, tol)        a trusted secondary arrival within tol of d;
  no_trusted_false        no trusted secondary arrival farther than tol from every true echo delay.

  python scripts/m2_2/mutation_fixtures.py --out results/m2.2/cycle3/mutation_fixtures.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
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
CANDIDATE: dict = {}             # the selections of configuration 7.0.0 (recorded in the output)

CONDITIONS = {
    "disable": "an arrival with a measured (significant) mismatch whose sub-components the term prunes: without the "
               "term the dispersive echo is split into fragments",
    "underestimate": "a measured mismatch large enough that one tenth of its envelope no longer covers the fragments",
    "overestimate": "a genuine weak echo next to an arrival with a non-zero measured mismatch: ten times the term "
                    "masks it",
    "ignore_amplitude": "a detected amplitude-error coefficient c_0, i.e. a weaker neighbour inside the arrival's "
                        "window that is its model error (composite arrival)",
    "ignore_delay": "a detected delay-error coefficient c_1 (an asymmetric composite arrival)",
    "ignore_W": "strong regularisation (beta = 0.1): the arrival model without W has the wrong shape",
    "ignore_M": "masked bins (a deep notch): the arrival model with the masked bins has the wrong shape",
    "sidelobes_as_arrivals": "a measured mismatch whose leakage beyond the main lobe exceeds the noise threshold",
    "suppress_genuine": "a genuine echo inside the kernel envelope of a stronger arrival",
    "promote_ambiguous": "an ambiguous observation (symmetric FIR end taps, resolution limit)",
}


def _sweep(dev, seed, f2, sigma=1e-4, beta=1e-3):
    return DS.capture_sweep(dev, np.random.default_rng(seed), sigma, "white", f2=f2, beta=beta)


def _notch(s):
    b, a = DS.R.rbj_biquad("notch", 3000.0, DS.FS, 2.0, 0.0)
    return P.iir_filter(b, a, s)


def fixtures():
    """(mutation, fixture id, capture builder, true echo delays, expectation, tolerance)."""
    out = []
    disp = [[0.25, 0.5, 0.25], [0.6, 0.3, 0.1], [0.5, 0.3, 0.15, 0.05], [0.4, 0.4, 0.2], [0.3, 0.4, 0.3],
            list(np.round(np.exp(-np.arange(6) / 1.5), 4)), list(np.round(np.exp(-np.arange(8) / 2.5), 4))]
    for m in ("disable", "underestimate", "sidelobes_as_arrivals"):
        for sigma in (1e-4, 1e-6):
            for f2 in (5000.0, 10000.0):
                for i, taps in enumerate(disp):
                    t = np.asarray(taps)
                    cen = 300.0 + float(np.sum(t * np.arange(t.size)) / t.sum())
                    out.append((m, f"dispersive {len(taps)} taps #{i} {f2:g} Hz sigma {sigma:g}",
                                (lambda t=t, f2=f2, i=i, sigma=sigma: _sweep(
                                    lambda s: s + 0.5 * P.fir_filter(t, P.delay(s, 300)), 10 + i, f2, sigma=sigma)),
                                [cen], "one_secondary", 1.5))
    for f2 in (5000.0, 10000.0):
        for i, taps in enumerate(disp[:5]):
            for lag, g in ((30, 0.005), (60, 0.002), (60, 0.005), (120, 0.002)):
                t = np.asarray(taps)
                cen = 300.0 + float(np.sum(t * np.arange(t.size)) / t.sum())
                out.append(("overestimate", f"dispersive #{i} + echo {g:g} {lag} later {f2:g} Hz",
                            (lambda t=t, f2=f2, i=i, lag=lag, g=g: _sweep(
                                lambda s: s + 0.5 * P.fir_filter(t, P.delay(s, 300)) + g * P.delay(s, 300 + lag),
                                20 + i, f2)), [cen, 300.0 + lag], "detected_last", 1.5))
    for m in ("ignore_amplitude", "ignore_delay"):
        for f2 in (5000.0, 10000.0):
            for gap in (1, 2):
                for q in (0.3, 0.5, 0.8):
                    cen = 300.0 + gap * q / (1.0 + q)
                    out.append((m, f"composite gap {gap} ratio {q} {f2:g} Hz",
                                (lambda f2=f2, gap=gap, q=q: _sweep(
                                    lambda s: P.echoes(s, [(300, 0.4), (300 + gap, 0.4 * q)]), 30 + gap, f2)),
                                [cen], "one_secondary", 1.5))
    for i in range(4):
        d = 250 + 150 * i
        out.append(("ignore_W", f"beta 0.1, echo at {d}", (lambda d=d, i=i: _sweep(
            lambda s: P.echoes(s, [(d, 0.01)]), 40 + i, 10000.0, beta=0.1)), [float(d)], "one_secondary", 1.5))
        out.append(("ignore_M", f"notch 3 kHz, echo at {d}", (lambda d=d, i=i: _sweep(
            lambda s: _notch(P.echoes(s, [(d, 0.01)])), 50 + i, 10000.0)), [float(d)], "no_trusted_false", 3.0))
    for d in (60, 95, 121):
        peak, sv = DS.sweep_profile(2500.0)
        amp = 10.0 * DS.SWEEP_SIGMA * float(sv[d]) / peak
        out.append(("suppress_genuine", f"2.5 kHz weak echo at {d}", (lambda d=d, amp=amp: DS.capture_sweep(
            lambda s: P.echoes(s, [(d, amp)]), np.random.default_rng(1000 + d), DS.SWEEP_SIGMA, "white", f2=2500.0)),
            [float(d)], "detected", 9.0))
    h = P.hann_windowed_sinc(61, 0.311)
    for i in range(3):
        out.append(("promote_ambiguous", f"FIR 61 taps, seed {60 + i}", (lambda i=i: _sweep(
            lambda s: P.fir_filter(h, s), 60 + i, 10000.0, sigma=1e-5)), [], "no_trusted_false", 2.0))
    return out


def check(an, truth, kind, tol) -> bool:
    det = an.detections()
    trusted = [a for a in det if a["trust"]["trusted"]]
    if kind == "one_secondary":
        return len(det) == 1 and abs(det[0]["estimate"]["delay_samples"] - truth[0]) <= tol and bool(trusted)
    if kind == "detected":
        return any(abs(a["estimate"]["delay_samples"] - truth[0]) <= tol for a in trusted)
    if kind == "detected_last":
        return any(abs(a["estimate"]["delay_samples"] - truth[-1]) <= tol for a in trusted)
    if kind == "no_trusted_false":
        return not [a for a in trusted if not any(abs(a["estimate"]["delay_samples"] - t) <= tol for t in truth)]
    raise ValueError(kind)


def _kernel(ir, est, which):
    kern, _h, _s = S.kernel_for(ir, est)
    p = np.abs(est.stimulus_spectrum) ** 2
    beta = float(ir.settings.get("regularization_beta", 0.0))
    W = np.where(p > 0.0, p / (p + beta * float(np.max(p))), 0.0)
    M = est.magnitude_valid.astype(np.float64)
    return S.Kernel(kern.n, M if which == "ignore_W" else W, f"mutation {which}", kern.beta, kern.masked_bins)


def run_one(m, fid, build, truth, kind, tol):
    ir, est = build()
    ref = S.analyse(ir, est, **CANDIDATE)
    ok = check(ref, truth, kind, tol)
    mm = ref.thresholds.get("measured_mismatch") or []
    if m in ("ignore_W", "ignore_M"):
        mut = S.analyse(ir, est, _model_kernel=_kernel(ir, est, m), **CANDIDATE)
    else:
        mut = S.analyse(ir, est, _mismatch_variant=m, **CANDIDATE)
    mok = check(mut, truth, kind, tol)
    return {"mutation": m, "fixture": fid, "truth": truth, "expectation": kind, "tolerance": tol,
            "correct_meets": ok, "mutant_meets": mok, "exposes": bool(ok and not mok),
            "arrivals_with_detected_c0": sum(1 for x in mm if x.get("detected") and x["detected"][0]),
            "arrivals_with_detected_c1": sum(1 for x in mm if x.get("detected") and x["detected"][1]),
            "arrivals_with_detected_c2_c3": sum(1 for x in mm if x.get("detected") and any(x["detected"][2:])),
            "mutant_detections": [(round(a["estimate"]["delay_samples"], 3), a["trust"]["trusted"])
                                  for a in mut.detections()][:8]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args(argv)
    rows = []
    with config.use(config.load(CFG)):
        cfg_rec = {"version": CFG, "sha256": config.active().sha256,
                   "method_defaults": config.active().get("method_defaults", "secondary_paths")}
        for m, fid, build, truth, kind, tol in fixtures():
            if a.only and m not in a.only:
                continue
            rows.append(run_one(m, fid, build, truth, kind, tol))
            r = rows[-1]
            print(f"{m:22s} {fid:44s} correct {r['correct_meets']!s:5} mutant {r['mutant_meets']!s:5} "
                  f"exposes {r['exposes']}", flush=True)
    summary = {}
    for m in CONDITIONS:
        sub = [r for r in rows if r["mutation"] == m]
        if not sub:
            continue
        summary[m] = {"condition": CONDITIONS[m], "fixtures": len(sub),
                      "correct_meets": sum(r["correct_meets"] for r in sub),
                      "exposing_fixtures": [r["fixture"] for r in sub if r["exposes"]],
                      "exposed": any(r["exposes"] for r in sub),
                      "fixtures_with_detected_c0": sum(r["arrivals_with_detected_c0"] > 0 for r in sub),
                      "fixtures_with_detected_c1": sum(r["arrivals_with_detected_c1"] > 0 for r in sub)}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({"purpose": __doc__.splitlines()[0], "commit": commit,
                                       "method_revision": S.METHOD_REVISION, "configuration": cfg_rec,
                                       "summary": summary, "rows": rows}, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({m: v["exposed"] for m, v in summary.items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
