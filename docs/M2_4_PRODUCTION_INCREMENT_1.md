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
