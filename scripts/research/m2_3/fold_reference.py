#!/usr/bin/env python3
"""Workstream B research reference (NOT an accepted measurement method): exact rational folding and coherent
collision prediction for M2.3 (docs/M2_3_IMPLEMENTATION_PLAN.md §§2-3; docs/MATHEMATICAL_CONTRACTS.md C2, C3).

The prediction uses exact rational arithmetic (fractions.Fraction) for every frequency and complex float64
arithmetic for amplitudes. It is verified against a brute-force DFT of the sampled real signal (direct summation of
the cosines, then numpy.fft as an independent check of bin values; no dsp_lab.analysis code) for random coherent
plans with harmonics folded across many Nyquist zones, including collisions, DC and Nyquist bins; and the sweep
direction d f_a / d f0 = k sign(r) by finite differences of the exact fold.

When M2.3 production is authorised this script is the independent reference for the fold calculator's analytic
tests; it is not the production implementation.

  OMP_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_3/fold_reference.py --out results/research/m2_3/fold_reference.json
"""
from __future__ import annotations

import argparse
import json
import math
import random
from fractions import Fraction
from pathlib import Path

import numpy as np


def fold(f: Fraction, fs: Fraction) -> dict:
    """Exact fold of a real component at f >= 0: m = round(f/fs) with ties up, r = f - m fs, f_a = |r|."""
    m = math.floor(f / fs + Fraction(1, 2))
    r = f - m * fs
    return {"m": m, "r": r, "f_a": abs(r), "zone": math.floor(2 * f / fs)}


def predict(f0: Fraction, fs: Fraction, amps: list[complex]) -> dict[Fraction, complex]:
    """Observed complex amplitude per folded frequency, cosine-phase convention: a component A cos(2 pi f t + phi)
    with c = A e^{j phi} contributes c if r > 0, conj(c) if r < 0; at f_a = 0 or fs/2 the line is real and receives
    Re(c) (C3, M2.3 §3.1). Contributions to one f_a add as complex numbers."""
    out: dict[Fraction, complex] = {}
    for k, c in enumerate(amps, start=1):
        fd = fold(k * f0, fs)
        fa, r = fd["f_a"], fd["r"]
        if fa == 0 or fa == fs / 2:
            v = complex(c.real, 0.0)
        else:
            v = c if r > 0 else c.conjugate()
        out[fa] = out.get(fa, 0j) + v
    return out


def brute_force(f0: Fraction, fs: Fraction, amps: list[complex], n: int) -> np.ndarray:
    """Sampled signal by direct cosine summation, then its DFT scaled to complex line amplitudes:
    2 X[b] / n inside, X[b] / n at DC and Nyquist."""
    t = np.arange(n, dtype=np.int64)
    x = np.zeros(n)
    for k, c in enumerate(amps, start=1):
        cyc = (k * f0 / fs) % 1                      # exact cycles per sample, reduced to [0, 1)
        num, den = cyc.numerator, cyc.denominator
        phase = 2.0 * np.pi * ((num * t) % den) / den  # exact integer reduction of the phase, then float
        x += abs(c) * np.cos(phase + np.angle(c))
    X = np.fft.rfft(x)
    v = 2.0 * X / n
    v[0] = X[0] / n
    if n % 2 == 0:
        v[-1] = X[-1] / n
    return v


def check_plan(rng: random.Random, n: int, kmax: int, collide: bool) -> dict:
    fs = Fraction(48000)
    if collide:
        p = rng.choice([d for d in range(1, n // 2) if math.gcd(d, n) > 1 and n // math.gcd(d, n) < kmax])
    else:
        p = rng.choice([d for d in range(1, n // 2) if math.gcd(d, n) == 1])
    f0 = fs * p / n
    amps = [complex(rng.uniform(0.1, 1.0) * math.cos(ph), rng.uniform(0.1, 1.0) * math.sin(ph))
            for ph in (rng.uniform(-math.pi, math.pi) for _ in range(kmax))]
    pred = predict(f0, fs, amps)
    meas = brute_force(f0, fs, amps, n)
    err = 0.0
    bins_hit = set()
    for fa, v in pred.items():
        b = fa * n / fs
        assert b.denominator == 1, "coherent plan: every fold lands on a bin"
        b = int(b)
        bins_hit.add(b)
        err = max(err, abs(meas[b] - v))
    others = max((abs(meas[b]) for b in range(meas.size) if b not in bins_hit), default=0.0)
    collisions = kmax - len(pred)
    return {"n": n, "p": p, "kmax": kmax, "lines": len(pred), "collisions": collisions,
            "max_abs_error": err, "max_other_bin": others}


def sweep_direction(rng: random.Random, trials: int) -> dict:
    """d f_a / d f0 = k sign(r) away from zone edges: exact finite difference of the rational fold."""
    fs = Fraction(48000)
    bad = 0
    tested = 0
    for _ in range(trials):
        f0 = Fraction(rng.randint(1000, 9000)) + Fraction(rng.randint(0, 999), 1000)
        k = rng.randint(1, 39)
        h = Fraction(1, 10**6)
        a, b = fold(k * f0, fs), fold(k * (f0 + h), fs)
        if a["m"] != b["m"] or a["r"] == 0 or abs(a["r"]) == fs / 2 or (a["r"] > 0) != (b["r"] > 0):
            continue                                   # crossed a zone edge inside the step
        tested += 1
        slope = (b["f_a"] - a["f_a"]) / h
        if slope != k * (1 if a["r"] > 0 else -1):
            bad += 1
        if (a["zone"] % 2 == 0) != (a["r"] > 0):       # zone parity agrees with sign(r)
            bad += 1
    return {"pairs_tested": tested, "disagreements": bad}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261201)
    a = ap.parse_args(argv)
    rng = random.Random(a.seed)
    plans = [check_plan(rng, n, kmax, collide) for n in (1024, 4096) for kmax in (17, 63) for collide in (False, True)
             for _ in range(5)]
    sweep = sweep_direction(rng, 20000)
    worst = max(p["max_abs_error"] for p in plans)
    worst_other = max(p["max_other_bin"] for p in plans)
    rec = {"purpose": __doc__.splitlines()[0], "status": "research reference, not an accepted method",
           "seed": a.seed, "plans": plans, "worst_abs_error": worst, "worst_unpredicted_bin": worst_other,
           "plans_with_collisions": sum(p["collisions"] > 0 for p in plans), "sweep_direction": sweep,
           "numpy": np.__version__}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(f"{len(plans)} plans ({rec['plans_with_collisions']} with collisions): worst |error| {worst:.2e}, "
          f"worst unpredicted bin {worst_other:.2e}; sweep direction: {sweep}")
    return 0 if worst < 1e-9 and worst_other < 1e-9 and sweep["disagreements"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
