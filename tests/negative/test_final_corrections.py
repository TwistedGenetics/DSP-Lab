"""M2.1 acceptance review (2026-12-01): regression and mutation tests for LAB-M2-011 (phase-difference
boundary), LAB-M2-012 (zero-mean periodic stationarity), LAB-M2-013 (absent impulse-response peaks, M2.1 part)
and LAB-M2-014 (zero-valued arguments). Every test here fails against 420ac01."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import impulse, transfer
from dsp_lab.cli import main
from dsp_lab.io import write_wav_float32
from dsp_lab.runner import cases  # noqa: F401  (registers every case)
from dsp_lab.runner import transfer_cmd
from dsp_lab.runner.cases_m2_1 import FS, multisine_period
from dsp_lab.runner.framework import REGISTRY, run_case
from dsp_lab.signals import processors as P

STEP_KEY = "measurement_validity.transfer.max_phase_step_rad"


def _run(case_id: str) -> dict:
    return run_case(next(c for c in REGISTRY if c.case_id == case_id))


def _delay_spectrum(n: int, d: float) -> np.ndarray:
    k = np.arange(n // 2 + 1, dtype=np.float64)
    return np.exp(-2j * math.pi * k * d / n)


# ------------------------------------------------------------------ LAB-M2-011

def _old_two_bin_angle(H, valid, n_fft, max_step=math.pi / 2):          # revisions 1-3
    tau = np.full(H.size, np.nan)
    v = np.asarray(valid, dtype=bool)
    with np.errstate(invalid="ignore"):
        res = np.abs(np.nan_to_num(transfer.phase_steps(H), nan=np.inf)) <= max_step
    inner = v[1:-1] & v[:-2] & v[2:] & res[:-1] & res[1:]
    k = np.nonzero(inner)[0] + 1
    tau[k] = -np.angle(H[k + 1] * np.conj(H[k - 1])) / (2.0 * (2.0 * math.pi / n_fft))
    return tau


def test_review_counterexample_reproduced_and_corrected():
    n, d = 4096, 1536
    H = _delay_spectrum(n, d)
    valid = np.ones(H.size, dtype=bool)
    old = _old_two_bin_angle(H, valid, n, 2.4)
    new = transfer.group_delay_phase_difference(H, valid, n, 2.4)
    assert np.nanmax(np.abs(old + 512.0)) < 1e-6          # the review's -512
    assert np.nanmax(np.abs(new - 1536.0)) < 1e-6
    assert np.count_nonzero(np.isfinite(new)) == np.count_nonzero(np.isfinite(old))


@pytest.mark.parametrize("d", [1023, 1024, -1023, -1024])
def test_quarter_period_delays_never_change_sign(d):
    """Inside N/4 every interior bin is reported; exactly at N/4 rounding decides acceptance per bin (LIM-64),
    but no accepted value may be wrong or of the opposite sign (420ac01: both signs at D = +-1024)."""
    n = 4096
    tau = transfer.group_delay_phase_difference(_delay_spectrum(n, d), np.ones(n // 2 + 1, bool), n)
    v = tau[np.isfinite(tau)]
    if abs(d) < n // 4:
        assert v.size == n // 2 - 1
    assert np.all(np.abs(v - d) < 1e-6)


@pytest.mark.parametrize("ms", [0.5, math.pi / 2, 2.0, 2.4, 3.0])
def test_values_immediately_around_a_configured_step_boundary(ms):
    """For a pure delay the step is 2 pi D / N, so the boundary is D* = ms N / (2 pi): the integer delays just
    inside are accepted with the right value, those just outside are rejected on every bin."""
    n = 4096
    r = ms * n / (2.0 * math.pi)
    valid = np.ones(n // 2 + 1, bool)
    d_in = math.ceil(r) - 1                     # strictly inside (r itself is 1024 exactly at pi/2: rounding-bound)
    for d in (d_in, -d_in):
        t = transfer.group_delay_phase_difference(_delay_spectrum(n, d), valid, n, ms)
        assert np.count_nonzero(np.isfinite(t)) > 0 and np.nanmax(np.abs(t - d)) < 1e-6
    for d in (math.floor(r) + 1, -(math.floor(r) + 1)):
        if abs(d) < n / 2:
            t = transfer.group_delay_phase_difference(_delay_spectrum(n, d), valid, n, ms)
            assert np.count_nonzero(np.isfinite(t)) == 0


def test_step_setting_outside_zero_to_pi_is_rejected():
    xp = multisine_period(1024)[2]
    for bad in (math.pi, 4.0):
        with config.overridden({STEP_KEY: bad}, validate=False):
            with pytest.raises(Exception) as exc:
                transfer.estimate_periodic(xp, np.tile(xp, 3), FS)
        assert "BAD_THRESHOLD" in str(exc.value) or getattr(exc.value, "code", "") == "BAD_THRESHOLD"


def test_ambiguity_metadata_follows_the_configured_step():
    xp = multisine_period(4096)[2]
    for ms in (math.pi / 2, 2.4, 0.5):
        with config.overridden({STEP_KEY: ms}):
            g = transfer.estimate_periodic(xp, np.tile(xp, 3), FS).group_delay("phase-difference")
        r = ms * 4096 / (2.0 * math.pi)
        assert g.representative_range_samples == pytest.approx((-r, r))
        assert g.ambiguity["max_phase_step_rad"] == ms


def test_phase_difference_matches_the_unwrapped_phase_exactly():
    """The estimator now differentiates exactly the phase that unwrap_segments reports."""
    xp = multisine_period(4096)[2]
    est = transfer.estimate_periodic(xp, P.delay(np.tile(xp, 3), 300), FS)
    unw, _ = est.phase_unwrapped_rad()
    tau = est.group_delay("phase-difference").samples
    k = np.nonzero(np.isfinite(tau))[0]
    dw = 2.0 * math.pi / est.n_fft
    ref = -(unw[k + 1] - unw[k - 1]) / (2.0 * dw)
    assert np.max(np.abs(tau[k] - ref)) < 1e-9


def test_old_estimator_is_caught_by_the_boundary_fixture(monkeypatch):
    assert _run("LAB-TF-040")["verdict"] == "PASS"
    monkeypatch.setattr(transfer, "group_delay_phase_difference", _old_two_bin_angle)
    assert _run("LAB-TF-040")["verdict"] == "FAIL"


# ------------------------------------------------------------------ LAB-M2-012

def test_opposing_periods_are_non_stationary_not_minus_infinity():
    per = 2048
    xp = multisine_period(per)[2]
    y = np.tile(xp, 5) * np.repeat([1.0, -1.0, 1.0, -1.0, 1.0], per)
    with pytest.raises(Exception) as exc:
        transfer.estimate_periodic(xp, y, FS)
    assert getattr(exc.value, "code", "") == "NON_STATIONARY"       # 420ac01: INSUFFICIENT_EXCITATION after -inf


def test_old_global_rule_is_caught_by_the_zero_mean_fixture(monkeypatch):
    """Mutation: the zero-mean global check is swallowed (as when 420ac01 computed -inf dB and passed it).
    LAB-TF-N11 must fail."""
    assert _run("LAB-TF-N11")["verdict"] == "PASS"
    real = transfer.estimate_periodic

    def mutated(*a, **k):
        try:
            return real(*a, **k)
        except Exception as exc:
            if getattr(exc, "code", "") == "NON_STATIONARY" and "cancel" in str(exc):
                k = dict(k, strict=False, min_valid_bins=0)
                return real(*a, **k)
            raise
    monkeypatch.setattr(transfer, "estimate_periodic", mutated)
    assert _run("LAB-TF-N11")["verdict"] in ("FAIL", "ERROR")


# ------------------------------------------------------------------ LAB-M2-013

def test_all_zero_response_has_no_peak_and_measured_zero_time_peak_is_kept():
    pk = impulse._peak(np.zeros(32), FS)
    assert pk["peak_present"] is False and pk["peak_time_samples"] is None and pk["peak_value"] is None
    v = np.zeros(32)
    v[0] = -0.25
    pk = impulse._peak(v, FS)
    assert pk["peak_present"] is True and pk["peak_time_samples"] == 0 and pk["peak_value"] == -0.25


def test_argmax_peak_is_caught_by_the_absent_peak_fixture(monkeypatch):
    assert _run("LAB-TF-N12")["verdict"] == "PASS"

    def argmax_peak(causal, fs):                # 420ac01 behaviour
        i = int(np.argmax(np.abs(causal)))
        return {"peak_present": True, "peak_time_samples": i, "peak_time_s": i / fs, "peak_value": float(causal[i])}
    monkeypatch.setattr(impulse, "_peak", argmax_peak)
    assert _run("LAB-TF-N12")["verdict"] == "FAIL"


def test_cli_reports_an_absent_peak_for_a_silent_capture(tmp_path):
    x = np.zeros(4096)
    x[0] = 1.0
    write_wav_float32(tmp_path / "s.wav", x, FS)
    write_wav_float32(tmp_path / "c.wav", np.zeros(4096), FS)
    js = tmp_path / "r.json"
    assert main(["transfer", str(tmp_path / "s.wav"), str(tmp_path / "c.wav"), "--mode", "impulse",
                 "--json", str(js)]) == 0
    rec = json.loads(js.read_text(encoding="utf-8"))["results"][0]
    ms = {m["metric"]: m for m in rec["metrics"]}
    assert ms["ir_peak_present"]["value"] is False
    assert ms["ir_peak_time_samples"]["value"] is None and ms["ir_peak_time_samples"]["value_status"] == "unavailable"
    assert any("peak absent" in n for n in rec["notes"])


# ------------------------------------------------------------------ LAB-M2-014

def test_is_supplied_distinguishes_zero_from_absent_and_flag_off():
    f = transfer_cmd.is_supplied
    assert [f(None), f(False), f(0), f(0.0), f(True), f(""), f([])] == [False, False, True, True, True, True, True]
    assert (0 in (None, False)) is True            # why a membership test cannot be used


def _files(tmp_path: Path) -> dict[str, str]:
    xi = np.zeros(8192)
    xi[0] = 1.0
    xp = multisine_period(2048)[2]
    xn = 0.25 * np.random.default_rng(2).standard_normal(1 << 15)
    out = {}
    for name, sig in (("si", xi), ("ci", P.delay(xi, 5)), ("sp", np.tile(xp, 4)), ("cp", np.tile(xp, 4)),
                      ("sn", xn), ("cn", xn)):
        write_wav_float32(tmp_path / f"{name}.wav", sig, FS)
        out[name] = str(tmp_path / f"{name}.wav")
    return out


@pytest.mark.parametrize("args,code,flag", [
    (["si", "ci", "--mode", "impulse", "--beta", "0"], "UNSUPPORTED_ARGUMENT", "--beta"),
    (["sn", "cn", "--mode", "cross-spectral", "--beta", "0"], "UNSUPPORTED_ARGUMENT", "--beta"),
    (["si", "ci", "--period", "0"], "UNSUPPORTED_ARGUMENT", "--period"),
    (["si", "ci", "--mode", "impulse", "--period", "0"], "UNSUPPORTED_ARGUMENT", "--period"),
    (["sn", "cn", "--mode", "cross-spectral", "--period", "0"], "UNSUPPORTED_ARGUMENT", "--period"),
    (["sp", "cp", "--mode", "periodic", "--period", "0"], "BAD_ARGUMENT", "--period 0"),
    (["sp", "cp", "--mode", "periodic", "--period", "1"], "BAD_ARGUMENT", "--period 1"),
    (["sp", "cp", "--mode", "periodic", "--period", "-2048"], "BAD_ARGUMENT", "--period -2048"),
])
def test_zero_valued_arguments_are_not_ignored(tmp_path, args, code, flag):
    f = _files(tmp_path)
    js = tmp_path / "r.json"
    rc = main(["transfer", *[f.get(a, a) for a in args], "--json", str(js)])
    rec = json.loads(js.read_text(encoding="utf-8"))["results"][0]
    assert rc == 2 and rec["error"]["code"] == code and flag in rec["error"]["message"]   # 420ac01: exit 0


def test_zero_beta_is_supplied_and_applied_where_supported(tmp_path):
    f = _files(tmp_path)
    js = tmp_path / "r.json"
    assert main(["transfer", f["si"], f["ci"], "--beta", "0", "--json", str(js)]) == 0
    st = json.loads(js.read_text(encoding="utf-8"))["results"][0]["measurements"]["settings"]
    assert st["supplied"]["beta"] == 0.0 and st["applied"]["beta"] == 0.0


def test_membership_test_mutation_is_caught(tmp_path, monkeypatch):
    monkeypatch.setattr(transfer_cmd, "is_supplied", lambda v: v not in (None, False))
    f = _files(tmp_path)
    js = tmp_path / "r.json"
    rc = main(["transfer", f["si"], f["ci"], "--mode", "impulse", "--beta", "0", "--json", str(js)])
    assert rc == 0      # the mutation silently ignores --beta 0 again: the parametrised test above would fail
