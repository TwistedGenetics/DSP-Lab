"""M2.3 claim scope (reviewer C8, round 16): CS-1, CS-3, CS-4 and CS-5 over every gated lab-case call.

NOT an experiment and not evidence of acceptance: no random number of its own, nothing judged. It answers
CS-1's acceptance test ("every aggregate in every gated lab case has exactly one value") and checks D3's partition
(every line counted in exactly one aggregate or listed with its reason), CS-3 (no aggregate printed without its
condition), CS-4 (every aggregate labelled "sum of cell quantities") and CS-5 (no bare "resolved" in the report text)
on every call that a registered lab case makes to the gated entry point.

READ-ONLY, as the round-12 census: every registered case is run once as committed (its own configuration and fixture
roots). ``aliasing_entry.identify`` is wrapped IN MEMORY ONLY: the case gets the committed call's result unchanged
and the arguments are recorded; after the case, with the wrapper removed, the same arguments are evaluated by the
opt-in ``claim_scope.identify`` (gate revision 2.1, labelled aggregates) under the case's configuration and checked.
No file, default, configuration or lab case is changed.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python3 scripts/review/m2_3_claim_scope_cs_r16.py
Output: results/research/m2_3/claim_scope_cs_r16.json (refuses to overwrite).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "research" / "m2_3" / "claim_scope_cs_r16.json"
BARE_RESOLVED = re.compile(r"(?<![\w])resolved\b")


def check_result(res: dict[str, Any], E: Any) -> dict[str, Any]:
    """``E`` is the claim_scope module."""
    """The CS checks for one claim-scope result (pure; reads the record only)."""
    aggs = [res["aggregates"], *res["conditional_aggregates"].values()]
    conds = [a.get("condition") for a in aggs]
    counted = [e["observed_hz"] for a in aggs for e in a["lines"]]
    listed = [e["observed_hz"] for e in res["claim_scope"]["not_counted"]]
    with_contrib = [ln["observed_hz"] for ln in res["lines"] if ln["contributions"]]
    text = E.claim_scope_text(res)
    allowed = {f"[{E.CONDITION_TEXT[c]}]" for c in E.CLAIM_SCOPE_CONDITIONS}
    printed = [t for t in text if " = " in t]
    return {"cs1_one_condition_per_aggregate": conds == list(E.CLAIM_SCOPE_CONDITIONS),
            "d3_partition": (sorted(counted + listed) == sorted(with_contrib) and len(set(counted)) == len(counted)
                             and not set(counted) & set(listed)),
            "cs3_condition_printed": all(t[:t.index("]") + 1] in allowed for t in printed) if printed else False,
            "cs4_cell_sum_label": all(a["scope"] == E.CELL_SUM for a in aggs),
            "cs5_no_bare_resolved": not any(BARE_RESOLVED.search(t) for t in text),
            "lines_by_condition": {a["condition"]: len(a["lines"]) for a in aggs},
            "labels_by_condition": {a["condition"]: a["line_labels"] for a in aggs},
            "not_counted": len(listed),
            "not_counted_several_conditions": sum("more than one condition" in e["why"]
                                                  for e in res["claim_scope"]["not_counted"])}


CHECKS = ("cs1_one_condition_per_aggregate", "d3_partition", "cs3_condition_printed", "cs4_cell_sum_label",
          "cs5_no_bare_resolved")


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    calls = [c for r in rows for c in r["calls"]]
    by_cond: dict[str, int] = {}
    for c in calls:
        for k, v in c["lines_by_condition"].items():
            by_cond[k] = by_cond.get(k, 0) + v
    return {"cases": len(rows), "cases_all_pass_as_committed": all(r["verdict"] == "PASS" for r in rows),
            "cases_calling_the_gated_entry_point": [r["case_id"] for r in rows if r["calls"] or r["errors"]],
            "gated_calls": len(calls), "calls_whose_claim_scope_evaluation_raised": sum(len(r["errors"]) for r in rows),
            **{f"calls_failing_{k}": sum(1 for c in calls if not c[k]) for k in CHECKS},
            "counted_lines_by_condition": by_cond,
            "lines_not_counted": sum(c["not_counted"] for c in calls),
            "lines_not_counted_several_conditions": sum(c["not_counted_several_conditions"] for c in calls),
            "cases_with_a_conditional_aggregate_holding_lines": sorted(
                {r["case_id"] for r in rows for c in r["calls"]
                 if any(v for k, v in c["lines_by_condition"].items() if k != "none")})}


def main() -> None:
    if OUT.exists():
        raise SystemExit("result exists: results are never overwritten")
    import contextlib

    from dsp_lab import config
    from dsp_lab.runner import aliasing_entry as E, claim_scope as CS
    from dsp_lab.runner import cases_m2_1_ca  # noqa: F401  (registers every lab case, as the CLI does)
    from dsp_lab.runner.framework import REGISTRY, run_case

    identify = E.identify
    recorded: list[tuple[Any, dict[str, Any]]] = []

    def spy(*a: Any, **k: Any) -> dict[str, Any]:
        recorded.append((a, k))
        return identify(*a, **k)                    # the committed call; an expected error propagates unchanged

    rows = []
    for c in REGISTRY:
        recorded.clear()
        try:
            E.identify = spy                        # lab cases and identify_sweep look the name up on the module
            r = run_case(c)
        finally:
            E.identify = identify
        calls, errs = [], []
        ctx = config.use(config.load(c.config)) if c.config else contextlib.nullcontext()
        with ctx:
            for a, k in recorded:
                kw = {key: v for key, v in k.items() if key != "gate_revision"}
                try:
                    calls.append({"requested_gate_revision": k.get("gate_revision", 1),
                                  "noise_reference_supplied": k.get("noise") is not None,
                                  **check_result(CS.identify(*a, **kw), CS)})
                except Exception as exc:  # recorded, never hidden
                    errs.append(f"{type(exc).__name__}: {exc}"[:300])
        rows.append({"case_id": c.case_id, "verdict": r["verdict"], "calls": calls, "errors": errs})
    assert E.identify is identify and E.identify.__kwdefaults__["gate_revision"] == 1

    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()

    summary = summarise(rows)
    payload = {"purpose": __doc__.splitlines()[0], "status": "descriptive; not an experiment; nothing judged",
               "evaluated_with": "claim_scope.identify (gate revision 2.1, labelled aggregates)",
               "summary": summary, "rows": rows,
               "provenance": {"git_head": git("rev-parse", "HEAD"),
                              "worktree_clean": git("status", "--porcelain") == "", "python": sys.version.split()[0]}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1, default=repr) + "\n", encoding="utf-8")
    for k, v in summary.items():
        print(f"{k}: {v}")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
