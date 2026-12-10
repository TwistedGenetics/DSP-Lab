# DSP-Lab — Round 16 Checkpoint 2: Engineering and Owner Direction

**Date:** 10 December 2026  
**Reviewed commit:** `99e5ebdb06283803fba189e590ce8b69c4e00712`  
**Independent engineering authority:** ChatGPT

Round 16 Checkpoint 2 has been reviewed. The reported regression results, 198/198 laboratory validation and successful cross-platform CI are acknowledged.

Conditional approval is granted to continue development under the following directions.

## 1. Owner decision register

Record the following decisions, including their conditions and restrictions.

| Reference | Direction |
|---|---|
| P1 | Approve Test Build 3 experimental contents, subject to outstanding pre-build engineering checks. |
| P2 | Approve v40 format design with one-time v39 backup. Preserve imported legacy E3/EF commands when exporting MOD files and report excluded fade commands. Approve staged original-sample ownership development, subject to engineering validation of the proposed 512 MB retirement cap. |
| P3 | Owner samples and Ableton Simpler renders may be supplied when convenient. No upload or publication of private sample material. |
| P4 | Accept M2.2 revision 2 within its documented measurement restrictions. Accept M2.6 R-1 as a bounded reference-only library. Leave noise-colour declarations and associated production gates withheld. |
| P5a | Approve E-T2 execution only after D-1 remediation and the revised preregistration have been independently verified. |
| P5b | Approve preparation of Windows i9 scaling tests. Execution requires explicit local-computing authorisation when the machine is idle. |
| P5c | Defer the 11.6-hour binding evaluation. |
| P6 | Approve the isolated UADE cloud-workspace build and reference research, subject to dependency provenance and licensing checks. |
| P7 | Defer future measurement requirements and purchases of licensed standards. |
| P8 | Approve the proposed heritage engine classification policy, subject to final mapping verification. |

L1–L5 listening decisions remain outstanding. Do not infer listening preferences or introduce production defaults.

## 2. D-1 — Statistical experiment integrity

The accidentally initiated registered E-T2 random streams must be retired from the formal experiment.

Required:

- Preserve the complete deviation record.
- Do not reuse the exposed registered random roots.
- Generate independent replacement roots using a documented, non-selective procedure.
- Freeze the revised preregistration and configuration.
- Preserve the selected P2 methodology, hypotheses, multiplicity controls and acceptance criteria.
- Ensure mutation tests cannot consume registered or reserved experiment streams.
- Add deterministic regression coverage for this protection.
- Record the superseded and replacement hashes.
- Submit the revised freeze record for independent verification before execution.

Do not alter the statistical design in response to the accidental run.

## 3. M2.2 and M2.6 formal closure

### M2.2

Record the owner's bounded acceptance of revision 2.

Retain:

- The minimum validated upper-frequency restriction of 2.5 kHz.
- Strict expected failure F-M2.2-C1.
- Existing evidence integrity requirements.
- Rejection of unsupported ungated results.

Prepare the immutable baseline record and proposed release tag. Do not merge unrelated development changes into the accepted baseline.

### M2.6

Record acceptance of R-1 as a bounded reference-only library.

Retain all documented limitations, unsupported populations and existing failed experiments.

The provisional ν ≥ 50 floor and coverage tolerances must not become production acceptance gates.

Do not declare device-class noise colours without supporting evidence.

Review CQ-25–CQ-34 against these restrictions and submit any unresolved statistical questions individually.

## 4. M2.3 implementation decisions

Approve the following implementation principles:

- S7: ambiguous multi-condition claims must not enter unconditional aggregates. Preserve their individual records and make their exclusion explicit.
- S8: an empty aggregate must be reported as containing no qualifying measurements, never as a pass or zero failure rate.
- S9: preserve M2.1's existing vocabulary and compatibility. Apply revised claim terminology only within its declared contract and version.

Revision 1 remains the default.

All 198 existing laboratory verdicts must remain unchanged.

## 5. M2.5 exit-code contract and computing

Approve the following distinctions:

- INCOMPLETE: exit code 4.
- ABORTED: exit code 3.

Preserve all other established exit-code meanings.

Verify that:

- Incomplete runs cannot generate valid acceptance records.
- Interrupted evaluations cannot be interpreted as successful.
- All consumers recognise the revised contract.
- Existing completed records remain readable.

Prepare the Windows i9 scaling package for 1, 2, 4 and 8 workers.

Add Windows-specific environment checks, cancellation handling, memory limits, process cleanup and explicit Music Production Mode safeguards.

Provide exact manual execution instructions.

Do not install software, enable runners or start computing on the owner's machines.

## 6. Twisted Tracker — Automatic slicing

The current experimental `refineSliceOnsets` implementation is rejected for production promotion.

Evidence:

- 249 incorrect preceding-event associations from 1,143 points.
- Only six late points corrected.
- Potential backward displacement of up to 20 ms.

Required direction:

- Preserve the current production slicing algorithm.
- Preserve saved and manually positioned slice points.
- Leave CHOPPAGE unchanged.
- Retain the existing experiment as historical evidence.
- Investigate B2 only as a bounded, test-only alternative.
- Require convincing evidence that false associations are materially reduced before proposing further integration.
- Do not expose an unreliable refinement control in the normal product interface.

Avoid repeating completed slicing research without a specific new hypothesis.

## 7. PR-AUD-001 — Sample ownership architecture

Prefer the proposed end-of-block quiescence and deferred-retirement architecture, subject to proving its concurrency guarantees.

Compare it against per-slot hazard pointers before final implementation selection.

Required:

- Existing voices and tails retain their original sample data.
- New notes use the replacement data.
- Parameter-only edits do not unnecessarily terminate playback.
- No memory allocation, destruction or blocking operations inside the render path.
- No expensive deallocation while holding the render SpinLock.
- Bounded deferred-retirement memory.
- Predictable behaviour when the memory cap is reached.
- No use-after-free, ABA hazards or invalid ownership transitions.
- Safe song replacement, undo, instrument replacement and shutdown.

Evaluate the proposed 512 MB cap rather than treating it as an unconditional allocation allowance.

Prepare staged implementation and regression requirements for the product development session.

DSP-Lab must retain read-only access to the product repository. Send the implementation specification through the approved product handover.

## 8. Test Build 3 readiness

Complete the outstanding requirements from the previous engineering directions and product handover.

Include:

- Experimental 32-slot release engine.
- Diagnostic counters.
- Synchronised diagnostic setters.
- Safe browser buffer reclamation.
- Native performance measurement preparation.
- STOP effects-tail investigation.
- PF-007 code-42 validation across every loading and saving path.
- All 152 heritage reference render checks.

Do not rebuild Test Build 2.

Do not truncate intentional reverb or delay tails.

Do not promote experimental DSP changes into production defaults.

Native 192 kHz and small-buffer performance remain unverified. Do not claim universal real-time performance until supported by measurements.

## 9. OctaMED research

Proceed with the approved isolated UADE cloud build.

Requirements:

- Pin source revisions and dependencies.
- Record licence and redistribution conditions.
- Verify the actual OctaMED playback path.
- Distinguish Standard and HQ playback modes.
- Generate reproducible reference renders.
- Compare against the existing source-derived models.
- Investigate halving rounding and split-track slides.
- Preserve PAL and NTSC as distinct research configurations.
- Preserve the two proposed volume-handling models.

No product integration or hardware-equivalence claim until reference validation is complete.

Any future OctaMED model must be separately selectable and must not modify the existing Amiga or 8CH GRIT engines.

## 10. Heritage engine profiles — C16

Approve the following engineering classification in principle:

| Engine | Profile |
|---|---|
| A500 | P2 heritage |
| A1200 | P2 heritage |
| A4000 | P2 heritage |
| 8CH GRIT | P2 heritage |
| Akai S950 | P3 heritage sampler |
| Akai S1000 | P3 heritage sampler |
| CLEAN | P4 creative/clean |
| Future OctaMED | Separate P2 heritage baseline |

Verify the complete mapping against the actual engine settings.

The 152 existing reference renders remain immutable.

Intentional vintage hardware behaviour must not be automatically corrected to modern transparent DSP standards.

## 11. Cross-platform numerical tolerance

The M24-ET2-06 change is conditionally supported because it reportedly applies the existing LIM-21 tolerance.

Verify the actual test diff confirms:

- Floating-point comparison uses the documented 10⁻⁸ relative tolerance.
- Counts remain exact.
- Verdicts remain exact.
- No measurement or acceptance threshold changed.
- The original failed CI evidence is retained.

Do not introduce a general tolerance relaxation to obtain passing tests.

## 12. Standing engineering rules

Approve retaining the three new standing rules in CLAUDE.md:

1. Experiment and mutation tests must stop before consuming registered or reserved random streams.
2. Cross-platform recomputation uses the established numerical tolerance while preserving exact counts and verdicts.
3. Read the latest product checkpoint before conducting product-side studies, avoiding duplicate research.

These rules supplement rather than replace the existing engineering governance requirements.

## 13. GitHub Actions and computing expenditure

Continue the established cost-control policy.

- Batch justified CI runs.
- Use targeted regression tests.
- Retain mandatory cross-platform validation.
- Avoid duplicate push and pull-request workflows.
- Reuse evidence only when source and configuration hashes match.
- Consider platform-specific diagnostic workflows for isolated failures, without replacing mandatory binding validation.
- Record estimated gross costs separately from actual billed expenditure.

Respect the owner's monthly GitHub spending limit.

Maintain Music Production Mode protection.

No unauthorised local computing.

## 14. Parallel development

Proceed with all non-blocked workstreams.

Do not pause DSP-Lab while awaiting listening decisions, native measurements or local computing permission.

Prioritise:

1. M2.2 and M2.6 formal closure.
2. E-T2 deviation remediation.
3. Test Build 3 engineering support.
4. PR-AUD-001 sample ownership design.
5. OctaMED reference generation.
6. M2.5 scaling readiness.
7. M2.7–M2.10 research and integration specifications.

## 15. Next checkpoint

Provide Round 16 Checkpoint 3 containing:

- Completed engineering directions.
- Updated owner decision register.
- M2.2 and M2.6 acceptance records.
- Revised E-T2 freeze record.
- C16 mapping verification.
- PR-AUD-001 architecture comparison.
- UADE reference progress.
- Test Build 3 outstanding requirements.
- Regression and laboratory validation results.
- Cross-platform evidence where justified.
- GitHub Actions consumption.
- Remaining risks and genuine blockers.

Do not repeat completed work merely to produce another report.

Maintain a strict distinction between engineering recommendations, verified acceptance, owner authorisation and production release approval.

Proceed with authorised development.