"""M2.3 Stage E: nonlinear and quantiser aliasing models and the image role (docs/M2_3_STAGE_E_DESIGN.md).

E-1 .. E-10 are realised by the lab cases LAB-NLA-001 .. 008 (run here once each and by
tests/analytic/test_lab_registry_analytic.py); this file adds direct tests of E-1 at other parameters, the second
computations of E-5 and E-6, the plan-level image role (E-8), E-11 (Stages A to D unchanged), E-12 (mutations) and
E-13 (separation). Devices are time-domain fixtures; models come from the reference library. Noise draws use a
label-derived fixture root (not statistical evidence)."""
from __future__ import annotations

import ast
import cmath
import hashlib
import json
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.reference import folding as RF, series
from dsp_lab.runner import aliasing_entry as E, cases_m2_3_stage_e as C, nonlinear_models as M
from dsp_lab.runner import oscillator_models as OM
from dsp_lab.runner.framework import REGISTRY, run_case
from dsp_lab.signals import nonlinear as NLD, nonlinear_devices_stage_e as D, oscillators as O, resamplers as R

ROOT = Path(__file__).resolve().parents[2]
FS, Q, P = C.FS, C.Q, C.P
F0 = C.F_COH
TOL = 1e-12
SEED_LABEL = "DSP-LAB M2.3 Stage E analytic test fixtures (deterministic, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63
SIG = 1e-4
STAGE_E_CASES = [c for c in REGISTRY if c.case_id.startswith("LAB-NLA-")]


@pytest.fixture(autouse=True)
def cfg():
    with config.use(config.load("8.0.0")):
        yield


def capture(y: np.ndarray, stream: int) -> tuple[np.ndarray, np.ndarray]:
    r = np.random.default_rng([SEED, stream])
    return y + SIG * r.standard_normal(y.size), SIG * r.standard_normal(y.size)


def statuses(res: dict) -> list[str]:
    return [ln["status"] for ln in res["lines"]]


# ------------------------------------------------------------------------------ E-1 .. E-10 through the lab cases
def test_stage_e_lab_cases_are_registered():
    assert [c.case_id for c in STAGE_E_CASES] == [f"LAB-NLA-00{i}" for i in range(1, 9)] + ["LAB-NLA-N01"]
    assert all(c.config == "8.0.0" for c in STAGE_E_CASES)


@pytest.mark.parametrize("spec", STAGE_E_CASES, ids=[c.case_id for c in STAGE_E_CASES])
def test_e1_to_e10_lab_case_passes(spec):
    """001: E-1; 002: E-2; 003: E-3, E-7; 004: E-4; 005: E-5 (1)-(3); 006: E-6; 007: E-8, E-9; 008: E-10."""
    r = run_case(spec)
    bad = [f"{c['metric']}: {c['reason']}" for c in r["checks"] if c["verdict"] != "PASS"]
    assert r["verdict"] == "PASS", (r.get("error"), bad)


# ------------------------------------------------------------------------------------------------------- E-1
@pytest.mark.parametrize("p,phase", [(53, 0.0), (101, -1.1), (37, 2.0)])
def test_e1_polynomial_and_adaa_devices_equal_models(p, phase):
    f0 = F(p, Q) * FS
    amp = float(C.AMP)
    x = D.tone(f0, FS, Q + 1, amp, phase, start=-1)
    assert C.max_line_error(NLD.polynomial(x[1:], C.POLY_F),
                            M.polynomial_model(C.POLY, C.AMP, f0, FS, phase_rad=phase).components, Q) <= TOL
    assert C.max_line_error(D.adaa1_polynomial(x, C.POLY_F),
                            M.adaa1_polynomial_model(C.POLY, C.AMP, f0, FS, phase_rad=phase).components,
                            Q) <= C.adaa_tolerance()


@pytest.mark.parametrize("cp,cm", [(0.5, None), (0.6, 0.3), (0.2, math.inf), (1.5, 1.5)])
def test_e1_clip_device_equals_sampled_model(cp, cm):
    x = D.tone(F0, FS, Q, 1.0, C.PHI)
    m = M.sampled_static_model(M.clip_curve(cp, cm), 1.0, P, Q, FS, "clip", phase_rad=C.PHI)
    assert C.max_line_error(NLD.hard_clip(x, cp, cm), m.components, Q) <= TOL


@pytest.mark.parametrize("rule", C.RULES)
@pytest.mark.parametrize("step", [2.0 ** -3, 2.0 ** -7, 2.0 ** -11])
def test_e1_quantiser_device_equals_sampled_model(rule, step):
    x = D.tone(F0, FS, Q, C.Q_AMP, C.PHI)
    assert NLD.threshold_distance(x, step, rule) >= M.THRESHOLD_GUARD
    m = M.sampled_static_model(M.quantiser_curve(step, rule, C.Q_AMP), C.Q_AMP, P, Q, FS, "q", phase_rad=C.PHI)
    assert C.max_line_error(NLD.quantiser(x, step, rule), m.components, Q) <= TOL
    assert "characteristic" in " ".join(M.quantiser_model(step, rule, C.Q_AMP, F0, FS, 5).notes)


def test_e1_quantiser_closed_form_agrees_where_nothing_folds():
    """Second computation of the staircase lines: with a very coarse 2-level mid-rise quantiser (a square wave of
    height step/2 times sign) the closed form is the square series 4 h / (pi k) on odd k."""
    m = M.quantiser_model(4.0, "mid-rise", 1.0, F(100), FS, 9)
    got = {c.origin: c.amplitude for c in m.components}
    for k in (1, 3, 5, 7, 9):
        assert got[f"harmonic {k}"] == pytest.approx(4 * 2.0 / (math.pi * k) * (-1) ** ((k - 1) // 2), abs=1e-14)
    assert m.truncation["status"] == M.REFERENCE_LIMITED and m.truncation["folded_tail_bound"] is None


# ------------------------------------------------------------------------------------------ E-5 (4), (5), E-6
@pytest.mark.parametrize("f0", [F(5001), F(1997), F(11003)])
def test_e5_adaa1_cubic_third_harmonic_ratio_by_hand(f0):
    """(a^3 + a^2 b + a b^2 + b^3)/4 with a = x[n], b = x[n-1]: the third harmonic of x^3 is multiplied by
    (1 + z + z^2 + z^3)/4 at z = e^{-j w}, i.e. e^{-j 3w/2} cos(w) cos(w/2)."""
    w = 2 * math.pi * float(f0 / FS)
    cubic = [0, 0, 0, 1]
    a3 = {c.origin: c.amplitude for c in M.adaa1_polynomial_model(cubic, C.AMP, f0, FS, phase_rad=C.PHI).components}
    p3 = {c.origin: c.amplitude for c in M.polynomial_model(cubic, C.AMP, f0, FS, phase_rad=C.PHI).components}
    want = cmath.exp(-1.5j * w) * math.cos(w) * math.cos(w / 2)
    assert abs(a3["harmonic 3"] / p3["harmonic 3"] - want) <= 1e-13


def test_e5_adaa1_linear_is_the_two_tap_mean():
    m = M.adaa1_polynomial_model([0, 1], C.AMP, F(5001), FS, phase_rad=C.PHI)
    w = 2 * math.pi * 5001 / 48000
    assert len(m.components) == 1
    assert abs(m.components[0].amplitude - float(C.AMP) * cmath.exp(1j * C.PHI) * (1 + cmath.exp(-1j * w)) / 2) <= 1e-15


@pytest.mark.parametrize("L", C.OS_FACTORS)
def test_e6_residual_alias_is_series_times_filter_response(L):
    h = C.os_taps(L)
    base = {c.origin: c for c in C.poly_model(C.F_NC).components}
    for c in C.os_poly_model(C.F_NC, L).components:
        nu = float(c.frequency / (L * FS))
        H = sum(hj * cmath.exp(-2j * math.pi * nu * j) for j, hj in enumerate(h))
        assert abs(abs(c.amplitude) - abs(base[c.origin].amplitude) * abs(H)) <= 1e-13


# ------------------------------------------------------------------------------------------------------- E-8
def test_e8_plain_components_never_get_the_image_role():
    for name in C.CONVERTERS:
        _, m, fs_out, _ = C.converter(name)
        plain = [folding.component(c.frequency, c.amplitude, c.origin) for c in m.components]
        assert all(A.IMAGE not in p.roles for p in A.plan(plain, fs_out))
        for p in A.plan(m.components, fs_out):
            for c, role in zip(p.contributions, p.roles):
                f = F(c["frequency_hz"])
                stage_c = A.contribution_role(f, fs_out, p.kind)
                assert role == (stage_c if (c["origin"] == "wanted" or stage_c == A.EDGE) else A.IMAGE)


def test_e8_mark_images_on_the_stage_d_wavetable_model():
    th = {1: 1.0 + 0j, 2: 0.3j, 3: -0.2 + 0.1j}
    wm = OM.wavetable_model(th, 64, "linear", F(101, 4099) * FS, FS, images=3)
    before = A.plan(wm.components, FS)
    after = A.plan(M.mark_images(wm.components), FS)
    assert all(A.IMAGE not in p.roles for p in before)
    n_img = 0
    for pb, pa in zip(before, after):
        assert (pb.observed, pb.predicted, pb.contributions) == (pa.observed, pa.predicted, pa.contributions)
        for c, rb, ra in zip(pa.contributions, pb.roles, pa.roles):
            assert ra == (A.IMAGE if (c["origin"].startswith("image") and rb != A.EDGE) else rb)
            n_img += ra == A.IMAGE
    assert n_img == sum(c.origin.startswith("image") for c in wm.components) > 0
    assert all(type(c) is folding.Component for c in wm.components)          # the Stage D model is not modified


# ------------------------------------------------------------------------------------------------------ E-11
def stage_c_plan(components, fs):
    """The Stage C plan algorithm (revision 1 at commit 315c746), re-implemented from its two primitives."""
    fs = folding.rational(fs, "sample rate")
    return [A.PlannedLine(ln.observed, ln.kind, ln.amplitude, ln.contributions,
                          [A.contribution_role(c["frequency_hz"], fs, ln.kind) for c in ln.contributions])
            for ln in folding.lines(components, fs)]


def _stage_cd_models():
    amps = series.saw_series(np.arange(1, 20))
    out = [[folding.component(k * f0, complex(amps[k - 1]), f"harmonic {k}") for k in range(1, 20)]
           for f0 in (F(1997), F(2000), F(48000, 49), F(123457, 100), F(3000))]
    out.append(OM.pm_model(F(17001), F(3203), 5).components)
    out += [OM.band_limited_model(k, F(1997), FS).components for k in ("saw", "square", "triangle")]
    out.append(OM.wavetable_model({1: 1.0 + 0j, 2: 0.3j}, 64, "hold", F(101, 4099) * FS, FS).components)
    return out


def test_e11_plan_of_plain_components_equals_the_stage_c_algorithm():
    for comps in _stage_cd_models():
        assert A.plan(comps, FS) == stage_c_plan(comps, FS)


def test_e11_gated_identification_is_byte_identical(monkeypatch):
    amps = series.saw_series(np.arange(1, 20))
    f0 = F(1997)
    comps = [folding.component(k * f0, complex(amps[k - 1]), f"harmonic {k}") for k in range(1, 20)]
    x, nz = capture(O.additive(f0, FS, 8192, amps), 11)
    new = json.dumps(E.identify(x, FS, comps, probes=[F(9001)], noise=nz), sort_keys=True, default=str)
    monkeypatch.setattr(A, "plan", stage_c_plan)
    old = json.dumps(E.identify(x, FS, comps, probes=[F(9001)], noise=nz), sort_keys=True, default=str)
    assert new == old and A.MODEL_CONSISTENT in new


BASE_SOURCE_SHA256 = {   # function source in analysis/aliasing.py at commit 315c746 (LF line endings)
    "contribution_role": "d167497ad1d4473cca08bf54eb62d0b9e6cb8c0b74fa73fb1d3d5239e420c446",
    "_theta": "667bac876c724f171f7c8e525f95ec7cf70d632cb83741b945b2c9099c6edd2a",
    "_consistency_p": "5434e10e87141ded4c8deabbe9d4fda8f2fbacd2c05014381cf3272e7b4c5375",
    "identify": "28acbee781ea8bb36cf32aa8621beed843666225e68e03eb65fa7ec59da64e88",
    "spectral_error": "57e81a499c91668c76b54e515d84ff79c5dbc9e4e8900995698d11e8b0c3a933",
}


def test_e11_unchanged_functions_have_their_base_source():
    src = (ROOT / "src/dsp_lab/analysis/aliasing.py").read_text(encoding="utf-8").replace("\r\n", "\n")
    got = {n.name: hashlib.sha256(ast.get_source_segment(src, n).encode()).hexdigest()
           for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in BASE_SOURCE_SHA256}
    assert got == BASE_SOURCE_SHA256
    assert (A.METHOD_REVISION, A.CONSISTENCY_ALPHA) == (1, 0.01)
    assert A.STATUSES == ("model_consistent", "model_inconsistent", "collision_unresolved", "not_identifiable",
                          "below_noise_floor", "black_box_anomaly")
    assert E.identify.__module__ == "dsp_lab.runner.aliasing_entry"


def test_e11_gate_revision_1_is_in_force():
    y, m, fs_out, _ = C.converter("linear 3/1")
    x, nz = capture(y, 12)
    assert E.identify(x, fs_out, m.components, noise=nz)["gate"]["revision"] == 1


# ------------------------------------------------------------------------------------- E-12 mutation exposure
def test_m1_polynomial_dc_shift_omitted():
    x = C.poly_device(F0, Q)
    good = C.poly_model(F0).components
    bad = [c for c in good if c.origin != "mean"]
    assert len(bad) == len(good) - 1
    assert C.max_line_error(x, good, Q) <= TOL < 1e-3 < C.max_line_error(x, bad, Q)


def test_m2_drive_phase_ignored():
    x = C.poly_device(F0, Q)
    bad = M.polynomial_model(C.POLY, C.AMP, F0, FS, phase_rad=0.0).components
    assert C.max_line_error(x, bad, Q) > 0.1


def test_m3_clip_asymmetry_ignored():
    x = NLD.hard_clip(D.tone(F0, FS, Q, 1.0, C.PHI), 0.6, 0.3)
    good = M.sampled_static_model(M.clip_curve(0.6, 0.3), 1.0, P, Q, FS, "clip", phase_rad=C.PHI).components
    bad = M.sampled_static_model(M.clip_curve(0.6), 1.0, P, Q, FS, "clip", phase_rad=C.PHI).components
    assert C.max_line_error(x, good, Q) <= TOL < 0.05 < C.max_line_error(x, bad, Q)


def test_m4_quantiser_rule_swapped():
    step = 2.0 ** -7
    x = NLD.quantiser(D.tone(F0, FS, Q, C.Q_AMP, C.PHI), step, "mid-rise")
    good = M.sampled_static_model(M.quantiser_curve(step, "mid-rise", C.Q_AMP), C.Q_AMP, P, Q, FS, "q",
                                  phase_rad=C.PHI).components
    bad = M.sampled_static_model(M.quantiser_curve(step, "mid-tread", C.Q_AMP), C.Q_AMP, P, Q, FS, "q",
                                 phase_rad=C.PHI).components
    assert C.max_line_error(x, good, Q) <= TOL < step / 100 < C.max_line_error(x, bad, Q)


def test_m5_adaa_device_declared_with_the_memoryless_model():
    """The identification says only that the declared model does not explain the levels: no alias claim is made
    from an inconsistent line and nothing is called a defect."""
    x, nz = capture(C.adaa_device(C.F_NC, C.N), 5)
    good = E.identify(x, FS, M.adaa1_polynomial_model(C.POLY, C.AMP, C.F_NC, FS, phase_rad=C.PHI).components, noise=nz)
    bad = E.identify(x, FS, C.poly_model(C.F_NC).components, noise=nz)
    assert A.MODEL_INCONSISTENT not in statuses(good)
    assert statuses(bad).count(A.MODEL_INCONSISTENT) >= 7
    assert bad["aggregates"]["identified_alias_power"] == 0.0
    assert C.no_judgement(bad)


def test_m6_decimation_filter_omitted_from_the_model():
    x, nz = capture(C.os_poly_device(C.F_NC, C.N, 4), 6)
    good = E.identify(x, FS, C.os_poly_model(C.F_NC, 4).components, noise=nz)
    bad = E.identify(x, FS, C.poly_model(C.F_NC).components, noise=nz)
    alias_bad = [ln["status"] for ln in bad["lines"] if ln["role"] == A.ALIAS]
    assert A.MODEL_INCONSISTENT not in statuses(good)
    assert A.MODEL_CONSISTENT not in alias_bad and len(alias_bad) == 3
    assert bad["aggregates"]["identified_alias_power"] == 0.0


def test_m7_decimation_filter_evaluated_at_the_low_rate():
    L = 4
    x = C.os_poly_device(F0, Q, L)
    bad = M.oversampled_model(C.poly_model(F0), 1, C.os_taps(L), FS).components
    assert C.max_line_error(x, C.os_poly_model(F0, L).components, Q) <= TOL
    assert C.max_line_error(x, bad, Q) > 0.1


def test_m8_image_declared_as_a_plain_component():
    y, m, fs_out, _ = C.converter("linear 3/2")
    x, nz = capture(y, 8)
    plain = [folding.component(c.frequency, c.amplitude, c.origin) for c in m.components]
    good, bad = E.identify(x, fs_out, m.components, noise=nz), E.identify(x, fs_out, plain, noise=nz)
    assert good["aggregates"]["identified_alias_power"] == 0.0
    assert M.role_summary(good)["identified_image_power"] > 1e-4
    assert bad["aggregates"]["identified_alias_power"] > 1e-4          # the folded images would be counted as alias
    assert M.role_summary(bad)["identified_image_power"] == 0.0
    assert [ln["role"] for ln in bad["lines"]].count(A.ALIAS) == 2


def test_m9_converter_gain_omitted():
    y, m, fs_out, n_out = C.converter("hold 3/1")
    bad = [type(c)(c.frequency, 3 * c.amplitude, c.origin) for c in m.components]
    assert C.max_line_error(y, m.components, n_out, fs_out) <= TOL
    assert C.max_line_error(y, bad, n_out, fs_out) > 0.3


def test_m10_probe_line_counted_as_image_power():
    y, m, fs_out, n_out = C.converter("linear 3/1")
    spur = 1e-2 * np.cos(2 * np.pi * 9001 / float(fs_out) * np.arange(n_out) + 1.0)
    x, nz = capture(y + spur, 10)
    res = E.identify(x, fs_out, m.components, probes=[F(9001)], noise=nz)
    probe = next(ln for ln in res["lines"] if ln["role"] == A.PROBE)
    assert probe["status"] == A.BLACK_BOX and probe["contributions"] == []
    correct = M.role_summary(res)["identified_image_power"]
    mutant = correct + 0.5 * probe["amplitude"] ** 2                    # a summary that also counted the probe
    pw, bd, cnt = C.role_power(res, m.components, A.IMAGE, fs_out)
    assert cnt == 2 and abs(correct - pw) <= bd < abs(mutant - pw)
    assert "9001" not in json.dumps(M.role_summary(res)["image_lines"])


# ------------------------------------------------------------------------------------------------------ E-13
def _imports(rel: str) -> list[str]:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    mods = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            mods += [n.module or ""] + [f"{n.module}.{a.name}" for a in n.names]
    return mods


def test_e13_separation():
    m = _imports("src/dsp_lab/runner/nonlinear_models.py")
    assert not any(x.startswith("dsp_lab.signals") or x.startswith("dsp_lab.analysis.lines")
                   or x == "dsp_lab.runner.aliasing_entry" or x == "dsp_lab.runner.line_gate" for x in m)
    assert not any(x.startswith("dsp_lab") for x in _imports("src/dsp_lab/signals/nonlinear_devices_stage_e.py"))
    a = _imports("src/dsp_lab/analysis/aliasing.py")
    assert not any(x.startswith("dsp_lab.reference") or x.startswith("dsp_lab.runner") for x in a)
    src = (ROOT / "src/dsp_lab/runner/nonlinear_models.py").read_text(encoding="utf-8")
    used = {n.attr for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Attribute)
            and isinstance(n.value, ast.Name) and n.value.id == "A"}
    assert used <= {"ImageComponent", "IMAGE", "MODEL_CONSISTENT"}      # the type, a role name and a status name
