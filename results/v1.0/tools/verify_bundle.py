"""Content correspondence of a DSP-Lab release bundle with its source commit (RELEASE_V1_0.md s5.2), and a per-file
comparison with the SHA256SUMS of CI legs. Standard library only; read-only.

  python -I verify_bundle.py REPO BUNDLE_DIR COMMIT LABEL OUT.json [CI_LEG_NAME=SHA256SUMS_PATH ...]
"""
import gzip
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import zipfile
import base64
from pathlib import Path

repo, bundle, commit, label, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], Path(sys.argv[5])
legs = dict(a.split("=", 1) for a in sys.argv[6:])


def git(*args):
    return subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=repo, capture_output=True, check=True).stdout


def sha(b):
    return hashlib.sha256(b).hexdigest()


checks = []


def check(cid, ok, detail):
    checks.append({"id": cid, "pass": bool(ok), "detail": detail})


man = json.loads((bundle / "RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
check("B1 manifest names the commit and version", man["source_commit"] == commit and man["package_version"] == label
      and man["label"] == label, {k: man[k] for k in ("label", "package_version", "source_commit", "status")})
sums = dict(reversed(ln.split("  ", 1)) for ln in (bundle / "SHA256SUMS.txt").read_text().splitlines())
bad = [f for f, h in sums.items() if sha((bundle / f).read_bytes()) != h]
check("B2 SHA256SUMS matches every file", not bad and set(sums) == {p.name for p in bundle.iterdir()} - {"SHA256SUMS.txt"},
      {"files": len(sums), "mismatched": bad})
src = bundle / f"dsp-lab-{label}-source.tar.gz"
tar_bytes = gzip.decompress(src.read_bytes())
expected = git("archive", "--format=tar", f"--prefix=dsp-lab-{label}/", commit)
check("B3 decompressed source archive == git archive of the commit (no line-ending conversion)", tar_bytes == expected,
      {"tar_sha256": sha(tar_bytes), "git_archive_sha256": sha(expected)})
wheel = bundle / f"dsp_lab-{label}-py3-none-any.whl"
mism, extra, record_bad = [], [], []
with zipfile.ZipFile(wheel) as z:
    names = z.namelist()
    distinfo = f"dsp_lab-{label}.dist-info/"
    record = z.read(distinfo + "RECORD").decode()
    for ln in record.splitlines():
        path, h, _ = ln.rsplit(",", 2)
        if not h:
            continue
        algo, digest = h.split("=", 1)
        if base64.urlsafe_b64encode(hashlib.sha256(z.read(path)).digest()).rstrip(b"=").decode() != digest:
            record_bad.append(path)
    for n in names:
        if n.startswith("dsp_lab/"):
            try:
                blob = git("show", f"{commit}:src/{n}")
            except subprocess.CalledProcessError:
                extra.append(n)
                continue
            if z.read(n) != blob:
                mism.append(n)
        elif not n.startswith(distinfo):
            extra.append(n)
    committed = [p for p in git("ls-tree", "-r", "--name-only", commit, "src/dsp_lab/").decode().splitlines()
                 if not p.endswith((".pyc",))]
check("B4 every wheel package file == the committed source; RECORD hashes hold; nothing outside the package",
      not mism and not extra and not record_bad,
      {"wheel_files": len(names), "package_files": sum(n.startswith("dsp_lab/") for n in names),
       "committed_files_under_src_dsp_lab": len(committed), "mismatched": mism, "extra": extra,
       "record_mismatch": record_bad})
COPIED = {"runtime.lock.txt": "requirements/runtime.lock.txt", "dev.lock.txt": "requirements/dev.lock.txt",
          "install.sh": "scripts/release/install.sh", "install.ps1": "scripts/release/install.ps1",
          "check_python.py": "scripts/check_python.py", ".python-version": ".python-version"}
cmis = [f for f, rel in COPIED.items() if (bundle / f).read_bytes() != git("show", f"{commit}:{rel}")]
check("B5 copied files == the committed blobs", not cmis, {"mismatched": cmis})
comparison = {}
for leg, path in legs.items():
    other = dict(reversed(ln.split("  ", 1)) for ln in Path(path).read_text().splitlines())
    comparison[leg] = {f: ("identical" if other.get(f) == h else ("missing" if f not in other else "differs"))
                       for f, h in sorted(sums.items())}
rec = {"purpose": "content correspondence of the release bundle with its source commit (RELEASE_V1_0.md s5.2)",
       "bundle": str(bundle), "commit": commit, "label": label, "checks": checks,
       "verdict": "PASS" if all(c["pass"] for c in checks) else "FAIL", "per_file_vs_ci_legs": comparison}
out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
print(rec["verdict"], [(c["id"].split()[0], c["pass"]) for c in checks])
for leg, comp in comparison.items():
    print(leg, comp)
