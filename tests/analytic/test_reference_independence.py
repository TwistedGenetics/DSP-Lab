"""dsp_lab.reference must not depend on the analyzers it is used to check."""

import ast
from pathlib import Path

REF_DIR = Path(__file__).resolve().parents[2] / "src" / "dsp_lab" / "reference"
FORBIDDEN = ("dsp_lab.analysis", "dsp_lab.runner", "dsp_lab.signals")


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_reference_modules_do_not_import_analyzers():
    files = sorted(REF_DIR.glob("*.py"))
    assert files, "reference package missing"
    for f in files:
        for name in _imports(f):
            assert not name.startswith(FORBIDDEN), f"{f.name} imports {name}"


ANALYSIS_DIR = REF_DIR.parent / "analysis"


def test_reference_modules_use_only_numpy_and_the_standard_library():
    """C13 (review document 16 §7): the reference library uses NumPy and the standard library only; SciPy may be used
    in tests as a second, independent check, never inside a reference."""
    files = sorted(REF_DIR.glob("*.py"))
    for f in files:
        for name in _imports(f):
            assert not name.startswith("scipy"), f"{f.name} imports {name}"


def test_production_analysis_does_not_import_the_reference_library():
    """C13: a production analyser never imports its independent reference, so one shared defect cannot invalidate
    both."""
    for f in sorted(ANALYSIS_DIR.glob("*.py")):
        for name in _imports(f):
            assert not name.startswith("dsp_lab.reference"), f"{f.name} imports {name}"
