# M2.5 pre-registration proposal: acceptance criteria A1–A10 (nonlinear DSP analysis)

**Status: proposal for independent pre-registration review. Nothing here has been evaluated.** **Revision 2 (checkpoint 18) is appended at the end; statements it supersedes are marked [Rev. 2: …] below; the round-3 text is kept.** No M2.5 production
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
| F-NL-05 | two-tone: bins (263, 331) at N = 4096 (collision-free to order 5, V3) with P-c3, P-q5 and P-a5; the SMPTE-frequency layout (60 Hz + 7 kHz, high tone −12 dB, nearest coherent bins at 48 kHz); the close pair 19 + 20 kHz at 192 kHz (collision-free) **[Rev. 2: not collision-free at order 5 — (3, 2) folds onto (5, 0) at 95 kHz; amplitudes and phases fixed; R2-2(c), R2-2(k)]**; the colliding pair 19 + 20 kHz at 48 kHz **[Rev. 4: measured at Q = 3 on P-a3 only; a tone is in a collision at Q ≥ 4 and that plan is refused; R4-1]** | `two_tone_products` (exact) + `reference/folding.py` (exact) |
| F-NL-08 | ADAA1 of the identity, of a hard clip in its linear region, and of P-c3 | ADAA1 references (exact) |
| F-NL-09 | 2×, 4× and 8× oversampled tanh and clip with a declared FIR (shared with M2.3) | unfolded lines × declared response (exact taps by direct summation) |
| H-NL-01…03 | 8-bit mid-tread quantiser (coherent and not, with and without TPDF dither); biased tanh and one-pole tanh (tape-like Hammerstein); a 12-bit quantiser after input clipping | `uniform_quantiser_staircase` + `staircase_cosine_coefficients` (exact); clip (exact) |
| D-NL-01…06 | as N4: asymmetric clip declared symmetric; clip 0.45 declared 0.5; **[Rev. 2: D-NL-01 values fixed, R2-2(j); D-NL-05 assigned to A1(D), R2-2(f)]** ADAA1 without fallback on a held input; ADAA1 with the antiderivative of tanh(2x) applied to tanh(x); an unintended −100 dBc cubic; an uncompensated oversampling delay | as their class-I counterparts |
| controls | as N4: linear gain (3 levels), biquad, FIR, noise only, linear + noise, leakage (non-coherent tone), LFO tremolo, pure (fractional) delay around a memoryless g, aliasing asymmetric clip, impure stimulus | no products (exact) |

Coherent plans: f₀ = c·fs/N with gcd(c, N) = 1, N ∈ {2¹⁴, 2¹⁶}, c ∈ {37, 101}, fs = 48 kHz. For polynomials,
K_max·c < N/2, so no order folds. Clips and quantisers fold, with the alias bound α_k as above. **[proposal]** **[Rev. 2: with these plans no order ≤ K folds for any fixture; fold plan P3 added, R2-2(a), R2-2(m)]**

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
   F-NL-02/03/04 and H-NL-01/03 at 2 phases × 2 plans (about 120 captures and about 2000 lines). **[Rev. 2: exact grid 146 captures, 2740 lines; R2-3 A1]** No power statement
   applies: there is no sampling.
6. **Fixtures and seeds.** F-NL-01…04, H-NL-01 and H-NL-03 (coherent cases). No seed.
7. **Mutations.** M-A1a amplitude scaling |X|/N for k ≥ 1; M-A1b DC scaled by 2; M-A1c sine phase reported as cosine
   phase (offset π/2); M-A1d ψ_k = arg c_k − arg c₁ (factor k dropped); M-A1e line taken at bin k·c without folding;
   M-A1f conjugation omitted for a folded order. Each must make A1 fail. **[Rev. 2: M-A1e and M-A1f are not exposable on the round-3 grid; R2-2(a)]**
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
7. **Mutations.** M-A2a THD+N with A² in place of A²/2; **[Rev. 2: defined precisely, R2-2(l)]** M-A2b DC counted as a harmonic; M-A2c full-order THD reported
   without its estimate status.
8. **Order.** Step 3, after A1.

### A3. THD+N with noise: noise separation and its interval

1. **Quantity and estimator.** The noise-subtracted harmonic power P̂_h = P̂_band − P̂_noise,band (N5.3), its 95 %
   interval (χ² of the noise-window sums, with stated degrees of freedom) and its validity status. The value is valid
   only if it exceeds its own upper confidence bound of the noise contribution; otherwise only an upper bound is
   reported.
2. **Reference.** The noise-free P_h from A2 (exact). σ is known to the generator.
3. **Threshold.** (a) interval coverage of P_h is nominally 95 %; (b) bias: |t| ≤ 3.2, with t the mean standardised
   error (P̂_h − P_h)/SE over n trials (the Bonferroni two-sided normal quantile for 18 families); **[Rev. 2: incorrect — that quantile is 2.995; 3.2 is kept with family-wise type-I 0.025; R2-2(d)]** (c) no valid claim in
   a family whose true P_h lies below its noise-limited detection level. **[Rev. 2: superseded by a null-validity rate test, R2-2(e)]** Justification: (a) is the definition of the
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
   M-A4f signed-normal detection threshold instead of the unknown-phase one. **[Rev. 2: M-A4f is exposed by A4(c), not by A8; R2-2(g)]**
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
7. **Mutations.** M-A6a symmetric model forced, which must fail (b) on D-NL-01; **[Rev. 2: superseded — exposed by A6(a), R2-2(h)]** M-A6b CI from a model without noise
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
5. **Sample size.** n = 1000 per family: at most 4 events pass (CP upper 0.0091). **[Rev. 2: family-wise pass probability and design target added, R2-2(i)]** P(pass) is 0.996 at a true rate of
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

---

# Revision 2 (checkpoint 18)

**Status: proposal for independent pre-registration review. Nothing has been evaluated against A1–A10; no M2.5
production code exists.** Authority: independent engineering checkpoint 18, §5 ("Submit the complete A1–A10
pre-registration package for independent review"),
`docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt`. Branch `research/m2.5-round4`.
The round-3 text above (Revision 1) is kept; every statement superseded here is marked inline with **[Rev. 2: …]**.
The review index is `docs/M2_5_PREREGISTRATION_PACKAGE.md`.

**Numbers.** Every number in this revision comes from
`scripts/research/m2_5/round4_preregistration_package.py` → `results/research/m2_5/round4_preregistration_package.json`
(clean-tree run at `13f5176`, result commit `0595322`; deterministic; no random number drawn), or from the round-3
file `round3_preregistration_numbers.json` (unchanged; its SHA-256 is recorded in the new file).

## R2-1. What this revision does

1. States, for every criterion, the seven package items: sample size; power; tolerance with derivation; reference
   independence; mutation coverage; characteristic-versus-defect separation (Heritage); reserved seed roots (R2-3).
2. Corrects round-3 statements that the computation showed to be wrong or incomplete (R2-2). These were found
   before any evaluation; no data exist for A1–A10.
3. Reconciles A1 with the contract's round-3 P13 decision (`reference_limited`), which post-dates the round-3 text
   (R2-2(n)).

## R2-2. Corrections and completions (found by computing the package; no evaluation data)

- **(a) Folding was not exercised.** With the round-3 plans (N, c) = (2¹⁴, 37) and (2¹⁶, 101), no order k ≤ K folds
  for any fixture (0 of 2740 lines; K·c < N/2 even for clips at K = 41). M-A1e and M-A1f could not be exposed.
  **Added plan P3 = (2¹⁴, 1001)** for the non-polynomial fixtures: 582 folded lines, 326 of them conjugated; M-A1e is
  exposed in 18 captures and M-A1f in 9 (all with φ = 1.3 rad; with φ = 0 every line is real and conjugation is
  invisible). gcd(1001, 2¹⁴) = 1, so distinct orders ≤ K never collide.
- **(b) A fixture without a fundamental.** F-NL-02 T_n at A = 1 has c₁ = 0 (T₃(cos u) = cos 3u). ψ_k is then
  undefined and the floor 1e-13|c₁| is 0. Rule: the floor is taken relative to max_k|c_k|, and ψ is not compared for
  that fixture.
- **(c) The 192 kHz close pair is not collision-free at order 5.** 19 + 20 kHz at 192 kHz: the product (3, 2) at
  97 kHz folds onto (5, 0) at 95 kHz. The layout is kept. That line must be reported `collision_unresolved` with 0
  attributions (A4(a)); the collision-free statement holds for Q ≤ 4. The 48 kHz layout has 11 colliding lines.
- **(d) A3(b) threshold justification.** 3.2 is not the Bonferroni quantile for 18 families: that quantile is 2.995
  (Student t, ν = 1999, α = 0.05). The threshold **3.2 is kept**; its per-family type-I error is 0.0014 and the
  family-wise bound 0.025.
- **(e) A3(c) was not testable.** "No valid claim below the detection level" cannot hold with probability 1 under
  noise. **Replaced** by a null-validity rate test: 6 null families (linear gain 1 at the three A3 noise levels ×
  N ∈ {2¹⁴, 2¹⁶}, true harmonic power 0), n = 2000 each; the rate of `valid` THD+N harmonic claims must not exceed the
  nominal 5 % (the one-sided 95 % noise upper bound of N5.3): reject iff the one-sided CP lower bound at level
  1 − 0.05/6 exceeds 0.05.
- **(f) D-NL-05 had no criterion.** Assigned to **A1(D)** (deterministic defect exposure): declared linear gain
  g(x) = x at A = 0.9; actual x + εx³ with the third harmonic at −100 dBc (ε = 4 × 10⁻⁵/A²). Exposure: the k = 3
  line deviates from the declared model by 1.0 × 10⁸ × its tolerance (k = 1: 3.0 × 10⁴).
- **(g) M-A4f.** Under the stated detector model, A8 exposes the signed-normal threshold with probability 0.075 only
  (capture false-claim rate 1.07 %, just above 1 %). A4(c) exposes it with probability 1.0 at each of its four levels
  (Pd 0.2 → 0.388, 0.5 → 0.711, 0.8 → 0.919, 0.95 → 0.986). M-A4f is assigned to A4(c).
- **(h) M-A6a.** A forced symmetric fit of D-NL-01 is biased away from the declared value and may still exclude it,
  so A6(b) is not a reliable exposure. M-A6a is assigned to A6(a) (coverage of c₊ and c₋ on the asymmetric class-I
  family). Its exposure probability needs the estimator's standard error and is checked in the calibration
  feasibility run **[open]**.
- **(i) A8 family-wise.** With 12 families that must all pass, a conforming analyser passes A8 with probability 0.957
  at a true per-capture false-claim rate of 0.1 %, but only 0.52 at 0.2 %. **Design target fixed:** per-capture
  false-claim probability ≤ 1e-3, by a union bound over the M lines tested in a capture (α_line = 1e-3/M).
- **(j) Defect parameters.** D-NL-01: (c₊, c₋) = (0.5, 0.55), declared symmetric c = 0.5. D-NL-02: c = 0.45, declared
  0.5. Δ = 0.05 for both. A6(b) needs per-capture exposure ≥ 0.999, i.e. Δ/SE ≥ z₀.₉₉₉₅ + z₀.₉₉₉ = 6.38, so the
  standard error of ĉ at SNR 40 dB must be ≤ 0.0078. That is a feasibility condition checked at calibration, not a
  fitted threshold.
- **(k) F-NL-05 amplitudes and phases.** A₁ = A₂ = 0.4; φ₁ = 0.4 rad, φ₂ = 1.1 rad (M-A4c needs Im c ≠ 0); the
  SMPTE-frequency layout has the high tone 12 dB below the low tone.
- **(l) M-A2a.** Defined as: the fundamental power taken as |c₁|² instead of |c₁|²/2 (relative THD error
  1 − 1/√2). A consistent A² for every line cancels in the ratio and is not a THD mutant.
- **(m) Plans.** P1 = (2¹⁴, 37), P2 = (2¹⁶, 101), P3 = (2¹⁴, 1001), fs = 48 kHz. Polynomials use P1 and P2; clips,
  tanh and quantisers use P1, P2 and P3; φ ∈ {0, 1.3} rad.
- **(n) A1 and the adopted P13 rule.** The contract's round-3 decision makes a line `reference_limited` (reported,
  never PASS) when its reference bound exceeds ε_rel|c|. Against the closed forms, with α_k the certified alias bound
  of the sampled infinite series:
  - every clip line (147 per plan): α_k = 1.6 × 10⁻⁸ (N = 2¹⁴) and 9.8 × 10⁻¹⁰ (N = 2¹⁶) for every k, above
    1e-9|c_k|;
  - every quantiser line (H-NL-01: 26 per plan; H-NL-03: 25): α_k up to 1.1 × 10⁻² (N = 2¹⁴), larger than most of the
    lines themselves;
  - tanh: 85 of 128 lines per plan, exactly the lines with |b_k| < 10⁻⁵ (where ε_ref = 1e-14 > 1e-9|b_k|): the
    rounding-level even orders of the three unbiased tanh fixtures and the geometric tails;
  - polynomials: none.

  **Proposal.** (1) A1 passes iff every line that is not `reference_limited` passes; `reference_limited` lines are
  reported with their status and counts, never as PASS. (2) For kink and jump fixtures, the binding A1 reference for
  the capture is the **direct-sum sampled DFT** of `reference/folding.py` (`predicted_lines` / `dft_line`: exact
  integer phase reduction, no FFT, no least squares; "exact up to float64 rounding of a direct sum of N terms"). Its
  agreement with the closed form within α_k is a reference self-check, in the reference tests. Quantiser fixtures must
  keep every sample at least 1e-9 (input units) from a threshold, checked by the fixture generator. (3) With (2), the
  closed form + α_k stays the model-level check and the direct sum the implementation-level check. Both are
  independent of the production estimator (different algorithms). This needs the integration authority's decision
  (CQ-R4-2).

## R2-3. Per-criterion package

Notation: "conforming passes all" = probability that an analyser whose true rates equal the nominal ones passes every
family of the criterion. Powers are exact binomial (CP) unless stated. Mutation margins are effect/tolerance on the
exact reference lines of the grid; "exposed" needs at least one line with margin ≥ 10.

### A1. Harmonic lines, noise-free (plus A1(D): D-NL-05)
- **Sample size.** The exact grid (not a sample): 146 captures, 2740 lines, 1176 lines with a meaningful phase
  (|c_k| ≥ 10⁻⁴|c₁|, k ≥ 2). F-NL-01: 64 captures; F-NL-02: 16; F-NL-03: 30; F-NL-04: 24; H-NL-01: 6; H-NL-03: 6.
  A1(D): D-NL-05 at P1 and P2 × 2 phases (4 captures).
- **Power.** Deterministic: no sampling. Detection margin of every listed mutant ≥ 10⁷ on at least one line (below).
- **Tolerance and derivation.** ε_rel = 1e-9; ε_abs = 1e-13·scale + 4α_k + 4ε_ref,k (scale = |c₁|, or max|c_k| if
  c₁ = 0); δψ_k as §1. Rounding of a coherent rectangular DFT is ≲ 10⁻¹⁴|c₁| for N ≤ 2¹⁶ (round-1 V1: 8.4 × 10⁻¹⁵),
  giving ≥ 10⁴ margin; the smallest mutant effect that must be detected exceeds the tolerance by ≥ 10⁷, so the
  tolerance is not tuned to the mutants. C10: ε_ref ≤ 1e-14 ≤ 1e-9/10. Kink and jump fixtures: R2-2(n).
- **Reference independence.** Closed forms (`chebyshev_cosine_coefficients`, `clip_cosine_coefficients`,
  `staircase_cosine_coefficients`: exact), converged quadrature with a shared record (`tanh_saturation_coefficients`),
  certified α_k (`kink_trapezoid_error_bound`, `bounded_variation_trapezoid_error_bound`), and the direct-sum sampled
  DFT of `reference/folding.py` (R2-2(n)). None uses an FFT or a least-squares fit; `nonlinear.py`, `folding.py` and
  `convergence.py` import only NumPy, the standard library and the reference package (static scan in the JSON;
  enforced by `tests/analytic/test_reference_independence.py`).
- **Mutation coverage.** M-A1a: 146 captures exposed, max margin 5.0 × 10⁸; M-A1b: 50 captures (fixtures with DC),
  1.0 × 10⁹; M-A1c: 146, 1.4 × 10⁹; M-A1d: 66 (φ = 1.3), 3.2 × 10⁸; M-A1e: 18 (P3), 1.0 × 10⁹; M-A1f: 9 (P3,
  φ = 1.3), 2.0 × 10⁹. With the round-3 grid M-A1e and M-A1f were not exposable (R2-2(a)).
- **Heritage.** Class I only (F-NL, H-NL-01/03): agreement with the declared model. A1(D) is class D, in a separate
  table; its criterion is exposure, never "less distortion".
- **Seeds.** None (deterministic).

### A2. THD and THD+N, noise-free; M1 regression
- **Sample size.** The A1 grid: 138 captures (the 8 F-NL-02 captures at A = 1 have no fundamental and no THD).
- **Power.** Deterministic.
- **Tolerance and derivation.** Relative 1e-9 (THD is a smooth function of the lines; A1's derivation). (b) The M1
  tolerances, unchanged (boundary check).
- **Reference independence.** `harmonic_thd`, `harmonic_thdn`, `full_order_thd`, `harmonic_tail_power` (exact given
  exact lines). For (b), the comparison is against M1 `distortion.harmonic-ls` revision 1, an accepted method with
  its own M1 references; it is a regression boundary, not the accuracy reference.
- **Mutation coverage.** M-A2a: 138 captures, margin 2.9 × 10⁸; M-A2b: 50 captures, minimum margin 2.6 × 10⁸;
  M-A2c: structural (the record's status field is checked).
- **Heritage.** Class I. A large THD is reported, never penalised.
- **Seeds.** None.

### A3. THD+N with noise
- **Sample size.** (a), (b): 18 families × n = 2000; (c): 6 null families × n = 2000.
- **Power.** (a) accept 1870–1928 covered; per-family type-I 0.0024, family-wise ≤ 0.044, conforming passes all
  0.957; power 1.000 at true coverage 0.90, 0.994 at 0.92, 0.796 at 0.93, 0.931 at 0.97, 1.000 at 0.98.
  (b) |t| ≤ 3.2 (t on ν = 1999): per-family type-I 0.0014, family-wise ≤ 0.025; power 0.17 / 0.56 / 0.90 at a
  standardised bias of 0.05 / 0.075 / 0.1; bias for power 0.8: 0.090, for 0.95: 0.108. (c) ≤ 124 valid claims of 2000
  pass; P(pass) 0.993 at 5 %, 0.085 at 7 %, 0.0012 at 8 %; conforming passes all 0.957.
- **Tolerance and derivation.** (a) nominal 95 % (the definition of the interval); (b) bias in standard-error units,
  not an absolute power, so it scales with the interval; (c) 5 % is the nominal false-validity rate of the one-sided
  95 % noise bound.
- **Reference independence.** The noise-free P_h is exact from the A2 references; σ is known to the generator and is
  never passed to the analyser.
- **Mutation coverage** (model in the JSON: B = 6800 in-band bins, Gaussian approximation). M-A3a (−6 dB noise
  floor): coverage ≈ 0 in every family, exposure 1.0. M-A3b (dof halved): coverage 0.955 / 0.972 / 0.982 at SNR
  10 / 1 / 0.1, exposure 0.020 / 0.972 / 1.000, so ≈ 1 for at least one family. M-A3c (no subtraction): exposure 1.0.
- **Heritage.** Class I.
- **Seeds.** Reserved A3 roots (R2-4); family order: the 18 families of §6 A3 in the order {P-a3, clip, tanh} ×
  SNR {10, 1, 0.1} × N {2¹⁴, 2¹⁶}, then the 6 null families.

### A4. Intermodulation
- **Sample size.** (a) every product of F-NL-05 (31 products of order ≤ 5 per layout for P-a5); (b) 12 families ×
  n = 2000; (c) 4 levels × n = 2000.
- **Power.** (b) accept 1871–1927; type-I 0.0034 per family, family-wise ≤ 0.041, conforming passes all 0.960; power
  0.995 at 0.92, 0.821 at 0.93, 0.946 at 0.97. (c) accept ranges 356–445, 944–1056, 1555–1644, 1875–1924 at Pd 0.2,
  0.5, 0.8, 0.95; type-I 0.010–0.012 per level; power against Pd ∓ 0.05: 0.9997 / 0.998 (0.2), 0.975 / 0.975 (0.5),
  0.998 / 0.9997 (0.8), 1.000 (0.95 → 0.90); conforming passes all 0.955.
- **Tolerance and derivation.** (a) as A1, ε_abs = 1e-13|c(f₁)|; collisions: R2-2(c). (b) nominal 95 %. (c) the
  theoretical Pd (Marcum-Q of the unknown-phase χ²₂ threshold) is exact for the stated detector.
- **Reference independence.** `two_tone_products` (exact rational multinomial enumeration) and `reference/folding.py`
  zone reflection (exact), independent of the production fold (nearest multiple and conjugation rule).
- **Mutation coverage.** M-A4a: margin 5 × 10⁸ (half amplitude); M-A4b: 5.2 × 10⁷ (P-c3), 5.6 × 10⁷ (P-q5),
  2.3 × 10⁷ (P-a5); M-A4c: 4 folded-and-conjugated products at 192 kHz and 11 at 48 kHz, all exposing (max 1.0 × 10⁹
  and 2.0 × 10⁹); M-A4d: 1 colliding line at 192 kHz (3.7 × 10⁷), 11 at 48 kHz (max 2.7 × 10⁸); M-A4e: structural, on
  the same colliding lines; M-A4f: by A4(c), exposure 1.0 (R2-2(g)).
- **Heritage.** Class I.
- **Seeds.** Reserved A4 roots; family order (b) {P-q5, P-a5} × SNR × layout, then (c) by level.

### A5. Static curve and compression
- **Sample size.** (a) {P-c3, tanh d = 2, clip c = 0.5} at the 21 levels (−60 to 0 dBFS, 3 dB steps) × P1, P2;
  (b) 6 families × n = 2000.
- **Power.** (b) accept 1873–1925; type-I 0.0065 per family, family-wise ≤ 0.039, conforming passes all 0.962; power
  0.997 at 0.92, 0.864 at 0.93, 0.968 at 0.97.
- **Tolerance and derivation.** (a) T_K + 1e-9 max|g| (Chebyshev identity exact on [−A, A]; T_K certified). For the
  clip c = 0.5 at K = 41, T_K = 0.031 (partial sum of V/(πk²) to k = 2 × 10⁵), so omitting it (M-A5c) is exposed with
  margin 6.1 × 10⁷. (b) nominal 95 %.
- **Reference independence.** Per-level closed forms or converged records; `coefficient_decay_bound` (certified).
- **Mutation coverage.** M-A5b: the effect equals M-A1c on b_k (≥ 10⁸); M-A5c: 6.1 × 10⁷; M-A5a and M-A5d:
  structural (the slope model and the withheld status are checked fields; M-A5d needs the Hammerstein fixture).
- **Heritage.** Class I; the memory tests gate the curve (withheld is not a failure of the device).
- **Seeds.** Reserved A5 roots.

### A6. Clipping and saturation parameters; defect exposure
- **Sample size.** (a) 8 families × n = 2000; (b) D-NL-01 and D-NL-02, n = 2000 each.
- **Power.** (a) accept 1872–1926; type-I 0.0047 per family, family-wise ≤ 0.038, conforming passes all 0.963; power
  0.996 at 0.92, 0.843 at 0.93, 0.958 at 0.97. (b) ≥ 1988 exposures of 2000; P(pass) 1.0 at a true exposure of
  0.999, 0.79 at 0.995, 0.038 at 0.99.
- **Tolerance and derivation.** (a) nominal 95 %; (b) 99.9 % CI and the 0.99 lower bound; feasibility needs
  SE(ĉ) ≤ 0.0078 at SNR 40 dB (R2-2(j)).
- **Reference independence.** Declared fixture parameters (exact); model values from closed forms or records.
- **Mutation coverage.** M-A6a: A6(a) (R2-2(h)), exposure probability from the calibration feasibility run
  **[open]**; M-A6b: needs the estimator's noise scaling, **[open]** until the estimator is specified (production
  specification, `nonlinear_character`).
- **Heritage.** (a) class I, including the H-NL-02 character clip (agreement with its declared model); (b) class D,
  separate table.
- **Seeds.** Reserved A6 roots.

### A7. Oversampling and ADAA as measured properties
- **Sample size.** F-NL-08: 3 kernels × 3 levels × P1, P2 (18 captures); F-NL-09: 3 factors × 2 nonlinearities;
  D-NL-03, D-NL-04, D-NL-06.
- **Power.** Deterministic.
- **Tolerance and derivation.** 1e-9 on |Ĥ − H| and on latency (exact references; rounding ≲ 10⁻¹⁴).
- **Reference independence.** `adaa1_linear_response`, `adaa1_polynomial_lines` (exact rational kernels),
  `kernels.py` direct tap sums.
- **Mutation coverage.** M-A7a: |1 − e^{−jπν}cos πν| = 0.0142 at ν = 37/8192 (margin 1.4 × 10⁷) up to 0.913 at
  3001/8192; M-A7b: structural (D-NL-03 → NON_FINITE); M-A7c: margin 5 × 10⁸.
- **Heritage.** F-NL-08/09 class I; D-NL-03/04/06 class D. No statement that ADAA or oversampling is "better".
- **Seeds.** None.

### A8. Negative controls
- **Sample size.** 12 families × n = 1000.
- **Power.** ≤ 4 events pass (CP upper 0.0091). Per family P(pass): 0.9998 at 0.05 %, 0.996 at 0.1 %, 0.948 at
  0.2 %, 0.44 at 0.5 %, 0.029 at 1 % (type-I), 1.5 × 10⁻⁵ at 2 %. All 12 pass: 0.998 at 0.05 %, 0.957 at 0.1 %, 0.52 at
  0.2 % (design target R2-2(i)).
- **Tolerance and derivation.** < 1 % per family (N6); the 1e-3 per-capture design target leaves a factor 10.
- **Reference independence.** Exact absence of products in the controls (no reference computation).
- **Mutation coverage** (per-line Exp(1) statistic, M = 40, α_capture = 1e-3). M-A8a: capture rate 0.947, exposure
  1.0; M-A8b: 0.039, exposure 0.99999; M-A8c (leakage floor) and M-A8d (alias floor): no analytic model, exposure
  measured in A9 development runs **[open]**.
- **Heritage.** Class C (controls), separate table.
- **Seeds.** Reserved A8 roots; family order as §6 A8 item 6.

### A9. Mutations
- **Sample size.** All listed mutants (production list above; reference list R2.2 + round 3: 12 source mutants).
- **Power.** Deterministic mutants: margins above (each ≥ 10⁷ where computed). Statistical mutants: exposure
  probabilities above; mutants marked **[open]** are measured in development runs on the A9 development root before
  freeze and their exposure reported, never assumed.
- **Tolerance and derivation.** 100 % of deterministic mutants exposed; statistical mutants by their criterion's
  rule.
- **Reference independence.** Mutants are run under an isolated `sys.path` (round-2 finding).
- **Mutation coverage.** This criterion.
- **Heritage.** Mutants are code defects of the analyser, never fixtures.
- **Seeds.** Reserved A9 roots (development, final exposure).

### A10. Regression, cross-platform, profile invariance
- **Sample size.** The complete suites and the complete held-out archive.
- **Power.** Deterministic (equality).
- **Tolerance and derivation.** Exact equality (a), (c); (b) LIM-98 cross-platform tolerances.
- **Reference independence.** A10 is a consistency criterion, not an accuracy reference: accuracy is established by
  A1–A8 against independent references; A10 compares the frozen code with its own archived outputs, which is its
  purpose.
- **Mutation coverage.** M-A10a: structural (bit identity of the measurement record).
- **Heritage.** H-NL-01…04 records under P1–P4 are bit-identical; only verdicts may differ.
- **Seeds.** None (archives of A3–A8).

## R2-4. Seeds

- The twelve roots of §5 are unchanged and were re-derived from their labels (all equal to the table, all distinct).
  They were checked against every root of the checkpoint-18 spent list (2026120101, 2026120199, 2026120201,
  2026120260, 2026120301, 2026120310, 2026120330, 2026120390, 2026120408, 424242, 515151, 616161,
  8621589100574668733, 202612039001, 6811335227627918038, 20261201, 1716288729057577909, 20261202, 2026120401,
  2026120402, 2026120403, 0x4D325F35, 8688658170942165211, 1309319215251134699, 569177142998195345,
  3476959494557341653) and the five reserved M2.4 calibration roots: no collision.
- **No new root** is derived, reserved or spent in round 4. The V1b-R1 experiment and the package script are
  deterministic.
- Per criterion: A1, A2, A7, A10: none; A3, A4, A5, A6, A8: calibration and held-out roots of §5; A9: development and
  final-exposure roots of §5. Family spawn order: as listed in R2-3.

## R2-5. Characteristic versus defect fixtures (Heritage policy)

| Table | Fixtures | Criteria | Rule |
|---|---|---|---|
| class I (characteristic) | F-NL-01…05, 08, 09; H-NL-01…03 | A1, A2, A3, A4, A5, A6(a), A7 | agreement with the declared model |
| class D (defect) | D-NL-01, 02 (A6(b)); 03, 04, 06 (A7); 05 (A1(D)) | A1(D), A6(b), A7 | the deviation is exposed |
| class C (control) | the 12 A8 families; the 6 A3(c) null families | A8, A3(c) | no false claim |
| mutants | M-A1a … M-A10a | A9 | the analyser defect is exposed |

Results are reported in four separate tables. No criterion rewards less distortion and none recommends
oversampling, ADAA, more bits or a flatter curve (policy §4).

## R2-6. Evaluation order (changes to §7)

Step 3 becomes A1 → A1(D) → A2 → A4(a) → A5(a) → A7. Step 4 becomes A8 → A3(a, b, c) → A4(b, c) → A5(b) → A6.
Everything else in §7 is unchanged.

## R2-7. Relation to the sweep work

Sweep criteria are still not part of A1–A10. Round 4 ran the pre-registered check V1b-R1
(`results/research/m2_5/round4_v1b_r1_preregistration.md`, result `round4_v1b_r1.json`): the half-sample end-time
hypothesis is ESTABLISHED and the competitor K1 REFUTED on new conditions, so CQ-R3-5 may be proposed for adoption
(plan "Round 4"). Round-3 V1b stays FAILED.

## R2-8. Open items added by this revision

- **[open]** CQ-R4-2: the direct-sum sampled DFT as the binding A1 reference for kink and jump fixtures (R2-2(n)).
- **[open]** Exposure of M-A6a, M-A6b, M-A8c, M-A8d (needs the estimators; measured in A9 development runs).
- **[open]** The calibration feasibility condition SE(ĉ) ≤ 0.0078 (A6(b)).

## Revision log

| Revision | Checkpoint | Commit | Change |
|---|---|---|---|
| 1 | 17 (round 3) | `080d323` | First proposal: A1–A10, roots, acceptance regions and power for coverage, false-positive, detection and exposure designs |
| 2 | 18 (round 4) | this commit | Per-criterion package (seven items each); corrections R2-2(a)–(n); A3(c) replaced; A1(D) added for D-NL-05; plan P3; F-NL-05 amplitudes and phases; defect parameters; A8 design target; reconciliation with the P13 `reference_limited` rule; inline markers on superseded round-3 statements (insertions only; the round-3 text is recoverable exactly by deleting them) |

## Revision 3 (round 5 addendum, 2026-12-08)

**Status:** proposal for independent review. Nothing has been evaluated; no reserved root has been used; no
criterion is changed after seeing data. Sources: `docs/M2_5_ENGINEERING_RECOMMENDATIONS.md`,
`docs/M2_5_C21_CQR42_REVIEW.md`, and the round-5 decisions in `docs/MATHEMATICAL_CONTRACTS.md`. Insertions only.

- **R3-1 Quantiser fixtures (decided).** Every quantiser fixture gets a sample-level check of the quantiser rule
  (mid-rise or mid-tread, as declared) in addition to the closed-form cross-check, which does not distinguish the
  two (16 of 16 cases).
- **R3-2 Capture threshold (proposed; replaces the "floor + 6 dB" wording of N5.3 if adopted).** A line is claimed
  iff |ĉ| > B + s·√(2 ln(M/α_capture)) = B + 4.60 s for M = 40, with B the summed certified bias floors. Every
  non-detection reports A₉₀ = B + 5.79 s. Reason: the "floor + 6 dB" rule has a worst-case false-claim rate of
  1.6 %; the additive rule is bounded by α_capture for every bias phase. Nothing was ever evaluated against N5.3, so
  this is not a retrospective change.
- **R3-3 Mutant and fixture definitions (proposed).**
  - O1: the A6 SNR reference is the output mean square.
  - O2: M-A6b is defined as "σ̂² omitted from the covariance". A mis-scaling of the interval below about 10 % is
    listed as not exposable by A6(a) at n = 2000, and is not claimed.
  - O3: the leakage control uses rectangular weights, a tone at bin 37.5, N = 4096, SNR 40 dB, fundamental not
    jointly fitted. With the fundamental fitted, M-A8c is reported as an equivalent mutant.
  - O4: M-A8d moves to the deterministic, noise-free step. On the pre-registered noisy plans it is not exposable at
    any realistic noise level and is not claimed there.
- **R3-4 C21 (unchanged; extension open).** The end-time convention (ns − ½)/fs stands. The start-time extension
  (−½/fs) is not adopted: check R5-C21-a was REFUTED by its own criterion (7.9 × 10⁻⁹ against 10⁻⁹) and stays so.
- **R3-5 Owner items ([owner]).** Family-wise α = 0.05 (fixes the A8 target 10⁻³ per capture: 12 families at 0.95
  pass-all, bound 1.04 × 10⁻³); power 0.80 at n = 2000 (recommended) or 0.99 at n = 4000; the agreement tolerances
  of profiles P1–P4. No binding experiment starts before these are set and this revision is reviewed.

| Revision | Checkpoint | Commit | Change |
|---|---|---|---|
| 3 | 19 (round 5) addendum, 2026-12-08 | this commit | R3-1 decided; R3-2, R3-3 proposed; R3-4 records the refuted check; R3-5 owner items. No evaluation data exist |

## Revision 4 (freeze candidate, 2026-12-09)

**Status: freeze candidate for independent review. Data seen before the change: none.** No calibration or held-out
population has been generated; no reserved root has been used to draw a number; no criterion below was ever
evaluated in its earlier wording. Authority: OWNER-025 (family-wise α = 0.05; power 0.80 at n = 2000), OWNER-027
(statistical validation authorised; resolve the 19 + 20 kHz conflict before its binding experiment). Insertions
only: the text above is unchanged except for one inline marker in §4 (F-NL-05). α, n, every acceptance region and
every family count are unchanged. Written by the M2.5 workstream, round 9 (branch `work/m2.5-validation`).

### R4-1 F-NL-05, the 19 + 20 kHz pair (decided here; `docs/M2_5_IMD_FIXTURE_RESOLUTION.md`)

- Exact computation (`results/m2.5/imd_fixture_collisions.json`): at 48 kHz the tone (1, 0) shares 19 kHz with
  (3, 1) and the tone (0, 1) shares 20 kHz with (4, 0) for every Q ≥ 4. At 192 kHz no tone collides for Q ≤ 7.
- **The refusal rule of the interface specification §2 is kept** (`NONLINEAR_PLAN_INFEASIBLE`). A tone that shares
  its observed bin with another product cannot be separated from it.
- **Layout rule.** Each two-tone layout is measured at the largest Q ≤ 5 for which no tone is in a collision group
  at any order ≤ Q, on a device polynomial of degree ≤ Q.
- **Revised fixture.** 48 kHz layout: fs = 48 kHz, N = 960, bins 380 and 400, A₁ = A₂ = 0.4, φ = (0.4, 1.1) rad,
  device P-a3, Q = 3. Two colliding lines (9 kHz: (1, 1) with (3, 0); 10 kHz: (2, 0) with (2, 1)) must be
  `collision_unresolved`, contributors listed, 0 attributions. 192 kHz layout: fs = 192 kHz, N = 3840, bins 380
  and 400, Q = 5, polynomials P-c3, P-q5, P-a5 as before; one colliding line ((3, 2) with (5, 0)); (4, 1) at
  Nyquist.
- **Added to A4(a).** `product_plan` on the 48 kHz layout with Q = 4 and with Q = 5 raises
  `NONLINEAR_PLAN_INFEASIBLE`.
- **Superseded counts.** R2-3 "M-A4c: 4 … at 192 kHz and 11 at 48 kHz; M-A4d: 1 … at 192 kHz, 11 at 48 kHz" become:
  M-A4c 3 products at 192 kHz and 1 at 48 kHz (folded, conjugated, not collided); M-A4d and M-A4e 1 line at
  192 kHz and 2 at 48 kHz. R2-2(c) "11 colliding lines" stays a true statement about the plan at Q = 5.
- Not retrospective: the Q ≥ 4 plan at 48 kHz has been refused since the first plan computation of increment 2;
  nothing was ever measured or evaluated on it.

### R4-2 Capture threshold (R3-2 adopted)

- A line is **claimed** iff |ĉ| > B + s·√(2 ln(M/α_capture)), α_capture = 10⁻³ (R2-2(i)). B is the sum of the
  certified deterministic bias bounds at that line (0 for a coherent plan: plan N5.3, "leakage: zero for coherent
  plans"); s is the standard deviation of one component of the line estimate, taken from the `lines.py`
  covariance (`u_amplitude`); M is the number of lines tested for a claim in the capture. For M = 40 the factor is
  4.60. Every non-claim reports A₉₀ = B + s·√λ₉₀, λ₉₀ the non-centrality at which a χ²₂ variable exceeds the
  squared factor with probability 0.9 (5.79 s for M = 40).
- The "floor + 6 dB" wording of plan N5.3 is superseded. Nothing was ever evaluated against it.
- Production: `nonlinear_lines.claim_threshold` takes `rule="additive_union"` as its default; the earlier rule
  stays available as `rule="floor_plus_margin"`. The function stays a pure formula. `measure_harmonics` and
  `measure_products` keep reporting the `lines.py` detection field unchanged (per-capture level 0.01, the 8.0.0
  configuration value); that field is statistical evidence and is **not** the claim of this pre-registration.

### R4-3 Mutant and fixture definitions (R3-3 adopted as written)

O1 (the A6 SNR reference is the output mean square), O2 (M-A6b is "σ̂² omitted from the covariance"; a mis-scaling
below about 10 % is listed as not exposable), O3 (leakage control: rectangular weights, tone at bin 37.5,
N = 4096, SNR 40 dB, fundamental not jointly fitted), O4 (M-A8d moves to the deterministic, noise-free step) are
adopted. They concern A6 and A8, which are not runnable (R4-6); they bind the future evaluation of those criteria.

### R4-4 Profile tolerances

`docs/M2_5_ENGINEERING_RECOMMENDATIONS.md` §2(b) and §4 give the measurement requirement U₉₅ ≤ T/4 and the
structural separations of P1–P4, but **no value of the agreement tolerances T**: those are owner decisions and
have not been made. Consequence: no criterion of A1–A9 uses T (they evaluate the measurement layer only, §1
"Layers"), and A10(c) checks invariance of the measurement record, not a tolerance. No criterion is made
not-runnable by the missing T. Profile verdicts on nonlinear quantities stay outside this pre-registration.

### R4-5 Fixture parameters that the earlier text left open (fixed here, before any data)

These complete the families of A3 and A4; they change no family count, n, α or region. Each is a fixture
parameter, not a threshold. They need the reviewer's confirmation at freeze.

- **Common.** White Gaussian noise σ·`standard_normal(N)` added to the device output; σ is never given to the
  analyser; no noise-only capture is passed (the residual or the inter-harmonic bins give the noise level).
  Phases: calibration and held-out use the same families and the same n (so the regions of R2-3 apply to both).
  Seeds: `SeedSequence(root).spawn(F)` in the family order below, one `default_rng` per family, captures drawn in
  order. A capture for which the analyser raises is counted as not covered (as not valid in A3(c), as not claimed
  in A4(c)), is left out of the A3(b) mean, and is reported by error code.
- **A3(a), A3(b).** Plans P1 = (2¹⁴, 37) and P2 = (2¹⁶, 101), fs = 48 kHz, drive phase 1.3 rad. Devices: P-a3 at
  A = 0.5 (K = 3); hard clip c = 0.5 at A = 1 (K = 41); tanh(2x) at A = 1 (K = 31). Band [20 Hz, 20 kHz] (the band
  of the R2-3 exposure model). `thd_plus_noise(y, fs, f₀, band, K)`. Truth P_h = Σ_{k=2..K}|c_k|²/2 with c_k the
  direct-sum DFT lines of the noise-free samples (`reference/folding.dft_line`, R2-2(n)). "In-band SNR of the
  harmonics" = P_h/(σ²·W_C/N), W_C the weight of the counted band bins (2 per interior bin); values 10, 1, 0.1.
  Covered iff `p_harmonic_interval.low` ≤ P_h ≤ `.high`. Standardised error e = (`p_harmonic` − P_h)/
  `standard_error`; t = mean(e)/(sd(e)/√n). Family order: device {P-a3, clip, tanh} × SNR {10, 1, 0.1} ×
  N {2¹⁴, 2¹⁶} (18).
- **A3(c).** Device y = x at A = 0.5, K = 3, same plans and band; σ equal to that of the P-a3 family with the same
  SNR and N. Event: `valid` is true. Family order: SNR {10, 1, 0.1} × N {2¹⁴, 2¹⁶} (6), spawned after the 18.
- **A4(b).** Layouts: L1 = bins (263, 331), N = 4096, 48 kHz; L2 = the 192 kHz pair of R4-1. (The 48 kHz pair
  cannot carry a degree-5 device under R4-1; the SMPTE-frequency layout stays in A4(a) only.) Q = 5,
  A₁ = A₂ = 0.4, φ = (0.4, 1.1) rad. One designated product per capture: (2, −1) = 2f₁ − f₂ (third order, non-zero
  for both polynomials, interior and not collided in both layouts). SNR = a/s with a the exact |c(2, −1)| and
  s = σ√(2/N); values 20, 10, 5 (inside the a/σ range 3…20 of plan N6, above the low-SNR ratio 3 of
  configuration 8.0.0). Covered iff the reported `amplitude_interval` contains a (the `low_snr` flag is counted
  and reported, not used). Family order: {P-q5, P-a5} × SNR {20, 10, 5} × {L1, L2} (12).
- **A4(c).** Layout L1, device y = x, plus one injected line a·cos(2π·195n/4096 + 0.7) at the bin of (2, −1);
  σ = 10⁻³; Q = 5; M = 29 (the 31 products without the two tones). Claim per R4-2 with B = 0 and s = the reported
  `u_amplitude`. Levels: a/s (s = σ√(2/N)) at which the Marcum-Q probability of exceeding √(2 ln(M/α_capture)) is
  exactly 0.2, 0.5, 0.8, 0.95. Family order: by level, spawned after the 12.

### R4-6 Runnable now / not runnable (against the production code at this revision)

A not-runnable criterion stays **UNEVALUATED**. It is not failed, not passed, and its roots stay reserved and
unused.

| Criterion | Runnable now | With | Reason if not |
|---|---|---|---|
| A1, A1(D) | yes (deterministic) | `measure_harmonics`; lab cases LAB-NL-001, 002 | — |
| A2 (a), (b) | yes (deterministic) | `thd`; M1 `distortion.harmonic-ls`; LAB-NL-003 | — |
| A3 (a), (b), (c) | **yes (statistical)** | `thd_plus_noise`; binding harness | — |
| A4 (a) | yes (deterministic) | `product_plan`, `measure_products`; LAB-NL-004, 005 | — |
| A4 (b), (c) | **yes (statistical)** | `measure_products`, `claim_threshold`; binding harness | — |
| A5 (a) | yes (deterministic) | `level_sweep`, `memory_tests`, `static_curve`, `compression`; LAB-NL-006 | — |
| A5 (b) | **no** | — | the interval of the 1 dB point is `withheld` in `compression` (no estimator of it exists) |
| A6 (a), (b) | **no** | — | `analysis/nonlinear_character.py` does not exist (no `fit_clip`, `fit_tanh`) |
| A7 | **no** | — | `analysis/antialias_props.py` does not exist; no ADAA or oversampled fixture generator |
| A8 | **no** | — | at least four of the twelve families need code that does not exist: the certified leakage floor B (leakage control, O3), a time-variance test (LFO tremolo), a stimulus-impurity floor (impure stimulus), BLA level dependence; the biquad, FIR, noise and delay families have no pre-registered parameters. A partial A8 is not run: all twelve families must pass, and a partial run would spend the A8 roots |
| A9 | **no** (as a criterion) | — | needs every criterion evaluated on the frozen code first; deterministic mutants of A1, A2, A4(a), A5(a) are exposed in the increment tests (37 mutants) and are not re-claimed here |
| A10 (a) | yes (deterministic) | the repository test suites and `validate-lab` | — |
| A10 (b), (c) | **no** | — | (b) needs the held-out archive and three platforms (after the binding run); (c) needs a profile layer for nonlinear records, which does not exist |

### R4-7 Evaluation order (replaces R2-6 for this evaluation; §7 otherwise unchanged)

1. Freeze record verified (hashes of this file, the harness, the analysis and fixture modules, the lab cases and
   configuration 8.0.0). A mismatch stops the run.
2. A10(a): the regression suites and `validate-lab`, run by the integration authority. A failure stops.
3. Deterministic: A1 → A1(D) → A2 → A4(a) → A5(a) (lab cases LAB-NL-001…006, re-run by the harness). Any failure
   stops before any population is generated. A7: UNEVALUATED.
4. Statistics, each population generated once: [A8: UNEVALUATED] → A3 calibration → A3 held-out → A4
   calibration → A4 held-out. [A5(b), A6: UNEVALUATED.]
5. A9, A10(b), A10(c): UNEVALUATED.

**Gating note.** §7 makes A8 the gate of the statistical step. A8 is unevaluated, so the gate is not established.
An A3 or A4 outcome obtained under this revision is recorded as PASS or FAIL of that criterion **with the
qualifier "A8 gate unevaluated"**; it cannot by itself support acceptance of M2.5. Whether to run A3 and A4 now
or to wait for A8 is the integration authority's decision; this revision makes both possible and hides neither.
A calibration outcome is archived and tunes nothing; the binding outcome is the held-out one.

### R4-8 Seed roots (re-checked against `docs/MATHEMATICAL_CONTRACTS.md`, all rounds, and both pre-registrations)

- **Reserved by §5, unchanged, unused:** A3 1237220207295204858 / 1371141928125753100; A4 3639307289535041094 /
  3908729496994581303; A5 705931587789708071 / 491674386282860425; A6 6946862995386537270 / 3292170249665418337;
  A8 752266532224825752 / 2183645625617922479; A9 7232007805453073452 / 6276149275515170723. To be used under
  this revision: the four A3 and A4 roots only.
- **Spent or reserved elsewhere (refused by the harness):** 2026120101, 2026120199, 2026120201, 2026120260,
  2026120301, 2026120310, 2026120330, 2026120390, 2026120408, 424242, 515151, 616161, 8621589100574668733,
  202612039001, 6811335227627918038, 20261201, 1716288729057577909, 20261202, 2026120401, 2026120402, 2026120403,
  0x4D325F35 (1295146805), 8688658170942165211, 1309319215251134699, 569177142998195345, 3476959494557341653
  (the checkpoint-18 list); round 4: 6720007954351585845, 6578885290113052349, 7532007681253041688,
  7837581508907984706, 4946591704028248134, 1058174003571135471; round 5 and 6: 4369278130279365780,
  5357519435059469170, 3236298130695892696, 3264176829999000212 (Stage D lab label); round 7: 6243691988499733736,
  5390672648421093896, 2439252599816443446; round 8: 7750783221241440966, 7840993215975546327; the five M2.4
  calibration roots 837007940343446286, 5275324496601373807, 4394108686856909906, 8456843351981038264,
  4867512506078119994. The M2.4 held-out roots are derived from that workstream's freeze commit and are not known
  here; the integration authority re-checks at freeze.
- **New in round 9 (label roots; never evidence):** 8221971974121053505 = "DSP-LAB M2.5 lab cases (deterministic
  fixtures, not statistical evidence)"; 4075218614699075053 = "DSP-LAB M2.5 binding harness tests (throwaway,
  never evidence)"; 5349649809043244092 = "DSP-LAB M2.5 Revision 4 rehearsal 1 full size (throwaway, never
  evidence)"; 5808521719385462726 = "DSP-LAB M2.5 Revision 4 rehearsal 2 reduced (throwaway, never evidence)".
- **Collisions: none** (all twelve reserved roots distinct; none equal to any root above; the four new roots
  distinct from all of them). The check is repeated by the harness at start and by its tests.

### R4-9 Harness and freeze

`scripts/m2_5/binding_evaluation.py` implements R4-5 and the regions of R2-3 (recomputed from the Clopper–Pearson
rule and compared with the quoted numbers at full n). It refuses a reserved root without `--binding`; in binding
mode it refuses a dirty tree, a missing or mismatching freeze record, a root already recorded as spent, a
reduced sample size, and an existing result file. `--freeze` writes the freeze record once. `--rehearsal` runs the
same code on a throwaway label root and is never evidence. Commands: `docs/M2_5_BINDING_RUN_INSTRUCTIONS.md`.

| Revision | Checkpoint | Commit | Change |
|---|---|---|---|
| 4 | round 9 (OWNER-027), 2026-12-09 | this commit | Freeze candidate. R4-1 F-NL-05 revised (48 kHz pair at Q = 3 on P-a3; refusal kept and tested); R4-2 additive capture threshold adopted; R4-3 O1–O4 adopted; R4-4 no tolerance T exists, no criterion depends on it; R4-5 open fixture parameters of A3 and A4 fixed; R4-6 runnable table (A5(b), A6, A7, A8, A9, A10(b, c) UNEVALUATED); R4-7 order and gating note; R4-8 roots. Data seen before the change: none |

## Revision 5 (A3(b) statistic, freeze candidate, 2026-12-09)

**Status: freeze candidate for independent review. Reserved data seen before the change: none.** No A3 calibration or
held-out population has been generated and no reserved root has been used to draw a number, so no threshold below
was chosen after seeing reserved data. Exploratory data seen: the reduced rehearsal of Revision 4 (throwaway root,
n = 100) and the exploratory experiment E-A3B (`docs/M2_5_A3_BIAS_INVESTIGATION.md`); neither is evidence for a
criterion. Authority: OWNER-029 ("The identified bias in the standardised error must be addressed through a
justified, pre-registered revision. Distinguish estimator bias from bias introduced by estimating the standard
error from the same capture. Validate the revised method before spending reserved binding roots."). Insertions
only: everything above this heading is unchanged. Design note with the derivations and the rejected alternatives:
`docs/M2_5_A3_REVISION_5.md`. Written by the M2.5 workstream, round 11 (branch `work/m2.5-revision5`).

### R5-1 Finding (before any binding data)

The estimator P̂_h is unbiased: E[P̂_h] − P_h = −q·w_T/D exactly for zero-mean white noise, q being the power that
the noise-free capture leaves in the noise bins (0 for P-a3 and tanh; at most 7.3·10⁻⁵ standard errors for the
clip). The standardised error of R4-5, e = (`p_harmonic` − P_h)/`standard_error`, divides by a standard error
computed from the same capture, which is correlated with the error; this alone gives E[e] ≈ −1/sqrt(SNR·W_C)
(−0.027 … −0.0014 in the 18 families). The statement of R2-2(d) and R2-3, "|t| ≤ 3.2: per-family type-I 0.0014,
family-wise ≤ 0.025", is therefore false for the R4-5 statistic: a conforming implementation passes A3(b) with
probability 0.900 per phase, not 0.975. A3(a) and A3(c) are not affected (A3(a): 0.956 against the stated 0.957).

### R5-2 A3(b): cross-capture standardised error (replaces the statistic of R4-5; nothing else changes)

For one A3(a, b) family let i = 0 … m − 1 index, in draw order, the captures for which the analyser returned an
interval (m = n = 2000 when no capture raises; R4-5 "Common" is unchanged: a capture for which the analyser raises is
counted as not covered and is left out of the A3(b) mean). With d_i = `p_harmonic`_i − P_h and
SE_i = `p_harmonic_interval.standard_error`_i, both exactly as returned by `thd_plus_noise`:

> e×_i = d_i / SE_((i + 1) mod m),  t× = mean(e×) / (sd(e×)/√m), sd with m − 1 in the denominator.
>
> **A3(b) passes iff |t×| ≤ 3.2 in each of the 18 families.** A family with m < 2, with sd(e×) = 0, or with a
> non-finite or non-positive SE_i or a non-finite t× fails.

- **What it tests.** E[e×_i] = E[d_i]·E[1/SE_j] (captures i and j ≠ i are independent), so E[e×] = 0 if and only if
  E[P̂_h] = P_h, for any noise law, SNR and W_C: the estimator bias alone. The bias introduced by estimating the
  standard error from the same capture does not enter.
- **Null distribution.** The e×_i are identically distributed, pairwise uncorrelated and 1-dependent; t× is
  asymptotically N(0, 1) and is referred to Student t with 1999 degrees of freedom as in R2-2(d). Per-family type-I
  error 0.0014, family-wise ≤ 0.025; a conforming implementation passes all 18 with probability 0.975 per phase.
- **Power.** Against a real bias of 0.05 / 0.075 / 0.1 true standard errors: 0.17 / 0.56 / 0.90 per family (the
  values of R2-3). **Against a misstated standard error: none.** A constant factor on the standard error cancels
  exactly in t× (and cancelled exactly in the t of R4-5). The size of the standard error is tested by A3(a) only:
  a standard error wrong by ×0.90 / ×0.95 / ×1.05 / ×1.10 is rejected by A3(a) with probability 0.98 / 0.30–0.35 /
  0.16–0.19 / 0.85–0.89 in one family and 1.000 / 0.999 / 0.974 / 1.000 in at least one of 18.
- **Unchanged.** The threshold 3.2; n = 2000; the 18 + 6 families, their order and their streams (R4-5); every
  fixture parameter; A3(a) (region 1870–1928) and A3(c) (≤ 124); the mutations M-A3a, b, c; the evaluation order
  and the gating note of R4-7; the reserved roots, **A3 calibration 1237220207295204858 and A3 held-out
  1371141928125753100, unused**.
- **Reported, not judged.** The R4-5 statistic t = mean(e)/(sd(e)/√m) and mean(e) (expected t −1.21 … −0.06, see
  R5-1); sd(e) of the same-capture standardised errors (expected 1.000 to 1.002; the most sensitive single-family
  indicator of a misstated standard error; no rule is attached to it in this revision).

### R5-3 Harness, validation and freeze

`scripts/m2_5/binding_evaluation.py` computes t× (`t_cross`) and judges A3(b) on it; tests in
`tests/analytic/test_m2_5_revision5.py`. Production analysis code and its defaults are not changed by this
revision. Before any reserved root is used, the revised statistic is validated on new exploratory roots by an
experiment whose rule is committed before its script (`docs/M2_5_A3_REVISION_5.md`, section 5). A reserved root is
used only after this revision has been independently reviewed and the freeze record of R4-9 has been written from
the reviewed tree.

### R5-4 Open for the reviewer

Adopt R5-2, or one of the alternatives of the design note (generator-side standard error; tabulated centring; no
change with pass probability 0.900); whether to add a dispersion rule on sd(e) (per-family power 0.45–0.51 against
a 5 % misstatement of the standard error, at a family-wise type-I cost of 0.025 per phase); the pairing rule.

| Revision | Checkpoint | Commit | Change |
|---|---|---|---|
| 5 | round 11 (OWNER-029), 2026-12-09 | this commit | Freeze candidate. R5-1 finding (same-capture standard error gives E[e] ≈ −1/sqrt(SNR·W_C); P̂_h unbiased); R5-2 A3(b) judged on the cross-capture standardised t×, threshold 3.2, n, families, seeds, A3(a), A3(c) unchanged; R4-5 statistic and sd(e) reported, not judged. Reserved data seen before the change: none |

<!-- end of Revision 5 -->
