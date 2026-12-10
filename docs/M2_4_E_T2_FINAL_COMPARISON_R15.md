# M2.4 E-T2: final comparison of the registered design and the per-family options (round 15)

| | |
|---|---|
| Authority | TASK.md round 15, section 11 |
| Status | **For the independent reviewer, then the owner. Nothing is adopted.** E-T2 is not run. Its registration (`docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md` sections 1-12, frozen hash `d3f4e580…`) is unchanged. AC-RS-7 and "count ≤ 9 of 2000" are unchanged. No reserved seed or root is used |
| Computation | `scripts/m2_4/e_t2_final_r15.py`, exact (no capture, no random number, no root, no seed), reusing round 14's checked building blocks. Result `results/research/m2_4/e_t2_final_r15.json`, written once on clean tree `a8d4a83` (18.6 s). Tests M24-ET2-R15-01..06 |
| Labels | **PREREGISTERED** = the frozen registration · **EXPLORATORY** = every option; adopting one is a revision with a new frozen hash, made **before** any run |

## 1. The packages

| Package | Rules | Status |
|---|---|---|
| **Registered** | T2-A (23, 52); law L1-L3; hann H1-H3 | **PREREGISTERED** |
| (24, 52) | as registered, stage-1 threshold 24 | EXPLORATORY |
| A | registered + a scope statement ("pooled level; per family only scale-type law defects") + each family's exact 95 % upper bound reported, not judged | EXPLORATORY (wording only) |
| B | registered + per-family band L3x (q < 0.1 over 6000, 10⁻⁴ each) | EXPLORATORY |
| C | (24, 52) + per-family cap: reject if a family has ≥ 17 trusted of 6000 | EXPLORATORY |
| **P1** | (24, 52) + cap 17 + L3x | EXPLORATORY |
| **P2** | (24, 52) + cap 18 + L3x | EXPLORATORY |

## 2. Exact decision thresholds

| Rule | Threshold (integers) | In |
|---|---|---|
| T2-A stage 1 | reject if K₁ ≥ 23 of 12 000 (24 in the (24, 52) packages) | all |
| T2-A stage 2 | reject if K₁ + K₂ ≥ 52 of 36 000 | all |
| L3 (registered, per family, stage 1, q < 0.1 of 2000) | outside [144, 240] (31-test families), [144, 239] (others) | all |
| L1, L2, H1-H3 | as registered (H1 [147, 257] per bin at p < 0.1; H2 [5, 41] at p < 0.01; H3 ≤ 16 of 6000) | all |
| Cap (per family, both stages, at α_T) | reject if ≥ 17 of 6000 (P2: ≥ 18) | C, P1, P2 |
| L3x (per family, both stages, q < 0.1 of 6000) | outside [484, 660] (31-test families), [483, 660] (others) | B, P1, P2 |

## 3. False rejection (H0: the gate's rate and law exactly as designed)

| Package | T2-A (+ cap), exact joint | Global: union bound with L1-L3 (0.001846) and H1-H3 (0.001323) and the bands | Per family: any rule naming it (registered L3 + cap + L3x) |
|---|---|---|---|
| Registered | 0.009336 | **0.012505** | 2.1 to 2.5 × 10⁻⁴ (L3 only) |
| (24, 52) | 0.008053 | 0.011222 | 2.1 to 2.5 × 10⁻⁴ |
| A | 0.009336 | 0.012505 | 2.1 to 2.5 × 10⁻⁴ |
| B | 0.009336 | 0.013059 | 3.1 to 3.3 × 10⁻⁴ |
| C | 0.008843 | 0.012012 | 3.9 to 4.2 × 10⁻⁴ |
| **P1** | 0.008843 | **0.012567** | 4.8 to 5.1 × 10⁻⁴ |
| **P2** | 0.008292 | **0.012015** | 3.7 to 3.9 × 10⁻⁴ |

- **Combined familywise error** is the global column: the probability that any rule of the package rejects at H0. The
  T2-A and cap part is exact; the rest is a union bound. Round 13's simulation of T2-A with L1-L3 (0.0113 against a
  bound of 0.0112) shows the bound is nearly attained, so it is not loose.
- Per family, the registered design already carries L3; the options add at most 2.6 × 10⁻⁴ a family (P1).

## 4. Power

**Inflation of the rate in all six families (T2-A with the cap):**

| Package | × 1.5 | × 2 |
|---|---|---|
| Registered | 0.6330 | 0.994406 |
| (24, 52), C, P1, P2 | 0.6285 to 0.6313 | 0.99430 to 0.99437 |

**Inflation confined to one family** (any family; the same to 10⁻⁵):

| Package | × 2 | × 3 | × 4 | × 5 |
|---|---|---|---|---|
| Registered, A, B | 0.082 | 0.311 | 0.633 | 0.868 |
| (24, 52) | 0.078 | 0.305 | 0.629 | 0.866 |
| C, P1 | **0.149** | **0.661** | **0.951** | **0.997** |
| P2 | 0.119 | 0.587 | 0.926 | 0.994 |

**One-family defects, each sized to double that family's rate at α_T** (lower bound = the best single rule; the exact
joint is not computed because the bands' q < 0.1 counts contain every q < α_T capture):

| Defect | Registered, A, (24, 52) | B | C | P1 | P2 |
|---|---|---|---|---|---|
| Noise scale (all tests) | 0.984-0.992 | 1.000 | 0.984-0.992 | 1.000 | 1.000 |
| Planned-fit scale (3 families) | 0.51-0.81 | 0.992-1.000 | 0.51-0.81 | 0.992-1.000 | 0.992-1.000 |
| **Reference degrees of freedom** (ν really 121-131) | **0.19-0.26** | **0.83-0.89** | 0.19-0.26 | **0.83-0.89** | **0.83-0.89** |
| Rare anomaly (0.1 % of captures always trusted) | 0.08 | 0.08 | 0.15 | 0.15 | 0.12 |

- Only the L3x band protects one family against a reference-dof defect. Only the cap moves tail-only inflation, and it
  needs × 3 to × 4 to reach 0.66 to 0.95.
- A per-family test of α_T itself (option D, round 14) would need about 20 000 captures a family. It is not proposed.

## 5. Stage-transition rules

As registered (round 14 section 4): stage 1 runs to completion; integrity → ERROR; K₁ ≥ r₁ → FAIL (level); any L or H
rule → FAIL (law / hann); otherwise stage 2; then ERROR, FAIL (level) or PASS. No early acceptance, extension or
repeat. **For the options (exploratory):** the cap and L3x are evaluated once, at the end of stage 2, after the
integrity check, and add one outcome, "FAIL (family: <name>)", naming every family that fails. They are not evaluated
when stage 1 stops the run. Clarifications 4a-4c of round 14 still need the reviewer's answer.

## 6. The hann arm

Unchanged in every package (registered H1-H3, size ≤ 0.001323). It validates the hann **per-test law** per bin, and so
per family. It does **not** validate the hann capture rate at α_T: one family's hann rate doubled is seen with
probability 0.0037 (tripled 0.027, five-fold 0.24). A hann PASS must not be read as "hann meets α_T". Keep it (cost
about 5.4 CPU minutes) or drop it and narrow the scope to rectangular weights: the reviewer's decision.

## 7. Computational expenditure

| | Registered | Every option |
|---|---|---|
| Captures, maximum | 36 000 | 36 000 |
| Expected at H0 | 35 928 | 35 965 for (24, 52) packages |
| Expected at a global doubling | 21 424 | 23 375 for (24, 52) packages |
| CPU minutes at the registered per-capture rates (rectangular) | 26.2 | 26.2 |
| With the hann arm and machine load | 32 to 50 (registered estimate) | the same; the options add no capture |

## 8. Engineering view (provisional; the reviewer decides)

- Without a per-family statement: keep the **registered** design and adopt **A**'s wording, so nobody reads a PASS as
  per-family protection.
- If E-T2 is to support any per-family statement: **P2** keeps the global bound (0.012015) below the registered one and
  protects against reference-dof and planned-fit defects (0.83 and above); **P1** adds tail power (× 3: 0.66 against
  0.59) for a global bound of 0.012567.
- Whichever is chosen is preregistered with a new frozen hash before the run. AC-RS-7 is unchanged and stays
  UNEVALUATED; no reserved seed or root has been spent.

## 9. Decisions

| # | Decision | Who |
|---|---|---|
| 1 | Registered, A, B, C, P1 or P2 | Reviewer |
| 2 | The hann arm: keep (with its stated limit) or drop | Reviewer |
| 3 | Clarifications 4a-4c (round 14) | Reviewer |
| 4 | Permission to run E-T2 once the design is final and preregistered (about 32 to 50 CPU minutes) | Owner |
