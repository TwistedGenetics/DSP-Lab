# Twisted Tracker handover from DSP-Lab: changes since round 14 (round 15, TASK.md section 15)

For the Twisted Tracker session, via the owner, for checkpoint 6 and Beta 3.1 Test Build 2. **Incremental:** read with
`TWISTED_TRACKER_HANDOVER_R14.md`, which still holds. DSP-Lab has not changed the product repository. **Nothing here is
approved.** The production application keeps every experimental DSP path disabled; no default and no heritage
baseline changes. No separate native build is needed for DSP-Lab: everything below rides on the next scheduled build.

## 1. Take one diff: `scripts/product/twisted_tracker/round15_candidate.diff`

Made against `b3.1/checkpoint-6` code `c4ec656` (applies cleanly; `-Wall -Wextra` clean). It **keeps** checkpoint 6's own
changes and adds only:

| Change | Default | Product test 09 |
|---|---|---|
| 32 quick take-over slots + `kQuickFull` (no shift by 32) | study-only, as checkpoint 6's tails | s2-s3 |
| `tailStats()` / `resetTailStats()`: stolen, cut, shortened, guards, STOP releases, peak quick slots, peak tails; relaxed atomics, published once a block | always readable; all zero unless a study runs | s2 |
| `setEndGuardStudyOptions(regionEnds, shortRule)` | region ends **off**; quarter cap (checkpoint 6's rule) | s7 |
| `setStopReleaseStudy(ms, heritageToo)` | 0 = off (today's hard cut) | s4 |
| `setSong` drops every tail | changes nothing without tails | s1 (defect) |
| `prv::refineSliceOnsets` | not called by the app | s5 |

Bit-identical with every study off (36 renders + the 310-render guard set).

## 2. What changed in DSP-Lab's view since round 14

- **`skipUnsounded`: supported** (independently verified: bursts render bit-identically to the study switched off).
  Keep it in the candidate. Simultaneous keys then never cut.
- **`stopAtOnset`: keep study-only.** On real slice points it only trims the worst case.
- **Pre-roll: not proposed.** It cannot remove a ghost that sits inside a slice, and needs lookahead.
- **Late slice points: fix the slicer, not the player.** `refineSliceOnsets` for new automatic slicing only; never move
  saved points. A/B listening pair in DSP-Lab `results/product/twisted_tracker/2026-12-10_pb008_round15/listening/`.
- **Defect in checkpoint 6's tail study:** a project loaded while tails sound plays the new song's data (up to +8 dB with
  400 ms tails). Fix: `setSong` drops tails (in the diff). Worth a regression test in the product's own study tool.
- **Checkpoint 6's guard guards slice/selection region ends always.** The diff adds the switch, off by default (round
  14: 117 of 159 seamless joints dipped when on).
- **STOP:** candidate built. Release first, then `resetSwitches` (the other order starts the tail from silence in stepped
  models). Running creative fades also finish within the release. Delayed notes never start. Heritage is unchanged when
  off.
- **Browser:** with a 1 ms take-over (2 slots) the improved design cuts nothing at any switching rate. 5 ms is then as
  robust as 3 ms. The take-over must move the buffer's **ownership** with the fade, so it is allowed on the audio thread.
  The retire list needs 5 entries. Production browser protection stays off.
- **PF-007:** one reconciled specification, `docs/product/PF_007_RECONCILED_SPEC_R15.md`, written to replace sections 8
  and 9 of the product's spec. New finding: today's loaders (`SongFile.cpp` lines 803, 1344, 1409) set a command ≥ 42 to
  0, and two keep its parameter. A re-coded legacy `~EFx` (code 42) read by an unraised loader would play as an
  **arpeggio**. Every loader path must change together, with tests.
- **OctaMED (PF-023):** evidence status and a validation plan, `docs/OCTAMED_PF023_R15.md`. PAL is the provisional clock;
  volume A and B are both kept; neither is a default. Not proposed for integration.

## 3. In Test Build 2 (test-only, switched by study tools only)

1. The diff above, with checkpoint 6's studies.
2. Diagnostics (product UI; the engine part is in the diff): an "Experimental DSP" block shown only when a study is on.
   It holds `tailStats()` (stolen / cut / peak quick slots of 32 / peak tails / STOP releases / guards armed), the
   audition fades and fades cut, the driver's dropouts and the worst block time against its duration.
3. The owner's approved GUI corrections (PG-016 to PG-019) are the product session's own; nothing here touches them.

## 4. Native measurements at that build (no separate build)

Product test 09 s6's matrix: 44.1 / 48 / 96 / 192 kHz; blocks 32, 256 and 512; 16 tracks + 4 keys; loads idle,
anticlick, long (400 ms fades), burst, flood, spread, stop. Record the worst block, p99, mean, missed deadlines (with the
driver's own count) and the `tailStats()` counters, on macOS ARM64 and Windows x64. Then repeat round 14's end-guard table
and the 1e-5 tolerance check. **At 192 kHz under saturation the shared Linux machine misses deadlines**; native figures
decide whether a bounded alternative (product test 09 s6) is needed. The pool is not enlarged.

## 5. Unchanged from round 14

Release lengths 0.5 / 2 / 3 ms (2 primary, 3 alternative; listening decides). Guard G 1 or 2 ms; the `edge` thresholds
provisional and not binding. No adaptive or pitch-dependent algorithm. 8CH GRIT, A500, A1200, A4000 unchanged.
