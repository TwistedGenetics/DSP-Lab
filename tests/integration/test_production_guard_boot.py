"""Music Production Mode guard: the permission is bound to the boot (guard gap G-1, docs/M2_5_CPU_RESOURCE_CEILING_R17.md
s4; V1.0 direction s5): LAB-MPM-015, 015b.

Permission to run local workloads never survives a restart, and anything that cannot be verified counts as not
permitted (fail closed). The boot identity is injected (monkeypatch) to simulate a restart; LAB-MPM-015b reads the real
identity of the platform it runs on. The owner's state is redirected to a temporary HOME. Quantities: exit codes,
permission results. Tolerance: none.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


PG = _load("production_guard_boot_t", "scripts/local/production_guard.py")
CLEAR = lambda: PG.status(lambda: ["bash", "python3"])  # noqa: E731


@pytest.fixture(autouse=True)
def clean_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    for v in PG.ENV_VARS + ("DSPLAB_PRODUCTION_MODE_FLAG",):
        monkeypatch.delenv(v, raising=False)
    return tmp_path


def test_lab_mpm_015_a_restart_or_an_unverifiable_boot_revokes_the_permission(monkeypatch, tmp_path):
    """LAB-MPM-015 (G-1). PASS iff: a permission given in boot A is valid in boot A; after a restart (boot B) it is
    refused and a workload exits 77 without starting, its request kept in the queue; when the boot identity cannot be
    determined, `permit` is refused and an existing permission is not honoured; a permission recorded before G-1
    (no boot binding) is not honoured; a fresh `permit` in boot B restores it."""
    boot = {"id": "boot-A"}
    monkeypatch.setattr(PG, "boot_id", lambda: boot["id"])
    ok, why = PG.permit("test", check=CLEAR)
    assert ok and PG.permission()[0], why
    boot["id"] = "boot-B"                                                  # the machine restarted
    ok, why = PG.permission()
    assert not ok and "restarted" in why
    marker = tmp_path / "ran"
    code, st, _ = PG.run_guarded([sys.executable, "-c", f"open(r'{marker}', 'w').close()"], check=CLEAR)
    assert code == PG.EX_NOPERM and st.action == "awaiting_permission" and not marker.exists()
    assert any(q["status"] == "awaiting_permission" for q in PG.list_queue())
    boot["id"] = None                                                      # identity unavailable: fail closed
    ok, why = PG.permission()
    assert not ok and "cannot be verified" in why
    ok, why = PG.permit("test", check=CLEAR)
    assert not ok and "cannot be determined" in why
    boot["id"] = "boot-B"
    assert PG.permit("test", check=CLEAR)[0] and PG.permission()[0]
    state = PG.state_dir() / "state.json"                                  # a permission written before G-1
    st = json.loads(state.read_text(encoding="utf-8"))
    st.pop("permitted_boot_id")
    state.write_text(json.dumps(st), encoding="utf-8")
    ok, why = PG.permission()
    assert not ok and "not bound to a boot" in why


def test_lab_mpm_015b_the_real_boot_identity_is_available_and_stable_here(clean_home):
    """LAB-MPM-015b. On this platform the boot identity is readable (Linux boot_id, macOS boot session, Windows kernel
    boot time), names its source, is identical on two reads, and the guard's own `permit` then `status` (separate
    processes, as the owner uses them) report the permission as valid in this boot."""
    a, b = PG.boot_id(), PG.boot_id()
    assert a and a == b and a.split(":", 1)[0] in ("linux-boot-id", "darwin-boot-session", "darwin-boot-time",
                                                   "windows-boot-time")
    guard = ROOT / "scripts" / "local" / "production_guard.py"
    env = {**__import__("os").environ, "HOME": str(clean_home), "USERPROFILE": str(clean_home)}
    assert subprocess.run([sys.executable, str(guard), "permit"], env=env, capture_output=True).returncode == 0
    r = subprocess.run([sys.executable, str(guard), "status"], env=env, capture_output=True, text=True)
    rec = json.loads(r.stdout)
    assert rec["boot_identity_available"] is True and "this boot" in rec["permission"], rec
