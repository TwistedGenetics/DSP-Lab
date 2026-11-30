"""Offline consistency check of the hashed lock files (LAB-M1-010).

Verifies, without network access:
1. every lock entry is an exact ``name==version`` pin with at least one
   SHA-256 hash, and the locks contain exactly the pins of the .in files;
2. the pyproject dependencies equal the runtime pins and the dev extras are
   pinned in dev.in at the same versions;
3. the pin set is transitively closed for every target reference environment
   (CPython 3.13 on macOS arm64, Windows x64, Linux x86-64): each dependency
   that a locked distribution declares (requires_dist in lock-metadata.json,
   markers evaluated for the target) is locked at a version satisfying the
   declared specifier;
4. every locked distribution has an installable wheel for every target
   (wheel_coverage recorded by generate_hashed_locks.py) and a licence record.

The authoritative proof of (3) is still the fresh install with
``pip install --require-hashes`` in CI on each platform; this check explains a
failure before it happens. Requires ``packaging`` (pinned dev dependency).

Usage: python scripts/deps/check_locks.py   (exit 0 = consistent, 1 = problems listed)
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[2]
REQ = ROOT / "requirements"
PIN = re.compile(r"^([A-Za-z0-9_.\-]+)==([A-Za-z0-9_.\-+!]+)\s*(?:;\s*(.*))?$")
HASH = re.compile(r"--hash=sha256:([0-9a-f]{64})")


def reference_python() -> str:
    return (ROOT / ".python-version").read_text(encoding="utf-8").strip()


def targets() -> dict[str, dict[str, str]]:
    py = reference_python()
    base = {"python_version": ".".join(py.split(".")[:2]), "python_full_version": py,
            "implementation_name": "cpython", "platform_python_implementation": "CPython"}
    return {
        "macos-arm64": {**base, "sys_platform": "darwin", "platform_system": "Darwin", "os_name": "posix",
                        "platform_machine": "arm64"},
        "windows-x64": {**base, "sys_platform": "win32", "platform_system": "Windows", "os_name": "nt",
                        "platform_machine": "AMD64"},
        "linux-x64": {**base, "sys_platform": "linux", "platform_system": "Linux", "os_name": "posix",
                      "platform_machine": "x86_64"},
    }


def read_pins(path: Path, seen: set[Path] | None = None) -> dict[str, tuple[str, str | None]]:
    """name -> (version, marker) from an .in file (follows -r includes)."""
    seen = seen or set()
    seen.add(path)
    pins: dict[str, tuple[str, str | None]] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("-r "):
            pins.update(read_pins(path.parent / line[3:].strip(), seen))
            continue
        m = PIN.match(line)
        if not m:
            raise ValueError(f"{path.name}: not an exact pin: {raw!r}")
        pins[canonicalize_name(m.group(1))] = (m.group(2), (m.group(3) or "").strip() or None)
    return pins


def read_lock(path: Path) -> tuple[dict[str, tuple[str, str | None, list[str]]], list[str]]:
    """name -> (version, marker, hashes) from a hashed lock (follows -r includes)."""
    problems: list[str] = []
    entries: dict[str, tuple[str, str | None, list[str]]] = {}
    text = path.read_text(encoding="utf-8").replace("\\\n", " ")
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("-r "):
            sub, sub_problems = read_lock(path.parent / line[3:].strip())
            entries.update(sub)
            problems += sub_problems
            continue
        hashes = HASH.findall(line)
        spec = HASH.sub("", line).strip()
        m = PIN.match(spec)
        if not m:
            problems.append(f"{path.name}: not an exact pin: {spec!r}")
            continue
        if not hashes:
            problems.append(f"{path.name}: {m.group(1)} has no SHA-256 hash")
        entries[canonicalize_name(m.group(1))] = (m.group(2), (m.group(3) or "").strip() or None, hashes)
    return entries, problems


def check() -> list[str]:
    problems: list[str] = []
    meta = json.loads((REQ / "lock-metadata.json").read_text(encoding="utf-8"))["packages"]
    meta = {canonicalize_name(k): v for k, v in meta.items()}
    for stem in ("runtime", "dev"):
        pins = read_pins(REQ / f"{stem}.in")
        lock, lp = read_lock(REQ / f"{stem}.lock.txt")
        problems += lp
        for name, (ver, marker) in pins.items():
            if name not in lock:
                problems.append(f"{stem}.lock.txt lacks {name}=={ver}")
            elif lock[name][0] != ver or (lock[name][1] or None) != marker:
                problems.append(f"{stem}.lock.txt pins {name}=={lock[name][0]} ; {lock[name][1]} "
                                f"but {stem}.in pins {ver} ; {marker} (regenerate the locks)")
        for name in set(lock) - set(pins):
            problems.append(f"{stem}.lock.txt has {name} which {stem}.in does not pin")

    # pyproject vs pins
    py = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    runtime = read_pins(REQ / "runtime.in")
    dev = read_pins(REQ / "dev.in")
    deps = {canonicalize_name(Requirement(d).name): Requirement(d) for d in py["dependencies"]}
    if set(deps) != set(runtime):
        problems.append(f"pyproject dependencies {sorted(deps)} != runtime.in pins {sorted(runtime)}")
    for name, req in deps.items():
        if name in runtime and str(req.specifier) != f"=={runtime[name][0]}":
            problems.append(f"pyproject pins {req} but runtime.in pins {name}=={runtime[name][0]}")
    for d in py.get("optional-dependencies", {}).get("dev", []):
        req = Requirement(d)
        name = canonicalize_name(req.name)
        if name not in dev or str(req.specifier) != f"=={dev[name][0]}":
            problems.append(f"pyproject dev extra {req} is not the dev.in pin")
    rp = py.get("requires-python", "")
    if rp != ">=3.13,<3.14":
        problems.append(f"requires-python is {rp!r}; LAB-M1-009 policy is '>=3.13,<3.14'")

    # closure, coverage and licence records per target
    lock_all, _ = read_lock(REQ / "dev.lock.txt")
    for tname, env in targets().items():
        active = {n: v for n, v in lock_all.items() if v[1] is None or Marker(v[1]).evaluate(env)}
        for name, (ver, _, _) in active.items():
            m = meta.get(name)
            if m is None:
                problems.append(f"lock-metadata.json has no record for {name}")
                continue
            if m.get("version") != ver:
                problems.append(f"lock-metadata.json records {name} {m.get('version')}, lock pins {ver}")
            if not m.get("wheel_coverage", {}).get(tname):
                problems.append(f"{name}=={ver}: no wheel recorded for {tname}")
            if not (m.get("license_expression") or m.get("license") or m.get("license_classifiers")):
                problems.append(f"{name}=={ver}: no licence information recorded")
            for rd in m.get("requires_dist") or []:
                req = Requirement(rd)
                if req.marker is not None and not req.marker.evaluate({**env, "extra": ""}):
                    continue
                dep = canonicalize_name(req.name)
                if dep not in active:
                    problems.append(f"[{tname}] {name}=={ver} requires {req} which is not locked for this target")
                elif not req.specifier.contains(active[dep][0], prereleases=True):
                    problems.append(f"[{tname}] {name}=={ver} requires {req}; lock has {dep}=={active[dep][0]}")
    return problems


def main() -> int:
    problems = check()
    for p in problems:
        print(f"PROBLEM: {p}")
    if not problems:
        print(f"Hashed locks consistent: exact pins, SHA-256 hashes, transitive closure and wheel coverage for "
              f"{', '.join(targets())} (CPython {reference_python()}).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
