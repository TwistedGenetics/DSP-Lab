# Twisted Tracker handover from DSP-Lab: changes since R15 (round 16, part 1: TASK.md s2-s4)

Incremental to `TWISTED_TRACKER_HANDOVER_R15.md`. Only what changed is listed here; everything else in R15 stands.
Parts for s5-s12 follow at the round 16 checkpoint. DSP-Lab does not write to the product repository.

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

## 5. PB-008 song replacement: tests for the product's own suite (TASK.md s4; test-only)

`setSong` dropping tails comes with the diff (unchanged since R15). DSP-Lab's evidence is in product test 10, section 1.
Suggested product tests, each with the tail study on (400 ms, and 2 ms with `skipUnsounded`) unless stated:

| ID | Stimulus | Pass |
|---|---|---|
| PB008-SR-01 | A note retriggered (so a tail sounds), then `replaceSong` 1 ms later with: another sample; an empty project; the used instruments missing; samples shorter than the tail's position; more instruments | Output exactly 0.0 from the load until the new song plays |
| PB008-SR-02 | Three `replaceSong` calls within 64 samples; and STOP (with the STOP study) 1 ms before `replaceSong` | Exactly 0.0 after the first load |
| PB008-SR-03 | The new song played 10 ms after the load, against the same load made with the old song stopped long before | Bit-identical from the load on |
| PB008-SR-04 | Every scenario above with every study off | Bit-identical to the build without the diff |
| PB008-SR-05 | The same as SR-01 via `exchangeSong` (whole-song undo) | As SR-01 |

SR-05 is not covered by DSP-Lab's driver. It needs the processor; by code reading it takes the same `setSong` path.
One open item is for the reviewer (C14): an instrument replaced in place, without `setSong`, leaves its tails reading
the new data, as its voices already do. No product change is requested.

## 6. Part 2 (TASK.md round 16 s5 and the round 16 engineering direction s3): what changed since part 1

**Checkpoint 7 now holds the candidate (verified).** `f741f1f` put `round15_candidate.diff` into checkpoint 7,
byte-identical to DSP-Lab's diff on `7657b14`. Section 1's "still applies cleanly" is therefore superseded: there is
nothing left to apply. Test Build 3 carries the candidate as the product's own code. Label Test Build 3's results by
its source commit (`f80ab40` or later), not as "checkpoint 6".

**For the product's own suite (test-only; product test 10 s3).** Four properties of the release, each checkable with
the product's study tool:
- (a) **Incoming note.** With the release on, the change against the study off does not depend on the incoming note
  (< 10⁻⁶, CLEAN, below the limiter).
- (b) **Window.** That change is 0.0 outside [event − 2, event + L + 64 samples].
- (c) **Live and offline.** Bit-identical at 1, 64, 512 and 4096-sample blocks and at varying block sizes.
- (d) **Audio thread.** No allocation or lock inside `render` with every study on.

**Requests (information; product decisions).**
1. `static_assert (std::atomic<int>::is_always_lock_free)` beside `tailStats()`.
2. If Test Build 3's Diagnostics sets any study, set it under the engine lock: the setters write plain fields.
3. Pre-existing, found while reviewing C14: `placeInstrument` (LOAD INSTRUMENT) frees the old instrument's sample data
   inside the SpinLock. It move-assigns where the other paths swap. This is PR-AUD-001's area.

**C14 (reviewer decision pending).** For Test Build 3's anti-click lengths, DSP-Lab proposes no change: today a tail
of a replaced instrument reads the new data for at most 3 ms. `dropTailsOf` exists as a measured DSP-Lab candidate
(`c14_droptailsof_candidate.diff`, against `f80ab40`). It is **not** proposed for Test Build 3. Long fades (PF-007)
need a decision first.

**C15 (information).** With 16 full-level tracks retriggered at once, the release's extra energy deepens the output
stage's safety limiter (incoming notes −0.5 to −0.9 dB for up to about 150 ms). No change is proposed. Listen for it
in A1.

**Native matrix.** Section 3 is unchanged. Add the four properties above to the run if the study tool can, at no
extra build.
