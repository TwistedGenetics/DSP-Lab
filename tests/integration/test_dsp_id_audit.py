"""LAB-M1-007: every DSP-0xx claimed by a lab case or a measurement record exists in
docs/DSP_TESTING_STANDARDS.md and is implemented in M1; spectra are not DSP-001."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import scipy.io.wavfile

from dsp_lab.cli import main
from dsp_lab.runner import cases  # noqa: F401
from dsp_lab.runner.framework import IMPLEMENTED_DSP_IDS, REGISTRY

STANDARDS = Path(__file__).resolve().parents[2] / "docs" / "DSP_TESTING_STANDARDS.md"


def _standard_ids() -> dict[str, str]:
    rows = re.findall(r"^\| (DSP-\d{3}) \| ([^|]+) \|", STANDARDS.read_text(encoding="utf-8"), flags=re.M)
    return {k: v.strip() for k, v in rows}


def test_implemented_ids_exist_in_standards():
    std = _standard_ids()
    assert len(std) == 30
    for dsp_id, scope in IMPLEMENTED_DSP_IDS.items():
        assert dsp_id in std
        assert std[dsp_id].split()[0].lower() in scope.lower(), (dsp_id, std[dsp_id], scope)


def test_registry_claims_only_implemented_ids():
    for c in REGISTRY:
        assert set(c.dsp_ids) <= set(IMPLEMENTED_DSP_IDS), (c.case_id, c.dsp_ids)
    # primitives carry no DSP id
    for c in REGISTRY:
        if c.area in ("FFT", "IO", "FIT"):
            assert c.dsp_ids == (), c.case_id


def test_analyse_records_mapping(tmp_path, strict_json):
    x = 0.5 * np.sin(2 * np.pi * 997.0 * np.arange(48000) / 48000)
    wav = tmp_path / "t.wav"
    scipy.io.wavfile.write(wav, 48000, x.astype(np.float32))
    js = tmp_path / "a.json"
    assert main(["analyse", str(wav), "--json", str(js)]) == 0
    ids = {r["test_id"]: r["dsp_ids"] for r in strict_json(js)["results"]}
    assert ids["MEAS-FFT-ch0"] == []
    assert "DSP-001" not in sum(ids.values(), [])
    for v in ids.values():
        assert set(v) <= set(IMPLEMENTED_DSP_IDS)
