"""M2.3 Stage B: spectral line measurement (dsp_lab.analysis.lines) against independent computations.

Criteria SB-1, SB-2, SB-4, SB-5, SB-6 and SB-9 of docs/M2_3_STAGE_B_PREREGISTRATION.md (with amendment 1). Signals and
regressors come from dsp_lab.reference.folding.sampled (exact integer phase reduction, independent code). Weighted
least squares, covariance structure, residual-variance denominator and Satterthwaite dof are recomputed here by
brute force (dense N x N where needed). Mutation tests apply each pre-registered mutation and show that the criterion
of the named test rejects it.
"""
from __future__ import annotations

import ast
import math
import random
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from dsp_lab import config, errors
from dsp_lab.analysis import lines as L
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import folding as RF

FS = F(48000)
SRC = Path(__file__).resolve().parents[2] / "src" / "dsp_lab" / "analysis" / "lines.py"


@pytest.fixture(autouse=True)
def _cfg():
    with config.use(config.load("8.0.0")):
        yield


def _design(n, freqs):
    """Regressors from the independent reference: Re{1 e^{j theta}} = cos, Re{j e^{j theta}} = -sin."""
    cols = []
    for f in freqs:
        if f == 0 or 2 * f == FS:
            cols.append(RF.sampled([(f, 1.0)], FS, n))
        else:
            cols += [RF.sampled([(f, 1.0)], FS, n), RF.sampled([(f, 1j)], FS, n)]
    return np.column_stack(cols)


def _w(name, n):
    return np.ones(n) if name == "rectangular" else np.array([math.sin(math.pi * (k + 0.5) / n) ** 2 for k in range(n)])


def _brute(x, freqs, wname):
    n = x.size
    X, w = _design(n, freqs), _w(wname, n)
    XtW = X.T * w
    Minv = np.linalg.inv(XtW @ X)
    B = Minv @ XtW
    theta = B @ x
    G = B @ B.T
    H = X @ B
    IH = np.eye(n) - H
    A = IH.T @ IH
    d = float(np.trace(A))
    nu = d * d / float(np.trace(A @ A))
    return theta, G, d, nu, X


def _truth_err(m, comps):
    errs = []
    for rec, (_, c) in zip(m.lines, comps):
        est = complex(*rec["complex_amplitude"]) if rec["kind"] == "interior" else complex(rec["signed_value"], 0)
        errs.append(abs(est - c))
    return errs


# ------------------------------------------------------------------------------------------------ SB-1, SB-2

@pytest.mark.parametrize("n", [64, 4096, 1 << 18])
@pytest.mark.parametrize("wname", L.WEIGHTINGS)
def test_sb1_coherent_lines_are_recovered_exactly(n, wname):
    """SB-1: DC, interior lines with amplitudes 1 .. 1e-6 and Nyquist, coherent: |c_hat - c| <= 1e-12 |c| + 1e-14 max|c|.
    The N = 2^18 case puts a line near Nyquist (large n p / q)."""
    bins = [1, 7, n // 4 + 3, n // 2 - 1]
    amps = [1.0, 0.3, 1e-3, 1e-6]
    comps = [(F(0), 0.05 + 0j)] + [(F(b, n) * FS, a * complex(math.cos(0.4 * k + 0.2), math.sin(0.4 * k + 0.2)))
                                   for k, (b, a) in enumerate(zip(bins, amps))] + [(FS / 2, -0.02 + 0j)]
    x = RF.sampled(comps, FS, n)
    m = L.measure(x, FS, [f for f, _ in comps], weighting=wname)
    top = max(abs(c) for _, c in comps)
    for e, (_, c) in zip(_truth_err(m, comps), comps):
        assert e <= 1e-12 * abs(c) + 1e-14 * top, (e, c)


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize("wname", L.WEIGHTINGS)
def test_sb2_noncoherent_lines_are_recovered_within_the_numerical_bound(seed, wname):
    """SB-2: noise-free non-coherent lines with spacing >= 2 bins: |c_hat - c| <= 1e-11 kappa max|c|."""
    rng = random.Random(500 + seed)
    n = 4096
    bins: list[F] = []
    while len(bins) < 6:
        b = F(rng.randrange(20, 20470), 10)
        if all(abs(b - o) >= 2 for o in bins):
            bins.append(b)
    comps = [(b / n * FS, complex(rng.uniform(-1, 1), rng.uniform(-1, 1))) for b in bins]
    m = L.measure(RF.sampled(comps, FS, n), FS, [f for f, _ in comps], weighting=wname)
    kappa = m.numerical["condition_number"]
    top = max(abs(c) for _, c in comps)
    assert max(_truth_err(m, comps)) <= 1e-11 * kappa * top


# ------------------------------------------------------------------------------------------------ SB-4 and covariance

@pytest.mark.parametrize("n", [64, 200, 512])
@pytest.mark.parametrize("wname", L.WEIGHTINGS)
@pytest.mark.parametrize("nl", [1, 3, 8])
def test_sb4_estimate_covariance_denominator_and_dof_equal_brute_force(n, wname, nl):
    """SB-4 (and the covariance structure used by SB-3): production theta, G = B B^T, the unbiased residual
    denominator d and Satterthwaite nu equal the dense N x N computation within 1e-9 relative. Includes DC and
    Nyquist lines when nl >= 3."""
    rng = np.random.default_rng([nl, n])
    freqs = [F(int(k), 10 * n) * FS for k in sorted(rng.choice(np.arange(13, 5 * n - 13, 37), nl, replace=False))]
    if nl >= 3:
        freqs = [F(0)] + freqs[1:-1] + [FS / 2]
    x = rng.standard_normal(n)
    m = L.measure(x, FS, freqs, weighting=wname)
    theta, G, d, nu, _ = _brute(x, freqs, wname)
    assert np.allclose(m.theta, theta, rtol=1e-9, atol=1e-12)
    G_prod = m.covariance / m.noise["sigma2"]
    assert np.linalg.norm(G_prod - G) <= 1e-9 * np.linalg.norm(G)
    assert abs(m.noise["residual_denominator"] - d) <= 1e-9 * d
    assert abs(m.noise["residual_dof_satterthwaite"] - nu) <= 1e-9 * nu
    if wname == "rectangular":
        assert abs(d - (n - G.shape[0])) <= 1e-8 * n and abs(nu - (n - G.shape[0])) <= 1e-8 * n


# ------------------------------------------------------------------------------------------------ SB-5

def _canonical(G, i_idx, j_idx):
    Li, Lj = np.linalg.cholesky(G[np.ix_(i_idx, i_idx)]), np.linalg.cholesky(G[np.ix_(j_idx, j_idx)])
    m = np.linalg.solve(Li, G[np.ix_(i_idx, j_idx)])
    m = np.linalg.solve(Lj, m.T).T
    return float(np.linalg.svd(m, compute_uv=False)[0])


@pytest.mark.parametrize("wname", L.WEIGHTINGS)
def test_sb5_resolution_flag_follows_the_canonical_correlation_on_the_spacing_grid(wname):
    """SB-5(a): spacings 0.05 .. 3 bins: a pair is flagged iff its canonical correlation (computed here from the
    brute-force G) exceeds 0.9; flagged lines carry no detection decision. Both outcomes occur on the grid."""
    n = 1024
    x = np.random.default_rng(9).standard_normal(n)
    seen = set()
    for k in range(1, 61):
        sp = F(k, 20)
        freqs = [F(3000, 10) / n * FS, (F(300) + sp) / n * FS]
        m = L.measure(x, FS, freqs, weighting=wname)
        _, G, *_ = _brute(x, freqs, wname)
        rho = _canonical(G, [0, 1], [2, 3])
        flagged = bool(m.pairs)
        assert flagged == (rho > 0.9), (float(sp), rho)
        assert abs(m.lines[0]["max_correlation_with_other_lines"] - rho) <= 1e-9
        if flagged:
            assert [r["detection"]["detected"] for r in m.lines] == [None, None]
        seen.add(flagged)
    assert seen == {True, False}


def test_sb5_canonical_correlation_is_invariant_to_the_frame_origin():
    """Amendment 1: rotating each line's coefficients by its own phase (a frame-origin shift) leaves the canonical
    correlation unchanged; the superseded per-coefficient maximum changes."""
    n = 1024
    freqs = [F(3000, 10) / n * FS, F(3002, 10) / n * FS]
    _, G, *_ = _brute(np.zeros(n), freqs, "hann")
    base = _canonical(G, [0, 1], [2, 3])
    percoef = []
    for n0 in (0, 17, 333):
        R = np.zeros((4, 4))
        for i, f in enumerate(freqs):
            ph = 2 * math.pi * float(f * n0 / FS)
            R[2 * i:2 * i + 2, 2 * i:2 * i + 2] = [[math.cos(ph), -math.sin(ph)], [math.sin(ph), math.cos(ph)]]
        Gr = R @ G @ R.T
        assert abs(_canonical(Gr, [0, 1], [2, 3]) - base) <= 1e-12
        d = np.sqrt(np.diag(Gr))
        percoef.append(float(np.abs((Gr / np.outer(d, d))[:2, 2:]).max()))
    assert max(percoef) - min(percoef) > 0.05


@pytest.mark.parametrize("make,code", [
    (lambda x: (np.where(np.arange(x.size) == 5, np.inf, x), [F(1000)]), errors.NON_FINITE),
    (lambda x: (x[:40], [F(1000)]), errors.TOO_SHORT),
    (lambda x: (x, [1000.0]), errors.BAD_ARGUMENT),
    (lambda x: (x, [F(1000), F(1000)]), errors.BAD_ARGUMENT),
    (lambda x: (x, [F(-10)]), errors.BAD_ARGUMENT),
    (lambda x: (x, []), errors.BAD_ARGUMENT),
    (lambda x: (x, [F(1000), F(1000) + F(1, 10 ** 13) * FS / x.size]), errors.RANK_DEFICIENT),
    (lambda x: (x, [F(1000), F(1000) + F(1, 10 ** 9) * FS / x.size]), errors.ILL_CONDITIONED),
    (lambda x: (np.where(np.arange(x.size) == 5, np.nan, x)[:40], [1000.0]), errors.NON_FINITE),
])
def test_sb5_error_codes_and_precedence(make, code):
    """SB-5(b): each error code for its constructed input; precedence input > arguments > numerical (the last case
    is both non-finite and too short with a float frequency: NON_FINITE wins)."""
    x = np.random.default_rng(3).standard_normal(4096)
    sig, freqs = make(x)
    with pytest.raises(MeasurementError) as e:
        L.measure(sig, FS, freqs)
    assert e.value.code == code


def test_sb5_more_lines_than_allowed_and_unknown_weighting():
    x = np.random.default_rng(3).standard_normal(4096)
    with pytest.raises(MeasurementError) as e:
        L.measure(x, FS, [F(k * 10) for k in range(1, 514)])
    assert e.value.code == errors.BAD_ARGUMENT
    with pytest.raises(MeasurementError) as e:
        L.measure(x, FS, [F(1000)], weighting="tukey")
    assert e.value.code == errors.BAD_ARGUMENT


# ------------------------------------------------------------------------------------------------ SB-9

def test_sb9_measurement_only_and_import_independence():
    """SB-9: lines.py imports neither dsp_lab.runner nor dsp_lab.reference; the record carries no verdict."""
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not any(x.startswith(("dsp_lab.runner", "dsp_lab.reference")) for x in names)
    m = L.measure(np.random.default_rng(1).standard_normal(256), FS, [F(1000)])

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                assert k != "verdict", "a verdict key in a measurement record"
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        else:
            assert o not in ("PASS", "FAIL", "ERROR", "SKIP"), o
    walk(m.summary())


def test_phase_convention_matches_the_independent_synthesis():
    """C3/C19: x = Re{c e^{j theta}} synthesised by the reference gives c back (cosine phase, peak amplitude), at
    every quadrant, and the signed DC/Nyquist values."""
    n = 1024
    for k, ph in enumerate((-3.0, -1.2, 0.0, 0.9, 2.5)):
        c = 0.7 * complex(math.cos(ph), math.sin(ph))
        f = F(101 + 13 * k, n) * FS
        m = L.measure(RF.sampled([(f, c)], FS, n), FS, [f])
        assert abs(m.lines[0]["phase_rad"] - ph) < 1e-12 and abs(m.lines[0]["amplitude"] - 0.7) < 1e-13


# ------------------------------------------------------------------------------------------------ SB-6 mutations

def _comps(n=4096):
    return [(F(0), 0.05 + 0j), (F(37, n) * FS, complex(math.cos(0.3), math.sin(0.3))),
            (F(2037, 10 * n) * FS, 0.3j), (FS / 2, -0.02 + 0j)]


def _ok_sb1(m, comps):
    top = max(abs(c) for _, c in comps)
    return all(e <= 1e-12 * abs(c) + 1e-14 * top for e, (_, c) in zip(_truth_err(m, comps), comps))


def test_mutation_1_sine_regressor_sign(monkeypatch):
    """M1: +sin instead of -sin negates the phase; SB-1 rejects it."""
    comps = _comps()
    x = RF.sampled(comps, FS, 4096)
    assert _ok_sb1(L.measure(x, FS, [f for f, _ in comps]), comps)
    orig = L.design_matrix

    def mut(n, fs, freqs):
        X, meta, kinds = orig(n, fs, freqs)
        for j, (_, which) in enumerate(meta):
            if which == "b":
                X[:, j] = -X[:, j]
        return X, meta, kinds
    monkeypatch.setattr(L, "design_matrix", mut)
    assert not _ok_sb1(L.measure(x, FS, [f for f, _ in comps]), comps)


def test_mutation_2_sine_phase_convention():
    """M2: reporting phi + pi/2 (sine convention) is rejected by the phase-convention test."""
    n = 1024
    c = 0.7 * complex(math.cos(0.9), math.sin(0.9))
    f = F(101, n) * FS
    ph = L.measure(RF.sampled([(f, c)], FS, n), FS, [f]).lines[0]["phase_rad"]
    assert abs(ph - 0.9) < 1e-12 and abs((ph + math.pi / 2) - 0.9) > 1.0


def test_mutation_3_dc_and_nyquist_with_two_coefficients(monkeypatch):
    """M3: giving DC/Nyquist a second (sine) regressor makes the design rank deficient: SB-1 (which requires the DC
    and Nyquist lines to be measured) rejects it."""
    comps = _comps()
    x = RF.sampled(comps, FS, 4096)
    orig = L.design_matrix

    def mut(n, fs, freqs):
        X, meta, kinds = orig(n, fs, freqs)
        extra = [np.zeros(n) + 1e-300 * np.arange(n) for k in kinds if k != "interior"]
        return np.column_stack([X] + extra), meta + [(i, "b") for i, k in enumerate(kinds) if k != "interior"], kinds
    monkeypatch.setattr(L, "design_matrix", mut)
    with pytest.raises(MeasurementError) as e:
        L.measure(x, FS, [f for f, _ in comps])
    assert e.value.code == errors.RANK_DEFICIENT


def test_mutation_4_covariance_without_the_sandwich():
    """M4 (contract level): sigma^2 (X^T W X)^-1 instead of the sandwich differs materially from the brute-force
    covariance under hann (> 10 %), while the production covariance agrees within 1e-9 (SB-4)."""
    n = 512
    freqs = [F(311, 10 * n) * FS, F(1203, 10 * n) * FS]
    x = np.random.default_rng(4).standard_normal(n)
    m = L.measure(x, FS, freqs, weighting="hann")
    _, G, *_r, X = _brute(x, freqs, "hann")
    w = _w("hann", n)
    G_mut = np.linalg.inv((X.T * w) @ X)
    assert np.linalg.norm(m.covariance / m.noise["sigma2"] - G) <= 1e-9 * np.linalg.norm(G)
    assert np.linalg.norm(G_mut - G) > 0.1 * np.linalg.norm(G)


def test_mutation_5_signed_normal_threshold_for_an_unknown_phase_line():
    """M5: the p-value is the unknown-phase F(2, nu) tail of theta^T Sigma^-1 theta (checked against a brute-force
    computation); a signed-normal p-value on |c|/u differs by more than a factor 2 at the operating point."""
    n = 1024
    f = F(2037, 10 * n) * FS
    rng = np.random.default_rng(5)
    x = RF.sampled([(f, 0.0025 + 0.0j)], FS, n) + 0.01 * rng.standard_normal(n)   # |c|/u ~ 3.7: near the threshold
    nr = 0.01 * rng.standard_normal(n)
    m = L.measure(x, FS, [f], noise=nr)
    rec = m.lines[0]
    theta, G, *_ = _brute(x, [f], "hann")
    s2 = float(np.var(nr, ddof=1))
    T = float(theta @ np.linalg.solve(s2 * G, theta))
    p_ref = float(stats.f.sf(T / 2, 2, n - 1))
    assert abs(rec["detection"]["p_value"] - p_ref) <= 1e-9 * max(p_ref, 1e-300)
    p_mut = float(2 * stats.norm.sf(rec["amplitude"] / rec["u_amplitude"]))
    assert 1e-6 < p_ref < 0.5, p_ref                 # operating point near the decision threshold
    assert p_mut / p_ref > 2 or p_ref / p_mut > 2


def test_mutation_6_union_bound():
    """M6: the per-line alpha is false_alarm_probability / M."""
    m = L.measure(np.random.default_rng(6).standard_normal(1024), FS, [F(1000), F(2000), F(3000), F(4000)])
    assert all(r["detection"]["alpha_per_line"] == pytest.approx(0.01 / 4, rel=0, abs=0) for r in m.lines)


def test_mutation_7_correlation_check_disabled(monkeypatch):
    """M7: with the resolution check disabled, a 0.2-bin pair is no longer flagged (SB-5 rejects it)."""
    n = 1024
    freqs = [F(3000, 10 * n) * FS, F(3002, 10 * n) * FS]
    x = np.random.default_rng(7).standard_normal(n)
    assert L.measure(x, FS, freqs).pairs
    monkeypatch.setattr(L, "canonical_correlations", lambda G, meta, nl: np.zeros((nl, nl)))
    assert not L.measure(x, FS, freqs).pairs


def test_mutation_8_float_phase_instead_of_exact_reduction(monkeypatch):
    """M8: theta = 2 pi f n / fs in float64 at N = 2^18 near Nyquist errs by ~5e-11, which SB-1 (1e-12) rejects; the
    exact reduction is exact."""
    n = 1 << 18
    f = F(131071 * 3 + 1, 3 * n) * FS
    c = complex(math.cos(0.7), math.sin(0.7))
    x = RF.sampled([(f, c)], FS, n)
    assert abs(complex(*L.measure(x, FS, [f], weighting="rectangular").lines[0]["complex_amplitude"]) - c) <= 1e-12
    orig = L.design_matrix

    def mut(n_, fs, freqs):
        X, meta, kinds = orig(n_, fs, freqs)
        th = 2 * np.pi * float(freqs[0]) * np.arange(n_) / float(fs)
        X[:, 0], X[:, 1] = np.cos(th), -np.sin(th)
        return X, meta, kinds
    monkeypatch.setattr(L, "design_matrix", mut)
    est = complex(*L.measure(x, FS, [f], weighting="rectangular").lines[0]["complex_amplitude"])
    assert abs(est - c) > 1e-12


def test_mutation_9_dof_n_minus_p_under_weighting():
    """M9 (contract level): nu = N - p differs from the brute-force Satterthwaite nu under hann by more than 1e-6
    relative; production agrees within 1e-9 (SB-4)."""
    n = 256
    freqs = [F(311, 10 * n) * FS, F(901, 10 * n) * FS, F(0)]
    x = np.random.default_rng(8).standard_normal(n)
    m = L.measure(x, FS, freqs, weighting="hann")
    *_a, nu, _X = _brute(x, freqs, "hann")
    p = 5
    assert abs(m.noise["residual_dof_satterthwaite"] - nu) <= 1e-9 * nu
    assert abs((n - p) - nu) > 1e-6 * nu


@pytest.mark.parametrize("variant", ["twice", "none"])
def test_mutation_10_weights_twice_or_not_at_all(monkeypatch, variant):
    """M10: hann weights applied twice, or not at all, give a noisy-data estimate different from the brute-force hann
    WLS (> 1e-6 relative); the production estimate agrees within 1e-9."""
    n = 512
    freqs = [F(311, 10 * n) * FS, F(1203, 10 * n) * FS]
    x = RF.sampled([(freqs[0], 1.0), (freqs[1], 0.5j)], FS, n) + 0.1 * np.random.default_rng(10).standard_normal(n)
    theta, *_ = _brute(x, freqs, "hann")
    assert np.allclose(L.measure(x, FS, freqs, weighting="hann").theta, theta, rtol=1e-9, atol=1e-12)
    orig = L.weights
    monkeypatch.setattr(L, "weights", lambda name, n_: orig(name, n_) ** 2 if variant == "twice" else np.ones(n_))
    mt = L.measure(x, FS, freqs, weighting="hann").theta
    assert np.linalg.norm(mt - theta) > 1e-6 * np.linalg.norm(theta)


def test_mutation_11_residual_denominator_n_minus_p_under_weighting():
    """M11 (contract level): sigma^2_res = r^T r / (N - p) differs from r^T r / d under hann by more than 1e-6
    relative; production uses d (brute force agrees within 1e-9)."""
    n = 256
    freqs = [F(311, 10 * n) * FS, F(901, 10 * n) * FS]
    x = np.random.default_rng(11).standard_normal(n)
    m = L.measure(x, FS, freqs, weighting="hann")
    _t, _G, d, _nu, _X = _brute(x, freqs, "hann")
    rss = float(m.residual @ m.residual)
    assert abs(m.noise["sigma2"] - rss / d) <= 1e-9 * rss / d
    assert abs(rss / (n - 4) - rss / d) > 1e-6 * rss / d
