# Product test 01: Twisted Tracker, 808/909 clicking and retriggering

2026-12-08. Authorised by OWNER-024 (read-only access to `TwistedGenetics/Paula-s-Revenge`; Twisted Tracker is its new
name). **Nothing in the product repository was changed.** DSP-Lab measures; it does not decide what the product should
sound like. Product changes belong to the product's development session and the owner.

- **Product state tested:** branch `integration/beta-2`, commit `4f3c5858…` (Private Beta 2 candidate, 2026-12-02).
- **Build:** the engine sources compiled out of tree (g++ 13.3.0, Release, Linux x64) with the DSP-Lab drivers in
  `scripts/product/twisted_tracker/`. No JUCE, no app, no audio device.
- **Record:** `results/product/twisted_tracker/2026-12-08/retrigger_measurements.json` (all numbers below, and the
  SHA-256 of every baseline render).

## 1. Finding A: drums click when hit again while still sounding (reproduced, cause identified)

**What happens.** When a drum is triggered again before its previous hit has died away, the output jumps within one
or two samples. On the first hit of the same drum there is no such jump.

**Measured** (48 kHz, synth alone, default settings, 16ths at 170 BPM; largest step at a repeated hit, as a multiple
of that drum's own first-hit onset step):

| Drum | 808 | 909 |
|---|---|---|
| Kick | 7.7× | 1.6× |
| Low tom | 24.5× | 10.9× |
| Mid tom | 16.0× | 7.2× |
| High tom | 12.1× | 5.5× |
| Snare | 2.2× | 1.4× |
| Rim shot (longest decay) | 2.7× | 1.6× |
| Hats, cymbals, clap, cowbell, clave | 0.4–1.5× | 0.6–1.6× |

- Example, 808 kick, second hit: the waveform goes from −0.364 to −0.667 in two samples; its first-hit onset step is
  0.024.
- 44.1 kHz gives the same picture (808 kick 7.0×, low tom 22.9×).
- Through the whole `Player` the click is present under every playback model (808 kick: A500 4.4×, A1200 7.4×,
  CLEAN 7.7×, S950 6.5×, S1000 6.7×). The A500 figure is lower because that model's output filter rounds the step.
- The size and sign of the jump differ from hit to hit, so some hits click and others do not.
- The 909 kick shows little (1.6×) because its own attack already contains a deliberate click.

**Cause** (`Source/engine/DrumSynth.cpp`, `DrumSynth::trigger`). A repeated hit sets the envelopes and the level back
to full at once (`w.env = 1; w.env2 = 1; w.penv = 1; w.click = 1`, and `w.gain`) while the oscillator keeps its phase
(`if (! w.active) { …phases and filters reset… }`). The sine is therefore multiplied by a gain that jumps. The jump is
(1 − envelope before) × the sine's value at that instant, which is why it varies with timing. Noise-based drums hide
it; sine-based drums (kick, toms) expose it.

**Is it an intentional characteristic?** I do not believe so, but that is the owner's call. The drums are a modern
synthesised instrument running at 4× oversampling, not one of the protected Amiga, Akai or 8-bit playback engines, and
a first hit has no such step. The Heritage policy's genuine-defect list names "accidental discontinuities".

**Single hits:** no within-signal discontinuity was found in any of the 46 single-hit renders by the step measure.
The 4 ms all-notes-off fade showed no large step (0.008 on a ringing 808 kick). The closed-hat choke was rendered
but not evaluated: the new hat's own onset masks the measure.

## 2. Candidate correction (experiment only; not applied to the product)

`scripts/product/twisted_tracker/drum_retrigger_candidate.diff`: when a drum is hit again while sounding, the old
voice is handed to a tail that fades over 2 ms, and the new hit starts from rest exactly as a first hit does.

| Drum (48 kHz, worst of four patterns) | Baseline | Candidate |
|---|---|---|
| 808 kick | 8.2× | 1.2× |
| 808 low / mid / high tom | 24.5× / 16.0× / 12.1× | 1.8× / 1.9× / 1.5× |
| 909 kick | 1.7× | 1.1× |
| 909 low / mid / high tom | 10.9× / 7.2× / 5.5× | 1.4× / 1.4× / 1.3× |

- **All 46 single-hit renders are bit-identical** between baseline and candidate: a drum hit on its own is unchanged.
- Through the `Player`, the 808 kick falls to 1.2× under every model.

**What the candidate changes in sound, to be judged by ear:**
- every repeated hit now starts the same way, so fast rolls no longer build on the ringing of the hit before;
- the old hit's tail is cut in 2 ms.

An alternative keeps the ringing and ramps the envelope up over about 1 ms instead. It was not built.

**Limits of the experiment:** the diff keeps the extra voices in a side table to avoid touching the header; a real
change would add them to the class. It allocates on first use, which the product's real-time rules forbid. It is
evidence that the mechanism is the cause, not a patch to merge.

## 3. Finding B: sample retriggering is a hard cut in every model (characteristic; owner decision)

A new note on a track replaces the playing sample at once (`Player.cpp`, the voice is restarted; `tableRetrigger`
moves the play position directly). Measured with a decaying sine sample retriggered on each line:

| Model | Step at retrigger over the sample's onset step |
|---|---|
| A500 | 4.4× |
| A1200 | 3.3× |
| CLEAN | 4.0× |
| S950 | 5.2× |
| S1000 | 13.5× |

- **A500, A1200** (A4000 was not rendered)**:** this is what Paula does. It is protected heritage behaviour and is reported as a
  characteristic, not a defect. It must not be smoothed without the owner's approval.
- **S950, S1000, CLEAN:** the same hard cut. Whether the Akai and CLEAN models should cut hard or release briefly is a
  product decision. No recommendation is made here: I have no reference measurement of the original machines'
  retrigger behaviour, and DSP-Lab does not use the product as its own reference.
- Instruments that are switched off already fade over 5 ms, so the engine has the mechanism if it is wanted.

## 4. Audio regression baseline

- The record holds the SHA-256 of 310 baseline renders (280 drum, 30 player) at product commit `4f3c5858…`.
- Rebuilding the same commit with the same compiler and comparing the hashes shows whether the drums or the sample
  path changed. `scripts/product/audio_check.py compare` gives the size of any difference in dB.
- **Limit:** bit-identity holds only for the same compiler and platform. Across platforms the comparison must use a
  tolerance, which has not been set.

## 5. Limitations

- Offline, headless renders only. Real-time behaviour in the app (buffer under-runs, device changes, UI-thread
  interactions) is not covered. If clicks are heard on **single** hits in the app, that is a different cause from
  Finding A and needs a recording from the app.
- Default drum settings plus longest decay; the four factory presets and DRIVE were not swept.
- The step ratio is a simple, transparent measure, not a calibrated audibility threshold (LIM-105). The scan in
  `time.discontinuities` still reports events on the candidate's 808 renders (new onsets inside a fading tail), so
  its event count is not used as evidence here.
- Linux x64 build; the product ships on macOS and Windows.
- Only the drums, and one synthetic sample, were tested. Other synths and effects were not.

## 6. For the product's development session (hand-off)

DSP-Lab cannot write to the product repository and has no channel to that session, so this section is the hand-off.

1. **Reproduce:** `DrumSynth` at 48 kHz, defaults; note 64 (808 LOW TOM) eight times, 88.2 ms apart. Largest
   `|x[n] − x[n−1]|` within 16 samples of each repeated hit (allow the 11-sample decimator delay), divided by the same
   measure at the first hit. Baseline: about 24.
2. **Suggested regression test** for `prv_engine_test`: that ratio below 3 for kick and toms on both machines, and
   single hits bit-identical to the current build.
3. **Decide with the owner:** tail-and-restart (the candidate) or envelope ramp; and whether S950, S1000 and CLEAN
   sample retriggers stay hard cuts.
4. **Renders DSP-Lab cannot make:** a recording from the running app of any click heard on a single hit, with the
   song file, the audio device's sample rate and buffer size.

## 7. Reproduce these measurements

```sh
# product checkout at 4f3c5858 in $R (read-only); candidate source = DrumSynth.cpp with the diff applied
cmake -S scripts/product/twisted_tracker -B /tmp/tt -DCMAKE_BUILD_TYPE=Release -DR=$R -DCAND=/tmp/DrumSynth_candidate.cpp
cmake --build /tmp/tt -j2
/tmp/tt/drum_render OUT/drums; /tmp/tt/drum_render_candidate OUT/drums_c
/tmp/tt/player_render OUT/player; /tmp/tt/player_render_candidate OUT/player_c
python scripts/product/twisted_tracker/measure.py --drums OUT/drums --drums-candidate OUT/drums_c \
    --player OUT/player --player-candidate OUT/player_c --out results.json
```
