"""M2.5 production increment 2 (docs/M2_5_PRODUCTION_INCREMENT_2.md): dsp_lab.analysis.imd and
nonlinear_lines.thd_plus_noise against independent references.

Deterministic only: no random number is drawn (the THD+N "noise" is a multisine of exactly known power). References:
an exact Laurent-polynomial expansion of g(two tones) written here with rationals, the multinomial enumeration of
dsp_lab.reference.nonlinear.two_tone_products, exact rational zone folds and the direct-sum DFT of
dsp_lab.reference.folding, exact Chebyshev coefficients, and M1 distortion.harmonic-ls (A2(b), a regression
boundary). Tolerances: pre-registration A4 item 3(a) (eps_rel = 1e-9, eps_abs = 1e-13 |c(f1)|), A2 item 3.
Mutation tests patch the production source and show that a named check rejects each mutant.
"""
from __future__ import annotations

import ast
import json
import math
import sys
import types
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from dsp_lab import config, errors
from dsp_lab.analysis import distortion as M1
from dsp_lab.analysis import imd as IMD
from dsp_lab.analysis import nonlinear_lines as NL
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import folding as RF
from dsp_lab.reference import nonlinear as RN
from dsp_lab.signals import nonlinear as S

EPS_REL, EPS_FLOOR = 1e-9, 1e-13
POLY = {"P-c3": [0, 1, 0, -0.2], "P-a3": [0, 1, 0.1, -0.2], "P-q5": [0, 1, 0, F(-1, 3), 0, F(1, 5)],
        "P-a5": [0.01, 1, 0.05, -0.1, 0.02, 0.01]}
A = F(2, 5)                                            # A1 = A2 = 0.4 (R2-2(k))
A_SMPTE = F(float(A) * 10.0 ** (-12.0 / 20.0))         # high tone 12 dB below the low tone
PHI = (0.4, 1.1)                                       # rad (R2-2(k)): Im c != 0
# (fs, n, cycles1, cycles2, A1, A2)
MAIN = (F(48000), 4096, 263, 331, A, A)
SMPTE = (F(48000), 4096, 5, 597, A, A_SMPTE)
CLOSE192 = (F(192000), 3840, 380, 400, A, A)
CLOSE48 = (F(48000), 960, 380, 400, A, A)
P1 = (2 ** 14, 37)
FS = F(48000)


@pytest.fixture(autouse=True)
def _cfg():
    with config.use(config.load("8.0.0")):
        yield


def _wrap(a):
    r = math.remainder(a, 2 * math.pi)
    return math.pi if r <= -math.pi else r


def _freqs(lay):
    fs, n, c1, c2 = lay[:4]
    return F(c1) * fs / n, F(c2) * fs / n


# --------------------------------------------------------------- independent exact truth (Laurent polynomial)

def _laurent_mul(p, q):
    out: dict[tuple[int, int], F] = {}
    for (a1, a2), u in p.items():
        for (b1, b2), v in q.items():
            k = (a1 + b1, a2 + b2)
            out[k] = out.get(k, F(0)) + u * v
    return out


def _expansion(poly, a1, a2):
    """E(m1, m2): coefficient of z1^m1 z2^m2 in g((A1/2)(z1 + 1/z1) + (A2/2)(z2 + 1/z2)), by Horner."""
    x = {(1, 0): F(a1) / 2, (-1, 0): F(a1) / 2, (0, 1): F(a2) / 2, (0, -1): F(a2) / 2}
    acc: dict[tuple[int, int], F] = {(0, 0): F(poly[-1])}
    for coef in reversed(poly[:-1]):
        acc = _laurent_mul(acc, x)
        acc[(0, 0)] = acc.get((0, 0), F(0)) + F(coef)
    return acc


def _truth(name, lay, Q):
    """{(m1, m2): (order, frequency, exact real coefficient, complex amplitude)} for every representative with
    |m1| + |m2| <= Q; the expansion written here must equal the reference enumeration exactly."""
    f1, f2 = _freqs(lay)
    a1, a2 = lay[4], lay[5]
    E = _expansion(POLY[name], a1, a2)
    out = {}
    for m1 in range(-Q, Q + 1):
        for m2 in range(-Q, Q + 1):
            if abs(m1) + abs(m2) > Q:
                continue
            fr = m1 * f1 + m2 * f2
            if (m1, m2) != (0, 0) and (fr < 0 or (fr == 0 and (m1 < 0 or (m1 == 0 and m2 < 0)))):
                continue
            e = E.get((m1, m2), F(0))
            coef = e if (m1, m2) == (0, 0) else 2 * e
            ang = m1 * PHI[0] + m2 * PHI[1]
            out[(m1, m2)] = (abs(m1) + abs(m2), fr, coef, float(coef) * complex(math.cos(ang), math.sin(ang)))
    ref = {(p.m1, p.m2): p for p in RN.two_tone_products(POLY[name], f1, f2, a1, a2, PHI[0], PHI[1], Q, True)}
    assert set(ref) <= set(out)
    for k, (order, fr, coef, c) in out.items():
        if k not in ref:           # the reference lists only labels that some term of the polynomial can reach
            assert coef == 0, k
            continue
        assert (ref[k].order, ref[k].frequency, ref[k].coefficient) == (order, fr, coef), k
        assert abs(ref[k].amplitude - c) <= 4e-16 * abs(c)
    return out


def _groups(truth, fs):
    """Brute-force grouping of the reference folds: observed frequency -> [(m1, m2), ...]."""
    g: dict[F, list[tuple[int, int]]] = {}
    for k, (_, fr, _, _) in truth.items():
        g.setdefault(RF.zone_fold(fr, fs)[0], []).append(k)
    return g


def _capture(name, lay):
    _, n, c1, c2, a1, a2 = lay
    x = S.coherent_two_tone(n, c1, c2, float(a1), float(a2), PHI[0], PHI[1])
    return S.polynomial(x, [float(v) for v in POLY[name]])


def _ok(got, ref, scale):
    return abs(got - ref) <= EPS_REL * abs(ref) + EPS_FLOOR * scale


def _check_products(mod, name, lay, Q):
    """A4(a) on one capture: the list of failing ((m1, m2), what). Any exception of the module is a failure."""
    fs = lay[0]
    f1, f2 = _freqs(lay)
    truth = _truth(name, lay, Q)
    groups = _groups(truth, fs)
    y = _capture(name, lay)
    try:
        m = mod.measure_products(y, fs, f1, f2, Q)
    except Exception as exc:                                   # noqa: BLE001 (a mutant may fail in any way)
        return [("exception", repr(exc))], None
    bad = []
    if sorted((r["m1"], r["m2"]) for r in m.products) != sorted(truth):
        return [("labels", "set differs from the reference")], m
    c1t, c2t = truth[(1, 0)][3], truth[(0, 1)][3]
    scale, tone = abs(c1t), max(abs(c1t), abs(c2t))
    for r in m.products:
        k = (r["m1"], r["m2"])
        order, fr, coef, c = truth[k]
        fa, direction, _ = RF.zone_fold(fr, fs)
        kind = RF.edge_kind(fr, fs)
        if (r["order"], F(r["frequency_hz"]), F(r["observed_hz"]), r["kind"]) != (order, fr, fa, kind):
            bad.append((k, "plan"))
        if r["conjugated"] != (kind == "interior" and direction < 0):
            bad.append((k, "conjugated"))
        group = groups[fa]
        if len(group) > 1:
            total = sum((truth[j][3].conjugate() if RF.zone_fold(truth[j][1], fs)[1] < 0 else truth[j][3])
                        for j in group)
            total = abs(total.real) if kind != "interior" else abs(total)
            if not (r["status"] == "collision_unresolved" and r["complex_amplitude"] is None
                    and r["amplitude"] is None and r["relative_phase_rad"] is None
                    and sorted(tuple(j) for j in r["contributors"]) == sorted(group)
                    and r["attributed_products"] == [] and r["peak_amplitude_bounds_status"] == "withheld"
                    and abs(r["observed_line"]["amplitude"] - total) <= EPS_REL * total + EPS_FLOOR * scale):
                bad.append((k, "collision"))
            continue
        d = RF.dft_line(y, fa, fs)                             # implementation level (R2-2(n)(2))
        if kind == "nyquist":
            if not (r["status"] == "not_identifiable" and r["complex_amplitude"] is None
                    and _ok(r["signed_value"], c.real, scale) and _ok(r["signed_value"], d.real, scale)):
                bad.append((k, "nyquist"))
            continue
        d = d.conjugate() if direction < 0 else d
        got = complex(*r["complex_amplitude"])
        if not _ok(got, c, scale):
            bad.append((k, "line"))
        if not _ok(got, d, scale):
            bad.append((k, "direct-sum line"))
        if r["status"] != ("ok" if coef != 0 else "below_noise_floor"):
            bad.append((k, "status " + r["status"]))
        if kind == "dc":
            if r["signed_value"] != got.real or got.imag != 0.0:
                bad.append((k, "dc"))
            continue
        meaningful = coef != 0 and abs(c) >= 1e-4 * tone
        if meaningful != (r["phase_status"] == "ok"):
            bad.append((k, "phase_status"))
        if meaningful:
            psi = _wrap(math.atan2(c.imag, c.real) - k[0] * math.atan2(c1t.imag, c1t.real)
                        - k[1] * math.atan2(c2t.imag, c2t.real))
            tol = 2 * (EPS_REL + EPS_FLOOR * scale / abs(c)) * (1 + abs(k[0]) + abs(k[1]))
            if r["relative_phase_rad"] is None or abs(_wrap(r["relative_phase_rad"] - psi)) > tol:
                bad.append((k, "psi"))
            if abs(_wrap(psi)) > 1e-9 and abs(abs(psi) - math.pi) > 1e-9:
                bad.append((k, "truth psi is not 0 or pi"))     # memoryless g: E is real
        elif r["relative_phase_rad"] is not None:
            bad.append((k, "psi reported"))
    return bad, m


# ---------------------------------------------------------------------------------------------- the plan

def test_product_plan_equals_the_reference_labels_folds_and_groups():
    expected_collisions = {MAIN: 0, SMPTE: 0, CLOSE192: 1}
    for lay, ncol in expected_collisions.items():
        fs, n = lay[0], lay[1]
        f1, f2 = _freqs(lay)
        plan = IMD.product_plan(f1, f2, fs, n, 5)
        truth = _truth("P-a5", lay, 5)
        assert plan.coherent and len(plan.products) == 31 == len(truth)
        assert [(p.m1, p.m2) for p in plan.products] == sorted(
            truth, key=lambda k: (truth[k][1], truth[k][0], k[0], k[1]))            # the reference's own order
        for p in plan.products:
            order, fr, _, _ = truth[(p.m1, p.m2)]
            fa, direction, _ = RF.zone_fold(fr, fs)
            kind = RF.edge_kind(fr, fs)
            assert (p.order, p.frequency_hz, p.observed_hz, p.kind) == (order, fr, fa, kind)
            assert p.conjugated == (kind == "interior" and direction < 0)
            assert abs(fr - p.m * fs) == fa
        brute = sorted(tuple(sorted(g)) for g in _groups(truth, fs).values() if len(g) > 1)
        assert sorted(plan.collisions) == brute and len(brute) == ncol
        for p in plan.products:
            member = [i for i, g in enumerate(plan.collisions) if (p.m1, p.m2) in g]
            assert ([p.collision_group] if p.collision_group is not None else []) == member
    f1, f2 = _freqs(CLOSE192)
    plan = IMD.product_plan(f1, f2, CLOSE192[0], CLOSE192[1], 5)
    assert plan.collisions == (((3, 2), (5, 0)),)                                   # R2-2(c): 97 kHz onto 95 kHz
    assert IMD.product_plan(f1, f2, CLOSE192[0], CLOSE192[1], 4).collisions == ()   # collision-free for Q <= 4
    assert sum(p.conjugated for p in plan.products) >= 4
    assert [p.label for p in plan.products if p.kind == "nyquist"] == ["4f1+f2"]
    json.dumps(plan.to_dict())


def test_product_labels_and_orders():
    for (m1, m2), text in {(0, 0): "dc", (1, 0): "f1", (0, 1): "f2", (2, -1): "2f1-f2", (-1, 1): "f2-f1",
                           (-2, 3): "3f2-2f1", (1, 1): "f1+f2", (3, 0): "3f1", (0, 5): "5f2",
                           (1, -1): "f1-f2", (3, 2): "3f1+2f2"}.items():
        assert IMD.product_label(m1, m2) == text
    f1, f2 = _freqs(MAIN)
    plan = IMD.product_plan(f1, f2, MAIN[0], MAIN[1], 3)
    assert len(plan.products) == 13 and {p.order for p in plan.products} == {0, 1, 2, 3}
    assert plan.product(2, -1).label == "2f1-f2" and plan.product(-1, 1).frequency_hz == f2 - f1
    with pytest.raises(MeasurementError) as e:
        plan.product(-2, 1)                                    # the conjugate partner is not listed
    assert e.value.code == errors.BAD_ARGUMENT


def test_the_48_khz_close_pair_is_refused_at_orders_4_and_5_and_feasible_at_order_3():
    """Pre-registration F-NL-05 lists 19 + 20 kHz at 48 kHz as the colliding layout (11 colliding lines at Q = 5,
    reproduced here from the reference folds). Two of those lines hold a tone, and spec section 2 refuses such a
    plan: the refusal is the specified behaviour, and the colliding-layout checks run at Q = 3."""
    fs, n = CLOSE48[0], CLOSE48[1]
    f1, f2 = _freqs(CLOSE48)
    for Q, lines, with_tone in ((5, 11, 2), (4, 6, 2), (3, 2, 0), (2, 0, 0)):
        truth = _truth("P-a5", CLOSE48, Q)
        col = [g for g in _groups(truth, fs).values() if len(g) > 1]
        assert len(col) == lines and sum((1, 0) in g or (0, 1) in g for g in col) == with_tone
        if with_tone:
            with pytest.raises(MeasurementError) as e:
                IMD.product_plan(f1, f2, fs, n, Q)
            assert e.value.code == IMD.NONLINEAR_PLAN_INFEASIBLE == "NONLINEAR_PLAN_INFEASIBLE"
            with pytest.raises(MeasurementError) as e:
                S.coherent_two_tone_plan(fs, n, CLOSE48[2], CLOSE48[3], Q)
            assert e.value.code == S.NONLINEAR_PLAN_INFEASIBLE
        else:
            plan = IMD.product_plan(f1, f2, fs, n, Q)
            assert sorted(plan.collisions) == sorted(tuple(sorted(g)) for g in col)


def test_coherent_two_tone_plan_and_fixture_against_the_production_plan_and_the_reference_sampler():
    for lay, Q in ((MAIN, 5), (SMPTE, 5), (CLOSE192, 5), (CLOSE48, 3)):
        fs, n, c1, c2, a1, a2 = lay
        f1, f2 = _freqs(lay)
        sp = S.coherent_two_tone_plan(fs, n, c1, c2, Q)
        assert (sp["f1_hz"], sp["f2_hz"]) == (f1, f2) and sp["coherent"]
        plan = IMD.product_plan(f1, f2, fs, n, Q)                 # integer-bin fold against folding.py
        assert sorted(tuple(tuple(k) for k in g) for g in sp["collisions"]) == sorted(plan.collisions)
        x = S.coherent_two_tone(n, c1, c2, float(a1), float(a2), *PHI)
        ref = RF.sampled([(f1, float(a1) * np.exp(1j * PHI[0])), (f2, float(a2) * np.exp(1j * PHI[1]))], fs, n)
        assert np.max(np.abs(x - ref)) <= 4 * np.finfo(float).eps * float(a1 + a2)
    assert SMPTE[0] * 5 / 4096 == F(1875, 32) and SMPTE[0] * 597 / 4096 == F(223875, 32)   # 58.59 Hz, 6996.1 Hz
    for args in ((FS, 4096, 263, 263, 5), (FS, 4096, 263, 2048, 5), (FS, 4096, 263, 331, 1),
                 (48000.0, 4096, 263, 331, 5), (FS, 4096, 0, 331, 5)):
        with pytest.raises(MeasurementError) as e:
            S.coherent_two_tone_plan(*args)
        assert e.value.code == errors.BAD_ARGUMENT
    assert S.SPEC_INCREMENT_2["coherent_two_tone"]["class"] == S.CHARACTERISTIC


# ------------------------------------------------------------------------------------- A4(a): measurement

@pytest.mark.parametrize("name", ["P-c3", "P-q5", "P-a5"])
@pytest.mark.parametrize("lay", [MAIN, SMPTE], ids=["bins 263+331", "SMPTE-frequency layout"])
def test_a4_collision_free_products_against_the_exact_expansion(name, lay):
    bad, m = _check_products(IMD, name, lay, 5)
    assert bad == []
    assert len(m.products) == 31 and "collision_unresolved" not in m.statuses
    zero = [r for r in m.products if r["status"] == "below_noise_floor"]
    truth = _truth(name, lay, 5)
    assert len(zero) == sum(v[2] == 0 for v in truth.values())      # products whose exact coefficient is 0
    assert (len(zero) > 0) == (name != "P-a5")
    assert all(r["complex_amplitude"] is not None and r["phase_status"] == "phase_not_meaningful" for r in zero)


def test_a4_cubic_measured_to_order_5_reports_the_absent_orders_below_the_floor():
    truth = _truth("P-c3", MAIN, 5)
    bad, m = _check_products(IMD, "P-c3", MAIN, 5)
    assert bad == []
    for r in m.products:
        if r["order"] in (4, 5):
            assert truth[(r["m1"], r["m2"])][2] == 0 and r["status"] == "below_noise_floor"
            assert r["amplitude"] <= m.numerical_floor and r["detection"] is not None    # reported, not dropped


def test_a4_folded_and_colliding_layouts():
    bad, m = _check_products(IMD, "P-a5", CLOSE192, 5)
    assert bad == []
    col = [r for r in m.products if r["status"] == "collision_unresolved"]
    assert sorted((r["m1"], r["m2"]) for r in col) == [(3, 2), (5, 0)]              # 100 % of colliding lines
    assert all(r["attributed_products"] == [] and r["contributors"] == [[3, 2], [5, 0]] for r in col)
    conj = [r for r in m.products if r["conjugated"] and r["complex_amplitude"] is not None]
    assert len(conj) >= 3 and all(abs(r["complex_amplitude"][1]) > 1e-6 for r in conj)   # M-A4c is visible
    assert m.product(4, 1)["status"] == "not_identifiable"
    # 48 kHz, Q = 3 (the largest feasible order), a cubic so that every generated product is requested
    bad, m = _check_products(IMD, "P-a3", CLOSE48, 3)
    assert bad == []
    col = [r for r in m.products if r["status"] == "collision_unresolved"]
    assert len(col) == 4 and len({r["observed_hz"] for r in col}) == 2
    assert all(r["attributed_products"] == [] and r["complex_amplitude"] is None for r in col)


def test_a_requested_line_holding_unrequested_content_is_reported_as_measured_and_not_classified():
    """A quintic on the 48 kHz layout measured to Q = 3: the order-4 and order-5 products fold onto requested
    lines (the tones included). The record reports each line as measured; nothing in it names a cause."""
    fs = CLOSE48[0]
    f1, f2 = _freqs(CLOSE48)
    truth = _truth("P-a5", CLOSE48, 5)
    groups = _groups(truth, fs)
    y = _capture("P-a5", CLOSE48)
    m = IMD.measure_products(y, fs, f1, f2, 3)
    total = sum((truth[j][3].conjugate() if RF.zone_fold(truth[j][1], fs)[1] < 0 else truth[j][3])
                for j in groups[f1])
    assert sorted(groups[f1]) == [(1, 0), (3, 1)]
    got = complex(*m.product(1, 0)["complex_amplitude"])
    assert _ok(got, total, abs(total)) and not _ok(got, truth[(1, 0)][3], abs(total))
    text = json.dumps(m.to_dict()).lower()
    assert "alias" not in text and "defect" not in text


def test_m_a4b_cross_compression_is_resolved_by_the_tolerance():
    truth = _truth("P-c3", MAIN, 3)
    a = float(A)
    c1 = truth[(1, 0)][2]
    assert c1 == A * (1 + F(-0.2) * (F(3, 4) * A * A + F(3, 2) * A * A))            # exact, with cross-compression
    without = a * (1 - 0.2 * 0.75 * a * a)
    margin = abs(float(c1) - without) / (EPS_REL * abs(float(c1)) + EPS_FLOOR * abs(float(c1)))
    assert margin > 1e7                                                             # 5.2e7 (R2-3, A4)


def test_imd_records_are_measurements_only():
    _, m = _check_products(IMD, "P-a5", CLOSE192, 5)
    d = m.to_dict()
    text = json.dumps(d).lower()
    for word in ("defect", "alias", "fail", "pass", "verdict\": "):
        assert word not in text, word
    assert d["content"] == "measurement only: no acceptance verdict"
    assert d["method"] == {"id": "nonlinear.imd-products", "revision": 1}
    assert d["named_aggregates"]["status"] == "withheld" and d["named_aggregates"]["value"] is None
    assert d["named_aggregates"]["reason"]
    for r in d["products"]:
        for key in ("m1", "m2", "order", "label", "frequency_hz", "observed_hz", "kind", "conjugated",
                    "complex_amplitude", "amplitude", "relative_phase_rad", "phase_status", "u_amplitude",
                    "u_phase_rad", "u_relative_phase_rad", "amplitude_interval", "detection", "status"):
            assert key in r, key                                   # withheld is never absent
    ok = [r for r in d["products"] if r["phase_status"] == "ok"]
    assert ok and all(r["u_relative_phase_rad"] >= 0.0 for r in ok)


def test_imd_error_paths():
    fs, n = MAIN[0], MAIN[1]
    f1, f2 = _freqs(MAIN)
    y = _capture("P-c3", MAIN)
    assert IMD.measure_products(y, fs, f1, f2, 2).plan.max_order == 2
    for args in ((float(f1), f2, fs, n, 3), (f1, f2, 48000.0, n, 3), (f1, f1, fs, n, 3), (f1, f2, fs, n, 1),
                 (f1, f2, fs, n, True), (f1, -f2, fs, n, 3), (f1, f2, fs, 0, 3), (f1, f2, -fs, n, 3)):
        with pytest.raises(MeasurementError) as e:
            IMD.product_plan(*args)
        assert e.value.code == errors.BAD_ARGUMENT, args
    off = f1 + F(1, 7)                                             # not coherent
    with pytest.raises(MeasurementError) as e:
        IMD.product_plan(off, f2, fs, n, 3)
    assert e.value.code == IMD.NONLINEAR_PLAN_INFEASIBLE
    assert not IMD.product_plan(off, f2, fs, n, 3, require_coherent=False).coherent
    with pytest.raises(MeasurementError) as e:                     # a tone at Nyquist is not an interior line
        IMD.product_plan(fs / 2, f2, fs, n, 2)
    assert e.value.code == IMD.NONLINEAR_PLAN_INFEASIBLE
    one_tone = S.coherent_tone(n, MAIN[2], 0.4, 0.4)
    with pytest.raises(MeasurementError) as e:
        IMD.measure_products(one_tone, fs, f1, f2, 3)
    assert e.value.code == errors.NO_FUNDAMENTAL and e.value.details["tone"] == "f2"
    bad = y.copy()
    bad[7] = np.nan
    for sig, code in ((bad, errors.NON_FINITE), (y.reshape(2, -1), errors.BAD_SHAPE)):
        with pytest.raises(MeasurementError) as e:
            IMD.measure_products(sig, fs, f1, f2, 3)
        assert e.value.code == code
    with pytest.raises(MeasurementError) as e:
        IMD.measure_products(y, fs, f1, f2, 3, phase_threshold=0.0)
    assert e.value.code == errors.BAD_ARGUMENT
    with pytest.raises(MeasurementError) as e:
        IMD.measure_products(y, fs, f1, f2, 3).product(9, 9)
    assert e.value.code == errors.BAD_ARGUMENT


def _threshold_boundary(mod):
    fs, n = MAIN[0], MAIN[1]
    f1, f2 = _freqs(MAIN)
    out = []
    for level, want in ((1.01e-4, "ok"), (0.99e-4, "phase_not_meaningful")):
        x = RF.sampled([(f1, 0.5 * np.exp(0.4j)), (f2, 0.25 * np.exp(1.1j)), (2 * f1 - f2, 0.5 * level)], fs, n)
        out.append(mod.measure_products(x, fs, f1, f2, 3).product(2, -1)["phase_status"] == want)
    return all(out)                                                # relative to the larger tone (0.5)


def test_imd_phase_threshold_is_relative_to_the_larger_tone():
    assert _threshold_boundary(IMD)


# ------------------------------------------------------------------------------------------------ THD+N

def _f0(plan):
    return F(plan[1]) * FS / plan[0]


def _band_bins(lo, hi, n, fs=FS):
    return [b for b in range(n // 2 + 1) if lo <= F(b) * fs / n <= hi]


def _multisine(n, bins, a, phases=None):
    """Deterministic 'noise' of known power: peak a on every listed interior bin, phase 2 pi (b^2 mod n) / n
    unless given; (a / 2)(-1)^n on the Nyquist bin (half the interior power, as its weight is half)."""
    X = np.zeros(n // 2 + 1, dtype=complex)
    for b in bins:
        if 2 * b == n:
            X[b] = a / 2 * n
        else:
            th = 2 * math.pi * ((b * b) % n) / n if phases is None or b not in phases else phases[b]
            X[b] = a / 2 * n * complex(math.cos(th), math.sin(th))
    return np.fft.irfft(X, n)


def _weight(bins, n):
    return sum(1 if (b == 0 or 2 * b == n) else 2 for b in bins)


def _thdn_case(mod, name, amp, phi, band, a, layout, K=None):
    """thd_plus_noise on polynomial + multisine against the exact bookkeeping; returns the failing fields."""
    n, c = P1
    co = [float(v) for v in POLY[name]]
    K = K or len(co) - 1
    b = RN.chebyshev_cosine_coefficients(POLY[name], F(amp))
    b = [float(v) for v in b] + [0.0] * (K + 1 - len(b))
    lines = RN.complex_amplitudes(b, phi)
    counted = [k for k in _band_bins(band[0], band[1], n) if k not in (0, c)]
    harm = [k * c for k in range(2, K + 1)]
    assert all(h in counted for h in harm)
    noise_bins = [k for k in counted if k not in harm]
    quad = {k * c: math.atan2(lines[k].imag, lines[k].real) + math.pi / 2 for k in range(2, K + 1)}
    y = S.polynomial(S.coherent_tone(n, c, amp, phi), co)
    y = y + _multisine(n, noise_bins if layout == "i" else counted, a, quad)
    unit = a * a / 4                                               # power per unit weight
    p_h = math.fsum(v * v / 2 for v in b[2:K + 1])
    nu, w_h, w_c = _weight(noise_bins, n), _weight(harm, n), _weight(counted, n)
    noise_power = unit * (nu if layout == "i" else w_c)
    expect = {"p_band": p_h + noise_power, "noise_dof": nu, "noise_sigma2": unit * n,
              "p_noise_band": unit * w_c, "p_harmonic": p_h - (unit * w_h if layout == "i" else 0.0),
              "p_harmonic_lines": p_h + (0.0 if layout == "i" else (K - 1) * a * a / 2),
              "thdn_ratio": RN.harmonic_thdn(b, K, noise_power), "counted_bins": len(counted),
              "counted_weight": w_c}
    try:
        t = mod.thd_plus_noise(y, FS, _f0(P1), band, K)
    except Exception as exc:                                       # noqa: BLE001
        return [("exception", repr(exc))], None
    floor = (EPS_FLOOR * amp) ** 2 * (K - 1)
    bad = [k for k, v in expect.items() if abs(t[k] - v) > 1e-9 * abs(v) + floor]
    if t["noise_source"] != "inter_harmonic_bins" or t["noise_model"] != "white":
        bad.append("noise_source")
    if abs(t["thdn_ratio_db"] - 20 * math.log10(expect["thdn_ratio"])) > 1e-7:
        bad.append("thdn_ratio_db")
    return bad, t


FULL = (F(0), FS / 2)
AUDIO = (F(20), F(20000))


def test_thd_plus_noise_noise_free_against_the_reference():
    for name in ("P-a3", "P-a5"):
        for amp in (0.1, 0.9):
            for band in (AUDIO, FULL):
                bad, t = _thdn_case(NL, name, amp, 1.3, band, 0.0, "i")
                assert bad == [], (name, amp, band, bad)
                assert t["valid"] is True and t["status"] == "ok" and t["p_harmonic_upper_bound"] is None
                assert t["noise_sigma2"] <= 1e-28


@pytest.mark.parametrize("layout", ["i", "ii"])
@pytest.mark.parametrize("rel", [1e-3, 1e-5])
def test_thd_plus_noise_with_a_known_added_power(layout, rel):
    for name, amp in (("P-a3", 0.5), ("P-a5", 0.9)):
        for band in (AUDIO, FULL, (_f0(P1), 5 * _f0(P1))):          # the last: both edges exactly on a bin
            bad, t = _thdn_case(NL, name, amp, 1.3, band, rel * amp, layout, K=5)
            assert bad == [], (name, band, bad)
            lo, hi = t["p_harmonic_interval"]["low"], t["p_harmonic_interval"]["high"]
            assert lo < t["p_harmonic"] < hi and t["band_hz"] == [str(band[0]), str(band[1])]
    n = P1[0]
    assert _thdn_case(NL, "P-a3", 0.5, 0.0, FULL, 1e-4, "ii")[1]["noise_dof"] == 2 * (n // 2 - 1 - 3) + 1


def test_thd_plus_noise_with_a_noise_reference_capture():
    n, c = P1
    name, amp, K, a = "P-a3", 0.5, 3, 2e-4
    b = [float(v) for v in RN.chebyshev_cosine_coefficients(POLY[name], F(amp))]
    lines = RN.complex_amplitudes(b, 1.3)
    counted = [k for k in _band_bins(*AUDIO, n) if k != c]
    quad = {k * c: math.atan2(lines[k].imag, lines[k].real) + math.pi / 2 for k in (2, 3)}
    y = S.polynomial(S.coherent_tone(n, c, amp, 1.3), POLY[name]) + _multisine(n, counted, a, quad)
    p_h = math.fsum(v * v / 2 for v in b[2:])
    unit = a * a / 4
    for nr in (n, n // 2, 3000):
        ref_bins = [k for k in _band_bins(*AUDIO, nr) if k != 0]
        ar = a * math.sqrt(n / nr)                                 # the same sigma^2 = n a^2 / 4 at every length
        t = NL.thd_plus_noise(y, FS, _f0(P1), AUDIO, K, noise=_multisine(nr, ref_bins, ar))
        assert t["noise_source"] == "reference" and t["noise_dof"] == 2 * len(ref_bins)
        for key, v in (("noise_sigma2", unit * n), ("p_noise_band", unit * 2 * len(counted)), ("p_harmonic", p_h),
                       ("p_band", p_h + unit * 2 * len(counted)), ("tested_weight", 2 * len(counted))):
            assert t[key] == pytest.approx(v, rel=1e-9), (nr, key)
        assert t["valid"] is True


def _validity_case(mod, factor):
    """A third harmonic whose power is ``factor`` times the validity bound, in flat multisine 'noise'."""
    n, c = P1
    f0, a, K = _f0(P1), 1e-4, 3
    counted = [k for k in _band_bins(*AUDIO, n) if k != c]
    nu = 2 * (len(counted) - 2)
    unit = a * a / 4
    excess = unit * 4 * (stats.f.ppf(0.95, 4, nu) - 1.0)
    h = math.sqrt(2 * factor * excess)
    x = RF.sampled([(f0, 0.5 * np.exp(0.3j)), (3 * f0, h)], FS, n)
    x = x + _multisine(n, counted, a, {2 * c: 0.7, 3 * c: math.pi / 2})
    t = mod.thd_plus_noise(x, FS, f0, AUDIO, K)
    return t, excess, unit, nu


def _validity_ok(mod):
    hi, excess, unit, nu = _validity_case(mod, 1.01)
    lo = _validity_case(mod, 0.99)[0]
    return (hi["valid"] is True and hi["status"] == "ok" and lo["valid"] is False
            and lo["status"] == "below_noise_floor"
            and abs(hi["noise_excess_upper_bound"] - excess) <= 1e-9 * excess and hi["noise_dof"] == nu
            and abs(hi["p_harmonic"] - 1.01 * excess) <= 1e-9 * excess)


def test_thd_plus_noise_validity_on_both_sides_of_the_bound_and_the_interval_formula():
    assert _validity_ok(NL)
    for factor in (1.01, 0.99):
        t, excess, unit, nu = _validity_case(NL, factor)
        p_h = factor * excess
        se = unit * math.sqrt(2 * 4 + 4 * p_h / unit + 2 * 16 / nu)
        z = stats.norm.ppf(0.975)
        iv = t["p_harmonic_interval"]
        assert iv["level"] == 0.95 and iv["standard_error"] == pytest.approx(se, rel=1e-9)
        assert iv["low"] == pytest.approx(p_h - z * se, rel=1e-8) and iv["high"] == pytest.approx(p_h + z * se,
                                                                                                 rel=1e-9)
        if factor < 1:
            assert t["p_harmonic_upper_bound"] == pytest.approx(p_h + excess, rel=1e-9) and t["reason"]
        else:
            assert t["p_harmonic_upper_bound"] is None
        d = t.to_dict()
        text = json.dumps(d).lower()
        for word in ("defect", "alias", "fail", "pass"):
            assert word not in text, word
        assert d["content"] == "measurement only: no acceptance verdict" and "not validated" in d["validation"]


def test_thd_plus_noise_withheld_fields_stay_present_and_error_paths():
    f0 = FS / 64                                                   # one cycle in 64 samples
    x = RF.sampled([(f0, 0.5), (2 * f0, 0.05), (3 * f0, 0.02)], FS, 64)
    t = NL.thd_plus_noise(x, FS, f0, (f0, 3 * f0), 3)              # counted bins = the two harmonic bins
    assert t["status"] == "withheld" and t["reason"] == "no_noise_bins_in_band" and t["noise_dof"] == 0
    for key in ("p_noise_band", "p_harmonic", "p_harmonic_interval", "valid", "noise_sigma2",
                "p_harmonic_upper_bound"):
        assert key in t.values and t[key] is None
    assert t["p_band"] == pytest.approx((0.05 ** 2 + 0.02 ** 2) / 2, rel=1e-9)
    assert t["thdn_ratio"] == pytest.approx(RN.harmonic_thdn([0, 0.5, 0.05, 0.02], 3, 0.0), rel=1e-9)
    t = NL.thd_plus_noise(x, FS, f0, (f0, 4 * f0), 1)              # no harmonic order requested
    assert t["status"] == "withheld" and t["reason"] == "no_harmonic_order_requested" and t["valid"] is None

    n, c = P1
    f0 = _f0(P1)
    y = S.polynomial(S.coherent_tone(n, c, 0.5, 0.0), POLY["P-a3"])
    assert NL.thd_plus_noise(y, FS, f0, (f0, 3 * f0), 3)["status"] == "ok"
    for band, K in (((20.0, F(20000)), 3), ((F(20), 20000.0), 3), ((F(20000), F(20)), 3),
                    ((F(20), F(24001)), 3), ((F(-1), F(20000)), 3), ((f0 + 1, F(20000)), 3),
                    ((F(20), 3 * f0 - 1), 3), (F(20), 3), ((F(20), F(20000)), 0), ((F(20), F(20000)), 2.0)):
        with pytest.raises(MeasurementError) as e:
            NL.thd_plus_noise(y, FS, f0, band, K)
        assert e.value.code == errors.BAD_ARGUMENT, (band, K)
    with pytest.raises(MeasurementError) as e:
        NL.thd_plus_noise(y, FS, f0 + F(1, 3), AUDIO, 3)
    assert e.value.code == NL.NONLINEAR_PLAN_INFEASIBLE
    with pytest.raises(MeasurementError) as e:
        NL.thd_plus_noise(y, 48000.0, f0, AUDIO, 3)
    assert e.value.code == errors.BAD_ARGUMENT
    with pytest.raises(MeasurementError) as e:
        NL.thd_plus_noise(RF.sampled([(2 * f0, 0.1)], FS, n), FS, f0, AUDIO, 3)      # a harmonic, no fundamental
    assert e.value.code == errors.NO_FUNDAMENTAL
    with pytest.raises(MeasurementError) as e:       # no content at any requested line: lines.py's own code, not
        NL.thd_plus_noise(_multisine(n, [5 * c + 1], 0.1), FS, f0, AUDIO, 3)        # translated (round-7 decision)
    assert e.value.code == errors.ILL_CONDITIONED
    bad = y.copy()
    bad[3] = np.inf
    with pytest.raises(MeasurementError) as e:
        NL.thd_plus_noise(bad, FS, f0, AUDIO, 3)
    assert e.value.code == errors.NON_FINITE


# ------------------------------------------------------------------------------- A2(b): the M1 regression

def test_a2b_limited_order_thd_equals_m1_harmonic_ls_within_the_m1_tolerance():
    cfg = config.active()
    floor, rel = cfg.analyzer_tolerance("thd_floor_ratio"), cfg.analyzer_tolerance("thd_relative")
    assert (floor, rel) == (1e-9, 1e-9)
    n, c = P1
    f0 = _f0(P1)
    worst = 0.0
    for name, poly in POLY.items():
        K = len(poly) - 1
        for amp in (0.1, 0.9):
            y = S.polynomial(S.coherent_tone(n, c, amp, 1.3), [float(v) for v in poly])
            new = NL.thd(NL.measure_harmonics(y, FS, f0, K), K)["thd_ratio"]
            old = M1.measure_distortion(y, 48000.0, f0_hint=float(f0), max_harmonic=K, band=(20.0, 20000.0))
            assert old.thd_order_limit == K
            assert abs(new - old.thd_ratio) <= floor + rel * new, (name, amp, new, old.thd_ratio)
            worst = max(worst, abs(new - old.thd_ratio))
    assert worst <= 1e-9


# ------------------------------------------------------------------------------------- import boundary

def test_production_modules_import_no_reference_runner_or_signals():
    for mod in (IMD, NL):
        tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
        names = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names += [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        assert not [k for k in names if k.startswith(("dsp_lab.reference", "dsp_lab.runner", "dsp_lab.signals"))]
    assert IMD.NONLINEAR_PLAN_INFEASIBLE == NL.NONLINEAR_PLAN_INFEASIBLE
    assert not hasattr(errors, "NONLINEAR_PLAN_INFEASIBLE")        # still a module constant (round-7 decision)
    assert NL.claim_threshold(1.0, 1.0, 40)["rule"] == "additive_union"      # default since Revision 4 (R4-2)
    assert NL.claim_threshold(1.0, 1.0, 40, rule="floor_plus_margin")["threshold"] == pytest.approx(10 ** 0.3)


# ----------------------------------------------------------------------------------------------- mutations

def _mutant(mod, old: str, new: str):
    src = Path(mod.__file__).read_text(encoding="utf-8").replace("\r\n", "\n")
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


def _folded(mod):
    return _check_products(mod, "P-a5", CLOSE192, 5)[0] == []


def _main(mod):
    return _check_products(mod, "P-a5", MAIN, 5)[0] == []


def _refuses(mod, lay, Q, f1=None):
    a, b = _freqs(lay)
    try:
        mod.product_plan(f1 or a, b, lay[0], lay[1], Q)
    except MeasurementError as exc:
        return exc.code == "NONLINEAR_PLAN_INFEASIBLE"
    return False


IMD_MUTANTS = [
    ("M-A4c conjugation omitted for a folded product",
     "ia, ib = cols[li]\n        sgn = -1.0 if p.conjugated else 1.0", "ia, ib = cols[li]\n        sgn = 1.0", _folded),
    ("M-A4e a collision attributed to its labels", "if p.collision_group is not None:", "if False:", _folded),
    ("product taken by index, not at its fold", "li = index_of[p.observed_hz]\n        r = meas.lines[li]",
     "li = min(plan.products.index(p), len(meas.lines) - 1)\n        r = meas.lines[li]", _folded),
    ("order bound not applied to m2", "rest = max_order - abs(m1)", "rest = max_order", _main),
    ("order = max(|m1|, |m2|)", "Product(m1, m2, abs(m1) + abs(m2),", "Product(m1, m2, max(abs(m1), abs(m2)),",
     _main),
    ("m2 term dropped from psi", '- p.m1 * t1["phase"] - p.m2 * t2["phase"])', '- p.m1 * t1["phase"])', _main),
    ("tone-collision refusal removed", "        if tone in group_of:", "        if False:",
     lambda mod: _refuses(mod, CLOSE48, 5)),
    ("coherence refusal removed", "if require_coherent and not coherent:", "if False:",
     lambda mod: _refuses(mod, MAIN, 3, _freqs(MAIN)[0] + F(1, 7))),
    ("M-A4a / M-A1b DC scaled by 2", "signed = float(theta[cols[li][0]])",
     "signed = 2.0 * float(theta[cols[li][0]])", _main),
    ("phase threshold ignored", "and amp >= thr * tone_ref and", "and True and", _threshold_boundary),
    ("phase threshold relative to the smaller tone", "tone_ref = max(", "tone_ref = min(", _threshold_boundary),
]


@pytest.mark.parametrize("label,old,new,check", IMD_MUTANTS, ids=[m[0] for m in IMD_MUTANTS])
def test_mutations_of_imd_are_rejected(label, old, new, check):
    assert check(IMD), "the unmutated module must pass the check"
    assert not check(_mutant(IMD, old, new)), label


def _thdn_ok(mod):
    return (_thdn_case(mod, "P-a5", 0.9, 1.3, FULL, 9e-4, "ii", K=5)[0] == []
            and _thdn_case(mod, "P-a5", 0.9, 1.3, (_f0(P1), 5 * _f0(P1)), 9e-4, "i", K=5)[0] == [])


THDN_MUTANTS = [
    ("M-A3c noise not subtracted", "p_h = p_band - p_noise", "p_h = p_band", _thdn_ok),
    ("M-A3b one degree of freedom per bin", "w = np.full(n // 2 + 1, 2.0)", "w = np.full(n // 2 + 1, 1.0)",
     _thdn_ok),
    ("the fundamental counted in the band", "counted[cycles] = False", "counted[cycles] = True", _thdn_ok),
    ("DC counted in the band", "counted[0] = False", "counted[0] = b_lo > 0", _thdn_ok),
    ("M-A2a |c1|^2 in place of |c1|^2 / 2", "ratio = math.sqrt(p_band) / (amp1 / math.sqrt(2.0))",
     "ratio = math.sqrt(p_band) / amp1", _thdn_ok),
    ("harmonic bins counted as noise bins", "noise_bins = counted & ~harmonic", "noise_bins = counted", _thdn_ok),
    ("exclusive upper band edge", "return math.ceil(lo * n / fs), math.floor(hi * n / fs)",
     "return math.ceil(lo * n / fs), math.ceil(hi * n / fs) - 1", _thdn_ok),
    ("validity bound without the F quantile",
     "(float(stats.f.ppf(THDN_VALIDITY_LEVEL, w_t, dof)) - 1.0)", "1.0", _validity_ok),
    ("validity tested against the whole band for the inter-harmonic source", "        tested = harmonic",
     "        tested = counted", _validity_ok),
]


@pytest.mark.parametrize("label,old,new,check", THDN_MUTANTS, ids=[m[0] for m in THDN_MUTANTS])
def test_mutations_of_thd_plus_noise_are_rejected(label, old, new, check):
    assert check(NL), "the unmutated module must pass the check"
    assert not check(_mutant(NL, old, new)), label


# --------------------------------------------- (c) F-NL-04 (tanh) and H-NL-03 (quantiser after clipping) fixtures

P3 = (2 ** 14, 1001)


def _check_sampled(y, plan, K):
    """Implementation level (R2-2(n)(2)): every order against the direct-sum DFT of the same samples."""
    f0 = _f0(plan)
    m = NL.measure_harmonics(y, FS, f0, K)
    scale = abs(RF.dft_line(y, RF.zone_fold(f0, FS)[0], FS))
    bad = []
    for o in m.orders:
        fa, direction, _ = RF.zone_fold(o["order"] * f0, FS)
        d = RF.dft_line(y, fa, FS)
        d = d.conjugate() if direction < 0 else d
        if not _ok(complex(*o["complex_amplitude"]), d, scale):
            bad.append(o["order"])
    return bad, m


def test_c_tanh_fixture_lines_against_the_direct_sum_dft_and_the_converged_reference():
    K = 31
    limited = checked = 0
    for drive, bias in ((0.5, 0.0), (2.0, 0.0), (8.0, 0.0), (2.0, 0.3)):
        b, rec = RN.tanh_saturation_coefficients(drive, 1.0, K, bias)
        assert rec.converged and rec.declared_accuracy <= 1e-14
        for plan in (P1, P3):
            for phi in (0.0, 1.3):
                y = S.tanh_saturation(S.coherent_tone(plan[0], plan[1], 1.0, phi), drive, bias)
                bad, m = _check_sampled(y, plan, K)
                assert bad == [], (drive, bias, plan, phi, bad)
                if plan is P3:
                    continue                                       # model level on P1, where no order folds
                for o in m.orders:
                    k = o["order"]
                    if rec.declared_accuracy > EPS_REL * abs(b[k]):
                        limited += 1                               # reference_limited (R2-2(n)): reported, never PASS
                        continue
                    got = (complex(*o["complex_amplitude"]) * np.exp(-1j * k * phi)).real
                    assert abs(got - b[k]) <= EPS_REL * abs(b[k]) + EPS_FLOOR * abs(b[1]) + rec.declared_accuracy, (drive, k)
                    checked += 1
    assert checked > 0 and limited > 0
    even = NL.measure_harmonics(S.tanh_saturation(S.coherent_tone(P1[0], P1[1], 1.0, 0.0), 2.0), FS, _f0(P1), 6)
    assert all(even.orders[k]["status"] == "below_noise_floor" for k in (2, 4, 6))   # odd g: even orders absent
    for args in ((0.0, 0.0), (-1.0, 0.0), (math.inf, 0.0), (1.0, math.nan)):
        with pytest.raises(MeasurementError) as e:
            S.tanh_saturation(np.zeros(4), *args)
        assert e.value.code == errors.BAD_ARGUMENT


def test_c_clipped_quantiser_fixture_sample_level_rule_and_lines():
    step, clip, K = F(1, 2 ** 11), 0.5, 25                         # 12 bits over [-1, 1); clip at half scale
    for plan in (P1, P3):
        for phi in (0.0, 1.3):
            x = S.coherent_tone(plan[0], plan[1], 1.0, phi)
            xc = S.hard_clip(x, clip)
            assert S.threshold_distance(xc, float(step), "mid-tread") >= 1e-9          # R2-2(n)
            y = S.clipped_quantiser(x, clip, float(step))
            for u, v in zip(xc[::7], y[::7]):                      # R3-1: the declared rule, in exact rationals
                assert F(float(v)) == step * math.floor(F(float(u)) / step + F(1, 2))
                assert F(float(v)) != step * (math.floor(F(float(u)) / step) + F(1, 2))
            assert np.max(np.abs(y)) == clip and np.all(np.mod(y / float(step), 1.0) == 0.0)
            bad, m = _check_sampled(y, plan, K)
            assert bad == [], (plan, phi, bad)
    # with this clip level a mid-rise quantiser has the clipped samples exactly on a threshold: not a valid fixture
    assert S.threshold_distance(S.hard_clip(x, clip), float(step), "mid-rise") == 0.0
    for name, spec in S.SPEC_INCREMENT_2.items():
        assert set(spec) == {"equation", "arithmetic", "harmonics", "class"} and callable(getattr(S, name))
        assert spec["class"] == S.CHARACTERISTIC
    assert set(S.SPEC_INCREMENT_2) == {"coherent_two_tone", "tanh_saturation", "clipped_quantiser"}
    assert not set(S.SPEC_INCREMENT_2) & set(S.SPEC)
    with pytest.raises(MeasurementError) as e:
        S.clipped_quantiser(x, 0.0, float(step))
    assert e.value.code == errors.BAD_ARGUMENT
