#!/usr/bin/env python3
"""Cross-platform comparison of M2.2 cycle-3 statistics on identical archived inputs (review document 12, section 10).

  python scripts/m2_2/compare_statistics_v3.py DIR --out statistics-comparison.json

DIR holds one sub-directory per platform (m2-statistics-<label>/statistics-<profile>.json), each the output of
detection_statistics_v3.py analyse/run on the same capture archive. The comparison first establishes that every
platform analysed the same archive (equal manifest and capture digests; each analysis verified every array hash
before analysing). Every difference is then an analyser difference, never an input difference. Per capture it
compares:
  outcome      - error, status, the classification and trust of every reported arrival, the association counts (TP,
                 FP, trusted FP, FN, ambiguous), the hit class (detection families) and the mutation flags;
  estimates    - arrival delays and amplitudes, main-arrival time and amplitude: bitwise, and the largest difference;
  diagnostics  - noise sigma scale, residual metrics, trust reasons, component limit and pursuit record;
and per phase the statistical summaries and every pre-registered criterion verdict.
Exit 0: identical inputs and identical verdicts (any other difference is recorded); 1: a verdict differs;
2: fewer than two platform results; 3: the platforms analysed different inputs.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

OUTCOME = ("error", "status", "fp", "fp_trusted", "tp", "fn", "ambiguous", "hit_class", "detected", "detected_mutated",
           "mutated_status", "within_1pct", "secondary_amplitude_wrong")
DIAG = ("noise_sigma_scale", "residual", "trust_reasons", "trusted", "component_limit_reached", "pursuit")


def _load(d: Path) -> dict[str, dict]:
    out = {}
    for sub in sorted(p for p in d.iterdir() if p.is_dir()):
        files = sorted(sub.glob("statistics-*.json"))
        if files:
            out[sub.name.replace("m2-statistics-", "")] = json.loads(files[0].read_text(encoding="utf-8"))
    return out


def _classes(row: dict) -> list:
    return [(a[0], a[1]) for a in row.get("arrivals") or []]


def _estimates(row: dict) -> list[float]:
    vals = [v for a in row.get("arrivals") or [] for v in (a[2], a[3])]
    return vals + list(row.get("main") or [])


def _maxdiff(a: list[float], b: list[float]) -> float | None:
    if len(a) != len(b):
        return None
    return max((abs(x - y) for x, y in zip(a, b)), default=0.0)


def compare(res: dict[str, dict]) -> tuple[dict[str, Any], int]:
    plats = sorted(res)
    ref = plats[0]
    rep: dict[str, Any] = {"platforms": plats, "reference": ref,
                           "provenance": {p: res[p].get("provenance") for p in plats},
                           "archive": {p: res[p].get("archive", {}).get("captures_sha256") for p in plats}}
    same_inputs = len({json.dumps([res[p].get("archive", {}).get(k) for k in ("captures_sha256", "manifest_sha256")])
                       for p in plats}) == 1 and all(res[p].get("archive", {}).get("verified") for p in plats)
    rep["identical_inputs"] = same_inputs
    fams = sorted(res[ref]["trials"])
    tot = {"captures": 0, "bitwise_identical_rows": 0, "outcome_differences": 0, "estimate_differences": 0,
           "diagnostic_differences": 0}
    details: list[dict[str, Any]] = []
    max_est = 0.0
    for fam in fams:
        rows = {p: {r["id"]: r for r in res[p]["trials"].get(fam, [])} for p in plats}
        for cid, r0 in rows[ref].items():
            tot["captures"] += 1
            identical = True
            for p in plats[1:]:
                r1 = rows[p].get(cid)
                if r1 is None:
                    details.append({"id": cid, "platform": p, "missing": True})
                    identical = False
                    continue
                d: dict[str, Any] = {}
                out = [k for k in OUTCOME if r0.get(k) != r1.get(k)]
                if out or _classes(r0) != _classes(r1) or r0.get("mutated_arrivals") is not None and \
                        [x[:2] for x in r0["mutated_arrivals"]] != [x[:2] for x in r1.get("mutated_arrivals") or []]:
                    d["outcome"] = out or ["classification/trust"]
                    tot["outcome_differences"] += 1
                e0, e1 = _estimates(r0), _estimates(r1)
                if e0 != e1:
                    md = _maxdiff(e0, e1)
                    d["estimates_max_abs_diff"] = md
                    tot["estimate_differences"] += 1
                    if md is not None:
                        max_est = max(max_est, md)
                dg = [k for k in DIAG if r0.get(k) != r1.get(k)]
                if dg:
                    d["diagnostics"] = dg
                    tot["diagnostic_differences"] += 1
                if d or r0 != {**r1, "seconds": r0.get("seconds")}:
                    identical = False
                if d:
                    details.append({"id": cid, "family": fam, "platform": p, **d})
            tot["bitwise_identical_rows"] += identical
    rep["captures"] = tot
    rep["largest_estimate_difference"] = max_est
    rep["largest_estimate_differences"] = sorted(
        (d for d in details if d.get("estimates_max_abs_diff") is not None),
        key=lambda d: -d["estimates_max_abs_diff"])[:10]
    rep["captures_with_different_estimate_count"] = [d for d in details if "estimates_max_abs_diff" in d
                                                     and d["estimates_max_abs_diff"] is None][:20]
    rep["differences"] = details[:500]
    rep["differences_total"] = len(details)
    verdicts = {p: {c: v["verdict"] for c, v in res[p]["acceptance"]["criteria"].items()} for p in plats}
    rep["verdicts"] = verdicts
    rep["verdicts_identical"] = all(verdicts[p] == verdicts[ref] for p in plats)
    summ = {}
    for key in ("fp", "bandwidth", "multi", "fn", "resolution", "mutations"):
        vals = {p: json.dumps(res[p].get(key), sort_keys=True) for p in plats}
        summ[key] = len(set(vals.values())) == 1
    rep["summaries_identical"] = summ
    rep["runtime"] = {p: res[p].get("runtime", {}).get("seconds") for p in plats}
    code = 3 if not same_inputs else (0 if rep["verdicts_identical"] else 1)
    return rep, code


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = _load(Path(a.dir))
    if len(res) < 2:
        Path(a.out).write_text(json.dumps({"error": "fewer than two platform results", "found": list(res)}) + "\n")
        print(json.dumps({"error": "fewer than two platform results", "found": list(res)}))
        return 2
    rep, code = compare(res)
    Path(a.out).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("platforms", "identical_inputs", "captures", "largest_estimate_difference",
                                          "differences_total", "verdicts_identical", "summaries_identical",
                                          "runtime")}, indent=1))
    print(json.dumps({"largest_estimate_differences": rep["largest_estimate_differences"],
                      "captures_with_different_estimate_count": rep["captures_with_different_estimate_count"],
                      "outcome_differences": [d for d in rep["differences"] if "outcome" in d][:50]}, indent=1))
    print(json.dumps({"verdicts": rep["verdicts"]}, indent=1))
    return code


if __name__ == "__main__":
    sys.exit(main())
