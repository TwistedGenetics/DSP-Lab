"""End-to-end validation of the fractional-delay and resampling references (M2.4 round 3, checkpoint 17 section 5).

Mock converters are computed by DIRECT SUMS written here (no FFT, no SciPy, no call into ``reference/kernels``):
  * a fractional-delay FIR (Lagrange taps), circular;
  * an L/M polyphase converter with windowed-sinc taps, periodic steady state: y[n] = sum_k x[k] h[nM - kL];
  * playback of a table by linear and by Keys interpolation at a rational read increment rho = P/Q:
    y[n] = sum_m x[m] k(n P / Q - m), the kernel evaluated at exact rational arguments (REF-PLAYBACK).
They are driven by exact rational multi-tone inputs (input bins c of an N_in-sample loop, phases reduced exactly).

Their output lines are read by a brute-force DFT of the mock output (``reference/folding.dft_line``, a direct sum
with exact phase reduction) and compared PER LINE (P13) with two predictions built from
``kernels.lm_image_components`` (the unfolded L/M components):
  1. folded by brute force with ``reference/folding.predicted_lines`` (sample the components, direct DFT);
  2. folded analytically with the C16 rule (``reference/folding.zone_fold``: conjugate for a negative residual, the
     real part at DC and Nyquist, coherent complex sums).
Criterion per line: |c_meas - c_pred| <= EPS_REL |c_pred| + eps_abs, eps_abs declared per case from a-priori
rounding bounds (below). Every bin with no predicted line must hold |c_meas| <= eps_abs.

Boundary cases: L = 1 (decimator), M = 1 (interpolator, FD filter), an image exactly on fs_out/2, an image exactly
on DC, an input at its own Nyquist frequency, a DC input, a planned collision (coherent sum of two tones).
Mutations (each must be rejected by the same criterion): a wrong image index, a missing 1/L, a missing conjugation.

No random numbers are used (no seed root is spent).
Run: ``OMP_NUM_THREADS=1 PYTHONPATH=src python -m pytest -q tests/analytic/test_reference_kernels_validation.py``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction as F
from typing import Callable

import numpy as np
import pytest
import scipy.signal as ss

from dsp_lab.reference import folding as FOLD
from dsp_lab.reference import kernels as K
from dsp_lab.reference import multirate as MR

U = 2.0 ** -53
EPS_REL = 1e-9            # AC-RS-2 proposed per-line relative tolerance (declared before the first run)
FS_IN = F(48000)


# ===================================================================================== mock converters (direct sums)

def tone_input(n_in: int, tones: list[tuple[int, float, float]]) -> np.ndarray:
    """x[k] = sum_t A_t cos(2 pi c_t k / N_in + phi_t), the phase (c_t k mod N_in)/N_in reduced exactly."""
    k = np.arange(n_in, dtype=np.int64)
    x = np.zeros(n_in)
    for c, a, phi in tones:
        x += a * np.cos(2.0 * np.pi * (np.mod(c * k, n_in) / n_in) + phi)
    return x


def mock_fd(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Circular FIR: y[n] = sum_k h[k] x[(n - k) mod N] (periodic steady state), plain loops."""
    n_x = x.size
    y = np.zeros(n_x)
    for n in range(n_x):
        acc = 0.0
        for k in range(h.size):
            acc += h[k] * x[(n - k) % n_x]
        y[n] = acc
    return y


def mock_polyphase(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int) -> np.ndarray:
    """Periodic polyphase converter: y[n] = sum_k x[k mod N] h[nM - kL - j0] over the k with a tap, plain loops."""
    n_x = x.size
    y = np.zeros(n_out)
    for n in range(n_out):
        k_hi = (n * M - j0) // L
        k_lo = -((-(n * M - j0 - h.size + 1)) // L)
        acc = 0.0
        for k in range(k_lo, k_hi + 1):
            acc += x[k % n_x] * h[n * M - k * L - j0]
        y[n] = acc
    return y


def linear_exact(t: F) -> F:
    return max(F(0), 1 - abs(t))


def keys_exact(t: F, a: F) -> F:
    """Keys (1981) cubic kernel in exact rationals (written here, independently of reference/kernels)."""
    s = abs(t)
    if s <= 1:
        return (a + 2) * s ** 3 - (a + 3) * s ** 2 + 1
    if s < 2:
        return a * s ** 3 - 5 * a * s ** 2 + 8 * a * s - 4 * a
    return F(0)


def mock_playback(x: np.ndarray, kernel: Callable[[F], F], support: int, P: int, Q: int, n_out: int) -> np.ndarray:
    """Table playback at read increment rho = P/Q input samples per output sample:
    y[n] = sum_m x[m mod N] k(nP/Q - m), the kernel argument exact and the kernel value correctly rounded."""
    n_x = x.size
    y = np.zeros(n_out)
    for n in range(n_out):
        t = F(n * P, Q)
        acc = 0.0
        for m in range(math.floor(t) - support, math.floor(t) + support + 2):
            w = kernel(t - m)
            if w:
                acc += x[m % n_x] * float(w)
        y[n] = acc
    return y


# ===================================================================================== predictions and readings

def components(tones, n_in: int, L: int, M: int, taps: np.ndarray, j0: int, *, scale: float = 1.0):
    """Unfolded components (frequency, cosine-phase amplitude) of every tone, from kernels.lm_image_components."""
    out = []
    for c, a, phi in tones:
        cs = K.lm_image_components(F(c, n_in) * FS_IN, FS_IN, L, M, taps, j0=j0, amplitude=a, phase_rad=phi)
        out += [(comp.frequency_hz, complex(comp.amplitude) * scale, comp.index) for comp in cs.components]
    return out


def fold_analytic(comps, fs_out: F, *, conjugate: bool = True) -> dict[F, complex]:
    """C16 rule by zone reflection: conjugate for a negative residual (odd zone), real part at DC and Nyquist,
    coherent complex sums. ``conjugate=False`` is the missing-conjugation mutant."""
    lines: dict[F, complex] = {}
    for f, s, _ in comps:
        fa, direction, _ = FOLD.zone_fold(f, fs_out)
        if fa == 0 or 2 * fa == fs_out:
            v = complex(s.real, 0.0)
        else:
            v = s.conjugate() if (direction < 0 and conjugate) else s
        lines[fa] = lines.get(fa, 0j) + v
    return lines


def fold_brute(comps, fs_out: F, n_out: int) -> dict[F, complex]:
    return FOLD.predicted_lines([(f, s) for f, s, _ in comps], fs_out, n_out)


def measured_lines(y: np.ndarray, fs_out: F) -> dict[F, complex]:
    """Brute-force DFT of the mock output at every bin 0..N/2 (reference/folding.dft_line: direct sum, exact phase)."""
    n = y.size
    return {F(b, n) * fs_out: FOLD.dft_line(y, F(b, n) * fs_out, fs_out) for b in range(n // 2 + 1)}


def per_line_excess(meas: dict[F, complex], pred: dict[F, complex], eps_abs: float) -> float:
    """max over every bin of |c_meas - c_pred| / (EPS_REL |c_pred| + eps_abs); <= 1 means the P13 criterion holds
    (c_pred = 0 at bins with no predicted line)."""
    assert set(pred) <= set(meas), "a predicted line is not on a bin of the record"
    return max(abs(m - pred.get(f, 0j)) / (EPS_REL * abs(pred.get(f, 0j)) + eps_abs) for f, m in meas.items())


# ===================================================================================== cases

@dataclass(frozen=True)
class Case:
    name: str
    L: int
    M: int
    n_in: int
    tones: tuple[tuple[int, float, float], ...]
    taps: np.ndarray
    j0: int
    mock: str                       # "fd", "poly", "playback_linear", "playback_keys"
    note: str = ""

    @property
    def n_out(self) -> int:
        return self.n_in * self.L // self.M

    @property
    def fs_out(self) -> F:
        return FS_IN * self.L / self.M


def kaiser_sinc(L: int, n: int, beta: float, cutoff: float) -> tuple[np.ndarray, int]:
    """Declared fixture taps (the design only generates the declaration; expected values use the taps)."""
    c = (n - 1) // 2
    j = np.arange(-c, c + 1)
    return L * 2 * cutoff * np.sinc(2 * cutoff * j) * np.kaiser(n, beta), -c


def _cases() -> list[Case]:
    lag = K.lagrange_fd_coefficients(3, 1.37)
    ks32, ks32_j0 = kaiser_sinc(3, 97, 10.0, 0.45 / 3)
    ks23, ks23_j0 = kaiser_sinc(2, 65, 10.0, 0.5 / 3)          # cutoff at fs_out/2 = fs_in/3 (cycles/high-rate: 1/6)
    ks41, ks41_j0 = kaiser_sinc(4, 129, 10.0, 0.45 / 4)
    ks13, ks13_j0 = kaiser_sinc(1, 49, 8.0, 0.45 / 3)
    ks160, ks160_j0 = kaiser_sinc(160, 160 * 8 + 1, 8.6, 0.45 / 160)
    kt, kt_j0 = K.keys_taps(5, -0.5)
    lt, lt_j0 = K.linear_taps(8)
    return [
        Case("fd_lagrange_L1_M1", 1, 1, 64, ((3, 0.5, 0.3), (10, 0.25, -1.1), (27, 0.125, 2.0), (32, 0.0625, 0.7)),
             lag, 0, "fd", "M = L = 1; tone 32 at the input (= output) Nyquist frequency: a real line"),
        Case("poly_3_2_sinc", 3, 2, 32, ((3, 0.5, 0.3), (5, 0.25, -1.1), (6, 0.125, 2.0)), ks32, ks32_j0, "poly",
             "u = 16, 3 tones (u >= 2T + 2)"),
        Case("poly_2_3_image_on_dc_intended_on_nyquist", 2, 3, 24, ((8, 0.5, 0.3), (1, 0.25, -1.1), (2, 0.125, 0.9)),
             ks23, ks23_j0, "poly", "tone 8: f = fs_in/3 = fs_out/2 (intended on Nyquist), image i = 1 on DC"),
        Case("poly_4_1_dc_input_image_on_nyquist", 4, 1, 16, ((0, 0.5, 0.3), (3, 0.25, -1.1), (5, 0.125, 2.0)),
             ks41, ks41_j0, "poly", "M = 1; DC input: its image i = 2 at 2 fs_in = fs_out/2"),
        Case("poly_1_3_decimator_alias_on_dc", 1, 3, 24, ((1, 0.5, 0.3), (2, 0.25, -1.1), (8, 0.125, 2.0),
                                                           (5, 0.0625, 0.4)),
             ks13, ks13_j0, "poly", "L = 1; tone 8 (16 kHz) aliases exactly onto DC; tone 5 (10 kHz) folds to "
             "6 kHz with a negative residual (conjugated)"),
        Case("poly_160_147_sinc", 160, 147, 882, ((37, 0.5, 0.3), (101, 0.25, -1.1)), ks160, ks160_j0, "poly",
             "44.1 -> 48 kHz shape, 160 components per tone, u = 6"),
        Case("poly_3_2_planned_collision", 3, 2, 16, ((3, 0.5, 0.3), (5, 0.25, -1.1)), ks32, ks32_j0, "poly",
             "u = 8: 3 = -5 (mod 8), every component of tone 5 meets one of tone 3 (coherent sums)"),
        Case("playback_keys_rho_7_5", 5, 7, 56, ((1, 0.5, 0.3), (2, 0.25, -1.1), (3, 0.125, 2.0)), kt, kt_j0,
             "playback_keys", "pitch up, rho = 7/5: L = 5, M = 7, Keys a = -1/2"),
        Case("playback_linear_rho_3_8", 8, 3, 30, ((1, 0.5, 0.3), (2, 0.25, -1.1), (4, 0.125, 2.0)), lt, lt_j0,
             "playback_linear", "pitch down, rho = 3/8: L = 8, M = 3"),
    ]


CASES = _cases()
CASE_IDS = [c.name for c in CASES]


def run_mock(case: Case) -> np.ndarray:
    x = tone_input(case.n_in, list(case.tones))
    if case.mock == "fd":
        return mock_fd(x, case.taps)
    if case.mock == "poly":
        return mock_polyphase(x, case.taps, case.j0, case.L, case.M, case.n_out)
    if case.mock == "playback_keys":
        return mock_playback(x, lambda t: keys_exact(t, F(-1, 2)), 2, case.M, case.L, case.n_out)
    return mock_playback(x, linear_exact, 1, case.M, case.L, case.n_out)


def eps_abs(case: Case) -> float:
    """Declared eps_abs (P13), an a-priori rounding bound with a factor-2 margin:
    * the mock output: each sample sums at most ceil(len/L) + 1 products of |x| <= S_x = sum_t A_t with the branch
      taps; with the input's own rounding, |y_hat - y| <= gamma_{len + T + 16} G S_x, G = max branch sum |h|;
    * the DFT line read: 2/N times a direct sum of N terms of |y| <= G S_x: gamma_{N + 16} 2 G S_x;
    * the prediction: lm_image_components (S_x/L) fir_response_error_bound(h) per component, at most L components
      per line, plus the brute-force fold's own sampling and DFT, gamma_{N + 16} 2 sum |c|.
    eps_abs = 2 * (sum of the three). It is never used to widen a tolerance elsewhere."""
    s_x = sum(a for _, a, _ in case.tones)
    h = np.abs(case.taps)
    branch = max(math.fsum(h[(np.arange(h.size) + case.j0) % case.L == r]) for r in range(case.L))
    n = case.n_out
    mock = K._gamma(h.size + len(case.tones) + 16) * branch * s_x
    read = K._gamma(n + 16) * 2 * branch * s_x
    pred = s_x * K.fir_response_error_bound(case.taps) + K._gamma(n + 16) * 2 * branch * s_x
    return 2.0 * (mock + read + pred)


@pytest.fixture(scope="module")
def data():
    out = {}
    for case in CASES:
        y = run_mock(case)
        comps = components(case.tones, case.n_in, case.L, case.M, case.taps, case.j0)
        out[case.name] = (y, measured_lines(y, case.fs_out), comps, eps_abs(case))
    return out


# ===================================================================================== the validation

@pytest.mark.parametrize("name", CASE_IDS)
def test_brute_force_prediction_matches_mock_per_line(name, data):
    case = next(c for c in CASES if c.name == name)
    y, meas, comps, ea = data[name]
    pred = fold_brute(comps, case.fs_out, case.n_out)
    assert per_line_excess(meas, pred, ea) <= 1.0


@pytest.mark.parametrize("name", CASE_IDS)
def test_analytic_c16_fold_matches_mock_and_brute_force(name, data):
    case = next(c for c in CASES if c.name == name)
    y, meas, comps, ea = data[name]
    pred_a = fold_analytic(comps, case.fs_out)
    pred_b = fold_brute(comps, case.fs_out, case.n_out)
    assert set(pred_a) == set(pred_b)
    assert per_line_excess(meas, pred_a, ea) <= 1.0
    for f in pred_a:                                       # the two folds agree with each other
        assert abs(pred_a[f] - pred_b[f]) <= EPS_REL * abs(pred_a[f]) + ea


@pytest.mark.parametrize("name", CASE_IDS)
def test_line_bins_follow_the_residue_rule(name, data):
    """The predicted line frequencies are exactly the folded bins of REF-LM-PLAN (multirate.tone_output_bins)."""
    case = next(c for c in CASES if c.name == name)
    _, _, comps, _ = data[name]
    u = case.n_in // case.M
    bins = {r["bin"] for c, _, _ in case.tones for r in MR.tone_output_bins(c, case.L, case.M, u)}
    lines = {int(f / case.fs_out * case.n_out) for f in fold_analytic(comps, case.fs_out)}
    assert lines == bins


def test_boundary_cases_are_present(data):
    """The boundary cases required by checkpoint 17 are really exercised (not just named)."""
    by = {c.name: c for c in CASES}
    # image exactly on DC and intended exactly on fs_out/2 (L/M = 2/3, tone 8)
    c = by["poly_2_3_image_on_dc_intended_on_nyquist"]
    recs = MR.tone_output_bins(8, c.L, c.M, c.n_in // c.M)
    assert recs[0]["kind"] == "nyquist" and recs[1]["kind"] == "dc"
    _, meas, comps, ea = data[c.name]
    assert abs(meas[F(0)].imag) == 0.0 and abs(meas[F(0)]) > 1e3 * ea       # a real DC line, far above eps_abs
    # image exactly on fs_out/2 (L = 4, M = 1, DC input)
    c = by["poly_4_1_dc_input_image_on_nyquist"]
    assert MR.tone_output_bins(0, 4, 1, c.n_in)[2]["kind"] == "nyquist"
    # L = 1 and M = 1
    assert by["poly_1_3_decimator_alias_on_dc"].L == 1 and by["poly_4_1_dc_input_image_on_nyquist"].M == 1
    assert by["fd_lagrange_L1_M1"].L == by["fd_lagrange_L1_M1"].M == 1
    # planned collision: some line has two contributors from different tones
    c = by["poly_3_2_planned_collision"]
    _, _, comps, _ = data[c.name]
    owners: dict[F, set] = {}
    for (f, _, _), tone in zip(comps, [t for t in c.tones for _ in range(c.L)]):
        owners.setdefault(FOLD.zone_fold(f, c.fs_out)[0], set()).add(tone[0])
    assert any(len(v) == 2 for v in owners.values())


def test_mock_polyphase_matches_upfirdn():
    """The mock itself against SciPy (third computation): steady state of upfirdn on a repeated loop."""
    for L, M in ((3, 2), (2, 3), (1, 3), (4, 1)):
        h, j0 = kaiser_sinc(L, 16 * L + 1, 8.0, 0.45 / max(L, M))
        n_in = 12 * M
        x = tone_input(n_in, [(5, 1.0, 0.3), (2, 0.5, -0.2)])
        n_out = n_in * L // M
        y = mock_polyphase(x, h, j0, L, M, n_out)
        reps = np.tile(x, 12)
        v = ss.upfirdn(h, reps, up=L)                      # index 0 of v is high-rate index j0
        start_hi = 6 * n_in * L                            # a whole number of loops, steady state
        idx = start_hi + np.arange(n_out) * M - j0
        assert np.max(np.abs(v[idx] - y)) <= 1e-13


def test_mock_fd_matches_lfilter_and_playback_matches_polyphase_form():
    x = tone_input(64, [(3, 1.0, 0.1), (17, 0.5, 2.0)])
    h = K.lagrange_fd_coefficients(5, 2.37)
    ref = ss.lfilter(h, [1.0], np.tile(x, 3))[128:]
    assert np.max(np.abs(mock_fd(x, h) - ref)) <= 1e-13
    # REF-PLAYBACK: playback with kernel k equals the L/M polyphase form with h[j] = k(j/Q) (independent taps)
    Q, P = 5, 7
    taps = np.array([float(keys_exact(F(j, Q), F(-1, 2))) for j in range(-(2 * Q - 1), 2 * Q)])
    x = tone_input(56, [(2, 1.0, 0.4)])
    a = mock_playback(x, lambda t: keys_exact(t, F(-1, 2)), 2, P, Q, 40)
    b = mock_polyphase(x, taps, -(2 * Q - 1), Q, P, 40)
    assert np.max(np.abs(a - b)) <= 1e-14


# ===================================================================================== mutations

def _mutant_excess(name: str, kind: str, data) -> float:
    case = next(c for c in CASES if c.name == name)
    y, meas, comps, ea = data[name]
    if kind == "wrong_image_index":                    # component i gets the amplitude of component i + 1 (cyclic)
        by_tone = [comps[t * case.L:(t + 1) * case.L] for t in range(len(case.tones))]
        mutated = []
        for grp in by_tone:
            for i, (f, s, idx) in enumerate(grp):
                mutated.append((f, grp[(i + 1) % len(grp)][1], idx))
        pred = fold_brute(mutated, case.fs_out, case.n_out)
    elif kind == "missing_1_over_L":
        pred = fold_brute([(f, s * case.L, i) for f, s, i in comps], case.fs_out, case.n_out)
    elif kind == "missing_conjugation":
        pred = fold_analytic(comps, case.fs_out, conjugate=False)
    else:
        raise AssertionError(kind)
    return per_line_excess(meas, pred, ea)


# Equivalent mutants (excluded from the exposure count, shown equivalent below): with L = 1 there is one component
# per tone, so "missing 1/L" and "wrong image index" are the identity; with L = M = 1 and every input below fs/2 no
# component has a negative residual, so "missing conjugation" changes nothing.
_L1 = {c.name for c in CASES if c.L == 1}
EQUIVALENT = ({(n, "missing_1_over_L") for n in _L1} | {(n, "wrong_image_index") for n in _L1}
              | {("fd_lagrange_L1_M1", "missing_conjugation")})
MUTANT_CASES = [(n, k) for k in ("wrong_image_index", "missing_1_over_L", "missing_conjugation")
                for n in CASE_IDS if (n, k) not in EQUIVALENT]


@pytest.mark.parametrize("name,kind", MUTANT_CASES)
def test_mutation_is_rejected_by_the_per_line_criterion(name, kind, data):
    assert _mutant_excess(name, kind, data) > 1.0


@pytest.mark.parametrize("name,kind", sorted(EQUIVALENT))
def test_equivalent_mutants_are_identified_not_counted(name, kind, data):
    """Equivalent mutants pass the criterion because they do not change the prediction for these inputs; they are
    identified here and not counted as exposed (AC-RS-11)."""
    assert _mutant_excess(name, kind, data) <= 1.0


def test_mirrored_image_index_needs_the_per_line_criterion(data):
    """P13 (F-LM-2): a mutant that keeps the intended component and mirrors the image index (image i takes the
    amplitude of image L - i) changes only lines far below the intended ones. On the 3/2 sinc converter an
    absolute tolerance of 1e-6 (the largest tone is 0.5) misses it; the per-line criterion rejects it."""
    case = next(c for c in CASES if c.name == "poly_3_2_sinc")
    y, meas, comps, ea = data[case.name]
    by_tone = [comps[t * case.L:(t + 1) * case.L] for t in range(len(case.tones))]
    mutated = []
    for grp in by_tone:
        mutated.append(grp[0])
        mutated += [(grp[i][0], grp[case.L - i][1], grp[i][2]) for i in range(1, case.L)]
    pred = fold_brute(mutated, case.fs_out, case.n_out)
    worst_abs = max(abs(m - pred.get(f, 0j)) for f, m in meas.items())
    assert per_line_excess(meas, pred, ea) > 1.0
    assert worst_abs < 1e-6
