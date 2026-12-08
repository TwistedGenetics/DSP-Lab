"""M2.3 Stage D: oscillator reference models (docs/M2_3_STAGE_D_DESIGN.md): D-1, D-7, D-8 (mutations), D-9.

D-2 .. D-6 are the lab cases LAB-OSC-002 .. 006 (run by tests/analytic/test_lab_registry_analytic.py and
validate-lab). Devices are time-domain fixtures; models come from the reference library; the comparison is exact
(coherent records, direct DFT), so no noise and no seed is used."""
from __future__ import annotations

import ast
import cmath
import math
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config
from dsp_lab.analysis import folding
from dsp_lab.reference import series
from dsp_lab.runner import cases_m2_3_stage_d as C, oscillator_models as M
from dsp_lab.signals import oscillators as O

ROOT = Path(__file__).resolve().parents[2]
FS, Q, P = C.FS, C.Q, C.P
F0 = F(P, Q) * FS
TOL = 1e-12


@pytest.fixture(autouse=True)
def cfg():
    with config.use(config.load("8.0.0")):
        yield


def folded_series_error(kind: str, x: np.ndarray, duty=None, kmax: int = 400 * Q) -> float:
    """Device lines against the folded closed-form series up to kmax (a second route to the sampled model)."""
    return C.max_line_error(x, M.series_model(kind, F0, FS, kmax, duty=duty), Q)


# ------------------------------------------------------------------------------------------------------- D-1
@pytest.mark.parametrize("kind,duty", [("saw", None), ("square", None), ("triangle", None), ("pulse", F(1, 4)),
                                       ("pulse", F(1, 10)), ("pulse", F(2, 3))])
def test_d1_trivial_device_equals_sampled_model(kind, duty):
    kw = {"duty": duty} if duty else {}
    m = M.sampled_model(C.waveform(kind, duty).sample(Q), P, FS, kind)
    assert C.max_line_error(O.naive_wave(kind, F0, FS, Q, **kw), m, Q) <= TOL


@pytest.mark.parametrize("ratio", [F(5, 2), F(3), F(7, 4)])
def test_d1_synced_saw_equals_model(ratio):
    w = series.hard_sync(series.saw_waveform(), ratio)
    assert C.max_line_error(O.synced_saw(F0, FS, Q, ratio), M.sampled_model(w.sample(Q), P, FS, "sync"), Q) <= TOL


@pytest.mark.parametrize("kind,duty", [("saw", None), ("square", None), ("triangle", None), ("pulse", F(1, 4))])
def test_d1_band_limited_device_equals_model_and_closed_forms(kind, duty):
    """The band-limited device (closed forms transcribed in the lab cases) equals the reference-series model; the
    transcribed closed forms equal the reference coefficients."""
    d = duty or F(1, 2)
    x = C.band_limited_device(kind, F0, Q, d)
    m = M.band_limited_model(kind, F0, FS, duty=duty)
    assert C.max_line_error(x, m, Q) <= TOL
    ks = np.arange(1, 30)
    ref = M._coefficients(kind, ks, duty)
    assert max(abs(C.closed_form(kind, int(k), d) - complex(r)) for k, r in zip(ks, ref)) <= 1e-15
    assert all(2 * c.frequency < FS for c in m.components)


@pytest.mark.parametrize("beta", [1, 5, F(13, 2)])
def test_d1_pm_and_fm_devices_equal_models(beta):
    q = 512
    fc, fm = F(41, q) * FS, F(7, q) * FS
    assert C.max_line_error(O.pm_oscillator(fc, fm, float(beta), FS, q), M.pm_model(fc, fm, beta), q) <= TOL
    m = M.fm_model(fc, fm, beta * fm, modulator_phase_rad=2 * math.pi * 3 / 8)
    x = O.fm_oscillator(fc, fm, beta * fm, FS, q, modulator_phase_turns=F(3, 8))
    assert C.max_line_error(x, m, q) <= TOL
    assert any("reflected" in c.origin for c in M.pm_model(fc, fm, 5).components)


def _table(th: dict, L: int) -> np.ndarray:
    return np.array([sum((c * cmath.exp(2j * math.pi * k * i / L)).real for k, c in th.items()) for i in range(L)])


def test_d1_wavetable_devices_equal_kernel_models():
    L, q, p = 64, 4099, 101
    f0 = F(p, q) * FS
    th = {1: 1.0 + 0j, 2: 0.3j, 3: -0.2 + 0.1j}
    t = _table(th, L)
    bound = 2 * sum(abs(c) for c in th.values()) / (math.pi ** 2 * 39.5)
    assert C.max_line_error(O.wavetable_oscillator(t, f0, FS, q, interpolation="linear"),
                            M.wavetable_model(th, L, "linear", f0, FS, images=40), q) <= bound
    e = [C.max_line_error(O.wavetable_oscillator(t, f0, FS, q, interpolation="hold"),
                          M.wavetable_model(th, L, "hold", f0, FS, images=k), q) for k in (10, 40, 160)]
    assert e[0] > e[1] > e[2] and e[2] <= 6 / (math.pi * 160)


# ------------------------------------------------------------------------------------------------------- D-7
@pytest.mark.parametrize("kind,duty,order", [("saw", None, 1), ("square", None, 1), ("pulse", F(1, 4), 1),
                                             ("triangle", None, 2)])
def test_d7_folded_series_converges_to_sampled_lines(kind, duty, order):
    """The folded closed-form series approaches the device's exact lines as the order grows. The error falls as
    1/M in the number M of complete fold pairs for both classes: a jump-class line pairs to terms of order
    1/(m^2 q^2), and a kink-class line has terms of that order directly; the tail over m > M is of order 1/M."""
    kw = {"duty": duty} if duty else {}
    x = O.naive_wave(kind, F0, FS, Q, **kw)
    e = [folded_series_error(kind, x, duty, kmax=m * Q + Q // 2) for m in (4, 16, 64)]
    assert e[0] > e[1] > e[2]
    assert e[0] / e[2] > 16 / 3


# ------------------------------------------------------------------------------------------------------- D-8
def test_m1_pulse_duty_ignored():
    x = O.naive_wave("pulse", F0, FS, Q, duty=F(1, 4))
    good = M.sampled_model(series.pulse_waveform(F(1, 4)).sample(Q), P, FS, "pulse")
    bad = M.sampled_model(series.pulse_waveform(F(1, 2)).sample(Q), P, FS, "pulse")
    assert C.max_line_error(x, good, Q) <= TOL < 0.1 < C.max_line_error(x, bad, Q)


def test_m2_triangle_decay_order():
    """Design amendment 1: this triangle has no sign alternation (c_k = 8/(pi k)^2 > 0), so the mutation is a wrong
    decay order (1/k instead of 1/k^2)."""
    x = C.band_limited_device("triangle", F0, Q)
    m = M.band_limited_model("triangle", F0, FS)
    bad = [folding.component(c.frequency, 8 / (math.pi ** 2 * (c.frequency / F0)), c.origin) for c in m.components]
    assert C.max_line_error(x, m, Q) <= TOL
    m.components = bad
    assert C.max_line_error(x, m, Q) > 0.01


def test_m3_fm_integration_constant_dropped():
    q = 512
    fc, fm = F(41, q) * FS, F(7, q) * FS
    x = O.fm_oscillator(fc, fm, 5 * fm, FS, q, modulator_phase_turns=F(1, 8))
    bad = M._sideband_model(series.pm_sidebands(fc, fm, 5, modulator_phase_rad=2 * math.pi / 8), "FM", {})
    assert C.max_line_error(x, M.fm_model(fc, fm, 5 * fm, modulator_phase_rad=2 * math.pi / 8), q) <= TOL
    assert C.max_line_error(x, bad, q) > 0.1


def test_m4_reflection_below_zero_without_conjugation():
    q = 512
    fc, fm = F(41, q) * FS, F(7, q) * FS
    ss = series.pm_sidebands(fc, fm, 5, carrier_phase_rad=0.7)
    x = float(1.0) * np.cos(2 * np.pi * np.arange(q) * 41 / q + 0.7 + 5 * np.sin(2 * np.pi * np.arange(q) * 7 / q))
    good = M._sideband_model(ss, "PM", {})
    bad = M.DeclaredModel("PM", [folding.component(abs(s.frequency_hz), s.amplitude, f"sideband {s.order}")
                                 for s in ss.sidebands if s.amplitude != 0], {}, {}, "mutant")
    assert C.max_line_error(x, good, q) <= TOL
    assert C.max_line_error(x, bad, q) > 1e-3


def test_m5_m6_wavetable_kernel_factor_and_hold_phase(monkeypatch):
    L, q, p = 64, 4099, 101
    f0 = F(p, q) * FS
    th = {1: 1.0 + 0j, 2: 0.3j}
    xh = O.wavetable_oscillator(_table(th, L), f0, FS, q, interpolation="hold")
    good = C.max_line_error(xh, M.wavetable_model(th, L, "hold", f0, FS, images=40), q)
    real = M.kernel_spectrum
    monkeypatch.setattr(M, "kernel_spectrum", lambda kernel, nu: 1.0 + 0j)            # M5: no kernel factor
    no_kernel = C.max_line_error(xh, M.wavetable_model(th, L, "hold", f0, FS, images=40), q)
    monkeypatch.setattr(M, "kernel_spectrum", lambda kernel, nu: complex(abs(real(kernel, nu))))   # M6: no phase
    no_phase = C.max_line_error(xh, M.wavetable_model(th, L, "hold", f0, FS, images=40), q)
    assert good < 2e-3 and no_kernel > 0.5 and no_phase > 10 * good


def test_m7_sync_ratio_ignored():
    x = O.synced_saw(F0, FS, Q, F(5, 2))
    bad = M.sampled_model(series.saw_waveform().sample(Q), P, FS, "saw")
    assert C.max_line_error(x, bad, Q) > 0.1


def test_m8_jump_convention_must_be_declared():
    """A device that takes the value after the jump (C14 'right') differs from the half-jump model on its jump
    sample; the model with the declared convention matches. f0 = fs/8 puts a sample on every jump."""
    q, p = 8, 1
    f0 = F(p, q) * FS
    x = O.naive_wave("square", f0, FS, q, convention="right")
    w = series.square_waveform()
    assert C.max_line_error(x, M.sampled_model(w.sample(q, "right"), p, FS, "square"), q) <= TOL
    assert C.max_line_error(x, M.sampled_model(w.sample(q, "half_jump"), p, FS, "square"), q) > 0.1


# ------------------------------------------------------------------------------------------------------- D-9
def _imports(rel: str) -> list[str]:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    mods = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            mods += [n.module or ""] + [f"{n.module}.{a.name}" for a in n.names]
    return mods


def test_d9_separation():
    m = _imports("src/dsp_lab/runner/oscillator_models.py")
    assert not any(x.startswith(("dsp_lab.signals", "dsp_lab.analysis.lines", "dsp_lab.analysis.aliasing")) for x in m)
    assert not any(x.startswith("dsp_lab.reference") or x.startswith("dsp_lab.runner") or x.startswith("dsp_lab.analysis")
                   for x in _imports("src/dsp_lab/signals/oscillators.py"))


def test_model_records_truncation_and_errors():
    m = M.series_model("saw", 1997, FS, 19)
    assert m.truncation["beyond_order"] == 19 and m.truncation["smoothness"] == "jump"
    assert M.pm_model(9001, 1503, 5).truncation["omitted_amplitude_bound"] < 1e-17
    with pytest.raises(ValueError):
        M.series_model("sine", 100, FS, 3)
    with pytest.raises(ValueError):
        O.naive_wave("pulse", 100, FS, 8, duty=1)
