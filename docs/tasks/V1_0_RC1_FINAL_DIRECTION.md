DSP-Lab — V1.0 RC1 Final Engineering Direction and Release Completion

Date: 14 December 2026
Reviewed branch: development/m2-advanced
Reviewed head: 569b620b699ad06f1207515b87f22fc0820c5d33
RC1 source: ab497215aaff07f9146286777d118c27769019d7
Independent engineering authority: ChatGPT

The V1.0 Release Candidate 1 documentation, release checklist and critical-path roadmap have been reviewed.

The following reported results are acknowledged:

* 3,254 passing CI regression tests.
* 198/198 laboratory validation cases.
* 23/23 Linux installation and operational smoke tests.
* Reproducible release bundle.
* Implemented shared product validation interface.
* Implemented Windows computing resource protection.
* Preserved E-T2 experimental freeze.

The project has reached release-candidate completion. Development must now focus on final acceptance, version identity, cross-platform validation and release packaging.

Do not expand V1.0 scope.

1. Final release scope

Support the proposed V1.0 release boundary:

* M1 core laboratory.
* M2.1 advanced baseline.
* M2.2 bounded measurement baseline.
* M2.3 opt-in claim-scope functionality.
* M2.4 validated production statistical functionality.
* M2.5 production evaluation and parallel processing functionality.
* M2.6 bounded reference-only statistical library.
* Shared product validation interface version 1.
* Reproducible installation.
* Computing safeguards.
* Operational documentation.
* Versioned evidence and configuration management.

The following remain outside V1.0:

* E-T2 execution.
* AC-RS-7 acceptance.
* The 11.6-hour binding evaluation.
* M2.7–M2.10 extended measurement capabilities.
* OctaMED reference research.
* Unvalidated POSIX CPU-rate enforcement.
* M2.3 default migration.
* Product-specific experimental functionality.

The proposed release boundary requires owner confirmation under V1.

Do not represent deferred functionality as completed or accepted.

2. F-V1-1 — Resolve release version identity

Select option B: isolate E-T2 in a dedicated immutable experimental checkout.

Do not execute E-T2 merely to unblock the V1.0 package version.

Prepare an independently reproducible experimental checkout pinned to the appropriate frozen source and evidence commit.

Requirements:

* Preserve all 23 frozen source and configuration files.
* Preserve both registered replacement random roots.
* Preserve the experimental methodology.
* Preserve the exact existing freeze hash.
* Preserve D-1 and every superseded freeze record.
* Preserve the locked execution environment.
* Prevent accidental execution from the V1.0 development checkout.
* Verify that the dedicated checkout satisfies all existing freeze-verification requirements.
* Document the exact authorised execution procedure.

The existing freeze hash remains:

b71d6f34b4dd92ee1455790f0e53bbe5385cdb71b4bced2d484e412f2777632d

Do not draw any protected random stream.

If the immutable-checkout solution cannot preserve the registered experiment without changing its execution contract, stop that specific operation and report the technical conflict. Do not silently modify the freeze or generate replacement roots.

Once the isolated experiment is demonstrably protected, prepare the V1.0 release version commit.

Use a consistent release-candidate version, preferably 1.0.0rc2, across:

* Package metadata.
* __version__.
* Command-line version output.
* Distribution filenames.
* Release manifest.
* Installation documentation.
* Evidence records.

Verify that the version-only change does not invalidate the accepted M2.2 baseline or other immutable measurement contracts.

Do not weaken baseline-enforcement tests to accommodate version changes.

3. R1 — M2.3 bounded acceptance

Review the final M2.3 acceptance entry against the implemented code and submitted regression evidence.

The opt-in implementation is supported in principle within its declared scope.

Confirm:

* F-V1-2 is corrected.
* Empty below-frequency aggregates cannot produce successful verdicts.
* Non-numeric values are rejected appropriately.
* Unsupported conditions M23-UC-1–4 are correctly reported.
* Revision 1 remains the default.
* All 198 existing laboratory verdicts remain unchanged.
* M23-L1–L6 remain enforced.
* MG-1–MG-9 remain mandatory before default migration.

Prepare the bounded acceptance record for independent sign-off.

Do not switch the default measurement revision.

4. R2 — M2.4 production acceptance

Prepare acceptance of the implemented production statistical increments 1–2 within their demonstrated scope.

Explicitly exclude:

* E-T2 experimental results.
* AC-RS-7 validation.
* Unsupported statistical populations.
* Unvalidated production thresholds.

AC-RS-7 remains UNEVALUATED.

Do not reopen accepted statistical reference work without a newly identified defect.

Do not execute E-T2 without independent verification and owner D1 naming the exact freeze hash.

5. R3 — M2.5 resource protection

Review the actual Windows Job Object implementation against the previously approved engineering design.

Verify:

* Enforceable CPU-rate limits.
* Configurable worker limits.
* Memory limits.
* Process-tree containment.
* Kill-on-close.
* Race-free workload attachment.
* No uncontrolled process breakaway.
* Reliable cancellation.
* Reliable cleanup.
* Low-priority scheduling.
* Correct resource accounting.
* Persistent Music Production Mode.
* Explicit permission to resume.
* Boot-bound computing authorisation.
* Fail-closed behaviour when permission cannot be verified.

Pay particular attention to:

* Windows Fast Startup.
* Nested Job Object restrictions.
* Child-process creation races.
* Cancellation during workload startup.
* Unexpected termination of the controlling process.
* Permission persistence after reboot.
* Differences between capped and unrestricted benchmarking.

Preserve the BENCH-LP and SAFE-n resource profiles.

The Windows-specific CRL-T1–T6 tests must pass before Windows resource enforcement is accepted.

Do not substitute Linux tests or stand-in design evidence for Windows execution evidence.

Do not activate local computing on the owner’s machines.

The 11.6-hour evaluation remains deferred.

6. R4 — Shared product validation interface

Review tg.product-validation/1 as the proposed stable V1.0 interface.

Retain the separate dsp-lab-product command.

Do not modify the protected M2.2 CLI enforcement file merely to consolidate command names.

Verify:

* Schema validation.
* Migration from the candidate schema.
* Evidence hash recomputation.
* Missing evidence handling.
* Invalid manifest rejection.
* Correct engine-profile selection.
* Correct unsupported-condition reporting.
* Reference integration PASS.
* Negative-control FAIL.
* Deterministic manifest handling.
* Compatibility across supported operating systems.

Ensure that an externally supplied PASS label cannot override failed or missing underlying evidence.

Prepare the interface acceptance entry.

Actual product adoption remains independent of the V1.0 laboratory release.

Do not modify product repositories.

7. Release installation and packaging

Retain the existing lightweight distribution architecture.

Prepare the corrected release-candidate bundle containing:

* Versioned Python wheel.
* Reproducible source archive.
* Platform dependency locks.
* Linux and macOS installation script.
* Windows PowerShell installation script.
* Release manifest.
* SHA256SUMS.
* Operational documentation.

Verify that installation:

* Uses an isolated environment.
* Validates package checksums.
* Enforces dependency hashes.
* Refuses an existing installation prefix where required.
* Does not overwrite unrelated files.
* Does not install unnecessary background services.
* Does not activate development workloads automatically.
* Supports documented uninstall and rollback procedures.

Ensure that release archives contain no credentials, private user samples, development caches, virtual environments, unrelated sensitive material or unnecessary temporary files.

Preserve the internal-use-only distribution restriction.

Do not publish the package publicly.

8. Binding-only release-smoke workflow

Review the actual m1-core workflow change introducing release installation smoke tests.

Confirm:

* Smoke tests run only under the intended binding validation conditions.
* Ordinary routine CI is not unnecessarily expanded.
* All inputs are safely handled.
* Workflow permissions are minimal.
* Installation takes place in an isolated runner environment.
* Failure produces a failing workflow result.
* Smoke-test evidence is retained.
* Platform-specific failures are reported accurately.

Prepare the final workflow review entry before D6 execution.

Do not activate additional workflows unnecessarily.

The optional diagnostic workflow is not a V1.0 release blocker.

If it is required to investigate an isolated platform failure, review its corrected activation diff separately.

9. Final consolidated validation — D6

Prepare one consolidated binding validation run against the final corrected release-candidate source.

Execution requires owner D6.

The matrix must cover:

* Linux x64.
* macOS ARM64.
* Windows x64.

Required checks:

* Full regression suite.
* All 198 existing laboratory validation cases.
* Strict F-M2.2-C1 expected failure preserved.
* Configuration integrity.
* Dependency lock verification.
* Licence inventory.
* Test inventory consistency.
* Cross-platform numerical comparison.
* Clean installation.
* All 23 documented operational smoke tests.
* Correct package version identity.
* Report generation.
* Shared product validation interface.
* Computing safeguards.
* Windows-specific CPU resource enforcement.

Record every platform result independently.

Do not claim that a skipped or unexecuted platform-specific test has passed.

If an isolated platform failure occurs:

1. Preserve the failed evidence.
2. Identify the technical cause.
3. Reproduce it where possible.
4. Implement a targeted correction.
5. Add or preserve the relevant regression.
6. Run the necessary focused validation.
7. Repeat binding validation where required by the corrected release source.

Never relax an acceptance criterion merely to obtain a green workflow.

10. Final release acceptance checklist

Retain the existing fixed 27-row release acceptance checklist.

Do not add or remove requirements to manipulate completion status.

Update each requirement only when supported by evidence.

Permitted statuses:

* PASS.
* FAIL.
* NOT RUN.
* BLOCKED.
* N/A with explicit justification.

Every included release requirement must pass before final release approval.

Record separate engineering acceptance entries for:

* M2.3.
* M2.4.
* M2.5.
* Shared product validation interface.
* Release version identity.
* Cross-platform operation.
* Installation and distribution.

Preserve the bounded acceptance of M2.2 and M2.6 under OWNER-031.

Do not reopen them without a genuine technical defect.

11. Final release documentation

Complete any necessary corrections to:

* Installation guide.
* Operations guide.
* Product integration guide.
* Computing safeguards.
* Measurement capability catalogue.
* Known limitations.
* Release notes.
* Evidence index.
* Dependency and licence inventory.

Every documented command must correspond to the actual final release implementation.

Clearly distinguish supported functionality, unsupported conditions and experimental features.

Do not imply that the laboratory validates every possible DSP behaviour.

12. V1.1 and continuing research

Retain the separate V1.1 roadmap.

Development priority after V1.0:

1. M2.10.
2. M2.9.
3. M2.8.
4. M2.7.
5. Extended statistical calibration.
6. Extended performance evaluation.
7. Wider product adoption.
8. OctaMED and UADE reference work.

Do not introduce these capabilities into the current V1.0 release candidate.

Do not allow optional research to delay final release acceptance.

Existing product-specific engineering support may continue independently.

13. Heritage DSP protection

All established heritage DSP protections remain mandatory.

Preserve:

* Amiga A500, A1200 and A4000 characteristics.
* Akai S950 and S1000 characteristics.
* 8CH GRIT behaviour.
* Intentional aliasing.
* Quantisation.
* Saturation.
* Interpolation.
* Historical timing and filtering behaviour.

Preserve all 152 original reference renders.

Do not overwrite existing reference material.

The rejected automatic slice refinement remains rejected.

Saved and manually positioned slice points and CHOPPAGE remain protected.

14. Computing and expenditure restrictions

Preserve all established computing restrictions.

* No local computing on the owner’s machines.
* No self-hosted runner activation.
* No activation of the suspended TG-Development Build Manager.
* No unauthorised dependency installation.
* No automatic workload resumption.
* No unapproved expensive experiments.
* No repeated full CI runs without justification.

Maintain Music Production Mode protection.

The estimated gross cost of the final binding validation is approximately $0.60–$1.00, subject to actual execution duration.

Record estimated costs separately from actual billing.

Owner D6 remains required.

15. Remaining owner decisions

Consolidate the release-critical decisions into one short approval request.

Required for V1.0

* V1: approve the fixed release boundary.
* D6: approve the consolidated cross-platform validation.
* V2: approve the final release, version and tag after successful acceptance.

Not required for V1.0 under the proposed isolated E-T2 checkout

* D1: E-T2 execution.
* D2: sample retirement ceiling.
* D3: sample retirement overflow behaviour.
* D4: UADE dependency acquisition.
* D5: Windows i9 local execution.
* D7: separate M2.2 baseline tag.
* D8: supplementary GRIT reference generation.
* L1–L5: listening decisions.

Do not allow non-release-blocking decisions to delay V1.0.

Do not infer owner approval from this engineering direction.

16. Immediate execution priorities

Proceed with all authorised non-blocked work in this order:

1. Resolve F-V1-1 through the dedicated E-T2 checkout.
2. Prepare the consistent release version identity.
3. Complete the remaining bounded engineering acceptance evidence.
4. Review the Windows resource-protection implementation.
5. Complete the product validation interface review.
6. Review the binding-only smoke workflow.
7. Rebuild the release-candidate distribution.
8. Prepare the consolidated validation for owner D6.
9. Complete the final acceptance checklist after authorised validation.
10. Prepare the final stable release package.

Do not stop after each routine task to request permission to continue.

Continue independently wherever an outstanding decision does not prevent the work.

Do not produce another general development roadmap.

17. Next substantive delivery

The next substantive delivery must be the corrected V1.0 release candidate, with the maximum completed validation permitted by existing authorisations.

Provide:

* Exact release-candidate source commit.
* Consistent package version.
* Reproducible distribution commands.
* Bundle checksums.
* Installation instructions.
* Final engineering acceptance entries.
* Updated 27-row checklist.
* E-T2 isolation verification.
* Cross-platform evidence where authorised.
* Outstanding release blockers.
* Concise owner approval request.

Do not publish, tag or promote the final stable release without explicit owner V2 approval.

Maintain the distinction between submitted implementation evidence, independent engineering verification, owner authorisation and release acceptance.

Proceed continuously with authorised work.

The objective is now final delivery of DSP-Lab V1.0, not further scope expansion.