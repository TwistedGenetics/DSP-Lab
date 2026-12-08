# M2.5 production increment 1: harmonic lines and static curve (plan; committed before code)

Authority: OWNER-025 (`docs/governance/OWNER_DECISIONS.md`): production implementation of M2.5 with deterministic
validation only. No binding statistical experiment is run and no reserved seed is used. No random number is drawn
anywhere in this increment (no seed root is spent). Interface: `docs/M2_5_PRODUCTION_INTERFACE_SPEC.md` ("the
spec"). Criteria text: `docs/M2_5_PREREGISTRATION.md` ("the pre-registration"), Revisions 2 and 3.

This document was committed before any code of the increment. Section 5 ("Status") is added at the end.

## 1. Scope

| Spec | Function | This increment |
|---|---|---|
| §1 | `harmonic_plan` | implemented |
| §1 | `measure_harmonics` | implemented |
| §1 | `thd` | implemented (A2(a)); the M1 regression A2(b) is deferred |
| §1 | `thd_plus_noise` | **deferred** (its criterion A3 is statistical: χ² noise intervals, validity rate) |
| §3 | `level_sweep`, `memory_tests`, `static_curve`, `compression` | implemented, noise-free criterion A5(a) only; the coverage criterion A5(b) is deferred (binding statistics) |
| §2 | `product_plan`, `measure_products` | only if §1 and §3 are finished and validated; otherwise deferred |
| §4, §5 | character fits, anti-alias properties | out of scope |
| §6 | `coherent_tone_plan`; memoryless fixtures (below) | implemented; `coherent_two_tone_plan` only with §2; `synchronised_faded_sweep` deferred |
| R3-2 | capture threshold rule | implemented as a parameterised function (section 3) |

New files only: `src/dsp_lab/analysis/nonlinear_lines.py`, `src/dsp_lab/analysis/static_curve.py`,
`src/dsp_lab/signals/nonlinear.py` (characteristic fixtures), `src/dsp_lab/signals/nonlinear_defects.py` (defect
fixtures), `tests/analytic/test_m2_5_production_increment_1.py`. No existing file is changed.

## 2. Rules the code follows

- **Imports.** The production modules import NumPy, SciPy, the standard library, `dsp_lab.config`, `dsp_lab.errors`,
  `dsp_lab.analysis.folding` and `dsp_lab.analysis.lines` only; never `dsp_lab.reference`, `dsp_lab.runner` or
  `dsp_lab.signals` (checked by a test of the same form as `test_reference_independence.py`).
- **Shared primitives.** Folds and collisions come from `folding.fold` / `folding.lines` /
  `folding.harmonic_collisions`; every line comes from one call of `lines.measure` (revision 1). No parallel
  implementation.
- **Conventions.** y = Re{c e^{j2πft}}, cosine phase, peak amplitude, frame origin n = 0 (C3); DC and Nyquist lines
  real and signed (C16); a conjugating fold is conjugated back and the off-diagonal covariance sign flipped;
  ψ_k = wrap(arg c_k − k arg c₁) to (−π, π] (C17). C21 (end time (ns − ½)/fs of a sampled truncation) concerns sweep
  models only; nothing in this increment uses a truncation model, and the start-time extension (−½/fs) is **not**
  adopted or assumed anywhere.
- **Units in field names.** `*_hz`, `*_rad`, `*_db`; amplitudes are peak values in output units (stated in each
  record's `units` field); ratios are dimensionless.
- **Statuses (spec 0.2).** Per order: `ok`, `collision_unresolved`, `below_noise_floor`,
  `not_separately_resolvable`. Phase: `ok`, `phase_not_meaningful`, `phase_undefined_no_fundamental`. Quantities not
  computed: `withheld`, always with a `reason` and with the field present (value `null`), never absent.
- **Heritage policy.** Every value is a measurement. No record contains a verdict, the word "defect", or a
  recommendation. A collided line is `collision_unresolved` with its contributors and no attribution; no line is
  ever labelled as aliasing by these modules (the plan states where each requested order folds; it classifies
  nothing that was measured). A large THD, a staircase or a clip is reported in full.
- **Error codes not in `errors.py`** (protected file): `NONLINEAR_PLAN_INFEASIBLE`, `LEVEL_SWEEP_INSUFFICIENT`,
  defined as string constants in the modules, for registration by the integration authority.
- **Settings.** The N8 keys do not exist in any configuration, and configurations are not changed here. Each such
  setting is a keyword argument; when it is `None` the module reads `method_defaults.nonlinear.<key>` or
  `measurement_validity.nonlinear.<key>` from the active configuration if present, and otherwise uses a value that is
  cited or labelled **provisional** in the module (`PROVISIONAL_SETTINGS`) and echoed in the record with its source.
  `lines.measure` needs the `lines` keys, so a configuration that has them (candidate 8.0.0) must be active.

## 3. Capture threshold rule (R3-2 is a proposal)

`nonlinear_lines.claim_threshold(bias_floor, sigma, lines, *, rule="floor_plus_margin", margin_db=None,
alpha_capture=None)` returns the amplitude above which a line may be claimed.

- Default `rule="floor_plus_margin"`: the **currently registered** rule of plan N5.3, floor × 10^(margin_db/20) with
  margin_db = 6 (N8 `leakage_margin_db`).
- Option `rule="additive_union"`: the rule **proposed** in R3-2, B + s·√(2 ln(M/α_capture)); it is never selected
  silently. The record names the rule and its status ("registered" or "proposed (R3-2), not adopted").
- The function is a pure formula. `measure_harmonics` does not use it for detection: detection stays the
  unknown-phase F statistic of `lines.py` with its union bound.

## 4. Acceptance checks (all deterministic)

Notation of the pre-registration §1: a line passes iff |ĉ − c| ≤ ε_rel|c| + ε_abs; ε_rel = 1e-9 (A1 item 3: rounding
of a coherent rectangular solution is ≲ 1e-14|c₁|, margin > 10⁴; every formula error is ≥ 1e-3); the phase tolerance
is δψ_k = 2(ε_rel + ε_abs/|c_k|) + 2k(ε_rel + ε_abs/|c₁|). Plans: P1 = (2¹⁴, 37), P3 = (2¹⁴, 1001), fs = 48 kHz
(R2-2(m)); P2 = (2¹⁶, 101) is used once (run time). Drive phases φ ∈ {0, 1.3} rad.

| Function | Compared with | Tolerance and source |
|---|---|---|
| `harmonic_plan` | `reference.folding.zone_fold` (observed frequency, conjugation) per order; collision groups against a brute-force grouping of the reference folds; coherence against f₀N/fs computed in the test | exact equality (rational arithmetic) |
| `measure_harmonics`, polynomials (F-NL-01: P-c3, P-a3, P-q5, P-a5; A ∈ {0.1, 0.3, 0.6, 0.9}; F-NL-02 T₃, T₅ at A = 1, ½) | `reference.nonlinear.chebyshev_cosine_coefficients` + `complex_amplitudes` (exact) | ε_rel = 1e-9, ε_abs = 1e-13·scale, scale = \|c₁\| or max\|c_k\| if c₁ = 0 (A1 item 3; R2-2(b)); ψ_k within δψ_k where \|c_k\| ≥ 1e-4\|c₁\| |
| `measure_harmonics`, hard clip (F-NL-03: symmetric 0.9, 0.5, 0.1; asymmetric (0.6, 0.9); one-sided 0.3; K = 41; P1 and the folding plan P3) | (i) implementation level: the direct-sum sampled DFT `reference.folding.dft_line` of the same samples, unfolded by `zone_fold`; (ii) model level: `clip_cosine_coefficients` (closed form) | (i) ε_rel = 1e-9, ε_abs = 1e-13\|c₁\| (R2-2(n)(2)); (ii) ε_abs = 1e-13\|c₁\| + 4α_k with α_k = `kink_trapezoid_error_bound(V, N, k)` (A1 item 3), on P1 where no order folds |
| `measure_harmonics`, quantisers (H-NL-01-like: 8-bit mid-tread and mid-rise, K = 25) | sample-level rule check first (R3-1, decided): every output sample equals the declared rule evaluated in exact rational arithmetic, and the other rule fails on the same samples; every input sample ≥ 1e-9 from a threshold (R2-2(n)); then lines against `dft_line`; closed form `staircase_cosine_coefficients` within the Koksma bound | lines: ε_rel = 1e-9, ε_abs = 1e-13\|c₁\|; model level: 4α_k, α_k = `bounded_variation_trapezoid_error_bound` |
| `measure_harmonics`, fold handling | P3 and a constructed plan with collisions and a Nyquist order: conjugated orders equal the reference; a collided line has `complex_amplitude` null, status `collision_unresolved`, contributors listed, 0 attributions | exact structure; values as above |
| `thd` | `reference.nonlinear.harmonic_thd` of the exact coefficients | relative 1e-9 (A2 item 3(a)); `withheld` on a collision; `full_order_thd.status == "estimate"` (M-A2c) |
| `level_sweep` | per-level lines as above; excluded levels keep their error code | as A1 |
| `memory_tests` | both sides: memoryless fixtures → `memory_not_detected`; a Hammerstein fixture built in the test (polynomial, then a one-pole filter applied exactly in the frequency domain) → `memory_detected`; no truncation bound declared → `memory_not_tested` | status equality (A5 item 6, M-A5d) |
| `static_curve` | g itself on \|x\| ≤ 0.95A: P-c3 (T_K = 0), clip c = 0.5 at K = 41 (T_K = Σ_{k>K} V/(πk²), certified by `coefficient_decay_bound`) | max\|ĝ − g\| ≤ T_K + 1e-9 max\|g\| (A5 item 3(a)); withheld with reason when memory is detected or not tested |
| `compression` | G(A) from the reference b₁(A)/A at the 21 levels −60…0 dBFS in 3 dB steps; the 1 dB point from an independent Fritsch–Carlson interpolation written in the test, applied to the reference G | G: A1 tolerance; 1 dB point: relative 1e-9 (A5 item 3(a)); `not_reached` for a linear gain; `level_dependence_non_monotonic` for an expanding curve |
| `claim_threshold` | the two formulas evaluated in the test; 4.60 for M = 40, α = 1e-3 (R3-2) | 1e-12 relative; 4.60 to the 3 digits quoted |
| signals fixtures | `reference.nonlinear` closed forms through the lines above; `SPEC` entries complete; characteristic and defect tables disjoint | — |
| error paths | every code of spec §1/§3 that the implemented functions can raise | code equality |

**Mutations (at least 8, of the production code, by source patching in the test):** M-A1a (|X|/N scaling for
k ≥ 1), M-A1b (DC doubled), M-A1c (sine phase), M-A1d (factor k dropped in ψ_k), M-A1e (no folding), M-A1f
(conjugation omitted), M-A2b (DC counted in THD), M-A2c (estimate status dropped), M-A5b (sine-phase b̂_k), M-A5d
(curve not withheld), collision attributed. Each must fail the named check above.

**Not claimed.** Interval coverage, detection probabilities, false-claim rates and the validity of any uncertainty
field: these are statistical (A3, A5(b), A8) and are not evaluated in this increment. The uncertainty fields are
computed by the delta method from the `lines.py` covariance and are reported as such.

## 5. Status (added after implementation; sections 1 to 4 are unchanged)

Commits on `work/m2.5-production`: plan `81e118a` (before code); signals `0b8f5e9`; `nonlinear_lines.py`
`7635bac`; `static_curve.py` `5ac3caf`; tests `b9bed10`. Environment: CPython 3.13, NumPy 2.5.3, SciPy 1.18.1,
configuration 8.0.0 active in the tests (it holds the `lines` keys). Command:
`PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 /tmp/venvt/bin/python -m pytest
tests/analytic/test_m2_5_production_increment_1.py -q`.

### 5.1 What passed

37 tests, about 14 s, all deterministic (no random number, no seed root).

| Check | Result |
|---|---|
| `harmonic_plan` against `reference.folding.zone_fold` / `edge_kind` and brute-force groups (5 plans, including P3 and two colliding plans) | exact equality |
| A1 polynomials: 4 polynomials × 4 levels × 2 phases on P1 (160 lines), P-a5 on P2, orders above the degree | all lines and phases within tolerance; largest observed line error about 1.4 × 10⁻¹⁶ |
| A1 phase-threshold boundary (1.01 × 10⁻⁴ and 0.99 × 10⁻⁴ of \|c₁\|) | `ok` / `phase_not_meaningful` |
| A1 fixture without a fundamental (T₃, T₅ at A = 1; R2-2(b)) | `NO_FUNDAMENTAL` by default; with `require_fundamental=False` the lines pass and every phase is `phase_undefined_no_fundamental` |
| A1 hard clip: 5 clips × P1, P3 × 2 phases at K = 41 against the direct-sum DFT; closed form + 4α_k on P1 | pass; largest deviation from the direct sum about 4 × 10⁻¹⁷; P3 exercises 17 conjugated orders per capture |
| Collisions, Nyquist and DC (constructed plan fs/8, N = 64) | `collision_unresolved`, contributors listed, 0 attributions, values `null`; Nyquist order `not_identifiable`; THD withheld with the orders |
| R3-1 quantiser sample-level rule (8-bit mid-tread and mid-rise, P1 and P3) | every sample equals its declared rule in exact rational arithmetic; the other rule matches no sample; thresholds ≥ 1e-9 away |
| A1 quantiser lines against the direct-sum DFT; staircase closed form within the Koksma bound | pass |
| A2(a) THD against `harmonic_thd` (4 polynomials, 2 levels, every K) | pass |
| THD uncertainty against a finite-difference delta method | relative 1e-5 |
| `claim_threshold` | default = registered rule; additive rule only on request; factor 4.60 for M = 40 |
| A5(a) static curve: P-c3 (T_K = 0) and clip c = 0.5 at K = 41 (T_K = 0.031) over 21 levels | P-c3 error ≤ 1e-9 max\|g\|; clip error 5.2 × 10⁻³ ≤ T_K |
| Memory tests: memoryless, Hammerstein (phase test fires), linear-phase post-filter (phase test blind, level test fires), no bound declared, linear gain | statuses as planned; withheld curves keep every field with `null` |
| Compression: gains, DC shift (P-a3: 0.05A²), 1 dB point against an independent Fritsch–Carlson + bisection | point within 1e-8 dB; `not_reached`; `level_dependence_non_monotonic` |
| Error paths | every code listed in section 2 |
| Mutations: 10 of `nonlinear_lines.py` (M-A1b, c, d, e, f; collision attributed; M-A2a, b, c; phase threshold ignored) and 7 of `static_curve.py` (M-A5b, M-A5d, phase test disabled, gain reference, interpolant slopes, Chebyshev argument, truncation claimed) | all 17 rejected by the named check; each check first passes on the unmutated module |

Also run and passing: `tests/analytic/test_reference_independence.py`, `test_reference_nonlinear.py`,
`test_reference_nonlinear_round3.py`, `test_m2_5_round4_facts.py`.

### 5.2 Deferred

- `thd_plus_noise` (A3), A2(b) (M1 regression of THD), A5(b) (interval coverage), `imd.py` (§2, A4),
  `coherent_two_tone_plan`, `synchronised_faded_sweep`, §4, §5, lab cases, configuration keys, gate conditions.
- Not run from the planned grid: F-NL-04 (tanh), H-NL-03 (quantiser after clipping), the full P2 grid (one P2
  capture only, for run time), the tanh static curve, M-A1a (the |X|/N scaling lives in `lines.py`, which this
  increment does not own) and M-A5a (no slope model is implemented, so there is nothing to mutate).
- No uncertainty, interval, p-value or detection rate is validated. They are computed and labelled as unvalidated.

### 5.3 Deviations from the spec and from section 4, with reasons

1. **Additional keyword arguments** (spec signatures otherwise unchanged): `measure_harmonics(...,
   require_coherent=True, require_fundamental=True)`; `level_sweep(..., full_scale=1.0, min_level_steps=None,
   weighting=None, phase_threshold=None)`; `memory_tests(..., truncation_bound=None, alias_floor_rad=0.0,
   phase_alpha=None, level_alpha=None, x_fraction=0.95, points=65)`; `static_curve(..., level=None)`;
   `compression(..., compression_db=1.0)`. Reason: the N8 configuration keys do not exist, R2-2(b) needs a capture
   without a fundamental, and the level test needs a bound the analyser cannot produce.
2. **Weighting.** `weighting=None` means rectangular for a coherent plan (spec §1: the exact DFT-bin solution) and
   the configured weighting (Hann in 8.0.0) otherwise.
3. **`peak_amplitude_bounds` of a collided order is `null` with status `withheld`.** The folding bounds need the
   contributors' magnitudes, which one line does not give. The measured coherent sum is reported as
   `observed_line`.
4. **An order observed exactly at Nyquist** has status `not_identifiable` (the sampled line holds only Re c_k); the
   spec lists four per-order statuses and does not cover this case.
5. **Numerical floor.** An order (and the fundamental) also counts as not detected when its amplitude is at or
   below `a_priori_relative_accuracy · ‖θ‖` of the `lines.py` record. In a noise-free capture the residual variance
   is at rounding level, so the F statistic alone would "detect" rounding noise.
6. **Memory tests.** Overall `memory_not_detected` needs both tests to have run. The level test runs only with a
   declared `truncation_bound`; without it the overall status is `memory_not_tested` and the curve is withheld. A
   linear device has no harmonic phase, so its phase test is `memory_not_tested`. Neither test compares two drive
   frequencies (plan N5.6 test 2), so a Wiener-type input filter is outside what these tests can show; the record
   says so. The alphas default to `lines.false_alarm_probability` (provisional) with Bonferroni correction.
7. **Polarity.** With the output only, b̂₁ = |ĉ₁| > 0: a device with negative fundamental gain is reported as
   g(−x). Every curve record states this.
8. **Compression.** The interval of the 1 dB point is `withheld` (A5(b) not run). **Correction of section 4:**
   section 4 said an expanding curve gives `level_dependence_non_monotonic`; a purely expanding curve is monotone
   and is reported `not_reached`. The non-monotonic status is tested with a curve that expands and then compresses.
   This was corrected before any test was run.
9. **Clip gain reference.** For the clip, the per-level gain and the 1 dB point are compared with the direct-sum
   DFT of the same samples (R2-2(n)(2)), with the closed form checked within α₁. Section 4 named the closed form
   alone; at 1e-9 that comparison fails by the certified aliasing of the sampled clip (3.6 × 10⁻⁹ relative
   observed). Found on the first run.
10. **THD tolerance.** Where the reference THD is 0 (P-c3 at K = 2), a relative tolerance is empty; the check adds
    the A1 line floor 1e-13·√(K − 1). Found on the first run.

### 5.4 Test corrections made after the first run (honest record)

Four assertions of the first test run failed because the test was wrong, not the production code; no production
line was changed in response. (a) An invented sanity bound "quantiser THD > 1e-3" (actual 1.9 × 10⁻⁴ at K = 25)
was replaced by equality with the THD of the direct-sum lines. (b) and (c) are items 9 and 10 above. (d) An
invented bound of 0.05 dB on the interpolation error of the 1 dB point was removed: the measured error against the
exact root of 1 − 0.15A² is **0.184 dB** (−1.581 dB interpolated, −1.397 dB exact), because the crossing lies in
the last 3 dB step, where the Fritsch–Carlson end slope is the secant. The pre-registration reports this error
apart and sets no tolerance on it. One mutant ("+2·target") crashed the root finder instead of failing a check
and was replaced by a mutant of the interpolant slopes. One error-path case was replaced (5.5, item 3).

### 5.5 Questions for the integration authority

1. **Error codes to register:** `NONLINEAR_PLAN_INFEASIBLE` (`nonlinear_lines.py`, `signals/nonlinear.py`) and
   `LEVEL_SWEEP_INSUFFICIENT` (`static_curve.py`), defined as module string constants. No test enumerates codes.
2. **Configuration keys** (candidate after 8.0.0): `method_defaults.nonlinear.phase_threshold`;
   `measurement_validity.nonlinear.{leakage_margin_db, alpha_capture, min_level_steps,
   memory_phase_false_alarm_probability, memory_level_false_alarm_probability}`. The modules already read them
   when present. `min_level_steps = 3` is provisional.
3. **`lines.py` behaviour:** a capture with no content at any requested line (for example the wrong f₀) raises
   `ILL_CONDITIONED` from the refinement check of `lines.measure` (θ at rounding level), not `NO_FUNDAMENTAL`. It
   is propagated unchanged. Should `measure_harmonics` translate it?
4. Is `not_identifiable` accepted for an order at Nyquist, and `withheld` for the collision bounds (items 3, 4)?
5. Should `LevelCapture` carry the stimulus phase, so that the polarity of g is observable (item 7)?
6. The 3 dB level grid gives a 0.18 dB interpolation error of the 1 dB point when it falls in the last step. Is a
   finer grid near the top of the sweep wanted in the stimulus plan?
7. R3-2 stays a proposal: `claim_threshold` defaults to the registered rule. Nothing calls it yet.
