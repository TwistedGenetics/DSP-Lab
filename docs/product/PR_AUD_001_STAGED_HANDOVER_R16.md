# PR-AUD-001: staged implementation handover, product-code verification and cap scenarios (round 16 CP3 direction s4)

| Item | Value |
|---|---|
| Direction | `CP3_DECISIONS_R16.md` R3-PA, R3-CAP: end-of-block quiescence snapshot **selected** for staged implementation; O-2 correction kept; undo/redo ownership kept; every architectural assumption verified against actual product code before integration; 512 MB ceiling ∧ ⅛ of physical memory recommended, owner to confirm; notes never silently discarded, live data never freed to enforce it |
| Design | `PR_AUD_001_ARCHITECTURE_COMPARISON_R16_CP3.md` s2 (rules O-1…O-7), s3 (G-1…G-9), s6 (R-PA-1…14, stages A–D) |
| Product read | Paula-s-Revenge `b3.1/checkpoint-7` at `1a391ea` (Test Build 3 review task), read only. Its application source equals `b93777f` (Test Build 3 report s1). Files: `PluginProcessor.h/.cpp`, `History.h/.cpp`, `engine/Player.h/.cpp`, `engine/Song.h`, `engine/SampleTools.cpp`, `engine/StretchSync.cpp`, `ui/SampleBrowser.cpp`, `ui/SampleEditor.cpp`; the product's own `tools/lock_categories.py` run read-only |
| Status | Engineering handover. Not verified acceptance, not owner approval. Nothing here changes the product; implementation is the product session's, through stages A2–D |

## 1. The design's assumptions, checked against the product

Labels: **verified** (read in the code at `1a391ea`), **inferred** (follows from what was read), **unknown** (not established).

| # | Assumption the argument rests on | What the product does today | Label | Consequence for the stages |
|---|---|---|---|---|
| V-1 | One writer of song data, the message thread; the audio only reads | `PluginProcessor.h`: "the song's one writer is the message thread, always under `lock`; the audio thread only reads it (`const Song*`)"; workers get copies. 447 `withLock` sites (product tool) | verified (code and its invariant comment; the product's TSan test PR-SW-005 is product-side evidence) | holds; O-2's counts can stay message-thread-only |
| V-2 | Sounding notes capture the data they read (O-3) | A `Voice` holds `int instr` and reads `song.instruments[instr].data` at render time; no captured pointer exists | verified | O-3 is new code (stage B). Until then an instrument replacement changes what sounding notes read (C14), as today |
| V-3 | Sample data is immutable once published (O-1) | Several paths mutate the live vectors in place under the lock: `SampleTools` cut / insert silence / swap L–R (`SampleTools.cpp:90, 107, 160`), sample-editor insert (`SampleEditor.cpp:450`), stretch restore / bake / apply (`PluginProcessor.cpp:231, 238, 253`, `StretchSync.cpp:59, 131`) | verified | every one becomes "build new data, publish, retire the old" (s2 inventory, R-PA-6) before stage B relies on O-1 |
| V-4 | Captures and slot transfers happen only inside an audio block | **Not true today.** The message thread drives the player under the lock: `jamNoteOn` (starts a voice; under the take-over study also `startTail`), `stop()` (under the STOP study `releaseSounding` moves voices to tails), `jamAllOff`, `playSong`, `playBlock`; the product's tool counts 166 lock sites that touch the player | verified | finding **F-R16-10** (s1.1): a rule added for stages B–C, and a precondition for stage D |
| V-5 | The adopted version changes only at block start | No versions yet; edits happen between blocks because the lock excludes `processBlock` | verified (lock), inferred (consequence) | stage B introduces the version pointer, adopted at block start |
| V-6 | Undo and redo own the data they restore (O-2) | `History.cpp:190`: an instrument undo swaps the whole `Instrument` (sample vectors included) with the step's copy, after `jamAllOff`, under the lock. History is bounded by 200 steps or 384 MiB (`History.h:55–56`), but always keeps at least one step whatever its size (`History.cpp:155`) | verified | consistent with O-2: undo-held data is owned, never retired, and is not part of the retirement cap (s3, scenario 3) |
| V-7 | Song replacement retires the whole old song | 2 replacement sites (product tool); C14's `setSong` tail drop studied in round 16 | verified (count) | G-8 as designed |
| V-8 | No other reader of sample data on the audio thread | Browser previews read their own `PreviewAudio` buffers (float), with a separate 5-entry retire list under the lock (audition study only) | verified | outside O-1…O-7 today; browser requirements BR-1…BR-8 in `TWISTED_TRACKER_TB3_SUPPORT_R16.md` s4 fold them into the snapshot at stage D |
| V-9 | ROM tone data immutable | `std::shared_ptr<const RomBank>` ("never changed in place") | verified (declaration); **unknown** whether a `shared_ptr` copy can be released on the audio thread | stage A2 inventory item: confirm no audio-thread `shared_ptr` release |
| V-10 | Shutdown stops the callback before the frees (O-7) | not read | unknown | R-PA-11 test decides |

### 1.1 F-R16-10: message-thread captures and transfers (verified premise; inferred argument; design gap, not a product defect)

The concurrency argument (G-1, G-3) assumed every capture and every slot transfer happens inside an audio block, so
the end-of-block snapshot sees all of them. V-4 shows the message thread starts, moves and ends slots itself, between
blocks, under the lock. Two consequences:

- **Stages B–C (lock still taken by the audio):** the argument still holds if (i) a message-thread capture reads the
  audio's **adopted** version, never a newer unpublished one or an older one, and (ii) the reclaim (O-5) never acts
  on a snapshot older than the message thread's own last slot change. Rule **O-4a**: every message-thread change to a
  slot sets `mSlotMark = ++mSlotSeq`; the audio copies the newest mark it has seen into its snapshot; O-5 frees only on
  a snapshot whose copied mark ≥ `mSlotMark`. Cost: one message-thread counter and one relaxed load and store per block.
- **Stage D (lock off the audio path):** the message thread may no longer touch slots at all. Every player-driving
  site becomes a command the audio executes at block start: the product's own proposal of a player-only command queue
  (checkpoint 9, PR-AUD-001 stage 1). Requirement **R-PA-15** below.

## 2. Sample-replacing paths (R-PA-6 inventory, from the product's tool and a read of each site)

All are message-thread, under `withLock`. "In place" means the live vectors change while notes may read them. Sites come from the product tool's name matching (it lists what a body names, not proven writes) and a read of the lines cited; stage A2 confirms each body.

| Path | Site(s) | Today | Target |
|---|---|---|---|
| Load sample / instrument (browser) | `ui/SampleBrowser.cpp:256, 299` | swap in, old freed after the lock (NEW-030) | new `SampleData`, O-2 publish |
| Load instrument (`placeInstrument`) | stage A, product checkpoint 10 | swap, free after the lock | O-2 publish |
| Akai import | `ui/AkaiPanel.cpp:235` (`in.data = smp.data`) | copy into the live instrument | build, publish |
| Record | `engine/Recorder.cpp:268` builds; placed by the caller | built off-lock | publish |
| Destructive edits (cut, insert silence, reverse, swap sides, normalise, …) | `engine/SampleTools.cpp`; `ui/SampleEditor.cpp:1103, 1248, 1266, 1273` | **in place** | build edited copy, publish |
| Paste / insert in the editor | `ui/SampleEditor.cpp:450` | **in place** | build, publish |
| Re-stretch (tempo change, mode change, bake, restore) | `PluginProcessor.cpp:231, 238, 246, 253, 270`; `engine/StretchSync.cpp:59, 131` | swap or move **into the live instrument** | build stretched + source, publish (R-PA-14 behaviour) |
| Crunch / resample | `engine/Crunch.cpp:61–64`; `PluginEditor.cpp:2960, 2993` | resize and write; editor moves data out and back | build, publish |
| Slices and loop points only | `ui/BreakPage.cpp` (8 sites), `ui/Panels.cpp:1537, 2203`, `ui/SampleEditor.cpp:1288` | change region metadata | parameter edits (R-PA-3): no data replaced; a capture copies the region at note start (O-3) |
| Undo / redo of an instrument | `History.cpp:190` | swap whole `Instrument` | republish owned data (O-2) |
| Song load, new song, import (`.mod` etc.) | 2 replacement sites; `SongFile.cpp`, `ModuleIO.cpp` build off-lock | swap song | G-8 |

The product's tool also flags 16 sites in `Tests/ProcessorTest.cpp` and 1 in `tools/gui_audit/ui2_test.cpp`; they
are tests and are covered by the stage gates, not migrated.

## 3. The 512 MB cap: scenarios (R3-CAP)

Cap = **min(512 MB, ⅛ of physical memory)** (JUCE `SystemStats::getMemorySizeInMegabytes`, already used by
Diagnostics). It bounds **retired data still read by sounding notes**. It is a ceiling: nothing is reserved or
preallocated, and with no reader nothing is held. Examples: 16 GB → 512 MB; 4 GB → 512 MB; 2 GB → 256 MB.

| # | Scenario | Behaviour under O-1…O-7 with O-4a | Bound |
|---|---|---|---|
| 1 | One sample larger than the cap is replaced while it sounds | It cannot be held. The replacement goes ahead; its readers end over the anti-click release (O-6; its length is not yet approved: 0.5, 2 or 3 ms), and the message line says so (**never silently**); data is freed only after the snapshot shows no reader | the cap, plus the oversized entry for one release |
| 2 | Several large instruments replaced while all sound | Entries held until their readers end; when the sum would pass the cap, the oldest entry's readers end over the release (O-6), visibly | cap; at most 128 entries |
| 3 | Undo / redo keep old versions | Data held by history steps is **owned**, not retired (O-2, V-6), so it is not in the cap. History has its own bound (200 steps or 384 MiB, at least one step kept). Worst case resident: song + history (≥ 384 MiB if one step is larger) + cap | separate bounds, both reported |
| 4 | Playback stopped | Snapshot flagged stopped: the next reclaim frees every listed entry no slot holds (O-5) at once; nothing waits for a note | 0 after one reclaim |
| 4b | Audio device not running at all | No snapshot arrives; after 200 ms without one and not flagged stopped, a replacement that would pass the cap is **refused with a message** (R-PA-12), never an endless wait | cap |
| 5 | Stretched sample | The stretched data and its source both count (about twice the source) | as 1–2 |
| 6 | Retire list full (128 entries) | As 2, for the oldest entry | 128 entries |

**Owner decisions with the cap confirmation (P2):** (a) confirm min(512 MB, ⅛ RAM); (b) the overflow behaviour of
scenarios 1, 2 and 6: **visible early end** of the oldest readers over the anti-click release (recommended: today a
replacement switches sounding notes to the new data without any fade, V-2, inferred), or **wait** for them to end (the action
blocks the instrument until then). Either way notes are never ended silently and live data is never freed.

## 4. Stages and gates (stages and R-PA-1…14 as in the comparison document s6; additions marked new)

| Stage | Scope | Gate | Precondition |
|---|---|---|---|
| A | `placeInstrument` swap out of the lock | done (NEW-030, checkpoint 10; native lock holds at Test Build 3) | — |
| A2 | Remaining replacing paths out of the lock (s2 table); V-9 check | R-PA-5, R-PA-13 | — |
| B | Immutable `SampleData` (O-1) on every s2 path; captures (O-3); end-of-block snapshot (O-4) with **O-4a** (new) | R-PA-1, 2, 3, 4, 13; **R-PA-16** (new) | owner's cap decision before any behaviour that depends on it |
| C | Owner counts (O-2), retire list, reclaim (O-5), cap and end-readers FIFO (O-6) | R-PA-7 to R-PA-12, 13; **R-PA-17** (new) | — |
| D | Lock off the audio path | all of the above natively on macOS ARM64 and Windows x64 | **R-PA-15** (new) |

| New # | Requirement | Test |
|---|---|---|
| R-PA-15 | No message-thread write to a player slot once the lock leaves the audio path: every player-driving site is a command executed by the audio at block start | the product's lock tool reports 0 player-category sites outside the command queue; TSan clean with 84 readers and UI-driven notes, STOP and song changes |
| R-PA-16 | O-4a: the reclaim never uses a snapshot older than the message thread's last slot change | planted control: a message-thread capture of `p` immediately before a reclaim on an older snapshot must keep `p` (ASan clean); with O-4a removed the control reports a use-after-free |
| R-PA-17 | Every cap overflow is visible and counted; no live data freed | cap forced to one entry and to one sample's size: the message line names the instrument and the count; Diagnostics counts ended readers; ASan clean |

Native performance evidence for each stage follows `TWISTED_TRACKER_TB3_SUPPORT_R16.md` s5.

## 5. What changed since handover R16 part 4

Only: the reviewer's selection; F-R16-10 with O-4a and R-PA-15…17; the verified path inventory (s2); the cap
scenarios and the two owner decisions (s3). R-PA-1…14 and stages A–D are unchanged.

**Superseded in part (round 17 direction s3, R4-CAP).** The overflow recommendation of s3 (visible early end of the
oldest readers) is replaced by refuse-or-defer, with separate accounting (R-PA-24) and the command queue before stage D
(R-PA-18..23): `TWISTED_TRACKER_HANDOVER_R17.md` s1. The text above is kept as the round 16 record.
