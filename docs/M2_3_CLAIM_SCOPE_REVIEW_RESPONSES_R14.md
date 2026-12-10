# M2.3 line-claim gate: answers to the open review questions on claim scope (round 14)

| | |
|---|---|
| Authority | TASK.md round 14, section 11: concise answers on resolution-cell measurements, model-resolved claims, conditional spectral aggregates, unmodelled neighbouring components, white-noise-conditional claims, LAB-NLA-008 and the applicability of R-2; "clearly distinguish resolution-cell content from an independently resolved spectral line"; Revision 1 stays the production default; no new calibration or binding experiment |
| Status | **Answers for the independent reviewer. Nothing is decided or changed.** Gate revision 1 stays the default; revision 2.1 (code revision 3) stays opt-in. No gate rule, threshold, label, configuration, contract, lab case or production module is changed. No experiment, root or seed |
| Answers | the open items of `docs/M2_3_CLAIM_SCOPE_REVIEW_PACKAGE.md` section 7 (and `docs/M2_3_GATE_SCOPE_REVIEW.md` section 8) |
| Labels | **[fact]** committed evidence, cited by section · **[inf]** inference or code reading, not executed · **[rec]** engineering recommendation, not adopted |

## 0. Two notions that must stay apart

| | **Resolution-cell content** θ_cell | **Independently resolved spectral line** θ_L |
|---|---|---|
| Definition | hann-weighted sum of all deterministic content within ±2 bins of f: θ_L + Σ a_k K(Δ_k) | the component at f alone |
| K(Δ) | 0.96 at 0.25 bin, 0.85 at 0.5, 0.50 at 1, 0.17 at 1.5, 0 at 2 [fact: package s. 2] | — |
| The hann estimate is unbiased for it | always | only if nothing else lies within ±2 bins |
| Who can establish it | the record: it is what the estimator measures | **not the record**: it needs evidence from outside the fit (section 4) |
| Label today | a stated (`permitted`) hann claim, scope "resolution cell" | **none**. `resolved` (proposed `model_resolved`) is relative to the declared model only |
| Misreading | — | a cell claim read as θ_L misses 13 % to 68 % (nominal 5 %) [fact: E-G3 X, E-G4] |

- An **independently resolved line** needs evidence, not taken from the record's own fit, that the cell holds only
  that line. Three sources can supply it:
  - a declared stimulus or device content, checked against the plan;
  - a longer record, which makes the cell narrower;
  - a second, independent measurement.
- **No DSP-Lab record today carries such evidence.** For the synthetic lab fixtures the declared model is complete by
  construction. The one exception is LAB-OSC-003, which omits weak sidebands [fact: package s. 4].

## 1. Resolution-cell measurements (package item 1, carried from round 10)

**Question.** May a hann claim whose scope is its resolution cell be `permitted`?

**Answer.**
- As a confidence statement about θ_cell, the claim is valid at the nominal rate:
  - modelled neighbours at 2 to 4 bins: 15/300, 14/299, 14/300, 14/300 missed;
  - beyond the cell: 50/1106 unmodelled and 137/3199 modelled missed;
  - [fact: E-G3 M, E-G4].
- As a statement about θ_L, it fails exactly as K(Δ) predicts. Observed: 80/294, 85/126 and 24/179 missed, against
  predicted 0.289, 0.654 and 0.161 [fact: E-G3 X].
- [rec] Keep `permitted`, on three conditions:
  - the scope travels with each claim and each aggregate that contains it ("cell quantity, ±2 bins");
  - no report calls it a line amplitude;
  - a reading as a line amplitude requires a plan-declared assumption ("no other component within 2 bins of a
    modelled line"), checked against the stimulus plan and recorded with the claim.
- With that assumption the claim is about θ_L, but conditional on a *declared* assumption, not one checked by the
  record. Without it, the report says "cell quantity".
- **Lab cases [fact: census r13]:** 5 `cell` lines, all in LAB-ALIAS-003, carry 1.4 % to 1.8 % of intended power.
  Their neighbours are modelled: unbiased, errors correlated by at most 1/6.

## 2. Model-resolved claims (`model_resolved`; package item 4)

- `resolved` means only this: "the declared model puts no other component within 2h = 4 bins" [fact: package s. 1].
  It says nothing about unmodelled content.
- E-G4 shows the word misleads. Claims labelled `resolved` with an unmodelled component at 1 and 1.5 bins missed
  115/179 and 37/237 [fact].
- [rec]
  - Rename to `model_resolved` before any report shows it.
  - Keep the 4-bin threshold: cells are then disjoint and the noise correlation is below 0.01 [fact: scope review
    s. 2.3].
  - Never present `model_resolved` as "independently resolved".
- The label stays descriptive. No gate or entry-point function calls `line_scope.py` [fact].
- Census r13 [fact]: of 394 amplitude claims, 252 `resolved`, 5 `cell`, 6 `conditional`, 131 not stated.

## 3. Conditional spectral aggregates (package items 2 and 3)

**Today [fact].**
- Revision 1 counts every line whose claim is not withheld.
- Revision 2.1 (opt-in) applies R-2: rectangular and N < 512 lines are listed, not counted. White-noise-conditional
  lines are still counted.

**[rec] Presentation:**
- An aggregate printed without a qualifier contains only claims stated without condition. If any contributing line
  is `cell`, it is labelled "sum of cell quantities".
- Each condition has its own labelled aggregate, which is never added to the unconditional one.
- Every line is in exactly one counted class, or listed with its reason.
- A verdict may use a conditional aggregate only if the lab case declares that condition as an assumption.
- Treat all three conditions alike in presentation (see section 7 for R-2).

**Effect on the lab cases [inf: census r13 and code reading; the change does not exist].**
- Two aggregates of one call are relabelled: LAB-NLA-008, `r0`.
- No verdict changes.
- The cost falls on real measurements made without a noise reference, whose aggregates would all become conditional.

## 4. Unmodelled neighbouring components (package item 5; package s. 4)

- **Inside the cell, the record cannot see them.**
  - To bias a claim by less than 0.25 sd, a component must be below 0.29 sd at 0.5 bin, 0.5 sd at 1 bin and 1.5 sd at
    1.5 bins. That is below detectability.
  - Any component large enough to detect is large enough to bias, and no statistic of the same record separates it
    [fact: package s. 4].
- **Outside the cell,** the residual check bounds the bias at about 0.23 sd at its a₅₀ = 8.6 sd. But the check's
  power is **uncalibrated**: the bound rests on a₅₀, not on a proof [fact].
- **Consequence [inf].** "No unmodelled neighbour" can come only from outside the record: a declaration, a longer
  record or an independent measurement (section 0). This is why the record alone never makes a line independently
  resolved.
- **Census r13 [fact]:**
  - passed 371, excess 4, not feasible 19.
  - The excess lines (LAB-OSC-003; LAB-ALIAS-005 call 1) are withheld.
  - A pass bounds nothing inside any cell.
- **Still open, not authorised this round:**
  - calibration of the residual check;
  - the unsampled cells: 1.5 to 2.5 bins at low level; neighbours stronger than the line; neighbours with coloured noise.

## 5. White-noise-conditional claims (package items 2 and 6; package s. 5)

- **They arise** when there is no noise reference, the reference is too short, or the gate was not given it
  (`NOISE_MODEL_UNVERIFIED`).
- **Estimates stay unbiased.** The condition affects:
  - the interval;
  - the detection threshold;
  - through "detected", which lines enter an aggregate.
- **Evidence for the gate: none.** E-G2, E-G3 and E-G4 used white noise with a 2048-sample reference in every cell.
  M2.6 E6-LP is related evidence only [fact].
- [rec] Keep them out of the unconditional aggregate. Show them in an aggregate labelled "conditional on white noise".
  Synthetic fixtures can declare white noise as a case assumption, because their noise is white by construction.
- **Extent [fact]:** 1 case of 198, one call of 36, 8 lines (6 counted).
- **Coverage under coloured noise is not measured,** and nothing here claims it. A coloured-noise population for the
  gate (item 6) stays open and is not authorised.

## 6. LAB-NLA-008 (package s. 6)

- **[fact]**
  - Calls `r0` (no reference) and `r1` (with reference) measure the same capture.
  - Their aggregates are identical: identified alias power 8.900462 × 10⁻⁷; intended power 0.3026831.
  - `r0`'s aggregates are 100 % white-noise-conditional.
- **[inf: code reading, lines 590 to 607; not executed]**
  - The case never reads `r0`'s aggregate values, and it runs under revision 1.
  - So neither proposal changes its verdict: labelled aggregates, or R-2 extended to white noise.
- **[rec]** Make it the regression fixture for labelled conditional aggregates:
  - `r0` unconditional aggregate: empty;
  - `r0` white-noise-conditional aggregate = `r1` unconditional aggregate (same capture).

## 7. Applicability of R-2

| Situation | Does R-2 apply? [fact: `M2_3_GATE_REVISION_2_CORRECTION.md` s. 3.2; scope review s. 5] |
|---|---|
| Revision 1, the production default | **No.** Revision 1 has no R-2 |
| Revision 2.1 (opt-in), `LEAKAGE_NOT_BOUNDED` (rectangular) | **Yes:** listed, never counted; amplitude still reported |
| Revision 2.1, `NEIGHBOUR_CHECK_NOT_ASSESSED` (N < 512) | **Yes**, as above |
| Revision 2.1, `NOISE_MODEL_UNVERIFIED` (white noise) | **No:** counted, as in revisions 1 and 2 |
| A stated hann claim with an unmodelled neighbour inside its cell | **No.** The claim is not conditional, so R-2 cannot see it (this is question 1) |
| `cell` lines (neighbour modelled) | **No:** unbiased, counted |
| The 12 gated lab cases | fires on **0** lines (all hann, N ≥ 512) [fact: census r13] |

- **Why R-2 exists [fact].**
  - E-G2 at N = 256: 0.045 missed without a neighbour, 0.10 to 0.80 with one.
  - E-G3: rectangular 0.041 against 0.135; N < 512 0.048 against 0.320.
  - The record cannot tell the cases apart.
- **[rec] Do not extend R-2 to white noise.** That would delete every aggregate of every measurement made without a
  reference. Instead, replace "listed, not counted" with labelled conditional aggregates for all three conditions.
  This also softens R-2: the rectangular and N < 512 lines reappear, labelled.
- That is a later, reviewed change of the opt-in entry point. **Not implemented.**

## 8. Decisions requested (reviewer; none is taken here)

1. Cell-scoped hann claims stay `permitted`, with the scope carried per claim and per aggregate; a line-amplitude
   reading requires a plan-declared "no other component within 2 bins" assumption (section 1).
2. Rename `resolved` to `model_resolved`; keep 4 bins (section 2).
3. Labelled conditional aggregates for all three conditions, instead of extending R-2 (sections 3, 7).
4. LAB-NLA-008 `r0`/`r1` as the regression fixture for item 3 (section 6).
5. Still open, not authorised:
   - residual-check calibration;
   - a coloured-noise population for the gate;
   - window choice, coherent rectangular designs, N > 4096.

Owner: none. Switching the default stays out of scope until items 1 and 3 are decided and the four lab cases of the
round-9 package section 7 are re-specified.
