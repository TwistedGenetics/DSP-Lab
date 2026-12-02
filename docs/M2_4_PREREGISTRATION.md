# M2.4 acceptance criteria AC-RS-1 … AC-RS-14: pre-registration proposal

| | |
|---|---|
| Status | **Proposal for independent pre-registration review.** Nothing here has been evaluated. No calibration data exist, nothing is frozen, and no threshold was tuned on any data. M2.4 production code is not authorised (checkpoint 17 §5); this document only fixes, in advance, how acceptance would be judged once it is. |
| Authority | Checkpoint 17 §5 (`docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`): "Submit AC-RS-1 through AC-RS-14 for pre-registration review" |
| Origin | `docs/M2_4_IMPLEMENTATION_PLAN.md` R2.5 (criteria), R15 (sequence), R6 (statistics), R10 (mutations), R2.4 (boundary); round-3 section of the same plan |
| References at proposal time | `src/dsp_lab/reference/kernels.py` and `multirate.py` at commit `529c9e0` (branch `research/m2.4-round3`); shared `folding.py`, `convergence.py` (integration authority) |
| Design calculations | `scripts/research/m2_4/round3_preregistration_power.py` → `results/research/m2_4/round3_preregistration_power.json` (commit `c1e1239`, clean tree). Every sample size, band and power figure below is copied from that file |
| Approval | the owner approves criteria, tolerances, profiles and this pre-registration; the independent reviewer checks it; the integration authority integrates. Changes after approval need a new version of this document, never an edit of a frozen one |

## 1. Conventions used by every criterion

- **Layers (C9).** Every criterion judges the *measurement* layer (values, uncertainty, validity) unless it says otherwise. AC-RS-10 is the only criterion about the evaluation layer. No criterion lets a profile change a measured value.
- **Per-line comparison (P13).** A line passes when |c_meas − c_pred| ≤ ε_rel·|c_pred| + ε_abs. ε_abs is declared per fixture from a-priori rounding bounds and is never used to widen a tolerance elsewhere. For deterministic renders:
  - ε_rel = 10⁻⁹;
  - ε_abs = 2·(device-sum bound + DFT-read bound + prediction bound). The prediction bound is S_x·`kernels.fir_response_error_bound(h)`, S_x = Σ_t A_t. The construction is `eps_abs()` in `tests/analytic/test_reference_kernels_validation.py`.
  - Round 3 measured, on nine validation cases, a worst ratio |Δc|/(ε_rel|c| + ε_abs) of 7.9 × 10⁻⁴ and a worst absolute deviation of 3.5 × 10⁻¹⁶. The mutants exceeded the criterion by factors of 1.4 × 10⁵ to 5.1 × 10¹².
- **Reference-limited lines.** Where the prediction bound alone exceeds ε_rel·|c_pred|, the relative part of the check is not certified. This happens in deep stopbands of long kernels: bound/|H| = 6.0 × 10⁻⁶ for 2561 taps at −143 dB re passband, and 4.7 × 10⁻² for 65 537 taps at −187 dB (round-3 study CN-WS). Such a line is still checked at ε_abs. It carries the test status `reference_limited` and is counted and reported, never silently passed as relative.
- **Exactness classes (C10).** References are *exact*, *certified bound* or *converged with record*. A reference raising `convergence.ReferenceNotConverged` makes the case **ERROR** with code `REFERENCE_NOT_CONVERGED`, never PASS. Fixtures are chosen inside the usable ranges of §4.
- **Missing data never pass** (AGENTS.md rule 5). A criterion whose evidence is absent is FAIL, not SKIP.
- **Statistics.**
  - Generate-once archives with stored stimuli and per-array SHA-256 (M2.2 cycle 3, M2.4 R12).
  - Calibration may be run repeatedly, and every run is kept.
  - The freeze records the criteria, thresholds, configuration hash and the LF-normalised SHA-256 of the analyser, gate and script sources.
  - The held-out phase refuses to run on any mismatch, runs once, and is never re-presented as fresh evidence.
- **Seeds.**
  - Root derivation (as M2.2 cycle 3 and M2.6 round 2): root = int(sha256(label).hexdigest()[:16], 16) mod 2⁶³.
  - Per-capture streams: `SeedSequence(root).spawn(n)`, in the fixed family and capture order of the generator.
  - Calibration roots, derived now from these labels (`round3_preregistration_power.json`):

    | Family | Label | Root |
    |---|---|---|
    | negative controls | `DSP-LAB M2.4 pre-registration v1 calibration negative-controls` | 837007940343446286 |
    | line coverage | `DSP-LAB M2.4 pre-registration v1 calibration line-coverage` | 5275324496601373807 |
    | detection | `DSP-LAB M2.4 pre-registration v1 calibration detection` | 4867512506078119994 |
    | latency coverage | `DSP-LAB M2.4 pre-registration v1 calibration latency-coverage` | 4394108686856909906 |
    | ripple coverage | `DSP-LAB M2.4 pre-registration v1 calibration ripple-coverage` | 8456843351981038264 |

  - Held-out roots are derived at the freeze from `DSP-LAB M2.4 held-out <family> <freeze commit, 40 hex digits>`. They are unknown before the freeze, so nothing can be tuned to them.
  - **Spent roots that must be refused** (checked: no collision with the roots above):
    - M2.2: 2026120101, 2026120199, 2026120201, 2026120260, 424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038;
    - M2.4 research: 2026120401, 2026120402, 2026120403, 20261202;
    - M2.5: 0x4D325F35;
    - M2.6: 8688658170942165211, 1309319215251134699;
    - M2.3: none registered at `c1638e8`.
  - The freeze tool re-reads the registry at freeze time, because other workstreams' round-3 roots may have been added since. Any calibration root that has been inspected in another context is replaced by a new label (`… v2 …`), never reused.
  - Round 3 spent no root: every round-3 fixture is a deterministic formula.

## 2. Criteria

Each entry gives: the quantity and its estimator; the reference and its exactness class; the threshold and its justification; the statistical procedure and α (where stochastic); the sample size and power; fixtures and seeds; the required mutations; and the evaluation step (§3).

### AC-RS-1 Reference library on three platforms

- **Quantity and estimator.** The outcome of every test item in the M2.4 reference test files on Linux x64, macOS ARM64 and Windows x64:
  - `test_reference_kernels.py`, `test_reference_kernels_conditioning.py`, `test_reference_kernels_validation.py`, `test_reference_multirate.py`, and the independence tests;
  - 569 items at `529c9e0`.

  Each tested value is compared with its exact or high-precision counterpart within its own a-priori bound. Values are not compared bit for bit across platforms (BLAS and libm rounding differ).
- **Reference and exactness.** The tests' second computations: exact rationals, 60–80-digit Decimal, SciPy (tests only). Classes: exact or certified bound.
- **Threshold.**
  - 0 outcome differences between platforms;
  - every value within its stated bound on every platform.

  Justification: the bounds are certified under the stated floating-point model (sin/cos within 4 ulp, budget 16 u). A platform whose libm violates the model is detected here, not absorbed.
- **Statistics.** None (deterministic). **Sample.** All items. **Power.** n/a.
- **Fixtures and seeds.** Deterministic formulas. The round-2 Farrow fixture uses `default_rng(20261202)` as a fixed fixture generator. That root is spent and is *not* statistical evidence. A re-pinned NumPy version that changes PCG64 streams changes the fixture, so the fixture values are archived with the test outputs.
- **Required mutations.** Every round-2 mutant (28) and every round-3 mutant (§2, AC-RS-11) is rejected on every platform.
- **Step.** 1 (gating).

### AC-RS-2 Exact component map (route B)

- **Quantity.** For every predicted line ℓ of every deterministic fixture:
  - its class (`intended`, `image`, `decimation_alias`, `folded_image`);
  - its labels (image order k, decimation fold m, sign of the residual r);
  - its output bin;
  - its complex amplitude c (cosine phase, C3).
- **Estimator.** Production `analysis/resampling.py`, route B: coherent DFT lines through `analysis/lines.py` for deterministic renders, classes through `analysis/folding.py`.
- **Reference and exactness.**
  - `kernels.lm_image_components` (exact frequencies; amplitudes at rounding level, bound `fir_response_error_bound`);
  - folded by `folding.predicted_lines` (brute force) and by the C16 zone-reflection rule;
  - bins by `multirate.tone_output_bins`.

  Class: exact.
- **Threshold.**
  - labels and bins: exact equality;
  - amplitudes: the P13 criterion of §1 with ε_rel = 10⁻⁹, every bin of the record checked, and |c_meas| ≤ ε_abs at bins with no predicted line.

  Justification: the margin measured in round 3 (worst ratio 7.9 × 10⁻⁴), against mutant excesses of at least 1.4 × 10⁵. ε_rel sits well above rounding and far below every modelled defect.
- **Statistics.** None. Noisy captures are judged by AC-RS-8.
- **Sample.** Every component of LAB-RS-001 … 014, i.e. L components per tone, all of them.
- **Fixtures and seeds.**
  - Plans satisfy REF-LM-PLAN: u ≥ 2T + 2, separable unless a collision is intended (`multirate.plan_collisions`).
  - Boundary cases required: L = 1, M = 1, an image exactly on fs_out/2, an image exactly on DC, an input at its own Nyquist frequency, a DC input, a planned collision. The round-3 validation cases are the templates.
  - No seeds.
- **Required mutations.**
  - wrong image index (cyclic);
  - mirrored image index: images only. An absolute 10⁻⁶ criterion misses it; the per-line criterion catches it (round 3, F-LM-2);
  - missing 1/L;
  - missing conjugation;
  - fold at fs_in instead of fs_out;
  - power sum instead of coherent sum;
  - dropped component.

  Equivalent mutants are identified as such (L = 1: 1/L and the image index; L = M = 1 below fs/2: conjugation).
- **Step.** 3.

### AC-RS-3 Prototype recovery (route A)

- **Quantity.**
  - the recovered taps ĥ[j] against the declared taps h[j];
  - the phase coverage (fraction of residues j mod M recovered).
- **Estimator.** Production route A: its own index map j = nM − k₀L, from impulse captures.
- **Reference and exactness.** `multirate.prototype_index`, `recover_prototype`, `phase_coverage`, `spaced_impulse_positions` (exact, integer arithmetic).
- **Threshold.**
  - coverage = 1 exactly; otherwise `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT`;
  - ĥ = h bitwise for impulse captures of direct-sum mocks, on every platform (a single non-zero product by 1.0 per output sample);
  - for a device with internal scaling: |ĥ − h| ≤ γ_{L_h}·Σ|h|.

  Justification: REF-PROTO is an index identity (PP-5, round-3 tests, including 160/147 with 2561 taps).
- **Statistics.** None. **Sample.** Every tap of every route-A fixture.
- **Fixtures.** LAB-RS-001 … 006 and 013; separate captures and one spaced capture (S ≡ 1 mod M, S·L ≥ L_h, minimal S). No seeds.
- **Required mutations.**
  - k₀L with the wrong sign (permuted taps);
  - spacing S ≢ 1 (mod M) (coverage 1/M);
  - spacing too short (overlap refused);
  - branches in the wrong order (LAB-RS-N03).
- **Step.** 3.

### AC-RS-4 Certified band figures

- **Quantity.** From the recovered taps:
  - passband ripple (dB);
  - peak stopband level per declared region (dB re L²);
  - DC gain Σh/L.
- **Estimator.** Production certificate: an implementation distinct from the reference (FFT-based derivative sums with its own rounding term, R2.4), plus Brent refinement of the 32 largest grid extrema.
- **Reference and exactness.**
  - `kernels.certified_power_bound`: certified bound under the stated floating-point model. It maps onto the shared `ConvergenceRecord` through `as_convergence_record`.
  - DC gain: exact rational sum (`math.fsum` is correctly rounded).
- **Threshold.**
  - refined ≤ certificate;
  - gap ≤ `certificate_max_gap_db` = 0.01 dB at the default grid. Round 2 measured 0.0087 dB on design 1 (129 taps, G = 2¹⁵).
  - The production certificate and the reference certificate each enclose the other's refined value.

  Justification: the gap is dominated by the explicit rounding term E₀ (R2.2).
- **Statistics.** None. **Sample.** Every declared band of LAB-RS-001 … 006.
- **Required mutations.**
  - grid maximum without a certificate;
  - remainder omitted;
  - Bernstein degree omitted (the aliasing comb exposes both of these);
  - ripple from tones only (KS-3: 8.1 × 10⁻⁵ dB against a certified 1.85 × 10⁻⁴ dB).
- **Step.** 3.

### AC-RS-5 Fractional delay, latency and round trips

- **Quantity.**
  - Fractional delay (LAB-RS-010 … 012): on a declared ν grid, the magnitude error |H| − 1, the phase-delay error τ_p − D and the group-delay error τ_g − D.
  - Latency: in `_in_samples`, `_out_samples`, `_high_rate_samples` and `_s` (C15).
  - Round trips: the linear-phase classification and the delay (LAB-RS-006).
- **Estimator.** M2.1 transfer (accepted) on the single-rate fractional-delay filters; route A for latency; production round-trip analysis.
- **Reference and exactness.**
  - `lagrange_fd_response`, `thiran_phase_delay`, `thiran_group_delay` (each with `return_bound=True`), `farrow_lagrange_filter`: exact class, with a-priori bounds and guards;
  - `multirate.convert_delay`, `latency_record`, `linear_phase_prototype_latency`, `round_trip_linear_phase`: exact.
- **Threshold.**
  - Deterministic renders: |measured − reference| ≤ device bound + reference bound. Both are a priori; the device bound comes from its declared arithmetic.
  - The reference must certify every grid point: no `ReferenceNotConverged`.
  - Declared latency: exact rational equality in all four units.
  - Round-trip rule: 0 disagreements on the fixtures and on the exhaustive grid (L ≤ 6, lengths ≤ 12, four origin pairs: 3409 cases in round 3).
  - Measured latency in noise: interval coverage, judged by AC-RS-8.

  Justification: the usable ranges of §4 put every fixture strictly inside the certified region.
- **Fixtures.**
  - Lagrange: N = 1 … 7, D ∈ [0, N].
  - Thiran: N = 1 … 6, D ∈ [N − 1 + 10⁻³, N + 2]. The round-3 study certified this range on its grid N ∈ {1, 2, 4, 8}. For N = 3, 5 and 6 the guard decides when the fixture is generated, and a raise invalidates the fixture.
  - Farrow: N = 3 and 5, D ∈ [0, N] (float path certified for N ≤ 8), with D changing every sample.
  - Round trips: 2× and 4×, with matched, mismatched and single-tap lengths.
  - No seeds.
- **Required mutations.**
  - latency in output samples where input samples are meant (factor M/L);
  - Thiran sign, D offset, missing conjugation;
  - Lagrange delay measured from the centre;
  - Farrow monomial variable, or one coefficient × (1 + 10⁻⁶);
  - round-trip rule without the single-tap exception;
  - integer-rounded dry/wet compensation (N02);
  - round 3: the float Thiran DC formula (error 3.1 × 10⁻⁷ at N = 20, D = 40);
  - round 3: a guard disabled (uncertified value returned).
- **Step.** 3.

### AC-RS-6 Defective converters

- **Quantity.** For each of LAB-RS-N01 … N11: whether its named check flags it (plan R4).
- **Estimator.** Production analysis and gate.
- **Reference.** The expected exposure of each defect (plan R4), from exact references, for example N07 by `thiran_is_stable` (exact).
- **Threshold.** 11 of 11 flagged by the named check (100 %). Justification: each defect is deterministic and constructed to be exposed.
- **Statistics.** None. N10 (ratio jitter) uses a deterministic jitter sequence (a Weyl sequence), not a seed.
- **Required mutations.** Each N-fixture is itself a mutation of a correct converter. In addition, each named check is disabled once, and the defect must then go unflagged: this shows that the check is load-bearing.
- **Step.** 4.

### AC-RS-7 False reports on negative controls

- **Quantity.** Per family, the number of captures with at least one *trusted* false image, alias or anomaly report.
- **Families (F = 6).**
  1. identity (L = M = 1);
  2. integer delay;
  3. single-rate linear filter declared as 1/1;
  4. noise only;
  5. exactly band-limited periodic resampler;
  6. intended tone in the transition band.

  The noise-free version of each family must give 0 reports (deterministic).
- **Estimator.** Production route B and gate.
- **Reference.** By construction, the true number of image, alias or anomaly lines is 0. The band-limited resampler's images are at rounding level, below ε_abs.
- **Procedure.**
  - Per family, test H₀: p ≥ 0.01 against H₁: p < 0.01.
  - The family passes when the one-sided Clopper–Pearson upper bound at level 1 − α/F is below 0.01, with α = 0.05 and F = 6 (Bonferroni; α_f = 0.00833).
  - Passing is evidence that the rate is below 1 %, not a failure to reject.
- **Sample and power** (`round3_preregistration_power.json`). Proposed n = **2000 per family**: pass iff the count is ≤ 9.

  | n | pass iff count ≤ | size at p = 1 % | power at 0.1 % | power at 0.3 % |
  |---|---|---|---|---|
  | 1000 | 2 | 0.0027 | 0.920 | 0.423 |
  | 1500 | 6 | 0.0074 | 0.999 | 0.831 |
  | **2000** | **9** | **0.0048** | **1.000** | **0.916** |

  This changes R2.5 (n = 1000, no multiplicity correction). With Bonferroni, n = 1000 has only 0.42 power at a true rate of 0.3 %.
- **Seeds.** Calibration root 837007940343446286 (negative controls); held-out root from the freeze commit.
- **Required mutations.**
  - detection threshold loosened (P_FA × 10): FP must then fail on the calibration set;
  - unexplained lines added to image totals (contract-level).
- **Step.** 5 (held-out, once).

### AC-RS-8 Interval coverage and detection probability

- **Coverage.**
  - **Quantity.** Per family, the number of trials whose nominal 95 % interval covers the true value. Families:
    - line amplitude and phase (intended and image lines in noise);
    - latency;
    - the passband-ripple interval of R5.2.
  - **Estimator.** The production intervals, from the covariance of the estimator actually used (C18).
  - **Reference.** The true values of the fixtures: exact (`lm_image_components`, `latency_record`) or certified (ripple, by `certified_power_bound`).
  - **Procedure.** Accept when the count lies in the central 99 % binomial band at 0.95. Each family is a separate statement; the probability that all three pass at true coverage 0.95 is 0.9912³ = 0.974.
  - **Sample and power.** Proposed n = **2000 per family**: band [1874, 1924], P(inside | 0.95) = 0.9912, P(reject | 0.93) = 0.883, P(reject | 0.97) = 0.976. With n = 1000 (R2.5): band [931, 967], P(reject | 0.93) = 0.518, P(reject | 0.97) = 0.687, which is too weak.
  - **Seeds.** Calibration roots: line coverage 5275324496601373807; latency coverage 4394108686856909906; ripple coverage 8456843351981038264.
- **Detection.**
  - **Quantity.** The number of detected lines at pre-registered per-line SNRs of 6, 9, 12 and 15 dB, with unknown phase and P_FA = 10⁻³ per line.
  - **Reference.** Pd = Q₁(√(2·SNR), √(−2 ln P_FA)): 0.2300, 0.6555, 0.9784, 0.99999.
  - **Procedure.** Accept when the count lies in the central 99.9 % binomial band at the theoretical Pd (as M2.2 PD-1).
  - **Sample and power.** Proposed n = **2000 per SNR**. Bands [399, 523], [1241, 1380], [1934, 1977], [1999, 2000]. P(reject | Pd − 0.05) = 0.987, 0.911, 1.000, 1.000. With n = 400: 0.164 and 0.097 at 6 and 9 dB, which is far too weak.
  - **Seeds.** Calibration root 4867512506078119994.
  - **[open]** The SNR definition, the detector and its covariance are those of M2.3 Stage B (`analysis/lines.py`). The theoretical Pd and the bands are recomputed from the frozen detector definition at the freeze, with this procedure and these n.
- **Required mutations.**
  - CRB used in place of the estimator covariance: coverage must fail (M2.6: 0.7996 for the Hann fit);
  - the detection threshold computed for known phase while the phase is unknown.
- **Step.** 5 (held-out, once).

### AC-RS-9 Collisions

- **Quantity.** Planned collisions (`multirate.plan_collisions` non-empty).
- **Estimator.** Production route B.
- **Reference.** REF-LM-PLAN (exact), and the coherent sum by `folding.predicted_lines`.
- **Threshold.** 100 % reported as `collision_unresolved`, with the complete contributor list; the line amplitude passes AC-RS-2 as a coherent sum.
- **Statistics.** None.
- **Fixtures.** LM case 6 of round 1; the round-3 case `poly_3_2_planned_collision` (u = 8, tones 3 and 5).
- **Required mutations.** Power sum instead of coherent sum; collision not flagged.
- **Step.** 3.

### AC-RS-10 Profile separation

- **Quantity.** Measurement-layer records of LAB-RS-H04 under P1, P2, P3 and P4.
- **Estimator.** The evaluation layer applied to one capture.
- **Reference.** Identity (contract).
- **Threshold.**
  - Bitwise-identical measurement records under all four profiles.
  - No automatic fix recommendation (band-limiting, oversampling, longer prototype, better interpolation, dithering) under P2 or P3, checked by a scan of the report text and fields.
- **Statistics.** None.
- **Required mutations.** A profile that changes a measured value; a recommendation injected under P2.
- **Step.** 6.

### AC-RS-11 Mutation suite

- **Quantity.** For every mutant listed in plan R10, R2.2, round 3 and this document: exposed, equivalent (identified and shown to be equivalent) or unexposed.
- **Threshold.**
  - 0 unexposed non-equivalent mutants.
  - Equivalent mutants are listed and are not counted as exposed. Round 3 identified 5 in the validation: L = 1 makes 1/L and the image index the identity; L = M = 1 below fs/2 makes conjugation the identity. Round 2 identified 1 (loop i = 1 … L).
- **Statistics.** None. **Step.** 4.

### AC-RS-12 No regression

- **Quantity.**
  - the full-suite outcome;
  - SHA-256 of the accepted M1, M2.1 and M2.2 evidence and of the M2.3 evidence at the time;
  - the default configuration (4.0.0) and its index hash.
- **Threshold.** The full suite passes, and every hash is unchanged.
- **Statistics.** None. **Step.** 1 (gating).

### AC-RS-13 Records

- **Quantity.** The freeze record and run records:
  - commands, versions, commit IDs;
  - configuration hash;
  - LF-normalised source hashes;
  - seed labels and roots, refused roots;
  - archive manifests with per-array SHA-256.
- **Threshold.**
  - complete;
  - the held-out tool refuses (a) a source mismatch, (b) a spent root, and (c) a second run. Each refusal is demonstrated once on a scratch copy.
- **Statistics.** None. **Step.** 2 (gating).

### AC-RS-14 Performance

- **Quantity.** Wall time of each M2.4 analytic test file, single-threaded (`OMP_NUM_THREADS=1`), on the reference machine. Analyser timings are reported separately.
- **Threshold.** Under 60 s per file. Round 3 measured 0.5–4.0 s per file on the shared two-CPU development container at load average 1.1–1.5. The owner's machines are not measured.
- **Statistics.** None. **Step.** 7 (reported; not gating unless the threshold is exceeded).

## 3. Evaluation order

0. Freeze check: source, configuration and criteria hashes match the freeze record; spent roots are refused.
1. AC-RS-12, then AC-RS-1. A failure stops the evaluation: the references or the baseline are not valid.
2. AC-RS-13. A failure stops the evaluation.
3. Deterministic characterisation: AC-RS-3 → AC-RS-4 → AC-RS-2 → AC-RS-5 → AC-RS-9. Route A precedes route B, because AC-RS-2 uses the route-A taps for its consistency check (R5.2).
4. AC-RS-6, then AC-RS-11.
5. Held-out statistics, run once: AC-RS-7, then AC-RS-8.
6. AC-RS-10.
7. AC-RS-14.

Every criterion's outcome is recorded. Apart from the gating steps 1 and 2, a failed criterion does not stop the later, independent ones. No criterion is re-run on the held-out data after a failure.

## 4. Usable ranges of the references (round-3 study; fixtures must stay inside)

`results/research/m2_4/round3_conditioning.json` (commit `529c9e0`, clean tree, 12 claims verified). GUARD_RELATIVE_ACCURACY = 10⁻¹⁰.

| Reference | Usable (certified to 10⁻¹⁰) | Outside |
|---|---|---|
| `lagrange_fd_coefficients` | every N, every finite D (exact fallback for N > 18) | overflow → `ReferenceNotConverged` |
| `lagrange_fd_response` | D ∈ [0, N] for N ≤ 21 (Lebesgue max 2.06 × 10⁴ at N = 21) | raises |
| Moment (Vandermonde) solve as a second computation | monomial nodes N ≤ 4; centred N ≤ 7 | not used by the reference |
| `thiran_*` delays and response | on the tested grid (N ∈ {1, 2, 4, 8, 12, 16, 20}): D − N ∈ {0.3, 2, 5} for every N; D − N = 20 for N ≤ 4; D − (N − 1) = 10⁻³ for every N | raises (ill-conditioned near DC for D ≫ N, for example N = 8 at D − N = 20, and near Nyquist close to D = N − 1, for example D − (N − 1) = 10⁻⁶) |
| `farrow_lagrange_filter` | float path N ≤ 8 on [0, N]; exact fallback beyond and for extrapolation | always certified (fallback) |
| `fir_response` | up to about 9 × 10⁵ taps relative to Σ\|h\|; deep stopbands: see `reference_limited` | raises |
| `keys_continuous_response` | absolute accuracy everywhere; for a = −½ the relative bound reaches 10⁻⁹ at \|ν − 1\| = 1.47 × 10⁻³ and grows as \|ν − k\|⁻²; flat (3.6 × 10⁻¹⁴) for a = −0.75 | per-line ε_abs from `keys_response_error_bound` |

## 5. Production module boundary (refined from R2.4; for review, not implemented)

| Module | Responsibility (interfaces) | May import | Must not import | Owner |
|---|---|---|---|---|
| `analysis/resampling.py` | `plan_converter_stimulus(L, M, tones, u)` (exact plan, own residue rule); `recover_prototype(captures, L, M, j0, length)` (own index map); `band_figures(taps, bands)` (own certificate, FFT-based); `component_lines(record, plan)` (route B via `analysis.lines` and `analysis.folding`); `fractional_delay_error(transfer, D)`; `latency(...)` returning the four C15 fields; `round_trip(...)`; `ratio_estimate(...)`; `time_varying_tracks(...)`. Records carry unit suffixes, `phase_convention`, validity statuses and `reference_limited` where applicable | `analysis.lines`, `analysis.folding`, `analysis.transfer`, `analysis.impulse`, `config`, `errors` | `dsp_lab.reference`, `signals.resamplers`, SciPy inside the method path except where M2.1 already uses it | M2.4 production |
| `signals/resamplers.py` | mock converters as direct sums: correct, defective N01–N11, heritage H01–H05. Templates: `mock_polyphase`, `mock_fd`, `mock_playback` of `tests/analytic/test_reference_kernels_validation.py` (moved, not imported) | NumPy, standard library | analysis, reference, FFT, SciPy | M2.4 production |
| `runner/cases_m2_4.py` | LAB-RS-* cases; expected values from `reference.kernels`, `reference.multirate`, `reference.folding`. A `ReferenceNotConverged` (`.code` = `REFERENCE_NOT_CONVERGED`) maps to case ERROR | analysis, reference, policy | — | M2.4 production |
| `runner/measurement_gate.py` (extension) | R5.9 conditions: ratio declaration, plan feasibility, model consistency, phase coverage, frame condition, reference convergence | analysis results only | analysis internals | integration authority |
| `reference/kernels.py`, `reference/multirate.py` | as at `529c9e0`; `multirate.py` needs its C13 table entry | NumPy, stdlib, `reference.convergence` | analysis, runner, signals, SciPy | M2.4 (reference) |

**Independence tests.**
- The production certificate, index map and residue rule are separate implementations, compared with the references in tests.
- `analysis` never imports `reference`, and `signals.resamplers` uses no FFT; both are enforced by import-graph tests.

**Shared files touched only by the integration authority:**
- `errors.py`: the `RESAMPLE_*` codes;
- the configuration candidate (R8; version number not fixed here);
- `TEST_INVENTORY.md`;
- the C13 table;
- the limitations register.

## 6. Open items

- **[open]** Whether a stated libm-accuracy assumption (sin/cos within 4 ulp) is acceptable for "certified" (contracts, round-2 decision). AC-RS-1 would detect a platform outside the model.
- **[open]** Deep stopbands of long kernels: the certified FIR bound is worst-case linear in the length. At 65 537 taps it is 2.5 × 10⁴ to 1.4 × 10⁷ times the measured errors. Options for review:
  - accept `reference_limited` lines (checked at ε_abs only);
  - add a double-double reference (error-free products and correctly rounded phasors) to certify relative accuracy there;
  - shorten the fixtures.
- **[open]** The detector, SNR definition and covariance for AC-RS-8 come from M2.3 Stage B (`analysis/lines.py`), which is not yet implemented.
- **[open]** Resampling entries of profiles P1–P4 (owner).
- **[open]** The configuration version and its keys (R8).
- **[open]** The C13 table entry for `reference/multirate.py` (integration authority).
- **[open]** Certification of IIR prototypes (R18 Q4): outside AC-RS-4 as proposed.
- **[open]** `RESAMPLE_RATIO_UNDETERMINED`: exception or status (R18 Q7).
- **[open]** Device-side a-priori bounds for AC-RS-5 need each device's declared arithmetic (float32 or float64, structure). The mocks are float64 direct sums.
- **[open]** Whether `GUARD_RELATIVE_ACCURACY` should be a per-call argument, so that a production test can declare a tolerance other than 10⁻¹⁰. It is a module constant at `529c9e0`.
