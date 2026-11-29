# Permanent engineering rules
1. Distinguish source observation, hypothesis, measured defect, optional improvement and intentional character.
2. No production changes until baseline measurement and relevant analyzer validation.
3. Preserve presets, project formats, timing and vintage modes; no global fast-math or blanket oversampling changes.
4. Zero unplanned heap allocations, blocking locks, disk or network I/O on steady-state internal audio threads; measure with appropriate instrumentation.
5. Every test has stable ID, units, stimulus, reference, tolerance, provenance and explicit PASS/FAIL/SKIP/ERROR. Missing data never passes.
6. Keep reference code independent; test the analyzers with known defects and known correct signals.
7. No invented listening, benchmark, certification or performance claims. Separate release profiling from sanitizer runs.
8. Use small reviewed commits; preserve attribution and licensing; keep proprietary binaries, samples and credentials out of Git.
9. Owner approves requirements and baseline promotion; independent reviewer checks evidence; Claude implements.
10. Follow the integration contract and report limitations.
