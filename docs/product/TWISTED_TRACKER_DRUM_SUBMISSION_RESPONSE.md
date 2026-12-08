# Response to the product session's drum re-hit submission

Answers `docs/engineering/DSP_LAB_SUBMISSION_DRUM_REHIT.md` (product branch `b3/checkpoint-4`, read on 2026-12-08,
read-only). The measurements were made before that document was read, on `b3/checkpoint-3` (`c6a90388…`); the drum
synth source is the same in both. Full report: `docs/reports/PRODUCT_TEST_TWISTED_TRACKER_03.md`. DSP-Lab measures and
reports; the decision below is the owner's.

**Owner decision (OWNER-027):** the 3 ms correction stays as the Beta 3 candidate, subject to the owner's listening.
The fixed per-drum fades are not adopted. Adaptive fades are deferred until after Beta 3. The release is not to be
delayed for further drum work.

| Asked | Answer | Evidence |
|---|---|---|
| 1. Do the figures reproduce with DSP-Lab's own drivers and measures? | **Yes.** Proposal: 2.0× and +1.1 dB (submission: 2.0×, +0.9 dB); 3 ms: 1.9× and +4.7 dB (1.7×, +4.7 dB); correlations 0.89 and 0.83 (the same) | report §2 |
| 2. Is 0.25 ms on the 909 kick, and 0.5 ms on the 909 mid and high toms, free of an audible edge? | **Not established, and the measurements argue against relying on it.** At factory settings the edge is within 2×. With ATTACK at 0 the 909 kick has nothing to cover the fade: 2.1× at factory tune, **3.3× at TUNE −12**, and a broadband edge up to +12 dB over a single hit. Audibility itself needs ears: listening file 6 is this case | report §3, §6 |
| 3. Behaviour away from the measured conditions | Measured: TUNE −12 / 0 / +12, TONE 0 / 100, longest DECAY, accents, crescendos, ghost notes (velocity 12 after 127). Result: the proposal's peak advantage is nearly gone at TUNE +12 (+3.8 to +4.6 dB) and its edge grows at TUNE −12 or TONE 0 (worst 3.3×, +14.7 dB). **Not measured:** shortest DECAY, LEVEL, the ACCENT control, the factory presets, DRIVE, 44.1 and 96 kHz for the roll study | report §3, §7 |
| 4. Should the fade times follow a drum's settings? | **Yes; that is the main finding.** A fixed table fitted at factory settings does not hold when TUNE or TONE move. No such variant was designed or tested here | report §1, §3 |
| 5. Listening | DSP-Lab has no ears either. Seven files (original, 3 ms, per-drum in each) were given to the owner, including the two weakest cases | report §6 |
| 6. Cross-platform tolerance | Provisional 1 × 10⁻⁵, from compiler and fused-multiply-add variants on Linux x64. It applies to whichever correction ships. One native run per platform settles it: `docs/product/TWISTED_TRACKER_CROSS_PLATFORM_REQUEST.md`, for the build already planned | product test 02 §7 |

Also measured, not asked: the proposal costs less processing than 3 ms in the worst case (+16 % and +9 % against
+23 % and +26 %); a uniform 2, 1.5 or 1 ms fade is not better than either; in a full-kit pattern the two corrections
peak within 0.06 of each other.
