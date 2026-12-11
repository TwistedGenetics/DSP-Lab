# M2.7–M2.10: round 17 implementation roadmap and resolution of the 16 open questions (R4-M27)

| Item | Value |
|---|---|
| Authority | Round 17 direction s8 (`governance/CP4_DECISIONS_R16.md` R4-M27): the round 16 contracts (`M2_7_M2_10_CONTRACTS_R16.md`) are the starting point |
| Status | **Engineering roadmap for review.** No production measurement gate, contract file, configuration or default is changed; nothing is accepted by this document |
| Prototypes | `scripts/research/m2_7_m2_10_questions_r17.py` (deterministic, no random number; isolated: nothing in `src/`, no lab case or gate imports it); record `results/research/m2_7_m2_10_questions_r17.json` (51 of 51 rows pass); tests MX-Q-01, MX-Q-02 |
| Standing limits | no ISO/IEC/AES conformance claim from catalogue records; licensed standards only with the owner (P7); every threshold stays symbolic until the owner gives targets (Q10-4); statistical studies only under a preregistration with a newly registered root; until E-T2 has run, no change to the 23 E-T2-frozen files (LIM-124), so new measurement code lives in new modules with its own error codes and no new configuration version |

## 1. Priority order (reuse across Twisted Genetics products first)

| Order | Milestone | Why first | Products that would use it (to be confirmed in the shared integration specification, R4-INT) |
|---|---|---|---|
| 1 | **M2.10 core** (uncertainty record, ν_eff, detection limits, exact H1 regions) | every other milestone reports through it; U10-1..3 now resolved or reduced to one study | all |
| 2 | **M2.9** (EDC, EDT/T20/T30, decay validity, delay-tap accuracy) | directly serves Twisted Tracker's reverb/delay tail and STOP studies; streaming EDC and per-band EDC resolved | Twisted Tracker (reverb, delay, STOP tails), synth effects sections (MUTATOR, MUTATOR X, HELIX) |
| 3 | **M2.8** (static curve, attack/release, gain trace, feedback reference) | Twisted Tracker's safety limiter (C15) and any compressor/limiter stage; U8-1..4 resolved | Twisted Tracker limiter, synth dynamics stages, SONIC-VAULT level processing (if any) |
| 4 | **M2.7** (correlation, ICTD, mono compatibility, crosstalk, coherence) | broadly reusable but no product study is waiting on it | every stereo product; heritage stereo characterisation |

## 2. Milestone definitions (the twelve fields of R4-M27)

### 2.1 M2.10 uncertainty (order 1)

| Field | Content |
|---|---|
| Purpose | One `uncertainty` record for every reported value: components, combined u, ν_eff, coverage factor, expanded U, method, validity domain, coverage validation; status `budget` / `statistical_only` / `not_estimated` (contract s4.4) |
| Product applications | every product measurement report; regression comparisons between builds (u_diff); "not detected" statements with a detection limit |
| Dependencies | M1, M2.1 (accepted); M2.6 R-1 reference library (accepted, reference-only; Q-1..Q-6 bounds apply) |
| Algorithms | Welch ν_eff from the window autocorrelation (E10-2); Satterthwaite ν for unequal band PSDs; Hann bin decimation by 3 for independent counting (U10-2); exact H1 regions: known γ² radius² = (α^(−1/n) − 1)(1 − γ²)/γ², estimated γ̂² radius² = (α^(−1/(n−1)) − 1)(1 − γ̂²)/γ̂² · \|Ĥ\|² (U10-3); decision threshold and detection limit (E10-3) |
| Reference calculations | closed forms E10-1..4 (round 16) and U10-1..3 (this round: Imhof inversion, Gamma integrals, F(2, 2m) quantile in closed form) |
| Supported conditions | independent segments (or decimated bins), Gaussian noise models stated per component, n ≥ 2 (n ≥ 3 for estimated γ̂²) |
| Unsupported | `budget` outside a validated domain; real captures (M3, LIM-74); overlapped segments with exact claims (ν_eff is an approximation there); heritage noise or distortion counted as uncertainty (policy §2) |
| Numerical uncertainty | closed forms to float64 rounding (≤ 1e-12 relative); Imhof integration ≤ 1e-8 absolute in probability |
| Deterministic regression | RR-1..7 of the contracts; mutation set: ν = 2K, first-order instead of exact H1 radius, bins counted without decimation, Satterthwaite with equal weights |
| Computation | negligible (closed forms; Imhof ≈ ms per evaluation) |
| Deliverables | `dsp_lab/uncertainty/` new module (record type, ν_eff, H1 regions, detection limits); tests; a preregistration for the overlapped-segment coverage study (one registered root) |
| Independent acceptance | reviewer checks derivations and mutation coverage; coverage claims only after the preregistered study; owner gives targets before any derived threshold (Q10-4) |

### 2.2 M2.9 reverb and delay (order 2)

| Field | Content |
|---|---|
| Purpose | Decay characterisation (EDC, EDT, T20, T30 with validity), delay-tap accuracy and per-repeat gain, stability (contract s4.3) |
| Product applications | Twisted Tracker reverb/delay: tail length and level after STOP, tail continuity on song replacement, delay timing at every sample rate (E9-2); synth effects |
| Dependencies | M2.1 (IR, accepted); **M2.2 rev. 2 restrictions inherited** (2.5 kHz minimum, UNGATED rejected); M2.6 for modulation sidebands (reference only); M2.10 for intervals |
| Algorithms | Schroeder backward integration with a declared origin; **streaming EDC** (reverse blocks, carried sum by exactly rounded summation, U9-5); least squares between first crossings; **per-band EDC in closed form** for a biquad band (partial fractions over the exponential and filter poles, U9-3) giving the filter-bias criterion; first-order T20/T30 variance under the Polack model (U9-1) |
| Reference calculations | E9-1..4 (round 16); U9-3 closed-form band EDC (≤ 1e-9 relative); U9-5 streaming vs exactly rounded sum (≤ 1e-12 relative over a 30 s tail) |
| Supported | exponential and sum-of-exponential decays inside the capture; declared time origin; PNR and capture length within the bias tables |
| Unsupported | a single decay time for gated, reverse or modulated designs; decays longer than the capture; noise compensation of Chu/Lundeby/Xiang type (U9-2 open); ISO 3382 / IEC 61260 conformance; dense early reflections (LIM-76) |
| Numerical uncertainty | EDC rounding bounded by the carried exact sum; T estimates carry the U9-1 first-order variance (`statistical_only`) until a study validates it |
| Deterministic regression | mutations: forward integration, last crossing, ×3 extrapolation, origin at maximum, block carry dropped (streaming) |
| Computation | streaming EDC O(N) time, O(block) memory: a 30 s tail at 48 kHz (1.44 M samples) is processed in about a second here; long-tail fixtures kept out of the default suite (RR-6) |
| Deliverables | `dsp_lab/decay/` new module; fixtures F9-01..14 with closed forms; Twisted Tracker read-only analysis adapters for existing renders |
| Independent acceptance | reviewer: derivations, fixtures, mutations, cross-platform verdicts; no product verdict until the M2.10 record is accepted |

### 2.3 M2.8 dynamics and envelopes (order 3)

| Field | Content |
|---|---|
| Purpose | Static curve and its parameters, attack/release/hold by stated crossing definitions, gain trace, lookahead, linking, overshoot (contract s4.2) |
| Product applications | Twisted Tracker safety limiter (C15: gain reduction across a mass retrigger), compressor/limiter stages in synths; heritage dynamics characterised, never corrected |
| Dependencies | M2.1 (accepted); M2.3 C19 line estimator (candidate: results that rest on it are experimental); M2.5 (not accepted: harmonic analysis of gain modulation experimental); M2.10 |
| Algorithms | **detector periodic steady state** by the period map: closed form for mean-square detectors, certified contraction iteration for attack/release peak detectors (U8-1); **feedback-topology static reference** y = x + g(y), unique root, closed form for hard and quadratic knees, slope R/(2R − 1) above the knee (U8-2); **four-parameter carrier fit** (sin, cos, t·sin, t·cos) for the gain trace, frame ≤ τ/5 (U8-3); quadratic knee from C1 conditions (U8-4) |
| Reference calculations | E8-1..4 (round 16); U8-1 (≤ 2e-13), U8-2 (≤ 1e-12), U8-3 (bounds 2ε² + x⁴), U8-4 (exact rationals) |
| Supported | feed-forward and feedback single-band designs with declared detector model; sine-peak dBFS coordinates |
| Unsupported | true-peak and loudness (LIM-11); multiband; look-ahead limiters with true-peak detection; thresholds in device coordinates without a detector model |
| Numerical uncertainty | gain-trace bias ≤ (sinh x / x − 1) with the four-parameter fit; the two-parameter fit's phase term up to 1/(4π f τ) is reported as a mutation, not used |
| Deterministic regression | mutations: feed-forward reference used for a feedback device, two-parameter fit, ln 9 vs 1/e, peak/RMS 3.01 dB |
| Computation | small (per-frame 4×4 least squares) |
| Deliverables | `dsp_lab/dynamics/` new module; fixtures F8-01..; reference functions of U8-1/U8-2 |
| Independent acceptance | reviewer; owner gives the attack-time convention (R8-1, P7) before attack/release values become contract fields |

### 2.4 M2.7 stereo and multichannel (order 4)

| Field | Content |
|---|---|
| Purpose | Correlation, ICTD, level/phase/delay mismatch, H_ij and crosstalk, M/S and mono compatibility, coherence (contract s4.1) |
| Product applications | stereo width and mono compatibility of every product's output; heritage stereo characterised |
| Dependencies | M2.1 (accepted); M2.2 rev. 2 restrictions for leakage arrivals; M2.10 for intervals |
| Algorithms | Pearson ρ with Fisher z and a Bartlett effective N, N_eff = N / Σ ρ_L(k) ρ_R(k) (U7-1, method); coherence threshold from Beta(1, n − 1) with n_eq = ν_eff/2 under overlap (U7-2, method); validity bound from the window autocorrelation r_w(D)² (coherence bias) and the error amplification κ(G_xx) (U7-3) |
| Reference calculations | E7-1..4 (round 16); U7-3 rectangular and circular-Hann autocorrelation closed forms (≤ 1e-12) |
| Supported | 2×2 and one 1×N case; time-invariant devices for ICTD; small \|D\|/N_seg with r_w(D)² ≥ 1 − b |
| Unsupported | perceptual width, IACC, binaural models; time-varying devices for ICTD; "decorrelated / coherent" claims before the preregistered false-positive study |
| Numerical uncertainty | ρ and γ̂² intervals `statistical_only` until U7-1/U7-2 coverage is validated |
| Deterministic regression | mutations: channel swap, uncentred correlation, \|G_LR\| in width, 1/√2 M/S scaling |
| Computation | small |
| Deliverables | `dsp_lab/stereo/` new module; fixtures F7-01..15 |
| Independent acceptance | reviewer; crosstalk reference convention (U7-4) confirmed by the reviewer |

## 3. The 16 questions: where each stands

Labels: **resolved** (derived and checked by an independent deterministic computation); **resolved as convention**
(an engineering choice proposed for the reviewer; numbers wait on owner targets); **method resolved, coverage
study needed** (the estimator is fixed; its interval coverage needs a preregistered Monte Carlo with a newly
registered root, not run); **open** (needs material not available here).

| # | Question | Status | Result | Evidence |
|---|---|---|---|---|
| U7-1 | effective N for a CI on ρ with autocorrelated audio | method resolved, coverage study needed | Fisher z with Bartlett N_eff = N / Σ_k ρ_L(k) ρ_R(k) (sum over all lags, autocorrelations estimated or known) | derivation; study to preregister |
| U7-2 | null distribution of γ̂² for overlapped Hann segments | method resolved, coverage study needed | independent segments: P(γ̂² > c) = (1 − c)^(n−1) exactly; overlapped: n_eq = ν_eff/2 (E10-2) as an approximation whose false-positive rate is to be measured | derivation; study to preregister |
| U7-3 | limits on cond(G_xx) and \|D\|/N_seg | resolved (symbolic) | coherence bias factor r_w(D)² (rectangular (1 − D/N)²; computed per window); first-order relative error of H ≤ cond(G_xx) · relative error of G; numeric limits from owner targets | U7-3 rows (6) |
| U7-4 | crosstalk reference | resolved as convention | report both: dB re the direct path H_ii at the same frequency (primary) and dB re input level; no AES17 conformance claimed (text not read) | convention for Q7-2 |
| U8-1 | periodic steady state of detectors | **resolved** | mean-square: y* = c/(1 − a^P) (geometric series); peak attack/release: contraction fixed point with certified bound q^k/(1 − q)\|y₁ − y₀\|; ripple and static level follow from the orbit | U8-1 rows (3) |
| U8-2 | feedback compressor reference | **resolved** | h(y) = y − g(y) strictly increasing ⇒ unique root; closed form for hard and quadratic knees; slope above the knee R/(2R − 1) (never steeper than 2:1) | U8-2 rows (8); MX-Q-02 |
| U8-3 | gain-trace resolution vs time constants | **resolved** (new finding) | two-parameter carrier fit has a phase-dependent bias up to 1/(4π f τ) that frame shortening does not remove; four-parameter fit removes it, leaving sinh x/x − 1 ≈ (T_f/τ)²/24; rule T_f ≤ τ/5 | U8-3 rows (10) |
| U8-4 | soft-knee primary source | **resolved** (dependency removed) | the quadratic knee is derived from C1 continuity with both asymptotes; E8-3 reproduced in exact rationals. The usual citation (a 2012 JAES tutorial) is not needed for correctness and is not claimed as read | U8-4 row |
| U9-1 | variance of T20/T30 for noise-like tails | method resolved, coverage study needed | Polack model: exact EDC covariance 2a^(4 max(n,m))/(1 − a⁴); first-order slope variance by the delta method (0.5 s tail at 48 kHz: relative s.d. ≈ 0.8 % (T20), 0.5 % (T30) with points every 400 samples — correlated points, so a study must confirm) | U9-1 rows (2) |
| U9-2 | Chu/Lundeby/Xiang compensation bias and variance | **open** | the procedures must be reproduced from the papers, which are not available here; no method chosen; unsupported until then | — |
| U9-3 | closed-form per-band EDC | **resolved** | exponential through a biquad = sum of three exponentials (partial fractions); EDC = Σ_ij A_i A_j* (z_i z_j*)ⁿ/(1 − z_i z_j*) | U9-3 rows (4) |
| U9-4 | time-origin rule | resolved as convention | DSP-Lab uses a declared origin (synthetic: exact; captures: the M2.2 direct-arrival estimate) and records the rule; the "20 dB below maximum" attribution stays unconfirmed and unimplemented | convention for Q9-1 |
| U9-5 | streaming EDC | **resolved** | reverse-block Schroeder sum with the carried energy accumulated by exactly rounded summation: ≤ 1e-12 relative over a 30 s, 1.44 M-sample tail, memory O(block) | U9-5 rows (3) |
| U10-1 | coloured-noise dof and coverage | **resolved for independent bins** | Satterthwaite ν = 2(Σλ)²/Σλ²; exact coverage by Imhof inversion (no simulation): 0.9507 (PSD slope 1→4) and 0.9513 (1→30) for nominal 0.95 over 20 bins. Overlapped segments: still a study (with U7-2) | U10-1 rows (3) |
| U10-2 | coverage counting with correlated bins | **resolved** | periodic-Hann periodogram correlation is 4/9, 1/36, then exactly 0 from lag 3: count every third bin (binomial valid); other windows: the first lag where Σw²e^(−i2πkn/N) vanishes or falls below a stated bound | U10-2 rows (4) |
| U10-3 | κ(n_d, γ²) for H1 errors | **resolved** (exact under the stated model) | complex Gaussian input, uncorrelated output noise, independent segments: E\|Ĥ − H\|²/\|H\|² = (1 − γ²)/(γ²(n − 1)) exactly, so κ = √(n/(n − 1)) (1.069 at n = 8, 1.016 at 32); V10-1's high-coherence cells agree within 3 standard errors; exact regions above (s2.1). γ² = 0.5 cells keep a magnitude/phase split effect | U10-3 rows (7) |

Summary: 10 resolved (U7-3 symbolically; U8-1..4; U9-3; U9-5; U10-1 for independent bins; U10-2; U10-3), 2
resolved as conventions (U7-4, U9-4), 3 with the method fixed and a preregistered coverage study still needed
(U7-1, U7-2, U9-1; the overlapped-segment part of U10-1 joins the same study), 1 open (U9-2).

## 4. Next steps (none started without review)

1. Reviewer reviews this roadmap and s3.
2. One preregistration for a combined coverage study (U7-1, U7-2, U9-1, overlapped U10-1): newly registered label
   root, sizes and acceptance bands fixed before any draw; tests stop before the registered stream (RR-1).
3. M2.10 core module, then M2.9, M2.8, M2.7, each as an isolated new module with fixtures and mutations; no
   production gate, no configuration version, no change to E-T2-frozen files until E-T2 has run.
