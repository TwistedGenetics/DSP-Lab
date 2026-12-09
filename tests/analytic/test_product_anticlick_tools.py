"""The outgoing-release study tools (scripts/product/twisted_tracker): the identities they rest on."""
import pathlib
import sys

import numpy as np
import pytest
from scipy.signal import lfilter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"))
from anticlick_families import weights, window  # noqa: E402
from anticlick_study import measure, release  # noqa: E402


@pytest.mark.parametrize("shape", ["linear", "cosine"])
@pytest.mark.parametrize("n", [0, 1, 5, 48, 240])
def test_window_and_weights(shape, n):
    w = window(shape, n)
    assert w.size == n and np.all(np.diff(w) < 0) if n > 1 else True
    assert np.all((w > 0) & (w < 1))
    a = weights(w)
    assert a.size == n + 1 and np.all(a > 0) and a.sum() == pytest.approx(1.0, abs=1e-14)
    # the gain at sample j is the total weight of the gates that are still open at j
    assert np.allclose(np.cumsum(a[::-1])[::-1][1:], w, atol=1e-14)


@pytest.mark.parametrize("shape", ["linear", "cosine"])
def test_gate_superposition_equals_a_release_before_a_linear_filter(shape):
    """sum_j a_j * filter(x gated at tc+j) == filter(x * release): the identity used to obtain a release applied
    before the model's output filters from renders of the unmodified engine."""
    rng = np.random.default_rng(5)
    x = rng.standard_normal(2000); tc, n = 700, 96
    b, a = [0.2, 0.3], [1.0, -0.5]
    gates = []
    for j in range(n + 1):
        g = x.copy(); g[tc + j:] = 0.0
        gates.append(lfilter(b, a, g))
    got = (weights(window(shape, n))[:, None] * np.stack(gates)).sum(axis=0)
    want = lfilter(b, a, release(x, tc, shape, n))
    assert np.max(np.abs(got - want)) < 1e-12
    # and it is NOT the same as applying the release after the filter (the approximation the study avoids)
    assert np.max(np.abs(release(lfilter(b, a, x), tc, shape, n) - want)) > 1e-3


def test_measure_sees_a_hard_cut_and_not_a_long_release():
    sr = 48000; t = np.arange(15000) / sr
    old = 0.5 * np.sin(2 * np.pi * 55 * t + 1.0); pre = 512
    hard = measure(release(old, pre, "linear", 0), old, None, pre, 0)
    soft = measure(release(old, pre, "cosine", 240), old, None, pre, 240)
    assert hard["step_ratio"] > 20 and soft["step_ratio"] < 2
    assert hard["hf_excess_db_5000"] - soft["hf_excess_db_5000"] > 40
    same = measure(old.copy(), old, None, pre, 0)
    assert abs(same["hf_excess_db_2000"]) < 1e-9 and same["step_ratio"] <= 1.0 + 1e-12
