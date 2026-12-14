DSP-Lab — Independent Engineering Review and D6 Release Validation Direction

Date: 14 December 2026
Reviewed head: 5b308b80ad4ed130da31be37b967b6ed31dff001
Pre-validation source: 71c9075
Independent engineering authority: ChatGPT

Archive this direction as the missing RC2 and V1.0 pre-validation engineering brief.

OWNER-032 is acknowledged:

* V1 approved.
* D6 approved.
* V2 withheld pending final acceptance.

Do not request V1 or D6 again.

Engineering decisions

A1 — M2.3: Support bounded acceptance of the opt-in implementation based on the submitted evidence. Preserve revision 1 as the default, M23-L1–L6, MG-1–MG-9 and all 198 laboratory verdicts.

A2 — M2.4: Support bounded acceptance of production increments 1–2 within their demonstrated deterministic scope. E-T2, AC-RS-7, unsupported populations and unvalidated thresholds remain excluded.

A3 — M2.5: Support the resource-protection implementation and F-V1-7/F-V1-8 corrections in principle. Final Windows acceptance requires CRL-T1–T6 and T9 to pass on Windows. Preserve the documented Fast Startup, nested-job and POSIX SIGKILL limitations. Do not claim universal process cleanup or activate local computing.

A4 — Product interface: Support tg.product-validation/1 within its documented scope. Preserve F-V1-6 and INT-PVI-08. Missing, failed, unsupported or unverifiable required evidence must never produce an accepted PASS. Product-declared collection counts must not be described as independently verified.

A5 — Version and isolation: Support the dedicated E-T2 checkout and M24-ET2D1-06 scope change, provided the original byte-exact assertions remain enforced against the pinned experimental checkout and negative controls continue to reject unauthorised source changes.

A6 — Cross-platform: Await D6 evidence.

A7 — Installation: Support the existing distribution architecture. Final acceptance requires clean installation and all 23 operational smoke tests on all supported platforms.

A8 — Release workflow: Support the corrected binding-only workflow architecture, including W-1 and W-2. Before starting D6, confirm against the actual workflow that all required failures propagate to the final job result, evidence is retained, and the run uses the exact intended release source.

These are engineering directions and conditional recommendations based on the submitted evidence. Do not misrepresent them as independently executed tests or completed source-level verification.

New findings

F-V1-9: Support the release manifest correction. REL-06 must remain mandatory.

F-V1-10: Support the CRLF negative-control correction. Preserve the failing historical evidence and confirm the corrected test exercises the intended mutation on both LF and CRLF checkouts.

F-V1-5: Defer E-T2 resume implementation to V1.1. Prefer separating immutable registered source from mutable execution outputs, preserving all checkpoint, random-state and authorisation integrity requirements.

E-T2 remains isolated and unexecuted. Its final independent freeze verification is not a V1.0 release blocker.

Proceed to D6

Complete a focused preflight against the actual implementation and workflow, addressing any genuine release-blocking discrepancies in the conditions above.

Do not repeat completed investigations.

Once the pre-validation conditions are satisfied:

1. Fix the exact intended final 1.0.0 source commit.
2. Build the reproducible release bundle from that commit.
3. Start the single OWNER-032-authorised binding validation.
4. Validate Linux x64, macOS ARM64 and Windows x64.
5. Run all required regression, laboratory, installation, resource-protection and cross-platform checks.
6. Preserve all failed and successful evidence.
7. Verify that the intended distribution corresponds to the validated source.
8. Complete the fixed 27-row release checklist.
9. Submit the final evidence for independent engineering acceptance.

Do not trigger both an evidence-marked push and a separate manual workflow for the same binding validation.

If a defect is found, preserve the evidence, correct it and use targeted tests. Obtain further authorisation if additional binding expenditure falls outside OWNER-032.

Computing expenditure

The reported December gross estimate of approximately $42.33 is noted.

No discretionary CI runs.

Only the authorised D6 run and necessary work within existing permissions.

No local MacBook or i9 computing, self-hosted runners, suspended Build Manager activation, E-T2 execution or 11.6-hour evaluation.

Final delivery

Do not stop merely to request another general continuation instruction.

The next substantive submission should be the completed D6 evidence package, containing:

* Final 1.0.0 source commit.
* Linux, macOS and Windows results.
* Windows resource-protection results.
* Installation smoke results.
* All 198 laboratory verdicts.
* Cross-platform comparison.
* Updated acceptance checklist.
* Distribution checksums.
* Outstanding engineering exceptions, if any.
* Final V2 approval request.

Keep V2 withheld until independent final acceptance.

Do not publish or tag the release prematurely.

Proceed with the authorised final validation once the stated preflight conditions are satisfied. No further scope expansion.