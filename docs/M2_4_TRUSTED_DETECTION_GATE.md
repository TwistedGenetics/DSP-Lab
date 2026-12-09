# M2.4 trusted-detection gate: design note (candidate, round 11)

| | |
|---|---|
| Authority | OWNER-029: "Progress the proposed trusted-detection gate using alpha_T = 0.001 as a candidate, subject to validation. Retain the existing AC-RS-7 count criterion. Review family-wise error control across planned absent lines and unplanned anomalies. Use unused test roots and freeze the revised specification before binding validation." |
| Status | **Candidate for independent review.** Written before any gate code. Nothing in force changes: no default, configuration, threshold or record. AC-RS-7 stays UNEVALUATED |
| Source | option A1 of `docs/M2_4_AC_RS_7_REVIEW_BRIEF.md`, changed in one point (section 3: one Bonferroni family per capture instead of one per fit) |
| Data | none generated for this note. Every figure is an exact law evaluated deterministically (SciPy 1.18.1; re-derived without SciPy in `tests/analytic/test_m2_4_trusted_gate.py`). No reserved root used |
| α_T | **0.001 per capture, candidate.** Its origin is R2-4 (pre-data: the rule needs a rate "well below 0.3 %"); it is not fitted to any count |

## 1. Definitions

- **Capture**: one coherent route-B capture measured by `analysis.resampling.component_lines` with a noise
  reference (σ̂² with ν degrees of freedom, R3-1).
- **Test**: one line of the capture that the declared model says holds no component. Two families:
  - **U, unplanned anomalies**: every unplanned bin (all m_U of them; kind `unplanned`);
  - **P, planned absent lines**: the m_P planned bins that the caller declares absent (an image or alias line that
    the declared model of the family predicts at a negligible level, section 3.4; for a noise-only family every
    planned bin).
  Planned lines that are predicted present are not tests.
- **Detection** (unchanged, configuration 8.0.0): the production decision `detected` of the line, p < 0.01/n_fit
  with n_fit the number of lines sharing the fit's union bound (n_P planned bins; all m_U unplanned bins).
- **p-value** of a test: p = P(F(k, ν) > T/k), T and ν from the line record, k = 2 for an interior line and k = 1
  on DC and Nyquist (C16, C19). For k = 2 this is exactly (1 + T/ν)^(−ν/2).
- **Trusted detection**: a test that is a detection **and** has p < α_T/m, with **m = m_P + m_U**, the number of
  tests of the capture. Strict inequality.
- **Candidate (not trusted)**: a detection with p ≥ α_T/m. It is reported and never judged or counted.
- **Not evaluable**: a capture without noise reference, or with a test whose decision is withheld (`detected` is
  None). It has no trusted status; in AC-RS-7 it is an ERROR, never "no report" (missing data never pass).
- **Trusted capture**: an evaluable capture with at least one trusted detection.
- **AC-RS-7 (retained, word for word)**: per family, n = 2000 captures, **pass iff the number of trusted captures
  is ≤ 9**.

The label "trusted" is statistical evidence at a stated level. It is not an acceptance verdict and not a defect
classification (heritage policy: an anomaly report says "a line is here that the declaration does not predict",
nothing more).

## 2. Null law of one test and of one capture

Assumptions (those of the AC-RS-8 fixtures): white Gaussian noise; σ̂² from N_ref independent noise samples,
ν = N_ref − 1, independent of the capture; the tested line has true amplitude 0.

- One test: T/k ~ F(k, ν) exactly (C19: a Gaussian linear estimate with its exact covariance structure and an
  independent χ²_ν scale). So P(p < a) = a for every a, for every weighting.
- All tests of a capture share s = σ̂²/σ² (the same noise reference serves both fits). Given s the statistic of an
  interior test is χ²₂/s. With rectangular weights on the coherent frame the bin regressors are orthogonal, the
  planned and unplanned estimates are independent given s, and the residual of the planned fit carries the
  unplanned bins unchanged. With c_k = F⁻¹ at upper tail α_T/m:

  π(m) = P(trusted capture | null) = 1 − E_s[(1 − e^{−c₂ s})^{m₂} · (1 − erfc(√(c₁ s/2)))^{m₁}],  s ~ χ²_ν/ν,

  m₂ interior tests and m₁ real-line tests (DC, Nyquist), m = m₁ + m₂.
- **Bound, valid for every weighting and every dependence** (Bonferroni): π(m) ≤ m·(α_T/m) = **α_T**.
- A trusted detection must also be a detection. That can only lower π; it changes nothing when
  α_T/m ≤ 0.01/n_fit, which holds for every fixture below (m ≥ n_fit/10).

| m (m₁ = 2), ν = 1000 | π(m) exact (shared σ̂²) | if tests were independent, 1 − (1 − α_T/m)^m | π/α_T |
|---|---|---|---|
| 31 | 0.000999405 | 0.000999516 | 0.99941 |
| 49 | 0.000999386 | 0.000999510 | 0.99939 |
| 64 | 0.000999376 | 0.000999508 | 0.99938 |
| 512 | 0.000999302 | 0.000999501 | 0.99930 |
| 4096 | 0.000999217 | 0.000999500 | 0.99922 |

**The per-capture rate does not depend on the number of bins examined** (0.9992 to 0.9994 of α_T from 31 to 4096
tests). The shared σ̂² makes the tests positively dependent, which lowers π by 10⁻⁷, no more.

## 3. Family-wise error control

### 3.1 The correction used

**Bonferroni over all m = m_P + m_U tests of the capture, per-test level α_T/m.** Equivalently a minimum-p
statistic over the two families together, with critical value α_T/m. Not Šidák (it would need independence or a
positive-dependence argument and gains 5 × 10⁻⁷); not a per-family or per-fit split.

### 3.2 Why not one level per fit (the brief's A1)

A1 used p < α_T/n_fit in each fit. A capture with planned absent lines has two fits, so its null rate can reach
1 − (1 − α_T)² ≈ 0.002. That matters for the count rule:

| True per-capture rate | P(count ≥ 10 of 2000), one family | all six families pass |
|---|---|---|
| 0.001 (one family of tests per capture, this note) | 4.58 × 10⁻⁵ | 0.99972 |
| 0.002 (two fits at α_T each, A1) | 0.00807 | 0.9526 |
| 0.003 | 0.0836 | 0.592 |

With the pooled family the weight of each family is its share of tests, m_P/m and m_U/m; the capture level is α_T
whatever the split. The cost against A1 is a threshold lower by the factor m/n_fit: below 0.1 dB in required SNR
for the fixtures here (m_P ≤ 9 against m_U ≥ 31).

### 3.3 Levels

| Level | Unit | Value | Basis |
|---|---|---|---|
| per test | one line | α_T/m | definition |
| **per capture** (both families, all bins) | one capture | **≤ α_T = 0.001**; exact 0.99939·α_T at m = 49, ν = 1000 | Bonferroni; section 2 |
| per family of converters (producer's risk) | 2000 captures, rule count ≤ 9 | P(Bin(2000, π) ≥ 10) ≤ **4.58 × 10⁻⁵** (4.56 × 10⁻⁵ at the exact π) | exact binomial; increasing in π, so the bound at α_T holds |
| **per experiment** (six families; producer's risk) | 12 000 captures | **≤ 2.75 × 10⁻⁴** (union bound = independent value to three digits) | 6 × 4.58 × 10⁻⁵ |
| per family, consumer's risk (unchanged, R2-4) | H₀: rate ≥ 0.01 | size P(Bin(2000, 0.01) ≤ 9) = 0.004837 | Revision 2 |
| per experiment, consumer's risk (unchanged) | six families | ≤ 0.0290 ≤ 0.05 | R2-4 |

So a correct system fails AC-RS-7 by chance with probability below 0.03 %, and a system whose trusted false-report
rate is 1 % or more passes a family with probability at most 0.48 %. The count rule itself is untouched; the gate
only supplies the definition the rule always named.

### 3.4 "Declared absent" for a planned line

A planned image or alias line of a real converter is never exactly zero. A planned line is **declared absent** when
its predicted noncentrality λ_pred = |c_pred|²·N_out/(2σ²) is at most **λ_neg = 10⁻⁴**, with c_pred the reference
value of the line (`reference.kernels`, as in R4-4) and σ the declared noise level. Derivation: for an interior
test at threshold c, P(F(2, ν; λ) > c)/P(F(2, ν) > c) − 1 ≈ λc/2; at λ = 10⁻⁴, m = 49, ν = 1000 this is
5.3 × 10⁻⁴ (exact noncentral F), so the per-capture bound becomes α_T·(1 + 5.4 × 10⁻⁴), which moves no figure of
3.3 in its third digit. λ_neg is a design constant of the fixtures, **provisional** until reviewed; the gate itself
takes the list of absent bins from the caller and has no model.

### 3.5 What the gate does not control

- Detections at the configured level are unchanged: about 1 % of clean captures still carry a *candidate* report
  per fit (up to 1.99 % with two fits). The two-level vocabulary must reach reports and lab cases before any
  switch-over.
- Coloured noise, a noise reference that is not independent of the capture, a residual-based σ̂ (Satterthwaite ν,
  an approximate law) and non-Gaussian tails are outside the derivation. At p ≈ 2 × 10⁻⁵ per test the F tail is
  used a decade further out than AC-RS-8 ever tested (10⁻³ per line).
- Without a noise reference the capture is not evaluable (the unplanned decisions are withheld by production).

## 4. Null distribution of the trusted count

Captures are independent (R2-4: one stream per capture), so the count over n captures of one family is
K ~ Bin(n, π), π = π(m) ≤ α_T.

| n = 2000, π = α_T | value |
|---|---|
| E[K] | 2.0 |
| P(K = 0) | 0.135 |
| P(K ≤ 9) (family passes) | 0.9999542 |
| P(K ≥ 10) (family fails by chance) | 4.58 × 10⁻⁵ |
| largest π with P(pass) ≥ 0.80 (R2-4) | 0.00365 |

Over families with different m the pooled count is a sum of independent binomials with nearly equal π (table of
section 2), computed exactly by convolution where it is needed (section 7).

## 5. Power: the smallest anomaly that is trusted with probability 0.80

One unplanned interior bin holds a line of complex amplitude c; rectangular weights, coherent frame:
λ = |c|²·N_out/(2σ²) = 2·SNR (R4-4), and T/2 ~ F(2, ν; λ) exactly. λ₈₀ solves
P(F(2, ν; λ) > F⁻¹_{α_T/m}(2, ν)) = 0.80.

| m (ν = 1000) | λ₈₀ trusted | SNR₈₀ trusted | SNR₈₀ of a detection at 0.01/m | cost | detection probability at the configured level, same line |
|---|---|---|---|---|---|
| 31 (identity fixture, N_out = 64) | 28.243 | 11.50 dB | 10.53 dB | 0.97 dB | 0.918 |
| 49 (3/2 fixture, N_out = 96) | 29.353 | 11.67 dB | 10.74 dB | 0.92 dB | 0.916 |
| 64 | 29.999 | 11.76 dB | 10.86 dB | 0.90 dB | 0.915 |
| 512 | 35.006 | 12.43 dB | 11.68 dB | 0.75 dB | 0.907 |
| 4096 | 39.976 | 13.01 dB | 12.36 dB | 0.64 dB | 0.901 |

In amplitude: |c|₈₀ = σ·√(2λ₈₀/N_out); for m = 31, N_out = 64, σ = 0.05: 0.04697 (−0.54 dB re σ). The same line
is a *detection* with probability 0.92; in 12 % of captures it is reported as a candidate and not trusted. That is
the whole cost of the gate, and nothing changes for AC-RS-8.

## 6. What the committed records imply (post hoc; no reserved data re-evaluated)

- Records read, not regenerated: `results/m2.4/binding/` (182 captures with an unplanned anomaly report in 20 000,
  0.91 %, exact 95 % interval 0.78 % to 1.05 %; per set of 2000: 15 to 24) and the rehearsal (202 in 20 000). These
  are counts **at the configured level**. They are consistent with it (two-sided exact p = 0.21 and 0.89).
- The records hold no p-value and no statistic of the unplanned bins. **The trusted count of those captures cannot
  be read from them.** Obtaining it would mean regenerating the captures from the reserved and held-out roots, which
  is a new evaluation of spent binding data. It was not done and must not be done.
- **Post hoc projection, not evidence:** if the F law holds one decade further into the tail, a null capture that
  is a detection is trusted with probability (α_T/m)/(0.01/m_U) = m_U/(10·m): 0.079 for the detection fixture
  (m_U = 31, 8 image lines declared absent, m = 39) and 0.087 for the coverage fixture (40, 46). That projects 14
  to 16 trusted captures in the 20 000, about 1.5 per 2000, against the limit 9. This number is derived from the
  law, with the seen total as its only input; it confirms nothing about the tail.
- What the records do support: the detector sits at its configured level in white Gaussian noise with ν = 1000.
  That is the premise of section 2 at 0.01/n, not at α_T/m. The tail is what the exploratory experiment of section 7
  checks, on roots that produced none of these counts.
- These counts are *data seen* for any revision of AC-RS-7. Revision 5 lists them. α_T, m and λ_neg were fixed
  without reference to them (α_T from R2-4; m from the multiplicity argument of 3.2; λ_neg from 3.4).

## 7. Validation plan (exploratory; pre-registered separately before any run)

One exploratory experiment on new roots (never evidence, never a reserved root), registered in
`docs/M2_4_PREREGISTRATION.md` Revision 5 (R5-6) before the script exists:

- **Null:** the six negative-control families of Revision 5, 2000 captures each, gate at α_T. Judged: the pooled
  trusted count against the exact central 99 % interval of the sum of the six binomials. Reported: the per-family
  counts against "≤ 9" as a rehearsal of the statement.
- **Planted anomaly:** one unplanned bin at λ₈₀; judged: the trusted count of that bin against the central 99.9 %
  binomial band at 0.80.

## 8. Implementation (after this note)

- `src/dsp_lab/analysis/resampling_trust.py` (new module; `analysis/resampling.py` stays byte-identical, so every
  existing function, default and lab case is unchanged): `trusted_detections(line_set, planned_absent_bins=…,
  alpha_trusted=…)` returns a record; α_T is an explicit argument without default (no configuration key).
  Measurement layer: no verdict. Status strings and the one proposed error code are module constants.
- The count rule "≤ 9" is acceptance, so it lives in the harness (`scripts/m2_4/binding_evaluation.py`), not in
  analysis.
- Tests: `tests/analytic/test_m2_4_trusted_gate.py` (boundary at α_T/m, count boundary 9/10, the arithmetic of
  sections 2 to 5 against `reference.estimators`, invariance of existing results, recorded hand mutations).

## 9. Questions for the independent reviewer

1. α_T = 0.001: accept, or another value? (At 0.002 the six-family chance failure is 4.7 %.)
2. One Bonferroni family over planned absent lines and unplanned bins together (this note), or the brief's one
   level per fit?
3. λ_neg = 10⁻⁴ as the meaning of "the declared model says absent", and the reference prediction as its source.
4. Is a capture without noise reference "not evaluable" (this note), or should a residual-based σ̂ be admitted with
   its approximate law?
5. Rectangular weights in all six negative-control fixtures (exact null law); the production default `hann` is
   covered by the Bonferroni bound only. Acceptable, or a hann family as well?

## 10. Frozen Revision 5 section (added with the draft, before any exploratory capture)

- Text: `docs/M2_4_PREREGISTRATION.md`, from the line `## Revision 5 (draft for independent review` to the end of
  the file.
- **SHA-256 after CRLF → LF: `8d7dc1e05275c555778d5f42c62979f196df4cfaa01f7f834cd6a1fce3a067fb`** (13 343 bytes).
- The text above that heading is Revision 4 unchanged: its LF-normalised SHA-256 (trailing blank lines removed, one
  final line feed) is `5502ad2d31c8e9bca500015747dab59b99ec658b7de42a87fe37152776525551`, the value the binding
  freeze record holds for the whole file.
- `tests/analytic/test_m2_4_trusted_gate.py` checks both hashes. A change to the frozen section after this commit
  fails that test; a reviewed change is a new revision with a new hash, recorded here.
- The file hash of the pre-registration therefore differs from the Revision 4 binding freeze record. That record
  is complete and is not re-used; a binding run of Revision 5 writes its own freeze record.

## 11. Result of the exploratory experiment E-T1 (never evidence for any criterion)

Registered in R5-6 (commit `8f31318`), script committed in `b43c4fa`, run **once** on the clean tree `b43c4fa`:
`PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python scripts/m2_4/trusted_gate_exploratory.py`
(CPython 3.13, NumPy 2.5.3, SciPy 1.18.1). Record: `results/m2.4/trusted_gate_exploratory/` (`started.json`,
`result.json`, `manifest.txt` with one SHA-256 per generated array). Nothing was re-run.

| Rule | Registered band | Observed | |
|---|---|---|---|
| T1 pooled trusted captures, 12 000 null captures | [4, 22] | **15** (0.125 %; design mean 11.99) | inside |
| T2 planted line (λ₈₀ = 28.2427) trusted on bin 20, 2000 captures | [1540, 1658] | **1580** (0.790; design 0.800) | inside |
| T3 integrity | all zero | 0 errors, 0 not evaluable, 0 records without ν = 1000, 0 cross-check disagreements in 14 000 captures, 0 trusted captures without a detection | met |
| **Outcome** | | **PASS as registered** | |

Reported, not judged:

| Family | m | trusted captures of 2000 (limit 9) | captures with a detection at the configured level | m3 (α_T × 10) count > 9 | m4 (gate removed) count > 9 |
|---|---|---|---|---|---|
| identity | 31 | 1 | 22 | exposed | exposed |
| integer delay | 31 | 0 | 15 | exposed | exposed |
| single-rate filter | 31 | 3 | 26 | exposed | exposed |
| noise only | 49 | 4 | 41 | exposed | exposed |
| band-limited | 46 | 2 | 36 | exposed | exposed |
| transition tone | 47 | 5 | 26 | exposed | exposed |

- The planted line was a detection at the configured level in 1825 of 2000 captures (0.9125; design 0.918): 245
  captures carried it as a candidate only.
- Configured-level counts: 166 of 12 000. The two families whose planned fit consists of absent lines only or
  mostly (noise only, band-limited) show about twice the single-fit level, as the two union bounds imply (design
  note 3.2); the one-family Bonferroni rule keeps their trusted counts at the level of the others.
- Run time 968 s (16.1 minutes) at a load average near 4, inside the registered sizing (at most about 17).

**Limits of this result.**
- It is a rehearsal on exploratory roots. It is not an evaluation of AC-RS-7 and changes no outcome: AC-RS-7 stays
  UNEVALUATED.
- T1 has little power against a moderate inflation (0.61 against a doubling of the rate). The exact 95 % interval
  of the pooled rate is 0.070 % to 0.206 %: a rate of 0.2 % is not excluded by these data.
- Rectangular weights, white Gaussian noise, ν = 1000 and frames of 64 and 96 samples only. `hann`, coloured noise
  and large m (many unplanned bins in batches) were not exercised.
- These fixtures on these roots are now *data seen* for any later revision of R5-1 to R5-4.
