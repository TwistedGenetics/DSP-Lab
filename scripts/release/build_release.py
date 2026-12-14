#!/usr/bin/env python3
"""Build a reproducible DSP-Lab release bundle (V1.0 direction s7). Standard library plus the pinned
setuptools of the development lock; run it with the bootstrap environment's interpreter.

    .venv/bin/python scripts/release/build_release.py --label 1.0.0 --out dist/1.0.0

From the committed tree at HEAD only (refused when the working tree has changes, so a bundle always names one
commit). The tree is exported with `git archive` into a temporary directory, so nothing local leaks in. Output:

  dsp_lab-<package version>-py3-none-any.whl   the laboratory (pure Python; built with SOURCE_DATE_EPOCH = the commit
                                               time, so the same commit gives a byte-identical wheel)
  dsp-lab-<label>-source.tar.gz                the whole repository at the commit (scripts, tests, docs, locks):
                                               `git archive` tar, gzip with a fixed header
  runtime.lock.txt, dev.lock.txt               the SHA-256 hashed dependency locks
  install.sh, install.ps1, check_python.py     the isolated installers (scripts/release/), the interpreter check and
  .python-version                              the reference Python patch release it reads
  RELEASE_MANIFEST.json                        label, package version, commit, build environment, every file's hash
  SHA256SUMS.txt                               `<sha256>  <file>` for every file above (sha256sum -c / shasum -c)

It publishes, tags and uploads nothing (`Private :: Do Not Upload`). Version identity (V1.0 RC1 final direction s2):
the label must equal the package version, and `__version__` in `src/dsp_lab/__init__.py` must equal the
`[project] version` of `pyproject.toml`, or the build is refused; so the wheel, the source archive, its prefix and
the manifest all carry one version. (F-V1-1 was resolved by isolating E-T2 in a dedicated checkout, option B.)
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COPIED = {"requirements/runtime.lock.txt": "runtime.lock.txt", "requirements/dev.lock.txt": "dev.lock.txt",
          "scripts/release/install.sh": "install.sh", "scripts/release/install.ps1": "install.ps1",
          "scripts/check_python.py": "check_python.py", ".python-version": ".python-version"}


def git(*args: str, binary: bool = False):
    r = subprocess.run(["git", *args], cwd=REPO, capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode().strip()


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def version_identity(src: Path, label: str) -> str:
    """The package version of the source tree ``src``; refused unless ``__version__`` and the pyproject version agree
    and the label is that version."""
    lines = [ln for ln in (src / "src/dsp_lab/__init__.py").read_text(encoding="utf-8").splitlines()
             if ln.startswith("__version__")]
    if len(lines) != 1:
        raise SystemExit(f"REFUSED: expected one __version__ line, found {len(lines)}")
    pkg = lines[0].split('"')[1]
    meta = tomllib.loads((src / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if meta != pkg:
        raise SystemExit(f"REFUSED: pyproject version {meta!r} differs from __version__ {pkg!r}")
    if label != pkg:
        raise SystemExit(f"REFUSED: label {label!r} is not the package version {pkg!r}")
    return pkg


def manifest_status(label: str) -> str:
    """The manifest's status line. A pre-release label (e.g. 1.0.0rc2) is a release candidate; a final version
    (e.g. 1.0.0) is the internal distribution, which stays unpublished (OWNER-014) and is released only by the
    owner's approval of that commit and bundle (V2). The bundle never states its own approval."""
    if re.fullmatch(r"\d+\.\d+\.\d+", label):
        return ("final internal distribution: never published (OWNER-014); released only by the owner's approval of "
                "this source commit and bundle SHA-256")
    return "release candidate: not a release, not published, not tagged; owner approval needed for any release"


def build(label: str, out: Path, allow_dirty: bool = False) -> dict:
    dirty = git("status", "--porcelain", "--untracked-files=no")
    if dirty and not allow_dirty:
        raise SystemExit(f"REFUSED: the working tree has uncommitted changes:\n{dirty}")
    version_identity(REPO, label)                     # before anything is written; the exported tree is checked too
    commit, epoch = git("rev-parse", "HEAD"), int(git("show", "-s", "--format=%ct", "HEAD"))
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise SystemExit(f"REFUSED: {out} is not empty")
    tar_bytes = git("archive", "--format=tar", f"--prefix=dsp-lab-{label}/", "HEAD", binary=True)
    src_name = f"dsp-lab-{label}-source.tar.gz"
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=epoch, compresslevel=9) as gz:
        gz.write(tar_bytes)
    (out / src_name).write_bytes(buf.getvalue())
    env = dict(os.environ, SOURCE_DATE_EPOCH=str(epoch), PYTHONHASHSEED="0")
    with tempfile.TemporaryDirectory(prefix="dsplab-build-") as tmp:
        with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as t:
            t.extractall(tmp, filter="data")
        src = Path(tmp) / f"dsp-lab-{label}"
        wheel_dir = Path(tmp) / "wheel"
        wheel_dir.mkdir()
        code = ("import sys\nfrom setuptools import build_meta as b\n"
                "print(b.build_wheel(sys.argv[1]))\n")
        r = subprocess.run([sys.executable, "-c", code, str(wheel_dir)], cwd=src, env=env, capture_output=True,
                           text=True)
        if r.returncode != 0:
            raise SystemExit(f"wheel build failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
        wheel = wheel_dir / r.stdout.strip().splitlines()[-1]
        shutil.copy2(wheel, out / wheel.name)
        pkg_version = version_identity(src, label)
    for rel, name in COPIED.items():
        shutil.copyfile(REPO / rel, out / name)
    import setuptools
    files = sorted(p.name for p in out.iterdir())
    manifest = {
        "label": label, "status": manifest_status(label),
        "package_version": pkg_version, "source_commit": commit, "source_date_epoch": epoch,
        "supported_python": "CPython 3.13 (reference patch in .python-version)",
        "supported_platforms": ["macos-arm64", "windows-x64", "linux-x64"],
        "build_environment": {"python": platform.python_version(), "platform": platform.platform(),
                              "setuptools": setuptools.__version__},
        "files": {f: sha256(out / f) for f in files},
    }
    (out / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    sums = sorted(files + ["RELEASE_MANIFEST.json"])
    (out / "SHA256SUMS.txt").write_text("".join(f"{sha256(out / f)}  {f}\n" for f in sums), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--label", required=True, help="the package version, e.g. 1.0.0")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--allow-dirty", action="store_true", help="tests only: never a release bundle")
    a = ap.parse_args(argv)
    m = build(a.label, a.out, a.allow_dirty)
    print(json.dumps({k: m[k] for k in ("label", "package_version", "source_commit")}, indent=1))
    for f, h in m["files"].items():
        print(f"{h}  {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
