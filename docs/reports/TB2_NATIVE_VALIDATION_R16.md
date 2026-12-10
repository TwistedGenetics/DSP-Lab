# Test Build 2 native measurements: what they show (round 16, TASK.md s3)

Read-only analysis of the native study output that Twisted Tracker Beta 3.1 Test Build 2 already produced. No product
build was requested and the product repository was not changed.

- **Build:** `1.01.0-beta.3.1-test.2`, source `b341dba`, run 48530277931 (Windows profiles). The macOS profiles come
  from run 48522969000 (source `f0ddd83`), which differs from `b341dba` only in `build.yml` and one docs file
  (verified, compare API).
- **Engine in Test Build 2 = checkpoint 6 (`c4ec656`)** (verified: no `Source/engine` file differs, and `Player.h` is
  byte-identical). `b3.1/checkpoint-7` has no engine change either.
- **Evidence:** `docs/engineering/evidence/beta3_1_tb2_2026-12-10/native/` at `7657b14`, copied unchanged to
  `results/product/twisted_tracker/2026-12-10_tb2_native/raw/` (blob SHAs match, `PROVENANCE_blob_shas.txt`).
- **Analysis:** `python scripts/product/twisted_tracker/tb2_native_analysis.py` writes `summary.json`.
- **Machines:** GitHub-hosted runners (macOS, 5 logical CPUs; Windows x64, 2 CPUs). The code ran natively on real
  CPUs, but with no audio driver, no owner hardware and shared scheduling.

## 1. What Test Build 2 contains, and what it does not

| Item | Test Build 2 (checkpoint 6) | Round 15 laboratory candidate |
|---|---|---|
| Take-over (quick) slots | **24** (the profile header says "round 13 candidate") | 32 |
| `skipUnsounded` | Study option, measured as "no tail if unheard" | Same option |
| `setSong` drops tails | **No**: round 15's defect is in this build's study path | Yes (LAB-PB008-R15-11) |
| `tailStats()` counters, STOP study, `refineSliceOnsets`, < 4 G short rule | Not present | Present |
| End guard short-note rule | Quarter cap only | Quarter cap (default) or < 4 G |
| Browser audition | One fade a voice; fades are cut short under rapid switching | Improved take-over model (model only) |
| Studies reachable by the owner | No: `PluginProcessor.cpp` and `PluginEditor.cpp` call no study setter (verified; other files not searched) | Test-only |

None of the round 15 improvements is attributed to Test Build 2.

## 2. Findings

**Determinism and platforms (verified).** Every deterministic output is identical on macOS and Windows: all of
active-tail sections A to D and F to G, the whole end-guard study and the whole audition study, after removing paths and
timings. A block of 1, 7, 64, 256 or 2048 samples gives output bit-identical to a block of 512. With the study off, a
block of 7 is bit-identical to a block of 512.

**Active-tail processing and voice take-over (verified, 24 slots).**
- Sequencer take-over, 4 tracks, a note every line: the hard cut's step of 0.23 (sub) and 0.60 (kick) becomes
  0.013–0.031, with no cuts and at most 12 busy.
- Key-voice take-over: 0.084 becomes 0.0025 (2 ms) or 0.0019 (3 ms). DSP-Lab's figures use other material, so they
  are not compared directly.
- Sixteen tracks retriggering on every line, with the four key voices re-pressed on the same samples: 1236
  take-overs, **0 cuts**, at most 60 busy.

**Tail saturation (verified, 24 slots).**
- With `skipUnsounded`, a burst of up to 128 keys at one sample gives 0 take-overs and 0 cuts. Without it, a burst of
  64 keys gives 29 cuts and a burst of 128 gives 93.
- 64 keys 0.02 ms apart (about one sample) still give 29 cuts, with or without `skipUnsounded`. From 0.05 ms apart,
  there are 0 cuts.
- The flood load (16-key bursts every 1 ms) gives 16,120 cuts in 10 s.

This is the known limit (LIM-117): extreme events can still force an abrupt end. Whether 32 slots move it natively is
**for Test Build 3**. In the laboratory, 32 slots remove the cuts at 40 keys.

**Natural termination (verified for the quarter cap only; product metric).** The study measures the end's largest
corner against the note's own, in dB. Within that measure:
- Heritage models are unchanged unless `heritageToo` is set (A500 +32.4, S950 +33.0 dB). Looped samples are never
  armed.
- A sub ending at a crest goes from +60 to +88 dB to +0.6 to +22.6 dB with a 2 ms guard, with the residue largest at
  C-1. Notes 1 to 10 ms long ending at a crest keep up to +29 dB under the quarter cap (1 ms notes: +10.5 to +28.8 dB),
  at -0.1 to -1.5 dB of their energy.
- **New observations, audibility unknown:**
  - A 30 Hz sub ending at zero is not armed (it ends at zero level), yet its end corner is +28 to +36 dB re its own,
    because the slope breaks there.
  - A reversed kick ending on its attack improves only 4–15 dB at 2 ms.

The < 4 G rule (option B) and round 14's end-guard table with the 1e-5 check were **not** run natively. The two metrics
differ, so the laboratory table and these figures are not directly comparable.

**Browser audition (verified, checkpoint 6 design).** Cutting a 110 Hz or 41 Hz tone gives a step today, -66.9 to
-71.4 dB with 3 ms and -70.4 to -78.7 dB with 5 ms, for stop, pause, switch, restart, seek and MIDI alike. Under rapid
switching, fades are cut short:

| New tone every | 3 ms release | 5 ms release |
|---|---|---|
| 1 ms | 998 of 1000 fades cut, -11.9 dB | 998 cut, -4.3 dB |
| 2 ms | 0 cut | 498 cut, -19.0 dB |
| 5 ms or more | -30 dB, which is the tone's own onset | -30 dB, which is the tone's own onset |

Round 15's improved design (no cuts down to 0.5 ms) is **model only and not in Test Build 2**. The study does not test
ownership, buffer lifetime or the retire list (s11).

**Worst-case processing time (verified at 48 kHz only).** The median per block is the figure to compare. On macOS:

| Load | Block 512 | Block 32 |
|---|---|---|
| Study off | 1.9 % | 2.0 % |
| Every tail busy | 6.4 % | 6.0 % |
| Saturated | 11.4 % | 12.0 % |

Windows medians are 1.8 to 2.1 times macOS: 3.7 %, 13.0 % and 21.7 % at block 512.

No block exceeded its real time. The worst Windows block was 97.4 % (block 32, saturated) and 81.1 % (block 128,
saturated). The study-off worst on the same machine was already 64.2 % at block 32, so worst blocks there mostly reflect
the shared runner's scheduling (inferred). The profile records no p99 and no missed-deadline count.

**192 kHz (inferred, not measured).** If the cost per sample does not depend on the sample rate, the 192 kHz median
is 4 times the 48 kHz one:

| Load at 192 kHz | macOS | Windows |
|---|---|---|
| Every tail busy | 24–26 % | 49–52 % |
| Saturated | 46–48 % | 87–88 % |

Windows agrees with round 15's shared-Linux figures (51 % and 84–85 %), and on such a machine deadlines would be
missed under saturation. 32 slots raise the saturated bound from 84 to 92 renders a sample, at most about 1.1 times
the cost. **Measured 44.1, 96 and 192 kHz figures, p99 and missed deadlines are for Test Build 3.**

**NEW-026, paced and unpaced (verified).**
- **Windows** pacing worked (asked 2.67 ms, achieved mean 2.76 ms). Paced, an empty `withLock` took at most 0.035 ms,
  and `replaceSong` caused no audio wait of 2 ms or more. Unpaced, an empty `withLock` took up to 25.4 ms on 2 CPUs,
  with the audio thread running unpaced (consistent with contention, inferred).
- **macOS pacing failed** (asked 2.67 ms, achieved mean 18–19 ms, worst 35–40 ms). Its "paced" figures therefore do not
  describe a 2.67 ms callback and are not used. Unpaced macOS `withLock` reached at most 0.56 ms. On both platforms,
  `replaceSong` caused no audio wait of 2 ms or more in 100 rounds.

**Lock holds (verified, Windows; the product's own finding).** RENDER WAV, BOUNCE and RESAMPLE copy the song inside the
lock: a hold of 16.1–18.8 ms, with **the audio thread waiting 14.5–17.6 ms**. The product's measured proposal (copy
outside the lock) brings this to 0.000 ms. DSP-Lab supports it under AGENTS.md rule 4. It is the product's to fix,
and it bears on PR-AUD-001.

**Break flams (verified, unchanged code).** On the synthetic break, flams appear at 26 of 29 cuts at every length. On
break170.wav, there are 0–1 flams. This matches the laboratory's mechanism (round 15: slicer points, not releases).

## 3. Supported now, or needs Test Build 3

| Question | Status |
|---|---|
| Determinism, block-size invariance, study-off identity, cross-platform identity (24 slots) | **Supported natively** |
| Take-over removes sequencer and key steps; `skipUnsounded` removes one-sample-burst cuts (24 slots) | **Supported natively** |
| Heritage untouched with the guard off; loops not armed | **Supported natively** |
| 48 kHz headroom at blocks 32–512 on hosted runners | Supported (median); worst blocks dominated by scheduling |
| 32 slots, `setSong` fix, STOP, `tailStats()`, < 4 G rule, improved browser design | **Test Build 3** |
| 44.1 / 96 / 192 kHz, p99, missed deadlines, driver dropouts, maximum concurrent voices | **Test Build 3** (matrix: handover R16) |
| Round 14 end-guard table and the 1e-5 check, natively | **Test Build 3** |
| Browser memory safety (ownership, retire list, shutdown) | **Test Build 3**, plus source review (s11) |
| macOS paced NEW-026 | Needs working pacing (a test-tool fix in the product) |
| Owner-hardware behaviour, audibility | Owner testing and listening; not inferable here |

## 4. Limitations

- Hosted runners, not owner hardware: no audio driver and no dropout count. Worst-block figures include shared
  scheduling.
- 48 kHz only. 192 kHz is extrapolated.
- 24 slots only. The macOS active-tail, end-guard and audition profiles come from the earlier run, whose engine is
  identical.
- The product study tool's metrics differ from DSP-Lab's, so figures are compared only within one tool.
- The "studies not reachable" check covers two source files.
- Recorded as LIM-118 in the round 16 report.
