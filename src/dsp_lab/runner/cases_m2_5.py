"""M2.5 lab self-validation: nonlinear measurement, deterministic criteria (LAB-NL-001 .. 006).

Pinned to the candidate configuration 8.0.0 (default 4.0.0 unchanged; 8.0.0 not promoted). Normative text:
docs/M2_5_PREREGISTRATION.md (criteria A1, A1(D), A2, A4(a), A5(a); Revision 2 grid; Revision 4 R4-1 for the
19 + 20 kHz pair) and docs/M2_5_IMD_FIXTURE_RESOLUTION.md. Deterministic only: these cases draw no random number.
The label root below is reserved for fixtures of this module and is not statistical evidence; it is not used yet.

What is measured is reported as a measurement. A large distortion of a characteristic fixture (waveshaper, clip,
saturation, quantiser) is its declared behaviour and is compared with the declared model; nothing here labels it a
fault. The one defect fixture (D-NL-05, LAB-NL-002) is a defect only because it contradicts its declaration.

Independence: devices are time-domain fixtures (dsp_lab.signals.nonlinear, nonlinear_defects). Expected values
come from the reference library: exact Chebyshev coefficients, the exact two-tone enumeration, exact zone folds,
and the direct-sum sampled DFT (pre-registration R2-2(n): the binding A1 reference of a sampled kink, jump or
transcendental fixture). The production modules use lines.py and analysis/folding.py, never the reference.
Not covered here (stated, not hidden): the model-level closed forms with their alias bounds (analytic tests), the
tanh static curve, A7, and every statistical criterion (scripts/m2_5/binding_evaluation.py).

This module is imported at the end of dsp_lab.runner.cases_m2_1_ca.
"""
from __future__ import annotations

import functools
import hashlib
import json
import math
from fractions import Fraction as Fr
from typing import Any

import numpy as np

from dsp_lab import config
from dsp_lab.analysis import distortion as M1
from dsp_lab.analysis import imd as IMD
from dsp_lab.analysis import nonlinear_lines as NL
from dsp_lab.analysis import static_curve as SC
from dsp_lab.reference import folding as RF
from dsp_lab.reference import nonlinear as RN
from dsp_lab.runner.cases import T
from dsp_lab.runner.cases_m2_1 import exact
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.signals import nonlinear as S
from dsp_lab.signals import nonlinear_defects as SD

CFG = "8.0.0"
SEED_LABEL = "DSP-LAB M2.5 lab cases (deterministic fixtures, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63      # reserved; no draw is made
FS = Fr(48000)
P1, P2, P3 = (2 ** 14, 37), (2 ** 16, 101), (2 ** 14, 1001)                       # (N, cycles), R2-2(m)
PHASES = (0.0, 1.3)
EPS_REL, EPS_FLOOR = 1e-9, 1e-13                                                  # A1 item 3
POLY = {"P-c3": [0, 1, 0, Fr(-1, 5)], "P-a3": [0, 1, Fr(1, 10), Fr(-1, 5)],
        "P-q5": [0, 1, 0, Fr(-1, 3), 0, Fr(1, 5)],
        "P-a5": [Fr(1, 100), 1, Fr(1, 20), Fr(-1, 10), Fr(1, 50), Fr(1, 100)]}
CHEB = {"T3": [0, -3, 0, 4], "T5": [0, 5, 0, -20, 0, 16]}
CLIPS = {"clip 0.9": (0.9, 0.9), "clip 0.5": (0.5, 0.5), "clip 0.1": (0.1, 0.1), "clip (0.6, 0.9)": (0.6, 0.9),
         "clip one-sided 0.3": (0.3, math.inf)}
TANH = {"tanh dA 0.5": (0.5, 0.0), "tanh dA 2": (2.0, 0.0), "tanh dA 8": (8.0, 0.0), "tanh 2(x + 0.3)": (2.0, 0.3)}
J_LINE = ("Pre-registration A1 item 3: |c_hat - c| <= 1e-9 |c| + 1e-13 scale (scale = |c_1|, or max |c_k| without a "
          "fundamental, R2-2(b)); a coherent rectangular fit is exact up to rounding (about 1e-14 |c_1|). The "
          "measured ratio error / tolerance must not exceed 1.")
J_PSI = ("Pre-registration section 1: relative phase within 2(eps_rel + eps_abs/|c_k|) + 2k(eps_rel + "
         "eps_abs/|c_1|), compared where |c_k| >= 1e-4 |c_1| (C3). Ratio error / tolerance <= 1.")
J_THD = ("Pre-registration A2 item 3(a): relative 1e-9, plus the A1 line floor 1e-13 sqrt(K - 1) where the "
         "reference THD is 0 (increment 1, deviation 10). Ratio error / tolerance <= 1.")
J_IMD = ("Pre-registration A4 item 3(a): |c_hat - c| <= 1e-9 |c| + 1e-13 |c(f1)| per product. Ratio error / "
         "tolerance <= 1.")
RATIO = lambda why: T("max", 1.0, "", why)                                        # noqa: E731


def _s(v: Any) -> str:
    return json.dumps(v)


def nlc(case_id: str, title: str, provenance: str):
    return case(case_id, title, area="NL", kind="analytic", dsp_ids=(), provenance=provenance, config=CFG)


def _f0(plan: tuple[int, int]) -> Fr:
    return Fr(plan[1]) * FS / plan[0]


def _wrap(a: float) -> float:
    r = math.remainder(a, 2.0 * math.pi)
    return math.pi if r <= -math.pi else r


def _floats(poly) -> list[float]:
    return [float(v) for v in poly]


def _sampled_reference(y: np.ndarray, plan: tuple[int, int], K: int) -> list[complex]:
    """Unfolded lines c_0..c_K of a sampled capture by the direct-sum DFT at each zone-reflected frequency."""
    out = []
    for k in range(K + 1):
        fa, direction, _ = RF.zone_fold(k * _f0(plan), FS)
        c = RF.dft_line(y, fa, FS)
        out.append(c.conjugate() if direction < 0 and 0 < fa < FS / 2 else c)
    return out


def _compare(m: NL.HarmonicMeasurement, ref: list[complex], K: int) -> dict[str, Any]:
    """Worst line and relative-phase error of one capture, each as a multiple of its tolerance; THD against the
    reference lines."""
    has_fund = abs(ref[1]) > 1e-6 * max(abs(c) for c in ref)
    scale = abs(ref[1]) if has_fund else max(abs(c) for c in ref)
    line = psi = 0.0
    phases = wrong_status = 0
    for o, c in zip(m.orders, ref):
        got = complex(*o["complex_amplitude"])
        line = max(line, abs(got - c) / (EPS_REL * abs(c) + EPS_FLOOR * scale))
        k = o["order"]
        if not has_fund:                                    # R2-2(b): no relative phase is defined (interior orders)
            wrong_status += o["kind"] == "interior" and o["phase_status"] != NL.PHASE_UNDEFINED_NO_FUNDAMENTAL
            continue
        if k < 1 or abs(c) < 1e-4 * scale * (1 + 1e-9):
            continue
        if o["phase_status"] != NL.OK:
            wrong_status += 1
            continue
        want = _wrap(math.atan2(c.imag, c.real) - k * math.atan2(ref[1].imag, ref[1].real))
        tol = 2 * (EPS_REL + EPS_FLOOR * scale / abs(c)) + 2 * k * (EPS_REL + EPS_FLOOR)
        psi = max(psi, abs(_wrap(o["relative_phase_rad"] - want)) / tol)
        phases += 1
    out = {"line": line, "psi": psi, "phases": phases, "wrong_phase_status": int(wrong_status), "lines": K + 1,
           "thd": None, "full_order_status": None}
    if has_fund:
        t = NL.thd(m, K)
        want = math.sqrt(math.fsum(abs(c) ** 2 for c in ref[2:K + 1])) / abs(ref[1])
        out["thd"] = abs(t["thd_ratio"] - want) / (EPS_REL * want + EPS_FLOOR * math.sqrt(max(K - 1, 1)))
        out["full_order_status"] = t["full_order_thd"]["status"]
    return out


def _capture(family: str, name: str, plan: tuple[int, int], phi: float) -> tuple[np.ndarray, int, list[complex] | None]:
    """(samples, K, exact reference or None): the A1 grid of pre-registration section 4 and R2-3."""
    n, c = plan
    if family == "F-NL-01":
        poly, a = name
        x = S.coherent_tone(n, c, a, phi)
        return (S.polynomial(x, _floats(POLY[poly])), len(POLY[poly]) - 1,
                RN.complex_amplitudes(RN.chebyshev_cosine_coefficients(POLY[poly], Fr(a)), phi))
    if family == "F-NL-02":
        poly, a = name
        x = S.coherent_tone(n, c, float(a), phi)
        return (S.polynomial(x, _floats(CHEB[poly])), len(CHEB[poly]) - 1,
                RN.complex_amplitudes(RN.chebyshev_cosine_coefficients(CHEB[poly], a), phi))
    x = S.coherent_tone(n, c, 1.0 if family != "H-NL-01" else 0.9, phi)
    if family == "F-NL-03":
        return S.hard_clip(x, *CLIPS[name]), 41, None
    if family == "F-NL-04":
        return S.tanh_saturation(x, *TANH[name]), 31, None
    if family == "H-NL-01":                                   # 8-bit mid-tread quantiser (step 2^-7), coherent
        return S.quantiser_mid_tread(x, 2.0 ** -7), 25, None
    return S.clipped_quantiser(x, 0.5, 2.0 ** -11), 25, None  # H-NL-03: 12-bit mid-tread after a clip at 0.5


def _grid_items() -> list[tuple[str, Any, tuple[int, int], float]]:
    items: list[tuple[str, Any, tuple[int, int], float]] = []
    for poly in POLY:
        for a in (0.1, 0.3, 0.6, 0.9):
            items += [("F-NL-01", (poly, a), plan, phi) for plan in (P1, P2) for phi in PHASES]
    for poly in CHEB:
        for a in (Fr(1), Fr(1, 2)):
            items += [("F-NL-02", (poly, a), plan, phi) for plan in (P1, P2) for phi in PHASES]
    for fam, names in (("F-NL-03", CLIPS), ("F-NL-04", TANH), ("H-NL-01", ("8-bit",)), ("H-NL-03", ("12-bit",))):
        for name in names:
            items += [(fam, name, plan, phi) for plan in (P1, P2, P3) for phi in PHASES]
    return items


@functools.lru_cache(maxsize=1)
def _grid() -> tuple[dict[str, Any], ...]:
    """The A1 grid measured once (146 captures, 2740 lines); LAB-NL-001 and LAB-NL-003 read it."""
    rows = []
    with config.use(config.load(CFG)):
        for fam, name, plan, phi in _grid_items():
            y, K, ref = _capture(fam, name, plan, phi)
            if ref is None:
                ref = _sampled_reference(y, plan, K)
            ref = list(ref) + [0j] * (K + 1 - len(ref))
            m = NL.measure_harmonics(y, FS, _f0(plan), K, require_fundamental=fam != "F-NL-02")
            row = _compare(m, ref, K)
            row.update({"family": fam, "folded": sum(1 for o in m.plan.orders if o.m != 0),
                        "conjugated": sum(1 for o in m.plan.orders if o.conjugated)})
            rows.append(row)
    return tuple(rows)


FAMILIES = ("F-NL-01", "F-NL-02", "F-NL-03", "F-NL-04", "H-NL-01", "H-NL-03")


@nlc("LAB-NL-001", "A1: harmonic lines and relative phases of the complete noise-free grid (polynomial waveshapers, "
     "Chebyshev shapers with and without a fundamental, hard clips, tanh saturation, 8-bit and clipped 12-bit "
     "quantisers; plans P1, P2 and the folding plan P3; two drive phases) equal their declared models",
     "exact Chebyshev coefficients; direct-sum sampled DFT with exact zone folds (R2-2(n))")
def nl_a1_lines() -> CaseBody:
    rows = _grid()
    checks = [exact("captures", len(rows), 146), exact("lines", sum(r["lines"] for r in rows), 2740)]
    for fam in FAMILIES:
        sel = [r for r in rows if r["family"] == fam]
        checks += [check(f"{fam}: worst line error / tolerance ({len(sel)} captures)", "", max(r["line"] for r in sel),
                         0.0, RATIO(J_LINE), "reference lines"),
                   check(f"{fam}: worst relative-phase error / tolerance "
                         f"({sum(r['phases'] for r in sel)} phases)", "", max(r["psi"] for r in sel), 0.0,
                         RATIO(J_PSI), "reference lines"),
                   exact(f"{fam}: meaningful phases without status ok (or defined phases without a fundamental)",
                         sum(r["wrong_phase_status"] for r in sel), 0)]
    checks += [exact("folded orders exercised (plan P3; R2-2(a): 582)", sum(r["folded"] for r in rows), 582),
               exact("conjugated orders exercised (plan P3; R2-2(a): 326)", sum(r["conjugated"] for r in rows), 326)]
    return CaseBody({"fs": str(FS), "plans": _s([P1, P2, P3]), "phases_rad": _s(PHASES)}, checks, {})


@nlc("LAB-NL-002", "A1(D): a declared linear gain with an undeclared cubic term at -100 dBc (D-NL-05) is measured "
     "correctly, and its third-order line deviates from the declaration by far more than the tolerance",
     "exact Chebyshev coefficients of x + epsilon x^3; the declared model y = x")
def nl_a1_defect() -> CaseBody:
    a = 0.9
    eps = SD.cubic_epsilon_for_level(-100.0, a)
    b = RN.chebyshev_cosine_coefficients([0, 1, 0, Fr(eps)], Fr(a))
    checks = [check("third harmonic of the fixture", "dBc", 20 * math.log10(float(b[3] / b[1])), -100.0,
                    T("abs", 1e-9, "dB", "construction of the fixture (closed form of epsilon)"), "closed form")]
    worst, least = 0.0, math.inf
    for plan in (P1, P2):
        for phi in PHASES:
            m = NL.measure_harmonics(SD.unintended_cubic(S.coherent_tone(plan[0], plan[1], a, phi), eps), FS,
                                     _f0(plan), 3)
            worst = max(worst, _compare(m, RN.complex_amplitudes(b, phi), 3)["line"])
            declared = RN.complex_amplitudes([0, a, 0, 0], phi)
            got = complex(*m.orders[3]["complex_amplitude"])
            least = min(least, abs(got - declared[3]) / (EPS_REL * abs(declared[3]) + EPS_FLOOR * a))
    checks += [check("worst line error / tolerance against the actual device", "", worst, 0.0, RATIO(J_LINE),
                     "exact Chebyshev coefficients"),
               check("least deviation of order 3 from the declared model / tolerance", "", least, 10.0,
                     T("min", 10.0, "", "R2-3: a deviation is exposed when it exceeds the tolerance by a factor "
                                        ">= 10 (computed margin 1.0e8)"), "declared model y = x")]
    return CaseBody({"amplitude": a, "epsilon": eps, "class": SD.DEFECT}, checks, {})


@nlc("LAB-NL-003", "A2: limited-order THD of the grid equals the THD of the reference lines, the full-order value "
     "is labelled an estimate, and on the polynomial fixtures it equals M1 distortion.harmonic-ls revision 1",
     "THD of the reference lines; M1 harmonic-ls (regression boundary, not the accuracy reference)")
def nl_a2_thd() -> CaseBody:
    rows = [r for r in _grid() if r["thd"] is not None]
    checks = [exact("captures with a fundamental", len(rows), 138),
              check("worst THD error / tolerance", "", max(r["thd"] for r in rows), 0.0, RATIO(J_THD),
                    "reference lines"),
              exact("full-order THD statuses", _s(sorted({r["full_order_status"] for r in rows})), _s([NL.ESTIMATE]))]
    cfg = config.active()
    floor, rel = cfg.analyzer_tolerance("thd_floor_ratio"), cfg.analyzer_tolerance("thd_relative")
    worst = 0.0
    for name, poly in POLY.items():
        K = len(poly) - 1
        for amp in (0.1, 0.9):
            y = S.polynomial(S.coherent_tone(P1[0], P1[1], amp, 1.3), _floats(poly))
            new = NL.thd(NL.measure_harmonics(y, FS, _f0(P1), K), K)["thd_ratio"]
            old = M1.measure_distortion(y, 48000.0, f0_hint=float(_f0(P1)), max_harmonic=K, band=(20.0, 20000.0))
            worst = max(worst, abs(new - old.thd_ratio) / (floor + rel * new))
    checks.append(check("A2(b): worst |THD - M1 THD| / M1 tolerance (8 captures)", "", worst, 0.0,
                        RATIO("A2 item 3(b): the M1 tolerances thd_floor_ratio + thd_relative * THD of the active "
                              "configuration."), "M1 distortion.harmonic-ls revision 1"))
    return CaseBody({"plan": _s(P1)}, checks, {})


# ------------------------------------------------------------------------------------------- A4(a): two tones

A_TONE = Fr(2, 5)                                             # A1 = A2 = 0.4 (R2-2(k))
PHI2 = (0.4, 1.1)                                             # rad (R2-2(k))
LAYOUTS = {"bins 263 + 331 (48 kHz)": (Fr(48000), 4096, 263, 331, A_TONE, A_TONE),
           "SMPTE frequencies (48 kHz)": (Fr(48000), 4096, 5, 597, A_TONE,
                                          Fr(float(A_TONE) * 10.0 ** (-12.0 / 20.0))),
           "19 + 20 kHz at 192 kHz": (Fr(192000), 3840, 380, 400, A_TONE, A_TONE),
           "19 + 20 kHz at 48 kHz": (Fr(48000), 960, 380, 400, A_TONE, A_TONE)}


def _two_tone(layout: tuple, poly: list, q: int) -> dict[str, Any]:
    """Measure one two-tone capture and compare every product with the exact enumeration."""
    fs, n, c1, c2, a1, a2 = layout
    f1, f2 = Fr(c1) * fs / n, Fr(c2) * fs / n
    truth = {(p.m1, p.m2): p.amplitude for p in RN.two_tone_products(poly, f1, f2, a1, a2, PHI2[0], PHI2[1], q,
                                                                     True)}
    y = S.polynomial(S.coherent_two_tone(n, c1, c2, float(a1), float(a2), *PHI2), _floats(poly))
    m = IMD.measure_products(y, fs, f1, f2, q)
    groups: dict[Fr, list[tuple[int, int]]] = {}
    folded: dict[Fr, complex] = {}
    for p in m.plan.products:
        fa, direction, _ = RF.zone_fold(p.frequency_hz, fs)
        c = truth.get((p.m1, p.m2), 0j)
        edge = fa == 0 or 2 * fa == fs
        folded[fa] = folded.get(fa, 0j) + (complex(c.real, 0.0) if edge else (c.conjugate() if direction < 0 else c))
        groups.setdefault(fa, []).append((p.m1, p.m2))
    scale = abs(truth[(1, 0)])
    out = {"line": 0.0, "sum": 0.0, "compared": 0, "collided_products": 0, "colliding_lines": 0, "attributed": 0,
           "wrong_structure": 0, "nyquist": 0, "conjugated_compared": 0, "labels_wrong": 0}
    out["colliding_lines"] = sum(1 for g in groups.values() if len(g) > 1)
    for r, p in zip(m.products, m.plan.products):
        key = (p.m1, p.m2)
        c = truth.get(key, 0j)
        fa = RF.zone_fold(p.frequency_hz, fs)[0]
        out["labels_wrong"] += (r["order"] != abs(p.m1) + abs(p.m2) or Fr(r["frequency_hz"]) != p.m1 * f1 + p.m2 * f2
                                or Fr(r["observed_hz"]) != fa)
        if len(groups[fa]) > 1:
            out["collided_products"] += 1
            out["attributed"] += len(r.get("attributed_products", [None]))
            out["wrong_structure"] += (r["status"] != NL.COLLISION_UNRESOLVED or r["complex_amplitude"] is not None
                                       or sorted(tuple(k) for k in r["contributors"]) != sorted(groups[fa]))
            s = folded[fa]
            out["sum"] = max(out["sum"], abs(r["observed_line"]["amplitude"] - abs(s))
                             / (EPS_REL * abs(s) + EPS_FLOOR * scale))
        elif 2 * fa == fs:
            out["nyquist"] += 1
            out["wrong_structure"] += r["status"] != NL.NOT_IDENTIFIABLE
        else:
            got = complex(*r["complex_amplitude"])
            want = complex(c.real, 0.0) if key == (0, 0) else c
            out["line"] = max(out["line"], abs(got - want) / (EPS_REL * abs(want) + EPS_FLOOR * scale))
            out["compared"] += 1
            out["conjugated_compared"] += bool(p.conjugated and abs(c.imag) > 1e-6 * abs(c) > 0)
    return out


@nlc("LAB-NL-004", "A4(a): every intermodulation product to order 5 of three polynomial waveshapers on the two "
     "collision-free layouts and on 19 + 20 kHz at 192 kHz equals the exact enumeration; the one colliding line at "
     "192 kHz is reported unresolved with its contributors and no attribution",
     "reference two_tone_products (exact rationals) with exact zone folds")
def nl_a4_products() -> CaseBody:
    checks = []
    for lname in ("bins 263 + 331 (48 kHz)", "SMPTE frequencies (48 kHz)", "19 + 20 kHz at 192 kHz"):
        res = [_two_tone(LAYOUTS[lname], POLY[p], 5) for p in ("P-c3", "P-q5", "P-a5")]
        at192 = lname.endswith("192 kHz")
        checks += [check(f"{lname}: worst product error / tolerance ({sum(r['compared'] for r in res)} products)",
                         "", max(r["line"] for r in res), 0.0, RATIO(J_IMD), "exact enumeration"),
                   exact(f"{lname}: products per capture", _s(sorted({r['compared'] + r['collided_products']
                                                                      + r['nyquist'] for r in res})), _s([31])),
                   exact(f"{lname}: colliding lines per capture", _s(sorted({r["colliding_lines"] for r in res})),
                         _s([1 if at192 else 0])),
                   exact(f"{lname}: attributions inside a collision", sum(r["attributed"] for r in res), 0),
                   exact(f"{lname}: wrong status or contributors", sum(r["wrong_structure"] for r in res), 0),
                   exact(f"{lname}: wrong order, frequency or observed frequency",
                         sum(r["labels_wrong"] for r in res), 0)]
        if at192:
            checks += [check(f"{lname}: worst |observed colliding line| error / tolerance", "",
                             max(r["sum"] for r in res), 0.0, RATIO(J_IMD), "coherent sum of the exact products"),
                       exact(f"{lname}: products at Nyquist per capture (not identifiable)",
                             _s(sorted({r["nyquist"] for r in res})), _s([1])),
                       exact(f"{lname}: folded and conjugated products compared (P-a5; R4-1: (2, 3), (1, 4), "
                             "(0, 5))", res[2]["conjugated_compared"], 3)]
    return CaseBody({"amplitudes": "0.4, 0.4 (SMPTE layout: high tone 12 dB lower)", "phases_rad": _s(PHI2)},
                    checks, {})


@nlc("LAB-NL-005", "A4(a), Revision 4 R4-1: 19 + 20 kHz at 48 kHz is measured to order 3 on the cubic P-a3 (two "
     "colliding lines, unresolved, no attribution), and the plan is refused at orders 4 and 5, where a tone would "
     "share its bin with another product",
     "exact collision computation (results/m2.5/imd_fixture_collisions.json); exact enumeration")
def nl_a4_close_pair() -> CaseBody:
    lay = LAYOUTS["19 + 20 kHz at 48 kHz"]
    fs, n, c1, c2 = lay[:4]
    f1, f2 = Fr(c1) * fs / n, Fr(c2) * fs / n
    r = _two_tone(lay, POLY["P-a3"], 3)
    plan = IMD.product_plan(f1, f2, fs, n, 3)
    checks = [exact("products", r["compared"] + r["collided_products"] + r["nyquist"], 13),
              exact("colliding lines", r["colliding_lines"], 2),
              exact("collision groups", _s(sorted(sorted(list(k) for k in g) for g in plan.collisions)),
                    _s([[[1, 1], [3, 0]], [[2, 0], [2, 1]]])),
              exact("products in collisions", r["collided_products"], 4),
              exact("attributions inside a collision", r["attributed"], 0),
              exact("wrong status or contributors", r["wrong_structure"], 0),
              check("worst product error / tolerance (9 products)", "", r["line"], 0.0, RATIO(J_IMD),
                    "exact enumeration"),
              check("worst |observed colliding line| error / tolerance", "", r["sum"], 0.0, RATIO(J_IMD),
                    "coherent sum of the exact products"),
              exact("folded and conjugated products compared ((0, 2))", r["conjugated_compared"], 1)]
    for q in (4, 5):
        checks.append(expect_error(f"plan at order {q} (a tone in a collision group)",
                                   lambda q=q: IMD.product_plan(f1, f2, fs, n, q), IMD.NONLINEAR_PLAN_INFEASIBLE,
                                   "interface specification section 2"))
        checks.append(expect_error(f"fixture plan at order {q}",
                                   lambda q=q: S.coherent_two_tone_plan(fs, n, c1, c2, q),
                                   S.NONLINEAR_PLAN_INFEASIBLE, "interface specification section 6"))
    return CaseBody({"fs": str(fs), "n": n, "bins": _s([c1, c2]), "device": "P-a3", "max_order": 3}, checks, {})


# ---------------------------------------------------------------------------------------- A5(a): static curve

LEVELS_21 = [10.0 ** (-d / 20.0) for d in range(60, -1, -3)]


def _fc_point(levels_db: list[float], gains_db: list[float], drop: float = 1.0) -> float:
    """Level (dB) at which the monotone cubic of gain against level crosses -drop: Fritsch-Carlson slopes (mean of
    the adjacent secants, 0 at a sign change, limited to the circle of radius 3) written here, independently of
    the production interpolant, and applied to reference gains."""
    x, y, n = levels_db, gains_db, len(levels_db)
    h = [x[i + 1] - x[i] for i in range(n - 1)]
    d = [(y[i + 1] - y[i]) / h[i] for i in range(n - 1)]
    m = [d[0]] + [(d[i - 1] + d[i]) / 2 if d[i - 1] * d[i] > 0 else 0.0 for i in range(1, n - 1)] + [d[-1]]
    for i in range(n - 1):
        if d[i] == 0:
            m[i] = m[i + 1] = 0.0
        else:
            r = math.hypot(m[i] / d[i], m[i + 1] / d[i])
            if r > 3:
                m[i], m[i + 1] = 3 * m[i] / r, 3 * m[i + 1] / r

    def value(i: int, t: float) -> float:
        return ((1 + 2 * t) * (1 - t) ** 2 * y[i] + t * (1 - t) ** 2 * h[i] * m[i]
                + t * t * (3 - 2 * t) * y[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])

    i = next(j for j in range(1, n) if y[j] <= -drop) - 1
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if value(i, mid) > -drop else (lo, mid)
    return x[i] + 0.5 * (lo + hi) * h[i]


@nlc("LAB-NL-006", "A5(a): static curve, compression gain and 1 dB point of a cubic waveshaper (no truncation) and "
     "of a hard clip at 0.5 (certified truncation bound) over 21 levels equal their declared models; the curve is "
     "given only after the memory tests report no memory",
     "the curve g itself; exact Chebyshev gains; direct-sum DFT gains of the sampled clip; certified decay bound")
def nl_a5_curve() -> CaseBody:
    f0 = _f0(P1)
    checks = []
    V = RN.clip_derivative_variation(1.0, 0.5, 0.5)
    t_clip = math.fsum(RN.coefficient_decay_bound(V, k, "kink") for k in range(42, 20001)) + V / (math.pi * 20000)
    devices = {"P-c3": (lambda x: S.polynomial(x, _floats(POLY["P-c3"])), 3, 0.0,
                        lambda x: x - 0.2 * x ** 3),
               "clip 0.5": (lambda x: S.hard_clip(x, 0.5), 41, t_clip, lambda x: np.clip(x, -0.5, 0.5))}
    for name, (g, K, bound, curve) in devices.items():
        tones = [S.coherent_tone(P1[0], P1[1], a, 1.3) for a in LEVELS_21]
        sweep = SC.level_sweep([SC.LevelCapture(a, g(x)) for a, x in zip(LEVELS_21, tones)], FS, f0, K)
        mem = SC.memory_tests(sweep, truncation_bound=bound)
        cv = SC.static_curve(sweep, mem)
        x = np.array(cv.x)
        true = curve(x)
        err = float(np.max(np.abs(np.array(cv.g) - true)))
        tol = bound + 1e-9 * float(np.max(np.abs(true)))
        gains = [abs(RF.dft_line(g(t), f0, FS)) / a for a, t in zip(LEVELS_21, tones)]
        cp = SC.compression(sweep)
        worst_gain = max(abs(row["gain"] - g_ref) / (1e-9 * g_ref) for row, g_ref in zip(cp.levels, gains))
        want = _fc_point([20 * math.log10(a) for a in LEVELS_21], [20 * math.log10(v / gains[0]) for v in gains])
        checks += [exact(f"{name}: memory tests", mem.status, SC.MEMORY_NOT_DETECTED),
                   exact(f"{name}: curve status", cv.status, "ok"),
                   check(f"{name}: max |g_hat - g| / (T_K + 1e-9 max |g|)", "", err / tol, 0.0,
                         RATIO("A5 item 3(a): the Chebyshev identity is exact on [-A, A]; the only errors are the "
                               "certified truncation T_K and the A1 measurement error."), "the declared curve"),
                   check(f"{name}: worst error of G(A) = |c_1| / A, relative to 1e-9 (21 levels)", "", worst_gain, 0.0,
                         RATIO("A5 item 3(a): G per level within the A1 tolerance (relative 1e-9)."),
                         "direct-sum DFT of the same samples (R2-2(n))"),
                   exact(f"{name}: 1 dB point status", cp.status, "ok")]
        point = cp.compression_point["input_level_db"]
        checks.append(check(f"{name}: 1 dB point against an independent monotone-cubic evaluation", "dB", point, want,
                            T("abs", 1e-8, "dB", "A5 item 3(a): relative 1e-9 on the level of the point; as an "
                                                 "absolute bound in dB, 1e-8 (increment 1)."),
                            "Fritsch-Carlson interpolation of the reference gains, written in this module"))
    return CaseBody({"plan": _s(P1), "levels_db": "-60 .. 0 in 3 dB steps"}, checks, {})

