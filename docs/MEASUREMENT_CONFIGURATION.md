# Measurement configuration (LAB-M1-012)

Every number that decides a DSP-Lab result lives in one **versioned measurement configuration**. This document describes the format, the six sections, every setting of version 1.0.0, how a report records the configuration, and how a configuration may change.

Status: version **1.0.0**, provisional. The values were accepted as provisional engineering defaults in the M1 acceptance response (2026-11-30). They are not industry standards, and the product owner has not approved them.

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
