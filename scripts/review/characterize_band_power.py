"""LAB-M1-006: characterise band-power error at FFT-bin and band boundaries.

Writes results/m1/review/band_power_characterization.json and .md.
Part A - white noise: measured mean band power over many seeds versus the
exact estimator mean (reference.analytic.white_noise_band_power_stats), for
both edge rules, three FFT lengths, three sample rates, three windows and
three band geometries. Part B - single tones swept across an upper band edge:
captured power fraction versus distance from the edge (in bins).

Usage: PYTHONPATH=src python scripts/review/characterize_band_power.py [--seeds 400]
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from dsp_lab.analysis import spectrum
from dsp_lab.analysis.spectrum import COSINE_SUM_COEFFICIENTS
from dsp_lab.reference import analytic as ref
from dsp_lab.reporting.report import environment, utc_now
from dsp_lab.signals import generators as gen

WINDOWS = ("rectangular", "hann", "blackman-harris-4")
GEOMETRIES = {"edges on bin centres, 10 bins": (100.0, 110.0),
              "arbitrary edges, 13.44 bins": (100.37, 113.81),
              "narrow, 1 bin": (40.5, 41.5)}
SETUPS = [(1024, 44100.0), (4096, 48000.0), (16384, 96000.0)]


def noise_part(seeds: int) -> list[dict]:
    rows = []
    for n, fs in SETUPS:
        df = fs / n
        for window in WINDOWS:
            coeffs = COSINE_SUM_COEFFICIENTS[window]
            psds = [spectrum.power_spectral_density(gen.white_noise(n, 1.0, seed=50000 + s), fs, window)
                    for s in range(seeds)]
            for gname, (a, b) in GEOMETRIES.items():
                lo, hi = a * df, b * df
                ideal = (hi - lo) / (fs / 2)
                row = {"N": n, "fs": fs, "window": window, "band": gname, "ideal_mean": ideal}
                for edge in ("inclusive", "fractional"):
                    vals = np.array([spectrum.band_power(p, lo, hi, edge=edge) for p in psds])
                    mu, var = ref.white_noise_band_power_stats(n, fs, 1.0, lo, hi, edge, coeffs)
                    row[edge] = {
                        "exact_mean_over_ideal": mu / ideal,
                        "measured_mean_over_ideal": float(vals.mean() / ideal),
                        "standard_error_over_ideal": float(vals.std(ddof=1) / math.sqrt(seeds) / ideal),
                        "exact_relative_std_single_estimate": math.sqrt(var) / mu if mu > 0 else None,
                        "measured_relative_std_single_estimate": float(vals.std(ddof=1) / vals.mean()),
                        "z_score_vs_exact_mean": float((vals.mean() - mu) / (vals.std(ddof=1) / math.sqrt(seeds))),
                    }
                rows.append(row)
    return rows


def tone_part() -> list[dict]:
    n, fs = 4096, 48000.0
    df = fs / n
    lo, hi = 1000.0 * df, 1100.0 * df
    rows = []
    for window in WINDOWS:
        for d in np.round(np.arange(-6.0, 6.01, 0.25), 2):
            p = spectrum.power_spectral_density(gen.sine(fs, n, hi + d * df, 1.0, 0.3), fs, window)
            total = spectrum.band_power(p, 0.0, fs / 2)
            rows.append({"window": window, "offset_bins": float(d),
                         "fractional": spectrum.band_power(p, lo, hi, edge="fractional") / total,
                         "inclusive": spectrum.band_power(p, lo, hi, edge="inclusive") / total})
    return rows


def transition_width(rows: list[dict], window: str, edge: str, tol: float = 1e-3) -> float | None:
    worst = 0.0
    for r in rows:
        if r["window"] != window:
            continue
        target = 1.0 if r["offset_bins"] < 0 else 0.0
        if abs(r[edge] - target) > tol:
            worst = max(worst, abs(r["offset_bins"]))
    return worst


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=400)
    ap.add_argument("--out", default="results/m1/review")
    args = ap.parse_args()
    noise = noise_part(args.seeds)
    tones = tone_part()
    widths = {w: {e: transition_width(tones, w, e) for e in ("fractional", "inclusive")} for w in WINDOWS}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    data = {"created_utc": utc_now(), "environment": environment(), "seeds": args.seeds,
            "noise": noise, "tone_edge_sweep": tones, "tone_transition_half_width_bins_at_1e-3": widths}
    (out / "band_power_characterization.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    lines = ["# Band-power characterisation (LAB-M1-006)", "",
             f"Generated {data['created_utc']} by `scripts/review/characterize_band_power.py --seeds {args.seeds}` "
             f"at lab commit `{data['environment']['lab_revision'].get('commit')}`.", "",
             "## A. White noise: mean band power / ideal sigma^2 (f_hi - f_lo) / (Fs/2)", "",
             "Exact = estimator mean from the closed form; measured = mean over seeds (± standard error); "
             "z = (measured - exact) / standard error.", "",
             "| N | Fs | window | band | inclusive exact | inclusive measured | fractional exact | fractional measured | z (incl / frac) | single-estimate rel. std (exact) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in noise:
        i, f = r["inclusive"], r["fractional"]
        lines.append(f"| {r['N']} | {r['fs']:g} | {r['window']} | {r['band']} | {i['exact_mean_over_ideal']:.4f} | "
                     f"{i['measured_mean_over_ideal']:.4f} ± {i['standard_error_over_ideal']:.4f} | "
                     f"{f['exact_mean_over_ideal']:.4f} | {f['measured_mean_over_ideal']:.4f} ± {f['standard_error_over_ideal']:.4f} | "
                     f"{i['z_score_vs_exact_mean']:+.2f} / {f['z_score_vs_exact_mean']:+.2f} | "
                     f"{f['exact_relative_std_single_estimate']:.3f} |")
    lines += ["", "## B. Tone swept across the upper band edge (N = 4096, Fs = 48 kHz)", "",
              "Largest |offset| (bins) at which the captured fraction is still more than 1e-3 away from "
              "fully in (1) or fully out (0); offsets sampled every 0.25 bin within ±6 bins (6.0 = never settles in range).", "",
              "| window | fractional | inclusive |", "|---|---|---|"]
    for w in WINDOWS:
        lines.append(f"| {w} | {widths[w]['fractional']:.2f} | {widths[w]['inclusive']:.2f} |")
    lines += ["", "Captured fraction at selected offsets:", "", "| window | offset (bins) | fractional | inclusive |",
              "|---|---|---|---|"]
    for r in tones:
        if r["offset_bins"] in (-3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 3.0):
            lines.append(f"| {r['window']} | {r['offset_bins']:+.2f} | {r['fractional']:.6f} | {r['inclusive']:.6f} |")
    (out / "band_power_characterization.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}/band_power_characterization.json and .md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
