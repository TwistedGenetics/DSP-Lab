"""PB-008 round-13 release study tools (scripts/product/twisted_tracker/pb008_r13_release.py): the facts its
measurements rest on. IDs LAB-PB008-R13-01..06; analytic references, no product code."""
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"))
import pb008_r13_release as R  # noqa: E402


@pytest.mark.parametrize("ms", [0.25, 0.5, 1.0, 2.0, 3.0, 5.0])
def test_r13_01_gain_is_the_products_raised_cosine(ms):
    """LAB-PB008-R13-01: Player::fadeGain (raised cosine), n = round(48 * ms) samples, falling from 1 to just above 0."""
    w = R.gain(ms); n = int(round(48000 * ms / 1000))
    x = (n - np.arange(n)) / n
    assert w.size == n and np.array_equal(w, 0.5 - 0.5 * np.cos(np.pi * x))
    assert w[0] == 1.0 and np.all(np.diff(w) < 0) and 0 < w[-1] <= (np.pi / n) ** 2 / 4 + 1e-12   # 1 - cos(a) <= a^2/2


def test_r13_02_hard_cut_changes_nothing_of_today():
    """LAB-PB008-R13-02: at 0 ms the candidate IS today's output: peak and 2 ms level 0 dB re today (tolerance 1e-9 dB)."""
    t = np.arange(R.PRE + R.POST) / R.SR
    o = 0.5 * np.sin(2 * np.pi * 55 * t); i = np.zeros_like(o); i[R.PRE:] = 0.3 * np.sin(2 * np.pi * 80 * t[: R.POST])
    r, x = R.measure(o, i, 0.0)
    assert abs(r["peak_re_today_db"]) < 1e-9 and abs(r["level2ms_re_today_db"]) < 1e-9
    assert np.array_equal(x[R.PRE:], i[R.PRE:])


def test_r13_03_incoming_sound_is_never_touched():
    """LAB-PB008-R13-03: candidate minus incoming = the old sound times a gain that only falls (exact, every length)."""
    rng = np.random.default_rng(1)
    o = rng.standard_normal(R.PRE + R.POST) * 0.1; i = np.zeros_like(o); i[R.PRE:] = rng.standard_normal(R.POST) * 0.1
    for L in (0.5, 2.0, 5.0):
        _, x = R.measure(o, i, L)
        w = R.gain(L)
        assert np.array_equal(x[: R.PRE], o[: R.PRE] + i[: R.PRE])
        assert np.allclose(x[R.PRE: R.PRE + w.size] - i[R.PRE: R.PRE + w.size], o[R.PRE: R.PRE + w.size] * w, atol=0)
        assert np.array_equal(x[R.PRE + w.size:], i[R.PRE + w.size:])


def test_r13_04_a_sub_note_off_clicks_hard_and_fades_with_length():
    """LAB-PB008-R13-04: a 41 Hz note cut at a crest by a note-off: the hard cut's step is >= 100 x the sine's own;
    energy added above 5 kHz falls monotonically with the release length and is below -60 dB re the note at 3 ms."""
    t = np.arange(R.PRE + R.POST) / R.SR
    o = 0.5 * np.cos(2 * np.pi * 41 * (t - R.PRE / R.SR)); i = np.zeros_like(o)
    rs = [R.measure(o, i, L)[0] for L in (0.0, 0.5, 1.0, 2.0, 3.0, 5.0)]
    assert rs[0]["step_ratio"] >= 100
    a = [r["added_hf_re_music_db_5000"] for r in rs]
    assert all(a[k + 1] < a[k] for k in range(len(a) - 1)), a
    assert a[4] < -60


@pytest.mark.parametrize("f", [55.0, 110.0, 440.0, 2000.0])
def test_r13_05_zero_crossing_frequency_estimate(f):
    """LAB-PB008-R13-05: f_est of a sine over the 20 ms before the cut, within one zero crossing (25 Hz) of f."""
    t = np.arange(R.PRE + R.POST) / R.SR
    o = np.sin(2 * np.pi * f * t + 0.3)
    assert abs(R.f_est(o) - f) <= 25.0


def test_r13_06_onsets_find_a_click_train():
    """LAB-PB008-R13-06: decaying noise bursts every 150 ms on silence: one onset per burst, each within 1 ms."""
    rng = np.random.default_rng(2)
    x = np.zeros(R.SR)
    starts = list(range(2400, R.SR - 4800, 7200))
    for s in starts:
        x[s: s + 2400] += rng.standard_normal(2400) * np.exp(-np.arange(2400) / 300) * 0.5
    on = R.onsets(x)
    assert len(on) == len(starts)
    assert all(abs(a - b) <= 48 for a, b in zip(on, starts))
