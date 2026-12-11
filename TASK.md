# DSP-Lab — Round 16 Closure and Round 17 Engineering Direction

**Date:** 11 December 2026  
**Reviewed commit:** `7ce338bc7d28c6aec5eeebe5bc67a5cdd225adcb`  
**Independent engineering authority:** ChatGPT

Round 16 Checkpoint 4 has been reviewed.

The reported 3,211 passing regression tests, completed non-blocked deliverables and preservation of the 152 original heritage reference renders are acknowledged.

Conditional approval is granted to prepare Round 16 closure and establish the Round 17 development programme under the following directions.

## 1. Round 16 closure

Prepare the consolidated Round 16 closure report.

Do not repeat completed investigations simply to generate additional evidence.

Separate all work into:

- Completed and accepted.
- Completed with restrictions.
- Engineering conditions outstanding.
- Awaiting owner authorisation.
- Awaiting product implementation.
- Awaiting external dependencies.
- Deferred to Round 17.

Carry genuine blockers into Round 17 with their existing identifiers and restrictions.

Round 16 administrative closure must not imply acceptance of unfinished experiments, unverified performance or production functionality.

Check the final result of CI run `48771203772` and retain its evidence.

## 2. F-R16-8 — E-T2 final freeze correction

Select option B.

Extend the experiment freeze manifest to cover the seven imported files identified during verification, including:

- `analysis/validation.py`
- `config.py`
- `errors.py`
- The four identified package initialisation files.

Audit the complete transitive dependency closure to ensure no further execution-relevant source files are missing.

Required:

- Preserve both replacement random roots.
- Preserve all statistical hypotheses.
- Preserve the P2 experimental methodology.
- Preserve multiplicity controls.
- Preserve sample sizes.
- Preserve acceptance and rejection criteria.
- Preserve D-1 and every superseded freeze record.
- Generate a new freeze hash.
- Verify every frozen file against the intended execution tree.
- Complete all existing verification checks and any additional dependency checks.
- Confirm that no protected random stream has been consumed.

Do not execute E-T2.

The new exact freeze hash must be submitted for independent verification and explicit owner authorisation.

## 3. PR-AUD-001 — Sample ownership architecture

Accept the engineering direction represented by F-R16-10, O-4a and R-PA-15–17, subject to implementation verification.

Continue with the selected end-of-block quiescence architecture.

Before Stage D, require the relevant player-driving operations to be routed through a bounded, appropriately synchronised audio-thread command queue.

The implementation must guarantee:

- No use-after-free.
- No ABA hazards.
- No missed ownership transitions.
- No blocking operations in the render path.
- No memory allocation or destruction on the audio thread.
- No expensive memory reclamation while holding the render SpinLock.
- Safe undo and redo.
- Correct song replacement.
- Correct instrument replacement.
- Safe shutdown.
- Correct stopped-engine behaviour.

Verify the actual product implementation against the architecture at every stage.

Do not rely solely on the standalone ownership model.

### Memory ceiling and overflow

The engineering recommendation remains a fixed 512 MB retirement ceiling, additionally limited to one-eighth of physical memory.

This is a maximum permitted retirement budget, not an allocation target.

Preferred overflow behaviour:

- Refuse an operation before unsafe ownership changes occur; or
- Defer the operation until sufficient retirement capacity becomes available.

The product must clearly communicate refusal or deferral to the user.

Never silently truncate existing notes, destroy referenced sample buffers or allow unbounded deferred-retirement growth.

Account for temporary allocations, undo-held sample versions and replacement transactions separately to avoid misleading memory guarantees.

Owner decisions D2 and D3 remain subject to explicit confirmation.

Prepare implementation instructions through the approved Twisted Tracker product handover.

## 4. Twisted Tracker Test Build 3

Accept the offline STOP effects-tail findings within the tested scope.

The reported results are encouraging:

- Reverb and delay tails remain active after STOP.
- Host block-size consistency is bit-identical.
- A1200 and S950 heritage behaviour remains unchanged.
- All 152 original reference renders pass at the Test Build 3 source commit.

Investigate the reported approximately −144 dBFS residual in the 2 ms release only if it is reproducible and technically meaningful.

Do not prioritise inaudible numerical residue over actual audible defects.

### Outstanding product requirements

Obtain the committed native performance output from the product development session.

Validate:

- CPU utilisation.
- Median, p95, p99 and maximum processing time.
- Missed audio deadlines.
- Buffer underruns.
- Memory consumption.
- 32-slot performance.
- Supported sample rates from 44.1 to 192 kHz.
- Small and conventional buffer sizes.
- STOP behaviour with active effects.
- Browser ownership and buffer reclamation.

Do not claim native performance results that remain inaccessible.

Preserve the existing Test Build 3 packages unless a genuine defect requires a replacement.

Do not rebuild Test Build 2.

Do not promote experimental DSP into production defaults.

The rejected automatic slice refinement remains rejected for production.

Saved slice points, manual slicing and CHOPPAGE remain unchanged.

## 5. PF-007 — Fade command compatibility

Retain the approved v40 song format design and one-time v39 backup requirement.

Continue preparing implementation validation for:

- Every loading and saving entry point.
- All three cell loaders.
- Command-code 42 interpretation.
- Namespace versus discriminator handling.
- Legacy E3 and EF commands.
- MOD export warnings.
- Preservation of existing song playback.

Imported legacy commands must retain their approved round-trip behaviour.

Unsupported fade commands must be excluded from MOD exports with an accurate warning and count.

Do not allow an unrecognised command to become an unintended arpeggio.

No production integration before the relevant ownership and format acceptance conditions are satisfied.

## 6. SUP-GRIT-R1 — Supplementary heritage validation

Support the proposed 226-render supplementary reference specification.

This is an engineering approval of the test design, not authorisation to overwrite references or begin an owner-controlled computing activity.

Required coverage:

- A500, A1200 and A4000.
- Single and paired tracks.
- GRIT enabled and disabled.
- LED filter combinations.
- Representative signals and pitches.
- Actual application defaults.

Preserve all 152 original reference renders byte-for-byte.

Store supplementary renders as a separately versioned reference collection.

Document source commit, configuration, generation procedure and hashes.

The measured single-track GRIT gain difference must be characterised, not automatically corrected.

Owner D8 remains the authorisation to generate and adopt the supplementary collection through the product development session.

## 7. F-R16-11 — Enforceable local computing limits

Low process priority and a worker-count restriction alone are insufficient to constitute an enforceable CPU usage limit.

Design a configurable CPU resource ceiling for the Windows i9 computing package.

Evaluate appropriate mechanisms, including Windows Job Objects CPU-rate control and process-tree containment.

Requirements:

- Configurable CPU usage ceiling.
- Configurable worker-count ceiling.
- Configurable memory ceiling.
- Low-priority operation.
- Process-tree containment.
- Reliable cancellation.
- Reliable cleanup of child processes.
- Persistent Music Production Mode.
- Explicit manual permission to resume computing.
- No automatic workload resumption after reboot.

Use a lightweight stand-in workload to validate mechanics in an authorised environment.

Provide a clear distinction between:

- CPU usage relative to total system capacity.
- CPU usage relative to the assigned worker count.
- CPU scheduling priority.

Resource enforcement must not invalidate performance measurement methodology.

For controlled scaling benchmarks, define and record the resource profile under which every comparison runs.

Do not install software or execute computing workloads on the owner's machines.

Do not enable self-hosted runners.

The 11.6-hour binding evaluation remains deferred.

## 8. M2.7–M2.10 — Round 17 development programme

Accept the submitted measurement contracts as the starting point for further engineering development.

Prepare a prioritised implementation roadmap for M2.7, M2.8, M2.9 and M2.10.

For every milestone, identify:

- Exact measurement purpose.
- Product applications.
- Dependencies on earlier baselines.
- Mathematical algorithms.
- Reference calculations.
- Supported measurement conditions.
- Unsupported measurement conditions.
- Numerical uncertainty.
- Deterministic regression requirements.
- Computational requirements.
- Expected development deliverables.
- Independent acceptance conditions.

Resolve the 16 outstanding mathematical and engineering questions.

Prioritise reusable measurements with the greatest benefit across Twisted Genetics products.

Do not commence unreviewed production measurement gates.

Use small deterministic prototype implementations where necessary to resolve engineering questions, isolated from accepted production contracts.

Do not claim ISO, IEC or AES conformance based on catalogue records alone.

Licensed standards purchases require owner approval.

## 9. M2.3–M2.5 completion

### M2.3

Prepare the final acceptance package for the opt-in claim-scope implementation.

Preserve revision 1 as the default.

Verify that all 198 existing laboratory verdicts remain unchanged.

Provide explicit limitations and migration requirements before proposing any default switch.

### M2.4

Complete the corrected E-T2 freeze verification.

Do not execute until the exact replacement freeze hash has been independently verified and authorised by the owner.

Preserve the exploratory status of E-T2 and the unevaluated status of AC-RS-7.

### M2.5

Complete the resource-limiting design and scaling-package readiness.

Keep the existing failure-status contract:

- INCOMPLETE: exit code 4.
- ABORTED: exit code 3.

The real Windows i9 scaling tests remain subject to separate execution permission.

Do not substitute CI stand-in harness measurements for actual i9 scaling evidence.

## 10. OctaMED and UADE

The UADE reference build remains blocked by source acquisition.

The current dependency requirements are:

- UADE 3.05.
- bencode-tools v1.0.1.
- libzakalwe v1.0.0.

Provide exact upstream source links, expected archive names, available checksums and licence information.

Do not repeatedly request blocked hosts.

Do not bypass workspace network restrictions.

If a verified legitimate source route becomes available, use it within the existing approved cloud-build scope.

Continue non-blocked source-level research.

Preserve:

- Existing Amiga models.
- Existing 8CH GRIT behaviour.
- PAL and NTSC research configurations.
- Both proposed volume-handling models.
- Separate future OctaMED engine identity.

No hardware-equivalence claim before emulator or hardware reference validation.

## 11. GitHub Actions diagnostic workflow

Support the proposed targeted platform diagnostic workflow in principle.

Prepare a minimal workflow change for review that permits:

- Manual platform selection.
- Targeted regression selection.
- A single requested platform.
- Clear diagnostic-only status.
- No automatic evidence promotion.
- No replacement of mandatory binding validation.

Protect against arbitrary shell-command execution through workflow inputs.

Pass test selections safely as arguments and apply appropriate input validation.

Do not allow a successful targeted diagnostic run to satisfy a complete cross-platform acceptance requirement.

Preserve existing workflow behaviour for ordinary development and release processes.

Submit the workflow diff before activation.

## 12. Final Round 16 cross-platform validation

Prepare one consolidated binding validation run against the final corrected Round 16 source.

Owner decision D6 must be recorded before execution where required by the existing governance.

The validation should include:

- Linux x64.
- macOS ARM64.
- Windows x64.
- Full regression suites.
- All 198 laboratory validation cases.
- Configuration integrity.
- Dependency lock verification.
- Licence inventory.
- Test inventory consistency.
- Cross-platform comparison.

Preserve the strict expected failure and all documented unsupported cases.

Do not rerun full binding validation for documentation-only changes.

If an isolated test fails, investigate the specific failure rather than weakening tests or automatically repeating expensive workflows.

## 13. M2.2 and M2.6 preservation

M2.2 revision 2 and M2.6 R-1 remain accepted under OWNER-031.

Do not reopen accepted work without a newly identified technical defect.

Preserve their restrictions, historical failures and immutable evidence.

The proposed `m2.2-baseline` tag remains subject to owner decision D7.

Do not promote M2.6 reference functions into production acceptance gates.

## 14. Wider Twisted Genetics integration

Begin the Round 17 shared DSP-Lab integration specification in coordination with TG-Development.

Consider:

- Paula's Revenge.
- Twisted Tracker.
- SONIC-VAULT.
- MUTATOR and MUTATOR X.
- CRAFTY.
- HELIX.
- CHOPPAGE.
- Future shared DSP engines.

Define a reusable product validation contract covering:

- Product identity.
- Source and shared-engine versions.
- Engine-specific acceptance profiles.
- Reference stimuli.
- Expected intentional DSP characteristics.
- Regression requirements.
- Measurement uncertainty.
- Native performance requirements.
- Evidence manifests.
- Independent engineering acceptance.
- Release traceability.

Avoid duplicating laboratory implementations across product repositories.

Maintain independent product release schedules.

Shared DSP-Lab validation must not require every product to adopt identical DSP characteristics.

Keep all existing product repositories read-only from the DSP-Lab session unless separately authorised.

## 15. Heritage DSP protection

All existing heritage protections remain mandatory.

Do not automatically correct intentional:

- Aliasing.
- Quantisation.
- Saturation.
- Interpolation.
- Reconstruction filtering.
- Historical timing limitations.
- Amiga mixing behaviour.
- Akai sampler inconsistencies.

Reference transparency is not a universal product requirement.

Any intentional DSP change requires an explicit product specification, separate reference revision and documented engineering acceptance.

## 16. Owner decision consolidation

Maintain one current owner approval sheet.

Carry forward:

- D1: exact E-T2 freeze authorisation.
- D2: sample-retirement memory ceiling.
- D3: overflow behaviour.
- D4: UADE source acquisition.
- D5: Windows i9 execution permission.
- D6: final binding validation.
- D7: M2.2 baseline tag.
- D8: supplementary GRIT reference generation.
- L1–L5: listening decisions.

Do not infer new owner approvals from this engineering direction.

Do not repeatedly ask the owner about decisions already recorded.

Separate genuine blockers from matters that can continue independently.

## 17. Computing expenditure

Continue strict cost control.

- Prefer targeted regression.
- Consolidate binding validation.
- Avoid duplicate workflows.
- Preserve evidence reuse rules.
- Keep diagnostic runs distinct from binding runs.
- Record gross estimated costs.
- Do not claim actual billing without supporting account evidence.
- Respect the established monthly GitHub spending limit.

Maintain Music Production Mode protection.

No unauthorised local computing.

## 18. Round 17 priorities

Prepare the Round 17 development plan in this order:

1. Correct and independently verify the E-T2 freeze.
2. Complete Round 16 closure evidence.
3. Resolve the remaining M2.3–M2.5 acceptance conditions.
4. Develop the M2.7–M2.10 implementation roadmap and reviewed prototypes.
5. Support Twisted Tracker Test Build 3.
6. Support staged PR-AUD-001 implementation.
7. Prepare supplementary heritage validation.
8. Resolve the UADE dependency blocker.
9. Establish shared DSP-Lab integration standards across Twisted Genetics.
10. Improve computing efficiency and enforceable resource protection.

Run independent, non-blocked workstreams in parallel.

Do not wait for every owner decision before continuing authorised engineering work.

## 19. Next substantive checkpoint

Submit the Round 16 closure report and Round 17 initial engineering package containing:

- Corrected E-T2 freeze record.
- Final verification results.
- Round 16 deliverable register.
- Outstanding acceptance conditions.
- M2.7–M2.10 implementation roadmap.
- Initial shared product integration specification.
- PR-AUD-001 engineering handover status.
- Test Build 3 support status.
- CPU resource enforcement proposal.
- Diagnostic workflow proposal.
- UADE acquisition instructions.
- Regression and laboratory evidence.
- Computing expenditure.
- Consolidated owner decisions.

Do not produce unnecessary intermediate reports or repeat completed experiments.

Maintain the distinction between engineering recommendation, verified acceptance, owner authorisation and production release approval.

Proceed with authorised development.