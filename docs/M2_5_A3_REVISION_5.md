# M2.5 criterion A3: Revision 5 design note (OWNER-029)

Status: design note of the M2.5 workstream, round 11, for independent review. **No reserved root has been used and no
binding experiment has been begun. No threshold in this note was chosen after seeing reserved data: none exists (no
A3 calibration or held-out population has ever been generated).** What had been seen when this note was written:
the reduced rehearsal (throwaway root, n = 100), the deterministic analysis and the exploratory experiment E-A3B of
`docs/M2_5_A3_BIAS_INVESTIGATION.md` (all exploratory, never evidence for a criterion). The revision is therefore
prospective with respect to binding data and post hoc with respect to those exploratory data; section 4 says which
choices could have been influenced by them.

Owner instruction (OWNER-029): "Do not run the five-hour binding experiment yet. The identified bias in the
standardised error must be addressed through a justified, pre-registered revision. Distinguish estimator bias from
bias introduced by estimating the standard error from the same capture. Validate the revised method before
spending reserved binding roots."

Sections 1 to 4 were committed before any code of this round. The numbers in sections 1 to 3 come from the exact law
of section 1.1 by the quadrature of the round-10 analysis (`scripts/m2_5/a3_bias_analysis.py`, method A), extended
ad hoc for this note; the script that reproduces them (`scripts/m2_5/a3_revision5_analysis.py`) is committed after
this note, and any difference from the numbers printed here is reported in section 6.

## 1. Two different effects

### 1.1 Model and notation (R4-5; as in the investigation, section 2.1)

Coherent capture, additive zero-mean white noise of variance σ², u = σ²/N. Counted bins C (band without DC and the
fundamental, weight W_C), tested bins T (orders 2..K, weight w_T = 2(K − 1)), noise bins C∖T (weight D = W_C − w_T).
One-sided bin powers P_b. q = the power that the **noise-free** capture leaves in the noise bins (harmonics above K
and aliases that do not land on a tested bin). Truth P_h = the noise-free power in T. λ = P_h/u = SNR·W_C.

- û = Σ_noise P_b / D, P̂_h = Σ_T P_b − w_T·û, d = (P̂_h − P_h)/u.
- Gaussian noise: X = Σ_T P_b/u ~ non-central χ²(w_T, λ); Y = Σ_noise P_b/u ~ non-central χ²(D, q/u); X and Y
  independent; s = Y/D = û/u.
- Analyser: SE/u = s·sqrt(c₀ + 4·max(X/s − w_T, 0)), c₀ = 2w_T + 2w_T²/D; interval P̂_h ± z·SE, z = Φ⁻¹(0.975).
- V = 2w_T + 4λ (variance of X), V_c = V + 2w_T²/D, SE₀ = u·sqrt(V_c) (the true standard error for q = 0).

### 1.2 Effect (i): bias of the estimator P̂_h

For **any** zero-mean white noise (Gaussian or not; only E|noise DFT bin|² = σ²/N per unit weight is used):
E[Σ_T P_b] = P_h + u·w_T and E[û] = u + q/D, hence

> **E[P̂_h] − P_h = −q·w_T/D, exactly.** It is zero when the noise-free capture has no power in the noise bins.

It does not depend on σ, so it is not a "low-SNR bias": in standard-error units it *shrinks* as the noise grows.
P̂_h is linear in bin powers; no amplitude is estimated, so there is no Rician term. Per fixture: P-a3 (degree 3,
K = 3): q = 0 (10⁻²⁸ P_h, rounding), bias 0. tanh (K = 31): q = 1.5·10⁻¹⁹ P_h, bias 0 for every purpose. Clip
(K = 41): q = 6.7·10⁻⁵ P_h (orders 43, 45, … and their aliases), bias −4·10⁻⁷ P_h = −7.3·10⁻⁵ SE₀ at SNR 10,
−2.3·10⁻⁵ SE₀ at SNR 1, −7·10⁻⁶ SE₀ at SNR 0.1. That clip bias is real, a property of asking for K = 41 on a device
with content above order 41, and 400 times below what n = 2000 can resolve (√2000 · 7.3·10⁻⁵ = 0.003).

Variance (Gaussian): Var(P̂_h)/u² = V + w_T²·Var(s) = V_c (+ 4w_T²q/(uD²), below 10⁻⁹ relative here).

### 1.3 Effect (ii): the expectation of a ratio whose denominator contains the numerator

e = (P̂_h − P_h)/SE with SE computed from the same capture. General statement (delta method): for e = d/√V̂ with
E d = 0, Var d = V_c and V̂ = V_c + η,

> E[e] = −Cov(d, V̂)/(2 V_c^(3/2)) + third-order terms.

**A non-zero E[e] needs no bias of the estimator: it needs only a covariance between the error and the squared
standard error.** Here V̂/u² = s²c₀ + 4s(X − w_T s). With s = 1: V̂ = V_c + 4d, Cov(d, V̂) = 4V, so

- first order: **E[e] ≈ −2V/V_c^(3/2) ≈ −1/√λ = −1/sqrt(SNR·W_C)** (λ ≫ w_T);
- second order (terms to d⁴; κ₃ = 8(w_T + 3λ)): −2V/V_c^(3/2) + (6κ₃/V_c² − 60V²/V_c³)/√V_c;
- the randomness of s changes Cov(d, V̂) by the relative amount −w_T/(2D) + O(1/D) (0.3 % for K = 41, N = 2¹⁴);
- sd(e) = 1 + O(1/λ); skewness of e ≈ −3/√λ (the skewness of d is +3/√λ; dividing by the same-capture SE reverses it).

**Range of validity.** The expansion variable is 4d/V_c, of standard deviation ε = 4√V/V_c ≈ 2/√λ. The series is
useful for ε ≲ 0.2 (λ = SNR·W_C ≳ 100) and the first-order term is then accurate to a relative O(1/λ). In the A3(a, b)
families λ runs from 1364 (SNR 0.1, N = 2¹⁴, W_C = 13 638) to 545 560 (SNR 10, N = 2¹⁶, W_C = 54 556): ε from 0.054
to 0.0027; the first-order value differs from the exact one (two independent quadratures) by 0.2 % at λ = 1364 and
less elsewhere. It is **not** valid for λ ≲ w_T (the clamp max(·, 0) is then active and SE no longer follows P̂_h);
that is the regime of the A3(c) null families, which do not use e. Exact values: −0.0271 (SNR 0.1, 2¹⁴), −0.0135
(SNR 0.1, 2¹⁶), −0.0086, −0.0043 (SNR 1), −0.0027, −0.0014 (SNR 10); device and K change the fourth decimal only.

### 1.4 Which criterion tests what, and which effect touches which

| | Quantity tested | Effect (i), estimator bias | Effect (ii), same-capture SE |
|---|---|---|---|
| A3(a) | P(\|e\| ≤ z): the coverage of the interval users see; the **only** A3 test of the *size* of the production SE | enters at second order (a bias b·SE₀ lowers coverage by about z·φ(z)·b² = 0.11 b²) | second order: exact coverage 0.9494 to 0.9501 against 0.95; the acceptance region 1870–1928 is met with probability 0.9973 per family, 0.956 for 18 (pre-registered 0.957) |
| A3(b), R4-5 | E[e] = 0 by a one-sample t over n captures. Intended (§6 A3 item 3): "excludes a systematic noise over- or under-subtraction", i.e. effect (i) | first order: a bias b·SE₀ shifts t by √n·b | **first order: shifts t by −sqrt(n/(SNR·W_C)), −1.21 at n = 2000 in the worst families**. The pass probability of a conforming implementation falls from 0.975 to 0.900 per phase |
| A3(c) | rate of `valid` at P_h = 0 | — | — (does not use e) |

So A3(b) was written to test (i) and its statistic also responds to (ii), which is not a defect of the estimator
or of the interval. Effect (ii) is the only reason for this revision.

**A fact that decides much of section 2: the t statistic of A3(b) cannot see the size of the standard error.** If
the analyser's SE is wrong by a constant factor c (SE′ = c·SE), every e is divided by c, and so are mean(e) and
sd(e): t = mean(e)/(sd(e)/√n) is **unchanged, exactly**. This holds for the R4-5 statistic and for every variant
that divides a mean by its own sample standard deviation. A3(b) therefore never had power against a misstated
standard error, in any revision; that power is in A3(a) and nowhere else. "A3(b) exercises the production SE" is
true only in the sense that the SE is read; a 10 % or a 50 % error of its size passes A3(b) with probability 0.975.

## 2. Candidate revisions

Common to all: n = 2000 per family, 18 families, |statistic| ≤ 3.2, the reserved A3 roots, A3(a) and A3(c)
unchanged. "Null" = a conforming implementation under the model of 1.1. Pass probabilities are for one phase.
"SE ×c" = the analyser's SE multiplied by c in all 18 families (interval P̂_h ± z·c·SE); the power quoted against
it is that of the revised A3 as a whole and, in brackets, that of the A3(b) variant alone.

| Candidate | What its A3(b) tests | Uses the production SE? | Null law of the statistic | P(A3(b) passes all 18) | Power of the A3(b) variant against SE ×0.95 / ×1.05 / ×0.90 / ×1.10 |
|---|---|---|---|---|---|
| R4-5 as registered | E[e] = 0, false for a conforming implementation | yes | non-central t, shift −1.21 … −0.06 | **0.900** | none (invariant) |
| R5-1: centre on 18 tabulated μ_f | E[e] = μ_f: effect (i) *and* that the covariance of error and SE has the modelled value | yes | t₁₉₉₉ if the Gaussian white model holds exactly | 0.975 | 0.0014 per family (the only change is the shift (1 − c)·μ_f·√n ≤ 0.12): nil |
| R5-1′: divide by the generator-side SE₀ | E[P̂_h] = P_h: effect (i) alone | **no** | t₁₉₉₉ (iid, mean exactly 0) | 0.975 | none (SE not read) |
| R5-L: e_L = (ln P̂_h − ln P_h)·P̂_h/SE | E[e_L] ≈ 0: the −1/√λ of the ratio is cancelled by the −V/(2λ²) of the logarithm | yes (delta-method SE of ln P̂_h) | approximately t₁₉₉₉; exact mean +5·10⁻⁸ … +9·10⁻⁴ (largest for K = 41 at SNR 0.1: c₀/(4λ^(3/2))) | 0.975 | none (invariant) |
| R5-P: exact pivot F = (Σ_T P_b/w_T)/û ~ non-central F(w_T, D, λ), probability-integral transform | the whole joint law of (X, s) | **no** | uniform, if the noise is Gaussian and white | 0.975 by construction | none (SE not read) |
| **R5-2: cross-capture standardisation** e×_i = (P̂_h,i − P_h)/SE_j, j the next capture of the same family | E[P̂_h] = P_h: effect (i) alone, **exactly and for any noise law** | **yes** (every production SE of the family is a denominator once) | t₁₉₉₉ to the accuracy of the normal limit; mean exactly 0 (clip: −7·10⁻⁵, the real bias of 1.2); sd 1.0000 to 1.0015 | **0.975** | none (invariant) |

Power of **A3(a)** (unchanged in every candidate; exact coverage under the model, binomial n = 2000, region
1870–1928):

| | SE ×0.90 | SE ×0.95 | conforming | SE ×1.05 | SE ×1.10 |
|---|---|---|---|---|---|
| coverage of one capture | 0.9217–0.9224 | 0.9368–0.9375 | 0.9494–0.9501 | 0.9599–0.9605 | 0.9684–0.9690 |
| P(family rejected) | 0.983–0.987 | 0.304–0.346 | 0.0024–0.0027 | 0.158–0.194 | 0.854–0.886 |
| P(at least one of 18 rejected) | 1.0000 | 0.9990 | 0.044 | 0.974 | 1.0000 |

Power of the A3(b) variants against a real estimator bias b·SE₀ (the purpose of A3(b)): R5-1, R5-1′, R5-L and R5-2
all have the R2-3 values to the third decimal: 0.17 / 0.56 / 0.90 per family at b = 0.05 / 0.075 / 0.1 (for R5-2:
0.167 / 0.559 / 0.897 in the worst family, where sd(e×) = 1.0015).

### 2.1 Assessment (on justification)

- **R5-1 (tabulated centring).** It repairs the type-I error, but the 18 constants are computed from a model of
  the production formula itself (the plug-in SE under Gaussian white noise). The criterion then asserts "the
  analyser behaves as its own formula predicts", which is close to using production as its own reference, and its
  null is exact only for Gaussian noise. It mixes (i) and (ii) again instead of separating them, which is what the
  owner asked for. It keeps the production SE in the statistic, but section 1.4 shows that this buys no power.
- **R5-1′ (generator-side SE₀).** Clean and exact for (i). It removes the production SE from A3(b) altogether;
  SE₀ also contains the variance formula 2w_T + 4λ + 2w_T²/D, the same expression the analyser uses, although only
  as a fixed scale (any positive constant gives the same t). It is the candidate to fall back on if R5-2 is refused.
- **R5-L (logarithm).** A variance-related transform does help: for g = P^a the expectation is −a/√λ, so a = 1 gives
  −1/√λ, a = ½ (the variance-stabilising square root) −1/(2√λ) and a → 0 (logarithm) 0 to first order. But the
  cancellation is approximate (residual up to +9·10⁻⁴ here, growing with K), it exists only for λ ≫ w_T, and it
  fails when P̂_h ≤ 0. It replaces one model-dependent expectation by a smaller one. Not recommended.
- **R5-P (exact pivot).** Exact and powerful as a test of the noise model, but it tests the law of the bin sums, not
  the reported value and interval; it would reject a perfectly usable analyser on non-Gaussian noise and says
  nothing about the SE. It belongs to a fixture check, not to A3(b). Not recommended.
- **Split-capture SE.** Estimating the SE from one half of a capture and P̂_h from the other half would make them
  independent, but neither half is the production measurement (N/2 samples, 37 and 101 cycles are odd, so a half is
  not coherent). Rejected. The idea survives in R5-2: independence is obtained from a *different capture of the same
  family*, and both the estimate and the SE are exactly what production returns.
- **R5-2 (cross-capture standardisation).** E[e×_i] = E[P̂_h,i − P_h]·E[1/SE_j] because captures i and j are
  independent; E[1/SE] is finite and positive (SE ≥ û·√c₀ > 0). So **E[e×] = 0 if and only if E[P̂_h] = P_h**: no
  Gaussian assumption, no expansion, no tabulated constant, no dependence on SNR or W_C. Effect (ii) is removed by
  construction, which is the distinction the owner asked for, and the statistic is still built from the two numbers
  the user sees. The e×_i are identically distributed and pairwise uncorrelated (E[e×_i e×_k] contains the factor
  E[d_i] = 0 for i ≠ k), so Var(mean) = Var(e×)/n exactly; they are 1-dependent, not independent, so "t₁₉₉₉" is the
  normal limit for a 1-dependent sequence (skewness of e× ≈ +3/√λ ≤ 0.08 moves E[t] by less than 0.001).
  Weakness, stated plainly: like every t-type candidate it has **no power against a misstated SE**, and it reads the
  SE only as a weight that varies by 0.3 % to 2.8 % between captures, so in practice it is R5-1′ with a
  production-supplied scale; a non-finite, zero or negative SE would break it (t undefined → fail), which R5-1′
  would not notice.

## 3. Recommendation

**R5-2 for A3(b); A3(a) and A3(c) unchanged; the R4-5 statistic still computed and reported, not judged.**

1. A3(b) becomes what its justification always said: a test of effect (i), exact under the null for any noise law.
2. The production SE is tested where it can be tested, in A3(a), with the power of the table above: a 10 %
   misstatement is rejected in one family with probability 0.85 to 0.99; a 5 % misstatement with 0.16 to 0.35 per
   family and 0.97 to 0.999 when it is common to the 18 families (a wrong formula or a wrong degree-of-freedom count
   is common to all; a fault confined to one family at the 5 % level would mostly pass). **This is the stated power
   of the revised method against an SE misstatement; it is unchanged from Revision 4, because A3(b) never
   contributed to it.**
3. Pass probability of a conforming implementation, one phase: A3(a) 0.956, A3(b) 0.975, A3(c) 0.957 (Revision 4
   assumed these; with the R4-5 statistic A3(b) was 0.900).
4. Recorded without a rule (descriptive): sd(e) of the same-capture standardised errors per family (expected 1.000
   to 1.002). It is the most sensitive single-family indicator of a misstated SE (see [open] 2).

### What remains [open] for the independent reviewer

1. **Adopt R5-2, or R5-1′, or R5-1, or keep R4-5 and accept 0.900.** R5-2 and R5-1′ test the same hypothesis with
   the same power; R5-2 keeps the production SE in the statistic at the price of a pairing rule.
2. **Whether to add a dispersion rule for the SE.** A two-sided test of sd(e) (limits about 0.951 to 1.052 at
   n = 2000 for a family-wise 0.025 over 18 families) would reject a 5 % misstatement in a *single* family with
   probability 0.45 to 0.51 (A3(a): 0.16 to 0.35) and a 10 % one with 0.998. It is **not** added here: it is a new
   criterion with its own type-I budget (it would lower the pass probability of a conforming implementation by
   0.025 per phase), the owner asked for the bias to be addressed, not for a new test, and its null relies on
   sd(e) = 1 + O(1/λ) from the Gaussian model. The harness records sd(e) so that the reviewer's decision costs no
   new run.
3. **The pairing rule** (next capture in draw order, the last with the first, over the captures that returned an
   interval). Any fixed derangement gives the same null; this one is the simplest to state and to audit.
4. **Whether the clip families' real bias −q·w_T/D (≤ 7.3·10⁻⁵ SE₀) needs a statement in the fixture table.** It
   changes no probability above in the fourth decimal.
5. The gating note of R4-7 (A8 unevaluated) is untouched by this revision and stays open.

### What could have been influenced by exploratory data

The form of the revision was chosen after E-A3B showed that the R4-5 statistic is centred off zero. The threshold
3.2, n, the families, the seeds and the regions of A3(a) and A3(c) are those of Revisions 2 and 4 and were fixed
before any A3 capture existed. R5-2 has no free parameter: nothing in it was, or could be, tuned on data. The
exploratory captures of E-A3B are not reused in the validation of section 5 (new roots).

## 4. Text proposed for the pre-registration

The Revision 5 section is appended to `docs/M2_5_PREREGISTRATION.md` in the commit that follows this note (Revision 4
and everything above it byte-identical). Its SHA-256 is recorded in section 6 of this note.

## 5. Pre-registration of the exploratory validation experiment E-A3R5 (committed before its script)

Exploratory; never evidence for a criterion; no reserved root. It validates the *method* of Revision 5 (frozen
section, SHA-256 in section 6, committed at 448cafc; harness at 9a9ab86) before any reserved root is spent.

- **Labels and roots.** "DSP-LAB M2.5 A3 Revision 5 validation exploratory experiment E-A3R5 (round 11)" →
  int(sha256(label)[:16], 16) mod 2⁶³ = **3256987080092290939**. Pilot, timing and equality only (prints no
  statistic): "DSP-LAB M2.5 A3 Revision 5 E-A3R5 pilot (throwaway, timing only)" → **1187236936843757767**. Neither
  number occurred in the repository before this round (`git grep`), so neither is a spent or reserved root of
  `docs/MATHEMATICAL_CONTRACTS.md` (rounds 2 to 10), of the two pre-registrations or of the two harnesses; both are
  now in `SPENT_ROOTS` of both harnesses, so no other run can use them.
- **Captures.** Families of the binding harness (its `prepare`), stream = child i of `SeedSequence(root).spawn(4)`,
  captures drawn in order and cut into consecutive **blocks of 2000** (one block = one binding family at full
  size):

  | i | Device | N | SNR | blocks B | captures | first captures also measured by production |
  |---|---|---|---|---|---|---|
  | 0 | P-a3 | 2¹⁴ | 0.1 | 150 | 300 000 | 2000 |
  | 1 | tanh | 2¹⁴ | 0.1 | 75 | 150 000 | 300 |
  | 2 | clip | 2¹⁴ | 10 | 75 | 150 000 | 200 |
  | 3 | P-a3 | 2¹⁶ | 0.1 | 30 | 60 000 | 300 |

  Cells 0, 1, 3: the largest effect (ii); cell 1 is the rehearsal's cell; cell 2 has the largest real estimator
  bias (−7.3·10⁻⁵ SE₀) and K = 41.
- **Replica.** As in E-A3B, `p_harmonic`, `standard_error` and here also the interval's `low` and `high` are
  recomputed in the script with the production arithmetic and must equal production **exactly, as floats**, on
  every capture that production also measures. If any differs or the analyser raises, the outcome is
  **INVALID (replica)** and nothing is claimed.
- **Per block.** `a3_bias_statistics` of the harness (the code the binding run uses) gives t× and the R4-5 t.
  Covered count for SE factor c ∈ {0.90, 0.95, 1, 1.05, 1.10}: P̂_h − z·c·SE ≤ P_h ≤ P̂_h + z·c·SE (c = 1: the
  interval as returned); A3(a) rejects the block iff the count is outside 1870–1928. Planted estimator bias
  b ∈ {0.05, 0.075, 0.1}: t× of d_i + b·SE₀ with the SE unchanged.
- **Stated values** (exact law; `results/m2.5/a3_revision5/analytic.json`, commit 2de17b6), per cell 0 / 1 / 2 / 3:
  P(|t×| > 3.2) = 0.00140; P(|t×| > 1.96) = 0.0501; coverage of one capture and P(A3(a) rejects) for each c from
  the fields `coverage_by_se_factor` and `p_A3a_rejects_by_se_factor` (c = 0.95: 0.346 / 0.345 / 0.305 / 0.318;
  c = 1.05: 0.158 / 0.159 / 0.193 / 0.182; c = 0.90: 0.983–0.987; c = 1.10: 0.854–0.886; c = 1: 0.0024–0.0027);
  P(|t×| > 3.2) under bias b: 0.167–0.168 / 0.560–0.561 / 0.898 (`p_abs_t_cross_above_3.2_by_bias`).
- **Checks** (M = 70; overall α = 0.01, Bonferroni: each at level 1 − α/M; z_c = 3.803; "CP" = the exact two-sided
  Clopper–Pearson interval at that level must contain the stated value):
  1. (2) cells 0 and 1: pooled same-capture z₀ = mean(e)/(sd(e)/√n) < −z_c (expected −14.8 and −10.4): effect (ii)
     is present in these captures;
  2. (4) every cell: pooled |z×| ≤ z_c, e× paired within blocks: effect (ii) is absent from the revised statistic;
  3. (12) every cell: CP of the block rate of |t×| > 3.2; CP of the block rate of |t×| > 1.96; the mean of the B
     block values of t× is zero by a one-sample Student test at the same level (B − 1 degrees of freedom);
  4. (8) every cell, c = 1: CP of the pooled coverage (all captures); CP of the block rate of A3(a) rejections;
  5. (32) every cell, each c ≠ 1: the same two CP checks against the stated coverage and the stated power;
  6. (12) every cell, each b: CP of the block rate of |t×| > 3.2 against the stated power.
- **Outcome rule.** **VALIDATED** iff the replica is valid and all 70 checks hold; otherwise **NOT VALIDATED**, with
  the failed checks listed; recorded as it comes, one run. A correct method is declared NOT VALIDATED with
  probability ≤ 0.01.
- **What the checks can and cannot show** (computed before the run). Sharp: the pooled checks (coverage resolved to
  about ±0.002 at this level; a mean of e× of ±0.007 in cell 0) and check 3's block mean (the R4-5 statistic put
  through it would give z = −1.21·√150 = −14.8 in cell 0). The A3(a) power follows from the per-capture coverage by
  the binomial law, so check 5's pooled part validates it to the third decimal. Coarse: the block rates (B ≤ 150:
  a CP half-width of 0.15 to 0.3 at this level; the rate 0.0014 cannot be distinguished from 0.02 with 150
  blocks). Not shown: anything about noise that is not white and Gaussian; the null families of A3(c). The checks
  share captures and are dependent; Bonferroni does not need independence. That t× is unchanged by c is an
  algebraic identity, tested in `tests/analytic/test_m2_5_revision5.py`; the experiment records max |Δt×|.
- **Recorded, descriptive:** block statistics of the R4-5 t (mean, rate above 3.2); sd(e) per block and its rates
  outside 0.951–1.052 for each c; counts of captures; run times.
- **Size and run time.** Replica cost in E-A3B: about 0.6 ms per capture at N = 2¹⁴; estimated 2.6 ms at 2¹⁶:
  600 000 · 0.6 ms + 60 000 · 2.6 ms ≈ 8.6 min, plus about 2 min of production cross-checks: about 11 min on a free
  core, limit 20 min. A pilot at 1/50 size on the pilot root prints run times and the equality check only. If it
  predicts more than 16 min, every B is multiplied by one common factor (rounded down) in an amendment committed
  before the run; M, the levels and the rule do not change.
- **Run.** Once, on a clean committed tree; the result is committed whatever it is.

## 6. Record

- **Frozen Revision 5 section** of `docs/M2_5_PREREGISTRATION.md` (from the line `## Revision 5 (A3(b) statistic, …`
  through the line `<!-- end of Revision 5 -->`, CRLF replaced by LF): SHA-256
  `ec030888ab20630070e6b1da8aef63c46831c1e6f207c981b1e577d7bc095542`, committed at 448cafc. What precedes it is the
  Revision 4 file of commit d7b8737 (SHA-256 `97281ce355fbf36228fb52e0953aebc16ea311c3d2f2c9b788d8d163e8c37afc`)
  plus one empty line. Both hashes are checked by `tests/analytic/test_m2_5_revision5.py`.
- **Numbers of sections 1 to 3 against the committed analysis** (`results/m2.5/a3_revision5/analytic.json`, 2de17b6;
  one dry run to a scratch file gave the identical file). All reproduce, with one difference in the third decimal:
  the power of t× against a bias b·SE₀ in the worst family is 0.167 / 0.560 / 0.898 (the note's 0.167 / 0.559 /
  0.897 divided b by sd(e×) instead of using E[1/SE]). Nothing in the frozen section is affected.
- **Harness.** `scripts/m2_5/binding_evaluation.py`: `cross_standardised`, `a3_bias_statistics`; A3(b) judged on
  `t_cross`; `t`, `mean_standardised_error`, `sd_standardised_error` reported. The draws are unchanged (same
  streams, same order). Nothing under `src/` changed. No freeze record exists; the harness is frozen after review.

## 7. Result of E-A3R5 (run once; recorded as it came)

`results/m2.5/a3_revision5/E-A3R5_3256987080092290939.json`, clean tree 527071c, 867 s (14.5 min; the pilot on root
1187236936843757767 predicted 15.1 min, below the 16-minute amendment limit, so the sizes of section 5 were used
unchanged). Replica equal to production, as floats, in all four numbers on all 2800 captures measured by both; no
analyser error; 660 000 captures, 330 blocks of 2000.

**Outcome by the pre-registered rule: VALIDATED: 70 of 70 checks hold.**

| Cell | pooled z₀ (R4-5 e) | pooled z× | blocks with \|t×\| > 3.2 / > 1.96 | mean of block t× (sd) | blocks with \|t\| of R4-5 > 3.2 (mean t; expected) |
|---|---|---|---|---|---|
| P-a3, 2¹⁴, SNR 0.1 (150) | **−16.3** | −1.47 | 0 / 6 | −0.117 (1.018) | 4 (−1.33; −1.21) |
| tanh, 2¹⁴, SNR 0.1 (75) | **−10.0** | +0.37 | 0 / 4 | +0.042 (1.016) | 1 (−1.15; −1.20) |
| clip, 2¹⁴, SNR 10 (75) | (−0.97) | +0.07 | 0 / 2 | +0.006 (0.980) | 0 (−0.11; −0.12) |
| P-a3, 2¹⁶, SNR 0.1 (30) | (−3.4) | −0.10 | 0 / 1 | −0.016 (0.940) | 0 (−0.62; −0.61) |

Planted misstatement of the standard error (interval P̂_h ± z·c·SE), observed against stated:

| Cell | coverage ×0.90 | ×0.95 | ×1 | ×1.05 | ×1.10 | A3(a) rejects ×0.90 | ×0.95 | ×1 | ×1.05 | ×1.10 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0.9214 / 0.9217 | 0.9364 / 0.9368 | 0.9493 / 0.9494 | 0.9597 / 0.9599 | 0.9682 / 0.9684 | 148/150 (0.987) | 56 (0.373 / 0.346) | 0 (0.003) | 27 (0.180 / 0.158) | 123 (0.820 / 0.854) |
| 1 | 0.9215 / 0.9217 | 0.9361 / 0.9368 | 0.9490 / 0.9495 | 0.9592 / 0.9599 | 0.9680 / 0.9684 | 75/75 (0.987) | 28 (0.373 / 0.345) | 0 | 9 (0.120 / 0.159) | 61 (0.813 / 0.854) |
| 2 | 0.9228 / 0.9223 | 0.9377 / 0.9375 | 0.9502 / 0.9501 | 0.9606 / 0.9604 | 0.9688 / 0.9689 | 75/75 (0.983) | 19 (0.253 / 0.305) | 0 | 16 (0.213 / 0.193) | 66 (0.880 / 0.885) |
| 3 | 0.9204 / 0.9221 | 0.9356 / 0.9373 | 0.9493 / 0.9499 | 0.9597 / 0.9603 | 0.9688 / 0.9688 | 30/30 (0.984) | 13 (0.433 / 0.318) | 0 | 2 (0.067 / 0.182) | 28 (0.933 / 0.877) |

Planted estimator bias b·SE₀, blocks with |t×| > 3.2 (stated 0.168 / 0.561 / 0.898): cell 0: 25, 80, 129 of 150
(0.167, 0.533, 0.860); cell 1: 11, 45, 66 of 75; cell 2: 12, 43, 68 of 75; cell 3: 5, 17, 27 of 30.

What this shows, and its limits (as registered in section 5):

1. Effect (ii) is in these captures (z₀ = −16.3 and −10.0; mean e −0.0298 and −0.0259 against the exact −0.0271 and
   −0.0268) and is absent from t× (|z×| ≤ 1.47 in 660 000 captures; block means of t× within 1.4 standard errors of
   0, block sd 0.94 to 1.02). On the same blocks the R4-5 statistic exceeded 3.2 in 5 of 225 SNR 0.1, N = 2¹⁴ blocks
   (expected 5.2 from the exact model, 0.3 if it were centred); t× in 0 of 330 (expected 0.46).
2. The stated coverage under a misstated SE holds to the third decimal in the two large cells, so the stated A3(a)
   powers (a binomial consequence) are validated at that resolution; the observed block rejection rates agree
   within their (wide) intervals. **A 5 % misstatement was detected in one family in 116 of 330 blocks (too small)
   and 54 of 330 (too large); a 10 % one in 328 and 278 of 330.** That is the modest single-family power stated in
   section 3, not a stronger one.
3. t× changed by at most 1.4·10⁻¹⁵ under any c: A3(b) does not test the size of the SE, as stated.
4. Descriptive, no rule: sd(e) per block 0.956 to 1.054; outside 0.951–1.052 in 2 of 330 conforming blocks, in
   175 / 149 of 330 at c = 0.95 / 1.05 and in 330 / 328 at c = 0.90 / 1.10 (the dispersion rule of [open] 2 would
   roughly double the single-family power at 5 %; the two conforming exceedances, 0.6 %, are above its nominal
   0.14 %, which the reviewer should weigh: the fixed limits were rounded and sd(e) is 1.002, not 1, at SNR 0.1).
5. Not shown: non-Gaussian or coloured noise; the A3(c) families; the block-level rate 0.0014 itself (330 blocks
   cannot resolve it). Most captures went through the in-script replica, equal to production on the 2800
   cross-checked ones.

Honest notes. One run of the experiment; one pilot (timing and equality only). Before the pilot, the analysis
function of the script was exercised once on 300 000 synthetic draws from the chi-square model of section 1.1 (no
capture, generator seeded with the harness test root 4075218614699075053, cell-0 parameters) to check that it runs
and yields 18 checks; its numbers are not used anywhere.

## 8. Measured cost of one A3 phase unit (frozen code unchanged)

`scripts/m2_5/a3_phase_timing.py` → `results/m2.5/a3_revision5/A3_phase_timing_3220195012613365584.json` (timing
only, no statistic; label "DSP-LAB M2.5 A3 phase unit timing (throwaway, timing only, round 11)"). One phase unit =
one capture of each of the 24 A3 families through the harness's `trial` (12 captures timed per N = 2¹⁴ family, 6
per N = 2¹⁶ family). One worker; the 2 CPUs were shared (load average 2.7 before, 3.5 after).

| | per unit | one phase (2000 units + gate + preparation) |
|---|---|---|
| mean of the timed captures | **10.4 s** | **5.8 h** |
| median | 10.5 s | 5.9 h |
| fastest capture of each family | 8.8 s | 4.9 h |
| rehearsal 2 of round 9 (n = 100, less loaded machine) | 4.5 s | 2.5 h |

The deterministic gate took 47 s. Of the 10.4 s, the six clip families take 5.7 s and the six tanh families 4.3 s;
the two clip and tanh families at N = 2¹⁶ and SNR 0.1 alone take 3.2 s. Restated run time of the A3 binding
experiment (two phases): **about 11.6 h with one worker on a machine loaded as today; 5 h is the figure for a free
core (rehearsal), not reproduced today**; `--jobs 2` on two free cores halves the wall time. Revision 5 adds no
measurable cost (one division per capture). The line-fit cache in `analysis/lines.py` (round-10 [open]) is the only
way to shorten it and is not part of this revision.
