# M2.4 production increment 1: implementation note

| | |
|---|---|
| Status | **Implementation note, committed before any production code of this increment.** Sections 1 to 5 fix the scope and the acceptance checks in advance; the "Status" section at the end is added after the tests have run |
| Authority | OWNER-025 (`docs/governance/OWNER_DECISIONS.md`): production implementation of M2.4 authorised, subject to independent review. Round 7 rule: deterministic (analytic, exact, mutation) validation only; no binding statistical experiment; no reserved seed |
| Interface | `docs/M2_4_PRODUCTION_INTERFACE.md` sections 1, 2.1 to 2.5, 2.8, 3, 5 |
| Criteria referred to | `docs/M2_4_PREREGISTRATION.md` AC-RS-2, AC-RS-3, AC-RS-4, AC-RS-6; Revision 2 (R2-1, R2-C2 to R2-C4); Revision 3 (R3-4) |
| Base commit | `78f93b0`, branch `work/m2.4-production` |
| Seeds | none: every fixture is a deterministic formula |

Nothing in this note is an acceptance verdict on M2.4. The checks below are unit-level acceptance checks of this
increment; the binding criteria AC-RS-1 to AC-RS-14 are evaluated later, by lab cases, under the pre-registration.

## 1. Scope

| Interface item | This increment | Deferred |
|---|---|---|
| 2.1 `declare_ratio` | implemented | |
| 2.2 `plan_converter_stimulus` | implemented | |
| 2.3 `recover_prototype` | implemented | |
| 2.4 `band_figures` | implemented | status `band_figure_tone_sampled` is defined but never produced here (it belongs to a tone-only figure of route B) |
| 2.5 `component_lines` | implemented | `NON_STATIONARY` (one analysed period cannot test stationarity; it needs 2.7 `time_varying_tracks`) |
| 2.6 `fractional_delay_error`, `latency`, `round_trip` | only if 2.1 to 2.5 are finished and validated | otherwise deferred |
| 2.7 `ratio_estimate`, `time_varying_tracks` | out of scope | deferred |
| 3.1 templates | `tone_input`, `mock_fd`, `mock_polyphase`, `mock_playback`, `linear_exact`, `keys_exact`, `device_rounding_bound`, `SPEC` (moved, bitwise identical); added: `hold_exact`, `hold_prototype`, `linear_prototype` | |
| 3.2 defects | N01, N03, N04, N05, N06, N09, N11 | N02, N07, N08, N10 (they need 2.6 or 2.7) |
| 3.3 heritage | H02 (drop-sample playback), H03 (linear-interpolation playback), in a separate registry | H01, H04, H05 |
| Section 4 (lab cases, runner, gate), `errors.py`, configurations | not touched | integration authority |

## 2. Decided readings (fixed here, before the code)

1. **Component class.** With image index i and unfolded frequency f = c fs_in/(M u) + i fs_in: *folded* means
   f > fs_out/2 strictly. `intended`: i = 0, not folded; `decimation_alias`: i = 0, folded; `image`: i ≠ 0, not
   folded; `folded_image`: i ≠ 0, folded (plan R5.3 with m_d ≠ 0 read as "above the output Nyquist frequency").
   A component exactly on fs_out/2 is not folded (the round-3 template names it "intended on Nyquist").
2. **Collisions.** `collisions`: every set of two or more distinct tones (indices into `tone_bins`) that share one
   output bin. `self_meetings`: tones with a component on output DC or Nyquist, or with two own components on one
   bin. A plan with collisions is returned, not refused, when u ≥ 2T + 2; `RESAMPLE_PLAN_INFEASIBLE` is raised for
   u < 2T + 2 unless the caller passes the keyword `collisions_intended=True` (an addition to the signature: the
   interface gives no way to "declare a collision intended").
3. **Route A capture model.** Unit impulses; the capture starts at output sample 0; a response that starts before
   output sample 0 or ends after the capture is `CAPTURE_TRUNCATED`, as is an output sample claimed by two impulses.
   Unrecovered taps are NaN (withheld), never 0.
4. **Band figures.** dB re L² (10 log10(|H|²/L²)). Passband: `refined_extremum_db` is the refined peak-to-peak
   ripple, `certified_bound_db` its certified upper bound 10 log10(upper/lower). Stopband: the refined peak level and
   its certified upper bound. Status `stopband_upper_bound_only` when the refined stopband peak is not above the
   rounding term (the level is at the rounding floor; only the bound is meaningful).
5. **Unplanned bins in `component_lines`.** A saturated fit (every bin of the record) has no residual degrees of
   freedom, so `analysis.lines` refuses it. The planned bins are measured on the frame; the unplanned bins are
   measured on the residual of that fit, with rectangular weights. Their detection needs an independent noise
   estimate: with a noise reference it is the C19 F test (detected: `black_box_anomaly`, otherwise
   `below_noise_floor`); without one the decision is **withheld** (`detected = None`, status
   `detection_withheld_no_noise_reference`), and the measured value is still reported. An unplanned line has kind
   `unplanned`, never an image or alias class.
6. **Line statuses**, in order of precedence: `collision_unresolved` (more than one contributor) >
   `not_identifiable` (a line on output DC or Nyquist, C20 "edge line", or a line `analysis.lines` reports as not
   separately resolvable) > `line_detected` / `below_noise_floor` (C19 detection).
7. **Error codes.** `RESAMPLE_RATIO_INVALID`, `RESAMPLE_PLAN_INFEASIBLE`, `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT` are
   string constants of `analysis/resampling.py` until the integration authority registers them in `errors.py`.

## 3. Production derivations (each differs from its reference, C13)

| Function | Production derivation | Reference (tests only) |
|---|---|---|
| `declare_ratio` | cross-multiplied integers reduced by a written-out Euclid loop | `fractions.Fraction`, `math.gcd`; `multirate._ratio` accepts the pair |
| `plan_converter_stimulus` | exact unfolded frequencies folded at fs_out by `analysis.folding.fold`; bins from the signed residual; collisions by grouping folded frequencies | `multirate.tone_output_bins` (residue c + iMu), `plan_collisions` (c₁ ≡ ±c₂ mod u) |
| `recover_prototype` | polyphase decomposition: φ_n = nM mod L, m = ⌊nM/L⌋ − k₀, tap index mL + φ_n | `multirate.prototype_index` (j = nM − k₀L), `recover_prototype`, `phase_coverage` |
| `band_figures` | FFT of (j′/J)^k h (centred, scaled index) gives H^(k) on the grid; g^(m) by the Leibniz rule; one-sided Taylor enclosure per cell, clipped to the band; remainder from Σ C(K,k) S_k S_{K−k}; FFT rounding term from Higham, *Accuracy and Stability of Numerical Algorithms*, 2nd ed., Theorem 24.2; Brent refinement (own implementation) of the largest grid extrema | `kernels.certified_power_bound` (autocorrelation cosine sums, direct, Bernstein remainder), `kernels.fir_response` |
| `component_lines` | `analysis.lines.measure` (weighted least squares by QR) at the plan's folded frequencies; rotation to the C15 origin with an exactly reduced phase | `kernels.lm_image_components` folded by `reference.folding` (zone reflection), decided by `multirate.per_line_check` |

**FFT rounding model (stated assumption, provisional).** For a power-of-two length G the computed transform ŷ of x
satisfies ‖ŷ − y‖₂ ≤ (tη/(1 − tη))·√G·‖x‖₂ with t = log₂ G and η = μ + γ₄ (Theorem 24.2). μ, the error of the
computed roots of unity, is taken as 16u, the trigonometric budget of `kernels.FLOATING_POINT_MODEL`. The theorem
is proved for the radix-2 algorithm; NumPy's pocketfft uses radix-4 and radix-2 passes, so its application is an
assumption, **labelled provisional**, and it is checked (not proved) by check B1 below. Every entry's error is
bounded by the 2-norm bound.

## 4. Acceptance checks (fixed before the code is run)

ε_rel = 10⁻⁹ (pre-registration R2-C2). γ_k = k u/(1 − k u), u = 2⁻⁵³.

| ID | Function | Compared with | Tolerance and its origin |
|---|---|---|---|
| D1 | `declare_ratio` | `Fraction(fs_out, fs_in)`; L·fs_in = M·fs_out = fs_high; `multirate._ratio(L, M)` accepts | exact equality (integers) |
| D2 | `declare_ratio` errors | both sides of `max_ratio_denominator` (L or M equal to it: accepted; one above: refused) | exact |
| P1 | plan bins | `multirate.tone_output_bins` for every tone and image, coprime L, M ≤ 7 and several u, every admissible c | exact equality of (unfolded bin, output bin, conjugation) (AC-RS-2 "labels and bins: exact equality") |
| P2 | plan collisions | `multirate.plan_collisions` pairs and self list | exact equality of sets |
| P3 | plan classes | classes recomputed in the test from exact rationals (reading 1) | exact equality |
| P4 | plan boundaries | L = 1; M = 1; image on fs_out/2; image on DC; input at its own Nyquist; DC input; planned collision; u = 2T + 1 (refused) and u = 2T + 2 (accepted) | exact |
| A1 | route A taps | declared taps and `multirate.recover_prototype`, separate captures and one spaced capture (`multirate.spaced_impulse_positions`), including 160/147 with 1281 taps | **bitwise** (AC-RS-3: one product by 1.0 per output sample) |
| A2 | route A coverage | `multirate.phase_coverage`, `impulse_residue_classes` | exact; coverage < 1 raises `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT` with the coverage in the details; spacing S ≢ 1 (mod M) gives coverage 1/M; spacing too short gives `CAPTURE_TRUNCATED` |
| B1 | `band_figures` grid values | `kernels.fir_response` at the same grid points | \|difference\| ≤ production rounding bound + `kernels.fir_response_error_bound` (both a-priori) |
| B2 | `band_figures` enclosure | own refined values | refined ≤ certified (exact comparison of floats; AC-RS-4) |
| B3 | mutual enclosure | `kernels.certified_power_bound` on the same band | production upper ≥ reference `grid_max` − E₀(ref); reference `upper` ≥ production refined maximum − production rounding term; the same for the minima (AC-RS-4 "each encloses the other's refined value", with each side's own rounding term) |
| B4 | gap | `certificate_max_gap_db` = 0.01 dB (AC-RS-4) at 128 cells per lobe, order 6, 32 candidates (the reference default grid) | asserted for passbands and for stopbands whose certified level is above −100 dB re L²; for deeper stopbands the gap is recorded in the Status section and not asserted (R3-4 proposed reading, **[open]**). A recorded gap above 0.01 dB is reported as such |
| B5 | DC gain | exact rational sum of the taps divided by L | the correctly rounded value (`math.fsum`), one division: ≤ 1 ulp |
| B6 | boundaries | one tap, two taps, band [½, ½], band [0, 0], band edges off the grid, a band inside one grid cell | B2 and B3 hold |
| C1 | `component_lines` values | `kernels.lm_image_components` folded by the C16 zone reflection of `reference.folding`, every bin of the record | `multirate.per_line_check` with ε_rel = 10⁻⁹, ε_ref = Σ (\|A_t\|/L)·`fir_response_error_bound(h)` over the line's components, ε_meas = 2·(device + read + prediction) − ε_ref, where device = `device_rounding_bound`, prediction = S_x·`fir_response_error_bound(h)`, and read = max(γ_{N+16}·2·G·S_x, the record's own `amplitude_numerical_bound`). This is the round-3 total (R2-1) with the read term widened to cover a QR least-squares read. No line may be `fail`; every `intended` line must be `pass`; `reference_limited` lines are counted, never counted as pass |
| C2 | `component_lines` labels | the plan (P1 to P3) | exact; a line with more than one contributor has status `collision_unresolved` and the complete contributor list (AC-RS-9 wording) |
| C3 | origin | the same converter captured with `settle_out_samples` = 0 and > 0 (periodic steady state) | C1 holds for both, so the phases refer to the C15 origin |
| C4 | unplanned bins | no prediction (`c_pred = None`) | \|c_meas\| ≤ ε_abs (C1) for correct converters; status never an image or alias class; without a noise reference the decision is withheld, not "absent" |

**Defective converters (AC-RS-6): what exposes each one.**

| ID | Exposed by | Check |
|---|---|---|
| N01 zero-stuffing | C1 against the declared prototype fails on image lines; against the taps [1] every component is A/L | per-line `fail` ≥ 1; per-line `pass` for the one-tap prediction |
| N03 branch order | A1 fails (recovered taps ≠ declared, bitwise) and C1 fails | at least one tap differs; per-line `fail` ≥ 1 |
| N04 gain | route A taps = gain·h; `dc_gain_over_L` differs from the declared one by the gain | ratio equal to the gain within 2 ulp; C1 fails |
| N05 no anti-alias filter | C1 against the declared prototype fails on `decimation_alias` lines | per-line `fail` ≥ 1 on a line of kind `decimation_alias` |
| N06 perturbed tap | A1 fails at exactly the perturbed index; the refined stopband level of the recovered taps exceeds the certified bound of the declared taps | exact index; strict inequality |
| N09 fixed point | C4 fails; with a declared noise reference the unplanned lines are `black_box_anomaly` and none is classed image or alias | per-line `fail` ≥ 1 at an unplanned bin |
| N11 dropped samples | `component_lines` raises `LENGTH_MISMATCH` | exception code |

Every correct template (integer-ratio and rational polyphase with declared taps, zero-order hold, linear
interpolation) and both heritage fixtures must pass A1 or C1 with zero `fail` lines against their own declared
kernels. Heritage fixtures are never listed as defects, and no record of this module contains a verdict.

**Mutations of the production code** (each must make a named check fail): fold at fs_in instead of fs_out (P1);
dropped component (P1); inverted conjugation flag (P1); collisions grouped per tone only (P2); k₀ with the wrong
sign in route A (A1); branch phase φ_n ignored (A1); Taylor remainder omitted (B3, coarse grid); derivative terms
omitted, i.e. grid maximum only (B3); origin rotation omitted (C3); unplanned line labelled as an image (C4);
contributor list truncated (C2); non-reduced ratio accepted (D1).

## 5. Tests and cost

`tests/analytic/test_m2_4_production_increment_1.py`, target below 90 s on the shared machine; import-graph test of
both new modules (interface section 5, item 1); bitwise identity of the moved templates with the frozen round-3
templates (item 2).

## Status (added after the tests ran; sections 1 to 5 above are unchanged since commit `2a1ce10`)

**Commits (branch `work/m2.4-production`).** `2a1ce10` this note before code; `43195d1` `signals/resamplers.py`;
then `analysis/resampling.py`, the test file and one test-side correction (hashes in the final report). Environment:
CPython 3.13, NumPy 2.5.3, SciPy 1.18.1 (through `analysis.lines` only), Linux, one thread.

**Run.** `PYTHONPATH=src /tmp/venvt/bin/python -m pytest tests/analytic/test_m2_4_production_increment_1.py`:
87 passed, 1 skipped (147 separate captures of the 160/147 mock, covered by the spaced capture; cost), 11 s.
With `test_reference_independence.py`, the six reference kernel and multirate files, the fixture test,
`test_lines.py` and `test_folding.py`: 801 passed, 1 skipped, 24 s. The full suite and `validate-lab` were not run
(no lab case was added or changed).

### What passed

| Check | Outcome |
|---|---|
| D1, D2 | exact on 8 rate pairs; both sides of `max_ratio_denominator` |
| P1 to P3 | exact agreement with `tone_output_bins` and `plan_collisions` for every coprime L, M ≤ 7, u ∈ {2, 5, 6, 8}, every admissible bin singly and more than 2000 tone pairs, plus 160/147 |
| P4 | every boundary of the list; u = 2T + 1 refused, u = 2T + 2 accepted |
| A1 | bitwise on 8 prototypes (97, 65, 129, 49, 4, 5, 15 and 1281 taps; ratios 3/2, 2/3, 4/1, 1/3, 1/1, 5/7, 8/3, 160/147), separate captures and one spaced capture, equal to `multirate.recover_prototype` |
| A2 | coverage 1/3 refused with the coverage in the details; withheld taps are NaN; minimal spacing passes and S − M is refused; exact-length capture passes and one sample shorter is refused |
| B1 | FFT sums within the sum of both a-priori bounds; measured error 1.8 × 10⁻¹⁵ against a production bound 4.2 × 10⁻¹² (97 taps) and 2.0 × 10⁻¹³ against 2.9 × 10⁻¹¹ (1281 taps), so the provisional FFT model has a margin of 150 to 2300 on these fixtures |
| B2, B3, B6 | hold on 10 tap sets and 18 bands, at the default settings and at the coarsest admissible ones (2 cells per lobe, order 3); an added dense direct-sum check (4001 reference points per band) lies inside every certificate |
| B4 | largest gap 0.0069 dB (97 taps, stopband at −112.2 dB re L²); 0.0045 dB at −111.0 dB (129 taps). Every asserted band is below 0.01 dB; the three stopbands deeper than −100 dB, which the rule does not assert, are also below it. The reference's own grid-to-certificate distance on the same bands is 0.207 and 0.083 dB (two-sided edge cells), so the two certificates are not equally tight |
| B5 | within 1 ulp |
| C1 to C4 | 11 correct converters × 2 weightings: 0 `fail`; every intended line `pass`; `reference_limited` lines 0 to 8 per case (25 on the rectangular runs), counted and not counted as pass; largest \|c_meas − c_pred\| 1.5 × 10⁻¹⁶ |
| Defects | N01, N03, N04, N05, N06, N09, N11 each exposed by its named check; the correct converter passes the same check |
| Heritage | H02 and H03 pass C1 against their declared kernels with 0 `fail`; their strong images are measured and carry no defect status |
| Mutations | 13 of 13 production mutants rejected by their named check (fold at fs_in, dropped component, inverted conjugation, Nyquist counted as folded, collisions not grouped, ratio not reduced, k₀ sign, branch phase ignored, remainder omitted, derivative terms omitted, origin rotation omitted, unplanned line called image, contributors truncated) |

### Failed or repeated work

- The first run of the test file failed `test_c3` only. Cause: the test helper built a settled capture from two
  periods, so `settle` = 131 > N_out produced a short capture and `LENGTH_MISMATCH`. The helper was corrected
  (tiling); no production code and no tolerance was changed. The file was then run once more (87 passed).
- Before the test file existed, one exploratory smoke script was run on the draft module (one ratio, one prototype,
  one band pair, one line set). It printed a stopband gap of 0.0069 dB and line residues near 10⁻¹⁷. No criterion of
  section 4 was written or changed after it: section 4 was committed at `2a1ce10`, before the module.
- The mutant "FFT rounding term omitted" was considered and not written: the measured FFT error is far below the
  direct-sum bound of the reference, so no check of section 4 can reject it. It is a stated gap, not a killed mutant.

### Deviations from the interface, with reasons

1. `plan_converter_stimulus(..., *, collisions_intended=False)`: added keyword (reading 2).
2. `ConverterPlan.tone_bins`, `.separable`; `PrototypeRecovery.taps_recovered`, `.unassigned_peak_abs`, `.L`, `.M`:
   added fields.
3. `recover_prototype(..., min_phase_coverage_fraction=Fraction(1))`: added keyword; it is the plan R8 key, and no
   configuration file may be changed in this round.
4. `BandFigure.rounding_term` is named `rounding_term_power_re_l2` (unit suffix), and eight fields are added
   (`refined_max_db`, `refined_min_db`, `certified_upper_db`, `certified_lower_db` and the four `*_power` values).
5. `band_figures` uses its own remainder bound Σ C(K,k) S_k S_{K−k} instead of Bernstein's inequality, and a
   one-sided enclosure clipped to the band. The pre-registered mutant "Bernstein degree omitted" therefore has no
   literal counterpart; "remainder omitted" and "derivative terms omitted" replace it.
6. `component_lines`: unplanned bins are read from the residual of the planned fit (reading 5); `NON_STATIONARY` is
   not raised; added line fields `detected`, `line_kind`, `contributor_kinds`, `amplitude_numerical_bound`; added
   statuses `line_detected` and `detection_withheld_no_noise_reference`; kinds `unplanned` and `mixed`.
7. `declare_ratio`: `max_ratio_denominator` that is not a positive integer raises `CONFIG_INVALID`; a rate of a
   non-numeric type raises `BAD_ARGUMENT`.
8. The capture needs N_out ≥ 64 (`measurement_validity.lines.min_samples`) and at most 512 lines per fit
   (`method_defaults.lines.max_lines`), i.e. N_out ≤ 1022; the 160/147 template (N_out = 960) was not run through
   `component_lines` (cost of the pairwise resolution loop in `analysis.lines`), only through the plan and route A.
9. `signals/resamplers.py` is a copy of the fixture module plus additions; the fixture module and its test were left
   in place and not retargeted (they are round-4 evidence and not assigned to this task).

### Deferred

2.6 (`fractional_delay_error`, `latency`, `round_trip`), 2.7, N02, N07, N08, N10, H01, H04, H05, the status
`band_figure_tone_sampled`, `NON_STATIONARY`, lab cases, gate conditions, configuration keys.

### Questions for the integration authority

1. Register `RESAMPLE_RATIO_INVALID`, `RESAMPLE_PLAN_INFEASIBLE`, `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT` in
   `errors.py`. A test asserts that they are not yet there, so it will fail on purpose when they are added; the
   module constants should then be replaced by `errors.*`.
2. Is the FFT rounding model (Higham Theorem 24.2 with μ = 16u, applied to pocketfft) acceptable for a figure called
   "certified", or should the grid values be recomputed by direct sums where the certificate is binding?
3. Reading 1: is a component exactly on fs_out/2 "not folded"?
4. Reading 5: is "detection withheld" the wanted behaviour for unplanned bins without a noise reference, or should a
   leave-one-out F test on the residual be added (new statistics, needing review)?
5. Reading 6 marks every line on output DC or Nyquist `not_identifiable` (C20 "edge line"), including an intended
   tone on Nyquist. Its real value is still measured and passes C1. Is that the wanted status?
6. `METHOD_ID = "resampling.converter"`, revision 1, is a proposal; it is not in any registry.
7. The production certificate is tighter than `kernels.certified_power_bound` at band edges on a skirt (one-sided
   cells). Should the reference adopt the same clipping, so that R3-4 can be closed?
