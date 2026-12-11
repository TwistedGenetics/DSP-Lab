"""M2.7-M2.10 open questions U7-1 ... U10-3: deterministic prototypes (round 17, R4-M27).

Stable IDs MX-Q-01..02. Deterministic: no random number drawn. References: closed forms checked against independent
direct computations (recursion, explicit sums, bisection, numerical integration) inside the prototype script, each
within an a-priori bound stated there. PASS iff every row passes and the headline values hold exactly as derived.
"""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("m2_7_m2_10_questions_r17",
                                               REPO / "scripts/research/m2_7_m2_10_questions_r17.py")
Q = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(Q)


def test_mx_q_01_every_deterministic_resolution_reproduced():
    """MX-Q-01. Quantity: per-row agreement within its bound. PASS iff all rows of U7-3, U8-1..4, U9-1, U9-3, U9-5,
    U10-1..3 pass."""
    rows = []
    for fn in (Q.u7_3, Q.u8_1, Q.u8_2, Q.u8_3, Q.u8_4, Q.u9_1, Q.u9_3, Q.u9_5, Q.u10_1, Q.u10_2, Q.u10_3):
        rows += fn()
    failing = [(r["question"], r["claim"]) for r in rows if not r["pass"]]
    assert not failing, failing
    assert {r["question"] for r in rows} == {"U7-3", "U8-1", "U8-2", "U8-3", "U8-4", "U9-1", "U9-3", "U9-5", "U10-1",
                                             "U10-2", "U10-3"}


def test_mx_q_02_headline_results_and_a_known_wrong_variant():
    """MX-Q-02. Quantity: exact values. PASS iff the feedback slope is R/(2R-1); the exact H1 circle at n = 8 is wider
    than the first-order one (ratio > 1.05) and the first-order radius under-covers (< 0.95 exactly); and a
    feed-forward static curve (the wrong topology) disagrees with the feedback fixed point above the knee."""
    T, R, W = -20.0, 4.0, 6.0
    assert math.isclose((Q.feedback_static(0.0, T, R, W) - Q.feedback_static(-5.0, T, R, W)) / 5, R / (2 * R - 1),
                        rel_tol=1e-14)
    n = 8
    first_order = -math.log(0.05) / n                           # chi2_2(0.95)/2 / n
    exact = 0.05 ** (-1 / n) - 1
    assert math.sqrt(exact / first_order) > 1.05
    assert 1 - (1 + first_order) ** (-n) < 0.95                 # exact coverage of the first-order circle
    feedforward = T + (0.0 - T) / R
    assert abs(feedforward - Q.feedback_static(0.0, T, R, W)) > 1.0
