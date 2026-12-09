"""M2.3 review preparation (round 12): census of conditional line claims in the lab cases under gate revision 2.1.

NOT an experiment and not evidence of acceptance: no random number of its own, no acceptance rule, nothing judged.
It answers the item left unmeasured in docs/M2_3_GATE_SCOPE_REVIEW.md (section 5, argument 3; open item 6): how many
of the registered lab cases carry line claims that are conditional on white noise under gate revision 2.1, and how
many aggregates contain such a line (and would therefore be relabelled if white-noise-conditional claims were moved
to labelled conditional aggregates).

READ-ONLY. Every registered case is run once as committed (gate revision 1, its own fixture roots). The only gated
entry point, ``aliasing_entry.identify``, is wrapped IN MEMORY ONLY: the wrapper returns the committed call's result
unchanged to the case and, beside it, evaluates the same arguments with ``gate_revision=3`` (revision 2.1) and
records the claims. No file, default, configuration or lab case is changed; the wrapper is removed afterwards.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python \
     scripts/review/m2_3_conditional_claim_census.py
Output: results/research/m2_3/conditional_claim_census_r12.json (refuses to overwrite).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "research" / "m2_3" / "conditional_claim_census_r12.json"
WHITE = "NOISE_MODEL_UNVERIFIED"
UNMODELLED = ("LEAKAGE_NOT_BOUNDED", "NEIGHBOUR_CHECK_NOT_ASSESSED")
CLAIMS = ("presence", "amplitude_interval", "phase_interval", "non_detection")
AGGREGATE_OF_ROLE = {"alias": "identified_alias_power", "intended": "intended_power",
                     "image": "identified_image_power"}


def census_of_result(res: dict[str, Any]) -> dict[str, Any]:
    """Counts for one revision-2.1 result of ``aliasing_entry.identify`` (pure; reads the record only).

    A line "carries a white-noise-conditional claim" when its claim record lists NOISE_MODEL_UNVERIFIED and at least
    one of its four claims has status ``conditional``. A line is "counted" in the aggregate of its role when it has
    contributions of exactly one role (alias, intended, image) and the entry point did not list it as excluded.
    """
    if res.get("gate", {}).get("revision") != 3:
        raise ValueError("a gate revision 2.1 record (code revision 3) is required")
    agg = res["aggregates"]
    excluded = {e["observed_hz"] for e in agg["excluded_lines"]} | {e["observed_hz"]
                                                                    for e in agg["excluded_image_lines"]}
    listed_r2 = [e["observed_hz"] for e in agg["excluded_lines"] + agg["excluded_image_lines"]
                 if "conditional on no unmodelled component" in e["why"]]
    lines = white = white_counted = unmodelled = 0
    counted_by_aggregate = {a: 0 for a in AGGREGATE_OF_ROLE.values()}
    white_by_aggregate = {a: 0 for a in AGGREGATE_OF_ROLE.values()}
    for ln in res["lines"]:
        lines += 1
        cl = ln["claims"]
        conditional = any(cl[k]["status"] == "conditional" for k in CLAIMS)
        is_white = conditional and WHITE in cl["conditions"]
        white += is_white
        unmodelled += conditional and any(c in cl["conditions"] for c in UNMODELLED)
        roles = {c["role"] for c in ln["contributions"]}
        if len(roles) == 1 and next(iter(roles)) in AGGREGATE_OF_ROLE and ln["observed_hz"] not in excluded:
            a = AGGREGATE_OF_ROLE[next(iter(roles))]
            counted_by_aggregate[a] += 1
            if is_white:
                white_counted += 1
                white_by_aggregate[a] += 1
    return {"weighting": res["gate_revision_2_1"]["scope"]["weighting"], "n": res["n"], "lines": lines,
            "gate_conditions": sorted({c["code"] for c in res["gate_conditions"]}),
            "lines_with_white_noise_conditional_claim": int(white),
            "lines_conditional_on_no_unmodelled_component": int(unmodelled),
            "lines_listed_not_counted_by_rule_r2": len(listed_r2),
            "counted_lines_by_aggregate": counted_by_aggregate,
            "white_noise_conditional_counted_lines_by_aggregate": white_by_aggregate,
            "aggregates_containing_a_white_noise_conditional_line": sorted(a for a, k in white_by_aggregate.items()
                                                                          if k),
            "white_noise_conditional_lines_counted": int(white_counted)}


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Totals over the per-case rows (pure)."""
    gated = [r for r in rows if r["gated_calls"]]
    carrying = [r for r in gated if any(c["lines_with_white_noise_conditional_claim"] for c in r["calls"])]
    relabel = [r for r in gated if any(c["aggregates_containing_a_white_noise_conditional_line"] for c in r["calls"])]
    r2 = [r for r in gated if any(c["lines_listed_not_counted_by_rule_r2"] for c in r["calls"])]
    calls = [c for r in gated for c in r["calls"]]
    return {"cases": len(rows), "cases_all_pass_as_committed": all(r["verdict"] == "PASS" for r in rows),
            "cases_calling_the_gated_entry_point": [r["case_id"] for r in gated],
            "gated_calls": len(calls),
            "cases_with_white_noise_conditional_claims": [r["case_id"] for r in carrying],
            "calls_with_white_noise_conditional_claims": sum(1 for c in calls
                                                             if c["lines_with_white_noise_conditional_claim"]),
            "lines_with_white_noise_conditional_claim": sum(c["lines_with_white_noise_conditional_claim"]
                                                            for c in calls),
            "cases_with_an_aggregate_that_would_be_relabelled": [r["case_id"] for r in relabel],
            "aggregates_that_would_be_relabelled": sum(len(c["aggregates_containing_a_white_noise_conditional_line"])
                                                       for c in calls),
            "aggregates_that_would_be_relabelled_by_name": {
                a: sum(1 for c in calls if a in c["aggregates_containing_a_white_noise_conditional_line"])
                for a in AGGREGATE_OF_ROLE.values()},
            "white_noise_conditional_lines_counted_in_an_aggregate": sum(c["white_noise_conditional_lines_counted"]
                                                                         for c in calls),
            "cases_with_lines_listed_not_counted_by_rule_r2": [r["case_id"] for r in r2],
            "lines_listed_not_counted_by_rule_r2": sum(c["lines_listed_not_counted_by_rule_r2"] for c in calls),
            "calls_whose_revision_2_1_evaluation_raised": sum(len(r["revision_2_1_errors"]) for r in rows)}


def main() -> None:
    if OUT.exists():
        raise SystemExit("result exists: results are never overwritten")
    from dsp_lab.runner import aliasing_entry as E
    from dsp_lab.runner import cases_m2_1_ca  # noqa: F401  (registers every lab case, as the CLI does)
    from dsp_lab.runner.framework import REGISTRY, run_case

    identify = E.identify
    calls: list[dict[str, Any]] = []
    errs: list[str] = []

    def spy(*a: Any, **k: Any) -> dict[str, Any]:
        res = identify(*a, **k)                     # the committed call; an expected error propagates unchanged
        k3 = {**k, "gate_revision": 3}
        try:
            calls.append({"requested_gate_revision": k.get("gate_revision", 1),
                          "noise_reference_supplied": k.get("noise") is not None,
                          **census_of_result(identify(*a, **k3))})
        except Exception as exc:  # recorded, never hidden
            errs.append(f"{type(exc).__name__}: {exc}"[:300])
        return res

    rows = []
    try:
        E.identify = spy                            # lab cases and identify_sweep look the name up on the module
        for c in REGISTRY:
            calls.clear()
            errs.clear()
            r = run_case(c)
            rows.append({"case_id": c.case_id, "verdict": r["verdict"], "gated_calls": len(calls) + len(errs),
                         "calls": list(calls), "revision_2_1_errors": list(errs)})
    finally:
        E.identify = identify
    assert E.identify is identify and E.identify.__kwdefaults__["gate_revision"] == 1

    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()

    summary = summarise(rows)
    payload = {"purpose": __doc__.splitlines()[0], "status": "descriptive; not an experiment; nothing judged",
               "gate_revision_examined": 3, "label": "2.1", "definitions": census_of_result.__doc__,
               "summary": summary, "rows": rows,
               "provenance": {"git_head": git("rev-parse", "HEAD"),
                              "worktree_clean": git("status", "--porcelain") == "",
                              "python": sys.version.split()[0]}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1, default=repr) + "\n", encoding="utf-8")
    for k, v in summary.items():
        print(f"{k}: {v if not isinstance(v, list) else f'{len(v)} {v}'}")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
