"""Shared helpers for the M2.6 research verification scripts (research only, not production).

Rules (docs/MATHEMATICAL_CONTRACTS.md C1, C10, C13; CLAUDE.md):
* nothing here imports ``dsp_lab`` (in particular not ``dsp_lab.analysis``): every expected value in
  these scripts comes from closed forms, exact rational arithmetic or deliberately naive direct sums;
* DFT values are computed by direct summation with exact integer reduction of k*n mod N, never through
  the production FFT path;
* each script records its provenance (command, interpreter and library versions, commit, script digest).

Thread limits are set by each script before NumPy is imported (three agents share a 2-CPU machine).
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "research" / "m2_6"


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=20, check=True)
        return out.stdout.strip()
    except Exception:  # noqa: BLE001 - provenance only
        return None


def provenance(script_path: str, started: float) -> dict[str, Any]:
    import scipy  # noqa: PLC0415 - version only

    data = Path(script_path).read_bytes()
    common = Path(__file__).read_bytes()
    status = _git("status", "--porcelain")
    return {
        "script": str(Path(script_path).resolve().relative_to(ROOT)),
        "script_sha256": hashlib.sha256(data).hexdigest(),
        "common_sha256": hashlib.sha256(common).hexdigest(),
        "command": " ".join([os.path.basename(sys.executable), *sys.argv]),
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": f"{platform.system()}-{platform.machine()}",
        "git_head": _git("rev-parse", "HEAD"),
        "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "worktree_clean": None if status is None else (status == ""),
        "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
        "utc_finished": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "wall_time_s": round(time.perf_counter() - started, 3),
        "note": "research verification evidence only; not a lab case, not calibration or held-out data",
    }


def _clean(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, Fraction):
        return {"num": obj.numerator, "den": obj.denominator, "float": float(obj)}
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        if math.isnan(v):
            return "nan"
        if math.isinf(v):
            return "inf" if v > 0 else "-inf"
        return v
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, complex) or isinstance(obj, np.complexfloating):
        return {"re": float(obj.real), "im": float(obj.imag)}
    if isinstance(obj, np.ndarray):
        return _clean(obj.tolist())
    return obj


def write_json(name: str, payload: dict[str, Any], script_path: str, started: float) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    payload = dict(payload)
    payload["provenance"] = provenance(script_path, started)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(_clean(payload), indent=2, sort_keys=False) + "\n", encoding="utf-8")
    return path


def direct_dft_bins(x: np.ndarray, bins: np.ndarray, max_elems: int = 1 << 20) -> np.ndarray:
    """X[b] = sum_n x[n] exp(-j 2 pi b n / N) by direct summation for the requested bins, with exact integer
    reduction of (b * n) mod N before the angle is formed (no FFT). x may be real or complex. Work is blocked over
    bins and samples so that no temporary exceeds max_elems complex values (16 MB at the default)."""
    x = np.asarray(x)
    n = x.size
    bins = np.asarray(bins, dtype=np.int64)
    out = np.zeros(bins.size, dtype=np.complex128)
    nblk = min(n, max_elems)
    bchunk = max(1, max_elems // nblk)
    for s in range(0, bins.size, bchunk):
        b = bins[s:s + bchunk]
        for t0 in range(0, n, nblk):
            idx = np.arange(t0, min(n, t0 + nblk), dtype=np.int64)
            kn = np.outer(b, idx) % n
            arg = (2.0 * np.pi / n) * kn.astype(np.float64)
            out[s:s + bchunk] += np.exp(-1j * arg) @ x[t0:t0 + nblk]
    return out


def exact_cycles_angle(num: np.ndarray, den: int) -> np.ndarray:
    """2 pi (num mod den) / den for integer arrays: angle of an exactly reduced rational phase in cycles."""
    return (2.0 * np.pi / den) * (np.mod(num, den).astype(np.float64))


def max_abs(a: Any) -> float:
    a = np.asarray(a)
    return float(np.max(np.abs(a))) if a.size else 0.0
