# M2.7–M2.10: measurement contracts, reference signals, uncertainty and regression requirements (round 16 CP3)

| Item | Value |
|---|---|
| Authority | Round 16 CP3 direction s8 (`CP3_DECISIONS_R16.md` R3-M27); ROUND_16.md s19; CP2 direction s14 priority 7 |
| Scope | **Research and specification only.** No M2.7–M2.10 code, configuration, contract file or production gate is changed. The four research plans (`M2_7…M2_10_RESEARCH_PLAN.md`) stay the authoritative milestone definitions; this document turns them into explicit contracts and adds what they lacked |
| Not done | No licensed standard was bought or read; no ISO or IEC conformance is claimed; no statistical experiment was run; no seed root was registered or drawn |
| Decisions this rests on | C12 (round 16 CP1): conventions kept for future implementation, production contracts unchanged. OWNER-031 P7: future measurement requirements and licensed-standard purchases deferred. So every convention below is **proposed**, and every contract stays a proposal until the integration authority decides Q7-1…Q10-3 and the owner gives the P7 inputs |
| Labels | **established** (published result, record checked) · **verified** (computed here or in round 1 against an independent reference) · **proposed** (DSP-Lab's proposal) · **unconfirmed** (source not read) · **open** |

## 1. Dependencies on earlier baselines, as they stand on 11 December 2026

| Baseline | State | Consequence for M2.7–M2.10 |
|---|---|---|
| M1, M2.1 | accepted | H, IR, Welch spectra, coherence, masks, latency usable as accepted inputs |
| M2.2 revision 2 | **accepted by the owner, bounded** (OWNER-031 P4): minimum validated upper frequency 2.5 kHz for deconvolved measurements, strict XFAIL F-M2.2-C1, evidence integrity, UNGATED rejected | M2.7 leakage arrivals in H_ij, M2.9 early reflections and delay taps inherit **every** M2.2 restriction; a capture whose usable band ends below 2.5 kHz gives `unsupported`, not a measurement |
| M2.3 | revision 1 default; claim scope CS-1…CS-8 opt-in; C19 line estimator a candidate | M2.8 steady-state gain at the stimulus frequency and M2.8/M2.9 sideband lines rest on a **candidate**: experimental until M2.3's estimator is accepted |
| M2.4 | not accepted (E-T2 not run) | F7-05 fractional delay and M2.9 modulated-delay interpolation use the reference kernels (`reference/kernels.py`) as references only; no M2.4 gate verdict is cited |
| M2.5 | not accepted (binding evaluation deferred, P5c) | M2.8 harmonic analysis of gain modulation is experimental |
| M2.6 R-1 | **accepted as a reference-only library** (OWNER-031 P4); Q-1…Q-6 decided (R3-Q1…Q6) | Jacobi–Anger sidebands (F9-11) and phase intervals usable as references; the conservative arcsin interval is not exact 95 % coverage (Q-1); estimated-scale certification only for the χ² / isotropic / known-ν model (Q-3); ν ≥ 4 floor, ν ≥ 50 never a gate (Q-5) |
| Owner P7 inputs | deferred: Q10-4 target accuracies, R8-1 attack-time convention, R7-4 perceptual width, R9-1 standards purchase | every threshold derived from a target (M2.10 s3) stays **symbolic** |

## 2. Citations: the remaining records (ROUND_16.md s19)

Round 15 confirmed 7 of 13 records. The rest, checked through publishers' and libraries' catalogue pages on
2026-12-11. **Records only**: no normative or textbook content was read, and nothing below confirms a clause, equation
or chapter number.

| Citation | Record confirmed | What stays unconfirmed |
|---|---|---|
| ISO 3382-1 | ISO 3382-1:2009, *Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces*, edition 1, 2009-06, 26 pp., ISO/TC 43/SC 2; replaced ISO 3382:1997; confirmed 2021, marked "to be revised" | clause 6 (regression, noise requirement) and Annex A (EDT, onset rule): licensed text |
| ISO 3382-2 | ISO 3382-2:2008, *Part 2: Reverberation time in ordinary rooms*, edition 1, 2008-06, 17 pp.; confirmed 2022 | its content |
| IEC 61260-1 | IEC 61260-1:2014 (Ed. 1.0, 2014-02), *Electroacoustics — Octave-band and fractional-octave-band filters — Part 1: Specifications*; replaces IEC 61260:1995 + A1:2001; classes 1 and 2 | filter tolerances and the bandwidth–decay constraints the M2.9 plan mentions |
| AES17 | AES17-2020, *AES standard method for digital audio engineering — Measurement of digital audio equipment*, printing 2020-11-21, revision of AES17-2015; 39 pp. | the crosstalk procedure (M2.7 s2.4 reference choice) |
| Jot and Chaigne (1991) | J.-M. Jot, A. Chaigne, "Digital delay networks for designing artificial reverberators", AES 90th Convention, paper 3030, February 1991 (AES E-Library 5663) | the paper text (the FDN uniform-T60 design is cited through a secondary source) |
| Zölzer, *DAFX* | U. Zölzer (ed.), *DAFX: Digital Audio Effects*, 2nd ed., Wiley, 2011, ISBN 978-0-470-66599-2 | chapter and page references (content not read) |
| Bendat and Piersol | J. S. Bendat, A. G. Piersol, *Random Data: Analysis and Measurement Procedures*, 4th ed., Wiley, 2010, ISBN 978-0-470-24877-5 | chapter and equation numbers for the multiple-input H1 result |
| Giannoulis–Massberg–Reiss (2012), round 15's remaining item | *JAES* 60(6), 399–408, June 2012, AES E-Library 16354; no DOI found on the record | the soft-knee formula is still from a secondary source (MathWorks documentation citing the paper). The authors' group page hosts a 2010 MSc report (Giannoulis), not the paper; it was not used |

ISO 3382-1/-2, IEC 61260-1 and AES17 cannot be confirmed further without licensed copies; buying them is the owner's
deferred P7 decision. **No conformance to any of them is claimed or implied anywhere in M2.7–M2.10.**

## 3. Reference signals with expected outcomes (new values; verified)

`scripts/research/m2_7_m2_10_expected_outcomes_r16.py` computes each value from its closed form and again by an
independent direct computation; record `results/research/m2_7_m2_10_expected_outcomes_r16.json`; test MX-EO-01.
Deterministic: no random number drawn. Values verified in round 1 (V7-1, V8-1, V9-1, V10-1) are cited in the plans
and not recomputed.

| ID | Fixture | Reference signal | Expected outcome | Independent check | Bound |
|---|---|---|---|---|---|
| E7-1 | F7-03 | identical multisine, R 0.5 dB louder | mono-sum change 10 log₁₀((1+g)²/(1+g²)) = **3.006706 dB** (3.010300 when equal) | direct sums | 1e-12 |
| E7-2 | F7-10 | Haas, D = 48 samples at 48 kHz | mono magnitude at 250 Hz = **−3.010300 dB** | DFT of the mono IR | 1e-9 |
| E7-3 | F7-10 | same | first mono notch **500 Hz**, then 1500, 2500 Hz | DFT minimum | exact bin |
| E7-4 | F7-09 | M/S, side × 2 | width W_S/M rises **6.020600 dB** | direct sums | 1e-12 |
| E8-1 | F8-04 | one-pole, τ = 10 ms, 48 kHz, unit step | 10–90 % rise **1054.67 samples** (τ fs ln 9) | recursion: 1055 | ±1 sample |
| E8-2 | F8-01 | dB-domain smoother, 35 dB step | settles within 3 dB after **1179.23 samples** (τ fs ln(35/3)) | recursion: 1179 | ±1 sample |
| E8-3 | F8-01 | quadratic knee T = −20, R = 4, W = 6 (formula secondary-sourced) | −30 → −30; −23 → −23 (onset); −20 → **−20.5625**; −10 → **−17.5** dBFS | exact rationals | exact |
| E8-4 | F8-04 | sine | RMS reads **−3.010300 dB** re peak | direct mean square | 1e-9 |
| E9-1 | F9-05 | comb, D = 1103, g = 0.7, 48 kHz | T60 = **0.4450396 s** | pole radius from the IR | 1e-9 |
| E9-2 | F9-09/10 | dotted 1/8 at 125 BPM | **15 876 / 17 280 / 34 560 / 69 120** samples at 44.1 / 48 / 96 / 192 kHz (0.36 s at every rate) | exact rationals | exact |
| E9-3 | F9-06 | FDN line m = 1031, T60 = 1 s | gain **0.8621096** | 60 dB over T60·fs/m passes | 1e-15 |
| E9-4 | echo density | Gaussian | fraction beyond 1σ **0.3173105** = erfc(1/√2) | numerical integral | 1e-9 |
| E10-1 | resolution | uniform ±½ sample | u = **0.2886751 samples** (1/√12) | grid mean square | 1e-9 |
| E10-2 | Welch dof | periodic Hann, 50 %, K = 15 | ν_eff = **28.52** (naive 2K = 30) | window autocorrelation by direct sum | 1e-9 |
| E10-3 | detection limit | known σ, α = β = 0.05 | L_D = **3.2897 σ** (L_C = 1.6449 σ) | bisection of erfc | 1e-12 |
| E10-4 | heritage regression | u₁ = u₂ = 0.1 dB, r = 0.5 | u_diff = **0.1 dB** (0.1414 if r = 0) | formula | 1e-15 |

## 4. Measurement contracts (proposed)

Common to all four: inputs are DSP-Lab captures with declared rate, length, channel map and time origin; every
reported value carries its unit suffix (C4), its validity status and, from M2.10, an `uncertainty` object whose
status is `not_estimated` or `statistical_only` until a budget is validated; errors use stable codes (prefixed names
below are provisional, Q7-3, Q8-2, Q9-2, to be collision-checked against `errors.py`); characterisation is separate
from evaluation (C9); a profile verdict never changes a measured value.

### 4.1 M2.7 stereo and multichannel

| Quantity | Definition (plan) | Output fields | Conventions pending | Errors / status |
|---|---|---|---|---|
| correlation | Pearson, mean removed (s2.1) | `correlation_coefficient`, `correlation_coefficient_uncentred`, `dc_*` | Q7-4 secondary field | zero variance → ERROR (`NO_CORRELATION` if identical meaning, Q7-3) |
| ICTD | lag of max \|ρ(τ)\| or of ρ(τ), stated (s2.2) | `ictd_samples`, `ictd_s`, `ictd_basis` | Q7-1 sign (R lags L positive) | dispersive → no ICTD; phase difference instead |
| ΔG, Δφ, Δτ | s2.3 from M2.1 H_L, H_R | `gain_mismatch_db_re_left`, `phase_difference_rad`, `group_delay_difference_s` | Q7-1, Q7-4 | bins invalid in either path invalid |
| H_ij, crosstalk, isolation | s2.4, sequential or disjoint-bin excitation | `h[i_out][j_in]`, `crosstalk_db_re_direct`, `gxx_condition` | Q7-2 index order and crosstalk reference | singular G_xx → `MIMO_EXCITATION_SINGULAR` (provisional) |
| M/S, mono change, width | s2.5–2.6 | `mono_sum_change_db`, `width_s_over_m_db` per band | Q7-2 scaling (½ proposed) | — |
| coherence, LF coherence | s2.7 | `coherence`, with n_d, ν_eff (C6), N_seg, window, overlap, ICTD | Q10-2 (ν_eff) | ICTD not small against N_seg and not compensated → `unsupported` |

**Unsupported (reported as such, never measured):** time-varying stereo devices for ICTD (`time_varying`, F7-15);
perceptual width, IACC and binaural models (R7-4, out of scope); multichannel beyond the validated 2×2 and one 1×N
case; leakage arrivals in captures whose usable band ends below M2.2 revision 2's 2.5 kHz minimum; coherence "decorrelated / coherent" claims before a
preregistered false-positive study.

### 4.2 M2.8 dynamics and envelopes

| Quantity | Definition (plan) | Output fields | Conventions pending | Errors / status |
|---|---|---|---|---|
| static curve | complex gain at the stimulus frequency after settling (s2.2), stimulus coordinates (s2.1) | points with slope `_db_per_db`; `level_convention: sine_peak_dbfs` | Q8-1 | grid not beyond T ± W/2 → `DYN_LEVEL_GRID_INSUFFICIENT`; R or W `not_identifiable` |
| threshold, ratio, knee, makeup | asymptote intersection; fit is interpretation layer (s2.3–2.4) | `threshold_db` (asymptote), `gain_reduction_onset_db`, `ratio`, `knee_width_db`, `makeup_db`, fit residual and covariance (C18) | Q8-1 | poor fit reported, never forced |
| attack, release, hold | crossing definitions (a)/(b)/(c) with step levels, criterion, frequency, trace (s2.5) | `attack_s`, `release_s` + mandatory metadata | Q8-1; R8-1 owner | metadata missing → value not reported (`DYN_CROSSING_UNDEFINED`) |
| gain trace | carrier line fit per frame, frame centre (s2.6) | `gain_trace_db`, `time_resolution_s` | — | not settled → `DYN_NOT_SETTLED` |
| lookahead, linking, overshoot, LF modulation | s2.7–2.10 | `lookahead_s`, `linking_delta_gr_db`, `overshoot_db_re_ceiling` (sample peak), ripple and lines | — | — |

**Unsupported:** inter-sample (true-peak) overshoot and loudness (DSP-023/024, LIM-11); feedback compressors without a
converged fixed-point reference (R8-3); multiband dynamics (R8-4); look-ahead limiters with true-peak detection
(R8-5); "static" gain of detectors with ripple until the periodic-state reference exists (R8-2); device-coordinate
thresholds without a declared detector model; anything resting on C19 or M2.5 is `experimental` (s1).

### 4.3 M2.9 reverb and delay

| Quantity | Definition (plan) | Output fields | Conventions pending | Errors / status |
|---|---|---|---|---|
| EDC | Schroeder backward integration, E(0) at the declared origin (s2.1) | `edc_db` | Q9-1 normalisation and origin | — |
| EDT, T20, T30 | least squares between **first** crossings, T = −60/slope (s2.2) | `edt_s`, `t20_s`, `t30_s`, each with range, points, residual; T30/T20 indicator | Q9-1 | range not reached → `DECAY_RANGE_NOT_REACHED` |
| capture and noise conditions | bias tables (s2.4–2.5) | `pnr_db`, `capture_over_t60` | rule symbolic (M2.10) | `DECAY_EXCEEDS_CAPTURE`, `DECAY_NOISE_LIMITED` |
| stability | EDC or windowed-energy growth (s2.8) | `unstable`, growth rate | — | `DECAY_UNSTABLE` |
| delay accuracy | M2.2 arrival vs declared, exact rationals (s2.9) | `tap_delay_samples`, `tap_delay_s`, per-repeat gain error | — | M2.2 restrictions inherited |
| modulation, stereo decay | s2.10–2.11 (M2.6, M2.7 reuse) | sideband lines; per-window coherence | — | — |

**Unsupported:** a single decay time for non-exponential designed decays (gated, reverse, modulated: F9-14 "no single
decay time"); decays longer than the capture (`decay_exceeds_capture`, not unstable); per-band decay until the
filter-bias criterion is derived (s2.6); any statement of ISO 3382 or IEC 61260 conformance; early reflections in dense
regions (LIM-76) and in captures below M2.2's 2.5 kHz minimum; noise compensation by Chu- or Lundeby-type procedures until
they are reproduced from the papers.

### 4.4 M2.10 uncertainty

| Item | Definition (plan) | Output | Pending |
|---|---|---|---|
| uncertainty record | s2.3: status, components (type, distribution, u, sensitivity, dof, source, correlation group), combined u, ν_eff, k, coverage, expanded U, method, validity domain, coverage validation | `uncertainty` object | Q10-1 |
| status rule | `budget` only when every applicable component is listed or argued negligible **and** coverage is validated in the stated domain; otherwise `statistical_only` or `not_estimated` | — | Q10-1 |
| averaged spectra | ν_eff by Welch (1967) for overlapped segments (s2.4) | `nu_eff` with formula | Q10-2 (mandatory) |
| detection | `decision_threshold` (α), `detection_limit` (α, β) with noise model; "not detected" carries L_D (s2.6) | shared vocabulary | Q10-3 |
| regression differences | u_diff with covariance (s2.7) | `u_diff` | tolerance: owner |
| derived thresholds | s3 pattern; targets from the owner | symbolic forms only | Q10-4, P7 |

**Unsupported:** any `budget` outside its validated domain (noise kinds, SNR, n_d) and for real captures (M3, LIM-74);
any numerical threshold without an owner target; intentional heritage noise or distortion counted as uncertainty
(policy §2: it is a measured characteristic).

## 5. Deterministic regression requirements (for any future implementation)

| # | Requirement |
|---|---|
| RR-1 | Regression fixtures are deterministic (closed-form signals, disjoint-bin multisines, exact rationals). A statistical fixture uses a **newly registered** label root, never a spent, reserved, retired or protected one; tests and mutations stop before any registered stream is drawn (standing rule, R3-RULES) |
| RR-2 | Each fixture states its a-priori bound and why (float64 rounding of a sum, sample quantisation ±1, exact rational); s3's bounds are the pattern |
| RR-3 | Verdicts, counts and categorical outcomes are compared exactly on every platform; recomputed floats across platforms only within LIM-21's 10⁻⁸ convention where the contract permits it, never for heritage renders, hashes or acceptance thresholds |
| RR-4 | Every convention has a mutation that a named fixture exposes (plans s7: channel swap, uncentred correlation, \|G_LR\| in width, 1/√2 M/S, ln 9 vs 1/e, peak/RMS 3.01 dB, forward integration, last crossing, ×3 extrapolation, ν = 2K, …) |
| RR-5 | M1, M2.1–M2.6 results, the default configuration and the 198 laboratory verdicts are unchanged; a threshold changes only in a new configuration version with owner approval |
| RR-6 | Runtime within the LIM-81 budgets; long-tail fixtures (R9-3) are kept out of the default suite until a streaming EDC exists |
| RR-7 | Heritage: intentional characteristics (widening, pumping, metallic ringing, low echo density, quantisation noise) are characterised under their profile and never enter a defect class by value alone |

## 6. Unresolved mathematical and engineering questions

| # | Question | Needed before |
|---|---|---|
| U7-1 | Effective-N model for a CI on ρ with autocorrelated audio (Fisher z with a Bartlett-type correction?) and its coverage in coloured noise | any interval on ρ |
| U7-2 | Distribution of γ̂² under γ = 0 for overlapped Hann segments (ν_eff instead of n_d) | any "coherent / decorrelated" claim |
| U7-3 | Limit on the G_xx condition number and on \|D\|/N_seg, from M2.10 targets | M2.7 validity gates |
| U7-4 | Crosstalk reference: direct path or input level (AES17 not read) | Q7-2 |
| U8-1 | Periodic steady state of peak/RMS detectors on a sine by the period map (geometric series), giving the "static" gain with ripple | static curves of real detectors (R8-2) |
| U8-2 | Fixed-point reference for feedback compressors (exact for the quadratic knee, converged otherwise) | R8-3 |
| U8-3 | Gain-trace time resolution against the time constants measured | crossing-time validity |
| U8-4 | The soft-knee formula's primary source (paper not read) | relying on F8-01's form as anything but a fixture family |
| U9-1 | Variance of T20/T30 for noise-like tails (Polack model): analytic or Monte Carlo per family | any decay-time interval |
| U9-2 | Bias and variance of Chu-, Lundeby- and Xiang-type noise compensation, reproduced from the papers | choosing a compensation method |
| U9-3 | Closed-form per-band EDC of an exponential through a known biquad (sum of exponentials) | the per-band filter-bias criterion |
| U9-4 | Time-origin rule (the "20 dB below maximum" attribution is unconfirmed) | EDT reporting |
| U9-5 | Streaming EDC for tails of tens of seconds within LIM-81 | long-tail fixtures |
| U10-1 | Coloured-noise dof (Satterthwaite on the band's PSD variation) and its coverage (LIM-101) | C6 closure |
| U10-2 | Coverage counting with correlated bins (decimation or cluster-robust intervals) | any coverage study |
| U10-3 | Calibration factor κ(n_d, γ²) for first-order H1 errors beyond the cells tested (1.02–1.08) | derived coherence threshold |

## 7. Experimental analysis versus production acceptance

| Stage | What it may claim | Who decides |
|---|---|---|
| This document | proposed definitions, verified closed forms (s3), record-level citations | — |
| Experimental analysis (future, if authorised) | values with `statistical_only` or `not_estimated` uncertainty, labelled experimental, on fixtures and DSP-Lab captures | engineering, reviewed |
| Contract adoption | field names, codes, conventions Q7-1…Q10-3 | integration authority (C12: none changed now) |
| Production acceptance of a measurement | its contract, preregistered statistics evaluated once on held-out roots, mutation coverage, cross-platform verdicts, baselines unchanged | independent reviewer, then owner |
| Production gates and thresholds | derived from owner targets (Q10-4) and validated operating characteristics | owner (targets, configuration version), reviewer (evidence) |

No step above is taken by this document. **No production contract promotion without independent review** (R3-M27).
