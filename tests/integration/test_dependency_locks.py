"""LAB-M1-009 / LAB-M1-010: Python policy, hashed locks and pinned CI actions.

These checks run offline. The fresh hashed install itself is verified by CI on
macOS arm64, Windows x64 and Linux x64 (scripts/bootstrap.* with
--require-hashes)."""

from __future__ import annotations

import importlib.util
import re
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def _load_checker(root: Path | None = None):
    spec = importlib.util.spec_from_file_location("check_locks", REPO / "scripts" / "deps" / "check_locks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if root is not None:
        mod.ROOT, mod.REQ = root, root / "requirements"
    return mod


def _copy_inputs(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(REPO / "requirements", root / "requirements")
    for f in ("pyproject.toml", ".python-version"):
        shutil.copy2(REPO / f, root / f)
    return root


def test_hashed_locks_are_consistent_closed_and_cover_every_target():
    assert _load_checker().check() == []


def test_checker_detects_a_missing_transitive_dependency(tmp_path):
    root = _copy_inputs(tmp_path)
    for name in ("dev.in", "dev.lock.txt"):
        p = root / "requirements" / name
        lines = p.read_text(encoding="utf-8").splitlines()
        out, skip = [], False
        for line in lines:
            if line.startswith("attrs=="):
                skip = line.rstrip().endswith("\\")
                continue
            if skip:
                skip = line.rstrip().endswith("\\")
                continue
            out.append(line)
        p.write_text("\n".join(out) + "\n", encoding="utf-8")
    problems = _load_checker(root).check()
    assert any("requires attrs" in p for p in problems), problems


def test_python_3_12_is_not_claimed_because_its_closure_differs(tmp_path):
    """On 3.12 referencing needs typing-extensions, which the 3.13 lock does not
    contain: one reason the policy is 3.13 only (LAB-M1-009)."""
    root = _copy_inputs(tmp_path)
    (root / ".python-version").write_text("3.12.12\n", encoding="utf-8")
    problems = _load_checker(root).check()
    assert any("typing-extensions" in p for p in problems), problems


def test_python_policy_is_3_13_everywhere():
    ref = (REPO / ".python-version").read_text(encoding="utf-8").strip()
    assert re.fullmatch(r"3\.13\.\d+", ref)
    assert 'requires-python = ">=3.13,<3.14"' in (REPO / "pyproject.toml").read_text(encoding="utf-8")
    for wf in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        text = wf.read_text(encoding="utf-8")
        if "setup-python" in text:
            assert "python-version-file: .python-version" in text, wf.name
            assert not re.search(r"^\s*python-version:", text, re.M), f"{wf.name} hard-codes a Python version"


def test_bootstrap_scripts_install_only_hashed_binary_wheels():
    for name in ("bootstrap.sh", "bootstrap.ps1"):
        text = (REPO / "scripts" / name).read_text(encoding="utf-8")
        assert "--require-hashes --only-binary=:all:" in text and "dev.lock.txt" in text, name
        assert "check_python.py" in text, name


USES = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)\s*(#\s*(\S+))?", re.M)


@pytest.mark.parametrize("workflow", sorted(p.name for p in (REPO / ".github" / "workflows").glob("*.yml")))
def test_every_action_is_pinned_to_an_immutable_commit(workflow):
    text = (REPO / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
    found = USES.findall(text)
    assert found, "workflow without actions?"
    for ref, _, comment in found:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", ref), f"{workflow}: {ref} is not pinned to a commit SHA"
        assert re.fullmatch(r"v\d+\.\d+\.\d+", comment or ""), f"{workflow}: {ref} lacks a '# vX.Y.Z' comment"


def test_licence_inventory_covers_every_locked_distribution():
    spec = importlib.util.spec_from_file_location("license_inventory",
                                                  REPO / "scripts" / "deps" / "license_inventory.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    inv = mod.inventory()
    by_name = {}
    for r in inv["distributions"]:
        by_name.setdefault(r["name"].lower().replace("_", "-"), []).append(r)
    for name in ("numpy", "scipy"):
        assert any(r["role"] == "runtime" for r in by_name[name])
    for name in ("pytest", "jsonschema", "referencing", "rpds-py", "attrs", "pluggy", "iniconfig", "packaging",
                 "pygments", "jsonschema-specifications", "setuptools"):
        assert name in by_name and any(r["role"] == "dev/test" for r in by_name[name]), name
    for rows in by_name.values():
        for r in rows:
            if r["role"] != "tooling (installer/venv)":
                assert (r["license_expression"] or r["license_field_first_line"] or r["license_classifiers"]
                        or r["license_files"]), r["name"]
    assert inv["summary"]["without_licence_information"] == []
