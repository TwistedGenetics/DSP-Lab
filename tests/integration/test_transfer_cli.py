"""`dsp-lab transfer`: end-to-end from WAV files to a schema-valid report with
hashed array artifacts (M2.1)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from dsp_lab.cli import main
from dsp_lab.io import write_wav_float32
from dsp_lab.reference import transfer as R
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

FS = 48000.0
B, A = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)


def _wav(path: Path, x: np.ndarray, fs: float = FS) -> str:
    write_wav_float32(path, x, fs)
    return str(path)


def _sweep() -> np.ndarray:
    return np.concatenate([gen.faded_exponential_sweep(FS, 1 << 15, 50.0, 20000.0, 0.5, 1024), np.zeros(1 << 13)])


def _report(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_aperiodic_sweep_report_artifacts_and_accuracy(tmp_path, schema_validator):
    x = _sweep()
    xs = _wav(tmp_path / "stim.wav", x)
    ys = _wav(tmp_path / "cap.wav", P.iir_filter(B, A, x.astype(np.float32).astype(np.float64)))
    out = tmp_path / "out"
    assert main(["transfer", xs, ys, "--out-dir", str(out)]) == 0
    rep = _report(out / "transfer.json")
    assert not list(schema_validator.iter_errors(rep))
    rec = rep["results"][0]
    assert rec["test_id"] == "MEAS-TF" and rec["verdict"] == "NOT_EVALUATED"
    assert rec["measurements"]["applicability"]["classification"] == "not_evaluated"
    arts = {a["name"]: a for a in rec["measurements"]["artifacts"]}
    for name in ("H", "reasons", "magnitude_db", "phase_unwrapped_rad", "group_delay_seconds", "ir_raw", "ir_causal"):
        f = out / arts[name]["file"]
        assert hashlib.sha256(f.read_bytes()).hexdigest() == arts[name]["sha256"]
    H = np.load(out / arts["H"]["file"])
    f_hz = np.load(out / arts["frequencies_hz"]["file"])
    ok = np.isfinite(H) & (f_hz > 100) & (f_hz < 15000)
    Href = R.rational_response(B, A, 2 * np.pi * f_hz / FS)
    # float32 WAV quantisation of stimulus and capture limits the agreement to ~1e-7 relative
    assert np.max(np.abs(H[ok] - Href[ok]) / np.abs(Href[ok])) < 1e-5
    assert any("M2.1" in line for line in rep["limitations"])
    assert rep["measurement_config"]["version"] == "4.0.0"   # default since engineering decisions E2/E3 (OWNER-023)


def test_repeat_and_level_evidence_classify_an_lti_device(tmp_path):
    x = _sweep()
    xs = _wav(tmp_path / "stim.wav", x)
    xq = x.astype(np.float32).astype(np.float64)
    y = P.iir_filter(B, A, xq)
    # Independent captures through a modelled measurement chain: every capture (primary, repeat, level) carries its
    # own converter noise (RMS 1e-7, -140 dBFS). A bit-identical copy of the capture is an unverified repeat
    # (LAB-M2-005; OWNER-022 / D8 forbids adding noise only to separate renders), so this models physical captures.
    rng = np.random.default_rng(7)
    ys = _wav(tmp_path / "cap.wav", y + 1e-7 * rng.standard_normal(y.size))
    rs = _wav(tmp_path / "rep.wav", y + 1e-7 * rng.standard_normal(y.size))
    lx = _wav(tmp_path / "stim_low.wav", 0.25 * xq)
    yl = P.iir_filter(B, A, (0.25 * xq).astype(np.float32).astype(np.float64))
    ly = _wav(tmp_path / "cap_low.wav", yl + 1e-7 * rng.standard_normal(yl.size))
    js = tmp_path / "r.json"
    assert main(["transfer", xs, ys, "--repeat", rs, "--level-stimulus", lx, "--level-capture", ly,
                 "--json", str(js)]) == 0
    assert _report(js)["results"][0]["measurements"]["applicability"]["classification"] == "lti_consistent"


def test_nonlinear_device_is_labelled_level_dependent(tmp_path):
    x = _sweep()
    xq = x.astype(np.float32).astype(np.float64)
    xs = _wav(tmp_path / "stim.wav", x)
    ys = _wav(tmp_path / "cap.wav", P.soft_clip(xq, 2.0))
    lx = _wav(tmp_path / "stim_low.wav", 0.1 * xq)
    ly = _wav(tmp_path / "cap_low.wav", P.soft_clip((0.1 * xq).astype(np.float32).astype(np.float64), 2.0))
    js = tmp_path / "r.json"
    assert main(["transfer", xs, ys, "--level-stimulus", lx, "--level-capture", ly, "--json", str(js)]) == 0
    a = _report(js)["results"][0]["measurements"]["applicability"]
    assert a["classification"] == "level_dependent" and "best linear approximation" in a["statement"]


def test_periodic_mode_needs_period_and_reports_ir(tmp_path):
    amp, ph = gen.multisine_components(2048, 1, None, rms=0.25, include_dc=True)
    xp = gen.multisine(2048, 2048, amp, ph)
    x = np.tile(xp, 4)
    xs = _wav(tmp_path / "stim.wav", x)
    ys = _wav(tmp_path / "cap.wav", P.iir_filter(B, A, x.astype(np.float32).astype(np.float64)))
    assert main(["transfer", xs, ys, "--mode", "periodic", "--json", str(tmp_path / "a.json")]) == 2
    assert main(["transfer", xs, ys, "--mode", "periodic", "--period", "2048", "--json", str(tmp_path / "b.json")]) == 0
    rec = _report(tmp_path / "b.json")["results"][0]
    assert rec["measurements"]["impulse_response"]["circular"] is True


@pytest.mark.parametrize("case", ["rate", "truncated"])
def test_invalid_captures_are_errors(tmp_path, case):
    if case == "rate":
        x = _sweep()
        xs = _wav(tmp_path / "stim.wav", x)
        ys = _wav(tmp_path / "cap.wav", x, fs=44100.0)
        code = "RATE_MISMATCH"
    else:
        b, a = R.rbj_biquad("lowpass", 200.0, FS, 50.0)
        x = np.zeros(1 << 13)
        x[0] = 1.0
        xs = _wav(tmp_path / "stim.wav", x)
        ys = _wav(tmp_path / "cap.wav", P.iir_filter(b, a, x))
        code = "CAPTURE_TRUNCATED"
    js = tmp_path / "r.json"
    assert main(["transfer", xs, ys, "--json", str(js)]) == 2
    rec = _report(js)["results"][0]
    assert rec["verdict"] == "ERROR" and rec["error"]["code"] == code
