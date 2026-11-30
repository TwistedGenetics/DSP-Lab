"""M2.1 mutation tests: deliberately defective transfer-function, group-delay,
impulse-response and linearity ANALYZERS must be caught by the named LAB-TF
cases (AGENTS.md rule 6). Each mutation reproduces a classic measurement bug.
The case must pass unmutated; mutated, it must stop passing with at least one
FAILed reference comparison (it may additionally be ERROR when the mutated
analyzer stops producing evidence). A surviving mutation would mean the
reference suite is too weak."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import impulse, linearity, transfer
from dsp_lab.runner import cases  # noqa: F401  (registers the lab cases)
from dsp_lab.runner.framework import REGISTRY, run_case


def _run(case_id: str) -> dict:
    spec = next(c for c in REGISTRY if c.case_id == case_id)
    return run_case(spec)


ORIG = {name: getattr(transfer, name) for name in (
    "_excitation", "unwrap_segments", "_response_null", "group_delay_phase_difference", "tail_diagnostic",
    "check_rates", "estimate_cross_spectral", "next_pow2", "estimate_aperiodic")}
ORIG_DIRECT = impulse.direct_impulse
ORIG_DECONV = impulse.deconvolve
ORIG_ASSESS = linearity.assess
ORIG_GD = transfer.TransferEstimate.group_delay


def _no_excitation_mask(X, thr_db):
    exc_db, _ = ORIG["_excitation"](X, thr_db)
    return exc_db, np.abs(X) > 0.0             # bug: divide wherever X != 0, however weak


def _unwrap_across_gaps(H, valid, max_step=np.pi / 2):
    out = np.full(H.size, np.nan)
    idx = np.nonzero(valid)[0]                 # bug: valid bins concatenated, gaps and steps ignored
    if idx.size:
        out[idx] = np.unwrap(np.angle(H[idx]))
        return out, [(int(idx[0]), int(idx[-1]) + 1)]
    return out, []


def _no_step_split(H, valid, max_step=np.pi / 2):
    return ORIG["unwrap_segments"](H, valid, max_step=10.0)   # bug: unresolved steps connected


def _no_null_mask(H, reasons, null_db):
    return None                                # bug: phase reported at response nulls


def _gd_sign_flipped(H, valid, n_fft, max_step=np.pi / 2):
    return -ORIG["group_delay_phase_difference"](H, valid, n_fft, max_step)


def _gd_seconds_are_samples(self, method=None):
    g = ORIG_GD(self, method)
    return transfer.GroupDelay(g.method, g.samples, g.samples, g.sample_rate)   # bug: no division by Fs


def _ir_aligned_to_peak(x, y, fs, **kw):
    ir = ORIG_DIRECT(x, y, fs, **kw)           # bug: IR shifted so that its peak is at t = 0 (latency lost)
    k = int(np.argmax(np.abs(ir.raw)))
    raw = ir.raw[k:]
    diag = dict(ir.diagnostics, peak_time_samples=0, peak_time_s=0.0)
    return dataclasses.replace(ir, raw=raw, raw_t0_index=0, causal=raw.copy(), acausal=np.zeros(0), diagnostics=diag)


def _time_origin_zero(x, y, fs, **kw):
    ir = ORIG_DIRECT(x, y, fs, **kw)           # bug: time zero taken at capture index 0, not at the stimulus
    return dataclasses.replace(ir, raw_t0_index=0, causal=ir.raw.copy(), acausal=np.zeros(0),
                               diagnostics=dict(ir.diagnostics,
                                                peak_time_samples=int(np.argmax(np.abs(ir.raw)))))


def _never_truncated(y, settings, noise, *a):
    d = ORIG["tail_diagnostic"](y, settings, noise, *a)
    return dict(d, truncated=False)            # bug: truncation check disabled


def _rates_ignored(fs, capture_fs):
    return float(fs)                           # bug: declared capture rate ignored


def _h1_h2_swapped(*a, **k):
    e = ORIG["estimate_cross_spectral"](*a, **k)
    return dataclasses.replace(e, H=e.H_alternative, H_alternative=e.H)


def _no_padding(n):
    # bug: N < len(x) + len(y). Revision 2 requests next_pow2(max(len x + len y, 4 max(len x, len y)))
    # (LAB-M2-001), so the mutation divides by 8 (it divided by 2 under revision 1) to still drop below len x + len y.
    return max(1, n // 8)


def _regularisation_bias_hidden(est, **kw):
    ir = ORIG_DECONV(est, **kw)
    return dataclasses.replace(ir, diagnostics=dict(ir.diagnostics, regularization_bias_max_valid=0.0))


def _level_test_ignored(**kw):
    kw.pop("level_pair", None)
    kw.pop("sweep_ir", None)
    a = ORIG_ASSESS(**kw)
    if a.classification == linearity.NOT_EVALUATED:  # bug: missing level evidence treated as linear
        return linearity.LinearityAssessment(linearity.LTI_CONSISTENT, linearity.STATEMENTS[linearity.LTI_CONSISTENT],
                                             a.tests, a.settings)
    return a


def _repeat_test_ignored(**kw):
    kw.pop("repeat_pair", None)
    a = ORIG_ASSESS(**kw)
    if a.classification == linearity.NOT_EVALUATED:  # bug: missing repeat evidence treated as time-invariant
        return linearity.LinearityAssessment(linearity.LTI_CONSISTENT, linearity.STATEMENTS[linearity.LTI_CONSISTENT],
                                             a.tests, a.settings)
    return a


def _coherence_as_linearity(**kw):
    # bug: "high coherence / clean data -> linear": the classifier always claims LTI
    return linearity.LinearityAssessment(linearity.LTI_CONSISTENT, linearity.STATEMENTS[linearity.LTI_CONSISTENT], {}, {})


MUTATIONS = [
    ("excitation mask disabled (division through weakly excited bins)", "LAB-TF-019",
     [(transfer, "_excitation", _no_excitation_mask)]),
    ("excitation mask disabled: gap band interpolated", "LAB-TF-021", [(transfer, "_excitation", _no_excitation_mask)]),
    ("phase unwrapped across invalid bins (nulls)", "LAB-TF-018", [(transfer, "unwrap_segments", _unwrap_across_gaps)]),
    ("unresolved phase step connected at a unit-circle zero", "LAB-TF-011",
     [(transfer, "unwrap_segments", _no_step_split)]),
    ("response-null mask disabled", "LAB-TF-018", [(transfer, "_response_null", _no_null_mask)]),
    ("response-null mask disabled: DC zero of a high-pass", "LAB-TF-007", [(transfer, "_response_null", _no_null_mask)]),
    ("group delay sign flipped", "LAB-TF-004", [(transfer, "group_delay_phase_difference", _gd_sign_flipped)]),
    ("group delay sign flipped: dispersive all-pass", "LAB-TF-008",
     [(transfer, "group_delay_phase_difference", _gd_sign_flipped)]),
    ("group delay seconds reported in samples", "LAB-TF-004",
     [(transfer.TransferEstimate, "group_delay", _gd_seconds_are_samples)]),
    ("IR re-aligned to its peak (latency discarded)", "LAB-TF-004", [(impulse, "direct_impulse", _ir_aligned_to_peak)]),
    ("IR time origin at capture start instead of the stimulus", "LAB-TF-004",
     [(impulse, "direct_impulse", _time_origin_zero)]),
    ("truncation check disabled", "LAB-TF-022", [(transfer, "tail_diagnostic", _never_truncated)]),
    ("declared capture sample rate ignored", "LAB-TF-023", [(transfer, "check_rates", _rates_ignored)]),
    ("H1 and H2 swapped (noise assumptions reversed)", "LAB-TF-020",
     [(transfer, "estimate_cross_spectral", _h1_h2_swapped)]),
    ("regularisation bias not reported", "LAB-TF-019", [(impulse, "deconvolve", _regularisation_bias_hidden)]),
    ("level test ignored (nonlinear device called LTI)", "LAB-TF-024", [(linearity, "assess", _level_test_ignored)]),
    ("repeat test ignored (time-varying device called LTI)", "LAB-TF-025",
     [(linearity, "assess", _repeat_test_ignored)]),
    ("coherence or clean data taken as proof of linearity", "LAB-TF-024",
     [(linearity, "assess", _coherence_as_linearity)]),
    ("coherence or clean data taken as proof of time invariance", "LAB-TF-025",
     [(linearity, "assess", _coherence_as_linearity)]),
]

# Mutations that make the measurement impossible rather than wrong: ERROR with this code.
EXPECTED_ERROR = {
    "no zero padding (N < len(x) + len(y))": "BAD_ARGUMENT",
}


@pytest.mark.parametrize("name,case_id,patches", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_transfer_mutation_is_caught(monkeypatch, name, case_id, patches):
    baseline = _run(case_id)
    assert baseline["verdict"] == "PASS", f"{case_id} must pass unmutated"
    for obj, attr, repl in patches:
        assert hasattr(obj, attr), f"mutation target {attr} missing"
        monkeypatch.setattr(obj, attr, repl)
    mutated = _run(case_id)
    # Caught = the case no longer passes AND a reference comparison FAILed. A case may in addition
    # be ERROR when the mutated analyzer also stops producing evidence (missing data is never a pass).
    failed = [c["metric"] for c in mutated["checks"] if c["verdict"] == "FAIL"]
    assert mutated["verdict"] in ("FAIL", "ERROR") and failed, (
        f"mutation {name}: {case_id} gave {mutated['verdict']} {(mutated.get('error') or {}).get('message', '')}")


def test_missing_zero_padding_is_an_error_not_a_silent_wrap(monkeypatch):
    monkeypatch.setattr(transfer, "next_pow2", _no_padding)
    mutated = _run("LAB-TF-004")
    assert mutated["verdict"] == "ERROR" and mutated["error"]["code"] == EXPECTED_ERROR[
        "no zero padding (N < len(x) + len(y))"]


@pytest.mark.parametrize("setting,value,case_id", [
    ("measurement_validity.transfer.max_period_deviation_db", 1000.0, "LAB-TF-023"),   # clock drift accepted
    ("measurement_validity.transfer.max_period_deviation_db", 1000.0, "LAB-TF-022"),   # unsettled response accepted
    ("measurement_validity.transfer.min_coherence", 0.0, "LAB-TF-020"),                # noisy bins never masked
    ("measurement_validity.transfer.excitation_threshold_db", -1000.0, "LAB-TF-021"),  # gap bins divided
    ("measurement_validity.transfer.excitation_threshold_db", -1000.0, "LAB-TF-019"),  # out-of-band bins divided
    ("measurement_validity.transfer.max_acausal_energy_ratio", 1.0, "LAB-TF-024"),     # harmonic IRs ignored
])
def test_disabled_validity_threshold_is_caught(setting, value, case_id):
    """A validity check switched off through the configuration (recorded as an
    UNVALIDATED override) must make the named case FAIL."""
    assert _run(case_id)["verdict"] == "PASS"
    with config.overridden({setting: value}, validate=False):
        mutated = _run(case_id)
    assert mutated["verdict"] == "FAIL", (setting, mutated["verdict"], (mutated.get("error") or {}).get("message"))
