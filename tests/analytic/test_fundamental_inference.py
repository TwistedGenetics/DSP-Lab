"""LAB-M1-001: dominant frequency vs inferred musical fundamental.

Property: whenever the inference reports a resolved fundamental it is the
correct one (to 1e-4 cent); otherwise it must say "ambiguous" or raise.
It never silently reports another octave."""

from __future__ import annotations

import math

import pytest

from dsp_lab import errors
from dsp_lab.analysis import distortion, frequency, fundamental
from dsp_lab.errors import MeasurementError
from dsp_lab.reference import analytic as ref
from dsp_lab.signals import generators as gen

FS = 48000.0
N = 65536

PATTERNS = {
    "sine": [1.0],
    "saw": [1.0 / k for k in range(1, 31)],
    "square": [1.0 / k if k % 2 else 0.0 for k in range(1, 31)],
    "H2 strongest": [0.3, 1.0, 0.5, 0.2],
    "H3 strongest": [0.2, 0.3, 1.0, 0.4],
    "missing fundamental": [0.0, 1.0, 0.8, 0.6, 0.4, 0.3],
    "very weak fundamental": [0.01, 1.0, 0.7, 0.5],
}


def _signal(f0, amps, interferer=False):
    x = gen.harmonic_series(FS, N, f0, [a for a in amps], [0.3 * k for k in range(len(amps))])
    if interferer:
        x = x + gen.sine(FS, N, 5.6117 * f0, 0.2, 1.1)
    return x


CASES = [(f0, pattern, interferer)
         for f0 in (55.0, 220.5, 1000.37) for pattern in PATTERNS for interferer in (False, True)
         if f0 * len(PATTERNS[pattern]) < FS / 2]  # every harmonic below Nyquist


@pytest.mark.parametrize("f0,pattern,interferer", CASES, ids=[f"{f}-{p}-{'int' if i else 'clean'}" for f, p, i in CASES])
def test_never_silently_wrong_octave(f0, pattern, interferer):
    amps = PATTERNS[pattern]
    x = _signal(f0, amps, interferer)
    try:
        fr = fundamental.infer_fundamental(x, FS)
    except MeasurementError as exc:
        assert exc.code in (errors.NO_FUNDAMENTAL, errors.AMBIGUOUS_FUNDAMENTAL)
        return
    if fr.status == "ambiguous":
        assert not fr.reliable and fr.alternatives
        return
    assert fr.reliable
    assert abs(ref.cents(fr.fundamental_hz, f0)) < 1e-4, (pattern, fr.fundamental_hz, fr.alternatives)
    expected_presence = "missing" if amps[0] == 0.0 else ("dominant" if amps[0] == max(amps) else "weak")
    assert fr.presence == expected_presence


def test_dominant_and_fundamental_are_distinct_quantities():
    x = _signal(220.0, PATTERNS["H2 strongest"])
    assert abs(ref.cents(frequency.estimate_frequency(x, FS).frequency_hz, 440.0)) < 1e-4
    fr = fundamental.infer_fundamental(x, FS)
    assert abs(ref.cents(fr.fundamental_hz, 220.0)) < 1e-4
    assert fr.strongest_harmonic_order == 2 and fr.presence == "weak"
    assert fr.fundamental_level_db_re_strongest == pytest.approx(20 * math.log10(0.3), abs=1e-6)


def test_thd_uses_fundamental_not_dominant_component():
    amps = PATTERNS["H2 strongest"]
    d = distortion.measure_distortion(_signal(220.0, amps), FS)
    assert d.fundamental_hz == pytest.approx(220.0, rel=1e-10)
    assert d.thd_ratio == pytest.approx(ref.thd_ratio(amps), rel=1e-9)
    assert d.fundamental_presence == "weak" and d.strongest_harmonic_order == 2


def test_missing_fundamental_thd_is_error():
    with pytest.raises(MeasurementError) as ei:
        distortion.measure_distortion(_signal(110.0, PATTERNS["missing fundamental"]), FS)
    assert ei.value.code == errors.NO_FUNDAMENTAL


def test_octave_ambiguity_reported_and_hint_resolves_it():
    x = gen.multitone(FS, N, [200.0, 400.0, 300.0], [1.0, 0.8, 0.15])
    fr = fundamental.infer_fundamental(x, FS)
    assert fr.status == "ambiguous" and not fr.reliable
    assert any(abs(a["frequency_hz"] - 200.0) < 0.01 for a in fr.alternatives)
    with pytest.raises(MeasurementError) as ei:
        distortion.measure_distortion(x, FS)
    assert ei.value.code == errors.AMBIGUOUS_FUNDAMENTAL
    hinted = fundamental.infer_fundamental(x, FS, f0_hint=200.0)
    assert hinted.status == "resolved_by_hint" and abs(ref.cents(hinted.fundamental_hz, 200.0)) < 1e-4


def test_pure_octave_pair_is_not_ambiguous():
    # Two partials an octave apart: 200 Hz explains everything; 100 Hz explains nothing more.
    fr = fundamental.infer_fundamental(gen.multitone(FS, N, [200.0, 400.0], [1.0, 1.0]), FS)
    assert fr.status == "resolved" and abs(ref.cents(fr.fundamental_hz, 200.0)) < 1e-4


@pytest.mark.parametrize("hint,code", [(150.0, errors.HINT_INCONSISTENT), (5.0, errors.BAD_ARGUMENT),
                                       (30000.0, errors.BAD_ARGUMENT)])
def test_bad_hints(hint, code):
    with pytest.raises(MeasurementError) as ei:
        fundamental.infer_fundamental(gen.harmonic_series(FS, N, 220.0, [1.0, 0.5, 0.33]), FS, f0_hint=hint)
    assert ei.value.code == code


def test_noise_and_silence_have_no_fundamental():
    for x in (gen.white_noise(N, 0.1, seed=4), gen.silence(N)):
        with pytest.raises(MeasurementError) as ei:
            fundamental.infer_fundamental(x, FS)
        assert ei.value.code == errors.NO_FUNDAMENTAL


def test_unknown_parameter_rejected():
    with pytest.raises(MeasurementError):
        fundamental.infer_fundamental(gen.sine(FS, N, 440.0), FS, no_such_option=1)


def test_cli_pitch_check_on_ambiguous_signal_is_error_until_hinted(tmp_path):
    import json
    import numpy as np
    import scipy.io.wavfile
    from dsp_lab.cli import main
    x = gen.multitone(FS, N, [200.0, 400.0, 300.0], [0.4, 0.32, 0.06])
    wav = tmp_path / "amb.wav"
    scipy.io.wavfile.write(wav, 48000, x.astype(np.float32))
    js = tmp_path / "a.json"
    assert main(["analyse", str(wav), "--metrics", "frequency", "--expect-frequency", "200",
                 "--tolerance-cents", "0.1", "--json", str(js)]) == 2
    rec = json.loads(js.read_text())["results"][0]
    m = {x["metric"]: x for x in rec["metrics"]}
    assert m["fundamental_status"]["value"] == "ambiguous" and m["fundamental_hz"]["value_status"] == "unavailable"
    assert m["dominant_frequency_hz"]["value"] == pytest.approx(200.0, abs=1e-6)
    assert main(["analyse", str(wav), "--metrics", "frequency", "--fundamental", "200", "--expect-frequency", "200",
                 "--tolerance-cents", "0.1"]) == 0
