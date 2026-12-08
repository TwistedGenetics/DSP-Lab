# M2.3 Stage E: nonlinear and quantiser aliasing, and the image role: design

OWNER-026 continues M2.3. Stage E is R15 step 4 of the M2.3 plan (capability C: folded harmonics of a nonlinearity,
and the residual left by oversampling or ADAA) together with the role taxonomy for resampling images that Stage D
left open (Stage D design, section 3). Preparation: `docs/M2_3_STAGE_D_PREPARATION.md` (written under checkpoint 18,
when this work was still called "Stage D").

This design is committed **before** any Stage E code. It follows the controlled pattern of Stages C and D: declared
models from the independent reference library, analytic acceptance, and no statistics (false attribution rate,
consistency-test size, A₉₀ calibration and every other statistical property stay with the pre-registered study of
plan R15 step 11). Configuration 8.0.0 stays a candidate. Gate revision 1 (`runner/line_gate.py`) is in force;
revision 2 is not wired in and Stage E does not wire it.

**Hard rules of this stage.**
1. An unexplained component is never classified as aliasing or as an image. Only a component of the *declared* model
   can carry the role `alias` or `image`; a detected line outside the model is a `black_box_anomaly` (Stage C).
2. Withheld is never absent. A withheld claim states nothing; a line that is not detected is "not detected", with a
   detection limit when the gate permits one.
3. Nothing is labelled a defect. Stage E code characterises against a declared model. Quantisation lines, clipping
   harmonics, intentional aliasing and interpolation images are characteristics under the Heritage DSP Protection
   Policy; whether a characteristic is wanted is a product decision outside this code.
4. No existing threshold, constant or default changes.
5. Stages A to D behave exactly as before (section 4 and E-11).

## 1. Modules

| Module | Content | Imports |
|---|---|---|
| `runner/nonlinear_models.py` (revision 1, new) | declared device models (section 2), the image marking of section 3, and the role summary of section 5 | `reference/nonlinear.py`, `reference/kernels.py`, `reference/folding.py`, `analysis/folding.py`, and from `analysis/aliasing.py` only the component type `ImageComponent` and the role and status names. No estimator (`analysis.lines`), no device (`dsp_lab.signals`) |
| `signals/nonlinear_devices_stage_e.py` (new) | time-domain fixture devices that no existing fixture provides: an exact-phase tone, a first-order ADAA waveshaper in its division form, an oversampled waveshaper with a declared decimation FIR, and a declared windowed-sinc prototype | NumPy only |
| `signals/nonlinear.py`, `signals/resamplers.py` (existing, read only) | polynomial, hard clip, quantisers, `threshold_distance`; `mock_polyphase`, `tone_input`, `hold_prototype`, `linear_prototype` | unchanged |
| `analysis/aliasing.py` | the strictly additive change of section 4 | unchanged |
| `runner/cases_m2_3_stage_e.py` (new) | LAB-NLA lab cases under 8.0.0 | analysis, reference, models, devices |

A model is never derived from the device code, and a device is never generated from a reference series: the
comparison is a time-domain device against a frequency-domain (or exactly sampled) model.

## 2. Declared device models

Every model is a `DeclaredModel` (the Stage D record: components, family, parameters, truncation, exactness). The
drive is x = A cos(2π f0 t + φ) (C3, cosine phase, origin at sample 0). Line k is c_k = b_k e^{jkφ}
(`nonlinear.complex_amplitudes`), at the unfolded frequency k·f0; b_0 is a 0 Hz component when it is not zero.
Origin labels: `mean`, `harmonic k`, `wanted`, `image i`.

| Model | Built from | Exactness class | Truncation record |
|---|---|---|---|
| (a) `polynomial_model(coeffs, A, f0, fs, phase)` | `chebyshev_cosine_coefficients` | exact (rational); finite, D = degree | none: orders above D are exactly zero |
| (b) `clip_model(A, c_plus, c_minus, f0, fs, kmax, phase)` | `clip_cosine_coefficients`; V from `clip_derivative_variation` | exact series (closed form); finite order kmax | certified bound: every omitted line ≤ V/(π k²) (`coefficient_decay_bound`, kink class); the folded sum of all omitted lines on any one observed line ≤ V/(π kmax), because Σ_{k>K} k⁻² < 1/K |
| (c) `quantiser_model(step, rule, A, f0, fs, kmax, phase)`, rule `mid-tread` or `mid-rise` | `uniform_quantiser_staircase`, `staircase_cosine_coefficients`; V from `staircase_variation` | exact series (closed form); finite order kmax | per omitted line ≤ V/(π k) (jump class). This bound is not summable, so **no bound on the folded tail exists**: against a sampled record the series is `reference_limited` (preparation note, question 2). The model records this and is used as a cross-check only |
| (b, c) `sampled_static_model(curve, A, P, q, fs, phase)` for a **coherent** fundamental f0 = (P/q)·fs | the exactly phased samples of the drive (`reference/folding.sampled`), the declared static curve, and the direct-sum line reference `reference/folding.dft_line` | exact up to float64 rounding of a direct sum of q terms (`folding.EXACTNESS_DFT`). Binding reference for kink and jump devices (round-4 decision CQ-R4-2) | none: every harmonic is included |
| (d) `adaa1_polynomial_model(coeffs, A, f0, fs, phase)` | `adaa1_polynomial_lines` at ν = f0/fs | exact; finite, D = degree | none |
| (d) `oversampled_model(base, L, taps, j0, fs)` | a base model (a) or (b), each component multiplied by `kernels.fir_response(taps, k f0 / (L fs), j0)` | that of the base model, times an exact finite sum | base bound times G = Σ\|h\| (since \|H\| ≤ Σ\|h\|) |
| (e) `src_image_model(f, fs_in, L, M, taps, j0, A, phase)` | `kernels.lm_image_components` | exact; finite, L components | none |

Notes on the models.

- **Declared static curves.** `sampled_static_model` needs the curve's value at each sample. The curve is part of the
  declaration (like the table of the Stage D wavetable model): `polynomial_curve`, `clip_curve` and
  `staircase_curve` in the model module evaluate the declared map itself. The staircase curve uses the threshold and
  level lists of `uniform_quantiser_staircase` (a search over thresholds), while the device is `step·floor(x/step +
  ½)`: two different computations. A sample closer than 10⁻⁹ to a threshold is refused (`ValueError`), following
  pre-registration rule R2-2(n): float64 rounding of the drive could otherwise move a sample across a threshold, and
  the value there would not be defined by the model.
- **Oversampled stage.** The modelled stage is: the tone at the high rate L·fs, the memoryless curve at the high
  rate, a declared FIR (taps on high-rate indices j0 … j0 + len − 1), then every L-th sample. Harmonic k is the
  continuous-time component Re{c_k e^{j2πk f0 t}}; sampling it at L·fs, filtering and keeping every L-th sample
  gives Re{c_k H(k f0/(L fs)) e^{j2πk f0 n/fs}} exactly (H is periodic, so this also holds when k·f0 exceeds
  L·fs/2). The residual alias after oversampling is therefore the unfolded series times the filter response at each
  harmonic (plan §6.3), and Stage A folds it at fs. **Not modelled:** the interpolation filter in front of the
  curve. The fixture generates the tone at the high rate directly; a real interpolator leaves images that
  intermodulate in the curve, and that model is withheld (status section).
- **ADAA1.** y[n] = (F(x[n]) − F(x[n−1]))/(x[n] − x[n−1]). For a polynomial the reference gives every line exactly,
  including the half-sample delay and the level change of each harmonic. The predicted residual alias is the set of
  lines with k·f0 > fs/2. ADAA1 of a kink or jump curve has no independent reference in `reference/nonlinear.py`
  (the only route would repeat the device formula), so it is withheld.
- **Quantiser (Heritage policy).** Quantisation lines of a declared quantiser are a characteristic: bit reduction is
  a creative and a historical behaviour. The model predicts them; Stage E reports their power as a spectral error
  against the declared intended signal and attaches no judgement.
- **Sample-rate conversion kernel.** For the polyphase L/M converter with prototype h, the output of a tone at f is
  the set g_i = f + i·fs_in, i = 0 … L − 1, with s_i = (A/L) e^{jφ} H(g_i/(L fs_in)), observed at fs_out = L·fs_in/M
  (C15 time origin: input sample 0). Component 0 is the converted input tone (`wanted`); components i ≥ 1 are the
  images of the input-rate spectrum that the declared kernel passes (`image i`).

## 3. Roles, including `image`

Stage C assigns a role from the unfolded frequency alone: `intended` (f < fs/2), `alias` (f > fs/2), `edge`. That
cannot describe a resampler: an interpolation image below the output Nyquist frequency is not folded, yet it is not
intended signal either; and an image above it is folded, yet its cause is the kernel, not the output sampling of
wanted content.

Stage E adds one role, **`image`**: a component that the **declared sample-rate conversion kernel** produces as a
replica of the input-rate spectrum. The role comes from the declaration, never from a measurement:

| Contribution | Role |
|---|---|
| a plain component (every Stage A to D model) | as in Stage C: `intended`, `alias` or `edge` |
| a component declared as an image, when Stage C's rule gives `edge` (f = fs/2, or folded onto 0 Hz or fs/2) | `edge` (unchanged: the fold direction is undefined) |
| a component declared as an image, otherwise | `image`, whether or not it is folded at the output rate. The contribution record keeps Stage A's fold data (m, direction, conjugated), so a folded image is visible as an image with m ≥ 1 |

- `src_image_model` declares components i ≥ 1 as images and component 0 as a plain component. A decimator (L = 1)
  has no image: a tone above the output Nyquist frequency is `alias`.
- `mark_images(components, predicate)` re-declares components of an existing model as images by origin label. It
  serves the Stage D wavetable model, whose labels are `image (k, m)` (Stage D section 3 left their role to this
  stage). The Stage D module is not changed.
- A line's role is the set of its contributions' roles, as before (`image`, or `mixed(image+intended)` and so on).

## 4. Additive change to `analysis/aliasing.py`

1. A new role constant `IMAGE = "image"`.
2. A new component type `ImageComponent`, a subclass of `folding.Component` with no new field. It declares that the
   component is an image of a declared conversion kernel.
3. A new path in `plan`: a contribution that comes from an `ImageComponent` gets the role `IMAGE` unless the Stage C
   rule (`contribution_role`, unchanged) gives `EDGE`.

Nothing else changes: `contribution_role`, `identify`, `spectral_error`, the statuses, the constants and the method
revision are untouched. A model made only of plain `folding.Component` records never reaches the new path, so every
existing result is unchanged (E-11). `METHOD_REVISION` stays 1 because no existing input gives a different output.

Effect on the unchanged modules, which read the roles from the plan:
- `identify` gives image lines the same statuses as any other predicted line (section 4 of the Stage C design).
- `aliasing_entry.identify` counts alias power only on lines whose roles are exactly {`alias`} and intended power only
  on {`intended`}. An image line is therefore **never counted as alias power or as intended power**; it appears in
  `excluded_lines`. (Its listed reason there is the generic text for mixed and edge lines, which the unchanged entry
  point cannot refine; the role itself is `image`.)
- `aliasing_entry.identify_sweep` attributes only single-contribution `alias` lines, so an image is never given a
  fold-origin attribution.

## 5. What `identify` can and cannot claim (gate revision 1)

`nonlinear_models.role_summary(gated_result)` adds the image aggregate that the entry point lacks: the identified
image power, Σ|ĉ|²/2 over lines whose contributions are all images, whose gated status is `model_consistent`, and
whose amplitude claim is permitted. Every other image line is listed as excluded with its status. Probe lines
(no contribution) are never counted.

| Device | Fundamental | Route | Can be claimed | Cannot be claimed |
|---|---|---|---|---|
| (a) polynomial, (d) ADAA1 polynomial, (d) oversampled polynomial | not coherent, no collision | `aliasing_entry.identify` with the exact finite model | per single-contribution line: `model_consistent` or `model_inconsistent`, with role and fold; identified alias power; with a noise reference and a complete model, `below_noise_floor` with A₉₀ for a residual alias below the floor | attribution of colliding harmonics; any statement on a withheld line; "absent" |
| (b) hard clip, (c) quantiser | coherent, f0 = (P/q)·fs | `aliasing.spectral_error` against the declared intended signal, compared with the exact sampled model | the alias (or quantisation) error power and its ratio to the intended power | any attribution: every line is a collision of infinitely many harmonics |
| (b) hard clip, (c) quantiser | not coherent | a truncated series model in `identify` | **nothing in this stage.** The omitted harmonics are real lines that the model does not contain; revision 1 flags them as `UNMODELLED_CONTENT` and withholds every non-detection, and whether the remaining consistency tests keep their size with unmodelled lines nearby is a statistical question for the pre-registered study | everything |
| (d) oversampled hard clip | coherent | exact device lines against the folded truncated model with its certified tail bound | agreement within the bound (E-1, E-7) | a spectral-error acceptance: the reference is limited by the tail bound (`reference_limited`) |
| (e) declared conversion kernel | any without collision | `identify` with `src_image_model`, then `role_summary` | per line: role `image`, status, fold; identified image power, kept apart from alias power | that an image is unwanted; attribution of a line that the declared kernel does not predict |

In every route an unexplained line is at most a `black_box_anomaly` at a probe frequency.

## 6. Fixtures

fs = 48000 Hz for every capture that is analysed. Deterministic; noise draws come from label-derived fixture roots
that are **not statistical evidence** and are not reserved or spent roots:

- lab cases: label `DSP-LAB M2.3 Stage E lab cases (deterministic fixtures, not statistical evidence)`, root
  7750783221241440966;
- tests: label `DSP-LAB M2.3 Stage E analytic test fixtures (deterministic, not statistical evidence)`, root
  7840993215975546327.

| Symbol | Value |
|---|---|
| POLY | g(x) = x − 0.5x³ + 0.6x⁵ + 0.2x⁶ + 0.4x⁷; A = 4/5; φ = 0.3 rad |
| coherent grid | q = 509 (prime), P = 37: f0 = (37/509)·fs, record of q samples (exact DFT comparison) |
| non-coherent | f0 = 5001 Hz, N = 8192, white noise σ = 10⁻⁴ plus a noise-reference capture of the same σ |
| clips | symmetric c = 0.5 and asymmetric (c₊, c₋) = (0.6, 0.3), A = 1, φ = 0.3 |
| quantisers | mid-tread and mid-rise, step 2⁻⁷, 2⁻¹¹, 2⁻¹⁵ (8, 12 and 16 bits over ±1), A = 0.9, φ = 0.3 |
| ADAA1 device | division form; where \|x[n] − x[n−1]\| < τ = 10⁻⁵ it returns f at the midpoint |
| oversampling | L = 2, 4, 8; decimation prototype: Hann-windowed sinc, 16L − 1 taps, cutoff 0.45/L cycles per high-rate sample, unit DC gain, causal (j0 = 0) |
| converters | (L, M, fs_in) = (3, 1, 16000) with the linear and the hold prototype; (3, 2, 32000) with the linear prototype; (1, 2, 96000) with a 15-tap Hann-windowed sinc, cutoff 0.225. Input period N_in = 2048, 4096, 8192 respectively |

With POLY at f0 = 5001 Hz the harmonics are at 5001, 10002, 15003, 20004 Hz (intended) and 25005, 30006, 35007 Hz,
which fold to 22995, 17994 and 12993 Hz (alias). There is no collision.

## 7. Acceptance in this stage (analytic)

u denotes a line's reported standard uncertainty `u_amplitude`. "Within the C-2 bound" means |ĉ − c_ref| ≤ 6√2·u +
10⁻¹² for that line, the bound of Stage C's C-2 (a standardised complex error beyond 6 has probability below 10⁻⁷
per line for a correct estimator with the stated covariance). A power P = Σ|c_k|²/2 over lines that each meet the
C-2 bound satisfies |P̂ − P| ≤ Σ(|c_k| d_k + d_k²/2) with d_k = 6√2·u_k + 10⁻¹² (first-order propagation, with the
second-order term kept): this is "the propagated bound".

- **E-1** Each device equals its model, on a coherent record (exact lines of the device by a direct DFT against the
  model's folded coherent sums):
  1. polynomial (POLY): ≤ 10⁻¹² (both sides are float64 evaluations of exact expressions; Stage D's D-1 bound);
  2. hard clip, symmetric and asymmetric, against `sampled_static_model`: ≤ 10⁻¹²;
  3. quantiser, both rules, three steps, against `sampled_static_model`: ≤ 10⁻¹², with every sample at least 10⁻⁹
     from a threshold;
  4. ADAA1 of POLY against `adaa1_polynomial_model`: ≤ 2·max(2γ₁₆ S_F/τ, τ² M₂/24), where γ₁₆ = 16u/(1 − 16u),
     u = 2⁻⁵³, S_F = Σ|a_n| A^{n+1}/(n+1) bounds |F| and M₂ = Σ n(n−1)|a_n| A^{n−2} bounds |f″|. Derivation: the
     division form divides a difference of two Horner values (each within γ₁₆ S_F for degree 8) by at least τ; below
     τ the midpoint value differs from the divided difference by at most (Δx)² M₂/24; a line is at most twice the
     largest sample error;
  5. oversampled POLY (L = 2, 4, 8) against `oversampled_model`: ≤ 10⁻¹²;
  6. oversampled symmetric clip (L = 4) against the folded `oversampled_model` of `clip_model` with kmax = K:
     ≤ G·V/(πK) + 10⁻¹² for K = 2000 (the certified tail bound of section 2);
  7. the four converters against `src_image_model` folded at fs_out: ≤ 10⁻¹².
- **E-2** Polynomial identification (non-coherent). (1) All 8 predicted lines (mean and 7 harmonics) are
  `model_consistent`; harmonics 5, 6, 7 have role `alias`, the others `intended`; every measured value is within the
  C-2 bound of the reference line. (2) The identified alias power equals Σ_{k=5..7} b_k²/2 within the propagated
  bound. (3) Negative controls: the cubic x − 0.5x³ (highest harmonic 15003 Hz) and the linear device give no
  `alias` role and identified alias power exactly 0; probes at 22995, 17994 and 12993 Hz are `below_noise_floor`
  with a detection limit, never `alias`.
- **E-3** Hard clip at the coherent fundamental (record 4q): the measured spectral error power against the
  band-limited closed-form harmonics equals the reference (sampled model minus the same intended lines) within
  10⁻⁹ relative (Stage D's D-5 bound); `attribution` is `None`.
- **E-4** Quantiser at the coherent fundamental (record 4q), both rules, three steps: the measured spectral error
  power against the intended tone equals the reference within max(10⁻⁹, 2δ·√(M/(2 P_ref))) relative, with
  δ = 4q·2⁻⁵³ (rounding of a direct sum of 4q terms of order 1) and M = 255 lines. The second term matters only for
  the smallest step, where the error lines are about 10⁻⁵ of the tone. No line is attributed; the result carries no
  judgement. The closed-form series is recorded next to the sampled lines as a cross-check without acceptance
  (`reference_limited`).
- **E-5** ADAA1 residual alias. (1) Non-coherent, POLY: every predicted line is `model_consistent` or, for a line
  whose predicted amplitude is below 20u, `below_noise_floor`; none is `model_inconsistent`; measured values of
  detected lines are within the C-2 bound. (2) The identified alias power equals the model's power over the lines
  identified, within the propagated bound. (3) The predicted alias reduction (ADAA1 alias power over memoryless
  alias power, both from the models) is below 1, and the measured ratio of the two identified alias powers agrees
  with it within the propagated bounds of numerator and denominator. (4) Second computation: for f(x) = x³ the ratio
  of the ADAA1 third harmonic to the memoryless one is e^{−j3ω/2} cos ω cos(ω/2), ω = 2πf0/fs (derived by hand from
  the kernel (a³ + a²b + ab² + b³)/4); the model agrees within 10⁻¹³. (5) For f(x) = x the model's fundamental is
  A e^{jφ}·`adaa1_linear_response(f0/fs)` within 10⁻¹⁵.
- **E-6** Oversampling residual (non-coherent, POLY, L = 2, 4, 8): as E-5 (1) and (2) with `oversampled_model`. In
  addition the model's residual alias amplitude of harmonic k equals |b_k|·|H(k f0/(L fs))| computed in the test by
  a direct sum over the taps, within 10⁻¹³.
- **E-7** Convergence of the clip series: the folded partial sums of `clip_model` approach the exact sampled lines;
  for K = M·q + ⌊q/2⌋, M = 4, 16, 64, the largest line error decreases and is at most V/(πK).
- **E-8** Image role in the plan (exact). For the four converters and for the collision fixture ((3, 2, 32000) with
  f = 8000 Hz): observed frequency, fold and conjugation of every contribution equal `reference/folding.zone_fold`;
  component 0 is `intended` or `alias` by its frequency; components i ≥ 1 are `image`, or `edge` where the Stage C
  rule says so; in the collision fixture image 1 falls on the wanted tone (`mixed(image+intended)`) and image 2 on
  fs/2 (`edge`). `mark_images` on the Stage D linear wavetable model gives `image` to exactly the `image (k, m)`
  origins.
- **E-9** Image identification (converter devices plus noise). (1) (3, 1), linear and hold: three lines, all
  `model_consistent`; roles `intended`, `image`, `image`; identified alias power exactly 0; intended power equal to
  the wanted line's within the propagated bound; identified image power equal to the model's within the propagated
  bound; both image lines are in `excluded_lines` of the entry point. (2) (3, 2): both images are folded (m = 1) and
  have role `image`, not `alias`; identified alias power exactly 0. (3) (1, 2) with a tone above the output Nyquist
  frequency: one line, role `alias`, identified image power exactly 0. (4) The ratio of the strongest image of the
  linear converter to that of the hold converter equals the ratio of the kernel spectra from the models within the
  propagated bounds. (5) The collision fixture: the mixed line is `collision_unresolved` and the edge line
  `not_identifiable`; neither is counted in any aggregate.
- **E-10** Unexplained and withheld. (1) A tone at a frequency that no model line occupies, added to the (3, 1)
  linear capture and probed: `black_box_anomaly` with role `probe`; it is counted neither as image nor as alias
  power. (2) Without a noise reference, the residual alias lines of the L = 8 oversampled stage that are not
  detected have the gated status `withheld` (non-detection withheld by `NOISE_MODEL_UNVERIFIED`), are listed as
  excluded and are not counted; no status of any Stage E result is "absent". (3) No Stage E result or model record
  contains the word "defect".
- **E-11** Stages A to D unchanged. (1) For every plain-component model of the Stage C and D tests used here (the
  saw models at five fundamentals, PM, and the band-limited models), `plan` returns exactly what the Stage C
  algorithm returns (an independent re-implementation in the test from `folding.lines` and `contribution_role`).
  (2) A gated identification of the Stage C capture run with `plan` replaced by that re-implementation serialises
  to the same bytes as the normal run. (3) The source text of `contribution_role`, `identify`, `spectral_error` and
  `_consistency_p` is identical to the text at commit 315c746 (SHA-256 after CRLF to LF). (4) The Stage C and
  Stage D test files and lab cases pass unmodified.
- **E-12** Mutation exposure, each by a named test: (1) DC shift b_0 of the polynomial omitted; (2) drive phase
  ignored (c_k = b_k); (3) clip asymmetry ignored; (4) quantiser rule swapped; (5) an ADAA1 device declared with the
  memoryless model; (6) decimation filter response omitted from the oversampled model; (7) decimation filter
  evaluated at f/fs instead of f/(L·fs); (8) image declared as a plain component (the role `image` is lost and the
  folded image is counted as alias power); (9) converter gain 1/L omitted; (10) a probe line counted as image power.
- **E-13** Separation: `nonlinear_models.py` imports no `dsp_lab.signals` and no `dsp_lab.analysis.lines`; the device
  module imports nothing from `dsp_lab`; `analysis/aliasing.py` still imports neither `dsp_lab.reference` nor
  `dsp_lab.runner`.

The statistical properties (false attribution and false image classification rates, consistency-test size with and
without unmodelled content, A₉₀ calibration) are deferred to the pre-registered study and are not claimed here.

## 8. Lab cases

`LAB-NLA-001` … `LAB-NLA-008` and `LAB-NLA-N01` in `runner/cases_m2_3_stage_e.py`, pinned to 8.0.0, registered by one
import line at the end of `runner/cases_m2_1_ca.py`: 001 device equals model (E-1); 002 polynomial identification
and negative controls (E-2); 003 hard clip spectral error and series convergence (E-3, E-7); 004 quantisers (E-4);
005 ADAA1 residual alias (E-5); 006 oversampling residual (E-6); 007 image role (E-8, E-9); 008 unexplained and
withheld (E-10); N01 invalid model requests.

## 9. Status (2026-12-08, after implementation)

Everything below is deterministic and analytic. No statistical property is claimed, no reserved seed was used, and
8.0.0 is still a candidate. Sections 1 to 8 are as committed in `8b3c22e`, before any code; they were not edited.

### Implemented

| Item | Where | Evidence |
|---|---|---|
| Additive image role (`IMAGE`, `ImageComponent`, one path in `plan`) | `analysis/aliasing.py` (`1ae83ce`) | E-11: plan of plain components equals the Stage C algorithm; gated identification byte-identical with the Stage C plan substituted; source of `contribution_role`, `_theta`, `_consistency_p`, `identify`, `spectral_error` identical to 315c746; Stage C and D tests (63) and lab cases pass unmodified |
| Declared models (a) to (e), declared curves, sampled models, `mark_images`, `role_summary` | `runner/nonlinear_models.py` revision 1 | E-1 to E-10 |
| Fixture devices: exact-phase tone, ADAA1 polynomial (division form), oversampled waveshaper, windowed-sinc prototype | `signals/nonlinear_devices_stage_e.py` | E-1, E-13 |
| Lab cases LAB-NLA-001 … 008, N01 | `runner/cases_m2_3_stage_e.py`, registered at the end of `cases_m2_1_ca.py` | validate-lab: 9 of 9 pass; whole lab 176 of 176 pass (167 before this stage) |
| Tests: 48 (E-1 … E-13, ten mutations) | `tests/analytic/test_nonlinear_models_stage_e.py` | about 14 s |

Observed values (fixtures of section 6; one run on the committed tree):
- E-1: every device equals its model within 6·10⁻¹⁶ (bound 10⁻¹²); ADAA1 3·10⁻¹⁶ against the derived bound
  2.9·10⁻¹⁰; oversampled clip (K = 2000) 3.2·10⁻⁷ against the certified bound 1.05·10⁻³.
- E-2: 8 lines `model_consistent`; largest line error 0.26 of its C-2 bound; identified alias power 2.3249·10⁻⁴
  (model −4.7·10⁻⁸ from it, propagated bound 4.0·10⁻⁷).
- E-3: alias error to intended −30.3 dB (symmetric clip) and −30.8 dB (asymmetric), equal to the reference within
  10⁻⁹ relative. E-7: errors 1.2·10⁻⁷, 2.5·10⁻⁸, 1.7·10⁻⁹ for M = 4, 16, 64.
- E-4: quantisation error to tone −49.2, −72.9, −97.0 dB (mid-tread) and −48.9, −73.4, −97.4 dB (mid-rise); the
  error power is 0.93 to 1.06 times step²/12 (recorded, not a criterion). Closed-form cross-check at 8 bits, folded
  to order 3q: largest difference 2.3·10⁻⁴ (no acceptance; `reference_limited`).
- E-5: predicted alias reduction of ADAA1 −6.742 dB, measured −6.745 dB.
- E-6: for L = 2, 4 and 8 harmonic 5 (25005 Hz, in the transition band of every prototype because the cutoff
  scales with L) is identified, residual alias power 8.87·10⁻⁷ in each case; harmonics 6 and 7 are
  `below_noise_floor` with a detection limit. With this prototype family the residual of the first folded harmonic
  does not improve with L; that is a property of the fixture filters, reported as measured.
- E-9: image power kept apart from alias power in every converter; folded images (3/2) have role `image`.

### Withheld, and why

1. **Identification of clip and quantiser devices at non-coherent fundamentals** (truncated series in `identify`):
   no claim and no acceptance. The omitted harmonics are real lines; the behaviour of the consistency test next to
   unmodelled lines is a statistical question (section 5).
2. **ADAA1 of non-polynomial curves** (clip, tanh): no independent reference exists; the only route would repeat the
   device formula.
3. **The interpolation filter of an oversampled stage** and the intermodulation of its images in the curve.
4. **Spectral-error acceptance for the oversampled clip:** the reference is limited by the certified tail bound.
5. **The closed-form quantiser series as a binding model** (jump class, no summable tail bound).
6. **Preparation-note fixtures not built:** soft clips (tanh, cubic at three drives; the tanh reference is "converged
   with record"), 12-bit and 16-bit quantisers under `identify`, the defect fixtures (missing decimation filter,
   wrong ADAA delay compensation, non-uniform quantiser step) and the noise-only control (Stage C has one). The
   first two defects appear here only as *model* mutations (M5 to M7), which keeps defect and characteristic
   fixtures apart.
7. **Models of unknown devices from a fitted static curve** (preparation question 1): not started.
8. **All statistics** (R15 step 11), and the image aggregate for image-only collisions (`role_summary` counts only
   `model_consistent` image lines).
9. **Bookkeeping in files this task does not own:** `docs/TEST_INVENTORY.md` (nine new cases), the R19 row of the
   implementation plan, and the limitations register are not updated.

### Amendments made during implementation

No criterion or tolerance of section 7 was changed after a result was seen. Differences from the committed text:

1. **E-4 cross-check.** The unaccepted closed-form cross-check is recorded for the 8-bit steps only. For 12 and 16
   bits the series to order 3q costs tens of seconds (LAB-NLA-004 took 29 s on its first run). The accepted
   criterion (all three steps, both rules) is unchanged.
2. **Checks added in the lab cases beyond section 7** (written before their first run): E-5 requires all three
   alias lines to be identified in both captures; E-10 (2) requires at least one undetected residual alias line, so
   that the withheld path is exercised (two were found); E-11 (3) also pins `_theta`.
3. **Ratio tolerances.** E-5 (3) and E-9 (4) say "within the propagated bounds"; the cases use the sum of the two
   relative bounds times 1.01 (margin for the second-order term).
4. **Registration.** A comment line and the import line were appended to `cases_m2_1_ca.py`, in the form of the
   Stage D entry.
5. **First-run failure, recorded.** LAB-NLA-007 failed two checks on its first run because the case code compared
   dictionaries serialised in different key order (the roles were as designed). The case code now sorts; no
   criterion changed. Everything else passed on its first run.
6. **Feasibility probes before the design.** Before committing the design I ran two read-only one-line checks of
   existing code (that `kernels.fir_response` accepts exact rationals, and the two fixture roots). No Stage E code
   existed and no device was measured.

### Questions for the integration authority

1. **Reason text for image lines.** The unchanged `aliasing_entry.identify` lists image lines in `excluded_lines`
   with the reason written for mixed and edge lines. Should the entry point get an image aggregate and reason of its
   own (then `role_summary` moves there)?
2. **Folded images.** A folded image has the role `image` with m ≥ 1 in its contribution. Is a separate role wanted
   for it?
3. **Sample evaluation of static curves.** `sampled_static_model` evaluates the declared curve in the runner. A
   reference function in `reference/nonlinear.py` (M2.5 owner) would be the cleaner home.
4. **Unmodelled lines and the consistency test** (withheld item 1): is this to be added to the R15 step 11
   pre-registration?
5. **`ImageComponent` as a subclass.** The declaration is carried by the component's type so that the unchanged
   entry point passes it through. Is that acceptable, or should the role be an explicit argument of a revision 2?
