# OctaMED-authentic experiment: listening guide (round 14)

For listening, not a result. Nothing here is a default or proposed for integration. 8CH GRIT is unchanged. Nobody
has listened to these files yet, and this guide makes no claim about what can be heard.

Made by `scripts/research/octamed_r14_listening.py`. The product renders come from a read-only checkout at
b3.1/checkpoint-5 `ea44c8c`, built out of tree with the DSP-Lab driver `scenario_render`. The model is
`scripts/research/octamed_r14_model.py`. Details are in `docs/OCTAMED_AUTHENTIC_EXPERIMENT_R14.md`.

## Files (16-bit stereo, 48 kHz; each 6.64 s, 1.27 MB; 12.7 MB in all)

| File | What it is | Gain (dB) |
|---|---|---|
| `E1_break_bass/1_A500.wav` | Product: A500, 8-BIT on, 8CH GRIT off | -2.20 |
| `E1_break_bass/2_8CH_GRIT.wav` | Product: A500, 8-BIT on, 8CH GRIT on (the product's default A500 settings) | -2.20 |
| `E1_break_bass/3_OCTAMED_STD.wav` | Model: split-channel mixing at period 227 (PAL, 15 625 Hz), volume approach A | +3.86 |
| `E1_break_bass/4_OCTAMED_HQ.wav` | Model: the same at period 124 (PAL, 28 604 Hz) | +3.86 |
| `E2_sustained/1_A500.wav` | As above | -1.45 |
| `E2_sustained/2_8CH_GRIT.wav` | As above | -1.45 |
| `E2_sustained/3_OCTAMED_STD.wav` | As above | +4.59 |
| `E2_sustained/4_OCTAMED_HQ.wav` | As above | +4.56 |
| `E3_volume_A_vs_B/A_shared_pair_volume.wav` | Model, standard: one volume register per Paula channel (historical) | +4.59 |
| `E3_volume_A_vs_B/B_independent_track_volume.wav` | Model, standard: each track keeps its own volume (a modern departure) | +4.59 |

`files.tsv` has each file's loudness before and after, peak, sha256 and size.

## Material (identical in every variant)

- **E1, break and bass (8 tracks, 3 bars):**
  - Paula 0 (left): the CC0 breakbeat on track 1, with a bass (bass_dnb_f) on track 5. Both at volume 64.
  - Paula 1 (right): kick on track 2, snare on track 6. Both at 64.
  - Paula 2 (right): closed hats on track 3, an open cymbal on track 7. Both at 32 (a quiet pair).
- **E2, sustained (8 tracks, 3 bars):**
  - Paula 0: a synthesised Reese bass on track 1, a pad on track 5. Both at 64.
  - Paula 1: a sub on track 2, a second pad on track 6. Both at 16 (a quiet pair).
  - Paula 2: hats on track 3, at 40.
- **E3:** E2, except that on Paula 0 the pad asks for volume 24 and the Reese for 64. The Reese's second note (line
  24) sends its instrument number again. The pad fades out with 0C steps over the last bar (lines 32-47).

Common settings:
- The samples are 16 kHz data, played at C-3 = PAL period 214 (16 574 Hz). Everything is 0.61 semitones above the
  recording, the same in every file.
- Speed 6. The product runs at 122 BPM. The model runs at OctaMED tempo 6: a 320-byte buffer per tick, 20.48 ms
  (122.07 BPM-equivalent); HQ uses 584 bytes, 20.42 ms. Over 6 s the timing drifts by up to about 3.5 ms (standard)
  and 22 ms (HQ) against the product.
- Stereo separation is 0.2 (the product's default), applied after the mix.
- Each file goes through the A500 output stage: the product's own, or, for the model, the documented RC 4.42 kHz
  low-pass with a 5.2 Hz DC block.

## Gains

- **E1 and E2 (8 files):** one static gain per file, so that all eight have the same ungated K-weighted loudness
  over the whole file (ITU-R BS.1770 weighting, both channels): -13.66 (LUFS-like, no gating). The target is the
  highest at which every sample peak stays at or below -1 dBFS.
- The model plays each track at half level (the halving), so it needs about 6 dB more gain than the product.
- **E3 (A and B): not loudness-matched**, because the level change is the effect being studied. Both get one common
  gain, the E2 OctaMED standard file's +4.59 dB. Their loudness then differs: A -17.78, B -15.51.
- There is no limiting, no compression and no per-sample processing. Conversion to 16 bits is by rounding, with no
  dither. Each file has 10 ms of digital silence at each end; the first and last frames are exactly 0 (checked by
  test LAB-OMED-R14-10). The last 100 ms before the end padding is below -90 dBFS in every file.

## What to compare (no claims made)

- **1 against 2:** 8CH GRIT as the product does it today.
- **2 against 3:** GRIT against the authentic model. In the model:
  - the pair is read at 15.6 kHz with no interpolation;
  - the volume is applied after the 8-bit mix;
  - a one-shot stops at the last whole buffer.
  - The E1 hats and E2 quiet pair (volumes 32 and 16) are where round 13 measured the largest difference in
    quantisation (GRIT rounds after the volume; the model's ratio does not depend on volume).
- **3 against 4:** standard against HQ (the same arithmetic at about 1.8 times the rate).
- **E3, A against B** (the musical consequences of shared volume):
  - in bar 1 under A, the Reese plays at the pad's volume 24 (-8.5 dB);
  - from line 24 under A, the Reese's instrument number resets the register to 64, so the pad jumps by +8.5 dB;
  - from line 32 under A, the pad's fade takes the Reese down with it, to silence at line 47;
  - under B, the Reese stays at 64 throughout. The quiet pair (volume 16) is also quantised more under B.

## Links

The integrator checks each WAV on GitHub through the API before any link is given (CLAUDE.md).
