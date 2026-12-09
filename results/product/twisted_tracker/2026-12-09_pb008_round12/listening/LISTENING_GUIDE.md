# PB-008 listening guide (round 12, product test 06)

**What these files are.** Twisted Tracker's own engine (branch `b3.1/checkpoint-3`, read only, unchanged) rendering
musical passages. The product's own test-only **release tail** (`Player::setTailStudy`) is switched on at each length.
"Hard cut" is what Twisted Tracker does today. Nothing else differs between the files of a set: same notes, same timing,
same gain.

**The material is synthetic.** No licensed real samples were available to DSP-Lab. Each sound is a stand-in, named for
what it imitates: a 55 Hz sub, a bright detuned bass, 808, 909 and acoustic-style kicks, an acoustic-style snare, rim,
hat, a cymbal with a long tail, and an amen-style break at 170 BPM with ride tails, cut into chops.

**Settings in every file.**
- CLEAN model, 16-bit, envelope off (except `extra_envelope_ON`), 48 kHz, mono, 16-bit WAV.
- Unity gain: nothing normalised or limited. The loudest file peaks at 0.85 of full scale.
- Every file starts and ends in silence. That was checked by the script, because last round's file 2 ended every
  example abruptly, which was a click of my own making.

**How to listen.**
- Headphones or monitors, at a moderate level. Set the level once and do not change it between files.
- Within a set, play `1_hard_cut_today` first, then 2 to 6 in order.
- The question is: **from which file on does the click at the listed times stop?** That length is the shortest
  effective release for that material.
- What a click sounds like here: a short tick or knock exactly when one sound is cut. On sub bass it is a dull "tk" at
  each new note. On a key release it is a tick as the sound stops.

**Candidate numbering in every set.** 1 = hard cut (today), 2 = raised cosine 0.5 ms, 3 = 1 ms, 4 = 2 ms, 5 = 3 ms,
6 = 5 ms.

## A_termination (14.0 s): samples ending on their own, and note-offs

| Time | What happens | Changes between files? |
|---|---|---|
| 0.24 s, ends 2.64 s | sub that fades to zero at its own end | no (clean in all) |
| 3.84 s, ends 4.74 s | 808-style kick, natural decay | no |
| 5.76 s, ends 7.16 s | cymbal, natural decay | no |
| 8.16 s, **ends 8.89 s** | **sub trimmed so it ends at a peak of the wave: clicks at its end in every file** | no (the release tail does not act on a sample's own end) |
| **11.04 s** | sub stopped by a note-off | **yes** |
| **12.96 s** | bright bass stopped by a note-off | **yes** |

Compare also `extra_natural_end/A_termination_end_guard_2ms_RECONSTRUCTION.wav`. It is the hard-cut file with the
8.89 s ending faded over its last 2 ms. This is DSP-Lab's reconstruction; the product has no such code.

## B_bass_retrigger (16.0 s): a sustained sub cut by itself on one track

Listen at each new note. Each new note cuts the one before at: **1.20, 2.16, 3.00, 3.96, 4.80, 5.76, 6.60, 7.20,
7.68, 8.04, 8.52, 9.36, 10.32, 11.16, 12.00 s.** The pitches and the points in the wave differ; the notes come closer
together from 6.6 s on.

This is the most revealing set: nothing masks the cut.

## C_drums (12.0 s): drums on one track, each hit cutting the one before

| Times | What |
|---|---|
| 0.96, 1.44, 1.80, 2.04 s | 808 kicks cutting their own long tails |
| 3.84, 3.96, 4.08, 4.20 s | 909 kick roll |
| 6.00, 6.24, 6.96 s | acoustic kick and snare, rim |
| 7.32, 7.44, 7.56, 7.68 s | snare roll |
| 8.64, 8.88, 9.36, 9.60 s | cymbal cut by a kick; kick cut by a cymbal |

## D_jungle_170bpm (9.6 s): chopped break and sub bass at 170 BPM

There are two bars, played twice: a chop on every 32nd or 16th, rolls at 2.65 to 3.0 s and 5.47 to 5.65 s, and the sub
changing notes at 0.18, 1.24, 1.59, 2.12, 2.65 s and the same again from 3.0 s.

**Measured: no file differs audibly from another here.** The incoming chop masks every cut in this material. If the
real breaks you use still click, a few of them would show why (see the report).

## E1_keyboard_audition (13.2 s): playing from the keys, envelope off

| Time | What |
|---|---|
| 1.00, 2.30, 3.35, 5.10 s | sub key released |
| 6.09 to 7.08 s | ten quick bright-bass notes, each released after 90 ms |
| 8.25 s | 808 kick key released early |
| 9.30 s | cymbal key released early |
| **11.40, 11.70 s** | **a fifth and a sixth held key take over a sounding key voice: clicks in every file** (the product's tail does not cover this) |
| 12.40 s | all keys released |

## E2_browser_audition_REPLICA (11.0 s): the sample browser

**This is not the product.** It is the browser's player, replicated by reading its source: no model, no envelope, no
fade. The release is DSP-Lab's reconstruction, because the product has none for the browser yet.

| Time | Action |
|---|---|
| 1.15 s | stop |
| 2.90 s | switch to another sample |
| 3.25 s | switch again |
| 4.10 s | pause |
| 5.62 s | switch to the same sample |
| 7.05 s | stop (after play-from-a-point at 6.40 s) |
| 8.18, 8.36 s | 808 re-played twice quickly |
| 9.60 s | stop |

## Extras

- `extra_envelope_ON`: bass set and drum set with the instrument envelope on, at hard cut, 1 ms and 2 ms. This is your
  report: the envelope does not stop the retrigger click, and the release tail does.
- `extra_A500`: bass and jungle sets on the A500 model with product defaults (8-bit, 8CH GRIT), at hard cut, 1, 2 and
  5 ms. For the "optional heritage protection" decision: off stays the default.

## Blind A/B (`blind_AB/blind_01.wav` to `blind_10.wav`)

Each file holds two 6.2 s excerpts of the same passage:
- **A** from 0 to 6.2 s;
- 1.5 s of silence;
- **B** from 7.7 to 13.9 s.

One side is always the 5 ms release; the other is one of hard cut, 0.5, 1, 2 or 3 ms. The material is either the bass
set or the jungle set.

For each file, write down: **"same", "A clicks more" or "B clicks more"**. Only then open
`blind_AB_answer_key/BLIND_AB_ANSWER_KEY.md`.

The pairs that sound "same" mark lengths that work as well as 5 ms for you. The hard-cut pairs are the control: you
should hear those.
