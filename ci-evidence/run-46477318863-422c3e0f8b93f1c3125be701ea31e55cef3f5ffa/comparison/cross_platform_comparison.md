# Cross-platform comparison (LAB-M1-008, LAB-M1-013)

Mode: `same-revision`. Status: **compatible; agreement within platform tolerance** (exit code 0).

| Platform | lab commit | Python | NumPy | SciPy | OS / runner image | validate-lab | pytest (tests/fail/err/skip) | exit codes |
|---|---|---|---|---|---|---|---|---|
| linux-x86_64 (CI) | `422c3e0f8b` | 3.13.17 | 2.5.3 | 1.18.1 | Linux 7.0.0-1020-azure / ubuntu24 20261122.23.1 | 65/65 PASS, exit 0 | 500/0/0/0 | pytest exit=0 validate-lab exit=0 config-verify exit=0 lock-check exit=0 license-inventory exit=0 |
| darwin-arm64 (CI) | `422c3e0f8b` | 3.13.17 | 2.5.3 | 1.18.1 | Darwin 25.6.0 / macos26 20261123.0526.1 | 65/65 PASS, exit 0 | 500/0/0/0 | pytest exit=0 validate-lab exit=0 config-verify exit=0 lock-check exit=0 license-inventory exit=0 |
| win32-amd64 (CI) | `422c3e0f8b` | 3.13.17 | 2.5.3 | 1.18.1 | Windows 2022Server / win22 20261123.376.1 | 65/65 PASS, exit 0 | 500/0/0/0 | pytest exit=0 validate-lab exit=0 config-verify exit=0 lock-check exit=0 license-inventory exit=0 |

- Measurement configuration: {"version": "1.0.0", "sha256": "f4b840f30eb935d1580dc7d1bd90724cff2f31b4ef96ea1a24c4227b9d0d32b5"} (identical on all platforms).
- Platform tolerance source: measurement_config recorded in the reports (identical on all platforms).
- Checks compared: 296; bitwise identical measured values: 230; differing: 66.
- Case verdicts identical: True; check-level verdict mismatches: 0.
- Largest spread of a measured value as a fraction of that check's tolerance: 0.0111 (limit 0.1: within).

| Test ID | Check | max abs diff | diff / tolerance | max rel diff |
|---|---|---|---|---|
| `LAB-FFT-004` | max |blackman-harris-4 - scipy|, N=4096 | 1.11e-16 | 0.0111 | 0.333 |
| `LAB-FFT-004` | max |flattop - scipy|, N=4096 | 5.55e-17 | 0.00555 | 0.143 |
| `LAB-LVL-N03` | DC mean | 1.3e-18 | 0.0013 | 1.3e-15 |
| `LAB-LAT-002` | correlation coefficient | 6.66e-16 | 0.000666 | 6.66e-16 |
| `LAB-FRQ-006` | H2 strongest: dominant frequency | 4.3e-08 | 0.00043 | 1.27 |
| `LAB-FFT-008` | N=1025: [0, f] + [f, Fs/2] with f at the DC bin edge (df/2) | 4.44e-16 | 0.000409 | 4.09e-16 |
| `LAB-FFT-008` | N=1025: [0, f] + [f, Fs/2] with f inside the DC bin (df/4) | 4.44e-16 | 0.000409 | 4.09e-16 |
| `LAB-FRQ-008` | dominant frequency is the 2nd harmonic | 2.46e-08 | 0.000246 | 0.0324 |
| `LAB-FFT-008` | N=1024: rectangular PSD over [0, Fs/2] vs mean(x^2) | 2.22e-16 | 0.000224 | 2.24e-16 |
| `LAB-FFT-008` | N=1025: rectangular PSD over [0, Fs/2] vs mean(x^2) | 2.22e-16 | 0.000219 | 2.19e-16 |
| `LAB-FFT-008` | N=1025: [0, f] + [f, Fs/2] with f inside the last bin (Fs/2 - df/4) | 2.22e-16 | 0.000204 | 2.04e-16 |
| `LAB-FFT-008` | N=1025: Hann PSD over [0, Fs/2] vs sum(w^2 x^2)/sum(w^2) | 2.22e-16 | 0.000204 | 2.04e-16 |
| `LAB-FRQ-007` | square 110 Hz (odd harmonics to 59): fundamental | 1.79e-08 | 0.000179 | 1.91 |
| `LAB-FFT-006` | rectangular PSD integral vs mean(x^2) | 1.73e-18 | 0.000174 | 1.74e-16 |
| `LAB-LVL-003` | sample-peak deficit vs continuous peak | 1.11e-16 | 0.000111 | 1.61e-16 |
| `LAB-FRQ-010` | hint 200 Hz: fundamental | 9.52e-09 | 9.52e-05 | 1.7 |
| `LAB-FFT-001` | max |rfft - direct DFT|, N=511 | 8.51e-15 | 8.51e-05 | 0.255 |
| `LAB-FFT-001` | max |rfft - direct DFT|, N=512 | 7.88e-15 | 7.88e-05 | 0.225 |
| `LAB-FRQ-007` | sawtooth 55 Hz (100 harmonics): fundamental | 2.79e-09 | 2.79e-05 | 0.0208 |
| `LAB-THD-006` | THD | 2.6e-14 | 2.59e-05 | 6.96e-12 |
| `LAB-THD-006` | THD+N | 2.55e-14 | 2.46e-05 | 6.81e-12 |
| `LAB-FFT-002` | max |rfft - closed form| | 1.83e-14 | 1.83e-05 | 0.0156 |
| `LAB-FRQ-009` | fundamental | 1.6e-09 | 1.6e-05 | 0.316 |
| `LAB-FRQ-006` | H3 strongest: dominant frequency | 1.44e-09 | 1.44e-05 | 0.689 |
| `LAB-FRQ-005` | harmonic-rich, default Hann-weighted one-tone fit | 8.9e-10 | 8.9e-06 | 0.00993 |

Evidence directories: `platform-evidence/m1-results-linux-x64`, `platform-evidence/m1-results-macos-arm64`, `platform-evidence/m1-results-windows-x64`
