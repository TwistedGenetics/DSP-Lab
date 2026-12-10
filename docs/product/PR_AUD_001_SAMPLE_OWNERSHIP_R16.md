# PR-AUD-001: safe ownership of original sample data by every voice and tail (engineering design; round 16, TASK.md s3)

For the independent reviewer, then the owner. **This is a design, with a stand-alone DSP-Lab model. It is not a product
change.** The product repository was read only. Product implementation needs authorisation after review, as TASK.md s3
says: "Prepare the engineering design before requesting product implementation authorisation".

**What it answers.**
- **The direction (s3, C14):** "safe ownership of the original sample data until every referencing voice and tail has
  completed".
- **The question the product's own PR-AUD-001 design leaves open.** `docs/engineering/PR_AUD_001_ARCHITECTURE.md`
  s2.2 and question 2, at `d1067b2`, ask: "Sounding notes follow a replaced sample, as now, or keep the old sample
  until they end? The second needs per-voice protection of sample data."
- **This design** adds that protection to the product's published-version scheme (copy on write, a one-entry
  publication slot, a 64-entry hand-back ring). It changes nothing else in that scheme.

## 1. The existing replacement architecture (verified by reading `d1067b2`)

- **Loading an instrument.** The message thread calls `placeInstrument (proc.song, r, …)` inside
  `proc.withLock (…)`, after `jamAllOff()` (`Source/ui/Panels.cpp:1993-1996`). The old sample data is freed there,
  **inside the processor's spin lock** (decision sheet S5).
- **How voices read samples.** Voices and tails read through the song's instrument, by index, so a sample replaced in
  place is read by the notes already sounding, from the next block. DSP-Lab measured this in round 16 as C14: a tail
  reads the new data, ≤ 3 ms for anti-click lengths and up to 400 ms for long fades.
- **What exists to avoid it.** `dropTailsOf` (round 16 candidate) cuts such tails instead. Neither path removes the
  replacement's own discontinuity.
- **The browser audition.** It already uses the pattern this design generalises:
  - a buffer a fade still reads goes into a 5-entry retire list;
  - slots never own a buffer;
  - the message thread frees unread entries after the lock (`PluginProcessor.cpp:427-505`, checkpoint 8).

## 2. Requirements (TASK.md s3) and how the design meets them

| Requirement | Design |
|---|---|
| Existing tails never unintentionally read replacement sample data | A voice **captures** its `SampleData` pointer, with the region it plays (start, end, loop points, length), when it starts. Its tail inherits the capture. Replacing the instrument's sample changes what **new** notes capture, never what a sounding note reads |
| Parameter-only edits do not terminate tails | Parameters (volume, envelopes, filter, pan) keep being read through the adopted version each block, as the product design has it. Only a change of sample data changes a pointer, and even that ends no voice. `dropTailsOf` is not called on parameter edits |
| No sample-buffer destruction on the audio thread | `SampleData` is created and destroyed **only on the message thread**. The audio thread holds raw `const` pointers and owns nothing |
| No deallocation while holding the render spin lock | Retirement moves a pointer under the lock (or, after PR-AUD-001 stage 5, without one). The `delete` happens later, on the message thread, with no lock held. Until then the same rule fixes `placeInstrument` (S5): swap the old data out under the lock, free it after |
| Bounded deferred retirement memory | A fixed retire list of `kRetire` entries (128 proposed), plus a byte cap (proposed 512 MB, for the owner to set). An entry waits only while a voice or tail reads it, and **at most 84 entries can be held at once** (one capture per voice and tail slot: 20 voices + 64 tails, the product's `kVoices` and `kTailPool`). The rest are freed at the next reclaim. When a cap is reached, see "Saturation" below |
| No reference counting that could destroy on the audio thread | There is no reference count at all. Lifetime comes from a **quiescence snapshot**, which only the audio writes and only the message thread reads |
| Concurrent replacement and playback verified | Stress model, plain and under AddressSanitizer + UBSan and ThreadSanitizer (section 4) |
| Stress, sanitizer and deterministic regression | Section 4 now (model level), and section 5 for the product (each case named) |

## 3. Mechanism

1. **Capture (audio thread, at note start).** `voice.sd = version->sample[inst]` and `voice.region = sd->region`. A
   tail copies the voice's capture. A take-over between tail slots moves the capture. These are plain fields of
   audio-private state: no atomic, no lock.
2. **Quiescence snapshot (audio thread, end of every block).** At the end of a block nothing is in flight. There is no
   capture or transfer half done. So the audio publishes:
   - the 84 `SampleData` pointers its voices and tails hold;
   - the sequence number of the version it plays.

   It writes them under a single-writer sequence counter: odd while writing, with each element store a release and
   the final store a release. That is 86 stores a block, with no allocation and no wait. The message thread reads
   with acquire loads and retries if the counter moved. **The audio never waits for the reader.**
3. **Retire (message thread).** When an action replaces an instrument's sample data, the message thread publishes the
   new version as the product design does. It then appends `{old, lastSeq}` to the retire list, where `lastSeq` is
   the last version that still contains `old`.
4. **Reclaim (message thread: a timer, and every publish).** It reads one snapshot. An entry is freed iff:
   - the snapshot's `playing > lastSeq`, so the audio plays a version that no longer contains it and no new note can
     capture it;
   - **and** none of the 84 held pointers equals it.

   The `delete` runs on the message thread with no lock held. Versions themselves are reclaimed exactly as in the
   product design (hand-back ring).
5. **Saturation (message thread).**
   - **When it happens.** The list or the byte cap is full, for example a held, looping pad whose sample is replaced
     over and over.
   - **What the message thread does.** It sends the oldest entry's pointer through a fixed 64-entry FIFO, "end the
     readers of this data". The **user's action waits** for the next reclaim. **The audio never does.**
   - **What the audio does.** It ends those voices and tails over the anti-click release (2 ms, the L1 candidate),
     never with a cut, and they then leave the snapshot. Each fallback is counted.
   - **The bound.** Retained memory ≤ the caps. Retained entries ≤ min(`kRetire`, 84 + the replacements since the
     last reclaim).
6. **Correctness argument.**
   - **Old captures.** A capture made before the audio adopted a version without `old` is either still held, and then
     shown by the next end-of-block snapshot, or has ended.
   - **New captures.** After that adoption no capture of `old` can happen, because new notes read only the adopted
     version.
   - **Reading the snapshot.** A snapshot is taken at a quiescent point and read consistently (sequence counter). So
     "`playing > lastSeq` and not held" in one snapshot means that no voice or tail can read `old` again.
   - **Ordering.** Voice-to-tail and tail-to-tail transfers happen inside a block, so they are never half-visible.
     This is why the snapshot is taken at the block's end, not from per-slot atomics. A per-slot scan could miss a
     capture moving from a later slot to an earlier one.

**Behaviour change (for the owner, with C14 and P2).**
- Today, a sample replaced in place is heard by the notes already sounding.
- With this design, sounding notes keep the old sample until they end. New notes play the new one.
- The replacement's own discontinuity, between the old note and a new note, is unchanged. That is the anti-click
  release's job.
- Heritage renders are unaffected, because no replacement happens in them. The standing gate "152 bit-identical"
  applies at every stage.

## 4. Model results (verified, this session; not product evidence)

`scripts/product/twisted_tracker/pr_aud_001_ownership_model.cpp` implements the mechanism inside the product design's
publication slot and hand-back ring. It has 8 instruments, 20 voices and 64 tails, and 128-sample blocks. An
`operator new` / `operator delete` hook counts allocations on the audio thread. GCC 13.3, Linux x86-64; outputs in
`results/product/twisted_tracker_r16/pr_aud_001_model/`.

| Run | Blocks | Replacements / parameter edits | Reads of other data | Audio allocations / frees | Retire peak (cap) | Fallbacks | Sanitizer |
|---|---|---|---|---|---|---|---|
| Deterministic C14: a 400 ms fade of instrument 0; instrument 0 replaced in place, then a parameter edit | 204 | 1 / 1 | **0** | 0 / 0 | 1 (128) | 0 | plain and ASan + UBSan: clean |
| Stress, 5 s, two threads | 523 764 | 10 380 / 4 389 | **0** | 0 / 0 | 5 (128) | 0 | — |
| Stress, 5 s, AddressSanitizer + UBSan | 92 461 | 7 261 / 2 993 | **0** | 0 / 0 | 6 (128) | 0 | **no report** |
| Stress, 5 s, ASan + UBSan, retire capacity 4 (forces the fallback) | 89 698 | 7 298 / 3 024 | **0** | 0 / 0 | 4 (4) | 32 (all ended over the release) | **no report** |
| Stress, 5 s, ThreadSanitizer | 14 119 | 1 749 / 731 | **0** | 0 / 0 | 7 (128) | 0 | **no data race reported** |

- **The deterministic case.** The fade read the old data in each of its 149 remaining blocks (expected 149), was never
  ended by the parameter edit, and its data was not freed until it ended.
- **Shutdown.** Every case ends with 0 `SampleData` alive after shutdown, the audio stopped first.
- **Limits of the model:**
  - it is not the product's `Player`;
  - the audio thread is not paced and has no real-time priority;
  - it does not model regions, stereo, stretch sources or heritage paths;
  - it shows the mechanism, not the product's behaviour.

## 5. Product stages and tests (for authorisation; slotting into PR-AUD-001's own stages)

| Step | Scope | Acceptance (each measured) |
|---|---|---|
| A (now possible, independent of PR-AUD-001) | `placeInstrument` and every sample-replacing path swap the old data out under the lock and free it after (S5) | ASan over the replacement soak: 0 reports; lock profile: no free inside the lock; 152 heritage renders bit-identical |
| B (with PR-AUD-001 stage 3, "readers move") | Voices and tails capture `SampleData` and the region; parameters through the version; the end-of-block snapshot | C14 regression: a tail of an instrument replaced in place reads only old data (0.0 error against a render without the replacement, for its whole length); a parameter-only edit during a 400 ms tail ends no tail and changes the output only as the parameter says; 152 bit-identical |
| C (with stage 4, "sample data" writers) | Retire list, reclaim on the message thread, the byte cap, the end-readers FIFO | Stress: replacement every 1 ms for 10 minutes while 84 readers play, under ASan and TSan: 0 reports, 0 audio-thread allocations or frees (allocation hook), retire peak and fallbacks reported; the fallback forced by a cap of 4: every forced end over the release, 0 cuts beyond the saturation count; LeakSanitizer clean over 1 000 load / close cycles |
| D (stage 5) | Lock off the audio path | as PR-AUD-001 stage 5, plus the C14 and stress cases natively on macOS ARM64 and Windows x64 |

- **Pin (TSan).** The tests above must use the element-release / element-acquire form of the sequence counter, as the
  model does. ThreadSanitizer does not model `atomic_thread_fence`.

## 6. Decisions

- **Reviewer:** this mechanism (quiescence snapshot, no reference counts) against per-slot hazard pointers. The
  snapshot is preferred because transfers between slots inside a block are invisible to it.
- **Owner (with P2):**
  - the behaviour change, sounding notes keeping the old sample;
  - the byte cap.
- **Product implementation:** not requested until both have decided. Step A can be scheduled separately (S5).
