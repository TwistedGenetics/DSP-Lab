# Round 13: M2.5 parallel execution and Revision 5 review package; M2.6 acceptance package (2026-12-09/10)

Workstream summary for the integration authority (TASK.md sections 12 to 16). Branch `development/m2-advanced`,
worktree `wt/m256-r13`. **Claude implements; ChatGPT reviews independently; the owner retains final approval.**
No binding experiment, no reserved root, no reserved seed, no freeze, no baseline promotion, no production DSP
change, no change to any other repository, no repository setting. Compute: this cloud container only (2 CPUs,
shared with other sessions' jobs); no owner machine, no self-hosted runner, no CI launched for evidence.

## 1. M2.5 (section 12)

**A defect found and fixed.** The round-12 unit mode (`multiprocessing.Pool`) **waited forever when a worker process
died** (measured: still waiting, idle, after 90 s). Now (`3b5fcb4`): a dead worker or a failing unit aborts the run
at once with **exit code 3 and no record**; units already delivered stay in the checkpoint directory, each with a
SHA-256, and a restart resumes. Round 12 let an altered checkpoint change the result unnoticed; it is now refused by
name. Tests M25-PAR-R13-01 to 05 (`tests/analytic/test_m2_5_parallel_recovery.py`, real processes). The default
path is unchanged; its family-level `--jobs` keeps the old pool and the hang (limitation).

**Evidence run** (`results/m2.5/parallel/round13_parallel_evidence.json`; plan stated before the run in
`docs/M2_5_PARALLEL_EXECUTION.md` §8.2; one run; throwaway root 2180349323665432664; full-size fixtures, n = 4):
**9 of 9 checks PASS.**
- EQ-0: serial default identical to the harness of `bcb76c9` (before unit mode).
- EQ-1, EQ-2, EQ-3: 18 A3 runs (serial, family-parallel, unit mode B = 1, 2, 3 with 1 and 2 workers, `spawn`
  workers, three resumed runs) give **one** record hash apart from timing; 3 A4 runs likewise; one unit log per B.
- AG-1, AG-2: every count and A3(b) statistic recomputed from the stored rows by independent code; checksums and
  stream chain verify.
- RC-1 to RC-3: killed worker → exit 3 in 35 s, restart resumes the 6 stored units; killed process group → resumes;
  checkpoint altered by 1 part in 2⁴⁰ → refused by name, then recomputed alone. All give the EQ-1 record.

**So worker count, block size, execution order and interruption do not change the statistical experiment**: the
same draws, the same vectors in the same order, the same statistics, bit for bit on one machine.

**Timing and memory (indicative: shared 2-CPU machine; other processes used 0.1 to 1.2 CPUs throughout).**
- Population time of 96 A3 captures: serial 21.7 to 30.8 s; 2 workers 19.9 to 41.1 s. **No measurable speed-up from
  2 workers here**; repeat spread exceeds configuration differences. **Above 2 workers: not measurable here, not
  extrapolated.**
- Unit-mode positioning: 11.5 to 13.3 ns per variate, about 4 CPU-minutes per A3 phase at B = 100 (about 1 %).
- Memory: about 0.4 GiB per process; each worker adds about 0.4 GiB; 11 MiB of rows and at most 36 MB of checkpoints
  per full A3 phase.

**Hand mutations** (`results/m2.5/parallel/round13_mutations.json`): the unmodified harness passes and **16 of 16 mutations are caught** (assembly order, positioning, stream layout, each refusal, checkpoint header and checksum, the round-12 pool, abort handling, guards). The round-12 claim "8 hand mutations
caught" had no committed record and is not relied on.

**Cross-platform:** existing CI run 48420391273 ran the 13 round-12 parallel tests on Linux, macOS ARM64 and Windows
x64: all pass (unit mode bit-identical to the serial result on each platform; the serial result within 10⁻⁹ of the
Linux snapshot). Not shown: byte-identical records across platforms; the round-13 tests on macOS and Windows (routine
CI is Linux only). Needed: one binding CI run plus a cross-platform hash comparison step; not launched.

**Review package:** `docs/M2_5_REVISION_5_REVIEW_PACKAGE.md` (decisions D1 to D9). The 11.6 h binding run was not
launched.

## 2. M2.6 (section 13)

`docs/M2_6_ACCEPTANCE_PACKAGE.md`: M2.6 offered **as a reference library only** (`reference/series.py`,
`estimators.py`, `distributions.py`, the catalogue, 283 tests, four exploratory experiments with E6-T kept as
failed). Not offered: the oscillator/wavetable analyser (never authorised, does not exist), any production use, any
binding evidence. Read-only check `scripts/review/m2_6_acceptance_check.py` at `435936e`, clean tree: **A1 to A5 PASS**
(48 deliverables hashed; verdicts and clean-tree provenance as reported; 10 roots spent and none reserved; C13 layer
rules; no module under `src/` outside the reference layer imports `estimators` or `distributions`, `series` only as
declared models of M2.3 lab cases, no proposal function named in production code). The 283 tests pass here and in CI
48420391273 on all three platforms. Reference-only status is unchanged; nothing was integrated anywhere.

## 3. Continuity, computing, governance (sections 14 to 16)

- **14.** The stopped M2.5 and M2.6 workstreams were continued on another available model without restarting
  completed work: round-12 code, tests, snapshot and every earlier experiment, root and failure are kept. One
  round-12 test assertion was strengthened (an altered checkpoint is now refused instead of changing the result).
  Nothing remains blocked by model availability in these two workstreams.
- **15.** Container compute only, at `nice 10`. Code pushed twice (`435936e` and the final push of this round);
  each triggers one routine Linux-only `m1-core` run (the statistics workflow does not run without `[statistics`).
  Estimated gross usage at list rates, before the plan's included minutes, about 0.11 to 0.14 USD per routine run
  (the two routine runs of round 12: 19 and 24 Linux minutes); **actual billed expenditure is not known here**
  (LIM-103). No binding CI run, no `[evidence]` or `[full-ci]`.
- **16.** Nothing approved by Claude. No production default, heritage baseline or product touched.

## 4. Not done, and why

- Byte-identical records across platforms and the round-13 tests on macOS/Windows: need a binding CI run (not
  launched, CI minimisation).
- Worker scaling above 2 and a clean 2-worker speed-up: need an idle machine with more cores (only this shared
  container was allowed).
- The family-level `--jobs` hang: left in the default path, which is kept unchanged on purpose.

## 5. Decisions needed

- **Reviewer:** D1 to D7 of the Revision 5 package (R5-2; dispersion rule; pairing; clip sentence; A3/A4 before A8;
  unit mode and checkpoints in binding runs); R-1 and CQ-25 to CQ-34 of the M2.6 package.
- **Owner:** D5 (evaluate before A8) and D8 (machine and time for the 11.6 h A3 run); then M2.6 acceptance after the
  reviewer.
- **Integration authority:** STATUS, LIMITATIONS_REGISTER (a round-13 entry for the limits above), TEST_INVENTORY
  (`test_m2_5_parallel_recovery.py`, 6 tests), and the proposed binding-instruction text in the Revision 5 package §4.
