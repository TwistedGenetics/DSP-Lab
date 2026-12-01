"""Exact diagnostic differences of the M2.1 maintenance revision (V-1, transfer.h-estimate 4 -> 5).

Builds a fixed set of transfer-estimation scenarios (inputs saved once to an .npz so both code versions see the same
arrays), runs them with the code of the accepted M2.1 baseline commit (temporary git worktree, PYTHONPATH) and with
the current code, same interpreter and dependencies, and compares outcome by outcome:

- a scenario that returns an estimate must return a bitwise identical estimate (H, alternative H, reasons, settings);
- a scenario that raises must raise the same error code and message, otherwise the difference is listed.

Every listed difference is a diagnostic difference caused by the maintenance revision; any difference in a returned
estimate is a failure (the revision must not change measurement behaviour).

Usage:
  python scripts/review/m2_1_maintenance_diff.py --out RESULT.json [--commit SHA]
  python scripts/review/m2_1_maintenance_diff.py --worker INPUTS.npz OUT.json      (internal)
Exit 0 = only diagnostic differences (and every expected one present), 1 = measurement or unexpected differences,
2 = could not run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "7349a3cfeae556eaab136eb15af413d25dab8e02"
FS = 48000.0
PER = 2048
REP = 5


def _multisine(per: int, k1: int, k2: int, seed: int, gap: tuple[int, int] | None = None) -> np.ndarray:
    """Equal-amplitude random-phase multisine with bins k1..k2 (independent of the code under test)."""
    rng = np.random.default_rng(seed)
    X = np.zeros(per // 2 + 1, complex)
    k = np.arange(k1, k2 + 1)
    X[k] = np.exp(2j * np.pi * rng.random(k.size))
    if gap is not None:
        X[gap[0]:gap[1]] = 0.0
    x = np.fft.irfft(X, per)
    return 0.25 * x / np.sqrt(np.mean(x ** 2))


def build_inputs() -> dict[str, np.ndarray]:
    rng = np.random.default_rng(20261201)
    xp = _multisine(PER, 1, PER // 2 - 1, 11)
    xg = _multisine(PER, 1, PER // 2 - 1, 12, gap=(300, 600))
    xt = _multisine(PER, 100, 100, 13)
    y = np.tile(xp, REP)
    notch = np.fft.irfft(np.fft.rfft(y) * (np.abs(np.fft.rfftfreq(y.size) * FS - 6000.0) > 40.0), y.size)
    n_long = 1 << 15
    xa = rng.standard_normal(n_long)
    burst = np.zeros(n_long)
    burst[:8192] = rng.standard_normal(8192)
    tone = np.zeros(n_long)
    tone[:8192] = np.sin(2 * np.pi * 1000.0 * np.arange(8192) / FS)
    bh = np.zeros(n_long)   # 4-term Blackman-Harris tone burst: sidelobes below -92 dB, so few bins above -60 dB
    t = np.arange(8192) / 8191.0
    w = 0.35875 - 0.48829 * np.cos(2 * np.pi * t) + 0.14128 * np.cos(4 * np.pi * t) - 0.01168 * np.cos(6 * np.pi * t)
    bh[:8192] = w * np.sin(2 * np.pi * 1000.0 * np.arange(8192) / FS)
    return {
        "xp": xp, "xg": xg, "xt": xt,
        "y_clean": y,
        "y_alt": y * np.repeat([1, 1, -1, 1, -1], PER),
        "y_am": y * np.repeat([1, 1, 0.9, 1.1, 1.0], PER),
        "y_gate": y * np.repeat([1, 1, 0, 1, 0], PER),
        "y_lowsnr": y * 1e-4, "noise5": rng.standard_normal(REP * PER),
        "y_gap_alt": np.tile(xg, REP) * np.repeat([1, 1, -1, 1, -1], PER),
        "y_tone": np.tile(xt, REP),
        "y_notch": notch,
        "y_zero": np.zeros(REP * PER),
        "xa": xa, "ya_indep": rng.standard_normal(n_long), "ya_clean": 0.5 * xa,
        "xb": burst, "yb_clean": 0.5 * burst, "yb_lowsnr": 1e-6 * burst, "nb": rng.standard_normal(n_long),
        "xb_tone": tone, "xb_bh_tone": bh,
        "xa_tone": np.sin(2 * np.pi * 1000.0 * np.arange(n_long) / FS),
        "x_nan": np.where(np.arange(PER) == 7, np.nan, xp),
        "x_zero": np.zeros(PER),
    }


SCENARIOS = [
    # name, estimator, arguments (array names / literals), expected revision-5 code (None = estimate)
    ("periodic_clean", "periodic", dict(x="xp", y="y_clean"), None),
    ("periodic_notch_response_null", "periodic", dict(x="xp", y="y_notch"), None),
    ("periodic_silent_capture", "periodic", dict(x="xp", y="y_zero"), None),
    ("periodic_non_strict_sign_alternation", "periodic", dict(x="xp", y="y_alt", strict=False), "NON_STATIONARY"),
    ("periodic_non_strict_amplitude_modulation", "periodic", dict(x="xp", y="y_am", strict=False), "NON_STATIONARY"),
    ("periodic_non_strict_gating", "periodic", dict(x="xp", y="y_gate", strict=False), "NON_STATIONARY"),
    ("periodic_strict_sign_alternation", "periodic", dict(x="xp", y="y_alt"), "NON_STATIONARY"),
    ("periodic_strict_amplitude_modulation", "periodic", dict(x="xp", y="y_am"), "NON_STATIONARY"),
    ("periodic_low_snr_noise_reference", "periodic", dict(x="xp", y="y_lowsnr", noise="noise5"), "LOW_SNR"),
    ("periodic_gap_and_time_variance", "periodic", dict(x="xg", y="y_gap_alt", strict=False), "NON_STATIONARY"),
    ("periodic_single_tone", "periodic", dict(x="xt", y="y_tone"), "INSUFFICIENT_EXCITATION"),
    ("periodic_no_stimulus_energy", "periodic", dict(x="x_zero", y="y_clean"), "INSUFFICIENT_EXCITATION"),
    ("periodic_non_finite_stimulus", "periodic", dict(x="x_nan", y="y_clean"), "NON_FINITE"),
    ("welch_clean", "cross", dict(x="xa", y="ya_clean"), None),
    ("welch_independent_output", "cross", dict(x="xa", y="ya_indep"), "LOW_COHERENCE"),
    ("welch_single_tone", "cross", dict(x="xa_tone", y="xa_tone"), "INSUFFICIENT_EXCITATION"),
    ("aperiodic_clean", "aperiodic", dict(x="xb", y="yb_clean"), None),
    ("aperiodic_low_snr_noise_reference", "aperiodic", dict(x="xb", y="yb_lowsnr", noise="nb"), "LOW_SNR"),
    ("aperiodic_gated_tone_burst_broadband", "aperiodic", dict(x="xb_tone", y="xb_tone"), None),
    ("aperiodic_windowed_tone_narrow_band", "aperiodic", dict(x="xb_bh_tone", y="xb_bh_tone", min_valid_bins=200),
     "INSUFFICIENT_EXCITATION"),
]


def _digest(*arrays) -> str:
    h = hashlib.sha256()
    for a in arrays:
        if a is None:
            h.update(b"none")
            continue
        a = np.ascontiguousarray(a)
        h.update(str(a.dtype).encode() + str(a.shape).encode() + a.tobytes())
    return h.hexdigest()


def worker(inputs: Path, out: Path) -> int:
    import dsp_lab
    from dsp_lab.analysis import transfer as T
    from dsp_lab.errors import MeasurementError
    arr = dict(np.load(inputs))
    fn = {"periodic": T.estimate_periodic, "cross": T.estimate_cross_spectral, "aperiodic": T.estimate_aperiodic}
    res = {"imported_from": dsp_lab.__file__, "method_revision": T.METHOD_REVISION, "outcomes": {}}
    for name, est, args, _ in SCENARIOS:
        kw = {k: (arr[v] if isinstance(v, str) else v) for k, v in args.items() if k not in ("x", "y")}
        try:
            e = fn[est](arr[args["x"]], arr[args["y"]], FS, **kw)
            st = (e.diagnostics or {}).get("stationarity", {}) if isinstance(e.diagnostics, dict) else {}
            res["outcomes"][name] = {
                "outcome": "estimate",
                "digest": _digest(e.H, getattr(e, "H_alternative", None), e.reasons),
                "valid_bins": int(np.count_nonzero(e.reasons == T.VALID)),
                "global_state": st.get("global_state") if isinstance(st, dict) else None}
        except MeasurementError as err:
            d = {k: v for k, v in err.details.items() if k != "precedence"}
            res["outcomes"][name] = {"outcome": "error", "code": err.code, "message": err.message,
                                     "details": json.loads(json.dumps(d, default=str))}
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return 0


def _run(tree: Path, inputs: Path, out: Path) -> dict:
    env = {**os.environ, "PYTHONPATH": str(tree / "src")}
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", str(inputs), str(out)],
                       cwd=tempfile.gettempdir(), env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stdout[-3000:] + r.stderr[-3000:])
    res = json.loads(out.read_text(encoding="utf-8"))
    if tree.resolve() not in Path(res["imported_from"]).resolve().parents:
        raise RuntimeError(f"wrong code imported: {res['imported_from']}")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out")
    ap.add_argument("--commit", default=BASELINE)
    ap.add_argument("--worker", nargs=2, metavar=("INPUTS", "OUT"))
    a = ap.parse_args(argv)
    if a.worker:
        return worker(Path(a.worker[0]), Path(a.worker[1]))
    if not a.out:
        ap.error("--out is required")
    with tempfile.TemporaryDirectory(prefix="dsp-lab-v1-diff-") as tmp:
        tmp = Path(tmp)
        inputs = tmp / "inputs.npz"
        np.savez(inputs, **build_inputs())
        old = tmp / "tree"
        r = subprocess.run(["git", "worktree", "add", "--detach", str(old), a.commit], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout + r.stderr, file=sys.stderr)
            return 2
        try:
            before = _run(old, inputs, tmp / "before.json")
            after = _run(ROOT, inputs, tmp / "after.json")
        except RuntimeError as e:
            print(e, file=sys.stderr)
            return 2
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(old)], cwd=ROOT, capture_output=True)
        input_digest = hashlib.sha256(inputs.read_bytes()).hexdigest()
    rows, bad = [], []
    for name, est, args, expected in SCENARIOS:
        b, c = before["outcomes"][name], after["outcomes"][name]
        row = {"scenario": name, "estimator": est,
               "arguments": {k: v for k, v in args.items()}, "expected_after": expected or "estimate",
               "before": {k: b.get(k) for k in ("outcome", "code", "message", "valid_bins", "global_state")
                          if b.get(k) is not None},
               "after": {k: c.get(k) for k in ("outcome", "code", "message", "valid_bins", "global_state")
                         if c.get(k) is not None}}
        if c["outcome"] == "error" and "primary_reason" in c["details"]:
            row["after"]["primary_reason"] = c["details"].get("primary_reason")
            row["after"]["reason_counts"] = c["details"].get("reason_counts")
        if b["outcome"] == "estimate" or c["outcome"] == "estimate":
            same = b == c
            row["classification"] = "identical estimate" if same else "MEASUREMENT DIFFERENCE"
            if not same:
                bad.append(name)
        elif b["code"] == c["code"] and b["message"] == c["message"]:
            row["classification"] = "identical error"
        elif b["code"] == c["code"]:
            row["classification"] = "same code, message changed (diagnostic)"
        else:
            row["classification"] = f"diagnostic: {b['code']} -> {c['code']}"
        got = c.get("code") or "estimate"
        if got != row["expected_after"]:
            bad.append(name)
            row["classification"] += f" (UNEXPECTED: expected {row['expected_after']})"
        rows.append(row)
    result = {
        "purpose": "exact diagnostic differences of transfer.h-estimate revision 5 against the accepted M2.1 baseline",
        "baseline_commit": a.commit, "baseline_method_revision": before["method_revision"],
        "current_method_revision": after["method_revision"],
        "current_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                         text=True).stdout.strip(),
        "worktree_clean": subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                                         capture_output=True, text=True).stdout.strip() == "",
        "python": sys.version.split()[0], "numpy": np.__version__, "inputs_sha256": input_digest,
        "scenarios": len(rows),
        "identical_estimates": sum(r["classification"] == "identical estimate" for r in rows),
        "identical_errors": sum(r["classification"] == "identical error" for r in rows),
        "diagnostic_differences": [r["scenario"] for r in rows if r["classification"].startswith(("diagnostic",
                                                                                                    "same code"))],
        "failures": bad, "rows": rows}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("scenarios", "identical_estimates", "identical_errors",
                                             "diagnostic_differences", "failures")}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
