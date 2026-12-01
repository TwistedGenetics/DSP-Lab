"""Write or verify the manifest of an accepted validation baseline.

The manifest pins a baseline to its commit and tree, the implementation and
evidence commits, the measurement configurations and method revisions, the
per-platform validation results of its CI run, and the SHA-256 of every
evidence file (CI evidence, results, reports and archived reviews) as stored
at the baseline commit.

File hashes are of the content with CRLF normalised to LF, so the manifest
verifies on a Windows checkout (git autocrlf) as well as on macOS and Linux.
Content is read from git objects (``git show COMMIT:path``), never from the
working tree, so the manifest describes the commit exactly.

Usage:
  python scripts/review/baseline_manifest.py write --commit SHA --implementation SHA --evidence-commit SHA \
      --ci-run ID --baseline-id ID --out MANIFEST.json
  python scripts/review/baseline_manifest.py verify MANIFEST.json [--source head|worktree]
Exit 0 = written / verified, 1 = verification differences, 2 = could not run.

verify --source head (default) checks the files as committed at HEAD (git
objects): the repository content that must stay immutable. CI writes its run
evidence into results/m1/<platform-tag>/ of its own workspace, which on Linux
is also the directory of committed local M1 evidence, so a working-tree check
would report the CI run's own output as a change (LAB-M2-015); that output is
never committed (the evidence job commits ci-evidence/ only). --source
worktree checks the working tree (for a source archive without git).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_ROOTS = ("ci-evidence", "results", "docs/reports", "docs/governance/reviews")
SCHEMA = "dsp-lab.baseline-manifest/1"


def lf_sha256(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def _files_at(commit: str) -> list[str]:
    out = _git("ls-tree", "-r", "--name-only", commit, "--", *EVIDENCE_ROOTS).decode("utf-8")
    return sorted(p for p in out.splitlines() if p)


def _platform_results(commit: str, run_dir: str) -> dict:
    out = {}
    for p in _files_at(commit):
        if p.startswith(run_dir + "/") and p.endswith("/validate-lab.json") and "/m1-results-" in p:
            rep = json.loads(_git("show", f"{commit}:{p}"))
            label = p.split("/")[-2].replace("m1-results-", "")
            checks = []
            for r in rep["results"]:
                for c in r["checks"]:
                    checks.append([r["test_id"], c["metric"], c["tolerance"]["kind"], c["tolerance"]["value"],
                                   c["tolerance"]["unit"], c["expected"].get("value"), c["verdict"]])
            policy = hashlib.sha256(json.dumps(checks, sort_keys=True).encode()).hexdigest()
            out[label] = {
                "validate_lab_file": p,
                "cases": len(rep["results"]),
                "cases_pass": sum(r["verdict"] == "PASS" for r in rep["results"]),
                "checks": len(checks),
                "checks_pass": sum(c[-1] == "PASS" for c in checks),
                "measurement_config": {k: rep["measurement_config"].get(k) for k in ("version", "sha256")},
                "lab_revision": rep["environment"]["lab_revision"].get("commit"),
                "check_policy_sha256": policy,
                "case_verdicts": {r["test_id"]: r["verdict"] for r in rep["results"]},
            }
            log = f"{run_dir}/m1-results-{label}/pytest.log"
            try:
                tail = _git("show", f"{commit}:{log}").decode("utf-8", "replace").strip().splitlines()[-1]
            except subprocess.CalledProcessError:
                tail = None
            out[label]["pytest_summary"] = tail
    return out


def write(a: argparse.Namespace) -> int:
    commit = _git("rev-parse", a.commit).decode().strip()
    files = []
    for p in _files_at(commit):
        data = _git("show", f"{commit}:{p}")
        files.append({"path": p, "bytes_lf": len(data.replace(b"\r\n", b"\n")), "sha256_lf": lf_sha256(data)})
    index = json.loads(_git("show", f"{commit}:src/dsp_lab/configs/index.json"))
    run_dirs = [p.split("/")[1] for p in _files_at(commit) if p.startswith("ci-evidence/run-" + a.ci_run + "-")]
    run_dir = "ci-evidence/" + sorted(set(run_dirs))[0]
    manifest = {
        "schema": SCHEMA,
        "baseline_id": a.baseline_id,
        "title": a.title,
        "accepted_by": a.accepted_by,
        "acceptance_record": a.acceptance_record,
        "commit": commit,
        "tree": _git("rev-parse", f"{commit}^{{tree}}").decode().strip(),
        "implementation_commit": _git("rev-parse", a.implementation).decode().strip(),
        "implementation_source_tree": _git("rev-parse", f"{a.implementation}:src").decode().strip(),
        "baseline_source_tree": _git("rev-parse", f"{commit}:src").decode().strip(),
        "evidence_commit": _git("rev-parse", a.evidence_commit).decode().strip(),
        "ci_run": {"id": a.ci_run, "evidence_directory": run_dir,
                   "url": f"https://github.com/TwistedGenetics/DSP-Lab/actions/runs/{a.ci_run}"},
        "measurement_configurations": {"default": index["default"],
                                       "versions": {e["version"]: e["sha256"] for e in index["versions"]}},
        "platform_results": _platform_results(commit, run_dir),
        "evidence_roots": list(EVIDENCE_ROOTS),
        "hash_rule": "SHA-256 of the file content at the baseline commit with CRLF normalised to LF",
        "files": files,
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("baseline_id", "commit", "tree", "implementation_source_tree",
                                               "baseline_source_tree")} | {"files": len(files)}, indent=1))
    return 0


def committed_contents(paths: list[str], root: Path = ROOT, rev: str = "HEAD") -> dict[str, bytes | None]:
    """Content of each path as committed at REV (None if absent), read with one `git cat-file --batch`."""
    req = "".join(f"{rev}:{p}\n" for p in paths).encode("utf-8")
    out = subprocess.run(["git", "cat-file", "--batch"], cwd=root, input=req, check=True, capture_output=True).stdout
    res: dict[str, bytes | None] = {}
    pos = 0
    for p in paths:
        end = out.index(b"\n", pos)
        header = out[pos:end].split()
        pos = end + 1
        if len(header) == 2 and header[1] == b"missing":
            res[p] = None
            continue
        size = int(header[2])
        res[p] = out[pos:pos + size] if header[1] == b"blob" else None
        pos += size + 1
    return res


def check_files(m: dict, source: str = "head", root: Path = ROOT) -> list[str]:
    """Problems ('missing: path' / 'changed: path') of the manifest's files in SOURCE ('head' or 'worktree')."""
    paths = [f["path"] for f in m["files"]]
    if source == "head":
        data = committed_contents(paths, root)
    else:
        data = {p: ((root / p).read_bytes() if (root / p).is_file() else None) for p in paths}
    problems = []
    for f in m["files"]:
        d = data[f["path"]]
        if d is None:
            problems.append(f"missing: {f['path']}")
        elif lf_sha256(d) != f["sha256_lf"]:
            problems.append(f"changed: {f['path']}")
    return problems


def verify(path: str, source: str = "head") -> int:
    m = json.loads(Path(path).read_text(encoding="utf-8"))
    if m.get("schema") != SCHEMA:
        print(f"unexpected schema {m.get('schema')!r}", file=sys.stderr)
        return 2
    problems = check_files(m, source)
    print(json.dumps({"baseline_id": m["baseline_id"], "source": source, "files": len(m["files"]),
                      "problems": problems}, indent=1))
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("--commit", required=True)
    w.add_argument("--implementation", required=True)
    w.add_argument("--evidence-commit", required=True)
    w.add_argument("--ci-run", required=True)
    w.add_argument("--baseline-id", required=True)
    w.add_argument("--title", required=True)
    w.add_argument("--accepted-by", required=True)
    w.add_argument("--acceptance-record", required=True)
    w.add_argument("--out", required=True)
    v = sub.add_parser("verify")
    v.add_argument("manifest")
    v.add_argument("--source", choices=["head", "worktree"], default="head")
    a = ap.parse_args(argv)
    try:
        return write(a) if a.cmd == "write" else verify(a.manifest, a.source)
    except (subprocess.CalledProcessError, OSError, KeyError, IndexError) as exc:
        print(f"could not run: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
