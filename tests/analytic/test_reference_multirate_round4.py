"""M2.4 round 4 (checkpoint 18): ``reference/multirate.per_line_check``, the P13 per-line decision with the round-3
rule of the integration authority (checkpoint 17, M2.4 Q3): eps_abs = line scale x the reference's own a-priori
bound; a line whose reference bound exceeds eps_rel |c| is ``reference_limited``, reported and never a pass.

Second computation: 80-digit Decimal square roots. Mutations: a float-evaluated decision, a relative-only tolerance,
a reference-limited line counted as a pass, and the limitation judged on the total eps_abs. No random numbers are
used (deterministic grids; no seed root is spent).
Run: ``OMP_NUM_THREADS=1 PYTHONPATH=src python -m pytest -q tests/analytic/test_reference_multirate_round4.py``.
"""

from __future__ import annotations

import math
from decimal import Decimal, getcontext

import pytest

from dsp_lab.reference import kernels as K
from dsp_lab.reference import multirate as MR

getcontext().prec = 80
EPS_REL = 1e-9          # AC-RS-2 proposed relative tolerance (pre-registration section 1)


def _decimal_within(cm: complex, cp: complex | None, r: float, e: float) -> bool:
    cp = 0j if cp is None else cp
    a = (Decimal(cm.real) - Decimal(cp.real)) ** 2 + (Decimal(cm.imag) - Decimal(cp.imag)) ** 2
    b = Decimal(cp.real) ** 2 + Decimal(cp.imag) ** 2
    return a.sqrt() <= Decimal(r) * b.sqrt() + Decimal(e)


def _boundary_grid():
    """Measured lines at the tolerance boundary and a few ulps either side, on the real axis so that the deviation
    itself is exact (the decision, not the input, is under test)."""
    out = []
    for cpr in (1.0, 0.7, 0.123456789, 3.3):
        for cpi in (1.0, 0.3, 0.987654321):
            cp = complex(cpr, cpi)
            for r in (1e-9, 0.1, 0.3):
                for e in (0.0, 1e-16, 2.5e-15):
                    tol = r * abs(cp) + e
                    for k in range(-3, 4):
                        d = tol + k * math.ulp(tol)
                        if (cpr + d) - cpr == d:
                            out.append((complex(cpr + d, cpi), cp, r, e))
    return out


GRID = _boundary_grid()


# ===================================================================================== unit and boundary

def test_statuses_pass_fail_and_reference_limited():
    c = 0.5 + 0.25j
    assert MR.per_line_check(c * (1 + 1e-12), c, eps_rel=EPS_REL, eps_abs_reference=1e-16)["status"] == "pass"
    assert MR.per_line_check(c * (1 + 1e-6), c, eps_rel=EPS_REL, eps_abs_reference=1e-16)["status"] == "fail"
    rec = MR.per_line_check(c * (1 + 1e-12), c, eps_rel=EPS_REL, eps_abs_reference=1e-6)
    assert rec["status"] == "reference_limited" and rec["within_tolerance"] and rec["reference_limited"]
    rec = MR.per_line_check(c + 1e-3, c, eps_rel=EPS_REL, eps_abs_reference=1e-6)
    assert rec["status"] == "fail" and rec["reference_limited"], "a limited line outside eps_abs still fails"


def test_no_predicted_line_is_an_absolute_check_and_never_limited():
    rec = MR.per_line_check(2e-16 + 1e-16j, None, eps_rel=EPS_REL, eps_abs_reference=1e-15,
                            eps_abs_measurement=1e-15)
    assert rec == {**rec, "status": "pass", "reference_limited": False, "predicted_line": False}
    assert MR.per_line_check(3e-15, None, eps_rel=EPS_REL, eps_abs_reference=1e-15)["status"] == "fail"


def test_exact_boundaries():
    # |d| = r|c| + e exactly (all dyadic): within; one ulp beyond: outside
    assert MR.per_line_check(1.75, 1.0, eps_rel=0.5, eps_abs_reference=0.25)["within_tolerance"]
    assert not MR.per_line_check(math.nextafter(1.75, 2.0), 1.0, eps_rel=0.5,
                                 eps_abs_reference=0.25)["within_tolerance"]
    # eps_ref = r|c| exactly: not limited ("exceeds" is strict); one ulp more: limited
    assert not MR.per_line_check(1.0, 1.0, eps_rel=0.5, eps_abs_reference=0.5)["reference_limited"]
    assert MR.per_line_check(1.0, 1.0, eps_rel=0.5,
                             eps_abs_reference=math.nextafter(0.5, 1.0))["reference_limited"]
    # c_pred = 0 as a predicted line (an exact zero of a kernel): any eps_ref > 0 limits it
    assert MR.per_line_check(0.0, 0.0, eps_rel=EPS_REL, eps_abs_reference=1e-300)["status"] == "reference_limited"


@pytest.mark.parametrize("bad", [
    dict(c_meas=float("nan"), c_pred=1.0, eps_rel=1e-9, eps_abs_reference=0.0),
    dict(c_meas=1.0, c_pred=complex(1, float("inf")), eps_rel=1e-9, eps_abs_reference=0.0),
    dict(c_meas=1.0, c_pred=1.0, eps_rel=-1e-9, eps_abs_reference=0.0),
    dict(c_meas=1.0, c_pred=1.0, eps_rel=1e-9, eps_abs_reference=-1.0),
    dict(c_meas=1.0, c_pred=1.0, eps_rel=1e-9, eps_abs_reference=0.0, eps_abs_measurement=float("nan")),
    dict(c_meas=1.0, c_pred=1.0, eps_rel=True, eps_abs_reference=0.0),
])
def test_invalid_arguments_are_refused(bad):
    with pytest.raises(ValueError):
        MR.per_line_check(**bad)


# ===================================================================================== second computation

def test_decision_equals_80_digit_decimal_on_the_boundary_grid():
    assert len(GRID) >= 100            # 149 boundary cases with an exact deviation
    for cm, cp, r, e in GRID:
        assert MR.per_line_check(cm, cp, eps_rel=r, eps_abs_reference=e)["within_tolerance"] == \
            _decimal_within(cm, cp, r, e), (cm, cp, r, e)


def test_round3_eps_abs_rule_on_an_l_over_m_line():
    """eps_abs_reference = (A/L) fir_response_error_bound(h) (R3.1): a deep-stopband image of a long kernel is
    reference_limited, the intended line is not (round-3 study CN-WS, 2561 taps)."""
    n, L = 2561, 160
    c = (n - 1) // 2
    import numpy as np
    j = np.arange(-c, c + 1)
    h = L * 2 * (0.45 / L) * np.sinc(2 * (0.45 / L) * j) * np.kaiser(n, 8.6)
    e_ref = (1.0 / L) * K.fir_response_error_bound(h)
    intended = 0.5 + 0.0j                     # (A/L) H at the passband, A = 1
    deep = 1e-8 * (0.5 + 0.0j)                # -160 dB re intended
    assert MR.per_line_check(intended, intended, eps_rel=EPS_REL, eps_abs_reference=e_ref)["status"] == "pass"
    assert MR.per_line_check(deep, deep, eps_rel=EPS_REL, eps_abs_reference=e_ref)["status"] == "reference_limited"


# ===================================================================================== mutations

def _float_decision(cm, cp, r, e):
    return abs(cm - cp) <= r * abs(cp) + e


def test_mutant_float_decision_is_exposed():
    """A float-evaluated decision disagrees with the exact (and Decimal) one on the boundary grid."""
    wrong = [(cm, cp, r, e) for cm, cp, r, e in GRID if _float_decision(cm, cp, r, e) != _decimal_within(cm, cp, r, e)]
    assert wrong, "the float mutant must be exposed by at least one boundary case"


def test_mutant_relative_only_tolerance_is_exposed():
    c = 1e-12 + 0j                             # a small line: eps_abs dominates
    cm = c + 5e-16
    assert MR.per_line_check(cm, c, eps_rel=EPS_REL, eps_abs_reference=0.0, eps_abs_measurement=1e-15)["status"] \
        == "pass"
    assert not (abs(cm - c) <= EPS_REL * abs(c)), "the relative-only mutant would fail a correct line"


def test_mutant_reference_limited_counted_as_pass_is_exposed():
    rec = MR.per_line_check(1e-10, 1e-10, eps_rel=EPS_REL, eps_abs_reference=1e-15)
    assert rec["within_tolerance"] and rec["status"] != "pass"


def test_mutant_limitation_judged_on_total_eps_abs_is_exposed():
    """Measurement rounding does not make a line reference-limited: only the reference's own bound does."""
    c = 1e-6 + 0j
    rec = MR.per_line_check(c, c, eps_rel=EPS_REL, eps_abs_reference=1e-17, eps_abs_measurement=1e-14)
    assert rec["status"] == "pass"
    assert 1e-17 + 1e-14 > EPS_REL * abs(c), "the mutant (total eps_abs) would call it reference_limited"


# ===================================================================================== round-3 decisions (checkpoint 17)

def test_guard_constant_is_a_module_constant_one_tenth_of_eps_rel():
    """GUARD_RELATIVE_ACCURACY stays a module constant (round-3 decision, M2.4 Q4) and meets the C10 10x rule
    against the AC-RS-2 eps_rel."""
    assert K.GUARD_RELATIVE_ACCURACY == 1e-10
    assert 10 * K.GUARD_RELATIVE_ACCURACY <= EPS_REL


def test_guard_records_carry_the_constant():
    """'recorded in every record it affects': a guard raise carries declared_accuracy = GUARD x scale and names it."""
    from dsp_lab.reference.convergence import ReferenceNotConverged
    with pytest.raises(ReferenceNotConverged) as info:
        K.thiran_group_delay(20, 40.0, 1e-6)
    rec = info.value.record
    assert "GUARD_RELATIVE_ACCURACY" in rec.reasons[0] and rec.accepted is False
    assert rec.declared_accuracy > 0 and rec.a_priori_bound > rec.declared_accuracy


@pytest.mark.parametrize("N", range(1, 7))
def test_thiran_criterion_is_exact_at_the_ac_rs_5_and_n07_fixtures(N):
    """Thiran's criterion in exact rationals counts as exact (round-3 decision, M2.4 Q6); the Schur-Cohn recursion
    stays a cross-check in tests. Fixtures: LAB-RS-011 range D in [N - 1 + 1e-3, N + 2] and N07 (D < N - 1)."""
    from fractions import Fraction as F
    for D in (F(N - 1) + F(1, 1000), F(2 * N - 1, 2) if N > 1 else F(1, 2), F(N), F(N + 2)):
        assert K.thiran_is_stable(N, D) is True
        assert K.thiran_is_stable(N, D, method="schur-cohn") is True
    if N >= 2:
        for D in (F(N - 1) - F(1, 1000), F(N - 2) + F(1, 2)):
            assert K.thiran_is_stable(N, D) is False
            assert K.thiran_is_stable(N, D, method="schur-cohn") is False
