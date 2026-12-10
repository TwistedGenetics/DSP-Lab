# M2.5 Revision 5: final acceptance evidence for D1 to D7 (round 15)

| | |
|---|---|
| Authority | TASK.md round 15, section 12 |
| Status | **For the independent reviewer, then the owner. Claude approves nothing.** No freeze record, no reserved M2.5 root has drawn a number, no binding run, no scaling measurement (this is a 2-CPU machine; TASK.md says not to repeat it here). The 11.6 h experiment stays unauthorised |
| Built on | `M2_5_REVISION_5_REVIEW_PACKAGE.md` (D1-D9), `M2_5_REVIEW_EVIDENCE_R14.md`, `M2_5_PARALLEL_EXECUTION.md` |
| New this round | the exit-code and incomplete-result audit (section 3) and the cross-platform comparison prepared for the next justified binding run (section 4: `scripts/m2_5/compare_platform_records.py`, tests M25-XPL-R15-01..06). The failure-recovery regression and deterministic record ordering are kept unchanged |

## 1. D1 to D7: final evidence table

| # | Decision | Evidence | Evidence status |
|---|---|---|---|
| D1 | A3(b) on R5-2, the cross-capture t | E-A3R5, preregistered, one run, 660 000 captures, throwaway root 3256987080092290939: **VALIDATED 70 of 70**. t× centred from the estimator's exact law; same-capture t off centre (−0.027). M25-REV-R14-01: no value of an unjudged statistic (incl. None, NaN, ±inf, ±1e300) changes a verdict at or beyond \|t×\| = 3.2 | Complete for Gaussian white noise; A3(c) families not in E-A3R5 |
| D2 | sd(e): descriptive or a dispersion rule | Recorded in every A3(b) family, never judged (M25-REV-R14-01). A rule adopted after a binding record is seen would be post hoc: **D2 must be settled before `--freeze`** | Complete (descriptive enforced) |
| D3 | Independent capture pairing: the next capture in draw order, the last with the first | Hand values m = 4 and 2; m ≤ 1 no statistic; unequal lengths refused; own-SE division shown to differ. Pairing crosses block boundaries as in the serial run (unit mode equals the serial default bit for bit, B = 1, 3, 7, 50). AG-1/AG-2 recompute every A3(b) statistic from stored rows with independent code (10⁻¹²) | Complete |
| D4 | One sentence on the clip families' real bias (≤ 7.3 × 10⁻⁵ SE₀) | Derivation in `M2_5_A3_REVISION_5.md`; a text decision | Ready |
| D5 | A3 and A4 before A8 | Only A3 and A4 are runnable; A8 refused as not runnable; every record, a STOPPED one included, carries "A8 gate unevaluated (Revision 4, R4-7)" | Mechanism complete; **the decision is the owner's** |
| D6 | Unit mode (`--block-size`, `--jobs`) in binding runs | 13 tests (round 12) pass on Linux x64, macOS ARM64 and Windows x64 (CI 48420391273). EQ-0 to EQ-3: one record hash for 18 A3 runs and one for 3 A4 runs. 16 of 16 hand mutations caught. `spawn` workers (R13-03). Worker count may change on resume (R14-02) | Complete on one machine; rounds 13-15 tests run on Linux only |
| D7 | `--checkpoint-dir` in binding runs | Checksummed units refused by name when damaged, foreign or unreadable (R13-04); dead worker, failing unit, killed run, then resumed to the serial result (R13-01, 02, 05; RC-1 to RC-3); another block size refused, another root never read (R14-02). Optional stopping after an interruption is prevented by procedure only | Technical part complete; procedural rule awaits D7 |

## 2. The items TASK.md lists

| Item | Evidence | Status |
|---|---|---|
| Serial and parallel equivalence | D6: unit mode = serial bit for bit (B = 1, 3, 7, 50; J = 1, 2, 3; any completion order); family-level `--jobs 2` record = `--jobs 1` with out-of-order completion, `fork` and `spawn` (R14-03) | Complete on Linux; cross-platform bytes not shown (section 4) |
| Independent capture pairing | D3 | Complete |
| Dispersion rules | D2 | Complete (descriptive) |
| R5-2 | D1 | Complete (Gaussian white noise) |
| A3/A4 sequencing before A8 | D5 | Owner's decision |
| Checkpoint integrity | D7 | Complete |
| Worker failure behaviour | Dead worker in unit mode: abort, resume to the serial result (R13-01). Dead worker on the default path with `--jobs > 1`: **exit 3 in 1.6 s, no record** (R14-01; it was a hang before round 14's fix). Raising family: no record with 1 or 2 jobs (R14-02) | Complete on Linux |
| Exit codes and incomplete results | Section 3 | Complete, with one point for the reviewer |

## 3. Exit codes and incomplete-result handling (audit of `scripts/m2_5/binding_evaluation.py`, round 15)

| Ending | Exit code | Record written? | Complete experiment? |
|---|---|---|---|
| PASS | 0 | yes, outcome PASS | **yes** |
| FAIL | 1 | yes, outcome FAIL | **yes** |
| STOPPED (a deterministic criterion failed before any population) | 1 | yes, outcome STOPPED, `root_used` false | no population drawn |
| Refused (dirty tree, missing freeze, not runnable, …) | 2 | no | no |
| Aborted (a worker died) | 3 | no | no |
| A family raised an exception (any job count) | 1 (Python's own code for an uncaught exception) | no | no |
| Killed from outside | the signal's code | no (unit mode: checkpoints kept for resume) | no |

- **Verified:** no record is written unless the run reached its end. `write_once` is the last step, and nothing
  partial is ever written as a record. So an incomplete run is always distinguishable from a completed one **by the
  absence of a record**. The cross-platform comparison (section 4) classifies a missing record as MISSING and a
  STOPPED one as STOPPED, and never compares either as valid.
- **Point for the reviewer (round 14's question, "the exit code of a family that raises").** Exit code 1 means three
  things: FAIL (a valid result), STOPPED, and a crash. Only the record tells them apart. M25-PAR-R14-02 asserts today's
  code 1. **Option, not implemented:** catch any other exception in `main`, print it, and return 4 with no record. That
  would make the code alone distinguish an incomplete run. It changes a tested, reviewed behaviour (R14-02 would change
  from 1 to 4), so it waits for the reviewer.

## 4. Cross-platform verification, prepared for the next justified binding run

- **Not shown yet:** byte-identical records across platforms, and the round-13 to 15 tests on macOS and Windows. Both
  need one binding CI run, which is not authorised now (CI minimisation).
- **Prepared:** `scripts/m2_5/compare_platform_records.py` compares the records of one configuration made on several
  platforms:
  - it classifies each input first (COMPLETE, STOPPED, INCOMPLETE, MISSING) and compares COMPLETE ones only;
  - IDENTICAL means the canonical text is byte-identical without `timing`, `parallel` and the platform string;
  - WITHIN_TOLERANCE means every integer, string, boolean and verdict is exact and every float is within 10⁻⁸
    relative (LIM-21);
  - DIFFERENT names the first differing path;
  - exit code 0 consistent, 1 different, 2 an input not complete.
- Tests M25-XPL-R15-01..06 (on copies of the committed rehearsal record) pass. Three hand mutations, each caught by its
  test: the tolerance widened to 10⁻⁴, STOPPED not recognised, and an integer accepted as a float.
- **The step to add at that run** (proposed, not applied: no workflow was changed): in `m1-ci.yml`'s binding matrix, run
  the EQ-1 configurations of `scripts/m2_5/parallel_evidence.py` on each platform, upload each record as an artefact,
  then in the existing cross-platform job:
  `python scripts/m2_5/compare_platform_records.py linux=<rec> macos=<rec> windows=<rec> --out comparison/m2_5_records.json`.
  The binding claim does not depend on cross-platform identity: a binding run is made once, on one machine, whose
  environment its record names.

## 5. Not done, and why

- **Scaling above 2 workers:** this machine has 2 CPUs; TASK.md says not to repeat scaling here. It needs an otherwise
  idle machine with more cores (D8).
- **The 11.6 h experiment:** unauthorised.
- **A8, A5(b), A6, A7, A9, A10(b, c):** UNEVALUATED (R4-6), unchanged.

## 6. Decisions

| # | Decision | Who |
|---|---|---|
| D1-D4, D6, D7 | Accept the evidence above | Reviewer |
| D5 | A3 and A4 before A8 | Owner |
| D8 | The machine for scaling and the binding run | Owner |
| New | Exit code 4 for a crash (section 3), or keep 1 | Reviewer |
