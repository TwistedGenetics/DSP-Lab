# M2.5 Revision 5: final review package (method and execution; round 13)

**For the independent reviewer, then the owner. Nothing here is frozen, approved or run on a reserved root, and
Claude approves nothing.** It answers TASK.md section 12 ("Complete … Final Revision 5 review package. Confirm that
changing worker counts, block sizes and execution order does not change the statistical experiment. Do not launch
the full estimated 11.6-hour binding experiment yet"). It collects in one place what the reviewer must decide before
`--freeze`, with the evidence for each decision. Sources: `docs/M2_5_PREREGISTRATION.md` (Revisions 2, 4, 5),
`docs/M2_5_A3_REVISION_5.md` (the method and its validation E-A3R5), `docs/M2_5_PARALLEL_EXECUTION.md` (the execution
mode; sections 7 to 10 are round 13), `docs/M2_5_BINDING_RUN_INSTRUCTIONS.md`.

**State on `development/m2-advanced` after round 13:** no freeze record exists; no reserved M2.5 root has drawn a
number; the binding experiment has not been begun. A8 (the pre-registered gate of the statistical step) is not
evaluated, so every A3 or A4 outcome would carry the qualifier "A8 gate unevaluated" (R4-7).

## 1. Decisions requested, in the order they are needed

| # | For | Decision | Recommendation | Evidence |
|---|---|---|---|---|
| D1 | Reviewer | A3(b) statistic: **R5-2** (cross-capture standardised error), R5-1′ (generator-side SE₀), R5-1 (tabulated centring), or keep R4-5 and accept a pass probability of 0.900 | **R5-2** | section 2 |
| D2 | Reviewer | Add a dispersion rule on sd(e) (a new criterion with its own type-I budget) or keep it descriptive | Keep descriptive (recorded in every family, so a later decision costs no new run) | `M2_5_A3_REVISION_5.md` §3 [open] 2, §7 point 4 |
| D3 | Reviewer | The pairing rule of R5-2 (next capture in draw order, the last with the first) | Accept; any fixed derangement has the same null; this one is the simplest to audit | §3 [open] 3 |
| D4 | Reviewer | Whether the clip families' real bias (−q·w_T/D ≤ 7.3·10⁻⁵ SE₀) needs a sentence in the fixture table | Yes, one sentence; it changes no probability in the fourth decimal | §1.2 |
| D5 | Reviewer, owner | Evaluate A3 and A4 before A8 exists, with the qualifier | The owner's decision (R4-7); engineering view: acceptable only as a qualified result | `M2_5_BINDING_RUN_INSTRUCTIONS.md` |
| D6 | Reviewer | **Allow unit mode (`--block-size`, `--jobs`) in binding runs** | Allow: the population and every statistic are the same bits for any block size, worker count and order (section 3) | section 3, `M2_5_PARALLEL_EXECUTION.md` §§2–3, 9 |
| D7 | Reviewer | **Allow `--checkpoint-dir` in binding runs** (resumption after an interruption) | Allow, with the procedural rule of section 4 (a started run is finished on the same frozen tree; every interruption is reported) | section 4 |
| D8 | Owner | Where and when the A3 run (about 11.6 h with one worker on a loaded 2-CPU machine) is made, and with how many workers | An otherwise idle machine with at least 2 free cores, unit mode, J = number of free cores, B = 100; not the owner's music workstation unless the owner permits it under Music Production Protection | section 5 |
| D9 | Integration authority | Re-check the R4-8 root list against roots registered since (in particular M2.4's), then `--freeze` | After D1 to D7 | binding instructions §1 |

## 2. The statistical method (Revision 5; unchanged since round 11)

- **Why a revision.** The estimator P̂_h is unbiased (E[P̂_h] − P_h = −q·w_T/D exactly; 0 for P-a3 and tanh,
  ≤ 7.3·10⁻⁵ SE₀ for the clip). The R4-5 statistic divides each error by the standard error of the **same** capture,
  which is correlated with it: E[e] ≈ −1/√(SNR·W_C), down to −0.027. A conforming implementation would pass A3(b)
  with probability **0.900** per phase, not the stated 0.975.
- **R5-2.** e×_i = d_i / SE_(i+1 mod m) over the captures of a family that returned an interval, in draw order;
  t× = mean/(sd/√m); A3(b) passes iff |t×| ≤ 3.2 in each of the 18 families. E[e×] = 0 iff E[P̂_h] = P_h, for any
  noise law. No free parameter; nothing tuned on data.
- **What it does not test.** No t-type statistic sees the size of the SE (it cancels). The size of the SE is tested
  by A3(a) alone: a 10 % misstatement rejected in one family with probability 0.85 to 0.99; a 5 % one with 0.16 to
  0.35 per family, 0.97 to 0.999 when common to all 18.
- **Pass probabilities of a conforming implementation, one phase:** A3(a) 0.956, A3(b) 0.975, A3(c) 0.957.
- **Validation (E-A3R5, pre-registered, one run, 660 000 captures on throwaway root 3256987080092290939):
  VALIDATED, 70 of 70 checks.** Effect (ii) present in the same-capture statistic (pooled z₀ = −16.3, −10.0) and
  absent from t× (|z×| ≤ 1.47); stated coverages under a misstated SE hold to the third decimal; t× unchanged by
  the SE factor to 1.4·10⁻¹⁵. Not shown: non-Gaussian or coloured noise; the A3(c) families.
- **Frozen text.** Revision 5 section SHA-256 `ec030888ab20630070e6b1da8aef63c46831c1e6f207c981b1e577d7bc095542`
  (after CRLF → LF; checked by `tests/analytic/test_m2_5_revision5.py`, which passes in round 13). Revision 4 and
  everything above it byte-identical (SHA-256 `97281ce355fbf36228fb52e0953aebc16ea311c3d2f2c9b788d8d163e8c37afc`).
- **Harness.** `scripts/m2_5/binding_evaluation.py` judges `t_cross`; reports `t`, the two means and
  `sd_standardised_error`. The draws are those of R4-5.

## 3. Execution: block sizes, worker counts and order do not change the statistical experiment

**Statement.** For a given root, criterion and n, the population of captures and every reported statistic are the
same, bit for bit on one machine, whether the run is serial, family-parallel (`--jobs J`), or in unit mode with any
block size B ≥ 1, any number of workers J ≥ 1 and any order of execution or completion, and whether or not it was
interrupted and resumed. The record differs only in its `timing` block and, in unit mode, an added `parallel` block
(the unit log, itself a function of root, criterion, n and B only).

**Why (the argument, `M2_5_PARALLEL_EXECUTION.md` §§2–3).**
1. *Same draws.* Family f draws from child f of `SeedSequence(root).spawn(F)`, captures in order (R4-5). A unit
   (f, b) is a contiguous slice of that same stream: its generator is family f's, advanced by drawing and discarding
   exactly the vectors the serial run draws first. Capture i of family f receives the same N numbers for every B and
   J. Nothing else consumes random numbers. No worker identity, process id, time or completion order enters.
2. *Same vectors, same order.* Units return per-capture rows, never sums. The parent assembles them in plan order
   (family, block), never in completion order, and hands each family's vector to the same summarising code as the
   serial path. Every floating-point sum sees the same values in the same order. The R5-2 pairing is applied to the
   assembled family vector, so it crosses block boundaries exactly as in the serial run: **B never enters a
   statistic.**
3. *Every unit exactly once.* The parent refuses (no record) a missing, duplicated, unplanned or misplaced unit, a
   unit with the wrong number of rows, a broken stream-fingerprint chain, or two units starting at one state.
4. *One thread per worker.* Unit mode with J > 1 refuses unless `OMP_NUM_THREADS` and `OPENBLAS_NUM_THREADS` are 1.

**Evidence.**

| Evidence | Where | Result |
|---|---|---|
| Unit mode equals the serial default bit for bit, B = 1, 3, 7, 50 (A3), 2, 5 (A4); any completion order; real workers J = 1, 2, 3; resumed run; guards | `tests/analytic/test_m2_5_parallel.py` (13 tests, round 12) | pass on Linux x64, macOS ARM64, Windows x64 (CI 48420391273; no harness or test change between `69a71ac` and round 13's first commit) |
| Failure recovery: dead worker, failing unit, whole run killed, `spawn` workers, damaged checkpoints, exit code 3 | `tests/analytic/test_m2_5_parallel_recovery.py`, M25-PAR-R13-01 to 05 (round 13) | pass locally (Linux); not yet run on macOS or Windows |
| Serial default unchanged since the commit before unit mode (`bcb76c9`), real fixtures | evidence run, EQ-0 | PASS: identical text for A3 (n = 2) and A4 (n = 4), every family complete |
| The harness's command line, one throwaway root, full-size fixtures, 18 A3 runs (serial ×3; family-parallel J = 2 ×3; unit mode B = 2 with J = 1 ×3 and J = 2 ×3, B = 1 and B = 3 with J = 2, B = 2 with `spawn` workers; three resumed runs) and 3 A4 runs | evidence run, EQ-1 to EQ-3 | PASS: one record hash for all 18 A3 runs and one for the 3 A4 runs (apart from `timing` and `parallel`); one unit log per block size |
| Family statistics recomputed from the stored rows by code that does not use the harness | AG-1, AG-2 | PASS: every count exact, every A3(b) statistic within 10⁻¹²; 96 checksums and the stream chain verify |
| Hand mutations of the unit-mode code | `results/m2.5/parallel/round13_mutations.json` | PASS: the unmodified harness passes; 16 of 16 mutations caught (assembly order, positioning, stream layout, every refusal, checkpoint header and checksum, the round-12 pool, abort handling, thread and time-budget guards) |

**Across machines.** The random draws are the same on every platform for a fixed NumPy version (integer
algorithms; pinned). The measurements may differ in the last bits (FFT and BLAS kernels dispatch on the CPU; LIM-21:
10⁻¹⁵ to 10⁻⁸ relative between machines, no verdict change). So bit-identity is claimed **for one machine and
environment**, and across machines the claim is identical draws and results within the platform tolerance. The CI
evidence above shows, on each of the three platforms, (i) the serial default equal to the Linux snapshot of
`bcb76c9` within 10⁻⁹ relative (integers exactly) and (ii) unit mode, including real worker processes started with
`spawn` on macOS and Windows, equal to that platform's serial result bit for bit. **Not shown:** byte-identical
records across platforms, and the round-13 recovery tests on macOS and Windows. What would show them: one binding CI
run (`[full-ci]`) with this round's tests, plus a small step that runs the EQ-1 configurations of
`scripts/m2_5/parallel_evidence.py` on each platform and compares the record hashes across platforms. Not launched
(CI minimisation; TASK.md section 15). A binding run is made once, on one machine, whose environment its record
names, so the binding claim does not depend on cross-platform identity.

## 4. Failure recovery and what resuming can and cannot do

- **Measured defect, corrected in round 13.** The round-12 unit mode waited forever when a worker process died
  (`multiprocessing.Pool`). Now a dead worker or a failing unit aborts the run at once: exit code 3, no record; the
  units already delivered are kept (each with a checksum) and a restart with the same arguments resumes. Evidence:
  RC-1 to RC-3 (PASS: a killed worker aborted with exit code 3 in 35 s and the restart resumed the 6 stored units; a killed process group resumed likewise; a checkpoint altered by one part in 2⁴⁰ was refused by name and, once removed, recomputed alone) and M25-PAR-R13-01 to 05.
- **Not changed:** the family-level `--jobs` of the default path still uses `Pool.map` and would wait forever if a
  worker died. If D6 is approved, binding runs with J > 1 should use unit mode; otherwise J = 1 is the safe choice.
  *(Round 14: reproduced and corrected; a dead worker now aborts with exit code 3 and no record. See
  `docs/M2_5_REVIEW_EVIDENCE_R14.md`. Unit mode is still preferred: the default path has no checkpoint.)*
- **Why resuming cannot change the outcome.** The population is a deterministic function of (frozen tree, root);
  every planned unit is used exactly once (the unit log); a stored unit is accepted only if its header (criterion,
  root, n, B, commit, harness hash) and its checksum match. A damaged file is removed and recomputed from its key,
  giving the same rows.
- **What the harness cannot enforce.** Checkpoint files hold per-capture rows. Someone could read them and decide not
  to finish (optional stopping). The safeguard is procedural and is proposed for the binding instructions: a binding
  run that has started is completed on the same frozen tree; every interruption, abort and restart is reported in
  the round report; an abandoned run still spends its root; the checkpoint directory lies outside the repository
  (the harness enforces this) and is not opened before the record is written.
- **Proposed text for `M2_5_BINDING_RUN_INSTRUCTIONS.md` §3 (not applied; for D6 and D7):** "With unit mode:
  `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PY scripts/m2_5/binding_evaluation.py --criterion A3 --phase calibration
  --binding --block-size 100 --jobs J --checkpoint-dir <outside the repository>`. Exit code 3 means the run was
  aborted after drawing began: no record exists; restart the same command; report the abort and the restart. Do not
  open the checkpoint directory before the record is written; delete it after the record is committed."

## 5. Cost (indicative; a shared 2-CPU machine)

All figures: `docs/M2_5_PARALLEL_EXECUTION.md` §9.2 and §9.3, from one evidence run on a shared 2-CPU container
in which other processes used 0.1 to 1.2 CPUs on average throughout. They are indicative, not definitive.

- **Run time.** One A3 phase unit (one capture of each of 24 families) took 5.4 to 9.5 s with one process (round 11:
  10.4 s at load about 3; rehearsal 2: 4.5 s, less loaded). The planning figure stays round 11's **about 5.8 h per
  phase, 11.6 h for both, with one worker on a loaded machine**. Two workers gave **no measurable speed-up on this
  machine during the run** (a second CPU was mostly in use by others); the spread between repeats exceeded any
  difference between configurations. On two free cores the expected gain is up to a factor of 2; it has not been
  measured. **Scaling above 2 workers has not been measured and is not extrapolated.**
- **Overhead of unit mode.** Positioning a unit costs 11.5 to 13.3 ns per discarded variate: 3.6 to 4.1 CPU-minutes
  per A3 phase at B = 100 (7.3 to 8.5 at B = 50), about 1 % of a phase. Nothing else measurable at n = 4.
- **Memory.** About 0.4 GiB for one process (reached before any population is drawn); each worker adds about 0.4
  GiB (398 MiB peak per forked worker; 391 MiB with `spawn`). The parent holds 11 MiB of rows for a full A3 phase;
  checkpoints take at most 36 MB per phase.
- **Choice of B.** B = 100 gives 480 units per A3 phase (20 per family), about 1 % positioning overhead and, on an
  interruption, a loss of at most one unit per worker in progress (100 captures of one family: from about 1 s for P-a3 and the null families at N = 2¹⁴ to about 2 to 3 minutes for the clip families at N = 2¹⁶, from the per-capture times of this run). Each unit also repeats its family's noise-free preparation; at B = 2 that cost was not measurable.

## 6. Limitations

- Bit-identity across machines is not claimed (section 3); the round-13 recovery tests have run on Linux only.
- Worker-count scaling above 2 has not been measured anywhere and is not extrapolated.
- All round-13 timing and memory figures come from a shared 2-CPU container with other sessions' jobs running; they
  are indicative only.
- The family-level `--jobs` of the default path keeps the dead-worker behaviour (section 4). *(Corrected in round
  14: `docs/M2_5_REVIEW_EVIDENCE_R14.md`.)*
- Optional stopping after an interruption is prevented procedurally, not technically (section 4).
- A8 is unevaluated; A5(b), A6, A7, A9, A10(b, c) are UNEVALUATED (R4-6).
- Revision 5's validation assumed Gaussian white noise; the A3(c) families were not part of it.
