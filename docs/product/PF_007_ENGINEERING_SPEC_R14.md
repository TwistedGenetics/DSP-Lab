# PF-007 creative per-step fade-out: engineering specification (round 14, TASK.md section 7)

For independent review and the owner. **Provisional:** nothing is implemented, and no default changes. It builds on the
product's own `docs/engineering/PF_007_FADE_COMMAND_SPEC.md` section 8 (checkpoint 5, ea44c8c, read only) and DSP-Lab's
`PF_007_REVIEW_R13.md`. **Where they differ, the difference is marked; the round 14 instruction governs.**

## 1. Commands

| Command | Name | Value | Length |
|---|---|---|---|
| EFx | FADE OUT (TIME) | x = 1-F | 1, 2, 3, 4, 5, 8, 12, 20, 30, 50, 75, 100, 150, 250, 400 ms (round 14 table, provisional) |
| E3x | FADE OUT (TICKS) | x = 1-F | x ticks (2 500 / BPM ms each), fixed when the fade starts |

- **Differs from the product's section 8.2.** The product's table starts at 0.5 ms (EF1 = 0.5 ms, EF2 = 1 ms, ...) and has
  no 4 ms. Round 14's provisional table drops 0.5 ms and adds 4 ms (round 13: 0.5 ms does not treat a bass). The product
  table must change before implementation.
- E3x stays, subject to approval of the final mapping (the instruction).

**EF0 and E30, defined explicitly:**

| | Definition |
|---|---|
| **EF0** | **Does nothing.** No fade starts, no running fade is changed or cancelled, the note on the step (if any) plays as if the command were not there. It is stored and shown as written, and SAVE MOD drops it with the other E3/EF (section 5) |
| **E30** | **Fade over the rest of the step**: the ticks left in the step when the fade starts (from a step's first tick: SPD ticks, e.g. 6 ticks = 120 ms at SPD 6, 125 BPM). Its length is fixed when it starts (so Fxx or a tempo change later in the step does not stretch it). On a step with EDx, from the delayed tick: the remaining ticks. As the product's section 8.2 ("0 = the rest of the step") |

- "Either FX column; if both hold a fade on one step, the shorter wins" (product section 8.2) is kept.
- If a fade starts while another runs, the shorter remaining time wins (product section 8.8) is kept.

## 2. Behaviour (the product's section 3 and 8.7-8.8 retained)

- The fade acts on the sound **already sounding** on the track when the step is reached. It never touches a note
  written on the same step. That note starts on time, at full level, without a fade-in.
- With a note on the step, the old sound moves to a release tail and fades under the new one.
- Raised cosine, one shape, no setting (product proposal; round 13: 6-11 dB less click than linear at 1-5 ms).
- Counted in output samples from the step: live and RENDER WAV identical.

## 3. The investigations of TASK.md section 7

| Case | Specification | Evidence |
|---|---|---|
| **Long fades across consecutive notes** | Each new note on the track sends the sounding fade to a tail. With two tails a track, a third note within the fade takes over the older tail with a 1 ms raised cosine, never a cut | Round 13 (product test 07, section 4): 1 624 take-overs at 9.8 ms lines, largest step 0.0037 with 400 ms fades against 0.099 today |
| **Release-tail take-over under saturation** | A bounded pool, not hundreds of voices: 2 tails a voice (40) and **32** quick take-over slots (round 14 revision; 24 in round 13's candidate) | Product test 08, section 4: with 24 slots, **cuts happen from the sequencer alone** (400 ms fades with Mxx on more than 12 tracks: 240 cuts, -9.7 dB steps). With 32, no sequencer-only case cuts; only 41+ simultaneous key notes can. **Abrupt termination is not eliminated universally**: HELP must not claim it is |
| **Instrument envelope** | The fade gain multiplies the envelope. With the envelope ON, a note-off during a fade runs both, and the sound ends when either reaches silence. A fade on a note in its attack starts from the envelope's level (product section 8.7) | Specified, not measured. A product test renders the cases (product section 8.10) |
| **Tempo changes during a fade** | EFx is in milliseconds and is unaffected. E3x/E30 lengths are fixed in samples when the fade starts; Fxx or a host tempo change later does not stretch or shorten them (as ECx/EDx are fixed at their step) | Specified |
| **Song stop** | **New: STOP must not cut a fade or a tail dead.** Today `Player::stop()` cuts the 16 sequencer voices at once (`voices[i].active = false`) and leaves tails running. Proposal: on STOP, every sounding voice and every running fade or tail finishes over the anti-click release (the approved PB-008 length, 2 or 3 ms, raised cosine) instead of its own remaining length. Stop stays prompt (at most 3 ms) and clean | Source reading; not measured. The product decides; it also applies without PF-007 |
| **Pattern looping** (E6x, line loop, block loop, LIVE MODE) | A fade is an event of its step: when a loop plays the step again, the command acts again on whatever is then sounding. A fade running across the loop jump carries on in samples. No state is kept between passes | Specified |
| **Reverse playback** | The fade is a voice gain, independent of direction: a reversed note (U01) fades exactly like a forward one. The end-of-sample guard covers a reversed note reaching START | Guard: product test 08 (reverse = forward to within 0.1 dB) |
| **Heritage playback** | Songs without the commands render bit-identically in every model (the 152 heritage renders are a required test). The fade gain is applied after the 8/12-bit data conversion, as Paula's and the Akai's own volume are. It is **not** quantised to Paula's 64 volume steps: there is no historical fade command to be faithful to. Review question | Specified |

## 4. Separation from automatic anti-click protection

- Two features, two controls. The automatic release (PB-008, at retrigger and note-off, the approved fixed length) needs
  no command. PF-007 acts only where the user writes EFx/E3x.
- On a step with a fade command, the command's length replaces the automatic release for that event. They are not
  added together.
- A song with no fade commands sounds exactly as without PF-007, whether the automatic release is on or off.
- The end-of-sample guard is a third, separate rule. It applies at a sample's natural end, not at a step.

## 5. Compatibility

- **Legacy MOD import keeps its previous sound.** E3/EF were never played by this player, so removing them at import (with
  the note, product section 8.4) leaves every imported song sounding as before. Required test: a MOD containing E3x and
  EFx renders bit-identically before and after PF-007 (round 13 review).
- **Older TT songs (v39 and earlier):** E3/EF removed at load, with a note. They can never become fades.
- **SAVE MOD** must not write EFx or E3x (EFx would be ProTracker's invert loop, which rewrites sample data; E3x
  glissando). Both are left out, EF0 and E30 included. The existing "effects left out" note reports the count:
  "N fade commands (E3x / EFx) were left out: ProTracker would play them as glissando / invert loop."
- **Song format:** a song with fades is v40 (product section 8.5). Owner decision outstanding: v40 songs do not open in
  Beta 3.1 and earlier.
- **Songs without the commands:** written and played exactly as now.

## 6. Tests (in addition to the product's section 8.10)

1. EF0 on a step with and without a note, and with a fade running: output identical to the step without EF0.
2. E30 at SPD 6, 3 and 1, with Fxx later in the step: length = the remaining ticks at the start, unchanged by Fxx.
3. Saturation: 16 tracks, EFF on every step, Mxx moving every other note within 1 ms of the next line. With 32 quick
   slots: tailsCut = 0 (DSP-Lab reproduces this with its driver, product test 08).
4. STOP during an EFF fade: silence within the anti-click length, no step above the approved criterion.
5. Reverse note with EFx: identical to forward up to direction.
6. The 152 heritage renders and a MOD with E3x/EFx: bit-identical.

## 7. Open for review and the owner

- The EFx table: round 14's (from 1 ms) against the product's (from 0.5 ms).
- Quick slots: 32 (proposed) or 24.
- STOP behaviour (section 3).
- Heritage fade gain: unquantised (proposed) or Paula's 64 steps.
- v40 (owner).
