"""M2.5 round 4 (checkpoint 18): regression tests for the facts that pre-registration Revision 2 and V1b-R1 rest on.

Each test re-derives one statement of ``docs/M2_5_PREREGISTRATION.md`` Revision 2 (R2-2) or of the V1b-R1 model from
the independent reference library or from first principles, so that a change to the reference library or a wrong
statement in the documents is caught. No production code is involved (none exists for M2.5).
"""
from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from dsp_lab.reference import folding as FOLD
from dsp_lab.reference import nonlinear as NL

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results" / "research" / "m2_5"

PLANS = {"P1": (1 << 14, 37), "P2": (1 << 16, 101), "P3": (1 << 14, 1001)}
P_A5 = [Fraction(1, 100), 1, Fraction(1, 20), Fraction(-1, 10), Fraction(1, 50), Fraction(1, 100)]


def _folds(k: int, n: int, c: int) -> bool:
    return k * c > n // 2


# ------------------------------------------------------------------------------------------- R2-2(a), (m): plans
@pytest.mark.parametrize("plan", ["P1", "P2"])
def test_round3_plans_fold_no_order_up_to_41(plan):
    n, c = PLANS[plan]
    assert not any(_folds(k, n, c) for k in range(1, 42))


def test_plan_p3_folds_and_never_collides_up_to_41():
    n, c = PLANS["P3"]
    assert math.gcd(n, c) == 1
    folded = [k for k in range(1, 42) if _folds(k, n, c)]
    assert folded[0] == 9 and len(folded) == 33
    fs = Fraction(48000)
    f0 = Fraction(c) * fs / n
    observed = [FOLD.zone_fold(k * f0, fs)[0] for k in range(1, 42)]
    assert len(set(observed)) == 41                       # distinct orders <= K never share a bin
    conj = [k for k in range(1, 42) if FOLD.zone_fold(k * f0, fs)[1] < 0]
    assert conj                                           # some folded orders are mirrored (conjugated)


def test_mutant_plan_check_detects_a_folding_plan():
    """Mutation of the plan check: with c = 1001 at N = 2^14 the 'no fold' statement must be false."""
    n, c = PLANS["P3"]
    assert any(_folds(k, n, c) for k in range(1, 42))


# -------------------------------------------------------------------------------------------- R2-2(b): c1 = 0
@pytest.mark.parametrize("order", [3, 5])
def test_chebyshev_fixture_at_unit_amplitude_has_no_fundamental(order):
    b = NL.chebyshev_cosine_coefficients(NL.chebyshev_t_power_coefficients(order), 1)
    assert b[1] == 0 and b[order] == 1
    b_half = NL.chebyshev_cosine_coefficients(NL.chebyshev_t_power_coefficients(order), Fraction(1, 2))
    assert b_half[1] != 0                                 # at A = 1/2 the fundamental exists (boundary)


# ------------------------------------------------------------------------------------------- R2-2(c): collision
def _collisions(fs: int, max_order: int):
    prods = NL.two_tone_products(P_A5, 19000, 20000, Fraction(2, 5), Fraction(2, 5), 0.4, 1.1, max_order=max_order)
    groups = {}
    for p in prods:
        groups.setdefault(FOLD.zone_fold(p.frequency, fs)[0], []).append((p.m1, p.m2))
    return {fa: sorted(v) for fa, v in groups.items() if len(v) > 1}


def test_192k_close_pair_collides_at_order_5():
    coll = _collisions(192000, 5)
    assert coll == {Fraction(95000): [(3, 2), (5, 0)]}


def test_192k_close_pair_is_collision_free_to_order_4():
    assert _collisions(192000, 4) == {}


def test_48k_close_pair_has_eleven_colliding_lines():
    assert len(_collisions(48000, 5)) == 11


# ------------------------------------------------------------------------------------------ R2-2(f): D-NL-05
def test_d_nl_05_third_harmonic_is_minus_100_dbc():
    a = Fraction(9, 10)
    eps = Fraction(4, 10 ** 5) / (a * a)
    b = NL.chebyshev_cosine_coefficients([0, 1, 0, eps], a)
    assert b[3] == Fraction(1, 10 ** 5) * a               # exact: eps A^3/4 = 1e-5 A
    assert abs(20 * math.log10(float(b[3]) / float(b[1])) + 100.0) < 1e-3


# ------------------------------------------------------------------------------- V1b-R1 model: discrete tail sum
@pytest.mark.parametrize("omega", [0.05, 0.4, 0.785, 1.5])
@pytest.mark.parametrize("n_end", [7, 1000, 94211])
def test_sampled_tail_has_midpoint_phase_and_x_over_sin_x_magnitude(omega, n_end):
    """sum_{n<N} e^{j omega n} = E(N) - E(0) with E(t) = e^{j omega (t - 1/2)} / (2j sin(omega/2)): the end term's
    phase is at the midpoint N - 1/2 and its magnitude exceeds the continuous 1/omega by (omega/2)/sin(omega/2)."""
    n = np.arange(n_end, dtype=np.float64)
    direct = complex(math.fsum(np.cos(omega * n)), math.fsum(np.sin(omega * n)))
    def end(t):
        return complex(math.cos(omega * (t - 0.5)), math.sin(omega * (t - 0.5))) / (2j * math.sin(omega / 2))
    assert abs(direct - (end(n_end) - end(0))) <= 1e-9 * max(1.0, abs(direct))
    ratio = abs(end(n_end)) * omega
    assert ratio == pytest.approx((omega / 2) / math.sin(omega / 2), rel=1e-13)


def test_mutant_end_time_at_n_fails_the_tail_identity():
    """Mutation: placing the end term at t = N (the round-3 convention) instead of N - 1/2 breaks the identity."""
    omega, n_end = 0.785, 1000
    n = np.arange(n_end, dtype=np.float64)
    direct = complex(math.fsum(np.cos(omega * n)), math.fsum(np.sin(omega * n)))
    def end(t):
        return complex(math.cos(omega * t), math.sin(omega * t)) / (2j * math.sin(omega / 2))
    assert abs(direct - (end(n_end) - end(0))) > 0.1 * abs(direct)


# ------------------------------------------------------------------------------------------- R2-2(d): A3(b)
def test_a3b_threshold_is_not_the_bonferroni_quantile():
    stats = pytest.importorskip("scipy.stats")
    q = float(stats.t.ppf(1 - 0.05 / 36, 1999))
    assert q == pytest.approx(2.995, abs=1e-3)
    assert 18 * 2 * float(stats.t.sf(3.2, 1999)) == pytest.approx(0.0251, abs=1e-4)


# ------------------------------------------------------------------------------------- records stay as recorded
FROZEN = {"scripts/research/m2_5/round3_sweep_limits.py":
          "ea9ccf47a1e441e649a70e893d3849baf5011d9635b2adb3be2b228d3cb3d4a3",
          "results/research/m2_5/round3_sweep_limits.json":
          "12b7a1b0cb76229a05d899512bf920d50e90cadc04f21e4f9ccba59b5d8b7012",
          "scripts/research/m2_5/round2_sweep_k2.py":
          "d7b4e84257324cd100f09bc908b92cfea15064d77813d4a6f26927dc2a8a682d",
          "results/research/m2_5/round2_sweep_k2.json":
          "334c301087602b649f8278445964bff28eea2e4c3f0e8b47a0cd7db055409430"}


@pytest.mark.parametrize("rel", sorted(FROZEN))
def test_failed_round2_round3_records_are_byte_identical(rel):
    """The committed content (LF line endings) is unchanged. The hash is taken with CRLF normalised to LF, the
    repository's hash rule, so that a Windows checkout with git autocrlf verifies too (binding CI run 46895070009
    failed here on Windows x64 with raw checkout bytes); a CRLF rendering is hashed as well, on every platform."""
    data = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == FROZEN[rel]
    assert hashlib.sha256(data.replace(b"\n", b"\r\n").replace(b"\r\n", b"\n")).hexdigest() == FROZEN[rel]


def test_v1b_stays_failed_and_v1b_r1_is_recorded_separately():
    r3 = json.loads((RES / "round3_sweep_limits.json").read_text())
    assert r3["checks"]["V1b"] is False
    r4 = json.loads((RES / "round4_v1b_r1.json").read_text())
    assert r4["V1b_round3"] == "FAILED (unchanged)"
    assert r4["environment"]["git_worktree_dirty"] is False
    assert r4["frozen_files_unchanged"] is True and r4["R0"]["passed"] is True
    assert r4["V1b_R1"]["outcome"] == "ESTABLISHED" and r4["K1"]["outcome"] == "REFUTED"
