"""F-V1-1 option B (V1.0 RC1 final direction, 14 December 2026, s2): E-T2 is isolated in a dedicated checkout pinned
at the reviewed frozen source and evidence commit, so the V1.0 development checkout can carry the release version.

The E-T2 execution contract is unchanged: ``scripts/m2_4/e_t2_p2.py --run`` still needs a clean tree, the 23 frozen
files and three frozen texts matching ``freeze_record_f_r16_8.json`` (SHA-256 LF ``b71d6f34...``), and the owner's
decision in ``docs/governance/OWNER_DECISIONS.md`` of the checkout it runs in. This tool only checks that a checkout
is the pinned one (or the pinned one plus the two permitted kinds of later change), and that the development
checkout differs from the freeze in nothing but the package version line, so it cannot run E-T2 (FREEZE_MISMATCH).

It reads files and git objects only: it imports neither the harness nor the E-T2 script, and draws no random number.
Hashing (SHA-256 after CRLF -> LF) is re-implemented here, independently of the harness.

Usage:
  python scripts/m2_4/e_t2_isolation.py --checkout DIR [--python EXE] [--out FILE]
        check DIR as an E-T2 execution checkout (the documented procedure, docs/M2_4_E_T2_ISOLATED_CHECKOUT.md s5)
  python scripts/m2_4/e_t2_isolation.py --development [--out FILE]
        check this development checkout: the pin is intact in its history and E-T2 cannot run here
Exit 0 when every check passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

PIN_COMMIT = "569b620b699ad06f1207515b87f22fc0820c5d33"     # reviewed head of the V1.0 RC1 final direction
PIN_TREE = "d95e5c782d7997614d902ba42c6a51060e41d0ab"
PIN_BRANCH = "experiment/e-t2-b71d6f34"
FREEZE_RECORD = "results/m2.4/e_t2_d1/freeze_record_f_r16_8.json"
FREEZE_SHA256_LF = "b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d"
SUPERSEDED = {"results/m2.4/e_t2/freeze_record.json":
              "49b52d08d827dc98ff214cd85eee472352433c41aa421795a1d6be63f4f367d6",
              "results/m2.4/e_t2_d1/freeze_record.json":
              "c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5"}
FROZEN_TEXTS = ("docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md", "docs/M2_4_E_T2_PREREGISTRATION_P2.md",
                "docs/M2_4_E_T2_D1_ROOT_REPLACEMENT.md")
LOCKS = ("requirements/runtime.lock.txt", "requirements/dev.lock.txt")
# After the pin, an execution checkout may gain exactly these changes: the owner's D1 row (the authorisation input the
# script reads) and, once the run has started, new files written by the run into its output directory.
AUTHORISATION_INPUT = "docs/governance/OWNER_DECISIONS.md"
OUTPUT_DIR = "results/m2.4/e_t2_d1/"
# The one difference the development checkout may have from the freeze (F-V1-1): the package version line.
VERSION_FILE = "src/dsp_lab/__init__.py"
FROZEN_VERSION = "0.3.0.dev1"
VERSION_LINE = re.compile(rb'^__version__ = "[^"\n]*"$', re.M)


def lf_sha256(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def git(repo: Path, *args: str, binary: bool = False, check: bool = True):
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True, check=False)
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {p.stderr.decode(errors='replace').strip()}")
    return p.stdout if binary else p.stdout.decode().strip()


def has_commit(repo: Path, rev: str) -> bool:
    return subprocess.run(["git", "cat-file", "-e", f"{rev}^{{commit}}"], cwd=repo, capture_output=True).returncode == 0


def blob(repo: Path, rev: str, path: str) -> bytes:
    return git(repo, "show", f"{rev}:{path}", binary=True)


def version_normalised(data: bytes, version: str = FROZEN_VERSION) -> bytes:
    """The file with its single ``__version__`` line set to ``version`` (refuses zero or several such lines)."""
    lines = VERSION_LINE.findall(data.replace(b"\r\n", b"\n"))
    if len(lines) != 1:
        raise ValueError(f"{VERSION_FILE}: expected one __version__ line, found {len(lines)}")
    return VERSION_LINE.sub(f'__version__ = "{version}"'.encode(), data.replace(b"\r\n", b"\n"))


def illegal_changes(changes: list[list[str]]) -> list[list[str]]:
    """``git diff --name-status --no-renames PIN HEAD`` entries that an execution checkout may not have: anything but
    a modified authorisation input or a new file in the output directory (never a freeze record)."""
    frozen_records = {FREEZE_RECORD, *SUPERSEDED}
    return [c for c in changes if not (
        (len(c) == 2 and c[0] == "M" and c[1] == AUTHORISATION_INPUT)
        or (len(c) == 2 and c[0] == "A" and c[1].startswith(OUTPUT_DIR) and c[1] not in frozen_records))]


def _check(checks: list, cid: str, ok: bool, text: str, detail=None) -> None:
    checks.append({"id": cid, "pass": bool(ok), "check": text, **({"detail": detail} if detail is not None else {})})


def pin_checks(repo: Path) -> list[dict]:
    """The pinned commit, read from git objects (no working tree): tree, freeze record, superseded records, the 23
    frozen files and the locks."""
    checks: list[dict] = []
    if not has_commit(repo, PIN_COMMIT):
        _check(checks, "P1", False, f"pinned commit {PIN_COMMIT[:7]} present in this repository's history",
               "not in history: fetch it (git fetch --depth=200 origin development/m2-advanced)")
        return checks
    _check(checks, "P1", git(repo, "rev-parse", f"{PIN_COMMIT}^{{tree}}") == PIN_TREE,
           f"pinned commit {PIN_COMMIT[:7]} present, tree {PIN_TREE[:7]}")
    rec_bytes = blob(repo, PIN_COMMIT, FREEZE_RECORD)
    _check(checks, "P2", lf_sha256(rec_bytes) == FREEZE_SHA256_LF, f"freeze record at the pin is {FREEZE_SHA256_LF[:8]}")
    _check(checks, "P3", all(lf_sha256(blob(repo, PIN_COMMIT, p)) == h for p, h in SUPERSEDED.items()),
           "both superseded freeze records intact at the pin")
    rec = json.loads(rec_bytes)
    src = rec["sources_sha256_lf"]
    bad = sorted(p for p, h in src.items() if lf_sha256(blob(repo, PIN_COMMIT, p)) != h)
    _check(checks, "P4", len(src) == 23 and not bad, "all 23 frozen files at the pin match the freeze record", bad)
    return checks


def execution_checks(checkout: Path, python: str | None = None) -> list[dict]:
    """A candidate E-T2 execution checkout: the pin, or the pin plus the permitted changes only."""
    checks: list[dict] = []
    head = git(checkout, "rev-parse", "HEAD")
    pinned = has_commit(checkout, PIN_COMMIT) and subprocess.run(
        ["git", "merge-base", "--is-ancestor", PIN_COMMIT, "HEAD"], cwd=checkout).returncode == 0
    _check(checks, "X1", pinned, f"HEAD {head[:7]} is the pin {PIN_COMMIT[:7]} or descends from it")
    if not pinned:
        return checks
    changes = [ln.split("\t") for ln in git(checkout, "diff", "--name-status", "--no-renames", PIN_COMMIT, "HEAD")
               .splitlines() if ln]
    illegal = illegal_changes(changes)
    _check(checks, "X2", not illegal, "since the pin: only the authorisation input modified and new run outputs added",
           illegal or None)
    status = git(checkout, "status", "--porcelain")
    _check(checks, "X3", status == "", "clean tree, untracked files included (the run's own DIRTY_TREE rule)",
           status.splitlines()[:20] or None)
    rec_path = checkout / FREEZE_RECORD
    _check(checks, "X4", lf_sha256(rec_path.read_bytes()) == FREEZE_SHA256_LF,
           f"freeze record in the working tree is {FREEZE_SHA256_LF[:8]}")
    _check(checks, "X5", all(lf_sha256((checkout / p).read_bytes()) == h for p, h in SUPERSEDED.items()),
           "both superseded freeze records intact in the working tree")
    src = json.loads(rec_path.read_text(encoding="utf-8"))["sources_sha256_lf"]
    bad = sorted(p for p, h in src.items() if lf_sha256((checkout / p).read_bytes()) != h)
    _check(checks, "X6", len(src) == 23 and not bad, "all 23 frozen files in the working tree match the record", bad)
    texts = [p for p in FROZEN_TEXTS
             if lf_sha256((checkout / p).read_bytes()) != lf_sha256(blob(checkout, PIN_COMMIT, p))]
    _check(checks, "X7", not texts, "the three frozen texts identical (LF) to the pin (their section hashes are the "
                                    "E-T2 script's own check)", texts or None)
    locks = [p for p in LOCKS if lf_sha256((checkout / p).read_bytes()) != lf_sha256(blob(checkout, PIN_COMMIT, p))]
    _check(checks, "X8", not locks, "dependency locks identical to the pin", locks or None)
    env_rec = json.loads(rec_path.read_text(encoding="utf-8"))["environment_at_freeze"]
    probe = ("import importlib.metadata as m, platform, sys, json; print(json.dumps({'implementation': "
             "platform.python_implementation(), 'python': platform.python_version(), 'numpy': m.version('numpy'), "
             "'scipy': m.version('scipy')}))")
    try:
        env = json.loads(subprocess.run([python or sys.executable, "-c", probe], capture_output=True, text=True,
                                        check=True).stdout)
        want = {k: env_rec[k] for k in ("implementation", "python", "numpy", "scipy")}
        _check(checks, "X9", env == want, "interpreter, NumPy and SciPy equal the freeze record's environment "
                                          "(the platform string is recorded, not compared)", {"found": env,
                                                                                              "frozen": want})
    except (subprocess.CalledProcessError, json.JSONDecodeError, OSError) as exc:
        _check(checks, "X9", False, "interpreter, NumPy and SciPy equal the freeze record's environment", str(exc))
    return checks


def development_checks(repo: Path = REPO) -> list[dict]:
    """This development checkout: the pin is intact, the freeze record is preserved here, and the working tree
    differs from the freeze only in the package version line, so ``--run`` here refuses with FREEZE_MISMATCH."""
    checks = pin_checks(repo)
    rec_path = repo / FREEZE_RECORD
    _check(checks, "D1", lf_sha256(rec_path.read_bytes()) == FREEZE_SHA256_LF and
           all(lf_sha256((repo / p).read_bytes()) == h for p, h in SUPERSEDED.items()),
           "the freeze record and both superseded records are preserved in the development checkout")
    src = json.loads(rec_path.read_text(encoding="utf-8"))["sources_sha256_lf"]
    differing = sorted(p for p, h in src.items() if lf_sha256((repo / p).read_bytes()) != h)
    _check(checks, "D2", set(differing) <= {VERSION_FILE}, f"no frozen file differs except {VERSION_FILE}", differing)
    norm = lf_sha256(version_normalised((repo / VERSION_FILE).read_bytes()))
    _check(checks, "D3", norm == src[VERSION_FILE], f"{VERSION_FILE} equals its frozen content once its version line "
                                                    f"is set back to {FROZEN_VERSION!r}")
    return checks


def development_can_run(repo: Path = REPO) -> bool:
    """True when every frozen file in this working tree matches the record (the E-T2 script's own FREEZE_MISMATCH
    predicate on sources; its other conditions are a clean tree, the frozen texts and the authorisation)."""
    rec = json.loads((repo / FREEZE_RECORD).read_text(encoding="utf-8"))
    return all(lf_sha256((repo / p).read_bytes()) == h for p, h in rec["sources_sha256_lf"].items())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--checkout", type=Path, help="an E-T2 execution checkout to check")
    g.add_argument("--development", action="store_true", help="check this development checkout")
    ap.add_argument("--python", help="interpreter of the execution environment (default: this one)")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.checkout:
        checks = pin_checks(a.checkout) + execution_checks(a.checkout.resolve(), a.python)
        where = a.checkout.resolve()
    else:
        checks = development_checks(REPO) + [{"id": "D4", "pass": not development_can_run(REPO),
                                              "check": "E-T2 cannot run from this checkout (sources differ from the "
                                                       "freeze record: the script refuses with FREEZE_MISMATCH)"}]
        where = REPO
    res = {"isolation": "E-T2 dedicated checkout, F-V1-1 option B (V1.0 RC1 final direction s2)",
           "checkout": "execution" if a.checkout else "development", "head": git(where, "rev-parse", "HEAD"),
           "pin": {"commit": PIN_COMMIT, "tree": PIN_TREE, "branch": PIN_BRANCH, "freeze_sha256_lf": FREEZE_SHA256_LF},
           "all_pass": all(c["pass"] for c in checks), "checks": checks,
           "not_checked_here": "the freeze verifier (e_t2_f8_verify_freeze.py, 27 checks) and the closure audit "
                               "(e_t2_closure_audit.py, 8 checks), run in the execution checkout by the procedure; "
                               "the reviewer's verification; the owner's D1"}
    text = json.dumps(res, indent=1)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8")
    for c in checks:
        print(f"{'PASS' if c['pass'] else 'FAIL'} {c['id']} {c['check']}" + (f"  {c['detail']}" if not c["pass"]
                                                                            and "detail" in c else ""))
    print("ALL PASS" if res["all_pass"] else "FAIL")
    return 0 if res["all_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
