"""Test inventory generator (scripts/review/test_inventory.py; round 16 CP3 direction s11, R3-INV): INV-01 to INV-02.

INV-01: the function count includes async tests and ``Test*`` class methods, and ignores helpers.
INV-02: the generator's ``--check`` reports a difference (exit 1) for a stale inventory and agreement (exit 0) for a
freshly rendered one. The committed inventory itself is checked in CI (m1-core, Linux leg), not here.
"""
from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("test_inventory_gen", ROOT / "scripts" / "review" / "test_inventory.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)


def test_inv_01_counts_functions_async_and_class_methods():
    src = '''
def test_a(): pass
async def test_b(): pass
def helper(): pass
def testing_not_collected(): pass
class TestX:
    def test_c(self): pass
    def testd(self): pass
    def helper(self): pass
class Helper:
    def test_e(self): pass
'''
    assert gen.count_test_functions(ast.parse(src)) == 4


def test_inv_02_check_detects_stale_and_fresh(tmp_path):
    fresh = tmp_path / "fresh.md"
    assert gen.main(["--out", str(fresh)]) == 0
    assert gen.main(["--out", str(fresh), "--check"]) == 0
    stale = tmp_path / "stale.md"
    stale.write_text(fresh.read_text(encoding="utf-8").replace("## pytest modules:", "## pytest modules: 0 old", 1),
                     encoding="utf-8")
    assert gen.main(["--out", str(stale), "--check"]) == 1
