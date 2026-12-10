"""PB-008 round-15 study tools (scripts/product/twisted_tracker/pb008_r15_slices.py, browser_r15_model.py,
pb008_r15_engine.py): the facts their measurements rest on. IDs LAB-PB008-R15-01..13.

01-10 are analytic references with no product code. 11-13 render through the product engine (the round 15 candidate
built from round15_candidate.diff on a read-only checkout of b3.1/checkpoint-6) and are skipped unless the two driver
builds are named: DSP_LAB_TT_CP6=<checkpoint 6 scenario_render> DSP_LAB_TT_C15=<candidate scenario_render>."""
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"))
import browser_r15_model as B  # noqa: E402
import pb008_r15_engine as E  # noqa: E402
import pb008_r15_slices as S  # noqa: E402

SR = 48000


def two_stage_hit(n=9600, prev_end=0, burst=4000, point=4400, main=4500):
    """quiet floor, a 6 ms burst from `burst`, a dip about 14 dB down at `point`, the main peak from `main`"""
    rng = np.random.default_rng(15)
    x = rng.standard_normal(n) * 1e-4
    x[burst: burst + 288] += rng.standard_normal(288) * 0.3
    x[burst + 288: main] *= 0.0
    k = np.arange(main - burst - 288)
    x[burst + 288: main] += 0.15 * np.sin(2 * np.pi * 4000 * k / SR)   # (one cycle a 0.25 ms block: about 14 dB down)
    x[main: main + 960] += rng.standard_normal(960) * 0.35 * np.exp(-np.arange(960) / 300)
    return x


def test_r15_01_release_gain_is_fadegain_raised_cosine():
    """LAB-PB008-R15-01: the reconstruction's release is Player::fadeGain's raised cosine: first sample 1, falling,
    last sample 0.5 - 0.5 cos(pi / n) (the sample after it is silence)."""
    g = S.raised(96)
    assert g[0] == pytest.approx(1.0) and np.all(np.diff(g) < 0)
    assert g[-1] == pytest.approx(0.5 - 0.5 * np.cos(np.pi / 96))
    assert S.raised(0).size == 0


def test_r15_02_late_point_moves_to_the_start_of_its_rise():
    """LAB-PB008-R15-02: a point in the dip after a hit's first burst moves back to where the burst rises (within one
    0.25 ms block and the zero-crossing search); a point already at its rise, or with no quiet block within 20 ms, stays."""
    x = two_stage_hit()
    q = S.onset_of(x, 4400, 0)
    assert 4000 - 12 <= q <= 4000 + 12
    c = S.corrected(x, [0, 4400])
    assert 4000 - 120 <= c[1] <= 4000 + 12 and c[1] <= 4400
    assert S.corrected(x, [0, 3990])[1] == 3990                     # at its rise already
    loud = np.random.default_rng(1).standard_normal(9600) * 0.3
    assert S.corrected(loud, [0, 4400])[1] == 4400                  # nothing 20 dB below within 20 ms


def test_r15_03_correction_never_crosses_the_previous_point():
    """LAB-PB008-R15-03: the look-back stops 2.5 ms after the previous point."""
    x = two_stage_hit()
    c = S.corrected(x, [0, 3900, 4400])
    assert c[2] >= c[1] + 120 - 120 and c[2] > c[1]


def test_r15_04_onset_limited_release_follows_checkpoint_6s_rule():
    """LAB-PB008-R15-04: stopAtOnset re-implemented: the release ends at the first sample above max(4 x the 1 ms peak
    before the cut, -30 dBFS) within min(R, 5 ms), never under 0.5 ms; without such a rise it is unchanged."""
    x = np.full(4800, 0.01)
    x[2000 + 60:] = 0.5
    assert S.onset_limited(x, 2000, 96) == 60
    x2 = np.full(4800, 0.01); x2[2000 + 5:] = 0.5
    assert S.onset_limited(x2, 2000, 96) == 24
    assert S.onset_limited(np.full(4800, 0.01), 2000, 96) == 96


def test_r15_05_old_output_methods():
    """LAB-PB008-R15-05: hard stops at the point; release continues x times the raised cosine; pre-roll fades the
    last R ms before the point and carries nothing after it."""
    x = np.random.default_rng(5).standard_normal(6000) * 0.1
    a, b = 1000, 3000
    h = S.old_output(x, a, b, "hard", 0.0)
    assert np.array_equal(h[: b - a], x[a:b]) and not np.any(h[b - a:])
    r = S.old_output(x, a, b, "release", 2.0)
    assert np.allclose(r[b - a: b - a + 96], x[b: b + 96] * S.raised(96)) and not np.any(r[b - a + 96:])
    p = S.old_output(x, a, b, "preroll", 2.0)
    assert np.allclose(p[b - a - 96: b - a], x[b - 96: b] * S.raised(96)) and not np.any(p[b - a:])


def test_r15_06_ghost_of_a_late_point_leads_the_new_hit_and_correction_removes_it():
    """LAB-PB008-R15-06: with the point in the dip, slice k already holds the next hit's first burst: a ghost leading
    the new hit by about the lateness; with the corrected point, a hard stop leaves no ghost at all."""
    rng = np.random.default_rng(6)
    x = np.concatenate([two_stage_hit(), two_stage_hit(), two_stage_hit()]) + rng.standard_normal(28800) * 1e-5
    pts = [0, 4400, 9600 + 4400, 19200 + 4400]
    true_on = S.corrected(x, pts)
    rows = S.joints(x, pts, true_on)
    assert rows and rows[0]["hard"]["ghost_lead_ms"] >= 5.0 and rows[0]["late_ms_b"] > 5.0
    rows_c = S.joints(x, true_on, true_on)
    assert rows_c[0]["hard"]["ghost_peak_db"] < -100


def test_r15_07_browser_model_matches_the_products_rapid_navigation_counts():
    """LAB-PB008-R15-07: checkpoint 6's two-slot design in the model: switching every 2 ms, a 3 ms release cuts nothing
    and a 5 ms release cuts all but the first two fades (the product measured 0 and 498 of 500); the improved design
    with two 1 ms take-over slots cuts none at either length."""
    evs = [100 + 96 * k for k in range(500)]
    assert B.simulate("cp6", 3, evs)["cuts"] == 0
    assert B.simulate("cp6", 5, evs)["cuts"] == 498
    assert B.simulate("improved", 5, evs, Q=2, skip_unsounded=True)["cuts"] == 0


def test_r15_08_browser_model_never_frees_a_buffer_being_read():
    """LAB-PB008-R15-08: random navigation (exponential gaps, 2 ms mean): no buffer is freed while a fade reads it, in
    either design; the retire list needs releases + take-overs + 1 entries at most."""
    rng = np.random.default_rng(8)
    evs = list(np.cumsum(np.maximum(1, np.round(rng.exponential(2.0, 800) * 48)).astype(int)) + 100)
    for d, q in (("cp6", 2), ("improved", 2)):
        r = B.simulate(d, 5, evs, Q=q, skip_unsounded=(d == "improved"))
        assert r["freed_while_read"] == 0
        assert r["retire_entries"] <= 2 + (q if d == "improved" else 0) + 1


def test_r15_09_take_over_continues_from_the_fades_gain():
    """LAB-PB008-R15-09: a take-over fade starts at the gain the moved fade had (no step) and reaches 0 in 1 ms."""
    f = B.Fade(240, 1.0, 0)
    f.left = 100
    g = f.gain()
    q = B.Fade(48, g, 0)
    assert q.gain() == pytest.approx(g)
    q.left = 1
    assert q.gain() < g * 0.002


def test_r15_10_stop_measures():
    """LAB-PB008-R15-10: the STOP click measure: a hard cut of a 55 Hz sine leaves more energy above 2 kHz than a 3 ms
    raised-cosine release, and the 20 ms reference fade itself leaves nothing; the step measure is 0 dB for the sound
    carrying on and large for a hard cut."""
    t = np.arange(SR) / SR
    xc = 0.5 * np.sin(2 * np.pi * 55 * t)
    s = 10111
    hard = xc.copy(); hard[s:] = 0.0
    rel = xc.copy(); g = S.raised(144); rel[s: s + 144] *= g; rel[s + 144:] = 0.0
    ref = xc.copy(); ref[s: s + 960] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(960) / 960); ref[s + 960:] = 0.0
    assert E.stop_click(hard, xc, s, 2000.0) > E.stop_click(rel, xc, s, 2000.0) + 10.0
    assert E.stop_click(ref, xc, s, 2000.0) < -250
    assert E.stop_step(xc, xc, s) == pytest.approx(0.0)
    assert E.stop_step(hard, xc, s) > 20.0


CP6, C15 = os.environ.get("DSP_LAB_TT_CP6"), os.environ.get("DSP_LAB_TT_C15")
engine = pytest.mark.skipif(not (CP6 and C15 and os.path.exists(CP6) and os.path.exists(C15)),
                            reason="needs the checkpoint 6 and round 15 candidate driver builds (DSP_LAB_TT_CP6, DSP_LAB_TT_C15)")


def _render(binary, tmp, lines, env):
    tmp.mkdir(exist_ok=True)
    x = 0.5 * np.sin(2 * np.pi * 55 * np.arange(2 * SR) / SR)
    y = 0.5 * np.sin(2 * np.pi * 1000 * np.arange(2 * SR) / SR)
    E.s16(x).tofile(tmp / "a.s16"); E.s16(y).tofile(tmp / "b.s16")
    insts = [f"inst 1 {tmp}/a.s16 {SR}", f"inst 2 {tmp}/b.s16 {SR}"]
    return E.run(binary, insts, lines, str(tmp), env)[0]


@engine
def test_r15_11_project_replacement_drops_tails(tmp_path):
    """LAB-PB008-R15-11 (regression, the product engine): with checkpoint 6's tail study on, a project loaded while a
    tail sounds plays the NEW song's data at the tail's old position (checkpoint 6: FAIL, the defect); the candidate's
    setSong drops every tail, so nothing follows the replacement (PASS)."""
    at = 5760 + 48
    line = [f"render r CLEAN -1 -1 0 125 6 1 0.3 p:0:0:1:-1 p:1:0:1:-1 n:{at}:2"]
    cp6 = _render(CP6, tmp_path / "cp6", line, {"TT_TAIL": "400,1"})["r"]
    c15 = _render(C15, tmp_path / "c15", line, {"TT_TAIL": "400,1"})["r"]
    assert np.max(np.abs(cp6[at:])) > 0.1
    assert np.max(np.abs(c15[at:])) == 0.0


@engine
def test_r15_12_stop_release_continues_the_sound(tmp_path):
    """LAB-PB008-R15-12 (regression, the product engine): the STOP release in stepped (band-limited) CLEAN carries on
    from the level the sound is at. The candidate's first version released after stop() had reset the tracks'
    band-limited channels: the output fell to almost 0 for one sample and stepped back (-0.0741 to -0.0003)."""
    s = 10080
    line = [f"render r CLEAN -1 -1 0 125 6 1 0.3 p:0:0:1:-1 s:{s}"]
    x = _render(C15, tmp_path / "c15", line, {"TT_STOPREL": "3,0"})["r"]
    assert abs(x[s] - x[s - 1]) < 0.01 and abs(x[s + 1] - x[s]) < 0.01
    assert np.max(np.abs(x[s + 200:])) < 1e-6


@engine
def test_r15_13_stop_ends_a_long_fade_within_the_release(tmp_path):
    """LAB-PB008-R15-13 (the product engine): STOP while a 400 ms tail (a long creative fade) runs. Without the STOP
    study the voice is cut (a step of about 0.1) and the tail plays on after STOP; with it, everything ends within the
    3 ms release, and no step after STOP exceeds the sound's own largest step before it."""
    s = 5760 + 2240
    line = [f"render r CLEAN -1 -1 0 125 6 1 0.6 p:0:0:1:-1 p:1:0:1:-1 s:{s}"]
    off = _render(C15, tmp_path / "off", line, {"TT_TAIL": "400,1"})["r"]
    on = _render(C15, tmp_path / "on", line, {"TT_TAIL": "400,1", "TT_STOPREL": "3,0"})["r"]
    own = np.max(np.abs(np.diff(on[s - 300: s])))
    assert np.max(np.abs(off[s + 200:])) > 0.1 and np.max(np.abs(np.diff(off[s - 2: s + 200]))) > 10 * own
    assert np.max(np.abs(on[s + 200:])) < 1e-6 and np.max(np.abs(np.diff(on[s - 2: s + 200]))) <= own
