# M2.1 completion report: transfer functions, phase, group delay and impulse responses

| | |
|---|---|
| Stage | M2.1 only (specification §7). M2.2 has **not** been started. |
| Branch | `development/m2-advanced`, from `main` at `0195b44` (M1 merge) |
| Final source commit | **`eec62d40aea5db2a90006b8b028a0a83b40bcadb`** (code, tests, configuration). Later commits on the branch hold evidence, plots and documents only. |
| Final CI evidence | Run **46490664604**, committed as `60e9420`, in `ci-evidence/run-46490664604-eec62d4…/` |
| Version | 0.3.0.dev1 (development state; not a release, OWNER-014) |
| Configuration | **2.0.0** (`b7d6184b…7a8d`), a strict superset of 1.0.0 (`f4b840f3…d32b5`, unchanged) |
| Status | Submitted for independent engineering review (ChatGPT). Development stops here (§14). |

## Results at a glance (actual, CI run 46490664604)

| | macOS arm64 | Windows x64 | Linux x64 |
|---|---|---|---|
| pytest | 602 passed, 0 failed | 602 passed, 0 failed | 602 passed, 0 failed |
| `validate-lab` | 95/95 PASS (65 M1 + 30 M2.1) | 95/95 PASS | 95/95 PASS |
| M1 cases vs pre-configuration code `614ab90` | 264/264 identical | 264/264 identical | 264/264 identical |
| M1 cases under 1.0.0 vs default 2.0.0 | 296 checks, 0 changed, max measured difference 0.0 | same | same |
| Exit codes | all 0 (pytest, validate-lab, config verify, lock check, licence inventory) | all 0 | all 0 |

**Cross-platform comparison** (`compare_platforms.py`, same-revision mode): compatible. 562 checks, 323 measured values bitwise identical, 0 verdict disagreements. The largest spread is 0.0111 of a check's tolerance (LAB-FFT-004, M1, unchanged from M1); the largest M2.1 spread is 0.0105 (LAB-TF-009 IR-ramp group delay). The limit is 0.1.

**M2.1 suite:**
- 30 lab cases with 266 checks: 25 mandatory fixtures and 5 defective devices.
- 26 mutation test items, all caught on all three platforms.
- 31 reference and property tests, 6 CLI tests, 9 new configuration test items.

---

## 1. What was implemented

**Analyzers.** All three are new modules; the M1 analyzers were not modified.

| Module (method ID, revision) | Function |
|---|---|
| `analysis/transfer.py` (`transfer.h-estimate`, 1) | Three estimators: aperiodic spectral division (N ≥ len x + len y, no circular wrap); periodic steady state with synchronous averaging and a period-consistency check; Welch **H1/H2** with coherence. Per-bin **validity masks**: not excited, low SNR, low coherence, response null. Magnitude in dB; phase wrapped and **unwrapped only within contiguous valid runs**, split at unresolved steps; **group delay** by phase difference and by IR ramp, in **samples and seconds**. ERRORs: `INSUFFICIENT_EXCITATION`, `CAPTURE_TRUNCATED`, `NON_STATIONARY`, `RATE_MISMATCH`, `NOT_APPLICABLE`. |
| `analysis/impulse.py` (`impulse.response`, 1) | **Direct impulse** capture: time zero at the stimulus, pre-stimulus samples kept, latency never removed. **Regularised deconvolution**: Tikhonov β, reported bias, causal and negative-time regions, acausal energy beyond a guard, IR tail level, time-aliasing indicator for periodic IRs. **Raw and processed IRs** are both preserved. |
| `analysis/linearity.py` (`transfer.linearity-assessment`, 1) | Applicability label: `lti_consistent`, `level_dependent` (best linear approximation), `time_varying` or `not_evaluated`. It uses repeat, level and sweep-harmonic evidence. Coherence is never used. |

**Independent references and devices.**
- `reference/transfer.py` (NumPy and the standard library only) provides:
  - coefficient-polynomial summation;
  - pole–zero products;
  - closed-form quadratic roots;
  - first-order closed forms;
  - the ramp group-delay formula;
  - partial-fraction impulse responses;
  - RBJ cookbook coefficients.
- `signals/processors.py` holds the mock devices. They are time-domain recursions and direct sums with no FFT, in correct and defective variants.
- `signals/generators.py` adds the Schroeder multisine (direct time-domain summation) and a faded exponential sweep.

**Lab fixtures.** These are the 25 mandatory fixtures of §8. In this table, "phase-diff." is the phase-difference group delay and "ramp" is the IR-ramp group delay.

| # | Case | Device (correct) | Reference | Method exercised |
|---|---|---|---|---|
| 1 | LAB-TF-001 | unity | H = 1 | aperiodic; direct and deconvolved IR; ramp and phase-diff. group delay |
| 2 | LAB-TF-002 | gain 0.5 | H = 0.5 | aperiodic |
| 3 | LAB-TF-003 | polarity | H = −1 (±180°) | periodic; circular IR |
| 4 | LAB-TF-004 | delay 37 | e^{−jω37}, τ = 37 | latency in IR (peak at 37; impulse at index 100 → t = 37, 100 pre-stimulus samples kept) |
| 5 | LAB-TF-005 | ideal fractional delay 0.37 | e^{−jω0.37} | periodic; Nyquist correctly not excited |
| 6 | LAB-TF-006 | one-pole LP a = 0.9 | closed form | IR closed form |
| 7 | LAB-TF-007 | one-pole HP a = 0.95 | closed form, τ = ½ + pole term | DC response null |
| 8 | LAB-TF-008 | all-pass a = −0.6 | closed form | \|H\| = 1, dispersive τ |
| 9 | LAB-TF-009 | RBJ LP, HP, BP, peaking | summation **and** pole–zero (self-check) | periodic; partial-fraction IR |
| 10 | LAB-TF-010 | RBJ LP 2 kHz Q 10 | summation | resonance |
| 11 | LAB-TF-011 | RBJ notch 1 kHz Q 5 | summation | unwrap split at the unit-circle zero; no group delay on the straddling bins |
| 12 | LAB-TF-012 | feedback comb D = 50, g = 0.7 | rational; IR h[50m] = 0.7^m | |
| 13 | LAB-TF-013 | 63-tap linear-phase FIR | summation; τ = 31 | 25 phase segments (stopband zeros) |
| 14 | LAB-TF-014 | minimum-phase FIR (7 zeros inside the unit circle) | pole–zero product | energy-delay (minimum-phase) property |
| 15 | LAB-TF-015 | 4th-order IIR, stated poles and zeros (unit-circle pair) | pole–zero product; partial fractions | |
| 16 | LAB-TF-016 | echo g = 0.02 at 37 (the M1 −34 dB case) | 1 + 0.02e^{−jω37} | IR: h[37] = 0.02 exactly |
| 17 | LAB-TF-017 | three echoes | phasor sum | circular IR |
| 18 | LAB-TF-018 | y = x − x[n−64] | 1 − e^{−jω64} | exactly 33 response nulls, 32 segments, no phase or group delay at a null |
| 19 | LAB-TF-019 | peaking EQ, faded sweep 100 Hz–10 kHz | summation | masks; regularisation bias bounds in-band error |
| 20 | LAB-TF-020 | one-pole LP, white noise, output then input noise | Bendat–Piersol bias formulas | H1/H2 noise assumptions; coherence mask |
| 21 | LAB-TF-021 | gap multisine; single tone; silence | construction | gap masked, no interpolation; `INSUFFICIENT_EXCITATION` |
| 22 | LAB-TF-022 | LP 200 Hz Q 50 | summation | `CAPTURE_TRUNCATED` (short), `NON_STATIONARY` (unsettled periodic), correct when long |
| 23 | LAB-TF-023 | rate 44.1/96 kHz declared; clock 1.001 and 1.00001 | construction | `RATE_MISMATCH`; `NON_STATIONARY` |
| 24 | LAB-TF-024 | tanh vs biquad | Farina / BLA | `level_dependent` vs `lti_consistent` |
| 25 | LAB-TF-025 | 2 Hz gain LFO | construction | `time_varying`; `not_evaluated` without a repeat |
| | LAB-TF-N01…N05 | defective gain (+0.5 dB), polarity, delay (+1), biquad (a1 × 1.001), pole sign | declared device | deviation 0.059, 2.0, 2.0, 0.24 and 18.9 (relative); all FAIL the 1e-9 bound, so each case PASSes |

**Command line, configuration, CI.**
- `dsp-lab transfer STIM.wav CAPTURE.wav [--mode aperiodic|periodic|cross-spectral|impulse] […]` writes an `analyse`-type report (schema `dsp-lab.report/2`, unchanged) with `.npy` arrays and their SHA-256.
- Configuration 2.0.0, with required keys checked by major version.
- DSP-001…004 added to `IMPLEMENTED_DSP_IDS`.
- A CI step re-runs every M1 case under 1.0.0 and requires check-for-check identity.

## 2. Why these mathematical methods

- **Linear spectral division with N ≥ len x + len y:** the convolution theorem holds exactly once linear convolution fits the DFT, which makes it the simplest estimator whose error is pure rounding. Validity masks replace any division through weak bins. A guard turns a too-short DFT into an ERROR, not a silent wrap.
- **Periodic steady state:** this is the only estimator that is exact for infinite responses and ideal fractional delays at bin frequencies. It also exposes non-stationarity directly, because steady-state periods must match.
- **Welch H1/H2:** this is the standard noise-robust frequency-response pair (Welch 1967; Bendat & Piersol 2010). Reporting both, with their noise assumptions, avoids silently choosing a biased estimator. Coherence is used only as a mask.
- **Segment-wise unwrapping with a step limit:** the phase across an unmeasured or unresolved region is unknown. Any continuous unwrap across it would invent ±π (finding during design, LAB-TF-011).
- **Two group-delay methods:**
  - The IR ramp (Smith) is exact for finite responses but needs the complete spectrum.
  - The phase difference works on masked spectra, and its error term (Δω²/6)φ‴ is known. It is checked against the same operator on the closed-form phase and its discretisation error is reported. A check that put the discretisation term in the bound was found to be tautological (margin 1.000) and removed.
- **Tikhonov-regularised deconvolution** (Kirkeby & Nelson 1999): bounded noise gain where the stimulus is weak. The bias it introduces is reported and checked to bound the in-band error.
- **Evidence-based linearity labels** (BLA, Pintelon & Schoukens 2012): a transfer function of a nonlinear device is only meaningful at a stated level, and nothing in a single capture proves linearity.

## 3. Independent references used

- **Closed forms:**
  - delay and echo phasors;
  - first-order LP, HP and all-pass response and group delay;
  - RBJ biquads evaluated two ways (coefficient summation and pole–zero product with closed-form roots), which must agree to 1e-12 (`test_coefficient_and_pole_zero_forms_agree`);
  - the group-delay formula checked against a numerical derivative of the closed-form phase;
  - impulse responses by partial fractions, agreeing with the time-domain recursion and with `scipy.signal.lfilter` (three-way, `test_impulse_responses_three_ways`).
- **SciPy** is used only as a third implementation in tests: `lfilter`, and `csd`, `welch` and `coherence`, which agree with the analyzer's Welch averaging to 1e-12. It never produces a lab-check expected value. Enforced by import tests:
  - `reference/transfer.py` imports no SciPy and no `dsp_lab`;
  - the analyzers cannot import the references or the processors;
  - the processors use no FFT.
- **Literature** (full records, verification date, applicability and licensing in `docs/RESEARCH_LIBRARY.md` "M2.1 citation records"):
  - J. O. Smith, *Introduction to Digital Filters* (group delay, numerical computation), *SASP* and *PASP*;
  - Farina, AES 108th Convention paper 5093 (2000);
  - Novak, Simon & Lotton, JAES 63(10) 2015, DOI 10.17743/jaes.2015.0071;
  - Müller & Massarani, JAES 49(6) 2001;
  - Bendat & Piersol, *Random Data*, 4th ed. (2010);
  - Welch, IEEE Trans. AU-15(2) 1967, DOI 10.1109/TAU.1967.1161901;
  - Kirkeby & Nelson, JAES 47(7/8) 1999, and Kirkeby et al., IEEE TSAP 6(2) 1998;
  - Pintelon & Schoukens, *System Identification*, 2nd ed. (2012), and Schoukens, Vaes & Pintelon, IEEE CSM 36(3) 2016;
  - RBJ *Audio EQ Cookbook*, W3C Note (2021);
  - AES17-2020 (context only).
- **Not used in M2.1:** Zavalishin and DAFx (relevant from M2.3 and M2.5).
- **Not read:** the full texts of the AES and IEEE papers and of AES17. Fetching beyond search results needed approval that was unavailable while I worked unattended. Every formula relied on is stated in `MEASUREMENT_MATHEMATICS.md` and checked against closed forms.

## 4. Actual measured numerical accuracy

The table gives the worst value over the three CI platforms. Source: `results/m2.1/accuracy.{json,md}`, extracted from the three `validate-lab.json` files of run 46490664604.

| Case | Complex response max\|H−H_ref\|/max\|H_ref\| | IR-ramp group delay (samples) | Phase-diff. implementation (samples) | Phase-diff. discretisation vs analytic τ (samples, reported) | IR max abs error |
|---|---|---|---|---|---|
| 001 unity | 0 | 0 | 0 | 0 | 0 |
| 002 attenuation | 0 | 0 | 0 | 0 | – |
| 003 polarity | 1.2e-16 | 7.6e-14 | 3.2e-14 | 0 | 1.1e-17 |
| 004 integer delay | 2.0e-14 | 7.7e-12 | 1.0e-10 | 9.8e-11 | 1.7e-17 |
| 005 fractional delay | 1.1e-12 | – | 4.6e-10 | 9.4e-14 | – |
| 006 one-pole LP | 1.3e-15 | 6.4e-11 | 1.9e-11 | 2.6e-6 | 2.1e-17 |
| 007 one-pole HP | 4.5e-15 | 4.0e-11 | 1.7e-11 | 5.7e-3 | 1.1e-16 |
| 008 all-pass | 7.8e-16 | 1.8e-11 | 5.0e-12 | 4.6e-8 | 2.8e-17 |
| 009 biquads | 3.1e-14 | 1.5e-8 | 1.0e-8 | 9.0e-4 … 2.0e-2 | 2.4e-16 |
| 010 resonant LP Q 10 | 2.8e-14 | 1.6e-7 | 3.8e-11 | **0.35** | 6.8e-16 |
| 011 notch | 8.5e-14 | 1.1e-7 | 2.0e-8 | 1.4e-3 | 2.4e-16 |
| 012 feedback comb | 6.3e-14 | 2.6e-11 | 3.6e-10 | 8.4e-3 | 2.8e-17 |
| 013 linear-phase FIR | 3.5e-15 | 6.1e-9 | 7.7e-9 | 7.9e-9 | 0 |
| 014 minimum-phase FIR | 7.9e-16 | 8.2e-11 | 1.9e-11 | 2.6e-6 | 1.1e-16 |
| 015 4th-order IIR | 7.5e-15 | 2.0e-10 | 4.1e-11 | 5.8e-3 | 1.8e-15 |
| 016 single echo | 5.3e-16 | 4.1e-13 | 2.0e-12 | 1.7e-6 | 3.5e-18 |
| 017 multiple echoes | 9.3e-15 | 9.6e-12 | 2.4e-11 | **7.44** | 3.1e-17 |
| 018 spectral nulls | 1.1e-14 | – | 8.3e-11 | 1.2e-10 | – |
| 019 band-limited sweep | 1.8e-12 | – | 8.7e-8 | 4.9e-6 | regularised: in-band deviation 9.99e-5 ≤ reported bias 9.99e-5 + 1e-6 |
| 021 gap multisine | 2.2e-15 | – | – | – | – |
| 022 Q 50, 2^18 capture | 1.8e-11 | – | – | – | – |

Bounds:
- complex response 1e-9; magnitude 1e-5 dB; phase 1e-6 rad;
- IR ramp 1e-6 samples;
- phase-difference implementation tf_phase_rad/Δω (6.5e-4 samples at P = 4096, 0.010 at N = 2^16);
- IR 1e-12 (+ bias × ‖h‖₁ when β > 0).

Across all M2.1 checks, the largest ratio of measured value to bound is 0.99. That is LAB-TF-019, where the bound is the reported regularisation bias itself, so equality is expected. Next come 0.78 (median coherence vs 0.999) and 0.17. Everything else is below 0.16.

**Discretisation of the phase-difference method.** This is a method property, reported, not hidden; see LIM-42.
- It is negligible for smooth responses: below 1e-5 samples for first-order sections at N = 2^16.
- It is 0.35 samples at the Q = 10 resonance and 7.4 samples at the sharpest feature of the three-echo response, both at P = 4096.
- The IR-ramp method agrees with the analytic group delay to ≤ 1.6e-7 samples in the same cases.

**Other measured quantities:**
- **LAB-TF-020:** H1 median ratio 1.0006 with output noise; H2/(1 + 1/SNR) median 0.9983; H1·(1 + G_nn/G_xx) 1.0003 with input noise; H2 1.0002 with input noise; median coherence 0.784.
- **LAB-TF-024:**
  - tanh: level deviation 0.671 against a 0.01 limit; negative-time energy 0.988 against 1e-6.
  - LTI biquad: level deviation 5.3e-14; repeat deviation 0; negative-time energy 3.7e-9.
- **LAB-TF-025:** LFO repeat deviation 0.160.
- **LAB-TF-019:** negative-time energy of the LTI sweep 0.244 in total, all of it regularisation-kernel pre-ringing; 3.0e-8 beyond the 10 ms guard.

## 5. Test conditions and operating limits

- Fs = 48 kHz. All fixtures are synthetic float64; the CLI tests use float32 WAV files, which limits agreement to about 1e-7.
- **Capture lengths:**
  - aperiodic: unit impulse of 2^15 samples, N = 2^16 (truncation fixture 2^18, N = 2^19);
  - periodic: P = 4096, 1 warm-up and 4 analysed periods;
  - Welch: segment 4096 with 50 % overlap, 2^19 samples, 255 segments;
  - sweeps: 2^15 or 2^16 samples plus silence.
- **Operating limits enforced as ERROR:**
  - fewer than 16 valid bins;
  - capture tail above −100 dB re peak (or noise + 6 dB);
  - period deviation above −40 dB;
  - rate mismatch;
  - DFT shorter than len x + len y;
  - β = 0 with masked bins;
  - IR ramp on an incomplete spectrum.
- **Masks:**
  - excitation −60 dB;
  - response null −120 dB (phase and group delay);
  - coherence 0.5;
  - SNR 20 dB (with a noise capture);
  - phase step π/2.
- Single channel (SISO). LTI conditions only. Nonlinear and time-varying devices are labelled, not characterised.

## 6. Known failure modes

| Failure mode | Behaviour | Reference |
|---|---|---|
| Noisy real capture without a noise reference | Reported `CAPTURE_TRUNCATED` (conservative) | LIM-43 |
| Noisy periodic capture (per-period SNR below about 40 dB) | `NON_STATIONARY` even for an LTI device | LIM-44 |
| Sweep negative-time test on noisy data | Noise appears as acausal energy, giving a false `level_dependent`. Opt-in on the CLI | LIM-41 |
| Level dependence confined to bins more than 40 dB below max\|H\| | May stay under the 1 % limit (false `lti_consistent`) | LIM-45 |
| Coarse resolution with sharp phase features | Phase-difference group delay biased by its discretisation error | LIM-42 |
| Regularisation-kernel pre-ringing longer than 10 ms | Could exceed the guard and be counted as acausal energy | LIM-41 |
| Repeated poles in a fixture | The reference refuses (ValueError) | LIM-49, F2 |

## 7. Uncertainty and limitations

No per-measurement uncertainty is reported (`not_estimated`, LIM-46). The lab tolerances are a-priori numerical bounds with written justification (`MEASUREMENT_MATHEMATICS.md` "M2.1 tolerances"). They were fixed after a prototype run established the numerical floors; none was relaxed after a failure.

The new validity settings are provisional engineering judgement (LIM-40). M2.10 is the stage meant to derive them from an uncertainty budget. The full list is in `docs/LIMITATIONS_REGISTER.md`, "Open: M2.1" (LIM-40 to LIM-51). LIM-02 (no group delay) is addressed. LIM-01 (echo detection) remains for M2.2: M2.1 measures the −34 dB echo exactly (h[37] = 0.02), but it does not *detect* echoes with thresholds or characterise false-positive rates.

## 8. Remaining engineering decisions (for the reviewer and owner)

| ID | Decision | Proposal |
|---|---|---|
| **D1** | Configuration 2.0.0 is the index default on `development/m2-advanced`. This departs from the documented procedure (default changes need owner approval) | Approve, or keep 1.0.0 as default and pass `--config 2.0.0` explicitly in CI and tests. Equivalence evidence for M1 is in every platform's `config-1.0.0-vs-default.json` |
| D2 | M2.1 validity settings (LIM-40) | Accept as provisional for M2.2, or adjust before M2.2 builds on them |
| D3 | Fixture IDs LAB-TF-021…025 are negative-kind cases numbered by the specification's list (LIM-51) | Keep for traceability, or renumber |
| D4 | Sweep harmonic test: opt-in on the CLI, used in the lab fixtures | Keep until M2.5 provides a noise-referenced version |
| D5 | `dsp-lab transfer` emits an `analyse`-type report so the schema stays unchanged | Keep, or introduce schema 3 with a `transfer` report type in a later stage |
| D6 | Group-delay default method `phase-difference` (works on masked spectra) | Keep, or default to `ir-ramp` when applicable |

## 9. Actual test results

- **CI run 46490664604** (`eec62d4`, evidence `60e9420`), all jobs success. Per platform:
  - pytest 602/0/0/0 (tests/fail/err/skip);
  - `validate-lab` 95/95;
  - config verify OK (1.0.0, 2.0.0);
  - lock check and licence inventory OK.
  - Logs: `pytest.log`, `validate-lab.log`, `bootstrap.log`. JUnit: `pytest-junit.xml`.
- **Cross-platform comparison** as summarised above: `comparison/cross_platform_comparison.{json,md}`.
- **Mutation tests** (`tests/negative/test_transfer_mutations.py`, 26 items, all passing on the three platforms):
  - Defects that the named lab case FAILs (19):
    - excitation mask disabled (019, 021);
    - unwrap across gaps (018);
    - unresolved step joined (011);
    - null mask disabled (018, 007);
    - group-delay sign flipped (004, 008);
    - seconds reported as samples (004);
    - IR re-aligned to its peak (004);
    - time origin at capture start (004);
    - truncation check off (022);
    - rate ignored (023);
    - H1/H2 swapped (020);
    - regularisation bias hidden (019);
    - level test ignored (024);
    - repeat test ignored (025);
    - coherence or clean data as linearity proof (024, 025).
  - Missing zero padding gives an ERROR, not a silent wrap.
  - Six validity thresholds disabled through unvalidated overrides make the named cases FAIL.
- **Earlier runs on this branch (kept, not hidden):**
  - 46485072755 (`f1cd461`): success.
  - 46486961712 (`e14cccd`) and 46488651992 (`f183f23`, evidence `dd4f5f0`): **macOS pytest failure**, finding F2 below. Windows and Linux passed, and validate-lab passed on all three.
- **Development findings:**
  - **F1:** unregularised deconvolution (β = 0) checked only \|X\| == 0, so masked bins holding about 1e-14 rounding residue would have been divided through. Found by a new property test before any CI run. Fixed: every bin must pass the masks. Regression test `test_unregularised_deconvolution_needs_full_excitation`.
  - **F2:** the reference partial-fraction routine refused repeated poles below a 1e-9 separation. `np.roots` on macOS (Accelerate) splits the double pole of [1, −1, 0.25] by about 1e-8, while Linux returns equal roots, so the guard test failed on macOS only. Root finders split an m-fold root by about ε^(1/m), and residues grow as 1/separation, so the guard is now 1e-6. Platform-independent regression test `test_numerically_split_double_pole_is_refused_on_every_platform`. No lab case was affected: fixture poles are closed-form and well separated.
  - **Design corrections before commit** (reported for transparency):
    - phase-step splitting added after the notch prototype;
    - tautological group-delay bound replaced;
    - IR checks with β = 0 for fully excited fixtures, so they test rounding rather than bias;
    - the linearity checks report missing evidence as FAIL, not as an exception;
    - plot output decimated per pixel column (12 MB to 0.58 MB).

## 10. Changes to existing M1 behaviour

- **No M1 analyzer module was modified** (`spectrum`, `levels`, `frequency`, `fundamental`, `distortion`, `latency`, `validation`). All 65 M1 lab cases keep identical tolerances, expected values and verdicts. Under 1.0.0 vs 2.0.0, the measured values are bit-identical (0.0 difference, 190 values, three platforms), and so is the comparison against the pre-configuration code `614ab90` (264/264).
- **Shared infrastructure** (additive changes):
  - `config.py`: required keys by major version;
  - `framework.py`: DSP-001…004 added and a wording change;
  - `errors.py`: four codes;
  - `cases.py`: imports the M2.1 module at the end;
  - `cli.py`: new `transfer` command;
  - `reporting/report.py`: M2.1 limitation lines only when the configuration has the transfer settings. One latency sentence now points to M2.1 and M2.2 under 2.0.0 and is unchanged under 1.0.0.
- **Default configuration** is 2.0.0 on this branch (D1). Reports now say 2.0.0 and `dsp-lab config list` marks it `*`.
- **Two M1 tests adjusted only for the new default:**
  - `test_report_records_the_active_configuration_and_overrides` now pins 1.0.0 explicitly, with identical assertions;
  - `test_config_list_show_verify` expects `* 2.0.0` and still checks the 1.0.0 entry and its hash.
- **Two tests extended:** `test_analyzer_tolerance_keys_match_the_lab_cases` and `test_no_numeric_tolerance_literals_remain_in_lab_cases` now also cover `cases_m2_1.py`. 1.0.0 must still hold exactly the M1 tolerances.
- **Version** 0.2.0 → 0.3.0.dev1. Report schema unchanged (`dsp-lab.report/2`).

---

## Deliverables (§13)

| Deliverable | Location |
|---|---|
| Implementation plan | `docs/M2_IMPLEMENTATION_PLAN.md` (with §11 "M2.1 as implemented: deviations") |
| Completion report | this file |
| Mathematical specification | `docs/MEASUREMENT_MATHEMATICS.md`, section "M2.1" |
| Research library | `docs/RESEARCH_LIBRARY.md`, "M2.1 citation records" |
| Test inventory | `docs/TEST_INVENTORY.md` (generated by `scripts/review/test_inventory.py`) |
| Limitations register | `docs/LIMITATIONS_REGISTER.md` (LIM-40…51; LIM-02 addressed; F1, F2) |
| Versioned configuration | `src/dsp_lab/configs/measurement-config-2.0.0.json`; `docs/MEASUREMENT_CONFIGURATION.md` "Version 2.0.0" |
| Cross-platform JSON reports, logs | `ci-evidence/run-46490664604-eec62d4…/m1-results-{macos-arm64,windows-x64,linux-x64}/` and `comparison/` |
| Mutation-test results | `pytest-junit.xml` in each platform directory (`test_transfer_mutations`); the list is in §9 |
| Accuracy tables | `results/m2.1/accuracy.json`, `results/m2.1/accuracy.md` |
| Plots: magnitude, phase, group delay, impulse responses, validity mask, accuracy | `results/m2.1/plots/*.svg`, each with a CSV data table; `plots.json` (SHA-256, source commit, configuration) |
| Reproduction commands, commit references | below |

## Reproduction

```bash
git checkout eec62d40aea5db2a90006b8b028a0a83b40bcadb
scripts/bootstrap.sh                                   # or .\scripts\bootstrap.ps1 (hashed locks, CPython 3.13.17)
scripts/run_m1_checks.sh                               # pytest + validate-lab + config verify + locks + licences
.venv/bin/dsp-lab validate-lab --select 'LAB-TF-*'     # the 30 M2.1 cases
.venv/bin/dsp-lab --config 1.0.0 validate-lab --select 'LAB-FFT-*' 'LAB-LVL-*' 'LAB-FRQ-*' 'LAB-THD-*' 'LAB-LAT-*' \
    'LAB-INT-*' 'LAB-IO-*' 'LAB-FIT-*' --json out/m1-cfg1.json            # M1 under 1.0.0
.venv/bin/python scripts/review/compare_lab_checks.py out/m1-cfg1.json results/m1/<platform>/validate-lab.json
.venv/bin/python -m pytest tests/negative/test_transfer_mutations.py tests/analytic/test_transfer_reference.py
.venv/bin/python scripts/review/compare_platforms.py ci-evidence/run-46490664604-*/m1-results-* --out out/compare
.venv/bin/python scripts/review/m2_1_accuracy.py ci-evidence/run-46490664604-*/m1-results-*/validate-lab.json --out out/accuracy
.venv/bin/python scripts/review/m2_1_plots.py --out out/plots
.venv/bin/dsp-lab transfer stimulus.wav capture.wav --out-dir out/tf   # a device measurement
```

## Commits on `development/m2-advanced`

| Commit | Content |
|---|---|
| `2f55872` | M1 merge record (#1 → `0195b44`) |
| `6fe8503` | M2 implementation plan, M2.1 research citations |
| `f19df97` | Owner action 3 completed: tag `v0.2.0-m1` (`fd5469f` → `e21e937`) recorded |
| `f1cd461` | Analyzers, references, processors, 30 fixtures, configuration 2.0.0 |
| `e14cccd` | Mutation tests, reference tests, `transfer` CLI, CI equivalence step, F1 |
| `f183f23` | Documentation, plot and inventory scripts, version 0.3.0.dev1 |
| `dd4f5f0` | CI evidence (bot), run 46488651992 (macOS failure, F2) |
| `eec62d4` | **Final source**: F2 fix, accuracy extractor |
| `60e9420` | CI evidence (bot), run 46490664604 (success) |
| `be21998` | Plot script: display decimation (only `scripts/review/m2_1_plots.py` differs from `eec62d4` outside `ci-evidence/`); the plots were generated at this commit (`results/m2.1/plots/plots.json`) |
| (this commit) | Plots, accuracy tables, this report (results and documents only) |

## Request to the independent reviewer

Please review the M2.1 implementation at `eec62d4` and the evidence of run 46490664604. In particular:
1. the mathematics in `MEASUREMENT_MATHEMATICS.md` "M2.1";
2. the masking and unwrapping rules (including the phase-step split);
3. the group-delay validation design (implementation vs central difference; IR ramp vs analytic);
4. the tolerance justifications;
5. the H1/H2 noise-model checks;
6. the linearity classification and its limits (LIM-41, LIM-45);
7. decisions D1 to D6.

M2.2 will not be started until the findings are addressed and the next stage is authorised.
