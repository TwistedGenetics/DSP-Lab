#!/usr/bin/env python3
"""Uncompressed payload manifest of a DSP-Lab release bundle, and the comparison of two of them (LIM-129; D6b review:
"verify uncompressed payload correspondence, accounting only for explicitly permitted platform differences").
Standard library only; reads the bundle, writes JSON; never changes the bundle.

    python scripts/release/payload_manifest.py BUNDLE --out FILE                  record one bundle
    python scripts/release/payload_manifest.py --compare A.json B.json [--out F]  compare two records (exit 0 = PASS)

Recorded: the manifest's label, version and source commit; for every regular file of the decompressed source
archive, of the wheel and of the copied payload files (locks, installers, interpreter check), the SHA-256 of its
bytes, and, where it differs, the SHA-256 after CRLF -> LF and whether the file is text (no NUL byte in its first
8000 bytes, git's own test); whether the wheel's RECORD matches its members.

Permitted platform differences (and nothing else):
  P1  a text file whose bytes differ only by CRLF vs LF (a Windows checkout converts text files, and so does
      `git archive` there; Windows writes some wheel metadata with CRLF)
  P2  the wheel's RECORD (its hashes follow the member bytes), provided each side's RECORD matches its own members
  P3  the compressed bytes of the source archive and the wheel, and RELEASE_MANIFEST.json (build machine): not
      compared here; their content is
Everything must agree on label, version and source commit; a member missing on one side, a binary difference or a
text difference beyond line endings fails.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import tarfile
import zipfile
from pathlib import Path

COPIED = ("runtime.lock.txt", "dev.lock.txt", "install.sh", "install.ps1", "check_python.py", ".python-version")


def _entry(data: bytes) -> str | dict:
    raw = hashlib.sha256(data).hexdigest()
    lf = data.replace(b"\r\n", b"\n")
    if lf == data:
        return raw
    return {"raw": raw, "lf": hashlib.sha256(lf).hexdigest(), "text": b"\0" not in data[:8000]}


def record(bundle: Path) -> dict:
    man = json.loads((bundle / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    label = man["label"]
    src: dict[str, str | dict] = {}
    with tarfile.open(bundle / f"dsp-lab-{label}-source.tar.gz", mode="r:gz") as t:
        for m in t:
            if m.isfile():
                src[m.name.split("/", 1)[1]] = _entry(t.extractfile(m).read())
    whl: dict[str, str | dict] = {}
    record_ok = True
    with zipfile.ZipFile(bundle / f"dsp_lab-{man['package_version']}-py3-none-any.whl") as z:
        rec_name = next(n for n in z.namelist() if n.endswith(".dist-info/RECORD"))
        for n in z.namelist():
            whl[n] = _entry(z.read(n))
        for ln in z.read(rec_name).decode().splitlines():
            path, h, _ = ln.rsplit(",", 2)
            if h:
                digest = base64.urlsafe_b64encode(hashlib.sha256(z.read(path)).digest()).rstrip(b"=").decode()
                record_ok &= h == f"sha256={digest}"
    copied = {n: _entry((bundle / n).read_bytes()) for n in COPIED}
    return {"format": "dsp-lab.payload-manifest/1", "label": label, "package_version": man["package_version"],
            "source_commit": man["source_commit"], "wheel_record_consistent": record_ok,
            "source": src, "wheel": whl, "copied": copied}


def _raw(e):
    return e if isinstance(e, str) else e["raw"]


def _lf(e):
    return e if isinstance(e, str) else e["lf"]


def _text(e):
    return True if isinstance(e, str) else e["text"]


def compare(a: dict, b: dict) -> dict:
    """Per-file classes: identical, P1 (line endings only), P2 (RECORD), or a failure class."""
    out = {"identity": {k: [a.get(k), b.get(k)] for k in ("label", "package_version", "source_commit")},
           "wheel_record_consistent": [a["wheel_record_consistent"], b["wheel_record_consistent"]],
           "classes": {}, "failures": []}
    if any(x != y for x, y in out["identity"].values()):
        out["failures"].append("identity differs")
    if not all(out["wheel_record_consistent"]):
        out["failures"].append("a wheel RECORD does not match its members")
    for section in ("source", "wheel", "copied"):
        counts: dict[str, int] = {}
        for name in sorted(set(a[section]) | set(b[section])):
            if name not in a[section] or name not in b[section]:
                cls = "missing"
            elif _raw(a[section][name]) == _raw(b[section][name]):
                cls = "identical"
            elif section == "wheel" and name.endswith(".dist-info/RECORD"):
                cls = "P2"
            elif _lf(a[section][name]) == _lf(b[section][name]) and _text(a[section][name]) and _text(b[section][name]):
                cls = "P1"
            else:
                cls = "differs"
            counts[cls] = counts.get(cls, 0) + 1
            if cls in ("missing", "differs"):
                out["failures"].append(f"{section}: {name}: {cls}")
        out["classes"][section] = counts
    out["verdict"] = "PASS" if not out["failures"] else "FAIL"
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("bundle", nargs="?", type=Path)
    ap.add_argument("--compare", nargs=2, type=Path, metavar=("A", "B"))
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.compare:
        res = compare(*(json.loads(p.read_text(encoding="utf-8")) for p in a.compare))
        text = json.dumps(res, indent=1) + "\n"
        print(json.dumps({k: res[k] for k in ("verdict", "classes")}, indent=1))
        rc = 0 if res["verdict"] == "PASS" else 1
    elif a.bundle:
        res = record(a.bundle)
        text = json.dumps(res, indent=0, sort_keys=True) + "\n"
        print(json.dumps({"files": {s: len(res[s]) for s in ("source", "wheel", "copied")},
                          "wheel_record_consistent": res["wheel_record_consistent"]}))
        rc = 0 if res["wheel_record_consistent"] else 1
    else:
        ap.error("give a BUNDLE or --compare A B")
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
