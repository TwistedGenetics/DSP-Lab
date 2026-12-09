"""M2.3 review package (round 13): scope labels, resolution cells and conditional aggregates of the lab cases under
gate revision 2.1. NOT an experiment and not evidence of acceptance: no random number of its own, nothing judged.

It extends the round-12 census (scripts/review/m2_3_conditional_claim_census.py, which counted white-noise-
conditional lines) to the questions of the review package docs/M2_3_CLAIM_SCOPE_REVIEW_PACKAGE.md:
  * which descriptive scope label (runner/line_scope.py: resolved, cell, conditional, not_stated) each line's
    amplitude claim receives in the registered lab cases;
  * how much of each aggregate (alias, intended, image power) comes from lines of each label, i.e. how much of a
    printed aggregate is a sum of overlapping resolution cells or of conditional claims;
  * the residual-check outcome per line (an unknown neighbour is visible to the record only through it);
  * LAB-NLA-008 in full: the one case whose aggregates contain white-noise-conditional lines (round-12 census).

READ-ONLY. Only the cases that call the gated entry point (the round-12 census list) are run, as committed (gate
revision 1, their own fixture roots). ``aliasing_entry.identify`` is wrapped IN MEMORY ONLY: the wrapper returns the
committed call's result unchanged and, beside it, evaluates the same arguments under revision 2.1 (code revision 3)
and the descriptive helper ``line_scope.classify``. No file, default, configuration or lab case is changed.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/review/m2_3_claim_scope_census_r13.py
Output: results/research/m2_3/claim_scope_census_r13.json (refuses to overwrite).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import math  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "research" / "m2_3" / "claim_scope_census_r13.json"
R12 = ROOT / "results" / "research" / "m2_3" / "conditional_claim_census_r12.json"
ROLE_AGG = {"alias": "identified_alias_power", "intended": "intended_power", "image": "identified_image_power"}
LABELS = ("resolved", "cell", "conditional", "not_stated")


def line_power(ln: dict[str, Any]) -> float:
    """The entry point's power of one line: A^2/2 for an interior line, A^2 for DC or Nyquist."""
    a = ln["amplitude"]
    return 0.5 * a * a if ln["kind"] == "interior" else a * a


def call_summary(res3: dict[str, Any], scope: dict[str, Any], gate: dict[str, Any]) -> dict[str, Any]:
    """Pure: label counts and the label composition of each aggregate of one revision-2.1 entry-point result."""
    if res3["gate"]["revision"] != 3 or scope["scope"]["gate_revision"] != 3:
        raise ValueError("revision 2.1 records are required")
    if len(res3["lines"]) != len(scope["lines"]):
        raise ValueError("entry point and scope records do not align")
    agg = res3["aggregates"]
    excluded = {e["observed_hz"] for e in agg["excluded_lines"]} | {e["observed_hz"] for e in agg["excluded_image_lines"]}
    amp_labels = {lab: 0 for lab in LABELS}
    by_agg = {a: {"lines": {lab: 0 for lab in LABELS}, "power": {lab: 0.0 for lab in LABELS}, "total": 0.0}
              for a in ROLE_AGG.values()}
    white_cond = 0
    residual = {"passed": 0, "excess": 0, "not_feasible": 0}
    cell_spacings = []
    for ln, sc, cl in zip(res3["lines"], scope["lines"], gate["claims"]):
        lab = sc["claims"]["amplitude_interval"]["label"]
        amp_labels[lab] += 1
        residual[sc["residual_check"]] += 1
        white_cond += ("NOISE_MODEL_UNVERIFIED" in cl["conditions"]
                       and any(cl[k]["status"] == "conditional" for k in ("presence", "amplitude_interval")))
        roles = {c["role"] for c in ln["contributions"]}
        if not ln["contributions"] or len(roles) != 1 or next(iter(roles)) not in ROLE_AGG \
                or ln["observed_hz"] in excluded:
            continue
        a = ROLE_AGG[next(iter(roles))]
        p = line_power(ln)
        by_agg[a]["lines"][lab] += 1
        by_agg[a]["power"][lab] += p
        by_agg[a]["total"] += p
        if lab == "cell":
            cell_spacings.append(sc["nearest_modelled"]["spacing_bins_float"])
    for a, d in by_agg.items():                       # the composition must add up to the printed aggregate
        printed = agg.get(a, 0.0)
        if not math.isclose(d["total"], printed, rel_tol=1e-12, abs_tol=1e-300):
            raise AssertionError(f"{a}: composition {d['total']!r} differs from the printed {printed!r}")
        d["printed"] = printed
        d["fraction_not_resolved"] = ((d["power"]["cell"] + d["power"]["conditional"]) / printed) if printed else None
    return {"weighting": scope["weighting"], "n": res3["n"], "lines": len(res3["lines"]),
            "gate_conditions": sorted({c["code"] for c in res3["gate_conditions"]}),
            "amplitude_claim_labels": amp_labels, "residual_check": residual,
            "white_noise_conditional_lines": int(white_cond), "aggregates": by_agg,
            "cell_counted_lines_nearest_spacing_bins": sorted(cell_spacings)}


def nla_008_detail(res3: dict[str, Any], scope: dict[str, Any], gate: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for ln, sc, cl in zip(res3["lines"], scope["lines"], gate["claims"]):
        out.append({"observed_hz": ln["observed_hz"], "role": ln["role"],
                    "origins": [c["origin"] for c in ln["contributions"]], "status": ln["status"],
                    "status_ungated": ln["status_ungated"],
                    "amplitude": ln["amplitude"], "power": line_power(ln) if ln["amplitude"] is not None else None,
                    "claims": {k: cl[k]["status"] for k in ("presence", "amplitude_interval", "phase_interval",
                                                             "non_detection")},
                    "conditions": cl["conditions"], "qualifiers": cl["qualifiers"],
                    "amplitude_label": sc["claims"]["amplitude_interval"]["label"],
                    "residual_check": sc["residual_check"]})
    return out


def evaluate_call(identify, a: tuple, k: dict[str, Any]) -> dict[str, Any]:
    """Revision-2.1 evaluation of one entry-point call (the entry point, the gate and the scope helper on the same
    arguments). Pure with respect to the call: nothing is written, no default is changed."""
    from dsp_lab.analysis import aliasing as A
    from dsp_lab.runner import line_gate as G, line_scope as S
    res3 = identify(*a, **{**k, "gate_revision": 3})
    rec = A.identify(a[0], a[1], a[2], probes=k.get("probes", ()), noise=k.get("noise"), weighting=k.get("weighting"))
    gate = G.evaluate(rec.measurement, noise=k.get("noise"), revision=3)
    scope = S.classify(rec.measurement, gate)
    if [c["conditions"] for c in gate["claims"]] != [ln["claims"]["conditions"] for ln in res3["lines"]]:
        raise AssertionError("the separate gate evaluation differs from the entry point's")
    row = {"requested_gate_revision": k.get("gate_revision", 1), "noise_reference_supplied": k.get("noise") is not None,
           **call_summary(res3, scope, gate)}
    if row["white_noise_conditional_lines"]:
        row["lines_detail"] = nla_008_detail(res3, scope, gate)
    return row


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Totals over the per-case rows (pure)."""
    allc = [c for r in rows for c in r["calls"]]
    return {
        "cases_run": [r["case_id"] for r in rows], "all_pass_as_committed": all(r["verdict"] == "PASS" for r in rows),
        "gated_calls": len(allc), "errors": sum(len(r["errors"]) for r in rows),
        "amplitude_claim_labels": {lab: sum(c["amplitude_claim_labels"][lab] for c in allc) for lab in LABELS},
        "residual_check": {k: sum(c["residual_check"][k] for c in allc) for k in ("passed", "excess", "not_feasible")},
        "counted_lines_by_label": {a: {lab: sum(c["aggregates"][a]["lines"][lab] for c in allc) for lab in LABELS}
                                   for a in ROLE_AGG.values()},
        "calls_with_a_cell_line_in_an_aggregate": sum(1 for c in allc if any(
            c["aggregates"][a]["lines"]["cell"] for a in ROLE_AGG.values())),
        "calls_with_a_conditional_line_in_an_aggregate": sum(1 for c in allc if any(
            c["aggregates"][a]["lines"]["conditional"] for a in ROLE_AGG.values())),
        "cases_with_a_conditional_line_in_an_aggregate": sorted({r["case_id"] for r in rows for c in r["calls"] if any(
            c["aggregates"][a]["lines"]["conditional"] for a in ROLE_AGG.values())}),
        "cases_with_a_cell_line_in_an_aggregate": sorted({r["case_id"] for r in rows for c in r["calls"] if any(
            c["aggregates"][a]["lines"]["cell"] for a in ROLE_AGG.values())}),
        "largest_fraction_not_resolved_by_aggregate": {
            a: max((c["aggregates"][a]["fraction_not_resolved"] or 0.0) for c in allc) for a in ROLE_AGG.values()},
        "white_noise_conditional_lines": sum(c["white_noise_conditional_lines"] for c in allc)}


def main() -> None:
    if OUT.exists():
        raise SystemExit("result exists: results are never overwritten")
    from dsp_lab.runner import aliasing_entry as E
    from dsp_lab.runner import cases_m2_1_ca  # noqa: F401  (registers every lab case, as the CLI does)
    from dsp_lab.runner.framework import REGISTRY, run_case

    gated_ids = json.loads(R12.read_text(encoding="utf-8"))["summary"]["cases_calling_the_gated_entry_point"]
    identify = E.identify
    calls: list[dict[str, Any]] = []
    errs: list[str] = []

    def spy(*a: Any, **k: Any) -> dict[str, Any]:
        res = identify(*a, **k)                       # the committed call, returned unchanged
        try:
            calls.append(evaluate_call(identify, a, k))
        except Exception as exc:                      # recorded, never hidden
            errs.append(f"{type(exc).__name__}: {exc}"[:300])
        return res

    rows = []
    t0 = time.perf_counter()
    load0 = Path("/proc/loadavg").read_text().split()[:3] if Path("/proc/loadavg").exists() else None
    try:
        E.identify = spy
        for c in REGISTRY:
            if c.case_id not in gated_ids:
                continue
            calls.clear()
            errs.clear()
            r = run_case(c)
            rows.append({"case_id": c.case_id, "verdict": r["verdict"], "gated_calls": len(calls) + len(errs),
                         "calls": list(calls), "errors": list(errs)})
    finally:
        E.identify = identify
    assert E.identify is identify and E.identify.__kwdefaults__["gate_revision"] == 1
    seconds = time.perf_counter() - t0

    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()

    summ = summarise(rows)
    payload = {"purpose": __doc__.splitlines()[0], "status": "descriptive; not an experiment; nothing judged",
               "gate_revision_examined": 3, "label": "2.1", "summary": summ, "rows": rows,
               "seconds": seconds, "loadavg_start": load0,
               "provenance": {"git_head": git("rev-parse", "HEAD"), "worktree_clean": git("status", "--porcelain") == "",
                              "python": sys.version.split()[0]}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1, default=repr) + "\n", encoding="utf-8")
    print(json.dumps(summ, indent=1))
    print(f"wrote {OUT.relative_to(ROOT)} in {seconds:.0f} s")


if __name__ == "__main__":
    main()
