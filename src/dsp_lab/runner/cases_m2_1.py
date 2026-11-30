"""M2.1 lab self-validation: transfer functions, phase, group delay and impulse
responses (LAB-TF-001 .. LAB-TF-025 analytic fixtures, LAB-TF-N01 .. negative
fixtures with deliberately defective processors).

Independence: devices are mock processors (dsp_lab.signals.processors,
time-domain recursion); measurements use dsp_lab.analysis.{transfer,
impulse, linearity} (FFT-based); expected values come from
dsp_lab.reference.transfer (closed forms, direct summation, pole-zero
products, partial fractions) or from construction. SciPy is not used here.

Tolerance scope for phase, magnitude-in-dB and group-delay checks: bins whose
reference magnitude is within ``tf_conditioned_range_db`` (60 dB) of the
maximum ("conditioned bins"). The complex-response check covers every valid
bin. A-priori justifications are given with each tolerance (docs/
MEASUREMENT_MATHEMATICS.md "M2.1 tolerances").

This module is imported at the end of dsp_lab.runner.cases, so the cases are
registered whenever the M1 registry is.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any, Callable

import numpy as np

from dsp_lab import config, errors
from dsp_lab.analysis import impulse, linearity, transfer
from dsp_lab.reference import analytic as ref1
from dsp_lab.reference import transfer as R
from dsp_lab.runner.cases import J_EXACT, K, T, TK, policy_check
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.runner.policy import FAIL
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

FS = 48000.0
L_IMP = 1 << 15          # aperiodic impulse record (stimulus and capture length); N_fft = 2^16
N_IMP = 1 << 16          # documented DFT length of the L_IMP record (LAB-TF-011 keeps it; see tf_notch)
PER = 4096               # periodic stimulus period; 1 warm-up + 4 analysed periods
REPEATS = 5

J_CPLX = ("float64 FFT error ~ log2(N) eps max|Y| (~1e-14 relative for N <= 2^17), amplified by max|X|/|X[k]| <= "
          "1e3 at the -60 dB excitation threshold (<= ~1e-11); time-domain recursion rounding of the device adds "
          "~n eps. Bound 1e-9 of max|H_ref| leaves >= 100x margin.")
J_DB = ("Implied by the complex bound: on bins within 60 dB of the maximum the relative error is <= 1e-9 x 1e3 = "
        "1e-6, i.e. <= 8.7e-6 dB; bound 1e-5 dB.")
J_PH = "Implied by the complex bound: relative error <= 1e-6 on conditioned bins gives <= 1e-6 rad."
J_STEP = "A phase step is the difference of two phases, each within 1e-6 rad: bound 2e-6 rad."
J_GD = ("Implementation check of the phase-difference method against the SAME operator applied to the closed-form "
        "phase (exact central difference): two phases each within tf_phase_rad, divided by 2 dw, give the bound "
        "tf_phase_rad / dw samples (dw = 2 pi / N). The method's discretisation error against the analytic group "
        "delay is a property of the method and resolution; it is reported as a measurement, and the exact IR-ramp "
        "method is checked against the analytic group delay.")
J_RAMP = ("IR-ramp method: tau = Re{DFT(n h)/DFT(h)} has no differentiation error for a response that fits the "
          "buffer; rounding ~ N eps |n h| / |H| on conditioned bins. Bound 1e-6 samples.")
J_IR = ("Impulse response vs closed form: device recursion rounding ~ n eps |h| (< 1e-13 over the compared "
        "span) plus, for deconvolution, the reported regularisation bias times ||h_ref||_1 (|IDFT(H (W-1))| <= "
        "max|W-1| sum|h|). Floor 1e-12.")


# ============================================================================ stimuli (cached)

def impulse_stimulus(n: int = L_IMP, index: int = 0) -> np.ndarray:
    x = np.zeros(n)
    x[index] = 1.0
    return x


@lru_cache(maxsize=None)
def _multisine(period: int, nyquist: bool, dc: bool, gap: tuple[int, int] | None, k_only: int | None
               ) -> tuple[tuple[float, ...], tuple[float, ...], np.ndarray]:
    if k_only is not None:
        amp = [0.0] * (period // 2 + 1)
        ph = [0.0] * (period // 2 + 1)
        amp[k_only] = 0.25 * math.sqrt(2.0)
    else:
        k_hi = period // 2 if nyquist else period // 2 - 1
        amp, ph = gen.multisine_components(period, 1, k_hi, rms=0.25, include_dc=dc, gap=gap)
    xp = gen.multisine(period, period, amp, ph)
    xp.setflags(write=False)
    return tuple(amp), tuple(ph), xp


def multisine_period(period: int = PER, *, nyquist: bool = True, dc: bool = True,
                     gap: tuple[int, int] | None = None, k_only: int | None = None
                     ) -> tuple[tuple[float, ...], tuple[float, ...], np.ndarray]:
    return _multisine(period, nyquist, dc, gap, k_only)


def periodic_run(device: Callable[[np.ndarray], np.ndarray], **ms) -> tuple[np.ndarray, np.ndarray,
                                                                          transfer.TransferEstimate]:
    _, _, xp = multisine_period(**ms)
    x = np.tile(xp, REPEATS)
    y = device(x)
    return xp, y, transfer.estimate_periodic(xp, y, FS)


def aperiodic_run(device: Callable[[np.ndarray], np.ndarray], x: np.ndarray | None = None,
                  n_fft: int | None = None) -> tuple[np.ndarray, np.ndarray, transfer.TransferEstimate]:
    """``n_fft`` None: the estimator's default grid (revision 2: N >= 4 max(len x, len y))."""
    x = impulse_stimulus() if x is None else x
    y = device(x)
    return x, y, transfer.estimate_aperiodic(x, y, FS, n_fft=n_fft)


# ============================================================================ check helpers

def excitation_amplification() -> float:
    """max|X| / |X[k]| at the excitation threshold (1e3 for -60 dB)."""
    return 10.0 ** (-float(config.active().validity("transfer", "excitation_threshold_db")) / 20.0)


def conditioned(est: transfer.TransferEstimate, Href: np.ndarray) -> np.ndarray:
    mag = np.abs(Href)
    v = est.magnitude_valid
    lim = float(np.max(mag[v])) * 10.0 ** (-K("tf_conditioned_range_db") / 20.0)
    return est.phase_valid & (mag >= lim)


def tf_checks(est: transfer.TransferEstimate, Hfun: Callable[[np.ndarray], np.ndarray],
              taufun: Callable[[np.ndarray], np.ndarray] | None, ref_name: str, *, label: str = "",
              ramp: bool = False) -> tuple[list, dict[str, Any]]:
    """Complex response, magnitude, wrapped phase, unwrap steps, group delay
    (phase difference: implementation and vs analytic; IR ramp optional;
    seconds) against the closed-form reference."""
    p = f"{label}: " if label else ""
    w = est.omega
    Href = Hfun(w)
    v = est.magnitude_valid
    cond = conditioned(est, Href)
    meas: dict[str, Any] = {}
    out = []
    cerr = float(np.max(np.abs(est.H[v] - Href[v])) / np.max(np.abs(Href[v])))
    out.append(check(p + "max |H - H_ref| / max |H_ref| over valid bins", "ratio", cerr, None,
                     TK("max", "tf_complex_rel", "ratio", J_CPLX), ref_name))
    dberr = float(np.max(np.abs(20.0 * np.log10(np.abs(est.H[cond]) / np.abs(Href[cond])))))
    out.append(check(p + "max magnitude error, conditioned bins", "dB", dberr, None,
                     TK("max", "tf_magnitude_db", "dB", J_DB), ref_name))
    pherr = float(np.max(np.abs(np.angle(est.H[cond] * np.conj(Href[cond])))))
    out.append(check(p + "max wrapped-phase error |angle(H conj H_ref)|, conditioned bins", "rad", pherr, None,
                     TK("max", "tf_phase_rad", "rad", J_PH), ref_name))
    unw, runs = est.phase_unwrapped_rad()
    step_err = 0.0
    for a, b in runs:
        if b - a > 1:
            sm = np.diff(unw[a:b])
            sr = np.angle(Href[a + 1:b] * np.conj(Href[a:b - 1]))
            c = cond[a + 1:b] & cond[a:b - 1]
            if np.any(c):
                step_err = max(step_err, float(np.max(np.abs(sm[c] - sr[c]))))
    out.append(check(p + "unwrapped-phase steps inside segments vs reference steps", "rad", step_err, None,
                     TK("max", "tf_phase_step_rad", "rad", J_STEP),
                     "principal value of angle(H_ref[k+1] conj H_ref[k])"))
    meas[p + "phase_segments"] = len(runs)
    meas[p + "max_complex_error_rel"] = cerr
    if taufun is not None:
        tau = taufun(w)
        gd = est.group_delay("phase-difference")
        dw = 2.0 * math.pi / est.n_fft
        g = np.isfinite(gd.samples) & cond
        cd = -np.angle(Hfun(w + dw) * np.conj(Hfun(w - dw))) / (2.0 * dw)
        tol_impl = K("tf_phase_rad") / dw
        impl = float(np.max(np.abs(gd.samples[g] - cd[g])))
        out.append(check(p + "group delay (phase difference) vs central difference of the analytic phase",
                         "samples", impl, None,
                         T("max", tol_impl, "samples", J_GD, key="tf_phase_rad / dw"), ref_name + " (phase)"))
        out.append(check(p + "group delay (phase difference) in seconds vs central difference / Fs", "s",
                         float(np.max(np.abs(gd.seconds[g] - cd[g] / FS))), None,
                         T("max", tol_impl / FS, "s", "Same bound as in samples, divided by Fs.",
                           key="tf_phase_rad / dw / Fs"), ref_name + " (phase) / Fs"))
        meas[p + "gd_phase_difference_impl_error_samples"] = impl
        meas[p + "gd_phase_difference_discretisation_samples"] = float(np.max(np.abs(cd[g] - tau[g])))
        meas[p + "gd_phase_difference_total_error_samples"] = float(np.max(np.abs(gd.samples[g] - tau[g])))
        meas[p + "gd_bins_evaluated"] = int(np.count_nonzero(g))
        if ramp:
            # The IR-ramp accuracy check verifies the computation, so it uses every computed value (raw_samples).
            # Since configuration 4.0.0 (E3) values from circular data are also qualified by their wrap
            # sensitivity; the status is recorded here and checked in the corrective-action fixtures.
            gr = est.group_delay("ir-ramp")
            vals = gr.raw_samples if gr.raw_samples is not None else gr.samples
            gg = np.isfinite(vals) & cond
            rerr = float(np.max(np.abs(vals[gg] - tau[gg])))
            out.append(check(p + "group delay (IR ramp, Smith) vs analytic group delay", "samples", rerr, None,
                             TK("max", "gd_ir_ramp_samples", "samples", J_RAMP), ref_name + " (tau)"))
            out.append(check(p + "group delay (IR ramp) in seconds vs analytic tau / Fs", "s",
                             float(np.max(np.abs(vals[gg] / FS - tau[gg] / FS))), None,
                             T("max", K("gd_ir_ramp_samples") / FS, "s", "Same bound as in samples, divided by Fs.",
                               key="gd_ir_ramp_samples / Fs"), ref_name + " (tau / Fs)"))
            meas[p + "gd_ir_ramp_error_samples"] = rerr
            meas[p + "gd_ir_ramp_qualification"] = gr.qualification.get("status")
    return out, meas


def ir_check(label: str, got: np.ndarray, want: np.ndarray, bias: float = 0.0) -> Any:
    n = want.size
    err = float(np.max(np.abs(got[:n] - want)))
    tol = K("ir_abs") + bias * float(np.sum(np.abs(want)))
    return check(f"{label}: max |h - h_ref| over {n} samples", "signal units", err, None,
                 T("max", tol, "signal units", J_IR, key="ir_abs + regularisation_bias x ||h_ref||_1"),
                 "closed-form impulse response")


def exact(label: str, measured: Any, expected: Any, unit: str = "", why: str = J_EXACT, ref_name: str = "construction"):
    return check(label, unit, measured, expected, T("exact", None, unit, why), ref_name)


def deviation_verdict(label: str, est: transfer.TransferEstimate, Hfun: Callable[[np.ndarray], np.ndarray]):
    """Discrimination check for a defective device: the complex-response
    deviation from the DECLARED device must FAIL the analyzer tolerance."""
    w = est.omega
    Href = Hfun(w)
    v = est.magnitude_valid
    cerr = float(np.max(np.abs(est.H[v] - Href[v])) / np.max(np.abs(Href[v])))
    return policy_check(label, "ratio", cerr, TK("max", "tf_complex_rel", "ratio", J_CPLX), FAIL), cerr


DSP_TF = ("DSP-001", "DSP-002", "DSP-004")
DSP_ALL = ("DSP-001", "DSP-002", "DSP-003", "DSP-004")


# ============================================================================ fixtures 1 - 5

@case("LAB-TF-001", "Unity gain: H = 1, zero phase and group delay; IR is a unit impulse at t = 0", area="TF",
      kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer (H = 1, tau = 0); construction")
def tf_unity() -> CaseBody:
    x, y, est = aperiodic_run(lambda s: P.gain(s, 1.0))
    checks, meas = tf_checks(est, lambda w: np.ones(w.shape, dtype=complex), lambda w: np.zeros(w.shape),
                             "H = 1", ramp=True)
    d = impulse.direct_impulse(x, y, FS)
    dc = impulse.deconvolve(est, beta=0.0)
    want = np.zeros(64)
    want[0] = 1.0
    checks += [ir_check("direct impulse IR", d.causal, want),
               ir_check("deconvolved IR", dc.causal, want, dc.diagnostics["regularization_bias_max_valid"]),
               exact("direct IR peak time", d.diagnostics["peak_time_samples"], 0, "samples")]
    return CaseBody({"device": "y = x", "stimulus": f"unit impulse, {L_IMP} samples", "fs": FS}, checks, {"x": x},
                    measurements=meas)


@case("LAB-TF-002", "Fixed attenuation 0.5 (-6.0206 dB): flat magnitude, zero phase", area="TF", kind="analytic",
      dsp_ids=DSP_TF + ("DSP-003",), provenance="reference.transfer (H = g)")
def tf_attenuation() -> CaseBody:
    g = 0.5
    x, y, est = aperiodic_run(lambda s: P.gain(s, g))
    checks, meas = tf_checks(est, lambda w: np.full(w.shape, g, dtype=complex), lambda w: np.zeros(w.shape),
                             "H = 0.5", ramp=True)
    k = int(round(1000.0 * est.n_fft / FS))
    checks.append(check("magnitude at 1 kHz", "dB", float(est.magnitude_db()[k]), 20.0 * math.log10(g),
                        TK("abs", "tf_magnitude_db", "dB", J_DB), "20 log10 0.5"))
    d = impulse.direct_impulse(x, y, FS)
    checks.append(exact("direct IR peak value", d.diagnostics["peak_value"], g))
    return CaseBody({"device": "y = 0.5 x", "fs": FS}, checks, {"x": x}, measurements=meas)


@case("LAB-TF-003", "Polarity inversion: H = -1 (phase +/-pi on every bin), periodic multisine", area="TF",
      kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer (H = -1)")
def tf_polarity() -> CaseBody:
    xp, y, est = periodic_run(lambda s: P.gain(s, -1.0))
    checks, meas = tf_checks(est, lambda w: np.full(w.shape, -1.0 + 0j), lambda w: np.zeros(w.shape), "H = -1",
                             ramp=True)
    k = int(round(1000.0 * PER / FS))
    deg = abs(math.degrees(float(est.phase_wrapped_rad()[k])))
    checks.append(check("|wrapped phase| at bin nearest 1 kHz", "deg", deg, 180.0,
                        T("abs", math.degrees(K("tf_phase_rad")), "deg", J_PH, key="tf_phase_rad in degrees"),
                        "pi rad"))
    ir = impulse.deconvolve(est, beta=0.0)
    want = np.zeros(64)
    want[0] = -1.0
    checks.append(ir_check("periodic deconvolved IR", ir.causal, want, ir.diagnostics["regularization_bias_max_valid"]))
    return CaseBody({"device": "y = -x", "stimulus": f"Schroeder multisine, period {PER}, bins 0..{PER // 2}",
                     "fs": FS}, checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-004", "Integer delay D = 37: H = e^{-jwD}, group delay 37 samples = 0.771 ms; latency preserved in "
      "the IR", area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.delay_response")
def tf_integer_delay() -> CaseBody:
    D = 37
    x, y, est = aperiodic_run(lambda s: P.delay(s, D))
    checks, meas = tf_checks(est, lambda w: R.delay_response(D, w), lambda w: np.full(w.shape, float(D)),
                             "e^{-jw 37}", ramp=True)
    d = impulse.direct_impulse(x, y, FS)
    dc = impulse.deconvolve(est, beta=0.0)
    want = np.zeros(128)
    want[D] = 1.0
    checks += [exact("direct IR peak time (latency not discarded)", d.diagnostics["peak_time_samples"], D, "samples"),
               exact("deconvolved IR peak time", dc.diagnostics["peak_time_samples"], D, "samples"),
               check("direct IR peak time in seconds", "s", d.diagnostics["peak_time_s"], D / FS,
                     TK("abs", "exact_float_abs", "s", "D / Fs computed in float64"), "37 / 48000"),
               ir_check("direct impulse IR", d.causal, want),
               ir_check("deconvolved IR", dc.causal, want, dc.diagnostics["regularization_bias_max_valid"])]
    # stimulus impulse at index 100: time zero is the stimulus, the pre-stimulus samples are kept
    x2 = impulse_stimulus(L_IMP, 100)
    d2 = impulse.direct_impulse(x2, P.delay(x2, D), FS)
    checks += [exact("impulse at index 100: IR peak time re the stimulus", d2.diagnostics["peak_time_samples"], D,
                     "samples"),
               exact("impulse at index 100: pre-stimulus samples preserved", int(d2.acausal.size), 100, "samples"),
               exact("impulse at index 100: raw capture kept whole with t = 0 at index 100",
                     (int(d2.raw.size), d2.raw_t0_index, float(d2.raw[100 + D])) == (L_IMP, 100, 1.0), True)]
    return CaseBody({"device": f"y[n] = x[n - {D}]", "fs": FS}, checks, {"x": x}, measurements=meas)


@case("LAB-TF-005", "Fractional delay d = 0.37 (ideal band-limited, periodic): phase -w d and group delay 0.37 "
      "samples on every excited bin", area="TF", kind="analytic", dsp_ids=DSP_TF,
      provenance="reference.transfer.delay_response; device = multisine evaluated at m - d (direct summation)")
def tf_fractional_delay() -> CaseBody:
    d = 0.37
    amp, ph, xp = multisine_period(nyquist=False)
    y = P.ideal_delay_periodic(PER, amp, ph, REPEATS, d)
    est = transfer.estimate_periodic(xp, y, FS)
    checks, meas = tf_checks(est, lambda w: R.delay_response(d, w), lambda w: np.full(w.shape, d), "e^{-jw 0.37}")
    checks.append(exact("Nyquist bin not excited (a real signal cannot carry a fractional delay at Fs/2)",
                        transfer.REASONS[int(est.reasons[-1])], "not_excited"))
    return CaseBody({"device": "ideal band-limited delay 0.37 samples", "stimulus": "multisine without Nyquist",
                     "fs": FS}, checks, {"x_period": xp}, measurements=meas)


# ============================================================================ fixtures 6 - 8 (first order)

@case("LAB-TF-006", "First-order low-pass y = (1-a)x + a y[n-1], a = 0.9: closed-form response, group delay and IR",
      area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.onepole_lowpass_*")
def tf_onepole_lowpass() -> CaseBody:
    a = 0.9
    x, y, est = aperiodic_run(lambda s: P.onepole_lowpass(s, a))
    checks, meas = tf_checks(est, lambda w: R.onepole_lowpass_response(a, w),
                             lambda w: R.onepole_lowpass_group_delay(a, w), "(1-a)/(1-a e^-jw)", ramp=True)
    d = impulse.direct_impulse(x, y, FS)
    dc = impulse.deconvolve(est, beta=0.0)
    want = R.onepole_lowpass_impulse_response(a, 400)
    checks += [ir_check("direct impulse IR", d.causal, want),
               ir_check("deconvolved IR", dc.causal, want, dc.diagnostics["regularization_bias_max_valid"])]
    return CaseBody({"device": f"one-pole low-pass a = {a}", "fs": FS}, checks, {"x": x}, measurements=meas)


@case("LAB-TF-007", "First-order high-pass a = 0.95 (zero at DC): DC is a response null, group delay 1/2 + pole term",
      area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.onepole_highpass_*")
def tf_onepole_highpass() -> CaseBody:
    a = 0.95
    xp, y, est = periodic_run(lambda s: P.onepole_highpass(s, a))
    checks, meas = tf_checks(est, lambda w: R.onepole_highpass_response(a, w),
                             lambda w: R.onepole_highpass_group_delay(a, w), "((1+a)/2)(1-e^-jw)/(1-a e^-jw)",
                             ramp=True)
    checks.append(exact("DC bin classified as response null (phase undefined)",
                        transfer.REASONS[int(est.reasons[0])], "response_null"))
    ir = impulse.deconvolve(est, beta=0.0)
    checks.append(ir_check("periodic deconvolved IR", ir.causal, R.onepole_highpass_impulse_response(a, 600),
                           ir.diagnostics["regularization_bias_max_valid"]))
    return CaseBody({"device": f"one-pole high-pass a = {a}", "fs": FS}, checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-008", "First-order all-pass a = -0.6: |H| = 1, dispersive group delay (1-a^2)/(1+2a cos w+a^2)",
      area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="reference.analytic.allpass1_*; reference.transfer.allpass1_group_delay")
def tf_allpass() -> CaseBody:
    a = -0.6
    x, y, est = aperiodic_run(lambda s: P.allpass1(s, a))
    checks, meas = tf_checks(est, lambda w: ref1.allpass1_response(a, w), lambda w: R.allpass1_group_delay(a, w),
                             "(a + e^-jw)/(1 + a e^-jw)", ramp=True)
    v = est.magnitude_valid
    checks.append(check("max | |H| - 1 | (all-pass)", "ratio", float(np.max(np.abs(np.abs(est.H[v]) - 1.0))), None,
                        TK("max", "tf_complex_rel", "ratio", J_CPLX), "|H| = 1"))
    d = impulse.direct_impulse(x, y, FS)
    checks.append(ir_check("direct impulse IR", d.causal, ref1.allpass1_impulse_response(a, 400)))
    return CaseBody({"device": f"first-order all-pass a = {a}", "fs": FS}, checks, {"x": x}, measurements=meas)


# ============================================================================ fixtures 9 - 11 (biquads)

BIQUADS = (("lowpass", 1000.0, 0.7071067811865476, 0.0), ("highpass", 1000.0, 0.7071067811865476, 0.0),
           ("bandpass", 2000.0, 2.0, 0.0), ("peaking", 1000.0, 1.41, 6.0))


def _biquad_body(kind: str, f0: float, q: float, gdb: float, *, periodic: bool, label: str,
                 n_fft: int | None = None):
    b, a = R.rbj_biquad(kind, f0, FS, q, gdb)
    dev = (lambda s: P.iir_filter(b, a, s))
    if periodic:
        xp, y, est = periodic_run(dev)
    else:
        xp, y, est = aperiodic_run(dev, n_fft=n_fft)
    zeros, poles = R.quadratic_roots(b), R.quadratic_roots(a)
    checks, meas = tf_checks(est, lambda w: R.rational_response(b, a, w), lambda w: R.rational_group_delay(b, a, w),
                             f"RBJ {kind} (direct summation of b, a)", label=label, ramp=True)
    w = est.omega
    selfc = float(np.max(np.abs(R.zpk_response(zeros, poles, b[0], w) - R.rational_response(b, a, w)))
                  / np.max(np.abs(R.rational_response(b, a, w))))
    checks.append(check(f"{label}: reference self-check, pole-zero product vs coefficient summation", "ratio", selfc,
                        None, TK("max", "tf_complex_rel", "ratio",
                                 "Two independent closed forms of the same H must agree to float64 rounding."),
                        "closed-form quadratic roots"))
    ir = impulse.deconvolve(est, beta=0.0)
    checks.append(ir_check(f"{label}: deconvolved IR vs partial fractions", ir.causal,
                           R.rational_impulse_response(b, a, 600, poles=poles),
                           ir.diagnostics["regularization_bias_max_valid"]))
    return xp, checks, meas, (b, a)


@case("LAB-TF-009", "RBJ biquads (low-pass, high-pass, band-pass, peaking +6 dB): response, phase, group delay, IR",
      area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="W3C Audio EQ Cookbook (fixture definition); reference.transfer (summation, pole-zero, residues)")
def tf_biquads() -> CaseBody:
    checks, meas, coeffs = [], {}, {}
    xp = None
    for kind, f0, q, gdb in BIQUADS:
        xp, c, m, ba = _biquad_body(kind, f0, q, gdb, periodic=True, label=kind)
        checks += c
        meas.update(m)
        coeffs[kind] = {"b": ba[0].tolist(), "a": ba[1].tolist()}
    return CaseBody({"devices": [dict(zip(("kind", "f0_hz", "q", "gain_db"), bq)) for bq in BIQUADS],
                     "coefficients": coeffs, "stimulus": f"periodic multisine P = {PER}", "fs": FS},
                    checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-010", "Resonant low-pass (RBJ, 2 kHz, Q = 10): resonance peak, steep phase and group-delay peak",
      area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.rational_*")
def tf_resonant() -> CaseBody:
    xp, checks, meas, (b, a) = _biquad_body("lowpass", 2000.0, 10.0, 0.0, periodic=True, label="Q = 10")
    w = 2.0 * math.pi * 2000.0 / FS
    peak_db = 20.0 * math.log10(abs(complex(R.rational_response(b, a, np.array([w]))[0])))
    meas["reference_gain_at_f0_db"] = peak_db
    return CaseBody({"device": "RBJ low-pass f0 = 2 kHz, Q = 10", "b": b.tolist(), "a": a.tolist(), "fs": FS},
                    checks, {"x_period": xp}, measurements=meas)


@case("LAB-TF-011", "Notch (RBJ, 1 kHz, Q = 5, zeros on the unit circle): phase not unwrapped across the null, no "
      "group delay at the null", area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="reference.transfer.rational_*; construction (zero at 1 kHz between bins)")
def tf_notch() -> CaseBody:
    # Analysed on the fixture's documented grid N = 2^16 (the revision-1 default; L_IMP comment). On the
    # revision-2 default grid (N = 2^17, LAB-M2-001) a bin falls 1/3 bin (0.12 Hz) from the unit-circle zero, where
    # |H| is -58 dB, and the IR-ramp rounding error there (1.28e-6 samples) exceeds the unchanged 1e-6 bound; at
    # matching frequencies the two grids agree (2.05e-10 at 1004.88 Hz). Recorded as a numerical-resolution
    # limitation (D6, LIM-53) in the corrective-action report; the tolerance is not widened.
    xp, checks, meas, (b, a) = _biquad_body("notch", 1000.0, 5.0, 0.0, periodic=False, label="notch", n_fft=N_IMP)
    x, y, est = aperiodic_run(lambda s: P.iir_filter(b, a, s), n_fft=N_IMP)
    unw, runs = est.phase_unwrapped_rad()
    k0 = 1000.0 * est.n_fft / FS          # fractional bin of the unit-circle zero
    split = any(abs(a0 - k0) <= 1.0 for a0, _ in runs[1:])
    gd = est.group_delay("phase-difference").samples
    near = [int(math.floor(k0)), int(math.ceil(k0))]
    checks += [exact("a phase segment boundary lies within one bin of the unit-circle zero", split, True),
               exact("no group delay reported on the two bins straddling the zero",
                     bool(np.all(~np.isfinite(gd[near]))), True)]
    meas["zero_bin_fractional"] = k0
    return CaseBody({"device": "RBJ notch f0 = 1 kHz, Q = 5", "b": b.tolist(), "a": a.tolist(), "fs": FS},
                    checks, {"x": x}, measurements=meas)


# ============================================================================ fixtures 12 - 15

@case("LAB-TF-012", "Feedback comb y = x + 0.7 y[n-50]: resonant comb response and closed-form IR h[50m] = 0.7^m",
      area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer (rational, comb IR)")
def tf_comb() -> CaseBody:
    D, g = 50, 0.7
    aa = np.zeros(D + 1)
    aa[0], aa[D] = 1.0, -g
    x, y, est = aperiodic_run(lambda s: P.feedback_comb(s, D, g))
    checks, meas = tf_checks(est, lambda w: R.rational_response([1.0], aa, w),
                             lambda w: R.rational_group_delay([1.0], aa, w), "1/(1 - 0.7 e^{-jw50})", ramp=True)
    d = impulse.direct_impulse(x, y, FS)
    checks.append(ir_check("direct impulse IR", d.causal, R.feedback_comb_impulse_response(D, g, 5000)))
    return CaseBody({"device": f"feedback comb D = {D}, g = {g}", "fs": FS}, checks, {"x": x}, measurements=meas)


@case("LAB-TF-013", "Linear-phase FIR (63-tap Hann-windowed sinc): constant group delay 31 samples", area="TF",
      kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.poly_response (direct summation of taps)")
def tf_linear_phase() -> CaseBody:
    h = P.hann_windowed_sinc(63, 0.1)
    x, y, est = aperiodic_run(lambda s: P.fir_filter(h, s))
    checks, meas = tf_checks(est, lambda w: R.poly_response(h, w), lambda w: np.full(w.shape, 31.0),
                             "sum h[n] e^{-jwn}", ramp=True)
    d = impulse.direct_impulse(x, y, FS)
    checks.append(ir_check("direct impulse IR equals the taps", d.causal, h))
    checks.append(check("tap symmetry h[n] = h[62-n] (linear phase by construction)", "signal units",
                        float(np.max(np.abs(h - h[::-1]))), None, TK("max", "exact_float_abs", "signal units",
                                                                      "Symmetric formula; float64 rounding only."),
                        "construction"))
    return CaseBody({"device": "63-tap Hann-windowed sinc, fc = 0.1 cycles/sample", "fs": FS}, checks, {"x": x},
                    measurements=meas)


MIN_PHASE_ZEROS = (0.9 * np.exp(0.3j * np.pi), 0.9 * np.exp(-0.3j * np.pi), 0.8 * np.exp(0.6j * np.pi),
                   0.8 * np.exp(-0.6j * np.pi), 0.7 * np.exp(0.85j * np.pi), 0.7 * np.exp(-0.85j * np.pi), -0.5)


@case("LAB-TF-014", "Minimum-phase FIR (all zeros inside the unit circle): response, group delay and fastest energy "
      "build-up", area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="reference.transfer.zpk_* (pole-zero product form)")
def tf_minimum_phase() -> CaseBody:
    h = P.expand_roots(MIN_PHASE_ZEROS)
    x, y, est = aperiodic_run(lambda s: P.fir_filter(h, s))
    checks, meas = tf_checks(est, lambda w: R.zpk_response(MIN_PHASE_ZEROS, (), 1.0, w),
                             lambda w: R.zpk_group_delay(MIN_PHASE_ZEROS, (), w), "prod (1 - z_i e^-jw)", ramp=True)
    d = impulse.direct_impulse(x, y, FS)
    want = R.poly_from_roots(MIN_PHASE_ZEROS)
    hm = d.causal[:want.size]
    e_min = np.cumsum(hm ** 2)
    e_max = np.cumsum(hm[::-1] ** 2)   # time reversal: same magnitude, maximum phase
    checks += [ir_check("direct impulse IR vs expanded zeros", d.causal, want),
               check("min over n of E_min(n) - E_reversed(n) (minimum phase builds up energy fastest)", "energy",
                     float(np.min(e_min - e_max)), None,
                     T("min", -K("exact_float_abs"), "energy",
                       "Energy-delay property: the partial energy of a minimum-phase response is >= that of the "
                       "time-reversed (maximum-phase) response with the same magnitude; float64 slack only.",
                       key="-exact_float_abs"), "energy-delay property")]
    return CaseBody({"device": "FIR with zeros " + ", ".join(f"{complex(z):.4g}" for z in MIN_PHASE_ZEROS),
                     "taps": h.tolist(), "fs": FS}, checks, {"x": x}, measurements=meas)


IIR4_POLES = (0.95 * np.exp(0.1j * np.pi), 0.95 * np.exp(-0.1j * np.pi), 0.9 * np.exp(0.3j * np.pi),
              0.9 * np.exp(-0.3j * np.pi))
IIR4_ZEROS = (np.exp(0.75j * np.pi), np.exp(-0.75j * np.pi), -0.9, 0.2)
IIR4_GAIN = 0.05


@case("LAB-TF-015", "Known 4th-order IIR (stated poles and zeros, unit-circle zero pair at 0.75 pi): response, "
      "group delay and IR by partial fractions", area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="reference.transfer.zpk_* and rational_impulse_response with the stated poles")
def tf_known_iir() -> CaseBody:
    b = IIR4_GAIN * P.expand_roots(IIR4_ZEROS)
    a = P.expand_roots(IIR4_POLES)
    xp, y, est = periodic_run(lambda s: P.iir_filter(b, a, s))
    checks, meas = tf_checks(est, lambda w: R.zpk_response(IIR4_ZEROS, IIR4_POLES, IIR4_GAIN, w),
                             lambda w: R.zpk_group_delay(IIR4_ZEROS, IIR4_POLES, w), "g prod(1-z e^-jw)/prod(1-p e^-jw)",
                             ramp=True)
    ir = impulse.deconvolve(est, beta=0.0)
    want = R.rational_impulse_response(IIR4_GAIN * R.poly_from_roots(IIR4_ZEROS), R.poly_from_roots(IIR4_POLES), 1500,
                                       poles=IIR4_POLES)
    checks.append(ir_check("periodic deconvolved IR vs partial fractions", ir.causal, want,
                           ir.diagnostics["regularization_bias_max_valid"]))
    return CaseBody({"device": "4th-order IIR", "poles": [str(complex(p)) for p in IIR4_POLES],
                     "zeros": [str(complex(z)) for z in IIR4_ZEROS], "gain": IIR4_GAIN, "fs": FS},
                    checks, {"x_period": xp}, measurements=meas)


# ============================================================================ fixtures 16 - 18 (echoes, nulls)

@case("LAB-TF-016", "Single echo g = 0.02 (-34 dB) at 37 samples (the M1 undetected-echo case): visible in H and IR",
      area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.echo_coefficients")
def tf_single_echo() -> CaseBody:
    taps = [(37, 0.02)]
    bb = R.echo_coefficients(taps)
    x, y, est = aperiodic_run(lambda s: P.echoes(s, taps))
    checks, meas = tf_checks(est, lambda w: R.poly_response(bb, w), lambda w: R.rational_group_delay(bb, [1.0], w),
                             "1 + 0.02 e^{-jw37}", ramp=True)
    d = impulse.direct_impulse(x, y, FS)
    dc = impulse.deconvolve(est, beta=0.0)
    want = np.zeros(400)
    want[0], want[37] = 1.0, 0.02
    checks += [ir_check("direct impulse IR (echo at 37 = 0.02)", d.causal, want),
               ir_check("deconvolved IR", dc.causal, want, dc.diagnostics["regularization_bias_max_valid"]),
               check("echo level in the direct IR", "dB", 20.0 * math.log10(abs(d.causal[37])), 20.0 * math.log10(0.02),
                     TK("abs", "tf_magnitude_db", "dB", J_DB), "20 log10 0.02")]
    return CaseBody({"device": "y = x + 0.02 x[n-37]", "note": "echo detection with thresholds is M2.2", "fs": FS},
                    checks, {"x": x}, measurements=meas)


ECHO_TAPS = ((23, 0.5), (61, -0.25), (149, 0.1))


@case("LAB-TF-017", "Multiple echoes (23: 0.5, 61: -0.25, 149: 0.1), periodic multisine: H and circular IR",
      area="TF", kind="analytic", dsp_ids=DSP_ALL, provenance="reference.transfer.echo_coefficients")
def tf_multi_echo() -> CaseBody:
    bb = R.echo_coefficients(ECHO_TAPS)
    xp, y, est = periodic_run(lambda s: P.echoes(s, ECHO_TAPS))
    checks, meas = tf_checks(est, lambda w: R.poly_response(bb, w), lambda w: R.rational_group_delay(bb, [1.0], w),
                             "1 + sum g_i e^{-jw D_i}", ramp=True)
    ir = impulse.deconvolve(est, beta=0.0)
    checks.append(ir_check("periodic deconvolved IR", ir.causal, np.concatenate([bb, np.zeros(200)]),
                           ir.diagnostics["regularization_bias_max_valid"]))
    return CaseBody({"device": "three echoes", "taps": [list(t) for t in ECHO_TAPS], "fs": FS}, checks,
                    {"x_period": xp}, measurements=meas)


@case("LAB-TF-018", "Spectral nulls (y = x - x[n-64]): 33 exact nulls masked as response nulls, phase split into 32 "
      "segments, no phase or group delay at a null", area="TF", kind="analytic", dsp_ids=DSP_TF,
      provenance="reference.transfer (1 - e^{-jw64}); construction (nulls at k = m N/64)")
def tf_spectral_nulls() -> CaseBody:
    taps = [(64, -1.0)]
    bb = R.echo_coefficients(taps)
    x, y, est = aperiodic_run(lambda s: P.echoes(s, taps))
    checks, meas = tf_checks(est, lambda w: R.poly_response(bb, w), lambda w: R.rational_group_delay(bb, [1.0], w),
                             "1 - e^{-jw64}")
    nulls = np.arange(0, est.bins, est.n_fft // 64)
    unw, runs = est.phase_unwrapped_rad()
    gd = est.group_delay("phase-difference").samples
    flagged = np.nonzero(est.reasons == transfer.RESPONSE_NULL)[0]
    meas["response_null_bins"] = flagged.tolist()
    checks += [exact("number of bins flagged response_null", int(flagged.size), 33, "bins"),
               exact("flagged bins are exactly k = m N/64, m = 0..32", bool(np.array_equal(flagged, nulls)), True),
               exact("number of unwrapped-phase segments", len(runs), 32),
               exact("no phase value at any null", bool(np.all(~np.isfinite(est.phase_wrapped_rad()[nulls]))), True),
               exact("no group delay at any null or its neighbours",
                     bool(np.all(~np.isfinite(gd[np.clip(np.concatenate([nulls - 1, nulls, nulls + 1]), 0,
                                                         est.bins - 1)]))), True)]
    return CaseBody({"device": "y = x - x[n-64]", "fs": FS}, checks, {"x": x}, measurements=meas)


# ============================================================================ fixtures 19 - 23 (measurement conditions)

def _sweep(n: int = 1 << 16, f1: float = 100.0, f2: float = 10000.0, amp: float = 0.5, fade: int = 2048,
           tail: int = 1 << 14) -> np.ndarray:
    return np.concatenate([gen.faded_exponential_sweep(FS, n, f1, f2, amp, fade), np.zeros(tail)])


@case("LAB-TF-019", "Band-limited excitation (faded sweep 100 Hz - 10 kHz): unexcited bins masked, never divided; "
      "regularised IR bias reported and bounding the in-band error", area="TF", kind="analytic", dsp_ids=DSP_ALL,
      provenance="reference.transfer.rational_*; construction (sweep band)")
def tf_bandlimited() -> CaseBody:
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    x = _sweep()
    y = P.iir_filter(b, a, x)
    est = transfer.estimate_aperiodic(x, y, FS)
    checks, meas = tf_checks(est, lambda w: R.rational_response(b, a, w), lambda w: R.rational_group_delay(b, a, w),
                             "RBJ peaking +6 dB")
    f = est.frequencies_hz
    hi = f >= 12000.0
    inband = (f >= 150.0) & (f <= 9000.0)
    checks += [exact("every bin >= 12 kHz is not_excited", bool(np.all(est.reasons[hi] == transfer.NOT_EXCITED)), True),
               exact("no H value reported on any not_excited bin",
                     bool(np.all(~np.isfinite(est.H[est.reasons == transfer.NOT_EXCITED]))), True),
               exact("150 Hz - 9 kHz entirely valid", bool(np.all(est.magnitude_valid[inband])), True)]
    ir = impulse.deconvolve(est)
    bias = ir.diagnostics["regularization_bias_max_valid"]
    Hir = np.fft.rfft(ir.raw, est.n_fft)
    Href = R.rational_response(b, a, est.omega)
    v = est.magnitude_valid
    dev = float(np.max(np.abs(Hir[v] - Href[v]) / np.abs(Href[v])))
    checks.append(check("regularised IR: in-band relative deviation <= reported regularisation bias", "ratio", dev,
                        None, T("max", bias + K("tf_complex_rel") * excitation_amplification(), "ratio",
                                "H_reg = H W with 1 - W <= reported bias on valid bins; plus the complex bound "
                                "scaled to the -60 dB excitation edge.", key="reported bias + tf_complex_rel x 1e3"),
                        "Kirkeby-Nelson regularisation"))
    meas.update({"regularization_bias_max_valid": bias, "valid_ranges_hz": est.valid_ranges_hz()[:10],
                 "acausal_energy_ratio_total": ir.diagnostics["acausal_energy_ratio"],
                 "acausal_energy_ratio_beyond_guard": ir.diagnostics["acausal_energy_ratio_beyond_guard"]})
    return CaseBody({"device": "RBJ peaking 1 kHz +6 dB Q 1.41", "stimulus": "faded exponential sweep 100 Hz-10 kHz, "
                     "2^16 samples + 2^14 silence", "fs": FS}, checks, {"x": x}, measurements=meas)


def _median_ratio(est: transfer.TransferEstimate, Hs: np.ndarray, Href: np.ndarray, pred: np.ndarray) -> float:
    v = est.phase_valid
    return float(np.median(np.abs(Hs[v]) / np.abs(Href[v]) / pred[v]))


@case("LAB-TF-020", "Noisy capture: H1 unbiased and H2 biased by 1 + 1/SNR with output noise; the converse with "
      "input-measurement noise; low-coherence bins masked", area="TF", kind="analytic", dsp_ids=("DSP-001",),
      provenance="Bendat & Piersol 2010 noise models: H1 = H/(1 + Gnn_x/Gxx), H2 = H (1 + Gnn_y/(|H|^2 Gxx))")
def tf_noisy() -> CaseBody:
    a = 0.9
    n = 1 << 19
    sx, sn = 0.25, 0.025
    x = gen.white_noise(n, sx, 101)
    noise = gen.white_noise(n, sn, 202)
    y = P.onepole_lowpass(x, a)
    out_est = transfer.estimate_cross_spectral(x, y + noise, FS)
    in_est = transfer.estimate_cross_spectral(x + noise, y, FS)
    w = out_est.omega
    Href = R.onepole_lowpass_response(a, w)
    snr_out = np.abs(Href) ** 2 * (sx / sn) ** 2          # white input and noise: Gxx, Gnn flat
    one = np.ones(w.size)
    tol = TK("abs", "h1h2_median_bias_rel", "ratio",
             "Bendat-Piersol random error of |H| ~ sqrt(1-g^2)/(g sqrt(2 nd)) <= 0.044 per bin for g^2 >= 0.5, "
             "nd = 255 segments; the median over > 500 bins has a standard error < 0.004; bound 0.01.")
    checks = [
        check("output noise: median |H1|/|H|", "ratio", _median_ratio(out_est, out_est.H, Href, one), 1.0, tol,
              "H1 unbiased for output noise"),
        check("output noise: median |H2| / (|H| (1 + 1/SNR))", "ratio",
              _median_ratio(out_est, out_est.H_alternative, Href, 1.0 + 1.0 / snr_out), 1.0, tol,
              "H2 = H (1 + Gnn/(|H|^2 Gxx))"),
        check("input noise: median |H1| (1 + Gnn/Gxx) / |H|", "ratio",
              _median_ratio(in_est, in_est.H, Href, np.full(w.size, 1.0 / (1.0 + (sn / sx) ** 2))), 1.0, tol,
              "H1 = H / (1 + Gnn/Gxx)"),
        check("input noise: median |H2|/|H|", "ratio", _median_ratio(in_est, in_est.H_alternative, Href, one), 1.0, tol,
              "H2 unbiased for input-measurement noise"),
        exact("output noise: some bins masked for low coherence (the low-pass output falls below the noise)",
              bool(np.any(out_est.reasons == transfer.LOW_COHERENCE)), True),
        check("output noise: median coherence on valid bins", "ratio", out_est.diagnostics["coherence_median_valid"],
              None, TK("max", "coherence_noise_max", "ratio", "Noise must reduce the coherence measurably below 1 "
                       "(expected median ~0.8 here); coherence is a validity indicator only."), "coherence < 1"),
    ]
    return CaseBody({"device": "one-pole low-pass a = 0.9", "stimulus": f"white noise rms {sx}, {n} samples, seed 101",
                     "noise": f"white noise rms {sn}, seed 202", "estimator": "Welch H1/H2, Hann 4096, 50 % overlap",
                     "fs": FS}, checks, {"x": x, "noise": noise},
                    measurements={"segments": out_est.settings["segments_averaged"],
                                  "valid_bins_output_noise": int(np.count_nonzero(out_est.phase_valid)),
                                  "noise_assumptions": out_est.diagnostics["noise_assumptions"]})


@case("LAB-TF-021", "Inadequate excitation: an unexcited band is masked (no interpolation); a single tone or silence "
      "is ERROR INSUFFICIENT_EXCITATION", area="TF", kind="negative", dsp_ids=("DSP-001",),
      provenance="construction (multisine gap bins 300..599)")
def tf_inadequate() -> CaseBody:
    b, a = R.rbj_biquad("lowpass", 3000.0, FS, 0.7071067811865476)
    dev = (lambda s: P.iir_filter(b, a, s))
    xp, y, est = periodic_run(dev, gap=(300, 600))
    gap = np.arange(300, 600)
    checks, _ = tf_checks(est, lambda w: R.rational_response(b, a, w), None, "RBJ low-pass")
    checks += [exact("every gap bin 300..599 is not_excited", bool(np.all(est.reasons[gap] == transfer.NOT_EXCITED)),
                     True),
               exact("no H value in the gap (no interpolation)", bool(np.all(~np.isfinite(est.H[gap]))), True),
               exact("valid frequency ranges exclude the gap",
                     all(hi < 300 * FS / PER or lo >= 600 * FS / PER for lo, hi in est.valid_ranges_hz()), True)]
    _, _, xt = multisine_period(k_only=100)
    checks.append(expect_error("single tone (one excited bin)",
                               lambda: transfer.estimate_periodic(xt, np.tile(dev(np.tile(xt, 1)), REPEATS), FS),
                               errors.INSUFFICIENT_EXCITATION, "1 valid bin < min_valid_bins"))
    z = np.zeros(4096)
    checks.append(expect_error("silent stimulus", lambda: transfer.estimate_aperiodic(z, z, FS),
                               errors.INSUFFICIENT_EXCITATION, "no stimulus energy"))
    return CaseBody({"device": "RBJ low-pass 3 kHz", "stimulus": "multisine without bins 300..599; single tone at bin "
                     "100; silence", "fs": FS}, checks, {"x_period": xp})


@case("LAB-TF-022", "Truncated impulse response: a capture ending before the response decays is ERROR "
      "CAPTURE_TRUNCATED; the same device captured long enough is measured correctly", area="TF", kind="negative",
      dsp_ids=("DSP-001", "DSP-003"), provenance="construction (Q = 50 resonance at 200 Hz, decay ~3800 samples)")
def tf_truncated() -> CaseBody:
    b, a = R.rbj_biquad("lowpass", 200.0, FS, 50.0)
    dev = (lambda s: P.iir_filter(b, a, s))
    short = impulse_stimulus(1 << 14)
    ys = dev(short)
    checks = [expect_error("aperiodic estimate, 2^14-sample capture", lambda: transfer.estimate_aperiodic(short, ys, FS),
                           errors.CAPTURE_TRUNCATED, "tail RMS > -100 dB re peak"),
              expect_error("direct impulse IR, 2^14-sample capture", lambda: impulse.direct_impulse(short, ys, FS),
                           errors.CAPTURE_TRUNCATED, "tail RMS > -100 dB re peak")]
    _, _, xp = multisine_period()
    checks.append(expect_error("periodic estimate, response longer than the warm-up period",
                               lambda: transfer.estimate_periodic(xp, dev(np.tile(xp, REPEATS)), FS),
                               errors.NON_STATIONARY, "analysed periods differ"))
    long_x = impulse_stimulus(1 << 18)
    est = transfer.estimate_aperiodic(long_x, dev(long_x), FS)
    c, meas = tf_checks(est, lambda w: R.rational_response(b, a, w), None, "RBJ low-pass Q 50 (long capture)")
    checks += c
    meas["tail_db_long_capture"] = est.diagnostics["tail"]["tail_rms_db_re_peak"]
    return CaseBody({"device": "RBJ low-pass 200 Hz Q = 50", "captures": "2^14 (truncated), 2^18 (complete)",
                     "fs": FS}, checks, {"x_short": short}, measurements=meas)


@case("LAB-TF-023", "Incorrect capture sample rate: declared rate mismatch is ERROR RATE_MISMATCH (no resampling); a "
      "1000 ppm or 10 ppm clock offset is ERROR NON_STATIONARY", area="TF", kind="negative", dsp_ids=("DSP-001",),
      provenance="construction (multisine with scaled frequencies)")
def tf_wrong_rate() -> CaseBody:
    x = impulse_stimulus(4096)
    amp, ph, xp = multisine_period()
    checks = [expect_error("aperiodic: capture declared at 44.1 kHz", lambda: transfer.estimate_aperiodic(
                  x, x, FS, capture_fs=44100.0), errors.RATE_MISMATCH, "rates differ"),
              expect_error("periodic: capture declared at 96 kHz", lambda: transfer.estimate_periodic(
                  xp, np.tile(xp, REPEATS), FS, capture_fs=96000.0), errors.RATE_MISMATCH, "rates differ"),
              expect_error("direct impulse: capture declared at 44.1 kHz", lambda: impulse.direct_impulse(
                  x, x, FS, capture_fs=44100.0), errors.RATE_MISMATCH, "rates differ")]
    for ratio in (1.001, 1.00001):
        y = P.clock_offset_capture(PER, amp, ph, REPEATS, ratio)
        checks.append(expect_error(f"periodic: clock ratio {ratio}", lambda y=y: transfer.estimate_periodic(xp, y, FS),
                                   errors.NON_STATIONARY, "periods drift"))
    return CaseBody({"captures": "declared 44.1/96 kHz vs 48 kHz; clock ratios 1.001 and 1.00001", "fs": FS},
                    checks, {"x_period": xp})


# ============================================================================ fixtures 24 - 25 (applicability)

def _test(assessment: linearity.LinearityAssessment, name: str, key: str) -> Any:
    """A test result of the assessment, or None when the evidence is missing
    (a missing test is reported as a failed check, never as an exception)."""
    return (assessment.tests.get(name) or {}).get(key)


def _sweep_level_stimuli(levels=(1.0, 0.1)) -> tuple[np.ndarray, np.ndarray]:
    """The two stimuli of _sweep_pair's level test (linearity method revision 2
    verifies the level difference and the stimulus equivalence from them)."""
    x = _sweep(1 << 15, 50.0, 20000.0, 0.5, 1024, 4096)
    return levels[0] * x, levels[1] * x


def _sweep_pair(device, levels=(1.0, 0.1)) -> tuple[transfer.TransferEstimate, ...]:
    x = _sweep(1 << 15, 50.0, 20000.0, 0.5, 1024, 4096)
    e_a = transfer.estimate_aperiodic(levels[0] * x, device(levels[0] * x, 0), FS)
    e_r = transfer.estimate_aperiodic(levels[0] * x, device(levels[0] * x, 1), FS)
    e_b = transfer.estimate_aperiodic(levels[1] * x, device(levels[1] * x, 0), FS)
    return e_a, e_r, e_b


@case("LAB-TF-024", "Nonlinear distortion (tanh) is classified level-dependent (best linear approximation, not a "
      "universal H); an LTI biquad under the same tests shows no level dependence, and its deterministic re-render is "
      "an unverified repeat, so it is not claimed lti_consistent (OWNER-022, D8)", area="TF", kind="negative",
      dsp_ids=("DSP-001",), provenance="Farina 2000 (harmonic IRs at negative time); Pintelon & Schoukens 2012 (BLA)")
def tf_nonlinear() -> CaseBody:
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    # Deterministic software renders, as in eec62d4: the repeat (k = 1) is a second render of the same device and is
    # bit-identical to the first. Without recorded independent provenance it stays an unverified repeat (OWNER-022,
    # D8; requirement M2-REQ-008). No noise is added to make the renders distinguishable. The lti_consistent path is
    # covered by LAB-TF-036 (independent captures through a modelled measurement chain).
    lti = _sweep_pair(lambda s, _: P.iir_filter(b, a, s))
    nl = _sweep_pair(lambda s, _: P.soft_clip(s, 1.0))
    res = {}
    for name, (e_a, e_r, e_b) in (("lti", lti), ("tanh", nl)):
        res[name] = linearity.assess(repeat_pair=(e_a, e_r), level_pair=(e_a, e_b), levels_db=(-6.02, -26.02),
                                     sweep_ir=impulse.deconvolve(e_a), level_stimuli=_sweep_level_stimuli())
    checks = [exact("biquad: classification (unverified deterministic repeat, D8)", res["lti"].classification,
                    linearity.INSUFFICIENT_EVIDENCE),
              exact("biquad: repeat status", _test(res["lti"], "repeat", "status"), linearity.UNVERIFIED),
              exact("biquad: level test evaluated and not exceeded",
                    (_test(res["lti"], "level", "status"), _test(res["lti"], "level", "exceeded")) ==
                    (linearity.EVALUATED, False), True),
              exact("tanh: classification", res["tanh"].classification, linearity.LEVEL_DEPENDENT),
              exact("tanh: level test exceeded", _test(res["tanh"], "level", "exceeded"), True),
              exact("tanh: sweep harmonic (negative-time) energy above the limit",
                    _test(res["tanh"], "sweep_harmonics", "exceeded"), True),
              exact("tanh: statement names the best linear approximation",
                    "best linear approximation" in res["tanh"].statement, True),
              exact("biquad: sweep harmonic energy within the limit",
                    _test(res["lti"], "sweep_harmonics", "exceeded"), False)]
    return CaseBody({"devices": ["RBJ peaking (LTI control)", "tanh(x)/1 soft clipper"],
                     "stimulus": "faded sweep 50 Hz - 20 kHz at 0.5 and 0.05 peak", "fs": FS,
                     "repeat": "deterministic second render (bit-identical; provenance not recorded)"}, checks, {},
                    measurements={k: v.to_dict() for k, v in res.items()})


@case("LAB-TF-025", "Time-varying processing (2 Hz gain LFO, depth 0.2) is classified time_varying; no single H is "
      "claimed", area="TF", kind="negative", dsp_ids=("DSP-001",), provenance="construction (repeat at a different "
      "LFO phase)")
def tf_time_varying() -> CaseBody:
    lfo = _sweep_pair(lambda s, k: P.lfo_gain(s, FS, 2.0, 0.2, 0.0 if k == 0 else 1.0))
    res = linearity.assess(repeat_pair=(lfo[0], lfo[1]), level_pair=(lfo[0], lfo[2]), levels_db=(-6.02, -26.02),
                           level_stimuli=_sweep_level_stimuli())
    nores = linearity.assess(level_pair=(lfo[0], lfo[2]), level_stimuli=_sweep_level_stimuli())
    checks = [exact("classification", res.classification, linearity.TIME_VARYING),
              exact("repeat test exceeded", _test(res, "repeat", "exceeded"), True),
              exact("without a repeat pair the analyzer does not claim LTI", nores.classification,
                    linearity.NOT_EVALUATED)]
    return CaseBody({"device": "gain LFO 2 Hz, depth 0.2; repeat starts at a different LFO phase", "fs": FS},
                    checks, {}, measurements={"assessment": res.to_dict()})


# ============================================================================ negative fixtures: defective devices

@case("LAB-TF-N01", "Defective attenuator (0.5 dB gain error) is rejected against its declared response", area="TF",
      kind="negative", dsp_ids=("DSP-001",), provenance="construction")
def tfn_gain() -> CaseBody:
    _, _, est = aperiodic_run(lambda s: P.gain(s, 0.5 * 10 ** (0.5 / 20)))
    c, dev = deviation_verdict("declared H = 0.5, device 0.5 dB hot", est, lambda w: np.full(w.shape, 0.5 + 0j))
    return CaseBody({"declared": "H = 0.5", "actual": "0.5 x 10^(0.5/20)"}, [c], {}, measurements={"deviation": dev})


@case("LAB-TF-N02", "Defective inverter (polarity not inverted) is rejected", area="TF", kind="negative",
      dsp_ids=("DSP-002",), provenance="construction")
def tfn_polarity() -> CaseBody:
    _, _, est = periodic_run(lambda s: P.gain(s, 1.0))
    c, dev = deviation_verdict("declared H = -1, device H = +1", est, lambda w: np.full(w.shape, -1.0 + 0j))
    return CaseBody({"declared": "H = -1", "actual": "H = +1"}, [c], {}, measurements={"deviation": dev})


@case("LAB-TF-N03", "Defective delay (38 samples instead of 37) is rejected", area="TF", kind="negative",
      dsp_ids=("DSP-002", "DSP-004"), provenance="construction")
def tfn_delay() -> CaseBody:
    _, _, est = aperiodic_run(lambda s: P.delay(s, 38))
    c, dev = deviation_verdict("declared delay 37, device 38", est, lambda w: R.delay_response(37, w))
    return CaseBody({"declared": "D = 37", "actual": "D = 38"}, [c], {}, measurements={"deviation": dev})


@case("LAB-TF-N04", "Defective biquad (a1 perturbed by 1e-3) is rejected against the declared RBJ peaking filter",
      area="TF", kind="negative", dsp_ids=("DSP-001",), provenance="W3C Audio EQ Cookbook (declared device)")
def tfn_biquad() -> CaseBody:
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    a_bad = a.copy()
    a_bad[1] *= 1.001
    _, _, est = periodic_run(lambda s: P.iir_filter(b, a_bad, s))
    c, dev = deviation_verdict("declared RBJ peaking, a1 x 1.001", est, lambda w: R.rational_response(b, a, w))
    return CaseBody({"declared": "RBJ peaking 1 kHz +6 dB Q 1.41", "defect": "a1 x 1.001"}, [c], {},
                    measurements={"deviation": dev})


@case("LAB-TF-N05", "Defective one-pole low-pass (pole sign error) is rejected", area="TF", kind="negative",
      dsp_ids=("DSP-001",), provenance="construction")
def tfn_onepole() -> CaseBody:
    _, _, est = aperiodic_run(lambda s: P.onepole_lowpass(s, -0.9))
    c, dev = deviation_verdict("declared a = 0.9, device a = -0.9", est,
                               lambda w: R.onepole_lowpass_response(0.9, w))
    return CaseBody({"declared": "a = 0.9", "actual": "a = -0.9"}, [c], {}, measurements={"deviation": dev})


# M2.1 corrective-action fixtures (LAB-TF-026 onwards, LAB-TF-N06 onwards)
from dsp_lab.runner import cases_m2_1_ca as _cases_m2_1_ca  # noqa: E402,F401
