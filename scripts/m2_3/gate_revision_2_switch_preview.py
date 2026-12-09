"""M2.3 gate revision 2: what the switch-over would change in the existing Stage C, D and E lab cases.

NOT an experiment and not evidence of acceptance: no random number of its own, no acceptance rule, nothing judged.
It runs every LAB-ALIAS, LAB-OSC and LAB-NLA case twice in this process: as committed (gate revision 1), and with the
entry point's keyword default set to 2 IN MEMORY ONLY (``identify.__kwdefaults__``; no file is changed and the
default is restored). It lists the cases whose verdict changes and, for each, the lines whose gated status changes
with the gate conditions that revision 2 adds. The lab cases use their own committed fixture roots.

Run: OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python \
     scripts/m2_3/gate_revision_2_switch_preview.py [--revision 3]
Output: results/research/m2_3/gate_revision_2_switch_preview.json (refuses to overwrite). With ``--revision 3``
(gate revision 2.1, docs/M2_3_GATE_REVISION_2_CORRECTION.md) the preview is made for that revision and written to
gate_revision_2_1_switch_preview.json; without the option the script does what it did before (revision 2).
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

from dsp_lab.runner import aliasing_entry as E  # noqa: E402
from dsp_lab.runner import cases_m2_3_stage_c, cases_m2_3_stage_d, cases_m2_3_stage_e  # noqa: E402,F401
from dsp_lab.runner.framework import REGISTRY, run_case  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "research" / "m2_3" / "gate_revision_2_switch_preview.json"
PREFIXES = ("LAB-ALIAS-", "LAB-OSC-", "LAB-NLA-")
REVISION = 2
if "--revision" in sys.argv[1:]:
    REVISION = int(sys.argv[sys.argv.index("--revision") + 1])
    if REVISION not in (2, 3):
        raise SystemExit("--revision must be 2 or 3 (3 is gate revision 2.1)")
if REVISION == 3:
    OUT = OUT.with_name("gate_revision_2_1_switch_preview.json")


def main() -> None:
    if OUT.exists():
        raise SystemExit("result exists: results are never overwritten")
    cases = [c for c in REGISTRY if c.case_id.startswith(PREFIXES)]
    before = {c.case_id: run_case(c)["verdict"] for c in cases}
    identify = E.identify
    changed: list[dict[str, Any]] = []

    def spy(*a: Any, **k: Any) -> dict[str, Any]:
        k2 = dict(k)
        k2.pop("gate_revision", None)
        r1, r2 = identify(*a, **k2, gate_revision=1), identify(*a, **k2, gate_revision=REVISION)
        for l1, l2 in zip(r1["lines"], r2["lines"]):
            if l1["status"] != l2["status"]:
                changed.append({"observed_hz": l1["observed_hz"], "role": l1["role"],
                                "origins": [c["origin"] for c in l1["contributions"]],
                                "status_revision_1": l1["status"], "status_revision_2": l2["status"],
                                "conditions_added": [c for c in l2["claims"]["conditions"]
                                                     if c not in l1["claims"]["conditions"]],
                                "non_detection_revision_2": l2["claims"]["non_detection"]["status"]})
        return r2

    rows = []
    for mod, names in ((E, ("identify", "identify_sweep")),):
        old = {n: dict(getattr(mod, n).__kwdefaults__) for n in names}
    try:
        E.identify.__kwdefaults__["gate_revision"] = REVISION
        E.identify_sweep.__kwdefaults__["gate_revision"] = REVISION
        E.identify = spy                                       # the lab cases call E.identify by attribute
        for c in cases:
            changed.clear()
            r = run_case(c)
            failing = [{"metric": k["metric"], "reason": str(k["reason"])[:400]} for k in r["checks"]
                       if k["verdict"] != "PASS"]
            rows.append({"case_id": c.case_id, "verdict_revision_1": before[c.case_id],
                         "verdict_with_revision_2_default": r["verdict"], "error": r.get("error"),
                         "failing_checks": failing, "lines_with_changed_status": list(changed)})
    finally:
        E.identify = identify
        for n, kw in old.items():
            getattr(E, n).__kwdefaults__.clear()
            getattr(E, n).__kwdefaults__.update(kw)
    assert E.identify.__kwdefaults__["gate_revision"] == 1 and E.identify_sweep.__kwdefaults__["gate_revision"] == 1
    diff = [r for r in rows if r["verdict_revision_1"] != r["verdict_with_revision_2_default"]]
    for r in rows:
        mark = "" if r not in diff else "  <-- changes"
        print(f"{r['case_id']}: {r['verdict_revision_1']} -> {r['verdict_with_revision_2_default']}; "
              f"{len(r['lines_with_changed_status'])} line statuses change{mark}")
        for f in r["failing_checks"]:
            print(f"    {f['metric']}: {f['reason'][:160]}")

    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()
    payload = {"purpose": __doc__.splitlines()[0], "status": "descriptive; not an experiment; nothing judged",
               **({} if REVISION == 2 else {"previewed_gate_revision": REVISION, "label": "2.1"}),
               "cases": len(rows), "cases_whose_verdict_changes": [r["case_id"] for r in diff], "rows": rows,
               "provenance": {"git_head": git("rev-parse", "HEAD"), "worktree_clean": git("status", "--porcelain") == "",
                              "python": sys.version.split()[0]}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=1, default=repr) + "\n", encoding="utf-8")
    print(f"{len(diff)} of {len(rows)} case verdicts change; wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
