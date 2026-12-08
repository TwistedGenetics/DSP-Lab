# Practical product audio testing with DSP-Lab (clicks, retriggering, regression)

Prepared on 2026-12-08 for testing Twisted Tracker: the reported 808 and 909 clicking, sample retriggering and audio
regression. DSP-Lab works on **rendered WAV files only**. It does not read or change any product repository, and it
needs nothing installed or configured on the Mac or PC beyond what DSP-Lab already uses.

**Update, 2026-12-08 (OWNER-024):** Twisted Tracker is the new name of Paula's Revenge, and read-only access to its
repository is authorised. Its engine builds headless outside the repository, so DSP-Lab now makes the renders itself:
see `scripts/product/twisted_tracker/` and `docs/reports/PRODUCT_TEST_TWISTED_TRACKER_01.md`.

Everything here **measures**. Nothing decides on its own that a sound is wrong. The Heritage DSP Protection Policy
applies: Amiga, Akai and 8-bit characteristics (stepping, quantisation, imaging, intentional aliasing, hard voice
cuts that the original machines make) are described, never reported as defects. The policy's genuine-defect list,
"no unintended dropouts or accidental discontinuities", is what these tools give evidence for.

## 1. What exists

| Need | Tool | Module |
|---|---|---|
| Find clicks and dropouts in a render | `scripts/product/audio_check.py clicks` | `analysis/discontinuity.scan` |
| See what happened at each trigger | `clicks --triggers …` | `at_triggers` |
| Measure what a retrigger does to the voice already sounding | `audio_check.py retrigger` | `retrigger` |
| Compare a new render with a reference render | `audio_check.py compare` | `compare` |
| Keep a set of reference renders and detect any change | `audio_check.py golden record / verify` | sample SHA-256 manifest |
| Aliasing of oscillators and samplers | M2.3 Stages A–D (`aliasing_entry.identify`, `oscillator_models`) | candidate, configuration 8.0.0 |

Tests: `tests/analytic/test_discontinuity.py` (15 tests, 4 mutations), all on synthetic fixtures.

## 2. Renders needed from Twisted Tracker (the one thing DSP-Lab cannot produce itself)

Offline renders (bounces) as WAV, at the project sample rate, with no master effects, limiter or dither:

1. **Single hit:** one 808 kick alone, ringing out fully. Same for each 909 sound that clicks. This is the template.
2. **Retrigger pattern:** the same sound triggered again while it is still sounding (for example every 1/16 at the
   tempo where the click is heard), with the trigger times (rows and tempo, or seconds).
3. **The clicking case as heard:** the shortest pattern that reproduces the click.
4. **Per playback engine:** the same three for each engine or mode in question (clean, 8-bit, Akai-style), so that
   an engine's intended character is measured separately from a fault.
5. For regression: any renders to freeze as references.

## 3. How to read the results

**`clicks`** lists events where a sample departs sharply from the line through the two samples before it, relative
to how rough the signal is locally.
- `onset_from_silence`: a sound starting. Expected for every drum hit. A large `step` here means the sample itself
  starts away from zero (a click baked into the sample start, or a start offset).
- `within_signal`: a jump while sound is already playing. At a trigger time this is the retrigger itself; elsewhere
  it is unexplained and worth a look.
- `stop_into_silence`: a sound cut off without a fade (note-off, sample end, voice stolen).
- `dropouts`: digital silence inside a sounding signal.
- `texture`: how stepped the signal is. A held, coarsely quantised signal (8-bit engine) sets its own steps as the
  scale, so its normal stepping is not listed.

**`retrigger`** removes the new hits and looks at the voice that was already sounding:
- `cut_fraction` ≈ 1: the old voice was cut to zero in a single sample. The click's size is `cut_step` (the old
  voice's value at that instant). An 808 kick has a long, loud, low-frequency tail, so a one-sample cut lands on a
  large value: this is the classic cause of retrigger clicks on 808 and 909 kicks.
- `cut_fraction` ≈ 0 with `old_voice_remaining` falling: the old voice is faded.
- `cut_fraction` ≈ 0 with `old_voice_remaining` ≈ 1: voices overlap.

Whether a hard cut is a fault is a product decision, not a measurement: classic trackers and samplers cut the
channel on retrigger by design. If the click is unwanted in a given engine, the usual remedy is a short fade of the
old voice (about 1–5 ms); the `retrigger` measurement then shows `cut_fraction` near 0. DSP-Lab does not make that
change.

**`compare`** reports whether two renders are bit-exact and, if not, the largest difference, its level relative to
the reference, and where the first difference is. `golden verify` answers only "has any reference render changed?".

## 4. Limits

- **One statistic.** A click smaller than the signal's own local roughness is not separated (for example a jump of
  one quantisation level inside 8-bit playback).
- **`step` accuracy.** The reported step includes the signal's own curvature, bounded by `local_scale`.
- **`retrigger` assumptions.** It assumes every hit renders identically. With random start phase, velocity changes
  or modulation, use `clicks --triggers` instead.
- **Thresholds.** The threshold (4) and window sizes are provisional method constants; no statistical calibration
  has been done.
- **Not wired into the CLI.** `time.discontinuities` is not a `dsp-lab` command, because `cli.py` is protected by the
  M2.2 baseline. It is used through the script.
- **No verdicts.** A pass/fail criterion for clicks per profile would be a product acceptance criterion and needs
  the owner's approval.
- **Real-time audio.** Buffer under-runs on the audio device are not visible in an offline render. If the click
  appears only during live playback and not in a bounce, it is a real-time problem, and a recording of the output is
  needed instead.
