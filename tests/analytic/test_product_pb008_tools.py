"""PB-008 round-12 study tools (scripts/product/twisted_tracker): the facts the measurements rest on."""
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"))
import pb008_listening as L  # noqa: E402
import pb008_material as M  # noqa: E402
import pb008_study as S  # noqa: E402


@pytest.mark.parametrize("cand", ["cosine_0p5ms", "cosine_1ms", "cosine_5ms", "linear_2ms"])
def test_product_window_is_the_products_fade_gain(cand):
    """Player::fadeGain: x = fadeOut / fadeLen counted down from fadeLen; linear x, or 0.5 - 0.5 cos(pi x)."""
    w = S.product_window(cand); n = S.tail_len(cand)
    assert w.size == n == int(round(S.SR * S.MS[cand] / 1000))
    x = (n - np.arange(n)) / n
    want = x if cand.startswith("linear") else 0.5 - 0.5 * np.cos(np.pi * x)
    assert np.array_equal(w, want)
    assert w[0] == 1.0 and np.all(np.diff(w) < 0) and w[-1] > 0


def test_hard_cut_has_no_tail():
    assert S.tail_len("hard_cut") == 0 and S.product_window("hard_cut").size == 0


def test_materials_are_deterministic_and_start_at_zero():
    a, b = M.materials(), M.materials()
    assert all(np.array_equal(a[k], b[k]) for k in a)
    for k, v in a.items():
        assert v[0] == 0, k
        assert int(np.max(np.abs(v))) == 26214, k          # 0.8 of full scale, the same for every material
    assert a["SUBNZ"][-1] > 20000                            # meant to end away from zero
    assert a["SUB"][-1] == 0 and a["CYM"][-1] == 0


def test_hf_measure_sees_a_step_and_not_a_slow_fade():
    t = np.arange(48000) / 48000
    x = 0.5 * np.sin(2 * np.pi * 55 * t + 1.0)
    hard = x.copy(); hard[24000:] = 0
    soft = x.copy(); n = 240; soft[24000:] = 0
    soft[24000: 24000 + n] = x[24000: 24000 + n] * S.product_window("cosine_5ms")
    assert S.db(S.hf(hard, 24000, 5000), S.hf(soft, 24000, 5000)) > 40


def test_listening_writer_refuses_to_clip(tmp_path):
    with pytest.raises(ValueError):
        L.wav16(str(tmp_path / "x.wav"), np.array([0.0, 1.0, 0.0]))


def test_silent_ends_check():
    x = np.zeros(4800); x[2000:2800] = 0.5
    assert L.silent_ends(x)
    y = x.copy(); y[-1] = 0.3
    assert not L.silent_ends(y)
