# M2.1 independent verification package (retrospective)

| | |
|---|---|
| Requested by | "DSP-LAB — M2.1 Final Engineering Verification and Acceptance Checkpoint" (review document 9, archived as `docs/governance/reviews/2026-12-01_9_M2_1_FINAL_VERIFICATION_CHECKPOINT.txt`, `ca3de480…7aa`) |
| Standing | **Supplementary documentation.** The owner confirmed review 7 (document 8: M2.1 formally accepted, M2.2 authorised) as authoritative and directed this package to be produced retrospectively against the frozen M2.1 baseline (document 10; register rows 8 and 9). It does not reopen the M2.1 acceptance, and it does not certify anything: every status below is *Evidence submitted* / *Awaiting independent verification* unless stated otherwise |
| Acceptance candidate | **`7349a3cfeae556eaab136eb15af413d25dab8e02`** (implementation, tree identical to the immutable baseline DSP-LAB-M2.1-BASELINE, `docs/governance/baselines/M2_1_BASELINE.md`); report `7e20703`; CI run 46544972242, evidence `cf27cfc`; configuration 4.0.0 (`1ea98024…db14`) |
| How evidence was produced | Every matrix below ran **the baseline code**: a detached worktree of `7349a3c` on `PYTHONPATH`. The scripts that drive the code live on the current branch (`scripts/review/m2_1_*.py`, `comparator_m2_1.py`, `repo_governance.py`); they import the analyzer, they do not copy it. Machine-readable results: `results/m2.1/verification/` |
| Local environment | linux-x86_64, CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1 (CI: CPython 3.13.17, the reference) |

## 1. Acceptance candidate and subsequent changes (§3)

- The current branch head is `development/m2-advanced`, **after** this package's commit; `main` is unchanged at `0195b44`.
- **Subsequent changes exist.** 13 commits follow `7349a3c` up to `a28c497` (`inventory.json` → `commits_after_baseline`):
  - **Evidence or documentation only:**
    - `cf27cfc` — CI evidence;
    - `7e20703` — the final corrective-action report;
    - `dbfd977` — M2.1 acceptance archive and baseline; tests and scripts, no source.
  - **Tests and scripts only:** `4999d69` (LAB-M2-015, baseline evidence check).
  - **M2.2 development (authorised by document 8), touching source:**
    - `4ae5dcd`, `bcbada3`, `1bd7993` — analyzer, configuration 5.0.0, LAB-SP fixtures;
    - `ece4cb7` — configuration index metadata.
  - **M2.2 freeze and evidence:** `3186c76`, `dd039f7`, `8eab3f4`, `9373c55`, `a28c497`.
- **None of the M2.2 commits changes an M2.1 analyzer.**
  - Method revisions at `7349a3c` and at HEAD are identical for every M1 and M2.1 method: `transfer.h-estimate` 4, `impulse.response` 3, `transfer.linearity-assessment` 2, the M1 methods 1. `impulse.secondary-paths` 1 is new.
  - CI shows every one of the 884 baseline checks and 599 measured values identical between `7349a3c` and the current code on the same runner, on all three platforms (run 46629162522).
- **Final corrective range** `420ac01..7349a3c` has 5 commits. Two touch source:
  - `7fb3793`: corrections, fixtures, tests;
  - `7349a3c`: LAB-TF-040 checks made rounding-independent; tests and fixtures only.

  The other three are evidence or documentation, including the failed macOS run 46544081348 at `7fb3793` (evidence `a55c354`, preserved).
- **File inventory of `7349a3c`** (`inventory.json` → `file_inventory_baseline`, with blob ids):

  | Category | Files |
  |---|---|
  | Production source | 26 |
  | Reference implementations (`src/dsp_lab/reference/`) | 3 |
  | Stimulus generators / mock processors | 4 |
  | Lab-case fixture modules | 3 |
  | Configuration | 6 |
  | Tests | 28 |
  | CI workflows | 3 |
  | Scripts | 22 |
  | Schemas | 2 |
  | Build and metadata | 9 |
  | Documentation | 39 |
  | Generated evidence | 564 |

  The 636-file evidence manifest of the baseline is the authoritative list (`docs/governance/baselines/M2_1_BASELINE_MANIFEST.json`).
- **Measurement methods at `7349a3c`:**
  - `transfer.h-estimate` r4;
  - `impulse.response` r3;
  - `transfer.linearity-assessment` r2;
  - `frequency.weighted-vp-sine-fit`, `distortion.harmonic-ls`, `fundamental.harmonic-comb`, `latency.xcorr-phase-slope`, `levels`, `spectrum` and `integrity`, all r1.

## 2. Dispositions (classification and status per §17)

| Item | Classification | Status | Evidence |
|---|---|---|---|
| LAB-M2-011 phase-difference group delay | Confirmed defect (in `420ac01`), corrected | Implemented; evidence submitted; awaiting independent verification | §3 |
| LAB-M2-012 periodic stationarity | Confirmed defect (in `420ac01`), corrected | Implemented; evidence submitted; awaiting independent verification | §4 |
| LAB-M2-013 impulse-response peak validity (M2.1 part) | Confirmed defect (in `420ac01`), corrected | Implemented; evidence submitted; awaiting independent verification | §5 |
| LAB-M2-014 zero-valued arguments | Confirmed defect (in `420ac01`), corrected | Implemented; evidence submitted; awaiting independent verification | §6 |
| LIM-64 boundary rounding | Intentional characteristic (documented) | Evidence submitted | §7 |
| **New V-1:** non-strict periodic estimate whose bins are all non-stationary reports `INSUFFICIENT_EXCITATION` | **Confirmed defect** (diagnostic) | Found by this package; **not corrected** (would change M2.1 behaviour; needs authorisation) | §4 |
| **New V-2:** comparator does not cross-check `environment.json` method revisions against the report | Potential risk (low) | Found by this package; not corrected | §9 |
| **New V-3:** direct-impulse peak of a noise-only response is reported as present with no trust indication | Potential risk (documented M2.1 scope; binding M2.2 requirement R13-5) | Evidence submitted | §5 |
| V-4: silent capture reports metric `ir_peak_time_absolute: true` next to an absent peak | Optional improvement | Evidence submitted | §5 |

## 3. LAB-M2-011 — group delay (`results/m2.1/verification/matrices_7349a3c.json` → `LAB-M2-011`)

**Source.** In `src/dsp_lab/analysis/transfer.py`:
- `phase_steps(H)`: d_j = angle(H_{j+1} H_j*);
- `group_delay_phase_difference(H, valid, n_fft, max_step)`;
- `unwrap_segments`;
- `TransferEstimate.delay_ambiguity` and `.group_delay`.

**Mathematics.** τ(ω) = −dφ/dω. The estimator is τ_k = −(d_{k−1} + d_k)/(2Δω), with Δω = 2π/N. It applies only where both adjacent principal steps satisfy |d| ≤ max_step < π.

Each accepted principal step then equals the true step of any response whose true steps lie in [−max_step, max_step]. Their sum is never wrapped again. The representative range is |τ| ≤ max_step·N/(2π) (N/4 at the default π/2).

Revision 3 used angle(H_{k+1} H_{k−1}*), which wraps when two accepted steps add to more than π. That is the original counterexample.

**Independent references.** These are written in the verification script from closed forms; nothing is copied from the analyzer.

| Fixture | Reference |
|---|---|
| Pure (integer and fractional) delay | H = e^{−jωD}; τ = D modulo N, taken in (−N/2, N/2] |
| First-order all-pass | φ(ω) = −ω + 2 atan2(a sin ω, 1 + a cos ω). The exact central difference of φ is the reference; the closed form τ = (1 − a²)/(1 + 2a cos ω + a²) is compared within the discretisation bound (Δω²/6)·max\|τ''\| |
| Two-path comb e^{−jω40}(1 + e^{−jωM}) | τ = 40 + M/2, sign flips at the nulls |

**Results.**

| Test | Result |
|---|---|
| Pure delays: 4 FFT sizes (1024, 4096, odd 4097, 16384) × 4 step settings (0.5, π/2, 2.4, 3.0) × 18 delays (0, ±1, ±37, ±100.37 fractional, ±N/4, ±(r−1), ±(r+1), r(1 ± 1e-9), ±(N−10) modulo cases, N/2 − 3) = **288 cases** | **0** accepted values outside the 1e-6-sample requirement; **0** wrong signs; largest error **1.09e-8** samples (N = 16384, step 0.5, D = N − 10 ≡ −10). Every case strictly inside the range: every interior bin accepted. Every case strictly outside: no bin accepted. Exactly at the boundary, the accepted count depends on rounding (§7) and every accepted value is correct |
| Agreement with the derivative of the reported unwrapped phase | Max difference **1.4e-12** samples. No bin has a group-delay value without an unwrapped-phase derivative |
| Nonlinear phase (all-pass a = 0.3, −0.6, 0.9; N = 1024, 4096) | Estimator = exact central difference of the analytic phase within 2.9e-12. Deviation from the closed-form τ ≤ the discretisation bound in every case (a = 0.9, N = 1024: 0.02099 ≤ 0.02146) |
| Invalid bins (random 20 %), two separated valid bands, sparse (every 3rd bin) | No accepted bin has an invalid neighbour. Sparse: no bin accepted (no three consecutive valid bins), as required. Values correct to 5.7e-11 |
| Response nulls and sign flips (comb, M = 16 and 100) | No accepted bin spans a sign flip; values correct to 2e-11 |
| Explicit π phase jump at bin 1000 | Bins 999 and 1000 are not reported; all others correct |
| Full measurement path (periodic estimate, N = 4096) | **Review counterexample D = 1536, max step 2.4: 2047 bins, all 1536** (error 6.8e-13), representative range ±1564.56, `absolute: false`, modulus 4096. Same delay at the default π/2: 0 bins (outside ±1024, no value presented). D = 0, ±37, ±1023: every bin, correct. D = ±1025: no bin. D = +1024: 2047; D = −1024: 2045 (boundary, §7). Odd period 4095, D = 100: 2046 bins correct, range ±1023.75. Sparse excitation (bins 100–300): 199 bins, correct |

**Acceptance requirements of §4.**
- No incorrect sign: met, 0 in 288 + 17 path cases.
- No silent wrapping: met, values outside the range are absent.
- No values outside the declared region: met.
- Derivative agreement: met.
- Configuration-dependent limits reported: met, with the range following max_step.
- Boundary rounding documented: LIM-64 and §7.

**Tests not performed:** cross-spectral (Welch) path estimates with this matrix, and N > 16384.

## 4. LAB-M2-012 — periodic stationarity (`matrices_7349a3c.json` → `LAB-M2-012`)

**Source.** `estimate_periodic` in `transfer.py`. The global state is `nonzero_mean`, `zero_mean_with_variation` (deviation +∞, `NON_STATIONARY` under strict) or `silent` (not assessable). Per bin, a bin is non-stationary (+∞) when its mean is zero but it varies, and silent when it is zero without variation.

**Independent reference.** The period mean and deviations are recomputed in the script from their definitions.

| Fixture (2048-sample periods) | Reference state | Baseline state | Strict | Notes |
|---|---|---|---|---|
| Identical periods | nonzero_mean | nonzero_mean, −∞ dB | accepted | per-bin: 0 non-stationary |
| Alternating sign, 4 analysed periods (even) | zero_mean_with_variation | — | **NON_STATIONARY** | non-strict: see V-1 |
| Alternating sign, 5 analysed (odd) | nonzero_mean | — | NON_STATIONARY | |
| Silent | silent | silent | accepted, **no valid bins** (1025 silent bins); never a valid stationarity verdict from a zero denominator | |
| Near-silent (1e-12 × identical) | nonzero_mean | nonzero_mean, −∞ dB | accepted | scale-invariant, as intended |
| Near-silent noise, small mean + large variation, amplitude modulation, phase modulation (0/1-sample shifts), random noise, intermittent, gain ramp | nonzero_mean | — | NON_STATIONARY | non-strict: V-1 |
| Stable 8-tap FIR | nonzero_mean | nonzero_mean, −∞ dB | accepted | |
| Frequency-dependent cancellation (low band steady, high band alternating) | nonzero_mean | nonzero_mean, +6.1 dB | NON_STATIONARY | **per bin: 825 bins non-stationary, the 200 low-band bins valid**: global and per-bin views agree |

Every case where both exist agrees with the reference state. **Insufficient excitation is not confused with non-stationarity in strict mode** (the default).

**V-1 (new confirmed defect, diagnostic only).**
- **What happens.** With `strict=False`, every fixture whose excited bins are all non-stationary fails with `INSUFFICIENT_EXCITATION`: "only 0 valid frequency bins (minimum 16); the stimulus does not excite the device adequately". The error details carry only `valid_bins` and `minimum`.
- **Why it matters.** The cause is time variance, not excitation: exactly the confusion §5 warns against. Strict mode (the CLI default) is correct.
- **Proposed correction** (not implemented; it changes M2.1 behaviour, so it needs owner authorisation and an M2.1 maintenance revision):
  - when valid bins fall below the minimum because of `NON_STATIONARY` or `LOW_SNR` reasons, report that cause (`NON_STATIONARY`) with the reason counts;
  - add a non-strict fixture.

## 5. LAB-M2-013 — impulse-response peaks (`matrices_7349a3c.json` → `LAB-M2-013`)

**Source.** In `src/dsp_lab/analysis/impulse.py`:
- `_peak(causal, fs)` returns an explicitly absent peak when no sample is non-zero and finite;
- `_peak_with_trust` gives the validated peak, the raw peak and the trust floors;
- the CLI metrics `ir_peak_*` come from `transfer_cmd`.

| Fixture | Direct capture: peak present / time | Consistency |
|---|---|---|
| Silent | **absent**, time `null` (with and without a noise reference) | No fabricated arrival |
| +1 at 0, −1 at 0 | present, 0 | Value equals the response sample; largest magnitude |
| Delay 37; ideal fractional 37.5 | 37; 37 (largest sample of the band-limited arrival) | Consistent |
| Two equal peaks 0.5 at 10 and 30 | 10 (first maximum) | Consistent; tie rule = first index |
| Noise only (rms 1e-3) | **present at 469** | **V-3** |
| 1e-300 at 5 | present, 5 | Genuine non-zero sample, not fabricated; no threshold added, as directed |
| 63-tap linear-phase FIR (pre-ringing) | 31 (centre tap) | Consistent |

**Deconvolution paths.**

| Path | Peak | Raw peak |
|---|---|---|
| Periodic full band, delay 37 | 37, value 1.0 | 37 |
| Periodic band-limited (bins 100–400) | 37 (0.294) | 37 |
| Periodic silent capture | absent | absent |
| Aperiodic sweep, β = 1e-10 | 37 (0.99998) | 37 |
| Aperiodic sweep, β = 1e-3 | 37 (0.414) | 37 |

Raw and validated peaks are kept separately.

**CLI against JSON.** For a silent and a delayed capture, `ir_peak_present` (false / true) equals the JSON `impulse_response.diagnostics.peak_present`. Missing values are `null` with value status `unavailable`.

**V-3 (potential risk).** A noise-only direct capture yields a present peak at a random time. With a noise reference supplied, the direct path carries no trust flag. This is the misleading indication §6 asks about. M2.1 deliberately adds no arbitrary threshold. The defensible solution is the M2.2 noise trust floor (binding requirement R13-5), which M2.2 implements for arrivals (`impulse.secondary-paths`). The M2.1 metric itself is unchanged and stays documented as an untrusted location.

**V-4 (optional improvement).** For an absent peak, `ir_peak_time_absolute` still reads `true` (it describes the time base, not a value).

## 6. LAB-M2-014 — arguments (`matrices_7349a3c.json` → `LAB-M2-014`)

**Source.** In `src/dsp_lab/runner/transfer_cmd.py`:
- `is_supplied(v)`: `v is not None and v is not False`;
- `check_supported`;
- the period validation in the CLI.

| Arguments | Expected | Baseline |
|---|---|---|
| `impulse --beta 0`, `--beta 0.0`; `cross-spectral --beta 0.0` | UNSUPPORTED_ARGUMENT | UNSUPPORTED_ARGUMENT (exit 2) |
| `aperiodic --beta 0`, `--beta 0.0` | Supplied and applied as 0 | supplied `beta: 0.0`, applied 0.0 |
| `aperiodic --beta -1` | Rejected | Rejected by the parser (exit 2) |
| `aperiodic --period 0`, `impulse --period 0` | UNSUPPORTED_ARGUMENT | UNSUPPORTED_ARGUMENT |
| `periodic --period 0`, `1`, `-5` | BAD_ARGUMENT | BAD_ARGUMENT ("must be an integer number of samples >= 2") |
| `periodic --period 2048` | Estimate | Estimate |
| `periodic` without `--period` | BAD_ARGUMENT | BAD_ARGUMENT ("--period is required") |
| `impulse --sweep-harmonics` (boolean supplied) | UNSUPPORTED_ARGUMENT | UNSUPPORTED_ARGUMENT |
| `impulse`, flag omitted (False = not supplied) | Estimate | Estimate; recorded `sweep_harmonics: false` |

No supplied argument is silently ignored.

## 7. LIM-64 — boundary investigation (`matrices_7349a3c.json` → `LIM-64`)

**Accepted current behaviour.** A phase step exactly at `max_phase_step_rad` is accepted or rejected by rounding.

To model platform rounding, the phase of every bin was perturbed by ±4 ulp of π, 20 times per delay (N = 4096, step π/2, r = 1024):

| D | Margin to the boundary (samples) | Accepted | Max acceptance flips |
|---|---|---|---|
| 0, 100, 512.5, 1000, 1023 | ≥ 1 | 2047 | **0** |
| 1023.999, 1023.999999 | 1e-3, 1e-6 | 2047 | **0** |
| ±1024 (exactly on the boundary) | 0 | 503 | **17–19** |
| 1024.000001, 1025 | < 0 | 0 | **0** |

Findings, item by item:
- **Determinism away from the boundary.** The mask is deterministic even 1e-6 samples inside the boundary. Only delays exactly on the boundary flip.
- **Downstream effect.** Accepted values are always correct (§3). A flip changes only the number and position of reported bins near the boundary. The reported valid ranges can shift by the affected bins.
- **Product decisions.** None in M2.1 uses group-delay bin counts. A future product criterion should not be defined on bin counts at a delay exactly on the boundary.
- **Optional improvement (not implemented, separate from the accepted behaviour):**
  - accept only steps with |d| ≤ max_step − g, where g is a few ulp of π;
  - this moves the decision away from exactly representable fixture values; it cannot remove rounding dependence for inputs within g of the new boundary;
  - it changes the measurement region by about g·N/(2π) samples (≈ 1e-12 at N = 4096) and would need a configuration change with approval.

## 8. Mutation evidence (`results/m2.1/verification/mutations_7349a3c.json`)

Each original defect was re-introduced into a copy of the baseline tree. The full pytest suite (721 tests) and the full `validate-lab` run were executed for every copy. A control copy without mutation records the failures caused by the copy itself: 47 tests that need `.git` or the committed CI evidence. Only failures beyond the control count.

| Re-introduced defect | Replaced in | pytest failures beyond control | Lab cases failing | Detected |
|---|---|---|---|---|
| LAB-M2-011 re-wrapped combined phase step (revision 3 behaviour) | `src/dsp_lab/analysis/transfer.py` | 8: `test_analytic_case_passes[LAB-TF-040]`, `test_full_validate_lab_passes_and_is_schema_valid`, `test_report_rerender_matches_exit_code`, `test_old_estimator_is_caught_by_the_boundary_fixture`, `test_review_counterexample_reproduced_and_corrected`, `test_values_immediately_around_a_configured_step_boundary[2.0]`, `test_values_immediately_around_a_configured_step_boundary[2.4]`, `test_values_immediately_around_a_configured_step_boundary[3.0]` | LAB-TF-040 | yes |
| LAB-M2-012 cancelling bins treated as negligible deviation (per bin) | `src/dsp_lab/analysis/transfer.py` | 4: `test_full_validate_lab_passes_and_is_schema_valid`, `test_report_rerender_matches_exit_code`, `test_old_global_rule_is_caught_by_the_zero_mean_fixture`, `test_negative_case_detects_defect[LAB-TF-N11]` | LAB-TF-N11 | yes |
| LAB-M2-012 cancelling periods treated as negligible deviation (global) | `src/dsp_lab/analysis/transfer.py` | 5: `test_full_validate_lab_passes_and_is_schema_valid`, `test_report_rerender_matches_exit_code`, `test_old_global_rule_is_caught_by_the_zero_mean_fixture`, `test_opposing_periods_are_non_stationary_not_minus_infinity`, `test_negative_case_detects_defect[LAB-TF-N11]` | LAB-TF-N11 | yes |
| LAB-M2-013 all-zero response reports a peak at t = 0 | `src/dsp_lab/analysis/impulse.py` | 6: `test_full_validate_lab_passes_and_is_schema_valid`, `test_report_rerender_matches_exit_code`, `test_all_zero_response_has_no_peak_and_measured_zero_time_peak_is_kept`, `test_argmax_peak_is_caught_by_the_absent_peak_fixture`, `test_cli_reports_an_absent_peak_for_a_silent_capture`, `test_negative_case_detects_defect[LAB-TF-N12]` | LAB-TF-N12 | yes |
| LAB-M2-014 numeric zero treated as not supplied | `src/dsp_lab/runner/transfer_cmd.py` | 7: `test_is_supplied_distinguishes_zero_from_absent_and_flag_off`, `test_zero_valued_arguments_are_not_ignored[args0-UNSUPPORTED_ARGUMENT---beta]`, `test_zero_valued_arguments_are_not_ignored[args1-UNSUPPORTED_ARGUMENT---beta]`, `test_zero_valued_arguments_are_not_ignored[args2-UNSUPPORTED_ARGUMENT---period]`, `test_zero_valued_arguments_are_not_ignored[args3-UNSUPPORTED_ARGUMENT---period]`, `test_zero_valued_arguments_are_not_ignored[args4-UNSUPPORTED_ARGUMENT---period]`, `test_zero_valued_arguments_are_not_ignored[args5-BAD_ARGUMENT---period 0]` | — | yes |
| Control (no mutation) | — | baseline of the copy: 47 environment failures (46 in `test_compare_platforms.py`, which needs the committed CI evidence; 1 other: `test_committed_reports_stay_valid_under_their_own_schema_version`) | 0 | — |

**No mutation survived:** every re-introduced defect is detected by at least one pytest test and, for LAB-M2-011…013, by its lab case. LAB-M2-014 is detected by pytest only; it has no lab case, because argument handling is CLI behaviour.

Tests that would keep passing if a defect returned, besides the detecting ones, are every other test. That is expected; the point is that no defect is undetected.

## 9. Cross-platform evidence and the comparator (§11, §12)

### Per-platform evidence

`inventory.json` → `ci_evidence_46544972242`, from the committed evidence `cf27cfc`.

| | macOS arm64 | Windows x64 | Linux x64 |
|---|---|---|---|
| Commit | `7349a3c` | `7349a3c` | `7349a3c` |
| Python | 3.13.17 | 3.13.17 | 3.13.17 |
| Dependencies | Hash-locked; `pip-freeze.txt` in each directory | same | same |
| Configuration | 4.0.0 `1ea98024…` | same | same |
| Method revisions | `environment.json` → `analyzer_methods` (as §1) | same | same |
| pytest | 721 tests, 0 failures, 0 errors, 0 skipped | same | same |
| `validate-lab` | 117 cases, 884 checks, all PASS | same | same |
| Pre-configuration equivalence (614ab90) | 264 checks, 0 changed, 165 measured values, max difference 0.0 | same | same |
| M1 under 1.0.0 vs 4.0.0 | 296 checks, 0 changed | same | same |

**Comparison.** Same-revision mode, compatible:
- 884 checks compared;
- 532 bitwise identical;
- largest spread 0.0111 of a tolerance;
- case verdicts equal.

The 352 non-identical values are rounding-level and within the platform tolerance. Agreement across platforms is reproducibility, not mathematical correctness: that is what §3–§6 provide.

**Failed CI evidence preserved:**
- run 46544081348 (`7fb3793`, macOS, LIM-64), evidence `a55c354`;
- the two M2-era failures of LAB-M2-015 (runs 46552891758 and 46564198903; see the M2.2 report).

### Comparator (LAB-M1-013)

`results/m2.1/verification/comparator_7349a3c.json`. The comparator of `7349a3c` was given the committed M2.1 evidence.

- **Unmodified evidence:** compatible, 884 checks.
- **28 single-defect copies; 27 rejected with exit 2 and the expected code before any numerical comparison.** The defects:
  - the 23 defects of `tests/integration/test_compare_platforms.py`: configuration hash, version and overrides; source commit; modified working tree; inconsistent environment and freeze; missing check; value status; expected value; tolerance kind, bound and category; unit; embedded method revision; invalid reports (no summary, wrong total, no results, unknown schema, not JSON, NaN literal); missing junit and pip freeze;
  - 4 new ones on M2.1 checks: LAB-TF-040 expected value, LAB-TF-N11 tolerance, a missing LAB-TF-040 check, duplicate test identifiers.
- **V-2 (potential risk, low):**
  - **What happens.** Changing `transfer.h-estimate` from revision 4 to 3 in **one** platform's `environment.json` alone is **not** rejected.
  - **Why it matters little.** The method revisions embedded in the report are checked (rejected as `METHOD_REVISION_MISMATCH`), so a real revision difference cannot pass. But an inconsistent environment file can.
  - **Proposed correction:** cross-check `environment.json` → `analyzer_methods` against the report's registry, with a negative test.
- Duplicate platforms and single-platform input are rejected by the existing tests.

## 10. Test inventory comparison (§9)

`inventory.json` → `test_inventory`, `test_inventory_diffs` (pytest functions before parametrisation, lab case identifiers).

| Point | Pytest functions | Lab cases |
|---|---|---|
| M1 accepted `fc6cf25` | 137 | 65 |
| M2.1 conditional `420ac01` | 226 | 114 |
| **M2.1 baseline `7349a3c`** | **242** | **117** |
| Current HEAD | 279 | 145 |

- **No identifier was removed at any step.**
- `7349a3c` adds LAB-TF-040, N11 and N12, and 16 test functions (`tests/negative/test_final_corrections.py`).
- HEAD adds LAB-SP-001…025 and N01…N03 (M2.2), and 37 test functions.

Changed expectations since the baseline, each justified:
- the M2.1 baseline evidence test reads committed content (LAB-M2-015);
- LAB-SP-008 was changed during M2.2 calibration (F-M2.2-3; an M2.2 case, not M2.1);
- the CI 1.0.0 selection excludes LAB-SP (pinned to 5.0.0).

No M1 or M2.1 test was disabled or weakened. All 296 M1 checks and all 264 pre-configuration checks are unchanged (§9 and the M2.2 report §10). Configurations 1.0.0–4.0.0, their hashes and the approvals OWNER-004/015/016/021/023 are unchanged (`dsp-lab config verify`; `test_measurement_config.py`).

## 11. Reference independence (§10)

`inventory.json` → `reference_independence`.

- **Import scan.** `src/dsp_lab/reference/analytic.py` and `reference/transfer.py`, and the stimulus generators and mock processors `signals/generators.py` and `signals/processors.py`, import only `math`, `numpy`, `typing` (and `dsp_lab.signals`). **None imports the analyzers under test.**
- **Corrective-action lab cases.** They cite construction, modular arithmetic, direct summation (`reference.transfer.rational_*`) or the closed form; see the provenance strings per case.
- **This package's references** are closed forms written in the script (§3–§6).
- **Mock processors are time-domain:** `P.delay`, `P.fir_filter`, `P.echoes`, and the all-pass recursion.
- **SciPy cross-checks.** They exist in the suite (for example `window_vs_scipy_abs`). None was added here, because the closed forms are exact.
- **Defective fixtures** demonstrate detection (§8).

## 12. Paula's Revenge coordination (§14) — documentation only

No product repository was opened or changed. Formal adapters are M3.

| Investigation | Accepted measurements that can support it now | Needs a future analyzer |
|---|---|---|
| CRAFTY 0.25 (instrument) | M1: frequency (weighted VP sine fit), harmonic distortion (LS), levels, spectrum, latency; M2.1: transfer function, group delay, impulse response of static settings | Oscillator and wavetable metrics (M2.6); dynamics (M2.8) |
| CHOPPAGE 0.17.5 | M1 levels, latency and integrity on rendered output; M2.1 transfer and impulse response where its processing is LTI | Depends on its processing; to be specified with M3 measurement requirements |
| Sample-rate conversion | M2.1 passband magnitude, phase, group delay, impulse response and ringing extent (LTI) | Aliasing and images (M2.3, M2.4); stopband and transition metrics (M2.4) |
| Wavetable aliasing | M1 spectrum and harmonic fit separate harmonic from non-harmonic energy (indicative only) | Alias-frequency prediction and band-limited references (M2.3); wavetable metrics (M2.6) |
| MIDI timing | M1 audio latency between stimulus and capture (audio-to-audio only) | Event-timing and jitter analysis with a product adapter (M3) |
| Echo tempo transitions | M2.1 for static delay settings; M2.2 secondary-path delay and level of each static state (pending review) | Time-varying delay analysis (M2.9 reverb and delay; modulation artefacts) |
| Audio-thread safety | None. An offline lab cannot prove real-time safety (validation protocol, "Performance") | Product-side instrumentation (M3) |

## 13. Repository governance (§15)

`results/m2.1/verification/governance.json`; queried through the session's GitHub access on 2026-12-01.

| Setting | API result | Verified? |
|---|---|---|
| Repository | Private, default branch `main` | yes |
| `main` branch protection | **Not protected** (`404 Branch not protected`; protection enabled: false) | yes |
| Rulesets | **None** (`[]`) | yes |
| Required CI checks | None (enforcement off) | yes |
| Force-push and deletion prevention | **Not configured** (no protection, no ruleset) | yes |
| Dependency graph, Dependabot alerts, vulnerability alerts, Actions permissions | `403 – path not permitted through this proxy` | **not verifiable** here; not claimed |
| Pinned GitHub Actions | All `uses:` pinned to full commit SHAs (both workflows) | yes (files) |
| Hash-verified dependencies | `pip install --require-hashes --only-binary=:all:` from `requirements/*.lock.txt` | yes (files) |
| Licence | Proprietary ("All rights reserved"); GitHub reports `NOASSERTION` | yes |
| Third-party licence inventory | Produced by CI on every platform (`license-inventory.json`) | yes |

**Owner instructions** (GitHub web, repository admin):
1. **Settings → Rules → Rulesets → New ruleset → New branch ruleset.**
   - Name it "main protection", with enforcement **Active**.
   - Target branches: **Include default branch**.
   - Enable **Restrict deletions** and **Block force pushes**.
   - Enable **Require a pull request before merging**.
   - Enable **Require status checks to pass**, adding `macos-arm64`, `windows-x64`, `linux-x64` and `cross-platform comparison`. These are the job names of workflow `m1-core`; select them after one run on a pull request.
   - Save.
2. **Settings → Code security** (on a private repository, "Advanced Security" or "Code security and analysis"): enable **Dependency graph**, **Dependabot alerts** and, if wanted, **Dependabot security updates**.
3. **Afterwards:** let the implementer re-run `python scripts/review/repo_governance.py --repo TwistedGenetics/DSP-Lab --out …`. Settings that this access cannot read will still show as not verifiable.

## 14. Outstanding limitations, failure modes, tests not performed

- **Limitations:** LIM-61…66 (M2.1), unchanged; V-1…V-4 above.
- **Known failure modes:**
  - exact-boundary delays reported on fewer bins (LIM-64);
  - non-strict periodic diagnostics misattributed (V-1);
  - noise-only direct peak untrusted but present (V-3);
  - qualification of IR-ramp values is conservative (LIM-61, 62);
  - no total measurement accuracy is claimed (LIM-63).
- **Tests not performed:**
  - cross-spectral (Welch) path with the §3 matrix;
  - N > 16384;
  - real hardware captures;
  - Python versions other than 3.13;
  - these matrices on macOS and Windows (they ran on Linux against the baseline; the baseline's own suites ran on all three).

## 15. Unresolved engineering questions and requests for decisions

| ID | Question / request | Kind |
|---|---|---|
| Q-1 | Authorise an M2.1 maintenance revision for V-1 (report `NON_STATIONARY` with reason counts when non-strict estimates lose all bins to time variance)? | Engineering decision (owner authorisation) |
| Q-2 | Authorise the comparator cross-check of `environment.json` method revisions (V-2)? | Engineering decision |
| Q-3 | Keep LIM-64 as documented, or evaluate the optional guard g (§7) as a configuration change? | Engineering decision |
| Q-4 | Enable branch protection and the security settings (§13), owner action | Owner action |
| Q-5 | Independent verification of §3–§9 by reproduction (commands below) | Reviewer |

## 16. M2.2 scope (§13)

The M2.2 plan was **implemented under document 8**, not only reviewed. Everything §13 asks for is in:
- `docs/MEASUREMENT_MATHEMATICS.md` "M2.2";
- `docs/reports/M2_2_COMPLETION_REPORT.md`.

Its contents:
- derivations, assumptions, validity conditions and failure modes;
- fixtures and their independent references;
- tolerance justifications;
- the uncertainty treatment: an upper-confidence noise model and Clopper–Pearson intervals; no total measurement uncertainty claimed (M2.10);
- R13-1…R13-5 traceability.

**Literature basis**, for the reviewer to check:
- matching pursuit (Mallat & Zhang 1993);
- union-bound false-alarm control and CFAR detection (Richards, *Fundamentals of Radar Signal Processing*);
- Clopper–Pearson intervals (1934);
- exponential-sweep deconvolution (Farina 2000);
- RBJ Audio EQ Cookbook filters for fixtures.

**Computational complexity:**
- one pursuit iteration costs O(n log n) (FFT correlations), at most 4 × 64 iterations;
- joint Gauss–Newton costs O(m³) for m ≤ 16 components;
- measured: about 0.05–1 s per response (local, 2 cores).

**Configuration 5.0.0** is a frozen candidate, **not approved**; no product acceptance threshold was invented.

## 17. Reproduction

```bash
git worktree add --detach /tmp/m21base 7349a3cfeae556eaab136eb15af413d25dab8e02
PYTHONPATH=/tmp/m21base/src python scripts/review/m2_1_verification.py --out results/m2.1/verification/matrices_7349a3c.json
PYTHONPATH=/tmp/m21base/src python scripts/review/comparator_m2_1.py --base /tmp/m21base --out results/m2.1/verification/comparator_7349a3c.json
python scripts/review/m2_1_mutations.py --base /tmp/m21base --work /tmp/m21mut --out results/m2.1/verification/mutations_7349a3c.json --jobs 2
python scripts/review/m2_1_inventory.py --out results/m2.1/verification/inventory.json
python scripts/review/repo_governance.py --repo TwistedGenetics/DSP-Lab --out results/m2.1/verification/governance.json
python scripts/review/baseline_manifest.py verify docs/governance/baselines/M2_1_BASELINE_MANIFEST.json
```

## 18. Stopping point

This package is submitted for independent verification. It is not an acceptance:
- M2.1 acceptance stands as granted in review 7 and is not reopened;
- nothing is merged into `main`;
- no tag was created or pushed;
- configuration 5.0.0 is not approved;
- M2.3 and M3 have not started;
- no product repository was modified;
- V-1 and V-2 are reported, not corrected, pending decisions Q-1 and Q-2.
