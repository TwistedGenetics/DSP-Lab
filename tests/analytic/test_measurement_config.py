"""LAB-M1-012: versioned measurement configuration.

* Released configurations are immutable and hash-verified (historical results
  stay reproducible).
* Configuration 1.0.0 holds exactly the hard-coded defaults of commit 614ab90
  (the values accepted as provisional in the M1 acceptance response).
* Invalid configurations are rejected; a valid configuration cannot disable a
  validity check.
* Analyzers read the active configuration at call time, and every report
  records the configuration (identity, hash, overrides, settings).
"""

from __future__ import annotations

import ast
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest

from dsp_lab import config, errors
from dsp_lab.analysis import distortion, frequency, latency, spectrum
from dsp_lab.errors import MeasurementError
from dsp_lab.runner import policy
from dsp_lab.signals import generators as gen

REPO = Path(__file__).resolve().parents[2]

# Frozen record of released configurations. A released file may never change:
# if one of these hashes stops matching, a released configuration was edited.
RELEASED = {
    "1.0.0": "f4b840f30eb935d1580dc7d1bd90724cff2f31b4ef96ea1a24c4227b9d0d32b5",
    "2.0.0": "b7d6184b223ce015fc95d062e39f4579a0c3d7b2e2816ff553e46a4c6a1d7a8d",
    "3.0.0": "4d73289714cd22e62bfa89199d944d91afbf4a509e7dc66020042d91f5e5f0cd",
    "4.0.0": "1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14",
    # 5.0.0: candidate, frozen for the M2.2 held-out validation (results/m2.2/statistics/FROZEN_THRESHOLDS.json);
    # not the default and not approved - owner approval of its final values is outstanding.
    "5.0.0": "199dcff0b42fc6e561c65090a0aee332a75b24509ccf8dc990df435ebe8c41f4",
    # 6.0.0: candidate of the M2.2 corrective actions (review document 11): 5.0.0 plus kernel_model_term; not the
    # default, not approved, not promoted.
    "6.0.0": "8daa3a178dce5c50c966163542886045be7d21de6027ebc651837764e086cbd2",
    # 7.0.0: candidate of M2.2 corrective cycle 3 (review document 12): 6.0.0 plus the three revision-3 selections;
    # not the default, not approved, not promoted.
    "7.0.0": "c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016",
}

# Hard-coded defaults of commit 614ab90 (before configuration support), i.e. the
# provisional validity defaults listed in the M1 acceptance response.
DEFAULTS_614AB90 = {
    ("measurement_validity", "latency", "max_secondary_ratio"): 0.5,
    ("measurement_validity", "latency", "max_phase_residual_rad"): 0.05,
    ("measurement_validity", "latency", "min_correlation"): 0.5,
    ("method_defaults", "latency", "phase_fit_threshold_db"): -20.0,
    ("measurement_validity", "harmonic_fit", "max_condition_number"): 1e6,
    ("measurement_validity", "harmonic_fit", "min_effective_observation_factor"): 2.0,
    ("measurement_validity", "fundamental_inference", "tie_margin"): 0.01,
    ("measurement_validity", "fundamental_inference", "ambiguity_margin"): 0.2,
    ("measurement_validity", "fundamental_inference", "min_explained"): 0.5,
    ("measurement_validity", "fundamental_inference", "peak_threshold_db"): -60.0,
    ("measurement_validity", "fundamental_inference", "max_peaks"): 40,
    ("measurement_validity", "fundamental_inference", "max_divisor"): 10,
    ("measurement_validity", "fundamental_inference", "match_tol_bins"): 0.25,
    ("measurement_validity", "fundamental_inference", "hint_tolerance"): 0.03,
    ("measurement_validity", "fundamental_inference", "missing_level_db"): -60.0,
    ("measurement_validity", "fundamental_inference", "max_refine_orders"): 20,
    ("measurement_validity", "dominant_frequency", "min_power_fraction"): 0.1,
    ("method_defaults", "harmonic_fit", "weighting"): "hann",
    ("method_defaults", "spectrum", "band_edge_mode"): "fractional",
    ("method_defaults", "distortion", "default_band_hz"): [20.0, 20000.0],
    ("method_defaults", "distortion", "max_harmonic"): 50,
    ("method_defaults", "distortion", "excluded_order_half_width_bins"): 3,
    ("product_acceptance", "profiles", "transparent", "gain_db"): 0.01,
    ("product_acceptance", "profiles", "transparent", "tuning_cents"): 0.1,
    ("product_acceptance", "profiles", "transparent", "latency_discrepancy_samples"): 0.0,
    ("product_acceptance", "profiles", "transparent", "clean_oscillator_dbc"): -90.0,
}


# --------------------------------------------------------------------------- immutability

def test_released_configurations_are_unchanged():
    idx = config.read_index()
    listed = {e["version"]: e["sha256"] for e in idx["versions"]}
    for version, digest in RELEASED.items():
        assert listed.get(version) == digest, f"released configuration {version} was removed or edited"
        cfg = config.load(version)
        assert cfg.sha256 == digest and cfg.version == version
    assert idx["default"] in listed


def test_every_listed_version_loads_and_matches_its_hash():
    for v in config.builtin_versions():
        cfg = config.load(v)
        assert cfg.sha256 == config.canonical_sha256(
            json.loads((config.CONFIG_DIR / f"measurement-config-{v}.json").read_text(encoding="utf-8")))


def test_hash_is_independent_of_line_endings_and_whitespace():
    raw = (config.CONFIG_DIR / "measurement-config-1.0.0.json").read_text(encoding="utf-8")
    a = config.canonical_sha256(json.loads(raw))
    b = config.canonical_sha256(json.loads(raw.replace("\n", "\r\n")))
    c = config.canonical_sha256(json.loads(json.dumps(json.loads(raw))))
    assert a == b == c == RELEASED["1.0.0"]


def test_edited_builtin_configuration_is_rejected(tmp_path, monkeypatch):
    d = tmp_path / "configs"
    shutil.copytree(config.CONFIG_DIR, d)
    p = d / "measurement-config-1.0.0.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["sections"]["measurement_validity"]["latency"]["max_secondary_ratio"] = 0.6  # silent edit
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    monkeypatch.setattr(config, "CONFIG_DIR", d)
    monkeypatch.setattr(config, "INDEX_PATH", d / "index.json")
    with pytest.raises(MeasurementError) as ei:
        config.load("1.0.0")
    assert ei.value.code == errors.CONFIG_INVALID and "immutable" in ei.value.message


# --------------------------------------------------------------------------- 1.0.0 content

@pytest.mark.parametrize("path,value", list(DEFAULTS_614AB90.items()), ids=[".".join(p) for p in DEFAULTS_614AB90])
def test_config_1_0_0_equals_pre_configuration_defaults(path, value):
    assert config.load("1.0.0").get(*path) == value


def test_sections_separate_the_five_threshold_categories():
    cfg = config.load("1.0.0")
    for s in config.SECTIONS:
        assert cfg.get(s) is not None
    assert cfg.get("regression_comparison", "values") == {}  # no baselines in M1
    assert "not" in cfg.get("product_acceptance", "profiles", "transparent", "status")  # not approved
    for name in ("modern", "character", "vintage", "hardware"):
        assert "requires owner approval" in cfg.get("product_acceptance", "profiles", name, "status")


CASE_MODULES = ("cases.py", "cases_m2_1.py", "cases_m2_1_ca.py")
M2_2_MODULES = ("cases_m2_2.py",)          # pinned to configuration 5.0.0


def _used_tolerance_keys(modules=("cases.py",)) -> set[str]:
    keys = set()
    for name in modules:
        keys |= _keys_in(REPO / "src" / "dsp_lab" / "runner" / name)
    return keys


def _keys_in(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    keys = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "K" and node.args and isinstance(node.args[0], ast.Constant):
                keys.add(node.args[0].value)
            if node.func.id == "TK" and len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                keys.add(node.args[1].value)
    return keys


def test_analyzer_tolerance_keys_match_the_lab_cases():
    """1.0.0 holds exactly the tolerances of the M1 cases; the default (4.0.0)
    holds exactly those of the M1 and M2.1 cases (including the corrective-action cases)."""
    configured = set(config.load("1.0.0").get("analyzer_tolerances", "values"))
    used = _used_tolerance_keys()
    assert used - configured == set(), "lab cases use tolerances missing from the configuration"
    assert configured - used == set(), "configuration holds analyzer tolerances no case uses"
    configured2 = set(config.load(None).get("analyzer_tolerances", "values"))
    used2 = _used_tolerance_keys(CASE_MODULES)
    assert used2 - configured2 == set(), "lab cases use tolerances missing from the default configuration"
    assert configured2 - used2 == set(), "default configuration holds analyzer tolerances no case uses"
    # M2.2: the candidate 5.0.0 (pinned by the LAB-SP cases) holds exactly the tolerances of all cases
    configured5 = set(config.load("5.0.0").get("analyzer_tolerances", "values"))
    used5 = _used_tolerance_keys(CASE_MODULES + M2_2_MODULES)
    assert used5 - configured5 == set(), "lab cases use tolerances missing from configuration 5.0.0"
    assert configured5 - used5 == set(), "configuration 5.0.0 holds analyzer tolerances no case uses"
    # M2.2 corrective actions: 6.0.0 is 5.0.0 plus one method setting; same tolerances, no tolerance added
    assert config.load("6.0.0").get("analyzer_tolerances", "values") == config.load("5.0.0").get(
        "analyzer_tolerances", "values")


def test_configuration_6_0_0_is_5_0_0_plus_the_kernel_model_term():
    c5, c6 = config.load("5.0.0").data["sections"], config.load("6.0.0").data["sections"]
    sp = c6["method_defaults"]["secondary_paths"]
    assert sp.pop("kernel_model_term") == "measured_mismatch"
    assert c6 == c5, "6.0.0 must keep every 5.0.0 value and add only method_defaults.secondary_paths.kernel_model_term"
    assert config.default_version() == "4.0.0"


def test_configuration_7_0_0_is_6_0_0_plus_the_revision_3_selections():
    c6, c7 = config.load("6.0.0").data["sections"], config.load("7.0.0").data["sections"]
    sp = c7["method_defaults"]["secondary_paths"]
    assert sp.pop("arrival_fit_weighting") == "noise_weighted"
    assert sp.pop("paired_response_rule") == "symmetric_mirror"
    assert sp.pop("pruned_arrival_reentry") == "excluded_on_repeat"
    assert c7 == c6, "7.0.0 must keep every 6.0.0 value and add only the three revision-3 selections"
    assert config.default_version() == "4.0.0"


@pytest.mark.parametrize("key", ["arrival_fit_weighting", "paired_response_rule", "pruned_arrival_reentry"])
def test_revision_3_selections_are_required_and_validated_from_major_7(tmp_path, key):
    data = json.loads((config.CONFIG_DIR / "measurement-config-7.0.0.json").read_text(encoding="utf-8"))
    data["sections"]["method_defaults"]["secondary_paths"][key] = "sometimes"
    p = tmp_path / "v7.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(MeasurementError) as ei:
        config.load(p)
    assert ei.value.code == errors.CONFIG_INVALID and key in ei.value.message
    del data["sections"]["method_defaults"]["secondary_paths"][key]
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(MeasurementError) as ei:
        config.load(p)
    assert ei.value.code == errors.CONFIG_INVALID
    data["version"] = "6.9.0"          # a 6.x file does not need the revision-3 selections
    p.write_text(json.dumps(data), encoding="utf-8")
    assert config.load(p).version == "6.9.0"


def test_no_numeric_tolerance_literals_remain_in_lab_cases():
    """Every non-exact lab tolerance bound must come from the configuration
    (fixtures that test the policy engine with defective thresholds excepted)."""
    offenders = []
    for name in CASE_MODULES + M2_2_MODULES:
        tree = ast.parse((REPO / "src" / "dsp_lab" / "runner" / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "T" \
                    and len(node.args) > 1:
                kind, bound = node.args[0], node.args[1]
                if isinstance(kind, ast.Constant) and kind.value != "exact":
                    if any(isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) for n in ast.walk(bound)):
                        offenders.append(f"{name}:{node.lineno}")
    assert offenders == [], f"literal tolerance bounds at {offenders}"


# --------------------------------------------------------------------------- validation

def _write_variant(tmp_path: Path, mutate) -> Path:
    data = json.loads((config.CONFIG_DIR / "measurement-config-1.0.0.json").read_text(encoding="utf-8"))
    mutate(data)
    p = tmp_path / "variant.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def _set(path, value):
    def m(d):
        cur = d["sections"]
        for k in path[:-1]:
            cur = cur[k]
        cur[path[-1]] = value
    return m


def _del(path):
    def m(d):
        cur = d["sections"]
        for k in path[:-1]:
            cur = cur[k]
        del cur[path[-1]]
    return m


INVALID = [
    ("infinite condition limit (would disable the check)",
     _set(("measurement_validity", "harmonic_fit", "max_condition_number"), math.inf)),
    ("observation factor 0 (would disable the check)",
     _set(("measurement_validity", "harmonic_fit", "min_effective_observation_factor"), 0.0)),
    ("secondary ratio above 1 (would disable the ambiguity check)",
     _set(("measurement_validity", "latency", "max_secondary_ratio"), 1.5)),
    ("zero phase residual limit", _set(("measurement_validity", "latency", "max_phase_residual_rad"), 0.0)),
    ("negative analyzer tolerance", _set(("analyzer_tolerances", "values", "frequency_cents"), -1e-4)),
    ("non-numeric threshold", _set(("measurement_validity", "latency", "min_correlation"), "0.5")),
    ("boolean max_peaks", _set(("measurement_validity", "fundamental_inference", "max_peaks"), True)),
    ("unknown weighting", _set(("method_defaults", "harmonic_fit", "weighting"), "blackman")),
    ("inverted default band", _set(("method_defaults", "distortion", "default_band_hz"), [20000.0, 20.0])),
    ("missing validity setting", _del(("measurement_validity", "latency", "max_secondary_ratio"))),
    ("missing section", lambda d: d["sections"].pop("platform_numerical")),
    ("wrong schema", lambda d: d.update(schema="dsp-lab.measurement-config/0")),
    ("non-semver version", lambda d: d.update(version="1.0")),
]


@pytest.mark.parametrize("label,mutate", INVALID, ids=[i[0] for i in INVALID])
def test_invalid_configuration_is_rejected(tmp_path, label, mutate):
    with pytest.raises(MeasurementError) as ei:
        config.load(_write_variant(tmp_path, mutate))
    assert ei.value.code == errors.CONFIG_INVALID


def test_valid_variant_file_loads_with_its_own_identity(tmp_path):
    def m(d):
        d["version"] = "1.0.1"
        d["status"] = "candidate"
        d["sections"]["measurement_validity"]["latency"]["max_phase_residual_rad"] = 0.1
    cfg = config.load(_write_variant(tmp_path, m))
    assert cfg.version == "1.0.1" and cfg.source == "file:variant.json"
    assert cfg.sha256 != RELEASED["1.0.0"] and cfg.validity("latency", "max_phase_residual_rad") == 0.1


def test_unknown_override_and_out_of_range_override_are_rejected():
    cfg = config.load("1.0.0")
    for bad in ({"measurement_validity.latency.no_such_key": 1.0}, {"no.such.section": 1},
                {"measurement_validity.latency.max_secondary_ratio": 2.0}):
        with pytest.raises(MeasurementError) as ei:
            cfg.with_overrides(bad)
        assert ei.value.code == errors.CONFIG_INVALID


def test_use_restores_the_previous_configuration_after_an_exception():
    before = config.active()
    with pytest.raises(RuntimeError):
        with config.overridden({"measurement_validity.latency.max_secondary_ratio": 0.3}):
            assert config.active().validity("latency", "max_secondary_ratio") == 0.3
            raise RuntimeError
    assert config.active() is before


def test_unknown_tolerance_category_is_error():
    tol = policy.Tolerance("abs", 1.0, "dB", "x", category="bogus")
    assert policy.evaluate(1.0, 1.0, tol)[0] == policy.ERROR


# --------------------------------------------------------------------------- analyzers read config

FS = 48000.0


def test_condition_limit_is_read_at_call_time():
    x = gen.harmonic_series(FS, 8192, 1000.0, [0.5, 0.05, 0.02])
    assert frequency.estimate_frequency(x, FS, n_harmonics=3).fit_diagnostics["condition_limit"] == 1e6
    with config.overridden({"measurement_validity.harmonic_fit.max_condition_number": 1.0}):
        with pytest.raises(MeasurementError) as ei:
            frequency.estimate_frequency(x, FS, n_harmonics=3)
    assert ei.value.code == errors.ILL_CONDITIONED and ei.value.details["condition_limit"] == 1.0


def test_dominant_power_gate_is_read_at_call_time():
    x = gen.sine(FS, 8192, 1000.0, 0.5) + gen.white_noise(8192, 0.2, seed=7)  # tone carries ~76 % of AC power
    assert frequency.estimate_frequency(x, FS).power_fraction > 0.5
    with config.overridden({"measurement_validity.dominant_frequency.min_power_fraction": 0.99}):
        with pytest.raises(MeasurementError) as ei:
            frequency.estimate_frequency(x, FS)
    assert ei.value.code == errors.NO_FUNDAMENTAL


def test_latency_thresholds_are_read_at_call_time_and_recorded():
    x = gen.white_noise(4096, 0.3, seed=11)
    y = np.concatenate([np.zeros(25), x])[: x.size] + gen.white_noise(4096, 0.003, seed=12)
    r = latency.measure_latency(x, y, FS)
    assert (r.max_phase_residual_rad, r.max_secondary_ratio, r.min_correlation, r.refine_threshold_db) == \
        (0.05, 0.5, 0.5, -20.0)
    limit = r.phase_residual_rms_rad / 2.0
    with config.overridden({"measurement_validity.latency.max_phase_residual_rad": limit}):
        with pytest.raises(MeasurementError) as ei:
            latency.measure_latency(x, y, FS)
    assert ei.value.code == errors.LATENCY_MODEL_INVALID
    assert ei.value.details["diagnostics"]["max_phase_residual_rad"] == limit


def test_distortion_and_band_edge_defaults_are_read_at_call_time():
    x = gen.harmonic_series(FS, 48000, 200.0, [1.0 / k for k in range(1, 21)])
    # 100 in-band orders; the configured cap (50) counts orders 2..50
    assert distortion.measure_distortion(x, FS).harmonics_counted == 49
    with config.overridden({"method_defaults.distortion.max_harmonic": 5}):
        d = distortion.measure_distortion(x, FS)
    assert d.harmonics_counted == 4 and d.thd_is_order_limited
    psd = spectrum.power_spectral_density(gen.white_noise(1024, 1.0, seed=3), FS, "hann")
    df = FS / 1024
    frac = spectrum.band_power(psd, 10 * df, 20 * df)
    with config.overridden({"method_defaults.spectrum.band_edge_mode": "inclusive"}):
        incl = spectrum.band_power(psd, 10 * df, 20 * df)
    assert incl == spectrum.band_power(psd, 10 * df, 20 * df, edge="inclusive") != frac


# --------------------------------------------------------------------------- reports

def test_report_records_the_active_configuration_and_overrides(schema_validator):
    # M1 regression test, kept unchanged in substance: run under 1.0.0 explicitly
    # now that the index default is 2.0.0 (M2.1).
    from dsp_lab.reporting.report import build_report
    with config.use(config.load("1.0.0")), \
            config.overridden({"measurement_validity.latency.max_secondary_ratio": 0.4}):
        rep = build_report("latency", [], argv=["latency"], started_utc="2026-11-30T00:00:00Z")
    mc = rep["measurement_config"]
    assert mc["version"] == "1.0.0" and mc["sha256"] == RELEASED["1.0.0"]
    assert mc["overrides"] == [{"setting": "measurement_validity.latency.max_secondary_ratio", "value": 0.4}]
    assert mc["settings"]["measurement_validity"]["latency"]["max_secondary_ratio"] == 0.4
    assert "secondary/main < 0.4" in " ".join(rep["limitations"])
    assert rep["invocation"]["reproduction_command"] == "python -m dsp_lab --config 1.0.0 latency"
    assert not list(schema_validator.iter_errors(rep))


def test_committed_reports_stay_valid_under_their_own_schema_version(tmp_path, schema_validator):
    """Every committed CI evidence report validates against the schema of its own
    version: version 1 (before LAB-M1-012) against the archived schema, version 2
    against the current one. Version 1 reports must still render."""
    jsonschema = pytest.importorskip("jsonschema")
    from dsp_lab.cli import main
    v1 = jsonschema.Draft202012Validator(json.loads(
        (REPO / "schemas" / "archive" / "dsp-lab-report-1.schema.json").read_text(encoding="utf-8")))
    validators = {"dsp-lab.report/1": v1, "dsp-lab.report/2": schema_validator}
    reports = sorted((REPO / "ci-evidence").glob("run-*/*/validate-lab.json"))
    by_version: dict[str, list[Path]] = {}
    for p in reports:
        data = json.loads(p.read_text(encoding="utf-8"))
        assert data["schema_version"] in validators, p
        assert not list(validators[data["schema_version"]].iter_errors(data)), p
        by_version.setdefault(data["schema_version"], []).append(p)
    assert by_version.get("dsp-lab.report/1"), "historical (version 1) CI evidence expected"
    out = tmp_path / "old.html"
    assert main(["report", str(by_version["dsp-lab.report/1"][0]), "--html", str(out)]) == 0
    assert "predates versioned configurations" in out.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- approvals (OWNER-004)

INDEX_1_0_0_STATUS = ("provisional: engineering-judgement values accepted at source-review level (ChatGPT M1 "
                      "acceptance response, 2026-11-30); product-owner approval pending")


def test_owner_approval_is_recorded_without_touching_the_released_configuration():
    entry = next(e for e in config.read_index()["versions"] if e["version"] == "1.0.0")
    assert entry["sha256"] == RELEASED["1.0.0"] and entry["status"] == INDEX_1_0_0_STATUS  # index unchanged
    raw = json.loads((config.CONFIG_DIR / entry["file"]).read_text(encoding="utf-8"))
    assert config.canonical_sha256(raw) == RELEASED["1.0.0"]                              # file unchanged
    decision = next(d for d in config.read_approvals() if d["version"] == "1.0.0")
    assert decision["decision"] == "OWNER-004" and decision["sha256"] == RELEASED["1.0.0"]
    cfg = config.load("1.0.0")
    assert cfg.status == decision["status"] and "OWNER-004" in cfg.status
    assert cfg.sha256 == RELEASED["1.0.0"]


def test_approval_for_different_content_is_rejected(tmp_path, monkeypatch):
    d = tmp_path / "configs"
    shutil.copytree(config.CONFIG_DIR, d)
    data = json.loads((d / "approvals.json").read_text(encoding="utf-8"))
    data["decisions"][0]["sha256"] = "0" * 64
    (d / "approvals.json").write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(config, "CONFIG_DIR", d)
    monkeypatch.setattr(config, "INDEX_PATH", d / "index.json")
    monkeypatch.setattr(config, "APPROVALS_PATH", d / "approvals.json")
    with pytest.raises(MeasurementError) as ei:
        config.load("1.0.0")
    assert ei.value.code == errors.CONFIG_INVALID and "OWNER-004" in ei.value.message


# --------------------------------------------------------------------------- 2.0.0 (M2.1)

def _leaves(d, path=()):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from _leaves(v, path + (k,))
        else:
            yield path + (k,), v


def test_config_2_0_0_is_a_strict_superset_of_1_0_0():
    """Every 1.0.0 setting exists in 2.0.0 with an identical value, so the M1
    cases behave identically under both (CI also compares them check by check)."""
    s1 = dict(_leaves(config.load("1.0.0").data["sections"]))
    s2 = dict(_leaves(config.load("2.0.0").data["sections"]))
    assert [k for k, v in s1.items() if k not in s2 or s2[k] != v] == []
    added = {k for k in s2 if k not in s1}
    assert any(k[:2] == ("measurement_validity", "transfer") for k in added)
    assert any(k[:2] == ("method_defaults", "transfer") for k in added)


def test_default_configuration_is_4_0_0_and_earlier_versions_still_load():
    # The default moved 2.0.0 -> 3.0.0 (M2.1 corrective actions, approved as D7 / OWNER-021) -> 4.0.0
    # (engineering decisions E2/E3, authorised by OWNER-023); 1.0.0, 2.0.0 and 3.0.0 load unchanged.
    assert config.default_version() == "4.0.0"
    assert config.load(None).sha256 == RELEASED["4.0.0"]
    for v in ("3.0.0", "2.0.0", "1.0.0"):
        assert config.load(v).sha256 == RELEASED[v]


def test_transfer_keys_are_required_from_major_version_2_only(tmp_path):
    data = json.loads((config.CONFIG_DIR / "measurement-config-2.0.0.json").read_text(encoding="utf-8"))
    del data["sections"]["measurement_validity"]["transfer"]["min_coherence"]
    p = tmp_path / "v2.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(MeasurementError) as ei:
        config.load(p)
    assert ei.value.code == errors.CONFIG_INVALID and "min_coherence" in ei.value.message
    data["version"] = "1.9.0"          # a 1.x file does not need the M2.1 keys
    p.write_text(json.dumps(data), encoding="utf-8")
    assert config.load(p).version == "1.9.0"


@pytest.mark.parametrize("key,value", [
    ("excitation_threshold_db", 0.0), ("min_coherence", 1.0), ("max_phase_step_rad", 4.0),
    ("max_acausal_energy_ratio", 0.0), ("min_valid_bins", 0)])
def test_out_of_range_transfer_validity_is_rejected(tmp_path, key, value):
    data = json.loads((config.CONFIG_DIR / "measurement-config-2.0.0.json").read_text(encoding="utf-8"))
    data["sections"]["measurement_validity"]["transfer"][key] = value
    p = tmp_path / "v2.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(MeasurementError) as ei:
        config.load(p)
    assert ei.value.code == errors.CONFIG_INVALID


def test_2_0_0_carries_all_owner_005_profiles_without_new_targets():
    pa = config.load("2.0.0").get("product_acceptance")
    assert set(pa["profiles"]) == {"transparent", "modern", "character", "vintage", "embedded", "hardware"}
    for name in ("modern", "character", "vintage", "embedded", "hardware"):
        assert set(pa["profiles"][name]) == {"status"}, "no unapproved targets"
    assert "not penalised" in pa["intentional_characteristics"]["rule"]


def test_owner_approval_of_2_0_0_is_recorded_without_touching_the_released_configuration():
    """OWNER-015/016: 2.0.0 approved as the M2 development default (thresholds provisional),
    recorded in approvals.json; the file and its index entry keep the released hash."""
    entry = next(e for e in config.read_index()["versions"] if e["version"] == "2.0.0")
    assert entry["sha256"] == RELEASED["2.0.0"]
    raw = json.loads((config.CONFIG_DIR / "measurement-config-2.0.0.json").read_text(encoding="utf-8"))
    assert config.canonical_sha256(raw) == RELEASED["2.0.0"]
    decision = next(d for d in config.read_approvals() if d["version"] == "2.0.0")
    assert decision["sha256"] == RELEASED["2.0.0"] and "OWNER-015" in decision["decision"]
    cfg = config.load("2.0.0")
    assert "OWNER-015" in cfg.status and "provisionally" in cfg.status and cfg.sha256 == RELEASED["2.0.0"]


# --------------------------------------------------------------------------- 3.0.0 (M2.1 corrective actions)

CORRECTIVE_KEYS = {
    ("measurement_validity", "transfer", "capture_tail_peak_max_db"),
    ("measurement_validity", "transfer", "tail_peak_above_noise_max_db"),
    ("measurement_validity", "transfer", "max_stimulus_period_deviation"),
    ("measurement_validity", "transfer", "min_level_difference_db"),
    ("measurement_validity", "transfer", "max_stimulus_shape_deviation"),
    ("measurement_validity", "transfer", "min_common_coverage"),
    ("method_defaults", "transfer", "tail_window_samples"),
}


def test_config_3_0_0_is_a_strict_superset_of_2_0_0():
    """Every 2.0.0 setting (and so every 1.0.0 setting) exists in 3.0.0 with an identical value; the
    only additions are the corrective-action settings (LAB-M2-004, 005, 007). No tolerance was changed."""
    s2 = dict(_leaves(config.load("2.0.0").data["sections"]))
    s3 = dict(_leaves(config.load("3.0.0").data["sections"]))
    assert [k for k, v in s2.items() if k not in s3 or s3[k] != v] == []
    assert {k for k in s3 if k not in s2} == CORRECTIVE_KEYS
    assert config.load("3.0.0").sha256 == RELEASED["3.0.0"]


def test_config_3_0_0_approval_is_recorded_and_earlier_approvals_are_unchanged():
    """D7 (OWNER-021): 3.0.0 approved as the M2 development default, thresholds provisional. The approval is a
    separate record that matches the released 3.0.0 content; the 2.0.0 (OWNER-015/016) and 1.0.0 (OWNER-004)
    records still match theirs. (At submission of 6f4ccf3 no 3.0.0 approval existed.)"""
    dec = [d for d in config.read_approvals() if d["version"] == "3.0.0"]
    assert len(dec) == 1 and dec[0]["decision"] == "OWNER-021" and dec[0]["sha256"] == RELEASED["3.0.0"]
    cfg = config.load("3.0.0")
    assert "OWNER-021" in cfg.status and "provisionally" in cfg.status and "not product acceptance" in cfg.status
    assert "OWNER-015" in config.load("2.0.0").status and "OWNER-004" in config.load("1.0.0").status


def test_corrective_keys_are_required_only_from_major_3():
    keys2, keys3 = set(config.required_keys("2.0.0")), set(config.required_keys("3.0.0"))
    assert CORRECTIVE_KEYS.isdisjoint(keys2) and CORRECTIVE_KEYS <= keys3


# --------------------------------------------------------------------------- 4.0.0 (engineering decisions E2, E3)

E2_E3_KEYS = {
    ("measurement_validity", "transfer", "max_ir_ramp_wrap_sensitivity_samples"),
    ("analyzer_tolerances", "values", "gd_absolute_numerical_accuracy_samples"),
}


def test_config_4_0_0_is_a_strict_superset_of_3_0_0():
    """Every 3.0.0 setting (and so every earlier one) is in 4.0.0 with an identical value; the only additions are
    the two E2/E3 settings, both 1e-6 samples. No existing tolerance or threshold changed."""
    s3 = dict(_leaves(config.load("3.0.0").data["sections"]))
    s4 = dict(_leaves(config.load("4.0.0").data["sections"]))
    assert [k for k, v in s3.items() if k not in s4 or s4[k] != v] == []
    assert {k for k in s4 if k not in s3} == E2_E3_KEYS
    assert all(s4[k] == 1e-6 for k in E2_E3_KEYS)
    assert config.load("4.0.0").sha256 == RELEASED["4.0.0"]


def test_config_4_0_0_owner_authorisation_is_recorded():
    """OWNER-023: 4.0.0 authorised as the M2 development default subject to successful validation."""
    dec = [d for d in config.read_approvals() if d["version"] == "4.0.0"]
    assert len(dec) == 1 and dec[0]["decision"] == "OWNER-023" and dec[0]["sha256"] == RELEASED["4.0.0"]
    assert "subject to successful validation" in config.load("4.0.0").status


def test_e2_e3_keys_are_required_only_from_major_4():
    keys3, keys4 = set(config.required_keys("3.0.0")), set(config.required_keys("4.0.0"))
    assert E2_E3_KEYS.isdisjoint(keys3) and E2_E3_KEYS <= keys4
