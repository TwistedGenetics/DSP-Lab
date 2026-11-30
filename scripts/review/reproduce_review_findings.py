"""Reproduce the M1 independent-review findings (LAB-M1-001 ... 006) using only
APIs that existed at commit 1283e53, so the same script can be run before and
after the corrections.

Usage:  PYTHONPATH=src python scripts/review/reproduce_review_findings.py
Prints plain-text observations; it does not assert anything.
"""

from __future__ import annotations

import math

import numpy as np

from dsp_lab.analysis import distortion, frequency, latency, spectrum
from dsp_lab.errors import MeasurementError
from dsp_lab.signals import generators as gen

FS = 48000.0
N = 65536


def attempt(label, fn):
    try:
        out = fn()
        print(f"  {label}: {out}")
    except MeasurementError as exc:
        print(f"  {label}: MeasurementError {exc.code}: {exc.message[:140]}")
    except Exception as exc:  # noqa: BLE001
        print(f"  {label}: {type(exc).__name__}: {exc}")


print("LAB-M1-001  fundamental identification")
x = gen.harmonic_series(FS, N, 220.0, [0.3, 1.0, 0.5])
attempt("H2-dominant (f0 = 220 Hz): estimate_frequency", lambda: round(frequency.estimate_frequency(x, FS).frequency_hz, 6))
attempt("H2-dominant: measure_distortion fundamental_hz / THD %", lambda: (
    round(distortion.measure_distortion(x, FS).fundamental_hz, 6), round(distortion.measure_distortion(x, FS).thd_percent, 3)))
y = gen.harmonic_series(FS, N, 110.0, [0.0, 1.0, 0.8, 0.6, 0.4, 0.3])
attempt("missing fundamental (110 Hz, H2..H6): estimate_frequency", lambda: round(frequency.estimate_frequency(y, FS).frequency_hz, 6))
attempt("missing fundamental: measure_distortion fundamental_hz", lambda: round(distortion.measure_distortion(y, FS).fundamental_hz, 6))

print("LAB-M1-002  fractional latency validity")
a = 0.5
h_ap = np.zeros(4096); h_ap[0] = a; h_ap[1:] = (1 - a * a) * (-a) ** np.arange(0, 4095)
imp = gen.impulse(4096, 0)
attempt("first-order all-pass (a=0.5), impulse stimulus", lambda: latency.measure_latency(imp, h_ap, FS))
noise = gen.white_noise(16384, 0.3, seed=1)
comb = noise.copy(); comb[37:] += 0.5 * noise[:-37]
attempt("comb y = x + 0.5 x[n-37]", lambda: latency.measure_latency(noise, comb, FS))

print("LAB-M1-003  harmonic model rank / conditioning")
s = gen.sine(FS, 20, 1000.0, 0.5)
attempt("fit 15 harmonics (31 coefficients) to 20 samples", lambda: frequency.fit_at_frequency(s, FS, 1000.0, 15)[0].amplitudes[:3])
s2 = gen.sine(FS, 4096, 4.0, 0.5)
attempt("fit at f0 = 4 Hz on 4096 samples (0.34 cycle) - DC/fundamental collinear",
        lambda: frequency.fit_at_frequency(s2, FS, 4.0, 1)[0].amplitudes)
attempt("fit with a harmonic exactly at Nyquist (f0 = 8 kHz, K = 3)",
        lambda: frequency.fit_at_frequency(gen.sine(FS, 4096, 8000.0, 0.5), FS, 8000.0, 3)[0].amplitudes)

print("LAB-M1-004  ambiguous latency peaks")
sine_stim = gen.sine(FS, 8192, 1000.0, 0.5)
sine_resp = np.concatenate([np.zeros(10), sine_stim])
attempt("1 kHz sine delayed 10 samples", lambda: latency.measure_latency(sine_stim, sine_resp, FS))
echo = np.zeros(noise.size + 100); echo[20:20 + noise.size] += noise; echo[83:83 + noise.size] += 0.95 * noise
attempt("noise with echoes at 20 (1.0) and 83 (0.95) samples", lambda: latency.measure_latency(noise, echo, FS))

print("LAB-M1-005  limited harmonic order")
k = np.arange(1, 301)
saw = gen.harmonic_series(FS, N, 55.0, list(1.0 / k))
full = math.sqrt(sum(1.0 / kk ** 2 for kk in range(2, 301)))
attempt("55 Hz saw with 300 harmonics: (thd, thdn, counted, excluded) vs analytic full-order THD %.6f" % full,
        lambda: (lambda d: (round(d.thd_ratio, 6), round(d.thdn_ratio, 6), d.harmonics_counted, d.harmonics_excluded_by_cap))(
            distortion.measure_distortion(saw, FS)))

print("LAB-M1-006  band power at band edges")
n2 = 4096
df = FS / n2
lo, hi = 1000.0 * df, 1010.0 * df  # 10-bin-wide band whose edges fall exactly on bin centres
vals = []
for seed in range(2000):
    p = spectrum.power_spectral_density(gen.white_noise(n2, 1.0, seed=seed), FS, "hann")
    vals.append(spectrum.band_power(p, lo, hi))
expected = 1.0 * (hi - lo) / (FS / 2)
print(f"  white noise, 10-bin band, default band_power edge rule: mean/expected = {np.mean(vals) / expected:.4f} "
      f"(+/- {np.std(vals) / np.sqrt(len(vals)) / expected:.4f})")
tone = gen.coherent_sine(n2, 1010, 1.0)
p = spectrum.power_spectral_density(tone, FS, "hann")
print(f"  coherent tone exactly on the upper band edge: captured fraction = {spectrum.band_power(p, lo, hi) / 0.5:.4f}")
