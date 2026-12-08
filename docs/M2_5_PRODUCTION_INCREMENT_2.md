# M2.5 production increment 2: intermodulation products and THD+N (plan; committed before code)

Authority: OWNER-025 and OWNER-026 (`docs/governance/OWNER_DECISIONS.md`): production implementation of M2.5 with
deterministic validation only. No binding statistical experiment is run, no reserved seed is used, and **no random
number is drawn anywhere in this increment** (no seed root is spent; the "noise" of the THD+N fixtures is a
deterministic multisine of exactly known power, section 3.2). Interface: `docs/M2_5_PRODUCTION_INTERFACE_SPEC.md`
("the spec"). Criteria text: `docs/M2_5_PREREGISTRATION.md` ("the pre-registration"), Revisions 2 and 3. It
continues `docs/M2_5_PRODUCTION_INCREMENT_1.md`, whose rules (section 2 there: imports, shared primitives,
conventions, statuses, Heritage policy, settings) apply unchanged.

This document was committed before any code of the increment. Section 6 ("Status") is added at the end.

## 1. Scope, in priority order

| Priority | Spec | Function | This increment |
|---|---|---|---|
| (a) | §2 | `imd.product_plan`, `imd.measure_products` | implemented (criterion A4(a), noise-free) |
| (a) | §6 | `signals.nonlinear.coherent_two_tone_plan`, `coherent_two_tone` | implemented |
| (b) | §1 | `nonlinear_lines.thd_plus_noise` | implemented for coherent plans; deterministic checks only. A3 (coverage, bias, null-validity rates) stays deferred: it is statistical |
| (b) | A2(b) | M2.5 `thd` against M1 `distortion.harmonic-ls` revision 1 | test only (no production change; `distortion.py` is not edited) |
| (c) | §6, §4 fixtures | `signals.nonlinear.tanh_saturation` (F-NL-04), `clipped_quantiser` (H-NL-03) with A1 line checks | **only if (a) and (b) are finished and validated** |
| (c) | A5(b) | interval coverage of G and of the 1 dB point | **not started**: A5(b) is a coverage criterion (binding statistics, reserved A5 roots). No deterministic part of it is claimed |
| — | §2 | named IMD aggregates (SMPTE, CCIF/DFD, …) | **not implemented**: the spec defines none ("no standard conformance is claimed; texts not read"). The record carries the field `named_aggregates` with status `withheld` and that reason, so the omission is visible, never silent |

New files: `src/dsp_lab/analysis/imd.py`, `tests/analytic/test_m2_5_production_increment_2.py`. Changed files
(additions only; every increment-1 signature, default and result is kept, and its test file must pass unchanged):
`src/dsp_lab/analysis/nonlinear_lines.py` (adds `thd_plus_noise`, `ThdnMeasurement`),
`src/dsp_lab/signals/nonlinear.py` (adds the two-tone plan and fixture; under (c) the tanh and clipped-quantiser
fixtures). Not touched: `errors.py`, configurations, `runner/`, `cli.py`, `lines.py`, `folding.py`, `distortion.py`,
`static_curve.py` (unless (c) reaches it, which is not planned), every protected file.

Import boundary: `imd.py` imports NumPy, the standard library, `dsp_lab.errors`, `dsp_lab.analysis.folding`,
`dsp_lab.analysis.lines` and `dsp_lab.analysis.nonlinear_lines` (shared helpers and statuses) only. Never
`dsp_lab.reference`, `dsp_lab.signals`, `dsp_lab.runner`. The new error code stays the existing module constant
`NONLINEAR_PLAN_INFEASIBLE`. The capture threshold rule is not touched (default = registered rule).

## 2. `analysis/imd.py` (spec §2)

`METHOD_ID = "nonlinear.imd-products"`, `METHOD_REVISION = 1`.

- **Products.** Every (m₁, m₂) with |m₁| + |m₂| ≤ `max_order`, one representative per conjugate pair: frequency
  m₁f₁ + m₂f₂ > 0, or at 0 Hz the label with m₁ > 0 (or m₁ = 0, m₂ > 0); plus (0, 0) (DC). This is the convention of
  `reference.nonlinear.two_tone_products`, so (m₁, m₂) compare one to one. For Q = 5 there are 31 products.
  `order` = |m₁| + |m₂|. `label` is text such as `2f1-f2`, `f2-f1`, `3f2`, `dc` (the positive term first).
- **Plan.** `product_plan(f1, f2, fs, n, max_order, *, require_coherent=True)`: exact rationals only. Each product is
  folded by `folding.lines` (one `folding.Component` per product); the plan records `frequency_hz` (unfolded),
  `observed_hz`, `kind`, `conjugated`, the folding multiple and `collision_group`. `collisions` lists the groups of
  (m₁, m₂) that are observed at one frequency. A plan states where each requested product is observed; it is not a
  classification of measured content.
- **Refusals.** `BAD_ARGUMENT`: a float or non-rational frequency, f ≤ 0, f₁ = f₂, `max_order` < 2, n < 1.
  `NONLINEAR_PLAN_INFEASIBLE`: (1, 0) or (0, 1) is in a collision group or is not observed as an interior line; or
  f₁n/fs or f₂n/fs is not an integer while `require_coherent`.
- **Measurement.** `measure_products(x, fs, f1, f2, max_order, *, noise=None, weighting=None, phase_threshold=None,
  require_coherent=True)`: one `lines.measure` call with one request per observed frequency; rectangular weighting
  by default for a coherent plan (the exact DFT-bin solution), otherwise the configured weighting. Each product is
  reported for its **unfolded** (m₁, m₂): a conjugating fold is conjugated back. Per product: the fields of spec §2;
  DC real and signed; a product observed at Nyquist `not_identifiable` (as increment 1, deviation 4); a collided
  product `collision_unresolved` with `contributors` = [[m₁, m₂], …], `attributed_products` = [], the measured
  coherent sum as `observed_line`, `complex_amplitude` null, and the folding bounds `withheld` with the reason (as
  increment 1, deviation 3). `NO_FUNDAMENTAL` if either tone is not detected (statistic of `lines.py`, and
  amplitude above the numerical floor of increment 1, deviation 5).
- **Relative phase (C17, spec §0).** ψ = wrap(arg c − m₁ arg c(f₁) − m₂ arg c(f₂)) to (−π, π]; `ok` only if the
  product and both tones are interior, resolved and not collided and |c| ≥ `phase_threshold` · max(|c(f₁)|,
  |c(f₂)|) (the spec says "|c₁|"; with two tones the larger one is used and the record says so); otherwise `null`
  with `phase_not_meaningful`. Its uncertainty is the delta method over the three lines.
- **What is never done.** No product is labelled as aliasing or as a fault; a line that is not a requested product
  is not looked at and not classified; nothing is attributed inside a collision; no aggregate is formed.

## 3. `nonlinear_lines.thd_plus_noise` (spec §1, plan N5.3)

`thd_plus_noise(x, fs, f0, band_hz, max_order, *, noise=None)` → `ThdnMeasurement`. Coherent plans only
(`NONLINEAR_PLAN_INFEASIBLE` otherwise: the inter-harmonic bins of a non-coherent record hold leakage; that case is
deferred). Definitions, with N samples, X_b the DFT of x divided by N, and bin frequency b·fs/N as an exact rational:

- **Bin power** (mean square, output units²): P_b = 2|X_b|² for an interior bin, |X_b|² at DC and Nyquist. The
  sum over all bins is the mean square of the record (Parseval). Bin weight w_b = 2 (interior) or 1 (Nyquist): the
  number of real degrees of freedom of white noise in the bin, so that E P_b = w_b σ²/N.
- **Band.** `band_hz` = (lo, hi), exact rationals, 0 ≤ lo < hi ≤ fs/2, edges inclusive (bin b is in the band iff
  lo ≤ b·fs/N ≤ hi, decided exactly). `BAD_ARGUMENT` unless lo ≤ f₀ and `max_order`·f₀ ≤ hi (every requested order
  lies in the band unfolded; so no requested order folds or collides).
- **Counted bins** C: the band bins except DC and the fundamental (M1 definition: DC and the fundamental are not
  distortion or noise). `p_band` = Σ_{b∈C} P_b. `harmonic bins` H: the bins of orders 2…K. `noise bins`: C \ H.
- **Noise level.** `noise_source = "inter_harmonic_bins"` (default): σ̂² = N Σ_{noise bins} P_b / ν with
  `noise_dof` ν = Σ_{noise bins} w_b (2 per interior bin, plan N5.3). `noise_source = "reference"` (a noise-only
  capture of N_r samples is given): σ̂² = N_r Σ P_b / ν over the reference's own band bins except DC, ν their weight
  sum. `p_noise_band` = σ̂² W_C / N with W_C = Σ_{b∈C} w_b. `noise_model: "white"`.
- **Harmonic power.** `p_harmonic` = `p_band` − `p_noise_band`. Identity used by the checks: with the
  inter-harmonic source, p_harmonic = S_H − (W_H/ν) S_noise (S = power sum, W = weight sum of the set).
- **Validity** (N5.3: "valid only when the noise-subtracted power exceeds its upper confidence bound"). Tested
  window T: H for the inter-harmonic source (independent of the noise bins), C for the reference source. Under
  white Gaussian noise and no harmonic power, (S_T/W_T)/(σ̂²/N) follows F(W_T, ν) exactly. `valid` iff
  p_harmonic > `noise_excess_upper_bound` = (σ̂² W_T/N)(F₀.₉₅(W_T, ν) − 1), the one-sided 95 % upper bound of what
  noise alone leaves after subtraction. `status` = `ok` if valid, else `below_noise_floor`, and then
  `p_harmonic_upper_bound` = max(p_harmonic, 0) + `noise_excess_upper_bound` is reported (**provisional**
  formula). With ν = 0 the noise level and everything derived from it are `withheld` with the reason.
- **Interval.** `p_harmonic_interval` at the configured `lines.ci_level`: p_harmonic ± z·SE with
  SE² = (σ̂²/N)² (2W_T + 4λ̂ + 2W_T²/ν), λ̂ = max(p_harmonic, 0)·N/σ̂² (moments of the non-central χ² of the window
  sum plus the χ²_ν of the noise estimate). **Deviation from the spec's method string**, declared here before any
  code: an interval from the χ² of the noise sum alone ignores the fluctuation of the tested window itself, which
  dominates when W_T ≪ ν. The record names the method and states "coverage not validated (A3 deferred)".
- **Ratio.** `thdn_ratio` = √(p_band)/(|c₁|/√2) (M1 definition `thdn_ratio_deterministic`: harmonics 2…K **and**
  the noise in the band, not noise-subtracted), `thdn_ratio_db`; |c₁| from `measure_harmonics` (same call, orders
  0…K), which also gives `NO_FUNDAMENTAL` and the propagated codes. Also reported: `p_harmonic_lines` =
  Σ_{k=2..K}|ĉ_k|²/2 from the lines, for comparison (identified power is reported apart from the band residual,
  C7).
- A large THD+N is a measured property. No field is a verdict.

### 3.2 Deterministic "noise" of known power (fixture, in the test file)

A multisine with one component of peak amplitude a on every bin of a stated set, phases 2π·((b² mod N)/N)
(quadratic, no random number). Its power in a band is (number of its bins in the band)·a²/2 exactly. Two layouts:
(i) on every counted bin except the harmonic bins: then S_H is the harmonic power alone; (ii) on every counted bin,
with the component on each harmonic bin set in quadrature to that harmonic (phase arg c_k + π/2), so that powers
add exactly. It is not Gaussian and no statistical statement is drawn from it: it checks the arithmetic of the
power bookkeeping.

## 4. Acceptance checks (all deterministic; written before the code)

Notation of the pre-registration §1: a line passes iff |ĉ − c| ≤ ε_rel|c| + ε_abs. ε_rel = 1e-9 (A1 item 3:
rounding of a coherent rectangular solution is ≲ 1e-14|c₁|; every formula error is ≥ 1e-3).

| Function | Compared with | Tolerance and source |
|---|---|---|
| `product_plan` | the label set and frequencies of `reference.nonlinear.two_tone_products(..., include_zero=True)` on a full polynomial; observed frequency, conjugation and kind from `reference.folding.zone_fold` / `edge_kind`; collision groups against a brute-force grouping of the reference folds. Layouts of F-NL-05: bins (263, 331) at N = 4096, 48 kHz; the SMPTE-frequency layout (bins 5 and 597 at N = 4096, 48 kHz: 58.59 Hz and 6996.1 Hz, the nearest coherent bins to 60 Hz and 7 kHz); 19 + 20 kHz at 192 kHz (N = 3840); 19 + 20 kHz at 48 kHz (N = 960). Expected from R2-2(c): the first two collision-free at Q = 5; at 192 kHz (3, 2) with (5, 0); at 48 kHz 11 colliding lines | exact equality (rational arithmetic). If the R2-2(c) counts are not reproduced the test fails and the difference is reported, not adjusted |
| `measure_products`, collision-free products (P-c3, P-q5, P-a5 on the first two layouts; A₁ = A₂ = 0.4, φ₁ = 0.4, φ₂ = 1.1 rad, R2-2(k); SMPTE layout: A₂ = A₁·10^(−12/20)) | (i) an **independent exact expansion written in the test**: g(x) evaluated on the Laurent polynomial x = (A₁/2)(z₁ + z₁⁻¹) + (A₂/2)(z₂ + z₂⁻¹) with `Fraction` coefficients by Horner multiplication, giving E(m₁, m₂) and c = 2E e^{j(m₁φ₁+m₂φ₂)}; (ii) `two_tone_products` (multinomial enumeration). (i) and (ii) must agree exactly as rationals | ε_rel = 1e-9, ε_abs = 1e-13·\|c(f₁)\| (A4 item 3(a)); every product found with its (m₁, m₂) and order; ψ against m-independent truth (ψ = 0 or π for a real E) within δψ = 2(ε_rel + ε_abs/\|c\|)(1 + \|m₁\| + \|m₂\|) where \|c\| ≥ 1e-4·max tone |
| `measure_products`, folding and colliding layouts (P-a5 at 192 kHz and at 48 kHz, Q = 5) | products not in a collision: the exact amplitudes above (conjugated products included: M-A4c needs Im c ≠ 0); products in a collision: `collision_unresolved`, `complex_amplitude` null, contributors = the brute-force group, `attributed_products` = []; the `observed_line` amplitude against the coherent sum of the exact contributions folded by `reference.folding` (C16: Re at DC/Nyquist) | values as above; structure exact; 100 % of colliding lines reported, 0 attributions (A4 item 3(a)) |
| `measure_products`, implementation level | every non-collided product against the direct-sum DFT `reference.folding.dft_line` of the same samples (unfolded by `zone_fold`) | ε_rel = 1e-9, ε_abs = 1e-13\|c(f₁)\| (R2-2(n)(2)) |
| `measure_products`, a product below the floor | a polynomial of degree 3 measured to Q = 5: the order-4 and order-5 products are exactly 0 | status `below_noise_floor`, phase `phase_not_meaningful`; the value stays reported |
| M-A4b sensitivity (reference side) | c(f₁) with and without the cross-compression term differ by far more than the tolerance (P-c3: \|Δ\| = (3/2)·0.2·A₁A₂² against 1e-9\|c\|) | the check would reject it (margin stated in the test) |
| `coherent_two_tone_plan`, `coherent_two_tone` | frequencies c·fs/N exactly; refusal iff the integer-bin fold in the fixture (independent of `folding.py`) finds a tone in a collision, compared with `product_plan` on the same layouts; samples against `reference.folding.sampled` | exact; samples within 4 ulp of the peak sum |
| `thd_plus_noise`, noise-free (P-a3, P-a5 on P1 = (2¹⁴, 37), fs = 48 kHz) | `reference.nonlinear.harmonic_thdn(b, K, 0)` with b the exact Chebyshev coefficients; `p_harmonic` and `p_harmonic_lines` against Σ_{k=2..K} b_k²/2 | relative 1e-9 + the A1 floor (1e-13)²·(K − 1) on powers (A2 item 3(a)); `valid` true, status `ok` |
| `thd_plus_noise`, known added power (section 3.2; a ∈ {1e-3, 1e-5} of the drive; layouts (i) and (ii); band (20 Hz, 20 kHz) and the full band (0, fs/2)) | `p_band` = P_h + n_C a²/2; `noise_dof` = 2·(number of interior noise bins) (+1 with Nyquist), counted in the test from exact rational bin frequencies; `p_noise_band` and `p_harmonic` from the identity of section 3 evaluated with the known powers (layout (ii): p_harmonic = P_h exactly; layout (i): P_h − (W_H/2)·a²/2); `thdn_ratio` against `harmonic_thdn(b, K, n_C a²/2)` | relative 1e-9 on each power and on the ratio (sums of ≤ 2¹³ exactly representable bin powers: rounding ≲ 1e-12) |
| `thd_plus_noise`, reference source | the multisine alone as the noise capture (same and a different length): σ̂² and ν from the known powers | relative 1e-9; `noise_source == "reference"` |
| `thd_plus_noise`, validity on both sides | a third harmonic of power just above and just below the bound, the bound computed in the test from `scipy.stats.f` | `valid` true / false; `below_noise_floor` and `p_harmonic_upper_bound` present on the low side; the interval formula of section 3 evaluated in the test, relative 1e-9 |
| A2(b) | `distortion.measure_distortion(y, 48000.0, f0_hint=f₀, max_harmonic=K, band=(20, 20000))` on the F-NL-01 polynomials (A ∈ {0.1, 0.9}, P1) against `NL.thd(m, K)` | the M1 tolerance \|Δ\| ≤ `thd_floor_ratio` + `thd_relative`·THD (configuration `analyzer_tolerances`, as `runner/cases.py`): 1e-9 + 1e-9·THD |
| error paths | every code of sections 2 and 3 on both sides of its boundary where one exists | code equality |
| records | JSON-serialisable; `content` = "measurement only: no acceptance verdict"; no "defect", "fail", "pass", "alias" in any record; `named_aggregates` present with status `withheld` | structure |
| import boundary | AST of `imd.py`, `nonlinear_lines.py` | no `dsp_lab.reference`, `.signals`, `.runner` |
| (c) only if reached | `tanh_saturation` (dA ∈ {0.5, 2, 8}; biased d = 2, bias 0.3) and `clipped_quantiser` (12-bit, clip 0.5): lines against `dft_line`; tanh also against `tanh_saturation_coefficients` on the lines that are not `reference_limited` (R2-2(n)); the quantiser's sample-level rule in exact rationals (R3-1) | ε_rel = 1e-9, ε_abs = 1e-13\|c₁\| (+ the record's ε_ref for tanh) |

**Mutations (at least 8, of the production code, by source patching in the test; each check first passes on the
unmutated module):** `imd.py`: M-A4c conjugation omitted for a folded product; M-A4e a collision attributed;
product taken by index instead of at its fold; representative convention broken (negative-frequency partner
kept); order = max(|m₁|, |m₂|); the m₂ term dropped from ψ; the tone-collision refusal removed; the coherence
refusal removed; DC doubled (the one-sided factor, M-A4a/M-A1b); phase threshold ignored. `thd_plus_noise`: M-A3c
noise not subtracted; M-A3b one degree of freedom per bin; the fundamental counted in the band; DC counted in the
band; M-A2a |c₁|² in place of |c₁|²/2; harmonic bins counted as noise bins; an exclusive band edge.

M-A4a (factor 2 inside the line estimate) and M-A1a live in `lines.py`, which this increment does not own; M-A4d
(power summation of coincident lines) has no production counterpart, because the module predicts no sum: it
reports the measured line and withholds the attribution. M-A4f (signed-normal threshold) is assigned to the
statistical criterion A4(c) and is not claimed here.

**Not claimed.** A3, A4(b), A4(c), A5(b), A8: coverage, bias, detection probability and false-claim rates. Every
uncertainty, interval, p-value and validity decision is computed and labelled as unvalidated.

## 5. Run-time and environment

Target: the new test file under about 90 s on the shared machine. CPython 3.13, NumPy 2.5.3, SciPy 1.18.1,
configuration 8.0.0 active in the tests. Command:
`PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 /tmp/venvt/bin/python -m pytest
tests/analytic/test_m2_5_production_increment_2.py -q`.

## 6. Status (added after implementation; sections 1 to 5 are unchanged)

Commits on `work/m2.5-production-2`: plan `40fbcf6` (before code); two-tone fixture `56abea7`; `imd.py` `3c206ba`;
`thd_plus_noise` `609a4d1`; tests as first written `f31b681`; test corrections `c45632d`; (c) fixtures and tests
`382e670`, `cfc59b4`; fixture declarations moved `23e76d2`. Environment: CPython 3.13, NumPy 2.5.3, SciPy 1.18.1,
configuration 8.0.0 active in the tests. No random number was drawn; no seed root was derived, spent or reserved.

### 6.1 What passed

49 tests in `tests/analytic/test_m2_5_production_increment_2.py`, about 7 s. With the increment-1 file
(unchanged, 37 tests), `test_reference_independence.py`, `test_reference_nonlinear.py`,
`test_reference_nonlinear_round3.py` and `test_m2_5_round4_facts.py`: 271 passed in 28 s.

| Check | Result |
|---|---|
| `product_plan` against the reference labels, `zone_fold` / `edge_kind` and brute-force groups (bins 263 + 331; SMPTE-frequency layout; 19 + 20 kHz at 192 kHz) | exact equality; 31 products at Q = 5; 0, 0 and 1 colliding lines; (3, 2) with (5, 0) at 192 kHz and none for Q ≤ 4, as R2-2(c); (4, 1) at 192 kHz is observed at Nyquist |
| Exact truth: Laurent-polynomial expansion written in the test against `two_tone_products` | equal as rationals for every label the reference lists; the others are exactly 0 |
| A4(a) collision-free: P-c3, P-q5, P-a5 × 2 layouts, Q = 5 | every product found with its (m₁, m₂) and order; lines within tolerance against the exact truth and against the direct-sum DFT; ψ within δψ and equal to 0 or π; products whose exact coefficient is 0 are `below_noise_floor`, reported, phase `phase_not_meaningful` |
| A4(a) folded and colliding: P-a5 at 192 kHz (Q = 5); P-a3 at 48 kHz (Q = 3) | conjugated products pass (Im c ≠ 0); 100 % of colliding lines `collision_unresolved`, values `null`, contributors equal to the brute-force group, 0 attributions; the observed line equals the coherent sum of the exact contributions |
| Largest line error over all 8 captures | 1.0 × 10⁻¹⁶ (tolerance ≥ 4 × 10⁻¹⁴) |
| M-A4b sensitivity (cross-compression) | margin 5.2 × 10⁷, as R2-3 |
| A requested line that also holds unrequested content (quintic at 48 kHz measured to Q = 3) | reported as measured (the coherent sum); no cause is named anywhere in the record |
| Two-tone fixture | plan collisions equal to `product_plan` (integer-bin fold against `folding.py`); samples equal to `reference.folding.sampled` within 4 ulp |
| `thd_plus_noise`, noise-free (P-a3, P-a5; 2 levels; 2 bands) | ratio, `p_harmonic`, `p_harmonic_lines` against `harmonic_thdn` and Σ b_k²/2 within 1e-9; `valid` |
| `thd_plus_noise`, known added power (2 layouts × 2 levels × 2 polynomials × 3 bands, one with both edges on a bin) | `p_band`, `noise_dof`, σ̂², `p_noise_band`, `p_harmonic`, `thdn_ratio` within 1e-9 of the exact bookkeeping; full band: ν = 2·8188 + 1 (Nyquist bin) |
| `thd_plus_noise`, reference source (3 reference lengths) | σ̂², ν, `p_noise_band`, `p_harmonic` = P_h within 1e-9 |
| Validity on both sides (third harmonic at 1.01 and 0.99 of the bound from `scipy.stats.f`) | `valid` / `below_noise_floor` with `p_harmonic_upper_bound`; interval equals the section-3 formula |
| Withheld THD+N (no noise bin; no harmonic order) | status `withheld` with reason; every field present with `null` |
| A2(b): M2.5 `thd` against M1 `distortion.harmonic-ls` revision 1 (4 polynomials × 2 levels) | largest difference 2.4 × 10⁻¹⁶ (M1 tolerance 1e-9 + 1e-9·THD) |
| Error paths (`imd`, `thd_plus_noise`, fixtures) | every listed code, both sides where a boundary exists |
| Records | JSON-ready; `content` as specified; `named_aggregates` present, `withheld`, with its reason; no "defect", "alias", "fail" or "pass" in any record |
| Import boundary; module constants; registered threshold rule still the default | pass |
| (c) tanh fixture (dA ∈ {0.5, 2, 8}; biased d = 2, β = 0.3; P1, P3; 2 phases; K = 31) | all lines against the direct-sum DFT; on P1 the 48 lines per phase that are not reference-limited against the converged reference; 80 per phase are `reference_limited` (counted, not passed) |
| (c) H-NL-03 fixture (12-bit mid-tread after a clip at 0.5; P1, P3; 2 phases; K = 25) | threshold distance ≥ 1e-9 (2.8 × 10⁻⁷); sample-level rule in exact rationals on every 7th sample; lines against the direct-sum DFT |
| Mutations: 11 of `imd.py`, 9 of `thd_plus_noise` (lists in the test file) | all 20 rejected by the named check; each check first passes on the unmutated module |

### 6.2 Deferred

- A3, A4(b), A4(c), A5(b), A8: every statistical criterion. The THD+N interval, validity decision and upper
  bound, and every IMD uncertainty, interval and detection decision, are computed and labelled unvalidated.
- A5(b) was not started and `static_curve.py` is unchanged: the 1 dB-point interval stays `withheld`.
- `thd_plus_noise` for non-coherent records (leakage in the inter-harmonic bins) and for coloured noise.
- Named IMD aggregates; level sweeps of products (slope per order, N5.4); `synchronised_faded_sweep`; spec §4
  and §5; lab cases; configuration keys; registration of the error code.
- Not run: the tanh static curve; the staircase closed form of the clipped quantiser (model level); the
  H-NL-03 sample-level check on every sample (every 7th, for run time).

### 6.3 Deviations from the spec and from sections 1 to 4, with reasons

1. **The 48 kHz colliding layout is refused at Q = 5 and Q = 4.** The reference reproduces the 11 colliding
   lines of R2-2(c), but two of them hold a tone ((1, 0) with (3, 1); (0, 1) with (4, 0)), and spec §2 refuses a
   plan whose tone is in a collision group. The pre-registered fixture and the spec rule cannot both hold. The
   refusal is implemented as specified and tested; the colliding-layout checks run at Q = 3 (2 colliding lines,
   4 products) with a cubic. **The section-4 expectation "at 48 kHz 11 colliding lines" measured at Q = 5 was
   therefore not executed as written.** Found by the first plan computation, before any test was run.
2. **Additional keyword arguments:** `product_plan(..., require_coherent=True)`; `measure_products(...,
   phase_threshold=None, require_coherent=True)`. Additional fields: `Product.m`, `ProductPlan.coherent`,
   `signed_value`, `observed_line`, `attributed_products`.
3. **Phase threshold reference** is max(|c(f₁)|, |c(f₂)|) (the spec says |c₁|); declared in section 2.
4. **Collision bounds withheld; Nyquist product `not_identifiable`:** as increment 1, deviations 3 and 4.
5. **`thd_plus_noise`:** the interval method differs from the spec's string (section 3, declared before code);
   `noise_excess_upper_bound`, `tested_weight`, `noise_sigma2`, `p_harmonic_lines` and the bin bookkeeping are
   extra fields; a `withheld` status exists when the band holds no noise bin or `max_order` = 1; the bin powers
   come from `numpy.fft.rfft` with exact rational band membership, not from `analysis/spectrum.py` (which takes
   float edges). The band must contain the orders 1…K unfolded.
6. **Section 3.2 wording.** The row "p_band = P_h + n_C a²/2" holds for layout (ii) without a Nyquist bin; the
   tests use the general form (noise power = a²/4 per unit weight). No tolerance changed.
7. **Fixture declarations** of increment 2 are in `signals.nonlinear.SPEC_INCREMENT_2`, not in `SPEC`: an
   increment-1 test pins the key set of `SPEC`, and that file must pass unchanged.
8. **H-NL-03 is mid-tread only:** with the clip at 0.5 a mid-rise 12-bit quantiser has every clipped sample
   exactly on a threshold (distance 0), which R2-2(n) excludes.

### 6.4 Test corrections after the first run (honest record)

No production line was changed in response to a test result. Five test errors were corrected: (a) the truth
helper required the reference to list every label, but `two_tone_products(include_zero=True)` lists only labels
that some term of the polynomial can reach; the others are now asserted to be exactly 0. (b) Two hand-counted
numbers of zero products (21 and 9; actual 23 and 13) were replaced by the count taken from the exact truth.
(c) A THD+N capture with no content at any requested line raises `ILL_CONDITIONED` from `lines.py`
(increment 1, question 3; not translated, round-7 decision), not `NO_FUNDAMENTAL`; the test now covers both
cases. (d) A wrong attribute name of the reference record. (e) The increment-1 file failed once (item 7
above), which was fixed in the fixture module, not in that file. The A2(b) comparison was seen once in a smoke
script before its test was written; its tolerance was already committed in section 4.

### 6.5 Questions for the integration authority

1. **F-NL-05 against spec §2 (deviation 1).** Should a plan with a tone in a collision stay refused (then the
   48 kHz layout needs Q ≤ 3 or other frequencies), or be allowed on request with the tone reported
   `collision_unresolved` and every relative phase withheld?
2. **Unrequested content on a requested line.** With Q below the device's degree, folded higher products add
   to requested lines and the record cannot know it. Should the plan carry a declared device order, or a
   status that says the plan is complete only up to Q?
3. Is max(|c(f₁)|, |c(f₂)|) accepted as the phase-threshold reference?
4. **THD+N.** Are the validity rule (exact F under white Gaussian noise), the normal-approximation interval
   and the provisional upper bound acceptable to carry into the A3 experiment, or should the spec's χ² wording
   be kept and evaluated as written?
5. Should `SPEC_INCREMENT_2` be merged into `SPEC` (this needs a one-line change of an increment-1 test)?
6. `NONLINEAR_PLAN_INFEASIBLE` is still a module constant, now used by `imd.py` as well.
