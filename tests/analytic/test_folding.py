"""M2.3 Stage A: exact folding primitives (review document 16 section 19 step 7; contracts C2, C3, C16, C17, C10).

Production: dsp_lab.analysis.folding (nearest multiple and the conjugation rule). Independent references:
dsp_lab.reference.folding (zone reflection; brute-force sampled DFT with exact integer phase reduction),
dsp_lab.reference.phase and dsp_lab.reference.convergence. Expected values never come from the production module.
Each mutation test applies a plausible defect and shows that the criterion of the corresponding test rejects it.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as F

import numpy as np
import pytest

from dsp_lab import errors
from dsp_lab.analysis import folding as P
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import convergence as RC
from dsp_lab.reference import folding as R
from dsp_lab.reference import phase as RP

RATES = (48000, 44100, F(96000), 8000)
DFT_REL = 1e-9          # direct sums of N <= 2**14 terms: float64 rounding is of order N eps ~ 4e-12


def _grid(fs, d: int, zones: int):
    """Every frequency n fs / (2 d) for n = 0 .. zones * d: zone edges and interior points, exactly."""
    return [F(n, 2 * d) * fs for n in range(zones * d + 1)]


# ----------------------------------------------------------------------------------------------- fold

@pytest.mark.parametrize("fs", RATES)
def test_fold_equals_zone_reflection_exactly(fs):
    """LAB-FOLD-001: f_a, kind and (in the interior) direction agree exactly with the zone-reflection reference over
    every grid point of 12 Nyquist zones, edges included."""
    for f in _grid(fs, 97, 12):
        fo = P.fold(f, fs)
        fa, direction, zone = R.zone_fold(f, fs)
        assert fo.observed == fa and fo.kind == R.edge_kind(f, fs) and fo.zone == zone
        assert 0 <= fo.observed <= F(fs) / 2 and -F(fs) / 2 <= fo.residual < F(fs) / 2
        if fo.kind == P.INTERIOR:
            assert fo.direction == direction


@pytest.mark.parametrize("fs", RATES)
def test_exact_boundaries(fs):
    """LAB-FOLD-002: DC and Nyquist are decided exactly; ties go up (r = -fs/2 at Nyquist); a 1 nHz offset is interior
    with the direction of its side."""
    fs = F(fs)
    eps = F(1, 10 ** 9)
    for m in range(0, 6):
        dc = P.fold(m * fs, fs)
        assert (dc.kind, dc.m, dc.residual, dc.direction, dc.slope_defined) == (P.DC, m, 0, 0, False)
        ny = P.fold(m * fs + fs / 2, fs)
        assert (ny.kind, ny.m, ny.residual, ny.slope_defined) == (P.NYQUIST, m + 1, -fs / 2, False)
        above, below = P.fold(m * fs + eps, fs), P.fold(m * fs + fs / 2 - eps, fs)
        assert above.kind == below.kind == P.INTERIOR and above.direction == 1 and below.direction == 1
        assert above.observed == eps and below.observed == fs / 2 - eps
        if m:
            assert P.fold(m * fs - eps, fs).direction == -1


def test_direction_is_the_sign_of_the_residual_not_the_parity_of_m():
    """LAB-FOLD-003 (plan section 2.2): 0.6 fs and 1.4 fs have the same m (1) but opposite directions; the finite
    difference of the exact fold equals k sign(r) delta for every harmonic inside a zone."""
    fs = F(48000)
    a, b = P.fold(F(6, 10) * fs, fs), P.fold(F(14, 10) * fs, fs)
    assert a.m == b.m == 1 and (a.direction, b.direction) == (-1, 1)
    delta = F(1, 1000)
    f0 = F(1234567, 1000)
    disagree_parity = 0
    for k in range(1, 400):
        fo = P.fold(k * f0, fs)
        moved = P.fold(k * (f0 + delta), fs)
        if fo.kind == P.INTERIOR and moved.zone == fo.zone:
            assert moved.observed - fo.observed == P.fold_slope(k, f0, fs) * delta
            disagree_parity += (1 if fo.m % 2 == 0 else -1) != fo.direction
    assert disagree_parity > 0          # the parity rule would have been wrong somewhere in this range


def test_signed_complex_and_input_validation():
    """LAB-FOLD-004: analytic components keep their signed residual in [-fs/2, fs/2); a real component needs f >= 0;
    float frequencies and non-positive rates are refused (BAD_ARGUMENT)."""
    fs = F(48000)
    for f in (F(-1000), F(-30000), F(23999), F(24000), F(-24000), F(100000)):
        r = P.fold_complex(f, fs)
        assert -fs / 2 <= r < fs / 2 and (f - r) % fs == 0
    assert P.fold_complex(F(-1000), fs) == -1000            # no fold about 0
    for bad in ((1000.0, 48000), (F(1000), 48000.0), (True, 48000), (F(-1), 48000), (F(1), 0), (F(1), F(-48000))):
        with pytest.raises(MeasurementError) as e:
            P.fold(*bad)
        assert e.value.code == errors.BAD_ARGUMENT


# ----------------------------------------------------------------------------------------------- coherent summation

def _random_components(rng: random.Random, fs: F, n_bins: int, count: int, zones: int):
    out = []
    for i in range(count):
        b = rng.randrange(0, zones * n_bins)
        f = F(b, n_bins) * fs
        c = complex(rng.uniform(-1, 1), rng.uniform(-1, 1))
        out.append(P.component(f, c, f"c{i}"))
    return out


@pytest.mark.parametrize("seed", range(6))
def test_coherent_sum_matches_brute_force_dft(seed):
    """LAB-FOLD-005: the folded and coherently summed lines of 40 random components across 8 sample-rate multiples
    (DC and Nyquist included by construction) equal the brute-force DFT of the exactly sampled signal, per line,
    relative to the line's level (P13), and no other bin carries energy."""
    rng = random.Random(1000 + seed)
    fs = F(48000)
    n_bins = 64                                  # frequencies on the fs / 64 grid
    comps = _random_components(rng, fs, n_bins, 40, 8)
    comps += [P.component(0, 0.3 - 0.2j, "dc"), P.component(fs / 2, 0.5 + 0.7j, "nyquist"),
              P.component(3 * fs + fs / 2, -0.25 + 0.1j, "nyquist 3")]
    prod = {ln.observed: ln for ln in P.lines(comps, fs)}
    ref = R.predicted_lines([(c.frequency, c.amplitude) for c in comps], fs, n=n_bins)
    assert set(prod) == set(ref)
    for fa, ln in prod.items():
        scale = max(1.0, *(abs(x["contribution"]) for x in ln.contributions))
        assert abs(ln.amplitude - ref[fa]) <= DFT_REL * scale, (fa, ln.amplitude, ref[fa])
        if ln.kind != P.INTERIOR:
            assert ln.amplitude.imag == 0.0 and abs(ref[fa].imag) <= DFT_REL * scale
    x = R.sampled([(c.frequency, c.amplitude) for c in comps], fs, n_bins)
    occupied = {int(fa / fs * n_bins) for fa in prod}
    for b in range(n_bins // 2 + 1):
        if b not in occupied:
            assert abs(R.dft_line(x, F(b, n_bins) * fs, fs)) <= 1e-12


def test_exact_cancellation_and_bounds():
    """LAB-FOLD-006: a component above fs/2 (r < 0) whose conjugate cancels an in-band component gives an empty line:
    the sum is 0, the brute-force DFT is 0 to rounding, the lower bound is 0 and the collision is reported as not
    separable; the power sum would predict a line of sqrt(2)."""
    fs = F(48000)
    c1 = complex(math.cos(0.3), math.sin(0.3))
    a = P.component(F(1000), c1, "in band")
    b = P.component(fs - 1000, -c1.conjugate(), "fold")
    (ln,) = P.lines([a, b], fs)
    assert ln.amplitude == 0 and ln.collision and ln.record()["separable_from_one_steady_state"] is False
    lo, hi = ln.bounds()       # |e^{0.3j}| rounds to 1 or to 1 - 2**-53 depending on the platform's hypot (macOS ARM64)
    assert lo == 0.0 and abs(hi - 2.0) <= 4 * np.finfo(float).eps
    ref = R.predicted_lines([(a.frequency, a.amplitude), (b.frequency, b.amplitude)], fs, n=96)
    assert abs(ref[F(1000)]) <= 1e-12
    assert abs(math.sqrt(abs(a.amplitude) ** 2 + abs(b.amplitude) ** 2) - math.sqrt(2)) < 1e-15


def test_plan_worked_example():
    """LAB-FOLD-007 (plan section 3.1, verified there): a component at bin 1000 (r > 0, A 1, phase 0.3) and one at
    fs - f (r < 0, A 0.7, phase 1.1); the coherent sum and the brute-force DFT agree, the power sum does not."""
    fs, n = F(48000), 4800
    f = F(1000, n) * fs
    comps = [P.component(f, 1.0 * complex(math.cos(0.3), math.sin(0.3)), "a"),
             P.component(fs - f, 0.7 * complex(math.cos(1.1), math.sin(1.1)), "b")]
    (ln,) = P.lines(comps, fs)
    ref = R.predicted_lines([(c.frequency, c.amplitude) for c in comps], fs, n=n)[f]
    assert abs(ln.amplitude - ref) <= DFT_REL
    # the plan writes components as (A/2) e^{j phi}: its C is half the peak-amplitude line of contract C3
    assert abs(ln.amplitude / 2 - (0.63643 - 0.16416j)) < 1e-5
    assert abs(abs(ln.amplitude) - math.hypot(1.0, 0.7)) > 0.09        # power sum 1.2207 vs coherent 1.3145


# ----------------------------------------------------------------------------------------------- collisions

@pytest.mark.parametrize("p,q", [(1, 37), (3, 100), (7, 480), (5, 96), (11, 300)])
def test_collision_conditions_agree_with_the_exact_folds(p, q):
    """LAB-FOLD-008 (plan section 4.1): for f0/fs = p/q and k <= 399, the folds that land on an intended harmonic are
    exactly those with p | m, and coincident pairs are exactly those with q | (k1 - k2) or q | (k1 + k2)."""
    fs = F(48000)
    res = P.harmonic_collisions(F(p, q) * fs, fs, 399)
    assert (res["p"], res["q"]) == (p, q)
    assert sorted(k for k, _ in res["onto_intended"]) == sorted(res["rule_onto_intended"])
    assert res["coincident"] == res["rule_coincident"]
    for k, j in res["onto_intended"]:            # independent check by zone reflection
        assert R.zone_fold(k * F(p, q) * fs, fs)[0] == j * F(p, q) * fs


def test_harmonic_series_lines_match_brute_force():
    """LAB-FOLD-009: a 1/k saw-like series of 60 harmonics at f0 = 5/96 fs (folds from harmonic 10 on; collisions of
    k1 + k2 = 96 from harmonic 36 on) equals the brute-force DFT line by line."""
    fs = F(48000)
    f0 = F(5, 96) * fs
    comps = P.harmonics(f0, [complex(0, -1.0 / k) for k in range(1, 61)])
    prod = P.lines(comps, fs)
    ref = R.predicted_lines([(c.frequency, c.amplitude) for c in comps], fs)
    assert any(ln.collision for ln in prod)
    for ln in prod:
        scale = max(abs(c["contribution"]) for c in ln.contributions)
        assert abs(ln.amplitude - ref[ln.observed]) <= DFT_REL * max(scale, 1e-3)


# ----------------------------------------------------------------------------------------------- mutations

def _mut_round_half_down(f, fs):
    f, fs = F(f), F(fs)
    m = math.ceil(f / fs - F(1, 2))
    return f - m * fs


def _mut_parity_direction(fo: P.Fold) -> int:
    return 1 if fo.m % 2 == 0 else -1


def _mut_lines_no_conjugation(comps, fs):
    out: dict = {}
    for c in comps:
        fo = P.fold(c.frequency, fs)
        out[fo.observed] = out.get(fo.observed, 0j) + (complex(c.amplitude.real, 0) if fo.kind != P.INTERIOR
                                                       else c.amplitude)
    return out


def _mut_lines_power_sum(comps, fs):
    out: dict = {}
    for c in comps:
        fo = P.fold(c.frequency, fs)
        out[fo.observed] = out.get(fo.observed, 0.0) + abs(c.amplitude) ** 2
    return {k: math.sqrt(v) for k, v in out.items()}


def _mut_lines_complex_edges(comps, fs):
    out: dict = {}
    for c in comps:
        fo = P.fold(c.frequency, fs)
        s = c.amplitude if fo.residual >= 0 else c.amplitude.conjugate()
        out[fo.observed] = out.get(fo.observed, 0j) + s
    return out


def test_mutations_are_rejected_by_the_criteria():
    """LAB-FOLD-010: each plausible defect is rejected by the criterion of the test named:
    ties rounded down (LAB-FOLD-002: r in [-fs/2, fs/2)); direction from the parity of m (LAB-FOLD-003); conjugation
    omitted, power sum, DC/Nyquist lines kept complex (LAB-FOLD-005: brute-force DFT per line)."""
    fs = F(48000)
    assert _mut_round_half_down(fs / 2, fs) == fs / 2                       # violates -fs/2 <= r < fs/2
    f0 = F(1234567, 1000)
    assert any(_mut_parity_direction(P.fold(k * f0, fs)) != R.zone_fold(k * f0, fs)[1]
               for k in range(1, 400) if P.fold(k * f0, fs).kind == P.INTERIOR)
    rng = random.Random(1000)
    comps = _random_components(rng, fs, 64, 40, 8) + [P.component(fs / 2, 0.5 + 0.7j, "nyq"),
                                                       P.component(0, 0.3 - 0.2j, "dc")]
    ref = R.predicted_lines([(c.frequency, c.amplitude) for c in comps], fs, n=64)

    def worst(pred):
        return max(abs(complex(pred[k]) - ref[k]) if not isinstance(pred[k], float) else abs(pred[k] - abs(ref[k]))
                   for k in ref)
    assert worst({ln.observed: ln.amplitude for ln in P.lines(comps, fs)}) <= DFT_REL * 10
    for mutant in (_mut_lines_no_conjugation, _mut_lines_power_sum, _mut_lines_complex_edges):
        assert worst(mutant(comps, fs)) > 1e-3, mutant.__name__


# ----------------------------------------------------------------------------------------------- phase reference

def test_wrap_interval_and_conversions():
    """LAB-PHASE-001: wrap maps to (-pi, pi] (pi stays, -pi becomes pi); sine and cosine phase differ by pi/2."""
    assert RP.wrap(math.pi) == math.pi and RP.wrap(-math.pi) == math.pi and RP.wrap(3 * math.pi) == math.pi
    for phi in np.linspace(-20, 20, 4001):
        w = RP.wrap(float(phi))
        assert -math.pi < w <= math.pi and abs(math.remainder(w - phi, 2 * math.pi)) < 1e-12
        assert abs(RP.wrap(RP.sine_to_cosine(RP.cosine_to_sine(w)) - w)) < 1e-12 or \
            abs(abs(RP.sine_to_cosine(RP.cosine_to_sine(w)) - w) - 2 * math.pi) < 1e-12
    # A sin(t + phi_sin) == A cos(t + phi_cos)
    t = np.linspace(0, 10, 101)
    for phi_c in (-3.0, -0.4, 0.0, 1.0, 3.1):
        assert np.allclose(np.sin(t + RP.cosine_to_sine(phi_c)), np.cos(t + phi_c), atol=1e-12)


def test_relative_phase_is_shift_invariant_and_0_or_pi_for_a_memoryless_device():
    """LAB-PHASE-002: psi_k of a harmonic set is unchanged by a time shift; for x = cos^3 and -x^2 cos (memoryless,
    cosine drive) psi_3 is 0 or pi, measured by the brute-force DFT."""
    phis = [0.3, -1.2, 2.0, 0.7]
    psi = [RP.relative_phase_cos(phis[k - 1], phis[0], k) for k in range(1, 5)]
    for tau in (1e-4, 3.3e-3, -2e-3):
        f0 = 440.0
        shifted = [RP.delayed(p, k * f0, tau) for k, p in enumerate(phis, start=1)]
        psi2 = [RP.relative_phase_cos(shifted[k - 1], shifted[0], k) for k in range(1, 5)]
        assert all(abs(RP.wrap(a - b)) < 1e-9 for a, b in zip(psi, psi2))
    fs, n = F(48000), 480
    f0 = F(1, n) * fs * 7
    nn = np.arange(n)
    for sign in (1.0, -1.0):
        theta = 2 * np.pi * ((7 * nn) % n) / n + 0.9          # cosine drive with phase 0.9
        y = sign * np.cos(theta) ** 3
        c1, c3 = R.dft_line(y, f0, fs), R.dft_line(y, 3 * f0, fs)
        psi3 = RP.relative_phase_cos(math.atan2(c3.imag, c3.real), math.atan2(c1.imag, c1.real), 3)
        assert min(abs(psi3), abs(abs(psi3) - math.pi)) < 1e-9


# ----------------------------------------------------------------------------------------------- convergence records

def test_convergence_record_rules():
    """LAB-CONV-001 (C10, P6): an analytic quantity converges on successive differences; a jump or kink quantity is not
    accepted on successive differences alone however small they are; a certified bound decides when given; the
    parameter must double."""
    ok = RC.record("tanh line", "analytic", "points", [16, 32, 64], [0.5, 0.50001, 0.5000100001], 1e-6)
    assert ok.accepted and ok.exactness == RC.CONVERGED
    jump = RC.record("clip line", "jump", "L", [8, 16, 32], [0.3, 0.3000001, 0.30000011], 1e-3)
    assert not jump.accepted and "P6" in jump.reasons[0]
    bounded = RC.record("clip line", "jump", "K", [8, 16], [0.3, 0.3000001], 1e-3, a_priori_bound=2e-4,
                        bound_kind="tail bound V/(pi k^2)")
    assert bounded.accepted and bounded.exactness == RC.CERTIFIED
    assert not RC.record("q", "kink", "K", [8, 16], [1, 1], 1e-3, a_priori_bound=2e-3).accepted
    with pytest.raises(ValueError):
        RC.record("q", "analytic", "L", [8, 12], [1, 1], 1e-3)
    with pytest.raises(ValueError):
        RC.smoothness("smooth-ish")
    assert RC.reference_adequate(1e-6, 1e-3, 1e-4)["adequate"] and not RC.reference_adequate(1e-4, 1e-3, 1e-4)["adequate"]


def _clip_h3_closed(a: float) -> float:
    """3rd cosine-series coefficient of clip(a cos t, -1, 1), a > 1, by exact piecewise integration over [0, pi]."""
    t0 = math.acos(1.0 / a)
    s3 = lambda t: math.sin(3 * t) / 3                                   # noqa: E731  integral of cos 3t
    lin = lambda t: a * (math.sin(2 * t) / 4 + math.sin(4 * t) / 8)       # noqa: E731  integral of a cos t cos 3t
    return (2 / math.pi) * ((s3(t0) - s3(0.0)) + (lin(math.pi - t0) - lin(t0)) - (s3(math.pi) - s3(math.pi - t0)))


def _clip_h3_trapezoid(a: float, points: int) -> float:
    th = 2 * np.pi * np.arange(points) / points
    return float(2.0 * np.mean(np.clip(a * np.cos(th), -1.0, 1.0) * np.cos(3 * th)))


def test_convergence_mutation_accepting_differences_for_kinks_is_detected():
    """LAB-CONV-002 (mutation, P6): the 3rd harmonic of a sine clipped at 1/1.5 of its peak (kink class) by the
    periodic trapezoidal rule at 128, 256, 512 points. The last successive difference (3.9e-6) understates the true
    error at 512 points (7.2e-6, from the closed form, itself checked against adaptive quadrature). A rule accepting
    successive differences for a kink would accept a declared accuracy of 5e-6 that is wrong; the C10 rule refuses."""
    from scipy.integrate import quad                     # second, distinct computation of the exact value (tests only)
    a = 1.5
    exact = _clip_h3_closed(a)
    t0 = math.acos(1 / a)
    q, _ = quad(lambda t: np.clip(a * np.cos(t), -1, 1) * np.cos(3 * t), 0, math.pi, points=[t0, math.pi - t0],
                epsabs=1e-14, limit=200)
    assert abs(exact - 2 / math.pi * q) < 1e-12
    pts = [128, 256, 512]
    vals = [_clip_h3_trapezoid(a, p) for p in pts]
    declared = 5e-6
    last_diff, true_err = abs(vals[2] - vals[1]), abs(vals[2] - exact)
    assert last_diff <= declared < true_err             # the mutant rule would accept a wrong accuracy claim
    rec = RC.record("clip h3", "kink", "points", pts, vals, declared)
    assert not rec.accepted                              # the contract rule refuses
    smooth_mutant = RC.record("clip h3", "C^2", "points", pts, vals, declared)
    assert smooth_mutant.accepted                        # ... exactly what a mislabelled smoothness class would do


def test_reference_not_converged_carries_the_shared_code_without_importing_errors():
    """LAB-CONV-003: references signal non-convergence with the shared code (C13 independence: no dsp_lab.errors)."""
    rec = RC.record("q", "analytic", "L", [8, 16], [1.0, 1.1], 1e-6)
    with pytest.raises(RC.ReferenceNotConverged) as e:
        raise RC.ReferenceNotConverged("did not converge", rec)
    assert e.value.code == RC.REFERENCE_NOT_CONVERGED == "REFERENCE_NOT_CONVERGED"
    assert e.value.record is rec and not rec.accepted
    assert isinstance(e.value, ArithmeticError)
