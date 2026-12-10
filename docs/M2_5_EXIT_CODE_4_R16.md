# M2.5: exit code 4 for incomplete or crashed evaluations (round 16, reviewer decision C10)

C10 of the round 16 checkpoint 1 direction (`docs/governance/C1_C16_DECISIONS_R16.md`) reads: "Proceed with exit
code 4 for incomplete or crashed evaluations, including regression and compatibility tests." This file records
the implementation, its tests and the audit of every consumer of these exit codes (TASK.md s4, M2.5). It is a
conditional engineering decision. Nothing was run on a reserved root, and nothing is frozen or promoted.

## 1. The exit-code table

`scripts/m2_5/binding_evaluation.py` (the evaluation harness):

| Ending | Before round 16 | Now | Record | Complete evaluation |
|---|---|---|---|---|
| PASS | 0 | 0 | yes | yes |
| FAIL (FAIL wins over incomplete families, as the pre-registered rule says) | 1 | 1 | yes | yes |
| STOPPED (a deterministic criterion failed; no population drawn) | 1 | 1 | yes, `root_used` false | yes, by design |
| REFUSED | 2 | 2 | no | no |
| ABORTED (a worker died; in unit mode, also a unit that raised) | 3 | 3 | no (unit checkpoints kept) | no |
| **CRASHED**: any other uncaught exception, on the serial or family-level path, before or after drawing | 1 (Python's own) | **4** | no | no |
| **INCOMPLETE** record (a family did not finish: `--time-budget-s`, refused in binding and unit modes) | 1 | **4** | yes (rehearsal only, never evidence) | no |
| Killed by signal n from outside | −n or 128 + n | unchanged | no | no |

**Interpretation, for the reviewer.**
- STOPPED stays 1. It is a complete and recorded deterministic result: the gate ran and failed, and the
  pre-registration defines the outcome. It is not a crash.
- ABORTED keeps its own code 3. It was already distinguishable from a result. Folding it into 4 would change two
  reviewed tests (M25-PAR-R13-05, M25-PAR-R14-01) and the RC-1 evidence without any gain.
- The rule is now that 0 and 1 are the only complete evaluations. 2, 3, 4 and a signal code are all incomplete. If
  the reviewer prefers one code for every incomplete ending, mapping 3 to 4 is a one-line change.

`scripts/m2_5/compare_platform_records.py` (the cross-platform compatibility check): 0 consistent, 1 a DIFFERENT
pair and 2 an input not COMPLETE are unchanged. **4: the comparison itself crashed**, for example on a malformed
argument. Until now this was Python's 1, which read as DIFFERENT.

## 2. Tests (regression and compatibility)

| ID | File | What it shows |
|---|---|---|
| M25-EXIT-R16-01 | `tests/analytic/test_m2_5_exit_code_4_r16.py` | a family that raises on the serial default path: 4, `CRASHED`, traceback, no record |
| M25-EXIT-R16-02 | same | a crash in the deterministic gate: 4, no record; a gate FAIL (STOPPED) still 1 with its record |
| M25-EXIT-R16-03 | same | compatibility: REFUSED still 2; a unit that raises in unit mode still 3 (not 4) |
| M25-EXIT-R16-04 | same | the comparison crashes on a malformed argument: 4; identical records still 0; a MISSING input still 2 |
| M25-PAR-R14-02 (changed, as proposed in round 15) | `tests/analytic/test_m2_5_family_jobs.py` | a family that raises, `--jobs 2` and `--jobs 1`, real processes: **4** (was 1) |
| harness test, time budget (changed) | `tests/analytic/test_m2_5_binding_harness.py` | an INCOMPLETE rehearsal record: **4** (was 1) |

- **Mutation check (verified).** With `return 4` replaced by `return 1` in both scripts, R16-01, R16-02 and
  R16-04 fail and R16-03 passes, as it should.
- **The 16 hand mutations** of `scripts/m2_5/parallel_mutations.py` were checked: each target text still occurs
  exactly once in the changed harness.
- **Targeted regression (Linux, this session):** `pytest tests/analytic/test_m2_5*.py`, 166 passed. Python
  3.13.18, numpy 2.5.3 and scipy 1.18.1 are as pinned.
- **Not run here:** macOS and Windows. These go into the next consolidated CI run.

## 3. Audit of every consumer of these exit codes

| Consumer | How it uses the code | Effect of the change |
|---|---|---|
| `.github/workflows/m1-ci.yml`, `m2-statistics.yml`, `locks.yml` | none of them runs either script (CI runs them only through pytest) | none |
| `scripts/m2_5/parallel_evidence.py` | stores `exit_code`. RC-1 expects 3, RC-2 −SIGKILL and RC-3 2. The EQ checks read records and hashes | none: none of its runs raises |
| `scripts/m2_5/parallel_mutations.py` | mutates the internal functions and judges by test failures | none (targets intact) |
| `tests/analytic/m2_5_family_jobs_driver.py`, `m2_5_unit_fault_driver.py` | pass the harness's code through | none |
| tests asserting `in (0, 1)` (`test_m2_5_parallel.py`, `_parallel_recovery.py`, `_family_jobs.py` R14-03, `_binding_harness.py`) | "a complete PASS or FAIL record" | **stricter now**: a crash (4) can no longer pass as a completed rehearsal |
| `test_m2_5_platform_records_r15.py` | the comparison's 1 = DIFFERENT, 2 = not COMPLETE | unchanged |
| `docs/M2_5_BINDING_RUN_INSTRUCTIONS.md` s5, `docs/M2_5_PARALLEL_EXECUTION.md` s4 and s11 | the operator's exit-code table | **updated** |
| `docs/governance/LOCAL_COMPUTE_ENVIRONMENT.md` | the local guard's own codes (0 / 1 / 2 as in CI; 73, 75, 77) | none. 4 is not used there. A scheduler must treat 4 as "incomplete; investigate", never as a result |
| `scripts/m2_4/binding_evaluation.py` (M2.4, not M2.5) | 0 for any completed run (the outcome is in the record) and 2 refused; a crash is Python's 1 | **not changed.** There, 1 already means only a crash, so it is not ambiguous. The file is also hash-frozen in `results/m2.4/binding/freeze_record.json`. The P2 E-T2 harness should use 4 from the start (M2.4 preregistration package) |
| Earlier reports (`M2_5_ACCEPTANCE_EVIDENCE_R15.md` s3, `M2_5_REVIEW_EVIDENCE_R14.md`, `M2_5_REVISION_5_REVIEW_PACKAGE.md`) | historical records of what was true then | left as written. This file supersedes their exit-code rows |

## 4. What this does not change

- The harness has no freeze record yet (`results/m2.5/binding/` does not exist), so editing it invalidates nothing.
  D2 must still be settled before `--freeze`.
- No reserved or spent root was used. No record, statistic, acceptance region or pre-registered rule changed.
- Limitation: the round 13–16 M2.5 tests, these included, have so far run on Linux only (section 2).
