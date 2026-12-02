# M2.5 production interface specification (proposal; specification only)

**Status: proposal for independent review. No production code is authorised or written.** Nothing in
`src/dsp_lab/analysis`, `src/dsp_lab/signals` or `src/dsp_lab/runner` is created or changed by this document.
Authority: independent engineering checkpoint 18, §5 ("Continue research and production specification
preparation"). It refines `docs/M2_5_PREREGISTRATION.md` §3 (module boundary) and is the interface the criteria
A1–A8 evaluate (Revision 2). Proposed error codes and statuses are not yet in `src/dsp_lab/errors.py`; adding them is
the integration authority's decision (CQ-R4-3).

## 0. Shared rules (every module)

- **Measurement only.** A function returns values, uncertainties and statuses; it never returns PASS/FAIL or a
  profile verdict (C9). Every record carries `"content": "measurement only: no acceptance verdict"`.
- **Independence (C13).** No production module imports `dsp_lab.reference` or `dsp_lab.runner`
  (`tests/analytic/test_reference_independence.py` and a new module-level test of the same form). The model functions
  needed by `nonlinear_character` (clip and tanh harmonics) are implemented in production, independently of the
  reference library, and are evaluated against declared parameters, never against the reference code itself.
- **Shared primitives.** Lines are measured only by M2.3 `analysis/lines.py` (`lines.measure`, revision 1, frozen),
  and folds only by `analysis/folding.py` (`folding.fold`, `folding.lines`, `folding.harmonic_collisions`,
  revision 1). M2.5 writes no parallel implementation of either (plan N2).
- **Numbers.** Frequencies and sample rates are exact rationals (`int` or `fractions.Fraction`, in Hz; floats are
  refused with `BAD_ARGUMENT`, C2). Signals are finite 1-D float64 arrays (`NON_FINITE`, `BAD_SHAPE`, `TOO_SHORT`).
  The frame origin n = 0 is the first analysed sample (C3).
- **Lines (C3, C4, C16).** y = Re{c e^{j2πft}}: c is the cosine-phase complex amplitude, |c| the peak amplitude in
  output units, arg c in radians at n = 0. DC and Nyquist lines are real and signed. A folded order is reported for
  the **unfolded** order: if the fold conjugates (residual < 0), the measured line is conjugated back, and its
  covariance has the off-diagonal sign flipped.
- **Relative phase (C17).** ψ_k = wrap(arg c_k − k arg c₁) to (−π, π]; for a product, ψ = arg c − m₁ arg c(f₁) −
  m₂ arg c(f₂). It is reported only when every line involved is interior, resolved, not collided, and
  |c| ≥ `phase_threshold`·|c₁| (default 1e-4, C3); otherwise `null` with a `phase_status`.
- **Powers.** Mean squares in (output units)²: |c|²/2 per interior line, c² at DC and Nyquist. Ratios are
  dimensionless amplitude ratios; a dB field is always a separate field (`*_db` = 20 log₁₀ ratio).
- **Uncertainty.** From the `lines.py` covariance (sandwich, C19) by the delta method; intervals at the configured
  level; `low_snr` as `lines.py`. Degrees of freedom are always reported.
- **Records.** Each result is a frozen dataclass with `to_dict()` returning JSON-ready data:
  `{"method": {"id", "revision"}, "fs_hz": str, "n": int, "settings": {..., "configuration": {"version",
  "sha256"}}, "status": str, "statuses": [str], "lines_measurement": <lines.py record>, ..., "content": ...}`.
  Fractions are serialised as strings, complex values as `[re, im]`.
- **Configuration.** Keys of plan N8 under `method_defaults.nonlinear` and `measurement_validity.nonlinear`, in a
  future candidate configuration (not 4.0.0, not 8.0.0). No threshold is a code constant.

### 0.1 Error codes (exceptions: the measurement cannot be made)

| Code | Status in `errors.py` | Raised when |
|---|---|---|
| `BAD_ARGUMENT`, `NON_FINITE`, `BAD_SHAPE`, `TOO_SHORT`, `RATE_MISMATCH`, `LENGTH_MISMATCH` | existing | argument and signal checks (as `lines.py`) |
| `NO_FUNDAMENTAL` | existing | the fundamental line is not detected (union-bound test of `lines.py`) |
| `RANK_DEFICIENT`, `ILL_CONDITIONED` | existing | propagated from `lines.py`; parameter-fit design matrices |
| `REFINEMENT_FAILED` | existing | a nonlinear parameter fit does not converge within the configured iterations |
| `LATENCY_MODEL_INVALID`, `LATENCY_AMBIGUOUS` | existing | `antialias_props` latency (C15) |
| `INSUFFICIENT_EXCITATION`, `STIMULUS_NOT_PERIODIC` | existing | the stimulus plan cannot excite the requested orders / is not coherent |
| `NONLINEAR_PLAN_INFEASIBLE` | **proposed** (N7) | order 1 (or a two-tone fundamental) collides with another requested order; f₀·n/fs not an integer when a coherent plan is required |
| `LEVEL_SWEEP_INSUFFICIENT` | **proposed** (N7) | fewer valid levels than `min_level_steps` |
| `INSUFFICIENT_REALISATIONS` | **proposed** (N7) | later modules (BLA) only |

### 0.2 Statuses (the measurement is made; reported with the value)

Reused from M2.3: `collision_unresolved`, `not_separately_resolvable`, `below_noise_floor`, `not_identifiable`.
From plan N7: `folded_excluded`, `below_leakage_floor`, `stimulus_distortion_limited`, `memory_detected`,
`memory_not_detected`, `memory_not_tested`, `level_dependence_non_monotonic`. New here: `phase_not_meaningful`,
`phase_undefined_no_fundamental` (A1 R2-2(b)), `estimate` (full-order THD), `withheld` (a quantity not computed
because a precondition failed; always with the reason). `reference_limited` is an **evaluation** status (contract
round-3 decision) and is never produced by these modules.

## 1. `analysis/nonlinear_lines.py` (A1, A2, A3)

`METHOD_ID = "nonlinear.harmonic-lines"`, `METHOD_REVISION = 1`.

```python
@dataclass(frozen=True)
class HarmonicOrder:            # one entry of the plan
    order: int                  # k >= 0
    frequency_hz: Fraction      # k f0 (unfolded)
    observed_hz: Fraction       # folding.fold(k f0, fs).observed
    kind: str                   # "dc" | "interior" | "nyquist"
    conjugated: bool            # residual < 0 for an interior fold
    m: int                      # folding multiple
    collision_group: int | None # index into HarmonicPlan.collisions, or None

@dataclass(frozen=True)
class HarmonicPlan:
    f0_hz: Fraction; fs_hz: Fraction; n: int; max_order: int
    coherent: bool              # f0 n / fs is an integer
    orders: tuple[HarmonicOrder, ...]
    collisions: tuple[tuple[int, ...], ...]     # groups of orders observed at one frequency

def harmonic_plan(f0: Rational, fs: Rational, n: int, max_order: int, *, require_coherent: bool = True
                  ) -> HarmonicPlan
def measure_harmonics(x: ArrayLike, fs: Rational, f0: Rational, max_order: int, *, noise: ArrayLike | None = None,
                      weighting: str | None = None, phase_threshold: float | None = None) -> HarmonicMeasurement
def thd(measurement: HarmonicMeasurement, max_order: int | None = None) -> dict
def thd_plus_noise(x: ArrayLike, fs: Rational, f0: Rational, band_hz: tuple[Rational, Rational], max_order: int, *,
                   noise: ArrayLike | None = None) -> ThdnMeasurement
```

- **Algorithm.** `harmonic_plan` folds every order with `folding.lines(folding.harmonics(f0, [1]*K, start=0)…)` and
  takes the collision structure from `folding.harmonic_collisions`. `measure_harmonics` builds one request per
  observed frequency (`lines.requests_from_lines`), calls `lines.measure` once, and maps each line back to its
  order(s). For a coherent rectangular plan this is the exact least-squares (DFT-bin) solution (plan N5.2).
- **Per-order record** (`HarmonicMeasurement.orders[k]`): `order`, `frequency_hz` (str), `observed_hz` (str), `kind`,
  `conjugated`, `complex_amplitude` [re, im] (unfolded, cosine phase, output units peak) or `null` if collided,
  `amplitude`, `signed_value` (DC/Nyquist only), `phase_rad`, `relative_phase_rad` (ψ_k), `phase_status`,
  `u_amplitude`, `u_phase_rad`, `u_relative_phase_rad`, `amplitude_interval` and `detection` (copied from the
  `lines.py` line), `status` (`ok` | `collision_unresolved` | `below_noise_floor` | `not_separately_resolvable`),
  and for a collision `contributors` (orders) and `peak_amplitude_bounds` (folding bounds; no attribution).
- **`thd`.** THD_K = √(Σ_{k=2..K}|c_k|²)/|c₁| (M1 definition, DC excluded), `u_thd` (delta method), `orders_used`,
  `status` = `ok`, or `withheld` if any order 2…K is collided or withheld (the list is given). `full_order_thd` is
  reported with status `estimate` and the measured tail indicator (|c_K|, |c_{K−1}|); it is never certified by the
  analyser (the tail is a property of the model, A2).
- **`thd_plus_noise`** (N5.3). Fields: `band_hz` [lo, hi] (str), `p_band`, `p_noise_band`, `noise_source`
  (`"reference"` | `"inter_harmonic_bins"`), `noise_dof`, `p_harmonic` = p_band − p_noise_band,
  `p_harmonic_interval` {level, low, high, method: "chi-square of noise-window sums"}, `valid` (true iff
  p_harmonic > the one-sided 95 % upper bound of the noise contribution), `p_harmonic_upper_bound` (when not
  valid), `thdn_ratio`, `thdn_ratio_db`, `status` (`ok` | `below_noise_floor`). White noise only; coloured noise
  is an open contract item (the record states `noise_model: "white"`).
- **Errors.** `NO_FUNDAMENTAL`; `NONLINEAR_PLAN_INFEASIBLE` (order 1 in a collision group; incoherent plan with
  `require_coherent`); `BAD_ARGUMENT` (max_order < 1, band outside [0, fs/2], band not containing f₀'s harmonics);
  propagated `lines.py` codes.
- **Criteria.** A1 (`measure_harmonics`), A2 (`thd`), A3 (`thd_plus_noise`).

## 2. `analysis/imd.py` (A4)

`METHOD_ID = "nonlinear.imd-products"`, `METHOD_REVISION = 1`.

```python
@dataclass(frozen=True)
class Product:
    m1: int; m2: int; order: int          # order = |m1| + |m2|
    label: str                            # e.g. "2f1-f2"
    frequency_hz: Fraction                # m1 f1 + m2 f2 >= 0 (representative as reference.two_tone_products)
    observed_hz: Fraction; kind: str; conjugated: bool
    collision_group: int | None

def product_plan(f1: Rational, f2: Rational, fs: Rational, n: int, max_order: int) -> ProductPlan
def measure_products(x: ArrayLike, fs: Rational, f1: Rational, f2: Rational, max_order: int, *,
                     noise: ArrayLike | None = None, weighting: str | None = None) -> ImdMeasurement
```

- **Representative.** Each conjugate pair once: positive frequency, or at 0 Hz the label with m₁ > 0 (or m₁ = 0,
  m₂ > 0), the same convention as `reference.nonlinear.two_tone_products`, so labels compare one to one.
- **Per-product record.** `m1`, `m2`, `order`, `label`, `frequency_hz`, `observed_hz`, `kind`, `conjugated`,
  `complex_amplitude` (unfolded) or `null`, `amplitude`, `relative_phase_rad` and `phase_status`, uncertainties,
  `amplitude_interval`, `detection` (unknown-phase statistic, union bound over all requested products, from
  `lines.py`), `status` (`ok` | `collision_unresolved` | `below_noise_floor` | `not_separately_resolvable`).
  A collided line lists `contributors` [(m₁, m₂), …] and folding bounds, with 0 attributions (A4(a)).
- **Errors.** `NONLINEAR_PLAN_INFEASIBLE` (f₁ or f₂ observed in a collision group; incoherent tones);
  `BAD_ARGUMENT` (f₁ = f₂; non-rational; max_order < 2); `NO_FUNDAMENTAL` (a tone not detected).
- **Not specified.** Named IMD aggregates (SMPTE, DFD, …): no standard conformance is claimed (texts not read;
  pre-registration §9).

## 3. `analysis/static_curve.py` (A5)

`METHOD_ID = "nonlinear.static-curve"`, `METHOD_REVISION = 1`.

```python
@dataclass(frozen=True)
class LevelCapture:
    input_peak: float            # declared stimulus peak A (input units), from the stimulus plan
    x: ArrayLike                 # captured output

def level_sweep(captures: Sequence[LevelCapture], fs: Rational, f0: Rational, max_order: int, *,
                noise: ArrayLike | None = None) -> LevelSweep
def memory_tests(sweep: LevelSweep) -> MemoryTest
def static_curve(sweep: LevelSweep, memory: MemoryTest, *, x_fraction: float = 0.95, points: int = 257) -> StaticCurve
def compression(sweep: LevelSweep) -> Compression
```

- **`level_sweep`.** `measure_harmonics` per level; levels sorted by `input_peak`; a level whose measurement raises is
  kept with its error code and excluded; `LEVEL_SWEEP_INSUFFICIENT` if fewer than `min_level_steps` remain.
- **`memory_tests`** (N5.6). (i) phase test: every meaningful ψ_k within its interval of {0, π}; (ii) level
  consistency of the Chebyshev inversion. Fields: `statistic`, `p_value`, `alpha` (configured, separate for phase
  and level), `status` (`memory_detected` | `memory_not_detected` | `memory_not_tested` with reason).
- **`static_curve`.** Only if `memory.status == "memory_not_detected"`; otherwise `status = "withheld"`, reason
  `memory_detected`/`memory_not_tested`, and no curve. b̂_k(A) = |ĉ_k| cos ψ_k (signed, real); ĝ(x) = Σ_{k≤K}
  b̂_k T_k(x/A) on |x| ≤ `x_fraction`·A at `points` abscissae, with pointwise uncertainty (delta method). Field
  `truncation`: `{"status": "not_bounded", "last_orders": [...]}`: the analyser cannot certify T_K without a model;
  A5 applies the reference T_K.
- **`compression`.** G(A) = |ĉ₁(A)|/A normalised by the lowest valid level, `gain_db` per level with interval; the
  1 dB point by monotone cubic (Fritsch–Carlson) interpolation of gain_db against level_db, with status `ok`,
  `not_reached` or `level_dependence_non_monotonic`; DC shift b̂₀(A) − b̂₀(A_min) per level.
- **Units.** `input_peak` and x in input units; b̂_k, ĝ in output units; levels in dB re the declared full scale of
  the stimulus plan (`level_db`).

## 4. `analysis/nonlinear_character.py` (A6)

`METHOD_ID = "nonlinear.character-fit"`, `METHOD_REVISION = 1`.

```python
def fit_clip(sweep: LevelSweep, model: Literal["symmetric", "asymmetric", "one_sided"]) -> ParameterFit
def fit_tanh(sweep: LevelSweep, *, with_bias: bool) -> ParameterFit
def declared_parameter_check(fit: ParameterFit, declared: Mapping[str, float], level: float) -> dict
```

- **Model.** Weighted nonlinear least squares of the N3.2 (clip) and N3.3 (tanh) closed forms, implemented in this
  module, on the measured b̂_k over all valid levels, weights from the `lines.py` covariances. The **model is
  declared by the caller** (from the device declaration); the module does not choose a model. It reports a nested
  F-test of asymmetric against symmetric as evidence only.
- **`ParameterFit` record.** `model`, `parameters` {name: value} (clip: `c_plus`, `c_minus` in input units; tanh:
  `drive` per input unit, `bias` in input units), `covariance`, `standard_errors`, `intervals` {name: [low, high],
  level}, `dof`, `residual_chi2`, `iterations`, `converged`, `nested_test` {statistic, dof, p_value}, `status`.
- **`declared_parameter_check`.** Per parameter: `declared`, `z`, `inside_interval` (at `level`, e.g. 0.999 for
  A6(b)). This is a statistical statement, not a verdict: the evaluation layer classifies (Heritage policy: a
  match is an "intentional DSP characteristic").
- **Errors.** `REFINEMENT_FAILED`, `RANK_DEFICIENT`, `ILL_CONDITIONED`, `LEVEL_SWEEP_INSUFFICIENT`, `BAD_ARGUMENT`
  (unknown model).

## 5. `analysis/antialias_props.py` (A7)

`METHOD_ID = "nonlinear.antialias-properties"`, `METHOD_REVISION = 1`.

```python
def small_signal_response(x: ArrayLike, y: ArrayLike, fs: Rational, frequencies: Sequence[Rational]) -> SmallSignal
def latency(small: SmallSignal) -> dict
def in_band_lines_after_linear(y: ArrayLike, fs: Rational, f0: Rational, max_order: int, small: SmallSignal
                               ) -> HarmonicMeasurement
```

- **`small_signal_response`.** Periodic (coherent) transfer H(f) = Y(f)/X(f) at the requested exact frequencies
  through `lines.measure` on input and output (M2.1 periodic convention), with uncertainty. Record: `frequency_hz`,
  `response` [re, im], `magnitude_db`, `phase_rad`, intervals.
- **`latency`** (C15). Group delay from the phase slope in samples (fractional), with interval; codes
  `LATENCY_MODEL_INVALID`, `LATENCY_AMBIGUOUS`.
- **`in_band_lines_after_linear`.** Harmonic lines of the output referred through the measured linear response; the
  folded residual (orders whose fold lands in band) gets `folded_excluded` and is handed to M2.3 (no distortion
  claim, N5.9).
- **Not in this module.** No ADAA or oversampling model is evaluated here: the comparison with e^{−jπν}cos πν or a
  declared FIR is the evaluation layer's (A7), so the analyser carries no "better/worse" statement (N13).
- **Errors.** `NON_FINITE` (a D-NL-03 output), the `lines.py` codes, `BAD_ARGUMENT`.

## 6. `signals/` additions (A10; later modules)

Specified only as signatures: `coherent_tone_plan(fs, n, cycles)`, `coherent_two_tone_plan(fs, n, cycles1, cycles2,
max_order)` (refuses a plan whose fundamentals collide, `NONLINEAR_PLAN_INFEASIBLE`), and a new
`synchronised_faded_sweep(f1, f2, fs, f1L: int, fade_from_hz, depth=0.0)`; `exponential_sweep` stays unchanged. The
analytic end term of a sampled sweep uses the end time (ns − ½)/fs **only if** CQ-R3-5 is adopted (V1b-R1, plan
"Round 4"); until then the generator records `end_time_convention: "ns/fs (CQ-R3-5 open)"`.

## 7. Criterion → function map

| Criterion | Functions |
|---|---|
| A1, A1(D) | `harmonic_plan`, `measure_harmonics` |
| A2 | `thd` (+ M1 `distortion.harmonic-ls` revision 1 for (b)) |
| A3 | `thd_plus_noise` |
| A4 | `product_plan`, `measure_products` |
| A5 | `level_sweep`, `memory_tests`, `static_curve`, `compression` |
| A6 | `fit_clip`, `fit_tanh`, `declared_parameter_check` |
| A7 | `small_signal_response`, `latency`, `in_band_lines_after_linear` |
| A8 | every function above on the controls (any detection or `memory_detected` is a claim) |
| A10 | records under P1–P4 (profile invariance) |
