# M2.3 spectral claim scope: final decision package (round 15)

| | |
|---|---|
| Authority | TASK.md round 15, section 10 |
| Status | **For the independent reviewer. Nothing is decided or changed.** Gate revision 1 stays the production default; revision 2.1 stays opt-in. No rule, threshold, label, configuration, contract, lab case or production module is changed. No calibration experiment is launched |
| Built on | `M2_3_CLAIM_SCOPE_REVIEW_RESPONSES_R14.md` (answers and evidence), `M2_3_CLAIM_SCOPE_REVIEW_PACKAGE.md`, `M2_3_GATE_SCOPE_REVIEW.md`. Round 15 consolidates them into decisions and the requirements that would follow; no new evidence was needed |
| Reviewer's provisional view (round 15 s10) | the distinction between resolution-cell measurements, independently resolved lines and model-resolved claims is supported. Provisional support is not acceptance |

## 1. Three kinds of claim

| Kind | What it states | Who can establish it | Label |
|---|---|---|---|
| **Cell measurement** θ_cell | the hann-weighted content within ±2 bins of f | the record (it is what the estimator measures) | stated; scope "resolution cell" |
| **Model-resolved** | "the declared model puts nothing else within 4 bins" | the declared model, not the record | `model_resolved` (today `resolved`) |
| **Independently resolved line** θ_L | the component at f alone | only evidence from outside the fit: a declared and checked stimulus, a longer record, or a second measurement | none today; no DSP-Lab record carries such evidence |

## 2. Decisions

| # | Item | Proposal (round 14 recommendation, unchanged) | Evidence | Decides |
|---|---|---|---|---|
| D1 | **`model_resolved`** | Rename `resolved` to `model_resolved` before any report shows it. Keep the 4-bin rule. Never present it as independently resolved | E-G4: `resolved` claims with an unmodelled component at 1 and 1.5 bins missed 115/179 and 37/237; census: 252 of 394 claims carry the label | Reviewer |
| D2 | **Cell measurements** | Stay `permitted`, with the scope carried by every claim and every aggregate; reading one as a line amplitude needs a plan-declared "no other component within 2 bins", checked against the stimulus plan and recorded with the claim | E-G3 M, E-G4: nominal coverage for θ_cell; E-G3 X: 13-68 % missed as θ_L, as K(Δ) predicts | Reviewer |
| D3 | **Conditional spectral aggregates** | Every condition gets its own labelled aggregate, never added to the unconditional one; an aggregate printed without a qualifier contains only unconditional claims; every line is in exactly one counted class or listed with its reason; a verdict may use a conditional aggregate only if the lab case declares the condition | Census r13: 2 aggregates of one call relabelled (LAB-NLA-008 `r0`); no verdict changes (code reading) | Reviewer |
| D4 | **Unknown neighbouring components** | State in every report that the record cannot see a neighbour inside the cell; "no unmodelled neighbour" may come only from outside the record (D2's declaration, a longer record, a second measurement) | Package s4: any neighbour large enough to detect is large enough to bias; outside the cell the residual check's power is uncalibrated | Reviewer |
| D5 | **LAB-NLA-008** | The regression fixture for D3: `r0` (no reference) unconditional aggregate empty, its white-noise-conditional aggregate equal to `r1`'s unconditional aggregate (same capture) | `r0` and `r1` aggregates identical (8.900462 × 10⁻⁷, 0.3026831); `r0` is 100 % white-noise-conditional; the case reads neither (lines 590-607) | Reviewer |
| D6 | **White-noise assumptions** | Keep white-noise-conditional claims out of the unconditional aggregate; show them in "conditional on white noise". A synthetic fixture may declare white noise as a case assumption | Gate evidence used white noise with a reference in every cell; 1 case of 198 affected; coverage under coloured noise not measured and not claimed | Reviewer |
| D7 | **R-2 applicability** | Do not extend R-2 to white noise (it would delete every aggregate of every measurement without a reference); replace "listed, not counted" with D3's labelled aggregates for all three conditions | R-2 table (round 14 s7): revision 1 has no R-2; revision 2.1 applies it to rectangular and N < 512, fires on 0 lines in the 12 gated cases | Reviewer |

## 3. Conditional measurements must not become unconditional accuracy claims

**Today (verified by the round 13 census and round 14 code reading):** revision 1, the default, counts every line whose
claim is not withheld, including white-noise-conditional lines. So a measurement made without a noise reference can
today contribute to an aggregate printed without a qualifier. Revision 2.1 lists rectangular and N < 512 lines but still
counts white-noise-conditional ones. Nothing in the record prevents a reader from taking such an aggregate as an
unconditional accuracy statement.

**Requirements if D3, D6 and D7 are accepted** (to be implemented only after the reviewer's decision, as a revision of the
opt-in entry point first; revision 1 stays the default until the owner switches it):

| ID (proposed) | Requirement | Acceptance test |
|---|---|---|
| CS-1 | Each aggregate carries a `condition` field: `none`, `white_noise`, `leakage_not_bounded`, `neighbour_check_not_assessed` | every aggregate in every gated lab case has exactly one value |
| CS-2 | The unconditional aggregate (`condition: none`) contains only claims stated without condition | a fixture with one conditional line: it is absent from the unconditional sum and present in its own |
| CS-3 | A report never prints a conditional aggregate without its condition beside it | report text check on LAB-NLA-008 `r0` |
| CS-4 | Cell-scoped content is labelled "sum of cell quantities" wherever it enters an aggregate | LAB-ALIAS-003's five `cell` lines |
| CS-5 | `model_resolved` appears wherever `resolved` does today; "resolved" alone never appears in a report | text check over every report template |
| CS-6 | A verdict that uses a conditional aggregate requires the case to declare the condition; otherwise ERROR (missing data never passes) | a case without the declaration |
| CS-7 | LAB-NLA-008: `r0` unconditional empty, `r0` white-noise aggregate = `r1` unconditional | D5 |
| CS-8 | Revision 1's verdicts unchanged in all 198 lab cases | full regression |

## 4. Still open and not authorised

- Calibration of the residual check (its a₅₀ is not a proof).
- A coloured-noise population for the gate.
- Window choice, coherent rectangular designs, N > 4096.

No calibration experiment is launched without approval (TASK.md round 15 s10).

## 5. Owner

Nothing to decide now. Switching the default from revision 1 stays out of scope until D2 and D3 are decided and the
four lab cases of the round-9 package section 7 are re-specified.
