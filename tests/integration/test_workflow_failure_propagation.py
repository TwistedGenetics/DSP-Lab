"""WF-01 (W-2 RC2 review, W-3 D6 review). The binding workflow's failure propagation, read from the workflow text
(PyYAML is not a pinned dependency). No run, no network.

W-2: the release smoke may continue on error only because a later step fails the job when it failed.
W-3: the configuration-equivalence and M2.1 baseline checks are independent of the regression tests: they run after an
unrelated failure of the checks step (whose own failure still fails the job, because it has no continue-on-error), and
are skipped only when the lab report they read does not exist.
"""
from __future__ import annotations

import re
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "m1-ci.yml"
INDEPENDENT = ("Configuration equivalence with pre-configuration code",
               "M1 cases identical under configuration 1.0.0",
               "M1 and M2.1 cases identical under candidate configuration 5.0.0",
               "Regression against the accepted M2.1 baseline")
W3_IF = ("${{ !cancelled() && hashFiles(format('results/m1/{0}/validate-lab.json', steps.tag.outputs.tag)) != '' }}")


def steps_of_m1(text: str) -> list[dict]:
    lines = text.splitlines()
    start = lines.index("  m1:") + 1
    end = next(i for i in range(start, len(lines)) if re.match(r"  \S", lines[i]))
    steps: list[dict] = []
    for ln in lines[start:end]:
        if ln.startswith("      - "):
            steps.append({})
            ln = "        " + ln[8:]
        m = re.match(r"        ([a-z-]+):\s*(.*)$", ln)
        if steps and m and m.group(1) not in steps[-1]:
            steps[-1][m.group(1)] = m.group(2)
        elif steps and "run" in steps[-1] and ln.startswith("          "):
            steps[-1]["run"] += "\n" + ln.strip()
    return steps


def problems(text: str) -> list[str]:
    steps, out = steps_of_m1(text), []
    names = [s.get("name", s.get("uses", "")) for s in steps]
    for want in INDEPENDENT:
        hit = [s for s in steps if s.get("name", "").startswith(want)]
        if len(hit) != 1 or hit[0].get("if") != W3_IF or hit[0].get("continue-on-error"):
            out.append(f"W-3: {want!r} must run after an unrelated failure ({W3_IF}) and must not continue on error")
    for i, s in enumerate(steps):
        if s.get("continue-on-error") == "true":
            sid = s.get("id")
            follow = [t for t in steps[i + 1:] if t.get("if") == f"always() && steps.{sid}.outcome == 'failure'"
                      and "exit 1" in t.get("run", "")]
            if not sid or not follow:
                out.append(f"W-2: {s.get('name')!r} continues on error without a later step that fails the job")
        if s.get("name", "").startswith("M1 checks") and (s.get("continue-on-error") or "always()" in s.get("if", "")):
            out.append(f"{s['name']!r} must fail the job by itself")
    if not any(n.startswith("M1 checks (macOS / Linux)") for n in names) or not any(
            n.startswith("M1 checks (Windows)") for n in names):
        out.append("checks steps missing")
    return out


def test_wf_01_failures_propagate_and_independent_checks_still_run():
    """WF-01. PASS iff the workflow has no propagation problem, and each known-defect mutation is detected: the W-3
    condition removed from one independent check, the W-2 result step removed, and continue-on-error added to the
    checks step (which would hide a failed regression)."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert problems(text) == []
    no_w3 = text.replace("        if: " + W3_IF + "\n", "", 1)
    assert any(p.startswith("W-3") for p in problems(no_w3))
    i, j = text.index("      - name: Release smoke result"), text.index("\n  compare:")
    no_w2 = text[:i] + text[j + 1:]                            # the W-2 result step (last step of the job) removed
    assert "Release smoke result" not in no_w2 and "  compare:" in no_w2
    assert any(p.startswith("W-2") for p in problems(no_w2))
    hidden = text.replace("        if: runner.os != 'Windows'\n        run: scripts/run_m1_checks.sh",
                          "        if: runner.os != 'Windows'\n        continue-on-error: true\n"
                          "        run: scripts/run_m1_checks.sh", 1)
    assert hidden != text and any("must fail the job by itself" in p for p in problems(hidden))
