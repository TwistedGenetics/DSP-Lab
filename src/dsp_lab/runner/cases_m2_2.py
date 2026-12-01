"""M2.2 lab self-validation: secondary paths and residual echoes (LAB-SP-001 ..
analytic fixtures, LAB-SP-N01 .. negative fixtures).

Every case is pinned to the candidate configuration 5.0.0 (the default stays
4.0.0 until the owner approves 5.0.0); the version and hash are recorded in
each case result.

Independence: devices are the time-domain mock processors
(dsp_lab.signals.processors); arrivals, ringing energies and decay rates are
expected from construction (tap lists, closed-form impulse responses from
dsp_lab.reference.transfer, pole radii, Parseval sums written here); the
analyzer under test (dsp_lab.analysis.secondary) is never its own reference.
Detection statistics compare observed counts with binomial bounds computed
from the configured false-alarm probability and, for detection probability,
with the closed-form probability of a single-sample Gaussian detector.

This module is imported at the end of dsp_lab.runner.cases_m2_1_ca.
"""

from __future__ import annotations

import math
from statistics import NormalDist
from typing import Any, Callable

import numpy as np
from scipy import stats

from dsp_lab import config, errors
from dsp_lab.analysis import impulse, secondary as S, transfer
from dsp_lab.reference import transfer as R
from dsp_lab.runner.cases import K, T, TK
from dsp_lab.runner.cases_m2_1 import FS, MIN_PHASE_ZEROS, REPEATS, _sweep, exact, impulse_stimulus, multisine_period
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

CFG = "5.0.0"
L = 1 << 13                 # direct / aperiodic impulse record
PER = 4096                  # periodic stimulus period
SWEEP_N = 1 << 14           # faded sweep 100 Hz - 10 kHz (masked bands outside)
SWEEP_PAD = 4096
DSP3 = ("DSP-003",)

J_DELAY = ("Noiseless arrival delay: the fit solves the exact stationarity condition of <h, kappa_d>^2/||kappa_d||^2 "
           "(Newton with bisection safeguard, joint Gauss-Newton refinement) to ~1e-13 samples; float64 spectral sums "
           "add < 1e-10. Bound arrival_delay_numerical_samples (1e-6 samples), the same order as the absolute "
           "group-delay requirement of M2.1.")
J_AMP = ("Noiseless arrival amplitude a = <h, kappa_d>/||kappa_d||^2: rounding of float64 sums over <= 2^16 bins "
         "~1e-13 relative. Bound arrival_amplitude_numerical_rel (1e-9), as tf_complex_rel.")
J_RING = ("Ringing energy ratio against the Parseval sum of the closed-form impulse response: only samples below the "
          "numerical floor (1e-10 re main, energy < 1e-16 of it) are outside the measured region; rounding ~1e-13. "
          "Bound ringing_energy_rel (1e-6 relative).")
J_DECAY = ("Decay slope from a least-squares fit of the sampled half-cycle peaks: a sampled peak lies below the "
           "continuous envelope by at most 20 log10(1/cos(w/2)) dB (0.019 dB at 1 kHz, 48 kHz), so over >= 40 dB of "
           "fitted decay the slope error is < 1e-3 relative. Bound ringing_decay_rel (1e-3).")
J_STAT = ("Binomial bound: with the configured per-response false-alarm probability p and n independent responses, "
          "the count of responses with a false detection exceeds the (1 - detection_test_alpha) binomial quantile "
          "with probability <= detection_test_alpha (1e-3) if the detector meets its target.")


def sp(case_id: str, title: str, provenance: str, kind: str = "analytic", dsp_ids: tuple[str, ...] = DSP3):
    return case(case_id, title, area="SP", kind=kind, dsp_ids=dsp_ids, provenance=provenance, config=CFG)


# ============================================================================ measurement helpers

def direct(device: Callable[[np.ndarray], np.ndarray], *, sigma: float = 0.0, seed: int = 0,
           noiseless: bool = False, **kw):
    """Direct impulse capture. ``noiseless``: the device is a noiseless digital process, so its noise-only capture
    is exactly zero and is given to the analysis (the robust residual estimate is used otherwise)."""
    x = impulse_stimulus(L)
    y = device(x)
    noise = None
    if sigma > 0.0:
        y = y + gen.white_noise(L, sigma, seed)
        noise = gen.white_noise(L, sigma, 10 ** 6 + seed)
    ir = impulse.direct_impulse(x, y, FS, noise=noise)
    return S.analyse(ir, noise=np.zeros(L) if noiseless else noise, **kw), ir


def aperiodic(device: Callable[[np.ndarray], np.ndarray], *, x: np.ndarray | None = None, pad: int = 0,
              beta: float | None = None, sigma: float = 0.0, seed: int = 0, **kw):
    x = impulse_stimulus(L) if x is None else x
    # the device sees the stimulus followed by silence, so a delayed copy is not cut off at the stimulus end
    y = device(np.concatenate([x, np.zeros(pad)]) if pad else x)
    noise = None
    if sigma > 0.0:
        y = y + gen.white_noise(y.size, sigma, seed)
        noise = gen.white_noise(y.size, sigma, 10 ** 6 + seed)
    est = transfer.estimate_aperiodic(x, y, FS, noise=noise)
    ir = impulse.deconvolve(est, beta=beta)
    return S.analyse(ir, est, **kw), est, ir


def sweep(device: Callable[[np.ndarray], np.ndarray], *, beta: float | None = None, **kw):
    return aperiodic(device, x=_sweep(SWEEP_N, tail=0), pad=SWEEP_PAD, beta=beta, **kw)


def periodic_paths(paths: list[tuple[float, float]], *, nyquist: bool = False, warmup: int = 1, **kw):
    """Periodic multisine through ideal band-limited (fractional) delays: y = sum g x(t - d), evaluated in the time
    domain (processors.ideal_delay_periodic); without the Nyquist bin a fractional delay is exactly representable."""
    amp, ph, xp = multisine_period(PER, nyquist=nyquist)
    reps = REPEATS + warmup - 1
    y = sum(g * P.ideal_delay_periodic(PER, amp, ph, reps, d) for d, g in paths)
    est = transfer.estimate_periodic(xp, y, FS, warmup_periods=warmup)
    ir = impulse.deconvolve(est)
    return S.analyse(ir, est, **kw), est, ir


def periodic_device(device: Callable[[np.ndarray], np.ndarray], *, warmup: int = 1, strict: bool = True,
                    min_valid_bins: int | None = None, **kw):
    _amp, _ph, xp = multisine_period(PER)
    y = device(np.tile(xp, REPEATS + warmup - 1))
    est = transfer.estimate_periodic(xp, y, FS, warmup_periods=warmup, strict=strict, min_valid_bins=min_valid_bins)
    ir = impulse.deconvolve(est)
    return S.analyse(ir, est, **kw), est, ir


def of(an: S.SecondaryPathAnalysis, cls: str) -> list[dict[str, Any]]:
    return an.by_class(cls)


def near(an: S.SecondaryPathAnalysis, delay: float, cls: str | None = None, tol: float = 0.5) -> list[dict[str, Any]]:
    return [a for a in an.arrivals if abs(a["estimate"]["delay_samples"] - delay) <= tol
            and (cls is None or a["interpretation"]["class"] == cls)]


def delay_check(label: str, measured: Any, expected: float):
    return check(label, "samples", measured, expected, TK("abs", "arrival_delay_numerical_samples", "samples", J_DELAY),
                 "construction")


def amp_check(label: str, measured: Any, expected: float):
    return check(label, "ratio", measured, expected, TK("rel", "arrival_amplitude_numerical_rel", "ratio", J_AMP),
                 "construction")


def ring_check(label: str, measured: Any, expected: float):
    if expected == 0.0:
        return check(label, "energy ratio", measured, None,
                     T("max", K("ringing_energy_rel"), "energy ratio", J_RING, key="ringing_energy_rel"),
                     "construction (no ringing)")
    return check(label, "energy ratio", measured, expected,
                 TK("rel", "ringing_energy_rel", "energy ratio", J_RING), "Parseval sum of the closed-form response")


def arrival_checks(an: S.SecondaryPathAnalysis, label: str, delay: float, amp: float, cls: str = S.SECONDARY,
                   trusted: bool | None = True) -> list:
    hits = near(an, delay, cls)
    out = [exact(f"{label}: one {cls} at {delay:g} samples", len(hits), 1, "arrivals")]
    if hits:
        a = hits[0]
        out += [delay_check(f"{label}: relative delay", a["estimate"]["delay_samples"], delay),
                amp_check(f"{label}: relative amplitude", a["estimate"]["amplitude_rel"], amp),
                exact(f"{label}: polarity", a["estimate"]["polarity"], "same" if amp > 0 else "inverted")]
        if trusted is not None:
            out.append(exact(f"{label}: trusted", a["trust"]["trusted"], trusted))
    return out


def main_checks(an: S.SecondaryPathAnalysis, label: str, time: float, amp: float) -> list:
    return [exact(f"{label}: assessed", an.status, "assessed"),
            delay_check(f"{label}: main arrival time", an.main["time_samples"], time),
            amp_check(f"{label}: main arrival amplitude", an.main["amplitude"], amp)]


def none_of(an: S.SecondaryPathAnalysis, label: str, *classes: str) -> list:
    return [exact(f"{label}: no {c}", len(of(an, c)), 0, "arrivals") for c in classes]


def binom_upper(n: int, p: float) -> float:
    return float(stats.binom.ppf(1.0 - K("detection_test_alpha"), n, p))


def ringing_reference(h: np.ndarray) -> tuple[int, float, float]:
    """(peak index, pre/main, post/main) energy ratios of a closed-form response with a one-sample main arrival."""
    k = int(np.argmax(np.abs(h)))
    m = float(h[k] ** 2)
    return k, float(np.sum(h[:k] ** 2)) / m, float(np.sum(h[k + 1:] ** 2)) / m


# ============================================================================ analytic fixtures

@sp("LAB-SP-001", "Identity response: one main arrival at t = 0, no secondary arrival and no ringing (direct, "
    "aperiodic impulse, periodic multisine, masked-band sweep with beta = 1e-3)",
    "construction (y = x); K = M W modelled")
def sp_identity() -> CaseBody:
    checks: list = []
    meas: dict[str, Any] = {}
    for label, (an, *_r) in (("direct", direct(lambda s: s)), ("aperiodic impulse", aperiodic(lambda s: s)),
                             ("periodic multisine", periodic_device(lambda s: s)),
                             ("sweep beta 1e-3", sweep(lambda s: s, beta=1e-3))):
        checks += main_checks(an, label, 0.0, 1.0)
        checks += none_of(an, label, S.SECONDARY, S.AMBIGUOUS, S.RINGING)
        checks += [ring_check(f"{label}: pre-ringing energy", an.ringing["pre"]["energy_rel"], 0.0),
                   ring_check(f"{label}: post-ringing energy", an.ringing["post"]["energy_rel"], 0.0)]
        meas[f"{label}: kernel"] = an.kernel
    return CaseBody({"device": "identity", "fs": FS}, checks, {}, measurements=meas)


@sp("LAB-SP-002", "Pure positive delay: integer 100 samples (direct, aperiodic: absolute time) and fractional 100.37 "
    "(periodic ideal delay: time modulo the period); no secondary arrival", "construction (ideal delay)")
def sp_delay() -> CaseBody:
    checks: list = []
    an, _ = direct(lambda s: P.delay(s, 100))
    checks += main_checks(an, "direct D = 100", 100.0, 1.0) + none_of(an, "direct", S.SECONDARY, S.AMBIGUOUS)
    checks.append(exact("direct: main time is absolute", an.main["time_absolute"], True))
    an, *_ = aperiodic(lambda s: P.delay(s, 100))
    checks += main_checks(an, "aperiodic D = 100", 100.0, 1.0) + none_of(an, "aperiodic", S.SECONDARY, S.AMBIGUOUS)
    an, *_ = periodic_paths([(100.37, 1.0)])
    checks += main_checks(an, "periodic D = 100.37", 100.37, 1.0)
    checks += none_of(an, "periodic", S.SECONDARY, S.AMBIGUOUS, S.RINGING)
    checks += [exact("periodic: main time is not absolute", an.main["time_absolute"], False),
               exact("periodic: time modulus = period", an.main["time_modulus_samples"], PER)]
    return CaseBody({"device": "y = x[n - D]", "fs": FS}, checks, {})


@sp("LAB-SP-003", "Single secondary echo g = 0.25 at 113 samples: detected, delay, amplitude, polarity, level and energy",
    "construction (y = x + 0.25 x[n - 113])")
def sp_single_echo() -> CaseBody:
    checks: list = []
    dev = lambda s: P.echoes(s, [(113, 0.25)])                                   # noqa: E731
    for label, an in (("direct", direct(dev)[0]), ("aperiodic", aperiodic(dev)[0]),
                      ("periodic", periodic_device(dev)[0])):
        checks += main_checks(an, label, 0.0, 1.0)
        checks += arrival_checks(an, label, 113.0, 0.25)
        checks += [exact(f"{label}: exactly one reported arrival", len(an.arrivals), 1, "arrivals")]
        hit = near(an, 113.0)
        if hit:
            checks.append(check(f"{label}: level re main", "dB", hit[0]["estimate"]["level_db_re_main"],
                                20.0 * math.log10(0.25), TK("abs", "tf_magnitude_db", "dB", J_AMP), "20 log10 0.25"))
    return CaseBody({"device": "y = x + 0.25 x[n-113]", "fs": FS}, checks, {})


@sp("LAB-SP-004", "Mandatory echo g = 0.02 (-34 dB) at 37 samples: detected and quantified (direct, aperiodic, "
    "periodic, masked-band sweep with beta = 1e-3); with white noise (amplitude 20 sigma) detected in every one of 20 "
    "seeded captures", "construction; M2-REQ-001 item 6 (the M1 undetected-echo case)")
def sp_echo_37() -> CaseBody:
    checks: list = []
    dev = lambda s: P.echoes(s, [(37, 0.02)])                                    # noqa: E731
    for label, an in (("direct", direct(dev)[0]), ("aperiodic", aperiodic(dev)[0]),
                      ("periodic", periodic_device(dev)[0]), ("sweep beta 1e-3", sweep(dev, beta=1e-3)[0])):
        checks += main_checks(an, label, 0.0, 1.0) + arrival_checks(an, label, 37.0, 0.02)
        checks.append(exact(f"{label}: no other secondary arrival", len(of(an, S.SECONDARY)), 1, "arrivals"))
    found, errs = 0, []
    sigma = 0.001
    for seed in range(20):
        an, _ = direct(dev, sigma=sigma, seed=100 + seed)
        hit = near(an, 37.0, S.SECONDARY)
        found += bool(hit)
        if hit:
            errs.append(abs(hit[0]["estimate"]["amplitude_rel"] - 0.02))
    checks += [exact("noisy (sigma 1e-3): detected in every capture", found, 20, "captures"),
               check("noisy: largest amplitude error", "ratio", max(errs) if errs else None, None,
                     T("max", K("statistical_k_sigma") * sigma, "ratio",
                       "One-sample amplitude estimate with Gaussian noise sigma: |error| <= k sigma.",
                       key="statistical_k_sigma x sigma"), "noise model")]
    return CaseBody({"device": "y = x + 0.02 x[n-37]", "fs": FS, "seeds": "100..119 (noise reference 10^6 + seed)"},
                    checks, {})


ECHOES = ((23, 0.5), (61, -0.25), (149, 0.1), (400, 0.01))


@sp("LAB-SP-005", "Multiple secondary paths (23: 0.5, 61: -0.25, 149: 0.1, 400: 0.01): every path detected and "
    "quantified, nothing else reported (direct, masked-band sweep)", "construction")
def sp_multi() -> CaseBody:
    checks: list = []
    dev = lambda s: P.echoes(s, list(ECHOES))                                    # noqa: E731
    for label, an in (("direct", direct(dev)[0]), ("sweep", sweep(dev)[0])):
        checks += main_checks(an, label, 0.0, 1.0)
        for d, g in ECHOES:
            checks += arrival_checks(an, f"{label} {d}", float(d), g)
        checks.append(exact(f"{label}: no other reported arrival", len(an.arrivals), len(ECHOES), "arrivals"))
    return CaseBody({"device": "four echoes", "taps": [list(e) for e in ECHOES], "fs": FS}, checks, {})


@sp("LAB-SP-006", "Positive and negative polarity echoes (+0.1 at 50, -0.1 at 90): polarity reported", "construction")
def sp_polarity() -> CaseBody:
    an, _ = direct(lambda s: P.echoes(s, [(50, 0.1), (90, -0.1)]))
    checks = arrival_checks(an, "+0.1 at 50", 50.0, 0.1) + arrival_checks(an, "-0.1 at 90", 90.0, -0.1)
    an2, _ = direct(lambda s: -P.echoes(s, [(50, 0.1)]))
    checks += [exact("inverted device: main polarity", an2.main["polarity"], "negative")]
    checks += arrival_checks(an2, "inverted device, echo", 50.0, 0.1)
    return CaseBody({"device": "echoes of both polarities", "fs": FS}, checks, {})


@sp("LAB-SP-007", "Fractional-sample delays: main path 10.3 and echo 0.05 at 57.65 (relative 47.35) through ideal "
    "band-limited delays; no interpolation sidelobe reported as an arrival", "construction (ideal delays)")
def sp_fractional() -> CaseBody:
    an, *_ = periodic_paths([(10.3, 1.0), (57.65, 0.05)])
    checks = main_checks(an, "main", 10.3, 1.0) + arrival_checks(an, "echo", 47.35, 0.05)
    checks += [exact("exactly one reported arrival", len(an.arrivals), 1, "arrivals")]
    an2, *_ = periodic_paths([(0.5, 1.0), (20.25, -0.3)])
    checks += main_checks(an2, "half-sample main", 0.5, 1.0) + arrival_checks(an2, "echo -0.3", 19.75, -0.3)
    return CaseBody({"device": "ideal fractional delays", "fs": FS, "period": PER}, checks, {})


@sp("LAB-SP-008", "Overlapping arrivals: 0.5 at 3 samples resolved with a full-band kernel; with a band-limited "
    "kernel (sweep) 0.5 at 1 (inside the half-amplitude main lobe), 0.5 at 3 (a single arrival beside the main) and "
    "0.3 at 8 (within the kernel's resolution width, F-M2.2-3) are ambiguous, 0.3 at 12 is resolved; parameters "
    "estimated exactly and never merged into the main arrival", "construction (tap list); kernel |IDFT(M)|")
def sp_overlap() -> CaseBody:
    checks: list = []
    an, _ = direct(lambda s: P.echoes(s, [(3, 0.5)]))
    checks += main_checks(an, "full band", 0.0, 1.0) + arrival_checks(an, "full band 0.5 at 3", 3.0, 0.5)
    for d, g, cls in ((1, 0.5, S.AMBIGUOUS), (3, 0.5, S.AMBIGUOUS), (8, 0.3, S.AMBIGUOUS), (12, 0.3, S.SECONDARY)):
        an, est, _ir = sweep(lambda s: P.echoes(s, [(d, g)]))
        label = f"band-limited {g} at {d}"
        checks += main_checks(an, label, 0.0, 1.0)
        checks += arrival_checks(an, label, float(d), g, cls, trusted=(cls == S.SECONDARY))
        checks.append(exact(f"{label}: exactly one reported arrival", len(an.arrivals), 1, "arrivals"))
        if d == 1:
            checks.append(exact("band-limited kernel: main lobe half-width >= 1 sample",
                                an.kernel["main_lobe_halfwidth_samples"] >= 1, True))
            # Resolution lobe from the mask alone (beta = 0: K = M): last lag, moving out while |kappa| does not
            # increase, at which |kappa| >= 0.1 peak. 0.3 at 8 (cluster gap 5) lies within twice it; 12 (gap 9) beyond.
            m = est.magnitude_valid.astype(float)
            k = np.abs(np.fft.irfft(m, 2 * (m.size - 1)))
            i = 1
            while k[i] >= 0.1 * k[0] and k[i] <= k[i - 1]:
                i += 1
            checks.append(exact("band-limited kernel: -20 dB resolution half-width (from |IDFT(M)|)",
                                an.kernel["resolution_lobe_halfwidth_samples"], i - 1, "samples"))
    return CaseBody({"device": "two close arrivals", "fs": FS}, checks, {})


def _biquad(kind: str, f0: float, q: float, g: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    b, a = R.rbj_biquad(kind, f0, FS, q, g)
    return np.asarray(b) / a[0], np.asarray(a) / a[0]


def _filter_ringing_checks(label: str, b, a, dense: bool = True) -> tuple[list, dict[str, Any]]:
    an, _ = direct(lambda s: P.iir_filter(b, a, s), noiseless=True)
    h = R.rational_impulse_response(b, a, L)
    k, pre, post = ringing_reference(h)
    r = math.sqrt(a[2])
    ext = an.ringing["post"].get("decay_extrapolation") or {}
    checks = [exact(f"{label}: assessed", an.status, "assessed"),
              exact(f"{label}: main arrival at the response peak", an.main["time_samples"], k, "samples"),
              *none_of(an, label, S.SECONDARY, S.AMBIGUOUS),
              ring_check(f"{label}: pre-ringing energy", an.ringing["pre"]["energy_rel"], pre),
              ring_check(f"{label}: post-ringing energy", an.ringing["post"]["energy_rel"], post),
              check(f"{label}: post-ringing decay", "dB/sample", ext.get("slope_db_per_sample"), 20.0 * math.log10(r),
                    TK("rel", "ringing_decay_rel", "ratio", J_DECAY), "pole radius sqrt(a2)")]
    return checks, {f"{label}: ringing": an.ringing}


@sp("LAB-SP-009", "High-Q filters (RBJ peaking Q 10 +12 dB and lowpass Q 10 at 1 kHz): ringing characterised "
    "(pre/post energy, decay rate), never reported as an echo", "reference.transfer.rational_impulse_response; pole "
    "radius")
def sp_high_q() -> CaseBody:
    checks: list = []
    meas: dict[str, Any] = {}
    for label, args in (("peaking Q10", ("peaking", 1000.0, 10.0, 12.0)), ("lowpass Q10", ("lowpass", 1000.0, 10.0))):
        b, a = _biquad(*args)
        c, m = _filter_ringing_checks(label, b, a)
        checks += c
        meas.update(m)
    return CaseBody({"devices": "RBJ biquads", "fs": FS}, checks, {}, measurements=meas)


@sp("LAB-SP-010", "All-pass filters (first order a = 0.999; second order r = 0.995 at 2 kHz): long ringing, no "
    "arrival reported; post-ringing energy (1 - h0^2)/h0^2 from unit energy. First order a = 0.45 through the "
    "masked-band sweep (100 Hz - 10 kHz, beta = 1e-3): its in-band dispersion leaves a residual near the main arrival "
    "that is ambiguous, never a secondary arrival (calibration findings F-M2.2-1, F-M2.2-3)",
    "all-pass energy identity; pole radius")
def sp_allpass() -> CaseBody:
    checks: list = []
    an, _ = direct(lambda s: P.allpass1(s, 0.999), noiseless=True)
    checks += [exact("first order: main at t = 0", an.main["time_samples"], 0, "samples"),
               *none_of(an, "first order", S.SECONDARY, S.AMBIGUOUS),
               ring_check("first order: post-ringing energy", an.ringing["post"]["energy_rel"],
                          (1.0 - 0.999 ** 2) / 0.999 ** 2)]
    r, th = 0.995, 2.0 * math.pi * 2000.0 / FS
    a = np.array([1.0, -2.0 * r * math.cos(th), r * r])
    c, meas = _filter_ringing_checks("second order", a[::-1].copy(), a)
    checks += c
    checks.append(ring_check("second order: post-ringing energy from unit energy",
                             meas["second order: ringing"]["post"]["energy_rel"], (1.0 - r ** 4) / r ** 4))
    # F-M2.2-1: an all-pass is one dispersive path; in a band-limited measurement the difference between its in-band
    # response and one arrival through the kernel is a derivative-like residual a few samples from the main arrival.
    bl, _est, _ir = sweep(lambda s: P.allpass1(s, 0.45), beta=1e-3)
    amb = of(bl, S.AMBIGUOUS)
    sims = [a["observation"]["kernel_shape_similarity"] for a in bl.arrivals if "kernel_shape_similarity"
            in a["observation"]]
    checks += [*none_of(bl, "first order a = 0.45, band-limited", S.SECONDARY),
               exact("first order a = 0.45, band-limited: dispersion residual reported as ambiguous", len(amb) >= 1,
                     True),
               exact("first order a = 0.45, band-limited: shape similarities lie in [0, 1]",
                     all(0.0 <= s <= 1.0 for s in sims), True)]
    meas["first order a = 0.45, band-limited: arrivals"] = [
        {"class": a["interpretation"]["class"], "delay_samples": a["estimate"]["delay_samples"],
         "level_db_re_main": a["estimate"]["level_db_re_main"],
         "kernel_shape_similarity": a["observation"].get("kernel_shape_similarity")} for a in bl.arrivals]
    return CaseBody({"devices": "all-pass", "fs": FS}, checks, {}, measurements=meas)


BL_MIN_PHASE_ZEROS = (0.0153 + 0.4644j, 0.0153 - 0.4644j, 0.6378 + 0.5671j, 0.6378 - 0.5671j)


@sp("LAB-SP-011", "Minimum-phase FIR (8 taps, zeros inside the unit circle): sparse main-path response, every tap "
    "estimated; ringing energies equal the tap sums; no secondary arrival. A 5-tap minimum-phase FIR through the "
    "masked-band sweep (beta = 1e-3), whose best single arrival lies before t = 0: its band-limited response stays one "
    "main-path response, no secondary arrival (calibration finding F-M2.2-2)", "construction (tap list)")
def sp_min_phase() -> CaseBody:
    taps = P.expand_roots(MIN_PHASE_ZEROS)
    an, _ = direct(lambda s: P.fir_filter(taps, s))
    k, pre, post = ringing_reference(taps)
    checks = [exact("main arrival at the largest tap", an.main["time_samples"], k, "samples"),
              amp_check("main amplitude = largest tap", an.main["amplitude"], float(taps[k])),
              *none_of(an, "min-phase", S.SECONDARY),
              ring_check("pre-ringing energy", an.ringing["pre"]["energy_rel"], pre),
              ring_check("post-ringing energy", an.ringing["post"]["energy_rel"], post),
              exact("main-path model", an.ringing["main_path_model"].split(":")[0], "sparse")]
    t5 = P.expand_roots(BL_MIN_PHASE_ZEROS).real
    bl, _est, _ir = sweep(lambda s: P.fir_filter(t5, s), beta=1e-3)
    checks += [exact("5 taps, band-limited: best single arrival before t = 0", bl.main["time_samples"] < -0.5, True),
               exact("5 taps, band-limited: main-path cluster identified", bl.diagnostics["main_cluster"] is not None,
                     True),
               *none_of(bl, "5 taps, band-limited", S.SECONDARY)]
    meas = {"5 taps, band-limited": {"taps": [float(v) for v in t5], "main_time_samples": bl.main["time_samples"],
                                      "arrivals": [{"class": a["interpretation"]["class"],
                                                    "delay_samples": a["estimate"]["delay_samples"]}
                                                   for a in bl.arrivals]}}
    return CaseBody({"device": "minimum-phase FIR", "taps": [float(t) for t in taps], "fs": FS}, checks, {},
                    measurements=meas)


@sp("LAB-SP-012", "Linear-phase FIR (63-tap Hann-windowed sinc, fc 0.25): symmetric pre- and post-ringing equal to "
    "the tap sums; no arrival reported", "construction (processors.hann_windowed_sinc formula)")
def sp_linear_phase() -> CaseBody:
    taps = P.hann_windowed_sinc(63, 0.25)
    an, _ = direct(lambda s: P.fir_filter(taps, s))
    k, pre, post = ringing_reference(taps)
    checks = [exact("main arrival at the centre tap", an.main["time_samples"], 31, "samples"),
              *none_of(an, "linear-phase", S.SECONDARY, S.AMBIGUOUS),
              ring_check("pre-ringing energy", an.ringing["pre"]["energy_rel"], pre),
              ring_check("post-ringing energy", an.ringing["post"]["energy_rel"], post),
              ring_check("pre-ringing equals post-ringing (symmetric taps)", an.ringing["pre"]["energy_rel"], post)]
    return CaseBody({"device": "linear-phase FIR", "fs": FS}, checks, {})


def _oversampling_round_trip(h2: np.ndarray) -> Callable[[np.ndarray], np.ndarray]:
    def dev(x: np.ndarray) -> np.ndarray:
        u = np.zeros(2 * x.size)
        u[::2] = x
        return 2.0 * P.fir_filter(h2, u)[::2]
    return dev


@sp("LAB-SP-013", "Oversampling and sample-rate-conversion filters: a 2x up/down round trip (127-tap Hann lowpass at "
    "the doubled rate) and a long resampler-style lowpass (255 taps, fc 0.45): linear-phase ringing, no arrival",
    "construction (polyphase identity g[n] = 2 h[2n]; tap lists)")
def sp_resampling() -> CaseBody:
    checks: list = []
    h2 = P.hann_windowed_sinc(129, 0.22)
    g = 2.0 * h2[::2]                                       # even polyphase component: the base-rate equivalent
    an, _ = direct(_oversampling_round_trip(h2))
    k, pre, post = ringing_reference(g)
    checks += [exact("2x round trip: main at the centre", an.main["time_samples"], k, "samples"),
               *none_of(an, "2x round trip", S.SECONDARY, S.AMBIGUOUS),
               ring_check("2x round trip: pre-ringing", an.ringing["pre"]["energy_rel"], pre),
               ring_check("2x round trip: post-ringing", an.ringing["post"]["energy_rel"], post)]
    h = P.hann_windowed_sinc(255, 0.45)
    an, _ = direct(lambda s: P.fir_filter(h, s))
    k, pre, post = ringing_reference(h)
    checks += [exact("resampler lowpass: main at the centre", an.main["time_samples"], k, "samples"),
               *none_of(an, "resampler lowpass", S.SECONDARY, S.AMBIGUOUS),
               ring_check("resampler lowpass: pre-ringing", an.ringing["pre"]["energy_rel"], pre),
               ring_check("resampler lowpass: post-ringing", an.ringing["post"]["energy_rel"], post)]
    return CaseBody({"devices": "oversampling round trip; resampler lowpass", "fs": FS}, checks, {})


@sp("LAB-SP-014", "Masked frequency bands (sweep 100 Hz - 10 kHz): the combined kernel's sidelobes are modelled, not "
    "reported; the echo is quantified; masked-bin content appears only as reconstruction artifacts (R13-1, R13-2)",
    "construction; K = M W")
def sp_masked() -> CaseBody:
    checks: list = []
    an, est, ir = sweep(lambda s: s)
    checks += main_checks(an, "identity", 0.0, 1.0) + none_of(an, "identity", S.SECONDARY, S.AMBIGUOUS, S.RINGING)
    checks += [exact("identity: bins masked", an.kernel["masked_bins"] > 0, True),
               exact("identity: kernel sidelobes present (> -40 dB)", an.kernel["peak_sidelobe_db"] > -40.0, True),
               exact("identity: raw-only features are reconstruction artifacts",
                     all(a["interpretation"]["class"] == S.ARTIFACT and not a["trust"]["trusted"]
                         for a in an.reconstruction_artifacts), True)]
    an, *_ = sweep(lambda s: P.echoes(s, [(37, 0.02)]))
    checks += arrival_checks(an, "echo 0.02 at 37", 37.0, 0.02)
    checks.append(exact("echo: exactly one reported arrival", len(an.arrivals), 1, "arrivals"))
    return CaseBody({"stimulus": "faded sweep 100 Hz - 10 kHz", "fs": FS}, checks, {},
                    measurements={"kernel": an.kernel})


@sp("LAB-SP-015", "Regularised reconstruction (beta = 1e-3, sweep): the regularisation weight W is part of the kernel, "
    "so amplitudes are unbiased although W departs from 1 on valid bins", "construction; K = M W")
def sp_regularised() -> CaseBody:
    an, est, ir = sweep(lambda s: P.echoes(s, [(37, 0.02)]), beta=1e-3)
    checks = main_checks(an, "beta 1e-3", 0.0, 1.0) + arrival_checks(an, "echo", 37.0, 0.02)
    checks += [exact("W < 0.9 on some valid bin (regularisation acts)", an.kernel["regularization_weight_min_valid"] < 0.9,
                     True),
               exact("regularisation bias reported by M2.1 > 0.1", ir.diagnostics["regularization_bias_max_valid"] > 0.1,
                     True),
               ring_check("post-ringing energy (none)", an.ringing["post"]["energy_rel"], 0.0)]
    return CaseBody({"stimulus": "faded sweep 100 Hz - 10 kHz", "beta": 1e-3, "fs": FS}, checks, {},
                    measurements={"kernel": an.kernel})


def _fp_count(make: Callable[[int], S.SecondaryPathAnalysis], seeds: range) -> tuple[int, list[float]]:
    fp, levels = 0, []
    for seed in seeds:
        d = make(seed).detections()
        fp += bool(d)
        levels += [a["estimate"]["level_db_re_main"] for a in d]
    return fp, levels


@sp("LAB-SP-016", "Gaussian noise: echo-free responses stay within the false-alarm target (direct with a noise "
    "reference, aperiodic with a noise reference, direct without one); detection probability of a -46 dB echo agrees "
    "with the closed-form single-sample detector", "binomial bounds; Pd = Q(z - a/s) + Q(z + a/s)")
def sp_gaussian() -> CaseBody:
    pfa = float(config.active().validity("secondary_paths", "false_alarm_probability"))
    checks: list = []
    meas: dict[str, Any] = {}
    for label, make, seeds in (
            ("direct, noise reference", lambda s: direct(lambda v: v, sigma=1e-3, seed=s)[0], range(1000, 1200)),
            ("aperiodic, noise reference", lambda s: aperiodic(lambda v: v, sigma=1e-3, seed=s)[0], range(2000, 2060)),
            ("direct, residual noise estimate",
             lambda s: S.analyse(impulse.direct_impulse(impulse_stimulus(L), impulse_stimulus(L)
                                                        + gen.white_noise(L, 1e-3, s), FS,
                                                        noise=gen.white_noise(L, 1e-3, 10 ** 6 + s))),
             range(3000, 3200))):
        fp, lv = _fp_count(make, seeds)
        n = len(seeds)
        meas[label] = {"responses": n, "with_false_detection": fp, "levels_db": lv, "seeds": [seeds.start, seeds.stop]}
        checks.append(check(f"{label}: responses with a false detection ({n})", "responses", fp, None,
                            T("max", binom_upper(n, pfa), "responses", J_STAT,
                              key="binomial quantile (1 - detection_test_alpha; n, false_alarm_probability)"),
                            "binomial"))
    a_rel, sig = 0.005, 1e-3
    hits = 0
    for seed in range(4000, 4100):
        an, _ = direct(lambda v: P.echoes(v, [(37, a_rel)]), sigma=sig, seed=seed)
        hits += bool(near(an, 37.0, S.SECONDARY, tol=1.0))
    z = an.noise["z"]
    q = lambda v: 1.0 - NormalDist().cdf(v)                                      # noqa: E731
    pd = q(z - a_rel / sig) + q(z + a_rel / sig)
    alpha = K("detection_test_alpha")
    trials = 100
    lo = float(stats.binom.ppf(alpha / 2.0, trials, pd))
    hi = float(stats.binom.ppf(1.0 - alpha / 2.0, trials, pd))
    meas["detection a/sigma = 5"] = {"hits": hits, "trials": 100, "pd_theory": pd, "z": z}
    checks += [check("a/sigma = 5: detections (100 captures) >= lower binomial bound", "captures", hits, None,
                     T("min", lo, "captures", J_STAT, key="binomial quantile (detection_test_alpha / 2; 100, Pd)"),
                     "Q(z - a/s) + Q(z + a/s)"),
               check("a/sigma = 5: detections <= upper binomial bound", "captures", hits, None,
                     T("max", hi, "captures", J_STAT, key="binomial quantile (1 - detection_test_alpha / 2; 100, Pd)"),
                     "Q(z - a/s) + Q(z + a/s)")]
    return CaseBody({"noise": "white Gaussian, sigma 1e-3 re main", "fs": FS}, checks, {}, measurements=meas)


def _coloured(n: int, seed: int, rms: float) -> np.ndarray:
    w = gen.white_noise(n + 2048, 1.0, seed)
    c = P.iir_filter([1.0], [1.0, -0.95], w)[2048:]
    return rms * c / float(np.sqrt(np.mean(c * c)))


@sp("LAB-SP-017", "Coloured (AR(1), pole 0.95) noise with a noise reference: no false detection beyond the target; the "
    "0.02 echo at 37 still detected", "binomial bounds; construction")
def sp_coloured() -> CaseBody:
    pfa = float(config.active().validity("secondary_paths", "false_alarm_probability"))
    x = impulse_stimulus(L)
    fp, found = 0, 0
    fp_seeds = range(5000, 5100)
    for seed in fp_seeds:
        nz, ref = _coloured(L, seed, 1e-3), _coloured(L, 10 ** 6 + seed, 1e-3)
        est = transfer.estimate_aperiodic(x, x + nz, FS, noise=ref)
        fp += bool(S.analyse(impulse.deconvolve(est), est).detections())
    for seed in range(5200, 5220):
        nz, ref = _coloured(L, seed, 1e-3), _coloured(L, 10 ** 6 + seed, 1e-3)
        est = transfer.estimate_aperiodic(x, P.echoes(x, [(37, 0.02)]) + nz, FS, noise=ref)
        found += bool(near(S.analyse(impulse.deconvolve(est), est), 37.0, S.SECONDARY, tol=1.0))
    checks = [check("echo-free responses with a false detection (100)", "responses", fp, None,
                    T("max", binom_upper(len(fp_seeds), pfa), "responses", J_STAT,
                      key="binomial quantile (1 - detection_test_alpha; n, false_alarm_probability)"), "binomial"),
              exact("echo 0.02 at 37 detected in every capture (20)", found, 20, "captures")]
    return CaseBody({"noise": "AR(1) pole 0.95, rms 1e-3", "seeds": "5000..5099, 5200..5219", "fs": FS}, checks, {},
                    measurements={"false_detections": fp, "detections": found})


HUM = (1e-3, 5e-4, 2.5e-4)           # 50, 100, 150 Hz interference amplitudes (re the impulse)


def _quantise(y: np.ndarray, bits: int, seed: int) -> np.ndarray:
    q = 2.0 ** (1 - bits)
    rng = np.random.default_rng(seed)
    d = (rng.random(y.size) - rng.random(y.size)) * q                     # TPDF dither
    return np.round((y + d) / q) * q


@sp("LAB-SP-018", "Quantisation noise (16-bit capture with TPDF dither, sweep): no false detection; echo at -60 dB "
    "still detected", "construction; binomial bound")
def sp_quantisation() -> CaseBody:
    pfa = float(config.active().validity("secondary_paths", "false_alarm_probability"))
    xs = _sweep(SWEEP_N, tail=0)
    fp, found = 0, 0
    silence = np.zeros(xs.size + SWEEP_PAD)
    fp_seeds = range(6000, 6020)
    for seed in fp_seeds:
        y = _quantise(np.concatenate([xs, np.zeros(SWEEP_PAD)]), 16, seed)
        est = transfer.estimate_aperiodic(xs, y, FS, noise=_quantise(silence, 16, 10 ** 6 + seed))
        fp += bool(S.analyse(impulse.deconvolve(est), est).detections())
    for seed in range(6100, 6110):
        y = _quantise(np.concatenate([P.echoes(xs, [(37, 0.001)]), np.zeros(SWEEP_PAD)]), 16, seed)
        est = transfer.estimate_aperiodic(xs, y, FS, noise=_quantise(silence, 16, 10 ** 6 + seed))
        found += bool(near(S.analyse(impulse.deconvolve(est), est), 37.0, S.SECONDARY, tol=1.0))
    checks = [check("echo-free 16-bit captures with a false detection (20)", "responses", fp, None,
                    T("max", binom_upper(len(fp_seeds), pfa), "responses", J_STAT,
                      key="binomial quantile (1 - detection_test_alpha; n, false_alarm_probability)"), "binomial"),
              exact("echo -60 dB at 37 detected in every 16-bit capture (10)", found, 10, "captures")]
    return CaseBody({"capture": "16-bit, TPDF dither", "seeds": "6000..6019, 6100..6109", "fs": FS}, checks, {},
                    measurements={"false_detections": fp, "detections": found})


@sp("LAB-SP-019", "Periodic interference (50 Hz hum with harmonics at -60 dB re the impulse) in capture and noise "
    "reference: not reported as an arrival; the echo is still found", "construction")
def sp_hum() -> CaseBody:
    n = np.arange(L)

    def hum(phase: float) -> np.ndarray:
        return sum(HUM[k] * np.sin(2 * math.pi * 50.0 * (k + 1) * n / FS + phase * (k + 1)) for k in range(3))
    x = impulse_stimulus(L)
    checks: list = []
    for label, dev in (("echo-free", lambda s: s), ("echo 0.02 at 37", lambda s: P.echoes(s, [(37, 0.02)]))):
        ir = impulse.direct_impulse(x, dev(x) + hum(0.3), FS, noise=hum(1.1), strict=False)
        an = S.analyse(ir, noise=hum(1.1))
        if label == "echo-free":
            checks += none_of(an, label, S.SECONDARY)
        else:
            hit = near(an, 37.0, S.SECONDARY)
            checks += [exact(f"{label}: detected", len(hit), 1, "arrivals")]
            if hit:
                checks += [delay_check(f"{label}: relative delay", hit[0]["estimate"]["delay_samples"], 37.0),
                           check(f"{label}: amplitude error", "ratio", abs(hit[0]["estimate"]["amplitude_rel"] - 0.02),
                                 None, T("max", sum(HUM), "ratio", "The interference adds at most the sum of its "
                                         "component amplitudes to any one sample.", key="sum of hum amplitudes"),
                                 "construction")]
    return CaseBody({"interference": "50/100/150 Hz", "amplitudes": list(HUM), "fs": FS}, checks, {})


@sp("LAB-SP-020", "Silent responses: no arrival is invented (not assessable, absent peak) for a direct capture and "
    "for a periodic deconvolution", "construction (y = 0); LAB-M2-013")
def sp_silent() -> CaseBody:
    an, _ = direct(lambda s: np.zeros_like(s))
    checks = [exact("direct: not assessable", an.status, "not_assessable"),
              exact("direct: no arrival", len(an.arrivals), 0, "arrivals"),
              exact("direct: no main arrival", an.main is None, True)]
    an, *_ = periodic_device(lambda s: np.zeros_like(s))
    checks += [exact("periodic: not assessable", an.status, "not_assessable"),
               exact("periodic: no arrival", len(an.arrivals), 0, "arrivals")]
    return CaseBody({"device": "y = 0", "fs": FS}, checks, {})


@sp("LAB-SP-021", "Time-varying responses: a strongly modulated echo path is refused by the strict periodic estimate; "
    "analysed non-strictly, every arrival is untrusted (time variance); external evidence also removes trust (R13-5)",
    "construction (echo gain 0.02 (1 + 0.9 sin 2 pi 3 t))")
def sp_time_varying() -> CaseBody:
    def dev(s: np.ndarray) -> np.ndarray:
        return s + P.lfo_gain(P.delay(s, 37) * 0.02, FS, 3.0, 0.9)
    _amp, _ph, xp = multisine_period(PER)
    checks = [expect_error("strict periodic estimate", lambda: transfer.estimate_periodic(
        xp, dev(np.tile(xp, REPEATS)), FS), errors.NON_STATIONARY, "construction")]
    an, est, _ = periodic_device(dev, strict=False)
    checks += [exact("non-strict: time variance violated", an.trust["time_variance"]["status"], "violated"),
               exact("non-strict: arrivals reported (diagnostic)", len(an.arrivals) > 0, True),
               exact("non-strict: no arrival trusted", any(a["trust"]["trusted"] for a in an.arrivals), False)]
    an2, _ = direct(lambda s: P.echoes(s, [(37, 0.02)]), time_variance_detected=True)
    checks += [exact("external evidence: arrival kept", len(near(an2, 37.0, S.SECONDARY)), 1, "arrivals"),
               exact("external evidence: arrival untrusted", near(an2, 37.0)[0]["trust"]["trusted"], False)]
    return CaseBody({"device": "time-varying echo path", "fs": FS}, checks, {})


@sp("LAB-SP-022", "Circularly aliased arrivals (periodic): an echo at P + 37 is reported at 37 modulo P (not absolute); "
    "an echo at exactly P folds onto the main arrival (gain 1.02, no arrival: resolution limit); a response longer "
    "than the period is flagged as time-aliased and untrusted", "construction")
def sp_aliased() -> CaseBody:
    checks: list = []
    an, *_ = periodic_device(lambda s: P.echoes(s, [(PER + 37, 0.02)]), warmup=2)
    checks += arrival_checks(an, "echo at P + 37", 37.0, 0.02)
    hit = near(an, 37.0)
    if hit:
        checks += [exact("P + 37: delay not absolute", hit[0]["estimate"]["delay_absolute"], False),
                   exact("P + 37: modulus = period", hit[0]["estimate"]["delay_modulus_samples"], PER)]
    an, *_ = periodic_device(lambda s: P.echoes(s, [(PER, 0.02)]), warmup=2)
    checks += main_checks(an, "echo at exactly P", 0.0, 1.02) + none_of(an, "echo at exactly P", S.SECONDARY)
    an, *_ = periodic_device(lambda s: P.feedback_comb(s, 1000, 0.6), warmup=10)
    checks += [exact("long response: time aliasing suspected", an.trust["time_aliasing"]["suspected"], True),
               exact("long response: no arrival trusted", any(a["trust"]["trusted"] for a in an.arrivals), False)]
    return CaseBody({"period": PER, "fs": FS}, checks, {})


@sp("LAB-SP-023", "Delayed parallel-path leakage: wet path with 200 samples latency plus a dry leak at -40 dB arrives "
    "200 samples early: reported, matched to its declaration with zero misalignment; an absent declared path gets an "
    "upper bound; a misaligned leak (203) is matched with misalignment 3", "construction")
def sp_leakage() -> CaseBody:
    decl = [{"name": "dry leak", "relative_delay_samples": -200.0},
            {"name": "absent path", "relative_delay_samples": 300.0}]
    an, _ = direct(lambda s: P.delay(s, 200) + 0.01 * s, declared_paths=decl)
    checks = main_checks(an, "wet path", 200.0, 1.0) + arrival_checks(an, "dry leak", -200.0, 0.01)
    d = {x["name"]: x for x in an.declared_paths}
    checks += [exact("dry leak: declared path detected", d["dry leak"]["status"], "detected"),
               delay_check("dry leak: misalignment", d["dry leak"]["misalignment_samples"], 0.0),
               exact("dry leak: cause consistent with the declaration",
                     near(an, -200.0)[0]["physical_cause"]["status"], "consistent_with_declaration"),
               exact("dry leak: arrives before the main path (hypothesis)",
                     "faster parallel path" in near(an, -200.0)[0]["interpretation"]["hypotheses"][1], True),
               exact("absent path: not detected", d["absent path"]["status"], "not_detected"),
               exact("absent path: upper bound below -60 dB", d["absent path"]["upper_bound_db_re_main"] < -60.0, True)]
    an, _ = direct(lambda s: P.delay(s, 203) + 0.01 * s,
                   declared_paths=[{"name": "dry leak", "relative_delay_samples": -200.0, "tolerance_samples": 5.0}])
    checks += [exact("misaligned leak: detected", an.declared_paths[0]["status"], "detected"),
               delay_check("misaligned leak: misalignment", an.declared_paths[0]["misalignment_samples"], -3.0)]
    return CaseBody({"device": "wet path (latency 200) + dry leak", "fs": FS}, checks, {})


@sp("LAB-SP-024", "Physical cause only from independent evidence: an arrival is confirmed by a second measurement with "
    "the path removed; not confirmed when the main path also changed", "construction (two devices)")
def sp_cause() -> CaseBody:
    with_p, _ = direct(lambda s: P.echoes(s, [(120, 0.05)]))
    without, _ = direct(lambda s: s)
    other, _ = direct(lambda s: 0.5 * s)
    i = with_p.arrivals.index(near(with_p, 120.0)[0])
    c1 = S.compare_for_cause(with_p, without, i)
    c2 = S.compare_for_cause(with_p, other, i)
    checks = [exact("single measurement: cause not established", with_p.arrivals[i]["physical_cause"]["status"],
                    "not_established"),
              exact("with and without the path: confirmed", c1["status"], "confirmed_by_comparison"),
              exact("main path changed: not confirmed", c2["status"], "not_confirmed")]
    return CaseBody({"devices": "echo path on / off", "fs": FS}, checks, {}, measurements={"comparison": c1})


@sp("LAB-SP-025", "Raw measurement, model and residual are preserved: observed = model + residual exactly, the raw "
    "impulse response is kept unchanged, and the residual of an exact fixture is at rounding level",
    "construction")
def sp_preserved() -> CaseBody:
    an, est, ir = sweep(lambda s: P.echoes(s, [(37, 0.02)]))
    checks = [exact("raw reconstruction preserved", bool(np.array_equal(an.raw, ir.raw)), True),
              exact("observed is the validated reconstruction", bool(np.array_equal(an.observed, ir.validated)), True),
              check("observed - (model + residual)", "signal units",
                    float(np.max(np.abs(an.observed - (an.model + an.residual)))), None,
                    T("max", K("ir_abs"), "signal units", "model = observed - residual, exact to rounding.",
                      key="ir_abs"), "construction"),
              check("residual of the exact fixture", "re main", float(np.max(np.abs(an.residual[an.search]))), None,
                    T("max", K("ir_abs"), "signal units", "Rounding-level residual of an exactly modelled response.",
                      key="ir_abs"), "construction")]
    return CaseBody({"device": "y = x + 0.02 x[n-37]", "fs": FS}, checks, {})


# ============================================================================ negative fixtures

@sp("LAB-SP-N01", "Interference confined to masked bins (LAB-TF-N10 type): the raw reconstruction shows it, the "
    "validated analysis reports no arrival; it appears only as untrusted reconstruction artifacts (R13-2)",
    "construction (out-of-band tone burst)", kind="negative")
def spn_masked_interference() -> CaseBody:
    xs = _sweep(SWEEP_N, tail=0)
    y = np.concatenate([xs, np.zeros(SWEEP_PAD)])
    n = np.arange(y.size)
    burst = 1e-3 * np.sin(2 * math.pi * 20000.0 * n / FS) * np.exp(-0.5 * ((n - 3000) / 200.0) ** 2)
    est = transfer.estimate_aperiodic(xs, y + burst, FS)
    ir = impulse.deconvolve(est)
    an = S.analyse(ir, est)
    checks = [exact("no secondary arrival", len(an.detections()), 0, "arrivals"),
              exact("no arrival of any class", len(an.arrivals), 0, "arrivals"),
              exact("raw-only artifacts reported", len(an.reconstruction_artifacts) > 0, True),
              exact("artifacts untrusted", any(a["trust"]["trusted"] for a in an.reconstruction_artifacts), False)]
    return CaseBody({"interference": "20 kHz burst (outside the 100 Hz - 10 kHz sweep)", "fs": FS}, checks, {})


@sp("LAB-SP-N02", "Configuration 4.0.0 has no secondary-path settings: the analysis refuses (CONFIG_INVALID) instead "
    "of guessing", "configuration", kind="negative")
def spn_config() -> CaseBody:
    an_ir = impulse.direct_impulse(impulse_stimulus(L), impulse_stimulus(L), FS)

    def run() -> None:
        with config.use(config.load("4.0.0")):
            S.analyse(an_ir)
    return CaseBody({"configuration": "4.0.0"}, [expect_error("analysis under 4.0.0", run, errors.CONFIG_INVALID,
                                                              "configuration 4.0.0")], {})


@sp("LAB-SP-N03", "Invalid settings and arguments are rejected: false-alarm probability 0 and 0.7, component limit 0, "
    "deconvolution without its estimate, a mismatched estimate, a noise array for a deconvolution, a malformed "
    "declared path", "construction", kind="negative")
def spn_arguments() -> CaseBody:
    x = impulse_stimulus(L)
    ir = impulse.direct_impulse(x, x, FS)
    est = transfer.estimate_aperiodic(x, x, FS)
    dc = impulse.deconvolve(est)
    est_other = transfer.estimate_aperiodic(impulse_stimulus(L // 2), impulse_stimulus(L // 2), FS)
    checks = [expect_error("P_FA = 0", lambda: S.analyse(ir, false_alarm_probability=0.0), errors.BAD_THRESHOLD, "-"),
              expect_error("P_FA = 0.7", lambda: S.analyse(ir, false_alarm_probability=0.7), errors.BAD_THRESHOLD, "-"),
              expect_error("max_components = 0", lambda: S.analyse(ir, max_components=0), errors.BAD_THRESHOLD, "-"),
              expect_error("deconvolution without estimate", lambda: S.analyse(dc), errors.BAD_ARGUMENT, "-"),
              expect_error("mismatched estimate", lambda: S.analyse(dc, est_other), errors.BAD_ARGUMENT, "-"),
              expect_error("noise array for a deconvolution", lambda: S.analyse(dc, est, noise=np.zeros(L)),
                           errors.UNSUPPORTED_ARGUMENT, "-"),
              expect_error("declared path without delay", lambda: S.analyse(ir, declared_paths=[{"name": "x"}]),
                           errors.BAD_ARGUMENT, "-")]
    return CaseBody({}, checks, {})
