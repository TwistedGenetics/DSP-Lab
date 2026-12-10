# DSP-Lab — Round 15 Engineering Review and Round 16 Development Instructions

## 1. Development continuity

Continue from `development/m2-advanced`, Round 15 checkpoint `44fb623`.

All previous standing instructions, engineering restrictions, owner decisions and outstanding acceptance requirements remain in force.

The independent reviewer acknowledges:

- 3,160 regression tests passed.
- 198/198 laboratory validation checks passed.
- Successful routine Linux CI.
- Improved active-tail integration.
- Experimental STOP protection.
- Song replacement defect identification and correction.
- Automatic slice-point investigation.
- Reconciled PF-007 specification.
- Consolidated scientific acceptance packages.
- Continued CI expenditure control.

Do not repeat completed research without a new engineering justification.

## 2. Correct the Twisted Tracker integration timeline

Twisted Tracker Beta 3.1 Test Build 2 has already been delivered.

Version: `1.01.0-beta.3.1-test.2`

Source: `b341dba0946f1476425f731d90c24d5ef1fa4767`

GitHub Actions run: `48530277931`

Latest product checkpoint: `b3.1/checkpoint-7`.

The product session is progressing the next consolidated development package, including the owner's AUDIO dropdown correction.

Update the DSP-Lab integration plan accordingly.

Round 15 and subsequent experimental changes should target the next scheduled Test Build 3.

Do not request a rebuild of Test Build 2.

## 3. Native measurement analysis — immediate priority

Twisted Tracker Test Build 2 has already executed the Checkpoint 6 experimental DSP measurement tools on macOS and Windows.

Retrieve and analyse the existing native evidence from:

`docs/engineering/evidence/beta3_1_tb2_2026-12-10/native/`

Review both platform directories.

Evaluate:

- Active-tail processing.
- Natural sample termination.
- Browser audition releases.
- Voice takeover.
- Tail saturation.
- Worst-case processing times.
- Platform differences.
- NEW-026 paced and unpaced measurements.

Distinguish clearly between the 24-slot implementation in Test Build 2 and the newer 32-slot laboratory candidate.

Do not attribute Round 15 improvements to a build that does not contain them.

Identify which conclusions are supported by existing native evidence and which require Test Build 3.

Produce a concise native validation report and incremental product handover.

No new native build is authorised solely for this analysis.

## 4. PB-008 — Song replacement defect

The newly identified experimental defect is significant.

Old release tails must never access sample data belonging to a newly loaded song.

The proposed `setSong` tail-clearing correction is supported for further experimental integration.

Validate:

- Loading a new song with active release tails.
- Different sample and instrument counts.
- Different sample lengths.
- Missing instruments.
- Empty projects.
- Long creative fades.
- Rapid consecutive project loading.
- Song replacement during playback.
- STOP followed by project replacement.
- Sample ownership and object lifetime.
- No stale references.
- No audio-thread allocation or destruction.

Ensure this correction does not affect existing production playback when studies are disabled.

Prepare explicit product regression tests.

Coordinate with PR-AUD-001's future ownership and reclamation architecture.

## 5. Fixed anti-click release

Retain:

- 2 ms primary experimental candidate.
- 3 ms alternative.
- 0.5 ms comparison.

The `skipUnsounded` rule is supported for further test-only integration.

Preserve:

- Sample-accurate incoming note timing.
- Original incoming attack.
- Original pitch.
- Original amplitude.
- Deterministic event ordering.
- Existing voice-stealing behaviour.
- Live and offline rendering consistency.

Do not introduce automatic limiting or gain reduction.

Do not introduce adaptive pitch-dependent or classification-dependent releases without compelling new evidence.

Continue validating the Round 15 candidate.

The final release duration remains an owner listening decision.

## 6. Active-tail storage and performance

The 32-slot candidate remains provisionally supported.

Retain:

- Safe full-mask construction.
- Busy-mask processing.
- Fixed storage.
- Deterministic traversal.
- Saturation counters.
- No new audio-thread blocking locks.
- No audio-thread allocations.
- Bounded processing.

Do not increase the voice pool further at this stage.

The reported 192 kHz deadline misses require investigation, but existing native evidence must be reviewed first.

Prepare a comparison of:

- Study disabled.
- Previous 24-slot candidate.
- Current 32-slot candidate.
- Ordinary 2 ms release usage.
- Ordinary 3 ms release usage.
- Long 400 ms creative fades.
- Dense MIDI triggering.
- Extreme saturation.

Measure or prepare measurement requirements for:

- 44.1, 48, 96 and 192 kHz.
- Small and standard audio buffers.
- Mean callback cost.
- 99th-percentile callback cost.
- Worst-case callback cost.
- Missed deadlines.
- Release-tail saturation.
- Maximum concurrent voices.

Investigate bounded alternatives only where necessary.

Do not claim universal click elimination when extreme events can still force abrupt termination.

## 7. Automatic breakbeat slicing

The `refineSliceOnsets` investigation is supported for further experimental evaluation.

The reported late slice-point mechanism is relevant to Jungle and Drum & Bass production.

Continue evaluating:

- Two-stage drum transients.
- Ghost notes.
- Kick and snare combinations.
- Closely spaced drum hits.
- Quiet preceding attacks.
- Cymbal and hi-hat transients.
- Breakbeat material.
- Different recording noise levels.
- Different sample rates.
- Different breakbeat tempos.

Determine whether the proposed onset refinement can incorrectly associate a separate preceding event with the intended drum hit.

Compare:

A. Existing automatic slice detection.

B. Refined onset positioning.

Assess:

- Transient preservation.
- Slice independence.
- Reordered slice playback.
- Attack energy.
- False onset movement.
- Perceived musical timing.

Retain the existing A/B listening pair.

Generate additional examples only where genuinely different material or failure cases justify them.

Do not alter existing saved slice positions.

Do not modify manual slice positions.

Do not compromise CHOPPAGE functionality.

The candidate applies only to newly generated automatic slices if subsequently approved.

## 8. Pre-roll investigation

Round 15 indicates that pre-roll cannot remove an unwanted transient already contained within the previous slice.

Prioritise correcting the slicer for this specific mechanism.

However, retain the outstanding pre-roll work package until the product-side investigation is complete.

Distinguish:

- Late slice markers.
- Correctly positioned slices.
- Whole-loop retriggers.
- Bass note replacement.
- Scheduled sequencer events.
- Live MIDI events.

Determine whether pre-roll provides meaningful improvement for cases unrelated to incorrect slicing.

No additional latency or incoming note displacement is permitted.

Do not introduce unnecessary playback complexity.

If the remaining evidence does not justify pre-roll, prepare a documented recommendation to close that research package.

## 9. Natural sample termination

Continue validating the experimental in-engine guard.

Retain:

- Output-time operation.
- Non-destructive processing.
- Gain after quantisation.
- Common stereo gain.
- Valid continuous loops untouched.
- Region-end protection off by default.
- Heritage protection off by default.

Compare:

A. Quarter-length guard cap.

B. No protection below four guard durations.

Investigate the musical and measurable differences for very short percussion.

Retain 1 ms and 2 ms candidates.

Continue reviewing:

- A500 residue at C-1 and C-2.
- High playback pitches.
- Pitch modulation.
- Reverse playback.
- START and END offsets.
- Gapped slice endings.
- Stereo samples with dissimilar endings.
- Band-limited step settling.

The edge thresholds and relative measurement floor remain provisional.

Do not promote them to binding acceptance criteria.

Do not remove intentional quantisation, aliasing or vintage playback characteristics.

## 10. STOP button protection

The Round 15 experimental STOP correction is supported for further testing.

Retain the short raised-cosine outgoing release.

Requirements:

- Immediate transport stop.
- No subsequent sequencer notes.
- No unexpected delayed notes.
- No long creative fades continuing after STOP.
- No additional latency.
- Existing effects-tail behaviour preserved.
- Heritage behaviour unchanged when protection is disabled.

Complete the missing effects-path investigation.

Evaluate:

- Reverb tails.
- Delay tails.
- External hosted effects where applicable.
- Repeated STOP.
- Rapid STOP/PLAY.
- STOP during sustained bass.
- STOP during breakbeats.
- STOP during audition.
- Song replacement.
- STOP during long creative fades.

Distinguish stopping a sample voice from stopping or clearing the entire effects-processing chain.

Do not truncate intentional reverb or delay tails without an approved product specification.

## 11. Sample browser audition

Retain 3 ms and 5 ms candidates.

The improved takeover model indicates that both release lengths can remain effective under rapid switching.

However, a model is not sufficient to establish product-level memory safety.

Review:

- Ownership transfer during takeover.
- Retire-list capacity.
- Simultaneous buffer references.
- Repeated sample selection.
- Rapid seek.
- Stop and pause.
- Restart.
- MIDI audition.
- Keyboard audition.
- Preview buffer replacement.
- Application shutdown.

Validate:

- No read-after-free.
- No stale buffer access.
- No audio-thread allocation.
- No audio-thread destruction.
- No added incoming playback latency.
- Bounded storage.

Investigate retire-list saturation and document the fallback.

Coordinate with the product session for test-only implementation.

Retain both durations pending practical listening.

## 12. PF-007 — Reconciled fade specification

The format-gated approach remains preferred.

Retain the proposed EFx mapping:

1, 2, 3, 4, 5, 8, 12, 20, 30, 50, 75, 100, 150, 250 and 400 ms.

Retain the proposed E3x tempo-relative mapping.

Provisionally retain:

- EF0 as no-operation.
- E30 duration fixed at activation.
- Legacy command preservation.
- Format v40 proposal.
- Project compatibility warning.
- One-time backward-compatible backup.
- MOD export reporting.

The code-42 loader hazard requires dedicated investigation.

Review every applicable loading and serialisation path.

Ensure that preserved legacy effects cannot become unintended arpeggios.

Evaluate whether a dedicated effect namespace or explicit format discriminator would be more robust than relying on an otherwise unused command number.

Compare alternatives without introducing unnecessary format complexity.

Validate:

- Legacy projects.
- Legacy MOD import.
- MOD export.
- Repeated save/load.
- Undo and redo.
- Pattern copy and paste.
- Instrument and pattern import.
- Project upgrades.
- Unsupported commands.
- Older application versions.

Preserve original legacy data wherever practical.

Clearly distinguish imported legacy E3/EF commands from newly authored Twisted Tracker fade commands.

No production implementation before final specification and owner approval.

## 13. OctaMED Standard and HQ — PF-023

Continue the authentic OctaMED playback research.

Treat original player source code as primary evidence of the inspected version's implementation.

Do not claim complete emulator or hardware equivalence.

Retain:

- PAL standard: approximately 15,625 Hz.
- PAL HQ: approximately 28,604 Hz.
- NTSC alternatives.
- Paired-channel operation.
- Eight-bit wrapping addition.
- Non-interpolated mixing.
- Fractional-position truncation.
- Shared volume-register behaviour.
- Mixing-buffer-dependent one-shot termination.

Continue investigating:

- Sample halving and rounding.
- Split-track volume slides.
- Player-version differences.
- OctaMED Soundstudio.
- Original timing.
- Hardware or emulator output.

PAL remains provisionally preferred.

Both volume approaches remain experimental:

A. Authentic shared pair volume.

B. Independent track volume as a documented modern departure.

Do not select a production default.

### UADE emulator reference

Prepare a controlled, isolated build plan for UADE and its required dependencies.

Include:

- Source repository and version.
- Dependency versions.
- Licence requirements.
- Source provenance.
- Build requirements.
- Test material licensing.
- Required disk space and computation.
- Reproducible reference rendering procedure.
- Comparison methodology.

Determine whether the intended UADE player genuinely exercises the relevant OctaMED Standard and HQ playback implementations.

Do not assume emulator support proves that the correct playback code is being executed.

Do not attempt to bypass execution-environment restrictions.

Do not install dependencies or enable local computing without the required owner approval.

Respect Music Production Protection.

The proposed emulator build remains awaiting owner authorisation.

The final validated models must eventually be selectable through Twisted Tracker's AUDIO dropdown.

Preserve all existing Amiga, Akai and 8CH GRIT implementations.

## 14. M2.2 — Formal independent acceptance preparation

Prepare a concise independent-review evidence index for baseline revision 2.

Include:

- Exact baseline commit.
- Configuration version.
- Reference hashes.
- Regression evidence.
- Cross-platform evidence.
- Existing limitations.
- Strict expected failure.
- Changes from revision 1.
- Acceptance criteria.
- Evidence supporting each criterion.

Do not regenerate established evidence unnecessarily.

The reviewer must be able to evaluate the package without reopening thousands of unrelated lines.

Retain the existing baseline and revision-1 production default until formal acceptance.

No automatic promotion.

## 15. M2.3 — Spectral claim scope

Progress the prepared D1–D7 decision package.

Retain the distinction between:

- Resolution-cell content.
- Independently resolved spectral lines.
- Model-resolved results.
- Conditional spectral aggregates.

Review CS-1 through CS-8.

Provide examples showing which measurement claims are permitted and which must be withheld.

Ensure conditional white-noise or neighbouring-component assumptions are visible in the result metadata.

Prevent conditional accuracy from being presented as unconditional accuracy.

Prepare contract and regression requirements where the approved programme permits.

Revision 1 remains the default.

No new calibration experiment is authorised.

## 16. M2.4 — E-T2 design finalisation

The latest statistical comparison indicates that the original global design has limited power against single-family defects.

The supplementary P2 design is promising because its reported combined false-rejection bound remains below the registered bound.

This is provisional reviewer interest, not selection or execution approval.

Prepare a final targeted comparison of:

- Original registered design.
- Per-family band.
- Per-family tail cap.
- P1.
- P2.

Include:

- Exact thresholds.
- Global false-rejection probability.
- Individual family false-rejection probability.
- Combined familywise error.
- Power against widespread defects.
- Power against isolated family defects.
- Reference degrees-of-freedom defects.
- Tail-only inflation.
- Hann-window validation.
- Stage-transition rules.
- Computational expenditure.

Clearly identify which hypotheses each supplementary criterion actually protects.

Review assumptions and dependence between family-level tests.

Retain AC-RS-7.

Do not modify reserved seeds or roots.

Do not run E-T2.

Prepare the final preregistration candidate for independent review.

Execution requires subsequent owner authorisation.

## 17. M2.5 — Parallel scientific execution

Continue completing the acceptance evidence.

The worker failure correction is acknowledged.

Preserve deterministic scientific records.

Review:

- D1–D7.
- A3/A4 sequencing.
- Independent capture pairing.
- Dispersion requirements.
- Checkpoint integrity.
- Worker termination.
- Incomplete scientific runs.
- Serial and parallel equivalence.
- Cross-platform record comparison.

I provisionally prefer distinguishing an execution failure from a completed scientific FAIL result using an explicit exit status and structured completion metadata.

Assess the proposed exit code 4 accordingly.

Do not change established exit-code contracts until compatibility consequences are understood.

Validate all calling scripts and downstream consumers.

Ensure stopped or crashed experiments cannot appear as completed scientific results.

The estimated 11.6-hour experiment remains unauthorised.

Scaling above two workers requires a suitable authorised environment.

Do not repeat unsuitable scaling tests.

Prepare the next binding cross-platform validation scope without launching it.

## 18. M2.6 — Reference-library review

Progress the acceptance decision table for R-1 and CQ-25–CQ-34.

Preserve reference-only status.

Clearly identify:

- Fully supported requirements.
- Provisional requirements.
- Remaining scientific assumptions.
- Unsupported claims.
- Required owner declarations.
- Required independent reviewer decisions.

Review the proposed degrees-of-freedom floor of 50.

Do not promote it to a binding requirement without supporting evidence and approval.

Retain the existing reference library unchanged.

No automatic integration.

## 19. M2.7–M2.10 development

Continue approved independent development work.

Complete the remaining six unconfirmed citation records where reliable sources are accessible.

Do not fabricate or infer inaccessible standards requirements.

Continue the existing programmes involving:

- Stereo and spatial measurements.
- Transient and envelope measurements.
- Reverberation and acoustic measurements.
- Device and measurement-profile contracts.

Use the existing approved milestone definitions as authoritative.

Prepare:

- Measurement conventions.
- Algorithm requirements.
- Input and output contracts.
- Reference fixtures.
- Uncertainty requirements.
- Regression strategies.
- Known limitations.
- Required owner decisions.

Distinguish measurable stereo properties from subjective perceptual width.

Distinguish different attack-time conventions.

Do not claim ISO or IEC conformance without access to the necessary licensed standards and supporting evidence.

Do not expand the programme with unnecessary additional milestones.

Do not stop independent M2.7–M2.10 development solely because earlier acceptance decisions remain outstanding.

## 20. Product integration standards

Coordinate with the Twisted Genetics Shared Development Architecture programme.

DSP-Lab remains an independent validation environment.

Avoid duplicated product-specific algorithms where shared testable components are appropriate.

Prepare reusable validation procedures for future Twisted Genetics products.

Do not modify product repositories.

Do not introduce unapproved shared-core dependencies.

Keep experimental algorithms separate from production implementations.

Every eventual product integration must identify:

- Algorithm version.
- Source provenance.
- Approved requirements.
- Validation results.
- Known limitations.
- Regression coverage.
- Product-specific compatibility restrictions.

## 21. Consolidated owner decision sheet

Update the existing Round 15 decision sheet.

Separate:

A. Listening decisions.

B. Owner approval and product decisions.

C. Independent scientific and engineering decisions.

Do not repeatedly ask the owner to approve technical matters that belong to the engineering reviewer.

Retain outstanding listening decisions involving:

- Anti-click release duration.
- Natural termination guard duration.
- Breakbeat flams.
- Refined slice positions.
- Browser audition release.
- OctaMED playback character.
- OctaMED volume behaviour.

Retain all existing verified listening files and links.

Generate new listening material only for genuinely new comparisons.

Record that Test Build 2 has already shipped.

Future experimental integrations target the next authorised build.

## 22. GitHub Actions and resource management

Continue the efficient batching approach.

Round 15's estimated gross CI expenditure was approximately $0.11.

Keep routine validation economical.

Do not launch a binding cross-platform run without justified scope and approval.

Do not launch the long M2.5 experiment.

Do not launch E-T2.

Do not enable local computing or install dependencies without authorisation.

Respect Music Production Protection.

Do not modify runners, infrastructure or workflows without approval.

Distinguish gross estimated CI usage from actual account billing.

Preserve existing repository visibility and security restrictions.

## 23. Round 16 deliverables

At the next meaningful checkpoint, provide:

1. Test Build 2 native measurement analysis.
2. Round 15 candidate source-review evidence.
3. Song replacement regression evidence.
4. Improved automatic slicing evaluation.
5. STOP effects-tail investigation.
6. Browser ownership and saturation validation.
7. Natural termination short-sample comparison.
8. Active-tail performance assessment.
9. PF-007 compatibility recommendation.
10. OctaMED emulator reference build plan.
11. M2.2 independent acceptance evidence index.
12. M2.3 claim-scope decision requirements.
13. M2.4 final preregistration candidate.
14. M2.5 acceptance and failure-status review.
15. M2.6 acceptance recommendation package.
16. M2.7–M2.10 development progress.
17. Updated owner decision sheet.
18. Incremental Twisted Tracker Test Build 3 handover.
19. Regression and CI expenditure summary.
20. Outstanding limitations and required approvals.

Preserve all outstanding work through /wrap and /start.

Continue independent approved work while awaiting owner listening decisions.

The objective is to complete the existing scientific programme and progress validated algorithms towards product integration, rather than indefinitely extending experimental research.

No production DSP activation, final playback default, heritage baseline modification, expensive experiment or product repository write is authorised by this instruction.