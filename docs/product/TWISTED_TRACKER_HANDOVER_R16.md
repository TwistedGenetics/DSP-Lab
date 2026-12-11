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

## 7. Part 3 (round 16 checkpoint 2): what changed since part 2

Read by DSP-Lab: checkpoint 8 (`b3.1/checkpoint-7` at `d1067b2`), read only. It already does much of what part 2
asked: the `tailStats` lock-free `static_assert`, the matrix tool, the retire list and the slicing study. **Only the new
items are listed here.** Details are in `TWISTED_TRACKER_TB3_READINESS_R16.md` s3 and `PR_AUD_001_SAMPLE_OWNERSHIP_R16.md`.

- **P-1. Matrix: add the median and p95** next to mean, p99 and worst, for the Test Build 3 native run. TASK.md s2 names
  all four.
- **P-2. Study setters.** `setTailStudy`, `setTailStudyOptions`, `setEndGuardStudy(Options)` and
  `setStopReleaseStudy` are plain writes. If Diagnostics exposes any of them, call them inside `withLock`, or make the
  fields atomic.
- **P-3. Heritage suite (152)** at the Test Build 3 commit with every study off. Report the commit.
- **P-4. Browser.** `reclaimPreviewBuffers()` is not wired to the browser timer yet. Wire it before production
  protection is considered.
- **P-5. Slicing.** Keep `refineSliceOnsets` test-only.
  - DSP-Lab's independent material confirms checkpoint 8's finding: 249 of 1143 points were moved ≥ 2 ms into a
    preceding event, up to 19.8 ms. Only 6 late points were fixed (sensitivity 0.5).
  - A cautious variant (B2: a 5 ms cap and a rise test) cuts false moves to 60 but fixes no two-stage hit.
  - **Side note (information only):** `detectSlices` places points inside low-frequency decays, where its 2.5 ms
    frames ripple on a 50 Hz kick.
- **PR-AUD-001, open question 2 (sounding notes and replaced samples).** DSP-Lab's design answers it:
  - voices and tails capture `SampleData`;
  - the audio thread writes an end-of-block quiescence snapshot;
  - the message thread retires, bounded.

  It is modelled under ASan and TSan. **Nothing is requested** until the reviewer and the owner (P2) decide. The
  separable step A ("swap the old data out of `placeInstrument` under the lock, free it after"; S5) can be scheduled
  on its own.

## 8. Part 4 (round 16 checkpoint 3): what changed since part 3

Read by DSP-Lab: product checkpoint 10 (`b3.1/checkpoint-7` at `2bc3a66`, code `b93777f`), read only. **Only what is
new since part 3 is listed.** The reviewer's round 16 CP2 direction and the owner's decisions (OWNER-031) are behind
it.

**Already done by the product (verified by reading; nothing to do):**
- P-1: the matrix reports p50, p95, p99 and p99.9 (`Tests/DspLab.cpp`).
- PR-AUD-001 step A: NEW-030 (`app.new030`: 0 frees inside the lock for `placeInstrument`). Native check in Test
  Build 3's engine run, as checkpoint 10 plans.
- P-2 holds as long as nothing calls a study setter: at `2bc3a66` no application source does (only the declaration of
  `setAuditionReleaseStudy` in `PluginProcessor.h`).

**Still open for Test Build 3 (the reviewer's s8 list):**
- P-3: run the 152 heritage renders **at the Test Build 3 commit** with every study off, and report that commit
  (checkpoint 10's 152/152 is at `b93777f`).
- P-4: `reclaimPreviewBuffers()` is still not called by anything (definition and declaration only). It does not block a
  test-only Test Build 3, but it must be wired before browser protection can be considered for production.
- STOP with effects (ROUND_16 s10): not measured on either side. Test Build 3's native run should include STOP with a
  reverb and a delay insert active, reporting whether STOP's release or the tail drop **truncates an intentional
  reverb or delay tail** (it must not). DSP-Lab's offline comparison from its driver build is also still to do.
- PF-007 code 42 (ROUND_16 s12): not in Test Build 3 (no format change goes into it). The every-path validation is
  still owed before PF-007 integration.
- Native 192 kHz and small-buffer performance: unverified until Test Build 3's run. No universal real-time claim
  before then.
- Diagnostics: if a study setter is ever exposed, P-2 applies first.

**PR-AUD-001 (owner P2 approved staged development, subject to the cap's validation):**
`docs/product/PR_AUD_001_ARCHITECTURE_COMPARISON_R16_CP3.md` is the implementation specification for the reviewer's
selection: rules O-1 to O-7, requirements R-PA-1 to R-PA-14 with a test each, and stages A (done), A2, B, C, D.
- **One correction to part 3's design:** retire sample data when its **last message-thread owner** (versions, ring,
  undo and redo steps) lets go, not when an action replaces it; otherwise an undo after a reclaim republishes freed
  data (F-R16-4, s1 there).
- **The 512 MB cap:** a bound, not an allowance. It never binds for ordinary samples. It always binds for a single
  stereo sample above about 48 minutes at 44.1 kHz (24 if stretched), which then falls back to ending its old notes
  over the release. The cap option is still open (s5 there).
- **Behaviour for the owner:** notes sounding during a tempo change keep their old stretch until they end (R-PA-14).
- **Nothing is requested before the reviewer selects the mechanism.** Stage A2 (the other sample-replacing paths out
  of the lock) can be scheduled on its own, like step A.

## 9. Part 5 (round 16 CP3 direction): what changed since part 4

Read only, from `b3.1/checkpoint-7` at `1a391ea` (application source = Test Build 3's `411fc73` = `b93777f`). Nothing
here asks for a build; experimental work goes into the next scheduled build only. Product repository untouched.

- **PR-AUD-001 selected by the reviewer** (end-of-block quiescence snapshot; hazard pointers not pursued). Staged
  handover: `PR_AUD_001_STAGED_HANDOVER_R16.md`. New since part 4:
  - **F-R16-10:** the message thread starts, moves and ends player slots under the lock (`jamNoteOn`, `stop()` with
    the STOP study, `jamAllOff`, `playSong`, `playBlock`; 166 player sites by the product's own lock tool). Rule
    **O-4a** for stages B–C; **R-PA-15** (every player-driving site a command executed at block start) is a
    precondition of stage D; R-PA-16, R-PA-17 add their tests.
  - The verified sample-replacing path inventory for stage A2 (s2 there), including the in-place edits.
  - Cap scenarios; **two owner decisions** with P2: confirm min(512 MB, ⅛ RAM), and the overflow behaviour (visible
    early end over the release, recommended, or wait). No behaviour that depends on the cap before the owner decides.
- **Test Build 3 support** (`TWISTED_TRACKER_TB3_SUPPORT_R16.md`):
  - Offline STOP with reverb and delay: the returns keep ringing after STOP; the 2 / 3 ms STOP release changes only
    the first 5 ms; heritage bit-identical. For the product's next STOP study: with the 2 ms release the dry output
    keeps a residue of about −144 dBFS RMS instead of exact zero (3 ms: exact zero); cause unknown, inaudible.
  - **Request (new):** commit Test Build 3's profile output (the `engine-tests-macos` / `-windows` artifacts of run
    48665048347) under `evidence/beta3_1_tb3_2026-12-10/native/`, as was done for Test Build 2. DSP-Lab's workspace
    cannot reach the artifact storage host.
  - PF-007 code 42: the path table (s3 there) for when PF-007 is implemented; SAVE MOD today drops every command
    above 15 with one warning, so P2's "keep imported E3 / EF" needs an explicit mapping of code 42.
  - Browser preview buffers: BR-1…BR-8 (s4 there). BR-1 (call `reclaimPreviewBuffers()` from the editor timer) is
    the only behaviour change, and only while the audition study is on.
  - Native performance: the measurement specification (s5 there) for the next scheduled native build.
- **Unchanged:** R-PA-1…14, stages A–D, P-1…P-5, the C14 and C15 positions, every restriction of parts 1–4.
