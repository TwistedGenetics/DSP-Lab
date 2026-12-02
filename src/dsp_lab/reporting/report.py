"""Report assembly and JSON serialisation (schema dsp-lab.report/2).

The same report dict feeds the JSON file and the HTML renderer; the HTML
never recomputes measurements. JSON is written with allow_nan=False:
non-finite numbers are converted to {"value": null, "value_status": ...}.
"""

from __future__ import annotations

import datetime as _dt
import json
import math
import os
import platform
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import scipy

from dsp_lab import __version__, config
from dsp_lab.errors import MeasurementError
from dsp_lab.runner import policy

SCHEMA_VERSION = "dsp-lab.report/2"
# Versions load_report() accepts (re-rendering historical evidence). Version 1
# lacks measurement_config; its schema is kept in schemas/archive/.
READABLE_SCHEMA_VERSIONS = ("dsp-lab.report/1", SCHEMA_VERSION)


def limitations() -> list[str]:
    """Report limitations; numeric thresholds are taken from the active
    measurement configuration so the text always matches the settings used."""
    cfg = config.active()
    lat = cfg.section_values("measurement_validity", "latency")
    fit = cfg.section_values("measurement_validity", "harmonic_fit")
    est = cfg.section_values("measurement_validity", "thd_full_band_estimate")
    cap = cfg.method("distortion", "max_harmonic")
    return [
        "M1 validates the laboratory's own analyzers against analytic fixtures; it makes no product, "
        "listening, certification or real-time performance claims.",
        "Sample peak only; true peak (DSP-023) and loudness (DSP-024) are not implemented.",
        "Two frequency quantities are reported: the dominant frequency (largest sinusoid, weighted least-squares fit) and "
        "the inferred fundamental (harmonic-comb inference with status resolved / resolved_by_hint / ambiguous). The "
        "inference assumes harmonic partials; it is not a perceptual or polyphonic pitch model. Ambiguous results are "
        "ERROR for pitch checks and THD unless a fundamental hint is given.",
        f"THD is limited-order THD (orders 2..K, default cap {cap}). When the cap excludes in-band orders the result is "
        "flagged (thd_is_order_limited) and the excluded power is estimated spectrally; thd_full_band_estimate is an "
        "ESTIMATE labelled exact / estimate / not_valid (not_valid when harmonics are unresolved or estimated noise "
        f"exceeds {est['max_noise_contamination']:g} of the excluded-order power); it cannot separate noise, "
        "non-harmonic tones or unresolved harmonics from the excluded orders. THD+N always includes every in-band "
        "order. Aliased harmonics are not identified (M2).",
        "Band power uses fractional edge-bin weighting (unbiased for broadband noise); a tone within the window main lobe "
        "of a band edge (Hann about 2 bins, Blackman-Harris about 3, rectangular several bins) is counted partially.",
        f"Latency is a bulk-delay estimator, not an echo or impulse-response analyzer: it requires a unique correlation "
        f"peak (secondary/main < {lat['max_secondary_ratio']:g}) and a pure-delay phase fit (weighted RMS residual <= "
        f"{lat['max_phase_residual_rad']:g} rad); otherwise ERROR. Weak echoes (below about -30 dB), delayed leakage, "
        "secondary paths and ringing below those thresholds pass undetected; band-pass stimuli without low-frequency "
        "content are rejected as cycle-ambiguous. " + (
            "An independent impulse-response and residual-echo analyzer and group delay versus frequency are M2 scope."
            if not _transfer_limitations(cfg) else
            "Impulse responses and group delay versus frequency are measured by the M2.1 transfer analyzer; "
            "residual-echo detection is M2.2 scope."),
        f"Harmonic fits require N >= 2K+1, effective weighted observations >= {fit['min_effective_observation_factor']:g}"
        f"(2K+1), full numerical rank and condition number <= {fit['max_condition_number']:g}; violations are ERROR.",
        "Validity thresholds and method defaults are provisional engineering settings from the versioned measurement "
        f"configuration ({cfg.label}, sha256 {cfg.sha256[:12]}); they are not product acceptance criteria.",
        "Uncertainty is not estimated per measurement in M1 (field reported as not_estimated); lab tolerances are "
        "a-priori numerical or statistical bounds documented per check.",
        "Thresholds labelled acceptance-draft-0.1 are proposals from docs/ACCEPTANCE_CRITERIA.md and are not owner-approved.",
        "Seeded noise uses NumPy's default_rng (PCG64); bit-identical streams are only guaranteed for the same NumPy version.",
    ] + _transfer_limitations(cfg)


def _transfer_limitations(cfg: config.MeasurementConfig) -> list[str]:
    """M2.1 statements, present only when the configuration carries the
    transfer settings (2.0.0 and later); 1.0.0 reports are unchanged."""
    try:
        tv = cfg.section_values("measurement_validity", "transfer")
        tm = cfg.section_values("method_defaults", "transfer")
    except MeasurementError:
        return []
    return [
        "M2.1: transfer functions (DSP-001/002), group delay (DSP-004) and impulse responses (DSP-003) are measured "
        "for linear time-invariant conditions only. H is reported only on bins that pass the validity masks "
        f"(excitation >= {tv['excitation_threshold_db']:g} dB re max, response null < {tv['response_null_db']:g} dB "
        f"re max for phase, coherence >= {tv['min_coherence']:g}, SNR >= {tv['min_snr_db']:g} dB with a noise "
        "capture); masked bins carry no value. Phase is unwrapped only within contiguous valid runs and never across "
        f"an unresolved step (> {tv['max_phase_step_rad']:.4g} rad).",
        "M2.1: the phase-difference group delay has a discretisation error of (dw^2/6) times the third derivative of "
        "the phase, which depends on the frequency resolution; the IR-ramp method is exact but needs a fully valid "
        "spectrum. Echo detection with thresholds and false-positive rates is M2.2 scope; M2.1 shows echoes only in "
        "the measured response.",
        "M2.1: a transfer function of a nonlinear or time-varying device is labelled level_dependent (best linear "
        "approximation at the stated level and stimulus) or time_varying; lti_consistent requires both a repeat and a "
        "level test and is not a proof of linearity. Coherence is never used as linearity evidence. The sweep "
        "negative-time test is noise-sensitive and opt-in.",
        f"M2.1: deconvolution uses Tikhonov regularisation (beta = {tm['regularization_beta']:g} x max|X|^2 by "
        "default); the resulting bias on valid bins is reported. Captures that end before the response decays are "
        f"ERROR CAPTURE_TRUNCATED (tail <= {tv['capture_tail_max_db']:g} dB re peak, or <= noise + "
        f"{tv['tail_above_noise_max_db']:g} dB with a noise capture); periodic captures whose periods differ by more "
        f"than {tv['max_period_deviation_db']:g} dB are ERROR NON_STATIONARY; rate mismatches are never resampled.",
        "M2.1 validity settings are provisional engineering judgement pending independent review; they are not "
        "derived from an uncertainty budget (M2.10).",
    ] + _corrective_limitations(tv, tm)


def _corrective_limitations(tv: dict[str, Any], tm: dict[str, Any]) -> list[str]:
    """Statements added by the M2.1 corrective actions; present only with configuration 3.0.0 or later."""
    if "capture_tail_peak_max_db" not in tv:
        return []
    return [
        "M2.1 corrective actions (LAB-M2-001, D6): group delay and impulse-response peak times from periodic or "
        "Welch estimates are known only modulo the period (absolute: false; D, D + P and D + 2P are "
        "indistinguishable); only an aperiodic capture gives an absolute delay. The phase-difference method is "
        "representative for |tau| < N/4; the IR ramp needs a response that decays within the buffer and reports its "
        "wrap sensitivity.",
        f"M2.1 corrective actions (LAB-M2-007): a capture is also truncated when its tail peak exceeds "
        f"{tv['capture_tail_peak_max_db']:g} dB re peak (or the noise peak + {tv['tail_peak_above_noise_max_db']:g} "
        f"dB) or a {tm['tail_window_samples']}-sample window of the tail exceeds the RMS limit. Passing shows only "
        "that no response above these limits is present near the end of the capture: a finite capture cannot prove "
        "that no later echo exists.",
        "M2.1 corrective actions (LAB-M2-008): the raw regularised IR is kept beside the validated reconstruction "
        "(valid bins only); raw features not above the trust floor (masked-bin content, and the noise-IR floor + "
        "min_snr_db with a noise capture) are not evidence of echoes; reported peaks come from the validated "
        "reconstruction.",
        "M2.1 corrective actions (LAB-M2-003, LAB-M2-005): periodic estimates mask bins whose period-to-period "
        "variation exceeds the period-deviation limit (variation slower than the analysed span is not detectable); "
        "repeat and level evidence is validated, and evidence that is rejected, insufficient or unverifiable "
        "(including a bit-identical repeat) gives insufficient_evidence, never a linearity or time-variance claim.",
    ] + ([
        f"M2.1 engineering decision E3: IR-ramp group delay from periodic or Welch data is reported only on bins whose "
        f"wrap sensitivity is at most {tv['max_ir_ramp_wrap_sensitivity_samples']:g} samples; other bins carry no "
        "value (raw values kept). This is a qualification criterion, not an error bound: an arrival folded by a whole "
        "period is not detected, and the result stays modulo the period. No total measurement accuracy is claimed "
        "for any group delay (uncertainty not estimated).",
    ] if "max_ir_ramp_wrap_sensitivity_samples" in tv else [])


def _git(*args: str) -> str | None:
    try:
        root = Path(__file__).resolve().parents[3]
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def lab_revision() -> dict[str, Any]:
    commit = _git("rev-parse", "HEAD")
    if commit is None:
        return {"commit": None, "status": "unavailable (not a git checkout or git missing)"}
    # Only the lab's own code and configuration count; generated results/ do not.
    dirty = _git("status", "--porcelain", "--untracked-files=all", "--", "src", "tests", "schemas", ".python-version",
                 "pyproject.toml", "requirements")
    return {
        "commit": commit,
        "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "working_tree": ("clean" if dirty == "" else
                         "MODIFIED: lab source differs from the recorded commit" if dirty else "unknown"),
    }


def _reference_python() -> str | None:
    p = Path(__file__).resolve().parents[3] / ".python-version"
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _dist_version(name: str) -> str | None:
    from importlib import metadata
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def analyzer_methods() -> dict[str, int]:
    """METHOD_ID -> METHOD_REVISION of every analysis module."""
    import importlib
    import pkgutil

    from dsp_lab import analysis
    out: dict[str, int] = {}
    for mod in sorted(m.name for m in pkgutil.iter_modules(analysis.__path__)):
        module = importlib.import_module(f"dsp_lab.analysis.{mod}")
        if hasattr(module, "METHOD_ID") and hasattr(module, "METHOD_REVISION"):
            out[str(module.METHOD_ID)] = int(module.METHOD_REVISION)
    return out


def environment() -> dict[str, Any]:
    ref_py = _reference_python()
    return {
        "lab_version": __version__,
        "lab_revision": lab_revision(),
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable_bits": 64 if sys.maxsize > 2 ** 32 else 32,
            # LAB-M1-009: reference patch release from .python-version
            "reference_version": ref_py,
            "is_reference_version": ref_py is not None and platform.python_version() == ref_py,
        },
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "platform_tag": f"{sys.platform}-{platform.machine().lower()}",
        },
        # LAB-M1-013: analyzer method identifiers and revisions, so that evidence from
        # incompatible analyzer revisions cannot be compared silently.
        "analyzer_methods": analyzer_methods(),
        "packages": {"numpy": np.__version__, "scipy": scipy.__version__,
                     "pip": _dist_version("pip"), "setuptools": _dist_version("setuptools")},
        "float64_eps": float(np.finfo(np.float64).eps),
    }


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sanitize(obj: Any) -> Any:
    """Convert numpy types/tuples and replace non-finite floats with explicit records."""
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [sanitize(v) for v in obj.tolist()]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        f = float(obj)
        if math.isfinite(f):
            return f
        return {"value": None, "value_status": "nan" if math.isnan(f) else ("-inf" if f < 0 else "+inf")}
    return obj


def summarize(results: list[dict[str, Any]]) -> dict[str, Any]:
    counts = {v: 0 for v in (*policy.VERDICTS, "NOT_EVALUATED")}
    for r in results:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    code = policy.exit_code(results)
    overall = {0: policy.PASS, 1: policy.FAIL, 2: policy.ERROR}[code]
    return {"total": len(results), "counts": counts, "overall": overall, "exit_code": code}


def overall_label(summary: dict[str, Any]) -> str:
    """Display label of a report summary (review document 16, gate enforcement in report generation). The JSON field
    ``overall`` is constrained to PASS/FAIL/ERROR by schema dsp-lab.report/2 and keeps its value; a report in which
    no check was evaluated (every record NOT_EVALUATED, a measurement only) is displayed as such, never as PASS."""
    counts = summary.get("counts", {}) if isinstance(summary.get("counts"), dict) else {}
    evaluated = sum(int(counts.get(v, 0) or 0) for v in policy.VERDICTS)
    if summary.get("overall") == policy.PASS and evaluated == 0 and int(counts.get("NOT_EVALUATED", 0) or 0) > 0:
        return "NOT_EVALUATED"
    return str(summary.get("overall", policy.ERROR))


def reproduction_command(argv: list[str] | None = None) -> str:
    """Command that reproduces the run. The measurement configuration version is
    made explicit (--config X.Y.Z) when it came from the built-in default, so
    the command stays reproducible after the default moves to a later version."""
    args = list(sys.argv[1:] if argv is None else argv)
    cfg = config.active()
    if not any(a == "--config" or a.startswith("--config=") for a in args) and cfg.source.startswith("builtin:"):
        args = ["--config", cfg.version] + args
    return "python -m dsp_lab " + " ".join(shlex.quote(a) for a in args)


def build_report(report_type: str, results: list[dict[str, Any]], *, argv: list[str] | None = None,
                 started_utc: str, inputs: dict[str, Any] | None = None,
                 extra_limitations: list[str] | None = None) -> dict[str, Any]:
    return sanitize({
        "schema_version": SCHEMA_VERSION,
        "report_type": report_type,
        "created_utc": utc_now(),
        "started_utc": started_utc,
        "tool": {"name": "dsp-lab", "version": __version__},
        "environment": environment(),
        "invocation": {
            "argv": list(sys.argv[1:] if argv is None else argv),
            "reproduction_command": reproduction_command(argv),
            "working_directory_name": os.path.basename(os.getcwd()),
        },
        "measurement_config": config.active().to_report(),
        "profiles": {
            "lab": policy.LAB_PROFILE,
            "draft_acceptance": policy.DRAFT_ACCEPTANCE_PROFILE,
            "draft_acceptance_values": policy.draft_acceptance(),
        },
        "inputs": inputs or {},
        "summary": summarize(results),
        "results": results,
        "limitations": limitations() + list(extra_limitations or []),
    })


def write_json(report: dict[str, Any], path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, allow_nan=False, ensure_ascii=False)
    p.write_text(text + "\n", encoding="utf-8")
    return p


REQUIRED_TOP_LEVEL = ("schema_version", "report_type", "created_utc", "tool", "environment", "invocation",
                      "summary", "results", "limitations")
REQUIRED_RESULT = ("test_id", "title", "kind", "verdict", "checks")


def load_report(path: str | Path) -> dict[str, Any]:
    """Load and structurally validate a report (full JSON-schema validation is in the test suite)."""
    from dsp_lab import errors
    from dsp_lab.errors import MeasurementError
    p = Path(path)
    if not p.is_file():
        raise MeasurementError(errors.FILE_NOT_FOUND, f"report not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise MeasurementError(errors.BAD_FILE, f"invalid JSON in {p}: {exc}") from None
    if not isinstance(data, dict):
        raise MeasurementError(errors.BAD_FILE, "report root must be an object")
    missing = [k for k in REQUIRED_TOP_LEVEL if k not in data]
    if missing:
        raise MeasurementError(errors.BAD_FILE, f"report missing required keys: {missing}")
    if data["schema_version"] not in READABLE_SCHEMA_VERSIONS:
        raise MeasurementError(errors.BAD_FILE, f"unsupported schema_version {data['schema_version']!r}")
    for i, r in enumerate(data["results"]):
        miss = [k for k in REQUIRED_RESULT if k not in r]
        if miss:
            raise MeasurementError(errors.BAD_FILE, f"result {i} missing keys: {miss}")
        if r["verdict"] not in (*policy.VERDICTS, "NOT_EVALUATED"):
            raise MeasurementError(errors.BAD_FILE, f"result {i} has unknown verdict {r['verdict']!r}")
    return data
