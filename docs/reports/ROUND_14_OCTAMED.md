# Round 14: OctaMED-authentic experiment, integrator summary (TASK.md section 8)

2026-12-10. Branch `r14/octamed`, based on `development/m2-advanced` @ `091e8b6`. Nothing was pushed.

What was not changed:
- **No product DSP, default or heritage baseline.** 8CH GRIT is unchanged, and nothing is proposed for integration.
- **The product repository.** It was read only, at `ea44c8c`, and built out of tree in `/tmp/oct_build`.

Full document: `docs/OCTAMED_AUTHENTIC_EXPERIMENT_R14.md`.

## Commits

- `ad7c970`: the model, study and listening scripts, tests LAB-OMED-R14-01..10, and the study JSON.
- `9f4a3d0`: the listening set (10 WAVs, force-added), `files.tsv` and `LISTENING_GUIDE.md`.
- The next commit adds the two documents.

## Files

- `scripts/research/octamed_r14_model.py`, `octamed_r14_study.py`, `octamed_r14_listening.py`
- `tests/analytic/test_research_octamed_r14.py`: 10 passed; with round 13's file, 14 passed.
- `results/research/octamed_r14/octamed_r14_study.json`
- `results/research/octamed_r14/listening/`: the 10 WAVs (12.7 MB), `files.tsv`, `LISTENING_GUIDE.md`
- `docs/OCTAMED_AUTHENTIC_EXPERIMENT_R14.md`, and this file

## Key findings

**Primary source.** The 5-8 channel player's own source was found: `pro8player.a` 6.0 (RBF Software, 1995). Two older
routines were used to cross-check it. It was read, not executed. It verifies:
- **Mixing period:** 227 standard, 124 HQ, written without any PAL/NTSC check. So the mixing rate on PAL is 15 625 Hz
  (28 604 Hz HQ), not the manual's 15 768 Hz (28 867 Hz), which are the NTSC figures. The PAL figures are no longer
  estimates of the player: they are its verified period on the PAL clock.
- **Buffers:** one buffer per tick, its length set by tempo 1-10. The libxmp/OpenMPT tempo table matches NTSC timing
  exactly (10 of 10 tempos).
- **Reading and mixing:**
  - no interpolation, and the fraction is dropped at each buffer end, so split tracks play 0.2-17.6 cents flat;
  - an 8-bit add that wraps;
  - a one-shot loses up to one buffer (about 20 ms) at its end.
- **Volume:** one volume register per pair. Instrument numbers reset it to 64; 0C overwrites it after them, in track
  order.

Still unknown:
- the halving's rounding;
- how slides start on split tracks;
- Paula's volume law (assumed linear);
- version 7.0 differences;
- a hardware or emulator reference.

**Volume A against B:**
- **A (shared):** the pair's error ratio is the same at any volume (36.7 dB). But one track's volume, fade or
  instrument reset moves its partner: -8.5 dB, +8.5 dB, and silence in E3.
- **B (independent):** each track keeps its volume. To stay 8-bit it must scale before the sum, which costs 3.7-6.7 dB
  of error ratio per halving of volume (16.0 dB at volume 4), the same mechanism as GRIT's low-volume loss.
- Compatibility: OctaMED songs sound as on the Amiga only under A; existing Twisted Tracker songs keep their mix only
  under B.

## Listening set

All files are in `results/research/octamed_r14/listening/`: 16-bit stereo, 48 kHz, 1 274 924 bytes each. The first
and last frames are exactly 0 (10 ms padding). Nothing has been heard.

| File | Gain (dB) |
|---|---|
| E1_break_bass/1_A500, 2_8CH_GRIT | -2.20 each |
| E1_break_bass/3_OCTAMED_STD, 4_OCTAMED_HQ | +3.86 each |
| E2_sustained/1_A500, 2_8CH_GRIT | -1.45 each |
| E2_sustained/3_OCTAMED_STD | +4.59 |
| E2_sustained/4_OCTAMED_HQ | +4.56 |
| E3_volume_A_vs_B/A_shared_pair_volume, B_independent_track_volume | +4.59 each |

- **E1 and E2:** ungated K-weighted loudness matched to -13.66, sample peaks at or below -1 dBFS.
- **E3:** one common gain, not matched, because the level change is the effect being studied.
- **Links:** the integrator verifies each WAV through the GitHub API before giving links.

## Decisions requested

1. **Owner:** keep developing the OctaMED-authentic option as a separate experiment? If so, choose:
   - A (historical);
   - B (documented departure);
   - or both, with A offered for OctaMED imports.
   - Also PAL (15 625 Hz) as the default clock, or NTSC to match the manual and other replayers.
2. **Owner, listening:** E1, E2 and E3 (after the round 12 and 13 sets).
3. **Reviewer:** whether reading the source is enough to treat the period, buffer, interpolation and volume points
   as verified, or whether an emulator run (UADE with the original replay) is required first.
4. **Reviewer:** whether an aid that flags conflicting volumes on a pair under A is worth specifying.

## Not done, and why

- **The full Soundstudio manual mixing-rate section.** The discmaster copies refuse automated readers, and Aminet
  downloads are blocked by this machine's network policy. The player source now gives the periods directly.
- **The emulator or hardware reference (UADE).** Its source host refused this machine, and no public measurements
  were found. It is the recommended next step.
- **pro8player 7.0 (Soundstudio).** Not found readable here.
- **Not modelled:** volume slides (the semantics are unknown) and the player's latency.
- **CI:** none run. The routine run happens when the integrator pushes.

## Proposed entries (for the integrator; not edited here)

- **STATUS, Implemented, awaiting review:** "OctaMED r14: player source (pro8player 6.0) read; model, A/B volume
  study, listening set E1-E3 (10 files)."
- **LIMITATIONS_REGISTER:**
  - the OctaMED model rests on reading the source; there is no emulator or hardware reference;
  - the halving's rounding, slide semantics and volume law are unknown;
  - the HQ table rests on one copy.
- **CHANGELOG:** the round 14 OctaMED experiment (research only).
