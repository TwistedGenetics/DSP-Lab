#!/usr/bin/env python3
"""Contract-level exposure of the model-accuracy mutations ignore_amplitude, ignore_delay and ignore_M.

Review document 13, section 4 (LIM-85). Classification-level fixtures did not expose these three mutations
(results/m2.2/cycle3/mutation_fixtures.json). This script tests them against the documented mathematical contract
of the measured-mismatch term and of the measurement kernel (docs/MEASUREMENT_MATHEMATICS.md, "Measured mismatch"
and "Kernel"). Every expected value is derived here, independently of the analyser:

  * the measurement kernel K = M W is rebuilt from the stimulus spectrum, the regularisation and the validity mask;
  * the derivative basis D_k(t) = d^k kappa_d(t) / dd^k is evaluated by direct cosine summation on the one-sided
    grid (no FFT), and checked against central finite differences of kappa_d;
  * the local mismatch e is rebuilt from the fixture's true response (device definition) minus the reported model,
    and projected on that basis by least squares; the Taylor moments sum_j b_j (d_j - d)^k / k! of the true
    arrivals about the modelled delay are a second, analytic check of magnitude and sign;
  * standard errors, detection, upper bounds and the shift envelopes Env_k follow the documented definitions.

The analyser's outputs used as INPUTS (not as expected values) are the modelled arrivals (a_i, d_i), the noise
profile sigma(t) and the detection quantile z: the contract is conditional on them.

Contract (documented rule of the threshold): theta(t) >= sum_i sum_k u_ik Env_k(t - d_i) outside the main lobe of
arrival i, for every arrival whose derivative expansion is valid. A mutation is EXPOSED at contract level when the
correct analyser satisfies the contract (within the statistical tolerance of the coefficients) and the mutant
violates it by a material amount: by at least ten noise-detection thresholds (10 z sigma(t)) and by at least 1 % of
the documented bound. Whether the violation also changes a classification is recorded, not claimed.

  PYTHONPATH=src python scripts/m2_2/mutation_contract.py --out results/m2.2/closure/mutation_contract.json
"""
from __future__ import annotations

import argparse
import dataclasses
import importlib.util
import json
import math
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse  # noqa: E402
from dsp_lab.analysis import secondary as S  # noqa: E402
from dsp_lab.analysis import transfer as T  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

_spec = importlib.util.spec_from_file_location("ds", ROOT / "scripts" / "m2_2" / "detection_statistics.py")
DS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(DS)

CFG = "7.0.0"
ORDERS = 4                      # derivative orders k = 0..3 (documented)
COEF_TOL_SE = 4.0               # statistical tolerance of a coefficient: 4 standard errors
TAYLOR_REL_TOL = 0.05           # truncation of the Taylor-moment check (orders >= 4 omitted)
MATERIAL_Z = 10.0               # material violation: >= 10 noise-detection thresholds ...
MATERIAL_REL = 0.01             # ... and >= 1 % of the documented bound
MODEL_ERROR_MATERIAL = 0.01     # ignore_M: relative model error of at least 1 %


# ----------------------------------------------------------------------------- independent expectations

def expected_kernel(est: T.TransferEstimate, beta: float) -> np.ndarray:
    """K = M W (Kirkeby-Nelson regularised inverse times the validity mask), one-sided grid."""
    p = np.abs(np.asarray(est.stimulus_spectrum)) ** 2
    pmax = float(np.max(p))
    W = np.zeros_like(p)
    pos = p > 0.0
    W[pos] = p[pos] / (p[pos] + beta * pmax)
    M = ((est.reasons == T.VALID) | (est.reasons == T.RESPONSE_NULL)).astype(np.float64)
    return M * W


def _grid(K: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    om = 2.0 * math.pi * np.arange(K.size) / n
    w = np.full(K.size, 2.0)
    w[0] = 1.0
    if n % 2 == 0:
        w[-1] = 1.0
    return om, w


def direct_basis(K: np.ndarray, n: int, d: float, t: np.ndarray, k: int) -> np.ndarray:
    """k-th derivative in d of kappa_d(t) = (1/n) sum_m w_m K_m cos(w_m (t - d)), by direct summation:
    d^k/dd^k cos(w (t - d)) = w^k cos(w (t - d) - k pi / 2)."""
    om, w = _grid(K, n)
    act = np.nonzero(K)[0]
    ph = np.outer(np.asarray(t, dtype=np.float64) - d, om[act]) - k * math.pi / 2.0
    return (np.cos(ph) * (w[act] * K[act] * om[act] ** k)).sum(axis=1) / n


def derivative_spectrum(K: np.ndarray, n: int, d: float, k: int) -> np.ndarray:
    """One-sided spectrum of D_k (irfft convention: the real Nyquist term K pi^k cos(pi d + k pi / 2))."""
    om, _w = _grid(K, n)
    S_ = K * (-1j * om) ** k * np.exp(-1j * om * d)
    if n % 2 == 0:
        S_[-1] = K[-1] * math.pi ** k * math.cos(math.pi * d + k * math.pi / 2.0)
    return S_


def shift_envelope(K: np.ndarray, n: int, k: int) -> np.ndarray:
    """Env_k: max over 9 sub-sample shifts s in [-1/2, 1/2] of |D_k at delay s|, dilated by one sample."""
    e = np.zeros(n)
    for s in np.linspace(-0.5, 0.5, 9):
        e = np.maximum(e, np.abs(np.fft.irfft(derivative_spectrum(K, n, float(s), k), n)))
    return np.maximum(np.maximum(e, np.roll(e, 1)), np.roll(e, -1))


def response_spectrum(K: np.ndarray, n: int, arrivals) -> np.ndarray:
    """K times the spectrum of sum_j b_j delta(t - d_j), Nyquist term real (cos(pi d))."""
    om, _w = _grid(K, n)
    H = np.zeros(K.size, dtype=np.complex128)
    for b, d in arrivals:
        s = np.exp(-1j * om * float(d))
        if n % 2 == 0:
            s[-1] = math.cos(math.pi * float(d))
        H += float(b) * s
    return K * H


def expected_mismatch(an: S.SecondaryPathAnalysis, K: np.ndarray, n: int, truth, i: int,
                      envs: list[np.ndarray]) -> dict:
    """Independent coefficients, standard errors, detection, bounds and the documented term of arrival i."""
    comps = an.components
    a, d = comps[i]
    mw = int(an.thresholds["mismatch_window_halfwidth_samples"])
    z = float(an.noise["z"])
    c = int(round(d))
    t = np.arange(c - mw, c + mw + 1)
    B = np.stack([direct_basis(K, n, d, t, k) for k in range(ORDERS)], axis=1)
    e = np.fft.irfft(response_spectrum(K, n, truth) - response_spectrum(K, n, comps), n)[t % n]
    for j, (aj, dj) in enumerate(comps):          # weaker modelled arrivals within the window are added back
        if j != i and abs(aj) <= abs(a) and abs(dj - d) <= mw:
            e = e + aj * direct_basis(K, n, dj, t, 0)
    coef = np.linalg.lstsq(B, e, rcond=None)[0]
    G = np.linalg.inv(B.T @ B)
    sw = float(np.max(an.noise_sigma[t % n]))
    se = sw * np.sqrt(np.diag(G))
    det = np.abs(coef) > z * se
    u = np.where(det, np.abs(coef) + z * se, 0.0)
    q = e - B @ coef
    dof = t.size - ORDERS
    valid = float(q @ q) <= sw * sw * (dof + z * math.sqrt(2.0 * dof))
    term = sum(u[k] * np.roll(envs[k], c % n) for k in range(ORDERS))
    tol = sum(COEF_TOL_SE * se[k] * np.roll(envs[k], c % n) for k in range(ORDERS))
    taylor = [sum(b * (dj - d) ** k for b, dj in truth if abs(dj - d) <= mw) / math.factorial(k)
              - (a if k == 0 else 0.0) for k in range(ORDERS)]
    return {"a": a, "d": d, "c": c, "t": t, "basis": B, "coef": coef, "se": se, "detected": det, "u": u,
            "valid": bool(valid), "term": term, "tol": tol, "taylor": taylor, "sigma_window": sw, "z": z}


def outside_own_lobe(an: S.SecondaryPathAnalysis, n: int, hw: int, c: int) -> np.ndarray:
    out = np.asarray(an.search, dtype=bool).copy()
    out[(c + np.arange(-hw, hw + 1)) % n] = False
    return out


# ----------------------------------------------------------------------------- ignore_amplitude / ignore_delay

AMP_DELAY_FIXTURES = {
    # composite arrival: two true arrivals one sample apart, modelled as one arrival at a fractional delay between
    # them; the sign of the delay error c_1 follows the side of the weaker arrival (positive and negative fraction)
    "composite +1 (5 kHz)": dict(f2=5000.0, taps=[(300, 0.4), (301, 0.2)], seed=31, sigma=1e-5),
    "composite -1 (5 kHz)": dict(f2=5000.0, taps=[(300, 0.4), (299, 0.2)], seed=31, sigma=1e-5),
    # compensation record (not an exposing fixture): at 2.5 kHz the other threshold terms dominate theta
    "composite +1 (2.5 kHz)": dict(f2=2500.0, taps=[(300, 0.4), (301, 0.2)], seed=31, sigma=1e-5),
    "composite -1 (2.5 kHz)": dict(f2=2500.0, taps=[(300, 0.4), (299, 0.2)], seed=31, sigma=1e-5),
}
EXPOSING_AMP_DELAY = ("composite +1 (5 kHz)", "composite -1 (5 kHz)")
MUTATION_INDEX = {"ignore_amplitude": 0, "ignore_delay": 1}


def build_composite(spec: dict):
    taps = spec["taps"]
    ir, est = DS.capture_sweep(lambda s: P.echoes(s, taps), np.random.default_rng(spec["seed"]), spec["sigma"],
                               "white", f2=spec["f2"])
    truth = [(1.0, 0.0)] + [(float(g), float(dd)) for dd, g in taps]
    return ir, est, truth


def amp_delay_case(name: str) -> dict:
    spec = AMP_DELAY_FIXTURES[name]
    ir, est, truth = build_composite(spec)
    kern, _h, _s = S.kernel_for(ir, est)
    n = kern.n
    K = expected_kernel(est, float(ir.settings["regularization_beta"]))
    envs = [shift_envelope(K, n, k) for k in range(ORDERS)]
    hw = int(kern.main_lobe_halfwidth)
    runs = {v: S.analyse(ir, est, _mismatch_variant=v) for v in (None, "ignore_amplitude", "ignore_delay")}
    an = runs[None]
    zs = float(an.noise["z"]) * an.noise_sigma
    # the arrival with the composite: the non-main component nearest 300
    i = 1 + int(np.argmin([abs(d - 300.0) for _a, d in an.components[1:]]))
    exp = expected_mismatch(an, K, n, truth, i, envs)
    rec = an.thresholds["measured_mismatch"][i]
    out = outside_own_lobe(an, n, hw, exp["c"])
    res = {"fixture": name, "spec": {k: v for k, v in spec.items()}, "arrival": {"amplitude": exp["a"],
                                                                                 "delay": exp["d"]},
           "kernel_main_lobe_halfwidth": hw, "z": exp["z"], "sigma_window": exp["sigma_window"],
           "expected": {"coefficients": exp["coef"].tolist(), "standard_errors": exp["se"].tolist(),
                        "detected": exp["detected"].tolist(), "upper_bounds": exp["u"].tolist(),
                        "derivative_model_valid": exp["valid"], "taylor_moments": exp["taylor"]},
           "reported": {k: rec[k] for k in ("coefficients", "standard_errors", "detected", "upper_bounds",
                                             "derivative_model_valid")},
           "coefficient_deviation_in_se": ((np.array(rec["coefficients"]) - exp["coef"]) / exp["se"]).tolist(),
           "taylor_relative_deviation": [(rc - tm) / abs(tm) for rc, tm in zip(rec["coefficients"], exp["taylor"])],
           "standard_error_max_relative_deviation":
               float(np.max(np.abs(np.array(rec["standard_errors"]) - exp["se"]) / exp["se"])),
           "variants": {}}
    m = out & (exp["term"] > 0.0)
    for v, r in runs.items():
        th = r.threshold
        excess = exp["term"] - exp["tol"] - th               # > 0: theta below the documented bound beyond tolerance
        rel = np.where(m, (exp["term"] - th) / np.maximum(exp["term"], 1e-300), -np.inf)
        zr = np.where(m, excess / np.maximum(zs, 1e-300), -np.inf)
        kk = int(np.argmax(zr))
        rv = r.thresholds["measured_mismatch"][i]
        res["variants"][v or "correct"] = {
            "same_model": bool(np.allclose(np.array(r.components), np.array(an.components), rtol=0, atol=1e-9)),
            "max_excess_over_tolerance_in_z_sigma": float(zr[kk]),
            "at_sample": kk, "at_offset_from_arrival": kk - exp["c"],
            "max_relative_shortfall": float(np.max(rel)),
            "samples_below_bound_beyond_tolerance": int(np.count_nonzero(m & (excess > 0.0))),
            "reported_upper_bounds": rv["upper_bounds"], "reported_detected": rv["detected"],
            "arrivals": [(round(x["estimate"]["delay_samples"], 3), x["interpretation"]["class"],
                          x["trust"]["trusted"]) for x in r.arrivals],
            "max_residual_over_threshold_outside_lobe": float(np.max(np.abs(r.residual[out]) / th[out]))}
    cor = res["variants"]["correct"]
    res["correct_satisfies"] = cor["samples_below_bound_beyond_tolerance"] == 0
    for v in ("ignore_amplitude", "ignore_delay"):
        mv = res["variants"][v]
        mv["violates_materially"] = bool(mv["max_excess_over_tolerance_in_z_sigma"] >= MATERIAL_Z
                                         and mv["max_relative_shortfall"] >= MATERIAL_REL)
        mv["classification_changed"] = mv["arrivals"] != cor["arrivals"]
        k = MUTATION_INDEX[v]
        mv["share_of_documented_bound_at_violation"] = float(
            exp["u"][k] * np.roll(envs[k], exp["c"] % n)[mv["at_sample"]] / exp["term"][mv["at_sample"]])
        mv["exposed_at_contract_level"] = bool(res["correct_satisfies"] and mv["violates_materially"]
                                               and mv["same_model"])
    return res


# ----------------------------------------------------------------------------- ignore_M

def _mask_definitions(fhz: np.ndarray, base: np.ndarray, bin_hz: float) -> dict[str, np.ndarray]:
    idx = np.arange(base.size)
    return {
        "all bins active": np.ones_like(base),
        "default sweep mask (bins above the sweep inactive)": base.copy(),
        "contiguous missing band 3-4 kHz": base & ~((fhz >= 3000.0) & (fhz < 4000.0)),
        "discontinuous: every 5th bin 0.5-8 kHz": base & ~((idx % 5 == 0) & (fhz > 500.0) & (fhz < 8000.0)),
        "deep notch: 21 bins at 3 kHz": base & ~(np.abs(fhz - 3000.0) <= 10.0 * bin_hz),
        "asymmetric: band-pass above 2 kHz": base & (fhz >= 2000.0),
        "asymmetric: low band below 3 kHz": base & (fhz < 3000.0),
        "random 30 % of bins (seed 5)": base & (np.random.default_rng(5).random(base.size) > 0.3),
    }


# Negative controls: with M = 1 everywhere the mutant kernel W equals M W and the mutation is not observable; the
# default sweep mask masks only bins the stimulus does not excite (W ~ 0 there), so its model error is far below 1 %.
NEGATIVE_CONTROLS = ("all bins active", "default sweep mask (bins above the sweep inactive)")


def masked_estimate(est: T.TransferEstimate, keep: np.ndarray) -> T.TransferEstimate:
    reasons = np.where(keep, T.VALID, T.NOT_EXCITED).astype(est.reasons.dtype)
    return dataclasses.replace(est, reasons=reasons)


def mutant_kernel(ir, est) -> S.Kernel:
    """ignore_M (review document 11): the arrival model is built with K = W, the validity mask ignored."""
    kern, _h, _s = S.kernel_for(ir, est)
    p = np.abs(est.stimulus_spectrum) ** 2
    beta = float(ir.settings.get("regularization_beta", 0.0))
    W = np.where(p > 0.0, p / (p + beta * float(np.max(p))), 0.0)
    return S.Kernel(kern.n, W, "mutation ignore_M", kern.beta, kern.masked_bins)


def kernel_contract_case(dev, truth, mask_name: str, beta: float, sigma: float, seed: int = 7) -> dict:
    ir0, est0 = DS.capture_sweep(dev, np.random.default_rng(seed), sigma, "white", f2=10000.0, beta=beta)
    fhz = est0.frequencies_hz
    keep = _mask_definitions(fhz, est0.magnitude_valid, float(fhz[1]))[mask_name]
    est = masked_estimate(est0, keep)
    ir = impulse.deconvolve(est, beta=beta)
    kern, _h, _s = S.kernel_for(ir, est)
    n = kern.n
    K = expected_kernel(est, beta)
    _om, w = _grid(K, n)
    v_exp = np.fft.irfft(response_spectrum(K, n, truth), n)
    mut = mutant_kernel(ir, est)
    v_mut = np.fft.irfft(response_spectrum(mut.K, n, truth), n)
    Vs = np.fft.rfft(ir.validated)
    masked = keep == 0
    return {
        "mask": mask_name, "beta": beta, "sigma": sigma, "masked_bins": int(np.count_nonzero(masked)),
        "bins": int(keep.size),
        "kernel_max_abs_error": float(np.max(np.abs(kern.K - K))),
        "masked_bins_reported": int(kern.masked_bins),
        "kernel_time_max_abs_error": float(np.max(np.abs(kern.time - np.fft.irfft(K, n)))),
        "peak_expected": float(np.sum(w * K) / n), "peak_reported": float(kern.peak),
        "validated_rel_error": float(np.max(np.abs(ir.validated - v_exp)) / np.max(np.abs(v_exp))),
        "validated_masked_content_rel": float(np.max(np.abs(Vs[masked])) / np.max(np.abs(Vs)))
        if np.any(masked) else 0.0,
        "mutant_kernel_on_masked_bins_max": float(np.max(mut.K[masked])) if np.any(masked) else 0.0,
        "mutant_model_rel_error": float(np.linalg.norm(ir.validated - v_mut) / np.linalg.norm(ir.validated)),
        "mutant_peak": float(mut.peak),
    }


ECHO_D, ECHO_G, MAIN_D = 250, 0.3, 40
E2E_SIGMA = 1e-5
E2E_MASKS = ("contiguous missing band 3-4 kHz", "discontinuous: every 5th bin 0.5-8 kHz",
             "deep notch: 21 bins at 3 kHz", "asymmetric: band-pass above 2 kHz",
             "asymmetric: low band below 3 kHz", "random 30 % of bins (seed 5)")
E2E_BETAS = (1e-3, 0.1)


def _echo_dev(s):
    return P.echoes(P.delay(s, MAIN_D), [(ECHO_D, ECHO_G)])


def _trusted_echo(an, d=ECHO_D, tol=0.5) -> bool:
    return any(x["interpretation"]["class"] == S.SECONDARY and x["trust"]["trusted"]
               and abs(x["estimate"]["delay_samples"] - d) <= tol for x in an.arrivals)


def _other_trusted(an, d=ECHO_D, tol=0.5) -> int:
    return sum(1 for x in an.arrivals if x["interpretation"]["class"] == S.SECONDARY and x["trust"]["trusted"]
               and abs(x["estimate"]["delay_samples"] - d) > tol)


def end_to_end_case(mask_name: str, beta: float, sigma: float = E2E_SIGMA, seed: int = 7) -> dict:
    ir0, est0 = DS.capture_sweep(_echo_dev, np.random.default_rng(seed), sigma, "white", f2=10000.0, beta=beta)
    fhz = est0.frequencies_hz
    keep = _mask_definitions(fhz, est0.magnitude_valid, float(fhz[1]))[mask_name]
    est = masked_estimate(est0, keep)
    ir = impulse.deconvolve(est, beta=beta)
    an = S.analyse(ir, est)
    mu = S.analyse(ir, est, _model_kernel=mutant_kernel(ir, est))

    def arr(x):
        return [(round(y["estimate"]["delay_samples"], 3), y["interpretation"]["class"], y["trust"]["trusted"])
                for y in x.arrivals][:8]
    correct_meets = _trusted_echo(an) and _other_trusted(an) == 0
    mutant_meets = _trusted_echo(mu) and _other_trusted(mu) == 0
    return {"mask": mask_name, "beta": beta, "sigma": sigma, "masked_bins": int(np.count_nonzero(keep == 0)),
            "expectation": f"exactly one trusted secondary arrival within 0.5 samples of {ECHO_D} "
                           "(echo gain 0.3 after the main path), no other trusted secondary arrival",
            "correct_meets": bool(correct_meets), "mutant_meets": bool(mutant_meets),
            "exposes": bool(correct_meets and not mutant_meets),
            "correct_arrivals": arr(an), "mutant_arrivals": arr(mu)}


# ----------------------------------------------------------------------------- basis

def basis_case(f2: float = 5000.0, delays=(300.331, 299.669, 0.25, -0.4), h: float = 1e-3) -> dict:
    ir, est, _truth = build_composite(dict(f2=f2, taps=[(300, 0.4)], seed=31, sigma=1e-5))
    kern, _h, _s = S.kernel_for(ir, est)
    n = kern.n
    K = expected_kernel(est, float(ir.settings["regularization_beta"]))
    rows = []
    for d in delays:
        c = int(round(d))
        t = np.arange(c - 12, c + 13)
        k0 = lambda dd: direct_basis(K, n, dd, t, 0)  # noqa: E731
        fd = {1: (k0(d + h) - k0(d - h)) / (2 * h),
              2: (k0(d + h) - 2 * k0(d) + k0(d - h)) / h ** 2,
              3: (k0(d + 2 * h) - 2 * k0(d + h) + 2 * k0(d - h) - k0(d - 2 * h)) / (2 * h ** 3)}
        for k in range(ORDERS):
            ref = direct_basis(K, n, d, t, k)
            prod = np.fft.irfft(kern.derivative(float(d), k), n)[t % n]
            row = {"delay": d, "order": k, "max_abs": float(np.max(np.abs(ref))),
                   "production_vs_direct_rel": float(np.max(np.abs(prod - ref)) / np.max(np.abs(ref)))}
            if k in fd:
                row["finite_difference_rel"] = float(np.max(np.abs(fd[k] - ref)) / np.max(np.abs(ref)))
                row["sign_agrees"] = bool(np.sign(fd[k][np.argmax(np.abs(ref))]) == np.sign(ref[np.argmax(np.abs(ref))]))
            env_p = kern.derivative_envelope(k)
            env_e = shift_envelope(K, n, k)
            row["envelope_rel"] = float(np.max(np.abs(env_p - env_e)) / np.max(env_e))
            rows.append(row)
    return {"f2": f2, "finite_difference_step": h, "rows": rows}


# ----------------------------------------------------------------------------- main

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
        cfg_rec = {"version": CFG, "sha256": config.active().sha256}
        basis = basis_case()
        amp_delay = [amp_delay_case(nm) for nm in AMP_DELAY_FIXTURES]
        kc = []
        for mname in _mask_definitions(np.zeros(1), np.ones(1, dtype=bool), 1.0):
            for beta in E2E_BETAS:
                kc.append(kernel_contract_case(lambda s: P.delay(s, MAIN_D), [(1.0, MAIN_D)], mname, beta, 1e-9))
        e2e = [end_to_end_case(m, b) for m in E2E_MASKS for b in E2E_BETAS]
        controls = [end_to_end_case(m, b) for m in NEGATIVE_CONTROLS for b in E2E_BETAS]
    exposing = {
        "ignore_amplitude": [r["fixture"] for r in amp_delay
                             if r["variants"]["ignore_amplitude"]["exposed_at_contract_level"]],
        "ignore_delay": [r["fixture"] for r in amp_delay if r["variants"]["ignore_delay"]["exposed_at_contract_level"]],
        "ignore_M (kernel contract)": [f"{r['mask']} beta {r['beta']:g}" for r in kc
                                       if r["mask"] not in NEGATIVE_CONTROLS and r["kernel_max_abs_error"] == 0.0
                                       and r["mutant_model_rel_error"] >= MODEL_ERROR_MATERIAL],
        "ignore_M (end to end)": [f"{r['mask']} beta {r['beta']:g}" for r in e2e if r["exposes"]],
    }
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({
        "purpose": __doc__.splitlines()[0], "commit": commit, "method_revision": S.METHOD_REVISION,
        "configuration": cfg_rec, "versions": _versions(), "seconds": round(time.time() - t0, 1),
        "criteria": {"coefficient_tolerance_se": COEF_TOL_SE, "taylor_relative_tolerance": TAYLOR_REL_TOL,
                     "material_violation_z_sigma": MATERIAL_Z, "material_violation_relative": MATERIAL_REL,
                     "ignore_M_material_model_error": MODEL_ERROR_MATERIAL},
        "exposing": exposing, "basis": basis, "amplitude_delay": amp_delay, "kernel_contract": kc,
        "end_to_end": e2e, "end_to_end_negative_controls": controls}, indent=1, default=float) + "\n",
        encoding="utf-8")
    print(json.dumps(exposing, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
