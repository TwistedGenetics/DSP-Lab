# Universal testing standards — proposed
Profiles: transparent, musical/character, vintage, hardware. Each specifies applicable tests, bounds, operating conditions and justified exclusions.
| ID | Test | Required evidence |
|---|---|---|
| DSP-001 | Frequency response | Magnitude versus analytic reference |
| DSP-002 | Phase response | Unwrapped phase and reference |
| DSP-003 | Impulse response | Captured samples and timing |
| DSP-004 | Group delay | Derivative of unwrapped phase |
| DSP-005 | THD | Harmonic RMS ratio |
| DSP-006 | THD+N | Residual within stated bandwidth |
| DSP-007 | IMD | Two-tone products and stimulus |
| DSP-008 | Aliasing | Validated reference and spurious components |
| DSP-009 | Noise floor | Bandwidth and level reference |
| DSP-010 | DC offset | Mean per channel |
| DSP-011 | Dynamic range | Defined signal/noise conditions |
| DSP-012 | Pitch | Hz and cents |
| DSP-013 | Stereo correlation | Channel statistics |
| DSP-014 | Mono compatibility | Sum and cancellation |
| DSP-015 | Latency | Impulse and declared latency |
| DSP-016 | Null test | Aligned residual |
| DSP-017 | Envelope timing | Defined crossing levels |
| DSP-018 | Parameter discontinuities | Automation and spectral residual |
| DSP-019 | Sample-rate consistency | Physical timing and response |
| DSP-020 | Block-size consistency | Identical event schedule |
| DSP-021 | Feedback stability | Extreme settings and long tails |
| DSP-022 | Numerical stability | Finite samples and recovery |
| DSP-023 | True peak | Validated oversampled estimator |
| DSP-024 | Loudness | BS.1770 method and fixtures |
| DSP-025 | Real-time performance | Deadline and allocation telemetry |
| DSP-026 | Sample interpolation | Pitch ratio and spectral error |
| DSP-027 | Wavetable scanning | Mipmap and frame transitions |
| DSP-028 | Voice stealing | Retrigger and discontinuity |
| DSP-029 | MIDI timing | Exact event offsets |
| DSP-030 | Soak | Duration and failure logs |
## Matrix
44.1/48/88.2/96/176.4/192 kHz where supported; 1/16/32/64/128/256/480/512/1024 and irregular blocks where supported. Test default, factory presets, extreme and randomized valid parameters; seeded MIDI and automation; silence, impulse, coherent sine, log sweep, multitone, noise, step, bandlimited oscillators, anti-phase stereo. Warmup and tail policy explicit. Unsupported conditions marked SKIP with reason, never pass. Fast smoke subset per commit, extended matrix nightly/on demand.
## Safety
NaN/Inf, denormals and malformed state tested in isolated harness. Hardware voltage limits per device and calibrated interface; never route unbounded test signals to CV hardware. Listening tests level matched, legal samples only.
