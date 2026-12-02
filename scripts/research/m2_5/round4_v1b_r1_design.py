#!/usr/bin/env python3
"""M2.5 round 4: DESIGN quantities for the pre-registered check V1b-R1 (checkpoint 18 section 5).

Analytic only. No deconvolution, no stimulus FFT and no measured value is computed here; this script only evaluates
the end-time, end-frequency and end-phase quantities of the proposed NEW conditions, so that the pre-registration
(``results/research/m2_5/round4_v1b_r1_preregistration.md``) can state, before any run, which design points
discriminate between the two end-time conventions:

    ns/fs        (round-2 / round-3 convention; the failed V1b used it)
    (ns - 1/2)/fs (midpoint convention; CQ-R3-5, post hoc in round 3)

For each flat-band point (k, j) it gives D = |E_mid(f*)|/|E_ns(f*)| (the ratio of the two models' predictions; the
band weight, |X_s| and the band integral cancel to first order because f* moves by < 1e-4 relative), and
G = |E_disc(f*)|/|E_mid(f*)|, the magnitude factor of the exact discrete tail sum (x/sin x per term, x = pi(f_T -+ f)/fs),
which the midpoint model neglects (used to derive the tolerance).

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round4_v1b_r1_design.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

FS = 48000.0
F1 = 40.0
BAND = (160.0, 3200.0)
TAPER = 0.15
FLAT = (BAND[0] + TAPER * (BAND[1] - BAND[0]), BAND[1] - TAPER * (BAND[1] - BAND[0]))

# NEW conditions (none was used in round 3: round 3 used f2 in {4, 5, 6} kHz with f1 L in {9, 17, 34}, and
# f1 L = 17.37 with a full fade in S5).
G1 = [(f2, f1l) for f2 in (4500.0, 5500.0, 7000.0, 8000.0) for f1l in (13.0, 25.0)]
G2 = [(6500.0, 21.0), (7500.0, 15.0)]          # end-phase scans: ns = ns0 + m, m = 0..7
G2_M = tuple(range(8))
G3 = [(5500.0, 13.0, 4000.0, r) for r in (0.5, 0.25)]   # partial raised-cosine end fade to depth r from f_a


def ns0(f2: float, f1l: float) -> int:
    L = f1l / F1
    return int(math.floor(L * math.log(f2 / F1) * FS))


def end_quantities(ns: int, L: float, half: bool) -> tuple[float, float]:
    t = (ns - 0.5) / FS if half else ns / FS
    return F1 * math.exp(t / L), 2.0 * math.pi * F1 * L * math.expm1(t / L)


def e_mag(f: float, f_T: float, phi: float, discrete: bool = False) -> float:
    gm = gp = 1.0
    if discrete:
        xm, xp = math.pi * (f_T - f) / FS, math.pi * (f_T + f) / FS
        gm, gp = xm / math.sin(xm), xp / math.sin(xp)
    z = complex(math.cos(phi), math.sin(phi)) * gm / (f_T - f) + complex(math.cos(phi), -math.sin(phi)) * gp / (f_T + f)
    return abs(z) / (4.0 * math.pi)


def points(ns: int, L: float) -> list[dict]:
    fT, phT = end_quantities(ns, L, False)
    fM, phM = end_quantities(ns, L, True)
    out = []
    for j in range(2, 6):
        for k in range(1, min(j, 5)):
            fstar = fT * k / j
            if not (FLAT[0] + 5.0 <= fstar <= FLAT[1] - 5.0):   # 5 Hz margin; the run selects by the grid rule
                continue
            fstar_m = fM * k / j
            e_ns = e_mag(fstar, fT, phT)
            e_mid = e_mag(fstar_m, fM, phM)
            e_disc = e_mag(fstar_m, fM, phM, discrete=True)
            out.append({"k": k, "j": j, "f_star_hz": fstar, "D_mid_over_ns": e_mid / e_ns,
                        "G_disc_over_mid": e_disc / e_mid})
    return out


def main() -> None:
    configs = []
    for f2, f1l in G1:
        L = f1l / F1
        n = ns0(f2, f1l)
        configs.append({"group": "G1", "f2": f2, "f1L": f1l, "ns": n, "points": points(n, L)})
    for f2, f1l in G2:
        L = f1l / F1
        for m in G2_M:
            n = ns0(f2, f1l) + m
            configs.append({"group": "G2", "f2": f2, "f1L": f1l, "m": m, "ns": n, "points": points(n, L)})
    for f2, f1l, fa, r in G3:
        L = f1l / F1
        n = ns0(f2, f1l)
        configs.append({"group": "G3", "f2": f2, "f1L": f1l, "fade_from_hz": fa, "depth": r, "ns": n,
                        "points": points(n, L)})
    allp = [p for c in configs for p in c["points"]]
    disc = [p for p in allp if abs(math.log(p["D_mid_over_ns"])) >= math.log(1.25)]
    g = [p["G_disc_over_mid"] for p in allp]
    scans = {}
    for f2, f1l in G2:
        fam = [c for c in configs if c["group"] == "G2" and c["f2"] == f2]
        per = {}
        for c in fam:
            for p in c["points"]:
                per.setdefault(f"{p['k']},{p['j']}", []).append(p["D_mid_over_ns"])
        scans[f"{f2:.0f}_{f1l:.0f}"] = {kj: {"min": min(v), "max": max(v), "spread": max(v) / min(v)}
                                        for kj, v in per.items()}
    payload = {"claim": "design quantities for V1b-R1 (analytic; no measured value)",
               "flat_band_hz_analytic": FLAT, "configs": configs, "n_points": len(allp),
               "n_discriminating_points_abs_ln_D_ge_ln_1.25": len(disc),
               "D_range": [min(p["D_mid_over_ns"] for p in allp), max(p["D_mid_over_ns"] for p in allp)],
               "G_range": [min(g), max(g)], "G2_scan_spread_of_D": scans}
    path = C.write_result("round4_v1b_r1_design", payload)
    print(f"points {len(allp)}, discriminating {len(disc)}, D range {payload['D_range']}, G range {payload['G_range']}")
    for k, v in scans.items():
        print(" ", k, {kj: round(x["spread"], 3) for kj, x in v.items()})
    for c in configs:
        print(f"  {c['group']} f2 {c['f2']:.0f} f1L {c['f1L']:.0f} m {c.get('m', '-')} ns {c['ns']}: " + "; ".join(
            f"({p['k']},{p['j']}) D {p['D_mid_over_ns']:.3f} G {p['G_disc_over_mid']:.4f}" for p in c["points"]))
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
