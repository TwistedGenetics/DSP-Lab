DSP-Lab — Round 16 Checkpoint 3: Independent Engineering Review and Continuation

Date: 11 December 2026
Reviewed repository head: 2821d35adeb48a90fd3c90a3876aa9a07569b672
Independent engineering authority: ChatGPT

Round 16 Checkpoint 3 has been reviewed, including the checkpoint report, E-T2 root replacement documentation, original and replacement freeze records, M2.6 statistical questions and C16 mapping verification.

The reported 3,205 passing local regression tests, successful three-platform binding CI and 198/198 laboratory validation results are acknowledged.

Conditional approval to continue development is granted under the following directions.

1. M2.2 and M2.6 acceptance

Preserve the existing OWNER-031 bounded acceptances.

M2.2 revision 2 remains restricted by its documented 2.5 kHz measurement condition, strict expected failure, evidence integrity requirements and rejection of unsupported ungated results.

M2.6 R-1 remains a reference-only library.

Do not reopen these accepted milestones without a newly identified technical defect.

Do not create the proposed M2.2 baseline tag without explicit owner authorisation.

2. E-T2 — D-1 remediation and freeze verification

The documented replacement methodology is supported.

The submitted replacement freeze record is:

c530bc23fd46976e6ce3abfa7e2ec5902a13551de61876d730506cde10cc5de5

Replacement roots:

* Stage 1: 909210084152639390
* Stage 2: 6826032830462266669

The original roots remain permanently retired.

Comparison of the submitted old and new freeze records confirms that the registration and P2 methodology hashes are unchanged and that only the experiment script’s listed source hash differs.

Before final execution authorisation:

* Independently verify the raw freeze-record hash with the declared LF normalisation.
* Verify every frozen source hash against the intended execution tree.
* Verify the deterministic derivation of both replacement roots.
* Confirm that the root labels were committed before computation.
* Confirm that no replacement root has been drawn.
* Verify the three stream-protection layers.
* Confirm that no statistical hypothesis, multiplicity control, sample size, acceptance criterion or analysis procedure changed.

Do not execute E-T2 until independent verification is complete and the owner has explicitly authorised the exact freeze hash.

Do not draw from protected streams during verification.

Preserve D-1 and the original freeze record permanently.

3. M2.6 statistical decisions Q-1–Q-6

Record the following independent engineering directions.

Q-1 — Conservative phase interval

Accept the calibrated arcsin interval as a conservative reference.

Document its observed over-coverage and increased interval width.

Do not treat its nominal 95% level as evidence that actual coverage is exactly 95%.

Any recalibration for a production gate requires a separate reviewed proposal.

Q-2 — Certified bound classification

Support the certified-bound exactness class where:

* The mathematical proof applies to the declared assumptions.
* Numerical error is appropriately bounded.
* The convergence record is retained.
* The implementation does not claim certification outside the proven domain.

Q-3 — Estimated-scale certification

Restrict certification to the stated independent chi-squared scale and isotropic-block model with known degrees of freedom.

Satterthwaite degrees of freedom, residual-based scale and anisotropic blocks remain unsupported populations.

Do not extrapolate the certification to them.

Q-4 — Slope test

Retain the slope test as diagnostic only.

Do not use it to withhold or approve measurements.

Any future withholding use requires preregistered conditional-coverage validation.

Preserve the reported post-hoc under-coverage finding.

Q-5 — Minimum degrees of freedom

Accept ν ≥ 4 as the reference-only validity floor under the stated model.

Keep ν ≥ 50 as a provisional research note, not a derived or binding acceptance threshold.

No production gate is authorised.

Q-6 — Convergence records

Accept the convergence-record classification within the tested grids.

Numerical agreement with SciPy is supporting validation, not an independent mathematical proof or certification.

Make no claims beyond the evaluated domain.

These decisions do not authorise additional statistical experiments or production gate changes.

4. PR-AUD-001 — Architecture selection

Select the end-of-block quiescence snapshot as the preferred architecture for staged implementation.

Do not pursue per-slot hazard pointers in parallel unless new evidence demonstrates that the selected architecture cannot meet its guarantees.

Retain the O-2 correction: retirement begins only after the last message-thread owner has released the relevant sample version.

Preserve undo and redo ownership.

Before product integration, verify every architectural assumption against actual product code.

Required guarantees include:

* No use-after-free.
* No ABA hazards.
* No missed ownership transfers.
* No audio-thread allocation or destruction.
* No blocking reclamation inside the render path.
* Correct stopped-engine behaviour.
* Safe undo, redo, song replacement and shutdown.
* Bounded deferred-retirement memory.
* Deterministic behaviour during concurrent replacement and playback.

Retirement cap

Engineering recommendation: use the fixed 512 MB ceiling for the initial staged implementation, additionally limited to one-eighth of physical memory.

This is a ceiling, not a reservation or preallocation.

The owner must confirm the cap option before any product behaviour change that depends on it.

Evaluate and document behaviour when:

* A single sample exceeds the ceiling.
* Several large instruments are replaced.
* Undo and redo retain old versions.
* Playback is stopped.
* A stretched sample requires additional memory.
* The retirement queue is full.

Do not silently discard notes or free live sample data to enforce the cap.

Implement the selected mechanism through the authorised product handover and stages A2–D. DSP-Lab remains read-only against the product repository.

5. C16 — Final engine-profile mapping direction

Accept the proposed classification, subject to the following explicit rules.

G-1 — Amiga options

The acceptance profile follows the selected engine.

A500, A1200 and A4000 remain P2 when STEPPED or 8-BIT is disabled.

Distinguish authentic hardware configurations from creative variations in the documentation.

Do not automatically correct either configuration.

G-2 — 8CH GRIT

Preserve the two existing GRIT reference renders.

Prepare supplementary reference coverage for:

* A500, A1200 and A4000.
* GRIT enabled and disabled.
* Relevant single-track and paired-track conditions.
* LED filter interaction.
* Multiple pitches and representative signal classes.
* Actual application default settings.

Do not overwrite or regenerate the original immutable references.

New reference coverage must be separately versioned and reviewed.

G-3 — CLEAN references

All 30 existing CLEAN reference renders remain immutable within the original 152-reference collection.

CLEAN remains P4.

Any future approved change to CLEAN requires a separately versioned reference revision and a documented explanation of the intentional difference.

Never overwrite historical reference files merely to make tests pass.

G-4 — LED filter

Treat LED filtering as an intentional option within the selected engine profile.

For CLEAN, LED filtering remains P4 character.

Preserve the existing Akai behaviour in which the LED option does not apply.

General mapping

* Amiga models: P2.
* 8CH GRIT: P2 processing option.
* S950 and S1000: P3.
* CLEAN: P4.
* Safety limiter: P4 processing stage.
* Future OctaMED: separate P2 reference.
* No engine is P1 unless explicitly declared and independently approved.

Close the C16 mapping decision within these restrictions. Production implementation and expanded baseline acceptance remain separately governed.

6. Numerical tolerance — LIM-21

Approve documenting the existing 10⁻⁸ relative cross-platform recomputation convention explicitly in LIM-21.

This is a documentation clarification, not a new general tolerance.

The rule applies only where the existing numerical contract permits it.

Counts, categorical outcomes and verdicts remain exact.

Do not apply this tolerance to bit-identical heritage renders, cryptographic hashes or measurement acceptance thresholds.

Preserve the original failed CI evidence.

7. Test Build 3 support

Review the latest product checkpoint before conducting further product-side studies.

Complete outstanding non-duplicated DSP-Lab work:

* Offline STOP comparison with reverb and delay effects.
* PF-007 code-42 loading and saving path validation.
* Guard comparisons where new evidence is required.
* Browser retirement and reclamation requirements.
* Native performance measurement specification.
* PR-AUD-001 staged implementation handover.

The product must retain intentional reverb and delay tails.

The experimental anti-click and STOP studies remain disabled by default.

Before final Test Build 3 engineering acceptance, obtain:

* All 152 original reference-render checks at the actual build commit.
* Appropriate diagnostic synchronisation.
* Native performance evidence where available.
* Documented sample-rate and buffer-size limitations.

Do not rebuild Test Build 2.

Do not duplicate studies already completed by the product session.

Do not allow production promotion of the rejected slice refinement.

8. M2.7–M2.10 — Progress in parallel

Begin the remaining authorised research and specification work now.

Do not wait for E-T2, UADE, listening decisions or local computing.

For each milestone:

* Review existing requirements and completed research.
* Identify unresolved mathematical and engineering questions.
* Resolve the six outstanding research citations where legally accessible.
* Produce explicit measurement contracts.
* Specify reference signals and expected outcomes.
* Define uncertainty and unsupported measurement conditions.
* Prepare deterministic regression requirements.
* Identify dependencies on earlier accepted baselines.
* Distinguish experimental analysis from production acceptance.

Do not purchase licensed standards without approval.

Do not claim ISO or IEC conformance where the normative requirements have not been verified.

No production contract promotion without independent review.

9. OctaMED / UADE dependency blocker

Record the source-host HTTP 403 as an infrastructure limitation.

Do not repeatedly attempt the same blocked network request.

Prepare a concise dependency acquisition manifest containing:

* UADE 3.05 canonical source location.
* Exact required bencode-tools release.
* Expected archive filenames.
* Available upstream checksums.
* Required licences.
* Build dependencies.
* Any verified official alternative distribution source.

If a legitimate and verifiable source route is available within the approved workspace, use it only after validating provenance.

Otherwise provide the owner with exact download instructions and the two required archives.

Continue source-level research without making hardware-equivalence claims.

No changes to existing Amiga or 8CH GRIT behaviour.

10. Windows i9 scaling and Music Production Protection

Acknowledge the reported fixes for surviving child processes and Ctrl+C cancellation.

Preserve the safeguards.

The Windows CI stand-in harness results validate mechanics only; they do not establish performance on the owner’s i9.

Keep the manual scaling package ready.

Do not start local computing.

Do not install dependencies, enable self-hosted runners or activate development services.

The first authorised i9 execution must include:

* Preflight-only validation.
* Explicit permission confirmation.
* Production Mode cancellation test.
* Process-tree cleanup.
* Memory and CPU resource limits.
* Worker-count comparisons.
* Record-hash identity.

The 11.6-hour binding evaluation remains deferred.

11. Test inventory integrity

Correct the outdated docs/TEST_INVENTORY.md using its established generator.

Investigate why the generator check has been failing since round 13.

Verify that all previously required tests remain represented.

Do not delete or rename existing tests without recording the reason and preserving traceability.

Introduce a lightweight inventory consistency check into an appropriate existing validation workflow after confirming it introduces negligible cost.

Do not create an unnecessary additional full CI workflow.

12. Standing engineering rules

Retain the existing engineering governance and the three newly added standing rules, provided they remain consistent with the approved directions.

Continue separating:

* Deterministic regression tests.
* Numerical cross-platform checks.
* Performance measurements.
* Experimental statistical evidence.
* Production acceptance.

Never weaken tests simply to obtain green CI.

Never consume protected random streams during test execution.

Never repeat completed research without a new technical question.

13. Computing expenditure

Continue targeted regression testing and consolidated CI.

Checkpoint 3 reported approximately $3.02 gross GitHub Actions usage and zero billable milliseconds.

Preserve the distinction between estimated gross cost and verified account billing.

Investigate a lightweight platform-specific diagnostic option for isolated CI failures, without replacing mandatory binding cross-platform validation.

Respect the existing monthly spending limit and all local computing restrictions.

14. Round 16 closure

Proceed with remaining non-blocked Round 16 requirements, including sections 10, 12, 19, 20 and 22–23 of ROUND_16.md.

Do not repeat the completed root replacement, sample-ownership model, slicing investigations, accepted-baseline integrity work or completed tolerance verification.

Record genuine blockers separately from tasks that can continue.

At the next substantive checkpoint provide:

* Completed engineering decisions.
* Final E-T2 verification evidence.
* M2.7–M2.10 progress.
* PR-AUD-001 handover status.
* Test Build 3 support findings.
* Updated test inventory.
* UADE dependency acquisition instructions.
* Regression and laboratory results.
* Cross-platform evidence where justified.
* Computing expenditure.
* Remaining owner decisions.

Prepare Round 16 closure when its non-blocked deliverables are complete, rather than creating unnecessary intermediate checkpoints.

Maintain read-only product-repository access.

Preserve all heritage DSP protections.

No new owner authorisations are inferred from this engineering direction.

Proceed with authorised development.