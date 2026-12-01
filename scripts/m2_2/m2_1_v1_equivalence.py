#!/usr/bin/env python3
"""M2.1 V-1 cross-version evidence: valid transfer estimates are bitwise unchanged by revision 5 (review document 12,
section 13).

V-1 (commit 40c6b85, transfer.h-estimate revision 5) changed only the error raised when too few usable bins remain.
This script runs a panel of VALID measurements (no error raised) with the code of a source tree and records SHA-256
digests of every estimate array (H, H_alternative, coherence, reasons, excitation, stimulus, response and noise
spectra, magnitude and phase validity masks) and of the diagnostics. Run it once per tree (the revision-4 parent
cf7369d and the current tree) and compare:

  python scripts/m2_2/m2_1_v1_equivalence.py --tree A --out a.json
  python scripts/m2_2/m2_1_v1_equivalence.py --compare a.json b.json --out results/m2.1/maintenance/v1_valid_estimates_equivalence.json

The diagnostics dict is compared without the method revision field (expected to change 4 -> 5).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

FS = 48000.0


def _d(a) -> str | None:
    if a is None:
        return None
    a = np.asarray(a)
    if np.iscomplexobj(a):
        a = np.stack([a.real, a.imag])
    return hashlib.sha256(np.ascontiguousarray(a, dtype=np.float64).tobytes()).hexdigest()


def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if k not in ("revision", "method_revision")}
    if isinstance(o, (list, tuple)):
        return [_strip(v) for v in o]
    return o


def run(tree: Path, out: Path) -> int:
    sys.path.insert(0, str(tree / "src"))
    from dsp_lab.analysis import transfer as T
    from dsp_lab.signals import generators as gen
    from dsp_lab.signals import processors as P
    assert Path(T.__file__).resolve().is_relative_to(tree.resolve()), T.__file__
    per = 2048
    amp, ph = gen.multisine_components(per, 1, per // 2, rms=0.25, include_dc=True)
    xp = gen.multisine(per, per, amp, ph)
    rng = np.random.default_rng(20261213)
    h_fir = P.hann_windowed_sinc(31, 0.2)
    devices = {"identity": lambda s: s, "fir31": lambda s: P.fir_filter(h_fir, s),
               "echo": lambda s: P.echoes(s, [(37, 0.3)]), "allpass": lambda s: P.allpass1(s, 0.6)}
    res = {}
    for name, dev in devices.items():
        y = dev(np.tile(xp, 6))[per:]                                   # steady state: drop the first period
        noise = 1e-5 * rng.standard_normal(5 * per)
        cases = {
            "periodic": lambda: T.estimate_periodic(xp, y, FS),
            "periodic_noisy": lambda: T.estimate_periodic(xp, y + noise, FS, noise=1e-5 * rng.standard_normal(y.size)),
            "aperiodic": lambda: T.estimate_aperiodic(
                gen.faded_exponential_sweep(FS, 1 << 13, 100.0, 10000.0, 0.5, 1024),
                dev(np.concatenate([gen.faded_exponential_sweep(FS, 1 << 13, 100.0, 10000.0, 0.5, 1024),
                                    np.zeros(2048)])) + 1e-5 * rng.standard_normal((1 << 13) + 2048), FS,
                noise=1e-5 * rng.standard_normal((1 << 13) + 2048)),
            "cross_spectral": lambda: T.estimate_cross_spectral(
                xn := rng.standard_normal(1 << 15), dev(xn) + 1e-4 * rng.standard_normal(1 << 15), FS)}
        for cname, fn in cases.items():
            key = f"{name} / {cname}"
            try:
                e = fn()
            except Exception as exc:                                    # recorded; a valid panel raises nothing
                res[key] = {"error": f"{type(exc).__name__}: {exc}"}
                continue
            res[key] = {f: _d(getattr(e, f, None)) for f in (
                "H", "H_alternative", "coherence", "reasons", "excitation_db", "stimulus_spectrum",
                "response_spectrum", "noise_spectrum", "magnitude_valid", "phase_valid")}
            res[key]["diagnostics"] = hashlib.sha256(json.dumps(_strip(e.diagnostics), sort_keys=True,
                                                                default=str).encode()).hexdigest()
            res[key]["valid_bins"] = int(np.count_nonzero(np.asarray(e.reasons) == T.VALID))
            res[key]["method_revision"] = T.METHOD_REVISION
    out.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v.get("valid_bins", v.get("error")) for k, v in res.items()}, indent=1))
    return 0


def compare(a: Path, b: Path, out: Path | None) -> int:
    A, B = json.loads(a.read_text()), json.loads(b.read_text())
    rep, ok = {}, True
    for k in sorted(set(A) | set(B)):
        x, y = A.get(k, {}), B.get(k, {})
        diff = sorted(f for f in set(x) | set(y) if f != "method_revision" and x.get(f) != y.get(f))
        rep[k] = {"identical": not diff, "differs": diff, "error": x.get("error") or y.get("error"),
                  "valid_bins": x.get("valid_bins"), "revisions": [x.get("method_revision"), y.get("method_revision")]}
        ok &= not diff and not rep[k]["error"]
    summary = {"cases": len(rep), "identical": sum(v["identical"] for v in rep.values()), "all_identical": ok,
               "cases_detail": rep}
    text = json.dumps(summary, indent=1) + "\n"
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("cases", "identical", "all_identical")}))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tree")
    ap.add_argument("--out")
    ap.add_argument("--compare", nargs=2)
    a = ap.parse_args(argv)
    if a.compare:
        return compare(Path(a.compare[0]), Path(a.compare[1]), Path(a.out) if a.out else None)
    return run(Path(a.tree), Path(a.out))


if __name__ == "__main__":
    sys.exit(main())
