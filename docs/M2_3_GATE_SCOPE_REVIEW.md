# M2.3 line-claim gate: review of the scope of claims (round 11, OWNER-029)

**Authority.** OWNER-029: "Retain gate revision 1 as the production default. Revision 2.1 may remain an opt-in
candidate. Review the scope of Hann resolution-cell claims. Clearly distinguish resolved components from unresolved
spectral content. Review exclusion of conditional claims from unconditional aggregate measurements. Preserve failed
E-G2 evidence."

**Status.** A review note for the independent reviewer and the integration authority. Branch `work/gate-scope` from
`d7b8737`. **It decides no switch-over.** Revision 1 stays the production default; revision 2.1 (code revision 3)
stays opt-in. No gate rule, threshold, default, configuration, contract or lab case is changed. E-G2 stays recorded
as failed (rule G1, cell U28); its files are untouched.

**Evidence used in sections 1 to 5.** Only (a) deterministic properties of the hann weighting, recomputed by
`tests/analytic/test_line_gate_scope.py`, and (b) the committed E-G3 result
(`results/research/m2_3/gate_revision_2_1_validation.json`; `docs/M2_3_GATE_REVISION_2_1_VALIDATION.md` section 8).
No random number was drawn to write sections 1 to 6. Sections 1 to 6 were committed before the code of section 6.

**Notation.** N record length; one bin = fs/N; Δ spacing in bins; sd = standard deviation of the line estimate
(√λ_max of its covariance block); ρ = line amplitude / sd; κ = amplitude of another component / sd (a neighbour L dB
relative to the line has κ = ρ·10^(L/20)); ε = a bias expressed as a fraction of sd.

## 1. What a hann claim of revision 2.1 asserts

**The estimator.** The record is x = Xθ + u + e: X the regressors of the modelled lines, u every deterministic
component the model does not contain, e noise. The estimate is θ̂ = Bx with B = (XᵀWX)⁻¹XᵀW, so

  E[θ̂_L] = θ_L + B_L u.  (1)

For u = a·cos(2π(f + Δ/N)n + φ) the shift B_L u has length a·K(Δ) (both singular values of B_L C are equal to
a·K(Δ) to 5 digits at N = 1024; the image term is the only difference), with the **hann kernel**

  K(Δ) = |W(Δ)|/W(0) = |sin πΔ| / (πΔ·|1 − Δ²|),  K(0) = 1,  K(1) = 1/2.  (2)

| Δ (bins) | 0.25 | 0.5 | 0.75 | 1 | 1.25 | 1.5 | 1.75 | 1.9 | 2 | 2.36 | 2.5 | 3 | 3.41 | 4 | 4.43 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| K(Δ) | 0.960 | 0.849 | 0.686 | 0.500 | 0.320 | 0.170 | 0.062 | 0.020 | 0 | 0.0267 | 0.0243 | 0 | 0.0084 | 0 | 0.0038 |

Main lobe: |Δ| < 2 (first zero at 2). Side lobes: peaks 0.0267, 0.0084, 0.0038, 0.0020 at 2.36, 3.41, 4.43, 5.44
bins; envelope K(Δ) ≤ 1/(πΔ(Δ² − 1)) for Δ > 1, that is Δ⁻³ (18 dB per octave).

**The estimand.** By (1) the estimate is unbiased, and its interval nominal under the noise model, for the
**cell quantity**

  θ_cell = θ_L + Σ_k a_k K(Δ_k) (rotated by each component's phase),  (3)

the kernel-weighted complex sum of *all* deterministic content around the line frequency. The kernel is not a brick
wall: content at 0.5 bin enters with weight 0.85, at 1 bin with 0.5, at 1.5 bins with 0.17, at the cell edge with 0.

**A hann amplitude or phase claim with status `permitted` or `approximate` therefore asserts:**
1. the interval is a confidence interval for the amplitude (phase) of θ_cell, the hann-weighted content of the
   resolution cell centred on the declared frequency, half-width 2 bins;
2. no *modelled* component lies closer than 2 bins (`OVERLAPPING_COMPONENTS` did not fire), so modelled components
   are removed by the joint fit and add no bias;
3. the residual check found no local excess, which bounds the contribution to (3) of content **beyond** the cell
   (section 2.2).

**It does not assert:**
- that the cell holds one component, or that a component exists at exactly the declared frequency;
- that the amplitude of the declared line alone (θ_L) is inside the interval: that follows only if Σ a_k K(Δ_k) over
  the unmodelled content of the cell is small against sd, and the record cannot show that;
- that no unmodelled component is inside the cell (a passed residual check is not evidence of that; E-G3 X70: 6 of
  300 records flagged at a bias of 2.0 sd);
- anything about where inside the cell the content sits;
- anything when the status is `conditional`, `withheld`, `not_assessed` or `not_applicable`.

The same holds for `presence` ("detected" = the cell quantity is non-zero) and for `non_detection` (the limit A₉₀
is a limit on the cell quantity; unmodelled content in antiphase inside the cell can hide a line above the limit).

## 2. Resolved components and unresolved spectral content

### 2.1 Definitions

Relative to one claimed line, with a weighting of main-lobe half-width h (hann: h = 2 bins):

- **Resolved component.** Another component that the estimator separates from the claimed line, with a stated bound
  on its leakage into the estimate. Two kinds:
  - *(R-m) modelled and at least h bins away.* The joint fit removes it: its leakage into E[θ̂_L] is zero for an
    exact model frequency. What remains is statistical coupling of the two estimates (section 2.3).
  - *(R-u) unmodelled and at least D bins away, D ≥ h.* Its leakage is at most κ·S(D) standard deviations, with
    S(D) = sup over Δ ≥ D of K(Δ) (section 2.2). It is resolved *at level (κ, ε)* when κ·S(D) ≤ ε.
- **Unresolved spectral content.** Deterministic energy closer than h bins to the claimed line that the model does
  not contain. The estimator cannot separate it; by (3) it is attributed to the line with weight K(Δ) between 1 and
  0. No statistic of the same record separates it (two components inside one main lobe are one resolution cell).
- A modelled component closer than h bins is not "unresolved content" in this sense: the gate sees it and withholds
  every claim of both lines (`OVERLAPPING_COMPONENTS`).

### 2.2 Distance at which an unmodelled neighbour biases by less than ε·sd

Bias in standard deviations: δ = κ·K(Δ) ≤ κ·S(D) for every Δ ≥ D. With the envelope, a sufficient condition is

  πD(D² − 1) ≥ κ/ε,  D ≈ (κ/(πε))^(1/3) for large κ/ε.  (4)

Exact thresholds (smallest D ≥ 2 with S(D) ≤ ε/κ, from (2), no envelope; the envelope value is at most 0.4 bin
larger):

| κ (sd) | relative to a line at ρ = 8 | D for ε = 0.1 | D for ε = 0.25 | D for ε = 0.5 |
|---|---|---|---|---|
| 4 | −6 dB | 2.48 | 2.00 | 2.00 |
| 8 | 0 dB | 2.75 | 2.00 | 2.00 |
| 16 | +6 dB | 3.65 | 2.69 | 2.00 |
| 80 | +20 dB | 5.74 | 4.62 | 3.65 |
| 800 | +40 dB | 13.57 | 9.66 | 7.67 |

What ε costs (phase-averaged miss rate of a 95 % interval whose centre is shifted by ε·sd; formula of the
correction note section 2): 0.0506 at ε = 0.1, 0.0536 at 0.25, 0.0645 at 0.5, 0.110 at 1, 0.288 at 2, 0.654 at 4.

**Reading.** Beyond the cell the largest kernel value is 0.0267, so a neighbour up to κ = 0.25/0.0267 = 9.4 sd
(1.4 dB above a line at ρ = 8) is resolved at ε = 0.25 from 2 bins on, wherever it sits. A stronger neighbour needs
distance, growing as the cube root of its level: 20 dB needs 4.6 bins, 40 dB needs 9.7 bins. The gate does not know
κ of an unmodelled component; what it has is the residual check, which in E-G3 flagged every record with a neighbour
of κ ≥ 16 inside its local band (H62, H63, H65, H67, U35, U36, U38, U39: 2400 of 2400) and about a third of the
records at κ = 8 (U34, U37, H64, H66: 409 of 1200). The correction note's a₅₀ = 8.6 sd then gives the bias that
passes: at most 8.6 × 0.0267 = 0.23 sd, predicted miss 0.053. This is bound (R-u) as the gate can state it, and it
rests on the uncalibrated power of the residual check, not on a proof.

**Inside the cell the same arithmetic gives no usable distance.** For δ ≤ 0.25 the neighbour must have
κ ≤ 0.25/K(Δ): 0.29 sd at 0.5 bin, 0.5 sd at 1 bin, 1.5 sd at 1.5 bins, 4.0 sd at 1.75 bins. A component of
0.5 sd is itself undetectable. Any unmodelled component inside the cell that is large enough to detect is large
enough to bias. The cell edge is soft on the inside: K falls from 0.17 at 1.5 bins to 0.062 at 1.75 and 0.020 at
1.9, so content in the last quarter bin behaves like beyond-cell content of the first side lobe.

### 2.3 Modelled neighbours: how far before two claims are independent

Two modelled hann lines Δ ≥ 2 bins apart are unbiased, but their estimates are correlated (the covariance involves
the transform of the squared weights, whose main lobe is 3 bins wide). N = 1024, target at 13713/102400, computed
from the design matrix:

| Δ (bins) | 2 | 2.25 | 2.5 | 3 | 3.5 | 4 | 4.5 | 5 |
|---|---|---|---|---|---|---|---|---|
| largest canonical correlation of the two estimates | 0.167 (= 1/6) | 0.141 | 0.091 | 0 | 0.020 | 0 | 0.008 | 0 |
| sd of the target relative to a single line | 1.000 | 1.003 | 1.002 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

Between 2 and 4 bins the two resolution cells (±2 bins each) overlap: unmodelled content in the overlap enters both
cell quantities, and the two estimates are correlated up to 1/6. From 4 bins = 2h on, the cells are disjoint and the
correlation is below 0.01. E-G3 population M (a modelled neighbour 20 dB above the target): stated amplitude claims
missed 15/300, 14/299, 14/300, 14/300 at 2, 2.5, 3, 4 bins, all nominal; at 1 and 1.5 bins every claim was
withheld. So the overlap between 2 and 4 bins is a matter of **what the claim is about and of independence, not of
coverage** in the sampled case.

## 3. The E-G3 out-of-scope population read with these definitions

Population X (hann, N = 1024, ρ = 8, one unmodelled sinusoid inside the main lobe; declared out of scope before the
run; never judged). All numbers from the committed result file.

| Cell | Δ | level | κ | K(Δ) | bias κ·K (sd) | predicted miss, all records | measured, all records | flagged | **stated amplitude claims missed** | stated phase claims missed |
|---|---|---|---|---|---|---|---|---|---|---|
| X70 | 1 | −6 dB | 4 | 0.500 | 2.00 | 0.289 | 80/300 (0.267) | 6 | **80/294 (0.272)** | 77/277 (0.278) |
| X71 | 1 | 0 dB | 8 | 0.500 | 4.00 | 0.654 | 193/300 (0.643) | 172 | **85/126 (0.675)** | 65/102 (0.637) |
| X72 | 1.5 | 0 dB | 8 | 0.170 | 1.36 | 0.161 | 46/300 (0.153) | 120 | **24/179 (0.134)** | 22/174 (0.126) |
| X73 | 1.5 | +6 dB | 16 | 0.170 | 2.71 | 0.445 | 133/300 (0.443) | 300 | none stated | none stated |

- The "0.13 to 0.68" of the round-10 record is the stated-amplitude column (0.134, 0.272, 0.675).
- Equation (3) explains every row: the miss rate is the one predicted by the bias κ·K(Δ), to within sampling error,
  with and without the residual check's selection. **These are not failures of the interval as an interval for
  θ_cell; they are the interval for θ_cell read as an interval for θ_L.** The experiment scored the truth as the
  target's own amplitude, which is the reading a user makes when the report says "line at f".
- In the terms of section 2.2: these neighbours would need κ ≤ 0.5 (X70, X71) and κ ≤ 1.5 (X72, X73) to bias by
  less than 0.25 sd; they had 4, 8, 8 and 16.
- Contrast, same file, hann, an unmodelled neighbour beyond the cell that passed the check (U34 2.5 bins, U37 6.5,
  H64 3, H66 16.5, H68 and H69 100.5): 66/1389 stated amplitude claims missed (0.048). Largest sampled bias there:
  0.19 sd (U34: 11/190).
- Not sampled by E-G3: an unmodelled hann neighbour between 1.5 and 2.5 bins (the cell edge and the first side-lobe
  peak at 2.36), and 2.5 bins between 0 and 6 dB as a stated claim (H62 and H63 were flagged in all 600 records).

## 4. Is "the resolution cell" an acceptable scope? Arguments for the reviewer

*For accepting it.* (i) It is what the estimator measures; any window-based line estimate has this scope, stated or
not. (ii) The alternative, making hann claims `conditional` too, leaves no unconditional line claim and no
aggregate at all. (iii) With the scope stated, the claim is true of θ_cell at the nominal rate.

*Against accepting it as worded now.* (i) A report line "f = …, amplitude …, permitted" is read as a statement
about a component at f. X shows that reading fails in 13 to 68 % of stated claims when the cell holds another
component of comparable size. (ii) "Permitted" and "resolution cell" are in different places of the record
(`claims[i]` and `scope`); a consumer of the aggregates never sees the scope. (iii) The aggregate
`identified_alias_power` is named as power of identified alias *lines*, not of cells.

*Position of this note (a recommendation, not a decision).* Keep the scope, but make it a property of each claim
and of each aggregate, in words that separate the two notions of section 2.1 (section 6), and never call a cell
quantity a "resolved line" unless the conditions of (R-m) hold for every modelled neighbour. Whether that wording is
enough, or whether a declared-content assumption ("the plan declares that no other component lies within 2 bins of a
modelled line", checked against the stimulus plan and recorded as an assumption) must accompany every hann claim,
is **[open]**.

## 5. Conditional claims and unconditional aggregates

**The claim classes that exist.** A `conditional` claim carries one or more of these conditions:

| Code | Condition | Can the record check it? | In the opt-in aggregates of 2.1 |
|---|---|---|---|
| `LEAKAGE_NOT_BOUNDED` | no unmodelled component (rectangular weighting) | no | listed, not counted (R-2) |
| `NEIGHBOUR_CHECK_NOT_ASSESSED` | no unmodelled neighbour (N < 512) | no (a longer record could) | listed, not counted (R-2) |
| `NOISE_MODEL_UNVERIFIED` | white noise (no reference, or the reference too short) | not this record; a supplied reference of sufficient length can | **counted** (as in revisions 1 and 2) |

**Evidence (committed E-G3, amplitude claims, revision 2.1).** Conditional on no unmodelled component: 133/3238
missed (0.041) when the condition held and 265/1960 (0.135) when it did not (rectangular); 76/1569 (0.048) and
377/1177 (0.320) at N = 256. **There is no committed evidence for the white-noise condition:** E-G2 and E-G3 used
white noise with a 2048-sample reference in every cell, so no claim "conditional on white noise" was produced and
no coloured-noise population was sampled. What is known is the gate's own derivation (the white-noise covariance
mis-states the variance by about the local-to-mean PSD ratio) and the Stage B and M2.6 material it cites.

**Arguments that every conditional claim must leave the unconditional aggregates.**
1. Logic: an aggregate printed without qualifier is an unconditional number. A sum that contains one conditional
   term is conditional on that term's condition, whatever the report says.
2. Consistency: R-2 already removes two of the three classes for exactly this reason. Keeping the third in is an
   asymmetry that needs its own justification.
3. Failure is silent in both cases: coloured noise makes the interval too narrow or too wide by the PSD ratio
   without any flag when no reference exists, exactly as an unflagged neighbour does.
4. The qualifier is lost downstream: `alias_to_signal_db` is consumed by lab-case verdicts as a number.

**Arguments that white-noise-conditional claims may stay (or that exclusion is the wrong tool).**
1. The conditions differ in kind. "No unmodelled component" is a statement about the *device* that no record can
   check. "White noise" is a statement about the *measurement* that the operator can make checkable by supplying a
   reference; the gate then tests it (`colour_test`) and withholds on failure.
2. The conditions differ in what they damage. An unmodelled neighbour biases the **estimate** that is summed.
   Mis-stated noise leaves the estimate unbiased and damages its **uncertainty** and the detection threshold. An
   aggregate of powers of detected lines is affected only through which lines count as detected. (Counter: the
   aggregates carry no uncertainty today, so the damaged part is invisible rather than absent; and "detected"
   decides membership.)
3. Cost: without a reference every line of a measurement is conditional on white noise, so exclusion removes every
   aggregate of every measurement made without a reference. Whether any current lab case is in that position was
   not measured here (the committed switch-over previews do not record condition codes per case). **[open]**
4. Exclusion hides information: "listed, not counted" turns a usable conditional number into no number. A labelled
   conditional aggregate keeps the number and the condition together.

**What a report should show instead of one aggregate (recommendation).**
1. **Counts by claim class**, per measurement and per role (alias, intended, image): stated (`permitted`,
   `approximate`), conditional per condition code, withheld, not assessed, not detected with a limit. With the
   descriptive labels of section 6: resolved, cell, conditional.
2. **The unconditional aggregate**: only claims stated without condition. Its label says "cell quantities" when any
   contributing line is not resolved in the sense of section 6.
3. **Conditional aggregates, each labelled with its condition and never added to the unconditional one**: "plus
   lines conditional on white noise", "plus lines conditional on no unmodelled component". A verdict may use a
   conditional aggregate only if the lab case declares the condition as an assumption of the case.
4. No aggregate silently includes or silently drops a class: every line appears in exactly one counted class or in
   a listed class with its reason.

**Recommendation.** Treat the three conditions alike **in presentation** (item 3: none enters the unconditional
aggregate; each has its own labelled aggregate), rather than extending R-2's "listed, not counted" to white-noise
claims. This removes the asymmetry without deleting numbers, and it also softens R-2: the rectangular and N < 512
lines would reappear in a labelled conditional aggregate. This is a proposal for a later reviewed change of the
opt-in entry point. **Nothing is implemented here**, because any change of the aggregates changes revision-2.1
results, and `runner/aliasing_entry.py` output and the reporting layer are outside this task.

## 6. Descriptive classification (specification; committed before its code)

An opt-in helper, `dsp_lab.runner.line_scope.classify(m, record)`, for a revision-2.1 record. **Purely
descriptive:** it reads the measurement and the gate record, returns a new structure, changes neither, and no gate
or entry-point function calls it. It uses only what the gate already has: the weighting, the exact spacings of the
modelled lines (and of each line to its own image) in bins, the claim statuses and condition codes, and the residual
check outcome.

Per line and per claim (`presence`, `amplitude_interval`, `phase_interval`, `non_detection`), one label:

| Label | When | Meaning |
|---|---|---|
| `conditional` | status `conditional` | valid only under the listed condition(s), which the record cannot check; the reason names each condition code |
| `cell` | status `permitted` or `approximate`, and a modelled line or the line's own image lies closer than **2h** bins | a cell quantity whose resolution cell overlaps the cell of another modelled component |
| `resolved` | status `permitted` or `approximate`, and no modelled line or own image closer than 2h bins (a single line with a distant image included) | a cell quantity whose cell is disjoint from the cell of every modelled component: the line is a resolved component **relative to the model** in the sense (R-m) |
| `not_stated` | `withheld`, `not_assessed`, `not_applicable` | the claim states nothing; no scope |

- **Threshold 2h** (hann: 4 bins; `Fraction`, exact; the boundary Δ = 2h is `resolved`). Derived, not tuned: two
  cells of half-width h are disjoint exactly when the centres are at least 2h apart; section 2.3 shows the estimates
  are then correlated by less than 0.01. It is a descriptive constant, provisional, used by no gate rule.
- **Every stated claim, `resolved` or `cell`, carries `unresolved_content_excluded: false`** and the sentence "the
  claim concerns the content of the line's resolution cell; unmodelled content inside it is not excluded by the
  record". `resolved` therefore never means "protected against population X": an X record with a single modelled
  line is labelled `resolved`, because the record shows nothing else. The label distinguishes *resolved components*
  (other modelled lines, far enough) from the *unresolved content* caveat, which applies to both labels.
- Under revision 2.1 a stated claim implies a leakage-bounded weighting and a feasible, unflagged residual check;
  the helper asserts this and reports the residual check outcome per line. With rectangular weights every
  non-withheld claim is `conditional`.
- A record of another revision is refused (`ValueError`): revisions 1 and 2 carry no scope and state rectangular
  claims without the leakage condition, so the labels would not mean the same.

Whether `resolved` is the right word for "resolved relative to the model", or whether it should be `model_resolved`
or reserved for a plan-declared assumption, is **[open]**.

## 7. Further experiment

See section 9 (added after sections 1 to 6 and the helper were committed).

## 8. Summary of recommendations and open items

Recommendations (none decided here; no switch-over):
1. Keep revision 1 the default and revision 2.1 opt-in (OWNER-029; unchanged).
2. State the scope of a hann claim as in section 1 ("a confidence interval for the hann-weighted content of the
   resolution cell"), per claim and per aggregate, with the two notions of section 2.1 kept apart.
3. Present claim classes separately (section 5): counts by class, the unconditional aggregate, and labelled
   conditional aggregates; treat the white-noise condition like the other two in presentation.
4. Keep the descriptive labels of section 6 out of every gate decision until reviewed.

**[open] for the independent reviewer**
1. Is the resolution-cell scope acceptable for a claim with status `permitted`, given X (0.13 to 0.68 missed when
   read as a claim about the line)? Or must a hann claim also be conditional, or require a plan-declared "no other
   component within 2 bins" assumption?
2. Do claims conditional on white noise leave the unconditional aggregates, and by exclusion (R-2 extended) or by
   labelled conditional aggregates (section 5)?
3. Should R-2 itself become "labelled conditional aggregate" instead of "listed, not counted"?
4. The wording and threshold of the labels of section 6 (`resolved` relative to the model; 2h).
5. The power of the residual check is still not calibrated; bound (R-u) rests on a₅₀.
6. How many current lab cases produce claims conditional on white noise (not measured).
7. Unchanged from round 10: the window choice, coherent rectangular designs, N > 4096, one target frequency.

## 9. Added after the helper and experiment E-G4 (sections 1 to 8 are unchanged)

**Helper.** `src/dsp_lab/runner/line_scope.py` (new module; `classify`, `nearest_modelled`, `resolved_spacing`),
tests `tests/analytic/test_line_gate_scope.py` (59). `runner/line_gate.py` and `runner/aliasing_entry.py` are
byte-identical to `d7b8737` (hash-checked in the tests), so no result of revision 1, 2 or 2.1 and no public signature
changed. Nothing calls the helper.

**Experiment E-G4** (`docs/M2_3_GATE_SCOPE_EXPERIMENT_E_G4.md`; pre-registered, one run, exploratory): hann,
N = 1024, a second component at 1 to 4 bins at 0 and 3 dB, fitted unmodelled and modelled on the same records.
K1, K2, K3 PASS as registered. What it adds to sections 1 to 5:
- Beyond the cell, including the edge (2 bins) and the largest side lobe (2.36), stated claims were nominal
  (unmodelled 50/1106, modelled 137/3199; pooled post hoc).
- Claims labelled `resolved` with an unmodelled component at 1 and 1.5 bins missed 115/179 and 37/237; the same
  records with the component modelled were withheld. **This confirms the warning of section 6: `resolved` is
  relative to the model.** It strengthens open item 4 (the word may mislead; `model_resolved` is the safer name).
- `cell` and `resolved` claims with a modelled neighbour did not differ in coverage (102/2399 against 35/800).
- At 1.75 bins and 0 dB (bias 0.5 sd) no excess was visible: the harmful part of the cell is about ±1.5 bins for a
  neighbour of the line's own level.
- At 3 dB the residual check flagged 96 to 99 % of records at every distance, so almost nothing was stated: the
  evidence for stated hann claims next to a neighbour stronger than the line remains thin (E-G3 item 7 narrowed, not
  closed).
