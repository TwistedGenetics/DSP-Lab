#!/usr/bin/env python3
"""Compact lossless retained fixtures (review document 13, section 9: evidence-retention policy, tier 2).

Copies selected captures, bit for bit, into tests/fixtures/m2_2/retained/: failed held-out cases, instability cases,
boundary cases, representative calibration cases, mutation counterexamples and the closure finding. Archived captures
come from the statistics archives (manifest + npz shards, scripts/m2_2/detection_statistics_v3.py). Each array is
verified against the archive manifest and, through the per-capture digest sha256(stimulus + y + ref), against the
digests committed in results/m2.2/cycle3/archive/*-captures.json. Generated captures (counterexamples) are stored
with their stimulus because sweep captures are not bit-reproducible across CPUs (LIM-94). The recorded outcome of
each case is stored with it for regression.

  PYTHONPATH=src python scripts/m2_2/retain_fixtures.py --heldout /tmp/f6/arch_heldout --calibration /tmp/f6/arch_calib
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, transfer  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "m2_2" / "retained"
COMMITTED = {"heldout": ROOT / "results" / "m2.2" / "cycle3" / "archive" / "heldout-captures.json",
             "calibration": ROOT / "results" / "m2.2" / "cycle3" / "archive" / "calibration-captures.json"}
RESULTS = {"heldout": ROOT / "results" / "m2.2" / "cycle3" / "heldout.json",
           "calibration": ROOT / "results" / "m2.2" / "cycle3" / "calibration.json"}

ARCHIVED = [
    ("heldout", "fp-02152", "failed held-out case: two trusted false arrivals (oversampling round trip, 5 kHz)"),
    ("heldout", "fp-03002", "failed held-out case: one trusted false arrival (linear-phase FIR 17 taps, 5 kHz)"),
    ("heldout", "fp-02140", "instability case (LIM-93): near-coincident opposite-sign pair, largest cross-platform "
                            "estimate difference 0.054"),
    ("heldout", "fp-03935", "instability case (LIM-93): ill-conditioned pair (+-11 x main), estimate difference 0.047"),
    ("heldout", "bandwidth-04010", "boundary case: echo at a/sigma 10 missed at 1.25 kHz, 65 samples after the main "
                                   "path"),
    ("heldout", "bandwidth-04077", "boundary case: echo at a/sigma 10 missed at 2.5 kHz (PD-3 58/60)"),
    ("calibration", "fp-00000", "representative calibration case: direct capture, echo-free device"),
    ("calibration", "fp-02004", "representative calibration case: sweep, peaking filter (ambiguous and ringing)"),
    ("calibration", "bandwidth-04120", "representative calibration case: single echo, 5 kHz"),
    ("calibration", "multi-04342", "representative calibration case: two echoes, 10 kHz"),
]


def _sha(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest()


def _archived(phase: str, archive: Path, cid: str) -> tuple[dict, dict]:
    man = json.loads((archive / "manifest.json").read_text(encoding="utf-8"))
    c = next(x for x in man["captures"] if x["id"] == cid)
    arrays = {}
    with np.load(archive / c["arrays"]["y"]["shard"]) as z:
        for nm, info in c["arrays"].items():
            a = z[info["key"]]
            if _sha(a) != info["sha256"]:
                raise SystemExit(f"{cid}: {nm} differs from the archive manifest")
            arrays[nm] = a
    st = next(s for s in man["stimuli"]["arrays"] if s["sha256"] == c["stimulus"])
    with np.load(archive / man["stimuli"]["file"]) as z:
        x = z[st["key"]]
    if _sha(x) != c["stimulus"]:
        raise SystemExit(f"{cid}: stimulus differs from the archive manifest")
    arrays["x"] = x
    per = hashlib.sha256((c["stimulus"] + c["arrays"]["y"]["sha256"] + c["arrays"]["ref"]["sha256"])
                         .encode()).hexdigest()
    committed = json.loads(COMMITTED[phase].read_text(encoding="utf-8"))["captures"][cid]
    if per != committed:
        raise SystemExit(f"{cid}: per-capture digest differs from the committed digest")
    res = json.loads(RESULTS[phase].read_text(encoding="utf-8"))
    row = next(t for trials in res["trials"].values() for t in trials if t["id"] == cid)
    meta = {k: c[k] for k in ("id", "family", "mode", "seed", "configuration", "generator_revision") if k in c}
    meta.update({k: c[k] for k in ("device", "band", "f2", "noise", "sigma", "truth") if k in c})
    meta.update(source=f"{phase} archive (seed root {man['seed_root']})", capture_digest=per,
                recorded={k: row.get(k) for k in ("status", "arrivals", "trusted", "main", "pursuit")})
    return arrays, meta


def _generated() -> list[tuple[str, dict, dict]]:
    """Counterexample captures, regenerated here and stored with their stimulus."""
    spec = importlib.util.spec_from_file_location("mf", ROOT / "scripts" / "m2_2" / "mutation_fixtures.py")
    MF = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(MF)
    spec2 = importlib.util.spec_from_file_location("mc", ROOT / "scripts" / "m2_2" / "mutation_contract.py")
    MC = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(MC)
    spec3 = importlib.util.spec_from_file_location("nb", ROOT / "scripts" / "m2_2" / "narrowband_finding.py")
    NB = importlib.util.module_from_spec(spec3)
    spec3.loader.exec_module(NB)
    seen: list[tuple] = []
    betas: list[float] = []
    real = transfer.estimate_aperiodic
    real_dec = impulse.deconvolve

    def spy(x, y, fs, **kw):
        seen.append((np.array(x), np.array(y), np.array(kw.get("noise"))))
        return real(x, y, fs, **kw)

    def spy_dec(est, **kw):
        betas.append(float(kw.get("beta")))
        return real_dec(est, **kw)

    want = {"disable": "dispersive 3 taps #0 5000 Hz sigma 0.0001",
            "overestimate": "dispersive #0 + echo 0.005 60 later 5000 Hz",
            "ignore_W": "beta 0.1, echo at 250", "suppress_genuine": "2.5 kHz weak echo at 60",
            "promote_ambiguous": "FIR 61 taps, seed 60"}
    out = []
    transfer.estimate_aperiodic = spy
    MF.DS.transfer.estimate_aperiodic = spy
    MF.DS.impulse.deconvolve = spy_dec
    try:
        with config.use(config.load("7.0.0")):
            for m, fid, build, truth, kind, tol in MF.fixtures():
                if want.get(m) != fid:
                    continue
                seen.clear()
                betas.clear()
                row = MF.run_one(m, fid, build, truth, kind, tol)
                x, y, ref = seen[0]
                out.append((f"mutation-{m}", {"x": x, "y": y, "ref": ref},
                            {"id": f"mutation-{m}", "fixture": fid, "truth": truth, "expectation": kind,
                             "tolerance": tol, "beta": betas[0], "mutation": m,
                             "source": "scripts/m2_2/mutation_fixtures.py (regenerated)",
                             "reason": f"mutation counterexample ({m}; also used for underestimate and "
                                       "sidelobes_as_arrivals)" if m == "disable" else f"mutation counterexample ({m})",
                             "recorded": {"correct_meets": row["correct_meets"], "mutant_meets": row["mutant_meets"]}}))
            for name in MC.EXPOSING_AMP_DELAY:
                seen.clear()
                r = MC.amp_delay_case(name)
                x, y, ref = seen[0]
                out.append((f"contract-{'pos' if '+1' in name else 'neg'}", {"x": x, "y": y, "ref": ref},
                            {"id": f"contract-{'pos' if '+1' in name else 'neg'}", "fixture": name,
                             "spec": MC.AMP_DELAY_FIXTURES[name], "beta": 1e-3,
                             "source": "scripts/m2_2/mutation_contract.py (regenerated)",
                             "reason": "contract-level counterexample (ignore_amplitude, ignore_delay)",
                             "recorded": {v: r["variants"][v]["exposed_at_contract_level"]
                                          for v in ("ignore_amplitude", "ignore_delay")}}))
            seen.clear()
            r = MC.end_to_end_case("contiguous missing band 3-4 kHz", 1e-3)
            x, y, ref = seen[0]
            out.append(("contract-ignore-M", {"x": x, "y": y, "ref": ref},
                        {"id": "contract-ignore-M", "fixture": "contiguous missing band 3-4 kHz, beta 0.001",
                         "mask": "contiguous missing band 3-4 kHz", "beta": 1e-3,
                         "source": "scripts/m2_2/mutation_contract.py (regenerated; the mask is applied after the "
                                   "estimate)", "reason": "ignore_M counterexample (end to end)",
                         "recorded": {"correct_meets": r["correct_meets"], "mutant_meets": r["mutant_meets"]}}))
            seen.clear()
            c = NB.MECHANISM_CASE
            r = NB.run_case(c["f2"], c["D"], c["g"], c["sigma"])
            x, y, ref = seen[0]
            out.append(("finding-F-M2.2-C1", {"x": x, "y": y, "ref": ref},
                        {"id": "finding-F-M2.2-C1", "fixture": c, "beta": 1e-3, "source": "scripts/m2_2/narrowband_finding.py "
                         "(regenerated)", "reason": "closure finding F-M2.2-C1 (narrow-band self-masking)",
                         "recorded": {k: r[k] for k in ("echo_detected", "main_correct", "analysis_trusted",
                                                        "main_amplitude", "main_delay", "arrivals")}}))
        spec4 = importlib.util.spec_from_file_location("rf", ROOT / "scripts" / "m2_2" / "ringing_fixtures.py")
        RF = importlib.util.module_from_spec(spec4)
        spec4.loader.exec_module(RF)
        RF.DS.transfer.estimate_aperiodic = spy
        for pos, seed, f2 in (("inside", 2026120390, 5000.0), ("end", 2026120408, 10000.0)):
            rng = np.random.default_rng(seed)
            dev, centre, half = RF.family("truncated", rng)
            peak, sv = RF.DS.sweep_profile(f2)
            d = centre + {"inside": max(half - 3, 4), "end": half}[pos]
            amp = 15.0 * RF.DS.SWEEP_SIGMA * float(sv[d]) / peak
            seen.clear()
            with config.use(config.load("6.0.0")):
                RF.DS.capture_sweep(lambda s, dev=dev, amp=amp, d=d: dev(s) + amp * P.delay(s, d), rng,
                                    RF.DS.SWEEP_SIGMA, "white", f2=f2)
            x, y, ref = seen[0]
            out.append((f"ringing-truncated-{pos}", {"x": x, "y": y, "ref": ref},
                        {"id": f"ringing-truncated-{pos}", "fixture": {"family": "truncated", "echo": pos, "seed": seed,
                                                                       "f2": f2, "truth": [float(d)]},
                         "beta": 1e-3, "source": "scripts/m2_2/ringing_fixtures.py (regenerated)",
                         "reason": "LIM-88 case: truncated FIR with a genuine echo; trusted arrival before the main "
                                   "path (results/m2.2/cycle3/ringing_fixtures.json, revision 3)",
                         "recorded": {"trusted_pre_main_arrival": True}}))
    finally:
        transfer.estimate_aperiodic = real
        MF.DS.transfer.estimate_aperiodic = real
        MF.DS.impulse.deconvolve = real_dec
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--heldout", required=True, type=Path)
    ap.add_argument("--calibration", required=True, type=Path)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    entries = []

    def store(name: str, arrays: dict, meta: dict) -> None:
        f = OUT / f"{name}.npz"
        np.savez_compressed(f, **{k: np.ascontiguousarray(v, dtype="<f8") for k, v in arrays.items()})
        meta = dict(meta)
        meta["file"] = f.name
        meta["arrays"] = {k: {"shape": list(np.shape(v)), "dtype": "<f8", "sha256": _sha(v)}
                          for k, v in arrays.items()}
        entries.append(meta)

    for phase, cid, reason in ARCHIVED:
        arrays, meta = _archived(phase, a.heldout if phase == "heldout" else a.calibration, cid)
        meta["reason"] = reason
        store(cid, arrays, meta)
    for name, arrays, meta in _generated():
        store(name, arrays, meta)
    man = {"schema": "dsp-lab.retained-fixtures/1",
           "policy": "docs/governance/EVIDENCE_RETENTION_POLICY.md (tier 2: compact lossless fixtures)",
           "format": "NumPy .npz (compressed zip of .npy), little-endian float64; array SHA-256 over the raw "
                     "little-endian bytes. Archived captures: x = stimulus, y = capture, ref = noise-only capture.",
           "fixtures": entries}
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1, default=float) + "\n", encoding="utf-8")
    total = sum((OUT / e["file"]).stat().st_size for e in entries)
    print(f"{len(entries)} fixtures, {total} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
