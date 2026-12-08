"""M2.4 production increment 1: ``analysis/resampling.py`` and ``signals/resamplers.py`` against the independent
references (``reference/multirate.py``, ``reference/kernels.py``, ``reference/folding.py``).

Acceptance checks D1-D2, P1-P4, A1-A2, B1-B6, C1-C4, the defect table and the production mutations of
docs/M2_4_PRODUCTION_INCREMENT_1.md (committed before the production code). Deterministic only: no random numbers,
no seed root is spent. The "noise reference" of the N09 test is a declared deterministic Weyl sequence.
"""
from __future__ import annotations

import ast
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest

import test_reference_kernels_validation as V
from dsp_lab import config, errors
from dsp_lab.analysis import resampling as RS
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import kernels as K
from dsp_lab.reference import multirate as MR
from dsp_lab.signals import resamplers as R

SRC = Path(__file__).resolve().parents[2] / "src" / "dsp_lab"
FS_IN = V.FS_IN
EPS_REL = 1e-9                      # pre-registration R2-C2
GAP_DB = 0.01                       # AC-RS-4 certificate_max_gap_db
DEFAULT = dict(grid_cells_per_lobe=128, taylor_order=6, refinement_candidates=32)


@pytest.fixture(autouse=True)
def _cfg():
    with config.use(config.load("8.0.0")):
        yield


def decl(L: int, M: int) -> RS.ConverterDeclaration:
    return RS.declare_ratio(FS_IN, FS_IN * L / M, max_ratio_denominator=1000)


def code_of(fn, *a, **k) -> str | None:
    try:
        fn(*a, **k)
    except MeasurementError as e:
        return e.code
    return None


def coprime_pairs(limit: int):
    return [(L, M) for L in range(1, limit + 1) for M in range(1, limit + 1) if math.gcd(L, M) == 1]


# ===================================================================================== imports and fixtures module

def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_import_graph_of_both_modules():
    names = _imports(SRC / "analysis" / "resampling.py")
    allowed = {"__future__", "math", "dataclasses", "fractions", "typing", "numpy", "dsp_lab", "dsp_lab.analysis",
               "dsp_lab.errors"}
    assert set(names) <= allowed, names
    assert not any(n.startswith(("dsp_lab.reference", "dsp_lab.signals", "dsp_lab.runner", "scipy")) for n in names)
    tree = ast.parse((SRC / "analysis" / "resampling.py").read_text(encoding="utf-8"))
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module == "dsp_lab.analysis"
                for a in n.names}
    assert imported <= {"lines", "folding", "transfer", "impulse", "spectrum"}
    sig = SRC / "signals" / "resamplers.py"
    assert set(_imports(sig)) <= {"__future__", "math", "fractions", "typing", "numpy"}
    assert not any(isinstance(n, ast.Attribute) and n.attr == "fft" for n in ast.walk(ast.parse(sig.read_text("utf-8"))))


def _run(module, case) -> np.ndarray:
    x = module.tone_input(case.n_in, list(case.tones))
    if case.mock == "fd":
        return module.mock_fd(x, case.taps)
    if case.mock == "poly":
        return module.mock_polyphase(x, case.taps, case.j0, case.L, case.M, case.n_out)
    if case.mock == "playback_keys":
        return module.mock_playback(x, lambda t: module.keys_exact(t, F(-1, 2)), 2, case.M, case.L, case.n_out)
    return module.mock_playback(x, module.linear_exact, 1, case.M, case.L, case.n_out)


@pytest.mark.parametrize("case", V.CASES, ids=V.CASE_IDS)
def test_moved_templates_are_bitwise_identical_to_the_round3_templates(case):
    a, b = _run(R, case), _run(V, case)
    assert a.dtype == b.dtype == np.float64 and a.tobytes() == b.tobytes()


def test_declared_prototypes_equal_the_reference_taps_and_registries_are_disjoint():
    for q in (1, 2, 5, 8):
        for mine, ref in ((R.hold_prototype(q), K.hold_taps(q)), (R.linear_prototype(q), K.linear_taps(q))):
            assert mine[1] == ref[1] and mine[0].tobytes() == ref[0].tobytes()
    assert not set(R.DEFECTS) & set(R.HERITAGE)
    assert not set(R.DEFECTS.values()) & set(R.HERITAGE.values())
    assert not (set(R.DEFECTS.values()) | set(R.HERITAGE.values())) & set(R.TEMPLATES.values())
    assert all(k.startswith("N") for k in R.DEFECTS) and all(k.startswith("H") for k in R.HERITAGE)
    assert len(R.DEFECTS) >= 3
    x = R.tone_input(12, [(1, 0.5, 0.3)])
    h, j0 = R.hold_prototype(4)                 # heritage drop-sample playback is its declared hold kernel, exactly
    assert np.array_equal(R.heritage_drop_sample_playback(x, 3, 4, 16), R.mock_polyphase(x, h, j0, 4, 3, 16))


# ===================================================================================== D: ratio declaration

def test_d1_declare_ratio_is_exact():
    for fi, fo in ((48000, 72000), (44100, 48000), (48000, 44100), (F(44100), F(88200)), (F(1, 3), F(1, 2)),
                   (48000, 48000), (F(96000, 7), 48000), (np.int64(8000), 48000)):
        d = RS.declare_ratio(fi, fo, max_ratio_denominator=10 ** 6)
        r = F(int(fo) if not isinstance(fo, F) else fo) / F(int(fi) if not isinstance(fi, F) else fi)
        assert (d.L, d.M) == (r.numerator, r.denominator) and math.gcd(d.L, d.M) == 1
        assert d.fs_high_rate_hz == d.L * d.fs_in_hz == d.M * d.fs_out_hz
        assert MR._ratio(d.L, d.M) == (d.L, d.M)
        assert isinstance(d.fs_in_hz, F) and isinstance(d.fs_out_hz, F)


def _d1_holds() -> bool:
    try:
        d = RS.declare_ratio(44100, 48000, max_ratio_denominator=1000)
        return (d.L, d.M) == (160, 147)
    except MeasurementError:
        return False


def test_d2_declare_ratio_errors_and_both_sides_of_the_limit():
    assert RS.declare_ratio(44100, 48000, max_ratio_denominator=160).L == 160            # L equal to the limit
    assert code_of(RS.declare_ratio, 44100, 48000, max_ratio_denominator=159) == RS.RESAMPLE_RATIO_INVALID
    assert RS.declare_ratio(48000, 44100, max_ratio_denominator=160).M == 160
    assert code_of(RS.declare_ratio, 48000, 44100, max_ratio_denominator=159) == RS.RESAMPLE_RATIO_INVALID
    assert code_of(RS.declare_ratio, 48000.0, 44100, max_ratio_denominator=999) == RS.RESAMPLE_RATIO_INVALID
    for bad in (0, -1, F(-1, 2), math.inf, math.nan, -3.0):
        assert code_of(RS.declare_ratio, bad, 48000, max_ratio_denominator=999) == errors.BAD_SAMPLE_RATE
        assert code_of(RS.declare_ratio, 48000, bad, max_ratio_denominator=999) == errors.BAD_SAMPLE_RATE
    for bad in (True, "48000", None, 1 + 0j):
        assert code_of(RS.declare_ratio, bad, 48000, max_ratio_denominator=999) == errors.BAD_ARGUMENT
    for bad in (0, -1, 2.0, True, None):
        assert code_of(RS.declare_ratio, 48000, 44100, max_ratio_denominator=bad) == errors.CONFIG_INVALID
    # precedence: input validity before the ratio
    assert code_of(RS.declare_ratio, 48000.0, -1, max_ratio_denominator=999) == errors.BAD_SAMPLE_RATE
    # a hand-made non-reduced declaration is refused by every function taking one
    fake = RS.ConverterDeclaration(F(48000), F(48000), 2, 2, F(96000))
    assert code_of(RS.plan_converter_stimulus, fake, [1], 8) == RS.RESAMPLE_RATIO_INVALID
    assert code_of(RS.recover_prototype, [np.zeros(8)], fake, impulse_positions_in_samples=[[0]],
                   j0_high_rate_samples=0, taps_len=1) == RS.RESAMPLE_RATIO_INVALID
    assert set(RS.PROPOSED_ERROR_CODES) == {"RESAMPLE_RATIO_INVALID", "RESAMPLE_PLAN_INFEASIBLE",
                                            "RESAMPLE_PHASE_COVERAGE_INSUFFICIENT"}
    assert not any(hasattr(errors, c) for c in RS.PROPOSED_ERROR_CODES), "codes now registered: use errors.*"


# ===================================================================================== P: stimulus plan

def _kind_expected(i: int, c: int, L: int, M: int, u: int) -> str:
    f = F(c, M * u) * FS_IN + i * FS_IN
    folded = f > FS_IN * L / M / 2
    return {(True, False): "intended", (True, True): "decimation_alias", (False, False): "image",
            (False, True): "folded_image"}[(i == 0, folded)]


def _plan_matches_reference(L: int, M: int, u: int, tones: list[int]) -> bool:
    """P1-P3 for one plan: bins, conjugation, classes and collisions against the reference residue rules."""
    try:
        p = RS.plan_converter_stimulus(decl(L, M), tones, u, collisions_intended=True)
    except MeasurementError:
        return False
    if (p.n_in_samples, p.n_out_samples, p.u, p.tone_bins) != (M * u, L * u, u, tuple(tones)):
        return False
    if len(p.components) != L * len(tones):
        return False
    for t, c in enumerate(tones):
        ref = MR.tone_output_bins(c, L, M, u)
        mine = [x for x in p.components if x.tone == t]
        if [(x.image_index, x.unfolded_bin, x.output_bin, x.conjugated) for x in mine] != \
                [(r["index"], r["unfolded_bin"], r["bin"], r["conjugated"]) for r in ref]:
            return False
        if [x.kind for x in mine] != [_kind_expected(i, c, L, M, u) for i in range(L)]:
            return False
    ref = MR.plan_collisions(tones, u)
    pairs = {tuple(sorted((a, b))) for g in p.collisions for a in g for b in g if a < b}
    if pairs != {tuple(sorted((tones.index(a), tones.index(b)))) for a, b in ref["pairs"]}:
        return False
    return [tones[t] for t in p.self_meetings] == ref["self"] and p.separable == ref["separable"]


def test_p1_p2_p3_plan_equals_the_reference_residue_rules():
    n = 0
    for L, M in coprime_pairs(7):
        for u in (2, 5, 6, 8):
            every = list(range(0, M * u // 2 + 1))
            for c in every:                                     # every admissible bin, singly
                assert _plan_matches_reference(L, M, u, [c]), (L, M, u, c)
            for a in every[:9]:                                 # pairs: collisions on both sides of the rule
                for b in every[:12]:
                    if a < b:
                        assert _plan_matches_reference(L, M, u, [a, b]), (L, M, u, a, b)
                        n += 1
    assert _plan_matches_reference(160, 147, 6, [37, 101])
    assert n > 2000


def test_p4_plan_boundaries_and_errors():
    d32 = decl(3, 2)
    # image exactly on DC and intended exactly on the output Nyquist frequency (2/3, tone at fs_in/3)
    p = RS.plan_converter_stimulus(decl(2, 3), [32, 1, 2], 32)
    c0, c1 = [c for c in p.components if c.tone == 0]
    assert (c0.output_bin, c0.kind, c0.conjugated) == (32, "intended", False) and 2 * c0.output_bin == p.n_out_samples
    assert (c1.output_bin, c1.kind) == (0, "folded_image") and p.self_meetings == (0,)
    # DC input: every component on DC or on an image of DC; image i = 2 of L = 4 on the output Nyquist frequency
    p = RS.plan_converter_stimulus(decl(4, 1), [0, 3, 5], 16)
    assert [c.output_bin for c in p.components if c.tone == 0] == [0, 16, 32, 16]
    assert [c.kind for c in p.components if c.tone == 0] == ["intended", "image", "image", "folded_image"]
    # input at its own Nyquist frequency, L = M = 1: a real line, a self-meeting
    p = RS.plan_converter_stimulus(decl(1, 1), [32, 3], 64)
    assert p.components[0].output_bin == 32 and p.self_meetings == (0,) and not p.components[0].conjugated
    # decimator: alias exactly on DC and a conjugated alias
    p = RS.plan_converter_stimulus(decl(1, 3), [64, 40, 1], 64)
    assert [(c.output_bin, c.kind, c.conjugated) for c in p.components] == \
        [(0, "decimation_alias", False), (24, "decimation_alias", True), (1, "intended", False)]
    # planned collision: 3 = -29 (mod 32)
    p = RS.plan_converter_stimulus(d32, [3, 29], 32)
    assert p.collisions == ((0, 1),) and not p.separable
    # u = 2T + 1 refused, u = 2T + 2 accepted, and the declared-intended route
    assert code_of(RS.plan_converter_stimulus, d32, [1, 2], 5) == RS.RESAMPLE_PLAN_INFEASIBLE
    assert RS.plan_converter_stimulus(d32, [1, 2], 6).separable
    assert RS.plan_converter_stimulus(d32, [1, 2], 5, collisions_intended=True).u == 5
    # a bin outside the record: N_in / 2 accepted, one above refused
    assert RS.plan_converter_stimulus(d32, [8], 8).components[0].output_bin == 8
    assert code_of(RS.plan_converter_stimulus, d32, [9], 8) == RS.RESAMPLE_PLAN_INFEASIBLE
    assert code_of(RS.plan_converter_stimulus, d32, [-1], 8) == RS.RESAMPLE_PLAN_INFEASIBLE
    for bad_tones in ([], [1, 1], [1.0], [True], "12"):
        assert code_of(RS.plan_converter_stimulus, d32, bad_tones, 8) == errors.BAD_ARGUMENT
    for bad_u in (0, -4, 8.0, True):
        assert code_of(RS.plan_converter_stimulus, d32, [1], bad_u) == errors.BAD_ARGUMENT
    assert code_of(RS.plan_converter_stimulus, (3, 2), [1], 8) == errors.BAD_ARGUMENT


# ===================================================================================== A: prototype recovery

def _lagrange():
    return K.lagrange_fd_coefficients(3, 1.37), 0


ROUTE_A = {
    "3_2_sinc97": (3, 2, lambda: V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)),
    "2_3_sinc65": (2, 3, lambda: V.kaiser_sinc(2, 65, 10.0, 0.5 / 3)),
    "4_1_sinc129": (4, 1, lambda: V.kaiser_sinc(4, 129, 10.0, 0.45 / 4)),
    "1_3_sinc49": (1, 3, lambda: V.kaiser_sinc(1, 49, 8.0, 0.45 / 3)),
    "1_1_lagrange": (1, 1, _lagrange),
    "5_7_hold": (5, 7, lambda: R.hold_prototype(5)),
    "8_3_linear": (8, 3, lambda: R.linear_prototype(8)),
    "160_147_sinc1281": (160, 147, lambda: V.kaiser_sinc(160, 160 * 8 + 1, 8.6, 0.45 / 160)),
}


def _impulse_capture(converter, taps, j0, L, M, positions, *, extra_out: int = 0):
    """One capture of the periodic mock for unit impulses at the given input positions; the period is long enough
    for every response to end inside it. Returns (capture, n_in)."""
    last = (max(positions) * L + j0 + taps.size - 1) // M
    n_in = M * (-(-(last + 2 + extra_out) * M // L) // M + 1)
    x = np.zeros(n_in)
    x[list(positions)] = 1.0
    return converter(x, taps, j0, L, M, n_in * L // M), n_in


def _offset(j0: int, L: int) -> int:
    return max(0, -(j0 // L)) + 1               # first impulse late enough for its response to start at n >= 0


def _route_a(name: str, converter=R.mock_polyphase, spaced: bool = True):
    L, M, make = ROUTE_A[name]
    taps, j0 = make()
    taps = np.asarray(taps, dtype=np.float64)
    off = _offset(j0, L)
    if spaced:
        pos, _ = MR.spaced_impulse_positions(L, M, taps.size)
        sets = [[p + off * M for p in pos]]
    else:
        sets = [[off + q] for q in range(M)]
    caps = [_impulse_capture(converter, taps, j0, L, M, s)[0] for s in sets]
    rec = RS.recover_prototype(caps, decl(L, M), impulse_positions_in_samples=sets, j0_high_rate_samples=j0,
                               taps_len=taps.size)
    return rec, taps, j0, L, M, caps, sets


def _a1_holds(name: str, spaced: bool) -> bool:
    try:
        rec, taps, j0, L, M, caps, sets = _route_a(name, spaced=spaced)
    except MeasurementError:
        return False
    ref = np.full(taps.size, np.nan)
    for y, s in zip(caps, sets):
        t, cov = MR.recover_prototype(y, s, L, M, j0, taps.size)
        ref[cov] = t[cov]
    flat = [p for s in sets for p in s]
    return (rec.status == RS.PROTOTYPE_RECOVERED and rec.taps.tobytes() == taps.tobytes()
            and rec.taps.tobytes() == ref.tobytes() and rec.phase_coverage == MR.phase_coverage(flat, L, M) == 1
            and rec.residues_covered == MR.impulse_residue_classes(flat, L, M) and bool(np.all(rec.taps_recovered))
            and rec.unassigned_peak_abs == 0.0 and rec.j0_high_rate_samples == j0)


@pytest.mark.parametrize("name", list(ROUTE_A))
@pytest.mark.parametrize("spaced", [True, False], ids=["one_spaced_capture", "separate_captures"])
def test_a1_prototype_recovered_bitwise(name, spaced):
    if name == "160_147_sinc1281" and not spaced:
        pytest.skip("147 separate captures of the 160/147 mock: covered by the spaced capture (cost)")
    assert _a1_holds(name, spaced)


def test_a2_coverage_spacing_and_truncation_on_both_sides():
    L, M = 2, 3
    taps, j0 = V.kaiser_sinc(2, 65, 10.0, 0.5 / 3)
    d, off = decl(L, M), _offset(j0, L) * M
    kw = dict(j0_high_rate_samples=j0, taps_len=taps.size)
    # impulses on one residue only (spacing S = 0 mod M): coverage 1/M, refused; accepted as "not recoverable" when
    # the caller lowers the limit, with the unread taps withheld (NaN), never zero
    pos = [off, off + 36, off + 72]
    y, _ = _impulse_capture(R.mock_polyphase, taps, j0, L, M, pos)
    with pytest.raises(MeasurementError) as e:
        RS.recover_prototype([y], d, impulse_positions_in_samples=[pos], **kw)
    assert e.value.code == RS.RESAMPLE_PHASE_COVERAGE_INSUFFICIENT
    assert e.value.details["phase_coverage"] == str(MR.phase_coverage(pos, L, M)) == "1/3"
    rec = RS.recover_prototype([y], d, impulse_positions_in_samples=[pos], min_phase_coverage_fraction=F(1, 3), **kw)
    t_ref, cov_ref = MR.recover_prototype(y, pos, L, M, j0, taps.size)
    assert rec.status == RS.PROTOTYPE_NOT_RECOVERABLE and rec.phase_coverage == F(1, 3)
    assert np.array_equal(rec.taps_recovered, cov_ref) and not rec.taps_recovered.all()
    assert np.all(np.isnan(rec.taps[~cov_ref])) and rec.taps[cov_ref].tobytes() == taps[cov_ref].tobytes()
    assert rec.residues_covered == MR.impulse_residue_classes(pos, L, M)
    # two of three residues: still refused at the default limit
    pos2 = [off, off + 34]
    y2, _ = _impulse_capture(R.mock_polyphase, taps, j0, L, M, pos2)
    assert code_of(RS.recover_prototype, [y2], d, impulse_positions_in_samples=[pos2], **kw) == \
        RS.RESAMPLE_PHASE_COVERAGE_INSUFFICIENT
    # spacing: the minimal S of the reference passes, S - M (too short: S L < taps_len) overlaps
    ref_pos, S = MR.spaced_impulse_positions(L, M, taps.size)
    assert S * L >= taps.size > (S - M) * L
    short = [off + q * (S - M) for q in range(M)]
    ys, _ = _impulse_capture(R.mock_polyphase, taps, j0, L, M, short)
    assert code_of(RS.recover_prototype, [ys], d, impulse_positions_in_samples=[short], **kw) == \
        errors.CAPTURE_TRUNCATED
    with pytest.raises(ValueError):
        MR.recover_prototype(ys, short, L, M, j0, taps.size)
    # truncation: a capture ending exactly at the last response sample passes; one sample shorter is refused
    good = [off + p for p in ref_pos]
    yg, _ = _impulse_capture(R.mock_polyphase, taps, j0, L, M, good)
    last = (max(good) * L + j0 + taps.size - 1) // M
    ok = RS.recover_prototype([yg[:last + 1]], d, impulse_positions_in_samples=[good], **kw)
    assert ok.taps.tobytes() == taps.tobytes()
    assert code_of(RS.recover_prototype, [yg[:last]], d, impulse_positions_in_samples=[good], **kw) == \
        errors.CAPTURE_TRUNCATED
    # a response starting before output sample 0
    assert code_of(RS.recover_prototype, [yg], d, impulse_positions_in_samples=[[0, 1, 2]], **kw) == \
        errors.CAPTURE_TRUNCATED
    # other error paths
    assert code_of(RS.recover_prototype, [yg, yg], d, impulse_positions_in_samples=[good], **kw) == \
        errors.LENGTH_MISMATCH
    bad = yg.copy()
    bad[3] = np.nan
    assert code_of(RS.recover_prototype, [bad], d, impulse_positions_in_samples=[good], **kw) == errors.NON_FINITE
    assert code_of(RS.recover_prototype, yg, d, impulse_positions_in_samples=[good], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.recover_prototype, [], d, impulse_positions_in_samples=[], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.recover_prototype, [yg], d, impulse_positions_in_samples=[[1, 1]], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.recover_prototype, [yg], d, impulse_positions_in_samples=[good], j0_high_rate_samples=j0,
                   taps_len=0) == errors.BAD_ARGUMENT
    for lim in (0, 1.0, F(3, 2)):
        assert code_of(RS.recover_prototype, [yg], d, impulse_positions_in_samples=[good],
                       min_phase_coverage_fraction=lim, **kw) == errors.CONFIG_INVALID
    # precedence: input validity (NON_FINITE) before the ratio declaration
    fake = RS.ConverterDeclaration(F(1), F(1), 2, 2, F(2))
    assert code_of(RS.recover_prototype, [bad], fake, impulse_positions_in_samples=[good], **kw) == errors.NON_FINITE
    # a longer true prototype than declared leaves unexplained output: reported as a value, not hidden
    rec = RS.recover_prototype([yg], d, impulse_positions_in_samples=[good], j0_high_rate_samples=j0 + 4,
                               taps_len=taps.size - 8)
    assert rec.unassigned_peak_abs > 0 and rec.taps.tobytes() == taps[4:-4].tobytes()


# ===================================================================================== B: band figures

def _bs(name, kind, lo, hi):
    return RS.BandSpec(name, kind, F(lo), F(hi))


BAND_CASES = {
    "sinc97_L3": (lambda: V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)[0], 3,
                  [_bs("pass", "passband", 0, F(1, 10)), _bs("stop", "stopband", F(1, 4), F(1, 2))]),
    "sinc129_L4": (lambda: V.kaiser_sinc(4, 129, 10.0, 0.45 / 4)[0], 4,
                   [_bs("pass", "passband", 0, F(1, 16)), _bs("stop", "stopband", F(3, 16), F(1, 2))]),
    "sinc33_L2_shallow": (lambda: V.kaiser_sinc(2, 33, 5.0, 0.2)[0], 2,
                          [_bs("pass", "passband", 0, F(1, 10)), _bs("stop", "stopband", F(3, 10), F(1, 2))]),
    "sinc49_L1_off_grid_edges": (lambda: V.kaiser_sinc(1, 49, 8.0, 0.45 / 3)[0], 1,
                                 [_bs("pass", "passband", F(1, 1000), F(7, 97)),
                                  _bs("skirt", "stopband", F(13, 97), F(29, 97)),
                                  _bs("stop", "stopband", F(29, 97), F(1, 2))]),
    "linear_L8": (lambda: R.linear_prototype(8)[0], 8, [_bs("pass", "passband", 0, F(1, 64)),
                                                        _bs("images", "stopband", F(1, 16), F(1, 2))]),
    "hold_L5": (lambda: R.hold_prototype(5)[0], 5, [_bs("images", "stopband", F(1, 10), F(1, 2))]),
    "lagrange_L1": (lambda: _lagrange()[0], 1, [_bs("all", "passband", 0, F(1, 2))]),
    "one_tap": (lambda: np.array([0.75]), 1, [_bs("all", "passband", 0, F(1, 2))]),
    "two_taps": (lambda: np.array([0.5, 0.25]), 1, [_bs("lo", "passband", 0, F(1, 4)),
                                                    _bs("nyq", "stopband", F(1, 2), F(1, 2)),
                                                    _bs("dc", "passband", 0, 0)]),
    "inside_one_cell": (lambda: V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)[0], 3,
                        [_bs("tiny", "stopband", F(300001, 1000000), F(300003, 1000000))]),
}


def _dense_power(h: np.ndarray, band: RS.BandSpec, n: int = 4001) -> np.ndarray:
    lo, hi = float(band.lo_cycles_per_high_rate_sample), float(band.hi_cycles_per_high_rate_sample)
    nu = lo + (hi - lo) * (np.arange(n) + 0.5) / n if hi > lo else np.array([lo])
    return np.abs(K.fir_response(h, nu)) ** 2


def _band_checks(h: np.ndarray, L: int, bands, **settings) -> list[str]:
    """B2, B3 and an independent dense direct-sum enclosure check; returns the list of violated checks."""
    bad = []
    figs = RS.band_figures(h, bands, L=L, **settings)
    eb = K.fir_response_error_bound(h)
    for f, b in zip(figs, bands):
        ref = K.certified_power_bound(h, (float(b.lo_cycles_per_high_rate_sample),
                                          float(b.hi_cycles_per_high_rate_sample)))
        e0_ref = ref.record["rounding_bounds"][0]
        e0 = f.rounding_term_power_re_l2 * L ** 2
        if not (f.refined_max_power <= f.certified_upper_power and f.refined_min_power >= f.certified_lower_power):
            bad.append(f"B2 {f.name}")
        if not (f.refined_extremum_db <= f.certified_bound_db and f.gap_db >= 0):
            bad.append(f"B2db {f.name}")
        if not (f.certified_upper_power >= ref.grid_max - e0_ref and ref.upper >= f.refined_max_power - e0):
            bad.append(f"B3max {f.name}")
        if not (f.certified_lower_power <= ref.grid_min + e0_ref and ref.lower <= f.refined_min_power + e0):
            bad.append(f"B3min {f.name}")
        dense = _dense_power(h, b)
        slack = 2 * np.sqrt(dense) * eb + eb * eb             # rounding bound of the dense reference values
        if not (np.all(dense - slack <= f.certified_upper_power) and np.all(dense + slack >= f.certified_lower_power)):
            bad.append(f"dense enclosure {f.name}")
        if not (np.max(dense) <= f.refined_max_power * (1 + 1e-9) + float(np.max(slack))
                and np.min(dense) >= f.refined_min_power * (1 - 1e-9) - float(np.max(slack))):
            bad.append(f"refinement {f.name}")
    return bad


@pytest.mark.parametrize("name", list(BAND_CASES))
def test_b2_b3_b4_b6_band_figures_enclose_and_agree_with_the_reference_certificate(name):
    make, L, bands = BAND_CASES[name]
    h = np.asarray(make(), dtype=np.float64)
    assert _band_checks(h, L, bands, **DEFAULT) == []
    assert _band_checks(h, L, bands, grid_cells_per_lobe=2, taylor_order=3, refinement_candidates=4) == []
    for f in RS.band_figures(h, bands, L=L, **DEFAULT):
        g = 64
        while g < 128 * h.size:
            g *= 2
        assert f.grid_size == g and f.taylor_order == 6
        assert f.status in (RS.BAND_CERTIFIED, RS.STOPBAND_UPPER_BOUND_ONLY) and f.status != RS.BAND_TONE_SAMPLED
        # B4: the gap is asserted for passbands and for stopbands above -100 dB re L^2 (R3-4 reading, [open])
        if f.kind == "passband" or f.certified_upper_db > -100.0:
            if math.isfinite(f.certified_bound_db):
                assert f.gap_db <= GAP_DB, (name, f.name, f.gap_db)
        # B5: DC gain is the correctly rounded exact sum, one division
        exact = float(sum(F(float(v)) for v in h)) / L
        assert abs(f.dc_gain_over_L - exact) <= math.ulp(exact)


def test_b1_fft_derivative_sums_agree_with_the_direct_reference_within_both_bounds():
    for h in (V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)[0], V.kaiser_sinc(160, 1281, 8.6, 0.45 / 160)[0],
              np.asarray(_lagrange()[0])):
        G = 1 << 13
        while G < 2 * h.size:
            G *= 2
        s = RS._grid_derivative_sums(h, G, 3)
        nu = [F(i, G) for i in range(0, G, 7)]
        for k in range(3):
            ref = K.fir_response(s["W"][k], nu, -(h.size // 2))
            err = np.max(np.abs(s["D"][k][::7] - ref))
            assert err <= s["e"][k] + K.fir_response_error_bound(s["W"][k])
            assert s["e"][k] > 0
        d, e = RS._direct_derivative_sums(s["W"], s["jc"], s["S"], F(29, 97), 3)
        for k in range(3):
            assert abs(d[k] - K.fir_response(s["W"][k], F(29, 97), -(h.size // 2))) <= \
                e[k] + K.fir_response_error_bound(s["W"][k])


def test_band_figure_errors():
    h = V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)[0]
    ok = [_bs("p", "passband", 0, F(1, 10))]
    kw = dict(L=3, **DEFAULT)
    assert code_of(RS.band_figures, h, [], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.band_figures, h, [_bs("a", "passband", 0, F(1, 5)), _bs("b", "stopband", F(1, 6), F(1, 2))],
                   **kw) == errors.BAD_ARGUMENT                                             # overlapping
    assert len(RS.band_figures(h, [_bs("a", "passband", 0, F(1, 5)), _bs("b", "stopband", F(1, 5), F(1, 2))],
                               **kw)) == 2                                                  # touching: accepted
    assert code_of(RS.band_figures, h, [_bs("a", "passband", F(1, 5), F(1, 10))], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.band_figures, h, [_bs("a", "passband", 0, F(3, 5))], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.band_figures, h, [_bs("a", "notch", 0, F(1, 5))], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.band_figures, h, [RS.BandSpec("a", "passband", 0.0, 0.1)], **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.band_figures, np.zeros(0), ok, **kw) == errors.BAD_ARGUMENT
    bad = h.copy()
    bad[0] = np.inf
    assert code_of(RS.band_figures, bad, ok, **kw) == errors.NON_FINITE
    assert code_of(RS.band_figures, h, ok, L=0, **DEFAULT) == RS.RESAMPLE_RATIO_INVALID
    base = dict(L=3, grid_cells_per_lobe=128, taylor_order=6, refinement_candidates=32)
    assert code_of(RS.band_figures, h, ok, **{**base, "grid_cells_per_lobe": 1}) == errors.CONFIG_INVALID
    assert RS.band_figures(h, ok, **{**base, "grid_cells_per_lobe": 2})[0].grid_size == 256
    assert code_of(RS.band_figures, h, ok, **{**base, "taylor_order": 0}) == errors.CONFIG_INVALID
    assert code_of(RS.band_figures, h, ok, **{**base, "taylor_order": 33}) == errors.CONFIG_INVALID
    assert code_of(RS.band_figures, h, ok, **{**base, "refinement_candidates": 0}) == errors.CONFIG_INVALID
    assert code_of(RS.band_figures, h, ok, **{**base, "grid_cells_per_lobe": 1 << 22}) == errors.CONFIG_INVALID
    # a band where the response vanishes: an upper bound only, never "absent"
    z = RS.band_figures(np.array([1.0, 1.0]), [_bs("nyq", "stopband", F(1, 2), F(1, 2))], **kw)[0]
    assert z.status == RS.STOPBAND_UPPER_BOUND_ONLY and z.certified_upper_power > 0 and z.certified_lower_power == 0


# ===================================================================================== C: component lines

class LineCase:
    def __init__(self, name, L, M, u, tones, taps, j0, render=None, settle=0):
        self.name, self.L, self.M, self.u, self.tones = name, L, M, u, tuple(tones)
        self.taps, self.j0, self.settle = np.asarray(taps, dtype=np.float64), j0, settle
        self.n_in, self.n_out = M * u, L * u
        self.render = render or (lambda x, c=self: R.mock_polyphase(x, c.taps, c.j0, c.L, c.M, c.n_out))

    def capture(self, converter=None, settle=None):
        x = R.tone_input(self.n_in, list(self.tones))
        y = (converter or self.render)(x)
        s = self.settle if settle is None else settle
        if y.size != self.n_out:
            return y
        return np.tile(y, s // y.size + 2)[: s + y.size]                 # periodic steady state


def _line_cases() -> dict[str, LineCase]:
    t3 = ((3, 0.5, 0.3), (5, 0.25, -1.1), (6, 0.125, 2.0))
    ks32 = V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)
    ks23 = V.kaiser_sinc(2, 65, 10.0, 0.5 / 3)
    ks41 = V.kaiser_sinc(4, 129, 10.0, 0.45 / 4)
    ks13 = V.kaiser_sinc(1, 49, 8.0, 0.45 / 3)
    lag = _lagrange()
    hold4, lin4, hold5, lin8 = R.hold_prototype(4), R.linear_prototype(4), R.hold_prototype(5), R.linear_prototype(8)
    out = [
        LineCase("poly_3_2_sinc", 3, 2, 32, t3, *ks32),
        LineCase("poly_3_2_sinc_settle_37", 3, 2, 32, t3, *ks32, settle=37),
        LineCase("poly_2_3_image_on_dc_intended_on_nyquist", 2, 3, 32, ((32, 0.5, 0.3), (1, 0.25, -1.1),
                                                                       (2, 0.125, 0.9)), *ks23),
        LineCase("poly_4_1_dc_input_image_on_nyquist", 4, 1, 16, ((0, 0.5, 0.3), (3, 0.25, -1.1), (5, 0.125, 2.0)),
                 *ks41),
        LineCase("poly_1_3_decimator_alias_on_dc", 1, 3, 64, ((1, 0.5, 0.3), (2, 0.25, -1.1), (64, 0.125, 2.0),
                                                             (40, 0.0625, 0.4)), *ks13, settle=5),
        LineCase("poly_3_2_planned_collision", 3, 2, 32, ((3, 0.5, 0.3), (29, 0.25, -1.1)), *ks32),
        LineCase("fd_lagrange_L1_M1", 1, 1, 64, ((3, 0.5, 0.3), (10, 0.25, -1.1), (27, 0.125, 2.0),
                                                 (32, 0.0625, 0.7)), *lag,
                 render=lambda x: R.mock_fd(x, lag[0])),
        LineCase("zero_order_hold_L4", 4, 1, 16, ((1, 0.5, 0.3), (3, 0.25, -1.1), (6, 0.125, 2.0)), *hold4),
        LineCase("linear_interpolation_L4", 4, 1, 16, ((1, 0.5, 0.3), (3, 0.25, -1.1), (6, 0.125, 2.0)), *lin4,
                 settle=3),
        LineCase("heritage_H02_drop_sample_rho_7_5", 5, 7, 16, ((1, 0.5, 0.3), (2, 0.25, -1.1), (3, 0.125, 2.0)),
                 *hold5, render=lambda x: R.heritage_drop_sample_playback(x, 7, 5, 80)),
        LineCase("heritage_H03_linear_rho_3_8", 8, 3, 10, ((1, 0.5, 0.3), (2, 0.25, -1.1), (4, 0.125, 2.0)),
                 *lin8, render=lambda x: R.heritage_linear_playback(x, 3, 8, 80)),
    ]
    return {c.name: c for c in out}


LINE_CASES = _line_cases()
CORRECT = [n for n in LINE_CASES]


def _predicted(case: LineCase, taps=None, j0=None) -> dict[int, complex]:
    taps = case.taps if taps is None else taps
    j0 = case.j0 if j0 is None else j0
    fs_out = FS_IN * case.L / case.M
    comps = V.components(case.tones, case.n_in, case.L, case.M, taps, j0)
    out = {}
    for f, c in V.fold_analytic(comps, fs_out).items():
        b = f * case.n_out / fs_out
        assert b.denominator == 1
        out[int(b)] = c
    return out


def _measure(case: LineCase, *, converter=None, weights="rectangular", noise=None, settle=None):
    d = decl(case.L, case.M)
    plan = RS.plan_converter_stimulus(d, [c for c, _, _ in case.tones], case.u)
    s = case.settle if settle is None else settle
    return RS.component_lines(case.capture(converter, s), plan, d, settle_out_samples=s, noise_reference=noise,
                              weights=weights), plan


def _per_line(case: LineCase, ls: RS.ComponentLineSet, plan: RS.ConverterPlan, *, taps=None, j0=None):
    """Check C1/C4: every bin of the record through ``multirate.per_line_check`` with the declared tolerances.
    Returns the list of (bin, kind, status of the check)."""
    taps = case.taps if taps is None else np.asarray(taps, dtype=np.float64)
    j0 = case.j0 if j0 is None else j0
    pred = _predicted(case, taps, j0)
    s_x = sum(abs(a) for _, a, _ in case.tones)
    habs = np.abs(taps)
    branch = max(math.fsum(habs[(np.arange(habs.size) + j0) % case.L == r]) for r in range(case.L))
    fir = K.fir_response_error_bound(taps)
    device = R.device_rounding_bound("mock_polyphase", taps, case.L, j0, case.tones)
    amp = {t: abs(a) for t, (_, a, _) in enumerate(case.tones)}
    out = []
    assert [ln.output_bin for ln in ls.lines] == list(range(case.n_out // 2 + 1))
    for ln in ls.lines:
        read = max(K._gamma(case.n_out + 16) * 2 * branch * s_x, ln.amplitude_numerical_bound)
        total = 2.0 * (device + read + s_x * fir)
        e_ref = math.fsum(amp[t] / case.L * fir for t, _ in ln.contributors)
        res = MR.per_line_check(ln.amplitude_complex, pred.get(ln.output_bin), eps_rel=EPS_REL,
                                eps_abs_reference=e_ref if ln.output_bin in pred else 0.0,
                                eps_abs_measurement=total - (e_ref if ln.output_bin in pred else 0.0))
        out.append((ln.output_bin, ln.kind, res["status"], ln))
    assert set(pred) == {c.output_bin for c in plan.components}, "prediction and plan disagree on the planned bins"
    return out


def _c1_holds(case: LineCase, **kw) -> bool:
    try:
        ls, plan = _measure(case, **kw)
    except MeasurementError:
        return False
    res = _per_line(case, ls, plan)
    intended_ok = all(st == "pass" for _, kind, st, ln in res if "intended" in ln.contributor_kinds
                      and len(ln.contributors) == 1)
    return intended_ok and not any(st == "fail" for _, _, st, _ in res)


@pytest.mark.parametrize("name", CORRECT)
@pytest.mark.parametrize("weights", ["rectangular", "hann"])
def test_c1_c2_c4_correct_converters_match_the_reference_per_line(name, weights):
    case = LINE_CASES[name]
    ls, plan = _measure(case, weights=weights)
    res = _per_line(case, ls, plan)
    assert not [(b, k) for b, k, st, _ in res if st == "fail"]
    # R2-1 (b): every intended line is `pass`; reference-limited lines are counted, never counted as pass
    assert all(st == "pass" for _, _, st, ln in res if ln.contributor_kinds == ("intended",))
    limited = sum(st == "reference_limited" for _, _, st, _ in res)
    assert limited + sum(st == "pass" for _, _, st, _ in res) == len(res)
    # C2: labels are the plan's; collisions carry the complete contributor list
    by_bin = {}
    for c in plan.components:
        by_bin.setdefault(c.output_bin, []).append(c)
    for ln in ls.lines:
        assert ln.phase_convention == "cosine" and ln.frequency_hz == F(ln.output_bin, case.n_out) * ls.fs_out_hz
        comps = by_bin.get(ln.output_bin, [])
        assert ln.contributors == tuple((c.tone, c.image_index) for c in comps)
        assert ln.contributor_kinds == tuple(c.kind for c in comps)
        if not comps:                                                 # C4: unplanned, never an image or alias class
            assert ln.kind == "unplanned" and ln.kind not in RS.COMPONENT_KINDS
            assert ln.status == RS.DETECTION_WITHHELD and ln.detected is None and ln.covariance is None
            assert ln.amplitude_abs >= 0 and math.isfinite(ln.amplitude_abs)      # the value is still reported
        elif len(comps) > 1:
            assert ln.status == RS.COLLISION_UNRESOLVED
        elif ln.line_kind != "interior":
            assert ln.status == RS.NOT_IDENTIFIABLE and ln.amplitude_complex.imag == 0 and ln.phase_rad is None
        else:
            assert ln.status in (RS.LINE_DETECTED, RS.BELOW_NOISE_FLOOR) and ln.kind == comps[0].kind
            assert -math.pi < ln.phase_rad <= math.pi and len(ln.covariance) == 2 and ln.nu > 0
    assert ls.time_origin.startswith("t = 0 at input sample 0") and ls.settle_out_samples == case.settle
    assert not any(hasattr(ls, a) or hasattr(ls.lines[0], a) for a in ("verdict", "passed", "predicted", "defect"))
    if name == "poly_3_2_planned_collision":
        col = [ln for ln in ls.lines if ln.status == RS.COLLISION_UNRESOLVED]
        assert len(col) == 3 and all(len(ln.contributors) == 2 and ln.kind in RS.COMPONENT_KINDS + ("mixed",)
                                     for ln in col)


def _c3_holds() -> bool:
    case = LINE_CASES["poly_3_2_sinc"]
    return all(_c1_holds(case, settle=s) for s in (0, 1, 37, 96, 131))


def test_c3_phases_refer_to_the_c15_origin_for_any_settle():
    assert _c3_holds()
    case = LINE_CASES["poly_2_3_image_on_dc_intended_on_nyquist"]       # a Nyquist line changes sign with odd settle
    assert _c1_holds(case, settle=0) and _c1_holds(case, settle=7)


def test_component_line_errors():
    case = LINE_CASES["poly_3_2_sinc"]
    d = decl(3, 2)
    plan = RS.plan_converter_stimulus(d, [3, 5, 6], 32)
    y = case.capture(settle=0)
    kw = dict(settle_out_samples=0, noise_reference=None, weights="rectangular")
    assert code_of(RS.component_lines, y[:-1], plan, d, **kw) == errors.LENGTH_MISMATCH
    assert code_of(RS.component_lines, np.concatenate([y, [0.0]]), plan, d, **kw) == errors.LENGTH_MISMATCH
    assert code_of(RS.component_lines, y, plan, d, settle_out_samples=1, noise_reference=None,
                   weights="rectangular") == errors.LENGTH_MISMATCH
    bad = y.copy()
    bad[5] = np.inf
    assert code_of(RS.component_lines, bad, plan, d, **kw) == errors.NON_FINITE
    assert code_of(RS.component_lines, y, plan, d, settle_out_samples=0, noise_reference=None,
                   weights="blackman") == errors.BAD_ARGUMENT
    assert code_of(RS.component_lines, y, plan, d, settle_out_samples=-1, noise_reference=None,
                   weights="hann") == errors.BAD_ARGUMENT
    assert code_of(RS.component_lines, y.reshape(2, -1), plan, d, **kw) == errors.BAD_ARGUMENT
    assert code_of(RS.component_lines, y, plan, decl(3, 1), **kw) == errors.BAD_ARGUMENT     # plan of another ratio
    assert code_of(RS.component_lines, y, None, d, **kw) == errors.BAD_ARGUMENT
    short_plan = RS.plan_converter_stimulus(d, [1, 2], 8)                                 # N_out = 24 < min_samples
    assert code_of(RS.component_lines, np.zeros(24), short_plan, d, **kw) == errors.TOO_SHORT
    with config.use(config.load("4.0.0")):                         # a configuration without the `lines` groups
        assert code_of(RS.component_lines, y, plan, d, **kw) == errors.CONFIG_INVALID
    # N11: a converter that drops samples is refused by the length rule
    assert code_of(RS.component_lines, R.mock_drop_samples(y, 10), plan, d, **kw) == errors.LENGTH_MISMATCH


# ===================================================================================== defective converters (AC-RS-6)

def _fails(case, converter, **kw):
    ls, plan = _measure(case, converter=converter)
    return [(b, kind) for b, kind, st, _ in _per_line(case, ls, plan, **kw) if st == "fail"], ls


def test_n01_zero_stuffing_is_exposed_and_correct_prototype_is_not():
    ks = V.kaiser_sinc(3, 97, 10.0, 0.45 / 3)
    case = LineCase("3_1", 3, 1, 32, ((3, 0.5, 0.3), (5, 0.25, -1.1), (7, 0.125, 2.0)), *ks)
    assert _fails(case, None)[0] == []                                           # the correct converter
    fails, ls = _fails(case, lambda x: R.mock_zero_stuff(x, 3))
    assert fails and {k for _, k in fails} <= {"image", "folded_image", "intended"} and \
        any(k in ("image", "folded_image") for _, k in fails)
    assert _fails(case, lambda x: R.mock_zero_stuff(x, 3), taps=np.array([1.0]), j0=0)[0] == []
    amp = {t: a for t, (_, a, _) in enumerate(case.tones)}                      # every component at A / L
    for ln in ls.lines:
        if len(ln.contributors) == 1 and ln.line_kind == "interior":
            assert abs(ln.amplitude_abs - amp[ln.contributors[0][0]] / 3) <= 1e-9 * amp[ln.contributors[0][0]]


def test_n03_branch_order_is_exposed_by_route_a_and_by_lines():
    rec, taps, j0, L, M, _, _ = _route_a("3_2_sinc97", converter=R.mock_polyphase_n03_branch_order_reversed)
    assert rec.status == RS.PROTOTYPE_RECOVERED and rec.taps.tobytes() != taps.tobytes()
    assert sorted(rec.taps.tolist()) != [] and np.count_nonzero(rec.taps != taps) > taps.size // 2
    case = LINE_CASES["poly_3_2_sinc"]
    fails, _ = _fails(case, lambda x: R.mock_polyphase_n03_branch_order_reversed(x, case.taps, case.j0, 3, 2, 96))
    assert fails


def test_n04_gain_error_is_exposed_by_route_a_band_figures_and_lines():
    gain = 1.0 / 3.0
    rec, taps, j0, L, M, _, _ = _route_a(
        "3_2_sinc97", converter=lambda x, h, j, l, m, n: R.mock_polyphase_gain(x, h, j, l, m, n, gain))
    assert rec.taps.tobytes() == (taps * gain).tobytes() and rec.taps.tobytes() != taps.tobytes()
    band = [_bs("pass", "passband", 0, F(1, 10))]
    good = RS.band_figures(taps, band, L=3, **DEFAULT)[0]
    bad = RS.band_figures(rec.taps, band, L=3, **DEFAULT)[0]
    assert abs(bad.dc_gain_over_L / good.dc_gain_over_L - gain) <= 2 * math.ulp(gain)
    assert abs((bad.refined_max_db - good.refined_max_db) - 20 * math.log10(gain)) < 1e-9     # -20 log10 L dB
    case = LINE_CASES["poly_3_2_sinc"]
    fails, _ = _fails(case, lambda x: R.mock_polyphase_gain(x, case.taps, case.j0, 3, 2, 96, gain))
    assert any(k == "intended" for _, k in fails)


def test_n05_unfiltered_decimator_is_exposed_on_decimation_alias_lines():
    case = LINE_CASES["poly_1_3_decimator_alias_on_dc"]
    fails, ls = _fails(case, lambda x: R.mock_decimate_no_filter(x, 3))
    assert any(k == "decimation_alias" for _, k in fails)
    alias = ls.by_bin()[24]                                           # tone 40 (10 kHz) folds to bin 24 at full level
    assert alias.kind == "decimation_alias" and abs(alias.amplitude_abs - 0.0625) < 1e-12
    assert _fails(case, lambda x: R.mock_decimate_no_filter(x, 3), taps=np.array([1.0]), j0=0)[0] == []


def test_n06_perturbed_tap_is_exposed_by_route_a_and_by_the_stopband_figure():
    idx, delta = 40, 1e-3
    rec, taps, j0, L, M, _, _ = _route_a(
        "3_2_sinc97",
        converter=lambda x, h, j, l, m, n: R.mock_polyphase_perturbed_tap(x, h, j, l, m, n, idx, delta))
    assert np.flatnonzero(rec.taps != taps).tolist() == [idx]
    band = [_bs("stop", "stopband", F(1, 4), F(1, 2))]
    declared = RS.band_figures(taps, band, L=3, **DEFAULT)[0]
    measured = RS.band_figures(rec.taps, band, L=3, **DEFAULT)[0]
    assert measured.refined_extremum_db > declared.certified_bound_db
    ref = K.certified_power_bound(taps, (0.25, 0.5))
    assert measured.refined_max_power > ref.upper


def _weyl_noise(n: int = 1024, level: float = 1e-9) -> np.ndarray:
    """Declared deterministic stand-in for a noise-only capture (Weyl sequence, no seed): nu = n - 1 >= 1000 (R3-1)."""
    return level * (2.0 * np.mod(np.arange(1, n + 1) * 0.6180339887498949, 1.0) - 1.0)


def test_n09_fixed_point_lines_are_black_box_anomalies_never_images_or_aliases():
    case = LINE_CASES["poly_3_2_sinc"]
    noise = _weyl_noise()
    ls, plan = _measure(case, noise=noise)                                             # the correct converter
    assert not [ln for ln in ls.lines if ln.status == RS.BLACK_BOX_ANOMALY]
    assert all(ln.status == RS.BELOW_NOISE_FLOOR and ln.detected is False and ln.nu == 1023.0
               for ln in ls.lines if ln.kind == "unplanned")
    assert not any(st == "fail" for _, _, st, _ in _per_line(case, ls, plan))
    fixed = lambda x: R.mock_polyphase_fixed_point(x, case.taps, case.j0, 3, 2, 96, 12)      # noqa: E731
    ls, plan = _measure(case, converter=fixed, noise=noise)
    res = _per_line(case, ls, plan)
    assert any(st == "fail" and kind == "unplanned" for _, kind, st, _ in res)
    anomalies = [ln for ln in ls.lines if ln.status == RS.BLACK_BOX_ANOMALY]
    assert anomalies and all(ln.kind == "unplanned" and ln.contributors == () for ln in anomalies)
    assert all(ln.status != RS.BLACK_BOX_ANOMALY for ln in ls.lines if ln.kind != "unplanned")
    # without a noise reference the decision is withheld, and the anomalous value is still in the record
    ls2, _ = _measure(case, converter=fixed)
    assert all(ln.status == RS.DETECTION_WITHHELD for ln in ls2.lines if ln.kind == "unplanned")
    assert max(ln.amplitude_abs for ln in ls2.lines if ln.kind == "unplanned") > 1e-6


def test_heritage_fixtures_are_measured_like_any_converter_and_never_classed_as_defects():
    for name in ("heritage_H02_drop_sample_rho_7_5", "heritage_H03_linear_rho_3_8"):
        assert _c1_holds(LINE_CASES[name])
        ls, _ = _measure(LINE_CASES[name])
        assert {ln.status for ln in ls.lines} <= {RS.LINE_DETECTED, RS.BELOW_NOISE_FLOOR, RS.NOT_IDENTIFIABLE,
                                                  RS.COLLISION_UNRESOLVED, RS.DETECTION_WITHHELD}
        images = [ln for ln in ls.lines if ln.kind in ("image", "folded_image")]
        assert images and max(ln.amplitude_abs for ln in images) > 1e-3        # strong images: measured, not judged
    src = (SRC / "analysis" / "resampling.py").read_text(encoding="utf-8")
    assert "signals" not in _imports(SRC / "analysis" / "resampling.py") and "HERITAGE" not in src


# ===================================================================================== mutations of the production code

def _p_holds() -> bool:
    return all(_plan_matches_reference(L, M, u, t) for L, M, u, t in
               ((3, 2, 8, [1, 3]), (2, 3, 8, [8, 1]), (4, 1, 8, [0, 3]), (1, 3, 8, [8, 5]), (3, 2, 8, [3, 5]),
                (5, 7, 6, [2, 9])))


def _b_holds(**settings) -> bool:
    make, L, bands = BAND_CASES["sinc97_L3"]
    return _band_checks(np.asarray(make()), L, bands, **settings) == []


def _c2_holds() -> bool:
    case = LINE_CASES["poly_3_2_planned_collision"]
    ls, plan = _measure(case)
    return all(len(ln.contributors) == sum(c.output_bin == ln.output_bin for c in plan.components) for ln in ls.lines)


def _c4_holds() -> bool:
    ls, _ = _measure(LINE_CASES["poly_3_2_sinc"])
    return all(ln.kind not in RS.COMPONENT_KINDS for ln in ls.lines if not ln.contributors)


def _wrong_sign(n, k0, L, M):
    nm = n * M
    return (nm // L + k0) * L + nm % L


def _no_branch_phase(n, k0, L, M):
    return (n * M // L - k0) * L


MUTANTS = [
    ("fold_at_fs_in", "_fold_rate", lambda d: d.fs_in_hz, _p_holds),
    ("dropped_component", "_unfolded_frequencies",
     lambda c, d, u: [(i, F(c, d.M * u) * d.fs_in_hz + i * d.fs_in_hz) for i in range(d.L - 1)], _p_holds),
    ("conjugation_inverted", "_conjugated", lambda fo: fo.kind == "interior" and fo.residual > 0, _p_holds),
    ("nyquist_counted_as_folded", "_component_kind",
     lambda i, f, fs: ("decimation_alias" if 2 * f >= fs else "intended") if i == 0 else
     ("folded_image" if 2 * f >= fs else "image"), _p_holds),
    ("collisions_not_grouped", "_collision_groups", lambda by_bin: (), _p_holds),
    ("ratio_not_reduced", "_euclid", lambda a, b: 1, _d1_holds),
    ("route_a_k0_sign", "_polyphase_tap_index", _wrong_sign, lambda: _a1_holds("3_2_sinc97", True)),
    ("route_a_branch_phase_ignored", "_polyphase_tap_index", _no_branch_phase,
     lambda: _a1_holds("3_2_sinc97", False)),
    ("taylor_remainder_omitted", "_taylor_remainder", lambda S, order, w: 0.0 * w,
     lambda: _b_holds(grid_cells_per_lobe=2, taylor_order=1, refinement_candidates=4)),
    ("derivative_terms_omitted", "_side_spread",
     lambda g, Em, S, order, w, side, sense: np.where(w > 0, RS._taylor_remainder(S, order, w), 0.0),
     lambda: _b_holds(grid_cells_per_lobe=4, taylor_order=12, refinement_candidates=4)),
    ("origin_rotation_omitted", "_to_origin", lambda v, cov, b, n, s, kind: (v, cov), _c3_holds),
    ("unplanned_line_called_image", "_unplanned_kind", lambda: "image", _c4_holds),
    ("contributors_truncated", "_contributors", lambda comps: ((comps[0].tone, comps[0].image_index),), _c2_holds),
]


@pytest.mark.parametrize("name,attr,mutant,check", MUTANTS, ids=[m[0] for m in MUTANTS])
def test_production_mutation_is_detected(name, attr, mutant, check, monkeypatch):
    assert check(), "the check must hold on the unmodified production code"
    monkeypatch.setattr(RS, attr, mutant)
    assert not check(), f"mutant {name} survives its named check"
