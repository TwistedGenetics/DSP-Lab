"""Cross-platform comparison of DSP-Lab evidence (LAB-M1-008, hardened by LAB-M1-013).

Usage:
  python scripts/review/compare_platforms.py DIR DIR [DIR ...] --out OUT_STEM
         [--mode same-revision|version-regression] [--allow-legacy-v1 --legacy-config VERSION]

Each DIR holds one platform's evidence as written by scripts/run_m1_checks.*
(validate-lab.json, pytest-junit.xml, environment.json, exit-codes.txt,
pip-freeze.txt; ci-run.json when produced by CI). Writes OUT_STEM.json and
OUT_STEM.md. Every number comes from the input files.

Before any numerical comparison the evidence must be COMPATIBLE. Each rule
below rejects the comparison explicitly (exit code 2, problem code in the
output); nothing is substituted silently:

  INVALID_REPORT          report missing, unparsable, not valid against the JSON
                          schema of its own version, internally inconsistent, or with a
                          wrong-typed field that the comparator reads and the schema
                          leaves untyped (platform tag, versions, analyzer_methods,
                          platform tolerance setting; the problem names the field)
  MISSING_EVIDENCE        a mandatory evidence file is missing or unreadable
  INCONSISTENT_EVIDENCE   files in one directory come from different runs/commits
  TOO_FEW_PLATFORMS       fewer than two evidence directories
  SCHEMA_MISMATCH         reports of different schema versions
  LEGACY_NOT_ALLOWED      schema-1 reports without --allow-legacy-v1 --legacy-config
  DUPLICATE_PLATFORM      two directories with the same platform identifier
  COMMIT_MISMATCH         different source commits in same-revision mode
  WORKING_TREE_MODIFIED   a report from a modified working tree (commit does not
                          identify the code)
  CONFIG_HASH_MISMATCH    different measurement-configuration hashes or versions
  CONFIG_INCOMPATIBLE     same hash but different overrides, settings or source
  METHOD_REVISION_MISMATCH  different analyzer method identifiers/revisions
  METHOD_REGISTRY_INVALID   (V-2) a method registry or embedded method field with a
                          duplicate identifier, an empty or non-string identifier,
                          or an unsupported revision (not an integer >= 1)
  METHOD_METADATA_INCONSISTENT  (V-2) within one evidence directory, the method
                          revisions in environment.json, the report registry, the
                          method fields embedded in results and the run manifest
                          (when present) disagree, or the manifest's hashes or
                          commit do not match the files
  MISSING_CHECKS          a check of the reference report is absent elsewhere
  UNIT_MISMATCH           a check's unit differs
  TOLERANCE_MISMATCH      a check's tolerance definition differs (kind, unit,
                          profile, category, setting, or bound beyond floating-
                          point rounding: relative 1e-9)
  VALUE_STATUS_MISMATCH   measured or expected value status differs (finite / nan ...)
  EXPECTED_MISMATCH       expected values differ by more than the platform
                          numerical tolerance (non-numeric: must be equal)
  DUPLICATE_KEY           (F-M2.1-A1, review document 16) a key given more than once in
                          any JSON object of any evidence file (validate-lab.json,
                          environment.json, ci-run.json, MANIFEST.json), nested objects
                          included, with or without a manifest; the problem names the
                          file and the field (JSONPath). A duplicate inside a method
                          registry is also METHOD_REGISTRY_INVALID.
  MALFORMED_EVIDENCE      (F-M2.1-A2, review document 16) a field of an evidence file
                          other than the report has the wrong type, is null where a
                          value is required, or has the wrong array/object structure;
                          the problem names the file, the field and the expected type
  UNGATED_RESULT          (review document 16) a result carries a secondary-path analysis
                          (measurements.secondary_paths) without its measurement-validity
                          gate record (measurements.secondary_paths_validity), or with a
                          gate record that is not well formed
  GATE_MISMATCH           the gate outcome of a secondary-path result (status, permitted
                          claims, condition codes, claim outcomes) differs between platforms
  INTERNAL_ERROR          the comparator raised an unexpected exception; nothing was
                          compared (exit 2, never 1)

Exit codes: 0 compatible and in agreement; 1 compatible and DISAGREEING; 2 rejected
(any problem code above, including INTERNAL_ERROR) or a command-line usage error.

Compatible evidence is then compared: verdict mismatches, or a measured-value
spread above platform_numerical.max_spread_fraction_of_tolerance of the
check's tolerance, give exit code 1 (FAIL). Exit 0 only when everything is
compatible, verdicts agree and spreads are within the limit.

Modes: "same-revision" (default) requires one source commit and clean working
trees. "version-regression" (explicitly selected) allows different commits;
the FIRST directory is the reference: every one of its checks must exist in
the others (checks only present in newer evidence are listed, not compared).
The measurement configuration must match in both modes.

Legacy: schema-1 reports (before LAB-M1-012) carry no measurement_config.
They are compared only with --allow-legacy-v1 and an explicit
--legacy-config VERSION whose platform_numerical settings are used and
reported; configuration identity cannot be verified for them, which the
output states. Reports written before LAB-M1-013 carry no analyzer method
registry (environment.analyzer_methods); for those the method check falls back
to the tool version and the method fields embedded in results, and the
output says so. Mixed presence is incompatible.

Method metadata (M2.1 maintenance V-2, review document 11 section 4.2): in each
directory the registry of environment.json must equal the report's
environment.analyzer_methods (both present or both absent; absent in both is
legacy evidence and is noted), every method field embedded in a result must
carry the registry's revision for that method, and a run manifest
(MANIFEST.json in the parent directory listing this directory as a platform,
as committed by CI) must record the report's commit and the SHA-256 of
environment.json and validate-lab.json (raw content, or content with CRLF
normalised to LF, so a Windows checkout with autocrlf compares equal); manifests that also record
analyzer_methods per platform must agree with them. Manifests written before
file hashes were recorded are noted and not used.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = {"dsp-lab.report/1": ROOT / "schemas" / "archive" / "dsp-lab-report-1.schema.json",
           "dsp-lab.report/2": ROOT / "schemas" / "dsp-lab-report.schema.json"}
MANDATORY_FILES = ("validate-lab.json", "pytest-junit.xml", "environment.json", "exit-codes.txt", "pip-freeze.txt")
MODES = ("same-revision", "version-regression")
# Comparator rule (engineering judgement, LAB-M1-013): tolerance bounds computed at
# run time from references (e.g. 10 x the Hann leakage outside +/-3 bins, 5 x a
# statistical std) differ between machines by floating-point rounding only. Observed
# on the accepted M1 evidence: 3.5e-15 relative (LAB-FRQ-004) and 1.6e-12 relative
# (LAB-THD-007 on macOS, where 1 - inside/total cancels). An initial limit of 1e-12
# rejected that accepted evidence and was raised to 1e-9 after observation: still
# three orders of magnitude below any intentional change of a tolerance, which is
# specified to one or two significant figures. Configuration-level changes are
# caught separately by the configuration hash.
BOUND_REL_EQUALITY = 1e-9


class Problem(dict):
    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(code=code, message=message, **details)


# ------------------------------------------------------------------ loading

class _Obj(dict):
    """A JSON object that remembers keys given more than once (json keeps the last silently)."""
    duplicate_keys: tuple = ()


def _pairs(pairs: list[tuple[str, Any]]) -> _Obj:
    o = _Obj(pairs)
    if len(o) != len(pairs):
        seen: set = set()
        o.duplicate_keys = tuple(sorted({k for k, _ in pairs if k in seen or seen.add(k)}))
    return o


def _json(path: Path) -> Any:
    def bad_constant(name: str) -> None:
        raise ValueError(f"non-standard JSON constant {name}")
    return json.loads(path.read_text(encoding="utf-8"), parse_constant=bad_constant, object_pairs_hook=_pairs)


def _duplicate_paths(o: Any, path: str = "$") -> list[tuple[str, str]]:
    """(JSONPath of the object, key) for every key given more than once in any object, nested objects included."""
    out: list[tuple[str, str]] = []
    if isinstance(o, dict):
        out += [(path, k) for k in getattr(o, "duplicate_keys", ())]
        for k, v in o.items():
            out += _duplicate_paths(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            out += _duplicate_paths(v, f"{path}[{i}]")
    return out


def _duplicate_problems(o: Any, where: str, d: str) -> list[Problem]:
    """F-M2.1-A1: a duplicate key is ambiguous JSON (parsers differ in which value they keep), so it is rejected
    wherever it occurs. Inside a method registry the accepted code METHOD_REGISTRY_INVALID is also given."""
    out: list[Problem] = []
    for path, key in _duplicate_paths(o):
        out.append(Problem("DUPLICATE_KEY", f"{where}: key {key!r} given more than once in {path}", dir=d,
                           file=where, field=f"{path}.{key}"))
        if path.endswith(".analyzer_methods") or ".analyzer_methods." in path + ".":
            out.append(Problem("METHOD_REGISTRY_INVALID",
                               f"{where}: method identifier {key!r} given more than once ({path})", dir=d))
    return out


_STR, _OPT_STR = (str,), (str, type(None))


def _type_name(t: tuple) -> str:
    names = {str: "string", dict: "object", list: "array", int: "integer", type(None): "null"}
    return " or ".join(names.get(x, x.__name__) for x in t)


def _expect(o: Any, path: str, types: tuple, where: str, d: str, out: list[Problem]) -> bool:
    """MALFORMED_EVIDENCE unless ``o`` has one of ``types`` (bool is never accepted as an integer)."""
    ok = isinstance(o, types) and not (isinstance(o, bool) and bool not in types)
    if not ok:
        out.append(Problem("MALFORMED_EVIDENCE", f"{where}: {path} is {type(o).__name__} "
                           f"{json.dumps(o, default=str)[:60]}; expected {_type_name(types)}", dir=d, file=where,
                           field=path))
    return ok


_ABSENT = object()                     # a file that does not exist (distinct from a file whose content is null)
_HEX40, _HEX64 = 40, 64
MANIFEST_STRINGS = ("run_id", "run_attempt", "sha", "ref", "run_url", "matrix_result")


def _hex(v: Any, n: int) -> bool:
    return isinstance(v, str) and len(v) == n and all(ch in "0123456789abcdef" for ch in v)


def _shape_problems(env: Any, ci: Any, manifest: Any, d: str) -> list[Problem]:
    """F-M2.1-A2: the evidence files other than the report (which its JSON schema validates) have the shape CI writes:
      environment.json  an object; lab_revision an object whose commit is a string or null (unknown commit);
                        analyzer_methods an object
      ci-run.json       an object of strings (CI environment variables); GITHUB_SHA required, a 40-digit hex SHA
      MANIFEST.json     an object; run_id, run_attempt, sha, ref, run_url, matrix_result strings (sha a 40-digit hex
                        SHA, required); platforms a list of strings (required); total_bytes a non-negative integer;
                        files a list of paths or {path, sha256 (64-digit hex)} objects; analyzer_methods an object of
                        objects
    A file that exists but holds null, or a required field that is missing or null, is malformed (never treated as
    an absent file or an absent field)."""
    out: list[Problem] = []
    if _expect(env, "$", (dict,), "environment.json", d, out):
        if "lab_revision" in env and _expect(env["lab_revision"], "$.lab_revision", (dict,), "environment.json", d,
                                             out):
            if "commit" in env["lab_revision"]:
                _expect(env["lab_revision"]["commit"], "$.lab_revision.commit", _OPT_STR, "environment.json", d, out)
        if "analyzer_methods" in env:
            _expect(env["analyzer_methods"], "$.analyzer_methods", (dict,), "environment.json", d, out)
    if ci is not _ABSENT and _expect(ci, "$", (dict,), "ci-run.json", d, out):
        for k, v in ci.items():
            _expect(v, f"$.{k}", _STR, "ci-run.json", d, out)
        if not _hex(ci.get("GITHUB_SHA"), _HEX40):
            out.append(Problem("MALFORMED_EVIDENCE", f"ci-run.json: $.GITHUB_SHA is {ci.get('GITHUB_SHA')!r}; expected "
                               "a 40-digit hexadecimal commit SHA (required)", dir=d, file="ci-run.json",
                               field="$.GITHUB_SHA"))
    if manifest is not _ABSENT and _expect(manifest, "$", (dict,), "MANIFEST.json", d, out):
        for k in MANIFEST_STRINGS:
            if k in manifest:
                _expect(manifest[k], f"$.{k}", _STR, "MANIFEST.json", d, out)
        if not _hex(manifest.get("sha"), _HEX40):
            out.append(Problem("MALFORMED_EVIDENCE", f"MANIFEST.json: $.sha is {manifest.get('sha')!r}; expected a "
                               "40-digit hexadecimal commit SHA (required)", dir=d, file="MANIFEST.json", field="$.sha"))
        if _expect(manifest.get("platforms"), "$.platforms", (list,), "MANIFEST.json", d, out):
            for i, v in enumerate(manifest["platforms"]):
                _expect(v, f"$.platforms[{i}]", _STR, "MANIFEST.json", d, out)
        if "total_bytes" in manifest and _expect(manifest["total_bytes"], "$.total_bytes", (int,), "MANIFEST.json", d,
                                                 out) and manifest["total_bytes"] < 0:
            out.append(Problem("MALFORMED_EVIDENCE", "MANIFEST.json: $.total_bytes is negative", dir=d,
                               file="MANIFEST.json", field="$.total_bytes"))
        if "files" in manifest and _expect(manifest["files"], "$.files", (list,), "MANIFEST.json", d, out):
            kinds = {type(f) for f in manifest["files"] if isinstance(f, (dict, str))}
            if len(kinds) > 1:
                out.append(Problem("MALFORMED_EVIDENCE", "MANIFEST.json: $.files mixes path strings and {path, sha256} "
                                   "objects (a hashed entry replaced by a bare path loses its hash)", dir=d,
                                   file="MANIFEST.json", field="$.files"))
            for i, f in enumerate(manifest["files"]):
                # an entry is a path (manifests written before hashes were recorded) or {path, sha256}
                if _expect(f, f"$.files[{i}]", (dict, str), "MANIFEST.json", d, out) and isinstance(f, dict):
                    _expect(f.get("path"), f"$.files[{i}].path", _STR, "MANIFEST.json", d, out)
                    if "bytes" in f and _expect(f["bytes"], f"$.files[{i}].bytes", (int,), "MANIFEST.json", d, out) \
                            and f["bytes"] < 0:
                        out.append(Problem("MALFORMED_EVIDENCE", f"MANIFEST.json: $.files[{i}].bytes is negative",
                                           dir=d, file="MANIFEST.json", field=f"$.files[{i}].bytes"))
                    if "sha256" in f and not _hex(f["sha256"], _HEX64):
                        out.append(Problem("MALFORMED_EVIDENCE", f"MANIFEST.json: $.files[{i}].sha256 is "
                                           f"{f['sha256']!r}; expected a 64-digit hexadecimal SHA-256", dir=d,
                                           file="MANIFEST.json", field=f"$.files[{i}].sha256"))
        if "analyzer_methods" in manifest and _expect(manifest["analyzer_methods"], "$.analyzer_methods", (dict,),
                                                      "MANIFEST.json", d, out):
            for k, v in manifest["analyzer_methods"].items():
                _expect(v, f"$.analyzer_methods.{k}", (dict,), "MANIFEST.json", d, out)
    return out


def load(d: Path) -> tuple[dict | None, list[Problem]]:
    """Load one evidence directory. Returns (platform record or None, problems)."""
    problems: list[Problem] = []
    d = Path(d)
    if not d.is_dir():
        return None, [Problem("MISSING_EVIDENCE", f"{d}: not a directory", dir=str(d))]
    for name in MANDATORY_FILES:
        if not (d / name).is_file():
            problems.append(Problem("MISSING_EVIDENCE", f"{d}: mandatory file {name} is missing", dir=str(d)))
    if problems:
        return None, problems
    try:
        rep = _json(d / "validate-lab.json")
    except (OSError, ValueError) as exc:
        return None, [Problem("INVALID_REPORT", f"{d}/validate-lab.json: {exc}", dir=str(d))]
    try:
        env = _json(d / "environment.json")
    except (OSError, ValueError) as exc:
        return None, [Problem("MISSING_EVIDENCE", f"{d}/environment.json unreadable: {exc}", dir=str(d))]
    problems += _duplicate_problems(rep, "validate-lab.json", str(d)) + _duplicate_problems(env, "environment.json",
                                                                                           str(d))
    try:
        junit = ET.parse(d / "pytest-junit.xml").getroot()
        suite = junit if junit.tag == "testsuite" else junit.find("testsuite")
        if suite is None:
            raise ValueError("no testsuite element")
        junit_summary = {k: suite.get(k) for k in ("tests", "failures", "errors", "skipped", "time")}
    except (OSError, ET.ParseError, ValueError) as exc:
        return None, [Problem("MISSING_EVIDENCE", f"{d}/pytest-junit.xml unreadable: {exc}", dir=str(d))]
    ci = {}
    ci_raw: Any = _ABSENT
    if (d / "ci-run.json").is_file():
        try:
            ci = ci_raw = _json(d / "ci-run.json")
            problems += _duplicate_problems(ci, "ci-run.json", str(d))
        except (OSError, ValueError) as exc:
            problems.append(Problem("MISSING_EVIDENCE", f"{d}/ci-run.json unreadable: {exc}", dir=str(d)))
    manifest = None
    m_raw: Any = _ABSENT
    if (d.parent / "MANIFEST.json").is_file():
        try:
            m = m_raw = _json(d.parent / "MANIFEST.json")
            problems += _duplicate_problems(m, "MANIFEST.json", str(d))
            plist = m.get("platforms") if isinstance(m, dict) else None
            if isinstance(plist, list) and d.name in plist:
                manifest = m
        except (OSError, ValueError) as exc:
            problems.append(Problem("METHOD_METADATA_INCONSISTENT", f"{d.parent}/MANIFEST.json unreadable: {exc}",
                                    dir=str(d)))
    problems += _shape_problems(env, ci_raw, m_raw, str(d))
    if problems:
        return None, problems
    freeze = {}
    for line in (d / "pip-freeze.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        if "==" in line:
            k, v = line.split("==", 1)
            freeze[k.strip().lower()] = v.strip()
    return {
        "dir": str(d),
        "report": rep,
        "environment_file": env,
        "junit": junit_summary,
        "exit_codes": (d / "exit-codes.txt").read_text(encoding="utf-8", errors="replace").strip(),
        "ci": ci,
        "freeze": freeze,
        "manifest": manifest,
        # raw content and content with CRLF normalised to LF: a Windows checkout (git autocrlf) turns stored LF into
        # CRLF, while evidence produced on Windows is stored, and hashed in the manifest, with its CRLF
        "sha256": {n: {hashlib.sha256((d / n).read_bytes()).hexdigest(),
                       hashlib.sha256((d / n).read_bytes().replace(b"\r\n", b"\n")).hexdigest()}
                   for n in ("environment.json", "validate-lab.json")},
    }, problems


def _tag(p: dict, mode: str) -> str:
    env = p["report"].get("environment", {})
    tag = env.get("platform", {}).get("platform_tag", "?") + (" (CI)" if p["ci"] else " (local)")
    if mode == "version-regression":
        tag += f" @{(env.get('lab_revision', {}).get('commit') or 'unknown')[:10]}"
    return tag


# ------------------------------------------------------------------ check records

def _bound(c: dict) -> float | None:
    t = c.get("tolerance") or {}
    v = t.get("value")
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return None
    if t.get("kind") == "rel":
        e = (c.get("expected") or {}).get("value")
        return v * abs(e) if isinstance(e, (int, float)) and not isinstance(e, bool) else None
    return float(v) if t.get("kind") in ("abs", "max", "min") else None


def checks(rep: dict) -> dict[tuple[str, str, int], dict]:
    """(test_id, metric, occurrence) -> check record. The unit is NOT part of the key,
    so a changed unit is reported as UNIT_MISMATCH rather than as a missing check."""
    out = {}
    for r in rep.get("results", []):
        seen: dict[str, int] = {}
        for c in r.get("checks", []):
            n = seen.get(c["metric"], 0)
            seen[c["metric"]] = n + 1
            out[(r["test_id"], c["metric"], n)] = c
    return out


def _methods_embedded(rep: dict) -> dict[str, set]:
    """Method identifiers/revisions embedded anywhere in each result."""
    out: dict[str, set] = {}

    def walk(o: Any, acc: set) -> None:
        if isinstance(o, dict):
            if "method" in o and "method_revision" in o:
                acc.add((str(o["method"]), o["method_revision"]))
            for v in o.values():
                walk(v, acc)
        elif isinstance(o, list):
            for v in o:
                walk(v, acc)

    for r in rep.get("results", []):
        acc: set = set()
        walk(r, acc)
        out[r["test_id"]] = acc
    return out


def _embedded_pairs(rep: dict) -> list[tuple[str, Any, Any]]:
    """(test_id, method, method_revision) of every method field embedded in the results."""
    out: list[tuple[str, Any, Any]] = []

    def walk(o: Any, tid: str) -> None:
        if isinstance(o, dict):
            if "method" in o and "method_revision" in o:
                out.append((tid, o["method"], o["method_revision"]))
            for v in o.values():
                walk(v, tid)
        elif isinstance(o, list):
            for v in o:
                walk(v, tid)

    for r in rep.get("results", []):
        walk(r, str(r.get("test_id")))
    return out


def _supported_revision(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 1


def _registry_problems(reg: Any, where: str, d: str) -> list[Problem]:
    if not isinstance(reg, dict):
        return [Problem("METHOD_REGISTRY_INVALID", f"{where}: analyzer_methods is not an object", dir=d)]
    out = [Problem("METHOD_REGISTRY_INVALID", f"{where}: method identifier {k!r} given more than once", dir=d)
           for k in getattr(reg, "duplicate_keys", ())]
    for k, v in reg.items():
        if not isinstance(k, str) or not k.strip():
            out.append(Problem("METHOD_REGISTRY_INVALID", f"{where}: empty method identifier", dir=d))
        if not _supported_revision(v):
            out.append(Problem("METHOD_REGISTRY_INVALID",
                               f"{where}: {k}: unsupported revision {v!r} (an integer >= 1 is required)", dir=d))
    return out


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ------------------------------------------------------------------ guards

def _report_shape_problems(rep: dict, d: str) -> list[Problem]:
    """Report fields the comparator reads that the JSON schema leaves untyped (F-M2.1-A2, review document 16):
    INVALID_REPORT naming the field."""
    out: list[Problem] = []

    def need(obj: Any, keys: tuple, types: tuple, required: bool = True) -> None:
        cur, path = obj, "$"
        for k in keys:
            path += f".{k}"
            if not isinstance(cur, dict) or k not in cur:
                if required:
                    out.append(Problem("INVALID_REPORT", f"{d}/validate-lab.json: {path} is missing", dir=d,
                                       field=path))
                return
            cur = cur[k]
        if not isinstance(cur, types) or (isinstance(cur, bool) and bool not in types):
            out.append(Problem("INVALID_REPORT", f"{d}/validate-lab.json: {path} is {type(cur).__name__}; expected "
                               f"{_type_name(types)}", dir=d, field=path))

    env = ("environment",)
    for keys in (("platform", "platform_tag"), ("platform", "system"), ("python", "version"),
                 ("packages", "numpy"), ("packages", "scipy")):
        need(rep, env + keys, _STR)
    need(rep, env + ("platform", "release"), _STR, required=False)
    need(rep, env + ("analyzer_methods",), (dict,), required=False)
    if rep.get("schema_version") == "dsp-lab.report/2":
        pn = (((rep.get("measurement_config") or {}).get("settings") or {}).get("platform_numerical") or {})
        v = pn.get("max_spread_fraction_of_tolerance") if isinstance(pn, dict) else None
        if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0):
            out.append(Problem("INVALID_REPORT", f"{d}/validate-lab.json: measurement_config.settings."
                               f"platform_numerical.max_spread_fraction_of_tolerance is {v!r}; expected a finite "
                               "number >= 0", dir=d,
                               field="$.measurement_config.settings.platform_numerical.max_spread_fraction_of_tolerance"))
    return out


def guard_report_validity(plats: list[dict], ctx: dict) -> list[Problem]:
    problems = []
    try:
        import jsonschema
    except ImportError:
        return [Problem("INVALID_REPORT", "jsonschema (pinned dev dependency) is required to validate reports")]
    for p in plats:
        rep = p["report"]
        sv = rep.get("schema_version") if isinstance(rep, dict) else None
        if not isinstance(sv, str) or sv not in SCHEMAS:
            problems.append(Problem("INVALID_REPORT", f"{p['dir']}: unknown schema_version {sv!r}", dir=p["dir"]))
            continue
        validator = jsonschema.Draft202012Validator(_json(SCHEMAS[sv]))
        errs = sorted(validator.iter_errors(rep), key=lambda e: list(e.path))
        if errs:
            problems.append(Problem("INVALID_REPORT", f"{p['dir']}: not valid against {sv}: {errs[0].message}",
                                    dir=p["dir"], errors=len(errs)))
            continue
        shape = _report_shape_problems(rep, p["dir"])
        if shape:
            problems += shape
            continue
        results, summ = rep["results"], rep["summary"]
        if not results:
            problems.append(Problem("INVALID_REPORT", f"{p['dir']}: report has no results", dir=p["dir"]))
        if summ["total"] != len(results) or sum(summ["counts"].values()) != len(results):
            problems.append(Problem("INVALID_REPORT", f"{p['dir']}: summary counts do not match the results",
                                    dir=p["dir"]))
        ids = [r["test_id"] for r in results]
        if len(ids) != len(set(ids)):
            problems.append(Problem("INVALID_REPORT", f"{p['dir']}: duplicate test IDs", dir=p["dir"]))
    return problems


def guard_evidence_consistency(plats: list[dict], ctx: dict) -> list[Problem]:
    problems = []
    for p in plats:
        rev_r = p["report"]["environment"]["lab_revision"].get("commit")
        rev_e = (p["environment_file"].get("lab_revision") or {}).get("commit")
        if rev_r != rev_e:
            problems.append(Problem("INCONSISTENT_EVIDENCE",
                                    f"{p['dir']}: environment.json commit {rev_e} != report commit {rev_r}",
                                    dir=p["dir"]))
        sha = p["ci"].get("GITHUB_SHA")
        if sha and rev_r and sha != rev_r:
            problems.append(Problem("INCONSISTENT_EVIDENCE",
                                    f"{p['dir']}: ci-run.json SHA {sha} != report commit {rev_r}", dir=p["dir"]))
        for pkg in ("numpy", "scipy"):
            fv, rv = p["freeze"].get(pkg), p["report"]["environment"]["packages"].get(pkg)
            if fv is not None and fv != rv:
                problems.append(Problem("INCONSISTENT_EVIDENCE",
                                        f"{p['dir']}: pip-freeze {pkg}=={fv} but the report ran with {rv}",
                                        dir=p["dir"]))
    return problems


def guard_platform_count(plats: list[dict], ctx: dict) -> list[Problem]:
    return [] if len(plats) >= 2 else [Problem("TOO_FEW_PLATFORMS", "a comparison needs at least two evidence directories")]


def guard_schema(plats: list[dict], ctx: dict) -> list[Problem]:
    versions = {p["report"]["schema_version"] for p in plats}
    if len(versions) > 1:
        return [Problem("SCHEMA_MISMATCH", f"reports use different schema versions: {sorted(versions)}")]
    if versions == {"dsp-lab.report/1"} and not ctx["allow_legacy"]:
        return [Problem("LEGACY_NOT_ALLOWED", "schema-1 reports carry no measurement configuration; compare them only "
                                              "with --allow-legacy-v1 --legacy-config VERSION")]
    return []


def guard_duplicates(plats: list[dict], ctx: dict) -> list[Problem]:
    tags = [_tag(p, ctx["mode"]) for p in plats]
    dups = sorted({t for t in tags if tags.count(t) > 1})
    return [Problem("DUPLICATE_PLATFORM", f"duplicate platform identifier {t!r}") for t in dups]


def guard_commits(plats: list[dict], ctx: dict) -> list[Problem]:
    problems = []
    revs = [p["report"]["environment"]["lab_revision"] for p in plats]
    for p, rv in zip(plats, revs):
        if not rv.get("commit"):
            problems.append(Problem("COMMIT_MISMATCH", f"{p['dir']}: report records no source commit", dir=p["dir"]))
        wt = rv.get("working_tree")
        if wt != "clean":
            problems.append(Problem("WORKING_TREE_MODIFIED",
                                    f"{p['dir']}: working tree {wt!r}; the commit does not identify the code",
                                    dir=p["dir"]))
    commits = {rv.get("commit") for rv in revs}
    if ctx["mode"] == "same-revision" and len(commits) > 1:
        problems.append(Problem("COMMIT_MISMATCH", f"same-revision comparison of different commits {sorted(map(str, commits))}; "
                                                   "use --mode version-regression to compare versions"))
    return problems


def guard_config(plats: list[dict], ctx: dict) -> list[Problem]:
    if ctx["legacy"]:
        return []
    problems = []
    mcs = [p["report"]["measurement_config"] for p in plats]
    ident = {(m["config_id"], m["version"], m["sha256"]) for m in mcs}
    if len(ident) > 1:
        problems.append(Problem("CONFIG_HASH_MISMATCH", f"different measurement configurations: {sorted(ident)}"))
        return problems
    for field in ("overrides", "settings", "source"):
        vals = {json.dumps(m[field], sort_keys=True) for m in mcs}
        if len(vals) > 1:
            problems.append(Problem("CONFIG_INCOMPATIBLE",
                                    f"same configuration hash but different {field} between reports"))
    return problems


def guard_method_metadata(plats: list[dict], ctx: dict) -> list[Problem]:
    """V-2: method revisions agree within each directory (environment.json, report, results, manifest)."""
    problems: list[Problem] = []
    legacy_dirs, unhashed = [], []
    for p in plats:
        d = p["dir"]
        reg_e = p["environment_file"].get("analyzer_methods") if isinstance(p["environment_file"], dict) else None
        reg_r = p["report"]["environment"].get("analyzer_methods")
        if reg_e is not None:
            problems += _registry_problems(reg_e, f"{d}/environment.json", d)
        if reg_r is not None:
            problems += _registry_problems(reg_r, f"{d}/validate-lab.json", d)
        if (reg_e is None) != (reg_r is None):
            problems.append(Problem("METHOD_METADATA_INCONSISTENT",
                                    f"{d}: analyzer_methods recorded in "
                                    f"{'environment.json' if reg_e is not None else 'the report'} only", dir=d))
        elif reg_e is not None and dict(reg_e) != dict(reg_r):
            diff = sorted(k for k in set(reg_e) | set(reg_r) if reg_e.get(k) != reg_r.get(k))
            problems.append(Problem("METHOD_METADATA_INCONSISTENT",
                                    f"{d}: environment.json and the report record different method revisions "
                                    f"for {diff}", dir=d,
                                    environment={k: reg_e.get(k) for k in diff}, report={k: reg_r.get(k) for k in diff}))
        elif reg_e is None:
            legacy_dirs.append(d)
        seen: dict[str, set] = {}
        for tid, m, rev in _embedded_pairs(p["report"]):
            if not isinstance(m, str) or not m.strip():
                problems.append(Problem("METHOD_REGISTRY_INVALID", f"{d}: {tid}: empty method identifier", dir=d))
                continue
            if not _supported_revision(rev):
                problems.append(Problem("METHOD_REGISTRY_INVALID",
                                        f"{d}: {tid}: {m}: unsupported embedded revision {rev!r}", dir=d))
                continue
            seen.setdefault(m, set()).add(rev)
            if isinstance(reg_r, dict) and m in reg_r and reg_r[m] != rev:
                problems.append(Problem("METHOD_METADATA_INCONSISTENT",
                                        f"{d}: {tid}: {m} revision {rev} embedded, registry records {reg_r[m]}",
                                        dir=d))
        for m, revs in sorted(seen.items()):
            if len(revs) > 1:
                problems.append(Problem("METHOD_REGISTRY_INVALID",
                                        f"{d}: method {m} embedded with several revisions {sorted(revs)}", dir=d))
        man = p.get("manifest")
        if man is None:
            continue
        name = Path(d).name
        commit = p["report"]["environment"]["lab_revision"].get("commit")
        if man.get("sha") and commit and man["sha"] != commit:
            problems.append(Problem("METHOD_METADATA_INCONSISTENT",
                                    f"{d}: manifest commit {man['sha']} != report commit {commit}", dir=d))
        hashes = {f["path"]: f.get("sha256") for f in man.get("files", []) if isinstance(f, dict) and "path" in f}
        if not hashes:
            unhashed.append(d)
        for fn in ("environment.json", "validate-lab.json"):
            want = hashes.get(f"{name}/{fn}")
            if hashes and want is None:
                problems.append(Problem("METHOD_METADATA_INCONSISTENT", f"{d}: manifest does not list {fn}", dir=d))
            elif want is not None and want not in p["sha256"][fn]:
                problems.append(Problem("METHOD_METADATA_INCONSISTENT",
                                        f"{d}/{fn}: content differs from the run manifest (SHA-256 {want[:12]}...)",
                                        dir=d))
        reg_m = (man.get("analyzer_methods") or {}).get(name) if isinstance(man.get("analyzer_methods"), dict) else None
        if reg_m is not None:
            problems += _registry_problems(reg_m, f"{Path(d).parent / 'MANIFEST.json'} ({name})", d)
            if isinstance(reg_r, dict) and dict(reg_m) != dict(reg_r):
                problems.append(Problem("METHOD_METADATA_INCONSISTENT",
                                        f"{d}: the run manifest records different method revisions", dir=d))
    if legacy_dirs:
        ctx["notes"].append("Method metadata (V-2): no analyzer method registry in environment.json or the report "
                            f"(legacy evidence) for {len(legacy_dirs)} director{'y' if len(legacy_dirs) == 1 else 'ies'}; "
                            "only embedded method fields were checked.")
    if unhashed:
        ctx["notes"].append("Method metadata (V-2): the run manifest records no file hashes (written before hashes "
                            "were added); it was not used.")
    return problems


def guard_methods(plats: list[dict], ctx: dict) -> list[Problem]:
    problems = []
    registries = [p["report"]["environment"].get("analyzer_methods") for p in plats]
    present = [r is not None for r in registries]
    if any(present) and not all(present):
        return [Problem("METHOD_REVISION_MISMATCH", "some reports record environment.analyzer_methods and others do not")]
    if all(present):
        if len({json.dumps(r, sort_keys=True) for r in registries}) > 1:
            problems.append(Problem("METHOD_REVISION_MISMATCH", "analyzer method registries differ",
                                    registries={p["dir"]: r for p, r in zip(plats, registries)}))
    else:
        ctx["notes"].append("Reports predate the analyzer method registry (LAB-M1-013); method compatibility was "
                            "checked from the tool version and the method fields embedded in results only.")
        if ctx["mode"] == "same-revision":
            tv = {p["report"]["tool"]["version"] for p in plats}
            if len(tv) > 1:
                problems.append(Problem("METHOD_REVISION_MISMATCH", f"different tool versions {sorted(tv)}"))
    emb = [_methods_embedded(p["report"]) for p in plats]
    ref = emb[0]
    for p, e in zip(plats[1:], emb[1:]):
        for tid, methods in ref.items():
            if tid in e and e[tid] != methods:
                problems.append(Problem("METHOD_REVISION_MISMATCH",
                                        f"{tid}: embedded methods {sorted(methods)} vs {sorted(e[tid])} in {p['dir']}",
                                        dir=p["dir"]))
    return problems


def guard_checks(plats: list[dict], ctx: dict) -> list[Problem]:
    """Per-check compatibility: presence, unit, tolerance definition, value statuses, expected values."""
    problems = []
    limit = float(ctx["platform"]["max_spread_fraction_of_tolerance"])
    tables = [checks(p["report"]) for p in plats]
    ref = tables[0]
    if ctx["mode"] == "same-revision":
        keys = set().union(*tables)
    else:
        keys = set(ref)
        ctx["added_checks"] = sorted({k for t in tables[1:] for k in t if k not in ref})
    for k in sorted(keys):
        rows = [t.get(k) for t in tables]
        if any(r is None for r in rows):
            problems.append(Problem("MISSING_CHECKS", f"{k[0]} / {k[1]} is missing in "
                                    + ", ".join(p["dir"] for p, r in zip(plats, rows) if r is None), check=list(k)))
            continue
        units = {r["unit"] for r in rows}
        if len(units) > 1:
            problems.append(Problem("UNIT_MISMATCH", f"{k[0]} / {k[1]}: units {sorted(units)}", check=list(k)))
        tols = [r.get("tolerance") or {} for r in rows]
        for field in ("kind", "unit", "profile", "category", "config_key"):
            vals = {json.dumps(t.get(field)) for t in tols}
            if len(vals) > 1:
                problems.append(Problem("TOLERANCE_MISMATCH", f"{k[0]} / {k[1]}: tolerance {field} differs "
                                        f"({sorted(vals)})", check=list(k)))
        tv = [t.get("value") for t in tols]
        if all(_num(v) for v in tv):
            scale = max(abs(float(v)) for v in tv)
            if max(abs(float(a) - float(b)) for a, b in itertools.combinations(tv, 2)) > BOUND_REL_EQUALITY * scale:
                problems.append(Problem("TOLERANCE_MISMATCH", f"{k[0]} / {k[1]}: tolerance bounds {tv} differ beyond "
                                        f"float64 rounding", check=list(k)))
        elif len({json.dumps(v) for v in tv}) > 1:
            problems.append(Problem("TOLERANCE_MISMATCH", f"{k[0]} / {k[1]}: tolerance bounds {tv}", check=list(k)))
        for which in ("measured", "expected"):
            st = {(r.get(which) or {}).get("value_status") for r in rows}
            if len(st) > 1:
                problems.append(Problem("VALUE_STATUS_MISMATCH", f"{k[0]} / {k[1]}: {which} value status {sorted(map(str, st))}",
                                        check=list(k)))
        ev = [(r.get("expected") or {}).get("value") for r in rows]
        if all(_num(v) for v in ev):
            spread = max(abs(float(a) - float(b)) for a, b in itertools.combinations(ev, 2))
            bound = _bound(rows[0])
            allowed = limit * bound if bound else 0.0
            if spread > allowed:
                problems.append(Problem("EXPECTED_MISMATCH", f"{k[0]} / {k[1]}: expected values {ev} differ by "
                                        f"{spread:.3g} (allowed {allowed:.3g})", check=list(k)))
        elif len({json.dumps(v) for v in ev}) > 1:
            problems.append(Problem("EXPECTED_MISMATCH", f"{k[0]} / {k[1]}: expected values {ev}", check=list(k)))
    return problems


GATE_STATUSES = ("valid", "restricted", "invalid")


def _gate_outcome(g: Any) -> tuple | None:
    """The comparable outcome of a gate record, or None when it is not well formed."""
    if not isinstance(g, dict) or g.get("status") not in GATE_STATUSES:
        return None
    claims, conds, perm = g.get("claims"), g.get("conditions"), g.get("permitted_claims")
    if not (isinstance(claims, dict) and isinstance(conds, list) and isinstance(perm, list)
            and all(isinstance(c, dict) and isinstance(c.get("code"), str) for c in conds)):
        return None
    return (g["status"], tuple(sorted(map(str, perm))), tuple(sorted(c["code"] for c in conds)),
            tuple(sorted((str(k), str(v)) for k, v in claims.items())), g.get("gate_revision"))


def guard_secondary_validity(plats: list[dict], ctx: dict) -> list[Problem]:
    """Review document 16: secondary-path results are compared only with their gate record, and the gate outcome
    must be identical on every platform (a platform difference in a withheld claim is not a numerical spread)."""
    problems: list[Problem] = []
    per: list[dict[str, tuple]] = []
    for p in plats:
        outcomes: dict[str, tuple] = {}
        for r in p["report"].get("results", []):
            m = r.get("measurements") if isinstance(r, dict) else None
            if not isinstance(m, dict) or "secondary_paths" not in m:
                continue
            o = _gate_outcome(m.get("secondary_paths_validity"))
            if o is None:
                problems.append(Problem("UNGATED_RESULT", f"{p['dir']}: {r.get('test_id')}: secondary-path result "
                                        "without a well-formed measurement-validity gate record", dir=p["dir"],
                                        test_id=r.get("test_id")))
            else:
                outcomes[str(r.get("test_id"))] = o
        per.append(outcomes)
    for tid in sorted(set().union(*per)) if per else []:
        vals = {json.dumps(o.get(tid), default=str) for o in per}
        if len(vals) > 1:
            problems.append(Problem("GATE_MISMATCH", f"{tid}: measurement-validity gate outcomes differ between "
                                    "platforms", test_id=tid, outcomes={p["dir"]: o.get(tid)
                                                                         for p, o in zip(plats, per)}))
    return problems


# Order matters: later guards assume the earlier ones passed. Tests mutate entries of
# this list to prove each guard is what rejects its fixture.
GUARDS: list[tuple[str, Callable[[list[dict], dict], list[Problem]]]] = [
    ("report_validity", guard_report_validity),
    ("evidence_consistency", guard_evidence_consistency),
    ("platform_count", guard_platform_count),
    ("schema", guard_schema),
    ("duplicates", guard_duplicates),
    ("commits", guard_commits),
    ("config", guard_config),
    ("method_metadata", guard_method_metadata),
    ("methods", guard_methods),
    ("secondary_validity", guard_secondary_validity),
    ("checks", guard_checks),
]
STRUCTURAL = {"report_validity", "evidence_consistency", "platform_count", "schema"}


def platform_settings(plats: list[dict], ctx: dict) -> dict:
    if ctx["legacy"]:
        sys.path.insert(0, str(ROOT / "src"))
        from dsp_lab import config
        cfg = config.load(ctx["legacy_config"])
        pn = cfg.get("platform_numerical")
        pn.pop("purpose", None)
        return {**pn, "source": f"--legacy-config {cfg.version} (sha256 {cfg.sha256[:12]}); schema-1 reports "
                                 "record no configuration, so its identity could not be verified"}
    pn = dict(plats[0]["report"]["measurement_config"]["settings"]["platform_numerical"])
    return {**pn, "source": "measurement_config recorded in the reports (identical on all platforms)"}


def check_compatibility(plats: list[dict], mode: str, allow_legacy: bool = False,
                        legacy_config: str | None = None) -> tuple[list[Problem], dict]:
    ctx: dict[str, Any] = {"mode": mode, "allow_legacy": allow_legacy and bool(legacy_config),
                           "legacy_config": legacy_config, "legacy": False, "notes": [], "added_checks": []}
    problems: list[Problem] = []
    for name, guard in GUARDS:
        if name not in STRUCTURAL and problems and any(pr["code"] in ("INVALID_REPORT", "SCHEMA_MISMATCH",
                                                                       "LEGACY_NOT_ALLOWED", "TOO_FEW_PLATFORMS")
                                                     for pr in problems):
            break
        if name == "config":
            ctx["legacy"] = plats[0]["report"]["schema_version"] == "dsp-lab.report/1"
        if name == "checks":
            if any(pr["code"].startswith("CONFIG") for pr in problems):
                break  # no trusted platform tolerance without a matching configuration
            ctx["platform"] = platform_settings(plats, ctx)
        problems += guard(plats, ctx)
        if name == "report_validity" and problems:
            break  # F-M2.1-A2: later guards read report fields that only a schema-valid report guarantees
    return problems, ctx


# ------------------------------------------------------------------ comparison

def compare(plats: list[dict], ctx: dict) -> dict:
    mode = ctx["mode"]
    tags = [_tag(p, mode) for p in plats]
    tables = [checks(p["report"]) for p in plats]
    # guard_checks has already rejected any missing check; the intersection keeps this
    # function total if that guard is ever disabled (mutation tests).
    keys = sorted(set(tables[0]).intersection(*tables[1:]))
    limit = float(ctx["platform"]["max_spread_fraction_of_tolerance"])
    verdict_mismatch, diffs = [], []
    identical = 0
    for k in keys:
        rows = [t[k] for t in tables]
        verdicts = [r["verdict"] for r in rows]
        if len(set(verdicts)) > 1:
            verdict_mismatch.append({"check": list(k), "verdicts": dict(zip(tags, verdicts))})
        nums = [r["measured"]["value"] for r in rows]
        if all(_num(v) for v in nums):
            if len(set(nums)) == 1:
                identical += 1
                continue
            a = max(abs(x - y) for x, y in itertools.combinations(nums, 2))
            scale = max(abs(v) for v in nums)
            bound = _bound(rows[0])
            diffs.append({"check": list(k), "max_abs_diff": a, "max_rel_diff": a / scale if scale else math.inf,
                          "diff_over_tolerance": (a / bound) if bound else None, "values": dict(zip(tags, nums))})
        elif len({json.dumps(v) for v in nums}) == 1:
            identical += 1
        else:
            diffs.append({"check": list(k), "max_abs_diff": None, "max_rel_diff": None, "diff_over_tolerance": None,
                          "values": dict(zip(tags, nums))})
    unbounded = [d for d in diffs if d["diff_over_tolerance"] is None]
    diffs.sort(key=lambda d: -(d["diff_over_tolerance"] if d["diff_over_tolerance"] is not None else math.inf))
    worst = max((d["diff_over_tolerance"] for d in diffs if d["diff_over_tolerance"] is not None), default=0.0)
    case_verdicts = [{r["test_id"]: r["verdict"] for r in p["report"]["results"]} for p in plats]
    if mode == "version-regression":
        ref_ids = set(case_verdicts[0])
        case_verdicts = [{k: v for k, v in cv.items() if k in ref_ids} for cv in case_verdicts]
    within = worst <= limit and not unbounded
    return {
        "platforms": tags,
        "checks_compared": len(keys),
        "checks_bitwise_identical": identical,
        "checks_differing": len(diffs),
        "differing_without_numeric_tolerance": [d["check"] for d in unbounded],
        "largest_cross_platform_difference_over_tolerance": worst,
        "spread_within_platform_tolerance": within,
        "verdict_mismatches": verdict_mismatch,
        "case_verdicts_equal": len({json.dumps(v, sort_keys=True) for v in case_verdicts}) == 1,
        "largest_differences": diffs[:25],
    }


def describe(plats: list[dict], mode: str) -> dict:
    return {
        "lab_commits": {_tag(p, mode): p["report"]["environment"]["lab_revision"].get("commit") for p in plats},
        "working_trees": {_tag(p, mode): p["report"]["environment"]["lab_revision"].get("working_tree") for p in plats},
        "environments": {_tag(p, mode): {
            "python": p["report"]["environment"]["python"]["version"],
            "numpy": p["report"]["environment"]["packages"]["numpy"],
            "scipy": p["report"]["environment"]["packages"]["scipy"],
            "os": f"{p['report']['environment']['platform']['system']} {p['report']['environment']['platform']['release']}",
            "runner_image": (f"{p['ci'].get('ImageOS')} {p['ci'].get('ImageVersion')}" if p["ci"] else "not CI"),
            "run_url": p["ci"].get("run_url")} for p in plats},
        "measurement_configs": {_tag(p, mode): {k: p["report"].get("measurement_config", {}).get(k)
                                                for k in ("version", "sha256")} for p in plats},
        "validate_lab_summary": {_tag(p, mode): p["report"]["summary"] for p in plats},
        "junit": {_tag(p, mode): p["junit"] for p in plats},
        "exit_codes": {_tag(p, mode): p["exit_codes"] for p in plats},
    }


def run(dirs: list[str], mode: str = "same-revision", allow_legacy: bool = False,
        legacy_config: str | None = None) -> tuple[int, dict]:
    """Exit code and output. Any unexpected exception is a coded rejection (INTERNAL_ERROR, exit 2), never exit 1,
    which means a compatible comparison that disagrees (F-M2.1-A2)."""
    try:
        return _run(dirs, mode, allow_legacy, legacy_config)
    except Exception as exc:  # noqa: BLE001 - fail closed with a stable code
        return 2, {"mode": mode, "inputs": [str(d) for d in dirs], "status": "incompatible",
                   "problems": [Problem("INTERNAL_ERROR", f"comparator raised {type(exc).__name__}: {exc}; nothing "
                                                          "was compared", exception=type(exc).__name__)]}


def _run(dirs: list[str], mode: str, allow_legacy: bool, legacy_config: str | None) -> tuple[int, dict]:
    if mode not in MODES:
        return 2, {"status": "incompatible", "problems": [Problem("INVALID_REPORT", f"unknown mode {mode!r}")]}
    plats, problems = [], []
    for d in dirs:
        p, pr = load(Path(d))
        problems += pr
        if p is not None:
            plats.append(p)
    out: dict[str, Any] = {"mode": mode, "inputs": [str(d) for d in dirs]}
    if problems:
        out.update(status="incompatible", problems=problems)
        return 2, out
    problems, ctx = check_compatibility(plats, mode, allow_legacy, legacy_config)
    out["notes"] = ctx["notes"]
    if problems:
        out.update(status="incompatible", problems=problems)
        return 2, out
    summary = compare(plats, ctx)
    out.update(describe(plats, mode))
    out.update(summary)
    out["platform_numerical_settings"] = ctx["platform"]
    out["checks_only_in_newer_evidence"] = [list(k) for k in ctx.get("added_checks", [])]
    ok = summary["case_verdicts_equal"] and not summary["verdict_mismatches"] and summary["spread_within_platform_tolerance"]
    out["status"] = "compatible; " + ("agreement within platform tolerance" if ok else "DISAGREEMENT")
    out["problems"] = []
    return (0 if ok else 1), out


def markdown(out: dict, code: int) -> str:
    md = ["# Cross-platform comparison (LAB-M1-008, LAB-M1-013)", "",
          f"Mode: `{out['mode']}`. Status: **{out['status']}** (exit code {code}).", ""]
    if out.get("problems"):
        md += ["Comparison rejected; no numerical comparison was made.", "", "| Code | Problem |", "|---|---|"]
        md += [f"| {p['code']} | {p['message']} |" for p in out["problems"][:50]]
        if len(out["problems"]) > 50:
            md.append(f"| ... | {len(out['problems']) - 50} more in the JSON output |")
        return "\n".join(md) + "\n"
    md += ["| Platform | lab commit | Python | NumPy | SciPy | OS / runner image | validate-lab | pytest (tests/fail/err/skip) | exit codes |",
           "|---|---|---|---|---|---|---|---|---|"]
    for t in out["platforms"]:
        e, s, j = out["environments"][t], out["validate_lab_summary"][t], out["junit"][t]
        md.append(f"| {t} | `{(out['lab_commits'][t] or '')[:10]}` | {e['python']} | {e['numpy']} | {e['scipy']} | "
                  f"{e['os']} / {e['runner_image']} | {s['counts']['PASS']}/{s['total']} PASS, exit {s['exit_code']} | "
                  f"{j['tests']}/{j['failures']}/{j['errors']}/{j['skipped']} | {out['exit_codes'][t]} |")
    pn = out["platform_numerical_settings"]
    md += ["", f"- Measurement configuration: {json.dumps(out['measurement_configs'][out['platforms'][0]])} "
               f"(identical on all platforms)." if out["measurement_configs"][out["platforms"][0]]["sha256"] else
           "- Measurement configuration: not recorded (schema-1 legacy evidence).",
           f"- Platform tolerance source: {pn['source']}.",
           f"- Checks compared: {out['checks_compared']}; bitwise identical measured values: "
           f"{out['checks_bitwise_identical']}; differing: {out['checks_differing']}.",
           f"- Case verdicts identical: {out['case_verdicts_equal']}; check-level verdict mismatches: "
           f"{len(out['verdict_mismatches'])}.",
           f"- Largest spread of a measured value as a fraction of that check's tolerance: "
           f"{out['largest_cross_platform_difference_over_tolerance']:.3g} (limit "
           f"{pn['max_spread_fraction_of_tolerance']}: {'within' if out['spread_within_platform_tolerance'] else 'EXCEEDED'})."]
    if out["differing_without_numeric_tolerance"]:
        md.append(f"- Differing values without a numeric tolerance (count as exceeding): "
                  f"{out['differing_without_numeric_tolerance']}")
    for n in out.get("notes", []):
        md.append(f"- Note: {n}")
    if out.get("checks_only_in_newer_evidence"):
        md.append(f"- Checks only in newer evidence (not compared): {len(out['checks_only_in_newer_evidence'])}")
    md += ["", "| Test ID | Check | max abs diff | diff / tolerance | max rel diff |", "|---|---|---|---|---|"]
    for d in out["largest_differences"]:
        a = "n/a" if d["max_abs_diff"] is None else f"{d['max_abs_diff']:.3g}"
        r = "n/a" if d["max_rel_diff"] is None else f"{d['max_rel_diff']:.3g}"
        f = "n/a" if d["diff_over_tolerance"] is None else f"{d['diff_over_tolerance']:.3g}"
        md.append(f"| `{d['check'][0]}` | {d['check'][1]} | {a} | {f} | {r} |")
    md += ["", "Evidence directories: " + ", ".join(f"`{d}`" for d in out["inputs"])]
    return "\n".join(md) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Compare DSP-Lab evidence across platforms (exit 0 agree, 1 disagree, 2 incompatible)")
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--out", required=True, help="output stem: writes <stem>.json and <stem>.md")
    ap.add_argument("--mode", choices=MODES, default="same-revision")
    ap.add_argument("--allow-legacy-v1", action="store_true", help="allow schema-1 (pre-configuration) reports")
    ap.add_argument("--legacy-config", metavar="VERSION",
                    help="built-in configuration whose platform_numerical settings apply to schema-1 reports")
    a = ap.parse_args(argv)
    code, out = run(a.dirs, a.mode, a.allow_legacy_v1, a.legacy_config)
    try:
        text = markdown(out, code)
    except Exception as exc:  # noqa: BLE001 - the rejection is still written, with a stable code
        code = 2
        out = {**out, "status": "incompatible", "problems": list(out.get("problems") or []) + [
            Problem("INTERNAL_ERROR", f"markdown rendering raised {type(exc).__name__}: {exc}")]}
        text = markdown({k: v for k, v in out.items() if k in ("mode", "status", "problems", "inputs")}, code)
    stem = Path(a.out)
    stem.parent.mkdir(parents=True, exist_ok=True)
    stem.with_suffix(".json").write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")
    stem.with_suffix(".md").write_text(text, encoding="utf-8")
    print("\n".join(text.splitlines()[:14]))
    return code


if __name__ == "__main__":
    sys.exit(main())
