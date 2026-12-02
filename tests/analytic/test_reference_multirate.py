"""Tests of the independent multirate reference ``dsp_lab.reference.multirate`` (C13 planned module, owner M2.4; C15).

Every public function is checked by (C13, review document 16 section 7):
* unit tests against hand-derived integer or rational values;
* boundary tests (L = 1, M = 1, one-tap filters, DC and Nyquist bins, zero delay, non-reduced ratios refused);
* a second, mathematically distinct computation: SciPy (``upfirdn``, ``group_delay``; tests only), a naive
  direct-sum converter written here, ``reference/folding.zone_fold`` (zone reflection) and brute-force DFTs;
* mutation tests: a deliberately wrong rule must be rejected by the criterion that accepts the real one.

No random numbers: every fixture is a deterministic formula (no seed root is spent). Tolerances are exact (integer
or rational equality, or bitwise equality of recovered taps) unless an a-priori rounding bound is stated.
Run: ``OMP_NUM_THREADS=1 PYTHONPATH=src python -m pytest -q tests/analytic/test_reference_multirate.py``.
"""

from __future__ import annotations

import ast
import inspect
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
import scipy.signal as ss

from dsp_lab.reference import folding as FOLD
from dsp_lab.reference import kernels as K
from dsp_lab.reference import multirate as MR

U = 2.0 ** -53
MR_PY = Path(MR.__file__)
PUBLIC_FUNCS = [n for n in MR.__all__ if inspect.isfunction(getattr(MR, n))]


# ===================================================================================== helpers (independent)

def det_taps(n: int, salt: int = 0) -> np.ndarray:
    """Deterministic non-symmetric taps (no RNG): cos of a Weyl sequence, distinct and non-zero."""
    k = np.arange(n, dtype=np.float64)
    return np.cos(2.399963229728653 * (k + 1) + 0.7 * salt) + 0.05 * (k + 1) / n


def int_symmetric_taps(n: int, salt: int = 0) -> np.ndarray:
    """Exactly symmetric taps with small, generic integer values (distinct within the half, so no accidental
    symmetry of the decimated round trip; convolutions of them are exact in binary64)."""
    half = [1 + ((k + 1) * (k + 2 + salt) * 7) % 97 for k in range((n + 1) // 2)]
    return np.array([half[min(k, n - 1 - k)] for k in range(n)], dtype=np.float64)


def converter(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int) -> np.ndarray:
    """Naive converter on a finite input (zero outside): y[n] = sum_k x[k] h[nM - kL - j0]; plain loops."""
    y = np.zeros(n_out)
    for n in range(n_out):
        acc = 0.0
        for k in range(x.size):
            j = n * M - k * L - j0
            if 0 <= j < h.size:
                acc += x[k] * h[j]
        y[n] = acc
    return y


def periodic_converter(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int) -> np.ndarray:
    """Periodic steady state: y[n] = sum_j h[j - j0] x[(nM - j)/L mod N] over j = nM (mod L)."""
    N = x.size
    j = np.arange(j0, j0 + h.size)
    y = np.zeros(n_out)
    for n in range(n_out):
        J = n * M - j
        ok = np.mod(J, L) == 0
        y[n] = float(np.dot(h[ok], x[np.mod(J[ok] // L, N)]))
    return y


# ===================================================================================== module contract

def test_module_imports_only_numpy_and_stdlib():
    tree = ast.parse(MR_PY.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    assert set(names) <= {"__future__", "math", "fractions", "typing", "numpy"}, names


def test_module_never_calls_an_fft():
    tree = ast.parse(MR_PY.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Attribute) and n.attr == "fft" for n in ast.walk(tree))


@pytest.mark.parametrize("name", PUBLIC_FUNCS)
def test_every_public_function_documents_units_phase_and_exactness(name):
    doc = inspect.getdoc(getattr(MR, name)) or ""
    for key in ("Units", "Phase convention", "Exactness (C10)", "Smoothness class"):
        assert key in doc, (name, key)
    assert MR.EXACTNESS[name] == "exact"


def test_exactness_table_covers_exactly_the_public_functions():
    assert set(MR.EXACTNESS) == set(PUBLIC_FUNCS)


def test_non_reduced_or_invalid_ratios_are_refused():
    for L, M in ((2, 4), (6, 4), (0, 1), (1, 0), (True, 1)):
        with pytest.raises(ValueError):
            MR.prototype_index(0, 0, L, M)
    with pytest.raises(ValueError):
        MR.convert_delay(1, "in_samples", "minutes", L=2, M=1, fs_in_hz=48000)
    with pytest.raises(ValueError):
        MR.convert_delay(1, "in_samples", "s", L=2, M=1, fs_in_hz=0)


# ===================================================================================== REF-PROTO

def test_prototype_index_unit_values():
    assert MR.prototype_index(0, 0, 3, 2) == 0
    assert MR.prototype_index(5, 1, 3, 2) == 5 * 2 - 3
    assert MR.prototype_index(np.arange(4), 2, 160, 147).tolist() == [n * 147 - 320 for n in range(4)]
    assert MR.impulse_residue_classes([0], 3, 2) == (0,)
    assert MR.impulse_residue_classes([0, 1], 3, 2) == (0, 1)
    assert MR.phase_coverage([0, 3], 5, 3) == F(1, 3)          # 0 and 3 are the same residue mod 3
    assert MR.phase_coverage(range(7), 5, 7) == 1


PROTO_CASES = [(3, 2, 49, 0), (2, 3, 37, 0), (5, 7, 71, 0), (5, 7, 71, -35), (1, 3, 25, 0), (4, 1, 33, -16),
               (160, 147, 2561, -1280), (1, 1, 5, 0), (7, 3, 2, 0)]


@pytest.mark.parametrize("L,M,lh,j0", PROTO_CASES)
def test_recover_prototype_separate_captures_bitwise(L, M, lh, j0):
    """Second computation: impulse responses of the naive direct-sum converter (and SciPy's upfirdn for j0 = 0)."""
    h = det_taps(lh)
    rec = np.full(lh, np.nan)
    shift = M * (-(-max(0, -j0) // (L * M)))           # impulses late enough that output 0 precedes the support
    for r in range(M):
        k0 = r + shift
        x = np.zeros(k0 + 1)
        x[k0] = 1.0
        n_out = (k0 * L + j0 + lh) // M + 2
        y = converter(x, h, j0, L, M, max(n_out, 1)) if lh * M < 20000 else None
        if y is None:                                  # long prototype: SciPy, shifted to the absolute index axis
            y = ss.upfirdn(h, x, up=L, down=1)
            y = np.concatenate([np.zeros(max(0, j0)), y])[max(0, -j0):]
            y = y[::M][:max(n_out, 1)]
            y = np.pad(y, (0, max(0, n_out - y.size)))
        taps, cov = MR.recover_prototype(y, [k0], L, M, j0, lh)
        rec[cov] = taps[cov]
    assert np.array_equal(rec, h)                       # bitwise: recovery reads the output samples


@pytest.mark.parametrize("L,M,lh", [(3, 2, 49), (2, 3, 37), (5, 7, 71), (147, 160, 257), (1, 4, 9)])
def test_recover_prototype_one_spaced_capture_against_upfirdn(L, M, lh):
    h = det_taps(lh, salt=1)
    pos, S = MR.spaced_impulse_positions(L, M, lh)
    assert S % M == 1 % M and S * L >= lh and len(pos) == M
    assert MR.phase_coverage(pos, L, M) == 1
    x = np.zeros(pos[-1] + 1)
    x[list(pos)] = 1.0
    y = ss.upfirdn(h, x, up=L, down=M)                  # SciPy: h on indices 0.. (j0 = 0)
    taps, cov = MR.recover_prototype(y, pos, L, M, 0, lh)
    assert cov.all() and np.array_equal(taps, h)


def test_spaced_impulse_spacing_is_minimal():
    for L in range(1, 8):
        for M in range(1, 8):
            if math.gcd(L, M) != 1:
                continue
            for lh in (1, 2, 5, 17, 64):
                _, S = MR.spaced_impulse_positions(L, M, lh)
                smaller = [s for s in range(1, S) if s % M == 1 % M and s * L >= lh]
                assert not smaller


def test_recover_prototype_boundaries():
    # M = 1: one impulse covers every tap (interpolator)
    h = det_taps(13)
    y = converter(np.array([1.0]), h, 0, 4, 1, 16)
    taps, cov = MR.recover_prototype(y, [0], 4, 1, 0, 13)
    assert cov.all() and np.array_equal(taps, h)
    # capture starting at a later output index n0
    taps2, cov2 = MR.recover_prototype(y[3:], [0], 4, 1, 0, 13, n0=3)
    assert np.array_equal(taps2[cov2], h[3:]) and not cov2[:3].any()
    # one tap
    taps3, cov3 = MR.recover_prototype([2.5], [0], 1, 1, 0, 1)
    assert taps3.tolist() == [2.5] and cov3.all()


def test_mutation_prototype_index_sign_is_detected():
    """R10: phases misassigned (k0 L with the wrong sign) give permuted taps: bitwise recovery fails."""
    L, M, lh = 3, 2, 49
    h = det_taps(lh)
    rec = np.full(lh, np.nan)
    for k0 in range(M):
        x = np.zeros(k0 + 1)
        x[k0] = 1.0
        y = converter(x, h, 0, L, M, (k0 * L + lh) // M + 2)
        n = np.arange(y.size)
        j = n * M + k0 * L                             # mutant: + k0 L
        ok = (j >= 0) & (j < lh)
        rec[j[ok]] = y[ok]
    assert not np.array_equal(rec, h)


def test_mutation_spacing_not_one_mod_m_or_too_short_is_detected():
    L, M, lh = 3, 4, 40
    bad = [q * 8 for q in range(M)]                    # S = 8 = 0 (mod 4): every impulse on residue 0
    assert MR.phase_coverage(bad, L, M) == F(1, 4)
    pos = [q * 5 for q in range(M)]                    # S = 5 = 1 (mod 4) but S L = 15 < 40: overlap
    x = np.zeros(pos[-1] + 1)
    x[pos] = 1.0
    y = ss.upfirdn(det_taps(lh), x, up=L, down=M)
    with pytest.raises(ValueError):
        MR.recover_prototype(y, pos, L, M, 0, lh)


# ===================================================================================== REF-RT

RT_CASES = [(2, 31, 33, 0, 0), (2, 7, 5, -3, -2), (3, 49, 52, 0, 0), (4, 63, 65, -31, -32), (5, 4, 3, 2, -6),
            (1, 9, 4, 0, 0), (6, 2, 2, 0, 0)]


@pytest.mark.parametrize("L,lh,lg,hj0,gj0", RT_CASES)
def test_round_trip_taps_against_explicit_chain(L, lh, lg, hj0, gj0):
    """Second computation: up by L (zero stuffing), h, g, down by L, applied to an impulse on absolute indices."""
    h, g = det_taps(lh), det_taps(lg, salt=2)
    p, m0, bound = MR.round_trip_taps(h, g, L, h_j0=hj0, g_j0=gj0, return_bound=True)
    # explicit chain on an absolute index axis with offset o so that every index is non-negative
    o = L * (abs(hj0) + abs(gj0) + 2)
    v = np.zeros(o + L + lh + lg + 2 * L)
    v[o] = 1.0                                          # input impulse at k = 0 -> high-rate index 0
    w = np.convolve(np.convolve(v, h), g)               # w[t] at absolute index t - o + hj0 + gj0
    shift = hj0 + gj0
    m = np.arange(m0, m0 + p.size)
    t = m * L - shift + o
    assert np.all(np.abs(w[t] - p) <= bound + 4 * U * np.abs(p))
    sup = MR.round_trip_support(lh, lg, L, h_j0=hj0, g_j0=gj0)
    assert sup["n_taps"] == p.size and sup["m_first_in_samples"] == m0
    # no further non-zero round-trip taps outside the support
    allm = (np.arange(w.size) + shift - o)
    on_grid = np.mod(allm, L) == 0
    outside = on_grid & ((allm // L < m0) | (allm // L > m0 + p.size - 1))
    assert np.all(w[outside] == 0.0)


@pytest.mark.parametrize("L", (2, 3, 4))
def test_round_trip_spectral_identity(L):
    """PP-3: P(nu) = (1/L) sum_k Q((nu - k)/L), Q = HG, with the kernel module's direct sums (third computation)."""
    h, g = det_taps(19), det_taps(23, salt=3)
    p, m0 = MR.round_trip_taps(h, g, L, h_j0=-9, g_j0=-11)
    q = np.convolve(h, g)
    nu = np.linspace(0, 0.5, 41)
    P = K.fir_response(p, nu, m0)
    Q = sum(K.fir_response(q, (nu - k) / L, -20) for k in range(L)) / L
    assert np.max(np.abs(P - Q)) <= 1e-12 * np.sum(np.abs(q))


def test_mutation_round_trip_sampling_phase_is_detected():
    h, g = det_taps(31), det_taps(33, salt=2)
    p, _ = MR.round_trip_taps(h, g, 2)
    q = np.convolve(h, g)
    n = min(p.size, q[1::2].size)
    assert np.max(np.abs(q[1::2][:n] - p[:n])) > 0.1      # mutant: (h*g)[mL + 1]


def test_round_trip_zero_support_is_refused():
    with pytest.raises(ValueError):
        MR.round_trip_taps([1.0], [1.0], 4, h_j0=1, g_j0=1)   # q at index 2 only: no multiple of 4


# ===================================================================================== REF-RT-LP

def _brute_lp(lh: int, lg: int, L: int, hj0: int, gj0: int) -> tuple[bool, F | None]:
    h, g = int_symmetric_taps(lh), int_symmetric_taps(lg, salt=1)
    p, m0 = MR.round_trip_taps(h, g, L, h_j0=hj0, g_j0=gj0)
    sym = bool(np.array_equal(p, p[::-1]))
    return sym, (F(2 * m0 + p.size - 1, 2) if sym else None)


def test_round_trip_linear_phase_rule_exhaustive():
    """REF-RT-LP against a brute-force symmetry check of exact integer taps (generalised origins)."""
    checked = disagreements = 0
    for L in range(1, 7):
        for lh in range(1, 13):
            for lg in range(1, 13):
                for hj0, gj0 in ((0, 0), (-1, 2), (-(lh // 2), -(lg // 2)), (3, -5)):
                    if MR.round_trip_support(lh, lg, L, h_j0=hj0, g_j0=gj0)["n_taps"] == 0:
                        continue
                    rule = MR.round_trip_linear_phase(lh, lg, L, h_j0=hj0, g_j0=gj0)
                    sym, delay = _brute_lp(lh, lg, L, hj0, gj0)
                    checked += 1
                    disagreements += (rule["linear_phase"] != sym) or (sym and rule["delay_in_samples"] != delay)
    assert checked > 2500 and disagreements == 0


def test_round_trip_linear_phase_pp6_form_and_group_delay():
    """With both origins 0 the rule is 'L divides lh + lg - 2 or one tap'; the delay equals SciPy's group delay."""
    for L in range(2, 7):
        for lh in range(3, 25):
            for lg in range(3, 25):
                rule = MR.round_trip_linear_phase(lh, lg, L)
                assert rule["linear_phase"] == ((lh + lg - 2) % L == 0 or lh + lg - 1 <= L)
    h, g = int_symmetric_taps(31), int_symmetric_taps(33, salt=1)
    rule = MR.round_trip_linear_phase(31, 33, 2)
    p, m0 = MR.round_trip_taps(h, g, 2)
    _, gd = ss.group_delay((p, [1.0]), w=np.linspace(0.1, 1.0, 7))
    assert rule["linear_phase"] and rule["delay_in_samples"] == F(31, 2) == rule["nominal_delay_in_samples"]
    assert np.max(np.abs(gd + m0 - 15.5)) <= 1e-9          # PP-3: 15.5 input samples, not an integer
    # PP-3 observation: 31/33 taps at L = 2 give the nominal delay 15.5, not linear phase
    r2 = MR.round_trip_linear_phase(31, 32, 2)
    assert not r2["linear_phase"] and r2["nominal_delay_in_samples"] == F(61, 4)


def test_round_trip_single_tap_is_a_pure_delay_not_the_nominal_one():
    r = MR.round_trip_linear_phase(2, 2, 4)                 # q on 0..2, only q[0] is sampled
    assert r["single_tap"] and r["linear_phase"]
    assert r["delay_in_samples"] == 0 and r["nominal_delay_in_samples"] == F(1, 4)


def test_mutation_round_trip_rule_without_single_tap_exception_is_detected():
    disagreements = 0
    for L in range(2, 7):
        for lh in range(1, 8):
            for lg in range(1, 8):
                sym, _ = _brute_lp(lh, lg, L, 0, 0)
                disagreements += sym != ((lh + lg - 2) % L == 0)     # mutant rule
    assert disagreements > 0


# ===================================================================================== REF-NYQ

@pytest.mark.parametrize("L", (2, 3, 4, 8))
def test_nyquist_taps_residual_and_sample_passing(L):
    half = 6 * L
    j = np.arange(-half, half + 1)
    h = np.sinc(j / L) * np.kaiser(j.size, 8.0)          # cutoff 1/(2L), centre tap 1: Nyquist(L)
    r = MR.nyquist_taps_residual(h, -half, L, 0)
    assert r["centre_tap"] == 1.0 and r["max_abs_off_centre_tap"] <= 1e-15 and r["taps_checked"] == 12
    x = np.cos(0.37 * np.arange(40)) + 0.1
    y = ss.upfirdn(h, x, up=L)                           # SciPy: index 0 = j0 = -half
    assert np.max(np.abs(y[half::L][:x.size] - x)) <= 64 * U
    non = 2 * (0.45 / L) * np.sinc(2 * (0.45 / L) * j) * L
    assert MR.nyquist_taps_residual(non, -half, L, 0)["max_abs_off_centre_tap"] > 0.01
    # mutation: wrong centre
    assert MR.nyquist_taps_residual(h, -half, L, 1)["max_abs_off_centre_tap"] > 0.1


def test_nyquist_boundaries():
    assert MR.nyquist_taps_residual([1.0], 0, 3, 0) == {"centre_tap": 1.0, "max_abs_off_centre_tap": 0.0,
                                                        "taps_checked": 0}
    with pytest.raises(ValueError):
        MR.nyquist_taps_residual([1.0, 2.0], 0, 2, 5)


# ===================================================================================== REF-LM-PLAN

def _zone_bins(c: int, L: int, M: int, u: int) -> list[tuple[int, int]]:
    """Second computation: exact frequencies folded by reference/folding.zone_fold (zone reflection)."""
    fs_in = F(1)
    n_in, n_out = M * u, L * u
    fs_out = fs_in * L / M
    out = []
    for i in range(L):
        fa, direction, _ = FOLD.zone_fold(F(c, n_in) * fs_in + i * fs_in, fs_out)
        b = fa / fs_out * n_out
        assert b.denominator == 1
        out.append((int(b), direction))
    return out


def test_tone_output_bins_against_zone_reflection_exhaustive():
    checked = 0
    for L in range(1, 7):
        for M in range(1, 7):
            if math.gcd(L, M) != 1:
                continue
            for u in range(1, 9):
                for c in range(0, M * u // 2 + 1):
                    rec = MR.tone_output_bins(c, L, M, u)
                    ref = _zone_bins(c, L, M, u)
                    for r, (b, d) in zip(rec, ref):
                        assert r["bin"] == b
                        if r["kind"] == "interior":
                            assert r["conjugated"] == (d < 0)
                        assert r["bin"] % u in (c % u, (-c) % u)
                    checked += 1
    assert checked > 500


@pytest.mark.parametrize("L,M,u,c", [(3, 2, 8, 3), (2, 3, 8, 5), (5, 4, 6, 7), (3, 2, 8, 4), (2, 3, 6, 6)])
def test_tone_output_bins_against_brute_force_dft(L, M, u, c):
    """The bins and conjugation flags predict the measured lines of the periodic direct-sum converter."""
    n_in, n_out = M * u, L * u
    h = K.lagrange_fd_coefficients(3, 1.37)              # any taps; the point is where lines appear
    h = np.concatenate([h, det_taps(2 * L + 3)])
    x = np.cos(2 * np.pi * np.mod(c * np.arange(n_in), n_in) / n_in + 0.4)
    y = periodic_converter(x, h, -2, L, M, n_out)
    X = np.array([np.sum(y * np.exp(-2j * np.pi * np.mod(b * np.arange(n_out), n_out) / n_out))
                  for b in range(n_out // 2 + 1)])
    present = {b for b in range(n_out // 2 + 1) if abs(X[b]) > 1e-9}
    predicted = {r["bin"] for r in MR.tone_output_bins(c, L, M, u)}
    assert present <= predicted
    # phase of an interior, non-colliding component follows the conjugation flag
    cs = K.lm_image_components(F(c, n_in), F(1), L, M, h, j0=-2, amplitude=1.0, phase_rad=0.4)
    recs = MR.tone_output_bins(c, L, M, u)
    counts = {}
    for r in recs:
        counts[r["bin"]] = counts.get(r["bin"], 0) + 1
    for r, comp in zip(recs, cs.components):
        if r["kind"] == "interior" and counts[r["bin"]] == 1 and abs(comp.amplitude) > 1e-6:
            meas = 2 * X[r["bin"]] / n_out
            pred = np.conj(comp.amplitude) if r["conjugated"] else comp.amplitude
            assert abs(meas - pred) <= 1e-12


def test_tone_output_bins_boundaries():
    assert [r["kind"] for r in MR.tone_output_bins(0, 1, 1, 4)] == ["dc"]
    assert [r["kind"] for r in MR.tone_output_bins(2, 1, 1, 4)] == ["nyquist"]
    r = MR.tone_output_bins(4, 2, 3, 8)                  # f = fs_in / 6, L/M = 2/3
    assert r[0]["unfolded_bin"] == 4 and r[1]["unfolded_bin"] == (4 + 24) % 16 and r[1]["bin"] == 4
    r = MR.tone_output_bins(8, 2, 3, 8)                  # f = fs_in / 3 = fs_out / 2: intended at Nyquist,
    assert r[0]["kind"] == "nyquist" and r[1]["kind"] == "dc"     # its first image at DC (boundary case)
    with pytest.raises(ValueError):
        MR.tone_output_bins(13, 2, 3, 8)                  # above the input Nyquist bin (12)


def test_mutation_tone_output_bins_are_detected():
    """Mutants: unfolded bin c + i L u (L for M); conjugation flag dropped."""
    L, M, u, c = 3, 2, 8, 3
    ref = _zone_bins(c, L, M, u)
    wrong = [((c + i * L * u) % (L * u)) for i in range(L)]
    wrong = [min(b, L * u - b) for b in wrong]
    assert wrong != [b for b, _ in ref]
    # dropped conjugation flag: the predicted phase of a conjugated interior line no longer matches the
    # brute-force DFT of the periodic direct-sum converter
    n_in, n_out = M * u, L * u
    h = np.concatenate([K.lagrange_fd_coefficients(3, 1.37), det_taps(2 * L + 3)])
    x = np.cos(2 * np.pi * np.mod(c * np.arange(n_in), n_in) / n_in + 0.4)
    y = periodic_converter(x, h, -2, L, M, n_out)
    cs = K.lm_image_components(F(c, n_in), F(1), L, M, h, j0=-2, amplitude=1.0, phase_rad=0.4)
    recs = MR.tone_output_bins(c, L, M, u)
    exposed = 0
    for r, comp in zip(recs, cs.components):
        if r["conjugated"]:
            meas = 2 * np.sum(y * np.exp(-2j * np.pi * np.mod(r["bin"] * np.arange(n_out), n_out) / n_out)) / n_out
            exposed += abs(meas - comp.amplitude) > 1e-3 * abs(comp.amplitude)      # mutant: no conjugate
            assert abs(meas - np.conj(comp.amplitude)) <= 1e-12                      # real rule
    assert exposed >= 1


def test_plan_collisions_against_bin_sets_exhaustive():
    """Second computation: two tones collide iff their folded output bin sets intersect (L, M <= 4, u <= 10)."""
    for L, M in ((1, 1), (2, 1), (3, 2), (2, 3), (4, 3), (3, 4)):
        for u in range(1, 11):
            cmax = M * u // 2
            for c1 in range(cmax + 1):
                b1 = {r["bin"] for r in MR.tone_output_bins(c1, L, M, u)}
                s1 = bool({0, L * u // 2} & b1) if (L * u) % 2 == 0 else 0 in b1
                selfhit = len(b1) < L or s1
                rule_self = c1 in MR.plan_collisions([c1], u)["self"]
                if L >= 2:                                 # with one component a tone cannot meet itself
                    assert rule_self == selfhit, (L, M, u, c1)
                for c2 in range(c1 + 1, cmax + 1):
                    b2 = {r["bin"] for r in MR.tone_output_bins(c2, L, M, u)}
                    rule = bool(MR.plan_collisions([c1, c2], u)["pairs"])
                    assert rule == bool(b1 & b2), (L, M, u, c1, c2)


def test_plan_collisions_finding_f_lm_1():
    """F-LM-1: tones 401 and 601 at u = 8 collide (both = 1 mod 8)."""
    r = MR.plan_collisions([401, 601], 8)
    assert r["pairs"] == [(401, 601)] and not r["separable"]
    assert MR.plan_collisions([1, 2, 3], 8)["separable"]
    assert MR.plan_collisions([4], 8)["self"] == [4]


# ===================================================================================== C15 latency units

def test_convert_delay_exact_table():
    L, M, fs = 160, 147, F(44100)
    assert MR.convert_delay(147, "in_samples", "out_samples", L=L, M=M, fs_in_hz=fs) == 160
    assert MR.convert_delay(1, "in_samples", "high_rate_samples", L=L, M=M, fs_in_hz=fs) == 160
    assert MR.convert_delay(44100, "in_samples", "s", L=L, M=M, fs_in_hz=fs) == 1
    assert MR.convert_delay(48000, "out_samples", "s", L=L, M=M, fs_in_hz=fs) == 1
    assert MR.convert_delay(160 * 147, "high_rate_samples", "out_samples", L=L, M=M, fs_in_hz=fs) == 160
    for unit in MR.LATENCY_UNITS:
        for target in MR.LATENCY_UNITS:
            v = F(37, 3)
            back = MR.convert_delay(MR.convert_delay(v, unit, target, L=L, M=M, fs_in_hz=fs), target, unit,
                                    L=L, M=M, fs_in_hz=fs)
            assert back == v
    assert MR.convert_delay(-3, "in_samples", "out_samples", L=2, M=1, fs_in_hz=48000) == -6   # sign kept


def test_convert_delay_float_path_is_correctly_rounded():
    got = MR.convert_delay(0.1, "in_samples", "s", L=3, M=2, fs_in_hz=48000.0)
    assert got == float(F(0.1) / 48000)
    assert isinstance(MR.convert_delay(1, "in_samples", "s", L=3, M=2, fs_in_hz=48000.0), float)


def test_output_sample_input_time_and_record():
    assert MR.output_sample_input_time(160, 160, 147) == 147
    assert MR.output_sample_input_time(1, 3, 2) == F(2, 3)
    rec = MR.latency_record(F(15, 2), "in_samples", L=2, M=1, fs_in_hz=48000)
    assert rec["latency_in_samples"] == F(15, 2) and rec["latency_out_samples"] == 15
    assert rec["latency_high_rate_samples"] == 15 and rec["latency_s"] == F(15, 96000)
    assert set(rec) >= {f"latency_{u}" for u in MR.LATENCY_UNITS}
    zero = MR.linear_phase_prototype_latency(65, -32, L=4, M=1, fs_in_hz=48000)
    assert all(zero[f"latency_{u}"] == 0 for u in MR.LATENCY_UNITS)


@pytest.mark.parametrize("L,M,lh,j0", [(3, 2, 61, 0), (2, 3, 49, 0), (4, 1, 65, -10), (5, 4, 81, 7)])
def test_latency_against_measured_line_phase(L, M, lh, j0):
    """Second computation: the intended line of a periodic direct-sum converter with a symmetric (linear-phase)
    prototype, read by a brute-force DFT at the common origin (C15), has phase phi - 2 pi f tau_s."""
    fs_in = F(48000)
    u = 16
    n_in, n_out = M * u, L * u
    c = 3
    jj = np.arange(lh) - (lh - 1) / 2
    h = L * 2 * (0.4 / L) * np.sinc(2 * (0.4 / L) * jj) * np.kaiser(lh, 8.0)   # symmetric, passband gain L
    x = np.cos(2 * np.pi * np.mod(c * np.arange(n_in), n_in) / n_in + 0.3)
    y = periodic_converter(x, h, j0, L, M, n_out)
    f = F(c, n_in) * fs_in
    fs_out = fs_in * L / M
    line = FOLD.dft_line(y, f, fs_out)
    tau_s = MR.linear_phase_prototype_latency(lh, j0, L=L, M=M, fs_in_hz=fs_in)["latency_s"]
    meas_phase = math.remainder(np.angle(line) - 0.3, 2 * math.pi)
    pred_phase = math.remainder(-2 * math.pi * float(f * tau_s), 2 * math.pi)
    assert abs(math.remainder(meas_phase - pred_phase, 2 * math.pi)) <= 1e-10
    # mutation: latency taken in output samples where input samples are meant (factor M / L) is detected
    rec = MR.linear_phase_prototype_latency(lh, j0, L=L, M=M, fs_in_hz=fs_in)
    wrong_s = rec["latency_out_samples"] / fs_in
    wrong_phase = math.remainder(-2 * math.pi * float(f * wrong_s), 2 * math.pi)
    if L != M and rec["latency_in_samples"] != 0:
        assert abs(math.remainder(meas_phase - wrong_phase, 2 * math.pi)) > 1e-3
