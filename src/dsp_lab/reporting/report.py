"""Report assembly and JSON serialisation (schema dsp-lab.report/1).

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

from dsp_lab import __version__
from dsp_lab.runner import policy

SCHEMA_VERSION = "dsp-lab.report/1"

M1_LIMITATIONS = [
    "M1 validates the laboratory's own analyzers against analytic fixtures; it makes no product, "
    "listening, certification or real-time performance claims.",
    "Sample peak only; true peak (DSP-023) and loudness (DSP-024) are not implemented.",
    "Two frequency quantities are reported: the dominant frequency (largest sinusoid, weighted least-squares fit) and "
    "the inferred fundamental (harmonic-comb inference with status resolved / resolved_by_hint / ambiguous). The "
    "inference assumes harmonic partials; it is not a perceptual or polyphonic pitch model. Ambiguous results are "
    "ERROR for pitch checks and THD unless a fundamental hint is given.",
    "THD is limited-order THD (orders 2..K, default cap 50). When the cap excludes in-band orders the result is flagged "
    "(thd_is_order_limited) and the excluded power is estimated spectrally; THD+N always includes every in-band order. "
    "Aliased harmonics are not identified (M2).",
    "Band power uses fractional edge-bin weighting (unbiased for broadband noise); a tone within the window main lobe "
    "of a band edge (Hann about 2 bins, Blackman-Harris about 3, rectangular several bins) is counted partially.",
    "Latency requires a unique correlation peak (secondary/main < 0.5) and a pure-delay phase fit (weighted RMS residual "
    "<= 0.05 rad); otherwise ERROR. Echoes below about -30 dB pass undetected; band-pass stimuli without low-frequency "
    "content are rejected as cycle-ambiguous. Group delay versus frequency is M2 scope.",
    "Harmonic fits require N >= 2K+1, effective weighted observations >= 2(2K+1), full numerical rank and condition "
    "number <= 1e6; violations are ERROR.",
    "Uncertainty is not estimated per measurement in M1 (field reported as not_estimated); lab tolerances are "
    "a-priori numerical or statistical bounds documented per check.",
    "Thresholds labelled acceptance-draft-0.1 are proposals from docs/ACCEPTANCE_CRITERIA.md and are not owner-approved.",
    "Seeded noise uses NumPy's default_rng (PCG64); bit-identical streams are only guaranteed for the same NumPy version.",
]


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
    dirty = _git("status", "--porcelain", "--untracked-files=all", "--", "src", "tests", "schemas",
                 "pyproject.toml", "requirements")
    return {
        "commit": commit,
        "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "working_tree": ("clean" if dirty == "" else
                         "MODIFIED: lab source differs from the recorded commit" if dirty else "unknown"),
    }


def environment() -> dict[str, Any]:
    return {
        "lab_version": __version__,
        "lab_revision": lab_revision(),
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable_bits": 64 if sys.maxsize > 2 ** 32 else 32,
        },
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "platform_tag": f"{sys.platform}-{platform.machine().lower()}",
        },
        "packages": {"numpy": np.__version__, "scipy": scipy.__version__},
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


def reproduction_command(argv: list[str] | None = None) -> str:
    args = list(sys.argv[1:] if argv is None else argv)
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
        "profiles": {
            "lab": policy.LAB_PROFILE,
            "draft_acceptance": policy.DRAFT_ACCEPTANCE_PROFILE,
            "draft_acceptance_values": policy.DRAFT_ACCEPTANCE,
        },
        "inputs": inputs or {},
        "summary": summarize(results),
        "results": results,
        "limitations": M1_LIMITATIONS + list(extra_limitations or []),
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
    if data["schema_version"] != SCHEMA_VERSION:
        raise MeasurementError(errors.BAD_FILE, f"unsupported schema_version {data['schema_version']!r}")
    for i, r in enumerate(data["results"]):
        miss = [k for k in REQUIRED_RESULT if k not in r]
        if miss:
            raise MeasurementError(errors.BAD_FILE, f"result {i} missing keys: {miss}")
        if r["verdict"] not in (*policy.VERDICTS, "NOT_EVALUATED"):
            raise MeasurementError(errors.BAD_FILE, f"result {i} has unknown verdict {r['verdict']!r}")
    return data
