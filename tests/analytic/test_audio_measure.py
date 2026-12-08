"""scripts/product/audio_measure.py (aliasing, distortion, resample): LAB-AM tests T-1 .. T-12 and mutations M-1 .. M-6.

All fixtures are synthetic and deterministic (no product audio, no random numbers, so no seed is used). Devices come
from dsp_lab.signals.oscillators or are written here in the time domain; expected values come from the declared
models in dsp_lab.runner.oscillator_models (which draw on dsp_lab.reference), from closed forms written here
(1/k saw law, sinc and sinc^2 kernel spectra, a second fold formula) or from construction (the added harmonics).

Tolerances (stated before the first run of this file; none was changed afterwards, see docs/PRODUCT_AUDIO_TESTING.md
section 5.5 for the observed values):
  TOL_EXACT_DB   1e-6 dB   complete line model on exact samples: floating-point rounding only (provisional bound)
  TOL_SERIES_DB  1.0 dB    naive saw, incommensurate f0, 60 of infinitely many harmonics fitted: the unfitted folds
                           leak into the fitted lines; no bound is derived, so this is provisional
  TOL_KERNEL_DB  0.05 dB   resampler images against the kernel spectrum with 8 image orders fitted (provisional)
  TOL_LEVEL_DB   0.001 dB  level error of the wanted tone against the kernel spectrum (provisional)
  TOL_THD_REL    1e-6      THD of an exactly constructed three-line signal (rounding only; provisional bound)
  TOL_PEAK_DB    1.5 dB    unexplained residual peak: Hann scalloping reads at most 1.42 dB low (derived) + margin
"""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import pytest
import scipy.io.wavfile

from dsp_lab.analysis import aliasing as A, folding
from dsp_lab.io import write_wav_float32
from dsp_lab.reference import series
from dsp_lab.runner import oscillator_models as OM
from dsp_lab.signals import oscillators as O

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("audio_measure_t", ROOT / "scripts" / "product" / "audio_measure.py")
M = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = M
_spec.loader.exec_module(M)

FS = 48000
N = 16384
TOL_EXACT_DB, TOL_SERIES_DB, TOL_KERNEL_DB, TOL_LEVEL_DB, TOL_THD_REL, TOL_PEAK_DB = 1e-6, 1.0, 0.05, 1e-3, 1e-6, 1.5
P, Q = 7, 250
F_COH = F(FS * P, Q)                       # 1344 Hz: coherent, every line on the fs/250 grid
F_INC = F(1234567, 1000)                   # 1234.567 Hz: harmonics 1..60 fold onto 60 distinct frequencies
K_INC = 60
BANNED = ("defect", "faulty", "failure", "broken", "artefact to fix")


def second_fold(f: F, fs: int) -> F:
    """Observed frequency by reduction modulo fs and reflection (not the round-to-nearest form of folding.fold)."""
    r = f % fs
    return r if 2 * r <= fs else fs - r


def band_limited_saw(f0: F, n: int = N) -> np.ndarray:
    k = int(F(FS, 2) / f0)
    return O.additive(f0, FS, n, series.saw_series(np.arange(1, k + 1)))


def all_lines(r: dict) -> list[dict]:
    return r["harmonic_lines"] + r["predicted_alias_lines"] + r["collision_lines"] + r["edge_lines"]


def resampled(kind: str, n: int = N, amp: float = 0.5, f: int = 1000) -> np.ndarray:
    """A sine at f Hz sampled at 44100 Hz, read at 48000 Hz (147/160 source samples per output sample, exact
    integer positions) by hold (zero-order hold: the sample at or before the position) or linear interpolation."""
    i = np.arange(n, dtype=np.int64) * 147
    m, frac = i // 160, (i % 160) / 160.0

    def src(k):
        return amp * np.sin(2 * np.pi * ((f * k) % 44100) / 44100)
    return src(m) if kind == "hold" else (1.0 - frac) * src(m) + frac * src(m + 1)


# ------------------------------------------------------------------------------------- checks (used by mutations)

def check_coherent_naive_saw() -> dict:
    """T-2: every line of a coherent naive saw against the exact sampled model (oscillator_models.sampled_model)."""
    r = M.measure_aliasing(O.naive_saw(F_COH, FS, N), FS, F_COH)
    model = OM.sampled_model(O.naive_saw(F(FS, Q), FS, Q), P, FS, "saw")
    want = {c.frequency: abs(c.amplitude) for c in model.components}
    ref = want[F_COH]
    assert r["harmonics_requested"] == Q // 2 and len(r["harmonic_lines"]) == 17 and len(r["edge_lines"]) == 1
    assert len(r["predicted_alias_lines"]) == Q // 2 - 18
    worst = 0.0
    for ln in r["harmonic_lines"] + r["predicted_alias_lines"]:
        assert ln["state"] == M.DETECTED and len(ln["orders"]) == 1
        f = F(ln["observed_hz_exact"])
        assert f == second_fold(ln["orders"][0] * F_COH, FS)
        assert (ln in r["harmonic_lines"]) == (2 * ln["orders"][0] * F_COH < FS)
        worst = max(worst, abs(ln["level_db"] - 20 * math.log10(want[f] / ref)))
    assert worst <= TOL_EXACT_DB, worst
    assert r["unexplained"]["peaks"] == []
    return {"worst_db": worst}


def check_incommensurate_naive_saw() -> dict:
    """T-3: alias lines of a naive saw at the folds of harmonics 9..60 of 1234.567 Hz, levels by the declared series
    model (oscillator_models.series_model: |c_k| = 2 / (pi k), so -20 log10 k dB re the fundamental)."""
    r = M.measure_aliasing(O.naive_saw(F_INC, FS, N), FS, F_INC, harmonics=K_INC)
    model = {int(c.origin.split()[1]): abs(c.amplitude)
             for c in OM.series_model("saw", F_INC, FS, K_INC).components if c.origin.startswith("harmonic")}
    kb = int(F(FS, 2) / F_INC)                                           # 19 harmonics below Nyquist
    assert [ln["orders"] for ln in r["harmonic_lines"]] == [[k] for k in range(1, kb + 1)]
    alias = {ln["orders"][0]: ln for ln in r["predicted_alias_lines"]}
    assert sorted(alias) == list(range(kb + 1, K_INC + 1)) and not r["collision_lines"]
    worst = 0.0
    for k, ln in alias.items():
        assert F(ln["observed_hz_exact"]) == second_fold(k * F_INC, FS)
        assert ln["state"] == M.DETECTED
        expect = 20 * math.log10(model[k] / model[1])
        assert expect == pytest.approx(-20 * math.log10(k), abs=1e-9)    # the series model is the 1/k law
        worst = max(worst, abs(ln["level_db"] - expect))
    assert worst <= TOL_SERIES_DB, worst
    assert r["summary"]["predicted_alias_lines_detected_above_floor"] == K_INC - kb
    return {"worst_db": worst, "record": r}


def check_band_limited_saw() -> dict:
    """T-1: a band-limited saw has no alias line above the reporting floor; undetected lines are withheld."""
    r = M.measure_aliasing(band_limited_saw(F_INC), FS, F_INC, harmonics=K_INC)
    s = r["summary"]
    assert s["harmonic_lines"] == 19 and s["predicted_alias_lines_measured"] == K_INC - 19
    assert s["predicted_alias_lines_detected_above_floor"] == 0 and s["strongest_predicted_alias"] is None
    assert all(ln["state"] == M.DETECTED and ln["above_reporting_floor"] for ln in r["harmonic_lines"])
    assert {ln["state"] for ln in all_lines(r)} <= {M.DETECTED, M.WITHHELD}
    assert s["predicted_alias_lines_withheld"] > 0
    for ln in r["predicted_alias_lines"]:
        if ln["state"] == M.WITHHELD:
            assert ln["level_db"] is None and ln["amplitude"] is None and "not absent" in ln["reason"]
        else:                                 # rounding noise of the float64 fixture can be "detected": far below
            assert ln["level_db"] < r["reporting_floor_db"] - 100
    assert r["unexplained"]["peaks"] == []
    return r


def check_resampler(kind: str) -> dict:
    """T-5: wanted-tone level error and image lines of a 44100 -> 48000 Hz resampler against the kernel spectrum."""
    r = M.measure_resample(resampled(kind), FS, 1000, "160/147", amplitude_in=0.5, kernel=kind)
    power = 1 if kind == "hold" else 2

    def kernel_db(nu: float) -> float:
        return power * 20 * math.log10(abs(np.sinc(nu)))                 # |sinc| (hold), sinc^2 (linear)
    assert r["wanted_tone"]["observed_hz"] == 1000.0 and r["wanted_tone"]["role"] == M.WANTED
    assert r["level_error_db"] == pytest.approx(kernel_db(1000 / 44100), abs=TOL_LEVEL_DB)
    got = {ln["contributions"][0]["origin"]: ln for ln in r["predicted_lines"]}
    assert len(got) == 16 and not r["collision_lines"]
    worst = 0.0
    for j in range(1, 9):
        for sgn, name in ((-1, f"image {j} F_src - f"), (1, f"image {j} F_src + f")):
            ln = got[name]
            assert F(ln["observed_hz_exact"]) == second_fold(F(j * 44100 + sgn * 1000), FS)
            assert ln["state"] == M.DETECTED and ln["role"] == M.IMAGE
            expect = kernel_db(j + sgn * 1000 / 44100)
            assert ln["kernel_prediction_db_re_input"] == pytest.approx(expect, abs=1e-9)
            if j <= 3:
                worst = max(worst, abs(ln["level_db_re_input"] - expect))
    assert worst <= TOL_KERNEL_DB, worst
    return {"worst_db": worst, "record": r, "lines": got}


def check_thd() -> dict:
    n = np.arange(N)
    x = (0.5 * np.sin(2 * np.pi * 1000 * n / FS) + 0.005 * np.sin(2 * np.pi * 2000 * n / FS + 0.4)
         + 0.0015 * np.sin(2 * np.pi * 3000 * n / FS + 1.0))
    r = M.measure_thd(x, FS, 1000)
    assert r["thd_ratio"] == pytest.approx(math.hypot(0.01, 0.003), rel=TOL_THD_REL)
    assert r["thdn_ratio"] == pytest.approx(math.hypot(0.01, 0.003), rel=TOL_THD_REL)      # no noise was added
    lv = {h["order"]: h["level_db"] for h in r["harmonics"]}
    assert lv[2] == pytest.approx(-40.0, abs=1e-4) and lv[3] == pytest.approx(20 * math.log10(0.003), abs=1e-4)
    assert all(lv[k] < -200 for k in range(4, 12))
    return r


# ------------------------------------------------------------------------------------------------------- tests

def test_t1_band_limited_saw_reports_no_alias_line_above_the_floor():
    check_band_limited_saw()


def test_t2_coherent_naive_saw_matches_the_exact_sampled_model():
    check_coherent_naive_saw()


def test_t3_naive_saw_alias_lines_at_predicted_frequencies_and_series_levels():
    out = check_incommensurate_naive_saw()
    u = out["record"]["unexplained"]
    # harmonics above order 60 also fold into the band; they are not fitted, so they are listed as unexplained
    # residual peaks (never as aliasing), strongest first, all below the -20 log10(60) dB level of order 60 + margin
    assert len(u["peaks"]) == M.MAX_UNEXPLAINED and u["more_peaks_not_listed"] > 0
    assert all(p["role"] == "unexplained" and p["level_db"] < -20 * math.log10(K_INC) + TOL_PEAK_DB for p in u["peaks"])


def test_t4_thd_of_a_sine_with_known_second_and_third_harmonic():
    r = check_thd()
    assert r["method"]["id"] == "distortion.harmonic-ls" and "aliasing" in " ".join(r["notes"])


def test_t5_hold_and_linear_resampler_images():
    hold, lin = check_resampler("hold"), check_resampler("linear")
    for name, h in hold["lines"].items():
        assert h["level_db_re_input"] > lin["lines"][name]["level_db_re_input"] + 20      # ZOH images are higher
        assert h["level_db"] > lin["lines"][name]["level_db"]
    # zero-order hold: about -33 dB re the tone for the first image pair; linear: twice that in dB
    first = hold["lines"]["image 1 F_src - f"]["level_db_re_input"]
    assert first == pytest.approx(20 * math.log10(abs(np.sinc(1 - 1000 / 44100))), abs=TOL_KERNEL_DB)
    assert lin["lines"]["image 1 F_src - f"]["level_db_re_input"] == pytest.approx(2 * first, abs=2 * TOL_KERNEL_DB)
    # image orders above 8 are not fitted: they are residual peaks, not attributed
    assert hold["record"]["unexplained"]["peaks"] and lin["record"]["level_error_db"] < hold["record"]["level_error_db"]


def test_t6_resample_plan_pitched_playback_and_folded_input_tone():
    """Pitched playback: a 440 Hz tone in a 22050 Hz sample read at 1/2 source sample per output sample (ratio 2/1)
    at 48000 Hz: F_src = 24000 Hz, tone at 440 * 24000 / 22050 Hz, images at j * 24000 +/- that."""
    pl = M.resample_plan("440", FS, "2/1", source_rate="22050", images=2)
    fw = F(440) * 24000 / 22050
    assert pl["source_rate_in_output_time"] == 24000 and pl["f_wanted"] == fw
    assert [c[0] for c in pl["components"]] == [fw, 24000 - fw, 24000 + fw, 48000 - fw, 48000 + fw]
    # here every image folds onto the tone or onto 24000 - fw: reported as collisions, never separated
    x = 0.25 * np.cos(2 * np.pi * float(fw) * np.arange(8192) / FS)
    r = M.measure_resample(x, FS, "440", "2/1", source_rate="22050", images=2)
    assert r["wanted_tone"]["role"] == M.COLLISION and len(r["collision_lines"]) == 1 and not r["predicted_lines"]
    # decimation 48000 -> 24000 (every second sample, no filter) of a 20 kHz tone: the tone itself folds to 4 kHz
    # with its amplitude unchanged (exact by construction)
    y = 0.5 * np.sin(2 * np.pi * 20000 * (np.arange(8192) * 2) / 48000)
    d = M.measure_resample(y, 24000, "20000", "1/2", images=0, amplitude_in=0.5)
    assert not d["wanted_tone_representable"] and d["wanted_tone"]["role"] == M.INPUT_ALIAS
    assert d["wanted_tone"]["observed_hz"] == 4000.0 and d["level_error_db"] == pytest.approx(0.0, abs=TOL_LEVEL_DB)
    with pytest.raises(ValueError):
        M.resample_plan(440.0, FS, "2/1")                                # a float frequency is refused


def test_t7_unexplained_line_is_listed_separately_and_never_as_alias():
    """A static line at 7777 Hz, 60 dB below the fundamental, on a band-limited saw: not a harmonic and not a fold
    of harmonics 1..60, so it is an unexplained residual peak (level approximate, to the bin)."""
    a1 = abs(series.saw_series(np.arange(1, 2))[0])
    x = band_limited_saw(F_INC) + O.static_line(7777, FS, N, a1 * 1e-3)
    r = M.measure_aliasing(x, FS, F_INC, harmonics=K_INC)
    peaks = r["unexplained"]["peaks"]
    assert len(peaks) == 1 and peaks[0]["role"] == "unexplained"
    assert abs(peaks[0]["frequency_hz"] - 7777) <= FS / N                # within one bin
    assert -60 - TOL_PEAK_DB <= peaks[0]["level_db"] <= -60 + 0.1
    assert r["summary"]["predicted_alias_lines_detected_above_floor"] == 0
    assert "never called aliasing" in r["unexplained"]["claim"]


def test_t8_unresolved_lines_are_withheld_not_absent():
    """f0 = 1000.5 Hz: harmonic 48 - k folds to 48000 - (48 - k) * 1000.5 = k * 1000.5 - 24 Hz, 24 Hz below harmonic
    k. In 512 samples that is 24 * 512 / 48000 = 0.256 bins: the record cannot separate the pair, the gate withholds
    every claim for both lines (UNRESOLVED_COMPONENT), no level is stated, and nothing is called absent. In 16384
    samples the same pairs are 8.2 bins apart and are measured. Harmonics 1..23 pair with the folds of 47..25;
    harmonic 24 (24012 Hz, folding to 23988 Hz) has no partner: resolved and detected, but with the fundamental
    withheld there is no reference, so it gets no level in dB either."""
    f0 = "1000.5"
    short = M.measure_aliasing(O.naive_saw(F(2001, 2), FS, 512), FS, f0, harmonics=47)
    lines = all_lines(short)
    assert len(lines) == 47 and len(short["gate"]["unresolved_pairs"]) == 23
    assert all(pr["spacing_bins"] == pytest.approx(0.256) for pr in short["gate"]["unresolved_pairs"])
    unresolved = [ln for ln in lines if ln["resolution"] != "resolved"]
    assert len(unresolved) == 46
    for ln in unresolved:
        assert ln["state"] == M.WITHHELD and ln["level_db"] is None and ln["amplitude"] is None
        assert "UNRESOLVED_COMPONENT" in ln["gate"]["conditions"] and "not absent" in ln["reason"]
    assert short["reference"]["amplitude"] is None and "no reference" in short["reference"]["note"]
    assert short["summary"]["predicted_alias_lines_detected_above_floor"] == 0
    assert short["summary"]["predicted_alias_lines_withheld"] == 23 and len(short["predicted_alias_lines"]) == 24
    assert all(ln["level_db"] is None for ln in lines)
    long = M.measure_aliasing(O.naive_saw(F(2001, 2), FS, N), FS, f0, harmonics=47)
    assert not long["gate"]["unresolved_pairs"] and long["summary"]["predicted_alias_lines_detected_above_floor"] == 24


def test_t9_frequency_check_reports_a_mistuned_declaration():
    """A tone 0.3 bins above the declared 1000 Hz: the check reports the offset and the level bias it predicts for
    the Hann-weighted fit, sinc(b) / (1 - b^2) (window transform ratio); the measured level agrees."""
    b = 0.3
    x = 0.5 * np.sin(2 * np.pi * (1000 + b * FS / N) * np.arange(N) / FS)
    r = M.measure_aliasing(x, FS, 1000, harmonics=1)
    fc = r["frequency_check"]
    assert fc["offset_bins"] == pytest.approx(b, abs=0.01)
    want = 20 * math.log10(np.sinc(b) / (1 - b * b))
    assert fc["predicted_level_bias_db"] == pytest.approx(want, abs=0.02)
    assert 20 * math.log10(r["reference"]["amplitude"] / 0.5) == pytest.approx(want, abs=0.02)


def test_t10_eight_bit_tone_is_reported_with_the_characteristic_note(tmp_path, capsys):
    """8-bit unsigned WAV of a coherent 1344 Hz sine: quantisation distortion is periodic, so it sits exactly on
    harmonic and predicted alias lines. It is reported; nothing in the output calls it a defect."""
    x = 0.9 * np.sin(2 * np.pi * P * np.arange(N) / Q)
    scipy.io.wavfile.write(tmp_path / "bit8.wav", FS, (np.round(x * 127) + 128).astype(np.uint8))
    texts = []
    for cmd in ("aliasing", "distortion"):
        js, tx = tmp_path / f"{cmd}.json", tmp_path / f"{cmd}.txt"
        assert M.main([cmd, str(tmp_path / "bit8.wav"), "--f0", "1344", "--json", str(js), "--summary", str(tx)]) == 0
        texts += [js.read_text(encoding="utf-8"), tx.read_text(encoding="utf-8")]
        rec = json.loads(texts[-2])
        assert rec["content"] == "measurement only: no verdict" and "8-bit" in rec["characteristic_note"]
        assert rec["files"][0]["source_dtype"] == "uint8"
        assert "Amiga, Akai and 8-bit" in texts[-1] and "no verdict" in texts[-1]
    texts.append(capsys.readouterr().out)
    for t in texts:
        assert not any(w in t.lower() for w in BANNED)
    al = json.loads(texts[0])["channels"][0]
    assert al["summary"]["predicted_alias_lines_detected_above_floor"] > 0          # quantisation products, reported
    thdn = json.loads(texts[2])["channels"][0]["thdn_db"]
    # 8 bits: 6.02 * 8 + 1.76 = 49.9 dB for a full-scale sine with uniform error; 0.9 of full scale and a periodic
    # (not uniform) error move it, so only a wide window is asserted (provisional)
    assert -55.0 < thdn < -40.0


def test_t11_command_line_end_to_end_each_subcommand(tmp_path, capsys):
    """Float32 WAV files in a temporary directory; stereo for `aliasing` (channels analysed separately)."""
    saw = np.column_stack([O.naive_saw(F_INC, FS, N), band_limited_saw(F_INC)])
    write_wav_float32(str(tmp_path / "saw.wav"), saw, FS)
    n = np.arange(N)
    write_wav_float32(str(tmp_path / "sine.wav"), 0.5 * np.sin(2 * np.pi * 1000 * n / FS)
                      + 0.005 * np.sin(2 * np.pi * 2000 * n / FS), FS)
    write_wav_float32(str(tmp_path / "hold.wav"), resampled("hold"), FS)
    out = tmp_path / "out"
    assert M.main(["aliasing", str(tmp_path / "saw.wav"), "--f0", "1234.567", "--harmonics", "60",
                   "--json", str(out / "a.json"), "--summary", str(out / "a.txt")]) == 0
    a = json.loads((out / "a.json").read_text(encoding="utf-8"))
    assert [c["summary"]["predicted_alias_lines_detected_above_floor"] for c in a["channels"]] == [41, 0]
    assert a["channels"][0]["segment"]["samples"] == N and a["files"][0]["source_dtype"] == "float32"
    assert M.main(["distortion", str(tmp_path / "sine.wav"), "--f0", "1000", "--json", str(out / "d.json")]) == 0
    d = json.loads((out / "d.json").read_text(encoding="utf-8"))["channels"][0]
    assert d["thd_db"] == pytest.approx(-40.0, abs=1e-3) and d["thdn_db"] >= d["thd_db"] - 1e-9
    for args in (["--ratio", "160/147"], ["--rate-in", "44100"]):
        assert M.main(["resample", str(tmp_path / "hold.wav"), "--f-in", "1000", *args, "--amplitude-in", "0.5",
                       "--kernel", "hold", "--json", str(out / "r.json"), "--summary", str(out / "r.txt")]) == 0
        r = json.loads((out / "r.json").read_text(encoding="utf-8"))
        assert r["channels"][0]["level_error_db"] == pytest.approx(20 * math.log10(np.sinc(1000 / 44100)), abs=1e-3)
        assert r["channels"][0]["source_rate_in_output_time_hz"] == 44100.0
    for name in ("a.txt", "r.txt"):
        text = (out / name).read_text(encoding="utf-8")
        assert text.splitlines()[0].endswith("measurement only: no verdict") and "withheld is not absence" in text
        assert text.splitlines()[-1].startswith("note: Aliasing, imaging and quantisation distortion can be intentional")
    for rec in (a, r):
        assert rec["content"] == "measurement only: no verdict" and rec["characteristic_note"] == M.CHARACTERISTIC_NOTE
    strict = json.loads((out / "a.json").read_text(encoding="utf-8"), parse_constant=lambda c: pytest.fail(c))
    assert strict["tool"] == "audio_measure"
    assert not any(w in capsys.readouterr().out.lower() for w in BANNED)
    # input errors: exit code 2, no record
    assert M.main(["aliasing", str(tmp_path / "missing.wav"), "--f0", "1000"]) == 2
    assert M.main(["aliasing", str(tmp_path / "saw.wav"), "--f0", "30000"]) == 2
    assert M.main(["resample", str(tmp_path / "hold.wav"), "--f-in", "1000"]) == 2


def test_t12_tool_uses_the_existing_analysis_and_leaves_audio_check_alone():
    src = (ROOT / "scripts" / "product" / "audio_measure.py").read_text(encoding="utf-8")
    for used in ("folding.fold(", "L.measure(", "G.evaluate(", "DIST.measure_distortion(", "OM.kernel_spectrum("):
        assert used in src
    assert "np.fft" not in src and "audio_measure" not in (ROOT / "scripts" / "product" / "audio_check.py").read_text(
        encoding="utf-8")
    assert not any(w in M.CHARACTERISTIC_NOTE.lower() + M.__doc__.lower() for w in BANNED)


# --------------------------------------------------------------------------------------------------- mutations

def test_m1_folding_about_the_wrong_frequency_is_caught(monkeypatch):
    """Wrapping modulo fs/2 instead of reflecting about it puts every odd-zone alias at the wrong frequency."""
    def wrap(f, fs):
        fo = folding.fold(f, fs)
        w = f % (fs / 2)
        return dataclasses.replace(fo, observed=w, kind=folding.DC if w == 0 else folding.INTERIOR)
    monkeypatch.setattr(M, "_fold", wrap)
    with pytest.raises(AssertionError):
        check_incommensurate_naive_saw()


def test_m2_wrong_harmonic_indexing_is_caught(monkeypatch):
    """Orders starting at 2 (off by one): the fundamental is not measured, so no level can be referred to it."""
    monkeypatch.setattr(M, "_orders", lambda count: list(range(2, int(count) + 2)))
    with pytest.raises(AssertionError):
        check_incommensurate_naive_saw()
    with pytest.raises(AssertionError):
        check_band_limited_saw()


def test_m3_db_reference_error_is_caught(monkeypatch):
    """10 log10 of an amplitude ratio (a power-ratio formula) halves every level in dB."""
    monkeypatch.setattr(M, "_db", lambda a, ref: None if not a or not ref else 10.0 * math.log10(a / ref))
    with pytest.raises(AssertionError):
        check_coherent_naive_saw()
    with pytest.raises(AssertionError):
        check_resampler("hold")


def test_m4_withheld_reported_as_absent_is_caught(monkeypatch):
    real = M._state

    def absent(detected, claim):
        st, ok, why = real(detected, claim)
        return ("absent", ok, "absent") if st == M.WITHHELD else (st, ok, why)
    monkeypatch.setattr(M, "_state", absent)
    with pytest.raises(AssertionError):
        check_band_limited_saw()


def test_m5_images_about_the_wrong_rate_are_caught(monkeypatch):
    """Inverting the ratio (F_src = fs_out * ratio) places the images about 52245 Hz instead of 44100 Hz."""
    monkeypatch.setattr(M, "_source_rate_in_output_time", lambda fs_out, ratio: fs_out * ratio)
    with pytest.raises(AssertionError):
        check_resampler("hold")


def test_m6_calling_every_line_an_alias_is_caught(monkeypatch):
    """A role rule that marks intended harmonics as aliases would report aliasing in a band-limited saw."""
    monkeypatch.setattr(A, "contribution_role", lambda f, fs, kind: A.ALIAS)
    with pytest.raises(AssertionError):
        check_band_limited_saw()

