#!/usr/bin/env python3
"""M2.2 detection statistics, cycle 3 (review document 12, sections 7, 10 and 11): candidate configuration 7.0.0, on
identical archived inputs.

Identical inputs (section 10). Every trial is a capture specification (family, seed, parameters). ``generate`` makes
each capture once - stimulus, device output and noise reference - and writes it to a capture archive: a directory with
manifest.json and NumPy .npz shards (zip of .npy, little-endian float64, lossless and portable). The manifest records
for every capture the fixture identifier, family, capture mode, seed, generator revision, sample rate, ground truth,
data type, dimensions and the SHA-256 of every array, and the SHA-256 of every shard file. ``analyse`` verifies every
hash before it analyses anything and refuses an archive that does not verify. Generation reproducibility (the same
specification gives the same bytes on another machine) is therefore separate from analyser reproducibility (the same
bytes give the same results on another platform): the CI workflow generates once on Linux x64 and analyses the same
archive on macOS ARM64, Windows x64 and Linux x64.

Stages (section 11): A development (scripts/m2_2/*, phase "development" on inspected roots only) -> B calibration
(CALIBRATION_ROOT, new) -> C freeze (FROZEN.json) -> D held-out, once, root derived from the freeze commit:
  int(sha256("DSP-LAB M2.2 cycle 3 held-out " + commit)[:16], 16) mod 2**63.

  python scripts/m2_2/detection_statistics_v3.py generate calibration --archive DIR
  python scripts/m2_2/detection_statistics_v3.py analyse  calibration --archive DIR \
         --out results/m2.2/cycle3/calibration.json
  python scripts/m2_2/detection_statistics_v3.py freeze   --out results/m2.2/cycle3/FROZEN.json
  python scripts/m2_2/detection_statistics_v3.py run      heldout --archive DIR --out results/m2.2/cycle3/heldout.json
  python scripts/m2_2/detection_statistics_v3.py run      routine --archive DIR --out <dir>/statistics-routine.json
  python scripts/m2_2/detection_statistics_v3.py run      development --root R --settings '{...}' --archive DIR --out F

False positives (section 7). The criteria of cycle 2 are kept with their meaning: FP-1 to FP-3 test consistency with
the design false-alarm probability (failure to reject H0: p <= P_FA at alpha); they are not evidence that the rate is
below P_FA. FP-5 is the pre-registered one-sided procedure for the claim "the trusted false-positive rate per
echo-free response is below 1 %": H0: p >= 0.01 against H1: p < 0.01, rejected when the one-sided 95 % Clopper-Pearson
upper bound of the pooled rate is below 0.01. Sample size: n = 4000 echo-free responses (2000 direct, 2000 sweep);
the test passes when at most k_max(4000) = 29 responses have a trusted false arrival; its power is 0.978 at a true
rate of 0.5 % and 0.93 at 0.56 % (the rate seen in the cycle-2 held-out, 9 / 1600). Untrusted and ambiguous reports
are counted and reported separately (FP-U, characterisation).
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dsp_lab import config  # noqa: E402
from dsp_lab.analysis import impulse, secondary as S, transfer  # noqa: E402
from dsp_lab.signals import processors as P  # noqa: E402


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "m2_2" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V2 = _load("detection_statistics_v2", "detection_statistics_v2.py")
DS = V2.DS
FS = DS.FS

CFG = "7.0.0"
CALIBRATION_ROOT = 2026120390_01          # cycle 3 calibration; recorded here before any cycle-3 run
# Spent or inspected roots, refused for calibration and held-out: the cycle-1 calibration and held-out roots, the
# cycle-2 calibration root and the cycle-2 held-out root (review document 12 section 11).
SPENT_ROOTS = (20261201_01, 20261201_99, 20261202_01, 8621589100574668733)
GENERATOR_REVISION = 1
ARCHIVE_SCHEMA = "dsp-lab.capture-archive/1"
SHARD_CAPTURES = 100
OUTDIR = ROOT / "results" / "m2.2" / "cycle3"
FROZEN = OUTDIR / "FROZEN.json"
FROZEN_SOURCES = ("src/dsp_lab/analysis/secondary.py", "src/dsp_lab/analysis/impulse.py",
                  "src/dsp_lab/analysis/transfer.py", "src/dsp_lab/signals/generators.py",
                  "src/dsp_lab/signals/processors.py", "src/dsp_lab/reference/transfer.py",
                  "scripts/m2_2/detection_statistics.py", "scripts/m2_2/detection_statistics_v2.py",
                  "scripts/m2_2/detection_statistics_v3.py")
SIZES = {"fp_direct": 2000, "fp_sweep": 2000, "bandwidth": 60, "multi": 80, "fn_direct": 200, "fn_sweep": 40,
         "resolution": 20, "mutation": 150}
ROUTINE_SCALE = 0.05
BANDWIDTHS = V2.BANDWIDTHS
MULTI_BANDS = (2500.0, 5000.0, 10000.0, 20000.0)
FP_TARGET = 0.01                          # FP-5: the claimed bound on the trusted false-positive rate per response
FP_CONFIDENCE = 0.95
MUTATION = "noise reference biased low"


def _digest(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest()


def _file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cp_upper_one_sided(k: int, n: int, conf: float = FP_CONFIDENCE) -> float:
    return 1.0 if k >= n else float(stats.beta.ppf(conf, k + 1, n - k))


def fp5_kmax(n: int) -> int:
    """Largest count whose one-sided Clopper-Pearson upper bound is below FP_TARGET (-1: none)."""
    k = -1
    while k + 1 < n and cp_upper_one_sided(k + 1, n) < FP_TARGET:
        k += 1
    return k


# ============================================================================ capture plan and generation

def _seeds(ss: np.random.SeedSequence, n: int) -> list[int]:
    return [int(s.generate_state(1, dtype=np.uint64)[0] % (2 ** 63)) for s in ss.spawn(n)]


def plan(root: int, scale: float) -> list[dict[str, Any]]:
    """Capture specifications in a fixed order; the seeds come from SeedSequence(root) per family."""
    k = lambda n: max(2, int(round(n * scale)))                                  # noqa: E731
    fam = np.random.SeedSequence(root).spawn(8)
    specs: list[dict[str, Any]] = []

    def add(family: str, seed: int, **params: Any) -> None:
        specs.append({"id": f"{family}-{len(specs):05d}", "family": family, "seed": seed, **params})

    for s in _seeds(fam[0], k(SIZES["fp_direct"])):
        add("fp", s, mode="direct")
    for s in _seeds(fam[1], k(SIZES["fp_sweep"])):
        add("fp", s, mode="sweep")
    for ss, f2 in zip(fam[2].spawn(len(BANDWIDTHS)), BANDWIDTHS):
        for s in _seeds(ss, k(SIZES["bandwidth"])):
            add("bandwidth", s, mode="sweep", f2=f2)
    for ss, f2 in zip(fam[3].spawn(len(MULTI_BANDS)), MULTI_BANDS):
        for s in _seeds(ss, k(SIZES["multi"]) // len(MULTI_BANDS) + 1):
            add("multi", s, mode="sweep", f2=f2)
    fn_ss = iter(fam[4].spawn(2 * len(DS.LEVELS)))
    for lvl in DS.LEVELS:
        for mode, size in (("direct", "fn_direct"), ("sweep", "fn_sweep")):
            for s in _seeds(next(fn_ss), k(SIZES[size])):
                add("fn", s, mode=mode, level=lvl)
    res_ss = iter(fam[5].spawn(2 * 12))
    for mode in ("direct", "sweep"):
        for sep in range(1, 13):
            for s in _seeds(next(res_ss), k(SIZES["resolution"])):
                add("resolution", s, mode=mode, separation=sep)
    for s in _seeds(fam[6], k(SIZES["mutation"])):
        add("mutation", s, mode="sweep", mutation=MUTATION)
    return specs


def _direct_arrays(dev, rng, sigma: float, nkind: str, ref_scale: float | None = None):
    x = DS.gen.impulse(DS.L)
    y = dev(x) + DS.noise(rng, DS.L, sigma, nkind)
    ref = DS.noise(rng, DS.L, sigma, nkind)
    if ref_scale is not None:
        ref = ref * ref_scale
    return x, y, ref


def _sweep_arrays(dev, rng, sigma: float, nkind: str, f2: float):
    """Sweep capture as in cycle 2; 'misestimated': the noise reference has the wrong level (x 0.7 or x 1.4)."""
    x = DS.sweep_stimulus(f2)
    xp = np.concatenate([x, np.zeros(DS.SW_PAD)])
    if nkind == "quantisation":
        y = DS.quantise(dev(xp), rng)
        ref = DS.quantise(np.zeros(xp.size), rng)
    elif nkind == "misestimated":
        y = dev(xp) + DS.noise(rng, xp.size, sigma, "white")
        ref = float(rng.choice([0.7, 1.4])) * DS.noise(rng, xp.size, sigma, "white")
    else:
        y = dev(xp) + DS.noise(rng, xp.size, sigma, nkind)
        ref = DS.noise(rng, xp.size, sigma, nkind)
    return x, y, ref


def generate_one(spec: dict[str, Any]) -> tuple[dict[str, Any], np.ndarray, np.ndarray, np.ndarray]:
    """(metadata incl. ground truth, stimulus, device output, noise reference) of one capture specification."""
    rng = np.random.default_rng(spec["seed"])
    fam, mode = spec["family"], spec["mode"]
    meta: dict[str, Any] = {}
    if fam == "fp":
        if rng.random() < 0.2:
            dname, dev = V2._main_path_device(rng)
        else:
            dname, dev = DS.echo_free_device(rng)
        sigma = float(10 ** rng.uniform(-5.0, -3.5))
        if mode == "direct":
            nkind = str(rng.choice(["white", "coloured", "hum", "misestimated"]))
            nk = "white" if nkind == "misestimated" else nkind
            x = DS.gen.impulse(DS.L)
            y = dev(x) + DS.noise(rng, DS.L, sigma, nk)
            ref = DS.noise(rng, DS.L, sigma, nk) * (float(rng.choice([0.7, 1.4])) if nkind == "misestimated" else 1.0)
            meta.update(band="full")
        else:
            nkind = str(rng.choice(V2.NOISE_KINDS))
            f2 = float(rng.choice([2500.0, 5000.0, 10000.0, 10000.0, 20000.0]))
            x, y, ref = _sweep_arrays(dev, rng, sigma, nkind, f2)
            meta.update(band=f"{f2:g}", f2=f2)
        meta.update(device=dname, noise=nkind, sigma=sigma, truth=[])
    elif fam in ("bandwidth", "multi"):
        f2 = spec["f2"]
        peak, sv = DS.sweep_profile(f2)
        if fam == "bandwidth":
            snr = 10.0
            sign = float(rng.choice([1.0, -1.0]))
            d = int(rng.integers(30, 1000))
            taps = [(d, sign * snr * DS.SWEEP_SIGMA * float(sv[d]) / peak)]
        else:
            m = int(rng.integers(2, 4))
            ds_ = sorted(int(v) for v in rng.choice(np.arange(60, 1000, 40), size=m, replace=False))
            taps = [(d, float(rng.choice([1.0, -1.0])) * float(rng.uniform(10.0, 20.0)) * DS.SWEEP_SIGMA
                     * float(sv[d]) / peak) for d in ds_]
        x, y, ref = _sweep_arrays(lambda s: P.echoes(s, taps), rng, DS.SWEEP_SIGMA, "white", f2)
        meta.update(f2=f2, sigma=DS.SWEEP_SIGMA, noise="white", truth=[list(t) for t in taps])
    elif fam == "fn":
        lvl = spec["level"]
        d = int(rng.integers(5, 1500))
        pol = float(rng.choice([-1.0, 1.0]))
        if mode == "direct":
            sigma = 1e-3
            a = pol * lvl * sigma
            x, y, ref = _direct_arrays(lambda s: P.echoes(s, [(d, a)]), rng, sigma, "white")
        else:
            peak, sv = DS.sweep_profile()
            sigma = DS.SWEEP_SIGMA
            a = pol * lvl * sigma * float(sv[d]) / peak
            x, y, ref = _sweep_arrays(lambda s: P.echoes(s, [(d, a)]), rng, sigma, "white", 10000.0)
            meta.update(f2=10000.0)
        meta.update(sigma=sigma, noise="white", truth=[[d, a]], level=lvl)
    elif fam == "resolution":
        sep = spec["separation"]
        taps = [(sep, 0.5)]
        if mode == "direct":
            x, y, ref = _direct_arrays(lambda s: P.echoes(s, taps), rng, 1e-4, "white")
            meta.update(sigma=1e-4)
        else:
            x, y, ref = _sweep_arrays(lambda s: P.echoes(s, taps), rng, 1e-6, "white", 10000.0)
            meta.update(sigma=1e-6, f2=10000.0)
        meta.update(noise="white", truth=[[sep, 0.5]], separation=sep)
    elif fam == "mutation":
        dname, dev = DS.echo_free_device(rng)
        nkind = str(rng.choice(["white", "coloured", "quantisation"]))
        sigma = float(10 ** rng.uniform(-5.0, -3.5))
        x, y, ref = _sweep_arrays(dev, rng, sigma, nkind, 10000.0)
        meta.update(device=dname, noise=nkind, sigma=sigma, f2=10000.0, truth=[], mutation=spec["mutation"])
    else:
        raise ValueError(fam)
    return meta, x, y, ref


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def source_hashes() -> dict[str, str]:
    return {f: hashlib.sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in FROZEN_SOURCES}


def _environment() -> dict[str, Any]:
    import platform
    import scipy
    return {"python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": f"{sys.platform}-{platform.machine().lower()}", "processor": platform.processor() or None}


def generate(phase: str, root: int, scale: float, archive: Path, cfg_version: str = CFG) -> dict[str, Any]:
    """Generate every capture of the phase once and write the archive; returns the manifest."""
    archive.mkdir(parents=True, exist_ok=True)
    if any(archive.iterdir()):
        raise SystemExit(f"refused: {archive} is not empty (an archive is written once)")
    specs = plan(root, scale)
    t0 = time.time()
    stimuli: dict[str, dict[str, Any]] = {}
    stim_arrays: dict[str, np.ndarray] = {}
    shards: list[dict[str, Any]] = []
    captures: list[dict[str, Any]] = []
    buf: dict[str, np.ndarray] = {}
    buf_ids: list[str] = []

    def flush() -> None:
        if not buf:
            return
        name = f"shard-{len(shards):04d}.npz"
        np.savez_compressed(archive / name, **buf)
        shards.append({"file": name, "sha256": _file_sha(archive / name), "bytes": (archive / name).stat().st_size,
                       "captures": list(buf_ids)})
        buf.clear()
        buf_ids.clear()

    with config.use(config.load(cfg_version)):
        for spec in specs:
            meta, x, y, ref = generate_one(spec)
            xs = _digest(x)
            if xs not in stimuli:
                key = f"stimulus_{len(stimuli):02d}"
                stimuli[xs] = {"key": key, "shape": list(x.shape), "dtype": "<f8", "sha256": xs,
                               "description": ("unit impulse, 4096 samples" if spec["mode"] == "direct" else
                                               f"faded exponential sweep 100 Hz - {meta.get('f2', 10000.0):g} Hz, "
                                               f"{DS.SW_N} samples (the capture appends {DS.SW_PAD} zeros)")}
                stim_arrays[key] = np.ascontiguousarray(x, dtype="<f8")
            if len(buf_ids) == SHARD_CAPTURES:
                flush()
            shard = f"shard-{len(shards):04d}.npz"
            arrays = {}
            for nm, arr in (("y", y), ("ref", ref)):
                a = np.ascontiguousarray(arr, dtype="<f8")
                buf[f"{spec['id']}__{nm}"] = a
                arrays[nm] = {"key": f"{spec['id']}__{nm}", "shard": shard, "shape": list(a.shape), "dtype": "<f8",
                              "sha256": _digest(a)}
            buf_ids.append(spec["id"])
            captures.append({**spec, "fixture": spec["id"], "sample_rate": FS, "generator_revision": GENERATOR_REVISION,
                             "configuration": cfg_version, "stimulus": xs, "arrays": arrays, **meta})
        flush()
        np.savez_compressed(archive / "stimuli.npz", **stim_arrays)
        manifest = {
            "schema": ARCHIVE_SCHEMA, "phase": phase, "seed_root": root, "scale": scale, "sample_rate": FS,
            "configuration": {"version": cfg_version, "sha256": config.active().sha256},
            "generator": {"script": "scripts/m2_2/detection_statistics_v3.py", "revision": GENERATOR_REVISION,
                          "commit": _git("rev-parse", "HEAD"),
                          "worktree_clean": _git("status", "--porcelain", "--untracked-files=no") == "",
                          "source_sha256_lf": source_hashes(), "environment": _environment(),
                          "seconds": round(time.time() - t0, 1)},
            "format": "NumPy .npz (zip of .npy), little-endian float64 ('<f8'), C order; array SHA-256 over the raw "
                      "little-endian bytes; shard SHA-256 over the file",
            "stimuli": {"file": "stimuli.npz", "sha256": _file_sha(archive / "stimuli.npz"),
                        "arrays": list(stimuli.values())},
            "shards": shards, "captures": captures}
    manifest["captures_sha256"] = hashlib.sha256(json.dumps(
        [{k: c[k] for k in ("id", "stimulus")} | {"arrays": {n: v["sha256"] for n, v in c["arrays"].items()}}
         for c in captures], sort_keys=True).encode()).hexdigest()
    (archive / "manifest.json").write_text(json.dumps(manifest, indent=1, default=float) + "\n", encoding="utf-8")
    return manifest


def verify_archive(archive: Path) -> tuple[dict[str, Any], list[str]]:
    """Load the manifest and check every shard and array hash; returns (manifest, problems)."""
    man = json.loads((archive / "manifest.json").read_text(encoding="utf-8"))
    problems: list[str] = []
    if man.get("schema") != ARCHIVE_SCHEMA:
        problems.append(f"schema {man.get('schema')!r}")
    files = [(man["stimuli"]["file"], man["stimuli"]["sha256"])] + [(s["file"], s["sha256"]) for s in man["shards"]]
    for f, h in files:
        p = archive / f
        if not p.is_file():
            problems.append(f"missing {f}")
        elif _file_sha(p) != h:
            problems.append(f"file hash {f}")
    if problems:
        return man, problems
    with np.load(archive / man["stimuli"]["file"]) as z:
        for st in man["stimuli"]["arrays"]:
            a = z[st["key"]]
            if a.dtype.str != st["dtype"] or list(a.shape) != st["shape"] or _digest(a) != st["sha256"]:
                problems.append(f"stimulus {st['key']}")
    by_shard: dict[str, list[dict]] = {}
    for c in man["captures"]:
        by_shard.setdefault(c["arrays"]["y"]["shard"], []).append(c)
    for s in man["shards"]:
        with np.load(archive / s["file"]) as z:
            for c in by_shard.get(s["file"], []):
                for nm, info in c["arrays"].items():
                    a = z[info["key"]]
                    if a.dtype.str != info["dtype"] or list(a.shape) != info["shape"] or _digest(a) != info["sha256"]:
                        problems.append(f"array {info['key']}")
    return man, problems


# ============================================================================ analysis of one archived capture

_STIM: dict[str, np.ndarray] = {}


def _analyse(mode: str, x, y, ref, settings: dict[str, Any], mutated: bool = False):
    real = S._reference_sigma
    if mutated:                                    # cycle-1 mutation: sigma(t) from the noise reference x 0.5
        def biased(*a, **k):
            r = real(*a, **k)
            return None if r is None else (r[0] * 0.5, r[1])
        S._reference_sigma = biased
    try:
        if mode == "direct":
            ir = impulse.direct_impulse(x, y, FS, noise=ref, strict=False)
            return S.analyse(ir, noise=ref, **settings), None
        est = transfer.estimate_aperiodic(x, y, FS, noise=ref, strict=False)
        return S.analyse(impulse.deconvolve(est, beta=1e-3), est, **settings), est
    finally:
        S._reference_sigma = real


def _arrival_records(an: S.SecondaryPathAnalysis) -> list[list[Any]]:
    return [[a["interpretation"]["class"], bool(a["trust"]["trusted"]), float(a["estimate"]["delay_samples"]),
             float(a["estimate"]["amplitude_rel"])] for a in an.arrivals]


def _common(an: S.SecondaryPathAnalysis) -> dict[str, Any]:
    if an.status != "assessed":
        return {"status": an.status, "arrivals": [], "trust_reasons": an.trust.get("reasons")}
    return {"status": an.status, "arrivals": _arrival_records(an), "trusted": bool(an.trust["trusted"]),
            "trust_reasons": an.trust["reasons"], "noise_sigma_scale": an.noise.get("sigma_scale"),
            "residual": {k: an.diagnostics["residual_summary"][k] for k in ("max_abs_db_re_main", "rms_db_re_main")},
            "component_limit_reached": an.diagnostics["residual_summary"]["component_limit_reached"],
            "pursuit": an.diagnostics.get("pursuit"),
            "main": [float(an.main["time_samples"]), float(an.main["amplitude"])] if an.main else None}


def analyse_capture(c: dict[str, Any], x, y, ref, settings: dict[str, Any]) -> dict[str, Any]:
    fam, mode = c["family"], c["mode"]
    row: dict[str, Any] = {"id": c["id"], "family": fam, "mode": mode, "seed": c["seed"],
                           "input_sha256": hashlib.sha256((c["arrays"]["y"]["sha256"] + c["arrays"]["ref"]["sha256"]
                                                           + c["stimulus"]).encode()).hexdigest()}
    for k in ("f2", "band", "device", "noise", "sigma", "level", "separation"):
        if k in c:
            row[k] = c[k]
    t0 = time.perf_counter()
    try:
        an, est = _analyse(mode, x, y, ref, settings)
        row.update(_common(an))
        truth = [float(t[0]) for t in c["truth"]]
        if fam == "fp":
            asc = V2.associate(an, [])
            row.update(fp=asc["fp"], fp_trusted=asc["fp_trusted"], fp_delays=asc["fp_delays"],
                       untrusted_reports=asc["untrusted_reports"],
                       ambiguous_reports=sum(a[0] == S.AMBIGUOUS for a in row["arrivals"]))
        elif fam in ("bandwidth", "multi"):
            crb = [V2.crb_delay(est, c["sigma"], abs(t[1])) for t in c["truth"]]
            row.update(truth_taps=c["truth"], resolution_halfwidth=an.kernel.get("resolution_lobe_halfwidth_samples"))
            row.update(V2.associate(an, truth, crb))
        elif fam == "fn":
            d, a = c["truth"][0]
            hit = [r for r in an.arrivals if abs(r["estimate"]["delay_samples"] - d) <= 1.0]
            cls = hit[0]["interpretation"]["class"] if hit else "missed"
            row.update(truth=c["truth"], hit_class=cls)
            if an.noise_sigma is not None and an.main is not None:
                sg = float(an.noise_sigma[int(round(an.main["time_samples"] + d)) % an.noise_sigma.size])
                peak_ = 1.0 if mode == "direct" else DS.sweep_profile()[0]
                row["a_over_sigma_actual"] = abs(a) * peak_ / sg if sg > 0 else None
            if hit and cls == S.SECONDARY:
                row["delay_error"] = float(hit[0]["estimate"]["delay_samples"] - d)
                row["level_error_db"] = float(hit[0]["estimate"]["level_db_re_main"] - 20.0 * math.log10(abs(a)))
        elif fam == "resolution":
            sep = c["separation"]
            hit = [r for r in an.arrivals if abs(r["estimate"]["delay_samples"] - sep) <= 0.5]
            cls = hit[0]["interpretation"]["class"] if hit else "missed"
            row.update(truth=c["truth"], hit_class=cls,
                       within_1pct=bool(hit and abs(hit[0]["estimate"]["amplitude_rel"] - 0.5) <= 0.01),
                       secondary_amplitude_wrong=bool(hit and cls == S.SECONDARY and
                                                      abs(hit[0]["estimate"]["amplitude_rel"] - 0.5) > 0.01))
        elif fam == "mutation":
            mut, _est = _analyse(mode, x, y, ref, settings, mutated=True)
            row.update(mutated_status=mut.status, mutated_arrivals=_arrival_records(mut) if mut.status == "assessed"
                       else [], detected=bool(an.detections()) if an.status == "assessed" else None,
                       detected_mutated=bool(mut.detections()) if mut.status == "assessed" else None)
        row["error"] = None
    except Exception as exc:                                   # an analysis error is counted, never hidden
        row["error"] = f"{type(exc).__name__}: {exc}"
    row["seconds"] = round(time.perf_counter() - t0, 4)
    return row


def _shard_task(args) -> list[dict[str, Any]]:
    archive, shard, caps, stim_file, stim_keys, settings, cfg_version = args
    if not _STIM:
        with np.load(Path(archive) / stim_file) as z:
            _STIM.update({sha: z[key] for sha, key in stim_keys.items()})
    rows = []
    with config.use(config.load(cfg_version)), np.load(Path(archive) / shard["file"]) as z:
        for c in caps:
            y, ref = z[c["arrays"]["y"]["key"]], z[c["arrays"]["ref"]["key"]]
            if _digest(y) != c["arrays"]["y"]["sha256"] or _digest(ref) != c["arrays"]["ref"]["sha256"]:
                raise SystemExit(f"refused: {c['id']} does not match its manifest hash")
            rows.append(analyse_capture(c, _STIM[c["stimulus"]], y, ref, settings))
    return rows


# ============================================================================ summaries and criteria

def fp_summary(rows: list[dict]) -> dict[str, Any]:
    out = V2.fp_summary(rows)
    ok = [r for r in rows if r.get("error") is None and r.get("status") == "assessed"]
    out["ambiguous_responses"] = V2.rate(sum(r.get("ambiguous_reports", 0) > 0 for r in ok), len(ok))
    out["untrusted_secondary_responses"] = V2.rate(sum(r.get("untrusted_reports", 0) > 0 for r in ok), len(ok))
    out["untrusted_or_ambiguous_responses"] = V2.rate(
        sum(r.get("untrusted_reports", 0) > 0 or r.get("ambiguous_reports", 0) > 0 for r in ok), len(ok))
    out["trusted_fp_rows"] = [{k: r.get(k) for k in ("id", "mode", "band", "device", "noise", "sigma", "fp_delays")}
                              for r in ok if r["fp_trusted"] > 0]
    devs: dict[str, list] = {}
    for r in ok:
        devs.setdefault(str(r["device"]).split(" ")[0], []).append(r)
    out["by_device_kind"] = {k: {"trusted_fp": V2.rate(sum(r["fp_trusted"] > 0 for r in v), len(v)),
                                 "untrusted_or_ambiguous": V2.rate(sum(r["untrusted_reports"] > 0 or
                                                                       r["ambiguous_reports"] > 0 for r in v), len(v))}
                             for k, v in sorted(devs.items())}
    return out


def fn_summary(rows: list[dict]) -> dict[str, Any]:
    pfa = float(config.active().validity("secondary_paths", "false_alarm_probability"))
    z = NormalDist().inv_cdf(1.0 - pfa / (2.0 * DS.L))
    q = lambda v: 1.0 - NormalDist().cdf(v)                                         # noqa: E731
    out: dict[str, Any] = {"direct": {}, "sweep": {}, "z_direct": z}
    for mode in ("direct", "sweep"):
        for lvl in DS.LEVELS:
            sub = [r for r in rows if r["mode"] == mode and r["level"] == lvl]
            ok = [r for r in sub if r.get("error") is None]
            hits = [r for r in ok if r.get("hit_class") == S.SECONDARY]
            classes: dict[str, int] = {}
            for r in ok:
                classes[r.get("hit_class", "error")] = classes.get(r.get("hit_class", "error"), 0) + 1
            derr = [r["delay_error"] for r in hits]
            lerr = [r["level_error_db"] for r in hits]
            act = [r["a_over_sigma_actual"] for r in ok if r.get("a_over_sigma_actual") is not None]
            rec = {"a_over_sigma": lvl, "detected": V2.rate(len(hits), len(sub)), "classes": classes,
                   "errors": len(sub) - len(ok),
                   "a_over_sigma_actual_median": float(np.median(act)) if act else None,
                   "delay_error_rms_samples": float(np.sqrt(np.mean(np.square(derr)))) if derr else None,
                   "delay_error_max_samples": float(np.max(np.abs(derr))) if derr else None,
                   "level_error_rms_db": float(np.sqrt(np.mean(np.square(lerr)))) if lerr else None,
                   "level_error_max_db": float(np.max(np.abs(lerr))) if lerr else None}
            if mode == "direct":
                pd = q(z - lvl) + q(z + lvl)
                lo, hi = float(stats.binom.ppf(0.0005, len(sub), pd)), float(stats.binom.ppf(0.9995, len(sub), pd))
                rec.update(pd_theory_single_sample=pd, **{"theory_99.9pct_count_interval": [lo, hi]},
                           consistent_with_theory=bool(lo <= len(hits) <= hi))
            out[mode][f"{lvl:g}"] = rec
    return out


def resolution_summary(rows: list[dict]) -> dict[str, Any]:
    names = {"direct": "full band (direct)", "sweep": "band-limited (sweep 100 Hz - 10 kHz)"}
    out: dict[str, Any] = {}
    for mode, name in names.items():
        out[name] = {}
        for sep in range(1, 13):
            sub = [r for r in rows if r["mode"] == mode and r["separation"] == sep]
            classes: dict[str, int] = {}
            for r in sub:
                classes[r.get("hit_class", "error")] = classes.get(r.get("hit_class", "error"), 0) + 1
            out[name][str(sep)] = {"resolved_within_1pct": V2.rate(sum(bool(r.get("within_1pct")) for r in sub),
                                                                   len(sub)), "classes": classes,
                                   "secondary_with_amplitude_error_above_1pct":
                                       sum(bool(r.get("secondary_amplitude_wrong")) for r in sub),
                                   "errors": sum(r.get("error") is not None for r in sub)}
    return out


def mutation_summary(rows: list[dict]) -> dict[str, Any]:
    ok = [r for r in rows if r.get("error") is None and r.get("detected") is not None
          and r.get("detected_mutated") is not None]
    both = sum(r["detected"] and r["detected_mutated"] for r in ok)
    only_ref = sum(r["detected"] and not r["detected_mutated"] for r in ok)
    only_mut = sum(r["detected_mutated"] and not r["detected"] for r in ok)
    disc = only_ref + only_mut
    p = float(stats.binom.sf(only_mut - 1, disc, 0.5)) if disc else 1.0
    return {MUTATION: {"mutation": DS.MUTATIONS[MUTATION], "responses": len(ok),
                       "fpr_unmutated": V2.rate(both + only_ref, len(ok)),
                       "fpr_mutated": V2.rate(both + only_mut, len(ok)),
                       "discordant_only_mutated": only_mut, "discordant_only_unmutated": only_ref,
                       "mcnemar_one_sided_p": p}}


ACCEPTANCE_V3 = {
    **V2.ACCEPTANCE_V2,
    "FP-5": "one-sided test of H0: P(trusted false secondary arrival per echo-free response, all modes pooled) >= "
            "1 % against H1: < 1 %: the one-sided 95 % Clopper-Pearson upper bound < 0.01 (n = 4000 responses at "
            "scale 1: at most 29 such responses)",
}
CHARACTERISATION_V3 = {
    "FP-U": "echo-free responses with an untrusted secondary report or an ambiguous report (rate and Clopper-Pearson "
            "95 % interval, overall and per device kind): reported, not judged",
}


def evaluate(res: dict[str, Any]) -> dict[str, Any]:
    out = V2.evaluate(res)
    for cid, c in out["criteria"].items():
        c["rule"] = ACCEPTANCE_V3[cid]
    fp = res["fp"]["fpr_trusted"]
    k, n = fp["count"], fp["trials"]
    up = cp_upper_one_sided(k, n)
    out["criteria"]["FP-5"] = {"rule": ACCEPTANCE_V3["FP-5"], "verdict": "PASS" if up < FP_TARGET else "FAIL",
                               "detail": {"count": k, "trials": n, "cp95_upper_one_sided": up, "k_max": fp5_kmax(n),
                                          "statement": ("evidence that the rate is below 1 % (H0 rejected)" if
                                                        up < FP_TARGET else "no evidence that the rate is below 1 %"),
                                          "observed_rate": k / n if n else None}}
    out["characterisation"] = {"FP-U": {"rule": CHARACTERISATION_V3["FP-U"],
                                        "overall": res["fp"]["untrusted_or_ambiguous_responses"],
                                        "untrusted_secondary": res["fp"]["untrusted_secondary_responses"],
                                        "ambiguous": res["fp"]["ambiguous_responses"],
                                        "by_device_kind": res["fp"]["by_device_kind"]}}
    out["fp1_statement"] = ("FP-1 to FP-3 test consistency with P_FA (failure to reject H0: p <= P_FA); they are not "
                            "evidence that the rate is below P_FA. FP-5 is that evidence.")
    out["all_pass"] = all(c["verdict"] == "PASS" for c in out["criteria"].values())
    return out


# ============================================================================ phases

def provenance() -> dict[str, Any]:
    cfg = config.active()
    return {"commit": _git("rev-parse", "HEAD"),
            "worktree_clean": _git("status", "--porcelain", "--untracked-files=no") == "",
            "configuration": {"version": cfg.version, "sha256": cfg.sha256}, **_environment(),
            "method": {"id": S.METHOD_ID, "revision": S.METHOD_REVISION}, "source_sha256_lf": source_hashes()}


def heldout_root(commit: str) -> int:
    return int(hashlib.sha256(f"DSP-LAB M2.2 cycle 3 held-out {commit}".encode()).hexdigest()[:16], 16) % (2 ** 63)


def analyse_archive(archive: Path, workers: int, settings: dict[str, Any], cfg_version: str = CFG
                    ) -> dict[str, Any]:
    man, problems = verify_archive(archive)
    if problems:
        raise SystemExit(f"refused: the archive does not verify ({len(problems)} problems, first: {problems[:5]})")
    t0 = time.time()
    by_shard: dict[str, list[dict]] = {}
    for c in man["captures"]:
        by_shard.setdefault(c["arrays"]["y"]["shard"], []).append(c)
    stim_keys = {st["sha256"]: st["key"] for st in man["stimuli"]["arrays"]}
    tasks = [(str(archive), s, by_shard[s["file"]], man["stimuli"]["file"], stim_keys, settings, cfg_version)
             for s in man["shards"]]
    with Pool(workers) as pool:
        rows = [r for part in pool.imap(_shard_task, tasks) for r in part]
    fams: dict[str, list[dict]] = {}
    for r in rows:
        fams.setdefault(r["family"], []).append(r)
    with config.use(config.load(cfg_version)):
        res = {"phase": man["phase"], "seed_root": man["seed_root"], "scale": man["scale"],
               "provenance": provenance(), "settings_override": settings or None,
               "archive": {"manifest_sha256": _file_sha(archive / "manifest.json"),
                           "captures_sha256": man["captures_sha256"], "captures": len(man["captures"]),
                           "verified": True, "generator": man["generator"]},
               "false_alarm_probability": float(config.active().validity("secondary_paths",
                                                                         "false_alarm_probability")),
               "fp": fp_summary(fams.get("fp", [])),
               "bandwidth": V2.echo_summary(fams.get("bandwidth", [])),
               "multi": V2.echo_summary(fams.get("multi", [])),
               "multi_trials_with_trusted_fp": sum(r.get("fp_trusted", 0) > 0 for r in fams.get("multi", [])),
               "fn": fn_summary(fams.get("fn", [])), "resolution": resolution_summary(fams.get("resolution", [])),
               "mutations": mutation_summary(fams.get("mutation", [])),
               "errors": {f: sum(r.get("error") is not None for r in v) for f, v in fams.items()}}
        sec = np.array([r["seconds"] for r in rows])
        res["runtime"] = {"seconds": round(time.time() - t0, 1), "per_capture_median": float(np.median(sec)),
                          "per_capture_p99": float(np.percentile(sec, 99)), "per_capture_max": float(np.max(sec)),
                          "slowest": sorted(({"id": r["id"], "device": r.get("device"), "seconds": r["seconds"]}
                                             for r in rows), key=lambda v: -v["seconds"])[:10]}
        res["acceptance"] = evaluate(res)
    res["trials"] = fams
    return res


def _freeze_checks(cfg) -> tuple[str, int]:
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    if frozen["configuration"]["sha256"] != cfg.sha256:
        raise SystemExit("refused: configuration differs from the frozen one")
    changed = [f for f, h in source_hashes().items() if frozen["source_sha256_lf"].get(f) != h]
    if changed:
        raise SystemExit(f"refused: changed since the freeze: {changed}")
    fc = _git("log", "-1", "--format=%H", "--", str(FROZEN.relative_to(ROOT)))
    if not fc or _git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("refused: the freeze record is not committed, or the working tree is modified")
    return fc, heldout_root(fc)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["generate", "analyse", "run", "freeze", "verify"])
    ap.add_argument("phase", nargs="?", choices=["calibration", "heldout", "routine", "development"])
    ap.add_argument("--archive")
    ap.add_argument("--out")
    ap.add_argument("--scale", type=float, default=None)
    ap.add_argument("--root", type=int, default=None, help="development phase only: an inspected seed root")
    ap.add_argument("--settings", default=None, help="development phase only: analyse() keyword overrides (JSON)")
    ap.add_argument("--config", default=None, help="development phase only: another configuration version")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    if (a.settings or a.config) and a.phase != "development":
        raise SystemExit("refused: --settings and --config are for the development phase only")
    if a.command == "verify":                                   # needs no configuration
        man, problems = verify_archive(Path(a.archive))
        print(json.dumps({"captures": len(man["captures"]), "captures_sha256": man["captures_sha256"],
                          "problems": problems[:20], "verified": not problems}, indent=1))
        return 0 if not problems else 1
    cfg_version = a.config or CFG
    cfg = config.load(cfg_version)
    config.set_active(cfg)
    if a.command == "freeze":
        calib = OUTDIR / "calibration.json"
        rec = {"stage": "C freeze (review document 12 section 11)",
               "configuration": {"version": cfg.version, "sha256": cfg.sha256},
               "thresholds": cfg.get("measurement_validity", "secondary_paths"),
               "method_defaults": cfg.get("method_defaults", "secondary_paths"),
               "method": {"id": S.METHOD_ID, "revision": S.METHOD_REVISION},
               "source_sha256_lf": source_hashes(), "criteria": ACCEPTANCE_V3, "characterisation": CHARACTERISATION_V3,
               "criteria_sha256": hashlib.sha256(json.dumps(ACCEPTANCE_V3, sort_keys=True).encode()).hexdigest(),
               "sample_sizes": SIZES, "fp5": {"target": FP_TARGET, "confidence": FP_CONFIDENCE,
                                             "k_max_at_full_size": fp5_kmax(SIZES["fp_direct"] + SIZES["fp_sweep"])},
               "bandwidths": BANDWIDTHS, "generator_revision": GENERATOR_REVISION,
               "association": "one-to-one Hungarian, gate = resolution half-width (>= 1 sample)",
               "calibration_seed_root": CALIBRATION_ROOT, "spent_roots": SPENT_ROOTS,
               "calibration_result_sha256": _file_sha(calib) if calib.is_file() else None,
               "heldout_seed_rule": "int(sha256('DSP-LAB M2.2 cycle 3 held-out ' + commit)[:16], 16) mod 2**63, "
                                    "commit = the commit that adds this file",
               "identical_inputs": "the held-out captures are generated once into an archive and every analysis "
                                   "verifies the archive hashes first",
               "provenance": provenance(),
               "rule": "the held-out phase runs once, only with this configuration hash and these source hashes; no "
                       "change after the held-out result is inspected"}
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: rec[k] for k in ("configuration", "criteria_sha256", "calibration_seed_root")}, indent=1))
        return 0
    archive = Path(a.archive)
    settings = json.loads(a.settings) if a.settings else {}
    if a.phase == "development":
        if a.root is None or a.root == CALIBRATION_ROOT:
            raise SystemExit("refused: the development phase needs --root, an inspected root (not the calibration "
                             "root)")
        root, scale = a.root, a.scale or 0.05
    elif a.phase == "heldout":
        fc, root = _freeze_checks(cfg)
        scale = 1.0
        print(f"held-out root {root} from freeze commit {fc}", flush=True)
    elif a.phase == "routine":
        root, scale = CALIBRATION_ROOT, a.scale or ROUTINE_SCALE
    else:
        root, scale = CALIBRATION_ROOT, a.scale or 1.0
    if a.phase != "development" and root in SPENT_ROOTS:
        raise SystemExit(f"refused: seed root {root} is spent")
    if a.command in ("generate", "run"):
        man = generate(a.phase, root, scale, archive, cfg_version)
        print(json.dumps({"generated": len(man["captures"]), "captures_sha256": man["captures_sha256"],
                          "seconds": man["generator"]["seconds"]}), flush=True)
        if a.command == "generate":
            return 0
    man = json.loads((archive / "manifest.json").read_text(encoding="utf-8"))
    if (man["phase"], man["seed_root"], man["scale"]) != (a.phase, root, scale):
        raise SystemExit(f"refused: the archive holds {man['phase']} root {man['seed_root']} scale {man['scale']}")
    res = analyse_archive(archive, a.workers, settings, cfg_version)
    if a.phase == "heldout":
        res["freeze_commit"] = fc
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1, allow_nan=False, default=float) + "\n", encoding="utf-8")
    print(json.dumps({"phase": a.phase, "seconds": res["runtime"]["seconds"], "fpr_trusted": res["fp"]["fpr_trusted"],
                      "verdicts": {c: v["verdict"] for c, v in res["acceptance"]["criteria"].items()}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
