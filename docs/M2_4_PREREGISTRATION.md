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
  - ε_abs = 2·(device-sum bound + DFT-read bound + prediction bound). The prediction bound is S_x·`kernels.fir_response_error_bound(h)`, S_x = Σ_t A_t. The construction is `eps_abs()` in `tests/analytic/test_reference_kernels_validation.py`. **[Refined by Revision 2, R2-1: the same total, split into the reference part ε_ref and the measurement part ε_meas.]**
  - Round 3 measured, on nine validation cases, a worst ratio |Δc|/(ε_rel|c| + ε_abs) of 7.9 × 10⁻⁴ and a worst absolute deviation of 3.5 × 10⁻¹⁶. The mutants exceeded the criterion by factors of 1.4 × 10⁵ to 5.1 × 10¹².
- **Reference-limited lines.** Where the prediction bound alone exceeds ε_rel·|c_pred|, the relative part of the check is not certified. This happens in deep stopbands of long kernels: bound/|H| = 6.0 × 10⁻⁶ for 2561 taps at −143 dB re passband, and 4.7 × 10⁻² for 65 537 taps at −187 dB (round-3 study CN-WS). Such a line is still checked at ε_abs. It carries the test status `reference_limited` and is counted and reported, never silently passed as relative. **[Superseded by Revision 2, R2-1: classification by ε_ref alone, decided exactly; a `reference_limited` line is never counted as PASS; criterion-level rule added.]**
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
  - **Spent roots that must be refused** (checked: no collision with the roots above): **[Superseded by Revision 2, R2-5: the complete list of checkpoint 18 and the reserved M2.5 roots.]**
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
  - 569 items at `529c9e0`. **[Superseded by Revision 2, R2-C1: 612 items at `aed465a`.]**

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
  - Thiran: N = 1 … 6, D ∈ [N − 1 + 10⁻³, N + 2]. The round-3 study certified this range on its grid N ∈ {1, 2, 4, 8}. For N = 3, 5 and 6 the guard decides when the fixture is generated, and a raise invalidates the fixture. **[Superseded by Revision 2, R2-C5: the whole range N = 1…6 is certified on a 150 × 33 grid.]**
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
    - line amplitude and phase (intended and image lines in noise); **[Refined by Revision 2, R2-4: one designated line per capture, joint F(2, ν) region.]**
    - latency;
    - the passband-ripple interval of R5.2.
  - **Estimator.** The production intervals, from the covariance of the estimator actually used (C18).
  - **Reference.** The true values of the fixtures: exact (`lm_image_components`, `latency_record`) or certified (ripple, by `certified_power_bound`).
  - **Procedure.** Accept when the count lies in the central 99 % binomial band at 0.95. Each family is a separate statement; the probability that all three pass at true coverage 0.95 is 0.9912³ = 0.974.
  - **Sample and power.** Proposed n = **2000 per family**: band [1874, 1924], P(inside | 0.95) = 0.9912, P(reject | 0.93) = 0.883, P(reject | 0.97) = 0.976. With n = 1000 (R2.5): band [931, 967], P(reject | 0.93) = 0.518, P(reject | 0.97) = 0.687, which is too weak.
  - **Seeds.** Calibration roots: line coverage 5275324496601373807; latency coverage 4394108686856909906; ripple coverage 8456843351981038264.
- **Detection.**
  - **Quantity.** The number of detected lines at pre-registered per-line SNRs of 6, 9, 12 and 15 dB, with unknown phase and P_FA = 10⁻³ per line.
  - **Reference.** Pd = Q₁(√(2·SNR), √(−2 ln P_FA)): 0.2300, 0.6555, 0.9784, 0.99999. **[Superseded by Revision 2, R2-4: the C19 statistic is F(2, ν); Pd and bands come from the noncentral F at the fixture's declared ν. The Marcum Q value is its ν → ∞ limit.]**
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
  - accept `reference_limited` lines (checked at ε_abs only); **[Adopted by the round-3 decision; Revision 2, R2-1.]**
  - add a double-double reference (error-free products and correctly rounded phasors) to certify relative accuracy there;
  - shorten the fixtures.
- **[open]** The detector, SNR definition and covariance for AC-RS-8 come from M2.3 Stage B (`analysis/lines.py`), which is not yet implemented.
- **[open]** Resampling entries of profiles P1–P4 (owner).
- **[open]** The configuration version and its keys (R8).
- **[open]** The C13 table entry for `reference/multirate.py` (integration authority).
- **[open]** Certification of IIR prototypes (R18 Q4): outside AC-RS-4 as proposed.
- **[open]** `RESAMPLE_RATIO_UNDETERMINED`: exception or status (R18 Q7).
- **[open]** Device-side a-priori bounds for AC-RS-5 need each device's declared arithmetic (float32 or float64, structure). The mocks are float64 direct sums.
- **[open]** Whether `GUARD_RELATIVE_ACCURACY` should be a per-call argument, so that a production test can declare a tolerance other than 10⁻¹⁰. It is a module constant at `529c9e0`. **[Closed by the round-3 decision; Revision 2, R2-2.]**

---

## Revision 2 (checkpoint 18)

| | |
|---|---|
| Status | **Proposal for independent mathematical review.** Still not evaluated: no calibration or held-out population has been generated, no root above has been used to draw a number, and no criterion has been changed after seeing data (there are none). Binding statistical evaluation waits for approval (checkpoint 18 §4) |
| Authority | Checkpoint 18 §4 (`docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt`): "Submit the complete AC-RS-1 to AC-RS-14 pre-registration package … Include sample sizes, statistical power, tolerances, conditioning bounds, reference independence, mutation coverage and reserved seed roots" |
| Design calculation | `scripts/research/m2_4/round4_preregistration_package.py` at `aed465a` (clean tree) → `results/research/m2_4/round4_preregistration_package.json` (commit `bf47598`), 9 of 9 claims verified, 0.7 s. Every number in this revision is copied from that file (sections S1–S7) unless another source is named |
| References at revision | `reference/kernels.py` unchanged since `529c9e0`; `reference/multirate.py` at `aed465a` (adds `per_line_check`, exact); `reference/folding.py` and `convergence.py` unchanged (integration authority) |
| Index | `docs/M2_4_PREREGISTRATION_PACKAGE.md` lists every required item per criterion and where it is |
| Round-3 text | kept above. Superseded or refined passages carry a bold marker pointing here |

### R2-0 Changes in this revision

1. **Per-line rule (R2-1):** the round-3 decision on ε_abs and `reference_limited` is implemented exactly (`multirate.per_line_check`), and a criterion-level rule for AC-RS-2 is added.
2. **Detection reference (R2-4):** the C19 detector is an F(2, ν) test. The round-3 Marcum Q bands would reject a *correct* detector with probability 0.993 at 6 dB and ν = 50, and 0.920 at 9 dB and ν = 100 (S1). Pd and bands now come from the noncentral F at the fixture's declared ν.
3. **Trial units (R2-4):** one designated quantity per capture and family, so that the binomial model holds.
4. **Fixture ranges certified (R2-C5):** LAB-RS-010, 011 and 012 are certified on their whole declared ranges (0 raises).
5. **Seeds (R2-5):** the five calibration roots re-checked against the complete spent list and the reserved M2.5 roots; one development root reserved.
6. **Minimum detectable effects (R2-C2):** stated for every deterministic criterion.
7. **Answers to the round-3 decisions (R2-1, R2-2, R2-3).**

No threshold, α, n, SNR or family of round 3 is changed. Item 2 changes the *reference value* against which the AC-RS-8 detection count is judged, as round 3 had left open ("recomputed from the frozen detector definition at the freeze").

### R2-1 Per-line comparison: ε_abs and `reference_limited` (answer to the round-3 decision, M2.4 Q3)

The decision: "ε_abs = line scale × the reference's own a-priori bound. A line whose reference bound exceeds ε_rel·|c| is `reference_limited`: it is reported and never counted as PASS."

- **Tolerance.** |c_meas − c_pred| ≤ ε_rel·|c_pred| + ε_abs with ε_abs = ε_ref + ε_meas:
  - ε_ref = Σ over the line's components of (|A_t|/L)·`kernels.fir_response_error_bound(h)` for an L/M line; A·`keys_response_error_bound(ν, a)` near a Keys zero; the returned bound of `lagrange_fd_response`, `thiran_response` or `farrow_lagrange_filter` (`return_bound=True`) for single-rate fixtures. No margin: the margin belongs to the tolerance, not to the classification.
  - ε_meas = (round-3 ε_abs) − ε_ref, i.e. the factor-2 margin plus the device-sum bound (`m2_4_mock_converters.device_rounding_bound`, from the device's declared arithmetic), the line-read bound γ_{N+16}·2G·S_x and the brute-force fold bound. The total is unchanged from round 3 (validated: worst ratio 7.9 × 10⁻⁴).
- **Status, decided exactly** by `multirate.per_line_check` (every float input converted to its exact rational value; the inequality decided by two exact squarings, so a boundary case cannot be flipped by rounding; 149 boundary cases agree with 80-digit Decimal, and a float-evaluated decision disagrees on at least one):
  - `pass`: within, and ε_ref ≤ ε_rel·|c_pred|;
  - `reference_limited`: within, and ε_ref > ε_rel·|c_pred| (strict). Reported, counted per class, **never counted as PASS**;
  - `fail`: outside ε_rel·|c_pred| + ε_abs, limited or not;
  - a bin with no predicted line (c_pred = None, an exact zero by construction): |c_meas| ≤ ε_abs, `pass` or `fail`, never limited. A *predicted* line whose float value is 0 is limited by any ε_ref > 0.
- **AC-RS-2 criterion-level rule (new).** PASS iff (a) no line or empty bin has status `fail`, and (b) every *intended* line of every fixture has status `pass`. An intended line that is `reference_limited` means the fixture is outside the usable range: the case is ERROR (`REFERENCE_NOT_CONVERGED` semantics), not PASS. (c) The numbers of `reference_limited` image, alias and folded-image lines are reported per fixture.
- **Consequence on the round-3 templates (S2, predictions only).** A line is certifiable when |c| ≥ ε_ref/ε_rel:

  | Template | lines | certified | `reference_limited` | ε_abs | smallest certifiable \|c\| |
  |---|---|---|---|---|---|
  | `fd_lagrange_L1_M1` | 4 | 4 | 0 | 9.1 × 10⁻¹⁴ | 8.2 × 10⁻⁷ |
  | `poly_3_2_sinc` | 9 | 3 | 6 | 2.5 × 10⁻¹³ | 1.1 × 10⁻⁵ |
  | `poly_2_3_image_on_dc_intended_on_nyquist` | 6 | 3 | 3 | 1.2 × 10⁻¹³ | 6.6 × 10⁻⁶ |
  | `poly_4_1_dc_input_image_on_nyquist` | 11 | 3 | 8 | 3.7 × 10⁻¹³ | 2.8 × 10⁻⁵ |
  | `poly_1_3_decimator_alias_on_dc` | 4 | 3 | 1 | 7.3 × 10⁻¹⁴ | 5.0 × 10⁻⁶ |
  | `poly_160_147_sinc` | 160 | 2 | 158 | 4.5 × 10⁻¹¹ | 1.4 × 10⁻⁴ |
  | `poly_3_2_planned_collision` | 3 | 2 | 1 | 1.8 × 10⁻¹³ | 1.6 × 10⁻⁵ |
  | `playback_keys_rho_7_5` | 15 | 13 | 2 | 9.3 × 10⁻¹⁴ | 1.7 × 10⁻⁶ |
  | `playback_linear_rho_3_8` | 24 | 24 | 0 | 1.2 × 10⁻¹³ | 1.3 × 10⁻⁶ |

  Every intended line is certified, so rule (b) holds on every template. Stopband images of sinc prototypes are `reference_limited`; they are still checked absolutely at ε_abs (7.3 × 10⁻¹⁴ to 4.5 × 10⁻¹¹, i.e. −263 dB to −207 dB re unit amplitude), which exposes every round-3 mutant (excess ≥ 1.4 × 10⁵).
- **Double-double reference** (round-3 open item): not required by any criterion under rule (b). It stays **[open]** for a future criterion that needs relative accuracy of stopband images.

### R2-2 `GUARD_RELATIVE_ACCURACY` (answer to the round-3 decision, M2.4 Q4)

- It stays the module constant 10⁻¹⁰ of `kernels.py`. Every guard record carries `declared_accuracy` = 10⁻¹⁰ × scale and names the constant in `reasons` (test `test_guard_records_carry_the_constant`).
- **Consequence for every criterion:** no AC-RS tolerance may be tighter than 10 × GUARD = 10⁻⁹ relative (C10: the reference ≥ 10× more accurate than the tolerance). ε_rel = 10⁻⁹ of AC-RS-2 is exactly at this limit; every other tolerance is looser (test `test_guard_constant_is_a_module_constant_one_tenth_of_eps_rel`).
- A production test that needs a different accuracy does not change the constant: it declares a looser tolerance or uses an exact reference.

### R2-3 Thiran's criterion is exact (answer to the round-3 decision, M2.4 Q6)

- The stability of LAB-RS-011 and the expected exposure of LAB-RS-N07 are decided by `kernels.thiran_is_stable(N, D)` (criterion D > N − 1 in exact rationals), class *exact*.
- The Schur–Cohn recursion is a cross-check in tests only (AC-RS-1). Round 4 adds the check at the fixture parameters: N = 1…6, D ∈ {N − 1 + 10⁻³, N − ½, N, N + 2} stable and N − 1 − 10⁻³, N − 3/2 unstable, both methods agreeing (`test_thiran_criterion_is_exact_at_the_ac_rs_5_and_n07_fixtures`).
- N07 fixtures must declare D as an exact rational (round-3 finding TH-b: near the singular delay the binary64 representation of a decimal D dominates).

### R2-4 Statistical design (AC-RS-7, AC-RS-8)

**Trial unit and independence.** The binomial model requires independent Bernoulli trials with a common probability.
- Each capture draws its noise from its own stream `SeedSequence(root).spawn(F)[f].spawn(n)[i]` (family f in the fixed order of the generator, capture i). Captures share no noise samples.
- Each capture contributes **exactly one** trial per family: AC-RS-7 "at least one trusted false report in the capture"; AC-RS-8 line coverage: whether the joint 95 % F(2, ν) region of the **designated line** (declared per fixture before generation; the intended line unless the family is about images) covers the true (a, b); latency: the latency interval; ripple: the ripple interval; detection: whether the designated line is detected.
- Several statements from one capture (amplitude *and* phase, several lines) are never pooled into one count.

**AC-RS-7** (S1, unchanged design): n = 2000 per family, Bonferroni α_f = 0.05/6 = 0.00833, pass iff count ≤ 9 (Clopper–Pearson upper bound at 9: 0.00953 < 0.01).
- Size per family at p = 0.01: 0.00484; family-wise ≤ 6 × 0.00484 = 0.0290 (0.0287 for independent families) ≤ α = 0.05.
- Power per family: 1.000 at p = 0.1 %, 0.992 at 0.2 %, 0.916 at 0.3 %, 0.717 at 0.4 %, 0.458 at 0.5 %. Power 0.8 is reached at a true rate of 0.365 %.
- Probability that all six families pass: 0.9997 at 0.1 %, 0.592 at 0.3 %. The criterion therefore needs a converter whose true false-report rate is well below 0.3 %; this is the intended reading of "below 1 % with confidence".

**AC-RS-8 coverage** (S1, unchanged design): n = 2000, band [1874, 1924] (central 99 % at 0.95).
- P(inside | 0.95) = 0.9912; all three families 0.974.
- P(reject) = 0.998 at 0.92, 0.883 at 0.93, 0.267 at 0.94, 0.308 at 0.96, 0.976 at 0.97. Power 0.8 is reached at true coverage 0.9320 and 0.9657.

**AC-RS-8 detection: reference value corrected for the C19 statistic.**
- C19 detects with T = θ̂ᵀΣ̂⁻¹θ̂/2 against F(2, ν), σ̂ from a noise reference (ν = N_ref − 1) or the residual (Satterthwaite ν). In both cases ν is fixed by the design and is declared per fixture.
- Pd = P(F(2, ν; λ) > F_{1−P_FA}(2, ν)), λ = 2·SNR (noncentral F). The round-3 value Q₁(√(2 SNR), √(−2 ln P_FA)) is the ν → ∞ limit.

  | SNR | Pd (ν = 50) | Pd (100) | Pd (1000) | Pd (∞, round 3) | P(outside the ∞ band \| ν = 50) | (\| ν = 100) | (\| ν = 1000) |
  |---|---|---|---|---|---|---|---|
  | 6 dB | 0.1781 | 0.2026 | 0.2271 | 0.2300 | 0.993 | 0.354 | 0.001 |
  | 9 dB | 0.5535 | 0.6049 | 0.6505 | 0.6555 | 1.000 | 0.920 | 0.002 |
  | 12 dB | 0.9493 | 0.9664 | 0.9774 | 0.9784 | 1.000 | 0.530 | 0.001 |
  | 15 dB | 0.99992 | 0.99997 | 0.99999 | 0.99999 | 0.012 | 0.001 | 0.000 |

- **Rule (revision 2).** The band is the central 99.9 % binomial band at Pd(ν) for the fixture's declared ν. Power against Pd − 0.05 at n = 2000: 0.998/0.994/0.988 (6 dB; ν = 50/100/1000) and 0.883/0.894/0.903 (9 dB); 1.000 at 12 and 15 dB. The minimum over the 6 and 9 dB rows is 0.883 ≥ 0.8 (claim PK-DET).
- At the freeze, Pd(ν) is computed by SciPy `ncf` and cross-checked by an independent quadrature of the noncentral F density (requirement on the freeze tool, AC-RS-13).

### R2-5 Seed roots

- Derivation unchanged: root = int(sha256(label).hexdigest()[:16], 16) mod 2⁶³; streams as in R2-4.
- **Reserved, not spent** (re-derived from their labels in S4; all match round 3):

  | Family | Label | Root |
  |---|---|---|
  | negative controls (AC-RS-7) | `DSP-LAB M2.4 pre-registration v1 calibration negative-controls` | 837007940343446286 |
  | line coverage (AC-RS-8) | `DSP-LAB M2.4 pre-registration v1 calibration line-coverage` | 5275324496601373807 |
  | detection (AC-RS-8) | `DSP-LAB M2.4 pre-registration v1 calibration detection` | 4867512506078119994 |
  | latency coverage (AC-RS-8) | `DSP-LAB M2.4 pre-registration v1 calibration latency-coverage` | 4394108686856909906 |
  | ripple coverage (AC-RS-8) | `DSP-LAB M2.4 pre-registration v1 calibration ripple-coverage` | 8456843351981038264 |
  | **development (new)** | `DSP-LAB M2.4 pre-registration revision 2 development unit-tests` | 7837581508907984706 |

  The development root is for production unit tests and debugging of noisy cases. It is never evidence for any AC-RS criterion, so calibration roots are never inspected during development.
- **Held-out roots**: `DSP-LAB M2.4 held-out <family> <freeze commit, 40 hex digits>`, unknown until the freeze.
- **Checked against** (S4; 0 collisions, all six distinct): the complete spent list of checkpoint 18 (2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408, 424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201, 1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35, 8688658170942165211, 1309319215251134699, 569177142998195345, 3476959494557341653) and the twelve reserved M2.5 roots (`docs/M2_5_PREREGISTRATION.md` §5).
- Round 4 spent no root: every round-4 computation is deterministic.

### R2-C Per-criterion package

Each entry gives: **Sample** (n), **Power** (stochastic: computed; deterministic: the minimum detectable effect, MDE, i.e. the smallest defect exposed with certainty), **Tolerance** and its derivation, **Conditioning** (certified range of each reference used), **Independence** (which reference computes the expected value, and why it cannot share a defect with the production code), **Mutations** (mutant → test; "production-time" for mutants of code that does not exist yet), **Seeds**.

Reference-independence rules that apply to every criterion:
- every reference module imports only NumPy, the standard library and other reference modules (S6: 0 forbidden imports in `kernels`, `multirate`, `folding`, `convergence`; enforced by `test_reference_independence.py` and the per-module whitelist tests);
- `analysis/*` never imports `dsp_lab.reference` (enforced); `signals/resamplers.py` never imports `analysis`, `reference`, an FFT or SciPy (specified, `docs/M2_4_PRODUCTION_INTERFACE.md` §3);
- the production derivations named in `docs/M2_4_PRODUCTION_INTERFACE.md` §2 differ from the reference derivations named below.

#### R2-C1 AC-RS-1 Reference library on three platforms
- **Sample.** Every item of the M2.4 reference test files: 612 at `aed465a` (`test_reference_kernels.py` 385, `_conditioning` 47, `_validation` 58, `test_reference_multirate.py` 77, `_round4` 23, `test_m2_4_mock_converter_fixtures.py` 19, `test_reference_independence.py` 3), on three platforms.
- **Power.** Deterministic, exhaustive. MDE: any value outside its own a-priori bound on any platform (bounds: γ_k-type rounding bounds under `FLOATING_POINT_MODEL`).
- **Tolerance.** Each item's own a-priori bound; 0 outcome differences. Derivation: R3.1 (bounds 9.6–112× the measured errors).
- **Conditioning.** Fixtures inside `round3_conditioning.json` (12 claims) and S3.
- **Independence.** Second computations: exact rationals, 60–80-digit Decimal, SciPy (tests only).
- **Mutations.** 28 round-2 mutants, the round-3 mutants (R3.6 table), round 4: float-evaluated per-line decision, relative-only tolerance, `reference_limited` counted as pass, limitation on the total ε_abs (`test_reference_multirate_round4.py`). Mapped in S5 (31 entries, 0 missing).
- **Seeds.** None (fixed fixture generator 20261202 for the round-2 Farrow fixture, not evidence).

#### R2-C2 AC-RS-2 Exact component map (route B)
- **Sample.** Every bin 0…N/2 of every deterministic fixture of LAB-RS-001…014 (all lines and all empty bins).
- **Power.** Deterministic. MDE of one line: ε_rel + ε_abs/|c|. At the largest line of every template ≤ 1.09 × 10⁻⁹ relative (claim PK-MDE ≤ 10⁻⁸); at the smallest line 1.0 × 10⁻⁹ to 3.3 × 10⁻⁴ (S2). Round-3 mutants exceed the tolerance by ≥ 1.4 × 10⁵.
- **Tolerance.** ε_rel = 10⁻⁹ (= 10 × GUARD, R2-2); ε_abs = ε_ref + ε_meas (R2-1). Statuses and criterion-level rule: R2-1.
- **Conditioning.** `fir_response` certified to 10⁻¹⁰ relative to Σ|h| for 129, 1281 and 2561 taps (γ_{len+8} ≤ 2.9 × 10⁻¹³, S3); deep stopbands: `reference_limited` (R2-1 table).
- **Independence.** Expected lines: `kernels.lm_image_components` (direct-sum DTFT with exact phase reduction) folded by `folding.predicted_lines` (brute force) *and* the C16 zone reflection; bins by `multirate.tone_output_bins`. Production: least-squares line estimates (`analysis/lines.py`) and `analysis/folding.py`.
- **Mutations.** Wrong (cyclic) and mirrored image index, missing 1/L, missing conjugation, power sum (validation and `test_mutation_lm_components_is_detected`); unfolded-bin and conjugation-flag mutants (`test_mutation_tone_output_bins_are_detected`); per-line-decision mutants (round 4); equivalent mutants identified (5). Production-time: fold at fs_in instead of fs_out, dropped component.
- **Seeds.** None.

#### R2-C3 AC-RS-3 Prototype recovery (route A)
- **Sample.** Every tap of every route-A fixture.
- **Power.** Deterministic. MDE: one ulp of one tap (bitwise criterion for direct-sum mocks); γ_{L_h}Σ|h| per tap for a device with internal scaling.
- **Tolerance.** Coverage = 1 exactly; ĥ = h bitwise. Derivation: one non-zero product by 1.0 per output sample (REF-PROTO).
- **Conditioning.** Exact integer arithmetic; no range limit.
- **Independence.** `multirate.prototype_index` (j = nM − k₀L) and `recover_prototype`. Production: branch-wise polyphase decomposition from the impulse captures (interface §2.2), a different derivation of the same identity.
- **Mutations.** k₀L sign (`test_mutation_prototype_index_sign_is_detected`); spacing S ≢ 1 (mod M) and too short (`test_mutation_spacing_not_one_mod_m_or_too_short_is_detected`); branches in the wrong order (N03 template, `test_n03_branch_order_defect_is_rejected_per_line`).
- **Seeds.** None.

#### R2-C4 AC-RS-4 Certified band figures
- **Sample.** Every declared band of LAB-RS-001…006.
- **Power.** Deterministic. MDE: a band figure off by more than `certificate_max_gap_db` = 0.01 dB, or a refined extremum outside the certificate.
- **Tolerance.** Refined ≤ certificate; gap ≤ 0.01 dB (round 2: 0.0087 dB on design 1; the gap is dominated by E₀); mutual enclosure of production and reference certificates.
- **Conditioning.** `certified_power_bound` maps onto `ConvergenceRecord` (R3.5); a certificate with `accepted = False` makes the case ERROR.
- **Independence.** Reference: Taylor–Bernstein enclosure from direct-sum derivatives. Production: FFT-based derivative sums with their own rounding term, Brent refinement.
- **Mutations.** Grid maximum only, remainder omitted, Bernstein degree omitted (`test_mutation_certified_bound_is_detected`). Production-time: ripple from tones only (KS-3).
- **Seeds.** None.

#### R2-C5 AC-RS-5 Fractional delay, latency and round trips
- **Sample.** LAB-RS-010: N = 1…7, D on [0, N] in steps of ¼ (119 points); LAB-RS-011: N = 1…6, D ∈ {N − 1 + 10⁻³} ∪ 24 points on [N − 7/8, N + 2] (150 points); LAB-RS-012: N = 3, 5, D changing every sample (Weyl sequence on [0, N)); each on 33 frequencies ν ∈ {0, 10⁻⁶, 10⁻³} ∪ [0.01, 0.5]. Round trips: the exhaustive grid of round 3 (3409 cases) and LAB-RS-006.
- **Power.** Deterministic. MDE: device bound + reference bound (both a priori). Reference bounds on these grids (S3): Lagrange response ≤ 2.3 × 10⁻¹⁴; Thiran phase delay ≤ 8.9 × 10⁻¹² relative, group delay ≤ 1.4 × 10⁻¹¹ relative, response ≤ 2.9 × 10⁻¹¹; Farrow ≤ 5.9 × 10⁻¹³ relative.
- **Tolerance.** |measured − reference| ≤ device bound + reference bound; latency: exact rational equality in all four C15 units; round-trip rule: 0 disagreements.
- **Conditioning.** **Certified on the whole declared ranges: 0 `ReferenceNotConverged` in 119 + 150 grid points and two Farrow runs (claim PK-COND).** This closes the round-3 gap for Thiran N = 3, 5, 6.
- **Independence.** Lagrange product formula, Thiran exact rationals and criterion, Farrow exact matrix, `convert_delay` in rationals. Production: the M2.1 transfer estimate (accepted) and route A.
- **Mutations.** Thiran sign, D offset, conjugation; Lagrange centre origin; Farrow monomial variable, one coefficient; float Thiran DC formula; guards and fallback disabled; round-trip single-tap exception and sampling phase; latency unit (all mapped in S5). Production-time: integer-rounded dry/wet compensation (N02).
- **Seeds.** None.

#### R2-C6 AC-RS-6 Defective converters
- **Sample.** N01…N11, each once (11 cases).
- **Power.** Deterministic: each defect is constructed to exceed its named check by construction (plan R4 "expected exposure"). MDE n/a.
- **Tolerance.** 11 of 11 flagged by the named check; each check disabled once must leave its defect unflagged.
- **Conditioning.** N07 by the exact Thiran criterion (R2-3), D exact rational.
- **Independence.** Expected exposures from exact references (N01 A/L exact; N02 |1 − e^{−jω/2}|; N07 `thiran_is_stable`). The defective devices are mutations of the specified fixtures (`tests/analytic/m2_4_mock_converters.py`), not of production code.
- **Mutations.** Each N-fixture is a mutant; N03 template and N07 criterion tested now; the other nine are production-time.
- **Seeds.** None (N10 uses a Weyl sequence).

#### R2-C7 AC-RS-7 False reports on negative controls
- **Sample.** n = 2000 per family, 6 families. **Power.** R2-4 (0.916 at 0.3 %; family-wise size ≤ 0.029).
- **Tolerance.** Count ≤ 9 per family (Clopper–Pearson, α_f = 0.00833). Noise-free versions: 0 reports.
- **Conditioning.** Band-limited periodic resampler: images at rounding level, below ε_abs (R2-1).
- **Independence.** Truth by construction (0 image, alias or anomaly lines).
- **Mutations.** Production-time: P_FA × 10 (must fail on the calibration set); unexplained lines added to image totals.
- **Seeds.** 837007940343446286 (calibration); held-out from the freeze.

#### R2-C8 AC-RS-8 Coverage and detection
- **Sample.** n = 2000 per coverage family (3) and per SNR (4). **Power.** R2-4.
- **Tolerance.** Coverage: [1874, 1924]. Detection: central 99.9 % band at Pd(ν) (R2-4 table).
- **Conditioning.** True values exact (`lm_image_components`, `latency_record`) or certified (`certified_power_bound`).
- **Independence.** Truths from the references; intervals from the production covariance (C18, C19). Pd(ν) from the noncentral F, cross-checked by quadrature at the freeze.
- **Mutations.** Production-time: CRB in place of the estimator covariance (coverage 0.7996 for the Hann fit); known-phase threshold; χ² band with a finite-ν detector (R2-4 shows it is exposed: P(outside) 0.92–1.00 at ν ≤ 100 for 9 dB).
- **Seeds.** 5275324496601373807, 4394108686856909906, 8456843351981038264 (coverage), 4867512506078119994 (detection); held-out from the freeze.

#### R2-C9 AC-RS-9 Collisions
- **Sample.** Every planned collision (LM case 6 of round 1; `poly_3_2_planned_collision`). **Power.** Deterministic; MDE as AC-RS-2.
- **Tolerance.** 100 % flagged `collision_unresolved` with the complete contributor list; amplitudes as AC-RS-2 (coherent sum).
- **Conditioning.** Exact plan (`plan_collisions`); amplitudes as AC-RS-2 (1 of 3 lines `reference_limited` in the template).
- **Independence.** REF-LM-PLAN (integer residues) and the coherent sum of `folding.predicted_lines`.
- **Mutations.** Power sum (`test_mutation_lm_components_is_detected`); collision plan (`test_plan_collisions_finding_f_lm_1`). Production-time: collision not flagged.
- **Seeds.** None.

#### R2-C10 AC-RS-10 Profile separation
- **Sample.** LAB-RS-H04 under P1–P4. **Power.** Deterministic (bitwise identity).
- **Tolerance.** Bitwise-identical measurement records; no recommendation text under P2/P3.
- **Conditioning, independence.** n/a (identity contract, C9).
- **Mutations.** Production-time: a profile that changes a measured value; a recommendation under P2.
- **Seeds.** None.

#### R2-C11 AC-RS-11 Mutation suite
- **Sample.** Every mutant of plan R10, R2.2, round 3 and this revision. **Power.** Deterministic.
- **Tolerance.** 0 unexposed non-equivalent mutants; equivalents listed (6 so far).
- **Mutations.** The S5 map (31 entries, every test present) plus the production-time mutants listed in R2-C2…C10.
- **Seeds.** None.

#### R2-C12 AC-RS-12 No regression
- **Sample.** The full suite; SHA-256 of the accepted evidence and of configuration 4.0.0. **Power.** Deterministic (any byte change).
- **Tolerance.** Full suite passes; every hash unchanged. S7 records the earlier M2.4 result hashes (0 changed).
- **Seeds.** None.

#### R2-C13 AC-RS-13 Records
- **Sample.** The freeze record and each run record. **Power.** Deterministic; each refusal (source mismatch, spent root, second run) demonstrated once on a scratch copy.
- **Tolerance.** Complete. Revision 2 adds two required fields: the declared ν per detection fixture and the independent quadrature check of Pd(ν).
- **Seeds.** The spent-root refusal is demonstrated with a spent root (no new root).

#### R2-C14 AC-RS-14 Performance
- **Sample.** One timing per file. **Power.** n/a. **Tolerance.** < 60 s per file; round 4 measured 0.4–4.3 s per file (load average 0.45). Margin ≥ 14×, so a single timing suffices; a file over 60 s is re-timed twice and reported with all three values.

### Revision log

| Revision | Date | Commit | Change | Data seen before the change |
|---|---|---|---|---|
| 1 (round 3) | 2026-12-02 | `c1e1239`, `555abd1`, documentation commit of round 3 | AC-RS-1…14 proposed | none |
| 2 (round 4) | 2026-12-02 | `aed465a` (code), `bf47598` (design result), this commit | R2-0 items 1–7. No threshold, α, n, SNR or family changed. Superseded round-3 passages marked in place, none deleted | none (no calibration or held-out data exist; design calculations only) |

## Revision 3 (round 5 addendum, 2026-12-08)

| | |
|---|---|
| Status | **Proposal for independent mathematical review.** Still not evaluated: no calibration or held-out population exists, no reserved root has been used, and no criterion is changed after seeing data (there are none). The source is `docs/M2_4_MATHEMATICAL_REVIEW.md` and the round-5 decisions in `docs/MATHEMATICAL_CONTRACTS.md`. Insertions only: Revisions 1 and 2 stand as written except where R3 says "replaces" |
| Not changed | No threshold, α, n, SNR, family or seed. Family-wise α stays 0.05 pending the owner (R3-5) |

- **R3-1 Detection fixtures (decided; adds to AC-RS-8 and R2-C13).** Every AC-RS-8 detection fixture carries a
  noise-reference variance σ̂² estimated from N_ref independent noise-only samples, with ν = N_ref − 1 ≥ 1000. The
  declared ν and the independent quadrature check of Pd(ν) are recorded per fixture (the two fields R2-C13 already
  requires). A detection fixture without such a reference is not evaluated: the case is ERROR, not PASS.
- **R3-2 Group delay (decided reading; open extension).** The AC-RS-5 τ_g clause applies to Thiran and linear-phase
  fixtures only, for which a certified reference exists. For other FIR and Lagrange fixtures τ_g is reported and
  not judged. Adding `kernels.fir_group_delay` as a certified reference would widen the clause by a later revision.
- **R3-3 Round-trip accuracy and rejection figures (proposed additions, [open]).** (a) AC-RS-9 judges the round-trip
  passband magnitude as well as delay, at the AC-RS-2 tolerance. (b) Every AC-RS-2 record reports the measured image
  and alias rejection in dB with its certificate, as fields, without a new threshold. Neither is adopted until the
  independent review answers.
- **R3-4 Certificate gap on deep stopbands ([open]).** The certificate-to-grid gap is 0.0122 and 0.0150 dB on the two
  deepest stopbands against `certificate_max_gap_db` = 0.01 dB. This was observed on designs, not on evaluation data
  (post hoc to the review script, labelled so). Proposed reading: the 0.01 dB limit applies to passbands and to
  stopbands shallower than −100 dB; deeper stopbands report the gap and are judged against the certificate bound
  alone. The limit is not raised.
- **R3-5 Chance failure of a correct system ([owner]).** With the AC-RS-7 rule "count ≤ 9" (size 0.004837 per
  family, family-wise ≤ 0.0290), a correct system fails at least one of the 13 held-out statements with probability
  about 2.9 %. Engineering recommendation: accept; it is the stated risk at α = 0.05.
- **R3-6 Over-detection.** The 15 dB detection band has no power against over-detection. No criterion claims it;
  this is recorded as a stated gap, with the AC-RS-7 false-positive rule as the only control.

| Revision | Date | Commit | Change | Data seen before the change |
|---|---|---|---|---|
| 3 (round 5) | 2026-12-08 | this commit | R3-1 decided; R3-2 decided reading; R3-3, R3-4 proposed; R3-5 for the owner; R3-6 stated gap | none (the R3-4 numbers are design computations, not evaluation data) |


## Revision 4 (freeze candidate, round 9, 2026-12-09)

| | |
|---|---|
| Status | **Freeze candidate for the authorised statistical validation (OWNER-027).** Insertions only: Revisions 1 to 3 stand as written. Committed before the harness `scripts/m2_4/binding_evaluation.py`, the lab cases `runner/cases_m2_4.py` and any rehearsal existed |
| Data seen before the change | **none.** No calibration or held-out population exists, no reserved root has been used, and no rehearsal has been run. The only computation made for this revision is a timing of `component_lines` on the two fixtures of R4-4 with a deterministic Weyl sequence in place of noise (no random number, no statistic read) |
| Not changed | No threshold, α, n, SNR, family, band rule or seed root of Revisions 1 to 3 |
| Decided by | what is already decided: OWNER-025 (family-wise α = 0.05; power 0.80 at n = 2000; the 2.9 % chance failure accepted), OWNER-027 (statistical validation authorised; the binding run is made once by the integration authority), and the round-5, round-7 and round-8 decisions in `docs/MATHEMATICAL_CONTRACTS.md` |
| Production code judged | `analysis/resampling.py` (interface 2.1 to 2.6) and `analysis/lines.py` (C19) under candidate configuration 8.0.0; mocks in `signals/resamplers.py` |

### R4-1 Remaining proposals and open items: decision or explicit exclusion

| Item | Outcome in this revision | Basis |
|---|---|---|
| R3-1 detection fixtures, ν = N_ref − 1 ≥ 1000 | **decided** (unchanged); the fixtures of R4-4 use N_ref = 1001, ν = 1000 | round-5 decision |
| R3-2 group delay | **decided reading** (unchanged): the τ_g clause is judged for Thiran and linear-phase fixtures only; elsewhere τ_g is reported | round-5 decision |
| R3-3 (a) round-trip passband magnitude, (b) image and alias rejection figures | **decided: REPORTED fields, not judged.** No tolerance is attached, and AC-RS-9 and AC-RS-2 are judged exactly as in Revision 2 | round-8 decision; increment 2 |
| R3-4 certificate gap on deep stopbands | **decided: the 0.01 dB limit stands unchanged for every band.** The production certificate meets it (largest gap 0.0069 dB, increment 1, check B4). The proposed reading (no limit below −100 dB) is **not adopted**. The 0.0122 and 0.0150 dB figures were the reference's grid-to-certificate distances; they are not judged by AC-RS-4 | round-7 decision |
| R3-5 chance failure of a correct system | **accepted by the owner** (OWNER-025): family-wise α = 0.05, the 2.9 % chance failure of the AC-RS-7 design accepted | OWNER-025 |
| R3-6 over-detection at 15 dB | **stated gap** (unchanged); no criterion claims it | Revision 3 |
| §2 AC-RS-7 "pass iff count ≤ 9", n = 2000 "proposed" | **decided** as written (power 0.80 at n = 2000 is the owner's choice where n is offered) | OWNER-025 |
| §2 AC-RS-8 n = 2000 per family and per SNR "proposed"; bands | **decided** as written; the detection band is the central 99.9 % binomial band at Pd(ν) of R2-4 | OWNER-025; Revision 2 |
| §2 AC-RS-8 **[open]** detector, SNR definition, covariance | **decided:** `analysis/lines.py` revision 1 (C19) under configuration 8.0.0, as called by `component_lines`. Per-line SNR := λ/2 with λ = θᵀΣ⁻¹θ, Σ the true covariance of the estimator (R2-4: λ = 2·SNR) | C19; Revision 2 |
| §6 libm accuracy assumption for "certified" | **excluded from this evaluation** (not decided here). It stays a stated assumption in every bound record; AC-RS-1 on three platforms is its check | round-2 decision, [open] |
| §6 double-double reference | **excluded**: no criterion needs it (R2-1) | round-3 decision |
| §6 profile entries P1 to P4 for resampling | **excluded**: not defined; AC-RS-10 is not runnable (R4-2) | [open], owner |
| §6 configuration version and keys | **decided for this evaluation:** candidate configuration 8.0.0, unchanged, as the Stage D lab cases use it. It has no M2.4 keys. Every parameter that plan R8 would place in a configuration is passed as an explicit argument and recorded with the result (`grid_cells_per_lobe` = 128, `taylor_order` = 6, `refinement_candidates` = 32, `max_ratio_denominator` = 1000). The default configuration 4.0.0 is untouched | round-7 rule (no configuration change) |
| §6 IIR prototypes; `RESAMPLE_RATIO_UNDETERMINED` | **excluded** (outside AC-RS-4; interface 2.7 does not exist) | Revision 1 |
| §6 device-side a-priori bounds | **decided:** the mocks are float64 direct sums; their bounds are those of `signals/resamplers.py` (`device_rounding_bound`, `farrow_device_bound`, `round_trip_device_bound`; `thiran_device_bound` is labelled provisional by its author) | increments 1 and 2 |
| Error-code registration (`RESAMPLE_*`) | **excluded**: the codes stay module constants | round-7 and round-8 decisions |

### R4-2 Runnable now / not runnable

A criterion is **runnable** when every part of it, as pre-registered, can be evaluated with the production code that
exists. **Partly runnable**: some pre-registered parts can be evaluated and others cannot. **Not runnable**: the
estimator the criterion names does not exist.

Outcome rule (new, restrictive only):
- A not-runnable criterion is **UNEVALUATED**. It is never PASS and never FAIL.
- A partly runnable criterion is never PASS. Each evaluated part is recorded with its own outcome. If an evaluated
  part fails its pre-registered rule, that failure is recorded and stands; otherwise the criterion is
  **UNEVALUATED (partial)**, with the list of parts not evaluated.
- "Missing data never pass" (§1) is kept. Its second half ("FAIL, not SKIP") applied to evidence that should exist;
  for code that does not exist yet the outcome is UNEVALUATED, so that a FAIL always means a measured failure.

| Criterion | Class | Evaluated by | Reason for every part that is not runnable |
|---|---|---|---|
| AC-RS-1 reference library on three platforms | runnable | the binding CI run (three platforms), not the harness | — |
| AC-RS-2 exact component map | **partly** | `validate-lab` (LAB-RS cases) and `test_m2_4_production_increment_1.py` (C1 to C4) | fixtures of LAB-RS-013 (irrational ratio) and LAB-RS-014 (time-varying ratio) need interface 2.7; LAB-RS-005 at full size (160/147, 2561 taps) exceeds `method_defaults.lines.max_lines` = 512 planned bins (increment 1, deviation 8); "consistency with the route-A taps" (R5.2) has no production function |
| AC-RS-3 prototype recovery | runnable (LAB-RS-013 excepted: interface 2.7) | `validate-lab`, increment-1 tests A1, A2 | LAB-RS-013 is not a rational-ratio converter: no route-A fixture exists for it |
| AC-RS-4 certified band figures | runnable | `validate-lab`, increment-1 tests B1 to B6 | — |
| AC-RS-5 fractional delay, latency, round trips | **partly** | `validate-lab`, increment-2 tests F, L, R | LAB-RS-012 with D changing every sample (interface 2.7); the grid points ν = 10⁻⁶ and 10⁻³ lie off every practical bin grid (increment 2, question 7); "measured latency in noise" belongs to AC-RS-8 and has no production interval |
| AC-RS-6 defective converters | **partly** (10 of 11) | `validate-lab`, increment tests | N10: its named status `time_variance_exceeds_frame` needs interface 2.7 (round-8 decision: AC-RS-6 not claimed for N10). "11 of 11" cannot be stated |
| AC-RS-7 false reports on negative controls | **not runnable** | — | the estimator is "production route B **and gate**", counting *trusted* reports. The M2.4 gate conditions (plan R5.9, extension of `runner/measurement_gate.py`) do not exist, so "trusted" is undefined. See R4-3 |
| AC-RS-8 interval coverage and detection | **partly** (5 of 7 statements) | the harness: line coverage; detection at 6, 9, 12, 15 dB | latency coverage: `latency` has no noise interval (increment 2, deferred); ripple coverage: the R5.2 ripple interval has no production function |
| AC-RS-9 collisions | runnable | `validate-lab`, increment-1 test C2 | — (R3-3 (a) is a reported field) |
| AC-RS-10 profile separation | **not runnable** | — | no resampling entries of profiles P1 to P4 and no evaluation layer for M2.4 (H04 under two profiles is deferred) |
| AC-RS-11 mutation suite | **partly** | the test files; the two harness mutants of R4-4 | mutants of code that does not exist (interface 2.7, the gate, the latency and ripple intervals, profiles) cannot be exposed or shown equivalent |
| AC-RS-12 no regression | runnable | the full suite and the evidence hashes on the committed head (integration authority, CI) | — |
| AC-RS-13 records | runnable | the harness (`--freeze`, the refusals) and `tests/analytic/test_m2_4_binding_harness.py` | stimuli are **not archived**: every capture is regenerated exactly from its root and stream index, and the manifest holds one SHA-256 per generated array (stated limitation: about 170 MB of arrays per run are not stored) |
| AC-RS-14 performance | runnable | timings of the M2.4 test files | — |

### R4-3 AC-RS-7: why it is not evaluated, and a design observation (no data)

- The pre-registered quantity is the number of captures with at least one **trusted** false report, through "production
  route B and gate". No M2.4 gate exists. Counting every statistical detection of `component_lines` instead would
  judge a different quantity.
- **Design observation, from the definition of the detector (C19) and configuration 8.0.0, not from data.**
  `measurement_validity.lines.false_alarm_probability` is 0.01 **per fit**, shared by a union bound over the lines of
  the fit. On a noise-only capture with a noise reference, the probability that at least one of the n unplanned bins
  is reported `black_box_anomaly` is therefore close to 0.01 (1 − (1 − 0.01/n)ⁿ ≥ 0.00995 for independent bins),
  and planned image lines add to it. AC-RS-7 tests H₀: p ≥ 0.01 and needs a true rate well below 0.3 % to pass
  (R2-4). An ungated count would thus fail by design (P(count ≤ 9 | p = 0.01) = 0.0048), which says nothing about
  the criterion as written.
- **Consequence.** AC-RS-7 stays UNEVALUATED. The calibration root 837007940343446286 (negative controls) is **not
  used** by the harness and stays reserved. No held-out negative-control root is derived.
- **Reported, not judged (by-product, no extra root).** In every capture of R4-4 the unplanned bins hold no line.
  The harness reports the number of captures with at least one unplanned bin of status `black_box_anomaly`. It is
  not AC-RS-7, has no threshold and enters no outcome.
- **For the integration authority and the owner:** AC-RS-7 needs the gate (R5.9) with a definition of "trusted" under
  which the per-capture rate is far below the detector's own 1 % level, or a reviewed revision of the criterion.

### R4-4 AC-RS-8: the five runnable statements, their fixtures and decisions

Common to both fixtures (declared here, before any capture is generated):
- Converter: `signals.resamplers.mock_polyphase` (float64 direct sum) with a declared Kaiser-windowed-sinc prototype
  h[j] = L·2c·sinc(2cj)·kaiser(n, β), j = −(n − 1)/2 … (n − 1)/2 (the construction of the round-3 templates).
- Capture: one coherent period (settle 0) plus white Gaussian noise of standard deviation σ = 0.05; noise reference:
  N_ref = 1001 further independent samples of the same noise, so ν = 1000 (R3-1). A record whose `nu` is not 1000
  makes the statement ERROR.
- Streams (R2-4): `SeedSequence(root).spawn(F)[f].spawn(n)[i]`, one `Generator(PCG64)` per capture; it draws the
  N_out capture-noise samples first and then the N_ref reference samples (`standard_normal`, scaled by σ).
  Line coverage: its own root, F = 1. Detection: its own root, F = 4, families in the order 6, 9, 12, 15 dB.
- Truth: `reference.kernels.lm_image_components`, folded by the C16 zone reflection of `reference.folding`.
- Production: `plan_converter_stimulus` and `component_lines` with the noise reference; nothing else.
- One trial per capture; n = 2000 per statement.

| | Line coverage (1 statement) | Detection (4 statements) |
|---|---|---|
| Ratio, u | 48 kHz → 72 kHz (L = 3, M = 2), u = 32, N_out = 96 | 48 kHz → 240 kHz (L = 5, M = 1), u = 16, N_out = 80 |
| Prototype | n = 97, β = 10, c = 0.45/3 (the `poly_3_2_sinc` template) | n = 161, β = 10, c = 0.45/5 |
| Tones (input bin, amplitude, phase) | (3, 0.5, 0.3), (5, 0.25, −1.1), (6, 0.125, 2.0) | designated (3, a_SNR, 0.3) and (5, 0.5, −1.1) |
| Planned output bins | 9 | **10**: per-line α = 0.01/10 = 10⁻³, the pre-registered P_FA per line, with configuration 8.0.0 unchanged |
| Weights | `hann` (`method_defaults.lines.weighting`) | `rectangular` (the regressors are orthogonal on the coherent frame, so the C19 statistic is exactly noncentral F(2, ν; λ)) |
| Designated line | the intended line of tone 0 (output bin 3) | the intended line of the designated tone (output bin 3) |
| Trial | covered iff (θ̂ − θ)ᵀĈ⁻¹(θ̂ − θ)/2 ≤ F₀.₉₅(2, ν), with θ̂, Ĉ and ν from the production record (joint region, R2-4) | detected iff the production record says `detected` (status `line_detected`) |
| Rule | count in the central 99 % binomial band at 0.95: **[1874, 1924]** | count in the central 99.9 % binomial band at Pd(ν = 1000), Pd = P(F(2, ν; λ) > F₁₋₁₀₋₃(2, ν)), λ = 2·SNR |

- **Designated amplitude.** a_SNR is chosen so that the true output line c satisfies |c|²·N_out/(4σ²) = SNR
  (= 10^(dB/10)); this is λ/2 for rectangular weights (Σ = (2σ²/N_out)·I). The realised SNR is recomputed from the
  reference value and recorded.
- **Band rule** (as `round3_preregistration_power.py`): [binom.ppf((1 − level)/2, n, p), binom.isf((1 − level)/2, n,
  p)], both ends included. The freeze tool computes Pd(1000) with SciPy `ncf`, cross-checks it by an independent
  quadrature (NumPy only; agreement within 10⁻⁹ required, otherwise the freeze is refused), and records Pd and the
  four bands. Pd(1000) of R2-4: 0.2271, 0.6505, 0.9774, 0.99999.
- **Cross-check of the decision (recorded, not a criterion).** The harness also decides detection itself from the
  record's statistic T and ν (p = sf_F(T/2; 2, ν) < 10⁻³) and records the number of disagreements with the
  production decision. A disagreement is a harness or production defect: the statement is then ERROR.
- **Phases.** *Calibration*: the reserved roots 5275324496601373807 (line coverage) and 4867512506078119994
  (detection). *Held-out*: roots derived at the freeze from `DSP-LAB M2.4 held-out line-coverage <freeze commit>`
  and `DSP-LAB M2.4 held-out detection <freeze commit>`. Every threshold above is fixed here, so calibration cannot
  tune anything: it is run with the same code and rule, and its counts are recorded. **Only the held-out counts
  decide the statements.** An exception in the calibration phase stops the run before a held-out number is drawn.
- **Required mutations (AC-RS-8), evaluated on the calibration captures only**, by re-deciding the same captures
  (no further random number): (m1) the Cramér–Rao covariance (2σ̂²/N_out)·I in place of the production covariance in
  the coverage decision: the calibration count must leave [1874, 1924]; (m2) the known-phase threshold,
  detected iff T > F₁₋₁₀₋₃(1, ν), in the detection decision: the calibration count must leave the band at 6 dB and
  at 9 dB. Each is recorded as exposed or not exposed (AC-RS-11 part). They never touch held-out data.
- **Criterion-level outcome of AC-RS-8.** FAIL if any held-out statement is outside its band; ERROR if a statement
  is ERROR; otherwise **UNEVALUATED (partial)**: 5 of 7 statements evaluated and inside their bands, latency and
  ripple coverage not runnable. It cannot be PASS in this evaluation.
- **Chance failure of a correct system on these five statements** (replaces nothing; R3-5 concerned the 13
  statements including AC-RS-7): at most 0.0088 + 4 × 0.001 = 0.0128 (union bound of the band levels). The freeze
  record holds the exact value.
- **Stated gaps.** The residual-based σ̂ (Satterthwaite ν, no noise reference) is not covered by either fixture;
  image lines are not designated; one ratio per statement.

### R4-5 Evaluation order for what is runnable (§3 restricted)

0. **Freeze check** (harness): the freeze record exists; LF-normalised source hashes, configuration hash and the hash
   of this document equal the record; the tree is clean; no root to be used is spent; no earlier held-out run exists.
1. **AC-RS-12, then AC-RS-1** (integration authority: full suite and evidence hashes on the committed head; binding
   CI on three platforms). A failure stops the evaluation.
2. **AC-RS-13** (harness records and refusals; `test_m2_4_binding_harness.py`). A failure stops the evaluation.
3. Deterministic characterisation, by `validate-lab` (LAB-RS cases) and the two increment test files:
   **AC-RS-3 → AC-RS-4 → AC-RS-2 (parts) → AC-RS-5 (parts) → AC-RS-9**.
4. **AC-RS-6 (10 of 11), then AC-RS-11 (parts)**.
5. **Held-out statistics, once: AC-RS-8** — line coverage, then detection at 6, 9, 12 and 15 dB. The calibration
   phase of the same statements runs immediately before, in the same command. AC-RS-7: UNEVALUATED.
6. AC-RS-10: UNEVALUATED.
7. **AC-RS-14** (reported).

Apart from steps 0 to 2, a failed criterion does not stop later, independent ones. No statement is re-run on
held-out data after a failure.

### R4-6 Freeze record (AC-RS-13) and safety behaviour of the harness

- `--freeze` (clean tree required) writes the record once: the freeze commit; the LF-normalised SHA-256 of
  `analysis/resampling.py`, `analysis/lines.py`, `analysis/folding.py`, `analysis/transfer.py`,
  `signals/resamplers.py`, `reference/kernels.py`, `reference/multirate.py`, `reference/folding.py`,
  `reference/convergence.py`, the harness, this document and the configuration file 8.0.0 (with its index hash and
  the default version); Python, NumPy and SciPy versions; the labels and roots of both phases; the refused roots;
  the fixtures of R4-4 with ν, Pd, the quadrature check and the bands; the table of R4-2.
- The run refuses: a missing freeze record; any hash that differs from it; a dirty tree in binding mode; a reserved
  root without `--binding`; any root recorded as spent (R4-7, and every root recorded by an earlier held-out run);
  an existing held-out marker or result (second run); a trial count other than 2000 in binding mode.
- The held-out marker is written (exclusive creation) before the first held-out number is drawn, so an interrupted
  run cannot be repeated. The result file is written once, by exclusive creation. Calibration results are written
  to a new numbered file on every run and never overwritten (§1: "every run is kept").
- `--rehearsal` runs the identical code path with throwaway roots (R4-7) into `results/m2.4/rehearsal/`. It is
  never evidence for any criterion.

### R4-7 Seed roots: complete list, re-checked (no collision)

Derivation unchanged: root = int(sha256(label).hexdigest()[:16], 16) mod 2⁶³.

**Used by the binding run (reserved until then):** 5275324496601373807 (calibration, line coverage);
4867512506078119994 (calibration, detection); the two held-out roots, unknown until the freeze.

**Reserved and not used by this evaluation:** 837007940343446286 (negative controls, AC-RS-7); 4394108686856909906
(latency coverage); 8456843351981038264 (ripple coverage); 7837581508907984706 (M2.4 development unit tests, never
evidence); the twelve M2.5 roots 1237220207295204858, 1371141928125753100, 3639307289535041094,
3908729496994581303, 705931587789708071, 491674386282860425, 6946862995386537270, 3292170249665418337,
752266532224825752, 2183645625617922479, 7232007805453073452, 6276149275515170723.

**Spent or fixture roots that the harness refuses** (`docs/MATHEMATICAL_CONTRACTS.md`, rounds 2 to 8, and R2-5):
2026120101, 2026120199, 2026120201, 2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408,
424242, 515151, 616161, 8621589100574668733, 202612039001, 6811335227627918038, 20261201, 1716288729057577909,
20261202, 2026120401, 2026120402, 2026120403, 0x4D325F35 (1295146805), 8688658170942165211, 1309319215251134699,
569177142998195345, 3476959494557341653 (R2-5); 6720007954351585845, 6578885290113052349, 7532007681253041688,
4946591704028248134, 1058174003571135471 (round 4); 4369278130279365780, 5357519435059469170,
3264176829999000212 (round 5; the last is the Stage D lab fixture root, derived from its label);
3236298130695892696, 6243691988499733736 (round 6); 5390672648421093896, 2439252599816443446 (round 7);
7750783221241440966, 7840993215975546327 (round 8).

**New in round 9, throwaway, never evidence** (each checked against every root above: no collision; all distinct):

| Use | Label | Root |
|---|---|---|
| rehearsal, calibration analogue, line coverage | `DSP-LAB M2.4 round 9 harness rehearsal (throwaway, never evidence) calibration-analogue line-coverage` | 923852291546843184 |
| rehearsal, calibration analogue, detection | `DSP-LAB M2.4 round 9 harness rehearsal (throwaway, never evidence) calibration-analogue detection` | 852371388743903204 |
| rehearsal, held-out analogue | `DSP-LAB M2.4 round 9 harness rehearsal (throwaway, never evidence) held-out-analogue <family> <freeze commit>` | derived at the rehearsal freeze |
| harness unit tests | `DSP-LAB M2.4 round 9 harness tests (throwaway, never evidence)` | 8808193930090881426 |
| lab-case fixture label (deterministic fixtures; no random number is drawn from it at present) | `DSP-LAB M2.4 lab cases (deterministic fixtures, not statistical evidence)` | 3126500631285872118 |

A test (`test_m2_4_binding_harness.py`) re-reads `docs/MATHEMATICAL_CONTRACTS.md` and both pre-registrations and
fails if an integer of 15 or more digits found there is missing from the harness lists. Roots that other round-9
workstreams derive in parallel are not visible from this branch; the integration authority re-checks at the merge.

| Revision | Date | Commit | Change | Data seen before the change |
|---|---|---|---|---|
| 4 (round 9, freeze candidate) | 2026-12-09 | this commit | R4-1 proposals decided or excluded; R4-2 runnable table and the UNEVALUATED rule; R4-3 AC-RS-7 not runnable; R4-4 fixtures and decisions of the five runnable AC-RS-8 statements; R4-5 order; R4-6 freeze record; R4-7 roots. No threshold, α, n, SNR or family changed | none (one timing with a deterministic sequence; no random number drawn) |


## Revision 5 (draft for independent review: AC-RS-7 with the trusted-detection gate; round 11, 2026-12-09)

| | |
|---|---|
| Status | **Draft, frozen as written, NOT reviewed and NOT in force.** Authority: OWNER-029 ("Progress the proposed trusted-detection gate using alpha_T = 0.001 as a candidate, subject to validation. Retain the existing AC-RS-7 count criterion. Review family-wise error control across planned absent lines and unplanned anomalies. Use unused test roots and freeze the revised specification before binding validation."). Insertions only: Revisions 1 to 4 stand byte-identical above this heading. AC-RS-7 stays **UNEVALUATED** until an independent review accepts this revision and the integration authority makes the binding run |
| Derivation | `docs/M2_4_TRUSTED_DETECTION_GATE.md` (committed before the gate code); it also records the SHA-256 of this section |
| Data seen before the change | the by-product counts of captures with an unplanned anomaly report **at the configured level**: rehearsal 202 of 20 000, binding run 182 of 20 000 (per set of 2000: 15 to 24), `results/m2.4/`. They come from the AC-RS-8 fixtures and other roots. **No capture of the six AC-RS-7 families had been generated when this section was committed**, on any root. No p-value or statistic of an unplanned bin had been recorded anywhere. α_T is taken from R2-4 (pre-data); m from the multiplicity argument of the note (section 3.2); λ_neg from its section 3.4; none from a count |
| Not changed | the AC-RS-7 quantity, the six families, n = 2000 per family, **"pass iff count ≤ 9"**, α = 0.05, α_f = 0.05/6; every AC-RS-8 statement and result; configuration 8.0.0; the detector (C19) and its configured level 0.01 per fit |
| Production code judged | `analysis/resampling.py` (unchanged) and `analysis/resampling_trust.py` revision 1 (the gate; opt-in) |

### R5-1 AC-RS-7: definition of "trusted" (the criterion is unchanged)

- **Test.** A line of one capture that the declared model of the family says holds no component: every unplanned
  bin (m_U tests) and every planned bin declared absent (m_P tests; R5-3 lists them per family).
- **Trusted report.** A test whose production decision is `detected` **and** whose p-value is strictly below
  **α_T/m**, with **m = m_P + m_U** and **α_T = 0.001** per capture. p = P(F(k, ν) > T/k), T and ν from the line
  record, k = 2 (interior) or 1 (DC, Nyquist). One Bonferroni family per capture over both kinds of test and all
  bins: the per-capture false-report probability is at most α_T for every weighting and dependence.
- **Candidate (not trusted).** A detection that does not meet this. Reported, never counted.
- **Not evaluable.** A capture without noise reference or with a withheld decision on a test. In this criterion it is
  an ERROR of the family, never "no report".
- **Quantity (as Revision 1).** Per family, the number of captures with at least one trusted report.
- **Estimator.** `component_lines` (route B) and `resampling_trust.trusted_detections` (the gate). The gate of plan
  R5.9 in `runner/measurement_gate.py` is not required by this statement and is not built.
- **Rule (as Revisions 2 to 4).** Per family, n = 2000: **PASS iff count ≤ 9**. ERROR if any capture raised a
  `MeasurementError`, was not evaluable, carried ν ≠ 1000, or if the harness's own decision (R5-4) disagrees with the
  gate on any capture. AC-RS-7: ERROR if any family is ERROR; otherwise FAIL if any family is FAIL; otherwise PASS.
- **Risks (exact binomial, note section 3.3).** A correct system (rate ≤ α_T) fails a family with probability
  ≤ 4.58 × 10⁻⁵ and any of the six with probability ≤ 2.75 × 10⁻⁴. A system with a trusted false-report rate of 1 %
  or more passes a family with probability ≤ 0.004837 (size; family-wise ≤ 0.0290), as in R2-4.
- **Stated cost.** A real unplanned line is trusted with probability 0.80 at an SNR 0.6 to 1.0 dB higher than the
  SNR at which it is detected with probability 0.80 (note section 5). Detection itself is unchanged.

### R5-2 Parameters fixed

| Parameter | Value | Source |
|---|---|---|
| α_T | 0.001 per capture (candidate) | R2-4; OWNER-029 |
| correction | Bonferroni over m = m_P + m_U tests of the capture | note 3.1 |
| λ_neg ("declared absent") | predicted λ = \|c_pred\|²·N_out/(2σ²) ≤ 10⁻⁴, c_pred from `reference.kernels.lm_image_components` with the C16 zone reflection | note 3.4 (provisional) |
| n, limit | 2000 per family; count ≤ 9 | Revisions 1 to 4 |
| noise | white Gaussian, σ = 0.05; noise reference N_ref = 1001 independent samples, ν = 1000 | R3-1, R4-4 |
| weights, settle | `rectangular`; 0 | exact null law (note 2); the default `hann` is covered by the Bonferroni bound only (stated gap) |
| configuration | candidate 8.0.0, unchanged | R4-1 |
| streams | `SeedSequence(root).spawn(6)[f].spawn(2000)[i]`, f in the order of R5-3; one `Generator(PCG64)` per capture drawing the N_out capture-noise samples first, then the N_ref reference samples | R2-4, R4-4 |

### R5-3 The six negative-control fixtures

Input rate 48 kHz. Tones are (input bin, amplitude, phase in rad) of the coherent input period N_in = M·u.
`kaiser_sinc(L, n, β, c)` is the prototype construction of R4-4.

| f | Family | Ratio, u, N_out | Converter (clean capture) | Tones | Planned bins | Declared absent (m_P) | m_U | m |
|---|---|---|---|---|---|---|---|---|
| 0 | identity | 1/1, 64, 64 | y = x | (5, 0.5, 0.3), (11, 0.25, −1.1) | 5, 11 | none (0) | 31 | 31 |
| 1 | integer delay | 1/1, 64, 64 | y[n] = x[(n − 7) mod 64] | as 0 | 5, 11 | none (0) | 31 | 31 |
| 2 | single-rate linear filter declared 1/1 | 1/1, 64, 64 | `mock_fd(x, h)`, h = `kaiser_sinc(1, 9, 5.0, 0.25)` (9 taps) | as 0 | 5, 11 | none (0) | 31 | 31 |
| 3 | noise only | 3/2, 32, 96 | y = 0 | bins 3, 5, 6 declared, amplitude 0 | 3, 5, 6, 26, 27, 29, 35, 37, 38 | all nine (9) | 40 | 49 |
| 4 | exactly band-limited periodic resampler | 3/2, 32, 96 | y[n] = Σ A cos(2π c n/96 + φ): the trigonometric interpolant, every image exactly zero | (3, 0.5, 0.3), (5, 0.25, −1.1), (6, 0.125, 2.0) | as 3 | the six image bins 26, 27, 29, 35, 37, 38 (6) | 40 | 46 |
| 5 | intended tone in the transition band | 3/2, 32, 96 | `mock_polyphase`, prototype `kaiser_sinc(3, 97, 10.0, 0.45/3)` | (29, 0.5, 0.3), (5, 0.25, −1.1) | 3, 5, 27, 29, 35, 37 | the four image bins 3, 27, 35, 37 (4) | 43 | 47 |

- In family 5 the intended line of the transition-band tone is predicted at 0.2305 (−6.7 dB re its input) and is
  not a test. Its images are predicted at λ ≤ 1.5 × 10⁻⁵ ≤ λ_neg. The harness recomputes every predicted λ from the
  reference and refuses to run (ERROR, before any random number) if the declared-absent list differs from this
  table.
- Every m includes the DC and Nyquist bins (k = 1).
- **Deterministic clause (Revision 1).** The noise-free capture of each family, with a noise reference of level σ,
  gives 0 trusted reports and 0 candidates (a unit test, not a statistical statement).

### R5-4 Decisions, cross-check and mutations

- **Trial.** One per capture: trusted iff the gate record says `capture_trusted`.
- **Cross-check (recorded; a disagreement is ERROR).** The harness decides every test itself from the line record
  (`detected`, T, ν; for k = 2 the closed form p = (1 + T/ν)^(−ν/2), without SciPy) and compares its per-capture
  decision with the gate's.
- **Phases.** As R4-4: the calibration phase on the reserved root, then the held-out phase once; **only the held-out
  counts decide.** Every threshold is fixed here, so calibration tunes nothing.
- **Required mutations (Revision 1), on the calibration captures only, by re-deciding the same captures:**
  (m3) α_T × 10 (the level 0.01 per capture): each family is recorded as exposed iff its count exceeds 9
  (a correct system at the mutated level exceeds 9 with probability 0.995 per family, 0.971 for all six);
  (m4) the gate removed (every detection at the configured level counted): exposed iff the count exceeds 9.
  A family not exposed is a finding for AC-RS-11; it changes no verdict.
- **Reported, not judged.** Per family: the number of captures with at least one detection at the configured level
  among the tests (candidate or trusted), and the number of candidate-only captures. No band is attached.

### R5-5 Seed roots this revision would use (none is used by this draft)

| Use | Label | Root | State |
|---|---|---|---|
| calibration, negative controls | `DSP-LAB M2.4 pre-registration v1 calibration negative-controls` | 837007940343446286 | **reserved, unused, unspent** (R2-5, R4-3, R4-7); to be used once, by the integration authority, in the binding run |
| held-out, negative controls | `DSP-LAB M2.4 held-out negative-controls <freeze commit, 40 hex digits>` | unknown until the freeze of the reviewed revision | does not exist yet |

- The latency and ripple roots 4394108686856909906 and 8456843351981038264 stay reserved and are not used.
- The calibration roots 5275324496601373807 and 4867512506078119994 and the held-out roots of the Revision 4 binding
  run are spent by that run and are never reused.
- A binding run of this revision needs its own freeze record and its own output directory: the Revision 4 binding
  directory is complete and is never written again.

### R5-6 Exploratory validation E-T1 (registered here, before its script exists; never evidence)

Purpose: check the gate's false-alarm rate in the tail that no committed record covers, and its power at the design
point, through the code path a binding run would use. It decides nothing about AC-RS-7.

- **Roots (new, exploratory; checked against every root in `docs/MATHEMATICAL_CONTRACTS.md`, both pre-registrations
  and both harnesses: no collision).**

  | Part | Label | Root |
  |---|---|---|
  | null | `DSP-LAB M2.4 round 11 trusted-gate exploratory E-T1 null negative-controls (never evidence)` | 4003493905734016557 |
  | planted anomaly | `DSP-LAB M2.4 round 11 trusted-gate exploratory E-T1 planted anomaly (never evidence)` | 2372105274857577282 |

  Both are listed as spent in the harness from this commit on.
- **Null part.** The six fixtures of R5-3 with the streams of R5-2 on the null root, 2000 captures per family
  (12 000). **T1:** the pooled number K of trusted captures lies in **[4, 22]**. This is the central 99 % interval
  of the sum of six Bin(2000, π_f) with the exact π_f of the note (0.00099941 for m = 31; 0.00099939 for m = 49, 46,
  47; mean 11.99; probability inside 0.9947). Power: K falls outside with probability 0.61 if the rate is doubled,
  0.992 if tripled, 0.966 if it is a tenth, and 1 if the gate is missing (rate 0.01).
- **Planted part.** Fixture 0 (identity) plus one line on the unplanned bin 20, phase 0.7 rad, amplitude
  a = σ·√(2·λ₈₀/64) with λ₈₀ = 28.2427 (m = 31, ν = 1000: P(F(2, ν; λ₈₀) > F⁻¹_{α_T/31}(2, ν)) = 0.8000); streams
  `SeedSequence(root).spawn(1)[0].spawn(2000)[i]`. **T2:** the number of captures in which bin 20 is trusted lies in
  **[1540, 1658]**, the central 99.9 % binomial band at 0.80 (probability inside 0.99913). Power: outside with
  probability 0.98 at a true probability 0.75, 0.995 at 0.85, and 1 at 0.918 (the configured level used by mistake).
- **T3 (integrity).** No `MeasurementError`, no capture that is not evaluable, every ν = 1000, no disagreement of
  the cross-check of R5-4, and every trusted capture is also a detection capture.
- **Outcome.** PASS iff T1, T2 and T3; otherwise FAIL, recorded as failed. A correct gate fails by chance with
  probability at most 0.0053 + 0.0009 = 0.0062.
- **Reported, not judged.** The six per-family counts against "≤ 9" (a rehearsal of R5-1, never evidence); the
  configured-level counts; the mutation exposures m3 and m4 on the null captures; run time.
- **Size and run time.** 14 000 captures. `component_lines` was timed on these fixtures with a deterministic Weyl
  sequence in place of noise (no random number, no statistic read): 29 ms per capture for the 1/1 fixtures and 38
  to 41 ms for the 3/2 fixtures, so about 8 to 9 minutes on an idle CPU and at most about 17 minutes at twice that
  under the shared load. n = 2000 per family is the size of the criterion itself; a smaller null part would lose
  the power stated above.
- **Conduct.** One run on a clean committed tree; a start marker is written before the first random number and a
  second run is refused; the result is written once to `results/m2.4/trusted_gate_exploratory/` and committed
  whatever it is.

### R5-7 Open for the reviewer (this draft decides none of them)

α_T = 0.001; one Bonferroni family per capture against one level per fit; λ_neg; "not evaluable" without a noise
reference; rectangular weights in all six fixtures. See the note, section 9.

| Revision | Date | Commit | Change | Data seen before the change |
|---|---|---|---|---|
| 5 (round 11, draft, not in force) | 2026-12-09 | this commit | R5-1 definition of "trusted" (count rule unchanged); R5-2 parameters; R5-3 six fixtures; R5-4 decisions and mutations; R5-5 roots (none used); R5-6 exploratory experiment E-T1 registered | by-product counts at the configured level on the AC-RS-8 fixtures (202 and 182 of 20 000); no capture of the six families; no tail statistic |
