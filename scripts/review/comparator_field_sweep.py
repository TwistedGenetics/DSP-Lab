#!/usr/bin/env python3
"""Exploratory type sweep of the evidence comparator (F-M2.1-A2, review document 16 section 19 step 4).

Every field path of the four evidence files of one stored CI run is replaced, in turn, by each JSON type different from
its own (string, null, array, object, number, boolean), and scripts/review/compare_platforms.run() is called on the
modified copy. The contract: every such input is rejected (exit 2) with a specific code, never accepted and never
INTERNAL_ERROR (which means a defect reached the safety net). Findings become fixed tests in
tests/integration/test_comparator_malformed_evidence.py; the sweep itself is too slow for the suite (about 1000
comparisons, ~0.5 s each).

  python scripts/review/comparator_field_sweep.py --out results/m2.1/maintenance/comparator_field_sweep_final.json

Depths: environment.json 5, ci-run.json 3, MANIFEST.json 4, validate-lab.json 4 (first result and first check only).
Fields that differ only in their position in a list (results beyond the first, checks beyond the first) are skipped.
"""
from __future__ import annotations

import argparse
import collections
import copy
import importlib.util
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "ci-evidence" / "run-46629162522-8eab3f48b1815d2bde4e6ac6079f3934eac06e5b"
PLATS = ("m1-results-macos-arm64", "m1-results-windows-x64", "m1-results-linux-x64")
REPLACEMENTS = ("x", None, [], {}, 1.5, True)
TARGETS = (("environment.json", PLATS[0], 5), ("ci-run.json", PLATS[0], 3), ("MANIFEST.json", None, 4),
           ("validate-lab.json", PLATS[0], 4))


def _cp():
    spec = importlib.util.spec_from_file_location("compare_platforms_sweep", ROOT / "scripts" / "review" /
                                                  "compare_platforms.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _paths(o, pre=(), depth=0, maxd=5):
    yield pre
    if depth >= maxd:
        return
    if isinstance(o, dict):
        for k, v in list(o.items())[:40]:
            yield from _paths(v, pre + (k,), depth + 1, maxd)
    elif isinstance(o, list):
        for i, v in enumerate(o[:2]):
            yield from _paths(v, pre + (i,), depth + 1, maxd)


def _set(o, p, v):
    if not p:
        return v
    t = o
    for k in p[:-1]:
        t = t[k]
    t[p[-1]] = v
    return o


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    cp = _cp()
    stats: collections.Counter = collections.Counter()
    bad = []
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        base, work = Path(tmp) / "base", Path(tmp) / "work"
        for p in PLATS:
            shutil.copytree(RUN / p, base / p)
        shutil.copy2(RUN / "MANIFEST.json", base / "MANIFEST.json")
        for fname, plat, maxd in TARGETS:
            src = (base / plat / fname) if plat else base / fname
            orig = json.loads(src.read_text(encoding="utf-8"))
            for p in _paths(orig, maxd=maxd):
                if fname == "validate-lab.json" and len(p) >= 2 and p[0] == "results" and p[1] != 0:
                    continue
                if fname == "validate-lab.json" and len(p) >= 4 and p[0] == "results" and p[2] == "checks" and p[3] != 0:
                    continue
                ov = orig
                for k in p:
                    ov = ov[k]
                for r in REPLACEMENTS:
                    if type(r) is type(ov) or (r is None and ov is None):
                        continue
                    shutil.rmtree(work, ignore_errors=True)
                    shutil.copytree(base, work)
                    dst = (work / plat / fname) if plat else work / fname
                    dst.write_text(json.dumps(_set(copy.deepcopy(orig), p, r)), encoding="utf-8")
                    rc, out = cp.run([str(work / q) for q in PLATS])
                    codes = sorted({x["code"] for x in out.get("problems", [])})
                    stats[f"{fname}|exit {rc}"] += 1
                    if rc != 2 or "INTERNAL_ERROR" in codes:
                        bad.append({"file": fname, "path": list(map(str, p)), "replacement": type(r).__name__,
                                    "exit": rc, "codes": codes})
    rec = {"purpose": __doc__.splitlines()[0], "run": RUN.name, "comparisons": sum(stats.values()),
           "counts": dict(stats), "not_rejected_or_internal_error": bad, "seconds": round(time.perf_counter() - t0, 1)}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(f"{rec['comparisons']} comparisons; not rejected or INTERNAL_ERROR: {len(bad)}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
