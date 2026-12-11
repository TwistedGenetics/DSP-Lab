"""Independent verification of the E-T2 D-1 freeze record (round 16 CP3 direction s2; CP3_DECISIONS_R16 R3-ET2).

Written apart from the harness: hashing, section slicing and root derivation are re-implemented here from their
documented rules (M2_4_E_T2_D1_ROOT_REPLACEMENT.md s3, s7; P2 revision; registration), and git is read directly.
The harness and the E-T2 script are **not imported**, except in the optional child-process import check (V2c), which
loads ``outer_stream_guard`` first and sets the protection variable. Nothing here builds a random stream.

Needs git history back to ``edd7688`` (fetch with ``git fetch --depth=200 origin development/m2-advanced``).

Usage:  python -I scripts/m2_4/e_t2_d1_verify_freeze.py [--out FILE] [--import-check]
Exit 0 when every check passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXPECTED_FREEZE_SHA = "c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5"
FREEZE = "results/m2.4/e_t2_d1/freeze_record.json"
OLD_FREEZE = "results/m2.4/e_t2/freeze_record.json"
D1_DOC = "docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md"
P2_DOC = "docs/M2_4_E_T2_PREREGISTRATION_P2.md"
REG_DOC = "docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md"
SCRIPT = "scripts/m2_4/e_t2_p2.py"
COMMITS = {"cp1_freeze": "edd7688", "labels": "10ba87d", "roots": "917cd0e", "d1_freeze": "67b8591"}
ROOTS = {1: 909210084152639390, 2: 6826032830462266669}
RETIRED = {1: 583969405450107196, 2: 1733417345344713010}
# Names the D-1 change was allowed to touch (s1: roots, protection, authorisation, output path). Everything else in
# the script must be unchanged between the CP1 freeze and the D-1 freeze.
D1_ALLOWED = {"STAGE_LABELS", "STAGE_ROOTS", "RETIRED_LABELS", "RETIRED_ROOTS", "PROTECT_ENV", "OUT_DIR",
              "SUPERSEDED_FREEZE", "REVISION_D1", "REVISION_D1_START", "REVISION_D1_END", "revision_d1_sha256",
              "frozen_hashes", "protected_roots", "assert_drawable", "check_authorisation", "freeze", "run", "main",
              "_stage", "__doc__"}


def git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=REPO, check=True, capture_output=True, text=True).stdout


def git_bytes(*a: str) -> bytes:
    return subprocess.run(["git", *a], cwd=REPO, check=True, capture_output=True).stdout


def lf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def section(b: bytes, start: bytes, end: bytes, *, line_start: bool) -> bytes:
    """Bytes from the line beginning ``start`` up to, not including, the line beginning ``end``."""
    if line_start:
        i, j = b.index(b"\n" + start) + 1, b.index(b"\n" + end) + 1
    else:
        i, j = b.index(start), b.index(end)
    return b[i:j]


def label_root(label: str) -> int:
    return int(hashlib.sha256(label.encode("utf-8")).hexdigest()[:16], 16) % 2**63


def doc_labels(text: str) -> dict[int, str]:
    """The stage labels as written in s4 of the D-1 document (wrapped lines joined)."""
    s4 = text[text.index("## 4. "):text.index("## 5. ")]
    s4 = re.sub(r"\n\s+", " ", s4)
    return {int(m.group(1)): m.group(2) for m in re.finditer(r'Stage (\d): "([^"]+)"', s4)}


def module_parts(src: str) -> dict[str, str]:
    """Top-level names of a module mapped to a normalised AST dump (comments and layout ignored)."""
    tree = ast.parse(src)
    out = {"__doc__": ast.get_docstring(tree) or ""}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out[node.name] = ast.dump(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                for n in ast.walk(t):
                    if isinstance(n, ast.Name):
                        out[n.id] = ast.dump(node)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            out.setdefault("__imports__", "")
            out["__imports__"] += ast.dump(node)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    ap.add_argument("--import-check", action="store_true")
    a = ap.parse_args(argv)
    checks: list[dict] = []

    def check(cid: str, what: str, ok: bool, detail) -> None:
        checks.append({"id": cid, "check": what, "pass": bool(ok), "detail": detail})

    head = git("rev-parse", "HEAD").strip()
    commits = {k: git("rev-parse", f"{v}^{{commit}}").strip() for k, v in COMMITS.items()}
    status = git("status", "--porcelain", "--untracked-files=no").strip()

    # V1 raw freeze-record hash with the declared LF normalisation
    raw = (REPO / FREEZE).read_bytes()
    committed = git_bytes("show", f"HEAD:{FREEZE}")
    history = git("log", "--format=%H", "--", FREEZE).split()
    rec = json.loads(raw)
    check("V1a", "freeze record SHA-256 after CRLF->LF equals the submitted hash",
          sha(lf(raw)) == EXPECTED_FREEZE_SHA, {"lf": sha(lf(raw)), "raw": sha(raw), "contains_cr": b"\r" in raw})
    check("V1b", "working file equals the committed blob at HEAD", lf(raw) == lf(committed), {"head": head})
    check("V1c", "the record was committed once and never modified", len(history) == 1,
          {"commits_touching_record": history})
    check("V1d", "record names the D-1 freeze commit", rec["freeze_commit"] == commits["d1_freeze"],
          {"freeze_commit": rec["freeze_commit"]})
    check("V1e", "record's commit is an ancestor of HEAD",
          subprocess.run(["git", "merge-base", "--is-ancestor", rec["freeze_commit"], "HEAD"], cwd=REPO).returncode == 0,
          {})

    # V2 every frozen source hash against the intended execution tree (HEAD, and the working tree)
    bad = {}
    for path, want in rec["sources_sha256_lf"].items():
        h_work = sha(lf((REPO / path).read_bytes()))
        h_head = sha(lf(git_bytes("show", f"HEAD:{path}")))
        h_frz = sha(lf(git_bytes("show", f"{commits['d1_freeze']}:{path}")))
        if not (want == h_work == h_head == h_frz):
            bad[path] = {"record": want, "work": h_work, "head": h_head, "freeze_commit": h_frz}
    check("V2a", f"all {len(rec['sources_sha256_lf'])} frozen sources match at the freeze commit, HEAD and the working tree",
          not bad, bad or {"n": len(rec["sources_sha256_lf"])})
    tree_harness = _harness_sources((REPO / "scripts/m2_4/binding_evaluation.py").read_text(encoding="utf-8"),
                                    rec["configuration"])
    listed = set(rec["sources_sha256_lf"])
    check("V2b", "frozen source list = harness SOURCES + the E-T2 script (nothing missing, nothing extra)",
          listed == set(tree_harness) | {SCRIPT}, {"missing": sorted(set(tree_harness) | {SCRIPT} - listed),
                                                   "extra": sorted(listed - set(tree_harness) - {SCRIPT})})
    frozen_text = {
        "registration_sections_1_12_sha256_lf": sha(section(lf((REPO / REG_DOC).read_bytes()), b"## 1. Question",
                                                            b"## 13. Results", line_start=False)),
        "revision_p2_sections_1_9_sha256_lf": sha(section(lf((REPO / P2_DOC).read_bytes()), b"## 1. ", b"## 10. ",
                                                          line_start=True)),
        "revision_d1_sections_1_6_sha256_lf": sha(section(lf((REPO / D1_DOC).read_bytes()), b"## 1. ", b"## 7. ",
                                                          line_start=True)),
    }
    check("V2d", "frozen document sections (registration s1-12, P2 s1-9, D-1 s1-6) match the record",
          all(rec[k] == v for k, v in frozen_text.items()), frozen_text)
    check("V2e", "tracked tree clean apart from verification outputs", status == "",
          {"porcelain": status.splitlines()})

    # V3 deterministic derivation of both replacement roots (and of the retired ones, for consistency)
    d1_text = (REPO / D1_DOC).read_text(encoding="utf-8")
    labels = doc_labels(d1_text)
    script_src = (REPO / SCRIPT).read_text(encoding="utf-8")
    script_labels = _dict_literal(script_src, "STAGE_LABELS")
    retired_labels = _dict_literal(script_src, "RETIRED_LABELS")
    derived = {k: label_root(v) for k, v in labels.items()}
    check("V3a", "root = int(SHA-256(label)[:16 hex]) mod 2^63 reproduces both replacement roots from the s4 labels",
          derived == ROOTS and {int(k): v for k, v in rec["stage_roots"].items()} == ROOTS,
          {"labels": labels, "derived": derived, "record": rec["stage_roots"]})
    check("V3b", "the script's labels equal the document's labels", script_labels == labels, {})
    check("V3c", "the retired roots derive from the retired round-13 labels",
          {k: label_root(v) for k, v in retired_labels.items()} == RETIRED and sorted(RETIRED.values()) ==
          sorted(rec["retired_roots"]), {})
    # collision rule 3, evaluated against the label commit's tree
    hits = {}
    for k, r in ROOTS.items():
        out = subprocess.run(["git", "grep", "-l", "-F", str(r), commits["labels"]], cwd=REPO, capture_output=True,
                             text=True).stdout.split()
        if out:
            hits[k] = out
    lab_src = git("show", f"{commits['labels']}:scripts/m2_4/binding_evaluation.py")
    harness_ints = {int(x) for x in re.findall(r"\b\d{6,20}\b", lab_src)} | {
        int(x, 16) for x in re.findall(r"\b0x[0-9A-Fa-f]+\b", lab_src)}
    check("V3d", "no replacement root occurs in the label commit's tracked text or among the harness's roots",
          not hits and not (set(ROOTS.values()) & harness_ints), {"tree_hits": hits})
    check("V3e", "no collision suffix was needed (labels carry none)",
          all("(collision" not in v for v in labels.values()), {})

    # V4 labels committed before computation
    lab_doc = git("show", f"{commits['labels']}:{D1_DOC}")
    anc = lambda x, y: subprocess.run(["git", "merge-base", "--is-ancestor", x, y], cwd=REPO).returncode == 0
    root_free = all(subprocess.run(["git", "grep", "-q", "-F", str(r), commits["labels"]], cwd=REPO).returncode != 0
                    for r in ROOTS.values())
    roots_commit_has = all(str(r) in git("show", f"{commits['roots']}:{D1_DOC}") for r in ROOTS.values())
    check("V4a", "label commit precedes the roots commit, which precedes the freeze commit",
          anc(commits["labels"], commits["roots"]) and anc(commits["roots"], commits["d1_freeze"]) and
          commits["labels"] != commits["roots"], commits)
    check("V4b", "the label commit contains both labels verbatim and neither root anywhere in its tree",
          doc_labels(lab_doc) == labels and root_free, {})
    check("V4c", "the roots commit records both roots", roots_commit_has, {})

    # V5 no replacement root drawn (repository evidence)
    ever = sorted(set(git("log", "--all", "--format=", "--name-only", "--", "results/m2.4/e_t2_d1/").split()))
    on_disk = sorted(str(p.relative_to(REPO)) for p in (REPO / "results/m2.4/e_t2_d1").rglob("*") if p.is_file())
    wf = "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO / ".github/workflows").glob("*.y*ml")))
    owner = (REPO / "docs/governance/OWNER_DECISIONS.md").read_text(encoding="utf-8")
    check("V5a", "no file other than the freeze record has ever been committed under results/m2.4/e_t2_d1/",
          ever == [FREEZE] and on_disk == [FREEZE], {"ever_committed": ever, "on_disk": on_disk})
    check("V5b", "no workflow invokes the E-T2 run", "e_t2_p2" not in wf, {})
    check("V5c", "no owner decision names the freeze hash yet (the authorisation layer would refuse a run)",
          EXPECTED_FREEZE_SHA not in owner, {})

    # V6 three protection layers (static); the runtime part is the guarded pytest run recorded separately
    body = script_src[script_src.index("def _stage("):script_src.index("def check_authorisation(")]
    conftest = (REPO / "tests/conftest.py").read_text(encoding="utf-8")
    ct_roots = {int(x) for x in re.findall(r"\b\d{15,20}\b", conftest[conftest.index("PROTECTED_EXPERIMENT_ROOTS"):
                                                                       conftest.index("PROTECT_ENV =")])}
    check("V6a", "script layer: assert_drawable precedes the only stream construction in _stage; retired roots refused "
                 "in every mode; protected roots refused under pytest or the protection variable",
          body.index("assert_drawable(root, mode)") < body.index("H.streams(") and body.count("H.streams(") == 1
          and 'if r in RETIRED_ROOTS:' in script_src and '"pytest" in sys.modules' in script_src, {})
    check("V6b", "suite layer: conftest replaces SeedSequence and default_rng before test modules load, protects both "
                 "replacement and both retired roots, sets the variable for child processes",
          set(ROOTS.values()) | set(RETIRED.values()) <= ct_roots and "np.random.SeedSequence = _GuardedSeedSequence"
          in conftest and 'os.environ[PROTECT_ENV] = "1"' in conftest, {"conftest_roots": len(ct_roots)})
    auth = script_src[script_src.index("def check_authorisation("):script_src.index("def freeze(")]
    check("V6c", "authorisation layer: a run needs an OWNER-NNN row naming E-T2 and the record's LF SHA-256",
          "lf_sha256(fz) not in row[0]" in auth and '"E-T2" not in row[0]' in auth, {})

    # V7 no statistical change: frozen sections, harness sources, and every non-D-1 part of the script
    old = json.loads(git_bytes("show", f"HEAD:{OLD_FREEZE}"))
    same_src = {k: v for k, v in old["sources_sha256_lf"].items() if rec["sources_sha256_lf"].get(k) != v}
    check("V7a", "registration and P2 section hashes identical in the superseded and replacement records",
          old["registration_sections_1_12_sha256_lf"] == rec["registration_sections_1_12_sha256_lf"] and
          old["revision_p2_sections_1_9_sha256_lf"] == rec["revision_p2_sections_1_9_sha256_lf"], {})
    check("V7b", "only the E-T2 script's source hash differs between the two records",
          set(same_src) == {SCRIPT} and set(old["sources_sha256_lf"]) == set(rec["sources_sha256_lf"]) and
          old["configuration"] == rec["configuration"], {"differing": sorted(same_src)})
    a_old = module_parts(git("show", f"{commits['cp1_freeze']}:{SCRIPT}"))
    a_new = module_parts(git("show", f"{commits['d1_freeze']}:{SCRIPT}"))
    changed = sorted(k for k in set(a_old) | set(a_new) if a_old.get(k) != a_new.get(k))
    imp_old = _imported(git("show", f"{commits['cp1_freeze']}:{SCRIPT}"))
    imp_new = _imported(git("show", f"{commits['d1_freeze']}:{SCRIPT}"))
    imports_ok = not (imp_old - imp_new) and (imp_new - imp_old) <= {"os"}   # os: the protection variable (s5)
    outside = sorted(set(changed) - D1_ALLOWED - ({"__imports__"} if imports_ok else set()))
    check("V7c", "every changed top-level name of the script is a D-1 item (roots, protection, authorisation, output "
                 "path; import of os for the protection variable); sizes, alpha, bands, caps, rules, capture statistics "
                 "and decisions unchanged",
          not outside, {"changed": changed, "imports_added": sorted(imp_new - imp_old),
                        "imports_removed": sorted(imp_old - imp_new), "outside_d1_scope": outside})
    stat_names = ["N_PER_FAMILY", "ALPHA_T", "FAMILIES", "HANN_FAMILIES", "LAW_LEVELS", "STAGE1_REJECT_AT",
                  "STAGE2_REJECT_AT", "L1_BAND", "L2_BAND", "L3_BAND", "H1_BAND", "H2_BAND", "H3_MAX", "CAP_REJECT_AT",
                  "L3X_BAND", "NEAR", "capture_stats", "run_family", "integrity_ok", "stage1_rules", "family_rules",
                  "decide_stage1", "decide_final"]
    check("V7d", "named statistical constants and decision functions byte-for-byte unchanged (AST)",
          all(a_old.get(n) == a_new.get(n) and n in a_new for n in stat_names), {"names": stat_names})

    if a.import_check:
        env = dict(os.environ, DSP_LAB_PROTECT_EXPERIMENT_STREAMS="1", PYTHONPATH=f"{REPO / 'scripts/m2_4'}{os.pathsep}"
                   f"{REPO / 'src'}")
        code = ("import outer_stream_guard, importlib.util, sys, json, pathlib\n"
                f"s=importlib.util.spec_from_file_location('e_t2_p2', r'{REPO / SCRIPT}')\n"
                "m=importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
                f"r=pathlib.Path(r'{REPO}')\n"
                "fs=sorted(str(pathlib.Path(f).resolve().relative_to(r)) for f in (getattr(v,'__file__',None) for v in "
                "list(sys.modules.values())) if f and pathlib.Path(f).resolve().is_relative_to(r))\n"
                "print(json.dumps(fs))\n")
        p = subprocess.run([sys.executable, "-c", code], cwd=REPO, env=env, capture_output=True, text=True)
        loaded = json.loads(p.stdout) if p.returncode == 0 else []
        loaded = [f for f in loaded if not f.startswith("scripts/m2_4/outer_stream_guard")]
        not_frozen = sorted(f for f in loaded if f not in listed and not f.endswith("__init__.py"))
        check("V2c", "repository modules loaded by the E-T2 script (the frozen sources contain no deferred import of "
                     "repository code, so this is the closure) are all frozen, apart from package __init__ files",
              p.returncode == 0 and not not_frozen,
              {"loaded": loaded, "not_frozen": not_frozen, "stderr": p.stderr[-500:]})
        unfrozen = sorted(f for f in loaded if f not in listed)
        moved = [f for f in unfrozen if subprocess.run(["git", "diff", "--quiet", commits["cp1_freeze"], "HEAD", "--", f],
                                                       cwd=REPO).returncode != 0]
        check("V2f", "every loaded but unfrozen module (incl. package __init__) is byte-identical at the CP1 freeze, "
                     "the D-1 freeze and HEAD (mitigation for V2c; must be re-run at the execution commit)",
              p.returncode == 0 and not moved, {"unfrozen_loaded": unfrozen, "changed_since_cp1_freeze": moved})

    result = {"verification": "E-T2 D-1 freeze record, round 16 CP3 direction s2 (R3-ET2)", "head": head,
              "expected_freeze_sha256_lf": EXPECTED_FREEZE_SHA, "python": sys.version.split()[0],
              "all_pass": all(c["pass"] for c in checks), "checks": checks,
              "not_checked_here": "runtime protection (guarded pytest run, recorded with this file); a draw outside "
                                  "the repository's records cannot be excluded by inspection"}
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["id"] + " " + c["check"])
    return 0 if result["all_pass"] else 1


def _imported(src: str) -> set[str]:
    out = set()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Import):
            out |= {n.name for n in node.names}
        elif isinstance(node, ast.ImportFrom):
            out |= {f"{node.module}.{n.name}" for n in node.names}
    return out


def _harness_sources(src: str, cfg: str) -> list[str]:
    """The harness's SOURCES tuple, read from its AST; the one f-string element takes the record's configuration."""
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SOURCES" for t in node.targets):
            out = []
            for e in node.value.elts:
                if isinstance(e, ast.Constant):
                    out.append(e.value)
                else:
                    out.append("".join(v.value if isinstance(v, ast.Constant) else cfg for v in e.values))
            return out
    raise KeyError("SOURCES")


def _dict_literal(src: str, name: str) -> dict:
    tree = ast.parse(src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


if __name__ == "__main__":
    sys.exit(main())
