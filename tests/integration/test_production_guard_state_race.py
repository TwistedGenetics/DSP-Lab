"""Regression test: the production guard's state file must survive concurrent writers.

Found by routine CI run 48412739918 (2026-12-09): test_stop_revokes_permission_and_request_is_requeued failed with
FileNotFoundError in _save_state. A timer thread (PG.enter) and the main thread (the workload stop) both wrote
state.json.tmp and renamed it; whichever renamed second found the file gone. The fix gives every write its own
temporary file in the same directory, so os.replace stays atomic and no writer can lose its file to another.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location("production_guard_race", Path(__file__).resolve().parents[2] / "scripts" / "local" / "production_guard.py")
PG = importlib.util.module_from_spec(_SPEC)
sys.modules["production_guard_race"] = PG  # dataclasses resolve annotations through sys.modules
_SPEC.loader.exec_module(PG)


@pytest.fixture(autouse=True)
def clean_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    return tmp_path


def test_concurrent_state_writes_never_fail_and_leave_valid_json():
    errors: list[BaseException] = []
    start = threading.Barrier(8)

    def writer(k: int) -> None:
        start.wait()
        try:
            for i in range(300):
                PG._save_state({"writer": k, "i": i})
        except BaseException as e:  # noqa: BLE001 - any failure is the defect
            errors.append(e)

    threads = [threading.Thread(target=writer, args=(k,)) for k in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors, f"{len(errors)} writers failed, first: {errors[0]!r}"
    st = json.loads((PG.state_dir() / "state.json").read_text(encoding="utf-8"))
    assert set(st) == {"writer", "i"}
    # no temporary file is left behind
    assert sorted(p.name for p in PG.state_dir().iterdir() if p.name != "state.json") == []
