"""Third-party licence inventory of the installed environment (LAB-M1-011).

Records, for every installed distribution: version, the licence metadata the
wheel declares (License-Expression, License, licence classifiers), the
licence files shipped in the wheel, whether it is a runtime / dev / tooling
dependency of DSP-Lab, the shared libraries the wheel BUNDLES (numpy.libs,
scipy.libs, .dylibs, ...) and the bundled components the wheel's own licence
file declares ("Name / Files / License" blocks, as numpy and scipy publish
them). Components under copyleft licences are flagged for review.

The output differs per platform (macOS, Windows and Linux wheels bundle
different native libraries), so CI runs it on every platform.

Usage: python scripts/deps/license_inventory.py [--out license-inventory.json]
Stdlib only. Not legal advice; see docs/THIRD_PARTY_LICENSES.md.
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COPYLEFT = re.compile(r"\b(A?GPL|LGPL|MPL|EPL|CDDL|EUPL|OSL)\b", re.I)
BLOCK_KEYS = ("Name", "Files", "Description", "Availability", "License")


def _pins(stem: str) -> set[str]:
    names = set()
    p = ROOT / "requirements" / f"{stem}.in"
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if line and not line.startswith("-r"):
            names.add(re.split(r"[=<>;\s]", line, maxsplit=1)[0].lower().replace("_", "-"))
    return names


def _bundled_blocks(text: str) -> list[dict[str, str]]:
    blocks, cur = [], {}
    for line in text.splitlines():
        m = re.match(r"^(Name|Files|Description|Availability|License):\s*(.*)$", line)
        if m:
            if m.group(1) == "Name" and cur:
                blocks.append(cur)
                cur = {}
            cur[m.group(1).lower()] = m.group(2).strip()
    if cur:
        blocks.append(cur)
    return [b for b in blocks if "name" in b and "license" in b]


def inventory() -> dict:
    runtime, dev = _pins("runtime"), _pins("dev")
    rows = []
    for dist in sorted(metadata.distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
        name = dist.metadata["Name"] or "?"
        key = name.lower().replace("_", "-")
        if key == "dsp-lab":
            continue
        md = dist.metadata
        files = [str(f) for f in (dist.files or [])]
        lic_files = [f for f in files if "/licenses/" in f or re.search(r"(LICEN[CS]E|COPYING|NOTICE)", f.split("/")[-1],
                                                                       re.I)]
        bundled_libs = sorted(f for f in files if re.search(r"\.(libs|dylibs)/", f)
                              and re.search(r"\.(so(\.\d+)*|dylib|dll)$", f))
        blocks = []
        for f in dist.files or []:
            s = str(f)
            if s.endswith(("dist-info/licenses/LICENSE.txt", "dist-info/LICENSE.txt")):
                try:
                    blocks = _bundled_blocks(Path(f.locate()).read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    pass
                break
        license_text = (md.get("License") or "").strip()
        expr = md.get("License-Expression")
        classifiers = [c for c in (md.get_all("Classifier") or []) if c.startswith("License ::")]
        declared = expr or (license_text.splitlines()[0][:200] if license_text else None) or "; ".join(classifiers)
        review = []
        for b in blocks:
            if COPYLEFT.search(b["license"]):
                review.append(f"bundled {b['name']} ({b['license']})")
        if declared and COPYLEFT.search(declared) and "exception" not in declared.lower():
            review.append(f"declared licence {declared}")
        rows.append({
            "name": name,
            "version": dist.version,
            "role": "runtime" if key in runtime else "dev/test" if key in dev else "tooling (installer/venv)",
            "license_expression": expr,
            "license_field_first_line": license_text.splitlines()[0][:200] if license_text else None,
            "license_classifiers": classifiers,
            "license_files": lic_files,
            "bundled_shared_libraries": bundled_libs,
            "bundled_components_declared": blocks,
            "requires_review": review,
        })
    return {
        "schema": "dsp-lab.license-inventory/1",
        "platform": f"{sys.platform}-{platform.machine().lower()}",
        "python": {"implementation": platform.python_implementation(), "version": platform.python_version(),
                   "license": "PSF-2.0 (CPython; not redistributed by DSP-Lab)"},
        "distributions": rows,
        "summary": {
            "distributions": len(rows),
            "without_licence_information": [r["name"] for r in rows if not (r["license_expression"] or
                                                                             r["license_field_first_line"] or
                                                                             r["license_classifiers"] or
                                                                             r["license_files"])],
            "items_requiring_review": [f"{r['name']}: {x}" for r in rows for x in r["requires_review"]],
        },
        "note": "Generated from installed wheel metadata. Not legal advice; obligations are assessed in "
                "docs/THIRD_PARTY_LICENSES.md.",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    inv = inventory()
    text = json.dumps(inv, indent=2)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(json.dumps(inv["summary"], indent=2))
    return 1 if inv["summary"]["without_licence_information"] else 0


if __name__ == "__main__":
    sys.exit(main())
