#!/usr/bin/env python3
"""Per-capture digests of a capture archive, and generation reproducibility against reference digests (review
document 12, section 10).

  python scripts/m2_2/capture_digests.py ARCHIVE --out digests.json [--reference results/m2.2/cycle3/archive/X.json]

The digest of a capture is SHA-256 over the SHA-256 of its stimulus, device output and noise reference (as recorded
in the manifest, which detection_statistics_v3.py verify checks against the bytes). With --reference, every capture
is compared with the reference digests of the same phase, seed root and scale: identical digests mean the generator
produced bit-identical captures on both machines. Differences are listed per family; they are recorded, not hidden,
and do not make an analysis of the archive itself any less identical across the platforms that analyse it. Exit 0
always (an informational comparison); a missing reference is reported as such.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


def digests(manifest: dict) -> dict:
    per = {c["id"]: hashlib.sha256((c["stimulus"] + c["arrays"]["y"]["sha256"] + c["arrays"]["ref"]["sha256"])
                                   .encode()).hexdigest() for c in manifest["captures"]}
    return {"phase": manifest["phase"], "seed_root": manifest["seed_root"], "scale": manifest["scale"],
            "captures_sha256": manifest["captures_sha256"], "generator": {
                k: manifest["generator"][k] for k in ("revision", "commit", "environment")},
            "captures": per}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("archive")
    ap.add_argument("--out", required=True)
    ap.add_argument("--reference")
    a = ap.parse_args(argv)
    man = json.loads((Path(a.archive) / "manifest.json").read_text(encoding="utf-8"))
    d = digests(man)
    Path(a.out).write_text(json.dumps(d, indent=0) + "\n", encoding="utf-8")
    rep: dict = {"captures": len(d["captures"]), "captures_sha256": d["captures_sha256"]}
    ref_p = Path(a.reference) if a.reference else None
    if ref_p is None or not ref_p.is_file():
        rep["reference"] = f"none ({a.reference})"
    else:
        ref = json.loads(ref_p.read_text(encoding="utf-8"))
        same_spec = (ref["phase"], ref["seed_root"], ref["scale"]) == (d["phase"], d["seed_root"], d["scale"])
        diff = sorted(k for k, v in d["captures"].items() if ref["captures"].get(k) not in (None, v))
        missing = sorted(set(ref["captures"]) ^ set(d["captures"]))
        fam: dict[str, int] = {}
        for k in diff:
            fam[k.split("-")[0]] = fam.get(k.split("-")[0], 0) + 1
        rep.update(reference=str(ref_p), same_specification=same_spec,
                   reference_environment=ref["generator"]["environment"],
                   environment=d["generator"]["environment"],
                   identical=len(d["captures"]) - len(diff) - len(missing), different=len(diff),
                   different_by_family=fam, missing_or_extra=len(missing), first_different=diff[:20],
                   bit_identical_generation=same_spec and not diff and not missing)
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
