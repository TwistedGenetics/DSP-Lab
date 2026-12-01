# M2 implementation plan: advanced DSP analysis

| | |
|---|---|
| Status | Plan for review. **M2.1 implemented and reviewed three times** (conditional acceptance at `eec62d4`, 2026-11-30; corrective actions LAB-M2-001…010 and E1–E3; conditional acceptance of `420ac01`, 2026-12-01); final corrections LAB-M2-011…014 submitted (`docs/reports/M2_1_FINAL_CORRECTIVE_ACTION_REPORT.md`). **M2.1 formally accepted on 2026-12-01** (immutable baseline `docs/governance/baselines/M2_1_BASELINE.md`). **M2.2 authorised and implemented** (`docs/reports/M2_2_COMPLETION_REPORT.md`; at its independent review checkpoint). M2.3 to M2.12 are planned only and each needs a separate authorisation after the previous stage's review (specification §7, §14). |
| Authority | `docs/governance/reviews/2026-11-30_3_M1_FORMAL_ACCEPTANCE_OWNER_DECISIONS_M2_SPECIFICATION.txt` (SHA-256 `40b7fe8c…a7e`), owner decisions OWNER-007 and OWNER-012 (`docs/governance/OWNER_DECISIONS.md`) |
| Starting point | `main` at `0195b44` (merge of the accepted M1 core, version 0.2.0); branch `development/m2-advanced` |
| Inputs read | CLAUDE.md, AGENTS.md, MASTER_SPECIFICATION, DSP_TESTING_STANDARDS, MEASUREMENT_MATHEMATICS, MEASUREMENT_CONFIGURATION, VALIDATION_PROTOCOL, ACCEPTANCE_CRITERIA, RESEARCH_LIBRARY, M2_BACKLOG, LIMITATIONS_REGISTER, the M1 completion, review-response, final-acceptance and closure reports, and the three archived review documents |

## 1. Objectives and boundaries

M2 adds independent analyzers for transfer functions, impulse responses, secondary paths, aliasing, resampling, nonlinear behaviour, oscillators, stereo, dynamics, reverberation, uncertainty and numerical recovery. Each analyzer is validated against independent analytic references and against deliberately defective processors before it can be relied on (ROADMAP M2 exit: "known correct and deliberately defective fixtures discriminate reliably").

Boundaries that apply to every stage:

1. **The accepted M1 engine is not rewritten.** M2 adds modules. M1 analysis modules (`spectrum`, `levels`, `frequency`, `fundamental`, `distortion`, `latency`, `validation`) are changed only to fix a demonstrated defect, with a regression test and a note in the stage report. Shared infrastructure gets additive changes only: the case registry, configuration loader, CLI and report environment.
2. **No product code and no other repository.** Fixtures use mock processors written in this repository. Product integration remains M3 and needs separate authorisation (§15 of the specification).
3. **Statuses and threshold categories are unchanged:** PASS, FAIL, ERROR, SKIP, NOT_EVALUATED; analyzer tolerance, measurement validity, product acceptance, regression comparison, platform numerical. A measurement that cannot be made validly is an ERROR with a stable code, never a silent pass.
4. **Configuration 1.0.0 stays byte-for-byte unchanged.** New settings go into new versions (§4).
5. **No invented numbers.** Uncertainty figures appear only where a stated model supports them (M2.10). Tolerances are either a-priori numerical bounds with a written justification, or provisional engineering settings labelled as such.
6. **No new runtime dependencies** unless a stage's plan names one and it passes the licence gate (§6).

## 2. Architecture

### 2.1 Package layout (additions in bold)

```
src/dsp_lab/
  analysis/      spectrum levels frequency fundamental distortion latency validation   (M1, unchanged)
                 **transfer**  **impulse**  **linearity**                                (M2.1)
                 (later stages: echo, alias, resample, nonlinear, oscillator, stereo, dynamics, decay, uncertainty, recovery)
  reference/     analytic  (M1)   **transfer** (M2.1: closed-form responses, group delay, impulse responses)
  signals/       generators defects (M1; generators gains periodic multisine and sweep helpers)
                 **processors**  (M2.1: mock devices under test, correct and defective)
  runner/        cases (M1)  **cases_m2_1** (LAB-TF-*), framework, policy, selftest, analyse
  configs/       measurement-config-1.0.0.json (immutable)  **measurement-config-2.0.0.json**
  reporting/     report, html  (+ artifact records for array outputs)
scripts/review/  **m2_1_plots.py** (SVG plots from the lab fixtures), **test_inventory.py**
```

### 2.2 Independence rules (enforced by tests)

- `dsp_lab.reference` imports only NumPy and the standard library: no `dsp_lab.analysis`, `dsp_lab.runner`, `dsp_lab.signals`, and **no SciPy**. Expected values come from closed forms (pole–zero products, first-order formulas, delay/echo phasors) or deliberately naive direct summation.
- `dsp_lab.analysis` must not import `dsp_lab.reference` or `dsp_lab.signals.processors`. An analyzer cannot see how a fixture was made.
- Mock processors (`signals.processors`) implement devices by **time-domain recursion** (explicit difference equations evaluated sample by sample, or direct convolution sums). They never compute their output from the frequency-domain formula that the reference uses. Where SciPy appears in tests, it is a third, independent cross-check (for example `scipy.signal.lfilter` against the processor loop, or `scipy.signal.csd` against the cross-spectral averaging). It is never the expected value of a lab check.
- Every analytic reference has a self-consistency test between two independent forms: polynomial-coefficient evaluation against pole–zero product evaluation, and closed-form group delay against a numerical derivative of the closed-form phase.

### 2.3 Data flow of a transfer-function measurement

```
stimulus x (known, from generator or file) ──┐
capture  y (device output)  ─────────────────┼─> input contract checks (rate, length, finite, channels)
optional noise-only capture / repeats / level pair ─┘          │
                                                               v
                     estimator (aperiodic division | periodic steady state | H1/H2 averaging)
                                                               │
                     validity masks per bin: excitation, response null, SNR, coherence, period consistency
                                                               │
          magnitude dB  |  phase wrapped / unwrapped per valid segment  |  group delay (s and samples)
                                                               │
             impulse response (raw + processed, time origin = stimulus start, never re-aligned)
                                                               │
     diagnostics: truncation, time aliasing, acausal energy, noise floor, regularisation bias, linearity class
                                                               │
                 JSON record (+ .npy array artifacts with SHA-256) ──> policy (lab case or analyse expectations)
```

### 2.4 Reports and artifacts

- Report schema `dsp-lab.report/2` is kept. Transfer measurements are recorded as metric records (scalar summaries, masks summary, method parameters, diagnostics). Arrays (complex H, masks, phase, group delay, raw and processed IR) are written as `.npy` files beside the JSON report. Each is recorded with its file name, shape, dtype and SHA-256, so the JSON stays small and the arrays stay verifiable.
- The analyzer-method registry (`environment.analyzer_methods`) gains the new method IDs and revisions automatically, so `compare_platforms.py` rejects evidence produced by different method revisions (LAB-M1-013 rule "methods").

## 3. Mathematical methods for M2.1

Notation: x[n] stimulus, y[n] capture, both at sample rate Fs; N the DFT length; ω_k = 2πk/N rad/sample; f_k = k·Fs/N Hz. All analysis is float64.

### 3.1 Transfer-function estimators

**(a) Aperiodic spectral division (deterministic stimulus, LTI device).** With y = h∗x captured completely (the response has decayed inside the capture), the N-point DFT with N ≥ len(y) and N ≥ len(x) satisfies Y[k] = H(e^{jω_k})·X[k] exactly. Linear convolution fits inside N samples, so there is no circular wrap (Smith, *Mathematics of the DFT*, convolution theorem; zero-padding requirement). Then H[k] = Y[k]/X[k] only on bins that pass the validity masks (§3.2). Other bins are **not reported** (NaN with a mask reason), never divided.

**(b) Periodic steady state (periodic stimulus).** The stimulus repeats with period P. The capture contains a warm-up of at least one period followed by M ≥ 2 analysed periods. The analysed periods are averaged synchronously, and H[k] = Ȳ[k]/X_P[k] with P-point DFTs. For any LTI device whose impulse response decays within the warm-up, steady-state circular convolution makes this exact. That includes infinite-length responses and ideal fractional delays at bin frequencies. Period-to-period differences are a diagnostic: they measure non-steady state, time variance, clock drift and noise.

**(c) Cross-spectral estimators for noisy captures (random or long stimuli).** Welch-averaged auto- and cross-spectra (Welch 1967; Bendat & Piersol, *Random Data*, 4th ed., ch. 6 and 9) with a periodic Hann window and stated overlap:
- H1 = G_xy / G_xx is unbiased when extraneous noise is **only on the output** and uncorrelated with the input. With input-measurement noise it is biased low: H1 = H / (1 + G_nn,x/G_xx).
- H2 = G_yy / G_yx is unbiased when noise is **only on the input measurement**. With output noise it is biased high: H2 = H·(1 + G_nn,y/(|H|²G_xx)).
- Coherence γ² = |G_xy|² / (G_xx G_yy) ∈ [0, 1]. It falls with noise, nonlinearity, time variance and window bias (a response longer than the segment). **Coherence is a validity indicator, not a proof of linearity or correctness.** γ² = 1 also holds for a system that is nonlinear but driven at one level with a deterministic stimulus. Linearity is assessed separately (§3.6).
- Both estimators are reported with their noise assumption. The analyzer does not choose a "true" H between them.

### 3.2 Validity masks (per bin, each with a reason code)

| Mask | Rule | Effect |
|---|---|---|
| Excitation | \|X[k]\|² ≥ max\|X\|² · 10^(excitation_threshold_db/10) | Below: `not_excited`; H not computed |
| Input null at DC/Nyquist | A bin that the stimulus does not excite (for example the Nyquist bin of a multisine without it) | `not_excited` |
| Response null | \|H[k]\| < max\|H\| · 10^(response_null_db/20) on excited bins | Magnitude reported as measured (an upper bound near the null); phase and group delay `response_null` |
| SNR (when a noise-only capture is supplied) | \|Y[k]\|² / \|N[k]\|² ≥ 10^(min_snr_db/10) | Below: `low_snr` |
| Coherence (H1/H2) | γ² ≥ min_coherence | Below: `low_coherence` |
| Period consistency (periodic mode) | max over periods of \|Y_p − Ȳ\| / \|Ȳ\| ≤ max_period_deviation | Above, on a bin: `non_stationary`; on too many bins: ERROR `NON_STATIONARY` |

The record reports the count of valid bins and the valid frequency ranges. Below `min_valid_bins` valid bins, the measurement is an ERROR `INSUFFICIENT_EXCITATION`.

### 3.3 Magnitude and phase

- Magnitude 20·log10|H| dB (re unity gain), on valid bins.
- Wrapped phase φ_w = angle(H) ∈ (−π, π], in radians and degrees.
- **Unwrapping only within contiguous valid segments.** Within a segment, each step adds the principal value of angle(H[k+1]·conj(H[k])). A segment starts from its wrapped value. It is never connected across an invalid bin, because the phase jump inside an unmeasured region is unknown (for example the π step at a unit-circle zero). Segment boundaries are reported.
- Phase errors against a reference are measured as the principal value of angle(H_meas·conj(H_ref)). This metric has no 2π ambiguity.

### 3.4 Group delay τ(ω) = −dφ/dω

Two methods, both reported in **samples and in seconds** (τ_s = τ_samples / Fs):

1. **Phase difference (general).** Central difference within a valid segment: τ[k] = −Δφ/(2Δω), where Δφ is the principal value of angle(H[k+1]·conj(H[k−1])) and Δω = 2π/N. It is evaluated only at interior bins whose neighbours are valid; segment edges are `segment_edge`. Its discretisation error is (Δω²/6)·φ‴(ω)+O(Δω⁴). For validation the measured value is compared both with the **exact central difference of the analytic phase**, which isolates implementation error, and with the **analytic group delay**, which reports total method error.
2. **Impulse-response ramp (Smith, *Introduction to Digital Filters*, "Numerical Computation of Group Delay").** τ[k] = Re{DFT(n·h[n])[k] / DFT(h[n])[k]}, with n the signed time index of the circular buffer. This is exact (no differentiation error) when the IR is finite and fits inside the buffer, which needs every bin to be valid. Otherwise the analyzer refuses it (`NOT_APPLICABLE`) and uses method 1.

Group delay is never reported at response nulls or unexcited bins. Near a null it is ill-conditioned (τ = Re{H′/H}).

### 3.5 Impulse response

- **Direct impulse.** h_raw[n] = y[n]/A for the impulse of amplitude A at index n₀. Time zero is the stimulus impulse; samples before n₀ are kept and reported as pre-stimulus content. The IR is **not** shifted to its peak. Latency remains visible as the peak position, and the declared and measured latency are reported separately.
- **Deconvolution.** h = IDFT(H_reg), with Tikhonov-regularised inversion H_reg[k] = Y[k]X*[k] / (|X[k]|² + β·max|X|²) (Kirkeby & Nelson 1999; Kirkeby et al. 1998). β = 0 is allowed only when every bin is excited. The record reports β and the resulting **regularisation bias** on valid bins, max |1 − |X|²/(|X|²+β·max|X|²)|, so a band-limited, regularised IR is never presented as unbiased.
- **Zero padding and circular-convolution avoidance.** N ≥ len(y) + len(x) (rounded up to a fast FFT size) for aperiodic captures. The negative-time half of the circular buffer then holds only content that genuinely precedes the stimulus. For an exponential sweep that content is the harmonic-distortion impulse responses (Farina 2000; Novak et al. 2015), not wrapped linear response.
- **Diagnostics:**
  - **Acausal energy ratio:** energy at negative time over total energy. It indicates nonlinearity under a sweep, time variance, or a non-causal device.
  - **Truncation:** RMS of the last `tail_fraction` of the capture relative to the response peak, or relative to the noise floor when a noise capture is supplied. Above the limit: ERROR `CAPTURE_TRUNCATED`.
  - **Time-aliasing indicator (periodic mode):** energy in the last part of the periodic IR. A response longer than the period wraps.
  - **Noise floor:** level of a noise-only capture, or of the late tail, in dB re peak.
- Raw and processed IRs are both preserved as artifacts.

### 3.6 Linear, nonlinear and time-varying behaviour

A transfer-function record always states its **applicability**:

| Class | Evidence required | Meaning of the reported H |
|---|---|---|
| `lti_consistent` | Level test, repeat test and (for sweeps) acausal-energy test all within limits | Consistent with an LTI device **within the tested levels, stimulus and repeats**; not a proof of linearity |
| `level_dependent` | H at two stimulus levels differs beyond the limit, or harmonic IRs appear under a sweep | Best linear approximation (Pintelon & Schoukens 2012; Schoukens et al. 2016) **at the stated level and stimulus class**; harmonic distortion reported separately; not a universal H |
| `time_varying` | Repeats or periods differ beyond the limit at the same level | Not a transfer function; the analyzer reports the variation and no single H |
| `not_evaluated` | Level pair or repeats not supplied | H is reported with the explicit statement that linearity and time invariance were not tested |

The small-signal response is the BLA at a stated small level. The operating-point-dependent response is the BLA at a stated level and offset. These are labels on the same estimator plus the stated stimulus; the analyzer never infers them.

## 4. Configuration management

- **1.0.0 is not modified.** Its file, index entry and hash `f4b840f3…d32b5` stay as released. The OWNER-004 approval remains in `approvals.json`.
- **2.0.0** is a new file and index entry. It copies every 1.0.0 setting with an identical value and adds:
  - `measurement_validity.transfer`: excitation threshold, response-null threshold, minimum valid bins, minimum coherence, minimum SNR, period consistency, truncation tail limits, acausal-energy limit, level-dependence and repeat limits;
  - `method_defaults.transfer`: estimator defaults, regularisation β, Welch segment, overlap and window, tail fraction, group-delay method;
  - new `analyzer_tolerances` keys for the M2.1 lab cases;
  - `product_acceptance` profiles listed by OWNER-005 (transparent, modern high-quality, character, vintage, embedded DSP, physical hardware) as **placeholders without targets** except the existing transparent draft. It also adds the OWNER-005 rule that intentional distortion, noise, quantisation and aliasing are not penalised in non-transparent profiles.

  It is a major version because it adds required keys. A 1.x reader cannot use it.
- Validation becomes version-aware: keys required from major version 2 are not demanded of 1.0.0, so 1.0.0 still loads and reproduces M1 results.
- **Default version on the M2 branch: 2.0.0 (decision flagged for review).** All 1.0.0 settings are identical in 2.0.0. A test enforces subset-equality. A CI step runs the M1 cases under `--config 1.0.0` and compares every check with the default run (`compare_lab_checks.py`), so M1 behaviour is demonstrably unchanged. Under 1.0.0 the M2.1 cases report ERROR `CONFIG_INVALID` (missing settings), so M1 reproduction selects the M1 cases.

## 5. Fixtures for M2.1 (specification §8)

Every fixture names a **known-correct processor** (time-domain implementation), an **independent closed-form reference**, and where meaningful a **deliberately defective** processor or capture that the checks must reject. IDs: LAB-TF-001 … LAB-TF-025 (analytic) and LAB-TF-N01 … (negative). Default conditions: Fs = 48 kHz. Aperiodic captures use a 2^16-sample record with zero padding. Periodic captures use P = 4096 with one warm-up and four analysed periods, unless the fixture states otherwise.

| # | Fixture | Correct processor | Independent reference | Defect that must be rejected |
|---|---|---|---|---|
| 1 | Unity gain | y = x | H = 1, τ = 0, h = δ | — (polarity and gain defects in 2, 3) |
| 2 | Fixed attenuation | y = g·x (−6.02 dB) | H = g | Gain 0.5 dB off → FAIL |
| 3 | Polarity inversion | y = −x | H = −1, phase π | Missing inversion → FAIL |
| 4 | Integer delay | y[n] = x[n−D] | H = e^{−jωD}, τ = D | Off-by-one delay → FAIL; IR re-aligned to peak (latency discarded) → mutation caught |
| 5 | Fractional delay | Periodic band-limited shift by d = 0.37 samples | H = e^{−jωd}, τ = d (exact on periodic bins, Nyquist not excited) | — |
| 6 | 1st-order low-pass | y = (1−a)x + a·y[n−1] | Closed-form \|H\|, φ, τ = (a cos ω − a²)/(1 − 2a cos ω + a²) | Wrong sign of a → FAIL |
| 7 | 1st-order high-pass | y = ((1+a)/2)(x − x[n−1]) + a·y[n−1] | Pole–zero product form | — |
| 8 | 1st-order all-pass | (a + z⁻¹)/(1 + a z⁻¹) by recursion | \|H\| = 1, τ = (1−a²)/(1+2a cos ω+a²) | — |
| 9 | Biquads | RBJ low-pass, high-pass, band-pass, peaking EQ (direct form I loop) | Coefficients evaluated by direct summation **and** by pole–zero product (self-check) | One coefficient perturbed → FAIL |
| 10 | Resonant low-pass | RBJ low-pass Q = 10 | as 9 | — |
| 11 | Notch | RBJ notch (zeros on the unit circle) | as 9; nulls masked, unwrap split at the null | — |
| 12 | Comb | Feedback comb y = x + g·y[n−D] | 1/(1 − g e^{−jωD}) | — |
| 13 | Linear-phase FIR | Symmetric Hann-windowed sinc, 63 taps | Direct summation; τ = 31 samples | — |
| 14 | Minimum-phase FIR | Product of zero pairs inside the unit circle (expanded taps) | Pole–zero product; zeros inside the unit circle | — |
| 15 | Known IIR | 4th-order cascade with stated poles and zeros | Pole–zero product form | — |
| 16 | Single echo | y = x + g·x[n−D], g = 0.02 (the M1 −34 dB case) | H = 1 + g e^{−jωD}; h[D] = g | — (detection is M2.2; here the IR must show it) |
| 17 | Multiple echoes | Three echoes | Sum of phasors | — |
| 18 | Spectral nulls | Feed-forward comb with g = −1 (exact zeros) | 1 − e^{−jωD} | Unwrapping across nulls → mutation caught |
| 19 | Band-limited excitation | Exponential sweep 20 Hz–20 kHz through a biquad | Reference inside the band; masks outside | Division through unexcited bins → mutation caught |
| 20 | Noisy capture | Seeded noise on the output, then on the input channel; Welch H1/H2 | Analytic bias predictions H1 = H, H2 = H(1+1/SNR) and the converse | Coherence used as a linearity proof → mutation caught |
| 21 | Inadequate excitation | Multisine without a band; single tone; silence | Masks name the band; ERROR `INSUFFICIENT_EXCITATION` | Interpolating H over the gap → FAIL |
| 22 | Truncated IR | Resonant IIR captured shorter than its decay | ERROR `CAPTURE_TRUNCATED` | Truncation check disabled → mutation caught |
| 23 | Incorrect capture sample rate | Declared rate mismatch; and a capture with a 0.1 % clock offset | ERROR `RATE_MISMATCH`; periodic mode ERROR `NON_STATIONARY` | Silent acceptance → FAIL |
| 24 | Nonlinear distortion | tanh soft clipper | Class `level_dependent`; acausal harmonic IRs under the sweep | Classification disabled → mutation caught |
| 25 | Time-varying processing | Gain modulated by a slow LFO | Class `time_varying`; no single H reported | — |

The `dsp_ids` claimed by these cases are added to `IMPLEMENTED_DSP_IDS` only when the measurement exists: DSP-001 frequency response, DSP-002 phase response, DSP-003 impulse response and DSP-004 group delay.

## 6. Dependencies and licensing

- M2.1 uses only the pinned NumPy 2.5.3 and SciPy 1.18.1 from the hashed locks, plus the standard library. Plots are hand-written SVG, so no plotting library is added.
- **Licence gate (OWNER-013), per stage:** before a stage adds any third-party component, the stage plan records its licence, the licence of its bundled libraries and how it is used. GPL/AGPL components are not incorporated into proprietary code without an approved licensing assessment, and running one in a separate process is not assumed to resolve the obligations. Published papers inform methods only. Their text, figures and code are not copied.
- Dependency updates follow `docs/DEPENDENCY_MANAGEMENT.md`. Nothing is auto-merged (OWNER-010).

## 7. Acceptance criteria for M2.1

1. All 25 mandatory fixtures exist as lab cases with closed-form expected values. Every check has a stated tolerance category, value and justification.
2. Each estimator, mask and diagnostic has at least one **mutation test**: the deliberately broken analyzer must turn at least one named lab case from PASS to FAIL or ERROR. Each defective processor must be rejected by the case that names it.
3. Invalid measurements are ERRORs with stable codes: insufficient excitation, truncated capture, rate mismatch, non-stationary capture, not-applicable method.
4. Every M1 test and lab case still passes. The M1 cases produce check-for-check identical tolerances, expected values and verdicts under configurations 1.0.0 and 2.0.0.
5. CI passes on macOS ARM64, Windows x64 and Linux x64. The cross-platform comparison is compatible, with no verdict disagreement and spreads within `platform_numerical`.
6. Reports, artifacts, plots and the completion report are produced from actual runs, with commands and commit references.

## 8. Roadmap M2.2 to M2.12 (planned; each stage separately authorised)

Each stage follows the same gate: stage plan update → implementation in reviewable commits → local tests → CI on three platforms with an `[evidence]` run → cross-platform comparison → stage completion report → independent review (ChatGPT) → owner authorisation of the next stage.

| Stage | Scope (from the specification §6) | Methods and references to verify at stage start | Key fixtures (correct / defective) | Depends on |
|---|---|---|---|---|
| **M2.2** Secondary paths and residual echoes | Weak echoes, secondary arrivals, delayed leakage, parallel-path alignment, IR residual analysis, pre/post-ringing, noise-dependent thresholds, false-positive/negative rates. Closes **M2-REQ-001** and LIM-01 | Detection on the M2.1 IR: main-lobe model (window/ringing kernel) subtraction, residual peak search; threshold from a noise model (noise-floor distribution of IR samples); ROC characterisation on seeded noise | M1 weak echo g = 0.02 at 37 samples; leakage at −40 dB; linear- and minimum-phase resampler ringing that must **not** be called echoes; echo-free responses for false-positive rates | M2.1 IR |
| **M2.3** Aliasing and reference convergence | Alias-frequency prediction, band-limited references, high-rate reference contract, convergence, independent decimation filters, residual classification, integrated unwanted energy, sideband discrimination | Folding formula (M1 spec); band-limited sawtooth/square Fourier series; DAFx literature on BLEP/BLAMP/ADAA for test signals; convergence across 1×/2×/4×/8× rates with an independently designed FIR decimator | Naive vs band-limited oscillators; FM with legitimate sidebands (must not be called alias); stochastic processes | M2.1 (filter validation) |
| **M2.4** Oversampling and resampling | Passband ripple, stopband, transition, images, decimation aliasing, DC gain, IR, latency, ringing, dry/wet alignment | Polyphase analysis; M2.1 transfer and IR on the resampler; draft SRC targets (ACCEPTANCE_CRITERIA) as provisional | Known half-band and windowed-sinc resamplers; defective: missing image filter, wrong delay compensation | M2.1, M2.3 |
| **M2.5** Nonlinear analysis | Static curves, harmonics vs level, IMD, two-tone/multitone, nonlinear residual, clipping, asymmetric DC, alias in nonlinear processors | Swept-sine harmonic IRs (Farina 2000; Novak et al. 2015); BLA and multisine nonlinear-distortion detection (Pintelon & Schoukens); IMD per AES17 where applicable | Polynomial nonlinearities with closed-form harmonics; tanh, hard clip; asymmetric clipper; intentional character (not penalised, OWNER-005) | M2.1, M1 THD |
| **M2.6** Oscillator and wavetable | Tuning, harmonic amplitude/phase, purity, interpolation error, mipmap transitions, frame scanning, hard sync, FM/PM sidebands, folding, unison | Fourier series of ideal waveforms; Bessel-function FM sidebands; interpolation error bounds | Analytic band-limited tables; deliberately mis-indexed tables; mipmap switch discontinuity | M1 frequency, M2.3 |
| **M2.7** Stereo and multichannel | Correlation, inter-channel phase, gain mismatch, isolation, crosstalk, mid/side, mono compatibility, width vs frequency, LF coherence. Closes LIM-12 (stereo part) | Correlation definition (M1 spec); per-band coherence via M2.1 cross-spectra | Known channel delays, gains, crosstalk matrices, anti-phase material | M2.1 |
| **M2.8** Dynamics and envelopes | Static curves, threshold, ratio, knee, attack/release, gain reduction, makeup, linking, transient distortion, LF gain modulation, limiter scope | Giannoulis, Massberg & Reiss (JAES 2012) compressor model; explicit crossing definitions | Reference compressors with known parameters; defective knee or release | M2.1, M1 levels |
| **M2.9** Reverb and delay | EDC, Schroeder integration, EDT/T20/T30, RT60, per-band decay, early reflections, echo density, feedback stability, delay accuracy, modulation artefacts, long tails, stereo decay | Schroeder (1965) backward integration; ISO 3382-1 decay definitions (verify edition); noise-floor compensation (Lundeby et al. 1995, verify) | Synthetic exponential decays with known T60, multi-slope decays, noise-floor cases | M2.1 IR |
| **M2.10** Measurement uncertainty | Formal budget: numerical, reference-model, resolution, leakage, noise, duration, frequency estimation, conditioning, intervals where justified, detection limits, repeatability, cross-platform variation. Closes M2-REQ-002/004 and LIM-08/09 if supported | GUM (JCGM 100:2008) framework; Bendat & Piersol random/bias error formulas; Monte Carlo on seeded fixtures | Fixtures with known noise to verify coverage; no interval reported without a validated model | All earlier stages |
| **M2.11** Numerical recovery and integrity | NaN/Inf recovery, state contamination, overflow, denormals, extreme parameters, feedback instability, reset recovery. Extends DSP-022 | Mock stateful processors with injectable faults; recovery time definition | Processors that recover / never recover / recover only after reset | M2.1 processors |
| **M2.12** Final validation | Whole-suite validation: analytic references, correct and defective processors, boundary conditions, mutations, cross-platform comparison, reproducible environments, documentation. Review before M3 | — | — | All |

Deferred by OWNER-012: polyphonic and perceptual pitch (M2-REQ-007) are not in M2.

## 8a. M2.1 corrective actions (review of 2026-11-30)

The independent review of `eec62d4` found ten issues (LAB-M2-001…010). They were corrected within M2.1, without starting M2.2, by method revisions 2 of `transfer.h-estimate`, `impulse.response` and `transfer.linearity-assessment`, configuration 3.0.0 (superset of 2.0.0, no value changed), 14 new lab cases (LAB-TF-026…034, LAB-TF-N06…N10) and new pytest regression and mutation tests. The existing case identifiers are kept (OWNER-017). Dispositions, before/after evidence and residual limitations: `docs/reports/M2_1_CORRECTIVE_ACTION_REPORT.md`. Mathematics: `docs/MEASUREMENT_MATHEMATICS.md` "Corrective actions".

## 8b. Owner decisions D7, D8 and engineering decisions E1–E3 (2026-11-30)

Configuration 3.0.0 approved (D7); bit-identical repeats stay unverified, no artificial noise (D8, requirement M2-REQ-008); LAB-TF-011 keeps its grid with a finer-grid characterisation (E1); implementation, discretisation and total group-delay error separated, with a fixed accuracy requirement for absolute claims (E2); IR-ramp values from circular data qualified by their wrap bound (E3). Configuration 4.0.0 is the default (OWNER-023). Response: `docs/reports/M2_1_ENGINEERING_DIRECTION_RESPONSE.md`. Formal M2.1 acceptance pending; M2.2 not started.

## 8c. Final M2.1 corrections (acceptance review of 2026-12-01)

Conditional acceptance of `420ac01`. Corrected: phase-difference boundary (LAB-M2-011), zero-mean periodic stationarity (LAB-M2-012), absent impulse-response peaks (LAB-M2-013, M2.1 part) and zero-valued arguments (LAB-M2-014). Configuration 4.0.0 unchanged. The M2.2 part of LAB-M2-013 is part of the M2.2 acceptance criteria in `docs/M2_2_IMPLEMENTATION_PLAN.md`. Report: `docs/reports/M2_1_FINAL_CORRECTIVE_ACTION_REPORT.md`.

## 8d. M2.2 targeted closure (review document 13, 2026-12-01)

The M2.2 candidate (configuration 7.0.0, `impulse.secondary-paths` revision 3, frozen at `adfe0c2`) is not modified.

The closure adds the following:
- contract-level tests for the three mutations not exposed at classification level;
- the M2.1 maintenance addendum;
- the orchestration-layer measurement gate and runtime guard (`src/dsp_lab/runner/`);
- the runtime and evidence-retention policies;
- retained compact fixtures (`tests/fixtures/m2_2/retained/`);
- the proposed M2.2 baseline manifest.

Three findings need decisions: F-M2.2-C1 (narrow-band self-masking, enforced as a scope restriction) and F-M2.1-A1 and F-M2.1-A2 (comparator gaps). Status and recommendation: `docs/reports/M2_2_TARGETED_CLOSURE_REPORT.md`. The M2.3 specification is `docs/M2_3_IMPLEMENTATION_PLAN.md` (final readiness revision); M2.3 production code is not authorised.

## 9. Risks and open decisions for the reviewer

1. **Default configuration 2.0.0 on the M2 branch** (§4): proposed, with equivalence evidence. The alternative is to keep 1.0.0 as default and require `--config 2.0.0` for M2.1 cases.
2. **Validity thresholds of M2.1** (excitation, null, coherence, SNR, truncation, acausal energy, level and repeat limits) are provisional engineering settings, like the M1 validity settings (LIM-09). M2.10 is the stage that can derive them from an uncertainty budget.
3. **Group-delay method choice:** phase difference by default and the IR ramp only for fully excited, fully captured responses. The discretisation error of the phase-difference method is reported, not hidden.
4. **Scope line between M2.1 and M2.2:** M2.1 shows echoes in the measured IR and checks their values on known fixtures. Automatic echo *detection* with thresholds and false-positive rates is M2.2.
5. Tag push and branch protection remain owner actions (`docs/governance/REPOSITORY_SETTINGS.md`).

## 10. References

Full citation records, with verification date, applicability and licensing notes, are in `docs/RESEARCH_LIBRARY.md`, section "M2.1".

## 11. M2.1 as implemented: deviations from this plan

| Plan item | As implemented | Reason |
|---|---|---|
| Aperiodic fixtures on a 2^16-sample record | Unit impulse of 2^15 samples, N = 2^16 (truncation fixture 2^18, N = 2^19) | N = len x + len y rounded up to a power of two |
| Fixture 19: sweep 20 Hz–20 kHz | Faded sweep 100 Hz–10 kHz through an RBJ peaking filter, 2^16 + 2^14 samples | A clearly band-limited stimulus exercises the mask on both sides |
| Phase unwrapping split at invalid bins only (§3.3) | **Also split at unresolved steps** (> `max_phase_step_rad`, π/2) | A unit-circle zero *between* bins (notch, linear-phase FIR stopband) gives a ~π step that no per-bin mask catches; joining across it would guess the sign |
| Group delay validated against the analytic value | Phase-difference method checked against the exact central difference of the analytic phase (implementation), with its discretisation error reported; IR-ramp method checked against the analytic group delay | A check of the phase-difference method against analytic τ, with the discretisation term in the bound, was tautological (margin 1.000); see the completion report |
| Sweep harmonic test as linearity evidence | Kept in the lab fixtures; **opt-in** on the command line (`--sweep-harmonics`) | Capture noise also appears at negative time (LIM-41) |
| CLI report type | `analyse`-type report with a MEAS-TF record; schema unchanged | `report_type` is an enum in schema 2; avoiding a schema change keeps historical compatibility |
| Configuration default | 2.0.0 on the development branch | Pending owner decision D1 (procedure step 5) |

