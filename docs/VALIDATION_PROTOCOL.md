# Independent validation protocol
1. Freeze product commit, lab commit, environment, dependency lock, preset/state hash, test manifest, random seed and reference revision.
2. Validate analyzer against analytic fixtures and injected defects; compare independent implementation or instrument where appropriate. Calibrate hardware and quantify uncertainty.
3. Capture baseline raw audio and diagnostics with exact stimuli; record all failures and skipped tests. Validate lengths, rates, channel counts, hashes and finite values.
4. Review baseline correctness; do not automatically treat existing output as truth. Owner approves baseline and profile version.
5. Implement one change; rerun identical tests; compare metrics, raw/aligned residuals, CPU and compatibility. For stochastic processing use reproducible seeds or distributions, not forced nulls.
6. Independent reviewer checks source diff, reference math, scripts, logs and artifacts; reproduce selected tests. Distinguish source-only review from actual execution.
7. Release gate: mandatory tests passed, no critical failures, documented exceptions approved by owner, compatibility and listening review where applicable.
## Report schema minimum
test ID, product/lab commits, environment, stimulus, settings, actual and expected metric, unit, tolerance, reference, verdict, raw artifact hash/path, reproduction command, limitations. Record PASS/FAIL/SKIP/ERROR with reason. CI must propagate nonzero exit on mandatory failures/errors.
## Performance
Optimized builds, fixed hardware/power settings and comparable workloads; report percentile and max callback duration, driver underruns, allocation/lock telemetry. Sanitizers separately; fuzz parsers and lifecycle paths. Do not claim offline timing proves real-time safety.
## Governance
No silent baseline updates; reviewer and owner approval with change rationale. Maintain old baseline and result history. No formal certification claim.
