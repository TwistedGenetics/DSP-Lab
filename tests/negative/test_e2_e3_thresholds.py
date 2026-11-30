"""Engineering decisions E2 and E3 (configuration 4.0.0, owner decision OWNER-023): the two new thresholds are
tested immediately below, at and above their values, on synthetic inputs and on real fixture data; disabling the
qualification must make the fixtures fail; an unqualified IR-ramp result never reaches the reported values; and
the absolute group-delay accuracy requirement does not loosen when the DFT grid gets finer."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import transfer
from dsp_lab.cli import main
from dsp_lab.io import write_wav_float32
from dsp_lab.reference import transfer as R
from dsp_lab.runner import cases  # noqa: F401  (registers every case)
from dsp_lab.runner.cases import TK
from dsp_lab.runner.cases_m2_1 import FS, multisine_period
from dsp_lab.runner.framework import REGISTRY, check, run_case
from dsp_lab.signals import processors as P

WRAP_KEY = "measurement_validity.transfer.max_ir_ramp_wrap_sensitivity_samples"
ACC_KEY = "gd_absolute_numerical_accuracy_samples"


def _run(case_id: str) -> dict:
    return run_case(next(c for c in REGISTRY if c.case_id == case_id))


def _below_at_above(v: float) -> tuple[float, float, float]:
    return float(np.nextafter(v, 0.0)), float(v), float(np.nextafter(v, math.inf))


# ------------------------------------------------------------------ E3: qualification limit

def test_configured_wrap_limit_is_1e_6_samples():
    assert config.active().validity("transfer", "max_ir_ramp_wrap_sensitivity_samples") == 1e-6


def test_wrap_limit_below_at_above_on_synthetic_values():
    lim = 1e-6
    below, at, above = _below_at_above(lim)
    raw = np.array([1.0, 2.0, 3.0, np.nan])
    sens = np.array([below, at, above, np.nan])
    q, vals = transfer.qualify_ir_ramp(raw, sens)          # limit from the active configuration (4.0.0)
    assert q["limit_samples"] == lim
    assert list(np.isfinite(vals)) == [True, True, False, False]       # below and at: qualified; above: not
    assert q["status"] == "partially_qualified" and (q["bins_qualified"], q["bins_unqualified"]) == (2, 1)
    assert "not an error bound" in q["statement"]


@pytest.fixture(scope="module")
def near_null_estimate():
    """LAB-TF-039's device: RBJ notch, Q 2, zero 0.001 bin from bin 85 of P = 4096."""
    b, a = R.rbj_biquad("notch", 85.001 * FS / 4096, FS, 2.0)
    xp = multisine_period(4096)[2]
    return transfer.estimate_periodic(xp, P.iir_filter(b, a, np.tile(xp, 6)), FS, warmup_periods=2)


def test_wrap_limit_below_at_above_on_measured_data(near_null_estimate):
    """Set the configured limit to the measured wrap bound w of the near-null bin 85: at w the bin is qualified,
    one ulp below w it is not, one ulp above it is."""
    g = near_null_estimate.group_delay("ir-ramp")
    k = 85
    w = float(g.wrap_bound_samples[k])
    assert w > 1e-6                                     # unqualified at the configured limit
    below, at, above = _below_at_above(w)
    states = []
    for lim in (below, at, above):
        with config.overridden({WRAP_KEY: lim}):
            gl = near_null_estimate.group_delay("ir-ramp")
        states.append(bool(np.isfinite(gl.samples[k])))
        assert np.array_equal(gl.raw_samples, g.raw_samples, equal_nan=True)     # raw values never change
    assert states == [False, True, True]


def test_zero_limit_qualifies_only_exactly_insensitive_bins_and_negative_limit_is_an_error():
    raw = np.array([1.0, 1.0])
    q, vals = transfer.qualify_ir_ramp(raw, np.array([0.0, 1e-300]), limit=0.0)
    assert list(np.isfinite(vals)) == [True, False]
    with pytest.raises(Exception) as exc:
        transfer.qualify_ir_ramp(raw, np.array([0.0, 0.0]), limit=-1e-6)
    assert "BAD_THRESHOLD" in str(exc.value)


def _all_qualified(raw, sens, limit=None):
    ev = np.isfinite(raw)
    return ({"status": "qualified", "limit_samples": 1e300, "bins_evaluated": int(ev.sum()),
             "bins_qualified": int(ev.sum()), "bins_unqualified": 0, "statement": "mutated"}, raw.copy())


@pytest.mark.parametrize("case_id", ["LAB-TF-031", "LAB-TF-033", "LAB-TF-037", "LAB-TF-038", "LAB-TF-039",
                                     "LAB-TF-028", "LAB-TF-032"])
def test_disabled_qualification_is_caught(monkeypatch, case_id):
    """Mutation: every IR-ramp value presented as qualified (eec62d4 / 6f4ccf3 behaviour). The fixtures that
    contain unreliable IR-ramp results must then fail."""
    assert _run(case_id)["verdict"] == "PASS"
    monkeypatch.setattr(transfer, "qualify_ir_ramp", _all_qualified)
    assert _run(case_id)["verdict"] in ("FAIL", "ERROR")


@pytest.mark.parametrize("case_id", ["LAB-TF-037", "LAB-TF-039"])
def test_relaxed_wrap_limit_is_caught(case_id):
    """Switching the qualification off through the configuration (an UNVALIDATED override) is caught too."""
    with config.overridden({WRAP_KEY: 1e300}, validate=False):
        assert _run(case_id)["verdict"] == "FAIL"


def test_unqualified_ir_ramp_never_reaches_the_reported_values_in_the_cli(tmp_path):
    """A long-decay all-pass measured periodically with the IR ramp: the report says unqualified, the reported
    group-delay arrays carry no value, the raw values and the sensitivity are kept, and a note explains it."""
    r, th = 0.999, 2.0 * math.pi * 3000.0 / FS
    a = np.array([1.0, -2.0 * r * math.cos(th), r * r])
    xp = multisine_period(2048)[2]
    x = np.tile(xp, 24)
    y = P.iir_filter(a[::-1].copy(), a, x)[-4 * 2048:]       # steady state: the last four periods
    x = x[-4 * 2048:]
    write_wav_float32(tmp_path / "s.wav", x, FS)
    write_wav_float32(tmp_path / "c.wav", y, FS)
    js = tmp_path / "r.json"
    assert main(["transfer", str(tmp_path / "s.wav"), str(tmp_path / "c.wav"), "--mode", "periodic", "--period",
                 "2048", "--group-delay-method", "ir-ramp", "--json", str(js), "--out-dir", str(tmp_path)]) == 0
    rec = json.loads(js.read_text(encoding="utf-8"))["results"][0]
    ms = {m["metric"]: m["value"] for m in rec["metrics"]}
    assert ms["group_delay_method"] == "ir-ramp" and ms["group_delay_qualification"] == "unqualified"
    arts = {x["name"]: x for x in rec["measurements"]["artifacts"]}
    reported = np.load(tmp_path / arts["group_delay_samples"]["file"])
    raw = np.load(tmp_path / arts["group_delay_ir_ramp_raw_samples"]["file"])
    sens = np.load(tmp_path / arts["ir_ramp_wrap_sensitivity_samples"]["file"])
    assert not np.any(np.isfinite(reported)) and np.any(np.isfinite(raw)) and np.nanmax(sens) > 1e-6
    assert any("unqualified" in n and "not an error bound" in n for n in rec["notes"])


# ------------------------------------------------------------------ E2: absolute numerical accuracy requirement

def test_configured_accuracy_requirement_is_1e_6_samples():
    assert config.active().analyzer_tolerance(ACC_KEY) == 1e-6


def test_accuracy_requirement_below_at_above():
    b = config.active().analyzer_tolerance(ACC_KEY)
    verdicts = [check("absolute group delay", "samples", m, None, TK("max", ACC_KEY, "samples", "E2"),
                      "test").evaluate().verdict for m in _below_at_above(b)]
    assert verdicts == ["PASS", "PASS", "FAIL"]


def test_accuracy_requirement_below_at_above_on_measured_data():
    """LAB-TF-026's largest absolute-delay error e: with the requirement set to e the case passes, one ulp below
    e it fails, one ulp above it passes."""
    rep = _run("LAB-TF-026")
    errs = [c["measured"]["value"] for c in rep["checks"]
            if (c["tolerance"].get("config_key") or "").endswith(ACC_KEY)]
    assert errs, "LAB-TF-026 must use the absolute accuracy requirement"
    e = max(errs)
    assert 0.0 < e < 1e-6
    out = []
    for v in _below_at_above(e):
        with config.overridden({f"analyzer_tolerances.values.{ACC_KEY}": v}):
            out.append(_run("LAB-TF-026")["verdict"])
    assert out == ["FAIL", "PASS", "PASS"]


def test_finer_grid_does_not_loosen_the_absolute_accuracy_requirement():
    """LAB-TF-027 evaluates the same delay on N = 2^16 and on the default N = 2^18. The derived implementation
    bound tf_phase_rad / dw would be 4x looser on the finer grid; the absolute-claim bound is the same."""
    rep = _run("LAB-TF-027")
    bounds = {c["metric"]: c["tolerance"]["value"] for c in rep["checks"]
              if (c["tolerance"].get("config_key") or "").endswith(ACC_KEY)}
    assert len(bounds) == 2 and set(bounds.values()) == {1e-6}


def test_wrap_sensitivity_never_exceeds_its_bound_and_noisy_captures_are_not_qualified():
    """s_k <= w_k on every bin (triangle inequality), and a periodic capture quantised to float32 (noise about
    -150 dB) is not qualified on any bin: its IR-ramp values miss the 1e-6-sample claim by up to ~1e-4."""
    b, a = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
    xp = multisine_period(4096)[2]
    q = (lambda v: v.astype(np.float32).astype(np.float64))
    est = transfer.estimate_periodic(q(xp), q(P.iir_filter(b, a, np.tile(q(xp), 5))), FS)
    g = est.group_delay("ir-ramp")
    ok = np.isfinite(g.wrap_sensitivity_samples)
    assert np.all(g.wrap_sensitivity_samples[ok] <= g.wrap_bound_samples[ok] * (1.0 + 1e-12))
    assert g.qualification["status"] == "unqualified" and not np.any(np.isfinite(g.samples))
    tau = R.rational_group_delay(b, a, est.omega)
    assert np.nanmax(np.abs(g.raw_samples - tau)) > 1e-6          # the rejected values were indeed unreliable
