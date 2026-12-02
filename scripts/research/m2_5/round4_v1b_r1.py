#!/usr/bin/env python3
"""M2.5 round 4: pre-registered check V1b-R1 (half-sample end time) and competing explanation K1.

Runs the experiment pre-registered in ``results/research/m2_5/round4_v1b_r1_preregistration.md`` (commit
PREREG_COMMIT, made before this script existed) and applies its decision rules unchanged. V1b (round 3) stays FAILED
in every outcome; its files are checked byte-identical before and after the run.

The deconvolution re-implements ``round3_sweep_limits.Sweep`` (same operation order) with two additions: an ns
override (G2 end-phase scans) and a partial end-fade depth r (G3). The reproduction gate R0 compares it with every
round-3 S1 row. Deterministic (no seed). ``dsp_lab.analysis`` is not imported.

  official run (clean committed tree required):
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round4_v1b_r1.py
  development (round-3 configurations of R0 only; nothing round-4 is computed; no result file):
    ... round4_v1b_r1.py --r0-only
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402  (pins thread counts before NumPy)

import numpy as np  # noqa: E402

PREREG_COMMIT = "5e490bbef3a3d70548bbcd7d1b10fe18d0dfa2f3"
PREREG_PATH = "results/research/m2_5/round4_v1b_r1_preregistration.md"
FROZEN = {"scripts/research/m2_5/round3_sweep_limits.py":
          "ea9ccf47a1e441e649a70e893d3849baf5011d9635b2adb3be2b228d3cb3d4a3",
          "results/research/m2_5/round3_sweep_limits.json":
          "12b7a1b0cb76229a05d899512bf920d50e90cadc04f21e4f9ccba59b5d8b7012",
          "scripts/research/m2_5/round2_sweep_k2.py":
          "d7b4e84257324cd100f09bc908b92cfea15064d77813d4a6f26927dc2a8a682d",
          "results/research/m2_5/round2_sweep_k2.json":
          "334c301087602b649f8278445964bff28eea2e4c3f0e8b47a0cd7db055409430"}

FS = 48000.0
F1 = 40.0
BAND = (160.0, 3200.0)
TOL = 1.10            # V1b-R1 tolerance factor
V1B_FACTOR = 1.5      # V1b's own factor (refutation bound; descriptive V1b rule on new points)
K1_SUPPORT, K1_REFUTE = 1.10, 1.25
S_MAX = 1.05

R3_CONFIGS = {"f1L17_f2_4k": dict(), "f1L17_f2_5k": dict(f2=5000.0, band=(160.0, 3200.0)),
              "f1L17_f2_6k": dict(f2=6000.0, band=(160.0, 3200.0)), "f1L9_f2_4k": dict(f1L=9.0),
              "f1L34_f2_4k": dict(f1L=34.0), "f1L17_f2_4k_hi2400": dict(band=(160.0, 2400.0))}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=C.ROOT, capture_output=True, text=True, check=True).stdout


def check_preregistration() -> dict:
    committed = subprocess.run(["git", "show", f"{PREREG_COMMIT}:{PREREG_PATH}"], cwd=C.ROOT, capture_output=True,
                               check=True).stdout
    current = (C.ROOT / PREREG_PATH).read_bytes()
    if committed != current:
        raise SystemExit("pre-registration file differs from its committed version; refusing to run")
    return {"commit": PREREG_COMMIT, "path": PREREG_PATH, "sha256": hashlib.sha256(current).hexdigest()}


def phase(t, f1, L):
    return 2.0 * math.pi * f1 * L * np.expm1(t / L)


class Sweep:
    """Re-implementation of ``round3_sweep_limits.Sweep`` (abrupt end, S1 path) with an ns override and a partial
    raised-cosine end fade to depth r. With ns=None and depth=None it is the round-3 S1 deconvolution."""

    def __init__(self, f1=F1, f2=4000.0, f1L=17.0, band=None, taper=0.15, fs=FS, nfft_mult=4, beta_factor=1e-12,
                 ns=None, fade_from_hz=None, depth=None):
        self.f1, self.f2, self.fs, self.taper = f1, f2, fs, taper
        self.L = f1L / f1
        L = self.L
        self.T = L * math.log(f2 / f1)
        self.ns0 = int(math.floor(self.T * fs))
        self.ns = self.ns0 if ns is None else int(ns)
        self.t = np.arange(self.ns) / fs
        self.phi = phase(self.t, f1, L)
        env = np.ones(self.ns)
        self.depth = 1.0
        if fade_from_hz is not None:
            r = float(depth)
            t_a = L * math.log(fade_from_hz / f1)
            z = np.clip((self.t - t_a) / (self.T - t_a), 0.0, 1.0)
            env = r + (1.0 - r) * (0.5 + 0.5 * np.cos(math.pi * z))
            self.depth = r
        self.env = env
        self.x = env * np.sin(self.phi)
        self.nfft = 1 << int(math.ceil(math.log2(nfft_mult * self.ns)))
        self.X = np.fft.rfft(self.x, self.nfft)
        self.f = np.arange(self.X.size) * fs / self.nfft
        lo, hi = band if band is not None else (4.0 * f1, 0.8 * f2)
        self.band = (lo, hi)
        w = np.zeros_like(self.f)
        inb = (self.f >= lo) & (self.f <= hi)
        z = (self.f[inb] - lo) / (hi - lo)
        w[inb] = np.where(z < taper, 0.5 - 0.5 * np.cos(math.pi * z / taper),
                          np.where(z > 1 - taper, 0.5 - 0.5 * np.cos(math.pi * (1 - z) / taper), 1.0))
        self.w = w
        self.beta = beta_factor * np.max(np.abs(self.X)) ** 2
        self.idx = np.nonzero(w)[0]
        self.p0 = 2.0 * np.sum(w) / self.nfft
        self.int_w = float(np.sum(w)) * fs / self.nfft

    def response(self, y, tau):
        Y = np.fft.rfft(y, self.nfft)
        Hb = (self.w * Y * np.conj(self.X) / (np.abs(self.X) ** 2 + self.beta))[self.idx]
        fb = self.f[self.idx]
        tau = np.atleast_1d(np.asarray(tau, dtype=np.float64))
        out = np.empty(tau.size, dtype=np.complex128)
        for s0 in range(0, tau.size, 64):
            out[s0:s0 + 64] = (2.0 / self.nfft) * (np.exp(2j * math.pi * np.outer(tau[s0:s0 + 64], fb)) @ Hb)
        return out / self.p0

    def tau(self, k):
        return -self.L * math.log(k)

    def component(self, j):
        return self.env ** j * np.sin(j * self.phi)

    def wf(self, f):
        return float(np.interp(f, self.f, self.w))

    def xs(self, f):
        return 0.5 * math.sqrt(self.L / f)

    def end(self, half: bool):
        t_end = (self.ns - 0.5) / self.fs if half else self.ns / self.fs
        return self.f1 * math.exp(t_end / self.L), 2.0 * math.pi * self.f1 * self.L * math.expm1(t_end / self.L)

    def p_model(self, k, j, half: bool, discrete: bool = False):
        f_T, phi_T = self.end(half)
        fs_ = f_T * k / j
        gm = gp = 1.0
        if discrete:
            xm, xp = math.pi * (f_T - fs_) / self.fs, math.pi * (f_T + fs_) / self.fs
            gm, gp = xm / math.sin(xm), xp / math.sin(xp)
        e = abs(complex(math.cos(phi_T), math.sin(phi_T)) * gm / (f_T - fs_)
                + complex(math.cos(phi_T), -math.sin(phi_T)) * gp / (f_T + fs_)) / (4.0 * math.pi)
        return self.depth * self.wf(fs_) * e / self.xs(fs_) * math.sqrt(fs_ / self.L) / self.int_w

    def b_hend(self, k, j):
        f_T, _ = self.end(False)
        return self.wf(f_T * k / j) * j * k / (math.pi * self.L * (j * j - k * k) * self.int_w)

    def rows(self, label: str) -> list[dict]:
        out = []
        f_T, _ = self.end(False)
        for j in range(2, 6):
            ks = list(range(1, min(j, 5)))
            h = self.response(self.component(j), [self.tau(k) for k in ks])
            for k, v in zip(ks, h):
                fs_ = f_T * k / j
                out.append({"config": label, "k": k, "j": j, "f_star_hz": fs_, "weight": self.wf(fs_),
                            "measured": abs(v), "P_ns": self.p_model(k, j, False),
                            "P_mid": self.p_model(k, j, True), "P_disc": self.p_model(k, j, True, True),
                            "B": self.depth * self.b_hend(k, j)})
        return out


def r0_gate() -> dict:
    ref = json.loads((C.ROOT / "results/research/m2_5/round3_sweep_limits.json").read_text())["S1_hend_leakage"]["rows"]
    mine = []
    for name, kw in R3_CONFIGS.items():
        mine += Sweep(**kw).rows(name)
    pairs = {"measured": "measured", "P": "P_ns", "P_midpoint_post_hoc": "P_mid", "B": "B", "f_star_hz": "f_star_hz",
             "weight": "weight"}
    worst = {}
    for a, b in zip(ref, mine):
        assert (a["config"], a["k"], a["j"]) == (b["config"], b["k"], b["j"])
        for ka, kb in pairs.items():
            d = abs(a[ka] - b[kb]) / abs(a[ka]) if a[ka] != 0 else abs(b[kb])
            worst[ka] = max(worst.get(ka, 0.0), d)
    flat_ref = sum(1 for r in ref if r["weight"] == 1.0)
    flat_mine = sum(1 for r in mine if r["weight"] == 1.0)
    same_sel = [(r["config"], r["k"], r["j"]) for r in ref if r["weight"] == 1.0] == \
               [(r["config"], r["k"], r["j"]) for r in mine if r["weight"] == 1.0]
    ok = len(ref) == len(mine) and all(v <= 1e-12 for v in worst.values()) and same_sel and flat_ref == 40
    return {"rows_compared": len(ref), "max_relative_difference": worst, "flat_points_round3": flat_ref,
            "flat_points_reimplementation": flat_mine, "same_selection": same_sel, "passed": ok}


def conditions():
    out = []
    for f2 in (4500.0, 5500.0, 7000.0, 8000.0):
        for f1l in (13.0, 25.0):
            out.append(("G1", f"G1_f2_{f2:.0f}_f1L{f1l:.0f}", dict(f2=f2, f1L=f1l, band=BAND), {}))
    for f2, f1l in ((6500.0, 21.0), (7500.0, 15.0)):
        ns0 = int(math.floor((f1l / F1) * math.log(f2 / F1) * FS))
        for m in range(8):
            out.append(("G2", f"G2_f2_{f2:.0f}_f1L{f1l:.0f}_m{m}", dict(f2=f2, f1L=f1l, band=BAND, ns=ns0 + m),
                        {"family": f"{f2:.0f}_{f1l:.0f}", "m": m}))
    for r in (0.5, 0.25):
        out.append(("G3", f"G3_f2_5500_f1L13_fade4000_r{r}", dict(f2=5500.0, f1L=13.0, band=BAND,
                                                                    fade_from_hz=4000.0, depth=r), {"depth": r}))
    return out


def main() -> None:
    r0_only = "--r0-only" in sys.argv[1:]
    prereg = check_preregistration()
    before = {p: sha256(C.ROOT / p) for p in FROZEN}
    if before != FROZEN:
        raise SystemExit(f"frozen round-2/round-3 files changed: {before}")
    r0 = r0_gate()
    print(f"R0 reproduction gate: {r0}")
    if r0_only:
        print("--r0-only: round-3 configurations only; no round-4 condition computed; no result file written")
        return
    if git("status", "--porcelain").strip():
        raise SystemExit("worktree is dirty; the official run requires a clean committed tree")
    if not r0["passed"]:
        raise SystemExit("R0 failed: implementation error (pre-registration section 0)")

    pts = []
    for group, label, kw, extra in conditions():
        S = Sweep(**kw)
        for r in S.rows(label):
            if r["weight"] != 1.0:
                continue
            r.update({"group": group, **extra, "ns": S.ns,
                      "rho_ns": r["measured"] / r["P_ns"], "rho_mid": r["measured"] / r["P_mid"],
                      "rho_disc": r["measured"] / r["P_disc"]})
            pts.append(r)

    # V1b-R1 (H-mid)
    within = [r for r in pts if 1 / TOL <= r["rho_mid"] <= TOL]
    outside_15 = [r for r in pts if not (1 / V1B_FACTOR <= r["rho_mid"] <= V1B_FACTOR)]
    frac_out = 1 - len(within) / len(pts)
    if len(within) == len(pts):
        v1b_r1 = "ESTABLISHED"
    elif outside_15 or frac_out > 0.10:
        v1b_r1 = "REFUTED"
    else:
        v1b_r1 = "NOT ESTABLISHED"

    # K1 (competitor)
    k1_spreads = {}
    for fam in ("6500_21", "7500_15"):
        members = [r for r in pts if r["group"] == "G2" and r["family"] == fam]
        kjs = {(r["k"], r["j"]) for r in members}
        for kj in sorted(kjs):
            vals = [r["rho_ns"] for r in members if (r["k"], r["j"]) == kj]
            if len(vals) == 8:
                k1_spreads[f"{fam} ({kj[0]},{kj[1]})"] = max(vals) / min(vals)
    if all(s <= K1_SUPPORT for s in k1_spreads.values()):
        k1 = "SUPPORTED"
    elif all(s > K1_REFUTE for s in k1_spreads.values()):
        k1 = "REFUTED"
    else:
        k1 = "INCONCLUSIVE"

    # S (secondary refinement)
    med_mid = statistics.median(abs(math.log(r["rho_mid"])) for r in pts)
    med_disc = statistics.median(abs(math.log(r["rho_disc"])) for r in pts)
    max_disc = max(abs(math.log(r["rho_disc"])) for r in pts)
    s_out = "SUPPORTED" if (med_disc < med_mid and max_disc <= math.log(S_MAX)) else "NOT SUPPORTED"

    cq = "may be PROPOSED for adoption" if (v1b_r1 == "ESTABLISHED" and k1 == "REFUTED") else "may NOT be proposed"

    def rng(sel, key):
        v = [r[key] for r in sel]
        return [min(v), max(v)] if v else None

    groups = {g: {"points": sum(1 for r in pts if r["group"] == g),
                  "rho_ns": rng([r for r in pts if r["group"] == g], "rho_ns"),
                  "rho_mid": rng([r for r in pts if r["group"] == g], "rho_mid"),
                  "rho_disc": rng([r for r in pts if r["group"] == g], "rho_disc")} for g in ("G1", "G2", "G3")}
    by_config = {}
    for r in pts:
        by_config.setdefault(r["config"], []).append(r["rho_mid"])
    descriptive_v1b_rule = {"points_outside_factor_1.5_with_P_ns":
                            sum(1 for r in pts if not (1 / V1B_FACTOR <= r["rho_ns"] <= V1B_FACTOR)),
                            "points": len(pts)}
    after = {p: sha256(C.ROOT / p) for p in FROZEN}
    payload = {
        "claim": "pre-registered V1b-R1 (half-sample end time) and competitor K1 on new conditions; V1b stays FAILED",
        "preregistration": prereg, "frozen_files_sha256_before": before, "frozen_files_sha256_after": after,
        "frozen_files_unchanged": before == after == FROZEN, "R0": r0, "points": pts, "n_points": len(pts),
        "V1b_R1": {"outcome": v1b_r1, "tolerance_factor": TOL, "points_within_tolerance": len(within),
                   "points_outside_factor_1.5": len(outside_15), "fraction_outside_tolerance": frac_out,
                   "rho_mid_range": rng(pts, "rho_mid")},
        "K1": {"outcome": k1, "spreads_of_rho_ns": k1_spreads, "support_if_all_le": K1_SUPPORT,
               "refute_if_all_gt": K1_REFUTE},
        "S_discrete_refinement": {"outcome": s_out, "median_abs_ln_rho_mid": med_mid,
                                  "median_abs_ln_rho_disc": med_disc, "max_abs_ln_rho_disc": max_disc,
                                  "rho_disc_range": rng(pts, "rho_disc")},
        "CQ_R3_5": cq, "V1b_round3": "FAILED (unchanged)",
        "descriptive": {"groups": groups, "original_V1b_rule_on_new_points": descriptive_v1b_rule,
                        "rho_mid_range_by_config": {k: [min(v), max(v)] for k, v in by_config.items()}},
        "run_history": ["run 1: official run on a clean committed tree (this file)"],
    }
    path = C.write_result("round4_v1b_r1", payload)
    print(f"points {len(pts)}; V1b-R1 {v1b_r1} (rho_mid {payload['V1b_R1']['rho_mid_range']}); K1 {k1} "
          f"(spreads {min(k1_spreads.values()):.3f}-{max(k1_spreads.values()):.3f}); S {s_out} "
          f"(median |ln| mid {med_mid:.4f}, disc {med_disc:.4f}, max disc {max_disc:.4f}); CQ-R3-5 {cq}")
    for g, v in groups.items():
        print(f"  {g}: {v}")
    print(f"  descriptive original V1b rule on new points: {descriptive_v1b_rule}")
    print(f"  frozen files unchanged: {payload['frozen_files_unchanged']}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
