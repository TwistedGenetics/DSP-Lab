# Product test 09: Twisted Tracker checkpoint 6 reviewed; the round 15 candidate (PB-008, STOP, tails, guard, slices, browser)

Round 15 (TASK.md sections 2-6), 10 December 2026. Product: Twisted Tracker `b3.1/checkpoint-6`, code `c4ec656` (the
branch head `73d917f` adds documents only; `git diff c4ec656 HEAD -- Source Tests CMakeLists.txt` is empty), **read
only and unchanged**. Everything below is a DSP-Lab diff on a scratch copy, or a DSP-Lab reference model. No product
build was requested. Nothing here is approved; nothing is a default; heritage behaviour is unchanged.

Labels: **verified** (measured here, or read in the product's code), **inferred**, **unknown**. Every number comes from
`results/product/twisted_tracker/2026-12-10_pb008_round15/` (section 10).

## 1. Checkpoint 6 reviewed

| Checkpoint 6 item | DSP-Lab finding |
|---|---|
| Round 13's active-tail candidate integrated test-only (24 quick slots) | Verified by reading: as given, plus `skipUnsounded` and `stopAtOnset`. Round 14's 32 slots and the full-mask fix are **not** in it (the expression `(1u << kQuickTails) - 1u` is undefined at 32). The round 15 candidate adds them (section 2) |
| `skipUnsounded` | **Supported, and verified independently:** with it, a burst of N keys at one sample renders bit-identically to the study switched off, for every N from 1 to 64, on a kick and a sub (section 3). A voice that has rendered nothing leaves no tail |
| `stopAtOnset` | Rarely acts on real slice points: on four CC0 breaks it changes the median ghost not at all and only lowers the worst case (section 5). Its rule needs a 12 dB rise over the millisecond before the cut. Keep study-only |
| MIDI bursts | Reproduced: without `skipUnsounded`, bursts stack (here up to +14.3 dB re one key against +12.0 dB with the study off; checkpoint 6 measured +21.9 to +23.6 dB on its own material and window) |
| Pre-roll (proposed) | Compared on four breaks (section 5): it removes the ghost only when the slice points are right, costs the old slice's last R ms, and needs lookahead (sequenced notes only). **Not recommended before the slicer is corrected** |
| In-engine natural termination (`setEndGuardStudy`) | Checkpoint 6's own guard reproduces round 14's reference values: 310 of 310 renders bit-identical with the guard off; 294 of 310 rows within 1 dB; the 16 others are A500 cases on the edge of round 14's measure (it reports "no excess" below the sound's own 8-bit noise) and reversed C-1 crests 1-2 dB better (section 7). **One difference:** checkpoint 6 guards slice/selection region ends always, which round 14 measured to dip 117 of 159 seamless joints. The candidate makes it a switch, off by default |
| Browser audition study (two slots, a cut when both are busy) | Reproduced by DSP-Lab's independent model to the event: switching every 2 ms, 3 ms cuts none and 5 ms cuts all but the first two (the product measured 498 of 500) (section 8) |
| **New defect (study-only), found here** | **A project loaded while a tail sounds plays the new song's data.** Tails index the current song's instruments; `loadSong` and `exchangeSong` call `stop()` and swap the song under the same pointer, and nothing clears the tails. Measured: with 400 ms tails the new song's audio is heard after the load at +8.0 dB re the note (97 % of it the new song's tone); with 2 ms tails, -25.8 dB. Reads stay in bounds (positions are clamped), so it is wrong sound, not a memory error. The app is unaffected (the study is off). Candidate: `setSong` drops every tail (regression test LAB-PB008-R15-11) |

## 2. The round 15 candidate (`scripts/product/twisted_tracker/round15_candidate.diff`)

Against `c4ec656`; `git apply --check` clean; `-Wall -Wextra` gives no warning in the changed files. Every change is
off unless a study hook sets it, and the app never does.

| Change | Why |
|---|---|
| 32 quick take-over slots, the full-mask test that never shifts by 32 | Round 14 (s4 of TASK.md round 15), on top of checkpoint 6's newer changes, which are kept (`skipUnsounded`, `stopAtOnset`, busy masks, safe mask, order, fixed storage, key-voice take-over) |
| `tailStats()`: stolen, cut, shortened, guards, STOP releases, peak quick slots, peak tails, published once a block in relaxed atomics; `resetTailStats()` | Saturation counters for Diagnostics, readable from the message thread without a lock or a data race (s4). Seven relaxed stores a block |
| `setEndGuardStudyOptions(regionEnds, shortRule)`: region ends off by default; short rule 0 = checkpoint 6's quarter cap (default), 1 = no guard under 4 G (round 14) | The retained rules of s3, and evaluation of the < 4 G exclusion |
| `setStopReleaseStudy(ms, heritageToo)` | STOP (s6, section 4) |
| `setSong` drops every tail | The defect in section 1 |
| `refineSliceOnsets` (Slicer, not called by the app) | The slicer-correction candidate (s2, section 5) |

**Bit identity (verified, part A of `pb008_r15_engine.py`):** 36 renders (sequencer with STOP, PLAY and a project
replacement; 40 keys; restarts; CLEAN, A500, A500 16-bit, A1200, S950, S1000) are bit-identical to checkpoint 6 with
every new study off, and again with checkpoint 6's tail study on (2 ms, `skipUnsounded`). The guard's 310-render set is
bit-identical with the guard off.

## 3. Bursts and saturation

| N keys at one sample | Study off | Tails 2 ms (checkpoint 6 and candidate) | Tails + `skipUnsounded` |
|---|---|---|---|
| 1-4 | +0 to +12.0 dB | the same | the same, bit-identical to off |
| 16 / 24 / 32 (sub) | +12.0 | +13.7 / +14.3 / +14.3 dB | **bit-identical to off** |
| 40 | +12.0 | +14.3; cuts: 4 with 24 slots, **0 with 32** | bit-identical to off, no tail |
| 64 | +12.0 | cuts: 28 with 24 slots, 20 with 32 | bit-identical to off, no tail |

- With `skipUnsounded`, simultaneous keys never cut. Keys **one sample apart or more** still can: 64 keys one sample
  apart every 8 ticks over 400 ms creative fades give 568 cuts a second, with all 32 quick slots busy (section 6).
  **Abrupt tail termination is not eliminated universally.**

## 4. STOP (TASK.md s6; PB-008)

**Registered under PB-008:** `Player::stop()` sets the 16 sequencer voices inactive at once, a hard cut on every STOP;
`playSong` / `playBlock` do the same to sounding voices on a restart. Verified by reading and measured (today's rows).

**Candidate:** on STOP (and on a restart over sounding voices) each sounding sample voice ends over a raised-cosine
release in a tail, and every tail already running (a long creative fade included) finishes within that release from the
gain it has. Heritage models only with the heritage switch.

| Requirement | Result (cases C1-C8) |
|---|---|
| Transport stops at once, no added latency | The output before the STOP sample is bit-identical to today in every case |
| No further note starts | A pending EDx or Mxx note never sounds: bit-identical with and without it (C2) |
| Click removed | Sub 55 Hz, worst step re the sound's own: today +36.2 dB; 0.5 ms +13.1; **2 ms +3.0; 3 ms +1.0**. Reese +30.5 → 0.8 / 0.6. Real bass +12.2 → about 0. Break +3.0 → 0.0. High-frequency residue against a 20 ms fade: sub -15.7 → -28.8 / -29.1 dB (C1) |
| Nothing continues | After the release only band-limited settling remains: at most 1.1 × 10⁻⁴ (2 ms), 4.7 × 10⁻⁵ (3 ms). A 400 ms creative fade running at STOP: today it plays on (0.24 peak after STOP) and the voice is cut (step 0.0999); with the study it is silent within 3 ms (3 × 10⁻¹⁰) and no step exceeds the sound's own (0.0045 against 0.0049) (C8) |
| Repeated STOP | Three STOPs within 2 ms, or two in one block: bit-identical to one (C3) |
| Immediate STOP/PLAY, restart | PLAY 0, 1, 48, 240 or 960 samples after STOP, and PLAY over a playing song: the new playback is untouched outside the release window (largest difference 1.4 × 10⁻⁵, the tail's settling) (C4) |
| Project replacement | With the candidate nothing at all follows a load (tails dropped), with or without the STOP study (C5) |
| Heritage unchanged when off | A500, A1200, A4000, S950, S1000 with the study on and the heritage switch off: bit-identical (C6) |
| Saturation at STOP | 16 tracks with 400 ms fades: 16 take-overs, 0 cuts, 16 of 32 quick slots (C7) |
| Effects tails | `stop()`'s effect lines (`endThrows`, the feedback ride) are not touched by the diff (verified by reading; the driver has no effects, so not measured) |

**A defect in the candidate's first version, found and fixed before publishing:** the release ran after `stop()` had
reset the tracks' band-limited channels, so in stepped (band-limited) models the tail started from silence (the output
fell from -0.0741 to -0.0003 for a sample and stepped back). The release now runs first. Regression test
LAB-PB008-R15-12.

**Length:** the same as the approved anti-click release (2 ms primary, 3 ms alternative); no separate decision.

## 5. Late slice points: correct the slicer, or add playback complexity? (TASK.md s2)

**Mechanism (verified in `Slicer.cpp`):** detection works on 2.5 ms frames and walks back while each earlier frame is
more than 1 dB quieter. On a two-stage hit the walk stops in the dip after the first burst, so the point lands inside
the hit.

**Candidate:** `refineSliceOnsets` moves such a point back to the start of its rise (the end of the last 0.25 ms block,
at most 20 ms back, more than 20 dB below the hit's peak; then the nearest zero crossing). It only touches **new**
automatic slicing; saved slice points are never moved. The C++ candidate and DSP-Lab's Python reference agree on all
163 points of four CC0 breaks; `detectSlices` itself is unchanged. 80 of 163 points move (median 7.8 ms, at most 17.8 ms).
In every moved case the millisecond before the old point is within 20 dB of the hit's peak (median -6.5 dB). 29 match
round 14's "late" class; 50 are two-stage onsets that round 14's rule called "early". **Which of the two is musically
the hit is unknown: listening decides.**

**Re-ordered chops (slice k followed by another slice), 155 joints, the old voice's ghost of hit k+1 re the new hit's
peak (DSP-Lab reconstruction; only the points come from the product):**

| | Product points | Refined points |
|---|---|---|
| Hard stop (today) | **74 joints have a ghost leading the new hit by ≥ 1 ms** (the next hit's start is already inside slice k); p90 +1.4 dB, worst +15.6 dB | **no ghost** |
| Release 2 ms | median -10.1, worst +15.6 | median -16.0, p90 -4.5, worst +12.5, all simultaneous (no lead) |
| Release 2 ms ending at an onset (`stopAtOnset`) | the same as the release | median -16.0, worst +7.0 |
| Pre-roll 2 ms | worst +15.6 (the ghost lies before the pre-roll) | no ghost; costs up to -17.7 dB of the old slice's end |
| New hit's attack missing | 78 slices: median -3.8 dB of their first 20 ms lies before the point | none |
| Gapped slice ends (default playback stops at the point) | end value median -31.6 dB re the slice peak, p90 -9.0; 105 of 159 above -40 dB | median -46.7, p90 -24.4; 58 of 159 |

**Conclusion (inferred from these measurements; listening decides):** correcting the points is preferable to more
playback complexity. In default (region-bound) playback it removes the ghost completely, gives every hit its attack
back, lowers the level at which slices end, and costs nothing at playback. No player-side method (release, `stopAtOnset`,
pre-roll up to 3 ms) removes a ghost that already sits inside the slice. After correction, PLAY THRU / 9xx / whole-loop
retriggers still layer the next hit's first R ms under the new hit (a release property, not a slicer one).
`stopAtOnset` then only trims the worst case. Pre-roll stays unproposed.

**Listening pair (new, product engine, default slice playback, only the points differ):**
`results/product/twisted_tracker/2026-12-10_pb008_round15/listening/pb008_r15_slices_A_product_points.wav` and
`..._B_refined_points.wav` (guide beside them).

## 6. Active tails: cost and the native measurement plan (TASK.md s4)

Indicative only (shared 2-CPU Linux; each block's minimum over 3 repeats; `pb008_r15_cost.py`), candidate with tails,
`skipUnsounded`, the 2 ms guard and the 3 ms STOP study:

| Load | 48 kHz, 256 | 48 kHz, 32 | 192 kHz, 256 | 192 kHz, 32 |
|---|---|---|---|---|
| Study off, every voice sounding | mean 5 % | 5 % | 14 % | 14 % |
| Every tail busy (400 ms fades, 16 take-overs a tick) | 17 % (worst block 19 %) | 17 % (32 %) | 51 % (worst 112 %, 4 blocks missed) | 51 % (7 missed) |
| + 32 keys at one sample every 8 ticks | 24 % | 24 % | 63 % (83 %) | 63 % (81 missed) |
| + 64 keys one sample apart (568 cuts/s) | 45 % | 44 % | 85 % (129 %, 53 missed) | 84 % (413 missed) |

At 192 kHz with every tail busy and key floods, this machine misses deadlines; round 14's 98 % was such a case. **Native
figures decide** whether the headroom is sufficient. The pool stays bounded (92 sample-voice renders a sample) and is not
enlarged.

**Matrix for the next scheduled native build** (no separate build): 44.1, 48, 96 and 192 kHz; blocks 32, 256 and 512;
16 tracks + 4 keys; loads idle, anticlick, long (400 ms), burst, flood, spread, stop; worst block, p99, mean, missed
deadlines (plus the driver's own dropout count), and the `tailStats()` counters. Run `pb008_r15_cost.py` against a
`scenario_render` built on the test build, or the product's own study tool with the same loads.

**Bounded alternatives, only if native figures show too little headroom (not built):**
1. a per-block budget of tail renders: over it, the quietest busy tails move to 1 ms take-overs;
2. long creative fades limited to one per track at a time (a second is taken over at once);
3. take-over slots rendered without band-limited steps (cheaper; changes the take-over's sound slightly);
4. a lower take-over count at 176.4/192 kHz, where 1 ms is 4 times as many samples.
Each would be measured for its sound and its saturation before any proposal.

## 7. The natural termination guard: the remaining cases (TASK.md s3)

| Case | Finding |
|---|---|
| A500 at C-1 / C-2 | **The 8-bit data causes the residue.** With the guard at 2 ms (heritage allowed): A500 8-bit -25.9 / -28.2 dB; the same model with 16-bit data -42.8 / -42.1; linear instead of stepped output changes nothing (-27.0 / -27.7); A1200 -21.6 / -22.5; CLEAN no excess. Inferred: the fade cannot hide the 8-bit staircase's own steps at low pitch. Heritage protection is off by default (policy), so this matters only if it is ever switched on. No fix proposed (changing 8-bit behaviour is heritage) |
| Gapped slice ends | Region ends stay off by default (the candidate's switch); checkpoint 6's study guarded them always. With region ends on, the 8 measured slice ends fall from -11.6 to -15.8 dB end steps to -41 to -46 dB, changing -21 to -24 dB of the slice. Correcting late points lowers where slices end without any guard (section 5) |
| Extremely short percussion | **Explicitly: with the < 4 G rule, every note whose played length is under 4 G is left unprotected**: under 4 ms at G = 1 ms and under 8 ms at G = 2 ms, at the pitch played (a 30 ms sample two octaves up is 7.5 ms). Unprotected 0.5-3 ms crest-ending tones keep an end step of about -5 dB re their peak; the quarter cap reduces it to -12.7 dB for a -1.3 dB energy change. On decaying noise hits of 1-16 ms the end adds nothing measurable above the hit's own high-frequency content |
| Stereo with different endings | One common gain (retained): a channel that already ends cleanly is faded with the clicking one; its energy changes by -40.6 dB re itself (round 14's case, reproduced on checkpoint 6's guard) |
| Band-limited step settling | Removed: CLEAN after-end energy -24.1 → -83.7 dB (C-3) and -23.9 → -78.5 dB (C-1) re the note at 2 ms. S950 -23.4 → -34.9 dB |

The `edge` thresholds stay provisional and are not binding acceptance criteria. G: 1 and 2 ms retained.

## 8. Browser audition: 3 ms against 5 ms in the same improved implementation (TASK.md s5)

DSP-Lab's independent model (`browser_r15_model.py`): checkpoint 6's two-slot design, and round 14's design (two
release slots + 1 ms take-over slots + a retire list), with `skipUnsounded` applied to auditions as well.

| Navigation | Checkpoint 6, 3 ms | Checkpoint 6, 5 ms | Improved (2 take-over slots), 3 ms | Improved, 5 ms |
|---|---|---|---|---|
| A switch every 0.5 / 1 ms | all cut | all cut | **0 cuts** | **0 cuts** |
| Every 2 ms | 0 | all cut (the product: 498 of 500) | 0 | 0 |
| Every 3 ms or slower | 0 | 0 | 0 | 0 |
| Random, 4 ms mean | 16.5 % cut | 34.8 % | 0.5 % | 0.8 % |
| 8 simultaneous preview events | 6 of 8 cut | 6 of 8 | 0 (no fade for an unheard audition) | 0 |
| Most fades sounding at once | 2 | 2 | 4 | 4 |
| Overlap (summed fade gain) at a switch every 2 ms | 1.25 | 1.65 | 1.25 | 1.75 |
| Retire-list entries needed | 3 | 3 | 5 | 5 |
| A buffer freed while read | 0 | 0 | 0 | 0 |

- **With the improved implementation, 5 ms is as robust as 3 ms against cuts.** The choice is then about the stop
  residue (round 13: -84 against -78 dB for 5 and 3 ms) against overlap during fast navigation (1.75 against 1.25):
  for listening.
- Requirements for the product's implementation (design, not built): a take-over moves the fade **with its buffer's
  ownership** into a take-over slot, so it is allowed on the audio thread (checkpoint 6 must refuse a slot that owns a
  buffer there and hard-stops instead); the retire list holds 2 + 2 + 1 = 5 entries; the message thread frees a buffer
  only when no slot reads it; the new audition starts at its event's sample at full level (no added latency); no
  allocation or destruction on the audio thread. The product's NaN-fill test is the read-after-free check.
- Production browser protection stays inactive.

## 9. Validation

- Tests: LAB-PB008-R15-01..13 (10 analytic; 3 render through the engine and are skipped without the two driver
  builds: locally 13 of 13 pass with them). Round 13-14 PB-008 tool tests unchanged (44 pass, 2 skip).
- Driver (`scenario_render.cpp`): new hooks for checkpoint 6's options and the candidate (each used only where the
  product has it), events `y` (PLAY) and `n` (project replacement), a `.stats` file. Round 14's `TT_GUARD` now also
  maps onto checkpoint 6's guard, which is how round 14's 310-render study was re-run on it.

## 10. Reproduce

```
cmake -S scripts/product/twisted_tracker -B /tmp/cp6 -DR=<Paula-s-Revenge at b3.1/checkpoint-6> -DREHIT_STUDY=ON -DTAILFIT_STUDY=ON -DTAIL_STUDY=ON -DCMAKE_BUILD_TYPE=Release
make -C /tmp/cp6 scenario_render slicer_points
# candidate: copy Source/ and third_party/, git apply round15_candidate.diff, configure as above with -DREFINE_STUDY=ON
python scripts/product/twisted_tracker/pb008_r15_engine.py /tmp/cp6/scenario_render <cand>/scenario_render <CC0 dir> <work> engine.json
python scripts/product/twisted_tracker/pb008_r14_guard.py <cand>/scenario_render /tmp/cp6/scenario_render <CC0 dir> <work> guard_cp6_implementation.json <cand>/slicer_points
python scripts/product/twisted_tracker/pb008_r15_slices.py <CC0 dir> <cand>/slicer_points slices.json
python scripts/product/twisted_tracker/pb008_r15_cost.py <cand>/scenario_render <work> cost_indicative.json 3 --quick
python scripts/product/twisted_tracker/browser_r15_model.py browser_model.json
python scripts/product/twisted_tracker/pb008_r15_slice_listening.py /tmp/cp6/scenario_render <cand>/slicer_points <CC0 dir> <work> <out>
DSP_LAB_TT_CP6=/tmp/cp6/scenario_render DSP_LAB_TT_C15=<cand>/scenario_render python -m pytest tests/analytic/test_product_pb008_r15_tools.py
```
CC0 material: Sonic Pi `etc/samples` at `33a17f5` (SHA-256 of `loop_breakbeat.flac` matches rounds 13-14), decoded with
`ffmpeg -ac 1 -ar 48000 -f f32le`; local only, never committed. CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1, g++ (Linux
x64, 2 CPUs, shared).

## 11. Limitations

1. Nothing has been heard. Synthetic material and four CC0 breaks only; no owner samples, no Ableton comparison.
2. One shared 2-CPU Linux machine; no native macOS or Windows figure (the next scheduled build).
3. Tail saturation still cuts (keys one sample apart, about 41+ within 1 ms).
4. The slice study is a reconstruction (the product's tail matched it within -0.6 to +2.5 dB in round 13); its point
   rule is a candidate. Two-stage onsets need listening.
5. The browser comparison is a model, not the product's code; the product's study tool should repeat it with the
   improved design.
6. STOP was not measured with mixer effects (the driver has none); their code path is unchanged by reading.
7. The candidate's Diagnostics lines (the UI text) are the product's to write; the engine part is in the diff.
