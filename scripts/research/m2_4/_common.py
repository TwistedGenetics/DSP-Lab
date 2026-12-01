"""Shared helpers for the M2.4 research verification scripts (research only; not production code).

Everything here is a PROVISIONAL RESEARCH REFERENCE for the M2.4 specification work
(docs/M2_4_IMPLEMENTATION_PLAN.md). In particular:

* ``fold_provisional`` stands in for the M2.3 fold calculator (``dsp_lab/reference/aliasing.py``, planned, owned by
  M2.3). It is not that calculator and is not an accepted measurement method. It exists only so that the M2.4
  verification scripts can run before M2.3 is implemented.
* ``lm_direct`` is a deliberately naive direct-sum rational converter (the defining sum, no FFT). It is a fixture
  device for these scripts, not a DSP-Lab mock processor.
* Line amplitudes are read from ``numpy.fft.rfft`` with the C3/C4 conventions of docs/MATHEMATICAL_CONTRACTS.md
  (cosine phase; peak amplitude 2|X[k]|/N on interior bins, |X[k]|/N at DC and Nyquist, rectangular window, coherent
  frequencies only). The predictions never use an FFT: they use exact rational frequency arithmetic and direct
  summation of the declared taps.

No module of ``dsp_lab.analysis`` is imported by any M2.4 research script.

Thread limits are set before NumPy is imported (three agents share a two-CPU machine).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
           "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import math  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from fractions import Fraction  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results" / "research" / "m2_4"


# ------------------------------------------------------------------ provenance and output

def provenance(script: str, started: float) -> dict[str, Any]:
    try:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True,
                                check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--",
                                     "scripts/research/m2_4"], capture_output=True, text=True,
                                    check=True).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        commit, dirty = "unknown", None
    import scipy
    return {
        "script": script,
        "command": f"OMP_NUM_THREADS=1 PYTHONPATH=src {Path(sys.executable).as_posix()} scripts/research/m2_4/{script}",
        "git_head": commit,
        "scripts_differ_from_git_head": dirty,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
        "threads": {v: os.environ.get(v) for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
        "runtime_s": round(time.perf_counter() - started, 3),
        "status": "research verification (provisional references; not an accepted measurement method)",
    }


def write_result(name: str, payload: dict[str, Any]) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=False, default=_json_default) + "\n", encoding="utf-8")
    return path


def _json_default(o: Any) -> Any:
    if isinstance(o, Fraction):
        return f"{o.numerator}/{o.denominator}"
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, complex):
        return [o.real, o.imag]
    raise TypeError(type(o))


def claim(cid: str, statement: str, metric: str, value: float, tolerance: float, *, le: bool = True,
          **extra: Any) -> dict[str, Any]:
    """A pre-declared numerical claim: verified when value <= tolerance (le) or value >= tolerance (not le)."""
    ok = (value <= tolerance) if le else (value >= tolerance)
    return {"id": cid, "statement": statement, "metric": metric, "value": float(value),
            "tolerance": float(tolerance), "comparison": "<=" if le else ">=", "verified": bool(ok), **extra}


def summarise(name: str, claims: list[dict[str, Any]]) -> None:
    print(f"[{name}]")
    for c in claims:
        flag = "VERIFIED" if c["verified"] else "NOT VERIFIED"
        print(f"  {c['id']:<8} {flag:<13} {c['metric']} = {c['value']:.3e} ({c['comparison']} {c['tolerance']:.1e})")


# ------------------------------------------------------------------ provisional fold (stand-in for M2.3)

def fold_provisional(g: Fraction, fs: Fraction) -> tuple[int, Fraction]:
    """PROVISIONAL RESEARCH REFERENCE, not the M2.3 fold calculator and not an accepted method.

    m = round(g / fs) with the tie g = (m + 1/2) fs resolved upwards (so r = -fs/2 at an exact Nyquist tie),
    r = g - m fs in [-fs/2, fs/2). Observed frequency |r|; a component with r < 0 is observed conjugated
    (M2.3 plan sections 2.1 and 3.1)."""
    m = math.floor(g / fs + Fraction(1, 2))
    return m, g - m * fs


# ------------------------------------------------------------------ direct-sum devices and responses

def lm_direct(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int, periodic: bool) -> np.ndarray:
    """y[n] = sum_k x[k] h_at(n M - k L), h_at(j) = h[j - j0] on j0 <= j < j0 + len(h), zero elsewhere.

    periodic=True: x is one period and x[k] means x[k mod len(x)] for every integer k (exact periodic steady state,
    no start-up transient). periodic=False: x[k] = 0 outside 0 <= k < len(x).
    Deliberately naive: the defining sum, evaluated with integer index arithmetic; no FFT, no SciPy."""
    x = np.asarray(x, dtype=np.float64)
    h = np.asarray(h, dtype=np.float64)
    lh = h.size
    n = np.arange(n_out, dtype=np.int64)
    kmax = np.floor_divide(n * M - j0, L)
    taps_per_output = -(-lh // L) + 1
    k = kmax[:, None] - np.arange(taps_per_output, dtype=np.int64)[None, :]
    j = n[:, None] * M - k * L - j0
    valid = (j >= 0) & (j < lh)
    if periodic:
        xv = x[np.mod(k, x.size)]
    else:
        inside = (k >= 0) & (k < x.size)
        valid &= inside
        xv = x[np.clip(k, 0, x.size - 1)]
    hv = h[np.clip(j, 0, lh - 1)]
    return np.sum(np.where(valid, xv * hv, 0.0), axis=1)


def dtft_exact_phase(h: np.ndarray, j0: int, nu: Fraction) -> complex:
    """H(e^{j 2 pi nu}) = sum_j h_at(j) e^{-j 2 pi nu j} by direct summation, with nu = p/q rational and the phase
    (j p mod q)/q reduced exactly in integer arithmetic before conversion to float."""
    p, q = nu.numerator, nu.denominator
    j = np.arange(j0, j0 + h.size, dtype=np.int64)
    ph = np.mod(j * p, q).astype(np.float64) / float(q)
    return complex(np.sum(h * np.exp(-2j * np.pi * ph)))


def dtft_grid(h: np.ndarray, j0: int, omega: np.ndarray) -> np.ndarray:
    """Direct-sum DTFT on a float grid (rad/sample), chunked to bound memory."""
    h = np.asarray(h, dtype=np.float64)
    j = np.arange(j0, j0 + h.size, dtype=np.float64)
    out = np.empty(omega.size, dtype=np.complex128)
    step = max(1, 2_000_000 // max(1, h.size))
    for a in range(0, omega.size, step):
        w = omega[a:a + step]
        out[a:a + step] = np.exp(-1j * np.outer(w, j)) @ h
    return out


def measured_lines(y: np.ndarray) -> np.ndarray:
    """Cosine-phase complex line amplitudes of a coherent periodic record (C3/C4): 2 X[k]/N on interior bins,
    X[k]/N at DC and (even N) Nyquist. Rectangular window; valid only when every component is on a bin."""
    n = y.size
    c = np.fft.rfft(y) * (2.0 / n)
    c[0] *= 0.5
    if n % 2 == 0:
        c[-1] *= 0.5
    return c


def windowed_sinc(L_gain: float, cutoff: float, length: int, beta: float) -> tuple[np.ndarray, int]:
    """Symmetric Kaiser-windowed sinc, odd length, centred at index 0 (returns taps and j0 = -(length-1)/2).
    cutoff in cycles per sample (0 < cutoff < 0.5); passband gain L_gain. Fixture design only: the taps are the
    declaration; nothing in the verification depends on how they were chosen."""
    assert length % 2 == 1
    c = (length - 1) // 2
    j = np.arange(-c, c + 1, dtype=np.float64)
    h = L_gain * 2.0 * cutoff * np.sinc(2.0 * cutoff * j) * np.kaiser(length, beta)
    return h, -c
