# Measurement configuration (LAB-M1-012)

Every number that decides a DSP-Lab result lives in one **versioned measurement configuration**. This document describes the format, the six sections, every setting of version 1.0.0, how a report records the configuration, and how a configuration may change.

Status:
- **1.0.0** (M1): approved by the product owner as the provisional M1 reference (OWNER-004; recorded in `approvals.json`; file and hash unchanged). Its values are engineering settings, not industry standards.
- **2.0.0** (M2.1, on `development/m2-advanced`): a strict superset of 1.0.0. **Approved by the product owner as the M2 development default (OWNER-015)**; its M2.1 validity thresholds are accepted provisionally, pending measurement uncertainty analysis (OWNER-016). The approval is recorded in `approvals.json`; the file and its hash are unchanged.
- **3.0.0, 4.0.0**: see their sections (4.0.0 is the current default, OWNER-023).
- **5.0.0** (M2.2): candidate, strict superset of 4.0.0, **not the default**; final values await owner approval.

## Files

| File | Purpose |
|---|---|
| `src/dsp_lab/configs/measurement-config-<X.Y.Z>.json` | One released configuration per version (schema `dsp-lab.measurement-config/1`). Ships with the package. |
| `src/dsp_lab/configs/index.json` | Append-only list of released versions with the SHA-256 of each file's canonical JSON, its status and the default version. |
| `src/dsp_lab/config.py` | Loader, validator, active configuration, overrides and report record. |
| `tests/analytic/test_measurement_config.py` | Freezes the hash of each released version (`RELEASED`) and the 1.0.0 values. |

The SHA-256 is computed over the canonical JSON (sorted keys, compact separators, UTF-8), so it does not depend on whitespace or on git line-ending conversion on Windows.

## Sections

The configuration separates five threshold categories, as the acceptance response required, plus the method defaults. Each check in a report carries its `category` and, when the bound comes from the configuration, its `config_key`.

| Section | Category on checks | What it decides | Violation |
|---|---|---|---|
| `analyzer_tolerances` | `analyzer_tolerance` | How closely the lab's analyzers must match analytic references in `validate-lab` | FAIL of a lab self-test |
| `measurement_validity` | `measurement_validity` | Whether a measurement is valid at all | ERROR (or a `not_valid` label for the full-band THD estimate) |
| `method_defaults` | (none, these are not thresholds) | What is measured by default (band, order cap, edge rule, fit weighting) | n/a |
| `product_acceptance` | `product_acceptance` | Provisional product targets (`acceptance-draft-0.1`) | FAIL against a draft target; never used to approve anything |
| `regression_comparison` | `regression_comparison` | Comparison against approved baselines | Not defined in M1 (no baselines exist) |
| `platform_numerical` | `platform_numerical` | Agreement required between platforms for one commit | Used by `scripts/review/compare_platforms.py` |

User limits given on the command line (`--tolerance-cents`, `--max-thd-db` and so on) are recorded as `product_acceptance` checks with profile `user-expectation (command line)`. Render-contract checks (`--expect-length`) are `measurement_validity`.

## Version 1.0.0 settings

Configuration 1.0.0 holds exactly the values that were hard-coded at commit `614ab90`. CI proves this on every platform: it re-runs `validate-lab` with the code of `614ab90` on the same runner and requires all 264 checks of that run to have identical tolerance, expected value and verdict (`scripts/review/pre_config_equivalence.py`, evidence `config-equivalence.json`).

Version 1.0.0 adds four keys, used only by the new checks LAB-FFT-008 and LAB-THD-008: three lab tolerances (`zero_power_abs`, `edge_rounding_ulps`, `numerical_contamination_max`) and one validity setting (`thd_full_band_estimate.max_noise_contamination`). The validity setting only labels the full-band THD estimate and changes no measured value. The section `platform_numerical` is also new. Its verdict-equality requirement already existed in `compare_platforms.py`. Its spread limit (0.1 of a check's tolerance) is a new pass criterion; it was chosen with the earlier cross-platform evidence in view, whose largest spread was 0.011.

### measurement_validity

| Setting | Value | Read by | Effect |
|---|---|---|---|
| `latency.max_secondary_ratio` | 0.5 | `latency.measure_latency` | Secondary/main correlation peak ratio at or above this is `LATENCY_AMBIGUOUS` |
| `latency.max_phase_residual_rad` | 0.05 | `latency.measure_latency` | A weighted RMS phase residual above this means the response is not a pure delay: `LATENCY_MODEL_INVALID` |
| `latency.min_correlation` | 0.5 | `latency.measure_latency` | Normalised correlation peak below this is `NO_CORRELATION` |
| `harmonic_fit.max_condition_number` | 1e6 | `frequency._solve_checked` | Above this is `ILL_CONDITIONED` |
| `harmonic_fit.min_effective_observation_factor` | 2.0 | `frequency.check_observations` | Fewer than factor × coefficients Kish-effective observations is `INSUFFICIENT_OBSERVATIONS` |
| `fundamental_inference.tie_margin` | 0.01 | `fundamental.infer_fundamental` | Candidates within 1 % explained power are tied |
| `fundamental_inference.ambiguity_margin` | 0.2 | same | Integer-related candidates within 20 % make the result `ambiguous` |
| `fundamental_inference.min_explained` | 0.5 | same | A best candidate explaining less than 50 % of peak power is `NO_FUNDAMENTAL` |
| `fundamental_inference.peak_threshold_db` | -60 | same | Peaks below -60 dB re strongest are ignored |
| `fundamental_inference.max_peaks`, `max_divisor`, `match_tol_bins`, `hint_tolerance`, `missing_level_db`, `max_refine_orders` | 40, 10, 0.25, 0.03, -60, 20 | same | Search parameters, kept with the group so it reproduces as one unit |
| `dominant_frequency.min_power_fraction` | 0.1 | `frequency.estimate_frequency` | A dominant tone carrying less than 10 % of AC power is `NO_FUNDAMENTAL` |
| `thd_full_band_estimate.max_noise_contamination` | 0.1 | `distortion.measure_distortion` | Above this, the full-band THD estimate is labelled `not_valid` |

### method_defaults

| Setting | Value | Meaning |
|---|---|---|
| `harmonic_fit.weighting` | `hann` | Least-squares sample weights for frequency, fundamental and THD fits |
| `latency.phase_fit_threshold_db` | -20 | Bins used by the phase-slope fit (relative to the strongest bin) |
| `spectrum.band_edge_mode` | `fractional` | Band-power edge rule (see LAB-FFT-007 and LAB-FFT-008) |
| `distortion.default_band_hz` | [20, 20000] | THD and THD+N band when none is given |
| `distortion.max_harmonic` | 50 | Order cap of limited-order THD |
| `distortion.excluded_order_half_width_bins` | 3 | Integration half-width for the excluded-order estimate |

### product_acceptance

Profile `transparent` holds the provisional "transparent-mode" targets of `docs/ACCEPTANCE_CRITERIA.md`: gain ±0.01 dB, tuning ±0.1 cent, latency discrepancy 0 samples, clean oscillator -90 dBc and invalid samples 0. The targets M1 cannot evaluate are listed in `targets_not_evaluated_in_m1`.

These are provisional targets, not universal release requirements. The profiles `modern`, `character`, `vintage` and `hardware` exist only as placeholders marked "not defined; requires owner approval". Character and vintage modes must get their own approved targets; there is no blanket THD threshold. No profile and no baseline is promoted without explicit owner approval.

### platform_numerical

| Setting | Value | Meaning |
|---|---|---|
| `require_identical_verdicts` | true | Every case and check verdict must agree across platforms for one commit |
| `max_spread_fraction_of_tolerance` | 0.1 | The spread of a measured value across platforms must stay within 10 % of that check's tolerance (`scripts/review/compare_platforms.py` exits 1 otherwise) |

Since LAB-M1-013, `scripts/review/compare_platforms.py` refuses to compare incompatible evidence and exits 2. It reads these settings only from the reports themselves, and only after checking that every report recorded the same configuration hash, version, overrides and settings. There is no fallback to default tolerances. The rejection rules are:

- invalid or incomplete reports, and missing mandatory evidence files;
- inconsistent evidence within a directory;
- mixed schema versions;
- duplicate platforms;
- different source commits, or modified working trees, unless `--mode version-regression` is chosen explicitly;
- configuration mismatches;
- analyzer method revision mismatches;
- missing checks;
- unit, tolerance, value-status or expected-value mismatches.

One comparator rule is engineering judgement and is recorded in the script: run-time tolerance bounds may differ between machines by at most 1e-9 relative (`BOUND_REL_EQUALITY`). It was raised from 1e-12 after the accepted M1 evidence showed a 1.6e-12 macOS difference in LAB-THD-007. Schema-1 reports are compared only with `--allow-legacy-v1 --legacy-config VERSION`, and the output states that their configuration could not be verified. CI runs the comparison as the job `cross-platform comparison`.

### analyzer_tolerances

These are the 34 mathematical tolerances of the lab self-tests. Each one's justification is recorded in every check that uses it (see `src/dsp_lab/runner/cases.py`).

| Key | Value | Used for |
|---|---|---|
| `frequency_cents` | 1e-4 | Noiseless frequency and pitch error (cents) |
| `thd_floor_ratio`, `thd_relative`, `thdn_relative` | 1e-9, 1e-9, 1e-8 | Noiseless THD bound `floor + rel × expected` (THD+N uses `thdn_relative`) |
| `harmonic_level_db`, `thd_db_abs` | 1e-8, 1e-6 | Harmonic level and THD in dB |
| `inharmonic_leakage_rel` | 1e-5 | Leakage of non-harmonic tones into harmonic amplitudes |
| `direct_dft_abs`, `dirichlet_closed_form_abs`, `window_vs_scipy_abs` | 1e-10, 1e-9, 1e-14 | FFT against direct DFT, closed-form DFT of a cosine, windows against SciPy |
| `float64_sum_rel_tight`, `float64_sum_rel`, `phase_rounding_rel` | 1e-13, 1e-12, 1e-10 | float64 summation and generator phase rounding |
| `exact_float_abs`, `bit_exact`, `db_conversion_abs`, `level_error_db`, `float32_unit_roundoff` | 1e-15, 0, 1e-12, 1e-9, 2^-24 | Level and peak checks |
| `latency_integer_samples`, `latency_integer_ms`, `latency_fractional_samples` | 1e-9, 1e-9, 1e-6 | Latency by construction |
| `correlation_coefficient_abs`, `phase_residual_exact_rad`, `closed_form_metric_abs`, `broadband_secondary_ratio_max` | 1e-12, 1e-9, 1e-9, 0.25 | Latency diagnostics |
| `condition_number_abs`, `band_edge_fraction_abs`, `peak_interpolation_bins` | 1e-3, 1e-12, 0.25 | Fit conditioning, band-edge fractions, peak interpolation |
| `statistical_k_sigma`, `estimate_leakage_factor`, `estimate_rel_floor` | 5, 10, 1e-9 | Statistical bounds (k standard deviations) and the excluded-order estimate |
| `zero_power_abs`, `edge_rounding_ulps`, `numerical_contamination_max` | 1e-24 FS², 4, 1e-12 | LAB-FFT-008 and LAB-THD-008 (new in 1.0.0) |

`tests/analytic/test_measurement_config.py` checks that every key is used by a lab case and that no numeric literal tolerance remains in `cases.py`.

## Version 2.0.0 (M2.1)

File `measurement-config-2.0.0.json`, SHA-256 `b7d6184b223ce015fc95d062e39f4579a0c3d7b2e2816ff553e46a4c6a1d7a8d`, config_id `dsp-lab-m2`.

**Compatibility.** Every 1.0.0 setting is present with an identical value. `test_config_2_0_0_is_a_strict_superset_of_1_0_0` enforces this. In CI, every M1 lab case is re-run under 1.0.0 and compared check by check with the default run (`config-1.0.0-vs-default.json` in each platform's evidence). Locally that comparison covers 65 cases and 190 measured values, with no changed tolerance, expected value or verdict and a maximum measured difference of 0.0. Version 1.0.0 still loads. Under it the M2.1 cases are ERROR `CONFIG_INVALID` (missing settings), so M1 results are reproduced with `--config 1.0.0 validate-lab --select <M1 case IDs>`.

**Why a major version.** It adds keys that the M2.1 analyzers require. The loader now checks required keys by major version (`config.REQUIRED_FROM_MAJOR`): 1.x files are validated against the keys they were released with, and 2.x files must also carry the transfer settings, with range checks.

**New settings** (all provisional engineering judgement; to be derived from an uncertainty budget in M2.10):

| Setting | Value | Category | Meaning |
|---|---|---|---|
| `measurement_validity.transfer.excitation_threshold_db` | −60 | validity | Bins with stimulus power below this, re the strongest bin, are not excited: no H |
| `…transfer.response_null_db` | −120 | validity | Below this, re max\|H\|, phase and group delay are masked |
| `…transfer.min_valid_bins` | 16 | validity | Fewer valid bins → ERROR `INSUFFICIENT_EXCITATION` |
| `…transfer.min_snr_db` | 20 | validity | With a noise-only capture: per-bin SNR mask |
| `…transfer.min_coherence` | 0.5 | validity | Welch H1/H2: coherence mask (validity indicator only) |
| `…transfer.max_period_deviation_db` | −40 | validity | Periodic mode: period-to-period deviation above this → ERROR `NON_STATIONARY` |
| `…transfer.capture_tail_max_db` | −100 | validity | Tail RMS re capture peak (no noise reference) above this → ERROR `CAPTURE_TRUNCATED` |
| `…transfer.tail_above_noise_max_db` | 6 | validity | With a noise reference: tail RMS may exceed the noise RMS by at most this |
| `…transfer.max_acausal_energy_ratio` | 1e-6 | validity | Sweep negative-time energy (beyond the guard) above this → `level_dependent` |
| `…transfer.max_level_deviation` | 0.01 | validity | Level test: max\|H_a − H_b\|/max\|H_a\| above this → `level_dependent` |
| `…transfer.max_repeat_deviation` | 0.01 | validity | Repeat test above this → `time_varying` |
| `…transfer.max_phase_step_rad` | π/2 | validity | A larger step between adjacent bins is unresolved: unwrapping is split there |
| `method_defaults.transfer.group_delay_method` | `phase-difference` | method | `ir-ramp` is exact but needs a fully valid spectrum |
| `…transfer.regularization_beta` | 1e-10 | method | Tikhonov β (relative to max\|X\|²) for deconvolution |
| `…transfer.tail_fraction` | 0.05 | method | Fraction of the capture used for the truncation and IR-tail diagnostics |
| `…transfer.acausal_guard_ms` | 10 | method | Excludes regularisation-kernel pre-ringing near t = 0 from the acausal-energy test |
| `…transfer.warmup_periods` | 1 | method | Periodic mode: periods discarded before analysis |
| `…transfer.welch_segment`, `…welch_overlap` | 4096, 0.5 | method | Welch H1/H2 segment length and overlap (periodic Hann window) |
| `analyzer_tolerances.values.tf_*`, `gd_ir_ramp_samples`, `ir_abs`, `h1h2_median_bias_rel`, `coherence_noise_max` | see `MEASUREMENT_MATHEMATICS.md` "M2.1 tolerances" | analyzer tolerance | LAB-TF lab cases |
| `product_acceptance.profiles.embedded` | status only | product acceptance | The sixth OWNER-005 profile (embedded DSP); no targets |
| `product_acceptance.profile_names`, `profiles_note`, `intentional_characteristics` | text | product acceptance | OWNER-005: intentional distortion, noise, quantisation and aliasing are not penalised by non-transparent profiles |

Unchanged from 1.0.0: `regression_comparison` (no baselines exist), `platform_numerical`, and every M1 value. Report schema `dsp-lab.report/2` is unchanged. The `transfer` command emits an `analyse`-type report, with array artifacts listed in `measurements.artifacts`.

**Default version — decided.** On `development/m2-advanced` the default was moved to 2.0.0 so that `validate-lab` runs the M1 and M2.1 cases together. This departed from step 5 below until the product owner approved it as the M2 development default on 2026-11-30 (OWNER-015, decision D1). The approval is recorded in `approvals.json`.

## Version 3.0.0 (M2.1 corrective actions)

File `measurement-config-3.0.0.json`, SHA-256 `4d73289714cd22e62bfa89199d944d91afbf4a509e7dc66020042d91f5e5f0cd`, config_id `dsp-lab-m2`. Created for the corrective actions of the M2.1 independent review (2026-11-30, LAB-M2-001…010). Configurations 1.0.0 and 2.0.0 are unchanged (files, hashes, `approvals.json` entries OWNER-004 and OWNER-015/016).

**Compatibility.** Every 2.0.0 setting (and so every 1.0.0 setting) is present with an identical value; no analyzer tolerance, validity threshold or method default was changed or relaxed (`test_config_3_0_0_is_a_strict_superset_of_2_0_0`). The only additions are the seven settings below. In CI every M1 case is still re-run under 1.0.0 and compared check by check with the default run.

**Why a major version.** Transfer method revision 2 requires the new keys (`config.REQUIRED_FROM_MAJOR[3]`). Under 2.0.0 the transfer analyses stop with ERROR `CONFIG_INVALID` naming the missing setting, rather than running with hidden defaults (`test_transfer_methods_need_configuration_3_0_0`). Results computed under 2.0.0 by revision 1 reproduce at commit `eec62d4`.

**New settings** (provisional engineering judgement, like the 2.0.0 transfer settings under OWNER-016; to be derived from the M2.10 uncertainty budget):

| Setting | Value | Finding | Meaning and justification |
|---|---|---|---|
| `measurement_validity.transfer.capture_tail_peak_max_db` | −100 | LAB-M2-007 | Tail peak re capture peak above this → `CAPTURE_TRUNCATED`. Same level as the existing RMS limit, applied to the peak, so an isolated late arrival is no longer diluted by the tail length |
| `…transfer.tail_peak_above_noise_max_db` | 6 | LAB-M2-007 | With a noise capture: tail peak may exceed the noise capture's peak over the same final window by at most this (same margin as the existing RMS rule) |
| `…transfer.max_stimulus_period_deviation` | 1e-6 | LAB-M2-004 | Periodic stream: max\|x_p − x_0\| / max\|x\| over periods. A float32 WAV of a periodic float64 signal repeats exactly; 1e-6 is ~10× float32 resolution (6e-8) and far below a 1-sample shift or a 0.1 dB level step |
| `…transfer.min_level_difference_db` | 6 | LAB-M2-005 | A level test needs \|20 log10 g\| ≥ 6 dB: below that the test cannot separate level dependence from the repeat variation it is compared with |
| `…transfer.max_stimulus_shape_deviation` | 1e-4 | LAB-M2-005 | Level stimuli must be scaled copies: residual ‖x_b − g x_a‖/‖g x_a‖. float32 quantisation of a scaled copy gives ~1e-7; a different stimulus gives O(1) |
| `…transfer.min_common_coverage` | 0.9 | LAB-M2-005 | Fraction of the primary estimate's valid bins that must also be valid in the evidence estimate before a deviation is judged |
| `method_defaults.transfer.tail_window_samples` | 256 | LAB-M2-007 | Short-window RMS in the tail: 5.3 ms at 48 kHz, the scale of a discrete early reflection or a short burst |

**Default version — decided (D7).** On `development/m2-advanced` the default was moved to 3.0.0 because the corrected transfer methods cannot run under 2.0.0. This departed from step 5 below until the product owner approved 3.0.0 as the M2 development default on 2026-11-30 (OWNER-021, decision D7), with the seven new settings accepted provisionally pending formal measurement uncertainty analysis. The approval is recorded in `approvals.json`. 3.0.0 has since been succeeded as default by 4.0.0 (OWNER-023); its approval stands.

## Version 4.0.0 (M2.1 engineering decisions E2, E3)

File `measurement-config-4.0.0.json`, SHA-256 `1ea98024dc38fa6ed616c56aab37a9bcbfde9d111ce602ee92fd20d6afffdb14` (canonical JSON), config_id `dsp-lab-m2`. **Default on `development/m2-advanced`, authorised by the product owner subject to successful validation (OWNER-023)**; recorded in `approvals.json`. Configurations 1.0.0, 2.0.0 and 3.0.0 are unchanged (files, hashes, approvals OWNER-004, OWNER-015/016, OWNER-021).

**Compatibility.** Every 3.0.0 setting is present with an identical value (`test_config_4_0_0_is_a_strict_superset_of_3_0_0`); no existing tolerance or threshold changed. All 296 measured values of the 65 M1 cases are identical under 1.0.0 and 4.0.0 and identical to those of `eec62d4`.

**Why a major version.** Both new keys are required (`config.REQUIRED_FROM_MAJOR[4]`): the analyzer reads the qualification limit, and the lab cases read the accuracy requirement. Under 3.0.0 the qualification would stop with `CONFIG_INVALID` instead of using a hidden default.

**New settings** (both provisional engineering values pending formal measurement uncertainty analysis; derivations in `MEASUREMENT_MATHEMATICS.md` "Engineering decisions E1–E3"):

| Setting | Value | Category | Meaning and justification |
|---|---|---|---|
| `measurement_validity.transfer.max_ir_ramp_wrap_sensitivity_samples` | 1e-6 samples | measurement validity | **Qualification criterion (E3), not an error bound.** An IR-ramp group-delay bin from periodic or Welch data is reported only when its wrap bound w_k = N·‖h(\|t\| > N/4)‖₁/\|H_k\| — an exact upper bound on how much the value changes when the samples the data cannot place are moved by one period — is at most this. Equal by design to the accuracy claimed for the IR ramp (`gd_ir_ramp_samples`): a value that may change by more than its claimed accuracy cannot be shown to meet the claim. Unqualified bins carry no value; raw values are kept |
| `analyzer_tolerances.values.gd_absolute_numerical_accuracy_samples` | 1e-6 samples | analyzer tolerance | **Numerical accuracy requirement for absolute group-delay claims in the lab cases (E2).** A fixed number of samples, so a finer DFT grid cannot loosen it (the derived implementation bound `tf_phase_rad / dw` grows with N and is kept only for the implementation check). Predicted rounding ≤ 7.4e-10 samples at N = 2^20; worst measured 2.2e-11. Not a measurement accuracy: no total accuracy is claimed |

Both values are tested one ulp below, at and one ulp above (`tests/negative/test_e2_e3_thresholds.py`).

## Version 5.0.0 (M2.2 candidate — not the default)

File `measurement-config-5.0.0.json`, SHA-256 `199dcff0b42fc6e561c65090a0aee332a75b24509ccf8dc990df435ebe8c41f4` (canonical JSON), config_id `dsp-lab-m2`. **Candidate**: development authorised on 2026-12-01 as a strict superset of 4.0.0 (M2.2 authorisation §7). It is **not the default**; 4.0.0 stays the default until the owner approves the final values. Every LAB-SP case pins 5.0.0 explicitly (`CaseSpec.config`; the version and hash are recorded in the case's measurements and notes, schema 2 unchanged). Configurations 1.0.0–4.0.0 are unchanged (files, hashes, approvals).

**Compatibility.** Every 4.0.0 setting is present with an identical value (`tests/negative/test_secondary_paths.py::test_candidate_is_a_strict_superset_and_not_the_default`); no existing tolerance or threshold changed. Every M1 and M2.1 case gives identical checks and identical measured values under 5.0.0 and under the default (CI step "M1 and M2.1 cases identical under candidate configuration 5.0.0"; locally 884 checks and 599 numeric measurements, maximum difference 0.0). Under 4.0.0 the secondary-path analysis refuses with `CONFIG_INVALID` instead of using hidden defaults (LAB-SP-N02).

**Why a major version.** The new keys are required (`config.REQUIRED_FROM_MAJOR[5]`, with range checks).

**New validity thresholds** (`measurement_validity.secondary_paths`; proposed engineering values, owner approval of the final values required; derivations in `MEASUREMENT_MATHEMATICS.md` "M2.2"):

| Setting | Value | Meaning and justification |
|---|---|---|
| `false_alarm_probability` | 0.01 | Target probability of at least one false secondary arrival per analysed echo-free response under Gaussian noise. Sets z = Φ⁻¹(1 − P_FA/(2M)) by the union bound over the M searched samples (z ≈ 4.4–4.9 for M = 4096–10240). The **false-positive target** proposed for owner approval: ≤ 1 % of echo-free responses |
| `noise_scale_upper_k` | 3.0 | The noise level is raised by 3 standard errors of its own estimate (effective number of independent observations), so a short or coloured reference cannot lower the threshold by its estimation error |
| `kernel_model_margin_db` | −40 dB | The arrival model a·κ_d is trusted to −40 dB of the kernel envelope (shift envelope for fractional arrivals). A priori: fractional-delay model and float64 kernel synthesis are exact to far better than −40 dB; the margin absorbs mild device dispersion. **No fixture or statistic currently requires it** (disabling it leaves all LAB-SP cases passing; completion report, limitations) |
| `numerical_floor_rel` | 1e-10 | Numerical floor relative to the main arrival's kernel peak (float64 reconstruction rounding ~1e-13 with margin) |
| `ringing_regrowth_margin_db` | 6 dB | A peak that exceeds each of the preceding three ringing peaks by more than this is regrowth (an overlapping arrival or a multi-mode response: ambiguous). 6 dB = a factor 2 in amplitude, beyond the sampling ripple of a decaying oscillation (< 0.02 dB at 1 kHz) and the noise at the trust floor |
| `ringing_continuation_margin_db` | 6 dB | Content within 6 dB above the edge or extrapolated decay limit of the main-path ringing is ambiguous, not an arrival |
| `min_arrival_shape_similarity` | 0.8 | Isolated cluster must have the shape of one arrival through the kernel (similarity ∈ [0, 1]); a genuine arrival at the threshold falls below 0.8 with probability ≈ 0.6 % (χ²₂ argument); the all-pass dispersion residual that exposed F-M2.2-1 scores 0.56–0.72 |
| `min_quiet_fraction` | 0.05 | Periodic data: a quiet interval of at least 5 % of the period is required, otherwise circular time aliasing is suspected and trust removed |

**New method defaults** (`method_defaults.secondary_paths`): `max_components` 64, `cluster_gap_samples` 1, `declared_path_tolerance_samples` 2.0, `max_noise_passes` 4.

**New analyzer tolerances** (lab self-validation only): `arrival_delay_numerical_samples` 1e-6 samples (fit converges to ~1e-13), `arrival_amplitude_numerical_rel` 1e-9 (as `tf_complex_rel`), `ringing_energy_rel` 1e-6, `ringing_decay_rel` 1e-3 (sampled-peak bias < 0.019 dB over ≥ 40 dB of decay), `detection_test_alpha` 1e-3 (binomial bounds of the statistical lab cases and of the pre-registered criteria). Justifications are attached to every check (`cases_m2_2.J_*`).

**Values changed during development (all before the freeze, none of 1.0.0–4.0.0):** `min_arrival_shape_fraction` 0.5 was replaced by `min_arrival_shape_similarity` 0.8 when calibration exposed that the old statistic could exceed 1 (F-M2.2-1). The thresholds were frozen after the final calibration run, before the held-out set was evaluated (`results/m2.2/statistics/FROZEN_THRESHOLDS.json`).

**Effect on earlier methods.** None: no M1 or M2.1 analyzer reads the new keys, and the equivalence above is checked on every CI platform.

## Version 6.0.0 (M2.2 corrective-action candidate — not the default, not approved, not promoted)

SHA-256 (canonical JSON) `8daa3a178dce5c50c966163542886045be7d21de6027ebc651837764e086cbd2`. Review document 11, decision D-M2.2-2 (F-M2.2-5).

**Relation to 5.0.0.** 6.0.0 is a strict superset of 5.0.0: every 5.0.0 value is unchanged, and 1.0.0–5.0.0 are byte-for-byte unchanged (`tests/analytic/test_measurement_config.py` checks both). It adds exactly one setting:

| Setting | Value | Meaning |
|---|---|---|
| `method_defaults.secondary_paths.kernel_model_term` | `measured_mismatch` | Selects the model-accuracy term of `impulse.secondary-paths` revision 2: the per-arrival model mismatch measured from the residual (`docs/MEASUREMENT_MATHEMATICS.md`, "Revision 2"). The alternative, `fixed_margin`, is the revision-1 rule. It also applies when a configuration has no such key, so 5.0.0 reproduces revision 1 exactly. |

`measurement_validity.secondary_paths.kernel_model_margin_db` (−40 dB) remains in the file, because it is required from major version 5. It is **not used** under `measured_mismatch`, and reports say so (`thresholds.kernel_model_margin_db_unused`).

**Status.** 6.0.0 is a candidate only: it is not approved, not the default (the default remains 4.0.0), and not promoted. Its freeze for the cycle-2 held-out validation is recorded in `results/m2.2/cycle2/FROZEN.json`.

## Version 7.0.0 (M2.2 corrective cycle 3 candidate — not the default, not approved, not promoted)

SHA-256 (canonical JSON) `c0db2209bba1ad3f3a6518cfc87594f0fdb0b39d503330378bcf1edd9ea26016`. Review document 12, §§5, 6, 9 and 12.

**Relation to 6.0.0.** 7.0.0 is a strict superset of 6.0.0: every 6.0.0 value is unchanged, and 1.0.0–6.0.0 are byte-for-byte unchanged (`test_configuration_7_0_0_is_6_0_0_plus_the_revision_3_selections`, `RELEASED` hashes). It adds exactly three method settings, each selecting a behaviour of `impulse.secondary-paths` revision 3. Every configuration without a key keeps the earlier behaviour, so 5.0.0 and 6.0.0 reproduce revisions 1 and 2 bitwise (`results/m2.2/cycle3/equivalence/`). `config.REQUIRED_FROM_MAJOR[7]` requires and validates the three keys from major version 7 on.

| Setting | Previous behaviour (no key; 5.0.0, 6.0.0) | 7.0.0 value | Mathematical basis and evidence |
|---|---|---|---|
| `method_defaults.secondary_paths.arrival_fit_weighting` | `uniform` | `noise_weighted` | The reported amplitudes and delays of the converged arrivals are re-estimated by frequency-domain generalised least squares with weights q_k = 1/(\|G_k\|² P_k) (deconvolution) or 1/P_k (direct), P_k the smoothed noise-reference spectrum. Detection, thresholds and classification stay on the uniform fit. Basis: the full-Fisher Cramér–Rao bound (`results/m2.2/cycle3/crb_verification.json`: an independent weighted estimator attains it, sd/bound 0.94–1.10, while unweighted reconstruction-domain least squares gives 1.06–2.26). Falls back to the uniform fit, with the reason recorded, when the noise power is unusable. LOC-1 finding of cycle 2. |
| `method_defaults.secondary_paths.paired_response_rule` | `reported_pairs` | `symmetric_mirror` | An isolated secondary arrival whose mirror position about the main arrival holds a significant fitted arrival (\|a_m\|/se_m > Φ⁻¹(1 − P_FA)) of equal magnitude within z√(se² + se_m²) is classified ambiguous (symmetric response or a genuine pre/post-echo pair; never dropped). Paired-echo theory (Wheeler 1939). Evidence: the 8 cycle-2 held-out FIR/resampler false positives (LIM-84) each had such a mirror. |
| `method_defaults.secondary_paths.pruned_arrival_reentry` | `allowed` | `excluded_on_repeat` | An arrival pruned a second time within the resolution lobe of an earlier pruned arrival excludes that lobe from the further search; an iteration-limit stop is reported as such. A convergence safeguard (review document 12 §5) and a bounded candidate search (§9): the high-Q worst case cycled 248 times. Development data (1797 inspected captures): no trusted outcome changed. |

**Compatibility.** No validity threshold, analyzer tolerance or other method default is added or changed (`analyzer_tolerances` identical to 6.0.0). Results of 6.0.0 are reproduced by the same code (selections absent from 6.0.0).

**Limitations.** See `docs/LIMITATIONS_REGISTER.md`, "Added by M2.2 corrective cycle 3".

**Status.** 7.0.0 is a candidate only: not approved, not the default (the default remains 4.0.0), and not promoted. Its freeze for the cycle-3 held-out validation is recorded in `results/m2.2/cycle3/FROZEN.json` (when created). Approval and promotion are owner decisions.

**Targeted closure (review document 13).** 7.0.0 is unchanged: same file, same SHA-256 `c0db2209…6026`, still a candidate and not the default.

The scope restrictions of the accepted limitations are enforced **outside** the configuration, by the orchestration-layer measurement gate (`src/dsp_lab/runner/measurement_gate.py`, gate revision 1). The gate constants are listed below. They are not measurement settings and do not change any result.

| Constant | Value | Basis |
|---|---|---|
| `MIN_VALIDATED_UPPER_HZ` | 2500 Hz | lowest upper sweep frequency of the validated multi-arrival and false-positive populations; F-M2.2-C1 (LIM-95) |
| `SENSITIVITY_RESTRICTION_DB` | 20 dB | threshold over noise threshold at which a negative result is withheld (LIM-86) |
| `PAIR_SEPARATION_SAMPLES`, `PAIR_CANCELLATION` | 1 sample, 0.5 | ill-conditioned pair (LIM-93) |

The provisional runtime budgets are in `docs/governance/RUNTIME_POLICY.md`. Moving any of these constants into a measurement configuration would need a new configuration version and owner approval.

## Using a configuration

```bash
dsp-lab config list                    # released versions, hashes, status (* = default)
dsp-lab --config 1.0.0 config show     # all settings of a version as JSON
dsp-lab config verify                  # every released version against its recorded hash (exit 2 on mismatch)
dsp-lab --config 1.0.0 validate-lab --out-dir out/
dsp-lab --config path/to/candidate.json analyse tone.wav     # an unreleased candidate file
```

`--config` takes a released version or a file path. A file is identified in reports as `file:<name>` together with its own version and hash. Threshold options act as recorded overrides of the active configuration: `latency --max-phase-residual`, `--max-secondary-ratio`, and `analyse --max-harmonic`, `--weighting`. Out-of-range overrides are `BAD_THRESHOLD` errors.

## What every report records

Report schema `dsp-lab.report/2` adds a required `measurement_config` object:

- `config_id`, `version`, `status`;
- `sha256` (canonical JSON) and `source` (`builtin:<file>` or `file:<name>`);
- `overrides` (setting and value);
- `settings` (all six sections, without the prose).

Each tolerance also records its `category` and `config_key`. The reproduction command pins `--config X.Y.Z` explicitly, so it stays valid after the default moves on. The HTML report shows the configuration identity, hash, overrides and a collapsible list of all settings. The limitations text is generated from the active configuration, so its thresholds always match the run.

Schema version 1 is preserved unchanged in `schemas/archive/dsp-lab-report-1.schema.json`. `dsp-lab report` still renders version 1 reports (the committed CI evidence of 614ab90 and earlier). A test validates those reports against the archived schema.

## Changing a configuration

Released configurations are immutable. To change any value:

1. Copy the latest file to `measurement-config-<new version>.json`. Use a patch version for documentation-only status changes, a minor version for changed values within the same semantics, and a major version for new or removed keys or changed meaning. Edit the values and the `description`.
2. Compute the hash: `python -c "import json,sys; from dsp_lab.config import canonical_sha256; print(canonical_sha256(json.load(open(sys.argv[1]))))" src/dsp_lab/configs/measurement-config-<v>.json`.
3. Append an entry to `index.json` (version, file, sha256, status, summary). Never edit or delete an existing entry's file or hash. Status metadata may change, for example on owner approval.
4. Add the new version and hash to `RELEASED` in `tests/analytic/test_measurement_config.py`, keeping the old ones.
5. Change `default` in `index.json` only with owner approval, and record the change in `docs/CHANGELOG.md` together with the evidence that motivated it.
6. Run the full suite and `dsp-lab config verify`.

Loading a released version whose content no longer matches its recorded hash fails with `CONFIG_INVALID` ("released configurations are immutable"). A valid configuration cannot disable a validity check: an infinite condition limit, an observation factor below 1, or a secondary ratio outside (0, 1] is rejected at load time.
