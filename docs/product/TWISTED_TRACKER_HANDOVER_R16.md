# Twisted Tracker handover from DSP-Lab: changes since R15 (round 16, part 1: TASK.md s2-s3)

Incremental to `TWISTED_TRACKER_HANDOVER_R15.md`. Only what changed is listed here; everything else in R15 stands.
Parts for s4-s12 follow at the round 16 checkpoint. DSP-Lab does not write to the product repository.

## 1. Corrected timeline

- Test Build 2 shipped: `1.01.0-beta.3.1-test.2`, source `b341dba`, run 48530277931. Its engine is checkpoint 6's
  (verified), with **24 take-over slots and none of round 15's changes**. Do not rebuild it.
- R15 section 3 ("In Test Build 2") now reads **"In Test Build 3"**, the next scheduled build. Nothing else in that
  section changes.
- `scripts/product/twisted_tracker/round15_candidate.diff` still applies cleanly to `b3.1/checkpoint-7` (`7657b14`).
  Verified with `git apply --check` on Player.cpp/.h and Slicer.cpp/.h, none of which changed since checkpoint 6.
  It stays test-only, and it does not touch the AUDIO dropdown work.

## 2. What Test Build 2's native output settled

See `docs/reports/TB2_NATIVE_VALIDATION_R16.md`.
- **Settled natively, 24 slots:**
  - Determinism, block-size invariance, study-off identity and macOS = Windows output.
  - Take-over removes the sequencer and key steps.
  - `skipUnsounded` removes one-sample-burst cuts.
  - Heritage is untouched with the guard off, and loops are not armed.
  - The 48 kHz medians leave headroom.
- **Not settled:**
  - Anything about 32 slots, `setSong`, STOP, `tailStats()`, the < 4 G rule or the improved browser design.
  - Any rate other than 48 kHz, p99, missed deadlines and driver dropouts.

## 3. For Test Build 3's native run (replaces R15 section 4's list; no separate build)

1. **Label every table with the build's slot count and candidate round.** The study header already prints "round 13
   candidate, 24 slots"; Test Build 3 should print 32 and round 15.
2. **Rates and blocks:** 44.1, 48, 96 and 192 kHz; blocks 32, 128, 256 and 512.
3. **Per row:** mean, p99, worst, missed deadlines (any block over its real time), maximum busy tails, maximum
   concurrent voices, and the `tailStats()` counters.
4. **The same loads as Test Build 2's section E**, so that 24 and 32 slots compare row for row:
   - study off;
   - idle;
   - hard cuts;
   - 400 ms tails;
   - flood.

   Add 2 ms and 3 ms ordinary release rows, and a STOP row.
5. **NEW-026 pacing on macOS:** the paced loop achieved 18–19 ms per 2.67 ms block, so its paced figures are not
   valid. A pacing method that holds the period, or a recorded achieved period with the row marked invalid, is enough.
6. **End guard:** repeat the existing table with `shortRule` 0 (quarter cap) and 1 (< 4 G), and include round 14's
   end-guard table and the 1e-5 tolerance check.
7. **Audition:** the existing table, plus counts of retire-list fills and fallbacks if the improved design is in the
   build.

If 192 kHz shows missed deadlines under saturation on a real machine, R15's bounded alternatives apply (product test
09 s6). The pool is not enlarged.

## 4. Notes for the product session (information only)

- **PB-008:** Test Build 2's study path carries round 15's song-replacement defect (no `setSong` tail drop). It is
  study-only: the app's processor and editor call no study setter. Test Build 3 takes the fix with the diff.
- **Lock holds:** the measured RENDER WAV/BOUNCE/RESAMPLE copy inside the lock (audio waits up to 17.6 ms) is a real
  audio-thread wait. DSP-Lab supports the product's measured proposal (copy outside, 0.000 ms). The fix is the product's.
