"""LAB-M1-013: the cross-platform comparator rejects incompatible evidence.

Positive fixtures are the committed CI evidence. Negative fixtures are copies of it
with exactly one defect each. Mutation tests disable one guard at a time and show
that the corresponding defect is then no longer rejected for that reason, so each
negative test depends on the guard it is meant to exercise."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path
from typing import Callable

import pytest

REPO = Path(__file__).resolve().parents[2]
FINAL = REPO / "ci-evidence" / "run-46461359176-fc6cf25e823c71c442b27934051f2e9a8fc2b979"
LEGACY = REPO / "ci-evidence" / "run-46443199131-614ab9054a2ce95536d663688dadac5842984917"
PLATFORMS = ("m1-results-macos-arm64", "m1-results-windows-x64", "m1-results-linux-x64")


def _module():
    spec = importlib.util.spec_from_file_location("compare_platforms",
                                                  REPO / "scripts" / "review" / "compare_platforms.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def cp():
    return _module()


def _earlier_run() -> Path:
    runs = sorted(REPO.glob("ci-evidence/run-46459908321-*"))
    assert runs, "evidence of run 46459908321 expected"
    return runs[0]


def _copy(tmp_path: Path, src: Path = FINAL) -> list[Path]:
    out = []
    for name in PLATFORMS:
        dst = tmp_path / src.name / name
        shutil.copytree(src / name, dst)
        out.append(dst)
    return out


def _edit_report(d: Path, fn: Callable[[dict], None]) -> None:
    p = d / "validate-lab.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    fn(data)
    p.write_text(json.dumps(data), encoding="utf-8")


def _first_check(data: dict, test_id: str | None = None) -> dict:
    for r in data["results"]:
        if (test_id is None or r["test_id"] == test_id) and r["checks"]:
            return r["checks"][0]
    raise AssertionError("no check found")


def _codes(out: dict) -> set[str]:
    return {p["code"] for p in out.get("problems", [])}


def assert_rejected(cp, dirs, code: str, **kw) -> dict:
    rc, out = cp.run([str(d) for d in dirs], **kw)
    assert rc == 2, f"expected rejection with {code}, got exit {rc}: {out.get('status')}"
    assert code in _codes(out), f"expected {code}, got {_codes(out)}"
    return out


# ------------------------------------------------------------------ positive

def test_accepted_m1_evidence_is_compatible_and_agrees(cp):
    rc, out = cp.run([str(FINAL / p) for p in PLATFORMS])
    assert rc == 0, out.get("problems")
    assert out["checks_compared"] == 296 and not out["verdict_mismatches"]
    assert out["platform_numerical_settings"]["source"].startswith("measurement_config recorded in the reports")
    assert out["largest_cross_platform_difference_over_tolerance"] <= 0.1


def test_version_regression_mode_allows_different_commits(cp):
    earlier = _earlier_run()
    rc, out = cp.run([str(earlier / "m1-results-linux-x64"), str(FINAL / "m1-results-linux-x64")],
                     mode="version-regression")
    assert rc == 0, out.get("problems")
    assert len(set(out["lab_commits"].values())) == 2


def test_legacy_v1_evidence_needs_explicit_legacy_configuration(cp):
    dirs = [str(LEGACY / p) for p in PLATFORMS]
    rc, out = cp.run(dirs)
    assert rc == 2 and _codes(out) == {"LEGACY_NOT_ALLOWED"}
    rc, out = cp.run(dirs, allow_legacy=True)  # flag without a configuration is not enough
    assert rc == 2 and _codes(out) == {"LEGACY_NOT_ALLOWED"}
    rc, out = cp.run(dirs, allow_legacy=True, legacy_config="1.0.0")
    assert rc == 0, out.get("problems")
    assert "could not be verified" in out["platform_numerical_settings"]["source"]


def test_cli_writes_outputs_and_exit_codes(cp, tmp_path):
    dirs = _copy(tmp_path)
    assert cp.main([str(d) for d in dirs] + ["--out", str(tmp_path / "ok")]) == 0
    assert json.loads((tmp_path / "ok.json").read_text())["status"].startswith("compatible")
    _edit_report(dirs[1], lambda d: d["measurement_config"].update(sha256="0" * 64))
    assert cp.main([str(d) for d in dirs] + ["--out", str(tmp_path / "bad")]) == 2
    assert "CONFIG_HASH_MISMATCH" in (tmp_path / "bad.md").read_text()


# ------------------------------------------------------------------ negative (one defect each)

def _hash(d): _edit_report(d, lambda r: r["measurement_config"].update(sha256="f" * 64))
def _overrides(d): _edit_report(d, lambda r: r["measurement_config"]["overrides"].append(
    {"setting": "measurement_validity.latency.max_secondary_ratio", "value": 0.4}))
def _version(d): _edit_report(d, lambda r: r["measurement_config"].update(version="1.0.1"))


def _commit(d):
    _edit_report(d, lambda r: r["environment"]["lab_revision"].update(commit="0" * 40))
    env = json.loads((d / "environment.json").read_text(encoding="utf-8"))
    env["lab_revision"]["commit"] = "0" * 40
    (d / "environment.json").write_text(json.dumps(env), encoding="utf-8")
    ci = json.loads((d / "ci-run.json").read_text(encoding="utf-8"))
    ci["GITHUB_SHA"] = "0" * 40
    (d / "ci-run.json").write_text(json.dumps(ci), encoding="utf-8")


def _dirty(d): _edit_report(d, lambda r: r["environment"]["lab_revision"].update(
    working_tree="MODIFIED: lab source differs from the recorded commit"))
def _env_inconsistent(d):
    env = json.loads((d / "environment.json").read_text(encoding="utf-8"))
    env["lab_revision"]["commit"] = "1" * 40
    (d / "environment.json").write_text(json.dumps(env), encoding="utf-8")


def _missing_check(d):
    def f(r):
        res = next(x for x in r["results"] if x["test_id"] == "LAB-FFT-008")
        res["checks"].pop()
    _edit_report(d, f)


def _value_status(d):
    def f(r):
        c = _first_check(r, "LAB-LVL-001")
        c["measured"] = {"value": None, "value_status": "nan"}
    _edit_report(d, f)


def _expected(d):
    def f(r):
        c = _first_check(r, "LAB-LVL-001")
        c["expected"]["value"] = c["expected"]["value"] * 1.01
    _edit_report(d, f)


def _tolerance_kind(d): _edit_report(d, lambda r: _first_check(r, "LAB-LVL-001")["tolerance"].update(kind="abs"))
def _tolerance_value(d): _edit_report(d, lambda r: _first_check(r, "LAB-LVL-001")["tolerance"].update(value=1e-6))
def _tolerance_category(d): _edit_report(d, lambda r: _first_check(r, "LAB-LVL-001")["tolerance"].update(
    category="product_acceptance"))
def _unit(d): _edit_report(d, lambda r: _first_check(r, "LAB-LVL-001").update(unit="dBFS"))


def _method_embedded(d):
    def f(r):
        res = next(x for x in r["results"] if x.get("measurements", {}).get("distortion"))
        res["measurements"]["distortion"]["method_revision"] = 2
    _edit_report(d, f)


def _no_summary(d): _edit_report(d, lambda r: r.pop("summary"))
def _bad_total(d): _edit_report(d, lambda r: r["summary"].update(total=r["summary"]["total"] + 1))
def _no_results(d): _edit_report(d, lambda r: r.update(results=[]))
def _unknown_schema(d): _edit_report(d, lambda r: r.update(schema_version="dsp-lab.report/9"))
def _not_json(d): (d / "validate-lab.json").write_text("{not json", encoding="utf-8")
def _nan_literal(d): (d / "validate-lab.json").write_text(
    (d / "validate-lab.json").read_text(encoding="utf-8").replace('"float64_eps": 2.220446049250313e-16',
                                                                  '"float64_eps": NaN', 1), encoding="utf-8")
def _no_junit(d): (d / "pytest-junit.xml").unlink()
def _no_freeze(d): (d / "pip-freeze.txt").unlink()
def _freeze_mismatch(d):
    p = d / "pip-freeze.txt"
    p.write_text(p.read_text(encoding="utf-8").replace("numpy==2.5.3", "numpy==2.5.2"), encoding="utf-8")


NEGATIVE = [
    ("config-hash", _hash, "CONFIG_HASH_MISMATCH"),
    ("config-version", _version, "CONFIG_HASH_MISMATCH"),
    ("config-overrides", _overrides, "CONFIG_INCOMPATIBLE"),
    ("source-commit", _commit, "COMMIT_MISMATCH"),
    ("working-tree", _dirty, "WORKING_TREE_MODIFIED"),
    ("environment-file", _env_inconsistent, "INCONSISTENT_EVIDENCE"),
    ("freeze-vs-report", _freeze_mismatch, "INCONSISTENT_EVIDENCE"),
    ("missing-check", _missing_check, "MISSING_CHECKS"),
    ("value-status", _value_status, "VALUE_STATUS_MISMATCH"),
    ("expected-value", _expected, "EXPECTED_MISMATCH"),
    ("tolerance-kind", _tolerance_kind, "TOLERANCE_MISMATCH"),
    ("tolerance-bound", _tolerance_value, "TOLERANCE_MISMATCH"),
    ("tolerance-category", _tolerance_category, "TOLERANCE_MISMATCH"),
    ("unit", _unit, "UNIT_MISMATCH"),
    ("method-revision", _method_embedded, "METHOD_REVISION_MISMATCH"),
    ("no-summary", _no_summary, "INVALID_REPORT"),
    ("summary-total", _bad_total, "INVALID_REPORT"),
    ("no-results", _no_results, "INVALID_REPORT"),
    ("unknown-schema", _unknown_schema, "INVALID_REPORT"),
    ("not-json", _not_json, "INVALID_REPORT"),
    ("nan-literal", _nan_literal, "INVALID_REPORT"),
    ("no-junit", _no_junit, "MISSING_EVIDENCE"),
    ("no-pip-freeze", _no_freeze, "MISSING_EVIDENCE"),
]


@pytest.mark.parametrize("name,defect,code", NEGATIVE, ids=[n[0] for n in NEGATIVE])
def test_defective_evidence_is_rejected(cp, tmp_path, name, defect, code):
    dirs = _copy(tmp_path)
    defect(dirs[1])
    out = assert_rejected(cp, dirs, code)
    assert "checks_compared" not in out  # no numerical comparison of incompatible evidence


def test_duplicate_platform_is_rejected(cp, tmp_path):
    dirs = _copy(tmp_path)
    dup = tmp_path / "dup" / PLATFORMS[2]
    shutil.copytree(dirs[2], dup)
    assert_rejected(cp, dirs + [dup], "DUPLICATE_PLATFORM")


def test_single_platform_is_rejected(cp):
    assert_rejected(cp, [FINAL / PLATFORMS[0]], "TOO_FEW_PLATFORMS")


def test_mixed_schema_versions_are_rejected(cp):
    assert_rejected(cp, [LEGACY / PLATFORMS[0], FINAL / PLATFORMS[1]], "SCHEMA_MISMATCH",
                    allow_legacy=True, legacy_config="1.0.0")


def test_missing_directory_is_rejected(cp, tmp_path):
    assert_rejected(cp, [FINAL / PLATFORMS[0], tmp_path / "nope"], "MISSING_EVIDENCE")


def _edit_env_file(d: Path, fn: Callable[[dict], None]) -> None:
    p = d / "environment.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    fn(data)
    p.write_text(json.dumps(data), encoding="utf-8")


def test_analyzer_registry_mismatch_and_partial_presence(cp, tmp_path):
    # M2.1 maintenance V-2: environment.json and the report of one directory must record the same registry, so each
    # edit below is made to both files (a one-sided edit is METHOD_METADATA_INCONSISTENT, tested separately in
    # test_compare_platforms_method_metadata.py); this test keeps exercising the cross-platform guard.
    dirs = _copy(tmp_path)
    reg = {"spectrum": 1, "levels": 1}

    def both(d, fn):
        _edit_report(d, lambda r: fn(r["environment"]))
        _edit_env_file(d, fn)
    for d in dirs:
        both(d, lambda e: e.update(analyzer_methods=dict(reg)))
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 0, out.get("problems")
    assert not out["notes"]  # registry present everywhere: no fallback note
    both(dirs[0], lambda e: e["analyzer_methods"].update(spectrum=2))
    out = assert_rejected(cp, dirs, "METHOD_REVISION_MISMATCH")
    assert "METHOD_METADATA_INCONSISTENT" not in _codes(out)
    both(dirs[0], lambda e: e.pop("analyzer_methods"))
    out = assert_rejected(cp, dirs, "METHOD_REVISION_MISMATCH")
    assert "METHOD_METADATA_INCONSISTENT" not in _codes(out)


def test_version_regression_still_requires_the_reference_checks(cp, tmp_path):
    a = tmp_path / "a" / "linux"
    shutil.copytree(_earlier_run() / "m1-results-linux-x64", a)
    b = _copy(tmp_path)[2]
    _missing_check(b)
    assert_rejected(cp, [a, b], "MISSING_CHECKS", mode="version-regression")
    _hash(b)
    assert_rejected(cp, [a, b], "CONFIG_HASH_MISMATCH", mode="version-regression")


# ------------------------------------------------------------------ compatible but disagreeing -> FAIL (exit 1)

def test_verdict_disagreement_is_a_fail_not_a_pass(cp, tmp_path):
    dirs = _copy(tmp_path)
    _edit_report(dirs[0], lambda r: _first_check(r, "LAB-LVL-001").update(verdict="FAIL"))
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 1 and out["verdict_mismatches"]


def test_spread_above_platform_tolerance_is_a_fail(cp, tmp_path):
    dirs = _copy(tmp_path)

    def bump(r):
        c = _first_check(r, "LAB-FFT-001")  # max-type tolerance 1e-10
        c["measured"]["value"] = c["measured"]["value"] + 0.5 * c["tolerance"]["value"]
    _edit_report(dirs[0], bump)
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 1 and not out["spread_within_platform_tolerance"]


# ------------------------------------------------------------------ mutation tests

MUTATIONS = [
    ("config", "config-hash"),
    ("commits", "source-commit"),
    ("commits", "working-tree"),
    ("evidence_consistency", "environment-file"),
    ("checks", "missing-check"),
    ("checks", "unit"),
    ("checks", "tolerance-kind"),
    ("checks", "value-status"),
    ("checks", "expected-value"),
    ("methods", "method-revision"),
    ("report_validity", "summary-total"),
]


@pytest.mark.parametrize("guard,fixture", MUTATIONS, ids=[f"{g}-disabled:{f}" for g, f in MUTATIONS])
def test_disabling_a_guard_lets_its_defect_through(cp, tmp_path, monkeypatch, guard, fixture):
    defect, code = next((d, c) for n, d, c in NEGATIVE if n == fixture)
    dirs = _copy(tmp_path)
    defect(dirs[1])
    assert_rejected(cp, dirs, code)  # unmutated: rejected
    monkeypatch.setattr(cp, "GUARDS", [(n, (lambda plats, ctx: []) if n == guard else g) for n, g in cp.GUARDS])
    rc, out = cp.run([str(d) for d in dirs])
    assert code not in _codes(out), f"{code} still raised with guard {guard} disabled"
    with pytest.raises(AssertionError):
        assert_rejected(cp, dirs, code)


def test_disabling_the_config_guard_would_reach_a_numerical_comparison(cp, tmp_path, monkeypatch):
    """Without the configuration guard, evidence from different configurations is compared
    numerically, which is exactly what LAB-M1-013 forbids."""
    dirs = _copy(tmp_path)
    _hash(dirs[1])
    monkeypatch.setattr(cp, "GUARDS", [(n, (lambda plats, ctx: []) if n == "config" else g) for n, g in cp.GUARDS])
    rc, out = cp.run([str(d) for d in dirs])
    assert rc == 0 and "checks_compared" in out
