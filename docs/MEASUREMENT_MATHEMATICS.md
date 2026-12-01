# Measurement mathematics — proposed specification
Use float64 analysis, explicit sample rate and finite checks. All dB quantities specify reference and bandwidth.
- RMS = sqrt(mean(x²)); sample peak = max(abs(x)); dBFS amplitude = 20 log10(A/1), power = 10 log10(P/1). Zero is minus infinity represented explicitly.
- FFT: X[k]=sum(x[n]w[n]exp(-j2πkn/N)); coherent gain=sum(w)/N; one-sided peak amplitude=2|X|/sum(w) except DC/Nyquist. ENBW=Fs sum(w²)/sum(w)². For PSD use Fs sum(w²) normalization and double interior bins; integrate PSD times bin width. Do not confuse amplitude and PSD.
- THD=sqrt(sum harmonic RMS²)/fundamental RMS. THD+N=RMS residual after calibrated fundamental removal / fundamental RMS, with stated bandwidth. Use coherent bins or fitted sine and validated window integration. IMD: document tone ratios, frequencies, product bins and reference; distinguish folded products.
- Alias: for a harmonic f, folded frequency=abs(((f+Fs/2) mod Fs)-Fs/2). This predicts frequency, not amplitude. Use analytic bandlimited references where possible; otherwise render increasing rates, apply independently designed anti-alias FIR, align known delay, check convergence. Report residual separately from proven alias components; legitimate FM sidebands and stochastic variation are not automatically aliasing. No assumption that 192 kHz is alias-free.
- Transfer H(f)=Y(f)/X(f) in valid excited bins for LTI conditions; report magnitude 20log10|H|, unwrapped phase, group delay in seconds=-dφ/dω (ω rad/s). Use impulse or sweep, exclude ill-conditioned bins.
- Latency: known impulse or cross-correlation with fractional refinement if justified; distinguish musical delay from processing latency. Null compare only after documented time/gain alignment; report raw and aligned residual, no hidden gain fitting.
- Pitch cents=1200 log2(f_meas/f_ref); tuning estimator tested on off-bin tones.
- Reverb: backward integrate h², normalize to initial energy; fit specified decay interval (e.g. T20 -5 to -25 dB, extrapolate to 60 dB); account for noise floor and non-exponential decay. Stereo per channel and band.
- Dynamics: static curve above threshold T: y=T+(x-T)/R in dB for hard knee; attack/release crossing definition explicit, compare stepped levels and stereo detector.
- Correlation=cov(L,R)/(σLσR), undefined for zero variance; mono=(L+R)/2. Report channel RMS separately.
- Real time deadline=N/Fs seconds; report elapsed/deadline, p50/p95/p99/p99.9/max and overrun count; instrumented driver tests distinct from offline throughput.
- True peak and loudness: implement or use verified BS.1770-compatible method and official conformance fixtures, not ordinary sample peak.
## Self-test fixtures
Known sine amplitude/frequency, DC, two-tone, analytic biquad, integer/fractional delay, known harmonic mix, seeded noise, known aliased oscillator, synthetic exponential decay, known stereo cancellation. Include negative tests for incorrect scaling, missing files, NaN, wrong rate, wrong length and bad threshold. Use independent expected values, tolerances justified by numerical uncertainty.

## M2.1 — transfer functions, phase, group delay and impulse responses (implemented)

Implemented in `dsp_lab.analysis.transfer` (method `transfer.h-estimate` rev 1), `dsp_lab.analysis.impulse` (`impulse.response` rev 1) and `dsp_lab.analysis.linearity` (`transfer.linearity-assessment` rev 1). Validated by LAB-TF-001…025 and LAB-TF-N01…N05 against `dsp_lab.reference.transfer`. Settings come from measurement configuration 2.0.0 (`measurement_validity.transfer`, `method_defaults.transfer`). Notation: x stimulus, y capture, Fs sample rate, N DFT length, ω_k = 2πk/N rad/sample, f_k = k·Fs/N.

### Estimators

| Estimator | Use | Definition | Exactness / assumption |
|---|---|---|---|
| Aperiodic division | Deterministic stimulus with a silent tail (impulse, sweep) | N = 2^⌈log2(len x + len y)⌉; X = DFT_N(x), Y = DFT_N(y); H[k] = Y[k]/X[k] on valid bins only | Exact for an LTI device whose response is complete in the capture: linear convolution fits in N, so nothing wraps |
| Periodic steady state | Periodic stimulus (Schroeder multisine) | Capture = W warm-up periods + M ≥ 2 analysed periods; Ȳ = mean of the analysed periods' P-point DFTs; H = Ȳ/X_P | Exact for an LTI device whose response decays within the warm-up, including IIR and ideal fractional delays (circular convolution in steady state) |
| Welch H1 / H2 | Random or noisy captures | Periodic Hann segments, stated length and overlap; G_xx = Σ\|X_s\|², G_yy = Σ\|Y_s\|², G_xy = Σ X_s* Y_s; H1 = G_xy/G_xx, H2 = G_yy/G_xy*; γ² = \|G_xy\|²/(G_xx G_yy) | H1 is unbiased for uncorrelated output noise only, and biased by 1/(1 + G_nn,x/G_xx) with input-measurement noise. H2 is unbiased for input-measurement noise only, and biased by (1 + G_nn,y/(\|H\|² G_xx)) with output noise (Bendat & Piersol). Both are reported; neither is chosen as "the" H |

Coherence is a validity indicator only. It falls with noise, nonlinearity, time variance and window bias. A deterministic stimulus through a nonlinear device can still give γ² = 1, so coherence is never used as evidence of linearity.

### Validity masks (per bin, reason code in the result)

| Code | Rule (2.0.0 value) | Effect |
|---|---|---|
| `not_excited` | 10·log10(\|X\|²/max\|X\|²) < `excitation_threshold_db` (−60) | No H, no phase, no group delay. Never divided, never interpolated |
| `low_snr` | With a noise-only capture: 10·log10(\|Y\|²/\|N\|²) < `min_snr_db` (20) | As above |
| `low_coherence` | γ² < `min_coherence` (0.5) | As above |
| `response_null` | \|H\| < max\|H\| · 10^(`response_null_db`/20) (−120 dB) | Magnitude kept as an upper bound; phase and group delay masked |
| (ERROR) `INSUFFICIENT_EXCITATION` | Fewer than `min_valid_bins` (16) valid bins, or no stimulus energy | Measurement invalid |
| (ERROR) `NON_STATIONARY` | Periodic mode: max over periods of RMS(y_p − ȳ)/RMS(ȳ) > `max_period_deviation_db` (−40 dB) | Not in steady state: time variance, clock offset, unsettled response or excessive noise |
| (ERROR) `CAPTURE_TRUNCATED` | RMS of the last `tail_fraction` (5 %) of the capture > `capture_tail_max_db` (−100 dB) re peak; with a noise capture, > noise RMS + `tail_above_noise_max_db` (6 dB) | Response not complete in the capture |
| (ERROR) `RATE_MISMATCH` | Declared capture rate ≠ stimulus rate | Never resampled |

### Magnitude, phase and unwrapping

- Magnitude 20·log10\|H\| dB re unity. Phase wrapped φ_w = angle(H) ∈ (−π, π], in rad and degrees.
- **Unwrapping** runs only inside contiguous phase-valid runs. Each step adds the principal value Δφ_k = angle(H[k+1]·conj(H[k])). A run is also split where \|Δφ_k\| > `max_phase_step_rad` (π/2). Such a step means the phase is not resolved at this frequency resolution, for example a unit-circle zero between two bins (notch, linear-phase FIR stopband) or a group delay beyond N/4 samples. The sign of the jump is then unknown, and joining across it would be a guess. Each run starts at its wrapped value. The run boundaries are reported.
- A phase error against a reference is measured as \|angle(H·conj(H_ref))\|, which has no 2π ambiguity.

### Group delay τ(ω) = −dφ/dω

Reported in samples and in seconds (τ_s = τ/Fs).

1. **Phase difference (default):** τ[k] = −angle(H[k+1]·conj(H[k−1]))/(2Δω), Δω = 2π/N. It is evaluated only where bins k−1, k and k+1 are phase-valid and both single steps are resolved. Segment edges are not extrapolated. The discretisation error is (Δω²/6)·φ‴(ω) + O(Δω⁴), so it grows with the curvature of the group delay and with coarser resolution. Example: multiple echoes at P = 4096 give 7.4 samples of error at the sharpest features; see the M2.1 completion report.
2. **IR ramp (Smith):** τ[k] = Re{DFT(n·h[n])[k] / DFT(h[n])[k]}, where n is the signed time of each circular sample and h = IDFT(H). Revision 2: periodic and Welch estimates use the centred index n − N for n ≥ ⌈N/2⌉ (odd N symmetric, −(N−1)/2 … (N−1)/2; even N assigns the midpoint N/2 to −N/2, a documented convention); revision 1 used n ≥ ⌊N/2⌋, which put index (N−1)/2 of an odd N at −(N+1)/2 (LAB-M2-002). Aperiodic estimates use the capture window [−len x, len y). It is exact (logarithmic derivative, no differentiation error) for a response that fits the buffer. It needs every bin valid (masked bins leave h unknown), so otherwise the analyzer returns NOT_APPLICABLE.

### Impulse response

- **Direct impulse:** raw[n] = y[n]/A for a single impulse of amplitude A at index n₀. Time t = n − n₀. causal = raw[n₀:], and the pre-stimulus samples raw[:n₀] are kept. **The response is never shifted to its peak**, so latency stays as the peak time.
- **Regularised deconvolution:** H_reg = Y X*/(\|X\|² + β·max\|X\|²), h = IDFT(H_reg) (Kirkeby & Nelson 1999). β = 0 is allowed only when every bin passes the masks (finding F1). The bias max(β·max\|X\|²/(\|X\|² + β·max\|X\|²)) over valid bins is reported. The in-band relative deviation of the regularised response is bounded by that bias (checked in LAB-TF-019).
- **Time regions (aperiodic):** causal t ∈ [0, len y) and negative time t ∈ [−len x, 0). Harmonic responses of a nonlinear device under an exponential sweep appear at negative time (Farina 2000).
  - The acausal-energy ratio beyond a guard of `acausal_guard_ms` (10 ms) excludes the pre-ringing of the band-limiting regularisation kernel near t = 0. Measured on an LTI biquad with a 100 Hz–10 kHz sweep: total acausal energy 0.24 of the total, all of it kernel pre-ringing; beyond the guard, 3e-8. tanh: about 0.99.
  - Capture noise also lands at negative time. The test is therefore opt-in on the command line and meaningful only for high-SNR captures (LIM-41).
- **Periodic:** circular IR of one period. The energy in its last `tail_fraction` is the time-aliasing indicator.

### Linear, nonlinear and time-varying behaviour

| Class | Evidence | Meaning of H |
|---|---|---|
| `time_varying` | Repeat test: d_rep = max\|H₁ − H₂\|/max\|H₁\| > `max_repeat_deviation` (0.01). Checked first | No single H |
| `level_dependent` | Level test: d_lvl > `max_level_deviation` (0.01), or (opt-in) sweep negative-time energy > `max_acausal_energy_ratio` (1e-6) | Best linear approximation at the stated level and stimulus class (Pintelon & Schoukens 2012), not universal. Harmonic distortion reported separately (M2.5) |
| `lti_consistent` | Repeat **and** level tests within limits | Consistent with LTI within the tested conditions; not a proof |
| `not_evaluated` | Evidence missing | H under an unverified LTI assumption |

The small-signal response and the operating-point response are the same estimator, labelled with the stated stimulus level and offset.

### Corrective actions (method revisions 2, review of 2026-11-30)

`transfer.h-estimate` r2, `impulse.response` r2, `transfer.linearity-assessment` r2. Evidence and before/after numbers: `docs/reports/M2_1_CORRECTIVE_ACTION_REPORT.md`.

**Delay ambiguity (LAB-M2-001).** A periodic steady state is invariant under a shift by whole periods: delays D, D + P and D + 2P give identical captured periods, hence identical H, phase, group delay and circular IR. From periodic (and Welch-segment) data a delay is therefore known only modulo P; every group delay and IR peak time from such data carries `absolute: false` and `modulus_samples: P`. Only an aperiodic capture (linear deconvolution, N ≥ len x + len y) places a response on an absolute time axis, the window [−len x, len y). Each method also has a representative range:
- phase difference: a step of 2πτ/N per bin is resolved only below `max_phase_step_rad` (π/2), so |τ| < N/4; beyond it the value is either absent (unresolved steps) or aliased by a multiple of N;
- IR ramp: the time index (centred, or the aperiodic window); a response that does not decay within the buffer is time-aliased. Periodic/Welch results report a **wrap sensitivity**: the largest change of τ over the bins when the samples beyond |t| = N/4 are moved by one period. It is at rounding level when the response lies within |t| < N/4 and large when it does not (LAB-TF-031, -033).
- Aperiodic default grid: N = next_pow2(max(len x + len y, 4·max(len x, len y))), so the capture window lies inside the phase-difference range and both methods are absolute. With the revision-1 grid N = next_pow2(len x + len y) a delay above 3N/4 aliased to D − N without any flag (LAB-TF-027: 50 000 → −15 536).

**Per-bin stationarity (LAB-M2-003).** Besides the global RMS deviation of the periods (unchanged, an ERROR), each excited bin k is checked: d_k = sqrt(mean_p |Y_p[k] − Ȳ[k]|²) relative to max(|Ȳ[k]|, f), f = max|Ȳ| · 10^(response_null_db/20); bins with 20 log10(d_k / max(|Ȳ[k]|, f)) > `max_period_deviation_db` are masked `non_stationary`. A weak component that varies from period to period no longer hides under a strong stable one (LAB-TF-029). Variation identical in every analysed period, or slower than the analysed span, is not detectable; bins at the floor f are counted as not assessable.

**Periodic stimulus contract (LAB-M2-004).** The stimulus is either one period (a template) or the complete played stream: a whole number of periods, each equal to the first within `max_stimulus_period_deviation` (1e-6) of the stimulus peak, and as long as the capture. Otherwise ERROR `STIMULUS_NOT_PERIODIC` (wrong period, incomplete period, inconsistent amplitude or phase) or `LENGTH_MISMATCH`.

**Evidence integrity (LAB-M2-005).** For a level test the stimuli must be scaled copies: g = ⟨x_a, x_b⟩/⟨x_a, x_a⟩, shape residual r = ‖x_b − g x_a‖/‖g x_a‖ ≤ `max_stimulus_shape_deviation` (1e-4), and |20 log10|g|| ≥ `min_level_difference_db` (6 dB); the measured levels and gain are recorded. Each test has a status: `evaluated`, `rejected` (evidence not valid for the test), `insufficient` (no common valid bin, or common coverage below `min_common_coverage` = 0.9), `unverified` (level stimuli not supplied, or a repeat bit-identical to the primary capture). Only evaluated tests support a classification; otherwise the result is `insufficient_evidence` (not nonlinearity, not time variance). Revision 1 counted a missing common band as "exceeded" and accepted identical stimuli as a level test.

**Truncation (LAB-M2-007).** On the last `tail_fraction` of the capture three statistics are judged: the RMS (revision 1), the peak (`capture_tail_peak_max_db`, −100 dB re capture peak) and the largest RMS over windows of `tail_window_samples` (256). With a noise capture each is compared with the same statistic of the noise capture's final window (`tail_above_noise_max_db` for the RMS values, `tail_peak_above_noise_max_db` for the peak). A late isolated echo at −66 dB in a 200 000-sample capture has a tail RMS of −106 dB and passed revision 1 (LAB-TF-N08). A capture-convergence diagnostic reports max|H(full) − H(without the tail)|/max|H|. Passing shows only that no response above the limits is present near the end of the capture; **a finite capture cannot prove that no later echo exists.**

**Reconstruction policy for invalid bins (LAB-M2-008).** Regularisation bounds amplification but does not make low-SNR, low-coherence or non-stationary data reliable; zeroing masked bins would instead convolve the response with the masking kernel. Both reconstructions are therefore kept and quantified:
- raw: h = IDFT(H_reg) over all bins (revision 1, unchanged);
- validated: h_v = IDFT(H_reg·M), M the valid-bin mask; h_v = h_true ⊛ k_M (circular), with k_M = IDFT(M), whose peak sidelobe is reported (`masking_kernel_peak_sidelobe_db`; LAB-TF-030 checks h_v against direct cosine synthesis);
- invalid-bin contribution c = h − h_v: max|c| is the raw IR's trust floor; its energy ratio is reported;
- with a noise capture: the noise IR (noise spectrum through the same reconstruction) gives noise floors for raw and validated, and a feature must exceed them by `min_snr_db` to be trusted; each valid bin's noise is ≤ 10^(−min_snr_db/20)·|H| (statistical);
- bias: the regularisation bias on valid bins (revision 1).
The reported peak (time and value) is the validated reconstruction's. Revision 1 reported the raw peak, so an interference burst twice the direct path became the reported arrival at t = 500 (LAB-TF-N10).

### Engineering decisions E1–E3 and owner decision D8 (configuration 4.0.0)

Evidence and numbers: `docs/reports/M2_1_ENGINEERING_DIRECTION_RESPONSE.md`.

**Error components of a group delay (E2).** Three quantities are kept apart, in the analyzer's `error_budget` metadata and in the lab cases:
- *implementation error*: the computed value minus the exact value of the same formula on the same grid. For the phase difference, a phase error δφ per bin moves τ by at most δφ·N/(2π) samples (`phase_error_sensitivity_samples_per_rad`), so the same phase error weighs more on a finer grid. The lab check against the exact central difference keeps its derived bound `tf_phase_rad / dw` (unchanged).
- *discretisation error*: the exact central difference minus the true derivative, (Δω²/6)·φ‴(ω) + O(Δω⁴); recorded in every LAB-TF case (`gd_phase_difference_discretisation_samples`), not estimated by the analyzer.
- *total measurement error*: implementation + discretisation + noise, bias and drift. **Not estimated and not claimed** (uncertainty `not_estimated`, M2.10).

**Absolute numerical accuracy requirement (E2), `analyzer_tolerances.values.gd_absolute_numerical_accuracy_samples` = 1 × 10⁻⁶ samples.** Used wherever a lab case claims an absolute group delay (a pure delay D, which has no discretisation error: τ = D exactly). It is a fixed number of samples, so a finer DFT grid cannot loosen it. Derivation of the margin: for a pure delay |H_k| = 1 and the FFT gives H_k with relative error ε_H ≲ log₂N·ε (ε = 2.2 × 10⁻¹⁶); the product H_{k+1}·conj(H_{k−1}) then has a phase error ≤ 2ε_H, so the phase-difference error is ≤ ε_H·N/(2π) ≈ 7.4 × 10⁻¹⁰ samples at N = 2²⁰. The IR ramp of a pure delay rounds to about ε·D. Largest measured error over the 15 absolute-claim checks: 2.2 × 10⁻¹¹ samples (LAB-TF-026, aperiodic, N = 2¹⁶). The requirement leaves a margin of more than 1000 up to N = 2²⁰; by the linear model it would be reached near N ≈ 2³⁰, where it fails visibly instead of loosening. It is a numerical requirement on exact fixtures, not a measurement accuracy.

**IR-ramp qualification (E3), `measurement_validity.transfer.max_ir_ramp_wrap_sensitivity_samples` = 1 × 10⁻⁶ samples.** Circular (periodic or Welch) data cannot say whether a sample at |t| > N/4 belongs at t or at t ∓ N. Moving those samples by one period (t' = t − sign(t)·N) leaves H_k unchanged and changes the ramp numerator by −N·Σ_{|t|>N/4} sign(t) h(t) e^{−jω_k t}, so the per-bin **wrap sensitivity** is the identity

  s_k = |τ_k(t) − τ_k(t')| = N·|Re{ Σ_{|t|>N/4} sign(t) h(t) e^{−jω_k t} / H_k }|,

and by the triangle inequality the **wrap bound** w_k = N·‖h_{|t|>N/4}‖₁ / |H_k| ≥ s_k on every bin. A bin is *qualified* when w_k ≤ L. Unqualified bins carry no group-delay value (NaN); their raw values, s_k and w_k are kept as artifacts. Statuses: `qualified`, `partially_qualified`, `unqualified`, `not_required` (aperiodic: the capture window is an absolute time axis; phase difference: values exist only where every step is resolved).
- *Why w_k, not s_k:* s_k can be small in a bin by a chance cancellation of the real part (on a float32-quantised capture 17 of 2049 bins had s_k ≤ 10⁻⁶ although their errors reached 3.7 × 10⁻⁵ samples); w_k cannot cancel.
- *Why L = 10⁻⁶ samples:* the IR ramp is claimed exact up to rounding, and the lab bound for that claim is `gd_ir_ramp_samples` = 10⁻⁶ samples. A value that may change by more than the claimed accuracy under an assignment the data cannot decide cannot be shown to meet the claim, so it is not qualified. Equivalently, a qualified bin has outer content ‖h_{|t|>N/4}‖₁ ≤ L·|H_k|/N (2.4 × 10⁻¹⁰·|H_k| at N = 4096). The two keys are separate settings in different categories (lab tolerance vs measurement validity) that are equal by design.
- *What it is not:* not an error bound. (1) A response folded by a whole period lands inside |t| < N/4 and leaves w_k at rounding level: an arrival at P + 100 is qualified and its value is that of the folded device, 4096 samples from the absolute device's (LAB-TF-038); only `absolute: false` and an aperiodic capture reveal it. (2) Noise inside |t| < N/4 is not in w_k; under stationary noise the inner noise term is about w_k/4, which is the only reason w_k also guards against noise. (3) Per bin, the actual error can exceed s_k (observed ratios up to 603 on clean data, where both are at rounding level). (4) It is conservative: genuine content beyond N/4 also raises w_k (LAB-TF-010, Q = 10: computed error 1.6 × 10⁻⁷, unqualified; LAB-TF-037: echo at 1537, error within 10⁻⁶, unqualified because it cannot be told from one at 1537 − P). In practice, IR-ramp values from noisy periodic captures are not qualified; use the phase-difference method (the default) or an aperiodic capture.

**Near-null characterisation (E1).** LAB-TF-011 keeps its documented grid. LAB-TF-035 measures the same notch on the revision-2 default grid N = 2¹⁷: the IR-ramp error is within the unchanged 10⁻⁶ bound on every conditioned bin except the two straddling the zero (worst 1.28 × 10⁻⁶ at 0.12 Hz from the zero, |H| = −58 dB; 5.4 × 10⁻⁸ elsewhere). A per-bin or condition-dependent error estimate is requirement M2-REQ-009 (M2.10).

**Deterministic repeats (D8, OWNER-022).** A repeat bit-identical to the primary capture stays `unverified` until independent execution can be shown (M2-REQ-008). Noise is never added to software renders to separate them; the lab's `lti_consistent` fixtures model physical captures, in which every capture (primary, repeat and level) has its own converter noise and a noise-only reference (LAB-TF-036, LAB-TF-N07).

### Final M2.1 corrections (acceptance review of 2026-12-01; `transfer.h-estimate` revision 4, `impulse.response` revision 3)

**Phase-difference group delay (LAB-M2-011).** Revisions 1–3 computed τ_k = −angle(H_{k+1}·conj(H_{k−1}))/(2Δω) wherever both adjacent principal steps d_{k−1}, d_k satisfied |d| ≤ s_max (`max_phase_step_rad`). The two-bin angle is the principal value of d_{k−1} + d_k, which can reach 2·s_max. Two consequences:
- for s_max > π/2 it wraps: N = 4096, D = 1536, d = −135° each, sum −270° wraps to +90°, so τ = −512 (review counterexample, reproduced);
- at s_max = π/2 a sum of exactly −π rounds to ±π: D = ±N/4 gave values of both signs (reproduced: D = 1024 had median −1024).

Revision 4 uses the two resolved increments directly:

  τ_k = −(d_{k−1} + d_k) / (2Δω),  d_j = angle(H_{j+1}·conj(H_j)),  used only where |d_{k−1}|, |d_k| ≤ s_max < π.

Each accepted d_j is the true adjacent increment of any response whose true steps lie in [−s_max, s_max], and the sum is never wrapped again. τ is therefore exactly −Δφ_unwrapped/(2Δω) of the phase reported by `unwrap_segments` (tested). The representative range in the metadata is computed from the configured step, |τ| ≤ s_max·N/(2π) (N/4 at the default π/2), instead of a fixed N/4. Steps at exactly the boundary may be accepted or rejected by rounding, but an accepted value is never wrong. s_max must lie in (0, π); otherwise ERROR `BAD_THRESHOLD`.

**Zero-mean periodic stationarity (LAB-M2-012).** The global check returned −∞ dB whenever the mean period was zero, including when the periods cancel (x, −x, x, −x). Three states are now distinguished, globally and per bin:

| State | Condition | Global result | Per bin |
|---|---|---|---|
| `nonzero_mean` | RMS of the mean period > 0 | 20·log10(max deviation / mean RMS); −∞ only for identical periods | ratio to max(\|Ȳ_k\|, floor) |
| `zero_mean_with_variation` | mean period = 0 but a period deviates | +∞ dB → ERROR `NON_STATIONARY` ("the analysed periods cancel") | +∞ → `non_stationary` |
| `silent` | every analysed period exactly 0 | no value (not assessable) | `bins_silent`, not assessable |

**Absent impulse-response peaks (LAB-M2-013, M2.1 part).** `argmax` of an all-zero response is 0, so a silent capture reported an arrival at t = 0 with value 0. A response with no non-zero finite sample now has `peak_present: false` and no peak time or value, in direct, aperiodic and periodic reconstruction, for the raw and the validated response alike. A genuine arrival at t = 0 is still reported. The CLI reports the metric `ir_peak_present` and a note. Secondary-path trust is M2.2 (`docs/M2_2_IMPLEMENTATION_PLAN.md`).

### References and independence

`dsp_lab.reference.transfer` imports only NumPy and the standard library, and evaluates expected values in several independent forms:
- direct summation of the coefficient polynomials, B(e^{jω}) = Σ b_n e^{−jωn};
- pole–zero products, with closed-form quadratic roots for biquads;
- first-order closed forms, for example the one-pole low-pass τ = (a cos ω − a²)/(1 − 2a cos ω + a²) and the high-pass τ = ½ + low-pass term;
- the polynomial-ramp group-delay formula, τ = Re{Σ n b_n e^{−jωn}/B} − Re{Σ n a_n e^{−jωn}/A};
- partial fractions for impulse responses.

The mock devices (`dsp_lab.signals.processors`) are time-domain recursions with no FFT. The analyzers cannot import either module (`tests/analytic/test_transfer_reference.py`). SciPy appears only as a third implementation in tests (`lfilter`, `csd`, `welch`, `coherence`).

### M2.1 tolerances (analyzer_tolerances, configuration 2.0.0)

| Key | Value | Justification (a priori) |
|---|---|---|
| `tf_complex_rel` | 1e-9 | float64 FFT error ~log2(N)·ε·max\|Y\| (~1e-14 relative for N ≤ 2^18), amplified by max\|X\|/\|X[k]\| ≤ 10³ at the −60 dB excitation threshold (≤ ~1e-11); recursion rounding ~n·ε. Leaves ≥ 100× margin. Measured worst: 1.8e-11 (LAB-TF-022, N = 2^19) |
| `tf_conditioned_range_db` | 60 | Scope of the phase, dB and group-delay checks: bins within 60 dB of max\|H_ref\|, where the relative error is ≤ 1e-9 × 10³ |
| `tf_magnitude_db` | 1e-5 | Relative error ≤ 1e-6 on conditioned bins → ≤ 8.7e-6 dB |
| `tf_phase_rad` | 1e-6 | Same relative bound in radians |
| `tf_phase_step_rad` | 2e-6 | A step is the difference of two phases |
| phase-difference group delay | `tf_phase_rad`/Δω | Implementation check against the exact central difference of the analytic phase; derived, no separate key |
| `gd_ir_ramp_samples` | 1e-6 | IR-ramp rounding on conditioned bins. Measured worst: 1.6e-7 (Q = 10). Holds only for a response that decays within the buffer (otherwise the ramp reports its wrap sensitivity) and on the grid of each fixture: near a unit-circle zero the rounding grows roughly as 1/\|H\|², so LAB-TF-011 stays on its documented N = 2^16 (1.10e-7); on N = 2^17 a bin 0.12 Hz from the zero gives 1.28e-6 (LIM-53). Unchanged in 3.0.0 |
| `ir_abs` | 1e-12 | Recursion rounding < 1e-13 over the compared spans; plus the reported regularisation bias × ‖h‖₁ when β > 0 |
| `h1h2_median_bias_rel` | 0.01 | Bendat–Piersol random error of \|H\| ≤ 0.044 per bin (γ² ≥ 0.5, 255 segments); the standard error of the median over > 500 bins is < 0.004 |
| `coherence_noise_max` | 0.999 | The noisy-capture fixture must show coherence below 1 (measured median 0.78) |

These bounds were fixed after a first prototype run established the numerical floors, which are reported in the completion report. None was relaxed after a failure.
