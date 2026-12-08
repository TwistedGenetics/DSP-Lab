"""Discontinuity, dropout, retrigger and render-comparison measurements (dsp_lab.analysis.discontinuity): LAB-CLK
tests T-1 .. T-9 with mutations. All fixtures are synthetic and deterministic (a decaying, pitch-dropping sine as a
generic kick-style test tone; no product audio). Expected values are constructed: the inserted step, the cut voice's
value, the fade law."""
from __future__ import annotations

import math

import numpy as np
import pytest

from dsp_lab.analysis import discontinuity as D
from dsp_lab.errors import MeasurementError

FS = 48000
N = np.arange(FS)


def kick(t0: int, n: int = FS) -> np.ndarray:
    t = (np.arange(n) - t0) / FS
    y = 0.8 * np.sin(2 * np.pi * (50 * t + 5 * (1 - np.exp(-30 * t)))) * np.exp(-6 * t)
    return np.where(t < 0, 0.0, y)


T0, T1 = 4800, 7800
TEMPLATE = kick(0, 24000)


def renders() -> dict[str, np.ndarray]:
    hard = kick(T0)
    hard[T1:] = kick(T1)[T1:]
    fade = np.ones(FS)
    L = 96
    fade[T1:T1 + L] = 0.5 * (1 + np.cos(np.pi * np.arange(L) / L))
    fade[T1 + L:] = 0.0
    return {"hard": hard, "faded": kick(T0) * fade + kick(T1), "poly": kick(T0) + kick(T1)}


def test_t1_smooth_signals_have_no_events():
    """A sine stays at score ~1 (the 97th percentile is the scale); Gaussian noise far below the threshold."""
    assert D.scan(0.5 * np.sin(2 * np.pi * 440 * N / FS), FS)["max_score"] <= 1.05
    r = D.scan(0.1 * np.random.default_rng(1).standard_normal(10 * FS), FS)
    assert r["events"] == [] and r["max_score"] < 3.0


@pytest.mark.parametrize("step", [0.01, 0.1, -0.3])
def test_t2_inserted_step_is_located_and_sized(step):
    x = 0.5 * np.sin(2 * np.pi * 440 * N / FS)
    x[20000:] += step
    ev = D.scan(x, FS)["events"]
    assert len(ev) == 1 and ev[0]["sample"] == 20000 and ev[0]["class"] == D.WITHIN
    # the prediction error is the step plus the signal's own curvature, which the local scale bounds
    assert abs(ev[0]["step"] - step) <= 1.05 * ev[0]["local_scale"] < 2e-3


def test_t3_heritage_texture_is_not_an_event_but_an_isolated_jump_is():
    """8-bit, held (6x) playback of a sine: its own steps set the scale, so nothing is reported and the texture is
    described; a jump larger than the texture is still found; a jump inside the texture's own step size is not
    separable by this statistic (documented limit)."""
    h = np.round(32 * np.sin(2 * np.pi * 440 * (N // 6 * 6) / FS)) / 128
    r = D.scan(h, FS)
    assert r["events"] == [] and r["texture"]["held_sample_fraction"] > 0.8 and r["texture"]["distinct_levels"] <= 65
    big = h.copy()
    big[20000:] += 0.5
    ev = D.scan(big, FS)["events"]
    assert [e["sample"] for e in ev] == [20000]
    small = h.copy()
    small[20001:] += 1 / 128                      # one quantisation level: inside the texture
    assert D.scan(small, FS)["events"] == []


def test_t4_onset_stop_and_dropout_classes():
    one = kick(T0)
    ev = D.scan(one, FS)["events"]
    assert [(e["class"], e["sample"]) for e in ev] == [(D.ONSET, T0 + 1)]
    cut = 0.5 * np.sin(2 * np.pi * 440 * N / FS)
    cut[30000:] = 0.0
    assert D.scan(cut, FS)["events"][-1]["class"] == D.STOP
    d = 0.5 * np.sin(2 * np.pi * 440 * N / FS)
    d[10000:10100] = 0.0
    r = D.scan(d, FS)
    assert len(r["dropouts"]) == 1 and r["dropouts"][0]["first_sample"] == 10000
    assert r["dropouts"][0]["duration_ms"] == pytest.approx(100 / 48, rel=1e-12)
    assert D.scan(one, FS)["dropouts"] == []      # silence before a hit is not a dropout


def test_t5_retrigger_hard_cut_faded_and_overlapping():
    """Hard cut: cut_fraction 1 and the step equals minus the old voice's value; 2 ms fade: no step, old voice
    fading; overlap: old voice untouched."""
    old = float(TEMPLATE[T1 - T0])
    r = {k: D.retrigger(v, FS, [T0, T1], TEMPLATE)["retriggers"][0] for k, v in renders().items()}
    assert r["hard"]["old_voice_expected"] == pytest.approx(old, rel=1e-12)
    assert r["hard"]["cut_step"] == pytest.approx(-old, rel=1e-9) and r["hard"]["cut_fraction"] == pytest.approx(1.0)
    assert r["hard"]["old_voice_remaining_1ms"] == pytest.approx(0.0, abs=1e-9)
    assert abs(r["faded"]["cut_fraction"]) < 1e-9
    assert 0.2 < r["faded"]["old_voice_remaining_1ms"] < 0.9 and r["faded"]["old_voice_remaining_5ms"] < 1e-9
    assert abs(r["poly"]["cut_fraction"]) < 1e-9
    assert r["poly"]["old_voice_remaining_1ms"] == pytest.approx(1.0) and r["poly"]["old_voice_remaining_5ms"] == \
        pytest.approx(1.0)


def test_t6_at_triggers_reports_each_trigger():
    s = D.scan(renders()["hard"], FS)
    rows = D.at_triggers(s, [T0 / FS, T1 / FS, 0.9])
    assert [r["class"] for r in rows] == [D.ONSET, D.WITHIN, None]


def test_t7_render_comparison():
    r = renders()
    same = D.compare(r["hard"], r["hard"].copy(), FS)
    assert same["bit_exact"] and same["difference_re_reference_db"] == -math.inf and same["differing_samples"] == 0
    c = D.compare(r["hard"], r["faded"], FS)
    assert not c["bit_exact"] and c["first_difference_sample"] == T1 and c["differing_samples"] == 96
    late = np.concatenate([np.zeros(7), r["hard"]])[:FS]
    lag = D.compare(r["hard"], late, FS, max_lag=16)
    assert lag["lag_samples"] == 7 and lag["identical_over_compared_span"] and not lag["bit_exact"]
    assert D.compare(r["hard"], late, FS)["lag_samples"] == 0
    lsb = r["hard"].copy()
    lsb[1234] += 2.0 ** -15
    one = D.compare(r["hard"], lsb, FS)
    assert one["differing_samples"] == 1 and one["max_abs_difference"] == pytest.approx(2.0 ** -15)


def test_t8_errors_and_no_verdict():
    for bad in (np.zeros((10, 2)), np.zeros(4), np.array([0.0] * 9 + [np.nan])):
        with pytest.raises(MeasurementError):
            D.scan(bad, FS)
    with pytest.raises(MeasurementError):
        D.retrigger(kick(T0), FS, [T1, T0], TEMPLATE)

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                assert k != "verdict" and (not isinstance(v, str) or v not in ("PASS", "FAIL", "defect"))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    r = renders()
    walk(D.scan(r["hard"], FS))
    walk(D.retrigger(r["hard"], FS, [T0, T1], TEMPLATE))
    walk(D.compare(r["hard"], r["faded"], FS))


# ---------------------------------------------------------------------------------------------- T-9 mutations
def test_m1_median_scale_would_flag_heritage_texture(monkeypatch):
    """With the median as the scale (the first draft), held 8-bit playback is reported as one giant event."""
    monkeypatch.setattr(D, "SCALE_PERCENTILE", 50.0)
    h = np.round(32 * np.sin(2 * np.pi * 440 * (N // 6 * 6) / FS)) / 128
    assert D.scan(h, FS)["events"] != []


def test_m2_first_difference_statistic_would_flag_a_plain_sine(monkeypatch):
    """A first-difference statistic (no linear prediction) cannot tell a slope from a jump: a step riding on a
    sine is then sized wrongly."""
    monkeypatch.setattr(D, "prediction_error", lambda x: np.concatenate([[0.0], np.diff(x)]))
    x = 0.5 * np.sin(2 * np.pi * 440 * N / FS)
    x[20000:] += 0.01
    ev = D.scan(x, FS)["events"]
    assert not ev or abs(ev[0]["step"] - 0.01) > 1e-3


def test_m3_retrigger_without_removing_the_new_hit(monkeypatch):
    """If the new hit's own onset were left in, an overlapping (clean) retrigger would show a spurious cut."""
    clean = renders()["poly"]
    good = D.retrigger(clean, FS, [T0, T1], TEMPLATE)["retriggers"][0]["cut_fraction"]
    bad = D.retrigger(clean, FS, [T0, T1], np.concatenate([[0.0], TEMPLATE[1:] * 0.0]))["retriggers"]
    assert abs(good) < 1e-9 and (not bad or bad[0]["cut_fraction"] is None or abs(bad[0]["cut_fraction"]) > 1e-3)


def test_m4_comparison_must_not_hide_length_changes():
    r = renders()["hard"]
    c = D.compare(r, r[:-10], FS)
    assert c["identical_over_compared_span"] and not c["bit_exact"] and not c["length_equal"]


def test_t10_command_line_tool_end_to_end(tmp_path):
    """scripts/product/audio_check.py on WAV files: clicks with triggers, retrigger, compare, golden manifest."""
    import importlib.util
    import json
    import sys
    from pathlib import Path

    from dsp_lab.io import write_wav_float32
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("audio_check_t", root / "scripts" / "product" / "audio_check.py")
    tool = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = tool
    spec.loader.exec_module(tool)
    r = renders()
    for k, v in r.items():
        write_wav_float32(str(tmp_path / f"{k}.wav"), v, FS)
    write_wav_float32(str(tmp_path / "hit.wav"), TEMPLATE, FS)
    trig = f"{T0 / FS},{T1 / FS}"
    assert tool.main(["clicks", str(tmp_path / "hard.wav"), "--triggers", trig, "--json", str(tmp_path / "c.json")]) == 0
    c = json.loads((tmp_path / "c.json").read_text())["channels"][0]
    assert [x["class"] for x in c["at_triggers"]] == [D.ONSET, D.WITHIN]
    out = {}
    for k in r:
        assert tool.main(["retrigger", str(tmp_path / f"{k}.wav"), "--template", str(tmp_path / "hit.wav"),
                          "--triggers", trig, "--json", str(tmp_path / f"r_{k}.json")]) == 0
        out[k] = json.loads((tmp_path / f"r_{k}.json").read_text())["channels"][0]["retriggers"][0]["cut_fraction"]
    assert out["hard"] == pytest.approx(1.0, abs=1e-5) and abs(out["faded"]) < 1e-5 and abs(out["poly"]) < 1e-5
    assert tool.main(["compare", str(tmp_path / "hard.wav"), str(tmp_path / "hard.wav"), "--fail-above-db", "-120",
                      "--json", str(tmp_path / "m.json")]) == 0
    assert tool.main(["compare", str(tmp_path / "hard.wav"), str(tmp_path / "faded.wav"), "--fail-above-db", "-120",
                      "--json", str(tmp_path / "m2.json")]) == 1
    man = str(tmp_path / "golden.json")
    wavs = [str(tmp_path / "hard.wav"), str(tmp_path / "poly.wav")]
    assert tool.main(["golden", "record", *wavs, "--manifest", man]) == 0
    assert tool.main(["golden", "record", *wavs, "--manifest", man]) == 2          # never overwritten
    assert tool.main(["golden", "verify", *wavs, "--manifest", man]) == 0
    write_wav_float32(str(tmp_path / "poly.wav"), r["faded"], FS)
    assert tool.main(["golden", "verify", *wavs, "--manifest", man]) == 1


# ---- T-10: repeated-hit steps (the drum-retrigger mechanism: envelope reset on a running oscillator) ----

def _ringing(reset: str, n_hits: int = 6, gap: int = 4235) -> tuple[np.ndarray, list[int]]:
    """A decaying 82 Hz sine hit repeatedly. reset = "envelope": the envelope jumps back to 1 while the phase runs on
    (a jump of (1 - env) * sine); "restart": the old voice fades over 2 ms and the new one starts at phase 0."""
    hits = [4800 + k * gap for k in range(n_hits)]
    n = hits[-1] + 20000
    t = np.arange(n) / FS
    y = np.zeros(n)
    if reset == "envelope":
        env = np.zeros(n)
        for h in hits:
            env[h:] = np.exp(-(np.arange(n - h)) / (0.25 * FS))
        y = np.where(np.arange(n) >= hits[0], np.sin(2 * np.pi * 82 * (t - hits[0] / FS)), 0.0) * env
    else:
        for i, h in enumerate(hits):
            m = np.arange(n - h)
            v = np.sin(2 * np.pi * 82 * m / FS) * np.exp(-m / (0.25 * FS))
            if i + 1 < len(hits):
                L = 96
                g = np.ones(m.size)
                c = hits[i + 1] - h
                g[c:c + L] = 1 - np.arange(L) / L
                g[c + L:] = 0
                v = v * g
            y[h:] += v
    return y, hits


def test_t10_envelope_reset_on_running_oscillator_is_measured_and_predicted():
    y, hits = _ringing("envelope")
    r = D.repeat_hit_steps(y, hits)
    assert r["first_hit_from_silence"]
    # constructed expectation: the jump at hit k is (1 - env_before) * |sin(phase)|, plus at most one onset step
    gap = hits[1] - hits[0]
    env_before = math.exp(-gap / (0.25 * FS))
    for k, step in enumerate(r["repeat_steps"], start=1):
        phase = 2 * np.pi * 82 * (hits[k] - hits[0]) / FS
        expected = (1 - env_before) * abs(math.sin(phase))
        assert abs(step - expected) <= 1.2 * r["first_hit_onset_step"]
    assert r["worst_step_over_onset"] > 10


def test_t10_restart_with_faded_tail_has_onset_sized_steps():
    y, hits = _ringing("restart")
    r = D.repeat_hit_steps(y, hits)
    assert r["worst_step_over_onset"] < 2.0
    # the two engines differ by an order of magnitude on the same pattern
    assert D.repeat_hit_steps(_ringing("envelope")[0], hits)["worst_step_over_onset"] > 5 * r["worst_step_over_onset"]


def test_t10_mutation_wrong_hit_positions_miss_the_jump():
    y, hits = _ringing("envelope")
    shifted = [h + 200 for h in hits]          # a latency error of 200 samples: the window no longer holds the jump
    assert D.repeat_hit_steps(y, shifted)["first_hit_from_silence"] is False
    assert D.repeat_hit_steps(y, shifted)["worst_step_over_onset"] < 2.0


def test_t10_rejects_bad_requests():
    y, hits = _ringing("envelope")
    for bad in ([hits[0]], [hits[1], hits[0]], [2, hits[1]], [hits[0], y.size - 3]):
        with pytest.raises(MeasurementError):
            D.repeat_hit_steps(y, bad)


# ---- T-11: recurring (per-cycle) events are separated from isolated jumps ----

def _saw(f0: float = 110.0, n: int = FS) -> np.ndarray:
    return 0.4 * (2 * ((f0 * np.arange(n) / FS) % 1.0) - 1)


def test_t11_saw_cycles_are_recurring_and_an_inserted_jump_stays_isolated():
    x = _saw()
    r = D.recurring(D.scan(x, FS))
    assert r["counts"]["isolated"] == 0 and r["counts"]["recurring"] >= 100
    assert all(abs(p - 1 / 110.0) < 2 / FS for p in r["recurring_periods_s"])
    y = x.copy()
    y[20000:] += 0.3                                      # one jump between two cycle flanks
    r2 = D.recurring(D.scan(y, FS))
    assert [e["sample"] for e in r2["isolated_within_signal"]] == [20000]
    assert r2["counts"]["recurring"] >= 100 - 8           # the run is split around the jump, nothing else is lost


def test_t11_rhythmic_retrigger_clicks_are_never_grouped():
    """Clicks every 44 ms (32nd notes at 170 BPM) are a rhythm, not a waveform period: all stay isolated."""
    y, hits = _ringing("envelope", n_hits=10, gap=2117)
    r = D.recurring(D.scan(y, FS))
    assert r["counts"]["recurring"] == 0 and r["counts"]["isolated"] >= 5


def test_t11_mutations():
    res = D.scan(_saw(), FS)
    # without the period bound a rhythm would be hidden: with a 1 s bound the retrigger clicks are (wrongly) grouped
    y, _ = _ringing("envelope", n_hits=10, gap=2117)
    assert D.recurring(D.scan(y, FS), max_period_s=1.0)["counts"]["recurring"] > 0
    # a run shorter than min_run is not a period
    short = dict(res, events=res["events"][:3])
    assert D.recurring(short)["counts"]["recurring"] == 0
    with pytest.raises(MeasurementError):
        D.recurring(res, min_run=2)

