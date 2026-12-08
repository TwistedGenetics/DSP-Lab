# M2.4 implementation plan: oversampling and resampling measurement (specification only)

| | |
|---|---|
| Status | **Specification and research only** (Workstream C of owner directive 15, `docs/governance/reviews/2026-12-01_15_OWNER_ACCELERATED_PARALLEL_PROGRAMME.txt`). No M2.4 source code, lab case, configuration or fixture generator exists or may be written until M2.4 is separately authorised. M2.3 is specified but not implemented; M2.2 is at its closure checkpoint. |
| Branch | `research/m2.4-resampling`, created from `4d9e57a`; worktree `/home/claude/wt/m2.4` |
| Inputs read | `CLAUDE.md`, `AGENTS.md`, `docs/MATHEMATICAL_CONTRACTS.md` (C1–C13), `docs/M2_3_IMPLEMENTATION_PLAN.md` (§1–15 and Part B R1–R18), `docs/governance/HERITAGE_DSP_PROTECTION_POLICY.md`, `docs/M2_IMPLEMENTATION_PLAN.md` (M2.4 row), `docs/MEASUREMENT_MATHEMATICS.md` (M2.1), `docs/M2_2_IMPLEMENTATION_PLAN.md`, `docs/M2_BACKLOG.md`, `docs/ACCEPTANCE_CRITERIA.md`, `docs/RESEARCH_LIBRARY.md`, `docs/LIMITATIONS_REGISTER.md`, `src/dsp_lab/errors.py` |
| Verification | Scripts `scripts/research/m2_4/*.py` (committed at `95d9404`), results `results/research/m2_4/*.json`. Every result records the commit, Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1, `OMP_NUM_THREADS=1` and its runtime. The internal runtimes of the six scripts sum to 2.5 s on the shared two-CPU development machine. |
| Scope source | `docs/M2_IMPLEMENTATION_PLAN.md` §8 (M2.4 row), directive 15 §3 (Workstream C), M2.3 R1 capability E boundary |

Labels follow M2.3: **Established** marks a standard result with a cited source. **Proposed** marks an engineering choice of this plan that needs validation. **Verified here** marks a statement checked numerically in this cycle; the claim ID (for example `LM-1`) names the script and the JSON record. Notation:
- fs_in, fs_out: input and output sample rates;
- L/M: the reduced ratio fs_out/fs_in, with gcd(L, M) = 1;
- fs_h = L·fs_in: the high (prototype) rate;
- h: the prototype filter at fs_h, with taps on indices j₀ … j₀ + L_h − 1;
- H(e^{jω}) = Σ_j h[j] e^{−jωj}, with ω in rad per high-rate sample;
- ρ: the read increment in input samples per output sample (ρ = M/L for a converter, the pitch ratio for sample playback);
- ν: normalised frequency in cycles per sample of the stated rate.

## R1. Final scope and boundaries

M2.4 **characterises** sample-rate converters and fractional-delay elements as linear periodically time-varying (LPTV) systems. Every result is an objective characterisation: values, uncertainty, identifiability, validity and trust. Profile evaluation (R13) is a separate, later layer.

| Capability | In M2.4 | Boundary |
|---|---|---|
| A. Integer interpolation (↑L and anti-imaging filter), including hold (ZOH) and linear-interpolation upsamplers | passband, stopband, images by order, DC gain, prototype IR, latency, ringing | — |
| B. Integer decimation (anti-alias filter and ↓M) | passband, stopband, decimation aliases, latency | aliasing *produced by a nonlinear source* before the decimator: M2.3 C |
| C. Rational L/M conversion (polyphase), including 44.1 ↔ 48 kHz | as A and B; exact image and alias map (R3 REF-LM-MAP) | — |
| D. Arbitrary-ratio conversion (continuous kernel, Farrow, asynchronous SRC as a black box) | ratio estimate, kernel recovery for a fixed kernel, images | clock drift between physical devices: M7 hardware |
| E. Fractional-delay filters (Lagrange FIR, Thiran all-pass, Farrow, windowed-sinc FD) | magnitude, phase-delay and group-delay error against the declared delay; validity bandwidth; stability | — |
| F. Oversampling round trips (↑L, process, ↓L), linear part only | latency, alignment, passband and stopband of the pair | the nonlinearity between the filters: M2.5, and its folds: M2.3 C |
| G. Variable-rate playback (sampler pitch by rate): drop-sample (hold), linear, cubic (Keys or Hermite), Lagrange, windowed sinc; constant and time-varying ratio | pitch-dependent images and their folds, droop, latency | wavetable oscillators, mipmaps, frame morphing: M2.6 |
| H. Dry/wet alignment of a resampled path against a dry path | alignment error, comb residual | echo detection: M2.2 |

Quantities measured: passband ripple and droop, stopband attenuation per declared region, transition band, DC gain, image and alias levels with exact locations, prototype impulse response, latency and group delay (input-sample, output-sample and second units), pre- and post-ringing, dry/wet alignment, fractional-delay error, and pitch-dependent reconstruction artifacts.

**Milestone boundaries.**

| Milestone | Owns | M2.4 relation |
|---|---|---|
| M2.1 (accepted) | single-rate LTI transfer function, phase, group delay, impulse response, validity masks | M2.4 reuses it unchanged on three LTI objects: the recovered prototype at fs_h (R5.2), fractional-delay filters (R5.4) and round trips ↑L·H·G·↓L, which are LTI (PP-3). M2.1 refuses unequal rates (`RATE_MISMATCH`); M2.4 is the only path for them |
| M2.2 (closure) | detection of secondary arrivals; classification of ringing as not-an-echo (`secondary._ringing`) | M2.4 measures the converter's own ringing from its prototype with the same pre/post definitions, and can declare the filter type to M2.2. It detects no echoes |
| M2.3 (specified) | fold calculator, exact rational plans, line estimator, detection statistics, collision rules, classification E of resampling artifacts | M2.4 uses these primitives without re-specifying them (R2). M2.3 E *classifies* images and decimation aliases so they are never reported as aliasing; M2.4 *characterises* the converter and supplies the component map that E consumes |
| M2.5 | nonlinear behaviour, including inside oversampled stages and ADAA | M2.4 supplies the measured or certified up/down filter responses; it does not measure the nonlinearity |
| M2.6 | oscillator and wavetable quality (single-cycle tables, mipmaps, morphing) | the kernel mathematics is shared (one reference module, R2). M2.4 owns playback of recorded material and SRC; M2.6 owns oscillator metrics |
| M2.10 | uncertainty budgets | M2.4 reports per-measurement intervals only (C8) |

Out of scope: perceptual assessment; distortion of nonlinear or fixed-point converters, beyond reporting unexplained lines at the black-box level (M2.3 §7); product integration (M3, not authorised).

## R2. Module boundaries and shared-primitive dependencies

| Module (planned) | Responsibility | May import | Must not import |
|---|---|---|---|
| `dsp_lab/reference/resampling.py` | L/M component map, collision classes, polyphase index maps (prototype recovery), hold, linear and Dirichlet closed forms, Lagrange and Thiran closed forms (float and exact rational), Farrow matrices (centred variable), certified band figures (R3 REF-SPEC) | NumPy, standard library, `dsp_lab.reference.aliasing` (M2.3: fold calculator, kernel spectra) | `dsp_lab.analysis`, `dsp_lab.runner`, `dsp_lab.signals`, SciPy |
| `dsp_lab/analysis/resampling.py` | plans for converter stimuli, line reading through `analysis/lines.py`, prototype recovery from impulse captures, band figures of a recovered prototype, model-consistency check, latency, ratio estimation, time-varying tracks, record | `analysis.lines` (M2.3), `analysis.transfer` and `analysis.impulse` (M2.1), `config`, `errors` | `dsp_lab.reference`, `dsp_lab.signals.resamplers` |
| `dsp_lab/signals/resamplers.py` | mock converters, correct and defective, as direct time-domain sums (no FFT, no SciPy) | NumPy, standard library | analysis, reference |
| `dsp_lab/runner/cases_m2_4.py` | lab cases LAB-RS-* | analysis, reference (expected values), policy | — |
| `dsp_lab/runner/measurement_gate.py` (extension) | resampling validity conditions | analysis results only | analysis internals |
| `scripts/m2_4/` | statistics archives, mutation fixtures, performance | all | — |

**Shared primitives (used, not re-specified).**

| Primitive | Owner (C13) | M2.4 use | Before M2.3 exists |
|---|---|---|---|
| Fold calculator, exact rational arithmetic (C2; M2.3 §2) | M2.3 `reference/aliasing.py` | REF-LM-MAP folds every high-rate component at fs_out | `scripts/research/m2_4/_common.py::fold_provisional`, labelled a **provisional research reference, not an accepted method**; research scripts only |
| Frequency-selection procedure (M2.3 §4.2) | M2.3 | R5.1 adds the converter constraint (residue classes) | the rule is Verified here (LM-5); procedure unchanged |
| Line estimator with covariance (C3, C8; M2.3 R5.2) | M2.3 `analysis/lines.py` | all line readings, including non-coherent and noisy | coherent DFT bins under C1, C3 and C4 (rectangular window, coherent plans only) in the research scripts |
| Detection statistics: Rayleigh, Rice, F, union bound (M2.3 §5) | M2.3 | image and alias detection, upper bounds | none needed for the deterministic research checks |
| Interpolation-kernel spectra (M2.3 R3 B) | M2.3 `reference/aliasing.py` | REF-KERNEL, REF-PLAYBACK | the Keys closed form is Verified here (KS-1) and proposed for deposit in the M2.3 module (R17) |
| Transfer, IR, group delay, masks (M2.1) | `analysis/transfer.py`, `analysis/impulse.py` | prototype at fs_h, FD filters, round trips | — (accepted) |
| Ringing statistics (M2.2) | `analysis/secondary.py` | definitions of pre/post energy, extent and main-lobe half-width | — (frozen) |
| Convergence records (C10) | Workstream F | kernel quadrature, arbitrary-ratio references | records written by hand in the research JSON |
| Validity, trust and gate (C9) | `runner/measurement_gate.py` | R7 statuses | — |
| Profiles and finding classes | Heritage policy, evaluation layer | R13 | — |

Import rules are enforced by tests (R9). The reference-to-reference import (`resampling` → `aliasing`) keeps one fold calculator.

## R3. Independent references and their limits

| ID | Reference | Type | Status | Applicability and limits |
|---|---|---|---|---|
| REF-POLY | Polyphase form y[n] = Σ_k x[k] h[nM − kL] ≡ zero-stuff by L, filter by h, keep every M-th sample | exact | Established (Bellanger et al. 1976; Crochiere and Rabiner 1981; Vaidyanathan 1990). **Verified here** PP-1: direct sum, stuff-convolve-decimate and `scipy.signal.upfirdn` agree to 4.4 × 10⁻¹⁶ relative over 7 ratios up to 160/147 | time-invariant prototype; finite taps |
| REF-NOBLE | G(z^M) then ↓M ≡ ↓M then G(z); ↑L then G(z^L) ≡ G(z) then ↑L | exact | Established (Vaidyanathan 1990, 1993). **Verified here** PP-2 (4.1 × 10⁻¹⁶) | — |
| REF-RT | ↑L, H, G, ↓L is LTI with taps p[m] = (h∗g)[mL] and P(e^{jω}) = (1/L) Σ_{k=0}^{L−1} Q(e^{j(ω−2πk)/L}), Q = HG | exact | Established (decimation identity; Crochiere and Rabiner 1981). **Verified here** PP-3 (2.0 × 10⁻¹⁴) | the round trip of a *linear* pair only |
| REF-RT-LP | For symmetric h and g, p is symmetric (exact linear phase, delay (L_h + L_g − 2)/(2L) input samples) iff L divides L_h + L_g − 2, or p has one tap | exact | Proposed (derived here). **Verified here** PP-6: 0 disagreements in 2420 cases (L = 2…6; lengths 3…24). First run: 4 disagreements, all single-tap round trips; the rule was refined to include them | otherwise the group delay deviates; observed 3.7 × 10⁻⁴ samples for L = 4, lengths 63/65, with aliased terms at −97.2 dB |
| REF-NYQ | Windowed sinc with cutoff 1/(2L) cycles per sample and centre tap 1 is Nyquist(L): h[c + mL] = 0 (m ≠ 0); Σ_{k} H(e^{j(ω−2πk/L)}) = L·h[c]·e^{−jωc}; the interpolator passes input samples unchanged | exact | Established (L-th band filters; Vaidyanathan 1993, record verified, chapter not re-read). **Verified here** PP-4 (2.0 × 10⁻¹³) | holds for any symmetric window; the half-band case is L = 2 |
| REF-LM-MAP | For a real tone A cos(2πft + φ), the steady-state output holds exactly L real components g_i = f + i·fs_in (i = 0…L−1). Each has complex amplitude s_i = (A/L)·e^{jφ}·H(e^{j2πg_i/fs_h}) and is observed at the fold of g_i at fs_out: conjugated when the signed residual r < 0, real at DC or Nyquist, and summed coherently where folds coincide. Nothing else is present | exact (rational frequencies, float64 amplitudes) | Proposed (derived from REF-POLY and M2.3 §2–3). **Verified here** LM-1/2/3: six cases (2/1, 3/2, 2/3, 160/147, 147/160, a planned collision); max error 3.0 × 10⁻¹⁶ A on predicted bins, 1.5 × 10⁻¹⁶ A elsewhere, 6.2 × 10⁻¹¹ relative on lines ≥ 10⁻⁶ A | time-invariant polyphase converter; coherent periodic steady state |
| REF-LM-FOLD2 | The two-stage fold (first at fs_h, then at fs_out, with net conjugation if exactly one residual is negative) equals the direct fold at fs_out, because M·fs_out = L·fs_in | exact | **Verified here** LM-4 (0 inconsistent components) | gives the labels: image order k from the fs_h fold, decimation fold m from the fs_out fold |
| REF-LM-PLAN | Coherent design N_in = M·u, N_out = L·u. The L components of tone c occupy exactly the output bins ≡ ±c (mod u). Tones c₁, c₂ share a bin iff c₁ ≡ ±c₂ (mod u). A tone meets itself, DC or Nyquist iff 2c ≡ 0 (mod u) | exact | Proposed (derived here). **Verified here** LM-5: 0 disagreements in 53 679 direct checks (L, M ≤ 7, u ≤ 12) and in all six cases | consequence: T tones need u ≥ 2T + 2 (R5.1) |
| REF-PROTO | Impulses at input positions covering every residue mod M give y[n] = h[nM − k₀L]; together they recover every tap of h | exact | Proposed (index map). **Verified here** PP-5: bitwise recovery, separate captures and one capture with spaced impulses (S ≡ 1 mod M, S·L > L_h), five ratios up to 160/147 | time-invariant prototype; outputs not re-quantised |
| REF-ZOH | Hold by Q (h = ones(Q)): H = e^{−jω(Q−1)/2} sin(ωQ/2)/sin(ω/2). Image-to-intended ratio for image order k: \|sin(πν/Q)/sin(π(k ± ν)/Q)\|. Continuous limit: sinc(ν), ratio ν/(k ± ν) | exact | Established (ZOH; Oppenheim and Schafer 2010). **Verified here** ZL-1/2 (3.9 × 10⁻¹³), ZL-4 (3.2 × 10⁻¹⁶ against measured lines) | the continuous ratio deviates from the discrete device by 37–51 % at Q = 2…8 (ZL-4 record); the discrete form is the reference |
| REF-LIN | Linear interpolation by Q (centred triangle, 2Q − 1 taps): H = (1/Q)(sin(ωQ/2)/sin(ω/2))², real; continuous limit sinc²(ν) | exact | Established. **Verified here** ZL-1/2. ZL-3x: the relative magnitude errors of both limits are exactly x/sin x − 1 and (x/sin x)² − 1, x = πν/Q (1.97 × 10⁻¹⁰). ZL-3o: order 2 where x ≤ 0.1 (deviation 1.0 × 10⁻³). The pre-declared ZL-3 (order within 0.05 for Q ≥ 8 up to ν = 2.6) **failed** (0.24): at x ≈ 1 the error is pre-asymptotic. It is kept as recorded | — |
| REF-PLAYBACK | Playback of a periodic loop at a rational ratio ρ = P/Q with continuous kernel k_c (y[n] = Σ_m x[m] k_c(nρ − m)) is the L/M converter with L = Q, M = P and h[j] = k_c(j/Q) | exact | Established in continuous-kernel form (Smith, resampling home page; Ramstad 1984); the equivalence is **Verified here** ZL-5a (1.1 × 10⁻¹⁶, drop-sample and linear, ρ = 7/5, 3/8, 5/4) and ZL-5b (lines follow REF-LM-MAP, 3.3 × 10⁻¹⁶ A) | irrational or time-varying ρ: R5.7, R5.8 |
| REF-POISSON | Q·Σ_t K(ν + tQ) = DTFT of k_c sampled at 1/Q (symmetric partial sums). It holds for the triangle exactly. For the hold it holds only with half-value end taps [½, 1, …, 1, ½], giving e^{−jπν} sin(πν) cot(πν/Q) | exact (sum), converged (partial sums) | Established (Poisson summation). **Verified here** ZL-6a (3.5 × 10⁻¹⁶), ZL-6b (2.1 × 10⁻⁵ at T = 2¹⁵, decreasing as 1/T), ZL-6c: the device hold ones(Q) differs from the half-value form by the factor 1/\|cos(πν/Q)\| (5.3 × 10⁻¹⁵) | **a sinc model of a discrete hold mispredicts images by up to 10.2 dB at Q = 2** and 0.08 dB at Q = 64 (tested ν). This is the M2.3 R3 discontinuity-sampling convention, made quantitative |
| REF-KERNEL | Continuous spectra: hold e^{−jπν}sinc ν; triangle sinc²ν. Keys cubic with parameter a: K(ν) = 3/(πν)²[sinc²ν − sinc 2ν] + 2a/(πν)²[3 sinc²2ν − 2 sinc 2ν − sinc 4ν]. 4-point Lagrange: quadrature only | exact (closed forms); converged (Lagrange-4) | Keys kernel: Established (Keys 1981); its frequency response is analysed by Park and Schowengerdt 1983 (record verified, paper not read). The closed form above is **Verified here** KS-1 against Gauss–Legendre quadrature, a = −0.5, −0.75, −1 (5.8 × 10⁻¹³; converged at 32 nodes per unit piece) | observation: the closed forms vanish at the non-zero integers, and the Lagrange-4 quadrature gives \|K\| ≤ 1.5 × 10⁻¹⁵ at ν = 1, 2, 3 (partition of unity) |
| REF-LAGRANGE | h[n] = Π_{k≠n}(D − k)/(n − k), n = 0…N; maximally flat at ω = 0 | exact | Established (Laakso et al. 1996). **Verified here** FD-1: equals the direct solution of the moment system Σ h[n] n^p = D^p (7.6 × 10⁻¹¹, N ≤ 8). FD-2: error ∝ ω^{N+1} (slope deviation ≤ 0.025). FD-3: odd N with D = N/2 is symmetric | float solve conditioning grows with N |
| REF-THIRAN | H(z) = z^{−N}A(z^{−1})/A(z), a_k = (−1)^k C(N,k) Π_{n=0}^{N} (D − N + n)/(D − N + k + n); maximally flat group delay; stable for D > N − 1 | exact | Established (Thiran 1971; Laakso et al. 1996). **Verified here** FD-4x: equals the unique exact rational solution of the 2N × N Taylor system Σ_k a_k[(N − k)^p − (D + k)^p] = 0, p = 1…2N (consistent, rank N; N = 1…8, 32 cases, 0 mismatches). FD-4b: τ(0) = D (4.4 × 10⁻¹⁵); τ − D ∝ ω^{2N} (slope deviation ≤ 0.094). FD-4c: a₁ = (1 − D)/(1 + D). FD-4d: pole radius ≤ 0.9993 on the grid D ∈ (N − 1, N + 4], N ≤ 6 | the pre-declared float64 least-squares check FD-4a **failed** at N = 6 (1.0 × 10⁻⁶ against 10⁻⁸) through conditioning, with a residual at rounding level. Observed instability below N − 1: radius 1.23–1.47 at D = N − 1.3 |
| REF-FARROW | Branch filters c[n, m] (coefficient of D^m in the Lagrange tap h_n(D)); output Σ_m D^m (c[·, m] ∗ x) by Horner's rule | exact | Established (Farrow 1988; Erup, Gardner and Harris 1993). **Verified here** FD-5x: exact rational identity (220 checks, N ≤ 8) | the pre-declared float64 check FD-5 (D ∈ [0, N], tolerance 10⁻¹³) **failed** for N ≥ 5 (2.4 × 10⁻¹² at N = 7). The centred variable d = D − N/2 gives 7.1 × 10⁻¹⁵ (observation). The reference uses the centred form |
| REF-SPEC | Certified band figures of a declared FIR from its taps (R5.2): g = \|H\|² is a trigonometric polynomial of degree n = L_h − 1. Taylor expansion of order K − 1 at each grid point (derivatives by exact sums over the autocorrelation), with remainder (δ/2)^K n^K ‖g‖∞ / K! from Bernstein's inequality and ‖g‖∞ ≤ (Σ\|h\|)². This bounds g above and below on every grid cell | certified bound (proposed C10 type) | Bernstein's inequality: Established (Borwein and Erdélyi 1995). Procedure: Proposed. **Verified here** KS-2: encloses the Brent-refined extrema and an 8–64× denser grid; certificate − refined ≤ 8.3 × 10⁻⁴ dB (two designs, 129 and 2561 taps). The plain second-order bound on the same grid is only −42 dB re passband: useless for −100 dB stopbands | FIR only. The floating-point error of the grid sums is not yet in the bound (R16) |
| Context | AES17-2020 has alias and image attenuation tests (§6.6.6, §6.6.7) and delay and group-delay measurements (§6.8), per the AES preview and table of contents | standard | cited only; not read in full; no method taken from it | — |

Design formulas (Kaiser 1974 windows, equiripple designs) only generate fixture taps. They are never expected values: every expected value is computed from the declared taps.

## R4. Fixtures

Ground truth is exact (R3) or a converged reference with a C10 record. Production code is never its own reference. IDs are planned, not implemented. Mock converters are direct time-domain sums (`signals/resamplers.py`).

**Correct converters.**

| ID | Fixture | Ground truth |
|---|---|---|
| LAB-RS-001 | 2× half-band windowed-sinc interpolator (Nyquist(2)) | REF-NYQ (input samples preserved), REF-LM-MAP, REF-SPEC from taps |
| LAB-RS-002 | 2× decimator with the same filter; tones above fs_out/2 | REF-LM-MAP (decimation aliases), REF-SPEC |
| LAB-RS-003 | 4× Kaiser sinc, 129 taps (KS-2 design 1: stopband −99.900 dB, ripple 1.85 × 10⁻⁴ dB) | REF-SPEC certificate |
| LAB-RS-004 | 3/2 and 2/3 polyphase | REF-LM-MAP, REF-LM-PLAN |
| LAB-RS-005 | 160/147 and 147/160 (44.1 ↔ 48 kHz), 2561 taps | REF-LM-MAP (160 or 147 components per tone), REF-SPEC |
| LAB-RS-006 | Round trips 2× and 4×, matched and mismatched filter lengths (integer, half-sample and quarter-sample latency) | REF-RT, REF-RT-LP |
| LAB-RS-007 | Hold-by-Q upsampler, Q = 2, 4, 8, 64 | REF-ZOH (discrete form) |
| LAB-RS-008 | Linear-interpolation upsampler | REF-LIN |
| LAB-RS-009 | Playback at ρ ∈ {7/5, 3/8, 5/4} with drop-sample, linear, Keys a = −0.5 and Lagrange-4 kernels | REF-PLAYBACK, REF-KERNEL |
| LAB-RS-010 | Lagrange FD, N = 1…7, D on a grid including D = N/2 | REF-LAGRANGE |
| LAB-RS-011 | Thiran all-pass, N = 1…6, D ∈ (N − 1, N + 2] | REF-THIRAN (exact rational coefficients) |
| LAB-RS-012 | Farrow (Lagrange, N = 3 and 5), constant D and D changing every sample | REF-FARROW (centred form) |
| LAB-RS-013 | Arbitrary-ratio windowed-sinc kernel converter at an irrational ρ | continuous kernel spectrum, converged (C10) |
| LAB-RS-014 | Time-varying ratio: linear and exponential glide, vibrato | declared read positions (exact local reference); instantaneous-frequency tracks (R5.8) |

**Defective converters** (each must be rejected or flagged by the named check).

| ID | Defect | Expected exposure |
|---|---|---|
| LAB-RS-N01 | Zero-stuffing without an anti-imaging filter | every image at the intended level (0 dB re intended; all components at A/L, exact) |
| LAB-RS-N02 | Dry/wet compensation rounded to whole samples when the round trip has a half-sample latency (REF-RT-LP false) | alignment error 0.5 sample; null residual \|1 − e^{−jω/2}\| (exact) |
| LAB-RS-N03 | Polyphase branches in the wrong order | lines off the REF-LM-MAP prediction; prototype recovery gives permuted taps |
| LAB-RS-N04 | Gain normalisation missing (1/L or L) | passband error ±20·log₁₀ L dB |
| LAB-RS-N05 | Decimator without an anti-alias filter | decimation aliases at full level |
| LAB-RS-N06 | One prototype tap perturbed | certified stopband of the perturbed taps (REF-SPEC) |
| LAB-RS-N07 | Thiran with D < N − 1 | unstable (FD-4d observation) → `NON_FINITE` or a stability flag |
| LAB-RS-N08 | Farrow with one wrong coefficient | FD error against REF-FARROW at known D |
| LAB-RS-N09 | Fixed-point rounding inside the converter | quantisation lines not explained by the linear map: `black_box_anomaly` |
| LAB-RS-N10 | Ratio jitter (random read-position error) | `time_variance_exceeds_frame`, model inconsistency |
| LAB-RS-N11 | Output length inconsistent with the declared ratio (dropped samples) | `LENGTH_MISMATCH` |

**Negative controls** (no image, alias or anomaly may be reported): identity (L = M = 1); integer delay; a single-rate linear filter declared as 1/1; noise only; an exactly band-limited periodic resampler (DFT-domain, coherent periodic input), whose images are at rounding level; an intended tone inside the transition band (attenuated intended, not an image).

**Heritage fixtures** (R13). No historical hardware claim is made. Each fixture implements a *documented model* that the owner supplies or approves.

| ID | Fixture | Purpose |
|---|---|---|
| LAB-RS-H01 | Hold reconstruction (no anti-imaging filter) at a reduced playback rate | images characterised with the discrete hold form (REF-ZOH, REF-POISSON) |
| LAB-RS-H02 | Drop-sample playback at ρ = 7/5 (pitch up) and 3/8 (pitch down) | pitch-dependent folded images from the documented model |
| LAB-RS-H03 | Linear-interpolation playback | as H02 |
| LAB-RS-H04 | One capture of H01 evaluated under P1 and P3 | identical values, different verdicts |
| LAB-RS-H05 | Playback with a declared bit depth | joint with the M2.3 C quantiser references |

## R5. Numerical algorithms

### R5.1 Frequency plans for converters (extends M2.3 §4.2)

1. Coherent periodic design: an input loop of N_in = M·u samples, with output period N_out = L·u. Tone c (input bin) has f = c·fs_in/N_in. Every component of REF-LM-MAP lies on an output bin (Verified here: LM-1 needs this; the script raises on a non-integer bin).
2. **Residue-class constraint (REF-LM-PLAN).** Each tone takes one class pair {c, −c} mod u. Pairs must be distinct. Classes with 2c ≡ 0 (mod u) are excluded unless a self-collision, DC or Nyquist component is intended. With T tones, u ≥ 2T + 2, so N_in ≥ M(2T + 2).
   - Finding F-LM-1 (Verified here): an unplanned two-tone stimulus for 147/160 (tones 401 and 601 of 1280; u = 8; both ≡ 1 mod 8) put every component of the second tone in a bin of the first (147 shared bins). The coherent prediction stayed exact (LM-1); the contributions were simply not separable.
3. Settling: with a periodic loop the steady state is exact once the prototype has filled. In captures, discard ⌈L_h/L⌉ input samples (the prototype span) plus the device's declared latency. The record states the rule used.
4. Record the exact rational table per component: (tone, i, g_i, fs_h fold (m_h, r_h), fs_out fold (m, r), image order k, class, bin, predicted amplitude where h is declared).
5. The DC and Nyquist bins are real coefficients (M2.3 §2.3). The planned collision of LM-5 case 6 put one component exactly at the output Nyquist frequency; its real-bin prediction was exact.
6. Otherwise `RESAMPLE_PLAN_INFEASIBLE`, with the best u found.

### R5.2 Band figures: two routes and their consistency

- **Route A, prototype (time-invariant polyphase converters).**
  1. Impulse captures covering every residue mod M (REF-PROTO): M captures, or one capture with spacing S ≡ 1 (mod M), S·L > L_h. Each impulse must keep the device in its linear range.
  2. The recovered h at fs_h is analysed with M2.1 (IR, transfer, group delay).
  3. Band figures come from REF-SPEC on the recovered taps:
     - passband ripple: certified max − min over the declared passband;
     - stopband: certified peak per declared region;
     - DC gain: Σh/L, exact;
     - transition band: root-finding on refined g for the declared levels.
  4. Brent refinement of the 32 largest grid extrema gives the point estimate; the certificate gives the bound.
- **Route B, lines (any converter).** Plan per R5.1 and read complex lines with the M2.3 line estimator.
  - Effective response on the input time axis: H_eff(f) = c_out(f)/c_in(f) = H(e^{j2πf/fs_h})/L for the intended component.
  - Image and alias levels per component, relative to the intended line.
- **Consistency (Proposed).** Every route-B line is compared with its REF-LM-MAP prediction from the route-A taps, per line and in relative terms (see R10 F-LM-2).
  - Agreement within `max_model_inconsistency_rel`: `polyphase_model_consistent`, and the route-A figures are reported.
  - Otherwise `polyphase_model_inconsistent`: route-A figures are withheld and route-B figures are reported with status.
- **Ripple from tones alone is a lower bound** (Verified here KS-3: 16 passband tones gave 8.1 × 10⁻⁵ dB against a certified 1.85 × 10⁻⁴ dB for design 1). A tone-only ripple carries the status `band_figure_tone_sampled`.
- **Noisy captures.** With per-tone simultaneous intervals [ℓ_k, υ_k] of \|H_k\| in dB (Bonferroni over K tones, from the line estimator's covariance), the ripple interval is [max(0, max_k ℓ_k − min_k υ_k), max_k υ_k − min_k ℓ_k] (Proposed).

### R5.3 Image and alias measurement

1. Predict the full component table (R5.1 step 4). The classes are exclusive:
   - `intended`: k = 0, m_d = 0;
   - `decimation_alias`: k = 0, m_d ≠ 0;
   - `image`: k ≠ 0, m_d = 0;
   - `folded_image`: k ≠ 0, m_d ≠ 0.
2. Detection per predicted line uses the M2.3 thresholds (Rayleigh for unknown phase; known-phase Gaussian where the declared prototype fixes the phase). The level comes with a confidence interval (Rice inversion at low SNR) or, when undetected, an **upper bound** (`below_noise_floor`, `stopband_upper_bound_only`).
3. Collisions are coherent sums with conjugation and are not separable from one steady state (M2.3 §3.3): `collision_unresolved`, with the contributor list. A planned collision (LM case 6) is the test vehicle.
4. Stopband attenuation from lines is the worst image or alias with its upper confidence bound. Claims of the form "at least X dB" use upper bounds only.
5. Content not in the table is a black-box anomaly (M2.3 §7). It is never added into image or alias totals.

### R5.4 Fractional-delay and group-delay error

The FD filter is single-rate LTI, so the M2.1 transfer estimate applies.
- Reported against the declared delay D:
  - magnitude error \|H\| − 1;
  - phase-delay error τ_p(ω) − D, with τ_p = −arg H/ω on unwrapped valid segments;
  - group-delay error τ_g(ω) − D (M2.1 methods and error components E2);
  - validity bandwidth: the largest ω_v with \|τ_g − D\| ≤ ε and \|\|H\| − 1\| ≤ ε_m on [0, ω_v].
- Expected values come from REF-LAGRANGE, REF-THIRAN (exact rational coefficients converted once to float64) and REF-FARROW (centred form).
- Thiran: the pole radius is reported; D ≤ N − 1 is flagged.
- A delay that changes every sample is not a transfer function. It is checked sample by sample against REF-FARROW with the declared D sequence, or at the black-box level.

### R5.5 Latency and alignment

- **Units.** A prototype group delay τ_h (fs_h samples) is τ_h/L input samples, τ_h/M output samples, and τ_h/fs_h seconds.
- **Time origin (proposed C3 extension, R17).** Output sample n is placed at input time n·M/L, and output time 0 coincides with input time 0. H_eff then carries the converter latency in its phase.
- **Measured latency:**
  - from the phase slope of H_eff over the passband (route B), or from the recovered prototype (route A, M2.1 group delay);
  - declared and measured latency are reported separately;
  - from periodic data the latency is known only modulo the loop period (`latency_modulo_period`; M2.1 LAB-M2-001 rule; `LATENCY_AMBIGUOUS` reused).
- **Round trips (REF-RT, REF-RT-LP).**
  - Latency (τ_up + τ_down)/L input samples. It is exactly linear-phase iff L divides L_h + L_g − 2.
  - Observed (PP-3): 15.5 samples for 2×, 31/33 taps, which is not an integer.
- **Dry/wet alignment.**
  - The misalignment δ is the difference of the two paths' latencies, estimated as a fractional delay by the phase slope of the wet/dry ratio.
  - The predicted null residual is \|1 − g·e^{−jωδ}\|, with g the passband gain ratio.
  - Integer rounding of a fractional latency is LAB-RS-N02.

### R5.6 Ringing

From the recovered or declared prototype at fs_h, with the M2.2 definitions (pre and post outside the main lobe, energies relative to the main arrival, extent above the floor):
- pre- and post-ringing energy;
- extent;
- the pre/post ratio.

Exact values come from the declared taps. M2.4 never classifies ringing as an echo, and M2.2 never characterises the converter.

### R5.7 Arbitrary and undeclared ratios (Proposed)

1. **Ratio estimate.** ρ̂ = f_in/f_out comes from a coherent intended line, with its uncertainty from the line estimator. A rational P/Q with Q ≤ `max_ratio_denominator` consistent with ρ̂ within its interval is reported as a candidate, never as a fact. Otherwise the converter is treated as arbitrary-ratio (`RESAMPLE_RATIO_UNDETERMINED` only if not even ρ̂ is resolvable).
2. **Kernel recovery by phase scattering** (fixed-kernel converters). Impulses at many input positions m₀ give samples k_c(nρ − m₀ + φ₀). These positions fill [support] densely for irrational ρ. The scattered samples are sorted, and their spectrum is computed by quadrature with a convergence record (C10). Consistency is checked against route-B lines.
3. Adaptive asynchronous converters, whose kernel or ratio drifts, are characterised at the black-box level: ratio track, intended response, unexplained lines.

### R5.8 Time-varying ratio (pitch-dependent reconstruction artifacts)

- **Frame condition.** The ratio change within an analysis frame must be below `max_ratio_drift_per_frame`. Otherwise the status is `time_variance_exceeds_frame` (M2.3).
- **Tracks.** For playback of a tone at ν (cycles per input sample) at ratio ρ(t):
  - intended at ρ(t)·ν;
  - image of order k at the fold of ρ(t)(ν + k), level \|K(ν + k)/K(ν)\| (REF-KERNEL);
  - slope d f_out/dρ = (ν + k)·sign(r). This is the converter analogue of the M2.3 §2.2 sweep-slope test. It separates image orders from each other, and from harmonics of a nonlinear source (which move as hν).
- **Declared read positions.** When the device declares its read-position sequence, the exact local reference is the kernel evaluated at those positions (REF-PLAYBACK without the rational restriction). Without it, the result is at the black-box level.

### R5.9 Gate conditions (orchestration layer)

Claims are withheld (C9) when:
- the ratio declaration and the lengths disagree;
- the plan is infeasible;
- the polyphase model is inconsistent (route-A figures);
- phase coverage is insufficient (route A);
- the frame condition fails;
- a reference is not converged.

## R6. Statistical validity criteria

- **Where statistics apply.** Deterministic software renders are checked against exact references with a-priori rounding tolerances (as M2.1). Statistics apply to:
  - noisy captures (hardware loopback; dithered or re-quantised outputs);
  - detection and upper bounds of near-floor images and aliases;
  - false reports on negative controls;
  - interval coverage of image levels, ripple intervals and delays.
- **Pre-registration.**
  - Criteria, sample sizes and analysis scripts are frozen before calibration (M2.2 cycle-3 procedure: freeze record with configuration and script hashes; the held-out phase refuses to run on a mismatch).
  - Calibration and held-out `SeedSequence` roots are derived from the freeze commit (Proposed: the first 8 bytes of SHA-256 of `"DSP-Lab M2.4 <phase> " + commit`).
  - Excluded roots: every root recorded as spent by M2.2, every root registered by M2.3, and the research seeds of this cycle (2026120401, 2026120402).
  - Held-out results are inspected once and never re-presented as fresh evidence.
- **False reports** (per control family): one-sided Clopper–Pearson 95 % upper bound below 1 %.
  - Verified here ST-1: zero failures need n ≥ 299.
  - ST-2 power when the true rate is 0.1 %, P(pass):

    | n | Largest count of false reports still passing | P(pass) at a true rate of 0.1 % | at 0.3 % |
    |---|---|---|---|
    | 299 | 0 | 0.741 | 0.407 |
    | 500 | 1 | 0.910 | 0.558 |
    | 1000 | 4 | 0.996 | 0.816 |
    | 2000 | 12 | 1.000 | 0.991 |

  - Proposed n = 1000 per family.
- **Coverage** of nominal 95 % intervals: the central 99 % binomial acceptance band, Verified here ST-3: 931–967 of 1000 (462–487 of 500; 1874–1924 of 2000).
- **Detection:** Pd within the Marcum-Q interval at pre-registered SNRs (M2.3 R6).
- **Delay estimates:** bias and spread against the Cramér–Rao bound (as M2.2 LIM-79 practice).
- **Cross-platform:** 0 outcome differences on one archive (R12).

## R7. Error codes and statuses (proposed)

Checked against `src/dsp_lab/errors.py` and M2.3 R7: no collision.

**Exceptions** (the measurement cannot be made):

| Code | Meaning |
|---|---|
| `RESAMPLE_RATIO_INVALID` | declared fs_in, fs_out or L/M not positive, not rational where required, or inconsistent with each other |
| `RESAMPLE_PLAN_INFEASIBLE` | no plan satisfies R5.1 within the declared limits |
| `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT` | route A without impulses on every residue mod M |
| `RESAMPLE_RATIO_UNDETERMINED` | the ratio of an undeclared converter cannot be resolved |

Reused: `LENGTH_MISMATCH`, `RATE_MISMATCH`, `NON_FINITE`, `TOO_SHORT`, `BAD_ARGUMENT`, `BAD_THRESHOLD`, `CONFIG_INVALID`, `NOT_APPLICABLE`, `LATENCY_AMBIGUOUS`, `NON_STATIONARY`, `RANK_DEFICIENT`, `ILL_CONDITIONED`; from M2.3: `ALIAS_REFERENCE_NOT_CONVERGED` (generalisation proposed, R17) and `PROFILE_UNDEFINED`.

**Statuses** (the measurement is made):

| Status | Meaning |
|---|---|
| `intended`, `image`, `decimation_alias`, `folded_image` | component class (R5.3) |
| `polyphase_model_consistent` / `polyphase_model_inconsistent` | route A against route B |
| `prototype_recovered` / `prototype_not_recoverable` | route A outcome |
| `band_figure_certified` / `band_figure_tone_sampled` | REF-SPEC bound, or a tone-only lower bound |
| `stopband_upper_bound_only` | no line detected in a stopband region |
| `ratio_time_varying` | ratio not constant over the capture |
| `latency_modulo_period` | latency from periodic data |
| reused from M2.3 | `collision_unresolved`, `not_identifiable`, `black_box_anomaly`, `below_noise_floor`, `time_variance_exceeds_frame`, `reference_limited` |

**Precedence:** input validity > configuration > ratio declaration > plan > reference > model consistency > resolution > statistics.

## R8. Configuration keys (proposed for a later candidate version)

The version number is not fixed here; M2.3 proposes 8.0.0. Every earlier version stays byte-identical. The candidate is not the default and needs owner approval.

- **`measurement_validity.resampling`:**
  - `false_alarm_probability` (or the shared M2.3 key, if centralised);
  - `max_model_inconsistency_rel`;
  - `min_phase_coverage_fraction` (1.0);
  - `max_ratio_drift_per_frame`;
  - `max_ratio_denominator`;
  - `ripple_confidence_level`, `stopband_confidence_level`;
  - `certificate_max_gap_db`;
  - `reference_margin_db` and `reference_tolerance_ratio` (shared with M2.3: 20 dB, 10×).
- **`method_defaults.resampling`:**
  - `route` (`prototype`, `lines`, `both`);
  - `max_tones`, `max_analysis_length`, `settle_policy`;
  - `certificate_grid_cells_per_lobe` (G ≥ c·n), `certificate_taylor_order` (6), `refinement_candidates` (32);
  - `impulse_spacing_policy`, `group_delay_method` (M2.1);
  - `kernel_scatter_bins`, `frame_length`.
- **`product_acceptance.profiles`:** the M2.3 P1–P4 block, with resampling entries added as owner-approvable data:
  - P1: the draft SRC targets of `ACCEPTANCE_CRITERIA.md` (< 0.01 dB ripple, ≥ 100 dB stopband in defined bands; draft, not approved);
  - P2/P3: model-conformance tolerances;
  - P4: per character specification.

Profiles are read only by the evaluation layer. Gate and orchestration constants are not measurement configuration (C11).

## R9. Test architecture

| Layer | Content |
|---|---|
| `tests/analytic` | Each Verified-here claim becomes a test against the planned reference module: REF-LM-MAP against brute force and direct-sum converters; the REF-LM-PLAN exhaustive check; REF-POLY and REF-NOBLE against `scipy.signal.upfirdn` (tests only); REF-RT-LP exhaustive; REF-ZOH, REF-LIN and REF-POISSON; Lagrange and Thiran exact rational; Farrow exact; Keys against quadrature; REF-SPEC against dense grids |
| `tests/negative` | LAB-RS-N01…N11; mutation counterexamples (R10); contract-level tests where classification cannot expose a mutation |
| `tests/integration` | LAB-RS cases end to end; profile layer (identical values under P1–P4); gate conditions; identical-input cross-platform comparison; retained compact fixtures |
| Independence | Import-graph tests, as `tests/analytic/test_transfer_reference.py`: `reference/resampling.py` imports only NumPy, the standard library and `reference.aliasing`; `analysis/resampling.py` imports neither `reference` nor `signals.resamplers`; `signals/resamplers.py` uses no FFT and no SciPy |
| Statistics | `scripts/m2_4/` generate-once archives with stored stimuli (R12) |

## R10. Mutation strategy

Each mutation needs a targeted deterministic counterexample, or a contract-level test with an independent expected value. An unexposed mutation is reported, never claimed.

| Mutation | Counterexample | Evidence |
|---|---|---|
| Fold at fs_in instead of fs_out | any up-conversion, with a **per-line relative** comparison | **F-LM-2:** with good prototypes the absolute error is only the image level (4.3 × 10⁻⁶ A at 2/1, 1.3 × 10⁻⁴ A at 3/2, 4.6 × 10⁻⁵ A at 160/147), invisible at a 10⁻³ A tolerance. The per-line criterion exposes it in every case (LM-6) |
| Power sum instead of coherent sum | a planned collision (LM case 6) | 2.6 × 10⁻² A absolute, 0.31 per line; not applicable without a collision |
| 1/L omitted | any L > 1 | passband error 20·log₁₀ L |
| Sinc model of a discrete hold | Q = 2 hold | up to 10.2 dB image error (ZL-6c) |
| Continuous hold ratio ν/(k ± ν) at small Q | Q = 2…8 | 37–51 % ratio error (ZL-4 record) |
| Ripple from tones only | KS-2 design 1 | tone ripple 8.1 × 10⁻⁵ dB against certified 1.85 × 10⁻⁴ dB (KS-3) |
| Stopband from the grid maximum without refinement or certificate | contract-level | the grid peak is below the true peak by construction; enclosure test (KS-2a) |
| Prototype phases misassigned (k₀L mod M sign) | REF-PROTO | permuted taps, bitwise mismatch |
| Two-stage fold sign error | LM-4 | inconsistent conjugation |
| Latency in output instead of input samples | any L ≠ M | factor M/L |
| Integer-rounded dry/wet compensation | LAB-RS-N02 | 0.5-sample misalignment |
| Thiran coefficient sign or D offset | REF-THIRAN exact | τ(0) ≠ D |
| Lagrange delay origin (from the centre instead of the first tap) | REF-LAGRANGE | delay error N/2 |
| Ratio-slope test disabled | LAB-RS-014 | image orders misclassified |
| Unexplained lines added to image totals | LAB-RS-N09 | contract-level |
| Profile changes a measured value | LAB-RS-H04 | contract-level (M2.3 R10) |

Lesson for the test design: line-level checks compare **each predicted line relative to its own level**, not only relative to the intended amplitude.

## R11. Computational complexity

| Step | Cost |
|---|---|
| Component map, T tones | O(T·L) exact rational folds |
| H at all components | direct sums O(T·L·L_h). Alternatively one FFT of h on the grid of L·N_in points, on which every g_i/fs_h lies: O(L·N_in·log(L·N_in)) |
| Line reading, coherent | O(N_out log N_out); non-coherent per M2.3 §8 |
| Mock converter (fixture generation) | O(N_out·L_h/L) |
| Prototype recovery | M captures of O(L_h/M + guard) samples each: O(L_h) in total |
| Certificate | K FFTs of size G ≥ c·n: O(K·G log G); refinement O(R·n) per candidate |
| Kernel scatter | O(S log S) for S samples |
| Memory | O(G) for the certificate; O(N_out) for lines |

The measured script runtimes in `results/research/m2_4/*.json` (0.08–1.3 s each) are research-script timings on a shared machine. They are not analyser performance figures.

## R12. Cross-platform validation

As M2.2 cycle 3 and M2.3 R12:
- one generate-once archive with per-array SHA-256;
- **stimuli, declared taps and device outputs are stored** (direct sums may round differently across platforms: LIM-98);
- exact rational plans are stored as `p/q` strings;
- analysis on macOS ARM64, Windows x64 and Linux x64, comparing outcomes and values within stated tolerances.

Prototype recovery is bitwise within one process (PP-5). Across platforms, recovered taps are compared within tolerance.

## R13. Heritage DSP Protection Policy

- **Separation.** The characterisation record (R5) is profile-independent. Evaluation applies the declared profile afterwards. LAB-RS-H04 proves that the values are identical under P1–P4.
- **P1 Reference / High Fidelity.** Upper bounds against the draft SRC targets (not owner-approved).
- **P2 / P3 Heritage.**
  - The reference is the *documented model* of the engine (kernel, hold or interpolation, rate model, bit depth) and its approved baseline, not an ideal converter.
  - Images, droop, imaging folds and limited bandwidth are characterised, not limited.
  - A finding arises only from deviation from the documented model or from the genuine-defect criteria.
  - Model conformance compares measured lines with REF-PLAYBACK predictions from the declared kernel, with owner-approvable tolerances.
  - The model must be the one the engine implements. A continuous sinc model of a discrete hold mispredicts images by up to 10.2 dB at Q = 2 (ZL-6c), which would create false findings.
- **P4 Creative / Character.** Conformance to the character specification.
- **Finding classes** per the policy §3. An undocumented vintage behaviour is an *unverified emulation characteristic*.
- **No automatic fix recommendations.** M2.4 reports never recommend band-limiting, oversampling, a longer prototype, better interpolation or dithering for an engine under P2 or P3. Such options appear only as *optional improvement*, flagged as a protected change.
- **Products.** The held `PRV_DSP_CRAFTY_SRC` is not evaluated here, and no product repository is read or changed. Reference measurements of protected engines need M3 and owner authorisation.

## R14. Dependencies

| Item | Depends on | Can proceed now |
|---|---|---|
| `reference/resampling.py`: REF-POLY, NOBLE, RT, RT-LP, NYQ, PROTO, ZOH, LIN, POISSON, LAGRANGE, THIRAN, FARROW, SPEC | NumPy only | **yes** (specification and research now; production after authorisation) |
| REF-LM-MAP and REF-LM-PLAN in production | M2.3 fold calculator (`reference/aliasing.py`) | research only, with the provisional stand-in |
| REF-KERNEL in production | M2.3 kernel spectra module (deposit of the Keys form, R17) | research only |
| Route B and detection statistics | M2.3 `analysis/lines.py` and §5 statistics | coherent deterministic checks now; noisy checks after M2.3 |
| Route A analysis, FD error, round trips | M2.1 (accepted) | yes, after authorisation |
| Ringing values | M2.2 definitions (frozen) | yes |
| Convergence records | Workstream F (C10) | hand-written records now |
| Profiles | owner approval of P1–P4 and their resampling entries | no |
| Uncertainty budget | M2.10 | no |

**Critical path:** M2.3 `reference/aliasing.py` → M2.3 `analysis/lines.py` → M2.4 `analysis/resampling.py` (route B, detection). Route A, the FD references and the certificate do not wait for M2.3.

## R15. Implementation sequence and proposed acceptance criteria

**Sequence** (after authorisation; each step a reviewable checkpoint):
1. `reference/resampling.py` with analytic tests (R9), porting the Verified-here claims.
2. Mock converters, correct and defective (`signals/resamplers.py`).
3. Route A: prototype recovery, M2.1 analysis at fs_h, certificate.
4. FD error analysis (R5.4) and round trips (R5.5).
5. Route B with the M2.3 line estimator (after M2.3 steps 1–2).
6. Image and alias detection, collisions, upper bounds.
7. Arbitrary and time-varying ratios.
8. Gate conditions, profile layer and finding classes.
9. Mutation suite.
10. Configuration candidate.
11. Pre-registration, calibration, freeze, held-out, cross-platform run.
12. Completion report and independent review.

**Proposed acceptance criteria** (to be pre-registered):
1. Every exact component of the fixtures is found with the correct class, (k, m, sign r) and bin. Levels lie within their CI (coverage 95 % ± binomial band) or below a reported upper bound.
2. Route A recovers every declared prototype exactly (deterministic fixtures). Certified band figures enclose the refined values with a gap ≤ `certificate_max_gap_db`, and agree with route B (`polyphase_model_consistent`) on every correct converter.
3. Every defective converter LAB-RS-N01…N11 is rejected or flagged by its named check.
4. Negative controls: one-sided CP upper bound of false image, alias or anomaly reports < 1 % per family (pre-registered n). No image or alias reported for the identity, delay, single-rate filter or band-limited resampler controls.
5. FD error curves match REF-LAGRANGE, REF-THIRAN and REF-FARROW within a-priori rounding tolerances; latency in all three units; dry/wet misalignment within its CI.
6. Collisions: 100 % reported as not separable.
7. Profile separation: identical characterisation under P1–P4.
8. Mutations: every R10 mutation exposed, or justified at contract level.
9. Cross-platform: 0 outcome differences on identical archived inputs.
10. M1, M2.1 and M2.2 results and the default configuration unchanged.

## R16. Expected limitations

- **The model is LPTV.** No single transfer function exists. Route A needs a time-invariant polyphase structure. Adaptive asynchronous converters are characterised at the black-box level only.
- **Separable multitone plans need long loops** for large M: u ≥ 2T + 2, so N_in ≥ M(2T + 2). For 147/160 with 32 tones, N_in ≥ 10 560.
- **Stopbands below the noise or quantisation floor** are reported as upper bounds, not values.
- **REF-SPEC covers FIR prototypes only.** IIR prototypes (for example recursive half-bands) need a rational-function bound, not specified here. The certificate does not yet include an explicit term for the floating-point error of the grid sums. Proposed: add ε·log₂G·Σ\|k^m r_k\| per derivative.
- **Float64 conditioning of some references:**
  - the monomial Taylor system for Thiran (FD-4a failed at N = 6);
  - the monomial Farrow form for N ≥ 5 (FD-5 failed).

  The references therefore use exact rational coefficients and the centred Farrow variable.
- **Undeclared ratios.** A rational candidate is never a proof of the converter's internal ratio.
- **Time-varying ratios** faster than the frame condition are not identifiable.
- **Nonlinear and fixed-point converters:** their extra lines are black-box anomalies. Their mechanism is M2.5.
- **Heritage models:** historical accuracy is not established without independent evidence (the policy §5).
- **Research numbers** come from one machine and one library set. The scripts are not tests and do not replace the R9 suite.
- **Perceptual relevance** is not assessed.

## R17. Proposed contract changes (for coordinated review; `MATHEMATICAL_CONTRACTS.md` not edited)

1. **C2:** add REF-LM-PLAN as a shared plan constraint for any multirate stimulus, owned with the M2.3 frequency-selection procedure.
2. **C3:** for multirate outputs, output sample n is at input time n·M/L, and both time origins coincide. Line phases and H_eff are referenced to that common origin.
3. **C12:** unit suffixes `_in_samples`, `_out_samples`, `_high_rate_samples` (and `_s`) wherever a delay crosses rates.
4. **C9:** register the R7 codes and statuses in the shared registry. Generalise `ALIAS_REFERENCE_NOT_CONVERGED` to `REFERENCE_NOT_CONVERGED`, or add an M2.4 variant.
5. **C10:** add **certified bound** (REF-SPEC) as a reference type next to exact and converged, with its own record (grid, order K, remainder, gap).
6. **C13:** new shared primitives in `reference/resampling.py` (owner: M2.4; users: M2.3 E, M2.5 oversampling, M2.6 table readout at rational increments): the L/M component map, prototype recovery index maps and certified band figures. Deposit the verified Keys closed form in the M2.3 kernel-spectra module.
7. **Testing contract** (C4/C9 note): line-level comparisons are per line and relative (F-LM-2).

## R18. Open questions

1. Who owns the kernel spectra: M2.3 (`reference/aliasing.py`, as R2 of M2.3 says), or a shared `reference/kernels.py` used by M2.3, M2.4 and M2.6?
2. Is the common time origin of R17.2 acceptable for every product adapter (M3), including devices that report a non-zero start phase?
3. Default passband and stopband declarations when a device declares none. Proposed: no default; evaluation needs a declaration, and characterisation reports figures per declared region only.
4. Should IIR prototype certification (R16) be in M2.4 or deferred?
5. Does the owner want dry/wet alignment targets per profile, or alignment reported as characterisation only?
6. For heritage engines: who supplies the documented playback model (kernel, rate model, bit depth), and in what form?
7. Is `RESAMPLE_RATIO_UNDETERMINED` an exception or a status, given that a black-box ratio track is still useful?

## R19. Verification record (this cycle)

Commands (from `/home/claude/wt/m2.4`, scripts at commit `95d9404`, results produced with the scripts unchanged from that commit):

```
OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/<script>.py
```

| Claim | Script | Result | Tolerance (declared before the first run) | Status |
|---|---|---|---|---|
| LM-1 | `lm_image_map.py` | 2.95 × 10⁻¹⁶ A | 10⁻¹¹ A | verified |
| LM-2 | same | 1.53 × 10⁻¹⁶ A | 10⁻¹¹ A | verified |
| LM-3 | same | 6.18 × 10⁻¹¹ | 10⁻⁶ | verified |
| LM-4 | same | 0 inconsistent | 0 | verified |
| LM-5 | same | 0 of 53 679 (+ 6 cases) | 0 | verified (restated after the first run, see note 1) |
| LM-6 | same | 0 unexposed (per line) | 0 | verified (restated, note 1) |
| PP-1…5 | `polyphase_identities.py` | ≤ 2.0 × 10⁻¹³; recovery bitwise | 10⁻¹² | verified |
| PP-6 | same | 0 of 2420 | 0 | verified (rule refined after 4 single-tap counterexamples in the first run) |
| ZL-1/2 | `zoh_linear_response.py` | 3.86 × 10⁻¹³ | 10⁻¹² | verified |
| ZL-3 | same | order deviation 0.244 | 0.05 | **not verified** (pre-asymptotic scope) |
| ZL-3x, ZL-3o | same | 1.97 × 10⁻¹⁰; 1.0 × 10⁻³ | 10⁻⁶; 0.05 | verified (added after the first run) |
| ZL-4, ZL-5a, ZL-5b | same | 3.2 × 10⁻¹⁶; 1.1 × 10⁻¹⁶; 3.3 × 10⁻¹⁶ A | 10⁻⁹; 10⁻¹³; 10⁻¹¹ A | verified |
| ZL-6a, b, c | same | 3.5 × 10⁻¹⁶; 2.1 × 10⁻⁵; 5.3 × 10⁻¹⁵ | 10⁻¹²; 10⁻³; 10⁻¹² | verified |
| FD-1, 2, 3 | `fractional_delay.py` | 7.6 × 10⁻¹¹; 0.025; 1.4 × 10⁻¹⁷ | 10⁻¹⁰; 0.1; 10⁻¹⁴ | verified |
| FD-4a | same | 1.04 × 10⁻⁶ | 10⁻⁸ | **not verified** (float64 conditioning) |
| FD-4x, 4b1, 4b2, 4c, 4d | same | 0 mismatches; 4.4 × 10⁻¹⁵; 0.094; 1.1 × 10⁻¹⁶; 0.9993 | 0; 10⁻¹²; 0.1; 10⁻¹⁵; < 1 | verified (FD-4x added after the first run) |
| FD-5 | same | 2.40 × 10⁻¹² | 10⁻¹³ | **not verified** (monomial form, N ≥ 5) |
| FD-5x | same | 0 of 220 | 0 | verified (added after the first run) |
| KS-1, KS-2a, KS-2b, KS-3 | `kernel_spectra_specs.py` | 5.8 × 10⁻¹³; 0 failures; 8.3 × 10⁻⁴ dB; 1.8 × 10⁻⁵ dB > 0 | 10⁻¹²; 0; 0.01 dB; ≥ 0 | verified (note 2) |
| ST-1, ST-1b | `statistics_design.py` | n = 299 | 299 | verified |

Notes:
1. The first run counted the unplanned collisions of case 5 as a failure and judged mutations with an absolute criterion. Both turned out to be findings (F-LM-1, F-LM-2), and the claims were restated as the derived collision rule and per-line exposure. The first-run outcome is described here; its JSON was overwritten by the final run.
2. In the first run, design 2's band edges lay inside its transition band (a declaration error: 1.9 dB "ripple", −14 dB "stopband"). They were corrected to the design's capability (passband 0.25 fs_in, stopband from 0.65 fs_in). The enclosure and gap claims held in both runs.

## Bibliography (re-verified 2026-12-01 by web search; DOI or publisher links)

Multirate and resampling:
- M. G. Bellanger, G. Bonnerot and M. Coudreuse, "Digital Filtering by Polyphase Network: Application to Sample-Rate Alteration and Filter Banks", *IEEE Trans. Acoustics, Speech, and Signal Processing* 24(2):109–114, 1976. https://doi.org/10.1109/TASSP.1976.1162788
- R. E. Crochiere and L. R. Rabiner, "Interpolation and Decimation of Digital Signals — A Tutorial Review", *Proc. IEEE* 69(3):300–331, 1981. https://doi.org/10.1109/PROC.1981.11969
- T. A. Ramstad, "Digital Methods for Conversion Between Arbitrary Sampling Frequencies", *IEEE Trans. Acoustics, Speech, and Signal Processing* 32(3):577–591, 1984. https://doi.org/10.1109/TASSP.1984.1164362
- P. P. Vaidyanathan, "Multirate Digital Filters, Filter Banks, Polyphase Networks, and Applications: A Tutorial", *Proc. IEEE* 78(1):56–93, 1990. https://doi.org/10.1109/5.52200
- P. P. Vaidyanathan, *Multirate Systems and Filter Banks*, Prentice Hall (Prentice-Hall Signal Processing Series), Englewood Cliffs, 1993, ISBN 0-13-605718-7.
- J. O. Smith III, *The Digital Audio Resampling Home Page*, CCRMA, Stanford University (page dated 2020-09-17). https://ccrma.stanford.edu/~jos/resample/ — The page cites Smith and Gossett (1984) as the original publication. That paper's venue and DOI were **not** confirmed by a registry record in this cycle, so it is not cited separately.
- A. V. Oppenheim and R. W. Schafer, *Discrete-Time Signal Processing*, 3rd ed., Pearson, Upper Saddle River, 2010, ISBN 978-0-13-198842-2.

Fractional delay and interpolation:
- T. I. Laakso, V. Välimäki, M. Karjalainen and U. K. Laine, "Splitting the Unit Delay [FIR/All Pass Filters Design]" (title as in the IEEE record), *IEEE Signal Processing Magazine* 13(1):30–60, 1996. https://doi.org/10.1109/79.482137
- J.-P. Thiran, "Recursive Digital Filters with Maximally Flat Group Delay", *IEEE Trans. Circuit Theory* 18(6):659–664, 1971. https://doi.org/10.1109/TCT.1971.1083363
- C. W. Farrow, "A Continuously Variable Digital Delay Element", *Proc. IEEE International Symposium on Circuits and Systems (ISCAS)* 1988, vol. 3, pp. 2641–2645. https://doi.org/10.1109/ISCAS.1988.15483 (the year is taken from the DOI; the indexing record lists no conference date)
- L. Erup, F. M. Gardner and R. A. Harris, "Interpolation in Digital Modems — Part II: Implementation and Performance", *IEEE Trans. Communications* 41(6):998–1008, 1993. https://doi.org/10.1109/26.231921
- R. G. Keys, "Cubic Convolution Interpolation for Digital Image Processing", *IEEE Trans. Acoustics, Speech, and Signal Processing* 29(6):1153–1160, 1981. https://doi.org/10.1109/TASSP.1981.1163711
- S. K. Park and R. A. Schowengerdt, "Image Reconstruction by Parametric Cubic Convolution", *Computer Vision, Graphics, and Image Processing* 23(3):258–272, 1983. https://doi.org/10.1016/0734-189X(83)90026-9 (record verified; paper not read; the closed form in REF-KERNEL is verified here numerically, not taken from it)

Filter design, bounds and standards:
- J. F. Kaiser, "Nonrecursive Digital Filter Design Using the I₀-sinh Window Function", *Proc. IEEE International Symposium on Circuits and Systems*, April 1974, pp. 20–23 (record from the MathWorks `kaiser` reference list; fixture design only).
- P. Borwein and T. Erdélyi, *Polynomials and Polynomial Inequalities*, Graduate Texts in Mathematics 161, Springer, New York, 1995 (e-book ISBN 978-1-4612-0793-1). Bernstein's inequality for REF-SPEC.
- AES17-2020, *AES standard method for digital audio engineering — Measurement of digital audio equipment* (revision of AES17-2015), printing 2020-11-21. https://aes.org/publications/standards/preview.cfm?ID=21 (preview and table of contents only; context, R-AES17-2020 in `RESEARCH_LIBRARY.md`)

Statistics (as cited and verified in `docs/M2_3_IMPLEMENTATION_PLAN.md` §15): Clopper and Pearson 1934; Rice 1944; Rife and Boorstyn 1974; Kay 1993/1998.

Every entry above was matched against a publisher, DOI registry, library catalogue or indexing record on 2026-12-01, except where marked. No text, figures or code were copied from any source (OWNER-013); every formula used is stated here and checked numerically or against an exact rational computation.

## Round 2 (review document 16)

| | |
|---|---|
| Authority | Review document 16 §7 (shared independent reference library; C13 ownership of `reference/kernels.py` by M2.4) and §9 (continued M2.4 reference development; investigate ZL-3, FD-4a, FD-5; submit the production module boundary and acceptance specification before integration). M2.4 production code (`dsp_lab.analysis`, `dsp_lab.runner`, lab cases, configuration) is **not** authorised and none was written |
| Branch | `research/m2.4-round2`, worktree `/home/claude/wt/m2.4-r2`, from `1cef54d` |
| Files | added: `src/dsp_lab/reference/kernels.py`, `tests/analytic/test_reference_kernels.py`, `scripts/research/m2_4/round2_failed_checks.py`, `results/research/m2_4/round2_failed_checks.json`; changed: this section only. Round-1 scripts and result files are byte-identical (SHA-256 checked before and after) |
| Contracts applied | C2, C3, C10, C13–C17; decisions P6 (smoothness class, certified bound), P12 (exact argument reduction), P13 (per-line relative checks) |
| Environment | Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1 (tests only), `OMP_NUM_THREADS=1`, shared two-CPU Linux machine (three agents) |

### R2.1 `reference/kernels.py`: contents and exactness classes

Conventions (module docstring):
- ν is cycles per sample of a stated rate: table or input rate for kernel spectra (images at the integers), high rate (`_high_rate_samples`) for prototypes, the single rate for fractional delays.
- Time origin t = 0 at input sample 0 (C15). A discrete response is referenced to index j = 0, not to the first tap.
- Sign convention exp(−j2πνj). Line amplitudes are cosine-phase complex amplitudes (C3, C17).
- Rational inputs (`int`, `Fraction`) are reduced exactly in integer arithmetic. Float inputs are reduced exactly: x − rint(x), and a Veltkamp split for j·ν (P12).
- No FFT, no SciPy, NumPy and the standard library only. Fixed summation orders; deterministic.
- A-priori bounds use binary64 round-to-nearest, γ_k = ku/(1 − ku), and sin/cos ≤ 4 ulp (an assumption; budget 16u in the certificate).

| Function | Content | Exactness (C10) | Smoothness class | A-priori accuracy |
|---|---|---|---|---|
| `hold_continuous_response(ν)` | e^{−jπν} sinc ν (causal hold on [0, 1)) | exact | jump | exact zeros at non-zero integers; relative error a few u |
| `hold_discrete_response(ν, Q)`, `hold_taps(Q)` | (1/Q)Σ_{j<Q} e^{−j2πνj/Q} = e^{−jπν(Q−1)/Q} sin πν/(Q sin(πν/Q)); taps ones(Q) | exact | finite sum | ν reduced exactly modulo Q; exactly 1 at ν = kQ |
| `linear_continuous_response(ν)` | sinc²ν | exact | kink | exact zeros |
| `linear_discrete_response(ν, Q)`, `linear_taps(Q)` | (sin πν/(Q sin(πν/Q)))²; taps 1 − \|j\|/Q (correctly rounded) | exact | finite sum | as the hold |
| `keys_kernel(t, a)`, `keys_taps(Q, a)` | Keys (1981) piecewise cubic; taps k(j/Q) evaluated in rationals and correctly rounded | exact | C¹ | taps correctly rounded |
| `keys_continuous_response(ν, a)` | Park–Schowengerdt closed form for \|ν\| ≥ ½; 16-node Gauss–Legendre per unit piece for \|ν\| < ½ | exact (\|ν\| ≥ ½); certified bound (\|ν\| < ½) | piecewise analytic, C¹ joints at the break points | quadrature remainder 1.5–2.1 × 10⁻³⁵ for a ∈ [−1, 0] (`keys_quadrature_remainder_bound`) |
| `lagrange_fd_coefficients(N, D)`, `..._exact` | Π_{k≠n}(D − k)/(n − k) | exact (rational D: exact rationals) | polynomial in D | float: \|ĥ − h\| ≤ γ_{2N+1}\|h\| |
| `lagrange_fd_response(N, D, ν)` | direct sum | exact | trigonometric polynomial | as `fir_response` |
| `fir_response(taps, ν, j0)` | windowed-sinc (any FIR) response by direct summation | exact | trigonometric polynomial | ≤ γ_{len+8}Σ\|h\| |
| `thiran_coefficients(N, D)`, `..._exact` | a_k = (−1)^k C(N,k) Π_n (D − N + n)/(D − N + k + n) | exact (equal to the exact Taylor solution, N = 1…8) | rational in D | float: ≤ γ_{3N+4}\|a_k\| |
| `thiran_response`, `thiran_phase_delay`, `thiran_group_delay` | e^{−j2πνN} conj(A)/A; τ_p = N + 2 arg A/(2πν) (value from atan2, branch from the stable root factorisation); τ_g = N − 2 Re{Σ k a_k e^{−j2πνk}/A} | exact | analytic for D > N − 1 | rounding level; τ_p(0) = τ_g(0) = D, τ_p(½) = N |
| `farrow_lagrange_matrix_exact(N)`, `farrow_lagrange_matrix(N)` | branch coefficients in the centred variable d = D − N/2 | exact | polynomial | correctly rounded |
| `farrow_lagrange_filter(x, D, N)` | Horner in d_i, delay per sample | exact structure | polynomial | per-sample bound γ_{3N+4}Σ_m (m+1)\|d\|^m Σ_n \|C_nm\|\|x\| (returned on request) |
| `lm_image_components(f, fs_in, L, M, taps)` | unfolded set g_i = f + i·fs_in (exact `Fraction`), s_i = (A/L)e^{jφ}H(g_i/fs_h); M fixes fs_out only. **No folding** (`reference/folding.py`, integration authority) | exact | n/a | phases (jp mod q)/q exact |
| `certified_power_bound(taps, band)` | upper bound of max \|H\|² and lower bound of min \|H\|² over a band: Taylor order K − 1 at the in-band grid points and both band edges, Bernstein remainder (πn/G)^K/K!·(Σ\|h\|)², rounding terms E_m | certified bound (`bound_type = "certified_bound"`, record of grid, order, remainder and rounding) | analytic | enclosure under the stated floating-point model |

`EXACTNESS` in the module maps every public function to its class, and a test enforces that the two agree.

### R2.2 Tests (`tests/analytic/test_reference_kernels.py`)

Command:

```
OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_kernels.py tests/analytic/test_reference_independence.py
```

Result on the final state of the branch: **384 passed** (381 kernel tests in 70 functions, plus the 3 independence tests). Runtime 2.5–4.1 s reported by pytest over the last five runs (3.1–4.5 s wall), at load average 1.0–1.3 from the other agents on the shared machine. The full suite was not run (instruction). Tolerances are a-priori rounding bounds stated in the test file.

**Second, mathematically distinct computation per function:**

| Function | Second computation |
|---|---|
| hold, triangle (continuous) | `scipy.integrate.quad` (absolute tolerance only, because QUADPACK warns where an integral vanishes) |
| hold, triangle (discrete) | `scipy.signal.freqz`, with tolerance 8u(2π max\|ν\| + 8): freqz does not reduce ωk; triangle also by a Poisson sum with an a-priori tail bound |
| ZOH image ratio, ZL-3x relation | closed forms \|sin(πν/Q)/sin(π(k ± ν)/Q)\| and \|x/sin x\| |
| Keys response | Taylor series with **exact rational moments** in 130-digit Decimal arithmetic (both branches; error ≤ 8u), plain `quad`, and Poisson sum of the sampled kernel against `keys_taps` |
| Keys quadrature bound | the bound holds where truncation is measurable (2–8 nodes) and is within a factor 100 of the actual error (measured factor 3–53) |
| Keys taps | exact rational evaluation; exact partition of unity per phase |
| Lagrange | exact rational solve of the moment (Vandermonde) system; freqz; exact Nyquist value; error slope N + 1 |
| `fir_response` | freqz; exact rational path; 60-digit Decimal evaluation against the stated bound; exact phase for taps at index 3 × 10⁶ |
| Thiran coefficients | exact rational solve of the 2N × N Taylor system (consistent, rank N, N = 1…8); N − 2Σk a_k/Σa_k = D exactly |
| Thiran delays and response | freqz with unwrapping (phase delay ≤ 10⁻¹²), `scipy.signal.group_delay` (≤ 10⁻¹⁰), \|H\| = 1 |
| Farrow | exact rational output of the direct Lagrange FIR (Fractions), per-sample bound; `np.convolve` for constant D |
| L/M image set | naive direct-sum converter on a periodic input, time-domain synthesis with exact phase (9 cases incl. 160/147, DC input, input at Nyquist); `scipy.signal.upfirdn` validates the test converter; per-line complex DFT at M = 1 (P13) |
| certificate | dense freqz grid and Brent refinement; an aliasing comb with exactly known extrema |

**Boundaries tested:** ν = 0; Nyquist of every rate (hold ν = ½ gives −2j/π; discrete ν = Q/2; Keys K(½) = 48/π⁴ for every a; Lagrange, FIR, Thiran τ_p(½) = N; certificate band [½, ½]); D = 0 and D = N for Lagrange and Farrow; Thiran at D = N − 1 + 10⁻³, D = N (pure delay), D = N + 20, the singular D = N − 1, and unstable D < N − 1 (LAB-RS-N07: pole radius > 1, phase delay refused); N = 1 (Lagrange [1 − D, D], Thiran a₁ = (1 − D)/(1 + D), Farrow = linear interpolation); Q = 1 (identity); L = 1; one-tap and two-tap certificates.

**Mutation tests (28 mutants in 27 test items).** Each mutant is rejected by the same criterion that accepts the real function.

| Mutant | Caught by |
|---|---|
| sinpi without argument reduction | 80-digit reference, relative error > 10⁻⁶ |
| hold phase sign e^{+jπν} | quadrature, > 10⁻³ |
| continuous hold used for the discrete hold (Q = 2) | freqz, > 0.1; magnitude error is exactly 20 log₁₀\|x/sin x\| (2.42 dB at ν = 0.8, 13.55 dB at ν = 2.7) |
| hold delay Q/2 instead of (Q − 1)/2 | freqz |
| sinc instead of sinc²; missing 1/Q | quadrature; freqz |
| Keys wrong a (−0.5 for −0.75); sign of the a-term; a not doubled | exact-moment series, relative > 10⁻⁹ |
| Keys without the quadrature switch | series at ν = 10⁻⁶…10⁻³: error > 10⁻¹⁰ (cancellation) |
| Lagrange delay from the centre; sign in the product | exact moment system |
| FIR phase without exact reduction | taps at index 3 × 10⁶: error > 10⁻¹¹ |
| FIR conjugated phase | freqz |
| Thiran (−1)^{k+1}; D off by one | exact Taylor system (all 32 cases) |
| Thiran missing conjugation (A/A) | phase delay against freqz (delay N instead of D) |
| Farrow monomial variable with centred coefficients; one coefficient × (1 + 10⁻⁶) | exact output against the a-priori bound |
| L/M off-by-one image index (H at g_{i+1}); mirrored index (H at g_{L−i}); missing 1/L; conjugated input phase | **per-line** relative error > 10⁻³ (the real function: 1.4 × 10⁻⁸ at the −159 dB line). The mirrored-index mutant changes only image lines at −129 to −159 dB: per-line error 2.7, absolute error 5.4 × 10⁻⁷ A, so an absolute criterion at 10⁻⁶ A misses it (P13) |
| L/M dropped component | time-domain synthesis |
| L/M loop i = 1…L instead of 0…L − 1 | **equivalent mutant**: f + L·fs_in aliases to f at fs_h, and the signal is identical to 10⁻¹². Only the label contract (g₀ = f) exposes it |
| certificate = grid maximum (no Taylor terms, no remainder) | enclosure of the refined maximum (G = 256) |
| certificate without remainder; without Bernstein's n^K | aliasing comb h = [1, 0…0, ∓1], n = G = 64: the grid sees only zeros or only maxima. The real certificate encloses (upper ≥ 4, lower ≤ 0); the mutants give 1.7 × 10⁻¹³ and 4.8 × 10⁻³ |

Mutation **not exposed** (recorded, not claimed): on a well-sampled smooth design (129 taps, G ≥ 4096), dropping the remainder still encloses the refined maximum, because the absolute-value Taylor terms over-cover. The remainder matters only when the grid aliases the response, so the comb test is the exposing case.

**Certificate figures (design 1, 4× Kaiser sinc, 129 taps, β = 10; default G = 2¹⁵, K = 6):**
- stopband [0.15, 0.5] cycles per high-rate sample: certified −99.891 dB re L², refined −99.900 dB, gap 0.0087 dB;
- passband [0, 0.1]: certified ripple 1.8538 × 10⁻⁴ dB, refined 1.8533 × 10⁻⁴ dB;
- remainder bound 2.5 × 10⁻¹³ and rounding bound E₀ = 1.6 × 10⁻¹²: the gap is now dominated by the explicit rounding term, which round 1 lacked (R16);
- 0.1 s per band.

### R2.3 The failed round-1 checks

Script `scripts/research/m2_4/round2_failed_checks.py`; results in `results/research/m2_4/round2_failed_checks.json` (commit `100c5ac`, clean tree, 0.79 s). It reproduces each failure by calling the unchanged round-1 functions, and calls none of their `main` functions. Its tolerances were declared in the script before its first run. All 11 claims were verified on the first run. A re-run at the commit gave an identical JSON apart from provenance. The original failures and their notes in R3 and R19 stay as recorded.

**ZL-3 (continuous-limit order 2 within 0.05, Q ≥ 8, ν ≤ 2.6): mis-specified check; the reference is correct.**
- The relative errors are exactly e_h(x) = x/sin x − 1 and e_l(x) = (x/sin x)² − 1, x = πν/Q. The order observed between Q and 2Q is therefore exactly p(x) = log₂(e(x)/e(x/2)) = 2 + c x² + O(x⁴), with c_h = 7/(80 ln 2) = 0.12624 and c_l = 3/(20 ln 2) = 0.21640. Both coefficients were confirmed to 7 × 10⁻⁸ at x = 10⁻³.
- Every round-1 observed order equals the exact p(x), computed in 50 digits, to 8.4 × 10⁻¹¹.
- The criterion fails exactly when x > x*:
  - x* = 0.622 for the hold and 0.477 for linear interpolation (deviation 0.05);
  - x* = 0.281 and 0.215 for deviation 0.01.
- The exact order predicts the four failing pairs exactly (0 mismatches): linear (Q = 8, ν = 1.3), (8, 2.6), (16, 2.6) and hold (8, 2.6). The worst is p_l(1.021) = 2.244.
- The pre-declared scope reached x = 1.02, where the tolerance 0.05 cannot hold. The regime is pre-asymptotic, not a defect.
- **Correct check:** the observed order against the exact p(x), within a rounding tolerance. Alternatively ZL-3x (exact error formula), or an order-2 check restricted to x ≤ x*.
- The ZL-3x mismatch of 1.97 × 10⁻¹⁰ is float64 cancellation in e(x) at x = 1.8 × 10⁻³: the float relative error is ≤ 2.96u/e(x) at every pair (0 violations of 16u/e).
- Consequence for references: `kernels.py` provides the exact discrete forms. The continuous limit is never the reference for a discrete device.

**FD-4a (Thiran closed form against the float64 least-squares Taylor solution within 10⁻⁸): mis-specified tolerance, and a real limitation of that second computation.**
- Reproduced: 1.037 × 10⁻⁶ at N = 6, with the scaled residual at rounding level (≤ 6.2 × 10⁻¹⁶).
- The 2-norm condition number of the round-1 scaled matrix grows by 10^2.76 per order:

  | N | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
  |---|---|---|---|---|---|---|---|---|
  | κ₂ (round-1 scaling) | 1.0 | 83–93 | 3.2–3.5 × 10⁴ | 2.9–3.4 × 10⁷ | 4.6–6.3 × 10¹⁰ | 1.2–1.8 × 10¹⁴ | 6.1 × 10¹⁶–1.6 × 10¹⁷ | 2.3 × 10¹⁷–5.0 × 10¹⁸ |
  | LS relative error | 2 × 10⁻¹⁶ | ≤ 1.7 × 10⁻¹⁵ | ≤ 3.2 × 10⁻¹⁴ | ≤ 1.6 × 10⁻¹² | ≤ 1.4 × 10⁻¹⁰ | 1.7 × 10⁻⁷–1.1 × 10⁻⁶ | 0.73–0.81 | 0.85–0.91 |

- Every forward error lies within 2·(2N)·κ₂·u (0 violations in 24 cases).
- For N ≥ 7 the float64 solve keeps no correct digit. κu exceeds 10⁻⁸ from N = 5.
- Round 1's scaling (1/p! and abscissae / s) **raised** κ: at N = 6, 1.2–1.8 × 10¹⁴ against 1.6–2.6 × 10¹¹ unscaled. Column equilibration does not help (7.9–8.3 × 10¹³).
- The float64 closed form itself is within γ_{3N+4} of the exact rational coefficients for N = 1…8: 0 violations, worst 5.8 × 10⁻¹⁶ relative.
- Verdict:
  - The fixed tolerance 10⁻⁸ ignored a condition number that grows by about three decades per order. It tested the auxiliary solve, not the closed form: **mis-specified**.
  - It also shows a **real limitation**: a float64 Taylor solve is not a usable second computation for N ≥ 6.
- **Correct check:** the exact rational solve (FD-4x, now a test for N = 1…8), and the float closed form against exact rationals within γ_{3N+4}. A float solve, if used at all, needs the tolerance c·κ·u computed from the matrix.

**FD-5 (monomial Farrow against direct Lagrange within 10⁻¹³ relative, D ∈ [0, N]): mis-specified tolerance for the monomial form; a real property of that structure; the centred reference is unaffected.**
- Reproduced with the round-1 seed: 2.397 × 10⁻¹² (N = 7); the centred form gives 7.1 × 10⁻¹⁵.
- The Farrow matrix is the inverse of a Vandermonde matrix: on nodes 0…N for the monomial form, on nodes −N/2…N/2 for the centred form. Measured:

  | N | 2 | 4 | 6 | 8 |
  |---|---|---|---|---|
  | κ₂(V), monomial / centred | 13.9 / 3.2 | 2.6 × 10³ / 42.5 | 1.6 × 10⁶ / 2.1 × 10³ | 2.0 × 10⁹ / 2.0 × 10⁵ |
  | max amplification Σ_m \|D\|^m Σ_n \|C_nm\|, monomial / centred | 17 / 4 | 769 / 29 | 4.0 × 10⁴ / 234 | 2.2 × 10⁶ / 1.95 × 10³ |
  | Lebesgue constant max_D Σ\|h_n(D)\| (intrinsic) | 1.25 | 2.21 | 4.55 | 10.95 |
  | measured max relative error, monomial / centred (seed 2026120403, 400 samples) | 7.3 × 10⁻¹⁶ / 1.7 × 10⁻¹⁶ | 1.6 × 10⁻¹⁴ / 6.6 × 10⁻¹⁶ | 8.6 × 10⁻¹³ / 3.1 × 10⁻¹⁵ | 1.4 × 10⁻¹¹ / 1.3 × 10⁻¹⁴ |

- The amplification ratio, monomial over centred, grows from 1.5 (N = 1) to 1143 (N = 8).
- Every measured error of both forms lies within its a-priori per-sample bound (0 violations).
- The centred form meets the original 10⁻¹³ for N ≤ 8 (worst 1.3 × 10⁻¹⁴).
- The monomial form crossed 10⁻¹³ at N = 5 in the round-1 sample and at N = 6 in this sample. The tolerance sits at the edge of the monomial rounding distribution: a fixed 10⁻¹³ without a rounding analysis was **mis-specified**.
- **Real limitation:** the monomial structure amplifies rounding by up to Φ_mono/Λ ≈ 2 × 10⁵ at N = 8. A device implementing it in float32 would show errors about 2²⁹ times larger. That is a device characteristic to be measured (LAB-RS-012, N08), not a reference defect.
- **Correct check:** the float output against the exact rational output, per sample, within the a-priori bound γ_{3N+4}Σ(m+1)\|d\|^mΣ\|C_nm\|\|x\|. This is `farrow_lagrange_filter(..., return_bound=True)` and is now a test for N = 1…8. The reference uses the centred form.

### R2.4 Proposed production module boundary (for review before integration)

R2 is superseded where C13 decided ownership:
- `reference/aliasing.py` no longer exists in the plan;
- kernel spectra, the unfolded L/M set and the certificate are in `reference/kernels.py`;
- folding is in `reference/folding.py` and `analysis/folding.py`.

| Module | Responsibility | May import | Must not import | Owner (C13) | Status |
|---|---|---|---|---|---|
| `reference/kernels.py` | R2.1 | NumPy, stdlib | analysis, runner, signals, SciPy, any FFT | M2.4 | **done (this round)** |
| `reference/folding.py` | fold at fs_out, conjugation for r < 0, real lines at DC and Nyquist, coherent sums; consumes `ImageComponentSet` | NumPy, stdlib | as above | integration authority | not present; interface requirement in R2.6 Q6 |
| `reference/multirate.py` (**proposed**) | REF-PROTO index maps, REF-RT round-trip taps, the REF-RT-LP rule, REF-NYQ, the REF-LM-PLAN residue rule (an M2.4 planning rule, P5), latency unit conversions (C15) | NumPy, stdlib, `reference.kernels` | as above | M2.4 (needs a C13 table entry) | research scripts only |
| `reference/convergence.py` | certified-bound record type (C10) | NumPy, stdlib | — | shared infrastructure | `CertifiedPowerBound` is a candidate (Q3) |
| `analysis/resampling.py` | route A (prototype recovery from impulse captures, M2.1 transfer at fs_h, band figures by its **own** certificate implementation), route B (lines via `analysis/lines.py`, component classes via `analysis/folding.py`), FD error, latency, round trips, ratio estimate, time-varying tracks, record | `analysis.lines`, `analysis.folding`, `analysis.transfer`, `analysis.impulse`, `config`, `errors` | `dsp_lab.reference`, `signals.resamplers` | M2.4 production | **not authorised** |
| `signals/resamplers.py` | mock converters (correct, defective N01–N11, heritage H01–H05) as direct time-domain sums | NumPy, stdlib | analysis, reference, FFT, SciPy | M2.4 production | not authorised |
| `runner/cases_m2_4.py`, gate extension | LAB-RS-* cases; R5.9 gate conditions | analysis, reference (expected values), policy | — | M2.4 production; gate: integration authority | not authorised |

Independence:
- The production certificate must be a second implementation, for example FFT-based derivative sums with its own rounding term. It is compared with `kernels.certified_power_bound`, which uses direct sums.
- The production component classifier uses `analysis/folding.py`; the tests compare it with `kernels.lm_image_components` + `reference/folding.py`.

Shared files touched only by the integration authority at integration:
- `errors.py`: the `RESAMPLE_*` codes of the C9 registry;
- the configuration candidate (R8);
- `TEST_INVENTORY.md`;
- the C13 table (`multirate.py`);
- the limitations register.

**Dependencies:**
- Route A, the FD and latency analysis, and the certificate depend only on accepted M2.1 and on `kernels.py`.
- Route B and image detection wait for M2.3 `analysis/folding.py` and `analysis/lines.py`.

### R2.5 Proposed acceptance specification for M2.4 (to be pre-registered; owner approval needed)

| ID | Criterion | Evidence |
|---|---|---|
| AC-RS-1 | Reference library: `test_reference_kernels.py` and the independence tests pass on Linux x64, macOS ARM64 and Windows x64 with identical outcomes. Values agree within the stated a-priori bounds; bitwise identity is not claimed (BLAS summation order) | CI logs, three platforms |
| AC-RS-2 | Exact component map: every fixture component (LAB-RS-001…014) found with the correct class, (k, m, sign r) and bin. Each line meets \|c_meas − c_pred\| ≤ ε_rel\|c_pred\| + ε_abs, **per line** (P13). For deterministic renders, ε_abs is the a-priori rounding bound of the device sum plus the line read; ε_rel is proposed at 10⁻⁹. For noisy captures, the CI of the line estimator | per-line table |
| AC-RS-3 | Route A recovers every declared prototype bitwise within one process; across platforms within γ_{L_h}Σ\|h\| | PP-5 port |
| AC-RS-4 | Band figures reported as certificates (`band_figure_certified`) with refined estimate ≤ certificate and gap ≤ `certificate_max_gap_db` (proposed 0.01 dB at the default grid; 0.0087 dB measured on design 1). The production certificate agrees with `kernels.certified_power_bound`: each encloses the other's refined value | certificate records |
| AC-RS-5 | FD error curves match the references within a-priori bounds: Lagrange γ_{2N+1}, Thiran γ_{3N+4} (exact rationals converted once), Farrow by the per-sample bound. Latency in input, output and high-rate samples and in seconds (C15). The round-trip linear-phase rule (REF-RT-LP) has 0 disagreements | tests |
| AC-RS-6 | Defective converters N01–N11: 100 % flagged by the named check. N07 (Thiran D < N − 1): unstable (pole radius > 1) | negative tests |
| AC-RS-7 | Negative controls: one-sided CP 95 % upper bound of false image, alias or anomaly reports < 1 % per family, pre-registered n = 1000. 0 reports on the identity, integer-delay, single-rate-filter and band-limited-resampler controls | statistics archive |
| AC-RS-8 | Coverage of nominal 95 % intervals in 931–967 of 1000; detection probability within the Marcum-Q interval at pre-registered SNRs | statistics archive |
| AC-RS-9 | Collisions: 100 % `collision_unresolved` with the contributor list | LM case 6 |
| AC-RS-10 | Profiles: identical characterisation under P1–P4 (H04); no automatic fix recommendation under P2/P3 | contract test |
| AC-RS-11 | Mutation suite: every R10 and R2.2 mutation exposed, or justified at contract level. Equivalent mutants are identified as equivalent, not counted as exposed | mutation report |
| AC-RS-12 | No regression: M1, M2.1, M2.2 and M2.3 results and the default configuration unchanged; full suite passes | full-suite log |
| AC-RS-13 | Records: commands, versions, commit IDs, seeds and archives (C11). Seeds exclude every spent root, including 2026120401–2026120403 and 20261202 of this workstream | freeze record |
| AC-RS-14 | Performance: the analytic test files of M2.4 under 60 s single-threaded on the reference machine; analyser timings reported separately from research timings | timing log |

Gates:
- the owner approves profiles, tolerances and pre-registration;
- the independent reviewer checks the evidence;
- the integration authority integrates.

### R2.6 Questions for the integration authority

1. **C16 hold row wording.** "the continuous form errs by up to 10.2 dB at Q = 2 (M2.4 ZL-4)":
   - The 10.2 dB is ZL-6c: the device hold against the half-value end-tap (Poisson) model, at ν = 0.8.
   - The direct continuous-against-discrete magnitude error is 20 log₁₀\|x/sin x\|, x = πν/Q. That is 2.42 dB at ν = 0.8, 13.55 dB at ν = 2.7, and unbounded as ν → Q (tested).
   - Proposed wording: "differs by the factor x/sin x in magnitude; see ZL-6c for the sinc-model comparison".
2. **Normalisation.** The discrete hold and linear responses here have unit DC gain and take ν in table samples. `fir_response` and `lm_image_components` use raw taps (DC gain L). Should C16 fix one convention per function family?
3. **Certified-bound record.** `reference/convergence.py` does not exist yet. Should `CertifiedPowerBound` (upper, lower, grid_max, grid_min, bound_type, smoothness_class, record with grid, order, remainder and rounding terms) be adopted or mapped? Is a floating-point model with an assumed sin/cos ≤ 4 ulp acceptable as "certified", or does C10 require directed rounding or interval arithmetic?
4. **Per-line checks near kernel zeros.** Keys spectra keep absolute accuracy (about 10⁻²⁰) but lose relative accuracy near their integer zeros (order 3 for a = −½: 3 × 10⁻¹² relative at distance 10⁻³). P13 per-line relative checks therefore need an absolute floor, ε_rel\|c\| + ε_abs. Propose adding this to the P13 convention.
5. **`reference/multirate.py`.** Add it to the C13 table with M2.4 ownership (R2.4)?
6. **`reference/folding.py` interface.** It should accept an `ImageComponentSet`: exact non-negative `Fraction` frequencies, which may exceed fs_out; cosine-phase complex amplitudes; and fs_out as a `Fraction`. Please confirm.
7. **Research seeds to exclude.** Register as spent:
   - 20261202: fixture seed of the Farrow tests (deterministic, not statistical);
   - 2026120403: FD-5 extension;
   - 2026120402: re-used here only to reproduce round 1.

### R2.7 Failed and repeated work (this round)

- **Hold sign error, caught before any commit.** `hold_discrete_response` first applied the sign (−1)^{k(Q−1)} to the Dirichlet ratio while taking the phase at the reduced r. For even Q and odd k the error was 2.0. The freqz comparison over ν ∈ [−9, 9] caught it, and a test retains it.
- **First certificate design, redesigned.** Cells meeting the band were expanded at grid points outside it, which gave 4.4 × 10⁻⁷ instead of about 10⁻⁹ on a coarse grid. Expansion is now at in-band grid points plus both edges.
- **SciPy's oscillatory quadrature replaced.** QUADPACK's `weight='cos'` raised roundoff warnings, which are errors under `filterwarnings = error`. The exact-moment Decimal series and plain `quad` replaced it.
- **Four test tolerances corrected before acceptance:**
  - freqz's own rounding grows with \|ω\|k;
  - a Lagrange slope window reached the rounding floor;
  - Farrow N = 8 needed 5 × 10⁻¹⁴ rather than 10⁻¹⁴;
  - a hand-typed dB constant was replaced by its formula.
- **One mutant replaced.** "Remainder over a quarter cell" was not exposed on a coarse grid. The aliasing-comb mutants replace it.
- **Investigation script run twice.** The first run was on uncommitted code. The re-run at `100c5ac` produced an identical JSON except for provenance, so the committed result carries a clean provenance.

## Round 3 (checkpoint 17)

| | |
|---|---|
| Authority | Checkpoint 17 §5 (`docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`): continue research and reference implementation; investigate numerical conditioning limits; keep the failed research checks; validate the fractional-delay and resampling references; submit AC-RS-1…14 for pre-registration review; prepare the module boundary. M2.4 production code (`dsp_lab.analysis`, `dsp_lab.runner`, `dsp_lab.signals`, lab cases, configuration) is **not** authorised, and none was written |
| Branch | `research/m2.4-round3`, worktree `/home/claude/wt/m2.4-r3`, from `c1638e8` |
| Commits | `529c9e0` (references, tests, study script), `37162bc` (study result, clean tree), `c1e1239` and `555abd1` (pre-registration design calculation and its result), `8dbe01e` (one strengthened mutant), and the documentation commit that adds this section |
| Files added | `src/dsp_lab/reference/multirate.py`; `tests/analytic/test_reference_kernels_validation.py`, `test_reference_kernels_conditioning.py`, `test_reference_multirate.py`; `scripts/research/m2_4/round3_conditioning.py`, `round3_preregistration_power.py`; `results/research/m2_4/round3_conditioning.json`, `round3_preregistration_power.json`; `docs/M2_4_PREREGISTRATION.md` |
| Files changed | `src/dsp_lab/reference/kernels.py` (M2.4-owned); this plan (this section appended, nothing else changed); `tests/analytic/test_reference_kernels.py`: one line, the import whitelist now admits `dsp_lab.reference.convergence`. This is required because the guards raise the shared `ReferenceNotConverged`; reference-to-reference imports were decided under review document 16 |
| Unchanged (SHA-256 before and after) | every round-1 and round-2 result and script under `results/research/m2_4/` and `scripts/research/m2_4/`, including the failed checks ZL-3, FD-4a and FD-5 and their records; `docs/MATHEMATICAL_CONTRACTS.md`; `src/dsp_lab/errors.py`; `docs/TEST_INVENTORY.md`; the other reference modules. The study also records the SHA-256 of the seven earlier result files against the committed blobs, before and after its run (claim CN-PROV) |
| Environment | Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1 (tests and scripts only), `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`; shared two-CPU Linux container (four agents), load average 1.1–1.5 |

### R3.1 Numerical conditioning limits (`round3_conditioning.py`)

The result is in `results/research/m2_4/round3_conditioning.json`: commit `529c9e0`, clean tree, 15.8 s, 12 of 12 claims verified. Tolerances were declared in the script before its first run.

Method:
- Each finding has an a-priori bound, derived in the docstring of the guarded function.
- Each bound is checked against exact rationals of the float inputs, or against 50–60-digit Decimal values with exact phase reduction.
- No random numbers are used: fixtures are deterministic Weyl sequences, and no seed root is spent.

| Claim | Finding (numbers from the JSON) |
|---|---|
| CN-LG-1 | Lagrange taps: the float closed form is within γ_{2N+1} per tap for N ≤ 18 (worst 0.98 of the bound). The exact fallback for N = 19…30 is correctly rounded. Inputs include D outside [0, N]. 240 cases, 0 violations |
| CN-LG-2 | Response conditioning is the Lebesgue sum Λ_N(D) = Σ\|h_n(D)\|. Its maximum on [0, N]: 1.00 (N = 1), 10.95 (8), 89.3 (12), 3171 (18), 2.06 × 10⁴ (21), 3.87 × 10⁴ (22), 6.6 × 10⁶ (30), close to 2^{N+1}/(e N ln N). The a-priori response bound (γ_{N+9} + e_c)Λ holds against 60 digits (0 violations in 40 cases; bound 9.6–112 times the measured error). It stays below 10⁻¹⁰ on [0, N] **up to N = 21**. Extrapolation grows quickly: N = 18 at D = 20.5 has bound 2.2 × 10⁻⁷ and measured error 2.9 × 10⁻⁹. The guard raises exactly where the bound exceeds 10⁻¹⁰ (0 mismatches) |
| CN-LG-3 | The Taylor/Vandermonde moment system Σ h_n n^p = D^p solved in float64. Exact κ_∞: monomial nodes 3.5 × 10³ (N = 4), 3.1 × 10⁹ (8), 5.7 × 10³¹ (20); centred nodes 85, 4.3 × 10⁵, 7.6 × 10²⁰. Measured forward error: monomial 1.22 at N = 20 (no correct digit), centred 1.2 × 10⁻⁸. Every error lies within the first-order estimate 2(N+1)κ_∞u. As a second computation within 10⁻¹⁰, the solve is usable only up to **N = 4 (monomial)** and **N = 7 (centred)**. The reference never uses it; the exact rational solve replaces it in the tests |
| CN-TH-1 | Thiran float coefficients are within γ_{3N+4} for N = 1…20, including D = N − 1 + 10⁻¹² (180 cases, 0 violations, worst 0.31 of the bound) |
| — (TH-b) | Near the singular delay the *input representation* dominates: the binary64 value of the decimal D = N − 1 + 10⁻¹² changes the coefficients by 8.9 × 10⁻⁵ relative (N = 4 and 8), against 1.4 × 10⁻¹⁰ at 10⁻⁶. Such delays must be declared as exact rationals |
| CN-TH-2 | Exact stability: Thiran's criterion D > N − 1 and the Schur–Cohn recursion in rationals agree in 88 of 88 cases. Every tested D < N − 1 is unstable (39 of 39) |
| CN-TH-4 | Float root finding cannot decide stability at the boundary. At D = nextafter(N − 1, N), exactly stable, the computed pole radius is 1.0000000000000002 (N = 11) and 1.0000000000000007 (N = 12). With exact rational D = 7 + 2⁻⁵², N = 8, it is 1.0000000000000002. Round 2's radius test would have refused these filters as unstable. Round 3 never does (0 ValueError outcomes for N = 2…16); where the float roots cannot certify the branch it raises `ReferenceNotConverged` |
| CN-TH-3 | Phase and group delay against 60 digits: 0 violations of the a-priori bounds, and the guard raises exactly where bound/\|τ\| > 10⁻¹⁰ (0 mismatches). Two ill-conditioned regions. (a) **Near DC for D ≫ N:** Σ\|a_k\|/\|A(0)\| reaches 1.4 × 10⁸ at N = 20, D = 40 (4588 against 3.3 × 10⁻⁵, from `thiran_coefficients(20, 40.0)`; not in the JSON). Measured τ_g error there is 5.9 × 10⁻⁷ samples at ν = 10⁻⁶, and the round-2 float DC formula erred by 3.1 × 10⁻⁷; the DC value is now exact. N = 8 at D = 28 and N = 12 at D = 32 already exceed the declared accuracy. (b) **Near Nyquist close to D = N − 1:** at D − (N − 1) = 10⁻⁶ the τ_g error reaches 4.5 × 10⁻³ samples (N = 16), where τ_g(½) itself is 4.5 × 10⁶ samples. Certified on the tested grid (N ∈ {1, 2, 4, 8, 12, 16, 20}): D − N ∈ {0.3, 2, 5} for every N, D − N = 20 for N ≤ 4, and D − (N − 1) = 10⁻³ for every N |
| — | N = 1 with a subnormal D: the float closed form overflowed (an intermediate (D − 1)/D = −∞). It now falls back to exact rationals and returns a₁ = 1.0 |
| CN-FA-1 | Farrow amplification Φ = max Σ_m (m+1)\|d\|^m Σ_n\|C_nm\|: monomial 2.9 × 10³ (N = 4), 1.5 × 10⁷ (8), 3.2 × 10¹⁴ (16); centred 108, 1.3 × 10⁴, 1.5 × 10⁸. Measured relative errors: monomial 1.8 × 10⁻¹¹ (N = 8), 6.2 × 10⁻¹⁰ (10), 1.6 × 10⁻⁶ (16); centred float 1.5 × 10⁻¹⁴, 9.0 × 10⁻¹⁴, 1.8 × 10⁻¹². 0 violations of either bound. The float path is certified to 10⁻¹⁰ for **N ≤ 8 (centred)** and **N ≤ 5 (monomial)**. Beyond, the module falls back to exact rationals per sample (428 samples for N = 10…16; correctly rounded, 0 violations). Extrapolation to D ∈ [4, 8] at N = 4 is exact |
| CN-WS-1 | Windowed sinc, 129 to 65 537 taps: 0 violations of `fir_response_error_bound`. The bound is linear in the length and pessimistic: at 65 537 taps it is 3.3 × 10⁻⁹ against measured errors of 2.3 × 10⁻¹⁶ to 1.3 × 10⁻¹³. Relative to deep stopband lines it becomes large: bound/\|H\| = 5.97 × 10⁻⁶ (2561 taps, −143 dB re passband) and 4.7 × 10⁻² (65 537 taps, −187 dB), while the measured relative errors are 6.8 × 10⁻¹⁰ and 1.9 × 10⁻⁶. Tap-sum cancellation at DC is harmless here (Σ\|h\|/Σh ≤ 3.6; error ≤ 8.5 × 10⁻¹⁴). The length guard raises from about 9.0 × 10⁵ taps (γ_{len+8} > 10⁻¹⁰) |
| CN-KZ-1 | Keys spectrum near its integer zeros, a ∈ {−0.5, −0.75, −1, −0.25}, k = 1, 2, 3, \|ν − k\| = 10⁻¹…10⁻⁸, and on the quadrature branch: 0 violations of `keys_response_error_bound` |
| CN-KZ-2 | The relative bound grows as \|ν − k\|^{−2.000} for a = −½ (fitted −1.9998), because both terms of the closed form cancel to second order at the order-3 zero. It is flat for a ≠ −½ (fitted slope ≤ 1.3 × 10⁻⁴; 3.6 × 10⁻¹⁴ relative for a = −0.75). For a = −½ the measured relative error is 2.3 × 10⁻¹² at 10⁻³ from the zero and 3.4 × 10⁻² at 10⁻⁸, and the relative bound exceeds 10⁻⁹ within **1.47 × 10⁻³** of ν = 1 |
| CN-PROV | the seven round-1 and round-2 result files are equal to their committed blobs before and after the run |

**Answer to the P13 ε_abs question (round-2 Q4).** A per-line check declares ε_abs = (line scale) × (the reference's own a-priori absolute bound at that frequency):
- for an L/M line, (A/L)·`fir_response_error_bound(h)`;
- near a Keys zero, A·`keys_response_error_bound(ν, a)`.

Where that ε_abs exceeds ε_rel·|c|, the line's relative accuracy is not certified. It is checked at ε_abs only and recorded as `reference_limited` (pre-registration §1).

### R3.2 Guards in `reference/kernels.py`

`GUARD_RELATIVE_ACCURACY` = 10⁻¹⁰, one tenth of the AC-RS-2 ε_rel, so that a guarded reference meets the C10 "10× more accurate than the tolerance" rule. Where the a-priori bound exceeds it, the function falls back to exact evaluation if the value is rational, or raises `convergence.ReferenceNotConverged` (code `REFERENCE_NOT_CONVERGED`). The exception carries a `ConvergenceRecord`:
- exactness "certified bound";
- `accepted = False`;
- `declared_accuracy` and `a_priori_bound`;
- `bound_kind` = "a-priori rounding bound; binary64 round-to-nearest, … sin/cos within 4 ulp (budget 16 u)".

| Function | Guard | Kind |
|---|---|---|
| `lagrange_fd_coefficients` | N > 18 (previously ValueError); overflow raises | exact fallback |
| `lagrange_fd_response` | bound (γ_{N+9} + e_c)Σ\|h\| > 10⁻¹⁰ | raise |
| `fir_response` | γ_{len+8} > 10⁻¹⁰ (about 9.0 × 10⁵ taps) | raise |
| `thiran_coefficients` | non-finite float closed form | exact fallback |
| `thiran_phase_delay`, `thiran_group_delay` | ν = 0: exact rational value. Elsewhere: bound/\|τ\| > 10⁻¹⁰. Stability decided exactly (ValueError if unstable); float roots on or outside the unit circle for an exactly stable filter raise | exact fallback at DC; raise elsewhere |
| `thiran_response` | 2e_A/(\|A\| − e_A) > 10⁻¹⁰. On a 1001-point grid it raises at D − (N − 1) ≤ 6 × 10⁻⁵ (N = 1), ≤ 10⁻⁴ (N = 4), ≤ 3 × 10⁻⁴ (N = 8), and certifies at 7 × 10⁻⁵, 3 × 10⁻⁴ and 10⁻³ respectively | raise |
| `farrow_lagrange_filter` | per sample: bound > 10⁻¹⁰·max\|x window\| | exact fallback |

New public functions and their exactness classes (the `EXACTNESS` table is enforced by the round-2 test):

| Function | Class |
|---|---|
| `fir_response_error_bound`, `lagrange_fd_response_error_bound`, `keys_response_error_bound` | certified bound |
| `thiran_is_stable` (criterion or Schur–Cohn) | exact |
| `return_bound=True` on `thiran_response`, `thiran_phase_delay`, `thiran_group_delay` | certified bound (the bound), exact (the value) |
| `GUARD_RELATIVE_ACCURACY`, `FLOATING_POINT_MODEL` | constants |

Existing names and signatures are unchanged; the new keywords are keyword-only. Behaviour changed only where the round-2 function was wrong or refused:
- N > 18 Lagrange now returns taps;
- the Thiran DC value is now exact;
- N = 1 with a subnormal D now returns finite coefficients;
- unstable D at ν = 0 in `thiran_phase_delay` now raises ValueError, as at ν ≠ 0;
- uncertifiable values now raise instead of being returned.

### R3.3 `reference/multirate.py` (C13 planned module)

Every function is **exact** (integer or rational arithmetic) except `round_trip_taps`, which has an exact structure and a float convolution within the returned bound γ_{min(len)}(\|h\| ∗ \|g\|).

| Group | Functions |
|---|---|
| REF-PROTO | `prototype_index` (j = nM − k₀L), `impulse_residue_classes`, `phase_coverage`, `spaced_impulse_positions` (minimal S ≡ 1 mod M, S·L ≥ L_h), `recover_prototype` (bitwise; refuses overlapping responses) |
| REF-RT, REF-RT-LP | `round_trip_support`, `round_trip_taps`, `round_trip_linear_phase`. The rule is generalised to arbitrary origins: equal end gaps or a single tap. A single tap is a pure delay m_first, not the nominal (s + e)/(2L) |
| REF-NYQ | `nyquist_taps_residual` |
| REF-LM-PLAN | `tone_output_bins` (unfolded bin c + iMu, folded bin, kind, conjugation), `plan_collisions` |
| C15 | `output_sample_input_time` (n_out·M/L), `convert_delay`, `latency_record` (the four suffixed fields), `linear_phase_prototype_latency` |

A non-reduced L/M is refused: the index maps assume gcd(L, M) = 1.

### R3.4 End-to-end validation (`test_reference_kernels_validation.py`)

Setup:
- Mock converters are direct sums written in the test, with no call into `kernels`: a circular Lagrange FD FIR; a periodic L/M polyphase converter with windowed-sinc taps; table playback by linear and Keys interpolation at ρ = P/Q, with the kernel evaluated at exact rational arguments.
- Inputs are exact rational multi-tone loops.
- Each output line, read by the brute-force DFT `folding.dft_line` at every bin, is compared per line with two predictions: `lm_image_components` folded by `folding.predicted_lines`, and the C16 zone-reflection fold.

| Case | L/M | Lines | min \|c\| | ε_abs | worst ratio |
|---|---|---|---|---|---|
| Lagrange FD (L = M = 1; tone at Nyquist) | 1/1 | 4 | 1.4 × 10⁻² | 9.1 × 10⁻¹⁴ | 6.8 × 10⁻⁴ |
| windowed sinc | 3/2 | 9 | 1.0 × 10⁻⁷ | 2.5 × 10⁻¹³ | 4.7 × 10⁻⁴ |
| intended on fs_out/2, image on DC | 2/3 | 6 | 4.3 × 10⁻⁸ | 1.2 × 10⁻¹³ | 7.2 × 10⁻⁴ |
| DC input, image on fs_out/2 (M = 1) | 4/1 | 11 | 9.4 × 10⁻⁸ | 3.7 × 10⁻¹³ | 3.2 × 10⁻⁴ |
| decimator, alias on DC, conjugated fold (L = 1) | 1/3 | 4 | 1.3 × 10⁻⁸ | 7.3 × 10⁻¹⁴ | 7.9 × 10⁻⁴ |
| 44.1 → 48 kHz shape, 1281 taps | 160/147 | 160 | 1.4 × 10⁻⁷ | 4.5 × 10⁻¹¹ | 5.1 × 10⁻⁶ |
| planned collision (u = 8, tones 3 and 5) | 3/2 | 3 | 1.4 × 10⁻⁶ | 1.8 × 10⁻¹³ | 5.1 × 10⁻⁴ |
| Keys playback ρ = 7/5 | 5/7 | 15 | 4.7 × 10⁻⁷ | 9.4 × 10⁻¹⁴ | 6.2 × 10⁻⁴ |
| linear playback ρ = 3/8 | 8/3 | 24 | 8.5 × 10⁻⁵ | 1.2 × 10⁻¹³ | 5.0 × 10⁻⁴ |

Notes on the table:
- The worst ratio is max |Δc|/(ε_rel|c| + ε_abs) over every bin, against both predictions. The worst absolute deviation is 3.5 × 10⁻¹⁶.
- The two predictions agree with each other, and the predicted bins equal `multirate.tone_output_bins`.
- The mocks themselves agree, within the tests' tolerances, with `scipy.signal.upfirdn` (10⁻¹³) and `lfilter` (10⁻¹³); playback equals the polyphase form with taps k(j/Q) (10⁻¹⁴).

**Mutations, excess over the criterion:**
- wrong image index: 1.1 × 10¹⁰ – 5.1 × 10¹² (7 cases);
- missing 1/L: 5.0 × 10⁸ – 9.9 × 10⁸ (7 cases);
- missing conjugation: 1.4 × 10⁵ – 1.8 × 10⁹ (8 cases);
- mirrored image index on the 3/2 case: rejected per line while its absolute error stays below 10⁻⁶ (P13).

Five equivalent mutants are identified and not counted: 1/L and the image index with L = 1 (two cases), and conjugation with L = M = 1 below fs/2.

### R3.5 Shared-record mapping

`CertifiedPowerBound.as_convergence_record(which="max" | "min", declared_accuracy=None)` returns a `convergence.ConvergenceRecord`:
- exactness "certified bound", smoothness "analytic";
- parameter "grid_size" with [G], values [upper] or [lower], successive_differences [] (a certificate is not a doubling sequence);
- a_priori_bound = upper − grid_max + E₀ (max), or grid_min + E₀ − lower (min);
- bound_kind naming the Taylor–Bernstein enclosure and the floating-point model;
- accepted = (a_priori_bound ≤ declared_accuracy). With no declared accuracy, the width is used, and `reasons` says so.

Non-breaking: every round-2 field, name and default is unchanged. A test checks that upper − bound ≤ refined max ≤ upper on design 1. The guards' exceptions carry the same record type.

### R3.6 Tests

Command (from the worktree):

```
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q <file>
```

| File | Items | Result | pytest / wall time |
|---|---|---|---|
| `test_reference_kernels.py` (round 2; 4 new docstring items from the new public functions) | 385 | passed | 3.58 s / 4.0 s |
| `test_reference_kernels_conditioning.py` | 47 | passed | 2.24 s / 2.6 s |
| `test_reference_kernels_validation.py` | 58 | passed | 1.00 s / 1.5 s |
| `test_reference_multirate.py` | 76 | passed | 1.24 s / 1.6 s |
| `test_reference_independence.py` | 3 | passed | 0.23 s / 0.5 s |

Total 569 passed, at load average 1.5. The full suite was not run (instruction).

**Round-3 mutants and what catches them:**

| Mutant | Caught by |
|---|---|
| Lagrange guard disabled (N = 24, D = 23.71) | the returned value's bound 5.1 × 10⁻¹⁰ exceeds the declared accuracy (uncertified) |
| relative-only tolerance near a Keys zero (a = −½, ν = 1 + 10⁻⁷) | the 60-digit comparison: error > 64u\|K\|, but ≤ the declared ε_abs |
| round-2 float Thiran DC formula (N = 20, D = 40) | error 3.1 × 10⁻⁷ > 10⁻¹⁰·D; the exact path returns D |
| Thiran guard disabled (N = 20, D = 40, ν = 10⁻⁶) | 60-digit τ_g: error > 10⁻¹⁰·\|τ\| |
| Farrow fallback disabled (N = 13) | the returned bound exceeds the declared accuracy on some samples |
| wrong image index, missing 1/L, missing conjugation, mirrored image index | the per-line criterion against the brute-force DFT of the mock output (R3.4) |
| prototype index k₀L with the wrong sign | bitwise recovery fails |
| impulse spacing S ≢ 1 (mod M); spacing too short | coverage 1/4; overlap refused |
| round-trip taps sampled at mL + 1 | the explicit chain |
| RT-LP rule without the single-tap exception | brute-force symmetry of exact integer taps |
| Nyquist(L) check at the wrong centre | residual > 0.1 |
| unfolded bin c + iLu (L for M); dropped conjugation flag | zone reflection; the brute-force DFT phase |
| latency in output samples where input samples are meant | the measured line phase of a linear-phase converter, 4 cases |

### R3.7 Pre-registration (`docs/M2_4_PREREGISTRATION.md`)

The document is a proposal: it is not evaluated and has no calibration data. For each AC-RS-1…14 it gives the quantity and estimator, the reference and its exactness class, the threshold with its justification, the procedure and α, the sample size with power, fixtures and seeds, required mutations, and the evaluation order.

Changes against R2.5, all from the design calculations (`round3_preregistration_power.json`):
- **AC-RS-7:** Bonferroni over 6 families (α_f = 0.00833) and n = 2000 per family. Pass iff the count is ≤ 9: size 0.0048, power 0.916 at a true rate of 0.3 %. With n = 1000: 0.423.
- **AC-RS-8 coverage:** n = 2000 per family, band [1874, 1924]; P(reject | 0.93) = 0.883. With n = 1000: 0.518.
- **AC-RS-8 detection:** n = 2000 per SNR. Power against a 5-point drop: 0.911–1.000, against 0.097–0.948 at n = 400.
- **Seeds:** five calibration roots derived from stated labels, none in the spent list. Held-out roots come from the freeze commit.
- The usable ranges of R3.1 constrain the fixtures, and `reference_limited` lines are reported separately.

### R3.8 Production module boundary (changes from R2.4)

- `reference/multirate.py` now exists (owner M2.4). It still needs its C13 table entry.
- The production runner maps `ReferenceNotConverged.code` to case ERROR.
- Mock converters for `signals/resamplers.py` exist as test-local templates. They are to be moved, not imported.
- Route A, route B, certificate, latency and round-trip interfaces are named in the pre-registration §5.
- `analysis/resampling.py` still must not import `reference`: its index map, residue rule and certificate are separate implementations, compared in tests.

### R3.9 Questions for the integration authority

1. **C13:** add `reference/multirate.py` (owner M2.4) to the table. Its imports are NumPy and the standard library only.
2. **`kernels.py` → `convergence.py` import:** the guards import `ConvergenceRecord`, `CERTIFIED` and `ReferenceNotConverged` from the shared module. Please confirm, and confirm the one-line whitelist change in the round-2 test.
3. **P13 ε_abs rule:** adopt R3.1's rule (ε_abs = line scale × the reference's own a-priori bound) and the test status `reference_limited` for lines where it exceeds ε_rel|c|.
4. **GUARD_RELATIVE_ACCURACY = 10⁻¹⁰** as a module constant. Should it become a keyword, so that a test can declare its own accuracy, or a shared constant in `convergence.py`?
5. **Deep stopbands of long kernels:** the certified FIR bound is 2.5 × 10⁴ to 1.4 × 10⁷ times the measured error at 65 537 taps. Is a double-double reference (error-free products, correctly rounded phasors) wanted, or are `reference_limited` lines acceptable?
6. **Thiran stability:** the default decision uses Thiran's criterion D > N − 1, compared exactly; the Schur–Cohn recursion is available and agrees in 88 of 88 cases. Is a published criterion acceptable as "exact", or must the recursion always run (about 0.2 s per call at N = 20)?
7. **Pre-registration:** α = 0.05 with Bonferroni over the six negative-control families, n = 2000 per family, SNR and n for detection. These are proposals that need owner approval. The detector definition depends on M2.3 Stage B.
8. **Spent roots:** no root was spent in round 3. The spent list in the pre-registration adds the M2.2 development seeds 2026120260, 424242, 515151 and 616161 to those in the contracts. Please confirm that the list is complete, including any round-3 roots of M2.5 and M2.6.

### R3.10 Failed and repeated work (this round)

- **Multirate tests: 9 failures in the first run, all test-side.**
  - Two docstrings wrapped "Smoothness class" across lines.
  - Centred-prototype captures started after the support.
  - An expected round-trip delay of 31 instead of 15.5.
  - A folded bin compared with an unfolded one.
  - A degenerate integer fixture (constant taps) made the round trip symmetric by coincidence (190 of 3409 rule "disagreements"). The fixture was made generic, and the docstring now states that the rule's "iff" holds for generic taps.
  - The module was unchanged apart from the docstrings.
- **Validation tests: 4 failures in the first run.**
  - Two equivalent mutants were counted as exposure: L = 1 makes 1/L the identity; L = M = 1 below fs/2 makes conjugation the identity.
  - A case note was wrong: tone 11 (22 kHz) folds at 16 kHz with a *positive* residual. It was replaced by tone 5 (10 kHz → 6 kHz, conjugated). Tone 11 would also have collided with tone 5 (11 ≡ −5 mod 8).
  - A DC-line threshold of 10⁻⁶ was arbitrary; the line was 9.2 × 10⁻⁷. It is now checked against ε_abs.
  - Before the first run, a vacuous assertion and a redundant cache were removed from the draft. The mirrored-index mutant replaced the vacuous check.
- **Conditioning tests: 3 failures in the first run.**
  - `lower ≤ grid_min` is false when grid_min is a rounded negative value; the test now includes E₀.
  - The Thiran guard point for N = 4 was at ν = 1/2, not 0.4999.
  - D = 7 + 2⁻⁵² is not representable in binary64: it rounds to 7.0, the singular point. Investigating this found the overflow of `thiran_coefficients` for N = 1 with a subnormal D, which is now fixed by an exact fallback, and the float-API misclassification at D = nextafter(N − 1, N) for N = 11 and 12 (CN-TH-4, added to the study after its first run).
- **Exact stability was too slow at first.** The Schur–Cohn recursion in rationals took 11.5 s for 50 calls at N = 20. The default now uses Thiran's criterion, with the recursion available and cross-checked.
- **Study script run twice.** The first run was on uncommitted code, with 11 claims. The re-run at `529c9e0`, with the float-API part of TH-d and claim CN-TH-4 added, gave identical values for every common claim and section. Only the second is committed.
- **Design-calculation script run twice.** The first run was on uncommitted code, with the detection table at n = 400 only; n = 2000 was added when that power proved too low. Only the clean run is committed.
- **One mutant strengthened after review of my own tests** (`8dbe01e`). The dropped-conjugation mutant had only checked that the flag is non-trivial; it now fails against a brute-force DFT.

### R3.11 Verification record

```
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round3_conditioning.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round3_preregistration_power.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_kernels.py \
    tests/analytic/test_reference_kernels_conditioning.py tests/analytic/test_reference_kernels_validation.py \
    tests/analytic/test_reference_multirate.py tests/analytic/test_reference_independence.py
```

| Claim | Result | Tolerance (declared before the first run) | Status |
|---|---|---|---|
| CN-LG-1, CN-LG-2, CN-LG-3 | 0, 0, 0 violations | 0 | verified |
| CN-TH-1, CN-TH-2, CN-TH-3 | 0, 0, 0 | 0 | verified |
| CN-TH-4 | 0 ValueError outcomes | 0 | verified (added after the first run) |
| CN-FA-1, CN-WS-1, CN-KZ-1 | 0, 0, 0 | 0 | verified |
| CN-KZ-2 | 1.6 × 10⁻⁴ | 0.1 | verified |
| CN-PROV | 0 files changed | 0 | verified |

## Round 4 (checkpoint 18)

| | |
|---|---|
| Authority | Checkpoint 18 §4 (`docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt`): continue preparation of controlled production implementation; submit the complete AC-RS-1…14 pre-registration package (sample sizes, power, tolerances, conditioning bounds, reference independence, mutation coverage, reserved seed roots); preserve the original failed research checks; no binding statistical evaluation before approval. No production code was written (`analysis/resampling.py`, `signals/resamplers.py` absent) |
| Branch | `research/m2.4-round4`, worktree `/home/claude/wt/m2.4-r4`, from `25efbcf` |
| Commits | `aed465a` (reference addition, fixtures, tests, design script), `bf47598` (design result, clean tree), and the documentation commit that adds this section |
| Files added | `tests/analytic/m2_4_mock_converters.py` (specified fixtures, not a test module), `tests/analytic/test_m2_4_mock_converter_fixtures.py`, `tests/analytic/test_reference_multirate_round4.py`, `scripts/research/m2_4/round4_preregistration_package.py`, `results/research/m2_4/round4_preregistration_package.json`, `docs/M2_4_PREREGISTRATION_PACKAGE.md`, `docs/M2_4_PRODUCTION_INTERFACE.md` |
| Files changed | `src/dsp_lab/reference/multirate.py` (one public function added, `per_line_check`; every existing signature unchanged); `docs/M2_4_PREREGISTRATION.md` (revision 2 and revision log appended; superseded round-3 passages marked in place, none deleted); this plan (this section appended) |
| Unchanged | `reference/kernels.py`; every earlier script and result under `scripts/research/m2_4/` and `results/research/m2_4/`, including the failed checks ZL-3, FD-4a and FD-5 (S7 of the result: 9 files equal to their committed blobs before and after the run); every existing test file; `MATHEMATICAL_CONTRACTS.md`, `errors.py`, configurations, `TEST_INVENTORY.md`, `LIMITATIONS_REGISTER.md` |
| Environment | Python 3.13 (`/tmp/venvt`), NumPy 2.5.3, SciPy 1.18.1 (tests and scripts only), `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`; shared two-CPU Linux container, load average 0.45 at the test run |

### R4.1 Pre-registration package

`docs/M2_4_PREREGISTRATION.md` revision 2 gives, for every criterion, the sample, the power (stochastic) or the minimum detectable effect (deterministic), the tolerance and its derivation, the conditioning bounds, the reference used and why it is independent, the mutation coverage and the seeds (R2-C1…C14). `docs/M2_4_PREREGISTRATION_PACKAGE.md` is the one-page index. The design result (`round4_preregistration_package.json`, 0.7 s, 9 of 9 claims; tolerances declared in the script before its run):

| Claim | Value | Tolerance |
|---|---|---|
| PK-FP AC-RS-7 family-wise size at p = 0.01 | 0.0290 | ≤ 0.05 |
| PK-COV coverage power against 0.93 | 0.883 | ≥ 0.8 |
| PK-DET detection power against Pd − 0.05 (6 and 9 dB, ν = 50…∞) | ≥ 0.883 | ≥ 0.8 |
| PK-MDE AC-RS-2 MDE at the largest line of every template | 1.09 × 10⁻⁹ | ≤ 10⁻⁸ |
| PK-COND raises on the AC-RS-5 fixture grids | 0 | 0 |
| PK-SEED collisions of the six M2.4 roots | 0 | 0 |
| PK-MUT mutation-map tests missing (31 entries) | 0 | 0 |
| PK-IND forbidden imports of the expected-value references | 0 | 0 |
| PK-PROV earlier result files changed | 0 | 0 |

**Findings.**
1. **The round-3 detection reference is wrong for the C19 detector.** C19 tests θ̂ᵀΣ̂⁻¹θ̂/2 against F(2, ν); Pd is the noncentral-F probability, of which round 3's Marcum Q is the ν → ∞ limit. At 9 dB, Pd = 0.5535 (ν = 50), 0.6049 (100), 0.6505 (1000) against 0.6555. Judged against the round-3 band, a correct detector would be rejected with probability 1.000 (ν = 50) and 0.920 (ν = 100). Revision 2 (R2-4) uses Pd(ν) at the declared ν. This was open in round 3 ("recomputed from the frozen detector definition at the freeze"); nothing had been evaluated.
2. **Under the adopted ε_abs rule most sinc stopband images are `reference_limited`.** 158 of 160 lines in the 160/147 template, 6 of 9 in the 3/2 template; every intended line is certified. A line is certifiable when |c| ≥ ε_ref/ε_rel: 8.2 × 10⁻⁷ to 1.4 × 10⁻⁴ on the templates. The limited lines stay checked absolutely (7.3 × 10⁻¹⁴ to 4.5 × 10⁻¹¹). Revision 2 adds a criterion-level rule: every intended line must be certified.
3. **The AC-RS-5 fixture ranges are certified in full**: Lagrange N = 1…7 on [0, N], Thiran N = 1…6 on [N − 1 + 10⁻³, N + 2], Farrow N = 3, 5; 0 raises; largest reference bounds 2.3 × 10⁻¹⁴ (Lagrange), 1.4 × 10⁻¹¹ relative (Thiran group delay), 5.9 × 10⁻¹³ relative (Farrow). Round 3 had left Thiran N = 3, 5, 6 to the guard at generation time.
4. **AC-RS-7 operating point.** Power 0.8 is reached at a true false-report rate of 0.365 %; the probability that all six families pass is 0.592 at 0.3 %. A converter must be well below 0.3 % to pass reliably; the claim "below 1 % with confidence" is what is tested.

### R4.2 `multirate.per_line_check` (exact)

The P13 decision with the round-3 rule: within iff |c_meas − c_pred| ≤ ε_rel|c_pred| + ε_ref + ε_meas; `reference_limited` iff ε_ref > ε_rel|c_pred| (strict); statuses `pass`, `reference_limited` (never a pass), `fail`; `c_pred=None` for an empty bin (absolute check, never limited). Every float input is converted to its exact rational value and the inequality is decided by two exact squarings, so no boundary case depends on rounding. Class **exact** (the module's `EXACTNESS` rule).

Tests (`test_reference_multirate_round4.py`, 23 items, 0.10 s):
- unit and boundary (dyadic equality cases, one ulp beyond, strict "exceeds", a predicted zero line, invalid arguments);
- second computation: 149 boundary cases agree with 80-digit Decimal;
- mutations: a float-evaluated decision (disagrees with Decimal on at least one boundary case), a relative-only tolerance, `reference_limited` counted as pass, limitation judged on the total ε_abs;
- round-3 decisions: the guard constant and its records, Thiran's criterion against Schur–Cohn at the LAB-RS-011 and N07 parameters.

### R4.3 Specified mock-converter fixtures

`tests/analytic/m2_4_mock_converters.py` holds the round-3 templates (`tone_input`, `mock_fd`, `mock_polyphase`, `mock_playback`, `linear_exact`, `keys_exact`) with a `SPEC` table (equation, summation order, arithmetic, a-priori bound), `device_rounding_bound` (the device term of the round-3 ε_abs, now ε_meas) and the N03 template. `test_m2_4_mock_converter_fixtures.py` (19 items, 0.83 s): bitwise identity with the frozen round-3 copies on all 9 validation cases; NumPy-and-stdlib-only imports, no FFT; the declared bound equals the round-3 device term; N03 rejected per line while the correct template never fails. Production `signals/resamplers.py` is to be created by moving this module (interface §3).

### R4.4 Production interface specification

`docs/M2_4_PRODUCTION_INTERFACE.md`: signatures, units, C15 and C3 conventions, record fields and error codes of `analysis/resampling.py` (ratio declaration, stimulus plan, route A, band figures, route B lines, fractional delay, latency, round trips) and `signals/resamplers.py` (templates, N01–N11, H01–H05), with the production derivation each function must use so that it differs from its reference (C13).

### R4.5 Tests

```
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q <file>
```

| File | Items | pytest time | wall |
|---|---|---|---|
| `test_reference_kernels.py` | 385 | 3.84 s | 4.3 s |
| `test_reference_kernels_conditioning.py` | 47 | 2.24 s | 2.6 s |
| `test_reference_kernels_validation.py` | 58 | 1.00 s | 1.4 s |
| `test_reference_multirate.py` (+1 docstring item for `per_line_check`) | 77 | 1.15 s | 1.6 s |
| `test_reference_multirate_round4.py` (new) | 23 | 0.10 s | 0.4 s |
| `test_m2_4_mock_converter_fixtures.py` (new) | 19 | 0.83 s | 1.3 s |
| `test_reference_independence.py` | 3 | 0.24 s | 0.5 s |

Total 612 passed. The full suite was not run (instruction: light scripts on a shared machine).

### R4.6 Failed and repeated work (this round)

- **One test-side failure in the first run** of `test_reference_multirate_round4.py`: I had asserted more than 300 boundary cases without counting them; the filter (exact deviation on the real axis) yields 149. The assertion now states ≥ 100 with the count in a comment. The module was unchanged.
- **One test-side correction before the first passing run** of the fixture test: the N03 test first passed the whole round-3 ε_abs as the reference part, which (correctly) classed the small stopband lines as `reference_limited`. The test now splits ε_ref and ε_meas as revision 2 specifies.
- **Design script exercised before its committed run.** Its section functions were called once in a scratch session (no result file written) to find script errors. After that I changed two things before committing: the `reference_limited` classification no longer carries the factor-2 margin (the decision names the reference's own bound), and claim PK-MDE was replaced, because the first draft compared a relative MDE with mutant excess factors (different quantities). The PK-MDE tolerance (10⁻⁸) was declared after the scratch session had shown smallest-line MDEs, not the largest-line values it tests; it is a design claim, not an evaluation. The script was run once on the clean tree `aed465a`; that result is the committed one.

### R4.7 Questions for the integration authority

1. **ε_abs split.** The round-3 decision defines ε_abs as the reference's own bound; the validated tolerance also contains device and read rounding. Revision 2 keeps the round-3 total and classifies `reference_limited` by ε_ref alone (R2-1). Please confirm, or state that ε_meas must be declared separately in the shared contract (P13 wording).
2. **Criterion-level rule for AC-RS-2.** An intended line that is `reference_limited` makes the case ERROR (fixture outside the usable range). Please confirm that ERROR, not FAIL, is the right outcome.
3. **Detection reference.** Pd(ν) from the noncentral F at the declared ν replaces the Marcum Q band (R2-4). This touches the M2.3 Stage B detector definition: please confirm that C19's ν is design-determined (noise-reference N_ref − 1 or Satterthwaite) for every M2.4 detection fixture, so that Pd(ν) is fixed before generation.
4. **Development root.** A sixth M2.4 root (7837581508907984706) is reserved for production unit tests only. Please add it to the reserved list in `docs/PARALLEL_PROGRAMME.md` and the contracts' seed register.
5. **Fixture move.** Approve moving `tests/analytic/m2_4_mock_converters.py` to `src/dsp_lab/signals/resamplers.py` when production is authorised (interface §3), and the `RESAMPLE_*` codes of interface §2.8.
6. **C13 entry text** for `reference/multirate.py`: add "exact per-line P13 decision (`per_line_check`)" to its content column.

### R4.8 Verification record

```
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round4_preregistration_package.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_kernels.py \
    tests/analytic/test_reference_kernels_conditioning.py tests/analytic/test_reference_kernels_validation.py \
    tests/analytic/test_reference_multirate.py tests/analytic/test_reference_multirate_round4.py \
    tests/analytic/test_m2_4_mock_converter_fixtures.py tests/analytic/test_reference_independence.py
```

No root was spent and no random number was drawn in round 4.

## Round 5 (checkpoint 19)

### R5.0 Pre-declared claims of the round-5 statistics review script (committed before the script was written)

Script: `scripts/research/m2_4/round5_statistics_review.py` → `results/research/m2_4/round5_statistics_review.json`. Design calculation only: no random number, no seed, no calibration or held-out population, no production code. It recomputes every statistical number of AC-RS-7 and AC-RS-8 (Revision 2, R2-4) by two routes and judges the claims below. The tolerances are declared here and are not changed after the run; a claim that is not verified stays recorded as not verified.

Routes. (A) SciPy closed forms (`binom`, `beta`, `f`, `ncf`, `ncx2`), as round 4. (B) independent: exact binomial sums in integer arithmetic (the float probability taken as its exact rational value); the Clopper–Pearson threshold from the exact tail inequality; the noncentral-F detection probability from the Poisson-mixture series Pd(ν) = Σ_k e^{−λ/2}(λ/2)^k/k! · Σ_{j≤k} b_j with b_0 = P_FA, b_j = b_{j−1}·q·(ν/2 + j − 1)/j, q = 1 − P_FA^{2/ν} (standard library only); (C) for Pd(ν) a third route by direct numerical integration, Pd = ∫ Q₁(√λ, √(2c s/ν)) f_{χ²_ν}(s) ds with composite Gauss–Legendre nodes (NumPy only, Q₁ by its own Poisson series).

| Claim | Statement | Tolerance |
|---|---|---|
| R5-BIN | largest \|route A − route B\| over every binomial probability used (sizes, powers, band contents) | ≤ 10⁻¹² |
| R5-CP | the passing count of AC-RS-7 (9) and every band limit of AC-RS-8 from route B differ from route A in | 0 cases |
| R5-NCF | largest \|Pd_A − Pd_B\| over SNR ∈ {6, 9, 12, 15} dB and ν ∈ {50, 100, 1000, 10000} | ≤ 10⁻⁹ |
| R5-QUAD | largest \|Pd_C − Pd_B\| on the same grid | ≤ 10⁻⁹ |
| R5-THR | largest relative difference between the closed-form threshold c_ν = (ν/2)(P_FA^{−2/ν} − 1) and SciPy `f.isf` | ≤ 10⁻¹² |
| R5-LIM | at ν = 10⁵, for each SNR: \|ν·(Pd(∞) − Pd(ν)) − C(λ)\|/C(λ), with C(λ) = t²·e^{−(t+λ/2)}·√(λ/(2t))·I₁(√(2λt)), t = −ln P_FA (first-order term of the ν → ∞ expansion; I₁ by its power series) | ≤ 0.05 |
| R5-FWER | AC-RS-7 family-wise size at the boundary p = 0.01: the Bonferroni bound 6 × (exact size) | ≤ 0.05 |
| R5-REPRO | largest \|route B − committed round-4 value\| over the S1 numbers of `round4_preregistration_package.json` (power, sizes, Pd, band contents; band limits and the passing count equal) | ≤ 10⁻⁹ |
| R5-PROV | earlier result files under `results/research/m2_4/` that differ from their committed blobs, before and after the run | 0 |

R5-LIM is an asymptotic statement checked at one ν; its tolerance (5 %) is **provisional** (the second-order term is not bounded analytically). Every other tolerance is a rounding-level agreement between two computations of the same exact quantity.

### R5.1 Record

| | |
|---|---|
| Authority | Checkpoint 19 §6: controlled production preparation and deterministic development testing; complete the mathematical justification of statistical power, finite-degree-of-freedom detection probabilities and family-wise error control; preserve the failed research checks; do not consume reserved binding seeds. No production code was written |
| Branch | `research/m2.4-round5`, worktree `/home/claude/wt/m2.4-r5`, from `b4af6d9` |
| Commits | `0212322` (R5.0, claims declared before the script), `9e098f4` (script), `9c928fa` (result, single run on the clean tree `9e098f4`), and the commit that adds this record, the review document and the test file |
| Files added | `docs/M2_4_MATHEMATICAL_REVIEW.md`, `scripts/research/m2_4/round5_statistics_review.py`, `results/research/m2_4/round5_statistics_review.json`, `tests/analytic/test_m2_4_round5_deterministic.py` |
| Unchanged | `reference/kernels.py`, `reference/multirate.py`, `docs/M2_4_PREREGISTRATION.md` (no threshold, α, n, SNR, family or root changed; no addendum was needed), every earlier script, result (R5-PROV: 10 files equal to their committed blobs, including the failed checks ZL-3, FD-4a, FD-5) and test file |
| Scope | Narrowed by the coordinator on resumption (2026-12-08): statistics review, coverage table, deterministic tests only for items without a device-level deterministic check, this record. Not done: additions to the reference modules, an update of `docs/M2_4_PREREGISTRATION_PACKAGE.md` |

### R5.2 Statistics review (`docs/M2_4_MATHEMATICAL_REVIEW.md` §1–4)

9 of 9 pre-declared claims verified (16.4 s): R5-BIN 3.9 × 10⁻¹⁵, R5-CP 0, R5-NCF 2.0 × 10⁻¹⁴, R5-QUAD 4.6 × 10⁻¹², R5-THR 2.6 × 10⁻¹⁶, R5-LIM 6.1 × 10⁻⁴, R5-FWER 0.0290, R5-REPRO 2.1 × 10⁻¹⁴ (110 numbers, 22 discrete items), R5-PROV 0.

- The AC-RS-7 rule is exactly "count ≤ 9" (exact tail inequality, equivalent to the Clopper–Pearson form); size 0.004837 per family; family-wise ≤ 0.02902 under any dependence.
- Closed forms: F(2, ν) threshold c_ν = (ν/2)(P_FA^(−2/ν) − 1); Pd(ν) as a Poisson mixture of finite negative-binomial sums; Marcum Q as its ν → ∞ limit; Pd(∞) − Pd(ν) = C(λ)/ν + O(ν⁻²) with C in closed form (2.88, 4.98, 0.99, 9.4 × 10⁻⁴ at 6, 9, 12, 15 dB).
- A correct system fails at least one of the 13 held-out statements with probability about 0.029 (three 99 % coverage bands dominate).
- The 15 dB detection band reaches n: no power against over-detection.

### R5.3 Coverage of the §6 list (`docs/M2_4_MATHEMATICAL_REVIEW.md` §5)

All thirteen items map onto AC-RS-1, 2, 3, 4, 5, 8 and 9. Three gaps, each with a proposed (not adopted) criterion: FIR (Lagrange) group delay has no certified reference; round-trip magnitude accuracy is not judged by AC-RS-5; image and alias rejection are not reported as figures.

### R5.4 Deterministic tests (`tests/analytic/test_m2_4_round5_deterministic.py`, 13 items, 0.5 s)

Through `m2_4_mock_converters` only, no seed: images and aliases against `certified_power_bound`; device passband gains inside the certified enclosure; enclosures against an independent dense sum; phase, group delay and latency in the four C15 units (tone phase slope and impulse peak, bitwise centre tap); a round trip through two converters against `round_trip_taps` and the Nyquist residual bound; the device rounding bound against exact rational sums. Mutants rejected: unfiltered decimator, latency in the wrong unit, down-conversion one high-rate sample late, non-Nyquist prototype, binary32 taps.

M2.4 reference files with the new one: 625 passed (612 + 13).

### R5.5 Failed and repeated work (this round)

- The statistics script was run once; nothing was re-run. It was only byte-compiled before its commit.
- The session was interrupted by a usage limit after that run and resumed on 2026-12-08; the result file written by that single run was committed unchanged on resumption (its provenance block names `9e098f4`, clean).
- **One test-side failure in the first run of the new test file:** I asserted `lower ≤ grid_min`. `grid_min` is a computed point value and was −4.9 × 10⁻¹⁵ at a stopband zero, while `lower` is clamped at 0. The assertion was wrong, not the reference; it now states the enclosure and `grid_min ≥ lower − E₀`.
- Post hoc observation, not a criterion evaluation: certificate-to-grid distance 0.0122 dB and 0.0150 dB on the two stopband fixtures, against the AC-RS-4 figure 0.01 dB (review §6, item 4).

### R5.6 Questions for the integration authority

1. Add `kernels.fir_group_delay` (review §5, gap 1), or restrict the AC-RS-5 τ_g clause to Thiran and linear-phase fixtures?
2. Adopt the round-trip accuracy clause and the rejection-figure fields (review §5, gaps 2 and 3)? Both would be additions by a dated addendum, with no threshold change.
3. Require a noise-reference σ̂² (ν = N_ref − 1, ν ≥ 1000 suggested) for every AC-RS-8 detection fixture, so that Pd(ν) is exact (review §6, item 2)?
4. Is the 0.01 dB `certificate_max_gap_db` meant for stopbands as deep as −104 dB, or for passbands and moderate stopbands only (review §6, item 4)?
5. Is a 2.9 % chance failure of a correct system at the held-out step acceptable to the owner (review §6, item 1)?

### R5.7 Verification record

```
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_4/round5_statistics_review.py
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_kernels.py \
    tests/analytic/test_reference_kernels_conditioning.py tests/analytic/test_reference_kernels_validation.py \
    tests/analytic/test_reference_multirate.py tests/analytic/test_reference_multirate_round4.py \
    tests/analytic/test_m2_4_mock_converter_fixtures.py tests/analytic/test_reference_independence.py \
    tests/analytic/test_m2_4_round5_deterministic.py
```

Python 3.13, NumPy 2.5.3, SciPy 1.18.1 (script and tests only). No root was spent and no random number was drawn in round 5.
