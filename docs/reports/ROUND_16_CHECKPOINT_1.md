# Round 16 engineering checkpoint 1 (TASK.md s7) — 2026-12-10

For independent engineering review (ChatGPT), then the owner. **Nothing is approved, promoted, merged, tagged or
integrated by DSP-Lab.** No production DSP, heritage baseline, acceptance criterion or default changed. The product
repository was read only, and its development session was not interrupted.

Evidence links are pinned to commit `f2d5fea2817ee00efa20656b9731f55bb17cde19` (`P` below):
`https://github.com/TwistedGenetics/DSP-Lab/blob/f2d5fea2817ee00efa20656b9731f55bb17cde19/<path>`.

## 1. Commits

| | Commit |
|---|---|
| DSP-Lab, development | `development/m2-advanced`. Evidence at `P` (`f2d5fea`); last code commit `9034205` (CI below); this report follows `P` |
| Product, read only | Paula-s-Revenge `b3.1/checkpoint-7` = `f80ab40`. `f741f1f` holds the round 15 candidate, byte-identical to DSP-Lab's diff on `7657b14` |
| Test Build 2 (shipped) | `b341dba`, checkpoint 6 engine, 24 slots. Not to be rebuilt |

## 2. Milestone status

| Milestone | Status | Waiting on |
|---|---|---|
| M1 | Merged to `main` (v0.2.0) | — |
| M2.1 | Accepted baseline | — |
| M2.2 | Revision 2 prepared for final acceptance, unchanged | Reviewer C13 → owner P4 |
| M2.3 | Decision package D1-D7, CS-1..CS-8; revision 1 is the default | Reviewer C8 |
| M2.4 | E-T2 final comparison; the preregistration candidate follows the design choice; E-T2 not run | Reviewer C9 → owner P5 |
| M2.5 | D1-D7 evidence; exit-code audit; cross-platform comparison prepared, not run; scaling above 2 workers prepared, **not run (no authorisation)** | Reviewer C10 → owner P5 |
| M2.6 | Acceptance decision table; ν ≥ 50 provisional | Reviewer C11 → owner P4 |
| M2.7-M2.10 | Research and specification only; 7 of 13 citations confirmed | C12; owner P7; M2.2-M2.6 |
| PB-008 (Twisted Tracker) | Round 15 candidate in checkpoint 7 test-only; release preservation verified (CLEAN, below the limiter); C14 measured; C15 found | Listening L1-L4; reviewer C1-C4, C14-C16; Test Build 3 native run |

**M2.5 scaling (TASK.md s2, prepared only).** `scripts/m2_5/parallel_evidence.py` measures 1 and 2 workers. The run
for D8 needs:
- an otherwise idle machine with more cores, run by hand, no self-hosted runner (owner P5);
- one change to the script: a worker-count list, for example 1, 2, 4 and 8. This is not made yet: it waits for P5 so
  that no unused code is added.

The measures stay those of the script: record-hash identity at every worker count, wall time, peak memory and load.
No local computing has been started.

## 3. Regression and laboratory validation

| Check | Result | Where |
|---|---|---|
| Routine CI on `9034205` (run 48613173650, Linux x64) | **success**: 3161 passed, 33 skipped, 1 xfailed (the strict F-M2.2-C1 XFAIL); validate-lab **198/198 PASS**; config-verify, lock-check and license-inventory exit 0 | `https://github.com/TwistedGenetics/DSP-Lab/actions/runs/48613173650` |
| Round 16 engine tests LAB-PB008-R16-01..13 (driver builds; skipped in CI) | Locally all pass: R16-01..05, 12 cases (s4); R16-06..13, 17 cases including the ASan/UBSan test | product test 10 s1, s6 |
| Round 13-15 PB-008 tool tests against the checkpoint 7 builds | 25 passed | product test 10 s6 builds |
| Earlier record | Round 15: 3160 passed, validate-lab 198/198 (`results/checkpoint22/full_regression_0683253.txt`) | — |

## 4. Cross-platform consistency

- **Not re-run this round:** cross-platform consistency (the routine run is Linux only, by the CI budget).
- **Last cross-platform evidence:** CI 48420391273 (Linux, macOS arm64, Windows x64) for M2.5 D6 and M2.6. Rounds
  13-16 tests have run on Linux only.
- **Next:** the M2.5 cross-platform record comparison is prepared for the next justified binding run (owner P5).

## 5. Native hardware validation

- **Test Build 2:** `docs/reports/TB2_NATIVE_VALIDATION_R16.md`. Hosted runners only, 48 kHz, 24 slots (LIM-118).
- **Test Build 3:** carries the candidate as checkpoint 7's own code. Its native matrix is in handover R16 s3, and the
  four s5 properties are added in s6. No separate build is requested.

## 6. This checkpoint's work

| TASK.md | Delivered |
|---|---|
| s1 | `docs/governance/C1_C15_REVIEW_EVIDENCE_R16.md`: C1-C15 with evidence, pinned sources, regressions, limitations, proposed acceptance criteria and blocking |
| s3 | Product test 10 s2-s7. Release preservation for 0.5, 2 and 3 ms (ROUND_16.md s5). Round 15 candidate source review (deliverable 2). C14: `dropTailsOf` candidate, sanitizer pass. STOP, retrigger and note-off validated |
| s4 | `docs/product/TWISTED_TRACKER_ENGINE_PROFILES_R16.md` (C16, P8) |
| s6 | `docs/governance/DECISION_SHEET_R16.md` (four groups, merged questions) |
| s7 | This report; LIM-118, LIM-119; changelog |
| ROUND_16.md s2-s4 | Earlier this round: TB2 native analysis, handover R16, PB-008 song replacement |

## 7. Outstanding defects and risks

1. **C15 (new; verified).** At the product's safety limiter, the release deepens the gain reduction for notes after a
   mass retrigger (−0.5 to −0.9 dB, up to about 150 ms of recovery). No change is proposed.
2. **A500 8-bit + 8CH GRIT (verified).** A tail summed before GRIT changes the incoming note's quantisation. Heritage;
   off by default.
3. **C14 (verified).** A tail of an instrument replaced in place reads the new data (≤ 3 ms for anti-click lengths, up
   to 400 ms for long fades). `dropTailsOf` cuts instead. Neither removes the replacement's own discontinuity.
4. **Pre-existing, product (verified by reading).** `placeInstrument` frees old sample data inside the SpinLock.
5. **Standing:** tail saturation can still cut (keys one sample apart); no native 32-slot or 192 kHz figure; nothing
   heard (LIM-117, LIM-118, LIM-119).

## 8. Remaining approvals

From `DECISION_SHEET_R16.md`:
- **Owner listening:** L1-L5, in one session.
- **Owner product and authorisation:** P1 (Test Build 3 contents), P2 (PF-007 format), P3 (material), P4 (M2.2, M2.6
  acceptances after the reviewer), P5 (E-T2 run, M2.5 D5 and D8 machine), P6 (UADE), P7 (M2.7-M2.10 inputs), P8
  (engine profiles).
- **Reviewer:** C1-C16.

## 9. Computing resources

- **GitHub Actions, estimated gross usage** at list rates, before included minutes (`docs/governance/CI_BUDGET.md`):
  - run 48613173650: one Linux job of 18 min 23 s, so 19 job-minutes × $0.006 ≈ **$0.11**;
  - the m2-statistics run was skipped (no minutes);
  - every other push this round was [skip ci] or docs-only.
- **Actual billed expenditure:** not visible from this session (no billing endpoint); it can differ because of the
  plan's included minutes.
- **Local machines:** none used; nothing installed on the owner's Mac or PC.
- **Session machine** (shared 2-CPU Linux):
  - four driver builds (one with ASan/UBSan);
  - 6,992 preservation renders a run (production references included), run twice with byte-identical results;
  - 784 C14 renders a run, run twice with identical results, plus 576 under the sanitizer.

## 10. Proposed next priorities

1. **Reviewer decisions** C1-C4, C14-C16, so that Test Build 3's test-only content is settled (owner P1 after them).
2. **Remaining ROUND_16.md items:**
   - s6 active-tail performance (indicative here; native at Test Build 3);
   - s7 `refineSliceOnsets` false-association check;
   - s8 pre-roll close-out;
   - s9 short-percussion guard comparison;
   - s10 STOP effects tail;
   - s11 browser ownership and saturation;
   - s12 PF-007 code-42 every load/save path;
   - s13 UADE build plan.
3. **M2 closure after the reviewer's C8-C13:** CS-1..CS-8 on the opt-in revision; the E-T2 preregistration in the
   chosen design; exit code 4.
4. **Owner listening session (L1-L5)**, which unblocks the release length, guard and browser choices.
