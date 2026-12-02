#!/usr/bin/env python3
"""M2.5 round 3: cause of the failed round-2 criterion C2 (pre-registered experiment).

Round-2 C2 failed on one cell: the cosine-type order-4 self-response of the synchronised exponential sweep was 1.25e-6
against a 1e-6 threshold. That criterion stays failed; its files are not touched. This script runs the experiment
pre-registered in ``results/research/m2_5/round3_c2_preregistration.md`` (commit PREREG_COMMIT, made before this script
existed) and applies the decision rules written there, unchanged:

  H1  first-order echo of the isolated component's onset truncation, stationary at tau_4 at the onset frequency
      f_on = 4 f1 = 160 Hz, which is the lower band edge;
  H2  second-order echo of the cosine-type onset step through the stimulus end-truncation term (ON x END), stationary
      at f** = f1 exp((T_e + t_s - tau_k)/(2L)) (800 Hz for k = 4), level pred2 (stationary phase);
  H3  discretisation (alternative);  H4  FFT length or regularisation (alternative).

The deconvolution re-implements ``round2_sweep_k2.Deconvolver`` with its operation order (checked by the reproduction
gate R0) and adds: front padding (to start a component before the stimulus), a stimulus-only end fade, onset-step
cancellation, half-jump and trapezoid sample conventions, and other sample rates. It is deterministic (no seed).
``dsp_lab.analysis`` is not imported.

  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/research/m2_5/round3_c2.py
"""
from __future__ import annotations

import hashlib
import math
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402  (pins thread counts before NumPy)

import numpy as np  # noqa: E402

PREREG_COMMIT = "4a8a25a09e70a6a6f37cca05ffca437fe7592dc7"
PREREG_PATH = "results/research/m2_5/round3_c2_preregistration.md"
ROUND2_COS4 = 1.2520991970414404e-06      # round2_sweep_k2.json, E1 cos_components[3][3]
ROUND2_SIN4 = 6.610064904287698e-07       # round2_sweep_k2.json, E1 sin_components[3][3]
ROUND2_FILES = {"scripts/research/m2_5/round2_sweep_k2.py":
                "d7b4e84257324cd100f09bc908b92cfea15064d77813d4a6f26927dc2a8a682d",
                "results/research/m2_5/round2_sweep_k2.json":
                "334c301087602b649f8278445964bff28eea2e4c3f0e8b47a0cd7db055409430"}

F1, F2 = 40.0, 4000.0
L_SYNC = 17.0 / F1
PAD = 16384
NFFT48 = 524288
TAU_D = 0.010


def phase(t, f1, L):
    return 2.0 * math.pi * f1 * L * np.expm1(t / L)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_preregistration() -> dict:
    """Refuse to run unless the pre-registration file equals its committed version at PREREG_COMMIT."""
    committed = subprocess.run(["git", "show", f"{PREREG_COMMIT}:{PREREG_PATH}"], cwd=C.ROOT, capture_output=True,
                               check=True).stdout
    current = (C.ROOT / PREREG_PATH).read_bytes()
    if committed != current:
        raise SystemExit("pre-registration file differs from its committed version; refusing to run")
    return {"commit": PREREG_COMMIT, "path": PREREG_PATH, "sha256": hashlib.sha256(current).hexdigest()}


@dataclass(frozen=True)
class Cfg:
    name: str
    fs: float = 48000.0
    ns: int | None = None              # default floor(T fs), the round-2 rule
    nfft: int | None = None            # default 1 << ceil(log2(4 ns)), the round-2 rule
    beta_factor: float = 1e-12
    pad: int = 0                       # zeros before n = 0 (time origin stays at the stimulus start)
    onset_index: int = 0               # n_s <= 0: first sample of the component (extension when < 0)
    fade_stimulus: bool = False        # raised-cosine stimulus fade above 3.4 kHz (round-2 E3 formula), stimulus only
    step_cancel_tau: float | None = None
    half_first: bool = False           # C14 half-jump onset sample of the component
    trapezoid: bool = False            # first component sample and last samples of stimulus and component halved
    band: tuple = (4.0 * F1, 0.8 * F2)
    taper: float = 0.15


class Deconvolver:
    """Round-2 deconvolution (regularised spectral division in a raised-cosine-tapered band; analytic one-sided
    response normalised to the unit pulse peak p0), generalised by Cfg."""

    def __init__(self, cfg: Cfg, f1=F1, f2=F2, L=L_SYNC):
        self.cfg, self.f1, self.f2, self.L = cfg, f1, f2, L
        fs = cfg.fs
        self.T = L * math.log(f2 / f1)
        self.ns = int(math.floor(self.T * fs)) if cfg.ns is None else int(cfg.ns)
        self.n = np.arange(-cfg.pad, self.ns)
        self.t = self.n / fs
        self.phi = phase(self.t, f1, L)
        live = self.n >= 0
        x = np.where(live, np.sin(self.phi), 0.0)
        if cfg.fade_stimulus:
            t_a = L * math.log(3400.0 / f1)
            z = np.clip((self.t - t_a) / (self.T - t_a), 0.0, 1.0)
            x = np.where(live, (0.5 + 0.5 * np.cos(math.pi * z)) * x, 0.0)
        if cfg.trapezoid:
            x[-1] *= 0.5
        self.x = x
        self.nfft = (1 << int(math.ceil(math.log2(4 * self.ns)))) if cfg.nfft is None else int(cfg.nfft)
        if self.nfft < self.x.size:
            raise ValueError("nfft shorter than the record")
        self.X = np.fft.rfft(self.x, self.nfft)
        self.f = np.arange(self.X.size) * fs / self.nfft
        lo, hi = cfg.band
        taper = cfg.taper
        w = np.zeros_like(self.f)
        inb = (self.f >= lo) & (self.f <= hi)
        z = (self.f[inb] - lo) / (hi - lo)
        w[inb] = np.where(z < taper, 0.5 - 0.5 * np.cos(math.pi * z / taper),
                          np.where(z > 1 - taper, 0.5 - 0.5 * np.cos(math.pi * (1 - z) / taper), 1.0))
        self.w = w
        self.beta = cfg.beta_factor * np.max(np.abs(self.X)) ** 2
        self.idx = np.nonzero(w)[0]
        self.p0 = 2.0 * np.sum(w) / self.nfft

    def component(self, kind: str, order: int):
        """Isolated unit component cos(j phi) or sin(j phi) from n = onset_index on (zero before), with the
        configuration's onset and end conventions. Returns (y, onset_value_before_conventions)."""
        cfg = self.cfg
        i_s = cfg.pad + cfg.onset_index
        if i_s < 0:
            raise ValueError("onset before the padded record")
        fn = np.cos if kind == "cos" else np.sin
        y = np.zeros(self.n.size)
        y[i_s:] = fn(order * self.phi[i_s:])
        v = float(y[i_s])
        if cfg.step_cancel_tau is not None:
            y[i_s:] = y[i_s:] - v * np.exp(-(self.t[i_s:] - self.t[i_s]) / cfg.step_cancel_tau)
        if cfg.half_first or cfg.trapezoid:
            y[i_s] *= 0.5
        if cfg.trapezoid:
            y[-1] *= 0.5
        return y, v

    def H(self, y):
        Y = np.fft.rfft(y, self.nfft)
        return self.w * Y * np.conj(self.X) / (np.abs(self.X) ** 2 + self.beta)

    def response(self, y, tau):
        Hb, fb = self.H(y)[self.idx], self.f[self.idx]
        tau = np.atleast_1d(np.asarray(tau, dtype=np.float64))
        out = np.empty(tau.size, dtype=np.complex128)
        for s0 in range(0, tau.size, 64):
            out[s0:s0 + 64] = (2.0 / self.nfft) * (np.exp(2j * math.pi * np.outer(tau[s0:s0 + 64], fb)) @ Hb)
        return out / self.p0

    def taus(self, K=5):
        return np.array([-self.L * math.log(k) for k in range(1, K + 1)])

    def unit(self, kind: str, order: int) -> complex:
        theta = 2.0 * math.pi * self.f1 * self.L * (order - 1)
        return complex(math.cos(-theta), math.sin(-theta)) * (1.0 if kind == "sin" else 1j)

    def self_error(self, kind: str, order: int = 4):
        """Complex error h(tau_order) - u of the isolated unit component (evaluated with all five tau_k, as E1)."""
        y, v = self.component(kind, order)
        resp = self.response(y, self.taus())
        return complex(resp[order - 1] - self.unit(kind, order)), v

    def matrix(self, K=5):
        """E1-type matrix |h_j(tau_k) - delta_jk u_j| for both types, and the DC rectangle (descriptive)."""
        out = {}
        for kind in ("sin", "cos"):
            M = np.zeros((K, K))
            for j in range(1, K + 1):
                y, _ = self.component(kind, j)
                v = self.response(y, self.taus(K))
                for k in range(1, K + 1):
                    M[k - 1, j - 1] = abs(v[k - 1] - (self.unit(kind, j) if k == j else 0.0))
            out[kind] = M
        rect = np.where(self.n >= 0, 1.0, 0.0)
        out["dc_rectangle"] = np.abs(self.response(rect, self.taus(K)))
        return out

    def pred2(self, onset_time_s: float, onset_value: float, order: int = 4) -> dict:
        """Pre-registered stationary-phase level of the ON x END echo at tau_order (cosine type, onset phase 0)."""
        L, f1 = self.L, self.f1
        T_e = self.ns / self.cfg.fs
        f_T = f1 * math.exp(T_e / L)
        phi_T = 2.0 * math.pi * f1 * L * math.expm1(T_e / L)
        tau = -L * math.log(order)
        f_on = order * f1 * math.exp(onset_time_s / L)
        fss = f1 * math.exp((T_e + onset_time_s - tau) / (2.0 * L))
        t_on = abs(onset_value) / (4.0 * math.pi) * abs(1.0 / (fss - f_on) + 1.0 / (fss + f_on))
        e_end = abs(complex(math.cos(phi_T), math.sin(phi_T)) / (f_T - fss)
                    + complex(math.cos(phi_T), -math.sin(phi_T)) / (f_T + fss)) / (4.0 * math.pi)
        xs = 0.5 * math.sqrt(L / fss)
        w = float(np.interp(fss, self.f, self.w))
        integral_w = float(np.sum(self.w)) * self.cfg.fs / self.nfft
        level = w * t_on * e_end / xs ** 2 * math.sqrt(fss / (2.0 * L)) / integral_w
        return {"f_double_star_hz": fss, "f_on_hz": f_on, "onset_value": onset_value, "f_T_hz": f_T,
                "phi_T_rad": phi_T, "weight": w, "T_on": t_on, "E_end": e_end, "X_s": xs,
                "integral_w_hz": integral_w, "pred2": level}


def main() -> None:
    before = {p: sha256(C.ROOT / p) for p in ROUND2_FILES}
    prereg = check_preregistration()

    n_120 = -int(round(L_SYNC * math.log(4.0 / 3.0) * 48000.0))
    n_80 = -int(round(L_SYNC * math.log(2.0) * 48000.0))
    base = Cfg("G0")
    cfgs = {
        "G0": base,
        "G0p": replace(base, name="G0p", pad=PAD, nfft=NFFT48),
        "G1": replace(base, name="G1", pad=PAD, nfft=NFFT48, onset_index=n_120),
        "G1b": replace(base, name="G1b", pad=PAD, nfft=NFFT48, onset_index=n_80),
        "G2": replace(base, name="G2", fade_stimulus=True),
        "G3": replace(base, name="G3", pad=PAD, nfft=NFFT48, onset_index=n_120, fade_stimulus=True),
        "G4": replace(base, name="G4", pad=PAD, nfft=NFFT48, onset_index=n_120, step_cancel_tau=TAU_D),
        "G4b": replace(base, name="G4b", step_cancel_tau=TAU_D),
        "G5": replace(base, name="G5", half_first=True),
        "G6a": replace(base, name="G6a", trapezoid=True, ns=93945, nfft=NFFT48),
        "G6b": replace(base, name="G6b", fs=96000.0, trapezoid=True, ns=187889, nfft=2 * NFFT48),
        "G7": replace(base, name="G7", nfft=2 * NFFT48),
        "G8": replace(base, name="G8", beta_factor=1e-15),
        "G9": replace(base, name="G9", beta_factor=1e-9),
    }
    decs, errs, onsets = {}, {}, {}
    for name, cfg in cfgs.items():
        D = Deconvolver(cfg)
        decs[name] = D
        errs[name] = {}
        for kind in ("cos", "sin"):
            e, v = D.self_error(kind)
            errs[name][kind] = e
            onsets.setdefault(name, {})[kind] = v
    mag = {n: {k: abs(e) for k, e in d.items()} for n, d in errs.items()}

    # ------------------------------------------------------------------------------------------- models (pred2)
    pred = {"G0": decs["G0"].pred2(0.0, onsets["G0"]["cos"]),
            "G1": decs["G1"].pred2(n_120 / 48000.0, onsets["G1"]["cos"])}

    # ------------------------------------------------------------------------------------------ decision rules
    def ratio(a, b, kind):        # |e(a)|/|e(b)|
        return mag[a][kind] / mag[b][kind]

    def within(r, c):             # changes by a factor < c
        return 1.0 / c < r < c

    r0 = {"cos_abs_diff_vs_round2": abs(mag["G0"]["cos"] - ROUND2_COS4),
          "sin_abs_diff_vs_round2": abs(mag["G0"]["sin"] - ROUND2_SIN4),
          "padding_control_cos_abs_diff": abs(mag["G0p"]["cos"] - mag["G0"]["cos"]),
          "padding_control_sin_abs_diff": abs(mag["G0p"]["sin"] - mag["G0"]["sin"])}
    r0["passed"] = all(v <= 1e-12 for v in r0.values())

    h1_red = {"G0_to_G1_sin": ratio("G0", "G1", "sin"), "G0_to_G1b_sin": ratio("G0", "G1b", "sin")}
    h1 = ("established" if all(v >= 3.0 for v in h1_red.values()) else
          "refuted" if all(within(v, 1.25) for v in h1_red.values()) else "open")

    d_g0 = abs(errs["G0"]["cos"] - errs["G2"]["cos"])
    d_g1 = abs(errs["G1"]["cos"] - errs["G3"]["cos"])
    h2_in = {"a_G1_to_G3_cos": ratio("G1", "G3", "cos"), "b_G1_to_G4_cos": ratio("G1", "G4", "cos"),
             "c_change_G0_G2_over_pred2_G0": d_g0 / pred["G0"]["pred2"],
             "c_change_G1_G3_over_pred2_G1": d_g1 / pred["G1"]["pred2"],
             "change_G0_G2_abs": d_g0, "change_G1_G3_abs": d_g1}
    h2_a, h2_b = h2_in["a_G1_to_G3_cos"] >= 3.0, h2_in["b_G1_to_G4_cos"] >= 3.0
    h2_c = all(1 / 1.5 <= h2_in[k] <= 1.5 for k in ("c_change_G0_G2_over_pred2_G0", "c_change_G1_G3_over_pred2_G1"))
    h2 = ("established" if (h2_a and h2_b and h2_c) else
          "refuted" if (within(h2_in["a_G1_to_G3_cos"], 1.25) and within(h2_in["b_G1_to_G4_cos"], 1.25)) else "open")

    h3_in = {"G5_over_G0_cos": mag["G5"]["cos"] / mag["G0"]["cos"],
             "G6b_over_G6a_cos": mag["G6b"]["cos"] / mag["G6a"]["cos"]}
    h3 = ("refuted" if all(within(v, 1.15) for v in h3_in.values()) else
          "established" if any(v >= 2.0 or v <= 0.5 for v in h3_in.values()) else "open")

    h4_in = {f"{g}_over_G0_cos": mag[g]["cos"] / mag["G0"]["cos"] for g in ("G7", "G8", "G9")}
    h4 = ("refuted" if all(within(v, 1.10) for v in h4_in.values()) else
          "established" if any(v >= 2.0 or v <= 0.5 for v in h4_in.values()) else "open")

    residual = {"G3_cos": mag["G3"]["cos"], "G4_cos": mag["G4"]["cos"]}
    residual_ok = all(v <= 2.5e-7 for v in residual.values())
    if not r0["passed"]:
        cell, hyp = "NOT EVALUATED (reproduction gate R0 failed: implementation error)", None
    else:
        hyp = {"H1": h1, "H2": h2, "H3": h3, "H4": h4}
        ok = h1 == "established" and h2 == "established" and h3 == "refuted" and h4 == "refuted" and residual_ok
        cell = "ESTABLISHED" if ok else "NOT ESTABLISHED"

    # -------------------------------------------------------------------------------------- descriptive outputs
    attribution = {"total_e_G0": errs["G0"]["cos"],
                   "onset_extension_part_e_G0_minus_e_G1": errs["G0"]["cos"] - errs["G1"]["cos"],
                   "end_fade_part_e_G1_minus_e_G3": errs["G1"]["cos"] - errs["G3"]["cos"],
                   "residual_e_G3": errs["G3"]["cos"]}
    mats = {name: decs[name].matrix() for name in ("G0", "G2")}
    configs_out = {}
    for name, D in decs.items():
        cfg = D.cfg
        configs_out[name] = {"fs_hz": cfg.fs, "ns": D.ns, "nfft": D.nfft, "pad": cfg.pad,
                             "onset_index": cfg.onset_index, "onset_time_s": cfg.onset_index / cfg.fs,
                             "onset_frequency_order4_hz": 4 * F1 * math.exp(cfg.onset_index / cfg.fs / L_SYNC),
                             "onset_value": onsets[name], "fade_stimulus": cfg.fade_stimulus,
                             "step_cancel_tau_s": cfg.step_cancel_tau, "half_first": cfg.half_first,
                             "trapezoid": cfg.trapezoid, "beta_factor": cfg.beta_factor, "band_hz": list(cfg.band),
                             "error_cos": errs[name]["cos"], "error_sin": errs[name]["sin"],
                             "abs_error_cos": mag[name]["cos"], "abs_error_sin": mag[name]["sin"]}
    after = {p: sha256(C.ROOT / p) for p in ROUND2_FILES}
    run_history = [
        "run 1: the outcome recorded in this file (no earlier run of this script)",
    ]
    payload = {
        "claim": "cause of the failed round-2 C2 cell (cosine-type order-4 self-response 1.25e-6 > 1e-6); round-2 C2 "
                 "stays failed",
        "preregistration": prereg,
        "round2_files_sha256_before": before, "round2_files_sha256_after": after,
        "round2_files_unchanged": before == after == ROUND2_FILES,
        "parameters": {"f1_hz": F1, "f2_hz": F2, "L_s": L_SYNC, "f1_L": F1 * L_SYNC, "pad": PAD,
                       "onset_index_120hz": n_120, "onset_index_80hz": n_80, "step_cancel_tau_s": TAU_D,
                       "tau4_s": -L_SYNC * math.log(4.0)},
        "configurations": configs_out, "models_pred2": pred,
        "R0_reproduction": r0,
        "H1": {"inputs": h1_red, "rule": "established iff both sine-type reductions >= 3; refuted iff both within "
                                         "a factor 1.25; open otherwise", "outcome": h1},
        "H2": {"inputs": h2_in, "a": h2_a, "b": h2_b, "c": h2_c,
               "rule": "established iff (a) r(G1->G3) >= 3, (b) r(G1->G4) >= 3 and (c) both fade changes within "
                       "[1/1.5, 1.5] of pred2; refuted iff (a) and (b) within a factor 1.25; open otherwise",
               "outcome": h2},
        "H3": {"inputs": h3_in, "rule": "refuted iff both ratios within (1/1.15, 1.15); established iff either >= 2 "
                                        "or <= 1/2; open otherwise", "outcome": h3},
        "H4": {"inputs": h4_in, "rule": "refuted iff each within (1/1.10, 1.10); established iff any >= 2 or <= 1/2; "
                                        "open otherwise", "outcome": h4},
        "residuals": {"values": residual, "threshold": 2.5e-7, "passed": residual_ok},
        "hypotheses": hyp, "cell_cause": cell,
        "descriptive_not_decision": {"attribution_vectors_cos": attribution,
                                     "matrices_G0": mats["G0"], "matrices_G2_stimulus_end_fade": mats["G2"],
                                     "G4b_step_cancel_without_extension": {"cos": mag["G4b"]["cos"],
                                                                           "sin": mag["G4b"]["sin"]}},
        "run_history": run_history,
    }
    path = C.write_result("round3_c2", payload)

    print("Round 3: cause of the round-2 C2 cell (pre-registered,", PREREG_COMMIT[:7] + ")")
    print(f"  R0 reproduction: {r0}")
    for name in cfgs:
        print(f"  {name:4s} |e| cos {mag[name]['cos']:.3e}  sin {mag[name]['sin']:.3e}  "
              f"(onset value cos {onsets[name]['cos']:+.6f})")
    for k, v in pred.items():
        print(f"  pred2 {k}: f** {v['f_double_star_hz']:.1f} Hz, level {v['pred2']:.3e}")
    print(f"  H1 {h1}: {h1_red}")
    print(f"  H2 {h2}: {h2_in}")
    print(f"  H3 {h3}: {h3_in}")
    print(f"  H4 {h4}: {h4_in}")
    print(f"  residuals {residual} (<= 2.5e-7: {residual_ok})")
    print(f"  cell cause: {cell}")
    print(f"  round-2 files unchanged: {payload['round2_files_unchanged']}")
    print(f"  -> {path.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
