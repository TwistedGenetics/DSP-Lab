"""PB-008 round-14 study tools (scripts/product/twisted_tracker/pb008_r14_flam.py, pb008_r14_guard.py): the facts their
measurements rest on. IDs LAB-PB008-R14-01..08; analytic references, no product code (the product's slicer and Player
are exercised by the scripts themselves, against a read-only checkout, not here)."""
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"))
import pb008_r14_flam as F  # noqa: E402
import pb008_r14_guard as G  # noqa: E402

SR = 48000


def test_r14_01_flam_event_is_old_times_falling_gain_plus_untouched_incoming():
    """LAB-PB008-R14-01: at a slice point the carried part is the old sound times the release gain; the incoming sound is
    never changed; at 0 ms nothing is carried (exact)."""
    rng = np.random.default_rng(3)
    x = rng.standard_normal(SR) * 0.1
    a, b = 1000, 6000
    inc = rng.standard_normal(SR) * 0.1
    r0 = F.event(x, a, b, inc, 0.0)
    assert r0["carried_db"] < -250 and r0["g_att_db"] == -120.0
    w = F.r13.gain(2.0)
    car = x[b: b + w.size] * w
    e_new = np.sum(inc[: F.W10] ** 2)
    r2 = F.event(x, a, b, inc, 2.0)
    assert r2["carried_db"] == pytest.approx(10 * np.log10(np.sum(car ** 2) / e_new), abs=1e-9)


def test_r14_02_onset_after_cut_found_at_a_known_rise():
    """LAB-PB008-R14-02: the relative-rise onset finds a step from 0.01 to 0.5 placed 3 ms after the cut, to the sample;
    nothing when there is no +6 dB rise."""
    pre = np.full(480, 0.01)
    after = np.full(F.W20, 0.01); after[144:] = 0.5
    assert F.attack(after, pre) == 144
    assert F.attack(np.full(F.W20, 0.015), pre) is None


def test_r14_03_guard_gain_falls_to_zero_at_the_end_and_obeys_the_cap():
    """LAB-PB008-R14-03: the joint study's guard: raised cosine over G ms (at most a quarter of the played length),
    monotonic, last sample exactly 0."""
    g = F.guard_gain(48000, 2.0)
    assert g.size == 96 and np.all(np.diff(g) <= 0) and g[-1] == pytest.approx(0.0, abs=1e-15) and g[0] > 0.99
    assert F.guard_gain(100, 2.0).size == 25


def test_r14_04_joint_dip_of_a_constant_tail_is_the_raised_cosine_energy():
    """LAB-PB008-R14-04: on a constant level the dip's energy is the mean of the squared gain. With
    g_k = (1 + cos(pi k / n)) / 2, k = 1..n: sum cos(pi k / n) = -1 and sum cos(2 pi k / n) = 0, so the mean is exactly
    3/8 - 1/(2n) (n = 96: -4.3204 dB; -4.26 dB as n grows). Tolerance 1e-9 dB."""
    g = F.guard_gain(48000, 2.0)
    n = g.size
    dip = 10 * np.log10(np.mean(g ** 2))
    assert dip == pytest.approx(10 * np.log10(3 / 8 - 1 / (2 * n)), abs=1e-9)


def test_r14_05_end_of_note_is_where_it_and_its_continuation_part():
    """LAB-PB008-R14-05: the end sample is the last sample before the note and the same sound carrying on differ."""
    xc = np.sin(np.arange(4000) * 0.01)
    x0 = xc.copy(); x0[2500:] = 0.0
    assert G.end_of(x0, xc) == 2499 - (1 if abs(xc[2500]) <= 1e-7 else 0)


def test_r14_06_metrics_zero_change_for_identical_renders():
    """LAB-PB008-R14-06: a guard that changes nothing reports no changed energy and the same step as off."""
    rng = np.random.default_rng(5)
    xc = rng.standard_normal(6000) * 0.1
    x0 = xc.copy(); x0[4000:] = 0.0
    m = G.metrics(x0, x0, xc)
    assert m["changed_energy_db"] is None and m["end_sample"] == 3999


def test_r14_07_metrics_see_a_faded_end():
    """LAB-PB008-R14-07: fading the last 96 samples of a 1 kHz tone ending at a crest lowers the end step by > 20 dB."""
    n = 4800
    full = 0.5 * np.cos(2 * np.pi * 1000 * (np.arange(n + 2400) - (n - 1)) / SR)
    x0 = full.copy(); x0[n:] = 0.0
    x = x0.copy(); x[n - 96: n] *= F.guard_gain(n, 2.0)
    m0, m1 = G.metrics(x0, x0, full), G.metrics(x, x0, full)
    assert m1["end_step_re_peak_db"] < m0["end_step_re_peak_db"] - 20
    assert m1["changed_energy_db"] is not None and m1["changed_energy_db"] < -20


def test_r14_08_edge_thresholds_are_round_13s():
    """LAB-PB008-R14-08: the `edge` thresholds are -60 dBFS value and -40 dBFS a sample (round 13, provisional)."""
    assert F.EDGE_VALUE == pytest.approx(1e-3) and F.EDGE_STEP == pytest.approx(1e-2)
