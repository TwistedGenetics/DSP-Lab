# Shared statistics catalogue (M2.3, M2.4, M2.5, M2.6)

**Authority.** Checkpoint 19 §8: "Coordinate shared statistical functions with M2.3, M2.4 and M2.5. Avoid duplicate
implementations of equivalent mathematical functions."

**Status.** A map, written in M2.6 round 5 (branch `research/m2.6-round5b`, base `bf8bf42`). **Nothing is deleted,
moved or rewired by this document.** The "recommended shared implementation" column is a recommendation to the
integration authority. It was compiled by reading `src/dsp_lab/reference`, `src/dsp_lab/analysis`,
`src/dsp_lab/runner` and `scripts/research` at the base commit; the files of another agent's concurrent work on
`runner/line_gate.py` were read at the base commit only.

**How to read it.**
- *Exactness class* (C10): **exact** (closed form or finite sum, float64 rounding only); **certified** (a proven
  bound on what is omitted); **converged** (with a convergence record); **library** (a SciPy distribution routine:
  accuracy as documented by SciPy, not certified by this project); **asymptotic** or **two-moment** (an
  approximation whose error is quantified where stated).
- *Layer rule.* `dsp_lab.reference` may not import SciPy, `analysis` or `runner`; `analysis` may not import
  `reference` or `runner`. So one mathematical function legitimately has **two** homes: a production route (SciPy, in
  `analysis`/`runner`) and an independent reference route (NumPy only, in `reference`). That pair is the intended
  independence of C13, not a duplicate. A **duplicate** below means two or more implementations *in the same layer*
  (or a helper re-typed in several research scripts).
- *Agreement test* names a test in `tests/analytic/test_m2_6_shared_statistics.py` (28 tests, 2.8 s) unless another
  file is given. Tolerances and observed agreement are in §3.

## 1. Catalogue

### 1.1 Detection thresholds, F and noncentral-F quantities

| # | Function (mathematics) | Implementations (module: function) | Class | Used by | Duplicate? | Agreement test |
|---|---|---|---|---|---|---|
| S1 | Central F tail and quantile: p = P(F(k, ν) > T/k); c with P(F(k, ν) > c) = α | `analysis/lines.py: measure` (`stats.f.sf`, detection p-value and model check); `analysis/aliasing.py: _consistency_p` (`stats.f.sf`); `runner/line_gate.py: detection_limit` (`stats.f.isf`), `colour_test` (`stats.f.cdf`); research: `m2_4/round5_statistics_review.py: threshold_closed_form` (k = 2 closed form (ν/2)(α^(−2/ν) − 1)), `m2_4/round4_preregistration_package.py` (`stats.f.isf`), `m2_5/round5_recommendations.py: thresholds` (`stats.f.ppf`), `m2_6/round3_dof.py`, `round4_statistics.py` (`stats.f.ppf`) | library; the k = 2 closed form is exact | M2.3 (Stage B, C), M2.4 (AC-RS-8), M2.5 (A4), M2.6 | No in-layer duplicate: every production and script route is the same SciPy call. The k = 2 closed form is a second computation. **No reference-layer (SciPy-free) F quantile exists** (gap G1) | `test_d4_threshold_forms_agree` |
| S2 | σ-known threshold of the C19 statistic: T > χ²_{k,1−α}; k = 2: −2 ln α; k = 1: z², z = Φ⁻¹(1 − α/2) | `reference/estimators.py: detection_probability` (returns `threshold`); `analysis/secondary.py` (real search, z = Φ⁻¹(1 − P_FA/(2M)), lines 910 and 1761); research: `m2_5/round5_recommendations.py: thresholds, a8_target` (amplitude form t/s = √(−2 ln α)), `m2_4/round3_preregistration_power.py: detection_design` (−2 ln P_FA), `m2_4/round5_statistics_review.py: threshold_closed_form` (ν → ∞) | exact | M2.2 (secondary paths), M2.3, M2.4, M2.5, M2.6 | **Near-duplicate, three scalings of one number:** T (statistic), T/2 (F form), √T (amplitude over s). No shared function; each site re-types the formula | `test_d4_threshold_forms_agree` |
| S3 | Detection probability, σ known: Pd = P(χ′²_k(λ) > threshold) (Marcum Q₁ for k = 2) | reference: `reference/estimators.py: rice_cdf` (Poisson–Erlang series, certified truncation) and `detection_probability` (λ from the sandwich block, bias of unmodelled lines); research: `m2_4/round5_statistics_review.py: pd_series(λ, None)`, `marcum_tail`; `stats.ncx2.sf` in `m2_4/round3_…power.py`, `m2_4/round4_…package.py`, `m2_5/round4_…package.py`, `m2_5/round5_recommendations.py`, `m2_5/round5_mutation_exposure.py`, `m2_6/round4_statistics.py` | reference: certified; scripts: library; `pd_series`: exact series (truncated at 40√ + 80 terms) | M2.3 (Stage C design §6), M2.4 (AC-RS-8), M2.5 (A4, A8), M2.6 | **Duplicate in research scripts** (`pd_series`/`marcum_tail` re-derive what `rice_cdf` already certifies). Production has no σ-known route (it always uses ν) | `test_d5_detection_probability_routes_agree`, `test_d5b_…` |
| S4 | Detection probability, σ estimated with ν dof: Pd = P(F′(k, ν; λ) > F_{1−α}(k, ν)) (noncentral F) | production: `runner/line_gate.py: detection_limit` (`stats.ncf.sf`); research: `m2_4/round4_preregistration_package.py` (`stats.ncf.sf`), `m2_4/round5_statistics_review.py: pd_series(λ, ν)` (negative-binomial series, k = 2), `pd_quadrature` (χ²_ν mixture of Marcum tails) | library; the two M2.4 routes are exact series / converged quadrature | M2.3 (gate), M2.4 (AC-RS-8, ν ≥ 1000 by the round-5 decision) | No in-layer duplicate in production. **No reference-layer noncentral F exists** (gap G1); the M2.4 script holds the only SciPy-free computations | `test_d5_…` (ν = 50, 200, 1000), `test_d6_detection_limit_forms_agree` |
| S5 | Detection limit A_pd (A90): amplitude with Pd = pd at level α, worst phase: √(λ_pd · λ_max(Σ_II)) | production: `runner/line_gate.py: detection_limit` (brentq on `ncf.sf`); research: `m2_5/round5_recommendations.py: thresholds` (A50, A90 at ν = ∞ by brentq on `ncx2.sf`) | library + root finding (xtol 10⁻¹⁰) | M2.3 (Stage C §6), M2.5 (A4/A8 design) | **Near-duplicate:** the M2.5 value is the ν → ∞ limit of the gate's function with Σ = s²I | `test_d6_detection_limit_forms_agree` |
| S6 | Local-to-mean PSD ratio test of a noise reference: ratio ~ F(dof_local, dof_mean), two-sided | `runner/line_gate.py: colour_test` | library; exact law under white Gaussian noise with rectangular segments | M2.3 (gate, LIM-101) | None. Related, not equivalent: `reference/estimators.py: segment_reference_law` (dof of the same-estimator reference) and the round-5 local-probe procedure (M2.6 plan §5.5) | none (single implementation) |
| S7 | Residual-to-reference variance ratio (model check): F = σ̂²_res/σ̂²_ref ~ F(ν_res, ν_ref) | `analysis/lines.py: measure` (`model_check`) | library; ν_res two-moment | M2.3 | None | none |

### 1.2 Effective degrees of freedom and covariance

| # | Function | Implementations | Class | Used by | Duplicate? | Agreement test |
|---|---|---|---|---|---|---|
| S8 | WLS sandwich covariance σ²M⁻¹SM⁻¹ | production: `analysis/lines.py: measure` (QR, G = M·K·M); reference: `reference/estimators.py: wls_covariance` (closed-form Gram, no design matrix) | exact (float64, κ·ε stated) | M2.3, M2.4, M2.5, M2.6 | Intended production/reference pair | `tests/integration/test_lines_reference_m2_6.py::test_sb3_…` (pre-registered, 10⁻⁹); smoke: `test_d7_…` |
| S9 | Residual-variance denominator d = N − 2p + tr(VG) and Satterthwaite ν = d²/(N − 2p + tr((VG)²)) | production: `analysis/lines.py: measure` (`residual_denominator`, `residual_dof_satterthwaite`); reference: `residual_variance_denominator`, `effective_dof`, `residual_distribution` (exact law χ²_{N−2p} + Σλᵢχ²₁) | d exact; ν two-moment | M2.3, M2.6 (LIM-101 R3, R4) | Intended pair | `test_lines_reference_m2_6.py::test_sb4_…`; smoke `test_d7_…` |
| S10 | Exact residual dof by the augmented projection, N − rank[X, WX] | reference only: `augmented_residual_basis`, `augmented_residual_sum_of_squares` | exact law | M2.6; proposed for a later `lines.py` revision (CQ-21) | None | `test_reference_estimators_round4.py` |
| S11 | Dof of a same-estimator segment noise reference (K segments; inter-segment correlation; anisotropy) | reference only: `segment_reference_law` | exact moments; ν two-moment | M2.6; adopted rule CQ-18 for M2.3 | None. Production uses ν = N_ref − 1 of a sample variance (`lines.py`), which is the white-noise case only | `test_reference_estimators_round4.py` |
| S12 | Line-to-line canonical correlation | production: `analysis/lines.py: canonical_correlations`; reference: `line_correlation`, `_canonical_correlation` | exact (float64 Cholesky, SVD) | M2.3 (resolution, C19), M2.6 | Intended pair | `test_lines_reference_m2_6.py::test_canonical_…`; smoke `test_d7_…` |
| S13 | Kish effective observations (Σw)²/Σw² = N/ENBW | `analysis/frequency.py: effective_observations` (M1, accepted, unchanged); `reference/analytic.py: enbw_bins` (from cosine-sum coefficients); stated as a limit in `reference/estimators.py: efficiency_ratio` | exact | M1, M2.6 (window selection) | **Same quantity, reciprocal forms**, in production and reference: an intended pair. No in-layer duplicate | `test_d11_kish_effective_observations_is_n_over_enbw` |
| S14 | Exact coverage of a residual-based t or F region (θ̂–residual dependence included) | reference only: `interval_coverage_form`, `imhof_cdf` | exact representation; converged with record | M2.6 | None | round-4 tests |

### 1.3 Family-wise levels

| # | Function | Implementations | Class | Used by | Duplicate? | Agreement test |
|---|---|---|---|---|---|---|
| S15 | Bonferroni per-test level α/M (and the amplitude threshold √(2 ln(M/α))) | inline everywhere: `analysis/lines.py: measure` (`false_alarm_probability / nlines`), `analysis/secondary.py` (P_FA/(2M)), `runner/line_gate.py` (`COLOUR_ALPHA` over the lines), `reference/estimators.py: detection_probability` (`alpha / n_tests`), `m2_4/round3_…power.py` (ALPHA_FP/FAMILIES_FP), `m2_5/round3_…numbers.py` (`alpha_fw / m`), `m2_5/round5_recommendations.py: a8_target` | exact (union bound: any dependence) | all | A one-line formula re-typed at each site. A shared function would add nothing numerically; what must be shared is **the family** (which M) — see recommendation R-3 | `test_d4b_bonferroni_forms_agree` |
| S16 | Family-wise pass probability of m independent families, Πᵢ P(pass) (M2.5 A8: `binom.cdf(kmax, n, p) ** families`; M2.4: "2.9 % chance that a correct system fails") | `m2_5/round5_recommendations.py: a8_target`; `m2_4/round4_…package.py`, `round5_statistics_review.py` | exact given independence | M2.4, M2.5 | Similar arithmetic, different criteria; not equivalent functions | none |

### 1.4 Confidence intervals for amplitude and phase

| # | Function | Implementations | Class | Used by | Duplicate? | Agreement test |
|---|---|---|---|---|---|---|
| S17 | Delta-method amplitude interval \|ĉ\| ± q·√(gᵀCg) | production: `analysis/lines.py: measure` (q = t_ν; `low_snr` flag below `low_snr_ratio` = 3); reference: `amplitude_ci(method="delta")` (q = z; `valid` below `DELTA_METHOD_MIN_SNR` = 3) | asymptotic; exact coverage curve `delta_method_coverage` (certified) | M2.3, M2.4, M2.5, M2.6 | **Near-duplicate:** same standard deviation, different quantile (t_ν against z) | `test_d8_delta_method_…` |
| S18 | Exact (Rice-inversion) amplitude interval, isotropic known σ | reference only: `amplitude_ci(method="rice")`, `rice_cdf`, `_rice_quantile_bound`; scripts use `stats.rice` for predictions | exact (certified CDF; bisection 10⁻¹²) | M2.6; proposed R7 for M2.3 below SNR 3 | Reference/SciPy pair only | `test_d10_rice_cdf_equals_scipy` |
| S19 | Delta-method phase interval arg ĉ ± q·√(hᵀCh) | production: `analysis/lines.py: measure` (`u_phase_rad`; **no interval and no phase flag**, LIM-104); reference: `phase_ci(method="delta")`, exact coverage `phase_interval_coverage` | asymptotic; coverage curve converged with record | M2.3 (reported u only), M2.6 | Near-duplicate (same standard deviation) | `test_d8_delta_method_…` |
| S20 | Arcsin and projected phase intervals | reference only: `phase_ci(method="arcsin" \| "projected")` | arcsin: asymptotic, valid from SNR 1.1; projected: exact, conservative (0.968–0.986) | M2.6; LIM-104 mitigation | None | round-4 tests |
| S21 | Phase intervals certified ≥ level at every SNR: calibrated arcsin (recommended for LIM-104) and conditional (von Mises; high SNR only) | reference only: `calibrated_phase_ci`, `calibrated_phase_quantile`, `calibrated_phase_coverage`; `conditional_phase_ci`, `von_mises_tail` (round 5, plan §5.2–5.4) | certified bound (conservative: 0.95–0.977 and 0.984–0.9995 at SNR 1.5–8) | M2.6; LIM-104 | None | `tests/analytic/test_reference_estimators_round5.py`; experiment E5-P |
| S22 | Student-t and normal quantiles | `stats.t.ppf`, `stats.norm.ppf` (production, scripts); `statistics.NormalDist` (reference, `analysis/secondary.py`) | library | all | No duplicate. **No reference-layer t quantile exists** (gap G1) | none |

### 1.5 Binomial criteria, power and sample size

| # | Function | Implementations | Class | Used by | Duplicate? | Agreement test |
|---|---|---|---|---|---|---|
| S23 | One-sided Clopper–Pearson upper bound, Beta⁻¹(1 − α; x + 1, n − x) | **six copies:** `m2_4/statistics_design.py: cp_upper(x, n, conf)`; `m2_4/round3_preregistration_power.py: cp_upper(k, n, alpha)`; `m2_4/round4_preregistration_package.py: cp_upper`; `m2_4/round5_statistics_review.py: cp_upper`; `m2_5/round3_preregistration_numbers.py: cp_upper_one_sided(x, n, alpha)`; `m2_5/round5_recommendations.py: cp_upper(x, n, level)` | exact definition; library quantile | M2.4 (AC-RS false reports), M2.5 (A8) | **Duplicate ×6, with two argument conventions** (confidence level against α): a call-site hazard | `test_d1_clopper_pearson_upper_copies_agree_and_meet_the_definition` |
| S24 | Two-sided Clopper–Pearson interval | **five copies:** `m2_6/round2_estimator_efficiency.py: clopper_pearson(c, n)` (95 % hard-coded); `m2_6/round3_dof.py: clopper_pearson(k, n, level)`; `m2_6/round4_statistics.py: cp`; `m2_7_10/m2_10_spectral_random_error.py: clopper_pearson(k, n, conf=0.99)`; `m2_5/round3_preregistration_numbers.py: cp_interval(x, n, alpha)`; also inline in `m2_5/round5_recommendations.py: sample_sizes`, `m2_5/round5_mutation_exposure.py` | as S23 | M2.5 (A3–A6 coverage), M2.6, M2.10 | **Duplicate ×5 (+2 inline), three argument conventions and two default levels (0.95, 0.99)** | `test_d2_clopper_pearson_two_sided_copies_agree_and_meet_the_definition` |
| S25 | Binomial acceptance band of a count at nominal p₀ | quantile form: `m2_4/round3_…power.py: band`, `m2_4/round5_statistics_review.py: scipy_band` (and an exact-rational route A′ there), `m2_4/statistics_design.py` (inline), `runner/cases_m2_2.py: binom_upper` and lines 550–551 (one- and two-sided `binom.ppf`); CP-inversion form: `m2_5/round3_…numbers.py: coverage_plan, detection_plan`, `m2_5/round5_recommendations.py: sample_sizes` | exact (finite sums; library) | M2.2 (frozen), M2.4 (AC-RS-7, -8), M2.5 (A3–A6) | **Near-duplicate:** two forms of one criterion; they can differ by one count only at an exact tie | `test_d3_quantile_band_and_cp_inversion_band_differ_by_at_most_one_count` |
| S26 | Power of a binomial criterion: P(reject \| true p), max passing count, smallest n | `m2_4/round3_…power.py: fp_design, coverage_design, max_passing_count`; `m2_4/round4_…package.py`; `m2_4/round5_statistics_review.py`; `m2_5/round3_…numbers.py: coverage_plan, fp_plan, exposure_plan, detection_plan`; `m2_5/round4_…package.py: detection_both_sides`; `m2_5/round5_recommendations.py: a8_target, sample_sizes` | exact (binomial sums; library) | M2.4, M2.5 | Same arithmetic written per criterion; no single function. Not checked pairwise here beyond S23–S25, on which all of it rests | via S23–S25 |
| S27 | Power of a bias t test (noncentral t) | `m2_5/round4_preregistration_package.py: bias_t_test` (`stats.nct`; a SciPy NaN for large noncentrality is handled there) | library | M2.5 (A3b) | None | none |
| S28 | Coverage of an interval with a bounded bias: Φ(z − δ) − Φ(−z − δ) | `reference/estimators.py` (`MAX_BIAS_RATIO` derivation, `select_weighting`); `m2_5/round5_recommendations.py: uncertainty` | exact | M2.5 (budget with bound B), M2.6 (weighting rule) | Same closed form, used for different decisions; one-line formula | none |

### 1.6 Coloured-noise corrections

| # | Function | Implementations | Class | Used by | Duplicate? | Agreement test |
|---|---|---|---|---|---|---|
| S29 | Exact coloured covariance BCBᵀ for a known autocovariance | reference only: `wls_covariance_coloured`, `ar1_autocovariance`, `ar1_psd` | exact | M2.6; LIM-101 | None | round-4 tests |
| S30 | Covariance and dof from a noise-only capture (same-estimator segments) | reference only: `segment_reference_law` (law); **no production implementation** (the gate withholds instead) | exact moments | M2.3 (rule CQ-18), M2.6 | None | round-4 tests |
| S31 | Covariance and dof when the PSD near the line is estimated from the record itself (local probes) | reference only: `local_probe_law` (law and calibration of the scale; round 5, plan §5.5). The procedure itself is written, **not implemented and not validated by experiment** | exact moments; ν two-moment | M2.6 proposal for M2.3 | None | `tests/analytic/test_reference_estimators_round5.py` |
| S32 | Band-power statistics in white noise (mean, relative standard deviation; Hann) | `reference/analytic.py: white_noise_band_power_stats, hann_white_noise_band_power_stats, hann_band_power_relative_std`; research `m2_7_10/m2_10_spectral_random_error.py` | exact / as stated there | M1, M2.10 | Outside M2.3–M2.6; listed so that M2.10 does not re-derive it | none |

## 2. Gaps (functions used by several milestones with no reference-layer implementation)

- **G1. Central F, Student t, noncentral F, Beta and binomial laws without SciPy.** Production and every research
  script take them from SciPy. The only SciPy-free computations are the k = 2 closed form and the two series/quadrature
  routes in `scripts/research/m2_4/round5_statistics_review.py`, which are script-local. If the integration authority
  wants an independent reference for S1, S4, S5, S23–S25 (as C13 asks for anything a verdict rests on), it should be
  **one** addition to `reference/estimators.py` (or a new `reference/distributions.py`), not one per milestone. The
  interrupted round-5 worktree (`/home/claude/wt/m2.6-r5`, uncommitted) contains a draft of exactly that
  (`beta_cdf`, `f_cdf`, `f_quantile`, `t_quantile`, `binomial_cdf`, `clopper_pearson`, `noncentral_f_sf`,
  `detection_limit`, `binomial_band`); it has **no tests and was not reviewed**, and it was not reused in this round.
- **G2. No production route for the phase interval** (LIM-104) or for a coloured-noise covariance (LIM-101): the gate
  withholds. The reference functions exist (S20, S21, S29–S31).

## 3. Agreement of the duplicates (measured)

Command: `PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 /tmp/venvt/bin/python -m pytest -q
tests/analytic/test_m2_6_shared_statistics.py` → 28 passed, 2.8 s. Script helpers are loaded from the script source by
name (AST) and compiled alone; no research script is run.

| Check | Implementations compared | Result |
|---|---|---|
| D1 (S23) | six `cp_upper` copies, 9 (x, n) points, α = 0.05 | **bit-identical**; binomial tail at the bound equals α within 10⁻¹⁰ |
| D2 (S24) | five two-sided copies, same grid, 95 % | agree to 10⁻¹² relative, **not bit for bit**: round 2 hard-codes 0.025 where the others compute (1 − 0.95)/2 = 0.025000000000000022 (1 ulp in the lower bound). Tail sums equal α/2 within 10⁻¹⁰ |
| D3 (S25) | M2.4 quantile band, M2.4 `scipy_band`, M2.5 CP-inversion set; 6 (n, p₀, level) cases from the two pre-registrations' designs | **identical bands** on every case; the defining tail inequalities hold. A one-count difference is possible only at an exact tie P(X > x) = α/2 (none on the grid) |
| D4 (S1, S2) | reference threshold; M2.5 amplitude form; M2.4 closed form; `f.isf`; `f.sf` | −2 ln α equal to 10⁻¹⁵; closed form = `f.isf` to 10⁻¹⁰ for ν = 16 … 10⁴; ν → ∞ limit to 10⁻⁹; k = 1: z² |
| D4b (S15) | α/M forms | equal to 10⁻¹⁴ |
| D5 (S3, S4) | `rice_cdf`; `pd_series(λ, None)`; `ncx2.sf`; `ncf.sf`; `pd_series(λ, ν)`; `pd_quadrature` at λ = 0, 2, 15.85, 31.7, 63.2 | σ known: ≤ 2 × 10⁻¹³ (series), ≤ 10⁻¹² (SciPy); finite ν = 50, 200, 1000: ≤ 10⁻¹⁰; ν = 10⁹ meets the σ-known value within 10⁻⁷ |
| D6 (S5) | gate `detection_limit`; M2.4 series at the returned amplitude; M2.5 A90; `rice_cdf` | Pd at the gate's limit = 0.9 within 10⁻⁹ (ν = 50, 200, 1000); gate at ν = 10⁷ equals the M2.5 A90 within 2 × 10⁻⁶ relative; λ_max scaling exact (10⁻¹²) |
| D7 (S8, S9, S12) | `lines.py` against the reference, one hann measurement with three lines | covariance 10⁻⁹ (Frobenius), d and ν 10⁻⁹, correlation 10⁻⁹ |
| D8 (S17, S19) | `lines.py` u_amplitude, u_phase against `amplitude_ci`, `phase_ci` (delta) | standard deviations equal to 10⁻¹⁰; the intervals differ by the quantile only (t_ν against z) |
| D9 | `LOW_SNR_RATIO_DEFAULT`, config `low_snr_ratio`, `DELTA_METHOD_MIN_SNR`; `DETECTION_LIMIT_PD`; `MIN_RESIDUAL_MARGIN`, `MIN_NOISE_DOF` | equal (3.0; 0.9; 50) |
| D10 (S18) | `rice_cdf` against `stats.rice.cdf` and `stats.ncx2.cdf` | ≤ 2 × 10⁻¹³ and ≤ 10⁻¹² |
| D11 (S13) | Kish N_eff against `enbw_bins` (hann, blackman_harris4) | N/N_eff = ENBW to 10⁻¹² |

No disagreement beyond rounding was found. The hazards are of convention, not of arithmetic: the argument meaning
(confidence level against α; default 0.95 against 0.99) in S23/S24, the scaling of the threshold (T, T/2, √T) in S2,
and the tie rule in S25.

## 4. Recommendations (for the integration authority; nothing is changed by this document)

- **R-1. Clopper–Pearson and binomial bands (S23–S26): one shared helper for scripts and tests.** Recommended home:
  a `scripts/research/_stats.py` (or `dsp_lab/reference` if G1 is taken up), with one signature
  `clopper_pearson(x, n, level, side)` and one `binomial_band(n, p0, level)`. Recommended definition for the band: the
  M2.4 quantile form (`band`), because it is defined by tail sums without a root-finder; the M2.5 CP-inversion set is
  the same criterion (D3). **Binding pre-registrations are not affected**: M2.4 and M2.5 keep the functions their
  pre-registrations name; a shared helper applies to new scripts only.
- **R-2. Detection probability and A90 (S3–S5): the shared implementations are**
  `reference/estimators.py: rice_cdf` / `detection_probability` for σ known (certified, SciPy-free) and
  `runner/line_gate.py: detection_limit` for the production A90 at finite ν. New M2.4 and M2.5 design numbers should
  call these (or `stats.ncf` directly) instead of re-typing a series; `pd_series` and `pd_quadrature` remain as the
  recorded second and third routes of the M2.4 round-5 review.
- **R-3. Bonferroni (S15): share the family, not the division.** Each milestone records M (lines per capture, families
  per criterion) where the level is fixed; a helper function is not needed.
- **R-4. Threshold scaling (S2): state the form at each use** — statistic T, F form T/k, or amplitude √T·s — because
  the three differ by a factor that is easy to lose (the catalogue found no error).
- **R-5. Intervals (S17–S21): the reference module is the single home of the interval mathematics**; `lines.py`
  revision 1 stays as accepted. A later `lines.py` revision that adds a phase interval or a Rice interval should be
  verified against `phase_ci`, `calibrated_phase_ci` and `amplitude_ci`, not carry its own derivation.
- **R-6. Gap G1: decide once** whether a SciPy-free F / t / noncentral-F / binomial reference is required. If yes, it
  is one M2.6 work item with tests (the unreviewed draft in the interrupted worktree is a starting point, not
  evidence).
- **R-7. Coloured noise (S29–S31): M2.6 owns the reference**; M2.3 consumes it through the gate. M2.4 fixes ν ≥ 1000
  by design (round-5 decision) and M2.5 uses a white synthetic floor, so neither needs its own correction.

## 5. Round-6 update (M2.6 round 6; plan §6)

Sections 1–4 describe the state at `bf8bf42` and are left as written. This section records what round 6 added.
Nothing in production, in the existing scripts or in the pre-registrations is rewired.

| # | Function | Shared implementation (reference layer, SciPy-free) | Class | Closes | Agreement test |
|---|---|---|---|---|---|
| S33 | Regularised incomplete beta I_x(a, b) | `reference/distributions.py: beta_inc`, `beta_inc_record` | converged with record (not certified) | G1 (base) | `tests/analytic/test_reference_distributions.py` (SciPy grid 2 × 10⁻¹⁰; exact rational sums) |
| S34 | Central F and Student t: CDF, survival, quantile (S1, S22) | `f_cdf`, `f_sf`, `f_quantile`, `f_isf`, `t_cdf`, `t_sf`, `t_quantile`, `t_isf` | converged with record | G1 | same file (SciPy 10⁻⁹; closed forms) |
| S35 | Binomial CDF and survival (S25, S26) | `binomial_cdf`, `binomial_sf` | converged with record | G1 | same file (exact sums 10⁻¹²) |
| S36 | Clopper–Pearson interval (S23, S24) | `clopper_pearson(x, n, level, side)`; `level` is the confidence level; `side` ∈ two-sided, upper, lower | exact definition; bisection | R-1 (interval) | `test_clopper_pearson_agrees_with_each_script_convention` (the three conventions and the 99 % default copy, 10⁻¹²) |
| S37 | Noncentral F: CDF, survival with certified truncation, quantile (S4, S5) | `noncentral_f_cdf`, `noncentral_f_sf`, `noncentral_f_sf_bound`, `noncentral_f_quantile` | terms converged; truncation certified | G1 | same file (`scipy.stats.ncf`, 450 points, 5 × 10⁻¹²; σ-known limit against `rice_cdf`) |
| S38 | Procedure LP (S31): design, estimate, record tests, design-level withhold rule | `reference/estimators.py: local_probe_design`, `local_probe_estimate`, `local_probe_declared_check`, `local_probe_predicted_coverage`; AR(2) model `ar2_autocovariance`, `ar2_psd` | float64 formulas; two-moment law | G2 (reference side) | `tests/analytic/test_reference_estimators_round6.py`; experiment E6-LP (A1–A4 PASS) |
| S39 | Phase interval with an estimated scale (S21 extended) | `calibrated_phase_quantile_estimated_scale`, `calibrated_phase_coverage_estimated_scale`, `calibrated_phase_ci_estimated_scale` | certified bound by proof under its model | CQ-28 | same file; experiment E6-T (T1–T3 PASS, T4 FAIL) |

- **G1 is closed in the reference layer** for F, t, noncentral F, beta and binomial. The functions are imported from
  `dsp_lab.reference.distributions`; the code lives in `reference/estimators.py` (plan §6.8 item 2, CQ-29).
- **R-1.** New scripts and tests should call `distributions.clopper_pearson`; the eleven script copies stay as
  committed evidence. `binomial_band` was not written (CQ-34).
- **S31 status changed:** LP is implemented as a reference function and validated by one pre-registered experiment
  within the limits stated in plan §6.4. It is still not a production route.
- **Not done:** no SciPy-free `detection_limit` (A₉₀) wrapper; no comparison test between `noncentral_f_sf` and
  `runner/line_gate.py: detection_limit`.
