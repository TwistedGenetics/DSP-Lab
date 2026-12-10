"""M2.5 statistical evaluation harness: criteria A3 (a, b, c) and A4 (b, c) of docs/M2_5_PREREGISTRATION.md,
exactly as fixed by Revision 2 (regions), Revision 4 (R4-2 claim rule, R4-5 fixture parameters, R4-7 order) and
Revision 5 (R5-2: A3(b) is judged on the cross-capture standardised t; the same-capture t of R4-5 and the
dispersion sd(e) are reported and not judged).

Modes
  --freeze                                         write the freeze record once (clean tree)
  --criterion A3|A4 --phase calibration|held-out --binding
                                                   the BINDING run on the reserved root of section 5. Run once, by
                                                   the integration authority, on a clean committed tree.
  --criterion A3|A4 --rehearsal [--label TEXT] [--reduced-n N] [--time-budget-s S] [--out-dir DIR]
                                                   the same code on a throwaway label root. NEVER evidence.
  ... --block-size B [--jobs J] [--checkpoint-dir DIR]
                                                   opt-in unit mode (docs/M2_5_PARALLEL_EXECUTION.md): the unit of
                                                   work is (family, block of B captures), a contiguous slice of the
                                                   family's own stream. Same draws, same statistics, same record
                                                   as the serial default for any B, J and completion order, plus a
                                                   "parallel" block (the unit log). Without --block-size the
                                                   harness behaves exactly as before. A unit that raises or a
                                                   worker that dies aborts the run: no record, exit code 3; the
                                                   checkpointed units are kept and a restart resumes (round 13).
  Without --block-size, --jobs J > 1 runs whole families on J worker processes; a worker that dies aborts the run
  (no record, exit code 3; round 14); a family that raises ends the run with exit code 4, as with --jobs 1.

Exit codes (reviewer C10, round 16). 0 PASS and 1 FAIL or STOPPED are complete evaluations with a record; every
other code means the evaluation is incomplete and its record, if any, must not be read as a result:
  0 PASS (record)   1 FAIL or STOPPED (record)   2 REFUSED (no record)   3 ABORTED, a worker died or a unit raised
  (no record; unit mode keeps its checkpoints)   4 CRASHED, any other uncaught exception (no record), or an
  INCOMPLETE record (a family did not finish: --time-budget-s, rehearsal only; FAIL still wins); until round 16: 1
  a negative code or 128 + n: killed by signal n from outside (unit mode keeps its checkpoints)

Safety (round-9 rules). A reserved root is refused without --binding. Binding mode refuses: a dirty tree; a
missing or mismatching freeze record; a root recorded as spent; --reduced-n, --time-budget-s, --label, --root and
--out-dir; an existing result file; a held-out run before its calibration result exists. Every result is written
once (exclusive create). A root is "recorded as spent" when it is in SPENT_ROOTS below or appears with
"root_used": true in any JSON record under results/m2.5/.

Not evaluated here: A5(b), A6, A7, A8, A9, A10(b, c) (Revision 4, R4-6: UNEVALUATED). A8 is the pre-registered
gate of the statistical step; every outcome of this script carries the qualifier "A8 gate unevaluated".

The analyser never receives sigma or the truth. Truth comes from dsp_lab.reference (direct-sum DFT; exact two-tone
enumeration). Distortion is a measurement: nothing here grades a device.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import functools
import hashlib
import json
import math
import multiprocessing  # noqa: F401  (unused since round 14; hand mutation M11 of parallel_mutations.py needs it)
import os
import platform
import subprocess
import sys
import time
import traceback
from concurrent.futures.process import BrokenProcessPool
from fractions import Fraction as Fr
from pathlib import Path
from typing import Any

import numpy as np
import scipy
from scipy import optimize, stats

REPO = Path(__file__).resolve().parents[2]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import imd as IMD  # noqa: E402
from dsp_lab.analysis import nonlinear_lines as NL  # noqa: E402
from dsp_lab.errors import MeasurementError  # noqa: E402
from dsp_lab.reference import folding as RF  # noqa: E402
from dsp_lab.reference import nonlinear as RN  # noqa: E402
from dsp_lab.signals import nonlinear as S  # noqa: E402

CFG = "8.0.0"
RESULTS_DIR = REPO / "results" / "m2.5"
BINDING_DIR = RESULTS_DIR / "binding"
REHEARSAL_DIR = RESULTS_DIR / "rehearsal"
FREEZE_NAME = "freeze_record.json"
QUALIFIER = "A8 gate unevaluated (Revision 4, R4-7): this outcome cannot by itself support acceptance of M2.5"

LABEL = "DSP-LAB M2.5 pre-registration proposal (checkpoint 17 section 5) {criterion} {phase}"
RESERVED = {("A3", "calibration"): 1237220207295204858, ("A3", "held-out"): 1371141928125753100,
            ("A4", "calibration"): 3639307289535041094, ("A4", "held-out"): 3908729496994581303,
            ("A5", "calibration"): 705931587789708071, ("A5", "held-out"): 491674386282860425,
            ("A6", "calibration"): 6946862995386537270, ("A6", "held-out"): 3292170249665418337,
            ("A8", "calibration"): 752266532224825752, ("A8", "held-out"): 2183645625617922479,
            ("A9", "calibration"): 7232007805453073452, ("A9", "held-out"): 6276149275515170723}
RUNNABLE = ("A3", "A4")
#: Spent or reserved elsewhere (pre-registration Revision 4, R4-8). Never used by this script.
SPENT_ROOTS = frozenset({
    2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
    424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201, 1716288729057577909,
    20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211, 1309319215251134699,
    569177142998195345, 3476959494557341653, 6720007954351585845, 6578885290113052349, 7532007681253041688,
    7837581508907984706, 4946591704028248134, 1058174003571135471, 4369278130279365780, 5357519435059469170,
    3236298130695892696, 3264176829999000212, 6243691988499733736, 5390672648421093896, 2439252599816443446,
    7750783221241440966, 7840993215975546327, 837007940343446286, 5275324496601373807, 4394108686856909906,
    8456843351981038264, 4867512506078119994,
    8221971974121053505,                       # M2.5 lab-case fixture label (round 9)
    4075218614699075053,                       # M2.5 harness tests label (round 9); the tests pass it explicitly
    # round 10 (E-A3B, its pilot, a timing root; E-G3 and its pilot)
    1661315417380615961, 3563512051651773585, 772290750459366247, 2539821435512410541, 9075624579332800218,
    # round 11 (Revision 5 validation E-A3R5, its pilot, the A3 phase-unit timing): exploratory, never evidence
    3256987080092290939, 1187236936843757767, 3220195012613365584,
    # round 11, other workstreams: E-T1 and its pilot (M2.4 trusted gate); E-G4 and its pilot (gate scope)
    4003493905734016557, 2372105274857577282, 5476898373276628824, 6035531749766371957,
})
TEST_ROOT = 4075218614699075053
REHEARSAL_LABEL = "DSP-LAB M2.5 Revision 4 rehearsal 1 full size (throwaway, never evidence)"

FROZEN_FILES = (
    "docs/M2_5_PREREGISTRATION.md", "docs/M2_5_IMD_FIXTURE_RESOLUTION.md", "scripts/m2_5/binding_evaluation.py",
    "src/dsp_lab/analysis/nonlinear_lines.py", "src/dsp_lab/analysis/imd.py", "src/dsp_lab/analysis/static_curve.py",
    "src/dsp_lab/analysis/lines.py", "src/dsp_lab/analysis/folding.py", "src/dsp_lab/signals/nonlinear.py",
    "src/dsp_lab/signals/nonlinear_defects.py", "src/dsp_lab/runner/cases_m2_5.py",
    "src/dsp_lab/reference/folding.py", "src/dsp_lab/reference/nonlinear.py",
    "src/dsp_lab/configs/measurement-config-8.0.0.json",
)

# ---------------------------------------------------------------- pre-registered sizes and regions (Revision 2)
N_FULL = 2000
ALPHA_FAMILYWISE = 0.05
A3_FAMILIES, A3_NULL_FAMILIES, A4B_FAMILIES, A4C_LEVELS = 18, 6, 12, (0.2, 0.5, 0.8, 0.95)
A3_BIAS_T = 3.2
A3_BIAS_RULE = "Revision 5, R5-2: |t_cross| <= 3.2 (cross-capture standardised error); t of R4-5 reported only"
A3_NULL_RATE = 0.05
PREREGISTERED_REGIONS = {"A3a": (1870, 1928), "A3c_max_valid": 124, "A4b": (1871, 1927),
                         "A4c": {0.2: (356, 445), 0.5: (944, 1056), 0.8: (1555, 1644), 0.95: (1875, 1924)}}

# ------------------------------------------------------------------------ fixtures (Revision 4, R4-1 and R4-5)
FS = Fr(48000)
PLANS = {2 ** 14: 37, 2 ** 16: 101}
BAND = (Fr(20), Fr(20000))
DRIVE_PHASE = 1.3
A3_DEVICES = {"P-a3": (0.5, 3, lambda x: S.polynomial(x, [0.0, 1.0, 0.1, -0.2])),
              "clip c=0.5": (1.0, 41, lambda x: S.hard_clip(x, 0.5)),
              "tanh dA=2": (1.0, 31, lambda x: S.tanh_saturation(x, 2.0))}
A3_SNRS = (10.0, 1.0, 0.1)
POLY = {"P-q5": [0, 1, 0, Fr(-1, 3), 0, Fr(1, 5)],
        "P-a5": [Fr(1, 100), 1, Fr(1, 20), Fr(-1, 10), Fr(1, 50), Fr(1, 100)]}
LAYOUTS = {"L1 bins 263+331 @48k": (Fr(48000), 4096, 263, 331), "L2 19+20 kHz @192k": (Fr(192000), 3840, 380, 400)}
TONE_AMPLITUDE, TONE_PHASES = Fr(2, 5), (0.4, 1.1)
DESIGNATED = (2, -1)
A4_SNRS = (20.0, 10.0, 5.0)
IMD_ORDER = 5
A4C_SIGMA, A4C_PHASE, A4C_LINES = 1e-3, 0.7, 29
ALPHA_CAPTURE = 1e-3


class Refusal(Exception):
    """The harness refuses to run (nothing is drawn, nothing is written)."""


class Aborted(Exception):
    """A run that had begun drawing could not finish. Unit mode: a unit raised, or a worker process died. Default
    path with --jobs > 1 (round 14): a worker process died. No record is written (exit code 3). In unit mode, units
    already delivered stay in the checkpoint directory, if one was given; a restart with the same arguments resumes
    from them and gives the result of an uninterrupted run. The default path has no checkpoint: a restart redraws."""


# ----------------------------------------------------------------------------------------------- statistics

def cp_two_sided(k: int, n: int, level: float) -> tuple[float, float]:
    """Exact Clopper-Pearson interval at confidence ``level``."""
    a = (1.0 - level) / 2.0
    lo = 0.0 if k == 0 else float(stats.beta.ppf(a, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(1.0 - a, k + 1, n - k))
    return lo, hi


def cp_lower_one_sided(k: int, n: int, level: float) -> float:
    return 0.0 if k == 0 else float(stats.beta.ppf(1.0 - level, k, n - k + 1))


def accept_range(n: int, level: float, p0: float) -> tuple[int, int] | None:
    """Counts k whose two-sided Clopper-Pearson interval at ``level`` contains p0 (a contiguous range)."""
    ks = [k for k in range(n + 1) if (lambda c: c[0] <= p0 <= c[1])(cp_two_sided(k, n, level))]
    return (ks[0], ks[-1]) if ks else None


def max_null_count(n: int, level: float, rate: float) -> int:
    """Largest count whose one-sided Clopper-Pearson lower bound at ``level`` does not exceed ``rate``."""
    k = 0
    while k < n and cp_lower_one_sided(k + 1, n, level) <= rate:
        k += 1
    return k


@functools.lru_cache(maxsize=8)
def regions(n: int) -> dict[str, Any]:
    """Acceptance regions at n captures per family, by the pre-registered Clopper-Pearson rules."""
    return {"A3a": accept_range(n, 1 - ALPHA_FAMILYWISE / A3_FAMILIES, 0.95),
            "A3c_max_valid": max_null_count(n, 1 - ALPHA_FAMILYWISE / A3_NULL_FAMILIES, A3_NULL_RATE),
            "A4b": accept_range(n, 1 - ALPHA_FAMILYWISE / A4B_FAMILIES, 0.95),
            "A4c": {pd: accept_range(n, 1 - ALPHA_FAMILYWISE / len(A4C_LEVELS), pd) for pd in A4C_LEVELS}}


def check_preregistered_regions() -> None:
    got = regions(N_FULL)
    if got != PREREGISTERED_REGIONS:
        raise Refusal(f"acceptance regions recomputed at n = {N_FULL} differ from the pre-registered numbers: "
                      f"{got} against {PREREGISTERED_REGIONS}")


def cross_standardised(error: Any, se: Any) -> np.ndarray:
    """Revision 5, R5-2: e_x[i] = error[i] / se[(i + 1) mod m]. The error of each capture is divided by the standard
    error that the analyser reported for the NEXT capture of the same family (the last by the first), so numerator
    and denominator are independent and E[e_x] = 0 iff the estimator is unbiased."""
    d, s = np.asarray(error, dtype=np.float64), np.asarray(se, dtype=np.float64)
    if d.ndim != 1 or d.shape != s.shape:
        raise ValueError("error and se must be one-dimensional and of equal length")
    if d.size < 2:
        return np.empty(0)
    return d / np.roll(s, -1)


def one_sample_t(e: np.ndarray) -> float | None:
    """mean / (sd / sqrt m) with m - 1 in the variance; None when it is undefined or not finite."""
    if e.size < 2 or not np.all(np.isfinite(e)):
        return None
    sd = float(np.std(e, ddof=1))
    t = float(np.mean(e)) / (sd / math.sqrt(e.size)) if sd > 0.0 else math.nan
    return t if math.isfinite(t) else None


def a3_bias_statistics(error: Any, se: Any) -> dict[str, Any]:
    """The A3(b) numbers of one family from the per-capture errors p_harmonic - P_h and standard errors, in draw
    order: the judged t_cross (R5-2) and, not judged, the same-capture t of R4-5 and the dispersion sd(e).
    A non-finite or non-positive standard error leaves t_cross undefined (None): the family then fails."""
    d, s = np.asarray(error, dtype=np.float64), np.asarray(se, dtype=np.float64)
    out: dict[str, Any] = {"t_n": int(d.size), "t_cross": None, "mean_cross_standardised_error": None,
                           "t": None, "mean_standardised_error": None, "sd_standardised_error": None}
    if d.size == 0:
        return out
    with np.errstate(divide="ignore", invalid="ignore"):
        e = d / s
        ex = cross_standardised(d, s)
    out["t"] = one_sample_t(e)
    out["mean_standardised_error"] = float(np.mean(e))
    if d.size > 1 and np.all(np.isfinite(e)):
        out["sd_standardised_error"] = float(np.std(e, ddof=1))
    if np.all(np.isfinite(s)) and np.all(s > 0.0) and ex.size:
        out["t_cross"] = one_sample_t(ex)
        if np.all(np.isfinite(ex)):
            out["mean_cross_standardised_error"] = float(np.mean(ex))
    return out


def marcum_level(sigma_factor: float, pd: float) -> float:
    """a / s at which P(chi-square(2, (a/s)^2) > sigma_factor^2) = pd (Marcum Q_1; independent of the production
    helper)."""
    t2 = sigma_factor ** 2
    return float(optimize.brentq(lambda r: float(stats.ncx2.sf(t2, 2, r * r)) - pd, 1e-6, sigma_factor + 40.0,
                                 xtol=1e-13))


# ------------------------------------------------------------------------------------------ roots and state

def label_root(label: str) -> int:
    return int(hashlib.sha256(label.encode()).hexdigest()[:16], 16) % 2 ** 63


def check_roots() -> None:
    for (crit, phase), root in RESERVED.items():
        if label_root(LABEL.format(criterion=crit, phase=phase)) != root:
            raise Refusal(f"reserved root of {crit} {phase} does not re-derive from its label")
    values = list(RESERVED.values())
    if len(set(values)) != len(values) or set(values) & SPENT_ROOTS:
        raise Refusal("reserved roots collide with each other or with a spent root")


def recorded_spent(results_dir: Path) -> dict[int, str]:
    """Roots that a result record under ``results_dir`` reports as used."""
    out: dict[int, str] = {}
    if results_dir.is_dir():
        for p in sorted(results_dir.rglob("*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and d.get("root_used") is True and isinstance(d.get("root"), int):
                out[d["root"]] = str(p.relative_to(results_dir))
    return out


def tree_state() -> tuple[str, bool]:
    """(HEAD commit, dirty) of the repository."""
    def git(*a: str) -> str:
        return subprocess.run(["git", "-C", str(REPO), *a], check=True, capture_output=True, text=True).stdout
    return git("rev-parse", "HEAD").strip(), bool(git("status", "--porcelain").strip())


def file_hashes() -> dict[str, str]:
    """SHA-256 of each frozen file after replacing CRLF with LF (independent of checkout line endings)."""
    return {f: hashlib.sha256((REPO / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in FROZEN_FILES}


def environment() -> dict[str, str]:
    return {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": platform.platform()}


def write_once(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(record, indent=1) + "\n")
    except FileExistsError:
        raise Refusal(f"{path} exists: a result is written once and never overwritten") from None


def freeze(binding_dir: Path) -> Path:
    head, dirty = tree_state()
    if dirty:
        raise Refusal("the freeze record is written from a clean committed tree only")
    check_roots()
    check_preregistered_regions()
    cfg = config.load(CFG)
    rec = {"content": "M2.5 freeze record (pre-registration Revisions 4 and 5): hashes of the criteria text, the harness, "
                      "the analysis, fixture and reference modules, the lab cases and the candidate configuration",
           "git_head_at_freeze": head, "files_sha256_lf": file_hashes(),
           "configuration": {"version": cfg.version, "sha256": cfg.sha256}, "environment": environment(),
           "reserved_roots_to_be_used": {f"{c} {p}": RESERVED[(c, p)] for c in RUNNABLE
                                         for p in ("calibration", "held-out")},
           "regions_at_n_2000": _jsonable(regions(N_FULL)), "root_used": False}
    path = binding_dir / FREEZE_NAME
    write_once(path, rec)
    return path


def verify_freeze(binding_dir: Path) -> dict[str, Any]:
    path = binding_dir / FREEZE_NAME
    if not path.is_file():
        raise Refusal(f"no freeze record at {path}: run --freeze (after review) and commit it first")
    rec = json.loads(path.read_text(encoding="utf-8"))
    now = file_hashes()
    changed = sorted(f for f in FROZEN_FILES if rec.get("files_sha256_lf", {}).get(f) != now[f])
    cfg = config.load(CFG)
    if changed or rec.get("configuration", {}).get("sha256") != cfg.sha256:
        raise Refusal(f"frozen hashes do not match: {changed or 'configuration ' + CFG}")
    return {"path": str(path.relative_to(REPO)) if path.is_relative_to(REPO) else str(path),
            "git_head_at_freeze": rec.get("git_head_at_freeze"),
            "record_sha256_lf": hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()}


def deterministic_gate() -> dict[str, str]:
    """Step 3 of the evaluation order: the deterministic criteria (lab cases LAB-NL-001..006)."""
    from dsp_lab.runner import cases_m2_5  # noqa: F401  (registers the cases)
    from dsp_lab.runner.framework import REGISTRY, run_case
    return {c.case_id: run_case(c)["verdict"] for c in REGISTRY if c.case_id.startswith("LAB-NL-0")}


def _jsonable(v: Any) -> Any:
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, (tuple, list)):
        return [_jsonable(x) for x in v]
    if isinstance(v, (np.floating, np.integer, np.bool_)):
        return v.item()
    return v


# ------------------------------------------------------------------------------------------------- families

def families(criterion: str) -> list[dict[str, Any]]:
    """The families of a criterion in the pre-registered spawn order (R4-5)."""
    out: list[dict[str, Any]] = []
    if criterion == "A3":
        for dev in A3_DEVICES:
            for snr in A3_SNRS:
                out += [{"part": "A3ab", "device": dev, "snr": snr, "n_samples": n} for n in PLANS]
        for snr in A3_SNRS:
            out += [{"part": "A3c", "device": "linear gain 1", "snr": snr, "n_samples": n} for n in PLANS]
    elif criterion == "A4":
        for poly in POLY:
            for snr in A4_SNRS:
                out += [{"part": "A4b", "device": poly, "snr": snr, "layout": lay} for lay in LAYOUTS]
        out += [{"part": "A4c", "device": "linear gain 1 + injected line", "pd": pd} for pd in A4C_LEVELS]
    else:
        raise Refusal(f"criterion {criterion!r} is not runnable (Revision 4, R4-6); runnable: {RUNNABLE}")
    for i, f in enumerate(out):
        f["index"] = i
        f["name"] = " | ".join(f"{k}={f[k]}" for k in ("part", "device", "snr", "pd", "n_samples", "layout")
                               if k in f)
    return out


def _a3_sigma(device: str, snr: float, n: int) -> tuple[np.ndarray, float, float, int]:
    """(noise-free capture, exact P_h, sigma, K) of an A3(a, b) family."""
    amp, K, g = A3_DEVICES[device]
    c = PLANS[n]
    f0 = Fr(c) * FS / n
    y = g(S.coherent_tone(n, c, amp, DRIVE_PHASE))
    p_h = math.fsum(abs(RF.dft_line(y, k * f0, FS)) ** 2 / 2.0 for k in range(2, K + 1))
    lo, hi = math.ceil(BAND[0] * n / FS), math.floor(BAND[1] * n / FS)
    w_c = 2.0 * (hi - lo + 1 - 1)                              # band bins without the fundamental; all interior
    return y, p_h, math.sqrt(p_h * n / (snr * w_c)), K


def prepare(fam: dict[str, Any]) -> dict[str, Any]:
    """Everything of a family that needs no random number: the noise-free capture, the truth and sigma."""
    part = fam["part"]
    if part in ("A3ab", "A3c"):
        n = fam["n_samples"]
        f0 = Fr(PLANS[n]) * FS / n
        if part == "A3ab":
            y, p_h, sigma, K = _a3_sigma(fam["device"], fam["snr"], n)
        else:
            _, _, sigma, K = _a3_sigma("P-a3", fam["snr"], n)
            y, p_h = S.coherent_tone(n, PLANS[n], 0.5, DRIVE_PHASE), 0.0
        return {"y": y, "f0": f0, "K": K, "truth": p_h, "sigma": sigma}
    fs, n, c1, c2 = LAYOUTS[fam.get("layout", "L1 bins 263+331 @48k")]
    f1, f2 = Fr(c1) * fs / n, Fr(c2) * fs / n
    a = float(TONE_AMPLITUDE)
    x = S.coherent_two_tone(n, c1, c2, a, a, *TONE_PHASES)
    s_unit = math.sqrt(2.0 / n)
    if part == "A4b":
        prods = RN.two_tone_products(POLY[fam["device"]], f1, f2, TONE_AMPLITUDE, TONE_AMPLITUDE, *TONE_PHASES,
                                     IMD_ORDER, True)
        truth = abs(next(p.amplitude for p in prods if (p.m1, p.m2) == DESIGNATED))
        y = S.polynomial(x, [float(v) for v in POLY[fam["device"]]])
        return {"y": y, "fs": fs, "f1": f1, "f2": f2, "truth": truth, "sigma": truth / (fam["snr"] * s_unit)}
    factor = math.sqrt(2.0 * math.log(A4C_LINES / ALPHA_CAPTURE))
    level = marcum_level(factor, fam["pd"]) * A4C_SIGMA * s_unit
    b = DESIGNATED[0] * c1 + DESIGNATED[1] * c2
    return {"y": x + S.coherent_tone(n, b, level, A4C_PHASE), "fs": fs, "f1": f1, "f2": f2, "truth": level,
            "sigma": A4C_SIGMA, "sigma_factor": factor}


def trial(fam: dict[str, Any], prep: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """One capture: draw the noise, measure with the production code, compare with the truth."""
    y = prep["y"] + prep["sigma"] * rng.standard_normal(prep["y"].size)
    part = fam["part"]
    try:
        if part in ("A3ab", "A3c"):
            r = NL.thd_plus_noise(y, FS, prep["f0"], BAND, prep["K"])
            if r["p_harmonic_interval"] is None:
                return {"error": f"status {r['status']}"}
            iv = r["p_harmonic_interval"]
            return {"covered": bool(iv["low"] <= prep["truth"] <= iv["high"]), "valid": bool(r["valid"]),
                    "p_error": r["p_harmonic"] - prep["truth"], "se": iv["standard_error"]}
        m = IMD.measure_products(y, prep["fs"], prep["f1"], prep["f2"], IMD_ORDER)
        r = m.product(*DESIGNATED)
        if part == "A4b":
            iv = r["amplitude_interval"]
            return {"covered": bool(iv["low"] <= prep["truth"] <= iv["high"]), "low_snr": bool(iv["low_snr"])}
        if len(m.products) - 2 != A4C_LINES:
            return {"error": "line count"}
        thr = NL.claim_threshold(0.0, r["u_amplitude"], A4C_LINES, rule="additive_union",
                                 alpha_capture=ALPHA_CAPTURE)["threshold"]
        return {"claimed": bool(r["amplitude"] > thr)}
    except MeasurementError as exc:
        return {"error": exc.code}


def summarise_family(fam: dict[str, Any], n_trials: int, rows: list[dict[str, Any]], truth: float,
                      sigma: float) -> dict[str, Any]:
    """The record of one family from its per-capture rows in draw order (serial path and unit mode alike)."""
    index = fam["index"]
    errors: dict[str, int] = {}
    for r in rows:
        if "error" in r:
            errors[r["error"]] = errors.get(r["error"], 0) + 1
    out: dict[str, Any] = {"index": index, "name": fam["name"], "part": fam["part"], "n": n_trials,
                           "trials_done": len(rows), "complete": len(rows) == n_trials, "errors": errors,
                           "truth": truth, "sigma": sigma}
    part = fam["part"]
    if part in ("A3ab", "A4b"):
        out["covered"] = sum(1 for r in rows if r.get("covered"))
    if part == "A4b":
        out["low_snr_flagged"] = sum(1 for r in rows if r.get("low_snr"))
    if part in ("A3ab", "A3c"):
        out["valid"] = sum(1 for r in rows if r.get("valid"))
    if part == "A3ab":
        kept = [r for r in rows if "se" in r]                    # captures that returned an interval, in draw order
        out.update(a3_bias_statistics([r["p_error"] for r in kept], [r["se"] for r in kept]))
    if part == "A4c":
        out["claimed"] = sum(1 for r in rows if r.get("claimed"))
        out["theoretical_pd"] = fam["pd"]
    return out



def run_family(args: tuple[str, int, int, int, float | None]) -> dict[str, Any]:
    """All captures of one family, from its own child of SeedSequence(root) (top level: usable by a process pool)."""
    criterion, index, root, n_trials, deadline = args
    fams = families(criterion)
    fam = fams[index]
    t0 = time.time()
    with config.use(config.load(CFG)):
        prep = prepare(fam)
        rng = np.random.default_rng(np.random.SeedSequence(root).spawn(len(fams))[index])
        rows = []
        for _ in range(n_trials):
            if deadline is not None and time.time() > deadline:
                break
            rows.append(trial(fam, prep, rng))
    out = summarise_family(fam, n_trials, rows, prep["truth"], prep["sigma"])
    out["seconds"] = time.time() - t0
    return out


# ------------------------------------------------------------- unit mode (opt-in; M2_5_PARALLEL_EXECUTION.md)
THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS")
STREAM_RULE = ("unit (family f, block b) = captures b*B .. of family f, drawn from default_rng(SeedSequence(root)"
               ".spawn(F)[f]) after discarding the standard_normal(N) vectors of the captures before it: a contiguous "
               "slice of the serial stream of R4-5")


def unit_plan(criterion: str, n: int, block_size: int) -> list[tuple[int, int, int, int]]:
    """The units (family index, block index, first capture, captures) of a run, in the canonical order in which
    they are assembled: family ascending, block ascending. A function of (criterion, n, block_size) only."""
    if block_size < 1 or n < 1:
        raise Refusal("--block-size and the number of captures must be at least 1")
    return [(f["index"], b, b * block_size, min(block_size, n - b * block_size))
            for f in families(criterion) for b in range(math.ceil(n / block_size))]


def stream_fingerprint(rng: np.random.Generator) -> str:
    """SHA-256 of the complete bit-generator state: equal iff the next draws are equal."""
    return hashlib.sha256(json.dumps(rng.bit_generator.state, sort_keys=True).encode()).hexdigest()


def unit_stream(criterion: str, root: int, index: int, start: int, size: int) -> np.random.Generator:
    """The generator of family ``index`` positioned at its capture ``start``: the family's own child of
    SeedSequence(root), advanced by drawing and discarding the ``start`` noise vectors that the serial run draws
    first. It depends on (criterion, root, index, start, size) and on nothing else."""
    rng = np.random.default_rng(np.random.SeedSequence(root).spawn(len(families(criterion)))[index])
    for _ in range(start):
        rng.standard_normal(size)
    return rng


def run_unit(args: tuple[str, int, int, int, int, int]) -> dict[str, Any]:
    """One unit of work: ``count`` captures of one family from capture ``start`` (top level: usable by a pool).
    Returns the per-capture rows, never a statistic."""
    criterion, index, block, start, count, root = args
    fam = families(criterion)[index]
    t0 = time.time()
    with config.use(config.load(CFG)):
        prep = prepare(fam)
        rng = unit_stream(criterion, root, index, start, prep["y"].size)
        first = stream_fingerprint(rng)
        rows = [trial(fam, prep, rng) for _ in range(count)]
    return {"family": index, "block": block, "start": start, "count": count, "stream_start": first,
            "stream_end": stream_fingerprint(rng), "rows": _jsonable(rows), "truth": prep["truth"],
            "sigma": prep["sigma"], "seconds": time.time() - t0}


def assemble_units(criterion: str, n: int, block_size: int,
                   units: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Family records and the unit log from the unit results, given in ANY order. Refuses unless every planned
    unit is present exactly once with its planned extent and the stream fingerprints chain (the end of a block is
    the start of the next block of its family; no two units start at the same state). The rows are concatenated
    in plan order, so every statistic is computed from the same vector as in the serial run."""
    plan = unit_plan(criterion, n, block_size)
    by_key: dict[tuple[int, int], dict[str, Any]] = {}
    for u in units:
        key = (u["family"], u["block"])
        if key in by_key:
            raise Refusal(f"unit {key} was delivered twice")
        by_key[key] = u
    planned = {(f, b) for f, b, _, _ in plan}
    if set(by_key) != planned:
        raise Refusal(f"units missing: {sorted(planned - set(by_key))[:5]}; not planned: "
                      f"{sorted(set(by_key) - planned)[:5]}")
    fams = families(criterion)
    rows: dict[int, list[dict[str, Any]]] = {f["index"]: [] for f in fams}
    log: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    for f, b, start, count in plan:                              # canonical order, never completion order
        u = by_key[(f, b)]
        if (u["start"], u["count"]) != (start, count) or len(u["rows"]) != count:
            raise Refusal(f"unit {(f, b)} does not have its planned extent ({start}, {count})")
        if previous is not None and previous["family"] == f and previous["stream_end"] != u["stream_start"]:
            raise Refusal(f"unit {(f, b)} does not continue the stream of the block before it")
        rows[f].extend(u["rows"])
        log.append({"family": f, "block": b, "start": start, "count": count, "captures_done": len(u["rows"]),
                    "stream_start": u["stream_start"], "stream_end": u["stream_end"]})
        previous = u
    if len({e["stream_start"] for e in log}) != len(log):
        raise Refusal("two units start from the same generator state")
    first = {f: by_key[(f, 0)] for f in rows}
    return [summarise_family(fam, n, rows[fam["index"]], first[fam["index"]]["truth"],
                             first[fam["index"]]["sigma"]) for fam in fams], log


def _checkpoint_path(directory: Path, header: dict[str, Any], f: int, b: int) -> Path:
    return directory / f"{header['criterion']}_{header['root']}_f{f:02d}_b{b:05d}.json"


def unit_digest(unit: dict[str, Any]) -> str:
    """SHA-256 of the canonical JSON text of a unit result, stored beside it in its checkpoint file and checked when
    the unit is resumed, so that a damaged (but still readable) checkpoint cannot change the result unnoticed."""
    return hashlib.sha256(json.dumps(unit, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _pool_results(todo: list[tuple[str, int, int, int, int, int]], jobs: int) -> Any:
    """Unit results from ``jobs`` worker processes, in completion order. A unit that raises, or a worker process
    that dies (killed, out of memory), raises Aborted at once; the units already yielded have been stored by the
    caller. (multiprocessing.Pool would wait forever for the unit of a dead worker: measured in round 13.)"""
    ex = concurrent.futures.ProcessPoolExecutor(max_workers=jobs)
    try:
        futures = {ex.submit(run_unit, t): t for t in todo}
        for fut in concurrent.futures.as_completed(futures):
            key = futures[fut][1:3]
            try:
                unit = fut.result()
            except BrokenProcessPool as exc:
                raise Aborted(f"a worker process died (unit family {key[0]} block {key[1]} or a unit running beside "
                              f"it): {exc}") from None
            except Exception as exc:                            # noqa: BLE001 - any failure of a unit aborts
                raise Aborted(f"unit family {key[0]} block {key[1]} failed in a worker: {type(exc).__name__}: "
                              f"{exc}") from None
            yield unit
    finally:
        ex.shutdown(wait=True, cancel_futures=True)


def _family_pool_results(tasks: list[tuple[str, int, int, int, float | None]], jobs: int) -> list[dict[str, Any]]:
    """Default path with --jobs > 1: the families from ``jobs`` worker processes, returned in family order (as
    Pool.map returned them, so the record is unchanged). A worker process that dies (killed, out of memory) raises
    Aborted at once: no record, exit code 3. A family that raises propagates its exception unchanged, as with
    --jobs 1. (multiprocessing.Pool, used here until round 14, starts a replacement for a dead worker but loses the
    family it held, so map waited forever: measured in round 14, M25-PAR-R14-01.)"""
    ex = concurrent.futures.ProcessPoolExecutor(max_workers=jobs)
    try:
        return list(ex.map(run_family, tasks))
    except BrokenProcessPool as exc:
        raise Aborted(f"a worker process died during the family-level --jobs run (no family is lost silently): "
                      f"{exc}") from None
    finally:
        ex.shutdown(wait=True, cancel_futures=True)


def _serial_results(todo: list[tuple[str, int, int, int, int, int]]) -> Any:
    """Unit results computed in the parent, in plan order; a unit that raises aborts the run (as with workers)."""
    for t in todo:
        try:
            unit = run_unit(t)
        except Exception as exc:                                # noqa: BLE001 - any failure of a unit aborts
            raise Aborted(f"unit family {t[1]} block {t[2]} failed: {type(exc).__name__}: {exc}") from None
        yield unit


def execute_units(criterion: str, root: int, n: int, block_size: int, jobs: int = 1, mapper: Any = None,
                  checkpoint_dir: Path | None = None, header: dict[str, Any] | None = None,
                  progress: Any = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Run every unit of the plan (or read it from the checkpoint directory) and assemble. ``mapper(fn, tasks)``
    may return the unit results in any order; by default the parent runs them (jobs = 1) or a process pool
    does, in completion order. Returns (family records, unit log, timing)."""
    plan = unit_plan(criterion, n, block_size)
    header = dict(header or {}, criterion=criterion, root=root, n_per_family=n, block_size=block_size)
    units: list[dict[str, Any]] = []
    resumed: list[list[int]] = []
    todo = []
    for f, b, start, count in plan:
        path = None if checkpoint_dir is None else _checkpoint_path(checkpoint_dir, header, f, b)
        if path is not None and path.exists():
            try:
                stored = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise Refusal(f"checkpoint {path} is unreadable: remove this file (its unit is recomputed from its "
                              "key) and restart") from None
            if not isinstance(stored, dict) or not isinstance(stored.get("unit"), dict):
                raise Refusal(f"checkpoint {path} is not a unit checkpoint: remove this file and restart")
            if stored.get("header") != header or (stored["unit"].get("family"), stored["unit"].get("block")) != (f, b):
                raise Refusal(f"checkpoint {path} belongs to another run (root, size, block size, commit or "
                              "harness differ)")
            if stored.get("unit_sha256") != unit_digest(stored["unit"]):
                raise Refusal(f"checkpoint {path} is damaged (its content does not match its checksum): remove this "
                              "file (its unit is recomputed from its key) and restart")
            units.append(stored["unit"])
            resumed.append([f, b])
        else:
            todo.append((criterion, f, b, start, count, root))

    def collect(results: Any) -> None:
        for u in results:
            if checkpoint_dir is not None:
                path = _checkpoint_path(checkpoint_dir, header, u["family"], u["block"])
                if path.exists():
                    raise Refusal(f"checkpoint {path} exists: a unit is stored once")
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps({"header": header, "unit": u, "unit_sha256": unit_digest(u)}) + "\n",
                               encoding="utf-8", newline="\n")
                os.replace(tmp, path)
            units.append(u)
            if progress is not None:                            # a key, a count and seconds: never a statistic
                progress(f"  unit family {u['family']} block {u['block']}: {u['count']} captures in "
                         f"{u['seconds']:.0f} s ({len(units)}/{len(plan)})")

    t0 = time.time()
    if mapper is not None:
        collect(mapper(run_unit, todo))
    elif jobs > 1 and todo:
        collect(_pool_results(todo, jobs))
    else:
        collect(_serial_results(todo))
    seconds = {f"{u['family']}/{u['block']}": u.pop("seconds", None) for u in units}
    results, log = assemble_units(criterion, n, block_size, units)
    return results, log, {"unit_wall_seconds": time.time() - t0, "units_resumed": sorted(resumed),
                          "unit_seconds": dict(sorted(seconds.items(), key=lambda kv: tuple(map(int, kv[0].split("/")))))}


def evaluate(criterion: str, fams: list[dict[str, Any]], n: int) -> dict[str, Any]:
    """Apply the pre-registered rules to the family counts. A family that did not complete has no verdict."""
    reg = regions(n)
    parts: dict[str, list[bool | None]] = {}
    for f in fams:
        if not f["complete"]:
            f["pass"] = None
        elif f["part"] == "A3ab":
            lo, hi = reg["A3a"] or (1, 0)
            f["coverage_region"] = reg["A3a"]
            f["pass_coverage"] = bool(lo <= f["covered"] <= hi)
            f["bias_rule"] = A3_BIAS_RULE
            f["pass_bias"] = bool(f.get("t_cross") is not None and abs(f["t_cross"]) <= A3_BIAS_T)
            f["pass"] = None
            parts.setdefault("A3(a) coverage", []).append(f["pass_coverage"])
            parts.setdefault("A3(b) bias", []).append(f["pass_bias"])
            continue
        elif f["part"] == "A3c":
            f["max_valid"] = reg["A3c_max_valid"]
            f["pass"] = bool(f["valid"] <= reg["A3c_max_valid"])
        elif f["part"] == "A4b":
            lo, hi = reg["A4b"] or (1, 0)
            f["coverage_region"] = reg["A4b"]
            f["pass"] = bool(lo <= f["covered"] <= hi)
        else:
            lo, hi = reg["A4c"][f["theoretical_pd"]] or (1, 0)
            f["claim_region"] = reg["A4c"][f["theoretical_pd"]]
            f["pass"] = bool(lo <= f["claimed"] <= hi)
        key = {"A3c": "A3(c) null validity", "A4b": "A4(b) coverage", "A4c": "A4(c) detection"}.get(f["part"])
        if f["part"] == "A3ab":
            parts.setdefault("A3(a) coverage", []).append(None)
            parts.setdefault("A3(b) bias", []).append(None)
        else:
            parts.setdefault(key, []).append(f["pass"])
    verdicts = {k: ("FAIL" if any(v is False for v in vs) else ("INCOMPLETE" if any(v is None for v in vs)
                                                                 else "PASS")) for k, vs in parts.items()}
    if "FAIL" in verdicts.values():
        overall = "FAIL"                       # a failed family is a failure whatever else is incomplete
    elif "INCOMPLETE" in verdicts.values():
        overall = "INCOMPLETE"
    else:
        overall = "PASS"
    return {"regions": _jsonable(reg), "parts": verdicts, "outcome": overall}


# ----------------------------------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--criterion", choices=sorted({c for c, _ in RESERVED}))
    ap.add_argument("--phase", choices=("calibration", "held-out"))
    ap.add_argument("--binding", action="store_true")
    ap.add_argument("--rehearsal", action="store_true")
    ap.add_argument("--label", help="rehearsal only: label of the throwaway root")
    ap.add_argument("--root", type=int, help="rehearsal only: an explicit root (refused if reserved or spent)")
    ap.add_argument("--reduced-n", type=int, help="rehearsal and tests only: captures per family (not evidence)")
    ap.add_argument("--time-budget-s", type=float, help="rehearsal only: stop cleanly after this many seconds")
    ap.add_argument("--out-dir", type=Path, help="rehearsal only")
    ap.add_argument("--jobs", type=int, default=1, help="worker processes (families are independent streams)")
    ap.add_argument("--block-size", type=int, help="opt-in unit mode: captures per unit of work (same result for "
                                                   "any value, any --jobs and any completion order)")
    ap.add_argument("--checkpoint-dir", type=Path, help="unit mode only: store each finished unit once and resume")
    a = ap.parse_args(argv)
    try:
        return _run(a)
    except Refusal as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    except Aborted as exc:
        print(f"ABORTED (no record written): {exc}", file=sys.stderr)
        return 3
    except Exception as exc:                                    # noqa: BLE001 - C10: a crash is 4, never 1
        traceback.print_exc(file=sys.stderr)
        print(f"CRASHED (incomplete evaluation, exit code 4): {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4


def _run(a: argparse.Namespace) -> int:
    check_roots()
    if a.freeze:
        if a.binding or a.rehearsal or a.criterion:
            raise Refusal("--freeze takes no other mode")
        print(f"freeze record written: {freeze(BINDING_DIR)}")
        return 0
    if a.binding == a.rehearsal:
        raise Refusal("exactly one of --binding and --rehearsal is required")
    if a.criterion not in RUNNABLE:
        raise Refusal(f"criterion {a.criterion!r} is not runnable (Revision 4, R4-6: UNEVALUATED); runnable: "
                      f"{RUNNABLE}")
    check_preregistered_regions()
    if a.block_size is None:
        if a.checkpoint_dir is not None:
            raise Refusal("--checkpoint-dir belongs to unit mode (--block-size)")
    else:
        if a.block_size < 1 or a.jobs < 1:
            raise Refusal("unit mode needs --block-size >= 1 and --jobs >= 1")
        if a.time_budget_s is not None:
            raise Refusal("unit mode refuses --time-budget-s: a clock-dependent cut is not reproducible")
        threads = {v: os.environ.get(v) for v in THREAD_VARIABLES}
        if a.jobs > 1 and any(v != "1" for v in threads.values()):
            raise Refusal(f"unit mode with --jobs > 1 needs {' and '.join(THREAD_VARIABLES)} set to 1 (one thread "
                          f"per worker); found {threads}")
        if a.binding and a.checkpoint_dir is not None and a.checkpoint_dir.resolve().is_relative_to(REPO):
            raise Refusal("binding mode needs a --checkpoint-dir outside the repository (the tree must stay clean)")
    head, dirty = tree_state()
    spent = recorded_spent(RESULTS_DIR)
    if a.binding:
        extras = [k for k in ("label", "root", "reduced_n", "time_budget_s", "out_dir") if getattr(a, k) is not None]
        if extras:
            raise Refusal(f"binding mode refuses {['--' + k.replace('_', '-') for k in extras]}: sizes, root and "
                          "output are those of the pre-registration")
        if a.phase is None:
            raise Refusal("binding mode needs --phase")
        if dirty:
            raise Refusal("binding mode needs a clean committed tree")
        frozen = verify_freeze(BINDING_DIR)
        root, label = RESERVED[(a.criterion, a.phase)], LABEL.format(criterion=a.criterion, phase=a.phase)
        n, out_dir, mode = N_FULL, BINDING_DIR, f"binding {a.phase}"
        path = out_dir / f"{a.criterion}_{a.phase}.json"
        if a.phase == "held-out" and not (out_dir / f"{a.criterion}_calibration.json").is_file():
            raise Refusal("the held-out run needs the calibration result of the same criterion first (R4-7)")
    else:
        if a.phase is not None:
            raise Refusal("--phase belongs to binding mode; a rehearsal has no phase")
        label = a.label or REHEARSAL_LABEL
        root = a.root if a.root is not None else label_root(label)
        if a.root is not None:
            label = f"explicit root {root}"
        if root in RESERVED.values():
            raise Refusal(f"root {root} is a reserved binding root: it is used only with --binding")
        n = a.reduced_n if a.reduced_n is not None else N_FULL
        if n < 2:
            raise Refusal("--reduced-n must be at least 2")
        out_dir, frozen, mode = a.out_dir or REHEARSAL_DIR, None, "rehearsal"
        path = out_dir / f"{a.criterion}_rehearsal_{root}.json"
    if root in spent or (root in SPENT_ROOTS and root != TEST_ROOT):
        raise Refusal(f"root {root} is recorded as spent ({spent.get(root, 'Revision 4, R4-8 list')})")
    if root == TEST_ROOT and (a.binding or a.out_dir is None or a.reduced_n is None):
        raise Refusal("the test root is for the harness tests only (explicit --out-dir and --reduced-n)")
    if path.exists():
        raise Refusal(f"{path} exists: a result is written once and never overwritten")

    record: dict[str, Any] = {
        "content": "M2.5 statistical evaluation (pre-registration Revisions 2, 4 and 5); measurement-layer criteria",
        "criterion": a.criterion, "mode": mode,
        "evidence": {"binding held-out": "binding", "binding calibration": "calibration: feasibility, archived, "
                     "tunes nothing"}.get(mode, "none: a rehearsal on a throwaway root is never evidence"),
        "qualifier": QUALIFIER, "root": root, "root_label": label, "root_used": False, "n_per_family": n,
        "reduced": n != N_FULL, "git_head": head, "tree_dirty": dirty, "freeze": frozen,
        "environment": environment(), "configuration": CFG}
    t0 = time.time()
    gate = deterministic_gate()
    record["deterministic_gate"] = gate
    gate_seconds = time.time() - t0
    if any(v != "PASS" for v in gate.values()) or len(gate) < 6:
        record.update({"outcome": "STOPPED", "reason": "a deterministic criterion did not pass (evaluation order, "
                                                       "step 3): no population was generated",
                       "timing": {"deterministic_gate_seconds": gate_seconds}})
        write_once(path, record)
        print(f"STOPPED before any population: {gate}; record: {path}")
        return 1
    fams = families(a.criterion)
    deadline = None if a.time_budget_s is None else t0 + a.time_budget_s
    jobs = [(a.criterion, f["index"], root, n, deadline) for f in fams]
    record["root_used"] = True
    parallel = unit_timing = None
    if a.block_size is not None:
        header = {"git_head": head, "harness_sha256_lf": file_hashes()["scripts/m2_5/binding_evaluation.py"]}
        results, unit_log, unit_timing = execute_units(
            a.criterion, root, n, a.block_size, a.jobs, checkpoint_dir=a.checkpoint_dir, header=header,
            progress=lambda line: print(line, flush=True))
        parallel = {"block_size": a.block_size, "units": len(unit_log), "stream_rule": STREAM_RULE,
                    "threads": {v: os.environ.get(v) for v in THREAD_VARIABLES}, "unit_log": unit_log}
    elif a.jobs > 1:
        results = _family_pool_results(jobs, a.jobs)
    else:
        results = []
        for j in jobs:
            results.append(run_family(j))
            print(f"  {results[-1]['name']}: {results[-1]['trials_done']}/{n} in {results[-1]['seconds']:.0f} s",
                  flush=True)
    timing = {"deterministic_gate_seconds": gate_seconds, "total_seconds": time.time() - t0, "jobs": a.jobs,
              "time_budget_s": a.time_budget_s,
              "family_seconds": {r["name"]: r.pop("seconds", None) for r in results}}
    if unit_timing is not None:
        timing.pop("family_seconds")
        timing.update(unit_timing)
    record.update(evaluate(a.criterion, results, n))
    record["families"] = _jsonable(results)
    if parallel is not None:
        record["parallel"] = parallel
    record["timing"] = timing
    write_once(path, record)
    print(f"{a.criterion} {mode}: {record['outcome']} {record['parts']} ({timing['total_seconds']:.0f} s); "
          f"record: {path}")
    return {"PASS": 0, "INCOMPLETE": 4}.get(record["outcome"], 1)   # C10: an INCOMPLETE record (rehearsal only) is 4


if __name__ == "__main__":
    raise SystemExit(main())
