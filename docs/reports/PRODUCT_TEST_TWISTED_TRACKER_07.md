# Product test 07: PB-008 round 13 (one release length or several, the end-of-sample guard, active tails and take-over, 808/909 2 ms) (2026-12-09/10)

Under OWNER-030 and the round 13 instructions (TASK.md sections 2-5, 7, 8). Product: Twisted Tracker, **read only, not
modified**. Engine sources: `b3.1/checkpoint-4` (b20bb52), whose `Source/engine` is identical to checkpoint 3 (cc9c6f7,
product test 06). Built out of tree by this directory's drivers; Linux x64, GCC, Release, 48 kHz. No product build was
requested and no product CI was triggered. **The assistant cannot listen**: nothing here says what is audible.

Candidate changes are DSP-Lab diffs applied to a scratch copy of the sources, never to the product repository:
`scripts/product/twisted_tracker/tail_active_candidate.diff` (Player) and `drum_tail_cos_study.diff` (DrumSynth, study
build only). Both apply cleanly to b20bb52 (`git apply --check`).

**Material.** Real CC0 recordings for the first time: Sonic Pi's bundled samples (freesound uploads, CC0 1.0 per Sonic Pi's
LICENSE.md, repository commit 33a17f5): three basses, two long kicks, an open cymbal, two rides, a snare, a kick, a closed
hat and four breakbeat loops (the Amen loops were left out). Used locally, **never committed**; SHA-256 of every file in
`results/product/twisted_tracker/2026-12-09_pb008_round13/release_summary.json`. Plus round 12's synthetic set and pure
sines. Still no owner samples and no Ableton.

## 1. Summary

| Question (TASK.md) | Finding | Status |
|---|---|---|
| One release length for everything? (s2) | **Yes, on these measures: one fixed raised-cosine length of 2 to 3 ms.** Conditional lengths gain nothing on low sounds, and the pitch rules do worse on bass material | Provisional: listening decides 2 or 3 ms |
| Real chopped breaks | **A hard cut clicks on 8 of 107 real slice points and 10 of 107 mid-sound cuts** (synthetic jungle: none). 0.5 ms removes all of them | Corrects round 12's synthetic result |
| The end-of-sample guard (s3) | Works in every playback model, forward and reverse, at START/END offsets. **Use output time, not source frames**, and trigger it on the value **or slope** at the end | Experimental |
| Active tails (s4) | Candidate: busy-mask tracking, a 1 ms take-over fade and key-voice coverage. **Bit-identical to today** when no tail is taken over. Cost: section 5 | Experimental, for the product session |
| Take-over (s4, s7) | Today a tail taken over is cut dead: steps up to **0.099**, three times a plain hard cut's. The candidate's 1 ms fade: **0.0037** (-28 dB) | Experimental |
| Key-voice take-over | Today: -32 dB above 5 kHz re the music. Candidate: -52 dB | Experimental |
| 808/909 2 ms raised cosine (s8) | **No measurable difference from the 3 ms linear correction** (paired medians within 0.2 dB). Single hits identical | Keep the 3 ms; no drum change |

**Listening set (new, real material):** `results/product/twisted_tracker/2026-12-09_pb008_round13/listening/`. Two sets
rendered by the product's engine: CC0 break chops on one track, and a real bass retriggered. Each comes as a hard cut and
0.5, 2 and 3 ms raised cosine. That is eight files plus `LISTENING_GUIDE.md`. They add to round 12's 61 files, which are
kept and not regenerated.

## 2. One length or a conditional length (TASK.md section 2)

`pb008_r13_release.py`: 1 234 events. Each event is an old sound cut at a point of its body (12 cuts per sound), under a
kick, a snare, a hat, its own retrigger, or nothing (a note-off). For the breaks, the cut falls at a detected slice point
and at a point inside the slice, with the next slice incoming. The events are DSP-Lab's reconstruction: the old sound times
the product's fade gain, plus the incoming sound untouched.

**The reconstruction stands for the product on real material.** `pb008_r13_product_check.py` rendered 108 of these events
(six materials) through the product's own tail at 1, 2 and 3 ms. Measured on the product's renders against the
reconstruction:
- energy above 5 kHz: -0.25 to +2.1 dB;
- the product's edge measure: -0.17 to +1.3 dB;
- overlap peak: within 0.5 dB;
- step ratio: within 0.07.

Rules compared:
- fixed lengths 0.25 to 5 ms;
- **pitch2**: 0.5 ms if the old sound's zero-crossing rate is above 200 Hz, else 2 ms. This is the product session's
  suggestion; the zero-crossing rate is what a player could know;
- **pitchk**: a tenth of the old sound's period, clamped to 0.5 to 3 ms;
- **gate2**: a hard cut when the old sound is below -60 dBFS, else 2 ms. This is a cost gate, not a sound rule.

**Click.**
- Round 12's provisional criterion fails pure low tones whatever the length. Its relative measures divide by a near-empty
  band, and a 2 ms fade on a 41 Hz sine has a step ratio above 2.
- Counted here with one added floor (pass also when the energy added above 5 kHz is at least 60 dB below the music):

| Rule | 0 (today) | 0.5 ms | 1 ms | 2 ms | 3 ms | 5 ms | pitch2 | pitchk |
|---|---|---|---|---|---|---|---|---|
| Events passing (of 1 234) | 900 | 1 094 | 1 129 | 1 199 | 1 223 | 1 232 | 1 182 | 1 160 |

- What fails at 2 and 3 ms is sub note-offs and sub retriggers. Energy added above 5 kHz re the note, worst case:
  - sub note-off: -64 dB at 2 ms, -71 dB at 3 ms;
  - sub retrigger: -66 dB at 2 ms, -73 dB at 3 ms.
- **pitch2 and pitchk do worse than a fixed 2 ms on bass material.** Bass note-offs passing (three real basses, the
  synthetic Reese, tones at 110 and 220 Hz):
  - pitch2: 59 of 72;
  - pitchk: 47 of 72;
  - fixed 2 ms: 72 of 72.
- Where the pitch rules fail:
  - most failures are the 110 and 220 Hz tones, where the rules' shorter fade (0.5 to 1 ms) is not enough by this
    criterion;
  - one real bass was misjudged by its zero-crossing rate (675 Hz) and given 0.5 ms;
  - for pitchk, two Reese cuts were too.
- On the three real basses alone the difference is small: 35 of 36 against 36 of 36.
- On sub-bass tones the rules choose 2 to 3 ms anyway, so they equal the fixed length.

**What a longer release costs: overlap.**
- The incoming sound is never touched. Every event's output minus the incoming sound is exactly the old sound times a gain
  that only falls (test LAB-PB008-R13-03).
- What does change is the sum while both sound. Sample peak in the 10 ms after the cut, re the louder of the two sounds
  alone (worst over the events):

| Old sound / incoming | 0.5 ms | 1 ms | 2 ms | 3 ms | 5 ms |
|---|---|---|---|---|---|
| sub / kick | +0.7 | +1.8 | +3.7 | +4.2 | +4.5 |
| bass (real and synthetic) / kick | +0.7 | +1.8 | +3.8 | +4.3 | +4.5 |
| long kick / kick | +0.4 | +1.7 | +3.7 | +4.1 | +4.5 |
| cymbal / kick | 0.0 | +1.1 | +2.5 | +2.8 | +3.6 |
| snare / kick | 0.0 | 0.0 | +0.7 | +1.4 | +3.5 |
| sub / snare | +1.1 | +4.3 | +5.3 | +5.6 | +5.8 |
| sub / hat | +2.3 | +5.0 | +5.8 | +5.9 | +6.0 |

- This agrees with the product's checkpoint-4 synthetic figures. It is the sum of two sounds, and no limiting or fade-in
  may hide it. Overlap is lowest when a drum replaces a drum. It is highest when a loud sustained sound is replaced by a
  quiet transient.
- **pitch2 and pitchk** lower it only where the old sound is bright (cymbal under kick: 0.0 dB against 2.5 dB at a fixed
  2 ms). Under a sub they choose 2 to 3 ms, so the overlap is the same as with a fixed length.

**Real breaks.**

| Hard cut | Slice points (107) | Mid-sound (107) |
|---|---|---|
| Fail | 8 | 10 |

- 0.5 ms or more: every break event passes.
- **At a slice point the release also carries the first milliseconds of the old loop's next hit.** That hit starts exactly
  there. Sample peak in the 10 ms after the cut re today: p90 +4.8 dB at 0.5 ms, +5.2 dB at 3 ms. It is a very short flam
  of the old hit under the new one. Whether it is heard is a listening question.

**Answer to section 2:** on these measures one fixed raised-cosine length serves all the material. There is no case for
classification or adaptive length:
- **2 ms** if the sub edge at about -64 dB re the note is inaudible;
- **3 ms** if it is not;
- the cost is the overlap above, at most about +4 dB when a drum replaces a full-level bass;
- the product session's 0.5 ms keeps kick and snare peaks exactly as today, but treats sub-bass cuts 20 to 30 dB less
  (sub note-off medians above 5 kHz: -50 dB at 0.5 ms, against -72 dB at 2 ms and -78 dB at 3 ms).

The choice between 0.5, 2 and 3 ms is the listening question already set (round 12's B set).

## 3. The natural-termination guard (TASK.md section 3)

`pb008_r13_termination.py`: 2 125 single notes through the product engine.
- Five playback models: CLEAN stepped (band-limited steps), CLEAN linear, S950 (12-bit stepped), S1000 (linear) and A500
  (8-bit, band-limited steps).
- Five pitches (C-1 to C-5), forward and reverse (U01), START/END inside a break, a looped sub, very short samples, and the
  real decayed samples.
- A guard is reproduced by giving the engine a faded **copy** of the sample. The original data is never changed.

**What the product does today** (every model):
- A sample clicks at its end in proportion to its last value. A sub ending at a crest: -4 to -7 dB re the note.
- Reverse is the same: it clicks at the frame where it stops.
- A break with END inside a hit: -7 to -13 dB.
- A 1 kHz tone ending at a zero crossing (last value 0, steep slope): -20 to -33 dB.
- A sub ending at zero: -28 to -51 dB.
- Real samples that have died away: nothing to measure.
- A looped note never terminates (25 of 25 still sounding after 1 s).

**Output time, not source frames.**

| Guard | C-1 | C-2 | C-3 | C-4 | C-5 |
|---|---|---|---|---|---|
| none | -6 | -5 | -5 | -5 | -4 |
| 1 ms, source frames | -27 | -49 | -37 | -22 | **-11** |
| 1 ms, output time | -22 | -37 | -37 | -37 | -38 |
| 2 ms, source frames | -30 | -61 | -49 | -37 | **-22** |
| 2 ms, output time | -25 | -49 | -49 | -52 | -48 |

Sub ending at a crest, CLEAN stepped: the click re the note in dB.
- A fixed number of source frames gets shorter in time as the pitch rises. At C-5, 2 ms of frames lasts 0.5 ms and leaves
  -22 dB.
- An output-time guard holds -37 dB (1 ms) or -48 to -52 dB (2 ms) from C-2 to C-5.
- At C-1 the sub is a 14 Hz wave, and no 1 to 2 ms fade does more than about -25 dB.
- The other models agree within a few dB. A500 is limited by its 8-bit quantisation of the faded copy. A guard inside the
  engine would scale after quantisation and should do better there; that is not reproduced.

**When to apply it.** Three conditions, decided when the note starts:

| Case (C-3) | Click today | `last` (value > -60 dBFS) | `window` (RMS of the guarded part > -60 dBFS) | `edge` (value > -60 dBFS **or** step > -40 dBFS a sample) |
|---|---|---|---|---|
| sub ending at a crest | -5 | yes | yes | yes |
| 1 kHz ending at zero, steep | -23 | **no (misses it)** | yes | yes |
| break, END mid-sound | -9 | yes | yes | yes |
| sub ending at zero (gentle) | -40 | no | **yes (changes it)** | no |
| real bass, died away | - | no | **yes (changes it)** | no |
| real kick, snare, cymbal | - | no | no | no |

- **`edge` is the only one of the three that catches every clicking end in this set and leaves every decayed or gentle end
  unchanged** at C-3.
- Its one miss, over all five pitches: the gentle zero ending at C-4, -34 dB.

**Very short samples.** A 2 ms guard on a 1 ms sample shapes the whole sample:
- it changes it by -4.3 dB of its energy;
- it still leaves -8 to -14 dB at the end.

Capped at a quarter of the note's played length:
- 1 ms sample: no end click left, energy change -8.4 dB;
- 3 ms sample: -26 to -31 dB left, change -10 dB.

**Proposed rule (experimental, for the product session and review):**
- a raised-cosine gain over the last **G ms of output time** before a one-shot voice's end (forward or reverse, and at END
  or a slice end);
- at most a quarter of the note's played length;
- applied only when the end's value or slope is above the `edge` thresholds;
- never to a looping voice;
- a voice gain: the sample data is never touched;
- G is 1 to 2 ms by these data, and listening decides;
- off by default for heritage models.

Not covered: a pitch that moves during the guard (slides, vibrato), the in-engine order in 8- and 12-bit models, and
interpolation other than the product's.

## 4. Active tails, take-over and the key voice (TASK.md sections 4 and 7)

The candidate (`tail_active_candidate.diff`, Player.h/.cpp, about 140 lines):
- **Busy mask.** The 40 tails keep their per-track slots (two a track, as today) and are tracked by a 64-bit mask of the
  busy ones: sounding, or their band-limited step still settling. The render visits only those, in today's order. With
  none busy, the whole study costs one test per sample.
- **Take-over fade.** A tail taken over moves to one of 24 quick slots and fades over 1 ms (raised cosine) from where it
  is. 24 is at least the number of voices, so every voice can hand over at the same sample. Only if all 24 are busy is the
  one nearest its end cut, and that is counted (`tailsCut`).
- **Settling step.** At the end of a take-over fade, its band-limited-step channel is dropped too. Letting it settle would
  put back the level the fade removed. That was found and fixed while testing: a first version left a 0.089 spike.
- **Key voices.** A key voice taken over by a new key goes to a tail like a sequencer voice. This was not covered before.
- **Unchanged.** No allocation and no lock. The pool is fixed in size. With the study off, nothing runs.

**Identity:**
- study off: bit-identical to today;
- study on at 2 ms with no take-over: bit-identical too (max abs difference 0.0).

**Take-over with long fades** (the PF-007 case). Four tracks, a note every line at 9.8 ms, 1 624 take-overs. Largest step
at a note:

| Fade | Today, looped sub | Candidate, looped sub | Today, decaying hit | Candidate, decaying hit |
|---|---|---|---|---|
| 30 ms | 0.027 | 0.0011 | 0.018 | 0.0031 |
| 100 ms | 0.090 | 0.0034 | 0.062 | 0.0041 |
| 400 ms | **0.099** | **0.0037** | 0.068 | 0.0042 |

- For comparison, the same notes with no tail at all (hard cut): 0.032 and 0.061.
- Today's take-over is **worse than no release at all**.
- The candidate never had to cut (`tailsCut` 0). Sample peak was the same in both.
- **A larger pool does not remove take-overs.** A third tail per track (built with `PRV_TAILS_PER_VOICE=3`) changed
  1 624 take-overs to 1 620. A fade of length F at a line spacing T needs F/T tails per track, and 400 ms at 9.8 ms is 41.
  For 20 voices that is 820 tails, all of which may be sounding at once.
- **A bounded pool with a 1 ms take-over fade is the practical design.** It keeps today's two tails a track and the same
  storage; take-over costs a 1 ms fade instead of a cut.

**Key-voice take-over** (five keys on four voices; the fifth takes a voice at 0.33 of full scale):

| | Step at the take-over | Energy above 5 kHz re the music |
|---|---|---|
| Today | 0.0098 | -32 dB |
| Candidate | 0.0030 | -52 dB |

## 5. Processing cost (TASK.md section 4)

`pb008_r13_tail_cost.py`, part 4. Each configuration renders 10 s of audio through the whole engine (CLEAN, a looped
sub on every playing track). Configurations are interleaved and repeated 5 times. The table gives the median
CPU time (user + system of the render process) against the same render with the study off.

The machine is a shared 2-CPU cloud container. Another workstream was computing throughout: load average 2.2 to 2.5,
`nproc` 2. **Treat these as indicative figures, not definitive.** The candidate with the study off differs from today
with it off by -4 to +2 %, which is the noise of the measurement; the two are bit-identical.

| Case | Study off, CPU s per 10 s | Today, study on | Candidate, study on | Candidate, study off |
|---|---|---|---|---|
| Study on, no tail sounding (8 tracks, no retrigger) | 0.338 | +6.3 % | -3.8 % | +1.8 % |
| The same, 16-sample blocks | 0.364 | +7.0 % | -3.3 % | -2.5 % |
| One track retriggering every line, 2 ms (anti-click use) | 0.118 | +19.1 % | +1.6 % | +1.0 % |
| 16 tracks retriggering every line, 2 ms | 0.564 | +6.1 % | +0.7 % | -0.8 % |
| 16 tracks, a note every 9.8 ms, 5 ms | 0.619 | +52.0 % | +55.0 % | -2.5 % |
| One tail sounding most of the time (100 ms) | 0.122 | +43.7 % | +28.9 % | +0.1 % |
| About eight tails sounding (100 ms, 8 tracks) | 0.332 | +83.0 % | +79.9 % | -0.8 % |
| About sixteen tails sounding (100 ms, 16 tracks) | 0.574 | +90.5 % | +94.0 % | -0.0 % |
| Eight tails, 96 kHz | 0.521 | +91.3 % | +85.2 % | +0.3 % |
| Eight tails, 192 kHz | 0.891 | +97.4 % | +88.6 % | -1.0 % |
| Eight tails, 16-sample blocks | 0.394 | +71.1 % | +68.5 % | -3.7 % |

- **Idle overhead: removed.**
  - Today, with the study on and nothing sounding, the engine takes 6 to 9 % longer (here; 14 to 15 % on round 12's
    jungle set), from the loop over all 40 tail slots.
  - The candidate is within the noise of the study being off (-4 to 0 %).
- **Anti-click use** (2 ms tails at each line):
  - today +6 to +19 %;
  - candidate +1 to +5 %.
- **Many tails sounding:**
  - The cost is the tails themselves. Each sounding tail renders like a playing voice, so eight to sixteen sounding tails
    add about 70 to 100 % either way.
  - The candidate is 3 to 9 percentage points lower at 96 and 192 kHz and with 16-sample blocks, and no worse elsewhere beyond the
    noise.
- **Worst case is bounded:**
  - at most 40 tails and 24 take-over fades, so 64 extra voices;
  - each take-over fade lasts 1 ms;
  - there is no allocation, no lock, and no work when the study is off.
- **Not measured here:** native macOS ARM64 and Windows x64 builds, and the product's own real-time thread under a host.
  These are for the product's next scheduled build.

## 6. 808 and 909: 2 ms raised cosine against the 3 ms correction (TASK.md section 8)

Study build of the drum synth (`drum_tail_cos_study.diff`). With `PRV_DRUM_TAIL_COS` set, an old ring fading under a re-hit
follows a raised cosine instead of a straight line. Nothing else changes, and the product's build is untouched. The rolls
come from DSP-Lab's `drum_rolls` driver (ringing drums: kick, toms, rim). They cover intervals of 88, 44, 22, 11 and
5.5 ms, flat velocity, and default and long decay. They are measured by `measure_rolls.py`, the round-8 tool, unchanged.

**Single hits:** identical, file for file (23 of 23).

| 100 rolls, worst / median | Peak over single (dB) | Step over onset | HF burst over single (dB) | Attack correlation (lowest) |
|---|---|---|---|---|
| hard (before the correction) | 1.87 / 0.39 | 24.6 / 1.79 | 25.3 / 3.11 | -1.00 |
| **3 ms linear (production)** | 4.68 / 0.59 | 1.86 / 1.12 | 2.96 / 0.54 | 0.83 |
| **2 ms raised cosine (candidate)** | 4.64 / 0.31 | 1.97 / 1.09 | 2.84 / 0.34 | 0.85 |
| 2 ms linear | 4.24 / 0.38 | 1.99 / 1.10 | 3.52 / 0.88 | 0.87 |
| 3 ms raised cosine | 5.11 / 0.54 | 1.93 / 1.09 | 3.06 / 0.13 | 0.80 |
| 1 ms raised cosine | 3.94 / 0.29 | 2.20 / 1.18 | 2.38 / 0.00 | 0.91 |

Paired per roll, candidate minus production (median, range):

| Measure | Median | Range |
|---|---|---|
| Peak (dB) | -0.05 | -1.8 to +0.3 |
| Step over onset | +0.007 | -0.27 to +0.21 |
| HF burst (dB) | -0.19 | -1.6 to +1.3 |
| Attack correlation | +0.002 | |
| Level spread (dB) | 0.0 | |
| Energy (dB) | -0.02 | |

- The bass-energy measure moves by up to +11 dB only on rim shots, which have almost no energy below 150 Hz.

**Tuning and tone extremes** (the same 100 rolls with every drum's Tune at -12 and +12, and Tone at 100; candidate
minus production, paired):

| Setting | Peak, worst (production / candidate) | Paired median | HF burst, worst (production / candidate) | Paired median |
|---|---|---|---|---|
| Tune -12 | 4.56 / 4.26 dB | -0.01 dB | 3.97 / 1.62 dB | -0.29 dB |
| Tune +12 | 4.80 / 5.10 dB | 0.00 dB | 3.18 / 3.04 dB | -0.05 dB |
| Tone 100 | 4.76 / 4.51 dB | -0.11 dB | 2.75 / 2.52 dB | -0.02 dB |

- Step over onset and attack correlation agree within 0.3 and 0.05 at every setting.
- Long decay is in every set above. Single hits are unchanged by construction: the tail acts only on a re-hit.

**Conclusion:** the 2 ms raised-cosine tail is not measurably better or worse than the 3 ms linear correction. Keep the
3 ms correction, as the instruction says. No drum change. CPU: one cosine per fading tail sample at the synth's internal
rate, only while a tail fades; not separately measured (it is a study build).

## 7. PF-007 (TASK.md section 7): review for the specification

Full text: `docs/product/PF_007_REVIEW_R13.md`. In short:
- **EFx table from 1 ms:** 1, 2, 3, 4, 5, 8, 12, 20, 30, 50, 75, 100, 150, 250, 400 ms. Drop 0.5 ms, which does not
  treat a bass.
- **Long fades at fast lines:** implement the 1 ms take-over fade (section 4). Two tails a track plus 24 quick slots is
  enough storage. Larger pools do not remove take-overs.
- **Required tests:**
  - legacy MOD import with E3x/EFx renders bit-identically;
  - SAVE MOD drops both commands and lists them in its "effects left out" note;
  - songs without the commands render bit-identically, including the 152 heritage renders.
- **Heritage** sound changes only where the user writes a fade.

## 8. Answers to the product session's questions 6 to 8 (checkpoint-4 submission)

6. **Is the click excess over the sound's own edge a fair measure?**
   - It is fair for what it measures: the edge the ending adds. DSP-Lab's renders reproduce it to about 1.3 dB.
   - It weights the second difference, so very high frequencies count most.
   - Divided by a pure low tone's own near-zero edge, it makes the sub case look larger than the energy it adds. The
     41 Hz note-off at 0.5 ms shows a median "excess" of +36 dB in DSP-Lab's renders of the same measure (the product's
     own median, under incoming sounds, is +21 dB). The energy it adds above 5 kHz is -46 dB re the note (median; worst
     -41 dB).
   - Report both, as this report does.
7. **Is the sub-bass edge left at 0.5 ms acceptable, or should the length follow the old sound's pitch?**
   - At 0.5 ms a sub cut leaves about -40 to -50 dB re the note above 5 kHz, against -64 to -72 dB at 2 ms.
   - Whether that is heard is the listening question.
   - A pitch-following length **did worse than a fixed 2 ms on bass material** (section 2: 59 or 47 of 72 bass note-offs
     against 72 of 72) and is not recommended.
   - The note's pitch would not help either: it says nothing about the sample's content.
8. **The +5.5 dB peak for sounds that peak at once: a clipping concern?**
   - It is the sum of two sounds, measured at every length here too (up to +6 dB under a hat).
   - Its duration grows with the length.
   - It is not a defect to conceal: no limiting, no fade-in.
   - It matters for clipping only where the mix is already within about 6 dB of full scale at that instant. The product's
     0.9 safety limiter was never reached in these sets.
   - Report it in HELP, as the PF-007 spec already proposes.

## 9. Limitations

- **Listening.** Nothing is validated by listening. The criteria and floors are provisional.
- **Material.** Real material is CC0 library samples, not the owner's. There is still no Ableton comparison.
- **Reconstruction.** Section 2 is DSP-Lab's reconstruction. It is checked against the product on 108 events, not all
  1 234.
- **Guard.** Section 3 reproduces a guard by faded copies: exact at constant pitch in 16-bit models, approximate in the
  8- and 12-bit models.
- **Candidate.** It is DSP-Lab's proposal, not the product's code. It has been tested in CLEAN only, has had no review,
  and does not cover the browser player.
- **Machine.** One shared 2-CPU Linux machine. Native macOS and Windows builds are not measured.
- **Drums.** Only the quick roll set (ringing drums, flat velocity, five intervals) and the tuning extremes listed.

## 10. Reproduce

```
cmake -S scripts/product/twisted_tracker -B /tmp/tt_cp4 -DR=<product at b20bb52> -DREHIT_STUDY=ON -DTAILFIT_STUDY=ON -DTAIL_STUDY=ON -DCMAKE_BUILD_TYPE=Release
make -C /tmp/tt_cp4 scenario_render drum_rolls
# candidate: copy Source/ and third_party/, git apply tail_active_candidate.diff (or drum_tail_cos_study.diff), build the same way
python scripts/product/twisted_tracker/pb008_r13_release.py       <CC0 dir (*.f32, 48 kHz)> release.json
python scripts/product/twisted_tracker/pb008_r13_product_check.py  /tmp/tt_cp4/scenario_render <CC0 dir> work product_check.json
python scripts/product/twisted_tracker/pb008_r13_termination.py    /tmp/tt_cp4/scenario_render <CC0 dir> work termination.json
python scripts/product/twisted_tracker/pb008_r13_tail_cost.py      /tmp/tt_cp4/scenario_render <candidate scenario_render> work tail.json
TT_QUICK=1 [PRV_DRUM_TAIL_COS=1] <study drum_rolls> out ; python scripts/product/twisted_tracker/measure_rolls.py --rolls out --out rolls.json
```

The CC0 files are decoded from Sonic Pi's `etc/samples/*.flac` with `ffmpeg -ac 1 -ar 48000 -f f32le`. CPython 3.13.18,
NumPy 2.5.3, SciPy 1.18.1, GCC 13. Results: `results/product/twisted_tracker/2026-12-09_pb008_round13/`. Tests:
`tests/analytic/test_product_pb008_r13_tools.py` (LAB-PB008-R13-01..09).
