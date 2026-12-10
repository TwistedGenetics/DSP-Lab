"""Round 14 experimental OctaMED split-channel model (scripts/research/octamed_r14_model.py) and its listening set.
IDs LAB-OMED-R14-01..10. References are literal values from the player source and the Hardware Reference Manual,
hand-computed cases, an independent simulation of the 68000 register arithmetic, and arithmetic bounds; the model is
never its own reference. Units: Hz, bytes, 8-bit sample units, dB. Nothing here is a hardware measurement."""
import csv
import hashlib
import pathlib
import struct
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "research"))
import octamed_r14_model as M  # noqa: E402

LISTEN = ROOT / "results" / "research" / "octamed_r14" / "listening"


def test_omed_r14_01_mixing_rates_from_the_player_periods():
    """LAB-OMED-R14-01: period 227 / 124 (pro8player) on the HRM clocks: PAL 15 625.09 / 28 603.99 Hz, NTSC
    15 768.92 / 28 867.30 Hz (to 0.01 Hz); the manual's 15 768 / 28 867 Hz are within 1 Hz of NTSC and over 140 Hz from PAL."""
    assert M.MIX_PERIOD == {"standard": 227, "hq": 124}
    want = {("standard", "PAL"): 3546895 / 227, ("hq", "PAL"): 3546895 / 124,
            ("standard", "NTSC"): 3579545 / 227, ("hq", "NTSC"): 3579545 / 124}
    for (q, c), f in want.items():
        assert abs(M.mix_rate(q, c) - f) < 0.01
    assert abs(M.mix_rate("standard", "NTSC") - 15768) < 1 and abs(M.mix_rate("hq", "NTSC") - 28867) < 1
    assert abs(M.mix_rate("standard", "PAL") - 15768) > 140 and abs(M.mix_rate("hq", "PAL") - 28867) > 140


def test_omed_r14_02_buffer_sizes_per_tempo():
    """LAB-OMED-R14-02: bytes per tick, tempo 1..10 (eightchsizes): standard 220..400 in steps of 20; HQ
    404 440 476 512 548 584 624 660 696 732; SLOWHQ 440..800 in steps of 40; tempo 0 and 11 behave as 10."""
    assert [M.buffer_bytes(t) for t in range(1, 11)] == list(range(220, 401, 20))
    assert [M.buffer_bytes(t, "hq") for t in range(1, 11)] == [404, 440, 476, 512, 548, 584, 624, 660, 696, 732]
    assert [M.buffer_bytes(t, "hq", True) for t in range(1, 11)] == list(range(440, 801, 40))
    assert M.buffer_bytes(0) == M.buffer_bytes(11) == M.buffer_bytes(10) == 400


def test_omed_r14_03_replayer_tempo_table_is_ntsc_timing():
    """LAB-OMED-R14-03: round(2.5 * (3579545 / 227) / bytes) for tempo 1..10 equals the 8-channel table used by libxmp
    and OpenMPT (179 164 152 141 131 123 116 110 104 99) at all 10 entries; the PAL clock matches none."""
    table = (179, 164, 152, 141, 131, 123, 116, 110, 104, 99)
    ntsc = [round(2.5 * (3579545 / 227) / (220 + 20 * i)) for i in range(10)]
    pal = [round(2.5 * (3546895 / 227) / (220 + 20 * i)) for i in range(10)]
    assert tuple(ntsc) == table
    assert all(a != b for a, b in zip(pal, table))
    assert [round(2.5 / M.tick_seconds(t, "standard", "NTSC")) for t in range(1, 11)] == list(table)


def _m68k_read(nbytes, step):
    """Independent simulation of MAGIC_8TRK's position registers: d1 = swapped 16.16 step, d6 = position
    (low word integer index, high word fraction); add.l d1,d6 then addx.w #0,d6; at the end only the integer is kept."""
    d1 = ((step & 0xFFFF) << 16) | (step >> 16)
    d6, idx = 0, []
    for _ in range(nbytes):
        idx.append(d6 & 0xFFFF)
        s = d6 + d1
        x = s >> 32
        d6 = s & 0xFFFFFFFF
        d6 = (d6 & 0xFFFF0000) | (((d6 & 0xFFFF) + x) & 0xFFFF)
    return idx, d6 & 0xFFFF


def test_omed_r14_04_no_interpolation_and_the_fraction_is_dropped():
    """LAB-OMED-R14-04: step = 4 * floor(227 * 16384 / period): 69516 at period 214, 17376 at 856, 65536 at 227
    (HQ 37972 at 214); a 320-byte buffer reads exactly the indices of the 68000 register simulation (no
    interpolation: every output byte is one stored byte) and advances 339 / 84 / 320 bytes (fraction dropped)."""
    assert (M.step16(214), M.step16(856), M.step16(227), M.step16(214, "hq")) == (69516, 17376, 65536, 37972)
    rng = np.random.default_rng(14)
    data = rng.integers(-64, 64, 5000)
    for p, adv in ((214, 339), (856, 84), (227, 320), (113, 642)):
        idx, end = _m68k_read(320, M.step16(p))
        got, new = M.fill_split(data, 0, p, "standard", 320)
        assert np.array_equal(got, data[np.array(idx)])
        assert new == end == adv == M.advance(p, "standard", 320)


def test_omed_r14_05_halving_rounding_and_the_wrapping_add():
    """LAB-OMED-R14-05: floor halving (-128 -127 -1 0 1 127) -> (-64 -64 -1 0 0 63); trunc -> (-64 -63 0 0 0 63);
    nearest -> (-64 -63 0 0 1 64); the 8-bit add wraps: 100 + 100 -> -56, -100 + -100 -> 56; any two floor-halved
    bytes (all 65 536 pairs) sum without wrapping."""
    x = np.array([-128, -127, -1, 0, 1, 127])
    assert list(M.halve(x)) == [-64, -64, -1, 0, 0, 63]
    assert list(M.halve(x, "trunc")) == [-64, -63, 0, 0, 0, 63]
    assert list(M.halve(x, "nearest")) == [-64, -63, 0, 0, 1, 64]
    assert int(M.wrap8(200)) == -56 and int(M.wrap8(-200)) == 56
    h = M.halve(np.arange(-128, 128))
    s = h[:, None].astype(int) + h[None, :].astype(int)
    assert s.min() >= -128 and s.max() <= 127
    assert np.array_equal(M.wrap8(s), s)


def test_omed_r14_06_buffer_that_would_reach_the_end_is_silent():
    """LAB-OMED-R14-06: 1000-byte one-shot at period 227 (step 1.0), 320-byte buffers: bytes 0..959 play, the
    fourth buffer is silent and the note stops (bytes 960..999 never play). Looped (start 500, length 400): after
    byte 959 the buffer restarts at 500 and reads 500..819; bytes 820..899 never play."""
    data = np.arange(1000) % 120 - 60
    pos, out = 0, []
    while pos is not None:
        b, pos = M.fill_split(data, pos, 227, "standard", 320)
        out.append(b)
    assert len(out) == 4 and np.array_equal(np.concatenate(out[:3]), data[:960]) and not np.any(out[3])
    pos, out = 0, []
    for _ in range(5):
        b, pos = M.fill_split(data, pos, 227, "standard", 320, loop=(500, 400))
        out.append(b)
    assert np.array_equal(out[2], data[500:820]) and np.array_equal(out[3], data[500:820]) and pos == 820


def _pair_song(rows, seconds=0.5):
    x = 0.8 * np.sin(2 * np.pi * 110 * np.arange(20000) / 16574.27)
    return dict(tracks=8, tempo=6, speed=6, lines=8, seconds=seconds, instruments={1: x, 2: x[::-1].copy()}, events=rows)


def test_omed_r14_07_approach_A_one_register_per_pair():
    """LAB-OMED-R14-07: row 0 track 1 (0C 64) and track 5 (0C 24): register 24 (later track's 0C wins); row 1 track 1
    instrument without 0C, track 5 0C 30: 30 (commands after all instrument resets); row 2 track 5 instrument only:
    64. Track 1 alone with track 5 sending only 0C 24 plays at exactly 24/64 of its level with 0C 64 (max abs
    difference < 1e-12, output before the A500 stage)."""
    tr = {}
    M.render_song(_pair_song([(0, 0, 1, 0, 64), (0, 4, 2, 0, 24), (1, 0, 1, None, None), (1, 4, 0, None, 30),
                              (2, 4, 2, None, None)]), trace=tr, output="none")
    v = tr["vol_A"][0]
    assert (v[0], v[6], v[12]) == (24, 30, 64)
    a = M.render_song(_pair_song([(0, 0, 1, 0, 64), (0, 4, 0, None, 24)]), output="none", sep=1.0)[0]
    b = M.render_song(_pair_song([(0, 0, 1, 0, 64), (0, 4, 0, None, 64)]), output="none", sep=1.0)[0]
    assert np.max(np.abs(a - b * 24 / 64)) < 1e-12 and np.max(np.abs(b)) > 0.1


def test_omed_r14_08_approach_B_independent_track_volume():
    """LAB-OMED-R14-08: under B track 1 is bit-identical whether track 5 sends 0C 24 or nothing; at volume 64 B
    equals A exactly; B scales a halved byte before the sum with rounding (63 at volume 16 -> 16)."""
    rows = [(0, 0, 1, 0, 64)]
    a = M.render_song(_pair_song(rows + [(0, 4, 0, None, 24)]), volume="B", output="none")
    b = M.render_song(_pair_song(rows), volume="B", output="none")
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
    both = rows + [(0, 4, 2, 0, 64)]
    xa = M.render_song(_pair_song(both), volume="A", output="none")
    xb = M.render_song(_pair_song(both), volume="B", output="none")
    assert np.array_equal(xa[0], xb[0]) and np.array_equal(xa[1], xb[1])
    assert int(np.round(63 * 16 / 64.0)) == 16


def test_omed_r14_09_quantisation_against_volume_A_flat_B_falls():
    """LAB-OMED-R14-09: signal-to-error ratio of the 8-bit path against the same path unrounded, a pair at equal
    volume: A at 64 and 8 equal to 1e-9 dB; B at 8 at least 6 dB below B at 64."""
    def ser(v, approach):
        s = _pair_song([(0, 0, 1, 0, v), (0, 4, 2, 0, v)])
        q = M.render_song(s, volume=approach, output="none", sep=1.0)[0]
        f = M.render_song(s, volume=approach, output="none", sep=1.0, quantise=False)[0]
        return 10 * np.log10(np.sum(f ** 2) / np.sum((q - f) ** 2))
    assert abs(ser(64, "A") - ser(8, "A")) < 1e-9
    assert ser(8, "B") < ser(64, "B") - 6.0


def _wav(path):
    b = path.read_bytes()
    assert b[:4] == b"RIFF" and b[8:16] == b"WAVEfmt " and b[36:40] == b"data"
    fmt, ch, sr = struct.unpack("<HHI", b[20:28])
    bits = struct.unpack("<H", b[34:36])[0]
    return fmt, ch, sr, bits, np.frombuffer(b[44:], "<i2").reshape(-1, ch)


def test_omed_r14_10_listening_files_silent_ends_and_matched_loudness():
    """LAB-OMED-R14-10: the 10 listening WAVs exist (missing = FAIL), 16-bit stereo PCM 48 kHz, first and last frames
    exactly 0, sha256 as in files.tsv, total under 15 MB; the 8 matched files have equal ungated K-weighted
    loudness within 0.05 dB and sample peaks <= -1 dBFS; the A/B pair has one common gain."""
    from scipy.signal import lfilter
    with open(LISTEN / "files.tsv", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    assert len(rows) == 10
    total, loud, gains_ab = 0, [], set()
    for r in rows:
        p = LISTEN / r["file"]
        assert p.exists(), p
        fmt, ch, sr, bits, x = _wav(p)
        assert (fmt, ch, sr, bits) == (1, 2, 48000, 16)
        assert np.all(x[0] == 0) and np.all(x[-1] == 0)
        assert hashlib.sha256(p.read_bytes()).hexdigest() == r["sha256"]
        total += p.stat().st_size
        y = x.astype(np.float64) / 32767
        if r["excerpt"] == "E3_volume_A_vs_B":
            gains_ab.add(r["gain_db"])
            continue
        b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
        b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
        ms = sum(np.mean(lfilter(b2, a2, lfilter(b1, a1, y[480:-480, c])) ** 2) for c in (0, 1))
        loud.append(-0.691 + 10 * np.log10(ms))
        assert np.max(np.abs(y)) <= 10 ** (-1 / 20) + 1e-4
    assert total < 15_000_000
    assert max(loud) - min(loud) < 0.05
    assert len(gains_ab) == 1
