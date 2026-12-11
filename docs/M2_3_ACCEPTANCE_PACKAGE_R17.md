# M2.3 final acceptance package: opt-in spectral claim scope CS-1..CS-8 (round 17 direction s9, R4-M23)

| Item | Value |
|---|---|
| Submitted for | the reviewer's **independent engineering acceptance** of the opt-in claim-scope measurement revision, within the scope below |
| Not submitted | a default switch; any change to revision 1; any lab case, gate or product verdict reading the new aggregates; production promotion |
| Default | **revision 1 stays the default** (C8, CP2 s3/s4, R4-M23) |
| Code | `src/dsp_lab/runner/claim_scope.py` (opt-in), `runner/line_scope.classify(..., claim_scope=True)`; frozen entry point `aliasing_entry.py` unchanged (guard test) |
| Requirements | `M2_3_CLAIM_SCOPE_DECISION_PACKAGE_R15.md` s3 (CS-1..CS-8); principles S7–S9 approved (CP2 s4) |
| Evidence base | `M2_3_CLAIM_SCOPE_CS_R16.md` (implementation, s2 table, s3 census, S8 fix F-R16-5) |

The four things kept apart: **engineering recommendation** (accept the opt-in revision as complete for its scope),
**verified acceptance** (the reviewer's, not given yet), **owner authorisation** (none needed for an opt-in revision;
a default switch needs one), **production release approval** (none; nothing is released).

## 1. Requirement-by-requirement evidence

| ID | Requirement | Tests (stable IDs) | Evidence | Status |
|---|---|---|---|---|
| CS-1 | each aggregate carries exactly one condition | M23-CS-R16-01, 01b | 36 gated calls in 12 lab cases: 0 failures | verified (Linux; tests also on macOS and Windows in binding run 48675690850) |
| CS-2 | unconditional aggregate holds only unconditional claims | M23-CS-R16-02 | one conditional line excluded | verified |
| CS-3 | no conditional aggregate printed without its condition | M23-CS-R16-03 | lab-wide: 0 failing calls | verified |
| CS-4 | cell content labelled "sum of cell quantities" | M23-CS-R16-04 | LAB-ALIAS-003 cells 2+2+1 = the census's 5 | verified |
| CS-5 | `model_resolved`; never "resolved" alone | M23-CS-R16-05, 05b | lab-wide; S9 phrase allowed | verified |
| CS-6 | a verdict on a conditional aggregate needs the declaration, else ERROR | M23-CS-R16-06 | framework run → ERROR `CONDITION_NOT_DECLARED` | verified |
| CS-7 | LAB-NLA-008: r0 unconditional empty; r0 white-noise aggregate = r1 unconditional | M23-CS-R16-07 | same lines; powers exactly equal | verified |
| S8 | an empty aggregate is never a passing verdict | M23-CS-R16-09 | `NO_QUALIFYING_MEASUREMENTS`; fails with the check removed (F-R16-5) | verified |
| CS-8 | revision 1's verdicts unchanged in all lab cases | `scripts/m2_3/cs8_lab_regression.py` | **re-verified for this package**: see s2 | verified (Linux) |

Mutation check (round 16, verified): seven hand mutations, each caught by at least one test (conditional lines summed
unconditionally; condition not printed; no declaration check; `resolved` kept; a multi-condition line counted; the
cell label dropped; the second evaluation not compared). Not repeated: the code has not changed since `5970c31`.

## 2. CS-8 at the final round 16 source (R4-M23 "all 198 verdicts unchanged")

`validate-lab --json` (OMP_NUM_THREADS=1, Linux, CPython 3.13.18) on two clean trees, compared exactly:

| | Base `ebcc0ff` (before any claim-scope code) | New `c9458ba` (round 16 closure source; `src/` identical to `dbc5004`) |
|---|---|---|
| Verdicts | PASS 198 | PASS 198 |
| Checks | 1901 | 1901 |

**198 of 198 cases identical** in verdict, every check's (metric, measured, expected, verdict) and every stimulus
hash; no case added or removed. Record `results/research/m2_3/claim_scope_cs8_lab_regression_r17.json` (report
SHA-256 recorded; reports not committed; report hashes differ from round 16's only by their timestamps, which are not
compared). Cross-platform: the binding run 48675690850 at `61cc3f3` (which contains `850fab0` and `5970c31`) passed
validate-lab 198/198 on Linux, macOS and Windows; CI 48771203772 at `dbc5004`: 198/198 (Linux).

Why the verdicts cannot move: no lab case calls `claim_scope.identify` or `aggregate_for_verdict`; the frozen entry
point is byte-identical; `line_scope.classify` without the keyword returns exactly its round-13 output.

## 3. Limitations of the opt-in revision (explicit)

| # | Limitation | Consequence |
|---|---|---|
| M23-L1 | A line conditional on two or more conditions is counted in no aggregate (S7), only listed | such content never reaches a verdict through an aggregate |
| M23-L2 | The second analysis on the opt-in path doubles analysis cost for gated calls | measured cost not yet recorded per case (migration item MG-8) |
| M23-L3 | Residual-check calibration, a coloured-noise population, window choice and N > 4096 are not studied (R15 package s4) | unsupported conditions; nothing claimed for them |
| M23-L4 | Only LAB-NLA-008 (r0) has a conditional aggregate (6 white-noise lines); 243 unconditional, 84 not counted (each with reason) in the 36 lab calls | the lab exercises one conditional case |
| M23-L5 | CS-8 lab comparison on Linux only; other platforms by the binding run's validate-lab verdicts | exact per-check identity not compared on macOS/Windows |
| M23-L6 | S9: M2.1's fundamental-inference vocabulary ("resolved") stays in report templates | claim terms are only inside this opt-in contract |

## 4. Migration requirements before any default-switch proposal

None of these is started. A default switch is a separate proposal for the reviewer and then the owner.

| # | Requirement |
|---|---|
| MG-1 | A new measurement revision identifier; revision 1 stays selectable and reproduces its reports bit for bit |
| MG-2 | Every lab case or product verdict that reads a spectral aggregate moves to `aggregate_for_verdict` with its conditions declared (CS-6); today none does. LAB-NLA-008 needs an explicit white-noise declaration |
| MG-3 | Report consumers told of the CS-4/CS-5 wording change (`model_resolved`, "sum of cell quantities", "nothing counted") |
| MG-4 | M23-L3's conditions either studied under a reviewed plan or reported as UNSUPPORTED/ERROR, never silently counted |
| MG-5 | CS-8 repeated with the switch on, on all three platforms in one binding run, and the differences explained case by case |
| MG-6 | Product reports (Twisted Tracker studies and any accepted baseline that reads aliasing aggregates) compared before and after |
| MG-7 | Configuration change needed for a default: a new configuration version, and therefore a configuration-index change. Until E-T2 has run, the index is in the E-T2 freeze (LIM-124): the switch waits for E-T2 or accepts a re-freeze |
| MG-8 | The second-analysis cost (M23-L2) measured on the lab set and recorded |
| MG-9 | Heritage profiles unaffected: no heritage engine judged by the new aggregates without its profile's rules |

## 5. What the reviewer is asked

Whether the opt-in claim-scope revision is accepted as complete for the scope of s1–s3, with revision 1 as the
default and the s4 requirements standing before any future default-switch proposal.
