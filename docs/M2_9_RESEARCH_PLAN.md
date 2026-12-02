# M2.9 research and specification plan: reverb and delay (round 1)

| | |
|---|---|
| Status | **Research and specification only** (checkpoint 18 §7). No code under `src/`, no lab case, no configuration key. M2.9 needs its own authorisation. |
| Workstream | F2, round 1, branch `research/m2.7-m2.10-round1` (from `25efbcf`) |
| Inputs read | `docs/M2_IMPLEMENTATION_PLAN.md` (row M2.9, §3.5), `docs/DSP_TESTING_STANDARDS.md` (DSP-019, DSP-021), `docs/LIMITATIONS_REGISTER.md` (LIM-43, LIM-55, LIM-56, LIM-68, LIM-76), `docs/MATHEMATICAL_CONTRACTS.md`, Heritage policy, M2.3 plan (structure) |
| Verification | `scripts/research/m2_7_10/m2_9_schroeder_edc.py` → `results/research/m2_7_10/m2_9_schroeder_edc.json` (V9-1), run once at `c27328d` |

Labels as in the M2.3 plan: **Established**, **Proposed**, **Verified here** (only what V9-1 checks), **Unconfirmed**.

## 1. Scope and boundaries

**In scope** (M2 plan row M2.9):
- energy decay curve (EDC) by Schroeder backward integration;
- EDT, T20 and T30, and RT60 as their extrapolations;
- per-band decay;
- early reflections;
- echo density;
- feedback stability (DSP-021);
- delay accuracy, including across sample rates (DSP-019);
- modulation artefacts of modulated delays;
- long tails and noise-floor handling;
- stereo decay.

**Boundaries.**

| Topic | Owner | M2.9 role |
|---|---|---|
| IR estimation, truncation and noise-floor diagnostics | M2.1 | the IR is the M2.1 IR (raw and processed, artifacts); M2.9 adds decay analysis only |
| Discrete arrivals, trust, false-positive rates | M2.2 | early reflections and delay taps use the M2.2 detector; its dense-response limits (LIM-76, LIM-68) apply |
| Sidebands of modulated delays | M2.6 (FM/PM, Bessel references) and M2.4 (interpolation kernels) | M2.9 defines the delay-modulation fixtures and reuses their references |
| Inter-channel coherence of tails | M2.7 | M2.9 applies M2.7's definition per time window |
| NaN, instability recovery | M2.11 | M2.9 detects growth (instability) only |
| Uncertainty budgets | M2.10 | M2.9 reports fit covariances as `statistical_only` |
| Room-acoustic perceptual parameters (clarity, definition, IACC, strength) | not in M2 | out of scope unless the owner asks |

## 2. Definitions and conventions

### 2.1 Energy decay curve — Established; Verified here

For an IR h[n] (time origin per §2.3, capture length L):

E(n) = Σ_{m=n}^{L−1} h²[m], with EDC_dB(n) = 10 log₁₀(E(n)/E(0)).

This is Schroeder's backward integration (Schroeder 1965). ISO 3382-1:2009 §3.3 describes it as "reverse-time integration of the squared impulse responses" (preview text confirmed online).

**Verified here** (V9-1 claim 1). For h[n] = rⁿ the closed form is E(n) = (r^{2n} − r^{2L})/(1 − r²). It matches a reversed cumulative sum to 1.2e-14 and `math.fsum` to 3.6e-15 (relative), for T60 = 0.3, 1.0 and 2.5 s at 48 kHz. That required writing the closed form with `expm1`: 1 − r² ≈ 1e-5, and the naive form lost about 11 digits (development run, corrected before the committed run).

**Implementation note (Proposed).** A production EDC is a reversed cumulative sum in float64. Its rounding is benign for positive terms. The *reference* must avoid the cancellation in 1 − r², and a reference that skips this is wrong at the 1e-11 level.

### 2.2 Decay times — Established (ISO wording), Proposed (estimator details)

The reverberation time T is the time for a 60 dB decay. Per ISO 3382-1:2009 §3.5, Note 2, it is evaluated over a smaller range and extrapolated:
- **T20:** "from the time at which the decay curve first reaches 5 dB and 25 dB below the initial level";
- **T30:** from 5 dB to 35 dB.

**EDT** (0 to −10 dB, ×6) is named in the ISO introduction. Its formal definition is in Annex A, which was not read (**Unconfirmed**).

**Estimator (Proposed).**
- Least-squares line through the EDC samples between the first crossings of the range limits, then T = −60/slope.
- The ISO text on the regression (clause 6) was not read (**Unconfirmed**).
- Fields: `edt_s`, `t20_s`, `t30_s`, each with its range, the number of points and the regression residual.

**Verified here** (V9-1 claim 2). For exact exponentials with negligible truncation, EDT, T20 and T30 all equal T60 to a relative 5.4e-13.

**Multi-slope decays have no single T60.** **Verified here** (claim 5, closed form against direct sum 1.0e-14):
- fixture: early slope T60 = 0.4 s, and a late slope T60 = 2.0 s starting 20 dB below;
- result: EDT = 0.447 s, T20 = 1.224 s, T30 = 1.666 s.

These values are fixture characteristics, not thresholds. A report must therefore show all three, with a curvature indicator: the ratio T30/T20 is a candidate, and its use is a provisional engineering setting, to be derived in M2.10.

### 2.3 Time origin — Proposed; ISO wording Unconfirmed

The M2.1 IR has its origin at the stimulus. The direct-sound onset is a separate, reported quantity: the M2.2 main arrival, or a threshold rule. An onset threshold "20 dB below the maximum" is commonly attributed to ISO 3382-1, but this was not confirmed (**Unconfirmed**).

T20 and T30 are invariant to the origin for an exact exponential. EDT is not, and neither is any measure that starts at 0 dB. The origin rule is recorded with every value.

### 2.4 Truncation (finite capture) — Verified here

A capture of length L = k·T60 bends the EDC down near its end. V9-1 claim 3 (closed form, cross-checked by direct sum) gives the bias of the decay times for an exact exponential, T60 = 1 s:

| k = L/T60 | EDT bias | T20 bias | T30 bias |
|---|---|---|---|
| 0.5 | −0.36 % | −4.48 % | −12.08 % |
| 0.6 | −0.09 % | −1.25 % | −5.08 % |
| 0.75 | −0.011 % | −0.163 % | −0.849 % |
| 1.0 | < 0.001 % | −0.005 % | −0.028 % |
| 1.25 | < 0.001 % | < 0.001 % | −0.001 % |
| ≥ 1.5 | < 0.001 % | < 0.001 % | < 0.001 % |

These are properties of the definition, so they can serve as the **derived input** for a capture-length rule. The rule itself (which bias is tolerable) is a provisional engineering setting, to be derived in M2.10 from the budget. This extends LIM-55: passing the M2.1 truncation check does not make a decay time unbiased.

### 2.5 Noise floor and compensation — algebra Verified here; published procedures Unconfirmed

Model: the expected squared IR is h²[n] = r^{2n} + q, with q the noise power relative to the initial decay energy and the peak-to-noise ratio PNR = −10 log₁₀ q. The expected EDC is (r^{2n} − r^{2L})/(1 − r²) + q(L − n).

V9-1 claim 4 (T60 = 1 s, capture 2 s) gives the T30 bias:

| PNR | uncompensated | exact subtraction of q(L − n) (q known) | truncation at the intersection n_i (r^{2n_i} = q) | truncation + tail term r^{2n_i}/(1 − r²) |
|---|---|---|---|---|
| 40 dB | +393 % | 0 (−2.8e-10) | +2.03 % | +4.83 % |
| 50 dB | +8.76 % | 0 | +0.88 % | +1.19 % |
| 60 dB | +0.59 % | 0 | +0.153 % | +0.181 % |
| 70 dB | +0.057 % | 0 | +0.022 % | +0.025 % |
| 80 dB | +0.006 % | 0 | +0.003 % | +0.003 % |

Further results of claim 4:
- **Verified here:** the tail-corrected truncated EDC minus the remaining noise q(n_i − n) equals the infinite-length decay EDC to 9.3e-15 (relative).
- **Observation:** in this expected-value model, the tail term alone made T30 slightly *worse* than truncation alone. It restores the lost decay energy, but the noise energy inside [n, n_i] stays in the curve.
- The published procedures estimate q and n_i iteratively from a noisy realisation:
  - Chu (1978): subtraction;
  - Lundeby et al. (1995): iterative truncation with a correction term.

  Their exact steps were **not read**, so no conclusion about those methods is drawn here. Reproducing them from the papers is a round-2 task.
- A rule "noise at least X dB below the bottom of the evaluation range" is commonly associated with ISO 3382. It is **Unconfirmed** (clause 6 not read).

The table above is the derived input for such a rule. The rule itself is a provisional engineering setting, to be derived in M2.10.

### 2.6 Per-band decay — Established concept; constraints Unconfirmed

Band-pass filter the IR (octave or third-octave; IEC 61260-1 class filters: **Unconfirmed**, not read), then compute the EDC per band.

- The filter's own impulse response adds its decay. A narrow filter with a long ring biases short decay times upward.
- A minimum bandwidth–reverberation-time product is commonly cited, as is time-reversed filtering as a remedy. Neither was confirmed here (**Unconfirmed**).
- **Proposed reference:** a per-band decay of an exact exponential through a *known* filter has an exact EDC. The IR is the convolution of rⁿ with the filter IR, which for a biquad is a sum of exponentials. So the filter bias can be computed in closed form and checked; not done in this round.

### 2.7 Early reflections and echo density — Established (definitions), Proposed (use)

- **Early reflections:** discrete arrivals in a declared early window, detected by the M2.2 secondary-path analysis with its trust rules. Dense regions are summarised, not decomposed (LIM-76).
- **Echo density:** the normalised echo density of Abel and Huang (2006) counts the samples in a sliding window that fall beyond one standard deviation. It divides that count by the count expected for Gaussian noise. That fraction is erfc(1/√2) ≈ 0.3173, the exact Gaussian probability of |z| > 1. Bibliographic record and summary confirmed on the AES page; paper text not read.
- The mixing time, where the normalised echo density reaches about 1, is reported as an observation with the window length. Any threshold on it is a provisional engineering setting, to be derived in M2.10.

### 2.8 Feedback stability — Established (linear theory), Proposed (measurement)

For a linear recursive structure, stability is pole radius < 1.
- Comb y[n] = x[n] + g y[n−D]: h[kD] = g^k, so T60 = −3D/(fs log₁₀|g|).
- Feedback delay network (FDN) with a unitary feedback matrix and delay gains g_i = 10^{−3 m_i/(T60 fs)}: every pole lies at radius 10^{−3/(T60 fs)}, so every mode has the same T60. This is the design principle of Jot and Chaigne (1991): secondary source, Smith, *Physical Audio Signal Processing*, FDN history page; paper not read.

**Measurement (Proposed).**
- Instability is EDC growth or windowed-energy growth over the capture, reported as `unstable` with the growth rate.
- A decaying response with T60 beyond the capture is `decay_exceeds_capture`, not unstable.
- Codes are prefixed (§9).

### 2.9 Delay accuracy — Proposed

- A delay effect's tap time is the M2.2 arrival delay, in samples and seconds (C12, C15). It is compared with the declared delay.
- Declared musical delays are converted with exact rationals: note value × 60/BPM × fs, C2 style. The rounding rule of the device is declared.
- **Sample-rate consistency (DSP-019):** the physical delay in seconds is equal at every rate within the declared rounding.
- **Feedback repeats:** a geometric sequence g^k; the per-repeat gain error and delay drift are reported.

### 2.10 Modulation artefacts — Proposed (reuse)

A delay modulated sinusoidally is a phase modulation of each component. Sideband amplitudes follow Jacobi–Anger (M2.6 `reference/series.py`), and interpolation error follows the M2.4 kernels. M2.9 adds no new reference; it defines the fixtures and the mapping from modulation depth (samples) to phase-modulation index, β = 2πf·depth/fs for a component at f.

### 2.11 Stereo decay — Proposed (reuse of M2.7)

- Per-channel EDC and decay times.
- The inter-channel coherence of the tail per time window, using the M2.7 definition. The delay-misalignment bias (M2.7 §2.7) applies.
- The decorrelation of reverb tails is a characteristic and is never scored as a defect by itself.

## 3. Independent references

| Quantity | Reference | Independence |
|---|---|---|
| EDC, EDT/T20/T30 of exponentials | closed form with expm1 (V9-1) | from parameters (r, L); the processor generates h by recursion |
| multi-slope decays | sum of closed forms | as above |
| truncation and expected noise-floor bias | closed form (V9-1 claims 3, 4) | definition-level |
| comb and FDN decay | pole radius from the design gains (closed form); cross-check by eigenvalues of the state matrix (numerical, independent route) | the processor runs the delay-line recursion |
| statistical decays | Polack-type model: Gaussian noise times an exponential envelope, with exactly known expected energy | the expected EDC is closed form; estimates are compared with it statistically (pre-registration, §6) |
| per-band decay of an exponential through a biquad | sum-of-exponentials closed form (§2.6) | not verified in this round |
| echo density of Gaussian noise | erfc(1/√2) | exact |
| delay taps | rational conversions; M2.1/M2.2 references | exact |

## 4. Fixtures (proposed)

| ID | Fixture | Kind | Reference |
|---|---|---|---|
| F9-01 | exact exponential IRs, T60 ∈ {0.3, 1.0, 2.5} s | control | §2.1/2.2 closed form |
| F9-02 | double-slope decay | control | sum of closed forms |
| F9-03 | truncated capture, k = L/T60 ∈ {0.5 … 2} | validity | §2.4 table; ERROR or a bias flag per the M2.10 rule |
| F9-04 | noise floor at PNR 40…80 dB (deterministic expected-value and seeded realisations) | validity | §2.5 |
| F9-05 | feedback comb and Schroeder all-pass chain | control | pole radius |
| F9-06 | FDN with a unitary matrix, uniform T60 | control | pole radius |
| F9-07 | FDN with a frequency-dependent loop filter (declared T60(f)) | characteristic | per-band closed form (round 2) |
| F9-08 | feedback gain ≥ 1 | defect | `unstable` |
| F9-09 | delay with an off-by-one tap, or a wrong tempo conversion | defect | rational tap time |
| F9-10 | delay whose time in samples is fixed across rates (wrong at other rates) | defect (DSP-019) | physical delay mismatch |
| F9-11 | modulated delay (chorus) | characteristic | Jacobi–Anger sidebands (M2.6) |
| F9-12 | modulation with zipper steps (per-block delay updates) | defect | block-rate sidebands |
| F9-13 | heritage-modelled reverb (declared grainy or low-rate, metallic ringing, limited echo density) | characteristic (P2/P3/P4) | conformance to the declared model only |
| F9-14 | gated or reverse reverb | characteristic | multi-segment EDC; no single T60 claimed |
| F9-15 | stereo decorrelated tail | characteristic | M2.7 coherence of the tail |

**Heritage policy.** Metallic ringing, low echo density, gritty modulation and short or gated decays are characteristics when declared (policy §2, P4/P2/P3). A defect is instability, a wrong declared delay time, an unintended discontinuity (F9-12), or non-finite output.

## 5. Measurement validity conditions (proposed)

1. **Capture length** against the decay time: the bias is derived in §2.4. The tolerable bias is a provisional engineering setting, to be derived in M2.10.
2. **Peak-to-noise ratio** against the evaluation range: the bias is derived in §2.5. The rule and the compensation method are a provisional engineering setting, to be derived in M2.10, after the published procedures are reproduced.
3. **Evaluation range reached:** if the EDC does not reach the range limit, the decay time is not reported (V9-1 implements this as `range_not_reached`).
4. **Time origin** rule recorded (§2.3).
5. **Per-band:** the filter's own decay must be shorter than the measured one. The criterion is to be derived (§2.6).
6. **Linearity and time invariance** per the M2.1 class. A modulated reverb is `time_varying`, so its EDC is an average and is labelled as such.

## 6. Statistical questions and pre-registration needs

- **Decay-time variance for noise-like tails.** Under the Polack model, the EDC of one realisation fluctuates. The distribution of T20 and T30 estimates depends on T60, bandwidth and range. Q: an analytic approximation, or Monte Carlo per fixture family? Either way, pre-registered coverage of any interval is needed.
- **Noise-compensation methods** (Chu-type subtraction, Lundeby-type iteration, nonlinear decay-plus-noise regression in the style of Xiang 1995) need their bias and variance measured on seeded realisations across a PNR grid. Pre-register before choosing one.
- **Instability detection:** the false-alarm rate on stable long-decay fixtures, and the miss rate near g = 1. Pre-registered α and n.
- **Seeds:** none spent in this round (V9-1 is deterministic).

## 7. Candidate acceptance criteria (proposed, not adopted)

1. F9-01, F9-02, F9-05 and F9-06 meet their closed forms within a-priori numerical bounds (as V9-1: 1e-9 relative for decay times on exact fixtures, justified by float64 rounding of long positive sums).
2. F9-03 and F9-04 follow the derived bias tables, with the flags set by the M2.10 rule.
3. F9-08…F9-10 and F9-12 are rejected by the named cases; F9-11 and F9-13…F9-15 are characterised without a defect class.
4. Mutation coverage:
   - forward instead of backward integration;
   - the naive 1 − r² reference;
   - range limits taken from the last crossing instead of the first;
   - noise compensation disabled;
   - T60 extrapolation factor wrong (×3 against ×2);
   - instability check disabled.
5. Default configuration and earlier results unchanged; identical verdicts on the three CI platforms.

## 8. Risks and open questions

- **R9-1:** the standards' texts (ISO 3382-1 clause 6 and Annex A; ISO 3382-2; IEC 61260-1) were not read. Several conventions above are **Unconfirmed** until they are. If the owner wants standard conformance, licensed copies are needed.
- **R9-2:** dense tails defeat discrete-arrival analysis (LIM-76). Early-reflection reporting is limited to the trusted M2.2 arrivals.
- **R9-3:** very long tails (T60 of tens of seconds, or infinite "freeze") make captures long. That conflicts with the runtime policy (LIM-81 budgets), so a streaming EDC may be needed.
- **R9-4:** non-exponential designed decays (gated, reverse, modulated) make "RT60" misleading. Reports state "no single decay time" (F9-14).
- **Q9-1 (contract):** a new entry (C22 "decay"):
  - EDC normalisation E(0) at the declared origin;
  - range limits defined at first crossings;
  - field names `edt_s`, `t20_s`, `t30_s`, `pnr_db`;
  - the time-origin rule.
- **Q9-2 (C9):** prefixed codes, for example `DECAY_RANGE_NOT_REACHED`, `DECAY_EXCEEDS_CAPTURE`, `DECAY_UNSTABLE` and `DECAY_NOISE_LIMITED` (provisional names).

## 9. Dependencies

| Stage | Needed for |
|---|---|
| M2.1 (accepted) | the IR, its truncation and noise-floor diagnostics, the linearity class |
| M2.2 | early reflections, delay taps, trust; LIM-95's bandwidth scope restriction applies to band-limited captures |
| M2.4 | interpolation kernels for modulated delays |
| M2.6 | Jacobi–Anger sideband references |
| M2.7 | coherence for stereo decay |
| M2.10 | capture-length, PNR and filter rules (§5) |

## 10. Effort estimate (planning range, not a commitment)

**Range:** about 15 to 45 hours of elapsed programme time to a reviewable baseline.

**Basis:** the M2.1 and M2.2 elapsed times (about 7.3 h and about 32 h; commits in the M2.7 plan §11).
- The decay definitions and the deterministic fixtures are M2.1-like.
- Reproducing and comparing the noise-compensation methods, and the decay-time statistics, are M2.2-like: pre-registered seeded studies.
- Unread standards (R9-1) may add a correction cycle.

These are elapsed times, not effort, and not a production speed claim.

## 11. References

- M. R. Schroeder, "New Method of Measuring Reverberation Time", *J. Acoust. Soc. Am.* 37(3):409–412, 1965. https://doi.org/10.1121/1.1909343 (record confirmed online 2026-12-02; text not read)
- ISO 3382-1:2009, *Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces*, 1st ed., 2009-06-15. https://www.iso.org/standard/40979.html (definitions §3.1, §3.3, §3.5 read in the public preview; clause 6 and Annex A **not read**)
- A. Lundeby, T. E. Vigran, H. Bietz and M. Vorländer, "Uncertainties of Measurements in Room Acoustics", *Acustica* 81(4):344–355, 1995 (record confirmed in a journal index 2026-12-02; text not read; procedure **Unconfirmed**)
- W. T. Chu, "Comparison of reverberation measurements using Schroeder's impulse method and decay-curve averaging method", *J. Acoust. Soc. Am.* 63(5):1444–1450, 1978 (identity from search results; volume and pages **Unconfirmed**)
- N. Xiang, "Evaluation of reverberation times using a nonlinear regression approach", *J. Acoust. Soc. Am.* 98(4):2112–2121, 1995 (identity from search results; volume and pages **Unconfirmed**)
- J. S. Abel and P. Huang, "A Simple, Robust Measure of Reverberation Echo Density", AES 121st Convention, Paper 6985, October 2006. https://www.aes.org/e-lib/browse.cfm?elib=13819 (record and summary confirmed 2026-12-02)
- J.-M. Jot and A. Chaigne, "Digital Delay Networks for Designing Artificial Reverberators", AES 90th Convention, 1991. AES E-Library id 5663 (identity from search results; paper not read)
- J. O. Smith III, *Physical Audio Signal Processing*, CCRMA online book, "History of FDNs for Artificial Reverberation". https://ccrma.stanford.edu/~jos/pasp05/History_FDNs_Artificial_Reverberation.html (secondary source)
- IEC 61260-1:2014 (fractional-octave filters): **Unconfirmed**, not read.
