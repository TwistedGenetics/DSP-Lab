"""Tests of ``dsp_lab.reference.distributions`` (M2.6 round 6; gap G1 and recommendation R-1 of
docs/M2_6_SHARED_STATISTICS_CATALOGUE.md): the SciPy-free incomplete beta function and the F, Student t, binomial,
Clopper-Pearson and noncentral-F functions built on it.

Second computations (C13): SciPy on the grids stated below (the reference module itself may not import SciPy);
exact rational finite sums for integer parameters; closed forms (F with 2 numerator dof, t with 1 and 2 dof); the
sigma-known limit of the noncentral F against ``reference.estimators.rice_cdf``. The Clopper-Pearson helper is
compared with the script copies in each of their three argument conventions; the scripts are loaded by AST and are
not run or edited. Mutation tests monkeypatch the helpers where the code lives (``reference.estimators``; the
distributions module re-exports the public names).

Deterministic: no random numbers. Observed agreement is asserted at the tolerances in the tests (relative 2e-10
for the beta function on the grid; the worst case is a = 2000, where the lgamma cancellation dominates).

Run: OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_distributions.py
"""
from __future__ import annotations

import ast
import itertools
import math
from fractions import Fraction
from pathlib import Path

import pytest
from scipy import special, stats

from dsp_lab.reference import distributions as D
from dsp_lab.reference import estimators as E
from dsp_lab.reference.convergence import ReferenceNotConverged

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "research"
AB = [0.5, 1, 1.5, 2, 5, 8, 16, 25, 50, 100.5, 500, 2000]
XS = [1e-8, 1e-3, 0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99, 0.999, 1 - 1e-8]


def caught(check) -> bool:
    """True when a check that passes for the correct code fails for the mutant."""
    try:
        return not check()
    except (AssertionError, ArithmeticError, ValueError):
        return True


def rel(a: float, b: float) -> float:
    return abs(a - b) / abs(b) if b != 0 else abs(a)


# ------------------------------------------------------------------ incomplete beta
def beta_grid_ok(tol: float = 2e-10) -> bool:
    """Grid: a, b in AB (144 pairs) x 11 x values; SciPy values below 1e-280 are compared absolutely."""
    for a, b in itertools.product(AB, repeat=2):
        for x in XS:
            v, s = D.beta_inc(a, b, x), float(special.betainc(a, b, x))
            if (rel(v, s) if s > 1e-280 else abs(v - s)) > tol:
                return False
    return True


def test_beta_inc_equals_scipy_on_the_grid():
    assert beta_grid_ok()


def exact_beta_integer(a: int, b: int, x: Fraction) -> Fraction:
    """I_x(a, b) for integers = P(Binomial(a + b - 1, x) >= a), an exact finite sum."""
    n = a + b - 1
    return sum(Fraction(math.comb(n, j)) * x ** j * (1 - x) ** (n - j) for j in range(a, n + 1))


@pytest.mark.parametrize("a,b", [(1, 1), (2, 3), (5, 2), (3, 10), (10, 3), (16, 16), (40, 7)])
def test_beta_inc_equals_the_exact_rational_sum(a, b):
    for x in (Fraction(1, 100), Fraction(1, 10), Fraction(2, 5), Fraction(1, 2), Fraction(9, 10), Fraction(99, 100)):
        exact = float(exact_beta_integer(a, b, x))
        assert rel(D.beta_inc(a, b, float(x)), exact) < 5e-13
        assert abs(1.0 - D.beta_inc(b, a, float(1 - x)) - exact) < 5e-13      # symmetry I_x(a,b) = 1 - I_{1-x}(b,a)


def test_beta_inc_boundaries_and_errors():
    assert D.beta_inc(2.0, 3.0, 0.0) == 0.0 and D.beta_inc(2.0, 3.0, 1.0) == 1.0
    assert D.beta_inc(1.0, 1.0, 0.3) == pytest.approx(0.3, abs=1e-15)          # uniform law
    assert D.beta_inc(1.0, 4.0, 0.3) == pytest.approx(1 - 0.7 ** 4, rel=1e-14)
    vals = [D.beta_inc(3.5, 2.25, x) for x in (0.0, 0.1, 0.4, 0.62, 0.63, 0.9, 1.0)]
    assert all(a < b for a, b in zip(vals, vals[1:]))                          # monotone across the switch point
    for bad in ((0.0, 1.0, 0.5), (1.0, -1.0, 0.5), (1.0, 1.0, -0.1), (1.0, 1.0, 1.1), (math.inf, 1.0, 0.5)):
        with pytest.raises(ValueError):
            D.beta_inc(*bad)


def test_beta_inc_record_is_accepted_and_refusal_is_raised(monkeypatch):
    for a, b, x in ((2.5, 16.0, 0.3), (16.0, 0.5, 0.9), (500.0, 2000.0, 0.21), (3.0, 4.0, 0.0)):
        v, rec = D.beta_inc_record(a, b, x)
        assert rec.accepted and rec.exactness == "converged with record" and rec.successive_differences[-1] <= 1e-13
        assert v == D.beta_inc(a, b, x)
    monkeypatch.setattr(E, "_CF_MAX_TERMS", 6)
    with pytest.raises(ReferenceNotConverged):
        D.beta_inc(500.0, 2000.0, 0.2)


def test_continued_fraction_sign_pattern_is_an_enclosure_only_while_m_is_below_b():
    """Exact rationals. C_1 = 1 is convergent number 1. While the even coefficients are positive (m < b) the errors
    have signs - + + - - + + ...; for b = 1/2 (Student t) every convergent is below the limit: no enclosure. This
    is why the module states 'converged with record' and not 'certified bound'."""
    for a, b, x in ((16, 16, Fraction(1, 10)), (16, 16, Fraction(2, 5)), (3, 40, Fraction(1, 20))):
        c = E._cf_convergents(Fraction(a), Fraction(b), x, 90)
        lim = c[-1]
        for n, v in enumerate(c[:24], start=1):
            assert (v < lim) == (n % 4 in (0, 1)), (a, b, x, n)
    c = E._cf_convergents(Fraction(5, 2), Fraction(1, 2), Fraction(2, 5), 90)
    assert all(v < c[-1] for v in c[:40]) and all(u < v for u, v in zip(c[:40], c[1:41]))
    assert float(c[1]) == pytest.approx(1 / (1 - 3.0 * 0.4 * 2.5 / (2.5 * 3.5)), rel=1e-14)   # C_2 = 1/(1 + d_1)


# ------------------------------------------------------------------ F, t, binomial
D1S, D2S = [1, 2, 4, 16, 32, 100], [1, 2, 5, 16, 30, 50, 222, 1000]
NUS = [1, 2, 3.7, 5, 16, 32, 50, 200, 1000, 1e5]


def f_grid_ok(tol: float = 1e-9) -> bool:
    for d1, d2 in itertools.product(D1S, D2S):
        for q in (0.5, 0.05, 0.001, 0.0005, 1e-6):
            if rel(D.f_isf(q, d1, d2), stats.f.isf(q, d1, d2)) > tol or \
                    rel(D.f_quantile(q, d1, d2), stats.f.ppf(q, d1, d2)) > tol:
                return False
        for x in (0.01, 0.5, 1, 2, 5, 50):
            if rel(D.f_sf(x, d1, d2), stats.f.sf(x, d1, d2)) > tol or \
                    rel(D.f_cdf(x, d1, d2), stats.f.cdf(x, d1, d2)) > tol:
                return False
    return True


def t_grid_ok(tol: float = 1e-9) -> bool:
    for nu in NUS:
        for q in (0.25, 0.05, 0.025, 0.005, 1e-4, 1e-8):
            if rel(D.t_isf(q, nu), stats.t.isf(q, nu)) > tol or rel(D.t_quantile(q, nu), stats.t.ppf(q, nu)) > tol:
                return False
        for t in (-30, -3, -0.5, 0, 0.1, 1, 2.5, 10, 100):
            if rel(D.t_sf(t, nu), stats.t.sf(t, nu)) > tol or rel(D.t_cdf(t, nu), stats.t.cdf(t, nu)) > tol:
                return False
    return True


def test_f_functions_equal_scipy_on_the_grid():
    assert f_grid_ok()


def test_t_functions_equal_scipy_on_the_grid():
    assert t_grid_ok()


def test_f_and_t_closed_forms_round_trips_and_boundaries():
    for nu in (4.0, 16.0, 32.0, 222.0):
        for alpha in (0.05, 0.001, 1e-6):       # k = 2: P(F(2, nu) > c) = (1 + 2c/nu)^(-nu/2)
            assert rel(D.f_isf(alpha, 2, nu), 0.5 * nu * (alpha ** (-2.0 / nu) - 1.0)) < 1e-11
            assert rel(D.f_sf(3.0, 2, nu), (1 + 6.0 / nu) ** (-nu / 2)) < 1e-12
    for t in (-4.0, -0.3, 0.0, 1.0, 12.0):      # Cauchy and the 2-dof closed form
        assert D.t_cdf(t, 1) == pytest.approx(0.5 + math.atan(t) / math.pi, rel=1e-12)
        assert D.t_cdf(t, 2) == pytest.approx(0.5 + t / (2 * math.sqrt(2 + t * t)), rel=1e-12)
    for nu in (3.0, 31.7):                      # T^2 ~ F(1, nu)
        assert rel(D.t_isf(0.025, nu) ** 2, D.f_isf(0.05, 1, nu)) < 1e-12
        assert rel(D.f_cdf(D.f_quantile(0.3, 5, nu), 5, nu), 0.3) < 1e-12
        assert rel(D.f_sf(D.f_isf(1e-5, 5, nu), 5, nu), 1e-5) < 1e-10
        assert rel(D.t_sf(D.t_isf(1e-5, nu), nu), 1e-5) < 1e-10
    assert rel(D.t_isf(0.025, 1e7), 1.959963984540054) < 1e-6
    assert D.f_cdf(0.0, 3, 4) == 0.0 and D.f_sf(-1.0, 3, 4) == 1.0 and D.f_sf(math.inf, 3, 4) == 0.0
    assert D.f_isf(0.0, 3, 4) == math.inf and D.f_quantile(0.0, 3, 4) == 0.0
    assert D.t_isf(0.5, 7) == 0.0 and D.t_quantile(0.5, 7) == 0.0 and D.t_isf(0.0, 7) == math.inf
    assert D.t_sf(math.inf, 3) == 0.0 and D.t_sf(-math.inf, 3) == 1.0
    assert D.t_isf(0.9, 7) == -D.t_isf(1 - 0.9, 7)
    for call in (lambda: D.f_cdf(1.0, 0, 3), lambda: D.t_sf(1.0, -1), lambda: D.t_isf(1.5, 3),
                 lambda: D.f_cdf(math.nan, 2, 3), lambda: D.f_quantile(-0.1, 2, 3)):
        with pytest.raises(ValueError):
            call()


def test_binomial_equals_exact_sums_and_scipy():
    for n, p in ((5, Fraction(3, 10)), (60, Fraction(1, 20)), (200, Fraction(19, 20)), (120, Fraction(1, 2))):
        pmf = [Fraction(math.comb(n, j)) * p ** j * (1 - p) ** (n - j) for j in range(n + 1)]
        for k in (0, 1, n // 20, n // 2, n - 2, n - 1):
            assert rel(D.binomial_cdf(k, n, float(p)), float(sum(pmf[:k + 1]))) < 1e-12
            assert rel(D.binomial_sf(k, n, float(p)), float(sum(pmf[k + 1:]))) < 1e-12
    for n, p in ((299, 0.01), (1000, 0.05), (2000, 0.95), (4000, 0.5)):
        for k in (0, 1, 3, n // 20, n // 2, int(n * 0.95), n - 1):
            s, s2 = float(stats.binom.cdf(k, n, p)), float(stats.binom.sf(k, n, p))
            assert s < 1e-280 or rel(D.binomial_cdf(k, n, p), s) < 1e-10
            assert s2 < 1e-280 or rel(D.binomial_sf(k, n, p), s2) < 1e-10
    assert D.binomial_cdf(-1, 10, 0.3) == 0.0 and D.binomial_cdf(10, 10, 0.3) == 1.0
    assert D.binomial_cdf(3.9, 10, 0.3) == D.binomial_cdf(3, 10, 0.3)
    assert D.binomial_cdf(3, 10, 0.0) == 1.0 and D.binomial_cdf(3, 10, 1.0) == 0.0
    with pytest.raises(ValueError):
        D.binomial_cdf(1, 10, 1.2)
    with pytest.raises(ValueError):
        D.binomial_cdf(1, 2.5, 0.2)


# ------------------------------------------------------------------ Clopper-Pearson
def load(script: str, name: str):
    """One top-level function of a research script, compiled alone (the script is neither run nor edited)."""
    tree = ast.parse((SCRIPTS / script).read_text(encoding="utf-8"))
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    assert len(body) == 1, (script, name)
    import scipy
    ns = {"scipy": scipy, "stats": stats, "beta": stats.beta, "math": math}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(SCRIPTS / script), "exec",
                 flags=__import__("__future__").annotations.compiler_flag), ns)
    return ns[name]


CP_GRID = [(0, 299), (0, 1000), (1, 1000), (3, 1000), (17, 2000), (1900, 2000), (1999, 2000), (2000, 2000), (5, 5)]


def cp_agrees_with_the_three_conventions(tol: float = 1e-12) -> bool:
    by_conf = load("m2_4/statistics_design.py", "cp_upper")                     # (x, n, conf): one-sided upper
    by_alpha = load("m2_5/round3_preregistration_numbers.py", "cp_upper_one_sided")   # (x, n, alpha)
    two_alpha = load("m2_5/round3_preregistration_numbers.py", "cp_interval")   # (x, n, alpha): two-sided
    two_level = load("m2_6/round3_dof.py", "clopper_pearson")                   # (k, n, level): two-sided
    two_conf99 = load("m2_7_10/m2_10_spectral_random_error.py", "clopper_pearson")    # (k, n, conf = 0.99)
    hard95 = load("m2_6/round2_estimator_efficiency.py", "clopper_pearson")     # (c, n): 95 % hard-coded
    for x, n in CP_GRID:
        for level in (0.95, 0.99, 1 - 0.05 / 24):
            up = D.clopper_pearson(x, n, level, "upper")
            two = D.clopper_pearson(x, n, level, "two-sided")
            pairs = [(up[1], by_conf(x, n, level)), (up[1], by_alpha(x, n, 1 - level)),
                     (two[0], two_alpha(x, n, 1 - level)[0]), (two[1], two_alpha(x, n, 1 - level)[1]),
                     (two[0], two_level(x, n, level)[0]), (two[1], two_level(x, n, level)[1])]
            if up[0] != 0.0 or any(abs(a - b) > tol for a, b in pairs):
                return False
        d95, d99 = D.clopper_pearson(x, n), D.clopper_pearson(x, n, 0.99)       # default level is 0.95
        if max(abs(d95[0] - hard95(x, n)[0]), abs(d95[1] - hard95(x, n)[1]),
               abs(d99[0] - two_conf99(x, n)[0]), abs(d99[1] - two_conf99(x, n)[1])) > tol:
            return False
    return True


def test_clopper_pearson_agrees_with_each_script_convention():
    assert cp_agrees_with_the_three_conventions()


def test_clopper_pearson_meets_its_definition_and_boundaries():
    for x, n in CP_GRID:
        lo, hi = D.clopper_pearson(x, n, 0.95)
        if x > 0:       # P(X >= x | lo) = alpha/2 (SciPy binomial tail: a distinct computation)
            assert stats.binom.sf(x - 1, n, lo) == pytest.approx(0.025, rel=1e-9)
        else:
            assert lo == 0.0
        if x < n:
            assert stats.binom.cdf(x, n, hi) == pytest.approx(0.025, rel=1e-9)
        else:
            assert hi == 1.0
        low1 = D.clopper_pearson(x, n, 0.95, "lower")
        assert low1[1] == 1.0 and (x == 0 or stats.binom.sf(x - 1, n, low1[0]) == pytest.approx(0.05, rel=1e-9))
    assert D.clopper_pearson(0, 299, 0.95, "upper")[1] == pytest.approx(1 - 0.05 ** (1 / 299), rel=1e-12)
    assert D.clopper_pearson(5, 5, 0.95, "lower")[0] == pytest.approx(0.05 ** (1 / 5), rel=1e-12)
    # E6-LP pre-registration: counts whose interval at level 1 - 0.05/24 meets [0.945, 0.955], T = 2000
    lvl = 1 - 0.05 / 24
    ok = [k for k in range(1800, 2001) if D.clopper_pearson(k, 2000, lvl)[0] <= 0.955
          and D.clopper_pearson(k, 2000, lvl)[1] >= 0.945]
    assert (ok[0], ok[-1]) == (1857, 1937)
    for bad in ((-1, 10, 0.95, "upper"), (11, 10, 0.95, "upper"), (1, 10, 1.0, "upper"), (1, 10, 0.95, "both"),
                (1, 0, 0.95, "upper"), (1.5, 10, 0.95, "upper")):
        with pytest.raises(ValueError):
            D.clopper_pearson(*bad)


# ------------------------------------------------------------------ noncentral F
NCF = list(itertools.product([1, 2, 5], [5, 16, 50, 200, 1000], [0.5, 5, 15.85, 63.2, 200], [0.2, 1, 3, 7.5, 20, 60]))


def ncf_grid_ok(tol: float = 5e-12) -> bool:
    """Grid: 450 points; absolute difference of sf and cdf against scipy.stats.ncf."""
    for d1, d2, lam, x in NCF:
        if abs(D.noncentral_f_sf(x, d1, d2, lam) - stats.ncf.sf(x, d1, d2, lam)) > tol or \
                abs(D.noncentral_f_cdf(x, d1, d2, lam) - stats.ncf.cdf(x, d1, d2, lam)) > tol:
            return False
    return True


def test_noncentral_f_equals_scipy_on_the_grid():
    assert ncf_grid_ok()


def test_noncentral_f_limits_bound_quantile_and_boundaries():
    for d1, d2, x in ((2, 32, 3.3), (5, 7.5, 0.4)):                 # lam = 0 is the central law
        assert D.noncentral_f_sf(x, d1, d2, 0.0) == pytest.approx(D.f_sf(x, d1, d2), rel=1e-14)
    for lam in (2.0, 15.85, 63.2):                                  # nu -> inf, k = 2: Marcum Q (sigma known)
        thr = -2.0 * math.log(1e-3)
        known = 1.0 - E.rice_cdf(math.sqrt(thr), math.sqrt(lam), 1.0)
        assert D.noncentral_f_sf(thr / 2.0, 2, 1e9, lam) == pytest.approx(known, abs=2e-7)
    for d1, d2, lam, x in ((2, 32, 15.85, 8.0), (5, 200, 200.0, 30.0)):
        sf, bound = D.noncentral_f_sf_bound(x, d1, d2, lam)
        cdf = D.noncentral_f_cdf(x, d1, d2, lam)
        assert 0.0 <= bound < 1e-15 and abs(sf + cdf + bound - 1.0) < 1e-12     # lgamma rounding of the weights
    for p, d1, d2, lam in ((0.1, 2, 32, 15.85), (0.5, 5, 50, 5.0), (0.9, 1, 16, 63.2)):
        q = D.noncentral_f_quantile(p, d1, d2, lam)
        assert q == pytest.approx(float(stats.ncf.ppf(p, d1, d2, lam)), rel=1e-9)
        assert D.noncentral_f_cdf(q, d1, d2, lam) == pytest.approx(p, rel=1e-11)
    vals = [D.noncentral_f_sf(8.0, 2, 32, lam) for lam in (0.0, 1.0, 5.0, 20.0, 80.0)]
    assert all(a < b for a, b in zip(vals, vals[1:]))               # power increases with the noncentrality
    assert D.noncentral_f_sf(0.0, 2, 32, 5.0) == 1.0 and D.noncentral_f_cdf(math.inf, 2, 32, 5.0) == 1.0
    assert D.noncentral_f_quantile(0.0, 2, 32, 5.0) == 0.0 and D.noncentral_f_quantile(1.0, 2, 32, 5.0) == math.inf
    for call in (lambda: D.noncentral_f_sf(1.0, 2, 32, -1.0), lambda: D.noncentral_f_sf(1.0, 0, 32, 1.0),
                 lambda: D.noncentral_f_quantile(1.5, 2, 32, 1.0)):
        with pytest.raises(ValueError):
            call()


# ------------------------------------------------------------------ mutations
def test_mutation_wrong_sign_of_the_odd_coefficients_is_caught(monkeypatch):
    assert beta_grid_ok() and f_grid_ok()
    orig = E._cf_coefficient
    monkeypatch.setattr(E, "_cf_coefficient", lambda a, b, x, n: abs(orig(a, b, x, n)))
    assert caught(beta_grid_ok) and caught(f_grid_ok)


def test_mutation_prefactor_without_the_one_over_a_is_caught(monkeypatch):
    orig = E._log_prefactor
    monkeypatch.setattr(E, "_log_prefactor", lambda a, b, x, xc: orig(a, b, x, xc) + math.log(a))
    assert caught(beta_grid_ok) and caught(t_grid_ok)
    assert caught(lambda: rel(D.binomial_cdf(3, 60, 0.05), float(stats.binom.cdf(3, 60, 0.05))) < 1e-10)


def test_mutation_fixed_switch_point_loses_the_tail(monkeypatch):
    """Without the complement branch the upper tail is 1 - cdf: the result is still near the truth in absolute
    terms, so the check is the RELATIVE accuracy of a small survival probability."""
    def check():
        return rel(D.f_sf(60.0, 4, 50), float(stats.f.sf(60.0, 4, 50))) < 1e-9
    assert check()
    orig = E._beta_pair

    def no_tail(a, b, x, xc):
        lo = orig(a, b, x, xc)[0]
        return lo, 1.0 - lo
    monkeypatch.setattr(E, "_beta_pair", no_tail)
    assert caught(check)


def test_mutation_alpha_taken_for_the_level_is_caught(monkeypatch):
    assert cp_agrees_with_the_three_conventions()
    orig = D.clopper_pearson
    monkeypatch.setattr(D, "clopper_pearson", lambda x, n, level=0.95, side="two-sided": orig(x, n, 1 - level, side))
    assert caught(cp_agrees_with_the_three_conventions)
    monkeypatch.setattr(D, "clopper_pearson", lambda x, n, level=0.95, side="two-sided":
                        orig(x, n, level, "two-sided") if side == "upper" else orig(x, n, level, side))
    assert caught(cp_agrees_with_the_three_conventions)      # one-sided bound computed with alpha/2


def test_mutation_noncentrality_not_halved_is_caught(monkeypatch):
    assert ncf_grid_ok()
    orig = E._poisson_window
    monkeypatch.setattr(E, "_poisson_window", lambda mu: orig(2.0 * mu))
    assert caught(ncf_grid_ok)


def test_public_items_are_exported_and_documented():
    for name in D.__all__:
        doc = getattr(D, name).__doc__
        assert doc and "Units:" in doc and "Convention:" in doc and "Exactness:" in doc, name
