"""PB-008 round 16 CP3 (R3-TB3, ROUND_16.md s10): the analysis of the offline STOP-with-effects study
(scripts/product/twisted_tracker/pb008_r16_stop_effects.py) against analytic signals. IDs PB008-SFX-01..03.
The product renders themselves need the read-only product build and are not run here.
"""
from __future__ import annotations

import importlib.util
import pathlib

import numpy as np
import pytest

_P = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"
_spec = importlib.util.spec_from_file_location("pb008_r16_stop_effects", _P / "pb008_r16_stop_effects.py")
S = importlib.util.module_from_spec(_spec)
import sys  # noqa: E402
sys.path.insert(0, str(_P))
_spec.loader.exec_module(S)


def _signal(after: np.ndarray) -> np.ndarray:
    x = np.zeros(S.STOP + len(after))
    x[:S.STOP] = 0.5 * np.sin(2 * np.pi * 220 * np.arange(S.STOP) / S.SR)
    x[S.STOP:] = after
    return x


def test_pb008_sfx_01_energy_windows_start_at_stop():
    x = _signal(np.ones(S.SR))
    assert S.energy(x, 0, 5) == pytest.approx(5 * S.SR / 1000)
    assert S.energy(x, 5, 50) == pytest.approx(45 * S.SR / 1000)


def test_pb008_sfx_02_decay_time_of_an_exponential_tail():
    # the pre-STOP RMS is 0.5/sqrt(2); a tail starting at that RMS falling 60 dB in 1.0 s
    n = 3 * S.SR
    rms0 = 0.5 / np.sqrt(2)
    tail = rms0 * np.sqrt(2) * np.sin(2 * np.pi * 220 * np.arange(n) / S.SR) * 10 ** (-3 * np.arange(n) / S.SR)
    d = S.decay_ms(_signal(tail))
    assert d is not None and 980 <= d <= 1020      # 10 ms windows


def test_pb008_sfx_03_a_cut_has_no_decay():
    assert S.decay_ms(_signal(np.zeros(S.SR))) is None
