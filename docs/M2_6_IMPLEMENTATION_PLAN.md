# M2.6 implementation plan: oscillator and wavetable analysis (specification only)

Status: **specification and research only** (Workstream E of the owner directive "Accelerated Parallel Research and
Development Programme", `docs/governance/reviews/2026-12-01_15_OWNER_ACCELERATED_PARALLEL_PROGRAMME.txt`, §3 and §11).
No M2.6 source code, lab case, configuration or production fixture generator exists or may be written until M2.6 is
separately authorised. M2.3 is not authorised for production either; M3 is not authorised. This plan adds no
production code. It adds research verification scripts (`scripts/research/m2_6/`) and their results
(`results/research/m2_6/`), which nothing in `src/` or `tests/` imports.

Revision 1 (2026-12-01), branch `research/m2.6-oscillator` from commit `4d9e57a`. Structure follows
`docs/M2_3_IMPLEMENTATION_PLAN.md` Part B. It uses the shared conventions of `docs/MATHEMATICAL_CONTRACTS.md` (C1–C13)
without changing them; the changes it needs are proposals in R19.

**Labels.**
- **Established**: a standard result, with a cited source re-verified in R22.
- **Proposed**: an engineering choice of this plan that needs validation before it is relied on.
- **Verified here**: checked numerically in this cycle by a script in `scripts/research/m2_6/`, with the result
  recorded in `results/research/m2_6/` (R21 lists every claim with its number).

"Exact" marks analytic ground truth; "converged" marks a numerical reference whose own error is characterised by a
convergence record (C10).

**Notation.** fs sample rate; N analysis length; f0 fundamental; k harmonic order; c_k complex amplitude of harmonic k
in the cosine-phase convention of C3 (x(t) = Σ_k Re{c_k e^{j2πk f0 t}}, peak amplitude |c_k|); for exponential Fourier
series of a waveform of period 1, x(t) = Σ_k a_k e^{j2πkt} with a_{−k} = a_k* and c_k = 2a_k (k ≥ 1). L table length;
T̂_k table Fourier coefficients; H(ν) continuous Fourier transform of an interpolation kernel; β FM/PM index; J_n Bessel
function of the first kind; cents = 1200 log₂(f/f_ref) (C12).

## R1. Final scope and boundaries

M2.6 measures the **quality of oscillators other than aliasing**: how closely an oscillator realises its declared
frequency, phase, harmonic content and modulation behaviour, and how that changes with pitch, time and arithmetic.

| ID | Capability | In M2.6 | Boundary |
|---|---|---|---|
| O1 | Frequency accuracy | fundamental frequency of a steady oscillator; tuning error in cents against the declared intended frequency (A4, temperament, note, pitch bend) and, if declared, against the device's quantised frequency; confidence interval from the covariance of the estimator used; efficiency against the Cramér–Rao bound (CRB) | perceptual and polyphonic pitch deferred (OWNER-012); the clock offset between device and capture is a declared uncertainty, not measured (R18) |
| O2 | Phase accuracy and phase reset | per-harmonic phase against the ideal after a declared alignment (gain, delay); shape phase; initial phase and timing at a reset or note-on event; phase distribution over repeated note-ons | phase of folded components: M2.3 |
| O3 | Harmonic amplitude and phase preservation | complex amplitude of every in-band harmonic against the ideal waveform: magnitude error (dB), phase error, error-vector ratio, harmonic error ratio | lines identified as aliases: M2.3 |
| O4 | Band-limitation quality other than aliasing | passband droop versus harmonic frequency; roll-off near fs/2; Gibbs overshoot relative to the ideal band-limited waveform's own; DC offset; missing and unexpected in-band harmonics | residual aliasing of BLIT, PolyBLEP, minBLEP and DPW: M2.3 A |
| O5 | Wavetable interpolation error | kernel droop and phase H(k/L); in-band interpolation images (spurious harmonics p = k + rL with p f0 < fs/2); time-domain error RMS and peak; conformance to the declared kernel | folded images: M2.3 B; a sample-rate converter characterised as a system: M2.4 |
| O6 | Mipmap and table transitions | switch pitches; discontinuity at a switch; spectral change across it; crossfade law; mis-indexed tables | aliasing caused by a late switch: M2.3 |
| O7 | Frame scanning and morphing | measured frame-weight trajectory against the declared one; control-rate (zipper) sidebands; morph-law conformance; frame-step discontinuities | aliasing of morph sidebands: M2.3 B |
| O8 | Hard sync | reset timing per master period (sub-sample) and jitter; synced waveform against its closed form; band-limited sync against the truncated ideal series | sync aliasing: M2.3 A |
| O9 | FM / PM accuracy | index, ratio, carrier and modulator frequencies; sideband complex amplitudes against J_n(β); reflection below 0 Hz; time-varying index (operator envelopes, M2.3 R1 D); feedback FM against the declared recursion and its continuous limit | sideband folding at fs/2 and FM collisions: M2.3 D |
| O10 | Modulation discontinuities | time-localised steps, slope changes and phase jumps (clicks) at parameter changes; location, size and confidence; expected (declared event) or unexpected | harshness mechanisms as a whole: M2.3 R14; no perceptual claims |
| O11 | Pitch-dependent artifacts | O1–O6 metrics over a declared pitch grid; jumps and trends | alias level versus pitch: M2.3 |
| O12 | Unison and detune | per-voice frequency and detune (cents) with confidence; spread law; amplitude balance; start-phase distribution; resolvability | stereo spread and width: M2.7 |
| O13 | Numerical stability | exact emulation of the declared phase-accumulator arithmetic (integer N-bit, float32, float64): frequency resolution, periodicity, drift; float32 against float64 builds; long-run drift; subnormal values in captured output or exposed state | NaN/Inf recovery, fault behaviour and denormal CPU cost: M2.11 and runtime policy (no performance claims) |

**Boundaries with other milestones.**
- **M2.3 (aliasing).** Every statement that a line is an alias, fold identification (k, m, sign r), alias-to-signal
  ratios and collision analysis belong to M2.3. M2.6 consumes M2.3's predicted folds: it excludes predicted folded
  lines from its harmonic tables, and marks an intended harmonic that a fold lands on as `collision_unresolved`. M2.6
  never classifies a line as aliasing.
- **M2.4 (resampling).** The characterisation of a resampler as a system (passband, stopband, images, decimation
  aliasing) belongs to M2.4. M2.6 treats table read-out interpolation as part of an oscillator and uses kernel spectra
  only to predict the oscillator's harmonics. For a sample-playback oscillator whose read-out is a resampler, M2.4
  characterises the converter and M2.6 the oscillator-level result.
- **M2.5 (nonlinear).** Static or dynamic nonlinearities after the oscillator (drive, waveshaping) belong to M2.5.
  Oscillators with internal nonlinear feedback (feedback FM) are M2.6 for the intended spectrum, M2.3 for its folds.
- **M2.8 (dynamics and envelopes).** Amplitude-envelope timing belongs to M2.8 (open question Q5); M2.6 measures an
  envelope only as a time-varying oscillator parameter (FM index trajectory, morph position).
- **M2.10 (uncertainty).** M2.6 reports per-measurement statistical intervals only (`uncertainty.status =
  statistical_only`, C8); no uncertainty budget.
- **M2.11 (numerical recovery).** Fault behaviour, NaN/Inf and denormal recovery belong to M2.11. M2.6 characterises
  arithmetic accuracy and reports subnormal values as a status.

**Characterisation first.** Every M2.6 result is an objective characterisation (values, uncertainty, validity,
trust). Profile-specific evaluation (R14) is applied afterwards and never changes a measured value (C9; Heritage DSP
Protection Policy). A deviation from an ideal is never a defect by itself.

## R2. Module boundaries and shared-primitive dependencies

| Module (planned) | Responsibility | May import | Must not import |
|---|---|---|---|
| `dsp_lab/reference/oscillator.py` | Exact phase-accumulator arithmetic (integer; emulated float32/float64 with rational tracking); the continuous-limit feedback-FM series; unison and morph references; expected statistics of declared drift models; step-plus-ramp series of piecewise-linear waveforms (hard sync, PWM) **unless** M2.3's Fourier tables provide it (Q7) | NumPy, standard library, `dsp_lab.reference.aliasing` (M2.3: Fourier tables, Bessel J_n, kernel spectra, folds, convergence records) | `dsp_lab.analysis`, `dsp_lab.runner`, `dsp_lab.signals`, SciPy (C10 import rule) |
| `dsp_lab/analysis/oscillator.py` | Tuning with confidence (O1); harmonic table against a declared ideal with an alignment model (O2–O5); FM index and ratio fit (O9); unison (O12) | `lines` (M2.3), `frequency`, `fundamental` (M1), `spectrum`, `config`, `errors` | `dsp_lab.reference` |
| `dsp_lab/analysis/oscillator_events.py` | Time-localised discontinuity detection (step, ramp, phase jump; O10); sync reset timing (O8); mipmap switch events (O6) | as above | `dsp_lab.reference` |
| `dsp_lab/analysis/oscillator_tracking.py` | Segment-wise tracking: drift and Allan deviation (O13), morph and scan trajectories (O7), index trajectories (O9), pitch sweeps (O11) | `oscillator`, `lines`, `config`, `errors` | `dsp_lab.reference` |
| `dsp_lab/signals/oscillators.py` | Mock oscillators, correct, defective and heritage, computed sample by sample with declared arithmetic (never from the reference formulas) | NumPy | analysis, reference |
| `dsp_lab/runner/cases_m2_6.py` | Lab cases: fixture → analysis → verdict | analysis, reference (expected values), policy | — |
| `dsp_lab/runner/measurement_gate.py` (extension) | Oscillator validity conditions; the profile layer shared with M2.3 R13 | analysis results | analysis internals |
| `scripts/m2_6/` | Statistics archives, convergence records, mutation fixtures, performance | all | — |
| `scripts/research/m2_6/` (this cycle) | Research verification only | NumPy, SciPy, standard library | `dsp_lab` (in particular `dsp_lab.analysis`) |

**Interfaces.** The analyser takes a capture, a stimulus or control plan (note, event times, morph or index
trajectory) and an optional **declared oscillator model**: waveform or harmonic table, accumulator arithmetic, table
length and kernel, mipmap rule, FM operator graph, unison spread, drift model. Without a declared model it reports
characterisation only (frequency, harmonic table, events as black-box anomalies). Expected values in tests come from
`reference` or from converged independent simulations, never from the analyser.

**Shared primitives.** M2.6 re-implements none of these (C13). Where M2.6 research needed one before it exists, the
research scripts contain an explicitly labelled stand-in, never to be promoted.

| Primitive | Owner | M2.6 use | Exists now | Provisional research stand-in (research only) |
|---|---|---|---|---|
| Fold calculator, exact rational plans (C2) | M2.3 `reference/aliasing.py` | exclude folded lines; collision flags; FM folds; coherent frequency selection (M2.3 §4.2) | no | exact integer bin rule in `fm_bessel_sidebands.py::predict` |
| Line estimator with covariance (C3, C8) | M2.3 `analysis/lines.py` | harmonic complex amplitudes, FM sidebands, unison voices, images | no | direct DFT bins on coherent fixtures; the harmonic NLS in `frequency_crb.py` |
| Detection statistics (Rayleigh, Rice, χ², union bound) | M2.3 R5.3 | missing and unexpected harmonics, in-band images, sideband presence | no | not needed for research |
| Fourier tables, Bessel J_n, interpolation-kernel spectra | M2.3 `reference/aliasing.py` | ideal harmonic tables, sideband references, droop and images | no | the research scripts' own implementations |
| Convergence records (C10) | Workstream F | feedback-FM and windowed-sinc references | no | convergence rows in the result JSON files |
| FFT and window conventions (C1, C5) | `analysis/spectrum.py` | all | yes | — |
| Frequency estimation | M1 `frequency.py`, `fundamental.py` | O1; seeds for harmonic fits | yes | — |
| Validity gate; profiles and finding classes | `runner/measurement_gate.py`; M2.3 R13 profile layer | evaluation | gate yes; profiles no | — |
| Seed registry, archives, digests | M2.2 workflow; Workstream F | statistics | M2.2 scripts | — |

## R3. Independent references, exact or converged

| Ref | Reference | Type | Status | Applicability and limits |
|---|---|---|---|---|
| REF-OSC-1 | Fourier series of trivial waveforms (period 1, exponential form): saw 2t − 1 on [0, 1): a_k = j/(πk); square (+1 on (0, ½), −1 on (½, 1)): a_k = −2j/(πk), k odd; triangle 1 − 4\|t\| on [−½, ½): a_k = 4/(π²k²), k odd; centred unipolar pulse of duty D: a_k = sin(πkD)/(πk), a_0 = D | exact | **Verified here** (V-TW-1) | standard Fourier analysis; the phase convention (cosine, time zero at the stated point) must be declared with every table |
| REF-OSC-2 | Step-plus-ramp formula for any piecewise-linear periodic waveform: a_k = Σ_i [ΔJ_i/(j2πk) + ΔS_i/(j2πk)²] e^{−j2πk t_i}, k ≠ 0 (ΔJ jump, ΔS slope change at breakpoint t_i) | exact | **Verified here** (V-TW-2, including a hard-synced saw and an asymmetric triangle) | the basis of BLEP and BLAMP corrections (Brandt 2001; Esqueda et al. 2016, cited in M2.3). Higher derivative jumps add terms Δx^{(q)}/(j2πk)^{q+1} (verified for cubic kernels, V-WT-1) |
| REF-OSC-3 | Sampling convention: the M-point DFT of a waveform sampled with the **half-jump value** at a sample exactly on a discontinuity equals the folded series Σ_r a_{k+rM} (saw: (j/M) cot(πk/M); triangle: 4/(M² sin²(πk/M)), k odd); the one-sided value adds exactly the half-jump impulse (ΔJ/2)/M · e^{−j2πk m/M} | exact | **Verified here** (V-TW-3) | fine-grid convergence is O(M⁻²) only when every jump lies on a grid point; off-grid jumps converge as O(M⁻¹) under either convention (measured) |
| REF-OSC-4 | Coherent naive saw, P periods in N samples, gcd(P, N) = 1: X[b] = j cot(π k₀/N), k₀ = b P⁻¹ mod N (every alias included) | exact | **Verified here** (V-TW-4) | the exact truth for heritage trivial-oscillator fixtures (R14); evaluate cot with k₀ reduced to (−N/2, N/2] (near π the unreduced argument loses accuracy: measured 1.2 × 10⁻¹⁰ against 9 × 10⁻¹³) |
| REF-OSC-5 | Band-limited additive synthesis (the ideal of every band-limited oscillator): harmonics strictly below fs/2 with the REF-OSC-1 coefficients | exact ideal | **Proposed** (definition) | a harmonic exactly at fs/2 is degenerate (M2.3 §2.3) and is declared included or excluded; float64 evaluation error bounded by about K ε Σ\|c_k\| |
| REF-OSC-6 | Gibbs overshoot of the ideal band-limited square: tends to (Si(π)/π − ½) = 0.0894899 of the jump | exact limit | **Established** (Hewitt and Hewitt 1979) and **Verified here** (V-TW-5) | a property of the ideal, so a device is compared with the ideal's overshoot at the same harmonic count, never with zero |
| REF-OSC-7 | Jacobi–Anger expansion: e^{jβ sin θ} = Σ_n J_n(β) e^{jnθ} (DLMF 10.12.1 with t = e^{jθ}); for cos(θ_c + φ_c + β sin(θ_m + φ_m)) sideband n has complex amplitude J_n(β) e^{j(φ_c + nφ_m)} at the signed frequency f_c + n f_m | exact | **Established** (DLMF 10.12; Chowning 1973) and **Verified here** (V-FM-1) | sinusoidal carrier and modulator; other operator graphs need their own expansion or a converged reference |
| REF-OSC-8 | J_{−n}(β) = (−1)ⁿ J_n(β); a sideband with f_c + n f_m < 0 **reflects** onto \|f_c + n f_m\| with its complex amplitude **conjugated**; colliding contributions add coherently | exact | **Verified here** (V-FM-2, V-FM-3); the identity is also stated by Fungrim entry 54bce2 | reflection is continuous-time theory, not aliasing (M2.3 R3 D). The general bin rule X[b]/N = Σ_i s_i/2 [f_i ≡ b] + s_i*/2 [−f_i ≡ b] (mod N) covers reflection, DC, Nyquist and folds uniformly |
| REF-OSC-9 | J_n(β) by its power series in exact rational arithmetic with an alternating-tail bound; cross-checked with SciPy; \|J_n(x)\| ≤ (x/2)ⁿ/n! (DLMF 10.14.4, ν ≥ −½, real x) for sideband truncation; J_0² + 2Σ J_k² = 1 | exact | **Established** (DLMF 10.14.4) and **Verified here** (V-FM-4) | rational β; the production Bessel routine is M2.3's (series and backward recurrence, R2); SciPy is a test-only cross-check |
| REF-OSC-10 | Continuous-time feedback FM y = sin(θ + βy), 0 ≤ β < 1: with u = θ + βy, θ = u − β sin u (Kepler's equation), and y(θ) = Σ_{n≥1} (2/(nβ)) J_n(nβ) sin(nθ) | exact (β < 1) | **Verified here** (V-FM-5): against a Newton solution of Kepler's equation; the discrete recursions converge to it at first order | the classical Kepler–Bessel series; a primary source was not re-verified (R22). For β ≥ 1 the continuous problem is not single-valued: only the declared discrete recursion is a reference (converged) |
| REF-OSC-11 | Interpolated table g(φ) = Σ_m T[m mod L] h(φ − m) has harmonics G_p = T̂_{p mod L} H(p/L) for every integer p: in-band droop H(k/L) and images at p = k + rL. Kernels: drop-sample H = sinc(ν) e^{−jπν}; nearest sinc(ν); linear sinc²(ν); Keys (1981) cubic, a = −½, closed form of Park and Schowengerdt (1983); 4-point Lagrange; derivative-jump formula for any piecewise-polynomial kernel | exact (closed-form kernels); converged (windowed sinc, by quadrature) | **Verified here** (V-WT-1, V-WT-2); Keys kernel **Established** (Keys 1981) | constant phase increment; band-limited table (K < L/2). M2.3 owns the kernel-spectrum primitive (PC-7). The jump formula's 1/ν^{q+1} terms cancel at small ν (measured error 9.2 × 10⁻¹² at ν = ±1/64 for the cubic kernels, ≤ 1.1 × 10⁻¹⁶ for \|ν\| ≥ 1); the scripts use quadrature below \|ν\| = 4 (conservative) |
| REF-OSC-12 | End-to-end coherent read-out (P periods in N samples, gcd(P, N) = 1, L \| N): linear X[b] = T̂_{p₀} L² sin²(πp₀/L)/(N sin²(πp₀/N)); drop-sample X[b] = T̂_{p₀} L sin(πp₀/L) e^{−jπp₀/L} cot(πp₀/N) plus the half-jump correction at samples on table boundaries; p₀ = b P⁻¹ mod N | exact | **Verified here** (V-WT-3, V-WT-4) | sums every image and its fold in closed form; the drop-sample formula needs N/L even. Cubic kernels: truncated image sum with an explicit tail bound (converged) |
| REF-OSC-13 | N-bit integer phase accumulator with increment I: realised frequency f_q = I fs/2^N exactly; period 2^N/gcd(I, 2^N) samples; phase (φ₀ + nI) mod 2^N, no drift; rounded increments give \|f_q − f\| ≤ fs/2^{N+1} | exact | **Established** (Tierney, Rader and Gold 1971, the direct digital synthesiser) and **Verified here** (V-ACC-1, V-ACC-2) | the declared arithmetic (bit width, increment rounding rule, wrap) must be known |
| REF-OSC-14 | Floating-point accumulators (φ ← φ + inc; wrap at 1) emulated in IEEE 754 binary32 and binary64, with the realised cycles tracked exactly as rationals | exact given the declared arithmetic | **Verified here** (V-ACC-3): measured, not modelled | assumes round-to-nearest-even addition without extended precision or fused operations (IEEE 754-2019); other arithmetic (fixed-point DSPs) needs its own declared emulation |
| REF-OSC-15 | Designs under test: BLIT (Stilson and Smith 1996), PolyBLEP (Välimäki and Huovilainen 2007), minBLEP (Brandt 2001), DPW (Välimäki, Nam, Smith and Abel 2010) | converged (fixture implementations); ideal from REF-OSC-5 | designs **Established** (cited); their passband behaviour **Proposed** for measurement, never assumed | M2.6 measures droop, phase and Gibbs against the ideal; M2.3 measures their residual aliasing. Fixture implementations are written independently from the papers and checked against the ideal at high oversampling |
| REF-OSC-16 | Frequency CRB: single tone var(ω̂) ≥ 12/(η N(N² − 1)), η = A²/(2σ²) (Rife and Boorstyn 1974; Kay 1993); harmonic model: exact Fisher information JᵀJ/σ² over all 2K + 2 parameters, asymptotically var(ω̂₀) = 24σ²/(N(N² − 1) Σ k² A_k²) | exact (FIM) | **Established** (single tone); harmonic form **Verified here** (V-CRB-1); harmonic-signal CRB context Nehorai and Porat 1986 | white Gaussian noise, above the threshold SNR; coloured noise uses the per-frequency noise level (M2.3 §5.2) |
| REF-OSC-17 | Covariance of a weighted least-squares frequency fit (sandwich) (JᵀWJ)⁻¹(JᵀW²J)(JᵀWJ)⁻¹σ² | asymptotic | **Verified here** (V-CRB-3) | already the M1 reference `reference/analytic.weighted_sine_fit_frequency_std_hz` for one tone; M2.6 extends it to harmonic fits |
| REF-OSC-18 | Unison: superposition of V voices at f0 · 2^{δ_v/1200} with declared amplitudes and phases | exact | **Proposed** (linear superposition) | separation limit R5.11 |
| REF-OSC-19 | Drift: deterministic laws (offset, linear, exponential settling, periodic); random-walk frequency; Allan deviation σ_y(τ) as the drift statistic | exact statistics of declared models | Allan deviation **Established** (Allan 1966); model family **Proposed** | declared models only; an undeclared drift is characterised, never attributed |
| REF-OSC-20 | Linear morph (crossfade with weights a_j) of frames with harmonic tables C_j gives Σ_j a_j C_j | exact | **Proposed** (linearity) | spectral or phase-aligned morph laws need a declared law |
| REF-OSC-21 | Table-lookup noise and table size (context for O5, O13) | context | **Established** (Moore 1977; Dannenberg, record R22) | context only; M2.6 uses REF-OSC-11/12 for predictions |

### R3.1 Consequences used by the algorithms

- **Interpolation images are harmonics.** With a constant increment Δ = L f0/fs table samples per output sample, the
  images of REF-OSC-11 lie on the harmonic grid p f0. They are in band (not aliases) when |p| < L/(2Δ). Example
  (V-WT-3 fixture, L = 64, K = 20, Δ = 0.578): harmonics 44–55 are images inside the band. At Δ = 2.70 none are
  in band and every image folds (M2.3).
- **Droop and first image at k/L = 20/64** (V-WT-1, exact): drop-sample −1.443 dB and image p = k − L at −6.8 dB re
  the source harmonic (plus a half-sample delay, −π k/L rad); linear −2.886 dB and −13.7 dB; Keys cubic −1.225 dB and
  −16.5 dB; 4-point Lagrange −1.462 dB and −19.4 dB.
- **Accumulator resolution** (V-ACC-2, fs = 48 kHz, 12-TET over MIDI 0–127, rounded increments): N = 16:
  Δf = 0.732 Hz, worst error 63.8 cents (20.8 cents over MIDI 21–108); N = 24: 0.244 cents (0.0845); N = 32:
  8.5 × 10⁻⁴ cents (2.5 × 10⁻⁴); N = 48: 1.4 × 10⁻⁸ cents. At 44.1 kHz the figures are of the same order (R21).
- **Float accumulators** (V-ACC-3, exact tracking over 2^20 samples at 48 kHz): a wrapped float32 accumulator has a
  deterministic, pitch-dependent mean frequency error: −1.1 × 10⁻³ cents at MIDI 69, +0.090 cents at MIDI 0,
  +1.11 cents at a 1 Hz LFO, +2.10 cents at 0.1 Hz, +2.24 cents at 0.01 Hz. The float32 increment quantisation alone
  stays below 1 × 10⁻⁴ cents, so accumulation rounding dominates. Float64 stays below 1.2 × 10⁻⁸ cents. An unwrapped
  float32 phase reaches phase errors of +9.7 cycles (MIDI 69) and −52 cycles (MIDI 76) after 21.8 s.

## R4. Fixtures

Every fixture's ground truth is exact or a converged independent reference; production DSP is never its own reference.
Identifiers are planned (OSC-F-xx), not implemented. "Defective" fixtures carry one declared, documented defect.

| Group | Fixture | Ground truth | Purpose |
|---|---|---|---|
| Tuning (correct) | sine and harmonic oscillators, coherent and non-coherent f0, white and coloured noise, SNR grid | exact f0; CRB (REF-OSC-16) | O1 coverage and efficiency |
| Tuning (defective) | detuned by +0.5 cent; increment truncated instead of rounded; wrong sample rate assumed (48 kHz device at 44.1 kHz) | exact | O1 detection |
| Accumulators | integer N = 16, 24, 32; float32 and float64 wrapped; float32 unwrapped; LFO-rate and audio-rate | REF-OSC-13/14 (exact emulation) | O13; `design_quantisation_explained` |
| Harmonic preservation | additive band-limited saw, square, triangle, pulse (D = ¼, 1/10) | REF-OSC-1/5 | O3, O4 |
| Band-limited designs | BLIT, PolyBLEP, minBLEP, DPW at f0 across the band | REF-OSC-5 ideal; REF-OSC-15 | droop, phase, Gibbs (O4) |
| Defective harmonics | one harmonic scaled by −1 dB; one phase rotated by 0.1 rad; polarity of even harmonics flipped; DC offset 10⁻³ | exact | O3 detection, alignment model |
| Wavetables | L = 64, 256, 2048 band-limited tables; drop-sample, linear, Keys, Lagrange-4, windowed-sinc kernels; increments 0.37, 0.578, 1, 2.70, 15.6 | REF-OSC-11/12 | O5 |
| Defective wavetables | table mis-indexed by one sample; neighbour off by one in the interpolation; missing wrap (last sample not joined to the first); wrong declared L; kernel declared linear but drop-sample implemented | exact | O5 conformance |
| Mipmaps | octave mip levels with declared switch pitches; correct switch; late switch; early switch; mis-indexed level; hard switch versus crossfade | per-level tables (exact); switch rule | O6, O11 |
| Frame morph and scan | linear crossfade at constant and swept speed; control-rate stepping (zipper) at 1 kHz; frame step at a non-zero sample | REF-OSC-20; step-plus-ramp (REF-OSC-2) | O7, O10 |
| Hard sync | trivial slave saw at ratios 17/10, 2.5, 3.33; band-limited sync; defective: reset one sample late; reset jitter | REF-OSC-2 (exact); truncated series | O8 |
| FM / PM | sine–sine, β = 1, 2.5, 5, 10, coherent ratios; carriers with reflected sidebands (f_c = 3 f_m, sine carrier); index envelope (linear ramp); PM and FM declared forms | REF-OSC-7/8/9 | O9; reflection is not aliasing |
| Feedback FM | one-sample-delay and two-sample-average recursions, β = 0.3, 0.7, 0.9 | the declared recursion (exact definition, float64); continuous limit REF-OSC-10 | O9 implementation conformance and design character |
| Discontinuities | amplitude step; slope change; phase jump Δφ = 0.05–1 rad at declared and undeclared times; parameter change with smoothing (no step) | step-plus-ramp, gated-sinusoid templates (exact) | O10 detection and location |
| Unison | V = 2, 3, 7 voices, detune 1–50 cents, random and reset start phases | REF-OSC-18 | O12, resolvability |
| Drift | declared linear drift, exponential settling (τ = 1 s), sinusoidal (0.2 Hz), random-walk frequency of declared diffusion | REF-OSC-19 | O13 drift and model adequacy |
| Numerical | float32 and float64 builds of one oscillator; long run (10 min at 48 kHz); a decaying state that enters the subnormal range | exact emulation | O13 |
| Negative controls | stationary oscillators with no events (trivial, band-limited, wavetable, FM, unison); white and coloured noise only; a correct oscillator through a linear filter with ripple; leakage only (non-coherent f0) | no defect, no event, no drift may be reported | false-positive rates |
| Heritage and character | trivial 8-bit-era oscillators: naive saw and pulse with 8-bit output quantisation, integer 16-bit accumulators, 32-sample 4-bit tables with drop-sample read-out; deliberately detuned and drifting analogue models with declared drift and detune parameters; one capture evaluated under P1 and P2 | REF-OSC-4 (folded trivial series), REF-OSC-13, the declared models | R14: identical characterisation, profile-dependent verdict |

Product links (planning only; from M2.3 R17 and the owner's descriptions; no product repository is read): HELIX and
MUTATOR (wavetable morphing, FM/PM, hybrid oscillators), CRAFTY (wavetable behaviour, interpolation), Paula's Revenge
(built-in and acid oscillators; heritage engines under P2/P3 only).

## R5. Numerical algorithms

### R5.1 Frequency and tuning with CRB-referenced confidence (O1; extends M1)

1. **Model.** y[n] = c₀ + Σ_{k∈𝒦} Re{c_k e^{j2πk f n/fs}} + e[n], 𝒦 the declared or inferred harmonic orders below fs/2,
   folded lines (M2.3) excluded from 𝒦.
2. **Estimator.** The M1 variable-projection fit (`frequency.refine_frequency`, `fit_at_frequency`, with the
   fundamental from `fundamental.infer_fundamental` when the strongest line is not order 1, LIM-04). M2.6 adds no
   second estimator. The weighting is a configuration choice (Q2).
3. **Uncertainty.** σ_f from the covariance of the estimator actually used: the Fisher information for an unweighted
   fit, the sandwich form (REF-OSC-17) for a weighted fit, with σ̂ from the residual on N − p degrees of freedom, or
   the per-frequency noise level from a noise reference (C6). The CRB is reported beside it as an efficiency ratio,
   never used as the interval when the estimator is not efficient. Verified here (V-CRB-2, V-CRB-3): the unweighted
   harmonic fit attains the exact CRB (variance ratio 0.97 and 1.06, 95 % intervals containing 1); the Hann-weighted
   fit has 2.3–2.6 times the CRB variance and matches the sandwich prediction. An interval built from the CRB around a
   Hann-weighted estimate would cover about 78–80 % instead of 95 % (derived from the measured ratios).
4. **Cents.** The interval endpoints are transformed exactly: [1200 log₂(f_lo/f_ref), 1200 log₂(f_hi/f_ref)]. The
   delta-method σ_c = (1200/ln 2) σ_f/f is reported as asymptotic (C8).
5. **Design quantisation.** With a declared integer accumulator, also f_q = I fs/2^N (exact, REF-OSC-13). Status
   `design_quantisation_explained` when f_q lies inside the interval and f_intended does not.
6. **Validity.** Threshold regime: if the fundamental's per-bin SNR is below the M2.3 detection threshold, the result
   carries `threshold_regime` and no interval (outliers are not modelled). A clock offset ε between device and capture
   shifts every result by 1200 log₂(1 + ε) cents (0.0017 cents per ppm); it is reported as a declared, separate
   uncertainty, never folded into the statistical interval.

### R5.2 Phase accuracy and phase reset (O2)

- **Alignment model** (Proposed; PC-1). ĉ_k ≈ g e^{−j2πk f0 τ} c_k^ref with real gain g and delay τ (meaningful modulo
  one period), fitted by weighted least squares over harmonics, starting from k = 1 to avoid phase-unwrapping
  ambiguity. The **shape phase** ψ_k = arg c_k − k arg c_1 (mod 2π) is invariant to time shifts and is the quantity
  compared with the ideal. Phase errors carry intervals from the line covariance (delta method at high SNR; Rice
  inversion at low SNR, M2.3 §5.3). Phases are `null` where C3 says they are not meaningful.
- **Reset.** At a declared reset sample n_r, a fit over whole periods after n_r gives the initial phase of every
  harmonic. The pattern over k separates three cases: reset to a wrong phase (an offset common to all shape phases);
  reset at a wrong time (a delay linear in k, estimated as τ̂_r with sub-sample resolution); no reset (initial phases
  uniformly distributed over repeated triggers, Rayleigh test of uniformity).

### R5.3 Harmonic amplitude and phase preservation; band-limitation metrics (O3, O4)

Line estimates come from the M2.3 estimator on an M2.3 coherent frequency plan; predicted folds are excluded or marked.
For each in-band harmonic: magnitude error 20 log₁₀|ĉ_k/(g c_k^ref)|, shape-phase error, error-vector ratio
|ĉ_k − aligned c_k^ref|/|c_k^ref|. Aggregates: the harmonic error ratio Σ|ĉ_k − aligned c_k^ref|²/Σ|c_k^ref|² in dB;
the droop profile (magnitude error against k f0/fs, reported raw plus a low-order fit in (f/fs)², Proposed); the
highest harmonic within a declared droop; **missing harmonics** (ideal harmonics below the M2.3 detection threshold);
**unexpected harmonics** (harmonic-grid lines absent from the ideal but detected, for example interpolation images or
even harmonics of a square); DC offset. **Gibbs:** the peak overshoot of the synchronously averaged, aligned period
against the ideal band-limited waveform's overshoot at the same harmonic count (REF-OSC-6). The averaging reduces
noise by √P over P periods.

### R5.4 Wavetable interpolation error (O5)

With the table declared (file or harmonic list), two comparisons are made:
1. against the **ideal** (T̂_k for |k| ≤ K, zero elsewhere): the interpolation error, as droop and phase per harmonic,
   in-band images per order r, and time-domain error RMS and peak;
2. against the **kernel prediction** G_p = T̂_{p mod L} H(p/L): implementation conformance (mis-indexing, wrong kernel,
   missing wrap).

The time-domain RMS error and the spectral prediction agree by Parseval (V-WT-4, relative difference ≤ 6 × 10⁻¹⁵),
so either may be reported. A drop-sample read-out at an exact integer phase takes the value after the table boundary;
the reference adds the half-jump correction explicitly (V-WT-3). Kernel identification (fitting measured H(p/L)
samples to candidate kernels, model selection by residual) is Proposed.

### R5.5 Mipmap and table transitions (O6)

A stepped pitch sweep (one coherent plan per note) gives, per note, the number of detected harmonics, the highest
harmonic frequency as a fraction of fs/2, and the harmonic error ratio. Switch pitches are where these jump. They are
compared with the declared switch rule. A glide across a switch point is analysed by R5.6 (discontinuity at the
switch) and R5.8 (crossfade weights between the two levels). Defects reported: late switch (pitch reported here; the
aliasing it causes is M2.3), early switch (missing harmonics), wrong level, click at the switch.

### R5.6 Time-localised discontinuity detection (O10)

1. **Residual.** r[n] = y[n] − ŷ[n], with ŷ the steady-state model fitted per segment (or the aligned declared
   reference). The noise level comes from a noise reference or a robust scale (C6).
2. **Templates** (Proposed). The band-limited step s_J (½ + Si(π(n − t₀))/π for an ideal fs/2 band limit, or the
   declared reconstruction), the band-limited ramp s_S (its integral), and for phase jumps the gated pair
   (cos, sin)(2πf n/fs)·u(n − t₀), all at sub-sample t₀ on a declared grid.
3. **Statistic.** For each candidate t₀, the generalised likelihood ratio with a two-column design, which is χ²₂
   under H0 for known σ and white noise. The maximum over the scan is thresholded with a union bound over the
   independent positions (conservative). The false-alarm rate is calibrated by simulation (R6, ST-5).
4. **Estimates.** ΔĴ, ΔŜ (or Δφ̂ = atan2 of the gated-pair coefficients) with covariance from the linear fit at t̂₀;
   t̂₀ with its Fisher-information standard deviation.
5. **Classification.** An event within tolerance of a declared parameter-change time gets
   `discontinuity_at_declared_event`, with its size; whether that size is acceptable is a profile decision. Any other
   event is a `black_box_anomaly` (the M2.3 §7 level), with no cause claimed. Model mismatch in ŷ can create or mask
   events, so a stationarity check of the residual precedes detection (`NON_STATIONARY`).

### R5.7 Drift over long captures (O13)

Segment the capture into S segments of whole periods. In each segment, take the fundamental's complex amplitude at a
common nominal f_nom, unwrap its phase across segments (valid only while the phase change between segments stays below
¼ cycle relative to f_nom, which is checked), and give the phase-deviation track φ(t). It is far more precise for slow
drift than independent per-segment frequencies. Fit the declared drift models (offset, linear, exponential settling,
periodic) by weighted least squares, with a χ² goodness of fit against the per-segment variances; overdispersion gives
`drift_model_inadequate`. Report the Allan deviation σ_y(τ) of the fractional frequency for τ = 2^m segment lengths,
against the white-phase τ⁻¹ slope implied by the estimator noise alone (Allan 1966). Declared accumulator arithmetic is
emulated (REF-OSC-14), and its predicted offset (for example +2.10 cents for a float32 0.1 Hz LFO) is compared with the
measurement.

### R5.8 Morph and scan trajectories (O7)

Per analysis window w (whole periods), estimate ĉ(w). For declared frames C_j and a linear morph, fit
ĉ(w) ≈ g(w) Σ_j a_j(w) C_j by least squares, constrained (non-negative, summing to one) when the morph law says so,
with covariance. Report the trajectory error â(w) − a_declared(t_w): RMS, maximum, lag (control latency, by
cross-correlation) and monotonicity. Control-rate stepping appears as lines at k f0 ± m f_ctrl, detected with the M2.3
estimator. A nonlinear morph law needs a declared law ĉ = M(C, m); the morph position m̂(w) is then fitted by a 1-D
search. If the declared weights change by more than a configured fraction within one window, the result is
`time_variance_exceeds_frame` (M2.3 status).

### R5.9 Hard sync (O8)

The reference is the piecewise-linear closed form (REF-OSC-2). The band-limited ideal is that series truncated below
fs/2 (Proposed). Reset instants are detected per master period with R5.6. They give the timing error against i/f_m
(plus a declared latency), the jitter, and the jump size against the predicted ΔJ. The harmonic table on the master's
harmonics is compared with the reference by R5.3.

### R5.10 FM and PM (O9)

Sideband complex amplitudes are estimated at |f_c + n f_m|, with reflection by conjugation (REF-OSC-8) and folds
marked from M2.3. (β, g, φ_c, φ_m), and f_c and f_m if not declared, are fitted by nonlinear weighted least squares to
the Jacobi–Anger model with the bin rule, giving β̂ with an interval from the Fisher information. A profile-likelihood
scan over β detects multimodality: index values with similar |J_n| patterns, near zeros of J_n, give `index_ambiguous`.
Per-sideband errors are reported in dB, with the sign pattern (−1)ⁿ. The ratio comes from the declared rational plan
or from line-frequency estimates. An index envelope is a β̂(t) trajectory (R5.8 machinery).

**Feedback FM** is compared with two references, reported separately:
- **the declared discrete recursion** (one-sample delay, two-sample average or other), computed independently in
  float64: the implementation error;
- **the continuous limit** (REF-OSC-10, β < 1): design character, never an M2.6 defect by itself. Measured here at
  64 samples per period: maximum harmonic error 1.7 × 10⁻² (β = 0.3) to 1.3 × 10⁻¹ (β = 0.9), halving with each doubling
  of the oversampling (first order, V-FM-5).

### R5.11 Unison and detune (O12)

Voices at harmonic k are separated by k f0 (2^{Δδ/1200} − 1). They are resolvable when that separation is at least the
configured Δ bins (M2.3 §4.2), so the capture length follows from the smallest declared detune; higher harmonics
separate further but meet folds and collisions sooner. Per-voice frequencies come from a joint multi-line fit, with
intervals from the joint covariance; |ρ| > the configured limit gives `voices_not_resolvable` (M2.3 §5.3 rule). Report
the detune in cents with intervals, spread symmetry, amplitude balance, and start-phase statistics over repeated
note-ons (Rayleigh uniformity test, against the declared random or reset behaviour). A joint estimator for unknown
close frequencies is an extension of the M2.3 line estimator (dependency, R15).

### R5.12 Pitch-dependent artifacts (O11)

On a declared note grid with one coherent plan per note (M2.3 §4.2 chooses N per f0), compute the O1–O6 metrics. The
result is curves against f0. Jumps at declared switch points are expected; undeclared jumps and trends are reported.
No smoothing across switch points.

### R5.13 Numerical stability (O13)

(a) The REF-OSC-13/14 emulation of the declared arithmetic predicts f_q, the period and the drift; R5.1 and R5.7 then
measure them. (b) With float32 and float64 builds of one device, the difference signal is characterised by RMS, peak
and growth over time (linear phase growth means a frequency offset). (c) Long runs (declared duration) use R5.7.
(d) Subnormals: count nonzero captured or exposed values below the smallest normal (2⁻¹²⁶ in binary32, 2⁻¹⁰²² in
binary64); status `subnormal_values_present`. These are characterisations only: no performance statement is made.

## R6. Statistical validity criteria (pre-registered before calibration)

- **Roots.** New calibration and held-out roots, derived from the freeze commit as in M2.2 cycle 3. Refused roots: the
  spent M2.2 roots (2026120101, 2026120199, 2026120201, 8621589100574668733, 202612039001, 6811335227627918038), every
  M2.3 root, and the research root of this cycle, 8688658170942165211 (`frequency_crb.py`, exploratory).
- **Workflow.** As in M2.2 cycle 3: capture generation separated from analysis; archives with per-array SHA-256; the
  stimulus stored; per-family worker processes with one BLAS thread each; deterministic seed spawning per capture; the
  held-out population run once and never reused for tuning (directive §6).
- **Criteria** (thresholds Proposed; sample sizes from the stated power):

| ID | Criterion | Rule |
|---|---|---|
| ST-1 | Tuning interval coverage per family (single tone, harmonic; weighted and unweighted; white and coloured noise) | Clopper–Pearson 95 % interval of the coverage contains 0.95; n ≥ 1000 per family (half-width about ±1.4 %) |
| ST-2 | Estimator variance against its predicted covariance | the χ² 95 % interval of the ratio contains 1 (n = 1000 gives [0.914, 1.090]) |
| ST-3 | Bias | \|mean error\| below z·σ/√n with the union bound over families |
| ST-4 | Harmonic magnitude and shape-phase interval coverage | as ST-1 per harmonic class |
| ST-5 | Discontinuity false alarms in event-free controls | one-sided Clopper–Pearson upper bound < 1 % per control family (zero events need n ≥ 299) |
| ST-6 | Discontinuity detection power | Pd at each pre-registered ΔJ/σ inside the binomial interval around the non-central χ²₂ prediction |
| ST-7 | Drift: false drift claims in stationary controls; drift-slope interval coverage | CP upper < 1 %; coverage as ST-1 |
| ST-8 | FM index interval coverage; `index_ambiguous` rate on a pre-registered β grid | coverage as ST-1; ambiguity rate reported, not thresholded |
| ST-9 | Unison voice-frequency coverage; resolvability classification below and above the separation limit | coverage as ST-1; misclassification CP upper < 1 % |
| ST-10 | Morph-trajectory interval coverage | as ST-1 |
| ST-11 | Cross-platform | 0 outcome differences on one identical archive analysed on three platforms |

The research Monte Carlo of this cycle (300 trials per family) supports the design of ST-1 to ST-3. It is not
acceptance evidence.

## R7. Error codes and statuses (proposed; stable literal strings)

No proposed code collides with `src/dsp_lab/errors.py`, with M2.3 R7 (`ALIAS_PLAN_INFEASIBLE`,
`ALIAS_REFERENCE_NOT_CONVERGED`, `ALIAS_RESOLUTION_INSUFFICIENT`, `PROFILE_UNDEFINED`), or with the gate rules
(`PURSUIT_LIMIT`, `ANALYSIS_UNTRUSTED`, `OUTSIDE_VALIDATED_BANDWIDTH`, `RESTRICTED_SENSITIVITY`,
`AMBIGUOUS_OR_UNTRUSTED_ARRIVALS`, `PRE_MAIN_TRUSTED_ARRIVAL`, `ILL_CONDITIONED_PAIR`).

**Exceptions** (the measurement cannot be made):
- `OSC_MODEL_UNDECLARED`: a comparison against an ideal, a kernel prediction, an FM model, a drift model or a morph
  law was requested without the declared model. Characterisation-only results remain available.
- `OSC_MODEL_INCONSISTENT`: the declared model contradicts itself (for example accumulator width and increment,
  table harmonics K ≥ L/2, or an FM ratio inconsistent with the declared frequencies).
- `OSC_EVENT_TIMES_INVALID`: declared event times outside the capture or inside the settling interval.
- `OSC_REFERENCE_NOT_CONVERGED` and `OSC_RESOLUTION_INSUFFICIENT`: interim names. PC-5 proposes shared codes
  `REFERENCE_NOT_CONVERGED` and `RESOLUTION_INSUFFICIENT` in place of milestone-prefixed duplicates.

Reused: `NON_FINITE`, `TOO_SHORT`, `BAD_ARGUMENT`, `NO_FUNDAMENTAL`, `AMBIGUOUS_FUNDAMENTAL`, `HINT_INCONSISTENT`,
`REFINEMENT_FAILED`, `RANK_DEFICIENT`, `ILL_CONDITIONED`, `INSUFFICIENT_OBSERVATIONS`, `NON_STATIONARY`,
`CONFIG_INVALID`, `PROFILE_UNDEFINED` (M2.3).

**Statuses** (the measurement is made; content carries a status):
- New: `threshold_regime`, `design_quantisation_explained`, `phase_not_meaningful`, `harmonic_missing`,
  `harmonic_unexpected`, `image_in_band`, `discontinuity_at_declared_event`, `voices_not_resolvable`,
  `index_ambiguous`, `drift_model_inadequate`, `subnormal_values_present`.
- Reused from M2.3: `collision_unresolved`, `below_noise_floor`, `time_variance_exceeds_frame`, `reference_limited`,
  `black_box_anomaly`.

**Precedence:** input validity > configuration > declared model > plan (M2.3) > reference > resolution > statistics.

## R8. Configuration keys (proposed for a later candidate version)

The candidate is the next major version after the then-current candidate (M2.3 proposes 8.0.0; no number is fixed
here). Every earlier version stays byte-identical; the candidate is not the default and needs owner approval (C11).

- **`measurement_validity.oscillator`:**
  - `tuning_confidence_level`
  - `min_fundamental_snr_db` (threshold-regime guard)
  - `min_harmonic_snr_db_for_phase`
  - `discontinuity_false_alarm_probability`
  - `discontinuity_min_separation_samples`
  - `drift_min_segments`
  - `drift_max_phase_step_cycles` (unwrapping guard, ¼)
  - `morph_max_weight_change_per_window`
  - `unison_min_separation_bins`
  - `fm_index_profile_likelihood_margin`
  - `reference_margin_db` and `reference_tolerance_ratio`: the same values as the aliasing block (20 dB, 10×; C10).
    Whether the key is shared or duplicated is open (Q4).
- **`method_defaults.oscillator`:**
  - `weighting` (Q2)
  - `settle_samples`
  - `max_harmonic_order`
  - `analysis_periods`
  - `drift_segment_periods`
  - `discontinuity_templates` (step, ramp, phase)
  - `discontinuity_subsample_grid`
  - `pitch_grid_midi`
  - `accumulator_emulation`
  - `feedback_fm_reference_oversampling_start` (64) and `_max`
- **`product_acceptance.profiles`:** oscillator criteria per P1–P4 as owner-approvable placeholders (no values
  proposed), read only by the evaluation layer.

## R9. Test architecture

| Layer | Content |
|---|---|
| `tests/analytic` | Every "Verified here" claim as a test at its demonstrated precision: accumulator exactness (V-ACC-1/2), step-plus-ramp against quadrature (V-TW-2), the sampling convention (V-TW-3/4), kernel spectra and end-to-end read-out (V-WT-1…4), Jacobi–Anger with reflection (V-FM-1…3), Bessel series (V-FM-4), the Kepler–Bessel series (V-FM-5). SciPy and DLMF only as test-side cross-checks |
| `tests/negative` | Defective fixtures (R4); mutation counterexamples (R10); contract-level tests where classification cannot expose a mutation |
| `tests/integration` | Lab cases end to end; profile layer (identical values, profile-dependent verdicts); gate conditions; identical-input cross-platform comparison |
| Independence | Import-graph tests: `reference` uses NumPy and the standard library only; `analysis` does not import `reference`; mock oscillators do not call reference formulas |
| Statistics | `scripts/m2_6/`: generate once, analyse on three platforms, per R6 |

## R10. Mutation strategy

Each mutation needs a targeted deterministic counterexample, or a contract-level test with an independent expected
value and a material violation. An unexposed mutation is reported, never claimed as exposed. Where this cycle already
measured the counterexample, the size is given (absolute DFT error, normalised as in the script).

| ID | Mutation | Counterexample (this cycle where measured) |
|---|---|---|
| MU-1 | J_{−n} = +J_n (sign omitted) | V-FM-2: error 0.29–0.59 against ≤ 3 × 10⁻¹⁶ |
| MU-2 | reflection below 0 Hz without conjugation | V-FM-3, sine carrier: 0.39 (invisible with zero phases: the fixture needs a sine-phase carrier) |
| MU-3 | power sum instead of coherent sum at collisions | V-FM-3: 0.26 |
| MU-4 | kernel response omitted (ideal read-out assumed) | V-WT-3: 13–99 in \|X\| units against ≤ 1.6 × 10⁻¹² |
| MU-5 | droop applied, images omitted | V-WT-3: 13–39 |
| MU-6 | one-sided value at an on-grid jump in a reference | V-TW-3: convergence order 1 instead of 2; exact half-jump impulse |
| MU-7 | CRB used as the interval for a Hann-weighted estimate | V-CRB-3: about 78–80 % coverage expected (derived) |
| MU-8 | wrong cents conversion (log₁₀ or wrong factor) | contract test against `reference/analytic.cents` |
| MU-9 | alignment delay not removed (phase errors linear in k) | delayed copy of a correct oscillator |
| MU-10 | absolute phase compared instead of shape phase | time-shifted correct oscillator |
| MU-11 | accumulator emulated in float64 when float32 is declared | V-ACC-3: misses +2.10 cents at a 0.1 Hz LFO |
| MU-12 | increment truncated instead of rounded | integer accumulator fixtures: bias up to fs/2^N |
| MU-13 | declared event times ignored (expected and unexpected classes swapped) | discontinuity fixtures |
| MU-14 | phase unwrapped across segments with more than ½ cycle of change | drift fixture with segment length too long |
| MU-15 | morph lag ignored or constraints dropped | swept morph with control latency |
| MU-16 | unison resolvability check disabled | two voices 1 cent apart in a short capture |
| MU-17 | FM index fit without the ambiguity scan | β near a zero of J_0 |
| MU-18 | profile changes a measured value | dual-profile capture (R14) |
| MU-19 | folded lines (M2.3 predictions) included in the harmonic table | trivial saw near fs/2 |
| MU-20 | feedback FM compared with the continuous limit as if it were the declared recursion | V-FM-5: 1.7 × 10⁻²–1.3 × 10⁻¹ design difference reported as a defect |
| MU-21 | evaluating cot or sin² near π without argument reduction in a reference | V-TW-4: 1.2 × 10⁻¹⁰ instead of 9 × 10⁻¹³ |

## R11. Reporting fields

Per condition: declared model and its source; intended and (if declared) quantised frequency as exact rationals;
measured frequency with interval, estimator, weighting, efficiency ratio and cents; harmonic table (complex amplitudes,
intervals, shape phases, errors, statuses); alignment g and τ; droop profile and band-limitation metrics; images in
band; events (time, type, size, interval, class); drift fit and Allan deviation; morph or index trajectories with
errors; unison voices; arithmetic emulation results; noise and leakage floors; reference convergence records;
validity and trust; then, in a separate evaluation block, profile, finding class and verdict (R14).

## R12. Computational complexity

| Step | Cost | Measured here (single thread, this container) |
|---|---|---|
| Harmonic NLS frequency fit | O(E N p²) for E objective evaluations, p = 2K + 1 (QR per evaluation) | 1200 fits (N = 4096, K ≤ 8, about 45 evaluations each) plus three Fisher matrices each: 33 s in total |
| Coherent line estimates | O(N log N) | — |
| Discontinuity scan | O(G N log N) for G sub-sample offsets (FFT correlation) | — |
| Drift | S × (one fit) | — |
| Morph trajectory | O(W (N_w log N_w + K J²)) | — |
| Accumulator emulation | O(n), sequential per oscillator, vectorised across oscillators | 2^20 steps × 12 oscillators × 3 formats, with the integer checks: about 4 s |
| Exact-rational Bessel series | O(terms) with growing integers | all β ≤ 20, n ≤ 45, plus 7 FM cases and feedback-FM recursions: about 2 s |
| Kernel image sums | closed form O(N) (drop-sample, linear); truncated O(N S) (cubic) | read-out and all checks: 19 s |

## R13. Cross-platform validation

As M2.3 R12 (archive with per-array SHA-256; analysis on macOS ARM64, Windows x64 and Linux x64; stimuli stored, so
LIM-94 does not apply). Exact rationals (frequency plans, accumulator periods, Bessel series) are identical on every
platform by construction. The float32/float64 accumulator emulations should be bit-identical: IEEE 754 addition is
correctly rounded and NumPy element-wise addition uses no extended precision or contraction. This is **to be
verified** by comparing emulation digests on the three platforms (Proposed test), not assumed. Transcendental results
(sin, exp) may differ by rounding across platforms (LIM-94, LIM-98), so reference arrays that use them are archived
with digests.

## R14. Heritage profile application

The Heritage DSP Protection Policy and M2.3 R13 apply unchanged. Profiles P1–P4 are proposed, not approved.

| Capability | Characterisation (identical under every profile) | Evaluation differs |
|---|---|---|
| Trivial oscillators (8-bit era) | spectrum against the band-limited ideal **and** against the folded trivial series (REF-OSC-4) | P1: deviation from the band-limited ideal is evaluated. P2: conformance to the trivial model; aliasing and missing band-limiting are characteristics |
| Integer accumulators of documented width | f_q, tuning error, `design_quantisation_explained` | P2/P3: intentional when documented. P1: evaluated against tuning tolerances |
| Small tables, drop-sample read-out, quantised samples | droop, images, quantisation lines | P2/P3: characteristics. P1: evaluated |
| Detuned or drifting analogue models | measured drift and detune against the declared model's parameters | P4 (or P3): conformance to the declared model. Finding class "unverified emulation characteristic" unless historical evidence exists. P1: not applicable unless declared |
| Feedback FM | implementation error (declared recursion) and design difference (continuous limit), reported separately | the design difference is never a defect by itself |

- **No automatic fix recommendations.** M2.6 reports never recommend band-limiting, a better interpolator, wider
  accumulators or float64 arithmetic for an engine under P2 or P3. Such options appear only as "optional
  improvement", flagged as protected changes that need justification and owner approval.
- **Dual-profile fixture.** One capture of a trivial saw evaluated under P1 and P2 gives identical characterisation
  records and different verdicts (MU-18).

## R15. Dependencies and critical path

| Needs | For | Status |
|---|---|---|
| M2.3 fold calculator and frequency plans | O3–O5, O8, O9, O11 (excluding folded lines, collision flags, coherent plans) | specified (M2.3 R2), not implemented |
| M2.3 line estimator with covariance, detection statistics | O2–O5, O9, O12 | specified, not implemented |
| M2.3 reference module (Fourier tables, Bessel J_n, kernel spectra) | ideal tables, sideband and kernel references | specified, not implemented |
| M2.3 classification levels and profile layer | black-box anomalies, evaluation | specified |
| M2.3 line-estimator extension for close unknown frequencies | O12 | **new requirement** on M2.3 (Q-list) |
| M2.4 resampler characterisation | sample-playback oscillators; oversampled oscillators' decimation filters | M2.4 research in progress (Workstream C) |
| Workstream F | convergence-record format, seed registry, archive tooling | in progress |
| M1 `frequency`, `fundamental`, `spectrum` | O1 and everything else | implemented, accepted |

**Independent now** (research and reference preparation, no production code): exact accumulator arithmetic and float
emulation; step-plus-ramp and Kepler–Bessel references; CRB and estimator-covariance interval design (O1 can be built
on the M1 estimator without M2.3); discontinuity GLRT statistics on synthetic residuals; drift-model fitting and Allan
deviation; morph-trajectory estimation; unison resolvability analysis; fixture definitions.

**Critical path:** M2.3 implementation steps 1–2 (reference module, line estimator) → M2.6 O3–O5, O9, O12. O1, O13
and the event detector depend only on M1 and could be implemented first once M2.6 is authorised.

## R16. Implementation sequence (each step a reviewable checkpoint, after authorisation)

1. `reference/oscillator.py` (accumulator arithmetic, feedback-FM limit, piecewise-linear series if not in M2.3), with
   analytic tests converted from the research scripts.
2. `signals/oscillators.py`: correct, defective and heritage mock oscillators.
3. O1 tuning with intervals on the M1 estimator.
4. O13 arithmetic emulation and drift.
5. O10 discontinuity detector; O8 hard sync.
6. O3 and O4 harmonic tables (needs the M2.3 line estimator and folds).
7. O5 and O6 wavetables and mipmaps.
8. O9 FM and PM (with M2.3 D).
9. O7 morph and scan; O12 unison; O11 pitch sweeps; O2 phase reset.
10. Profile layer integration and finding classes.
11. Mutation suite.
12. Configuration candidate.
13. Pre-registration, calibration, freeze, held-out run, cross-platform run.
14. Completion report and independent review.

## R17. Proposed acceptance criteria (to be pre-registered before calibration)

1. Every "Verified here" reference reproduced as an analytic test at its demonstrated precision (R21).
2. Every exact-truth fixture measured within its interval with the correct statuses. Defective fixtures detected with
   the correct status and location.
3. Negative controls: one-sided CP upper bound of trusted false defect, event or drift claims < 1 % per family.
   Intended characteristics (folded trivial series under P2, design quantisation, reflection, in-band images explained
   by the declared kernel) are never reported as unexplained.
4. ST-1 to ST-10 pass on the held-out set.
5. Converged references meet the C10 margins, with convergence records.
6. Profile separation: identical characterisation under P1–P4; verdicts follow only the profile.
7. Every R10 mutation exposed, or justified at contract level.
8. Cross-platform: 0 outcome differences on identical archived inputs; emulation digests identical.
9. M1–M2.3 results and the default configuration unchanged; runtime within the provisional budgets.

## R18. Expected limitations

- Intervals are statistical only (no uncertainty budget until M2.10). The device–capture clock offset is not
  measured, so tuning is relative to the capture clock (0.0017 cents per ppm).
- O1–O5 assume a periodic steady state. Inharmonic or chaotic oscillators (feedback FM with β ≥ 1, noise sources) are
  characterised at the black-box level only.
- The event detector needs a model of the steady signal. Strongly time-varying content can mask or create events.
- Morph and wavetable conformance need declared frames, tables, kernels and laws. Without them only black-box
  trajectories are reported.
- Unison resolution is limited by capture length. Fast detune modulation is not resolvable.
- Float emulation assumes IEEE 754 binary32/binary64 round-to-nearest without extended precision or fused operations.
  Other arithmetic needs its own declared emulation.
- No perceptual claims (audibility of clicks, detune or droop).
- Research evidence in this cycle is limited:
  - the CRB Monte Carlo used 300 trials per family (about ±15 % resolution on variance ratios), so it is not
    acceptance evidence;
  - the Kepler–Bessel series and the Park–Schowengerdt Keys formula were verified numerically, but their primary
    sources were not read.

## R19. Proposed contract changes (for coordinated review; `docs/MATHEMATICAL_CONTRACTS.md` not edited)

| ID | Contract | Proposal | Evidence |
|---|---|---|---|
| PC-1 | C3 | Define the **shape phase** ψ_k = arg c_k − k arg c_1 (mod 2π) and the **alignment model** ĉ_k ≈ g e^{−j2πk f0 τ} c_k^ref (g, τ reported) as shared definitions for any comparison of a harmonic table with a reference | needed by O2–O5, O8 and by M2.4/M2.5 harmonic comparisons |
| PC-2 | new C14 | **Discontinuity sampling convention:** a reference sample exactly on a discontinuity takes the half-jump value. A device's own convention (for example a drop-sample read-out taking the value after a table boundary) is a declared device property, modelled explicitly in the reference | V-TW-3 (order 2 against 1), V-WT-3 (half-jump correction) |
| PC-3 | C2 | Frequency plans carry both the intended frequency and the device-realised rational frequency (for example I fs/2^N); coherent selection uses the realised one | V-ACC-1/2 |
| PC-4 | C8, C12 | Cents intervals by exact endpoint transformation; the delta-method σ_c = (1200/ln 2) σ_f/f labelled asymptotic; field suffix `_cents` | R5.1 |
| PC-5 | C9 | Shared codes `REFERENCE_NOT_CONVERGED` and `RESOLUTION_INSUFFICIENT` instead of milestone-prefixed duplicates (`ALIAS_…`, `OSC_…`) | R7 |
| PC-6 | C8 | An interval uses the covariance of the estimator actually used (the sandwich form for weighted fits), not the CRB. The CRB is reported as an efficiency ratio | V-CRB-2/3 |
| PC-7 | C13 | Interpolation-kernel spectra stay one shared primitive (M2.3 reference module), used by M2.4 and M2.6. Numerical rule: derivative-jump formula only away from ν = 0 (\|ν\| ≥ 1 sufficed here; 4 is used), quadrature or a series below | V-WT-1 (cancellation 9.2 × 10⁻¹² at ν = ±1/64; ≤ 1.1 × 10⁻¹⁶ for \|ν\| ≥ 1) |
| PC-8 | C3 | Record the DFT-bin identity for real components, X[b]/N = Σ_i s_i/2 [f_i ≡ b] + s_i*/2 [−f_i ≡ b] (mod N), as the single rule for reflection at 0 Hz, DC, Nyquist and folding (equivalent to M2.3 §3.1) | V-FM-1…3 |
| PC-9 | C10 | Trigonometric references with arguments near π (cot, sin²) reduce the argument exactly in integers first | MU-21, V-TW-4 |

## R20. Open questions

| ID | Question | For |
|---|---|---|
| Q1 | Which oscillator models (accumulator formats, table sizes, kernels, mipmap rules, FM graphs, drift models) can the owner declare for HELIX, MUTATOR, CRAFTY and Paula? Planning only; no product code is read | owner |
| Q2 | Default tuning weighting: unweighted (efficient, CRB-attaining, sensitive to interferers through rectangular leakage) or Hann (robust; 2.3–2.6× the variance) with sandwich intervals | owner, reviewer |
| Q3 | Ownership of kernel spectra between M2.3 and M2.4 (PC-7) | integration authority |
| Q4 | Shared or milestone-prefixed codes and configuration keys (PC-5, R8) | integration authority |
| Q5 | Operator and amplitude envelopes: M2.6 (as oscillator parameters) or M2.8 (envelope timing) | owner |
| Q6 | Denormals: M2.6 characterisation only, with recovery in M2.11; agreed? | owner |
| Q7 | Should the generic piecewise-linear (step-plus-ramp) series live in M2.3's Fourier tables (shared) or in `reference/oscillator.py`? | integration authority |
| Q8 | Feedback FM: confirm both references (declared recursion for conformance, continuous limit for design character) | reviewer |
| Q9 | Pitch-grid and capture-duration defaults (cost against coverage) | owner |
| Q10 | Require a shared clock (digital loop) for tuning claims below a declared cents level? | owner |
| Q11 | The joint estimator for close unknown frequencies (O12) as an M2.3 line-estimator extension | integration authority |

## R21. Verification record (this cycle)

Platform: Linux x86-64, CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, `OMP_NUM_THREADS=1`, worktree base `4d9e57a`.
Command form: `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/<script>.py`. Each result
file records its script's SHA-256, the shared-helper SHA-256, versions and wall time. The results were produced in
the worktree before the commit that adds them (provenance: `git_head` 4d9e57a, `worktree_clean` false); they are bound
to the committed scripts by those digests, and all five scripts are deterministic (fixed seeds, exact arithmetic), so a
rerun reproduces them. No script imports `dsp_lab`.
DFTs are direct sums with exact integer reduction of k·n mod N.

| Claim | Script → result | Result |
|---|---|---|
| V-FM-1 Jacobi–Anger against direct DFT (7 cases: β = 1, 2.5, 5, 10; reflection; fold; reflection and multiple wraps at β = 10) | `fm_bessel_sidebands.py` → `fm_bessel_sidebands.json` | max \|X/N − prediction\| ≤ 3.0 × 10⁻¹⁶ in every case |
| V-FM-2 J_{−n} = (−1)ⁿ J_n | same | sign-omitted prediction errs by 0.29–0.59 in every case |
| V-FM-3 reflection with conjugation; coherent collisions | same, case B (sine carrier, f_c = 3 f_m, 18 collision bins) | correct ≤ 2.6 × 10⁻¹⁶; no-conjugation 0.39; power sum 0.26 |
| V-FM-4 exact rational Bessel series | same | against SciPy ≤ 1.6 × 10⁻¹⁶ (β ∈ {0.1, 1, 2.5, 5, 10, 20}, 0 ≤ n ≤ 45, both signs of n); tail bounds < 10⁻³⁰; DLMF 10.14.4 violations 0; J_0² + 2Σ J_k² − 1 = 0 to double rounding |
| V-FM-5 feedback FM, Kepler–Bessel | same | Newton DFT against the series ≤ 5.1 × 10⁻¹⁶ (β = 0.3, 0.7, 0.9); one-sample-delay recursion error 1.7 × 10⁻², 7.3 × 10⁻², 1.3 × 10⁻¹ at 64 samples per period, 6.8 × 10⁻⁵, 3.3 × 10⁻⁴, 9.9 × 10⁻⁴ at ×256; ratio per doubling → 2.00 (two-sample average likewise) |
| V-ACC-1 integer accumulator exactness | `phase_accumulator.py` → `phase_accumulator.json` | 24 full-period cases (N = 8, 12, 16): first return at 2^N/gcd, wraps I/gcd, frequency I/2^N exactly; N = 32 over 2^20 samples: 0 mismatches |
| V-ACC-2 tuning resolution | same | 0 bound violations; figures in R3.1 (48 kHz) and at 44.1 kHz: N = 16 54.6 cents, N = 24 0.204, N = 32 8.8 × 10⁻⁴, N = 48 1.35 × 10⁻⁸ (worst over MIDI 0–127) |
| V-ACC-3 float accumulators | same | figures in R3.1; octave-related notes share identical unwrapped float32 errors (binary scale invariance, observed for the A notes and for MIDI 0/60) |
| V-TW-1 trivial-waveform closed forms | `trivial_waveform_series.py` → `trivial_waveform_series.json` | against quadrature ≤ 7.2 × 10⁻¹⁶ (k ≤ 64); quadrature convergence ≤ 2.8 × 10⁻¹⁵ |
| V-TW-2 step-plus-ramp formula | same | against quadrature ≤ 9.7 × 10⁻¹⁶ for seven waveforms including hard sync 17/10 |
| V-TW-3 sampling convention | same | DFT against the folded closed form (saw, triangle) ≤ 1.6 × 10⁻¹⁵; one-sided minus half-jump identity ≤ 4.4 × 10⁻¹⁷; observed order 2.00 (half-jump, on-grid jumps) against 1.00 (one-sided); off-grid jumps order ≈ 1 under either convention |
| V-TW-4 coherent naive saw | same | \|X − j cot(πk₀/N)\| ≤ 8.9 × 10⁻¹³ with \|X\| up to 1304 (P = 93, 1001, 2047) |
| V-TW-5 Gibbs | same | overshoot 0.0901421 (8 odd harmonics) to 0.0894899 (2048); limit 0.0894899 |
| V-WT-1 kernel images G_p = T̂ H(p/L) | `wavetable_interpolation.py` → `wavetable_interpolation.json` | ≤ 6.6 × 10⁻¹⁶ for drop-sample, nearest, linear, Keys, Lagrange-4 (\|p\| ≤ 256); closed forms against quadrature ≤ 5.6 × 10⁻¹⁶ |
| V-WT-2 Park–Schowengerdt Keys formula | same | against quadrature 2.6 × 10⁻¹⁴ (agrees; cancellation-limited at small ν) |
| V-WT-3 end-to-end read-out | same | linear ≤ 9.5 × 10⁻¹³, drop-sample (64 boundary samples corrected) ≤ 9.8 × 10⁻¹³, Keys ≤ 1.6 × 10⁻¹² (image sum to \|s\| ≤ 400, tail bound 1.2 × 10⁻⁹), with \|X\| up to 2048, at increments 0.578, 2.70 and 15.6; mutants 13–99 |
| V-WT-4 Parseval consistency | same | time-domain against spectral RMS error: relative difference ≤ 5.8 × 10⁻¹⁵ |
| V-CRB-1 exact against asymptotic harmonic CRB | `frequency_crb.py` → `frequency_crb.json` (seed root 8688658170942165211) | ratio 0.9998–1.0001 |
| V-CRB-2 unweighted fit attains the CRB | same | variance ratio 0.970 [0.831, 1.146] (one tone), 1.063 [0.911, 1.256] (8 harmonics); 0.0390 and 0.0144 cents standard deviation at 441.3 Hz |
| V-CRB-3 Hann fit follows the sandwich covariance | same | variance against CRB 2.585 and 2.306; against the sandwich prediction 1.103 and 0.984 (intervals contain 1) |
| V-CRB-4 plug-in interval coverage | same | 286, 281, 283, 284 of 300; every CP 95 % interval contains 0.95 |

Corrections made during the cycle (kept for traceability):
- The first saw reference evaluated cot near π without argument reduction, giving 1.2 × 10⁻¹⁰. The DFT was right and
  the reference wrong; it was fixed by reducing k₀ (MU-21, PC-9).
- The first Keys end-to-end prediction used the jump formula at small ν, giving 1.9 × 10⁻⁸ through cancellation. It
  was fixed by the quadrature switch (PC-7).

## R22. Bibliography (re-verified 2026-12-01 by web search; DOI or publisher links)

Where a record page did not show a field, the field is marked "not confirmed". Full texts were not read unless stated.

Oscillator algorithms:
- T. Stilson and J. O. Smith, "Alias-Free Digital Synthesis of Classic Analog Waveforms", *Proc. International
  Computer Music Conference (ICMC)*, 1996, pp. 332–335 (pages from a citing reference list).
  https://quod.lib.umich.edu/i/icmc/bbp2372.1996.101 (the record page itself returned an error to the fetch tool; the
  title and URL appeared in search results)
- V. Välimäki and A. Huovilainen, "Antialiasing Oscillators in Subtractive Synthesis", *IEEE Signal Processing
  Magazine* 24(2):116–125, March 2007. https://doi.org/10.1109/MSP.2007.323276
- E. Brandt, "Hard Sync Without Aliasing", *Proc. ICMC*, September 2001 (pages not confirmed).
  https://www.cs.cmu.edu/~eli/papers/icmc01-hardsync.pdf (author's copy; the fetch was not permitted in this session,
  and the record was confirmed from a citing reference list)
- V. Välimäki, J. Nam, J. O. Smith III and J. S. Abel, "Alias-Suppressed Oscillators Based on Differentiated
  Polynomial Waveforms", *IEEE Trans. Audio, Speech, and Language Processing* 18(4):786 ff., May 2010.
  https://doi.org/10.1109/TASL.2009.2026507
- J. M. Chowning, "The Synthesis of Complex Audio Spectra by Means of Frequency Modulation", *J. Audio Eng. Soc.*
  21(7):526–534, September 1973. https://www.aes.org/e-lib/browse.cfm?elib=1954
- J. Tierney, C. M. Rader and B. Gold, "A Digital Frequency Synthesizer", *IEEE Trans. Audio and Electroacoustics*
  19(1):48–57, March 1971. https://doi.org/10.1109/TAU.1971.1162151
- F. R. Moore, "Table Lookup Noise for Sinusoidal Digital Oscillators", *Computer Music Journal* 1(2):26–29, April 1977
  (record from the author's publication list; no DOI shown).
- R. B. Dannenberg, "Interpolation Error in Waveform Table Lookup", Carnegie Mellon University (KiltHub record
  6606596; venue and DOI not confirmed). https://kilthub.cmu.edu/articles/journal_contribution/Interpolation_Error_in_Waveform_Table_Lookup/6606596

Interpolation kernels:
- R. G. Keys, "Cubic Convolution Interpolation for Digital Image Processing", *IEEE Trans. Acoustics, Speech, and
  Signal Processing* 29(6):1153–1160, December 1981. https://doi.org/10.1109/TASSP.1981.1163711
- S. K. Park and R. A. Schowengerdt, "Image Reconstruction by Parametric Cubic Convolution", *Computer Vision,
  Graphics, and Image Processing* 23, September 1983 (pages not confirmed). https://doi.org/10.1016/0734-189X(83)90026-9
  (the closed form used here was verified numerically, V-WT-2; the paper was not read)

Special functions:
- NIST Digital Library of Mathematical Functions, §10.12 (generating function 10.12.1; Jacobi–Anger expansions
  10.12.2–10.12.3). https://dlmf.nist.gov/10.12
- NIST DLMF §10.14 (inequality 10.14.4, ν ≥ −½). https://dlmf.nist.gov/10.14
- Fungrim entry 54bce2 (J_{−n}(z) = (−1)ⁿ J_n(z), n integer). https://fungrim.org/entry/54bce2/ (the DLMF equation
  number for this identity and for the sum J_0² + 2Σ J_k² = 1 was not re-verified; both are verified numerically,
  V-FM-2, V-FM-4)
- The Kepler–Bessel series E = M + Σ (2/n) J_n(ne) sin(nM): confirmed only in a secondary source (J. D. Cook, "From
  Kepler to Bessel", 2026, https://www.johndcook.com/blog/2026/06/06/from-kepler-to-bessel/). A primary source was not
  verified (the Wikipedia page fetch was not permitted); verified numerically, V-FM-5.
- E. Hewitt and R. E. Hewitt, "The Gibbs–Wilbraham Phenomenon: An Episode in Fourier Analysis", *Archive for History
  of Exact Sciences* 21:129–160, 1979. https://doi.org/10.1007/BF00330404

Estimation and statistics:
- D. C. Rife and R. R. Boorstyn, "Single Tone Parameter Estimation from Discrete-Time Observations", *IEEE Trans.
  Information Theory* 20(5):591–598, September 1974. https://doi.org/10.1109/TIT.1974.1055282
- S. M. Kay, *Fundamentals of Statistical Signal Processing, Volume I: Estimation Theory*, Prentice Hall, 1993,
  ISBN 978-0-13-345711-7 (publisher record).
- A. Nehorai and B. Porat, "Adaptive Comb Filtering for Harmonic Signal Enhancement", *IEEE Trans. Acoustics, Speech,
  and Signal Processing* 34(5):1124–1138, October 1986. https://doi.org/10.1109/TASSP.1986.1164952 (context for
  harmonic-signal bounds; the harmonic CRB used here is computed from the Fisher information directly)
- D. W. Allan, "Statistics of Atomic Frequency Standards", *Proc. IEEE* 54(2):221–230, 1966.
  https://doi.org/10.1109/PROC.1966.4634

Arithmetic:
- IEEE Std 754-2019, *IEEE Standard for Floating-Point Arithmetic*, approved 13 June 2019, published July 2019 (DOI
  not confirmed). https://grouper.ieee.org/groups/msc/ANSI_IEEE-Std-754-2019/background
- D. Goldberg, "What Every Computer Scientist Should Know About Floating-Point Arithmetic", *ACM Computing Surveys*,
  March 1991 (volume, pages and the Sterbenz theorem number not confirmed on the reprint page).
  https://docs.oracle.com/cd/E19957-01/816-2464/ncg_goldberg.html

Already re-verified in `docs/M2_3_IMPLEMENTATION_PLAN.md` §15 and used here without change: Shannon 1949; Rice 1944;
Harris 1978; Welch 1967; Clopper and Pearson 1934; Golub and Van Loan 2013; Tomisawa (US 4,249,447); Esqueda,
Bilbao and Välimäki 2016.

## Round 2 (review document 16)

**Authority.** Review document 16 (`docs/governance/reviews/2026-12-01_16_M2_2_ACCEPTANCE_TRANSITION_M2_3_IMPLEMENTATION.txt`), §7 (shared
independent reference library) and §11 (M2.6 research), together with contract C13, which makes the M2.6 workstream
the owner of `reference/series.py`.

**Branch.** `research/m2.6-round2`, worktree `/home/claude/wt/m2.6-r2`, from commit `1cef54d`.

**Status.** This round adds an independent reference module with its tests, plus research evidence. It adds **no**
M2.6 production measurement code: no `dsp_lab.analysis` or `dsp_lab.runner` code, no lab case and no configuration.
The accepted M1 frequency estimator is unchanged; it was only imported read-only, as the device under study, in one
research script. This round edits no other existing file (contracts, `errors.py`, configurations, `TEST_INVENTORY.md`,
registers, other reference modules); the integration authority decides what to carry into them (§2.9).

### 2.1 Files

| File | Kind |
|---|---|
| `src/dsp_lab/reference/series.py` | new independent reference module (C13 owner: M2.6) |
| `tests/analytic/test_reference_series.py` | new: 57 tests (45 functions) |
| `scripts/research/m2_6/round2_estimator_efficiency.py` | new research script (§11 efficiency investigation) |
| `results/research/m2_6/round2_estimator_efficiency.json` | its result (seed root 1309319215251134699) |
| `results/research/m2_6/round2_estimator_efficiency_run1_superseded.log` | console output of a superseded first run, kept for traceability (§2.4.5) |
| `docs/M2_6_IMPLEMENTATION_PLAN.md` | this section, appended |

### 2.2 `reference/series.py`: contents and exactness classes

**Conventions (module docstring, binding for every function):**
- **Phase.** Period 1 in phi (cycles), with phi = 0 at time zero, the first sample of the frame (C3, C17).
- **Complex amplitude.** Cosine phase: x = c₀ + Σ Re{c_k e^{j2πkφ}}, with c_k = 2a_k and |c_k| the peak amplitude
  (C3).
- **Frequencies.** Exact `Fraction` (C2, P5); floats are converted exactly.
- **Jumps.** The half-jump value at a sample exactly on a jump (C14), unless a device convention (`right` or `left`)
  is declared.
- **Argument reduction.** Trigonometric arguments are reduced exactly, in integers, to the first octant before
  conversion to float (P12).
- **Folding.** None at fs/2; that belongs to `reference/folding.py`. Reflection below 0 Hz with conjugation is
  implemented, as continuous-time theory.

The module imports only NumPy and the standard library (`bisect`, `dataclasses`, `decimal`, `fractions`, `functools`,
`math`, `typing`). It is deterministic: no random numbers; the only state is an LRU cache of exact Bessel values.

| Public item | Content | Exactness (C10) | Smoothness | Second computation in the tests |
|---|---|---|---|---|
| `saw_series`, `square_series`, `triangle_series` | closed forms 2j/(πk); −4j/(πk), k odd; 8/(π²k²), k odd | exact (≤ 3 ulp) | jump, jump, kink | Gauss–Legendre quadrature of the pointwise definition; step-plus-ramp; Parseval |
| `pulse_series(orders, D, unipolar)` | (4/(πk)) sin(πkD) e^{−jπkD}; D exact, πkD reduced exactly | exact (≤ 4 ulp relative, including D → 0⁺ and 1⁻) | jump (analytic at D ∈ {0, 1}) | quadrature; O(ε²) expansion at D = 10⁻¹², 1 − 10⁻¹² |
| `waveform_tail_bound` | a-priori bounds beyond K: \|c_k\| ≤ C/k^q; power ≤ C²/(2(K+½)) (jump) or uniform ≤ C/(K+½) (kink), via Σ_{k>K} k⁻² < 1/(K+½) | certified bound | jump, kink | exact tails (π²/6 − partial sums); tight to ≤ 1.25× |
| `PiecewiseLinear`, `piecewise_linear`, `saw_waveform`, `square_waveform`, `triangle_waveform`, `pulse_waveform` | exact rational representation; jumps, slope changes, mean; `value` and `sample` with the C14 convention | exact (sample values correctly rounded) | from data | quadrature; folded closed forms (C14 test) |
| `hard_sync(slave, ratio)` | slave(frac(rφ)) with reset at φ = 0, for any rational r > 0 and any piecewise-linear slave | exact | jump | quadrature of the definition for r = 17/10, 5/2, 2/3 (saw), 10/3 (triangle), 7/3 (pulse) |
| `step_ramp_series` | c_k = Σ_i [ΔJ_i/(jπk) − ΔS_i/(2π²k²)] e^{−j2πkt_i}, with kt_i reduced exactly | exact | jump or kink | quadrature |
| `step_ramp_tail_bound` | \|c_k\| ≤ ΣΔJ/(πk) + ΣΔS/(2π²k²) | certified bound | jump or kink | 4000 coefficients beyond K; exact triangle tail |
| `naive_saw_dft(N, P, bins, start_index, convention)` | X[b] = e^{j2πk₀q/N} j cot(πk₀/N) plus the convention impulse; k₀ = bP⁻¹ mod N reduced to (−N/2, N/2] | exact (a few ulp relative) | jump (folded) | direct DFT with exact integer reduction; Decimal Taylor series of cot at N = 2²⁰ (P12) |
| `bessel_j_with_bound`, `bessel_j` | power series in exact integer arithmetic; certified alternating tail plus exact conversion error; J_{−n} = (−1)ⁿJ_n | exact with certified bound (relative 2⁻⁶⁴) | analytic | `scipy.special.jv` (91 orders × 9 arguments); trapezoid quadrature of the Bessel integral; Miller recurrence |
| `bessel_j_sequence` | Miller backward recurrence, normalised by J₀ + 2ΣJ_{2k} = 1; runs from start orders M and 2M | converged with record (\|Δ\| ≤ 1e-14, else ArithmeticError `REFERENCE_NOT_CONVERGED`) | analytic | exact series |
| `bessel_omitted_bound` | Σ_{\|n\|>n_max} \|J_n(β)\| ≤ 2Σ (\|β\|/2)ⁿ/n! (DLMF 10.14.4), exact rational, rounded up | certified bound | — | SciPy tail sums |
| `pm_sidebands`, `fm_sidebands` → `SidebandSet`; `Sideband`; `Line`; `reflect_and_sum` | Jacobi–Anger with exact `Fraction` frequencies fc + n·fm; FM keeps the integration constant −β sin φ_m; reflection below 0 Hz with conjugation; a line at 0 Hz is real; coherent complex sums | exact (Bessel bound per line, certified truncation) | analytic | direct DFT of coherently sampled PM/FM signals (4 fixtures, including reflection and collisions) |
| `feedback_fm_series`, `feedback_fm_tail_bound` | Kepler–Bessel c_n = −j·2J_n(nβ)/(nβ), 0 ≤ β < 1, evaluated as the exact series of 2J_n(x)/x (exact at β = 0); tail bound from DLMF 10.14.5 | exact series with certified tail. **Verified numerically; primary source unconfirmed** | analytic | Newton solution of Kepler's equation and direct DFT; the defining equation y = sin(θ + βy); SciPy |
| `accumulator_increment` (`nearest_even`, `nearest_half_up`, `floor`, `ceil`), `accumulator_frequency`, `accumulator_period`, `accumulator_state`, `accumulator_states`, `accumulator_tuning` → `AccumulatorTuning`, `rational_cents`, `equal_tempered_hz` | I = round(f·2^N/fs), exact; f_q = I·fs/2^N; period 2^N/gcd and wraps I/gcd; (φ₀ + nI) mod 2^N with wrap count; uint64 vectorised states; cents by exact scaling by 2^e plus log1p | exact (cents to a few ulp) | — | sequential register simulation (N = 1, 2, 3, 8, 12 for full periods; 24, 32, 64 over 2¹⁴ samples); brute-force argmin; 60-digit Decimal logarithms; `reference/analytic.cents`; round-1 V-ACC-2 anchors |
| `additive_samples`, `band_limited_orders` | x[n] = c₀ + Σ Re{c_k e^{j2πkνn}} with kνn reduced exactly in integers; harmonic orders k·f0 < fs/2, or ≤ with declared inclusion | exact phases; evaluation ≤ (K + 2)ε Σ\|c_k\| | analytic | direct DFT; naive evaluation at small n; bit-exact periodicity at n = 48000·2⁴⁰ |

Not in this round, but in the C13 scope of `series.py`: the float32 and float64 accumulator emulation (REF-OSC-14,
round-1 script `phase_accumulator.py`) and the Gibbs limit (REF-OSC-6). Both are planned for the next round.

### 2.3 Test results

**Command.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_series.py`.

**Environment.** Linux x86-64, CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1 (tests only), pytest 9.1.1. The
project's `filterwarnings = error` is in force.

**Result.** **57 passed, 0 failed, 0 skipped**, 1.61 s in pytest (1.94 s wall-clock including interpreter start;
budget 60 s). The existing `tests/analytic/test_reference_independence.py` passes as well: 3 tests, now also covering
`series.py`. The full suite was not run, as instructed.

**Coverage per C13.**
- **Unit tests** against closed forms, for every function.
- **Boundary tests:**
  - duty 0, 10⁻¹², 1 − 10⁻¹² and 1;
  - order n = 0 (DC) and k = 1;
  - β = 0, for both the sidebands and feedback FM;
  - x = 0 for the Bessel functions;
  - sync ratio 1, integer ratio 3 and ratio 2/3 < 1;
  - N = 1 and 2 for the naive saw, and gcd ≠ 1;
  - accumulator widths of 1 bit (fs/2 and the tie at fs/4) and 64 bits; increment 0; a target at fs.
- **A second, distinct computation** for every function (table in §2.2).
- **Determinism**: identical results after clearing the cache.
- **Docstrings**: every public item states its units, convention and exactness (tested).
- **Imports**: a NumPy and standard-library allow-list, checked by AST.

**Mutation tests.** Each mutation is applied to the module's own helper by monkeypatching, so it runs through the real
code path. The independent check that passes for the correct code must then fail. Line checks are per line and
relative to the line's level (P13): violation = max |meas − pred|/(rel·|pred| + floor), passing at ≤ 1.

| Mutation (task list) | Helper patched | Check that catches it | Correct code | Mutant |
|---|---|---|---|---|
| J_{−n} sign omitted | `_negative_order_sign` → +1 | SciPy `jv(−n)` per value; PM fixture B against a direct DFT | 0.246; 0.022 | 4.0 × 10¹²; 1.9 × 10¹² |
| conjugation omitted at reflection | `_reflect_below_zero` | fixture B (sine carrier, fc = 3fm) against a direct DFT | 0.022 | 1.8 × 10¹² |
| power sum instead of complex sum | `_coherent_sum` (magnitude √Σ\|s\|², phase kept) | fixture B per line; magnitude-only check | 0.022 | 2.7 × 10¹¹ |
| half-jump replaced by the one-sided value | `_jump_sample_value` → right limit | C14 folded series (saw, triangle; M = 64, 256, 1024); naive saw against a direct DFT | 0.33; 3 × 10⁻⁴ | 1.6 × 10¹³; 9.1 × 10⁹ |
| accumulator increment rounded the wrong way (truncated) | `_round_rational` → floor | brute-force argmin (4 bit widths × 25 targets × 4 modes); \|f_q − f\| ≤ fs/2^{N+1} over 256 12-TET notes | 0 mismatches; 0 violations | 191 mismatches; 118 violations |

The tests also demonstrate the precision rule P12. Without exact reduction:
- the pulse at D = 1 − 10⁻¹² loses more than 10⁻⁶ relative accuracy;
- cot at N = 2²⁰ near π loses more than 10⁻¹² (the reduced value is within 4 × 10⁻¹⁶ of a 50-digit Taylor reference);
- additive synthesis at n = 48000·2⁴⁰ drifts by more than 10⁻⁶. The reduced version is bit-identical to n = 5.

### 2.4 Estimator-efficiency investigation (review document 16 §11)

**Device under study.** `dsp_lab.analysis.frequency.estimate_frequency`, method `frequency.weighted-vp-sine-fit`
revision 1, source SHA-256 `d609a9fc…a38403`. It was imported read-only and is **not modified**. The weighting was
passed explicitly; the active configuration was 4.0.0 (`1ea98024…db14`).

**Independent predictions.** Every prediction is written in the script, not taken from `dsp_lab.analysis`:
- the design matrix, the Jacobian, the sandwich covariance and the CRB;
- the plug-in refit with effective degrees of freedom N − 2p + tr(M⁻¹AᵀAM⁻¹AᵀW²A).

The Jacobian is guarded by a finite-difference check (≤ 3.9 × 10⁻⁸). The single-tone sandwich agrees with
`reference/analytic.weighted_sine_fit_frequency_std_hz` to ≤ 6.6 × 10⁻¹⁴.

**Seed root.** **1309319215251134699** (new; the round-1 root 8688658170942165211 is spent). It is
int(SHA-256("DSP-LAB M2.6 research round 2 estimator efficiency (review document 16 section 11; exploratory, not
pre-registered)")[:16 hex], 16) mod 2⁶³. It was checked against every refused root listed in this plan and in the
contracts, and is now spent: it must be refused by pre-registered M2.6 statistics.

#### 2.4.1 Derivation (E-1)

For a weighted least-squares fit of a harmonic model in white Gaussian noise, the frequency variance is

> var(f̂_w) ∝ Σ w²(n − n̄_w)² / (Σ w(n − n̄_w)²)², with n̄_w the weighted centroid.

This assumes resolved harmonics away from 0 and fs/2 (cross terms negligible) and the linearised regime. Each
harmonic k contributes k²A_k²/2 times the *same* time sums to both the Fisher information and the "meat". The ratio to
the CRB is therefore independent of the amplitudes, the number of harmonics, the SNR, N and f0:

> R(w) = ∫w²u² · ∫(t − ½)² / (∫wu²)², with u = t − t̄_w and t ∈ [0, 1].

For the periodic Hann weight sin²(πt):
- ∫wu² = 1/24 − 1/(4π²);
- ∫w²u² = 1/32 − 15/(64π²);
- ∫(t − ½)² = 1/12.

These give

> **R_Hann = 3π²(2π² − 15) / (4(π² − 6)²) = 2.3427919095**, so the std ratio is √R = 1.5306.

**Checks.**
- The closed form equals Gauss–Legendre quadrature to all printed digits.
- The exact discrete sums R_N converge to it: 2.34222 at N = 64, 2.342792 at N = 4096, 2.3427919090 at N = 65536.
- It also agrees with the M1 report's LAB-FRQ-004 figure of "std 1.53 × CRLB".

**Consequence.** An interval built from the CRB around a Hann estimate has coverage 2Φ(z/√R) − 1. At nominal 95 % that
is **0.7996**. At nominal 68.27, 90 and 99 % it is 0.486, 0.717 and 0.908.

**Other weightings** (information for Q2 only, no recommendation): rectangular 1, Tukey(0.25) 1.319, Tukey(0.5) 1.698,
Hann 2.343, 4-term Blackman–Harris 4.656.

#### 2.4.2 Monte Carlo of the M1 estimator (E-2 to E-6)

**Setup.** fs = 48 kHz. A unit fundamental with harmonic amplitudes 1/k and phases uniform per trial. The per-sample
SNR is that of the fundamental. Intervals are f̂ ± 1.959964·std (nominal 95 %).
- *Plug-in*: from the data only, via an independent refit at f̂, with σ̂ from the residual.
- *Oracle*: at the true parameters and σ. The CRB is that of the true model; the sandwich is that of the fitted model.
- Coverage is reported with Clopper–Pearson 95 % intervals; variance ratios with χ² 95 % intervals.
- There were no estimator failures (0 `MeasurementError`) in 10 000 trials.

| Family (N, f0, fit) | Trials | var / sandwich | var / CRB | Exact R at truth | Sandwich plug-in coverage | CRB plug-in coverage | CRB oracle coverage (predicted) |
|---|---|---|---|---|---|---|---|
| Single tone, Hann (4096, 441.3 Hz, K = 1) | 2000 | 1.011 [0.951, 1.077] | 2.369 [2.229, 2.523] | 2.3430 | 0.9520 [0.9417, 0.9609] | 0.7935 [0.7751, 0.8111] | 0.7940 (0.7996) |
| 8 harmonics, Hann, K = 8 | 2000 | 0.989 [0.930, 1.053] | 2.315 [2.178, 2.466] | 2.3417 | 0.9540 [0.9439, 0.9628] | 0.7985 [0.7802, 0.8159] | 0.7985 (0.7997) |
| Single tone, unweighted (control) | 2000 | 0.967 [0.910, 1.030] | 0.967 [0.910, 1.030] | 1.0000 | 0.9555 [0.9455, 0.9641] | 0.9555 [0.9455, 0.9641] | 0.9565 (0.95) |
| 8 harmonics, Hann, **K = 1 (M1 default call)** | 1000 | 0.974 [0.894, 1.066] (oracle σ) | 18.25 [16.75, 19.96] against the 8-harmonic CRB | 18.737 | **1.0000** [0.9963, 1] | 1.0000 [0.9963, 1] | 0.3700 (0.3493) |
| Short record, Hann (512, 6.37 bins) | 2000 | 1.031 [0.970, 1.098] | 2.405 [2.262, 2.561] | 2.3365 | 0.9405 [0.9292, 0.9505] | 0.8015 [0.7833, 0.8188] | 0.8030 (0.8004) |
| Single tone, Hann, 0 dB per-sample SNR | 1000 | 0.984 [0.903, 1.076] | 2.305 [2.116, 2.521] | 2.3427 | 0.9530 [0.9380, 0.9653] | 0.8060 [0.7801, 0.8301] | 0.8030 (0.7996) |

**Standard deviations** (cents at f0): 0.0610 (single-tone Hann, 20 dB), 0.0213 (8 harmonics), 0.0390 (unweighted),
1.03 (short record), 0.601 (0 dB).

#### 2.4.3 Conclusions

1. **The round-1 range "2.3–2.6" is Monte Carlo scatter around one constant.** For the Hann-weighted fit the ratio
   var/CRB is a deterministic property of the weighting, R_Hann = 2.3428. It does not depend on SNR (verified at 0
   and 20 dB), on the harmonic content (1 and 8 harmonics), or on N down to a 512-sample record of 6.4 periods
   (exact R_N = 2.3365). With 2000 trials, every Monte Carlo χ² interval of var/CRB contains 2.3428 (the 0 dB family
   used 1000).
2. **The sandwich covariance predicts the M1 variance.** All six χ² intervals of var/sandwich contain 1, including
   the unweighted control, the short record and the misspecified default call. Intervals built from the sandwich
   cover nominally: every Clopper–Pearson interval contains 0.95, except the default call, where the residual-based σ̂
   is invalid (item 4).
3. **Intervals built from the CRB cover about 80 %, not 95 %.** The measured plug-in values are 0.7935–0.8060 in the
   four Hann families with complete models, against the predicted 0.7996, and every CP interval excludes 0.95. Under
   C18 the CRB is an efficiency ratio and never an interval. The round-1 statement "about 78–80 %" can be replaced by
   the derived value, 0.7996 at nominal 95 % (§2.9, CQ-1).
4. **New finding (E-5): the M1 default call on a harmonic signal.** That call is `n_harmonics = 1`, Hann.
   - With the true σ, the variance is the 1-harmonic sandwich. That is R·Σk²A_k²/A₁² = 18.7 times the CRB of the full
     harmonic model, because only the fundamental carries frequency information.
   - The residual-based σ̂ is inflated 7.33× by the unmodelled harmonics, so plug-in intervals cover 100 %. They are
     valid but uninformative.
   - Production tuning intervals (R5.1 step 3) must therefore either model every in-band harmonic, or take σ from a
     noise reference (C6). "σ̂ from the residual on N − p degrees of freedom" is valid only when the model is
     complete.
5. **An unresolved observation (E-6).** The short-record family shows a mean error of −0.0201 ± 0.0079 Hz (z = −2.54,
   0.057 σ). It is not significant after a Bonferroni correction over the six families (two-sided critical
   z = 2.64), and its plug-in coverage CP interval only just contains 0.95 (upper 0.9505). It is recorded for the
   pre-registered ST-3 bias criterion, with short records included. **It is not claimed as a defect.**
6. **No change to the M1 estimator is proposed** (doc 16 §11; C18). Q2 (default weighting) stays an owner and
   reviewer decision. The weighting table in §2.4.1 quantifies the trade-off only.

#### 2.4.4 Cost

- Monte Carlo: 10 000 M1 estimates plus independent predictions, 103.5 s single-threaded (`OMP_NUM_THREADS=1`), on a
  shared 2-CPU machine.
- Superseded first run: 83.9 s.

#### 2.4.5 Correction made during the investigation (kept for traceability)

**Defect.** In run 1 the script's `jacobian()` used −a·cos + b·sin for the frequency column instead of −a·sin + b·cos.
It was a transcription error from the round-1 script.

**How it was caught.** The planned cross-check against `reference/analytic.weighted_sine_fit_frequency_std_hz`
disagreed: up to 5.9 × 10⁻³ relative unweighted, and 5.3 × 10⁻⁶ with Hann.

**Effect.**
- The faulty column is still n times a unit sinusoid at f, so the asymptotic constant and the conclusions were
  unchanged. Run 1 gave var/sandwich 1.011, 0.989, 0.968, 0.974, 1.031, 0.984.
- The exact finite-N predictions carried a phase-dependent error. The exact-R values shifted in the fourth digit,
  for example 2.3396 → 2.3365 (short record).

**Fix and guards.** The column was fixed. The script now asserts the finite-difference check and the reference
cross-check (≤ 10⁻⁹), and was rerun. The run-1 console output is kept in
`round2_estimator_efficiency_run1_superseded.log`, and the JSON comes from the corrected run (script SHA-256
`d92fb109…e88508`, recorded in the JSON).

### 2.5 Proposed production module boundary for M2.6 (supersedes R2 where they differ)

This round settles the reference side (C13): R2's planned `reference/oscillator.py` is replaced by
`reference/series.py`. The kernel spectra come from `reference/kernels.py` (M2.4), folds from `reference/folding.py`
(integration authority), and nonlinear and quantiser references from `reference/nonlinear.py` (M2.5).

| Module (production, after authorisation) | Responsibility | May import | Must not import |
|---|---|---|---|
| `analysis/oscillator.py` | O1 tuning, with the covariance of the estimator used (sandwich or Fisher) and the CRB as efficiency ratio; O2 alignment and shape phase; O3–O4 harmonic tables and band-limitation metrics; O9 FM/PM index fit; O12 unison | `analysis.frequency` and `analysis.fundamental` (M1, called unchanged), `analysis.lines` and `analysis.folding` (M2.3), `spectrum`, `config`, `errors` | `dsp_lab.reference` (C13), SciPy special functions as a reference substitute |
| `analysis/oscillator_events.py` | O10 discontinuity GLRT (step, ramp, phase jump); O8 sync reset timing; O6 mipmap switch events | `spectrum`, `config`, `errors`, `oscillator` | `dsp_lab.reference` |
| `analysis/oscillator_tracking.py` | O13 drift and Allan deviation; O7 morph and scan trajectories; O11 pitch sweeps; O9 index trajectories | `oscillator`, `lines`, `config`, `errors` | `dsp_lab.reference` |
| `analysis/oscillator_arith.py` | O13 device-arithmetic emulation for `design_quantisation_explained`: a **sequential register simulation** of the declared arithmetic. This differs in derivation from the closed-form modular arithmetic of `series.accumulator_*`, so one defect cannot reach both (C13) | NumPy | `dsp_lab.reference` |
| `signals/oscillators.py` | Mock oscillators (correct, defective, heritage), computed sample by sample from the declared arithmetic, never from the `series.py` formulas | NumPy | `analysis`, `reference` |
| `runner/cases_m2_6.py`; gate extension | Lab cases (expected values from `reference` only); oscillator validity conditions | `analysis`, `reference`, policy | — |

**Interface rule.** Every oscillator analysis takes a capture, a stimulus or control plan, and an optional declared
model. The model may include the waveform or harmonic table, the accumulator (bits, rounding, initial state), the
table and kernel, the mipmap rule, the FM graph with its phase origin, the jump convention, and the noise source.
Without a declared model, the analysis returns characterisation only. Frequencies in plans are the device-realised
rationals (C2, P5): `series.accumulator_frequency` in references, and the emulation in production.

**Sequence after authorisation** (critical path unchanged from R15). O1 and O13 depend only on M1 plus `series.py`,
and come first. Next comes O10 and O8. O3–O5, O9 and O12 wait for M2.3 Stage B (`lines`, `folding`).

### 2.6 Proposed acceptance specification (prioritised; thresholds Proposed and pre-registered before calibration)

| Priority | Capability | Exact references (fixtures) | Acceptance (in addition to R17) | Mutations that must be exposed |
|---|---|---|---|---|
| 1 | Frequency accuracy (O1) | `additive_samples` at `accumulator_tuning` frequencies; `rational_cents` | Exact-truth fixtures inside their intervals. ST-1: sandwich or Fisher interval coverage CP contains 0.95 per family, n ≥ 1000, **with σ from a noise reference or a complete harmonic model**. ST-2: var/predicted χ² interval contains 1. The reported efficiency ratio is consistent with R(w) (Hann 2.3428). `design_quantisation_explained` on the N = 16 fixture (MIDI 21: +20.78 cents) | MU-7 (CRB as interval: coverage CP must exclude 0.95; this round 0.79–0.81); MU-8; MU-12 |
| 2 | Phase accuracy (O2) | `additive_samples` with declared phases and delays; series c_k | ST-4 coverage of shape-phase intervals ψ_k = arg c_k − k arg c₁ (C17); reset classification (wrong phase, wrong time, no reset) | MU-9, MU-10 |
| 3 | Pitch tracking (O11, tracking) | stepped and glided plans at exact realised frequencies | Per-step coverage as ST-1; trajectory RMS error inside its interval; no smoothing across declared switch points | MU-14 |
| 4 | Harmonic consistency (O3) | `saw/square/triangle/pulse_series`, `step_ramp_series` | Per-line relative checks (P13) on exact fixtures; ST-4; harmonic error ratio inside its interval; polarity and −1 dB defects detected | MU-19, defective-harmonic fixtures |
| 5 | Spectral stability (O13 drift, O11 trends) | declared drift laws; stationary controls | ST-7: false drift claims CP upper < 1 %; drift-slope coverage | MU-14 |
| 6 | Band limitation (O4) | `band_limited_orders` and the series as the ideal; `waveform_tail_bound` for the ideal's truncation power; Gibbs at the same harmonic count | Droop profile and missing or unexpected harmonics on exact fixtures; no line classified as an alias (M2.3 owns aliasing) | MU-19 |
| 7 | Wavetable interpolation and morphing (O5, O7) | `reference/kernels.py` G_p = T̂_{p mod L} H(p/L) (M2.4); linear morph Σa_jC_j | Conformance per line (P13) on correct tables; each defective wavetable fixture detected with its status; ST-10 | MU-4, MU-5, MU-15 |
| 8 | FM/PM (O9) | `pm_sidebands`, `fm_sidebands` (reflection with conjugation), folded by `reference/folding.py`; `feedback_fm_series` (β < 1, design character) and the declared recursion (implementation) | ST-8 index coverage; `index_ambiguous` near zeros of J_n; reflection never reported as aliasing | MU-1, MU-2, MU-3, MU-17, MU-20 |
| 9 | Sync (O8) | `hard_sync` + `step_ramp_series` | Reset time and jump size ΔJ inside their intervals; band-limited sync against the truncated series | MU-6, reset-late fixture |
| 10 | Modulation discontinuities (O10) | step-plus-ramp templates; `pulse_series` at successive D (PWM steps) | ST-5: false alarms CP upper < 1 % (n ≥ 299 zero-event controls); ST-6: power against the non-central χ²₂ prediction | MU-13 |
| 11 | Numerical stability (O13) | `accumulator_state`/`accumulator_states` (exact); float emulation (next round) | Exact agreement of the emulation; `subnormal_values_present`; ST-11 identical digests on three platforms | MU-11, MU-12 |

**Reference convergence (doc 16 §11).**
- Every `series.py` item is exact or certified, except `bessel_j_sequence` (converged with record).
- Feedback FM with β ≥ 1, windowed-sinc kernels and cubic image sums need converged references with records (C10).
  They are never accepted on successive differences alone (P6).

### 2.7 Fixtures relevant to perceived digital harshness (cause not presumed)

**Design.** Each family varies **one** candidate mechanism, holding everything else fixed. Every family comes with a
matched control that shares its other properties. Every fixture has an exact or certified reference and objective
metrics only. **No harshness score is defined, and no mechanism is assumed to be the cause**: the fixtures let later,
separately authorised perceptual work attribute an effect without presuming it. Profiles (Heritage policy) evaluate
afterwards and never change the measured values.

| ID | Mechanism varied | Fixture (exact reference) | Matched control | Objective metrics |
|---|---|---|---|---|
| H-1 | Aliasing present or absent | naive saw (`naive_saw_dft`, every alias) at pitches approaching fs/2 | band-limited saw with the same harmonics below fs/2 (`additive_samples`) | alias lines (M2.3), harmonic error ratio |
| H-2 | High-frequency harmonic energy, without aliasing | band-limited saw | the same saw with harmonics rolled off above a declared frequency (Lanczos σ-factors) | spectral tilt, power above a frequency, Gibbs overshoot |
| H-3 | Phase coherence only (equal magnitudes) | saw (`saw_series` phases) | the same \|c_k\| with randomised or zero phases | crest factor, shape phase; the magnitude spectrum is identical by construction |
| H-4 | Time-domain discontinuities | hard sync at non-integer ratios (`hard_sync`) | the same master pitch with an integer ratio (no extra jumps) | jump count and size per period, harmonic table |
| H-5 | Inharmonic or reflected components | FM with a non-integer ratio, with sidebands reflected below 0 Hz (`pm_sidebands`) | the same β with an integer ratio (reflections land on harmonics) | lines off the harmonic grid, reflected fraction of power |
| H-6 | Feedback-FM brightness | `feedback_fm_series` at β = 0.3 … 0.95 | sine (β = 0) | harmonic decay rate (ρ of DLMF 10.14.5) |
| H-7 | Phase-truncation and table spurs | integer accumulator (`accumulator_states`) indexing a 2^B table with truncation, exactly periodic with period 2^N/gcd (exact DFT over one period) | the same frequency with full-precision phase (`additive_samples`) | spur level and positions |
| H-8 | Control-rate stepping (zipper) | PWM or pitch stepped at 1 kHz (step-plus-ramp) | the same trajectory interpolated per sample | sidebands at k·f0 ± m·f_ctrl, discontinuity events |
| H-9 | Output quantisation | 8-bit quantised saw (`reference/nonlinear.py` staircase, M2.5) | unquantised saw | quantisation line structure, SNR |
| H-10 | Time variance | mipmap switch during a glide | a glide without a switch | spectral change across the switch, events |

### 2.8 Failed or repeated work (this round)

**1. Bessel series stopping rule (module).** Found in a smoke test before any tests existed. The first draft
stopped when the next term was below max(2⁻⁶⁴|S|, 10⁻⁴⁰). For tiny values (J₄₅(0.1) ≈ 10⁻¹³⁰) the absolute 10⁻⁴⁰ floor
stopped the series after one term. The result met its absolute bound, but the relative error against SciPy was up
to 0.08 (x = −3.7) and 1.4 × 10⁻⁴ (x = 0.1). The floor was lowered to 10⁻⁴⁰⁰. For rational x the exact partial sum
is never 0, so the relative rule terminates. After the fix the agreement is ≤ 1.2 × 10⁻¹³ relative, and this is
recorded in the module.

**2. First test run: 11 failed, 46 passed, 52 s.**
- *Fixture design.* Sideband fixtures A–C had real sidebands above N/2 (for example 1100 > 1024 bins), so they
  would need folding. The fixture guard caught it. They were resized, and folding stays in `reference/folding.py`.
- *Test bugs.* An index n = 1 at period 1; a 1j/0 at k = 0 under `filterwarnings = error`.
- *Two module defects.* First, the stated coefficient-bound constant was not inflated. Hard sync 17/10 attains it
  with equality where the two jumps align (k a multiple of 17), so float rounding broke it. The constant is now
  inflated by 1 + 10⁻¹², like the other bounds. Second, the Bessel bound added half an ulp even when the float
  conversion was exact. It now adds the exact conversion error.
- *Runtime.* One test took 48.7 s: exact big-integer series of J_n(nβ) up to n = 812. It now uses SciPy as the
  independent tail value, plus an exact-series comparison over n = 13–40.
- *Knock-on failures.* The remaining failures were mutation tests reusing fixture B.

**3. Efficiency run 1 superseded** (§2.4.5): 83.9 s of computation repeated.

**Measured times (single-threaded).**
- Tests: 52 s on the first run, then 1.61 s.
- Efficiency study: 83.9 s plus 103.5 s.
- Agent effort and elapsed time are not measured here, and are not claimed.

### 2.9 Contract questions for the integration authority (no contract edited)

| ID | Contract | Question or proposal |
|---|---|---|
| CQ-1 | C18 | Replace "var/CRB ≈ 2.3–2.6 … about 78–80 %" with the derived R_Hann = 3π²(2π² − 15)/(4(π² − 6)²) = 2.3428. It is asymptotic, independent of SNR, N, f0 and the harmonic content, and verified (§2.4). The CRB-interval coverage is then 0.7996 at nominal 95 % |
| CQ-2 | C13 | Where should the **harmonic-fit covariance reference** (sandwich and Fisher, with any weights and K harmonics) live? C13 does not list it. The single-tone version is `reference/analytic.weighted_sine_fit_frequency_std_hz` (existing). The harmonic version exists only in research scripts. Proposal: `reference/series.py` (M2.6), or an extension of `reference/analytic.py` by its owner |
| CQ-3 | C8, C18, R5.1 | A residual-based σ̂ is valid only for a complete model (E-5: 7.3× inflation, 100 % coverage with harmonics left unmodelled). Proposal: tuning intervals require either every in-band harmonic modelled or a noise reference (C6), with the source recorded. The effective degrees of freedom of a weighted fit are N − 2p + tr(M⁻¹AᵀAM⁻¹AᵀW²A) |
| CQ-4 | C14 | Register the declared-device vocabulary used here, `half_jump` (reference default), `right` (value after the jump, as a naive 2φ − 1 oscillator computes it) and `left`, so that M2.3, M2.4 and M2.6 fixtures name conventions identically |
| CQ-5 | C17, M2.3 D | FM phase origin: `fm_sidebands` integrates the phase from t = 0, so it keeps the constant −β sin φ_m. Without a shared rule, M2.3 and M2.6 FM fixtures can differ by a constant carrier phase. Proposal: record "the FM phase is integrated from the frame origin" in C17 |
| CQ-6 | C3, C16 | `reflect_and_sum` stores a line at 0 Hz as the real number Re{s}, as C16 does at the fold boundaries. Please confirm that `reference/folding.py` and `analysis/folding.py` represent 0 Hz identically |
| CQ-7 | C13 | `series.py` scope still to be delivered: float32 and float64 accumulator emulation (REF-OSC-14) and the Gibbs limit (REF-OSC-6). Confirm both belong in `series.py`, not in a separate module |
| CQ-8 | C9 | `bessel_j_sequence` raises `ArithmeticError("REFERENCE_NOT_CONVERGED: …")` with the shared code as text, because the reference may not import `dsp_lab.errors` (C10 import rule). Is this the agreed way for references to signal the code? |
| CQ-9 | R6, ST-3 | E-6: pre-register a bias test that includes short records (N = 512, about 6 periods), where a −0.057σ mean error (z = −2.54, not significant after family correction) was observed |

**Literature status.**
- DLMF 10.14.5, the Kapteyn-type bound |J_ν(νx)| ≤ x^ν exp(ν√(1 − x²))/(1 + √(1 − x²))^ν for ν ≥ 0 and
  0 < x ≤ 1, was read on the DLMF §10.14 page (https://dlmf.nist.gov/10.14) on 2026-12-01. It is also verified
  numerically against SciPy in the tests.
- The Kepler–Bessel series of feedback FM remains **verified numerically, primary source unconfirmed** (R22).
- The R_Hann derivation is elementary (§2.4.1) and was verified numerically. No literature source is claimed for
  this closed form.

### 2.10 Verification record (round 2)

**Base commit.** `1cef54d`.

**Commands.**
- Tests: `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_series.py` (57 passed, 1.61 s).
- Independence: `… -m pytest -q tests/analytic/test_reference_independence.py` (3 passed).
- Efficiency study: `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round2_estimator_efficiency.py` (103.5 s).

**Result provenance.** The result JSON was produced in the worktree before the commit that adds it: `git_head`
1cef54d, `worktree_clean` false, as in round 1. It is bound to the committed script by its SHA-256, `d92fb109…`.
The study is deterministic given the stated seed root, the library versions and the M1 source digest; a rerun on
this platform reproduces it.

## Round 3 (checkpoint 17)

**Authority.** Checkpoint 17 (`docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`),
§5 (M2.6): continue estimator covariance and uncertainty research; resolve effective degrees of freedom; investigate
non-coherent window selection; document confidence-interval limitations; preserve the accepted M1 estimator. The
integration authority decided CQ-2: the reference lives in a new module, `reference/estimators.py`, owned by M2.6. It
is the independent verification of the production M2.3 Stage B estimator `analysis/lines.py`.

**Amendment received during the round (integration authority).** `line_correlation` was first specified as the
largest |correlation| between any coefficient of line i and any coefficient of line j. That measure under-states
the dependence of two complex estimates, because their cross block is close to a scaled rotation, and it depends
on the frame origin. The pre-registration was amended, before any evaluation, to the **largest canonical
correlation**. That definition is implemented here (§3.2). The per-coefficient maximum is kept only as an option
labelled non-invariant.

**Branch.** `research/m2.6-round3`, worktree `/home/claude/wt/m2.6-r3`, from commit `c1638e8`.

**Status.** This round adds an independent reference module with its tests and two research scripts with their
results. It adds **no** production code: no `dsp_lab.analysis` or `dsp_lab.runner` code, no lab case and no
configuration. Stage B code was neither read nor imported, and the two modules do not import each other. The M1
estimator is unchanged; it was imported read-only, as the device under study, in one section of one script (D-8).
No other existing file was edited: not the contracts, `errors.py`, configurations, `TEST_INVENTORY.md`, the
registers, or the other reference modules.

### 3.1 Files

| File | Kind |
|---|---|
| `src/dsp_lab/reference/estimators.py` | new independent reference module (owner M2.6, CQ-2) |
| `tests/analytic/test_reference_estimators.py` | new: 76 tests |
| `scripts/research/m2_6/round3_dof.py` → `results/research/m2_6/round3_dof.json` | effective degrees of freedom (CQ-3), coverage, CI limitations; seed root 569177142998195345 |
| `results/research/m2_6/round3_dof_run1.log` | console output of run 1 (run 2 reproduces it and adds the post-hoc follow-up, §3.4.5) |
| `scripts/research/m2_6/round3_windows.py` → `results/research/m2_6/round3_windows.json` | non-coherent weighting selection (deterministic) |
| `docs/M2_6_IMPLEMENTATION_PLAN.md` | this section, appended |

### 3.2 `reference/estimators.py`: contents and exactness classes

**Conventions** (module docstring, binding for every function):
- *Signal model and coefficient order.* x[n] = Σ Re{c_k e^{j2πf_k n/fs}} + e[n], n = 0…N−1, in cosine phase (C3,
  C17). An interior line has the pair (a, b), c = a + jb, with columns cos θ and then −sin θ. DC has one column 1;
  Nyquist has one column (−1)ⁿ.
- *Frequencies.* Exact `Fraction` values in [0, fs/2]; duplicates are rejected.
- *Phase reduction.* θ_n = 2π((p·n) mod q)/q, computed in integers (P12).
- *Weights.* Midpoint convention w_n = w((n + ½)/N), fixed by checkpoint 17: rectangular; hann sin²(πt);
  blackman_harris4 with Harris (1978) coefficients as exact decimals; tukey(α), with α exact; kaiser(β). This is
  **not** the periodic n/N convention of `analysis/spectrum.py`, so explicit weight arrays are also accepted
  (CQ-11).
- *Imports.* NumPy, the standard library and `reference.convergence` only. Deterministic.

**Identities used** (each verified in the tests by brute-force N × N computation):
- Cov θ̂ = σ²M⁻¹SM⁻¹, with M = XᵀWX, S = XᵀW²X and G = XᵀX.
- With H = XM⁻¹XᵀW (an oblique projector) and a complete model, r = (I − H)e.
- E[rᵀr] = σ²(N − 2p + tr(VG)), with V = M⁻¹SM⁻¹.
- rᵀr/σ² = χ²_{N−2p} + Σ_{i≤p} λ_i χ²₁ exactly, with λ_i = eig(VG) ≥ 1 (eigenvalues of (I − H)ᵀ(I − H):
  p zeros, N − 2p ones, and λ).

| Public item | Content | Exactness (C10) | Second computation in the tests |
|---|---|---|---|
| `coefficient_layout`, `design_matrix(n, fs, freqs, *, origin=0)` | column order; X with exact integer phase reduction (Python integers when q ≥ 2³¹); `origin` rotates each line by 2πf·origin/fs (for convention tests; default C3) | exact phases; entries ≤ 2 × 10⁻¹⁶ absolute | `series.additive_samples` (first-octant reduction); a design written in the test with −sin columns; exact fractions at N = 2²⁰ and q > 2³¹ |
| `weights(name, n, **params)` | the five weightings above | exact definitions; float64 a few ulp (kaiser: `numpy.i0`, not certified) | direct formulas; `scipy.special.i0`; tukey(0) = rectangular and tukey(1) = hann; Σ hann² = 3N/8 |
| `wls_gram(…, power, method)` | G_{w^k} = Xᵀdiag(w^k)X **without forming X**. Cosine-sum weights: product-to-sum identities, then sums of Dirichlet kernels D_N(μ + m/N) at μ = ν_i ± ν_j, with exact rational angle reduction and exact rational coefficients of w^k. Other weights: `fourier_sum` (exact phases, `fsum`) | exact (closed form); entries ≤ about 8εN max\|w\|^k | direct XᵀWX, k = 0…3, 8 designs (relative ≤ 10⁻¹²) |
| `wls_covariance(…, method)` | σ²M⁻¹SM⁻¹ from closed-form Grams, then a p × p float64 sandwich. `exact_rational`: rectangular coherent designs in Fractions. Raises `ValueError` for unidentifiable designs, and `ReferenceNotConverged` when 8pκ(M)ε > 10⁻⁶ | exact; relative error ≤ about 8pκε; `exact_rational` exact | direct N × N sandwich (8 designs); a 50-digit Decimal sandwich at 10⁻³ bins spacing (κ > 10⁶: error within the stated 8pκε); exact `Fraction` diagonal |
| `wls_condition_number` | κ₂(M) | exact Gram; LAPACK eigenvalues | used as the tolerance scale |
| `wls_bias_matrix` | M⁻¹XᵀWX_u: the bias per unit coefficient of each unmodelled line | exact Gram | direct; identity block for a coincident line |
| `residual_distribution` → `ResidualLaw`; `residual_variance_denominator`; `effective_dof` | d = tr B, tr B², Satterthwaite ν = (tr B)²/tr B²; unweighted (Q = I) with the exact law (N − 2p ones plus λ_i), or weighted (Q = W) | exact identities; p × p float64 | brute-force B (7 designs × 2 residuals); eigenvalue multiset; Monte Carlo mean and variance of rᵀr and rᵀWr |
| `line_correlation(…, measure, origin)` | **canonical** (default): σ_max(L_i⁻¹V_ijL_j⁻ᵀ), V_ii = L_iL_iᵀ; `per_coefficient_max`, labelled not origin-invariant | exact covariance; Cholesky and SVD | cosines of the principal angles between the row spaces of B = M⁻¹XᵀW in R^N; origin invariance |
| `rice_cdf` | Poisson mixture of Erlang CDFs; Chernoff truncation below 10⁻³⁰⁰ | certified truncation; ≤ about 10⁻¹³ | `scipy.stats.rice`, `ncx2` (≤ 10⁻¹² on 216 points) |
| `delta_method_coverage` | exact coverage of \|ĉ\| ± zs under the isotropic Rice law | certified (as `rice_cdf`) | Rayleigh closed form at ρ = 0; SciPy |
| `amplitude_ci(a, b, cov, method)` → `AmplitudeInterval` | `delta` (flag `valid` = ρ̂ ≥ `DELTA_METHOD_MIN_SNR` = 3.0); `rice`, an exact Neyman inversion for isotropic known covariance (flag: anisotropy ≤ 10⁻³) | delta asymptotic; Rice exact | Neyman boundary test against `scipy.stats.rice.ppf`; Monte Carlo |
| `crb(…, amplitudes)`, `frequency_fit_covariance`, `efficiency_ratio` | known frequencies: σ²G⁻¹ (closed form). Unknown frequencies: Fisher information of [X, ∂/∂f_k] by direct summation with exact phases; the WLS sandwich with frequencies (round-2 R5.1, generalised) | known: exact; unknown: exact phases, float64 sums | Kay (1993, Ex. 3.14) real-tone CRB (2 × 10⁻³ at N = 4096); `reference.analytic.weighted_sine_fit_frequency_std_hz` unweighted and periodic Hann (≤ 10⁻⁹); round-2 R_Hann (≤ 5 × 10⁻⁴ at N = 16384) |

### 3.3 Tests

**Command.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_estimators.py tests/analytic/test_reference_independence.py`

**Environment.** Linux x86-64, CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1 (tests only), pytest 9.1.1, with
`filterwarnings = error`.

**Result.** **79 passed** (76 new, plus the 3 independence tests, which now also cover `estimators.py`), 0 failed, 0
skipped. 3.6 s wall-clock including interpreter start (budget 60 s); the slowest test takes 1.8 s (Rice Monte
Carlo). The full suite was not run, as instructed.

**Coverage (C13).** Every public function has unit tests, boundary tests and a second computation (§3.2).
- Boundaries tested:
  - N = 1 (DC only) and N = 2 (DC and Nyquist);
  - Nyquist with odd N;
  - blackman_harris4 at N = 8, where coefficient indices of w^k exceed N;
  - a coherent design: rectangular exact, hann against the direct sandwich;
  - two lines 2 bins apart, and 10⁻³ bins apart (κ > 10⁶);
  - 10⁻⁹ bins apart (`REFERENCE_NOT_CONVERGED`);
  - duplicates, f > fs/2, an empty list, p > N, a single positive weight, two positive weights for three
    coefficients;
  - a frame origin of 123 samples.
- Docstrings: every public callable states Units, Convention and Exactness (tested).
- Imports: an AST allow-list.
- Determinism.

**Monte Carlo spot checks.** Seed root 569177142998195345, streams SeedSequence(root, spawn_key = (1, k)) (§3.7).
- Covariance of θ̂ for hann with two lines 2 bins apart, T = 20 000: every variance ratio lies inside the χ² 99.9 %
  band [0.967, 1.034] (measured 0.979–1.007); correlations agree within 4.5 SE.
- E[rᵀr]: z = 0.28. Var[rᵀr] within 6 %. Both residual types tested.
- Amplitude intervals:
  - delta coverage at ρ = 0.5 and 4: the CP interval contains the exact prediction, and at ρ = 0.5 it excludes 0.95;
  - Rice intervals, 300 draws: binomial p > 0.001.

**Mutation tests.** Each monkeypatches a module helper, so the mutation runs through the real code path. The same
check passes for the correct code and fails for the mutant.

| Mutation (task list) | Helper patched | Check that catches it | Correct code | Mutant |
|---|---|---|---|---|
| sandwich replaced by σ²(XᵀWX)⁻¹ | `_sandwich` → inv(M) | direct-sandwich comparison (hann); Monte Carlo variance | 8.9 × 10⁻¹⁶ (tolerance 1.4 × 10⁻¹³); ratios 0.979–1.007 | 0.333; ratios 0.734–0.755 |
| sign of the b column flipped | `_b_column_phase` → −¼ turn (+sin) | Xθ against `series.additive_samples`; covariance against a design written in the test | 3.2 × 10⁻¹⁶; 1.9 × 10⁻¹⁵ | 1.23; 0.022 |
| DC and Nyquist given two coefficients | `_is_real_line` → False | layout plus DC variance Σw²/(Σw)² | passes | wrong layout; `ValueError` (zero column) |
| float phase instead of exact reduction at large n·p | `_reduced_angles` → float ν·n mod 1 | last 200 rows at N = 2²⁰ (int64 path) and q > 2³¹ (Python integers) against exact fractions, tolerance 10⁻¹³ | 8.5 × 10⁻¹⁶ | 3.3 × 10⁻¹⁰ |
| ν replaced by N − p for a weighted fit | `_residual_moments` → (N − p, N − p) | brute-force tr B and tr B² (hann, N = 32, p = 5); Monte Carlo of rᵀr | d = 29.502, ν = 26.139 (match) | 27 and 27; MC z = 48.5 |

### 3.4 Effective degrees of freedom (CQ-3)

#### 3.4.1 Results (derived here; verified by brute force and Monte Carlo)

For a **complete** model in **white Gaussian** noise, with p coefficients, weights w, M = XᵀWX, S = XᵀW²X, G = XᵀX
and V = M⁻¹SM⁻¹:

1. **Unbiased denominator** of the unweighted residual r = x − Xθ̂:
   > **d = N − 2p + tr(M⁻¹SM⁻¹G)**, so that E[rᵀr] = σ²d.

   d = N − p for 0/1 weights only; otherwise d > N − p.
2. **Exact law** (2p ≤ N), with the terms independent:
   > rᵀr/σ² = χ²_{N−2p} + Σ_{i=1}^{p} λ_i χ²₁, λ_i = eig(M⁻¹SM⁻¹G) ≥ 1.

   For an isolated interior line the λ_i tend to N Σw²/(Σw)², the ENBW in bins (hann 1.5, blackman_harris4
   2.0044). Hence for hann d ≈ N − p/2 and ν ≈ N − 5p/4.
3. **Satterthwaite:**
   > **ν = d²/(N − 2p + Σλ_i²)** = 2E[rᵀr]²/Var[rᵀr].
4. **Weighted residual** rᵀWr (not recommended):
   - d_W = Σw − tr(M⁻¹S);
   - ν_W = d_W²/(Σw² − 2tr(M⁻¹XᵀW³X) + tr((M⁻¹S)²)).
5. **θ̂ and r are dependent** unless the weights are 0/1: Cov(θ̂, r) = σ²(M⁻¹XᵀW − VXᵀ) ≠ 0. The t and F(2, ν)
   statistics are therefore approximate.
6. **Exact alternative** (the *augmented residual*). Project x onto the orthogonal complement of U = [X, WX].
   - The augmented residual r_a satisfies r_aᵀr_a/σ² ~ χ²_{N − rank U} exactly. It is **independent** of θ̂,
     because the rows of M⁻¹XᵀW lie in col(WX) ⊂ U.
   - So t_{N−rank U} and F(2, N − rank U) intervals are **exact**, for any weights.
   - rank U = p for rectangular weights and 2p for hann and blackman_harris4 in these designs. The cost is about
     p degrees of freedom.

**Accuracy of the two-moment (χ²_ν) approximation** against the exact law, by Imhof inversion, at the 2.5 % and
97.5 % quantiles. Design: DC plus three interior lines, p = 7.

| Weights | N | d | N − p | ν | weighted-residual ν/N | quantile error 2.5 % / 97.5 % | ‖Cov(r, z)‖² (dependence) |
|---|---|---|---|---|---|---|---|
| rectangular | 64 … 16384 | N − 7 | N − 7 | N − 7 | 0.891 … 1.000 | ≤ 2 × 10⁻¹¹ (exact) | 0 |
| hann | 64 | 60.500 | 57 | 55.639 | 0.583 | −1.4 × 10⁻³ / −7.0 × 10⁻⁴ | 0.517 |
| hann | 1024 | 1020.500 | 1017 | 1015.277 | 0.661 | −5.0 × 10⁻⁶ / −4.3 × 10⁻⁶ | 0.500 |
| hann | 16384 | 16380.500 | 16377 | 16375.252 | 0.666 | −1.9 × 10⁻⁸ / −1.8 × 10⁻⁸ | 0.500 |
| blackman_harris4 | 64 | 64.030 | 57 | 52.440 | 0.423 | −5.5 × 10⁻³ / −2.7 × 10⁻³ | 1.027 |
| blackman_harris4 | 1024 | 1024.030 | 1017 | 1010.130 | 0.494 | −2.6 × 10⁻⁵ / −2.3 × 10⁻⁵ | 1.005 |
| blackman_harris4 | 16384 | 16384.030 | 16377 | 16369.951 | 0.499 | −1.0 × 10⁻⁷ / −9.8 × 10⁻⁸ | 1.004 |

Using N − p in place of d over-estimates σ² by the factor d/(N − p): 1.061 (hann) and 1.123 (blackman_harris4) at
N = 64, falling to 1.0002 and 1.0004 at N = 16384. The weighted residual has far fewer degrees of freedom: about 2N/3
for hann and N/2 for blackman_harris4.

#### 3.4.2 Coverage (Monte Carlo; nominal 95 %; Clopper–Pearson 95 %)

**Design.**
- fs = 48 kHz; lines at ν = 0, 0.1337, 0.2711 and 0.41 (exact fractions); σ = 0.1; p = 7.
- Primary coefficient: a of line 2. Joint F region: (a, b) of line 2.
- Trials: T = 20 000 for N ≤ 1024 and 4000 for N ≥ 4096, on streams (2, 4, w, N, model).
- The "incomplete" model omits a line at ν = 0.4613 with |c| = 0.5. Those rows are **flagged INVALID**.
- Methods:
  - `t-sat`: σ̂² = rᵀr/d with t_ν (the proposed rule);
  - `N−p`: rᵀr/(N − p) with t_{N−p};
  - `aug`: the augmented exact construction;
  - `naive`: σ̂²M⁻¹ in place of the sandwich;
  - `oracle`: σ known.

| Weights, N | t-sat | N−p | aug | naive | oracle | F(2, ν) | F aug | χ²₂ oracle |
|---|---|---|---|---|---|---|---|---|
| rect 64 | 0.9496 | 0.9496 | 0.9496 | 0.9496 | 0.9487 | 0.9493 | 0.9493 | 0.9498 |
| rect 256 | 0.9481 | 0.9481 | 0.9481 | 0.9481 | 0.9482 | 0.9474 | 0.9474 | 0.9473 |
| rect 1024 | 0.9504 | 0.9504 | 0.9504 | 0.9504 | 0.9497 | 0.9519 | 0.9519 | 0.9526 |
| rect 4096 | 0.9515 | 0.9515 | 0.9515 | 0.9515 | 0.9497 | 0.9493 | 0.9493 | 0.9495 |
| rect 16384 | 0.9523 | 0.9523 | 0.9523 | 0.9523 | 0.9523 | 0.9487 | 0.9487 | 0.9493 |
| hann 64 | 0.9516 | **0.9570** | 0.9487 | **0.9775** | 0.9484 | 0.9520 | 0.9470 | *0.9463* |
| hann 256 | 0.9516 | **0.9532** | 0.9510 | **0.9767** | 0.9506 | 0.9513 | 0.9499 | 0.9500 |
| hann 1024 | 0.9496 | 0.9500 | 0.9495 | **0.9758** | 0.9496 | 0.9495 | 0.9492 | 0.9484 |
| hann 4096 | 0.9455 | 0.9463 | 0.9457 | **0.9732** | 0.9460 | 0.9463 | 0.9457 | 0.9465 |
| hann 16384 | 0.9475 | 0.9475 | 0.9475 | **0.9760** | 0.9475 | 0.9517 | 0.9517 | 0.9515 |
| BH4 64 | *0.9532* | **0.9639** | 0.9470 | **0.9809** | 0.9472 | *0.9567* | 0.9471 | 0.9493 |
| BH4 256 | *0.9543* | **0.9573** | 0.9530 | **0.9820** | *0.9534* | *0.9537* | 0.9518 | 0.9517 |
| BH4 1024 | 0.9486 | 0.9496 | 0.9485 | **0.9785** | 0.9486 | 0.9493 | 0.9490 | 0.9491 |
| BH4 4096 | 0.9440 | 0.9440 | 0.9440 | **0.9742** | 0.9445 | *0.9383* | *0.9383* | *0.9385* |
| BH4 16384 | 0.9497 | 0.9500 | 0.9497 | **0.9788** | 0.9497 | 0.9497 | 0.9497 | 0.9500 |
| every incomplete row (INVALID) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.547–0.959 per coefficient | 1.0000 | 1.0000 | 0.936–0.951 |

*Italic*: the per-cell CP interval excludes 0.95. **Bold**: also excluded under the family-wise Bonferroni CP over
the 15 complete cells, or a systematic effect predicted in advance (naive: 2Φ(z√(Σw/Σw²)) − 1 = 0.9764 for hann and
0.9792 for blackman_harris4).

**Reading of the table.**
- **Rectangular.** Every method coincides and covers nominally. The exceptions are the naive covariance, which is
  identical here, and the oracle.
- **The proposed rule (t-sat, F(2, ν)).** No complete cell excludes 0.95 under Bonferroni for t-sat. Per cell, two
  exclusions are both slight over-coverage (blackman_harris4 at N = 64 and 256).
  - The dependence of item 5 predicts a first-order excess of 2φ(z)·z·‖Cov(r, z)‖²(z² − 1)/(2d), derived here and
    not verified beyond this Monte Carlo.
  - Predicted against observed: blackman_harris4 at N = 64, 0.9552 against 0.9532; hann at N = 64, 0.9528 against
    0.9516 (0.9526 in the re-run). The excess is ≤ 0.0013 for N ≥ 256 and vanishes as 1/N.
  - F(2, ν) behaves the same way (blackman_harris4 at N = 64: 0.9567).
- **N − p.** Over-covers at small N: 0.9639 for blackman_harris4 at N = 64, and 0.9570 for hann. This is the
  σ̂² bias d/(N − p) of §3.4.1.
- **Naive σ̂²M⁻¹.** Over-covers in every weighted cell, as predicted (0.973–0.982).
- **Augmented exact construction.** No exclusion for t. For F there is one, the blackman_harris4 N = 4096 cell, which
  is discussed below together with the oracle.
- **Incomplete models.** σ̂² is inflated 13.5–15× by the unmodelled line, so every residual-based interval covers
  1.0000: valid but uninformative, as in round-2 finding E-5.
  - With σ known, the bias shows directly: rectangular at N = 64 covers line 3 (3.3 bins from the unmodelled line) at
    0.843 (a) and 0.547 (b).
  - Hann and blackman_harris4 suppress it at this separation (oracle 0.946–0.959).

#### 3.4.3 Exclusions by exact procedures, and the post-hoc follow-up (D-4b)

Three complete cells had an **exact** procedure (oracle t, oracle χ²₂, augmented t or F) whose CP interval excluded
0.95. By construction these procedures cover exactly 0.95, provided V = KKᵀ. After run 1, and stated as post hoc, every
such cell was re-run on fresh streams (2, 7, w, N) with T = 20 000.

| Cell | Run 1 (flag) | Re-run oracle t | Re-run χ²₂ oracle | Re-run t-sat |
|---|---|---|---|---|
| hann 64 | χ²₂ 0.9463 | 0.9486 [0.9454, 0.9516] | 0.9482 [0.9450, 0.9512] | 0.9526 |
| BH4 256 | oracle t 0.9534 | 0.9508 [0.9477, 0.9537] | 0.9500 [0.9469, 0.9530] | 0.9524 |
| BH4 4096 | χ²₂ 0.9385, F aug 0.9383 (T = 4000) | **0.9460 [0.9428, 0.9491]** | 0.9477 [0.9445, 0.9508] | 0.9462 |

**BH4 at N = 4096.** The primary oracle t is low again in the re-run (z ≈ −2.6), but the other six coefficients
cover 0.9487–0.9512. A defect was ruled out deterministically:
- the estimator matrix K used in the script satisfies KX = I to 3.6 × 10⁻¹⁵;
- KKᵀ equals the reference V to 5.5 × 10⁻¹⁵;
- the reference V equals the direct sandwich to 7.8 × 10⁻¹⁵.

The oracle interval is therefore exact. The low value is attributed to chance (two-sided p ≈ 0.009 for that one
coefficient, among the 21 per-coefficient oracle statistics of the three re-runs). No further re-runs were made, to avoid selecting on outcomes.

#### 3.4.4 Rule (proposed for C6, C8 and C18; a recommendation for the integration authority)

A **residual-based σ̂ is valid** only when all of the following hold:
1. **The model is complete.** Every component above the noise in the analysed band is modelled: DC, every in-band
   harmonic, predicted folds and images, and known spurs. The plan declares how this is checked; a residual-whiteness
   or residual-line search is the candidate (to be pre-registered).
2. **The noise is white** over the band, or has been whitened.
3. **The design is identifiable and conditioned.** The reference does not raise `REFERENCE_NOT_CONVERGED`, and the
   canonical correlation stays at or below the declared limit.
4. **N − 2p ≥ 50.** This is the smallest value tested here (N = 64, p = 7).

Then use:
- σ̂² = rᵀr/**d**, with d = N − 2p + tr(M⁻¹SM⁻¹G);
- the **sandwich** V = M⁻¹SM⁻¹;
- t_ν or F(2, ν) with the **Satterthwaite** ν = d²/(N − 2p + Σλ_i²). These are conservative by about 0.005 at
  N − 2p ≈ 50 with blackman_harris4, and exact for rectangular weights.
- Where exact small-sample coverage matters, use the **augmented residual**, with t and F on N − rank[X, WX].
- Never use the weighted residual rᵀWr: its ν is about 2N/3 for hann.
- Never use N − p, nor σ̂²(XᵀWX)⁻¹, for a weighted fit.

A **noise reference (C6) is required** when:
- the model may be incomplete (unknown spurs, unmodelled harmonics or images);
- the noise may be coloured (§3.6). Then use per-frequency noise from the reference, never one global σ̂;
- the residual dof are too few (N − 2p < 50 untested);
- the measurement is a tuning interval from the M1 default call (round-2 finding E-5, n_harmonics = 1 on harmonic
  signals).

### 3.5 Non-coherent window selection (known-frequency WLS; a recommendation, not a decision)

**Design.**
- Deterministic, from the reference.
- N = 4096; the modelled line near bin 1000 (ν ≈ 0.244), at positions δ ∈ {0, ¼, 0.37, ½} bin.
- Worst case over δ, and over the phase of the unmodelled line (largest singular value of its bias block).
- Midpoint weights.

| Weighting | W-1 var/var_rect (ENBW; N = 64, 256, 4096 equal to 4 digits) | W-1 unknown-f var/CRB (round-2 R) | W-2 bias envelope at d = 2 / 4 / 10 / 100 bins (dB re unmodelled level) | W-2 sidelobe decay (dB/oct, d = 50 → 400) | d for envelope ≤ −60 / −80 / −100 dB | W-3 canonical ρ ≤ 0.9 / ≤ 0.5 / ≤ 0.1 beyond (bins) | W-3 ρ at 1 bin; VIF at 1 bin; W-4 κ at 1 bin |
|---|---|---|---|---|---|---|---|
| rectangular | 1.0000 | 1.0000 | −17.9 / −23.0 / −30.3 / −49.3 | −5.7 | beyond 400 / beyond 400 / beyond 400 | 0.30 / 0.65 / 2.7 | 0.000; 1.00; 1.0 |
| tukey(0.25) | 1.1020 | 1.3190 | −18.3 / −22.9 / −49.2 / −111.6 | −17.8 | 16.9 / 40 / 80.8 | 0.30 / 0.70 / 2.95 | 0.098; 1.01; 1.32 |
| tukey(0.5) | 1.2222 | 1.6978 | −15.6 / −34.1 / −59.6 / −116.7 | −17.8 | 11.5 / 25 / 50 | 0.30 / 0.75 / 2.2 | 0.191; 1.03; 1.79 |
| hann | 1.5000 | 2.3430 | −31.5 / −48.6 / −71.1 / −130.1 | −17.8 | 6.75 / 14.6 / 25.9 | 0.35 / 0.80 / 2.5 | 0.286; 1.04; 3.0 |
| kaiser(8) | 1.6657 | 2.8168 | −22.3 / −66.4 / −75.8 / −94.8 | −5.7 | 3.1 / 16.9 / 160.8 | 0.35 / 0.85 / 2.7 | 0.338; 1.06; 3.67 |
| blackman_harris4 | 2.0044 | 4.6564 | −14.1 / −92.0 / −99.2 / −125.2 | −6.9 | 3.6 / 3.9 / 10.6 | 0.40 / 1.0 / 3.2 | 0.474; 1.22; 5.26 |

**Checks on these numbers.**
- The unknown-frequency ratios reproduce the round-2 values from continuous quadrature: 1.319, 1.698, 2.343
  and 4.656.
- The decays match the smoothness of each window:
  - −6 dB/oct where the window is discontinuous at its edges (rectangular, kaiser, blackman_harris4);
  - −18 dB/oct where it is C¹ (hann, tukey).
- The hann first sidelobe is −31.5 dB, which agrees with Harris (1978).
- At 0.25 bins every weighting gives ρ ≈ 0.90–0.96, with variance inflation from 5.3 (rectangular) to 11.7
  (blackman_harris4).
- Some VIF values are below 1 at 1.5–2 bins for tapers, for example 0.937 for blackman_harris4 at 2 bins. A
  non-BLUE estimator can lose variance when a regressor is added; this is not a defect.
- At N = 64 (lines near bin 16) the canonical ρ at 1, 2 and 4 bins is within 0.016 of the N = 4096 values.

**Recommendation per use case (for the integration authority).**

1. **All components modelled:** use **rectangular** (unweighted) least squares.
   - It is the BLUE and attains the CRB. Every taper costs its ENBW in variance: ×1.10 to ×2.00.
   - It also has the smallest canonical correlation between close lines: ρ ≤ 0.5 beyond 0.65 bins, against 0.80
     for hann and 1.0 for blackman_harris4.
   - It is valid only when the model is complete and the residual check passes. Its bias from anything unmodelled
     decays only 5.7 dB/octave (−30 dB at 10 bins).
2. **Unmodelled content expected:** choose the taper from the separation d of the nearest possible unmodelled line,
   and the tolerable bias relative to that line.
   - **Hann** is the moderate choice: variance ×1.5; ≤ −60 dB beyond 6.75 bins and ≤ −100 dB beyond 26 bins;
     18 dB/octave decay.
   - **blackman_harris4** when about −90 dB is needed from 4 bins (variance ×2.0).
   - kaiser(8) is strong close in (≤ −60 dB beyond 3.1 bins) but decays only 6 dB/octave, so it needs 161 bins to
     reach −100 dB.
   - Tukey windows keep the variance low (×1.10–1.22) but need 11–17 bins for −60 dB.
   - Rectangular is unsuitable here.
3. **Close lines:** model both lines.
   - The resolution limit for canonical ρ ≤ 0.9 is set mainly by the spacing: 0.30–0.40 bins for every weighting.
     Variance inflation and κ grow quickly below one bin.
   - Prefer rectangular when nothing else is unmodelled; otherwise hann.
   - Report a pair as not separately resolvable (`RESOLUTION_INSUFFICIENT`) when the canonical ρ exceeds the
     declared limit (0.9 proposed).

**Caveats.**
- One or two lines far from 0 and fs/2; near DC or Nyquist the image terms add bias and correlation.
- White noise only.
- The weighting is a trade-off of variance against bias. With a stated bias budget, the choice can be pre-registered
  per plan; this round does not make that choice.

### 3.6 Confidence-interval limitations (with numbers)

| Limitation | Effect at nominal 95 % | Source |
|---|---|---|
| **CRB used instead of the sandwich** (C18) | Known frequencies: var/CRB = ENBW, giving coverage 2Φ(z/√ENBW) − 1: hann **0.8905**, blackman_harris4 **0.8338**, kaiser(8) 0.8711, tukey(0.5) 0.9237. Unknown frequency (round 2): hann R = 2.3428, coverage **0.7996**, re-computed here as 2.34265 at N = 16384. The CRB is reported as an efficiency ratio, never as an interval | D-7, W-1 |
| **σ̂²(XᵀWX)⁻¹ instead of the sandwich** (non-white weighting) | Over-covers: predicted 0.9764 (hann), 0.9792 (blackman_harris4), 0.9786 (kaiser(8)), 0.9594 (tukey(0.5)); measured 0.973–0.982 in all ten weighted cells | D-4 |
| **N − p instead of d for weighted fits** | σ² over-estimated by d/(N − p): ×1.061 (hann) and ×1.123 (blackman_harris4) at N = 64; over-coverage 0.957 and 0.964 | D-1, D-4 |
| **Weighted residual rᵀWr** | Valid with d_W and ν_W, but ν_W/N is about 0.67 (hann) and 0.50 (blackman_harris4), against about 1 for rᵀr | D-1 |
| **θ̂–residual dependence** (weighted fits) | t and F(2, ν) are slightly conservative: +0.003 (hann) and +0.005 (blackman_harris4) at N = 64; ≤ 0.0013 for N ≥ 256. The augmented residual removes it exactly | D-3, D-4 |
| **Incomplete harmonic model** | σ̂² inflated 13.5–15× by one unmodelled line at \|c\| = 5σ (round 2: 7.33× from 7 unmodelled harmonics); coverage 1.0000 (uninformative). Bias with σ known: rectangular covers 0.547 at 3.3 bins (N = 64). The bias map is `wls_bias_matrix`; its decay per weighting is in §3.5. A complete model, or a noise reference plus a bias budget, is required | D-4, W-2 |
| **Short records** | Complete-model known-frequency WLS is exactly unbiased. Over the 15 complete cells the largest \|mean-error z\| is 1.92 for the primary coefficient, and 2.86 over all 105 coefficient means (consistent with no bias at that multiplicity). Small-N effects are confined to d and ν (§3.4.1). The round-2 short-record observation E-6 (M1 frequency estimator, N = 512, −0.057σ, z = −2.54) was re-tested on 20 000 fresh trials: mean error +0.00038 Hz (SE 0.00249), **z = +0.15**, +0.001σ, 0 failures. **E-6 is not reproduced**; it is consistent with chance. M1 source SHA-256 `d609a9fc…a38403`, unchanged | D-8 |
| **Low SNR (Rice)** | Exact coverage of the delta interval for \|c\|: 0.8535 at ρ = 0, below 0.945 for ρ < 0.74, over-covers up to 0.9625 at ρ = 2.0, within ±0.005 only for ρ ≥ 2.83. Monte Carlo (T = 20 000) agrees at ρ = 0, 1, 2, 3 and 5; at ρ = 0.5 the CP interval [0.9328, 0.9396] misses the exact 0.9326 by 0.0002 (one of six; chance at this multiplicity). \|ĉ\| is biased up by 1.26s at ρ = 0 and 0.26s at ρ = 2. The **Rice inversion** is exact for an isotropic known covariance (Neyman boundary test; Monte Carlo 0.9585 at ρ = 0.5 and 0.9410 at ρ = 2, CP intervals contain 0.95). `amplitude_ci` flags the delta method invalid below ρ̂ = 3. The Rice method is approximate under anisotropy (near DC or Nyquist, close lines) and with estimated σ (error O(1/ν)) | D-6 |
| **Coloured noise** | The white-noise interval has true variance / predicted variance ≈ PSD(f_line)/mean PSD (exact under AR(1), N = 1024). For φ = +0.9: DC line ratio 19.1, coverage **0.346**; interior lines over-cover (≥ 0.9995). For φ = −0.5: the line at ν = 0.41 has ratio 1.85, coverage **0.851** (Monte Carlo 0.8525 [0.841, 0.863]). Hann and rectangular agree within 2 % (for example 0.319 against 0.314). A per-frequency noise level from a reference (C6) is required. The degrees of freedom of that reference in coloured noise remain the open item of the contracts | D-5 |

### 3.7 Seed root

**569177142998195345** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³. The label is "DSP-LAB M2.6 research round 3
estimator reference and uncertainty (checkpoint 17; exploratory, not pre-registered)".

- **Streams:** SeedSequence(root, spawn_key = (1, k)) for the tests; (2, …) for `round3_dof.py`, recorded per
  section in the JSON. `round3_windows.py` uses no random numbers.
- **Refused roots, checked:** 2026120101, 2026120199, 2026120201, 2026120260, 202612039001, 6811335227627918038,
  8621589100574668733, 8688658170942165211, 0x4D325F35, 1309319215251134699, 20261202, 2026120401, 2026120402,
  2026120403, 424242, 515151 and 616161.
- The root is **spent** by this round and must be refused by pre-registered statistics.

### 3.8 Failed or repeated work (this round)

1. **Identifiability classification (module).** In the first test run, two lines 10⁻⁹ bins apart raised
   `ValueError` ("singular") rather than `REFERENCE_NOT_CONVERGED`.
   - Distinct frequencies in [0, fs/2] are always identifiable when p does not exceed the number of positive weights
     (Vandermonde). A non-positive computed eigenvalue is therefore float64 failure, not singularity.
   - Fixed: exact singularity (p > number of positive weights, or a zero column) raises `ValueError`; everything else
     raises `ReferenceNotConverged`. A test for the two-positive-weights case was added.
2. **A test constant (test bug).** The CRB test first used the complex-tone constant 12σ²/(A²N(N² − 1)), a factor
   of 2 too small for a real tone. The module agreed with the corrected Kay (1993, Example 3.14) form to 4 × 10⁻⁴.
   The test comment records it.
3. **`DELTA_METHOD_MIN_SNR` rationale corrected before commit.** The first draft stated that the delta coverage is
   "≥ 0.945 for ρ ≥ 3". The computed curve shows under-coverage only for ρ < 0.74 and over-coverage up to 0.9625.
   The value 3.0 stands, but on the criterion |coverage − 0.95| ≤ 0.005 for ρ ≥ 2.83.
4. **`line_correlation` redefined mid-round** by the integration-authority amendment (§ Amendment). It was
   implemented before any evaluation. The per-coefficient variant was kept and labelled, and an `origin` parameter
   was added to test invariance.
5. **`round3_dof.py`:**
   - an Imhof overflow at N = 16384 was found in a smoke test and fixed (exp(−·) form);
   - the coloured-noise Monte Carlo was moved from an uninformative configuration (predicted 0.9995) to φ = −0.5,
     ν = 0.41 (predicted 0.851) **before** the full run;
   - run 1 (90.5 s; log kept) was followed by run 2, which adds the post-hoc follow-up D-4b. Run 2 reproduces every
     run-1 line except wall times (checked by diff).
6. **`round3_windows.py`:**
   - The first draft placed an integer separation (d = 400) at the grid end, where rectangular and hann leakage
     vanish exactly; this corrupted the envelope and the fitted slopes (hann −29.6 instead of −18 dB/oct). Whole
     sidelobes are now sampled. It ran three times in total (scratch metrics, then two full runs); the second full
     run only changed how a level first reached inside the last sidelobe is reported (as beyond 400 bins).
   - Recommendation numbers were never hand-written: the text is generated from the computed metrics.

**Measured times** (single-threaded, shared 2-CPU machine):
- tests: 3.6 s;
- `round3_dof.py`: 90.5 s per run (two runs);
- `round3_windows.py`: 45.6 s and 43.1 s.

### 3.9 Contract questions for the integration authority (no contract edited)

| ID | Contract | Question or proposal |
|---|---|---|
| CQ-10 | M2.3 plan §5.3, C18 | §5.3 states Σ = σ²(XᵀX)⁻¹ and F(2, N − 2M) "with a window". For weighted LS, Σ must be the sandwich σ²M⁻¹SM⁻¹: σ²(XᵀWX)⁻¹ over-covers 0.976–0.982. The F denominator dof must be ν (or N − rank[X, WX] for the exact construction), and σ̂² = rᵀr/d. Proposal: amend §5.3 before Stage B pre-registration |
| CQ-11 | C5, C13 | The checkpoint-17 midpoint weights (n + ½)/N differ from the periodic n/N windows of `analysis/spectrum.py`. Stage B must declare its convention. The reference verifies either, because it accepts explicit arrays (exact Fourier-sum Gram). Confirm |
| CQ-12 | C6, C8 (CQ-3) | Adopt the §3.4.4 rule: d and ν as stated, or the augmented exact construction; never rᵀWr, N − p or σ̂²M⁻¹ for weighted fits; a noise reference when the model may be incomplete or the noise coloured |
| CQ-13 | C9 (P1), M2.3 R | `RESOLUTION_INSUFFICIENT` uses the **canonical** correlation (amendment) with the proposed limit 0.9. W-3 gives the spacing at which each weighting reaches it (0.30–0.40 bins at N = 4096). Confirm |
| CQ-14 | C9, C10 | `wls_covariance` raises `ReferenceNotConverged` (shared code) when 8pκ(M)ε > 10⁻⁶: the reference cannot vouch for its own accuracy for nearly coincident lines. Confirm that this use of the shared code is intended, distinct from `RESOLUTION_INSUFFICIENT` (a property of the estimator, not of the reference) |
| CQ-15 | R6 ST-3 (CQ-9) | E-6 is not reproduced (z = +0.15 on 20 000 fresh trials). Close CQ-9 as "no effect found"; keep short records in ST-3 for coverage of the design space only |
| CQ-16 | C8, gate | `DELTA_METHOD_MIN_SNR` = 3.0 (delta-method validity for \|c\|) is a reference constant derived from the exact coverage curve. If production uses a threshold, it is a gate constant under the integration authority (C11), not measurement configuration |
| CQ-17 | Open item (window) | §3.5 is offered as the evidence for the open item "window for non-coherent line estimation": rectangular with a complete model; hann or blackman_harris4 by bias budget otherwise. Decision for the integration authority and owner |

**Literature status.** The trace identities, the exact residual law, the augmented construction and the dependence
correction were derived here. They are elementary, verified numerically, and no literature source is claimed.
Sources cited:
- Satterthwaite's approximation (Satterthwaite 1946, *Biometrics Bulletin* 2(6):110–114);
- Imhof's inversion formula (Imhof 1961, *Biometrika* 48:419–426);
- the real-tone CRB (Kay 1993, *Fundamentals of Statistical Signal Processing: Estimation Theory*, Example 3.14);
- Harris (1978);
- Rice (1944).

None was re-verified online in this round.

### 3.10 Verification record (round 3)

**Base commit.** `c1638e8`.

**Commits.**
- `d33b839`: module and tests;
- `c50fefd`: scripts and results;
- the commit adding this section.

**Commands.**
- Tests: `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_estimators.py tests/analytic/test_reference_independence.py` (79 passed).
- `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round3_dof.py` (90.5 s).
- `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round3_windows.py` (43.1 s).

**Result provenance.** Both JSON files were produced in the worktree at `git_head` d33b839, with `worktree_clean`
false, before the commit that adds them, as in rounds 1 and 2. Each is bound to its committed script by SHA-256:
- `round3_dof.py`: `6102266501ca…`;
- `round3_windows.py`: `64e9341fce45…`.

Both are deterministic given the seed root, the library versions and, for D-8, the M1 source digest.

## Round 4 (checkpoint 18)

**Authority.** Checkpoint 18 (`docs/governance/reviews/2026-12-02_18_CONTINUED_ACCELERATED_PARALLEL_DEVELOPMENT.txt`),
§6 (M2.6): continue reference methods and uncertainty analysis; investigate coloured-noise covariance, the exact
residual projection, non-coherent window selection, effective degrees of freedom, low-SNR interval validity,
confidence-interval coverage, and detection under overlapping spectral components; preserve the accepted M1
estimator. §2 asks M2.3 to enforce the LIM-101 restrictions; §4.5 below gives concrete proposals for them.

**Branch.** `research/m2.6-round4`, worktree `/home/claude/wt/m2.6-r4`, from commit `25efbcf`.

**Status.** Exploratory research, **not pre-registered evidence**. This round adds reference functions (additions only;
every existing signature and behaviour of `reference/estimators.py` is unchanged), one test file, one research script
with its result and log, and this section. No production code (`analysis/*`, `runner/*`), configuration, contract,
register, `errors.py` or other workstream module was edited. The M1 estimator was neither modified nor imported.

### 4.1 Files

| File | Kind |
|---|---|
| `src/dsp_lab/reference/estimators.py` | additions (round-4 block at the end of the module) |
| `tests/analytic/test_reference_estimators_round4.py` | new: 34 tests, 8 mutations |
| `scripts/research/m2_6/round4_statistics.py` → `results/research/m2_6/round4_statistics.json` | sections C, A, W, V, L, D; seed root 6720007954351585845 |
| `results/research/m2_6/round4_statistics_run1.log` | console output of the single committed run |
| `docs/M2_6_IMPLEMENTATION_PLAN.md` | this section, appended |

### 4.2 Reference additions and exactness classes

Conventions are those of the module (C3 cosine phase, midpoint weights, exact phase reduction). σ = 1 unless stated.
B = M⁻¹XᵀW is the p × N estimator matrix; θ̂ = Bx.

| Public item | Content | Exactness (C10) | Second computation in the tests |
|---|---|---|---|
| `ar1_autocovariance`, `ar1_psd` | r[k] = s²φᵏ/(1 − φ²); S(ν) = s²/(1 − 2φcos2πν + φ²), ∫S = r[0] | exact closed forms | Yule–Walker recursion; `scipy.integrate.quad` of S; DTFT of r (400 lags) |
| `wls_covariance_coloured` | Cov θ̂ = BCBᵀ, C[n, m] = r[\|n − m\|], any stationary autocovariance | exact formula; float64 direct sums (≈ (N + 8pκ)ε) | `scipy.linalg.toeplitz` brute force (≤ 10⁻¹¹); white case equals `wls_covariance` (≤ 10⁻¹⁵); AR(1) Monte Carlo (χ² band) |
| `segment_reference_law` → `SegmentReferenceLaw` | per-line noise reference s² = Σ_s\|θ_s\|²/(kK) from K segments of a noise-only capture processed by the measurement's own estimator: exact mean tr Γ₀/k, exact variance (2/(kK)²)Σ_{s,t}‖Γ_{t−s}‖²_F including inter-segment correlation, Satterthwaite ν, anisotropy, adjacent-segment canonical correlation | exact moments; ν two-moment | brute-force covariance of all K segments (≤ 10⁻¹⁰); white on-bin case ν = 2K exactly; Monte Carlo with correlated segments |
| `augmented_residual_basis` → `AugmentedResidual`; `augmented_residual_sum_of_squares` | orthonormal basis of col[X, WX]; r_a = (I − QQᵀ)x; dof N − rank; numerical rank with an ambiguity guard (`ReferenceNotConverged` when a singular value lies within ×1000 of the threshold) | exact law (χ²_{N−rank}, independent of θ̂); float64 SVD | brute-force QR projector; B(I − QQᵀ) = 0 and (I − QQᵀ)[X, WX] = 0 (≤ 10⁻¹²); KS test against χ²; t coverage Monte Carlo |
| `interval_coverage_form` | eigenvalues of A = KᵀV⁻¹K − (kc/D)R such that the residual-based t or F region covers iff eᵀAe ≤ 0 (K = B_I, V = KKᵀ; R, D for r = (I − XB)x with D = d, or for the augmented residual) | exact representation, **including the θ̂–residual dependence** and with no Satterthwaite step | direct simulation of the actual interval procedure (40 000 trials) |
| `imhof_cdf` | P(Σλ_j Z_j² ≤ x) for any real λ (Imhof 1961): doubling panels with Gauss–Legendre 16/32/64, a-priori tail bound (2/m)U^{−m/2}Π\|λ\|^{−1/2}; panels limited to one period 4π/\|x\| for x ≠ 0; > 20 000 panels raise `ReferenceNotConverged` | converged with record (`ConvergenceRecord`) plus certified truncation | `scipy.stats.chi2` (≤ 10⁻¹⁰), `scipy.integrate.quad` of the same integral for an indefinite form, Monte Carlo |
| `phase_interval_coverage` | exact coverage of arg ĉ ± h(\|ĉ\|/s) for `delta` (z/r), `arcsin` (arcsin(z/r)) and `projected` (arcsin(R/r), R² the χ²₂ quantile), isotropic, s known; 2-D Gauss–Legendre with the kink split and r = kink + v² after it; r truncated to ρ ± 10 (mass ≤ 2e⁻⁵⁰) | converged with record (10⁻¹¹) plus certified truncation | Rayleigh quadrature at ρ = 0 (≤ 10⁻⁹); `scipy.integrate` double quadrature (≤ 10⁻⁸); Monte Carlo (CP 99.9 %) |
| `phase_ci` → `PhaseInterval`; `PHASE_DELTA_MIN_SNR` = 5.5; `PHASE_ARCSIN_MIN_SNR` = 1.1 | `delta`, `arcsin` (delta half-width through arcsin; recommended) and `projected` (exact, conservative) phase intervals with validity flags | delta, arcsin asymptotic; projected exact (conservative) | threshold re-derived on a 0.01 grid in the tests |
| `select_weighting` → `WeightingDecision`; `MAX_BIAS_RATIO` = 0.2; `WEIGHTING_CANDIDATES` | minimum-variance weighting subject to worst-case \|bias\| ≤ 0.2 sd for every coefficient of the line, from the given possible unmodelled components (frequency, amplitude/σ) | exact for one component; certified upper bound (triangle inequality) for several | brute-force bias over 3600 phases from N × N matrices (≤ 10⁻⁵ relative: phase grid); coverage Monte Carlo |
| `detection_probability` → `DetectionProbability` | P(T > χ²_{k,1−α/M}) of the C19 statistic T = θ̂_IᵀΣ_II⁻¹θ̂_I, σ known, with given amplitudes and optional unmodelled components | exact (certified noncentral χ²₂ CDF via `rice_cdf`; normal for k = 1) | `scipy.stats.ncx2` (≤ 10⁻¹²); closed form at DC; Monte Carlo of Pd and of the false-alarm rate with an unmodelled line |

**Derivations used.**
- *Coloured noise:* θ̂ − θ = Be, so Cov θ̂ = BCBᵀ exactly for any noise covariance C (the white sandwich is σ²BBᵀ).
- *Segment reference:* θ_s = B_I e_s for segment s; the segments' estimates are jointly Gaussian with blocks
  Γ_{t−s} = B_I C_{(t−s)S} B_Iᵀ, where C_D[n, m] = r[\|n − m − D\|]. The variance of the quadratic form s² follows as
  2 tr((AΣ_z)²) with A = I/(kK).
- *Augmented residual:* the rows of B lie in col(WX) ⊂ col U, so B(I − P_U) = 0. Hence r_a = (I − P_U)e is independent
  of θ̂ and r_aᵀr_a/σ² ~ χ²_{N − rank U} for any weights.
- *Exact coverage:* with e ~ N(0, σ²I) and σ̂² = eᵀRe/D, the event (θ̂ − θ)_Iᵀ(σ̂²V)⁻¹(θ̂ − θ)_I ≤ kc is
  eᵀ(KᵀV⁻¹K − (kc/D)R)e ≤ 0, a quadratic form in Gaussian variables whose law Imhof's formula inverts.

### 4.3 Tests

**Command.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q tests/analytic/test_reference_estimators_round4.py tests/analytic/test_reference_estimators.py tests/analytic/test_reference_independence.py`

**Result.** **113 passed** (34 new, 76 round-3, 3 independence), 0 failed, 0 skipped, in about 5.5 s (the round-3
docstring test now also covers every round-4 public item; the AST import allow-list still holds: the module imports
only `reference.convergence` besides NumPy and the standard library). The full suite was not run.

**Mutation tests** (each monkeypatches a module helper; the same check passes for the correct code and fails for the
mutant):

| Mutation | Helper patched | Check that catches it | Correct code | Mutant |
|---|---|---|---|---|
| coloured covariance replaced by the white one | `_lagged_apply` → r[0]·Y | Toeplitz brute force (tolerance 10⁻¹¹) | 1.1 × 10⁻¹⁵ | 0.46 |
| inter-segment correlation ignored | `_segment_cross_blocks` → Γ_D = 0 for D ≠ 0 | brute-force variance (10⁻¹⁰) | 2.4 × 10⁻¹⁵ | −6.6 × 10⁻⁴ |
| augmented basis built from X only | `_augmented_matrix` → X | max\|B(I − QQᵀ)\| (10⁻¹²) | 8.7 × 10⁻¹⁷ | 0.032 |
| denominator N − p instead of d | `_residual_operator` → D = N − p | exact coverage against direct simulation (CP 99.9 %, 40 000 trials, observed 0.9555) | 0.95557 | 0.96424 |
| sign of x in Imhof's phase | `_imhof_integrand` → −x | χ²₁₀ CDF at 12 (10⁻⁹) | 1.2 × 10⁻¹⁴ | 0.71 |
| phase half-width halved | `_phase_half_width` × ½ | Monte Carlo at ρ = 2 (CP 99.9 %, observed 0.9104) | 0.91105 | 0.63298 |
| worst-case bias from one column only | `_worst_case_bias` → \|B_{i,a}\| | brute force over 3600 phases (10⁻⁵) | 7 × 10⁻⁸ to 1 × 10⁻⁷ | −0.22 |
| conditional (information) block instead of the marginal sandwich block | `_line_covariance_block` → (V⁻¹)_II⁻¹ | noncentrality against brute force (10⁻⁸) | 2.7 × 10⁻¹⁵ | 7.06 |

### 4.4 Investigations (exploratory; `results/research/m2_6/round4_statistics.json`)

Monte Carlo sizes and standard errors are given with each number; every Monte Carlo stream is
SeedSequence(6720007954351585845, spawn_key = (2, section, …)), recorded per entry in the JSON.

#### C. Coloured-noise covariance

**Question.** Under a known coloured noise covariance, how wrong is the white-noise covariance σ²BBᵀ (σ² = r[0], the
true variance)? Is PSD(line)/mean PSD an adequate description? What per-frequency noise reference is practical, with
what dof and validity limits?

**Method.** `wls_covariance_coloured` (exact BCBᵀ) against `wls_covariance` for AR(1) φ ∈ {±0.5, ±0.9, 0.99}; N = 256
and 4096; rectangular, hann and blackman_harris4; lines at ν = 0.001, 0.0327 (8.37 bins at N = 256), 0.1337, 0.2711,
0.41 and DC. Coverage of the white interval with σ known: 2Φ(z/√ratio) − 1 (exact).

**Results.**
- The ratio true/white is large. AR(1) φ = +0.9 with hann gives 4.00 at the 8.37-bin line (coverage of the white
  interval **0.673**) and 16.9–19.0 at DC (coverage **0.347–0.366**; rectangular at N = 256: 15.4, 0.382). Lines
  where the PSD is below the mean over-cover (0.98–1.0). φ = −0.5 at ν = 0.41: ratio 1.849, coverage **0.8505**.
- **The PSD rule** (ratio ≈ S(ν)/r[0]) holds only for tapered weights away from DC and fs/2. Over every AR(1) case,
  for lines at least 4 bins from 0 and fs/2, the worst relative error is:
  - hann: 1.5 % at N = 256, 0.06 % at N = 4096;
  - blackman_harris4: 2.7 % and 0.1 %;
  - **rectangular: 35 % at N = 256 and 4.1 % at N = 4096.** Its sidelobes leak the PSD peak into low-PSD lines: φ = 0.99
    at ν = 0.41 gives 0.00737 against the rule's 0.00545.
- Near DC the rule fails for every weighting at short N, because the PSD varies across the main lobe: φ = 0.99, hann,
  N = 256, DC: exact ratio **18.1** against the rule's 199.
- **Segment reference** (`segment_reference_law`). The measurement's own estimator applied to K segments of a
  noise-only capture estimates BCBᵀ in expectation for **any** stationary PSD.
  - For hann and lines at least 4 bins from 0 and fs/2: ν/(2K) ≥ 0.9999999 for every φ up to 0.99, and the adjacent
    segments' canonical correlation is ≤ 2.9 × 10⁻⁶.
  - For rectangular: ν/(2K) ≥ 0.978, with adjacent correlation up to 0.35 (φ = 0.99, near DC).
  - Close to DC (ν = 0.001: 0.26 bins at N = 256) the 2 × 2 block is strongly anisotropic (λ_max/λ_min − 1 = 9–28).
    The scalar estimator's ν then falls to 17–19 of 32 (K = 16).
- **Monte Carlo** (T = 3000; hann; N = 256; φ = +0.9; coefficient a of the 8.37-bin line; K = 8 reference segments
  following the measurement):

  | Interval | Coverage | MC SE |
  |---|---|---|
  | white z interval, σ known (predicted 0.6727) | 0.6763 | 0.0085 |
  | t_ν interval with the segment reference (ν = 16.0) | **0.9507** | 0.0040 |
  | Hotelling region from the 2 × 2 sample covariance, F(2, K − 1) | **0.9533** | 0.0039 |

**Answer.** The white covariance is wrong by the factor printed in the JSON per line. The PSD/mean-PSD description is
adequate (≤ 1.5 %) only for hann or blackman_harris4, N ≥ 256, and lines ≥ 4 bins from 0 and fs/2. It is **not**
adequate for rectangular weights once the PSD dynamic range exceeds about 20 dB (N = 256: ≤ 1 % at a 9.5 dB range,
7 % at 25.6 dB, 35 % at 46 dB), nor near DC and Nyquist.

The practical per-frequency reference is the **same-estimator segment reference**:
- The same N, frequencies and weights as the measurement; K non-overlapping segments of a noise-only capture.
- Its dof come from `segment_reference_law`. They equal 2K per interior line (K at DC and Nyquist) when the block is
  isotropic and the segments are independent.
- Validity limits:
  - stationarity between the reference and the measurement;
  - anisotropy ≤ 0.05, otherwise use the 2 × 2 sample covariance (Hotelling, F(2, K − 1), exact under independence);
  - adjacent-segment correlation ≤ 0.05, otherwise leave gaps between segments (the `stride` parameter);
  - K ≥ 8 (ν ≥ 16).

This answers the open item "degrees of freedom of the reference-based noise estimate in coloured noise". The answer
is for Gaussian stationary noise; non-stationary noise is not covered.

#### A. Exact residual projection

**Question.** Is the residual on the complement of U = [X, WX] exactly χ²_{N−rank} and independent of θ̂ for any
weights? What does it cost against the Satterthwaite route?

**Results.**
- **Rank.** Rectangular: p, with a singular-value gap of 2–5 × 10¹⁵. Hann, blackman_harris4 and kaiser(8): 2p for the
  4-line design at N = 32…1024. A boundary test found an exact dependence at N = 10: hann gives rank 9 < 2p = 10. The
  numerical rank is therefore computed, never assumed.
- **Exactness, brute force.** Over 16 designs, max\|B(I − QQᵀ)\| = 2.7 × 10⁻¹⁶ and max\|(I − QQᵀ)U\| = 1.3 × 10⁻¹⁴.
- **Exactness, Imhof.** The coverage of the augmented t and F(2, N − rank) procedures is 0.95 to 1.4 × 10⁻¹³
  (hann and blackman_harris4, N = 24…114).
- **Monte Carlo** (N = 64, dof 50, T = 20 000; SE ≈ 0.0015):

  | Weights | KS p (χ²) | max \|corr(r_aᵀr_a, θ̂_i²)\| (4.5 SE = 0.032) | t coverage | F coverage |
  |---|---|---|---|---|
  | hann | 0.22 | 0.012 | 0.9495 | 0.9496 |
  | blackman_harris4 | 0.019 | 0.015 | 0.9521 | 0.9502 |

- **Power cost** against Satterthwaite (p = 7). The cost comes from dof: N − 2p against ν ≈ N − 5p/4 (hann).
  - Expected length of the t interval, augmented over Satterthwaite: 1.042 (hann) and 1.037 (blackman_harris4) at
    N − 2p = 10; 1.012 and 1.008 at 20; 1.002 and 1.001 at 50; ≤ 1.0005 from 100.
  - Pd of the F(2, ·) test at the noncentrality giving Pd = 0.9 with σ known (α = 0.01), Satterthwaite / augmented:
    0.761 / 0.653 at N − 2p = 10; 0.822 / 0.794 at 20; 0.867 / 0.863 at 50; 0.883 / 0.882 at 100. The Satterthwaite
    value uses the approximate law F(2, ν).

**Answer.** The projection is exact for any weights; it was verified to rounding by brute force and Imhof, and
confirmed by Monte Carlo. Its cost is negligible from N − 2p ≥ 50 (≤ 0.2 % interval length, ≤ 0.004 in Pd), small at
20 (1.2 %, 0.03) and material at 10 (4 %, 0.11).

#### W. Non-coherent weighting: decision rule

**Rule (proposal for the open item, CQ-17).**
- *Inputs:*
  - d, the smallest spacing in bins between the line and any possibly present unmodelled component;
  - q, its largest possible amplitude in units of the rectangular coefficient standard deviation,
    q = \|c_u\|/(σ√(2/N)), in dB.
- *Admissibility:* a weighting w is admissible when g_w(d)·q/√VR_w ≤ 0.2. Here g_w is the round-3 bias envelope (worst
  over position and phase, maximum over spacings ≥ d) and VR_w is the variance ratio against rectangular. The bound
  is a worst-case bias of 0.2 sd, which keeps a nominal 95 % interval ≥ 0.9454 and the false-alarm rate ≤ 1.19α at
  α = 0.01 (D-5).
- *Choice:* the admissible weighting with the smallest VR_w.
- *If none is admissible:* model the component, or withhold the measurement.
- `select_weighting` implements the rule exactly for stated components.

**Trade-off** (largest admissible q in dB, N = 4096):

| d (bins) | rectangular (VR 1.00) | tukey(0.25) (1.10) | tukey(0.5) (1.22) | hann (1.50) | kaiser(8) (1.67) | blackman_harris4 (2.00) |
|---|---|---|---|---|---|---|
| 2 | 3.9 | 4.8 | 2.5 | 19.3 | 10.5 | 3.2 |
| 4 | 9.0 | 9.4 | 21.0 | 36.4 | 54.6 | 81.1 |
| 10 | 16.3 | 35.6 | 46.5 | 58.9 | 64.0 | 88.3 |
| 30 | 26.0 | 62.1 | 74.2 | 88.4 | 73.7 | 109.2 |
| 100 | 35.4 | 98.0 | 103.6 | 117.9 | 83.0 | 114.3 |

**Choices of the rule.** Every cell for d ∈ {1.5, …, 200} and q ∈ {−20, …, 120} dB is in the JSON. Examples:
- q = −20 dB: rectangular everywhere; q = 0 dB: rectangular from 2 bins (tukey(0.25) at 1.5).
- q = 20 dB: none at 1.5–2 bins; hann at 3; tukey(0.5) at 4–6; tukey(0.25) at 8–10; rectangular from 15.
- q = 60 dB: none below 4 bins; blackman_harris4 at 4–6; kaiser(8) at 8–10; hann at 15; tukey from 20.
- q = 100 dB: none below 15 bins; blackman_harris4 at 15–50; tukey(0.5) at 100; tukey(0.25) at 200.

**Spot check.** `select_weighting` at N = 4096 (worst over 4 positions and spacings d + j/8) reproduces the round-3
envelope to 0.1 dB at d = 4 and 10 for rectangular, hann and blackman_harris4.

**Caveats.** White noise; one line far from 0 and fs/2; N = 4096 envelope (round 3 found the canonical ρ within 0.016
at N = 64). Since C19 offers only rectangular and hann, the rule restricted to those two is: rectangular when
q ≤ g_rect(d)⁻¹·0.2, otherwise hann when admissible, otherwise model or withhold.

#### V. Effective degrees of freedom at small N − 2p

**Question.** Where does N − 2p ≥ 50 come from, is 50 justified, and what are the errors at 20, 50 and 100?

**Origin.** Round 3 (§3.4.4, item 4) took 50 as the smallest value tested by Monte Carlo (N = 64, p = 7). It was a
tested point, not a derived bound.

**Method.** Exact coverage of the Satterthwaite route (σ̂² = rᵀr/d, t_ν and F(2, ν)) by `interval_coverage_form` and
Imhof, **including** the θ̂–residual dependence, for every coefficient. Designs: p = 2 (one line), 7 (DC + 3 lines) and
15 (DC + 7 lines); hann, blackman_harris4 and kaiser(8); N − 2p ∈ {10, 20, 30, 50, 100, 200}. Deterministic.

**Results** (largest coverage error over coefficients; **every** error is over-coverage, conservative):

| Weights | p | t: N − 2p = 20 / 50 / 100 | F(2, ν): 20 / 50 / 100 | Satterthwaite CDF error at the 2.5 % quantile, 50 | N − p misused (t): 50 |
|---|---|---|---|---|---|
| hann | 2 | +0.0074 / +0.0031 / +0.0016 | +0.0107 / +0.0052 / +0.0028 | −1.5 × 10⁻⁴ | 0.0010 |
| hann | 7 | +0.0054 / +0.0027 / +0.0015 | +0.0085 / +0.0046 / +0.0026 | −3.8 × 10⁻⁴ | 0.0045 |
| hann | 15 | +0.0042 / +0.0027 / +0.0014 | +0.0050 / +0.0043 / +0.0024 | −6.6 × 10⁻⁴ | 0.0114 |
| blackman_harris4 | 2 | +0.0137 / +0.0061 / +0.0031 | +0.0203 / +0.0103 / +0.0056 | −7.0 × 10⁻⁴ | 0.0017 |
| blackman_harris4 | 7 | +0.0097 / +0.0052 / +0.0029 | +0.0155 / +0.0089 / +0.0051 | −1.4 × 10⁻³ | 0.0095 |
| blackman_harris4 | 15 | +0.0072 / +0.0045 / +0.0026 | +0.0104 / +0.0076 / +0.0045 | −1.9 × 10⁻³ | 0.0233 |
| kaiser(8) | 7 | +0.0069 / +0.0035 / +0.0020 | +0.0109 / +0.0061 / +0.0034 | −6.6 × 10⁻⁴ | 0.0061 |

**Reading.**
- The Satterthwaite χ²_ν approximation itself is accurate: CDF errors ≤ 2 × 10⁻³ at N − 2p = 50.
- The over-coverage comes almost entirely from the θ̂–residual dependence (round-3 item 5). Its sign is conservative:
  false-alarm rates below nominal and slightly wider intervals.
- Smallest tested N − 2p with every t **and** F coverage within ±0.005:
  - hann: 50 for p ≥ 7, 100 for p = 2;
  - kaiser(8): 100;
  - blackman_harris4: 100 (p = 15) or 200 (p ≤ 7).
- For t intervals alone, hann is within +0.0031 from 50 for every tested p.
- Rectangular weights are exact for any N − p ≥ 1.

**Answer.**
- For C19 (rectangular and hann), **50 is justified as a conservative-side limit for t intervals**: t error
  ≤ +0.003 and F error ≤ +0.005 (p = 2: +0.0052).
- 50 is **not** sufficient for ±0.005 accuracy with blackman_harris4 or kaiser(8): it needs 100–200.
- At N − 2p = 20 the hann errors are +0.004 to +0.011 (still conservative); at 10, up to +0.016 (hann) and +0.028
  (blackman_harris4, F).
- The rule should be expressed on N − 2p (or N − rank[X, WX]), **not** on N. `min_samples` = 64 does not ensure
  N − 2p ≥ 50 once p > 7.

#### L. Low-SNR interval validity and coverage maps

**Question.** What are the coverage maps against the true SNR ρ = |c|/s (s the per-component standard deviation), and
from what SNR is each interval within 0.95 ± 0.005?

**Amplitude** (ρ grid step 0.1; σ̂² ~ σ²χ²_ν/ν independent of ĉ; quadrature over σ̂ with 96 Gauss–Legendre nodes):

| Interval | min coverage (at ρ) | max | within ±0.005 for ρ ≥ |
|---|---|---|---|
| delta, s known | 0.8535 (0) | 0.9625 | 2.9 (2.83 on a 0.01 grid, round 3) |
| delta with t_ν, ν = 100 / 50 / 20 | 0.8549 / 0.8563 / 0.8603 (0) | 0.962 | 2.9 / 2.8 / 2.8 |
| Rice inversion, s known | 0.9500 for every ρ > 0; 0.975 at ρ = 0 (proof: F(R; ρ) ~ U(0, 1) and the lower clip at 0 never excludes ρ > 0) | 0.975 | every ρ > 0 |
| Rice inversion with s = σ̂, ν = 100 | 0.9466 (0.1) | 0.9715 | ρ > 0 |
| Rice inversion with s = σ̂, ν = 50 | 0.9431 (0.1) | 0.968 | never on the whole grid (0.9444 at ρ = 10) |
| Rice inversion with s = σ̂, ν = 20 | 0.9320 (0.1) | 0.957 | never (0.936 at ρ = 10) |

- **Monte Carlo of the Rice inversion** (T = 40 000; SE 0.0011; streams (2, 3, 1)):

  | ρ | s known | ν = 20 |
  |---|---|---|
  | 0.5 | 0.9518 (pred. 0.9500) | 0.9366 (pred. 0.9353) |
  | 2 | 0.9492 (pred. 0.9500) | 0.9385 (pred. 0.9370) |

  Every CP interval contains the prediction.
- **Anisotropy**: Rice inversion with the mean eigenvalue, Monte Carlo T = 40 000, worst of two phases:

  | Anisotropy | ρ = 1 | ρ = 3 |
  |---|---|---|
  | 0.1 | 0.9483 | 0.9436 |
  | 0.5 | 0.9415 | 0.9262 |
  | 2 | 0.9258 | 0.8919 |

  The existing flag (anisotropy ≤ 10⁻³) stays; no evidence supports loosening it.

**Phase** (exact, `phase_interval_coverage`, grid 0.05):

| Interval | coverage at ρ = 0 / 1 / 2 / 3 / 5 | within ±0.005 for ρ ≥ |
|---|---|---|
| delta: arg ĉ ± z s/\|ĉ\| | 0.5934 / 0.8270 / 0.9110 / 0.9334 / 0.9441 (approaches 0.95 from below; 0.9485 at 10) | **5.44** (0.01 grid) |
| arcsin: arg ĉ ± arcsin(z s/\|ĉ\|) | 0.9017 / 0.9448 / 0.9497 / 0.9500 / 0.9500 | **1.02** (0.01 grid) |
| projected χ²₂ disk | 0.9678 … 0.9856 (≥ 0.95 always; 0.9856 limit) | never (conservative by up to 0.036) |

**Answer.**
- Amplitude:
  - the delta method is valid from ρ ≈ 2.9, whether σ is known or estimated;
  - the Rice inversion is exact for known isotropic σ;
  - with residual σ̂ the Rice inversion needs ν ≥ 100 (or a σ from a reference with ν ≥ 100), and is otherwise
    anti-conservative by up to 0.018 (ν = 20).
- Phase:
  - the delta interval under-covers far longer than the amplitude interval: it is valid only from ρ ≈ 5.44, and covers
    0.933 at ρ = 3, which the current `low_snr_ratio` = 3.0 does not flag;
  - the arcsin form costs nothing at high SNR and is valid from ρ ≈ 1.02. It is recommended.

#### D. Detection under overlapping components

**Design.** N = 256; line 0 at 60.37 bins; C19 statistic; σ known unless stated; α = 0.01 family-wise over M = 2 lines
(0.005 per line), or M = 1 in D-3.

**D-1. Both lines modelled** (spacing found by bisection on the canonical ρ):

| ρ | spacing rect / hann (bins) | false alarm (exact) | Pd at the isolated-Pd-0.9 amplitude | SNR increase to restore Pd 0.9 |
|---|---|---|---|---|
| 0.5 | 0.606 / 0.778 | 0.0050 | 0.764 / 0.779 | ×1.32 / ×1.29 (1.2 / 1.1 dB) |
| 0.7 | 0.451 / 0.571 | 0.0050 | 0.525 / 0.533 | 2.9 / 2.8 dB |
| 0.8 | 0.361 / 0.455 | 0.0050 | 0.333 / 0.337 | 4.4 dB |
| 0.9 | 0.251 / 0.315 | 0.0050 | 0.129 / 0.130 | 7.2 dB |
| 0.95 | 0.176 / 0.220 | 0.0050 | 0.050 / 0.050 | 10.1 dB |

- **Null law.** With both lines modelled, the false-alarm rate is exactly nominal at every ρ < 1, because the sandwich
  block is the exact marginal covariance.
- **Power.** The noncentrality falls by 1 − ρ²: ×5.26 at 0.9 and ×10.2 at 0.95, matching 1/(1 − ρ²) = 5.26 and 10.26.
- **Residual σ̂, F(2, ν).** Hann, ρ = 0.95, T = 20 000: false alarm 0.0047 (SE 0.0005; CP [0.0038, 0.0057]); Pd
  0.0491 against 0.0505 with σ known.
- **Neighbour's modelled frequency in error by ε.** The component is at f₁ + ε while the model uses f₁, and line 0 is
  absent. Worst false-alarm rate over 8 phases (nominal 0.005):

  | Weights | ε = 0.001 bin | ε = 0.01 bin | ε = 0.05 bin |
  |---|---|---|---|
  | rectangular | 0.0053–0.0054 at q = 40 dB; **0.07–0.11** at 60 dB | **0.07–0.11** at 40 dB; 1.0 at 60 dB | 0.015–0.019 at 20 dB; 1.0 at 40 dB |
  | hann | 0.0051–0.0052 at 40 dB; **0.021–0.033** at 60 dB | **0.021–0.033** at 40 dB; 1.0 at 60 dB | 0.008–0.010 at 20 dB; 0.93–1.0 at 40 dB |

  The rates rise slightly with ρ, but are already present at ρ = 0.5.

**D-3. One unmodelled neighbour** (absent line 0, one test, α = 0.01; worst over 8 phases and the spacings
d, d + 1/8, …, d + 7/8):

| Weights | q = 20 dB, d = 1 / 2 / 4 / 8 / 16 | q = 40 dB | q = 60 dB |
|---|---|---|---|
| rectangular | 0.248 / 0.069 / 0.024 / 0.014 / 0.011 | 1 / 1 / 1 / 0.861 / 0.260 | 1 at every d ≤ 16 |
| hann | 0.883 / 0.011 / 0.010 / 0.010 / 0.010 | 1 / 0.255 / 0.012 / 0.010 / 0.010 | 1 / 1 / 0.563 / 0.014 / 0.010 |
| blackman_harris4 | 0.972 / 0.081 / 0.010 / … | 1 / 1 / 0.010 / … | 1 / 1 / 0.010 / … |

- **Integer spacings alone hide the leakage** of rectangular and hann: the first version of this table, before the
  final run, showed 0.010 at integer d for rectangular.
- **Monte Carlo** (hann, 1.5 bins, q = 20 dB, worst phase, T = 20 000): 0.0817 (SE 0.0019) against the exact 0.0806.
- **D-5.** The weighting-rule budget (bias ≤ 0.2 sd per coefficient, hence λ ≤ 0.08 for an uncorrelated 2 × 2
  block) gives a false-alarm rate ≤ 0.0119 at α = 0.01. Pfa = 2α needs λ = 0.386.

**Answer: where detection must be withheld.**
1. **Correlated modelled lines.** The null law is exact, so ρ itself does not invalidate the false-alarm rate. The
   reasons to withhold above ρ = 0.9 are:
   - power: 7.2 dB lost at 0.9, 10.1 dB at 0.95;
   - sensitivity to the neighbour's frequency error.
   Withhold (or report `not_separately_resolvable`) when ρ > 0.9, which confirms the configured value.
2. **Frequency uncertainty of a modelled neighbour.** Independently of ρ, detection must be withheld when the worst-case
   false alarm from a stated frequency uncertainty ε of a nearby strong line exceeds 2α/M. For hann pairs at
   ρ ≥ 0.5 (spacing ≤ 0.78 bins), ε = 0.01 bin at q = 40 dB already gives 0.021–0.033 (4–7 × nominal), while
   ε = 0.001 bin is harmless up to q = 40 dB. `detection_probability`, with the neighbour as an unmodelled component
   at f₁ ± ε, computes this.
3. **Possible unmodelled content.** Withhold detection unless the weighting rule's bias budget holds for the declared
   worst-case unmodelled content (d, q). With hann at N = 256 (D-3), the false-alarm rate stays ≤ 1.4α for d ≥ 2, 4
   and 8 bins at q = 20, 40 and 60 dB. The W rule (≤ 1.19α) is slightly stricter: at N = 4096 it admits hann at
   q = 40 dB from 6 bins.
4. A withheld detection is not evidence of absence (checkpoint 18 §2).

### 4.5 Proposed LIM-101 restrictions for the production line measurement (for M2.3 Stage C and the gate)

These are proposals for the integration authority. No contract, configuration or register is edited. Each item names
the evidence above.

| # | Restriction (checkpoint 18 §2 heading) | Condition and threshold (proposed) | Evidence |
|---|---|---|---|
| R1 | White-noise assumption | A residual-based or single global σ̂ requires a passed whiteness test of the residual or of the noise reference. Without it, the covariance must come from a per-line noise reference (R2). If none is available, flag the measurement (proposed status `coloured_noise_not_excluded`) and withhold interval and detection claims. White intervals can cover 0.35 (DC, AR(1) 0.9) or 0.67 (8 bins, AR(1) 0.9) | C |
| R2 | Coloured-noise covariance | Per-line covariance from the **same-estimator segment reference**: same N, frequencies and weights; K ≥ 8 non-overlapping segments; dof from `segment_reference_law`, nominal 2K per interior line and K at DC and Nyquist. Use the 2 × 2 sample covariance (Hotelling, F(2, K − 1)) when the anisotropy of the reference block exceeds 0.05. Insert gaps (stride > N) when the adjacent-segment canonical correlation exceeds 0.05. A PSD-ratio correction of the white covariance is acceptable only for hann (or blackman_harris4), N ≥ 256 and lines ≥ 4 bins from 0 and fs/2 (error ≤ 1.5 %); never for rectangular weights (up to 35 % at N = 256) or near DC and Nyquist | C |
| R3 | Effective degrees of freedom | Residual σ̂ (σ̂² = rᵀr/d, t_ν and F(2, ν)) only when N − 2p ≥ 50 with rectangular or hann weights. Intervals are then conservative by ≤ 0.003 (t) and ≤ 0.005 (F; p = 2: 0.0052). Weights with ENBW > 1.6 bins need N − 2p ≥ 100 (t) or 200 (F), or the augmented projection. For 20 ≤ N − 2p < 50 the result may be reported with the documented conservative error (≤ +0.011 for hann) and flagged; below 20, a noise reference or the augmented residual is required. **Never** N − p or σ̂²(XᵀWX)⁻¹ for weighted fits. A later lines.py revision should offer the augmented residual: exact for any weights, cost ≤ 0.2 % at N − 2p ≥ 50 | V, A |
| R4 | Short measurement records | Express the limit as N − 2p ≥ 50 (or N − rank[X, WX] ≥ 50 for the augmented route), **not** as N ≥ `min_samples`. At N = 64 with p = 15, N − 2p = 34. Rice amplitude intervals with a residual σ̂ need ν ≥ 100 | V, L |
| R5 | Unresolved spectral components | Withhold the detection decision of both lines when the canonical ρ > 0.9 (configured value confirmed; power loss 7.2 dB at 0.9). Also, at any ρ, withhold when a modelled neighbour's declared frequency uncertainty ε and level q give a worst-case false-alarm rate > 2α/M by `detection_probability`. For example, hann pairs within 0.78 bins exceed it at ε = 0.01 bin and q = 40 dB (0.021–0.033), but not at ε = 0.001 bin and q = 40 dB (≤ 0.0052). Report estimates of withheld pairs as observations only | D-1 |
| R6 | Unmodelled components and detection | A detection or "absent" decision is made only when the weighting rule's bias budget (bias ≤ 0.2 sd per coefficient: false-alarm rate ≤ 1.19α) holds for the declared worst-case unmodelled content (d, q). With hann (D-3, N = 256) the false-alarm rate is ≤ 1.4α for d ≥ 2, 4 and 8 bins at q = 20, 40 and 60 dB; rectangular reaches 0.26 at 16 bins for q = 40 dB. Otherwise withhold, and do not interpret withholding as absence | D-3, W |
| R7 | Confidence-interval limitations | Amplitude: delta valid for ρ̂ ≥ 3 (unchanged). Below that, use the Rice inversion with a known or reference σ (ν ≥ 100) and anisotropy ≤ 10⁻³. **Phase:** the delta interval needs ρ̂ ≥ 5.5 (`PHASE_DELTA_MIN_SNR`); at the current `low_snr_ratio` of 3 it covers 0.933, a gap in the C19 flag. Proposal: report phase intervals as arcsin(z u/\|ĉ\|), valid from ρ̂ ≥ 1.1 (`PHASE_ARCSIN_MIN_SNR`), or flag phase `low_snr` below 5.5. Every interval states its model (C8): white or reference noise, residual route and ν | L |

### 4.6 Seed root

**6720007954351585845** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³. The label is "DSP-LAB M2.6 research round 4
statistics and estimator uncertainty (checkpoint 18; exploratory, not pre-registered)".

- **Checked:** not equal to any of the 26 spent roots in the task list, nor to the 5 M2.4 and 12 M2.5 reserved roots
  (asserted in the script and the tests).
- **Streams:** SeedSequence(root, spawn_key = (1, k)) for the tests; (2, section, …) for the script.
- The root is **spent** by this round.

### 4.7 Failed or repeated work (this round)

1. **Imhof panel count (module).** The first test run took 16–19 s. For m ≤ 4 eigenvalues and x ≠ 0, the tail bound
   forces U ≈ 10⁵–10⁷ with one panel per oscillation. A limit of 20 000 panels (`ReferenceNotConverged`) was added, and
   the slow test cases were moved to m ≥ 5 (and m = 6 for the scaled χ²).
2. **Phase coverage quadrature (module).** For `projected`, the first version did not converge (difference
   3.8 × 10⁻⁸), because of the square-root singularity of arcsin(R/r) at r = R. Fixed with r = R + v² on the panel
   after the kink.
3. **`PHASE_DELTA_MIN_SNR`.** A placeholder of 3.5 with a guessed rationale was written before the coverage curve
   existed. The computed curve gives 5.44, so the constant is 5.5. It was corrected before the first commit, and no
   test had used 3.5.
4. **`select_weighting` sanity run.** At integer spacings, rectangular and hann leakage vanishes, giving misleading
   choices. The decision table therefore uses the round-3 envelope (maximum over spacings ≥ d). D-3 scans d + j/8, and
   the first D-3 table (integer and half-integer spacings only) was replaced before the run.
5. **Test fixes before the first commit.**
   - N = 10 with hann has rank 9 < 2p, a true dependence; the boundary test was rewritten for N = 9 (no dof) and
     N = 10 (rank 9).
   - Duplicate unmodelled frequencies are rejected by `wls_bias_matrix`; the two-component test now uses distinct
     frequencies.
   - A DC test used an off-bin neighbour, so the variance is not exactly 1/N; it now uses an on-bin neighbour.
   - An unmodelled-line Monte Carlo used a spacing (2.5 bins, hann) with negligible leakage; it now uses 1.6 bins.
6. **Script.**
   - A placeholder line (`scipy.optimize_root_lambda`) was removed before the commit.
   - Sections were smoke-run on the uncommitted script (C twice, A, W, V, L twice, D twice). They use the same seed
     streams, so the committed run reproduces them; no outcome was selected.
   - The C-3 Monte Carlo was moved before the final run from the ν = 0.41 line (white interval over-covers: predicted
     1.0000, uninformative) to the 8.37-bin line (predicted 0.6727).
   - The arcsin phase interval was found in the L smoke run. It was then added to the module (with its own test and
     constant) **before** the committed run.
   - The committed run (37.4 s) is the only run whose JSON is kept.

**Measured times:** tests 5.5 s (113 tests); script 37.4 s single-threaded.

### 4.8 Contract questions for the integration authority (no contract edited)

| ID | Contract | Question or proposal |
|---|---|---|
| CQ-18 | C6, open item "dof of the reference-based noise estimate in coloured noise" | Adopt the same-estimator segment reference (R2) and `segment_reference_law` as the dof rule; close the open item for stationary Gaussian noise |
| CQ-19 | C19, LIM-101 | Adopt R1–R7 (§4.5) as the LIM-101 enforcement for M2.3 Stage C and the gate; in particular express the residual-σ̂ rule on N − 2p, not N (R4) |
| CQ-20 | C19 (phase) | The C19 `low_snr` flag (\|ĉ\|/u(\|ĉ\|) < 3) does not protect the delta-method **phase** interval (0.933 at ρ = 3). Add a phase flag at 5.5 or adopt the arcsin interval (valid from 1.1) in a later lines.py revision |
| CQ-21 | C19 (open item "exact projection") | `augmented_residual_basis` is the reference for a later lines.py revision that offers N − rank[X, WX] residual dof; its cost is quantified (§4.4 A) |
| CQ-22 | Open item (window), CQ-17 | Adopt the decision rule of §4.4 W (min variance subject to bias ≤ 0.2 sd) as the documented basis for the weighting choice per plan; inputs d and q declared by the lab case |
| CQ-23 | C10 | `imhof_cdf` and `phase_interval_coverage` return `ConvergenceRecord`s (converged with record plus a certified truncation bound recorded in `reasons`). Confirm that a record combining an a-priori tail bound with successive differences is acceptable, or add a field for it (relates to the open CQ-R3-1) |

**Literature.** Imhof (1961), *Biometrika* 48:419–426, for the inversion formula and its tail bound; Satterthwaite
(1946); Rice (1944); Harris (1978). Not re-verified online in this round. The segment-reference moments, the coverage
form, the phase coverage integrals and the decision rule were derived here, verified numerically, and no literature
source is claimed for them.

### 4.9 Verification record (round 4)

**Base commit.** `25efbcf`.

**Commits.**
- `a0455b1`: reference additions and tests;
- `fa99ff3`: arcsin phase interval;
- `e7bd6ed`: research script;
- the commit adding the results and this section.

**Commands.**
- Tests: as §4.3 (113 passed).
- Script: `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round4_statistics.py` (37.4 s).

**Result provenance.** `round4_statistics.json` was produced at `git_head` e7bd6ed with `worktree_clean` true. It
records script SHA-256 `9e491aeb8f00…` and NumPy 2.5.3, SciPy 1.18.1 and CPython 3.13.18. It is deterministic given
the seed root and the library versions. Section W reads the committed `round3_windows.json`, whose SHA-256 is recorded
in the JSON.

## Round 5 (checkpoint 19)

**Authority.** Checkpoint 19 (`docs/governance/reviews/2026-12-02_19_ENGINEERING_DIRECTION_ACCELERATED_PARALLEL_DEVELOPMENT.txt`),
§8 (M2.6): continue reference development; phase uncertainty, low-SNR validity, coloured-noise reference
measurements, effective degrees of freedom; preserve the accepted M1 estimator; coordinate shared statistical
functions with M2.3, M2.4 and M2.5 and avoid duplicate implementations.

**Branch.** `research/m2.6-round5b`, worktree `/home/claude/wt/m2.6-r6`, from commit `bf8bf42`. An earlier attempt at
this round (worktree `/home/claude/wt/m2.6-r5`) was interrupted by a usage limit with an uncommitted 843-line
addition to `reference/estimators.py`; see §5.7.

**Status.** Exploratory research, **not pre-registered binding evidence**. Three bounded items: (1) a shared
statistics catalogue; (2) a phase interval valid at low SNR (LIM-104) with one pre-registered coverage experiment;
(3) a coloured-noise procedure for a PSD estimated from the record itself. Additions only: every existing signature
and behaviour of `reference/estimators.py` is unchanged. Nothing under `analysis/` or `runner/` is edited; no
contract, register or configuration is edited. The M1 estimator is neither modified nor imported.

### 5.1 Files

| File | Kind |
|---|---|
| `docs/M2_6_SHARED_STATISTICS_CATALOGUE.md` | new: the map of shared statistical functions (item 1) |
| `tests/analytic/test_m2_6_shared_statistics.py` | new: 28 agreement tests of duplicate implementations |
| `src/dsp_lab/reference/estimators.py` | additions (round-5 block at the end of the module; nothing above it changed) |
| `tests/analytic/test_reference_estimators_round5.py` | new: 36 tests, 5 mutations |
| `scripts/research/m2_6/round5_phase_coverage.py` → `results/research/m2_6/round5_phase_coverage.json` | experiment E5-P; seed root 3236298130695892696 |
| `results/research/m2_6/round5_phase_coverage_run1.log` | console output of the single run |
| `docs/M2_6_IMPLEMENTATION_PLAN.md` | this section, appended |

### 5.2 Reference additions and exactness classes

Conventions are those of the module (C3 cosine phase, C17 time origin, midpoint weights). s is the per-component
standard deviation of ĉ; ρ = |c|/s; r = |ĉ|/s.

| Public item | Content | Exactness (C10) | Second computation in the tests |
|---|---|---|---|
| `calibrated_phase_quantile` | q solving 2Φ(−q) + e^{−q²/2} = 2(1 − level); q = 2.2668 at 0.95 | exact equation; bisection to float64, conservative side | the equation evaluated with `scipy.stats.norm` (10⁻¹⁵) |
| `calibrated_phase_coverage` | exact coverage of arg ĉ ± arcsin(q/r): 1 − 2Φ(−q) − ∫φ(y)Φ(−√(q² − y²) − ρ)dy, y = q sin t | converged with record (analytic, 10⁻¹³), no truncation | polar double integral of the round-4 definition by `scipy.integrate.quad` (2 × 10⁻⁹); closed form at ρ = 0; the same law with z reproduces the round-4 arcsin value 0.9017 |
| `calibrated_phase_ci` → `PhaseInterval` (method `calibrated`) | arg ĉ ± arcsin(q s/\|ĉ\|), whole circle for \|ĉ\| ≤ q s; coverage ≥ level at **every** ρ, equality only as ρ → 0 | **certified bound** (worst case attained and proved), isotropic known covariance; `valid` False above anisotropy 10⁻³ | coverage curve on a 0.1 grid (monotone, ≥ level, limit 2Φ(q) − 1 = 0.97660); E5-P |
| `von_mises_tail` | P(\|φ\| > h) for von Mises(κ): ∫_h^π g/∫_0^π g, g = e^{κ(cos φ − 1)}, 12 + 12 Gauss–Legendre panels, cut where g < e⁻⁷⁵⁰ | converged with record (analytic, 10⁻¹³) plus certified truncation | Bessel Fourier series with `scipy.special.ive` (5 × 10⁻¹³, κ up to 10⁶); `scipy.integrate.quad`; uniform and normal limits |
| `conditional_phase_ci` → `ConditionalPhaseInterval`; `PHASE_CONDITIONAL_SNR_FRACTION` = 0.1 (provisional design choice) | Rice lower confidence bound ρ_L for the SNR at level 1 − α₁, then the von Mises(r ρ_L) quantile at tail α − α₁; whole circle when ρ_L = 0 | **certified bound** (Bonferroni split plus monotonicity of the von Mises tail in κ), isotropic known covariance | Rice-density quadrature with SciPy's Rice and von Mises laws; defining equations of ρ_L and h against SciPy; E5-P |
| `local_probe_law` → `LocalProbeLaw` | exact mean, variance and Satterthwaite dof of the record-internal noise scale ĝ (§5.5), the design-only dof, the calibration ratio of the reported line covariance ĝG_LL against the true BCBᵀ, and the line–probe canonical correlation, for a given noise autocovariance | exact moments (float64); ν two-moment | brute-force N × N matrices with `scipy.linalg.toeplitz` (10⁻¹⁰); white case exactly unbiased; orthogonal rectangular case ν = 2J |

**Derivations used.**
- *Calibrated arcsin.* With true phase 0 and ĉ = (ρ + n₁) + jn₂, the interval arg ĉ ± arcsin(q/r) (whole circle for
  r ≤ q) covers iff |n₂| ≤ q and not (Re ĉ < −√(q² − n₂²)). The first event does not depend on ρ. The second has
  probability ∫_{−q}^{q} φ(y)Φ(−√(q² − y²) − ρ)dy, decreasing in ρ; at ρ = 0 it is ½P(|n₂| ≤ q, r > q) =
  ½(e^{−q²/2} − 2Φ(−q)). So sup_ρ P(miss) = Φ(−q) + ½e^{−q²/2}, reached as ρ → 0; q is chosen to make it 1 − level.
  With q = z the same formula gives the round-4 arcsin value 0.9017 at ρ = 0 (checked).
- *Conditional.* The joint density of (r, φ) is ∝ r exp(−(r² + ρ² − 2rρ cos φ)/2), so φ | r is von Mises(rρ)
  exactly. P(miss) ≤ P(ρ_L > ρ) + P(|φ| > h, ρ_L ≤ ρ) ≤ α₁ + α₂, because P(ρ_L(R) > ρ) = P(F(R; ρ) > 1 − α₁) = α₁ and,
  on ρ_L ≤ ρ, the von Mises tail at κ = rρ is no larger than at κ_L = rρ_L (monotone likelihood ratio in cos φ;
  checked numerically on a grid of 61 κ values).
- *An exact interval is not practical.* A non-randomised interval with coverage exactly 0.95 for every ρ > 0 cannot
  exist with a useful width: as ρ → 0 the phase error is uniform and coverage is the expected width over 2π. Both new
  intervals are therefore certified conservative, and stated so.

### 5.3 Pre-registration of the phase-interval coverage experiment E5-P (written and committed before the reference function, its tests and the script)

**Question.** At SNR ρ = |c|/s ∈ {1.5, 2, 3, 4, 5.5, 8}, what is the coverage of (a) the existing delta-method phase
interval and (b) the new conditional phase interval `conditional_phase_ci` (§5.4), nominal level 0.95?

**Design.**
- Model: ĉ = ρe^{jψ} + (n₁ + jn₂), n₁, n₂ independent N(0, 1) (s = 1, isotropic, covariance known and passed to the
  functions as the identity). ψ = 0.7 rad for every trial (both intervals are rotation-equivariant, so ψ does not
  matter; it is fixed and non-zero to avoid a coincidence with the wrap point).
- T = 4000 independent trials per SNR; the same draws are used for both intervals. A trial covers when the wrapped
  error |wrap(arg ĉ − ψ)| is ≤ the half-width (a full-circle interval always covers).
- (a) `phase_ci(method="delta")`; (b) `conditional_phase_ci` with its default split (the fraction 0.1 of α given to
  the SNR bound). The `arcsin` and `projected` intervals are evaluated on the same draws **for context only** (no
  rule).
- Predictions, computed in the script before any random number is drawn:
  (a) `phase_interval_coverage(ρ, 0.95, "delta")` (round 4, converged with record);
  (b) one-dimensional quadrature over r = |ĉ| of the Rice density times the von Mises probability
  P(|φ| ≤ h(r) | κ = rρ), where h(r) is the half-width returned by the reference function at that r; the Rice density
  and the von Mises probability are taken from SciPy (`scipy.special.i0e`, `scipy.stats.vonmises`), a computation
  distinct from the reference function's own quadrature.
- Seed root: **3236298130695892696** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, label "DSP-LAB M2.6 research round
  5b phase-interval coverage at low SNR (checkpoint 19; exploratory, not pre-registered evidence)". Streams:
  SeedSequence(root, spawn_key = (2, i)) for SNR index i = 0 … 5. The script asserts that the root is not in the
  spent or reserved lists of `docs/MATHEMATICAL_CONTRACTS.md` (rounds 2–5) and of the two pre-registrations.
- Size: T = 4000 gives a Monte Carlo standard error of 0.0034 at 0.95. It is chosen for the run-time limit (the
  reference function is scalar, about 3 ms per interval), not for power: the experiment cannot separate 0.945 from
  0.95 by Monte Carlo alone, which is why P1 and P4 rest on the deterministic predictions and P2 and P3 check those
  predictions against the simulated procedure.

**Acceptance rules** (family-wise level 0.05; Clopper–Pearson intervals; all four must hold for PASS):
- **P1 (validity, deterministic).** The predicted coverage of the conditional interval is ≥ 0.95 at each of the six
  SNRs.
- **P2 (validity, simulated).** At each of the six SNRs, the one-sided Clopper–Pearson upper bound at level
  1 − 0.05/6 of the observed conditional coverage is ≥ 0.95 (the data do not reject "coverage ≥ 0.95").
- **P3 (prediction agrees with simulation).** For each of the 12 cells (6 SNRs × 2 intervals), the two-sided
  Clopper–Pearson interval at level 1 − 0.05/12 of the observed coverage contains the predicted coverage.
- **P4 (the documented defect is reproduced).** The predicted delta-method coverage is < 0.945 at ρ = 1.5, 2, 3 and 4
  and within 0.95 ± 0.005 at ρ = 5.5 and 8 (the LIM-104 statement: valid from 5.44).

**Reported without a rule** (descriptive): the fraction of full-circle intervals, the mean half-width of each
interval, and the over-coverage of the conditional interval (it is conservative by construction; how conservative is
a result, not a criterion). No threshold for "useful" is set, because none can be derived.

**Discipline.** The script is run once on a clean committed tree; the result is committed as it comes out, including
a failure. Any later analysis is labelled post hoc. The rule above is not changed after the reference function
exists.

**Amendment 1 to E5-P (committed before the script exists and before any coverage of a new interval was computed).**
*What was seen.* After `conditional_phase_ci` was written, its half-widths (deterministic; no coverage, no random
number) were printed next to the existing `projected` interval for |ĉ|/s = 2.5 … 30. The conditional interval is the
whole circle up to 3.255 and **wider than `projected` for every |ĉ|/s below about 8** (0.986 against 0.659 rad at 4;
0.457 against 0.420 at 6), narrower above (0.2345 against 0.2473 at 10). It therefore does not serve the LIM-104
range (SNR 3 to 5.5) better than the interval that already exists. *What is added.* A second new interval,
`calibrated_phase_ci`: arg ĉ ± arcsin(q s/|ĉ|) (whole circle for |ĉ| ≤ q s) with q the root of
2Φ(−q) + exp(−q²/2) = 2(1 − level) (q ≈ 2.265 at 0.95), derived so that the worst-case coverage, at ρ → 0, equals the
level (§5.4). *What is not changed.* Rules P1–P4 above, their levels and the design; the conditional interval is
evaluated exactly as registered, with its default fraction 0.1, whatever the outcome.

Additional rules for the calibrated interval (its own family, level 0.05; same draws):
- **C1 (validity, deterministic).** Its predicted coverage is ≥ 0.95 at each of the six SNRs. Prediction: the
  one-dimensional closed form coverage(ρ) = 2Φ(q) − 1 − ∫_{−q}^{q} φ(y) Φ(−√(q² − y²) − ρ) dy evaluated with
  `scipy.integrate.quad` and `scipy.stats.norm` (distinct from the module's own quadrature).
- **C2 (validity, simulated).** At each SNR the one-sided Clopper–Pearson upper bound at level 1 − 0.05/6 of the
  observed coverage is ≥ 0.95.
- **C3 (prediction agrees with simulation).** At each SNR the two-sided Clopper–Pearson interval at level 1 − 0.05/6
  contains the predicted coverage.
The verdicts for the conditional interval (P1–P4) and for the calibrated interval (C1–C3) are reported separately.

### 5.4 Result of E5-P (single run; `results/research/m2_6/round5_phase_coverage.json`, produced at `74ab2bb`, tree clean)

**Verdicts, as registered.** Conditional interval and delta defect: **P1 PASS, P2 PASS, P3 PASS, P4 PASS**.
Calibrated interval: **C1 PASS, C2 PASS, C3 PASS**. Nothing failed; nothing was re-run.

T = 4000 per SNR (Monte Carlo SE ≤ 0.005); "pred." is the deterministic prediction; "full" is the fraction of
whole-circle intervals; "hw" the mean half-width in radians (whole circle counted as π).

| ρ | delta: pred. / observed | arcsin (context): observed / hw | **calibrated**: pred. / observed / full / hw | projected (context): observed / full / hw | **conditional**: pred. / observed / full / hw |
|---|---|---|---|---|---|
| 1.5 | **0.8822** / 0.8838 | 0.9467 / 2.11 | 0.9760 / 0.9775 / 0.66 / 2.42 | 0.9860 / 0.73 / 2.58 | 0.9993 / 0.9995 / 0.93 / 3.04 |
| 2 | **0.9111** / 0.9093 | 0.9460 / 1.72 | 0.9765 / 0.9765 / 0.51 / 2.05 | 0.9838 / 0.58 / 2.23 | 0.9989 / 0.9988 / 0.86 / 2.92 |
| 3 | **0.9334** / 0.9347 | 0.9507 / 0.93 | 0.9766 / 0.9805 / 0.18 / 1.19 | 0.9855 / 0.23 / 1.35 | 0.9978 / 0.9975 / 0.53 / 2.27 |
| 4 | **0.9408** / 0.9435 | 0.9505 / 0.56 | 0.9766 / 0.9765 / 0.03 / 0.68 | 0.9838 / 0.04 / 0.76 | 0.9957 / 0.9958 / 0.19 / 1.38 |
| 5.5 | 0.9451 / 0.9415 | 0.9473 / 0.38 | 0.9766 / 0.9778 / 0.00 / 0.44 | 0.9878 / 0.00 / 0.48 | 0.9914 / 0.9912 / 0.01 / 0.60 |
| 8 | 0.9477 / 0.9463 | 0.9500 / 0.25 | 0.9766 / 0.9768 / 0.00 / 0.29 | 0.9870 / 0.00 / 0.31 | 0.9841 / 0.9835 / 0.00 / 0.31 |

- **P3/C3.** All 18 Clopper–Pearson intervals contain their prediction (for example delta at ρ = 3: [0.9228, 0.9454]
  against 0.9334; conditional at ρ = 8: [0.9769, 0.9887] against 0.9841). The conditional quadrature differs between
  48 and 96 nodes by at most 2 × 10⁻⁸.
- **P2/C2.** The one-sided upper bounds are 0.988–1.000 (conditional) and 0.982–0.985 (calibrated), all ≥ 0.95.
- **P4.** The delta interval's predicted coverage is 0.882, 0.911, 0.933, 0.941 at ρ = 1.5–4 and 0.9451, 0.9477 at
  5.5 and 8: the LIM-104 statement is reproduced.

**What the result means (interpretation; the first three points follow from the table, the last is post hoc).**
1. Both new intervals are valid at every SNR tested, as proved. Neither is exact: the calibrated interval covers
   0.976–0.977 for ρ ≥ 1.5 (its 0.95 is attained only as ρ → 0), the conditional interval 0.984–0.9995.
2. **The calibrated arcsin interval is the better answer to LIM-104.** Among the intervals valid at every SNR it is
   the narrowest at every SNR tested up to 5.5 (mean half-width 0.68 against 0.76 projected and 1.38 conditional at
   ρ = 4), and it costs a factor q/z = 1.157 in width against the arcsin interval.
3. **The conditional interval did not meet its purpose in the LIM-104 range.** It is the whole circle in 53 % of
   trials at ρ = 3 and 19 % at ρ = 4, and it only matches `projected` at ρ = 8 (0.314 against 0.314). It is narrower
   than the calibrated interval only for |ĉ|/s above about 12 (deterministic half-widths: 0.1473 against 0.1517 at
   15). It stays in the module as the high-SNR all-SNR-valid interval; it is **not** recommended for LIM-104.
4. *Post hoc (not registered):* the round-4 `arcsin` interval is not valid at every SNR (0.9017 at ρ = 0), but at
   the SNRs tested here it is within Monte Carlo error of 0.95 and is the narrowest. The choice between "arcsin with
   a validity floor at ρ̂ ≥ 1.1" and "calibrated, no floor" is a policy question (CQ-25), not a mathematical one.

**Limits of the evidence.** Isotropic covariance known exactly; s estimated from ν degrees of freedom is not covered
(error O(1/ν), not certified); anisotropic blocks are flagged invalid, not handled; six SNRs, one level (0.95).

### 5.5 Coloured-noise procedure when the PSD near the line is estimated from the record itself (item 3)

**Status.** A written procedure with its derivation and a reference function for its law (`local_probe_law`, exact
moments, tested against brute force). **No Monte Carlo coverage experiment was run and no acceptance rule was
registered for the procedure**: its end-to-end coverage (t_ν and F(2, ν) intervals with the estimated scale, the
withholding tests' size and power) is not yet evidence. The deterministic table below is descriptive.

**Setting.** One record of N samples: modelled lines plus stationary Gaussian noise of unknown PSD S(ν); no
noise-only capture (otherwise use the segment reference, R2 of §4.5). Target: the covariance block of line L,
Σ_LL = (BCBᵀ)_LL.

**Procedure LP (local probes).**
1. *Probe frequencies.* J = 2m interior frequencies g_j = f_L ± (g + iΔ)·fs/N, i = 0 … m − 1, in symmetric pairs,
   with guard g = 4 bins and step Δ = 3 bins for hann weights (the hann spectral window makes estimates 3 or more
   bins apart uncorrelated on the bin grid; g = 4 is the round-4 distance at which the PSD rule holds to 1.5 %).
   A pair is dropped (both members) if either member is within 4 bins of 0 or fs/2, or within g bins of any other
   modelled line. m ≤ 8 in the table below.
2. *Joint fit.* Refit the record with the model [modelled lines, probes] and the measurement's own weights. The
   probes are regressors, so modelled lines do not leak into them, and the line estimate reported is the one from
   this joint fit (its white-structure block G_LL = (BBᵀ)_LL changes by the line–probe correlation, ≤ 2.5 × 10⁻⁵ in
   the table).
3. *What is estimated.* The local noise scale ĝ = (1/(2J)) Σ_j z_jᵀ G_jj⁻¹ z_j, with z_j the probe's (a, b) estimate.
   In white noise E ĝ = σ² exactly. If S is constant over the probe span and across the main lobe,
   z_j ~ N(0, S·G_jj) and ĝ estimates the level S(f_L) expressed as a variance per sample.
4. *Reported covariance.* Ĉov(θ̂_L) = ĝ·G_LL.
5. *Effective degrees of freedom.* ν = (tr AG_PP)²/tr((AG_PP)²), A = blockdiag(G_jj⁻¹)/(2J): the Satterthwaite dof
   of ĝ computed from the design alone (`LocalProbeLaw.design_dof`). ν = 2J when the probes are mutually
   uncorrelated (hann, Δ = 3: 32.00 of 32); it falls when they are not (probes 1 bin apart: below 0.8 × 2J, tested).
   The interval is θ̂ ± t_ν·√(ĝG) and the detection statistic θ̂_LᵀĜov⁻¹θ̂_L/2 ~ F(2, ν). Their exactness needs
   ĝ independent of θ̂_L (line–probe canonical correlation 0; reported) and the flat-PSD condition.
6. *Withholding tests on the record* (each a two-sided F test at level α_c; α_c = 0.001 is the gate's existing
   `COLOUR_ALPHA`, **provisional** here):
   - *slope:* ĝ(upper probes)/ĝ(lower probes) ~ F(J, J);
   - *curvature:* ĝ(inner half of the pairs)/ĝ(outer half) ~ F(J, J);
   - *contamination:* max_j z_jᵀG_jj⁻¹z_j/(2ĝ_{−j}) against F(2, 2J − 2) at α_c/J (a probe that is itself a line).
   A symmetric layout cancels a linear PSD slope to first order in E ĝ, so the slope test protects the dof and the
   chi-square law rather than the mean; curvature biases the mean and is what the second test is for.

**The procedure must withhold** (report estimates as observations, no interval, no detection, no non-detection; and
withheld is never absence) when any of these holds:
1. fewer than 4 symmetric probe pairs survive step 1 (ν < 16, the K ≥ 8 rule of R2 expressed in dof); with
   16 ≤ ν < 50 the result is at most *approximate* (the gate's `MIN_NOISE_DOF` = 50);
2. the line is within 4 + g bins of 0 or fs/2 (no lower or upper probes), or the weights are rectangular (R2: the PSD
   rule fails by up to 35 % at N = 256);
3. any of the three tests of step 6 rejects;
4. the line–probe canonical correlation of the joint design exceeds 0.05, or the joint design fails the existing
   rank and condition checks, or N − 2p′ < 50 with p′ counting the probe coefficients (R3/R4);
5. the declared worst-case noise colour for the device class gives, by `local_probe_law`, a calibration ratio
   outside a stated tolerance. No tolerance is proposed here: it must be derived from the interval's allowed
   coverage error (CQ-26).
Stationarity within the record cannot be tested in the frequency domain from one record; it is an assumption, stated
in the result (C8).

**Derivation.** θ̂ = Bx for the joint model, so the probe vector z = B_P e ~ N(0, Σ_PP), Σ = BCBᵀ, when no signal is
present at the probes. ĝ = zᵀAz is a Gaussian quadratic form: E ĝ = tr(AΣ_PP), Var ĝ = 2 tr((AΣ_PP)²),
ν = 2E²/Var (`LocalProbeLaw.satterthwaite_dof`). The reported covariance is unbiased iff E ĝ·G_LL = Σ_LL; the
eigenvalues of (E ĝ·G_LL)⁻¹Σ_LL (`covariance_ratio_min`, `_max`) measure the error exactly for any declared C. With
C = σ²I: Σ = σ²G, A Σ_PP has trace σ², so E ĝ = σ² and the ratio is 1 (tested to 10⁻¹⁰).

**What the exact law shows** (`results/research/m2_6/round5_local_probe_table.json`, deterministic, produced at
`000b2d1`; hann, AR(1), 8 pairs unless stated; ratio = true/reported covariance, 1 is unbiased, below 1 the reported
interval is too wide):

| N | line (bins) | φ = 0 | 0.5 | 0.9 | 0.99 | −0.5 |
|---|---|---|---|---|---|---|
| 256 | 8.37 | withheld (1 pair) | withheld | withheld | withheld | withheld |
| 256 | 34.23 | 1.0000 (ν 32.0) | 0.875 (26.4) | **0.431 (12.9)** | **0.395 (11.7)** | 0.950 (31.2) |
| 256 | 104.96 (6 pairs) | 1.0000 (24.0) | 0.975 (23.8) | 0.970 (23.8) | 0.970 (23.8) | 0.960 (21.4) |
| 4096 | 34.23 | 1.0000 (32.0) | 1.0012 (32.0) | 1.011 (31.1) | **0.457 (13.8)** | 0.9999 (32.0) |
| 4096 | 104.96 | 1.0000 (32.0) | 1.0009 (32.0) | 0.971 (30.6) | 0.931 (29.2) | 0.9999 (32.0) |

- The line–probe canonical correlation is ≤ 2.5 × 10⁻⁵ in every case: with g = 4 and hann the independence
  condition is not the limiting one.
- The flat-PSD assumption is the limiting one. Where the PSD changes by a large factor across the ±25-bin span
  (N = 256 with φ ≥ 0.9; N = 4096 with φ = 0.99, at 34 bins) the reported covariance is too large by a factor of up
  to 2.5 and the true dof fall to 12–14 of 32. This is the case the curvature and slope tests must reject; **their
  power in these cases has not been measured**.
- The error can be anti-conservative, though small in these cases (ratio 1.011: standard deviation under-stated by
  0.55 %, N = 4096, φ = 0.9).
- A longer record helps in proportion: the same line and layout at N = 4096 are within 1.2 % for φ ≤ 0.9.

**Comparison with what exists.** `runner/line_gate.py: colour_test` tests a *separate noise reference* for local
colour and withholds; LP estimates the local level *from the record*, at the measurement's own resolution, and so
applies when no reference exists. The segment reference (R2) remains preferable when a noise-only capture exists: it
needs no flatness assumption.

### 5.6 Seed root

**3236298130695892696** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, label "DSP-LAB M2.6 research round 5b
phase-interval coverage at low SNR (checkpoint 19; exploratory, not pre-registered evidence)".
- **Checked** (asserted in the script) against the 32 spent or fixture roots of `docs/MATHEMATICAL_CONTRACTS.md`
  (rounds 2–5, including 6720007954351585845, 6578885290113052349, 7532007681253041688, 4369278130279365780,
  4946591704028248134, 1058174003571135471) and the 18 reserved roots (5 M2.4, 12 M2.5, the M2.4 development root
  7837581508907984706).
- **Streams:** SeedSequence(root, spawn_key = (2, i)), i = 0 … 5. The tests of this round use no random numbers.
- The root is **spent** by this round. The local-probe table is deterministic and uses no root. A second label was
  derived for a local-probe Monte Carlo that was **not run** (6243691988499733736, label "DSP-LAB M2.6 research
  round 5b local-probe coloured-noise covariance (checkpoint 19; exploratory, not pre-registered evidence)"); it is
  **unused** and may be reserved for that experiment.

### 5.7 Failed or repeated work (this round)

1. **Interrupted earlier attempt.** The worktree `/home/claude/wt/m2.6-r5` holds an uncommitted 843-line addition to
   `reference/estimators.py` (SciPy-free beta, F, t, binomial, Clopper–Pearson, noncentral F, detection limit,
   criterion power, segment-reference helpers). It has no tests. It was read, **not reused and not committed**: its
   scope (a second implementation of the SciPy distributions) is the opposite of this round's first item, and is
   recorded as gap G1 of the catalogue for a decision.
2. **The conditional interval missed its purpose.** It was designed first, pre-registered as the new interval, and
   then found (deterministic half-widths, before any coverage) to be wider than the existing `projected` interval
   below |ĉ|/s ≈ 8. Amendment 1 added the calibrated arcsin interval before the script existed. The conditional
   interval was evaluated as registered and passed its validity rules; it is recorded as valid and not recommended.
3. **Run time over the limit.** E5-P took **376 s**, against the "few seconds to two minutes" limit and my estimate
   of about 75 s (3 ms per conditional interval measured alone; about 25 ms observed with four sessions on two
   CPUs, and the delta, arcsin and projected intervals were also evaluated per trial). The run was not interrupted
   or repeated.
4. **A wrong constant in committed text.** Amendment 1 says q ≈ 2.265; the computed value is 2.2668. The
   pre-registration text is left as committed; the module, tests and §5.2 use 2.2668. No rule depends on the digit.
5. **Tests corrected before their first commit.**
   - Two-sided Clopper–Pearson copies are not bit-identical (round 2 hard-codes 0.025; the others compute
     (1 − 0.95)/2 = 0.025000000000000022): the check is 10⁻¹² relative.
   - `_GL_X, _GL_W` in the M2.4 script are a tuple assignment that the AST loader does not pick up; the nodes are
     passed in.
   - A boundary test assumed a half-width near π(1 − α₂) at 0.1 % above the exit radius; ρ_L grows like √(r − r₀), so
     the test uses 10⁻⁷.
   - **A mutation that coverage does not expose:** replacing ρ_L by the plug-in r leaves the coverage at ρ = 4 above
     0.95 (the whole circle below 3.255 hides it). The mutation test checks the defining equation of ρ_L instead.
     Whether the plug-in interval is valid everywhere was not investigated.
   - A contrived fourth phase mutation (patching the public coverage function) was removed.
6. **Catalogue reads at the base commit.** `runner/line_gate.py` is being changed by another agent; the catalogue
   and test D6/D9 describe it at `bf8bf42` and may need a re-run after that work is merged.

**Measured times:** new tests 2.8 s (28) and 6.1 s (36); E5-P 376 s; local-probe table 2 s.

### 5.8 Questions for the integration authority (no contract edited)

| ID | Contract | Question or proposal |
|---|---|---|
| CQ-24 | C13, catalogue R-1, R-2, R-6 | Adopt `docs/M2_6_SHARED_STATISTICS_CATALOGUE.md` as the map of shared statistics. Decide (a) one shared Clopper–Pearson/binomial-band helper for new scripts (eleven copies exist, three argument conventions); (b) whether a SciPy-free F / t / noncentral-F / binomial reference is required (gap G1; an unreviewed draft exists in the interrupted worktree) |
| CQ-25 | C19, LIM-104, CQ-20 | Phase interval for a later `lines.py` revision: **calibrated arcsin** (valid at every SNR, no floor, coverage 0.95–0.977, width × 1.157) or **arcsin with a floor at ρ̂ ≥ 1.1** (near-nominal, not valid below). Recommendation: calibrated for any phase *claim*; the gate continues to claim no phase interval until then |
| CQ-26 | C6, C20, LIM-101 | Procedure LP (§5.5) for records without a noise reference: authorise a pre-registered coverage and power experiment (seed label in §5.6) before any production use, and fix the tolerance on the calibration ratio from the allowed coverage error. Until then the gate's present behaviour (withhold) stands |
| CQ-27 | C10 | `calibrated_phase_ci` and `conditional_phase_ci` are "certified bound" by a proof, not by an a-priori numerical bound in a `ConvergenceRecord`; their numerical parts carry records. Confirm that a proved inequality stated in the docstring is an acceptable form of the class (relates to CQ-23) |
| CQ-28 | LIM-104 | With s estimated from ν dof, none of the phase intervals is certified. Proposed next step: the calibrated quantile for the t-type case (q depends on ν), derived the same way |

**Literature.** Mardia and Jupp (2000), *Directional Statistics* (von Mises law, its Fourier series); Rice (1944);
Fieller (1954) for the perpendicular-component argument that underlies the arcsin family. Not re-verified online in
this round. The calibrated quantile equation, the conditional construction and the local-probe moments were derived
here and verified numerically; no literature source is claimed for them.

### 5.9 Verification record (round 5)

**Base commit.** `bf8bf42`.

**Commits.**
- `c615930`: catalogue and agreement tests (item 1);
- `93595d7`: pre-registration of E5-P; `52332c9`: amendment 1 (and the conditional-interval draft);
- `f683a64`: phase intervals and tests (item 2); `74ab2bb`: E5-P script; `0ecbb78`: E5-P result;
- `6d0beab`: `local_probe_law` and tests (item 3); `000b2d1`: plan §5.1–5.2 and the table script;
- the commit adding the table result and §5.4–5.9.

**Commands.**
- `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q
  tests/analytic/test_m2_6_shared_statistics.py tests/analytic/test_reference_estimators_round5.py
  tests/analytic/test_reference_estimators.py tests/analytic/test_reference_estimators_round4.py
  tests/integration/test_lines_reference_m2_6.py tests/analytic/test_reference_independence.py` (result in the final
  report of the round; the full suite was not run);
- `OMP_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python scripts/research/m2_6/round5_phase_coverage.py` (376 s);
- `… scripts/research/m2_6/round5_local_probe_table.py` (2 s).

**Result provenance.** Both JSON files record `git_head`, `worktree_clean` true, the script SHA-256, NumPy 2.5.3,
SciPy 1.18.1 and CPython 3.13. `round5_phase_coverage.json` is deterministic given the seed root and the library
versions. No lab case was added or changed, so `validate-lab` was not run.

## Round 6 (after OWNER-024/025; Round-6 decisions of the integration authority)

**Authority.** "Round-6 decisions" in `docs/MATHEMATICAL_CONTRACTS.md` (CQ-24 to CQ-28: a pre-registered LP
experiment, a shared Clopper–Pearson helper, gap G1 and an estimated-scale phase interval are open and taken up
here); agent rules, rounds 6 and 7. **No binding experiment is run and no reserved binding seed is used.**

**Branch.** `research/m2.6-round6`, worktree `/home/claude/wt/m2.6-r7`, from commit `78f93b0`.

**Status.** Exploratory research, **not pre-registered binding evidence**. Three bounded items: (1) validation
experiment E6-LP of the coloured-noise procedure LP of §5.5, with LP as a reference function; (2) shared helpers: one
Clopper–Pearson function and SciPy-free distribution functions (gap G1); (3) the calibrated arcsin phase interval
with an estimated noise scale. Additions only: every existing signature and behaviour is unchanged; nothing under
`analysis/`, `runner/` or `signals/` is edited; no contract, register or configuration is edited; existing research
scripts and results are untouched.

### 6.1 Pre-registration of the LP validation experiment E6-LP (written and committed before the LP reference function, its tests and the script)

**Question.** Where procedure LP (§5.5) is allowed by a withhold rule fixed in advance, does its amplitude interval
cover at the nominal 0.95 and is its reported variance the true one? Where the rule says "withhold", is the defect
that the exact law predicts the one observed?

**Design.**
- *Record.* x[n] = A cos(2π f n + ψ) + e[n], n = 0 … N − 1, fs = 1, ψ = 0.7 rad, one modelled line.
  N ∈ {256, 1024, 4096}. Line frequency f ∈ {f_A = 13713/102400 ≈ 0.13392, f_B = 21037/100000 = 0.21037}
  cycles per sample (the same physical frequency at every N; non-coherent at every N: 34.28/137.13/548.52 bins and
  53.85/215.42/861.68 bins).
- *Noise models* (stationary Gaussian, innovation variance 1, drawn exactly from the stationary law: the first one
  or two samples from the stationary covariance, then the recursion): **white**; **AR(1)** φ = 0.5; **AR(1)**
  φ = 0.9; **resonant AR(2)** with poles 0.95·e^{±j2π·0.2} (a₁ = 1.9 cos(0.4π), a₂ = −0.9025; resonance at 0.2
  cycles per sample, next to f_B, half-power width about (1 − 0.95)/π = 0.016 cycles per sample = 4.1 bins at
  N = 256).
- 4 models × 3 lengths × 2 lines = **24 cells**.
- *Amplitude.* A is set per cell so that the true SNR A/√λ_max(Σ_LL) = 20, Σ_LL the exact coloured covariance of
  the line in the joint fit. At SNR 20 the delta-method amplitude interval's own error is negligible
  (`delta_method_coverage(20)` is recorded), so the experiment isolates the noise-scale estimate.
- *Procedure LP as in §5.5, fixed here:* hann weights; guard 4 bins, step 3 bins, at most 8 symmetric pairs, at
  least 4, pairs dropped within 4 bins of 0 or fs/2; ĝ, Ĉov = ĝG_LL, ν = design dof; record tests (slope, curvature,
  contamination) each at α_c = 0.001 (provisional, the gate's `COLOUR_ALPHA`). **Amplitude interval:**
  |ĉ| ± t_{ν,0.975}·√(ĝ·dᵀG_LL d), d = (â, b̂)/|ĉ|. A trial covers when |A − |ĉ|| ≤ half-width.
- *Trials.* T = 2000 independent records per cell (Monte Carlo SE 0.0049 at 0.95). **Run-time clause:** a pilot of
  50 trials per cell is timed on the throwaway root 2439252599816443446 (label "DSP-LAB M2.6 research round 6
  local-probe pilot timing (throwaway; not evidence)"; its outputs are not recorded as evidence and no rule is
  evaluated on them). If the extrapolated run exceeds 120 s, T is reduced to the largest multiple of 500 that fits,
  before the evidence root is touched; the tolerances below are then recomputed from the same formulas. The T used
  is recorded.
- *Seed root:* **6243691988499733736** (reserved for exactly this in the Round-6 decisions; spent by this
  experiment). Streams: SeedSequence(root, spawn_key = (6, cell index)), cells ordered model × N × line as listed.

**Withhold rule (design level), fixed before the experiment and derived from the exact law, not from data.** For a
declared stationary noise autocovariance (in E6-LP: the cell's true model, playing the role of the declared worst
case of §5.5 rule 5), compute `local_probe_law` for the joint design. Under the two-moment law ĝ ≈ E ĝ·χ²_{ν_s}/ν_s,
independent of the line estimate, the pivot of a coefficient direction with calibration ratio κ = true/reported
variance is √κ·T_{ν_s}, so the interval θ̂ ± t_{ν_d,(1+level)/2}·√(ĝG) covers with probability

  c(κ, ν_s, ν_d) = 1 − 2·P(T_{ν_s} > t_{ν_d,(1+level)/2}/√κ),

ν_s the Satterthwaite dof under the declared noise and ν_d the design dof the procedure uses. **LP must withhold**
when any of these holds:
- **W1** fewer than 4 symmetric probe pairs (§5.5 rule 1), or the line–probe canonical correlation exceeds 0.05
  (§5.5 rule 4);
- **W2** c(κ, ν_s, ν_d) lies outside **[level − 0.005, level + 0.005]** for κ = `covariance_ratio_min` or
  κ = `covariance_ratio_max`. The tolerance 0.005 is the project's existing meaning of "valid" for a 0.95 interval
  (LIM-104, `PHASE_DELTA_MIN_SNR`, P4 of E5-P: "within 0.95 ± 0.005"); it is not a new number. The rule is
  two-sided: an interval that is much too wide is not a calibrated interval and its non-detections are not
  trustworthy.
A cell that is not withheld is **allowed**; with ν_d < 50 its result is at most `approximate` (§5.5 rule 1), which
is the case for every cell here (ν_d ≤ 32). The classification of the 24 cells is computed by the script from the
law before any random number is drawn and is written to the result. It was **not** computed before this text was
committed; the round-5 table (other line positions, AR(1) only) suggests that AR(1) 0.9 and the AR(2) model at
N = 256 will be withheld, and that is a prediction, not a design input.

**Quantities judged and acceptance rules** (family-wise level 0.05 per rule; every per-cell statement at level
1 − 0.05/24; Clopper–Pearson intervals, two-sided unless stated). All four must hold for PASS; each verdict is also
reported alone.
- **A1 (coverage where LP is allowed).** In every allowed cell the Clopper–Pearson interval of the observed
  amplitude coverage (all T trials, the record tests ignored) meets [0.945, 0.955]. *Binomial tolerance at T = 2000:*
  the covering count must lie in 1857 … 1937 (observed coverage 0.9285 … 0.9685). The rule cannot resolve 0.005; it
  rejects a coverage error of about 0.03 or more. That is the stated resolution of this experiment.
- **A2 (reported variance against the exact law).** In every cell where LP is computable (W1 not triggered),
  |mean(ĝ)/E_law ĝ − 1| ≤ 3.078·√(2/(ν_s T)) (3.078 = Φ⁻¹(1 − 0.05/48); the mean of T independent ĝ has relative
  standard deviation √(2/(ν_s T)) exactly, normal by the central limit theorem). The ratio of reported to true
  amplitude variance, mean(ĝ)·dᵀG_LL d/dᵀΣ_LL d at the true phase direction, is reported next to its exact value
  1/κ_d; in allowed cells it is inside the range implied by W2 by construction of the rule.
- **A3 (the predicted coverage is the observed one, allowed or withheld).** In every computable cell the
  Clopper–Pearson interval of the observed coverage contains c(κ_d, ν_s, ν_d) with κ_d the ratio in the true phase
  direction. This is the check that the withhold rule's formula describes the procedure; its approximations
  (two-moment law of ĝ, independence, delta method at SNR 20) are part of what is tested. A failure of A3 in a
  withheld cell does not make LP unsafe there (it withholds); it is recorded as a failure of the prediction.
- **A4 (size of the record tests in white noise).** In each of the 6 white cells the one-sided Clopper–Pearson
  lower bound (level 1 − 0.05/6) of the fraction of trials in which any of the three record tests rejects is
  ≤ 3α_c = 0.003 (union bound; the F laws are exact for independent probes in white noise).

**Reported without a rule:** the rejection rate of each record test in every cell (the power of the slope and
curvature tests where W2 withholds was never measured; it is a result, not a criterion); coverage among the trials
that no record test rejects; the mean half-width relative to the true-covariance half-width; the detection
statistic is **not** evaluated (no line-absent records in this design).

**Discipline.** One run on a clean committed tree; the result is committed as it comes out, including failure.
Later analysis is labelled post hoc. Nothing above changes after the reference function exists; if the function
forces a change of design, it is made as a dated amendment before the script is run.

### 6.2 Pre-registration of the estimated-scale phase-interval experiment E6-T (written and committed after the reference function and its tests, before the script; items 1 and 2 were complete)

**What existed when this was written.** `calibrated_phase_ci_estimated_scale` and its deterministic tests (commit
`124c6d0`): the quantile equation, the exact coverage at ρ → 0 (equal to the level) and its limit. No random number
had been drawn for this interval. One deterministic number about the defect was already known and is not made a
rule: the known-scale quantile 2.2668 used with a scale estimated at ν = 16 covers 0.9273 as ρ → 0.

**Question.** With the noise scale estimated from ν degrees of freedom, does arg ĉ ± arcsin(q_ν ŝ/|ĉ|) cover at
least 0.95 at low and moderate SNR, and does the exact coverage formula describe the simulated procedure?

**Design.**
- Model (the one of the proof): ĉ = ρe^{jψ} + (n₁ + jn₂), n₁, n₂ independent N(0, 1), ψ = 0.7; ŝ² = χ²_ν/ν
  independent of ĉ; the function receives the covariance ŝ²I and ν.
- ν ∈ {4, 16, 32} × ρ ∈ {0.5, 2, 4, 8}: **12 cells**, T = 4000 trials each (Monte Carlo SE 0.0034 at 0.95). Each
  trial calls the reference function; a trial covers when |wrap(arg ĉ − ψ)| ≤ half-width (a whole circle covers).
- On the same draws, for context: `calibrated_phase_ci` (known-scale q = 2.2668) given the same estimated
  covariance, which is the misuse CQ-28 is about.
- Predictions, computed in the script before any random number is drawn, by a computation distinct from the
  reference (SciPy's chi density and normal law, `scipy.integrate.quad` over the scale): coverage(ρ, ν; q) =
  1 − E_U[miss(qU, ρ)] for q = q_ν and for q = 2.2668.
- Seed root **5390672648421093896** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, label "DSP-LAB M2.6 research round
  6 estimated-scale phase-interval coverage (exploratory, not pre-registered binding evidence)"; streams
  SeedSequence(root, spawn_key = (7, cell index)), cells ordered ν × ρ. The script asserts the root is not in the
  spent or reserved lists (rounds 2–6, both pre-registrations, the two roots of E6-LP).

**Acceptance rules** (family-wise 0.05 per rule; Clopper–Pearson; all must hold for PASS):
- **T1 (validity, deterministic).** The predicted coverage with q_ν is ≥ 0.95 in each of the 12 cells.
- **T2 (validity, simulated).** In each cell the one-sided Clopper–Pearson upper bound at level 1 − 0.05/12 of the
  observed coverage is ≥ 0.95.
- **T3 (prediction agrees with simulation).** In each cell the two-sided Clopper–Pearson interval at level
  1 − 0.05/12 contains the predicted coverage with q_ν.
- **T4 (the defect is real, deterministic).** With the known-scale quantile 2.2668 the predicted coverage at
  ρ = 0.5 is < 0.945 for ν = 4 and for ν = 16. (ν = 32 is reported without a rule: its value is not known to me.)

**Reported without a rule:** observed coverage of the known-scale interval; fraction of whole-circle intervals; mean
half-width. **Discipline:** one run on a clean committed tree; the result is committed as it comes out.

### 6.3 Files

| File | Kind |
|---|---|
| `src/dsp_lab/reference/estimators.py` | additions (round-6 block at the end; nothing above it changed) |
| `src/dsp_lab/reference/distributions.py` | new: public name of the SciPy-free distribution functions (re-exports; see §6.8 item 2) |
| `tests/analytic/test_reference_distributions.py` | new: 25 tests, 5 mutations |
| `tests/analytic/test_reference_estimators_round6.py` | new: 24 tests, 7 mutations |
| `scripts/research/m2_6/round6_local_probe_validation.py` → `results/research/m2_6/round6_local_probe_validation.json`, `…_run1.log` | experiment E6-LP; root 6243691988499733736 |
| `scripts/research/m2_6/round6_phase_estimated_scale.py` → `results/research/m2_6/round6_phase_estimated_scale.json`, `…_run1.log` | experiment E6-T; root 5390672648421093896 |
| `docs/M2_6_SHARED_STATISTICS_CATALOGUE.md` | §5 appended |
| `docs/M2_6_IMPLEMENTATION_PLAN.md` | this section, appended |

No existing script, result, test, contract, register or configuration file was edited.

### 6.3a Reference additions and exactness classes

| Public item | Content | Exactness (C10) | Second computation in the tests |
|---|---|---|---|
| `beta_inc`, `beta_inc_record` | regularised incomplete beta I_x(a, b): Gauss continued fraction, convergent by convergent, complement branch for x > (a + 1)/(a + b + 2) | **converged with record** (four-convergent agreement to 9 × 10⁻¹⁶; record at K and 2K terms). Not certified: see §6.8 item 3 | `scipy.special.betainc` on 144 (a, b) pairs × 11 x (relative 2 × 10⁻¹⁰; worst observed 6.8 × 10⁻¹² at a = 2000); exact rational binomial sums (5 × 10⁻¹³) |
| `f_cdf`, `f_sf`, `f_quantile`, `f_isf` | central F through one `beta_inc`; quantiles by bisection on the beta variable | converged with record | SciPy on 48 (d1, d2) pairs (10⁻⁹; observed 6 × 10⁻¹¹); k = 2 closed form (ν/2)(α^(−2/ν) − 1) (10⁻¹¹) |
| `t_cdf`, `t_sf`, `t_quantile`, `t_isf` | Student t, real ν > 0 | converged with record | SciPy for ν = 1 … 10⁵ (10⁻⁹; observed 9 × 10⁻¹¹); Cauchy and ν = 2 closed forms; T² ~ F(1, ν) |
| `binomial_cdf`, `binomial_sf` | I_{1−p}(n − k, k + 1) and its complement | converged with record | exact rational sums (10⁻¹²); SciPy to n = 4000 (10⁻¹⁰) |
| `clopper_pearson(x, n, level, side)` | the one shared helper (catalogue R-1): level is the confidence level; side "two-sided", "upper", "lower" | exact definition; bisection | agreement with **each of the three script conventions** — (x, n, conf), (x, n, alpha), hard-coded 95 % — and a 99 % default copy, on the catalogue grid at three levels (10⁻¹²; observed 2 × 10⁻¹⁵); SciPy binomial tails at the bounds |
| `noncentral_f_cdf`, `noncentral_f_sf`, `noncentral_f_sf_bound`, `noncentral_f_quantile` | Poisson mixture of central beta terms | terms converged with record; truncation **certified** (omitted Poisson weight, returned); weights' lgamma rounding (≈ 10⁻¹³ at λ = 200) outside the certificate | `scipy.stats.ncf` on 450 points (5 × 10⁻¹²; observed 3 × 10⁻¹³); ν → ∞ against `rice_cdf` (2 × 10⁻⁷); λ = 0 equals central F |
| `ar2_autocovariance`, `ar2_psd` | stationary AR(2) (Yule–Walker closed form and recursion) | exact | inverse Fourier integral of the PSD on 2¹⁶ points (10⁻⁹); a₂ = 0 equals AR(1) |
| `local_probe_frequencies`, `local_probe_design` → `LocalProbeDesign` | LP steps 1, 2, 5: layout, joint estimator, design dof, critical values, structural withholds | exact layout; float64 algebra | SciPy t and F quantiles (10⁻⁹); layout boundaries by hand |
| `local_probe_estimate` → `LocalProbeResult` | LP steps 2–6 for one record: ĝ, ĝG_LL, amplitude interval, slope / curvature / contamination tests, status | float64 evaluation of the stated formulas; the t and F laws under the flat-PSD condition | brute-force weighted least squares written in the test with SciPy's t (10⁻⁶ … 10⁻⁹); each record test at 0.98 and 1.02 of its boundary |
| `local_probe_predicted_coverage`, `local_probe_declared_check` → `LocalProbeDeclaredCheck`; `LP_*` constants | the pre-registered design-level withhold rule W1/W2 | exact under the two-moment law | `scipy.stats.t` (10⁻¹⁰); white allowed, AR(1) 0.9 at N = 256 withheld |
| `calibrated_phase_quantile_estimated_scale` | q_ν solving 2P(T_ν > q) + (1 + q²/ν)^(−ν/2) = 2(1 − level) | **certified bound** by proof (worst case attained as ρ → 0) under the stated model; bisection, conservative side | the equation with `scipy.stats.t` (2 × 10⁻¹¹), ν = 1 … 200, three levels; ν → ∞ limit 2.2668 |
| `calibrated_phase_coverage_estimated_scale` | exact coverage 1 − E_U[miss(q_νU, ρ)] | converged with record (10⁻⁹); refuses above ν ≈ 2000 | SciPy chi density with adaptive quadrature (2 × 10⁻⁹); level at ρ = 0; limit 1 − 2P(T_ν > q_ν) |
| `calibrated_phase_ci_estimated_scale` → `PhaseInterval` (method `calibrated_t`) | arg ĉ ± arcsin(q_ν ŝ/\|ĉ\|), whole circle for \|ĉ\| ≤ q_ν ŝ | certified bound under the model; `valid` False above anisotropy 10⁻³ | values, whole-circle boundary, ν → ∞ equals `calibrated_phase_ci`; E6-T |

**Derivation of the estimated-scale interval (CQ-28).** Model: ĉ = c + s(n₁ + jn₂), nᵢ independent N(0, 1);
νŝ²/s² ~ χ²_ν independent of ĉ. Given U = ŝ/s = u the interval is the known-scale arcsin interval with multiplier
qu. Its miss probability (§5.2) is 2Φ(−qu) + ∫_{−qu}^{qu} φ(y)Φ(−√(q²u² − y²) − ρ)dy, decreasing in ρ for every u,
with limit Φ(−qu) + ½e^{−q²u²/2} as ρ → 0. The unconditional miss probability is the mixture over U and is therefore
also decreasing in ρ, so

  sup_ρ P(miss) = E Φ(−qU) + ½ E e^{−q²U²/2} = P(T_ν > q) + ½(1 + q²/ν)^{−ν/2},

since Φ(−qU) = P(Z < −qU | U) with Z/U ~ T_ν, and E e^{−tχ²_ν} = (1 + 2t)^{−ν/2} at t = q²/(2ν). Setting it to
1 − level defines q_ν: 16.34, 3.3231, 2.7138, 2.4732, 2.3661, 2.3295, 2.2822 at ν = 1, 4, 8, 16, 32, 50, 200, and
2.2668 as ν → ∞ (level 0.95). **What is not certified:** a Satterthwaite ν (two-moment χ² law), a scale that is not
independent of the estimate (hann residual mode, LIM-101), an anisotropic block. LP's ĝ in white noise with hann
probes meets the model up to the line–probe correlation (≤ 2.5 × 10⁻⁵).

### 6.4 Result of E6-LP (single run; `results/research/m2_6/round6_local_probe_validation.json`, produced at `ae198dc`, tree clean, 21.5 s)

**Verdicts, as registered: A1 PASS, A2 PASS, A3 PASS, A4 PASS.** Nothing failed; nothing was re-run. T = 2000 was
kept (pilot of 50 trials per cell on the throwaway root: extrapolated 11 s). The rule allowed 16 of 24 cells and
withheld 8, all computable (8 pairs everywhere, ν_d = 32).

"κ" = true/reported covariance and "pred." = c(κ_d, ν_s, ν_d) from the exact law; "cov." = observed amplitude
coverage (SE ≤ 0.005); "rep/true" = observed reported over true amplitude variance (exact value in brackets);
"rej." = fraction of trials in which any record test rejects; "kept cov." = coverage among the trials no record test
rejects (descriptive).

| Model | N | line | rule | κ | ν_s | pred. | cov. | rep/true (exact) | rej. | kept cov. |
|---|---|---|---|---|---|---|---|---|---|---|
| white | 256 | A / B | allowed | 1.000 | 32.0 | 0.9500 | 0.9440 / 0.9535 | 0.989 / 0.998 (1) | 0.0035 / 0.0030 | 0.944 / 0.953 |
| white | 1024 | A / B | allowed | 1.000 | 32.0 | 0.9500 | 0.9600 / 0.9470 | 1.000 / 1.002 (1) | 0.0055 / 0.0030 | 0.960 / 0.947 |
| white | 4096 | A / B | allowed | 1.000 | 32.0 | 0.9500 | 0.9535 / 0.9490 | 1.007 / 0.992 (1) | 0.0015 / 0.0025 | 0.953 / 0.949 |
| AR(1) 0.5 | 256 | A | **withhold** | 0.875 | 26.4 | 0.9615 | 0.9595 | 1.137 (1.143) | 0.047 | 0.959 |
| AR(1) 0.5 | 256 | B | **withhold** | 0.882 | 27.7 | 0.9612 | 0.9570 | 1.130 (1.134) | 0.028 | 0.957 |
| AR(1) 0.5 | 1024 | A / B | allowed | 0.990 / 0.992 | 31.5 / 31.7 | 0.9510 / 0.9508 | 0.9500 / 0.9495 | 1.003 / 1.007 | 0.0055 / 0.004 | 0.950 / 0.950 |
| AR(1) 0.5 | 4096 | A / B | allowed | 0.999 | 32.0 | 0.9501 / 0.9500 | 0.9515 / 0.9555 | 0.997 / 0.999 | 0.0045 / 0.002 | 0.951 / 0.955 |
| AR(1) 0.9 | 256 | A | **withhold** | 0.433 | 13.0 | 0.9915 | 0.9930 | 2.331 (2.312) | 0.669 | 0.985 |
| AR(1) 0.9 | 256 | B | **withhold** | 0.771 | 24.0 | 0.9708 | 0.9620 | 1.297 (1.297) | 0.097 | 0.960 |
| AR(1) 0.9 | 1024 | A / B | allowed | 0.963 / 0.986 | 30.5 / 31.5 | 0.9536 / 0.9514 | 0.9480 / 0.9515 | 1.036 / 1.019 | 0.008 / 0.003 | 0.949 / 0.951 |
| AR(1) 0.9 | 4096 | A / B | allowed | 0.998 / 0.999 | 31.9 / 32.0 | 0.9502 / 0.9501 | 0.9435 / 0.9550 | 1.009 / 0.999 | 0.005 / 0.0045 | 0.944 / 0.955 |
| AR(2) | 256 | A | **withhold** | 0.147 | 7.8 | 0.9992 | 1.0000 | 6.95 (6.81) | 0.995 | 1.000 (10 trials) |
| AR(2) | 256 | B | **withhold** | **4.742** | 6.1 | **0.6147** | **0.6230** | 0.210 (0.211) | 0.835 | **0.539** (330 trials) |
| AR(2) | 1024 | A | **withhold** | 0.861 | 26.9 | 0.9631 | 0.9620 | 1.169 (1.162) | 0.036 | 0.961 |
| AR(2) | 1024 | B | allowed | 0.982 | **18.8** | 0.9460 | 0.9495 | 1.019 (1.019) | **0.510** | **0.928** (980 trials) |
| AR(2) | 4096 | A | allowed | 0.991 | 31.7 | 0.9509 | 0.9540 | 1.008 (1.009) | 0.005 | 0.954 |
| AR(2) | 4096 | B | **withhold** | 0.888 | 26.6 | 0.9602 | 0.9590 | 1.132 (1.126) | 0.047 | 0.959 |

- **A1.** All 16 allowed cells have covering counts 1887 … 1920, inside 1857 … 1937.
- **A2.** |mean ĝ/E_law − 1| ≤ 0.020 in every cell (largest: AR(2), N = 256, f_A, 0.020 against a tolerance 0.035).
- **A3.** All 24 Clopper–Pearson intervals contain the predicted coverage, including the two gross cells (0.6230
  observed against 0.6147; 0.9930 against 0.9915).
- **A4.** White-noise rejection fractions 0.0015 … 0.0055; the lower bounds are 0.0002 … 0.0023, all ≤ 0.003. Over
  the six white cells: slope 10, curvature 19, contamination 10 rejections in 12 000 trials each (12 expected at
  α_c = 0.001).

**What the result means (the first three points follow from the registered rules; the rest is post hoc).**
1. **Where the design-level rule allows LP, its amplitude interval is calibrated within the resolution of this
   experiment (about ±0.02 per cell) and its reported variance is the true one within 4 %.**
2. **The exact law predicts the failure.** In all 8 withheld cells the observed coverage is the predicted one. The
   failure is anti-conservative in one of them: a line 2.7 bins from a resonance 4 bins wide (AR(2), N = 256, f_B)
   has its variance under-reported by a factor 4.7 and a nominal 0.95 interval covers 0.62.
3. **The rule's cost:** at N = 256 every coloured model is withheld; at N = 4096 only the line next to the
   resonance is.
4. *Post hoc.* **The three record tests do not replace the design-level rule.** For moderate miscalibration
   they rarely reject: 2.8–4.7 % of trials in the four cells with κ 0.86–0.89, and 9.7 % at κ = 0.77. In the anti-conservative cell they reject 83.5 %
   and the remaining 16.5 % of trials cover 0.54.
5. *Post hoc.* **The record tests can harm an allowed cell.** At AR(2), N = 1024, f_B (line on the resonance,
   locally symmetric) the unconditional coverage is 0.9495, but the slope test rejects 48 % of trials and the trials
   it keeps cover 0.928 (980 trials; SE 0.008): conditioning on "the probes look flat" selects records whose ĝ is
   small. The registered rule A1 ignores the record tests, so this is not a failure of A1; it is a finding against
   using slope-test survival as a licence. The Satterthwaite dof there are 18.8 of 32.
6. *Post hoc.* The curvature test rejected 19 times in 12 000 white trials against 12 expected (Poisson upper
   tail about 0.04, one of three tests): not evidence of a wrong size, noted.

**Limits of the evidence.** One line per record, SNR 20, hann weights, 8 pairs; four noise models that were also
the "declared" models (the rule was given the truth: a wrong declaration is not tested); amplitude interval only
(no detection statistic, no line-absent records, no phase); T = 2000 resolves 0.03, not 0.005.

### 6.5 Result of E6-T (single run; `results/research/m2_6/round6_phase_estimated_scale.json`, produced at `b921a8d`, tree clean, 2.7 s)

**Verdicts, as registered: T1 PASS, T2 PASS, T3 PASS, T4 FAIL. Overall: FAIL (T4).** Nothing was re-run.

| ν | ρ | q_ν | predicted | observed [CP at 1 − 0.05/12] | whole circle | mean half-width (rad) | known-scale q = 2.2668: predicted / observed |
|---|---|---|---|---|---|---|---|
| 4 | 0.5 | 3.3231 | 0.9627 | 0.9657 [0.9567, 0.9734] | 0.92 | 2.97 | **0.8924** / 0.8872 |
| 4 | 2 | | 0.9705 | 0.9732 [0.9651, 0.9800] | 0.71 | 2.48 | 0.9134 / 0.9163 |
| 4 | 4 | | 0.9707 | 0.9705 [0.9620, 0.9776] | 0.25 | 1.32 | 0.9140 / 0.9167 |
| 4 | 8 | | 0.9707 | 0.9738 [0.9657, 0.9804] | 0.00 | 0.42 | 0.9140 / 0.9173 |
| 16 | 0.5 | 2.4732 | 0.9664 | 0.9683 [0.9595, 0.9756] | 0.91 | 2.96 | **0.9498** / 0.9547 |
| 16 | 2 | | 0.9749 | 0.9758 [0.9679, 0.9822] | 0.57 | 2.18 | 0.9622 / 0.9607 |
| 16 | 4 | | 0.9750 | 0.9780 [0.9705, 0.9841] | 0.06 | 0.81 | 0.9624 / 0.9667 |
| 16 | 8 | | 0.9750 | 0.9740 [0.9659, 0.9806] | 0.00 | 0.31 | 0.9624 / 0.9615 |
| 32 | 0.5 | 2.3661 | 0.9671 | 0.9688 [0.9600, 0.9761] | 0.90 | 2.93 | 0.9590 / 0.9583 |
| 32 | 2 | | 0.9757 | 0.9735 [0.9654, 0.9802] | 0.55 | 2.14 | 0.9695 / 0.9692 |
| 32 | 4 | | 0.9758 | 0.9780 [0.9705, 0.9841] | 0.04 | 0.74 | 0.9697 / 0.9702 |
| 32 | 8 | | 0.9758 | 0.9782 [0.9708, 0.9843] | 0.00 | 0.30 | 0.9697 / 0.9722 |

- **T1–T3.** The estimated-scale interval covers ≥ 0.95 in every cell by prediction (0.9627 … 0.9758; the
  reference's own coverage function agrees with the script's SciPy prediction to the digits shown) and by
  simulation; all 12 intervals contain the prediction.
- **T4 failed as written.** I predicted that the known-scale quantile under-covers (< 0.945) at ρ = 0.5 for ν = 4
  **and** ν = 16. It does for ν = 4 (0.8924). For ν = 16 the value at ρ = 0.5 is 0.9498: the defect at ν = 16
  (0.9273 as ρ → 0, exact) is confined to SNR well below 0.5, because the coverage rises steeply from ρ = 0. The
  rule is recorded as failed; it is not reworded.
- *Post hoc.* The defect that matters at practical SNR is the small-ν one: with ν = 4 the known-scale quantile
  covers 0.89–0.914 at **every** SNR tested, including 8. With ν ≥ 16 and ρ ≥ 2 the known-scale interval covers
  0.962–0.970, i.e. it is still above 0.95 there, only because the calibrated interval is conservative away from
  ρ → 0. The price of q_ν against q is a factor 1.044 in width at ν = 32, 1.091 at ν = 16, 1.466 at ν = 4.

**Limits.** The model of the proof exactly (independent χ²_ν scale, isotropic); three ν, four ρ, one level. It does
not test LP's ĝ or a residual-based scale as the source of ŝ.

### 6.6 What this gives the gate (`docs/M2_3_GATE_REVISION_2_DESIGN.md`); proposals, nothing is wired

- *Coloured noise without a reference.* Revision 2 withholds. E6-LP supports replacing that, in a later revision,
  by: LP computable (≥ 4 pairs, hann) **and** a declared worst-case noise colour for the device class that passes
  `local_probe_declared_check` → amplitude interval `approximate` (ν_d = 32 < 50). Without a declared colour LP has
  no validated licence: the record tests alone are not one (§6.4 points 4 and 5).
- *Phase.* With a scale from ν dof the interval to verify against is `calibrated_phase_ci_estimated_scale`. The
  known-scale q must not be used with ν below about 16 (§6.5).
- *Detection limit at finite ν.* `noncentral_f_sf` and `f_isf` are the SciPy-free reference for A₉₀
  (`runner/line_gate.py: detection_limit` uses SciPy); no comparison test with the gate was added in this round.

### 6.7 Seed roots

- **6243691988499733736** (reserved for the LP Monte Carlo in the Round-6 decisions): **spent** by E6-LP. Streams
  SeedSequence(root, spawn_key = (6, cell)), cells 0 … 23.
- **2439252599816443446**, label "DSP-LAB M2.6 research round 6 local-probe pilot timing (throwaway; not
  evidence)": **spent** as a throwaway (50 trials per cell, timing only; run twice, the second time after the code
  move of §6.8 item 2 to compare the deterministic lines). No rule was evaluated on it; the pilot prints no
  simulated quantity.
- **5390672648421093896**, label "DSP-LAB M2.6 research round 6 estimated-scale phase-interval coverage
  (exploratory, not pre-registered binding evidence)": **spent** by E6-T. Streams (7, cell), cells 0 … 11.
- All three were asserted absent from the spent and reserved lists (rounds 2–6; 18 reserved roots of M2.4 and
  M2.5). No reserved binding seed was used. The tests of this round use no random numbers.

### 6.8 Failed or repeated work (this round)

1. **E6-T rule T4 failed** (§6.5): my prediction about ν = 16 at ρ = 0.5 was wrong. Recorded as FAIL.
2. **Order and placement of the distribution functions.** LP needs t and F quantiles in the reference layer, so
   item 2(b) was written before the LP function (after the E6-LP pre-registration). It was first a self-contained
   module `reference/distributions.py` imported by `estimators.py`. The existing guard test
   `test_estimators_imports_only_numpy_the_standard_library_and_shared_reference_infrastructure` then failed (it
   allows only `reference.convergence`); I had not run it before the E6-LP and E6-T runs. That test is not mine to
   edit, so the code was moved **verbatim** into the round-6 block of `estimators.py` and `distributions.py`
   re-exports the public names (commit `f2d5039`, after both results). No formula changed; the 24 deterministic
   "law" lines of E6-LP were regenerated with the pilot mode and are identical to the committed log; both
   committed scripts run unchanged. The evidence runs themselves were **not** repeated. Whether the guard should
   allow reference-to-reference imports is a question (§6.9).
3. **A recalled theorem that is false as I recalled it.** I wrote the incomplete-beta module claiming that the
   continued fraction's convergents enclose the limit (DLMF §8.17(v), from memory; the page could not be read:
   web access was refused and then forbidden). An exact-rational check showed the alternation holds only while
   m < b and that for b = 1/2 (the Student t case) all convergents lie on one side. The claim was removed before
   the first commit; the class is "converged with record", and the test records both behaviours.
4. **A commit made with a failing test.** `8c240cb` was committed although one new layout test failed (a wrong
   expectation of mine; the shell chain tested the exit status of `tail`). Corrected in `720d7ea`; later commits
   test `PIPESTATUS`.
5. **Test expectations corrected before or at their first commit:** two layout counts and a short-record fixture;
   the ratio range of the withhold tolerance (0.955 … 1.045 at ν = 32, not 0.93 … 1.08); a 1 ulp difference between
   0.05 and 1 − 0.95; three wrong constants typed from memory in a docstring (q_ν) and one in a mutation test
   (0.9386 for 0.9273), replaced by computed values; the SciPy double integral of the phase test raised an
   integration warning and was replaced by a smooth substitution.
6. **Coverage quadrature for the estimated scale** needed two changes before it converged for small and
   non-integer ν (integration in v = u^(1/4)); above ν ≈ 2000 it refuses instead of returning an unconverged value.
7. **Memoisation hid a mutation.** The q_ν memo (added for the run time of E6-T, before its script was committed)
   made one mutation test pass for the wrong reason; the test now clears the memo, and a test bounds the memo.
8. **Process interruption.** The session's server stopped once after the code move was tested and before it was
   committed; the work was resumed from the uncommitted tree, re-tested and committed. Nothing was lost.

**Measured times:** new tests 3.9 s (25) and 13.2 s (24); E6-LP 21.5 s; E6-T 2.7 s.

### 6.9 Questions for the integration authority (no contract edited)

| ID | Contract | Question or proposal |
|---|---|---|
| CQ-29 | C13 | `test_reference_estimators.py` allows `estimators.py` to import only `reference.convergence`, while the agent rules allow reference-to-reference imports. Decide: widen that allow-list to `reference.distributions` and move the distribution code back into its own module, or keep it in `estimators.py` as delivered |
| CQ-30 | C6, C20, LIM-101 | Adopt the design-level rule (declared worst-case colour passes `local_probe_declared_check`, tolerance 0.95 ± 0.005) as the licence for LP, and **not** the record tests (§6.4 points 4, 5). Who declares the worst-case colour of a device class, and where is it recorded? |
| CQ-31 | C20 | Should the slope test remain a withholding test at all? In an allowed cell it rejected 48 % of records and the kept ones covered 0.928 (post hoc, one cell). A pre-registered experiment on conditional coverage would be needed before any production use |
| CQ-32 | LIM-104, CQ-28 | Adopt `calibrated_phase_ci_estimated_scale` as the reference for a phase claim with an estimated scale; state the minimum ν for which the gate may use it with a Satterthwaite dof (not certified) |
| CQ-33 | C10 | The distribution functions are "converged with record", not certified. Is that sufficient for a reference that checks SciPy-based verdicts (S1, S4, S5, S23–S25), given agreement of 10⁻⁹ or better on the stated grids? |
| CQ-34 | catalogue R-1 | A shared `binomial_band(n, p0, level)` was recommended with the Clopper–Pearson helper; only `clopper_pearson` was asked for and delivered. Add the band (quantile form) in a later round? |

### 6.10 Verification record (round 6)

**Base commit.** `78f93b0`.

**Commits.** `d8cac93` pre-registration E6-LP; `10d2a8c` distributions and tests; `8c240cb`, `720d7ea` LP reference
and tests; `ae198dc` E6-LP script; `759f0c9` E6-LP result; `124c6d0` estimated-scale phase interval and tests;
`26ae100` pre-registration E6-T; `b921a8d` E6-T script; `5d0276d` E6-T result; `f2d5039` code move; then the commit
adding §6.3–6.10 and the catalogue update.

**Commands.**
- `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python -m pytest -q
  tests/analytic/test_reference_distributions.py tests/analytic/test_reference_estimators_round6.py
  tests/analytic/test_m2_6_shared_statistics.py tests/analytic/test_reference_estimators_round5.py
  tests/analytic/test_reference_estimators.py tests/analytic/test_reference_estimators_round4.py
  tests/integration/test_lines_reference_m2_6.py tests/analytic/test_reference_independence.py
  tests/analytic/test_line_gate_revision_2.py` → 291 passed, 29 s (the full suite was not run);
- `… scripts/research/m2_6/round6_local_probe_validation.py --pilot` (throwaway), then without the flag (21.5 s);
- `… scripts/research/m2_6/round6_phase_estimated_scale.py` (2.7 s).

**Result provenance.** Both JSON files record `git_head` (`ae198dc`, `b921a8d`), `worktree_clean` true, the script
SHA-256, NumPy 2.5.3, SciPy 1.18.1, CPython 3.13. No lab case was added or changed, so `validate-lab` was not run.
The literature statement about the continued fraction (DLMF §8.17) was not re-verified online; nothing rests on it.

## Round 7 (OWNER-027: outstanding M2.6 validation that the line-claim gate depends on)

**Authority.** OWNER-027 ("M2.6 outstanding validation and review requirements"; "M2.3 measurement gate review and
validation"); "Round-7 decisions" in `docs/MATHEMATICAL_CONTRACTS.md` ("a corrected pre-registration would be a new
experiment"); agent rules, rounds 6 to 9. **No binding experiment is run and no reserved root is used.**

**Branch.** `work/gate-r2-validation`, worktree `/home/claude/wt/gate-r9`, from commit `df9acef`.

**Status.** Exploratory research, not pre-registered binding evidence. One item: experiment E6-T2. Nothing in
`reference/estimators.py` changes; no contract, register or configuration is edited.

### 7.1 Pre-registration of E6-T2 (written and committed before its script exists)

**Relation to E6-T.** E6-T (§6.2, §6.5) **failed as registered on rule T4 and stays recorded as failed.** E6-T2 is a
new experiment with a new root, a larger grid and new rules. It is not a re-run and does not change the E6-T verdict.
T4 was a prediction that *another* interval (the known-scale quantile used with an estimated scale) under-covers; that
prediction was wrong at ν = 16. E6-T2 has **no rule about any comparison interval**: comparison intervals are
reported, not judged.

**What is already known (and is not evidence for E6-T2).** The reference function and its proof (§6.3a); the E6-T
table (§6.5: 12 cells, the estimated-scale interval covered 0.9657 to 0.9782). Nothing has been computed on the grid
below, except the tolerance, which is a property of the binomial law.

**Question.** Does arg ĉ ± arcsin(q_ν ŝ/|ĉ|) (`calibrated_phase_ci_estimated_scale`, nominal level 0.95) cover at
least the nominal level, within the binomial tolerance of the experiment, at every cell of an SNR by
degrees-of-freedom grid that includes the worst case ρ = 0 and the degrees of freedom the gate uses (ν ≥ 50)?

**Design.**
- Model (the one of the proof): ĉ = ρe^{jψ} + (n₁ + jn₂), n₁, n₂ independent N(0, 1), ψ = 0.7 rad; ŝ² = χ²_ν/ν
  independent of ĉ; the function receives the covariance ŝ²I and ν.
- **Grid:** ν ∈ {4, 8, 16, 32, 50, 100} × ρ ∈ {0, 0.5, 1, 2, 3, 4, 5.5, 8}: **48 cells**, ordered ν × ρ as listed.
  At ρ = 0 the proved coverage equals the level exactly, so that column tests the bound where it is tight.
- **Trials:** T = 10 000 independent trials per cell (Monte Carlo standard error 0.0022 at 0.95). A trial covers
  when |wrap(arg ĉ − ψ)| ≤ half-width (a whole-circle interval covers).
- **Run-time clause.** A pilot of 200 trials per cell is timed on the throwaway root 5095159411090736761 (label
  "DSP-LAB M2.6 research round 7 E6-T2 pilot timing (throwaway; not evidence)"). The pilot prints the time only: no
  coverage is computed from it and no rule is evaluated. If the extrapolated run exceeds 150 s, T is reduced to the
  largest multiple of 1000 that fits, before the evidence root is touched, and k_min is recomputed from the same
  formula. The T used is recorded.
- **Seed root 4363811741964249049** = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, label "DSP-LAB M2.6 research round
  7 experiment E6-T2 estimated-scale phase-interval coverage grid (exploratory, OWNER-027; not binding evidence)".
  Streams SeedSequence(root, spawn_key = (8, cell index)). The script asserts that neither root appears in
  `docs/MATHEMATICAL_CONTRACTS.md`, `docs/M2_4_PREREGISTRATION.md`, `docs/M2_5_PREREGISTRATION.md` or
  `docs/PARALLEL_PROGRAMME.md`, nor in the spent and reserved lists carried by the E6-T script.

**Binomial tolerance.** Family-wise level 0.05 over the 48 cells; per-cell level α_c = 0.05/48. k_min is the
smallest covering count k for which the one-sided Clopper–Pearson upper bound of k/T at confidence 1 − α_c is ≥ 0.95
(the data do not reject "coverage ≥ 0.95"). At T = 10 000: **k_min = 9432**, i.e. a tolerance of 0.0068 below the
nominal level (computed from the binomial law with `reference.distributions.clopper_pearson`; no simulated number).
The experiment therefore resolves an under-coverage of about 0.007 or more per cell, not less.

**Acceptance rules** (both must hold for PASS; each is also reported alone):
- **U1 (coverage, simulated).** In **every** one of the 48 cells the covering count is ≥ k_min (observed coverage
  ≥ 0.95 − tolerance).
- **U2 (coverage, deterministic).** In every cell the predicted coverage 1 − E_U[miss(q_νU, ρ)] is ≥ 0.95 − 10⁻⁹,
  computed in the script before any random number is drawn by a computation distinct from the reference (SciPy's
  chi density and normal law, `scipy.integrate.quad` over the scale).

**Reported, not judged** (no threshold; none of these can change the verdict):
- per cell, whether the two-sided Clopper–Pearson interval at 1 − α_c contains the U2 prediction (a check of the
  simulation against the formula; with 48 cells an occasional miss is expected by chance and is reported as it is);
- on the same draws, two comparison intervals: (i) the known-scale calibrated quantile 2.2668 used with the estimated
  covariance (`calibrated_phase_ci`), and (ii) the delta-method interval arg ĉ ± t_{ν,0.975}·ŝ/|ĉ| (the form of the
  gate's phase claim: `u_phase_rad` with the t quantile). Their observed coverage is listed. **No rule predicts or
  requires their under-coverage or their coverage.**
- the fraction of whole-circle intervals and the mean half-width of each interval.

**Discipline.** One run on a clean committed tree; the result is committed as it comes out, including a failure.
Later analysis is labelled post hoc. Nothing above changes after the script exists.

**Limits stated in advance.** The model of the proof only: an independent χ²_ν scale and an isotropic block. A
Satterthwaite ν, a residual-based scale with hann weights and an anisotropic block are not tested here (the gate
populations of E-G2, `docs/M2_3_GATE_REVISION_2_VALIDATION.md`, use the production estimator instead).

### 7.2 Result of E6-T2 (single run; `results/research/m2_6/round7_phase_estimated_scale_grid.json`, produced at `0d26c31`, tree clean)

**Verdicts, as registered: U1 PASS, U2 PASS. Overall: PASS.** Nothing failed; nothing was re-run. T = 10 000 was
kept (pilot of 200 trials per cell on the throwaway root: extrapolated 12.7 s; the run took 18.656 s). k_min = 9432.

Observed coverage of the estimated-scale interval (covering count / 10 000), every cell:

| ν \ ρ | 0 | 0.5 | 1 | 2 | 3 | 4 | 5.5 | 8 |
|---|---|---|---|---|---|---|---|---|
| 4 | 0.9525 | 0.9611 | 0.9694 | 0.9718 | 0.9739 | 0.9732 | 0.9718 | 0.9711 |
| 8 | 0.9475 | 0.9605 | 0.9713 | 0.9738 | 0.9714 | 0.9738 | 0.9735 | 0.9735 |
| 16 | 0.9516 | 0.9681 | 0.9714 | 0.9735 | 0.9736 | 0.9770 | 0.9761 | 0.9742 |
| 32 | 0.9498 | 0.9649 | 0.9727 | 0.9754 | 0.9743 | 0.9769 | 0.9751 | 0.9755 |
| 50 | 0.9501 | 0.9700 | 0.9725 | 0.9771 | 0.9788 | 0.9769 | 0.9749 | 0.9766 |
| 100 | 0.9494 | 0.9650 | 0.9754 | 0.9730 | 0.9759 | 0.9770 | 0.9755 | 0.9780 |

- **U1.** The smallest covering count is 9475 (ν = 8, ρ = 0), above k_min = 9432. At ρ = 0, where the proved
  coverage is exactly 0.95, the six cells give 0.9475 to 0.9525.
- **U2.** The predicted coverage is 0.9500 at ρ = 0 in every row and 0.9627 to 0.9763 for ρ ≥ 0.5; the reference's
  own coverage function agrees with the script's SciPy prediction to the five digits printed.
- **Reported, not judged.** All 48 Clopper–Pearson intervals contain the prediction. Comparison intervals on the
  same draws (no rule; listed as they came):

| ν | known-scale q = 2.2668 with ŝ: ρ = 0 / 0.5 / 2 / 5.5 / 8 | delta with t_ν: ρ = 0 / 2 / 3 / 4 / 5.5 / 8 |
|---|---|---|
| 4 | 0.8614 / 0.8909 / 0.9108 / 0.9147 / 0.9119 | 0.6791 / 0.9267 / 0.9445 / 0.9480 / 0.9501 / 0.9484 |
| 8 | 0.9026 / 0.9261 / 0.9455 / 0.9476 / 0.9475 | 0.6430 / 0.9160 / 0.9316 / 0.9423 / 0.9477 / 0.9486 |
| 16 | 0.9279 / 0.9484 / 0.9593 / 0.9628 / 0.9601 | 0.6168 / 0.9126 / 0.9359 / 0.9437 / 0.9440 / 0.9457 |
| 32 | 0.9384 / 0.9565 / 0.9697 / 0.9694 / 0.9705 | 0.6060 / 0.9136 / 0.9310 / 0.9407 / 0.9419 / 0.9479 |
| 50 | 0.9435 / 0.9645 / 0.9731 / 0.9698 / 0.9729 | 0.6059 / 0.9110 / 0.9376 / 0.9432 / 0.9443 / 0.9476 |
| 100 | 0.9450 / 0.9626 / 0.9710 / 0.9738 / 0.9760 | 0.6018 / 0.9085 / 0.9352 / 0.9423 / 0.9468 / 0.9496 |

**What the result means.** The first point follows from the registered rules; the others are descriptive or post hoc
and are labelled so.
1. The estimated-scale calibrated interval covers at least 0.95, within a resolution of 0.007 per cell, at every
   cell of the grid, including the worst case ρ = 0 and the gate's range ν ≥ 50. With E6-T's T1 to T3 (12 cells, all
   met) the coverage rule of this interval has now been met twice; **E6-T as a whole remains a recorded failure
   (T4)**, and E6-T2 does not replace that verdict.
2. *Descriptive.* The price is width: it is the whole circle in 20 % of trials at ρ = 3 and 3.6 % at ρ = 4 for
   ν = 50; mean half-width 0.448 rad at ρ = 5.5 and 0.296 rad at ρ = 8 (ν = 50).
3. *Post hoc (comparison intervals; not judged, no prediction was made).* The delta interval with the t quantile,
   which is the form of the gate's phase claim, is observed at 0.944 to 0.947 at ρ = 5.5 for ν ≥ 50 and at 0.942
   to 0.943 at ρ = 4, on single cells with a standard error of 0.002: consistent with the LIM-104 statement (valid
   from 5.44) carrying over to an estimated scale with ν ≥ 50, **not** a validation of it (no rule, one level).

**Limits.** The model of the proof exactly (independent χ²_ν scale, isotropic block, known ν); one level (0.95);
resolution 0.007. A Satterthwaite ν, a residual-based scale and an anisotropic block are not tested.

**Seed roots (round 7).** **4363811741964249049** spent by E6-T2 (streams (8, cell), cells 0 … 47).
**5095159411090736761** spent as a throwaway (timing only, 200 trials per cell, one run; nothing simulated was
printed or stored). Both asserted absent from the spent and reserved lists and from the four seed documents. No
reserved root used.

**Commands.** `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=src /tmp/venvt/bin/python
scripts/research/m2_6/round7_phase_estimated_scale_grid.py --pilot`, then the same without the flag.
**Commits.** `d7ae9f9` pre-registration; `0d26c31` script; then the commit adding the result and this section.
