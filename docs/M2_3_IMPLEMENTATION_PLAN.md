# M2.3 implementation plan: aliasing measurement (specification only)

Status: **specification preparation only** (review document 11, §14). No M2.3 source code, lab case or configuration exists or may be written until M2.3 is separately authorised. M2.2 is not finally accepted, and M3 is not authorised. This plan builds on the M2.1 transfer and impulse-response methods and on the M2.2 detection, statistics and governance framework. It does not change them.

## 1. Scope

M2.3 measures **aliasing**: spectral content that a discrete-time process has folded across the Nyquist frequency fs/2. The goal is to separate that content from components the device intends, and from everything else that can look similar.

Processes in scope:
- Nyquist folding of static nonlinearities and of harmonic and inharmonic generators;
- wavetable oscillators;
- interpolation (fractional delay, resampling, pitch shifting);
- FM and PM;
- waveshaping;
- oversampling stages and anti-aliasing (decimation) filters;
- time-varying processes (swept pitch, modulated drive).

Out of scope for M2.3:
- perceptual weighting beyond reporting a masking reference (M2.4);
- product thresholds and their acceptance (M2.6);
- hardware capture chains: the analogue anti-alias filter of an interface is characterised only as part of the measurement chain;
- non-audio rates.

## 2. What must be distinguished

For a stimulus with known components, every measured spectral line or band is attributed to one of these classes. If no class can be established, the item is reported as **not identifiable**.

| Class | Definition | Discriminating evidence |
|---|---|---|
| Intended harmonic or sideband | A component at a frequency the device model predicts *without* folding (k f0 < fs/2; FM sidebands fc ± n fm inside the band) | Frequency equals the predicted unfolded frequency; follows f0 with slope k under a pitch sweep |
| Folded component (aliasing) | A component at \|k f0 − m fs\| with k f0 > fs/2 | Frequency equals a predicted fold. Under a sweep of f0 it moves with slope −k (odd folds) or +k (even folds), at a frequency no unfolded harmonic of the same f0 can reach. |
| Spectral leakage | Window sidelobes of real components | Disappears with a coherent (bin-centred) stimulus or a lower-sidelobe window; level tracks the window, not the device |
| Noise | Stochastic floor | Varies between repeats; follows the noise model of M2.1 |
| Imaging | Spectral images created by upsampling without adequate interpolation filtering | At m fs_low ± f in an upsampled stream; present without any nonlinearity |
| Reconstruction artefact | Content created by the analysis itself (deconvolution or reconstruction kernel, M2.2) | Present in the analysis of a known linear reference |
| Intermodulation | Sum and difference products of two or more stimulus tones inside the band | Frequencies predicted by p f1 ± q f2 without folding |

**When aliasing cannot be identified uniquely** (this is reported, not decided):
1. A folded frequency coincides with an intended component. With rational f0/fs, every fold of a harmonic of f0 lands on the harmonic grid. A single steady-state measurement then cannot separate the two. The stimulus must use an irrational-like or swept f0.
2. Two different (k, m) pairs predict the same frequency within the frequency resolution.
3. The component is below the noise or leakage floor.
4. Inharmonic or chaotic sources (noise-driven, feedback FM at high index), whose unfolded spectrum is not predictable.
5. Time variance faster than the analysis frame.

## 3. Mathematics

### 3.1 Folding

A real continuous-time component at frequency f sampled at fs appears at

f_a = |f − fs · round(f / fs)|, in [0, fs/2].

For a harmonic series of f0, harmonic k folds to f_a(k f0). The fold index m = round(k f0 / fs) and the parity of the fold give the direction of motion under a sweep of f0: d f_a / d f0 = ±k. This is the basis of the sweep discrimination. It is exact for an ideal sampler and for every memoryless nonlinearity driven at the sample rate.

### 3.2 Static nonlinearity

A polynomial y = Σ_p c_p x^p driven by a band-limited x of bandwidth B has an output bandwidth of P·B. Aliasing occurs when P·B > fs/2. For a sine input, the amplitude of harmonic k follows from the Chebyshev expansion of the nonlinearity. These are the predicted *unfolded* amplitudes against which the measured folds are reported. For non-polynomial nonlinearities (hard clip, tanh), the expansion is computed numerically on a densely oversampled reference.

### 3.3 Oscillators

Trivial waveforms are non-band-limited. A sawtooth has harmonics in 1/k, so the folded spectrum is predictable. The reference methods for comparison are listed in §5. The quantity reported is the folded power relative to the intended power, in the band up to a declared frequency.

### 3.4 FM and PM

For a sine carrier fc and modulator fm with index β, the sidebands are J_n(β) at fc + n fm (Chowning). Sidebands beyond fs/2 fold. Carson's rule bounds the significant bandwidth: 2(β + 1) fm. For feedback FM the spectrum is not closed-form, and the reference is a densely oversampled simulation (rule 4 of §2).

### 3.5 Interpolation, resampling and oversampling

Fractional-delay and resampling filters have a non-ideal stopband. Images and aliases are predicted from the interpolation kernel's frequency response (J. O. Smith, bandlimited interpolation). For an oversampled nonlinearity the residual alias is the product of:
- the nonlinearity's spectrum above the original Nyquist frequency;
- the decimation filter's stopband attenuation, evaluated at the fold.

The analyser reports both factors when the stage structure is declared.

### 3.6 Estimation

Line components are estimated with the M1 harmonic least-squares method (`distortion.harmonic-ls`), extended to arbitrary known frequencies. Each component's amplitude has a noise-based confidence interval, as in the M2.2 statistics.

A component is *detected* when its amplitude exceeds z·σ. Here z = Φ⁻¹(1 − P_FA/(2M)) is the union bound over the M tested frequencies, as in M2.2.

Its *class* is then decided by the evidence of §2. A sweep-tracking test fits the slope df_a/df0 and its confidence interval. The fitted slope must exclude every class except one, or the component is not identifiable.

## 4. Measurements

Each measurement reports, per stimulus condition:
1. the intended and folded component tables (frequency, predicted origin (k, m), amplitude with CI, class, evidence);
2. the total folded power relative to the intended power, in the full band and below a declared frequency;
3. the worst single fold;
4. the folded power as a function of f0 (sweep);
5. the noise floor and leakage floor used;
6. the trust and validity flags (time variance, insufficient resolution, not identifiable).

## 5. Reference methods for validation (independent analytic or simulated references)

- **Trivial versus band-limited oscillators.** Fixtures: trivial sawtooth; BLIT (Stilson and Smith 1996); polyBLEP and minBLEP (Brandt 2001; Välimäki and Huovilainen 2007); DPW (Välimäki, Nam, Smith and Abel 2010); integrated-polynomial correction (Välimäki, Pekonen and Nam 2012). The aliasing of each is computed analytically or with a 64× oversampled reference.
- **Waveshaping.** Fixtures: hard and soft clipping, with and without antiderivative antialiasing (Parker, Zavalishin and Le Bivic 2016; Bilbao, Esqueda, Parker and Välimäki 2017).
- **Distortion synthesis and phase distortion** (Lazzarini and Timoney 2010).
- **Resampling.** Windowed-sinc resamplers with known kernels (J. O. Smith, Digital Audio Resampling).

The production DSP is never its own reference (CLAUDE.md). Every expected value comes from an analytic expansion or an independent oversampled simulation.

## 6. Validity conditions and failure modes

| Condition | Failure mode | Detection |
|---|---|---|
| Steady state per frame | Folds smeared by modulation | Frame-to-frame consistency test (M2.1 non-stationarity rule) |
| f0/fs not a simple rational | Folds coincide with harmonics | Rationality check of f0/fs; reported as not identifiable |
| Frequency resolution below the minimum fold spacing | Unresolved pairs | Resolution check against the predicted fold set |
| Window leakage below the required floor | Leakage counted as alias | Window sidelobe level recorded; coherent stimulus preferred |
| Capture chain anti-alias filter | Real alias attenuated or images added | Characterised by a loopback measurement (M2.1) |
| Clipping of the capture | Spurious harmonics | M1 integrity checks |

## 7. Fixtures (planned)

1. Trivial sawtooth at 997 Hz and 4.1 kHz, fs 48 kHz: analytic fold table.
2. BLIT, polyBLEP and DPW sawtooth: the oversampled reference gives the residual folds.
3. Sine through a cubic, through tanh, and through a hard clip at 3 drive levels: Chebyshev and oversampled references.
4. The same nonlinearities with ADAA (first and second order).
5. FM: β = 1, 5, 10; fm/fc rational and irrational.
6. Linear-interpolation and windowed-sinc pitch shift: images and folds predicted from the kernel.
7. 2× and 4× oversampled nonlinearity, with decimation filters of known stopband.
8. A pitch sweep (glide) for the slope discrimination.
9. Rational f0/fs coincidence (not-identifiable expected).
10. A purely linear device with leakage only: no alias may be reported (false-positive control).

**Negative fixtures:** noise only; a linear device; an imaging-only upsampler; a time-varying gain.

## 8. Mutation strategy

A wrong analyser must fail the fixtures. Planned mutations:
- fold formula sign;
- fold index off by one;
- leakage floor ignored;
- noise floor underestimated by 6 dB;
- slope test disabled;
- rational-coincidence check disabled;
- images classified as aliases;
- the Nyquist bin treated as folded.

Each mutation must change a fixture outcome in its direction. Both permissive and conservative mutations are included, as in M2.2 §8.

## 9. Configuration

A new candidate configuration (next major version after the M2.2 candidate). It would add:
- `measurement_validity.aliasing`: false-alarm probability, minimum fold spacing in bins, leakage floor, sweep-slope confidence;
- `method_defaults.aliasing`: window, frame length, sweep resolution;
- the M2.3 analyzer tolerances.

Every earlier setting is unchanged. The candidate is not the default until the owner approves it.

## 10. Complexity

- One analysis frame of N samples costs O(N log N) for the FFT plus O(M·N) for the least-squares fit of M known components.
- A sweep of F frames costs F times that.
- The oversampled references (64×) dominate fixture generation, not analysis.

Memory is O(N·M) for the design matrix. It is bounded by fitting in bands where M is large.

## 11. Acceptance criteria (proposed, to be pre-registered before any calibration)

1. Every analytic fold of the fixtures is found within its CI, with the correct (k, m) and class.
2. Zero aliases are reported in the linear and leakage-only controls. The false-positive rate is at or below P_FA, with a CI, over a randomised control family.
3. Rational coincidences are reported as not identifiable, never as intended or alias.
4. All mutations are exposed.
5. The results are identical across the three CI platforms within the platform tolerance.
6. The default configuration is unchanged.
7. M1, M2.1 and M2.2 results are unchanged.

## 12. Limitations (expected)

- Inharmonic and chaotic generators have no closed-form unfolded reference; only an oversampled simulation is available.
- Perceptual relevance is not assessed (M2.4).
- Folds below the noise floor are not measured.
- A single measurement cannot separate a fold from a coincident intended harmonic (§2, rule 1).

## 13. Milestone boundaries

| Milestone | Owns |
|---|---|
| M2.3 | Physical measurement and classification of folded content, as specified here |
| M2.4 | Perceptual weighting and masking of the measured aliasing (not here) |
| M2.6 | Product acceptance thresholds per profile, and owner approval (not here) |
| M3 | Product integration (not authorised) |

## 14. Bibliography (verified 2026-12-01 by web search; links checked)

- J. O. Smith III, *Digital Audio Resampling Home Page*, CCRMA, Stanford University (rev. 2020-09-17). https://ccrma.stanford.edu/~jos/resample/
- T. Stilson and J. O. Smith, "Alias-Free Digital Synthesis of Classic Analog Waveforms", *Proc. International Computer Music Conference* 1996 (Hong Kong). https://quod.lib.umich.edu/i/icmc/bbp2372.1996.101
- E. Brandt, "Hard Sync Without Aliasing", *Proc. International Computer Music Conference* 2001, pp. 365–368. http://www.cs.cmu.edu/~eli/papers/icmc01-hardsync.pdf
- V. Välimäki and A. Huovilainen, "Antialiasing Oscillators in Subtractive Synthesis", *IEEE Signal Processing Magazine* 24(2):116–125, March 2007.
- V. Välimäki and A. Huovilainen, "Oscillator and Filter Algorithms for Virtual Analog Synthesis", *Computer Music Journal* 30(2), 2006, doi:10.1162/comj.2006.30.2.19.
- V. Välimäki, J. Nam, J. O. Smith and J. S. Abel, "Alias-Suppressed Oscillators Based on Differentiated Polynomial Waveforms", *IEEE Trans. Audio, Speech, and Language Processing* 18(4):786–, May 2010, doi:10.1109/TASL.2009.2026507.
- J. Nam, V. Välimäki, J. S. Abel and J. O. Smith, "Efficient Antialiasing Oscillator Algorithms Using Low-Order Fractional Delay Filters", *IEEE Trans. Audio, Speech, and Language Processing* 18(4):773–, May 2010, doi:10.1109/TASL.2009.2035039.
- V. Välimäki, J. Pekonen and J. Nam, "Perceptually informed synthesis of bandlimited classical waveforms using integrated polynomial interpolation", *J. Acoust. Soc. Am.* 131(1), 2012, doi:10.1121/1.3651227.
- J. Pekonen, J. Nam, J. O. Smith and V. Välimäki, "Optimized Polynomial Spline Basis Function Design for Quasi-Bandlimited Classical Waveform Synthesis", *IEEE Signal Processing Letters* 19(3):159–162, March 2012.
- J. Pekonen and M. Holters, "Nonlinear-Phase Basis Functions in Quasi-Bandlimited Oscillator Algorithms", *Proc. DAFx-12*, York, 2012.
- V. Lazzarini and J. Timoney, "New Perspectives on Distortion Synthesis for Virtual Analog Oscillators", *Computer Music Journal* 34(1):28–40, 2010.
- J. D. Parker, V. Zavalishin and E. Le Bivic, "Reducing the Aliasing of Nonlinear Waveshaping Using Continuous-Time Convolution", *Proc. DAFx-16*, Brno, 2016 (first antiderivative antialiasing method, as stated by Bilbao et al. 2017).
- S. Bilbao, F. Esqueda, J. D. Parker and V. Välimäki, "Antiderivative Antialiasing for Memoryless Nonlinearities", *IEEE Signal Processing Letters* 24(7):1049–1053, 2017, doi:10.1109/LSP.2017.2675541.
- F. Esqueda, S. Bilbao and V. Välimäki, "Aliasing Reduction in Clipped Signals", *IEEE Trans. Signal Processing* 64(20):5255–5267, 2016, doi:10.1109/TSP.2016.2585091.
- M. Holters, "Antiderivative Antialiasing for Stateful Systems", *Proc. DAFx-19*, Birmingham, 2019; extended in *Applied Sciences* 10(1):20, 2020.
- J. Chowning, "The Synthesis of Complex Audio Spectra by Means of Frequency Modulation", *J. Audio Eng. Soc.* 21(7), 1973. (Classical reference, cited from the literature above; not separately re-verified.)

Items marked as not separately re-verified are cited as standard references. Their details must be checked before the M2.3 specification is frozen.
