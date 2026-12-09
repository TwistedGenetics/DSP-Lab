# DSP-Lab — Round 12 Independent Engineering Review and Round 13 Instructions

## 1. Round 12 review

The independent reviewer acknowledges the following progress:

- 3,069 regression tests passed.
- 198/198 laboratory validation checks passed.
- Successful macOS, Windows and Linux CI.
- Identification and correction of artificial termination clicks in the previous listening examples.
- Delivery of 61 listening WAV files with verified repository locations.
- Measurement of Twisted Tracker's actual experimental outgoing release implementation.
- Primary historical evidence concerning OctaMED channel mixing.
- Correction of the Music Production Protection state-write race.

Continue the existing development programme.

No production DSP changes or heritage baseline modifications are authorised by this instruction.

## 2. PB-008 — Anti-click engineering

Round 12 supports raised-cosine release envelopes as the preferred candidate.

Retain the following provisional candidates:

- Sustained bass retriggering: 2–3 ms.
- Drum retriggering: 0.5–1 ms.
- Keyboard release: 3–5 ms.
- Browser stop, pause and switching: 3–5 ms.
- Natural sample termination away from zero: 1–2 ms end guard.

These are experimental candidates, not approved production defaults.

Investigate whether a single practical release duration can provide acceptable behaviour across representative musical material before introducing unnecessary adaptive algorithms or sample classification.

Compare fixed-duration and conditional approaches.

Preserve incoming sample attacks, exact note timing and existing sample playback behaviour.

Do not introduce automatic limiting or incoming fade-in to conceal overlap peaks.

## 3. Natural sample termination

The owner's listening feedback correctly identified artificial clicks in the earlier comparison recordings.

Keep that test-generation defect separate from natural termination clicks in the product.

Continue investigating the proposed end-of-sample guard.

Include:

- Samples ending at zero.
- Samples ending at positive and negative waveform peaks.
- Samples ending close to zero but with a steep waveform slope.
- Samples of extremely short duration.
- Different playback pitches.
- Reverse playback.
- Sample start and end offsets.
- Loop boundaries.
- Different interpolation modes.
- Stepped playback.

Evaluate whether the guard should operate over output playback time rather than a fixed number of source sample frames.

Do not apply termination fades to valid continuous loops.

Samples that already terminate cleanly should remain unchanged.

The original sample data must remain non-destructive.

## 4. Experimental release implementation improvements

Coordinate with the Twisted Tracker development session.

The current experimental implementation has three important limitations:

1. Keyboard voice takeover is not protected.
2. Existing release tails can be abruptly terminated when a slot is reused.
3. Engine processing time increases by approximately 14–15% because all 40 tail slots are checked continuously.

Investigate and recommend:

- Active-tail tracking rather than unconditional scanning.
- Preallocated and bounded voice-tail storage.
- Safe tail takeover without abrupt discontinuities.
- Predictable handling of rapid MIDI triggering.
- Safe handling of simultaneous events.
- No memory allocation or blocking locks on the audio thread.
- No unnecessary processing when protection is disabled or no tails are active.

Measure processing costs with:

- No active tails.
- One active tail.
- Multiple active tails.
- Maximum supported track count.
- Rapid keyboard and MIDI retriggering.
- High sample rates.
- Small audio buffers.

The objective is negligible idle overhead and predictable worst-case real-time performance.

Keep all implementation changes experimental pending independent review.

## 5. Listening and measurement validation

The owner has not yet supplied a verdict on the new listening comparisons.

Do not declare any particular release duration approved before listening feedback.

Retain the Round 12 recordings and verified download locations.

Do not regenerate all 61 files unnecessarily.

Continue preparing comparisons using real musical samples where appropriate and legally available.

Prioritise:

- Chopped Jungle and Drum & Bass breaks.
- Sustained sub bass.
- Reese bass.
- Cymbal and ride tails.
- Long-decay kicks.
- Percussion ending away from zero.

The synthetic Jungle result does not establish that real chopped breaks never require anti-click protection.

Compare against Ableton Simpler when equivalent owner renders are available.

The absolute -40 dB discontinuity criterion remains rejected as a universal acceptance threshold.

The proposed relative criteria remain provisional until measurements can be related to audible results.

## 6. OctaMED and Amiga authenticity

Round 12 has established meaningful historical evidence that the current 8CH GRIT implementation differs from original OctaMED behaviour.

Investigate a separate experimental OctaMED-authentic mixing model.

Preserve the existing 8CH GRIT implementation unchanged.

The experimental model should investigate:

- No software channel splitting in four-channel mode.
- Correct channel pairing in five, six, seven and eight-channel modes.
- Sample halving and quantisation behaviour.
- Shared Paula hardware volume registers.
- Volume adjustment after pair mixing.
- Quantisation before stereo separation.
- Original hard-panned hardware channel architecture.
- Original software mixing rates.
- Standard and high-quality mixing modes.
- Low-volume distortion.
- Interaction between the 8-BIT and GRIT options.

Distinguish confirmed primary documentation from historical interpretation and unverified hardware assumptions.

Where possible, obtain the complete original documentation supporting the reported 15,768 Hz and 28,867 Hz mixing rates.

Compare the experimental model against:

- Existing Twisted Tracker GRIT.
- The existing A500 model.
- Original OctaMED documentation.
- Reference emulator or hardware measurements, where available.

Use representative bass, drums, breaks, quiet signals and sustained material.

Do not integrate the alternative model into production until its authenticity and compatibility have been reviewed.

The objective is to offer a potentially more authentic playback option without changing the sound of existing projects.

## 7. PF-007 — Creative per-step fade-out

Continue reviewing the proposed EFx millisecond and E3x tempo-relative fade commands.

Evaluate the proposed EFx entries beginning at:

- 1 ms.
- 2 ms.
- 3 ms.
- 5 ms.

Retain the distinction between automatic anti-click protection and deliberately programmed creative fades.

Investigate long fades and consecutive triggering.

A two-tail pool must not abruptly discard sounding tails when fades extend to hundreds of milliseconds.

Compare bounded tail takeover against larger preallocated tail pools.

Ensure:

- No incompatible commands are activated when importing legacy MOD files.
- No destructive or unrelated ProTracker commands are generated during MOD export.
- Unsupported effects are clearly reported.
- Songs without the new commands retain their previous sound.
- Heritage playback remains unchanged unless the user deliberately applies a creative fade.

Prepare the specification for independent review.

## 8. 808 and 909 drum engines

Retain the current 3 ms production correction.

Complete the previously deferred comparison of a 2 ms raised-cosine outgoing drum tail against the existing correction.

Evaluate:

- Single-hit preservation.
- Kick and tom retriggering.
- Rapid rolls.
- Overlap peaks.
- Tuning extremes.
- Attack settings.
- Long decay settings.
- CPU overhead.

Do not modify intentional drum attacks.

No production drum-engine changes are authorised.

## 9. M2.2 — Baseline Revision 2

The owner acceptance package is acknowledged.

Preserve the verified baseline hashes and historical evidence.

Keep formal acceptance pending the independent review and owner's explicit approval.

Do not promote the baseline automatically.

## 10. M2.3 — Spectral measurement

Complete the outstanding review package covering:

- Resolved-line labels.
- Resolution-cell measurements.
- Conditional spectral aggregates.
- Unknown neighbouring components.
- White-noise-conditional claims.
- LAB-NLA-008.

Retain Revision 1 as the default.

Do not conceal the limitations of claims involving unresolved spectral components.

## 11. M2.4 — Trusted-detection gate

Review the proposed two-stage validation using 12,000 and 24,000 captures.

The reported statistical power of 0.994 against a doubled false-report rate is promising but remains subject to review.

Prepare the complete E-T2 preregistration, including:

- Null hypothesis.
- Alternative hypothesis.
- Acceptance and rejection thresholds.
- Stage-transition rules.
- Overall false-rejection probability.
- Statistical power.
- Reproducibility requirements.
- Computational cost.

Evaluate the proposed free statistical-law check before committing resources to the full experiment.

Retain AC-RS-7 and its existing count criterion.

Do not use reserved binding roots or launch a binding experiment before approval.

## 12. M2.5 — Statistical validation and parallel execution

The parallel-safe harness is acknowledged as promising.

Complete:

- Independent serial-versus-parallel equivalence evidence.
- Timing measurements.
- Worker-count scaling.
- Memory consumption measurements.
- Reproducibility across platforms.
- Deterministic aggregation.
- Failure recovery.
- Final Revision 5 review package.

Confirm that changing worker counts, block sizes and execution order does not change the statistical experiment.

Do not launch the full estimated 11.6-hour binding experiment yet.

Use existing computing infrastructure only, subject to Music Production Protection and the owner's explicit permission for local computation.

## 13. M2.6 — Reference library

Complete the outstanding acceptance package.

Preserve reference-only status until independent review and approval.

Do not integrate unapproved reference algorithms into production products.

## 14. Model usage limits and development continuity

The outstanding workstreams that stopped because of model usage restrictions must retain their existing work, evidence and checkpoints.

Where another available model can safely continue the same work without compromising scientific quality, use it where appropriate.

Do not restart completed experiments or create unnecessary duplicate work.

Do not discard preregistered methods or reserved evidence.

Clearly report work that remains blocked by model availability.

## 15. Computing and expenditure

Continue minimising unnecessary GitHub Actions usage.

Reuse existing infrastructure and cached build outputs.

Coordinate Twisted Tracker's native DSP measurements with its next scheduled authorised build.

Do not trigger redundant native builds.

Preserve the corrected Music Production Protection behaviour.

Do not interfere with Ableton, Core Audio, production plugins or the owner's music workstation.

Report estimated gross CI usage separately from actual billed expenditure.

## 16. Engineering governance

Claude remains the implementation engineer.

ChatGPT remains the independent engineering authority and technical reviewer.

The owner retains final approval.

No production defaults may be changed without approval.

No heritage baseline changes are authorised.

Report at the next meaningful checkpoint with:

- PB-008 experimental findings.
- Natural termination guard validation.
- Active-tail processing improvements.
- Tail takeover behaviour.
- OctaMED authenticity research.
- Drum-engine comparison results.
- M2.3–M2.6 review progress.
- Regression results.
- Computational expenditure.
- Remaining limitations.
- Decisions requiring owner approval.

The primary objectives remain eliminating unwanted clicks, preserving drum punch, improving historical playback accuracy and maintaining scientific integrity throughout DSP-Lab.