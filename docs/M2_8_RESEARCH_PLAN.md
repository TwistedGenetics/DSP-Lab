# M2.8 research and specification plan: dynamics and envelopes (round 1)

| | |
|---|---|
| Status | **Research and specification only** (checkpoint 18 §7). No code under `src/`, no lab case, no configuration key. M2.8 needs its own authorisation. |
| Workstream | F2, round 1, branch `research/m2.7-m2.10-round1` (from `25efbcf`) |
| Inputs read | `docs/M2_IMPLEMENTATION_PLAN.md` (row M2.8), `docs/DSP_TESTING_STANDARDS.md` (DSP-017 "Envelope timing: defined crossing levels"), `docs/LIMITATIONS_REGISTER.md` (LIM-09, LIM-11, LIM-45), `docs/MATHEMATICAL_CONTRACTS.md` (C3, C4, C8, C9, C12, C18, C19), Heritage policy, M2.3 plan (structure) |
| Verification | `scripts/research/m2_7_10/m2_8_compressor_static_curve.py` → `results/research/m2_7_10/m2_8_compressor_static_curve.json` (V8-1), run once at `c27328d` |

Labels as in the M2.3 plan: **Established**, **Proposed**, **Verified here** (only what V8-1 checks), **Unconfirmed**.

## 1. Scope and boundaries

**In scope** (M2 plan row M2.8):
- static curves of compressors, limiters, expanders and gates;
- threshold, ratio, knee and makeup gain;
- attack, release and hold times under explicit crossing definitions (DSP-017);
- gain-reduction traces;
- stereo linking;
- transient overshoot (limiter scope, sample peak only);
- low-frequency (LF) gain modulation;
- envelope followers (peak and RMS detectors) as devices in their own right.

**Boundaries.**

| Topic | Owner | M2.8 role |
|---|---|---|
| Memoryless nonlinearity, harmonics, IMD | M2.5 | M2.8 measures the *dynamic* gain; the harmonics produced by gain modulation are analysed with M2.5/C19 line methods |
| BLA at a fixed level | M2.1 | used for small-signal response below the knee |
| Levels (peak, RMS) | M1 `levels` | reused; M2.8 adds no new level estimator |
| Line amplitude at a known frequency | C19 `lines.py` (candidate) | the steady-state gain at the stimulus frequency (§2.2) |
| Inter-channel quantities for linking | M2.7 | M2.8 defines linking; M2.7 supplies ΔG and correlation |
| True peak and loudness (DSP-023/024, LIM-11) | later milestone | out of scope: limiter ceilings are checked against **sample peak** only |
| Uncertainty budgets | M2.10 | M2.8 reports fit covariances (C18) as `statistical_only` |
| NaN, denormal and silence recovery | M2.11 | out of scope |

## 2. Definitions and conventions

### 2.1 Level coordinates — Proposed (consistent with C4)

Static curves are reported in **stimulus-level coordinates**: input level L_in = 20 log₁₀(A_in) dBFS, with A_in the **peak** amplitude of a stationary sine at a declared frequency (C4: "level means peak amplitude unless the field says `_rms`"). Output level is the peak amplitude of the output component at the same frequency (§2.2).

A device whose detector is RMS-based sees a sine 3.0103 dB lower than its peak: a coherent sine has mean square A²/2. Its internal threshold is therefore not directly observable. Without a declared detector model, parameters are reported in stimulus coordinates with `level_convention: "sine_peak_dbfs"`. A declared model may map them to device coordinates as a separate, interpretation-layer field (C9).

### 2.2 Static curve and steady-state gain — Proposed

For each input level, the static point is the steady-state output level after settling (§5.2). Gain is defined as the **complex amplitude ratio at the stimulus frequency**: G(L_in) = c_out/c_in, with c measured by the C19 line estimator at the known frequency. G is reported in dB with a phase.

This separates gain from the harmonics and sidebands created by detector ripple (§2.6), which a broadband RMS ratio would mix in. A broadband RMS ratio may be reported as well, under a separate field name.

### 2.3 Parametric gain computer — Established (as reproduced); identities Verified here

The soft-knee static curve of Giannoulis, Massberg and Reiss (2012) is used as a **fixture family**, not as a required model. Parameters: threshold T (dB), ratio R, knee width W (dB). The formula is taken from the MathWorks "Dynamic Range Control" documentation, which cites the paper. The paper itself was not read (AES paywall), so the attribution of this exact form is **Unconfirmed** at source.

- y = x for 2(x − T) < −W;
- y = x + (1/R − 1)(x − T + W/2)²/(2W) for 2|x − T| ≤ W;
- y = T + (x − T)/R for 2(x − T) > W.

**Verified here** (V8-1, exact rational arithmetic, five parameter sets including a limiter, 1/R = 0):
1. Value and slope are continuous at both knee edges (residuals exactly 0).
2. **Independent derivation.** The knee equals the unique quadratic matching value and slope of the two asymptotes at T ∓ W/2. The fourth Hermite condition is consistent (residual exactly 0), and the two forms agree exactly at seven points.
3. **Parameter identities** for measurement:
   - the asymptotes intersect at x = T, so the **threshold is the asymptote intersection, independent of W**;
   - the curve at x = T lies (1/R − 1)W/8 dB from the lower asymptote, for example −0.5625 dB for R = 4 and W = 6;
   - gain reduction **starts at T − W/2, not at T**;
   - the knee curvature is (1/R − 1)/W per dB.

   T, R and W were recovered exactly from samples of the curve through these identities.

Consequence for definitions: "threshold" must be defined as the asymptote intersection, or labelled otherwise (for example `gain_reduction_onset_db`). Different products quote different quantities as "threshold".

**Model-free description (Proposed).** The measured curve is reported as points with their slope s(x) = dy/dx (unit `_db_per_db`, P9). A parametric fit (hard knee, quadratic knee, others) is an interpretation-layer result. It carries its residual and covariance (C18). A poor fit is reported as such, never forced. Expanders and gates use the mirrored form below threshold; their fixtures are analogous and are not verified here.

### 2.4 Makeup gain and gain reduction — Proposed

- Makeup M is the gain on the lower asymptote: y = x + M below the knee.
- Gain reduction GR(x) = (x + M) − y(x) ≥ 0.
- Both are reported in dB in stimulus coordinates.

### 2.5 Time constants and crossing definitions — Established conventions; Verified here

Three conventions are in use and give different numbers for the same device:
- **(a) Time constant τ.** One-pole smoother y[n] = a y[n−1] + (1 − a) x[n] with a = e^{−1/(τ fs)}. The step response is y[n] = 1 − a^{n+1}, reaching 1 − 1/e ≈ 63.2 % at τ.
- **(b) 10–90 % rise time.** This is τ ln 9 ≈ 2.197 τ for the same smoother. The MathWorks documentation defines its attack and release parameters this way, with a = exp(−ln 9/(t fs)). The parameter "attack time = 10 ms" therefore means different devices under (a) and (b).
- **(c) Settling to within δ dB of the final value after a level step.** ANSI S3.22-2003 §6.15.2 (hearing aids):
  - the step alternates 55 ↔ 90 dB SPL;
  - attack ends when the level is within 3 dB of the steady value;
  - release ends when it is within 4 dB.

  Text confirmed online. For a smoother acting on gain in dB, a gain change of D dB settles to within δ after τ ln(D/δ). So **(c) depends on the step size and the criterion**: for D = 35 dB and δ = 3 dB the crossing is at 2.458 τ, for D = 6 dB at 0.694 τ.

**Verified here** (V8-1, τ = 10 ms, fs = 48 kHz):
- the recursion matches the closed form to 1e-12;
- the 63.2 % point is at τ fs ± 1 sample, and the 10–90 % rise at τ fs ln 9 ± 1 sample;
- the ln 9 convention gives a 10–90 % rise of t;
- the five step/criterion pairs follow τ ln(D/δ) within one sample.

**Proposed rule (DSP-017):**
- An attack or release time is never reported alone. It carries the convention ((a), (b) or (c)), the step levels (from and to, in stimulus coordinates), the criterion (percentage or δ dB), the stimulus frequency, and whether it was measured on the gain trace or on the output envelope.
- For a black-box device the model-free crossing times of (b) and (c) are measured. τ is reported only from a fit whose model is stated (one-pole, with its residual).

### 2.6 Gain-trace extraction — Proposed

g[n] = y[n]/x[n] is undefined at zero crossings. **Proposed method:**
- drive a carrier sine at f_c and estimate the complex amplitude ratio over short frames by the C19 line fit, or by a demodulation with a stated low-pass;
- report the time resolution, which is limited by f_c and the frame length;
- report the frame-to-time convention: the centre of the frame.

Alternatives, such as a sidechain tap on mock processors only, are **references for fixtures, never measurements of a black box**. The time resolution must be well below the time constants measured. That ratio is a provisional engineering setting, to be derived in M2.10.

### 2.7 Hold, lookahead and latency — Proposed

- Lookahead shows as gain reduction starting **before** the transient in the output time base. After subtracting the device's declared latency (M1/M2.1 latency), it is reported as `lookahead_s`.
- Hold time is the interval between the end of the transient and the start of release.
- A mismatch between declared latency and measured alignment is a defect fixture (§4).

### 2.8 Stereo linking — Proposed

Linking is the inter-channel gain-reduction difference ΔGR(t) = GR_L(t) − GR_R(t) under a one-sided stimulus (signal on L only, or louder on L):
- linked (max or sum detector): ΔGR = 0;
- unlinked: GR_R = 0.

Image shift is reported through M2.7's ΔG. Under a declared linking mode, a deviation is a defect.

### 2.9 Transient overshoot (limiter scope) — Proposed

Overshoot is the maximum **sample-peak** output above the declared ceiling after a level step, in dB re the ceiling. Inter-sample (true) peaks are out of scope (LIM-11). A device that is sample-peak compliant may still exceed the ceiling between samples, and the report says so.

### 2.10 LF gain modulation — Established mechanism; Proposed metrics

With a fast release, the detector follows the waveform of an LF tone at f₀. The gain then ripples, mainly at 2f₀ for full-wave detection, and so creates sidebands and harmonics. Two metrics are proposed:
- the gain-ripple amplitude on the gain trace, in dB peak-to-peak;
- the line levels at f₀ ± 2f₀, … by C19/M2.5 methods.

Intentional "character" pumping and LF distortion are characteristics under P4 (§4).

## 3. Independent references

| Quantity | Reference | Independence |
|---|---|---|
| static curve, T, R, W, makeup | closed form in exact rationals (V8-1); hard knee as the W → 0 limit | evaluated from parameters; the mock processor computes per sample in float64 (time-domain recursion, M2 plan §2.2) |
| step response of a one-pole smoother (dB domain) | closed form 1 − a^{n+1}; crossing times τ ln(D/δ) (V8-1) | closed form; the processor runs the recursion |
| steady-state gain at frequency f | for a mock compressor with an ideal (ripple-free) RMS detector over an exact number of periods: closed-form static curve evaluated at A/√2 | closed form; detectors with ripple need a converged reference (§8, R8-2) |
| detector ripple and LF modulation | for a one-pole peak/RMS detector on a pure sine, the periodic steady state is the solution of a linear recursion with periodic input. It can be computed exactly from the period map (geometric series), which is an independent closed form | to be derived and verified in a later round (not verified here) |
| linking | linked: identical gain sequences by construction; reference ΔGR = 0 exactly | structural |

## 4. Fixtures (proposed)

| ID | Fixture | Kind | Reference |
|---|---|---|---|
| F8-01 | feed-forward compressor, quadratic knee (T, R, W, M declared), dB-domain one-pole attack and release | control | static curve and step responses in closed form |
| F8-02 | hard-knee limiter (1/R = 0), declared ceiling | control | static curve; overshoot from the smoother |
| F8-03 | expander or gate (ratio below threshold) | control | mirrored closed form |
| F8-04 | peak and RMS envelope followers alone | control | step response; sine steady state |
| F8-05 | knee defect: hard knee where soft is declared, or wrong W | defect | deviation at T of (1/R − 1)W/8 is missing (V8-1 identity) |
| F8-06 | ratio defect (R off) | defect | slope above the knee ≠ 1/R |
| F8-07 | release uses the attack coefficient | defect | release crossing times |
| F8-08 | smoothing in the linear domain where the dB domain is declared, or the reverse | defect | step-size dependence of crossings differs from τ ln(D/δ) |
| F8-09 | makeup not applied, or applied twice | defect | lower asymptote offset |
| F8-10 | declared-linked stereo, unlinked in fact | defect | ΔGR ≠ 0 |
| F8-11 | lookahead without latency report | defect | gain onset before the transient beyond the declared latency |
| F8-12 | zipper: gain updated per block, not per sample | defect | stepwise gain trace; spectral residual at the block rate (DSP-018) |
| F8-13 | program-dependent release (declared two-stage, "opto-style") | characteristic (P3/P4) | release depends on the stimulus duration as declared |
| F8-14 | fast release with intentional LF distortion | characteristic (P4) | measured ripple and lines; not penalised |
| F8-15 | vintage-modelled gain-reduction element (declared nonlinearity in the gain path) | characteristic (P2/P3/P4) | conformance to the declared model only |

**Heritage policy:** pumping, LF distortion, slow or program-dependent release and knee "colour" are measurements. They are classified *intentional DSP characteristic* when declared, and the profile decides the verdict (policy §2, §3). The defect fixtures F8-05…F8-12 model unintended deviations from the declared design.

## 5. Measurement validity conditions (proposed)

1. **Stationary stimulus** for static points. The frequency and level grid are declared, and the grid must extend beyond T ± W/2 on both sides; otherwise R or W are `not_identifiable`.
2. **Settling.** For a one-pole device, the residual gain error after time t is D e^{−t/τ}, so settling to δ needs t ≥ τ ln(D/δ) (§2.5, exact for the model). For a black box, the gain trace must be stationary within a tolerance over a final window. The tolerance and window are provisional engineering settings, to be derived in M2.10.
3. **Time resolution of the gain trace** against the time constants measured (§2.6): provisional engineering setting, to be derived in M2.10.
4. **Crossing definitions are recorded** with every time value (§2.5). Without them the value is not reported.
5. **Detector convention:** stimulus coordinates are always reported; device coordinates only under a declared detector model.
6. **Noise:** crossing times need an SNR on the gain trace. The noise source and degrees of freedom per C6.

## 6. Statistical questions and pre-registration needs

- Most M2.8 fixtures are deterministic, so exact or a-priori numerical bounds apply.
- **Parameter intervals from fits** (T, R, W, τ) use the actual estimator's covariance (C18). Their coverage on noisy synthetic captures needs a pre-registered study.
- **Classification decisions** need pre-registered α, n and roots before any claim: "knee present" (W > 0), "linked", "program-dependent release" and "lookahead".
- **Crossing-time quantisation:** a crossing is resolved to one sample unless interpolated. The interpolation rule and its error are part of the M2.10 budget (resolution component).

## 7. Candidate acceptance criteria (proposed, not adopted)

1. F8-01…F8-04 meet the closed forms. Static points and parameters use a-priori numerical bounds; crossing times are within ±1 sample for unit-step fixtures, the same rule V8-1 uses for the recursion, justified by sample quantisation.
2. Every defect fixture F8-05…F8-12 is rejected by the case that names it. Every characteristic fixture F8-13…F8-15 is characterised without a defect class under its declared profile.
3. Mutation coverage:
   - threshold reported as onset;
   - ln 9 and 1/e conventions swapped;
   - peak/RMS coordinate mix-up (3.01 dB);
   - gain from broadband RMS instead of the line at f;
   - linking check disabled.
4. The default configuration and all earlier results are unchanged. Identical verdicts on the three CI platforms.

## 8. Risks and open questions

- **R8-1:** "attack time" has no universal definition (§2.5). The owner may want one house convention per profile, which would be an owner decision.
- **R8-2:** detectors with ripple make the "static" gain frequency-dependent, so the steady-state reference needs the periodic-state derivation (§3). It is not done in this round.
- **R8-3:** feedback compressors (detector after the gain stage) have an implicit static curve. The reference then needs a fixed-point solution, exact in rationals for the quadratic knee or converged with a record (C10).
- **R8-4:** multiband dynamics combine M2.8 with crossover filters, giving band-split static curves. **Proposed:** out of round-1 scope.
- **R8-5:** look-ahead limiters with true-peak detection cannot be fully assessed until DSP-023 exists.
- **Q8-1 (contract):** a new entry (C21 "dynamics") for:
  - stimulus-level coordinates and `level_convention`;
  - threshold as the asymptote intersection;
  - the time-constant conventions (a)/(b)/(c) with mandatory metadata;
  - the units `_db_per_db` (P9) and `_s`.
- **Q8-2 (C9):** prefixed codes, for example `DYN_NOT_SETTLED`, `DYN_LEVEL_GRID_INSUFFICIENT` and `DYN_CROSSING_UNDEFINED` (provisional names; to be collision-checked against `errors.py`).

## 9. Dependencies

| Stage | Needed for |
|---|---|
| M1 levels, latency | level conventions; latency for lookahead |
| M2.1 | BLA below the knee; latency and IR |
| M2.3 Stage B C19 (candidate) | line amplitude at the stimulus frequency (§2.2) and LF modulation lines |
| M2.5 | harmonic analysis of gain-modulation distortion |
| M2.7 | inter-channel metrics for linking |
| M2.10 | settling, resolution and noise thresholds (§5) |

## 10. Effort estimate (planning range, not a commitment)

**Range:** about 10 to 35 hours of elapsed programme time to a reviewable baseline.

**Basis:**
- M2.1 took about 7.3 h from plan to formal acceptance and was mostly deterministic. M2.2, with its statistics phases and three corrective cycles, took about 32 h to baseline revision 2 (git history; see the M2.7 plan §11 for the commits).
- M2.8 is mostly deterministic, like M2.1. It needs a new gain-trace method (§2.6), the periodic-state reference (R8-2) and a dependency on the candidate C19, which add work. Pre-registered classification statistics (§6) move it towards the M2.2 end.

These are elapsed times, not effort, and not a production speed claim.

## 11. References

- D. Giannoulis, M. Massberg and J. D. Reiss, "Digital Dynamic Range Compressor Design — A Tutorial and Analysis", *J. Audio Eng. Soc.* 60(6):399–408, June 2012. AES E-Library https://www.aes.org/e-lib/browse.cfm?elib=16354 (volume, issue and pages confirmed on the AES page 2026-12-02; author names and pages also given by the MathWorks reference list; **paper text not read**; DOI not shown on the page: **Unconfirmed**)
- MathWorks, "Dynamic Range Control" (Audio Toolbox documentation), https://www.mathworks.com/help/audio/ug/dynamic-range-control.html (secondary source for the static-curve formula and the 10–90 % time convention; read 2026-12-02)
- ANSI S3.22-2003, *Specification of Hearing Aid Characteristics*, §6.15.2 (attack and release definitions), public copy https://law.resource.org/pub/us/cfr/ibr/002/ansi.s3.22.2003.pdf (read 2026-12-02; later revisions not checked)
- G. W. McNally, "Dynamic Range Control of Digital Audio Signals", *J. Audio Eng. Soc.*, 1984, AES E-Library https://www.aes.org/e-lib/browse.cfm?elib=4505 (volume and pages **Unconfirmed**: the page did not show them)
- U. Zölzer (ed.), *DAFX: Digital Audio Effects*, 2nd ed., Wiley, 2011, chapter on dynamics processing (**Unconfirmed**: not checked in this round)
