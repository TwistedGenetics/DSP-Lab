"""CLI behaviour of the versioned measurement configuration (LAB-M1-012)."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

import numpy as np
import scipy.io.wavfile

from dsp_lab import config
from dsp_lab.cli import main
from dsp_lab.signals import generators as gen


def _wav(path: Path, x: np.ndarray, fs: int = 48000) -> str:
    scipy.io.wavfile.write(path, fs, np.asarray(x, dtype=np.float32))
    return str(path)


def test_config_list_show_verify(capsys):
    assert main(["config", "list"]) == 0
    out = capsys.readouterr().out
    # 1.0.0, 2.0.0 and 3.0.0 are still listed with their released hashes; since engineering decisions E2/E3 the
    # index default (marked *) is 4.0.0 (owner decision OWNER-023).
    assert "  1.0.0" in out and config.load("1.0.0").sha256 in out
    assert "  2.0.0" in out and config.load("2.0.0").sha256 in out
    assert "  3.0.0" in out and config.load("3.0.0").sha256 in out
    assert "* 4.0.0" in out and config.load("4.0.0").sha256 in out
    assert main(["--config", "1.0.0", "config", "show"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["version"] == "1.0.0" and shown["settings"]["measurement_validity"]["harmonic_fit"][
        "max_condition_number"] == 1e6
    assert main(["config", "verify"]) == 0
    verified = capsys.readouterr().out
    assert all(f"OK     {v}" in verified for v in ("1.0.0", "2.0.0", "3.0.0", "4.0.0"))


def test_unknown_version_and_missing_file_are_errors(tmp_path, capsys):
    assert main(["--config", "9.9.9", "config", "show"]) == 2
    assert "CONFIG_INVALID" in capsys.readouterr().err
    assert main(["--config", str(tmp_path / "nope.json"), "config", "show"]) == 2
    assert "FILE_NOT_FOUND" in capsys.readouterr().err


def test_threshold_options_are_recorded_overrides(tmp_path):
    x = gen.white_noise(4096, 0.3, seed=5)
    y = np.concatenate([np.zeros(10), x])[: x.size]
    s, r = _wav(tmp_path / "s.wav", x), _wav(tmp_path / "r.wav", y)
    out = tmp_path / "lat.json"
    assert main(["latency", "--stimulus", s, "--response", r, "--max-secondary-ratio", "0.4", "--json", str(out)]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    mc = rep["measurement_config"]
    assert mc["overrides"] == [{"setting": "measurement_validity.latency.max_secondary_ratio", "value": 0.4}]
    assert rep["results"][0]["measurements"]["latency"]["max_secondary_ratio"] == 0.4
    # the in-process configuration is restored after the command
    assert config.active().validity("latency", "max_secondary_ratio") == 0.5


def test_out_of_range_threshold_option_is_bad_threshold(tmp_path, capsys):
    x = gen.white_noise(4096, 0.3, seed=5)
    s, r = _wav(tmp_path / "s.wav", x), _wav(tmp_path / "r.wav", x)
    assert main(["latency", "--stimulus", s, "--response", r, "--max-secondary-ratio", "1.5"]) == 2
    assert "BAD_THRESHOLD" in capsys.readouterr().err


def test_config_file_is_used_and_identified(tmp_path):
    data = json.loads((config.CONFIG_DIR / "measurement-config-1.0.0.json").read_text(encoding="utf-8"))
    data["version"] = "1.0.1"
    data["status"] = "candidate (test)"
    data["sections"]["method_defaults"]["distortion"]["max_harmonic"] = 5
    cfg_path = tmp_path / "candidate.json"
    cfg_path.write_text(json.dumps(data), encoding="utf-8")
    wav = _wav(tmp_path / "saw.wav", gen.harmonic_series(48000.0, 48000, 200.0, [1.0 / k for k in range(1, 21)]))
    out = tmp_path / "a.json"
    assert main(["--config", str(cfg_path), "analyse", wav, "--metrics", "distortion", "--json", str(out)]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["measurement_config"]["source"] == "file:candidate.json"
    assert rep["measurement_config"]["version"] == "1.0.1"
    assert rep["results"][0]["measurements"]["distortion"]["harmonics_counted"] == 4
    # paths are shell-quoted in the reproduction command (Windows paths contain backslashes)
    assert rep["invocation"]["reproduction_command"].startswith(
        f"python -m dsp_lab --config {shlex.quote(str(cfg_path))} analyse")
