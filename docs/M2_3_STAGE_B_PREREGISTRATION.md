# M2.3 Stage B: pre-registration of acceptance criteria (spectral component measurement)

**Authority:** checkpoint 17 §4 (`docs/governance/reviews/2026-12-02_17_CONDITIONAL_AUTHORISATION_CONTINUED_PARALLEL_DEVELOPMENT.txt`), which authorises Stage B with candidate configuration 8.0.0.
**Status:** pre-registered. This document is committed **before** any Stage B production code exists. The commit that adds it fixes:
- the criteria, thresholds and sample sizes;
- the statistical procedure;
- the seed derivation.

After that commit none of them may change for this evaluation. A change needs a new pre-registration and a new seed derivation, and the original outcome stays on record.
**Scope:** M2.3 plan R15 step 2, "shared line estimator and statistics on synthetic spectra": `dsp_lab/analysis/lines.py`, candidate configuration 8.0.0, lab cases `LAB-LINE-*`, tests, and one statistical study. Not in scope:
- aliasing identification, oscillator fixtures and nonlinear fixtures (stages C–F);
- the profile layer;
- promotion of 8.0.0;
- any change to configurations 1.0.0–7.0.0, to the default 4.0.0, or to the M1, M2.1 and M2.2 results.

## 1. Measurement contract (C19, added to `docs/MATHEMATICAL_CONTRACTS.md` in the same commit)

**Signal model** (C3: cosine phase, peak amplitude, frame origin n = 0 at the first analysed sample):

  x[n] = Σ_k Re{c_k e^{j2π f_k n/fs}} + e[n],  n = 0 … N − 1.

- f_k: exact rationals in [0, fs/2] (the **observed** frequencies, folded by Stage A), distinct.
- fs: an exact rational.
- Interior line: regressors cos θ_n and −sin θ_n, coefficients (a, b), c = a + jb.
- DC: regressor 1. Nyquist: regressor (−1)ⁿ. One real coefficient each (C16); the amplitude is |a| and the signed value a is reported; no phase.
- θ_n = 2π((p·n) mod q)/q for f/fs = p/q, reduced in exact integer arithmetic (P12).

**Estimator:** weighted least squares, θ̂ = argmin Σ w_n (x_n − (Xθ)_n)², solved by Householder QR of diag(√w)X.
- Weights: `rectangular` w_n = 1; `hann` w_n = sin²(π(n + ½)/N), positive at every sample.
- Numerical rank and the 2-norm condition number come from the singular values of R.
- One or more steps of iterative refinement; the final relative correction is recorded.

**Covariance under white noise** (sandwich): Σ = σ² B Bᵀ with B = (XᵀWX)⁻¹XᵀW. For W = I it reduces to σ²(XᵀX)⁻¹.

**Noise level σ²**, from one of two sources:
- **Reference:** σ̂² is the sample variance of a noise-only capture of N_ref samples, with ν = N_ref − 1.
- **Residual:** σ̂² = rᵀr/d, with r = x − Xθ̂ the unweighted residual and d = N − 2p + tr(GS); ν = d²/(N − 2p + tr((GS)²)) (Satterthwaite). Here G = BBᵀ and S = XᵀX, both p × p, and p is the number of coefficients.
  - d is exact for E[rᵀr] = σ²d under a complete model and white noise. ν is an approximation, marked **provisional** pending M2.6 round 3 (CQ-3).
  - For W = I, d = ν = N − p.

**Per line:**
- ĉ (or the signed real value);
- the 2 × 2 (or 1 × 1) covariance block;
- standard uncertainties of |c| and arg c by the delta method;
- a two-sided interval at `ci_level`, flagged `low_snr` (delta method unreliable) when |ĉ|/u(|ĉ|) < `low_snr_ratio`.

**Detection statistic** (unknown phase: χ²₂, Rayleigh under H0; plan §5.1): T_i = θ̂_iᵀ Σ_ii⁻¹ θ̂_i with k_i = 2 (interior) or 1 (DC/Nyquist).
- p-value from F(k_i, ν), with the σ̂ in Σ.
- Union bound over the M lines tested: line i is `detected` when p_i < `false_alarm_probability`/M.
- The decision is statistical evidence about the measurement. It is **not** an acceptance verdict, and lines.py produces none.

**Resolution:** for each pair of lines, ρ_ij is the largest |correlation| between any coefficient of i and any coefficient of j under Σ. This depends only on the design.
- A pair with ρ_ij > `max_line_correlation` is reported `not_separately_resolvable`. Their estimates are reported as observations, and their detection decision is withheld (null).

**Errors** (MeasurementError, stable codes):
- input: non-finite → `NON_FINITE`; N < `min_samples` → `TOO_SHORT`;
- arguments: float, out-of-range or duplicated frequency, non-positive fs, more than `max_lines`, or an unknown weighting → `BAD_ARGUMENT`;
- numerical rank < p (singular value < `rank_rtol`·s_max) → `RANK_DEFICIENT`;
- condition number > `max_condition_number`, or refinement correction > `refinement_tolerance_rel` → `ILL_CONDITIONED`.

Precedence: input, then arguments, then numerical.

**Model check** (unmodelled content; leakage risk), only when a noise reference is given:
- F = σ̂²_residual/σ̂²_reference, compared with F(ν_res, N_ref − 1).
- If the upper-tail p-value < `model_check_alpha`, the measurement status is `unmodelled_content_suspected`. Estimates of a fit with unmodelled components may be biased (M2.6 round 2), and the status says so.

## 2. Candidate configuration 8.0.0

8.0.0 is 7.0.0 plus the blocks below. Every 7.0.0 value is unchanged. It is not the default and is not promoted. Its values are proposed engineering values that need owner approval.

| Key | Value | Justification |
|---|---|---|
| `measurement_validity.lines.false_alarm_probability` | 0.01 | family-wise per measurement (union bound), as for M2.2 |
| `measurement_validity.lines.max_line_correlation` | 0.9 | plan §5.3 (Proposed); M2.6 round 3 may revise |
| `measurement_validity.lines.max_condition_number` | 1e8 | float64 leaves ≥ 8 significant digits |
| `measurement_validity.lines.rank_rtol` | 1e-10 | numerical rank threshold |
| `measurement_validity.lines.refinement_tolerance_rel` | 1e-10 | iterative-refinement convergence requirement |
| `measurement_validity.lines.model_check_alpha` | 0.001 | false-flag rate of the model check |
| `measurement_validity.lines.min_samples` | 64 | below this, intervals and dof are unreliable |
| `measurement_validity.lines.low_snr_ratio` | 3.0 | delta-method interval flagged below 3 standard uncertainties |
| `method_defaults.lines.weighting` | `hann` | robustness to unmodelled content (sidelobe decay); provisional pending M2.6 window study |
| `method_defaults.lines.ci_level` | 0.95 | |
| `method_defaults.lines.max_lines` | 512 | |
| `method_defaults.lines.max_refinement_steps` | 2 | |
| `analyzer_tolerances.values.line_amplitude_numerical_rel` | 1e-9 | noise-free recovery in lab cases |
| `analyzer_tolerances.values.line_amplitude_numerical_abs` | 1e-12 | P13 floor |
| `analyzer_tolerances.values.line_phase_numerical_rad` | 1e-9 | |

## 3. Acceptance criteria

Each criterion has an identifier, a quantity, a threshold and the evidence that decides it. "Not evaluable" is reported as such, never as PASS.

| ID | Criterion | Threshold | Evidence |
|---|---|---|---|
| SB-1 | Coherent exactness: noise-free coherent lines (DC, Nyquist and interior; amplitudes 1 down to 10⁻⁶) are recovered exactly, rectangular and hann weighting | per line \|ĉ − c\| ≤ 10⁻¹²·\|c\| + 10⁻¹⁴·max\|c\| | tests + LAB-LINE cases |
| SB-2 | Non-coherent exactness: noise-free non-coherent lines with spacing ≥ 2 bins | per line \|ĉ − c\| ≤ 10⁻¹¹·κ·max\|c\| (κ the reported condition number) | tests + LAB-LINE cases |
| SB-3 | Covariance against an independent reference | the production Σ equals `reference/estimators.wls_covariance` (M2.6 round 3) within 10⁻⁹ relative (Frobenius) for every study family. Not evaluable if that reference is not integrated | integration test |
| SB-4 | Residual-variance denominator and dof | production d and ν equal a brute-force N × N computation (N ≤ 512, rectangular and hann, 1–8 lines) within 10⁻⁹ relative. Also equal to M2.6's `effective_dof` if integrated | tests |
| SB-5 | Resolution and errors | (a) over a pre-declared grid of pair spacings 0.05–3 bins (rectangular and hann), every pair with design ρ > 0.9 is flagged, none with ρ ≤ 0.9 is, and flagged lines carry no detection decision; (b) every error code of §1 is raised for its constructed input, with the documented precedence | tests + LAB-LINE cases |
| SB-6 | Mutation exposure | each mutation in §5 is detected by the named test (a deterministic counterexample, or a statistical one with a stated α) | tests |
| SB-7 | Cross-platform | the binding CI run passes on linux-x64, macos-arm64 and windows-x64, including every LAB-LINE case, and the comparator finds the platforms compatible | CI |
| SB-8 | No regression | the existing 146 lab cases are unchanged under their pinned configurations; configurations 1.0.0–7.0.0 are byte-identical; the default is 4.0.0; frozen M2.2 sources unchanged; the revision-2 M2.2 baseline tests pass | tests + CI |
| SB-9 | Measurements separate from verdicts | lines.py returns no verdict; it imports neither `dsp_lab.runner` nor `dsp_lab.reference` (AST test); verdicts exist only in lab cases | tests |
| SB-10 | Runtime | N = 65 536, 64 interior lines, hann, single-threaded on the development container: median of 5 runs ≤ 5 s | study script |
| SB-11 | Statistics (§4) | every statistical criterion of §4 holds | study script |

## 4. Statistical study (`scripts/m2_3/stage_b_statistics.py`), run once

**Seeds:**
- root = (first 8 bytes, big-endian, of SHA-256(`"DSP-LAB M2.3 Stage B validation|" + C`)) >> 1, where C is the full hash of the commit that adds this document (the first commit touching this file).
- The root must not equal any spent root in the registers. The script checks this list: 6811335227627918038, 8688658170942165211, 1309319215251134699, 20261202, 2026120402 and 2026120403, plus every root recorded in `results/m2.2/cycle3/FROZEN.json`.
- If the root is spent, the label gets the suffix `|1`.
- Trial t of family F uses `numpy.random.default_rng([root, family_index, t])`.

**Common setup:** N = 4096, fs = 48 000, σ = 0.01, noise reference of N_ref = 4096 independent samples unless the residual model is stated, `false_alarm_probability` = 0.01, n = 2000 trials per family unless stated.

**Families** (frequencies as exact rationals; amplitudes and phases fixed):
- **A, coherent rectangular:** DC 0.05; bins 37, 203 and 811 with amplitudes 1, 0.3, 0.1; Nyquist 0.02.
- **B, non-coherent rectangular:** bins 37.3, 203.71, 811.45 and 1500.2 with amplitudes 1, 0.3, 0.1, 0.05.
- **C, non-coherent hann:** as B, hann weighting.
- **D, close pair hann:** bins 300.2 and 301.7 (spacing 1.5 bins), amplitudes 0.5 and 0.2, plus the B lines at 37.3 and 811.45.
- **E, residual noise model, hann:** as C, without a noise reference.

| ID | Quantity | Criterion |
|---|---|---|
| ST-1 | For each coefficient, z = (θ̂ − θ)/sd_pred (sd_pred from Σ with the true σ); sample variance of z over the trials | (n − 1)·s² within the two-sided χ²_{n−1} interval at α = 0.001/K, Bonferroni over all K coefficient tests of families A–E |
| ST-2 | Coverage of the 95 % amplitude interval (σ̂ estimated), lines with \|c\|/u ≥ 10 | the two-sided Clopper–Pearson interval at α = 0.001/L (L lines tested) contains 0.95 |
| ST-3 | Family-wise false alarm: the same plans with every amplitude 0, n = 4000, both noise models (reference: families A–C; residual: E) | one-sided CP upper bound at α = 0.001 ≤ 0.02 (2 × nominal) |
| ST-4 | Detection probability: one interior line at bin 203.71, hann, reference noise, M = 1, amplitudes chosen so the theoretical Pd (non-central F(2, N_ref − 1)) is 0.5 and 0.9 | the two-sided CP interval at α = 0.001/2 contains the theoretical Pd |
| ST-5 | Model-check false flag: families B and C with complete models, n = 4000 | one-sided CP upper bound at α = 0.001 ≤ 0.005 |
| ST-6 | Model-check power: family C plus one unmodelled line at bin 1203.6 with amplitude σ, n = 2000 | one-sided CP lower bound at α = 0.001 ≥ 0.95 |

**Power:**
- ST-3: if the true family-wise rate equals 0.01, the CP upper bound at n = 4000 is about 0.0149, so the criterion fails with probability < 10⁻⁴.
- ST-2: a true coverage of 0.94 or 0.96 is detected with probability > 0.9 at n = 2000 per line.
- ST-1: a variance error of 10 % is detected with probability > 0.99 at n = 2000.

**Running the study:**
1. Freeze: lines.py, 8.0.0 and the study script are committed, and that commit is recorded in the result.
2. Run once on a clean tree. The result is `results/m2.3/stage_b/statistics.json`, with the commit, the root, every count and every interval.
3. A failure is reported as a failure. It is not rerun with other seeds or relaxed thresholds.

## 5. Mutations (SB-6)

1. sine regressor sign (+sin θ): phase negated;
2. sine-phase convention (φ + π/2 reported): phase offset;
3. DC or Nyquist given two coefficients: rank deficiency or a wrong amplitude;
4. covariance without the sandwich (σ²(XᵀWX)⁻¹) under hann;
5. a signed-normal threshold for the unknown-phase test (plan §5.1);
6. union bound omitted (α not divided by M);
7. correlation check disabled: a close pair is not flagged;
8. float phase 2π·f·n/fs in float64 instead of exact reduction, at a large n·p/q;
9. ν = N − p for a weighted fit instead of Satterthwaite;
10. weights applied twice, or not at all;
11. residual σ̂² denominator N − p under hann instead of d.

Each needs a deterministic counterexample, or a statistical one whose false-detection probability is stated. A mutation that no test exposes is reported, not claimed.

## 6. What is open, recorded now

- The Satterthwaite ν is an approximation (provisional; M2.6 round 3).
- Coloured noise is out of scope: the white-noise model only, with a per-frequency reference spectrum later.
- The hann weighting default is provisional (M2.6 window study).
- The delta-method interval at low SNR is flagged, not corrected (Rice inversion later).
- SB-3 depends on the M2.6 reference being integrated; if it is not, SB-3 is reported as not evaluable.

## Amendment 1 (2026-12-02, committed before any evaluation)

**Changed.** The resolution measure of §1 and SB-5: ρ_ij is now the **largest canonical correlation** between the coefficient vector of line i and that of line j under Σ. It is the largest singular value of L_i⁻¹ G_ij L_j⁻ᵀ, with G_ii = L_iL_iᵀ, where G = BBᵀ is the σ-free covariance structure. DC and Nyquist lines have one coefficient.

**Original text (superseded, kept for the record).** "ρ_ij = the largest |correlation| between any coefficient of i and any coefficient of j under Σ."

**Reason.** While the implementation was being tested on a grid of pair spacings, it became clear that the original definition does not measure what §1 intends.
- For an interior pair, the cross-covariance block of (a_i, b_i) and (a_j, b_j) is approximately a scaled rotation.
- A per-coefficient maximum takes one entry of that rotation. It therefore understates how dependent the two complex estimates are, and its value depends on the frame-origin convention: rotating each line's coefficients by its own phase 2π f n₀/fs changes it.
- The canonical correlation is invariant to those rotations.
- The grid was design-only: the quantity depends on the design matrix and weights alone, not on data or acceptance results.

| Weighting | Spacing (bins) | Per-coefficient max | Canonical |
|---|---|---|---|
| rectangular | 0.1 | 0.936 | 0.984 |
| rectangular | 0.2 | 0.757 | 0.936 |
| rectangular | 0.5 | 0.637 | 0.637 |
| hann | 0.2 | 0.776 | 0.958 |
| hann | 0.5 | 0.763 | 0.763 |

Under the original definition, a pair 0.2 bins apart, whose complex estimates are 0.94-correlated, would be reported as separately resolvable.

**Unchanged:**
- every threshold, including `max_line_correlation` = 0.9;
- every other criterion;
- the statistical study;
- the seed derivation (root from the commit that first added this document, `57e74c7`).

No statistic, lab case or study result existed when this amendment was committed. The M2.6 reference (`reference/estimators.line_correlation`) was re-briefed with the canonical definition and an origin-invariance test.
