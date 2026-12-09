# M2.4 criterion AC-RS-7: decision brief for the independent reviewer

**Authority.** OWNER-028: "Resolve M2.4 AC-RS-7 through independent review". Round-9 decisions in
`docs/MATHEMATICAL_CONTRACTS.md` (M2.4: "AC-RS-7 is not runnable and, as written, would fail by design … **[open]**").

**Status.** A brief, not a decision. Nothing is applied: no pre-registration text, code, configuration or record is
changed. No statistical run was made for it and no reserved root was used. Every count below is read from the
committed records `results/m2.4/binding/` and `results/m2.4/rehearsal/` (read-only); every probability is an exact
binomial figure that anyone can recompute. Written on branch `work/gate-r2-correction` from `a27cad3`.

**The decision asked for.** Which of options A to D (section 5) resolves AC-RS-7, with the Revision 5 text of
section 7. Recommendation in section 6.

## 1. The criterion, exactly

`docs/M2_4_PREREGISTRATION.md`, original text:

> **AC-RS-7 False reports on negative controls.** *Quantity.* Per family, the number of captures with at least one
> *trusted* false image, alias or anomaly report. *Families (F = 6).* identity (L = M = 1); integer delay;
> single-rate linear filter declared as 1/1; noise only; exactly band-limited periodic resampler; intended tone in
> the transition band. The noise-free version of each family must give 0 reports (deterministic). *Estimator.*
> Production route B and gate.

Revision 2 (R2-4, R2-C7) fixed the statistics; Revision 3 confirmed them as decided (OWNER-025):

> n = 2000 per family, Bonferroni α_f = 0.05/6 = 0.00833, **pass iff count ≤ 9** (Clopper–Pearson upper bound at 9:
> 0.00953 < 0.01). … The criterion therefore needs a converter whose true false-report rate is well below 0.3 %;
> this is the intended reading of "below 1 % with confidence".

Revision 4 (R4-2, R4-3): **"not runnable"**. The estimator is "production route B **and gate**", counting
*trusted* reports; the M2.4 gate (plan R5.9) does not exist, so "trusted" is undefined. AC-RS-7 is UNEVALUATED. The
calibration root 837007940343446286 (negative controls) is **unused and still reserved**; no held-out
negative-control root was derived.

In words: each of six kinds of clean converter is captured 2000 times in noise. A capture is a failure if the lab
reports, as a trusted finding, an image, an alias or an anomaly that is not there. At most 9 failures per family
are allowed. The rule is a test of H₀: rate ≥ 1 % (`docs/M2_4_MATHEMATICAL_REVIEW.md` §2.1): P(Bin(2000, 0.01) ≤ 9)
= 0.004837, the size per family.

## 2. Why it cannot pass as written

**How an anomaly report arises** (`src/dsp_lab/analysis/resampling.py`, `component_lines`). The capture is one
coherent period. Every output bin is measured. Bins where the declared converter predicts a component are
"planned". All other bins are "unplanned": they are fitted on the residual, and each gets a detection test (an F
test of the bin's amplitude against the noise reference). An unplanned bin that is detected gets the status
`black_box_anomaly`. The detection level is the configured **per-fit false-alarm probability**, shared equally over
the n unplanned bins (a union bound): a bin is detected when its p-value is below 0.01/n. Configuration 8.0.0:
`measurement_validity.lines.false_alarm_probability` = **0.01**.

**Consequence, without any data.** In pure noise the probability that at least one of the n unplanned bins is
detected is 1 − (1 − 0.01/n)ⁿ, between 0.00995 and 0.01. So **about 1 capture in 100 carries a false anomaly report,
by configuration.** That is the detector doing exactly what it is set to do. Planned image lines that are truly
absent add their own share.

**Against the rule.**

| True per-capture rate | Expected count in 2000 | P(count ≤ 9), one family | All six families pass |
|---|---|---|---|
| 0.01 (the configured level) | 20 | **0.0048** | 1.3 × 10⁻¹⁴ |
| 0.003 | 6 | 0.916 | 0.592 |
| 0.002 | 4 | 0.992 | 0.953 |
| 0.001 | 2 | 0.99995 | 0.9997 |

The rule needs a rate of about 0.2 % or less to pass reliably (power 0.80 per family at 0.365 %). The ungated
detector delivers 1 %. **The criterion and the configuration contradict each other by a factor of about five.** The
only thing that could reconcile them, the gate and its definition of "trusted", was never specified.

## 3. What the committed records show

The harness reports, as a by-product ("reported, not judged; not AC-RS-7"), the number of captures with at least
one unplanned bin of status `black_box_anomaly`. **These captures are the AC-RS-8 fixtures (line coverage; detection
at 6, 9, 12, 15 dB), not the six AC-RS-7 families.** In all of them the unplanned bins hold no line, so every such
report is false. Ten sets of 2000 captures per run (five statements, calibration and held-out phase).

| Record | Counts per 2000 (calibration; held-out) | Total | Rate | Exact 95 % interval | Counts ≤ 9 |
|---|---|---|---|---|---|
| Rehearsal (throwaway roots; never evidence) | 23, 13, 28, 17, 22; 26, 20, 18, 19, 16 | 202 / 20 000 | 1.01 % | 0.88 % to 1.16 % | 0 of 10 |
| **Binding** (`results/m2.4/binding/`, freeze `1c47cc7`, run on `6d68b1a`) | 20, 16, 24, 17, 15; 23, 15, 17, 16, 19 | **182 / 20 000** | **0.91 %** | 0.78 % to 1.05 % | **0 of 10** |

- Both totals are consistent with the configured 0.01 (two-sided exact p = 0.89 and 0.21).
- The smallest of the twenty counts is 13. The rule allows 9. **Every one of the twenty sets would have failed the
  "≤ 9" rule had it been applied to it.**
- **The count the rule would need:** at most 9 per 2000 in each of six families. At the observed rates the expected
  count is 18 to 20. To pass, the expected count must fall to about 4 (rate 0.2 %) or below.
- This is post hoc description of a by-product. It is not an evaluation of AC-RS-7 and changes no outcome. The
  binding outcome stays: AC-RS-7 UNEVALUATED.

**A consequence for any revision:** these counts are now *data seen*. Whatever Revision 5 says, its
"data seen before the change" entry must list them, and any new statistical statement must be evaluated on roots
that produced none of them. The reserved negative-control root is still unused, which makes that possible.

## 4. What must not be done

- Raise "9" to a number the data would pass, and call it AC-RS-7 passed. That changes a criterion after seeing data.
- Count the by-product as the evaluation.
- Define "trusted" by looking for a threshold that makes the known counts pass. A definition must come from the
  pre-registered design (the power table of R2-4, written before any data) or from an independent argument.

## 5. Options

### Option A: keep the criterion; define the gate and "trusted"

The rule "count ≤ 9" stays word for word. The missing term gets its definition: a report is **trusted** only if it
passes a second, stricter condition in the gate. The simplest form, A1: *an unplanned detection is a trusted
anomaly report when its p-value is below α_T/n, with α_T = 0.001 per capture; the same for a planned image or alias
line that the declared model says is absent.* Detections between the two levels are still reported, as
"candidate (not trusted)".

- **Where α_T comes from:** R2-4 (pre-data) says the criterion needs a rate "well below 0.3 %". At 0.001 a correct
  system passes all six families with probability 0.9997; at 0.002 only 0.953. 0.001 is also the level already
  used for the 99.9 % detection bands of AC-RS-8. It is a proposal for review, **provisional** until decided.
- **Cost in sensitivity:** a real anomaly must be stronger to be *trusted*: the detection threshold in power rises
  by 10·log₁₀[F⁻¹(0.001/n)/F⁻¹(0.01/n)] = 1.0, 0.85, 0.72 dB for n = 64, 512, 4096 unplanned bins (F(2, 1000)).
  Nothing changes for *detection*; AC-RS-8 and its binding results are untouched.
- **Work:** the M2.4 gate (plan R5.9, an extension of `runner/measurement_gate.py`, protected: integration
  authority), its tests and mutations (R2-C7 names "P_FA × 10 must fail on the calibration set"), then one run on
  the reserved root. The criterion becomes runnable.
- **Risk:** a two-level vocabulary (candidate / trusted) must be carried into reports and lab cases. The heritage
  policy is unaffected (an anomaly report is not a defect classification).
- Variant A2: "trusted" = detected in two independent captures at the same bin. Rate about 0.01²/n, no loss of
  single-capture sensitivity, but every measurement needs a second capture. Not recommended as the default.

### Option B: restate the criterion at the configured level, with an exact binomial band

AC-RS-7 becomes a calibration statement about the detector: *the per-capture false-report rate is not above the
configured level.* Per family, n = 2000, α_f = 0.05/6:

- one-sided: **pass iff count ≤ 31** (P(Bin(2000, 0.01) > 31) = 0.0078 ≤ 0.00833; at 32 it would be 0.0131);
- or two-sided, also catching a detector that reports too rarely: **pass iff 9 ≤ count ≤ 33** (exact size 0.0046).
- Power: a family with true rate 2 % passes with probability 0.083 (one-sided) or 0.149 (two-sided); 2.5 %: 0.002 or
  0.006; 1.5 %: 0.62 or 0.75. The test cannot see an inflation below about a factor of two.
- A family in which planned lines are truly absent has two fits that can false-alarm, so its nominal level is up to
  1 − 0.99² = 0.0199 (one-sided limit 55). The nominal level per family must be declared before the run.
- **Consequence:** the claim becomes weaker and different. "Below 1 % with confidence" is replaced by "about 1 %, as
  configured": the lab accepts that one clean capture in a hundred carries a false anomaly report. The word
  "trusted" and the gate leave the criterion. Runnable now, without new production code.
- **Risk:** it is a change of the criterion made after the by-product counts were seen (they sit comfortably inside
  both bands). Evaluated on the unused reserved root it is still a valid new test, but it must be recorded as a
  restated criterion, not as the original one.

### Option C: lower the per-fit level for resampling captures

Set the level used by `component_lines` to 0.001 (or 0.002). The original rule then passes for a correct system.

- **Consequences:** a configuration change (a new candidate version; 8.0.0 is the frozen candidate of the binding
  run). **Every detection also becomes less sensitive** (0.7 to 1.0 dB, as in A, but for all lines, planned ones
  included). The four AC-RS-8 detection statements were pre-registered and passed at 0.01: their bands depend on the
  level, their held-out roots are spent, and they would have to be re-registered and re-run on new roots. The LAB-RS
  lab cases run under 8.0.0.
- Same statistical effect on false reports as A1, at a much higher cost, and it discards binding evidence.

### Option D: withdraw the criterion and state the gap

AC-RS-7 is withdrawn; the by-product count stays a reported figure; a limitation is registered: *M2.4 makes no
tested claim about false image, alias or anomaly reports on clean converters; the detector's configured level is
1 % per capture and unplanned detections are not gated.*

- **Consequences:** no work, no risk of a post hoc rule. But R3-6 of the pre-registration names AC-RS-7 as "the only
  control" against over-detection (the 15 dB detection band cannot see it). Withdrawing it leaves over-detection
  with no control at all, and M2.4 cannot be stated complete on false reports.

### Side by side

| | A: define "trusted" | B: restate at 0.01 | C: lower the level | D: withdraw |
|---|---|---|---|---|
| Criterion text changes | no (a definition is added) | yes | no | removed |
| Claim kept ("below 1 % with confidence") | yes | no | yes | no |
| New production code | gate (R5.9) | none | configuration + re-runs | none |
| Binding AC-RS-8 results | kept | kept | **invalidated (4 statements)** | kept |
| Sensitivity | trusted reports only: −0.7 to −1.0 dB | unchanged | all detections: −0.7 to −1.0 dB | unchanged |
| Over-detection control (R3-6) | yes, on trusted reports | yes, factor ≥ 2 only | yes | **none** |
| Runnable | after the gate exists | now | after re-registration | — |

## 6. Engineering recommendation

**Option A1, with the band of option B added as a separate reported calibration statement.**

Reasoning:
1. The criterion is sound and its intent is clear: what the lab presents as a trusted finding should rarely be
   false. What is missing is the definition the criterion always depended on. Supplying it is completing the
   specification; raising the limit (B) or removing the rule (D) is abandoning it.
2. A keeps the pre-registered rule untouched, so nothing is changed after seeing data. The one new number (α_T) is
   derived from the pre-data power table, not from the counts.
3. A costs under 1 dB, and only for the label "trusted". C costs the same for every detection and throws away the
   binding AC-RS-8 detection evidence.
4. B alone leaves a lab in which 1 % of clean captures carry an unqualified false anomaly. But B's band is the right
   check that the *ungated* detector sits at its configured level (the by-product suggests it does), and it catches
   a detector broken upwards by a factor of two or more. It costs nothing extra in the same run. I recommend it as a
   **reported** statement with a declared band, not as an acceptance criterion, precisely because the counts have
   been seen.
5. Until the gate exists AC-RS-7 stays UNEVALUATED. That is the honest state and it should not be hurried.

What I am not certain of: whether one stricter p-value level is the right meaning of "trusted" for image and alias
reports on *planned* lines (their fits and line counts differ from the unplanned ones); and whether the reviewer
prefers α_T = 0.001 or a value tied to the number of families. Both are questions for the review, listed in
section 8.

## 7. Revision 5 text each option would need (proposals; none applied)

Every variant carries the same "data seen" entry:

> *Data seen before this change:* the by-product counts of captures with an unplanned anomaly report in the
> rehearsal (202 of 20 000) and in the binding run (182 of 20 000; per set 15 to 24), `results/m2.4/`. No capture of
> the six AC-RS-7 families has been generated. Root 837007940343446286 is unused.

**A (recommended).**

> **R5-1 AC-RS-7: definition of "trusted" (the criterion is unchanged).** The quantity, the six families, n = 2000
> and the rule "pass iff count ≤ 9 per family" stand as in Revisions 2 and 3. *Trusted report:* a line of
> `component_lines` whose status is `black_box_anomaly`, or a planned image or alias line that the declared model of
> the family says is absent and that is detected, **and** whose detection p-value is below α_T/m, where m is the
> number of lines sharing the fit's union bound and **α_T = 0.001** per capture. A detection that does not meet this
> is reported as "candidate (not trusted)" and is not counted. α_T is derived from R2-4 ("well below 0.3 %"): at a
> true rate of 0.001 all six families pass with probability 0.9997. *Estimator:* production route B and the M2.4
> gate (plan R5.9) implementing this definition. *Mutations:* α_T × 10 must fail on the calibration set; the gate
> removed must fail. *Roots:* calibration 837007940343446286; held-out derived from the freeze commit of the
> revision that contains the gate. AC-RS-7 is UNEVALUATED until that run.
>
> **R5-2 Reported, not judged: level of the ungated detector.** In the same captures, per family, the number of
> captures with at least one detection at the configured level (candidate or trusted) is reported with the band
> [9, 33] of Bin(2000, 0.01) (exact two-sided size 0.0046 per family), or the band of the declared nominal level
> where planned absent lines add a fit. A count outside the band is reported as "detector level not confirmed". It
> enters no outcome.

**B.**

> **R5-1 AC-RS-7 restated.** *Quantity:* per family, the number of captures with at least one false image, alias or
> anomaly report of `component_lines` at the configured level (no gate; the word "trusted" is removed). *Rule:*
> pass iff 9 ≤ count ≤ 33 of 2000 where the family's nominal per-capture level is 0.01 (exact two-sided binomial
> band, α_f = 0.05/6, size 0.0046); for a family with planned absent lines the band of its declared nominal level
> (at most 0.0199) computed the same way and listed before the run. *Claim:* the false-report rate is the
> configured rate; the earlier claim "below 1 % with confidence" is **withdrawn**. *Power:* 0.85 against a rate of
> 2 %. The original rule (count ≤ 9) is recorded as not met by design and is not evaluated.

**C.**

> **R5-1 Detection level for resampling captures.** `component_lines` uses a per-fit false-alarm probability of
> 0.001 (configuration candidate 9.0.0, key `measurement_validity.lines.false_alarm_probability_resampling`).
> AC-RS-7 stands as written. The four AC-RS-8 detection statements are re-registered at the new level (bands
> recomputed from the non-central F law) and re-run on new roots; their binding results at 0.01 remain recorded and
> no longer support the configuration in force.

**D.**

> **R5-1 AC-RS-7 withdrawn.** The criterion cannot be met at the configured detection level and no gate defines
> "trusted". M2.4 makes no tested claim about false image, alias or anomaly reports on negative controls. The
> by-product count stays a reported figure. Limitation to be registered: unplanned detections are ungated; about
> 1 % of clean captures carry a `black_box_anomaly` report. R3-6 is amended: over-detection has no control. Root
> 837007940343446286 is released unused.

## 8. Questions for the reviewer

1. Is a single stricter level α_T an acceptable definition of "trusted", and is 0.001 the right value?
2. For planned image and alias lines that are truly absent: same level, or a separate statement?
3. Should the band of R5-2 be an acceptance statement after all (then on roots that produced no seen count)?
4. Who implements the gate (plan R5.9 assigns `measurement_gate.py` to the integration authority)?

## 9. Sources

`docs/M2_4_PREREGISTRATION.md` (AC-RS-7; R2-4; R2-C7; R3-5, R3-6; R4-2, R4-3); `docs/M2_4_MATHEMATICAL_REVIEW.md`
§2.1, §4; `docs/MATHEMATICAL_CONTRACTS.md` Round-9 decisions; `src/dsp_lab/analysis/resampling.py`
(`component_lines`, `_union_detected`); `src/dsp_lab/configs/` 8.0.0 (`lines.false_alarm_probability` 0.01);
`results/m2.4/rehearsal/` and `results/m2.4/binding/` (`calibration_run_001.json`, `held_out_result.json`, field
`by_product_captures_with_unplanned_anomaly_report`). Binomial and F figures: SciPy 1.18.1, exact laws.
