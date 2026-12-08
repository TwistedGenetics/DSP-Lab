# M2.4 production increment 2: implementation note

| | |
|---|---|
| Status | **Implementation note, committed before any production code or fixture of this increment.** Sections 1 to 6 fix the scope, the readings and the acceptance checks in advance; the "Status" section at the end is added after the tests have run |
| Authority | OWNER-025 and OWNER-026 (`docs/governance/OWNER_DECISIONS.md`): production implementation of M2.4, subject to independent review. Deterministic (analytic, exact, mutation) validation only; no binding statistical experiment; no reserved seed |
| Continues | `docs/M2_4_PRODUCTION_INCREMENT_1.md` (its public signatures and results are kept; its test file must pass unchanged) |
| Interface | `docs/M2_4_PRODUCTION_INTERFACE.md` sections 2.6, 2.8, 3.2, 3.3 |
| Criteria referred to | `docs/M2_4_PREREGISTRATION.md` AC-RS-5, AC-RS-6, R2-C5, R2-C6; Revision 3: R3-2 (the group-delay clause applies to Thiran and linear-phase fixtures only), R3-3 (round-trip passband magnitude: a reported field, not judged) |
| Base commit | `315c746`, branch `work/m2.4-production-2` |
| Seeds | none: every fixture is a deterministic formula (N10 uses a Weyl sequence) |

Nothing in this note is an acceptance verdict on M2.4. The checks below are unit-level checks of this increment; the
binding criteria AC-RS-1 to AC-RS-14 are evaluated later, by lab cases, under the pre-registration.

## 1. Scope

| Item | This increment | Deferred |
|---|---|---|
| 2.6 `fractional_delay_error` | implemented, for a `TransferEstimate` of M2.1 (the interface calls the type `TransferResult`; the accepted module names it `TransferEstimate`) | noise intervals (AC-RS-8); time-varying delay (LAB-RS-012 with D changing every sample needs 2.7) |
| 2.6 `latency` | implemented, sources `prototype` and `line_phase`, the four C15 fields always present | latency interval in noise (AC-RS-8, a binding statistical experiment) |
| 2.6 `round_trip` | implemented; the round-trip passband magnitude is a reported field (R3-3 is a proposal: not judged) | |
| 2.5 limitation 64 ≤ N_out ≤ 1022 | upper limit lifted for the unplanned bins inside `resampling.py` (section 5); the rest documented | lower limit and the planned-bin limit (section 5: why, and which configuration change would be needed) |
| 3.2 defects | N02, N07, N08 (constant delay), N10 (fixture; exposed by the existing unplanned-line check only) | N10's named status `time_variance_exceeds_frame` (needs 2.7 `time_varying_tracks`); N08 with a delay changing every sample |
| 3.3 heritage | H01 (hold reconstruction), H04 (the H01 capture, measured twice), H05 (playback with a declared bit depth), in the `HERITAGE` registry, never in `DEFECTS` | H04's evaluation under two profiles (evaluation layer, not in `analysis`); H05 against the M2.3 C quantiser references |
| 2.7, section 4 (lab cases, runner, gate), `errors.py`, configurations, `analysis/lines.py` | not touched | integration authority |

## 2. Decided readings (fixed here, before the code)

1. **Transfer grid.** `nu_cycles_per_sample` must lie on the bins of the estimate: k = rint(ν·N) with
   |ν·N − k| ≤ 4u·max(1, k) (the rounding of k/N computed in binary64 and multiplied back; u = 2⁻⁵³). No
   interpolation of H is done: an off-grid ν is `BAD_ARGUMENT`. (The pre-registered grid points ν = 10⁻⁶ and 10⁻³ are
   therefore reachable only with a period that contains them; that is a lab-case matter.)
2. **Withheld values.** A bin that the estimate masks carries NaN in every error field that needs it (magnitude:
   `magnitude_valid`; phase and group delay: `phase_valid`). NaN means *withheld*, never zero and never "no error".
   At ν = 0 the phase delay is a limit, not a measurement of one bin: `phase_delay_error_samples` is NaN there.
3. **Phase-delay error.** τ_p − D = −arg(H·e^{+j2πνD})/(2πν). The rotation phase frac(k·D/N) is reduced exactly in
   rationals (a float D is taken exactly). The residual phase is unwrapped by `transfer.unwrap_segments` along the
   valid run that contains the DC bin and referred to the polarity of H(0) (the delay model is y(t) = g·x(t − τ);
   `dc_polarity` = sign of g, reported). A bin whose run does not contain the DC bin carries the principal value
   and `phase_delay_anchored_at_dc` = False (the error is then known only modulo 1/ν samples).
4. **Group-delay error.** τ_g − D with τ_g from `TransferEstimate.group_delay(method)` (`phase-difference` or
   `ir-ramp`; default: the configured method), with its qualification unchanged: unqualified bins stay NaN. The
   record repeats `absolute` and `modulus_samples` of M2.1 (periodic data fix a delay only modulo the period).
5. **Numerical bound fields** (interface section 1). `*_numerical_bound` arrays are the rounding of the estimate
   and of this function, from the provisional FFT model of increment 1 (Higham Theorem 24.2 with μ = 16u), for
   power-of-two DFT lengths with the stimulus and response spectra present; otherwise they are NaN and the record
   says so (`numerical_bound_status`). They are not uncertainties and contain no noise term. Section 4 gives them.
6. **Latency, source `prototype`.** Exactly one of `recovery`, `lines` is given (both or neither: `BAD_ARGUMENT`).
   Recovered taps that are exactly symmetric (bitwise, h[i] = h[n−1−i]): latency = j0 + (n − 1)/2 high-rate
   samples, an exact rational (`definition` = `linear_phase_centre`, status `latency_exact`). Otherwise the group
   delay at DC, Σ j·h[j]/Σ h[j], evaluated in exact rationals on the recovered floats (`definition` =
   `dc_group_delay`, status `latency_dc_group_delay`); Σ h = 0 is `NOT_APPLICABLE`. A recovery with a withheld tap
   (NaN) is `NOT_APPLICABLE`: a withheld tap is never read as zero. `latency_bound_s` = 0 in both cases (exact
   functionals of the recovered taps).
7. **Latency, source `line_phase`.** Needs the stimulus phases, which a `ComponentLineSet` does not contain: an
   added keyword `stimulus_phases_rad` (one cosine phase per tone, at input sample 0), and the plan (`plan`
   keyword). Used lines: one contributor, kind `intended`, interior, status `line_detected`, c ≠ 0. Model:
   φ_out,t = ψ_t − 2π f_t τ. Every tone fixes τ modulo N_in/c_t input samples; the set fixes it modulo
   P = N_in/gcd(c_t) (`modulus_in_samples`, exact), status `latency_modulo_period`, representative in [0, P).
   Candidates τ₁ + k·N_in/c₁ (c₁ the smallest used bin, k = 0 … c₁/gcd − 1) are *consistent* when for every used
   tone |wrap(φ_t − ψ_t + 2π c_t τ/N_in)| ≤ δ_t + δ₁·c_t/c₁, with δ_t = `amplitude_numerical_bound`/|c_t| +
   `phase_tolerance_rad` (added keyword, default 0: the caller's declared phase tolerance; no noise interval is
   computed here). Exactly one consistent candidate: the latency is the least-squares slope through the origin of
   the unwrapped lags (unit weights), `latency_bound_s` from Σ c_t δ_t/Σ c_t². More than one: `LATENCY_AMBIGUOUS`.
   None (or no usable line, where every delay is consistent): `LATENCY_AMBIGUOUS` for "no usable line" and
   `LATENCY_MODEL_INVALID` for "no single delay explains the phases" (both codes exist in `errors.py`).
8. **Round trip.** p[m] = Σ_i h[i]·g[mL − s − i] (s = h_j0 + g_j0), one explicit dot product per kept tap
   (decimation built into the index, no full convolution), with the a-priori bound γ_n·Σ|h||g| per tap (n terms).
   `linear_phase` is decided **from the taps**: p symmetric within the sum of the two taps' bounds, or one tap. It
   is not the end-gap rule (that is the reference). `delay_in_samples` = (m_first + m_last)/2 when linear phase,
   else None (withheld). Anti-symmetric taps are not called linear phase (the reference's definition: up to sign).
   `passband` (added keyword, a band in cycles per input sample) adds a `BandFigure` of p from `band_figures`
   (L = 1): reported, never judged (R3-3). No tap in the support: `BAD_ARGUMENT`; L < 1: `RESAMPLE_RATIO_INVALID`.
9. **N07.** The named exposure is: the M2.1 periodic estimate of the capture cannot be formed, i.e.
   `estimate_periodic` raises `NON_STATIONARY` or `NON_FINITE` (the interface's "`NON_FINITE` or stability flag"),
   while the reference says `thiran_is_stable` = False. No stability flag is added to production in this increment.
10. **N10.** The fixture is written. Its pre-registered named check belongs to 2.7. Here it is only shown that the
    existing check C4 (unplanned lines against ε_abs) fails and that no unplanned line receives an image or alias
    class. AC-RS-6 is **not** claimed for N10.
11. **Heritage.** H01, H04, H05 are correct implementations of their declared models and are measured like any
    converter. For H05 the declared model includes the bit depth b: the tolerance of its planned lines is widened by
    the declared quantisation step (|line error| ≤ 2·(q/2) = q, q = 2^−(b−1): a mean of N products of an error of
    at most q/2 with a regressor of modulus ≤ 1, times the factor 2 of a one-sided line). Its unplanned lines are
    reported with detection withheld (no noise reference) and are never given an image or alias class.

## 3. Production derivations (each differs from its reference, C13)

| Function | Production derivation | Reference (tests only) |
|---|---|---|
| `fractional_delay_error` | the M2.1 estimate H on its DFT grid; residual phase after an exactly reduced rotation; M2.1 group delay | `kernels.fir_response` (direct sums), `thiran_response`, `thiran_phase_delay`, `thiran_group_delay`, `lagrange_fd_response` (closed forms with a-priori bounds) |
| `latency` (prototype) | symmetry of the recovered taps, centre or exact rational centroid; units by multiplication with the declaration's exact rates | `multirate.linear_phase_prototype_latency`, `latency_record`, `convert_delay` |
| `latency` (line phase) | congruences of the measured line phases, candidates, least squares | the exact latency reduced modulo the exact modulus; lines predicted by `kernels.lm_image_components` |
| `round_trip` | one dot product per kept tap; symmetry read from the taps | `multirate.round_trip_taps` (`numpy.convolve`, then sampling), `round_trip_linear_phase` (end-gap rule on lengths) |
| `component_lines` (lift) | unplanned bins in batches of at most `max_lines`, detection threshold restored to the union over all unplanned bins | `kernels.lm_image_components` folded by `reference.folding`, `multirate.per_line_check` (check C1 of increment 1) |

## 4. Tolerances (derived before the code is run)

u = 2⁻⁵³, γ_k = k u/(1 − k u). e_N = tη/(1 − tη), t = log₂ N, η = 16u + γ₄ (increment 1, provisional FFT model).
For a one-sided spectrum Z of a real length-N signal, ‖Z‖ = (2Σ|Z_k|² − |Z_0|² − |Z_{N/2}|²)^{1/2}.

**(T1) Per-bin error of H.** Ĥ = Ŷ/X̂ with |δY_k| ≤ a, |δX_k| ≤ b gives exactly
|Ĥ_k − H_k| ≤ (a + |Ĥ_k| b)/(|X̂_k| − b) =: ε_k. Rounding of the estimate: a = (1 + d)·e_N‖Ŷ‖, b = e_N‖X̂‖
(Parseval; d = 10^(dev/20) with dev the estimate's own `max_period_deviation_db`, which bounds ‖y_p‖ ≤ (1 + d)‖ȳ‖;
d = 0 for an aperiodic estimate), plus γ_{M+4}|Ĥ_k| for the mean over M periods and the division.
A device or reference error of at most e_∞ per output sample gives a = N·e_∞, b = 0.

**(T2) Propagation**, for ρ_k = ε_k/|Ĥ_k| < ½ (otherwise the bound is infinite):
magnitude: ε_k; phase: δφ_k = (π/2)ρ_k (asin x ≤ πx/2 on [0, 1]); phase delay: (δφ_k + 32u + (k + 4)·8u)/(2πν_k)
(rotation, atan2 and the accumulated unwrapping sum); group delay by phase difference:
(δφ_{k−1} + 2δφ_k + δφ_{k+1} + 16u)·N/(4π); group delay by the IR ramp, τ = Re(G/H), G = DFT(t·h):
(δG + |τ̂_k| ε_k)/(|Ĥ_k| − ε_k) with δG = (N/4)·Σ_full ε (from |δh(t)| ≤ Σ_full ε/N and Σ|t| ≤ N²/4) for the error
carried by H, and δG = 2e_N(1 + e_N)·(N/2)·‖Ĥ‖ for the two transforms inside the method.
The production bound fields use (T1) with the rounding terms and (T2). The tests compute (T1) with the device
term and (T2) in the test file, with their own code.

**(T3) Device bounds** (declared arithmetic). `mock_fd`: `device_rounding_bound` (increment 1). `mock_farrow`,
constant delay: γ_{3N+T+20}·Σ_p |d|^p Σ_k |C[k][p]|·S_x (branch sums, Horner, coefficient rounding). `mock_thiran`
(direct form, recursion): |ŷ − y|_∞ ≤ S_A·γ_{2N+T+18}·(Σ|b| + Σ|a|)·max(|x|_∞, |ŷ|_∞)/(1 − S_A γ Σ|a|) with
S_A = Σ_n |g[n]|, g the impulse response of 1/A, summed in binary64 until 64 consecutive terms are below 2⁻⁶⁰ of
the running sum. S_A is a **converged sum, not a certificate**; the bound is labelled first-order and provisional.
Start-up: the fixture runs W warm-up periods from the zero state; the remaining transient is bounded by
max|x|·(Σ|b|)·Σ_{n ≥ W·P}|g[n]|, from the same converged sum, and is added to e_∞.

**(T4) IR-ramp time aliasing** (Thiran, periodic data): the periodised response puts the tail t ≥ N/2 at a wrong
time; the error of τ·H is at most 2Σ_{t ≥ N/2} t·|h(t)| (|t − t_centred| ≤ t + N/2 ≤ 2t). Computed from the
fixture's impulse response over 8 periods (converged sum, as T3), divided by |Ĥ_k| − ε_k.

**(T5) Line-phase latency.** A line with |ĉ − c| ≤ e has phase error ≤ (π/2)·e/|ĉ|; e is the increment-1 total
ε_abs of check C1 (device + read + prediction). The latency error is at most N_in·Σ c_t δ_t/(2π Σ c_t²) input
samples, plus the record's own bound.

## 5. The N_out limits of `component_lines` (increment 1, deviation 8)

- **Lower limit, N_out ≥ 64: not lifted.** It is `measurement_validity.lines.min_samples`, a validity threshold of
  `analysis.lines` (C19), read inside `lines.measure`. The only way round it inside `resampling.py` would be to
  repeat the coherent frame until it is long enough. That leaves the amplitudes unchanged but multiplies the
  residual degrees of freedom by the number of copies: the covariance, ν and every detection decision would be
  computed from samples that were never measured. It is therefore refused. What is needed is a plan with
  u ≥ ⌈64/L⌉ (always possible), or a reviewed lower `min_samples` in a new configuration version.
- **Upper limit, unplanned bins: lifted here.** The unplanned bins are read from the residual of the planned fit
  with rectangular weights on a coherent frame; their regressors are exactly orthogonal, so fitting them in
  batches of at most `method_defaults.lines.max_lines` gives the same estimates and the same covariance blocks as
  one fit (up to rounding). `lines.measure` applies its union bound per call, so the detection decision of each
  batch line is re-taken from its recorded p-value against α/(number of all unplanned bins). With at most
  `max_lines` unplanned bins the code path is the single fit of increment 1, unchanged.
- **Upper limit, planned bins: not lifted.** More than `max_lines` planned output bins cannot be split: with Hann
  weights the regressors are not orthogonal, and with any weights the residual noise estimate and the model check
  of a partial fit would count the other planned lines as noise. Needed: `method_defaults.lines.max_lines` at
  least the number of planned output bins (at most N_out/2 + 1), in a new configuration version, and a cheaper
  pairwise resolution loop in `analysis.lines` (its cost grows with the square of the number of lines).

## 6. Acceptance checks (fixed before the code is run)

| ID | Function | Compared with | Tolerance and its origin |
|---|---|---|---|
| F1 | `fractional_delay_error`, linear-phase FIR (`mock_fd`, symmetric taps of odd and even length: integer and half-sample delays) | magnitude: \|`kernels.fir_response`\| − 1; phase delay: the exact (n − 1)/2 on the bins where the reference amplitude is positive; group delay (both methods): the exact (n − 1)/2 (R3-2: linear-phase fixtures are judged) | production bound field + (T1 device term, T2) + `fir_response_error_bound` propagated by T2. AC-RS-5 "device bound + reference bound, both a priori" |
| F2 | the same, Thiran all-pass (`mock_thiran`, N = 1, 2, 3; D on both sides of N) | magnitude: 0 (all-pass) with the bound of `thiran_response`; phase delay: `thiran_phase_delay`; group delay, IR ramp: `thiran_group_delay`; group delay, phase difference: the central difference of the reference phase on the same grid (what the method computes; its discretisation error is not a rounding error) | as F1, plus the reference's `return_bound` values, T3 (recursion, transient) and T4 (IR ramp only). No `ReferenceNotConverged` may occur |
| F3 | the same, Lagrange (`mock_farrow`, constant D) | magnitude and phase delay: `lagrange_fd_response`; group delay: **reported, not judged** (R3-2) | as F1 with `lagrange_fd_response_error_bound` |
| F4 | boundaries | ν = 0 (phase delay withheld, magnitude given); ν = ½; ν off the grid by 10⁻³ of a bin (refused) and by 1 ulp (accepted); D = 0, integer D, D given as float and as Fraction (same result); a masked bin (NaN in every field, never 0); a run that does not contain DC (`phase_delay_anchored_at_dc` False) | exact |
| L1 | `latency`, prototype, symmetric taps | `multirate.linear_phase_prototype_latency` in all four units, for 3/2, 2/3, 4/1, 1/3, 5/7, 160/147, odd and even lengths, centred and causal j0 | exact rational equality (AC-RS-5 "declared latency: exact rational equality in all four units") |
| L2 | `latency`, prototype, non-symmetric taps | the centroid in exact rationals, computed in the test, through `multirate.latency_record` | exact; status `latency_dc_group_delay`; a withheld tap and Σh = 0 are `NOT_APPLICABLE` |
| L3 | `latency`, line phase | the exact latency reduced modulo the exact modulus N_in/gcd | T5; modulus: exact equality; status `latency_modulo_period`; the four fields consistent with `multirate.convert_delay` within 2 ulp |
| L4 | uniqueness boundary | two tones 3 and 5: the wrong candidates differ by 2π/3 at the second tone, so the solution is unique for `phase_tolerance_rad` < π/4 and ambiguous above (reading 7: 2π/3 ≤ δ(1 + 5/3)) | 0.99·π/4: one solution; 1.01·π/4: `LATENCY_AMBIGUOUS`; one declared stimulus phase wrong by 0.3 rad: `LATENCY_MODEL_INVALID`; no usable line: `LATENCY_AMBIGUOUS` |
| L5 | rational round trip L/M then M/L (route A on each stage) | `linear_phase_prototype_latency` per stage; the sum in seconds equals (τ_h + τ_g)/(L·fs_in) exactly; stage 1 `_out_samples` and stage 2 `_in_samples` are the same unit | exact rational equality |
| R1 | `round_trip` taps | `multirate.round_trip_taps` (taps, first index) | \|difference\| ≤ production bound + reference bound, per tap (both a priori); index exact |
| R2 | classification and delay | `multirate.round_trip_linear_phase` on the exhaustive grid of AC-RS-5 (L ≤ 6, lengths ≤ 12, four origin pairs; every case with at least one tap), generic symmetric taps from a fixed formula | 0 disagreements in `linear_phase`, `single_tap`, `delay_in_samples` (AC-RS-5 round-trip rule). The number of cases is recorded |
| R3 | integer round trips 2× and 4×, matched, mismatched and single-tap lengths (LAB-RS-006 shapes) | the exact delay from the reference | exact rational equality; a non-symmetric g gives `linear_phase` False and delay None |
| R4 | passband field | `kernels.fir_response` of the reference taps on 2001 points of the band | the dense values lie inside the reported certificate (enclosure); **no accuracy tolerance is applied** (R3-3 is a proposal) |
| U1 | lifted limit | check C1 of increment 1 on a capture with N_out = 1056 (529 bins, 523 unplanned: two batches) | as C1: 0 `fail`, every intended line `pass`; every bin present exactly once |
| U2 | batches against one fit | the same increment-1 capture measured with the batch limit forced to 20 lines and unforced, with a noise reference | amplitudes equal within the sum of both `amplitude_numerical_bound`; `detected` and `status` identical for every bin |

**Defective converters: what exposes each one.**

| ID | Exposed by | Check |
|---|---|---|
| N02 integer-rounded compensation | `round_trip` gives a half-sample delay; the compensated device, measured against a declared residual delay 0, shows a phase-delay and group-delay error of ½ sample; the null residual \|1 − H\| equals \|1 − P_ref(ν)e^{j2πν d}\| | F1-type tolerance; the same device with an integer round-trip delay passes at residual delay 0 |
| N07 unstable Thiran (D < N − 1) | reading 9 | `thiran_is_stable` False and the estimate raises `NON_STATIONARY` or `NON_FINITE`; D > N − 1 passes F2 |
| N08 Farrow, one coefficient × (1 + 10⁻⁶) | F3 fails | at least one grid point outside the F3 tolerance in magnitude or phase delay; the correct Farrow passes |
| N10 read-position jitter | reading 10 | C4 fails (an unplanned line above ε_abs); no unplanned line has an image or alias class; without a noise reference the decision is withheld |

Every correct template of this increment (`mock_fd` linear phase, `mock_thiran` stable, `mock_farrow`,
`mock_round_trip`) and H01, H04, H05 must pass their checks against their own declared models. Heritage fixtures are
never members of `DEFECTS`; no record of the module contains a verdict; every status a heritage capture receives is
a measurement status (`line_detected`, `below_noise_floor`, `not_identifiable`, `collision_unresolved`,
`detection_withheld_no_noise_reference`), and an unplanned line is never given a component class.

**Mutations of the production code** (each must make a named check fail; at least 8): latency reported in output
samples where input samples are meant (L1); prototype centre without j0 (L1); stimulus phase ignored (L3);
ambiguity test disabled (L4); round trip without the single-tap exception (R2); decimation phase offset by one
high-rate sample (R1); rotation with the wrong sign (F1); D offset by one sample (F1); magnitude error without the
−1 (F1); a masked bin returned as 0 (F4); batch union bound not restored (U2); a batch dropped (U1).

## 7. Tests and cost

`tests/analytic/test_m2_4_production_increment_2.py`, target below 90 s on the shared machine. Before the final
report: both M2.4 production test files, `test_reference_independence.py`, the reference kernel and multirate tests.

## Status (added after the tests ran; sections 1 to 7 above are unchanged since commit `9c8d096`)

**Commits (branch `work/m2.4-production-2`).** `9c8d096` this note before code; `bc38ecd` fixtures; `6163807`
production functions; `ccb710e` the test file as first written, before its first run; `7a0c2a0` three test-side
corrections and one limitation test; then this section. Environment: CPython 3.13, NumPy 2.5.3, SciPy 1.18.1
(through `analysis.lines` only), Linux, one thread. No seed root was used.

**Run.** `PYTHONPATH=src /tmp/venvt/bin/python -m pytest tests/analytic/test_m2_4_production_increment_2.py`:
60 passed, 9 s. With `test_m2_4_production_increment_1.py` (unchanged: 87 passed, 1 skipped as before),
`test_reference_independence.py`, the five reference kernel and multirate files, the fixture test, the round-5
deterministic file, `test_lines.py` and `test_folding.py`: 861 passed, 1 skipped, 28 s. The full suite and
`validate-lab` were not run (no lab case was added or changed).

### What passed

| Check | Outcome |
|---|---|
| F1 | 4 symmetric FIR filters (delays 2, 5/2, 1/2, 4) × 2 group-delay methods, every bin of a 64-sample period. Largest \|error\|/tolerance: 8.0 × 10⁻⁴ (magnitude), 7.8 × 10⁻⁴ (phase delay), 1.0 × 10⁻⁴ (group delay). Measured errors about 10⁻¹⁵ samples against production bound fields of 3 × 10⁻¹² (phase delay), 9 × 10⁻¹² (phase difference) and 4 × 10⁻¹⁰ samples (IR ramp): the provisional FFT model is conservative by 10³ to 10⁵ here |
| F2 | Thiran N = 1, 2, 3 at D = 0.75, 1.5, 1.75, 2.5, 2.625, 3.5 × 2 methods, 129 bins: 0 `ReferenceNotConverged`; largest ratios 2.3 × 10⁻⁴, 3.8 × 10⁻⁴, 1.2 × 10⁻⁴; IR ramp against `thiran_group_delay`, phase difference against the central difference of the reference phase. Largest tolerance used: 9.4 × 10⁻⁹ samples (IR ramp) |
| F3 | Lagrange through the Farrow fixture, N = 1, 3, 5, D including 0 and N: magnitude and phase delay inside the tolerance (ratios ≤ 6.7 × 10⁻⁴); group delay reported and not judged (R3-2) |
| F4 | every boundary of the list; a masked bin is NaN in all three fields; bins above it are not anchored; negative polarity reported; bounds withheld (NaN, stated) for a 60-sample period |
| L1, L2, L5 | exact rational equality in all four units on 10 symmetric cases (including 160/147, centred and causal), through route A for three prototypes, for the exact centroid of non-symmetric taps, and for the 3/2 then 2/3 round trip (the delays add exactly in seconds and at both rates) |
| L3 | line-phase latency for four prototype origins (latencies 16, 1/3, 0 and 61/3 input samples): circular distance to the exact value below 10⁻¹⁵ against a tolerance of 4.1 × 10⁻¹² input samples; modulus 64 exactly |
| L4 | unique at 0.99·π/4, `LATENCY_AMBIGUOUS` at 1.01·π/4; `LATENCY_MODEL_INVALID` for a wrong stimulus phase; `LATENCY_AMBIGUOUS` for a DC-only stimulus |
| R1, R2 | 3456 grid points (L ≤ 6, lengths ≤ 12, origin pairs (0,0), (1,0), (0,2), (−3,1)): 3389 with taps, 67 empty (refused by both sides); **0 tap failures, 0 rule disagreements**; 1677 linear-phase cases, 380 of them single-tap. The pre-registration quotes 3409 cases for the round-3 grid; its four origin pairs are not recorded in the documents read, so the count differs and is reported as it is |
| R3, R4 | 7 shapes at 2× and 4×; non-symmetric g: `linear_phase` False, delay None. Passband field: −0.000572 to +0.000948 dB re 1 on [0, 0.2], certified ripple ≤ 1.52 × 10⁻³ dB, dense reference values inside the certificate; not judged |
| U1 | N_out = 1056 (529 bins, 520 unplanned in two batches of 260): 0 `fail`, every intended line `pass`, 2 s |
| U2 | batches of 5 against the single fit on 29 captures: identical status, decision and kind on every bin, amplitudes inside both numerical bounds, both detection outcomes seen |
| N02 | half-sample error measured (phase-delay ratio 5 × 10¹¹ against declared 0; passes against −1/2; null residual equals the reference); the integer-delay round trip passes |
| N07 | four unstable cases: reference says unstable; the estimate raises `NON_STATIONARY` (three) or `NON_FINITE` (one); see deviation 1 |
| N08 | one coefficient × (1 + 10⁻⁶): ratios 5 × 10⁵ (magnitude) and 1.2 × 10⁵ (phase delay); the correct Farrow passes |
| N10 | C4 fails on an unplanned line; all unplanned lines have kind `unplanned`, detection withheld. **AC-RS-6 not claimed** (reading 10) |
| Heritage | H01, H04 pass C1 against the hold kernel; H04 capture and record identical to H01; H05 passes with the declared step and fails without it (the quantiser is present); statuses are measurement statuses only; registries disjoint |
| Mutations | 12 of 12 production mutants rejected by their named check |

### Failed or repeated work

The test file was committed (`ccb710e`) and then run for the first time: 52 passed, 6 failed. No production code,
tolerance or criterion was changed afterwards; the corrections are in the test file (`7a0c2a0`), and the file was
run again (60 passed).

1. **N07, two of three cases.** The unstable captures stayed finite (peaks 4 × 10²⁸³ and 1.5 × 10²¹⁹). M2.1
   `estimate_periodic` squares the capture before its stationarity decision, which overflows and emits a
   `RuntimeWarning`; the project turns warnings into errors, so the test saw the warning instead of the code. With
   the warning not escalated the code is `NON_STATIONARY`, as reading 9 says. The test now pins both facts, and a
   mildly unstable case (D = 0.99, peak 2 × 10⁴) was added, which raises `NON_STATIONARY` with no warning.
2. **R3, one fixture.** The "single tap late" shape had no tap in its support (a test error: origins 3 and 2
   with L = 4). Origins changed to 3 and 3.
3. **U2 and its two mutants.** The first stimulus was a noise-free capture plus one small line. With batches, the
   batches that held only rounding-level content failed the relative refinement test of `analysis.lines`
   (`ILL_CONDITIONED`): a real limitation of the lift, now stated below and pinned by its own test. The U2
   stimulus now carries a declared Weyl sequence in the capture, so that every batch has content. The U2 criterion
   is unchanged. The note fixed "batch limit 20"; the test uses 5 and an added line of 29 amplitudes, because with
   20 and a bare capture no decision lies between the two thresholds and the union-bound mutant could not be
   rejected.

After the second run one script printed the margins quoted in the table (largest ratios, bounds, the L3 values).
It changed nothing.

### Deviations from the interface and from sections 1 to 6, with reasons

1. **N07 exposure depends on the warning filter** (item 1 above). Production has no function that receives the
   capture before M2.1 does, so nothing in `resampling.py` can turn the overflow into a code.
2. `fractional_delay_error`: the type is `TransferEstimate`; added keyword `group_delay_method`; added fields
   (`bins`, `delay_samples`, `phase_delay_anchored_at_dc`, `dc_polarity`, `group_delay_absolute`,
   `group_delay_modulus_samples`, three `*_numerical_bound*` arrays, `numerical_bound_status`,
   `group_delay_wrap_bound_samples`, `n_fft`, `estimator`).
3. `latency`: added keywords `stimulus_phases_rad` and `phase_tolerance_rad`. Reading 7 also named a `plan`
   keyword; it was not needed (the tone bins follow from the line frequencies) and was not added. Added fields
   `definition`, `modulus_in_samples`, `lines_used`. `LATENCY_MODEL_INVALID` is used where no delay fits.
4. `round_trip`: added keywords `passband`, `grid_cells_per_lobe`, `taylor_order`, `refinement_candidates`; added
   fields `first_tap_in_samples`, `taps_bound`, `nominal_delay_in_samples`, `symmetry_residual_max_abs`,
   `passband_figure`. `j0_high_rate_samples` is the high-rate index of the first kept tap (m_first·L).
5. The pre-registered mutant "round-trip rule without the single-tap exception" has no counterpart: symmetry is read
   from the taps, and one tap is symmetric. It is replaced by "nominal delay reported for a single tap".
6. `signals/resamplers.py`: `mock_thiran` is not in periodic steady state (zero initial state; the caller supplies
   warm-up periods). Its device bound uses a converged sum and is labelled provisional. `mock_farrow` takes the
   coefficient error as one optional argument; N08 is the wrapper `mock_farrow_n08`.
7. The production bound fields are 10³ to 10⁵ times the measured errors. They are a-priori and loose, not tight.

### Limitations

- **Batched unplanned bins in a noise-free capture.** If one batch holds only rounding-level content while another
  holds a real unexplained line, `component_lines` raises `ILL_CONDITIONED` (from `analysis.lines`). Nothing is
  misreported. It does not occur when every batch has content above about 10⁹ times the rounding leak (any capture
  with noise), nor for N_out ≤ 1022 (single fit). Removing it needs a change in `analysis.lines` (an absolute floor
  in its refinement test) or a larger `max_lines`.
- N_out < 64 and more than `max_lines` planned bins: not lifted (section 5).
- The line-phase latency has no noise interval; the phase-delay error away from a DC-anchored run is a principal
  value; ν must lie on the estimate's grid.

### Deferred

2.7 (`ratio_estimate`, `time_varying_tracks`), N10's named status, N08 and LAB-RS-012 with a delay changing every
sample (the fixture supports it and agrees with `farrow_lagrange_filter`; no production function measures it), the
latency interval in noise (AC-RS-8), H04 under two profiles, H05 against the quantiser references,
`band_figure_tone_sampled`, `NON_STATIONARY` in `component_lines`, lab cases, gate conditions, configuration keys,
registration of the `RESAMPLE_*` codes.

### Questions for the integration authority

1. `estimate_periodic` on a finite capture above about 10¹⁵⁴ overflows before it decides (deviation 1). Should
   M2.1 refuse such a capture with a code, and which one?
2. The refinement test of `analysis.lines` is relative to ‖θ‖ and fails for a fit whose lines are all at the
   rounding level beside larger content outside the fit. Is an absolute floor acceptable there, or should
   `max_lines` be raised so that batches are never needed?
3. Reading 6: for a non-symmetric prototype the latency is the group delay at DC. Is that the wanted single number,
   or should the record be refused?
4. Reading 7: is a caller-declared `phase_tolerance_rad` the right deterministic stand-in until the noise interval
   of AC-RS-8 exists? `LATENCY_MODEL_INVALID` for "no delay fits": acceptable use of that code?
5. H05 with a noise reference would label its quantisation lines `black_box_anomaly`. The status means "not
   explained by the linear plan". Should a declared quantiser change the status wording for heritage captures, or
   is that the lab case's job?
6. The round-3 exhaustive grid is quoted as 3409 cases; which four origin pairs define it?
7. The off-grid points ν = 10⁻⁶ and 10⁻³ of R2-C5 need a period that contains them (10⁶ samples). Is interpolation
   of H wanted, or a different grid?
