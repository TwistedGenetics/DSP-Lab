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
2. **IR ramp (Smith):** τ[k] = Re{DFT(n·h[n])[k] / DFT(h[n])[k]}, where n is the signed circular index (n − N for n ≥ N/2) and h = IDFT(H). It is exact (logarithmic derivative, no differentiation error) for a response that fits the buffer. It needs every bin valid (masked bins leave h unknown), so otherwise the analyzer returns NOT_APPLICABLE.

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
| `gd_ir_ramp_samples` | 1e-6 | IR-ramp rounding on conditioned bins. Measured worst: 1.6e-7 (Q = 10) |
| `ir_abs` | 1e-12 | Recursion rounding < 1e-13 over the compared spans; plus the reported regularisation bias × ‖h‖₁ when β > 0 |
| `h1h2_median_bias_rel` | 0.01 | Bendat–Piersol random error of \|H\| ≤ 0.044 per bin (γ² ≥ 0.5, 255 segments); the standard error of the median over > 500 bins is < 0.004 |
| `coherence_noise_max` | 0.999 | The noisy-capture fixture must show coherence below 1 (measured median 0.78) |

These bounds were fixed after a first prototype run established the numerical floors, which are reported in the completion report. None was relaxed after a failure.
