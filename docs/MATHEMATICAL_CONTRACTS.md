# Shared mathematical contracts (M2.3–M2.6 and later)

**Status: proposed for coordinated review.** This document comes from the owner directive "Accelerated Parallel Research and Development Programme", §5 (`docs/governance/reviews/2026-12-01_15_OWNER_ACCELERATED_PARALLEL_PROGRAMME.txt`).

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

## C13. Shared primitives and ownership

| Primitive | Owner (single integration authority) | Users |
|---|---|---|
| FFT and window conventions (C1, C5) | existing `analysis/spectrum.py` | all |
| Fold calculator, exact rational plans (C2) | M2.3 (`reference/aliasing.py` planned) | M2.4–M2.6 |
| Line estimator with covariance (C3, C8) | M2.3 (`analysis/lines.py` planned) | M2.4–M2.6 |
| Reference convergence records (C10) | Workstream F | all |
| Validity, trust and gate (C9) | `runner/measurement_gate.py` | all |
| Profiles and finding classes | Heritage policy, evaluation layer | M2.3 onward |

Workstreams C–E may write **research and verification scripts** (`scripts/research/`) that use these contracts. They must not create parallel production implementations of the shared primitives.

## Open items

- **[open]** The window for non-coherent line estimation in M2.3 (Hann versus Blackman-Harris, or a declared choice per plan).
- **[open]** The degrees of freedom of the reference-based noise estimate in coloured noise.
- **[open]** Uncertainty-budget structure (M2.10).
