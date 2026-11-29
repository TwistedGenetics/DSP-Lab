# Acceptance criteria — draft, owner approval required
These are initial engineering proposals, not industry certification standards.
| Metric | Proposed transparent-mode target |
|---|---|
| Gain | ±0.01 dB over defined passband |
| Tuning | ±0.1 cent |
| MIDI | exact intended sample for sample-accurate path |
| Integer processing latency | zero sample discrepancy |
| Transparent bypass | bit exact where contractual |
| Deterministic null | investigate below -120 dBFS RMS with defined reference |
| High-quality SRC | <0.01 dB passband ripple; ≥100 dB stopband rejection, defined bands |
| Clean oscillator | investigate -90 dBc unwanted energy under specified pitch/waveform |
| Invalid samples | zero in valid operating conditions |
| RT allocations / blocking | zero steady-state internal path |
| Deadline misses | zero under defined supported workload |
| Soak | proposed 24 hours without crash |
Critical gates override score: crash, unsafe output, invalid samples, missed mandatory tests, corrupted state, unapproved critical regressions. Missing or erroneous measurements are ERROR, never PASS. Character/vintage modes use separate approved targets; no blanket THD threshold. Performance budgets depend on hardware, workload and buffer size; suggested mean ≤50%, p99 ≤75% of deadline only as initial reference targets. Document uncertainty and platform tolerances; no arbitrary percentage certification. Baseline changes require human approval and rationale.
