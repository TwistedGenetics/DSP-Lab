"""Product validation manifests: ``tg.product-validation/1`` (V1.0 direction s6; contract
``docs/integration/PRODUCT_VALIDATION_INTERFACE_V1.md``).

One manifest per product build validated with DSP-Lab. The validator is standard library only (the installed lab
needs no JSON-schema package) and checks two layers:

* structure: required members, types, enumerations, patterns (the same rules as the published JSON Schema
  ``dsp_lab/schemas/product-validation-1.schema.json``, which tests check against this validator);
* rules that a schema cannot express: the engineering status is derived from the results and must equal the
  declared one (a partial result is never PASS; missing data never passes); the four decisions stay apart (a release
  approval needs verified acceptance and owner authorisation; verified acceptance needs a complete PASS); heritage
  engines are never under the transparent profile P1; native performance is never claimed without measured metrics;
  an uncertainty budget needs a validated domain; every result's evidence is listed and, with an evidence root, every
  listed hash is recomputed; a known measurement configuration must carry its released hash;
* a supplied PASS never stands over failed or missing evidence (F-V1-6): a PASS result needs evidence, PASS needs
  every listed evidence file verified under an evidence root, and a result whose evidence is a DSP-Lab report is
  judged by the more conservative of the two verdicts (a different declared verdict is an error).

``tg.product-validation/0`` (the round 17 candidate) is read for compatibility: structure only, never an acceptance
status, and ``migrate_v0`` turns it into a /1 draft that lists what is missing.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any

SCHEMA_V1, SCHEMA_V0 = "tg.product-validation/1", "tg.product-validation/0"
READABLE = (SCHEMA_V0, SCHEMA_V1)
PROFILES = ("P1", "P2", "P3", "P4")
HERITAGE_PROFILES = ("P2", "P3")
PLATFORM_CLASSES = ("desktop-app", "plugin", "standalone-device", "firmware", "web")
LABELS = ("verified", "inferred", "unknown")
DECISION_STATES = ("none", "pending", "given", "refused")
DECISIONS = ("engineering_recommendation", "verified_acceptance", "owner_authorisation", "release_approval")
VERDICTS = ("PASS", "FAIL", "ERROR", "SKIP", "NOT_RUN", "UNSUPPORTED")
STATUSES = ("PASS", "FAIL", "ERROR", "INCOMPLETE", "NOT_EVALUATED")
STIMULUS_KINDS = ("closed-form", "reference-render", "capture")
NATIVE_STATES = ("not_measured", "measured", "not_applicable")
NATIVE_METRICS = ("cpu_median_percent", "cpu_p95_percent", "cpu_p99_percent", "cpu_max_percent", "missed_deadlines",
                  "underruns", "peak_memory_bytes")
UNCERTAINTY = ("not_estimated", "statistical_only", "budget")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
REPO = re.compile(r"^TwistedGenetics/[A-Za-z0-9._-]+$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class _V:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def err(self, path: str, msg: str) -> None:
        self.errors.append(f"{path}: {msg}")

    def obj(self, d: Any, path: str, required: tuple[str, ...], allowed: tuple[str, ...]) -> bool:
        if not isinstance(d, dict):
            self.err(path, "must be an object")
            return False
        for k in required:
            if k not in d:
                self.err(path, f"missing required member '{k}'")
        for k in d:
            if k not in allowed:
                self.err(path, f"unknown member '{k}'")
        return True

    def string(self, d: dict, k: str, path: str, *, pattern: re.Pattern | None = None, enum: tuple = (),
               required: bool = True) -> None:
        if k not in d:
            if required:
                self.err(path, f"missing required member '{k}'")
            return
        v = d[k]
        if not isinstance(v, str) or not v:
            self.err(f"{path}.{k}", "must be a non-empty string")
        elif enum and v not in enum:
            self.err(f"{path}.{k}", f"{v!r} not one of {list(enum)}")
        elif pattern is not None and not pattern.match(v):
            self.err(f"{path}.{k}", f"{v!r} does not match {pattern.pattern}")

    def array(self, d: dict, k: str, path: str, *, min_items: int = 0, required: bool = True) -> list:
        if k not in d:
            if required:
                self.err(path, f"missing required member '{k}'")
            return []
        v = d[k]
        if not isinstance(v, list):
            self.err(f"{path}.{k}", "must be an array")
            return []
        if len(v) < min_items:
            self.err(f"{path}.{k}", f"needs at least {min_items} item(s)")
        return v

    def integer(self, d: dict, k: str, path: str, *, minimum: int = 0, required: bool = True) -> None:
        if k not in d:
            if required:
                self.err(path, f"missing required member '{k}'")
            return
        v = d[k]
        if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
            self.err(f"{path}.{k}", f"must be an integer >= {minimum}")


# ------------------------------------------------------------------ structure

def _decision(v: _V, d: Any, path: str) -> None:
    if v.obj(d, path, ("state",), ("state", "by", "reference", "date")):
        v.string(d, "state", path, enum=DECISION_STATES)
        for k in ("by", "reference"):
            v.string(d, k, path, required=False)
        v.string(d, "date", path, pattern=DATE, required=False)


def _structure_v1(v: _V, m: dict) -> None:
    top = ("schema_version", "product", "build", "engines", "measurement", "stimuli", "regression", "evidence",
           "native_performance", "uncertainty", "acceptance", "decisions")
    v.obj(m, "$", top, top + ("unsupported_conditions", "limitations", "migrated_from", "notes"))
    p = m.get("product")
    if v.obj(p, "$.product", ("name", "repository", "platform_class"),
             ("name", "repository", "platform_class", "release_schedule")):
        v.string(p, "name", "$.product")
        v.string(p, "repository", "$.product", pattern=REPO)
        v.string(p, "platform_class", "$.product", enum=PLATFORM_CLASSES)
        v.string(p, "release_schedule", "$.product", enum=("independent",), required=False)
    b = m.get("build")
    if v.obj(b, "$.build", ("source_commit", "label", "dsp_lab"), ("source_commit", "label", "shared_engines",
                                                                    "dsp_lab")):
        v.string(b, "source_commit", "$.build", pattern=COMMIT)
        v.string(b, "label", "$.build")
        for i, e in enumerate(v.array(b, "shared_engines", "$.build", required=False)):
            if v.obj(e, f"$.build.shared_engines[{i}]", ("name", "version"), ("name", "version", "source_commit")):
                v.string(e, "name", f"$.build.shared_engines[{i}]")
                v.string(e, "version", f"$.build.shared_engines[{i}]")
                v.string(e, "source_commit", f"$.build.shared_engines[{i}]", pattern=COMMIT, required=False)
        dl = b.get("dsp_lab")
        if v.obj(dl, "$.build.dsp_lab", ("version", "commit"), ("version", "commit")):
            v.string(dl, "version", "$.build.dsp_lab")
            v.string(dl, "commit", "$.build.dsp_lab", pattern=COMMIT)
    for i, e in enumerate(v.array(m, "engines", "$", min_items=1)):
        path = f"$.engines[{i}]"
        if v.obj(e, path, ("engine", "version", "profile", "heritage", "intentional_characteristics"),
                 ("engine", "version", "source_commit", "profile", "heritage", "intentional_characteristics",
                  "options")):
            v.string(e, "engine", path)
            v.string(e, "version", path)
            v.string(e, "source_commit", path, pattern=COMMIT, required=False)
            v.string(e, "profile", path, enum=PROFILES)
            if "heritage" in e and not isinstance(e["heritage"], bool):
                v.err(f"{path}.heritage", "must be true or false")
            for k in ("intentional_characteristics", "options"):
                for j, s in enumerate(v.array(e, k, path, required=k == "intentional_characteristics")):
                    if not isinstance(s, str) or not s:
                        v.err(f"{path}.{k}[{j}]", "must be a non-empty string")
    ms = m.get("measurement")
    if v.obj(ms, "$.measurement", ("configuration_version", "configuration_sha256"),
             ("configuration_version", "configuration_sha256", "notes")):
        v.string(ms, "configuration_version", "$.measurement", pattern=re.compile(r"^\d+\.\d+\.\d+$"))
        v.string(ms, "configuration_sha256", "$.measurement", pattern=SHA256)
    for i, s in enumerate(v.array(m, "stimuli", "$", min_items=1)):
        path = f"$.stimuli[{i}]"
        if v.obj(s, path, ("id", "kind"), ("id", "kind", "sha256", "collection", "description")):
            v.string(s, "id", path)
            v.string(s, "kind", path, enum=STIMULUS_KINDS)
            v.string(s, "sha256", path, pattern=SHA256, required=False)
            v.string(s, "collection", path, required=False)
    r = m.get("regression")
    if v.obj(r, "$.regression", ("reference_collections", "results"), ("reference_collections", "results")):
        for i, c in enumerate(v.array(r, "reference_collections", "$.regression")):
            path = f"$.regression.reference_collections[{i}]"
            if v.obj(c, path, ("name", "version", "count", "immutable", "passed", "failed", "not_run"),
                     ("name", "version", "count", "immutable", "passed", "failed", "not_run")):
                v.string(c, "name", path)
                v.string(c, "version", path)
                for k in ("count", "passed", "failed", "not_run"):
                    v.integer(c, k, path)
                if c.get("immutable") is not True:
                    v.err(f"{path}.immutable", "a reference collection must be immutable (true)")
        for i, t in enumerate(v.array(r, "results", "$.regression")):
            path = f"$.regression.results[{i}]"
            if v.obj(t, path, ("test_id", "verdict"), ("test_id", "engine", "verdict", "evidence", "note")):
                v.string(t, "test_id", path)
                v.string(t, "verdict", path, enum=VERDICTS)
                v.string(t, "engine", path, required=False)
                v.string(t, "evidence", path, required=False)
    for i, u in enumerate(v.array(m, "unsupported_conditions", "$", required=False)):
        path = f"$.unsupported_conditions[{i}]"
        if v.obj(u, path, ("id", "condition"), ("id", "condition", "engine")):
            v.string(u, "id", path)
            v.string(u, "condition", path)
    un = m.get("uncertainty")
    if v.obj(un, "$.uncertainty", ("status",), ("status", "domain_reference")):
        v.string(un, "status", "$.uncertainty", enum=UNCERTAINTY)
        v.string(un, "domain_reference", "$.uncertainty", required=False)
    np_ = m.get("native_performance")
    if v.obj(np_, "$.native_performance", ("state", "label"),
             ("state", "label", "platforms", "sample_rates_hz", "buffer_sizes", "metrics", "evidence")):
        v.string(np_, "state", "$.native_performance", enum=NATIVE_STATES)
        v.string(np_, "label", "$.native_performance", enum=LABELS)
        if "metrics" in np_:
            if v.obj(np_["metrics"], "$.native_performance.metrics", NATIVE_METRICS, NATIVE_METRICS):
                for k in NATIVE_METRICS:
                    x = np_["metrics"].get(k)
                    if k in np_["metrics"] and (isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0):
                        v.err(f"$.native_performance.metrics.{k}", "must be a number >= 0")
    for i, e in enumerate(v.array(m, "evidence", "$", min_items=1)):
        path = f"$.evidence[{i}]"
        if v.obj(e, path, ("path", "sha256", "label"), ("path", "sha256", "label")):
            v.string(e, "path", path)
            v.string(e, "sha256", path, pattern=SHA256)
            v.string(e, "label", path, enum=LABELS)
    a = m.get("acceptance")
    if v.obj(a, "$.acceptance", ("status", "basis"), ("status", "basis", "scope")):
        v.string(a, "status", "$.acceptance", enum=STATUSES)
        v.string(a, "basis", "$.acceptance")
    d = m.get("decisions")
    if v.obj(d, "$.decisions", DECISIONS, DECISIONS):
        for k in DECISIONS:
            if k in d:
                _decision(v, d[k], f"$.decisions.{k}")
    for i, s in enumerate(v.array(m, "limitations", "$", required=False)):
        if not isinstance(s, str) or not s:
            v.err(f"$.limitations[{i}]", "must be a non-empty string")


# ------------------------------------------------------------------ rules

def derive_status(m: dict, *, evidence_verified: bool = True, report_verdicts: dict[int, str] | None = None) -> str:
    """The engineering status the results support: FAIL if anything failed; ERROR if anything errored; INCOMPLETE if
    anything was skipped, not run or unsupported, or a collection is not fully accounted for; NOT_EVALUATED if there
    is no result at all; PASS only when every result and every collection member passed.

    F-V1-6 (V1.0 RC1 final direction s6: a supplied PASS label never overrides failed or missing evidence): a PASS
    result that cites no evidence is INCOMPLETE; nothing is PASS unless the evidence was verified
    (``evidence_verified``: every listed file found under the evidence root with its hash); and where a result's
    evidence is a verified DSP-Lab report, the more conservative of the report's verdict and the declared one
    (``report_verdicts``, by result index) is used: evidence can lower a declared verdict, never raise it."""
    r = m.get("regression") or {}
    rv = report_verdicts or {}
    raw = r.get("results", []) if isinstance(r.get("results", []), list) else []
    results = [(rv.get(i, t.get("verdict")), t) for i, t in enumerate(raw) if isinstance(t, dict)]
    colls = [c for c in r.get("reference_collections", []) if isinstance(c, dict)]
    verdicts = [v for v, _ in results]
    if not verdicts and not colls:
        return "NOT_EVALUATED"

    def n(c: dict, k: str) -> int:
        x = c.get(k, 0)
        return x if isinstance(x, int) and not isinstance(x, bool) else 0
    if "FAIL" in verdicts or any(n(c, "failed") for c in colls):
        return "FAIL"
    if "ERROR" in verdicts:
        return "ERROR"
    if (any(x in verdicts for x in ("SKIP", "NOT_RUN", "UNSUPPORTED")) or any(
            n(c, "not_run") or n(c, "passed") + n(c, "failed") + n(c, "not_run") != n(c, "count") or not n(c, "count")
            for c in colls)):
        return "INCOMPLETE"
    if any(v == "PASS" and not t.get("evidence") for v, t in results) or not evidence_verified:
        return "INCOMPLETE"
    return "PASS"


def report_verdict(data: bytes) -> str | None:
    """The verdict of a DSP-Lab JSON report (``tool.name`` "dsp-lab", ``summary.overall``), or None when the file is
    not one. PASS only when at least one check passed (a report of measurements alone is not a pass); FAIL and ERROR
    as reported; anything else NOT_RUN."""
    try:
        rep = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not (isinstance(rep, dict) and isinstance(rep.get("tool"), dict) and rep["tool"].get("name") == "dsp-lab"
            and isinstance(rep.get("summary"), dict)):
        return None
    s = rep["summary"]
    counts = s.get("counts") if isinstance(s.get("counts"), dict) else {}
    passed = counts.get("PASS", 0)
    if s.get("overall") == "PASS":
        return "PASS" if isinstance(passed, int) and not isinstance(passed, bool) and passed > 0 else "NOT_RUN"
    return s.get("overall") if s.get("overall") in ("FAIL", "ERROR") else "NOT_RUN"


def _evidence_v1(v: _V, m: dict, evidence_root: Path | None) -> tuple[bool, dict[int, str]]:
    """Every referenced evidence path is listed; with an evidence root, every listed file is found under it with its
    hash. Returns (all evidence verified, verdicts of results whose verified evidence is a DSP-Lab report)."""
    np_ = m.get("native_performance") if isinstance(m.get("native_performance"), dict) else {}
    listed = {e.get("path"): e for e in (m.get("evidence") or []) if isinstance(e, dict)}
    raw = (m.get("regression") or {}).get("results") or []
    needed = [t.get("evidence") for t in raw if isinstance(t, dict)]
    needed.append(np_.get("evidence"))
    n_err = len(v.errors)
    for pth in needed:
        if pth and pth not in listed:
            v.err("$.evidence", f"{pth!r} is referenced but not listed with its hash")
    verified: dict[str, bytes] = {}
    if evidence_root is None:
        v.warnings.append("evidence hashes not recomputed (no evidence root given): the derived status is never PASS "
                          "without verified evidence")
    else:
        for pth, e in listed.items():
            f = (evidence_root / str(pth)).resolve()
            if evidence_root.resolve() not in (f, *f.parents):
                v.err(f"$.evidence[{pth}]", "path leaves the evidence root")
            elif not f.is_file():
                v.err(f"$.evidence[{pth}]", "file not found under the evidence root")
            elif hashlib.sha256(data := f.read_bytes()).hexdigest() != e.get("sha256"):
                v.err(f"$.evidence[{pth}]", "SHA-256 differs from the manifest")
            else:
                verified[pth] = data
    ok = evidence_root is not None and len(v.errors) == n_err
    reports: dict[int, str] = {}
    for i, t in enumerate(raw):
        if isinstance(t, dict) and t.get("evidence") in verified:
            rep = report_verdict(verified[t["evidence"]])
            if rep is not None:
                rank = {"FAIL": 0, "ERROR": 1, "SKIP": 2, "NOT_RUN": 2, "UNSUPPORTED": 2, "PASS": 3}
                # the more conservative of the two: evidence lowers a declared verdict, never raises it
                reports[i] = min((rep, t.get("verdict")), key=lambda x: rank.get(x, 3))
                if rep != t.get("verdict"):
                    v.err(f"$.regression.results[{i}].verdict", f"declared {t.get('verdict')} but its DSP-Lab evidence "
                                                                f"{t['evidence']!r} reports {rep}")
    return ok, reports


def _rules_v1(v: _V, m: dict, evidence_root: Path | None) -> str:
    evidence_ok, reports = _evidence_v1(v, m, evidence_root)
    derived = derive_status(m, evidence_verified=evidence_ok, report_verdicts=reports)
    a = m.get("acceptance") if isinstance(m.get("acceptance"), dict) else {}
    if a.get("status") in STATUSES and a.get("status") != derived:
        unbacked = any(isinstance(t, dict) and t.get("verdict") == "PASS" and not t.get("evidence")
                       for t in (m.get("regression") or {}).get("results") or [])
        why = ("a PASS result needs its evidence" if derived == "INCOMPLETE" and unbacked else
               "PASS needs every evidence file verified under the evidence root"
               if derived == "INCOMPLETE" and not evidence_ok else "a partial or failed result is never PASS")
        v.err("$.acceptance.status", f"declared {a.get('status')} but the results give {derived} ({why})")
    d = m.get("decisions") if isinstance(m.get("decisions"), dict) else {}
    st = {k: (d.get(k) or {}).get("state") if isinstance(d.get(k), dict) else None for k in DECISIONS}
    for k in DECISIONS:
        dk = d.get(k) if isinstance(d.get(k), dict) else {}
        if dk.get("state") in ("given", "refused") and not (dk.get("by") and dk.get("date") and dk.get("reference")):
            v.err(f"$.decisions.{k}", f"a decision that is {dk.get('state')} needs 'by', 'date' and 'reference'")
    if st["verified_acceptance"] == "given" and derived != "PASS":
        v.err("$.decisions.verified_acceptance", f"given while the results give {derived}: a partial or failed result "
                                                 "cannot be accepted as complete")
    if st["release_approval"] == "given" and not (st["verified_acceptance"] == "given"
                                                  and st["owner_authorisation"] == "given"):
        v.err("$.decisions.release_approval", "given without both verified acceptance and owner authorisation")
    for i, e in enumerate(m.get("engines") or []):
        if isinstance(e, dict) and e.get("heritage") is True and e.get("profile") not in HERITAGE_PROFILES:
            v.err(f"$.engines[{i}].profile", f"heritage engine under {e.get('profile')}: heritage engines are judged "
                                             "only under P2 or P3, never by transparent thresholds")
        if isinstance(e, dict) and e.get("profile") in HERITAGE_PROFILES and e.get("heritage") is False:
            v.err(f"$.engines[{i}].heritage", f"profile {e.get('profile')} is a heritage profile: heritage must be true")
    names = {e.get("engine") for e in (m.get("engines") or []) if isinstance(e, dict)}
    for i, t in enumerate((m.get("regression") or {}).get("results") or []):
        if isinstance(t, dict) and t.get("engine") is not None and t.get("engine") not in names:
            v.err(f"$.regression.results[{i}].engine", f"{t.get('engine')!r} is not a declared engine")
    for i, s in enumerate(m.get("stimuli") or []):
        if isinstance(s, dict) and s.get("kind") in ("reference-render", "capture") and "sha256" not in s \
                and "collection" not in s:
            v.err(f"$.stimuli[{i}]", "a render or capture is identified by its sha256 or its collection")
    np_ = m.get("native_performance") if isinstance(m.get("native_performance"), dict) else {}
    if np_.get("state") == "measured":
        if np_.get("label") == "unknown" or "metrics" not in np_ or "evidence" not in np_:
            v.err("$.native_performance", "measured performance needs metrics, evidence and a verified or inferred "
                                          "label")
    elif "metrics" in np_:
        v.err("$.native_performance.metrics", f"metrics given while the state is {np_.get('state')}: never claimed "
                                              "without a measurement")
    if np_.get("state") == "not_measured" and np_.get("label") != "unknown":
        v.err("$.native_performance.label", "not measured: the label is 'unknown'")
    un = m.get("uncertainty") if isinstance(m.get("uncertainty"), dict) else {}
    if un.get("status") == "budget" and not un.get("domain_reference"):
        v.err("$.uncertainty", "an uncertainty budget needs the reference of its validated domain")
    ms = m.get("measurement") if isinstance(m.get("measurement"), dict) else {}
    ver = ms.get("configuration_version")
    if isinstance(ver, str):
        try:
            from dsp_lab import config
            known = config.load(ver)
        except Exception:                                                   # noqa: BLE001 - not a released version
            v.warnings.append(f"measurement configuration {ver} is not a configuration of this DSP-Lab; hash not "
                              "checked")
        else:
            if ms.get("configuration_sha256") != known.sha256:
                v.err("$.measurement.configuration_sha256", f"differs from the released hash of {ver} "
                                                            f"({known.sha256})")
    return derived


def _structure_v0(v: _V, m: dict) -> None:
    for k in ("schema_version", "product", "build", "engines", "stimuli", "regression", "evidence", "decisions"):
        if k not in m:
            v.err("$", f"missing required member '{k}'")
    for i, e in enumerate(m.get("engines") or []):
        if isinstance(e, dict) and e.get("profile") not in PROFILES:
            v.err(f"$.engines[{i}].profile", f"{e.get('profile')!r} not one of {list(PROFILES)}")
    for i, c in enumerate((m.get("regression") or {}).get("reference_collections") or []):
        if isinstance(c, dict) and c.get("immutable") is not True:
            v.err(f"$.regression.reference_collections[{i}].immutable", "must be true")
    for i, e in enumerate(m.get("evidence") or []):
        if isinstance(e, dict) and not SHA256.match(str(e.get("sha256", ""))):
            v.err(f"$.evidence[{i}].sha256", "not a SHA-256")
    for k in DECISIONS:
        if not isinstance((m.get("decisions") or {}).get(k), dict) or "state" not in m["decisions"][k]:
            v.err(f"$.decisions.{k}", "missing its state")
    v.warnings.append(f"{SCHEMA_V0} is the superseded round 17 candidate: structure only, no engineering status; "
                      "migrate it with `dsp-lab-product migrate`")


def validate(manifest: Any, evidence_root: str | Path | None = None) -> dict[str, Any]:
    """Validate a manifest (a dict, or a path to its JSON). Returns ``{"valid", "schema_version", "derived_status",
    "errors", "warnings"}``. Unknown schema versions are invalid."""
    v, root = _V(), (Path(evidence_root) if evidence_root is not None else None)
    if isinstance(manifest, (str, Path)):
        manifest = json.loads(Path(manifest).read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        return {"valid": False, "schema_version": None, "derived_status": None, "errors": ["$: not an object"],
                "warnings": []}
    sv = manifest.get("schema_version")
    derived = None
    if sv == SCHEMA_V1:
        _structure_v1(v, manifest)
        derived = _rules_v1(v, manifest, root)
    elif sv == SCHEMA_V0:
        _structure_v0(v, manifest)
    else:
        v.err("$.schema_version", f"{sv!r} is not readable here; readable: {list(READABLE)}")
    return {"valid": not v.errors, "schema_version": sv, "derived_status": derived, "errors": v.errors,
            "warnings": v.warnings}


def migrate_v0(m0: dict) -> tuple[dict, list[str]]:
    """A /0 manifest as a /1 DRAFT plus the list of members to complete. Nothing is invented: unknown values are left
    out (so the draft is invalid until completed), counts not recorded in /0 are not assumed."""
    m = copy.deepcopy(m0)
    todo: list[str] = []
    m["schema_version"] = SCHEMA_V1
    m["migrated_from"] = SCHEMA_V0
    b = m.setdefault("build", {})
    if "dsp_lab_commit" in b:
        b["dsp_lab"] = {"commit": b.pop("dsp_lab_commit")}
        todo.append("$.build.dsp_lab.version")
    else:
        todo.append("$.build.dsp_lab")
    for i, e in enumerate(m.get("engines", [])):
        todo.append(f"$.engines[{i}].version")
        e.setdefault("heritage", e.get("profile") in HERITAGE_PROFILES)
    todo.append("$.measurement (configuration_version, configuration_sha256)")
    r = m.setdefault("regression", {})
    tests = r.pop("tests", [])
    r["results"] = []
    if tests:
        todo.append(f"$.regression.results (verdicts for {len(tests)} named test(s): {', '.join(tests)})")
    for i, c in enumerate(r.get("reference_collections", [])):
        for k in ("failed", "not_run"):
            if k not in c:
                todo.append(f"$.regression.reference_collections[{i}].{k}")
    m["acceptance"] = {"status": "NOT_EVALUATED", "basis": "migrated from tg.product-validation/0: no result was "
                       "recorded per test; the status is derived again once the results are completed"}
    np_ = m.setdefault("native_performance", {"state": "not_measured", "label": "unknown"})
    np_.setdefault("label", "unknown")
    m.setdefault("uncertainty", {"status": "not_estimated"})
    return m, todo


def schema_path() -> Path:
    return Path(__file__).resolve().parents[1] / "schemas" / "product-validation-1.schema.json"
