# Product test 02: independent evaluation of the Beta 3 drum re-hit correction; cross-build tolerance

2026-12-08. Authorised by OWNER-025 (read-only). **Nothing in the product repository was changed and the product's
development session was not contacted.** DSP-Lab measures; whether the correction ships is the owner's decision.

- **Evaluated:** `TwistedGenetics/Paula-s-Revenge`, branch `b3/checkpoint-2`, commit `51547a51…` ("TAIL 3 ms": a
  ringing drum hit again hands its old ring to one of four tail voices that fade in 3 ms; the new hit starts from
  rest). Compared with the original (`4f3c5858`, "HARD") and with the product's test-only alternative "RAMP 1 ms"
  (the wave carries on; the level is cross-faded).
- **Independence:** DSP-Lab's own drivers, patterns and statistics (`scripts/product/twisted_tracker/`), built out of
  tree with g++ 13.3.0 `-O3` on Linux x64. The product's own study (`BETA_3_CHECKPOINT_2.md` §2) was read after the
  measurement plan was written and is compared below. Its test hook `setRehitStudy` was used to select the modes;
  **its "hard" mode reproduces the original build bit for bit (577 of 577 renders)**, so the three modes are a fair
  comparison.
- **Records:** `results/product/twisted_tracker/2026-12-08_beta3_checkpoint2/` (`rolls.json`: 1940 rolls;
  `beta3_vs_reference.json`; `realtime.tsv`; `compiler_variants.json`).

## 1. Summary

| Question | Finding |
|---|---|
| Is the click gone? | **Yes.** Worst re-hit step 1.9× the drum's own attack (HARD: 26.9×) over 88 ms to 5.5 ms, all patterns |
| Is anything else changed? | **No.** 224 of 310 reference renders are bit-identical. The 86 that differ are exactly the re-hit renders of kick, toms and rim shot |
| Transient preservation | **Preserved.** Single hits identical. Re-hits keep the drum's own attack (step ratio 0.5–1.9; correlation with a single hit's first 4 ms at least 0.83). RAMP does not: the 909 kick's re-hit edge falls to 0.1–0.2× |
| Peak level | **Unchanged or lower at 16ths and 32nds. Higher in rolls of 22 ms and faster: up to +4.7 dB**, absolute peak 1.39 per channel against 0.96 |
| Bass response | Kicks within ±1 dB down to 11 ms. Fast rolls (5.5 ms) lose up to 4.2 dB of low end on low and mid toms |
| Rapid rolls | No click down to 1 ms (worst 1.4×). At 1–2 ms the peak rises up to +6.8 dB |
| Real-time safety | **0 heap allocations** in 8 s of every drum rolled at 5.3 ms; output identical at block sizes 32, 128, 1024 and irregular; cost +22 % (808) and +27 % (909) in that worst case |

**Engineering view:** the correction does what it claims and I found no fault in it. The one real trade-off is the
peak rise in rolls faster than 32nd notes at 170 BPM. That is the owner's call (section 6).

## 2. Click and transient preservation

Largest step at a repeated hit, as a multiple of the onset step of the same drum's single full-velocity hit.
16 hits, default decay, flat velocity, 48 kHz:

| Drum | Mode | 88 ms | 44 ms | 22 ms | 11 ms | 5.5 ms | 2 ms | 1 ms |
|---|---|---|---|---|---|---|---|---|
| 808 kick | HARD | 8.0 | 6.3 | 4.9 | 3.4 | 1.2 | 1.4 | 1.1 |
| | TAIL | 1.1 | 0.9 | 0.7 | 1.2 | 0.6 | 0.8 | 0.9 |
| | RAMP | 0.5 | 0.5 | 0.5 | 0.5 | 0.6 | 0.8 | 0.9 |
| 808 low tom | HARD | 24.5 | 14.5 | 9.0 | 4.4 | 2.6 | 1.4 | 1.1 |
| | TAIL | 1.4 | 1.6 | 1.6 | 1.7 | 1.0 | 0.7 | 1.4 |
| | RAMP | 1.0 | 0.8 | 0.9 | 0.9 | 0.9 | 1.1 | 1.0 |
| 909 kick | HARD | 1.7 | 1.3 | 1.2 | 1.1 | 1.2 | 1.1 | 1.0 |
| | TAIL | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.9 | 1.1 |
| | RAMP | 0.1 | 0.1 | 0.2 | 0.1 | 0.2 | 0.3 | 0.4 |
| 909 low tom | HARD | 10.9 | 6.9 | 3.7 | 2.2 | 1.3 | 1.0 | 1.0 |
| | TAIL | 1.2 | 0.7 | 1.5 | 0.9 | 1.4 | 0.8 | 1.0 |
| | RAMP | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | 0.9 | 0.9 |

- Worst over every ringing drum, three velocity patterns (flat, accents, crescendo) and two decay settings, 88 ms to
  5.5 ms: HARD 26.9×, **TAIL 1.9×**, RAMP 1.1×. The product reports 1.7× for TAIL on its own patterns; the two agree.
- Accents and crescendos, which the product's study did not cover, show nothing new (TAIL 1.6× and 1.7×).
- **Attack:** under TAIL the 909 kick's re-hit is 1.0× its own attack at every interval. Under RAMP it is 0.1–0.4×: the
  909 kick's deliberate click is lost on re-hits. HARD and RAMP start each re-hit wherever the wave was (lowest
  correlation with the single hit −1.0, an inverted attack); TAIL's lowest is 0.83.
- Hit-to-hit peak level spread (flat rolls): HARD 3.2 dB, TAIL 1.3 dB, RAMP 1.1 dB.

## 3. Peak level

Roll peak over the single-hit peak (dB), flat velocity, default decay:

| Drum | Mode | 88 ms | 44 ms | 22 ms | 11 ms | 5.5 ms | 2 ms | 1 ms |
|---|---|---|---|---|---|---|---|---|
| 808 kick | HARD | 0.4 | 0.3 | 0.2 | 0.2 | 0.0 | 0.1 | 0.1 |
| | TAIL | 0.0 | 0.0 | 0.0 | 0.1 | 0.0 | 4.4 | 6.8 |
| 909 kick | HARD | 1.0 | 1.6 | 1.4 | 1.4 | 1.1 | 1.5 | 1.3 |
| | TAIL | 0.0 | 0.0 | 4.3 | 4.7 | 4.4 | 0.0 | 3.9 |
| 808 low tom | HARD | 0.8 | 0.6 | 0.8 | 0.5 | 0.6 | 0.7 | 0.5 |
| | TAIL | 0.5 | 1.7 | 2.1 | 2.3 | 0.2 | 2.4 | 4.6 |
| 909 high tom | HARD | 0.5 | 0.3 | 0.3 | 0.1 | 0.2 | 0.4 | 0.3 |
| | TAIL | 2.1 | 3.6 | 4.0 | 4.6 | 0.0 | −0.3 | 3.1 |

- **16ths and 32nds (88 and 44 ms):** kicks do not rise at all. Toms rise up to 3.6 dB (909 high tom). The largest
  absolute peak over all ringing drums is *lower* with TAIL (0.87 per channel) than with HARD (0.96), because HARD
  lets the 909 kick build on its own ring.
- **22 ms to 5.5 ms:** up to **+4.7 dB** (909 kick), absolute peak 1.39 per channel against 0.96. The product reports
  the same +4.7 dB.
- **1–2 ms:** up to +6.8 dB (808 kick), absolute 1.40.
- RAMP never exceeds +0.6 dB.
- These are peaks at the drum synth's output at default LEVEL, before the mixer. Above 1.0 the result depends on
  the headroom after it, which was not measured here.
- Cause: for 3 ms the new attack is added to the fading old ring. It needs the two to line up, which is why the rise
  comes and goes with the interval.

## 4. Bass response and fast rolls

- **Kicks:** energy below 150 Hz relative to HARD: 808 within −0.9 to +0.2 dB from 88 ms to 5.5 ms; 909 within +0.1
  to +0.7 dB. At 1–2 ms up to +2.6 dB.
- **Low and mid toms:** the 808 low and mid toms and the 909 low tom stay within ±0.5 dB down to 22 ms. The 909 mid
  tom gains 2.4 to 3.1 dB at 44 and 22 ms. At 5.5 ms the 808 low tom, 808 mid tom and 909 low tom lose 2.0 to 4.2 dB:
  a tom restarted every 5.5 ms never completes a cycle, so its pitch gives way to the roll rate. That is inherent in
  restarting from rest.
- **High toms:** very little of a high tom lies below 150 Hz (−18 dB of its energy on the 808, −24 dB on the 909, for
  a single hit). HARD rolls have even less (−26 and −33 dB); TAIL rolls have −15 and −20 dB, close to the single hit.
  The ratio to HARD (+10 to +18 dB) therefore looks dramatic, but it is a small quantity returning to about the
  single hit's own share.
- Rim shot: almost no content below 150 Hz; its ratios are not meaningful and are not used.
- Total energy relative to HARD, 88 ms to 5.5 ms: −1.1 to +1.7 dB.

## 5. Real-time safety (code read and measured)

- **Allocation:** the tail voices are a fixed `std::array` in the class (48 voices). A global `operator new` counter
  around the render loop counted **0 allocations** in 8 s, both machines, all four modes.
- **Block size:** output is bit-identical for blocks of 32, 128, 1024 and an irregular sequence (1, 7, 64, 480, 33,
  512, 3, 129).
- **Cost:** every drum rolled at 5.3 ms with the longest decays: 808 1.37 s against 1.12 s for 8 s of audio (+22 %),
  909 1.44 s against 1.13 s (+27 %); at 16ths +5 % and +4 %. Single timings on a shared 2-CPU machine (best of
  five): indicative only. The product reports +45 % and +60 % on its own worst case; the difference is within what
  the two patterns and machines explain, and I do not treat either as exact.
- **Code read:** no lock, no system call and no unbounded loop was added. When all four tails of a drum are busy the
  furthest-faded one is replaced, which bounds the work and leaves a small edge (1.4× worst at 1–2 ms). All-notes-off
  fades the tails as well. Tail voices draw from the shared noise generator, so the noise sequence of other drums
  shifts while a tail is sounding; this is inaudible in kind and changes no single hit.
- Not covered: the real audio thread, macOS and Windows builds, denormal behaviour under the host's settings.

## 6. The trade-off, for the owner

| | TAIL 3 ms (in the build) | RAMP 1 ms (test-only) |
|---|---|---|
| Click removed | yes (1.9×) | yes (1.1×) |
| Each hit sounds like the drum's own attack | yes | no: the 909 kick's click is largely lost on re-hits, and hits start mid-wave |
| Peak at 16ths and 32nds | unchanged or lower | unchanged |
| Peak in rolls of 22 ms and faster | up to +4.7 dB (+6.8 dB at 1–2 ms) | unchanged |
| Low end in very fast rolls | toms lose up to 4.2 dB at 5.5 ms | unchanged |

- **Engineering recommendation: keep TAIL 3 ms.** It preserves the 808 and 909 attacks, which is the stated intent,
  and at musical roll speeds up to 32nds its peaks are no higher than before. The peak rise needs rolls of 64th
  notes or faster at 170 BPM.
- If that rise matters to you, the choice is a product decision: accept it, or ask the product session for a variant
  that limits the overlap. I have not designed or tested one, and I make no claim about how one would sound.
- This is not heritage DSP in my reading (a modern 4× oversampled synth), but the decision is yours.

## 7. Cross-build comparison tolerance (measured basis; provisional)

The reference commit `4f3c5858` was rebuilt four ways and all 310 renders compared with the retained reference:

| Build | Bit-identical | Largest difference |
|---|---|---|
| g++ 13.3.0 `-O3` again (rebuild control) | 310 of 310 | 0 |
| clang++ 18.1.3 `-O3` | 310 of 310 | 0 |
| g++ `-O3 -mfma -mavx2` (fused multiply-add) | 10 of 310 | 1.1 × 10⁻⁶ (−119 dBFS) |
| clang++ `-O3 -mfma -mavx2 -ffp-contract=fast` | 0 of 310 | 1.2 × 10⁻⁶ (−118 dBFS) |

- A second compiler alone changes nothing. Fused multiply-add, which ARM64 compilers apply by default, moves the
  audio by about one part in a million and does not grow over a render, even in the noise drums.
- **Tolerance adopted, provisional: largest absolute difference ≤ 1 × 10⁻⁵ (−100 dBFS)**
  (`reference.PROVISIONAL_CROSS_BUILD_TOLERANCE`, `compare --tolerance`). It is 8 times the largest measured effect
  and equals the tolerance of the product's own heritage test.
- It separates cleanly: the smallest real change in the Beta 3 build is 0.55, more than four orders of magnitude
  above it. With the tolerance, Beta 3 reads 224 within, 86 beyond: the same 86 as by exact comparison.
- A difference within the tolerance is consistent with another compiler or processor. It is not proof that nothing
  changed.
- **Not measured:** a real macOS ARM64 or Windows x64 build, and the platform maths libraries (`sin`, `exp`, `tanh`,
  `pow`), which the compiler experiment cannot vary. Until one real cross-platform pair is measured the tolerance
  stays provisional. That needs the product's CI to run the two drivers, which I have not asked for.

## 8. Reference renders

The 310 original renders stay as they are (`results/product/twisted_tracker/reference_4f3c585/`, unchanged and
verified). A reference for the corrected build is **not** added: the correction is not yet accepted.

## 9. Limitations

- Offline renders; Linux x64; one compiler for the evaluation itself.
- Default drum settings and longest decay. Presets, DRIVE and other sample rates were not swept here (the product
  reports 288 such cases, worst 1.71×, which I did not repeat).
- The step ratio and the peak are transparent measures, not calibrated audibility or loudness measures (LIM-105,
  LIM-106). No listening was done.
- Noise drums are untouched by the correction and were only checked for being unchanged (bit-identical).
