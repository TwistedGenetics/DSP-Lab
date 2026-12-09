"""M2.5 production increment 1 (docs/M2_5_PRODUCTION_INCREMENT_1.md): dsp_lab.analysis.nonlinear_lines and
dsp_lab.analysis.static_curve against the independent reference library.

Deterministic only: no random number is drawn. References: exact Chebyshev coefficients of polynomials, the closed
form of the clipped cosine with its certified alias bound, the exact staircase form with the Koksma bound, the
direct-sum sampled DFT of dsp_lab.reference.folding, and exact rational folds. Tolerances: pre-registration A1 item 3
(eps_rel = 1e-9, eps_abs = 1e-13 scale [+ 4 alpha_k]), A2 item 3(a), A5 item 3(a). Mutation tests patch the
production source and show that a named check rejects each mutant.
"""
from __future__ import annotations

import ast
import functools
import json
import math
import sys
import types
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config, errors
from dsp_lab.analysis import nonlinear_lines as NL
from dsp_lab.analysis import static_curve as SC
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import folding as RF
from dsp_lab.reference import nonlinear as RN
from dsp_lab.signals import nonlinear as S
from dsp_lab.signals import nonlinear_defects as SD

FS = F(48000)
P1, P2, P3 = (2 ** 14, 37), (2 ** 16, 101), (2 ** 14, 1001)
EPS_REL, EPS_FLOOR = 1e-9, 1e-13
POLY = {"P-c3": [0, 1, 0, -0.2], "P-a3": [0, 1, 0.1, -0.2], "P-q5": [0, 1, 0, F(-1, 3), 0, F(1, 5)],
        "P-a5": [0.01, 1, 0.05, -0.1, 0.02, 0.01]}
CLIPS = {"sym 0.9": (0.9, 0.9), "sym 0.5": (0.5, 0.5), "sym 0.1": (0.1, 0.1), "asym": (0.6, 0.9),
         "one-sided": (0.3, math.inf)}
LEVELS_21 = [10.0 ** (-d / 20.0) for d in range(60, -1, -3)]


@pytest.fixture(autouse=True)
def _cfg():
    with config.use(config.load("8.0.0")):
        yield


def _f0(plan):
    return F(plan[1]) * FS / plan[0]


def _tone(plan, a, phi):
    return S.coherent_tone(plan[0], plan[1], a, phi)


def _cx(o):
    return complex(*o["complex_amplitude"])


def _line_ok(got: complex, ref: complex, scale: float, extra: float = 0.0) -> bool:
    return abs(got - ref) <= EPS_REL * abs(ref) + EPS_FLOOR * scale + extra


def _wrap(a):
    r = math.remainder(a, 2 * math.pi)
    return math.pi if r <= -math.pi else r


def _check_poly(mod, name, a, phi, plan, K=None):
    """A1 on one polynomial capture; returns the list of failing (order, what)."""
    co = [float(v) for v in POLY[name]]
    ref = RN.complex_amplitudes(RN.chebyshev_cosine_coefficients(POLY[name], F(a)), phi)
    K = K or len(co) - 1
    ref = ref + [0j] * (K + 1 - len(ref))
    m = mod.measure_harmonics(S.polynomial(_tone(plan, a, phi), co), FS, _f0(plan), K)
    scale = abs(ref[1])
    bad = []
    for o, c in zip(m.orders, ref):
        if not _line_ok(_cx(o), c, scale):
            bad.append((o["order"], "line"))
        k = o["order"]
        if k >= 1 and abs(c) > 0 and (o["phase_rad"] is None or abs(_wrap(o["phase_rad"] - math.atan2(c.imag, c.real)))
                                      > 2 * (EPS_REL + EPS_FLOOR * scale / abs(c))):
            if abs(c) >= 1e-4 * scale:
                bad.append((k, "phase"))
        meaningful = k >= 1 and abs(c) >= 1e-4 * scale
        if meaningful != (o["phase_status"] == "ok"):
            if not (k >= 1 and abs(abs(c) / scale - 1e-4) < 1e-12):
                bad.append((k, "phase_status"))
        if meaningful and o["phase_status"] == "ok":
            psi = _wrap(math.atan2(c.imag, c.real) - k * math.atan2(ref[1].imag, ref[1].real))
            tol = 2 * (EPS_REL + EPS_FLOOR * scale / abs(c)) + 2 * k * (EPS_REL + EPS_FLOOR)
            if abs(_wrap(o["relative_phase_rad"] - psi)) > tol:
                bad.append((k, "psi"))
    return bad, m, ref


# ------------------------------------------------------------------------------------------------ the plan

def test_harmonic_plan_equals_the_reference_folds_and_groups():
    for (n, c), K in ((P1, 41), (P3, 41), (P2, 41), ((64, 8), 6), ((96, 7), 60)):
        f0 = F(c) * FS / n
        plan = NL.harmonic_plan(f0, FS, n, K)
        assert plan.coherent and len(plan.orders) == K + 1
        groups: dict[F, list[int]] = {}
        for o in plan.orders:
            fa, direction, _ = RF.zone_fold(o.order * f0, FS)
            kind = RF.edge_kind(o.order * f0, FS)
            assert (o.frequency_hz, o.observed_hz, o.kind) == (o.order * f0, fa, kind)
            assert o.conjugated == (kind == "interior" and direction < 0)
            assert abs(o.order * f0 - o.m * FS) == fa
            groups.setdefault(fa, []).append(o.order)
        expect = sorted(tuple(g) for g in groups.values() if len(g) > 1)
        assert sorted(plan.collisions) == expect
        for o in plan.orders:
            in_group = [i for i, g in enumerate(plan.collisions) if o.order in g]
            assert ([o.collision_group] if o.collision_group is not None else []) == in_group
    assert sum(o.conjugated for o in NL.harmonic_plan(_f0(P3), FS, P3[0], 41).orders) > 0      # folding is exercised
    assert NL.harmonic_plan(_f0(P1), FS, P1[0], 41).collisions == ()
    assert NL.harmonic_plan(F(6000), FS, 64, 6).collisions == ((2, 6), (3, 5))


def test_harmonic_plan_errors_on_both_sides_of_each_boundary():
    assert NL.harmonic_plan(F(6000), FS, 64, 6).max_order == 6
    with pytest.raises(MeasurementError) as e:                 # order 7 folds onto order 1
        NL.harmonic_plan(F(6000), FS, 64, 7)
    assert e.value.code == NL.NONLINEAR_PLAN_INFEASIBLE == "NONLINEAR_PLAN_INFEASIBLE"
    with pytest.raises(MeasurementError) as e:
        NL.harmonic_plan(F(1000), FS, 1000, 3)
    assert e.value.code == NL.NONLINEAR_PLAN_INFEASIBLE
    assert NL.harmonic_plan(F(1000), FS, 1000, 3, require_coherent=False).coherent is False
    assert NL.harmonic_plan(F(1000), FS, 960, 3).coherent is True
    for args in ((1000.0, FS, 960, 3), (F(1000), 48000.0, 960, 3), (F(1000), FS, 960, 0), (F(1000), FS, 0, 3),
                 (F(0), FS, 960, 3), (F(1000), FS, 960, True), (F(1000), -FS, 960, 3)):
        with pytest.raises(MeasurementError) as e:
            NL.harmonic_plan(*args)
        assert e.value.code == errors.BAD_ARGUMENT


# ---------------------------------------------------------------------------------------- A1: polynomials

def test_a1_polynomial_lines_and_phases_against_exact_chebyshev_coefficients():
    lines = 0
    for name in POLY:
        for a in (0.1, 0.3, 0.6, 0.9):
            for phi in (0.0, 1.3):
                bad, m, _ = _check_poly(NL, name, a, phi, P1)
                assert bad == [], (name, a, phi, bad)
                assert m.fundamental_detected and m.status == "ok"
                lines += len(m.orders)
    bad, m, _ = _check_poly(NL, "P-a5", 0.9, 1.3, P2)          # the long plan once
    assert bad == []
    bad, m, _ = _check_poly(NL, "P-c3", 0.6, 1.3, P1, K=7)     # orders above the degree: nothing there
    assert bad == [] and [o["status"] for o in m.orders[4:]] == ["below_noise_floor"] * 4
    assert lines == 2 * 4 * 2 * 4 + 2 * 4 * 2 * 6


def test_a1_phase_threshold_boundary_and_argument():
    f0, n = _f0(P1), P1[0]
    for ratio, status in ((1.01e-4, "ok"), (0.99e-4, "phase_not_meaningful")):
        x = RF.sampled([(f0, 0.5 * np.exp(0.7j)), (2 * f0, 0.5 * ratio * np.exp(0.2j))], FS, n)
        m = NL.measure_harmonics(x, FS, f0, 2)
        assert m.orders[2]["phase_status"] == status
        assert (m.orders[2]["relative_phase_rad"] is None) == (status != "ok")
        assert m.orders[2]["status"] == "ok" and _line_ok(_cx(m.orders[2]), 0.5 * ratio * np.exp(0.2j), 0.5)
        if status == "ok":
            assert abs(m.orders[2]["relative_phase_rad"] - _wrap(0.2 - 1.4)) < 1e-8
        assert NL.measure_harmonics(x, FS, f0, 2, phase_threshold=1e-6).orders[2]["phase_status"] == "ok"
    assert m.orders[0]["phase_status"] == "phase_not_meaningful" and m.orders[1]["relative_phase_rad"] == 0.0


def test_a1_fixture_without_a_fundamental_r2_2b():
    f0, n = _f0(P1), P1[0]
    for deg in (3, 5):
        t = RN.chebyshev_t_power_coefficients(deg)
        y = S.polynomial(_tone(P1, 1.0, 1.3), t)
        with pytest.raises(MeasurementError) as e:
            NL.measure_harmonics(y, FS, f0, deg)
        assert e.value.code == errors.NO_FUNDAMENTAL
        m = NL.measure_harmonics(y, FS, f0, deg, require_fundamental=False)
        ref = RN.complex_amplitudes(RN.chebyshev_cosine_coefficients(t, 1), 1.3)
        assert abs(ref[deg]) == pytest.approx(1.0) and ref[1] == 0
        assert all(_line_ok(_cx(o), c, 1.0) for o, c in zip(m.orders, ref))
        assert not m.fundamental_detected
        assert {o["phase_status"] for o in m.orders[1:]} == {"phase_undefined_no_fundamental"}
        assert all(o["relative_phase_rad"] is None for o in m.orders)
        th = NL.thd(m)
        assert (th["status"], th["reason"], th["thd_ratio"]) == ("withheld", "no_fundamental", None)
        # the other side: at A = 1/2 the fundamental exists
        m2 = NL.measure_harmonics(S.polynomial(_tone(P1, 0.5, 1.3), t), FS, f0, deg)
        ref2 = RN.complex_amplitudes(RN.chebyshev_cosine_coefficients(t, F(1, 2)), 1.3)
        assert m2.fundamental_detected and all(_line_ok(_cx(o), c, abs(ref2[1])) for o, c in zip(m2.orders, ref2))


# ----------------------------------------------------------------------------------- A1: clips and folds

def _check_sampled(mod, y, plan, K):
    """Implementation-level check (R2-2(n)(2)): every order against the direct-sum DFT of the same samples."""
    f0 = _f0(plan)
    m = mod.measure_harmonics(y, FS, f0, K)
    scale = abs(RF.dft_line(y, RF.zone_fold(f0, FS)[0], FS))
    bad = []
    for o in m.orders:
        fa, direction, _ = RF.zone_fold(o["order"] * f0, FS)
        d = RF.dft_line(y, fa, FS)
        d = d.conjugate() if direction < 0 else d
        if not _line_ok(_cx(o), d, scale):
            bad.append(o["order"])
    return bad, m


def test_a1_hard_clip_against_the_direct_sum_dft_and_the_closed_form():
    K = 41
    for name, (cp, cm) in CLIPS.items():
        for plan in (P1, P3):
            for phi in (0.0, 1.3):
                y = S.hard_clip(_tone(plan, 1.0, phi), cp, cm)
                bad, m = _check_sampled(NL, y, plan, K)
                assert bad == [], (name, plan, phi, bad)
                if plan is P3:
                    continue
                # model level: closed form + certified alias bound of the sampled infinite series (no order folds)
                b = RN.clip_cosine_coefficients(1.0, cp, cm, K)
                V = RN.clip_derivative_variation(1.0, cp, cm)
                for o in m.orders:
                    k = o["order"]
                    alpha = RN.kink_trapezoid_error_bound(V, plan[0], k)
                    got = (_cx(o) * np.exp(-1j * k * phi)).real
                    assert abs(got - b[k]) <= EPS_REL * abs(b[k]) + EPS_FLOOR * abs(b[1]) + 4 * alpha, (name, k)
    folded = NL.measure_harmonics(S.hard_clip(_tone(P3, 1.0, 1.3), 0.5), FS, _f0(P3), K)
    assert sum(o["conjugated"] for o in folded.orders) >= 10
    text = json.dumps(folded.to_dict())
    assert "defect" not in text and "alias" not in text          # a fold is a plan fact, never a label on a line


def test_a1_collisions_nyquist_and_dc_are_reported_without_attribution():
    f0, n, K = F(6000), 64, 6
    c = [0.05, 0.8 * np.exp(0.4j), 0.2 * np.exp(1.0j), 0.1 * np.exp(-0.5j), 0.07 * np.exp(0.9j),
         0.03 * np.exp(2.0j), 0.02 * np.exp(-1.0j)]
    x = RF.sampled([(k * f0, ck) for k, ck in enumerate(c)], FS, n)
    m = NL.measure_harmonics(x, FS, f0, K)
    assert _line_ok(_cx(m.orders[0]), c[0], 0.8) and m.orders[0]["signed_value"] == pytest.approx(0.05, abs=1e-13)
    assert _line_ok(_cx(m.orders[1]), c[1], 0.8) and m.orders[1]["status"] == "ok"
    for k, group in ((2, [2, 6]), (6, [2, 6]), (3, [3, 5]), (5, [3, 5])):
        o = m.orders[k]
        assert o["status"] == "collision_unresolved" and o["contributors"] == group
        assert o["attributed_orders"] == []
        for key in ("complex_amplitude", "amplitude", "phase_rad", "relative_phase_rad", "peak_amplitude_bounds"):
            assert key in o and o[key] is None
        assert o["peak_amplitude_bounds_status"] == "withheld" and o["peak_amplitude_bounds_reason"]
    # the observed line is the coherent sum (order 5 and 6 fold with conjugation)
    assert m.orders[3]["observed_line"]["amplitude"] == pytest.approx(abs(c[3] + c[5].conjugate()), abs=1e-12)
    assert m.orders[2]["observed_line"]["amplitude"] == pytest.approx(abs(c[2] + c[6].conjugate()), abs=1e-12)
    o4 = m.orders[4]
    assert (o4["kind"], o4["status"]) == ("nyquist", "not_identifiable")
    assert o4["signed_value"] == pytest.approx(c[4].real, abs=1e-12) and o4["amplitude"] is None
    th = NL.thd(m)
    assert th["status"] == "withheld" and th["reason"] == "orders_not_available" and th["thd_ratio"] is None
    assert [w["order"] for w in th["withheld_orders"]] == [2, 3, 4, 5, 6]
    assert th["full_order_thd"]["status"] == "withheld"
    assert NL.thd(m, 1)["status"] == "ok" and NL.thd(m, 1)["thd_ratio"] == 0.0
    with pytest.raises(MeasurementError) as e:
        NL.measure_harmonics(x, FS, f0, 7)
    assert e.value.code == NL.NONLINEAR_PLAN_INFEASIBLE


# -------------------------------------------------------------------------------------- A1: quantisers

def _exact_rule(x: float, step: F, rule: str) -> F:
    q = F(x) / step
    return step * math.floor(q + F(1, 2)) if rule == "mid-tread" else step * (math.floor(q) + F(1, 2))


def test_quantiser_sample_level_rule_check_distinguishes_mid_rise_from_mid_tread_r3_1():
    step, a, phi = F(1, 128), 0.9, 1.3
    for plan in (P1, P3):
        x = _tone(plan, a, phi)
        out = {}
        for rule in S.QUANTISER_RULES:
            assert S.threshold_distance(x, float(step), rule) >= 1e-9              # R2-2(n)
            y = out[rule] = S.quantiser(x, float(step), rule)
            other = [r for r in S.QUANTISER_RULES if r != rule][0]
            own = [F(float(v)) == _exact_rule(float(u), step, rule) for u, v in zip(x, y)]
            cross = [F(float(v)) == _exact_rule(float(u), step, other) for u, v in zip(x, y)]
            assert all(own) and not any(cross)
        # the rules differ at sample level: mid-tread outputs are integer multiples of the step, mid-rise never
        assert np.all(np.mod(out["mid-tread"] / float(step), 1.0) == 0.0)
        assert np.all(np.mod(out["mid-rise"] / float(step), 1.0) == 0.5)
    assert S.quantiser_mid_tread(np.array([0.0, 0.0039, 0.004, -0.004]), 1 / 128).tolist() == [0, 0, 1 / 128, -1 / 128]
    assert S.quantiser_mid_rise(np.array([0.0, -1e-12]), 1 / 128).tolist() == [1 / 256, -1 / 256]
    assert S.threshold_distance(np.array([0.0]), 1 / 128, "mid-rise") == 0.0
    assert S.threshold_distance(np.array([0.0]), 1 / 128, "mid-tread") == pytest.approx(1 / 256)


def test_a1_quantiser_lines_against_the_direct_sum_dft_and_the_staircase_form():
    K, step, a, phi = 25, 1.0 / 128, 0.9, 1.3
    measured = {}
    for rule in S.QUANTISER_RULES:
        for plan in (P1, P3):
            y = S.quantiser(_tone(plan, a, phi), step, rule)
            bad, m = _check_sampled(NL, y, plan, K)
            assert bad == [], (rule, plan, bad)
            if plan is P3:
                continue
            measured[rule] = m
            thr, lev = RN.uniform_quantiser_staircase(step, a, rule)
            b = RN.staircase_cosine_coefficients(thr, lev, a, K)
            V, sup = RN.staircase_variation(thr, lev, a), max(abs(v) for v in lev)
            offset = (phi * plan[0] / (2 * math.pi)) % 1.0
            for o in m.orders:
                k = o["order"]
                alpha = RN.bounded_variation_trapezoid_error_bound(V, sup, plan[0], k, offset)
                assert abs((_cx(o) * np.exp(-1j * k * phi)).real - b[k]) <= 1e-13 * abs(b[1]) + 4 * alpha
            assert "defect" not in json.dumps(m.to_dict())
    # bit reduction is reported in full: both characteristics have measured harmonics and an ordinary THD record
    for rule, m in measured.items():
        th = NL.thd(m)
        y = S.quantiser(_tone(P1, a, phi), step, rule)
        amps = [abs(RF.dft_line(y, k * _f0(P1), FS)) for k in range(1, K + 1)]
        direct = math.sqrt(math.fsum(v * v for v in amps[1:])) / amps[0]
        assert th["status"] == "ok" and th["full_order_thd"]["status"] == "estimate"
        assert direct > 0 and th["thd_ratio"] == pytest.approx(direct, rel=1e-9)


# ------------------------------------------------------------------------------------------------- A2: THD

def _check_thd(mod, name="P-a5", a=0.9, phi=1.3):
    co = [float(v) for v in POLY[name]]
    m = mod.measure_harmonics(S.polynomial(_tone(P1, a, phi), co), FS, _f0(P1), len(co) - 1)
    b = RN.chebyshev_cosine_coefficients(POLY[name], F(a))
    out = []
    for K in range(2, len(co)):
        th = mod.thd(m, K)
        ref = RN.harmonic_thd(b, K)
        # 1e-9 relative (A2 item 3(a)); the absolute term is the A1 line floor 1e-13 |c_1| of the K - 1 orders
        out.append(abs(th["thd_ratio"] - ref) <= 1e-9 * ref + 1e-13 * math.sqrt(K - 1)
                   and th["orders_used"] == list(range(2, K + 1)) and th["dc_excluded"] and th["status"] == "ok"
                   and (ref == 0 or th["thd_db"] == pytest.approx(20 * math.log10(ref), abs=1e-7)))
    full = mod.thd(m)["full_order_thd"]
    return all(out), full, m


def test_a2_limited_order_thd_against_the_reference_and_the_estimate_status():
    for name in POLY:
        for a in (0.1, 0.9):
            ok, full, m = _check_thd(NL, name, a)
            assert ok, (name, a)
            assert full["status"] == "estimate" and full["tail_indicator"]["orders"] == [len(POLY[name]) - 2,
                                                                                       len(POLY[name]) - 1]
            assert NL.thd(m)["u_thd_ratio"] >= 0.0
    for bad in (0, 99, 2.0, True):
        with pytest.raises(MeasurementError) as e:
            NL.thd(m, bad)
        assert e.value.code == errors.BAD_ARGUMENT
    with pytest.raises(MeasurementError) as e:
        NL.thd({"orders": []})
    assert e.value.code == errors.BAD_ARGUMENT


def test_thd_uncertainty_is_the_delta_method_of_the_lines_covariance():
    """Finite-difference gradient of THD over the lines.py coefficients, with the same covariance."""
    f0, n = _f0(P1), P1[0]
    idx = np.arange(n)
    ripple = 1e-3 * np.cos(2 * np.pi * ((5003 * idx) % n) / n + 0.3)          # deterministic unmodelled content
    y = S.polynomial(_tone(P1, 0.9, 1.3), POLY["P-a5"]) + ripple
    m = NL.measure_harmonics(y, FS, f0, 5)
    th = NL.thd(m)
    theta, cov = m.lines_measurement.theta, m.lines_measurement.covariance

    def value(t):
        amp = {k: math.hypot(t[m.columns[k][0]], t[m.columns[k][1]]) for k in range(1, 6)}
        return math.sqrt(sum(amp[k] ** 2 for k in range(2, 6))) / amp[1]

    g = np.array([(value(theta + h) - value(theta - h)) / 2e-7 for h in 1e-7 * np.eye(theta.size)])
    assert th["u_thd_ratio"] > 0 and th["u_thd_ratio"] == pytest.approx(math.sqrt(g @ cov @ g), rel=1e-5)
    o = m.orders[3]
    assert o["u_relative_phase_rad"] > 0 and o["u_amplitude"] > 0


# ------------------------------------------------------------------------------- threshold rule (R3-2)

def test_claim_threshold_default_is_the_registered_rule_and_the_additive_rule_is_an_option():
    # Pre-registration Revision 4 (R4-2) adopted the additive rule as the default; the earlier rule is requested
    # by name here (the name of this test is kept). Its formula and values are unchanged.
    assert NL.claim_threshold(2e-6, 1e-7, 40)["rule"] == "additive_union"
    r = NL.claim_threshold(2e-6, 1e-7, 40, rule="floor_plus_margin")
    assert r["rule"] == "floor_plus_margin" and r["rule_status"].startswith("superseded")
    assert r["threshold"] == pytest.approx(2e-6 * 10 ** (6 / 20), rel=1e-12) and r["margin_db"] == 6.0
    assert NL.claim_threshold(2e-6, 1e-7, 40, rule="floor_plus_margin", margin_db=12.0)["threshold"] == \
        pytest.approx(2e-6 * 10 ** 0.6)
    p = NL.claim_threshold(2e-6, 1e-7, 40, rule="additive_union")
    assert p["rule_status"].startswith("adopted")
    assert p["threshold"] == pytest.approx(2e-6 + 1e-7 * math.sqrt(2 * math.log(40 / 1e-3)), rel=1e-12)
    assert round(p["sigma_factor"], 2) == 4.60                                   # the R3-2 figure for M = 40
    assert NL.claim_threshold(0.0, 1.0, 40, rule="additive_union", alpha_capture=0.01)["sigma_factor"] == \
        pytest.approx(math.sqrt(2 * math.log(4000)))
    for args, kw in (((1.0, 1.0, 40), {"rule": "six_db"}), ((-1.0, 1.0, 40), {}), ((1.0, math.nan, 40), {}),
                     ((1.0, 1.0, 0), {}), ((1.0, 1.0, 40), {"rule": "additive_union", "alpha_capture": 2.0}),
                     ((1.0, 1.0, 40), {"rule": "floor_plus_margin", "margin_db": -1.0})):
        with pytest.raises(MeasurementError) as e:
            NL.claim_threshold(*args, **kw)
        assert e.value.code == errors.BAD_ARGUMENT


# ------------------------------------------------------------------------------------ A5: static curve

def _sweep(sc, g, K, levels, phi=1.3, plan=P1, **kw):
    caps = [sc.LevelCapture(a, g(_tone(plan, a, phi))) for a in levels]
    return sc.level_sweep(caps, FS, _f0(plan), K, **kw)


@functools.lru_cache(maxsize=None)
def _cached_sweep(name):
    with config.use(config.load("8.0.0")):
        if name == "P-c3":
            return _sweep(SC, lambda x: S.polynomial(x, POLY["P-c3"]), 3, LEVELS_21)
        if name == "clip":
            return _sweep(SC, lambda x: S.hard_clip(x, 0.5), 41, LEVELS_21)
    raise KeyError(name)


def _clip_truncation_bound(a, c, K):
    V = RN.clip_derivative_variation(a, c, c)
    last = 20000
    return math.fsum(RN.coefficient_decay_bound(V, k, "kink") for k in range(K + 1, last + 1)) + V / (math.pi * last)


def test_a5_static_curve_of_a_polynomial_and_of_a_hard_clip():
    # polynomial: K >= degree, truncation bound 0
    sw = _cached_sweep("P-c3")
    mem = SC.memory_tests(sw, truncation_bound=0.0)
    assert mem.status == "memory_not_detected" and mem.phase["phases_tested"] > 0 and mem.level["pairs_tested"] == 20
    for level in (None, 5, 0):
        cv = SC.static_curve(sw, mem, level=level)
        x, g = np.array(cv.x), np.array(cv.g)
        true = x - 0.2 * x ** 3
        assert cv.status == "ok" and len(x) == 257 and x[-1] == pytest.approx(0.95 * cv.input_peak)
        assert np.max(np.abs(g - true)) <= 1e-9 * np.max(np.abs(true))
        b = RN.chebyshev_cosine_coefficients(POLY["P-c3"], F(cv.input_peak))
        assert np.allclose(cv.coefficients, [float(v) for v in b], rtol=1e-9, atol=1e-13 * cv.input_peak)
        assert cv.truncation["status"] == "not_bounded" and cv.to_dict()["polarity"]
    # hard clip c = 0.5 at K = 41: the certified truncation bound of the reference
    sw = _cached_sweep("clip")
    T = _clip_truncation_bound(1.0, 0.5, 41)
    assert 0.02 < T < 0.04
    mem = SC.memory_tests(sw, truncation_bound=T)
    assert mem.status == "memory_not_detected"
    cv = SC.static_curve(sw, mem)
    x, g = np.array(cv.x), np.array(cv.g)
    true = np.clip(x, -0.5, 0.5)
    err = np.max(np.abs(g - true))
    assert cv.input_peak == 1.0 and 1e-4 < err <= T + 1e-9 * 0.5
    json.dumps(cv.to_dict()), json.dumps(mem.to_dict())


def test_memory_tests_on_both_sides_and_the_curve_is_withheld_not_absent():
    f0, n, K, phi = _f0(P1), P1[0], 3, 1.3
    levels = [0.2, 0.4, 0.6, 0.8]
    w = 2 * math.pi * float(f0 / FS)

    def capture(a, response):
        b = RN.chebyshev_cosine_coefficients(POLY["P-a3"], F(a))
        c = RN.complex_amplitudes(b, phi)
        return SC.LevelCapture(a, RF.sampled([(k * f0, c[k] * response(k)) for k in range(K + 1)], FS, n))

    def one_pole(k):                    # Hammerstein: the polynomial, then y[n] = 0.1 x[n] + 0.9 y[n-1]
        return 0.1 / (1 - 0.9 * np.exp(-1j * k * w))

    def zero_phase_fir(k):              # the polynomial, then [1/4, 1/2, 1/4] with its delay removed
        return math.cos(k * w / 2) ** 2

    cases = {"memoryless": (lambda k: 1.0, "memory_not_detected", "memory_not_detected", "memory_not_detected"),
             "hammerstein": (one_pole, "memory_detected", "memory_detected", None),
             "linear-phase": (zero_phase_fir, "memory_detected", "memory_not_detected", "memory_detected")}
    for name, (response, overall, phase, level) in cases.items():
        sw = SC.level_sweep([capture(a, response) for a in levels], FS, f0, K)
        mem = SC.memory_tests(sw, truncation_bound=0.0)
        assert (mem.status, mem.phase["status"]) == (overall, phase), name
        if level:
            assert mem.level["status"] == level
        cv = SC.static_curve(sw, mem)
        if overall == "memory_not_detected":
            assert cv.status == "ok" and cv.reason is None
            continue
        d = cv.to_dict()
        assert (cv.status, cv.reason) == ("withheld", "memory_detected") and d["memory_reason"]
        for key in ("x", "g", "u_g", "coefficients", "truncation", "input_peak"):
            assert key in d and d[key] is None                  # withheld is never absent
    # no truncation bound declared: the level test is not made, so nothing is concluded and the curve is withheld
    sw = _cached_sweep("P-c3")
    mem = SC.memory_tests(sw)
    assert mem.status == "memory_not_tested" and mem.level["status"] == "memory_not_tested" and mem.reason
    assert mem.phase["status"] == "memory_not_detected"
    cv = SC.static_curve(sw, mem)
    assert (cv.status, cv.reason, cv.g) == ("withheld", "memory_not_tested", None)
    # a linear gain has no harmonic phase to test: 'memory_not_tested', never 'memoryless'
    lin = _sweep(SC, lambda x: 0.7 * x, 3, levels)
    mem = SC.memory_tests(lin, truncation_bound=0.0)
    assert mem.status == "memory_not_tested" and mem.phase["phases_tested"] == 0
    assert "memoryless" not in {mem.status, mem.phase["status"], mem.level["status"]}
    # a declared alias floor is the other side of the phase boundary for the Hammerstein capture
    sw = SC.level_sweep([capture(a, one_pole) for a in levels], FS, f0, K)
    assert SC.memory_tests(sw, truncation_bound=0.0, alias_floor_rad=math.pi).phase["status"] == "memory_not_detected"


def _fc_reference(xs, ys):
    """Independent Fritsch-Carlson slopes (NumPy formulation written for this test)."""
    x, y = np.asarray(xs, float), np.asarray(ys, float)
    d = np.diff(y) / np.diff(x)
    m = np.empty(len(x))
    m[0], m[-1] = d[0], d[-1]
    m[1:-1] = np.where(d[:-1] * d[1:] > 0, (d[:-1] + d[1:]) / 2, 0.0)
    for i in range(len(d)):
        if d[i] == 0:
            m[i] = m[i + 1] = 0.0
        else:
            r = math.hypot(m[i] / d[i], m[i + 1] / d[i])
            if r > 3:
                m[i], m[i + 1] = 3 * m[i] / r, 3 * m[i + 1] / r
    return m


def _one_db_reference(levels, gains, target=1.0):
    xs = [20 * math.log10(a) for a in levels]
    ys = [20 * math.log10(g / gains[0]) for g in gains]
    m = _fc_reference(xs, ys)
    i = next(j for j in range(1, len(ys)) if ys[j] <= -target) - 1
    h = xs[i + 1] - xs[i]

    def p(x):
        t = (x - xs[i]) / h
        h00, h10 = (1 + 2 * t) * (1 - t) ** 2, t * (1 - t) ** 2
        h01, h11 = t * t * (3 - 2 * t), t * t * (t - 1)
        return h00 * ys[i] + h10 * h * m[i] + h01 * ys[i + 1] + h11 * h * m[i + 1] + target

    lo, hi = xs[i], xs[i + 1]
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if p(mid) > 0 else (lo, mid)
    return 0.5 * (lo + hi), ys


def test_a5_compression_gain_dc_shift_and_one_db_point():
    # the sampled clip carries its folded orders by construction, so its binding reference is the direct-sum DFT of
    # the same samples (R2-2(n)(2)); the closed form agrees with it within the certified alias bound alpha_1
    f0 = _f0(P1)
    sampled = [abs(RF.dft_line(S.hard_clip(_tone(P1, a, 1.3), 0.5), f0, FS)) / a for a in LEVELS_21]
    for a, g in zip(LEVELS_21, sampled):
        alpha = RN.kink_trapezoid_error_bound(RN.clip_derivative_variation(a, 0.5, 0.5), P1[0], 1)
        assert abs(g * a - RN.clip_cosine_coefficients(a, 0.5, 0.5, 1)[1]) <= 1e-13 * a + alpha
    refs = {"P-c3": [float(RN.chebyshev_cosine_coefficients(POLY["P-c3"], F(a))[1]) / a for a in LEVELS_21],
            "clip": sampled}
    for name, gains in refs.items():
        cp = SC.compression(_cached_sweep(name))
        point, ys = _one_db_reference(LEVELS_21, gains)
        assert cp.status == "ok" and len(cp.levels) == 21
        for row, g, y, a in zip(cp.levels, gains, ys, LEVELS_21):
            assert row["gain"] == pytest.approx(g, rel=1e-9) and row["gain_db"] == pytest.approx(y, abs=1e-8)
            assert row["level_db"] == pytest.approx(20 * math.log10(a), abs=1e-12)
            assert abs(row["dc_shift"]) <= 1e-13 and row["gain_db_interval"]["low"] <= row["gain_db"]
        got = cp.compression_point
        assert got["input_level_db"] == pytest.approx(point, abs=1e-8)
        assert got["input_peak"] == pytest.approx(10 ** (point / 20), rel=1e-9)
        assert got["interval"] is None and got["interval_status"] == "withheld" and got["interval_reason"]
        json.dumps(cp.to_dict())
    assert SC.compression(_cached_sweep("P-c3"), compression_db=0.5).compression_point["input_level_db"] < \
        SC.compression(_cached_sweep("P-c3")).compression_point["input_level_db"]
    # exact root of the reference curve, reported apart (interpolation error of the 3 dB grid, not a tolerance)
    exact = 20 * math.log10(math.sqrt((1 - 10 ** (-1 / 20)) / 0.15))
    lo, hi = SC.compression(_cached_sweep("P-c3")).compression_point["bracket_level_db"]
    assert lo < exact < hi          # measured interpolation error: 0.184 dB in the last 3 dB step (Status section)
    levels = [0.1, 0.2, 0.4, 0.8]
    # DC shift against level: P-a3 has b_0(A) = 0.05 A^2
    cp = SC.compression(_sweep(SC, lambda x: S.polynomial(x, POLY["P-a3"]), 3, levels))
    for row in cp.levels:
        assert row["dc_shift"] == pytest.approx(0.05 * (row["input_peak"] ** 2 - 0.01), abs=1e-13)
    # a linear gain never compresses; an expanding curve never reaches -1 dB; expansion then compression is
    # reported as non-monotonic level dependence, with no point
    assert SC.compression(_sweep(SC, lambda x: 0.7 * x, 2, levels)).status == "not_reached"
    cp = SC.compression(_sweep(SC, lambda x: S.polynomial(x, [0, 1, 0, 0.5]), 3, levels))
    assert cp.status == "not_reached" and cp.levels[-1]["gain_db"] > 1.0 and cp.compression_point is None
    cp = SC.compression(_sweep(SC, lambda x: S.polynomial(x, [0, 1, 0, 0.5, 0, -0.6]), 5, LEVELS_21))
    assert cp.status == "level_dependence_non_monotonic" and cp.compression_point is None and cp.to_dict()["reason"]


def test_level_sweep_keeps_excluded_levels_with_their_code_and_its_error_paths():
    n = P1[0]
    good = [SC.LevelCapture(a, S.polynomial(_tone(P1, a, 0.3), POLY["P-c3"])) for a in (0.8, 0.2, 0.4)]
    bad = [SC.LevelCapture(0.1, np.full(n, np.nan)), SC.LevelCapture(0.05, np.zeros((2, n))),
           SC.LevelCapture(0.9, np.zeros(n)), SC.LevelCapture(0.3, np.ones(32))]
    sw = SC.level_sweep(good + bad, FS, _f0(P1), 3)
    assert [lv.input_peak for lv in sw.levels] == [0.05, 0.1, 0.2, 0.3, 0.4, 0.8, 0.9]
    assert [lv.valid for lv in sw.levels] == [False, False, True, False, True, True, False]
    codes = {lv.input_peak: lv.error["code"] for lv in sw.levels if not lv.valid}
    assert codes[0.1] == errors.NON_FINITE and codes[0.05] == errors.BAD_SHAPE and codes[0.9] == errors.NO_FUNDAMENTAL
    assert codes[0.3] in (errors.TOO_SHORT, NL.NONLINEAR_PLAN_INFEASIBLE)
    assert len(sw.to_dict()["excluded"]) == 4 and sw.levels[2].level_db == pytest.approx(20 * math.log10(0.2))
    assert SC.level_sweep(good, FS, _f0(P1), 3, full_scale=2.0).levels[0].level_db == pytest.approx(-20.0)
    with pytest.raises(MeasurementError) as e:
        SC.level_sweep(good[:2] + bad, FS, _f0(P1), 3)
    assert e.value.code == SC.LEVEL_SWEEP_INSUFFICIENT == "LEVEL_SWEEP_INSUFFICIENT" and e.value.details["valid"] == 2
    assert len(SC.level_sweep(good[:2], FS, _f0(P1), 3, min_level_steps=2).valid_levels) == 2
    for caps, kw in ((good + [good[0]], {}), ([SC.LevelCapture(-1.0, good[0].x)], {}), ([(0.5, good[0].x)], {}),
                     (good, {"full_scale": 0.0}), (good, {"min_level_steps": 0})):
        with pytest.raises(MeasurementError) as e:
            SC.level_sweep(caps, FS, _f0(P1), 3, **kw)
        assert e.value.code == errors.BAD_ARGUMENT
    with pytest.raises(MeasurementError) as e:
        SC.level_sweep(good, 48000.0, _f0(P1), 3)
    assert e.value.code == errors.BAD_ARGUMENT
    mem = SC.memory_tests(sw, truncation_bound=0.0)
    for call in (lambda: SC.static_curve(sw, mem, x_fraction=1.5), lambda: SC.static_curve(sw, mem, points=1),
                 lambda: SC.static_curve(sw, mem, level=9), lambda: SC.static_curve(sw, None),
                 lambda: SC.memory_tests(sw, truncation_bound=-1.0), lambda: SC.memory_tests(sw, phase_alpha=0.0),
                 lambda: SC.memory_tests(None), lambda: SC.compression(sw, compression_db=0.0),
                 lambda: SC.compression(None)):
        with pytest.raises(MeasurementError) as e:
            call()
        assert e.value.code == errors.BAD_ARGUMENT


def test_measure_harmonics_error_paths():
    f0, n = _f0(P1), P1[0]
    y = S.polynomial(_tone(P1, 0.5, 0.2), POLY["P-c3"])
    cases = [((np.full(n, np.inf), FS, f0, 3), {}, errors.NON_FINITE),
             ((np.zeros((2, n)), FS, f0, 3), {}, errors.BAD_SHAPE),
             ((y[:32], FS, F(1500), 3), {}, errors.TOO_SHORT),
             ((y, FS, float(f0), 3), {}, errors.BAD_ARGUMENT),
             ((y, FS, f0, 0), {}, errors.BAD_ARGUMENT),
             ((y, FS, f0, 3), {"phase_threshold": 0.0}, errors.BAD_ARGUMENT),
             ((y, FS, f0, 3), {"weighting": "kaiser"}, errors.BAD_ARGUMENT),
             ((y[:-1], FS, f0, 3), {}, NL.NONLINEAR_PLAN_INFEASIBLE),
             ((np.zeros(n), FS, f0, 3), {}, errors.NO_FUNDAMENTAL),
             ((RF.sampled([(2 * f0, 0.5)], FS, n), FS, f0, 3), {}, errors.NO_FUNDAMENTAL)]
    for args, kw, code in cases:
        with pytest.raises(MeasurementError) as e:
            NL.measure_harmonics(*args, **kw)
        assert e.value.code == code, (code, e.value.code)
    # a non-coherent capture is measured when asked for, with the configured (Hann) weighting
    m = NL.measure_harmonics(y[:-1], FS, f0, 3, require_coherent=False)
    assert not m.plan.coherent and m.settings["weighting"] == "hann"
    b = RN.chebyshev_cosine_coefficients(POLY["P-c3"], F(1, 2))
    assert m.orders[3]["amplitude"] == pytest.approx(abs(float(b[3])), rel=1e-9)
    assert NL.measure_harmonics(y, FS, f0, 3).settings["weighting"] == "rectangular"


# ------------------------------------------------------------------------- fixtures and heritage policy

def test_fixture_specs_and_separation_of_characteristic_and_defect_fixtures():
    assert set(S.SPEC) == {"coherent_tone", "polynomial", "hard_clip", "quantiser_mid_tread", "quantiser_mid_rise"}
    for name, spec in S.SPEC.items():
        assert set(spec) == {"equation", "arithmetic", "harmonics", "class"} and spec["class"] == "characteristic"
        assert callable(getattr(S, name))
    assert all(spec["class"] == "defect" and spec["declared"] for spec in SD.SPEC.values())
    assert not set(S.SPEC) & set(SD.SPEC) and all(callable(getattr(SD, k)) for k in SD.SPEC)
    plan = S.coherent_tone_plan(FS, *P3)
    assert plan["f0_hz"] == _f0(P3) and plan["coprime"] and S.coherent_tone_plan(FS, 64, 8)["coprime"] is False
    x = np.array([-2.0, -0.7, 0.0, 0.4, 2.0])
    assert S.hard_clip(x, 0.5).tolist() == [-0.5, -0.5, 0.0, 0.4, 0.5]
    assert S.hard_clip(x, 0.6, 0.9).tolist() == [-0.9, -0.7, 0.0, 0.4, 0.6]
    assert S.hard_clip(x, 0.3, math.inf).tolist() == [-2.0, -0.7, 0.0, 0.3, 0.3]
    assert S.polynomial(x, [1, 2, 3]).tolist() == [1 + 2 * v + 3 * v * v for v in x]
    for call in (lambda: S.coherent_tone_plan(48000.0, 64, 8), lambda: S.coherent_tone_plan(FS, 64, 32),
                 lambda: S.hard_clip(x, 0.5, -0.6), lambda: S.quantiser(x, 0.1, "floor"),
                 lambda: S.quantiser(x, 0.0, "mid-rise"), lambda: S.polynomial(x, []),
                 lambda: SD.cubic_epsilon_for_level(0.0, 0.9)):
        with pytest.raises(MeasurementError) as e:
            call()
        assert e.value.code == errors.BAD_ARGUMENT
    with pytest.raises(MeasurementError) as e:
        S.polynomial(np.array([np.nan]), [1.0])
    assert e.value.code == errors.NON_FINITE


def test_a_defect_fixture_is_measured_and_reported_like_any_other_signal():
    """D-NL-05 (declared linear gain, actual cubic at -100 dBc): the analyser reports the line; the comparison
    with the declaration belongs to the evaluation layer, and no measurement record carries a label."""
    a = 0.9
    eps = SD.cubic_epsilon_for_level(-100.0, a)
    m = NL.measure_harmonics(SD.unintended_cubic(_tone(P1, a, 1.3), eps), FS, _f0(P1), 3)
    b = RN.chebyshev_cosine_coefficients([0, 1, 0, F(eps)], F(a))
    assert 20 * math.log10(float(b[3] / b[1])) == pytest.approx(-100.0, abs=1e-9)
    assert _line_ok(_cx(m.orders[3]), RN.complex_amplitudes(b, 1.3)[3], float(b[1])) and m.orders[3]["status"] == "ok"
    declared_linear = RN.complex_amplitudes([0, a, 0, 0], 1.3)                   # exposure against the declaration
    assert abs(_cx(m.orders[3]) - declared_linear[3]) > 1e6 * (EPS_FLOOR * a)
    allowed = {"ok", "collision_unresolved", "below_noise_floor", "not_separately_resolvable", "not_identifiable",
               "phase_not_meaningful", "phase_undefined_no_fundamental"}
    assert set(m.statuses) <= allowed
    text = json.dumps([m.to_dict(), NL.thd(m)]).lower()
    assert "defect" not in text and "alias" not in text and "fail" not in text and "pass" not in text
    assert m.to_dict()["content"] == "measurement only: no acceptance verdict"


def test_production_modules_import_no_reference_runner_or_signals():
    for mod in (NL, SC):
        tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names += [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        assert not [n for n in names if n.startswith(("dsp_lab.reference", "dsp_lab.runner", "dsp_lab.signals"))]


# ----------------------------------------------------------------------------------------------- mutations

def _mutant(mod, old: str, new: str):
    src = Path(mod.__file__).read_text(encoding="utf-8")
    assert src.count(old) == 1, f"mutation site not unique: {old!r} occurs {src.count(old)} times"
    name = mod.__name__ + "__mutant"
    m = types.ModuleType(name)
    m.__file__ = mod.__file__
    sys.modules[name] = m
    try:
        exec(compile(src.replace(old, new), mod.__file__, "exec"), m.__dict__)
    finally:
        del sys.modules[name]
    return m


def _clip_p3(mod):
    return _check_sampled(mod, S.hard_clip(_tone(P3, 1.0, 1.3), 0.6, 0.9), P3, 41)[0] == []


def _poly_a1(mod):
    return _check_poly(mod, "P-a5", 0.9, 1.3, P1)[0] == []


def _collision_structure(mod):
    f0 = F(6000)
    x = RF.sampled([(k * f0, 0.5 / (k + 1) * np.exp(0.3j * k)) for k in range(7)], FS, 64)
    m = mod.measure_harmonics(x, FS, f0, 6)
    return all(m.orders[k]["complex_amplitude"] is None and m.orders[k]["status"] == "collision_unresolved"
               for k in (2, 3, 5, 6))


def _thd_ok(mod):
    return _check_thd(mod)[0]


def _thd_estimate(mod):
    return _check_thd(mod)[1]["status"] == "estimate"


def _threshold_boundary(mod):
    f0 = _f0(P1)
    x = RF.sampled([(f0, 0.5), (2 * f0, 0.4e-4)], FS, P1[0])
    return mod.measure_harmonics(x, FS, f0, 2).orders[2]["phase_status"] == "phase_not_meaningful"


NL_MUTANTS = [
    ("M-A1f conjugation omitted for a folded order", "sgn = -1.0 if o.conjugated else 1.0", "sgn = 1.0", _clip_p3),
    ("M-A1e line taken by order index, not at its fold", "li = index_of[o.observed_hz]",
     "li = min(o.order, len(meas.lines) - 1)", _clip_p3),
    ("M-A1d factor k dropped in psi_k", 'psi = _wrap(rec["phase_rad"] - o.order * phase1)',
     'psi = _wrap(rec["phase_rad"] - phase1)', _poly_a1),
    ("M-A1c sine phase reported", 'rec["phase_rad"] = math.atan2(b, a)',
     'rec["phase_rad"] = math.atan2(b, a) + math.pi / 2', _poly_a1),
    ("M-A1b DC scaled by 2", "signed = float(theta[ia])", "signed = 2.0 * float(theta[ia])", _poly_a1),
    ("collided orders attributed", "if o.collision_group is not None:", "if False:", _collision_structure),
    ("M-A2b DC counted as a harmonic", 'orders[k]["amplitude"]) ** 2 for k in used))',
     'orders[k]["amplitude"]) ** 2 for k in [0] + used))', _thd_ok),
    ("M-A2a fundamental power |c1|^2 instead of |c1|^2 / 2", "value = total / amp1",
     "value = total / (amp1 * math.sqrt(2.0))", _thd_ok),
    ("M-A2c full-order THD without its estimate status", '"status": ESTIMATE,', '"status": OK,', _thd_estimate),
    ("phase threshold ignored", "and amp >= thr * amp1 and", "and True and", _threshold_boundary),
]


@pytest.mark.parametrize("label,old,new,check", NL_MUTANTS, ids=[m[0] for m in NL_MUTANTS])
def test_mutations_of_nonlinear_lines_are_rejected(label, old, new, check):
    assert check(NL), "the unmutated module must pass the check"
    assert not check(_mutant(NL, old, new)), label


def _curve_ok(sc):
    sw = _sweep(sc, lambda x: S.polynomial(x, POLY["P-a3"]), 3, [0.2, 0.4, 0.8])
    cv = sc.static_curve(sw, sc.memory_tests(sw, truncation_bound=0.0))
    if cv.status != "ok":
        return False
    x = np.array(cv.x)
    true = x + 0.1 * x ** 2 - 0.2 * x ** 3
    return bool(np.max(np.abs(np.array(cv.g) - true)) <= 1e-9 * np.max(np.abs(true)))


def _hammerstein(sc):
    f0, w = _f0(P1), 2 * math.pi * float(_f0(P1) / FS)
    caps = []
    for a in (0.2, 0.4, 0.8):
        c = RN.complex_amplitudes(RN.chebyshev_cosine_coefficients(POLY["P-a3"], F(a)), 1.3)
        caps.append(sc.LevelCapture(a, RF.sampled([(k * f0, c[k] * 0.1 / (1 - 0.9 * np.exp(-1j * k * w)))
                                                   for k in range(4)], FS, P1[0])))
    sw = sc.level_sweep(caps, FS, f0, 3)
    return sw, sc.memory_tests(sw, truncation_bound=0.0)


def _withheld_on_memory(sc):
    sw, mem = _hammerstein(sc)
    cv = sc.static_curve(sw, mem)
    return cv.status == "withheld" and cv.g is None


def _phase_test_fires(sc):
    return _hammerstein(sc)[1].phase["status"] == "memory_detected"


def _compression_ok(sc):
    levels = LEVELS_21[10:]
    gains = [float(RN.chebyshev_cosine_coefficients(POLY["P-c3"], F(a))[1]) / a for a in levels]
    cp = sc.compression(_sweep(sc, lambda x: S.polynomial(x, POLY["P-c3"]), 3, levels))
    point, ys = _one_db_reference(levels, gains)
    return (cp.status == "ok" and abs(cp.compression_point["input_level_db"] - point) <= 1e-8
            and all(abs(r["gain_db"] - y) <= 1e-8 for r, y in zip(cp.levels, ys)))


def _truncation_not_claimed(sc):
    sw = _sweep(sc, lambda x: S.polynomial(x, POLY["P-a3"]), 3, [0.2, 0.4, 0.8])
    return sc.static_curve(sw, sc.memory_tests(sw, truncation_bound=0.0)).truncation["status"] == "not_bounded"


SC_MUTANTS = [
    ("M-A5b b_k taken in sine phase", "b[k] = ak * ck + bk * sk", "b[k] = bk * ck - ak * sk", _curve_ok),
    ("M-A5d curve not withheld when memory is detected", "if memory.status != MEMORY_NOT_DETECTED:", "if False:",
     _withheld_on_memory),
    ("phase memory test never fires", '"status": MEMORY_DETECTED if p_ph < a_ph else MEMORY_NOT_DETECTED',
     '"status": MEMORY_NOT_DETECTED', _phase_test_fires),
    ("gain referred to the highest level", "ref = levels[0]", "ref = levels[-1]", _compression_ok),
    ("interpolant slopes are one-sided secants, not Fritsch-Carlson", "else 0.5 * (d[i - 1] + d[i]) for i",
     "else d[i] for i", _compression_ok),
    ("Chebyshev argument not scaled by the level", "T = _chebyshev(x / lv.input_peak, K)", "T = _chebyshev(x, K)",
     _curve_ok),
    ("M-A5c-like: truncation reported as bounded", '"status": "not_bounded"', '"status": "bounded"',
     _truncation_not_claimed),
]


@pytest.mark.parametrize("label,old,new,check", SC_MUTANTS, ids=[m[0] for m in SC_MUTANTS])
def test_mutations_of_static_curve_are_rejected(label, old, new, check):
    assert check(SC), "the unmutated module must pass the check"
    assert not check(_mutant(SC, old, new)), label
