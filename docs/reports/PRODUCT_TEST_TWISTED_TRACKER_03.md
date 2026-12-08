# Product test 03: per-drum fade proposal (Beta 3 Checkpoint 3) against the 3 ms correction

2026-12-08. Authorised by OWNER-026 (read-only). **Nothing in the product repository was changed and the product's
development session was not contacted.** DSP-Lab measures and recommends; the choice is the owner's.

- **Evaluated:** `TwistedGenetics/Paula-s-Revenge`, branch `b3/checkpoint-3`, commit `c6a90388…`. The build still runs
  the 3 ms fade. The proposal ("per-drum fades") sits behind a test switch: 808 kick 3 ms, 808 toms 1.5 / 1.5 / 1 ms,
  808 rim shot 3 ms; 909 kick 0.25 ms, 909 toms 1.5 / 0.5 / 0.5 ms, 909 rim shot 2 ms.
- **Method:** as product test 02 (own drivers, patterns and statistics; g++ 13.3.0 `-O3`, Linux x64), with two
  additions: a broadband edge measure (energy above 4 kHz in the 5 ms around a re-hit, relative to the drum's single
  hit), and a **sensitivity grid** over the drums' own controls (TUNE −12 / 0 / +12, TONE 0 / 100), which neither
  earlier study covered. Uniform fades of 2, 1.5 and 1 ms were measured beside it.
- **Records:** `results/product/twisted_tracker/2026-12-08_beta3_checkpoint3/` (`rolls.json`: 3060 rolls;
  `sensitivity_tune_tone.json`; `realtime.tsv`; `checkpoint3_build_vs_reference.json`; `listening/`).
- **The product itself is unchanged since Checkpoint 2:** its build renders all 310 reference cases bit-identically
  to the Checkpoint 2 build (224 identical to the original reference, the same 86 re-hit renders differing).

## 1. Recommendation

**For Beta 3: keep the 3 ms fade. Do not adopt the per-drum fades as proposed.**

- At factory settings the proposal does what it says: the roll peak falls from +4.7 dB to +1.1 dB with the attack
  kept.
- But its fade times are fitted to the factory settings and do not follow the drum's controls. Away from them it
  loses both ways:
  - **TUNE +12:** the peak advantage is nearly gone (+3.8 to +4.6 dB against +4.7 to +5.1 dB).
  - **TUNE −12 or TONE 0:** the fade's own edge grows to **3.3× the drum's attack** (909 kick; the product's own
    limit is 3×) and the broadband edge to **+14.7 dB** over a single hit (3 ms: 2.1× and +4.9 dB at worst).
- The 3 ms fade is the only option measured that stays at about 2× or under at every setting tried.
- In a full-kit pattern the difference in peak is small either way (section 4).
- **A per-drum fade remains the right idea.** It needs the fade to follow each drum's actual attack (its TUNE, and for
  the 909 kick its ATTACK) rather than a fixed table. That is for the product session to design; I have not built
  or tested such a variant.

**Listening:** I cannot listen. The recommendation rests on measurement only. Seven listening files are provided
(section 6) so that the owner can confirm or overrule it by ear; files 6 and 7 are the settings where the measurement
says the proposal is weakest.

## 2. At factory settings (88 ms to 5.5 ms rolls; four velocity patterns; two decay settings)

| | Original | 3 ms (build) | Per-drum (proposal) | Envelope ramp 1 ms |
|---|---|---|---|---|
| Worst re-hit step ÷ the drum's own attack | 29.5× | 1.9× | 2.0× | 1.2× |
| Broadband edge over a single hit | +26.8 dB | +3.0 dB | +6.0 dB | +5.8 dB |
| Roll peak over one hit, all intervals | +1.9 dB | **+4.7 dB** | **+1.1 dB** | +0.6 dB |
| Roll peak over one hit, 16ths and 32nds | +1.9 dB | +3.6 dB | +0.9 dB | +0.6 dB |
| Largest absolute peak per channel | 0.97 | 1.39 | 0.92 | 0.80 |
| Lowest attack correlation with a single hit | −1.0 | 0.83 | 0.89 | −1.0 |
| Hit-to-hit level spread | 3.2 dB | 1.3 dB | 1.9 dB | 1.1 dB |
| Bass below 150 Hz against the original (kick, low and mid toms) | 0 | −5.0 to +4.3 dB | −5.0 to +4.0 dB | ±0.2 dB |

- The product reports +0.9 dB and 2.0× for the proposal; I measure +1.1 dB and 2.0× on a wider set of patterns. The
  two agree.
- **Click reduction:** both tails remove it. The proposal's edge is about 3 dB brighter than the 3 ms fade's at
  worst (808 low tom, 1.5 ms).
- **Transients:** preserved by both. The proposal's re-hits correlate slightly better with a single hit, because
  less of the old ring is under them.
- **Bass:** no material difference between the two tails.
- **Rapid retriggering (1–2 ms):** identical for both, up to +6.8 dB peak; neither solves it, as the product says.
- New in this round: accents, crescendos and ghost notes (a quiet hit after a loud one) show nothing worse than flat
  velocity for either tail.

Per drum, factory settings (peak over one hit / worst step / broadband edge):

| Drum | Fade | 3 ms | Per-drum |
|---|---|---|---|
| 808 kick | 3 ms | +0.1 dB / 1.2× / +1.4 dB | the same (unchanged) |
| 808 low tom | 1.5 ms | +2.3 dB / 1.8× / +1.9 dB | +0.6 dB / 2.0× / +6.0 dB |
| 808 mid tom | 1.5 ms | +2.9 dB / 1.9× / +2.2 dB | +0.4 dB / 2.0× / +3.2 dB |
| 808 high tom | 1 ms | +4.1 dB / 1.8× / +2.0 dB | +0.6 dB / 1.6× / +2.8 dB |
| 909 kick | 0.25 ms | +4.7 dB / 1.1× / +1.5 dB | +1.1 dB / 1.3× / +1.5 dB |
| 909 low tom | 1.5 ms | +2.3 dB / 1.6× / +1.6 dB | +0.5 dB / 1.7× / +3.2 dB |
| 909 mid tom | 0.5 ms | +4.6 dB / 1.5× / +1.3 dB | +0.4 dB / 1.8× / +4.2 dB |
| 909 high tom | 0.5 ms | +4.6 dB / 1.8× / +1.7 dB | +1.0 dB / 1.9× / +1.6 dB |

## 3. Away from factory settings (the deciding evidence)

Kick and toms, both machines, rolls from 88 ms to 5.5 ms, default and longest decay, flat velocity. Each cell:
worst step ÷ the drum's own attack at that setting / broadband edge / roll peak over one hit.

| TUNE, TONE | 3 ms | 2 ms | 1.5 ms | 1 ms | Per-drum |
|---|---|---|---|---|---|
| factory | 1.9× / +2.2 / +4.7 | 2.0× / +3.5 / +4.2 | 2.0× / +6.0 / +4.2 | 2.3× / +6.7 / +3.5 | 2.0× / +6.0 / **+1.1** |
| −12, 0 | 2.0× / +4.9 / +3.4 | 2.3× / +10.3 / +2.5 | 2.6× / +14.7 / +1.7 | 3.3× / +18.1 / +0.3 | **3.3×** / **+14.7** / +0.7 |
| −12, 100 | 2.1× / +3.3 / +4.5 | 2.4× / +7.2 / +4.2 | 2.6× / +10.0 / +4.1 | 3.3× / +13.2 / +3.6 | 2.6× / +10.0 / +3.6 |
| 0, 0 | 1.8× / +3.0 / +4.6 | 1.9× / +7.1 / +4.1 | 2.0× / +9.4 / +3.8 | 2.3× / +10.4 / +3.0 | 2.1× / +9.4 / +0.7 |
| 0, 100 | 1.9× / +2.3 / +4.8 | 2.2× / +2.2 / +4.2 | 2.1× / +3.9 / +4.3 | 2.3× / +4.3 / +3.8 | 2.1× / +3.9 / +1.9 |
| +12, 0 | 1.8× / +1.4 / +5.1 | 1.8× / +3.2 / +4.8 | 1.8× / +4.5 / +4.6 | 1.8× / +7.1 / +4.2 | 1.8× / +4.5 / **+3.8** |
| +12, 100 | 1.9× / +2.3 / +4.7 | 2.0× / +1.3 / +4.9 | 2.0× / +1.5 / +4.4 | 1.8× / +1.7 / +4.3 | 2.0× / +1.5 / **+4.6** |
| **worst** | **2.1× / +4.9 / +5.1** | 2.4× / +10.3 / +4.9 | 2.6× / +14.7 / +4.6 | 3.3× / +18.1 / +4.3 | **3.3× / +14.7 / +4.6** |

- The original behaviour over the same grid: up to 53× and +37 dB. Every option here is a large improvement on it.
- **Where the proposal fails its own rule:** 909 kick, TUNE −12, TONE (ATTACK) 0: 3.3×. With ATTACK at 0 the kick has
  no click to cover a 0.25 ms fade of a ring that an octave lower is still near full level.
- **Where it stops helping:** tuned up an octave, each drum's attack arrives sooner and the fixed fade no longer
  clears the ring in time.
- **A shorter fade for every drum is not the answer either:** 2, 1.5 and 1 ms trade a little peak for a clearly
  larger edge.
- Not swept: the four factory presets and DRIVE (the product reports 288 such cases at 16ths, worst 1.75×, which I
  did not repeat); settings between the grid points.

## 4. In a pattern

Two bars at 170 BPM (kick with 32nd doubles and a 64th run, snare, hats, a tom fill at 16ths, 32nds and 64ths).
Peak per channel at the drum synth's output:

| Kit | Original | 3 ms | Per-drum |
|---|---|---|---|
| 909 | 1.39 | 1.29 | 1.23 |
| 808 | 1.15 | 1.30 | 1.30 |

In a full kit the peaks are set mostly by drums landing together. The two corrections differ by 0.06 here, and on
the 909 both are below the original. The isolated-roll figures of section 2 are worst cases for one drum alone.

## 5. Processing overhead and real-time safety

- Every drum rolled at 5.3 ms with the longest decays, against the original: 3 ms +23 % (808) and +26 % (909);
  per-drum **+16 % and +9 %** (shorter fades mean fewer tail voices sounding). At 16ths all options are within
  timing noise of each other. Single timings on a shared 2-CPU machine (best of five): indicative only.
- 0 heap allocations in 8 s in every mode; output bit-identical at block sizes 32, 128, 1024 and irregular.
- The proposal adds one table lookup per re-hit and nothing else.

## 6. Listening files

`results/product/twisted_tracker/2026-12-08_beta3_checkpoint3/listening/`. Each file plays the same passage three
times: **original, then 3 ms, then per-drum**, with 0.7 s of silence between. Mono, 16-bit, 48 kHz, all scaled by
−6 dB so that nothing clips and the levels stay comparable.

| File | What to listen for |
|---|---|
| `1_909_pattern.wav`, `2_808_pattern.wav` | Overall: clicks in the first pass; whether passes 2 and 3 differ at all in the fill |
| `3_909_kick_64ths.wav` | The proposal's best case: pass 2 peaks 4.3 dB over a single hit, pass 3 0.7 dB |
| `4_909_high_tom_32nds.wav` | A common fill speed: pass 2 +3.6 dB over a single hit, pass 3 +0.2 dB |
| `5_808_low_tom_fast_long.wav` | Whether the proposal's brighter edge (pass 3) is audible on a low tom |
| `6_909_kick_tuned_down_no_attack.wav` | The proposal's worst case by measurement: listen for a tick on each hit in pass 3 |
| `7_808_low_tom_tuned_down_no_noise.wav` | The same question on a pure low tone |

If passes 2 and 3 are indistinguishable in files 6 and 7, the measured edge is not audible and the proposal's weak
point is academic; the peak figures at TUNE +12 would still stand.

## 7. Limitations

- Offline renders; Linux x64; one compiler. No listening by the evaluator.
- The step ratio, the broadband edge and the peak are transparent measures, not calibrated audibility or loudness
  measures (LIM-105, LIM-106).
- The broadband edge is relative to each drum's own single hit, so it reads high for drums with very little content
  above 4 kHz (low toms without noise). That is why files 6 and 7 exist.
- A defect in my own driver was found and corrected during this work: the uniform 2, 1.5 and 1 ms runs were first
  made in ramp mode by mistake. The numbers disagreed with the product's own 2 ms figure, which exposed it; they were
  rerun. Only the corrected results are recorded.

## 8. Owner decision (OWNER-027, 2026-12-08)

The 3 ms correction is retained as the recommended Beta 3 candidate, subject to the owner's listening tests. The
fixed per-drum fades are not recommended. Adaptive fades are deferred until after Beta 3, and the release is not
delayed for further algorithm development. No further drum work is planned in DSP-Lab until then.

