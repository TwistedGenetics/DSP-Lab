DSP-Lab — D6 Failure Review and Final D6b Validation

Reviewed head: 33f6a8997fc0eb716f06dcf6191d6e7538b9c6b0

The D6 results and proposed corrections have been reviewed.

Engineering direction

* F-V1-11: Support the Linux MemAvailable correction and SCL-08 regression.
* F-V1-12: Support the platform-independent relative-path correction.
* F-V1-13: Support line-ending normalisation without weakening exact package-version validation.
* F-V1-14: Conditionally support the CRL-T3 and CRL-T3b test separation.

For F-V1-14, retain the original containment requirement. Every workload descendant must remain inside the intended Job Object.

The new test must verify membership of the specific controlling Job Object, not merely membership of any Job Object.

A successfully escaped descendant is a release-blocking defect.

Verify nested-job behaviour, descendant membership, cancellation, cleanup and kill-on-close. Reap all helper processes.

Do not treat an inconclusive or skipped containment test as PASS.

Support LIM-129 within its documented scope. Verify uncompressed payload correspondence, accounting only for explicitly permitted platform differences.

For W-3, retain all mandatory configuration-equivalence and M2.1 baseline checks. Where safe, ensure independent checks still execute after an unrelated failure, without hiding the original failure or reporting false success.

Preserve all original failed D6 evidence.

The submitted corrections are conditionally supported; native Windows evidence remains mandatory.

Owner approval — D6b

I authorise one additional consolidated binding validation run on GitHub-hosted Linux, macOS and Windows runners.

I accept the estimated gross cost of approximately $2.00, subject to the existing monthly spending limit.

Complete the engineering preflight before dispatch.

Validate the exact corrected final 1.0.0 source and distribution.

Do not trigger duplicate workflows.

No discretionary CI runs, local computing, E-T2 execution or additional research.

Final completion

Proceed continuously with authorised work.

Do not add new V1.0 functionality.

Following D6b, provide:

* Complete three-platform results.
* Windows Job Object containment evidence.
* All mandatory regression results.
* All 198 laboratory cases.
* All 23 installation checks per platform.
* Cross-platform numerical comparison.
* Final distribution checksums.
* Completed release acceptance checklist.
* Outstanding defects, if any.
* Final V2 approval request when eligible.

Do not publish or tag the stable release before independent engineering acceptance and owner V2 approval.

Proceed.
