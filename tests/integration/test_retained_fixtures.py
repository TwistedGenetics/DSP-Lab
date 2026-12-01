"""Retained compact lossless fixtures (review document 13 section 9; docs/governance/EVIDENCE_RETENTION_POLICY.md).

tests/fixtures/m2_2/retained/ holds, bit for bit, the failed held-out cases, instability cases, boundary cases,
representative calibration cases, mutation counterexamples and the closure finding (scripts/m2_2/retain_fixtures.py).
These tests check the integrity of every stored array against the fixture manifest and, for archived captures,
against the per-capture digests committed with the statistics evidence; and they re-analyse the stored captures and
compare with the recorded outcome (the regression baseline of the frozen analyser, configuration 7.0.0).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import impulse, transfer

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "m2_2" / "retained"
MAN = json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))
ENTRIES = {e["id"]: e for e in MAN["fixtures"]}
ARCHIVED = [i for i, e in ENTRIES.items() if "archive" in e["source"]]
COMMITTED = {"heldout": ROOT / "results" / "m2.2" / "cycle3" / "archive" / "heldout-captures.json",
             "calibration": ROOT / "results" / "m2.2" / "cycle3" / "archive" / "calibration-captures.json"}
INSTABILITY = {"fp-02140", "fp-03935"}           # LIM-93 cases of the held-out cross-platform comparison


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _arrays(e: dict) -> dict[str, np.ndarray]:
    with np.load(FIX / e["file"]) as z:
        return {k: z[k] for k in z.files}


def _sha(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest()


@pytest.mark.parametrize("fid", list(ENTRIES))
def test_retained_arrays_match_their_manifest(fid):
    """LAB-RET-001: every stored array has the shape, dtype and SHA-256 of the fixture manifest."""
    e = ENTRIES[fid]
    arr = _arrays(e)
    assert set(arr) == set(e["arrays"])
    for k, info in e["arrays"].items():
        assert arr[k].dtype.str == info["dtype"] and list(arr[k].shape) == info["shape"]
        assert _sha(arr[k]) == info["sha256"]


@pytest.mark.parametrize("fid", ARCHIVED)
def test_archived_fixtures_match_the_committed_capture_digests(fid):
    """LAB-RET-002: sha256(stimulus + y + ref) of an archived fixture equals the digest committed with the statistics
    evidence, so the fixture is the capture that was analysed."""
    e = ENTRIES[fid]
    phase = "heldout" if e["source"].startswith("heldout") else "calibration"
    per = hashlib.sha256((e["arrays"]["x"]["sha256"] + e["arrays"]["y"]["sha256"] + e["arrays"]["ref"]["sha256"])
                         .encode()).hexdigest()
    assert per == e["capture_digest"]
    assert json.loads(COMMITTED[phase].read_text(encoding="utf-8"))["captures"][fid] == per


@pytest.mark.slow
@pytest.mark.parametrize("fid", ARCHIVED)
def test_archived_fixture_reproduces_the_recorded_outcome(fid):
    """LAB-RET-003: re-analysis of the stored capture gives the recorded status, trust, classes and trust flags of
    every arrival. Delays and the main path agree within 1e-3 samples, except where the measurement gate withholds
    estimates (ILL_CONDITIONED_PAIR, LIM-93): those estimates are not reliably assessable and move with rounding
    across platforms (Windows CI, calibration capture fp-02004: 0.12 samples), so only the classification is compared."""
    from dsp_lab.runner import measurement_gate as G
    V3 = _load("ds_v3_ret", "scripts/m2_2/detection_statistics_v3.py")
    e = ENTRIES[fid]
    a = _arrays(e)
    with config.use(config.load(e["configuration"])):
        an, est = V3._analyse(e["mode"], a["x"], a["y"], a["ref"], {})
        got = V3._common(an)
        estimates_assessable = "ILL_CONDITIONED_PAIR" not in G.assess(an, est).codes
    rec = e["recorded"]
    assert got["status"] == rec["status"] and got["trusted"] == rec["trusted"]
    assert [(c, t) for c, t, _d, _a in got["arrivals"]] == [(c, t) for c, t, _d, _a in rec["arrivals"]]
    if fid in INSTABILITY:
        assert not estimates_assessable                       # the recorded LIM-93 cases are flagged by the gate
    if estimates_assessable:
        for g, r in zip(got["arrivals"], rec["arrivals"]):
            assert abs(g[2] - r[2]) <= 1e-3, (g, r)
        assert abs(got["main"][0] - rec["main"][0]) <= 1e-3 and abs(got["main"][1] - rec["main"][1]) <= 1e-3


def _from_arrays(e: dict, mask: str | None = None):
    a = _arrays(e)
    est = transfer.estimate_aperiodic(a["x"], a["y"], 48000.0, noise=a["ref"], strict=False)
    if mask is not None:
        MC = _load("mc_ret", "scripts/m2_2/mutation_contract.py")
        fhz = est.frequencies_hz
        keep = MC._mask_definitions(fhz, est.magnitude_valid, float(fhz[1]))[mask]
        est = MC.masked_estimate(est, keep)
    return impulse.deconvolve(est, beta=e["beta"]), est


@pytest.mark.slow
@pytest.mark.parametrize("fid", [i for i in ENTRIES if i.startswith("mutation-")])
def test_stored_counterexample_still_exposes_its_mutation(fid):
    """LAB-RET-004: on the stored capture, the correct analyser meets the expectation and the mutant does not."""
    MF = _load("mf_ret", "scripts/m2_2/mutation_fixtures.py")
    e = ENTRIES[fid]
    ir, est = _from_arrays(e)
    with config.use(config.load("7.0.0")):
        row = MF.run_one(e["mutation"], e["fixture"], lambda: (ir, est), e["truth"], e["expectation"], e["tolerance"])
    assert row["correct_meets"] and not row["mutant_meets"]


@pytest.mark.slow
def test_stored_ignore_M_counterexample():
    """LAB-RET-005: the stored ignore_M capture (contiguous hole) keeps its trusted echo; the mutant loses it."""
    from dsp_lab.analysis import secondary as S
    MC = _load("mc_ret2", "scripts/m2_2/mutation_contract.py")
    e = ENTRIES["contract-ignore-M"]
    ir, est = _from_arrays(e, mask=e["mask"])
    with config.use(config.load("7.0.0")):
        an = S.analyse(ir, est)
        mu = S.analyse(ir, est, _model_kernel=MC.mutant_kernel(ir, est))
    assert MC._trusted_echo(an) and MC._other_trusted(an) == 0
    assert not MC._trusted_echo(mu)
