# Twisted Tracker handover, round 17 part 1: what changed since round 16 part 5 (round 17 direction s3–s6)

For the Twisted Tracker (Paula's Revenge) development session. **Incremental:** only what changed since
`TWISTED_TRACKER_HANDOVER_R16.md` part 5. Nothing here asks for a build; experimental work goes into the next
scheduled build. DSP-Lab did not touch the product repository; product facts below are those read at `1a391ea`
(round 16) and are re-verified at each stage against the product code of that time.

Four-way status: these are **engineering requirements and recommendations** from DSP-Lab, adopted by the independent
reviewer where marked (R4-*); none is verified acceptance, owner authorisation or release approval.

## 1. PR-AUD-001 (R4-PA, R4-CAP)

The reviewer accepted F-R16-10, O-4a and R-PA-15..17 **subject to implementation verification**, kept the
quiescence architecture and added two things: a bounded audio-thread command queue before stage D, and a change of
overflow behaviour.

### 1.1 Command queue before stage D (refines R-PA-15)

| # | Requirement | Verification at the stage |
|---|---|---|
| R-PA-18 | Every player-driving operation of the message thread (`jamNoteOn`, `stop()`, `jamAllOff`, `playSong`, `playBlock`, instrument and song replacement) becomes a **command** in one single-producer/single-consumer queue, applied by the audio thread at block start, before rendering, in FIFO order | lock tool: 0 player-category sites outside the queue; TSan clean with UI-driven notes, STOP and song changes during playback |
| R-PA-19 | **Bounded and preallocated:** fixed capacity chosen at start-up; push and pop never allocate, lock or free on the audio thread; commands are trivially copyable; sample or song references travel as already-captured handles whose release goes back through the retire path (O-5), never destroyed on the audio thread | ASan/UBSan clean; a planted command holding the last reference must not free on the audio thread (allocation hook counts 0 on the audio thread) |
| R-PA-20 | **Full queue:** the message thread never blocks the audio thread and never drops a command silently: the UI action is refused or deferred with a visible message and counted in Diagnostics | queue forced to capacity 1: the second action is refused or deferred and counted; audio continues |
| R-PA-21 | **Per-block work bound:** the audio thread drains at most a fixed number of commands per block; the rest wait for the next block in order | a burst larger than the bound completes over consecutive blocks in order; no missed deadline in the native run |
| R-PA-22 | **Stopped engine:** with no audio callback the queue is not drained; the message thread applies state changes only through a defined stopped-engine path (the snapshot flagged stopped, O-5) with a handshake on every running/stopped transition, so a command is applied exactly once | start/stop toggled during a command burst: every command applied once, none twice, none lost |
| R-PA-23 | **Undo, redo, song and instrument replacement, shutdown:** a replacement is one command carrying the new version; the old version is retired through the snapshot; undo/redo replay versions as commands; on shutdown the audio stops first, the queue is discarded on the message thread and retired data freed there | the s2 path inventory under the queue; shutdown during playback: no leak, no use-after-free (ASan) |

### 1.2 Overflow of the retirement ceiling: refuse or defer (replaces part 5's "visible early end")

The reviewer prefers **refusing an operation before any unsafe ownership change, or deferring it until there is
capacity**, with a clear message to the user. Notes are never truncated to make room, referenced sample data is never
destroyed, and deferred retirement never grows without bound. This replaces the earlier recommendation (ending the
oldest readers early over the release) for cap scenarios 1, 2 and 6 (`PR_AUD_001_STAGED_HANDOVER_R16.md` s3);
the owner's D3 now chooses between refuse and defer (`DECISION_SHEET_R16_OWNER.md`, after checkpoint 4).

| Scenario (R16 s3) | Refuse | Defer |
|---|---|---|
| 1: one sample larger than the ceiling replaced while it sounds | refused with a message ("stop playback or wait for the notes to end"); nothing changes | the replacement waits, visibly pending, until the old sample's readers end; **only one pending replacement per instrument**, and a sustained or looping note keeps it pending until the user cancels or stops |
| 2 and 6: several replacements, or the retire list full | the replacement that would pass the ceiling is refused | it waits in a bounded pending list (count and bytes both bounded), then proceeds in order |
| 4b: audio device not running | refused with a message (unchanged, R-PA-12) | refused (nothing can drain) |
| 3, 4, 5 | unchanged | unchanged |

| # | Requirement | Verification |
|---|---|---|
| R-PA-17 (revised) | Every refusal or deferral is visible and counted; **no reader is ended early by the ceiling**; no live data freed | ceiling forced to one entry and to one sample's size: the message names the instrument; Diagnostics counts refusals and deferrals; every note plays to its own end; ASan clean |
| R-PA-24 | **Separate accounting**, each with its own bound, reported in Diagnostics: (a) retired data still read by sounding notes (the ceiling); (b) pending replacements (new data loaded, not yet published); (c) temporary allocations of loading, decoding and stretching; (d) undo/redo history (owned, 200 steps or 384 MiB); (e) the live song. No guarantee is stated for the sum of a subset | Diagnostics shows the five figures; a test fills each in turn and checks that only its own figure moves |

The ceiling stays min(512 MB, ⅛ of physical memory): a maximum, never a reservation (owner D2).

## 2. Test Build 3 (R4-TB3)

- The reviewer **accepted the offline STOP effects-tail findings within the tested scope** (tails kept after STOP;
  host block sizes bit-identical; A1200 and S950 unchanged; 152/152 at the TB3 source).
- The ≈ −144 dBFS residue with the 2 ms STOP release is investigated **only if reproducible and technically
  meaningful**; it is inaudible and is not a priority over audible defects.
- **Still requested (part 5):** commit Test Build 3's native profile output. When it arrives DSP-Lab validates CPU
  use; median, p95, p99 and maximum processing time; missed deadlines; underruns; memory; 32 slots; 44.1–192 kHz;
  small and conventional buffers; STOP with active effects; browser ownership and reclamation. No native result is
  claimed before then.
- Unchanged: keep the Test Build 3 packages unless a genuine defect needs a replacement; no Test Build 2 rebuild; no
  experimental DSP in production defaults; automatic slice refinement stays rejected for production; saved slice
  points, manual slicing and CHOPPAGE unchanged.

## 3. PF-007 (R4-PF7): implementation validation, and namespace versus discriminator

### 3.1 Validation matrix (adds to the path table of `TWISTED_TRACKER_TB3_SUPPORT_R16.md` s3)

| # | Case | Expected |
|---|---|---|
| PV-1 | code 42 written and read in each of the three cell loaders (tracks 1–8, 9–16, table rows) through each of the four entry points (file open, instrument file, autosave restore, plug-in state): 12 combinations | command and parameter round-trip exactly |
| PV-2 | crafted v39 file with code 42 in each loader | loads with command **and** parameter cleared (inert); never played as `0xy` arpeggio |
| PV-3 | any code above the version's range (43–255) in each loader, v39 and v40 | inert, as PV-2; counted in a load warning |
| PV-4 | first fade typed into a song holding legacy E3/EF | legacy cells re-coded to 42 in the same undoable edit; one message with the count; undo restores v39-compatible content |
| PV-5 | first v40 overwrite of an existing v39 file | one-time `(v39 backup).prv` written before the overwrite; never a second time |
| PV-6 | SAVE MOD with imported `~E3x`/`~EFx` and with typed fades | 42 written back as `E3x`/`EFx` with its parameter; typed fades excluded; **two counts, two meanings** in an accurate warning |
| PV-7 | MOD and MED import of E3x/EFx | stay E3x/EFx until the gate opens; never stored as 42 on import |
| PV-8 | copy, paste, undo, redo of cells holding 42 | unchanged |
| PV-9 | playback preservation | the 152 heritage renders, a MOD with E3x/EFx and a v39 song with E3x/EFx bit-identical before and after the change; a song without new fades keeps its playback |
| PV-10 | every table indexed by command code (names, HELP, colours, picker) | covers 42 before 42 can be loaded (static check) |

No integration before the ownership and format acceptance conditions are met (R4-PF7).

### 3.2 Namespace or discriminator (ROUND_16.md s12 question; engineering recommendation)

| Option | Robustness | Format cost | Assessment |
|---|---|---|---|
| A. Reserved command number 42 inside the version gate (current spec) | the gate is itself a discriminator: 42 is valid only in v40 files; the hazard came from loaders that diverge and keep the parameter of an unknown code | none beyond v40 | **recommended**, with the hardening below |
| B. Dedicated namespace (a separate command-set field per cell) | equally safe against old builds only if they refuse newer versions; extends to several foreign command sets | a new cell field, a new version, every loader and writer touched | not needed for one legacy command; reconsider if a future OctaMED model (PF-023) needs MED-only commands preserved |
| C. Explicit song-level discriminator (a header field naming the encoding) | redundant with the version number | small | adds nothing over A's gate |

Hardening for A (engineering recommendation): (1) one shared `decodeCommand(version, code, parameter)` used by all
three cell loaders, so they cannot diverge again; (2) an unknown code always decodes to inert (command 0 **and**
parameter 0), never to command 0 with its parameter; (3) 42 permanently reserved in the command enumeration with a
compile-time check that no native command takes it; (4) PV-2/PV-3 as regression tests.

## 4. SUP-GRIT-R1 (R4-GRIT)

The reviewer supported the 226-render design (`TWISTED_TRACKER_G2_GRIT_COVERAGE_SPEC_R16.md`) as a **test design
only**. Generation and adoption wait on owner D8 and are done by the product session. The 152 original renders stay
byte-for-byte; the new set is a separately versioned collection recording its source commit, configuration,
generation procedure and hashes. The single-track GRIT gain difference is characterised, never corrected.

## 5. Unchanged

R-PA-1..16, stages A–D, P-1..P-5, BR-1..8, the native measurement specification, C14 and C15 positions, and every
restriction of round 16 parts 1–5.
