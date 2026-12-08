# M2.5 engineering recommendations (round 5, checkpoint 19 §7)

**Status: recommendations for independent review and owner approval. Nothing is adopted, frozen or evaluated against
A1–A10; no pre-registered threshold is changed by this document.** Authority: checkpoint 19 §7
(`docs/governance/reviews/2026-12-02_19_ENGINEERING_DIRECTION_ACCELERATED_PARALLEL_DEVELOPMENT.txt`).

Evidence (both scripts were run once on a clean committed tree; rules committed first in
`results/research/m2_5/round5_preregistration.md`, `9e161d4`):

| Key | Script | Result |
|---|---|---|
| **EXP** | `scripts/research/m2_5/round5_mutation_exposure.py` (`1888acf`) | `results/research/m2_5/round5_mutation_exposure.json` (`51097b2`) |
| **REC** | `scripts/research/m2_5/round5_recommendations.py` (`0df162e`) | `results/research/m2_5/round5_recommendations.json` (`9c0063e`) |

The estimators in EXP are **reference-side prototypes** (no M2.5 production code exists). Notation: s is the standard
deviation of one component (real or imaginary) of a line estimate; for a coherent rectangular fit s = σ√(2/N).
M = 40 lines tested per capture is the package's working figure.

## 1. Mutation exposure for A6 and A8 (task 1)

Prototype for A6: weighted least squares of the closed-form lines b₀…b_K at one level (A = 1, plan P1), line
covariance from `reference/estimators.wls_covariance`, linearised covariance (JᵀWJ)⁻¹. "SNR 40 dB" is taken as noise
variance = 10⁻⁴ × mean square of the noise-free output; **the pre-registration does not define the SNR reference**
(open, item O1).

| Item | Result | Status |
|---|---|---|
| Linearised SE check (R5-MC; root 4369278130279365780; n = 4000) | sd/SE = 0.989 and 0.991 (standard error 0.011); coverage 0.9535 and 0.9508 (standard error 0.0034) | R5-MC-a and R5-MC-b **SUPPORTED** |
| A6(b) feasibility, SE(ĉ) ≤ 0.0078 | SE = 6.4 × 10⁻⁵ (D-NL-01) and 3.8 × 10⁻⁵ (D-NL-02): Δ/SE = 776 and 1325 against the required 6.38; per-capture exposure 1.0. The condition would fail only below about −2 dB SNR | **resolved** (for this prototype and SNR definition) |
| **M-A6a** (symmetric model forced), by A6(a) | on the asymmetric family (0.6, 0.9) the forced fit converges to c* = 0.7349, which is 1960 and 2400 SE from the true levels: coverage 0, exposure 1.0. Exposure stays 1.0 down to an asymmetry of 10⁻⁴ and is lost at 3 × 10⁻⁵ (0.18) | **resolved**: exposed with probability 1.0 |
| M-A6a by A6(b) on D-NL-01 | the forced fit gives c* = 0.5248, still 553 SE from the declared 0.5, so the defect is still "exposed": A6(b) cannot see the mutant | confirms R2-2(h) |
| **M-A6b** (interval without noise scaling) | exposure depends only on r = claimed SE / true SE: 1.0 for r ≤ 0.8 or r ≥ 1.25; below 0.99 for 0.90 < r < 1.12. Reading (i), σ̂² omitted: r = 166, coverage 1.0, exposure 1.0. Reading (ii), all lines given the DC line's wrong variance: r = 1.056 and 1.029, exposure 0.35 and 0.06 | **resolved for reading (i); reading (ii) is not reliably exposable** — the definition must be fixed (O2) |
| **M-A8c** (leakage floor ignored) | needs one tested line whose leakage is ≥ 2.52 s (capture rate ≥ 2.66 %, i.e. ≥ 17 claims of 1000). Tone at bin 37.5, N = 4096, fundamental not in the model: rectangular weights leak −38.9 dBc, exposure 1.0 at every SNR; Hann leaks −104 dBc, exposure ≈ 0 at SNR 40 and 60 dB, 1.0 from 80 dB. If the fundamental is fitted jointly at its exact frequency the leakage bias is exactly 0 and the mutant is **equivalent** (exposure 1.7 × 10⁻¹⁴) | **conditionally resolved**: exposure is 1.0 or ≈ 0 depending on fixture parameters the pre-registration does not fix (O3) |
| **M-A8d** (alias floor omitted from the memory phase test) | the exact phase deviation of the sampled asymmetric clip is 1.4 × 10⁻⁵ rad at N = 2¹⁴ and 7.4 × 10⁻⁸ rad at 2¹⁶, always inside the certified floor. Against noise it is invisible at SNR 40 dB: mutant capture rate 0.001 = the design rate. Exposure ≥ 0.99 needs SNR ≥ about 140 dB at N = 2¹⁴ (not reached at 160 dB for 2¹⁶) or about 100 dB at N = 2¹⁰ or 2⁸ | **not exposable on the pre-registered plans at any realistic noise level** (O4) |

**What remains open, and why.**
- **O1** SNR reference for A6 (output mean square assumed here). It scales every SE; the conclusions hold over
  more than 40 dB of margin.
- **O2** M-A6b needs one definition. Recommended: "σ̂² omitted from the covariance" (exposure 1.0). A mis-scaling of the
  interval by less than about 10 % cannot be exposed by A6(a) at n = 2000 and should be listed as such, not claimed.
- **O3** The leakage control must state weights, tone bin, N, noise level and whether the fundamental is in the model.
  Recommended: fundamental **not** jointly fitted (the case in which the floor is used at all), rectangular weights,
  tone at bin 37.5, N = 4096, SNR 40 dB. Otherwise M-A8c is to be reported as an equivalent mutant.
- **O4** M-A8d needs a control in which the alias phase floor exceeds the phase noise: N ≤ 2¹⁰ with SNR ≥ 100 dB, or a
  **noise-free deterministic check** (recommended: move M-A8d to the deterministic step, where the conforming
  threshold is the certified floor and the mutant's is rounding). O2–O4 change fixtures or mutant definitions and
  therefore need a reviewed pre-registration revision; none is made here.
- These figures are for prototypes. They must be re-measured on the production estimators in the A9 development runs.

## 2. Recommendations

Each item: value; derivation; evidence; sensitivity; what is the owner's.

### (a) A8 false-positive target

- **Value.** Per capture: design false-claim probability **α_capture = 1 × 10⁻³**; per line α_line = α_capture/M
  (2.5 × 10⁻⁵ at M = 40), union bound. Per family: the pre-registered rule (≤ 4 claims in 1000; CP upper bound
  < 1 %) is kept. Family-wise: P(a conforming analyser passes all 12 families) ≥ 0.95.
- **Derivation.** A conforming analyser passes one family with probability F(4; 1000, p) and all twelve with
  F(4; 1000, p)¹². Requiring ≥ 0.95 gives p ≤ **1.04 × 10⁻³**; 1 × 10⁻³ is that bound rounded down. The union bound makes
  the capture rate ≤ α_capture whatever the dependence between lines.
- **Evidence.** REC `A8_target`: pass-all 0.9979 at 5 × 10⁻⁴, 0.957 at 1 × 10⁻³, 0.524 at 2 × 10⁻³. A non-conforming
  analyser at 1 % passes one family with probability 0.029, at 2 % with 1.5 × 10⁻⁵.
- **Sensitivity.** Halved (5 × 10⁻⁴): pass-all rises to 0.998 and the detection threshold rises by 0.28 dB. Doubled
  (2 × 10⁻³): the threshold falls by 0.29 dB but a conforming analyser fails A8 about half the time. The target is
  therefore set by the acceptance design, not by sensitivity: sensitivity moves by 0.3 dB per factor 2.
- **Owner.** Only the family-wise level 0.95 (the risk that a correct analyser is rejected once in twenty), which
  is the same α = 0.05 used throughout the pre-registration.

### (b) Profile-specific accuracy targets (Heritage policy; M2.3 R13)

- **Principle.** The measurement layer has **one accuracy requirement, the same under P1–P4**; a profile changes only
  the verdict. A characteristic device is *characterised*: its lines are reported with intervals and compared with
  its declared model, and no target says "less distortion". What a profile needs from the measurement is only that
  the measurement uncertainty be small against whatever agreement tolerance T the profile later carries.
- **Value.** Expanded uncertainty **U₉₅ ≤ T/4** for every quantity a profile evaluates (test uncertainty ratio 4:1,
  the usual metrology convention; cited as a convention, with its consequences computed below). Until T is approved,
  the measurement must separate the declared model from its nearest *structural* alternative by ≥ 6.38 SE (the
  0.999/0.9995 design of R2-2(j)):

| Profile | Nearest structural alternatives (computed, A = 0.9) | Separation | Required line uncertainty |
|---|---|---|---|
| P1 Reference / High Fidelity | an unwanted component at the profile's limit | the limit itself | worst-phase detection limit A₉₀ = 5.79 s ≤ half the limit (item (c)) |
| P2 Heritage / 8-bit | 7 or 9 bits: distortion power −42.7 / −49.1 / −55.0 dBc (6 dB apart); mid-rise instead of mid-tread: largest line difference 2.8 × 10⁻⁴ of full scale | 2.8 × 10⁻⁴ (the smaller) | s ≤ 4.4 × 10⁻⁵; met at N = 2¹⁴ from SNR 44 dB (s = 7.0 × 10⁻⁵ at 40 dB, 7.0 × 10⁻⁶ at 60 dB) |
| P3 Heritage / Vintage Sampler | 11 or 13 bits: −67.0 / −73.1 / −79.1 dBc | 6 dB in distortion power; lines ≤ 4.8 × 10⁻⁷ | noise-free or long records: at SNR 96 dB and N = 2¹⁴, s = 1.1 × 10⁻⁷ |
| P4 Creative / Character | the pre-registered defect sizes: clip level off by 0.05 (D-NL-01/02) | 0.05 | SE(ĉ) ≤ 0.0078; achieved 4–6 × 10⁻⁵ at SNR 40 dB (§1) |

- **Evidence.** REC `profiles`, `uncertainty.test_uncertainty_ratio`; EXP `A6b_feasibility`. With TUR 4 a device at
  half its tolerance is reported outside it with probability 4 × 10⁻⁵, and one at 1.25 T is reported inside with
  probability 0.025; with TUR 2 these are 0.025 and 0.16; with TUR 10, < 10⁻²² and 5 × 10⁻⁷.
- **Sensitivity.** Halving the ratio (2:1) makes wrong classifications of clearly conforming or clearly deviating
  devices 100 to 1000 times more likely; doubling it costs a factor 4 in record length for a noise-limited line.
- **Owner.** The tolerances T themselves (how close to its approved baseline a heritage or character engine must
  stay) and which alternatives count as "a different character". These are product decisions; the measurement
  capability above does not constrain them at SNR ≥ 60 dB.

### (c) Detection thresholds

- **Value.** A line is claimed iff |ĉ| > **B + s·√(2 ln(M/α_capture))** = B + 4.60 s (M = 40), where B is the sum of
  the certified deterministic bias bounds at that line (leakage, alias floor α_k, stimulus impurity). For a finite
  number ν of noise degrees of freedom the factor is √(2 F₁₋α(2, ν)): 5.14 at ν = 50, 4.73 at 200, 4.63 at 1000.
  The detection limit reported with every non-detection is A₉₀ = B + 5.79 s (A₅₀ = B + 4.49 s).
- **Derivation.** ĉ = b + n with |b| ≤ B and n circular Gaussian, so |ĉ| ≤ B + |n| and
  P(|ĉ| > B + t) ≤ P(|n| > t) = exp(−t²/2s²) = α_capture/M. The bound holds for every bias phase and needs no
  independence between lines.
- **Evidence.** REC `detection_thresholds`: the additive rule's worst false-claim probability over all bias levels
  is exactly α_line (2.5 × 10⁻⁵). **The plan's proposed rule (N5.3: suppress below "floor + 6 dB", otherwise the
  noise threshold) does not control the rate**: at a bias of 2.3 s its per-line false-claim probability is 1.6 %,
  630 times α_line, and a conforming analyser built on it would fail A8 on such a family. EXP shows the same
  effect from the other side (M-A8c).
- **Sensitivity.** α_capture halved or doubled: ±0.3 dB (item (a)). B overstated by a factor 2: no false claims, but
  the detection limit rises by B. B omitted: see M-A8c and M-A8d.
- **Owner.** None. (The N5.3 "+6 dB" rule should be replaced in the plan and specification; integration authority.)

### (d) Statistical sample sizes and power

- **Value.** Keep **n = 2000 per family for coverage** (A3–A6) and **n = 1000 per family for A8**.
- **Derivation and evidence** (REC `sample_sizes`, `A8_target`; exact binomial, 18 families for coverage):

| n | accept (covered) | power at true coverage 0.92 | at 0.93 | at 0.97 |
|---|---|---|---|---|
| 1000 | 928–969 | 0.81 | 0.37 | 0.55 |
| **2000** | 1870–1928 | 0.994 | 0.80 | 0.93 |
| 4000 | 3758–3840 | 1.000 | 0.991 | 1.000 |

| A8 n | claims allowed | conforming passes all 12 at 10⁻³ | largest rate with pass-all ≥ 0.95 |
|---|---|---|---|
| 500 | 1 | 0.32 | 1.9 × 10⁻⁴ |
| **1000** | 4 | 0.957 | 1.04 × 10⁻³ |
| 2000 | 12 | 0.999998 | 2.7 × 10⁻³ |

- **Sensitivity.** Halving n makes coverage errors of 2–3 points mostly undetectable and makes A8 unpassable at the
  design rate. Doubling buys detection of a 2-point coverage error (0.80 → 0.99) and a robust A8, at twice the
  compute (about 150 000 → 300 000 captures).
- **Owner.** Whether a 2-point coverage error (0.93 for a nominal 0.95) must be detected with power 0.99 rather than
  0.80. If yes, n = 4000; the engineering recommendation is 2000, because a 3-point error is already detected with
  power 0.994.

### (e) Measurement uncertainty

- **Value.** Every reported interval is **z·s + B**: the noise term from the covariance of the estimator actually
  used (C18, C19; residual degrees of freedom N − 2p ≥ 50), plus the certified bounds added **linearly**, never in
  quadrature and never omitted. Amplitude intervals need SNR ≥ 3 and phase intervals SNR ≥ 5.5 (existing constants,
  LIM-104); below these only an upper bound is reported.
- **Derivation.** For any bias |b| ≤ B, P(|ĉ − c| ≤ zs + B) ≥ P(|n| ≤ zs): the nominal level is a guaranteed minimum.
- **Evidence.** REC `uncertainty.interval_z_s_plus_B`: with B = s the linear interval covers 0.975 (bias at the
  bound) to 0.997 (no bias); root-sum-square combination covers 0.884 and omission 0.830, both below nominal.
- **Sensitivity.** B = 0.5 s: RSS 0.930, omitted 0.921. B = 2 s: RSS 0.79, omitted 0.48. The interval is conservative
  (up to 0.9999) when B dominates; that is the price of a guarantee and is reported, not hidden.
- **Consequence for A3–A6.** A coverage test at 0.95 **rejects a correct interval when B is not negligible** (the upper
  acceptance limit is 0.964). The statistical families must keep B ≤ 0.1 s (coverage ≤ 0.96), which the
  pre-registered polynomial and tanh families do; clip families at N = 2¹⁴ have α_k/s of order 10⁻⁴ at SNR 40 dB.
- **Owner.** None.

### (f) Reference accuracy (P13)

- **Value.** ε_rel = **1 × 10⁻⁹**; ε_abs = 1 × 10⁻¹³·scale + 4ε_ref,k (scale = |c₁|, or max|c_k| when c₁ = 0); a reference is
  admissible only if ε_ref ≤ ε_rel|c_k|/10 (C10), otherwise the line is `reference_limited`.
- **When the direct-sum DFT is binding.** Whenever the closed form's alias bound exceeds ε_rel|c_k|:
  - **clips (kink): always.** α_k/|c_k| ≥ 1.6 × 10⁻⁸ at N = 2¹⁴ for every line; since α_k ≈ 2V/(πN²) and
    |c_k| ≤ V/(πk²), α_k ≤ 10⁻⁹|c_k| at k = 41 needs N ≳ 2 × 10⁶;
  - **quantisers (jump): always**, and by a wide margin: the Koksma bound is 1.6 × 10⁻⁴ to 10⁻² at N = 2¹⁴, larger
    than every harmonic (≤ 7.6 × 10⁻⁵ for 8 bits);
  - **polynomials: never; tanh: only for lines below 10⁻⁵** (R2-2(n)).
- **ε_ref of the direct sum.** Declare ε_ref = (2π + 3)·ε·mean|y|·2 ≈ **3 × 10⁻¹⁵·|c₁|** when the sum is exactly rounded
  (`math.fsum`); measured difference between `folding.dft_line` (NumPy summation) and the exactly rounded sum:
  6.6 × 10⁻¹⁷|c₁| at N = 2¹⁶. Both are > 10⁵ below ε_rel|c_k| for lines ≥ 10⁻⁴|c₁|.
- **Evidence.** REC `alias`; round-4 package `RL`.
- **Sensitivity.** ε_rel doubled or halved changes no outcome: rounding is ≤ 10⁻¹⁴ and the smallest mutant effect is
  ≥ 10⁻³ (margins ≥ 10⁷). It matters only for which lines are `reference_limited` against a closed form.
- **Owner.** None.

## 3. Review of C21 and CQ-R4-2 (summary; full text in `docs/M2_5_C21_CQR42_REVIEW.md`)

- C21 is half of an exact identity; the start time moves to −½/fs by the same argument, and the convention is a
  first-order endpoint statement with stated limits.
- CQ-R4-2 is sound as an implementation-level reference, but it shares the sampled waveform with the fixture
  generator, and for quantisers the closed-form cross-check is too weak to catch a wrong quantiser rule.

## 4. Decisions that are genuinely the owner's

1. Family-wise error level α = 0.05 (it fixes the A8 target 10⁻³ and every acceptance region).
2. The agreement tolerances T of profiles P2–P4 and the limits of P1, and which alternatives count as a different
   character. The measurement recommendation (U₉₅ ≤ T/4) follows from them.
3. Whether a 2-point coverage error must be detected with power 0.99 (n = 4000, twice the compute) or 0.80
   (n = 2000, recommended).

Everything else above is an engineering recommendation for the independent reviewer and the integration authority
(O1–O4, the additive threshold rule, linear bounds, ε_ref of the direct sum).
