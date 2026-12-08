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
