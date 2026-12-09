# Round 13: M2.3 and M2.4 workstreams (summary for the integration authority)

Continues the two workstreams that stopped in round 12 on a model usage limit (TASK.md sections 10, 11, 14). Work
done in worktree `wt/m234-r13`, pushed to `development/m2-advanced`. **Claude implements; ChatGPT reviews
independently; the owner retains final approval.** Nothing was merged into `main`, promoted or integrated; no
production DSP, default, configuration, contract, lab case, register or other repository changed; no binding
experiment; no reserved root or seed used. Round-12 work and evidence are kept as they were; nothing was restarted.

## Commits

| Commit | What | CI |
|---|---|---|
| `db82350` | E-T2 pre-registration, sections 1 to 12 (before any script) | docs only |
| `0264e04` | scripts (`e_t2_design_check.py`, `e_t1_free_law_check.py`, `m2_3_claim_scope_census_r13.py`) and 12 tests | **the one code push**: routine run 48429735988 (it superseded run 48429557132 of the other session's `df14f76`, which `0264e04` contains) |
| `31e290a`, `ca7a453`, `7b4752a` | results: L0, M2.3 census, V-T2 (each on a clean tree) | results only |
| `2e82972`, `e7ee06f`, this file | E-T2 results section; M2.3 package; this summary | docs only |

## M2.3 (`docs/M2_3_CLAIM_SCOPE_REVIEW_PACKAGE.md`)

- The review package is written: resolved-line labels, resolution-cell measurements, conditional aggregates, unknown
  neighbours, white-noise-conditional claims, LAB-NLA-008. **Revision 1 stays the default.**
- New, read-only census of the 12 gated lab cases under revision 2.1 (36 calls, 394 lines): amplitude claims
  `resolved` 252, `cell` 5, `conditional` 6, not stated 131. `cell` lines in aggregates only in LAB-ALIAS-003
  (1.4 % to 1.8 % of intended power); conditional lines only in LAB-NLA-008.
- **LAB-NLA-008:** its reference-less call's alias and intended aggregates are 100 % white-noise-conditional and
  numerically identical to the referenced twin call (same capture). The case never reads them: labelled conditional
  aggregates would change no verdict (from the code; the change itself does not exist).
- **Limits not concealed:** `resolved` is relative to the declared model; no record excludes an unmodelled
  component inside a ±2-bin cell (E-G3 X and E-G4: 13 % to 68 % of such claims miss the line); the residual
  check's power is uncalibrated; white-noise-conditional claims have no coverage evidence under coloured noise.

## M2.4 (`docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md`)

- **E-T2 pre-registration written from scratch** (the round-12 draft is lost): hypotheses, two-stage rule
  (reject if K₁ ≥ 23 of 12 000; else reject if K₁ + K₂ ≥ 52 of 36 000), law check and hann arm at the end of stage 1
  (before stage 2 is committed), integrity rule, stage transitions, roots (new, label-derived, not reserved),
  reproducibility, cost. **Not run.**
- **Power 0.994 verified independently:** exact convolution 0.994406; round-12 single binomial agrees to 2 × 10⁻¹¹;
  simulation 0.994491 ± 0.000075 (V-T2, root 7656414841855043823, 10⁶ replicates). Size 0.009336. It holds for a
  doubling in all six families; one family doubled is seen with probability 0.082.
- **Overall false-rejection probability ≤ 0.0125** (union bound; simulated 0.0113 for the rectangular rules).
- **Cost:** measured 26 to 62 ms per capture (load 1 to 2): about 32 min under H0 (about 50 min at load 4).
- **Free statistical-law check:** the proposed check needs stored p-values, which no record has; but E-T1's record
  already holds the count at q < 0.01 (its m3 mutant) and the configured-level count. Run at no cost (L0, declared
  before running): **115 of 12 000 at q < 0.01 against 119.3 expected (p = 0.73; ratio 0.80 to 1.16)**; all 12
  per-family counts consistent. This excludes, post hoc, the two law defects that would double the rate at α_T; it
  does not see contamination and does not replace the count at α_T.
- AC-RS-7 and "count ≤ 9 of 2000" retained; AC-RS-7 stays UNEVALUATED.
- Gap closed: the power note cited a hann/rectangular identity test that did not exist; it now exists (M24-ET2-01).

## For the integration authority (not done by me: protected files)

- Add 7656414841855043823 (V-T2) to the spent roots; record 583969405450107196 and 1733417345344713010 (E-T2
  stages) and 1511315349492644234 (E-T2 test label) as reserved for E-T2.
- Regenerate `docs/TEST_INVENTORY.md` (two new test files); LIM-114 closure text for the M2.3 package and the E-T2
  pre-registration; STATUS and the round-13 report.

## Not done, and why

- **E-T2 itself:** awaits the reviewer (placement, (23, 52) or (24, 52), the hann arm) and permission to spend about
  32 to 50 CPU minutes.
- Coloured-noise and residual-check calibration experiments for M2.3: not authorised this round.
- The full regression suite was not run (only the touched and related tests: 12 new, 69 existing, all pass).

## Decisions requested

- **Reviewer, M2.3:** cell scope of a `permitted` hann claim; labelled conditional aggregates vs extending R-2;
  `model_resolved`.
- **Reviewer, M2.4:** approve E-T2 as registered (or with (24, 52)); its placement relative to a Revision-5 binding
  run.
- **Owner:** permission for the E-T2 run once reviewed.
