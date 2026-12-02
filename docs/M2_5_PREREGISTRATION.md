# M2.5 pre-registration proposal: acceptance criteria A1–A10 (nonlinear DSP analysis)

**Status: proposal for independent pre-registration review. Nothing here has been evaluated.** No M2.5 production
code, lab case, configuration or fixture generator exists. Authority: independent engineering checkpoint 17, §5
("Submit A1 through A10 for pre-registration review"),
`docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`. Source of the
criteria: `docs/M2_5_IMPLEMENTATION_PLAN.md` R2.4 (proposed acceptance specification), N4 (fixtures), N6 (statistical
validity), N10 (mutations), refined here. Written by the M2.5 workstream, round 3 (branch `research/m2.5-round3`).

After review, and before any calibration, the accepted text is frozen. The freeze record holds the SHA-256 of this
file, of the evaluation scripts and of the analysis modules (the M2.2 cycle-3 procedure). From then on, no threshold,
fixture, sample size or seed may change except through a new, reviewed pre-registration. A failure is reported and is
never relaxed afterwards.

Labels: **[proposal]** is a proposed choice for review; **[open]** is a decision that is not yet possible (§9).

## 1. Conventions used by every criterion

- **Lines.** A line is the cosine-phase complex amplitude c in y = Re{c e^{j2πft}}, with peak |c| (C3, C17).
  Relative harmonic phase ψ_k = arg c_k − k arg c₁; a two-tone product has ψ = arg c − m₁ arg c(f₁) − m₂ arg c(f₂).
  Phases are compared only where they are meaningful (C3): |c_k| ≥ 10⁻⁴|c₁|.
- **Per-line comparison (P13, round-2 decision).** |ĉ − c| ≤ ε_rel|c| + ε_abs, with ε_abs declared and justified per
  criterion and never used to widen another tolerance. The derived phase tolerance is
  δψ_k = 2(ε_rel + ε_abs/|c_k|) + 2k(ε_rel + ε_abs/|c₁|) (first-order propagation, factor 2).
- **Reference adequacy (C10).** A reference value is used only if its declared accuracy is at least 10× below the
  tolerance it is compared with (`convergence.reference_adequate`). Exact references count as accurate to rounding
  (≤ 4ε|c|). Converged references carry a shared `ConvergenceRecord`; for M2.5 these are mapped from
  `QuadratureRecord`, one record per line. Kink and jump classes use closed forms or certified bounds only (P6).
- **Folding.** Every fixture line is placed by `reference/folding.py`: exact rational folding, with coherent collision
  summation and conjugation for negative residuals. For an infinite series (a clip or a quantiser) sampled with N
  points per coherent record, the orders mN ± k alias onto order k. Their sum is bounded by the certified
  `kink_trapezoid_error_bound(V, N, k)` for kinks, or by `bounded_variation_trapezoid_error_bound` for jumps. Call that
  bound α_k.
- **Statistics.** Rates use exact binomial Clopper–Pearson (CP) intervals (C8: exact). Coverage criteria use
  family-wise α = 0.05 with Bonferroni over the m families of the criterion: a family passes iff the two-sided CP
  interval at level 1 − 0.05/m contains 0.95. False-positive criteria use the one-sided 95 % CP upper bound against
  1 % in each family. Detection criteria use the two-sided CP interval at level 1 − 0.05/m around the theoretical Pd
  (Marcum-Q for the unknown-phase χ²₂ threshold; M2.3 R5). Every acceptance region and power figure below comes from
  `scripts/research/m2_5/round3_preregistration_numbers.py` → `results/research/m2_5/round3_preregistration_numbers.json`.
- **Noise.** White Gaussian noise, with σ known to the fixture generator and never passed to the analyser. The
  analyser estimates noise from inter-harmonic bins or a noise-only capture (N5.3; C6), with stated degrees of
  freedom. Coloured noise is **[open]** (contract open item).
- **Layers (C9).** A1–A9 evaluate the measurement layer only: values, uncertainty and validity statuses. No
  criterion evaluates a profile verdict. A10(c) checks that the measurement layer is profile-independent.

## 2. Heritage DSP Protection Policy: intentional distortion versus defects

(`docs/governance/HERITAGE_DSP_PROTECTION_POLICY.md`; plan N13 and R2.4.)

- Fixtures are of two disjoint kinds, kept in separate result tables:
  - **characteristic fixtures** (class I): a declared model, such as a quantiser (H-NL-01), a character clip or a
    biased tanh drive (H-NL-02), a sampler-era quantiser with input clipping (H-NL-03), or any F-NL fixture. The
    criterion is that the measurement **agrees with the declared model** within its tolerance or interval. A large
    THD is not a failure, and no criterion rewards less distortion;
  - **defect fixtures** (class D): D-NL-01…06, each a stated deviation from a declared model. The criterion is that
    the deviation is **exposed** (A6, A7).
- No criterion recommends oversampling, ADAA, more bits or a flatter curve. Any such change to a protected engine is a
  protected change needing owner approval (policy §4). The measured values of a class-I fixture are reported in full.
  The evaluation layer (integration authority) classifies a match as "intentional DSP characteristic".
- The round-3 sweep rules (fade, band edges, exact τ_k evaluation, DC removal; plan "Round 3") constrain the
  laboratory stimulus and its evaluation only. They are never requirements on a device.

## 3. Proposed production module boundary (refined from R2.4)

Each production module computes from captured samples only. It never imports `dsp_lab.reference` (C13; enforced by
`tests/analytic/test_reference_independence.py`), and it never issues a verdict.

| # | Module (proposed) | Responsibility | Depends on | Reference used in acceptance | Criteria |
|---|---|---|---|---|---|
| 1 | `analysis/nonlinear_lines.py` | per-order lines with CI (through M2.3 `analysis/lines.py`); ψ_k; limited-order THD; full-order THD with a tail status; THD+N with noise separation (N5.3) | M2.3 `lines.py` (Stage B), `analysis/folding.py`, `analysis/spectrum.py` | `chebyshev_*`, `clip_*`, `staircase_*`, `tanh_saturation_coefficients`, `harmonic_*`, `full_order_thd` | A1, A2, A3 |
| 2 | `analysis/imd.py` | two-tone products per (m₁, m₂) with CI, order and status; folds and collisions from `analysis/folding.py` | 1 | `two_tone_products`; `reference/folding.py` | A4 |
| 3 | `analysis/static_curve.py` | harmonic inversion ĝ(x) = Σ b̂_k T_k(x/A); compression G(A); 1 dB point; DC shift against level; decay class. Withheld (`memory_detected`) unless the N5.6 memory tests pass | 1 | per-level b_k; truncation bounds (`harmonic_tail_power`, `coefficient_decay_bound`) | A5 |
| 4 | `analysis/nonlinear_character.py` | parametric fits: clip levels c₊ and c₋, tanh drive and bias, with CI | 3 | closed forms (N3.2, N3.3) | A6 |
| 5 | `analysis/antialias_props.py` | oversampling and ADAA as measured properties: small-signal response, latency, in-band deviation after the measured linear model; the folded residual is handed to M2.3 | 1; M2.4 kernels (declared) | ADAA1 linear response and polynomial lines (round-3 reference addition), `kernels.py` | A7 |
| later | `analysis/bla.py`, `analysis/sweep_harmonics.py` | BLA (N5.5); synchronised-sweep separation under the round-3 sweep rules | 1 | finite-F BLA (cubic only); sweep identities (V4) | **[open]** (not in A1–A10) |
| — | `signals/` additions | synchronised **faded** sweep (a new function; `exponential_sweep` unchanged); coherent two-tone and multitone plans | — | — | A10 |
| — | `runner/cases_m2_5.py`; gate extension (N5.10) | lab cases; validity conditions | 1–5 | — | A8, A10 |

The shared primitives (`lines.py`, `analysis/folding.py`, the gate and the profile layer) belong to M2.3 and the
integration authority. M2.5 writes no parallel implementation of them. M1 `distortion.harmonic-ls` revision 1 stays
unchanged (A2(b), A10).

## 4. Fixtures (truth)

Every truth value is exact (a closed form or rational arithmetic) or converged with a shared record. IDs follow N4.

| ID | Definition | Truth (exactness) |
|---|---|---|
| F-NL-01 | P-c3: x − 0.2x³; P-a3: x + 0.1x² − 0.2x³; P-q5: x − x³/3 + x⁵/5; P-a5: 0.01 + x + 0.05x² − 0.1x³ + 0.02x⁴ + 0.01x⁵. A ∈ {0.1, 0.3, 0.6, 0.9}; φ ∈ {0, 1.3} rad | `chebyshev_cosine_coefficients`, `complex_amplitudes` (exact) |
| F-NL-02 | T₃ and T₅ at A = 1 and ½ | the same (exact) |
| F-NL-03 | hard clip, A = 1: symmetric c ∈ {0.9, 0.5, 0.1}; asymmetric (c₊, c₋) = (0.6, 0.9); one-sided c₊ = 0.3 | `clip_cosine_coefficients` (exact); α_k certified |
| F-NL-04 | tanh(d x) at dA ∈ {0.5, 2, 8}; biased tanh(2(x + 0.3)) − tanh(0.6) | `tanh_saturation_coefficients` (converged; ε_ref ≤ 1e-14 recorded) |
| F-NL-05 | two-tone: bins (263, 331) at N = 4096 (collision-free to order 5, V3) with P-c3, P-q5 and P-a5; the SMPTE-frequency layout (60 Hz + 7 kHz, high tone −12 dB, nearest coherent bins at 48 kHz); the close pair 19 + 20 kHz at 192 kHz (collision-free); the colliding pair 19 + 20 kHz at 48 kHz | `two_tone_products` (exact) + `reference/folding.py` (exact) |
| F-NL-08 | ADAA1 of the identity, of a hard clip in its linear region, and of P-c3 | ADAA1 references (exact) |
| F-NL-09 | 2×, 4× and 8× oversampled tanh and clip with a declared FIR (shared with M2.3) | unfolded lines × declared response (exact taps by direct summation) |
| H-NL-01…03 | 8-bit mid-tread quantiser (coherent and not, with and without TPDF dither); biased tanh and one-pole tanh (tape-like Hammerstein); a 12-bit quantiser after input clipping | `uniform_quantiser_staircase` + `staircase_cosine_coefficients` (exact); clip (exact) |
| D-NL-01…06 | as N4: asymmetric clip declared symmetric; clip 0.45 declared 0.5; ADAA1 without fallback on a held input; ADAA1 with the antiderivative of tanh(2x) applied to tanh(x); an unintended −100 dBc cubic; an uncompensated oversampling delay | as their class-I counterparts |
| controls | as N4: linear gain (3 levels), biquad, FIR, noise only, linear + noise, leakage (non-coherent tone), LFO tremolo, pure (fractional) delay around a memoryless g, aliasing asymmetric clip, impure stimulus | no products (exact) |

Coherent plans: f₀ = c·fs/N with gcd(c, N) = 1, N ∈ {2¹⁴, 2¹⁶}, c ∈ {37, 101}, fs = 48 kHz. For polynomials,
K_max·c < N/2, so no order folds. Clips and quantisers fold, with the alias bound α_k as above. **[proposal]**

## 5. Seeds

- **Rule [proposal].** root = int(SHA-256(label)[:16 hex digits], 16) mod 2⁶³, the M2.6 round-2 rule. The label is
  `"DSP-LAB M2.5 pre-registration proposal (checkpoint 17 section 5) <criterion> <phase>"`. Per-capture seeds come
  from `numpy.random.SeedSequence(root).spawn(...)` per family, in a fixed family order.
- **Roots** (computed by `round3_preregistration_numbers.py`; all distinct; none equal to a spent root):

| Criterion | calibration | held-out |
|---|---|---|
| A3 | 1237220207295204858 | 1371141928125753100 |
| A4 | 3639307289535041094 | 3908729496994581303 |
| A5 | 705931587789708071 | 491674386282860425 |
| A6 | 6946862995386537270 | 3292170249665418337 |
| A8 | 752266532224825752 | 2183645625617922479 |
| A9 | 7232007805453073452 (development mutation runs) | 6276149275515170723 (final mutation exposure) |

- **Spent roots excluded** (checked by the script): the M2.2 roots 2026120101, 2026120199, 2026120201,
  8621589100574668733, 202612039001 and 6811335227627918038; the M2.2 fixed seeds 2026120260, 2026120301,
  2026120310, 2026120330, 2026120390 and 2026120408; M2.3 20261201; M2.4 20261202, 2026120401, 2026120402 and
  2026120403; M2.5 round 1 `0x4D325F35`; M2.6 8688658170942165211 and 1309319215251134699. Roots registered by the
  other workstreams in their round 3 are not known to this branch. The integration authority re-checks at
  integration **[open]**.
- **Use.** No threshold is fitted on calibration data: every threshold is fixed in this document. Calibration runs
  check feasibility and are archived. Each held-out population is generated once, after freeze, by a script that
  refuses to run unless the frozen hashes match, and it is never reused for tuning (directive 15 §6). The round-3 C2
  experiment and the sweep-limits script used no random numbers, so they spent no root.

## 6. Criteria

Each criterion gives (1) the quantity and its estimator, (2) the reference and its exactness class, (3) the threshold
and its justification, (4) the statistical procedure and α, (5) the sample size and its power, (6) the fixtures and
seeds, (7) the required mutations, and (8) its place in the evaluation order (§7).

### A1. Harmonic lines, noise-free

1. **Quantity and estimator.** ĉ_k for k = 0…K (K = the degree for polynomials; K = 41 for clips; K = 31 for tanh;
   K = 25 for quantisers) and ψ̂_k. Estimator: `nonlinear_lines` on a coherent capture, the rectangular-window DFT bin
   of each line (the exact least-squares solution for a coherent plan), through `lines.py`, with C4 scaling (DC
   |X|/N; otherwise 2X/N).
2. **Reference.** F-NL-01/02: exact. F-NL-03: exact closed form, plus the certified alias bound α_k. F-NL-04: converged
   with a shared record. H-NL-01/03: exact staircase, plus the Koksma bound as α_k.
3. **Threshold.** ε_rel = 1e-9 and ε_abs = 1e-13|c₁| + 4α_k + 4ε_ref,k; ψ within δψ_k (§1). Justification: for a
   coherent plan the estimator is exact apart from rounding (≲ 10⁻¹⁴|c₁| for N ≤ 2¹⁶; V1 measured 8.4 × 10⁻¹⁵), so
   1e-9 leaves a margin of more than 10⁴ while still exposing every N10 formula error (each is ≥ 10⁻³ relative). The
   floor 1e-13|c₁| covers lines near zero (P13), and α_k is the aliasing that a sampled infinite series carries by
   construction (V6: 1.3 × 10⁻⁶ rad for an asymmetric clip at N = 8192). C10: ε_ref ≤ 1e-14 ≤ 1e-9/10.
4. **Procedure.** Deterministic. Pass iff every line of every fixture passes (100 %).
5. **Sample size.** The complete fixture grid of §4, not a sample: 4 polynomials × 4 levels × 2 phases × 2 plans, plus
   F-NL-02/03/04 and H-NL-01/03 at 2 phases × 2 plans (about 120 captures and about 2000 lines). No power statement
   applies: there is no sampling.
6. **Fixtures and seeds.** F-NL-01…04, H-NL-01 and H-NL-03 (coherent cases). No seed.
7. **Mutations.** M-A1a amplitude scaling |X|/N for k ≥ 1; M-A1b DC scaled by 2; M-A1c sine phase reported as cosine
   phase (offset π/2); M-A1d ψ_k = arg c_k − arg c₁ (factor k dropped); M-A1e line taken at bin k·c without folding;
   M-A1f conjugation omitted for a folded order. Each must make A1 fail.
8. **Order.** Step 3, first of the deterministic criteria.

### A2. THD and THD+N, noise-free; M1 regression

1. **Quantity and estimator.** Limited-order THD_K and deterministic THD+N_K (the M1 definitions; DC excluded),
   computed from A1's lines. Full-order THD is reported as an *estimate* unless the tail power is known from the
   reference.
2. **Reference.** `harmonic_thd`, `harmonic_thdn`, `full_order_thd` and `harmonic_tail_power`: exact given exact
   lines (clip and quantiser mean squares are closed forms); converged for tanh.
3. **Threshold.** (a) relative error ≤ 1e-9 against the reference at the stated K, with the folded orders inside the
   band removed through α_k; (b) on the coherent F-NL-01 fixtures, the M2.5 THD equals M1
   `distortion.harmonic-ls` revision 1 within the M1 tolerances (a boundary check from N1, not a replacement).
   Justification: as A1, since THD is a smooth function of the lines.
4. **Procedure.** Deterministic. 100 %.
5. **Sample size.** The A1 grid.
6. **Fixtures and seeds.** The A1 fixtures. No seed.
7. **Mutations.** M-A2a THD+N with A² in place of A²/2; M-A2b DC counted as a harmonic; M-A2c full-order THD reported
   without its estimate status.
8. **Order.** Step 3, after A1.

### A3. THD+N with noise: noise separation and its interval

1. **Quantity and estimator.** The noise-subtracted harmonic power P̂_h = P̂_band − P̂_noise,band (N5.3), its 95 %
   interval (χ² of the noise-window sums, with stated degrees of freedom) and its validity status. The value is valid
   only if it exceeds its own upper confidence bound of the noise contribution; otherwise only an upper bound is
   reported.
2. **Reference.** The noise-free P_h from A2 (exact). σ is known to the generator.
3. **Threshold.** (a) interval coverage of P_h is nominally 95 %; (b) bias: |t| ≤ 3.2, with t the mean standardised
   error (P̂_h − P_h)/SE over n trials (the Bonferroni two-sided normal quantile for 18 families); (c) no valid claim in
   a family whose true P_h lies below its noise-limited detection level. Justification: (a) is the definition of the
   interval; (b) excludes a systematic noise over- or under-subtraction.
4. **Procedure.** Coverage: two-sided CP at level 1 − 0.05/18 must contain 0.95. Family-wise type-I error ≤ 0.044.
5. **Sample size.** n = 2000 captures per family. The acceptance region is 1870–1928 covered (0.935–0.964).
   Power to reject a true coverage of 0.92 is 0.994; of 0.93, 0.80; of 0.97, 0.93.
6. **Fixtures and seeds.** 18 families: {P-a3 at A = 0.5, clip c = 0.5, tanh dA = 2} × in-band SNR of the harmonics
   {10, 1, 0.1} × N ∈ {2¹⁴, 2¹⁶}. Roots A3 (calibration, held-out) from §5.
7. **Mutations.** M-A3a noise floor underestimated by 6 dB; M-A3b degrees of freedom taken as 1 per bin instead of 2;
   M-A3c noise not subtracted. Each must fail (a) or (b) in at least one family.
8. **Order.** Step 4.

### A4. Intermodulation (two-tone)

1. **Quantity and estimator.** Every product (m₁, m₂) with |m₁| + |m₂| ≤ Q (Q = the degree): ĉ with CI, order, label
   and status (`collision_unresolved`, `below_noise_floor`). The detection decision uses the unknown-phase threshold
   with a union bound (N5.3).
2. **Reference.** `two_tone_products` (exact rationals), folded by `reference/folding.py` (exact) with coherent
   collision summation.
3. **Threshold.** (a) noise-free, as A1 per product, with ε_abs = 1e-13|c(f₁)|. Every collision-free product is found
   with the correct (m₁, m₂) and order. On the colliding layout, 100 % of colliding lines are reported as
   `collision_unresolved`, with 0 attributions; (b) coverage nominally 95 %; (c) empirical Pd consistent with the
   theoretical Pd.
4. **Procedure.** (a) deterministic, 100 %; (b) two-sided CP at 1 − 0.05/12 containing 0.95; (c) two-sided CP at
   1 − 0.05/4 containing the theoretical Pd.
5. **Sample size.** (b) n = 2000 per family: accept 1871–1927; power 0.995 at a true coverage of 0.92 and 0.82 at
   0.93; family-wise type-I ≤ 0.041. (c) n = 2000 per level, at levels where the theoretical Pd is about 0.2, 0.5, 0.8
   and 0.95: power ≥ 0.97 against Pd shifted by −0.05; type-I ≈ 0.012 per level.
6. **Fixtures and seeds.** F-NL-05. (b): {P-q5, P-a5} × 3 SNRs × 2 layouts = 12 families. (c): one product injected
   at the 4 levels. Roots A4.
7. **Mutations.** M-A4a one-sided factor 2 missing; M-A4b cross-compression ignored in c(f₁); M-A4c conjugation
   omitted for folded products; M-A4d power summation of coincident lines; M-A4e a collision attributed to one label;
   M-A4f signed-normal detection threshold instead of the unknown-phase one.
8. **Order.** (a) step 3; (b) and (c) step 4.

### A5. Static curve and compression

1. **Quantity and estimator.** ĝ(x) = Σ_{k ≤ K} b̂_k(A) T_k(x/A) on |x| ≤ 0.95A (b̂_k real after the memory tests
   pass); G(A) = ĉ₁(A)/A relative to the small-signal gain; the 1 dB point by monotone cubic interpolation of G in dB
   over the stepped levels (−60 to 0 dBFS in 3 dB steps); the DC shift b̂₀(A) − b̂₀(0).
2. **Reference.** Per-level b_k(A) (exact or converged). Truncation bound T_K = Σ_{k>K}|b_k|: 0 for a polynomial with
   K ≥ degree; V/(πK) for kinks (`coefficient_decay_bound`, certified); the record's geometric tail for analytic g.
   The interpolated 1 dB point is computed from the reference G at the same levels, so the comparison isolates the
   measurement. Its interpolation error against the exact root of the reference curve is reported apart.
3. **Threshold.** (a) noise-free: max|ĝ − g| ≤ T_K + 1e-9 max|g|; G per level within A1; 1 dB point within 1e-9
   relative; (b) with noise: CI coverage of the 1 dB point and of G nominally 95 %. Justification: the Chebyshev
   identity is exact on [−A, A] (N5.4), so the only errors are truncation (bounded) and measurement (A1).
4. **Procedure.** (a) deterministic; (b) two-sided CP at 1 − 0.05/6 containing 0.95.
5. **Sample size.** (b) n = 2000 per family: accept 1873–1925; power 0.997 at 0.92 and 0.86 at 0.93; family-wise
   type-I ≤ 0.039.
6. **Fixtures and seeds.** {P-c3, tanh d = 2, clip c = 0.5} × 2 noise levels = 6 families. The memory tests must
   report `memory_not_detected` first; otherwise the curve is withheld and that capture counts as a failure of (a).
   Roots A5.
7. **Mutations.** M-A5a slope assumed equal to the order; M-A5b b̂_k taken in sine phase; M-A5c truncation bound
   omitted; M-A5d curve not withheld when memory is detected (exposed with a Hammerstein fixture).
8. **Order.** (a) step 3; (b) step 4.

### A6. Clipping and saturation parameters; defect exposure

1. **Quantity and estimator.** ĉ₊, ĉ₋ (clip levels), d̂ and β̂ (tanh drive and bias) with 95 % CIs, from least squares
   of the N3.2 and N3.3 forms on the measured b_k over levels.
2. **Reference.** The declared fixture parameters (exact). Model values from the closed forms (exact) or the record
   (converged).
3. **Threshold.** (a) CI coverage nominally 95 % on class-I fixtures; (b) each defect is exposed: for D-NL-01 and
   D-NL-02, the declared value lies outside the 99.9 % CI.
4. **Procedure.** (a) two-sided CP at 1 − 0.05/8 containing 0.95; (b) the one-sided 95 % CP lower bound of the
   exposure rate must be ≥ 0.99.
5. **Sample size.** (a) n = 2000 per family: accept 1872–1926; power 0.996 at 0.92 and 0.84 at 0.93; family-wise
   type-I ≤ 0.038. (b) n = 2000 per defect: at most 12 misses pass; P(pass) is 1.0 at a true exposure of 0.999,
   0.79 at 0.995 and 0.04 at 0.99.
6. **Fixtures and seeds.** (a) 8 families: symmetric clip (c), asymmetric clip (c₊, c₋), one-sided clip (c₊), tanh
   (d), biased tanh (d, β), and the H-NL-02 character clip (c), at SNR 40 dB. (b) D-NL-01 and D-NL-02. Roots A6.
7. **Mutations.** M-A6a symmetric model forced, which must fail (b) on D-NL-01; M-A6b CI from a model without noise
   scaling.
8. **Order.** Step 4.

(Heritage: (a) on H-NL-02 is how a character clip "agrees with its declared model". It is never assessed for
"less clipping".)

### A7. Oversampling and ADAA as measured properties

1. **Quantity and estimator.** The small-signal linear response Ĥ(f) at a low level (M2.1 transfer, periodic),
   latency in samples (C15), the in-band lines after removal of the measured linear part, and the status of the
   folded residual (handed to M2.3, with no distortion claim).
2. **Reference.** ADAA1 linear response e^{−jπν}cos(πν), ν = f/fs, and the exact lines of ADAA1 applied to a
   polynomial (both exact; round-3 reference addition, plan "Round 3"). Declared FIR responses by direct summation of
   the taps (exact; `kernels.py`).
3. **Threshold.** |Ĥ − H| ≤ 1e-9 at every analysed frequency. Latency equal to the declared value within 1e-9
   samples: 0.5 per ADAA1 stage, or the FIR group delay. Lines as A1 against the ADAA1 polynomial lines. D-NL-03:
   reported as NON_FINITE, or as a cancellation error above 1e-6 (V8: 4.2 × 10⁻¹¹ at an increment of 2.4 × 10⁻⁷ with
   no fallback; the held input makes it singular). D-NL-04: in-band deviation ≥ 10× the A1 tolerance. D-NL-06:
   latency reported and no distortion claimed.
4. **Procedure.** Deterministic. 100 %.
5. **Sample size.** The F-NL-08/09 grid (3 kernels × 3 levels × 2 plans; 3 oversampling factors × 2 nonlinearities)
   and the three defects.
6. **Fixtures and seeds.** F-NL-08, F-NL-09, D-NL-03, D-NL-04 and D-NL-06. No seed.
7. **Mutations.** M-A7a ADAA reference without e^{−jπν}cos(πν) (the bare static curve); M-A7b fallback removed;
   M-A7c latency taken as 0.
8. **Order.** Step 3.

(Heritage: no statement that ADAA or oversampling is "better", and no recommendation for a protected engine; N5.9,
N13.)

### A8. Negative controls: false positives

1. **Quantity and estimator.** Per family, the rate of captures with any nonlinear claim: a product or harmonic
   detected, BLA level dependence, `memory_detected` on a memoryless control, or `time_variance_detected` reported as
   nonlinearity.
2. **Reference.** Exact absence: the controls produce no nonlinear products.
3. **Threshold.** False-positive rate < 1 % in every family (N6).
4. **Procedure.** The one-sided 95 % CP upper bound must be below 0.01 in each family.
5. **Sample size.** n = 1000 per family: at most 4 events pass (CP upper 0.0091). P(pass) is 0.996 at a true rate of
   0.1 %, 0.95 at 0.2 %, 0.44 at 0.5 % and 1.5 × 10⁻⁵ at 2 %. (The zero-event design with n = 299 passes only with
   probability 0.74 at 0.1 %, so it is not proposed.)
6. **Fixtures and seeds.** 12 families: linear gain at 3 levels, biquad, FIR, noise only, linear + noise, leakage
   (non-coherent tone), LFO tremolo, pure fractional delay around a memoryless tanh, the aliasing asymmetric clip
   (memory test), and an impure stimulus through a linear device. Roots A8.
7. **Mutations.** M-A8a noise floor −6 dB; M-A8b union bound omitted; M-A8c leakage floor ignored; M-A8d alias floor
   omitted from the memory threshold (exposed by the aliasing clip). Each must raise some family's CP **lower**
   bound above 1 % with n = 1000.
8. **Order.** Step 4, first of the statistical criteria: false claims gate everything else.

### A9. Mutations

1. **Quantity and estimator.** For each mutant, whether at least one pre-registered criterion fails.
2. **Reference.** The unmutated, frozen code passes every criterion. This is a precondition.
3. **Threshold.** 100 % of deterministic mutants exposed. Each statistical mutant is exposed by its criterion's own
   rule.
4. **Procedure.** Source-level mutants are copies of `src/` with one change, run under an isolated `sys.path`: the
   project's `pythonpath = ["src"]` would otherwise shadow the copy (round-2 finding; harness with `-c /dev/null`).
   The mutants are the production list: A1–A8 mutations above plus N10. The reference list is R2.2's ten source
   mutants, plus round 3: the record mapping with shifted orders and acceptance of a failed quadrature (both in
   `tests/analytic/test_reference_nonlinear_round3.py`). A mutant that no criterion can expose is reported with a
   contract-level justification, never claimed as exposed.
5. **Sample size.** All listed mutants. Statistical mutants use the populations of their criterion, regenerated from
   the A9 roots so that mutant runs never touch held-out data.
6. **Fixtures and seeds.** As each criterion. Roots A9.
7. **Mutations.** This criterion is the mutation suite.
8. **Order.** Step 5, on the frozen code after the held-out evaluation.

### A10. Regression, cross-platform equality and profile invariance

1. **Quantity.** (a) the M1, M2.1, M2.2 (and M2.3, if accepted) test suites and baselines; the default configuration
   (4.0.0, CP17 §1); the SHA-256 of protected files; (b) the outcomes of A1–A8 on archived held-out inputs on macOS
   ARM64, Windows x64 and Linux x64; (c) the measurement-layer record of H-NL-01…04 under profiles P1–P4.
2. **Reference.** The accepted baselines and archives (exact equality); per-array SHA-256 of the stored stimuli
   (sweeps and transcendental stimuli stored, LIM-94).
3. **Threshold.** (a) unchanged: every suite passes, the default configuration hash is unchanged, and protected files
   are byte-identical; (b) 0 outcome differences, with values within the stated cross-platform tolerances (LIM-98);
   (c) bit-identical measurement records under every profile. Only verdicts and finding classes may differ.
4. **Procedure.** Deterministic.
5. **Sample size.** The complete suites; the complete held-out archive.
6. **Fixtures and seeds.** The archives of A3–A8. No new seed.
7. **Mutations.** M-A10a a profile that changes a measured value (must fail (c); N10 "profile changes a measured
   value").
8. **Order.** (a) step 2 (the gate before anything else); (b) and (c) step 6.

## 7. Evaluation order and gating

1. Verify the freeze record: hashes of this file, the scripts, the analysis modules and the candidate configuration.
   A mismatch stops the run.
2. A10(a) regression. A failure stops the run.
3. Deterministic accuracy: A1 → A2 → A4(a) → A5(a) → A7. Any failure stops before statistics; no population is
   generated for a code that fails a deterministic criterion.
4. Held-out statistics, each population generated once: A8 → A3 → A4(b, c) → A5(b) → A6.
5. A9 mutation exposure on the frozen code (A9 roots).
6. A10(b) three-platform equality on the archived held-out inputs; A10(c) profile invariance.
7. Report every outcome, failed ones included, with no re-run against held-out data.

## 8. Relation to earlier numbers

- R2.4's tolerances are kept: 1e-9 relative, the 1e-13|c₁| floor, ψ within 1e-9 rad for strong lines (now δψ_k), 95 %
  coverage, CP < 1 % with n ≥ 299. This document adds the alias term α_k and ε_ref in ε_abs, the explicit phase
  propagation, family-wise α with Bonferroni, and sample sizes chosen for power (n = 2000 for coverage; n = 1000 for
  false positives in place of the zero-event design).
- The N6 sweep tolerances (peak 0.01 sample, gain 1e-3) are **not** part of A1–A10. Sweep criteria come with
  `analysis/sweep_harmonics.py` and the round-3 sweep rules **[open]**.

## 9. Open items

- **[open]** M2.3 `analysis/lines.py` covariance and its Stage B acceptance. The intervals of A3–A6 are those of that
  estimator (C18).
- **[open]** Non-coherent line criteria. They are not in A1–A10 and depend on the contract open item on the
  non-coherent window.
- **[open]** Coloured noise: degrees of freedom of the reference-based noise estimate (contract open item). A3 uses
  white noise only.
- **[open]** "Certified" bounds under a libm-accuracy assumption (contract round-2 decision). It affects α_k and
  `coefficient_decay_bound`.
- **[open]** Configuration candidate and keys (N8), after M2.3's 8.0.0. The thresholds here are proposed as
  configuration data, not code.
- **[open]** BLA (F-NL-06), memory power (N5.6), time-variance power (N5.7) and sweep criteria. They are not in A1–A10;
  their false-positive rates are in A8.
- **[open]** IMD named aggregates. No standard conformance is claimed (AES17-2020 and IEC 60268-3 texts not read).
- **[open]** Profile targets for nonlinear quantities (P1–P4) need owner approval. A10(c) checks invariance only.
- **[open]** Roots registered by the other workstreams' round 3 (§5).
- **[open]** Runtime budget (`docs/governance/RUNTIME_POLICY.md`). Estimated scale: about 150 000 captures of
  N ≤ 2¹⁶ in total.

## 10. Reproduction

`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_5/round3_preregistration_numbers.py`
writes `results/research/m2_5/round3_preregistration_numbers.json`, containing the roots, the spent-root check and
every acceptance region and power figure quoted above. It is deterministic and draws no random numbers.
