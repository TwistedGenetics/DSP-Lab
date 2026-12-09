# Product test 05: outgoing voice termination (PB-008), 8CH GRIT against OctaMED, drum overlap (2026-12-09)

Under OWNER-029. Product: Twisted Tracker (`TwistedGenetics/Paula-s-Revenge`), **read only, not modified**. Reviewed:
`docs/engineering/ANTICLICK_DESIGN_PROPOSAL.md` at `b3.1/checkpoint-2` (f89bf33). Engine sources built: the Beta 3
release checkout (dc5f2e6); `Source/engine` at f89bf33 differs from it only in `Song.h` (a notes field), and
`Player.cpp` is byte-identical. Linux x64, GCC, Release, 48 kHz. No product build was requested.

**The assistant cannot listen.** Measurements rank the candidates; the owner's ears decide. Three listening ladders
are in `results/product/twisted_tracker/2026-12-09_anticlick/listening/`.

**All test material is synthetic** (sustained 55 Hz bass, a bright bass, kick, snare, a one-bar break and two chops of
it that start away from zero): `scripts/product/twisted_tracker/anticlick_materials.py`. No owner material was used.

## 1. Summary

| Question | Finding |
|---|---|
| Where is the click? | In the **outgoing** voice, as the owner hears. A cut note stops at once in every path measured. The incoming note is clean |
| Why does the envelope fix audition but not the sequencer? | Key release uses the envelope's release (0.2 s): event energy above 2 kHz goes from +68 dB to +1 dB re the material. A new note on the same track **replaces** the voice, so nothing is released: still a cut. The envelope's 5 ms attack also softens the incoming drum, which **unmasks** the cut: bass cut by kick is +5 dB with the envelope off and +17 dB with it on |
| Linear or raised cosine? | **Raised cosine.** At equal duration from 1 ms up it leaves 10 to 25 dB less energy above 2 kHz. Linear does not get within 18 dB of the material's own level by 5 ms |
| Shortest effective release | **Raised cosine, 2 ms** when a note follows (worst case +2.6 dB above 5 kHz, +11.6 dB above 2 kHz); **3 ms** brings those to 0.0 and +4.5 dB. When nothing follows (stop, key up, note off): **5 ms** raised cosine (-3 dB and +7 dB). Provisional until heard |
| Cost | The incoming note is never altered and its timing is exact. The overlap raises the first 5 ms peak in the worst phase by +2.3 dB (up to 1 ms), +3.4 (2 ms), +4.2 (3 ms), +4.7 (5 ms). In rolls at sequencer rates (10 ms and slower) peak rise is at most 0.9 dB at 2 ms and 2.0 dB at 3 ms; RMS at most +1.2 and +1.8 dB (a sustained bass retriggered every 10 ms) |
| The -40 dB step criterion | **Not validated as proposed.** It cannot be met where the material's own waveform steps more than that (any drum; any 8-bit model), and it ranks the shapes the wrong way round. A relative form is proposed in section 5 |
| 8CH GRIT against OctaMED | The 7-bit halving matches the published descriptions. Three things do not: it is applied **after note volume**, **after stereo narrowing**, and **in four-track songs**. Section 7. No change made or recommended without the owner |

## 2. Method

**Today's behaviour** is rendered directly by the engine: a note cut by another on the same track; key up; stop.

**A release on the outgoing voice does not exist in the product**, and the product may not be changed. It is computed
exactly from renders the unmodified engine can make. For a cut at sample tc, the engine renders the outgoing note
removed at exactly tc + j for j = 0..240 (stop for pattern notes; key up for keyboard notes with the envelope off).
A release with gains w_j is then the weighted sum of those renders with weights w_(j-1) - w_j. This equals a gain
applied to the voice **before** the model's output filters, because everything after the voice is linear in the
configurations used (8CH GRIT off, levels below the safety limiter). The incoming note, rendered alone, is added
unchanged at its own start.

- Checked: in CLEAN (no output filter) the sum equals a direct gain on the note to 1.5e-8.
- It matters: in A500, S950 and S1000 a gain applied after the output filter differs from this by up to 0.28 of full
  scale at the cut. The identity has an analytic test (`tests/analytic/test_product_anticlick_tools.py`).
- 214 families of 241 renders; durations 0, 0.1, 0.25, 0.5, 1, 2, 3, 5 ms; linear and raised cosine.
- Models: CLEAN (8-bit and 16-bit), A500 and A1200 with 8CH GRIT off, S950, S1000. Envelope off and on (product
  defaults: 5 ms attack, 0.2 s release).
- The cut is placed on the tick, 60 to 240 ms into the note, where the outgoing note is largest.

Measures (left channel): largest step from the cut to the end of the release, re the note's peak and re the largest
step the two notes make on their own (**step ratio**); energy above 2, 5 and 10 kHz in a 21 ms window at the event,
re the same for the two notes on their own (**HF excess**, 0 dB = nothing added); peak of the first 5 ms re the new
note alone; tail energy re the new note in those 5 ms.

**Browser audition** is not part of the engine library. Its player was replicated from the source by reading it
(`Source/PluginProcessor.cpp`, `renderPreview`: linear interpolation, one gain, no playback model, no fade). Those
rows are a replica, not an engine render.

## 3. What the product does today (engine renders)

HF excess above 2 kHz, worst model, dB:

| Event | Envelope off | Envelope on |
|---|---|---|
| Bass cut by kick, same track | +5.2 | **+17.3** |
| Bass retriggered by itself | **+57.4** | +33.8 |
| Kick retriggered by itself | +1.5 | +9.2 |
| Bright bass cut by snare | +0.1 | +0.1 |
| Break cut by a chop | +1.7 | +1.5 |
| Key released (keyboard audition) | **+67.8** | +1.1 |

- A loud incoming drum masks the cut; a quiet or smooth incoming note does not. The worst case is a sustained bass
  cut by anything gentle, or by nothing.
- With 8CH GRIT on (A500, A1200 defaults) the same-track cut steps by -5 to -18 dB re peak. Those models are not in
  the release tables: see Limitations.
- In the stepped models the engine band-limits the cut (its BLEP path). It is still a step.

## 4. Release duration and shape

Worst case over models and materials (snare excluded: cutting noise adds nothing measurable). Columns are ms.

**A note follows on the same track (sequencer), envelope off**

| Measure | Shape | 0 | 0.1 | 0.25 | 0.5 | 1 | 2 | 3 | 5 |
|---|---|---|---|---|---|---|---|---|---|
| Step ratio | linear | 133 | 27 | 13 | 6.8 | 3.7 | 2.0 | 1.4 | 1.0 |
| | cosine | | 35 | 16 | 8.2 | 4.2 | 1.9 | 1.3 | 1.1 |
| HF excess 2 kHz, dB | linear | 58 | 54 | 47 | 40 | 34 | 27 | 22 | 20 |
| | cosine | | 55 | 50 | 38 | 24 | **12** | **4.5** | 2.9 |
| HF excess 5 kHz, dB | linear | 63 | 51 | 45 | 38 | 33 | 26 | 21 | 18 |
| | cosine | | 54 | 34 | 26 | 13 | **2.6** | **0.0** | 0.0 |
| First 5 ms peak, dB | linear | 0.1 | 1.9 | 2.1 | 2.2 | 2.3 | 3.0 | 3.7 | 4.3 |
| | cosine | | 2.2 | 2.3 | 2.3 | 2.3 | 3.4 | 4.2 | 4.7 |

**Nothing follows (stop, note off, key up with the envelope off)**

| Measure | Shape | 0 | 0.1 | 0.25 | 0.5 | 1 | 2 | 3 | 5 |
|---|---|---|---|---|---|---|---|---|---|
| Step ratio | linear | 133 | 27 | 13 | 6.8 | 3.7 | 2.0 | 1.5 | 1.1 |
| | cosine | | 35 | 16 | 8.3 | 4.2 | 2.2 | 1.5 | 1.1 |
| HF excess 2 kHz, dB | linear | 68 | 64 | 57 | 50 | 46 | 38 | 37 | 31 |
| | cosine | | 65 | 61 | 48 | 36 | 23 | 17 | **6.7** |
| HF excess 5 kHz, dB | linear | 67 | 54 | 49 | 42 | 36 | 30 | 27 | 22 |
| | cosine | | 58 | 38 | 29 | 17 | 4.2 | **-1.1** | -3.3 |

- Keyboard and browser paths give the same figures within 1 dB (`release_study.json`).
- With the envelope on, a following note needs less (cosine 1 ms: +3.7 dB at 2 kHz) because the incoming attack is
  already soft; the same-track cut itself is unchanged.
- **Below 0.5 ms neither shape is effective** (more than +25 dB at 5 kHz).
- The product's existing 5 ms stop fade is linear. The same 5 ms as a raised cosine measures about 24 dB lower above
  2 kHz.

**Rapid retriggers** (12 hits of one sample; worst of CLEAN, CLEAN 16-bit, A500 without GRIT, S950):

| Spacing | Peak re single hit, cosine 2 ms | cosine 3 ms | cosine 5 ms | RMS re hard cut, cosine 3 ms |
|---|---|---|---|---|
| 10 ms | 0.9 dB | 2.0 dB | 2.6 dB | +1.8 dB (bass; snare +0.6, kick -0.7) |
| 20 ms | 0.8 | 1.1 | 1.3 | +0.4 |
| 40 ms | 0.2 | 0.3 | 0.6 | +0.3 |
| 80 ms | 0.9 | 1.1 | 1.2 | 0.0 |

**Interrupted before the tail finishes.** The sequencer cannot do this with releases of 5 ms or less: its shortest
tick is 9.8 ms (tempo 255). Keyboard and MIDI can. With **one tail slot per track that drops the old tail** when a
third note arrives, the dropped tail steps by up to -5 dB re peak (kick, 1 ms spacing, 3 ms release): the click is
back. With every tail left to finish, level builds instead (+5 dB peak, +7 dB RMS at 1 ms spacing).

## 5. The -40 dB criterion (provisional: not validated as proposed)

1. **Unattainable for much material.** A kick's own attack steps by -6 dB re its peak; the 8-bit models step by
   their own quantisation; with 8CH GRIT on the smallest step of a track is about -36 dB re full scale. Worst case
   over models, a bass alone never reaches -40 dB even at 5 ms (-38 dB).
2. **It ranks the shapes wrongly.** A raised cosine has a slightly larger largest step than a linear ramp of the same
   length, and 10 to 25 dB less high-frequency energy. Example, bass with nothing following (CLEAN 16-bit): linear 3 ms has a step
   of -41 dB and +32 dB excess at 2 kHz; cosine 2 ms has -36 dB and +21 dB.
3. **Proposed instead, also provisional:** the event adds no step more than **twice** what the two notes make on
   their own (step ratio 2 or less), **and** no more than **+3 dB above 5 kHz** in the 21 ms window. Both numbers are
   proposals from this data, not validated thresholds. The ladders exist so that listening can set them.

This answers the proposal's question 1: judge by short-window high-band energy, with the step as a second check.

## 6. Recommendations to the product session (no production DSP was changed)

1. **Fade the outgoing voice; leave the incoming note alone.** No fade-in (proposal A) on notes that start at zero.
   The one place an incoming fade is justified is a start away from zero that nothing masks: the browser's
   play-from-a-point, and chops. Keep that separate and optional.
2. **Shape: raised cosine**, for B and for the existing stop fade.
3. **Durations to audition:** raised cosine 1, 2 and 3 ms where a note follows; 5 ms where nothing follows.
   Measured recommendation: 2 ms and 5 ms. Do not use less than 1 ms.
4. **Tail voice** as the proposal describes, with one change: when a tail is interrupted, do not drop it. Either let
   it finish (two short-lived tails) or restart the release from its current gain.
5. **Auditioning (keyboard and browser): protect in every playback model.** Audition is a monitoring path, not the
   song's sound, and a song render is unaffected. Browser: a 5 ms raised-cosine release on stop and on replay.
   Keyboard: the same on key up when the envelope is off, and on a stolen voice.
6. **Sequencer, CLEAN:** protection as a song setting (ANTI-CLICK), as proposed. Whether it defaults on for new
   songs is the owner's call; existing songs must load with it off.
7. **Sequencer, heritage models:** optional smoothing, **off by default**, written in the song or by PF-007 command.
   With it off the render must be bit-identical to today: the product's 152 heritage renders and the 310 DSP-Lab
   reference renders are the proof to run. A real Paula cuts at once; that stays the default.
8. **Envelope users:** the envelope's default 5 ms attack softens drum transients. That is the envelope, not the
   anti-click; worth saying in HELP.
9. **Measure before switching on**, as the proposal plans: build B as a test-only path, and DSP-Lab will measure it
   with these same scripts in place of the computed release.

## 7. Amiga: does 8CH GRIT represent OctaMED's software-mixed playback?

The 8-bit conversion and 8CH GRIT are **retained unchanged**. This section is evidence for the owner's decision.

**Reference (published descriptions, not hardware measurements; no product render is used as evidence of the
original):** in 5 to 8 channel mode two tracks are mixed in software into one Paula channel; samples are used at
half amplitude so the sum fits 8 bits, about 7 bits each; the pair shares the channel's hardware volume, which acts
after the mix; the mixer runs at a fixed rate (15 768 Hz, 28 867 Hz in HQ mode); un-halved loud samples overflow.
A four-channel song is not software-mixed. Sources at the end. The primary manual could not be retrieved from here,
so the detail that volume is applied after the mix rests on secondary descriptions: **owner or hardware
confirmation is needed** before anything is changed on its strength.

**Product (measured, A500, signal-to-GRIT-error ratio in dB; `amiga_grit.json`):**

| Case | Product | Reference model |
|---|---|---|
| One note, volume 64 / 32 / 16 / 8 / 4 (full separation) | 47.7 / 40.2 / 32.0 / 25.3 / 19.5 | the same at every volume |
| Separation 1.0 / 0.2 (default; left, right) / 0 | 47.7 / 42.5, 37.9 / 40.3 | the same at every separation |
| Four tracks against eight, one note | 40.3 and 40.3 (GRIT applied in both) | four-track: no halving at all |
| One voice in a pair against two | halved either way | halved either way: **matches** |
| Pair, quiet note (volume 8) with a full partner | 45.2 for the sum | pair shares one volume |

- **Low note volume:** the product quantises after the note volume, so each halving of volume costs about 7 dB. In
  the reference the mix is made at sample level and the volume follows it. This is the largest departure and matches
  what test 04 found on quiet material.
- **Pan:** the product quantises each side after the stereo narrowing. At the default separation (0.2) that is 5 dB
  (left) to 10 dB (right) worse than at full separation. In the reference the channel is hard left or right and
  narrowing happens after the converter.
- **Four against eight tracks:** the product applies GRIT to every track of a four-track song. The original
  four-channel mode has no software mix.
- **Not modelled at all:** the fixed mixing rate and its software pitch stepping, which the descriptions give as a
  large part of the 8-channel sound; overflow wrap.
- Absolute levels are not comparable (the product rounds and the error passes the A500 filter; the model truncates
  and is unfiltered: 40.2 dB). Only the dependences are compared.

## 8. Drums

- The 3 ms re-hit correction is retained. Nothing here changes an 808 or 909 attack.
- Overlap level: the tables in section 4 for the kick and snare samples show the mechanism the drum study met. The
  rise is the tail adding to the new attack; it grows with tail length (worst-phase +3.4 dB at 2 ms, +4.2 at 3 ms)
  and is small at roll spacings of 10 ms and more (at most 2.0 dB at 3 ms).
- A raised-cosine tail removes most of the high-frequency cost of shortening it: cosine 2 ms leaves less above 2 kHz
  than linear 5 ms. **A cosine 2 ms drum tail is worth measuring after Beta 3** as a way to lower overlap without
  losing punch. This was measured on sample playback of synthetic drums, not on the drum synth itself.

## 9. Limitations

- Synthetic material; 48 kHz only; left channel; stereo separation 0 in the release study.
- With 8CH GRIT **on** the computed release is not valid (the GRIT is not linear), so A500 and A1200 are measured
  with it off, plus today's cut with it on. A smoothed tail under GRIT will carry GRIT's own steps.
- The release is a gain per output sample before the output filters. A product implementation inside the stepped
  voice path may differ slightly; it must be measured when it exists.
- The browser rows are a replica from reading the source.
- "Shortest effective" rests on two proposed thresholds that no listening has confirmed.
- The OctaMED reference is from published descriptions, partly secondary.
- Cuts were placed at one worst-case tick per material, not swept.

## 10. Reproduce

```
cmake -S scripts/product/twisted_tracker -B /tmp/tt_b3r -DR=<product checkout at dc5f2e6> -DREHIT_STUDY=ON -DCMAKE_BUILD_TYPE=Release
make -C /tmp/tt_b3r scenario_render
cd scripts/product/twisted_tracker
python anticlick_families.py /tmp/tt_b3r/scenario_render /tmp/acw      # about 20 minutes
python anticlick_today.py    /tmp/tt_b3r/scenario_render /tmp/acw
python anticlick_study.py    /tmp/acw release_study.json listening
python amiga_grit_study.py   /tmp/tt_b3r/scenario_render /tmp/am amiga_grit.json
```

CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1. The driver renders in chunks that end exactly at each key or stop event;
its output is identical to a 32-sample block render on all 196 stems.

## Sources (OctaMED)

- [OctaMED, Wikipedia](https://en.wikipedia.org/wiki/OctaMED): two software-mixed channels per hardware channel;
  paired channels share hardware volume; loud samples distort.
- [amiga.org forum, "OctaMED 8 channel mode REALLY bad sounding!"](https://forum.amiga.org/index.php?topic=62569.0):
  shared volume; overflow without clipping; halving samples leaves about 7 bits (forum recollection).
- [OctaMED player routines, proplayer.doc (UADE copy)](https://fossies.org/linux/uade/amigasrc/players/med/proplayer.doc):
  `pro8player.a` plays 5 to 8 channel songs; HQ flag; load depends on the number of split channels.
- OctaMED manual (search excerpt only; the page could not be fetched): 15 768 Hz, and 28 867 Hz in HQ mode; in the
  later Mix mode "paired" channels no longer exist and each track has its own volume.
- [HivelyTracker mixing notes](https://discmaster.textfiles.com/file/21901/ht12_m68k.lha/HivelyTracker/Docs/mixingnotes.html?html=true)
  (search excerpt): halving to mix leaves 7 bits per voice.
