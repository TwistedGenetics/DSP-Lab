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
| (ERROR) `INSUFFICIENT_EXCITATION` | No stimulus energy, or fewer than `min_valid_bins` (16) excited bins (revision 5: see the M2.1 maintenance section) | Measurement invalid |
| (ERROR) `NON_STATIONARY` / `LOW_COHERENCE` / `LOW_SNR` (revision 5) | Enough excited bins, but fewer than `min_valid_bins` usable bins remain; the code names the reason that removed the most excited bins | Measurement invalid; the cause is named |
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

### M2.1 maintenance (review document 11 §4.1, decision Q-1; `transfer.h-estimate` revision 5)

Revision 5 changes **diagnostics only**. Every per-bin decision, every estimate and every value is that of revision 4: the masks are applied first, unchanged, and only the error raised when fewer than `min_valid_bins` usable bins remain is new. Configuration 4.0.0 (the default) is unchanged and covers revisions 3 to 5.

Usable bins are `valid` plus `response_null` (the magnitude of a response-null bin is a valid upper bound). With N_b bins, the counts n_r of every reason r sum to N_b and are reported as `reason_counts`; the excited bins are E = N_b − n_not_excited. Precedence (`transfer.DIAGNOSTIC_PRECEDENCE`, reported with the error):

1. a non-finite input: `NON_FINITE` (input validation, before estimation);
2. a stimulus without energy: `INSUFFICIENT_EXCITATION`;
3. a silent capture: no error; H = 0 with response nulls and the `silent` stationarity state;
4. E < `min_valid_bins`, or no excited bin removed by any other reason: `INSUFFICIENT_EXCITATION` (`primary_reason` `not_excited`);
5. otherwise the reason r ∈ {`non_stationary`, `low_coherence`, `low_snr`} with the largest n_r is primary, ties broken in that order: `NON_STATIONARY`, `LOW_COHERENCE` or `LOW_SNR`.

Rule 5 names the cause that, if removed, would restore the most bins; it says nothing about the physical mechanism (time variance, a clock offset and noise all remove bins as `non_stationary`). The tie order puts time variance first because a periodic estimate that fails it is not a steady-state measurement at all. Strict periodic mode (the default) still stops earlier, at the global period-consistency check, with its own `NON_STATIONARY` message; that path is unchanged.

Before revision 5 every shortfall was `INSUFFICIENT_EXCITATION` ("the stimulus does not excite the device adequately"), which was wrong when the stimulus excited every bin and the bins were removed by time variance, coherence or SNR (V-1, LIM-77). The exact differences against the accepted baseline 7349a3c, scenario by scenario, are in `results/m2.1/maintenance/diagnostic_differences.json` (`scripts/review/m2_1_maintenance_diff.py`).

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

## M2.2 — secondary paths and residual echoes (implemented; candidate configuration 5.0.0)

Implemented in `dsp_lab.analysis.secondary` (method `impulse.secondary-paths` revision 1). Validated by LAB-SP-001…025 and LAB-SP-N01…N03 (`dsp_lab.runner.cases_m2_2`), the regression and mutation tests in `tests/negative/test_secondary_paths.py`, and the detection statistics of `scripts/m2_2/detection_statistics.py`. Every LAB-SP case is pinned to the candidate configuration 5.0.0; the default stays 4.0.0 until the owner approves 5.0.0. Notation as in M2.1; h_v the validated reconstruction, n its DFT length, ω_k = 2πk/n.

### Combined measurement kernel (M2.2 authorisation §3, R13-1)

The validated reconstruction is h_v = IDFT(H_reg·M), H_reg = Y X*/(|X|² + β max|X|²) = H·W, W = |X|²/(|X|² + β max|X|²). So

  h_v = h ⊛ κ,  κ = IDFT(K),  **K[k] = M[k]·W[k]**

(validity mask and regularisation weight acting together; a direct capture has K = 1). One arrival of amplitude a at a fractional delay d is reconstructed as a·κ_d, κ_d = IDFT(K e^{−jω d}); on an even grid the Nyquist term is K[n/2] cos(πd). M and W are never applied as separate scalar amplitude corrections: their combined time-domain effect (main lobe, sidelobes, pre-ringing, the bias of W on valid bins) *is* the arrival model, so amplitudes are unbiased however far W departs from 1 (LAB-SP-015). Kernel descriptors reported: −6 dB main-lobe half-width `hw` (moving out from lag 0 while |κ| does not increase), −20 dB resolution half-width `hl` (same rule at 0.1·peak; F-M2.2-3), peak sidelobe, smallest valid W.

### Arrival fit

Inner products are evaluated by Parseval on the one-sided grid with weights w_k (1 at DC and Nyquist, 2 elsewhere): c(d) = ⟨h, κ_d⟩, e(d) = ‖κ_d‖². For a given d the least-squares amplitude is a = c/e and the explained energy c²/e. The delay maximises c(d)²/e(d): a 41-point grid over ±1 sample around the candidate, then a root of g(d) = 2c c′ e − c² e′ by Newton's method with a bisection (brentq) safeguard, converging to ~1e-13 samples. **Model selection** (full-band kernel, hw = 0, only): the fractional delay is kept only if its residual energy within ±8 samples is below 0.1 × that of the best integer delay; otherwise the arrival is on the sample grid (exact integer). Arrivals are refined **jointly** by damped Gauss–Newton over amplitudes and fractional delays (step halving, delay steps limited to ±0.5 sample, stop when no delay moves by more than 1e-13 samples): all of them after each addition while there are at most 16, the neighbours within 2hw + 3 samples otherwise, and all of them at the end.

### Matching pursuit, clusters and the sparse/dense model

The main arrival is the best single arrival at the largest |h_v| in the searched region (causal part of an aperiodic deconvolution or a direct capture; the whole period of a periodic one). Further arrivals are taken one at a time at the largest |r| above the threshold θ(t), r = h_v − Σ a_i κ_{d_i}. Components that no longer stand above the floor and the other components' model terms are pruned; a position that cannot hold an arrival of the kernel's shape above the floor is not tried again; at most `max_components` components and 4 × `max_components` iterations (`component_limit_reached` reported).

**Clusters**: residual above max(noise/numerical floor, kernel-model term), plus the −6 dB main lobe (±hw) of every component, joined across gaps of at most `cluster_gap_samples`, and across a zero crossing when the gap is not longer than the shorter of the two runs (oscillation). The cluster of the main arrival is the **main-path response**; the others are isolated. An anchor outside the searched region (the main arrival of a band-limited response placed just before t = 0) takes the searched cluster its main lobe reaches (F-M2.2-2). A cluster that would need 8 or more components is **dense** (long ringing): its components are returned to the data, it is no longer searched, its leakage is bounded by the dense-region term, and, if it is the main path, the main arrival is the best single arrival of that response (reported, not subtracted).

### Threshold θ(t) (noise-dependent; no fixed ratio)

θ(t) is the largest of:

| Term | Definition | Why |
|---|---|---|
| noise | z·σ(t), z = Φ⁻¹(1 − P_FA/(2M)), M the number of searched samples | Union bound: with Gaussian marginals, P(any noise sample exceeds the threshold in one response) ≤ P_FA |
| numerical floor | `numerical_floor_rel` × \|a₀\| × max\|κ\| | float64 rounding of a reconstructed arrival |
| kernel model | `kernel_model_margin` × Σ_i \|a_i\| E_i(t − d_i) | The arrival model is trusted to the margin (−40 dB) relative to the kernel envelope: E = shift envelope of \|κ\| over sub-sample shifts (fractional arrivals, delay estimated) or \|κ\| dilated by one sample (arrivals on the grid) |
| dense region | Σ_s \|r(s)\| \|κ\|(t − s) over dense clusters | Leakage of unmodelled content through the kernel |
| ringing envelope | extrapolated decay envelope of a dense main path + z·σ(t) | Continuation of ringing is not an arrival |
| main-path background | inside the main path's support: z·√(σ² + b²(t)), b² = max(0, mean of r² over ±32 samples outside a ±(hw + 2) guard − σ²) | CFAR-style: the main path's own sub-threshold ringing adds to the noise near it |
| main-path leakage | outside that support: Σ_{s ∈ support} \|r(s)\| \|κ\|(t − s) + z·σ(t) | The residual left inside the support (below its elevated threshold) leaks through the kernel's sidelobe tail (F-M2.2-4) |

The support is the region around the main arrival where the local excess b² exceeds the noise/numerical floor's power, dilated by the ±32-sample window.

**Noise σ(t).** With a noise reference, an *upper confidence bound* (k = `noise_scale_upper_k` = 3 standard errors of the estimated power from its effective number of independent observations): direct capture — RMS of the aligned noise segment, N_eff = N/(1 + 2Σρ_k), raised by k/√(2N_eff); periodic — σ² = (1/n²) Σ w_k |G_k|² P_k (G the reconstruction's inverse filter), raised by k/(2√N_eff); aperiodic — a variance profile resolved in 32 logarithmic bands, var(t) = Σ_b P_b (1 + k/√m_b) (g_b² ∗ window)(t)/len y, g_b = IDFT(G·band_b), P_b from the reference's power spectrum smoothed over ±16 independent bins. The reference is never passed through the per-bin SNR mask, which was selected on that same reference and would bias it low (development finding: 30 % false positives before). Without a reference: a robust MAD estimate of the residual (σ = 1.4826 MAD), iterated (≤ `max_noise_passes`) outside the explained regions, raised by k·1.1664/√N_eff; the time profile is that of white capture noise through the reconstruction (`noise_profile`). If neither is possible, the noise is not estimable and every arrival is untrusted.

### Classification (observation level; never a physical claim)

| Class | Rule |
|---|---|
| `secondary_arrival` | Isolated cluster whose content has the shape of one arrival through the kernel (shape similarity s ≥ `min_arrival_shape_similarity`), not a fragment or continuation of the main-path ringing, and farther than 2·hl from the main-path response |
| `ringing` | Main-cluster content consistent with one dispersive response (two or more outward-decaying peaks, no regrowth); a weaker member of an isolated cluster ("dispersion of the isolated arrival"); an isolated cluster within twice the main side's extent not above its outermost peaks plus the noise threshold; content below the extrapolated decay envelope plus the noise threshold |
| `ambiguous` | Arrival inside the −6 dB main lobe of the main arrival (hw ≥ 1); a single bump beside a sparse main arrival (or a bump after a dip in a dense one); regrowth by more than `ringing_regrowth_margin_db` over the preceding three peaks; within `ringing_continuation_margin_db` above the edge or decay-envelope limit; shape similarity below the minimum; an isolated cluster within 2·hl of the main-path response (band-limited kernels only); an isolated arrival not above the final threshold at its position (terms established after it was modelled — dense-region or main-path leakage — explain it as well) |
| `reconstruction_artifact` | Local maxima of the invalid-bin contribution (raw minus validated reconstruction) above θ: masked-bin content, never an arrival (R13-2) |
| `noise` | Below θ; summarised (largest sub-threshold residual and its margin), not listed |

**Shape similarity (F-M2.2-1).** For an isolated cluster with content x on its samples T: (â, d̂) is the least-squares single arrival fitted to x alone, and s = ⟨x, κ_d̂|_T⟩² / (‖κ_d̂|_T‖² ‖x‖²) ∈ [0, 1] (Cauchy–Schwarz); 1 − s is the fraction of the cluster energy orthogonal to one arrival of the kernel's shape. It is 1 for an exact arrival however the cluster truncates the kernel's sidelobes. Justification of 0.8: a genuine arrival exactly at the threshold (peak zσ, z ≈ 4.4) with the narrowest band-limited lobe (3 samples, Σκ²/κ_peak² ≈ 2.1) carries ≈ 41σ² in the cluster; independent noise adds a χ²₂-distributed orthogonal energy, so s < 0.8 needs χ²₂ > 10.3, probability e^{−5.1} ≈ 0.6 %, falling quickly above the threshold. The dispersion residual of the band-limited all-pass that exposed the defect has s = 0.56–0.72 (154 responses, development seed 777, outside both statistical phases).

**Resolution width (F-M2.2-3).** In a band-limited reconstruction an isolated cluster whose gap to the main-path response is at most 2·hl samples (hl: −20 dB half-width) is ambiguous: within the kernel's main lobe an arrival cannot be told from the dispersion of the response next to it (minimum-phase and all-pass responses produced kernel-shaped components 4–6 samples after the main arrival). Full-band kernels have hl = 0 and are unaffected. For the 100 Hz – 10 kHz sweep with β = 1e-3, hl = 2 (echoes resolved from 8 samples); unregularised, hl = 3 (from 10 samples).

### Layers, trust and declared paths

Every arrival keeps four layers apart: **observation** (cluster, peak sample, level over the noise threshold, threshold basis, shape similarity); **estimate** (relative delay and its absolute/modulo-P status, amplitude ratio, level, polarity, arrival and cluster energy); **interpretation** (class, model, hypotheses, reasons); **physical cause** — `not_established` from one response, `consistent_with_declaration` when a declared parallel path matches within its tolerance, `confirmed_by_comparison` only through `compare_for_cause` with an independent measurement in which the suspected path is absent and the main path is unchanged. **Trust** is withheld (with reasons, never by dropping) for: time variance (periodic stationarity or external evidence), truncated capture, suspected circular aliasing (no quiet interval of `min_quiet_fraction` of the period), noise not estimable, an arrival below the noise trust floor σ + `transfer.min_snr_db`, and for the classes ringing and ambiguous. Periodic delays are modulo P (`delay_absolute: false`). Declared paths are reported as matched, `not_detected` with an upper bound (θ at the expected delay), `inside_main_path_response`, or `outside_analysed_range`. A silent response is `not_assessable` and no arrival is invented. The raw reconstruction, observed (validated) response, model, residual, threshold, noise σ(t) and search region are preserved; observed = model + residual exactly (LAB-SP-025).

### Revision 2: measured model mismatch (F-M2.2-5; review document 11 §5; configuration 6.0.0)

**Problem.** Revision 1 bounded the model error of every modelled arrival by a fixed fraction of its kernel envelope, km·Σ_i |a_i| E_i(t − d_i), with km = −40 dB. In a narrow-band reconstruction, the envelope E of a strong main arrival stays high for many samples: about −30 dB at 100 samples for 2.5 kHz. The fixed term therefore exceeded genuine echoes at a/σ = 10: four held-out misses at 31–121 samples (`results/m2.2/statistics/heldout_failed_cases.json`). Removing the term is not acceptable either. It protects against the leakage of real model error, and without it dispersive echoes split into fragments (development fixtures in `tests/negative/test_secondary_paths_rev2.py`).

**Research of alternatives.** Each candidate was checked against its validity per capture mode.
1. *Covariance J Σ Jᵀ.* Under a correct model the least-squares residual is r = (I − P)n (Kay 1993, ch. 8). The estimation error of (a, d) is absorbed by the projection. The residual variance is diag((I − P)C(I − P)), which for white noise is σ²(1 − P_tt) ≤ σ². J Σ Jᵀ therefore predicts a *reduction* near an arrival, not an extra margin. For the coloured noise of a deconvolution (C circulant), the excess over C_tt is at most 2|u_t||(Cu)_t| + u_t² uᵀCu for P = uuᵀ, which is of sidelobe order. It does not justify a model-accuracy margin; the noise term z σ(t) already covers it.
2. *Residual-dependent.* The model error that matters is in the data: the part of the residual near an arrival that the arrival's model does not explain.
3. *Bandwidth- and position-dependent envelopes.* Leakage is propagated through the actual envelopes of the kernel and of its derivatives, not through a single global ratio.
4. *Noise-aware.* A mismatch is used only when it is distinguishable from noise at the detection level of the analysis.

Revision 2 combines 2, 3 and 4.

**Rule** (`mismatch_one` in `secondary.py`). Each modelled arrival i (a_i, d_i) has a window t ∈ [d_i − w, d_i + w], with w = h_l + 2 and h_l the −20 dB resolution half-width. The window covers every sample of the analysed buffer, including the unsearched acausal part.
1. **Local data of arrival i alone.** e = r + Σ_j a_j κ_{d_j}, summed over the weaker modelled arrivals within w. These may be the model error of i.
2. **Fit.** e is fitted by least squares as Σ_{k=0..3} c_k D_k, where D_k = ∂^k κ_d / ∂d^k (spectrum (−jω)^k K e^{−jωd}; the Nyquist term K π^k cos(πd + kπ/2)). This is the Taylor expansion of a short dispersion g of the path: κ ∗ g = Σ_k (−1)^k m_k/k! · ∂^k κ, with m_k the moments of g. c_0 and c_1 are amplitude and delay errors; c_2 and c_3 are the second and third moments.
3. **Standard errors.** se_k = σ_W √[(BᵀB)⁻¹]_kk, with σ_W the largest σ(t) in the window.
4. **Detection test.** A coefficient is a measured mismatch when |c_k| > z se_k, where z is the union-bound detection quantile of the analysis. It then contributes u_k = |c_k| + z se_k (its upper confidence bound); otherwise u_k = 0.
5. **Validity of the expansion.** It is tested with the fit residual q: Σ q² ≤ σ_W² (m + z√(2m)), m = window samples − 4.
6. **Term.** If the expansion is valid, M_i(t) = Σ_k u_k Env_k(t − d_i), where Env_k is the shift envelope of D_k (maximum over sub-sample shifts, dilated by ±1). If it is not valid, the dispersion is not small, and M_i is the dense-region leakage bound applied to the local mismatch |e − c_0 κ_d − c_1 D_1| on the window.
7. **Pruning.** A modelled arrival j is pruned when |a_j| κ(0) ≤ max(floor, Σ_{i≠j} M_i(d_j)), so it is not separate from the model error of the others.
8. **Threshold.** The threshold uses Σ_i M_i outside each arrival's own main lobe (±h_w). Inside its own lobe no further arrival is resolvable, and an arrival is not tested against its own noise-limited bound.
9. **Undetected mismatch.** A mismatch below the detection level is not bounded. Its largest possible leakage, Σ_k z se_k Env_k, is reported relative to the noise threshold (`undetected_bound_max_rel_noise_threshold`).

**Paired echoes** (Wheeler 1939). Passband ripple of the main path, of amplitude α and phase β, at a ripple period of 1/τ in frequency, produces echoes at ±τ about the main arrival. Amplitude ripple gives a symmetric pair; phase ripple gives a skew-symmetric pair. Under revision 2, an isolated arrival is classified *ambiguous* (with both hypotheses) when:
- another reported arrival lies at the mirror delay within the combined delay uncertainty z√(σ_{d,1}² + σ_{d,2}²) + 0.5, with σ_d = σ/(|a|‖D_1‖) (the Cramér–Rao standard deviation of a single delay); or
- the mirror delay lies outside the searched region, and a kernel-shaped component above z σ is found there in the residual.

Development finding: the end taps of linear-phase FIRs, exposed once the fixed margin no longer masked them, appeared as such pairs.

**Validity per capture mode.**
- *Direct (K = 1).* The basis is the band-limited interpolator and its derivatives. The term is zero for exact arrivals on the sample grid.
- *Aperiodic deconvolution.* σ(t) varies, and σ_W is its maximum in the window (conservative). The acausal part enters the fit but is not searched.
- *Periodic deconvolution.* Circular indexing, with σ constant.
- *All modes.* The Taylor model holds for dispersion widths that are small compared with the kernel's main lobe. Wider dispersion falls back to the dense-region bound.

**Limitations.**
- The dense-region bound Σ|m||κ| is an engineering envelope, not a proven bound: the leakage of a band-limited mismatch outside a finite window is not bounded by its values inside the window.
- An undetected mismatch is reported, not bounded.
- Echoes of a strongly dispersive main path (deep notch) are not kernel-shaped and are not reported as secondary arrivals. They are classified ambiguous.

References: S. M. Kay, *Fundamentals of Statistical Signal Processing, Vol. I: Estimation Theory* (Prentice Hall, 1993); S. Mallat and Z. Zhang, "Matching pursuits with time-frequency dictionaries", IEEE Trans. Signal Processing 41(12), 1993; H. A. Wheeler, "The Interpretation of Amplitude and Phase Distortion in Terms of Paired Echoes", Proc. IRE 27(6):359–384, June 1939; O. Kirkeby and P. A. Nelson, "Digital Filter Design for Inversion Problems in Sound Reproduction", J. Audio Eng. Soc. 47(7/8):583–595, 1999 (the regularised inverse, W); A. Farina, "Simultaneous measurement of impulse response and distortion with a swept-sine technique", AES 108th Convention, 2000 (the acausal content of sweep deconvolutions); J. S. Bendat and A. G. Piersol, *Random Data*, 4th ed. (Wiley, 2010); R. Pintelon and J. Schoukens, *System Identification: A Frequency Domain Approach*, 2nd ed. (Wiley-IEEE, 2012).

### Detection statistics (M2.2 authorisation §6)

`scripts/m2_2/detection_statistics.py`, two phases with independent `numpy.random.SeedSequence` roots: **calibration** 2026120101 (used to establish the thresholds and the pre-registered criteria) and **held-out** 2026120199 (final validation set, run once after `freeze`; it refuses to run unless configuration 5.0.0 and the analyzer and script sources are byte-identical, LF-normalised SHA-256, to the frozen ones). Families: echo-free responses (7 device types × 4 noise kinds × direct capture and masked-band sweep) for the false-positive rate; one echo of known delay and polarity at a/σ = 3…20 for the detection probability, delay and level error (direct: compared with the closed-form single-sample detector Pd = Q(z − a/σ) + Q(z + a/σ)); two arrivals 1…12 samples apart for the resolution limit; sweeps of upper frequency 2.5–20 kHz for the bandwidth dependence; three detector mutations on echo-free sweeps. Confidence intervals are Clopper–Pearson (95 %). The criteria and their results are in `docs/reports/M2_2_COMPLETION_REPORT.md`.

### Revision 3 (M2.2 corrective cycle 3; review document 12 §§5, 6, 9; configuration 7.0.0)

Three selections, each absent from 5.0.0 and 6.0.0 (which therefore keep revisions 1 and 2 bitwise).

**1. Noise-weighted re-estimation (`arrival_fit_weighting = noise_weighted`).** *Established:* for a deconvolved
response H_k = Σ_i a_i K_k e^{−jω_k d_i} + G_k N_k with Gaussian capture noise of spectrum P_k, the maximum-likelihood
estimate of (a_i, d_i) minimises Σ_k q_k |R_k|² with q_k = 1/(|G_k|² P_k) (frequency-domain generalised least
squares; Kay 1993, Pintelon and Schoukens 2012), and its covariance attains the Cramér–Rao bound asymptotically. The
uniform fit (q_k = 1) of revisions 1–2 is unbiased but inefficient when |G_k|² P_k varies across the band; for white
capture noise through a sweep deconvolution the ratio of the uniform fit's delay variance to the bound is
(Σ w²|K|²/|G|² · Σ w²|K|²|G|²) / (Σ w²|K|²)² ≥ 1 (Cauchy–Schwarz), the observed LOC-1 inefficiency of cycle 2.
*Verified here* (`scripts/m2_2/crb_verification.py`, 200 trials per condition, full four-parameter Fisher matrix
with main amplitude and delay as nuisance parameters): the full bound is within 5.6 % of the single-parameter
bound; an independent capture-domain weighted estimator attains it (sd/bound 0.94–1.10, white and AR(1) noise,
1.25–10 kHz, delays 40 and 300); unweighted reconstruction-domain least squares gives 1.06–2.26; a weighting
spectrum that is wrong (white instead of AR(1)) costs 0–4 %. *Proposed (implementation):* q_k from the noise
reference, smoothed over ±16 independent bins, bins treated as independent (exact for periodic data, approximate for
zero-padded aperiodic buffers); the weighted fit is a Gauss–Newton refinement started at the converged uniform
solution and gives the **reported** amplitudes and delays only; detection, thresholds and classification use the
uniform fit, whose residual the thresholds (noise, background, leakage, model terms) are defined for. Safeguards:
non-positive or non-finite noise power → uniform fit with the reason recorded; inactive bins (K_k = 0) carry no
weight; the weight dynamic range is reported. Distinctions kept: the bound (Fisher), the efficient estimator (the
weighted fit at high SNR), the conditionally selected estimates (only reported secondary arrivals enter LOC-1: a
selection effect that is reported, not corrected), and the uncertainty statement (the CRB standard deviation at the
true amplitude is used to standardise errors, not as a per-measurement interval).

**2. Symmetric-mirror rule (`paired_response_rule = symmetric_mirror`).** *Established:* a linear-phase response
is symmetric about its centre; passband ripple of period 1/τ produces paired echoes at ±τ (Wheeler 1939): equal
magnitude, same sign for amplitude ripple, opposite sign for phase ripple. *Proposed (rule):* for an isolated
arrival at τ still classified secondary, fit one arrival at −τ to x = h − a₀ κ_{d₀}; if |a_m|/se_m > z₁ =
Φ⁻¹(1 − P_FA) (one pre-located test) and ||a| − |a_m|| ≤ z √(se² + se_m²) (se = σ/‖κ‖), the arrival is ambiguous
with both hypotheses. Symmetry is not taken as proof: a genuine echo with an equal pre-echo is kept, as ambiguous.
Limitation (ringing fixtures): a genuine echo superimposed on the mirror side of a truncated (rectangular) FIR breaks
the equality, and the FIR's own end feature can then be reported as a trusted arrival (2 of 528 fixtures).

**3. Bounded search (`pruned_arrival_reentry = excluded_on_repeat`).** *Proposed (safeguard):* the admission test of
the matching pursuit (|r| above θ, own lobe excluded from θ) is weaker than its retention test (the full model terms),
which can cycle: add → prune → re-add one sample away. An arrival pruned a second time within the resolution lobe of
an earlier pruned arrival excludes that lobe from the further search; the stop at the iteration limit is reported as
such. This bounds the search without changing a converging pursuit's first prunes; excluding the lobe of every pruned
arrival was rejected (development fixture fp-00703: it changed a converging main-path model and produced a trusted
false arrival).

**Performance changes with identical outputs (all revisions).** Active-bin spectrum and derivative evaluation;
reported mismatch diagnostics computed once at the end; a per-refinement cache of S(d); a cache of the mismatch basis
per (d, window); and, when a candidate's fitted arrival is below the floor and the pass pruned nothing, the next
candidate is taken from the same candidate array (the next pass would recompute identical arrays). Bitwise identity
verified on the equivalence panel (`results/m2.2/cycle3/equivalence/`).

### M2.2 targeted closure (review document 13): contract-level verification and validity gate

The frozen method (revision 3, configuration 7.0.0) is unchanged. This section records how three of its documented contracts were verified independently, and how its accepted limitations are enforced after the measurement.

**Derivative basis.** D_k(t) = ∂^k κ_d(t)/∂d^k is evaluated by direct cosine summation on the one-sided grid, with no FFT:
- κ_d(t) = (1/n) Σ_m w_m K_m cos(ω_m(t − d));
- ∂^k/∂d^k cos(ω(t − d)) = ω^k cos(ω(t − d) − kπ/2).

This matches the analyser to 5 × 10⁻¹⁵ (relative) at d = 300.331, 299.669, 0.25 and −0.4, and central finite differences to 3 × 10⁻⁴, with the same sign. The Nyquist convention K π^k cos(πd + kπ/2) follows from the same formula at ω = π.

**Measured-mismatch coefficients.** The fixture is a composite arrival: true arrivals b_j at d_j, modelled as one arrival a at a fractional delay d.
- The local mismatch e is rebuilt from the true response.
- It is projected on the direct-summation basis. The reported c_k agree within 2.5 standard errors.
- Analytic check, the Taylor moments c_k ≈ Σ_j b_j (d_j − d)^k / k! − a δ_k0: agreement within 2.2 % for k = 0…3 (orders ≥ 4 are omitted). The sign of c₁ is the side of the weaker arrival.

**Threshold contract.** θ(t) ≥ Σ_k u_k Env_k(t − d) outside the arrival's main lobe, for an arrival whose expansion is valid.
- *Correct analyser:* holds within the tolerance Σ_k 4 se_k Env_k.
- *Mutants:* with u₀ or u₁ removed, the threshold falls below the bound by ≥ 620 and ≥ 77 noise-detection thresholds (27.6 % and 4.4 % of the bound) 4–5 samples from the arrival, at 5 kHz.
- *Compensation:* classification is unchanged, because the c₂ term dominates the bound (the amplitude term is 48 % and the delay term 4 % of the bound where the violation is largest). At 2.5 kHz, other threshold terms exceed the bound by ≥ 29 % and the omission is not observable.

**Kernel contract.** For 8 masks × 2 regularisations, the analyser's kernel is K = M W exactly. The masks are all bins active, the default sweep mask, a contiguous hole, every fifth bin, a 21-bin notch, a band-pass, a low band only, and 30 % random.
- The validated reconstruction of a pure delay equals irfft(K e^{−jωD}) to 4 × 10⁻¹⁰ and has no content in masked bins.
- The ignore-M model (K = W) is wrong by 4–134 % whenever excited bins are masked.

The script `scripts/m2_2/mutation_contract.py` derives every expected value independently of the analyser.

**Validity gate** (`src/dsp_lab/runner/measurement_gate.py`, revision 1; orchestration layer). From a finished analysis the gate derives a status (valid, restricted or invalid) and the claims that remain permitted: absence, presence, estimates, cause.

| Rule | Trigger | Effect |
|---|---|---|
| `PURSUIT_LIMIT` | the search stopped at its limit | invalid |
| `ANALYSIS_UNTRUSTED` | the analysis is untrusted | invalid |
| `OUTSIDE_VALIDATED_BANDWIDTH` | upper valid frequency < 2.5 kHz (LIM-95) | no claim |
| `RESTRICTED_SENSITIVITY` | θ/max(zσ, numerical floor) ≥ 20 dB anywhere in the searched region outside the main lobe (LIM-86) | absence withheld; each region reported with its minimum detectable level 20 log₁₀(θ / (|a₀| κ(0))) |
| `AMBIGUOUS_OR_UNTRUSTED_ARRIVALS` | ambiguous or untrusted arrivals present | absence withheld |
| `PRE_MAIN_TRUSTED_ARRIVAL` | a trusted arrival before the main path (LIM-88) | cause withheld; the arrival supports no presence claim |
| `ILL_CONDITIONED_PAIR` | two components < 1 sample apart, of opposite sign, with \|a_i + a_j\| < 0.5 max(\|a_i\|, \|a_j\|) (LIM-93) | estimates withheld |

A policy verdict resting on a withheld claim, or on an invalid measurement, becomes ERROR.

**Runtime guard** (`src/dsp_lab/runner/runtime_guard.py`). A run returns its complete result or a visible timeout. The analyser never reads the clock.
