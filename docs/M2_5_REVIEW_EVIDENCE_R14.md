# M2.5 Revision 5: independent-review evidence (round 14)

**For the independent reviewer, then the owner. Claude approves nothing.** Answers TASK.md section 13 (round 14):
evidence for each point the reviewer must decide, built on `docs/M2_5_REVISION_5_REVIEW_PACKAGE.md` (D1 to D9).
Each row points to existing evidence; round 14 adds only what was missing. Branch `r14/m2-5` from `091e8b6`.

State: no freeze record, no reserved M2.5 root has drawn a number, no binding run, no CI run. Everything new was run
in the shared 2-CPU cloud container at `nice -n 10` (Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1, Linux x64).

## 1. What round 14 adds

- **A measured defect, now fixed** (`44181b7`): the family-level `--jobs` of the default path waited forever when
  a worker process died (`multiprocessing.Pool` loses the dead worker's family). It now aborts with exit code 3
  and no record. Root cause, reproduction and before/after results: `docs/M2_5_PARALLEL_EXECUTION.md` section 11.
  Tests M25-PAR-R14-01 to 03 (`tests/analytic/test_m2_5_family_jobs.py`). This was limitation 4 of the package's
  section 6 and the "Not changed" bullet of its section 4.
- **Two gaps closed** (`a0b90c1`, `tests/analytic/test_m2_5_review_r14.py`):
  - M25-REV-R14-01 (D1, D2): no value of an unjudged statistic (same-capture t and mean, sd(e), cross mean; 9
    values each, including None, NaN, ±inf, ±1e300) changes any verdict at or just beyond |t_cross| = 3.2.
  - M25-REV-R14-02 (D6, D7): units stored by a run that aborted with 1 worker are resumed by a restart with
    2 real workers, giving the serial families and the uninterrupted unit log. The same directory with block
    size 2 is refused as "another run". A run on another root reads none of the stored files.
- Hand mutations of the new tests (scratch copy outside the repository; not committed as a record): sd(e) made
  part of the A3(b) rule → R14-01 fails; worker count added to the unit key → R14-02 fails; block size dropped
  from the unit key → R14-02 fails. Reverting the fix itself is the "before" run of R14-01 (FAIL at 120 s).

## 2. Reviewer decisions D1 to D7: evidence

| # | Decision | Evidence (existing unless marked R14) | Status |
|---|---|---|---|
| D1 | A3(b) on R5-2 (cross-capture t) | Method and derivation: `M2_5_A3_REVISION_5.md`. Validation E-A3R5, pre-registered, one run, 660 000 captures, throwaway root 3256987080092290939: **VALIDATED, 70 of 70** (`results/m2.5/a3_revision5/E-A3R5_3256987080092290939.json`). `test_m2_5_revision5.py`: the Revision 5 text hash; the same-capture t is off centre (−0.027) while t× is centred, from the estimator's exact law; a constant SE factor cancels in both t; an unusable SE or fewer than 2 captures fails the family; `run_family` reports t× equal to a hand pairing of production captures (rel. 10⁻¹²). Boundary ±3.2 and an unjudged t = −9: `test_evaluation_rules_on_both_sides_of_each_boundary`. **R14:** M25-REV-R14-01 | Evidenced (Gaussian white noise only; A3(c) families not in E-A3R5) |
| D2 | sd(e) descriptive, or a dispersion rule | sd(e) is computed and recorded in every A3(b) family (`test_run_family_reports_the_judged_and_the_unjudged_statistics`). **R14:** M25-REV-R14-01 shows it cannot change a verdict today. Review note: a rule adopted after a binding record has been seen would be post hoc, so D2 must be settled before `--freeze` | Evidenced (descriptive is enforced) |
| D3 | Pairing: next capture in draw order, the last with the first | `cross_standardised` (`scripts/m2_5/binding_evaluation.py`) is applied to the captures that returned an interval, in draw order (`summarise_family`). `test_pairing_is_the_next_capture_and_the_last_takes_the_first`: hand values for m = 4 and 2, m ≤ 1 gives no statistic, unequal lengths refused; dividing by the capture's own SE is shown to differ. Pairing crosses block boundaries exactly as in the serial run: unit mode equals the serial default bit for bit for B = 1, 3, 7, 50 (`test_unit_mode_equals_the_serial_default_bit_for_bit_for_every_block_size`); evidence run AG-1/AG-2 recomputed every A3(b) statistic from stored rows with independent code (within 10⁻¹²) | Evidenced |
| D4 | One sentence on the clip families' real bias | Derivation: `M2_5_A3_REVISION_5.md` and package §2 (−q·w_T/D ≤ 7.3·10⁻⁵ SE₀). A text decision; nothing to test | Ready for decision |
| D5 | Evaluate A3 and A4 before A8 (qualified) | The harness runs only A3 and A4 (`RUNNABLE`); A8 is refused as "not runnable" (`test_binding_mode_refuses_test_parameters_dirty_tree_and_missing_freeze`). Every record carries "A8 gate unevaluated (Revision 4, R4-7)…", including a STOPPED record (the field is set before the deterministic gate); asserted in `test_rehearsal_is_deterministic_written_once_and_then_its_root_is_spent` | Mechanism evidenced; the decision is the owner's |
| D6 | Unit mode (`--block-size`, `--jobs`) in binding runs | `test_m2_5_parallel.py` (13 tests, round 12; Linux, macOS ARM64, Windows x64 in CI 48420391273). Evidence run (`results/m2.5/parallel/round13_parallel_evidence.json`): EQ-0 to EQ-3, 18 A3 runs and 3 A4 runs, one record hash each, full-size fixtures, n = 4. 16 of 16 hand mutations caught (`round13_mutations.json`). M25-PAR-R13-03: `spawn` workers. **R14:** M25-REV-R14-02 (worker count may change on resume) | Evidenced on one machine; round-13/14 tests on Linux only |
| D7 | `--checkpoint-dir` in binding runs | Checksummed checkpoints refused by name when damaged, foreign or unreadable: M25-PAR-R13-04 and the round-12 resumption test (another commit, harness or n). Dead worker, failing unit, whole run killed, then resumed to the serial result: M25-PAR-R13-01, 02, 05; evidence RC-1 to RC-3. **R14:** M25-REV-R14-02 (another block size refused; another root never read). Optional stopping is prevented by procedure only (package §4) | Evidenced (technical part); procedural rule awaits D7 |

## 3. TASK.md section 13 items

| Item | Claim | Evidence | Status |
|---|---|---|---|
| Revision 5 methodology | under R4-5 a conforming implementation passes A3(b) with 0.900 per phase, not the stated 0.975; R5-2 restores 0.975 | D1 row | Evidenced, awaiting D1 |
| R5-2 | t× is centred iff the estimator is unbiased, for any noise law | D1 and D3 rows | Evidenced (Gaussian white noise validated) |
| Dispersion rules | sd(e) is recorded and not judged | D2 row; M25-REV-R14-01 | Evidenced, awaiting D2 |
| Independent capture pairing | numerator and denominator come from different captures; B never enters | D3 row | Evidenced, awaiting D3 |
| A3/A4 before A8 | every outcome is qualified; A8 cannot run | D5 row | Awaiting D5 (owner) |
| Unit-mode execution | same population and statistics for any B, J, order, interruption | D6 row | Evidenced on Linux; cross-platform hashes outstanding |
| Checkpoint integrity | a stored unit is used only if its key and checksum match | D7 row | Evidenced |
| Deterministic aggregation | rows are assembled in plan order, never completion order; families in family order | Assembly-order mutation M01 caught; `test_any_completion_order_gives_the_same_families_and_the_same_unit_log`; EQ-1 (18 runs, one hash); AG-1/AG-2. **R14:** M25-PAR-R14-03, the family-level `--jobs 2` record equals `--jobs 1` with out-of-order completion, `fork` and `spawn` (until round 14 J > 1 on the default path was never tested) | Evidenced |
| Failure recovery | an interrupted run writes no record and can be resumed (unit mode) or redrawn (default path) | M25-PAR-R13-01 to 05, RC-1 to RC-3. **R14:** M25-PAR-R14-01 (dead worker on the default path: exit 3 in 1.6 s, was a hang), R14-02 (a raising family: no record, as with 1 job), M25-REV-R14-02 | Evidenced on Linux |

## 4. Still outstanding (not done in round 14, and why)

- **Cross-platform record hashes** and the round-13 and round-14 tests on macOS and Windows: need one binding CI
  run plus the cross-platform hash comparison step described in package §3. CI is not authorised this round.
- **Worker-count scaling.** Above 2 workers: not measurable on this 2-CPU container. A 1-vs-2 comparison was not
  repeated. Round 13 made it on the same machine and it was inconclusive (repeat spread exceeded configuration
  differences). At decision time (2026-12-10 00:58 UTC) the load average was 2.41 on 2 CPUs, with two compiler
  processes of another session at about 90 % each. Another session was also measuring CPU timing, which a
  2-worker run would disturb. Needs an otherwise idle machine (D8).
- **Optional stopping** after an interruption: procedural only (package §4); unchanged.
- **A8** and A5(b), A6, A7, A9, A10(b, c): UNEVALUATED (R4-6); unchanged.

## 5. Reproduce

```
nice -n 10 python -m pytest tests/analytic/test_m2_5_family_jobs.py tests/analytic/test_m2_5_review_r14.py -q
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 nice -n 10 python -m pytest tests/analytic/test_m2_5_parallel.py \
    tests/analytic/test_m2_5_parallel_recovery.py tests/analytic/test_m2_5_binding_harness.py \
    tests/analytic/test_m2_5_revision5.py -q
```
