"""Retained Twisted Tracker reference renders (scripts/product/twisted_tracker/reference.py): the fixed-point storage
round-trips within half a step, tampering is detected, a changed render is reported, and the committed archives match
their recorded SHA-256 (binary files: no line-ending dependence)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib

import numpy as np
import pytest
from scipy.io import wavfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
REF = ROOT / "results" / "product" / "twisted_tracker" / "reference_4f3c585"
spec = importlib.util.spec_from_file_location("tt_reference", ROOT / "scripts" / "product" / "twisted_tracker" / "reference.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
HALF = 0.5 / R.SCALE


def _renders(tmp: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    rng = np.random.default_rng(20261208)
    drums, player = tmp / "drums", tmp / "player"
    drums.mkdir(); player.mkdir()
    n = 6000
    t = np.arange(n) / 48000
    a = (0.9 * np.sin(2 * np.pi * 82 * t) * np.exp(-8 * t)).astype(np.float32)
    b = (0.3 * rng.standard_normal(n) * np.exp(-20 * t)).astype(np.float32)
    wavfile.write(drums / "808_48000_KICK_single.wav", 48000, np.stack([a, a], axis=1))
    wavfile.write(drums / "909_44100_RIDE_single.wav", 44100, np.stack([b, b], axis=1))
    wavfile.write(player / "A500_SAMPLE_single.wav", 48000, np.stack([a, 0.5 * b], axis=1).astype(np.float32))
    return drums, player


def test_round_trip_is_within_half_a_step_and_originals_are_recognised(tmp_path):
    drums, player = _renders(tmp_path)
    idx = R.pack(drums, player, tmp_path / "ref", {"case": "test"})
    assert len(idx["files"]) == 3 and set(idx["groups"]) == {"drums_808_48000", "drums_909_44100", "player"}
    assert idx["files"]["A500_SAMPLE_single"]["right_equals_left"] is False
    _, data = R.load(tmp_path / "ref")
    for name, x in data.items():
        folder = player if name.startswith("A500") else drums
        _, orig = wavfile.read(folder / f"{name}.wav")
        assert np.abs(x - orig.astype(np.float64)).max() <= HALF * 1.0000001
    s = R.compare(tmp_path / "ref", [drums, player])["summary"]
    assert s["compared"] == s["bit_identical"] == s["within_storage_precision"] == 3 and not s["missing"]


def test_a_changed_render_is_reported_with_its_size(tmp_path):
    drums, player = _renders(tmp_path)
    R.pack(drums, player, tmp_path / "ref", {})
    f = drums / "808_48000_KICK_single.wav"
    sr, x = wavfile.read(f)
    y = x.copy()
    y[1234, 0] += np.float32(1e-3)
    wavfile.write(f, sr, y)
    res = R.compare(tmp_path / "ref", [drums, player])
    row = next(r for r in res["files"] if r["file"] == "808_48000_KICK_single")
    assert row["bit_identical_to_original"] is False and row["within_storage_precision"] is False
    assert row["first_differing_sample"] == 1234 and abs(row["max_abs_difference"] - 1e-3) < 2 * HALF
    assert res["summary"]["bit_identical"] == 2
    # a render of another length is reported as not comparable, never silently truncated
    wavfile.write(f, sr, y[:-10])
    assert next(r for r in R.compare(tmp_path / "ref", [drums, player])["files"] if r["file"].startswith("808"))["comparable"] is False
    # a missing render is listed
    f.unlink()
    assert R.compare(tmp_path / "ref", [drums, player])["summary"]["missing"] == ["808_48000_KICK_single"]


def test_tampered_archive_is_refused(tmp_path):
    drums, player = _renders(tmp_path)
    R.pack(drums, player, tmp_path / "ref", {})
    arc = tmp_path / "ref" / "player.xz"
    b = bytearray(arc.read_bytes())
    b[len(b) // 2] ^= 0x01
    arc.write_bytes(bytes(b))
    with pytest.raises(ValueError):
        R.load(tmp_path / "ref")


def test_mutation_first_difference_coding_would_not_round_trip():
    x = np.cumsum(np.arange(50.0)) / 1000.0
    d = R._encode(x)
    assert np.abs(R._decode(d) - x).max() <= HALF
    assert np.abs(np.cumsum(d.astype(np.int64)) / R.SCALE - x).max() > 100 * HALF     # one integration is not the inverse


def test_committed_reference_is_intact_and_complete():
    idx = json.loads((REF / "index.json").read_text())
    assert idx["format"] == R.FORMAT and len(idx["files"]) == 310
    assert idx["meta"]["product_commit"].startswith("4f3c5858")
    assert sum(1 for f in idx["files"].values() if f["kind"] == "drums") == 280
    for g in idx["groups"].values():
        assert hashlib.sha256((REF / g["archive"]).read_bytes()).hexdigest() == g["sha256"]
    # the committed measurement record and the reference agree on the original renders' hashes
    rec = json.loads((ROOT / "results" / "product" / "twisted_tracker" / "2026-12-08" / "retrigger_measurements.json").read_text())
    known = {**rec["baseline_render_sha256"]["drums"], **rec["baseline_render_sha256"]["player"]}
    assert {f"{k}.wav": v["original_float_wav_sha256"] for k, v in idx["files"].items()} == known


def test_tolerance_separates_a_rounding_sized_difference_from_a_change(tmp_path):
    drums, player = _renders(tmp_path)
    R.pack(drums, player, tmp_path / "ref", {})
    f = drums / "808_48000_KICK_single.wav"
    sr, x = wavfile.read(f)
    y = x.copy()
    y[100, 0] += np.float32(1.2e-6)                       # the size fused multiply-add was measured to cause
    wavfile.write(f, sr, y)
    g = drums / "909_44100_RIDE_single.wav"
    sr2, x2 = wavfile.read(g)
    z = x2.copy()
    z[200, 1] += np.float32(1e-3)                         # a change
    wavfile.write(g, sr2, z)
    s = R.compare(tmp_path / "ref", [drums, player], R.PROVISIONAL_CROSS_BUILD_TOLERANCE)["summary"]
    assert s["within_tolerance"] == 2 and s["beyond_tolerance"] == ["909_44100_RIDE_single"] and s["bit_identical"] == 1
    # without a tolerance nothing is classed: the fields stay empty rather than defaulting to "same"
    s0 = R.compare(tmp_path / "ref", [drums, player])["summary"]
    assert s0["within_tolerance"] is None and s0["beyond_tolerance"] is None
    # mutation: a tolerance as loose as -40 dBFS would hide the change
    assert R.compare(tmp_path / "ref", [drums, player], 1e-2)["summary"]["beyond_tolerance"] == []
    assert R.PROVISIONAL_CROSS_BUILD_TOLERANCE == 1e-5

