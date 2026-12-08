# M2.3 Stage D: oscillator reference models: design

Checkpoint 19 §3 authorises a controlled Stage D, "oscillator reference models". This design is committed **before**
the implementation. (The checkpoint-18 note `M2_3_STAGE_D_PREPARATION.md` used "Stage D" for nonlinear and quantiser
aliasing; under checkpoint 19 that work is prepared as **Stage E**; see amendment 1.)

Stage D adds no new estimator. It supplies **declared device models** for oscillators, built only from the
independent reference library, plus oscillator fixture devices, and validates them through the unchanged Stage A
(folding), Stage B (line measurement, C19) and Stage C (identification and LIM-101 gate, C20). Configuration 8.0.0
stays a candidate. No statistics are claimed; they belong to the pre-registered study (plan R15 step 11).

## 1. Modules

| Module | Content | Imports |
|---|---|---|
| `runner/oscillator_models.py` (revision 1) | declared models: exact components with cosine-phase amplitudes (C3), each with a truncation record | `reference/series.py`, `reference/kernels.py`, `analysis/folding.py` (never an estimator) |
| `signals/oscillators.py` (additions) | fixture **devices** in the time domain, exact rational phase: naive square, pulse, triangle; hard-synced saw; PM and FM oscillators; wavetable oscillator (nearest and linear read) | NumPy only |
| `runner/cases_m2_3_stage_d.py` | LAB-OSC lab cases under 8.0.0 | analysis, reference, models |

A model is never derived from the device code, and a device is never generated from the reference series. That
independence is the point of the validation: time-domain device against frequency-domain model.

## 2. Models

Every model returns `DeclaredModel(components, family, parameters, truncation, exactness)`.

| Model | Reference | Truncation record |
|---|---|---|
| `series_model(waveform, f0, fs, orders)` for saw, square, triangle, pulse(duty) | closed-form Fourier series (`saw_series`, `square_series`, `triangle_series`, `pulse_series`) | `waveform_tail_bound` beyond the last order |
| `band_limited_model(...)` | the same series restricted to k·f0 < fs/2 (`band_limited_orders`) | none: the device is the finite sum |
| `sync_model(ratio, f0, fs, orders)` | hard sync of a saw as a piecewise-linear waveform (`hard_sync`, `step_ramp_series`) | `step_ramp_tail_bound` |
| `pm_model`, `fm_model` | Jacobi–Anger sidebands with own Bessel J_n (`pm_sidebands`, `fm_sidebands`), reflected below 0 Hz with conjugation by the reference | omitted-sideband amplitude bound |
| `wavetable_model(table, L, kernel, f0, fs, images)` | harmonic j = k + m·L of the read-out carries c_k·K(j/L) (conjugated c_|k| for k < 0), K the continuous kernel spectrum: hold `e^{−jπν} sinc ν`, linear `sinc² ν` (`kernels.py`) | image orders beyond `images` bounded by the kernel decay |
| `sampled_model(period_samples, P, q, fs)` for **coherent** naive oscillators (f0 = P/q·fs) | exact lines of the q-periodic sampled waveform by the direct-sum DFT of exactly evaluated samples (`PiecewiseLinear.sample`, C14); binding reference for jump and kink waveforms (round-4 decision CQ-R4-2) | exact |

PWM is the pulse model at a set of duties. Each origin label names its mechanism (`harmonic k`, `sideband n`,
`image (k, m)`), so later stages can classify by mechanism.

## 3. Characterisation (uses Stage C unchanged)

- **Non-coherent fundamentals** (finite models: band-limited, PM/FM within the omitted bound, wavetable):
  `aliasing_entry.identify` with the declared model. Folded sidebands and images are identified only as far as
  Stage C allows: single-contribution lines model-consistent; collisions and edges never attributed.
- **Coherent naive oscillators** (infinitely many harmonics on every line): `aliasing.spectral_error` against the
  band-limited intended signal, compared with the reference alias error from `sampled_model` minus the intended
  series. No line is attributed.
- **Frequency-dependent aliasing:** the alias-to-intended ratio as a function of f0 over declared coherent
  fundamentals, each compared with its exact reference value.
- **Harmonic collisions:** `folding.harmonic_collisions` (Stage A) against the reference rule.
- **Reference convergence:** the folded partial sums of the series converge to the exact sampled lines; the model
  records its truncation bound and the lab case checks the measured device against it.

Wavetable images below fs/2 are **not aliasing** (they are interpolation images; plan capability E). Stage D reports
them under their origin label and makes no aliasing claim for them. The role taxonomy for images belongs to Stage E.

## 4. Acceptance in this stage (analytic)

- **D-1** Each device equals its model: for every waveform family, the device's exact lines (direct DFT of the
  device over a coherent record) equal the model's folded coherent sums within 1e-9 relative plus the truncation
  bound.
- **D-2** Band-limited oscillators (saw, square, triangle, pulse at three duties): every line model-consistent, zero
  identified alias power, no alias role in the plan.
- **D-3** PM and FM at β = 1 and 5 with folded and reflected sidebands: single-contribution folded sidebands are
  model-consistent; collisions are `collision_unresolved`.
- **D-4** Wavetable (L = 64; hold and linear): image lines match the kernel model; the linear read's strongest image
  is lower than the hold read's by the factor the kernel spectra predict.
- **D-5** Coherent naive saw, square, pulse, triangle and synced saw: measured alias error power equals the exact
  reference within 1e-9 relative; the alias-to-intended ratio over three fundamentals equals the reference.
- **D-6** Collision identification equals the reference rule for every fixture fundamental.
- **D-7** Convergence: folded partial sums approach the exact sampled lines within the stated bound as the order
  grows (three orders).
- **D-8** Mutation exposure, each by a named test: (1) pulse duty ignored; (2) triangle sign alternation dropped;
  (3) FM integration constant dropped; (4) reflection below 0 Hz without conjugation; (5) wavetable image index
  without the kernel factor; (6) hold kernel without its half-sample phase; (7) sync ratio ignored; (8) jump
  convention `right` declared as `half_jump`.
- **D-9** Separation: `oscillator_models.py` imports no estimator (`analysis.lines`, `analysis.aliasing`) and no
  device (`signals`); devices import no reference.

## Amendment 1 (2026-12-08, during implementation; no statistics exist for Stage D)

1. **Mutation 2.** The triangle used here, 2|2φ − 1| − 1, has coefficients 8/(πk)² for odd k, all positive: there is
   no sign alternation to drop. Mutation 2 is replaced by a wrong decay order (1/k instead of 1/k²).
2. **D-7 rate.** The folded partial sums converge as 1/M in the number M of complete fold pairs for jump-class and
   kink-class waveforms alike (my first test expected 1/M² for the triangle; the expectation was wrong, the
   implementation was not changed). LAB-OSC-007 uses the derived bound 2/(πq(M − ½)) for the saw.
3. **D-3 model.** The declared PM model in LAB-OSC-003 keeps the sidebands with |c| > 10⁻²; weaker ones are below the
   fixture's detection limit. The case makes no non-detection claim.
4. **Naming.** "Stage E" preparation (nonlinear and quantiser aliasing, and the image role for resampling artefacts)
   is `docs/M2_3_STAGE_D_PREPARATION.md` from checkpoint 18, kept under its original file name.

