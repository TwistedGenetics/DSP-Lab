# Cross-platform comparison (LAB-M1-008, LAB-M1-013)

Mode: `same-revision`. Status: **compatible; agreement within platform tolerance** (exit code 0).

| Platform | lab commit | Python | NumPy | SciPy | OS / runner image | validate-lab | pytest (tests/fail/err/skip) | exit codes |
|---|---|---|---|---|---|---|---|---|
| linux-x86_64 (CI) | `12e5cd57f3` | 3.13.17 | 2.5.3 | 1.18.1 | Linux 7.0.0-1020-azure / ubuntu24 20261129.29.1 | 167/167 PASS, exit 0 | 2309/0/0/1 | pytest exit=0 validate-lab exit=0 config-verify exit=0 lock-check exit=0 license-inventory exit=0 |
| darwin-arm64 (CI) | `12e5cd57f3` | 3.13.17 | 2.5.3 | 1.18.1 | Darwin 25.6.0 / macos26 20261130.0538.1 | 167/167 PASS, exit 0 | 2309/0/0/1 | pytest exit=0 validate-lab exit=0 config-verify exit=0 lock-check exit=0 license-inventory exit=0 |
| win32-amd64 (CI) | `12e5cd57f3` | 3.13.17 | 2.5.3 | 1.18.1 | Windows 2022Server / win22 20261129.381.1 | 167/167 PASS, exit 0 | 2309/0/0/1 | pytest exit=0 validate-lab exit=0 config-verify exit=0 lock-check exit=0 license-inventory exit=0 |

- Measurement configuration: {"version": "4.0.0", "sha256": "1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14"} (identical on all platforms).
- Platform tolerance source: measurement_config recorded in the reports (identical on all platforms).
- Checks compared: 1518; bitwise identical measured values: 1009; differing: 509.
- Case verdicts identical: True; check-level verdict mismatches: 0.
- Largest spread of a measured value as a fraction of that check's tolerance: 0.0111 (limit 0.1: within).

| Test ID | Check | max abs diff | diff / tolerance | max rel diff |
|---|---|---|---|---|
| `LAB-FFT-004` | max |blackman-harris-4 - scipy|, N=4096 | 1.11e-16 | 0.0111 | 0.333 |
| `LAB-TF-009` | highpass: group delay (IR ramp, Smith) vs analytic group delay | 1.05e-08 | 0.0105 | 0.689 |
| `LAB-TF-009` | highpass: group delay (IR ramp) in seconds vs analytic tau / Fs | 2.19e-13 | 0.0105 | 0.689 |
| `LAB-FFT-004` | max |flattop - scipy|, N=4096 | 5.55e-17 | 0.00555 | 0.143 |
| `LAB-TF-022` | max |H - H_ref| / max |H_ref| over valid bins | 4.53e-12 | 0.00453 | 0.257 |
| `LAB-TF-011` | notch: group delay (IR ramp, Smith) vs analytic group delay | 3.57e-09 | 0.00357 | 0.0326 |
| `LAB-TF-011` | notch: group delay (IR ramp) in seconds vs analytic tau / Fs | 7.44e-14 | 0.00357 | 0.0326 |
| `LAB-TF-013` | tap symmetry h[n] = h[62-n] (linear phase by construction) | 3.47e-18 | 0.00347 | 0.25 |
| `LAB-TF-035` | default grid: IR-ramp error away from the two bins straddling the zero | 2.05e-09 | 0.00205 | 0.0376 |
| `LAB-TF-013` | group delay (IR ramp, Smith) vs analytic group delay | 1.66e-09 | 0.00166 | 0.138 |
| `LAB-TF-013` | group delay (IR ramp) in seconds vs analytic tau / Fs | 3.47e-14 | 0.00166 | 0.138 |
| `LAB-LVL-N03` | DC mean | 1.3e-18 | 0.0013 | 1.3e-15 |
| `LAB-LAT-002` | correlation coefficient | 6.66e-16 | 0.000666 | 6.66e-16 |
| `LAB-TF-015` | periodic deconvolved IR vs partial fractions: max |h - h_ref| over 1500 samples | 4.44e-16 | 0.000444 | 0.25 |
| `LAB-FFT-008` | N=1025: [0, f] + [f, Fs/2] with f at the DC bin edge (df/2) | 4.44e-16 | 0.000409 | 4.09e-16 |
| `LAB-FFT-008` | N=1025: [0, f] + [f, Fs/2] with f inside the DC bin (df/4) | 4.44e-16 | 0.000409 | 4.09e-16 |
| `LAB-TF-019` | max |H - H_ref| / max |H_ref| over valid bins | 4.07e-13 | 0.000407 | 0.22 |
| `LAB-FRQ-008` | dominant frequency is the 2nd harmonic | 3.98e-08 | 0.000398 | 0.0513 |
| `LAB-TF-033` | all-pass r 0.999: max |H - H_ref| / max |H_ref| over valid bins | 3.83e-13 | 0.000383 | 0.755 |
| `LAB-FRQ-007` | square 110 Hz (odd harmonics to 59): fundamental | 2.69e-08 | 0.000269 | 1.53 |
| `LAB-FFT-008` | N=1024: rectangular PSD over [0, Fs/2] vs mean(x^2) | 2.22e-16 | 0.000224 | 2.24e-16 |
| `LAB-FFT-008` | N=1025: rectangular PSD over [0, Fs/2] vs mean(x^2) | 2.22e-16 | 0.000219 | 2.19e-16 |
| `LAB-FFT-008` | N=1025: [0, f] + [f, Fs/2] with f inside the last bin (Fs/2 - df/4) | 2.22e-16 | 0.000204 | 2.04e-16 |
| `LAB-FFT-008` | N=1025: Hann PSD over [0, Fs/2] vs sum(w^2 x^2)/sum(w^2) | 2.22e-16 | 0.000204 | 2.04e-16 |
| `LAB-FFT-006` | rectangular PSD integral vs mean(x^2) | 1.73e-18 | 0.000174 | 1.74e-16 |

Evidence directories: `platform-evidence/m1-results-linux-x64`, `platform-evidence/m1-results-macos-arm64`, `platform-evidence/m1-results-windows-x64`
