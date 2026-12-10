"""Exit code 4 for an incomplete (crashed) M2.5 evaluation (reviewer decision C10, round 16 checkpoint 1).

Until round 16, scripts/m2_5/binding_evaluation.py ended with Python's own exit code 1 when an uncaught exception
escaped, the same code as a valid FAIL or STOPPED result; only the presence of a record told them apart. C10 adopts
exit code 4 for a crash. scripts/m2_5/compare_platform_records.py, the cross-platform compatibility check, likewise
returned 1 (read as DIFFERENT) when it crashed; it now returns 4 too.

Every test carries a stable ID (M25-EXIT-R16-nn). Stimulus: the harness's ``main`` in process, as a rehearsal on the
harness test root with n = 2 and the A3 fixtures shortened as in M25-PAR-R13-05 (tree state and, where stated, the
deterministic gate replaced); the comparison script's ``main`` on copies of the committed rehearsal record.
Reference: the exit-code table in the harness docstring. Tolerance: none (exact codes). PASS iff every assertion
holds. No reserved root draws a number; nothing here is evidence for a criterion.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "m2_5"))
import compare_platform_records as C  # noqa: E402


def _load():
    spec = importlib.util.spec_from_file_location("m2_5_binding_evaluation_r16",
                                                  REPO / "scripts/m2_5/binding_evaluation.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


H = _load()
GATE_PASS = {f"LAB-NL-00{i}": "PASS" for i in range(1, 7)}


def _sandbox(monkeypatch, tmp_path, gate=lambda: GATE_PASS):
    monkeypatch.setattr(H, "RESULTS_DIR", tmp_path / "m2.5")
    monkeypatch.setattr(H, "tree_state", lambda: ("0" * 40, False))
    monkeypatch.setattr(H, "deterministic_gate", gate)
    monkeypatch.setattr(H, "PLANS", {2 ** 10: 37, 2 ** 11: 101})
    monkeypatch.setattr(H, "A3_DEVICES", {k: (v[0], min(v[1], 5), v[2]) for k, v in H.A3_DEVICES.items()})


def _main(out: Path, *extra: str) -> int:
    return H.main(["--criterion", "A3", "--rehearsal", "--root", str(H.TEST_ROOT), "--reduced-n", "2",
                   "--out-dir", str(out), *extra])


def _files(out: Path) -> list[Path]:
    return sorted(out.glob("*.json")) if out.is_dir() else []


def test_m25_exit_r16_01_a_family_that_raises_on_the_serial_default_path_exits_4_with_no_record(
        tmp_path, monkeypatch, capsys):
    """M25-EXIT-R16-01. Quantity: exit code, records written (count). Family 5 raises ValueError on the serial
    default path (--jobs 1, no --block-size). PASS iff main returns 4 (not 1), stderr carries "CRASHED", the
    exception type and message and its traceback, and no record is written."""
    _sandbox(monkeypatch, tmp_path)
    real = H.run_family

    def fails_at_family_5(task):
        if task[1] == 5:
            raise ValueError("injected failure of family 5")
        return real(task)

    monkeypatch.setattr(H, "run_family", fails_at_family_5)
    assert _main(tmp_path / "out") == 4
    err = capsys.readouterr().err
    assert "CRASHED" in err and "ValueError: injected failure of family 5" in err and "Traceback" in err
    assert _files(tmp_path / "out") == []


def test_m25_exit_r16_02_a_crash_before_any_population_exits_4_and_a_stop_stays_1(tmp_path, monkeypatch, capsys):
    """M25-EXIT-R16-02. Quantity: exit code, records written (count), record outcome. (a) The deterministic gate
    raises RuntimeError: PASS iff main returns 4 and no record is written. (b) Compatibility: the gate returns a
    non-PASS verdict (a complete, recorded STOPPED evaluation): PASS iff main still returns 1 and writes one record
    with outcome STOPPED and root_used false."""
    def gate_raises():
        raise RuntimeError("injected gate crash")

    _sandbox(monkeypatch, tmp_path, gate_raises)
    assert _main(tmp_path / "a") == 4
    assert "RuntimeError: injected gate crash" in capsys.readouterr().err and _files(tmp_path / "a") == []

    _sandbox(monkeypatch, tmp_path, lambda: {**GATE_PASS, "LAB-NL-003": "FAIL"})
    assert _main(tmp_path / "b") == 1
    (rec,) = [json.loads(p.read_text(encoding="utf-8")) for p in _files(tmp_path / "b")]
    assert rec["outcome"] == "STOPPED" and rec["root_used"] is False


def test_m25_exit_r16_03_refusal_and_abort_codes_are_unchanged(tmp_path, monkeypatch, capsys):
    """M25-EXIT-R16-03. Quantity: exit code. Compatibility of the other incomplete endings: (a) both --binding and
    --rehearsal: REFUSED, 2; (b) a unit that raises in unit mode: ABORTED, 3 (as M25-PAR-R13-05), not 4. PASS iff
    the codes are 2 and 3 and neither run writes a record."""
    _sandbox(monkeypatch, tmp_path)
    assert H.main(["--criterion", "A3", "--binding", "--rehearsal"]) == 2
    assert "REFUSED" in capsys.readouterr().err
    real = H.run_unit

    def fails(task):
        if task[1] == 2:
            raise ValueError("injected")
        return real(task)

    monkeypatch.setattr(H, "run_unit", fails)
    assert _main(tmp_path / "u", "--block-size", "1") == 3
    err = capsys.readouterr().err
    assert "ABORTED" in err and "CRASHED" not in err and _files(tmp_path / "u") == []


def test_m25_exit_r16_04_the_platform_comparison_exits_4_when_it_crashes(tmp_path, capsys):
    """M25-EXIT-R16-04. Quantity: exit code. scripts/m2_5/compare_platform_records.py. (a) A malformed argument
    (no "label=path"): PASS iff main returns 4 with "CRASHED" on stderr (until round 16: an uncaught ValueError,
    exit 1, read as DIFFERENT). (b) Compatibility: two identical COMPLETE records still give 0, and one MISSING
    input still gives 2."""
    assert C.main(["linux-record.json", "macos=x.json"]) == 4
    assert "CRASHED" in capsys.readouterr().err
    rec = REPO / "results" / "m2.5" / "rehearsal" / "A3_rehearsal_5808521719385462726.json"
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_bytes(rec.read_bytes())
    b.write_bytes(rec.read_bytes())
    assert C.main([f"linux={a}", f"macos={b}"]) == 0
    assert C.main([f"linux={a}", f"windows={tmp_path / 'absent.json'}"]) == 2
