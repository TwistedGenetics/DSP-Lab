"""`dsp-lab transfer` after the M2.1 corrective actions: periodic stimulus
contract (LAB-M2-004), evidence integrity (LAB-M2-005), one classification
across JSON, metrics, artifacts and HTML (LAB-M2-006), per-mode argument
support (LAB-M2-010) and both group-delay methods with their validity (D6).
Every test here failed, or could not be written, against commit eec62d4."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.cli import main
from dsp_lab.io import write_wav_float32
from dsp_lab.reference import transfer as R
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

FS = 48000.0
B, A = R.rbj_biquad("peaking", 1000.0, FS, 1.41, 6.0)
PER = 2048


def _wav(path: Path, x: np.ndarray, fs: float = FS) -> str:
    write_wav_float32(path, x, fs)
    return str(path)


def _q(x: np.ndarray) -> np.ndarray:
    return x.astype(np.float32).astype(np.float64)


def _sweep() -> np.ndarray:
    return _q(np.concatenate([gen.faded_exponential_sweep(FS, 1 << 15, 50.0, 20000.0, 0.5, 1024),
                              np.zeros(1 << 13)]))


def _period() -> np.ndarray:
    amp, ph = gen.multisine_components(PER, 1, None, rms=0.25, include_dc=True)
    return _q(gen.multisine(PER, PER, amp, ph))


def _run(tmp_path: Path, args: list[str], name: str = "r") -> tuple[int, dict]:
    js = tmp_path / f"{name}.json"
    code = main(["transfer", *args, "--json", str(js), "--html", str(tmp_path / f"{name}.html")])
    return code, json.loads(js.read_text(encoding="utf-8"))["results"][0]


def _err(rec: dict) -> str | None:
    return (rec.get("error") or {}).get("code")


# ------------------------------------------------------------------ LAB-M2-004

def test_periodic_template_and_full_stream_give_the_same_estimate(tmp_path):
    xp = _period()
    x = np.tile(xp, 4)
    ys = _wav(tmp_path / "cap.wav", P.iir_filter(B, A, x))
    c1, r1 = _run(tmp_path, [_wav(tmp_path / "stream.wav", x), ys, "--mode", "periodic", "--period", str(PER),
                             "--out-dir", str(tmp_path / "o1")], "a")
    c2, r2 = _run(tmp_path, [_wav(tmp_path / "tmpl.wav", xp), ys, "--mode", "periodic", "--period", str(PER),
                             "--out-dir", str(tmp_path / "o2")], "b")
    assert c1 == c2 == 0
    assert r1["measurements"]["settings"]["applied"]["stimulus_contract"].startswith("played stream of 4")
    assert r2["measurements"]["settings"]["applied"]["stimulus_contract"] == "one-period template"
    h1 = np.load(tmp_path / "o1" / "a.H.npy")
    h2 = np.load(tmp_path / "o2" / "b.H.npy")
    assert np.array_equal(h1, h2, equal_nan=True)


@pytest.mark.parametrize("defect,code", [
    ("first period at half amplitude", "STIMULUS_NOT_PERIODIC"),
    ("declared period 2000", "STIMULUS_NOT_PERIODIC"),
    ("declared period 1024", "STIMULUS_NOT_PERIODIC"),
    ("incomplete final period", "STIMULUS_NOT_PERIODIC"),
    ("stream longer than the capture", "LENGTH_MISMATCH"),
])
def test_malformed_periodic_stimulus_is_an_error(tmp_path, defect, code):
    xp = _period()
    x = np.tile(xp, 4)
    y = P.iir_filter(B, A, x)
    period = PER
    if defect == "first period at half amplitude":
        x = x.copy()
        x[:PER] *= 0.5                       # eec62d4: exit 0, |H| = 2 for a unity-gain device
    elif defect == "declared period 2000":
        period = 2000
    elif defect == "declared period 1024":
        period = 1024
    elif defect == "incomplete final period":
        x = x[:-100]
    else:
        x = np.tile(xp, 5)
    code_, rec = _run(tmp_path, [_wav(tmp_path / "s.wav", x), _wav(tmp_path / "c.wav", y), "--mode", "periodic",
                                 "--period", str(period)])
    assert code_ == 2 and rec["verdict"] == "ERROR" and _err(rec) == code


# ------------------------------------------------------------------ LAB-M2-005

def _tanh_files(tmp_path: Path) -> dict[str, str]:
    x = _sweep()
    lo = 0.1 * x
    y = P.soft_clip(x, 2.0)
    return {"x": _wav(tmp_path / "stim.wav", x), "y": _wav(tmp_path / "cap.wav", y),
            "lx": _wav(tmp_path / "stim_low.wav", lo), "ly": _wav(tmp_path / "cap_low.wav", P.soft_clip(_q(lo), 2.0)),
            "other": _wav(tmp_path / "other.wav", _q(np.concatenate([
                gen.faded_exponential_sweep(FS, 1 << 15, 100.0, 10000.0, 0.05, 1024), np.zeros(1 << 13)])))}


def test_capture_file_as_its_own_repeat_is_invalid_evidence(tmp_path):
    f = _tanh_files(tmp_path)
    code, rec = _run(tmp_path, [f["x"], f["y"], "--repeat", f["y"]])
    assert code == 2 and _err(rec) == "INVALID_EVIDENCE"      # eec62d4: lti_consistent


def test_primary_files_as_level_evidence_are_invalid_evidence(tmp_path):
    f = _tanh_files(tmp_path)
    sx, sy = tmp_path / "copy_stim.wav", tmp_path / "copy_cap.wav"
    shutil.copyfile(f["x"], sx)
    shutil.copyfile(f["y"], sy)
    code, rec = _run(tmp_path, [f["x"], f["y"], "--level-stimulus", str(sx), "--level-capture", str(sy)])
    assert code == 2 and _err(rec) == "INVALID_EVIDENCE"
    assert "no measurable level difference" in rec["error"]["message"]


def test_level_stimulus_of_another_shape_is_invalid_evidence(tmp_path):
    f = _tanh_files(tmp_path)
    oc = _wav(tmp_path / "other_cap.wav", P.soft_clip(_q(np.concatenate([
        gen.faded_exponential_sweep(FS, 1 << 15, 100.0, 10000.0, 0.05, 1024), np.zeros(1 << 13)])), 2.0))
    code, rec = _run(tmp_path, [f["x"], f["y"], "--level-stimulus", f["other"], "--level-capture", oc])
    assert code == 2 and _err(rec) == "INVALID_EVIDENCE"
    assert "not the primary stimulus scaled" in rec["error"]["message"]


def test_bit_identical_repeat_copy_is_unverified_not_lti(tmp_path):
    f = _tanh_files(tmp_path)
    rep = tmp_path / "rep.wav"
    shutil.copyfile(f["y"], rep)
    code, rec = _run(tmp_path, [f["x"], f["y"], "--repeat", str(rep)])
    a = rec["measurements"]["applicability"]
    assert code == 0 and a["classification"] == "insufficient_evidence"
    assert a["tests"]["repeat"]["status"] == "unverified"
    assert a["evidence_provenance"]["repeat"]["identical_content_to_capture"] is True


def test_genuine_level_evidence_records_measured_levels(tmp_path):
    f = _tanh_files(tmp_path)
    code, rec = _run(tmp_path, [f["x"], f["y"], "--level-stimulus", f["lx"], "--level-capture", f["ly"]])
    lvl = rec["measurements"]["applicability"]["tests"]["level"]
    assert code == 0 and lvl["status"] == "evaluated"
    assert abs(lvl["level_difference_db"] + 20.0) < 1e-5            # 0.1 x stimulus; float32 WAV rounding
    la, lb = lvl["levels_dbfs_rms"]
    assert abs((lb - la) + 20.0) < 1e-5


# ------------------------------------------------------------------ LAB-M2-006

def _places(rec: dict) -> dict[str, object]:
    ms = {m["metric"]: m["value"] for m in rec["metrics"]}
    return {"applicability": rec["measurements"]["applicability"]["classification"],
            "transfer.applicability": rec["measurements"]["transfer"]["applicability"],
            "metric": ms["applicability"]}


def test_classification_is_identical_in_json_metrics_artifacts_and_html(tmp_path):
    f = _tanh_files(tmp_path)
    code, rec = _run(tmp_path, [f["x"], f["y"], "--level-stimulus", f["lx"], "--level-capture", f["ly"],
                                "--out-dir", str(tmp_path / "o")])
    assert code == 0
    assert set(_places(rec).values()) == {"level_dependent"}        # eec62d4: transfer.applicability not_evaluated
    ms = {m["metric"]: m["value"] for m in rec["metrics"]}
    assert ms["result_interpretation"] == "best_linear_approximation" and ms["diagnostic_only"] is False
    assert all(a["interpretation"] == "best_linear_approximation" for a in rec["measurements"]["artifacts"])
    html = (tmp_path / "r.html").read_text(encoding="utf-8")
    results = html[html.index("<h2>Results</h2>"):]            # the configuration dump above may name categories
    assert "level_dependent" in results and "not_evaluated" not in results


def test_time_varying_result_is_diagnostic_only_everywhere(tmp_path):
    x = _sweep()
    y0 = P.lfo_gain(x, FS, 2.0, 0.2, 0.0)
    y1 = P.lfo_gain(x, FS, 2.0, 0.2, 1.0)
    code, rec = _run(tmp_path, [_wav(tmp_path / "s.wav", x), _wav(tmp_path / "c.wav", y0), "--repeat",
                                _wav(tmp_path / "r.wav", y1), "--out-dir", str(tmp_path / "o")])
    assert code == 0 and set(_places(rec).values()) == {"time_varying"}
    a = rec["measurements"]["applicability"]
    assert a["diagnostic_only"] is True and a["interpretation"] == "diagnostic_only"
    assert all(art["diagnostic_only"] is True for art in rec["measurements"]["artifacts"])
    assert rec["notes"][0].startswith("DIAGNOSTIC ONLY")
    assert "DIAGNOSTIC ONLY" in (tmp_path / "r.html").read_text(encoding="utf-8")


# ------------------------------------------------------------------ LAB-M2-010

@pytest.mark.parametrize("mode,extra,flag", [
    ("cross-spectral", ["--noise", "NOISE"], "--noise"),
    ("aperiodic", ["--period", "2048"], "--period"),
    ("impulse", ["--period", "2048"], "--period"),
    ("cross-spectral", ["--period", "2048"], "--period"),
    ("impulse", ["--beta", "1e-9"], "--beta"),
    ("cross-spectral", ["--beta", "1e-9"], "--beta"),
    ("impulse", ["--sweep-harmonics"], "--sweep-harmonics"),
    ("cross-spectral", ["--sweep-harmonics"], "--sweep-harmonics"),
    ("periodic", ["--period", "2048", "--sweep-harmonics"], "--sweep-harmonics"),
])
def test_argument_not_applied_in_the_mode_is_rejected(tmp_path, mode, extra, flag):
    xp = _period()
    x = np.tile(xp, 4) if mode == "periodic" else _sweep()
    if mode == "impulse":
        x = np.zeros(1 << 14)
        x[0] = 1.0
    if mode == "cross-spectral":
        x = _q(0.25 * np.random.default_rng(3).standard_normal(1 << 16))
    y = P.iir_filter(B, A, x)
    extra = [_wav(tmp_path / "n.wav", 1e-6 * np.random.default_rng(4).standard_normal(y.size)) if e == "NOISE" else e
             for e in extra]
    code, rec = _run(tmp_path, [_wav(tmp_path / "s.wav", x), _wav(tmp_path / "c.wav", y), "--mode", mode, *extra])
    assert code == 2 and _err(rec) == "UNSUPPORTED_ARGUMENT"       # eec62d4: exit 0, argument ignored
    assert flag in rec["error"]["message"]


def test_periodic_noise_is_applied_and_recorded(tmp_path):
    xp = _period()
    x = np.tile(xp, 4)
    y = P.iir_filter(B, A, x)
    rng = np.random.default_rng(9)
    noise = 1e-4 * rng.standard_normal(y.size)
    code, rec = _run(tmp_path, [_wav(tmp_path / "s.wav", x), _wav(tmp_path / "c.wav", y + noise), "--mode",
                                "periodic", "--period", str(PER), "--noise", _wav(tmp_path / "n.wav", noise)])
    assert code == 0
    st = rec["measurements"]["settings"]
    assert st["supplied"]["noise"].endswith("n.wav")
    assert "per-bin SNR" in st["applied"]["noise_reference"]
    assert rec["measurements"]["transfer"]["diagnostics"]["noise_reference"].startswith("per-bin SNR")


def test_supplied_and_applied_settings_are_recorded(tmp_path):
    x = _sweep()
    xs, ys = _wav(tmp_path / "s.wav", x), _wav(tmp_path / "c.wav", P.iir_filter(B, A, x))
    _, rec = _run(tmp_path, [xs, ys, "--beta", "1e-9"], "with")
    st = rec["measurements"]["settings"]
    assert st["supplied"]["beta"] == 1e-9 and st["applied"]["beta"] == 1e-9
    _, rec = _run(tmp_path, [xs, ys], "without")
    st = rec["measurements"]["settings"]
    assert st["supplied"]["beta"] is None
    assert st["applied"]["beta"] == config.active().method("transfer", "regularization_beta")
    assert st["applied"]["group_delay_method_source"] == "configuration"


# ------------------------------------------------------------------ D6 / LAB-M2-001

def test_both_group_delay_methods_are_reported_with_their_validity(tmp_path):
    x = np.zeros(1 << 14)
    x[0] = 1.0
    y = P.delay(x, 37)
    code, rec = _run(tmp_path, [_wav(tmp_path / "s.wav", x), _wav(tmp_path / "c.wav", y), "--mode", "impulse",
                                "--out-dir", str(tmp_path / "o")])
    assert code == 0
    gd = rec["measurements"]["group_delay"]["methods"]
    assert gd["phase-difference"]["absolute"] is True and gd["ir-ramp"]["absolute"] is True
    names = {a["name"]: a for a in rec["measurements"]["artifacts"]}
    for m in ("phase_difference", "ir_ramp"):
        arr = np.load(tmp_path / "o" / names[f"group_delay_{m}_samples"]["file"])
        assert np.nanmax(np.abs(arr - 37.0)) < 1e-6


def test_periodic_group_delay_is_never_reported_as_absolute_latency(tmp_path):
    xp = _period()
    x = np.tile(xp, 5)
    d = 37 + PER                                       # indistinguishable from 37 in periodic steady state
    y = P.delay(np.tile(xp, 7), d)[-x.size:]           # capture started after the device reached steady state
    code, rec = _run(tmp_path, [_wav(tmp_path / "s.wav", x), _wav(tmp_path / "c.wav", y), "--mode",
                                "periodic", "--period", str(PER)])
    ms = {m["metric"]: m["value"] for m in rec["metrics"]}
    assert code == 0 and ms["group_delay_absolute"] is False and ms["group_delay_modulus_samples"] == PER
    assert ms["ir_peak_time_absolute"] is False and ms["ir_peak_time_samples"] == 37
    assert any("not an absolute latency" in n for n in rec["notes"])
    for m in rec["measurements"]["group_delay"]["methods"].values():
        assert m["absolute"] is False and m["modulus_samples"] == PER
