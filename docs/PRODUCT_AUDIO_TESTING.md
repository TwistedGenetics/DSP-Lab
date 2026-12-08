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
| Alias, harmonic and unexplained lines of a rendered tone | `scripts/product/audio_measure.py aliasing` | `analysis/folding`, `analysis/lines`, `runner/line_gate` (section 5) |
| THD and THD+N of a rendered sine | `audio_measure.py distortion` | `analysis/distortion` (M1) |
| Level error, images and aliases of a resampler or pitched playback | `audio_measure.py resample` | as `aliasing` |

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

## 5. Oscillator aliasing, harmonic distortion and resampling quality (`scripts/product/audio_measure.py`)

Added on 2026-12-08. A separate tool beside `audio_check.py` (which is unchanged). It contains no new mathematics:
it folds the declared frequencies exactly (`analysis/folding.py`), measures a line at each of them
(`analysis/lines.py`, candidate configuration 8.0.0, not approved), passes every line through the line-claim gate
revision 1 (`runner/line_gate.py`, LIM-101) and, for distortion, calls the M1 method (`analysis/distortion.py`).
Tests: `tests/analytic/test_audio_measure.py` (18 tests, 6 mutations), all on synthetic fixtures.

Every record says `"content": "measurement only: no verdict"` and carries a `characteristic_note`: aliasing,
imaging and quantisation distortion can be intentional character (Amiga, Akai and 8-bit playback), and whether a
level is wanted is a product decision. The tool has no pass/fail exit code (0 measured, 2 input error). Each
command writes JSON (`--json FILE`, otherwise printed) and a short text summary (printed; `--summary FILE` saves
it). Each channel is analysed separately. `--start SECONDS` and `--samples N` choose the analysed segment
(default: the first 32768 samples).

### 5.1 Renders needed

Offline renders as WAV, no master effects, limiter or dither, one per engine or mode:

1. **Oscillator aliasing:** one steady note of the oscillator, held for at least a second, with the exact
   frequency the engine realises (from its tuning table or phase increment, not the nominal note). Skip the attack
   with `--start`.
2. **Distortion:** a sine through the path in question (voice, filter off or on, drive), steady.
3. **Resampling:** a sine sample of known frequency and level played through the converter or the pitched sample
   playback, with the exact rate ratio or playback step.

Frequencies are given exactly: `440`, `440.5` or `11025/8`. The line measurement works at exactly the declared
frequency. If the engine's real frequency differs, lines read low: the `frequency_check` block reports the
estimated frequency, the offset in bins and the level bias this predicts (order k is off by k times the
fundamental's offset). Correct the declared value and run again when the offset is not negligible.

### 5.2 `aliasing`

    python scripts/product/audio_measure.py aliasing saw.wav --f0 1234.567 --harmonics 60 --json out/alias.json

For harmonics k = 1..N of f0 the tool measures the line where each one is observed:

- `harmonic_lines`: k·f0 below half the sample rate.
- `predicted_alias_lines`: k·f0 above half the sample rate, observed at its fold. "Predicted" describes the
  frequency: a line found there is consistent with a folded harmonic. From one steady render the tool cannot prove
  the origin (that needs several fundamentals, `aliasing_entry.identify_sweep`).
- `collision_lines`: a fold that lands exactly on a harmonic or on another fold. One level is measured; the parts
  cannot be separated.
- `edge_lines`: lines at 0 Hz or exactly half the sample rate.
- `unexplained`: peaks left in the spectrum after every line above has been removed. They are listed with an
  approximate frequency (to the bin) and level (up to 1.42 dB low), are not gated line claims, and are never
  called aliasing. Harmonics above N also fold into the band and, not being fitted, appear here: raise
  `--harmonics` before reading anything into them.

`level_db` is dB relative to the fundamental's measured peak amplitude. `state` is `detected` or `withheld`.
**Withheld means the gate allows no statement about that line; it never means the line is absent.** A render has
no separate noise capture, so the gate never permits "not detected" here (`NOISE_MODEL_UNVERIFIED`): a line that is
not detected is always `withheld`, and detections are conditional on white noise. Lines that the record cannot
separate (closer than about a bin) are withheld too; use more samples. If the fundamental itself is withheld,
no level in dB is stated for any line.

Without `--harmonics` the tool measures every line of the grid when f0 and the sample rate are in a simple ratio
(f0/fs = p/q, q up to about 512), otherwise harmonics up to twice the sample rate, at most 256.

### 5.3 `distortion`

    python scripts/product/audio_measure.py distortion sine.wav --f0 1000 --json out/thd.json

THD, THD+N and the harmonic levels (dB relative to the fundamental) by the M1 method, default band 20 Hz to
20 kHz, orders up to 50. THD counts harmonics below half the sample rate only. THD+N is everything in the band
except the fundamental: noise, quantisation distortion, aliases and images. A large THD+N beside a small THD
therefore points to content that is not harmonic; `aliasing` shows where it is.

### 5.4 `resample`

    python scripts/product/audio_measure.py resample out_48k.wav --f-in 1000 --ratio 160/147 --amplitude-in 0.5 --kernel hold
    python scripts/product/audio_measure.py resample pitched.wav --f-in 440 --source-rate 22050 --ratio 2/1

`--ratio P/Q` is output samples per source sample: output rate / input rate for a converter (or give
`--rate-in HZ`), 1 / step for pitched playback. The source is then consumed at F_src = output rate / ratio. With
`--source-rate` (the rate the sample was recorded at) the tone is expected at f_in × F_src / source rate.

- `wanted_tone` and `level_error_db`: the tone's measured level against `--amplitude-in` (peak, full scale = 1).
  Without `--amplitude-in` no level error is computed.
- `predicted_lines`: images at j·F_src ± f for j = 1..`--images` (default 8), each at its fold about the output
  Nyquist frequency, in dB relative to the tone (`level_db`) and to the input (`level_db_re_input`).
- If the tone lies above the output Nyquist frequency it folds itself; the line is then reported as
  `predicted_alias_of_input` and there is no wanted tone.
- `--kernel hold|linear` adds, for comparison only, the level the ideal kernel gives each single line.
- `collision_lines`, `edge_lines`, `unexplained`, `state` and `withheld` as in 5.2. Images above `--images` are not
  fitted and appear among the unexplained peaks.

A hold (nearest-sample) resampler has images near −33 dB for a 1 kHz tone at 44.1 kHz; linear interpolation about
−65 dB. Both are how those playback methods sound and both are reported the same way.

### 5.5 Limits and what the tests showed

- **Exact frequencies are required** (see 5.1). An offset of 0.3 bins reads 0.51 dB low with the default Hann weighting (test T-9).
- **One steady render cannot attribute a line.** A predicted alias line is a line at a predicted frequency.
- **Simple frequency ratios collide.** With f0/fs = p/q every line is the sum of all harmonics k ≡ ±k₀ (mod q),
  including the harmonic lines themselves. The level is correct; the split is unknowable from one render. Rates
  such as 32000 → 48000 put every image on three lines. Choose a test frequency with a large q to separate them.
- **Unfitted content appears as unexplained.** For a naive saw at 1234.567 Hz with 60 harmonics fitted, 546
  residual peaks remained (16 listed, strongest −36 dB): folds of harmonics above 60. At most 512 lines can be
  fitted.
- **The gate's detection on exact data.** On a band-limited saw computed in float64, 12 of 41 alias-frequency
  lines were reported `detected` at about −335 dB relative to the fundamental; the other 29 were withheld. This is
  the rounding error of the fixture, which is not white noise, tested against itself; the detections are
  conditional by the gate's own label. The summary therefore counts only lines above the reporting floor
  (`--floor-db`, default −120 dB, a provisional display constant). A real render has a quantisation floor far
  above this.
- **Provisional constants.** Reporting floor −120 dB, residual-peak rule (10 × median bin), 16 listed peaks,
  32768 samples, 256 default harmonics, 8 image orders. None is an acceptance criterion.
- **Candidate configuration.** The line measurement and gate run under configuration 8.0.0 (candidate, not
  approved); LIM-101 (white-noise model, approximate degrees of freedom) and LIM-104 apply. No phase is reported.
- **Not wired into the `dsp-lab` CLI**, for the same reason as section 4.

Observed against the tolerances stated in the test file before its first run (none was changed):

| Check | Tolerance | Observed |
|---|---|---|
| Coherent naive saw, 124 lines, against the exact sampled model | 1e-6 dB (rounding; provisional) | 8.7e-13 dB |
| Naive saw 1234.567 Hz, alias lines of orders 20..60, against the 1/k series model | 1.0 dB (provisional) | 0.053 dB |
| Hold resampler 44100 → 48000, image orders 1..3 against \|sinc\| | 0.05 dB (provisional) | 0.0051 dB |
| Linear resampler, same, against sinc² | 0.05 dB (provisional) | 0.0102 dB |
| Wanted-tone level error, hold −0.00735 dB, linear −0.01470 dB | 0.001 dB (provisional) | within |
| THD of 1 % + 0.3 % harmonics (expected 1.04403 %) | 1e-6 relative (provisional) | 3e-14 relative |
| Unexplained peak at −60 dB | +0.1 / −1.5 dB (scalloping 1.42 dB derived) | within |

The two wide tolerances (1.0 dB and 0.05 dB) could be tightened, but only by a decision made before a new run.


## 6. Repeated hits, per-cycle events and the retained Twisted Tracker reference (2026-12-08)

**Repeated hits (`discontinuity.repeat_hit_steps`).** For a sound triggered several times at known sample positions:
the largest sample-to-sample step at each repeated hit, as a multiple of the step at the first hit. A first hit starts
from rest; a repeated hit that starts with a jump many times larger points at an envelope or gain reset on a running
oscillator, or at a voice cut. This is the measure behind product test 01 (808 low tom: 24.5×). It needs the trigger
positions and the render's latency; it does not depend on the click scan. A hard cut can be intentional (Paula
retriggers cut hard): the number is reported, not judged.

**Per-cycle events (`discontinuity.recurring`).** A saw or pulse has a steep flank every cycle, and the scan reports
each one (110 per second on a 110 Hz saw, band-limited or not). `recurring` labels events that repeat at an audio-rate
period (at most 25 ms) and leaves the rest as isolated. Nothing is removed. Repetitions slower than 40 per second are
never grouped, so retrigger clicks on 16ths or 32nds stay isolated.

**What the scan cannot see (LIM-106).** Steps inside bright or noisy material (hats, cymbals, snares, a 12 kHz tone,
8-bit held noise) are not found, even at three times the local RMS. No absence of clicks may be concluded there.

**Retained reference renders.** `results/product/twisted_tracker/reference_4f3c585/` holds the 310 headless renders of
product commit `4f3c5858` (280 drum, 30 player; 35.5 MB) in fixed-point archives with a step of 2.4 × 10⁻⁷, plus the
SHA-256 of every original float render.

```sh
python scripts/product/twisted_tracker/reference.py verify  --ref results/product/twisted_tracker/reference_4f3c585
python scripts/product/twisted_tracker/reference.py compare --ref results/product/twisted_tracker/reference_4f3c585 \
    --drums NEW/drums --player NEW/player --out comparison.json      # a future build, rendered with the same drivers
python scripts/product/twisted_tracker/reference.py unpack  --ref results/product/twisted_tracker/reference_4f3c585 --out DIR
```

`compare` reports, per render: bit-identical to the original or not, the largest difference and where it starts.
A build made with another compiler or on another platform will not be bit-identical; then the size of the difference
is what matters, and no tolerance has been set for it yet.
