"""Shared helpers for the M2.7–M2.10 research verification scripts (Workstream F2, round 1).

Research and verification only: no production code. The scripts in this directory must not import
``dsp_lab.analysis`` (production DSP is never its own reference, CLAUDE.md, contract C10). They use NumPy, SciPy
and the standard library. Thread counts are pinned to one before NumPy is imported, because several agents share a
2-CPU machine (owner directive 15, section 6: no BLAS thread oversubscription).

Each script writes one JSON file to ``results/research/m2_7_10/`` with the environment record (interpreter and library
versions, platform, git commit of the worktree, command line, run time) and prints a short summary.
"""
from __future__ import annotations

import os

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
             "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "1")

import json  # noqa: E402
import math  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "results" / "research" / "m2_7_10"
_T0 = time.perf_counter()


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # pragma: no cover - environment record only
        return None


def environment() -> dict:
    import scipy  # imported here so that scripts that do not need SciPy still record its version

    return {
        "python": sys.version.split()[0],
        "implementation": platform.python_implementation(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "git_worktree_dirty": bool(_git("status", "--porcelain")),
        "command": " ".join([Path(sys.executable).name, *sys.argv]),
        "thread_env": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "imports_dsp_lab_analysis": "dsp_lab.analysis" in sys.modules,
    }


def to_jsonable(v):
    if isinstance(v, dict):
        return {str(k): to_jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [to_jsonable(x) for x in v]
    if isinstance(v, Fraction):
        return {"fraction": f"{v.numerator}/{v.denominator}", "float": float(v)}
    if isinstance(v, (complex, np.complexfloating)):
        return {"re": float(v.real), "im": float(v.imag)}
    if isinstance(v, np.ndarray):
        return to_jsonable(v.tolist())
    if isinstance(v, (np.floating,)):
        v = float(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, float):
        if math.isnan(v):
            return "nan"
        if math.isinf(v):
            return "inf" if v > 0 else "-inf"
    return v


def write_result(name: str, payload: dict) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = dict(payload)
    payload["environment"] = environment()
    payload["runtime_s"] = round(time.perf_counter() - _T0, 3)
    path = OUT_DIR / f"{name}.json"
    path.write_text(json.dumps(to_jsonable(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def direct_dft_bins(x: np.ndarray, bins, n: int | None = None) -> np.ndarray:
    """X[k] = sum_m x[m] exp(-j 2 pi k m / N) for the requested bins only, by direct summation with the
    argument k*m reduced exactly modulo N in integer arithmetic (independent of any FFT algorithm)."""
    x = np.asarray(x, dtype=np.float64)
    n = x.size if n is None else int(n)
    m = np.arange(n, dtype=np.int64)
    out = np.empty(len(bins), dtype=np.complex128)
    for i, k in enumerate(bins):
        arg = 2.0 * np.pi * ((int(k) * m) % n).astype(np.float64) / n
        out[i] = complex(math.fsum(x * np.cos(arg)), -math.fsum(x * np.sin(arg)))
    return out


def complex_amplitude_from_bin(X_k: complex, n: int, k: int) -> complex:
    """Cosine-phase complex amplitude c (contract C3: x = Re{c e^{j 2 pi f t}}) of a coherent line from a
    rectangular-window DFT bin (contract C4): c = 2 X[k] / N for 0 < k < N/2; c = X[k] / N at DC and Nyquist."""
    if k == 0 or (n % 2 == 0 and k == n // 2):
        return X_k / n
    return 2.0 * X_k / n


def wrap_pi(a: float) -> float:
    """Wrap an angle to (-pi, pi]."""
    w = math.remainder(a, 2.0 * math.pi)
    return math.pi if w == -math.pi else w


def label_root(label: str) -> int:
    """Seed root derived from a label (programme rule): int(sha256(label).hexdigest()[:16], 16) % 2**63."""
    import hashlib

    return int(hashlib.sha256(label.encode("utf-8")).hexdigest()[:16], 16) % 2**63
