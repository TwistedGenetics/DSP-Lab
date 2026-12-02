"""Versioned measurement configuration (LAB-M1-012).

One JSON document per version under ``dsp_lab/configs/`` holds every number
that decides a lab result, separated by purpose:

* ``analyzer_tolerances``   - mathematical tolerances used by validate-lab to
                              judge the analyzers against analytic references;
* ``measurement_validity``  - thresholds that make a measurement invalid (ERROR);
* ``method_defaults``       - default method parameters (band, order cap, ...);
* ``product_acceptance``    - provisional product targets (owner approval needed);
* ``regression_comparison`` - baseline comparison thresholds (none in M1);
* ``platform_numerical``    - cross-platform agreement requirements.

Released versions are immutable: ``configs/index.json`` records the SHA-256 of
each version's canonical JSON and loading a built-in version whose content
no longer matches its recorded hash is an error. A change of any value needs
a new version file. Every report embeds the active configuration (identity,
hash, overrides and all settings).

The active configuration is process-global (the CLI sets it once per
invocation); ``use()`` scopes a different configuration for tests.
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from dsp_lab import errors
from dsp_lab.errors import MeasurementError

CONFIG_SCHEMA = "dsp-lab.measurement-config/1"
CONFIG_DIR = Path(__file__).resolve().parent / "configs"
INDEX_PATH = CONFIG_DIR / "index.json"
# Owner and review decisions about released versions (OWNER-004): kept apart from
# the immutable configuration files and their index entries.
APPROVALS_PATH = CONFIG_DIR / "approvals.json"

SECTIONS = ("analyzer_tolerances", "measurement_validity", "method_defaults", "product_acceptance",
            "regression_comparison", "platform_numerical")
# Tolerance categories recorded on every check (runner.policy.Tolerance.category).
CATEGORIES = ("analyzer_tolerance", "measurement_validity", "product_acceptance", "regression_comparison",
              "platform_numerical")

_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def _finite(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _in(lo: float, hi: float, *, lo_open: bool = False, hi_open: bool = False):
    def ok(v: Any) -> bool:
        if not _finite(v):
            return False
        v = float(v)
        return (v > lo if lo_open else v >= lo) and (v < hi if hi_open else v <= hi)
    return ok


def _int_in(lo: int, hi: int):
    return lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


# Keys the analyzers read, with their admissible ranges. A configuration that
# lacks one of these, or holds an out-of-range value, is rejected at load time.
REQUIRED: dict[tuple[str, ...], Any] = {
    ("measurement_validity", "latency", "max_secondary_ratio"): _in(0.0, 1.0, lo_open=True),
    ("measurement_validity", "latency", "max_phase_residual_rad"): _in(0.0, math.pi, lo_open=True),
    ("measurement_validity", "latency", "min_correlation"): _in(0.0, 1.0, lo_open=True),
    ("measurement_validity", "harmonic_fit", "max_condition_number"): _in(1.0, math.inf, hi_open=True),
    ("measurement_validity", "harmonic_fit", "min_effective_observation_factor"): _in(1.0, 1e3),
    ("measurement_validity", "fundamental_inference", "tie_margin"): _in(0.0, 1.0, hi_open=True),
    ("measurement_validity", "fundamental_inference", "ambiguity_margin"): _in(0.0, 1.0, hi_open=True),
    ("measurement_validity", "fundamental_inference", "min_explained"): _in(0.0, 1.0, lo_open=True),
    ("measurement_validity", "fundamental_inference", "peak_threshold_db"): _in(-300.0, 0.0, hi_open=True),
    ("measurement_validity", "fundamental_inference", "max_peaks"): _int_in(1, 10000),
    ("measurement_validity", "fundamental_inference", "max_divisor"): _int_in(1, 1000),
    ("measurement_validity", "fundamental_inference", "match_tol_bins"): _in(0.0, 0.5, lo_open=True),
    ("measurement_validity", "fundamental_inference", "hint_tolerance"): _in(0.0, 0.5, lo_open=True),
    ("measurement_validity", "fundamental_inference", "missing_level_db"): _in(-300.0, 0.0, hi_open=True),
    ("measurement_validity", "fundamental_inference", "max_refine_orders"): _int_in(1, 1000),
    ("measurement_validity", "dominant_frequency", "min_power_fraction"): _in(0.0, 1.0, lo_open=True),
    ("measurement_validity", "thd_full_band_estimate", "max_noise_contamination"): _in(0.0, 1.0, lo_open=True),
    ("method_defaults", "harmonic_fit", "weighting"): lambda v: v in ("hann", "none"),
    ("method_defaults", "latency", "phase_fit_threshold_db"): _in(-300.0, 0.0, hi_open=True),
    ("method_defaults", "distortion", "default_band_hz"): (
        lambda v: isinstance(v, list) and len(v) == 2 and all(_finite(e) for e in v) and 0.0 <= v[0] < v[1]),
    ("method_defaults", "distortion", "max_harmonic"): _int_in(2, 10000),
    ("method_defaults", "spectrum", "band_edge_mode"): lambda v: v in ("fractional", "inclusive"),
    ("method_defaults", "distortion", "excluded_order_half_width_bins"): _int_in(0, 1000),
}


def _in_choices(*choices: str):
    return lambda v: v in choices


# Keys required from a given MAJOR version on (M2.1 added them in 2.0.0). Older
# released versions are validated against the keys they were released with, so
# 1.0.0 keeps loading unchanged.
REQUIRED_FROM_MAJOR: dict[int, dict[tuple[str, ...], Any]] = {
    2: {
        ("measurement_validity", "transfer", "excitation_threshold_db"): _in(-300.0, 0.0, hi_open=True),
        ("measurement_validity", "transfer", "response_null_db"): _in(-400.0, 0.0, hi_open=True),
        ("measurement_validity", "transfer", "min_valid_bins"): _int_in(1, 10 ** 9),
        ("measurement_validity", "transfer", "min_snr_db"): _in(-100.0, 300.0),
        ("measurement_validity", "transfer", "min_coherence"): _in(0.0, 1.0, lo_open=True, hi_open=True),
        ("measurement_validity", "transfer", "max_period_deviation_db"): _in(-400.0, 0.0),
        ("measurement_validity", "transfer", "capture_tail_max_db"): _in(-400.0, 0.0),
        ("measurement_validity", "transfer", "tail_above_noise_max_db"): _in(0.0, 100.0),
        ("measurement_validity", "transfer", "max_acausal_energy_ratio"): _in(0.0, 1.0, lo_open=True),
        ("measurement_validity", "transfer", "max_level_deviation"): _in(0.0, 1e3, lo_open=True),
        ("measurement_validity", "transfer", "max_repeat_deviation"): _in(0.0, 1e3, lo_open=True),
        ("measurement_validity", "transfer", "max_phase_step_rad"): _in(0.0, math.pi, lo_open=True, hi_open=True),
        ("method_defaults", "transfer", "group_delay_method"): _in_choices("phase-difference", "ir-ramp"),
        ("method_defaults", "transfer", "regularization_beta"): _in(0.0, 1.0),
        ("method_defaults", "transfer", "tail_fraction"): _in(0.0, 0.5, lo_open=True),
        ("method_defaults", "transfer", "acausal_guard_ms"): _in(0.0, 1000.0),
        ("method_defaults", "transfer", "warmup_periods"): _int_in(1, 100),
        ("method_defaults", "transfer", "welch_segment"): _int_in(8, 1 << 24),
        ("method_defaults", "transfer", "welch_overlap"): _in(0.0, 1.0, hi_open=True),
    },
    3: {  # M2.1 corrective actions (LAB-M2-004, 005, 007)
        ("measurement_validity", "transfer", "capture_tail_peak_max_db"): _in(-400.0, 0.0),
        ("measurement_validity", "transfer", "tail_peak_above_noise_max_db"): _in(0.0, 100.0),
        ("measurement_validity", "transfer", "max_stimulus_period_deviation"): _in(0.0, 1.0, lo_open=True),
        ("measurement_validity", "transfer", "min_level_difference_db"): _in(0.0, 200.0, lo_open=True),
        ("measurement_validity", "transfer", "max_stimulus_shape_deviation"): _in(0.0, 1.0, lo_open=True),
        ("measurement_validity", "transfer", "min_common_coverage"): _in(0.0, 1.0, lo_open=True),
        ("method_defaults", "transfer", "tail_window_samples"): _int_in(1, 1 << 24),
    },
    4: {  # M2.1 engineering decisions E2 and E3 (owner decision OWNER-023)
        ("measurement_validity", "transfer", "max_ir_ramp_wrap_sensitivity_samples"): _in(0.0, 1.0e6),
        ("analyzer_tolerances", "values", "gd_absolute_numerical_accuracy_samples"): _in(0.0, 1.0, lo_open=True),
    },
    5: {  # M2.2 secondary paths and residual echoes (candidate; owner approval of the final values pending)
        ("measurement_validity", "secondary_paths", "false_alarm_probability"): _in(0.0, 0.5, lo_open=True),
        ("measurement_validity", "secondary_paths", "kernel_model_margin_db"): _in(-200.0, 0.0),
        ("measurement_validity", "secondary_paths", "numerical_floor_rel"): _in(0.0, 1e-3, lo_open=True),
        ("measurement_validity", "secondary_paths", "ringing_regrowth_margin_db"): _in(0.0, 60.0),
        ("measurement_validity", "secondary_paths", "ringing_continuation_margin_db"): _in(0.0, 60.0),
        ("measurement_validity", "secondary_paths", "min_arrival_shape_similarity"): _in(0.0, 1.0, lo_open=True),
        ("measurement_validity", "secondary_paths", "min_quiet_fraction"): _in(0.0, 0.5, lo_open=True),
        ("measurement_validity", "secondary_paths", "noise_scale_upper_k"): _in(0.0, 10.0),
        ("method_defaults", "secondary_paths", "max_components"): _int_in(1, 4096),
        ("method_defaults", "secondary_paths", "cluster_gap_samples"): _int_in(0, 1024),
        ("method_defaults", "secondary_paths", "declared_path_tolerance_samples"): _in(0.0, 1e6),
        ("method_defaults", "secondary_paths", "max_noise_passes"): _int_in(1, 32),
        ("analyzer_tolerances", "values", "arrival_delay_numerical_samples"): _in(0.0, 1.0, lo_open=True),
        ("analyzer_tolerances", "values", "arrival_amplitude_numerical_rel"): _in(0.0, 1.0, lo_open=True),
        ("analyzer_tolerances", "values", "ringing_energy_rel"): _in(0.0, 1.0, lo_open=True),
        ("analyzer_tolerances", "values", "ringing_decay_rel"): _in(0.0, 1.0, lo_open=True),
        ("analyzer_tolerances", "values", "detection_test_alpha"): _in(0.0, 0.5, lo_open=True),
    },
    6: {  # M2.2 corrective actions (review document 11, F-M2.2-5): selection of the model-accuracy term
        ("method_defaults", "secondary_paths", "kernel_model_term"): _in_choices("fixed_margin", "measured_mismatch"),
    },
    8: {  # M2.3 Stage B spectral line measurement (checkpoint 17 section 4; docs/M2_3_STAGE_B_PREREGISTRATION.md)
        ("measurement_validity", "lines", "false_alarm_probability"): _in(0.0, 0.5, lo_open=True),
        ("measurement_validity", "lines", "max_line_correlation"): _in(0.0, 1.0, lo_open=True, hi_open=True),
        ("measurement_validity", "lines", "max_condition_number"): _in(1.0, 1e15),
        ("measurement_validity", "lines", "rank_rtol"): _in(0.0, 1e-3, lo_open=True),
        ("measurement_validity", "lines", "refinement_tolerance_rel"): _in(0.0, 1e-3, lo_open=True),
        ("measurement_validity", "lines", "model_check_alpha"): _in(0.0, 0.5, lo_open=True),
        ("measurement_validity", "lines", "min_samples"): _int_in(8, 1 << 30),
        ("measurement_validity", "lines", "low_snr_ratio"): _in(0.0, 100.0, lo_open=True),
        ("method_defaults", "lines", "weighting"): _in_choices("rectangular", "hann"),
        ("method_defaults", "lines", "ci_level"): _in(0.0, 1.0, lo_open=True, hi_open=True),
        ("method_defaults", "lines", "max_lines"): _int_in(1, 1 << 16),
        ("method_defaults", "lines", "max_refinement_steps"): _int_in(0, 10),
        ("analyzer_tolerances", "values", "line_amplitude_numerical_rel"): _in(0.0, 1e-3, lo_open=True),
        ("analyzer_tolerances", "values", "line_amplitude_numerical_abs"): _in(0.0, 1e-3, lo_open=True),
        ("analyzer_tolerances", "values", "line_phase_numerical_rad"): _in(0.0, 1e-3, lo_open=True),
    },
    7: {  # M2.2 corrective cycle 3 (review document 12): impulse.secondary-paths revision 3 selections
        ("method_defaults", "secondary_paths", "arrival_fit_weighting"): _in_choices("uniform", "noise_weighted"),
        ("method_defaults", "secondary_paths", "paired_response_rule"): _in_choices("reported_pairs",
                                                                                   "symmetric_mirror"),
        ("method_defaults", "secondary_paths", "pruned_arrival_reentry"): _in_choices("allowed", "excluded_on_repeat"),
    },
}


def required_keys(version: str) -> dict[tuple[str, ...], Any]:
    """All keys (with range checks) that a configuration of ``version`` must hold."""
    major = int(version.split(".")[0])
    out = dict(REQUIRED)
    for m, keys in sorted(REQUIRED_FROM_MAJOR.items()):
        if major >= m:
            out.update(keys)
    return out


def canonical_sha256(data: Any) -> str:
    """SHA-256 of the canonical JSON form (sorted keys, compact separators,
    UTF-8). Independent of whitespace and line endings (git autocrlf)."""
    text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _get(d: Any, path: tuple[str, ...]) -> Any:
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            raise KeyError(".".join(path))
        cur = cur[k]
    return cur


@dataclass(frozen=True)
class MeasurementConfig:
    config_id: str
    version: str
    status: str
    sha256: str
    source: str
    data: dict[str, Any] = field(repr=False)
    overrides: tuple[tuple[str, Any], ...] = ()

    # -- access -----------------------------------------------------------------
    def get(self, *path: str) -> Any:
        try:
            return copy.deepcopy(_get(self.data["sections"], path))
        except KeyError:
            raise MeasurementError(errors.CONFIG_INVALID,
                                   f"configuration {self.label} has no setting {'.'.join(path)}") from None

    def validity(self, group: str, key: str) -> Any:
        return self.get("measurement_validity", group, key)

    def method(self, group: str, key: str) -> Any:
        return self.get("method_defaults", group, key)

    def analyzer_tolerance(self, key: str) -> float:
        return float(self.get("analyzer_tolerances", "values", key))

    def section_values(self, section: str, group: str) -> dict[str, Any]:
        v = self.get(section, group)
        if not isinstance(v, dict):
            raise MeasurementError(errors.CONFIG_INVALID, f"{section}.{group} is not a group")
        return v

    @property
    def label(self) -> str:
        return f"{self.config_id}@{self.version}" + (" (+overrides)" if self.overrides else "")

    # -- derivation ---------------------------------------------------------------
    def with_overrides(self, overrides: dict[str, Any], *, validate: bool = True) -> "MeasurementConfig":
        """A copy with dotted-path settings replaced, e.g.
        {"measurement_validity.latency.max_phase_residual_rad": 0.1}. Overrides
        are recorded in every report; the version and hash stay those of the
        base file so the provenance remains visible. ``validate=False`` exists
        only for mutation tests that must disable a validity check; such
        overrides are recorded with an UNVALIDATED marker."""
        data = copy.deepcopy(self.data)
        applied = list(self.overrides)
        for dotted, value in overrides.items():
            path = tuple(dotted.split("."))
            parent = data["sections"]
            try:
                for k in path[:-1]:
                    parent = parent[k]
                if path[-1] not in parent:
                    raise KeyError(dotted)
            except (KeyError, TypeError):
                raise MeasurementError(errors.CONFIG_INVALID, f"unknown configuration setting {dotted!r}") from None
            parent[path[-1]] = value
            applied.append((dotted if validate else f"{dotted} [UNVALIDATED]", value))
        if validate:
            _validate(data, self.source)
        return MeasurementConfig(self.config_id, self.version, self.status, self.sha256, self.source, data,
                                 tuple(applied))

    # -- reporting ----------------------------------------------------------------
    def to_report(self) -> dict[str, Any]:
        sections = {}
        for name in SECTIONS:
            body = copy.deepcopy(self.data["sections"].get(name, {}))
            if isinstance(body, dict):
                body.pop("purpose", None)
            sections[name] = body
        return {
            "schema": self.data.get("schema"),
            "config_id": self.config_id,
            "version": self.version,
            "status": self.status,
            "sha256": self.sha256,
            "source": self.source,
            "overrides": [{"setting": k, "value": v} for k, v in self.overrides],
            "settings": sections,
        }


def _validate(data: Any, source: str) -> None:
    def bad(msg: str) -> MeasurementError:
        return MeasurementError(errors.CONFIG_INVALID, f"{source}: {msg}")

    if not isinstance(data, dict):
        raise bad("root must be an object")
    if data.get("schema") != CONFIG_SCHEMA:
        raise bad(f"schema must be {CONFIG_SCHEMA!r}, got {data.get('schema')!r}")
    for k in ("config_id", "version", "status"):
        if not isinstance(data.get(k), str) or not data[k]:
            raise bad(f"missing or empty {k!r}")
    if not _SEMVER.match(data["version"]):
        raise bad(f"version {data['version']!r} is not MAJOR.MINOR.PATCH")
    sections = data.get("sections")
    if not isinstance(sections, dict):
        raise bad("missing 'sections'")
    missing = [s for s in SECTIONS if s not in sections]
    if missing:
        raise bad(f"missing sections {missing}")
    for path, ok in required_keys(data["version"]).items():
        try:
            v = _get(sections, path)
        except KeyError:
            raise bad(f"missing setting {'.'.join(path)}") from None
        if not ok(v):
            raise bad(f"setting {'.'.join(path)} = {v!r} is out of range")
    tol = sections["analyzer_tolerances"].get("values")
    if not isinstance(tol, dict):
        raise bad("analyzer_tolerances.values must be an object")
    for k, v in tol.items():
        if not _finite(v) or float(v) < 0.0:
            raise bad(f"analyzer tolerance {k} = {v!r} must be a finite number >= 0")


def read_index() -> dict[str, Any]:
    try:
        return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MeasurementError(errors.CONFIG_INVALID, f"cannot read configuration index: {exc}") from None


def read_approvals() -> list[dict[str, Any]]:
    try:
        data = json.loads(APPROVALS_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, json.JSONDecodeError) as exc:
        raise MeasurementError(errors.CONFIG_INVALID, f"cannot read configuration approvals: {exc}") from None
    return list(data.get("decisions", []))


def _approved_status(version: str, digest: str, source: str) -> str | None:
    decisions = [d for d in read_approvals() if d.get("version") == version]
    for d in decisions:
        if d.get("sha256") != digest:
            raise MeasurementError(errors.CONFIG_INVALID,
                                   f"{source}: approval {d.get('decision')} refers to content {d.get('sha256')}, "
                                   f"not the released content {digest}")
    return str(decisions[-1]["status"]) if decisions else None


def builtin_versions() -> list[str]:
    return [e["version"] for e in read_index()["versions"]]


def default_version() -> str:
    return str(read_index()["default"])


def _load_file(path: Path, source: str) -> tuple[dict[str, Any], str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise MeasurementError(errors.FILE_NOT_FOUND, f"configuration not found: {path}") from None
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise MeasurementError(errors.CONFIG_INVALID, f"{source}: unreadable configuration: {exc}") from None
    _validate(data, source)
    return data, canonical_sha256(data)


def load(spec: str | Path | None = None) -> MeasurementConfig:
    """Load a configuration: None -> the index default; "X.Y.Z" -> that built-in
    version (hash-verified against index.json); anything else -> a file path."""
    if spec is None:
        spec = default_version()
    spec_s = str(spec)
    if _SEMVER.match(spec_s):
        entry = next((e for e in read_index()["versions"] if e["version"] == spec_s), None)
        if entry is None:
            raise MeasurementError(errors.CONFIG_INVALID,
                                   f"no built-in configuration version {spec_s}; available: {builtin_versions()}")
        source = f"builtin:{entry['file']}"
        data, digest = _load_file(CONFIG_DIR / entry["file"], source)
        if digest != entry["sha256"]:
            raise MeasurementError(errors.CONFIG_INVALID,
                                   f"{source}: content hash {digest} differs from the released hash "
                                   f"{entry['sha256']} in index.json; released configurations are immutable - "
                                   "create a new version instead of editing this one")
        if data["version"] != spec_s:
            raise MeasurementError(errors.CONFIG_INVALID, f"{source}: file declares version {data['version']}")
        status = _approved_status(spec_s, digest, source) or entry.get("status", data["status"])
    else:
        path = Path(spec_s)
        source = f"file:{path.name}"
        data, digest = _load_file(path, source)
        status = data["status"]
    return MeasurementConfig(data["config_id"], data["version"], status, digest, source, data)


_ACTIVE: MeasurementConfig | None = None


def active() -> MeasurementConfig:
    global _ACTIVE
    if _ACTIVE is None:
        _ACTIVE = load(None)
    return _ACTIVE


def set_active(cfg: MeasurementConfig) -> None:
    global _ACTIVE
    _ACTIVE = cfg


@contextlib.contextmanager
def use(cfg: MeasurementConfig) -> Iterator[MeasurementConfig]:
    global _ACTIVE
    previous = _ACTIVE
    _ACTIVE = cfg
    try:
        yield cfg
    finally:
        _ACTIVE = previous


@contextlib.contextmanager
def overridden(overrides: dict[str, Any], *, validate: bool = True) -> Iterator[MeasurementConfig]:
    """Scope the active configuration with some settings replaced (tests, mutations)."""
    with use(active().with_overrides(overrides, validate=validate)) as cfg:
        yield cfg
