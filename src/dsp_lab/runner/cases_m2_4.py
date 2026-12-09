"""M2.4 lab self-validation: resampling and sample-rate conversion (LAB-RS-*), deterministic criteria only.

Pinned to the candidate configuration 8.0.0 (default 4.0.0 unchanged; 8.0.0 not promoted), as Stage D does.
Normative: docs/M2_4_PREREGISTRATION.md (AC-RS-2, 3, 4, 5, 6, 9; Revision 2 R2-1; Revision 4 R4-2 and R4-5 step 3).
The statistical statements (AC-RS-8) are NOT here: they belong to scripts/m2_4/binding_evaluation.py.

Independence: devices are time-domain direct sums (dsp_lab.signals.resamplers); expected values come from the
reference library (reference.kernels, reference.multirate, reference.folding); the production module
dsp_lab.analysis.resampling never imports either. No verdict is produced by the production module: every check
below is made here, in the lab case.

Not covered by a lab case (docs/M2_4_PREREGISTRATION.md R4-2): LAB-RS-005 at full size, LAB-RS-009, LAB-RS-010 to
012 (their deterministic checks are tests F1 to F4 of tests/analytic/test_m2_4_production_increment_2.py),
LAB-RS-013, LAB-RS-014, N02, N07, N08, N10, H01, H04, H05. A criterion with a part that is not runnable is
UNEVALUATED, never PASS.

Heritage (fixtures LAB-RS-H02, H03; registered as LAB-RSH-002, LAB-RSH-003 because the report schema's case
identifier pattern is LAB-<LETTERS>-<digits>): characteristic behaviour is measured against its own declared kernel and is never
classed as a defect; the defect cases (LAB-RS-N*) are separate.

No random number is drawn. SEED_LABEL names the fixture label of this module (not statistical evidence); the
"noise reference" of LAB-RS-N09 is a declared deterministic Weyl sequence.

This module is imported at the end of dsp_lab.runner.cases_m2_1_ca.
"""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction as Fr
from typing import Any, Callable

import numpy as np

from dsp_lab import errors
from dsp_lab.analysis import resampling as RS
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import folding as RF, kernels as K, multirate as MR
from dsp_lab.runner.cases import T
from dsp_lab.runner.cases_m2_1 import exact
from dsp_lab.runner.framework import CaseBody, case, check, expect_error
from dsp_lab.signals import resamplers as R

CFG = "8.0.0"
FS_IN = Fr(48000)
EPS_REL = 1e-9                       # AC-RS-2 (R2-C2): 10 x GUARD_RELATIVE_ACCURACY
GAP_DB = 0.01                        # AC-RS-4 certificate_max_gap_db (R4-1: stands unchanged for every band)
SETTINGS = dict(grid_cells_per_lobe=128, taylor_order=6, refinement_candidates=32)        # R4-1, recorded
MAX_DENOMINATOR = 1000
SEED_LABEL = "DSP-LAB M2.4 lab cases (deterministic fixtures, not statistical evidence)"
SEED = int(hashlib.sha256(SEED_LABEL.encode()).hexdigest()[:16], 16) % 2**63       # 3126500631285872118; unused
T3 = ((3, 0.5, 0.3), (5, 0.25, -1.1), (6, 0.125, 2.0))
J_LINE = ("AC-RS-2 with the R2-1 rule, decided exactly by reference.multirate.per_line_check: eps_rel = 1e-9, "
          "eps_abs = eps_ref + eps_meas (a-priori rounding of device, line read and prediction, factor 2)")


def _s(v: Any) -> str:
    return json.dumps(v)


def rs(case_id: str, title: str, provenance: str, kind: str = "analytic"):
    return case(case_id, title, area="RS", kind=kind, dsp_ids=(), provenance=provenance, config=CFG)


def decl(L: int, M: int) -> RS.ConverterDeclaration:
    return RS.declare_ratio(FS_IN, FS_IN * L / M, max_ratio_denominator=MAX_DENOMINATOR)


def kaiser_sinc(L: int, n: int, beta: float, cutoff: float) -> tuple[np.ndarray, int]:
    """Declared fixture taps (the construction of the round-3 templates); expected values use the taps."""
    c = (n - 1) // 2
    j = np.arange(-c, c + 1)
    return L * 2 * cutoff * np.sinc(2 * cutoff * j) * np.kaiser(n, beta), -c


def poly(taps: np.ndarray, j0: int, L: int, M: int) -> Callable[[np.ndarray], np.ndarray]:
    return lambda x: R.mock_polyphase(x, taps, j0, L, M, x.size * L // M)


# ------------------------------------------------------------------------------------------------ route B helpers

def predicted(tones, n_in: int, L: int, M: int, taps: np.ndarray, j0: int) -> dict[int, complex]:
    """Expected output lines by bin: kernels.lm_image_components folded by the C16 zone reflection (conjugate for a
    negative residual, real part on DC and Nyquist, coherent sums)."""
    fs_out = FS_IN * L / M
    n_out = n_in * L // M
    out: dict[int, complex] = {}
    for c, a, phi in tones:
        cs = K.lm_image_components(Fr(c, n_in) * FS_IN, FS_IN, L, M, taps, j0=j0, amplitude=a, phase_rad=phi)
        for comp in cs.components:
            fa, direction, _ = RF.zone_fold(comp.frequency_hz, fs_out)
            s = complex(comp.amplitude)
            v = complex(s.real, 0.0) if (fa == 0 or 2 * fa == fs_out) else (s.conjugate() if direction < 0 else s)
            b = fa * n_out / fs_out
            if b.denominator != 1:
                raise ValueError("predicted line off the output grid")
            out[int(b)] = out.get(int(b), 0j) + v
    return out


def measure(L: int, M: int, u: int, tones, render: Callable[[np.ndarray], np.ndarray], *, noise=None,
            weights: str = "rectangular", collisions_intended: bool = False):
    d = decl(L, M)
    plan = RS.plan_converter_stimulus(d, [c for c, _, _ in tones], u, collisions_intended=collisions_intended)
    y = render(R.tone_input(M * u, list(tones)))
    return RS.component_lines(y, plan, d, settle_out_samples=0, noise_reference=noise, weights=weights), plan


def per_line(ls: RS.ComponentLineSet, plan: RS.ConverterPlan, L: int, M: int, u: int, tones, taps: np.ndarray,
             j0: int) -> dict[str, Any]:
    """Every bin of the record through multirate.per_line_check (R2-1). Returns counts and the AC-RS-2 rule parts."""
    taps = np.asarray(taps, dtype=np.float64)
    pred = predicted(tones, M * u, L, M, taps, j0)
    n_out = L * u
    s_x = sum(abs(a) for _, a, _ in tones)
    habs = np.abs(taps)
    branch = max(math.fsum(habs[(np.arange(habs.size) + j0) % L == r]) for r in range(L))
    fir = K.fir_response_error_bound(taps)
    device = R.device_rounding_bound("mock_polyphase", taps, L, j0, tones)
    amp = {t: abs(a) for t, (_, a, _) in enumerate(tones)}
    counts = {"pass": 0, "reference_limited": 0, "fail": 0}
    failed, intended_ok, worst = [], True, 0.0
    for ln in ls.lines:
        read = max(K._gamma(n_out + 16) * 2 * branch * s_x, ln.amplitude_numerical_bound)
        total = 2.0 * (device + read + s_x * fir)
        planned = ln.output_bin in pred
        e_ref = math.fsum(amp[t] / L * fir for t, _ in ln.contributors) if planned else 0.0
        res = MR.per_line_check(ln.amplitude_complex, pred.get(ln.output_bin), eps_rel=EPS_REL,
                                eps_abs_reference=e_ref, eps_abs_measurement=total - e_ref)
        counts[res["status"]] += 1
        worst = max(worst, abs(ln.amplitude_complex - pred.get(ln.output_bin, 0j)))
        if res["status"] == "fail":
            failed.append((ln.output_bin, ln.kind))
        if "intended" in ln.contributor_kinds and len(ln.contributors) == 1 and res["status"] != "pass":
            intended_ok = False
    return {"counts": counts, "failed": failed, "intended_all_pass": intended_ok, "largest_abs_deviation": worst,
            "bins": [ln.output_bin for ln in ls.lines] == list(range(n_out // 2 + 1)),
            "planned_bins_agree": set(pred) == {c.output_bin for c in plan.components}}


def line_checks(tag: str, res: dict[str, Any]) -> list:
    return [exact(f"{tag}: every output bin 0..N/2 is in the record exactly once", _s(res["bins"]), _s(True)),
            exact(f"{tag}: planned bins equal the bins of the reference prediction", _s(res["planned_bins_agree"]),
                  _s(True), ref_name="reference lm_image_components, zone fold"),
            exact(f"{tag}: lines and empty bins with status fail", res["counts"]["fail"], 0, why=J_LINE,
                  ref_name="reference.multirate.per_line_check"),
            exact(f"{tag}: every intended line has status pass (R2-1 rule b)", _s(res["intended_all_pass"]),
                  _s(True), why=J_LINE, ref_name="reference.multirate.per_line_check")]


def plan_bins_agree(L: int, M: int, u: int, bins) -> bool:
    plan = RS.plan_converter_stimulus(decl(L, M), list(bins), u, collisions_intended=True)
    for t, c in enumerate(bins):
        ref = sorted((int(r["bin"]), bool(r["conjugated"])) for r in MR.tone_output_bins(c, L, M, u))
        mine = sorted((p.output_bin, bool(p.conjugated)) for p in plan.components if p.tone == t)
        if ref != mine:
            return False
    return True


# ------------------------------------------------------------------------------------------------ route A helpers

def impulse_capture(converter, taps: np.ndarray, j0: int, L: int, M: int, positions) -> np.ndarray:
    last = (max(positions) * L + j0 + taps.size - 1) // M
    n_in = M * (-(-(last + 2) * M // L) // M + 1)
    x = np.zeros(n_in)
    x[list(positions)] = 1.0
    return converter(x, taps, j0, L, M, n_in * L // M)


def route_a(L: int, M: int, taps: np.ndarray, j0: int, converter=R.mock_polyphase, spaced: bool = True):
    taps = np.asarray(taps, dtype=np.float64)
    off = max(0, -(j0 // L)) + 1
    if spaced:
        pos, _ = MR.spaced_impulse_positions(L, M, taps.size)
        sets = [[p + off * M for p in pos]]
    else:
        sets = [[off + q] for q in range(M)]
    caps = [impulse_capture(converter, taps, j0, L, M, s) for s in sets]
    rec = RS.recover_prototype(caps, decl(L, M), impulse_positions_in_samples=sets, j0_high_rate_samples=j0,
                               taps_len=taps.size)
    return rec, caps, sets


def route_a_checks(tag: str, L: int, M: int, taps: np.ndarray, j0: int) -> list:
    out = []
    for spaced in (True, False):
        how = "one spaced capture" if spaced else f"{M} separate captures"
        rec, caps, sets = route_a(L, M, taps, j0, spaced=spaced)
        cov = MR.phase_coverage([p for s in sets for p in s], L, M)
        out += [exact(f"{tag}, {how}: recovered taps equal the declared taps bitwise",
                      _s(rec.taps.tobytes() == np.asarray(taps, dtype=np.float64).tobytes()), _s(True),
                      why="AC-RS-3: one non-zero product by 1.0 per output sample (REF-PROTO, an index identity)",
                      ref_name="declared taps; reference.multirate.prototype_index"),
                exact(f"{tag}, {how}: phase coverage", str(rec.phase_coverage), "1",
                      why="AC-RS-3: coverage = 1 exactly", ref_name="reference.multirate.phase_coverage"),
                exact(f"{tag}, {how}: coverage equals the reference", _s(rec.phase_coverage == cov),
                      _s(True), ref_name="reference.multirate.phase_coverage")]
        if spaced:
            ref_taps, _ = MR.recover_prototype(caps[0], sets[0], L, M, j0, len(taps))
            out.append(exact(f"{tag}, {how}: equal to reference.multirate.recover_prototype bitwise",
                             _s(rec.taps.tobytes() == ref_taps.tobytes()), _s(True),
                             ref_name="reference.multirate.recover_prototype"))
    return out


def latency_checks(tag: str, L: int, M: int, taps: np.ndarray, j0: int) -> list:
    rec, _, _ = route_a(L, M, taps, j0)
    lat = RS.latency(rec, None, decl(L, M))
    ref = MR.linear_phase_prototype_latency(len(taps), j0, L=L, M=M, fs_in_hz=FS_IN)
    same = all(getattr(lat, f) == ref[f] for f in ("latency_in_samples", "latency_out_samples",
                                                   "latency_high_rate_samples", "latency_s"))
    return [exact(f"{tag}: latency equals the reference in all four C15 units (exact rationals)", _s(same), _s(True),
                  why="AC-RS-5: declared latency, exact rational equality in all four units",
                  ref_name="reference.multirate.linear_phase_prototype_latency")]


# ------------------------------------------------------------------------------------------------ band helpers

def band(name: str, kind: str, lo, hi) -> RS.BandSpec:
    return RS.BandSpec(name, kind, Fr(lo), Fr(hi))


def band_checks(tag: str, taps: np.ndarray, L: int, bands) -> tuple[list, dict[str, Any]]:
    figs = RS.band_figures(taps, bands, L=L, **SETTINGS)
    out, rec = [], {}
    for f, b in zip(figs, bands):
        ref = K.certified_power_bound(taps, (float(b.lo_cycles_per_high_rate_sample),
                                             float(b.hi_cycles_per_high_rate_sample)))
        e0_ref = ref.record["rounding_bounds"][0]
        e0 = f.rounding_term_power_re_l2 * L ** 2
        inside = f.refined_max_power <= f.certified_upper_power and f.refined_min_power >= f.certified_lower_power
        mutual = (f.certified_upper_power >= ref.grid_max - e0_ref and ref.upper >= f.refined_max_power - e0
                  and f.certified_lower_power <= ref.grid_min + e0_ref and ref.lower <= f.refined_min_power + e0)
        out += [exact(f"{tag}, {f.name}: refined extrema inside the production certificate", _s(bool(inside)),
                      _s(True), why="AC-RS-4: refined <= certificate"),
                exact(f"{tag}, {f.name}: production and reference certificates each enclose the other's refined "
                      "value", _s(bool(mutual)), _s(True), why="AC-RS-4 mutual enclosure, each side with its own "
                      "rounding term", ref_name="reference.kernels.certified_power_bound"),
                check(f"{tag}, {f.name}: certificate gap", "dB", f.gap_db, 0.0,
                      T("max", GAP_DB, "dB", "AC-RS-4 certificate_max_gap_db = 0.01 dB at the default grid; "
                                             "Revision 4 R4-1: the limit stands unchanged for every band"),
                      "production certificate")]
        rec[f.name] = {"kind": f.kind, "refined_extremum_db": f.refined_extremum_db,
                       "certified_bound_db": f.certified_bound_db, "gap_db": f.gap_db, "status": f.status}
    dc = float(sum(Fr(float(v)) for v in taps)) / L
    out.append(check(f"{tag}: DC gain over L", "", figs[0].dc_gain_over_L, dc,
                     T("abs", math.ulp(dc), "", "AC-RS-4: exact rational sum of the taps, one division: 1 ulp"),
                     "exact rational sum"))
    return out, rec


# ================================================================================================= correct converters

HB2 = kaiser_sinc(2, 65, 10.0, 0.25)                 # 2x half-band windowed sinc (Nyquist(2))
KS4 = kaiser_sinc(4, 129, 10.0, 0.45 / 4)            # KS-2 design shape, 129 taps
KS32 = kaiser_sinc(3, 97, 10.0, 0.45 / 3)
KS23 = kaiser_sinc(2, 65, 10.0, 0.5 / 3)


@rs("LAB-RS-001", "2x half-band windowed-sinc interpolator: prototype recovered bitwise with full phase coverage "
    "(route A), exact latency in the four C15 units, every output line within the per-line rule (route B), and "
    "the input samples preserved (Nyquist(2) residual)", "declared taps; reference multirate and kernels")
def rs_interpolator_2x() -> CaseBody:
    taps, j0 = HB2
    checks = route_a_checks("2/1", 2, 1, taps, j0) + latency_checks("2/1", 2, 1, taps, j0)
    ls, plan = measure(2, 1, 32, T3, poly(taps, j0, 2, 1))
    res = per_line(ls, plan, 2, 1, 32, T3, taps, j0)
    checks += line_checks("2/1, three tones", res)
    nyq = MR.nyquist_taps_residual(taps, j0, 2, 0)
    checks.append(exact("Nyquist(2): centre tap of the declared taps", nyq["centre_tap"], 1.0,
                        why="L 2c sinc(0) kaiser(centre) = 1 exactly for c = 1/4, L = 2",
                        ref_name="reference.multirate.nyquist_taps_residual"))
    checks.append(check("Nyquist(2) residual: largest off-centre tap on the input grid", "",
                        nyq["max_abs_off_centre_tap"], 0.0,
                        T("abs", 1e-15, "", "sinc(j/2) at even j is sin(pi j/2)/(pi j/2) evaluated in float64: "
                                            "|sin(k pi)| <= k pi u, times the window <= 1; bound 1e-15 for |j| <= "
                                            "32"), "reference.multirate.nyquist_taps_residual"))
    return CaseBody({"L": 2, "M": 1, "u": 32, "taps": 65, "tones": _s(T3)}, checks, {},
                    measurements={"line_status_counts": res["counts"],
                                  "largest_abs_line_deviation": res["largest_abs_deviation"]})


@rs("LAB-RS-002", "2x decimator with the same filter and tones above fs_out/2: decimation aliases are classed "
    "decimation_alias and match the reference per line; prototype recovered bitwise", "reference lm_image_components")
def rs_decimator_2x() -> CaseBody:
    taps, j0 = kaiser_sinc(1, 65, 10.0, 0.25)
    tones = ((3, 0.5, 0.3), (40, 0.25, -1.1), (50, 0.125, 2.0))          # N_in = 128: bins 40 and 50 are above 32
    checks = route_a_checks("1/2", 1, 2, taps, j0)
    ls, plan = measure(1, 2, 64, tones, poly(taps, j0, 1, 2))
    res = per_line(ls, plan, 1, 2, 64, tones, taps, j0)
    kinds = {ln.output_bin: ln.kind for ln in ls.lines}
    checks += line_checks("1/2", res)
    checks += [exact("tone 40 folds to output bin 24, class decimation_alias", kinds[24], RS.DECIMATION_ALIAS),
               exact("tone 50 folds to output bin 14, class decimation_alias", kinds[14], RS.DECIMATION_ALIAS),
               exact("tone 3 stays on bin 3, class intended", kinds[3], RS.INTENDED),
               exact("plan bins and conjugation equal the reference", _s(plan_bins_agree(1, 2, 64, [3, 40, 50])),
                     _s(True), ref_name="reference.multirate.tone_output_bins")]
    return CaseBody({"L": 1, "M": 2, "u": 64, "taps": 65, "tones": _s(tones)}, checks, {},
                    measurements={"line_status_counts": res["counts"]})


@rs("LAB-RS-003", "4x Kaiser-sinc interpolator, 129 taps: certified passband ripple and stopband level enclose the "
    "refined extrema, agree with the reference certificate, and the certificate gap is at most 0.01 dB",
    "reference certified_power_bound (Taylor-Bernstein, direct sums)")
def rs_band_figures() -> CaseBody:
    taps, j0 = KS4
    bands = [band("passband", "passband", 0, Fr(1, 16)), band("stopband", "stopband", Fr(3, 16), Fr(1, 2))]
    checks, rec = band_checks("4/1, 129 taps", taps, 4, bands)
    c2, rec2 = band_checks("3/2, 97 taps", KS32[0], 3, [band("passband", "passband", 0, Fr(1, 10)),
                                                         band("stopband", "stopband", Fr(1, 4), Fr(1, 2))])
    checks += c2 + route_a_checks("4/1", 4, 1, taps, j0)
    return CaseBody({"settings": _s(SETTINGS)}, checks, {}, measurements={"4_1": rec, "3_2": rec2})


@rs("LAB-RS-004", "3/2 and 2/3 polyphase converters: every output line within the per-line rule, plan bins equal "
    "the reference, prototype recovered bitwise; a planned collision is reported collision_unresolved with the "
    "complete contributor list and its coherent sum matches the reference (AC-RS-9)",
    "reference lm_image_components, tone_output_bins, plan_collisions")
def rs_rational() -> CaseBody:
    checks, meas = [], {}
    for tag, L, M, u, tones, (taps, j0) in (("3/2", 3, 2, 32, T3, KS32),
                                             ("2/3", 2, 3, 32, ((32, 0.5, 0.3), (1, 0.25, -1.1), (2, 0.125, 0.9)),
                                              KS23)):
        for w in ("rectangular", "hann"):
            ls, plan = measure(L, M, u, tones, poly(taps, j0, L, M), weights=w)
            res = per_line(ls, plan, L, M, u, tones, taps, j0)
            checks += line_checks(f"{tag}, {w}", res)
            meas[f"{tag} {w}"] = res["counts"]
        checks.append(exact(f"{tag}: plan bins and conjugation equal the reference",
                            _s(plan_bins_agree(L, M, u, [c for c, _, _ in tones])), _s(True),
                            ref_name="reference.multirate.tone_output_bins"))
        checks += route_a_checks(tag, L, M, taps, j0) + latency_checks(tag, L, M, taps, j0)
    # planned collision: u = 32, tones 3 and 29 (3 = -29 mod 32)
    tones = ((3, 0.5, 0.3), (29, 0.25, -1.1))
    taps, j0 = KS32
    ls, plan = measure(3, 2, 32, tones, poly(taps, j0, 3, 2), collisions_intended=True)
    res = per_line(ls, plan, 3, 2, 32, tones, taps, j0)
    ref = MR.plan_collisions([3, 29], 32)
    by_bin: dict[int, list[tuple[int, int]]] = {}
    for p in plan.components:
        by_bin.setdefault(p.output_bin, []).append((p.tone, p.image_index))
    shared = {b: sorted(v) for b, v in by_bin.items() if len(v) > 1}
    flagged = {ln.output_bin: sorted(ln.contributors) for ln in ls.lines if ln.status == RS.COLLISION_UNRESOLVED}
    checks += [exact("collision: the reference plan reports a collision", _s(bool(ref["pairs"])), _s(True),
                     ref_name="reference.multirate.plan_collisions"),
               exact("collision: the production plan reports the same colliding tone sets (as input bins)",
                     _s(sorted(sorted(plan.tone_bins[t] for t in g) for g in plan.collisions)),
                     _s(sorted(sorted(p) for p in ref["pairs"])),
                     ref_name="reference.multirate.plan_collisions"),
               exact("collision: every shared bin is collision_unresolved with the complete contributor list",
                     _s(flagged == shared and bool(shared)), _s(True),
                     why="AC-RS-9: 100 % reported as collision_unresolved, with the complete contributor list"),
               exact("collision: lines with status fail (coherent sum, AC-RS-2 rule)", res["counts"]["fail"], 0,
                     why=J_LINE, ref_name="reference.multirate.per_line_check")]
    meas["collision"] = res["counts"]
    return CaseBody({"fixtures": "poly_3_2_sinc, poly_2_3, planned collision (templates of round 3)"}, checks, {},
                    measurements=meas)


H7 = np.array([1.0, 6.0, 15.0, 20.0, 15.0, 6.0, 1.0]) / 32.0
G5 = np.array([1.0, 4.0, 6.0, 4.0, 1.0]) / 16.0
G7 = np.array([1.0, 6.0, 15.0, 20.0, 15.0, 6.0, 1.0]) / 64.0


@rs("LAB-RS-006", "Round trips 2x and 4x with matched, mismatched and single-tap filters: taps within both a-priori "
    "bounds of the reference, and the linear-phase classification and delay equal the reference rule exactly; the "
    "passband magnitude is a reported field (not judged, R4-1)", "reference round_trip_taps, round_trip_linear_phase")
def rs_round_trip() -> CaseBody:
    checks, meas = [], {}
    h4 = kaiser_sinc(4, 33, 6.0, 0.1)[0]
    for tag, h, g, L, hj, gj in (("2x matched 7/7", H7, G7, 2, 0, 0), ("2x mismatched 7/5", H7, G5, 2, 0, 0),
                                 ("2x single tap", np.array([1.0]), np.array([1.0]), 2, 0, 0),
                                 ("4x matched 33/33", h4, h4 / 4.0, 4, 0, 0),
                                 ("4x mismatched 33/7", h4, G7, 4, 0, 1)):
        rt = RS.round_trip(h, g, L, h_j0_high_rate_samples=hj, g_j0_high_rate_samples=gj, passband=(Fr(0), Fr(1, 8)))
        ref_taps, ref_first, ref_bound = _ref_round_trip(h, g, L, hj, gj)
        rule = MR.round_trip_linear_phase(len(h), len(g), L, h_j0=hj, g_j0=gj)
        ok = (rt.taps.size == ref_taps.size and rt.first_tap_in_samples == ref_first
              and bool(np.all(np.abs(rt.taps - ref_taps) <= rt.taps_bound + ref_bound)))
        checks += [exact(f"{tag}: taps within production bound + reference bound, first index exact", _s(ok),
                         _s(True), why="both bounds a priori (gamma_n sum|h||g| per tap)",
                         ref_name="reference.multirate.round_trip_taps"),
                   exact(f"{tag}: linear-phase classification", _s(bool(rt.linear_phase)),
                         _s(bool(rule["linear_phase"])), why="AC-RS-5 round-trip rule: 0 disagreements",
                         ref_name="reference.multirate.round_trip_linear_phase"),
                   exact(f"{tag}: delay in input samples", str(rt.delay_in_samples),
                         str(rule.get("delay_in_samples")), why="AC-RS-5: exact rational equality",
                         ref_name="reference.multirate.round_trip_linear_phase")]
        f = rt.passband_figure
        meas[tag] = {"delay_in_samples": str(rt.delay_in_samples), "single_tap": bool(rt.single_tap),
                     "passband_refined_max_db": None if f is None else f.refined_max_db,
                     "passband_refined_min_db": None if f is None else f.refined_min_db,
                     "passband_note": "reported, not judged (pre-registration R3-3, Revision 4 R4-1)"}
    return CaseBody({"fixtures": "binomial and Kaiser-sinc taps"}, checks, {}, measurements=meas)


def _ref_round_trip(h, g, L, hj, gj) -> tuple[np.ndarray, int, np.ndarray]:
    taps, first, bound = MR.round_trip_taps(h, g, L, h_j0=hj, g_j0=gj, return_bound=True)
    return np.asarray(taps, dtype=np.float64), int(first), np.asarray(bound, dtype=np.float64)


@rs("LAB-RS-007", "Hold-by-Q upsampler (Q = 2, 4, 8): every output line equals the discrete hold kernel "
    "prediction per line; prototype recovered bitwise", "reference hold taps (discrete form), lm_image_components")
def rs_hold() -> CaseBody:
    checks, meas = [], {}
    for q, u in ((2, 32), (4, 16), (8, 8)):
        taps, j0 = R.hold_prototype(q)
        tones = ((1, 0.5, 0.3), (3, 0.25, -1.1)) if u >= 16 else ((1, 0.5, 0.3),)
        ls, plan = measure(q, 1, u, tones, poly(taps, j0, q, 1))
        res = per_line(ls, plan, q, 1, u, tones, taps, j0)
        checks += line_checks(f"hold Q = {q}", res) + route_a_checks(f"hold Q = {q}", q, 1, taps, j0)[:2]
        checks.append(exact(f"hold Q = {q}: declared prototype equals the reference hold taps bitwise",
                            _s(taps.tobytes() == K.hold_taps(q)[0].tobytes() and j0 == K.hold_taps(q)[1]),
                            _s(True), ref_name="reference.kernels.hold_taps"))
        meas[f"Q={q}"] = res["counts"]
    return CaseBody({"Q": "2, 4, 8", "note": "Q = 64 of the plan is not run (cost); stated in the module header"},
                    checks, {}, measurements=meas)


@rs("LAB-RS-008", "Linear-interpolation upsampler (L = 4, 8): every output line equals the linear kernel "
    "prediction per line; prototype recovered bitwise", "reference linear taps, lm_image_components")
def rs_linear() -> CaseBody:
    checks, meas = [], {}
    for L, u in ((4, 16), (8, 8)):
        taps, j0 = R.linear_prototype(L)
        tones = ((1, 0.5, 0.3), (3, 0.25, -1.1)) if u >= 16 else ((1, 0.5, 0.3),)
        ls, plan = measure(L, 1, u, tones, poly(taps, j0, L, 1))
        res = per_line(ls, plan, L, 1, u, tones, taps, j0)
        checks += line_checks(f"linear L = {L}", res) + route_a_checks(f"linear L = {L}", L, 1, taps, j0)[:2]
        checks.append(exact(f"linear L = {L}: declared prototype equals the reference linear taps bitwise",
                            _s(taps.tobytes() == K.linear_taps(L)[0].tobytes() and j0 == K.linear_taps(L)[1]),
                            _s(True), ref_name="reference.kernels.linear_taps"))
        meas[f"L={L}"] = res["counts"]
    return CaseBody({"L": "4, 8"}, checks, {}, measurements=meas)


# ================================================================================================= defective converters

def _fails(L, M, u, tones, render, taps, j0, **kw) -> tuple[list, RS.ComponentLineSet]:
    ls, plan = measure(L, M, u, tones, render, **kw)
    return per_line(ls, plan, L, M, u, tones, taps, j0)["failed"], ls


def _correct_passes(L, M, u, tones, taps, j0) -> Any:
    return exact("the correct converter passes the same check (0 lines fail)",
                 len(_fails(L, M, u, tones, poly(taps, j0, L, M), taps, j0)[0]), 0, why=J_LINE,
                 ref_name="reference.multirate.per_line_check")


@rs("LAB-RS-N01", "Defect: zero-stuffing without an anti-imaging filter is exposed on image lines against the "
    "declared prototype; every component is at A/L", "exact: all components at A/L", kind="negative")
def rs_n01() -> CaseBody:
    taps, j0 = KS32
    tones = ((3, 0.5, 0.3), (5, 0.25, -1.1), (7, 0.125, 2.0))
    fails, ls = _fails(3, 1, 32, tones, lambda x: R.mock_zero_stuff(x, 3), taps, j0)
    one, _ = _fails(3, 1, 32, tones, lambda x: R.mock_zero_stuff(x, 3), np.array([1.0]), 0)
    amp = {t: a for t, (_, a, _) in enumerate(tones)}
    worst = max(abs(ln.amplitude_abs - amp[ln.contributors[0][0]] / 3) for ln in ls.lines
                if len(ln.contributors) == 1 and ln.line_kind == "interior")
    checks = [_correct_passes(3, 1, 32, tones, taps, j0),
              exact("image lines fail against the declared prototype",
                    _s(any(k in ("image", "folded_image") for _, k in fails)), _s(True), why=J_LINE),
              exact("no line fails against the one-tap prediction [1]", len(one), 0, why=J_LINE),
              check("largest deviation of a component from A/L", "amplitude", worst, 0.0,
                    T("abs", 1e-12, "amplitude", "zero-stuffing: every image at A/L exactly; float64 read of a "
                                                 "96-sample coherent frame, bound 1e-12"), "exact A/L")]
    return CaseBody({"defect": "N01"}, checks, {})


@rs("LAB-RS-N03", "Defect: polyphase branches in the wrong order is exposed by route A (permuted taps) and by the "
    "per-line rule", "declared taps", kind="negative")
def rs_n03() -> CaseBody:
    taps, j0 = KS32
    rec, _, _ = route_a(3, 2, taps, j0, converter=R.mock_polyphase_n03_branch_order_reversed)
    fails, _ = _fails(3, 2, 32, T3, lambda x: R.mock_polyphase_n03_branch_order_reversed(x, taps, j0, 3, 2, 96),
                      taps, j0)
    checks = [_correct_passes(3, 2, 32, T3, taps, j0),
              exact("recovered taps differ from the declared taps (bitwise)",
                    _s(rec.taps.tobytes() != taps.tobytes()), _s(True)),
              exact("more than half of the taps differ", _s(int(np.count_nonzero(rec.taps != taps)) > taps.size // 2),
                    _s(True)),
              exact("at least one line fails the per-line rule", _s(bool(fails)), _s(True), why=J_LINE)]
    return CaseBody({"defect": "N03"}, checks, {})


@rs("LAB-RS-N04", "Defect: missing gain normalisation (1/L) is exposed by route A (taps scaled), by the DC gain "
    "and on the intended lines", "declared taps", kind="negative")
def rs_n04() -> CaseBody:
    taps, j0 = KS32
    gain = 1.0 / 3.0
    conv = lambda x, h, j, l, m, n: R.mock_polyphase_gain(x, h, j, l, m, n, gain)        # noqa: E731
    rec, _, _ = route_a(3, 2, taps, j0, converter=conv)
    b = [band("pass", "passband", 0, Fr(1, 10))]
    good = RS.band_figures(taps, b, L=3, **SETTINGS)[0]
    bad = RS.band_figures(rec.taps, b, L=3, **SETTINGS)[0]
    fails, _ = _fails(3, 2, 32, T3, lambda x: R.mock_polyphase_gain(x, taps, j0, 3, 2, 96, gain), taps, j0)
    checks = [_correct_passes(3, 2, 32, T3, taps, j0),
              exact("recovered taps equal gain x declared taps bitwise, and differ from the declared taps",
                    _s(rec.taps.tobytes() == (taps * gain).tobytes() and rec.taps.tobytes() != taps.tobytes()),
                    _s(True)),
              check("DC gain ratio (measured / declared)", "", bad.dc_gain_over_L / good.dc_gain_over_L, gain,
                    T("abs", 2 * math.ulp(gain), "", "two correctly rounded sums and one division: 2 ulp"),
                    "declared gain"),
              exact("an intended line fails the per-line rule", _s(any(k == "intended" for _, k in fails)), _s(True),
                    why=J_LINE)]
    return CaseBody({"defect": "N04", "gain": gain}, checks, {})


@rs("LAB-RS-N05", "Defect: decimator without an anti-alias filter is exposed on decimation_alias lines; the alias "
    "is at full level", "exact: alias at the tone amplitude", kind="negative")
def rs_n05() -> CaseBody:
    taps, j0 = kaiser_sinc(1, 49, 8.0, 0.45 / 3)
    tones = ((1, 0.5, 0.3), (2, 0.25, -1.1), (64, 0.125, 2.0), (40, 0.0625, 0.4))
    fails, ls = _fails(1, 3, 64, tones, lambda x: R.mock_decimate_no_filter(x, 3), taps, j0)
    one, _ = _fails(1, 3, 64, tones, lambda x: R.mock_decimate_no_filter(x, 3), np.array([1.0]), 0)
    alias = ls.by_bin()[24]
    checks = [_correct_passes(1, 3, 64, tones, taps, j0),
              exact("a decimation_alias line fails against the declared prototype",
                    _s(any(k == "decimation_alias" for _, k in fails)), _s(True), why=J_LINE),
              exact("output bin 24 is classed decimation_alias", alias.kind, RS.DECIMATION_ALIAS),
              check("alias of tone 40 at full level", "amplitude", alias.amplitude_abs, 0.0625,
                    T("abs", 1e-12, "amplitude", "unfiltered decimation: the alias has the tone amplitude exactly; "
                                                 "float64 read of a 64-sample coherent frame"), "exact"),
              exact("no line fails against the one-tap prediction [1]", len(one), 0, why=J_LINE)]
    return CaseBody({"defect": "N05"}, checks, {})


@rs("LAB-RS-N06", "Defect: one perturbed prototype tap is exposed by route A at exactly that index, and the "
    "stopband of the recovered taps exceeds the certified bound of the declared taps",
    "declared taps; reference certified_power_bound", kind="negative")
def rs_n06() -> CaseBody:
    taps, j0 = KS32
    idx, delta = 40, 1e-3
    conv = lambda x, h, j, l, m, n: R.mock_polyphase_perturbed_tap(x, h, j, l, m, n, idx, delta)      # noqa: E731
    rec, _, _ = route_a(3, 2, taps, j0, converter=conv)
    b = [band("stop", "stopband", Fr(1, 4), Fr(1, 2))]
    declared = RS.band_figures(taps, b, L=3, **SETTINGS)[0]
    measured = RS.band_figures(rec.taps, b, L=3, **SETTINGS)[0]
    ref = K.certified_power_bound(taps, (0.25, 0.5))
    checks = [exact("indices of the taps that differ", _s(np.flatnonzero(rec.taps != taps).tolist()), _s([idx])),
              exact("refined stopband of the recovered taps exceeds the certified bound of the declared taps",
                    _s(bool(measured.refined_extremum_db > declared.certified_bound_db)), _s(True)),
              exact("and exceeds the reference certificate of the declared taps",
                    _s(bool(measured.refined_max_power > ref.upper)), _s(True),
                    ref_name="reference.kernels.certified_power_bound")]
    return CaseBody({"defect": "N06", "index": idx, "delta": delta}, checks, {},
                    measurements={"declared_certified_db": declared.certified_bound_db,
                                  "measured_refined_db": measured.refined_extremum_db})


def weyl_noise(n: int = 1024, level: float = 1e-9) -> np.ndarray:
    """Declared deterministic stand-in for a noise-only capture (Weyl sequence, no seed): nu = n - 1 >= 1000."""
    return level * (2.0 * np.mod(np.arange(1, n + 1) * 0.6180339887498949, 1.0) - 1.0)


@rs("LAB-RS-N09", "Defect: fixed-point rounding inside the converter gives unplanned lines reported "
    "black_box_anomaly, never an image or alias class; the correct converter gives none",
    "construction; declared Weyl-sequence noise reference", kind="negative")
def rs_n09() -> CaseBody:
    taps, j0 = KS32
    noise = weyl_noise()
    good, _ = measure(3, 2, 32, T3, poly(taps, j0, 3, 2), noise=noise)
    fixed = lambda x: R.mock_polyphase_fixed_point(x, taps, j0, 3, 2, 96, 12)                # noqa: E731
    ls, plan = measure(3, 2, 32, T3, fixed, noise=noise)
    res = per_line(ls, plan, 3, 2, 32, T3, taps, j0)
    anomalies = [ln for ln in ls.lines if ln.status == RS.BLACK_BOX_ANOMALY]
    checks = [exact("correct converter: lines with status black_box_anomaly",
                    len([ln for ln in good.lines if ln.status == RS.BLACK_BOX_ANOMALY]), 0),
              exact("defect: an unplanned bin fails the empty-bin rule",
                    _s(any(k == "unplanned" for _, k in res["failed"])), _s(True), why=J_LINE),
              exact("defect: at least one black_box_anomaly", _s(bool(anomalies)), _s(True)),
              exact("every anomaly is an unplanned line without contributors (never an image or alias class)",
                    _s(all(ln.kind == RS.UNPLANNED and ln.contributors == () for ln in anomalies)), _s(True))]
    return CaseBody({"defect": "N09", "bits": 12}, checks, {}, measurements={"anomalies": len(anomalies)})


@rs("LAB-RS-N11", "Defect: output length inconsistent with the declared ratio (dropped samples) is rejected with "
    "LENGTH_MISMATCH", "construction", kind="negative")
def rs_n11() -> CaseBody:
    taps, j0 = KS32
    d = decl(3, 2)
    plan = RS.plan_converter_stimulus(d, [c for c, _, _ in T3], 32)
    y = R.mock_polyphase(R.tone_input(64, list(T3)), taps, j0, 3, 2, 96)
    kw = dict(settle_out_samples=0, noise_reference=None, weights="rectangular")
    checks = [expect_error("dropped samples", lambda: RS.component_lines(R.mock_drop_samples(y, 10), plan, d, **kw),
                           errors.LENGTH_MISMATCH, "interface 2.5"),
              exact("the complete capture is accepted", _s(_accepted(lambda: RS.component_lines(y, plan, d, **kw))),
                    _s(True))]
    return CaseBody({"defect": "N11"}, checks, {})


def _accepted(fn) -> bool:
    try:
        fn()
    except MeasurementError:
        return False
    return True


# ================================================================================================= heritage fixtures

MEASUREMENT_STATUSES = {RS.LINE_DETECTED, RS.BELOW_NOISE_FLOOR, RS.NOT_IDENTIFIABLE, RS.COLLISION_UNRESOLVED,
                        RS.DETECTION_WITHHELD}


def _heritage(tag: str, L: int, M: int, u: int, tones, proto, render) -> CaseBody:
    taps, j0 = proto
    ls, plan = measure(L, M, u, tones, render)
    res = per_line(ls, plan, L, M, u, tones, taps, j0)
    images = [ln for ln in ls.lines if ln.kind in (RS.IMAGE, RS.FOLDED_IMAGE)]
    checks = line_checks(tag, res) + [
        exact(f"{tag}: every status is a measurement status (no defect status, no verdict)",
              _s({ln.status for ln in ls.lines} <= MEASUREMENT_STATUSES), _s(True),
              why="Heritage DSP Protection Policy: characteristic behaviour is measured, never classed as a defect"),
        exact(f"{tag}: the fixture is registered as heritage and not as a defect",
              _s(not (set(R.DEFECTS.values()) & set(R.HERITAGE.values()))), _s(True))]
    return CaseBody({"fixture": tag, "note": "characteristic images are measured and reported; they are not judged"},
                    checks, {}, measurements={"line_status_counts": res["counts"],
                                              "strongest_image_amplitude": max(ln.amplitude_abs for ln in images)})


@rs("LAB-RSH-002", "Heritage (pre-registered fixture LAB-RS-H02): drop-sample playback at rho = 7/5 is measured against its declared hold kernel "
    "(every line within the per-line rule); its images are reported and never classed as a defect",
    "reference hold kernel; Heritage DSP Protection Policy")
def rs_h02() -> CaseBody:
    tones = ((1, 0.5, 0.3), (2, 0.25, -1.1), (3, 0.125, 2.0))
    return _heritage("H02 drop-sample 7/5", 5, 7, 16, tones, R.hold_prototype(5),
                     lambda x: R.heritage_drop_sample_playback(x, 7, 5, 80))


@rs("LAB-RSH-003", "Heritage (pre-registered fixture LAB-RS-H03): linear-interpolation playback at rho = 3/8 is measured against its declared linear "
    "kernel (every line within the per-line rule); its images are reported and never classed as a defect",
    "reference linear kernel; Heritage DSP Protection Policy")
def rs_h03() -> CaseBody:
    tones = ((1, 0.5, 0.3), (2, 0.25, -1.1), (4, 0.125, 2.0))
    return _heritage("H03 linear 3/8", 8, 3, 10, tones, R.linear_prototype(8),
                     lambda x: R.heritage_linear_playback(x, 3, 8, 80))
