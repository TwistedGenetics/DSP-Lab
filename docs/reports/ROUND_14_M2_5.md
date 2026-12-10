# Round 14: M2.5 parallel scientific execution (TASK.md section 13), 2026-12-10

Workstream summary for the integrator. Branch `r14/m2-5` from `development/m2-advanced` @ `091e8b6`; not pushed.
**Claude implements; ChatGPT reviews independently; the owner retains final approval.** No binding run, no freeze,
no reserved root or seed, no CI, no production DSP, default, baseline or acceptance-criterion change, no change to
the scientific method or statistical settings, no other repository. Compute: this shared 2-CPU cloud container
only, at `nice -n 10`, at most 2 worker processes, targeted tests only: a few CPU-minutes, estimated from the
test wall times (not measured; about 140 s of them were the idle hang). Music
Production Protection: the owner's Mac was not touched; nothing ran outside the container.

## Commits

| Commit | Subject |
|---|---|
| `44181b7` | M2.5: family-level `--jobs` no longer hangs when a worker dies (exit 3, no record); M25-PAR-R14-01..03 |
| `a0b90c1` | M2.5 review evidence: M25-REV-R14-01 (D1, D2) and -02 (D6, D7) |
| `61ab68e` | M2.5 docs: hang root cause and fix (`M2_5_PARALLEL_EXECUTION.md` §11); `M2_5_REVIEW_EVIDENCE_R14.md`; package notes the fix |
| (this file) | Round 14 M2.5 summary |

## 1. The family-level `--jobs` hang: measured defect, fixed

- **Reproduced.** Library only: `Pool(2).map` with one worker ending in `os._exit` was still waiting at 20 s;
  `ProcessPoolExecutor` raised `BrokenProcessPool` in 0.04 s. Through the harness's own command line (A4, n = 2,
  `--jobs 2`, the worker of family 9 dies; 1.5 s of work): **still waiting at 120 s**, all processes idle, no record.
- **Root cause.** CPython's `multiprocessing.Pool` treats an exited worker as one that reached its task limit and
  starts a replacement, but never re-queues or fails the task the worker held, so `map` waits forever. DSP-Lab's
  defect: the default path used `Pool.map` with no liveness check (unit mode left `Pool` in round 13).
- **Fix.** `_family_pool_results` uses `ProcessPoolExecutor.map` (family order, so the record is unchanged). A dead
  worker gives exit code 3 and `ABORTED (no record written)`. A raising family behaves as before and as with
  `--jobs 1`. The serial default is not touched.
- **Tests** (`tests/analytic/test_m2_5_family_jobs.py`, 120 s limit, process group killed on timeout):

| ID | Before (`091e8b6`) | After (`44181b7`) |
|---|---|---|
| M25-PAR-R14-01 dead worker → exit 3, no record | **FAIL** (still waiting at 120 s) | PASS (1.6 s) |
| M25-PAR-R14-02 raising family → exit 1, no record (J = 2 and 1) | PASS | PASS |
| M25-PAR-R14-03[fork], [spawn] J = 2 record = J = 1 record | PASS | PASS |

  Existing harness, parallel and recovery tests: 28 passed. Revision 5 tests: 7 passed. M25-REV-R14-01/02: 2 passed.

## 2. Review evidence (`docs/M2_5_REVIEW_EVIDENCE_R14.md`)

| Item | Status |
|---|---|
| Revision 5 methodology, R5-2 (D1) | Evidenced (E-A3R5 70/70; tests); Gaussian white noise only |
| Dispersion rules (D2) | Descriptive enforced: **new** M25-REV-R14-01; settle before `--freeze` |
| Independent capture pairing (D3) | Evidenced (hand values; B never enters; AG-1/AG-2) |
| Clip sentence (D4) | Text decision; derivation ready |
| A3/A4 before A8 (D5) | Mechanism evidenced; owner's decision |
| Unit-mode execution (D6) | Evidenced on one machine; **new** resume under another J |
| Checkpoint integrity (D7) | Evidenced; **new** another block size refused, another root never read |
| Deterministic aggregation | Evidenced; **new** family-level J = 2 tested (fork, spawn) |
| Failure recovery | Evidenced on Linux; **new** default-path abort |

## 3. Decisions requested

- **Reviewer:** D1 to D7, now with the round-14 evidence. Also: a raising family on the default path exits 1 (as
  before); should it be exit 3 like unit mode? Not changed without a decision.
- **Owner:** D5, D8 (machine and time for the 11.6 h run; scaling can be measured there).
- **Integrator:** the entries proposed below.

## 4. Not done, and why

- Cross-platform record hashes; round-13/14 tests on macOS and Windows: need a binding CI run (not authorised).
- Scaling: above 2 workers not measurable here. 1 vs 2 not repeated: round 13's comparison on this machine was
  inconclusive; at 00:58 UTC the load was 2.41 on 2 CPUs and another session was measuring CPU timing.
- The 11.6 h run: not launched (instruction). The mutation script was not rerun (the new tests are outside its
  test list; the new tests were mutation-checked by hand instead).

## 5. Proposed entries (not applied)

- **LIMITATIONS_REGISTER**, round-14 entry: "M2.5: the family-level `--jobs` dead-worker hang is corrected
  (`44181b7`); the default path has no checkpoint (a restart redraws); M25-PAR-R14 and M25-REV-R14 tests have
  run on Linux only; worker scaling above 2 unmeasured; cross-platform record hashes need a binding CI run."
- **TEST_INVENTORY:** `test_m2_5_family_jobs.py` (4 tests, M25-PAR-R14-01..03) with driver
  `m2_5_family_jobs_driver.py`; `test_m2_5_review_r14.py` (2 tests, M25-REV-R14-01..02).
- **CHANGELOG:** the fix and the six tests. **STATUS:** move "family-level `--jobs` hang" from Outstanding to
  "Implemented, awaiting review".
- **CI:** none triggered here. The code commits will trigger one routine Linux run when the integrator pushes;
  estimated gross usage at list rates about 0.11 to 0.14 USD per routine run (round-13 figure); actual billed
  expenditure is not known (LIM-103).
