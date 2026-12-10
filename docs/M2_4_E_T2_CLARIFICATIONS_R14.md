# M2.4 E-T2: clarifications before approval, and per-family protection (round 14)

| | |
|---|---|
| Authority | TASK.md round 14, section 12: clarify (23, 52) against (24, 52), the overall false-rejection probability, the stage-transition rules, the hann arm, and the power against global and single-family inflation; "investigate whether the proposed validation design adequately protects individual families or whether supplementary acceptance criteria are necessary" |
| Status | **Clarification for the independent reviewer. Nothing is adopted.** E-T2 is not run. Its registration (`docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md`, sections 1 to 12, frozen hash `d3f4e580…`) is unchanged. AC-RS-7 and "count ≤ 9 of 2000" are unchanged; AC-RS-7 stays UNEVALUATED. No reserved seed or root is used |
| New computation | `scripts/m2_4/e_t2_power_r14.py` (exact; no capture, no DSP code path, no random number, no root, no seed). Result `results/research/m2_4/e_t2_power_r14.json`, written once on clean tree `44eeab7` (20.9 s). Tests `tests/analytic/test_m2_4_e_t2_power_r14.py`, M24-ET2-R14-01 to 07 |
| Labels | **[reg]** registered in the E-T2 text or its round-13 results · **[r14]** computed this round (exact) · **[inf]** inference, not computed |

## 1. Summary

- **(23, 52) or (24, 52).** Without supplementary rules, keep (23, 52): it is the most powerful design at ratio 2 **[reg]**.
  (24, 52) costs only 0.0001 of power at ratio 2. It frees 0.0013 of size, which can pay for a per-family rule (section 7).
- **Overall false-rejection probability ≤ 0.0125** (union bound) **[reg]**. It holds when the gate's level and law are
  exactly as designed.
- **Global inflation (all six families doubled):** power **0.994406** **[reg, r14]**.
- **One family doubled:** power **0.0819** (0.08193 for every choice of family) **[reg, r14]**.
- **The design does not protect individual families against tail-only inflation.** It does protect them against a
  scale-type law defect. Section 6 lists each mechanism.
- **Supplementary per-family criteria are justified if E-T2 is to support any per-family statement.** Two options
  need no extra captures (section 7):
  - **C: a per-family cap:** reject if any family has ≥ 17 trusted captures of 6000.
  - **B: a per-family law band** at q < 0.1 over both stages.
  A per-family test of a *doubled* rate needs about 3.3 times E-T2's captures (option D).

## 2. Thresholds (23, 52) against (24, 52)

Rule T2-A **[reg]**: reject if K₁ ≥ r₁ of 12 000. Otherwise draw stage 2 and reject if K₁ + K₂ ≥ 52 of 36 000.

| | (23, 52) registered | (24, 52) option |
|---|---|---|
| Size (H0) | 0.009336 | 0.008053 |
| of which at stage 1 | 0.003011 | 0.001453 |
| P(stage 2 drawn \| H0), T2-A only | 0.99699 | 0.99855 |
| Power, all families × 1.5 | 0.633026 | 0.628541 |
| Power, all families × 2 | **0.994406** | **0.994303** |
| Stopped at stage 1, all × 2 | 0.607 | 0.526 |
| Expected captures, H0 / all × 2 | 35 928 / 21 424 | 35 965 / 23 375 |
| Power, one family × 2 | 0.0819 | 0.0779 |

All figures **[r14]**; they reproduce the registered values to 10⁻⁶ (test M24-ET2-R14-03).
- (24, 52) is more conservative at stage 1. It stops less often under a real defect, so it needs about 1950 more
  captures at ratio 2. That is about 1.4 to 2.3 CPU minutes **[inf, from the registered per-capture rates]**.
- **Engineering view:**
  - with no supplementary rule, keep (23, 52);
  - with option C, take (24, 52). Then the joint size of T2-A and the cap is 0.00884, still below the registered 0.009336.

## 3. Overall false-rejection probability

| Part | Size at H0 **[reg]** |
|---|---|
| T2-A, two-stage count | 0.009336 |
| T2-L, law check (8 bands) | 0.001846 |
| T2-H, hann arm (38 bands + H3) | 0.001323 |
| **Union bound** | **0.012505** |

- **V-T2/S3 simulated the four rectangular rules together (T2-A, L1 to L3) [reg]:** 0.0113 against their union bound
  of 0.0112. The bound is therefore nearly attained. The hann arm has no joint model; it stays at its bound.
- **What "false rejection" means.** A FAIL (level, law or hann) when the gate's rate and law are exactly as designed.
- **Two clarifications [inf]:**
  - T2-A's size is attained at π_f = π_f⁰ and is lower when the gate is more conservative (an upper-set rule).
  - The law and hann bands are two-sided. A gate that trusts *less* often than designed can FAIL (law) with the
    level met. That is intended: the law is then wrong. But it is not a false statement that the level is exceeded.
- ERROR is not a rejection. It means the evidence is missing or broken.

## 4. Stage-transition rules

As registered (section 5.5), evaluated by the script, with no human decision between stages:
1. Stage 1 runs to completion (12 000 rectangular captures; the hann arm re-measures 6000 of them).
2. Integrity fails → **ERROR**, stop.
3. K₁ ≥ 23 → **FAIL (level)**, stop.
4. Any of L1 to L3 or H1 to H3 rejects → **FAIL (law)** or **FAIL (hann)**, naming every rule, stop. This is where
   the free law check runs, before stage 2 is committed.
5. Otherwise stage 2 (24 000 rectangular captures) → ERROR / FAIL (level) if K₁ + K₂ ≥ 52 / **PASS**.
6. There is no early acceptance, no extension and no repeat. An interrupted stage resumes from its checkpoints and is
   never abandoned because of counts seen.

**Points the text leaves implicit (clarifications requested, not changes):**
- **a. Stop at step 3.** Should the law and hann rules still be computed and *reported* (not judged)? The per-capture
  statistics exist (registration section 11). Recommendation: report them, labelled descriptive.
- **b. FAIL (law) or FAIL (hann) at stage 1.** This gives no level conclusion, because stage 2 is not drawn. Under
  H0 it happens with probability ≤ 0.0032 **[reg sizes]**.
- **c. ERROR.** An ERROR ends E-T2 with no level conclusion. The script refuses a second run (section 11). So a
  repeat needs new roots and a new registration **[inf from section 11]**.

## 5. The hann arm

- **What it is [reg].** Noise-only, band-limited and transition-tone only, stage 1 only, the same 6000 arrays (no new
  random number). Only the planned fit changes to hann. The unplanned p-values are identical (3.4 × 10⁻¹⁵ relative,
  M24-ET2-01).
- **Rules [reg].**
  - H1: per planned-absent bin, count with p < 0.1 in [147, 257] (19 bins).
  - H2: the same with p < 0.01, in [5, 41].
  - H3: hann trusted captures ≤ 16 of 6000.
  - Size ≤ 0.001323 in all.
- **What it can see:**
  - **[reg]** A hann covariance understated by 10 % is seen with probability 0.23 per bin, and by 20 % with 0.99.
    H3 has power 0.10 at 2 α_T and 0.63 at 3 α_T (all three families).
  - **[r14]** One family's hann capture rate doubled: H3 power 0.0037. Tripled: 0.027. Five-fold: 0.24.
- **So:**
  - It checks the hann **per-test law**, per bin and so per family.
  - It does **not** check the hann capture rate at α_T, pooled or per family. A hann PASS must not be read as "hann
    meets α_T".
- **Cost:** 2000 × (48.3 + 50.4 + 62.8) ms ≈ 5.4 CPU minutes at load 1 to 2 **[inf from registered rates]**.
- **Options (decision 3 of the registration):**
  - keep it as specified (engineering view: cheap, and the only evidence on the hann planned-absent law);
  - or drop it and narrow the gate's scope statement to rectangular weights.

## 6. Power: global inflation, one family, and what protects a family

**Global [reg, r14].** All six families × 1.5: 0.633. × 2: **0.994406** (simulated 0.994491 ± 0.000075). × 3: 1 − 7 × 10⁻¹⁰.
A law defect that doubles the rate everywhere is seen at stage 1 with power ≈ 1.

**One family, T2-A alone [r14]** (the same to 10⁻⁵ whichever family is affected):

| Ratio in one family | 1.5 | 2 | 3 | 4 | 5 | 10 |
|---|---|---|---|---|---|---|
| P(T2-A rejects) | 0.031 | **0.082** | 0.311 | 0.633 | 0.868 | 0.999995 |

**By mechanism.** Each defect is confined to one family and sized to double that family's rate at α_T **[r14]**.
The range is over the affected family.

| Defect in one family | T2-A | L3 registered (q < 0.1, stage 1) | B: L3x (q < 0.1, both stages, 10⁻⁴ each) | C: cap ≥ 17 of 6000 (alone) |
|---|---|---|---|---|
| Noise scale (all tests; g = 1.070 to 1.073) | 0.082 | **0.984 to 0.992** | 1.000 | 0.10 |
| Planned-fit scale only (3 families; g = 1.21 to 1.31) | 0.082 | 0.51 to 0.81 | **0.992 to 1.000** | 0.10 |
| Reference dof (ν really 121 to 131) | 0.082 | 0.19 to 0.26 | **0.83 to 0.89** | 0.10 |
| Rare anomaly (0.1 % of captures always trusted) | 0.082 | 0.0003 | 0.0001 | 0.10 |

- **Answer to the reviewer's question.** The design protects one family well only against a scale-type law defect.
  It protects partly against a planned-fit defect and hardly at all against a reference-dof defect. It does not
  protect against tail-only inflation (rare anomalies, anything living beyond q = 0.001).
- At α_T a doubled single family is not resolvable with 6000 captures per family (expected 6 against 12).
- **AC-RS-7** (≤ 9 of 2000 per family) passes a doubled family with probability 0.992 **[reg]**. It does not fill this gap.

## 7. Supplementary per-family criteria (provisional options for review)

No extra capture for A to C. Each would be evaluated at the end of stage 2, after the integrity check. Each would
add one outcome, "FAIL (family)", naming the family.

| Option | Rule | Added size at H0 | Per-family power | Cost |
|---|---|---|---|---|
| A | none; state the scope ("pooled level only; per family only scale-type law defects") and report each family's exact 95 % upper bound | 0 | none | 0 |
| B | **L3x:** per family, count of q < 0.1 over all 6000 captures inside its exact central band: [484, 660] (31-test families), [483, 660] (others), size ≤ 10⁻⁴ each | 0.00055 (six bands) | law defects (table above); blind to rare anomalies | 0 |
| C | **Cap:** reject if any family has ≥ 17 trusted captures of its 6000 | joint with T2-A: 0.00884 with (24, 52); 0.01012 with (23, 52) | rare anomaly or any mechanism: × 2 0.149, **× 3 0.661, × 4 0.951, × 5 0.997** (T2-A alone: 0.082, 0.311, 0.633, 0.868) | 0 |
| D | a per-family one-sided count at α_T, level 0.01/6 each, power 0.8 at a doubled family | ≤ 0.01 | 0.805 at × 2 | about 20 000 per family (120 000 captures): 88 CPU min (load 1 to 2) to 138 (load 4); 0.95 needs 30 000 per family (131 to 207 min) |

Cap variants with (24, 52) **[r14]** (joint T2-A + cap size; power at one family × 3 / × 4; all × 2):
- c = 16: 0.01050; 0.736 / 0.969; 0.99447.
- c = 17: 0.00884; 0.661 / 0.951; 0.99437.
- c = 18: 0.00829; 0.587 / 0.926; 0.99433.

**Overall union bound of each package [r14 + reg sizes]:**

| Package | Overall bound |
|---|---|
| Registered (23, 52) | 0.01250 |
| (24, 52) | 0.01122 |
| (24, 52) + C (17) | 0.01201 |
| **P1: (24, 52) + C (17) + B (10⁻⁴)** | **0.01257** |
| P2: (24, 52) + C (18) + B (10⁻⁴) | 0.01201 |

**Engineering preference (provisional; for the reviewer):**
- P1 if an overall bound of 0.0126 is acceptable; otherwise P2, which stays below the registered 0.0125.
- Option D is not proposed now. It is a different experiment with a separate cost decision. It is needed only if
  per-family statements at α_T are required.
- Option C states "no family is above about 3 to 4 times α_T" (power ≥ 0.95 at × 4 for c = 17). It is not a test of
  α_T per family, and not evidence for AC-RS-7.

## 8. What adopting an option involves

- It is a revision of the registered text **before the run**. No E-T2 data exist and the E-T2 roots are unused, so
  the revision is not data-dependent.
- A new frozen hash would be recorded, and the E-T2 script would check it.
- Unchanged: roots and streams (section 4.3), stage sizes, α_T, AC-RS-7, "count ≤ 9", every default.
- The per-capture statistics already planned (section 11) are enough for B and C. Nothing new is stored.

## 9. Decisions requested (reviewer, then owner)

1. (23, 52), or (24, 52) (with option C).
2. Supplementary per-family criteria: A, B, C, P1 or P2; D only if per-family α_T statements are required.
3. The hann arm: keep (with its stated limit) or drop and narrow the scope.
4. The overall false-rejection bound: 0.0125 (registered), 0.0126 (P1) or 0.0120 (P2).
5. Clarifications 4a to 4c.
6. Owner: permission to run E-T2 after review (about 32 to 50 CPU minutes **[reg]**; options B and C add none).

## 10. Verification record

- `PYTHONPATH=src nice -n 10 python scripts/m2_4/e_t2_power_r14.py write`, clean tree `44eeab7`, CPython 3.13.18,
  NumPy 2.5.3, SciPy 1.18.1, 20.9 s.
- The script was written independently of `e_t2_design_check.py` and `trusted_gate_power.py`: binomial laws by a
  normalised recurrence from the mode; rates by quadrature over χ²_ν. It reproduces every registered figure used
  above to 10⁻⁶.
- Tests M24-ET2-R14-01 to 07 (6 passed, then 7 with the result present). Each checks against an independent closed form:
  - SciPy's incomplete-beta binomial;
  - the exact moment-generating-function sum for interior tests (scale, planned scale, ν);
  - brute-force enumeration of the capped two-stage rule;
  - a product of binomial tails;
  - exact band integers.
- Four hand mutations (Y1 to Y4), each caught by its named test.
- No simulation was needed, so no seed was drawn, fresh or reserved.
