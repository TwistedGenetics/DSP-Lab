# M2 backlog: requirements recorded during M1 acceptance

M2 ("Advanced DSP Analysis") was authorised on 2026-11-30 in independently reviewed stages (`docs/M2_IMPLEMENTATION_PLAN.md`). M2.1 (transfer functions and impulse responses) is implemented and awaiting review; M2.2 onwards has not started. This file records requirements that the M1 reviews assigned to M2, so they are not lost. It is a requirements list, not a design and not an approval.

## M2-REQ-001: independent impulse-response and residual-echo analyzer

Status: item 1 (impulse-response estimation, validated against pure delay, single and multiple echoes, all-pass, FIR and IIR fixtures) and item 5 (group delay versus frequency) are implemented in M2.1 (LAB-TF-004, -008, -013 … -017). Items 2, 3, 4 and 6 (detection with noise-model thresholds, leakage, ringing classification, false-positive rates) are M2.2.

Origin: M1 acceptance response, item 2 ("weak-echo limitation accepted"). Related: LIM-01, LIM-02.

M1's latency estimator (`latency.xcorr-phase-slope`) reports one bulk delay. It rejects responses that are clearly ambiguous or dispersive, but it is **not** a comprehensive echo detector. Echoes weaker than about -30 dB pass undetected. M2 shall provide a separate analyzer that:

1. **Estimates the impulse response** of the device path by deconvolution (for example from an exponential sweep or MLS stimulus), reporting its length, energy decay and noise floor. It must be validated against analytic responses: pure delay, single and multiple echoes, first-order all-pass, FIR and IIR filters with known coefficients.
2. **Detects and quantifies residual echoes and secondary paths:** every component above a stated detection threshold relative to the main path, with delay and level, separated from the main lobe and from window or oversampling ringing. The detection threshold shall come from a stated noise and uncertainty model, not a fixed ratio.
3. **Detects delayed leakage** (for example dry/wet misalignment or a latency-compensation error in a parallel path) as a distinct secondary arrival.
4. **Characterises oversampling and filter ringing** (pre- and post-ringing energy of linear- and minimum-phase resampling or anti-alias filters) so that ringing is not misreported as an echo and the reverse.
5. **Reports group delay versus frequency** for dispersive paths, as an alternative to the M1 `LATENCY_MODEL_INVALID` rejection.
6. Uses **independent reference fixtures and negative fixtures**, including the M1 weak-echo case (g = 0.02, -34 dB, delay 37 samples), which M2 must detect. Mutation tests shall disable each detector.
7. Records its thresholds as **measurement-validity settings** in a new configuration version, never by silently changing configuration 1.0.0.

Acceptance of M2-REQ-001 requires the analyzer to detect the M1 undetected-echo fixtures at stated levels, with false-positive rates measured on echo-free responses.

## Other items deferred to M2 by M1 reviews

| ID | Item | Origin |
|---|---|---|
| M2-REQ-002 | Per-measurement uncertainty (THD, THD+N, band power, frequency, latency), replacing `not_estimated` | LIM-08 |
| M2-REQ-003 | Identification of aliased harmonics in THD | LIM-06 |
| M2-REQ-004 | Validity thresholds derived from an uncertainty budget instead of engineering choices | LIM-09 |
| M2-REQ-005 | Noise-separated full-band THD estimate for low f0 (replacing the `not_valid` label where possible) | LIM-05 |
| M2-REQ-006 | Stereo and inter-channel metrics; recovery behaviour for DSP-022 | LIM-12 |
| M2-REQ-007 | Pitch scope beyond the harmonic comb (inharmonic or polyphonic), if the owner wants it | LIM-04 |
