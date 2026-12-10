# Parallel research and development programme: dependency graph and roadmap

This document implements owner directive 15 (`docs/governance/reviews/2026-12-01_15_OWNER_ACCELERATED_PARALLEL_PROGRAMME.txt`) §§3, 4, 11 and 12.

- **Integration authority:** this session. It owns `development/m2-advanced`, the shared contracts and every merge.
- **Production implementation of a new measurement milestone needs its authorisation.** Research, specification and reference preparation proceed concurrently.

## 1. Workstreams and ownership

| Workstream | Scope now | Branch / worktree | Production code allowed now |
|---|---|---|---|
| A: M2.2 closure | Targeted closure, baseline proposal (`docs/reports/M2_2_TARGETED_CLOSURE_REPORT.md`) | `development/m2-advanced` | Orchestration-layer gate and guard only (done); frozen method untouched |
| B: M2.3 aliasing | Specification revision 3 (ready for an authorisation decision) | `development/m2-advanced` | **No.** Waits for M2.2 acceptance and M2.3 authorisation |
| C: M2.4 resampling | Specification, references, verification scripts | `research/m2.4-resampling` (worktree `wt/m2.4`) | No |
| D: M2.5 nonlinear | Specification, references, verification scripts | `research/m2.5-nonlinear` (worktree `wt/m2.5`) | No |
| E: M2.6 oscillator | Specification, references, verification scripts | `research/m2.6-oscillator` (worktree `wt/m2.6`) | No |
| F: Validation infrastructure | Shared contracts (`docs/MATHEMATICAL_CONTRACTS.md`), scaling benchmark, local compute guide, retained-fixture tooling | `development/m2-advanced` | Tools and scripts within authorised scope; shared-core changes need coordinated review |

**Branch policy.**
- Workstream branches are local. The standing instruction is to push only `development/m2-advanced`, so their results reach the remote only through integration commits there.
- Workstreams add files only. They never edit shared files: contracts, error codes, configuration index, registers, inventory.

## 2. Dependency graph

```mermaid
graph TD
  FFT["C1/C5 FFT and windows (M1, implemented)"]
  TF["M2.1 transfer function and impulse response (accepted)"]
  SP["M2.2 detection, statistics workflow, gate (proposed for acceptance)"]
  CON["Shared contracts C1-C13 (proposed)"]
  FOLD["Fold calculator, exact rational plans (M2.3, planned)"]
  LINES["Line estimator with covariance (M2.3, planned)"]
  REF["Reference module: series, Bessel, kernels, quadrature (M2.3 R2, planned)"]
  CONV["Reference convergence records (F)"]
  PROF["Profile layer and finding classes (M2.3 R13, planned)"]
  M23["M2.3 aliasing analyser"]
  M24["M2.4 resampling characterisation"]
  M25["M2.5 nonlinear analysis"]
  M26["M2.6 oscillator analysis"]
  FFT --> LINES
  CON --> FOLD
  CON --> LINES
  CON --> REF
  REF --> CONV
  FOLD --> M23
  LINES --> M23
  REF --> M23
  SP --> M23
  PROF --> M23
  TF --> M24
  FOLD --> M24
  LINES --> M24
  TF --> M25
  LINES --> M25
  FOLD -. "aliased part" .-> M25
  LINES --> M26
  FOLD -. "aliased part" .-> M26
  REF --> M26
  PROF --> M24
  PROF --> M25
  PROF --> M26
```

### Classification of dependencies

| Kind | Items |
|---|---|
| **Independent mathematical operations** (can proceed now, as research references and verification scripts) | Fourier series and tail bounds; Bessel J_n and Jacobi–Anger; Chebyshev and staircase expansions; interpolation-kernel spectra (ZOH, linear, Keys cubic, Lagrange, windowed sinc); polyphase and noble identities; L/M image and alias locations; exponential-sweep harmonic delays; two-tone IMD combinatorics; phase-accumulator arithmetic |
| **Shared measurement primitives** (one owner each, `MATHEMATICAL_CONTRACTS.md` C13) | FFT and windows (existing); fold calculator; line estimator with covariance; reference convergence records; validity, trust and gate; profile layer |
| **Required earlier capabilities** | M2.1 transfer and IR (accepted) for M2.4 and M2.5; M2.2 statistics workflow and gate (proposed) for every later milestone; M2.3 primitives for M2.4–M2.6 production |
| **Configuration dependencies** | Candidate versions are sequential and immutable: 7.0.0 (M2.2) is a candidate; M2.3 proposes 8.0.0; M2.4–M2.6 propose keys for later versions. A version is fixed only when its milestone is authorised, so specifications do not fix numbers |
| **Statistical dependencies** | Generate-once archives with stored stimuli (M2.3 R12); new pre-registered seed roots per phase; spent roots never reused as fresh evidence; Clopper–Pearson procedures shared |
| **Shared source files** (single integration authority) | `src/dsp_lab/errors.py`, `config.py`, `configs/index.json`, `runner/measurement_gate.py`, `runner/policy.py`, `docs/MATHEMATICAL_CONTRACTS.md`, `docs/LIMITATIONS_REGISTER.md`, `docs/TEST_INVENTORY.md`, `docs/governance/ENGINEERING_APPROVALS.md` |

### Provisional dependencies

Where a later milestone needs a primitive that M2.3 has not yet produced, its research uses an **explicitly provisional reference implementation** in `scripts/research/`. That implementation is labelled as such and is not an accepted measurement method. It is replaced by the shared primitive when that primitive exists.

### Integration order

1. M2.2 acceptance decision.
2. M2.3 authorisation.
3. M2.3 shared primitives: contracts confirmed, reference module, fold calculator, line estimator, with their analytic tests.
4. M2.3 analyser and profile layer.
5. M2.4, M2.5 and M2.6 production, each separately authorised. These can proceed in parallel with each other once item 3 exists, because they depend on the primitives, not on the M2.3 analyser.

### Critical path

M2.2 acceptance → M2.3 authorisation → M2.3 shared primitives → (M2.3 analyser ∥ M2.4 ∥ M2.5 ∥ M2.6 production) → their held-out validations → reviews.

Research and specification of M2.4–M2.6 are **off** the critical path in the parallel programme. In the sequential programme they were on it.

## 3. Capacity and measured costs

All figures below are measured; none is an estimate.

| Resource | Measured |
|---|---|
| Development container | 2 CPUs, 7 GB RAM. One integration session plus three concurrent research agents ran in this session |
| Full local regression suite | 397 s (999 tests, 2 CPUs) |
| CI `m1-core` per push | 8–16 min per platform job (runs 46746182663–46758461987) |
| Statistical phase, about 7000 captures | 493 s locally on 2 workers; CI 559–1356 s per platform |
| Archive analysis scaling (387 captures, development container) | 1 worker 54.0 s; 2 workers 31.4 s; outcomes identical (indicative: measured under concurrent load) |
| Owner i9 (64 GB) | **not measured**; `scripts/review/benchmark_scaling.py` measures it (`docs/governance/LOCAL_COMPUTE_ENVIRONMENT.md`) |
| Research and specification time per workstream (C, D, E) | first round (§5): active agent time 22.2, 23.5 and 28.9 min; last workstream commit 39 min after launch, last integration merge 46 min after launch, including one session interruption |

## 4. Parallel versus sequential programme

| | Sequential (existing `M2_IMPLEMENTATION_PLAN.md` §8) | Parallel (directive 15) |
|---|---|---|
| Order | M2.3 spec → impl → acceptance → M2.4 spec → impl → acceptance → M2.5 → M2.6 | Specs M2.3–M2.6 concurrently now; M2.3 primitives first after authorisation; M2.4–M2.6 production concurrently once the primitives exist |
| Review checkpoints | one per milestone, in series | the same checkpoints (no review removed); specification reviews can be batched; production reviews stay per milestone |
| Shared primitives | built inside M2.3 and reused later | the same, with contracts fixed up front, so later milestones do not diverge |
| Compute | statistics per milestone in series on CI | per-milestone held-out runs stay mandatory; they can run concurrently on CI and the owner's machine once their milestones are authorised |
| Elapsed-time reduction | — | The research and specification time of M2.4–M2.6 moves off the critical path. The size of the reduction is **not estimated**. It will be the measured specification time of each workstream (§5), minus any rework caused by changes in M2.3 primitives |

**Not claimed.**
- No production speed-up.
- No completion dates.
- No reduction in review effort.

Independent review remains the limiting step for every acceptance.

## 4a. Proposed infrastructure changes (Workstream F; for coordinated review, not applied)

1. **Thread pinning in the statistics workflow.** `m2-statistics.yml` runs `detection_statistics_v3.py --workers 2` without pinning OpenBLAS threads. NumPy's OpenBLAS here is built with `MAX_THREADS=64`. Proposal: set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to 1 at job level, **from the next authorised statistics phase onwards**.
   - It is not applied retroactively, because BLAS threading can change rounding and the cycle-3 evidence must stay comparable with its own runs.
   - `scripts/review/benchmark_scaling.py` already pins threads.
2. **Stored stimuli in archives** (LIM-94). A generator revision that stores each stimulus array in the archive. Planned for M2.3 (R12). It cannot be applied to the frozen v3 generator.
3. **Shared reference utilities.** The independent references developed in workstreams C–E (`scripts/research/`) are candidates for `dsp_lab.reference` once M2.3 is authorised. They move there only by an integration commit that adds analytic tests and the import-independence check.

## 5. First parallel round (this session)

Workstreams C, D and E were started at the same time in separate worktrees, with identical rules:
- specification only;
- verification scripts with `OMP_NUM_THREADS=1`;
- no edits to shared files.

Their results, wall times and integration commits are recorded in §6 when they are merged.

## 6. Integration record

**Round 1.** The three workstreams started at 22:22 UTC on 2026-12-01, in worktrees created from `4d9e57a`. The server stopped once, about 10 minutes in. All three agents were resumed from their transcripts, and each re-checked its state.

| Workstream | Branch commit(s) | Active agent time | Deliverables | Integration check | Merge |
|---|---|---|---|---|---|
| C, M2.4 | `95d9404`, `6aed748` | 22.2 min | `docs/M2_4_IMPLEMENTATION_PLAN.md` (564 lines); 6 scripts; 26 "Verified here" claims; 3 pre-declared checks failed and kept on record (ZL-3, FD-4a, FD-5) | adds files only; every script re-run by the integration authority, numeric results identical (only commit and runtime fields differ) | `135a364` |
| D, M2.5 | `3f38e21` | 23.5 min | `docs/M2_5_IMPLEMENTATION_PLAN.md` (943 lines); 8 scripts; claims V1–V8 | the same; results identical | `4fe8c55` |
| E, M2.6 | `5d61716` | 28.9 min | `docs/M2_6_IMPLEMENTATION_PLAN.md` (725 lines); 5 scripts; 19 claims | the same; results identical (timestamps only) | `3b5dac7` |

**What the measurement shows.**
- Active agent time totalled 74.6 min. Branch commits landed at 22:54:58, 22:56:06 and 23:01:22, so the round was complete 39 min after launch. The last integration merge followed at 23:08:17, 46 min after launch.
- This does not prove that a single sequential session would have taken 74.6 min: agents and humans work at different rates, and the parallel round needed integration effort, as any parallel round would.
- No production speed-up is claimed.

**Integration findings.**
- The agent of workstream C first tried to commit with git hooks disabled (`-c core.hooksPath=/dev/null`). The permission system refused it, and the agent then committed normally with hooks enabled. Workstream rules now state explicitly that hooks must not be bypassed.
- Two web fetches by agents D and E waited for owner permission. E could not confirm two sources online: Brandt 2001's page numbers and the Kepler–Bessel primary source. Both are marked unconfirmed in its plan.
- Contract proposals are consolidated, not adopted, in `docs/MATHEMATICAL_CONTRACTS.md` ("Pending proposals", P1–P13). Their open ownership questions converge on one decision: where the shared kernel and series references live (P11).

**Round 2 (review document 16).** The three workstreams started at about 23:47 UTC on 2026-12-01, in worktrees created from `1cef54d` at 23:46:21. Each owned one module of the reference library (C13) and investigated its open round-1 findings. The integration authority worked on the gate, the comparator corrections, the transition report and M2.3 Stage A at the same time, in the main tree.

| Workstream | Branch commit(s) | Agent duration | Deliverables | Integration check | Merge |
|---|---|---|---|---|---|
| C, M2.4 | `100c5ac`, `8c76d7f` (00:19:07, 00:22:14) | 36.0 min | `reference/kernels.py`; 381 tests (28 mutants); round-1 checks ZL-3, FD-4a and FD-5 explained, originals kept; production boundary and AC-RS-1…14 proposed | adds files only (plan: insertions only); tests re-run, 381 passed; investigation script re-run, results identical except provenance | `43b9634` |
| D, M2.5 | `1aa5c1f`, `7c2fcbc`, `7e190a1` (00:22:50–00:23:55) | 37.2 min | `reference/nonlinear.py`; 102 tests (8 in-file and 10 source-level mutants); sweep k = 2 mechanism supported but **not formally established** (pre-set criterion C2 failed on a cell outside the mechanism; reported, not relaxed); production boundary A1–A10 proposed | the same; 102 passed; both scripts re-run: identical results and identical mutant pass/fail counts | `3a68a07` |
| E, M2.6 | `0b209a3` (00:18:47) | 32.1 min | `reference/series.py`; 57 tests (5 mutants); var/CRB of the Hann fit derived as the constant 2.3427919 (CRB-interval coverage 0.7996), Monte Carlo on new root 1309319215251134699; new finding: M1 default call on a harmonic signal gives valid but uninformative intervals (σ̂ inflated 7.3×) | the same; 57 passed; script re-run (87 s): identical results except wall times; closed form re-verified by quadrature | `a0895de` |

**What the measurement shows.**
- Agent durations totalled 105.3 min. These are the notification durations, which include report writing.
- The last branch commit landed at 00:23:55, 37 min after launch. The merges followed at 00:31:49 (45 min after launch), after the integration authority's own commits.
- Order of checks: M2.6 was verified adds-only before its merge. For M2.4 and M2.5, the adds-only check and the test and script re-runs were done immediately after the local merge commits and before anything was pushed. A failure would have meant reverting the local merge.
- Integration overhead was measured in elapsed time, not in effort:
  - adds-only verification and test re-runs: under 1 min;
  - research-script reproduction: about 2 min of compute (1 s, 16 s, 13 s, 87 s);
  - contract decisions on 23 questions: one commit.
- Contention: the 2-CPU machine was shared by the three agents, a comparator sweep and the full regression run, at load averages of about 1.3–1.9. The full suite took 7 min 2 s under that load, against about 6.5 min quiet.
- As in round 1, summed agent time is not a sequential baseline, and no production speed-up is claimed.

**Failed and repeated work (as reported by the agents and the integration authority).**
- **M2.4:** a sign bug in the discrete hold, caught by its SciPy cross-check before commit; a redesigned certificate; SciPy oscillatory quadrature replaced to avoid warnings; four test tolerances corrected; one weak mutant replaced.
- **M2.5:**
  - a quantiser level off by one, found by review;
  - four first-run test failures;
  - a mutant harness that first passed every mutant because `pythonpath = ["src"]` shadowed the mutant copy; fixed with `-c /dev/null`;
  - three runs of the sweep script.
- **M2.6:**
  - a Bessel stopping floor that ended the series after one term, found by a smoke test;
  - eleven first-run test failures: two module defects fixed, test bugs, resizing;
  - one superseded Monte Carlo run with a Jacobian transcription error, caught by its planned cross-check and kept on record.
- **Integration authority:**
  - one commit split and reordered before pushing, because the gate tests depended on comparator guards not yet committed;
  - two Stage A test expectations corrected: the plan's half-amplitude convention against C3 peak amplitude, and a collision-free p/q;
  - one convergence test rewritten after it was found to contain a tautological assertion;
  - the comparator sweep re-run three times as it found further cases;
  - a protected evidence file (`M2_1_MAINTENANCE_ADDENDUM.md`, in the proposed M2.2 baseline manifest) was modified in `6c8bd9e`. LAB-BL22-003 caught it on the committed head; the file was restored and the record moved.
  - A Stage A test compared a magnitude bound exactly. macOS ARM64 rounds |e^{0.3j}| differently, and CI run 46782532954 caught it. The test now compares within 4 ε.

**Integration findings.**
- No agent bypassed hooks or permissions, and no permission was refused in round 2.
- The agents raised 23 contract questions. They are decided, or marked **[open]**, in `docs/MATHEMATICAL_CONTRACTS.md` under "Round-2 decisions of the integration authority".
- Spent research seeds are recorded there.

**Round 3 (checkpoint 17).** The three workstreams started at 10:49 UTC on 2026-12-02, in worktrees created from
`c1638e8`. Each owned its reference module (C13) and the checkpoint-17 §5 items of its milestone. The integration
authority worked in the main tree at the same time on:
- the regenerated M2.2 baseline (r2);
- the M2.3 Stage B pre-registration, implementation and study;
- the report schema-3 proposal;
- local computing and the CI budget.

| Workstream | Branch head | Elapsed | Deliverables | Integration check | Merge |
|---|---|---|---|---|---|
| C, M2.4 | `6d2e6d0` | 40 min | conditioning study (12/12 claims); exact guards in `kernels.py`; `reference/multirate.py`; mock-converter validation (9 cases); `docs/M2_4_PREREGISTRATION.md` (AC-RS-1…14 draft) | adds plus `kernels.py` additions and one whitelist line; earlier results and the failed checks ZL-3, FD-4a, FD-5 unchanged; tests re-run; both scripts re-run on the merged head: values identical (runtimes and commit only) | `7f060d3` |
| D, M2.5 | `1959563` | 41 min | C2 cause **established** under rules committed before the run (`4a8a25a`); sweep limits L1–L6, with check V1b **failed** and kept; A1–A10 pre-registration draft; ADAA1 references; shared-record mapping | adds plus `nonlinear.py` additions and one whitelist line; round-2 C2 files unchanged; tests re-run; three scripts re-run: identical | `fbce7d0` |
| E, M2.6 | `f4f9294` | 36 min | `reference/estimators.py` (sandwich, d, ν, exact residual law, canonical ρ, Rice/delta intervals, CRB); dof study; window study; CI-limitation section | adds plus plan append; tests re-run; both scripts re-run: identical. `round3_dof.json` was produced on an uncommitted tree (`worktree_clean: false`, script hash recorded), and the clean re-run reproduced every value | `0ddbf39` |

**Integration overhead (elapsed).**
- Adds-only checks, merges and test re-runs: under 2 min (890 tests in 19 s).
- Research-script reproduction: 2 min 24 s of compute (85 s, 38 s, 1 s, 3 s, 5 s, 11 s, 1 s).
- Contract decisions on 25 questions (M2.4 Q1–Q8, M2.5 CQ-R3-1…9, M2.6 CQ-10…17): one commit (`MATHEMATICAL_CONTRACTS.md`, "Round-3 decisions").
- SB-3 integration test against the merged M2.6 reference: one commit.
- As in rounds 1 and 2, summed agent time is not a sequential baseline, and no production speed-up is claimed.

**Failed and repeated work (as reported).**
- **M2.4:**
  - 16 first-run test failures across three new files, all in the tests or fixtures;
  - exact Schur–Cohn was too slow, so Thiran's criterion became the default and the recursion a cross-check;
  - both scripts were run twice: first on uncommitted code, then clean;
  - one weak mutant was strengthened.
- **M2.5:**
  - the sweep-limits script ran twice; run 2 added a labelled post-hoc diagnostic;
  - the pre-registration numbers took four sizing runs;
  - one patch attempt was aborted before writing;
  - one first-run test failure;
  - a commit message was amended before anything was pushed.
- **M2.6:**
  - a singular-versus-not-converged classification defect was fixed;
  - a CRB test constant was off by 2;
  - an Imhof overflow was fixed;
  - the windows script ran three times after a grid-end slope defect;
  - three Monte Carlo cells were re-run post hoc and are labelled; one stayed low (z ≈ −2.6) and is attributed to chance, with re-running stopped.
- **Integration authority:**
  - the first Stage B resolution measure (per-coefficient correlation) understated dependence and depended on the frame origin; it was corrected by amendment 1 before any evaluation;
  - three first-run Stage B test defects;
  - the schema-3 test sweep (66 s) was cut to the baseline run's reports, with the full sweep kept as a recorded command;
  - PyYAML is not a pinned dependency, so the CI-policy test reads the workflow without it;
  - the SB-3 test first used the spent root 20261202 as a fixture seed and now uses a label root;
  - LAB-LINE-004 and LAB-LINE-005 keep [20261202, 4] and [20261202, 3] as fixed fixture generators, which is disclosed as not statistical evidence.
  - Two binding CI attempts failed before run 46881590286 passed:
    - a baseline test hashed CRLF checkout bytes on Windows (46874452029);
    - the production guard did not lower priority on the macOS runner (46874452029 and 46878161358). This was a real
      defect, fixed by setting niceness in the workload process.
  - The local regression could not expose either: one is Windows-only and one is macOS-only.

**Seeds.** Spent and reserved roots of round 3 are listed in `docs/MATHEMATICAL_CONTRACTS.md`, "Round-3 decisions":
- spent: M2.6 569177142998195345; M2.3 Stage B study 1716288729057577909;
- reserved: five M2.4 and twelve M2.5 pre-registration roots;
- M2.4 and M2.5 round 3 were deterministic.

**Integration findings.**
- No agent bypassed hooks or permissions, and no permission was refused in round 3.
- The agents raised 25 contract questions. They are decided, marked **[open]**, or marked **[owner]** in `docs/MATHEMATICAL_CONTRACTS.md`.

**Round 4 (checkpoint 18).** Four workstreams started at 13:03 UTC on 2026-12-02, in worktrees created from `25efbcf`.
M2.4–M2.6 each owned their reference module (C13) and their checkpoint-18 items. Workstream F2 wrote bounded plans for
M2.7–M2.10, at low priority. The integration authority worked on the following in the main tree at the same time:
- the M2.2 integrity verification and acceptance record;
- M2.3 Stage C;
- guard revision 2;
- the schema-3 controlled implementation.

| Workstream | Branch head | Elapsed | Deliverables | Integration check | Merge |
|---|---|---|---|---|---|
| C, M2.4 | `e145476` | 14 min | AC-RS-1…14 package: pre-registration revision 2, review index; interface specification; `per_line_check`; specified mock converters | adds plus `multirate.py` additions and markers appended to pre-registration lines; earlier results and failed checks unchanged; tests re-run; design script re-run: identical | `961d3be` |
| D, M2.5 | `97db43e` | 23 min | V1b-R1 **established** and K1 **refuted** under rules committed before the run (`5e490bb`); V1b stays FAILED; A1–A10 package revision 2 and index; interface specification | adds plus markers appended to pre-registration lines; tests re-run; three scripts re-run on clean worktrees: identical | `4714a25` |
| E, M2.6 | `2eed674` | 28 min | coloured-noise covariance and segment reference; exact [X, WX] projection; weighting rule; dof limits; low-SNR amplitude and phase intervals; detection with overlapping components | adds (`estimators.py` additions, plan append); tests re-run, including SB-3/SB-4; script re-run: identical | `4d58030` |
| F2, M2.7–M2.10 | `3c126c7` | 17 min | four bounded research plans, index, four verification scripts | adds only; four scripts re-run: identical | `2f378a4` |

**Integration overhead (elapsed).**
- Verification, merges and tests: about 3 minutes.
- Research-script reproduction: about 1 minute of compute, plus 37 s for M2.6. V1b-R1 refused to run on a worktree
  made dirty by the scripts run before it; it reproduced on its own clean worktree.
- Contract decisions: one commit, which also adopted C21.
- No production speed-up is claimed.

**Failed and repeated work (as reported).**
- **M2.4:**
  - one test-side assertion failure;
  - a fixture test corrected before it first passed;
  - the design script exercised in a scratch session before its committed run. Two definitions changed, and one
    design-claim tolerance was set after that session; it is disclosed in the report.
- **M2.5:**
  - package-script development runs: a ZeroDivisionError (a specification gap, recorded as R2-2(b)) and a NaN
    bisection bug;
  - one discarded run on a tree with an uncommitted documentation edit;
  - one aborted marker insertion;
  - one amended commit.
- **M2.6:**
  - Imhof too slow (a panel limit was added);
  - a quadrature kink fixed;
  - a placeholder constant corrected before commit;
  - integer-bin scans replaced by sub-bin scans;
  - five test bugs;
  - smoke runs before the single committed run, with no outcome selected by re-running.
- **F2:** development runs deleted before the committed runs; one cancellation defect fixed; three result files
  record `git_worktree_dirty: true` because of earlier scripts' untracked outputs.
- **Integration authority:**
  - **Stage C:**
    - three first-run test defects;
    - a fraction-string parsing defect in the colour test;
    - design amendment 1, made during implementation and before any statistics: the static-spur probe is
      supplementary, mutation 6 was replaced and mutation 3 is applied through a helper;
  - **Guard revision 2:** none;
  - **Schema 3 revision 2:** none;
  - **Binding CI:**
    - Run 46895070009 failed on Windows x64 only. A merged M2.5 test hashed raw checkout bytes (CRLF), the same class
      as in checkpoint 17, and the integration check missed it.
    - It was fixed with LF normalisation, and run 46900908593 passed on all three platforms.
    - `scripts/review/crlf_suite.sh` now reproduces Windows checkout bytes locally before a binding run.

**Integration findings.**
- No agent bypassed hooks or permissions, and no permission was refused.
- Round 4's questions are decided, or marked **[open]** or **[owner]**, in `docs/MATHEMATICAL_CONTRACTS.md`, "Round-4
  decisions", together with C21.
- Seeds:
  - spent: M2.6 6720007954351585845; F2 6578885290113052349 and 7532007681253041688;
  - reserved: M2.4 development root 7837581508907984706;
  - Stage C fixture roots (not evidence): 4946591704028248134 and 1058174003571135471.

**Round 5 (checkpoint 19): interrupted, partly completed.** Seven workstreams started on 2026-12-02 from `b4af6d9`.
All seven were stopped by a usage limit within minutes, before most had committed anything. The session resumed on
2026-12-08 under the owner's instruction to prioritise the existing M2 milestones and minimise consumption, so only
two were resumed, with a narrowed scope.

| Workstream | State | Merge |
|---|---|---|
| C, M2.4 (review of power, finite-dof detection, familywise control; coverage table; deterministic tests) | completed (`8ed9c2f`); claims pre-declared before the script; 9/9 verified; no seed | merged |
| D, M2.5 (A6/A8 mutation exposure; engineering recommendations; C21 and CQ-R4-2 review) | completed (`8fc1085`) without the extra deterministic tests; check R5-C21-a REFUTED and kept | merged |
| E, M2.6 (shared statistics catalogue, coloured-noise procedure, phase interval) | **not resumed**; nothing committed | — |
| F, M2.7–M2.10 round 2 | **not resumed**; nothing committed | — |
| G, production guard revision 3 | **not resumed**; nothing committed. Guard revision 2 stays; it is not deployed on any owner machine | — |
| B2, line-claim gate revision 2 | **not resumed**; nothing committed. Gate revision 1 stays in force | — |
| S, schema-3 activation patch | **not resumed**; one partial commit on its own branch, not merged. Schema 3 stays inactive | — |

Integration authority, in the main tree: M2.2 owner acceptance package and visibility report; **M2.3 Stage D**
(implemented and validated); product audio testing aids (discontinuity, retrigger, comparison).

**Lesson recorded:** seven concurrent agents exhausted the weekly allowance in one burst and lost most of their
uncommitted work. Later rounds use at most two or three agents, each told to commit early.

**Round 6 (2026-12-08, owner instruction after OWNER-024): completed.** Three agents from `bf8bf42`, each told to
commit after every step. None lost work.

| Workstream | Delivered | Merge |
|---|---|---|
| B2, M2.3 line-claim gate revision 2 | design before code (`cfbfd8e`); `evaluate(..., revision=2)` beside revision 1; 50 tests, 8 mutations; no new root | merged; **not in force** |
| E, M2.6 round 5 | shared statistics catalogue (32 functions); E5-P pre-registered and run once (P1–P4, C1–C3 PASS; it took 376 s against a two-minute limit); calibrated and conditional phase intervals; `local_probe_law`; procedure LP written, not validated | merged |
| P, product audio measurements | `scripts/product/audio_measure.py` (aliasing, distortion, resample); 18 tests, 6 mutations; nothing under `src/` changed | merged |

Integration authority, in the main tree: the 310 Twisted Tracker reference renders retained; `repeat_hit_steps` and
`recurring`; click-scan characterisation (LIM-106); Revision 3 addenda of the M2.4 and M2.5 pre-registrations.
Not resumed: guard revision 3, schema-3 activation, M2.7–M2.10 round 2.

**Round 7 (2026-12-08, OWNER-025): completed.** Three agents from `78f93b0`.

| Workstream | Delivered | Merge |
|---|---|---|
| C, M2.4 production increment 1 | plan note before code; `analysis/resampling.py`, `signals/resamplers.py`; 87 tests (1 skipped for cost), 13 mutations; seven defects exposed, two heritage fixtures pass without defect status | merged |
| D, M2.5 production increment 1 | plan note before code; `analysis/nonlinear_lines.py`, `analysis/static_curve.py`, fixtures; 37 tests, 17 mutations; IMD not started | merged |
| E, M2.6 round 6 | LP with E6-LP (PASS); shared Clopper–Pearson and SciPy-free distributions; estimated-scale phase interval with E6-T (**FAIL as registered**, on T4) | merged |

Events: one agent asked for web access, which nobody could approve; it was told to work offline and did. The session
server restarted once; the running agent resumed from its transcript and lost nothing (it had committed).
Integration authority, in the main tree: product test 02 (Beta 3 drum correction; cross-build tolerance).
Not advanced: M2.3 (gate revision 2 wiring waits for review; Stage E not started), guard revision 3, schema-3
activation, M2.7–M2.10.

**Round 8 (2026-12-08, OWNER-026): completed.** Three agents from `315c746`.

| Workstream | Delivered | Merge |
|---|---|---|
| B, M2.3 Stage E | design before code; nonlinear, quantiser, ADAA1, oversampled and image models; additive image role; LAB-NLA-001…008, N01 (lab 176/176); 48 tests, 10 mutations | merged |
| C, M2.4 production increment 2 | fractional delay, latency, round trips; four more defects, three more heritage fixtures; 60 tests, 12 mutations | merged |
| D, M2.5 production increment 2 | `analysis/imd.py`, `thd_plus_noise`; 49 tests, 20 mutations; A5(b) not started; one planned check not executed as written (spec conflict) | merged |

Integration authority, in the main tree: product test 03 (per-drum fade proposal; listening pack) and the
cross-platform request for the next scheduled product build.
Not advanced: M2.6 (its next steps are adoption decisions that wait for review), gate revision 2 wiring, guard
revision 3, schema-3 activation, M2.7–M2.10.

**Round 9 (2026-12-08/09, OWNER-027): completed.** Three agents from `df9acef`.

| Workstream | Delivered | Merge |
|---|---|---|
| B2 + E, gate revision 2 validation and M2.6 | E6-T2 PASS; E-G2 **FAIL on G1** (1 of 38), recorded; opt-in `gate_revision` in the entry point (default unchanged); review package; 36 tests, 9 mutations | merged |
| C, M2.4 integration | pre-registration Revision 4; LAB-RS (16 cases); binding harness; full-size rehearsal (542 s, never evidence); run instructions | merged |
| D, M2.5 integration | IMD fixture resolution; pre-registration Revision 4; additive threshold default; LAB-NL (6 cases); binding harness; rehearsals (A4 full, A3 reduced) | merged (one registration-line conflict resolved by keeping both lines) |

Integration authority: response to the product session's drum submission; root re-check before the M2.4 freeze; the
M2.4 binding run; completion evidence for milestone acceptance.

**Round 10 (2026-12-09, OWNER-028): completed.** Two agents from `a27cad3`; the integration authority on the product
investigation (the stated priority).

| Workstream | Delivered | Merge |
|---|---|---|
| D, M2.5 A3 bias | cause found analytically and confirmed by E-A3B; Revision 5 proposed, not applied; no code or threshold changed | merged |
| B2, gate revision 2.1 and AC-RS-7 | correction note before code; revision 2.1 opt-in; E-G3 PASS as registered (with stated limits); AC-RS-7 review brief; full suite run by the workstream (2935 passed) | merged |

Integration authority: product test 04 (three owner-reported Beta 3 problems); Windows CI timeout 40 → 60 minutes.

**Round 11 (2026-12-09, OWNER-029): completed.** Three agents from `d7b8737`; the integration authority on product
test 05 (the stated priority).

| Workstream | Delivered | Merge |
|---|---|---|
| B3, gate scope | scope review; opt-in labels; E-G4 PASS with limits; full suite 2994 passed | merged |
| C4, M2.4 trusted gate | design note before code; opt-in module; Revision 5 draft; E-T1 PASS (exploratory); full suite 2957 passed | merged (one conflict in the spent-root list, resolved keeping both) |
| D5, M2.5 Revision 5 | derivations; R5-2 pre-registered; E-A3R5 validated; measured A3 run time | merged |

Integration authority: product test 05 (outgoing voice release; 8CH GRIT against OctaMED descriptions).



**Round 12 (2026-12-09, OWNER-030): partly completed.** Three agents from `bcb76c9`; all three stopped early on a
usage limit (resets 2026-12-13). The integration authority on product test 06 (the stated priority).

| Workstream | Committed and merged | Not done |
|---|---|---|
| R1, review packages | M2.2 acceptance package; M2.3 census (1 of 198 lab cases) | M2.3 review package; M2.6 acceptance package |
| C5, M2.4 gate power | power analysis; answers to the five review questions | E-T2 (draft only, uncommitted, not run) |
| D6, M2.5 parallel | design note; opt-in parallel-safe unit mode with tests | measured timing; final review package |

**Round 13 (2026-12-09/10, round 13 instructions in TASK.md): completed as listed.**
- Two agents from `7807874`, continuing the workstreams stopped in round 12 on another available model, each in its own
  worktree.
- The integration authority did the PB-008, OctaMED and PF-007 work itself.
- Nothing completed in round 12 was restarted or discarded.

| Workstream | Committed and merged | Not done |
|---|---|---|
| A, M2.3 + M2.4 | M2.3 claim-scope review package and census (`docs/M2_3_CLAIM_SCOPE_REVIEW_PACKAGE.md`); E-T2 pre-registration, committed before any script (`docs/M2_4_TRUSTED_GATE_TAIL_CALIBRATION_E_T2.md`); V-T2 check of its arithmetic; L0 free law check on the E-T1 record; 12 tests | E-T2 itself (awaits review and the owner's permission) |
| B, M2.5 + M2.6 | Unit-mode hang on a dead worker fixed (exit 3, checksummed checkpoints, resume; M25-PAR-R13-01..05); parallel evidence 9 of 9 PASS; 16 of 16 hand mutations caught; indicative timing and memory; Revision 5 review package; M2.6 acceptance package (A1-A5 PASS) | Cross-platform record hashes and round-13 tests on macOS/Windows (need a binding run, not launched); scaling above 2 workers (no machine) |
| Integration | PB-008 product test 07; end-of-sample guard; active-tail candidate diff; 808/909 comparison; OctaMED model and research; PF-007 review; TEST_INVENTORY; this record | - |

Roots:
- **Spent this round, never to be reused as fresh evidence:**
  - V-T2 7656414841855043823 (M2.4, verification of the E-T2 design arithmetic);
  - M2.5 parallel-evidence throwaway root 2180349323665432664.
- **Reserved for E-T2:**
  - 583969405450107196 and 1733417345344713010 (stages 1 and 2);
  - 1511315349492644234 (test label).
- No earlier reserved root or seed was used.
- The PB-008 study scripts use fixed seeds (13, 1, 2) for cut positions and test fixtures only. These are not statistical
  evidence.
