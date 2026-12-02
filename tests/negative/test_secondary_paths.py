"""M2.2 (secondary paths and residual echoes): unit tests and mutation tests.

Each mutation disables one safeguard of ``dsp_lab.analysis.secondary`` and must be caught by a LAB-SP fixture
(verdict no longer PASS) or by the direct assertion shown; the unmutated fixture passes. Safeguards covered:
combined kernel K = M W (R13-1, R13-2), regularisation weight, noise-dependent threshold, no fixed-ratio threshold,
selection-bias-free noise reference, isolation (clustering), resolution/ambiguity rules (R13-3), trust from time
variance (R13-5), absent peaks (LAB-M2-013), declared-path matching and cause confirmation."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from dsp_lab import config, errors
from dsp_lab.analysis import impulse, secondary as S, transfer
from dsp_lab.errors import MeasurementError
from dsp_lab.runner import cases  # noqa: F401  (registers every case)
from dsp_lab.runner import framework
from dsp_lab.runner.cases_m2_1 import FS, impulse_stimulus
from dsp_lab.runner.framework import REGISTRY, run_case
from dsp_lab.signals import generators as gen
from dsp_lab.signals import processors as P

CFG = "5.0.0"


@pytest.fixture(autouse=True)
def _candidate_config():
    with config.use(config.load(CFG)):
        yield


def _run(case_id: str) -> dict:
    return run_case(next(c for c in REGISTRY if c.case_id == case_id))


def _run_overridden(monkeypatch, case_id: str, overrides: dict) -> dict:
    real = config.load

    def load(spec=None):
        cfg = real(spec)
        return cfg.with_overrides(overrides, validate=False) if spec == CFG else cfg
    monkeypatch.setattr(framework.mconfig, "load", load)
    return _run(case_id)


# ------------------------------------------------------------------ registry and configuration

def test_every_m2_2_case_is_pinned_to_the_candidate_configuration():
    sp = [c for c in REGISTRY if c.case_id.startswith("LAB-SP-")]
    assert len(sp) >= 28
    assert all(c.config == CFG for c in sp)
    r = _run("LAB-SP-001")
    assert r["measurements"]["pinned_configuration"]["version"] == CFG
    assert r["measurements"]["pinned_configuration"]["sha256"] == config.load(CFG).sha256


def test_candidate_is_a_strict_superset_and_not_the_default():
    assert config.default_version() == "4.0.0"
    old = config.load("4.0.0").data["sections"]
    new = config.load(CFG).data["sections"]

    def flat(d, prefix=()):
        for k, v in d.items():
            if isinstance(v, dict):
                yield from flat(v, prefix + (k,))
            else:
                yield prefix + (k,), v
    old_items = dict(flat(old))
    new_items = dict(flat(new))
    assert all(new_items.get(k) == v for k, v in old_items.items())
    assert "secondary_paths" in new["measurement_validity"] and "secondary_paths" not in old["measurement_validity"]


def test_analysis_refuses_without_the_m2_2_settings():
    ir = impulse.direct_impulse(impulse_stimulus(256), impulse_stimulus(256), FS)
    with config.use(config.load("4.0.0")):
        with pytest.raises(MeasurementError) as e:
            S.analyse(ir)
    assert e.value.code == errors.CONFIG_INVALID


# ------------------------------------------------------------------ units

def test_combined_kernel_is_mask_times_regularisation_weight():
    x = gen.faded_exponential_sweep(FS, 4096, 200.0, 8000.0, 0.5, 512)
    y = np.concatenate([x, np.zeros(1024)])
    est = transfer.estimate_aperiodic(x, y, FS)
    ir = impulse.deconvolve(est, beta=1e-3)
    kern, h, search = S.kernel_for(ir, est)
    p = np.abs(est.stimulus_spectrum) ** 2
    W = p / (p + 1e-3 * np.max(p))
    assert np.allclose(kern.K, est.magnitude_valid * W, rtol=0, atol=1e-15)
    # the validated reconstruction of an identity device is exactly the kernel
    assert np.max(np.abs(h - kern.time)) < 1e-12


def test_fractional_fit_is_exact_for_an_ideal_band_limited_arrival():
    n = 1024
    K = np.ones(n // 2 + 1)
    K[-1] = 0.0                                   # no Nyquist term: a fractional delay is exactly representable
    kern = S.Kernel(n, K, "test", None, 1)
    H = 0.7 * kern.spectrum(123.456)
    a, d = kern.fit(H, 123.0)
    assert abs(d - 123.456) < 1e-9 and abs(a - 0.7) < 1e-12


def test_full_band_model_selection_keeps_dense_responses_on_the_sample_grid():
    n = 512
    kern = S.Kernel(n, np.ones(n // 2 + 1), "test", None, 0)
    rng = np.random.default_rng(1)
    h = np.zeros(n)
    h[10:40] = rng.standard_normal(30)            # dense response
    a, d = kern.select(np.fft.rfft(h), h, int(np.argmax(np.abs(h))))
    assert isinstance(d, int)


def test_noise_profile_is_flat_for_an_impulse_stimulus_and_shaped_for_a_sweep():
    L = 2048
    x = impulse_stimulus(L)
    est = transfer.estimate_aperiodic(x, x, FS)
    ir = impulse.deconvolve(est)
    kern, h, search = S.kernel_for(ir, est)
    v = S.noise_profile(ir, est, kern, search)
    assert np.allclose(v[search], v[search][0], rtol=1e-9)
    xs = gen.faded_exponential_sweep(FS, L, 100.0, 10000.0, 0.5, 256)
    est = transfer.estimate_aperiodic(xs, np.concatenate([xs, np.zeros(512)]), FS)
    ir = impulse.deconvolve(est)
    kern, h, search = S.kernel_for(ir, est)
    v = S.noise_profile(ir, est, kern, search)[search]
    assert v.max() / v.min() > 2.0


def test_smoothed_power_is_a_centred_moving_average():
    p = np.arange(10.0) + 1j
    out = S._smoothed_power(p, 1)
    raw = np.abs(p) ** 2
    assert out.size == raw.size
    assert math.isclose(out[5], np.mean(raw[4:7]))


def test_runs_and_bridging_handle_circular_wrap():
    m = np.array([1, 1, 0, 0, 1, 0, 1, 1], dtype=bool)
    assert S._runs(m, circular=True) == [(4, 5), (6, 10)]
    assert S._bridge(m, 1, circular=True).tolist() == [1, 1, 0, 0, 1, 1, 1, 1]


def test_summary_is_json_serialisable():
    ir = impulse.direct_impulse(impulse_stimulus(1024), P.echoes(impulse_stimulus(1024), [(37, 0.02)]), FS)
    an = S.analyse(ir)
    json.dumps(an.summary(), allow_nan=True)
    assert an.summary()["class_counts"][S.SECONDARY] == 1


def test_silent_response_invents_no_arrival():
    an = S.analyse(impulse.direct_impulse(impulse_stimulus(512), np.zeros(512), FS))
    assert an.status == "not_assessable" and an.arrivals == [] and an.main is None


# ------------------------------------------------------------------ mutations

def test_mutation_kernel_model_removed_is_caught(monkeypatch):
    assert _run("LAB-SP-014")["verdict"] == "PASS"
    real = S.kernel_for

    def full_band(ir, est):
        kern, h, search = real(ir, est)
        return S.Kernel(kern.n, np.ones_like(kern.K), "mutation: K = 1", kern.beta, 0), h, search
    monkeypatch.setattr(S, "kernel_for", full_band)
    assert _run("LAB-SP-014")["verdict"] != "PASS"


def test_mutation_regularisation_weight_ignored_is_caught(monkeypatch):
    assert _run("LAB-SP-015")["verdict"] == "PASS"
    real = S.kernel_for

    def mask_only(ir, est):
        kern, h, search = real(ir, est)
        if est is None:
            return kern, h, search
        return S.Kernel(kern.n, est.magnitude_valid.astype(float), "mutation: K = M", kern.beta,
                        kern.masked_bins), h, search
    monkeypatch.setattr(S, "kernel_for", mask_only)
    # a component cap keeps the mutated run short; the main-arrival amplitude check fails regardless
    assert _run_overridden(monkeypatch, "LAB-SP-015", {"method_defaults.secondary_paths.max_components": 2}
                           )["verdict"] != "PASS"


def test_mutation_noise_term_disabled_is_caught(monkeypatch):
    class Zero:
        def inv_cdf(self, _p):
            return 0.0
    monkeypatch.setattr(S, "NormalDist", lambda: Zero())
    assert _run_overridden(monkeypatch, "LAB-SP-016", {"method_defaults.secondary_paths.max_components": 2}
                           )["verdict"] != "PASS"


def test_mutation_fixed_ratio_threshold_misses_the_mandatory_echo(monkeypatch):
    # an M1-style fixed relative threshold (-32 dB) instead of the noise-dependent one
    r = _run_overridden(monkeypatch, "LAB-SP-004",
                        {"measurement_validity.secondary_paths.numerical_floor_rel": 0.025})
    assert r["verdict"] != "PASS"


def test_mutation_biased_noise_reference_is_caught(monkeypatch):
    """The reference passed through the SNR mask that was selected on it (biased low), with a flat time profile."""
    real = S._reference_sigma

    def through_mask(ir, est, kern, noise, search):
        if est is None or est.noise_spectrum is None or ir.method == "direct-impulse":
            return real(ir, est, kern, noise, search)
        ref = np.fft.irfft(est.noise_spectrum * S._inverse_filter(est, kern), kern.n)
        return np.where(search, float(np.sqrt(np.mean(ref[search] ** 2))), 0.0)
    monkeypatch.setattr(S, "_reference_sigma", through_mask)
    assert _run_overridden(monkeypatch, "LAB-SP-016", {"method_defaults.secondary_paths.max_components": 4}
                           )["verdict"] != "PASS"


def test_mutation_isolation_removed_is_caught(monkeypatch):
    assert _run("LAB-SP-003")["verdict"] == "PASS"
    r = _run_overridden(monkeypatch, "LAB-SP-003", {"method_defaults.secondary_paths.cluster_gap_samples": 10 ** 6,
                                                    "method_defaults.secondary_paths.max_components": 4})
    assert r["verdict"] != "PASS"


def test_mutation_single_arrival_ambiguity_rule_removed_is_caught(monkeypatch):
    assert _run("LAB-SP-008")["verdict"] == "PASS"
    monkeypatch.setattr(S, "_REGROWTH_LOOKBACK", 3)
    real = S._ringing

    def no_flags(*a, **k):
        out, flags, extra = real(*a, **k)
        return out, {}, []
    monkeypatch.setattr(S, "_ringing", no_flags)
    assert _run("LAB-SP-008")["verdict"] != "PASS"


def test_mutation_time_variance_ignored_is_caught(monkeypatch):
    assert _run("LAB-SP-021")["verdict"] == "PASS"
    monkeypatch.setattr(S, "_time_variance", lambda ir, est, ext: {"status": "not_assessed", "evidence": "mutation"})
    assert _run("LAB-SP-021")["verdict"] != "PASS"


def test_mutation_aliasing_check_removed_is_caught(monkeypatch):
    assert _run("LAB-SP-022")["verdict"] == "PASS"
    r = _run_overridden(monkeypatch, "LAB-SP-022", {"measurement_validity.secondary_paths.min_quiet_fraction": 1e-9})
    assert r["verdict"] != "PASS"


def test_mutation_dense_response_decomposed_reports_false_arrivals(monkeypatch):
    """Without the dense-response model a high-Q filter's ringing would be decomposed into many fractional
    arrivals; the fixture must notice (arrivals reported or ringing energy wrong)."""
    assert _run("LAB-SP-009")["verdict"] == "PASS"
    monkeypatch.setattr(S, "_CLUSTER_COMPONENTS", 10 ** 6)
    monkeypatch.setattr(S, "_FRACTIONAL_GAIN", 10.0)                   # always keep the fractional fit
    assert _run("LAB-SP-009")["verdict"] != "PASS"


# ------------------------------------------------------------------ cause and declarations

def test_compare_for_cause_needs_sensitivity_without_the_path():
    x = impulse_stimulus(2048)
    with_p = S.analyse(impulse.direct_impulse(x, P.echoes(x, [(120, 0.05)]), FS))
    noisy = x + gen.white_noise(2048, 0.05, 3)
    without = S.analyse(impulse.direct_impulse(x, noisy, FS, noise=gen.white_noise(2048, 0.05, 4)),
                        noise=gen.white_noise(2048, 0.05, 4))
    i = next(j for j, a in enumerate(with_p.arrivals) if abs(a["estimate"]["delay_samples"] - 120) < 0.5)
    c = S.compare_for_cause(with_p, without, i)
    assert c["status"] == "not_confirmed"
    assert any("not sensitive enough" in r for r in c["reasons"])


def test_declared_path_inside_the_main_response_is_not_claimed():
    x = impulse_stimulus(8192)
    b, a = (np.array([0.02]), np.array([1.0, -0.98]))
    ir = impulse.direct_impulse(x, P.iir_filter(b, a, x), FS)
    an = S.analyse(ir, noise=np.zeros(8192), declared_paths=[{"name": "p", "relative_delay_samples": 20.0}])
    assert an.declared_paths[0]["status"] == "inside_main_path_response"


# ------------------------------------------------------------------ CLI (transfer --secondary-paths)

def _wavs(tmp_path):
    from dsp_lab.io import write_wav_float32
    x = impulse_stimulus(4096)
    y = P.delay(x, 200) + 0.01 * x + 0.02 * P.delay(x, 237)
    write_wav_float32(str(tmp_path / "s.wav"), x, FS)
    write_wav_float32(str(tmp_path / "c.wav"), y, FS)
    return str(tmp_path / "s.wav"), str(tmp_path / "c.wav")


def _cli(argv):
    from dsp_lab.cli import main
    return main(argv)


def _result(path):
    from pathlib import Path as _P
    return json.loads(_P(path).read_text(encoding="utf-8"))["results"][0]


def test_cli_secondary_paths_needs_configuration_5(tmp_path):
    s, c = _wavs(tmp_path)
    with config.use(config.load("4.0.0")):
        code = _cli(["transfer", s, c, "--mode", "impulse", "--secondary-paths", "--json", str(tmp_path / "r.json")])
    r = _result(tmp_path / "r.json")
    assert code == 2 and r["verdict"] == "ERROR" and r["error"]["code"] == errors.CONFIG_INVALID


def test_cli_secondary_paths_reports_arrivals_declarations_and_arrays(tmp_path):
    s, c = _wavs(tmp_path)
    code = _cli(["--config", CFG, "transfer", s, c, "--mode", "impulse", "--secondary-paths",
                 "--declared-path", "dry leak=-200:1", "--out-dir", str(tmp_path / "o")])
    assert code == 0
    r = _result(tmp_path / "o" / "transfer.json")
    m = {x["metric"]: x["value"] for x in r["metrics"]}
    assert m["secondary_arrivals"] == 2 and m["secondary_arrivals_trusted"] == 2
    sp = r["measurements"]["secondary_paths"]
    assert sp["declared_paths"][0]["status"] == "detected"
    assert sorted(round(a["estimate"]["delay_samples"]) for a in sp["arrivals"]) == [-200, 37]
    names = {a["name"] for a in r["measurements"]["artifacts"]}
    assert {"secondary_model", "secondary_residual", "secondary_threshold"} <= names
    assert any(n.startswith("Secondary paths observed:") for n in r["notes"])
    assert r["notes"][0].startswith("SECONDARY PATHS")          # the gate statement comes first (review document 16)
    assert r["measurements"]["secondary_paths_validity"]["gate_revision"] == 1


@pytest.mark.parametrize("extra,code_expected", [
    (["--mode", "cross-spectral", "--secondary-paths"], errors.UNSUPPORTED_ARGUMENT),
    (["--mode", "impulse", "--declared-path", "p=10"], errors.BAD_ARGUMENT),
])
def test_cli_secondary_path_argument_errors(tmp_path, extra, code_expected):
    s, c = _wavs(tmp_path)
    code = _cli(["--config", CFG, "transfer", s, c, *extra, "--json", str(tmp_path / "r.json")])
    r = _result(tmp_path / "r.json")
    assert code == 2 and r["error"]["code"] == code_expected


def test_cli_malformed_declared_path_is_rejected(tmp_path, capsys):
    s, c = _wavs(tmp_path)
    code = _cli(["--config", CFG, "transfer", s, c, "--mode", "impulse", "--secondary-paths", "--declared-path", "oops"])
    assert code == 2 and "BAD_ARGUMENT" in capsys.readouterr().err


def _frac_paths(paths):
    """Ideal band-limited (fractional) delays applied in the frequency domain to a zero-padded stimulus."""
    def dev(s):
        w = 2.0 * math.pi * np.arange(s.size // 2 + 1) / s.size
        return np.fft.irfft(np.fft.rfft(s) * (1.0 + sum(g * np.exp(-1j * w * d) for d, g in paths)), s.size)
    return dev


def test_f_m2_2_1_shape_similarity_rejects_a_derivative_like_isolated_cluster():
    """Calibration finding F-M2.2-1 (calibration run of 4ae5dcd). The shape test used the energy of the strongest
    jointly fitted member over the cluster energy; two members of opposite sign cancel, so a derivative-like cluster
    scored above 1 (10.4 for an all-pass dispersion residual) and passed as an arrival. The shape similarity (one
    arrival of the kernel's shape fitted to the cluster alone) lies in [0, 1]: a pair of opposite arrivals 0.6 samples
    apart, 40 samples after the main path (far outside the resolution width), is ambiguous; disabling the shape test
    (mutation) reports it as a secondary arrival; a single echo there has similarity ~1."""
    from dsp_lab.runner import cases_m2_2 as C
    with config.use(config.load(CFG)):
        pair = [(40.3, 0.01), (40.9, -0.01)]
        an, _e, _i = C.sweep(_frac_paths(pair), beta=1e-3)
        sims = [x["observation"]["kernel_shape_similarity"] for x in an.arrivals
                if "kernel_shape_similarity" in x["observation"]]
        assert sims and all(0.0 <= s <= 1.0 for s in sims)
        assert an.by_class(S.SECONDARY) == [] and len(an.by_class(S.AMBIGUOUS)) == 1
        assert "shape similarity" in an.by_class(S.AMBIGUOUS)[0]["interpretation"]["reasons"][0]
        mut, _e, _i = C.sweep(_frac_paths(pair), beta=1e-3, min_arrival_shape_similarity=1e-9)
        assert len(mut.by_class(S.SECONDARY)) == 1
        one, _e, _i = C.sweep(_frac_paths([(40.3, 0.01)]), beta=1e-3)
        hit = one.by_class(S.SECONDARY)
        assert len(hit) == 1 and hit[0]["observation"]["kernel_shape_similarity"] > 0.99


def test_f_m2_2_2_main_arrival_before_t0_keeps_its_cluster():
    """Calibration finding F-M2.2-2: the best single arrival of a band-limited minimum-phase response can lie before
    t = 0, in the unsearched acausal part; its cluster was then not found, the main-path response was taken for an
    isolated cluster and its strongest member reported as a secondary arrival (-6.1 dB at 4.41 samples for this FIR
    with the code of 4ae5dcd). The anchor now takes the searched cluster its main lobe reaches."""
    from dsp_lab.runner import cases_m2_2 as C
    with config.use(config.load(CFG)):
        taps = P.expand_roots(C.BL_MIN_PHASE_ZEROS).real
        an, _e, _i = C.sweep(lambda s: P.fir_filter(taps, s), beta=1e-3)
        assert an.main["time_samples"] < -0.5
        assert an.diagnostics["main_cluster"] is not None
        assert an.by_class(S.SECONDARY) == []


def test_f_m2_2_3_band_limited_resolution_width():
    """Calibration finding F-M2.2-3: in a band-limited reconstruction an isolated cluster a few samples after the
    main-path response (minimum-phase FIR and all-pass dispersion) was reported as a secondary arrival. Within twice the
    -20 dB main-lobe half-width of the main-path response it is now ambiguous; beyond it an echo is resolved; a
    full-band kernel (half-width 0) is not affected."""
    from dsp_lab.runner import cases_m2_2 as C
    with config.use(config.load(CFG)):
        for d in (5, 6, 7):
            an, _e, _i = C.sweep(lambda s, d=d: P.echoes(s, [(d, 0.3)]), beta=1e-3)
            assert an.kernel["resolution_lobe_halfwidth_samples"] == 2
            hits = [x for x in an.arrivals if abs(x["estimate"]["delay_samples"] - d) < 0.5]
            assert len(hits) == 1 and hits[0]["interpretation"]["class"] == S.AMBIGUOUS, d
            assert "resolution width" in hits[0]["interpretation"]["reasons"][-1]
            assert abs(hits[0]["estimate"]["amplitude_rel"] - 0.3) < 1e-6       # still estimated exactly
        an, _e, _i = C.sweep(lambda s: P.echoes(s, [(9, 0.3)]), beta=1e-3)
        assert [round(x["estimate"]["delay_samples"], 6) for x in an.by_class(S.SECONDARY)] == [9.0]
        full, _ir = C.direct(lambda s: P.echoes(s, [(3, 0.3)]))
        assert full.kernel["resolution_lobe_halfwidth_samples"] == 0
        assert [round(x["estimate"]["delay_samples"], 6) for x in full.by_class(S.SECONDARY)] == [3.0]
        ap, _e, _i = C.sweep(lambda s: P.allpass1(s, 0.45), beta=1e-3)
        assert ap.by_class(S.SECONDARY) == [] and ap.by_class(S.AMBIGUOUS)


def test_f_m2_2_4_leakage_of_the_main_path_residual_is_bounded_far_away():
    """Calibration finding F-M2.2-4 (calibration run of bcbada3, echo-free response 1532: a 9-tap minimum-phase FIR,
    coloured noise, 100 Hz - 10 kHz sweep). The main path's residual, left below the elevated threshold inside its
    support, leaked through the band-edge sidelobe tail of the kernel; 42 secondary arrivals were reported 4579 ...
    5363 samples later, ~9 dB above the noise threshold. Outside the support the threshold now includes that leakage,
    sum_s |r(s)| |kappa|(t - s) over the support, plus the noise term."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "detection_statistics", Path(__file__).resolve().parents[2] / "scripts" / "m2_2" / "detection_statistics.py")
    D = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(D)
    with config.use(config.load(CFG)):
        kids = np.random.SeedSequence(D.CALIBRATION_ROOT).spawn(5)[0].spawn(1800)
        rng = np.random.default_rng(kids[1532])
        name, dev = D.echo_free_device(rng)
        nkind = str(rng.choice(["white", "coloured", "quantisation"]))
        sigma = float(10 ** rng.uniform(-5.0, -3.5))
        assert name == "minimum-phase FIR 9 taps" and nkind == "coloured"
        an = D.measure_sweep(dev, rng, sigma, nkind)
        assert an.detections() == []
        assert not [a for a in an.arrivals if a["estimate"]["delay_samples"] > 1000]
