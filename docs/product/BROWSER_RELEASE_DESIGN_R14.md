# Sample browser: experimental release design (round 14, TASK.md section 5)

For review. **Nothing here changes production browser behaviour.** This is a design for the Twisted Tracker session,
from a read-only reading of `b3.1/checkpoint-5` (ea44c8c). It is not implemented, built or measured in the product.

## 1. What the browser does today

The browser and the sample editor audition through `PaulaProcessor`'s preview player (`PluginProcessor.cpp` 354-431).
It is separate from the sequencer's `Player` voices:
- one playhead (`prevPos`, linear interpolation, `previewGain` 0.8), reading a `PreviewAudio` buffer (float, mono or
  stereo, at the file's own rate);
- `startPreview` swaps in a new buffer under a spin lock and returns the old one, so it is freed on the message thread;
- `stopPreview`, `pausePreview` and `restartPreview` change the playhead under the same lock.

**Every transition is a hard cut today:**

| Action | Today |
|---|---|
| Stop | the buffer is swapped out: the sound stops at once |
| Pause | `prevPlaying = false`: stops at once |
| Switching sample (AUTO PLAY, arrow keys) | the new buffer replaces the old at once |
| Restart, a new audition position | the playhead jumps |
| Natural end | stops at `prevEnd`, whatever the last value is |

These are the same edges PB-008 measures in the sequencer.

## 2. Design

**A. Release tails for the preview.** Two preallocated preview tails, each holding:
- a playhead;
- a raw pointer to the buffer it reads;
- a fade counter.

On stop, pause, switch, restart or a new position:
1. The sounding playhead moves into a free tail and fades from where it is (raised cosine, R ms).
2. Whatever was asked for starts at once on the main playhead: at its first sample, at full level, with no fade-in.
3. No action waits for a fade. Nothing is delayed.

**B. Natural end.** The sequencer's end guard rule (product test 08, section 3) applies to the playhead:
- output time;
- only when the end's value or slope trips `edge`;
- no guard below 4 x its length;
- never on a loop (the editor's looped audition).

**C. Rapid navigation.**
- If both tails are busy, the older one finishes over at most 1 ms (raised cosine), the same rule as the sequencer
  take-over.
- Key repeat on the arrow keys is 20-50 ms. With a 3-5 ms release one tail is normally enough; the second covers taps
  faster than the release.
- A switch is a pointer swap and a counter. Decoding the next file stays on the message thread as today, so an audition
  starts no later than it does now.

**D. Buffer lifetime.** This is the part that needs care. Today `startPreview` hands the old buffer back to be freed at
once. A tail still reading it would then read freed memory.
- The old `unique_ptr<PreviewAudio>` goes into a fixed retire list owned by the processor (3 entries: 2 tails + 1) on
  the message thread, not to the caller.
- Each entry has an atomic "in use by tail k" flag. The audio thread clears it when that tail's fade ends: no
  allocation, no free, no lock on the audio thread.
- The message thread frees the entries whose flags are clear. It does this at the next `startPreview` / `stopPreview`
  and on the browser's existing UI timer. A buffer therefore outlives its audition by the release plus at most one
  timer period (tens of milliseconds), and then goes. Nothing is kept longer than that.
- If the list is full (the timer has not run), the message thread frees what it can and drops the tail of the oldest
  entry first: a 1 ms take-over, never a free under a running tail.
- The existing spin lock still guards only the pointer swaps, as today. The audio thread holds the buffer pointers for
  the duration of one block.

**E. Heritage.** The browser is not a heritage path. It plays the file, not an Amiga or Akai model. The release can
therefore be on by default once approved, unlike the sequencer's heritage models.

## 3. 3 ms or 5 ms

From round 13's 1 234-event release study (`results/product/twisted_tracker/2026-12-09_pb008_round13/release_summary.json`).
It uses the same raised cosine on the same material. **No new experiment:** the browser's cases are the study's
note-off (stop, pause) and retrigger (switch, restart, new position) events.

| Measure | 3 ms | 5 ms |
|---|---|---|
| Stop/pause (204 note-off events): energy added above 5 kHz, worst | -71 dB | -79 dB |
| The same, sub note-offs, median | -78 dB | -84 dB |
| Pass with round 13's provisional -60 dB floor | all | all |
| Switch to another sound (204 events, kick incoming): overlap peak re the louder sound, worst | +4.3 dB | +4.5 dB |
| Restart the same sound (204 events): overlap peak, worst | +4.8 dB | +5.5 dB |
| How long the old sound overlaps the new one | 3 ms | 5 ms |

- On these measures **5 ms** removes the stop residue of a sub 6-8 dB further. It costs 0.2-0.7 dB more overlap on a
  switch, and the overlap lasts 2 ms longer.
- The browser has no beat to keep, and an audition is usually one sound at a time, so the overlap matters less there
  than in the sequencer.
- **Engineering's provisional preference for the browser is therefore 5 ms, with 3 ms as the alternative** if one
  length across the browser and the sequencer is wanted. Listening decides. Neither threshold is binding (the -60 dB
  floor is provisional).

## 4. What the product session would need to test

1. Stop, pause, switch, restart and seek on a sub ending at a crest and a break mid-hit: the end step re the note
   (expect about -70 dB or better, as above).
2. A new audition's first sample is identical with and without the release: no delay and no fade-in. Bit-compare the
   first block.
3. Address sanitizer, and a stress run: 1 000 switches at 1 ms intervals. No read after free, no allocation on the
   audio thread, and the retire list returns to empty within one timer period.
4. With the release off, the browser output is bit-identical to today.

## 5. Not covered

Measured in the product: nothing; this is a design. The CHORDS page and the sample editor's own preview paths share
`startPreview`, so they would inherit the design; their own stop paths have not been reviewed.
