"""Opt-in unit mode of scripts/m2_5/binding_evaluation.py (docs/M2_5_PARALLEL_EXECUTION.md, round 12, OWNER-030).

What is proved here, on a tiny configuration and the harness test root "DSP-LAB M2.5 binding harness tests
(throwaway, never evidence)": the serial default gives the numbers it gave before unit mode existed; unit mode
gives the serial result bit for bit for every block size, number of workers and completion order; a duplicated,
missing or unplanned unit and a reused or shifted stream are refused; a resumed run equals an uninterrupted one;
every guard of the harness still applies. No reserved root draws a number. Nothing here is evidence for a criterion.

tests/fixtures/m2_5/serial_tiny_bcb76c9.json is a regression snapshot (not a truth): the output of `run_family` of
commit bcb76c9, the last commit without unit mode, on the tiny configuration of `_tiny` (linux-x86_64, NumPy 2.5.3).
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[2]
SNAPSHOT = REPO / "tests" / "fixtures" / "m2_5" / "serial_tiny_bcb76c9.json"
ROUND_12 = {"DSP-LAB M2.5 A3 parallel execution timing (throwaway, timing only, round 12)": None}


def _load():
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation", REPO / "scripts/m2_5/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load()
SIZES = {"A3": 7, "A4": 5}


@pytest.fixture()
def tiny(monkeypatch):
    """Short records and low orders: the rules, not the sizes (as in the harness tests)."""
    monkeypatch.setattr(H, "PLANS", {2 ** 10: 37, 2 ** 11: 101})
    monkeypatch.setattr(H, "A3_DEVICES", {k: (v[0], min(v[1], 5), v[2]) for k, v in H.A3_DEVICES.items()})


@pytest.fixture()
def sandbox(tmp_path, monkeypatch, tiny):
    monkeypatch.setattr(H, "RESULTS_DIR", tmp_path / "m2.5")
    monkeypatch.setattr(H, "BINDING_DIR", tmp_path / "m2.5" / "binding")
    monkeypatch.setattr(H, "REHEARSAL_DIR", tmp_path / "m2.5" / "rehearsal")
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, False))
    monkeypatch.setattr(H, "deterministic_gate", lambda: {f"LAB-NL-00{i}": "PASS" for i in range(1, 7)})
    return tmp_path


_SERIAL: dict[str, list] = {}


def _serial(crit):
    """The serial default path (run_family, one family after the other), cached for the module."""
    if crit not in _SERIAL:
        out = []
        for f in H.families(crit):
            r = H.run_family((crit, f["index"], H.TEST_ROOT, SIZES[crit], None))
            r.pop("seconds")
            out.append(r)
        _SERIAL[crit] = H._jsonable(out)
    return _SERIAL[crit]


def _units(crit, block, order=None):
    todo = [(crit, f, b, s, c, H.TEST_ROOT) for f, b, s, c in H.unit_plan(crit, SIZES[crit], block)]
    if order is not None:
        order(todo)
    return [H.run_unit(t) for t in todo]


def _strip(units):
    return [{k: v for k, v in u.items() if k != "seconds"} for u in units]


def _close(a, b, path=""):
    if isinstance(a, dict):
        assert set(a) == set(b), path
        for k in a:
            _close(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, f"{path}/{i}")
    elif isinstance(a, float) and not isinstance(a, bool):
        assert b == pytest.approx(a, rel=1e-9, abs=1e-300), path       # platform tolerance (LIM-21: <= 1e-8)
    else:
        assert a == b, path


@pytest.mark.parametrize("crit", ["A3", "A4"])
def test_serial_default_gives_the_numbers_of_the_commit_before_unit_mode(tiny, crit):
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))[crit]
    assert snap["n"] == SIZES[crit]
    got = _serial(crit)
    # integers (covered, valid, claimed, counts) exactly; floats to the platform tolerance. On the machine that
    # wrote the snapshot the two are equal as floats (sha-256 of the JSON recorded in M2_5_PARALLEL_EXECUTION.md).
    _close(snap["families"], got)
    assert len(got) == {"A3": 24, "A4": 16}[crit] and all(f["complete"] and not f["errors"] for f in got)


@pytest.mark.parametrize("crit,blocks", [("A3", (1, 3, 7, 50)), ("A4", (2, 5))])
def test_unit_mode_equals_the_serial_default_bit_for_bit_for_every_block_size(tiny, crit, blocks):
    serial = _serial(crit)
    for block in blocks:
        fams, log = H.assemble_units(crit, SIZES[crit], block, _units(crit, block))
        assert H._jsonable(fams) == serial                             # == on floats: bit for bit
        assert json.dumps(H._jsonable(fams)) == json.dumps(serial)     # and the same text, key order included
        assert len(log) == len(serial) * math.ceil(SIZES[crit] / block)
        assert sum(e["captures_done"] for e in log) == SIZES[crit] * len(serial)
        assert H.evaluate(crit, fams, SIZES[crit]) == H.evaluate(crit, json.loads(json.dumps(serial)), SIZES[crit])


def test_any_completion_order_gives_the_same_families_and_the_same_unit_log(tiny):
    crit, block = "A3", 3
    ref = _strip(_units(crit, block))
    fams0, log0 = H.assemble_units(crit, SIZES[crit], block, ref)
    assert H._jsonable(fams0) == _serial(crit)
    rnd = random.Random(12)
    for order in (list.reverse, rnd.shuffle, rnd.shuffle):
        got = _strip(_units(crit, block, order))                       # computed AND delivered in another order
        assert [(u["family"], u["block"]) for u in got] != [(u["family"], u["block"]) for u in ref]
        fams, log = H.assemble_units(crit, SIZES[crit], block, got)
        assert json.dumps(H._jsonable(fams)) == json.dumps(H._jsonable(fams0)) and log == log0
    # a unit is a function of its key: the same unit computed twice is the same, whatever ran before it
    assert sorted(map(json.dumps, _strip(_units(crit, block, rnd.shuffle)))) == sorted(map(json.dumps, ref))


def test_duplicated_missing_unplanned_and_misplaced_units_are_refused(tiny):
    crit, block = "A4", 2
    units = _strip(_units(crit, block))
    H.assemble_units(crit, SIZES[crit], block, units)

    def refused(us, text):
        with pytest.raises(H.Refusal, match=text):
            H.assemble_units(crit, SIZES[crit], block, us)
    refused(units + [units[4]], "delivered twice")
    refused(units[:4] + units[5:], "units missing")
    refused(units[1:], "units missing")
    extra = dict(units[0], family=99)
    refused(units + [extra], "not planned")
    refused(units[:4] + [dict(units[4], rows=units[4]["rows"][:-1])] + units[5:], "planned extent")
    refused(units[:4] + [dict(units[4], start=units[4]["start"] + 1)] + units[5:], "planned extent")
    # a unit that replaces another (same key claimed, other stream) breaks the chain; a reused stream is seen
    swapped = dict(units[1], block=2, start=units[2]["start"], count=units[2]["count"], rows=units[2]["rows"])
    refused(units[:2] + [swapped] + units[3:], "does not continue the stream")
    twin = dict(units[3], stream_start=units[0]["stream_start"])
    refused(units[:3] + [twin] + units[4:], "same generator state")
    # the plan itself: every capture of every family exactly once, in order
    for n, b in ((7, 3), (7, 7), (7, 50), (5, 1), (2000, 100)):
        plan = H.unit_plan("A3", n, b)
        for f in range(24):
            cover = [i for ff, _, s, c in plan if ff == f for i in range(s, s + c)]
            assert cover == list(range(n))
        assert [(f, k) for f, k, _, _ in plan] == sorted((f, k) for f, k, _, _ in plan)
    with pytest.raises(H.Refusal):
        H.unit_plan("A3", 7, 0)


@pytest.mark.parametrize("crit", ["A3", "A4"])
def test_streams_of_different_units_do_not_coincide_and_are_slices_of_the_serial_stream(tiny, crit):
    n, block = SIZES[crit], 2
    fams = H.families(crit)
    first: dict[tuple[int, int], float] = {}
    states = set()
    for fam in fams:
        size = H.prepare(fam)["y"].size
        serial = np.random.default_rng(np.random.SeedSequence(H.TEST_ROOT).spawn(len(fams))[fam["index"]])
        draws = [serial.standard_normal(size) for _ in range(n)]       # the serial run: capture after capture
        for f, b, start, count in H.unit_plan(crit, n, block):
            if f != fam["index"]:
                continue
            rng = H.unit_stream(crit, H.TEST_ROOT, f, start, size)
            states.add(H.stream_fingerprint(rng))
            for i in range(start, start + count):
                assert np.array_equal(rng.standard_normal(size), draws[i])   # the slice IS the serial stream
            first[(f, b)] = float(draws[start][0])
        assert H.stream_fingerprint(rng) == H.stream_fingerprint(serial)     # the last block ends where serial ends
    total = len(H.unit_plan(crit, n, block))
    assert len(first) == total == len(states)
    assert len(set(first.values())) == total                            # first draws of all units differ
    # another root gives other streams for every unit
    other = H.unit_stream(crit, H.TEST_ROOT + 1, 0, 0, 8).standard_normal(8)
    assert not np.array_equal(other, H.unit_stream(crit, H.TEST_ROOT, 0, 0, 8).standard_normal(8))


def test_execute_units_with_an_injected_mapper_and_resumption_from_a_checkpoint(tiny, tmp_path):
    crit, block, n = "A3", 3, SIZES["A3"]
    serial = _serial(crit)
    header = {"git_head": "0" * 40, "harness_sha256_lf": "h"}

    def backwards(fn, tasks):
        return [fn(t) for t in reversed(list(tasks))]
    fams, log, timing = H.execute_units(crit, H.TEST_ROOT, n, block, mapper=backwards)
    assert H._jsonable(fams) == serial and timing["units_resumed"] == []
    assert list(timing["unit_seconds"]) == [f"{e['family']}/{e['block']}" for e in log]

    class Interrupted(Exception):
        pass

    def dies_after_ten(fn, tasks):
        for i, t in enumerate(reversed(list(tasks))):
            if i == 10:
                raise Interrupted
            yield fn(t)
    ck = tmp_path / "ck"
    with pytest.raises(Interrupted):
        H.execute_units(crit, H.TEST_ROOT, n, block, mapper=dies_after_ten, checkpoint_dir=ck, header=header)
    assert len(list(ck.glob("*.json"))) == 10 and not list(ck.glob("*.tmp"))
    computed = []

    def counting(fn, tasks):
        for t in tasks:
            computed.append(t)
            yield fn(t)
    fams2, log2, timing2 = H.execute_units(crit, H.TEST_ROOT, n, block, mapper=counting, checkpoint_dir=ck,
                                           header=header)
    assert json.dumps(H._jsonable(fams2)) == json.dumps(serial) and log2 == log     # resumed == uninterrupted
    assert len(timing2["units_resumed"]) == 10 and len(computed) == len(log) - 10
    assert len(list(ck.glob("*.json"))) == len(log)
    # a checkpoint of another run (commit, harness, block size, n or root) is refused, and so is a damaged file
    for kw in ({"header": dict(header, git_head="1" * 40)}, {"header": dict(header, harness_sha256_lf="x")}):
        with pytest.raises(H.Refusal, match="another run"):
            H.execute_units(crit, H.TEST_ROOT, n, block, mapper=counting, checkpoint_dir=ck, **kw)
    victim = sorted(ck.glob("*.json"))[3]
    stored = json.loads(victim.read_text(encoding="utf-8"))
    stored["header"]["n_per_family"] = n + 1
    victim.write_text(json.dumps(stored), encoding="utf-8")
    with pytest.raises(H.Refusal, match="another run"):
        H.execute_units(crit, H.TEST_ROOT, n, block, mapper=counting, checkpoint_dir=ck, header=header)
    victim.write_text("{", encoding="utf-8")
    with pytest.raises(H.Refusal, match="unreadable"):
        H.execute_units(crit, H.TEST_ROOT, n, block, mapper=counting, checkpoint_dir=ck, header=header)
    # a stored unit whose rows were altered is refused by its checksum (round 13; in round 12 it changed the result
    # unnoticed); removing the damaged file recomputes that unit from its key and restores the serial result
    stored["header"]["n_per_family"] = n
    stored["unit"]["rows"][0]["p_error"] = stored["unit"]["rows"][0].get("p_error", 0.0) + 1.0
    victim.write_text(json.dumps(stored), encoding="utf-8")
    with pytest.raises(H.Refusal, match="damaged"):
        H.execute_units(crit, H.TEST_ROOT, n, block, mapper=counting, checkpoint_dir=ck, header=header)
    victim.unlink()
    computed.clear()
    fams3, log3, _ = H.execute_units(crit, H.TEST_ROOT, n, block, mapper=counting, checkpoint_dir=ck, header=header)
    assert json.dumps(H._jsonable(fams3)) == json.dumps(serial) and log3 == log and len(computed) == 1


def test_real_worker_processes_one_two_and_three_give_the_serial_result(monkeypatch):
    """Real processes, the real A4 fixtures (N <= 4096), 2 captures per family. The harness is imported under its
    file name so that a worker can import it on systems that start workers afresh (macOS, Windows) as well."""
    monkeypatch.syspath_prepend(str(REPO / "scripts" / "m2_5"))
    B = importlib.import_module("binding_evaluation")
    try:
        serial = []
        for f in B.families("A4"):
            r = B.run_family(("A4", f["index"], B.TEST_ROOT, 2, None))
            r.pop("seconds")
            serial.append(r)
        text = json.dumps(B._jsonable(serial))
        logs = []
        for jobs in (1, 2, 3):
            fams, log, _ = B.execute_units("A4", B.TEST_ROOT, 2, 1, jobs=jobs)
            assert json.dumps(B._jsonable(fams)) == text, jobs
            logs.append(log)
        assert logs[0] == logs[1] == logs[2] and len(logs[0]) == 32
    finally:
        sys.modules.pop("binding_evaluation", None)


def _main(out, *extra, crit="A3", n="4"):
    return H.main(["--criterion", crit, "--rehearsal", "--root", str(H.TEST_ROOT), "--reduced-n", n, "--out-dir",
                   str(out), *extra])


def test_the_record_of_unit_mode_is_the_serial_record_plus_the_unit_log(sandbox, capsys):
    name = f"A3_rehearsal_{H.TEST_ROOT}.json"
    assert _main(sandbox / "serial") in (0, 1)
    assert _main(sandbox / "u1", "--block-size", "3") in (0, 1)
    out = capsys.readouterr().out
    assert "unit family 23 block 1: 1 captures" in out
    for word in ("covered", "t_cross", "valid", "mean"):               # progress lines carry no statistic
        assert all(word not in line for line in out.splitlines() if line.startswith("  unit"))
    assert _main(sandbox / "u2", "--block-size", "1", "--checkpoint-dir", str(sandbox / "ck")) in (0, 1)
    assert _main(sandbox / "u3", "--block-size", "1", "--checkpoint-dir", str(sandbox / "ck")) in (0, 1)
    recs = {d: json.loads((sandbox / d / name).read_text(encoding="utf-8")) for d in ("serial", "u1", "u2", "u3")}
    assert "parallel" not in recs["serial"] and "family_seconds" in recs["serial"]["timing"]
    assert len(recs["u3"]["timing"]["units_resumed"]) == 96 and recs["u2"]["timing"]["units_resumed"] == []
    par = {d: recs[d].pop("parallel") for d in ("u1", "u2", "u3")}
    for r in recs.values():
        r.pop("timing")
    assert recs["u1"] == recs["serial"] and recs["u2"] == recs["serial"] and recs["u3"] == recs["serial"]
    assert par["u2"] == par["u3"] and par["u1"]["block_size"] == 3 and par["u1"]["units"] == 48
    assert [(e["family"], e["block"]) for e in par["u1"]["unit_log"]] == [(f, b) for f in range(24) for b in (0, 1)]
    assert recs["u1"]["root_used"] is True and recs["u1"]["evidence"].startswith("none")


def test_every_guard_still_applies_in_unit_mode(sandbox, monkeypatch, capsys):
    def boom(*_a, **_k):
        raise AssertionError("a population was generated in a test that must end in a refusal")
    monkeypatch.setattr(H, "run_unit", boom)
    monkeypatch.setattr(H, "run_family", boom)
    monkeypatch.setattr(H, "execute_units", boom)

    def refused(argv, text):
        assert H.main(argv) == 2
        err = capsys.readouterr().err
        assert "REFUSED" in err and text in err, err
    unit = ["--block-size", "2"]
    for root in H.RESERVED.values():                                   # reserved root without --binding
        refused(["--criterion", "A3", "--rehearsal", "--root", str(root), "--reduced-n", "2", "--out-dir",
                 str(sandbox), *unit], "reserved binding root")
    refused(["--criterion", "A3", "--rehearsal", "--root", "20261202", "--reduced-n", "2", "--out-dir",
             str(sandbox), *unit], "recorded as spent")
    base = ["--criterion", "A3", "--phase", "calibration", "--binding", *unit]
    refused(base, "no freeze record")
    refused(base + ["--reduced-n", "5"], "binding mode refuses")
    refused(base + ["--checkpoint-dir", str(H.REPO / "results" / "ck")], "outside the repository")
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, True))
    refused(base, "clean committed tree")
    refused(base + ["--checkpoint-dir", str(sandbox / "ck")], "clean committed tree")
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, False))
    reh = ["--criterion", "A3", "--rehearsal", "--root", str(H.TEST_ROOT), "--reduced-n", "2", "--out-dir",
           str(sandbox / "g")]
    refused(reh + unit + ["--time-budget-s", "5"], "refuses --time-budget-s")
    refused(reh + ["--checkpoint-dir", str(sandbox / "ck")], "belongs to unit mode")
    refused(reh + ["--block-size", "0"], "--block-size >= 1")
    refused(reh + unit + ["--jobs", "0"], "--jobs >= 1")
    monkeypatch.setenv("OMP_NUM_THREADS", "1")
    monkeypatch.delenv("OPENBLAS_NUM_THREADS", raising=False)
    refused(reh + unit + ["--jobs", "2"], "set to 1")
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "4")
    refused(reh + unit + ["--jobs", "2"], "set to 1")
    (sandbox / "g").mkdir()
    (sandbox / "g" / f"A3_rehearsal_{H.TEST_ROOT}.json").write_text("{}", encoding="utf-8")
    refused(reh + unit, "written once")
    assert len(list(sandbox.rglob("*.json"))) == 1


def test_a_refusal_during_assembly_writes_no_record(sandbox, monkeypatch, capsys):
    real = H.execute_units

    def loses_one(*a, **k):
        return real(*a, **dict(k, mapper=lambda fn, tasks: [fn(t) for t in list(tasks)[1:]]))
    monkeypatch.setattr(H, "execute_units", loses_one)
    assert _main(sandbox / "x", "--block-size", "2", n="2") == 2
    assert "units missing" in capsys.readouterr().err and not list(sandbox.rglob("*.json"))
