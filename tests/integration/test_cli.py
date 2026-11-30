"""End-to-end CLI tests: real files, real exit codes, schema-valid reports."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import scipy.io.wavfile

from dsp_lab.cli import main

REPO = Path(__file__).resolve().parents[2]


def test_full_validate_lab_passes_and_is_schema_valid(full_validate_lab, schema_validator):
    code, report, out = full_validate_lab
    errors = list(schema_validator.iter_errors(report))
    assert not errors, [e.message for e in errors[:5]]
    assert code == 0, report["summary"]
    assert report["summary"]["overall"] == "PASS"
    assert report["summary"]["counts"]["FAIL"] == 0 and report["summary"]["counts"]["ERROR"] == 0
    ids = {r["test_id"] for r in report["results"]}
    assert {"LAB-FFT-001", "LAB-LVL-001", "LAB-FRQ-001", "LAB-THD-001", "LAB-LAT-001", "LAB-INT-N01"} <= ids
    html = (out / "validate-lab.html").read_text(encoding="utf-8")
    assert "LAB-THD-005" in html and "<script" in html and "http://" not in html.replace("http://www.w3.org", "")


def test_validate_lab_records_provenance(full_validate_lab):
    _, report, _ = full_validate_lab
    env = report["environment"]
    assert env["packages"]["numpy"] and env["packages"]["scipy"]
    # LAB-M1-012: the configuration version is pinned in the reproduction command
    # and recorded with its hash and every setting.
    mc = report["measurement_config"]
    assert report["invocation"]["reproduction_command"].startswith(
        f"python -m dsp_lab --config {mc['version']} validate-lab")
    assert mc["source"].startswith("builtin:") and len(mc["sha256"]) == 64 and mc["overrides"] == []
    assert mc["settings"]["measurement_validity"]["latency"]["max_phase_residual_rad"] == 0.05
    for r in report["results"]:
        assert r["provenance"]
        for c in r["checks"]:
            assert c["tolerance"]["justification"] and c["tolerance"]["profile"]
            assert c["tolerance"]["category"] in ("analyzer_tolerance", "product_acceptance", "measurement_validity")


def _write(path: Path, x: np.ndarray, fs: int = 48000) -> Path:
    scipy.io.wavfile.write(path, fs, np.asarray(x, dtype=np.float32))
    return path


def test_generate_then_analyse_pass(tmp_path, strict_json, schema_validator):
    wav = tmp_path / "tone.wav"
    assert main(["generate", "sine", "--frequency", "440", "--amplitude-dbfs", "-6", "--duration", "1",
                 "--out", str(wav)]) == 0
    side = json.loads(Path(str(wav) + ".json").read_text())
    assert side["parameters"]["frequency_hz"] == 440.0 and len(side["file_sha256"]) == 64
    js, ht = tmp_path / "a.json", tmp_path / "a.html"
    code = main(["analyse", str(wav), "--expect-frequency", "440", "--tolerance-cents", "0.1",
                 "--expect-rms-dbfs", str(-6 - 3.0103), "--tolerance-db", "0.01", "--max-thd-db", "-90",
                 "--expect-length", "48000", "--expect-channels", "1", "--expect-rate", "48000",
                 "--json", str(js), "--html", str(ht)])
    rep = strict_json(js)
    assert not list(schema_validator.iter_errors(rep))
    assert code == 0, [(r["test_id"], r["verdict"]) for r in rep["results"]]
    frq = next(r for r in rep["results"] if r["test_id"] == "MEAS-FRQ-ch0")
    note = next(m for m in frq["metrics"] if m["metric"] == "nearest_note")
    assert note["value"] == "A4"
    assert "MEAS-FFT-ch0" in ht.read_text(encoding="utf-8")


def test_analyse_detects_wrong_expectation_exit_1(tmp_path):
    wav = _write(tmp_path / "t.wav", 0.5 * np.sin(2 * np.pi * 441.0 * np.arange(48000) / 48000))
    assert main(["analyse", str(wav), "--metrics", "frequency", "--expect-frequency", "440",
                 "--tolerance-cents", "0.1"]) == 1


def test_analyse_nan_file_is_error_exit_2(tmp_path, strict_json):
    x = 0.5 * np.sin(2 * np.pi * 1000.0 * np.arange(4800) / 48000)
    x[100] = np.nan
    wav = _write(tmp_path / "nan.wav", x)
    js = tmp_path / "nan.json"
    assert main(["analyse", str(wav), "--json", str(js)]) == 2
    rep = strict_json(js)
    verdicts = {r["test_id"]: r["verdict"] for r in rep["results"]}
    assert verdicts["MEAS-INT-ch0"] == "FAIL"
    assert verdicts["MEAS-LVL-ch0"] == "ERROR" and verdicts["MEAS-FRQ-ch0"] == "ERROR"


def test_analyse_silence_reports_minus_infinity_explicitly(tmp_path, strict_json):
    wav = _write(tmp_path / "sil.wav", np.zeros(4800))
    js = tmp_path / "sil.json"
    assert main(["analyse", str(wav), "--metrics", "levels", "--json", str(js)]) == 0
    rep = strict_json(js)
    m = {x["metric"]: x for x in rep["results"][0]["metrics"]}
    assert m["rms_dbfs"]["value"] is None and m["rms_dbfs"]["value_status"] == "-inf"
    assert m["crest_factor_db"]["value_status"] == "unavailable"


def test_missing_and_malformed_files_exit_2(tmp_path):
    assert main(["analyse", str(tmp_path / "nope.wav")]) == 2
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not a wav file at all")
    assert main(["analyse", str(bad)]) == 2
    assert main(["report", str(tmp_path / "nope.json"), "--html", str(tmp_path / "x.html")]) == 2


def test_capture_contract_mismatch_exit_2(tmp_path):
    wav = _write(tmp_path / "short.wav", np.zeros(47999) + 0.1)
    assert main(["analyse", str(wav), "--metrics", "levels", "--expect-length", "48000"]) == 2


def test_threshold_without_tolerance_is_error(tmp_path):
    wav = _write(tmp_path / "t.wav", 0.5 * np.sin(2 * np.pi * 440.0 * np.arange(48000) / 48000))
    assert main(["analyse", str(wav), "--expect-frequency", "440"]) == 2


def test_usage_error_exit_2():
    with pytest.raises(SystemExit) as ei:
        main(["analyse"])
    assert ei.value.code == 2


def test_latency_command(tmp_path, strict_json):
    rng = np.random.default_rng(4)
    x = 0.3 * rng.standard_normal(8192)
    stim = _write(tmp_path / "stim.wav", x)
    resp = _write(tmp_path / "resp.wav", np.concatenate([np.zeros(96), x]))
    js = tmp_path / "lat.json"
    assert main(["latency", "--stimulus", str(stim), "--response", str(resp), "--declared-latency", "96",
                 "--tolerance-samples", "0", "--json", str(js)]) == 0
    rec = strict_json(js)["results"][0]
    lat = next(m for m in rec["metrics"] if m["metric"] == "latency_samples")
    assert lat["value"] == pytest.approx(96.0, abs=1e-9)
    assert main(["latency", "--stimulus", str(stim), "--response", str(resp), "--declared-latency", "95",
                 "--tolerance-samples", "0"]) == 1


def test_latency_rate_mismatch_is_error(tmp_path):
    x = np.random.default_rng(5).standard_normal(4096) * 0.2
    a = _write(tmp_path / "a.wav", x, 48000)
    b = _write(tmp_path / "b.wav", x, 44100)
    assert main(["latency", "--stimulus", str(a), "--response", str(b)]) == 2


def test_report_rerender_matches_exit_code(tmp_path, full_validate_lab):
    _, _, out = full_validate_lab
    html = tmp_path / "re.html"
    assert main(["report", str(out / "validate-lab.json"), "--html", str(html)]) == 0
    assert "LAB-LAT-004" in html.read_text(encoding="utf-8")


def test_env_and_module_entry_point_via_subprocess():
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"))
    out = subprocess.run([sys.executable, "-m", "dsp_lab", "env"], capture_output=True, text=True, env=env,
                         timeout=120)
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout)
    assert data["packages"]["numpy"]
    ver = subprocess.run([sys.executable, "-m", "dsp_lab", "--version"], capture_output=True, text=True, env=env,
                         timeout=120)
    assert ver.returncode == 0 and ver.stdout.startswith("dsp-lab ")
