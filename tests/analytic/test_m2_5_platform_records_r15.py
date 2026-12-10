"""M2.5 cross-platform record comparison (scripts/m2_5/compare_platform_records.py), prepared for the next binding
run. IDs M25-XPL-R15-01..06, on copies of a committed rehearsal record (throwaway root, never evidence)."""
import copy
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "m2_5"))
import compare_platform_records as C  # noqa: E402

REC = json.loads((REPO / "results" / "m2.5" / "rehearsal" / "A3_rehearsal_5808521719385462726.json").read_text(encoding="utf-8"))


def _write(tmp, name, rec):
    p = tmp / f"{name}.json"
    p.write_text(json.dumps(rec), encoding="utf-8")
    return str(p)


def test_m25_xpl_r15_01_identical_apart_from_timing_and_platform(tmp_path):
    """M25-XPL-R15-01: two records differing only in timing, parallel and the platform string are IDENTICAL."""
    b = copy.deepcopy(REC)
    b["timing"] = {"total_seconds": 1.0}; b["parallel"] = {"jobs": 2}; b["environment"]["platform"] = "Windows-11"
    r = C.compare({"linux": _write(tmp_path, "a", REC), "windows": _write(tmp_path, "b", b)})
    assert r["comparisons"]["windows"]["status"] == "IDENTICAL" and r["exit_code"] == 0


def test_m25_xpl_r15_02_last_bit_float_differences_are_within_tolerance(tmp_path):
    """M25-XPL-R15-02: a float changed by 1e-12 relative is WITHIN_TOLERANCE; by 1e-6, DIFFERENT, named by path."""
    b = copy.deepcopy(REC); b["families"][0]["t"] *= 1 + 1e-12
    r = C.compare({"a": _write(tmp_path, "a", REC), "b": _write(tmp_path, "b", b)})
    assert r["comparisons"]["b"]["status"] == "WITHIN_TOLERANCE" and r["exit_code"] == 0
    c = copy.deepcopy(REC); c["families"][0]["t"] *= 1 + 1e-6
    r = C.compare({"a": _write(tmp_path, "a", REC), "c": _write(tmp_path, "c", c)})
    assert r["comparisons"]["c"]["status"] == "DIFFERENT" and r["comparisons"]["c"]["first_difference"] == "/families[0]/t"
    assert r["exit_code"] == 1


def test_m25_xpl_r15_03_integers_and_verdicts_are_exact(tmp_path):
    """M25-XPL-R15-03: one covered capture more, or a verdict changed, is DIFFERENT."""
    b = copy.deepcopy(REC); b["families"][3]["covered"] += 1
    c = copy.deepcopy(REC); c["parts"]["A3(b) bias"] = "FAIL"
    r = C.compare({"a": _write(tmp_path, "a", REC), "b": _write(tmp_path, "b", b), "c": _write(tmp_path, "c", c)})
    assert r["comparisons"]["b"]["status"] == "DIFFERENT" and r["comparisons"]["c"]["status"] == "DIFFERENT"


def test_m25_xpl_r15_04_incomplete_runs_are_never_compared_as_valid(tmp_path):
    """M25-XPL-R15-04: a STOPPED record, a family not complete, and a missing file (an aborted run writes none) are
    classified, excluded from comparison, and make the result exit 2 even if the rest agree."""
    s = copy.deepcopy(REC); s["outcome"] = "STOPPED"
    i = copy.deepcopy(REC); i["families"][5]["complete"] = False
    r = C.compare({"a": _write(tmp_path, "a", REC), "s": _write(tmp_path, "s", s), "i": _write(tmp_path, "i", i),
                   "m": str(tmp_path / "absent.json")})
    assert r["classification"] == {"a": "COMPLETE", "s": "STOPPED", "i": "INCOMPLETE", "m": "MISSING"}
    assert r["comparisons"] == {} and r["exit_code"] == 2


def test_m25_xpl_r15_05_a_type_change_is_a_difference(tmp_path):
    """M25-XPL-R15-05: an integer that became a float (or a None) is DIFFERENT, never 'equal within tolerance'."""
    b = copy.deepcopy(REC); b["families"][0]["covered"] = float(b["families"][0]["covered"])
    c = copy.deepcopy(REC); c["families"][0]["t"] = None
    r = C.compare({"a": _write(tmp_path, "a", REC), "b": _write(tmp_path, "b", b), "c": _write(tmp_path, "c", c)})
    assert r["comparisons"]["b"]["status"] == "DIFFERENT" and r["comparisons"]["c"]["status"] == "DIFFERENT"


def test_m25_xpl_r15_06_the_committed_rehearsal_record_is_complete():
    """M25-XPL-R15-06: the committed rehearsal record classifies COMPLETE (every family trials_done == n)."""
    assert C.classify(REC) == "COMPLETE"
