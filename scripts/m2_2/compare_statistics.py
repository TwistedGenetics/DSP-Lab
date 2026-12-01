#!/usr/bin/env python3
"""Cross-platform comparison of M2.2 statistics results (review document 11, section 11).

  python scripts/m2_2/compare_statistics.py DIR --out statistics-comparison.json

DIR holds one sub-directory per platform (m2-statistics-<label>/statistics-<profile>.json). For every family the
comparison separates:
  input differences    - per-trial SHA-256 digests of the generated captures differ: the random draws (or the signal
                         generation) differ between platforms; outcome differences of those trials are not
                         attributed to the analyzer;
  analyzer differences - identical input digests but different outcomes (detection counts, false arrivals,
                         associations), or delay estimates differing by more than 1e-6 samples;
  verdict differences  - a pre-registered criterion with different verdicts.
Exit 0: verdicts identical (differences, if any, are recorded); 1: a verdict differs; 2: inputs missing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _load(d: Path) -> dict[str, dict]:
    out = {}
    for sub in sorted(p for p in d.iterdir() if p.is_dir()):
        files = sorted(sub.glob("statistics-*.json"))
        if files:
            out[sub.name.replace("m2-statistics-", "")] = json.loads(files[0].read_text(encoding="utf-8"))
    return out


def _key(row: dict) -> tuple:
    return (row.get("seed"), row.get("mode"), row.get("family"), row.get("f2"))


def _outcome(row: dict) -> tuple:
    return (row.get("error"), row.get("fp"), row.get("fp_trusted"), row.get("tp"), row.get("fn"), row.get("ambiguous"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = _load(Path(a.dir))
    if len(res) < 2:
        Path(a.out).write_text(json.dumps({"error": "fewer than two platform results", "found": list(res)}) + "\n")
        return 2
    plats = sorted(res)
    ref = plats[0]
    report: dict = {"platforms": plats, "reference": ref, "families": {}, "verdicts": {}, "provenance": {
        p: res[p].get("provenance") for p in plats}}
    for fam in ("fp", "bandwidth", "multi"):
        rows = {p: {_key(r): r for r in res[p]["trials"][fam]} for p in plats}
        inp, ana, loc = [], [], []
        for k, r0 in rows[ref].items():
            for p in plats[1:]:
                r1 = rows[p].get(k)
                if r1 is None:
                    inp.append({"trial": list(map(str, k)), "platform": p, "issue": "missing"})
                    continue
                if r0.get("input_sha256") != r1.get("input_sha256"):
                    inp.append({"trial": list(map(str, k)), "platform": p, "issue": "input digest differs"})
                    continue
                if _outcome(r0) != _outcome(r1):
                    ana.append({"trial": list(map(str, k)), "platform": p, ref: _outcome(r0), p: _outcome(r1)})
                l0 = [x["error_samples"] for x in r0.get("localisation", [])]
                l1 = [x["error_samples"] for x in r1.get("localisation", [])]
                if len(l0) == len(l1) and l0:
                    dmax = max(abs(x - y) for x, y in zip(l0, l1))
                    if dmax > 1e-6:
                        loc.append({"trial": list(map(str, k)), "platform": p, "max_delay_difference": dmax})
        report["families"][fam] = {"trials": len(rows[ref]), "input_differences": inp,
                                   "analyzer_outcome_differences": ana, "delay_differences_above_1e-6": loc}
    for p in plats:
        report["verdicts"][p] = {c: v["verdict"] for c, v in res[p]["acceptance"]["criteria"].items()}
    crit = sorted(report["verdicts"][ref])
    diff = [c for c in crit if len({report["verdicts"][p].get(c) for p in plats}) > 1]
    report["verdict_differences"] = diff
    report["summary"] = {f: {k: len(v) if isinstance(v, list) else v for k, v in d.items()}
                         for f, d in report["families"].items()}
    Path(a.out).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"verdict_differences": diff, "summary": report["summary"]}, indent=1))
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
