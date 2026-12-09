# M2.4 trusted-detection gate: statistical power and open review questions (round 12)

| | |
|---|---|
| Authority | OWNER-030: "Retain the existing AC-RS-7 acceptance criterion. Investigate the limited statistical power of the candidate trusted-detection gate. Resolve outstanding scientific review questions before the binding experiment." |
| Status | **Review package. It states options and recommendations and decides nothing.** No criterion, default, configuration, threshold or frozen text changes. AC-RS-7 stays UNEVALUATED. "count ≤ 9 of 2000" and α_T = 0.001 are read, never changed |
| Data | sections 1 to 3: none. Every figure is an exact binomial law or a one-dimensional quadrature, computed by `scripts/m2_4/trusted_gate_power.py` (no random number, no root) and re-derived by direct summation in `tests/analytic/test_m2_4_trusted_gate_power.py`. Section 4 uses the committed E-T1 record only, unless it says otherwise |
| Reads with | `docs/M2_4_TRUSTED_DETECTION_GATE.md` (the note), `docs/M2_4_PREREGISTRATION.md` Revision 5 (draft, hashed; not edited here) |

Notation: p is the true probability that one null capture is a trusted capture; π₀ = 0.00099940 is its design value
(mean over the six families, note section 2); "ratio" is p/π₀.

## 1. How loose the retained criterion is

AC-RS-7: per family, K ~ Bin(2000, p); PASS iff K ≤ 9. At the design rate the expected count is 2.0.

| p | expected count | P(family passes) | P(all six pass), all six at p | P(criterion fails), one family at p and five at α_T |
|---|---|---|---|---|
| 0.5 α_T = 0.0005 | 1 | 0.99999989 | 0.99999934 | 0.00023 |
| α_T = 0.001 | 2 | 0.9999542 | 0.999725 | 0.00027 |
| 2 α_T = 0.002 | 4 | **0.9919** | **0.9526** | 0.0083 |
| 3 α_T = 0.003 | 6 | **0.9164** | 0.5922 | 0.084 |
| 5 α_T = 0.005 | 10 | 0.4576 | 0.0092 | 0.542 |
| 10 α_T = 0.010 | 20 | 0.0048 | 1.3 × 10⁻¹⁴ | 0.9952 |

| The criterion fails with probability | one family, at p = | any of six, all six at p = |
|---|---|---|
| 0.50 | 0.00483 (4.8 α_T) | 0.00317 (3.2 α_T) |
| 0.80 | 0.00625 (6.3 α_T) | 0.00380 (3.8 α_T) |
| 0.95 | 0.00784 (7.8 α_T) | 0.00443 (4.4 α_T) |

**Plainly:**
- The retained criterion is a test of "the trusted false-report rate is below 1 %" (R2-4: size 0.0048 at 0.01). It
  is **not** a test that the rate is α_T. The limit 9 is 4.5 times the expected count.
- It **can** detect: a missing gate or a gate at ten times the level (0.995 per family); a rate of 0.5 % or more
  in one family with probability one half or better; a rate of 0.44 % in all six families with probability 0.95.
- It **cannot** detect: a doubled rate (a family passes with probability 0.992; all six with 0.953); a tripled rate
  in one family (passes with 0.916). A gate whose per-capture level is wrong by a factor of 2 to 3 in one family,
  or by a factor of 2 in all, passes AC-RS-7 nearly always.
- So AC-RS-7 with the gate protects the consumer at 1 % and says almost nothing about whether α_T = 0.001 is met.
  Whether the stated level is met is the question of the gate validation (section 2), which is a different check
  from the criterion and is not required by its text.

## 2. Power of the gate validation (the E-T1 kind of check)

Null captures, K ~ Bin(n, p), H₀: p = π₀. "Two-sided 0.01" is the central 99 % band E-T1 used; one-sided tests
reject for K ≥ c with the smallest c of exact level at most the stated one. Minutes are n × 69.1 ms, the measured
E-T1 rate (968 s for 14 000 captures at a load average near 4; a probe on an idle CPU gave 24 to 50 ms).

| n | expected | band (two-sided 0.01) | c one-sided 0.01 / 0.05 | minutes |
|---|---|---|---|---|
| 2000 (one family) | 2.0 | [0, 6] | 7 / 6 | 2.3 |
| 12 000 (E-T1) | 12.0 | [4, 22] | 22 / 19 | 13.8 |
| 20 000 | 20.0 | [9, 32] | 32 / 29 | 23 |
| 50 000 | 50.0 | [33, 69] | 68 / 63 | 58 |
| 100 000 | 99.9 | [75, 127] | 125 / 118 | 115 |

Power (probability of rejecting) at ratio 1.5 / 2 / 3:

| n | two-sided 0.01 | one-sided 0.005 | one-sided 0.01 | one-sided 0.05 |
|---|---|---|---|---|
| 2000 | 0.033 / 0.110 / 0.393 | 0.033 / 0.110 / 0.393 | 0.033 / 0.110 / 0.393 | 0.084 / 0.214 / 0.554 |
| 12 000 | 0.144 / **0.607** / 0.992 | 0.144 / 0.607 / 0.992 | 0.200 / 0.685 / 0.995 | 0.437 / 0.871 / 0.9993 |
| 20 000 | 0.314 / 0.884 / 0.99995 | 0.314 / 0.884 / 0.99995 | 0.380 / 0.914 / 0.99997 | 0.596 / 0.970 / 1.000 |
| 50 000 | 0.732 / 0.9993 / 1.000 | 0.732 / 0.9993 / 1.000 | 0.804 / 0.9997 / 1.000 | 0.928 / 1.000 / 1.000 |
| 100 000 | 0.969 / 1.000 / 1.000 | 0.969 / 1.000 / 1.000 | 0.983 / 1.000 / 1.000 | 0.997 / 1.000 / 1.000 |

- The two-sided test at 0.01 and the one-sided test at 0.005 have the same upper critical value, so the same power
  against inflation. A two-sided band also detects a rate that is too low (a gate that never trusts): at n = 12 000
  a tenth of the rate is rejected with probability 0.966 (R5-6).
- Smallest n (in thousands) with power 0.80, one-sided 0.01: **5000 for ratio 3, 16 000 for ratio 2, 50 000 for
  ratio 1.5.**
- Per family (n = 2000) a count at α_T has no useful power against anything below a ratio of about 5. **Per-family
  statements about the gate's level are not available at this size**; only pooled ones are.
- E-T1 as run (15 of 12 000): exact 95 % interval of the ratio 0.70 to 2.06. It excludes a ratio of 3 and does not
  exclude 2.

## 3. Options that raise power without touching the count criterion or α_T

For every option: AC-RS-7's quantity, its limit 9, n = 2000 per family and α_T are as retained. The options change
only the **validation of the gate's level**, which Revision 5 currently holds as the exploratory E-T1 (R5-6).

### 3.1 More null captures, one fixed-n count at α_T
- Level: exact (table of section 2). Power: 0.91 at ratio 2 with n = 20 000; 0.80 at ratio 1.5 with n = 50 000.
- Cost: 23 and 58 minutes at the E-T1 rate; about half on an idle CPU.
- Does not show: anything per family; anything outside the six fixtures (white Gaussian noise, ν = 1000, frames
  of 64 and 96, rectangular weights).

### 3.2 Pooling families
- Already used by T1. **Assumption:** the six families share one per-capture rate, or the question asked is about
  their mean rate. The design values differ by 2 × 10⁻⁸ (note section 2), so under the null the assumption holds.
  Under a defect it need not: a defect in one family only (for instance in the planned-absent tests of a 3/2
  fixture) is diluted by six. A ratio of 2 in one family is a pooled ratio of 1.17.
- Does not show: which family is wrong. It is the only way to get power at α_T; state the dilution with it.

### 3.3 Two-stage count at α_T with exact overall level
Stage 1: n₁ = 12 000 null captures, count K₁. Reject (level not met) if K₁ ≥ r₁; otherwise draw n₂ more and reject
iff K₁ + K₂ ≥ r₂. The level is the exact sum over K₁ (`two_stage`; checked by enumeration in the tests). Designs
with the largest power at ratio 2 among those of level ≤ 0.01 (exhaustive search; early acceptance was allowed
and never chosen):

| n₁ + n₂ | r₁ | r₂ | exact level | power at 1.5 / 2 / 3 | expected captures at ratio 1 / 2 | minutes at ratio 1 |
|---|---|---|---|---|---|---|
| 12 000 + 12 000 | 23 | 37 | 0.00988 | 0.466 / **0.958** / 1.000 | 23 964 / 16 712 | 27.6 |
| 12 000 + 24 000 | 23 | 52 | 0.00934 | 0.633 / 0.994 / 1.000 | 35 928 / 21 424 | 41.4 |
| 12 000 + 38 000 | 24 | 68 | 0.00987 | 0.806 / 0.9997 / 1.000 | 49 945 / 30 010 | 57.5 |

- The gain is early stopping when the gate is badly wrong, not a saving under the null: a correct gate needs both
  stages.
- **Both stages must be new captures.** E-T1's 15 of 12 000 is data seen; using it as stage 1 of a rule written
  afterwards would be post hoc.
- Does not show: as 3.1.

### 3.4 The continuous statistic: counts below several thresholds
Per capture, q = m · min p over its m tests (the gate records every p-value, detected or not). Under the null
P(q < a) = π(m, a) exactly (the law of note section 2 with α_T replaced by a): 0.09497 at a = 0.1, 0.009945 at
0.01, 0.0009994 at 0.001. One count per threshold, each against its exact binomial band; the family of thresholds
is Bonferroni-corrected.

What it buys depends entirely on the defect. Three defect models, each sized so that it **doubles** the rate at
α_T (exact given the model; `capture_rate`):

| Defect that doubles the rate at α_T | ratio at a = 0.1 | at 0.01 | at 0.001 |
|---|---|---|---|
| scale: true noise variance 1.073 × the reference's (+0.31 dB) | 1.456 | 1.735 | 2.03 |
| degrees of freedom: the reference really has ν = 121, the p-value uses 1000 | 1.216 | 1.552 | 2.06 |
| contamination: 0.10 % of captures carry a report whatever the noise | 1.010 | 1.100 | 2.00 |

Power of one count at threshold a, two-sided at level 0.001 (so that ten such counts keep a family-wise 0.01):

| Defect | a | n = 2000 | n = 12 000 | n = 50 000 |
|---|---|---|---|---|
| scale | 0.1 | 0.997 | 1.000 | 1.000 |
| scale | 0.01 | 0.357 | 0.9998 | 1.000 |
| scale | 0.001 | 0.023 | 0.396 | 0.996 |
| degrees of freedom | 0.1 | 0.397 | 0.99997 | 1.000 |
| degrees of freedom | 0.01 | 0.154 | 0.982 | 1.000 |
| degrees of freedom | 0.001 | 0.025 | 0.423 | 0.998 |
| contamination | 0.1 | 0.001 | 0.002 | 0.005 |
| contamination | 0.01 | 0.002 | 0.012 | 0.134 |
| contamination | 0.001 | 0.021 | 0.367 | 0.994 |

- Level: exact per count; family-wise by Bonferroni over the thresholds.
- Power: against a defect of the statistic's **law** (scale, degrees of freedom; by the same argument a wrong
  number of tests m) the loose thresholds reach power above 0.98 at n = 12 000, where the count at α_T has 0.4 to
  0.6, and a scale defect is even visible **per family** (0.997 at n = 2000, a = 0.1).
- Cost: none beyond the captures (the p-values exist; the E-T1 record did not store them, so E-T1 cannot be
  re-read this way).
- **Does not show:** a rare discrete anomaly (contamination). Its effect is additive, so it is invisible at loose
  thresholds; only a count at α_T or tighter sees it, with the power of section 2. Nor does it show the law
  *beyond* the smallest threshold with a usable count.

### 3.5 Tail calibration at a looser level, with an extrapolation assumption
The same counts as 3.4, read as a statement about α_T: "the rate at a = 0.01 is as designed, therefore the rate at
0.001 is".
- **Assumption (must be stated with any such claim):** the only way the level can be wrong is through the law of
  the statistic (scale, degrees of freedom, dependence), which acts at every threshold with a ratio that grows
  smoothly towards the tail. Under it, a ratio of 2 at α_T implies at least 1.55 at 0.01 and 1.22 at 0.1 (table
  above), which n = 12 000 detects with probability above 0.98.
- It is false for contamination and for any defect that lives only in the far tail (a non-Gaussian tail of the
  capture noise, a numerical fault at large statistics). So 3.5 alone cannot replace a count at α_T.

### 3.6 Recommendation (for the reviewer; nothing is adopted)
1. **Add the multi-threshold counts of 3.4 to the gate validation** (thresholds 0.1, 0.01, 0.001 on q; pooled
   and, at 0.1, per family). It costs nothing, has power near 1 against every defect of the statistic's law that
   doubles the rate at α_T, and makes the per-family statement possible that a count at α_T cannot make.
2. **Keep one count at α_T and give it the power it lacks: the two-stage design 12 000 + 24 000** (level 0.0093,
   power 0.994 at ratio 2 and 0.63 at ratio 1.5, about 41 minutes at the E-T1 rate) **on new roots.** This is the
   only check that sees a rare discrete anomaly. If 41 minutes is too much, 12 000 + 12 000 (power 0.958 at ratio
   2, 28 minutes).
- Neither touches AC-RS-7. Both belong to a gate-validation statement that the reviewer may want either as an
  exploratory prerequisite of the binding run (as E-T1 is now) or as a registered auxiliary statement of it. That
  placement is a reviewer decision (section 6).
- Not recommended alone: 3.5 (its assumption excludes the defect that matters most for an anomaly detector);
  per-family counts at α_T (no power).
