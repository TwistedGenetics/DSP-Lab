"""CI budget policy of the m1-core workflow (checkpoint 17 section 7): LAB-CIB-001..003.

A routine development push runs Linux x64 only and may be cancelled by a newer routine push; every binding run
(``[evidence]`` or ``[full-ci]`` in the head commit message, a manual run, a pull request, a push to main) runs the
full three-platform matrix and the cross-platform comparison and is never cancelled. The workflow's own expressions are
evaluated here for each event, so a later edit that drops a platform from binding runs, or lets a binding run be
cancelled, fails this test."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TEXT = (ROOT / ".github" / "workflows" / "m1-ci.yml").read_text(encoding="utf-8").splitlines()


def _value(section: str | None, key: str) -> str:
    """Value of ``key`` (plain or a ``>-`` folded block) in the top-level block or in job ``section``; PyYAML is not a
    pinned dependency, so this reads the few scalars the policy needs."""
    lines, i = TEXT, 0
    if section is not None:
        i = next(n for n, ln in enumerate(lines) if ln == f"  {section}:") + 1
    for n in range(i, len(lines)):
        ln = lines[n]
        if section is not None and re.match(r"  \S", ln):
            break
        m = re.match(r"(\s*)" + re.escape(key) + r":\s*(.*)$", ln)
        if not m:
            continue
        ind, val = len(m.group(1)), m.group(2)
        if val != ">-":
            return val
        out = []
        for nxt in lines[n + 1:]:
            if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= ind:
                break
            out.append(nxt.strip())
        return " ".join(x for x in out if x)
    raise KeyError(f"{section}.{key}")


WF = {"include": _value("m1", "include"), "group": _value(None, "group"),
      "cancel": _value(None, "cancel-in-progress"), "compare_if": _value("compare", "if"),
      "evidence_if": _value("evidence", "if")}
ALL = {"macos-arm64", "windows-x64", "linux-x64"}


def _eval(expr: str, ctx: dict):
    """Evaluate the subset of GitHub expression syntax used by the workflow (&&, ||, !, ==, !=, contains, fromJSON,
    startsWith, always, string literals, github.* lookups). Python's and/or return operands as GitHub's do."""
    m = re.fullmatch(r"\s*\$\{\{(.*)\}\}\s*", expr, re.S)
    body = m.group(1) if m else expr
    if "${{" in body:  # a string with embedded expressions
        return re.sub(r"\$\{\{(.*?)\}\}", lambda g: str(_eval(g.group(1), ctx)), expr)
    py = body.replace("&&", " and ").replace("||", " or ")
    py = re.sub(r"!(?!=)", " not ", py)
    py = re.sub(r"\bgithub\.([\w.]+)", lambda g: f"_g({g.group(1)!r})", py)

    def _g(path: str):
        o = ctx
        for part in path.split("."):
            o = o.get(part) if isinstance(o, dict) else None
        return o

    env = {"_g": _g, "contains": lambda a, b: b in (a or ""), "fromJSON": json.loads,
           "startsWith": lambda a, b: (a or "").startswith(b), "always": lambda: True,
           "inputs": type("Inputs", (), {"commit_evidence": ctx.get("commit_evidence", False)})}
    return eval(py, {"__builtins__": {}}, env)  # noqa: S307 - test-only evaluation of the repository's own workflow


def _ctx(event: str, ref: str = "refs/heads/development/m2-advanced", msg: str = "routine change", **kw) -> dict:
    c = {"event_name": event, "ref": ref, "run_id": "123456", "event": {}}
    if event == "push":
        c["event"]["head_commit"] = {"message": msg}
    return {**c, **kw}


SCENARIOS = [
    ("routine push", _ctx("push"), False),
    ("evidence push", _ctx("push", msg="M2.3 freeze [evidence]"), True),
    ("full-ci push", _ctx("push", msg="check all platforms [full-ci]"), True),
    ("manual run", _ctx("workflow_dispatch"), True),
    ("pull request", _ctx("pull_request", ref="refs/pull/7/merge"), True),
    ("push to main", _ctx("push", ref="refs/heads/main"), True),
]


@pytest.mark.parametrize("name,ctx,binding", SCENARIOS, ids=[s[0] for s in SCENARIOS])
def test_platform_matrix_by_event(name, ctx, binding):
    """LAB-CIB-001: binding runs use all three platforms; a routine push uses Linux x64 only."""
    include = _eval(WF["include"], {"github": None, **ctx})
    labels = {e["label"] for e in include}
    assert labels == (ALL if binding else {"linux-x64"})
    for e in include:
        assert set(e) == {"os", "label", "expect_machine"}


@pytest.mark.parametrize("name,ctx,binding", SCENARIOS, ids=[s[0] for s in SCENARIOS])
def test_comparison_and_cancellation_by_event(name, ctx, binding):
    """LAB-CIB-002: the cross-platform comparison runs exactly on binding runs; a binding run's concurrency group is
    unique to the run (never cancelled or replaced); routine pushes share one cancellable group per branch."""
    assert bool(_eval(WF["compare_if"], ctx)) is binding
    group = _eval(WF["group"], ctx)
    assert WF["cancel"] == "true"
    assert group.endswith("-123456") if binding else group.endswith("-routine")
    assert ctx["ref"] in group


def test_evidence_commit_only_from_full_binding_runs():
    """LAB-CIB-003: the evidence job's trigger is unchanged and implies a binding run, so evidence always has all three
    platforms and a comparison."""
    ev = WF["evidence_if"]
    for name, ctx, binding in SCENARIOS:
        for commit_evidence in (False, True):
            c = {**ctx, "commit_evidence": commit_evidence}
            if _eval(ev, c):
                assert binding, name
    assert _eval(ev, _ctx("push", msg="x [evidence]"))
    assert not _eval(ev, _ctx("push", msg="x [full-ci]"))
