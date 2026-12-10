DSP-Lab — Round 14 Engineering Review and Round 15 Instructions

Continue from the completed Round 14 checkpoint on development/m2-advanced.

All existing standing rules, approved specifications and engineering restrictions remain in force.

1. Round 14 review

The independent reviewer acknowledges:

* 3,138 regression tests passed.
* 198/198 laboratory validation checks passed.
* Successful routine Linux CI.
* Improved in-engine natural termination guard.
* Active-tail saturation investigation.
* Original OctaMED player source-code research.
* M2.3–M2.6 review responses.
* M2.7–M2.10 programme review.
* Consolidated Twisted Tracker engineering handover.
* Improved CI efficiency.

Do not repeat completed investigations without a new engineering justification.

2. PB-008 — Anti-click candidate

Retain the fixed raised-cosine release as the preferred experimental approach.

* 2 ms primary candidate.
* 3 ms alternative.
* 0.5 ms retained for comparison.

Do not introduce adaptive pitch-dependent or sample-classification algorithms without compelling evidence.

The latest breakbeat investigation indicates that the flam problem is relatively uncommon with the product’s own slicer and does not occur through the tested default slice playback path.

Investigate the remaining PLAY THRU, 9xx and whole-loop retrigger cases only where necessary.

Review Twisted Tracker Checkpoint 6 findings, particularly:

* skipUnsounded.
* stopAtOnset.
* Simultaneous MIDI burst behaviour.
* Proposed pre-roll release.
* In-engine natural termination measurements.

The skipUnsounded rule is provisionally supported. A voice that has rendered no audio should not generate an outgoing release tail.

Investigate whether correcting late automatic slice points is preferable to introducing additional playback complexity.

Do not modify existing saved slice positions automatically.

Final release duration remains subject to listening and owner approval.

3. Natural sample termination guard

The Round 14 in-engine implementation is promising.

Provisionally retain:

* Output-time operation.
* Gain after quantisation.
* Non-destructive processing.
* One common gain envelope for stereo channels.
* No protection on valid continuous loops.
* Region-end protection disabled by default.
* Heritage protection disabled by default.

The proposed exclusion of notes shorter than four times the guard duration is suitable for experimental evaluation.

However, explicitly document that this leaves some very short samples unprotected.

Investigate the remaining cases:

* A500 at C-1 and C-2.
* Gapped slice endings.
* Extremely short percussion.
* Stereo samples with different ending characteristics.
* Band-limited step settling.

Retain 1 ms and 2 ms guard candidates.

The edge thresholds remain provisional. Do not promote them to binding acceptance criteria.

4. Active-tail processing and saturation

The 32-slot candidate is provisionally supported for test-only product integration.

Review:

tail_active_candidate_r14.diff

Coordinate with the existing Checkpoint 6 product implementation rather than replacing its newer experimental changes indiscriminately.

Preserve:

* Busy-mask optimisation.
* Safe mask construction.
* Deterministic rendering order.
* Preallocated storage.
* No new audio-thread allocations.
* No new audio-thread blocking locks.
* Keyboard voice takeover protection.
* The skipUnsounded candidate.

The remaining saturation failure must remain documented.

Do not claim universal click prevention when extreme simultaneous MIDI events can still force abrupt tail termination.

The reported 98% processing utilisation at 192 kHz requires particular attention.

Investigate bounded processing alternatives if native measurements establish insufficient headroom.

Do not increase voice-pool capacity indefinitely.

Prepare measurements for the next scheduled Twisted Tracker native build covering:

* 44.1, 48, 96 and 192 kHz.
* Small and normal audio buffers.
* Maximum track count.
* Simultaneous MIDI events.
* Long creative fades.
* Worst-case block processing time.
* Missed audio deadlines.
* Tail saturation counts.

Expose relevant saturation counters through experimental diagnostics.

5. Browser audition protection

Retain both 3 ms and 5 ms raised-cosine candidates.

Twisted Tracker’s Checkpoint 6 evidence supports 3 ms for faster navigation with the existing two-slot design.

DSP-Lab’s improved takeover design may make 5 ms more practical.

Compare both using the same improved implementation.

Validate:

* Rapid sample switching.
* Stop and pause.
* Restarting.
* Seeking.
* Simultaneous preview events.
* Release-slot saturation.
* Deferred buffer reclamation.
* No read-after-free.
* No audio-thread allocation or destruction.
* No additional incoming audition latency.

Coordinate with the existing product study.

Do not activate production browser protection yet.

6. STOP button protection

Register the newly identified hard-cut behaviour under PB-008.

Investigate a short release when sequencer playback is stopped.

Requirements:

* Transport stops immediately.
* No further sequencer notes are triggered.
* Existing effects-tail behaviour is preserved.
* No additional latency.
* No unexpected continuation of playback.
* Heritage behaviour remains unchanged when protection is disabled.

Also evaluate repeated STOP, immediate STOP/PLAY transitions and project replacement.

Keep the implementation experimental pending review.

7. OctaMED Standard and HQ

The original pro8player.a 6.0 source-code evidence is an important development.

Treat the inspected source as primary evidence of that specific player’s implementation.

Do not yet claim complete hardware or emulator equivalence.

Continue investigating:

* Period 227 standard mixing.
* Period 124 HQ mixing.
* PAL and NTSC clocks.
* Non-interpolated playback.
* Fractional-position truncation.
* Eight-bit wrapping addition.
* Sample halving and rounding.
* Shared hardware volume.
* Volume slides.
* One-shot termination at mixing-buffer boundaries.
* Differences between player versions.

PAL is the preferred provisional clock for the experimental models, with NTSC retained for comparison.

Retain both volume-control experiments:

A. Authentic shared hardware volume.

B. Independent track volume as a documented modern departure.

Do not select either as the production default.

Seek suitable emulator or hardware reference measurements where practically available.

Do not repeatedly attempt inaccessible archives or unavailable emulator environments.

Document remaining evidence gaps clearly.

The proposed OctaMED Standard and OctaMED HQ models are registered as Twisted Tracker PF-023 and must eventually appear in the existing AUDIO dropdown following validation and approval.

Preserve the existing A500, A1200, A4000 and 8CH GRIT implementations unchanged.

Retain the existing listening recordings and verified links.

8. PF-007 — Creative fade commands

Reconcile the DSP-Lab specification with the latest Twisted Tracker specification, including Checkpoint 6 section 9.

Retain the proposed EFx mapping beginning at 1 ms:

1, 2, 3, 4, 5, 8, 12, 20, 30, 50, 75, 100, 150, 250 and 400 ms.

Provisionally retain:

* EF0 as no-operation.
* E30 as the remainder of the step, with duration determined at activation.

The format-gated compatibility approach is preferred over unnecessarily removing legacy effect data during project loading.

Investigate:

* Legacy MOD import.
* Legacy command preservation.
* Round-trip compatibility.
* Potential conflicts with the proposed inert legacy command encoding.
* MOD export warnings.
* Song format v40.
* Older-version project backups.
* Creative fade interaction with automatic anti-click protection.
* STOP behaviour.
* Long fades and saturation.

Distinguish original legacy E3x/EFx commands from Twisted Tracker’s custom fade commands during export.

Do not discard legitimate legacy data unnecessarily.

Songs without newly programmed fades must retain their original playback behaviour.

Prepare one reconciled specification rather than maintaining conflicting product and laboratory requirements.

9. M2.2 — Baseline Revision 2

The acceptance package is ready.

Retain all verified hashes, evidence and existing limitations.

Formal acceptance remains pending independent review and owner approval.

No automatic promotion.

10. M2.3 — Spectral claim scope

The distinction between resolution-cell measurements, independently resolved lines and model-resolved claims is provisionally supported.

Prepare the final decision package covering:

* model_resolved.
* Conditional spectral aggregates.
* Unknown neighbouring components.
* LAB-NLA-008.
* White-noise assumptions.
* R-2 applicability.

Ensure conditional measurements cannot be presented as unconditional accuracy claims.

Revision 1 remains the default.

Do not launch additional calibration experiments without approval.

11. M2.4 — E-T2 statistical validation

The current global validation design does not adequately protect individual measurement families.

The reported power is approximately:

* 0.994 when all six families double.
* 0.082 when only one family doubles.

Prepare a final comparison of the registered design and supplementary per-family options.

Include:

* Global false-rejection probability.
* Per-family false-rejection probability.
* Combined familywise error.
* Exact decision thresholds.
* Stage-transition rules.
* Power against single-family defects.
* Power against reference degrees-of-freedom defects.
* Hann-window validation.
* Computational expenditure.

Clearly distinguish exploratory options from the preregistered experiment.

Any revised design must be preregistered before execution.

Retain AC-RS-7.

Do not spend reserved seeds or roots.

Do not launch E-T2 until the final design has been reviewed and the owner authorises execution.

12. M2.5 — Parallel scientific execution

The family-level worker hang correction is acknowledged.

Retain the failure-recovery regression and deterministic record ordering.

Prepare final acceptance evidence for D1–D7, including:

* Serial and parallel equivalence.
* Independent capture pairing.
* Dispersion rules.
* R5-2.
* A3/A4 sequencing before A8.
* Checkpoint integrity.
* Worker failure behaviour.
* Exit codes and incomplete-result handling.

Keep incomplete scientific runs distinguishable from valid completed experiments.

Do not repeat scaling measurements on an unsuitable two-CPU environment.

Prepare cross-platform verification for the next justified binding run.

The estimated 11.6-hour experiment remains unauthorised.

13. M2.6 — Reference-library acceptance

Consolidate the R-1 and CQ-25–CQ-34 responses into a final acceptance decision table.

Clearly identify:

* Supported requirements.
* Provisional thresholds.
* Remaining scientific limitations.
* Outstanding reviewer decisions.
* Outstanding owner decisions.

Retain reference-only status.

No production integration or automatic acceptance.

14. M2.7–M2.10 progression

Use the completed programme review to continue already-approved work that does not depend on unresolved earlier acceptance decisions.

Identify independent work packages and progress them where appropriate.

Do not unnecessarily stop the entire M2 programme while waiting for owner listening feedback.

Do not expand the approved programme or create additional milestones.

Prioritise completing the existing scientific programme.

15. Twisted Tracker coordination

Coordinate with Checkpoint 6 and the forthcoming Beta 3.1 Test Build 2.

The next product build should include the owner’s approved GUI corrections and the relevant test-only DSP measurement tools.

Provide a concise incremental handover covering changes since Round 14.

Do not duplicate the complete previous handover.

No separate native product build is required for DSP-Lab.

The production application must keep all experimental DSP disabled.

16. Listening and owner decisions

Do not regenerate existing comparison recordings unnecessarily.

Maintain verified access to:

* Round 12 bass and keyboard examples.
* Round 13 real-material examples.
* Round 14 flam comparisons.
* Round 14 OctaMED comparisons.

Prepare a concise owner decision sheet consolidating all genuinely outstanding choices.

Separate decisions that require listening from scientific or engineering decisions requiring independent review.

Do not ask the owner to approve technical matters that belong to the independent engineering reviewer.

17. Development efficiency

Continue the successful Round 14 approach of batching related changes.

Avoid unnecessary CI runs and cancellations.

Use existing infrastructure and respect Music Production Protection.

Do not launch expensive experiments or unauthorised local computation.

Do not repeat the completed 808/909 comparison unless new evidence requires it.

Preserve all outstanding instructions through /wrap and /start.

At the next checkpoint, report completed work, new evidence, unresolved limitations and decisions requiring approval.

The priority is completing scientific acceptance and preparing robust product-ready experimental DSP, rather than indefinitely expanding the research scope.

No production DSP activation, default changes or heritage baseline modifications are authorised.