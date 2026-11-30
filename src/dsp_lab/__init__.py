"""Twisted Genetics DSP-Lab - independent audio DSP measurement laboratory.

M1 core: deterministic analytic signal generation, spectral analysis, level,
frequency/pitch, harmonic distortion and latency measurement, a lab
self-validation suite with stable test IDs, and JSON/HTML reports.

All analysis is float64. Measurements that cannot be made validly raise
:class:`dsp_lab.errors.MeasurementError`; they are never reported as PASS.
"""

__version__ = "0.2.0.dev0"

__all__ = ["__version__"]
