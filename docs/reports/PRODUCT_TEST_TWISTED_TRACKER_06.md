# Product test 06: PB-008 on musical material, the product's own release tail measured, and OctaMED primary evidence (2026-12-09)

Under OWNER-030. Product: Twisted Tracker, **read only, not modified**. Engine sources: `b3.1/checkpoint-3` (cc9c6f7),
built with its test-only `Player::setTailStudy` switched on from a DSP-Lab driver. With the switch off, all 98
renders of the earlier validation set are bit-identical to Beta 3. Linux x64, GCC, Release, 48 kHz. No product build was
requested. **The assistant cannot listen.** All material is synthetic (named in the listening guide).

## 1. Summary

| Scenario | Defect confirmed? | Mechanism | Covered by the product's study tail? | Measured shortest effective release (provisional) |
|---|---|---|---|---|
| 1. Natural sample termination | **Only for samples that end away from zero** | the voice plays to the true end (no premature stop), holds the last value and stops; the step equals the last sample value. A sample ending at zero ends cleanly (-89 dB) | **No** (a sample's own end is not a cut) | a 1 to 2 ms fade before the end, only when the last value is away from zero |
| 2. Keyboard audition, key release (envelope off) | **Yes** | "classic tracker: OFF cuts" | Yes | raised cosine **3 ms** (5 ms leaves nothing measurable) |
| 2b. Keyboard, a fifth held key takes a sounding key voice | **Yes** (+47 dB above 5 kHz) | the key voice is wiped (`v = Voice{}`) | **No**: a gap in the study | not measured |
| 3. Browser stop, pause, switch | **Yes** (replica) | the browser player has no fade at all | No (a different player) | raised cosine **2 to 3 ms** at stop and pause (reconstruction) |
| 4. Sequencer: a note cut by a note on its track | **Yes** on sustained and tonal material, masked on drums | one voice per track; the new note replaces the old at once; **the envelope cannot help** (with it on, the click is the same: +0.3 dB) | Yes | **sustained bass: 3 ms. Drums: 0.5 to 1 ms. Chopped breaks at slice points: none needed** (masked) |

**The click at the end of every example in last round's file 2 was mine.** The examples ended at 0.64 of full scale
and dropped straight into silence. File 3 also had an edge at the start of each example. Every new file is checked by
the script to start and end in silence.

## 2. Listening files (verified on GitHub after the push; links in the round report)

`results/product/twisted_tracker/2026-12-09_pb008_round12/listening/`: 61 WAV files and `LISTENING_GUIDE.md`
(playback order, durations, timestamps for every listening point, what to listen for).

- **Five engine sets**, each as six separate files: hard cut (today), then raised cosine 0.5, 1, 2, 3 and 5 ms.
  - A: termination, 14.0 s.
  - B: bass retrigger, 16.0 s.
  - C: drums, 12.0 s.
  - D: jungle at 170 BPM, 9.6 s.
  - E1: keyboard audition, 13.2 s.
- **E2, browser audition, 11.0 s.** A replica of the product's browser player, labelled REPLICA: not the product.
- **Extras:**
  - envelope ON (bass and drums);
  - the A500 model (bass and jungle);
  - a reconstruction of an end-of-sample guard.
- **Blind A/B:** 10 files, each candidate against 5 ms on the bass and jungle sets, with the answer key in its own
  folder.
- Unity gain everywhere, no normalisation or limiting. Largest peak 0.85.

## 3. Sequencer and keyboard: measurements (CLEAN 16-bit, envelope off, product's tail)

Energy above 5 kHz that the event adds, relative to the music around it, worst event in the set
(`added_hf_re_music_db_5000`; "none" = nothing added):

| Set (events) | Hard cut | 0.5 ms | 1 ms | 2 ms | 3 ms | 5 ms |
|---|---|---|---|---|---|---|
| B bass retrigger (15) | **-4.7 dB** | -39.8 | -51.0 | -64.0 | -73.5 | none |
| C drums (19) | -10.7 | -28.0 | -25.3 | -31.8 | -31.2 | -29.9 |
| D jungle 170 (53) | none | none | none | none | none | none |
| A note-offs (2) | -8.9 | -44.2 | -54.3 | -64.3 | -72.5 | none |
| E1 key releases (17) | -5.6 | -40.7 | -52.2 | -62.2 | -71.9 | none |

The same above 2 kHz: bass +0.1, -17.6, -31.3, -43.2, -49.0, -49.7 dB; key releases -0.8, -18.4, -32.4, -44.1,
-50.8, -60.2 dB.

- **Raised cosine against linear (1 ms):** bass, linear leaves -30.6 dB, cosine -51.0. **Linear at 5 ms (-37.7) is
  worse than cosine at 1 ms.**
- **Drums:** the incoming hit masks the cut once the release is 0.5 ms or more. What remains (about -25 to -30 dB) is
  the old drum's own high-frequency content carrying on for a few milliseconds. It is content, not a click.
- **Jungle chops at slice points:** a hard cut adds nothing measurable. Releases change nothing (energy above 2 kHz
  relative to the hard cut: median +0.04 dB, worst +1.0 dB at 1 ms).
- **Overlap peak** where a new note follows: at most +1.4 dB (2 ms), +1.8 (3 ms), +2.0 (5 ms), on jungle chops.
  - Whole-file peaks rise by at most 0.11 dB, RMS by at most 0.01 dB. Nothing approaches clipping.
  - There is no limiting to hide it: the product's safety limiter at 0.9 is never reached.
- **Incoming attack and timing:** the product's tail never touches the incoming note. Every event time was found where
  the renders with and without the tail first differ. The tail only adds the old sound from that sample on.
- **Provisional relative criteria** (step at most 2 times the music's own; at most +3 dB above 5 kHz), events passing:
  - hard 69 of 106;
  - 0.5 ms 73; 1 ms 75; 2 ms 90; **3 ms 105**; 5 ms 106;
  - linear 5 ms 73.

  The single 3 ms failure is a bass cut at +5.9 dB "heard" re a near-silent high band. Its level relative to the music
  is -73.5 dB.

  **The criteria are not validated.** Whether -50 or -65 dB relative to the music is audible is exactly what the
  listening files are for.
- **The -40 dB absolute step criterion** stays rejected as universal: drums never meet it, and it does not rank the
  shapes correctly.

**Envelope on** (owner's report confirmed): bass hard cut with the envelope on is +0.3 dB against off, so no help. The
product's tail reduces it by a median of 29 dB (1 ms) and 34 dB (2 ms).

**Heritage models, bass set** (energy above 2 kHz at the events, median against their own hard cut):

| Model | Hard cut → 1 ms | 2 ms | 5 ms |
|---|---|---|---|
| CLEAN 8-bit | -20.4 dB | -20.7 | -20.3 |
| A500 (8-bit, 8CH GRIT) | -10.8 | -11.0 | -10.2 |
| S950 | -28.1 | -30.7 | -30.9 |

The 8-bit floor and GRIT limit what any release can remove.

## 4. The product's implementation against DSP-Lab's reconstruction

- **Same click energy.** In CLEAN the product's tail and a plain gain on each note differ only inside the release
  (from the event to about 40 samples past it). Their energy above 5 kHz at the events differs by a median of +1.1 dB
  at 1 ms, within -0.6 to +2.5 dB at every length. The difference is the product's band-limited stepped voice: its fade
  advances at the sample's own rate.
  - So the round-11 reconstruction predicted the real implementation to within about 2 dB.
- **Live against offline:** bit-identical at block sizes 32, 256 and 1024, tail off, 1 ms and 5 ms.
- **Processing cost:** with the study switch on, the whole engine takes 14 to 15 % longer, whatever the length (1.36 %
  to 1.56 % of real time here).
  - The cause is the loop over all 40 tail slots on every sample, even when none is sounding. It is bounded; a count of
    active tails would remove most of it.
  - No allocation or lock in the code path (read in the source; the product's own count is 0).
- **Tail take-over:** never with releases of 5 ms or less in any set (the sequencer's shortest line is 9.8 ms).
  - Forced with a 30 ms release on a roll every 9.8 ms: 21 tails taken over.
  - The largest step at a note becomes 0.070, larger than the hard cut's 0.057.
  - **A tail taken over is cut dead and clicks.** It matters for PF-007's long fades (section 8), not for anti-click
    lengths.

## 5. Natural termination (scenario 1)

Each cause the review listed, checked:

| Cause | Finding |
|---|---|
| Non-zero final sample values | **The cause.** The sub that ends at a crest clicks at its end: -5.5 dB re the note above 2 kHz, in every model (CLEAN 8-bit -5.5, A500 -8.2, S950 -5.1) |
| Premature voice termination | **No.** Played length equals the sample's length (115 201 of 115 200 samples for the sub; others within the fade-to-zero) |
| Resampler state discarded | No: interpolation needs nothing after the last frame |
| Output filter state discarded | No: the model filters run on the mix and are not reset |
| Envelope termination | **Not involved.** At the sample's end the voice stops whatever the envelope stage (source) |
| Interpolation at the final frame | It holds the last value (the next index is clamped to the last), then stops. That is why the step equals the last value |
| Artificial boundaries in the listening files | **Yes, in round 11's file 2** (see section 1). None now |

**End guard (DSP-Lab reconstruction):** a raised-cosine fade over the last N ms before the end, applied only when the
last value is away from zero:

| Guard | None | 0.5 ms | 1 ms | 2 ms | 5 ms |
|---|---|---|---|---|---|
| Energy above 2 kHz re the note | -5.5 dB | -24.0 | -39.0 | -52.7 | -69.3 |

On samples that already end at zero it changes nothing that matters (sub -89.4 → -90.5 dB at 1 ms). A guard keyed on
the last value leaves clean samples untouched. That fits "avoid altering samples that already terminate cleanly".

## 6. Answers to the product session's five questions

1. **Subtraction method:** sound, for what it isolates (the old sound's ending, with the new note excluded). It
   overstates the audible click where the incoming note masks it: drums, and jungle chops above all. Report both
   figures; this report does.
2. **Build-up worst cases:**
   - In-phase bass under a kick is a fair worst case for overlap peak.
   - On musical material the measured peak rise is smaller (≤ 2.0 dB at 5 ms) than the product's synthetic worst case
     (4.8 dB).
3. **0.5 ms against 1 ms:** neither is enough for sustained bass (-40 and -51 dB against -64 at 2 ms and -74 at 3 ms).
   Raised cosine beats linear at every length measured.
4. **Tails on stepped models:**
   - They help: A500 -11 dB, S950 -28 to -31 dB.
   - They stay off by default for heritage, as owner direction requires.
   - Optional only, and the 152 heritage renders must stay bit-identical with them off (their check passes today).
5. **Ableton:** not measured (no Ableton here). Secondary evidence only:
   - Simpler's One-Shot mode replaces the envelope with fade-in and fade-out controls.
   - A user reports clicks when a one-shot or a single-voice Classic-mode Simpler is retriggered before it ends.

   So Ableton is click-free only with its fades, release or polyphony set to allow it. **Owner's own Simpler renders
   of the same samples are needed** to compare like with like.

## 7. Recommendation by playback model (for review; no defaults changed)

| Path | Recommendation |
|---|---|
| CLEAN, sequencer | Release tail, raised cosine. **3 ms** from this material (2 ms if listening says so). Off by default until owner approval |
| Keyboard audition, every model | 5 ms raised cosine on key release and **on key-voice take-over** (the study does not cover take-over yet). Audition only, never in a render |
| Browser, every model | 3 to 5 ms raised cosine on stop, pause and switch, in the browser player. Needs the deferred-free design the product proposed |
| A500, A1200, A4000, S950, S1000, sequencer | Optional protection, **off by default**; with it off the heritage renders stay bit-identical |
| Natural end (any model, optional) | 1 to 2 ms guard only when the last sample is away from zero |
| Incoming note | No fade-in anywhere |

## 7a. Further recommendations for the product session

- Cover the key-voice take-over in the tail (`jamNoteOn`).
- Keep a count of active tails, so that an idle study costs nothing.
- Do not cut a sounding tail dead on take-over: fade it, or allow a third slot.

## 8. PF-007 review (EFx milliseconds, E3x ticks)

1. **Keep it separate from anti-click.** It is right that a written command never changes a song without one. The
   "fade commands" marker that keeps imported E3x and EFx inert is sound.
2. **Units:** milliseconds (EFx) for anti-click-length fades and ticks (E3x) for musical fades is the right split.
   - The EFx table starts at 0.5 ms; measured above, 0.5 ms is not effective on bass.
   - Suggest the first entries be 1, 2, 3 and 5 ms.
3. **Retrigger with long fades: a defect in the design as specified.** With two tails per track and fades up to
   400 ms, notes on consecutive lines will take over sounding tails.
   - The study cuts them dead, and that clicks (section 4). The spec promises "takes over the older one with a 1 ms
     fade"; the study code does not do that yet.
   - Either implement that 1 ms take-over fade (and measure it), or size the tail pool to the longest fade at the
     fastest line.
4. **Envelope interaction:** "whichever reaches silence first" is clear. Measure a release that is still running when
   the fade ends.
5. **Heritage:** acceptable as a written musical choice in any model. A song without the command renders bit-identical.
6. **Shape:** raised cosine up to about 5 ms is supported by these data. For longer creative fades, the shape is a
   musical choice, not a click question.

## 9. Amiga: OctaMED 5 to 8 channel mode, primary evidence

The OctaMED V2.0 documentation is a primary source, read through a CD archive copy. It confirms the following:

- **Which channels are split:**
  - In 5-channel mode only tracks 0 and 4 share a channel; tracks 1 to 3 are normal DMA channels.
  - In 6-channel mode tracks 2 and 3 stay high quality.
  - In 7-channel mode only track 3 is unsplit.
  - In 8-channel mode all four are split.
- **Halving:**
  - Samples loaded in 5 to 8 channel modes are halved automatically.
  - Unhalved samples work on DMA channels, or on a split channel whose partner is silent.
  - Two unhalved voices together on a split channel make loud noise.
- **Volume:** each hardware volume register is shared by a pair (0 and 4, 1 and 5, ...), so a volume command on one
  track also changes its partner.
- **Quality:** split channels have reduced quality and usually some distortion, worse on bright samples; the audio
  filter may help.

| Question | Original (status) | Twisted Tracker today | Match? |
|---|---|---|---|
| Halving | the sample data is halved on load (**primary**) | the pair sum is halved and rounded to 8 bits | the 7-bit result matches at full volume |
| Volume before or after the mix | the hardware register acts on the mixed pair (**primary**: shared by the pair) | per-track volume applied **before** the 8-bit rounding | **No**: the product loses about 7 dB of signal-to-error per halving of volume; the original does not |
| Quantisation and panning | each pair plays on one hard-left or hard-right Paula channel (hardware architecture) | rounding after stereo narrowing, per side | **No** at the default separation (5 to 10 dB worse) |
| Four against eight channels | 4-channel mode: no software mix; 5, 6, 7: only some channels split (**primary**) | GRIT on every track whatever the track count | **No** for 4 to 7 tracks |
| One or two voices in a pair | halved either way (**primary**) | halved either way | Yes |
| Software mixing rate | 15 768 Hz, 28 867 Hz in HQ mode (excerpt of the manual's own text; page not retrievable) | not modelled | **No** (not modelled) |
| 8-BIT with 8CH GRIT | 8-bit samples halved to 7 bits | 8-bit truncation, then volume, then 7-bit rounding of the sum | partly |

**No change was made.** The 8-bit conversion and 8CH GRIT remain as they are. The three "No" rows are now based on the
original's own documentation, apart from the panning row (hardware architecture). They are evidence for the owner's
decision; hardware measurement would settle the remaining detail.

## 10. 808 and 909: the 2 ms raised-cosine drum tail

**Not done this round.** The drum synth's study modes have no raised-cosine tail, and a reconstruction needs its single
hits rendered in place. The 3 ms correction is retained; no drum change. Next round, if wanted.

## 11. Limitations

- Synthetic material only. No licensed real breaks or kicks were available.
  - The jungle result (no click at slice points) may not hold for real breaks that are chopped mid-sound, or that have
    reverb or cymbal wash.
  - A few of your own samples, used locally and not committed, would close this.
- No Ableton comparison (no Ableton here).
- Browser figures are a replica and a reconstruction.
- Event figures are CLEAN 16-bit. Other models are given only relative to their own hard cut.
- "Effective" rests on provisional measures; listening decides.
- One machine (Linux). Native builds not measured.
- The OctaMED mixing-rate figure is from a search excerpt of the manual, not a page read in full.

## 12. Reproduce

```
cmake -S scripts/product/twisted_tracker -B /tmp/tt_cp3 -DR=<product checkout at cc9c6f7> -DREHIT_STUDY=ON -DTAIL_STUDY=ON -DCMAKE_BUILD_TYPE=Release
make -C /tmp/tt_cp3 scenario_render
cd scripts/product/twisted_tracker
python pb008_render.py    /tmp/tt_cp3/scenario_render /tmp/pb      # about 45 s
python pb008_study.py     /tmp/pb /tmp/pb/study.json                # about 7 min
python pb008_listening.py /tmp/pb <out dir>
```

CPython 3.13.18, NumPy 2.5.3, SciPy 1.18.1. Results: `results/product/twisted_tracker/2026-12-09_pb008_round12/`.
Tests: `tests/analytic/test_product_pb008_tools.py`.

Sources: OctaMED V2.0 documentation (discmaster archive copy of `OctaMED2.0.doc`); for Ableton, Sound On Sound's
Simpler article and an Ableton forum thread (secondary).
