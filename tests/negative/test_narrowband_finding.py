"""Finding F-M2.2-C1 (M2.2 targeted closure, review document 13 section 10): narrow-band self-masking.

With an upper valid frequency below about 1.6 kHz, a strong echo can be missed and the main path mis-estimated while
the analysis is reported as trusted (results/m2.2/closure/narrowband_finding.json). The frozen analyser is not
modified; a decision is requested in docs/reports/M2_2_TARGETED_CLOSURE_REPORT.md. The defect is recorded here as a
strict expected failure: the test fails loudly (XPASS -> error) if the behaviour changes, so a fix cannot pass
unnoticed and the failure is not silently suppressed. Ground truth is the device definition.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import impulse, secondary as S, transfer

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("narrowband_finding", ROOT / "scripts" / "m2_2" / "narrowband_finding.py")
NB = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(NB)
FIX = ROOT / "tests" / "fixtures" / "m2_2" / "retained"


def _stored_case():
    """The retained capture of the F-M2.2-C1 case (sweep captures are not bit-reproducible across CPUs, LIM-94)."""
    e = next(x for x in json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))["fixtures"]
             if x["id"] == "finding-F-M2.2-C1")
    with np.load(FIX / e["file"]) as z:
        x, y, ref = z["x"], z["y"], z["ref"]
    est = transfer.estimate_aperiodic(x, y, 48000.0, noise=ref, strict=False)
    return impulse.deconvolve(est, beta=e["beta"]), est


@pytest.mark.parametrize("f2", [2500.0, 5000.0, 10000.0])
@pytest.mark.parametrize("D", [60, 250])
def test_strong_echo_detected_in_validated_bandwidths(f2, D):
    """LAB-SP-NB-001: in the validated bandwidth range a strong echo (gain 0.3) is one trusted secondary arrival and
    the main path is estimated within 1e-3 in amplitude and 0.05 samples in delay."""
    with config.use(config.load(NB.CFG)):
        r = NB.run_case(f2, D, 0.3, 1e-5)
    assert r["echo_detected"] and r["main_correct"], r


def test_exact_model_exists_for_the_narrowband_case():
    """LAB-SP-NB-002 (stored capture): the narrow-band case is not ill-posed: the validated reconstruction equals the measurement kernel
    applied to the true response (main path plus echo) within the noise."""
    with config.use(config.load(NB.CFG)):
        m = NB.mechanism(_stored_case())
    assert m["exact_model_max_abs_error"] < 1e-4 * m["exact_model_peak"]
    assert m["residual_over_threshold_at_echo"] < 1.0                   # the echo is below the threshold ...
    assert m["residual_at_echo"] > 1e4 * m["noise_threshold_at_echo"]   # ... although far above the noise threshold


@pytest.mark.xfail(strict=True, reason="F-M2.2-C1: narrow-band self-masking in the frozen analyser (configuration "
                                       "7.0.0); owner decision requested in M2_2_TARGETED_CLOSURE_REPORT.md")
def test_f_m2_2_c1_strong_echo_in_narrow_band():
    """LAB-SP-NB-003 (known defect; stored capture): at 1.2 kHz the echo (gain 0.3, 250 samples) must be one trusted secondary arrival
    and the main path must be correct."""
    with config.use(config.load(NB.CFG)):
        ir, est = _stored_case()
        r = NB.evaluate(S.analyse(ir, est), NB.MECHANISM_CASE["D"])
    assert r["echo_detected"] and r["main_correct"], r
