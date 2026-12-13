# M2.3 final independent acceptance entry: opt-in spectral claim scope (V1.0 direction s3)

Supersedes nothing: it completes `M2_3_ACCEPTANCE_PACKAGE_R17.md` (requirements CS-1..CS-8, S8, M23-L1..L6,
MG-1..MG-9, all unchanged) with the three items the V1.0 direction added. The four things kept apart:
**engineering recommendation** (accept the opt-in revision as complete for its scope) · **verified acceptance** (the
reviewer's; not given) · **owner authorisation** (none needed for an opt-in revision; a default switch needs one) ·
**production release approval** (none).

## 1. Entry for the reviewer to sign

| Field | Value |
|---|---|
| Item | M2.3 opt-in spectral claim scope, `claim_scope` revision 1 (`src/dsp_lab/runner/claim_scope.py`) |
| Default | measurement revision 1 stays the default; configuration index default 4.0.0 unchanged (M23-V1-06) |
| Lab verdicts | 198/198 unchanged (CS-8, R17 package s2); no lab case, gate or product verdict calls the opt-in reader, so the change below cannot move a verdict (verified by search: no caller outside the module and its tests) |
| Requirements | CS-1..CS-7 and S8 verified (R17 package s1); S8 extended to every condition and every verdict quantity (M23-V1-01..03) |
| Unsupported conditions | M23-UC-1..4 below, declared in `runner/claim_scope_domain.py` (M23-V1-05) |
| Limitations | M23-L1..L6 unchanged (R17 package s3) |
| Migration before any default switch | MG-1..MG-9 unchanged, none started (R17 package s4) |
| Requested decision | accepted as complete for this scope: yes / no / conditions |

## 2. Empty aggregates (V1.0 direction s3): finding F-V1-2, fixed

**Verified defect.** `aggregate_for_verdict` refused an empty aggregate for the five quantities it counted, but
`identified_alias_power_below` was not counted: with a declared frequency and no counted alias line below it (or an
empty aggregate), it returned the stored **0.0**, which a "power at most X" threshold would pass. A non-numeric field
(the empty `lines` list, the zero `line_labels` table) was also returned. No lab case calls the reader, so no
committed verdict was affected; the gap was in the opt-in contract only.

**Fix.** `lines_counted` now counts the alias lines below the declared frequency (none without one), so
`identified_alias_power_below` and `alias_to_signal_below_db` on no line are refused with
`NO_QUALIFYING_MEASUREMENTS`; every field outside `VERDICT_QUANTITIES` is refused with `ValueError`.

| Test | What it shows | Before the fix | After |
|---|---|---|---|
| M23-V1-01 | every numeric quantity of an empty aggregate, all four conditions, is refused | 4 failures (0.0 returned) | pass |
| M23-V1-02 | the below-frequency sum with alias lines only above the frequency is refused; with one below it is returned; no declared frequency is refused | fail (0.0 returned) | pass |
| M23-V1-03 | lists, label tables and text are not verdict quantities | 6 failures (returned) | pass |
| M23-V1-04 | a case with no checks is ERROR; a run with no results is ERROR, exit 2; `validate-lab --select` matching nothing exits 2 with overall ERROR; all-NOT_EVALUATED is never shown as PASS | pass (already held) | pass |

The existing M2.3 claim-scope tests (26, four modules) pass unchanged after the fix. The seven round-16 hand mutations
were not repeated; the change only adds refusals.

## 3. Unsupported measurement conditions (explicit; M23-L3 itemised)

Nothing is claimed for any of them. `claim_scope_domain.assess(n_samples=, weighting=)` says for a call whether each
applies; where the inputs cannot decide, it returns `NOT_DETERMINABLE` and the condition is listed, never treated as
absent. It changes no measurement, aggregate or verdict.

| ID | Condition | Decidable from the inputs |
|---|---|---|
| M23-UC-1 | residual (neighbour) check used as a calibrated test (its a₅₀ is not a proof) | no: always NOT_DETERMINABLE |
| M23-UC-2 | coloured (non-white) noise population | no: always NOT_DETERMINABLE |
| M23-UC-3 | window choice outside the contract weightings (rectangular, hann) or a coherent rectangular design | yes for other weightings; rectangular is NOT_DETERMINABLE |
| M23-UC-4 | record length N > 4096 | yes |

## 4. Compatibility with existing configurations and reports (M23-V1-06)

All eight committed configurations (1.0.0–8.0.0) load and verify against their recorded hashes; the index default is
4.0.0; the opt-in module reads no configuration setting, so no configuration or index change is needed (a default
switch would need one: MG-7, and the index is E-T2-frozen, LIM-124). Reports stay `dsp-lab.report/2`; the opt-in adds
fields only to its own result dictionaries, never to a lab report.

## 5. Not reopened

The claim-scope investigation (census, CS design, S7–S9) is not reopened. F-V1-2 is a contract defect found while
checking the V1.0 empty-aggregate requirement, fixed with reproduction tests.
