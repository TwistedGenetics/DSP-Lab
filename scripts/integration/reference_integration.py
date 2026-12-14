#!/usr/bin/env python3
"""Isolated reference integration of the shared product validation interface (V1.0 direction s6).

Plays the part of a product end to end, without touching any product repository: a reference "engine" (an ideal
gain of 0.5 and a pure delay of 3 samples, ``ref-gain-delay`` 1.0.0, profile P1, implemented here) renders a
closed-form DSP-Lab stimulus; DSP-Lab measures the render with its own, independent analyzers through the command
line (level and frequency of a sine render with ``analyse``; delay of an impulse render with ``latency``, since a
periodic stimulus is ambiguous for delay); a bit-identity regression compares the impulse render's SHA-256 (exactly
representable samples, so identical on every platform) with the reference collection recorded below; the script writes a ``tg.product-validation/1`` manifest with
every evidence file's SHA-256 and validates it with ``dsp-lab-product validate`` (hashes recomputed).

Usage:  python scripts/integration/reference_integration.py --out DIR [--break-engine]
        (--break-engine makes the engine's gain 0.501: the level check and the bit identity then FAIL, the manifest's
        derived status is FAIL; a negative control)
Exit code: that of the validation (0 valid, 1 invalid). Never evidence for any product.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

from dsp_lab import __version__, config
from dsp_lab.cli import main as dsp_lab
from dsp_lab.integration.cli import main as dsp_lab_product
from dsp_lab.integration import manifest as M
from dsp_lab.io import read_wav, write_wav_float32

GAIN, DELAY = 0.5, 3
# Reference collection "ref-gain-delay renders" version 1: the SHA-256 of the engine's float32 WAV render of the
# stimulus below, recorded when the collection was created (immutable; a new engine output is a new version).
REFERENCE_RENDER_SHA256 = "0160d802237436fcef92a130a272731d0c750fb98a014819e3357ca9bde6125a"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def engine(x: np.ndarray, gain: float) -> np.ndarray:
    """The reference engine under test (the "product" side): y[n] = gain * x[n - DELAY]."""
    y = np.zeros_like(x)
    y[DELAY:] = gain * x[:-DELAY]
    return y


def verdict_of(report: Path) -> str:
    s = json.loads(report.read_text(encoding="utf-8"))["summary"]
    return "PASS" if s["overall"] == "PASS" and s["counts"].get("PASS", 0) > 0 else s["overall"]


def run(out: Path, gain: float) -> int:
    out.mkdir(parents=True, exist_ok=True)
    stim, rend = out / "stimulus.wav", out / "render.wav"
    imp, imp_rend = out / "impulse.wav", out / "impulse_render.wav"
    assert dsp_lab(["generate", "sine", "--out", str(stim), "--frequency", "1000", "--amplitude", "0.5",
                    "--duration", "1.0"]) == 0
    assert dsp_lab(["generate", "impulse", "--out", str(imp), "--index", "100", "--amplitude", "0.5",
                    "--samples", "4800"]) == 0
    for src, dst in ((stim, rend), (imp, imp_rend)):
        x = read_wav(src)
        write_wav_float32(dst, engine(x.samples[:, 0], gain), x.sample_rate)
    expect_db = 20 * math.log10(0.5 * 0.5 / math.sqrt(2))                # analytic: gain 0.5 on a 0.5-peak sine
    dsp_lab(["analyse", str(rend), "--metrics", "levels,frequency", "--expect-frequency", "1000",
             "--tolerance-cents", "0.5", "--expect-rms-dbfs", f"{expect_db:.6f}", "--tolerance-db", "0.01",
             "--json", str(out / "analyse.json")])
    dsp_lab(["latency", "--stimulus", str(imp), "--response", str(imp_rend), "--declared-latency", str(DELAY),
             "--tolerance-samples", "0.01", "--json", str(out / "latency.json")])
    render_sha = sha(imp_rend)
    bit = "PASS" if render_sha == REFERENCE_RENDER_SHA256 else "FAIL"
    (out / "render_identity.json").write_text(json.dumps(
        {"test_id": "REF-INT-BIT-01", "render_sha256": render_sha, "reference_sha256": REFERENCE_RENDER_SHA256,
         "verdict": bit}, indent=1) + "\n", encoding="utf-8")
    cfg = config.load(None)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parents[2]).stdout.strip() or "0000000"
    results = [
        {"test_id": "REF-INT-LVL-01", "engine": "ref-gain-delay", "verdict": verdict_of(out / "analyse.json"),
         "evidence": "analyse.json", "note": f"RMS {expect_db:.4f} dBFS +/- 0.01 dB and 1000 Hz +/- 0.5 cent"},
        {"test_id": "REF-INT-LAT-01", "engine": "ref-gain-delay", "verdict": verdict_of(out / "latency.json"),
         "evidence": "latency.json", "note": f"declared latency {DELAY} samples +/- 0.01"},
        {"test_id": "REF-INT-BIT-01", "engine": "ref-gain-delay", "verdict": bit, "evidence": "render_identity.json",
         "note": "render bit-identical to the reference collection"},
    ]
    m = {
        "schema_version": M.SCHEMA_V1,
        "product": {"name": "DSP-Lab isolated reference integration", "repository": "TwistedGenetics/DSP-Lab",
                    "platform_class": "desktop-app", "release_schedule": "independent"},
        "build": {"source_commit": commit, "label": "reference integration (scripts/integration)",
                  "dsp_lab": {"version": __version__, "commit": commit}},
        "engines": [{"engine": "ref-gain-delay", "version": "1.0.0", "profile": "P1", "heritage": False,
                     "intentional_characteristics": [f"gain {GAIN}", f"pure delay of {DELAY} samples"]}],
        "measurement": {"configuration_version": cfg.version, "configuration_sha256": cfg.sha256},
        "stimuli": [{"id": "sine-1k-0.5", "kind": "closed-form", "sha256": sha(stim),
                     "description": "dsp-lab generate sine 1000 Hz, peak 0.5, 1 s, 48 kHz, float32"},
                    {"id": "impulse-100-0.5", "kind": "closed-form", "sha256": sha(imp),
                     "description": "dsp-lab generate impulse at sample 100, 0.5, 4800 samples, 48 kHz, float32"},
                    {"id": "impulse-render", "kind": "reference-render", "sha256": render_sha,
                     "collection": "ref-gain-delay renders v1"}],
        "regression": {"reference_collections": [{"name": "ref-gain-delay renders", "version": "1", "count": 1,
                                                  "immutable": True, "passed": int(bit == "PASS"),
                                                  "failed": int(bit == "FAIL"), "not_run": 0}],
                       "results": results},
        "uncertainty": {"status": "not_estimated"},
        "native_performance": {"state": "not_applicable", "label": "unknown"},
        "evidence": [{"path": p, "sha256": sha(out / p), "label": "verified"}
                     for p in ("analyse.json", "latency.json", "render_identity.json")],
        "acceptance": {"status": "NOT_EVALUATED", "basis": "derived from the three results and the collection"},
        "decisions": {"engineering_recommendation": {"state": "none"}, "verified_acceptance": {"state": "none"},
                      "owner_authorisation": {"state": "none"}, "release_approval": {"state": "none"}},
        "limitations": ["demonstration of the interface only; the engine is a closed-form reference, not a product"],
    }
    m["acceptance"]["status"] = M.derive_status(m)
    (out / "manifest.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")
    return dsp_lab_product(["validate", str(out / "manifest.json"), "--evidence-root", str(out),
                            "--json", str(out / "validation.json")])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--break-engine", action="store_true", help="negative control: gain 0.501")
    a = ap.parse_args(argv)
    return run(a.out, 0.501 if a.break_engine else GAIN)


if __name__ == "__main__":
    sys.exit(main())
