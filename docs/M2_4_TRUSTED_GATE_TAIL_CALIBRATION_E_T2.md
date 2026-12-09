# M2.4 trusted-detection gate: experiment E-T2 (tail calibration), pre-registration

| | |
|---|---|
| Authority | TASK.md round 13, section 11: "Review the proposed two-stage validation using 12,000 and 24,000 captures … Prepare the complete E-T2 preregistration … Evaluate the proposed free statistical-law check before committing resources to the full experiment. Retain AC-RS-7 and its existing count criterion. Do not use reserved binding roots or launch a binding experiment before approval." |
| Status | **Pre-registration of an exploratory experiment. Not run. Not approved.** Sections 1 to 12 are the registration and are committed before any E-T2 script exists. E-T2 is run only after the independent reviewer has reviewed this text (section 12). Never evidence for AC-RS-7; it changes no criterion, default, configuration, threshold or frozen text |
| Origin | Written from scratch in round 13. A round-12 draft existed only in a worktree, was never committed and is lost; nothing of it is reused. Its design is known only through `docs/M2_4_TRUSTED_GATE_POWER.md` (sections 3.3, 3.4, 3.6, Q2, Q5), which this text follows; where it adds to or differs from that note, it says so |
| Reads with | `docs/M2_4_TRUSTED_DETECTION_GATE.md` (definitions, null law, E-T1), `docs/M2_4_TRUSTED_GATE_POWER.md` (round-12 power note), `docs/M2_4_PREREGISTRATION.md` Revision 5 (draft, frozen; not edited) |
| Design arithmetic | `scripts/m2_4/e_t2_design_check.py` (committed after this text): `exact` mode, no random number; written independently of `scripts/m2_4/trusted_gate_power.py` (log-space binomial sums, adaptive quadrature, exact convolution of the six family laws) |

## 1. Question

Does the candidate trusted-detection gate (`analysis/resampling_trust.py`, α_T = 0.001 per capture, Bonferroni
over m = m_P + m_U tests) hold its stated per-capture false-report rate on the six R5-3 negative-control fixtures,
with enough power to see a **doubled** rate, and is the law of its statistic as designed?

E-T1 (round 11) passed as registered but has power 0.61 against a doubled rate; its 95 % interval of the pooled
ratio, 0.70 to 2.06, does not exclude 2. AC-RS-7 ("count ≤ 9 of 2000 per family") passes a family with a doubled
rate with probability 0.992 (power note section 1). E-T2 supplies the power that neither has.

## 2. What is known when this is written (data seen)

- E-T1 (`results/m2.4/trusted_gate_exploratory/result.json`): trusted 15 of 12 000 null captures (per family 1, 0,
  3, 4, 2, 5); captures with a detection at the configured level 22, 15, 26, 41, 36, 26 (166 in all); the planted
  line trusted in 1580 of 2000. **Seen by the author of this text:** those counts, and the E-T1 mutant-m3 count of
  the identity family (22). The other five m3 counts were not looked at before this text was committed.
- The M2.4 binding and rehearsal records (configured-level counts only; no p-value stored). They are not
  regenerated (design note section 6).
- The round-12 power note, every figure of which was recomputed independently here (section 7.1).
- No capture has been drawn for E-T2. The roots of section 4.3 occur in no file before this commit.

## 3. Hypotheses

Notation: family f ∈ {identity, integer-delay, single-rate-filter, noise-only, band-limited, transition-tone}
(stream order of R5-3); m_f tests per capture (31, 31, 31, 49, 46, 47); π_f = P(a null capture of family f is a
trusted capture); q = m_f · (smallest p-value of the capture's tests), so "trusted capture" ⟺ q < α_T for these
fixtures (α_T/m_f is below every configured per-test detection level, so detection is implied). The design rates
π_f⁰ are the exact null law of the design note section 2, recomputed here:

| f | m_U (2 of them DC, Nyquist) | m_P | m_f | π_f⁰ = P(q < 0.001) | P(q < 0.01) | P(q < 0.1) |
|---|---|---|---|---|---|---|
| identity, integer-delay, single-rate-filter | 31 | 0 | 31 | 0.000999405 | 0.0099454 | 0.095021 |
| noise-only | 40 | 9 | 49 | 0.000999386 | 0.0099439 | 0.094912 |
| band-limited | 40 | 6 | 46 | 0.000999389 | 0.0099441 | 0.094926 |
| transition-tone | 43 | 4 | 47 | 0.000999388 | 0.0099440 | 0.094921 |

Pooled mean π̄⁰ = 0.000999397; pooled expected counts per 12 000: 11.99 (q < 0.001), 119.34 (q < 0.01),
1139.64 (q < 0.1).

- **H0 (level met):** π_f ≤ π_f⁰ for every f. The rejection region of T2-A (section 5.2) is an upper set in
  (K₁, K₂), and each count is stochastically increasing in each π_f, so its size under H0 is attained at π_f = π_f⁰.
- **H1 (design alternative, the reviewer's):** π_f = 2π_f⁰ for every f ("a doubled false-report rate").
- **H0_L (law of the statistic, rectangular):** P(q < a) equals its design value for a ∈ {0.1, 0.01} in every
  family. Two-sided. Alternatives of interest: a mis-stated noise scale, a mis-stated ν, a wrong test count m.
- **H0_H (hann, planned-absent tests):** under `weights="hann"` each planned-absent p-value satisfies
  P(p < a) = a for a ∈ {0.1, 0.01} (C19: exact marginal law), and the hann trusted-capture rate is ≤ α_T
  (Bonferroni, any dependence).

## 4. Design

### 4.1 Fixtures and captures
- The six negative-control fixtures of R5-3, built by `binding_evaluation.negative_control_fixtures()` unchanged.
  Their clean captures must have the SHA-256 values recorded in the E-T1 result (`fixtures[*].clean_capture_sha256`);
  otherwise the run is refused before any random number.
- One capture: `y = clean + σ·N(0,1)^n_out`, then the noise reference `σ·N(0,1)^1001` (capture noise first, as the
  harness), σ = 0.05, ν = 1000; `component_lines(..., weights="rectangular")` and
  `trusted_detections(..., planned_absent_bins=…, alpha_trusted=0.001)`; the harness's own cross-check
  `own_trusted_bins`. The gate records every test's p-value whether detected or not, so q costs nothing extra.
- **Hann arm (stage 1 only):** for the three families with planned-absent tests (noise-only, band-limited,
  transition-tone), the same arrays are measured again with `weights="hann"` and passed to the gate. Only the
  planned fit changes: the unplanned fit always uses rectangular weights on the residual, and its p-values are
  identical under both weightings (largest relative difference 3.4 × 10⁻¹⁵ on deterministic inputs in round 13;
  `tests/analytic/test_m2_4_trusted_gate_tail_calibration.py`, committed after this text). Under hann the adjacent
  planned bins (5, 6), (26, 27), (37, 38) are resolved (resolution is decided from the design alone, so this holds
  for every capture) and every capture was evaluable on those inputs.

### 4.2 Stages (no early acceptance; transitions are automatic, section 5.5)
- **Stage 1:** n₁ = 12 000 new captures, 2000 per family, plus the hann arm on the 6000 captures of its three
  families.
- **Stage 2:** n₂ = 24 000 further new captures, 4000 per family, rectangular only; drawn only if section 5.5 says so.

### 4.3 Roots and streams
- Labels and roots (root = int(SHA-256(label)[:16 hex], 16) mod 2⁶³, the harness's `root`):
  - stage 1: "DSP-LAB M2.4 round 13 E-T2 tail calibration stage 1 (exploratory; never evidence for AC-RS-7)"
    → **583969405450107196**;
  - stage 2: "DSP-LAB M2.4 round 13 E-T2 tail calibration stage 2 (exploratory; never evidence for AC-RS-7)"
    → **1733417345344713010**;
  - tests of the future script (throwaway, never evidence): "DSP-LAB M2.4 round 13 E-T2 harness tests (throwaway;
    never evidence)" → 1511315349492644234.
- Checked before this commit: none of the three occurs in the repository, nor in the harness's SPENT_ROOTS or
  RESERVED_ROOTS. **They are not binding roots and none of the reserved roots (R4-7, the twelve M2.5 roots, the
  M2.4 negative-control root 837007940343446286) is used.** From this commit they are reserved for E-T2 and may be
  used for nothing else; after the run they are spent.
- Streams: `SeedSequence(root).spawn(6)[f].spawn(n_f)[i]` (R2-4), f in R5-3 order, n_f = 2000 (stage 1) or 4000
  (stage 2). The hann arm reuses the stage-1 arrays; it draws no random number.

## 5. Rules

### 5.1 Integrity (I): must be zero, else ERROR
Per stage: measurement errors, captures not evaluable, tests per capture ≠ m_f, records with ν ≠ 1000,
disagreements between the gate and `own_trusted_bins`, trusted captures without a detection, fixture hash
mismatches; in the hann arm, captures not evaluable or with unplanned p-values that differ from the rectangular ones
by more than 10⁻¹² relative. ERROR is not FAIL: it says the evidence is missing or broken.

### 5.2 Primary rule T2-A: two-stage count at α_T (pooled over the six families)
K₁ = trusted captures in stage 1 (of 12 000); K₂ = trusted captures in stage 2 (of 24 000).
- **Reject H0 at stage 1 iff K₁ ≥ 23.**
- Otherwise (K₁ ≤ 22) draw stage 2; **reject H0 iff K₁ + K₂ ≥ 52.** Not rejected otherwise.
- Exact size at π_f⁰: **0.009336** (0.003011 at stage 1, 0.006325 at stage 2); P(stage 2 is needed | H0) = 0.99699.
- (23, 52) is the design of the power note. Among designs without early acceptance and with size ≤ 0.01, it has
  the largest power at ratio 2 (grid r₁ = 22 … 41 in the result file). **Option for the reviewer:** (24, 52) has
  size 0.008053 and power 0.994303 (−0.0001) but needs 23 375 instead of 21 424 expected captures at ratio 2.
  Adopting it is a revision of this text before the run.

### 5.3 Law check T2-L (stage 1 only; rectangular; the "free" check of power note 3.4)
Counts of stage-1 captures with q < a. Each count is compared with its exact central band; the band has size at
most 0.00025 (two-sided). The pooled law is the exact convolution of the six binomials.

| Rule | Count | Accept iff the count is in |
|---|---|---|
| L1 | pooled, q < 0.1, of 12 000 | **[1024, 1259]** (size 0.000238) |
| L2 | pooled, q < 0.01, of 12 000 | **[82, 161]** (size 0.000228) |
| L3 (six rules) | per family, q < 0.1, of 2000 | **[144, 240]** for the three 31-test families (size 0.000214 each); **[144, 239]** for noise-only, band-limited, transition-tone (0.000245, 0.000246, 0.000245) |

The count at a = 0.001 is K₁ itself and is judged only by T2-A (one-sided). Lower tail of K₁ is reported, not
judged (P(K₁ ≤ 3 | H0) = 0.0023): a gate that trusts too rarely in the tail alone costs power, not level, and a
too-conservative law shows at a = 0.1 and 0.01 through L1 to L3.

### 5.4 Hann arm T2-H (stage 1 only; the three families with planned-absent tests)
| Rule | Count | Accept iff |
|---|---|---|
| H1 (19 rules) | per planned-absent bin b (9 + 6 + 4 bins), captures of its family with hann p_b < 0.1, of 2000 | in **[147, 257]** (size 3.4 × 10⁻⁵ each) |
| H2 (19 rules) | the same with p_b < 0.01 | in **[5, 41]** (size 2.6 × 10⁻⁵ each) |
| H3 | trusted captures of the hann gate records, pooled over the 6000 captures | **≤ 16** (reject iff ≥ 17; size at rate α_T 1.7 × 10⁻⁴; valid for any hann rate ≤ α_T) |

H1 and H2 use only the exact marginal law of one test (C19); the hann estimates of neighbouring planned bins are
correlated, so no pooled per-test law is used. Under the hann record a capture is trusted iff an unplanned
p < α_T/m (identical to rectangular) or a hann planned-absent p < α_T/m.

### 5.5 Stage transitions and outcome (evaluated by the script; no human decision between stages)
1. Stage 1 runs to completion. If I fails: outcome **ERROR**; stop.
2. If K₁ ≥ 23: outcome **FAIL (level)**; stop. Stage 2 is not drawn.
3. If any of L1, L2, L3, H1, H2, H3 rejects: outcome **FAIL (law)** or **FAIL (hann)**, naming every rule that
   rejected; stop. Stage 2 is not drawn. This is the place where the free check is evaluated **before** the
   24 000 stage-2 captures are committed.
4. Otherwise stage 2 runs to completion. If I fails: **ERROR**. If K₁ + K₂ ≥ 52: **FAIL (level)**. Otherwise
   **PASS**.
5. Nothing else stops, extends or repeats a stage. An interrupted stage is resumed from its checkpoints on the same
   commit (per-family counts and the manifest; the streams are fixed, so the result equals an uninterrupted run)
   and completed; it is never abandoned because of counts seen. Any abandonment is reported as such.

### 5.6 Reported, never judged
Per-family K counts against "≤ 9" (stage 1, n = 2000: a rehearsal of AC-RS-7's wording, as in E-T1); the per-family
counts at q < 0.01; configured-level counts; candidates; the paired rectangular/hann discordance per capture; the
lower tail of K₁; stage-2 counts at q < 0.1 and 0.01; exact 95 % intervals of the pooled ratio.

## 6. False-rejection probability (H0 true)

| Part | Size (exact, each at H0) |
|---|---|
| T2-A, two-stage count | 0.009336 |
| T2-L, 8 counts | 0.001846 (sum of the eight band sizes) |
| T2-H, 38 per-bin counts + H3 | 0.001323 |
| **Overall, union bound** | **≤ 0.01250** (0.012504) |

The law-check counts are nested on the same captures and K₁ is the innermost, so the union bound is conservative.
The joint rate of the rectangular rules under H0 is estimated by simulation V-T2/S3 (section 9) and reported in
section 13; the hann arm has no joint model and stays at its Bonferroni bound. A FAIL is a statement about the
gate's level or law on these fixtures; under H0 it occurs with probability at most 0.0125.

## 7. Power

### 7.1 The reported 0.994, verified (exact; section 9 adds a simulation)
| True rate | P(reject), T2-A | at stage 1 | expected captures |
|---|---|---|---|
| π⁰ (H0) | 0.009336 | 0.003011 | 35 928 |
| 1.17 π⁰ in every family (the pooled ratio of one family doubled) | 0.0848 | 0.0170 | 35 591 |
| 1.5 π⁰ | 0.6330 | 0.1441 | 32 541 |
| **2 π⁰ (H1)** | **0.994406** | 0.6073 | 21 424 |
| 2.5 π⁰ | 0.999995 | 0.9192 | 13 939 |
| 3 π⁰ | 1 − 7 × 10⁻¹⁰ | 0.9915 | 12 203 |

- The round-12 figures (size 0.00934, power 0.994 at 2, 0.633 at 1.5, expected 35 928 / 21 424) are reproduced by
  a separate computation (exact convolution of six family laws; the single binomial at the mean rate agrees with it
  to 2 × 10⁻¹¹). **The 0.994 is the power of the count at α_T alone, against a doubling in all six families,
  whatever its mechanism.**
- **Dilution:** a doubling confined to one family (noise-only) is a pooled ratio of 1.17 and is rejected with
  probability **0.082**. E-T2 says nothing per family at α_T (power note 3.2).

### 7.2 Law-check power against defects that double the rate at α_T (exact, stage 1)
Defect sizes (doubling the m = 31 rate): noise variance × 1.0732 (+0.31 dB); reference ν really 120.6 instead of
1000; contamination 0.1000 % of captures.

| Defect | L1 pooled q < 0.1 | L2 pooled q < 0.01 | L3 one family q < 0.1 | T2-A (count at α_T) |
|---|---|---|---|---|
| scale | 1.0000 (ratio 1.456) | 0.9995 (1.735) | 0.984 to 0.997 | 0.9961 |
| ν | 0.9999 (1.216) | 0.963 (1.552) | 0.19 to 0.35 | 0.9972 |
| contamination | 0.0005 (1.010) | 0.005 (1.100) | 0.0002 | 0.9944 |

- Against a defect of the statistic's law the free check reaches power ≈ 1 already in stage 1, before stage 2 is
  drawn, and a scale defect is visible **per family** (L3). Against contamination (a rare discrete anomaly) it is
  blind; only T2-A sees it.
- Hann arm: per bin, a hann covariance understated by 10 % (statistic × 1.1) is seen with probability 0.23 at
  a = 0.1 (any of 19 bins about 0.99 if they were independent; they are not exactly); by 20 %, 0.99 per bin. H3 has
  power 0.10 at 2 α_T and 0.63 at 3 α_T: **the hann arm checks the per-test law, not the hann capture rate at α_T.**

## 8. What E-T2 does not show
- Anything about AC-RS-7 itself, which stays UNEVALUATED with its count criterion "≤ 9 of 2000" unchanged.
- Per-family level at α_T (no power); coloured noise; a noise reference that is not independent of the capture;
  frames other than 64 and 96 samples; large m (batched unplanned fits); real converters; the far tail beyond
  q = 0.001 (per-test threshold α_T/m = 2.0 to 3.2 × 10⁻⁵, a decade beyond the 10⁻³ per line of AC-RS-8).
- The hann capture rate at α_T (H3 has little power) and the hann law of the unplanned tests (they are rectangular
  by construction).

## 9. Verification V-T2 of this design (declared before its script runs)

Not part of E-T2 and never evidence: a check that the arithmetic above is right, by simulation of the decision rules
on random counts (no capture, no DSP code path).
- Label "DSP-LAB M2.4 round 13 E-T2 design verification V-T2 (simulation of decision rules; never evidence)"
  → root **7656414841855043823** (occurs nowhere before this commit; not spent, not reserved); streams
  `SeedSequence(root).spawn(3)` for S1, S2, S3.
- **S1:** the T2-A rule on per-family binomial counts, 10⁶ replicates at ratios 1, 1.5 and 2. Pass iff each
  simulated rejection rate is within 4 standard errors of the exact value.
- **S2:** capture-level simulation of q for identity (m = 31) and noise-only (m = 49): s ~ χ²₁₀₀₀/1000, the
  largest of the interior statistics by inverse transform, the two real lines as χ²₁; models null, scale defect,
  contamination; 10⁶ captures each; counts at a = 0.001, 0.01, 0.1. Pass iff every count is inside the central
  0.999 binomial band of the quadrature rate.
- **S3:** stage-1 rules L1 to L3 and T2-A jointly, by multinomial counts per family over the nested classes of q,
  2 × 10⁵ replicates under null, scale, ν and contamination. Reported (no exact counterpart): joint false-rejection
  of the rectangular rules, power of "any rule", fraction stopped after stage 1.
- Cost: seconds. Result: `results/research/m2_4/e_t2_design_verification.json`, written once.

## 10. The free statistical-law check: evaluation, and the part that can be run now (L0)

**What it is.** Power note 3.4: count the captures with q < a at loose thresholds (0.1, 0.01) and compare each count
with its exact null law. "Free" means no capture beyond those of a count at α_T: the gate already records every
test's p-value.

**Evaluation.**
- *Valid:* the null law of q is exact under the design model (design note section 2); the rates of section 3 were
  recomputed independently and agree with round 12 (0.000999405 at m = 31, 0.000999386 at m = 49); V-T2/S2
  checks them by a capture-level simulation.
- *Useful:* against a defect of the statistic's law (scale, ν, a wrong m) it has power near 1 at n = 12 000 where
  the count at α_T has 0.61, and per family at a = 0.1 for a scale defect (section 7.2).
- *Blind:* to a rare discrete anomaly (contamination) and to anything that lives only beyond q = 0.001. It cannot
  replace the count at α_T (power note 3.5), so it is a first look, not a substitute.
- *Needs captures that store p-values.* No committed record holds them: E-T1 kept only array hashes, and the binding
  records must not be regenerated. Regenerating E-T1's 12 000 null captures from its spent exploratory root
  (bit-identity checkable against its manifest) would allow the full check at a = 0.1 post hoc, at about 9 to
  14 minutes of one shared CPU (section 11 rates); it is **not done** (not cheap here, and a re-analysis of data seen). Instead
  E-T2 evaluates the check at the end of stage 1, before stage 2 is committed (section 5.5, step 3).
- **But two loose-threshold counts are already in the E-T1 record, at no cost.** (i) The mutant-m3 count (the gate
  at 10 α_T) is exactly the number of captures with q < 0.01, because 0.01/m_f is below every configured per-test
  detection level of these fixtures, so the detection the gate also requires is implied. (ii) The configured-level
  count (a detection among the tests: p < 0.01/m_U in the unplanned fit or p < 0.01/n_P in the planned fit, n_P the
  number of planned bins) has an exact null law of the same kind. So a law check at about the 0.01 level can be run
  now, with no capture, no root and no seed.

**L0 (declared here, run once after this commit; post hoc on E-T1's data; descriptive, never evidence; E-T1's
outcome is unchanged).** Counts read from `results/m2.4/trusted_gate_exploratory/result.json`
(`null[f].mutant_m3_alpha_x10_count`, `null[f].captures_with_a_detection_at_the_configured_level`). Bands exact
(convolution for the pooled counts), two-sided:

| Rule | Count | Null expectation | Consistent iff in | Band size |
|---|---|---|---|---|
| L0-1 | pooled q < 0.01 (m3), of 12 000 | 119.34 | **[85, 157]** | 0.00077 |
| L0-2 | per family q < 0.01 (m3), of 2000 | 19.89 | **[6, 39]** each | 1.2 × 10⁻⁴ each |
| L0-3 | pooled configured level, of 12 000 | 165.32 | **[125, 209]** | 0.00086 |
| L0-4 | per family configured level, of 2000 | 19.89 (31-test families), 39.57 (noise-only), 33.03 (band-limited, transition-tone) | **[6, 39]**, **[18, 65]**, **[14, 56]** | ≤ 1.4 × 10⁻⁴ each |

Exact null rates at the configured level: 0.0099454 (one fit, 31 tests), 0.0197856 (noise-only: 40 tests at
0.01/40 and 9 at 0.01/9), 0.0165172 (band-limited), 0.0165195 (transition-tone).
- Family-wise: L0-1 and L0-2 together ≤ 0.0015; L0-3 and L0-4 together ≤ 0.0016.
- **Already known, stated plainly:** the configured-level counts (22, 15, 26, 41, 36, 26; 166) are published and
  all lie inside their bands, so L0-3 and L0-4 are a computation, not a test. For the three 31-test families
  q < 0.01 is the same event as a configured-level detection (0.01/31 both), so their m3 counts equal their
  configured counts. **The informative part is L0-1 and the m3 counts of noise-only, band-limited and
  transition-tone, which the author has not seen.**
- Power of L0-1 against the defects that double the rate at α_T (section 7.2): scale 0.9998, ν 0.982,
  contamination 0.012. L0-3: 1.0000, 0.990, 0.008.
- Script `scripts/m2_4/e_t1_free_law_check.py`; result `results/research/m2_4/e_t1_free_law_check.json`.

## 11. Reproducibility requirements and computational cost

**Reproducibility.**
- One run of a committed script on a clean tree; the script refuses a dirty tree, a second run (start marker written
  before the first random number) and any change of sections 1 to 12 of this file (their LF-normalised SHA-256 is
  recorded in section 13 at the commit that follows this one and checked by the script).
- Environment recorded (CPython 3.13, NumPy 2.5.3, SciPy 1.18.1). Streams are identical only for the same NumPy
  version (LIM-20); a re-run elsewhere must use the same pins.
- Result files written once: `started.json`, `result.json`, `manifest.txt` (SHA-256 of every capture and reference
  array), and **per-capture statistics** (rectangular q per capture; the 19 hann planned-absent p-values per capture
  of the hann arm) with their SHA-256. E-T1 stored no p-value and so cannot be re-read at other thresholds; E-T2
  must not repeat that.
- p-values within 10⁻¹² relative of a decision threshold are counted and reported (none is expected).
- Roots of section 4.3 are added to the harness's SPENT_ROOTS by the integration authority after the run.

**Computational cost (measured, round 13).** Per capture, deterministic non-random inputs, 60 captures per family,
one worker, `nice -n 10`, load average 0.99 → 1.73 (2-CPU shared container): rectangular 26.4, 38.4, 38.4, 47.7,
49.7, 61.9 ms (families in R5-3 order); hann 48.3, 50.4, 62.8 ms. Random-number generation and hashing are not
included. E-T1 measured 69.1 ms per capture at load near 4 (with the m3 mutant).

| | captures | at the measured rate (load ≈ 1 to 2) | at the E-T1 rate (load ≈ 4) |
|---|---|---|---|
| stage 1 (rectangular 12 000 + hann 6000) | 18 000 fits | 14.1 min | about 22 min |
| stage 2 (rectangular 24 000) | 24 000 | 17.5 min | about 28 min |
| **under H0 (both stages)** | | **about 32 min** | **about 50 min** |
| under H1 (expected 21 424 rectangular + 6000 hann) | | about 21 min | about 33 min |

One worker; no GitHub Actions minute; existing infrastructure only, with the owner's permission for local
computation where Music Production Protection applies. The round-12 "41 minutes" had no hann arm.

## 12. Decisions before the run (for the reviewer; nothing is adopted here)
1. Placement: exploratory prerequisite of a Revision-5 binding run (as E-T1), or a registered auxiliary statement
   of it.
2. Keep (23, 52) or take (24, 52) (section 5.2).
3. The hann arm as specified (per-test law at loose thresholds, H3 with stated low power), or drop it and narrow the
   gate's scope statement to rectangular weights (power note Q5).
4. The overall false-rejection bound 0.0125.
5. Approval to run (about 32 to 50 minutes of one CPU).

## 13. Results (appended after sections 1 to 12 were committed)

**Frozen text.** Sections 1 to 12 were committed in `db82350` before any script of this round existed. The SHA-256 of
the bytes from the line `## 1. Question` up to (not including) the line `## 13. Results`, after CRLF → LF, is
**`d3f4e5802c202c095fc34a151be31a3140f8fe7c37d09f10828f205b58daa158`** (22 877 bytes; identical at `db82350` and
now). The E-T2 script, when written, must refuse to run if it differs. **E-T2 itself has not been run.**

**Scripts and tests** (commit `0264e04`, pushed once): `scripts/m2_4/e_t2_design_check.py`,
`scripts/m2_4/e_t1_free_law_check.py`; tests `tests/analytic/test_m2_4_trusted_gate_tail_calibration.py`
(M24-ET2-01 to 07, all PASS locally; four hand mutations X1 to X4, each exposed by its named test). M24-ET2-01
supplies the hann/rectangular identity test that the power note Q5 cites under this file name (the file did not
exist before this round): largest relative difference of an unplanned p-value 3.4 × 10⁻¹⁵ against 10⁻¹².

### 13.1 V-T2: verification of the design (section 9; run once on the clean tree `ca7a453`)
Result `results/research/m2_4/e_t2_design_verification.json`; root 7656414841855043823 (now spent); 14.9 s, load
average 2.74 → 3.24.

| Check | Simulated | Exact | z | Criterion |
|---|---|---|---|---|
| S1, ratio 1 (size) | 0.009358 | 0.009336 | +0.23 | within 4 SE: met |
| S1, ratio 1.5 | 0.633432 | 0.633026 | +0.84 | met |
| **S1, ratio 2 (the 0.994)** | **0.994491** | **0.994406** | +1.14 | met |

- S2 (capture-level simulation of q, 10⁶ captures per row, identity and noise-only, null / scale / contamination,
  a = 0.001, 0.01, 0.1): **18 of 18 counts inside their 0.999 bands.** Null at a = 0.001: 1005 and 1011 against
  999.4 expected. The scale defect sized on m = 31 doubles the noise-only rate as well (2108 against 2064.6).
- S3 (reported; 2 × 10⁵ replicates of the rectangular rules jointly):

| Model | T2-A alone | law check alone | any rectangular rule | stopped after stage 1 |
|---|---|---|---|---|
| null | 0.00950 | 0.00183 | **0.0113** | 0.0051 |
| scale (doubles the rate at α_T) | 0.9961 | 1.0000 | 1.0000 | 1.0000 |
| ν = 120.6 | 0.9972 | 0.99997 | 1.0000 | 0.99997 |
| contamination 0.1 % | 0.9946 | 0.0069 | 0.9946 | 0.6089 |

  **Overall false-rejection probability:** the simulated 0.0113 of the rectangular rules agrees with their union
  bound 0.0112 within its Monte Carlo standard error (0.0002): the nested counts overlap little, so the bound is
  nearly attained. With the hann arm (at most 0.0013, no joint model) the figure of record stays the registered
  union bound, **0.0125**. Against a law defect E-T2 stops after stage 1 essentially always; against contamination
  it needs stage 2 in 39 % of runs.
- **Verdict on the reviewer's question:** the power 0.994 against a doubled false-report rate is confirmed by exact
  convolution (0.994406), by an independent single-binomial computation (agrees to 2 × 10⁻¹¹) and by simulation
  (0.994491 ± 0.000075). It holds for a doubling **in all six families**; a doubling in one family is a pooled
  ratio of 1.17 and is seen with probability 0.082.

### 13.2 L0: the free law check on the E-T1 record (section 10; run once on the clean tree `0264e04`)
Result `results/research/m2_4/e_t1_free_law_check.json`. No capture, no root, no random number; 0.9 s.

| | count | expected under the design law | registered band | exact two-sided p | 95 % interval of observed / expected |
|---|---|---|---|---|---|
| **L0-1 pooled q < 0.01 (m3)** | **115 of 12 000** | 119.34 | [85, 157] | 0.73 | 0.796 to 1.156 |
| L0-2 per family (R5-3 order) | 22, 15, 26, 19, 17, 16 | 19.89 each | [6, 39] | 0.69, 0.32, 0.21, 0.96, 0.61, 0.45 | |
| L0-3 pooled configured level | 166 of 12 000 | 165.32 | [125, 209] | 0.98 | 0.858 to 1.168 |
| L0-4 per family | 22, 15, 26, 41, 36, 26 | 19.89 ×3, 39.57, 33.03, 33.04 | as registered | 0.69, 0.32, 0.21, 0.86, 0.65, 0.25 | |

- **Every count is consistent with the design law.** Record checks hold: m3 ≤ configured in every family, equal in
  the three 31-test families, trusted ≤ m3 everywhere.
- What it shows (post hoc, descriptive): at a = 0.01 the E-T1 captures exclude, at 95 %, a rate more than 1.16 times
  the design value. The two law defects that would double the rate at α_T raise the rate at 0.01 by 1.74 (scale)
  and 1.55 (ν); both are outside that interval. The previously unseen counts (noise-only 19, band-limited 17,
  transition-tone 16) are the families with planned-absent tests, where a defect of the pooled family rule would
  show first.
- What it does not show: contamination or any defect that lives only beyond q = 0.001; anything at a = 0.1 (no
  record holds it); anything under hann. E-T1's own interval at α_T (0.70 to 2.06) is unchanged: **L0 does not
  replace T2-A**, it lowers the prior weight of the law-defect explanations of a doubled rate.
- It cannot change E-T1's outcome and is never evidence for AC-RS-7, which stays UNEVALUATED with "count ≤ 9 of
  2000" retained.

### 13.3 What remains
E-T2 is registered, sized, verified and not run. It needs the reviewer's decisions of section 12, then a script that
implements sections 4 and 5 exactly (start marker, frozen-text hash above, checkpoints, per-capture statistics), its
tests on the throwaway label, and about 32 to 50 minutes of one CPU.
