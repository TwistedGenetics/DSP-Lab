# Shared mathematical contracts (M2.3–M2.6 and later)

**Status:** C1–C13 proposed 2026-12-01; consolidated with decisions on P1–P13 and new contracts C14–C18 under review document 16 (same day). This document comes from the owner directive "Accelerated Parallel Research and Development Programme", §5 (`docs/governance/reviews/2026-12-01_15_OWNER_ACCELERATED_PARALLEL_PROGRAMME.txt`).

**Purpose.** One set of conventions for every measurement milestone, so that parallel workstreams cannot develop incompatible mathematics.

**Precedence.** Where a convention is already implemented (M1–M2.2), this document **records** it and does not change it. New milestones must use these contracts or propose a change here first. A change to a shared contract or a shared primitive needs coordinated review: it takes a single commit touching this file, with the integration authority's approval, and is never made inside a workstream branch.

Each entry carries a status label:
- **[implemented]**: matches existing code, with the location named;
- **[contract]**: binding for new work;
- **[open]**: to be settled before the first production use.

## C1. Discrete Fourier transform and normalisation

- **[implemented]** X[k] = Σₙ x[n] w[n] e^{−j2πkn/N}, computed as `numpy.fft.rfft` of x·w (`analysis/spectrum.py`).
  - One-sided bins k = 0…⌊N/2⌋.
  - ω_k = 2πk/N rad/sample; f_k = k·fs/N Hz.
- **[implemented]** The inverse is `irfft` with length N stated explicitly. On an even grid, the Nyquist bin of a shifted or delayed component is real: K[N/2]·cos(πd) (M2.2 kernel convention, `analysis/secondary.py`).
- **[contract]** Every function that returns spectra states N, the window, and whether values are raw DFT, amplitude or power. FFT lengths are never inferred from array sizes across module boundaries; they are passed explicitly.
- **[contract]** Independent references compute DFT-equivalent quantities by direct summation or closed form (`reference/analytic.py::direct_dft`, `dft_of_cosine`), never by calling the production FFT path.

## C2. Frequency representation

- **[implemented]** Hz as float64 for reporting; bins as integers on the analysis grid.
- **[contract]** Frequency *plans*, folds and collision predictions use exact rational arithmetic (`fractions.Fraction` of fs). They are converted to float only for reporting.
  - Folding: f_a = |f − m·fs| with m = round(f/fs). The signed residual r = f − m·fs gives the fold direction (M2.3 §2.2).
- **[contract, P5]** A plan component is a rational frequency together with its origin label, for example harmonic k, intermodulation product m₁f₁ + m₂f₂, or sideband fc + n·fm. The frequency is the one the device realises, such as the frequency of a phase-accumulator increment, not the nominal frequency. The fold applies to any such frequency.
- **[contract]** Normalised frequency ν = f/fs ∈ [0, ½] in mathematics. Every report field carries an explicit unit (`_hz`, `_bins`, `_rad_per_sample`).

## C3. Complex amplitude and phase

- **[implemented, M1]** The harmonic fit uses the **sine-phase** convention A·sin(kθ + φ) (`analysis/frequency.py`, `phases_rad`).
- **[contract, M2.3 onward]** A line is the complex amplitude c in x(t) = Re{c·e^{j2πft}} = |c|·cos(2πft + arg c): **cosine phase**, peak amplitude |c|.
  - Conversion to the M1 convention: φ_sin = arg c + π/2.
  - Reports state which convention a field uses (`phase_convention: "cosine"`).
- **[contract]** Reference phase is time zero of the analysed frame, the first sample after any declared settling. Phases are reported only where meaningful: coherent frequencies, or a stated alignment model. Otherwise the field is `null`, not 0.
- **[contract]** Coherent collisions add complex amplitudes. Conjugation applies for components folded with negative residual: the folded component carries c* (M2.3 §3.1).

## C4. Amplitude, level and logarithmic units

- **[implemented]** dBFS amplitude = 20·log₁₀(A/1.0); dBFS power = 10·log₁₀(P/1.0). A full-scale sine is −3.0103 dB RMS under this convention, unlike AES17 (`analysis/levels.py`).
- **[contract]**
  - "Level" means peak amplitude unless the field name says `_rms` or `_power`.
  - Ratios are in dB with an explicit reference: `_db_re_main`, `_dbc` (re carrier or fundamental), `_dbfs`.
  - log of 0 is reported as `-inf` with a validity status, never clipped silently.
- **[contract]** One-sided peak amplitude from a windowed DFT is 2|X[k]|/Σw, except at DC and Nyquist, where it is |X[k]|/Σw (`spectrum.py`).

## C5. Window functions

- **[implemented]** Periodic (DFT-even) cosine-sum windows w[n] = Σⱼ (−1)ʲ aⱼ cos(2πjn/N), with the argument reduced exactly in integer arithmetic.
  - Coherent gain CG = Σw/N; ENBW = fs·Σw²/(Σw)².
  - Rectangular, Hann, Blackman-Harris 4-term (`spectrum.py`; independent sums in `reference/analytic.py`).
- **[contract]** A new window enters the shared table with its coefficients, main-lobe width, highest sidelobe, ENBW and scalloping loss, each verified by an independent closed form or direct sum. Analyses must declare the window used for every reported value.

## C6. Noise estimation

- **[implemented]** Noise comes from a noise-only reference capture where available (M2.1 masks; M2.2 σ(t) from the reference through the reconstruction filter, `secondary.noise_profile`).
- **[implemented]** Otherwise a robust scale is used: MAD of a quiet region, at least `_MIN_NOISE_SAMPLES` samples (M2.2), with its region recorded.
- **[contract]** A noise estimate reports:
  - its source (reference, quiet region, model);
  - its stationarity assumption;
  - its degrees of freedom, or the number of samples used.

  Thresholds derived from it carry the same provenance. Coloured noise is handled per bin or per time sample, never by one global σ unless whiteness is tested.

## C7. Spectral power

- **[implemented]** PSD = |X[k]|²/(fs·Σw²), with interior bins doubled (one-sided). Band power is Σ PSD·Δf with the fractional band-edge rule (LAB-M1-006).
- **[contract]** "Power" of a line is |c|²/2 for a real sinusoid of peak |c|. Total identifiable power sums identified lines only. Unidentified content is reported separately and never added in (M2.3 R5).

## C8. Measurement uncertainty

- **[implemented]** Per-measurement statistics are confidence intervals or standard errors where derived: Cramér–Rao standardisation (M2.2 `crb_delay`); Clopper–Pearson intervals for rates.
  - LIM-08: there is no full uncertainty budget until M2.10.
- **[contract]** Every interval states:
  - the model it assumes;
  - its confidence level;
  - whether it is exact (CP), asymptotic or bootstrap.

  An interval is never reported without its model. `uncertainty.status` takes one of `not_estimated`, `statistical_only` or `budget` (the last from M2.10 only).

## C9. Validity and trust classification

- **[implemented]** Exceptions carry stable literal codes (`dsp_lab/errors.py`) with documented precedence (M2.1 V-1). Results carry per-bin reason codes (M2.1) and trust flags with reasons (M2.2).
- **[implemented]** The orchestration-layer gate withholds claims (absence, presence, estimates, cause), and a withheld claim yields ERROR (`runner/measurement_gate.py`).
- **[contract]** Three layers are kept separate:
  1. **measurement:** values, uncertainty, validity statuses;
  2. **interpretation:** classification levels, e.g. M2.3 §7;
  3. **evaluation:** profile verdict and finding class, under the Heritage DSP Protection Policy.

  A layer never changes the output of an earlier layer. New milestones add codes and statuses to the shared registry here, not privately.

## C10. Reference convergence

- **[contract]** A numerical reference has a convergence record:
  - parameter doubled (oversampling L, quadrature points, series order K);
  - successive differences;
  - tail bound where analytic;
  - the declared accuracy ε_ref.
- **[contract]** A reference is accepted when it is ≥ 20 dB more accurate than the device under test at every reported quantity, and ≥ 10× more accurate than the measurement tolerance (Proposed values, M2.3 §6.4).
- **[contract, P6]** A convergence record states the **smoothness class** of the integrand or waveform: analytic, C^k, kink or jump. For kinks and jumps, successive differences alone are not accepted. An a-priori tail bound, a closed form or a **certified enclosure** (for example a Taylor–Bernstein bound on a grid) is required. A high oversampling factor is never accepted as accuracy by itself.
- **[contract]** Production DSP is never its own reference (`CLAUDE.md`). `dsp_lab.reference` imports only NumPy and the standard library; this is enforced by an import test.

## C11. Configuration metadata

- **[implemented]** Versioned, immutable configurations (`src/dsp_lab/configs/`), each with a canonical-JSON SHA-256 in `index.json`. Every report records version and hash. A new key means a new major version.
- **[contract]** New milestones propose keys in a candidate version. Existing versions stay byte-identical. Gate and orchestration constants are not measurement configuration (M2.2 closure); moving them into configuration needs a new version and owner approval.

## C12. Units and conversions

- **[contract]**
  - Time is in samples (float64 for fractional delays) and seconds.
  - Angles are in radians internally; degrees appear only in human-readable reports.
  - Cents = 1200·log₂(f/f_ref) (`reference/analytic.cents`).
  - Every report field name carries its unit.

## C13. Shared primitives and ownership (decided under review document 16 §§6–7)

**Two separate implementations.** The *production* primitives live in `dsp_lab.analysis`. The *independent references* live in `dsp_lab.reference`. Each pair must use mathematically distinct derivations, so that one shared defect cannot invalidate both the analyser and its reference.

The rules are enforced by `tests/analytic/test_reference_independence.py`:
- `reference` imports only NumPy and the standard library;
- `analysis` never imports `reference`.

| Module | Content | Owner | Users |
|---|---|---|---|
| `analysis/spectrum.py` (existing) | FFT, windows (C1, C5) | existing (M1) | all |
| `analysis/folding.py` (production) | fold, fold direction, rational component plans, coherent collision summation | M2.3 production (integration authority) | M2.3–M2.6 analysers |
| `runner/oscillator_models.py` (Stage D revision 1) | declared oscillator device models built from `reference/series.py` and `reference/kernels.py` | M2.3 production | M2.3 lab cases |
| `analysis/discontinuity.py` (revision 1) | discontinuity, dropout, retrigger and render-comparison measurements (product testing aid) | integration authority | `scripts/product/audio_check.py` |
| `analysis/lines.py` (production, Stage B revision 1, candidate configuration 8.0.0; C19) | line estimator with covariance | M2.3 production | M2.3–M2.6 analysers |
| `reference/folding.py` | independent folding by zone reflection, and brute-force sampled-DFT line prediction | shared infrastructure (integration authority) | tests of every milestone |
| `reference/phase.py` | phase conventions (C3, C17): wrapping, sine/cosine conversion, relative harmonic phase, alignment | shared infrastructure | all |
| `reference/convergence.py` | convergence records, smoothness classes, certified-bound type (C10) | shared infrastructure | all |
| `reference/kernels.py` | interpolation and fractional-delay kernel spectra: ZOH, linear, Keys cubic, Lagrange, windowed sinc, Thiran, Farrow (C16) | **M2.4 workstream** | M2.3 (wavetable images), M2.4, M2.6 |
| `reference/series.py` | Fourier series of oscillator waveforms, step-plus-ramp, Bessel J_n and Jacobi–Anger, phase-accumulator arithmetic | **M2.6 workstream** | M2.3 (oscillator and FM fixtures), M2.6 |
| `reference/multirate.py` (round 3; `per_line_check` round 4) | prototype recovery index maps, round-trip and linear-phase rules, Nyquist residual, tone output bins and plan collisions, latency unit conversions (C15), exact per-line decision with `reference_limited` | **M2.4 workstream** | M2.4 |
| `reference/estimators.py` (round 3) | WLS design and weights, closed-form Gram matrices, sandwich covariance, residual law, denominator d and Satterthwaite ν, canonical line correlation, Rice and delta-method intervals, CRB and efficiency ratio (C18, C19) | **M2.6 workstream** | M2.3 (SB-3, SB-4), M2.6 |
| `reference/nonlinear.py` | Chebyshev expansions, closed-form clip harmonics, quantiser staircase, periodic quadrature of smooth nonlinearities, two-tone IMD combinatorics | **M2.5 workstream** | M2.3 (nonlinear fixtures), M2.5 |
| `reference/analytic.py`, `reference/transfer.py` (existing) | M1 and M2.1 references | existing | unchanged |
| validity, trust and gate (C9) | `runner/measurement_gate.py` | integration authority | all |
| profiles and finding classes | evaluation layer (Heritage policy) | integration authority | M2.3 onward |

**Ownership rules.**
- A module's owner is the only writer.
- Other workstreams request additions through the integration authority.
- Every reference function carries:
  - its convention (C3, C17);
  - its exactness: *exact*, *certified bound* or *converged with record* (C10);
  - unit tests, boundary tests and a mutation test;
  - where practical, a check against a second, mathematically distinct computation in its tests.

M2.3 plan R2's `reference/aliasing.py` is replaced by `folding.py`, `kernels.py`, `series.py` and `nonlinear.py`.

## C14. Discontinuity sampling convention (adopted, from P7)

A reference waveform sampled exactly at a jump takes the **half-jump value** (the mean of the one-sided limits). Its sampled spectrum then equals the folded Fourier series at O(M⁻²) when the jumps lie on the sampling grid; verified in `scripts/research/m2_6/trivial_waveform_series.py` (V-TW-3). A device's own convention is declared and modelled, never assumed. Declared names: `half_jump` (the reference convention), `right` (the value after the jump) and `left` (the value before it). Fixtures choose frequencies so that no sample falls on a jump unless the convention itself is under test.

## C15. Multirate time coordinates (adopted, from P4 and doc 16 §6)

| Coordinate | Symbol | Unit suffix | Definition |
|---|---|---|---|
| input-rate sample | n_in | `_in_samples` | index at fs_in; time t = n_in / fs_in |
| output-rate sample | n_out | `_out_samples` | index at fs_out; time t = n_out / fs_out |
| internal (high-rate) sample | n_hi | `_high_rate_samples` | index at L·fs_in for an L/M converter |
| seconds | t | `_s` | common physical time |

- **Common time origin:** output sample n_out sits at input time n_out·M/L input samples (t = 0 is input sample 0).
- **Delay:** the latency of a converter is reported in seconds and in the coordinate of the measurement, never as a bare number.
- **Alignment model:** gain g and delay τ (in seconds) such that y(t) ≈ g·x(t − τ), fitted on declared components. *Provisional:* the estimator is defined in M2.4 Stage A.

## C16. Spectral reference kernels and folding (adopted; implementations owned as in C13)

| Reference | Contract |
|---|---|
| Zero-order hold, hold factor Q | continuous: H(f) = sinc(f/f_hold) e^{−jπ f/f_hold}. Discrete hold of a sampled table: the exact discrete form (`reference/kernels.py`). The continuous form errs against it by 20·log₁₀\|x/sin x\|: 2.42 dB at ν = 0.8, 13.55 dB at ν = 2.7, unbounded as ν → Q. (The 10.2 dB figure, ZL-6c, is a device hold against the half-value end-tap model at ν = 0.8; M2.4 round 2.) Normalisation: interpolator responses have unit DC gain; L/M converter taps keep their raw gain L, with the factor 1/L explicit in the image amplitudes (A/L)·H |
| Linear interpolation | triangle kernel, H(ν) = sinc²(ν) on the table grid; images at multiples of the table rate |
| Cubic (Keys, parameter a) | Park–Schowengerdt closed form (verified to 2.6 × 10⁻¹⁴ against quadrature, M2.6 V-WT-2; a = −0.5, −0.75, −1 in M2.4 KS-1) |
| Lagrange (order N) | closed-form coefficients; error slope N+1 (M2.4 FD-1/FD-2) |
| Windowed sinc | taps given; response by direct summation of the taps (exact); band figures by a certified bound (C10) |
| Fractional delay (Thiran, Farrow) | Thiran closed form equals the exact rational solution (M2.4 FD-4x); Farrow in the centred variable (FD-5x) |
| Folding | C2: f_a = \|f − m·fs\|, m = round(f/fs) with ties up; signed residual r gives the direction |
| Coherent summation | C3: a component (A/2)e^{jφ} contributes s if r > 0 and its conjugate if r < 0. At f_a = 0 or fs/2 the line is real and receives A·cos φ. Lines at one f_a add as complex numbers (never as powers) |

## C17. Phase conventions (adopted, from P3 and doc 16 §6)

- **Complex spectral amplitude:** c in x(t) = Re{c·e^{j2πft}} (C3, cosine phase; |c| is the peak amplitude).
- **Sine phase** (M1 harmonic fit): A·sin(2πft + φ_sin) with φ_sin = arg c + π/2. Fields state `phase_convention`.
- **Wrapping:** phases are reported wrapped to (−π, π]. Unwrapped phase appears only in named fields (`_unwrapped_rad`) with its unwrapping rule.
- **Phase reference:** t = 0 is the first sample of the analysed frame after declared settling (C3). Under multirate it is the common origin of C15.
- **Relative harmonic (shape) phase:** ψ_k = arg c_k − k·arg c_1 (cosine phase), wrapped. It is invariant to time shift. For a memoryless device driven by a cosine it is 0 or π. In sine phase the same quantity carries an offset (k−1)π/2. The two are never mixed (field `relative_phase_cos_rad`).
- **FM phase:** the phase of a frequency-modulated component is integrated from the frame origin (t = 0 of C3), so the integration constant is part of the declared fixture (M2.6 round 2, `fm_sidebands`).
- **Alignment:** C15.

## C18. Uncertainty from the actual estimator (adopted, from P8)

- Intervals use the covariance of the estimator actually used: analytic, sandwich or bootstrap, as stated.
- The Cramér–Rao bound is reported as an **efficiency ratio**, var/CRB. It is never substituted for the estimator covariance. For the Hann-weighted M1 frequency fit the ratio is the constant R_Hann = 3π²(2π² − 15)/(4(π² − 6)²) = 2.3427919, independent of SNR, record length, f₀ and harmonic content. A nominal 95 % interval built from the CRB therefore covers 0.7996. The round-1 figures 2.3–2.6 were Monte Carlo scatter around this constant. Derived and Monte-Carlo-confirmed in M2.6 round 2 (`results/research/m2_6/round2_estimator_efficiency.json`); the closed form was re-verified by quadrature at integration.
- Efficiency, confidence interval and measurement accuracy are separate fields.
- The M1 frequency estimator is **not** changed by this contract. A change needs separate engineering justification.

## C19 Line measurement (M2.3 Stage B; checkpoint 17 §4; adopted with the Stage B pre-registration)

`dsp_lab/analysis/lines.py` (production, integration authority) measures lines at **known observed frequencies**, which are exact rationals in [0, fs/2], folded by Stage A. The normative definition is `docs/M2_3_STAGE_B_PREREGISTRATION.md` §1. In summary:

- **Regressors.** Cosine-phase regressors (C3): interior (cos θ, −sin θ) with c = a + jb; DC and Nyquist one real regressor (C16). θ is reduced exactly (P12). Frame origin n = 0.
- **Estimator.** Weighted least squares by Householder QR of diag(√w)X, with weights `rectangular` (w = 1) or `hann` (w_n = sin²(π(n + ½)/N)). Rank and condition number come from the singular values of R; iterative refinement is recorded.
- **Covariance.** The sandwich σ²BBᵀ with B = (XᵀWX)⁻¹XᵀW.
- **Noise.**
  - σ̂² from a noise reference (ν = N_ref − 1);
  - or from the residual with the exact unbiased denominator d = N − 2p + tr(GS) and Satterthwaite ν = d²/(N − 2p + tr((GS)²)), where G = BBᵀ and S = XᵀX. d and ν agree with the independent M2.6 reference (SB-4, LAB-LINE-R02). ν is a two-moment approximation; its accuracy and the dependence between θ̂ and the residual for non-0/1 weights are documented in the round-3 decisions below.
- **Detection.** The unknown-phase statistic θ̂ᵢᵀΣᵢᵢ⁻¹θ̂ᵢ against F(kᵢ, ν), with the union bound over the M lines. It is statistical evidence, not an acceptance verdict.
- **Resolution.** A pair whose largest canonical correlation under the design-only covariance structure exceeds `max_line_correlation` is `not_separately_resolvable`, and its detection is withheld (pre-registration amendment 1: the per-coefficient maximum understates dependence and depends on the frame origin). Identical frequencies must be merged by Stage A before measurement (`BAD_ARGUMENT`).
- **Model check.** With a noise reference, F = σ̂²_res/σ̂²_ref flags `unmodelled_content_suspected`.
- **Separation.** lines.py produces measurements only. It never imports `dsp_lab.runner` or `dsp_lab.reference`, and verdicts belong to lab cases and the evaluation layer.

## C20 Aliasing identification and line-claim validity (M2.3 Stage C; checkpoint 18 §2; adopted with the Stage C design)

The normative definition is `docs/M2_3_STAGE_C_DESIGN.md`, committed before the implementation.

- **Model.** The caller declares the device model as exact components. The analyser never invents one.
  - Folding and coherent sums follow C2 and C16 (Stage A); measurement follows C19 (Stage B).
  - Roles: *intended* (f < fs/2), *alias* (f > fs/2), *edge* (exactly fs/2, or folded onto 0 Hz or fs/2).
- **Statuses.**
  - `model_consistent` / `model_inconsistent`: an F test of θ̂ − θ_pred against Σ, Bonferroni over the predicted lines.
  - `collision_unresolved`: a line with more than one contribution; never attributed.
  - `not_identifiable`: an unresolved or edge line.
  - `below_noise_floor`: **never "absent"**.
  - `black_box_anomaly`: a detected probe line; never called aliasing.
- **Attribution.** `fold_origin_attribution` needs a sweep at two or more fundamentals. In every condition the origin
  must be model-consistent, single-contribution and resolved, with the same zone and direction (Δf_a/Δf0 = k·sign r).
  Probes at the other conditions' frequencies must not detect a static spur.
- **Claims (LIM-101 gate, `runner/line_gate.py`).** A line has three claims: `presence`, `amplitude_interval` and
  `non_detection` (with the worst-phase detection limit A₉₀). The conditions `UNRESOLVED_COMPONENT`,
  `NOISE_MODEL_UNVERIFIED`, `COLOURED_NOISE_AT_LINE`, `RESIDUAL_DOF_INSUFFICIENT`, `SHORT_RECORD`, `DOF_APPROXIMATE`,
  `LOW_SNR` and `UNMODELLED_CONTENT` withhold or qualify them as specified in the design, §6. **A withheld claim
  states nothing about the line, and a withheld measurement is never read as an absent component.**
- **Aggregates.** Alias power, alias-to-signal ratio and the worst alias use only lines whose amplitude claim is
  permitted, and list every excluded line.
- **Coherent naive oscillators.** These use the reference-based spectral error E_j = ĉ_j − c_intended,j (plan §7). It
  attributes no line.
- **Separation.** `analysis/aliasing.py` imports neither `dsp_lab.runner` nor `dsp_lab.reference`, and returns no
  verdict. The gate and the entry point are in `runner/`. The r2-protected `runner/measurement_gate.py` is not
  modified; the line gate is a separate module.

## Round-2 decisions of the integration authority (review document 16; 2026-12-02)

Questions raised by the M2.4, M2.5 and M2.6 round-2 workstreams (plans §R2.x, §2.9, R2.5):

- **Exactness labels (C10).** The labels are *exact*, *certified bound* and *converged with record*. A bare numerical rule without a record (M2.5 Q2, "numerical rule") is a building block, not a reference value: it may be public but must not be cited as an expected value unless it is wrapped with a record.
- **Certified bounds and floating point (M2.4 Q3).** A certified bound states its floating-point model in its record (`bound_kind`), for example "elementary functions within 4 ulp". Interval arithmetic is not required. **[open]** Independent review should confirm that a stated libm-accuracy assumption is acceptable for "certified".
- **Shared records and exceptions.**
  - `reference/convergence.py` provides `ConvergenceRecord` and `ReferenceNotConverged`, which carries the code `REFERENCE_NOT_CONVERGED` without importing `errors` (M2.6 CQ-8, M2.5 Q3).
  - Local record and exception types (`QuadratureRecord`, local `ReferenceNotConverged`, `CertifiedPowerBound`) migrate or map onto these in round 3. Until then they keep their fields and the shared code string (M2.5 Q1, M2.4 Q3).
- **Imports within the reference library (M2.5 Q5).** A reference module may import another reference module (for example `nonlinear.py` → `analytic.py`), with no cycles. NumPy and the standard library remain the only external imports.
- **Per-line comparisons (P13; M2.4 Q4, M2.5 Q6).** The criterion is |Δc| ≤ ε_rel·|c| + ε_abs. ε_abs is declared and justified per test, for example from the reference's rounding near a spectral zero, and is never used to widen a tolerance elsewhere.
- **Folding interface (M2.4 Q6, M2.5 Q4, M2.6 CQ-6).**
  - `analysis/folding.py` and `reference/folding.py` accept any non-negative rational frequency, unbounded above (image sets above fs_out included), with a complex cosine-phase amplitude.
  - Lines at 0 Hz and fs/2 are real (C16).
  - Product sets keep one representative per conjugate pair (f ≥ 0). Labels at 0 Hz are kept. Coincident labels are not merged by the producer; merging is the coherent summation of `lines()`.
  - Adapters from `ImageComponentSet` and two-tone product sets are a Stage B integration step.
- **Placement.**
  - Float accumulator emulation and the Gibbs limit belong to `series.py` (M2.6 CQ-7).
  - The harmonic-fit sandwich and CRB reference (M2.6 CQ-2) and the effective-degrees-of-freedom rule for a residual-based σ̂ (CQ-3) are **[open]**, to be decided with `analysis/lines.py` in Stage B.
  - The bias test including short records (CQ-9) is noted for pre-registration (M2.3 plan R16).
- **Spent seeds (research, round 2).** These are recorded in `docs/PARALLEL_PROGRAMME.md`, integration record round 2, and must not be reused as fresh evidence:
  - M2.6: 1309319215251134699;
  - M2.4: 20261202, 2026120403, and 2026120402 (a reproduction of round 1).

## Round-3 decisions of the integration authority (checkpoint 17; 2026-12-02)

Questions from the M2.4, M2.5 and M2.6 round-3 reports (plans "Round 3 (checkpoint 17)"). They are subject to independent review. Items marked **[owner]** need the owner's approval; **[open]** items are not decided.

**Shared records and imports**
- `kernels.py`, `nonlinear.py` and `estimators.py` may import `reference/convergence.py` (round-2 rule: reference-to-reference imports, no cycle). The one-line whitelist changes in `tests/analytic/test_reference_kernels.py` and `test_reference_nonlinear.py` are accepted (M2.4 Q2, M2.5 CQ-R3-4 context).
- The shared `ReferenceNotConverged` is used by **aliasing** (one class), not subclassing (M2.5 CQ-R3-4).
- **One `ConvergenceRecord` per line** is the intended granularity (CQ-R3-3).
- Exact zeros are recorded with declared accuracy `math.ulp(0.0)`. The record requires a value > 0, and this is the smallest one (CQ-R3-2).
- **[open]** A metadata field for the quadrature rule, η and tolerance in `ConvergenceRecord` (CQ-R3-1). Until it exists, they stay in `quantity`. A later additive revision of `convergence.py` may add it.

**Placement**
- `reference/multirate.py` (M2.4) and `reference/estimators.py` (M2.6) are entered in C13 (M2.4 Q1).
- The ADAA1 references belong in `nonlinear.py` (M2.5 CQ-R3-7).
- `GUARD_RELATIVE_ACCURACY` stays a module constant of `kernels.py`, recorded in every record it affects (M2.4 Q4).

**Exactness and per-line comparisons**
- Thiran's published stability criterion, evaluated in exact rationals, counts as **exact**. The Schur–Cohn recursion stays as a cross-check in tests (M2.4 Q6).
- P13 ε_abs is adopted as ε_abs = line scale × the reference's own a-priori bound (M2.4 Q3). A line whose reference bound exceeds ε_rel·|c| is `reference_limited`: it is reported and never counted as PASS.
- **[open]** A double-double reference for deep stopbands of long kernels (M2.4 Q5). Until a pre-registered criterion needs it, such lines are `reference_limited`.
- `REFERENCE_NOT_CONVERGED` is the code when float64 cannot resolve nearly coincident lines in a reference (M2.6 CQ-14).
- Truly singular designs raise `ValueError`.

**Line measurement (C19)**
- **Covariance.** M2.3 plan §5.3 (σ²(XᵀX)⁻¹ and F(2, N − 2M) for windowed fits) is superseded by C19: sandwich covariance and ν (M2.6 CQ-10).
- **Weight convention.** C19's midpoint weights differ from `analysis/spectrum.py`'s window convention. Each module declares its convention, and references take explicit weight arrays (CQ-11).
- **Resolution.** The canonical ρ with limit 0.9 is the measure (amendment 1; CQ-13).
- **Residual-based σ̂ (CQ-12):**
  - Adopted for the evaluation layer: use a residual-based σ̂ only for a complete model, white noise, a well-conditioned design and N − 2p ≥ 50. Otherwise a noise reference (C6) is required.
  - `lines.py` revision 1 (frozen) is not changed. The rule belongs to lab cases and the gate (C9), and lines.py already records the noise source, d and ν.
  - For non-0/1 weights θ̂ and r are dependent, so t and F(k, ν) are approximate. The exact alternative is projection on [X, WX], which gives χ²_{N−rank} independent of θ̂. **[open]** for a later lines.py revision.
- **Low-SNR constant.** `DELTA_METHOD_MIN_SNR` = 3.0 is a constant of the reference module, not measurement configuration (CQ-16). The production threshold is configuration 8.0.0 `low_snr_ratio` = 3.0, consistent with it.
- **Short-record bias.** CQ-9 (round-2 E-6) is closed: no effect found (z = +0.15 over 20 000 fresh trials; CQ-15).
- **Window choice.** The M2.6 window comparison is recorded as evidence for the open item on the window for non-coherent line estimation (CQ-17). The item stays open; see the recommendation in M2.6 plan round 3.

**Sweeps (M2.5)**
- **[open]** The midpoint end-time convention (ns − ½)/fs for models of sampled truncation (CQ-R3-5). It comes from a post-hoc diagnostic of the failed check V1b, which stays failed. It may be adopted only after a pre-registered re-check.
- **[open]** Sweep stimulus rules as a contract entry (CQ-R3-6), to be decided with the M2.5 production pre-registration.

**Pre-registrations [owner]**
- `docs/M2_4_PREREGISTRATION.md` (AC-RS-1…14) and `docs/M2_5_PREREGISTRATION.md` (A1–A10) are submitted for review. They are not adopted, and nothing is evaluated against them.
- α, n, the detection SNRs and the roots need owner approval (M2.4 Q7).
- The M2.4 detector definition depends on M2.3 Stage B, which is a candidate.

**Seeds (recorded in `docs/PARALLEL_PROGRAMME.md`, round 3)**
- *Spent:*
  - M2.6 round 3: 569177142998195345;
  - M2.3 Stage B study: 1716288729057577909.
- *Reserved, not spent:*
  - the five M2.4 calibration roots in `docs/M2_4_PREREGISTRATION.md`;
  - the twelve M2.5 A1–A10 roots in `docs/M2_5_PREREGISTRATION.md` (M2.4 Q8, M2.5 CQ-R3-8).
- *Deterministic, no root spent:* M2.4 and M2.5 round 3.
- *Fixture seeds:*
  - LAB-LINE-004 and LAB-LINE-005 draw their fixtures from [20261202, 4] and [20261202, 3]. 20261202 is a spent M2.4 round-2 root, used here as a fixed fixture generator, as in the M2.4 Farrow fixture, and **not as statistical evidence**.
  - The SB-3 test uses a label root (3476959494557341653).

## Round-4 decisions of the integration authority (checkpoint 18; 2026-12-02)

Questions from the M2.4, M2.5, M2.6 and M2.7–M2.10 round-4 reports. They are subject to independent review. **[owner]**
items need the owner; **[open]** items are not decided.

**M2.4 (resampling)**
- **ε_abs.** ε_abs = ε_ref + ε_meas. Both are declared, and a line is `reference_limited` by ε_ref alone (Q1). P13's
  wording is read this way.
- **Uncertified intended line.** An intended line that is `reference_limited` makes the lab case **ERROR**, not FAIL:
  the expected value is not certified (Q2).
- **ν is fixed by the design** (Q3). With a noise reference it is N_ref − 1; with the residual, Satterthwaite ν
  depends only on N, the weights and the frequencies. Pd(ν) can therefore be fixed before generation.
  - Round 4 found that round 3's detection bands used the ν → ∞ (Marcum-Q) limit. Revision 2 uses the noncentral
    F(2, ν). Nothing had been evaluated.
- **C13.** `per_line_check` (exact) is added to the `multirate.py` entry (Q6).
- **Production preparation** (Q5): moving the mock converters to `signals/resamplers.py` and the `RESAMPLE_*` codes are
  deferred until production implementation is authorised.

**M2.5 (nonlinear)**
- **CQ-R3-5 / CQ-R4-1 adopted, subject to review.**
  - Models of sampled truncation use the end time (ns − ½)/fs: see C21.
  - The pre-registered precondition holds: V1b-R1 was *established* on 98 new points and the competitor K1 was
    *refuted*, under rules committed before the run (`5e490bb`).
  - The original V1b check **stays FAILED**.
- **Binding reference for kink and jump fixtures (CQ-R4-2).** It is the direct-sum sampled DFT of the exactly sampled
  waveform (`reference/folding.dft_line`), with its rounding bound as ε_ref. The closed form plus alias bound stays as
  a cross-check, and the alias bound counts as a reference bound in the sense of P13.
- **New error codes and statuses in `errors.py`** (CQ-R4-3): deferred until production is authorised.
- **A8 target** of 1e-3 false claims per capture (CQ-R4-5): **[owner]**, as an acceptance target. It would enter a
  future candidate configuration.

**M2.6 (statistics)**
- **Coloured noise (CQ-18).** The open item "dof of a reference-based noise estimate in coloured noise" is **closed**.
  Use the same-estimator segment reference with K ≥ 8 segments and dof from `segment_reference_law`; switch to
  Hotelling F(2, K − 1) when anisotropy exceeds 0.05.
- **Window choice (CQ-22).** The weighting decision rule (lowest variance whose worst-case bias is ≤ 0.2 standard
  deviations) is adopted as the documented basis for the window item. The item stays **[open]** for production until a
  `lines.py` revision offers more than rectangular and hann.
- **Residual dof (R3).** The rule N − 2p ≥ 50 is confirmed for rectangular and hann; it is conservative. Tapers with
  ENBW > 1.6 would need 100 (t) or 200 (F); `lines.py` revision 1 offers neither. The Stage C gate already applies 50.
- **Exact residual projection on [X, WX].** **[open]**, for a later `lines.py` revision. Its cost is +0.2 % in interval
  length at N − 2p = 50.
- **Phase intervals (R7, CQ-20).**
  - The delta-method phase interval needs SNR ≥ 5.5, but the `low_snr` flag of `lines.py` revision 1 uses 3. This is
    recorded as **LIM-104**.
  - The Stage C gate claims no phase interval, so it is not affected.
  - The arcsin interval, valid from SNR 1.1, is **[open]** for a later revision.
- **Proposed stricter gate rules (R1, R5, R6).** **[open]**, for line-gate revision 2.
  - R1: withhold intervals and detection when whiteness is not established. Gate revision 1 *labels* them conditional
    and withholds non-detection.
  - R5: withhold when a neighbour's frequency uncertainty is too large.
  - R6: a declared bias budget for unmodelled content.
- **Combined tail bound and successive differences in a convergence record (CQ-23).** Accepted, if the record states
  both; a field may be added in a later additive revision of `convergence.py`.

**M2.7–M2.10 (bounded research plans).** Questions Q7-1…Q7-4, Q8-1, Q8-2, Q9-1, Q9-2 and Q10-1…Q10-3 stay **[open]**
until those milestones are authorised. Q10-4 (accuracy targets per profile) is **[owner]**.

**Seeds (recorded in `docs/PARALLEL_PROGRAMME.md`, round 4)**
- *Spent:*
  - M2.6 round 4: 6720007954351585845;
  - M2.7 V7-1: 6578885290113052349;
  - M2.10 V10-1: 7532007681253041688.
- *Reserved:*
  - M2.4 development unit tests: 7837581508907984706 (never evidence);
  - the M2.4 and M2.5 pre-registration roots, unchanged.
- *Fixture roots, not statistical evidence:*
  - Stage C tests: 4946591704028248134;
  - Stage C lab cases: 1058174003571135471.
- *Deterministic, no root spent:* M2.4 and M2.5 round 4.

## C21 Sampled truncation end time (adopted, from M2.5 V1b-R1; checkpoint 18)

A model of the truncation of a sampled stimulus that ends after ns samples takes its end time as **(ns − ½)/fs**,
the midpoint convention, not ns/fs. The exact discrete tail factor (Ω/2)/sin(Ω/2) may be applied; it is *supported*
by check S and optional.

- **Evidence:** `results/research/m2_5/round4_v1b_r1.json`. The pre-registration is `5e490bb`, committed before the
  script. 98 new points were measured, with measured/P_mid between 0.970 and 1.040.
- **What it does not change:** the original V1b check (round 3) remains a failed, recorded check.

## Round-5 decisions of the integration authority (checkpoint 19; 2026-12-08)

Round 5 was cut short by a usage limit on 2026-12-02 and resumed with a narrowed scope on 2026-12-08. Only M2.4 and
M2.5 completed; see `docs/PARALLEL_PROGRAMME.md`. Decisions are subject to independent review.

**M2.4**
- **Detection fixtures (R5.6 item 3): decided.** Every AC-RS-8 detection fixture uses a noise-reference variance with
  ν = N_ref − 1 ≥ 1000, so that Pd(ν) is fixed by design. It enters the pre-registration by a dated addendum before
  any evaluation.
- **Group delay (item 1): [open].** Until a certified FIR group-delay reference exists, the AC-RS-5 τ_g clause is
  read as applying to Thiran and linear-phase fixtures only.
- **Round-trip accuracy and rejection figures (item 2), the 0.01 dB certificate gap on deep stopbands (item 4):
  [open]**, for the independent mathematical review.
- **2.9 % chance that a correct system fails a held-out statement (item 5): [owner].** It follows from the family-wise
  level α = 0.05. Engineering recommendation: accept it; it is the stated risk of the design, and lowering it means
  more trials.

**M2.5**
- **Sample-level quantiser check: decided.** The closed-form cross-check does not distinguish mid-rise from mid-tread
  (16 of 16 cases), so quantiser fixtures also get a sample-level check of the quantiser rule.
- **Fixture and mutant definitions O1–O4, and the additive threshold B + 4.60 s in place of "floor + 6 dB":**
  recommended; they enter only through a pre-registration revision, reviewed before any binding run. **[open]** until
  then. No threshold is changed retrospectively: nothing has been evaluated against N5.3.
- **C21.** The adopted statement (end time (ns − ½)/fs) stands. The proposed extension to the start time (−½/fs) is
  **[open]**: the round-5 check R5-C21-a was REFUTED by its own criterion (7.9 × 10⁻⁹ against 10⁻⁹) and stays
  recorded so; R5-C21-b was not run.
- **A8 target 10⁻³ per capture:** follows from 12 families at 0.95 pass-all (bound 1.04 × 10⁻³) once the owner fixes
  α = 0.05. **[owner]** only through α.

**Seeds.** Spent: M2.5 round 5 exploratory root 4369278130279365780. Spent (round 6): product-audio click characterisation root 5357519435059469170. M2.4 round 5 used none. Fixture roots (not
evidence): Stage D lab cases, label "DSP-LAB M2.3 Stage D lab cases (deterministic fixtures, not statistical
evidence)".

## Round-6 decisions of the integration authority (2026-12-08, after OWNER-024)

Three workstreams, all completed and merged (see `docs/PARALLEL_PROGRAMME.md`). Decisions are subject to independent
review.

- **Gate revision 2: implemented, not in force.** `line_gate.evaluate(..., revision=2)` exists beside revision 1;
  the default and every production path stay on revision 1. Wiring it into `aliasing_entry` is **[open]** until
  reviewed: `_gated_status` must then treat `not_assessed` and `conditional` non-detections as withheld, never as
  `below_noise_floor`.
- **Phase interval at low SNR (LIM-104): reference available, not adopted.** E5-P (pre-registered, amendment 1 before
  the script; one run): the delta-method interval covers 0.882, 0.911, 0.933, 0.941 at SNR 1.5, 2, 3, 4; the
  calibrated arcsin interval (q = 2.2668) covers 0.976–0.977 at every SNR tested. The amendment text says q ≈ 2.265;
  the computed value is 2.2668 and is the one used. Both new intervals assume isotropic, known covariance. Until an
  estimated-scale version is validated, revision 2's rule stands: a phase interval is withheld below 5.5 and is at
  best `approximate`. **[open]** CQ-25, CQ-28.
- **Hann overlap threshold:** 2 bins (first zero of the weight transform) stands for revision 2. The agent's own
  finding that the hann noise correlation is still 1/6 at 2 bins is recorded; 3 bins is **[open]** for review. Not
  changed after seeing the fixtures.
- **Short records:** N < 512 makes claims conditional (not withheld), as designed before the code. **[open]** for
  review.
- **Coloured noise:** procedure LP is written and its exact law implemented (`local_probe_law`); the procedure is
  not validated by experiment. Its table shows the reported covariance up to 2.5 times too large where the PSD is
  steep (N = 256, AR(1) 0.9). Revision 1 behaviour (withhold) stays. A pre-registered LP experiment is **[open]**
  (CQ-26).
- **Shared statistics catalogue adopted as the map** (`docs/M2_6_SHARED_STATISTICS_CATALOGUE.md`). Nothing is
  rewired in this round. Eleven script copies of Clopper–Pearson agree to rounding; a shared helper and a SciPy-free
  F/t/noncentral-F/binomial reference (gap G1) are **[open]**.
- **"Certified bound" by a proved inequality (CQ-27):** accepted as an exactness class, with the proof cited.
- **Product audio measurements** (`scripts/product/audio_measure.py`): the characteristic note reads "does not mean
  anything is wrong". Unexplained peaks are ungated estimates and are labelled so; they are never called aliasing.

**Seeds (round 6).** Spent: M2.6 E5-P root 3236298130695892696; product-audio click characterisation root
5357519435059469170. Reserved, not spent: 6243691988499733736 (LP Monte Carlo, if authorised). Gate revision 2 used
no new root (Stage C fixture label, streams 0 and 30–33).

## Round-7 decisions of the integration authority (2026-12-08, after OWNER-025)

Three workstreams, all completed and merged (`docs/PARALLEL_PROGRAMME.md`). Subject to independent review.

**M2.4 production increment 1** (`analysis/resampling.py`, `signals/resamplers.py`)
- Implemented: ratio declaration, stimulus plan, prototype recovery, certified band figures, component lines.
  Deferred: fractional delay, latency, round trips (interface 2.6), later interfaces (2.7), four defects, three
  heritage fixtures.
- New error codes `RESAMPLE_RATIO_INVALID`, `RESAMPLE_PLAN_INFEASIBLE`, `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT` stay
  module constants for now. Registering them in `errors.py` is **[open]**: it belongs with the configuration and
  lab-case integration, in one reviewed step.
- **[open]** for review: the FFT rounding model used for "certified" band figures (Higham Thm 24.2 with μ = 16u,
  labelled provisional by its author); a component exactly on fs_out/2; unplanned bins without a noise reference
  (withheld, as implemented); DC and Nyquist lines `not_identifiable` even for an intended tone (kept, per C20);
  the interface additions listed in `docs/M2_4_PRODUCTION_INCREMENT_1.md`.
- Stated gap: the mutation "FFT rounding term omitted" cannot be exposed by any declared check.
- The deep-stopband gap of R3-4 is 0.0069 dB with the production certificate (below 0.01 dB); the 0.0122 and
  0.0150 dB figures were the reference's. R3-4's proposed reading is therefore not needed for production and stays
  [open] only for the reference.

**M2.5 production increment 1** (`analysis/nonlinear_lines.py`, `analysis/static_curve.py`, `signals/nonlinear*.py`)
- Implemented: spec sections 1 and 3. Deferred: IMD (section 2), `thd_plus_noise`, A2(b), A5(b), tanh and H-NL-03
  fixtures. Uncertainty fields are computed but not validated.
- The capture threshold defaults to the registered "floor + 6 dB" rule; the additive rule of R3-2 is available only
  on request. No switch is made before review.
- New codes `NONLINEAR_PLAN_INFEASIBLE`, `LEVEL_SWEEP_INSUFFICIENT`: module constants, as for M2.4. **[open]**.
- `lines.measure` raising `ILL_CONDITIONED` where the spec expects `NO_FUNDAMENTAL` is **not** translated: the
  production line module is unchanged, and the difference is recorded for the spec's next revision.
- The 1 dB compression point lies 0.184 dB from the exact root on the 3 dB level grid. It is an interpolation
  error of the declared grid, reported, not corrected by tuning. A finer grid near the top is **[open]**.
- Provisional constants (`min_level_steps = 3`, memory-test levels) and the proposed N8 configuration keys are
  **[open]**; no configuration file is changed.

**M2.6 round 6**
- **E6-LP (coloured noise, pre-registered, one run): A1–A4 PASS.** The withhold rule, derived in advance from
  `local_probe_law`, allowed 16 of 24 cells (coverage 0.9435–0.9600) and withheld 8, all as predicted (worst:
  variance under-reported 4.7 times, coverage 0.623 against 0.615 predicted).
- Post hoc, labelled so: the record's own tests do not license LP. In one allowed cell the slope test rejects 48 %
  of trials and the kept trials cover 0.928. **Decision:** LP is licensed only by a *declared* noise colour checked
  with `local_probe_declared_check`; record-internal tests are diagnostics, never a licence. Who declares the colour
  (CQ-30) is **[open]**. LP stays a reference; the gate still withholds under coloured noise.
- **E6-T (estimated-scale phase interval, pre-registered, one run): T1–T3 PASS, T4 FAIL; overall FAIL as
  registered, and recorded so.** T4 was a prediction that the known-scale quantile under-covers at ν = 16; it
  covered 0.9498. The estimated-scale interval itself met its coverage rules. It is not adopted by the gate on this
  result; a corrected pre-registration would be a new experiment.
- **Shared functions:** `clopper_pearson` and the SciPy-free F, t, noncentral-F and binomial functions, class
  "converged with record" (accepted for G1; an enclosure the agent first relied on is false for b < 1 and was
  withdrawn). The public name is `reference/distributions.py`; the code lives in `estimators.py` because a guard
  test forbids that import. Widening the guard (CQ-29) is **[open]**. Existing scripts are not rewired.

**Seeds (round 7).** Spent: 6243691988499733736 (E6-LP), 5390672648421093896 (E6-T), 2439252599816443446 (throwaway
pilot, not evidence). M2.4 and M2.5 increments used none. No reserved binding seed was used.

## Round-8 decisions of the integration authority (2026-12-08, after OWNER-026)

Three workstreams, all completed and merged (`docs/PARALLEL_PROGRAMME.md`). Subject to independent review.

**M2.3 Stage E** (`runner/nonlinear_models.py`, `signals/nonlinear_devices_stage_e.py`, LAB-NLA-001…008, N01)
- Design committed before code (`8b3c22e`). Declared models: polynomial, hard clip (certified tail), quantiser (both
  rules; series `reference_limited`), exactly sampled static model, ADAA1 polynomial, oversampled device,
  conversion-kernel images.
- **The image role is adopted as an additive change to `analysis/aliasing.py`** (`IMAGE`, `ImageComponent`, one path
  in `plan`). Plain components never reach it; Stage C and D results are unchanged (re-implemented Stage C algorithm
  gives byte-identical gated identification; five function hashes match). Image power is never counted as alias
  power; a folded image keeps the role `image`. A separate role for folded images is **[open]**.
- The entry point still lists image lines under `excluded_lines` with the mixed/edge wording. An image aggregate of
  its own is **[open]** and belongs with the gate-revision-2 wiring, in one reviewed change to `aliasing_entry`.
- Withheld, as designed: clip and quantiser identification at non-coherent fundamentals; non-polynomial ADAA; soft
  clips; defect fixtures; all statistics (a pre-registered study later).
- Fixture roots (not evidence): 7750783221241440966 (lab), 7840993215975546327 (tests).

**M2.4 production increment 2** (fractional delay, latency, round trips; N02, N07, N08, N10; H01, H04, H05)
- Interface section 2.6 is complete. The round-trip passband magnitude is reported, not judged (R3-3 stays a
  proposal).
- N10 fails only the existing unplanned-line check; AC-RS-6 is **not** claimed for it until interface 2.7 exists.
- A batch of unplanned bins at the rounding level beside a lone line raises `ILL_CONDITIONED` in `analysis.lines`;
  the batch limit is 5, not the 20 the note first fixed. Recorded as a limitation with its own test. A floor in the
  `lines` refinement test or a larger `max_lines` is **[open]** (configuration work).
- **[open]** for review: DC group delay as the latency of non-symmetric prototypes; `phase_tolerance_rad`; whether
  M2.1 should refuse captures above about 10¹⁵⁴ (an unstable device now shows a `RuntimeWarning` before
  `NON_STATIONARY`); the four origin pairs of the 3409-case grid; ν = 10⁻⁶ and 10⁻³ lying off any practical grid.
- Heritage capture H05 with a noise reference would be reported `black_box_anomaly`. That wording describes an
  unexplained component, not a defect; it stays, and the report layer must not present it as a fault (Heritage
  policy). **[open]** for the report schema.

**M2.5 production increment 2** (`analysis/imd.py`; `thd_plus_noise`; tanh and clipped-quantiser fixtures)
- **Spec conflict recorded:** 19 + 20 kHz at 48 kHz has 11 colliding lines at Q = 5 as pre-registered, and two of
  them hold a tone, so spec §2 refuses the plan at Q = 4 and 5. The refusal is implemented; the planned colliding
  check ran at Q = 3 instead and **was not executed as written**. The spec and the pre-registered fixture disagree;
  resolving it needs a reviewed revision. **[open]**.
- No SMPTE or CCIF aggregate exists because the spec defines none; `named_aggregates` is returned as `withheld`.
- The THD+N interval uses a normal approximation, not the spec's χ² wording (declared before code). Interval and
  validity are unvalidated; A3 is deferred. **[open]**.
- `SPEC_INCREMENT_2` stays separate from `SPEC` (the increment-1 test pins the `SPEC` keys).

**Seeds (round 8).** None spent. No reserved binding seed used.

## Round-9 decisions of the integration authority (2026-12-09, after OWNER-027)

Three workstreams, all completed and merged (`docs/PARALLEL_PROGRAMME.md`). Subject to independent review.

**M2.3 gate revision 2**
- **E-G2 (pre-registered, one run): FAIL as registered, on rule G1 in 1 of 38 judged pairs; G2 and G3 PASS.** The
  failing cell is rectangular weighting with an unmodelled neighbour as strong as the target at 2.5 bins: revision 2
  missed 46 of 465 stated intervals against a tolerance of 40 (revision 1: 52 of 500). The failure stands. Under
  strong unmodelled neighbours revision 1 missed 2439 of 3956 intervals; revision 2 withheld all 4000.
- **Decision: revision 2 does not become the default on this result.** It remains opt-in
  (`aliasing_entry.identify(..., gate_revision=2)`; default 1, outputs unchanged). Before a switch-over: rectangular-
  weight intervals become `conditional` (the agent's recommendation, adopted as the intended change, **[open]** until
  implemented with a new pre-registered check); conditional amplitude claims at N < 512 leave the aggregates
  (**[open]**); four lab cases whose verdict would change (LAB-ALIAS-003, LAB-ALIAS-004, LAB-OSC-003, LAB-NLA-007) and
  one Stage C test are re-specified in that same reviewed change.
- Measured comparisons, reported and not judged: hann at 2 against 3 bins shows no excess miss (105 of 1997), so
  2 bins stands; anisotropy 10⁻² sits at the tolerance in one cell, so 10⁻³ stands.
- In the opt-in path a `not_assessed` or `conditional` non-detection is withheld, and image lines have an aggregate of
  their own; they are never counted as alias.

**M2.6**
- **E6-T2 (pre-registered, one run): PASS** (48 cells, T = 10 000; smallest covering count 9475 against 9432). The
  estimated-scale calibrated phase interval is now validated as a reference for isotropic noise. E6-T stays recorded
  as failed. Adoption by the gate belongs to the switch-over change above.

**M2.4 (pre-registration Revision 4; integration; harness)**
- Lab cases LAB-RS (16) under candidate 8.0.0. Harness `scripts/m2_4/binding_evaluation.py` with a full-size
  rehearsal on throwaway roots (all ten counts inside their bands; never evidence).
- **Runnable statistical statements: the five of AC-RS-8 (line coverage; detection at 6, 9, 12, 15 dB).** Their
  outcome can be FAIL or "UNEVALUATED (partial)", never PASS, because latency and ripple coverage are not runnable.
- **AC-RS-7 is not runnable and, as written, would fail by design:** 1.01 % of rehearsal captures carry an unplanned
  `black_box_anomaly`, which is the per-fit false-alarm level 0.01 of configuration 8.0.0, against a rule of at most
  9 in 2000. The criterion presupposes an M2.4 gate and a definition of "trusted" that do not exist. **[open]**: a
  reviewed revision of the criterion or the gate. AC-RS-10 is not runnable (no profiles).
- Calibration inside `--binding` after the freeze, and regenerated (not archived) stimuli with per-array hashes:
  accepted for this run, **[open]** for review under AC-RS-13.
- **The M2.4 binding run is made by the integration authority after the round-9 regression and binding CI**; its
  record is `results/m2.4/binding/`.

**M2.5 (IMD fixture; pre-registration Revision 4; integration; harness)**
- **The 19 + 20 kHz conflict is resolved (OWNER-027):** the specification's refusal rule stands (a tone that shares
  its observed bin with another product cannot be separated from it). At 48 kHz the pair is measured at Q = 3 (two
  colliding lines, no tone); at Q ≥ 4 both tones collide, and those refusals are tested. 192 kHz is unchanged.
  Nothing had been evaluated against the fixture, so this is not a retrospective change
  (`docs/M2_5_IMD_FIXTURE_RESOLUTION.md`).
- The additive capture threshold is now the default of `claim_threshold`; the earlier rule stays available by name.
- Lab cases LAB-NL (6). Harness `scripts/m2_5/binding_evaluation.py`; rehearsals: A4(b, c) at full size PASS (1140 s);
  A3 only at n = 100 (PASS), because full size is about 2.5 hours per phase.
- **Decision: the M2.5 binding experiment is NOT run in this round.** Reasons: (1) the pre-registered gate A8 is not
  runnable, so A3 and A4 would be evaluated without their gate; (2) Revision 4 (R4-5) fixes parameters the earlier
  text left open (A4(b) layouts, the designated product, SNRs, A4(c) σ and M, the A3 band and K), which need the
  reviewer's confirmation before reserved roots are spent on them; (3) the reduced A3 rehearsal shows t = −2.17 and
  −2.77 for tanh at SNR 0.1: if that is a real bias, A3(b) fails at n = 2000, and it should be understood on
  exploratory roots first; (4) about five hours of computation. No reserved M2.5 root has been used.

**Seeds (round 9).** Spent: E6-T2 4363811741964249049 (pilot 5095159411090736761); E-G2 8617061222415404649 (pilot
2977320995366384904); M2.4 rehearsal 923852291546843184, 852371388743903204, 8746668928324912774,
1536611007344007054; M2.5 rehearsals 5349649809043244092, 5808521719385462726. Fixture or test roots, not evidence:
1085546435360236453, 3126500631285872118, 8221971974121053505, 4075218614699075053, and the M2.4 harness's own test
roots (named in `tests/analytic/test_m2_4_binding_harness.py`; they must stay usable by those tests). M2.4 reserved calibration roots 5275324496601373807 and 4867512506078119994 and its held-out
roots are spent by the binding run recorded in `results/m2.4/binding/`. No reserved M2.5 root is spent.

## Round-10 decisions of the integration authority (2026-12-09, after OWNER-028)

Two workstreams, both completed and merged. Subject to independent review. All earlier failed experiments stay as
recorded (R5-C21-a, E6-T, E-G2 rule G1).

**M2.3 gate**
- **Revision 1 stays the default** (OWNER-028).
- **Revision 2.1** (integer 3 in code; `line_gate.evaluate(revision=3)`, entry point `gate_revision=3`) corrects
  revision 2: with rectangular weights every claim is at best `conditional` (the leakage of an unmodelled neighbour
  is not bounded: 1.36 standard deviations of bias pass the residual check at 2.5 bins, against 0.21 for hann);
  conditional claims are listed and never counted in the opt-in aggregates. Revisions 1 and 2 are unchanged.
- **E-G3 (pre-registered, one run): PASS as registered** (G1–G4; 32 judged pairs within tolerance). Its limits are
  part of the record: T = 300 by the registered run-time clause, not 500; for hann the corrected revision equals
  revision 2 and the two new hann probe cells were fully flagged, so the pass says little new about hann; a
  population declared out of scope before the run (hann, an unmodelled component inside the main lobe) misses 0.13
  to 0.68 of its claims and would have failed G1 had it been judged.
- **Decision: no switch-over.** Revision 2.1 is the candidate for review. Whether "a hann claim concerns the line's
  resolution cell (±2 bins)" is an acceptable scope, and whether claims conditional on white noise also leave the
  aggregates, are **[open]** for the reviewer. The four lab cases a switch-over would change are the same as for
  revision 2.

**M2.4 AC-RS-7**
- A decision brief for the independent reviewer is written (`docs/M2_4_AC_RS_7_REVIEW_BRIEF.md`), as OWNER-028
  directs ("resolve through independent review"). It is **not decided here**. From the committed binding and
  rehearsal records: 182 unplanned anomalies in 20 000 binding captures; every one of the twenty sets of 2000
  exceeds 9.
- Engineering recommendation recorded for the reviewer: keep "count ≤ 9" and define "trusted" in an M2.4 gate at a
  stricter per-capture level (α_T = 0.001), with the configured-level band [9, 33] reported and not judged.

**M2.5 A3**
- **The possible bias is real, small and understood.** P̂_h is unbiased, but the standard error is computed from the
  same P̂_h, which gives the standardised error a negative expectation of about −1/√(SNR·W_C) (−0.027 at SNR 0.1,
  N = 2¹⁴), independent of device and K. Experiment E-A3B (pre-registered, amended before the run, one run)
  confirmed it by its registered rule.
- Consequence: A3(b) as pre-registered would pass at n = 2000 with probability 0.900 per phase instead of the
  assumed 0.975 (both phases: 0.81). A3(a) is unaffected. The rehearsal's t values were mostly chance (family-wise
  probability about 0.12).
- **Decision: the A3 binding experiment is not run as pre-registered, and no threshold is changed here.** A Revision 5
  text is proposed in `docs/M2_5_A3_BIAS_INVESTIGATION.md` (R5-1: centre the statistic on the 18 tabulated
  constants; R5-1′: standardise by the generator-side standard error). Choosing between them, or accepting the
  10 % risk, is **[open]** for the reviewer; nothing has been evaluated on reserved roots, so a revision is not
  retrospective.
- Honest notes kept: E-A3B took 18.7 minutes against a 15-minute target; the amendment reduced production
  cross-check counts rather than n; most captures used an in-script replica of the production arithmetic, equal to
  production on all 28 500 cross-checked captures.
- A design cache in `analysis/lines.py` (estimated five times faster A3, unmeasured) is **[open]**: `lines.py` is
  frozen Stage B code and changing it is a reviewed change.

**Seeds (round 10).** Spent: E-A3B 1661315417380615961 (pilot 3563512051651773585; timing 772290750459366247);
E-G3 2539821435512410541 (pilot 9075624579332800218, used twice, once for a dry run whose output was discarded
unread). No reserved root used.

## Round-11 decisions of the integration authority (2026-12-09, after OWNER-029)

Three workstreams, all completed and merged. Subject to independent review. No default, threshold in force or
configuration changed. Failed experiments stay as recorded (R5-C21-a, E6-T, E-G2 rule G1).

**M2.3 gate scope**
- Revision 1 stays the production default; revision 2.1 stays opt-in (OWNER-029).
- A hann line claim is an interval for the **kernel-weighted content of the line's resolution cell**, not for the
  line alone (`docs/M2_3_GATE_SCOPE_REVIEW.md`). Hann kernel: 0.5 at 1 bin, 0.17 at 1.5, 0 at 2, at most 0.0267
  beyond. The E-G3 out-of-scope misses (0.134, 0.272, 0.675) equal the predicted bias.
- `runner/line_scope.py` (new, opt-in, called by nothing) labels claims resolved / cell / conditional / not_stated.
  **"resolved" means resolved relative to the model only**: in E-G4, claims so labelled with an unmodelled neighbour
  at 1 and 1.5 bins missed 115/179 and 37/237. Renaming the label `model_resolved` is **[open]**.
- E-G4 (pre-registered, one run, T = 400): K1 to K3 PASS. Limit: at 3 dB the residual check flagged 96 to 99 % of
  records, so that evidence is thin.
- Recommendation for the reviewer, not adopted: labelled conditional aggregates for all three conditions
  (rectangular weights, white noise, cell scope) in place of extending rule R-2. **[open]**: the 4-bin label
  threshold; how many lab cases carry white-noise-conditional claims (not measured).

**M2.4 trusted-detection gate**
- `analysis/resampling_trust.py` (opt-in candidate; `resampling.py` unchanged): a detection is trusted at
  alpha_T = 0.001 **per capture**, one Bonferroni family over planned-absent and unplanned tests together (a level
  per fit would give 0.002 per capture and a 4.7 % six-family chance failure). AC-RS-7 "count <= 9" is retained and
  applies to trusted detections. A correct system fails a family with probability 4.58e-5.
- Power 0.80 for a trusted detection: 11.5 to 13.0 dB SNR, 0.64 to 0.97 dB above plain detection.
- Revision 5 of the M2.4 pre-registration is appended as a **draft** (Revision 4 identical above; section hash in
  `docs/M2_4_TRUSTED_DETECTION_GATE.md`). E-T1 (exploratory, never evidence, one run): PASS as registered (pooled
  trusted 15 of 12 000, band [4, 22]; planted 1580 of 2000, band [1540, 1658]). Its power against a doubled false
  rate is only 0.61.
- **Decision: AC-RS-7 stays UNEVALUATED and no binding run is made.** The binding path for Revision 5 is not wired
  (own freeze record, held-out root). **[open]** for the reviewer first: alpha_T; pooled against per-fit family;
  lambda_neg = 1e-4 for "declared absent"; "no noise reference = not evaluable"; rectangular weights only.
  The projected trusted count from the 182/20 000 record is post hoc and is not evidence.

**M2.5 A3 Revision 5**
- Two effects are now separated (`docs/M2_5_A3_REVISION_5.md`): the power estimator's own bias is exactly
  -q w_T / D (zero for P-a3 and tanh; at most 7.3e-5 standard errors for clip); the shift of about
  -1/sqrt(SNR W_C) comes **only** from a standard error estimated from the same capture.
- **A3(b)'s t statistic is exactly invariant to a constant factor on the standard error, in every variant.** The
  size of the production standard error is therefore tested by A3(a) alone (any-of-18 power 0.999 / 0.974 at
  -5 % / +5 %).
- Recommended, pre-registered as Revision 5 (appended; Revision 4 identical above): R5-2, the error of capture i
  divided by the production standard error of capture i+1. Mean exactly 0 if and only if unbiased; pass-all 0.975.
  E-A3R5 (exploratory roots, one run, 660 000 captures): validated, 70 of 70 checks.
- **Decision: the A3 binding experiment is not run** (OWNER-029). **[open]** for the reviewer: R5-2 against R5-1'
  / R5-1 / no change; an optional dispersion rule; the pairing rule. The harness changed, so a new freeze is
  needed after review.
- **Measured run time: 10.4 s per phase unit at load about 3, that is 5.8 h per phase and 11.6 h for both on one
  worker**, not five hours. The 2.5 h rehearsal figure was not reproduced.

**Seeds (round 11).** Spent, exploratory: E-A3R5 3256987080092290939 (pilot 1187236936843757767; timing
3220195012613365584); E-T1 4003493905734016557 (pilot 2372105274857577282); E-G4 5476898373276628824 (pilot
6035531749766371957, used twice, once for a discarded dry run of reporting code). No reserved root used.

## Round-12 decisions of the integration authority (2026-12-09, after OWNER-030)

Three workstreams started; **all three stopped early on a usage limit of the model they ran on** (limit resets
2026-12-13). Their committed work is merged; unfinished parts are listed. No default, threshold in force,
configuration, frozen file or reserved root changed; no binding experiment run.

**M2.2.** An acceptance package for the owner is prepared (`docs/M2_2_BASELINE_REVISION_2_ACCEPTANCE.md`): every hash
and record re-verified at `bcb76c9`. **Nothing is accepted**; the decision is the owner's.

**M2.3.** Census (read-only, deterministic): under revision 2.1, **1 of 198 lab cases** (LAB-NLA-008, one
reference-less call of 36 gated calls: 8 lines, 6 counted, 2 aggregates) carries white-noise-conditional claims.
Review package on labels and conditional aggregates: **not written** (stopped). Revision 1 stays the default.

**M2.4.** `docs/M2_4_TRUSTED_GATE_POWER.md` (exact arithmetic, no random numbers):
- AC-RS-7 "count <= 9 of 2000" with the trusted gate tests "the trusted false-report rate is below about 1 %", not
  "the rate is alpha_T": a doubled rate passes a family with probability 0.992 (all six 0.953).
- The gate's own validation therefore carries the burden; per family at n = 2000 it has no useful power below a
  ratio of about 5.
- Recommended for the reviewer, not adopted: a free check of the statistic's law (counts at loose thresholds), and a
  two-stage count at alpha_T (12 000 + 24 000 captures, level 0.0093, power 0.994 at ratio 2, about 41 min) on new
  roots. Answers to the five open questions: accept alpha_T = 0.001, the pooled family, lambda_neg = 1e-4 as a
  fixture constant, "not evaluable" without a noise reference, and the rectangular fixtures.
- An E-T2 pre-registration was drafted in the worktree but **not committed and not run**; it is not part of the record.

**M2.5.** Opt-in unit mode for the binding harness (`--block-size`, `--jobs`, `--checkpoint-dir`): streams derived
from (root, family) and skipped to each block, so the result is bit-identical for any block size, worker count and
completion order; duplicated, missing, unplanned or misplaced units are refused; serial default unchanged
(`tests/analytic/test_m2_5_parallel.py`, 8 hand mutations caught). **Not done (stopped):** the measured parallel
timing and the final review package. The 11.6 h binding run is not launched (OWNER-030).

**M2.6.** Acceptance package **not written** (stopped).

**Seeds (round 12).** None spent.

## Open items

- **[open]** The window for non-coherent line estimation in M2.3 (Hann versus Blackman-Harris, or a declared choice per plan).
- ~~**[open]** The degrees of freedom of the reference-based noise estimate in coloured noise.~~ Closed in round 4 (CQ-18): same-estimator segment reference with `segment_reference_law`.
- **[open]** Uncertainty-budget structure (M2.10).

## Decisions on P1–P13 (review document 16 §6, consolidated by the integration authority)

| # | Decision | Where |
|---|---|---|
| P1 | **Adopted.** `REFERENCE_NOT_CONVERGED` is shared, because the meaning is identical: a numerical reference failed its declared convergence or bound criterion. **Provisional:** `RESOLUTION_INSUFFICIENT` is shared only with the definition "components closer than the declared minimum separation of the estimator in use"; a milestone with a different meaning keeps its own code | C9 registry below |
| P2 | **Adopted** as a mechanism: one registry, shared codes only where the meaning is identical, prefixed codes (`RESAMPLE_*`, `OSC_*`, M2.5) where it is milestone-specific. Each code is **provisional** until its milestone implements it | registry below |
| P3 | **Adopted** | C17 |
| P4 | **Adopted** (time coordinates); alignment estimator **provisional** | C15 |
| P5 | Device-realised rational frequency and folding of integer combinations m₁f₁ + m₂f₂: **adopted** (C2, `analysis/folding.py`). Residue-class rule: **rejected as a shared contract**, retained as an M2.4 planning rule | C2; M2.4 plan |
| P6 | **Adopted.** Successive differences alone never establish convergence for kinks or jumps; an a-priori tail bound, a closed form or a certified enclosure is required | C10 |
| P7 | **Adopted** | C14 |
| P8 | **Adopted** | C18 |
| P9 | **Adopted** | C12, C15 |
| P10 | **Requires further research** (depends on the M2.5 time-variance test) | M2.5 |
| P11 | **Adopted:** ownership split | C13 |
| P12 | **Adopted** as a reference-library implementation rule | C13 |
| P13 | **Adopted** as a testing convention: line checks are per line and relative to each line's level | C13 |

**Deferred:** none, except P10 as noted.

**C9 code registry (provisional until implemented):**
- shared: `REFERENCE_NOT_CONVERGED`, `RESOLUTION_INSUFFICIENT` (definition above), `PROFILE_UNDEFINED`;
- M2.3: `ALIAS_PLAN_INFEASIBLE`;
- M2.4: `RESAMPLE_RATIO_INVALID`, `RESAMPLE_PLAN_INFEASIBLE`, `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT`, `RESAMPLE_RATIO_UNDETERMINED`;
- M2.5 and M2.6: as listed in their plans, prefixed.

Statuses: `collision_unresolved`, `not_identifiable`, `black_box_anomaly`, `below_noise_floor`, `time_variance_exceeds_frame`, `reference_limited`.

## Pending proposals from workstreams C–E (first parallel round; for coordinated review, NOT adopted) — superseded by the decisions above

These are the contract changes proposed in `docs/M2_4_IMPLEMENTATION_PLAN.md` (R17), `docs/M2_5_IMPLEMENTATION_PLAN.md` (N17) and `docs/M2_6_IMPLEMENTATION_PLAN.md` (R19). The integration authority consolidated them without adopting any. Where workstreams agree, the table says so. None takes effect until the independent reviewer and the owner have seen it.

| # | Contract | Proposal | Proposed by | Consolidation note |
|---|---|---|---|---|
| P1 | C9 | One shared `REFERENCE_NOT_CONVERGED`, replacing per-milestone variants (`ALIAS_REFERENCE_NOT_CONVERGED` in M2.3 R7); one shared `RESOLUTION_INSUFFICIENT` | C, D, E | All three agree; it needs M2.3 R7 to change before M2.3 is authorised |
| P2 | C9 | A registry of the new codes and statuses: `RESAMPLE_*` (C), M2.5 codes (D), `OSC_*` (E); reuse `collision_unresolved` for collisions between IMD products and folds | C, D, E | Collision-checked against `errors.py` and M2.3 R7 by each workstream; prefixed versus shared naming is open (E Q4) |
| P3 | C3 | A shared *relative harmonic (shape) phase* ψ_k = arg c_k − k·arg c₁ in cosine phase, with the sine-phase offset (k−1)π/2 stated and never mixed | D, E | Same definition in both plans |
| P4 | C3 | A common time origin for multirate outputs (output sample n at input time n·M/L), and a shared gain-and-delay alignment model | C, E | Compatible |
| P5 | C2 | Residue-class plan rule for L/M conversion (T tones need u = N_in/M ≥ 2T + 2); the fold calculator accepts integer combinations m₁f₁ + m₂f₂; plans carry the device-realised rational frequency | C, D, E | Extends M2.3 §4.2; the M2.3 owner integrates it |
| P6 | C10 | Convergence records state the smoothness class. Kinks and jumps need an a-priori tail bound or a closed form; successive differences alone are not accepted. A "certified bound" reference type (Taylor–Bernstein enclosure) is added | C, D | D observed that successive differences understated the hard-clip error by up to 2.2×; C certified stopbands to 8 × 10⁻⁴ dB |
| P7 | new C14 | Discontinuity sampling convention: half-jump value in references; a device's own convention is declared and modelled | E (also M2.3 R3) | Consistent with M2.3 R3 |
| P8 | C8 | Intervals use the covariance of the estimator actually used (sandwich), with the CRB reported as an efficiency ratio | E | E found the Hann-weighted M1 frequency fit at 2.3–2.6× the CRB, so CRB intervals would cover about 78–80 % |
| P9 | C12 / C4 | Unit suffixes `_in_samples`, `_out_samples`, `_high_rate_samples`, `_db_per_db`, `_cents`; IMD fields name their reference (`_db_re_output_f2`) | C, D, E | Compatible |
| P10 | C6 | Inter-harmonic bins of a multi-period record as a named noise source (2 degrees of freedom per bin), valid only after the time-variance test | D | — |
| P11 | C13 | Ownership of the kernel spectra (ZOH, linear, Keys, Lagrange, windowed sinc) and the series references: one shared module (`reference/kernels.py` or `reference/series.py`) instead of `reference/aliasing.py` | C, D, E | All three raise it. Decision needed before M2.3 R2 is implemented |
| P12 | C1 / C10 | Exact argument reduction for trigonometric references near π; a quadrature switch for kernel formulas that cancel near ν = 0 | E | Two reference bugs caught and fixed by E (R21) |
| P13 | testing | Line checks are per line and relative to each line's level, not absolute | C | C found that an absolute tolerance misses wrong image locations at image level |

Seed roots used in this round's research must be excluded from future calibration and held-out phases:
- `0x4D325F35` (M2.5, V7);
- `8688658170942165211` (M2.6, V-CRB).
