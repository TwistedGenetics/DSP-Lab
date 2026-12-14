"""Transitive dependency-closure audit of the E-T2 script (round 17 direction s2, F-R16-8 option B).

Two independent views of what an E-T2 run executes or reads inside the repository:

* **static**: an AST walk from ``scripts/m2_4/e_t2_p2.py`` over every import statement at any depth (module level and
  inside functions), ``importlib`` loads by literal file name, and every parent package ``__init__``, to a fixed
  point. Non-literal dynamic imports are listed for manual review. Nothing is imported.
* **runtime**: a child process with ``outer_stream_guard`` loaded first and ``DSP_LAB_PROTECT_EXPERIMENT_STREAMS`` set,
  and an audit hook (``sys.addaudithook``) recording every file opened, directory listed and process started, while
  it exercises the script's code paths without a protected stream: ``frozen_hashes()``, ``freeze()`` into a temporary
  directory, the registered run up to its authorisation refusal (OWNER-031 names no freeze hash), and a rehearsal on
  the existing throwaway test label with n = 2 per family and stage (the M24-ET2P2-04 configuration), sent into stage 2
  for coverage. The git state is stubbed as clean so nothing in the working tree has to change. A positive control
  shows the outer guard is live (a canary root is refused and logged).

Every repository file found is classified; the audit passes iff none is unclassified, every execution-relevant file is
covered by the freeze manifest (``frozen_hashes()['sources_sha256_lf']``) and the outer guard logged no attempt.

Usage:  python scripts/m2_4/e_t2_closure_audit.py [--out FILE]
Exit 0 when the audit passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = "scripts/m2_4/e_t2_p2.py"
SRC = REPO / "src"
# Read by the run but deliberately not frozen whole (each with the reason).
SECTION_FROZEN = {   # hashed by section inside the freeze record
    "docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md": "registration sections 1-12 (also checked against a constant)",
    "docs/M2_4_E_T2_PREREGISTRATION_P2.md": "P2 revision sections 1-9",
    "docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md": "D-1 sections 1-6",
}
AUTHORISATION_INPUT = {
    "docs/governance/OWNER_DECISIONS.md": "the owner's decision is added after the freeze; it must name the freeze hash",
}
FREEZE_RECORDS_PREFIXES = ("results/m2.4/e_t2_d1/freeze_record", "results/m2.4/e_t2/freeze_record")
AUDIT_TOOLING = {"scripts/m2_4/e_t2_closure_audit.py", "scripts/m2_4/outer_stream_guard.py"}


# ------------------------------------------------------------------------------------------------ static closure
def _module_file(mod: str) -> Path | None:
    p = SRC.joinpath(*mod.split("."))
    if (p / "__init__.py").is_file():
        return p / "__init__.py"
    if p.with_suffix(".py").is_file():
        return p.with_suffix(".py")
    return None


def _package_inits(mod: str) -> list[Path]:
    parts, out = mod.split("."), []
    for i in range(1, len(parts) + 1):
        f = SRC.joinpath(*parts[:i], "__init__.py")
        if f.is_file():
            out.append(f)
    return out


def _resolve_relative(file: Path, level: int, module: str | None) -> str | None:
    try:
        pkg = file.resolve().relative_to(SRC.resolve()).parent.parts
    except ValueError:
        return None
    base = pkg[:len(pkg) - (level - 1)] if level > 1 else pkg
    return ".".join([*base, *(module.split(".") if module else [])])


def static_closure() -> dict:
    todo, seen, dynamic = [REPO / SCRIPT], {}, []
    while todo:
        f = todo.pop()
        rel = f.resolve().relative_to(REPO.resolve()).as_posix()        # POSIX separators on Windows too (F-V1-12)
        if rel in seen:
            continue
        seen[rel] = []
        tree = ast.parse(f.read_text(encoding="utf-8"))
        found: list[Path] = []
        for node in ast.walk(tree):
            mods: list[str] = []
            if isinstance(node, ast.Import):
                mods = [n.name for n in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = _resolve_relative(f, node.level, node.module) if node.level else node.module
                if base:
                    mods = [base] + [f"{base}.{n.name}" for n in node.names]
            elif isinstance(node, ast.Call):
                name = ast.unparse(node.func)
                if name.endswith("spec_from_file_location"):
                    lits = [c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, str)
                            and c.value.endswith(".py")]
                    found += [f.parent / x for x in lits if (f.parent / x).is_file()]
                    if not lits:
                        dynamic.append({"file": rel, "line": node.lineno, "call": ast.unparse(node)[:200]})
                elif name in ("importlib.import_module", "import_module", "__import__"):
                    arg = node.args[0] if node.args else None
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        mods = [arg.value]
                    else:
                        dynamic.append({"file": rel, "line": node.lineno, "call": ast.unparse(node)[:200]})
            for m in mods:
                if m.split(".")[0] != "dsp_lab":
                    continue
                mf = _module_file(m)
                if mf:
                    found.append(mf)
                found += _package_inits(m)
        for x in found:
            seen[rel].append(x.resolve().relative_to(REPO.resolve()).as_posix())
            todo.append(x)
    return {"files": sorted(seen), "edges": {k: sorted(set(v)) for k, v in sorted(seen.items())},
            "unresolved_dynamic_imports": dynamic}


# ----------------------------------------------------------------------------------------------- runtime closure
CHILD = r'''
import sys, os, json, pathlib, tempfile, importlib.util
REPO = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(sys.argv[2])
sys.path[:0] = [str(REPO / "scripts" / "m2_4"), str(REPO / "src")]
import outer_stream_guard                                    # first: before NumPy is used by anything else
events = {"open": set(), "listdir": set(), "subprocess": []}
PATHS = (str, bytes, os.PathLike)
def hook(ev, args):
    if ev == "open" and args and isinstance(args[0], PATHS):
        events["open"].add(os.fsdecode(args[0]))
    elif ev in ("os.listdir", "os.scandir") and args:
        events["listdir"].add(os.fsdecode(args[0]) if isinstance(args[0], PATHS) else ".")
    elif ev == "subprocess.Popen":
        events["subprocess"].append([os.fsdecode(a) for a in (args[1] or []) if isinstance(a, PATHS)])
sys.addaudithook(hook)
spec = importlib.util.spec_from_file_location("m2_4_e_t2_p2", REPO / "scripts/m2_4/e_t2_p2.py")
P = importlib.util.module_from_spec(spec); sys.modules[spec.name] = P; spec.loader.exec_module(P)
head = __import__("subprocess").run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
clean = lambda: {"commit": head, "clean": True}
steps = {}
fh = P.frozen_hashes(); steps["frozen_hashes"] = sorted(fh["sources_sha256_lf"])
with tempfile.TemporaryDirectory() as t:
    P.freeze(out_dir=pathlib.Path(t) / "fz", git=clean); steps["freeze_to_tmp"] = "written"
    try:
        P.run(mode="run", authorisation="OWNER-031", git=clean)
        steps["run_refused"] = None
    except P.H.Refusal as r:
        steps["run_refused"] = r.code
    real_decide = P.decide_stage1                    # coverage only: send the throwaway rehearsal into stage 2
    P.decide_stage1 = lambda s1: {**real_decide(s1), "continue": True}
    res = P.run(mode="rehearsal", out_dir=pathlib.Path(t) / "r", label=P.TEST_LABEL, n1=2, n2=2, git=clean)
    P.decide_stage1 = real_decide
    steps["rehearsal_outcome"] = res["decision"]["outcome"][:40]
    steps["rehearsal_stage_2_ran"] = res["stage_2"] is not None
    tmp = str(pathlib.Path(t).resolve())
mods = sorted({getattr(m, "__file__", None) for m in list(sys.modules.values())} - {None})
OUT.write_text(json.dumps({"steps": steps, "tmp": tmp, "modules": mods, "open": sorted(events["open"]),
                           "listdir": sorted(events["listdir"]), "subprocess": events["subprocess"]}), encoding="utf-8")
'''


def runtime_closure() -> dict:
    with tempfile.TemporaryDirectory() as t:
        log, out = Path(t) / "guard.log", Path(t) / "child.json"
        env = dict(os.environ, DSP_LAB_PROTECT_EXPERIMENT_STREAMS="1", DSP_LAB_OUTER_GUARD_LOG=str(log),
                   OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTHONPATH", None)
        p = subprocess.run([sys.executable, "-B", "-c", CHILD, str(REPO), str(out)], cwd=REPO, env=env,
                           capture_output=True, text=True)
        data = json.loads(out.read_text(encoding="utf-8")) if p.returncode == 0 and out.exists() else {}
        guard = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    data.update({"returncode": p.returncode, "stderr_tail": p.stderr[-1500:], "outer_guard_events": guard,
                 "canary_events": _canary()})
    return data


CANARY_ROOT = 1511315349492644234     # the throwaway E-T2 test root, never evidence; treated as protected here only


def _canary() -> int:
    """Positive control: with the canary set, building a stream from it must be refused and logged once."""
    with tempfile.TemporaryDirectory() as t:
        log = Path(t) / "canary.log"
        env = dict(os.environ, DSP_LAB_OUTER_GUARD_LOG=str(log), DSP_LAB_OUTER_GUARD_CANARY=str(CANARY_ROOT))
        code = (f"import sys; sys.path.insert(0, {str(REPO / 'scripts' / 'm2_4')!r}); import outer_stream_guard\n"
                "import numpy as np\n"
                f"try:\n np.random.SeedSequence({CANARY_ROOT}); sys.exit(3)\nexcept outer_stream_guard.OuterGuardRefusal:"
                "\n sys.exit(0)\n")
        p = subprocess.run([sys.executable, "-B", "-c", code], env=env, capture_output=True, text=True)
        n = len(log.read_text(encoding="utf-8").splitlines()) if log.exists() else 0
    return n if p.returncode == 0 else -1


def _repo_rel(path: str, tmp: str | None) -> str | None:
    q = Path(path)
    q = (REPO / q) if not q.is_absolute() else q
    try:
        q = q.resolve()
    except OSError:
        return None
    if tmp and str(q).startswith(tmp):
        return None
    try:
        rel = q.relative_to(REPO.resolve())
    except ValueError:
        return None
    if rel.parts and rel.parts[0] == ".git":
        return None
    if "__pycache__" in rel.parts:                        # compiled cache of a source: count the source
        rel = rel.parent.parent / (rel.name.split(".")[0] + ".py")
    return rel.as_posix()                                 # POSIX separators on Windows too (F-V1-12)


def split_touched(touched, tracked) -> tuple[list[str], list[str], list[str]]:
    """(tracked repository files, third-party files of a virtual environment inside the checkout, other untracked
    files). The last group is a shadowing risk the freeze cannot see and fails the audit."""
    env = sorted(r for r in touched if r not in tracked and "site-packages" in Path(r).parts)
    other = sorted(r for r in touched if r not in tracked and r not in env)
    return sorted(r for r in touched if r in tracked), env, other


def classify(files, frozen) -> tuple[dict[str, str], list[str]]:
    """Each repository file the run touches, against a freeze manifest; returns (classification, files not frozen)."""
    classified, not_frozen = {}, []
    for f in sorted(files):
        if f in AUDIT_TOOLING:
            c = "audit tooling (not part of a run)"
        elif f in frozen:
            c = "frozen (whole file, LF SHA-256)"
        elif f in SECTION_FROZEN:
            c = "frozen by section: " + SECTION_FROZEN[f]
        elif f in AUTHORISATION_INPUT:
            c = "authorisation input: " + AUTHORISATION_INPUT[f]
        elif f.startswith(FREEZE_RECORDS_PREFIXES):
            c = "freeze record (the run compares against it; superseded records are kept byte-identical)"
        else:
            c = "NOT FROZEN"
            not_frozen.append(f)
        classified[f] = c
    return classified, not_frozen


def audit() -> dict:
    """The full audit as a record (no file written)."""
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    st = static_closure()
    rt = runtime_closure()
    tmp = rt.get("tmp")
    tracked = set(subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True).stdout
                  .split("\0")) - {""}
    touched = sorted({r for r in (_repo_rel(x, tmp) for x in rt.get("open", []) + rt.get("modules", []))
                      if r and (REPO / r).is_file()})
    # A virtual environment inside the checkout (CI's .venv) holds third-party packages, not repository files: they
    # are environment, recorded below. Any other untracked file under the checkout that the run touches is a
    # shadowing risk the freeze cannot see, and fails the audit.
    runtime_files, environment, unclassified = split_touched(touched, tracked)
    frozen = set(rt.get("steps", {}).get("frozen_hashes", []))
    union = sorted(set(st["files"]) | set(runtime_files))
    classified, not_frozen = classify(union, frozen)
    third_party = sorted({Path(m).parts[Path(m).parts.index("site-packages") + 1]
                          for m in rt.get("modules", []) if "site-packages" in Path(m).parts})
    listdirs = sorted({r for r in (_repo_rel(x, tmp) for x in rt.get("listdir", [])) if r is not None})
    checks = {
        "child_completed": rt.get("returncode") == 0,
        "run_refused_before_any_stream": rt.get("steps", {}).get("run_refused") == "NOT_AUTHORISED",
        "rehearsal_covered_both_stages": bool(rt.get("steps", {}).get("rehearsal_stage_2_ran")),
        "static_closure_within_runtime_view": set(st["files"]) <= set(runtime_files) | AUDIT_TOOLING,
        "no_unresolved_dynamic_import": not st["unresolved_dynamic_imports"],
        "every_repository_file_frozen_or_classified": not not_frozen and not unclassified,
        "outer_guard_no_events": not rt.get("outer_guard_events"),
        "outer_guard_live_canary_refused_and_logged": rt.get("canary_events") == 1,
    }
    return {"audit": "E-T2 transitive dependency closure (round 17 direction s2, F-R16-8 option B)", "head": head,
            "python": sys.version.split()[0], "all_pass": all(checks.values()), "checks": checks,
            "frozen_sources": sorted(frozen), "classification": classified, "not_frozen": not_frozen,
            "untracked_touched": unclassified, "environment_files_inside_checkout": len(environment),
            "touched_files": union,
            "static": st, "runtime": {"steps": rt.get("steps"), "repository_files": runtime_files,
                                      "repository_directories_listed": listdirs,
                                      "subprocesses": rt.get("subprocess"),
                                      "third_party_packages_loaded": third_party,
                                      "outer_guard_events": rt.get("outer_guard_events"),
                                      "canary_events_logged": rt.get("canary_events"),
                                      "returncode": rt.get("returncode"), "stderr_tail": rt.get("stderr_tail")},
            "outside_the_repository": "Python, NumPy and SciPy are recorded in environment_at_freeze and in every "
                                      "run header; they are not hashed by the freeze (unchanged design)."}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    result = audit()
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    for k, v in result["checks"].items():
        print(("PASS " if v else "FAIL ") + k)
    for f, c in result["classification"].items():
        print(f"  {c[:60]:60s} {f}")
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
