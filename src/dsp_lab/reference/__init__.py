"""Independent analytic reference values.

This package must never import ``dsp_lab.analysis`` (enforced by
tests/analytic/test_reference_independence.py): expected values are derived
from closed-form mathematics or independent direct summation, not from the
analyzers under test.
"""
