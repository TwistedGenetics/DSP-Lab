# Product test 04: owner-reported Beta 3 audio problems (sample trigger click, 808/909 transients, Amiga 8-bit)

2026-12-09. Authorised by OWNER-028 (read-only). **Nothing in the product repository was changed, no build was
requested, and the product's development session was not contacted.** DSP-Lab measures and recommends; what the
product should sound like is the owner's decision.

- **Tested:** `TwistedGenetics/Paula-s-Revenge`, `release/private-beta-3`, commit `dc5f2e66…` (Private Beta 3), against
  Private Beta 2 (`4f3c5858…`), five earlier versions back to v0.14 (28 October), and the 310 retained reference
  renders.
- **How:** the engine sources of each version built out of tree (g++ 13.3.0 `-O3`, Linux x64) with DSP-Lab drivers
  (`scripts/product/twisted_tracker/sample_trigger.cpp`, `history/paula_history.cpp`), on synthetic samples whose
  shape is known, so that anything the engine adds can be told from what the sample contains.
- **Records:** `results/product/twisted_tracker/2026-12-09_beta3_release/` (`sample_events.json`: 187 renders;
  `amiga_history.json`: 27 renders × 7 versions; `beta3_amiga_options.json`; `release_vs_reference.json`;
  `listening/`).

## 1. Summary

| Report | Finding |
|---|---|
| 1. Click when triggering samples | **Reproduced, and it is not new in Beta 3.** A sample triggered from silence starts cleanly. The click is the **previous sound being cut dead**: a new note on the same track, a key released, the fifth key pressed (four key voices), stop. It is present in every playback mode, and all 187 sample-event renders are bit-identical between Beta 2 and Beta 3 |
| 2. Transients on the 808 and 909 | **They are the drums' own designed attacks.** Every single hit starts from zero and is bit-identical to Beta 2. The 909 kick's click follows its ATTACK control (edge 0.22 of peak at default, 0.07 at 0). No unwanted discontinuity was found on a single hit |
| 3. Amiga 8-bit worse than earlier versions | **No regression found.** The Amiga and 8-bit renders are bit-identical from v0.22 (28 October) to Beta 3. But the path has three properties that do degrade quiet and low-volume material, all present since October; the largest is **8CH GRIT** (on by default) |

Nothing here was caused by the Beta 3 changes. Between Beta 2 and Beta 3 only the drum re-hit code changed in the
signal path, and the measurements agree with that.

## 2. Report 1: the click when triggering samples

A test tone that fades in and out (so it has no edge of its own) was played through each mode. Largest
sample-to-sample step at the event, in dB relative to the tone's peak; **lower is cleaner**, and a full-level hard cut
is about −5 to −20 dB depending on the mode's filtering:

| Mode | First trigger from silence | New note on the same track | Key released | 5th key (voice stolen) | Stop / all keys off | Loop seam |
|---|---|---|---|---|---|---|
| A500 (8-bit, as shipped) | −37 | −19 | −15 | −19 | −15 | clean |
| A1200 (8-bit) | −31 | −13 | −10 | −15 | −10 | clean |
| A4000 (8-bit) | −38 | −18 | −15 | −19 | −15 | clean |
| A500, 8-bit off | −87 | −19 | −15 | −19 | −15 | clean |
| CLEAN (8-bit) | −45 | −13 | −9 | −15 | −9 | clean |
| CLEAN, 8-bit off, linear | −88 | −7 | −5 | −10 | −5 | clean |
| S950 | −70 | −13 | −9 | −15 | −9 | clean |
| S1000 | −88 | −11 | −9 | −13 | −9 | clean |

- **Initial trigger:** clean (−81 to −88 dB) wherever the data stays 16-bit. In the 8-bit modes the first step is the
  first 8-bit level (−31 to −45 dB): that is what 8 bits do to a fade-in, not a trigger fault.
- **The click:** every case in which a sounding sample is replaced or stopped is an instant cut, in every mode:
  - a new note on a track whose previous note is still sounding (`triggerNoteInner`: the voice is restarted);
  - releasing a key when the instrument has no volume envelope (`releaseVoice`: "classic tracker: OFF cuts");
  - the fifth key while four are sounding (`jamNoteOn`: `v = Voice{}` on the next of four key voices);
  - stop and all-keys-off (`voices[i].active = false`).
- Playing a sample from the keyboard therefore clicks on almost every note: each release cuts, and every fifth
  press steals. That matches "immediately when triggering samples, in several modes".
- **Loops** over whole periods: no discontinuity at the seam in any mode.
- **Natural end** of a sample that ends at zero: no step. A sample that ends at a non-zero value ends with its own
  step (that is in the sample).
- **Beta 2 and Beta 3 are identical** on all 187 renders. Product test 01 reported the same hard cut on Beta 2
  (finding B); the two questions it raised were not decided.

**Heritage note.** On the Amiga models a hard cut is what Paula does, and the engine already band-limits it. It is a
protected characteristic and I do not recommend changing it by default. Whether S950, S1000 and CLEAN should cut dead
is a product decision: I have no measurement of how the original Akai machines end a voice.

**Recommendations to the product session (options, not designs):**
1. Outside the Amiga models, replace the instant cut by a short fade when a sounding sample is replaced, released
   without an envelope, stolen, or stopped. The engine already has a 5 ms fade for switched-off instruments
   (`fadeOut`); the old voice would have to keep sounding beside the new one, as the drum correction does.
2. Keyboard audition: the same, in every model. Audition is not a pattern playing, so nothing authentic is lost.
3. Leave pattern playback on A500, A1200 and A4000 as it is unless the owner wants an option.

## 3. Report 2: transients on the 808 and 909

- **Single hits are unchanged:** all 46 single-hit renders of Beta 3 are bit-identical to the Beta 2 reference.
- **Every drum starts from zero** (first sample below 0.0001 of peak) and ends below −100 dB of peak. No drum carries
  a DC offset above −57 dB of its peak.
- The audible attacks are in the design (`DrumSynth.cpp`):

| Drum | Deliberate attack | Edge in the first 2 ms (share of peak): TONE or ATTACK at 0 / default / 100 |
|---|---|---|
| 909 kick | noise and a 0.6 ms pulse, scaled by ATTACK | 0.07 / **0.22** / 0.31 |
| 909 rim shot | noise click | 0.25 / 0.43 / 0.73 |
| 808 rim shot | two tones started together | 0.24 / 0.25 / 0.27 |
| 808 kick | drive burst over 12 ms | 0.02 / 0.04 / 0.06 |
| toms (both) | noise mixed in over 30 ms (NOISE) | 0.01–0.06, almost independent of the control |
| hats, cymbals, clap, snare, cowbell, clave | noise or square bursts: bright from the first sample by design | — |

- **So:** the 909 kick's click is its ATTACK knob. At 0 the edge falls by a factor of three and the content above
  4 kHz in the first 3 ms by 33 dB.
- **Re-hits** keep the figures of product test 02 (worst edge 1.9 times the drum's own attack, with the 3 ms
  correction in this build). Fast rolls still raise the peak by up to 4.7 dB, as reported.
- **Not measured:** drums inside a full song with effects, the track mixer and the master; the real-time device
  path. If a transient is heard that is not one of the attacks above, a recording with the song file is needed.

**Recommendation:** none for the code. If the 909 kick's default attack is more than wanted, that is its ATTACK
default, a sound-design choice.

## 4. Report 3: Amiga 8-bit playback against earlier versions

**No regression.** The same nine songs per model were rendered with seven versions of the product:

| From → to | Renders bit-identical (of 27) |
|---|---|
| v0.14 → v0.22 (28 October) | 2: level doubled ("each track at full level") and 8CH GRIT reworked |
| v0.22 → v0.25 | 27 |
| v0.25 → v0.94 (16 November) | 21: only the six two-track renders differ (peak 0.867 → 0.900 where the pair is limited) |
| v0.94 → 1 December → Beta 2 → Beta 3 | 27, 27, 27 |

The options' defaults are the same in every version (stepped, 8-bit, 8CH GRIT on, separation 0.2). The 30 retained
reference renders through the player are also unchanged in Beta 3.

**What the path does to quiet material** (Beta 3; a pure tone on one track; "everything that is not the tone",
relative to the tone, lower is cleaner):

| A500 | As shipped | 8CH GRIT off | 8-bit off |
|---|---|---|---|
| Full-level tone | −41 dB | −44 dB | −46 dB |
| The same tone at volume 16 (C10) | **−30 dB** | −41 dB | −42 dB |
| A tone recorded at −40 dBFS | **+1 dB** (more noise than tone) | −12 dB | −46 dB |
| That quiet tone at volume 16 | **silence** | audible | audible |

Three properties, all in the code since October:
1. **8CH GRIT re-quantises each track after the note volume and after panning** (`grit` on the track's left and
   right sums). A full-level note keeps about 7 bits; a note at volume 16 keeps about 5; anything below about
   −42 dBFS on a side is rounded to silence. It is the largest effect by far (11 dB at volume 16).
2. **The 16-to-8-bit step truncates downward** (`(s >> drop) * (1 << drop)`) instead of rounding. A recording that
   hovers around zero becomes one-sided, the mean shifts by half a level (measured −54.5 dBFS on CLEAN, where no
   filter removes it), and a note starts and ends with a one-level step.
3. Two full-level tracks of a pair exceed the mix ceiling and are limited: the peak of that render is 0.900 since
   v0.94 (0.867 before). I did not examine the limiter itself.

**Is this authentic?** I cannot say, and DSP-Lab must not use the product as its own reference. OctaMED's 8-channel
mode did mix pairs of tracks in software at reduced resolution, so some loss at low volume belongs to that mode. But
I have no measurement of a real Amiga for (a) whether the loss should follow the note volume and the pan position as
it does here, or (b) applying it when a song uses four tracks or fewer. **These are protected heritage
characteristics: nothing should change without the owner's decision.**

**What the owner can do today:** switch 8CH GRIT off for a song (the button exists). Listening files 2 and 3 compare
the three settings.

**If "earlier" means before v0.22:** v0.14 measured −43 dB, −34 dB and −7 dB on the first three rows of the table:
cleaner at low level than today, at half the output level. That is the only step in the history that changed the
Amiga sound.

**Options for the owner (not recommendations to change):**
- keep as is and document that 8CH GRIT is the "rough" switch;
- make 8CH GRIT follow the pair's data before volume and pan, or apply only when both tracks of a pair sound;
- round instead of truncate at the 8-bit step. This changes every 8-bit render slightly, and with it the product's
  152 heritage reference renders, so it needs an explicit decision.

## 5. Native build evidence (reviewed; no build requested)

- `DSP_LAB_BETA_3_CROSS_PLATFORM.md` reports that Beta 3 built on macOS (Apple clang, arm64 executed) and Windows
  (MSVC), and that the product's own 152 heritage renders passed on both within 1 × 10⁻⁵, with the drum and engine
  tests.
- That is consistent with DSP-Lab's provisional tolerance (1 × 10⁻⁵), and it is the first native evidence. **It
  does not settle the tolerance:** the logs give pass or fail only, the largest native difference is not recorded,
  and the comparison is against the product's own stored renders. The product document says the same.
- The two DSP-Lab drivers of `TWISTED_TRACKER_CROSS_PLATFORM_REQUEST.md` were not part of that build. I am not
  asking for another build. If they are added to the next scheduled one, two small result files settle it.
- Of the five things that document asks DSP-Lab to measure, items 2 to 5 are answered on Linux (product tests 01 to
  04). Item 1, native renders, cannot be done from here: DSP-Lab has no macOS or Windows machine and cannot run the
  packages.

## 6. Listening files

`results/product/twisted_tracker/2026-12-09_beta3_release/listening/` (mono, 16-bit, 48 kHz):

| File | What it holds |
|---|---|
| `1_sample_cut_clicks.wav` | A tone with no click of its own: (1) S1000 played once, clean; (2) the same note six times on one track; (3) a key pressed and released; (4) as 2 on the A500. **Is the click in passages 2 and 3 the one you hear?** |
| `2_amiga_quiet_tail.wav` | A500, a decaying sound with a quiet tail: as shipped, then 8CH GRIT off, then 8-bit off |
| `3_amiga_low_volume.wav` | A500, a tone at volume 16: the same three settings, raised 12 dB so the difference is plain |

## 7. Limitations

- Offline renders of the engine on Linux x64. The packaged application, its audio device path, sample import and
  real-time behaviour were not run. A click that comes from the device or from buffer under-runs would not appear.
- Synthetic samples. They show what the engine adds; they are not the owner's material. **If the click in listening
  file 1 is not the click heard, a short recording and the song file are needed.**
- "Earlier versions" was tested from v0.14 on. Which version the owner remembers as better is not known.
- The step measure is a transparent number, not a calibrated audibility measure (LIM-105, LIM-106). I cannot listen.
- No real Amiga or Akai was measured; nothing here says what the originals do.

## 8. For the product's development session (hand-off)

1. **Reproduce report 1:** any model; one instrument holding a smooth tone; the same note on consecutive lines of
   one track. Largest `|x[n] − x[n−1]|` at each new note, relative to the peak: about −11 dB (S1000) to −19 dB
   (A500). From the keys: press and release (−9 dB on S1000); press five keys (the fifth cuts the first).
2. **Suggested regression test** once a fade exists: that figure below −40 dB for the modes it applies to, with
   single notes bit-identical to today.
3. **Report 3:** `Player.cpp`, `grit` applied to `tls` / `trs` after `addVoice` (volume and pan), and `conv` in
   `renderVoice`. Any change there alters the heritage reference renders and needs the owner's approval first.
4. **Decisions that are the owner's:** a fade outside the Amiga models; a fade for keyboard audition; whether
   8CH GRIT or the 8-bit rounding change at all.
5. **Cross-platform:** add the two drivers of `docs/product/TWISTED_TRACKER_CROSS_PLATFORM_REQUEST.md` (DSP-Lab
   repository) to the next scheduled native build.
