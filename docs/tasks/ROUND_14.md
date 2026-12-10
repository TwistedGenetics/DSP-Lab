# DSP-Lab — Round 13 Engineering Review and Round 14 Development Instructions

## 1. Round 13 review

The independent reviewer acknowledges the following progress:

- 3,107 regression tests passed.
- 198/198 laboratory validation checks passed.
- Real musical sample testing completed.
- Fixed-duration raised-cosine release identified as the preferred anti-click candidate.
- Experimental natural sample termination guard developed.
- Active-tail processing overhead substantially reduced.
- Keyboard voice takeover protection investigated.
- Bounded release-tail takeover developed.
- Experimental OctaMED mixing model created.
- 808/909 release comparison completed.
- M2.3–M2.6 scientific review packages prepared.
- Previously interrupted development workstreams successfully resumed.

Continue from the existing Round 13 checkpoint.

Do not repeat completed experiments unnecessarily.

No production DSP changes, heritage baseline changes or experimental default promotions are authorised.

## 2. PB-008 — Final anti-click candidate development

The fixed-duration raised-cosine approach is provisionally preferred over pitch-dependent or sample-classification approaches.

Retain the following candidates for listening and product verification:

- 0.5 ms.
- 2 ms.
- 3 ms.

Use 2 ms as the primary engineering candidate and 3 ms as the alternative where additional suppression is necessary.

Neither is approved as the final production default.

The real breakbeat findings are particularly important:

- Original playback failed the provisional criteria on 8 of 107 slice-point cuts.
- Original playback failed on 10 of 107 mid-sound cuts.
- A 0.5 ms release corrected these measured failures.

Investigate the reported short flam introduced when an outgoing breakbeat slice includes the beginning of its next drum hit.

Determine whether this is musically significant.

Do not introduce complicated adaptive algorithms unless clear evidence establishes that they are necessary.

Preserve:

- Incoming sample transients.
- Sample-accurate timing.
- Existing sample pitch.
- Existing playback characteristics.
- Intentional heritage behaviour.

## 3. Natural sample termination protection

Progress the experimental output-time end guard.

The proposed value-or-slope edge rule is suitable for further experimental implementation, but its thresholds are not accepted as binding production criteria.

Investigate the remaining limitations:

- Pitch slides during termination.
- Vibrato during termination.
- Rapid pitch modulation.
- Reverse playback.
- Sample start and end offsets.
- Extremely short samples.
- High and low playback pitches.
- Quantisation order in 8-bit and 12-bit playback.
- Band-limited step settling.
- Stereo samples and different channel-ending values.

Review the proposed quarter-length cap carefully.

Round 13 reported substantial energy changes in extremely short samples. Establish whether these changes are acceptable or whether an alternative approach is required.

Requirements:

- Operate in output playback time.
- Never destructively modify sample data.
- Do not alter clean sample endings unnecessarily.
- Never apply termination fades to valid continuous loops.
- Keep heritage protection disabled by default.
- Preserve existing attacks and timing.

Prepare an experimental in-engine implementation for Twisted Tracker rather than relying entirely on faded source-file reconstruction.

## 4. Active-tail candidate

The busy-mask optimisation is promising and should progress to independent source-code review and product test-only integration.

Retain:

- Preallocated release-tail storage.
- Active-tail tracking.
- Deterministic processing order.
- Keyboard voice takeover protection.
- Bounded processing.
- No memory allocation on the audio thread.
- No blocking locks on the audio thread.

Review the existing candidate diff:

`scripts/product/twisted_tracker/tail_active_candidate.diff`

Investigate the remaining failure case where all 24 quick takeover slots are occupied and an existing tail must be cut.

Establish the circumstances under which this can occur, including:

- Simultaneous MIDI events.
- Dense MIDI bursts.
- Rapid keyboard triggering.
- Multiple sequencer tracks.
- Maximum supported polyphony.
- Long creative fade commands.

Do not claim that abrupt tail termination has been eliminated universally while this fallback remains.

Measure worst-case CPU consumption, not only average or idle overhead.

Include small buffers, high sample rates and maximum track usage.

Prepare a concise product integration specification for the Twisted Tracker development session.

## 5. Sample browser protection

The browser playback path remains separate from the sequencer voice implementation.

Prepare an experimental release design covering:

- Stop.
- Pause.
- Sample switching.
- Restarting the current sample.
- Changing audition position.
- Rapid audition navigation.
- Safe sample-buffer lifetime management.

Compare 3 ms and 5 ms raised-cosine release candidates.

Ensure the browser does not retain unnecessary resources or introduce playback delays.

Do not alter production browser behaviour until reviewed.

## 6. Listening comparisons

Retain all existing Round 12 and Round 13 recordings.

The owner has not yet approved a final release duration.

Do not regenerate completed comparison sets unnecessarily.

Continue to verify that all supplied download links are accessible.

When owner samples become available, use them locally only.

Prioritise:

- Real chopped Amen-style breaks.
- Sustained sub bass.
- Reese bass.
- Cymbal-heavy breaks.
- Long-decay kicks.
- Rapid breakbeat retriggering.

Compare with equivalent Ableton Simpler renders when available.

The previous absolute -40 dB step criterion remains rejected as a universal threshold.

Any newly proposed measurement floors or relative thresholds remain provisional until independently reviewed and supported by listening evidence.

## 7. PF-007 — Creative per-step fade-out

Progress the final engineering specification using the Round 13 findings.

Provisionally retain the following EFx millisecond mapping:

| Parameter | Duration |
|---|---:|
| 1 | 1 ms |
| 2 | 2 ms |
| 3 | 3 ms |
| 4 | 4 ms |
| 5 | 5 ms |
| 6 | 8 ms |
| 7 | 12 ms |
| 8 | 20 ms |
| 9 | 30 ms |
| A | 50 ms |
| B | 75 ms |
| C | 100 ms |
| D | 150 ms |
| E | 250 ms |
| F | 400 ms |

Explicitly define EF0 and E30 behaviour.

Retain E3x for tempo-relative fades, subject to final mapping approval.

Investigate:

- Long fades across consecutive notes.
- Release-tail takeover.
- Instrument envelope interaction.
- Tempo changes during a fade.
- Song stop.
- Pattern looping.
- Reverse playback.
- Heritage playback compatibility.

A bounded release-tail pool is preferred over allocating hundreds of additional voices.

However, the takeover mechanism must be validated under saturation.

Legacy MOD imports must retain their previous behaviour.

SAVE MOD must not export EFx and E3x with incompatible ProTracker meanings.

Clearly report unsupported effects during export.

Creative fade commands must remain separate from automatic anti-click protection.

Songs without the new commands must retain their existing sound.

## 8. OctaMED-authentic playback experiment

The independent reviewer supports further investigation of a separate experimental OctaMED-authentic mixing option.

The existing 8CH GRIT implementation must remain unchanged.

Continue researching:

- Original OctaMED channel pairing.
- Sample halving and rounding behaviour.
- Shared hardware volume registers.
- Post-mix volume adjustment.
- Quantisation before stereo separation.
- Standard and HQ mixing modes.
- PAL and NTSC timing differences.
- Original software mixing rates.
- Original interpolation behaviour.

Obtain the complete Soundstudio manual mixing-rate section where possible.

The proposed PAL rates remain derived estimates rather than confirmed historical values.

Prepare two experimental volume-control approaches:

A. Historically accurate shared volume per hardware channel pair.

B. Independent track volume as an explicitly documented modern departure.

Compare their musical consequences and compatibility.

Do not select either as a production default.

Investigate original Amiga hardware or suitable emulator measurements where available.

Clearly distinguish verified historical facts from inferred behaviour.

Prepare representative listening examples comparing:

- Existing A500 playback.
- Existing 8CH GRIT.
- Experimental OctaMED standard mixing.
- Experimental OctaMED HQ mixing.

Use identical source material and appropriate gain-matched comparisons.

The objective is to preserve the existing vintage sound while investigating a more historically authentic additional option.

## 9. 808 and 909 drum engines

Retain the current 3 ms production correction.

Round 13 found no compelling improvement from replacing it with a 2 ms raised-cosine release.

Do not continue repeating this comparison without a new engineering reason.

Preserve all intentional attacks, synthesis characteristics and historical reference evidence.

Only reopen this investigation if owner testing or new measurements identify a meaningful defect.

## 10. M2.2 — Baseline Revision 2

The acceptance package remains ready for formal review.

Preserve all verified hashes and historical evidence.

Do not automatically promote the baseline.

Owner acceptance remains outstanding.

## 11. M2.3 — Spectral claim scope

The completed claim-scope review package is acknowledged.

Prepare concise answers to the outstanding independent review questions concerning:

- Resolution-cell measurements.
- Model-resolved claims.
- Conditional spectral aggregates.
- Unmodelled neighbouring components.
- White-noise-conditional claims.
- LAB-NLA-008.
- Applicability of R-2.

Clearly distinguish resolution-cell content from an independently resolved spectral line.

Retain Revision 1 as the production default.

No new calibration or binding experiment is authorised by this instruction.

## 12. M2.4 — E-T2 trusted-gate validation

The E-T2 preregistration and L0 statistical-law check are acknowledged.

Before approval, clarify:

- The proposed decision thresholds of (23, 52) versus (24, 52).
- Overall false-rejection probability.
- Stage-transition rules.
- The Hann-window arm.
- Statistical power against global false-report inflation.
- Statistical power against inflation confined to one family.

The reported power of approximately 0.994 applies when all six families double.

The reported power of 0.082 for a single affected family is an important limitation.

Investigate whether the proposed validation design adequately protects individual families or whether supplementary acceptance criteria are necessary.

Do not change AC-RS-7.

Do not spend reserved seeds or roots.

Do not launch E-T2 until independent review and owner approval.

## 13. M2.5 — Parallel scientific execution

The worker-failure correction and deterministic parallel execution evidence are promising.

Continue preparing independent review evidence for:

- Revision 5 scientific methodology.
- R5-2.
- Dispersion rules.
- Independent capture pairing.
- A3/A4 evaluation before A8.
- Unit-mode execution.
- Checkpoint integrity.
- Deterministic aggregation.
- Failure recovery.

Investigate the outstanding family-level `--jobs` hang.

Measure worker-count scaling when suitable resources are available.

Cross-platform record hashes remain outstanding.

Do not launch the full estimated 11.6-hour binding experiment.

Do not start unauthorised local computing.

Respect Music Production Protection at all times.

## 14. M2.6 — Reference-library acceptance

The completed acceptance package is acknowledged.

Prepare concise responses to outstanding review items R-1 and CQ-25 through CQ-34.

Preserve reference-only status.

Do not integrate these algorithms into production products or change their acceptance status without review and approval.

## 15. M2 programme progression

Review the remaining M2.7–M2.10 development requirements against the existing approved programme.

Identify:

- Dependencies on earlier M2 acceptance decisions.
- Work that can safely proceed independently.
- Outstanding scientific specifications.
- Required validation evidence.
- Opportunities to avoid duplicated research.

Do not invent additional milestones or expand programme scope.

Prioritise completing existing scientific acceptance work before starting unnecessary new research.

## 16. Product coordination

Prepare a consolidated Twisted Tracker engineering handover containing:

- PB-008 fixed-release candidates.
- Experimental natural termination guard.
- Active-tail optimisation.
- Keyboard voice takeover.
- Tail saturation limitations.
- Sample browser release design.
- PF-007 compatibility requirements.
- OctaMED experimental findings.

Coordinate native product verification with the next scheduled authorised Twisted Tracker build.

Do not trigger redundant product builds.

Preserve production DSP and all heritage baselines.

## 17. GitHub Actions and development efficiency

Round 13 identified unnecessary CI cancellations caused by parallel sessions pushing changes within minutes of each other.

Batch related development changes before pushing where practical.

Coordinate parallel workstreams so that routine CI is not repeatedly started and cancelled.

Retain meaningful commits and engineering evidence.

Do not bypass required validation simply to reduce costs.

Use existing infrastructure.

Report estimated gross GitHub Actions usage separately from actual billed expenditure.

## 18. Session wrapping and continuity

Preserve this instruction in the permanent engineering record.

When `/wrap` is used, record:

- Current branch and commit.
- Completed requirements.
- Outstanding requirements.
- Uncommitted work.
- Failed experiments.
- Pending scientific reviews.
- Owner decisions.
- Development restrictions.
- Exact continuation instructions.

When `/start DSP-Lab` is used, resume from the recorded checkpoint.

Do not repeat completed work merely because a new conversation has started.

## 19. Engineering governance

Claude remains the implementation engineer.

ChatGPT remains the independent engineering authority and technical reviewer.

The owner retains final approval.

Do not interpret provisional reviewer support as final product acceptance.

No production defaults, heritage baselines or unapproved scientific acceptance criteria may be changed.

Report at the next meaningful checkpoint with:

- Experimental implementation findings.
- Product integration specifications.
- Remaining DSP limitations.
- Scientific review responses.
- Validation results.
- Verified listening-file links.
- Computing expenditure.
- Outstanding owner decisions.

The priority is now completing and transferring validated engineering work, rather than extending investigations indefinitely.