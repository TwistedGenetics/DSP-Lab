"""PB-008 round 16 (TASK.md s4): project replacement while release tails sound, through the product engine.
IDs LAB-PB008-R16-01..05. Skipped unless the two driver builds are named (as round 15's 11-13):
DSP_LAB_TT_CP6=<checkpoint 6 scenario_render> DSP_LAB_TT_C15=<round 15 candidate scenario_render>.

Reference: silence is exact (0.0) and needs no model; history independence compares the engine with itself under two
histories, so no production DSP is its own reference for a level. Units: full-scale sample values."""
import os
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "product" / "twisted_tracker"))
import pb008_r16_song_replacement as R  # noqa: E402

CP6, C15 = os.environ.get("DSP_LAB_TT_CP6"), os.environ.get("DSP_LAB_TT_C15")
engine = pytest.mark.skipif(not (CP6 and C15 and os.path.exists(CP6) and os.path.exists(C15)),
                            reason="needs the checkpoint 6 and round 15 candidate driver builds (DSP_LAB_TT_CP6, DSP_LAB_TT_C15)")
TAILS = ("tail400", "tail2_skip")


@engine
@pytest.mark.parametrize("mode", sorted(R.MODES))
def test_r16_01_every_kind_of_new_project_is_silent_after_the_load(tmp_path, mode):
    """LAB-PB008-R16-01: a tail sounding when a project is loaded. New project: the other sample, an empty project, the
    used instruments missing, every sample shorter than the tail's position, more instruments. Checkpoint 6: the tail
    goes on after the load (> 0.1, the defect); the candidate: exactly 0.0 from the load on, with 400 ms and 2 ms tails."""
    line = R.ONE + f"n:{R.AT}:2:{mode}"
    for study in TAILS:
        assert np.max(np.abs(R.render(CP6, tmp_path / f"a{study}", line, study)[R.AT:])) > 0.1
        assert np.max(np.abs(R.render(C15, tmp_path / f"b{study}", line, study)[R.AT:])) == 0.0


@engine
def test_r16_02_rapid_loads_and_stop_then_load(tmp_path):
    """LAB-PB008-R16-02: three loads within 64 samples (other sample, shorter samples, more instruments), and STOP 1 ms
    before a load (with the candidate's 3 ms STOP release: its release tails are dropped at the load): the candidate is
    exactly 0.0 from the first load on."""
    for name in ("rapid", "stop_then_load"):
        line = R.scenarios()[name][0]
        for study in TAILS + ("tail400_stop3",):
            assert np.max(np.abs(R.render(C15, tmp_path / f"{name}{study}", line, study)[R.AT:])) == 0.0


@engine
@pytest.mark.parametrize("mode", (0, 1, 3, 4))
def test_r16_03_no_stale_state_after_a_load(tmp_path, mode):
    """LAB-PB008-R16-03: the new song played 10 ms after the load. The candidate's output from the load on is
    bit-identical whether or not a tail was sounding at the load (the control stops the old song long before), with
    400 ms tails, 2 ms tails with skipUnsounded, and 400 ms tails with the 3 ms STOP release. Checkpoint 6 differs
    (> 0.1) with 400 ms tails."""
    line, control = R.scenarios()[f"replay_mode{mode}"]
    for study in TAILS + ("tail400_stop3",):
        a = R.render(C15, tmp_path / f"a{study}", line, study)
        b = R.render(C15, tmp_path / f"b{study}", control, study)
        assert np.array_equal(a[R.AT:], b[R.AT:])
    a = R.render(CP6, tmp_path / "c", line, "tail400")
    b = R.render(CP6, tmp_path / "d", control, "tail400")
    assert np.max(np.abs(a[R.AT:] - b[R.AT:])) > 0.1


@engine
def test_r16_04_studies_off_candidate_equals_checkpoint6(tmp_path):
    """LAB-PB008-R16-04: with every study off (what the app runs), the candidate's output is bit-identical to
    checkpoint 6's in every replacement scenario, including the in-place instrument replacement."""
    for name, (line, control) in R.scenarios().items():
        for k, ln in enumerate(x for x in (line, control) if x):
            assert np.array_equal(R.render(CP6, tmp_path / f"{name}{k}a", ln, "off"), R.render(C15, tmp_path / f"{name}{k}b", ln, "off"))


@engine
def test_r16_05_load_does_not_change_output_before_it(tmp_path):
    """LAB-PB008-R16-05: the fix acts at the load only: before the load, the candidate's output with 400 ms tails is
    bit-identical to checkpoint 6's (the candidate's other changes are off by default)."""
    line = R.ONE + f"n:{R.AT}:2"
    a = R.render(CP6, tmp_path / "a", line, "tail400")
    b = R.render(C15, tmp_path / "b", line, "tail400")
    assert np.array_equal(a[:R.AT], b[:R.AT])
