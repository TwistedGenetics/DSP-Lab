# DSP-Lab — V1.0 Release Completion and Continuous Development

**Date:** 13 December 2026  
**Reviewed branch:** `development/m2-advanced`  
**Reviewed commit:** `7fd01008b5153af10f7780f6728e4cbba2b3783f`  
**Independent engineering authority:** ChatGPT

The latest repository review confirms that DSP-Lab remains at Round 17 Checkpoint 1.

The priority is now completing a stable, usable, versioned laboratory rather than producing further open-ended research checkpoints.

Read the previous V1.0 release direction, existing engineering decisions, STATUS.md, TASK.md and the relevant governance documents before continuing.

Reconcile any uncommitted work or newer local development before starting.

Do not repeat completed work.

## 1. Continuous development instruction

Proceed continuously with all authorised, non-blocked implementation work.

Do not stop after every individual task, milestone, test result or documentation update to request another general continuation instruction.

Routine progress should be recorded in the repository.

Only interrupt development for:

- Genuine owner decisions.
- Significant engineering defects.
- Security or data-integrity risks.
- Unauthorised expenditure.
- Material changes to approved architecture.
- Substantive release-candidate readiness.

If one workstream is blocked, continue other authorised workstreams.

Do not treat outstanding experimental research as a reason to suspend the entire laboratory.

## 2. Fixed V1.0 release scope

Prioritise delivering a stable V1.0 candidate containing:

- M1 core laboratory.
- M2.1 advanced baseline.
- M2.2 bounded measurement baseline.
- M2.3 opt-in measurement claim-scope functionality.
- M2.4 validated statistical functionality.
- M2.5 reliable evaluation and parallel processing functionality.
- M2.6 bounded statistical reference library.
- Shared product validation interface.
- Reproducible cross-platform installation.
- Complete operational documentation.
- Versioned evidence and configuration management.

Keep experimental or incomplete functionality explicitly restricted.

Do not silently classify unfinished milestones as accepted.

Where an outstanding experimental capability is not essential for the stable laboratory, propose deferring it to V1.1 rather than blocking the entire release.

M2.7–M2.10 remain in the extended development programme unless an individual feature is required for V1.0.

The release boundary remains subject to owner approval.

## 3. M2.3 completion

Complete the bounded acceptance package for the opt-in claim-scope implementation.

Required:

- Preserve revision 1 as the default.
- Preserve all 198 existing laboratory verdicts.
- Preserve M23-L1–L6 limitations.
- Preserve MG-1–MG-9 migration requirements.
- Explicitly identify unsupported measurement conditions.
- Ensure empty aggregates cannot produce successful acceptance verdicts.
- Verify compatibility with existing configurations and reports.

Prepare the final independent acceptance entry.

Do not reopen the completed claim-scope investigation without new evidence.

## 4. M2.4 — E-T2 statistical experiment

The corrected freeze hash remains:

`b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d`

The submitted verification evidence reports:

- 27/27 verification checks passed.
- 8/8 dependency closure checks passed.
- 23 frozen files.
- 18 protected-stream tests passed.
- Zero protected-stream guard events.

Preserve the existing freeze, replacement random roots and statistical methodology.

Do not repeat the completed root-replacement research.

Do not modify any frozen execution-relevant file without identifying the consequences for the experiment.

Prepare the concise execution-readiness record required for final independent verification and owner D1.

Do not execute E-T2 before the exact freeze hash is independently verified and explicitly authorised by the owner.

AC-RS-7 remains UNEVALUATED until appropriate binding evidence exists.

Continue all unrelated V1.0 work while this authorisation is outstanding.

## 5. M2.5 — Implement resource protection

Move beyond the existing CPU resource ceiling design into implementation.

Implement and validate the proposed Windows Job Object architecture, subject to the existing conditional engineering direction.

Requirements:

- Configurable hard CPU-rate ceiling.
- Configurable worker-count ceiling.
- Configurable memory ceiling.
- Process-tree containment.
- Kill-on-close.
- Race-free workload attachment.
- Reliable cancellation.
- Reliable child-process cleanup.
- Low-priority scheduling.
- Explicit local-computing permission.
- Persistent Music Production Mode.

Resolve G-1.

Permission to execute local workloads must not remain active across reboot.

Require fresh manual authorisation after a reboot or entry into Music Production Mode.

Fail closed when permission or boot identity cannot be verified.

Implement CRL-T1–T8 and LAB-MPM-015.

Validate resource-control mechanics in authorised environments.

The BENCH-LP and SAFE-n profiles must distinguish resource-constrained measurements from unrestricted scaling measurements.

Preserve the established exit-code contract:

- INCOMPLETE: 4.
- ABORTED: 3.

Do not start the owner's MacBook or Windows i9 workloads.

Do not enable self-hosted runners.

The 11.6-hour evaluation remains deferred.

## 6. Complete the shared product validation interface

Move the candidate `tg.product-validation/0` schema towards a usable, reviewed interface.

Provide:

- Versioned schema.
- Working manifest validator.
- Command-line validation entry point.
- Product identification.
- Source commit identification.
- Engine identity and version.
- Acceptance-profile selection.
- Reference stimuli.
- Expected intentional DSP characteristics.
- Measurement configuration.
- Evidence hashes.
- Regression results.
- Native performance evidence.
- Acceptance status.
- Compatibility and migration policy.

Demonstrate the interface using an isolated reference integration or already authorised product evidence.

Prepare integration instructions for:

- Paula's Revenge.
- Twisted Tracker.
- SONIC-VAULT.
- MUTATOR.
- MUTATOR X.
- CRAFTY.
- Other shared Twisted Genetics DSP engines.

Avoid duplicating DSP-Lab implementation code across product repositories.

Do not modify any product repository without separate authorisation.

Coordinate with TG-Development while preserving BM-OWNER-009 and the suspended Build Manager status.

## 7. V1.0 installation and distribution

Prepare actual usable release-candidate packages or a reproducible versioned installation method.

Support:

- macOS ARM64.
- Windows x64.
- Linux x64.

Use the simplest reliable distribution architecture compatible with the existing laboratory.

Do not introduce an unnecessary GUI or installer framework.

Required deliverables:

- Versioned package or distribution archive.
- Locked dependencies.
- Isolated installation environment.
- Documented supported Python versions.
- Installation commands.
- Configuration setup.
- Command-line entry points.
- Example validation commands.
- Report generation.
- Upgrade instructions.
- Rollback instructions.
- Uninstallation instructions.
- Package checksums.

Validate clean installations in supported, authorised environments.

Do not install software on the owner's computers.

## 8. Operational usability

The final laboratory must be usable without repeatedly requiring Claude to explain how to execute it.

Provide practical documentation covering:

- Installing DSP-Lab.
- Running the complete laboratory.
- Running individual tests.
- Validating an audio engine.
- Validating intentional heritage DSP.
- Running deterministic regression tests.
- Generating measurement reports.
- Interpreting pass, fail, unsupported and incomplete results.
- Exporting validation evidence.
- Integrating a product repository.
- Controlling computing resources.
- Safely stopping workloads.
- Updating the laboratory.

Include working command examples verified against the actual release-candidate implementation.

Do not document proposed commands as though they already work.

## 9. Diagnostic CI workflow

Review the existing diagnostic workflow activation proposal.

Ensure:

- Manual invocation only.
- Explicit platform selection.
- Safely validated test-selection inputs.
- No untrusted shell interpolation.
- Minimal permissions.
- Appropriate timeout.
- No production deployment.
- No automatic acceptance promotion.
- No substitution for mandatory binding validation.

Keep the workflow inactive until the actual activation diff has been independently approved.

Preserve all existing release and ordinary CI functionality.

Do not add redundant workflows.

## 10. M2.7–M2.10 extended development

Continue previously authorised isolated research and deterministic prototypes where appropriate.

Retain the implementation priority:

1. M2.10.
2. M2.9.
3. M2.8.
4. M2.7.

Do not allow these milestones to indefinitely delay V1.0.

Prepare a separate V1.1 implementation roadmap.

Preserve unresolved mathematical questions and unsupported measurement conditions.

Do not claim statistical independence merely from uncorrelated spectral bins.

Do not claim ISO, IEC or AES conformance without the necessary normative evidence.

Do not purchase licensed standards without owner approval.

Do not execute unapproved statistical coverage studies.

## 11. Twisted Tracker and Paula's Revenge support

Continue authorised engineering support without making product-specific research a universal laboratory release dependency.

Maintain the PR-AUD-001 requirements, including:

- Original sample ownership.
- Bounded command queues.
- Safe deferred retirement.
- No audio-thread allocation or destruction.
- Safe undo and redo.
- Safe instrument replacement.
- Safe song replacement.
- Safe stopped-engine behaviour.
- Safe shutdown.

Maintain the recommended retirement ceiling of the lower of 512 MB and one-eighth of physical memory.

Overflow must refuse or defer safely.

Owner D2 and D3 remain outstanding.

Obtain the latest available product checkpoint evidence before initiating additional product-side research.

Do not duplicate completed studies.

Do not rebuild product packages without a genuine technical justification.

DSP-Lab remains read-only against product repositories.

## 12. Heritage DSP protection

All existing heritage protections remain mandatory.

Preserve intentional:

- Amiga playback characteristics.
- Akai sampler characteristics.
- Quantisation.
- Aliasing.
- Saturation.
- Interpolation.
- Reconstruction filtering.
- Historical timing behaviour.
- 8CH GRIT mixing behaviour.

Never automatically correct these characteristics to modern transparent DSP standards.

Preserve all 152 original reference renders byte-for-byte.

Supplementary reference collections must be separately versioned and approved.

The rejected automatic slice refinement remains rejected for production promotion.

Saved and manual slice points and CHOPPAGE remain protected.

## 13. UADE and OctaMED

Retain the existing dependency blocker.

Required sources:

- UADE 3.05.
- bencode-tools v1.0.1.
- libzakalwe v1.0.0.

Preserve the existing acquisition manifest.

Do not repeatedly investigate already exhausted source routes.

Do not bypass network restrictions.

Continue authorised reference research when verified sources become available.

OctaMED research must not block V1.0 unless a specific accepted V1.0 requirement depends upon it.

Do not modify existing Amiga or GRIT behaviour.

## 14. Release acceptance checklist

Create one fixed V1.0 acceptance checklist with measurable conditions.

Include:

- Accepted measurement functionality within documented scope.
- Correct installation.
- Correct command-line operation.
- Correct report generation.
- Configuration integrity.
- Dependency integrity.
- Test inventory consistency.
- Licence inventory.
- Complete deterministic regression testing.
- 198/198 existing laboratory validation cases.
- Strict expected failure preserved.
- Supported cross-platform operation.
- Shared product validation demonstrated.
- No unresolved critical defects.
- Accurate unsupported-condition reporting.
- Computing safeguards.
- Complete release documentation.
- Reproducible release evidence.

For each requirement, record:

- PASS.
- FAIL.
- NOT RUN.
- BLOCKED.
- NOT APPLICABLE, with justification.

A passing partial test suite must not be represented as complete release acceptance.

## 15. Final cross-platform validation

Prepare a consolidated release-candidate validation run covering:

- Linux x64.
- macOS ARM64.
- Windows x64.
- Full regression testing.
- All applicable laboratory validation cases.
- Clean installation smoke tests.
- Command-line smoke tests.
- Shared validation interface checks.
- Configuration and dependency verification.
- Cross-platform comparison.

Obtain owner D6 before execution where required.

Do not repeatedly execute full binding validation during ordinary development.

Use targeted regression testing until the release candidate is genuinely ready.

Retain failed evidence.

Never weaken a test merely to obtain a successful CI result.

## 16. Release roadmap and genuine completion estimates

Produce a concise fixed release roadmap.

For each remaining V1.0 task, identify:

- What is already implemented.
- What remains to be coded.
- Dependencies.
- Estimated engineering effort.
- Expected computing consumption.
- Required owner approvals.
- Objective completion criteria.

Separate the estimates for:

- Release candidate preparation.
- Final validation.
- Owner-dependent activities.
- Final stable release.

Do not provide unsupported completion percentages or invent delivery times.

Identify the actual critical path.

Do not include optional V1.1 research in the V1.0 critical path.

## 17. Owner decisions

Maintain one consolidated owner decision sheet.

Carry forward D1–D8 and L1–L5.

Clearly identify which decisions actually block V1.0 and which affect only later experiments or product functionality.

Do not repeatedly ask for previously recorded approvals.

Do not infer new expenditure, experiment-execution, local-computing or release permissions from this engineering direction.

## 18. Cost and computing controls

Respect the existing monthly GitHub Actions spending limit.

Continue:

- Targeted regression testing.
- Batched implementation.
- Consolidated CI.
- Evidence reuse where valid.
- Avoidance of duplicate workflows.
- Clear recording of estimated gross computing costs.

Keep actual billing separate from estimated costs.

The owner's MacBook remains protected for music production.

No unauthorised local computing.

No automatic workload resumption.

No activation of suspended development infrastructure.

## 19. Immediate execution priorities

Proceed in this order, parallelising independent work where possible:

1. Reconcile the current repository and outstanding implementation work.
2. Complete M2.3 acceptance readiness.
3. Complete E-T2 execution readiness without running it.
4. Implement M2.5 computing safeguards.
5. Complete the shared validation interface.
6. Prepare working cross-platform installation and packaging.
7. Complete operational documentation.
8. Resolve genuine release-blocking defects.
9. Prepare the consolidated final validation.
10. Deliver a V1.0 release candidate for independent review.

Do not stop after merely rewriting these tasks into another plan.

## 20. Next substantive delivery

The next substantive delivery should be a working DSP-Lab V1.0 release candidate, or the maximum completed implementation possible with a precise list of genuine remaining blockers.

Include:

- Exact source commit.
- Proposed release version.
- Downloadable or reproducible distribution method.
- Installation instructions.
- Working command examples.
- Completed implementation summary.
- Release acceptance checklist.
- Regression results.
- Cross-platform evidence available.
- Known limitations.
- Outstanding owner decisions.
- V1.1 deferred roadmap.

Do not publish, tag or promote the final stable release without owner approval.

Maintain independent engineering review requirements.

Proceed continuously with authorised implementation.

The objective is to finish DSP-Lab V1.0 and make it operational as the shared Twisted Genetics engineering validation laboratory.