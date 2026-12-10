# Twisted Tracker engineering handover from DSP-Lab (round 14, TASK.md section 16)

For the Twisted Tracker development session, via the owner. DSP-Lab has not changed the product repository: everything
below is a DSP-Lab diff, design or specification, made against a read-only checkout of `b3.1/checkpoint-5` (ea44c8c,
engine identical to checkpoint 4). **Nothing here is approved.** The owner decides; ChatGPT reviews; production DSP and
every heritage baseline stay as they are until then.

## 1. What to take, in one table

| Item | DSP-Lab artefact | State | Default when integrated |
|---|---|---|---|
| PB-008 fixed release at retrigger and note-off | the product's own release tail (`setTailStudy`), raised cosine | Candidates 0.5, 2 (primary) and 3 ms (alternative); listening decides | Off until approved; off in heritage models |
| Natural end-of-sample guard | `scripts/product/twisted_tracker/end_guard_candidate.diff` | Experimental, in-engine, validated in DSP-Lab (product test 08, section 3) | Off; off in heritage models; region ends off |
| Active tails (busy masks, 1 ms take-over, key-voice take-over) | `tail_active_candidate_r14.diff` (supersedes round 13's) | For source review and a test-only build | Only acts when tails are on |
| Sample browser release | `docs/product/BROWSER_RELEASE_DESIGN_R14.md` | Design only | Off until approved |
| PF-007 fades | `docs/product/PF_007_ENGINEERING_SPEC_R14.md` | Specification | Only where the user writes a command |
| OctaMED-authentic option | `docs/OCTAMED_AUTHENTIC_EXPERIMENT_R14.md` | Research, not proposed for integration | 8CH GRIT unchanged |

The two diffs apply to ea44c8c alone or together, in either order (`git apply --check`, both orders tested).

## 2. PB-008 fixed release

- Keep all three candidates in the product's test build: 0.5, 2 and 3 ms. One fixed length for all material (round 13).
  No pitch- or class-dependent length.
- The incoming sound is never touched: no fade-in, no limiting, sample-accurate start, pitch and playback unchanged.
- Expect the summed peak while both sound (up to about +4 to +6 dB for a few ms; round 13). It is not to be hidden.
- **Slice-point flam (round 14):** with the product's own slicer it is small and rare. It needs PLAY THRU, 9xx or a whole
  loop retriggered at a hit; default slice playback cannot produce it. The worst cases come from slice points that
  `detectSlices` puts inside a hit (36 of 159 in the CC0 breaks, median 7 ms late). If the owner hears them as a problem,
  the simplest fix is in the slicer (step a late point back to the start of its rise), not in the player.

## 3. End-of-sample guard (in-engine)

Behaviour (`end_guard_candidate.diff`):
- raised cosine over the last G ms of **output** time, at the voice's current speed every sample;
- a voice gain after the 8/12-bit conversion: the sample data is never touched;
- decided once, when the window opens, by `edge`: the end frame's value above -60 dBFS, or its step above -40 dBFS, in
  either channel;
- never on a loop;
- forwards at END or the data's end, backwards at START;
- slice/selection region ends only with a separate switch;
- no guard on notes shorter than 4 G.

For the product:
- **G:** 1 to 2 ms; listening decides.
- **Region ends: off.** On, it would dip 117 of 159 seamless in-order slice joints.
- **Heritage models:** off by default (A500/A1200/A4000, S950), as the policy requires. In A500, a decayed sample's 8-bit
  residue trips `edge`.
- **Required tests:**
  1. with the guard off, bit-identical renders, including the 152 heritage renders;
  2. a sub ending at a crest, C-1 to C-5, with a slide and with vibrato: at most -45 dB at 2 ms;
  3. decayed real samples and loops: unchanged;
  4. reverse, START/END;
  5. a stereo sample with different channel endings.

DSP-Lab's results (product test 08) are the reference values.
- **Known limits:**
  - one gain for both channels (a clean channel is faded with a clicking one);
  - A500 at C-1/C-2 keeps -25 to -34 dB;
  - gapped slice ends keep today's click while region ends are off.

## 4. Active tails, key-voice take-over and saturation

`tail_active_candidate_r14.diff` (round 13's candidate plus two changes):
- 32 quick take-over slots instead of 24;
- the full-mask test written so 32 does not shift a 32-bit value by 32 (undefined behaviour in round 13's version).

Unchanged from round 13:
- busy masks visited in today's order, so it is bit-identical when nothing is taken over;
- a 1 ms raised-cosine take-over fade;
- key voices go to tails when taken over;
- fixed storage: no allocation and no lock on the audio thread.

Verified: with the study off it is bit-identical to the product (5 scenarios), and its saturation results equal the
32-slot reference build.

**Saturation, for HELP and the specification. Do not claim that abrupt tail termination is eliminated:**
- 2-3 ms anti-click tails: the sequencer never takes over (ticks are at least 9.8 ms apart).
- 400 ms creative fades: 16 tracks take over every tick. With 24 slots there are cuts:
  - from the sequencer alone (Mxx on more than 12 tracks);
  - with a chord of 17 or more keys on the same tick.
- With 32 slots no sequencer-only case cuts (2 x 16 tracks is the most within 1 ms). Only 41 or more simultaneous key
  notes cut; 64 one sample apart cut 24.
- A cut is counted (`tailsCut`). Expose it in Diagnostics.

**Cost (indicative, shared 2-CPU Linux).**
- Worst case: 20 voices + 40 tails + 32 quick = 92 sample-voice renders a sample.
- Saturated at 48 kHz with 256-sample blocks: 33 % of real time in the worst block (study off: 11 %).
- At 192 kHz: 98 %.
- **Native measurement is needed** at the next scheduled authorised build, on macOS ARM64 and Windows x64, at 48, 96 and
  192 kHz with 16 to 512-sample blocks. Run the product's own study tool, or DSP-Lab's `pb008_r14_tail_worst.py`
  pointed at a test-only build.

## 5. Song stop (new finding, outside the candidates)

- `Player::stop()` sets the 16 sequencer voices inactive at once: a hard cut on STOP. Tails keep running.
- Proposal (product decision): on STOP every sounding voice, fade and tail ends over the approved anti-click release.
  That is at most 3 ms, so STOP stays prompt.

## 6. Sample browser

`BROWSER_RELEASE_DESIGN_R14.md`:
- two preview tails; the new audition starts at once at full level;
- a 1 ms take-over when navigation outruns the release;
- a retire list, so a buffer is freed on the message thread only after its tail has finished. Today's immediate free
  would become a read after free once tails exist.
- **Length:** 5 ms provisional (3 ms alternative). The browser is not a heritage path.
- Tests: no delay; bit-identical first block; ASan; 1 000 switches at 1 ms.

## 7. PF-007

`PF_007_ENGINEERING_SPEC_R14.md`. For the product's own spec (section 8):
- **The EFx table changes.** Round 14's provisional table starts at 1 ms and has 4 ms: 1, 2, 3, 4, 5, 8, 12, 20, 30, 50,
  75, 100, 150, 250, 400 ms. The product's starts at 0.5 ms.
- **EF0:** does nothing (no fade, nothing cancelled). **E30:** the rest of the step, fixed at the start.
- 32 quick slots (section 4); STOP (section 5).
- MOD import keeps its sound (E3/EF removed with a note); SAVE MOD leaves out every E3x/EFx, EF0 and E30 included, and
  reports the count.
- Separate from the automatic release: a step's fade command replaces it for that event. A song without commands sounds
  exactly as before.

## 8. OctaMED-authentic playback (information only)

From the 5-8 channel player's own source (`pro8player.a` 6.0, read, not run; no emulator or hardware reference):
- The player writes period 227 (HQ 124) without a PAL/NTSC check: 15 625 Hz (HQ 28 604 Hz) on a PAL Amiga. The manual's
  15 768 / 28 867 Hz are NTSC figures.
- No interpolation. The position's fraction is dropped each buffer, so split tracks play 0.2-17.6 cents flat. The pair is
  summed with an 8-bit add that wraps.
- One volume register per pair (approach A). A one-shot loses up to one buffer (about 20 ms) at its end.
- **8CH GRIT is unchanged and stays so.** An authentic option would be separate, with volume approach A (authentic) or B
  (independent track volume, a documented departure). Owner decision; no integration proposed.

## 9. Native verification at the next scheduled authorised build

No redundant builds: DSP-Lab asks for nothing until the product's next scheduled build. At that build, a test-only
configuration with both diffs applied and the studies switched by their existing test hooks would let DSP-Lab measure
natively:
1. the end guard's table (product test 08, section 3);
2. the take-over and saturation table (section 4);
3. per-block cost (section 4);
4. round 13's 1e-5 tolerance check.

The application build itself stays as it is.
