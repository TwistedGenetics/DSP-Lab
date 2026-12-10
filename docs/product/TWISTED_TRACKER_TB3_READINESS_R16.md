# Twisted Tracker Test Build 3: experimental engine readiness (round 16 checkpoint 2; TASK.md s2)

For the independent reviewer, then the owner. **DSP-Lab read the product repository only.** Nothing was changed there,
and its development session was not interrupted. Nothing is promoted or defaulted, and Test Build 2 is not rebuilt.
Findings are labelled verified (measured or read here), product-reported (the product's checkpoint 8 evidence, read but
not re-run here), or open.

**Product state read.** The latest commit of `b3.1/checkpoint-7`, `d1067b2` (2026-12-10 19:34 UTC), holds checkpoint
8. Since `f80ab40`, the commit DSP-Lab's round 16 driver builds used, the engine changed only in `Player.cpp/.h`
(+14/−8 and +9). Checkpoint 8 (`docs/engineering/BETA_3_1_CHECKPOINT_8.md`) already implements much of s2 test-only.
In line with "do not repeat previously completed evidence work", DSP-Lab therefore checks that work and adds
independent evidence only where it was missing.

## 1. The s2 requirements, one by one

| # | Requirement (TASK.md s2) | State | Evidence |
|---|---|---|---|
| 1 | All 152 heritage reference renders preserved with experimental features off | **product-reported**: 152 / 152 at checkpoint 8 | checkpoint 8 s2. DSP-Lab has not re-run it (it needs the product's heritage tool at the Test Build 3 commit); planned at that build |
| 2 | 32-slot native CPU and memory | **open (native)** | memory bounded by construction (fixed pools: `kTailPool` ≤ 64, `kQuickTails` = 32, static_assert, verified by reading). The CPU figures need the native run (row 4) |
| 3 | 44.1, 48, 96, 192 kHz | **ready, not run natively** | the product's `prv_active_tail_study matrix` covers all four rates (indicative local run, 134 lines; s2.1 below) |
| 4 | median, p95, p99 and maximum processing times | **partly ready** | the matrix prints mean, p99 and worst. **Median and p95 are missing**, and s2 names both. A product request for the native run (s3, P-1) |
| 5 | missed deadlines and buffer underruns | **ready** | `missed` per row. Underruns come from the native driver's own count (handover R16 s3) |
| 6 | bounded memory | **verified by reading** | fixed-size pools and busy masks; the audition retire list has 5 entries; nothing grows |
| 7 | no allocation, deallocation or blocking in the render path | **product-reported** (allocation hook; "no allocation while rendering"; audition stress "allocations in processBlock 0") and **DSP-Lab round 16 verified** (TT_ALLOC on the f80ab40 render path, `PRODUCT_TEST_TWISTED_TRACKER_10.md` s6) | the processor's spin lock is **not new**, but it is a lock on the audio path; PR-AUD-001 removes it (`PR_AUD_001_SAMPLE_OWNERSHIP_R16.md`) |
| 8 | lock-free atomic assertion for `tailStats` | **verified, done** | `Player.cpp:584` at `d1067b2`: `static_assert (std::atomic<int>::is_always_lock_free && std::atomic<bool>::is_always_lock_free, …)` |
| 9 | diagnostic setters synchronised | **open: a finding** | `setTailStudy`, `setTailStudyOptions`, `setEndGuardStudy(Options)` and `setStopReleaseStudy` are plain member writes (`Player.h:511-532`). Today only study tools call them, on the render thread, so there is no race. **If Test Build 3's Diagnostics exposes any of them, they must be called inside `withLock`, or the fields made atomic** (request P-2) |
| 10 | active-tail performance testing | **ready; native pending** | s2.1 |
| 11 | slice-onset false-association testing | **verified, new this round** | s2.2 |
| 12 | short-percussion guard comparisons | **open, product side** | checkpoint 8 s3: "s3.6 end guard … not changed at this checkpoint, **Open** for Test Build 3's preparation". DSP-Lab's comparison (round 14, `pb008_r14_guard.py`; round 15 reconciliation) stands. The decision is L3, guard length. C3 (reviewer) keeps the quarter cap as the study default |
| 13 | browser ownership, retirement and saturation | **product-reported**, checked against code here | s2.3 |

## 2. Detail

### 2.1 Active tails (row 10; ROUND_16.md s6)

The s6 comparison is assembled from existing evidence (nothing repeated):

| Configuration | Where measured |
|---|---|
| Study off | TB2 native (24-slot build, study off identical); checkpoint 8 local matrix "study off" |
| 24 slots | TB2 native (`TB2_NATIVE_VALIDATION_R16.md`: 29 cuts at 40 keys); round 15 laboratory (4 cuts at 40 keys) |
| 32 slots | round 15 laboratory (0 cuts at 40 keys); checkpoint 8 local matrix (every row) |
| 2 ms / 3 ms / 400 ms; dense MIDI (flood, 16 keys a ms); saturation; STOP | checkpoint 8 local matrix (4 rates × 4 blocks × 8 loads) |

- **Indicative only** (shared 2-CPU machine): at 192 kHz with 32-sample blocks (167 µs), the 400 ms row misses 7
  deadlines (worst 307 %) and flood misses 11. With 128-sample blocks, 0 misses.
- The machine's scheduling is in these figures, so no native claim is made. **Native 32 slots and native 192 kHz stay
  open (LIM-118) until Test Build 3.**
- Abrupt termination is still not eliminated universally (LIM-117): keys one sample apart can still force cuts.

### 2.2 Slice-onset false association (row 11; ROUND_16.md s7)

**Question (reviewer):** can `refineSliceOnsets` associate a separate preceding event with the intended hit?

**Method.**
- `scripts/product/twisted_tracker/pb008_r16_slice_false_association.py` runs the product's own `detectSlices` (A)
  and `refineSliceOnsets` (B): `Source/engine/Slicer.cpp` at `d1067b2`, built read-only into `slicer_points_r16`.
- **Material:** DSP-Lab's own synthetic breaks, with every true onset known to the sample. The generator is
  independent of the product's study. There are seven patterns:
  - ride wash;
  - kick tail;
  - ghost notes;
  - flams and a 32nd roll;
  - a separate quiet hat 8–15 ms before each hit;
  - a stick tick 3–5 ms before the body;
  - room tail.
- **Conditions:** 170 and 87 BPM; 44.1, 48 and 96 kHz; noise floors −90, −60 and −45 dBFS; stereo; sensitivity 0.5
  (default) and 0.8. That is 126 files and 252 runs.
- A Python port of B reproduces the product's B exactly on all 252 runs (0 mismatches). B2 and B3 are DSP-Lab
  revisions built on that port.
- **Thresholds were stated before the run.** **B3 is post hoc** (added after the trial).
- Result: `results/product/twisted_tracker_r16/slice_false_association.json` (clean tree `01c4ea6`).

**Results at the default sensitivity 0.5** (1143 matched points):

| | A detect | B refine | B2 (cap 5 ms, rise test) | B3 (valley walk, post hoc) |
|---|---|---|---|---|
| Median error, ms (negative = early) | −4.4 | −4.8 | −4.6 | −4.5 |
| Late > 1 ms (inside the hit) | 47 | 34 | 40 | 46 |
| Late points fixed (to within ±1 ms) | — | 6 | 4 | 1 |
| **False moves**: a point already at or before its onset moved ≥ 2 ms further back | — | **249** | 60 | 36 |
| Largest false move | — | **19.8 ms** | 5.2 ms | 9.7 ms |
| Points > 5 ms early | 359 | **498** | 426 | 396 |
| Points whose slice carries > −20 dB of earlier material before its onset | 181 | **267** | 207 | 194 |

**Where B's false moves come from** (sensitivity 0.5):
- ride wash: 41 of 132 points;
- room: 33 of 138;
- kick tail: 48 of 132;
- the separate quiet hat: 30 of 152;
- flams: 30 of 189.

**Where B helps:** the two-stage hits, where hits losing more than 10 % of their attack go from 5 to 0. B2 and B3 do
not help there (5 and 5).

**At sensitivity 0.8:** B fixes 43 of 199 late points, but makes 217 false moves.

**Findings:**
1. **Yes, verified.** In its round 15 form, `refineSliceOnsets` moves points that were already at or before their
   onset back into a separate preceding event: a cymbal or ride wash, a room tail, a kick's low end, a separate quiet
   hat. It does so in 249 of 1143 matched points at the default sensitivity, by up to 19.8 ms. This is independent
   confirmation of the product's checkpoint 8 finding (amen-style median −3.4 → −6.7 ms), on material the product did
   not use.
2. On this material, B **fixes few late points**: 6 at 0.5 and 43 at 0.8. It **makes about 40 times (0.5) and 5 times
   (0.8) as many false moves**.
3. **The trade-off is structural (inferred).** A stick tick 3–5 ms before the body is part of the hit. A quiet hat
   8–15 ms before it is a separate event. A level-only rule cannot tell them apart:
   - B fixes the tick and falls for the hat and the washes;
   - the rise-gated B2 and B3 avoid most false moves but leave the tick.
4. **Recommendation (engineering, for the reviewer and then L2):**
   - Do not integrate B as it stands. Keep `refineSliceOnsets` test-only.
   - If any refinement is pursued, B2 (5 ms cap, rise test) is the conservative candidate. It does not fix two-stage
     hits.
   - A two-stage fix needs a separate, explicitly limited rule (bridge a gap of at most about 5 ms to a transient
     within about 12 dB of the hit). That rule needs its own false-association test against the quiet-hat case.
   - Saved, manual and CHOPPAGE slice points are untouched in every variant.
5. **Side finding, verified (A itself).** `detectSlices` puts points where no event begins, inside low-frequency
   decays: 948 of 2091 points at 0.5. Its 2.5 ms frames see a 50 Hz kick's decay as a ripple of rising and falling
   frames. Together with the quiet-hat case (A's median −11 ms there: it already slices on the quiet hat), this is
   detect's behaviour, not refine's. It is for the product's slicing review and is not a defect claim. No listening
   file was made: the product's checkpoint 8 A/B/reference sets already show the early-point smear. The existing A/B
   pair is kept.

### 2.3 Browser ownership, retirement and saturation (row 13; ROUND_16.md s11)

Product-reported at checkpoint 8 (s6; `Tests/AuditionStudy.cpp`, `evidence/…/audition_study_asan.txt`):
- Ownership:
  - take-over of the tail nearest its end, into one of two quick slots, ending within 1 ms;
  - slots never own a buffer;
  - a 5-entry retire list freed only on the message thread.
- Saturation: switching every 1 ms cuts 998 → **0** fades.
- Retirement and stress: 1 000 switches under AddressSanitizer give 0 NaN, 0 allocations in `processBlock`, and an
  empty list after one reclaim.
- **Checked against the code here (verified by reading `PluginProcessor.cpp:427-505` at `d1067b2`):**
  - The design is DSP-Lab's round 14 one with round 15's revisions (C4 adopts its requirements).
  - The bound holds by construction: two release slots and two quick slots read at most four buffers;
    `kPreviewRetire` = 5 entries.
  - `reclaimPreviewBuffers()` moves the unread entries out under the processor's lock and frees them after it, on the
    calling (message) thread.
  - The fallback, if the list were ever full, ends the fades reading a buffer before its owner frees it.
  - The take-over moves only a pointer, so no slot owns a buffer.
- **Two conditions, for Test Build 3:**
  - the retire list is reclaimed at start, stop, pause and restart, but `reclaimPreviewBuffers()` is **not wired** to
    the browser's timer. Until it is, entries wait for the next transport action (bounded, never lost);
  - under PR-AUD-001 (no lock) the reader scan becomes per-entry reader flags (product note). See the ownership
    design.
- **L4 (3 or 5 ms):** listening decides.

## 3. Product requests (incremental; via the owner, after the reviewer; nothing here changes the product)

| # | Request | For |
|---|---|---|
| P-1 | Add median and p95 to `prv_active_tail_study matrix`, next to mean, p99 and worst | s2 row 4, Test Build 3 native run |
| P-2 | If Diagnostics exposes any study setter, call it inside `withLock`, or make those fields atomic | s2 row 9 |
| P-3 | Run the heritage suite (152) at the Test Build 3 commit with every study off, and report the commit | s2 row 1 |
| P-4 | Wire `reclaimPreviewBuffers()` to the browser timer before production protection is considered (not for Test Build 3 unless approved) | s2 row 13 |
| P-5 | Keep `refineSliceOnsets` test-only. The DSP-Lab evidence above goes to the reviewer and L2 | s2 row 11 |
