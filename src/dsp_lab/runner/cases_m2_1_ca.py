"""M2.1 corrective-action fixtures (independent engineering review of
2026-11-30, findings LAB-M2-001 to LAB-M2-010).

Identifiers continue the M2.1 series (decision D3 / OWNER-017: existing IDs
are kept): analytic fixtures LAB-TF-026 onwards, negative fixtures
LAB-TF-N06 onwards. Each fixture names the finding it closes. References are
closed forms written here or in dsp_lab.reference.transfer (NumPy and the
standard library only); the analyzer under test is never its own reference.
Every non-exact tolerance is an existing configured analyzer tolerance; none
was widened.

This module is imported at the end of dsp_lab.runner.cases_m2_1.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from dsp_lab import config, errors
from dsp_lab.analysis import impulse, linearity, transfer
from dsp_lab.reference import transfer as R
from dsp_lab.runner.cases import K, T, TK
from dsp_lab.runner.cases_m2_1 import (FS, PER, REPEATS, J_CPLX, J_IR, J_RAMP, conditioned, exact, ir_check,
                                       multisine_period, tf_checks)
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

DSP_ALL = ("DSP-001", "DSP-002", "DSP-003", "DSP-004")
J_ABS = ("Absolute group-delay claim (E2): a pure delay has no discretisation error, so the measured delay must equal "
         "D to the fixed numerical accuracy requirement gd_absolute_numerical_accuracy_samples, which does not "
         "depend on the DFT grid (predicted rounding <= ~1e-9 samples for N <= 2^20).")


def _centred_reference(m: int, n_fft: int) -> int:
    """Signed time of circular sample m: the representative of m modulo N in
    [-floor(N/2), ceil(N/2) - 1] (odd N: symmetric; even N: N/2 maps to -N/2).
    Independent of transfer.centred_time_index (modular arithmetic)."""
    return (m + n_fft // 2) % n_fft - n_fft // 2


def _impulse_spectrum(m: int, n_fft: int) -> np.ndarray:
    """One-sided DFT of a unit impulse at circular index m, by direct evaluation of e^{-j w m}."""
    k = np.arange(n_fft // 2 + 1, dtype=np.float64)
    return np.exp(-2j * math.pi * k * m / n_fft)


def _median_gd(g: transfer.GroupDelay) -> float | None:
    v = g.samples[np.isfinite(g.samples)]
    return float(np.median(v)) if v.size else None


def _ramp_self_report(est: transfer.TransferEstimate, taufun, label: str, aliasing: bool, why: str
                      ) -> tuple[list[Any], dict[str, Any]]:
    """IR-ramp qualification by construction (E3). ``aliasing`` is decided from the closed-form response (does it
    decay within a quarter period?), never from the analyzer's output.
    Not aliasing: every computed bin must be qualified. Aliasing: the result must not be qualified as a whole, no
    unqualified bin may carry a reported value, and the raw values must be preserved. The ratio of the actual error
    to the wrap sensitivity is recorded as an observation only: the sensitivity is not an error bound."""
    g = est.group_delay("ir-ramp")
    q = g.qualification
    sens = g.wrap_sensitivity_samples
    wb = g.wrap_bound_samples
    tau = taufun(est.omega)
    raw = g.raw_samples
    ev = np.isfinite(raw)
    err = np.abs(raw - tau)
    qmask = np.isfinite(g.samples)
    meas = {f"{label}: ir_ramp_qualification": q,
            f"{label}: ir_ramp_actual_error_max_samples": float(np.max(err[ev])),
            f"{label}: ir_ramp_actual_error_max_on_qualified_bins": float(np.max(err[qmask])) if np.any(qmask) else None,
            f"{label}: ir_ramp_actual_error_over_wrap_sensitivity_max (observation, not a bound)":
                float(np.max(err[ev] / np.maximum(sens[ev], np.finfo(float).tiny)))}
    if not aliasing:
        return [exact(f"{label}: IR ramp qualified on every computed bin (response decays within P/4)",
                      q.get("status"), "qualified")], meas
    lim = q.get("limit_samples")
    unq = ev & ~(wb <= lim)
    return [exact(f"{label}: IR ramp not qualified as a whole ({why})",
                  q.get("status") in ("unqualified", "partially_qualified"), True),
            exact(f"{label}: no unqualified bin carries a reported group delay",
                  bool(np.all(~np.isfinite(g.samples[unq]))), True),
            exact(f"{label}: raw IR-ramp values preserved on every computed bin",
                  int(np.count_nonzero(np.isfinite(raw))), q.get("bins_evaluated"), "bins")], meas


def _gd_abs_error(g: transfer.GroupDelay, d: float, raw: bool = False) -> float:
    """Max |tau - d| over the reported (trusted) values, or over every computed value when ``raw`` is set
    (used where a fixture verifies the computation itself on values the analyzer does not qualify)."""
    src = g.raw_samples if raw and g.raw_samples is not None else g.samples
    v = src[np.isfinite(src)]
    return float(np.max(np.abs(v - d))) if v.size else math.inf


# ============================================================================ LAB-M2-001: delay ambiguity

@case("LAB-TF-026", "Periodic delay ambiguity: D, D + P and D + 2P give identical estimates, reported modulo P and "
      "never as absolute; an aperiodic capture of the same three delays resolves them absolutely (LAB-M2-001)",
      area="TF", kind="analytic", dsp_ids=("DSP-002", "DSP-004"),
      provenance="construction: a periodic steady state is invariant under a shift by whole periods")
def tf_periodic_ambiguity() -> CaseBody:
    per, d0, warm = 4096, 37, 3
    _, _, xp = multisine_period(per)
    x = np.tile(xp, warm + 4)
    dw = 2.0 * math.pi / per
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    ests = {}
    for d in (d0, d0 + per, d0 + 2 * per):
        est = transfer.estimate_periodic(xp, P.delay(x, d), FS, warmup_periods=warm)
        ests[d] = est
        for method in ("phase-difference", "ir-ramp"):
            g = est.group_delay(method)
            meas[f"D={d} {method}"] = g.metadata()
            checks.append(exact(f"D = {d}, {method}: reported as not absolute", g.absolute, False))
            checks.append(exact(f"D = {d}, {method}: modulus = period", g.modulus_samples, float(per), "samples"))
            checks.append(check(f"D = {d}, {method}: value = D mod P = {d0}", "samples", _gd_abs_error(g, d0), None,
                                TK("max", "gd_absolute_numerical_accuracy_samples", "samples", J_ABS),
                                "D mod P (construction)"))
        ir = impulse.deconvolve(est)
        checks.append(exact(f"D = {d}: circular IR peak at D mod P", ir.diagnostics["peak_time_samples"], d0,
                            "samples"))
        checks.append(exact(f"D = {d}: IR peak time flagged not absolute", ir.diagnostics["peak_time_absolute"],
                            False))
    for d in (d0 + per, d0 + 2 * per):
        diff = float(np.nanmax(np.abs(ests[d].H - ests[d0].H)))
        checks.append(check(f"H(D = {d}) identical to H(D = {d0})", "ratio", diff, None,
                            TK("max", "exact_float_abs", "ratio", "Identical analysed periods give identical H."),
                            "shift invariance of the periodic steady state"))
    # aperiodic capture: the same delays are absolute
    L = 1 << 14
    xi = np.zeros(L)
    xi[0] = 1.0
    for d in (d0, d0 + per, d0 + 2 * per):
        est = transfer.estimate_aperiodic(xi, P.delay(xi, d), FS)
        dwa = 2.0 * math.pi / est.n_fft
        for method in ("phase-difference", "ir-ramp"):
            g = est.group_delay(method)
            checks.append(exact(f"aperiodic D = {d}, {method}: absolute", g.absolute, True))
            checks.append(check(f"aperiodic D = {d}, {method}: value = D", "samples", _gd_abs_error(g, d), None,
                                TK("max", "gd_absolute_numerical_accuracy_samples", "samples", J_ABS),
                                "D (construction)"))
    return CaseBody({"stimulus": f"periodic multisine P = {per}, {warm} warm-up + 4 analysed periods; aperiodic "
                     f"unit impulse, L = {L}", "delays": [d0, d0 + per, d0 + 2 * per], "fs": FS},
                    checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-027", "Phase-difference representative range |tau| < N/4: with N = next_pow2(len x + len y) (the "
      "revision-1 grid) a 50 000-sample delay aliases to -15 536 and is flagged not absolute; the revision-2 default "
      "grid N >= 4 max(len x, len y) reports it absolutely (LAB-M2-001)", area="TF", kind="analytic",
      dsp_ids=("DSP-002", "DSP-004"), provenance="construction: wrapped phase step 2 pi D / N")
def tf_pd_range() -> CaseBody:
    nx, ny, d = 1024, 60000, 50000
    x = np.zeros(nx)
    x[0] = 1.0
    y = P.delay(np.concatenate([x, np.zeros(ny - nx)]), d)
    n_small = transfer.next_pow2(nx + ny)
    small = transfer.estimate_aperiodic(x, y, FS, n_fft=n_small)
    dflt = transfer.estimate_aperiodic(x, y, FS)
    alias = d - n_small
    dw_small, dw_dflt = 2.0 * math.pi / n_small, 2.0 * math.pi / dflt.n_fft
    pd_s, rp_s, pd_d = (small.group_delay("phase-difference"), small.group_delay("ir-ramp"),
                        dflt.group_delay("phase-difference"))
    checks = [
        exact("revision-1 grid: N = next_pow2(len x + len y)", small.n_fft, n_small, "samples"),
        exact("revision-1 grid: phase-difference flagged not absolute", pd_s.absolute, False),
        exact("revision-1 grid: phase-difference modulus N", pd_s.modulus_samples, float(n_small), "samples"),
        check(f"revision-1 grid: phase-difference value is the alias D - N = {alias}", "samples",
              _gd_abs_error(pd_s, alias), None,
              TK("max", "gd_absolute_numerical_accuracy_samples", "samples", J_ABS),
              "D - N (construction)"),
        exact("revision-1 grid: IR ramp absolute (time index covers the capture window)", rp_s.absolute, True),
        check("revision-1 grid: IR ramp value = D", "samples", _gd_abs_error(rp_s, d), None,
              TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "D (construction)"),
        exact("default grid: N >= 4 max(len x, len y)", dflt.n_fft >= 4 * max(nx, ny), True),
        exact("default grid: phase-difference absolute", pd_d.absolute, True),
        check("default grid: phase-difference value = D", "samples", _gd_abs_error(pd_d, d), None,
              TK("max", "gd_absolute_numerical_accuracy_samples", "samples", J_ABS),
              "D (construction)"),
    ]
    return CaseBody({"stimulus": f"unit impulse, len x = {nx}", "capture": f"len y = {ny}, pure delay D = {d}",
                     "fs": FS}, checks, {"x": x},
                    measurements={"revision1_grid": pd_s.metadata(), "default_grid": pd_d.metadata()})


# ============================================================================ LAB-M2-002: signed index

@case("LAB-TF-028", "Signed circular time index for odd and even N, impulses either side of the circular boundary: "
      "odd N is symmetric (index (N-1)/2 -> +(N-1)/2); even N maps index N/2 to -N/2 (documented midpoint) "
      "(LAB-M2-002)", area="TF", kind="analytic", dsp_ids=("DSP-002", "DSP-004"),
      provenance="modular arithmetic; DFT of a delayed impulse by direct evaluation")
def tf_signed_index() -> CaseBody:
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    for n in (5, 7, 1001, 4095, 8, 4096, 4800):
        t = transfer.centred_time_index(n)
        ref = np.array([_centred_reference(m, n) for m in range(n)], dtype=np.float64)
        checks.append(exact(f"N = {n}: centred index equals the modular reference", bool(np.array_equal(t, ref)),
                            True))
        bound = [(n - 1) // 2, (n + 1) // 2] if n % 2 else [n // 2 - 1, n // 2]
        for m in bound + [0, n - 1]:
            H = _impulse_spectrum(m, n)
            reasons = np.zeros(H.size, dtype=np.uint8)
            tau = transfer.group_delay_ir_ramp(H, reasons, n)
            want = _centred_reference(m, n)
            err = float(np.max(np.abs(tau - want)))
            meas[f"N={n} m={m}"] = {"tau_median": float(np.median(tau)), "expected": want}
            checks.append(check(f"N = {n}, impulse at index {m}: IR-ramp delay {want}", "samples", err, None,
                                TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "modular reference"))
    # odd-period periodic measurement: delay at the last positive index
    per = 1001
    _, _, xp = multisine_period(per)          # odd P: bin (P - 1) / 2 is an interior bin (generator fix, F3)
    d = (per - 1) // 2
    est = transfer.estimate_periodic(xp, P.delay(np.tile(xp, 5), d), FS)
    g = est.group_delay("ir-ramp")
    checks.append(check(f"periodic P = {per}, D = {d}: IR-ramp delay +{d} (not {d - per}), computed values",
                        "samples", _gd_abs_error(g, d, raw=True), None,
                        TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "construction"))
    checks.append(exact(f"periodic P = {per}, D = {d} > P/4: IR ramp not qualified (assignment ambiguous, E3)",
                        g.qualification.get("status"), "unqualified"))
    checks.append(exact(f"periodic P = {per}: no midpoint note for odd N", "midpoint_sample" in g.ambiguity, False))
    xp8 = multisine_period(4096)[2]
    ge = transfer.estimate_periodic(xp8, np.tile(xp8, 5), FS).group_delay("ir-ramp")
    checks.append(exact("periodic P = 4096: midpoint convention documented (index N/2 -> -N/2)",
                        ge.ambiguity.get("midpoint_sample", {}).get("assigned_time"), -2048, "samples"))
    return CaseBody({"lengths": [5, 7, 1001, 4095, 8, 4096, 4800], "fs": FS}, checks, {"x_period": xp},
                    measurements=meas)


# ============================================================================ LAB-M2-003: per-bin stationarity

def _weak_varying_capture(per: int, amp: float, varying: bool, periods: int = 5) -> tuple[np.ndarray, np.ndarray]:
    _, _, xp = multisine_period(per)
    x = np.tile(xp, periods)
    n = np.arange(x.size)
    q = n // per
    comp = amp * ((q + 1) if varying else 1.0) * np.cos(2.0 * math.pi * 300 * n / per)
    return xp, x + comp


@case("LAB-TF-029", "Per-bin stationarity: a weak component whose amplitude changes every period at bin 300 passes "
      "the global RMS check yet is masked non_stationary at its bin; the same component held constant is valid "
      "(LAB-M2-003)", area="TF", kind="analytic", dsp_ids=("DSP-001",),
      provenance="construction: c (q + 1) cos(2 pi 300 n / P) added to a unity device")
def tf_per_bin_stationarity() -> CaseBody:
    per, c = 4096, 0.0006
    xp, yv = _weak_varying_capture(per, c, True)
    _, ys = _weak_varying_capture(per, c, False)
    ev = transfer.estimate_periodic(xp, yv, FS)
    es = transfer.estimate_periodic(xp, ys, FS)
    lim = float(config.active().validity("transfer", "max_period_deviation_db"))
    st = ev.diagnostics["per_bin_stationarity"]
    others = np.ones(ev.bins, dtype=bool)
    others[300] = False
    checks = [
        exact("varying: global period deviation below its limit (the revision-1 check alone accepts it)",
              ev.diagnostics["max_period_deviation_db"] < lim, True),
        exact("varying: bin 300 masked non_stationary", transfer.REASONS[int(ev.reasons[300])], "non_stationary"),
        exact("varying: no H value at bin 300", bool(np.isnan(ev.H[300])), True),
        exact("varying: exactly one bin flagged", st["bins_non_stationary"], 1, "bins"),
        exact("constant: bin 300 valid", transfer.REASONS[int(es.reasons[300])], "valid"),
        exact("constant: no bin flagged", es.diagnostics["per_bin_stationarity"]["bins_non_stationary"], 0, "bins"),
        exact("stationarity evidence statement present", "cannot be detected" in st["evidence"], True),
    ]
    # Unity device + known constant component: H = 1 except at bin 300, where H = 1 + c' / X[300].
    hv = ev.H[others & ev.magnitude_valid]
    checks.append(check("varying: every other valid bin H = 1", "ratio", float(np.max(np.abs(hv - 1.0))), None,
                        TK("max", "tf_complex_rel", "ratio", J_CPLX), "unity device (construction)"))
    return CaseBody({"device": "unity gain plus c (q + 1) cos(2 pi 300 n / P), q = period index", "c": c, "P": per,
                     "fs": FS}, checks, {"x_period": xp},
                    measurements={"varying": st, "constant": es.diagnostics["per_bin_stationarity"],
                                  "global_deviation_db": ev.diagnostics["max_period_deviation_db"]})


# ============================================================================ LAB-M2-004: periodic stimulus contract

@case("LAB-TF-N06", "Periodic stimulus contract: a stream whose first period is at half amplitude, a wrong declared "
      "period, an incomplete final period, a phase-shifted period and a stream/capture length mismatch are ERRORs, "
      "never attributed to the device (LAB-M2-004)", area="TF", kind="negative", dsp_ids=("DSP-001",),
      provenance="construction")
def tfn_periodic_contract() -> CaseBody:
    per = 2048
    _, _, xp = multisine_period(per)
    good = np.tile(xp, 4)
    half = good.copy()
    half[:per] *= 0.5
    shifted = good.copy()
    shifted[2 * per:3 * per] = np.roll(xp, 1)
    checks = [
        exact("one-period template accepted unchanged",
              bool(np.array_equal(transfer.validate_periodic_stimulus(xp, per), xp)), True),
        exact("complete stream accepted; template = first period",
              bool(np.array_equal(transfer.validate_periodic_stimulus(good, per, capture_length=good.size), xp)),
              True),
        expect_error("first period at half amplitude", lambda: transfer.validate_periodic_stimulus(half, per),
                     errors.STIMULUS_NOT_PERIODIC, "periods differ"),
        expect_error("declared period 2000 for a 2048-sample periodic stream",
                     lambda: transfer.validate_periodic_stimulus(good, 2000), errors.STIMULUS_NOT_PERIODIC,
                     "not a whole number of periods"),
        expect_error("declared period 1024 (half the true period)",
                     lambda: transfer.validate_periodic_stimulus(good, 1024), errors.STIMULUS_NOT_PERIODIC,
                     "periods differ"),
        expect_error("incomplete final period", lambda: transfer.validate_periodic_stimulus(good[:-100], per),
                     errors.STIMULUS_NOT_PERIODIC, "incomplete period"),
        expect_error("one period shifted by a sample", lambda: transfer.validate_periodic_stimulus(shifted, per),
                     errors.STIMULUS_NOT_PERIODIC, "inconsistent phase"),
        expect_error("stream and capture lengths differ",
                     lambda: transfer.validate_periodic_stimulus(good, per, capture_length=good.size + per),
                     errors.LENGTH_MISMATCH, "length mismatch"),
    ]
    return CaseBody({"stimulus": f"periodic multisine P = {per}, 4 periods"}, checks, {"x_period": xp})


# ============================================================================ LAB-M2-005: evidence integrity

def measurement_chain(y: np.ndarray, seed: int, rms: float = 1e-7) -> tuple[np.ndarray, np.ndarray]:
    """Model of a physical acquisition chain (analogue or acoustic capture): every capture - primary, repeat and
    level alike - carries its own converter noise, white Gaussian at ``rms`` (1e-7 = -140 dBFS, about the floor of a
    24-bit converter). Returns (capture, independent noise-only capture of the same chain). It models physical
    captures; it is never used to make deterministic software renders distinguishable (OWNER-022, D8)."""
    rng = np.random.default_rng(seed)
    return y + rms * rng.standard_normal(y.size), rms * rng.standard_normal(y.size)


def _chain_estimate(x: np.ndarray, y: np.ndarray, seed: int, n_fft: int | None = None) -> transfer.TransferEstimate:
    cap, nz = measurement_chain(y, seed)
    return transfer.estimate_aperiodic(x, cap, FS, noise=nz, n_fft=n_fft)


def _sweep(n: int = 1 << 14, lo: float = 50.0, hi: float = 20000.0) -> np.ndarray:
    return np.concatenate([gen.faded_exponential_sweep(FS, n, lo, hi, 0.5, 512), np.zeros(1 << 12)])


@case("LAB-TF-N07", "Linearity evidence integrity: identical or reshaped level stimuli are rejected, a bit-identical "
      "repeat is unverified, no common band is insufficient - none is classified LTI, nonlinear or time-varying; "
      "genuine evidence still classifies tanh as level-dependent with the measured level difference (LAB-M2-005)",
      area="TF", kind="negative", dsp_ids=("DSP-001",), provenance="construction")
def tfn_evidence_integrity() -> CaseBody:
    x = _sweep()
    dev = (lambda s: P.soft_clip(s, 1.0))
    e = transfer.estimate_aperiodic(x, dev(x), FS)
    lo = 0.1 * x
    e_lo = transfer.estimate_aperiodic(lo, dev(lo), FS)
    # Genuine evidence: independent captures through a modelled measurement chain (every capture has its own
    # converter noise and a noise-only reference; no noise is added to a software render to separate it, D8).
    c_a = _chain_estimate(x, dev(x), 101)
    c_rep = _chain_estimate(x, dev(x), 102, n_fft=c_a.n_fft)
    c_lo = _chain_estimate(lo, dev(lo), 103, n_fft=c_a.n_fft)
    other = _sweep(lo=100.0, hi=10000.0)
    e_other = transfer.estimate_aperiodic(other, dev(other), FS)
    xa_band = _sweep(hi=2000.0)
    xb_band = _sweep(lo=5000.0)
    e_a_band = transfer.estimate_aperiodic(xa_band, dev(xa_band), FS)
    e_b_band = transfer.estimate_aperiodic(xb_band, dev(xb_band), FS)
    e_short = transfer.estimate_aperiodic(x[:-2048], dev(x[:-2048]), FS, n_fft=e.n_fft // 2)
    cases = {
        "identical stimuli as level evidence": linearity.assess(level_pair=(e, e), level_stimuli=(x, x)),
        "level stimulus of a different shape": linearity.assess(level_pair=(e, e_other), level_stimuli=(x, other)),
        "level pair on different grids": linearity.assess(level_pair=(e, e_short),
                                                          level_stimuli=(x, x)),
        "level stimuli not supplied": linearity.assess(level_pair=(e, e_lo)),
        "bit-identical repeat": linearity.assess(repeat_pair=(e, e), level_pair=(e, e_lo), level_stimuli=(x, lo)),
        "repeat with no common valid band": linearity.assess(repeat_pair=(e_a_band, e_b_band)),
        "genuine repeat and level evidence": linearity.assess(repeat_pair=(c_a, c_rep), level_pair=(c_a, c_lo),
                                                              level_stimuli=(x, lo)),
    }
    st = {k: {n: t.get("status") for n, t in a.tests.items()} for k, a in cases.items()}
    checks = [
        exact("identical stimuli: level test rejected", st["identical stimuli as level evidence"]["level"],
              linearity.REJECTED),
        exact("reshaped stimulus: level test rejected", st["level stimulus of a different shape"]["level"],
              linearity.REJECTED),
        exact("different grids: level test rejected", st["level pair on different grids"]["level"],
              linearity.REJECTED),
        exact("no level stimuli: level test unverified", st["level stimuli not supplied"]["level"],
              linearity.UNVERIFIED),
        exact("bit-identical repeat: unverified", st["bit-identical repeat"]["repeat"], linearity.UNVERIFIED),
        exact("no common band: repeat insufficient (revision 1 called this time_varying)",
              st["repeat with no common valid band"]["repeat"], linearity.INSUFFICIENT),
    ]
    for k in ("identical stimuli as level evidence", "level stimulus of a different shape",
              "level pair on different grids", "level stimuli not supplied", "repeat with no common valid band"):
        checks.append(exact(f"{k}: classification insufficient_evidence", cases[k].classification,
                            linearity.INSUFFICIENT_EVIDENCE))
    g = cases["genuine repeat and level evidence"]
    checks += [
        exact("bit-identical repeat + genuine level evidence: level_dependent (tanh)",
              cases["bit-identical repeat"].classification, linearity.LEVEL_DEPENDENT),
        exact("bit-identical repeat + genuine level evidence: caveat that time variance is not excluded",
              bool(cases["bit-identical repeat"].caveats), True),
        exact("genuine evidence: tanh classified level_dependent", g.classification, linearity.LEVEL_DEPENDENT),
        exact("genuine evidence: repeat evaluated", g.tests["repeat"]["status"], linearity.EVALUATED),
        check("genuine evidence: measured level difference = 20 log10(0.1)", "dB",
              abs(g.tests["level"]["level_difference_db"] - 20.0 * math.log10(0.1)), None,
              TK("max", "tf_magnitude_db", "dB", "Gain of an exact scaled copy; float64 rounding only."),
              "construction (x_b = 0.1 x_a)"),
        exact("genuine evidence: interpretation best_linear_approximation", g.interpretation,
              "best_linear_approximation"),
    ]
    return CaseBody({"device": "tanh(x) soft clipper", "stimulus": "faded sweep 50 Hz - 20 kHz, 0.5 peak", "fs": FS,
                     "genuine evidence": "independent captures through a measurement chain, noise RMS 1e-7, seeds "
                     "101-103, noise-only references"},
                    checks, {"x": x}, measurements={k: a.to_dict() for k, a in cases.items()})


@case("LAB-TF-036", "Independent captures of an LTI biquad through a modelled measurement chain (own converter noise "
      "in every capture, noise-only references) are lti_consistent; the same capture submitted twice is an "
      "unverified repeat (LAB-M2-005, OWNER-022 / D8)", area="TF", kind="analytic", dsp_ids=("DSP-001",),
      provenance="construction (measurement-chain model)")
def tf_chain_lti() -> CaseBody:
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    x = _sweep()
    lo = 0.1 * x
    dev = (lambda s: P.iir_filter(b, a, s))
    c_a = _chain_estimate(x, dev(x), 201)
    c_rep = _chain_estimate(x, dev(x), 202, n_fft=c_a.n_fft)
    c_lo = _chain_estimate(lo, dev(lo), 203, n_fft=c_a.n_fft)
    ok = linearity.assess(repeat_pair=(c_a, c_rep), level_pair=(c_a, c_lo), level_stimuli=(x, lo))
    twice = linearity.assess(repeat_pair=(c_a, c_a), level_pair=(c_a, c_lo), level_stimuli=(x, lo))
    w = c_a.omega
    v = c_a.magnitude_valid
    href = R.rational_response(b, a, w)
    checks = [
        exact("independent chain captures: classification", ok.classification, linearity.LTI_CONSISTENT),
        exact("independent chain captures: repeat evaluated", ok.tests["repeat"]["status"], linearity.EVALUATED),
        exact("independent chain captures: level evaluated", ok.tests["level"]["status"], linearity.EVALUATED),
        exact("same capture submitted twice: repeat unverified", twice.tests["repeat"]["status"], linearity.UNVERIFIED),
        exact("same capture submitted twice: not lti_consistent", twice.classification,
              linearity.INSUFFICIENT_EVIDENCE),
    ]
    meas = {"assessment": ok.to_dict(), "twice": twice.to_dict(),
            "max_rel_error_vs_closed_form_valid_bins": float(np.max(np.abs(c_a.H[v] - href[v])) /
                                                             np.max(np.abs(href[v])))}
    return CaseBody({"device": "RBJ peaking 1 kHz Q 1.41 +6 dB", "stimulus": "faded sweep, 0.5 and 0.05 peak",
                     "chain": "white noise RMS 1e-7 per capture, independent noise-only reference, seeds 201-203",
                     "fs": FS}, checks, {"x": x}, measurements=meas)


# ============================================================================ LAB-M2-007: truncation

@case("LAB-TF-N08", "Truncation by a late isolated echo: main path 1.0, echo 0.0005 (-66 dB) 5 000 samples before "
      "the end of a 200 000-sample capture. Tail RMS -106 dB passes the -100 dB RMS rule (revision 1 accepted the "
      "capture); the tail-peak rule rejects it (LAB-M2-007)", area="TF", kind="negative", dsp_ids=("DSP-003",),
      provenance="review counterexample LAB-M2-007")
def tfn_late_echo() -> CaseBody:
    n, d, g = 200_000, 195_000, 0.0005
    x = np.zeros(n)
    x[0] = 1.0
    y = x.copy()
    y[d] = g
    s: dict[str, Any] = {}
    diag = transfer.tail_diagnostic(y, s, None, None, None, None)
    lim = float(config.active().validity("transfer", "capture_tail_max_db"))
    checks = [
        check("tail RMS re peak (whole tail)", "dB", diag["tail_rms_db_re_peak"], 20 * math.log10(g) - 10 * math.log10(
              diag["tail_samples"]), T("abs", K("tf_magnitude_db"), "dB", "closed form: 20 log10(g / sqrt(n_tail))",
                                       key="tf_magnitude_db"), "closed form"),
        exact("tail RMS alone is within the -100 dB rule (the revision-1 blind spot)",
              diag["tail_rms_db_re_peak"] <= lim, True),
        check("tail peak re peak", "dB", diag["tail_peak_db_re_peak"], 20 * math.log10(g),
              T("abs", K("tf_magnitude_db"), "dB", "closed form 20 log10(g)", key="tf_magnitude_db"), "closed form"),
        exact("tail-peak criterion named among the failed criteria",
              any("tail peak" in f for f in diag["failed_criteria"]), True),
        exact("statement: a finite capture cannot prove there is no later echo",
              "cannot prove" in diag["statement"], True),
        expect_error("estimate refuses the capture", lambda: transfer.estimate_aperiodic(x, y, FS),
                     errors.CAPTURE_TRUNCATED, "response energy near the end of the capture"),
    ]
    return CaseBody({"capture": f"y = x + {g} x[n - {d}], n = {n}"}, checks, {"x": x},
                    measurements={"tail": {k: v for k, v in diag.items() if k != "statement"}})


@case("LAB-TF-N09", "Truncation against a noise reference: a 256-sample tone burst at 4 sigma near the end of the "
      "capture raises neither the whole-tail RMS nor the tail peak above the noise limits, but the short-window RMS "
      "does (LAB-M2-007)", area="TF", kind="negative", dsp_ids=("DSP-003",), provenance="construction")
def tfn_short_window() -> CaseBody:
    n, sigma = 200_000, 1e-6
    rng = np.random.default_rng(11)
    x = np.zeros(n)
    x[0] = 1.0
    noise_cap = sigma * rng.standard_normal(n)
    y = x + sigma * rng.standard_normal(n)
    w = config.active().method("transfer", "tail_window_samples")
    k = np.arange(w)
    y[n - 3000:n - 3000 + w] += 4.0 * sigma * np.sin(2.0 * math.pi * 0.05 * k)
    diag = transfer.tail_diagnostic(y, {}, noise_cap, None, None, None)
    lim = float(config.active().validity("transfer", "tail_above_noise_max_db"))
    plim = float(config.active().validity("transfer", "tail_peak_above_noise_max_db"))
    checks = [
        exact("whole-tail RMS within the noise limit", diag["tail_re_noise_db"] <= lim, True),
        exact("tail peak within the noise-peak limit", diag["tail_peak_re_noise_peak_db"] <= plim, True),
        exact("short-window RMS above the noise limit", diag["tail_window_rms_re_noise_window_rms_db"] > lim, True),
        exact("capture flagged truncated", diag["truncated"], True),
        expect_error("estimate refuses the capture", lambda: transfer.estimate_aperiodic(x, y, FS, noise=noise_cap),
                     errors.CAPTURE_TRUNCATED, "short-window RMS above the noise"),
    ]
    return CaseBody({"capture": f"impulse + white noise sigma {sigma} + {w}-sample tone burst, amplitude 4 sigma, "
                     "3000 samples before the end"}, checks, {"x": x},
                    measurements={"tail": {k2: v for k2, v in diag.items() if k2 != "statement"}})


# ============================================================================ LAB-M2-008: invalid-bin reconstruction

@case("LAB-TF-N10", "Invalid-bin IR content is never trusted: an 18 kHz interference burst present in the noise "
      "capture is masked low_snr; the raw IR keeps a -30 dB 'echo' at t = 500 that does not rise above the trust "
      "floor, the reported peak comes from the validated reconstruction, and a burst stronger than the direct path "
      "cannot become the reported arrival (LAB-M2-008)", area="TF", kind="negative", dsp_ids=("DSP-003",),
      provenance="construction")
def tfn_invalid_bin_ir() -> CaseBody:
    L = 1 << 14
    x = np.zeros(L)
    x[0] = 1.0
    n = np.arange(L)
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    for amp in (0.03, 2.0):
        burst = amp * np.exp(-0.5 * ((n - 500) / 50.0) ** 2) * np.cos(2.0 * math.pi * 18000.0 * n / FS)
        est = transfer.estimate_aperiodic(x, x + burst, FS, noise=burst)
        ir = impulse.deconvolve(est)
        dg = ir.diagnostics
        meas[f"burst {amp}"] = {k: dg[k] for k in ("masked_bins", "invalid_bin_energy_ratio",
                                                   "invalid_bin_contribution_max_abs", "masking_kernel_peak_sidelobe_db",
                                                   "peak_time_samples", "raw_peak_time_samples",
                                                   "raw_peak_above_trust_floor", "raw_trust_floor",
                                                   "noise_ir_max_abs_raw", "noise_ir_max_abs_validated",
                                                   "validated_trust_floor", "regularization_bias_max_valid")}
        checks += [
            exact(f"burst {amp}: interference bins masked low_snr", est.summary()["bin_reasons"]["low_snr"] > 0, True),
            exact(f"burst {amp}: raw |h[500]| not above the raw trust floor", bool(abs(ir.raw[500]) <=
                                                                                   dg["raw_trust_floor"]), True),
            exact(f"burst {amp}: reported peak at t = 0 (validated reconstruction)", dg["peak_time_samples"], 0,
                  "samples"),
            exact(f"burst {amp}: validated peak above its noise trust floor", dg["peak_above_trust_floor"], True),
            check(f"burst {amp}: raw = validated + invalid-bin contribution", "signal units",
                  float(np.max(np.abs(ir.raw - (ir.validated + ir.invalid_contribution)))), None,
                  TK("max", "ir_abs", "signal units", J_IR), "decomposition (construction)"),
            exact(f"burst {amp}: reconstruction policy recorded", "trust floor" in dg["reconstruction_policy"], True),
        ]
    checks.append(exact("burst 2.0: the raw peak is the interference (not at t = 0)",
                        meas["burst 2.0"]["raw_peak_time_samples"] != 0, True))
    checks.append(exact("burst 2.0: the raw peak is flagged as not above the trust floor",
                        meas["burst 2.0"]["raw_peak_above_trust_floor"], False))
    return CaseBody({"device": "identity", "interference": "Gaussian-windowed 18 kHz burst at n = 500, sigma 50, "
                     "amplitudes 0.03 and 2.0, also supplied as the noise-only capture", "fs": FS}, checks, {"x": x},
                    measurements=meas)


@case("LAB-TF-030", "Masking ringing of the validated reconstruction: identity device, stimulus with an unexcited "
      "band; validated IR = IDFT(M W) equals its direct cosine synthesis (M the valid-bin mask, W the "
      "regularisation weight) (LAB-M2-008)", area="TF", kind="analytic", dsp_ids=("DSP-003",),
      provenance="direct cosine summation (no FFT) of the masked, weighted spectrum")
def tf_masking_ringing() -> CaseBody:
    per = 4096
    _, _, xp = multisine_period(per, gap=(400, 600))
    est = transfer.estimate_periodic(xp, np.tile(xp, 5), FS)
    ir = impulse.deconvolve(est)
    X = est.stimulus_spectrum
    p = np.abs(X) ** 2
    beta = ir.settings["regularization_beta"]
    Wt = p / (p + beta * float(np.max(p)))
    M = est.magnitude_valid.astype(np.float64)
    k = np.arange(M.size, dtype=np.float64)
    c = np.where((k == 0) | (k == per // 2), 1.0, 2.0)
    ts = [0, 1, 2, 10, 100, 1000, per // 2]
    ref = np.array([float(np.sum(c * M * Wt * np.cos(2.0 * math.pi * k * t / per))) / per for t in ts])
    got = ir.validated[ts]
    err = float(np.max(np.abs(got - ref)))
    checks = [
        exact("gap bins masked not_excited", est.summary()["bin_reasons"]["not_excited"] >= 200, True),
        check("validated IR vs direct cosine synthesis at t = 0, 1, 2, 10, 100, 1000, P/2", "signal units", err, None,
              TK("max", "ir_abs", "signal units", J_IR), "direct summation"),
        exact("masking-kernel sidelobe reported (< 0 dB)", dg_side(ir) < 0.0, True),
    ]
    return CaseBody({"stimulus": f"periodic multisine P = {per}, bins 400-599 unexcited", "device": "identity",
                     "fs": FS}, checks, {"x_period": xp},
                    measurements={"masking_kernel_peak_sidelobe_db": ir.diagnostics["masking_kernel_peak_sidelobe_db"],
                                  "validated_minus_reference_max_abs": err})


def dg_side(ir: impulse.ImpulseResponse) -> float:
    v = ir.diagnostics.get("masking_kernel_peak_sidelobe_db")
    return math.inf if v is None else float(v)


# ============================================================================ LAB-M2-009: boundary coverage

@case("LAB-TF-031", "Odd, even and non-power-of-two periods (1001, 4095, 4800, 3000) and sample rates 44.1, 96 and "
      "192 kHz: RBJ peaking response, phase and group delay against the closed form; group delay in seconds "
      "scales with 1/Fs (LAB-M2-009)", area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="reference.transfer.rational_* (direct summation)")
def tf_grid_coverage() -> CaseBody:
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    # P = 1001: the closed-form IR is still 3.6e-9 at t = P/2, so the circular IR of one period is time-aliased at
    # the 1e-6-sample accuracy of the IR-ramp bound; the ramp must say so instead of being held to that bound.
    for per in (1001, 4095, 4800, 3000):
        _, _, xp = multisine_period(per)
        est = transfer.estimate_periodic(xp, P.iir_filter(b, a, np.tile(xp, 5)), FS)
        aliasing = per == 1001
        c, m = tf_checks(est, lambda w: R.rational_response(b, a, w), lambda w: R.rational_group_delay(b, a, w),
                         "RBJ peaking (direct summation)", label=f"P = {per}", ramp=not aliasing)
        c2, m2 = _ramp_self_report(est, lambda w: R.rational_group_delay(b, a, w), f"P = {per}", aliasing,
                                   "|h(P/2)| = 3.6e-9")
        checks += c + c2
        meas.update(m)
        meas.update(m2)
    d = 11
    for fs in (44100.0, 96000.0, 192000.0):
        _, _, xp = multisine_period(4096)
        est = transfer.estimate_periodic(xp, P.delay(np.tile(xp, 5), d), fs)
        g = est.group_delay("phase-difference")
        v = g.seconds[np.isfinite(g.seconds)]
        dw = 2.0 * math.pi / est.n_fft
        checks.append(check(f"Fs = {fs:g}: group delay {d} samples = {d}/Fs s", "s", float(np.max(np.abs(v - d / fs))),
                            None, T("max", K("gd_absolute_numerical_accuracy_samples") / fs, "s", J_ABS,
                                   key="gd_absolute_numerical_accuracy_samples / Fs"),
                            "D / Fs (construction)"))
        checks.append(exact(f"Fs = {fs:g}: bin width Fs / P", est.sample_rate / est.n_fft, fs / 4096, "Hz"))
    return CaseBody({"periods": [1001, 4095, 4800, 3000], "rates_hz": [44100, 96000, 192000],
                     "device": "RBJ peaking 1 kHz Q 1.41 +6 dB; pure delay 11 samples"}, checks, {}, measurements=meas)


@case("LAB-TF-032", "Delays near N/2 and near-Nyquist bins: periodic P = 4096 with D = 2047 (last positive index) "
      "and D = 2048 (midpoint, reported -2048 by convention); the phase-difference method gives no value beyond "
      "|tau| < N/4; a high-pass response checked up to the Nyquist bin (LAB-M2-009)", area="TF", kind="analytic",
      dsp_ids=DSP_ALL, provenance="construction; reference.transfer.rational_response")
def tf_near_half() -> CaseBody:
    per = 4096
    _, _, xp = multisine_period(per)
    x = np.tile(xp, 5)
    checks: list[Any] = []
    for d, want in ((2047, 2047.0), (2048, -2048.0), (1023, 1023.0)):
        est = transfer.estimate_periodic(xp, P.delay(x, d), FS)
        g = est.group_delay("ir-ramp")
        checks.append(check(f"D = {d}: IR ramp gives {want:g} (signed representative modulo P), computed values",
                            "samples", _gd_abs_error(g, want, raw=True), None,
                            TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "modular reference"))
        checks.append(exact(f"D = {d}: IR-ramp qualification ({'inside' if d < per // 4 else 'beyond'} P/4)",
                            g.qualification.get("status"), "qualified" if d < per // 4 else "unqualified"))
        pd = est.group_delay("phase-difference")
        n_pd = int(np.count_nonzero(np.isfinite(pd.samples)))
        if d >= per // 4:
            checks.append(exact(f"D = {d} >= P/4: phase-difference reports no value (step > max_phase_step_rad)",
                                n_pd, 0, "bins"))
        else:
            dw = 2.0 * math.pi / per
            checks.append(check(f"D = {d} < P/4: phase-difference value", "samples", _gd_abs_error(pd, d), None,
                                TK("max", "gd_absolute_numerical_accuracy_samples", "samples", J_ABS),
                                "construction"))
    b, a = R.rbj_biquad("highpass", 15000.0, FS, 0.707)
    est = transfer.estimate_periodic(xp, P.iir_filter(b, a, x), FS)
    k = np.arange(per // 2 - 8, per // 2 + 1)
    href = R.rational_response(b, a, est.omega[k])
    err = float(np.max(np.abs(est.H[k] - href)) / np.max(np.abs(href)))
    checks.append(check("high-pass 15 kHz: H over the last 9 bins up to Nyquist", "ratio", err, None,
                        TK("max", "tf_complex_rel", "ratio", J_CPLX), "RBJ high-pass (direct summation)"))
    checks.append(exact("Nyquist bin valid", transfer.REASONS[int(est.reasons[per // 2])], "valid"))
    return CaseBody({"P": per, "delays": [2047, 2048, 1023], "fs": FS}, checks, {"x_period": xp})


@case("LAB-TF-033", "High Q, sharp phase and a severe null: RBJ peaking Q = 30 (+12 dB), second-order all-pass with "
      "pole radius 0.999 and RBJ notch Q = 50 at 7 kHz - response, phase, phase steps and group delay against the "
      "closed form (LAB-M2-009)", area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="reference.transfer.rational_* and zpk_* (direct summation)")
def tf_extremes() -> CaseBody:
    per = 4096
    _, _, xp = multisine_period(per)
    x = np.tile(xp, 12)
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    r, f0 = 0.999, 3000.0
    th = 2.0 * math.pi * f0 / FS
    a_ap = np.array([1.0, -2.0 * r * math.cos(th), r * r])
    b_ap = a_ap[::-1].copy()
    devices = {"peaking Q 30": R.rbj_biquad("peaking", 2000.0, FS, 30.0, 12.0),
               "all-pass r 0.999": (b_ap, a_ap),
               "notch Q 50": R.rbj_biquad("notch", 7000.0, FS, 50.0)}
    # All three responses ring longer than P/4 (|h(P/2)| ~ 8e-5 for Q 30, 5e-4 for the all-pass, the notch rings at
    # its null), so the IR ramp is time-aliased: it must flag itself; the phase-difference checks carry accuracy.
    for name, (b, a) in devices.items():
        est = transfer.estimate_periodic(xp, P.iir_filter(b, a, x), FS, warmup_periods=8)
        c, m = tf_checks(est, lambda w, b=b, a=a: R.rational_response(b, a, w),
                         lambda w, b=b, a=a: R.rational_group_delay(b, a, w), f"{name} (direct summation)",
                         label=name, ramp=False)
        c2, m2 = _ramp_self_report(est, lambda w, b=b, a=a: R.rational_group_delay(b, a, w), name, True,
                                   "response longer than P/4")
        checks += c + c2
        meas.update(m)
        meas.update(m2)
        meas[name + ": bins_conditioned"] = int(np.count_nonzero(conditioned(est, R.rational_response(b, a,
                                                                                                    est.omega))))
    return CaseBody({"P": per, "warm-up periods": 8, "devices": list(devices), "fs": FS}, checks, {"x_period": xp},
                    measurements=meas)


@case("LAB-TF-034", "Short and long aperiodic captures on the revision-2 default grid: 256-sample and 2^18-sample "
      "impulse records through a one-pole low-pass; both group-delay methods absolute and correct (LAB-M2-009)",
      area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.onepole_* (closed form)")
def tf_short_long() -> CaseBody:
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    a = 0.5
    for L in (256, 1 << 18):
        x = np.zeros(L)
        x[0] = 1.0
        est = transfer.estimate_aperiodic(x, P.onepole_lowpass(x, a), FS)
        checks.append(exact(f"L = {L}: default N = next_pow2(4 L)", est.n_fft, transfer.next_pow2(4 * L), "samples"))
        c, m = tf_checks(est, lambda w: R.onepole_lowpass_response(a, w),
                         lambda w: R.onepole_lowpass_group_delay(a, w), "one-pole low-pass (closed form)",
                         label=f"L = {L}", ramp=True)
        checks += c
        meas.update(m)
        for method in ("phase-difference", "ir-ramp"):
            checks.append(exact(f"L = {L}, {method}: absolute", est.group_delay(method).absolute, True))
    return CaseBody({"device": f"one-pole low-pass a = {a}", "lengths": [256, 1 << 18], "fs": FS}, checks, {},
                    measurements=meas)


# ============================================================================ E1: near-null characterisation

@case("LAB-TF-035", "Characterisation (E1): the LAB-TF-011 notch (RBJ 1 kHz, Q 5) on the revision-2 default grid "
      "N = 2^17. The IR-ramp error stays within its bound except on the two bins straddling the unit-circle zero, "
      "where the near-null rounding is largest; the values are recorded, the historical bound is not widened",
      area="TF", kind="analytic", dsp_ids=("DSP-002", "DSP-004"),
      provenance="reference.transfer.rational_group_delay (direct summation); zero location by construction")
def tf_notch_fine_grid() -> CaseBody:
    from dsp_lab.runner.cases_m2_1 import N_IMP, aperiodic_run, impulse_stimulus
    b, a = R.rbj_biquad("notch", 1000.0, FS, 5.0, 0.0)
    out: dict[str, Any] = {}
    checks: list[Any] = []
    for label, n_fft in (("documented grid N = 2^16", N_IMP), ("default grid", None)):
        x, y, est = aperiodic_run(lambda s: P.iir_filter(b, a, s), n_fft=n_fft)
        w = est.omega
        tau = R.rational_group_delay(b, a, w)
        cond = conditioned(est, R.rational_response(b, a, w))
        g = est.group_delay("ir-ramp")
        err = np.where(np.isfinite(g.samples) & cond, np.abs(g.samples - tau), 0.0)
        k0 = 1000.0 * est.n_fft / FS
        near = np.zeros(est.bins, dtype=bool)
        near[[int(math.floor(k0)), int(math.ceil(k0))]] = True
        kmax = int(np.argmax(err))
        kf = int(round(1004.8828125 * est.n_fft / FS))
        out[label] = {"n_fft": est.n_fft, "worst_error_samples": float(err[kmax]), "worst_bin": kmax,
                      "worst_bin_hz": kmax * FS / est.n_fft, "worst_bin_from_zero_bins": kmax - k0,
                      "abs_H_db_at_worst_bin": 20.0 * math.log10(abs(est.H[kmax])),
                      "max_error_away_from_the_two_bins_samples": float(np.max(err[~near])),
                      "error_at_1004.8828125_hz": float(err[kf]),
                      "qualification": g.qualification.get("status")}
        if n_fft is None:
            checks += [
                exact("default grid: N = 2^17", est.n_fft, 1 << 17, "samples"),
                check("default grid: IR-ramp error away from the two bins straddling the zero", "samples",
                      float(np.max(err[~near])), None, TK("max", "gd_ir_ramp_samples", "samples", J_RAMP),
                      "closed form (direct summation)"),
                exact("default grid: the largest IR-ramp error is on a bin straddling the zero (near-null rounding)",
                      bool(near[kmax]), True),
                exact("aperiodic capture: no circular assignment, qualification not required",
                      g.qualification.get("status"), "not_required"),
            ]
    return CaseBody({"device": "RBJ notch f0 = 1 kHz, Q = 5", "record": "unit impulse, 2^15 samples", "fs": FS},
                    checks, {}, measurements=out)


# ============================================================================ E3: IR-ramp qualification fixtures

def _echo_device(taps: list[tuple[int, float]]):
    return (lambda s: P.echoes(s, taps, 0.0))


@case("LAB-TF-037", "IR-ramp qualification with delayed secondary arrivals (E3): direct path at 37 and an echo at 537 "
      "(inside P/4) are qualified and accurate; an echo at 1537 (between P/4 and P/2) cannot be told from one at "
      "1537 - P, so the result is not qualified and carries no value, while its raw values are kept; an aperiodic "
      "capture of the same device is absolute and accurate", area="TF", kind="analytic",
      dsp_ids=("DSP-002", "DSP-004"), provenance="reference.transfer.echo_coefficients + rational_group_delay")
def tf_secondary_arrivals() -> CaseBody:
    per = 4096
    _, _, xp = multisine_period(per)
    x = np.tile(xp, 5)
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    for d2, qualified in ((537, True), (1537, False)):
        taps = [(37, 1.0), (d2, 0.5)]
        bref = R.echo_coefficients(taps, 0.0)
        est = transfer.estimate_periodic(xp, _echo_device(taps)(x), FS)
        g = est.group_delay("ir-ramp")
        tau = R.rational_group_delay(bref, [1.0], est.omega)
        raw_err = float(np.nanmax(np.abs(g.raw_samples - tau)))
        meas[f"echo {d2}"] = {"qualification": g.qualification, "raw_error_samples": raw_err}
        checks.append(check(f"echo at {d2}: computed IR-ramp values vs closed form", "samples", raw_err, None,
                            TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "closed form (direct summation)"))
        if qualified:
            checks += [exact(f"echo at {d2} (< P/4): qualified", g.qualification.get("status"), "qualified"),
                       check(f"echo at {d2}: reported values vs closed form", "samples",
                             float(np.nanmax(np.abs(g.samples - tau))), None,
                             TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "closed form")]
        else:
            checks += [exact(f"echo at {d2} (P/4 < t < P/2): not qualified", g.qualification.get("status"),
                             "unqualified"),
                       exact(f"echo at {d2}: no reported IR-ramp value", int(np.count_nonzero(np.isfinite(g.samples))),
                             0, "bins"),
                       exact(f"echo at {d2}: result labelled modulo P", (g.absolute, g.modulus_samples) ==
                             (False, float(per)), True)]
    # the ambiguous device captured aperiodically: absolute time axis, no qualification needed, accurate
    taps = [(37, 1.0), (1537, 0.5)]
    xi = np.zeros(1 << 13)
    xi[0] = 1.0
    ea = transfer.estimate_aperiodic(xi, _echo_device(taps)(xi), FS)
    ga = ea.group_delay("ir-ramp")
    tau = R.rational_group_delay(R.echo_coefficients(taps, 0.0), [1.0], ea.omega)
    checks += [exact("aperiodic capture: absolute, qualification not required",
                     (ga.absolute, ga.qualification.get("status")) == (True, "not_required"), True),
               check("aperiodic capture: IR-ramp group delay vs closed form", "samples",
                     float(np.nanmax(np.abs(ga.samples - tau))), None,
                     TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "closed form")]
    return CaseBody({"P": per, "devices": ["1.0 at 37 + 0.5 at 537", "1.0 at 37 + 0.5 at 1537"], "fs": FS},
                    checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-038", "Circularly aliased responses (E3): an arrival at P + 100 folds exactly onto t = 100, so the "
      "wrap criterion qualifies it and the IR-ramp value equals that of the folded device - the criterion is not an "
      "error bound; only the modulo-P label (absolute: false) and an aperiodic capture reveal the true arrival. A "
      "feedback comb (D = 1000, g = 0.8) ringing far beyond P is not qualified", area="TF", kind="analytic",
      dsp_ids=("DSP-002", "DSP-003", "DSP-004"), provenance="reference.transfer (echo and comb closed forms)")
def tf_circular_aliasing() -> CaseBody:
    per = 4096
    _, _, xp = multisine_period(per)
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    taps = [(0, 1.0), (per + 100, 0.5)]
    folded = [(0, 1.0), (100, 0.5)]
    x = np.tile(xp, 6)
    est = transfer.estimate_periodic(xp, _echo_device(taps)(x), FS, warmup_periods=3)
    g = est.group_delay("ir-ramp")
    w = est.omega
    tau_true = R.rational_group_delay(R.echo_coefficients(taps, 0.0), [1.0], w)
    tau_fold = R.rational_group_delay(R.echo_coefficients(folded, 0.0), [1.0], w)
    dev_true = float(np.nanmax(np.abs(g.samples - tau_true)))
    meas["fold"] = {"qualification": g.qualification, "max_deviation_from_absolute_device_samples": dev_true}
    checks += [
        exact("arrival at P + 100: wrap criterion qualifies the folded response", g.qualification.get("status"),
              "qualified"),
        check("arrival at P + 100: IR-ramp value = group delay of the folded device (1.0 at 0, 0.5 at 100)",
              "samples", float(np.nanmax(np.abs(g.samples - tau_fold))), None,
              TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "closed form of the folded device"),
        exact("arrival at P + 100: deviation from the absolute device's group delay is large (> 1 sample): the "
              "qualified value is not within any error bound of the true delay", dev_true > 1.0, True),
        exact("arrival at P + 100: result labelled modulo P", (g.absolute, g.modulus_samples) == (False, float(per)),
              True),
    ]
    xi = np.zeros(1 << 14)
    xi[0] = 1.0
    ea = transfer.estimate_aperiodic(xi, _echo_device(taps)(xi), FS)
    ga = ea.group_delay("ir-ramp")
    ir = impulse.deconvolve(ea)
    checks += [
        check("aperiodic capture: IR-ramp group delay of the absolute device", "samples",
              float(np.nanmax(np.abs(ga.samples - R.rational_group_delay(R.echo_coefficients(taps, 0.0), [1.0],
                                                                       ea.omega)))), None,
              TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "closed form"),
        ir_check("aperiodic capture: IR shows the arrival at P + 100 (closed-form IR)", ir.causal,
                 R.echo_coefficients(taps, 0.0), ir.diagnostics["regularization_bias_max_valid"]),
    ]
    # feedback comb y = x + 0.8 y[n - 1000]: h[1000 m] = 0.8^m, still 0.33 at m = 5 (> P); 10 warm-up periods
    # bring it to a periodic steady state (period deviation about -87 dB)
    D, gc = 1000, 0.8
    ac = np.zeros(D + 1)
    ac[0], ac[D] = 1.0, -gc
    xc = np.tile(xp, 14)
    ec = transfer.estimate_periodic(xp, P.feedback_comb(xc, D, gc), FS, warmup_periods=10)
    gcmb = ec.group_delay("ir-ramp")
    raw_err = float(np.nanmax(np.abs(gcmb.raw_samples - R.rational_group_delay([1.0], ac, ec.omega))))
    meas["comb"] = {"qualification": gcmb.qualification, "raw_error_samples": raw_err}
    checks += [
        exact("feedback comb ringing beyond P: not qualified", gcmb.qualification.get("status"), "unqualified"),
        exact("feedback comb: no reported IR-ramp value", int(np.count_nonzero(np.isfinite(gcmb.samples))), 0, "bins"),
        exact("feedback comb: raw values kept (and wrong by more than 1 sample)",
              bool(np.any(np.isfinite(gcmb.raw_samples))) and raw_err > 1.0, True),
    ]
    return CaseBody({"P": per, "devices": ["1.0 at 0 + 0.5 at P + 100", "feedback comb D = 1000, g = 0.8"],
                     "fs": FS}, checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-039", "Near-null response bins (E3): RBJ notch, Q 2, with its unit-circle zero 0.001 bin from bin 85 "
      "of P = 4096. The wrap bound grows as 1/|H|, so only bin 85 (|H| about -87 dB) is not qualified - and its "
      "IR-ramp value does miss the IR-ramp bound - while every qualified value meets it", area="TF", kind="analytic",
      dsp_ids=("DSP-002", "DSP-004"), provenance="reference.transfer.rational_group_delay (direct summation)")
def tf_near_null_qualification() -> CaseBody:
    per, q0 = 4096, 2.0
    k_zero = 85.001
    f0 = k_zero * FS / per
    b, a = R.rbj_biquad("notch", f0, FS, q0)
    _, _, xp = multisine_period(per)
    est = transfer.estimate_periodic(xp, P.iir_filter(b, a, np.tile(xp, 6)), FS, warmup_periods=2)
    g = est.group_delay("ir-ramp")
    q = g.qualification
    tau = R.rational_group_delay(b, a, est.omega)
    ev = np.isfinite(g.raw_samples)
    qm = np.isfinite(g.samples)
    unq = np.nonzero(ev & ~qm)[0]
    err = np.abs(g.raw_samples - tau)
    meas = {"qualification": q, "unqualified_bins": unq.tolist(),
            "abs_H_db_at_unqualified_bins": [20.0 * math.log10(abs(est.H[k])) for k in unq],
            "raw_error_at_unqualified_bins_samples": [float(err[k]) for k in unq],
            "max_error_qualified_bins_samples": float(np.max(err[qm]))}
    checks = [
        exact("partially qualified", q.get("status"), "partially_qualified"),
        exact("the only unqualified bin is the one nearest the zero (bin 85)",
              unq.size == 1 and int(unq[0]) == 85, True),
        exact("the rejected value is unreliable: its error exceeds the IR-ramp bound",
              bool(err[85] > K("gd_ir_ramp_samples")), True),
        check("qualified bins: IR-ramp value vs closed form", "samples", meas["max_error_qualified_bins_samples"],
              None, TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), "closed form (direct summation)"),
    ]
    return CaseBody({"device": f"RBJ notch f0 = {f0:.6f} Hz (bin {k_zero}), Q = {q0:g}", "P": per,
                     "warm-up periods": 2, "fs": FS}, checks, {"x_period": xp}, measurements=meas)


# ============================================================================ acceptance review (2026-12-01)

def _delay_spectrum(n_fft: int, d: float) -> np.ndarray:
    """One-sided spectrum of a pure delay of d samples, by direct evaluation of e^{-j w d} (independent of any
    FFT and of the analyzer)."""
    k = np.arange(n_fft // 2 + 1, dtype=np.float64)
    return np.exp(-2j * math.pi * k * d / n_fft)


@case("LAB-TF-040", "Phase-difference boundary (LAB-M2-011): pure delays at and around the quarter period, positive "
      "and negative, are reported with the right sign or not at all; the review counterexample (N = 4096, D = 1536, "
      "steps of -135 deg, a permitted max_phase_step_rad of 2.4 rad) gives 1536, not -512; steps one sample either "
      "side of a configured boundary are accepted and rejected", area="TF", kind="analytic",
      dsp_ids=("DSP-002",), provenance="construction: a pure delay D has phase -w D and adjacent step -2 pi D / N")
def tf_phase_difference_boundary() -> CaseBody:
    n = 4096
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    valid = np.ones(n // 2 + 1, dtype=bool)
    acc = TK("max", "gd_absolute_numerical_accuracy_samples", "samples", J_ABS)

    def run(d: float, ms: float) -> np.ndarray:
        return transfer.group_delay_phase_difference(_delay_spectrum(n, d), valid, n, ms)

    # default step pi/2: representative range |tau| <= N/4 = 1024, measured through the periodic estimator
    per = n
    _, _, xp = multisine_period(per)
    for d in (1023, 1024, 1025, -1023, -1024, -1025):
        y = P.delay(np.tile(xp, 7), d % per + per)[per:per + 5 * per]
        g = transfer.estimate_periodic(xp, y, FS, warmup_periods=1).group_delay("phase-difference")
        v = g.samples[np.isfinite(g.samples)]
        meas[f"periodic D = {d}"] = {"bins_reported": int(v.size), "min": float(v.min()) if v.size else None,
                                     "max": float(v.max()) if v.size else None}
        if abs(d) < n // 4:
            checks.append(exact(f"periodic D = {d} (inside N/4): reported on every interior bin", int(v.size),
                                per // 2 - 1, "bins"))
            checks.append(check(f"periodic D = {d}: every reported value equals {d}", "samples",
                                float(np.max(np.abs(v - d))), None, acc, "construction"))
        elif abs(d) == n // 4:
            # Exactly at the boundary the adjacent step equals max_phase_step_rad, so rounding decides per bin
            # whether it is accepted (LIM-64; macOS arm64 accepted 1985 and 2017 of 2047 bins, Linux 2047 and
            # 2045). The property that matters is that no accepted value is wrong or of the opposite sign.
            checks.append(exact(f"periodic D = {d} (exactly N/4): no reported value of the opposite sign",
                                bool(np.all(np.sign(v) == np.sign(d))), True))
            checks.append(check(f"periodic D = {d}: every reported value equals {d} (vacuous if rounding rejects "
                                "every bin)", "samples", float(np.max(np.abs(v - d))) if v.size else 0.0, None, acc,
                                "construction"))
        else:
            checks.append(exact(f"periodic D = {d}: beyond N/4, no value reported", int(v.size), 0, "bins"))
    # review counterexample and a configured boundary: the function with an explicit max_step
    ms = 2.4                                            # 137.5 deg, inside the permitted (0, pi)
    t = run(1536, ms)
    meas["D = 1536, max_step 2.4 rad"] = {"bins": int(np.count_nonzero(np.isfinite(t))),
                                          "min": float(np.nanmin(t)), "max": float(np.nanmax(t))}
    checks.append(check("D = 1536, max_step 2.4 rad: every value equals 1536 (revisions 1-3: -512)", "samples",
                        float(np.nanmax(np.abs(t - 1536.0))), None, acc, "construction"))
    r = ms * n / (2.0 * math.pi)                        # 1564.56 samples
    for d, inside in ((1564, True), (1565, False), (-1564, True), (-1565, False)):
        t = run(d, ms)
        k = int(np.count_nonzero(np.isfinite(t)))
        if inside:
            checks.append(check(f"max_step 2.4 rad (range {r:.2f}): D = {d} accepted and correct", "samples",
                                float(np.nanmax(np.abs(t - d))), None, acc, "construction"))
        else:
            checks.append(exact(f"max_step 2.4 rad (range {r:.2f}): D = {d} rejected on every bin", k, 0, "bins"))
    t = run(1536, 3.0 * math.pi / 4.0)                  # configured step exactly equal to the true step
    f = t[np.isfinite(t)]
    meas["D = 1536, max_step exactly 3 pi / 4"] = {"bins": int(f.size)}
    checks.append(exact("max_step exactly equal to the true step (3 pi / 4): every reported value is 1536 or none "
                        "is reported (rounding decides acceptance, never the value)",
                        bool(f.size == 0 or np.max(np.abs(f - 1536.0)) <= K("gd_absolute_numerical_accuracy_samples")),
                        True))
    return CaseBody({"N": n, "delays": "+-1023, +-1024, +-1025 (periodic); 1536 and +-1564, +-1565 (direct)",
                     "fs": FS}, checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-N11", "Zero-mean periodic stationarity (LAB-M2-012): analysed periods of opposite sign cancel to a "
      "zero mean while each carries signal - NON_STATIONARY, not a perfect -inf dB; a silent capture is reported "
      "as silent (not assessable); global and per-bin states agree", area="TF", kind="negative",
      dsp_ids=("DSP-001",), provenance="construction")
def tfn_zero_mean_periods() -> CaseBody:
    per = 2048
    _, _, xp = multisine_period(per)
    opp = np.tile(xp, 5) * np.repeat([1.0, -1.0, 1.0, -1.0, 1.0], per)     # warm-up + 4 opposing periods
    odd = np.tile(xp, 4) * np.repeat([1.0, -1.0, 1.0, -1.0], per)         # warm-up + 3: mean x / 3
    # diagnostic run: global check not enforced and no minimum of valid bins, to read the per-bin states
    e_opp = transfer.estimate_periodic(xp, opp, FS, strict=False, min_valid_bins=0)
    e_sil = transfer.estimate_periodic(xp, np.zeros(5 * per), FS)
    e_ok = transfer.estimate_periodic(xp, np.tile(xp, 5), FS)
    so, ss, sk = (e.diagnostics["stationarity"]["global_state"] for e in (e_opp, e_sil, e_ok))
    po, ps = e_opp.diagnostics["per_bin_stationarity"], e_sil.diagnostics["per_bin_stationarity"]
    exc = int(np.count_nonzero(e_opp.excitation_db >= config.active().validity("transfer",
                                                                               "excitation_threshold_db")))
    checks = [
        expect_error("opposing periods, even count: strict estimate refuses (periods cancel)",
                     lambda: transfer.estimate_periodic(xp, opp, FS), errors.NON_STATIONARY, "periods cancel"),
        exact("opposing periods: global state", so, "zero_mean_with_variation"),
        exact("opposing periods: global deviation is +inf, not -inf",
              e_opp.diagnostics["max_period_deviation_db"] == math.inf, True),
        exact("opposing periods: every excited bin non-stationary (per bin agrees)", po["bins_non_stationary"], exc,
              "bins"),
        expect_error("opposing periods, odd count (mean x / 3): refused as non-stationary",
                     lambda: transfer.estimate_periodic(xp, odd, FS), errors.NON_STATIONARY, "periods differ"),
        exact("silent capture: global state", ss, "silent"),
        exact("silent capture: no deviation value (not assessable)",
              e_sil.diagnostics["max_period_deviation_db"] is None, True),
        exact("silent capture: every excited bin silent, none non-stationary (per bin agrees)",
              (ps["bins_silent"], ps["bins_non_stationary"]) == (exc, 0), True),
        exact("ordinary periods: global state", sk, "nonzero_mean"),
    ]
    return CaseBody({"P": per, "captures": ["periods x, -x, x, -x after one warm-up", "silent", "x repeated"],
                     "fs": FS}, checks, {"x_period": xp},
                    measurements={"opposing": e_opp.diagnostics["stationarity"], "silent":
                                  e_sil.diagnostics["stationarity"], "ordinary": e_ok.diagnostics["stationarity"]})


@case("LAB-TF-N12", "Silent and zero-energy responses (LAB-M2-013, M2.1 part): a silent capture gives an "
      "explicitly absent impulse-response peak - no arrival at t = 0 - for direct, aperiodic and periodic "
      "reconstruction, raw and validated responses are kept, and a genuine arrival at t = 0 is still reported",
      area="TF", kind="negative", dsp_ids=("DSP-003",), provenance="construction")
def tfn_absent_peak() -> CaseBody:
    L = 4096
    x = np.zeros(L)
    x[0] = 1.0
    per = 2048
    _, _, xp = multisine_period(per)
    irs = {"direct impulse": impulse.direct_impulse(x, np.zeros(L), FS),
           "aperiodic deconvolution": impulse.deconvolve(transfer.estimate_aperiodic(x, np.zeros(L), FS)),
           "periodic deconvolution": impulse.deconvolve(transfer.estimate_periodic(xp, np.zeros(5 * per), FS))}
    checks: list[Any] = []
    meas: dict[str, Any] = {}
    for name, ir in irs.items():
        dg = ir.diagnostics
        meas[name] = {k: dg.get(k) for k in ("peak_present", "peak_time_samples", "peak_value", "raw_peak_present",
                                              "raw_peak_time_samples")}
        checks += [exact(f"{name}: peak absent", dg["peak_present"], False),
                   exact(f"{name}: no peak time and no peak value",
                         (dg["peak_time_samples"], dg["peak_value"]) == (None, None), True),
                   exact(f"{name}: raw response kept (zero energy)", float(np.dot(ir.raw, ir.raw)), 0.0)]
        if ir.method != "direct-impulse":
            checks += [exact(f"{name}: raw peak absent too", dg["raw_peak_present"], False),
                       exact(f"{name}: validated response kept", ir.validated is not None, True)]
    ok = impulse.direct_impulse(x, x.copy(), FS)
    checks += [exact("identity device: peak present", ok.diagnostics["peak_present"], True),
               exact("identity device: genuine arrival at t = 0 still reported", ok.diagnostics["peak_time_samples"],
                     0, "samples")]
    return CaseBody({"captures": "silent (all zeros); identity control", "fs": FS}, checks, {"x": x},
                    measurements=meas)


@case("LAB-TF-N13", "Cause of too few usable bins (M2.1 maintenance V-1): a non-strict periodic estimate whose "
      "excited bins all vary between periods is NON_STATIONARY, not INSUFFICIENT_EXCITATION; a capture buried in the "
      "noise reference is LOW_SNR; an output unrelated to the input is LOW_COHERENCE (Welch); an unexcited stimulus "
      "is still INSUFFICIENT_EXCITATION; with a gap and time variance together the excited bins decide; a silent "
      "capture is not an error", area="TF", kind="negative", dsp_ids=("DSP-001",),
      provenance="construction: sign-alternating and amplitude-modulated periods, independent noise, a single tone")
def tf_loss_diagnostics() -> CaseBody:
    per = PER
    _, _, xp = multisine_period(per)
    _, _, xg = multisine_period(per, gap=(300, 600))
    _, _, xt = multisine_period(per, k_only=100)
    rng = np.random.default_rng(1313)
    alt = np.repeat([1.0, 1.0, -1.0, 1.0, -1.0], per)
    am = np.repeat([1.0, 1.0, 0.9, 1.1, 1.0], per)
    ref = "construction; precedence transfer.DIAGNOSTIC_PRECEDENCE"
    xn = 0.25 * rng.standard_normal(1 << 15)
    yn = 0.25 * rng.standard_normal(1 << 15)
    checks = [
        expect_error("non-strict, periods of alternating sign", lambda: transfer.estimate_periodic(
            xp, np.tile(xp, REPEATS) * alt, FS, strict=False), errors.NON_STATIONARY, ref),
        expect_error("non-strict, amplitude-modulated periods", lambda: transfer.estimate_periodic(
            xp, np.tile(xp, REPEATS) * am, FS, strict=False), errors.NON_STATIONARY, ref),
        expect_error("strict, periods of alternating sign (unchanged)", lambda: transfer.estimate_periodic(
            xp, np.tile(xp, REPEATS) * alt, FS), errors.NON_STATIONARY, ref),
        expect_error("capture 80 dB below its noise reference", lambda: transfer.estimate_periodic(
            xp, np.tile(xp, REPEATS) * 1e-4, FS, noise=rng.standard_normal(REPEATS * per)), errors.LOW_SNR, ref),
        expect_error("Welch, output independent of the input", lambda: transfer.estimate_cross_spectral(
            xn, yn, FS), errors.LOW_COHERENCE, ref),
        expect_error("single tone (one excited bin, unchanged)", lambda: transfer.estimate_periodic(
            xt, np.tile(xt, REPEATS), FS), errors.INSUFFICIENT_EXCITATION, ref),
        expect_error("non-strict, gap 300..599 and alternating sign", lambda: transfer.estimate_periodic(
            xg, np.tile(xg, REPEATS) * alt, FS, strict=False), errors.NON_STATIONARY, ref)]
    meas: dict[str, Any] = {}
    try:
        transfer.estimate_periodic(xg, np.tile(xg, REPEATS) * alt, FS, strict=False)
    except Exception as exc:                                             # recorded for the report
        d = getattr(exc, "details", {})
        meas["gap + alternating sign"] = {"reason_counts": d.get("reason_counts"), "primary": d.get("primary_reason")}
        cnt = d.get("reason_counts") or {}
        checks.append(exact("gap + alternating sign: 300 bins not excited, the rest non-stationary, none valid",
                            (cnt.get("not_excited"), cnt.get("non_stationary"), cnt.get("valid"))
                            == (300, per // 2 + 1 - 300, 0), True))
    silent = transfer.estimate_periodic(xp, np.zeros(REPEATS * per), FS)
    checks.append(exact("silent capture: no error, stationarity 'silent'",
                        silent.diagnostics["stationarity"]["global_state"], "silent"))
    return CaseBody({"stimulus": "multisine period 4096 (full, gap 300..599, single tone at 100); white noise",
                     "fs": FS}, checks, {"x_period": xp}, measurements=meas)


# M2.2 secondary paths and residual echoes (LAB-SP-*), pinned to configuration 5.0.0
from dsp_lab.runner import cases_m2_2 as _cases_m2_2  # noqa: E402,F401

# M2.3 Stage B spectral line measurement (LAB-LINE-*), pinned to candidate configuration 8.0.0
from dsp_lab.runner import cases_m2_3 as _cases_m2_3  # noqa: E402,F401

# M2.3 Stage C aliasing identification and LIM-101 enforcement (LAB-ALIAS-*), pinned to candidate configuration 8.0.0
from dsp_lab.runner import cases_m2_3_stage_c as _cases_m2_3_stage_c  # noqa: E402,F401

# M2.3 Stage D oscillator reference models (LAB-OSC-*), pinned to candidate configuration 8.0.0
from dsp_lab.runner import cases_m2_3_stage_d as _cases_m2_3_stage_d  # noqa: E402,F401

# M2.3 Stage E nonlinear and quantiser aliasing, image role (LAB-NLA-*), pinned to candidate configuration 8.0.0
from dsp_lab.runner import cases_m2_3_stage_e as _cases_m2_3_stage_e  # noqa: E402,F401

# M2.4 resampling measurement (LAB-RS-*), deterministic criteria, pinned to candidate configuration 8.0.0
from dsp_lab.runner import cases_m2_4 as _cases_m2_4  # noqa: E402,F401

# M2.5 nonlinear measurement (LAB-NL-*), deterministic criteria, pinned to candidate configuration 8.0.0
from dsp_lab.runner import cases_m2_5 as _cases_m2_5  # noqa: E402,F401
