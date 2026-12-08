"""Retained reference renders of Twisted Tracker, for comparison against future builds (OWNER-024).

The 310 headless renders of product commit 4f3c5858 are kept in the repository in a compact fixed-point form:
left and right channels as integers at a scale of 2**22 per unit (step 2.4e-7, about -132 dBFS; rounding error at most
half a step), second-differenced and LZMA-compressed, one archive per group. The SHA-256 of each original float WAV
is kept in the index, so a bit-identical rebuild can still be recognised exactly.

    reference.py pack   --drums DIR --player DIR --out REFDIR --meta JSON     write the archives and index.json
    reference.py verify --ref REFDIR [--drums DIR --player DIR]             archive integrity; optionally vs originals
    reference.py unpack --ref REFDIR --out DIR                               float32 WAV files (fixed-point precision)
    reference.py compare --ref REFDIR --drums DIR --player DIR --out JSON    a new build's renders against the reference

Measurement only: `compare` reports differences; it gives no verdict.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import math
import pathlib

import numpy as np
from scipy.io import wavfile

SCALE_BITS = 22
SCALE = float(2 ** SCALE_BITS)
FORMAT = "dsp-lab-reference-renders/1"
# Provisional cross-build tolerance on the largest absolute sample difference (-100 dBFS). Measured basis
# (docs/reports/PRODUCT_TEST_TWISTED_TRACKER_02.md section 5): clang against g++ on x86-64 is bit-identical on all 310
# renders; fused multiply-add contraction (as ARM64 compilers apply by default) moves them by at most 1.2e-6. The
# product's own heritage test uses the same 1e-5. A real macOS or Windows pair has not been measured yet, and the
# platform maths libraries are not covered by the compiler experiment: hence provisional.
PROVISIONAL_CROSS_BUILD_TOLERANCE = 1.0e-5


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _group(kind: str, name: str) -> str:
    if kind == "player":
        return "player"
    machine, sr = name.split("_")[:2]
    return f"drums_{machine}_{sr}"


def _encode(x: np.ndarray) -> np.ndarray:
    q = np.round(x.astype(np.float64) * SCALE).astype(np.int64)
    if np.abs(q).max(initial=0) >= 2 ** 29:
        raise ValueError("sample outside the fixed-point range")
    return np.diff(q, n=2, prepend=[0, 0]).astype("<i4")


def _decode(d: np.ndarray) -> np.ndarray:
    return np.cumsum(np.cumsum(d.astype(np.int64))).astype(np.float64) / SCALE


def pack(drums: pathlib.Path, player: pathlib.Path, out: pathlib.Path, meta: dict) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    groups: dict[str, list] = {}
    for kind, d in (("drums", drums), ("player", player)):
        for f in sorted(d.glob("*.wav")):
            groups.setdefault(_group(kind, f.stem), []).append((kind, f))
    index = {"format": FORMAT, "scale_bits": SCALE_BITS, "encoding": "int32 little-endian second differences, LZMA (xz)",
             "meta": meta, "groups": {}, "files": {}}
    for g, items in sorted(groups.items()):
        blob = bytearray()
        for kind, f in items:
            sr, x = wavfile.read(f)
            if x.dtype != np.float32 or x.ndim != 2 or x.shape[1] != 2:
                raise ValueError(f"{f}: expected float32 stereo")
            mono = bool(np.array_equal(x[:, 0], x[:, 1]))
            chans = [x[:, 0]] if mono else [x[:, 0], x[:, 1]]
            offset = len(blob)
            for c in chans:
                blob += _encode(c).tobytes()
            index["files"][f.stem] = {"kind": kind, "group": g, "fs_hz": int(sr), "samples": int(x.shape[0]),
                                      "right_equals_left": mono, "offset": offset,
                                      "peak": float(np.abs(x).max()), "original_float_wav_sha256": _sha(f.read_bytes())}
        packed = lzma.compress(bytes(blob), preset=6)
        (out / f"{g}.xz").write_bytes(packed)
        index["groups"][g] = {"archive": f"{g}.xz", "sha256": _sha(packed), "bytes": len(packed), "raw_bytes": len(blob)}
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    return index


def load(ref: pathlib.Path) -> tuple[dict, dict[str, np.ndarray]]:
    """Return the index and, per file, an array of shape (samples, 2) at fixed-point precision."""
    index = json.loads((ref / "index.json").read_text())
    if index.get("format") != FORMAT:
        raise ValueError("unknown reference format")
    raw = {}
    for g, rec in index["groups"].items():
        packed = (ref / rec["archive"]).read_bytes()
        if _sha(packed) != rec["sha256"]:
            raise ValueError(f"archive {rec['archive']} does not match its recorded SHA-256")
        raw[g] = lzma.decompress(packed)
    out = {}
    for name, rec in index["files"].items():
        n, b = rec["samples"], raw[rec["group"]]
        k = 1 if rec["right_equals_left"] else 2
        d = np.frombuffer(b, dtype="<i4", count=n * k, offset=rec["offset"]).reshape(k, n)
        left = _decode(d[0])
        right = left if k == 1 else _decode(d[1])
        out[name] = np.stack([left, right], axis=1)
    return index, out


def _db(v: float) -> float | None:
    return 20.0 * math.log10(v) if v > 0 else None


def compare(ref: pathlib.Path, dirs: list[pathlib.Path], tolerance: float | None = None) -> dict:
    index, data = load(ref)
    found = {f.stem: f for d in dirs for f in sorted(d.glob("*.wav"))}
    rows, missing = [], sorted(set(index["files"]) - set(found))
    half_step = 0.5 / SCALE
    for name in sorted(set(index["files"]) & set(found)):
        rec = index["files"][name]
        f = found[name]
        sr, x = wavfile.read(f)
        row: dict = {"file": name, "bit_identical_to_original": _sha(f.read_bytes()) == rec["original_float_wav_sha256"]}
        r = data[name]
        if int(sr) != rec["fs_hz"] or x.shape != r.shape:
            row.update({"comparable": False, "reason": "sample rate or length differs",
                        "fs_hz": int(sr), "samples": int(x.shape[0])})
        else:
            diff = np.abs(x.astype(np.float64) - r)
            m = float(diff.max())
            rms = float(np.sqrt(np.mean(diff ** 2)))
            row.update({"comparable": True, "max_abs_difference": m, "max_abs_difference_db_re_peak": _db(m / rec["peak"]) if rec["peak"] else None,
                        "rms_difference_dbfs": _db(rms), "within_storage_precision": bool(m <= half_step * 1.0000001),
                        "within_tolerance": (bool(m <= tolerance) if tolerance is not None else None),
                        "first_differing_sample": int(np.argmax(diff.max(axis=1) > half_step * 1.0000001)) if m > half_step * 1.0000001 else None})
        rows.append(row)
    comparable = [r for r in rows if r.get("comparable")]
    return {"purpose": "new renders against the retained reference; measurement only, no verdict",
            "reference_meta": index["meta"], "storage_half_step": half_step, "tolerance": tolerance,
            "tolerance_note": "a difference within the tolerance is consistent with another compiler or processor; "
                              "it is not proof that nothing changed, and a difference beyond it is a change in the "
                              "audio, reported with its size, not a verdict",
            "summary": {"reference_files": len(index["files"]), "compared": len(rows), "missing": missing,
                        "extra": sorted(set(found) - set(index["files"])),
                        "bit_identical": sum(r["bit_identical_to_original"] for r in rows),
                        "within_storage_precision": sum(r["within_storage_precision"] for r in comparable),
                        "not_comparable": len(rows) - len(comparable),
                        "within_tolerance": (sum(bool(r["within_tolerance"]) for r in comparable) if tolerance is not None else None),
                        "beyond_tolerance": (sorted(r["file"] for r in comparable if not r["within_tolerance"]) if tolerance is not None else None),
                        "largest_difference_db_re_peak": max((r["max_abs_difference_db_re_peak"] for r in comparable
                                                              if r["max_abs_difference_db_re_peak"] is not None), default=None)},
            "files": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pack"); p.add_argument("--drums", type=pathlib.Path, required=True); p.add_argument("--player", type=pathlib.Path, required=True)
    p.add_argument("--out", type=pathlib.Path, required=True); p.add_argument("--meta", default="{}")
    p = sub.add_parser("verify"); p.add_argument("--ref", type=pathlib.Path, required=True)
    p.add_argument("--drums", type=pathlib.Path); p.add_argument("--player", type=pathlib.Path)
    p = sub.add_parser("unpack"); p.add_argument("--ref", type=pathlib.Path, required=True); p.add_argument("--out", type=pathlib.Path, required=True)
    p = sub.add_parser("compare"); p.add_argument("--ref", type=pathlib.Path, required=True)
    p.add_argument("--drums", type=pathlib.Path, required=True); p.add_argument("--player", type=pathlib.Path, required=True)
    p.add_argument("--out", type=pathlib.Path, required=True)
    p.add_argument("--tolerance", type=float, default=None,
                   help=f"largest absolute difference treated as a compiler or platform effect (provisional: {PROVISIONAL_CROSS_BUILD_TOLERANCE})")
    a = ap.parse_args()
    if a.cmd == "pack":
        idx = pack(a.drums, a.player, a.out, json.loads(a.meta))
        print(f"{len(idx['files'])} files in {len(idx['groups'])} archives, {sum(g['bytes'] for g in idx['groups'].values()) / 1e6:.1f} MB")
        return 0
    if a.cmd == "verify":
        index, data = load(a.ref)            # raises when an archive does not match its hash
        print(f"archives intact: {len(index['groups'])}; files: {len(data)}")
        if a.drums and a.player:
            res = compare(a.ref, [a.drums, a.player])["summary"]
            print(json.dumps(res))
            ok = res["compared"] == res["reference_files"] and res["bit_identical"] == res["compared"] == res["within_storage_precision"]
            return 0 if ok else 1
        return 0
    if a.cmd == "unpack":
        index, data = load(a.ref)
        a.out.mkdir(parents=True, exist_ok=True)
        for name, x in data.items():
            wavfile.write(a.out / f"{name}.wav", index["files"][name]["fs_hz"], x.astype(np.float32))
        print(f"{len(data)} files written")
        return 0
    res = compare(a.ref, [a.drums, a.player], a.tolerance)
    a.out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["summary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
