# M2.4 mathematical review package: statistical power, finite-ν detection, family-wise error (checkpoint 19 §6)

| | |
|---|---|
| Status | **Submitted for independent mathematical review.** Design calculations only: no calibration or held-out population exists, no reserved root was used, no random number was drawn, no criterion or threshold is changed. Owner approval of AC-RS-1…14 is still required before any binding evaluation |
| Authority | Checkpoint 19 §6 (`docs/governance/reviews/2026-12-02_19_ENGINEERING_DIRECTION_ACCELERATED_PARALLEL_DEVELOPMENT.txt`) |
| Subject | `docs/M2_4_PREREGISTRATION.md` Revision 2 (R2-4): AC-RS-7 and AC-RS-8, the only statistical criteria. AC-RS-1…6 and 9…14 are deterministic (their power is a minimum detectable effect, R2-C) |
| Computation | `scripts/research/m2_4/round5_statistics_review.py` (commit `9e098f4`, clean tree) → `results/research/m2_4/round5_statistics_review.json` (commit `9c928fa`). One run, 16.4 s, 9 of 9 claims verified. Claims and tolerances were committed before the script was written (plan R5.0, commit `0212322`) |
| Routes | **A** SciPy closed forms (as round 4). **B** standard library only: exact integer binomial sums, exact tail inequalities, Poisson-mixture series. **C** (Pd only) numerical integration over the law of σ̂², NumPy only |

Every number below is copied from the result file (sections T1–T6). "Exact" means: integer arithmetic on C(n, i)·aⁱ·(b − a)ⁿ⁻ⁱ with p = a/b, one correctly rounded division at the end.

## 1. Model and assumptions

- **A1 Trial unit.** One capture gives one Bernoulli trial per family (R2-4). Captures use disjoint streams `SeedSequence(root).spawn(F)[f].spawn(n)[i]`, so the n trials of a family are independent with a common probability p, and X ~ Bin(n, p). n = 2000 everywhere.
- **A2 Families.** Families use distinct roots (R2-5), hence independent populations. No result below *needs* independence between families: every family-wise bound is Boole's inequality. Independence only gives the exact values quoted beside the bounds.
- **A3 Detector (C19).** T = (θ̂ᵀΣ⁻¹θ̂/2)/(σ̂²/σ²). Under Gaussian noise the numerator is χ′²₂(λ)/2 with λ = θᵀΣ⁻¹θ = 2·SNR (this *defines* the per-line SNR of AC-RS-8), and ν·σ̂²/σ² ~ χ²_ν independent of the numerator. Both hold exactly for a noise-reference σ̂² (ν = N_ref − 1). For the residual estimate with non-0/1 weights, ν is the Satterthwaite two-moment value and F(2, ν) is an approximation (C19); see §6, item 2.

## 2. Statistical power

### 2.1 AC-RS-7 (false reports; 6 families)

Rule: the family passes iff the one-sided Clopper–Pearson upper bound p_U(X; 1 − α_f) is below p₀ = 0.01, α_f = α/6 = 0.05/6.

**Equivalent exact form.** p_U(k) solves P(Bin(n, p_U) ≤ k) = α_f, and P(Bin(n, p) ≤ k) is strictly decreasing in p. Hence p_U(k) < p₀ ⟺ P(Bin(n, p₀) ≤ k) < α_f, and the rule is "pass iff X ≤ k*", k* = max{k : P(Bin(n, p₀) ≤ k) < α_f}.

| Quantity | Exact (route B) | SciPy (route A) |
|---|---|---|
| P(Bin(2000, 0.01) ≤ 9) | 0.004837 < 0.008333 | same to 4 × 10⁻¹⁵ |
| P(Bin(2000, 0.01) ≤ 10) | 0.010523 > 0.008333 | — |
| k* | **9** | 9 (β quantile: p_U(9) = 0.009530, p_U(10) = 0.010213) |

**Size.** sup over the null {p ≥ p₀} of P(pass) is attained at p₀ (monotonicity): 0.004837, i.e. 58 % of α_f (the test is conservative because X is discrete).

**Power** (probability that a family with true rate p passes) = P(Bin(2000, p) ≤ 9):

| p | 0.1 % | 0.2 % | 0.3 % | 0.4 % | 0.5 % |
|---|---|---|---|---|---|
| per family | 0.99995 | 0.99193 | 0.91639 | 0.71687 | 0.45762 |
| all six pass (independent) | 0.99973 | 0.95257 | 0.59220 | 0.13572 | 0.00918 |

Power 0.8 per family is reached at p = 0.3646 % (exact power at that float: 0.8000000000).

### 2.2 AC-RS-8 coverage (3 families)

Rule: accept iff lo ≤ X ≤ hi, the central 99 % band of Bin(2000, 0.95): lo = min{k : P(X ≤ k) ≥ 0.005}, hi = min{k : P(X > k) ≤ 0.005}. By construction P(X < lo) < 0.005 and P(X > hi) ≤ 0.005, so the false-rejection probability is below 0.01.

- Band, decided exactly: **[1874, 1924]** (SciPy: same). Tails 0.004257 and 0.004575; P(inside | 0.95) = 0.991167.
- P(reject | true coverage): 0.9978 (0.92), **0.8827 (0.93)**, 0.2674 (0.94), 0.3084 (0.96), 0.9759 (0.97), 1.0000 (0.98). Power 0.8 at coverage 0.93199 and 0.96565.

### 2.3 AC-RS-8 detection (4 SNRs)

Rule: accept iff the count lies in the central 99.9 % band of Bin(2000, Pd(ν)) (same construction; false rejection < 0.001). Bands and power against a detector whose true Pd is shifted by ∓0.05:

| SNR | ν | Pd(ν) | band | P(reject \| Pd − 0.05) | P(reject \| Pd + 0.05) | false rejection |
|---|---|---|---|---|---|---|
| 6 dB | 50 / 100 / 1000 / ∞ | 0.1781 / 0.2026 / 0.2271 / 0.2300 | [301, 414] / [347, 465] / [394, 517] / [399, 523] | 0.998 / 0.994 / 0.988 / 0.987 | 0.988 / 0.980 / 0.968 / 0.966 | ≤ 9.4 × 10⁻⁴ |
| 9 dB | 50 / 100 / 1000 / ∞ | 0.5535 / 0.6049 / 0.6505 / 0.6555 | [1034, 1180] / [1138, 1281] / [1230, 1371] / [1241, 1380] | **0.883** / 0.894 / 0.903 / 0.911 | 0.886 / 0.908 / 0.925 / 0.933 | ≤ 9.9 × 10⁻⁴ |
| 12 dB | 50 / 100 / 1000 / ∞ | 0.9493 / 0.9664 / 0.9774 / 0.9784 | [1865, 1929] / [1905, 1958] / [1932, 1975] / [1934, 1977] | 1.000 | 1.000 | ≤ 9.2 × 10⁻⁴ |
| 15 dB | 50 / 100 / 1000 / ∞ | 0.99992 / 0.99997 / 0.99999 / 0.99999 | [1997, 2000] / [1998, 2000] / [1999, 2000] / [1999, 2000] | 1.000 | **0** | ≤ 1.5 × 10⁻⁴ |

The 15 dB test is one-sided in effect: its band reaches n, so it cannot reject a detector that detects too often. Over-detection is caught at 6–12 dB and by AC-RS-7.

**Second computation.** 132 binomial probabilities: largest |A − B| = 3.9 × 10⁻¹⁵ (claim R5-BIN, tolerance 10⁻¹²). Passing count and all 21 bands: 0 mismatches (R5-CP). Against the committed round-4 file: 110 numbers within 2.1 × 10⁻¹⁴, 22 discrete items equal (R5-REPRO).

## 3. Finite-degree-of-freedom detection probability

**Threshold (closed form).** For F ~ F(2, ν): P(F > c) = (1 + 2c/ν)^(−ν/2). Hence c_ν = (ν/2)(P_FA^(−2/ν) − 1). It equals SciPy `f.isf` to 2.6 × 10⁻¹⁶ relative (R5-THR). As ν → ∞, c_ν = t + t²/ν + O(ν⁻²) with t = −ln P_FA = 6.9078.

**Detection probability (route B, series).** Conditioning on the Poisson index K ~ Poisson(λ/2) of the noncentral χ², the numerator is Gamma(K + 1) and T | K is a scaled central F(2K + 2, ν), whose tail with an integer first parameter is a finite negative-binomial sum. With q = 2c_ν/(ν + 2c_ν) = 1 − P_FA^(2/ν):

  Pd(ν) = Σ_{k≥0} e^(−λ/2)(λ/2)ᵏ/k! · Σ_{j=0}^{k} b_j,  b₀ = (1 − q)^(ν/2) = P_FA,  b_j = b_{j−1}·q·(ν/2 + j − 1)/j.

**Limit.** As ν → ∞, νq/2 → t and b_j → e^(−t)tʲ/j!, so Pd(∞) = Σ_k Poisson(k; λ/2)·Σ_{j≤k} e^(−t)tʲ/j! = Q₁(√λ, √(2t)) = Q₁(√(2·SNR), √(−2 ln P_FA)): the round-3 Marcum-Q value. λ = 0 gives Pd = P_FA for every ν (the test has exact size).

**Route C (integration).** Pd(ν) = ∫₀^∞ Q₁(√λ, √(2c_ν s/ν))·f_{χ²_ν}(s) ds (assumption A3: independence), 400 panels × 24 Gauss–Legendre nodes.

| | largest difference on SNR ∈ {6, 9, 12, 15} dB × ν ∈ {50, 100, 1000, 10000} | tolerance |
|---|---|---|
| SciPy `ncf.sf` − series (R5-NCF) | 2.0 × 10⁻¹⁴ | 10⁻⁹ |
| integration − series (R5-QUAD) | 4.6 × 10⁻¹² | 10⁻⁹ |

**Error of using the limit.** Expanding E[G(c_ν S/ν)] with G(x) = Q₁(√λ, √(2x)), E[S/ν] = 1, Var[S/ν] = 2/ν:

  Pd(∞) − Pd(ν) = C(λ)/ν + O(ν⁻²),  C(λ) = t²·e^(−(t+λ/2))·√(λ/(2t))·I₁(√(2λt)).

| SNR | C(λ) | ν(Pd(∞) − Pd(ν)) at ν = 10⁵ | Pd(∞) − Pd(ν): ν = 50 | 100 | 1000 | 10000 |
|---|---|---|---|---|---|---|
| 6 dB | 2.8788 | 2.8787 | 0.0519 | 0.0274 | 0.00287 | 0.00029 |
| 9 dB | 4.9829 | 4.9830 | 0.1021 | 0.0506 | 0.00499 | 0.00050 |
| 12 dB | 0.9926 | 0.9928 | 0.0292 | 0.0121 | 0.00101 | 0.00010 |
| 15 dB | 9.396 × 10⁻⁴ | 9.401 × 10⁻⁴ | 7.5 × 10⁻⁵ | 1.8 × 10⁻⁵ | 1.0 × 10⁻⁶ | 9.5 × 10⁻⁸ |

- The first-order term is confirmed at ν = 10⁵ to 6.1 × 10⁻⁴ relative (R5-LIM; tolerance 5 %, provisional).
- The limit always *overstates* Pd on this grid. The first-order term alone is not a usable correction at small ν: at ν = 50 it is wrong by 11 % (6 dB), 2 % (9 dB), 32 % (12 dB) and 75 % (15 dB). Revision 2 therefore uses the exact Pd(ν), not a corrected Marcum Q.
- **Consequence for the criterion.** A correct F(2, ν) detector judged against the ν = ∞ band is rejected with probability 0.993 / 0.354 / 0.001 at 6 dB (ν = 50 / 100 / 1000), 1.000 / 0.920 / 0.002 at 9 dB, 1.000 / 0.530 / 0.001 at 12 dB and 0.012 / 0.001 / 0.000 at 15 dB. The limit is harmless only from about ν = 1000, where that probability is at most 0.002.

## 4. Family-wise error control

Two different errors are controlled. They are not added into one rate.

**AC-RS-7: false PASS** (a family with rate ≥ 1 % passes; the criterion's claim is "below 1 %").
- Family: exactly **6** tests, each of exact size s = 0.004837 ≤ α_f = 0.008333.
- Boole: P(at least one false pass) ≤ m₀·s for m₀ true nulls, whatever the dependence between families. Worst case m₀ = 6: **0.02902 ≤ 6·α_f = α = 0.05** (R5-FWER). For independent families all at the boundary: 1 − (1 − s)⁶ = 0.02867.
- Within one capture, several lines are tested; that multiplicity is inside the trial ("at least one trusted false report in the capture"), so it is measured, not assumed.

**AC-RS-8: false FAILURE** (a correct estimator falls outside a band).
- Coverage: exactly **3** bands, each with false rejection 0.008833 < 0.01. Any at all: ≤ 0.02650 (Boole; nominal bound 0.03); independent: 0.02627.
- Detection: exactly **4** bands per declared ν, each < 0.001. Any at all: ≤ 0.00264 (ν = ∞), 0.00274 (50), 0.00271 (100), 0.00281 (1000), 0.00291 (10000); nominal bound 0.004.
- All **7** AC-RS-8 statements: ≤ 0.0291–0.0294 (Boole); 0.0288–0.0291 (independent).

**Whole held-out step** (13 statements, independent families). A correct system with true false-report rate p passes everything with probability 0.971 (p = 0.1 %), 0.925 (0.2 %), 0.575 (0.3 %), the same to three digits for every ν. So about 3 % of fully correct systems fail the held-out step by chance, almost all of it from the three 99 % coverage bands.

**Not a multiplicity issue.** Calibration runs are not evidence (every run is kept; the held-out phase runs once on roots unknown before the freeze), so repeated calibration does not enlarge any family.

## 5. Coverage of the checkpoint-19 §6 list by AC-RS-1…14

"Reference" = deterministic reference-side test now in `tests/analytic/` (K = `test_reference_kernels.py`, KC = `_conditioning`, KV = `_validation`, M = `test_reference_multirate.py`, M4 = `_round4`, R5 = `test_m2_4_round5_deterministic.py`, new this round, through the specified mock converters).

| §6 item | Criterion (primary; others) | Reference and class | Deterministic check now |
|---|---|---|---|
| Fractional-delay accuracy | AC-RS-5 (LAB-RS-010…012) | `lagrange_fd_response`, `thiran_*`, `farrow_lagrange_filter`: exact with a-priori bounds | K, KC; KV `fd_lagrange_L1_M1` (mock) |
| Interpolation accuracy | AC-RS-2; AC-RS-1 | hold, linear, Keys spectra (exact); `lm_image_components` | K; KV `playback_keys_rho_7_5`, `playback_linear_rho_3_8` (mock) |
| Sample-rate conversion | AC-RS-2, AC-RS-3; AC-RS-9 | `lm_image_components`, `tone_output_bins`, `recover_prototype` (exact) | KV six L/M cases incl. 160/147 (mock); M |
| Anti-imaging | AC-RS-2 (class `image`); AC-RS-4 (stopband) | exact image lines; `certified_power_bound` | KV per line; **R5** images ≤ certified stopband bound (mock, L = 4) |
| Anti-aliasing | AC-RS-2 (`decimation_alias`, `folded_image`); AC-RS-4 | as above | KV `poly_1_3_…`; **R5** alias ≤ certified bound, unfiltered-decimator mutant |
| Passband ripple | AC-RS-4; AC-RS-8 (ripple interval) | `certified_power_bound` (certified) | K; **R5** device gains inside the enclosure, dense independent evaluation |
| Stopband attenuation | AC-RS-4 | `certified_power_bound` (certified) | K; **R5** two stopbands against a dense independent evaluation |
| Phase response | AC-RS-2 (complex amplitudes), AC-RS-5 (τ_p) | `fir_response`, `thiran_phase_delay` (exact) | KV; K; **R5** linear phase of a device, −2πfτ |
| Group delay | AC-RS-5 (τ_g) | `thiran_group_delay`; symmetric prototypes: `linear_phase_prototype_latency` (exact) | K, KC; **R5** phase slope of a device. **Partly uncovered: see below** |
| Latency | AC-RS-5 (four C15 units); AC-RS-8 (interval) | `convert_delay`, `latency_record` (exact rationals) | M; **R5** tone phase and impulse peak, four units, unit-mix-up mutant |
| Numerical conditioning | AC-RS-1; §4 usable ranges; R2-1 `reference_limited` | guards, `ReferenceNotConverged`, a-priori bounds | KC (47 items); **R5** device bound against exact rational sums |
| Round-trip accuracy | AC-RS-5 (LAB-RS-006) | `round_trip_taps`, `round_trip_linear_phase`, `nyquist_taps_residual` | M (3409-case rule); **R5** two mock converters in series, Nyquist residual bound |
| Reference convergence | AC-RS-1, AC-RS-4 (`as_convergence_record`); §1 ERROR rule | certified bounds; `ConvergenceRecord` | KC, M4 |

**Items not fully covered, with proposed (not adopted) criteria.**

1. **Group delay of a non-linear-phase FIR (Lagrange, LAB-RS-010).** AC-RS-5 lists the error τ_g − D for the Lagrange fixtures, but `kernels.py` has no FIR group-delay reference (only Thiran's). *Proposal:* a reference `fir_group_delay(taps, ν, j0)` = Re{Σ j·h_j e^(−j2πνj) / Σ h_j e^(−j2πνj)} with an a-priori bound and a guard near zeros of H (exact class), with the exact identity τ_g(0) = Σ j·h_j / Σ h_j = D for Lagrange coefficients as its second computation. Until then the Lagrange τ_g clause of AC-RS-5 has no certified reference and should be judged through the complex response only.
2. **Round-trip *accuracy* (as opposed to the linear-phase rule and delay).** AC-RS-5 judges the classification and the delay of LAB-RS-006, not the magnitude error of the round trip. *Proposal (AC-RS-5 addendum or a new AC-RS-15):* for each round-trip fixture, every measured line equals x-line × P(ν), P from `fir_response(round_trip_taps(…))`, under the P13 per-line rule (ε_rel = 10⁻⁹, ε_abs from the returned bounds); and for Nyquist(L) prototypes the time-domain error is at most (Σ off-centre |h[c + mL]|)·S_x plus the device bound. Both forms are exercised in R5.
3. **Anti-imaging and anti-aliasing as *figures*.** AC-RS-2 checks every image and alias line against its exact value, and AC-RS-4 certifies band maxima of the recovered taps, but no criterion states the rejection figure of a device. *Proposal:* report image and alias rejection (dB re the intended line) as certified-interval fields derived from AC-RS-4, with the consistency check "every measured image or alias line ≤ (A/L)·√(certified stopband upper bound) + ε_abs" (exercised in R5). No new threshold is needed.

## 6. Findings and open points for the reviewer

1. **Chance failure of a correct system is about 3 %** for the held-out step as designed (§4). This is a consequence of the 99 % coverage bands, not an error. Widening them would be a threshold change and is not proposed here; it is a decision for the owner.
2. **Assumption A3 limits the exactness of Pd(ν).** With a residual-based σ̂² and Hann weights, F(2, ν) is a two-moment approximation, so the 99.9 % band at Pd(ν) is then not exact. *Proposal:* every AC-RS-8 detection fixture declares a noise-reference σ̂² (ν = N_ref − 1), for which §3 is exact; ν ≥ 1000 additionally makes the result insensitive to ν.
3. **The 15 dB detection test has no power against over-detection** (§2.3).
4. **Post hoc observation (not a criterion evaluation).** On the two R5 stopband fixtures the distance from the certified maximum to the largest grid value is 0.0122 dB (129 taps, −103.6 dB) and 0.0150 dB (49 taps, −87.2 dB) at the default grid, above the AC-RS-4 figure `certificate_max_gap_db` = 0.01 dB that round 2 measured on one design (0.0087 dB). The AC-RS-4 gap is taken to the refined extremum, which is at least the grid value, so this does not show a violation; it shows that the 0.01 dB margin is thin for deep stopbands. The threshold is unchanged.
