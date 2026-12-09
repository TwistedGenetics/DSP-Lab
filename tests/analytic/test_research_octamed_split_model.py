"""Round 13 experimental OctaMED split-channel model (scripts/research/octamed_split_model.py): the documented facts
it encodes, and its defining property. IDs LAB-OMED-R13-01..04; analytic references only."""
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "research"))
import octamed_split_model as M  # noqa: E402


def test_omed_r13_01_mixing_rates_are_the_documented_figures():
    """LAB-OMED-R13-01: NTSC clock / 227 and / 124 are within 1 Hz of the manual's 15768 Hz and 28867 Hz."""
    assert abs(M.NTSC / M.MIX_PERIOD["standard"] - 15768) < 1.0
    assert abs(M.NTSC / M.MIX_PERIOD["hq"] - 28867) < 1.0


def test_omed_r13_02_split_channels_by_mode_follow_the_v4_table():
    """LAB-OMED-R13-02: 4ch none; 5ch the 0-4 pair; 6ch adds 1-5; 7ch adds 2-6; 8ch all four pairs."""
    assert M.PAIRS == [(0, 4), (1, 5), (2, 6), (3, 7)]
    assert M.SPLIT_BY_MODE == {4: [], 5: [0], 6: [0, 1], 7: [0, 1, 2], 8: [0, 1, 2, 3]}


def test_omed_r13_03_volume_after_the_mix_keeps_the_signal_to_error_ratio():
    """LAB-OMED-R13-03: the shared volume register scales the 8-bit sum after mixing, so the signal-to-error ratio is
    the same at volume 64 and 8 (to 1e-9 dB) on a split channel."""
    x = 0.9 * np.sin(2 * np.pi * 110 * np.arange(8000) / 16000)
    def ser(v):
        L, R = M.render({0: (x, 16000, v)}, 8, seconds=0.25)
        Lf, Rf = M.render({0: (x, 16000, v)}, 8, seconds=0.25, quantise=False)
        return 10 * np.log10(np.sum((Lf + Rf) ** 2) / np.sum(((L + R) - (Lf + Rf)) ** 2))
    assert abs(ser(64) - ser(8)) < 1e-9


def test_omed_r13_04_four_channel_mode_mixes_nothing():
    """LAB-OMED-R13-04: in 4-channel mode a track plays unhalved on its own Paula channel: the output equals the 8-bit
    sample's staircase at its own rate (max abs difference 0)."""
    x = 0.5 * np.sin(2 * np.pi * 220 * np.arange(8000) / 16000)
    L, R = M.render({0: (x, 16000, 64)}, 4, seconds=0.25)
    want = M.staircase(M.load(x, False, True) / 128.0, 16000, L.size)
    assert np.array_equal(L, want) and not np.any(R)
