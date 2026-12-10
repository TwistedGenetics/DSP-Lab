# PB-008 round 13 listening set: real material (2026-12-10)

These eight files add to round 12's 61 files; they replace nothing. Listen to round 12's B (bass) and E1 (keyboard)
sets first, as asked there. This set answers the round 13 question: **do real chopped breaks and a real bass need the
release, and at which length does the click stop?**

- **Engine and settings.** Rendered by Twisted Tracker's own engine (b3.1/checkpoint-4, read only) with its test-only
  release tail. CLEAN 16-bit, 48 kHz, unity gain, no normalisation, no limiting. 16-bit mono WAV. Every file starts and
  ends in silence (checked by the script).
- **Material.** CC0 samples bundled with Sonic Pi: `loop_breakbeat`, `bass_dnb_f`, `bd_fat`, `drum_snare_hard`.
- **Script.** `scripts/product/twisted_tracker/pb008_r13_listening.py`.
- **What differs between files.** Within a set, only the release length differs. Everything else is identical. The
  incoming sound is never touched: each file differs from file 1 only by the old sound fading under the new one.

| File | What changes |
|---|---|
| `*_1_hard_cut_today.wav` | Today: the old sound stops dead at the next note |
| `*_2_cosine_0.5ms.wav` | 0.5 ms raised-cosine release of the old sound |
| `*_3_cosine_2ms.wav` | 2 ms |
| `*_4_cosine_3ms.wav` | 3 ms |

## F: real break chops (5.6 s each)

Two bars of 170 BPM jungle chops of `loop_breakbeat` on one track. Each 16th note (88 ms) starts a slice with 9xx, so it
cuts the slice before it, sometimes mid-sound. Kick and snare are on their own tracks for context.
- Cuts at 0.39 s and every 0.088 s after it, up to 3.03 s.
- The last slice then plays out.

**Listen for** ticks or a dry, "cut" edge at the chop changes in file 1, and whether they go in files 2 to 4. Also
listen for any softening or flam of the new hits in files 3 and 4.

## G: real bass retriggered (3.0 s each)

`bass_dnb_f` retriggered every second 16th: four notes, with kick and snare on their own tracks.
- The bass is cut at **0.48 s, 0.65 s and 0.83 s**.
- The last note then decays.

**Listen for** the click at those three points in file 1, and **from which file it stops**.

## What to tell DSP-Lab

For each set:
- the first file in which you no longer hear a click at the cuts;
- whether any file changes the drums' punch or the bass's attack.

Measurements of this material (product test 07) say:
- **real breaks:** 8 of 107 hard cuts at slice points, and 10 of 107 mid-sound, fail the provisional criterion, and 0.5 ms
  fixes them;
- **basses:** about 2 ms is needed.

Nothing in those measurements says what is heard: your ears decide.
