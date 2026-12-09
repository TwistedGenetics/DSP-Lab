"""Pre-registration Revision 5 of M2.5 (A3(b) on the cross-capture standardised error, R5-2) and its harness code.

Deterministic. The one sampled test draws from the exact law of the estimator (chi-square variates, no capture)
with the harness test root "DSP-LAB M2.5 binding harness tests (throwaway, never evidence)". No reserved root is
used. Hashes of text files are taken after replacing CRLF with LF.
"""
from __future__ import annotations

import hashlib
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
PREREG = REPO / "docs" / "M2_5_PREREGISTRATION.md"
#: SHA-256 (LF) of the pre-registration as it stood at Revision 4 (commit d7b8737) and of the Revision 5 section.
REVISION_4_SHA256 = "97281ce355fbf36228fb52e0953aebc16ea311c3d2f2c9b788d8d163e8c37afc"
REVISION_5_SHA256 = "ec030888ab20630070e6b1da8aef63c46831c1e6f207c981b1e577d7bc095542"
START, END = b"\n## Revision 5 ", b"<!-- end of Revision 5 -->\n"
ROUND_11 = {"DSP-LAB M2.5 A3 Revision 5 validation exploratory experiment E-A3R5 (round 11)": 3256987080092290939,
            "DSP-LAB M2.5 A3 Revision 5 E-A3R5 pilot (throwaway, timing only)": 1187236936843757767,
            "DSP-LAB M2.5 A3 phase unit timing (throwaway, timing only, round 11)": 3220195012613365584}


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, REPO / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load("scripts/m2_5/binding_evaluation.py", "m2_5_binding_evaluation")


def test_revision_4_is_byte_identical_above_and_the_revision_5_section_has_the_recorded_hash():
    doc = PREREG.read_bytes().replace(b"\r\n", b"\n")
    i = doc.index(START) + 1
    j = doc.index(END) + len(END)
    assert doc.count(START) == 1 and doc.count(END) == 1
    assert hashlib.sha256(doc[:i - 1]).hexdigest() == REVISION_4_SHA256     # what precedes: Revision 4 plus one LF
    assert hashlib.sha256(doc[i:j]).hexdigest() == REVISION_5_SHA256
    note = (REPO / "docs" / "M2_5_A3_REVISION_5.md").read_text(encoding="utf-8")
    assert REVISION_5_SHA256 in note
    sec = doc[i:j].decode("utf-8")
    assert "|t×| ≤ 3.2" in sec and str(H.RESERVED[("A3", "calibration")]) in sec
    assert str(H.RESERVED[("A3", "held-out")]) in sec and H.A3_BIAS_T == 3.2 and H.N_FULL == 2000


def test_round_11_roots_derive_from_their_labels_and_are_refused_by_both_harnesses():
    m4 = _load("scripts/m2_4/binding_evaluation.py", "m2_4_binding_evaluation_r5")
    for label, root in ROUND_11.items():
        assert H.label_root(label) == root
        assert root in H.SPENT_ROOTS and root in m4.SPENT_ROOTS
        assert root not in H.RESERVED.values() and root not in m4.RESERVED_ROOTS
    assert len(set(ROUND_11.values())) == 3


def test_pairing_is_the_next_capture_and_the_last_takes_the_first():
    d, s = np.array([1.0, -2.0, 3.0, 5.0]), np.array([2.0, 4.0, 8.0, 10.0])
    assert H.cross_standardised(d, s).tolist() == [1.0 / 4.0, -2.0 / 8.0, 3.0 / 10.0, 5.0 / 2.0]
    assert H.cross_standardised(d[:2], s[:2]).tolist() == [1.0 / 4.0, -2.0 / 2.0]
    assert H.cross_standardised(d[:1], s[:1]).size == 0 and H.cross_standardised([], []).size == 0
    with pytest.raises(ValueError):
        H.cross_standardised(d, s[:3])
    # mutation: dividing by the capture's own standard error (R4-5) is a different statistic
    assert not np.array_equal(H.cross_standardised(d, s), d / s)
    st = H.a3_bias_statistics(d, s)
    ex = np.array([0.25, -0.25, 0.3, 2.5])
    assert st["t_cross"] == pytest.approx(ex.mean() / (ex.std(ddof=1) / 2.0), rel=1e-14)
    e = d / s
    assert st["t"] == pytest.approx(e.mean() / (e.std(ddof=1) / 2.0), rel=1e-14)
    assert st["sd_standardised_error"] == pytest.approx(e.std(ddof=1), rel=1e-14) and st["t_n"] == 4


def _model(rng, m, lam=1363.8, w=4.0, dof=13634.0):
    """(error / u, SE / u) of m captures from the exact law of the estimator (design note, section 1.1)."""
    x = rng.noncentral_chisquare(w, lam, m)
    s = rng.chisquare(dof, m) / dof
    return x - w * s - lam, s * np.sqrt(2.0 * w + 4.0 * np.maximum(x / s - w, 0.0) + 2.0 * w * w / dof)


def test_the_same_capture_statistic_is_off_centre_and_the_cross_capture_statistic_is_not():
    d, se = _model(np.random.default_rng(H.TEST_ROOT), 400_000)
    st = H.a3_bias_statistics(d, se)
    # E[e] = -0.0271 (exact): z = -0.0271 * sqrt(400000) = -17; the cross statistic is N(0, 1)
    assert st["mean_standardised_error"] == pytest.approx(-0.0271, abs=0.008) and st["t"] < -10.0
    assert abs(st["t_cross"]) < 3.9 and abs(st["mean_cross_standardised_error"]) < 0.0065
    assert st["sd_standardised_error"] == pytest.approx(1.0019, abs=0.006)
    # a real estimator bias of 0.02 true standard errors is seen by the cross statistic (z = 12.6)
    se0 = math.sqrt(2.0 * 4.0 + 4.0 * 1363.8 + 2.0 * 16.0 / 13634.0)
    assert H.a3_bias_statistics(d + 0.02 * se0, se)["t_cross"] > 8.0


def test_a_constant_factor_on_the_standard_error_cancels_exactly_in_both_t_statistics():
    d, se = _model(np.random.default_rng(H.TEST_ROOT), 2000)
    ref = H.a3_bias_statistics(d, se)
    for c in (0.5, 0.9, 0.95, 1.05, 1.1, 4.0):
        st = H.a3_bias_statistics(d, c * se)
        assert st["t_cross"] == pytest.approx(ref["t_cross"], rel=1e-11, abs=1e-12)
        assert st["t"] == pytest.approx(ref["t"], rel=1e-11, abs=1e-12)
        assert st["sd_standardised_error"] == pytest.approx(ref["sd_standardised_error"] / c, rel=1e-12)


def test_an_unusable_standard_error_or_too_few_captures_fails_the_family():
    d, se = _model(np.random.default_rng(H.TEST_ROOT), 50)
    def verdict(dd, ss):
        f = {"part": "A3ab", "complete": True, "covered": 1900, **H.a3_bias_statistics(dd, ss)}
        return H.evaluate("A3", [f], 2000)["parts"]["A3(b) bias"], f
    assert verdict(d, se)[1]["t_cross"] is not None
    for bad in (0.0, -1.0, math.nan, math.inf):
        s2 = se.copy()
        s2[7] = bad
        v, f = verdict(d, s2)
        assert f["t_cross"] is None and v == "FAIL", bad
    assert verdict(d[:1], se[:1])[0] == "FAIL" and verdict(d[:0], se[:0])[0] == "FAIL"
    assert verdict(np.zeros(5), np.ones(5))[0] == "FAIL"                     # sd = 0: t undefined
    f = {"part": "A3ab", "complete": True, "covered": 1900, **H.a3_bias_statistics(d, se)}
    H.evaluate("A3", [f], 2000)
    assert f["bias_rule"] == H.A3_BIAS_RULE and "R5-2" in H.A3_BIAS_RULE


def test_run_family_reports_the_judged_and_the_unjudged_statistics(monkeypatch):
    monkeypatch.setattr(H, "PLANS", {2 ** 10: 37, 2 ** 11: 101})
    out = H.run_family(("A3", 0, H.TEST_ROOT, 6, None))
    assert out["part"] == "A3ab" and out["t_n"] == 6 and not out["errors"]
    for key in ("t_cross", "mean_cross_standardised_error", "t", "mean_standardised_error",
                "sd_standardised_error"):
        assert isinstance(out[key], float) and math.isfinite(out[key]), key
    assert out["t_cross"] != out["t"]
    # the same captures through the production call, paired by hand
    from dsp_lab import config
    fam = H.families("A3")[0]
    with config.use(config.load(H.CFG)):
        prep = H.prepare(fam)
        rng = np.random.default_rng(np.random.SeedSequence(H.TEST_ROOT).spawn(24)[0])
        d, se = [], []
        for _ in range(6):
            y = prep["y"] + prep["sigma"] * rng.standard_normal(prep["y"].size)
            r = H.NL.thd_plus_noise(y, H.FS, prep["f0"], H.BAND, prep["K"])
            d.append(r["p_harmonic"] - prep["truth"])
            se.append(r["p_harmonic_interval"]["standard_error"])
    ex = np.array([d[i] / se[(i + 1) % 6] for i in range(6)])
    assert out["t_cross"] == pytest.approx(ex.mean() / (ex.std(ddof=1) / math.sqrt(6)), rel=1e-12)
