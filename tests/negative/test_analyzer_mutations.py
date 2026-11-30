"""Mutation tests: deliberately defective ANALYZERS must be caught by the
analytic reference cases (AGENTS.md rule 6: test the analyzers with known
defects). Each mutation reproduces a classic measurement bug; the named lab
case must stop passing. If a mutation survived, the reference suite would be
too weak to trust."""

from __future__ import annotations

import math

import numpy as np
import pytest

from dsp_lab.analysis import distortion, frequency, fundamental, latency, levels, spectrum, validation
from dsp_lab.runner import cases
from dsp_lab.runner.framework import REGISTRY, run_case


def _run(case_id: str) -> dict:
    spec = next(c for c in REGISTRY if c.case_id == case_id)
    return run_case(spec)


def _amplitude_spectrum_missing_one_sided_factor(x, fs, window_name="hann"):
    s = ORIG_AMP(x, fs, window_name)
    v = s.values.copy()
    v[1:] /= 2.0  # bug: forgot the factor 2 on interior bins
    return spectrum.Spectrum(s.kind, s.frequencies_hz, v, s.sample_rate, s.length, s.window, s.bin_width_hz,
                             s.coherent_gain, s.enbw_hz)


def _psd_without_doubling(x, fs, window_name="hann"):
    s = ORIG_PSD(x, fs, window_name)
    v = s.values.copy()
    v[1:-1] /= 2.0  # bug: two-sided density reported as one-sided
    return spectrum.Spectrum(s.kind, s.frequencies_hz, v, s.sample_rate, s.length, s.window, s.bin_width_hz,
                             s.coherent_gain, s.enbw_hz)


def _symmetric_hann(name, n):
    if name == "hann":  # bug: symmetric (N-1) Hann used for spectral analysis
        k = np.arange(n)
        return 0.5 - 0.5 * np.cos(2 * np.pi * k / (n - 1))
    return ORIG_WINDOW(name, n)


ORIG_AMP = spectrum.amplitude_spectrum
ORIG_PSD = spectrum.power_spectral_density
ORIG_WINDOW = spectrum.window
ORIG_EST = frequency.estimate_frequency
ORIG_LAT = latency.measure_latency
ORIG_FUND = fundamental.infer_fundamental
ORIG_BAND = spectrum.band_power
ORIG_DIST = distortion.measure_distortion


def _trust_dominant_peak(x, fs, **kw):
    peaks = fundamental.find_spectral_peaks(np.asarray(x, dtype=float), fs)
    return ORIG_FUND(x, fs, **{**kw, "f0_hint": peaks[0].frequency_hz})


def _never_order_limited(*a, **k):
    import dataclasses
    return dataclasses.replace(ORIG_DIST(*a, **k), thd_is_order_limited=False)


def _psd_odd_last_bin_not_doubled(x, fs, window_name="hann"):
    s = ORIG_PSD(x, fs, window_name)
    v = s.values.copy()
    if s.length % 2 == 1:
        v[-1] /= 2.0  # bug: odd-N last bin treated as a Nyquist bin
    return spectrum.Spectrum(s.kind, s.frequencies_hz, v, s.sample_rate, s.length, s.window, s.bin_width_hz,
                             s.coherent_gain, s.enbw_hz)


def _band_power_unclipped_endpoints(psd, f_lo, f_hi, edge=None):
    # bug: DC and Nyquist bins treated as full-width intervals (no clipping to [0, Fs/2])
    f, df = psd.frequencies_hz, psd.bin_width_hz
    overlap = np.clip(np.minimum(f + df / 2, f_hi) - np.maximum(f - df / 2, f_lo), 0.0, None)
    return float(np.sum(psd.values * overlap / df) * df)


def _estimate_never_invalid(*a, **k):
    out = ORIG_EST_VALIDITY(*a, **k)
    return {**out, "status": "exact" if out["status"] == "exact" else "estimate", "reasons": []}


ORIG_EST_VALIDITY = distortion._full_band_estimate_validity

MUTATIONS = [
    # (id, case that must catch it, list of (object, attribute, replacement))
    ("rms-as-mean-abs", "LAB-LVL-001",
     [(levels, "_rms_float64", lambda a: float(np.mean(np.abs(a))))]),
    ("peak-as-rms", "LAB-LVL-003",
     [(levels, "sample_peak", lambda x: levels.rms(x))]),
    ("amplitude-missing-factor-2", "LAB-FFT-005",
     [(spectrum, "amplitude_spectrum", _amplitude_spectrum_missing_one_sided_factor)]),
    ("psd-missing-one-sided-doubling", "LAB-FFT-006",
     [(spectrum, "power_spectral_density", _psd_without_doubling)]),
    ("psd-missing-doubling-breaks-thdn", "LAB-THD-004",
     [(distortion, "power_spectral_density", _psd_without_doubling)]),
    ("symmetric-hann", "LAB-FFT-004",
     [(spectrum, "window", _symmetric_hann)]),
    ("frequency-without-refinement", "LAB-FRQ-001",
     [(cases.frequency, "estimate_frequency", lambda x, fs, **kw: ORIG_EST(x, fs, **{**kw, "refine": False}))]),
    ("cents-sign-flip", "LAB-FRQ-N01",
     [(cases.ref, "cents", lambda f, r: -1200.0 * math.log2(f / r))]),
    ("thd-sum-of-amplitudes", "LAB-THD-001",
     [(distortion, "thd_from_amplitudes", lambda a: sum(a[1:]) / a[0])]),
    ("thdn-peak-denominator", "LAB-THD-001",
     [(distortion, "thdn_from_parts",
       lambda a, p: math.sqrt(math.fsum(v * v for v in a[1:]) / 2 + p) / a[0])]),
    ("latency-off-by-one", "LAB-LAT-002",
     [(cases.latency, "measure_latency",
       lambda *a, **k: _shift(ORIG_LAT(*a, **k), 1))]),
    ("fractional-sign-flip", "LAB-LAT-003",
     [(latency, "fractional_from_phase",
       lambda w, p, wt: float(np.sum(wt * w * p) / np.sum(wt * w * w)))]),
    ("no-finite-check-in-spectrum", "LAB-INT-N01",
     [(spectrum, "as_mono_float64", lambda x, **k: np.asarray(x, dtype=np.float64))]),
    ("policy-passes-bad-threshold", "LAB-INT-N05",
     [(cases, "evaluate", lambda m, e, t: ("PASS", None, "mutated"))]),
    ("capture-check-ignores-length", "LAB-INT-N04",
     [(validation, "check_capture", lambda *a, **k: None)]),
    # --- added for the M1 independent review ---
    ("fundamental-is-dominant-peak", "LAB-FRQ-006",
     [(fundamental, "infer_fundamental", _trust_dominant_peak)]),
    ("octave-ambiguity-ignored", "LAB-FRQ-N04",
     [(fundamental, "infer_fundamental", lambda x, fs, **kw: ORIG_FUND(x, fs, **{**kw, "ambiguity_margin": -1.0}))]),
    ("latency-pure-delay-check-disabled", "LAB-LAT-N03",
     [(latency, "measure_latency", lambda *a, **k: ORIG_LAT(*a, **{**k, "max_phase_residual_rad": 1e9}))]),
    ("latency-ambiguity-check-disabled", "LAB-LAT-N05",
     [(latency, "measure_latency", lambda *a, **k: ORIG_LAT(*a, **{**k, "max_secondary_ratio": 1.0}))]),
    # Since LAB-M1-012 the limits are read from the measurement configuration
    # through these accessors; a valid configuration cannot disable them
    # (tests/analytic/test_measurement_config.py), so the defect is injected
    # into the accessor itself.
    ("fit-conditioning-check-disabled", "LAB-FIT-N02",
     [(frequency, "cond_max", lambda: math.inf)]),
    ("fit-observation-check-disabled", "LAB-FIT-N01",
     [(frequency, "min_effective_obs_factor", lambda: 0.0)]),
    ("band-power-always-inclusive", "LAB-FFT-007",
     [(spectrum, "band_power", lambda p, lo, hi, edge="fractional": ORIG_BAND(p, lo, hi, edge="inclusive"))]),
    ("order-limit-not-flagged", "LAB-THD-007",
     [(distortion, "measure_distortion", _never_order_limited)]),
    # --- added for the M1 acceptance response ---
    ("psd-odd-n-last-bin-as-nyquist", "LAB-FFT-008",
     [(spectrum, "power_spectral_density", _psd_odd_last_bin_not_doubled)]),
    ("band-power-endpoints-unclipped", "LAB-FFT-008",
     [(spectrum, "band_power", _band_power_unclipped_endpoints)]),
    ("full-band-estimate-never-not-valid", "LAB-THD-008",
     [(distortion, "_full_band_estimate_validity", _estimate_never_invalid)]),
]


# Mutations that the analyzer's own validity checks now stop before the reference
# comparison is reached (still never PASS). Since LAB-M1-002, a sign-flipped
# fractional slope leaves a 0.128 rad phase residual, so the pure-delay check
# raises LATENCY_MODEL_INVALID and the case is ERROR.
EXPECTED_VERDICT = {"fractional-sign-flip": ("ERROR", "LATENCY_MODEL_INVALID")}


def _shift(res, d):
    import dataclasses
    return dataclasses.replace(res, latency_samples=res.latency_samples + d,
                               latency_seconds=(res.latency_samples + d) / res.sample_rate)


@pytest.mark.parametrize("name,case_id,patches", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_mutation_is_caught(monkeypatch, name, case_id, patches):
    baseline = _run(case_id)
    assert baseline["verdict"] == "PASS", f"{case_id} must pass unmutated"
    for obj, attr, repl in patches:
        assert hasattr(obj, attr), f"mutation target {obj.__name__}.{attr} missing"
        monkeypatch.setattr(obj, attr, repl)
    mutated = _run(case_id)
    if name in EXPECTED_VERDICT:
        verdict, code = EXPECTED_VERDICT[name]
        assert mutated["verdict"] == verdict and (mutated.get("error") or {}).get("code") == code, mutated.get("error")
        return
    # FAIL (not merely ERROR) proves the reference comparison itself caught the bug.
    assert mutated["verdict"] == "FAIL", (f"mutation {name}: {case_id} gave {mutated['verdict']} "
                                          f"{(mutated.get('error') or {}).get('message', '')}")
