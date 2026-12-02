# M2.10 research and specification plan: measurement uncertainty (round 1)

| | |
|---|---|
| Status | **Research and specification only** (checkpoint 18 §7). No code under `src/`, no lab case, no configuration key. M2.10 needs its own authorisation; it depends on the earlier stages. |
| Workstream | F2, round 1, branch `research/m2.7-m2.10-round1` (from `25efbcf`) |
| Inputs read | `docs/M2_IMPLEMENTATION_PLAN.md` (row M2.10, rule 5 "No invented numbers", §9 item 2), `docs/M2_BACKLOG.md` (M2-REQ-002, -004, -008, -009), `docs/LIMITATIONS_REGISTER.md` (LIM-07, -08, -09, -21, -40, -42, -43, -44, -46, -53, -54, -61, -63, -91, -101), `docs/MATHEMATICAL_CONTRACTS.md` (C6, C8, C10, C18, C19; open items), Heritage policy, M2.3 plan (structure) |
| Verification | `scripts/research/m2_7_10/m2_10_spectral_random_error.py` → `results/research/m2_7_10/m2_10_spectral_random_error.json` (V10-1), run once at `c27328d` |

Labels as in the M2.3 plan: **Established**, **Proposed**, **Verified here** (only what V10-1 checks), **Unconfirmed**.

## 1. Scope and boundaries

**In scope** (M2 plan row M2.10):
1. A formal **uncertainty-budget structure**, which closes the contract open item "Uncertainty-budget structure (M2.10)".
2. Per-measurement uncertainty for:
   - the M1 quantities: THD, THD+N, band power, frequency and latency (M2-REQ-002, LIM-08);
   - the M2.1 quantities: H, phase, group delay and IR (LIM-46, LIM-63, M2-REQ-009).
3. **Validity thresholds derived from a budget** instead of engineering choices (M2-REQ-004; LIM-09, LIM-40, LIM-43, LIM-44, LIM-54, LIM-61), where the owner supplies the target accuracies.
4. Detection limits.
5. Repeatability and cross-platform variation as budget components (LIM-21, M2-REQ-008).
6. The open C6 item "degrees of freedom of the reference-based noise estimate in coloured noise" and LIM-101 (coloured noise in C19).

**Boundaries.**
- **Measured values are never changed.** M2.10 adds uncertainty records and derived thresholds; it does not revise estimators. The M1 frequency estimator is unchanged (C18). A threshold change is a new configuration version with owner approval (C11).
- **Layering (C9).** Uncertainty belongs to the measurement layer. Interpretation and evaluation (profile verdicts) consume it and never alter it.
- **Per-stage budgets** for M2.7–M2.9 are written when those stages exist. Round 1 defines the framework and the derivation pattern.
- **Product acceptance targets** (P1 "with confidence", P2/P3 baseline tolerances) are owner decisions. M2.10 supplies the uncertainty they need and does not set them.

## 2. Definitions and conventions

### 2.1 GUM framework — Established

The measurand Y = f(X₁, …, X_N), with estimates x_i and standard uncertainties u(x_i) (JCGM 100:2008, the GUM). Evaluation is **Type A** (statistical analysis of series) or **Type B** (other information).

- Sensitivity coefficients c_i = ∂f/∂x_i.
- Combined standard uncertainty u_c²(y) = Σ c_i² u²(x_i) + 2 Σ_{i<j} c_i c_j u(x_i, x_j).
- Effective degrees of freedom by Welch–Satterthwaite: ν_eff = u_c⁴ / Σ (c_i u(x_i))⁴/ν_i (GUM Annex G).
- Coverage factor k from Student's t with ν_eff; expanded uncertainty U = k u_c at a stated coverage probability.
- For nonlinear models, or output distributions far from Gaussian, use the Monte Carlo propagation of distributions of JCGM 101:2008.

### 2.2 Component taxonomy for DSP-Lab — Proposed

Each component is named, typed (A or B), modelled (its distribution) and sourced.

| Component | Examples in DSP-Lab | Type | Treatment |
|---|---|---|---|
| random (noise) | Welch spectra, H1/H2, line amplitudes (C19), latency under noise | A (or B from a validated model) | estimator covariance (C18), with dof (§2.4) |
| reference-model and discretisation | (Δω²/6)φ‴ group-delay term (LIM-42); regularisation bias (M2.1 §3.5); truncation bias (M2.9 §2.4); window leakage | B, systematic | **correct when known in sign and size** (GUM practice), otherwise bound; never added as if random without stating it |
| resolution | bin spacing; sample quantisation of crossing times (uniform ±½ sample → u = 1/√12 sample, standard rectangular-distribution result) | B | rectangular or stated distribution |
| conditioning | fit condition number (C19, LIM-10, LIM-93) | B | amplification of the other components; ERROR above the gate limit |
| numerical | float64 rounding, reference accuracy ε_ref (C10), IR-ramp rounding near nulls (LIM-53) | B | a-priori bounds; per-bin estimate for M2-REQ-009 |
| cross-platform | LIM-21 differences (1e-15 to 1e-8 observed) | B | from comparator evidence; reported, included only where not negligible |
| repeatability | independent repeats | A | only with independent captures; bit-identical renders stay `unverified` (M2-REQ-008, LIM-57) |
| noise-reference error | misestimated reference (LIM-83), coloured noise (LIM-101), non-stationarity (LIM-91) | B (or A from reference dof) | dof of the reference (§2.4); model-validity flag |

### 2.3 Budget record — Proposed (contract question Q10-1)

An `uncertainty` object per measured value contains:
- `status` (C8: `not_estimated`, `statistical_only`, `budget`);
- `components[]`, each with:
  - name;
  - type (A or B);
  - distribution;
  - standard uncertainty with unit;
  - sensitivity coefficient;
  - dof;
  - source (fixture, reference, noise capture, comparator run);
  - correlation group;
- `combined_standard_uncertainty`, `nu_eff`, `coverage_factor`, `coverage_probability` and `expanded_uncertainty`;
- `method` (`gum_lpu`, `jcgm101_mc` or `exact`);
- `validity_domain`: the stimulus classes, SNR range, n_d range and noise kinds for which coverage was validated;
- `coverage_validation`: a study identifier and its result, or `none`.

**Proposed rule.** `budget` is used only when every component of §2.2 that applies is listed (or argued negligible, with the argument) **and** the coverage is validated in the stated domain. Otherwise the record is `statistical_only` or `not_estimated`. This extends the existing C8 rule "An interval is never reported without its model".

### 2.4 Degrees of freedom of averaged spectra — Established; Verified here

**Non-overlapped rectangular segments, white Gaussian noise.** At interior bins, Ĝ/G ~ χ²_{2n_d}/(2n_d). The normalised random error is therefore 1/√n_d, and [2n_d Ĝ/χ²_{0.975}, 2n_d Ĝ/χ²_{0.025}] is an exact 95 % interval.

**Verified here** (V10-1 claim 1; 14 400 values per row):

| n_d | normalised s.d. | prediction | coverage | 99 % CP interval | contains 0.95 |
|---|---|---|---|---|---|
| 8 | 0.3542 | 0.3536 | 0.9507 | [0.9459, 0.9552] | yes |
| 32 | 0.1762 | 0.1768 | 0.9503 | [0.9454, 0.9548] | yes |

**Overlapped segments (Welch 1967).** The variance ratio is

var(Ĝ)/G² = (1/K)[1 + 2 Σ_{j=1}^{K−1} (1 − j/K) ρ_w(j)²], with ρ_w(j) = Σ w[n]w[n + jH]/Σ w².

So ν_eff = 2/ratio, and **not** 2K. **Verified here** (V10-1 claim 2; periodic Hann, 50 % overlap):
- ρ_w(1) = 1/6, computed as 0.16666666666666666;
- the Welch ratio predicts 0.15098 (K = 7) and 0.03389 (K = 31), against Monte Carlo 0.14966 and 0.03399;
- ν_eff is 13.36 and 58.84, against the naive 14 and 62;
- coverage of the chi-square interval:

| K | coverage with naive ν = 2K | coverage with ν_eff |
|---|---|---|
| 7 | 0.9474 | 0.9528 |
| 31 | 0.9413 (99 % CP [0.9361, 0.9463]) | 0.9477 ([0.9427, 0.9524]) |

The CP intervals treat adjacent Hann bins as independent, but they are correlated. The intervals are therefore too narrow, and the K = 31 under-coverage of the naive interval is **indicative, not a formally established deficit**.

Consequence for C6 ("a noise estimate reports its degrees of freedom"): an overlapped Welch estimate must report ν_eff with its formula, not the segment count.

### 2.5 Random error of H1 — Established (first order); its accuracy Verified here

Bendat and Piersol give, to first order (formula as commonly quoted; the book was not re-read here):
- ε[|Ĥ|] ≈ √(1 − γ²)/(|γ|√(2n_d));
- s.d.[φ̂] ≈ the same value in radians.

**Verified here** (V10-1 claim 3; output noise only; 14 400 values per cell). Ratio of the Monte Carlo spread to the formula:

| n_d | γ² | magnitude ratio | phase ratio | coverage of the nominal 95 % interval, true γ² | coverage, plug-in γ̂² | mean \|Ĥ\| (true 1) |
|---|---|---|---|---|---|---|
| 8 | 0.5 | 1.045 | 1.145 | 0.920 | 0.914 | 1.0345 |
| 8 | 0.9 | 1.078 | 1.072 | 0.930 | 0.907 | 1.0040 |
| 8 | 0.99 | 1.074 | 1.064 | 0.933 | 0.913 | 1.0007 |
| 32 | 0.5 | 1.021 | 1.028 | 0.939 | 0.939 | 1.0088 |
| 32 | 0.9 | 1.025 | 1.014 | 0.942 | 0.939 | 1.0007 |
| 32 | 0.99 | 1.023 | 1.000 | 0.945 | 0.940 | 1.0001 |

Consequences:
1. The first-order formula **understates** the spread by 2–8 % (magnitude) at these n_d.
2. Intervals built from it **under-cover**: 0.91–0.95 instead of 0.95, and the plug-in γ̂² makes it worse at small n_d.
3. |Ĥ| is **biased high** at low n_d and γ²: +3.5 % at n_d = 8 and γ² = 0.5.

Any H interval from these formulas is therefore `statistical_only` with a documented coverage deficit, unless an exact distribution or a calibrated factor is validated in the domain. The exact distribution of the H1 estimate under Gaussian assumptions is known in the literature, but it was not obtained or verified in this round (**Unconfirmed**).

### 2.6 Detection limits — Established concept, Proposed unification

Currie (1968) separates the **critical level** L_C (decision threshold at false-positive rate α) from the **detection limit** L_D (the true level detected with probability 1 − β). DSP-Lab already has instances of each:
- the M2.2 detection threshold, and the gate's "minimum detectable level" (LIM-86, `RESTRICTED_SENSITIVITY`);
- the C19 F-test detection.

**Proposed:** a shared vocabulary with three fields, `decision_threshold` (α) and `detection_limit` (α, β), each with its noise model. A report of "not detected" carries L_D, so that absence is bounded and never claimed (M2.2 gate principle).

### 2.7 Two-measurement comparisons (Heritage regression) — Proposed

Comparison of a measurement with an approved baseline (Heritage policy §5, P2/P3) needs the uncertainty of the **difference**:

u_diff² = u₁² + u₂² − 2 cov(1, 2).

The covariance is positive when both share the stimulus, the reference or the systematic components. A baseline tolerance smaller than k·u_diff cannot be verified. M2.10 reports u_diff; the tolerance is an owner decision.

## 3. Deriving validity thresholds (the M2-REQ-004 pattern) — Proposed

Each provisional threshold is replaced only by a derivation of this form:
1. the quantity it protects;
2. the error model;
3. a **target accuracy and confidence**, supplied per profile by the owner and never chosen here;
4. the threshold as a function of 3;
5. validation of the threshold's operating characteristic on fixtures (pre-registered).

The worked algebra below is derived. Its targets stay symbolic.

| Threshold (current provisional value) | Error model | Derived form |
|---|---|---|
| M2.1 minimum coherence (0.5, LIM-40) | §2.5: ε = √(1 − γ²)/(\|γ\|√(2n_d)), corrected by a calibration factor κ(n_d, γ²) ≥ 1 from a validated study (V10-1 gives κ between 1.02 and 1.08 in the cells tested) | γ²_min = 1/(1 + 2n_d (ε_target/κ)²) |
| M2.1 minimum SNR (20 dB) | single-bin complex Gaussian noise of relative power 1/SNR: relative magnitude s.d. ≈ 1/√(2·SNR) (first order) | SNR_min = 1/(2 ε_target²), with the same calibration caveat |
| M2.1 period consistency (−40 dB; LIM-44, LIM-54) | with a noise reference, the expected period-to-period deviation under pure noise is computable (a χ²-type statistic with known dof) | a **noise-aware limit**: noise-predicted deviation × the quantile at α. This separates noise from non-stationarity, which a fixed −40 dB cannot (LIM-44) |
| M2.1 truncation (−100 dB re peak; LIM-43) | the tail energy relative to the noise reference has a known distribution under "no response" | decision threshold at α relative to the reference, as already done with `--noise`; the target replaces the fixed −100 dB |
| IR-ramp qualification (LIM-61) | the noise contribution to the wrap statistic, from the reference | noise-referenced limit at α |
| M2.9 capture length and PNR (M2.9 §2.4, §2.5) | derived bias tables | the tolerable bias comes from the target |
| M2.7 minimum n_d and \|D\|/N_seg (M2.7 §5) | coherence bias laws (M2.7 V7-1) | from the target bias in γ̂² |

**No numerical target is set in this plan.** Every threshold above stays a provisional engineering setting until the owner supplies targets and a pre-registered study validates the derived value.

## 4. Independent references and why they are independent

| Quantity | Reference |
|---|---|
| distributions of spectral estimates | exact χ² laws for Gaussian white noise (claim 1); the Welch variance formula from the window coefficients (claim 2). Both are closed forms evaluated from the design (window, K, overlap), not from the estimator under test |
| coverage | Monte Carlo against **known truth** (fixtures with known H, G and noise), with Clopper–Pearson intervals on the count. The truth comes from the fixture definition, never from the analyser |
| systematic components | closed-form bias terms: M2.9 truncation and noise tables, the M2.1 discretisation term, the regularisation bias formula |
| propagation | GUM linear propagation, cross-checked by JCGM 101 Monte Carlo on the same model (two routes) |

## 5. Fixtures (proposed)

**Characterisation fixtures (known noise, known truth):**
- white Gaussian, coloured AR(1), TPDF-quantised 16-bit, and hum + white (the M2.2 noise kinds, LIM-74);
- SNR and n_d grids;
- periodic and aperiodic capture modes;
- deterministic fixtures for the numerical components.

**Bias fixtures:**
- the M2.1 group-delay discretisation (LIM-42);
- regularisation bias;
- M2.9 truncation and noise floor;
- window leakage at band edges (LIM-07).

**Defective-model fixtures (mutations of the uncertainty model, which the coverage study must expose):**
- ν = 2K for overlapped segments;
- the CRB used as the covariance (C18 forbids it; R_Hann = 2.3427919 gives coverage 0.7996);
- correlation between components ignored;
- double counting;
- white-noise σ in coloured noise (LIM-101);
- a known bias added as random.

**Heritage:** uncertainty is the same under every profile (characterisation first, policy §2). Intentional distortion or noise is signal, not uncertainty: a P2/P3 device's quantisation noise is a *measured characteristic*. It is not a noise component of the budget, unless the measurand is defined to exclude it.

## 6. Statistical questions and pre-registration needs

1. **Coverage studies.** Per quantity family:
   - the domain (noise kinds, SNR, n_d);
   - the number of trials, sized by a power calculation for a coverage deficit δ (normal-approximation formula for one proportion; δ is an owner-approved target);
   - α;
   - label-derived seed roots;
   - held-out phase.

   All are pre-registered before evaluation, as for M2.2.
2. **Dependence.** Bins of windowed spectra are correlated (V10-1 note). Coverage counts must use independent units: one bin per segment family, or decimated bins, or a cluster-robust interval.
3. **Multiplicity:** many quantities times many bins call for a family-wise rule (Holm or the C19 union bound).
4. **Coloured-noise dof** (C6 open item, LIM-101): an approximation (for example Satterthwaite on the band's PSD variation), validated by coverage.
5. **Seeds:** research round 1 spent the root 7532007681253041688 (label "DSP-Lab research M2.7-M2.10 round 1: V10-1 spectral random error"). It must not be reused as fresh evidence.

## 7. Candidate acceptance criteria (proposed, not adopted)

1. Every reported interval states its model, level and exactness (C8), and its validity domain (§2.3).
2. Every `budget` record has a pre-registered coverage study in its domain whose result meets the owner-approved coverage criterion. Outside the domain, the record is `statistical_only` or `not_estimated`.
3. Every derived threshold has its derivation (§3), its owner-supplied target and a validated operating characteristic. Thresholds without targets stay provisional (LIM-09 and LIM-40 remain open).
4. Every defective-model fixture (§5) is exposed by the coverage study.
5. Measured values, default configuration and earlier verdicts are unchanged; thresholds change only in new configuration versions with owner approval.

## 8. Risks and open questions

- **R10-1:** coverage validation is expensive per family (M2.2 statistics phases took most of that stage). Budgets should be prioritised by use: M1 quantities and M2.1 H first.
- **R10-2:** real captures (M3) bring noise kinds outside the validated domain (LIM-74). The domain rule (§2.3) keeps such records `statistical_only`.
- **R10-3:** first-order formulas under-cover at small n_d (§2.5). Either exact distributions or calibrated factors are needed; both need validation.
- **R10-4:** systematic components with unknown sign (leakage from unknown content) can dominate, and bounding them may give wide, uninformative intervals. This is acceptable, and preferable to false precision.
- **Q10-1 (contract, C8 extension or new C23 "uncertainty budget"):** the record of §2.3; the rule for `budget`; the field `coverage_validation`.
- **Q10-2 (C6):** ν_eff for overlapped Welch estimates is mandatory (§2.4); coloured-noise dof remains open.
- **Q10-3 (C9):** shared detection vocabulary (`decision_threshold`, `detection_limit`, §2.6).
- **Q10-4 (owner):** target accuracies and coverage criteria per profile (§3); the coverage-deficit δ for study sizing.

## 9. Dependencies

| Stage | Needed for |
|---|---|
| M1, M2.1 | first budgets (M2-REQ-002, LIM-46) and the derived thresholds of §3 |
| M2.2 | detection limits, noise profiles, statistics infrastructure (archives, CP procedures) |
| M2.3 Stage B (C19, candidate) | line covariance and ν; LIM-101 coloured-noise question |
| M2.4–M2.6 | their pre-registered criteria (inputs, not changed) |
| M2.7–M2.9 | their bias laws and thresholds (§3 rows) |

M2.10 can start with M1 + M2.1 + C19 and add stage budgets as the stages are accepted. Its row in the M2 plan says "All earlier stages", so a staged authorisation is proposed.

## 10. Effort estimate (planning range, not a commitment)

**Range:** about 30 to 90 hours of elapsed programme time, in three stages:
- **(A)** budget structure, M1 and M2.1 budgets, and the derived-threshold algebra;
- **(B)** coverage studies (pre-registered, calibration plus held-out);
- **(C)** per-stage budgets for M2.2–M2.9.

**Basis.**
- M2.2, a single stage whose statistics phases and corrective cycles dominated, took about 32 h from first implementation (`4ae5dcd`) to baseline revision 2 (`d3dd401`).
- M2.10 is cross-cutting and needs several coverage studies of comparable form, so the lower end assumes stage A plus one study family, and the upper end assumes three.
- Owner decisions on targets (Q10-4) are on the critical path and are not included.

These are elapsed times, not effort, and not a production speed claim.

## 11. References

- JCGM 100:2008, *Evaluation of measurement data — Guide to the expression of uncertainty in measurement* (GUM). https://doi.org/10.59161/JCGM100-2008E (DOI from the BIPM page, 2026-12-02)
- JCGM 101:2008, *Evaluation of measurement data — Supplement 1 to the GUM — Propagation of distributions using a Monte Carlo method*. https://doi.org/10.59161/JCGM101-2008 (confirmed on the BIPM page 2026-12-02)
- P. D. Welch, *IEEE Trans. Audio Electroacoust.* 15(2):70–73, 1967. https://doi.org/10.1109/TAU.1967.1161901 (overlap variance formula as stated in §2.4: standard result, verified numerically here; paper text not re-read)
- J. S. Bendat and A. G. Piersol, *Random Data*, 4th ed., Wiley, 2010, ISBN 978-0-470-24877-5 (random-error formulas; **Unconfirmed** chapter and equation numbers)
- G. C. Carter, C. H. Knapp and A. H. Nuttall, *IEEE Trans. Audio Electroacoust.* 21(4):337–344, 1973. https://doi.org/10.1109/TAU.1973.1162496
- F. J. Harris, "On the Use of Windows for Harmonic Analysis with the Discrete Fourier Transform", *Proc. IEEE* 66(1):51–83, 1978. https://doi.org/10.1109/PROC.1978.10837 (overlap correlation of windows; the 1/6 value for Hann at 50 % was computed here, not taken from the table)
- C. J. Clopper and E. S. Pearson, *Biometrika* 26(4):404–413, 1934. https://doi.org/10.1093/biomet/26.4.404
- L. A. Currie, "Limits for Qualitative Detection and Quantitative Determination", *Analytical Chemistry* 40(3):586–593, 1968 (identity confirmed via NIST SP 958 commentary, https://nvlpubs.nist.gov/nistpubs/sp958-lide/html/164-166.html; volume and pages **Unconfirmed**)
- F. E. Satterthwaite, "An Approximate Distribution of Estimates of Variance Components", *Biometrics Bulletin* 2(6):110–114, 1946 (**Unconfirmed**: not checked in this round)
