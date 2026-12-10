# M2.3 spectral claim scope: CS-1 to CS-8 on the opt-in measurement revision (round 16, reviewer decision C8)

C8 of the round 16 checkpoint 1 direction: "Proceed with CS-1–CS-8 on the opt-in measurement revision. Preserve
revision 1 as the default." The requirements are those of `docs/M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md` section 3.
This is a conditional engineering decision. Revision 1 is still the default, and no lab case, gate or default uses
the new code.

## 1. What was implemented

- **`src/dsp_lab/runner/claim_scope.py` (new, opt-in).** `identify()` calls the gated entry point at gate revision 2.1
  (`aliasing_entry.identify(..., gate_revision=3)`), then replaces revision 2.1's aggregation with labelled
  aggregates:
  - `aggregates` (condition `none`) holds only lines stated without condition.
  - `conditional_aggregates` has three labelled aggregates: `white_noise`, `leakage_not_bounded` and
    `neighbour_check_not_assessed`.
  - Every counted line is in exactly one of these four. Every other line is in `claim_scope.not_counted`, with its
    reason.
  - `claim_scope_text()` prints the aggregates, and `aggregate_for_verdict()` is the reader a verdict uses.
- **The entry point is not changed.** `aliasing_entry.py` is byte-identical to its frozen round-10 text, which the
  existing guard `test_gate_and_entry_point_sources_are_the_d7b8737_text` checks.
  - The new module evaluates the analysis and the gate a second time to reach the line measurement, which the
    frozen entry point does not return.
  - It compares the two gate records and raises `CLAIM_SCOPE_RECORD_MISMATCH` if they differ.
  - The cost is a second analysis on the opt-in path only.
- **`line_scope.classify(..., claim_scope=True)`** names the label `model_resolved` (D1). Without the keyword the
  output is exactly as before, so the committed round-13 census still reproduces.

**Implementer's choices, for the reviewer:**
- **S7.** A line conditional on two or more of the three conditions is listed and counted in no aggregate, because
  CS-1 allows one condition per aggregate. Example: rectangular weighting with no noise reference. No lab case has
  such a line (section 3).
- **S8.** An aggregate that counts no line prints "nothing counted (not a statement of absence)" instead of the
  number 0. The value stored in the record is still 0.0.
- **S9.** The M2.1 fundamental-inference status vocabulary in the report templates (`status resolved /
  resolved_by_hint / ambiguous`) is not a line-claim label and is not renamed. Renaming it would change revision 1's
  reports (CS-8). The CS-5 text check allows exactly that phrase.

## 2. Requirement by requirement

| ID | Requirement | Test | Result (Linux, this session) |
|---|---|---|---|
| CS-1 | each aggregate carries exactly one `condition` | M23-CS-R16-01, 01b; lab-wide script | **verified**: 4 census setups; all **36 gated calls in 12 lab cases**: 0 failures |
| CS-2 | the unconditional aggregate holds only unconditional claims | M23-CS-R16-02 (one conditional line) | **verified** |
| CS-3 | no conditional aggregate printed without its condition | M23-CS-R16-03 (LAB-NLA-008 r0); lab-wide | **verified**: 0 failing calls |
| CS-4 | cell content labelled "sum of cell quantities" | M23-CS-R16-04 (LAB-ALIAS-003: cell lines 2, 2, 1 = the census's five) | **verified** |
| CS-5 | `model_resolved` replaces `resolved`; never "resolved" alone | M23-CS-R16-05, 05b; lab-wide | **verified** (choice S9) |
| CS-6 | a verdict on a conditional aggregate needs the declaration, otherwise ERROR | M23-CS-R16-06 (framework run gives ERROR, code CONDITION_NOT_DECLARED) | **verified** |
| CS-7 | LAB-NLA-008: r0 unconditional empty; r0 white-noise aggregate equals r1 unconditional | M23-CS-R16-07 | **verified**: same lines; alias, intended and image powers exactly equal |
| CS-8 | revision 1's verdicts unchanged in all 198 lab cases | full `validate-lab` at `ebcc0ff` and `850fab0` | **verified**: 198/198 PASS on both; all 198 cases identical in verdict, all 1901 checks (measured, expected, verdict) and stimulus hashes |

- Evidence: `results/research/m2_3/claim_scope_cs_r16.json` (lab-wide, clean tree at `850fab0`) and
  `results/research/m2_3/claim_scope_cs8_lab_regression_r16.json` (CS-8; the two reports' SHA-256 are recorded).
- **Mutation check (verified).** Seven hand mutations are each caught by at least one test: conditional lines
  summed unconditionally; the condition not printed; no declaration check; `resolved` kept; a multi-condition line
  counted; the cell label dropped; the second evaluation not compared.
- **Regressions run:** the new file (13 passed) and the gate-revision-2 mutants, censuses and scope tests
  (119 passed in total).

## 3. What the lab cases show under the claim scope (descriptive, nothing judged)

- **36 gated calls in 12 cases.** 243 counted lines are unconditional and 6 are white-noise-conditional, all in
  LAB-NLA-008 r0. No line is conditional on leakage or on the neighbour check, and none is conditional on two
  conditions. 84 lines are not counted (withheld, not detected, collision, inconsistent, or mixed/edge), each listed
  with its reason.
- **Only LAB-NLA-008 has a conditional aggregate.** This matches the round-12 and round-13 censuses: one case of
  198 is affected, and no verdict reads the affected aggregate.

## 4. Not done, not authorised, or open

- The default is not switched. That needs the owner, after the reviewer, and stays a separate decision.
- No lab case uses `aggregate_for_verdict` yet. Moving case verdicts onto it would be a change to the lab cases, for
  a later revision.
- These stay open (package s4): calibration of the residual check, a coloured-noise population, and window choice
  and N > 4096. No calibration was launched.
- macOS and Windows have not been run. They go into the next consolidated CI run.

## Round 16 checkpoint 3: principles S7–S9 approved (reviewer, CP2 direction s4)

- **S7** (a multi-condition line counts in no aggregate, listed with its reason) and **S9** (M2.1's vocabulary kept;
  claim terms only inside this opt-in contract and version) were already implemented as submitted.
- **S8 gap found and fixed (F-R16-5, verified).** The report text printed "nothing counted" for an empty aggregate,
  but `aggregate_for_verdict` returned the stored 0.0, so a threshold verdict on an empty aggregate would have passed.
  It now raises `NO_QUALIFYING_MEASUREMENTS`, so such a case is ERROR, never PASS; the stored fields are unchanged
  (M23-CS-R16-07 still holds). Regression test M23-CS-R16-09; with the check removed it fails. No lab case calls the
  reader, so revision 1's 198 verdicts cannot change (CS-8; confirmed by the checkpoint 3 lab run).
