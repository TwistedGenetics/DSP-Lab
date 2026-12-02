# M2.3 Stage D (nonlinear and quantiser aliasing): research preparation

Checkpoint 18 §2: "Prepare Stage D research concurrently." Stage D is R15 step 4 of the M2.3 plan, capability C:
folded harmonics of a nonlinearity, and the residual left by oversampling or ADAA. This note gathers what the earlier
stages and the workstreams already provide. It adds no code and authorises nothing; implementation follows the same
controlled pattern as Stage C (design committed first, analytic acceptance, a pre-registered study later).

## What Stage C already provides

- **Folding.** `analysis/aliasing.identify` accepts any declared model of exact components. For a static nonlinearity
  driven by a coherent or rational tone, the model is the set of harmonics k·f0 with their complex amplitudes. They
  fold and collide exactly as for the oscillators.
- **Status classes.** Collisions, edges, black-box anomalies, the sweep attribution and the LIM-101 line-claim gate
  apply unchanged.
- **Reference-based spectral error.** `aliasing.spectral_error` covers coherent fundamentals, where every line is a
  collision. Typical cases are a quantiser driven by a coherent tone, or a hard clip at f0 = p/q·fs.

## Independent references available (C13, owners as listed)

| Need | Reference | State |
|---|---|---|
| Harmonics of polynomial waveshapers | `reference/nonlinear.py` Chebyshev expansions (M2.5) | exact |
| Hard-clip harmonics | `reference/nonlinear.py` closed form (M2.5) | exact series. Under P13 the alias bound makes every clip line `reference_limited` (M2.5 round 4, R2-2(n)) |
| Quantiser staircase | `reference/nonlinear.py` (M2.5) | exact series; same remark (alias bound up to 1.1e-2 for 8 bits) |
| Smooth saturation (tanh and similar) | periodic quadrature with a convergence record (M2.5) | converged with record |
| ADAA1 | `reference/nonlinear.py` `adaa1_*` (M2.5 round 3) | exact |
| Binding reference for kink and jump fixtures | direct-sum sampled DFT of the exactly sampled waveform (`reference/folding.dft_line`) | adopted in round 4 (CQ-R4-2) |
| Truncation of sweeps | C21 midpoint end time (adopted in round 4) | adopted, subject to review |
| Line statistics in coloured or low-SNR conditions | `reference/estimators.py` round 4 (M2.6) | exact or converged |

## Planned fixtures (from plan §10)

- **Characteristic:**
  - hard clip, soft clip (tanh, cubic) at 3 drives;
  - oversampled nonlinear stages at 2×, 4× and 8× with known decimation filters (the folded series times the filter
    stopband);
  - first-order ADAA;
  - quantisers at 8, 12 and 16 bits.
- **Defects:**
  - a missing decimation filter;
  - an ADAA with the wrong delay compensation;
  - a quantiser with a non-uniform step.
- **Negative controls:**
  - a linear device;
  - a nonlinearity whose harmonics all stay below fs/2 (polynomial order K with K·f0 < fs/2);
  - noise only.

## Questions to settle before implementation

1. **Model source.** The declared model of a nonlinear device comes from the reference series in lab cases. For an
   unknown device, from a fitted static curve (M2.5 `static_curve`, specified in round 4). The analyser never fits
   the model it then tests.
2. **`reference_limited` lines.** Clip and quantiser lines are reference-limited under P13 against their closed form.
   Stage D uses the direct-sum sampled DFT as the binding reference (CQ-R4-2), and keeps the closed form as a
   cross-check.
3. **Oversampling residual.** The expected residual is the unfolded series times the decimation filter response at
   each fold (plan §6.3). M2.4's kernel references provide the filter.
4. **Statistics.** False attribution, consistency-test size and A₉₀ calibration are pre-registered together with
   Stage C's study (R15 step 11).
