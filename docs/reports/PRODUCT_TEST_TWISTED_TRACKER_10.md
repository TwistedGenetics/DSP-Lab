# Product test 10: Twisted Tracker PB-008, round 16 (TASK.md s4 onward)

The product source was read only at `b3.1/checkpoint-7` (`7657b14`), whose engine equals checkpoint 6 and Test Build
2. The candidate is `round15_candidate.diff` applied to a scratch copy. No product build was requested. Nothing here is
approved, nothing is a default, and heritage behaviour is unchanged.

## 1. Song replacement with active release tails (s4)

**How a tail refers to its sample (verified, code reading).**
- A tail is a `Voice` copied into the tail pool. `Voice` has no pointer, reference or container field. It holds the
  instrument's index and a position.
- Every sample read goes through `song->instruments[index].data`, limited by that data's current size
  (`Player::renderVoice`).
- `std::array<Instrument, kMaxInstruments>` is fixed, so no index can leave it.

**Consequence (verified, code reading).** Checkpoint 6's defect plays the **new** song's data, inside that data's
bounds. It is wrong audio, not a read of freed memory.
- Both whole-song paths, `replaceSong` and `exchangeSong` (the latter used by whole-song undo), call `setSong` inside
  the SpinLock.
- The old song is freed by the caller after the lock is released.
- The candidate's `dropTails()` runs inside `setSong`, on the message thread under the lock. It clears two bit masks
  and resets fixed-size `Blep` arrays: no allocation and no destruction on any thread.

**Measurements (verified, product engine; `pb008_r16_song_replacement.py` →
`results/product/twisted_tracker/2026-12-10_pb008_round16/song_replacement.json`).**

In every case, a 55 Hz sample is retriggered on line 1, which makes a tail, and the project is loaded 1 ms later.
Figures are the peak output after the load, with the studies off, 400 ms tails, 2 ms tails with `skipUnsounded`, and
400 ms tails with the 3 ms STOP release (candidate only).

| New project at the load | Studies off (both builds) | Checkpoint 6, 400 ms / 2 ms | Candidate, every study |
|---|---|---|---|
| The other sample in every used instrument | 0 | 0.251 / 0.108 | **0.0** |
| An empty project | 0 | 0.208 / 0.109 | **0.0** |
| The used instruments missing | 0 | 0.208 / 0.109 | **0.0** |
| Every sample 64 frames, shorter than the tail's position | 0 | 0.206 / 0.108 | **0.0** |
| 16 instruments with data | 0 | 0.251 / 0.108 | **0.0** |
| Three loads within 64 samples | 0 | 0.207 / 0.108 | **0.0** |
| STOP 1 ms before the load | 0 | 0.251 / 0.108 | **0.0** (the STOP release is dropped at the load) |

**No stale state (verified).** In a second test, the new song is played 10 ms after the load. The candidate's output
from the load on is **bit-identical** whether or not a tail was sounding at the load. This holds for the other sample,
an empty project, shorter samples and more instruments, under all three studies. Checkpoint 6 differs by up to 0.251.

**Production unaffected (verified).** With every study off, the candidate is bit-identical to checkpoint 6 in all 16
renders. With 400 ms tails, it is bit-identical before the load.

**Regression tests:** LAB-PB008-R16-01 to 05 (`tests/analytic/test_product_pb008_r16_song_replacement.py`, 12
cases). With both driver builds, all 12 pass; without them, all 12 are skipped. R16-01 and R16-03 also require
checkpoint 6 to show the defect, so the tests are shown to catch it.

**Open item (verified behaviour; decision for the reviewer).** One instrument's data replaced in place, without
`setSong`, as these paths do:
- undo of an instrument step;
- the SynthPage, editor and MIDI-out instrument replacements;
- Akai receive;
- STRETCH restore and bake.

A tail of that instrument reads the new data, exactly as the production voice it continues does today (studies off:
0.251; 400 ms tail: 0.501; both builds identical). It is not a memory hazard, for the same reason as above. A 400 ms
creative fade lengthens the exposure to 400 ms. A `dropTailsOf(instrument)` at those call sites would follow
`setSong`'s rule and cost no allocation. It is **not implemented**, and it is listed for the reviewer (decision sheet
C14).

**PR-AUD-001.** `dropTails` needs no reclamation, because tails own nothing. If PR-AUD-001 later gives sample buffers
shared, deferred-reclaimed ownership, a tail could keep the old buffer and finish its fade instead of being dropped.
That would turn the load-time cut into a release. It is recorded as a possibility, not a proposal. Today the cut at a
load is no worse than production's hard cut.

**Product regression tests (to add to the product's own suite, test-only; specification in handover R16 s5).** These
cover the same five properties: silent after the load, rapid loads and STOP then load, history independence,
studies-off identity, and identity before the load.

**Limitations.**
- One driver: `scenario_render` reproduces `replaceSong`'s locked sequence. It does not reproduce the mixer or effects
  reset or the plug-in synth swap.
- No threads were run here. The lock argument is from code reading.
- The audio-thread "no allocation" claim is by code reading, not by an allocation hook.

## 2. Builds: what checkpoint 7 now contains (verified)

`b3.1/checkpoint-7` has moved since s4 read it at `7657b14`. Its head is now `f80ab40` (read only).
- `a4f7d90` (PG-020, AUDIO dropdown) changes only UI files.
- `f741f1f` puts DSP-Lab's `round15_candidate.diff` into the product, test-only. Applied to `7657b14`, the diff gives
  `Player.cpp`, `Player.h`, `Slicer.cpp` and `Slicer.h` **byte-identical** to `f741f1f`'s. `Source/engine` is unchanged
  from `f741f1f` to `f80ab40`.
- So the round 15 candidate is now the product's own checkpoint 7 code. Test Build 3 will carry it unless the product
  session changes it. Test Build 2 (`b341dba`) does not.

In this section's results, **base** is `7657b14` (checkpoint 6 engine: Test Build 2's, 24 quick slots) and **head** is
`f80ab40` (the round 15 candidate in, 32 slots).

## 3. Fixed release: preservation of the incoming note (ROUND_16.md s5; TASK.md s3)

**Method.** `pb008_r16_release_preservation.py` → `results/product/twisted_tracker/2026-12-10_pb008_round16/release_preservation.json`.
- Each scenario is rendered with the study off (production) and on: 0.5, 2 or 3 ms, raised cosine, `skipUnsounded`.
  On head it is also rendered with the STOP release at the same length.
- D = on − off is everything the study adds. The incoming note is preserved exactly when D does not depend on which note
  comes in. So each scenario is rendered with 2 or 3 different incoming notes and D is compared across them. This
  covers timing, attack, pitch and amplitude without any model of the note.
- In CLEAN, D must also be 0.0 outside [e − 2, e + L + 2 ms].
- The scenarios are:
  - a sequencer retrigger;
  - a note-off followed by a note;
  - a key-up and a new key at the same sample;
  - a stolen key voice (5 keys, 4 key voices);
  - 16 tracks retriggered at one sample, at full level and at volume 3;
  - two orders of the same same-sample events;
  - STOP in mid-line.
- Rates: 44.1, 48, 96 and 192 kHz.
- Models: CLEAN; A500 (8-bit and 8CH GRIT, its defaults); A500 with GRIT off; S950.
- 3,216 study renders were compared against production renders, plus 2,576 renders for live against offline.
- A second full run, on the final driver, gave a byte-identical result file.

**Preserved (verified, both builds, every rate):**
- **Incoming note.** In CLEAN, A500 with GRIT off and S950, below the safety limiter, D does not depend on the incoming
  note: at most 4.2 × 10⁻⁷, which is float rounding. This holds at all three lengths, for retriggers, note-offs,
  stolen key voices and 16-track bursts. So the incoming note's sample timing, attack, pitch and amplitude are
  production's, and no gain is applied to it.
- **Window.** D is 0.0 before the event, apart from the band-limited step's one-sample look-ahead (first difference at
  e − 1 or e). It is also 0.0 after e + L + 44 to 62 samples. The step is 64 output samples long (`Blep.h` `kTaps`).
- **Event order.** Two orders of the same same-sample events change the output by exactly the same amount with the
  release as without it (difference of differences 0.0).
- **Voice stealing.** Stealing and its effects are unchanged.
- **Live and offline.** With the release and the STOP release on, every scenario renders bit-identically in these
  chunk sizes as in 1024-sample blocks (`Bounce.cpp`'s offline block):
  - fixed blocks of 1, 64, 512 and 4096 samples;
  - varying blocks of 1 to 512 and 1 to 2048 samples;
  - a repeat run.

  Tested on CLEAN and A500, at 48 and 192 kHz, on both builds.
- **Audio thread.** Nothing in any render allocates, frees, locks a mutex or calls `write()` inside `Player::render`
  (the driver's `TT_ALLOC` hook). The hook's self-test makes 3, 3, 1 and 1 such calls on purpose and counts them.
  Spin locks and other system calls are not seen by it.
- **24 against 32 slots.** Base and head render every study scenario bit-identically. Nothing here saturates the
  take-over slots, so the two pools agree.
- **STOP.** At 0.5, 2 and 3 ms, CLEAN's D lies inside [STOP, STOP + L + 64]. A500 and S950 are unchanged at STOP
  (D = 0.0), because `heritageToo` is off.

**Not preserved (verified mechanisms; known-defect controls in LAB-PB008-R16-07):**
1. **The product's safety limiter.** `Player::outputStage` has a pre-existing limiter: it acts above a peak of 0.9,
   pulls the gain down at once, and recovers over about 150 ms. When the mix is already at that limit (16 full-level
   tracks retriggered at once), the release's extra energy at the event deepens the gain reduction. The incoming notes
   are then quieter:
   - −0.5 dB RMS for the saw and −0.9 dB for the tone, from 10 to 150 ms (48 kHz, 2 ms);
   - D lasts up to about 460 ms.

   The release does not limit anything itself. It feeds a limiter that production already has. At volume 3 (below
   the limit) the same burst is preserved. **New reviewer item (C15).**
2. **A500 8-bit with 8CH GRIT.** The tail is summed before GRIT's 8-bit quantiser, so the incoming note's quantisation
   changes inside the window:
   - up to 0.0122 (about 1.6 8-bit steps) on one track, and 0.0625 over 16 tracks;
   - after the window, at most 2.2 × 10⁻⁴, from the output filter's decay.

   With GRIT off, or with 8-bit off, the note is preserved. This is heritage behaviour. Heritage protection stays off
   by default (OWNER-030), so it matters only if it is ever switched on.

**0.5 against 2 against 3 ms.** The three lengths pass and fail in exactly the same cases. They differ only in the
window's length (24, 96 and 144 samples at 48 kHz). Nothing here separates 2 ms from 3 ms; the choice stays a listening
decision (A1).

**Tests:** LAB-PB008-R16-06 to 11 (`tests/analytic/test_product_pb008_r16_release_preservation.py`). They are skipped
without the two driver builds; with them, all pass.

## 4. Round 15 candidate: source review (ROUND_16.md deliverable 2)

Read at `f80ab40` (= `round15_candidate.diff` on `7657b14`). Labels: **verified** (read or measured here), **inferred**.

| Change | Off unless a study sets it | Audio-thread behaviour | Evidence |
|---|---|---|---|
| 32 quick slots, `kQuickFull` (no shift by 32) | Yes: no tail exists unless a study makes one | Fixed arrays. `Player` grows from 970,296 to 991,000 bytes (+20,704: 8 × (`Voice` + 2,104-byte `BlepChannel`)), no heap | verified (`sizeof` on both trees); `static_assert` keeps the masks in range |
| `tailStats()` / `resetTailStats()` | Published always: 7 relaxed stores and 1 relaxed exchange per `render` call | Lock-free on x64 and arm64 (inferred; no `static_assert (std::atomic<int>::is_always_lock_free)`, **recommended**) | verified: audio identical (s3); counters read without a lock |
| `setSong` → `dropTails()` | Yes (no tails: nothing to drop) | Every `setSong` call: constructor, `replaceSong` and `exchangeSong` under the SpinLock, the offline renderers' own `Player` (`SongFile.cpp`, `Bounce.cpp`) | verified (code reading of all 5 call sites) |
| Region-end and short-rule guard options | Yes (`endGuardMs` 0) | No state outside the voice | verified (read) |
| `setStopReleaseStudy` (STOP, restart over sounding voices) | Yes (`stopReleaseMs` 0); heritage only with `heritageToo` | `stop()`, `playSong()` and `playBlock()` are called from the editor and pages under `withLock`, and from MIDI start, continue and stop inside `processBlock`: the tail state is never touched by two threads | verified (code reading of every call site); measured (s3) |
| Tails render whenever a mask is busy (was: only with `tailStudyMs` > 0) | Yes: the masks are 0 unless a study made a tail | A tail still sounding when a study tool sets 0 ms now finishes instead of being cut (study tools only) | verified (read) |
| `refineSliceOnsets` | Not called by the app | Message-thread function, reads inside bounds, keeps the points in order (never earlier than the previous point + 2 samples) | verified (read; grep: no caller in `Source/`) |

- **No app code calls a study setter** (`setTailStudy`, `setTailStudyOptions`, `setEndGuardStudy`, its options,
  `setStopReleaseStudy`, `resetTailStats`, `refineSliceOnsets`). Only `Tests/` does. Verified by grep at `f80ab40`.
- The setters write plain fields. If Test Build 3's Diagnostics ever sets one, it must do so under the engine lock.
  This is a requirement for the integration, not a defect today.
- **Found while reviewing C14 (pre-existing; product scope, PR-AUD-001).** `placeInstrument` (LOAD INSTRUMENT) move-assigns
  the new instrument inside the SpinLock. The old instrument's sample data is therefore freed while the audio thread
  may be waiting on that lock. Every other replacement path swaps the instrument, so the old data is freed after the
  lock. Verified by code reading.

## 5. C14: an instrument replaced in place while its tails sound (TASK.md s3)

**Code reading (verified, `f80ab40`).**
- Every in-place replacement holds the same SpinLock that `processChunk` holds for the whole render. These are: undo of
  an instrument step, SamplePage, SampleBrowser, RadioPage, SampleEditor, the editor's resample and GRANULAR paths,
  LOAD INSTRUMENT, CLEAR INSTRUMENT and STRETCH restore and bake.
- A tail is a copy of a `Voice`. It reads `song->instruments[instr].data` within that data's current size. So a reader
  never sees a half-replaced vector and never reads past the end.
- Most of these paths also call `jamAllOff()`, which cuts key voices dead. That is production behaviour and is
  unchanged.

**Candidate.** `c14_droptailsof_candidate.diff` (18 lines, against `f80ab40`): `Player::dropTailsOf (instrument)`
clears that instrument's tails and take-over fades, as `setSong` does for all of them. It must be called under the
same lock, it allocates nothing, and it does nothing when no tails exist. Without the call, the build is
bit-identical to checkpoint 7.

**Measurements (verified; `pb008_r16_c14_instrument_replace.py` → `c14_instrument_replace.json`).**
- Set-up:
  - Instrument 1's tail sounds, and its data is replaced 1 sample, 1 ms or 100 ms into the tail.
  - The new data is another sample, empty data, 64 frames, a stereo sample, or the same data again (an undo of a
    parameter-only step).
  - The tail is 2 ms, 3 ms, a 400 ms fade or the 3 ms STOP release, at 48 and 192 kHz.
- The ideal tail is the one that reads the old data. The error is measured against it.

| | Today (checkpoint 7) | `dropTailsOf` |
|---|---|---|
| Different data | The tail plays the new data from the old position. Error peak 0.35 to 0.45, energy +1.9 to +4.4 dB re the tail's own | The rest of the tail is gone: error = the remaining tail, peak 0.16 to 0.25, energy 0.0 dB re the tail (by construction) |
| Empty or 64-frame data | The tail ends (it reads past the new end), much as if dropped | The same |
| The same data again | **Exact** (error 0.0) | The tail is cut although nothing changed: a step of up to 0.25 |
| Another instrument's tail (STOP release of instrument 2) | Untouched | Untouched (error 0.0): only the named instrument is dropped |
| Step added at the replacement (2 ms, 3 ms and 400 ms tails) | 0.000 to 0.23 | 0.09 to 0.21 |
| Exposure | The rest of the tail: ≤ 3 ms for anti-click lengths, up to 400 ms for creative fades | None |

- When the production voice plays the same instrument, the replacement also makes that voice jump: up to 0.081 here,
  against at most 0.003 with the same data. That is today's behaviour, with or without any study. **Neither option removes the discontinuity of an
  in-place replacement.** Only a tail that keeps the old data until it ends would. That needs PR-AUD-001's shared,
  deferred-reclaimed sample ownership (recorded in s1 as a possibility).
- **Invalid reads (verified).** The C14 build was also compiled with AddressSanitizer and UBSan. Every C14 scenario was
  run with and without `dropTailsOf`, and s3's scenarios with the 0.5 and 3 ms STOP release on CLEAN and A500, at 48
  and 192 kHz. That is 24 runs and 576 renders, with 0 reports. Threads were not exercised: the lock argument is code
  reading.

**Engineering proposal (for the reviewer, C14; nothing implemented in the product).**
- For Test Build 3's anti-click lengths, keep today's behaviour. Its exposure is at most 3 ms. It is exact for
  parameter-only edits. The production voice already jumps at that moment.
- Before PF-007's long fades are integrated, choose between two options (exposure up to 400 ms):
  - **a:** PR-AUD-001 ownership, so the tail finishes on the old data (preferred);
  - **b:** `dropTailsOf`, called only on paths that change data, with a cheap identity such as a per-instrument data
    generation counter (product design).
- `dropTailsOf` on every replacement is the measured fallback.
- Blocking: C14 blocks PF-007's long-fade integration, not the anti-click test integration.

**Tests:** LAB-PB008-R16-12 (C14 build; today's error > 0.1; with `dropTailsOf`, 0.0 from 64 samples after the
replacement; another instrument's tail kept; inert without the call). LAB-PB008-R16-13 (sanitizer build; skipped
without it).

## 6. Reproduce (sections 3-5)

```
# product, read only: b3.1/checkpoint-7 (f80ab40); base = git archive 7657b14 Source third_party
cmake -S scripts/product/twisted_tracker -B /tmp/b_cp7base -DR=<7657b14 tree> -DREHIT_STUDY=ON -DTAILFIT_STUDY=ON -DTAIL_STUDY=ON -DCMAKE_BUILD_TYPE=Release
cmake -S scripts/product/twisted_tracker -B /tmp/b_cp7head -DR=<f80ab40 checkout> -DREHIT_STUDY=ON -DTAILFIT_STUDY=ON -DTAIL_STUDY=ON -DREFINE_STUDY=ON -DCMAKE_BUILD_TYPE=Release
# C14: copy f80ab40's Source and third_party, git apply c14_droptailsof_candidate.diff, configure as head -> /tmp/b_c14;
#      the same with -DCMAKE_BUILD_TYPE=Debug and C/CXX/linker flags "-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer" -> /tmp/b_c14asan
make -C <each> scenario_render
python scripts/product/twisted_tracker/pb008_r16_release_preservation.py /tmp/b_cp7base/scenario_render /tmp/b_cp7head/scenario_render <work> release_preservation.json
python scripts/product/twisted_tracker/pb008_r16_c14_instrument_replace.py /tmp/b_cp7head/scenario_render /tmp/b_c14/scenario_render <work> c14_instrument_replace.json /tmp/b_c14asan/scenario_render
DSP_LAB_TT_CP6=/tmp/b_cp7base/scenario_render DSP_LAB_TT_C15=/tmp/b_cp7head/scenario_render DSP_LAB_TT_C14=/tmp/b_c14/scenario_render \
  DSP_LAB_TT_ASAN=/tmp/b_c14asan/scenario_render python -m pytest tests/analytic/test_product_pb008_r16_release_preservation.py
```
Synthetic material only, generated by the scripts (seeded). Linux x64 with 2 shared CPUs, g++ 13.3.0, CMake 3.28.3,
CPython 3.13.18, NumPy 2.5.3. Result SHA-256 (first 16 hex digits): `release_preservation.json` `8b05b9999bc7a235`,
`c14_instrument_replace.json` `d36cf743b12f2d41`.

## 7. Limitations (sections 2-5)

1. Nothing has been heard. Synthetic material only; no owner samples.
2. One shared Linux machine: no native macOS or Windows figure. Cost and memory headroom are s6's and the native
   matrix's job (handover R16 s3).
3. The allocation hook sees glibc allocations, mutex locks and `write()` only; spin locks and other system calls are
   not seen. No threads were run, so lock arguments are code reading.
4. Driver only: no mixer effects, plug-in synths or the UI's replacement sequence (history, mixer insert swap).
5. The limiter and GRIT interactions are measured on stress cases (16 tracks at once). How often they occur in music
   is unknown.
