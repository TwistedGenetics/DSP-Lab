# Product test 08: PB-008 round 14 (the slice-point flam, the end guard inside the engine, active tails under saturation and at worst-case cost) (2026-12-10)

Under the round 14 instructions (TASK.md sections 2-4, 6). Product: Twisted Tracker, **read only, not modified**:
`b3.1/checkpoint-5` (ea44c8c), whose `Source/` and `third_party/` are identical to checkpoint 4 (b20bb52, product test 07).
Built out of tree by this directory's drivers (Linux x64, GCC 13, Release). Candidates are DSP-Lab diffs applied to
scratch copies. No product build was requested and no product CI was triggered. **The assistant cannot listen**:
nothing here says what is audible. Material: Sonic Pi's CC0 samples (33a17f5, round 13's 15 files, hashes re-verified),
used locally, never committed.

## 1. Summary

| Question (TASK.md) | Finding | Status |
|---|---|---|
| The slice-point flam (s2) | **Mostly an artefact of where round 13 put its slice points.** With the product's own slicer, 90 % of re-chops change the peak by 0.0 dB at every length, and no next hit starts inside a 2 ms release. The worst 5 % remain: slice points the product places inside a hit | Listening set of the worst cases |
| Is it musically significant? | Not established. It happens only with PLAY THRU, 9xx or whole-loop retriggers; the default slice playback cannot produce it. No adaptive algorithm is justified | Listening decides |
| End guard inside the engine (s3) | **Implemented** (`end_guard_candidate.diff`): output time, after the 8/12-bit conversion, read each sample at the voice's current speed. Bit-identical when off (310 of 310 renders). Holds -49 to -54 dB under slides, vibrato and arpeggio | Experimental |
| Guard at slice ends | **It would change 117 of 159 seamless in-order slice joints.** Off by default in the candidate | Decision for review |
| Quarter-length cap (s3) | The energy change round 13 reported does not happen in the engine: at most -1.4 dB. It still reshapes every blip shorter than 8 ms. **Proposed instead: no guard below 4 x the guard length** | Decision for review |
| Saturation of the 24 quick slots (s4) | **Cuts do happen**: with 400 ms fades and Mxx on more than 12 tracks (sequencer alone), or 17+ keys on the same tick as 16 tracks, or 33+ simultaneous keys. **32 slots remove every sequencer-only case** | Revised candidate `tail_active_candidate_r14.diff` |
| Worst-case cost (s4) | Saturated: up to 84 extra voice renders a sample. Candidate 33 % of real time in its worst 256-sample block at 48 kHz (study off: 11 %), 98 % at 192 kHz | Indicative (shared 2-CPU machine) |

## 2. The slice-point flam (TASK.md section 2)

`pb008_r14_flam.py`; results `results/product/twisted_tracker/2026-12-10_pb008_round14/flam.json`.

**When it can happen at all** (product source, read only):
- A slice note plays its region and stops at the next slice point (`Player.cpp` 593-603, 932-957), unless PLAY THRU is
  on. A voice retriggered at the next slice point has then already ended, so no release carries the next hit.
- Checked on the product engine: a slice note alone stops at its slice end. After it there are only 57 samples of
  band-limited step settling, at -38 dB re the slice. With PLAY THRU it plays on.
- So the flam needs PLAY THRU, a 9xx offset, or a whole loop retriggered at a hit.

**Where the slice points are.** Round 13 used DSP-Lab's own detector, which puts the point slightly *inside* the attack
(10 % of the frame's peak). The product's `prv::detectSlices` (run here through the driver `slicer_points.cpp`,
sensitivity 0.5, as the BREAK tools use it) walks back to where the rise starts, then to a zero crossing.
- Of 159 product slice points in the four breaks, the next hit's 1 ms level rises **2 ms or more after the point** at
  122 (median 5 ms).
- At 36 points the rise is **before the point** (median 7 ms, at most 19 ms): the point is late, inside the hit, and the
  slice before it holds the start of the next hit.

**The carried part** (PLAY THRU, the loop cut at slice k+1, DSP-Lab reconstruction as round 13):

| Re-chop (slice k+2 comes in) | 0.5 ms | 1 ms | 2 ms | 3 ms |
|---|---|---|---|---|
| Peak re hard cut, p90, round 13's points (103) | +4.7 | +5.0 | +5.0 | +5.2 |
| Peak re hard cut, p90, the product's points (151) | **0.0** | **0.0** | **0.0** | **0.0** |
| The same, worst | +4.4 | +6.0 | +7.3 | +7.6 |
| Carried energy re the incoming hit, median (product's points) | -28 dB | -25 dB | -21 dB | -20 dB |
| The same, p90 | -19 dB | -14 dB | -9 dB | -7 dB |

- With the product's points, **no next-hit onset (a +6 dB rise) starts within 2 ms of the point**, and 6 of 151 start
  within 3 ms. With round 13's points, 50 of 84 did.
- The carried part starts at the same sample as the incoming hit. It is not a second onset some milliseconds later,
  which is what a drummer's flam is. At most it layers the old sound's next 0.5-3 ms under the new attack.
- **In order** (the same slice comes in): peak p90 0.0 dB up to 2 ms and +2.3 dB at 3 ms, worst +6.0 dB (the first
  milliseconds doubled).
- **A note-off at a slice point** lets the old loop's next milliseconds through with nothing over them. Energy above
  5 kHz that the release adds, re the 10 ms before: median -17 dB at 2 ms, p90 +7 dB, worst +13 dB.
- **The worst cases are the late points.** There, today's hard cut also cuts inside a hit.

**Answer to section 2.** On these measures the flam is small and rare with the product's own slicing. It cannot happen
in the default slice playback, and it is smallest at 0.5 ms. Listening decides whether the worst cases matter. No
adaptive algorithm is proposed.
- If the worst cases do matter, the simplest fix is in the slicer, not the player: place no slice point inside a rise.
  A point found late could step back to the start of the rise it is in. That is a product decision.

**Listening set:** `results/product/twisted_tracker/2026-12-10_pb008_round14/listening/` (four files: hard cut, 0.5, 2
and 3 ms). Rendered by the product's engine with its own release tail. The 16 worst product-sliced events: 8 re-chops,
4 in order, 4 note-offs. See its `LISTENING_GUIDE.md`.

## 3. The end-of-sample guard inside the engine (TASK.md section 3)

**The candidate.** `scripts/product/twisted_tracker/end_guard_candidate.diff` (Player.h/.cpp, 76 lines). It applies to
ea44c8c, alone or on top of the active-tail candidate (both checked with `git apply --check`).
- **Output time.** The distance to the end is the source frames still to play divided by the voice's speed at this
  sample. It is read every output sample, so a slide, vibrato or arpeggio cannot leave the end unfaded.
- **Shape.** Raised cosine over the last G ms of that time. The gain only ever falls, and it is 0 at the end.
- **After the data conversion.** It is a voice gain applied after the 8/12-bit conversion. The sample data is never
  touched. Real Paula and Akai volume also act after quantisation.
- **Decided once**, when the window opens. It applies if the end frame's value or slope trips `edge` (-60 dBFS, or a step
  of -40 dBFS, either channel). It never applies to a looping voice.
- **Forwards and backwards:** at END or the data's end; at START when reversed.
- **A slice or selection region that ends inside the sample** is guarded only with a separate switch, off by default
  (see below).
- **Very short notes:** no guard below 4 x G (the proposed rule; round 13's quarter cap is the alternative).
- Study control `setEndGuardStudy`; with G = 0 (the default) nothing runs. Tails inherit it.

`pb008_r14_guard.py`: 310 single notes (five models, C-1 to C-5, slides, vibrato, arpeggio, reverse, START/END, loops,
real decayed samples), plus short samples, stereo and slices. Results: `guard.json`. Measures as round 13.

**Bit identity:** guard build, guard off, against the unmodified product: **310 of 310 renders identical**.

Click at the end re the note (dB; today / 1 ms / 2 ms):

| Case | CLEAN stepped | CLEAN linear | S950 12-bit | S1000 | A500 8-bit |
|---|---|---|---|---|---|
| Sub ending at a crest, C-1 | -8 / -39 / -51 | -7 / -39 / -51 | -5 / -36 / -49 | -7 / -39 / -50 | -10 / -34 / -25 |
| The same, C-3 | -6 / -38 / -51 | -6 / -38 / -50 | -6 / -38 / -51 | -6 / -38 / -50 | -9 / gone / gone |
| The same, C-5 | -6 / -40 / -49 | -5 / -40 / -49 | -6 / -40 / -50 | -6 / -40 / -49 | -8 / gone / gone |
| C-3, portamento up 1-20 | -6 / -40 / -50 | -6 / -40 / -49 | -6 / -40 / -50 | -6 / -40 / -49 | -9 / gone / gone |
| C-3, portamento down 2-04 | -6 / -38 / -50 | -6 / -38 / -50 | -6 / -38 / -51 | -6 / -38 / -50 | -9 / gone / gone |
| C-3, vibrato 4-46 and 4-FF | -6 / -38 / -51 | -6 / -38 / -50 | -6 / -38 / -51 | -6 / -38 / -50 | -9 / gone / gone |
| C-3, arpeggio 0-7C | -6 / -38 / -51 | -6 / -38 / -50 | -6 / -38 / -51 | -6 / -38 / -50 | -9 / gone / gone |
| 1 kHz ending at zero (steep), C-3 | -15 / -26 / -39 | -14 / -26 / -39 | -14 / -26 / -39 | -14 / -26 / -39 | -16 / -25 / -28 |
| Reversed sub ending at a crest, C-3 | -6 / -38 / -51 | -6 / -38 / -50 | -6 / -38 / -51 | -6 / -38 / -50 | -9 / gone / gone |
| Break, END inside a hit, C-3 | -10 / gone / gone | -10 / gone / gone | -10 / gone / gone | -10 / gone / gone | -13 / -32 / -21 |

"Gone": no energy above the band beyond the sound carrying on. The 1 kHz rows above C-3 are not measurable with a 2 kHz
band.

- **Moving pitch.** Slides, vibrato (slow and deep-fast) and arpeggio give the same figures as a constant pitch. Round
  13's main gap is closed.
- **Low pitch.** At C-1, -49 to -51 dB. Round 13's faded copies left -25 dB there: the copy fades in steps of source
  frames, while the engine changes the gain every output sample.
- **8- and 12-bit order.** S950 equals the 16-bit models, so scaling after the 12-bit conversion leaves nothing of the
  data's quantisation at the end. A500 is limited at C-1 and C-2 (-25 to -34 dB) and clean from C-3. A500 is a heritage
  model, where the guard stays off by default.
- **Band-limited step settling.** Energy after the end re the note: CLEAN stepped -24 → -88 dB, CLEAN linear -28 →
  -111 dB. In S950 (-23 → -35 dB) and A500 (-24 → -30 dB) the model's output filter tail remains.
- **Clean endings are not touched.** A sub ending gently at zero, and the real kick, snare, cymbal and bass: never
  guarded in the 16- and 12-bit models (0 guards). Looped notes: never. The exception is A500: the 8-bit residue of a
  decayed kick or bass (1 LSB, -42 dBFS) trips `edge` and is faded. Changed energy -38 to -57 dB.
- **What the guard changes when it acts:** -20 to -33 dB of the note's energy (the last G ms).

**Stereo** (CLEAN, full separation): one channel ending at a crest, the other at zero.
- The crest channel: -4.4 → -44.8 dB, and -1.4 → -38.2 dB with the channels swapped.
- The guard is one voice gain, so the clean channel is faded too: changed energy -40 dB re that channel. A per-channel
  guard would avoid this at the cost of a second decision. Not proposed.

**Very short samples** (CLEAN, 2 ms guard). End step re the peak, and the change in the note's energy:

| Sample | Today | Quarter cap (round 13) | No guard below 4 x G (proposed) |
|---|---|---|---|
| 1 kHz ending at a crest, 0.5 / 1 / 2 / 3 ms | -5 dB | -13 / -19 / -20 / -24 dB, energy -0.7 to -1.4 dB | unchanged |
| The same, 5 / 8 ms | -5 dB | -32 / -39 dB, -0.7 dB | unchanged |
| The same, 12 / 20 ms | -5 dB | -39 dB, -0.3 to -0.5 dB | -39 dB, -0.3 to -0.5 dB |
| Decaying noise tick, 0.5 to 8 ms | -2 to -15 dB | -2 to -35 dB, -0.1 dB | unchanged |

- Round 13's "-8.4 dB energy change" came from faded copies and a different measure (the energy of the difference). In
  the engine the loudness change is at most 1.4 dB. It does not happen as reported.
- The cap still reshapes the ending of every sample shorter than 4 G. For a 0.5-3 ms sample the ending is most of the
  sound.
- **Proposal: no guard below 4 x G** (below 8 ms at G = 2). Very short sounds stay exactly as today; at 1 ms, the limit
  is 4 ms. Both rules are in the candidate (`shortRule`). Listening decides.

**Slice ends, played in order** (TASK.md: "do not alter clean endings unnecessarily"):
- In the default region mode, slices played back to back join seamlessly today: the old voice stops exactly where the
  next slice starts.
- A guard on slice ends would fade the old slice's last G ms just before every joint whose end trips `edge`. That is
  117 of 159 joints, because a break's end is rarely below -60 dBFS.
- The dip over the guarded part: median -3.1 dB, worst -9.3 dB. Energy above 5 kHz changed re the music at the joint:
  median -14 dB, worst +7 dB.
- **So the candidate guards slice/region ends only when switched on** (off by default). With the switch off, every slice
  render equals the product's (8 of 8). With it on, a lone slice ending mid-sound goes from -12 to -16 dB to -42 to
  -46 dB.
- To guard gapped slices without touching joints, the player would have to know that the next note on the track starts
  exactly at the end. That is a look-ahead into the pattern; not proposed without evidence that it is needed.

## 4. Active tails (TASK.md section 4)

**Source review of `tail_active_candidate.diff`** (round 13), against ea44c8c:
- Retained as required: preallocated tail and quick storage; busy masks; the same visiting order as today (ascending
  slot), so it is bit-identical when nothing is taken over; key-voice take-over; a 1 ms bounded take-over fade; no
  allocation and no lock on the audio thread (fixed arrays, `std::swap` of fixed channels).
- **Defect.** The "every quick slot busy" test `(1u << kQuickTails) - 1u` is undefined behaviour at kQuickTails = 32,
  which the candidate's own `static_assert` allows. Fixed in `tail_active_candidate_r14.diff`.
- **`Player::stop()` cuts the 16 sequencer voices dead and leaves the tails running.** Today's behaviour, outside the
  candidate. For the product: see the handover.
- A muted track's tails still render (they are not mixed): cost only.

**When do the 24 quick slots fill?** `pb008_r14_tail_worst.py` part A. The candidate is compared with the same build at
32 slots (the masks' limit): the difference between the two is exactly what the cuts change. Sustained looped sub, CLEAN,
48 kHz; results in `tail_worst.json`.
- A tail is taken over only when its voice is interrupted while both of its tails sound.
- Tempo is 32-255, so a sequencer track is interrupted at most once a tick (9.8 ms), plus an Mxx-moved note.
- **Anti-click use (2-3 ms tails): the sequencer never takes over.** A tail ends before the next tick.

| Circumstance | Take-overs | Cuts at 24 | Cuts at 32 | Largest step re the mix, 24 / 32 |
|---|---|---|---|---|
| Simultaneous key notes (MIDI chord), 4 key voices: 32 at once | 24 | 0 | 0 | |
| The same: 40 / 48 / 64 at once | 32 / 40 / 56 | 8 / 16 / 32 | 0 / 8 / 24 | -9.9 / -8.2 dB (the chord's own attack) |
| 64 key notes, one every sample | 56 | 32 | 24 | -21.6 / -21.6 dB |
| 64 key notes, one every 2, 12 or 48 samples | up to 56 | 0 | 0 | |
| Keys at 20 a second, 400 ms tails | 0 | 0 | 0 | |
| 16 tracks retriggered every tick, 400 ms tails | 944 | 0 | 0 | |
| The same plus a 16-key chord on a tick | 952 | 0 | 0 | |
| The same plus a 17 / 20 / 24-key chord | 953 / 956 / 960 | 1 / 4 / 8 | 0 | -27.7 / -15.1 / -8.9 dB against -27 dB |
| 16 tracks, 400 ms tails, Mxx (MFF) on every other line | 960 | **240** | **0** | **-9.7 dB against -28.5 dB** |

- **Abrupt tail termination has not been eliminated universally.** With 24 slots it still happens:
  - from the sequencer alone: long creative fades on more than 12 tracks, with an Mxx-moved note within 1 ms of the
    next line's note;
  - with a chord of 17 or more keys on a tick where all 16 tracks take over;
  - with 33 or more simultaneous keys (41 or more within 1 ms).
- **With 32 slots no sequencer-only case cuts.** 32 is 2 x 16 tracks, the most take-overs the sequencer can make within
  1 ms. Only key floods remain: 41 or more simultaneous key notes. DIN MIDI cannot deliver them (one note-on takes
  about 1 ms on the wire), but USB MIDI, a host or a MIDI file can.
- **Revised candidate:** `tail_active_candidate_r14.diff` (32 slots and a safe full mask). It applies to ea44c8c.

**Worst-case cost** (part B). Per-block wall time of `Player::render`:
- every block of a 1 s render, three interleaved repeats, the minimum over the repeats kept for each block;
- 16 tracks plus 4 keys, CLEAN;
- "worst" is the slowest block of at least half the largest size, re its own real-time duration.

The machine is shared (load 0.45 to 0.80 during the run, 2 CPUs), not the product's real-time thread under a host.

| Rate / largest block, load | Study off (worst, mean) | Product's study today | Candidate | Candidate + end guard |
|---|---|---|---|---|
| 48 kHz / 256, idle (20 voices, none retriggered) | 7 %, 5.2 % | 8 %, 5.4 % | 9 %, 5.2 % | 9 %, 5.4 % |
| 48 kHz / 256, 2 ms tails every tick | 7 %, 5.4 % | 8 %, 6.8 % | 9 %, 6.7 % | 10 %, 7.0 % |
| 48 kHz / 256, 400 ms tails (40 busy) | 7 %, 5.5 % | 17 %, 15.5 % | 18 %, 16.3 % | 19 %, 17.1 % |
| 48 kHz / 256, saturated (+ 32-key chords) | 11 %, 9.6 % | 21 %, 19.7 % | **33 %, 29.6 %** | 37 %, 31.2 % |
| 96 kHz / 64, saturated | 29 %, 12.6 % | 42 %, 28.9 % | **71 %, 39.5 %** | 75 %, 41.0 % |
| 192 kHz / 256, 400 ms tails | 21 %, 13.7 % | 51 %, 43.5 % | 65 %, 47.2 % | 67 %, 49.7 % |
| 192 kHz / 256, saturated | 28 %, 17.9 % | 56 %, 47.9 % | **98 %, 60.8 %** | 102 %, 63.9 % |
| 192 kHz / 16, saturated (p99 instead of worst) | 19 %, 18.5 % | 50 %, 48.2 % | **105 %, 60.6 %** | 106 %, 62.7 % |

- **Under saturation the candidate costs more than today's study.** It renders 24 take-over fades where today's study
  cuts the tails dead. That is the price of not cutting.
- **Bound:** 20 voices + 40 tails + 24 quick = 84 sample-voice renders a sample (92 with 32 slots), against 20 with the
  study off.
- The idle overhead stays removed: within the noise of the study being off, as round 13 found.
- At 16-sample blocks and 192 kHz, single blocks exceed 100 % even with the study off. That is the fixed cost of a
  render call on this machine, so p99 is given there instead.
- The end guard adds 1 to 4 points.
- **Not measured here:** native macOS ARM64 and Windows x64, and the product's own thread under a host. They belong to
  the product's next scheduled build.

## 5. Limitations

- **Listening.** Nothing is validated by listening. The `edge` thresholds, the guard length and the short-sample rule
  are provisional.
- **Material.** CC0 library breaks, not the owner's. There is still no Ableton comparison.
- **The flam reconstruction** is DSP-Lab's. The listening set is the product's own render.
- **Guard.** Measured in the product engine at 48 kHz with an instrument at 48 kHz; tables and phrases not exercised;
  CLEAN only for short samples, stereo and slices.
- **Tails.** CLEAN only; the cost is wall time on a shared 2-CPU machine (indicative). Saturation was exercised with key
  events and Mxx, not with phrases or tables.

## 6. Reproduce

```
cmake -S scripts/product/twisted_tracker -B /tmp/tt_base -DR=<product at ea44c8c> -DREHIT_STUDY=ON -DTAILFIT_STUDY=ON -DTAIL_STUDY=ON -DCMAKE_BUILD_TYPE=Release
make -C /tmp/tt_base scenario_render slicer_points
# candidates: copy Source/ and third_party/, git apply end_guard_candidate.diff and/or tail_active_candidate[_r14].diff,
# configure the same way with -DGUARD_STUDY=ON for the guard
python scripts/product/twisted_tracker/pb008_r14_flam.py   <CC0 dir> /tmp/tt_base/slicer_points flam.json --engine /tmp/tt_base/scenario_render
python scripts/product/twisted_tracker/pb008_r14_flam_listening.py /tmp/tt_base/scenario_render <CC0 dir> flam_rows.json <out> <work>   # TT_SLICER=<slicer_points>
python scripts/product/twisted_tracker/pb008_r14_guard.py  <guard scenario_render> /tmp/tt_base/scenario_render <CC0 dir> <work> guard.json <slicer_points>
python scripts/product/twisted_tracker/pb008_r14_tail_worst.py /tmp/tt_base/scenario_render <cand> <cand q32> <cand+guard> <work> tail_worst.json 3
```

CPython 3.13, NumPy 2.5.3, SciPy 1.18.1, GCC 13. Tests: `tests/analytic/test_product_pb008_r14_tools.py`
(LAB-PB008-R14-01..08). In `flam.json`, the part-2 figures (in-order joints, placement and joint HF) are in
`inorder_joints`, `placement` and `joint_hf_G1`/`joint_hf_G2`.
