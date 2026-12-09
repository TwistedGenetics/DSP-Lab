# M2.4 binding statistical run: instructions for the integration authority

| | |
|---|---|
| Authority | OWNER-027 (statistical validation of M2.4 authorised; the binding run is made **once**, by the integration authority, on a clean committed tree, after the merge) |
| Rule | `docs/M2_4_PREREGISTRATION.md`, Revision 4 (R4-2 runnable table, R4-4 statements, R4-5 order, R4-6 freeze record, R4-7 roots) |
| Harness | `scripts/m2_4/binding_evaluation.py`; tests `tests/analytic/test_m2_4_binding_harness.py` |
| What it decides | the five runnable statements of AC-RS-8: line coverage, detection at 6, 9, 12 and 15 dB (n = 2000 each). Nothing else |
| What it does not decide | AC-RS-7, latency coverage and ripple coverage are **UNEVALUATED** (not runnable, R4-2). Their roots (837007940343446286, 4394108686856909906, 8456843351981038264) are never touched |
| Rehearsal | `results/m2.4/rehearsal/` (throwaway roots, never evidence): the identical code path at full size, 542 s |

The workstream that wrote the harness did not run the binding experiment and used no reserved root.

## Before the two commands (R4-5 steps 0 to 4)

1. Merge, then re-check the root lists against every root the other round-9 workstreams derived. A new spent root is
   added to `SPENT_ROOTS` in the harness **before** the freeze (the harness is one of the frozen sources). The four
   rehearsal roots are already in the list.
2. AC-RS-12 and AC-RS-1: the full suite and the evidence hashes on the committed head; binding CI on three
   platforms. A failure stops the evaluation.
3. AC-RS-13: `pytest tests/analytic/test_m2_4_binding_harness.py` (refusals, records, determinism).
4. Deterministic criteria: `python -m dsp_lab validate-lab` (LAB-RS-* among the 192 cases) and the two increment
   test files. Their outcomes are recorded per R4-2; a failed criterion here does not stop step 5.

## The two commands

Environment: `PYTHONPATH=src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`, the pinned interpreter. The tree must be
clean (`git status --porcelain` empty) for both.

```
python scripts/m2_4/binding_evaluation.py --freeze
git add results/m2.4/binding/freeze_record.json && git commit -m "M2.4 freeze record"
python scripts/m2_4/binding_evaluation.py --binding
git add results/m2.4/binding && git commit -m "M2.4 binding run"
```

- **`--freeze`** writes `results/m2.4/binding/freeze_record.json` once: the freeze commit, the LF-normalised hashes
  of the twelve frozen sources (production and reference modules, the harness, the pre-registration, configuration
  8.0.0), versions, the labels and roots of both phases, the refused roots, the fixtures, ν = 1000, Pd by SciPy and
  by the independent quadrature, the bands, and the runnable table. The held-out roots are derived here from
  `DSP-LAB M2.4 held-out <family> <freeze commit>`; they do not exist before. The freeze draws no random number.
- The record must be committed before the run: the run needs a clean tree. No frozen source may change between
  the two commands.
- **`--binding`** takes no other option. It checks the freeze (step 0), runs the calibration phase on the reserved
  roots 5275324496601373807 and 4867512506078119994, writes the held-out marker, and runs the held-out phase
  **once**. Only the held-out counts decide.

Expected runtime: about 9 to 10 minutes on the shared two-CPU container (rehearsal: 542 s at load average about 2;
40 to 80 s per statement, ten statements). The freeze takes a few seconds.

## Outputs (`results/m2.4/binding/`)

| File | Content |
|---|---|
| `freeze_record.json` | the AC-RS-13 freeze record |
| `calibration_run_001.json`, `calibration_run_001_manifest.txt` | calibration counts, the two mutation exposures (m1, m2), one SHA-256 per generated array |
| `held_out_started.json` | written before the first held-out number is drawn; its presence forbids a second run |
| `held_out_result.json`, `held_out_manifest.txt` | per statement: count, band, verdict; criterion-level outcomes; the reported by-product; commits, versions, roots |

Stimuli are not archived: each capture is regenerated exactly from its root and stream index, and the manifest
holds its hashes (R4-2, AC-RS-13 limitation).

## What each outcome means

| Outcome | Meaning | What follows |
|---|---|---|
| All five held-out statements PASS | each count lies in its pre-registered band. **AC-RS-8 is "UNEVALUATED (partial)", not PASS**: latency and ripple coverage were not evaluated | record it; AC-RS-8 can be completed only when the two missing intervals exist and a reviewed revision evaluates them |
| A held-out statement FAIL | its count is outside the band: AC-RS-8 is **FAIL**. A correct system fails at least one of the five with probability 0.0116 (freeze record) | the failure stands and is recorded. No statement is re-run on the held-out roots. Any later evaluation needs a reviewed revision, a new freeze (new held-out roots) and new calibration labels (`… v2 …`, §1) |
| A statement ERROR | a production record without ν = 1000, a `MeasurementError`, or a disagreement between the production detection decision and the harness cross-check: a defect of the harness or of the production code, not a statistical result | the held-out roots are spent all the same (the marker exists). Record the defect; fix it with a regression test; new freeze and new calibration labels |
| Calibration statement outside its band, held-out inside | recorded; decides nothing (R4-4). At the calibration size a correct system does this with the same 1.2 % probability | report it |
| A mutant "not exposed" in `calibration_run_001.json` | the calibration count with the mutated decision stayed inside the band: a finding for AC-RS-11 (m1; m2 at 6 and 9 dB are required to be exposed; m2 at 12 and 15 dB is recorded only) | report it; no verdict changes |
| `REFUSED DIRTY_TREE` | uncommitted or untracked files | commit or remove them; nothing was drawn |
| `REFUSED NO_FREEZE_RECORD` / `FREEZE_MISMATCH` | no record, or a frozen source, the configuration, n or the recomputed bands differ from it | nothing was drawn. If a source had to change, remove the unused freeze record in a commit that says why, and freeze again (the held-out roots change with the commit) |
| `REFUSED SPENT_ROOT` / `RESERVED_ROOT` / `ROOT_COLLISION` | a root is in the spent list, recorded by an earlier held-out run, or reserved for another use | nothing was drawn; resolve the collision before a new freeze |
| `REFUSED SECOND_RUN` / `ALREADY_WRITTEN` | a held-out run was already started, or a file would be overwritten | the earlier run stands, complete or not |
| `REFUSED PD_QUADRATURE` (freeze) | SciPy's noncentral F and the independent quadrature differ by more than 10⁻⁹ | do not run; a library defect to be investigated |
| An exception during the calibration phase | the run stopped before the held-out marker | the held-out roots are unspent; the calibration roots have been used and are replaced by new labels if anything is changed |

The field `by_product_captures_with_unplanned_anomaly_report` is reported and not judged. It is not AC-RS-7.

## Findings of the rehearsal (throwaway roots; never evidence)

- Run once on the clean tree `ec988ad` (freeze commit `4b32c50`): real 9 min 2 s. Counts (calibration analogue,
  held-out analogue; band): line coverage 1887, 1904 [1874, 1924]; 6 dB 457, 427 [394, 517]; 9 dB 1286, 1311
  [1230, 1371]; 12 dB 1949, 1949 [1932, 1975]; 15 dB 2000, 2000 [1999, 2000]. All ten inside. 0 errors, 0 records
  without ν = 1000, 0 disagreements of the detection cross-check in 16 000 captures.
- Mutations on the calibration analogue: m1 (Cramér–Rao covariance) 1714 of 2000, exposed; m2 (known-phase
  threshold) 758, 1582, 1976 at 6, 9, 12 dB, exposed; 2000 at 15 dB, not exposed (the stated gap R3-6: no power
  against over-detection at 15 dB).
- **By-product, supporting R4-3:** 202 of 20 000 captures (1.01 %) carried at least one `black_box_anomaly` report
  on an empty unplanned bin, as the per-fit `false_alarm_probability` 0.01 of configuration 8.0.0 implies. An
  ungated AC-RS-7 (pass iff ≤ 9 of 2000) would fail by design. AC-RS-7 needs the gate (plan R5.9) and a definition of
  "trusted", or a reviewed revision, before it can be evaluated.
- After the rehearsal one change was made to the harness: its four roots were added to `SPENT_ROOTS` (923852291546843184,
  852371388743903204, 8746668928324912774, 1536611007344007054). No statistical code changed. The harness hash
  therefore differs from the rehearsal freeze record, which is expected; the rehearsal cannot be repeated.
- Roots of the unit tests (throwaway): 8808193930090881426 (the test label) and 3714620193097640374 (label +
  " detection"); the scratch runs derive further roots from the same label with the family suffixes and a fake
  commit of 40 zeros. None is evidence.

## Questions that the binding run does not answer

1. AC-RS-7: gate and "trusted" (above).
2. Latency and ripple intervals in noise (AC-RS-8, two statements): no production function.
3. The residual-based σ̂ (Satterthwaite ν) is not exercised by either fixture (R4-4, stated gap).
