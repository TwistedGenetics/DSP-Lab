"""V1.0 release packaging (V1.0 direction s7): REL-01..07. No network: the bundle is built from the committed tree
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


def _version() -> str:
    return next(ln.split('"')[1] for ln in (REPO / "src/dsp_lab/__init__.py").read_text(encoding="utf-8").splitlines()
                if ln.startswith("__version__"))


def _build(out: Path) -> dict:
    r = subprocess.run([sys.executable, str(BUILD), "--label", _version(), "--out", str(out), "--allow-dirty"],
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


def test_rel_05_one_version_identity(bundles, tmp_path, capsys):
    """REL-05 (V1.0 RC1 final direction s2). One version everywhere: pyproject metadata, __version__, both commands'
    --version output, the wheel and source-archive file names, the archive prefix and the manifest. Known-defect
    controls: the builder refuses a label that is not the version, a pyproject version that differs from
    __version__, and a file with two version lines."""
    import importlib.util
    import tomllib
    v = _version()
    assert tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"] == v
    from dsp_lab import cli, __version__
    from dsp_lab.integration import cli as pcli
    assert __version__ == v
    for main, expected in ((cli.main, f"dsp-lab {v}"), (pcli.main, f"dsp-lab-product {v} (")):
        with pytest.raises(SystemExit) as e:
            main(["--version"])
        assert e.value.code == 0 and capsys.readouterr().out.startswith(expected)
    (a, m), _ = bundles
    assert m["package_version"] == m["label"] == v
    assert f"dsp_lab-{v}-py3-none-any.whl" in m["files"] and f"dsp-lab-{v}-source.tar.gz" in m["files"]
    with tarfile.open(a / f"dsp-lab-{v}-source.tar.gz") as t:
        assert {n.split("/", 1)[0] for n in t.getnames()} == {f"dsp-lab-{v}"}
    with zipfile.ZipFile(a / f"dsp_lab-{v}-py3-none-any.whl") as z:
        meta = z.read(f"dsp_lab-{v}.dist-info/METADATA").decode()
    # A wheel built on Windows writes METADATA with CRLF (D6 run 49271596935; F-V1-13, LIM-129): the version line is
    # what is checked, exactly, whatever the line ending
    assert f"\nVersion: {v}\n" in meta.replace("\r\n", "\n")
    assert meta.replace("\r\n", "\n").count("\nVersion: ") == 1
    spec = importlib.util.spec_from_file_location("build_release", BUILD)
    B = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(B)
    (tmp_path / "src/dsp_lab").mkdir(parents=True)
    init, proj = tmp_path / "src/dsp_lab/__init__.py", tmp_path / "pyproject.toml"
    init.write_text('__version__ = "1.2.3"\n', encoding="utf-8")
    proj.write_text('[project]\nversion = "1.2.3"\n', encoding="utf-8")
    assert B.version_identity(tmp_path, "1.2.3") == "1.2.3"
    for label, init_text, proj_text in (("v1.2.3", None, None), ("1.2.3", None, '[project]\nversion = "1.2.4"\n'),
                                        ("1.2.3", '__version__ = "1.2.3"\n__version__ = "1.2.3"\n', None)):
        init.write_text(init_text or '__version__ = "1.2.3"\n', encoding="utf-8")
        proj.write_text(proj_text or '[project]\nversion = "1.2.3"\n', encoding="utf-8")
        with pytest.raises(SystemExit, match="REFUSED"):
            B.version_identity(tmp_path, label)


def test_rel_06_the_manifest_status_matches_the_version_kind(bundles):
    """REL-06 (V1.0 final package, OWNER-032). A final version's manifest does not call it a release candidate and
    never states its own approval (V2 is the owner's, recorded outside the bundle); a pre-release label is still
    a release candidate. Known-defect control: the RC2 builder wrote the release-candidate status for every label."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_release", BUILD)
    B = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(B)
    final, rc = B.manifest_status("1.0.0"), B.manifest_status("1.0.0rc2")
    assert "release candidate" not in final and "OWNER-014" in final and "approved" not in final
    assert rc.startswith("release candidate:")
    for label in ("1.0.0rc2", "1.0.0a1", "1.0.0.dev1", "1.0.0.post1", "1.0"):
        assert B.manifest_status(label) == rc
    (_, m), _ = bundles
    assert m["status"] == B.manifest_status(m["label"])


def test_rel_07_uncompressed_payload_correspondence(bundles):
    """REL-07 (LIM-129; D6b review). Quantity: per-file SHA-256 of the uncompressed payload (decompressed source
    archive, wheel members, copied files). PASS iff two builds of the same commit correspond file by file (all
    identical here), the wheel RECORD matches its members, and the comparison permits only P1 (a text file differing
    by CRLF vs LF) and P2 (RECORD, each side consistent). Known-defect controls: a binary file that differs only by
    CRLF bytes, a text difference beyond line endings, a missing member, an inconsistent RECORD and another source
    commit each fail."""
    import copy
    import hashlib
    import importlib.util
    spec = importlib.util.spec_from_file_location("payload_manifest", REPO / "scripts/release/payload_manifest.py")
    PM = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(PM)
    (a, m), (b, _) = bundles
    ra, rb = PM.record(a), PM.record(b)
    assert ra["source_commit"] == m["source_commit"] and ra["package_version"] == _version()
    assert ra["wheel_record_consistent"] and len(ra["source"]) > 1000 and len(ra["wheel"]) > 50 and len(ra["copied"]) == 6
    res = PM.compare(ra, rb)
    assert res["verdict"] == "PASS" and set(res["classes"]["source"]) == {"identical"}, res["classes"]
    lf = (REPO / "pyproject.toml").read_bytes().replace(b"\r\n", b"\n")
    # A bundle built on Windows holds the CRLF form (git archive converts there; F-V1-15, D6b run 49306526011): the
    # content is checked in its LF form, exactly
    assert PM._lf(ra["source"]["pyproject.toml"]) == hashlib.sha256(lf).hexdigest()
    other_form = lf if isinstance(ra["source"]["pyproject.toml"], dict) else lf.replace(b"\n", b"\r\n")

    def variant(edit):
        r = copy.deepcopy(ra)
        edit(r)
        return PM.compare(ra, r)

    crlf = variant(lambda r: r["source"].__setitem__("pyproject.toml", PM._entry(other_form)))
    assert crlf["verdict"] == "PASS" and crlf["classes"]["source"]["P1"] == 1
    rec = next(n for n in ra["wheel"] if n.endswith(".dist-info/RECORD"))
    p2 = variant(lambda r: r["wheel"].__setitem__(rec, "0" * 64))
    assert p2["verdict"] == "PASS" and p2["classes"]["wheel"]["P2"] == 1
    for edit in (
            lambda r: r["source"].__setitem__("pyproject.toml", {"raw": "1" * 64, "lf": PM._lf(ra["source"]["pyproject.toml"]),
                                                                 "text": False}),      # binary, CRLF bytes only
            lambda r: r["source"].__setitem__("pyproject.toml", {"raw": "1" * 64, "lf": "2" * 64, "text": True}),
            lambda r: r["source"].pop("pyproject.toml"),
            lambda r: r.__setitem__("wheel_record_consistent", False),
            lambda r: r.__setitem__("source_commit", "0" * 40)):
        assert variant(edit)["verdict"] == "FAIL"
