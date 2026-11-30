"""Extract the actual measured accuracy of the M2.1 lab cases from one or more
validate-lab JSON reports (e.g. the three CI platforms).

For every LAB-TF case and every non-exact check: measured value, bound and
measured/bound ratio; per case the worst complex-response error, IR-ramp
group-delay error and phase-difference implementation error; and, across
reports, the largest spread of each measured value. Writes JSON and Markdown.

Usage: python scripts/review/m2_1_accuracy.py REPORT.json [REPORT.json ...] --out results/m2.1/accuracy
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _rows(report: dict) -> dict[tuple[str, str], dict]:
    out = {}
    for r in report["results"]:
        if not r["test_id"].startswith("LAB-TF-"):
            continue
        seen: dict[str, int] = {}
        for c in r["checks"]:
            k = c["metric"]
            seen[k] = seen.get(k, 0) + 1
            out[(r["test_id"], f"{k} #{seen[k]}" if seen[k] > 1 else k)] = {
                "verdict": c["verdict"], "unit": c["unit"], "kind": c["tolerance"]["kind"],
                "bound": c["tolerance"]["value"], "measured": c["measured"]["value"],
                "deviation": (c.get("deviation") or {}).get("value"), "status": c["measured"]["value_status"]}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reports", nargs="+")
    ap.add_argument("--out", required=True, help="output stem (writes .json and .md)")
    a = ap.parse_args(argv)
    reps = {}
    for p in a.reports:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        reps[Path(p).resolve().parent.name] = d
    tables = {k: _rows(v) for k, v in reps.items()}
    keys = sorted(set().union(*[set(t) for t in tables.values()]))
    out_rows, worst = [], {}
    for key in keys:
        vals = [t[key]["measured"] for t in tables.values() if key in t and isinstance(t[key]["measured"], (int, float))
                and not isinstance(t[key]["measured"], bool)]
        first = next(t[key] for t in tables.values() if key in t)
        bound = first["bound"]
        # ratio of the quantity the tolerance limits to its bound: |measured| for "max", |deviation| for abs/rel
        lim = [abs(t[key]["measured"] if first["kind"] == "max" else (t[key]["deviation"] or 0.0))
               for t in tables.values() if key in t and isinstance(t[key]["measured"], (int, float))
               and not isinstance(t[key]["measured"], bool)]
        ok_bound = isinstance(bound, (int, float)) and not isinstance(bound, bool) and bound > 0
        ratio = (max(lim) / (bound if first["kind"] != "rel" else bound * 1.0)) if (
            lim and ok_bound and first["kind"] in ("max", "abs")) else None
        spread = (max(vals) - min(vals)) if len(vals) > 1 else 0.0
        verdicts = sorted({t[key]["verdict"] for t in tables.values() if key in t})
        out_rows.append({"case": key[0], "check": key[1], "unit": first["unit"], "kind": first["kind"], "bound": bound,
                         "measured_max_abs": max((abs(v) for v in vals), default=None), "ratio_to_bound": ratio,
                         "spread_across_reports": spread, "verdicts": verdicts,
                         "present_in": sum(1 for t in tables.values() if key in t)})
        case = key[0]
        w = worst.setdefault(case, {})
        for tag, needle in (("complex_rel", "max |H - H_ref| / max |H_ref|"), ("gd_ramp_samples", "(IR ramp, Smith)"),
                            ("gd_pd_impl_samples", "central difference of the analytic phase"),
                            ("ir_abs", "max |h - h_ref|")):
            if needle in key[1] and vals:
                w[tag] = max(w.get(tag, 0.0), max(abs(v) for v in vals))
    stem = Path(a.out)
    stem.parent.mkdir(parents=True, exist_ok=True)
    summary = {"reports": {k: {"commit": v["environment"].get("lab_revision"),
                               "configuration": v["measurement_config"]["version"],
                               "summary": v["summary"]} for k, v in reps.items()},
               "checks": out_rows, "worst_per_case": worst,
               "max_ratio_to_bound": max((r["ratio_to_bound"] for r in out_rows if r["ratio_to_bound"] is not None),
                                         default=None),
               "verdict_disagreements": [r for r in out_rows if len(r["verdicts"]) > 1]}
    stem.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    def f(v):
        return "–" if v is None else (f"{v:.2e}" if isinstance(v, float) and v != 0 else f"{v}")
    md = ["| Case | Max complex error (rel) | IR-ramp group delay (samples) | Phase-difference impl. (samples) | "
          "Max IR error |", "|---|---|---|---|---|"]
    for case in sorted(worst):
        w = worst[case]
        md.append(f"| {case} | {f(w.get('complex_rel'))} | {f(w.get('gd_ramp_samples'))} | "
                  f"{f(w.get('gd_pd_impl_samples'))} | {f(w.get('ir_abs'))} |")
    stem.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("reports", "max_ratio_to_bound")}, indent=2))
    print(f"verdict disagreements: {len(summary['verdict_disagreements'])}")
    return 0 if not summary["verdict_disagreements"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
