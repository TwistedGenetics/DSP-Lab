"""M2.4 round 4: the specified mock-converter fixtures (``tests/analytic/m2_4_mock_converters.py``) are the round-3
templates, unchanged.

* bitwise equality with the frozen round-3 test-local templates on every round-3 validation case;
* import discipline of the fixture module (NumPy, standard library; no FFT, no SciPy, no dsp_lab), the rule that
  production ``signals/resamplers.py`` will inherit;
* the declared a-priori device bound equals the device term of the round-3 ``eps_abs``;
* a named defect (LAB-RS-N03, branches in the wrong order) changes the output and is rejected per line.
No random numbers (no seed root is spent).
"""

from __future__ import annotations

import ast
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest

import m2_4_mock_converters as MC
import test_reference_kernels_validation as V
from dsp_lab.reference import kernels as K
from dsp_lab.reference import multirate as MR

FIXTURE_PY = Path(MC.__file__)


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
def test_fixture_is_bitwise_identical_to_the_round3_template(case):
    a, b = _run(MC, case), _run(V, case)
    assert a.dtype == b.dtype == np.float64 and a.shape == b.shape
    assert a.tobytes() == b.tobytes()


def test_fixture_module_imports_only_numpy_and_the_standard_library():
    tree = ast.parse(FIXTURE_PY.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    assert set(names) <= {"__future__", "math", "fractions", "typing", "numpy"}, names
    assert not any(isinstance(n, ast.Attribute) and n.attr == "fft" for n in ast.walk(tree))


def test_every_template_is_specified():
    for name in ("tone_input", "mock_fd", "mock_polyphase", "mock_playback"):
        assert set(MC.SPEC[name]) == {"equation", "order", "arithmetic", "bound"}
        assert callable(getattr(MC, name))


@pytest.mark.parametrize("case", [c for c in V.CASES if c.mock in ("poly", "fd")], ids=lambda c: c.name)
def test_device_bound_equals_the_round3_eps_abs_device_term(case):
    L, j0 = (1, 0) if case.mock == "fd" else (case.L, case.j0)
    ours = MC.device_rounding_bound("mock_polyphase", case.taps, L, j0, case.tones)
    s_x = sum(a for _, a, _ in case.tones)
    h = np.abs(case.taps)
    import math
    branch = max(math.fsum(h[(np.arange(h.size) + case.j0) % case.L == r]) for r in range(case.L))
    assert ours == K._gamma(h.size + len(case.tones) + 16) * branch * s_x


def test_n03_branch_order_defect_is_rejected_per_line():
    case = next(c for c in V.CASES if c.name == "poly_3_2_sinc")
    x = MC.tone_input(case.n_in, list(case.tones))
    y = MC.mock_polyphase_n03_branch_order_reversed(x, case.taps, case.j0, case.L, case.M, case.n_out)
    meas = V.measured_lines(y, case.fs_out)
    pred = V.fold_brute(V.components(case.tones, case.n_in, case.L, case.M, case.taps, case.j0), case.fs_out,
                        case.n_out)
    s_x = sum(a for _, a, _ in case.tones)
    e_ref = 2.0 * s_x * K.fir_response_error_bound(case.taps)      # the reference's own bound (x2, as round 3)
    e_meas = V.eps_abs(case) - e_ref                                # device, read and brute-fold rounding
    def status(m, f):
        return MR.per_line_check(m[f], pred.get(f), eps_rel=V.EPS_REL, eps_abs_reference=e_ref,
                                 eps_abs_measurement=e_meas)["status"]
    assert "fail" in [status(meas, f) for f in meas]
    # the correct template never fails with the same tolerance; its large lines are certified passes, its deep
    # stopband images are reference_limited (round-3 decision: reported, never counted as a pass)
    y_ok = MC.mock_polyphase(x, case.taps, case.j0, case.L, case.M, case.n_out)
    meas_ok = V.measured_lines(y_ok, case.fs_out)
    ok = {f: status(meas_ok, f) for f in meas_ok}
    assert "fail" not in ok.values()
    big = [f for f in pred if abs(pred[f]) > 1e-3]
    assert big and all(ok[f] == "pass" for f in big)
