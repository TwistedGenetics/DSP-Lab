# M1 completion report — DSP-Lab core

> **Update 2026-11-30:** the independent review (LAB-M1-001..008) has been answered in [M1_INDEPENDENT_REVIEW_RESPONSE.md](M1_INDEPENDENT_REVIEW_RESPONSE.md). Code under test is now `614ab90` (63 lab cases, 311 tests, cross-platform evidence in `ci-evidence/`). This report is kept unchanged below as the record of the first submission.
>
> **Update 2026-11-30 (acceptance round):** the acceptance conditions LAB-M1-009..012 are answered in [M1_FINAL_ACCEPTANCE_REPORT.md](M1_FINAL_ACCEPTANCE_REPORT.md), which supersedes the limitations and reproduction commands below (Python 3.13 only, hashed locks, versioned measurement configuration).

| | |
|---|---|
| Repository / branch | `TwistedGenetics/DSP-Lab`, branch `development/m1-core` (not merged; no pull request opened) |
| Base commit | `beaf816` (documentation-only specification, v0.1.0) |
| Code commit under test | `670814c` (all source, tests, schema, scripts) |
| Evidence commits | `c5d9a73` (Linux evidence files), `4ab351c` (CI runner label fix) — `git diff 670814c 4ab351c -- src tests schemas pyproject.toml requirements scripts` is empty |
| Lab version | `0.2.0.dev0` |
| Prepared | 2026-11-30 by Claude (implementer) for independent review by ChatGPT and approval by the product owner |
| Status | **M1 implemented; awaiting independent review.** M2 not started. No other Twisted Genetics repository was read or modified. No baseline promoted. Draft acceptance thresholds remain unapproved. |

## 1. Results at a glance (actual, not projected)

| Platform | Install | pytest | `validate-lab` | Source of evidence |
|---|---|---|---|---|
| Linux x86_64 (build sandbox, Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1) | Pre-installed environment; versions match the lock (see `pip-freeze.txt`). **Not** a fresh install: the sandbox had no package-index access. | **152 passed**, 0 failed, 0 skipped, 0 errors (38.8 s) | **46/46 PASS** (174 checks), exit 0 | `results/m1/linux-x86_64/` (JSON, HTML, JUnit XML, logs, environment, pip freeze), commit `670814c`, working tree clean |
| macOS arm64 (GitHub Actions `macos-latest`) | Fresh venv from `requirements/dev.lock.txt` (wheels only) + `pip check` | job **success** | job **success** | Check run `141890283224`, workflow run `46430957582`, head `4ab351c`, 13:41:35–13:43:05 UTC |
| Windows x64 (GitHub Actions `windows-2022`) | Same, via `scripts/bootstrap.ps1` | job **success** | job **success** | Check run `141890282940`, same workflow run |
| Linux x64 (GitHub Actions `ubuntu-24.04`) | Same, via `scripts/bootstrap.sh` | job **success** | job **success** | Check run `141890283312`, same workflow run |

What "job success" proves, and what it does not: each CI job asserts the interpreter architecture (`arm64` / `AMD64` / `x86_64`), installs from the lock, runs `pip check`, then `scripts/run_m1_checks.*`, which exits non-zero if either pytest or `validate-lab` exits non-zero. A green job therefore means all 152 tests and all 46 lab cases passed on that platform. I could **not** download the uploaded per-platform artifacts (`m1-results-macos-arm64`, `m1-results-windows-x64`, `m1-results-linux-x64`) or job logs: the sandbox's GitHub proxy blocks the Actions API (HTTP 403 "Access to this GitHub Actions path is not permitted through this proxy"); only the check-run conclusions were readable. The reviewer should download those artifacts to inspect the macOS and Windows numbers. The first CI run (`46430791570`, head `c5d9a73`) had its macOS job rejected by GitHub ("The configuration 'macos-14-arm64-us-default' is not supported"); Windows and Linux passed there too. That is why `4ab351c` switched the label to `macos-latest`; GitHub's annotation on the passing job confirms it ran on a macOS arm64 runner.

## 2. Requirement coverage

| # | Requirement | Implementation (source) | Evidence |
|---|---|---|---|
| 1 | Mathematical test signal generation | `src/dsp_lab/signals/generators.py` (`sine`, `coherent_sine` with exact integer phase reduction, `harmonic_series`, `multitone`, `impulse`, `gaussian_burst` with exact fractional delay, `white_noise` seeded PCG64, `silence`, `dc_signal`); CLI `generate` writes float32 WAV + JSON sidecar with SHA-256 | Every LAB case; `tests/integration/test_io_and_signals.py` |
| 2 | Independent FFT and spectral analysis | `src/dsp_lab/analysis/spectrum.py`: periodic cosine-sum windows, CG, ENBW, one-sided amplitude and PSD exactly as in `MEASUREMENT_MATHEMATICS.md`. FFT engine is NumPy pocketfft, **validated against** an independent O(N²) direct DFT and the closed-form Dirichlet kernel (`src/dsp_lab/reference/analytic.py`) | `LAB-FFT-001…006` |
| 3 | RMS and peak | `src/dsp_lab/analysis/levels.py` (RMS, sample peak, DC, crest factor, dBFS with explicit −∞) | `LAB-LVL-001…005`, `LAB-LVL-N01…N03` |
| 4 | Frequency and pitch | `src/dsp_lab/analysis/frequency.py`: Blackman-Harris coarse peak → tone gate → Hann-weighted variable-projection sine fit (Brent, ±0.5 bin); optional joint harmonic model; 12-TET note + cents | `LAB-FRQ-001…005`, `LAB-FRQ-N01…N03` |
| 5 | Harmonic distortion and THD+N | `src/dsp_lab/analysis/distortion.py`: Hann-weighted joint harmonic least-squares fit; THD = √ΣA_k²/A₁; THD+N = √(ΣA_k²/2 + P_band(remainder)) / (A₁/√2) with stated band | `LAB-THD-001…006`, `LAB-THD-N01…N03` |
| 6 | Processing latency | `src/dsp_lab/analysis/latency.py`: FFT cross-correlation integer lag, normalised-correlation gate, phase-slope fractional refinement, polarity; independent impulse-peak cross-check | `LAB-LAT-001…005`, `LAB-LAT-N01…N02` |
| 7 | Automated analytic reference tests | `src/dsp_lab/runner/cases.py` (registry), `tests/analytic/` | 28 analytic cases, 42 analytic pytest tests |
| 8 | Negative tests with defective signals | `src/dsp_lab/signals/defects.py`; 18 negative cases; `tests/negative/` incl. 15 deliberately defective *analyzers* (mutation tests) | 60 negative pytest tests |
| 9 | JSON and HTML reports | `src/dsp_lab/reporting/report.py`, `html.py`; `schemas/dsp-lab-report.schema.json` (JSON Schema 2020-12) | Reports validated against the schema in `tests/integration/test_cli.py`; non-finite values serialised with explicit `value_status` and parsed with a strict parser |
| 10 | Reproducible installation and dependency management | `pyproject.toml` (setuptools 84.2.1 pinned), `requirements/runtime.lock.txt`, `requirements/dev.lock.txt`, `scripts/bootstrap.sh`, `scripts/bootstrap.ps1`, `scripts/run_m1_checks.*`, `.github/workflows/m1-ci.yml` | CI jobs above; local wheel build of `dsp_lab-0.2.0.dev0-py3-none-any.whl` succeeded (all 26 modules included) |

Roadmap M1 exit criteria (`docs/IMPLEMENTATION_ROADMAP.md`): fresh install and reproducible self-tests on Mac/Windows — met by CI check-run conclusions (artifacts not inspected by me, see §1); JSON report — met; non-zero failure status — met and tested (`tests/integration/test_exit_codes.py`: synthetic FAIL case → exit 1, internal exception → exit 2, empty selection → exit 2).

## 3. Commits on `development/m1-core`

| Commit | Content |
|---|---|
| `6c17be1` | Plan and document inventory (`docs/M1_PLAN.md`), written before code per `CLAUDE.md` |
| `64a1fa8` | Packaging, pinned locks, bootstrap and evidence scripts, `.gitignore` (no audio in Git) |
| `5464ad4` | Signal generators, defect injectors, WAV I/O + hashing, independent analytic references |
| `3d817e4` | Analyzers: validation, levels, spectrum, frequency/pitch, distortion, latency |
| `2dd7559` | Lab self-test registry, policy, JSON/HTML reporting, JSON schema, CLI |
| `710f751` | pytest suites: analytic, negative, mutation, integration |
| `c60936f` | CI matrix (macOS arm64, Windows x64, Linux x64) |
| `670814c` | README quick start and changelog entry — **code commit under test** |
| `c5d9a73` | Linux x86_64 evidence files |
| `4ab351c` | CI: `macos-14` → `macos-latest` (runner rejected by GitHub) |
| *(this commit)* | This report and `scripts/validate_lab_to_markdown.py` |

## 4. Measurement methods and source references

All analysis is float64 with an explicit sample rate. Every analyzer validates its input (`analysis/validation.py`) and raises `MeasurementError` → verdict ERROR on empty, non-1-D, non-finite, too-short input or an invalid sample rate. Method IDs and revisions are written into every metric record.

| Quantity | Method (file → function) | Specification / literature |
|---|---|---|
| Windows, CG, ENBW | `spectrum.window`, `window_properties` — periodic cosine sums (rectangular, Hann, 4-term Blackman-Harris, SciPy flat-top) | `MEASUREMENT_MATHEMATICS.md` "FFT"; F. J. Harris, *Proc. IEEE* 66(1), 1978 (BH4 coefficients); G. Heinzel, A. Rüdiger, R. Schilling, *Spectrum and spectral density estimation by the DFT…*, MPI Gravitationsphysik, 2002 (published ENBW 1.5000 / 2.0044 bins, used as a cross-check in `tests/analytic/test_reference_selfcheck.py`); J. O. Smith, *Spectral Audio Signal Processing* (research library) |
| Amplitude spectrum, PSD, band power | `spectrum.amplitude_spectrum`, `power_spectral_density`, `band_power` | `MEASUREMENT_MATHEMATICS.md` (2\|X\|/Σw; PSD = \|X\|²/(Fs Σw²), interior doubled; integrate × bin width) |
| RMS, sample peak, DC, dBFS | `levels.measure_levels` | `MEASUREMENT_MATHEMATICS.md`; dBFS = 20 log10(A/1), so a full-scale sine is −3.0103 dBFS RMS (not AES17). Sample peak is explicitly *not* true peak |
| Frequency | `frequency.estimate_frequency` — coarse BH4 peak + log-parabolic interpolation; tone gate (≥10 % of AC power); Hann-weighted variable-projection least squares (Golub & Pereyra, *SIAM J. Numer. Anal.* 10(2), 1973), bounded Brent `xatol` = 1e-10 bin | Sine-fit approach of IEEE Std 1057 (edition not re-verified); unweighted mode is the classical ML estimator (D. C. Rife & R. R. Boorstyn, *IEEE Trans. Inf. Theory* IT-20(5), 1974) |
| Pitch | `frequency.nearest_note`, `cents` | cents = 1200 log2(f/f_ref); 12-TET, A4 = 440 Hz default |
| THD, THD+N | `distortion.measure_distortion`, `thd_from_amplitudes`, `thdn_from_parts` | `MEASUREMENT_MATHEMATICS.md` THD and THD+N definitions; default band 20 Hz–min(20 kHz, Fs/2); harmonic cap 50 |
| Latency | `latency.measure_latency`, `fractional_from_phase`, `impulse_peak_latency` | `MEASUREMENT_MATHEMATICS.md` "Latency" (cross-correlation with fractional refinement) |
| Analytic references | `reference/analytic.py`: Dirichlet sums, finite-length sine/multitone mean square, cosine-sum window sums, direct DFT, closed-form DFT of an off-bin cosine, exact-period Fourier projection (`math.fsum`), THD/THD+N definitions, white-noise band power, Hann periodogram variance, CRLB and sandwich-covariance std of the weighted estimator | S. M. Kay, *Fundamentals of Statistical Signal Processing: Estimation Theory*, 1993 (CRLB for a real sinusoid); standard trigonometric identities. `tests/analytic/test_reference_independence.py` enforces that `reference` never imports `analysis`, `runner` or `signals` |

Literature citations above are standard references recalled from the literature; editions and page numbers were not re-verified online in this session. No licensed code or text was copied. SciPy's `scipy.signal.windows` is used only as an independent cross-check in `LAB-FFT-004`.

## 5. Test inventory and actual results

### 5.1 `validate-lab` (Linux x86_64, commit `670814c`, `results/m1/linux-x86_64/validate-lab.json`)

Generated from the JSON report with `python scripts/validate_lab_to_markdown.py results/m1/linux-x86_64/validate-lab.json` (no numbers typed by hand):

| Test ID | Kind | DSP IDs | Title | Checks passed | Worst margin* | Verdict |
|---|---|---|---|---|---|---|
| `LAB-FFT-001` | analytic | DSP-001 | FFT equals independent direct DFT (even and odd N) | 2/2 | 0.00035 | PASS |
| `LAB-FFT-002` | analytic | DSP-001 | FFT of off-bin cosine equals closed-form Dirichlet kernel (all bins) | 1/1 | 0.0012 | PASS |
| `LAB-FFT-003` | analytic | DSP-001 | Window sums, coherent gain and ENBW equal cosine-sum closed forms | 15/15 | 0 | PASS |
| `LAB-FFT-004` | analytic | DSP-001 | Windows equal SciPy's independent periodic window implementations | 6/6 | 0.067 | PASS |
| `LAB-FFT-005` | analytic | DSP-001 | Amplitude spectrum scaling: interior, DC and Nyquist bins | 6/6 | 0 | PASS |
| `LAB-FFT-006` | analytic | DSP-009 | PSD normalisation: Parseval (rectangular) and coherent sine power (Hann) | 3/3 | 0.00017 | PASS |
| `LAB-LVL-001` | analytic | - | RMS of coherent sine equals A/sqrt(2) | 1/1 | 0.0016 | PASS |
| `LAB-LVL-002` | analytic | - | RMS of non-coherent sine with DC equals Dirichlet closed form | 1/1 | 1.6e-06 | PASS |
| `LAB-LVL-003` | analytic | - | Sample peak: exact peak sample and sample-peak below continuous peak | 3/3 | 0 | PASS |
| `LAB-LVL-004` | analytic | DSP-010 | dBFS conventions, DC and digital silence (-inf represented explicitly) | 6/6 | 0.00089 | PASS |
| `LAB-LVL-005` | analytic | - | RMS of float32-quantised sine within float32 rounding bound | 1/1 | 0.059 | PASS |
| `LAB-FRQ-001` | analytic | DSP-012 | Frequency of off-bin tones across the audio band | 6/6 | 3.8e-09 | PASS |
| `LAB-FRQ-002` | analytic | DSP-012, DSP-019 | Frequency across sample rates 44.1-192 kHz | 6/6 | 3.8e-09 | PASS |
| `LAB-FRQ-003` | analytic | DSP-012 | Pitch: nearest 12-TET note and cents offset (A4 = 440 Hz) | 12/12 | 3.8e-09 | PASS |
| `LAB-FRQ-004` | analytic | DSP-012 | Frequency in white noise (60 dB SNR) within 5x the estimator's theoretical std | 2/2 | 0.045 | PASS |
| `LAB-FRQ-005` | analytic | DSP-012 | Frequency of harmonic-rich and low-cycle tones | 3/3 | 0.00089 | PASS |
| `LAB-THD-001` | analytic | DSP-005, DSP-006 | THD and THD+N of a known non-coherent harmonic mix | 3/3 | 3.4e-09 | PASS |
| `LAB-THD-002` | analytic | DSP-005, DSP-006 | Pure sine: THD and THD+N at numerical floor | 2/2 | 0.0024 | PASS |
| `LAB-THD-003` | analytic | DSP-006 | THD+N with deterministic inharmonic and out-of-band tones | 2/2 | 4.7e-06 | PASS |
| `LAB-THD-004` | analytic | DSP-006, DSP-009 | THD+N of sine plus seeded white noise within statistical bound | 1/1 | 0.49 | PASS |
| `LAB-THD-005` | analytic | DSP-005, DSP-006 | THD of a hard-clipped coherent sine equals direct Fourier projection | 3/3 | 1.3e-06 | PASS |
| `LAB-THD-006` | analytic | DSP-005, DSP-008 | Band edge: harmonic at band edge counted, aliased harmonic excluded | 3/3 | 5.9e-06 | PASS |
| `LAB-LAT-001` | analytic | DSP-015 | Integer latency of delayed Kronecker impulses (two independent methods) | 8/8 | 2e-11 | PASS |
| `LAB-LAT-002` | analytic | DSP-015 | Integer latency of delayed seeded white noise | 3/3 | 0.00022 | PASS |
| `LAB-LAT-003` | analytic | DSP-015 | Fractional latency of band-limited bursts | 4/4 | 1.4e-10 | PASS |
| `LAB-LAT-004` | analytic | DSP-015, DSP-004 | Latency of linear-phase FIR processors equals (L-1)/2 | 2/2 | 0 | PASS |
| `LAB-LAT-005` | analytic | DSP-015 | Inverted-polarity response: latency and polarity reported | 2/2 | 0 | PASS |
| `LAB-IO-001` | analytic | - | float32 WAV round trip is bit-exact | 3/3 | 0 | PASS |
| `LAB-IO-N01` | negative | - | Missing and malformed WAV files are ERRORs | 2/2 | exact | PASS |
| `LAB-INT-N01` | negative | DSP-022 | NaN in signal: every analyzer returns ERROR NON_FINITE | 5/5 | exact | PASS |
| `LAB-INT-N02` | negative | DSP-022 | +Inf / -Inf in signal: every analyzer returns ERROR NON_FINITE | 5/5 | exact | PASS |
| `LAB-INT-N03` | negative | - | Empty signal, wrong shape and invalid sample rates are ERRORs | 6/6 | exact | PASS |
| `LAB-INT-N04` | negative | DSP-019 | Render contract: truncated length, wrong channels, wrong rate are ERRORs | 3/3 | exact | PASS |
| `LAB-INT-N05` | negative | - | Invalid thresholds and missing measurements are ERROR, never PASS | 8/8 | exact | PASS |
| `LAB-INT-N06` | negative | DSP-022 | Integrity counts: NaN, Inf, float32 subnormals, over-full-scale samples | 4/4 | exact | PASS |
| `LAB-LVL-N01` | negative | - | Gain errors: 0.05 dB detected (FAIL), 0.005 dB within draft tolerance (PASS) | 6/6 | 1.1e-06 | PASS |
| `LAB-LVL-N02` | negative | - | Incorrect scaling (unnormalised int16) detected | 3/3 | 0 | PASS |
| `LAB-LVL-N03` | negative | DSP-010 | DC offset defect quantified exactly | 1/1 | 0.0076 | PASS |
| `LAB-FRQ-N01` | negative | DSP-012 | Detuning: +0.5 cent detected (FAIL), +0.05 cent within draft tolerance (PASS) | 6/6 | 4.4e-09 | PASS |
| `LAB-FRQ-N02` | negative | DSP-012, DSP-019 | Wrong declared sample rate (48 kHz audio analysed as 44.1 kHz) detected | 2/2 | 2.3e-09 | PASS |
| `LAB-FRQ-N03` | negative | DSP-012 | No tone: silence, DC only and white noise return ERROR NO_FUNDAMENTAL | 3/3 | exact | PASS |
| `LAB-THD-N01` | negative | DSP-005 | Injected -60 dBc third harmonic quantified and fails -90 dBc draft target | 2/2 | 5e-06 | PASS |
| `LAB-THD-N02` | negative | DSP-005 | Slight clipping (0.99 FS) quantified and fails -90 dBc draft target | 2/2 | 8.3e-08 | PASS |
| `LAB-THD-N03` | negative | DSP-005, DSP-006 | THD without a valid fundamental is ERROR (noise only, out-of-band tone) | 2/2 | exact | PASS |
| `LAB-LAT-N01` | negative | DSP-015 | Off-by-one latency vs declared latency fails zero-discrepancy draft target | 2/2 | 0 | PASS |
| `LAB-LAT-N02` | negative | DSP-015 | Response without the stimulus is ERROR NO_CORRELATION | 2/2 | exact | PASS |

*Worst margin = largest |deviation| / allowed bound over the case's numeric checks (1.0 would be exactly at the limit). Summary: {'PASS': 46, 'FAIL': 0, 'SKIP': 0, 'ERROR': 0, 'NOT_EVALUATED': 0}, exit code 0.

Selected measured values from the same report (copied from the JSON; full precision there):

| Case | Quantity | Measured | Expected (reference) | Bound |
|---|---|---|---|---|
| `LAB-FRQ-004` | Frequency error at 60 dB SNR, Hann-weighted (default) | 5.41e-07 Hz | 0 | ±1.21e-05 Hz (5 × theoretical std 2.41e-06 Hz = 1.53 × CRLB 1.58e-06 Hz) |
| `LAB-FRQ-004` | Same, unweighted fit | 3.56e-07 Hz | 0 | ±7.89e-06 Hz (5 × CRLB) |
| `LAB-FRQ-005` | Harmonic-rich tone (A_k = 1/k), default fit | 8.9e-08 cent | 0 | ±1e-4 cent |
| `LAB-FRQ-005` | Same tone, unweighted one-tone fit (recorded, not a check) | −0.005612 cent | — | — (see F1) |
| `LAB-FRQ-N02` | 48 kHz tone analysed as 44.1 kHz | −146.70690006 cent | −146.70690006 cent | ±1e-4 cent; draft policy → FAIL |
| `LAB-THD-001` | THD of known mix | 0.011224972160321828 | 0.011224972160321825 | ±1.0e-9 |
| `LAB-THD-004` | THD+N, sine + seeded noise σ = 1e-4 | 1.27704e-04 | 1.29035e-04 | ±2.11 % (5σ statistical; observed −1.03 % ≈ 2.4σ) |
| `LAB-THD-005` | THD, sine clipped at 0.7 | 0.13845075217717978 | 0.1384507521771783 | ±1.14e-9 |
| `LAB-THD-N01` | Injected H3 | −59.999999999995 dB | −60 dB | ±1e-6 dB; draft −90 dBc → FAIL |
| `LAB-THD-N02` | Clip at 0.99 FS | THD −51.66 dB | direct projection | draft −90 dBc → FAIL |
| `LAB-LVL-N01` | Injected gain +0.05 / +0.005 / −0.05 dB | +0.05 / +0.005 / −0.05 dB (to 1e-15) | same | draft ±0.01 dB → FAIL / PASS / FAIL |
| `LAB-FRQ-N01` | Injected detune +0.5 / +0.05 / −0.2 cent | +0.5 / +0.05 / −0.2 cent (to 1e-12) | same | draft ±0.1 cent → FAIL / PASS / FAIL |
| `LAB-LAT-003` | Fractional delays 0.25 / 0.5 / 37.75 / 100.125 samples | equal to ≤ 1.4e-16 | same | ±1e-6 sample |
| `LAB-LAT-004` | 63- and 64-tap linear-phase FIR latency | 31.0 / 31.5 samples | (L−1)/2 | ±1e-6 sample |
| `LAB-LAT-N01` | Actual 65 vs declared 64 | discrepancy +1.0 | +1 | draft zero-discrepancy → FAIL |

`LAB-THD-004` is the only case whose worst margin is above 10 % of its bound. Across 40 seeds (a development check, not committed as a test) the THD+N relative deviation had mean −0.16 % and standard deviation 0.41 %, matching the predicted 0.42 %, so the 2.4σ value for seed 99 is consistent with chance rather than bias.

### 5.2 pytest (Linux x86_64, `results/m1/linux-x86_64/pytest-junit.xml`)

152 passed, 0 failed, 0 skipped, 0 errors in 38.8 s, with `filterwarnings = error` (any warning fails the run).

| Suite | Tests | What it covers |
|---|---|---|
| `tests/analytic/test_lab_registry_analytic.py` | 29 | Every analytic registry case passes; unique IDs; every tolerance carries a justification |
| `tests/analytic/test_reference_selfcheck.py` | 12 | The references themselves vs `math.fsum` brute force, SciPy windows, published ENBW values; weighted-fit std reduces to the CRLB when unweighted |
| `tests/analytic/test_reference_independence.py` | 1 | AST check: `reference` imports no analyzer, runner or generator code |
| `tests/negative/test_lab_registry_negative.py` | 19 | Every negative registry case passes (defect detected); every area has negative fixtures |
| `tests/negative/test_defective_signals.py` | 26 | NaN/±Inf in every analyzer (first index reported), clipping, DC, truncation, lost or time-reversed responses, noise-only, two equal tones |
| `tests/negative/test_analyzer_mutations.py` | 15 | Deliberately broken analyzers; each must turn its reference case from PASS to **FAIL** |
| `tests/integration/test_cli.py` | 14 | Full `validate-lab` run + schema validation; generate → analyse; exit codes 0/1/2; NaN file; −∞ serialisation; contract mismatch; latency command; report re-render; `python -m dsp_lab` subprocess |
| `tests/integration/test_exit_codes.py` | 29 | `combine`, `exit_code`, `evaluate` truth tables; synthetic PASS/FAIL/exception cases propagate exit 0/1/2; empty selection is ERROR |
| `tests/integration/test_io_and_signals.py` | 7 | int16/int32 normalisation, stereo shape, refusal to write non-finite samples, determinism and hashes, exact periodicity, continuous-time burst delay |

Mutations caught (each verified to produce FAIL, not merely ERROR): RMS computed as mean |x|; sample peak returning RMS; amplitude spectrum missing the one-sided ×2; PSD missing interior doubling (caught by `LAB-FFT-006` and, through THD+N, by `LAB-THD-004`); symmetric instead of periodic Hann; frequency without refinement; cents sign flip; THD as a sum of amplitudes; THD+N with a peak instead of an RMS denominator; latency off by one; fractional-delay sign flip; spectrum without a finite check; a policy that passes bad thresholds; a capture check that ignores length.

## 6. Development findings: failures observed during development and how each was resolved

The suite failed several times during development. None was suppressed; each was traced to a root cause. Two of them (F4, F5) changed a tolerance after the result was seen. Those two need the reviewer's scrutiny.

**Run 1** (first execution of the registry): 42 PASS, 4 FAIL.

| ID | Case | Observation | Root cause | Resolution | Bound changed? |
|---|---|---|---|---|---|
| F1 | `LAB-FRQ-005` | Unweighted one-tone fit on a harmonic-rich tone: −0.00561 cent (bound 1e-4) | My a-priori bias estimate assumed 1/Δ² leakage; an unweighted (rectangular) fit leaks as 1/Δ | Default frequency estimator changed to Hann-weighted least squares (sidelobes fall ~18 dB/oct); unweighted mode kept as an option, and its bias is recorded in every run | No (1e-4 cent kept) |
| F2 | `LAB-THD-003` | THD relative error 9.7e-5 (bound 1e-5) with non-harmonic tones present | Same rectangular leakage, from a 1234.5 Hz tone into the small H2 estimate | Harmonic fit made Hann-weighted. Final margin 4.7e-6 of bound | No (1e-5 kept) |
| F3 | `LAB-THD-006` | THD+N −0.60 % low (bound 1e-8 relative) | An H4 at exactly the 20 kHz band edge: the Hann PSD main lobe straddles the edge, so 1/6 of its power fell outside the band | THD+N now counts the fitted in-band harmonics exactly and band-integrates only the remainder. Limitation retained for non-harmonic components within ~2 bins of an edge | No |
| F4 | `LAB-THD-006` | THD deviation 7.8e-12 absolute = 2.1e-9 relative (bound 1e-9 relative) | The bound was wrongly framed as relative; the numerical floor is absolute (relative to A₁) | Bound form changed to absolute floor + relative term | **Yes**, see F5 |
| F8 | `LAB-FRQ-N03` | DC-only input raised `REFINEMENT_FAILED` instead of `NO_FUNDAMENTAL` (still ERROR, wrong code) | The refinement ran before checking that a tone exists | Tone-power gate added before refinement | No |

**Run 2:** 44 PASS, 2 FAIL.

| ID | Case | Observation | Root cause | Resolution | Bound changed? |
|---|---|---|---|---|---|
| F5 | `LAB-THD-002` | Pure-sine THD+N 2.43e-12 (bound 1e-12) | The 1e-12 "float64 floor" was not derived from the algorithm. The frequency search stops at `xatol` = 1e-10 bin; the worst-case f0 error leaves a phase-ramp residual of ≈2e-10 of fundamental RMS | Floor re-derived from `xatol` and set to 1e-9 (5×): `LAB-THD-002` max 1e-9; THD bound 1e-9 + 1e-9·THD; THD+N bound 1e-9 + 1e-8·THD+N. The derivation is in every check's justification | **Yes** (relaxed after observation) |
| F6 | `LAB-THD-005` | 18 harmonics counted instead of 19 | H20 lies exactly at 20 kHz; f0 estimated marginally above 1000 Hz put 20·f0 just above the edge | Edge-inclusive band test with a 1e-9 relative allowance | No |

**Run 3:** 46/46 PASS.

**Before the first commit:** the new reference self-check failed (F7). The CRLB formula in `reference.analytic.sine_frequency_crlb_std_hz` was low by √2 (it used 12σ²/(A²N(N²−1)) instead of 24σ²/(A²N(N²−1))). The independent sandwich-covariance computation exposed it. Fixed. No bound used that formula after the switch to weighted fits; it now only feeds recorded context values.

Two harness errors in my own mutation test (a self-recursive monkeypatch, and a mutation that crashed instead of failing) were fixed before the first commit. No analyzer code was involved.

**Effect on the method revisions:** all methods are still revision 1. No results had been published before these changes. The method docstrings reference F1–F3 and F6.

## 7. Known limitations

**Evidence and environment**
- I did not run macOS or Windows myself. Their evidence is the GitHub check-run conclusions; per-test artifacts and logs were not retrievable from the sandbox (§1).
- The local Linux run used the sandbox's pre-installed packages, not a fresh install. The versions match the lock.
- The lock files pin exact versions but carry **no hashes**: with no index access I could not compute wheel hashes for macOS arm64 and Windows x64. Adding `--require-hashes` locks (e.g. `pip-compile --generate-hashes` or `uv lock`) is a recommended follow-up.
- Only Python 3.13 was exercised (≥ 3.12 is declared because NumPy 2.5.3 and SciPy 1.18.1 require it).
- GitHub Actions are pinned by tag (`checkout@v4`, `setup-python@v5`, `upload-artifact@v4`), not by commit SHA. All three jobs carry a Node.js 20 deprecation warning for these versions.
- The `pyproject.toml` licence field is a placeholder ("Proprietary – licence to be confirmed by owner").

**Methods**
- "Independent FFT" is interpreted as an independent *analysis layer* using NumPy's pocketfft, validated against a separate direct DFT and closed forms. It is not a from-scratch FFT implementation.
- Sample peak only. True peak (DSP-023) and loudness (DSP-024) are not implemented.
- Frequency is that of the dominant sinusoid. Requirements: ≥ 64 samples, tone ≥ 4 FFT bins from DC, tone ≥ 10 % of AC power. It is not a perceptual, missing-fundamental or polyphonic pitch tracker. Hann weighting costs efficiency in white noise (std 1.53 × CRLB in `LAB-FRQ-004`).
- THD counts harmonics up to the band edge, Nyquist and a cap of 50. For f0 below 400 Hz with a 20 kHz band, not all in-band harmonics are counted unless `--max-harmonic` is raised; cost grows as N·K². Aliased harmonics are not identified (M2).
- THD+N: non-harmonic components within ~2 bins of a band edge are counted partially (Hann PSD).
- Latency assumes the response contains a scaled, possibly inverted, delayed copy of the stimulus (normalised correlation ≥ 0.5). Fractional refinement assumes approximately pure-delay, linear-phase behaviour in bins within 20 dB of the cross-spectrum peak. It measures processing latency, not musical delay.
- No per-measurement uncertainty is reported (`uncertainty.status = not_estimated`). Lab tolerances are a-priori numerical or statistical bounds stated per check (M2 scope).
- `LAB-THD-004` relies on a 5σ statistical bound with a fixed seed. Seeded streams are bit-identical only for the same NumPy version.
- WAV only (PCM 8/16/24/32-bit, float 32/64). Analysis is per channel; there are no stereo metrics (M2).
- The HTML spectrum is display-only (peak-hold decimation); the JSON report holds the authoritative numbers.

**Governance**
- Tolerances in the `lab-selftest-m1-v1` profile were chosen by the implementer. F4/F5 relaxed bounds after observing results; the rationale is in §6 and in each check's justification text.
- `acceptance-draft-0.1` thresholds (±0.01 dB, ±0.1 cent, zero-sample latency discrepancy, −90 dBc, zero invalid samples) come from `docs/ACCEPTANCE_CRITERIA.md`. They are used only to show that injected defects are classified correctly. They are **not owner-approved**.
- No product has been measured. There are no listening, certification, benchmark or real-time claims.

## 8. Reproduction commands

```bash
git clone https://github.com/TwistedGenetics/DSP-Lab.git && cd DSP-Lab
git checkout development/m1-core            # code under test: 670814c

# macOS Apple Silicon / Linux
scripts/bootstrap.sh                          # .venv + exact lock (wheels only) + editable install + pip check
scripts/run_m1_checks.sh                      # -> results/m1/<platform>/ ; non-zero exit on any FAIL/ERROR
.venv/bin/python -m pytest -q                 # 152 tests
.venv/bin/dsp-lab validate-lab --out-dir out  # 46 cases -> out/validate-lab.json, out/validate-lab.html
.venv/bin/dsp-lab validate-lab --select 'LAB-THD-*' 'LAB-*-N*'   # subsets by stable ID
.venv/bin/python -m pytest -q tests/negative/test_analyzer_mutations.py
python scripts/validate_lab_to_markdown.py results/m1/<platform>/validate-lab.json
```

```powershell
# Windows x64
.\scripts\bootstrap.ps1
.\scripts\run_m1_checks.ps1                   # -> results\m1\win32-amd64\
.\.venv\Scripts\python.exe -m pytest -q
```

Example measurements (exit codes: 0 pass or measured, 1 FAIL, 2 ERROR):

```bash
dsp-lab generate sine --frequency 440 --amplitude-dbfs -6 --duration 1 --out tone.wav
dsp-lab analyse tone.wav --expect-frequency 440 --tolerance-cents 0.1 --max-thd-db -90 --json a.json --html a.html
dsp-lab latency --stimulus stim.wav --response resp.wav --declared-latency 64 --tolerance-samples 0
dsp-lab report a.json --html a2.html
```

To inspect the CI evidence: GitHub → Actions → workflow `m1-core` → run `46430957582` (head `4ab351c`). Download the artifacts `m1-results-macos-arm64`, `m1-results-windows-x64` and `m1-results-linux-x64`. Each contains `validate-lab.json/html`, `pytest-junit.xml`, logs, `environment.json` and `pip-freeze.txt`.

## 9. Requests to the independent reviewer

1. Re-derive or challenge the F4/F5 floor (1e-9, from `xatol` = 1e-10 bin) and the other a-priori bounds in `src/dsp_lab/runner/cases.py`.
2. Check that the THD+N computation in F3 is acceptable under `MEASUREMENT_MATHEMATICS.md`'s definition (fundamental-removed residual within the stated band).
3. Check the choice of Hann weighting as the default frequency estimator (F1) against the spec's "tuning estimator tested on off-bin tones".
4. Download the macOS/Windows artifacts and compare their `validate-lab.json` against `results/m1/linux-x86_64/validate-lab.json`. Verdicts should match; numerical deviations should differ only at rounding level.
5. Confirm the reference/analyzer independence boundary (`tests/analytic/test_reference_independence.py`) is sufficient.

Owner decisions outstanding: approve or amend the draft acceptance thresholds; licence; supported Python versions; whether to add hashed locks and SHA-pinned Actions before M2.
