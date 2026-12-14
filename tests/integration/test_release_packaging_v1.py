"""V1.0 release packaging (V1.0 direction s7): REL-01..04. No network: the bundle is built from the committed tree
(git archive of HEAD) with the pinned setuptools; installation itself, which downloads the locked wheels, is the
smoke test scripts/release/smoke_install.py (run in authorised environments, recorded separately).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
BUILD = REPO / "scripts" / "release" / "build_release.py"
WINDOWS = os.name == "nt"


def _build(out: Path) -> dict:
    r = subprocess.run([sys.executable, str(BUILD), "--label", "test", "--out", str(out), "--allow-dirty"],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads((out / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def bundles(tmp_path_factory):
    a, b = tmp_path_factory.mktemp("a"), tmp_path_factory.mktemp("b")
    return (a, _build(a)), (b, _build(b))


def test_rel_01_the_bundle_is_reproducible(bundles):
    """REL-01. Two builds of the same commit are byte-identical file by file (wheel built with SOURCE_DATE_EPOCH =
    the commit time; source archive gzip header fixed), and the manifest names the commit and the package version."""
    (a, ma), (b, mb) = bundles
    assert ma["files"] == mb["files"] and (a / "SHA256SUMS.txt").read_bytes() == (b / "SHA256SUMS.txt").read_bytes()
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO).stdout.strip()
    assert ma["source_commit"] == head
    init = (REPO / "src/dsp_lab/__init__.py").read_text(encoding="utf-8")
    assert f'__version__ = "{ma["package_version"]}"' in init


def test_rel_02_contents_and_checksums(bundles):
    """REL-02. SHA256SUMS lists every file of the bundle with its correct hash; the wheel holds every module of
    src/dsp_lab, the eight configurations and the product-validation schema, and no tests or scripts; the source
    archive holds the tracked repository (scripts, tests, locks) under one prefix."""
    import hashlib
    (a, m), _ = bundles
    sums = dict(reversed(ln.split("  ", 1)) for ln in (a / "SHA256SUMS.txt").read_text().splitlines())
    assert set(sums) == {p.name for p in a.iterdir()} - {"SHA256SUMS.txt"}
    assert all(hashlib.sha256((a / f).read_bytes()).hexdigest() == h for f, h in sums.items())
    wheel = next(a.glob("dsp_lab-*-py3-none-any.whl"))
    names = set(zipfile.ZipFile(wheel).namelist())
    src = {str(p.relative_to(REPO / "src")).replace("\\", "/") for p in (REPO / "src/dsp_lab").rglob("*")
           if p.is_file() and p.suffix in (".py", ".json") and "__pycache__" not in p.parts}
    assert src <= names, sorted(src - names)[:5]
    assert not any(n.startswith(("tests/", "scripts/")) for n in names)
    with tarfile.open(next(a.glob("dsp-lab-*-source.tar.gz"))) as t:
        members = {n.split("/", 1)[1] for n in t.getnames() if "/" in n}
    for need in ("scripts/release/install.sh", "scripts/local/job_control.py", "requirements/runtime.lock.txt",
                 "tests/conftest.py", "pyproject.toml"):
        assert need in members, need


def _installer(bundle: Path, prefix: Path) -> subprocess.CompletedProcess:
    if WINDOWS:
        return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               str(bundle / "install.ps1"), "-Prefix", str(prefix)], capture_output=True, text=True,
                              cwd=bundle)
    return subprocess.run(["bash", str(bundle / "install.sh"), "--prefix", str(prefix)], capture_output=True,
                          text=True, cwd=bundle)


def test_rel_03_a_tampered_bundle_is_refused_before_anything_is_installed(bundles, tmp_path):
    """REL-03. One byte appended to the runtime lock: PASS iff the installer fails on the checksum and creates no
    prefix (nothing installed, nothing downloaded)."""
    (a, _), _ = bundles
    t = tmp_path / "bundle"
    shutil.copytree(a, t)
    with open(t / "runtime.lock.txt", "ab") as fh:
        fh.write(b"#")
    r = _installer(t, tmp_path / "prefix")
    assert r.returncode != 0 and not (tmp_path / "prefix").exists(), r.stdout[-600:] + r.stderr[-600:]


def test_rel_04_the_interpreter_check_works_inside_a_bundle(bundles):
    """REL-04. The bundle's check_python.py reads the .python-version beside it (not a parent directory) and accepts
    this interpreter (CPython 3.13) with exit 0."""
    (a, _), _ = bundles
    r = subprocess.run([sys.executable, str(a / "check_python.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (a / ".python-version").read_text().strip() == (REPO / ".python-version").read_text().strip()
