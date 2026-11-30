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
