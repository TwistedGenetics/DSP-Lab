"""Enforceable limitation handling at the orchestration layer (review document 13 section 6).

The measurement gate (src/dsp_lab/runner/measurement_gate.py) reads a finished secondary-path analysis and states
which claims may be drawn from it; downstream verdicts that rest on a withheld claim, or on an invalid measurement,
become ERROR. The frozen analyser is not changed. Ground truth is the device definition of each fixture.
"""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import impulse, secondary as S, transfer
from dsp_lab.runner import measurement_gate as G
from dsp_lab.runner.policy import ERROR, FAIL, PASS, SKIP
from dsp_lab.signals import processors as P

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "m2_2" / "retained"
CFG = "7.0.0"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DS = _load("ds_gate", "scripts/m2_2/detection_statistics.py")


def _sweep(dev, seed, f2, sigma, **kw):
    with config.use(config.load(CFG)):
        ir, est = DS.capture_sweep(dev, np.random.default_rng(seed), sigma, "white", f2=f2)
        return S.analyse(ir, est, **kw), est


def _retained(fid: str):
    e = next(x for x in json.loads((FIX / "manifest.json").read_text(encoding="utf-8"))["fixtures"] if x["id"] == fid)
    with np.load(FIX / e["file"]) as z:
        x, y, ref = z["x"], z["y"], z["ref"]
    with config.use(config.load(CFG)):
        est = transfer.estimate_aperiodic(x, y, 48000.0, noise=ref, strict=False)
        return S.analyse(impulse.deconvolve(est, beta=e.get("beta", 1e-3)), est), est


def test_clean_echo_is_valid_and_verdicts_pass_through():
    """LAB-GATE-001: main path plus one echo (gain 0.3), 5 kHz: every claim permitted, verdicts unchanged."""
    an, est = _sweep(lambda s: P.echoes(P.delay(s, 40), [(250, 0.3)]), 7, 5000.0, 1e-5)
    v = G.assess(an, est)
    assert v.status == G.VALID and v.conditions == []
    for claim in G.CLAIMS:
        assert G.gate_verdict(PASS, v, claim, an) == (PASS, None)
        assert G.gate_verdict(FAIL, v, claim, an)[0] == FAIL
    assert [round(float(a["estimate"]["delay_samples"])) for a in G.supporting_arrivals(an, v)] == [250]


def test_gate_does_not_modify_the_analysis():
    """LAB-GATE-002: assessing an analysis leaves every field and array unchanged."""
    an, est = _sweep(lambda s: P.echoes(P.delay(s, 40), [(250, 0.3)]), 7, 5000.0, 1e-5)
    before = copy.deepcopy(an)
    G.assess(an, est)
    for f in before.__dataclass_fields__:
        a, b = getattr(before, f), getattr(an, f)
        if isinstance(a, np.ndarray):
            assert np.array_equal(a, b)
        else:
            assert json.dumps(a, default=str, sort_keys=True) == json.dumps(b, default=str, sort_keys=True)


def test_lim90_limit_stop_is_invalid_and_cannot_pass():
    """LAB-GATE-003 (LIM-90): a pursuit stopped at its component limit is visible, untrusted, and no downstream
    verdict can pass."""
    an, est = _sweep(lambda s: P.echoes(P.delay(s, 40), [(100, 0.3), (200, 0.2), (300, 0.1)]), 7, 5000.0, 1e-5,
                     max_components=2)
    v = G.assess(an, est)
    assert v.status == G.INVALID
    lim = next(c for c in v.conditions if c.code == "PURSUIT_LIMIT")
    assert lim.detail["limit"] == "components" and lim.limitation == "LIM-90"
    assert not an.trust["trusted"]
    for claim in G.CLAIMS:
        assert G.gate_verdict(PASS, v, claim, an)[0] == ERROR
        assert G.gate_verdict(FAIL, v, claim, an)[0] == ERROR
    assert G.gate_verdict(SKIP, v, "absence") == (SKIP, None)


def test_lim86_restricted_sensitivity_withholds_absence_and_reports_thresholds():
    """LAB-GATE-004 (LIM-86): next to a dispersive arrival the threshold is far above the noise threshold; the gate
    reports the restricted regions with their minimum detectable level and withholds the negative result only."""
    an, est = _sweep(lambda s: s + 0.5 * P.fir_filter(np.array([0.25, 0.5, 0.25]), P.delay(s, 300)), 10, 5000.0, 1e-4)
    v = G.assess(an, est)
    c = next(c for c in v.conditions if c.code == "RESTRICTED_SENSITIVITY")
    assert c.withheld == ("absence",)
    assert v.sensitivity["max_threshold_over_noise_db"] >= G.SENSITIVITY_RESTRICTION_DB
    r0 = v.sensitivity["restricted_regions"][0]
    assert {"from_samples_re_main", "to_samples_re_main", "max_threshold_over_noise_db",
            "min_detectable_level_db_re_main"} <= set(r0)
    assert G.gate_verdict(PASS, v, "absence")[0] == ERROR          # no verdict from an uncertain negative
    assert G.gate_verdict(PASS, v, "estimates")[0] == PASS


def test_f_m2_2_c1_narrow_band_withholds_every_claim():
    """LAB-GATE-005 (F-M2.2-C1): the stored 1.2 kHz capture (echo missed, main path biased, analysis trusted by the
    analyser) is outside the validated bandwidth: no claim, so neither 'no echo' nor the main-path estimate can pass."""
    an, est = _retained("finding-F-M2.2-C1")
    assert an.trust["trusted"]                                    # the analyser itself does not flag it
    v = G.assess(an, est)
    c = next(c for c in v.conditions if c.code == "OUTSIDE_VALIDATED_BANDWIDTH")
    assert c.detail["upper_valid_hz"] < G.MIN_VALIDATED_UPPER_HZ
    for claim in G.CLAIMS:
        assert not v.permits(claim)
        assert G.gate_verdict(PASS, v, claim, an)[0] == ERROR


def _ringing(fam: str, pos: str, seed: int, f2: float):
    RF = _load("rf_gate", "scripts/m2_2/ringing_fixtures.py")
    rng = np.random.default_rng(seed)
    dev, centre, half = RF.family(fam, rng)
    peak, sv = RF.DS.sweep_profile(f2)
    d = centre + {"inside": max(half - 3, 4), "end": half, "beyond": half + 40}[pos]
    amp = 15.0 * RF.DS.SWEEP_SIGMA * float(sv[d]) / peak
    with config.use(config.load("6.0.0")):                      # capture generation as in the ringing fixtures
        ir, est = RF.DS.capture_sweep(lambda s: dev(s) + amp * P.delay(s, d), rng, RF.DS.SWEEP_SIGMA, "white", f2=f2)
    with config.use(config.load(CFG)):
        return S.analyse(ir, est), est


@pytest.mark.parametrize("pos,seed,f2", [("inside", 2026120390, 5000.0), ("end", 2026120408, 10000.0)])
def test_lim88_pre_main_trusted_arrival_supports_no_cause_or_presence(pos, seed, f2):
    """LAB-GATE-006 (LIM-88): a truncated FIR carrying a genuine echo; the analyser reports the filter's end feature
    as a trusted arrival before the main path. The gate withholds physical-cause claims and does not let it support a
    presence claim (the explicit validity warning, without changing the frozen algorithm)."""
    an, est = _ringing("truncated", pos, seed, f2)
    pre = [a for a in an.arrivals if a["interpretation"]["class"] == S.SECONDARY and a["trust"]["trusted"]
           and a["estimate"]["delay_samples"] < 0]
    assert pre                                                     # the recorded LIM-88 behaviour
    v = G.assess(an, est)
    assert "PRE_MAIN_TRUSTED_ARRIVAL" in v.codes and not v.permits("cause")
    assert G.supporting_arrivals(an, v) == []
    assert G.gate_verdict(PASS, v, "presence", an)[0] == ERROR
    assert G.gate_verdict(PASS, v, "cause", an)[0] == ERROR


@pytest.mark.parametrize("fid", ["fp-02140", "fp-03935"])
def test_lim93_ill_conditioned_pair_withholds_estimates(fid):
    """LAB-GATE-007 (LIM-93): the stored held-out captures with near-coincident opposite-sign components (largest
    cross-platform estimate differences) are flagged; their estimates cannot support a verdict."""
    an, est = _retained(fid)
    v = G.assess(an, est)
    c = next(c for c in v.conditions if c.code == "ILL_CONDITIONED_PAIR")
    assert c.withheld == ("estimates",)
    a, b = c.detail["pairs"][0]["amplitudes"]
    assert a * b < 0
    assert G.gate_verdict(PASS, v, "estimates")[0] == ERROR


def test_lim94_identical_input_claims_need_digests():
    """LAB-GATE-008 (LIM-94): inputs are identical only by equal SHA-256 digests; a record without a digest raises
    instead of being assumed identical; the digest is length-prefixed (no concatenation ambiguity)."""
    x = np.arange(8, dtype=np.float64)
    d1 = G.capture_digest(x, x)
    assert d1 == G.capture_digest(x.copy(), x.copy())
    assert G.capture_digest(x[:4], x[4:], x) != G.capture_digest(x, x[:4], x[4:])
    y = x.copy()
    y[3] = np.nextafter(y[3], np.inf)                             # one ulp
    d2 = G.capture_digest(x, y)
    assert G.identical_inputs({"input_sha256": d1}, {"input_sha256": d1})
    assert not G.identical_inputs({"input_sha256": d1}, {"input_sha256": d2})
    with pytest.raises(G.DigestRequired):
        G.identical_inputs({"input_sha256": d1}, {})
    with pytest.raises(G.DigestRequired):
        G.identical_inputs({"input_sha256": "abc"}, {"input_sha256": "abc"})


def test_unknown_claim_is_rejected():
    an, est = _sweep(lambda s: P.echoes(P.delay(s, 40), [(250, 0.3)]), 7, 5000.0, 1e-5)
    with pytest.raises(ValueError):
        G.assess(an, est).permits("everything")
