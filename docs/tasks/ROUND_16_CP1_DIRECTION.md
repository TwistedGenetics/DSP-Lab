# DSP-Lab — Round 16 Checkpoint 1: Independent Engineering Direction

**Reviewed:** 10 December 2026  
**Reviewed repository head:** `b4f7a9dac322691e8fa1f0f50d21c6956d6b0fa3`  
**Evidence baseline:** `f2d5fea`  
**Independent engineering authority:** ChatGPT

The Round 16 Checkpoint 1 evidence package has been reviewed. The reported 3,161 passing regression tests and 198/198 laboratory validation results are acknowledged.

Proceed with the following conditional engineering directions. These do not constitute production release approval or replace outstanding owner authorisations.

## 1. Engineering decisions C1–C16

| Reference | Direction |
|---|---|
| C1 | Conditionally accept the Round 15 candidate for Test Build 3, experimental and test-only. |
| C2 | Accept `skipUnsounded` within the experimental candidate. Retain `stopAtOnset` as study-only. Close pre-roll research unless new evidence justifies continuation. |
| C3 | Retain quarter-cap protection as the study default. Keep alternative rules experimental and thresholds provisional. |
| C4 | Adopt the browser ownership and retirement requirements. Validate against actual product code. |
| C5 | Defer alternative processing strategies until native performance measurements justify them. |
| C6 | Conditionally accept the reconciled PF-007 engineering specification. File-format changes remain subject to owner approval. |
| C7 | Accept OctaMED source-level findings within their documented scope. Do not claim hardware equivalence. |
| C8 | Proceed with CS-1–CS-8 on the opt-in measurement revision. Preserve revision 1 as the default. |
| C9 | Select P2 for E-T2 to support defensible per-family statements. Complete preregistration and freeze the methodology before requesting execution authorisation. |
| C10 | Proceed with exit code 4 for incomplete or crashed evaluations, including regression and compatibility tests. |
| C11 | Recommend M2.6 R-1 as a bounded reference-only library. Keep statistical limitations explicit. |
| C12 | Retain proposed conventions for future implementation. Do not modify production contracts yet. |
| C13 | Recommend M2.2 revision 2 as a bounded engineering baseline, subject to final integrity verification and owner acceptance. |
| C14 | Prefer original sample-buffer ownership for long fades. Existing short anti-click behaviour is acceptable for experimental Test Build 3, subject to documented limitations. |
| C15 | Preserve the existing safety limiter. Document the interaction and investigate further only if listening or native testing identifies a material problem. |
| C16 | Continue developing engine-specific acceptance profiles. Submit the complete mapping and heritage preservation evidence for independent approval. |

## 2. Twisted Tracker — Test Build 3

Prioritise experimental engine readiness without interrupting the product development session.

Required validation:

- Preserve all 152 existing heritage reference renders when experimental features are disabled.
- Confirm the 32-slot implementation's native CPU and memory requirements.
- Validate 44.1, 48, 96 and 192 kHz where supported.
- Record median, p95, p99 and maximum processing times.
- Record missed audio deadlines and buffer underruns.
- Confirm bounded memory consumption.
- Confirm no allocation, deallocation or blocking operations inside the render path.
- Add the lock-free atomic assertion for `tailStats`.
- Ensure diagnostic setters use appropriate synchronisation.
- Complete active-tail performance testing.
- Complete slice-onset false-association testing.
- Complete short-percussion guard comparisons.
- Complete browser ownership, retirement and saturation testing.

Do not rebuild Test Build 2.

Do not promote experimental Test Build 3 functionality into production defaults without independent engineering and owner approval.

## 3. Instrument ownership and real-time safety

Investigate the existing sample-buffer replacement architecture under PR-AUD-001.

The preferred long-term solution is safe ownership of the original sample data until every referencing voice and tail has completed.

Requirements:

- Existing tails must never unintentionally read replacement sample data.
- Parameter-only edits must not unnecessarily terminate tails.
- No sample-buffer destruction on the audio thread.
- Avoid memory deallocation while holding the render SpinLock.
- Bound deferred retirement memory.
- Verify concurrent instrument replacement and playback.
- Include stress testing, sanitizer testing and deterministic regression cases.

Do not introduce reference-counting operations that could destroy buffers on the audio thread.

Prepare the engineering design before requesting product implementation authorisation.

## 4. M2.2–M2.6 milestone closure

### M2.2
Reverify all integrity requirements I-1–I-10.

Preserve:

- The 2.5 kHz minimum validated upper-frequency restriction.
- The strict expected failure.
- Existing evidence hashes.
- Rejection of ungated results where required.

Prepare the final owner acceptance entry.

### M2.3
Implement CS-1–CS-8 on the opt-in revision.

Confirm that all 198 existing laboratory verdicts remain unchanged under revision 1.

### M2.4
Prepare the P2 E-T2 preregistration package.

Include:

- Statistical hypotheses.
- Multiplicity controls.
- Global and per-family error bounds.
- Power calculations.
- Frozen configuration and source hashes.
- Exact execution commands.
- Expected computational consumption.
- Acceptance and rejection criteria.

Do not execute E-T2 until owner permission is granted.

### M2.5
Implement and test exit code 4.

Audit all callers, scripts and workflows that consume evaluation exit codes.

Prepare a portable multicore scaling package for the owner's Windows i9:

- 1, 2, 4 and 8 workers.
- Record-hash identity.
- Wall-clock duration.
- Peak memory consumption.
- CPU utilisation.
- Worker failure and cancellation recovery.

Do not activate local computing, install dependencies on the owner's machines or initiate the 11.6-hour binding evaluation without authorisation.

### M2.6
Prepare final bounded reference-library acceptance.

Do not promote provisional statistical thresholds into production measurement gates.

Preserve all documented failures and unsupported measurement conditions.

## 5. Vintage DSP preservation

Maintain separate acceptance profiles for:

- Amiga A500.
- Amiga A1200.
- Amiga A4000.
- 8CH GRIT.
- Akai.
- CLEAN.
- Future OctaMED authenticity modes.

Intentional quantisation, aliasing, interpolation, saturation and historical hardware inconsistencies must not be classified as defects merely because they differ from modern transparent DSP.

Heritage reference renders must remain immutable.

## 6. OctaMED research

Continue source-level research and prepare the UADE reference-generation plan.

Include dependency provenance, licensing, build isolation, reproducibility and reference validation.

Do not install or build UADE until owner authorisation P6 is granted.

## 7. GitHub Actions and shared computing

Continue operating under the existing TG-Development computing restrictions.

- Use targeted regression tests during implementation.
- Avoid duplicate workflow execution.
- Consolidate justified cross-platform validation.
- Reuse valid evidence only where hashes and configurations match.
- Preserve mandatory acceptance checks.
- Record estimated computational costs.
- Respect Music Production Mode.
- Do not enable local runners or local computing without explicit authorisation.

Cost reduction must never weaken engineering acceptance criteria.

## 8. Parallel development

Continue all non-blocked workstreams in parallel.

Do not suspend DSP-Lab development while awaiting listening decisions or owner authorisations.

Maintain read-only access to product repositories unless a specific modification has been authorised.

## 9. Consolidated owner approval sheet

Prepare one simplified owner decision sheet for P1–P8 and L1–L5.

For each decision, include:

- Plain-English explanation.
- Engineering recommendation.
- Available alternatives.
- Consequences of approval.
- Consequences of deferral.
- Whether development is blocked.

Do not ask the owner to decide matters belonging solely to the independent engineering authority.

## 10. Next checkpoint

At the next substantive checkpoint, provide:

- Completed engineering directions.
- Remaining conditions for C1–C16.
- New code and evidence commit references.
- Regression and laboratory results.
- Native performance evidence where available.
- M2 milestone readiness.
- Updated computational usage.
- Remaining technical risks.
- Consolidated owner approval sheet.

Do not repeat previously completed evidence work without a technical justification.

Record these directions as conditional independent engineering decisions, preserving the distinction between engineering recommendation, verified acceptance and final owner approval.

Proceed with authorised development.