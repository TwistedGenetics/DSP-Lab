"""Implementer-side verification of the E-T2 freeze record after F-R16-8 option B (round 17 direction s2, R4-ET2).

Evidence for the reviewer's independent verification; not that verification, not an authorisation, and E-T2 is not
run. Like the D-1 verifier (``e_t2_d1_verify_freeze.py``, whose independent helpers it reuses), hashing, section
slicing and the root rule are re-implemented from their documented definitions and git is read directly. The harness
and the E-T2 script are **not imported**, except in the child-process checks (F2c import closure; F2d the closure
audit), which load ``outer_stream_guard`` first and set the protection variable. Nothing here builds a random stream
from a registered, reserved or retired root.

Needs git history back to ``edd7688`` (``git fetch --depth=200 origin development/m2-advanced``).

Usage:  python scripts/m2_4/e_t2_f8_verify_freeze.py [--out FILE]
Exit 0 when every check passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load("e_t2_d1_verify_freeze")          # independent helpers only (git, lf, sha, section, label_root, AST)

EXPECTED_FREEZE_SHA = "b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d"
FREEZE = "results/m2.4/e_t2_d1/freeze_record_f_r16_8.json"
SUPERSEDED = {"results/m2.4/e_t2/freeze_record.json":
              "49b52d08d827dc98ff214cd85eee472352433c41aa421795a1d6be63f4f367d6",
              "results/m2.4/e_t2_d1/freeze_record.json":
              "c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5"}
D1_FREEZE = "results/m2.4/e_t2_d1/freeze_record.json"
COMMITS = {**V.COMMITS, "f8_freeze": "4d63efd"}
ADDED = ("src/dsp_lab/__init__.py", "src/dsp_lab/analysis/__init__.py", "src/dsp_lab/reference/__init__.py",
         "src/dsp_lab/signals/__init__.py", "src/dsp_lab/analysis/validation.py", "src/dsp_lab/config.py",
         "src/dsp_lab/errors.py", "src/dsp_lab/configs/index.json", "src/dsp_lab/configs/approvals.json")
# Names the option B change was allowed to touch: the manifest, the record's file name, the superseded record and the
# freeze function that lists it, and the docstring. Everything else in the script must be unchanged since D-1.
F8_ALLOWED = {"EXTRA_SOURCES", "FREEZE_FILE", "SUPERSEDED_D1_FREEZE", "freeze", "__doc__"}
STAT_NAMES = ["N_PER_FAMILY", "ALPHA_T", "FAMILIES", "HANN_FAMILIES", "LAW_LEVELS", "STAGE1_REJECT_AT",
              "STAGE2_REJECT_AT", "L1_BAND", "L2_BAND", "L3_BAND", "H1_BAND", "H2_BAND", "H3_MAX", "CAP_REJECT_AT",
              "L3X_BAND", "NEAR", "capture_stats", "run_family", "integrity_ok", "stage1_rules", "family_rules",
              "decide_stage1", "decide_final", "STAGE_LABELS", "STAGE_ROOTS", "RETIRED_LABELS", "RETIRED_ROOTS",
              "_stage", "run", "assert_drawable", "protected_roots", "check_authorisation", "frozen_hashes"]


def _tuple_literal(src: str, name: str) -> tuple:
    return tuple(V._dict_literal(src, name))       # literal_eval of the module-level assignment


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    checks: list[dict] = []
    git, git_bytes, lf, sha = V.git, V.git_bytes, V.lf, V.sha

    def check(cid: str, what: str, ok: bool, detail) -> None:
        checks.append({"id": cid, "check": what, "pass": bool(ok), "detail": detail})

    anc = lambda x, y: subprocess.run(["git", "merge-base", "--is-ancestor", x, y], cwd=REPO).returncode == 0  # noqa
    head = git("rev-parse", "HEAD").strip()
    commits = {k: git("rev-parse", f"{v}^{{commit}}").strip() for k, v in COMMITS.items()}
    status = git("status", "--porcelain", "--untracked-files=no").strip()

    # F1 the record and its hash
    raw = (REPO / FREEZE).read_bytes()
    rec = json.loads(raw)
    history = git("log", "--format=%H", "--", FREEZE).split()
    check("F1a", "freeze record SHA-256 after CRLF->LF equals the submitted hash",
          sha(lf(raw)) == EXPECTED_FREEZE_SHA, {"lf": sha(lf(raw)), "raw": sha(raw), "contains_cr": b"\r" in raw})
    check("F1b", "working file equals the committed blob at HEAD", lf(raw) == lf(git_bytes("show", f"HEAD:{FREEZE}")),
          {"head": head})
    check("F1c", "the record was committed once and never modified", len(history) == 1, {"commits": history})
    check("F1d", "the record names the option B code commit as its freeze commit",
          rec["freeze_commit"] == commits["f8_freeze"], {"freeze_commit": rec["freeze_commit"]})
    check("F1e", "freeze commit descends from the D-1 freeze and is an ancestor of HEAD",
          anc(commits["d1_freeze"], rec["freeze_commit"]) and anc(rec["freeze_commit"], "HEAD"), {})

    # F2 every frozen file against the intended execution tree; coverage of what the run executes
    bad = {}
    for path, want in rec["sources_sha256_lf"].items():
        h = {"work": sha(lf((REPO / path).read_bytes())), "head": sha(lf(git_bytes("show", f"HEAD:{path}"))),
             "freeze_commit": sha(lf(git_bytes("show", f"{commits['f8_freeze']}:{path}")))}
        if len({want, *h.values()}) != 1:
            bad[path] = {"record": want, **h}
    check("F2a", f"all {len(rec['sources_sha256_lf'])} frozen files match at the freeze commit, HEAD and the working tree",
          not bad, bad or {"n": len(rec["sources_sha256_lf"])})
    script_at_freeze = git("show", f"{commits['f8_freeze']}:{V.SCRIPT}")
    harness = V._harness_sources(git("show", f"{commits['f8_freeze']}:scripts/m2_4/binding_evaluation.py"),
                                 rec["configuration"])
    extra = _tuple_literal(script_at_freeze, "EXTRA_SOURCES")
    listed = set(rec["sources_sha256_lf"])
    check("F2b", "manifest = harness SOURCES + EXTRA_SOURCES, and EXTRA_SOURCES = the script + the seven named files "
                 "+ the configuration index and approvals",
          listed == set(harness) | set(extra) and set(extra) == {V.SCRIPT, *ADDED} and len(extra) == len(set(extra)),
          {"missing": sorted(set(harness) | set(extra) - listed), "extra": sorted(listed - set(harness) - set(extra)),
           "extra_sources": list(extra)})
    env = dict(os.environ, DSP_LAB_PROTECT_EXPERIMENT_STREAMS="1",
               PYTHONPATH=f"{REPO / 'scripts/m2_4'}{os.pathsep}{REPO / 'src'}")
    code = ("import outer_stream_guard, importlib.util, sys, json, pathlib\n"
            f"s=importlib.util.spec_from_file_location('e_t2_p2', r'{REPO / V.SCRIPT}')\n"
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
            f"r=pathlib.Path(r'{REPO}')\n"
            "fs=sorted(str(pathlib.Path(f).resolve().relative_to(r)) for f in (getattr(v,'__file__',None) for v in "
            "list(sys.modules.values())) if f and pathlib.Path(f).resolve().is_relative_to(r))\n"
            "print(json.dumps(fs))\n")
    p = subprocess.run([sys.executable, "-B", "-c", code], cwd=REPO, env=env, capture_output=True, text=True)
    tracked = set(git("ls-files", "-z").split("\0")) - {""}
    loaded_all = [f for f in (json.loads(p.stdout) if p.returncode == 0 else [])
                  if not f.startswith("scripts/m2_4/outer_stream_guard")]
    # a virtual environment inside the checkout is environment, not repository content; anything else untracked fails
    loaded = [f for f in loaded_all if f in tracked or "site-packages" not in Path(f).parts]
    check("F2c", "every repository module loaded by importing the E-T2 script is frozen (package __init__ files "
                 "included; no exception list)", p.returncode == 0 and loaded and set(loaded) <= listed,
          {"loaded": loaded, "not_frozen": sorted(set(loaded) - listed), "stderr": p.stderr[-500:]})
    audit_mod = _load("e_t2_closure_audit")
    au = audit_mod.audit()
    check("F2d", "transitive closure audit (static imports at any depth; audited runtime pass of frozen_hashes, freeze "
                 "to a temporary directory, the run to its authorisation refusal, a two-stage throwaway rehearsal): "
                 "every repository file touched is frozen, section-frozen, the authorisation input or a freeze record",
          au["all_pass"], {"checks": au["checks"], "not_frozen": au["not_frozen"], "classification":
                           au["classification"], "third_party": au["runtime"]["third_party_packages_loaded"]})
    frozen_text = {
        "registration_sections_1_12_sha256_lf": sha(V.section(lf((REPO / V.REG_DOC).read_bytes()), b"## 1. Question",
                                                              b"## 13. Results", line_start=False)),
        "revision_p2_sections_1_9_sha256_lf": sha(V.section(lf((REPO / V.P2_DOC).read_bytes()), b"## 1. ", b"## 10. ",
                                                            line_start=True)),
        "revision_d1_sections_1_6_sha256_lf": sha(V.section(lf((REPO / V.D1_DOC).read_bytes()), b"## 1. ", b"## 7. ",
                                                            line_start=True)),
    }
    check("F2e", "frozen document sections (registration s1-12, P2 s1-9, D-1 s1-6) match the record",
          all(rec[k] == v for k, v in frozen_text.items()), frozen_text)
    check("F2f", "tracked tree clean apart from verification outputs", status == "", {"porcelain": status.splitlines()})

    # F3 roots (unchanged by option B)
    d1_text = (REPO / V.D1_DOC).read_text(encoding="utf-8")
    labels = V.doc_labels(d1_text)
    script_src = (REPO / V.SCRIPT).read_text(encoding="utf-8")
    derived = {k: V.label_root(v) for k, v in labels.items()}
    d1rec = json.loads((REPO / D1_FREEZE).read_bytes())
    check("F3a", "both replacement roots re-derive from the D-1 s4 labels and equal those of the D-1 record",
          derived == V.ROOTS and {int(k): v for k, v in rec["stage_roots"].items()} == V.ROOTS
          and rec["stage_roots"] == d1rec["stage_roots"], {"derived": derived})
    check("F3b", "the script's labels equal the document's; the retired roots derive from the round-13 labels and "
                 "equal the record's",
          V._dict_literal(script_src, "STAGE_LABELS") == labels and
          {k: V.label_root(v) for k, v in V._dict_literal(script_src, "RETIRED_LABELS").items()} == V.RETIRED and
          sorted(V.RETIRED.values()) == rec["retired_roots"] == d1rec["retired_roots"], {})

    # F4 sequence: labels before roots before the D-1 freeze before the option B freeze
    check("F4a", "label commit -> roots commit -> D-1 freeze -> option B freeze (git ancestry)",
          anc(commits["labels"], commits["roots"]) and anc(commits["roots"], commits["d1_freeze"]) and
          anc(commits["d1_freeze"], commits["f8_freeze"]) and commits["labels"] != commits["roots"], commits)
    check("F4b", "the label commit contains neither replacement root anywhere in its tree",
          all(subprocess.run(["git", "grep", "-q", "-F", str(r), commits["labels"]], cwd=REPO).returncode != 0
              for r in V.ROOTS.values()), {})

    # F5 no replacement root drawn (repository evidence)
    ever = sorted(set(git("log", "--all", "--format=", "--name-only", "--", "results/m2.4/e_t2_d1/").split()))
    on_disk = sorted(str(p.relative_to(REPO)) for p in (REPO / "results/m2.4/e_t2_d1").rglob("*") if p.is_file())
    wf = "\n".join(p.read_text(encoding="utf-8") for p in sorted((REPO / ".github/workflows").glob("*.y*ml")))
    owner = (REPO / "docs/governance/OWNER_DECISIONS.md").read_text(encoding="utf-8")
    records = sorted([D1_FREEZE, FREEZE])
    check("F5a", "nothing but the two freeze records has ever been committed under results/m2.4/e_t2_d1/ (no started, "
                 "checkpoint or result file)", ever == records and on_disk == records,
          {"ever_committed": ever, "on_disk": on_disk})
    check("F5b", "no workflow invokes the E-T2 script", "e_t2_p2" not in wf, {})
    check("F5c", "no owner decision names the new or the superseded hash (the authorisation layer refuses a run)",
          EXPECTED_FREEZE_SHA not in owner and SUPERSEDED[D1_FREEZE] not in owner, {})

    # F6 the three protection layers (static), on the script as frozen
    body = script_src[script_src.index("def _stage("):script_src.index("def check_authorisation(")]
    conftest = (REPO / "tests/conftest.py").read_text(encoding="utf-8")
    ct_roots = {int(x) for x in re.findall(r"\b\d{15,20}\b", conftest[conftest.index("PROTECTED_EXPERIMENT_ROOTS"):
                                                                       conftest.index("PROTECT_ENV =")])}
    auth = script_src[script_src.index("def check_authorisation("):script_src.index("def freeze(")]
    check("F6a", "script layer: assert_drawable precedes the only stream construction; retired roots refused in every "
                 "mode; protected roots refused under pytest or the protection variable",
          body.index("assert_drawable(root, mode)") < body.index("H.streams(") and body.count("H.streams(") == 1
          and "if r in RETIRED_ROOTS:" in script_src and '"pytest" in sys.modules' in script_src, {})
    check("F6b", "suite layer: conftest guards both replacement and both retired roots and sets the variable for "
                 "child processes",
          set(V.ROOTS.values()) | set(V.RETIRED.values()) <= ct_roots and
          "np.random.SeedSequence = _GuardedSeedSequence" in conftest and 'os.environ[PROTECT_ENV] = "1"' in conftest,
          {"conftest_roots": len(ct_roots)})
    check("F6c", "authorisation layer: a run needs an OWNER-NNN row naming E-T2 and the LF SHA-256 of the record in "
                 "FREEZE_FILE, which is the option B record",
          "lf_sha256(fz) not in row[0]" in auth and '"E-T2" not in row[0]' in auth and
          'fz = Path(OUT_DIR) / FREEZE_FILE' in auth and
          _tuple_literal(script_src, "EXTRA_SOURCES") and Path(FREEZE).name in script_src, {})

    # F7 no statistical change
    check("F7a", "registration, P2 and D-1 section hashes identical in the D-1 and option B records (and the "
                 "registration and P2 ones in the round-13 record)",
          all(rec[k] == d1rec[k] for k in frozen_text) and all(
              rec[k] == json.loads(git_bytes("show", "HEAD:results/m2.4/e_t2/freeze_record.json"))[k]
              for k in ("registration_sections_1_12_sha256_lf", "revision_p2_sections_1_9_sha256_lf")) and
          rec["configuration"] == d1rec["configuration"], {})
    shared_changed = sorted(k for k, v in d1rec["sources_sha256_lf"].items() if rec["sources_sha256_lf"].get(k) != v)
    check("F7b", "the D-1 manifest is a subset of the new one; among shared files only the E-T2 script's hash differs; "
                 "the added files are exactly the nine",
          set(d1rec["sources_sha256_lf"]) < listed and shared_changed == [V.SCRIPT] and
          listed - set(d1rec["sources_sha256_lf"]) == set(ADDED), {"shared_changed": shared_changed})
    moved = {f: [c for c in ("cp1_freeze", "d1_freeze") if sha(lf(git_bytes("show", f"{commits[c]}:{f}"))) !=
                 rec["sources_sha256_lf"][f]] for f in ADDED}
    moved = {f: c for f, c in moved.items() if c}
    check("F7c", "each added file is byte-identical (LF) at the CP1 freeze, the D-1 freeze and the option B freeze "
                 "(nothing executed by E-T2 changed while it was unfrozen)", not moved, {"changed": moved})
    a_d1 = V.module_parts(git("show", f"{commits['d1_freeze']}:{V.SCRIPT}"))
    a_f8 = V.module_parts(script_at_freeze)
    a_cp1 = V.module_parts(git("show", f"{commits['cp1_freeze']}:{V.SCRIPT}"))
    changed = sorted(k for k in set(a_d1) | set(a_f8) if a_d1.get(k) != a_f8.get(k))
    check("F7d", "every top-level name of the script changed since the D-1 freeze is an option B item (manifest, record "
                 "name, superseded record, freeze function, docstring); imports unchanged",
          set(changed) <= F8_ALLOWED, {"changed": changed, "outside_scope": sorted(set(changed) - F8_ALLOWED)})
    check("F7e", "sizes, alpha, bands, caps, NEAR, capture statistics, decisions, labels, roots, protection, "
                 "authorisation and the run byte-for-byte unchanged since the D-1 freeze (AST); the statistical ones "
                 "also since the CP1 freeze",
          all(n in a_f8 and a_d1.get(n) == a_f8.get(n) for n in STAT_NAMES) and
          all(a_cp1.get(n) == a_f8.get(n) for n in STAT_NAMES[:23]), {"names": STAT_NAMES})

    # F8 superseded records preserved
    sup = {f: {"lf": sha(lf((REPO / f).read_bytes())), "commits": len(git("log", "--format=%H", "--", f).split())}
           for f in SUPERSEDED}
    check("F8a", "both superseded freeze records are byte-identical (LF) to their recorded hashes, committed once, and "
                 "listed in the new record's supersedes",
          all(sup[f]["lf"] == h and sup[f]["commits"] == 1 for f, h in SUPERSEDED.items()) and
          [(x["freeze_record"], x["sha256_lf"]) for x in rec["supersedes"]] == list(SUPERSEDED.items()), sup)

    result = {"verification": "E-T2 freeze record after F-R16-8 option B, round 17 direction s2 (R4-ET2)",
              "head": head, "expected_freeze_sha256_lf": EXPECTED_FREEZE_SHA, "python": sys.version.split()[0],
              "all_pass": all(c["pass"] for c in checks), "checks": checks,
              "not_checked_here": "the reviewer's own verification; the owner's authorisation (D1); runtime protection "
                                  "of the 18 E-T2 tests is recorded separately (guarded pytest run); a draw outside the "
                                  "repository's records cannot be excluded by inspection"}
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    for c in checks:
        print(("PASS " if c["pass"] else "FAIL ") + c["id"] + " " + c["check"][:110])
    return 0 if result["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
