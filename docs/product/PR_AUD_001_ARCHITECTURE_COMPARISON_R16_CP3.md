# PR-AUD-001 sample ownership: concurrency argument, comparison with per-slot hazard pointers, 512 MB cap evaluation, staged requirements (round 16 CP2 direction s7)

| Item | Value |
|---|---|
| Direction | s7 (R-PA): end-of-block quiescence with deferred retirement preferred, **subject to proving its concurrency guarantees**; compare with per-slot hazard pointers before final selection; evaluate the 512 MB cap; staged implementation and regression requirements via the product handover. DSP-Lab stays read only on the product |
| Builds on | `PR_AUD_001_SAMPLE_OWNERSHIP_R16.md` (design and model, checkpoint 2); the product's `docs/engineering/PR_AUD_001_ARCHITECTURE.md` (versions, hand-back ring, undo steps holding parts) |
| Product read | Paula-s-Revenge `2bc3a66` (checkpoint 10), read only: `Song.h` (`Instrument`), `SongFile.cpp` (`kMaxSampleFrames`), `Player.h`, checkpoint 10 s1 (NEW-030) |
| Status | **Engineering recommendation for the reviewer.** Not verified acceptance, not owner approval, nothing requested from the product beyond what the owner's P2 already allows (staged development, subject to the cap's validation) |

## 1. Correction found while proving the design (F-R16-4, inferred from reading; not a product defect)

The checkpoint 2 design (its s3 step 3) put `{old, lastSeq}` on the retire list **when an action replaced the
sample**, with `lastSeq` the last version containing `old`. The product's architecture keeps undo steps that hold the
parts they restore, and **undo publishes them again**. An undo after a replacement would therefore publish a new
version, with a higher sequence number, that contains `old` again. If the reclaim had freed `old` meanwhile (it was
not held and `playing > lastSeq`), the undo would publish freed data: a use-after-free. The checkpoint 2 model
replaced samples but never undid, so it could not show this.

**Fix (adopted below as rule O-2):** `old` is retired only when its **message-thread owner count** reaches zero:
the current version, the publication slot, the hand-back ring and every undo or redo step that refers to it. From
then on no version can ever contain it again, so `lastSeq` is final. The count is message-thread-only; the audio
never touches it.

## 2. The mechanism, restated as rules

- **O-1 Immutable data.** A `SampleData` (both channels and the stretch source) is built on the message thread and
  never changed. A recording, edit, load, re-stretch or undo that needs other data builds another `SampleData`.
- **O-2 Message-thread owners.** Versions in the current slot, the publication slot, the hand-back ring, and undo /
  redo steps hold a count, changed only on the message thread. Count 0 ⇒ append `{p, lastSeq}` to the retire list,
  where `lastSeq` is the sequence number of the newest version that contained `p`. A retired `p` can never get an owner
  again (debug assertion).
- **O-3 Capture.** At note start the audio copies `p` and the region from the version it adopted at block start. Tails
  inherit the capture; take-overs move it. Audio-private fields: no atomic, no lock, no count.
- **O-4 Quiescence snapshot.** At the end of every block the audio publishes the pointers held by its 84 slots (20
  voices + 64 tails), the sequence number it plays, and a stopped flag, under a single-writer sequence counter (odd
  while writing; element stores release; reader acquires and retries). The audio never waits.
- **O-5 Reclaim.** On the message thread only, after a consistent snapshot: free `{p, lastSeq}` iff `p` is not among
  the held pointers **and** (`playing > lastSeq`, or the snapshot says stopped and the next block adopts a version newer
  than `lastSeq` before any capture). Never while holding the render lock.
- **O-6 Saturation.** If the retire list (128 entries) or the byte cap is full and the audio is running, the message
  thread posts "end readers of `p`" (64-entry FIFO) for the oldest entry; the audio ends them over the anti-click
  release and counts it; the user's action waits for the next reclaim (about two blocks). If the audio has published
  nothing for 200 ms and is not flagged stopped, see s4 (R-PA-12).
- **O-7 Shutdown.** The audio callback is removed and stopped first; then the message thread frees every version, undo
  step and retire entry without a snapshot (no reader can exist).

## 3. Concurrency argument (the guarantees the reviewer asked to be proved)

Notation: the audio thread A, the message thread M. A block is the interval between two snapshot publications.

| Guarantee | Argument |
|---|---|
| **G-1 No use-after-free.** No slot reads `p` after M frees it | Suppose a slot reads `p` in block b after M freed it on snapshot S. (i) If the slot captured `p` in a block ending at or before S's block, then at S's quiescent point it still held `p` (a capture is released only when the voice or tail ends, and transfers move it without a gap), so `p` was in S's held set: contradiction with O-5. (ii) If it captured `p` after S's block, it captured from a version A adopted after S. By O-2 every version that contains `p` has sequence ≤ `lastSeq`, and A only moves to newer versions; O-5 needs `playing > lastSeq` in S (or, when stopped, that the next adoption is newer than `lastSeq`), so no later adopted version contains `p`: contradiction. |
| **G-2 Consistent snapshot.** M never acts on a torn snapshot | Single writer; counter odd during writes; each element store release, final counter store release; M reads counter (acquire), elements (acquire), counter again, and retries unless both are equal and even. With a 64-bit counter there is no wrap. |
| **G-3 Transfers are never missed** | Voice-to-tail moves and tail take-overs happen inside a block. The snapshot is taken only at the block's end, when no move is half done, so a pointer in transit is always seen in the slot that holds it then. (This is the property per-slot scanning lacks: s5.) |
| **G-4 No ABA** | A retire entry's address cannot be re-used while the entry exists, because nothing is freed while listed. Version sequence numbers and the snapshot counter are 64-bit and monotonic. Pointer equality is used only between held pointers and listed entries. |
| **G-5 No invalid ownership transition** | States: built → owned (count > 0) → retired (count 0, listed) → freed. owned→retired only by O-2; retired→owned is impossible (an owner would hold a count); retired→freed only by O-5 or O-7. Debug builds assert each transition and count destructor calls. |
| **G-6 Audio-thread real-time safety** | The audio allocates, frees, locks and waits never: it copies pointers (O-3), writes 86 release stores a block (O-4) and reads the end-readers FIFO (O-6, wait-free single-producer single-consumer). |
| **G-7 Bounded memory** | Retained entries ≤ min(128, 84 + replacements since the last reclaim); retained bytes ≤ the cap, enforced by O-6 while the audio runs. |
| **G-8 Undo, redo, song replacement, instrument replacement** | Undo and redo republish data they own (O-2, so it was never retired). Song replacement: the new song is published with the "replaced" flag; the player ends voices at that block's start; the old song and its history lose their counts on the message thread and retire; the next snapshot shows nothing held. Instrument replacement: O-2/O-5. |
| **G-9 Shutdown** | O-7. The only requirement on the product: the audio callback is stopped and cannot restart before the final frees. |

**What the argument rests on (to be checked in the product, s6):** captures only from the adopted version (no other
path to sample data); the adopted version changes only at block start; no transfer outside a block; every path that
replaces sample data goes through O-2; the snapshot written after the last slot change of the block.

## 4. Per-slot hazard pointers, compared

Hazard-pointer variant: each of the 84 slots has an atomic hazard; A stores its captured pointer there (sequentially
consistent) at capture and clears it when the slot ends; M frees a retired `p` when no hazard equals it.

| Criterion | Quiescence snapshot (O-1…O-7) | Per-slot hazard pointers |
|---|---|---|
| Correctness with transfers between slots | Exact (G-3) | **Not exact as such.** A take-over writes the destination hazard and clears the source; M scanning slot by slot can read the destination before it is set and the source after it is cleared, and miss `p`. Classic hazard pointers avoid this by re-validating that `p` is still reachable after publishing the hazard; here the requirement is the opposite (a tail must keep reading `p` after it is unreachable), so validation cannot be used. A fix needs a per-block generation counter that M re-reads after its scan, which is the quiescence snapshot again |
| Audio-thread cost | 86 release stores at each block's end, fixed | One sequentially consistent store (or store + full fence) per capture, transfer and end; unbounded per block with dense retriggers (mass retrigger: dozens a block). Comparable on x86, more expensive on ARM64 |
| Reclaim when the audio is not running | Needs the stopped flag, or waits (R-PA-12) | Works: hazards stay visible while the audio is idle |
| Reclaim latency | About one block after the last reader ends | Immediate after the reader ends |
| Memory bound | Same (G-7) | Same |
| ThreadSanitizer / model evidence | Modelled: ASan + UBSan and TSan clean (checkpoint 2) | Not modelled |
| Complexity in the product | One publish point at block end | Hazard writes at every capture, transfer and end path (note on, retrigger, take-over, STOP, song replacement, release) |

**Recommendation (engineering):** the quiescence snapshot, with the correction of s1 and the stalled-audio rule
R-PA-12. Hazard pointers would need the same block-level generation check to be correct with take-overs, at a
higher per-event cost; their one advantage (reclaim while the audio is idle) is obtained here by the stopped flag.

## 5. The 512 MB cap, evaluated

**What it is:** an upper bound on memory held for replaced sample data that a sounding note still reads. It is not
an allowance: nothing is held unless a note or tail still reads replaced data, and only for as long as it does.

**Sizes (verified from the product):** sample data is 16-bit; the longest sample read is `kMaxSampleFrames` = 2²⁷
frames. A stereo sample costs 4 bytes a frame (176 KB a second at 44.1 kHz), and a stretched sample also keeps its
source, about twice that.

| Case | Held while the old notes sound | Reaches 512 MB? |
|---|---|---|
| A drum hit or chop (≤ 2 s stereo, 44.1 kHz) replaced during its tail | ≤ 0.35 MB, for ≤ the tail (≤ 400 ms) | no |
| A 60 s stereo loop replaced while it plays | 10.6 MB until the note ends | no |
| 84 slots all holding distinct replaced 60 s stereo samples (the structural worst case for ordinary material) | 0.9 GB | **yes**: the fallback ends the oldest readers over the release |
| One stereo sample longer than about 48 min at 44.1 kHz (24 min if stretched), or about 11 min at 192 kHz | > 512 MB alone | **yes, on its first replacement while sounding** |
| A maximum-length stereo sample (2²⁷ frames) | 512 MiB (1 GiB stretched) | yes |

**Evaluation:**
- For ordinary material the cap never binds: the list holds at most 84 + a few entries, and ordinary samples are
  megabytes.
- It binds in two predictable cases: many long samples replaced while all are sounding, and any single sample larger
  than the cap. In both, O-6 applies: the oldest readers end over the anti-click release (today's behaviour, softened),
  counted in Diagnostics; the user's action waits about two blocks.
- **A fixed 512 MB therefore means that a sample above 512 MB can never keep its sounding notes on the old data.**
  Two alternatives for the owner, with the reviewer: (a) keep 512 MB fixed (simple; long samples fall back); (b) the
  larger of 512 MB and the largest single `SampleData` loaded, plus 64 MB (one replacement of any loaded sample can
  always be held; worst case about twice the largest sample). Either way the bound is still respected, and still capped
  by the guard of available memory below.
- **Required in every option:** the byte count includes both channels and the stretch source; the cap never exceeds
  1/8 of physical memory; retained bytes, peak and fallbacks are reported in Diagnostics; a test reaches the cap
  deliberately (R-PA-10).

## 6. Requirements and stages for the product session (to be sent in handover R16 part 4)

Requirements R-PA-1 to R-PA-14 restate the direction's list against the rules above; each has a test.

| # | Requirement | Test (product suite; native at the stage's build) |
|---|---|---|
| R-PA-1 | Existing voices and tails keep their original sample data | C14 case: instrument replaced in place during a 400 ms fade; the fade's output equals a render without the replacement for its whole length (0.0 difference) |
| R-PA-2 | New notes use the replacement | the next note after the publish reads only the new data |
| R-PA-3 | Parameter-only edits end nothing | a parameter edit during a 400 ms tail ends no tail and changes the output only as the parameter says |
| R-PA-4 | No allocation, destruction, lock or wait on the audio thread | allocation hook: 0 allocations and frees on the audio thread over the stress soak; lock profile: no new lock on the audio path |
| R-PA-5 | No expensive free under the render SpinLock | lock profile over every sample-replacing path: 0 frees inside the lock (NEW-030's `app.new030` covers `placeInstrument`; the others below) |
| R-PA-6 | Every sample-replacing path goes through O-2 | path inventory with one test each: load, record, destructive edits, re-stretch on a tempo change, paste, purge, undo, redo, song load and new song |
| R-PA-7 | No use-after-free | replacement every 1 ms for 10 minutes with 84 readers, undo / redo interleaved, under ASan + UBSan and under TSan: 0 reports |
| R-PA-8 | No ABA, no invalid transition | debug assertions on every transition (s3 G-5); destructor count = construction count at shutdown; a forced address re-use test (allocator hook) |
| R-PA-9 | Bounded retirement | retire peak and retained bytes reported; never above the list size or the cap |
| R-PA-10 | Predictable at the cap | cap set to 4 entries, then to the size of one sample: every forced end over the release, counted; no cut; the user's action returns within 3 blocks |
| R-PA-11 | Safe song replacement, undo, instrument replacement, shutdown | 1000 load / close cycles under LeakSanitizer; replace-song every 100 ms for 10 minutes; undo after replacement while the old note sounds (the s1 case) |
| R-PA-12 | Audio not running | with processBlock not called for 1 s: replacements proceed; at the cap the action is refused with a message (never an endless wait); on restart the first block adopts the newest version before any capture |
| R-PA-13 | Heritage unchanged | 152 heritage renders bit-identical at every stage |
| R-PA-14 | Re-stretch behaviour | owner-visible change: notes sounding during a tempo change keep their old stretch until they end; listed for the owner with P2 |

| Stage | Scope | Gate |
|---|---|---|
| A | `placeInstrument` swap out of the lock (S5) | **Done by the product at checkpoint 10 (NEW-030, `app.new030`: 0 frees in the lock)**; native check in Test Build 3's engine run |
| A2 | The remaining sample-replacing paths out of the lock (R-PA-5, R-PA-6 inventory) | R-PA-5, R-PA-13 |
| B | Captures (O-3) and the end-of-block snapshot (O-4), with PR-AUD-001 stage 3 | R-PA-1, 2, 3, 4, 13 |
| C | Owner counts (O-2), retire list, reclaim (O-5), cap and end-readers FIFO (O-6), with stage 4 | R-PA-7 to R-PA-12, 13 |
| D | Lock off the audio path (stage 5) | all of the above natively on macOS ARM64 and Windows x64 |

Decisions still open at checkpoint 3: the reviewer's selection (s4) and the cap option (s5, with the owner's P2 condition).

## 7. Reviewer decision (round 16 CP3 direction s4; `CP3_DECISIONS_R16.md` R3-PA, R3-CAP)

- **Selected for staged implementation:** the end-of-block quiescence snapshot (s2–s3). Per-slot hazard pointers
  (s4) are not pursued in parallel unless new evidence shows the selection cannot meet its guarantees.
- O-2 as corrected by F-R16-4 stands: retirement starts only after the last message-thread owner has released the
  version. Undo and redo ownership is kept.
- Every architectural assumption is to be verified against actual product code before integration; the checks and
  the cap scenarios are in `PR_AUD_001_STAGED_HANDOVER_R16.md`.
- **Cap (engineering recommendation, owner to confirm before any dependent behaviour change):** option (a), a fixed
  512 MB ceiling, additionally limited to one-eighth of physical memory; a ceiling, never a reservation or
  preallocation. Notes are never silently discarded and live sample data is never freed to enforce it.
- Implementation only through the product handover, stages A2–D. DSP-Lab stays read only against the product.
