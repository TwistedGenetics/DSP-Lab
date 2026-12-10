# M2.5 A3: safe parallel execution of the binding harness (design note, OWNER-030)

Status: design note of workstream D6, round 12, written **before** the code it describes. No reserved root has been
used; no binding experiment has been begun; the hashed Revision 5 section of `docs/M2_5_PREREGISTRATION.md` is not
edited. Sections 1 to 6 were committed before any code of this round; section 7 (record) is filled in afterwards and
says where the implementation differs from this note.

Owner instruction (OWNER-030): "Retain the revised standardised-error method as a candidate pending independent
review. Do not launch the estimated 11.6-hour binding experiment yet. Prepare the final review package and
investigate safe parallel execution without compromising statistical validity or reproducibility."

## 1. What the harness does today (commit bcb76c9)

`scripts/m2_5/binding_evaluation.py`:

- **Streams.** Family f of a criterion (24 for A3, 16 for A4, in the fixed order of `families()`) draws from
  `default_rng(SeedSequence(root).spawn(F)[f])`, F = the number of families. Inside a family the captures are drawn
  one after the other from that single generator: capture i uses the i-th call
  `rng.standard_normal(N)`. Nothing else consumes random numbers (`trial` makes exactly one draw per capture; the
  analyser and `prepare` use none). This is what the pre-registration fixes (R4-5, hashed inside Revision 4:
  "Seeds: `SeedSequence(root).spawn(F)` in the family order below, one `default_rng` per family, captures drawn in
  order"; Revision 5 R5-2: "the 18 + 6 families, their order and their streams (R4-5)" unchanged).
- **Existing `--jobs J`.** `multiprocessing.Pool(J).map(run_family, jobs, chunksize=1)`: the unit of work is a whole
  family; a worker rebuilds the family's generator from `(root, F, f)` alone; `map` returns the results in family
  order whatever the completion order; each family computes its own statistics (counts, t×, t, sd(e)) from its own
  captures in draw order. No floating-point sum crosses a family boundary.

Does the existing path satisfy the three requirements?

| Requirement | Existing family-level `--jobs` | Remark |
|---|---|---|
| (i) independent, non-overlapping streams derived from root and unit index only | **Yes.** The stream of a unit is child f of `SeedSequence(root)`; NumPy's spawned children are designed to be independent; no worker identity, process id, time or order enters | — |
| (ii) bit-identical for any J, including 1, and any scheduling order | **Yes for a complete run** (everything except the `timing` block, which holds wall times and `jobs`). **No with `--time-budget-s`** (rehearsal only; the cut-off depends on the clock; binding mode refuses that flag) | The existing tests compare two serial runs only; J > 1 was never tested |
| (iii) resumption | **None.** An interrupted run writes nothing; a restart redraws the same population from the root. No statistic is shown before the record is written (the progress line prints a family name, a count and seconds) | Honest, but an interruption after 5 h loses 5 h |

Two limits of the family unit, both about run time and neither about validity:

1. **The largest family bounds the speed-up.** From the committed timing
   (`results/m2.5/a3_revision5/A3_phase_timing_3220195012613365584.json`): one phase unit costs 10.42 s, of which
   the largest family (clip, N = 2¹⁶, SNR 0.1) 1.98 s. Whatever the number of workers, a phase cannot finish before
   that family: speed-up ≤ 10.42/1.98 = **5.25**. In the dispatch order of `Pool.map` (family order, next free
   worker) the same figures give 1.93 (2 workers), 3.30 (4), 5.17 (8); the best possible assignment gives 2.00,
   3.99, 5.25. These are computed from 6 or 12 timed captures per family on a loaded machine, not measured.
2. **Nothing smaller than a family can be saved**, so there is no useful checkpoint.

A third, practical limit: `run_family` is found by a worker through its module, which works where the worker is
forked (Linux) or where the harness runs as a script (any system), but a test that loads the harness under another
module name cannot start workers on a system without `fork` (macOS default, Windows).

## 2. The unit of work proposed: (family, block), a contiguous slice of the family's own stream

A **unit** is identified by the key (criterion, root, n, family index f, block index b, block size B) and covers the
captures `start = b·B … min(start + B, n) − 1` of family f, in draw order. Its generator is

> `default_rng(SeedSequence(root).spawn(F)[f])`, **advanced past the first `start` captures by drawing and
> discarding `start` vectors `standard_normal(N)`**, exactly the calls the serial run makes.

So the units of one family are consecutive, disjoint, gap-free slices of the **same** stream that the serial run
uses, and units of different families lie on different spawned children. Consequences:

- **The stream layout is not changed at all.** Capture i of family f receives the same N numbers as in the serial
  run, for every B and every number of workers. The pre-registered text (R4-5, R5-2) describes this layout
  already; **no word of the hashed Revision 4 or Revision 5 text changes, only the implementation**, and the serial
  default stays bit-identical to today's.
- **Independence and non-overlap (i).** Between families: spawned children, as today. Inside a family: the slices
  are non-overlapping segments of one PCG64 stream, which is exactly the serial situation (the captures of a
  family were always consecutive segments of one stream). Nothing depends on a worker's identity, a process id,
  the time or the completion order: a unit is a pure function of its key.
- **Why not a new spawn per block** (`SeedSequence(root).spawn(F)[f].spawn(blocks)[b]`, or a key
  (root, phase, family, block))? It would be equally valid statistically and would need no skip-ahead, but it
  **changes the numbers drawn**: the serial result for a given root would no longer be today's, the block size
  would become part of the definition of the population (a pre-registered parameter that R4-5 does not contain),
  and the sentence "one `default_rng` per family, captures drawn in order" of the hashed text would be false. That
  is an amendment of the pre-registration, to be reviewed; the slice layout needs none. Not proposed.
- **Why not `PCG64.advance`?** `standard_normal` uses the ziggurat method, which consumes a variable number of
  raw 64-bit outputs per normal variate, so the raw position of capture `start` is not a known multiple. Drawing and
  discarding is exact. Its cost is known: at B = 100 and n = 2000 a phase discards 1.9·10¹⁰ variates in total
  (Σ over families of N·B·nb(nb − 1)/2, nb = n/B), about 6 minutes of CPU at the 19 ns per variate measured on
  this machine, 1.7 % of a 5.8 h phase; it grows as 1/B (B = 50: 3.5 %; B = 25: 7 %).
- **Run-time proof of the layout.** Each unit returns a fingerprint (SHA-256) of the generator state at its start
  and at its end. The assembler requires, for every family, start fingerprints all distinct over the whole run and
  `end(f, b) == start(f, b + 1)`. A unit that reused a stream, skipped a different number of captures or drew a
  different number of values breaks the chain and the run is refused (no record).

## 3. Reproducibility (ii): how the order is fixed

- A unit returns its per-capture rows (covered, valid, error − truth, standard error, or an error code): no sum.
- The parent keeps the units in a dictionary by key and **assembles them in the canonical plan order** (family
  index ascending, block index ascending), never in completion order. The rows of a family are concatenated in
  draw order and handed to the **same** summarising code as the serial path (counts; `a3_bias_statistics` for t×,
  t, sd(e)). Every floating-point sum (`np.mean`, `np.std` over the family's vector) therefore sees the same
  values in the same order as the serial run: same pairwise-summation tree, same bits. The pairing of R5-2
  (capture i with the standard error of capture i + 1, the last with the first, over the captures that returned
  an interval) is applied to the assembled family vector, so it crosses block boundaries exactly as in the serial
  run; a block size never enters a statistic.
- Before assembling, the parent checks the set of keys against the plan: **every planned unit exactly once**; a
  missing, duplicated or unplanned unit, a unit with the wrong number of rows, or a broken fingerprint chain is a
  refusal (nothing is written).
- The record of a unit-mode run equals the record of the serial default except for one added block `parallel`
  (block size, number of units, the unit log: key, start, count, captures done, fingerprints) and the `timing`
  block (wall times, number of workers, which units were resumed). `parallel` is itself a function of
  (root, criterion, n, B) only.
- **Not reproducible, by design:** `timing`. **Refused in unit mode:** `--time-budget-s` (a clock-dependent cut).

## 4. Resumption (iii)

Proposal: an opt-in checkpoint directory. The parent (one writer) stores each completed unit once, as one file,
with a header (criterion, root, n, B, family, block, start, count, commit, SHA-256 of the harness after CRLF → LF).
On a restart with the same arguments, a stored unit whose header matches is read instead of recomputed; a header
that does not match, or an unreadable file, is a refusal. Floats are stored by `repr` (shortest round-trip), so a
resumed run is bit-identical to an uninterrupted one. In binding mode the directory must lie outside the
repository (a file inside it would make the tree dirty and the restart would be refused, correctly).

Why resuming cannot leak information:

1. **Nothing is displayed.** Progress lines carry a unit key, a capture count and seconds. No count of covered
   captures, no mean, no t is computed before all units are in; the statistics exist only in the final,
   write-once record.
2. **Nothing can be adjusted.** In binding mode the criteria text, the harness, the analysis modules and the
   configuration are frozen by hash and re-verified at every start; the root is fixed. The outcome is a
   deterministic function of (frozen tree, root). A restart cannot produce a different outcome, whenever it happens
   and whatever was computed before.
3. **Every unit once.** The run log in the record lists every planned unit exactly once with its fingerprints; a
   unit cannot be dropped, repeated or replaced by another draw.

What the harness cannot enforce, stated plainly: the checkpoint files contain per-capture results, and a person
could read them and then decide **not to finish** the run (optional stopping). The safeguard is procedural and
belongs in the run instructions: a binding run that has started is completed on the same frozen tree; an
interruption and the restart are recorded in the round report; an abandoned run still spends the root. The same
holds today for an interrupted serial run (nothing is on disk then, so there is nothing to read; the checkpoint
trades that for the lost hours). Whether to allow the checkpoint in binding mode is put to the reviewer in the
review package; without it, an interrupted run is simply restarted from the beginning.

## 5. Threads and what can still differ between machines (iv)

- One worker = one process = one thread: `OMP_NUM_THREADS=1` and `OPENBLAS_NUM_THREADS=1`, as everywhere in this
  project. Unit mode with more than one worker refuses to start unless both are set to 1 and records them:
  J workers with a multi-threaded BLAS would oversubscribe the cores (a run-time fault), and a threaded BLAS may
  split sums differently (a last-bit fault).
- On **one** machine with one set of libraries the result is bit-identical for every J, B and order (tested).
- Between machines the random numbers are identical (PCG64 and the ziggurat are integer algorithms with fixed
  tables; NumPy guarantees the stream for a fixed version; the freeze record pins the version), but the
  **measurements** may differ in the last bits: FFT and BLAS kernels dispatch on the CPU (AVX2, AVX-512, NEON),
  the BLAS version differs between wheels, and `libm` differs between systems. The project's recorded experience
  (LIM-21, `docs/LIMITATIONS_REGISTER.md`): 10⁻¹⁵ to 10⁻⁸ relative in noise-dependent values between machines on
  identical code, with no verdict change. A count (covered, valid) can change only if a capture lies within that
  distance of its interval's end; t× moves by the same relative amount. So: **bit-identity is claimed for a fixed
  machine and environment; across machines the claim is identical random draws and results equal to the
  project's platform tolerance**, and a binding run is made once, on one machine, whose environment the record
  names. Parallel execution adds nothing to this: a worker is the same code on the same machine.

## 6. What is to be implemented (opt-in; the default path is not touched)

- `--block-size B` selects unit mode; `--jobs J` then sets the number of workers (J = 1 runs the units in the
  parent). `--checkpoint-dir DIR` (unit mode only) enables resumption. Without `--block-size` the harness behaves
  as today, including the family-level `--jobs`.
- Every guard is kept and applies before any unit starts: reserved root without `--binding`, dirty tree or missing
  freeze in binding mode, spent root, existing result, write-once record, deterministic gate first.
- Tests (tiny configuration, harness test root): serial default equal to today's numbers; unit mode J = 1, 2, 3 and
  several B equal to the serial default bit for bit; shuffled unit order; duplicated, missing and unplanned units
  refused; first draws of all units distinct; fingerprint chain; resumption equal to an uninterrupted run and a
  foreign checkpoint refused; guards. Hand mutations recorded with the test that catches each.
- Measurement, not estimate: a reduced A3 rehearsal timed with 1 and 2 workers on this machine (new throwaway root,
  timing only, never evidence).

## 7. Record (after implementation; written in round 13)

Round 12 stopped on a usage limit before this section was written. It is written in round 13 from the commits
`7e778d1` (this note, sections 1 to 6, before code) and `bc35918` (code, tests and snapshot), merged at `d6ddcd7`.

- **Implemented as designed (section 6):** `--block-size`, `--jobs`, `--checkpoint-dir`; the unit key; positioning
  by drawing and discarding; start and end fingerprints and the chain check; assembly in plan order; refusal of a
  missing, duplicated, unplanned or misplaced unit; one-thread check for `--jobs > 1`; `--time-budget-s` refused in
  unit mode; checkpoint outside the repository in binding mode; every earlier guard first. The serial path was
  refactored (`run_family` now calls the shared `summarise_family`); its numbers are unchanged (round-13 check EQ-0,
  section 9).
- **Snapshot.** `tests/fixtures/m2_5/serial_tiny_bcb76c9.json`, SHA-256
  `9d255d4c7f9c529e576ceded70b59e06319acc68139296651972544eb43a251f` (the hash the test docstring refers to; it was
  not recorded here in round 12).
- **Hand mutations.** The round-12 report and `docs/MATHEMATICAL_CONTRACTS.md` state "8 hand mutations caught", but
  no list of the mutations or of the tests that caught them was committed. Round 13 therefore repeats the mutation
  check with a committed record (section 9); the round-12 figure is not relied on.
- **Defect found in round 13 (section 8).** With `--jobs > 1` the unit mode used `multiprocessing.Pool.imap_unordered`.
  When a worker process dies abruptly (killed, out of memory), `Pool` replaces the process but loses its unit, and
  the parent waits forever: measured in round 13 (a worker ended with `os._exit` in a 32-unit A4 run; the parent was
  still waiting, idle, after 90 s). No result was ever wrong and no record was written, but a run never ended.
  The family-level `--jobs` of the default path (`Pool.map`) has the same behaviour; it is not changed (the default
  path stays as it was) and is listed as a limitation in section 10.

## 8. Round 13 (TASK.md section 12): failure handling and the evidence plan (written before the evidence run)

### 8.1 Change to unit mode (commit `3b5fcb4`; default path untouched)

- The worker pool is a `concurrent.futures.ProcessPoolExecutor`. A worker process that dies raises
  `BrokenProcessPool`; a unit that raises an exception is reported with its key. Either aborts the run at once:
  **exit code 3, `ABORTED (no record written)`**, no result file. In the parent (J = 1) a unit that raises does the
  same. Units already delivered stay in the checkpoint directory; a restart with the same arguments resumes.
- Each checkpoint file stores the SHA-256 of the canonical JSON of its unit; a resumed unit whose content does not
  match is refused by name (`damaged`). In round 12 an altered but readable checkpoint changed the result unnoticed
  (the round-12 test asserted exactly that); the test now expects the refusal, then removes the file and checks that
  only that unit is recomputed and the result equals the serial one. A damaged or unreadable file is removed on its
  own (its unit is a pure function of its key); the whole directory need not be discarded.
- Exit codes: 0 PASS; 1 FAIL or STOPPED; 2 refused; **3 aborted after drawing began (unit mode)**; 4 crashed or INCOMPLETE (round 16, reviewer C10: `docs/M2_5_EXIT_CODE_4_R16.md`; until then 1). In
  binding mode an abort spends the root as any interruption does (section 4): the restart must be made on the same
  frozen tree and recorded in the round report.
- Tests `tests/analytic/test_m2_5_parallel_recovery.py`, IDs **M25-PAR-R13-01 to 05** (real processes for 01 to
  03): a dead worker and a failing unit abort within the 300 s limit and the restart resumes to the serial result;
  the parent and its workers killed together, then resumed; workers started with `spawn` (the macOS and Windows
  default) at block sizes 1 and 2; stale temporary files and four kinds of damaged checkpoint; the command line's
  exit code 3 with no record. Reference: the serial default path on the same machine; tolerance none (equal as
  JSON text).

### 8.2 Evidence run (stated before it is made)

`scripts/m2_5/parallel_evidence.py`, run once on a clean committed tree. It runs the harness's own command line in
subprocesses, on **one throwaway root** for every configuration: label "DSP-LAB M2.5 parallel execution evidence:
equivalence, timing, memory, recovery (throwaway, never evidence for a criterion, round 13)" → root
**2180349323665432664** (`git grep` finds neither number before this round; it is neither reserved nor spent). The
round-12 timing label of the test file ("… A3 parallel execution timing (throwaway, timing only, round 12)" → root
1935534847035731039) was never used and is not used now. A3 at n = 4 and A4 at n = 4 captures per family, with the
**full-size fixtures** (A3: N = 2¹⁴ and 2¹⁶, K up to 41). Records go to a scratch directory outside the repository;
only the summary `results/m2.5/parallel/round13_parallel_evidence.json` is committed, and it marks the root as
used.

Runs: (1) timing: serial default S, family-level `--jobs 2` F2, unit mode B = 2 with 1 worker U1 and with 2 workers
U2, three times each, interleaved and rotated; (2) unit mode B = 1 (checkpointed), B = 3 (uneven blocks 3 + 1),
B = 2 with workers started by `spawn`; A4: S, B = 1 and B = 3 with 2 workers; (3) recovery: a worker killed by
SIGKILL from outside once 6 units are stored, then a restart; the whole process group killed the same way, then a
restart; a copy of a complete checkpoint directory with one value of one unit changed in the last bits of its
mantissa, then the same with that file removed.

Checks (each PASS or FAIL; the run is one run, recorded as it comes):

| ID | PASS iff |
|---|---|
| EQ-0 | the serial default path of this commit gives, as JSON text, the families of the harness of `bcb76c9` (the last commit before unit mode) on the same root, n and machine (A3 n = 2, A4 n = 4; full fixtures; `run_family` called directly in two fresh interpreters) |
| EQ-1 | all 18 completed A3 runs give one and the same record apart from `timing` and `parallel` (SHA-256 of the canonical JSON) |
| EQ-2 | the same for the 3 A4 runs |
| EQ-3 | the unit log is the same for every unit-mode run of one criterion and block size |
| AG-1 | every family count of the B = 1 record and every A3(b) statistic (t×, t, the two means) recomputed from the checkpoint rows by code that does not use the harness (`math.fsum`, its own R5-2 pairing): counts exactly, floats within 10⁻¹² relative |
| AG-2 | every checkpoint checksum and the stream-fingerprint chain verify, and the blocks cover every capture once |
| RC-1 | killed worker: exit code 3, no record, at least one and fewer than all units stored; the restart resumes exactly the stored units and gives the EQ-1 record |
| RC-2 | killed process group: the restart resumes exactly the stored units and gives the EQ-1 record |
| RC-3 | damaged checkpoint: exit code 2 naming the file as damaged; after removing it the restart recomputes that unit only and gives the EQ-1 record |

Measured and reported without a threshold: wall time, deterministic-gate time and population time of every run
(the population time is the harness's `total_seconds` minus its gate time); machine load (`/proc/loadavg` before
and after) and the CPU seconds that **other** processes used during each run (`/proc/stat` minus the run's own
`wait4` CPU time); `nproc`; peak memory (summed RSS of the process tree sampled every 0.1 s; the kernel's peak
`VmHWM` per process; `wait4` `ru_maxrss`); the cost of positioning a unit (ns per discarded variate, N = 2¹⁴ and
2¹⁶); the memory the parent needs for the rows of a full A3 phase (48 000 rows, `tracemalloc`); checkpoint bytes
per capture. **All of it is indicative:** the machine is a shared 2-CPU container with other sessions' jobs; the
script runs at `nice 10`. **Scaling above 2 workers cannot be measured here and is not extrapolated.**

What the run cannot show: equality across machines or operating systems (section 5; see section 9 for the CI
evidence that exists); anything at full size n = 2000 (only the per-capture cost and the memory per unit carry
over); anything about the statistics of a criterion (the root is a throwaway and n = 4).

## 9. Round 13 results (recorded as they came)

### 9.1 Evidence run

`results/m2.5/parallel/round13_parallel_evidence.json`: one run, 2026-12-09 23:27 to 23:51 UTC, at `c783909` on a
clean tree (that commit became `862e525` when rebased onto the other session's commits before the push; the trees
of `src/` and `scripts/m2_5/` are identical in both: `2896d52…` and `61f6db4…`). Root 2180349323665432664. A
dry run of the script on a separate throwaway root (5330205113530907048, label "DSP-LAB M2.5 parallel evidence
script dry run (throwaway, never evidence, round 13)", n = 2, one repeat, before EQ-0 existed) came first; its
summary was not kept as evidence and is not committed; it led to two additions before the commit (EQ-0 and the
check that every family is complete, so that a run stopped at the deterministic gate cannot pass EQ-1 vacuously)
and to the Pss sampling.

**Outcome: all nine checks PASS.**

| ID | Result |
|---|---|
| EQ-0 | the harness of `bcb76c9` and of this commit give identical text (A3 n = 2: SHA-256 `ea9924ec…` both; A4 n = 4: `e57e2068…` both); every family complete |
| EQ-1 | 18 A3 records (serial ×3; family-parallel J = 2 ×3; B = 2 with J = 1 ×3 and J = 2 ×3; B = 1; B = 3; `spawn`; three resumed runs): **one** hash apart from `timing` and `parallel`; every family complete (4 of 4 captures) |
| EQ-2 | 3 A4 records (serial; B = 1, J = 2; B = 3, J = 2): one hash |
| EQ-3 | one unit log per criterion and block size (A3 B = 1, 2, 3; A4 B = 1, 3) |
| AG-1 | 96 units read back; every count and every A3(b) statistic of the B = 1 record recomputed with `math.fsum` and an independent R5-2 pairing: no mismatch (counts exact, floats within 10⁻¹²) |
| AG-2 | 96 checksums verify; the stream-fingerprint chain holds; the blocks cover every capture once |
| RC-1 | one of two workers killed with SIGKILL when 6 units were stored: exit code 3 after 35.4 s, `ABORTED`, no record, no temporary file; the restart resumed exactly those 6 units and gave the EQ-1 record |
| RC-2 | the process group killed when 6 units were stored (exit −9); the restart resumed the 6 and gave the EQ-1 record |
| RC-3 | one value in `A3_2180349323665432664_f08_b00001.json` changed by one part in 2⁴⁰: exit code 2, the file named as damaged; after removing it the restart recomputed that unit only (47 resumed) and gave the EQ-1 record |

Descriptive (no rule): in A3 at n = 4 the R5-2 mean did not change with the summation order in any family (with 4
values per family a reversal rarely changes the last bit); the harness's plan-order assembly does not rely on that.

### 9.2 Timing (indicative: a shared 2-CPU container; `nproc` 2; the run at `nice 10`)

Population time = the harness's `total_seconds` minus its deterministic-gate time (28.9 to 46.6 s per run, the same
work in every run). A3, n = 4, i.e. 96 captures with the full fixtures. "Other CPU" = CPU seconds used by **other**
processes on the machine during the run (`/proc/stat` minus the run's own `wait4` time): 1 CPU-second per second of
wall time means one of the two CPUs was taken by someone else throughout.

| Configuration | Population time, runs 1 / 2 / 3 (s) | Other CPU in the same runs (s) | Load average (1 min) before → after |
|---|---|---|---|
| S: serial default | 21.7 / 30.8 / 25.6 | 45 / 83 / 35 | 1.1→1.6, 4.4→3.6, 2.7→2.1 |
| F2: family-level `--jobs 2` | 19.9 / 28.8 / 29.0 | 50 / 69 / 70 | 1.6→2.2, 2.5→3.4, 2.1→2.6 |
| U1: unit mode B = 2, J = 1 | 22.0 / 38.0 / 31.0 | 6 / 101 / 78 | 2.2→1.5, 3.4→4.1, 3.6→2.7 |
| U2: unit mode B = 2, J = 2 | 26.1 / 41.1 / 23.9 | 43 / 99 / 66 | 1.5→2.5, 4.1→4.4, 2.7→2.7 |

- **Two workers gave no measurable speed-up on this machine during this run.** Other processes used 0.1 to 1.2
  CPUs on average while the runs were made, so a second worker mostly competed for the same CPU. The spread between
  repeats of one configuration (for example U1: 22.0 to 38.0 s) is larger than any difference between
  configurations. This is a statement about this machine at that time, not about parallel execution.
- **Unit mode costs nothing measurable at this size compared with the serial default** (S and U1 overlap). The one
  overhead unit mode adds by design is the positioning of each unit: measured **11.5 to 13.3 ns per discarded
  variate** (N = 2¹⁴ and 2¹⁶, five repeats each, load 1.3). For a full A3 phase (24 families, 12 of N = 2¹⁴ and
  12 of N = 2¹⁶, n = 2000) that is Σ N·B·nb(nb − 1)/2 = 1.87·10¹⁰ variates at B = 100, i.e. **3.6 to 4.1 CPU-minutes
  per phase** (3.83·10¹⁰ variates, 7.3 to 8.5 min, at B = 50). Arithmetic from the measured rate, not a run.
- One A3 phase unit (one capture of each of the 24 families) took 5.4 to 9.5 s of population time with one process
  here (S and U1, population time / 4), between round 11's 10.4 s (load about 3) and rehearsal 2's 4.5 s (less
  loaded). No new full-size estimate is made; the 11.6 h of round 11 (one worker, loaded machine) stands as the
  planning figure.
- **Scaling above 2 workers cannot be measured here and is not extrapolated.** What would measure it: the same
  timed configurations with J = 1, 2, 4, 8 on an otherwise idle machine with at least 8 cores, repeated and
  interleaved, with the load recorded (the method of `scripts/review/benchmark_scaling.py`, which is designed for
  the owner's machines and was not run: this round may use only this container). The upper bound of section 1 for
  family-level parallelism (5.25, set by the largest family) does not apply to unit mode, whose units are B
  captures of one family.

### 9.3 Memory (indicative)

| Configuration | Peak Pss of the run (MiB, sampled every 0.1 s) | Peak RSS per process (MiB, kernel `VmHWM`) |
|---|---|---|
| A3 serial (S, U1) | 415 to 416 | 421 (one process) |
| A3, 2 workers, `fork` (F2, U2, B = 1, 3) | 865 to 937 | parent 404; each worker 398 |
| A3, 2 workers, `spawn` | 1043 | parent 403; workers 391 each (nothing shared with the parent) |
| A4 serial / 2 workers | 398 / 398 | parent 404; workers 314 |

- The parent's 400 MiB is reached before any population is drawn (interpreter, NumPy, SciPy, the deterministic
  gate). A worker's peak does not depend on n (a unit holds B rows), so these per-process figures carry over to a
  full-size run; each additional worker adds roughly one worker's peak. Summed RSS (up to 1135 MiB) counts pages
  that forked workers share with the parent once per process and overstates; Pss is the better figure.
- The rows of a full A3 phase held by the parent: **11.0 MiB** for 48 000 rows (`tracemalloc`, A3 row shape).
  Checkpoint files at B = 1: 71.8 kB for 96 captures (96 files), i.e. at most 0.75 kB per capture, **at most 36 MB
  for a full A3 phase** (less at larger B, where the header is shared by B rows).

### 9.4 Hand mutations

`scripts/m2_5/parallel_mutations.py` → `results/m2.5/parallel/round13_mutations.json` (one run at `430c117`,
clean tree). Each mutation is one exact text replacement in a scratch copy of the harness; the two test files
run with `-x`, so only the first failing test is named. **The unmodified harness passes (19 tests) and all 16
mutations are caught.**

| ID | Mutation | First failing test |
|---|---|---|
| M01 | assembly in delivery order instead of plan order | `test_any_completion_order_gives_the_same_families_and_the_same_unit_log` |
| M02 | a unit positioned one capture too early | `test_unit_mode_equals_the_serial_default_bit_for_bit_for_every_block_size[A3-blocks0]` |
| M03 | a new spawned stream per block instead of a slice of the family's stream | `test_unit_mode_equals_the_serial_default_bit_for_bit_for_every_block_size[A3-blocks0]` |
| M04 | a duplicated unit is accepted | `test_duplicated_missing_unplanned_and_misplaced_units_are_refused` |
| M05 | a missing unit is accepted | `test_duplicated_missing_unplanned_and_misplaced_units_are_refused` |
| M06 | the stream chain is not checked | `test_duplicated_missing_unplanned_and_misplaced_units_are_refused` |
| M07 | the planned extent of a unit is not checked | `test_duplicated_missing_unplanned_and_misplaced_units_are_refused` |
| M08 | two units starting at one state are accepted | `test_duplicated_missing_unplanned_and_misplaced_units_are_refused` |
| M09 | the checkpoint header (another run) is not checked | `test_execute_units_with_an_injected_mapper_and_resumption_from_a_checkpoint` |
| M10 | the checkpoint checksum is not checked | `test_execute_units_with_an_injected_mapper_and_resumption_from_a_checkpoint` |
| M11 | the round-12 pool (a dead worker makes the parent wait forever) | `test_real_worker_processes_one_two_and_three_give_the_serial_result` |
| M12 | a unit that raises in a worker is not turned into an abort | `M25-PAR-R13-01` |
| M13 | a unit that raises in the parent is skipped | `M25-PAR-R13-05` |
| M14 | checkpoints are stored without their checksum | `test_execute_units_with_an_injected_mapper_and_resumption_from_a_checkpoint` |
| M15 | unit mode with several workers accepts multi-threaded BLAS | `test_every_guard_still_applies_in_unit_mode` |
| M16 | unit mode accepts --time-budget-s | `test_every_guard_still_applies_in_unit_mode` |

M11 is the defect of section 7. Under `-x` it was first caught by the round-12 real-worker test for an incidental reason (the mutated pool is never closed; pytest turns the resulting unraisable warning into a failure). A targeted rerun of the mutated copy (output kept outside the repository) showed what catches the defect itself: **M25-PAR-R13-01[exit] reached its 300 s limit with the parent waiting** (the hang) and M25-PAR-R13-01[raise] failed (a raw worker exception instead of an abort); 3 failed in 307 s.

### 9.5 Cross-platform reproducibility (existing evidence only; no CI was launched for it)

- CI run 48420391273 (`69a71ac`, the binding run of round 12; no harness or test change between it and round 13's
  first commit) ran the 13 tests of `test_m2_5_parallel.py` on Linux x64, macOS ARM64 and Windows x64: **all pass
  on all three** (junit files under `ci-evidence/run-48420391273-…/`). On each platform this shows the serial default
  equal to the Linux snapshot of `bcb76c9` within 10⁻⁹ relative (integers exactly), and unit mode, including real
  worker processes (started with `spawn` on macOS and Windows), equal to that platform's serial result **bit for
  bit**.
- Not shown: byte-identical records across platforms (not expected; LIM-21), and the round-13 tests
  (M25-PAR-R13-01 to 05) on macOS and Windows: the routine CI that this round's code push triggers runs Linux only.
  What would show both: one binding CI run with this round's tests plus a step running the EQ-1 configurations of
  `scripts/m2_5/parallel_evidence.py` on each platform and comparing the record hashes across platforms.

## 10. Limitations after round 13

1. The family-level `--jobs` of the default path still uses `multiprocessing.Pool` and waits forever if a worker
   process dies (measured for the unit-mode pool in round 13; the same library behaviour). Binding runs with
   J > 1 should use unit mode if the reviewer allows it; otherwise J = 1.
2. Optional stopping after an interruption is prevented by procedure, not by the harness (section 4).
3. Timing and memory figures are from a shared 2-CPU machine under load; no speed-up of 2 workers was observed
   there; scaling above 2 workers is unmeasured.
4. Cross-machine equality is claimed to the platform tolerance only; the round-13 tests have run on Linux only.
5. The evidence run used n = 4 per family; the equality argument does not depend on n, but nothing at n = 2000
   was run.

## 11. Round 14 (TASK.md section 13): the family-level `--jobs` hang

**Measured defect, now corrected (commit `44181b7`).** Limitation 1 of section 10 is resolved; limitations 2 to 5
stand.

- **Reproduction, smallest scale.** (a) Library only (`/tmp` script, not committed): `multiprocessing.Pool(2).map`
  over 4 items, the worker of item 2 ends with `os._exit(9)`: still waiting at a 20 s limit (killed, exit 124);
  the same with `concurrent.futures.ProcessPoolExecutor(2).map` raised `BrokenProcessPool` after 0.04 s. (b) The
  harness's own command line (`tests/analytic/m2_5_family_jobs_driver.py`: rehearsal, harness test root, A4,
  n = 2, `--jobs 2`, the worker running family 9 ends with `os._exit(9)`) at `091e8b6`: **still waiting at the
  120 s limit** (M25-PAR-R14-01 FAIL). A 20 s snapshot of the same run: the parent and two workers all sleeping,
  no CPU used after start-up, nothing printed, no record. A4 at n = 2 takes 1.5 s serially here.
- **Root cause (CPython `multiprocessing/pool.py`, Python 3.13.18).** The pool's worker-handler thread treats any
  worker that has exited as one that reached its task limit (`_join_exited_workers`, "exited due to reaching
  their specified lifetime"), joins it and starts a replacement (`_maintain_pool`). The task the dead worker had
  taken from the queue is neither re-queued nor failed, so the `MapResult` never completes and `map` waits for
  ever. `ProcessPoolExecutor` instead waits on every worker's sentinel and marks the pool broken
  (`wait_result_broken_or_wakeup`), failing every pending future with `BrokenProcessPool`. The defect in
  DSP-Lab's code was the choice of `Pool.map` with no liveness check on the default path; unit mode had been
  moved off `Pool` in round 13 (section 8.1).
- **Fix.** `_family_pool_results` runs the families with `ProcessPoolExecutor.map` (results in family order,
  as `Pool.map` returned them, so the record is unchanged). `BrokenProcessPool` becomes `Aborted`: **exit code 3,
  `ABORTED (no record written)`**, as in unit mode. A family that raises an exception propagates it unchanged
  (exit 1 with a traceback, no record; since round 16 exit 4, `CRASHED`, reviewer C10), as with `--jobs 1` and as before. The serial default (`--jobs 1`) is not
  touched. The default path has no checkpoint: after an abort a restart redraws the same population from the
  root. `import multiprocessing` stays (hand mutation M11 of section 9 substitutes the round-12 pool).
- **Tests** (`tests/analytic/test_m2_5_family_jobs.py`; real processes; 120 s limit per driver run, after which
  the driver's whole process group is killed so no worker is left behind):

| ID | What | `091e8b6` (before) | `44181b7` (after) |
|---|---|---|---|
| M25-PAR-R14-01 | a dead worker with `--jobs 2`: exit 3, "worker process died", no record, within 120 s | **FAIL**: still waiting at 120 s | PASS (1.6 s) |
| M25-PAR-R14-02 | a family that raises, `--jobs 2` and `--jobs 1`: exit 1, the injected error on stderr, no record | PASS | PASS |
| M25-PAR-R14-03[fork], [spawn] | `--jobs 2`, family 0 held back 2 s: record equal to `--jobs 1` as JSON apart from `timing` | PASS | PASS |

  Before: `1 failed, 3 passed in 137.07s`; after: `4 passed in 18.95s`. The existing harness, parallel and
  recovery tests (`test_m2_5_binding_harness.py`, `test_m2_5_parallel.py`, `test_m2_5_parallel_recovery.py`):
  28 passed after the fix. The 16 mutation anchors of `scripts/m2_5/parallel_mutations.py` still occur once each.
  Commands: `nice -n 10 python -m pytest tests/analytic/test_m2_5_family_jobs.py -q -p no:cacheprovider`
  (Linux x64, Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1, shared 2-CPU container). Not yet run on macOS or Windows.
- **Consequence for D6 and D8.** The family-level `--jobs` no longer hangs, but it still loses everything on an
  abort (no checkpoint) and its speed-up is bounded by the largest family (section 1). Unit mode stays the
  recommended way to use more than one worker in a binding run.
