"""PB-008 round 16 (ROUND_16.md s5, TASK.md s3; decision sheet C14): the fixed release candidates against the s5
preservation list, and an instrument replaced in place while tails sound. IDs LAB-PB008-R16-06..13.

Skipped unless the driver builds are named:
  DSP_LAB_TT_CP6 = checkpoint 6 engine (Paula-s-Revenge 7657b14)  DSP_LAB_TT_C15 = b3.1/checkpoint-7 f80ab40 (round 15 in)
  DSP_LAB_TT_C14 = f80ab40 + c14_droptailsof_candidate.diff        DSP_LAB_TT_ASAN = the C14 build with ASan/UBSan

Reference: the incoming note's preservation is shown without a model of it: D = on - off must not depend on which note
comes in (linearity of the mix), must be exactly 0 outside the release window, and must be the same at every block size.
Known-defect controls: the product's safety limiter and A500 8-bit 8CH GRIT make D depend on the incoming note, and the
tests require the analysis to see both. Units: full-scale sample values."""
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"))
import pb008_r16_c14_instrument_replace as C  # noqa: E402
import pb008_r16_release_preservation as P  # noqa: E402

CP6, C15 = os.environ.get("DSP_LAB_TT_CP6"), os.environ.get("DSP_LAB_TT_C15")
C14, ASAN = os.environ.get("DSP_LAB_TT_C14"), os.environ.get("DSP_LAB_TT_ASAN")


def _have(*b):
    return all(x and os.path.exists(x) for x in b)


engine = pytest.mark.skipif(not _have(CP6, C15), reason="needs DSP_LAB_TT_CP6 and DSP_LAB_TT_C15 driver builds")
c14 = pytest.mark.skipif(not _have(C15, C14), reason="needs DSP_LAB_TT_C15 and DSP_LAB_TT_C14 driver builds")
asan = pytest.mark.skipif(not _have(ASAN), reason="needs DSP_LAB_TT_ASAN (the C14 build with -fsanitize=address,undefined)")
SR = 48000


def _render(binary, tmp, model, cfg, only=None, extra=None):
    insts = P.material(tmp / "m")
    env = {**P.configs("head" if cfg.endswith("_stop") else "base")[cfg], **(extra or {})}
    return P.run(binary, insts, P.render_lines(model, SR, only), tmp / f"{model}_{cfg}", SR, env)


def _d(on, off, n):
    return on[n]["lr"].astype(np.float64) - off[n]["lr"].astype(np.float64)


def _independence(on, off, name, xs):
    ds = [_d(on, off, f"{name}__X{x}") for x in xs]
    return max(float(np.max(np.abs(d - ds[0]))) for d in ds[1:])


@engine
@pytest.mark.parametrize("cfg", ["r0.5", "r2", "r3"])
@pytest.mark.parametrize("binary", ["cp6", "c15"])
def test_r16_06_incoming_note_preserved_exactly_in_clean(tmp_path, cfg, binary):
    """LAB-PB008-R16-06: CLEAN, 48 kHz, raised-cosine release with skipUnsounded. For a retrigger, a note-off with a new
    key at the same sample, a stolen key voice and a 16-track burst below the limiter: D does not depend on the incoming
    note (< 1e-6), is 0.0 before the event (2 samples of band-limited step allowed) and outside [e - 2, e + L + 2 ms]."""
    b = CP6 if binary == "cp6" else C15
    names = ("seq_retrigger", "jam_noteoff_new", "jam_steal", "seq_burst16_quiet")
    off, on = _render(b, tmp_path, "CLEAN", "off", names), _render(b, tmp_path, "CLEAN", cfg, names)
    L = round(SR * float(cfg[1:]) / 1000.0)
    sc = P.scenarios(SR)
    for name in names:
        assert _independence(on, off, name, sc[name][3]) < P.TOL_IND
        d, ev = _d(on, off, f"{name}__X1"), sc[name][2]
        assert np.any(d != 0.0)                                   # (a tail was made: the check is exercised)
        s = P.support_check(d, ev, L, SR)
        assert s["outside_count"] == 0 and s["first_rel"] >= -2


@engine
def test_r16_07_known_defect_controls_limiter_and_grit(tmp_path):
    """LAB-PB008-R16-07 (controls): the analysis must see an incoming note that is NOT preserved. (a) A 16-track burst at
    the safety limiter (peak 0.9): the release's extra energy deepens the limiter's gain reduction, D depends on the
    incoming note (> 0.1). (b) A500 with 8-bit and 8CH GRIT: the tail is summed before GRIT's quantiser (> 1e-3); with
    GRIT off the same scenario is preserved (< 1e-6)."""
    names = ("seq_burst16",)
    off, on = _render(C15, tmp_path, "CLEAN", "off", names), _render(C15, tmp_path, "CLEAN", "r2", names)
    assert _independence(on, off, "seq_burst16", (1, 2, 4)) > 0.1
    assert max(np.max(np.abs(off[f"seq_burst16__X{x}"]["lr"])) for x in (1, 2, 4)) >= P.LIMIT - 1e-6
    for model, lo, hi in (("A500", 1e-3, None), ("A500_grit_off", None, P.TOL_IND)):
        off = _render(C15, tmp_path, model, "off", ("seq_retrigger",))
        on = _render(C15, tmp_path, model, "r2", ("seq_retrigger",))
        v = _independence(on, off, "seq_retrigger", (1, 2, 4))
        assert (lo is None or v > lo) and (hi is None or v < hi)


@engine
@pytest.mark.parametrize("cfg", ["r0.5_stop", "r3_stop"])
def test_r16_08_live_and_offline_bit_identical(tmp_path, cfg):
    """LAB-PB008-R16-08: every scenario (tails, STOP release, bursts, stealing, same-sample order) with the candidate on,
    rendered in chunks of 1, 64 and 4096 samples and in varying chunks (1..512), is bit-identical to 1024-sample blocks
    (Bounce.cpp's offline block). A repeat is bit-identical too."""
    ref = _render(C15, tmp_path, "CLEAN", cfg, extra={"TT_BLOCK": "1024"})
    for extra in ({"TT_BLOCK": "1"}, {"TT_BLOCK": "64"}, {"TT_BLOCK": "4096"}, {"TT_BLOCK": "512", "TT_BLOCKRND": "7"},
                  {"TT_BLOCK": "1024"}):
        r = _render(C15, tmp_path, "CLEAN", cfg, extra=extra)
        for n in ref:
            assert np.array_equal(ref[n]["lr"].view(np.uint32), r[n]["lr"].view(np.uint32)), (n, extra)


@engine
def test_r16_09_no_allocation_lock_or_write_inside_render(tmp_path):
    """LAB-PB008-R16-09: the driver's hook counts heap allocations, frees, mutex locks and write() calls inside
    Player::render. Control: its self-test makes 3, 3, 1 and 1 on purpose and must count them. Then every scenario with
    the candidate on (3 ms release and 3 ms STOP release) and off: all four counts are 0."""
    st = subprocess.run([C15], env={**os.environ, "TT_ALLOC_SELFTEST": "1"}, capture_output=True, text=True, check=True)
    assert st.stdout.split() == ["3", "3", "1", "1"]
    for cfg in ("off", "r3_stop"):
        for n, r in _render(C15, tmp_path, "CLEAN", cfg).items():
            assert r["alloc"] is not None and r["alloc"][:4] == [0, 0, 0, 0], (cfg, n)


@engine
@pytest.mark.parametrize("cfg", ["r0.5", "r2", "r3"])
def test_r16_10_same_sample_order_and_stealing_unchanged(tmp_path, cfg):
    """LAB-PB008-R16-10: two orders of a key-up and a key-down at one sample have exactly the same effect on the output
    with the release as without it (difference of differences 0.0), and checkpoint 6 and the candidate render every
    scenario bit-identically (no take-over saturation here, so 24 and 32 slots agree)."""
    on, off = _render(C15, tmp_path, "CLEAN", cfg), _render(C15, tmp_path, "CLEAN", "off")
    for x in (2, 4):
        a = on[f"jam_order_a__X{x}"]["lr"].astype(np.float64) - on[f"jam_order_b__X{x}"]["lr"].astype(np.float64)
        b = off[f"jam_order_a__X{x}"]["lr"].astype(np.float64) - off[f"jam_order_b__X{x}"]["lr"].astype(np.float64)
        assert np.max(np.abs(a - b)) <= P.TOL_IND
    base = _render(CP6, tmp_path, "CLEAN", cfg)
    for n in on:
        assert np.array_equal(on[n]["lr"].view(np.uint32), base[n]["lr"].view(np.uint32)), n


@engine
def test_r16_11_heritage_stop_unchanged_without_heritage_switch(tmp_path):
    """LAB-PB008-R16-11: the STOP release with heritageToo off leaves A500 and S950 STOP exactly as today (D = 0.0)."""
    for model in ("A500", "S950"):
        off = _render(C15, tmp_path, model, "off", ("stop_mid_line",))
        on = _render(C15, tmp_path, model, "r3_stop", ("stop_mid_line",))
        assert np.max(np.abs(_d(on, off, "stop_mid_line__X0"))) == 0.0


def _c14(binary, tmp, study, drop):
    insts = C.material(tmp / "m")
    L = C.lines(SR, study)
    env = {**C.STUDIES[study], **({"TT_DROPOF": "1"} if drop else {})}
    return L, C.run(binary, insts, [v[0] for v in L.values()], tmp / f"{study}_{drop}_{os.path.basename(binary)}", SR, env)[0]


@c14
@pytest.mark.parametrize("study", ["r3", "fade400"])
def test_r16_12_droptailsof_removes_wrong_data_and_only_its_instrument(tmp_path, study):
    """LAB-PB008-R16-12 (C14): instrument 1's data replaced 1 ms into its tail. Today (checkpoint 7): the tail plays the
    new data (error re the ideal tail > 0.1). dropTailsOf: nothing of the tail is left 64 samples (one band-limited
    step) after the replacement (D = 0.0). Replacing instrument 1 never touches instrument 2's STOP tail. Without the
    call, the C14 build is bit-identical to checkpoint 7."""
    L, today = _c14(C15, tmp_path, study, False)
    _, nodrop = _c14(C14, tmp_path, study, False)
    _, drop = _c14(C14, tmp_path, study, True)
    insts = C.material(tmp_path / "m")
    off = C.run(C15, insts, [v[0] for v in L.values()], tmp_path / "off", SR, {})[0]
    for n in today:
        assert np.array_equal(today[n], nodrop[n]), n
    n = "other_on_track__other__1ms"
    _line, e, r = L[n]
    ideal = today["other_on_track__none"] - off["other_on_track__none"]
    assert np.max(np.abs((today[n] - off[n])[r:] - ideal[r:])) > 0.1
    assert np.max(np.abs((drop[n] - off[n])[r + 64:])) == 0.0
    L2, today2 = _c14(C15, tmp_path, "stop3", False)
    _, drop2 = _c14(C14, tmp_path, "stop3", True)
    n2 = "other_on_track__other__1ms"
    assert np.array_equal(today2[n2], drop2[n2])            # (the STOP tail reads instrument 2: kept)


@asan
def test_r16_13_sanitizer_clean_with_and_without_droptailsof(tmp_path):
    """LAB-PB008-R16-13: under AddressSanitizer and UBSan, every C14 replacement (other, empty, 64 frames, stereo,
    identical; 1 sample, 1 ms, 100 ms into the tail; 2 ms, 3 ms, 400 ms tails and the STOP release), with and without
    dropTailsOf, reports nothing and exits 0."""
    insts = C.material(tmp_path / "m")
    for study, env in C.STUDIES.items():
        rl = [v[0] for v in C.lines(SR, study).values()]
        for extra in ({}, {"TT_DROPOF": "1"}):
            _r, err, code = C.run(ASAN, insts, rl, tmp_path / f"a_{study}", SR,
                                  {**env, **extra, "ASAN_OPTIONS": "detect_leaks=0:halt_on_error=1"}, expect_ok=False)
            assert code == 0 and "ERROR: AddressSanitizer" not in err and "runtime error:" not in err, err[-1500:]
