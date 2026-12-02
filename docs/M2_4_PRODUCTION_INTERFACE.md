# M2.4 production interface specification: `analysis/resampling.py` and `signals/resamplers.py`

| | |
|---|---|
| Status | **Specification for review. No production code exists** (`src/dsp_lab/analysis/resampling.py` and `src/dsp_lab/signals/resamplers.py` are absent at `aed465a`, recorded in `results/research/m2_4/round4_preregistration_package.json` S6). Implementation needs approval of the pre-registration (`docs/M2_4_PREREGISTRATION.md`, revision 2) and owner authorisation |
| Authority | Checkpoint 18 §4: "Continue preparation of controlled production implementation" |
| Supersedes | the one-line interface list of pre-registration §5 (round 3), which stays as written; this document is the detailed form |
| Contracts | C2 (frequency), C3/C17 (cosine phase, wrapping), C9 (layers), C10 (exactness), C12 (units), C13 (ownership, independence), C15 (time coordinates), C16 (kernels, folding), C18/C19 (uncertainty, lines) |
| Error codes | the new `RESAMPLE_*` codes are **proposed**; only the integration authority adds them to `errors.py` |

## 1. Conventions common to both modules

- **Ratio.** fs_out/fs_in = L/M with gcd(L, M) = 1; a non-reduced pair is refused (`RESAMPLE_RATIO_INVALID`). Declared frequencies and rates are exact rationals (`fractions.Fraction`, or `int`); floats are accepted only where marked and are converted by `Fraction(float)`, never by decimal rounding.
- **Prototype indexing.** Taps h[j] on high-rate indices j0 … j0 + len(h) − 1 at fs_hi = L·fs_in; the converter is y[n] = Σ_k x[k]·h[nM − kL] (C16 normalisation: raw gain L; the factor 1/L appears in the image amplitudes).
- **Time (C15).** Field suffixes `_in_samples`, `_out_samples`, `_high_rate_samples`, `_s`; t = 0 is input sample 0; output sample n sits at input time n·M/L. A delay is positive when the output lags: y(t) = g·x(t − τ). A latency is never a bare number.
- **Phase (C3, C17).** Complex amplitudes c in x(t) = Re{c·e^{j2πft}}; `|c|` peak; phases wrapped to (−π, π]; every record carries `phase_convention = "cosine"`. Lines at 0 Hz and fs/2 are real (C16).
- **Layers (C9).** Both modules produce measurement-layer values only. No verdict, profile or recommendation (Heritage policy) is produced here.
- **Exactness.** Production code carries no exactness class; its accuracy is judged against the references (C13). Every record that depends on a numerical approximation carries the approximation's own bound field (`*_bound`), computed by the production code from its own derivation.

## 2. `dsp_lab/analysis/resampling.py`

**Imports.** May import `numpy`, the standard library, `dsp_lab.analysis.lines`, `.folding`, `.transfer`, `.impulse`, `.spectrum`, `dsp_lab.config`, `dsp_lab.errors`. Must not import `dsp_lab.reference`, `dsp_lab.signals`, `dsp_lab.runner`, or SciPy (except where M2.1 `analysis/transfer.py` already does, used through it). Enforced by `test_reference_independence.py` (existing rule) and a new import-graph test (§5).

**Errors.** `dsp_lab.errors.DspLabError` subclasses with `.code`, raised before any partial record is produced. Precedence (plan R7): input validity > configuration > ratio declaration > plan > reference > model consistency > resolution > statistics.

### 2.1 Ratio declaration

```python
def declare_ratio(fs_in_hz: int | Fraction, fs_out_hz: int | Fraction, *,
                  max_ratio_denominator: int) -> ConverterDeclaration
```
- Returns `ConverterDeclaration(fs_in_hz: Fraction, fs_out_hz: Fraction, L: int, M: int, fs_high_rate_hz: Fraction)` with L/M = fs_out/fs_in reduced.
- Errors: `BAD_SAMPLE_RATE` (not positive or not finite); `RESAMPLE_RATIO_INVALID` (non-rational input, L or M above `max_ratio_denominator`).

### 2.2 Stimulus plan (route B)

```python
def plan_converter_stimulus(decl: ConverterDeclaration, tone_bins: Sequence[int], u: int) -> ConverterPlan
```
- Coherent design N_in = M·u, N_out = L·u. Tone t at input bin c_t (0 ≤ c_t ≤ M·u/2).
- Returns `ConverterPlan(n_in_samples: int, n_out_samples: int, u: int, components: tuple[PlannedComponent, ...], collisions: tuple[tuple[int, ...], ...], self_meetings: tuple[int, ...])`; `PlannedComponent(tone: int, image_index: int, unfolded_bin: int, output_bin: int, conjugated: bool, kind: str)` with kind ∈ {`intended`, `image`, `decimation_alias`, `folded_image`}.
- **Derivation (must differ from the reference):** form the unfolded frequencies f_{t,i} = c_t·fs_in/(M u) + i·fs_in (i = 0 … L − 1; the images of the high-rate domain) as exact rationals and fold each at fs_out with `analysis.folding` (the production fold); collisions by grouping equal folded frequencies. The reference (`multirate.tone_output_bins`, `plan_collisions`) uses the residue rule c + iMu and c₁ ≡ ±c₂ (mod u); the two are compared in tests.
- Errors: `RESAMPLE_PLAN_INFEASIBLE` (u < 2T + 2 and no collision declared intended; a bin outside the record); `BAD_ARGUMENT`.

### 2.3 Prototype recovery (route A)

```python
def recover_prototype(captures: Sequence[np.ndarray], decl: ConverterDeclaration, *,
                      impulse_positions_in_samples: Sequence[Sequence[int]], j0_high_rate_samples: int,
                      taps_len: int) -> PrototypeRecovery
```
- One capture per impulse set (separate captures, or one spaced capture with S ≡ 1 (mod M), S·L ≥ len).
- **Derivation:** polyphase decomposition y[n] = Σ_m x[⌊nM/L⌋ − m]·h[mL + φ_n], φ_n = (nM) mod L (Crochiere–Rabiner). For an impulse at k₀ the production code solves for the tap index from (φ_n, m) per output sample; the reference uses the direct map j = nM − k₀L (`multirate.prototype_index`).
- Returns `PrototypeRecovery(taps: np.ndarray, j0_high_rate_samples: int, phase_coverage: Fraction, residues_covered: tuple[int, ...], status: str)`; status `prototype_recovered` or `prototype_not_recoverable`.
- Errors: `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT` (coverage < `min_phase_coverage_fraction`, i.e. < 1); `CAPTURE_TRUNCATED` (overlapping responses or a response beyond the capture); `LENGTH_MISMATCH`; `NON_FINITE`.

### 2.4 Certified band figures

```python
def band_figures(taps: np.ndarray, bands: Sequence[BandSpec], *, L: int, grid_cells_per_lobe: int,
                 taylor_order: int, refinement_candidates: int) -> tuple[BandFigure, ...]
```
- `BandSpec(name: str, kind: "passband" | "stopband", lo_cycles_per_high_rate_sample: Fraction, hi_…: Fraction)`.
- **Derivation:** FFT-based derivative sums with their own rounding term, Brent refinement of the largest grid extrema; the reference is the direct-sum Taylor–Bernstein enclosure `kernels.certified_power_bound`.
- `BandFigure(name, kind, grid_size, refined_extremum_db, certified_bound_db, gap_db, rounding_term, dc_gain_over_L, status)`; dB re L² for power, status `band_figure_certified`, `band_figure_tone_sampled` or `stopband_upper_bound_only`.
- Errors: `BAD_ARGUMENT` (empty or overlapping bands); `CONFIG_INVALID` (grid below c·len).

### 2.5 Component lines (route B)

```python
def component_lines(capture: np.ndarray, plan: ConverterPlan, decl: ConverterDeclaration, *,
                    settle_out_samples: int, noise_reference: np.ndarray | None,
                    weights: "rectangular" | "hann") -> ComponentLineSet
```
- Measures every planned output bin and every unplanned bin by `analysis.lines` (C19) at the folded frequencies from §2.2.
- Per line: `frequency_hz: Fraction`, `output_bin: int`, `kind`, `contributors: tuple[(tone, image_index), ...]`, `amplitude_complex` (cosine phase, at the C15 origin), `amplitude_abs`, `phase_rad`, `covariance` (2 × 2 sandwich, C19), `nu` (degrees of freedom), `detection_statistic`, `status` (`collision_unresolved`, `not_identifiable`, `below_noise_floor`, `black_box_anomaly`, …), `phase_convention`.
- The record never contains a predicted value or a pass/fail: the comparison with the reference is done by the lab case (§4).
- Errors: `TOO_SHORT`, `LENGTH_MISMATCH` (capture length ≠ settle + N_out), `NON_STATIONARY`, `RANK_DEFICIENT`, `ILL_CONDITIONED`.

### 2.6 Fractional delay, latency, round trips

```python
def fractional_delay_error(transfer: TransferResult, delay_samples: float | Fraction, *,
                           nu_cycles_per_sample: np.ndarray) -> FractionalDelayError
def latency(recovery: PrototypeRecovery | None, lines: ComponentLineSet | None,
            decl: ConverterDeclaration) -> LatencyRecord
def round_trip(h: np.ndarray, g: np.ndarray, L: int, *, h_j0_high_rate_samples: int,
               g_j0_high_rate_samples: int) -> RoundTripResult
```
- `FractionalDelayError(nu_cycles_per_sample, magnitude_error, phase_delay_error_samples, group_delay_error_samples, method)`: from the accepted M2.1 transfer estimate.
- `LatencyRecord(latency_in_samples, latency_out_samples, latency_high_rate_samples, latency_s, latency_bound_s, source: "prototype" | "line_phase", status)`: the four C15 fields always present; status `latency_modulo_period` for periodic data; `LATENCY_AMBIGUOUS` when the line-phase solution is not unique.
- `RoundTripResult(taps, j0_high_rate_samples, linear_phase: bool, delay_in_samples: Fraction, single_tap: bool)`; **derivation:** direct convolution and decimation of the cascade; the reference rule is `multirate.round_trip_linear_phase` (end-gap rule).

### 2.7 Later interfaces (provisional, R5.7–R5.8)

`ratio_estimate(capture, fs_out_hz, *, max_ratio_denominator)` and `time_varying_tracks(capture, decl, *, frame_length_out_samples)`: signatures only; `RESAMPLE_RATIO_UNDETERMINED` is **[open]** (exception or status, plan R18 Q7).

### 2.8 Error codes

| Code | Kind | Raised by | Status |
|---|---|---|---|
| `RESAMPLE_RATIO_INVALID` | exception | 2.1, every function taking L, M | **proposed** (integration authority adds to `errors.py`) |
| `RESAMPLE_PLAN_INFEASIBLE` | exception | 2.2 | proposed |
| `RESAMPLE_PHASE_COVERAGE_INSUFFICIENT` | exception | 2.3 | proposed |
| `RESAMPLE_RATIO_UNDETERMINED` | exception or status **[open]** | 2.7 | proposed |
| `BAD_SAMPLE_RATE`, `BAD_ARGUMENT`, `CONFIG_INVALID`, `NON_FINITE`, `LENGTH_MISMATCH`, `TOO_SHORT`, `CAPTURE_TRUNCATED`, `NON_STATIONARY`, `RANK_DEFICIENT`, `ILL_CONDITIONED`, `LATENCY_AMBIGUOUS` | exception | as above | existing in `errors.py` at `25efbcf` |
| `REFERENCE_NOT_CONVERGED` | case ERROR | runner only (§4), never `analysis` | shared code (`reference/convergence.py`) |

## 3. `dsp_lab/signals/resamplers.py`

**Origin.** Created by moving `tests/analytic/m2_4_mock_converters.py` (round 4) into `src/dsp_lab/signals/resamplers.py` and retargeting `tests/analytic/test_m2_4_mock_converter_fixtures.py` to it: the bitwise-identity test against the frozen round-3 templates (9 cases) must still pass. The fixture module stays in place until the move is approved, so the round-3 evidence keeps its own copy.

**Imports.** `numpy`, `math`, `fractions`, `typing` only. No FFT, no SciPy, no `dsp_lab.analysis`, `dsp_lab.reference` or `dsp_lab.runner` (fixture test `test_fixture_module_imports_only_numpy_and_the_standard_library`, to be retargeted).

### 3.1 Correct converters (templates; `SPEC` gives equation, summation order, arithmetic and a-priori bound)

```python
def tone_input(n_in: int, tones: list[tuple[int, float, float]]) -> np.ndarray          # (bin, amplitude, phase_rad)
def mock_fd(x: np.ndarray, h: np.ndarray) -> np.ndarray                                  # circular FIR, L = M = 1
def mock_polyphase(x: np.ndarray, h: np.ndarray, j0: int, L: int, M: int, n_out: int) -> np.ndarray
def mock_playback(x: np.ndarray, kernel: Callable[[Fraction], Fraction], support: int, P: int, Q: int,
                  n_out: int) -> np.ndarray                                              # rho = P/Q; L = Q, M = P
def linear_exact(t: Fraction) -> Fraction
def keys_exact(t: Fraction, a: Fraction) -> Fraction
def device_rounding_bound(template: str, taps: np.ndarray, L: int, j0: int, tones) -> float   # eps_meas part
```
- Periodic steady state (x[k] means x[k mod N]); time origin C15; float64 direct sums in the stated order.

### 3.2 Defective converters (each a named mutation of a template; plan R4)

| ID | Function (proposed) | Defect | Expected exposure (reference) |
|---|---|---|---|
| N01 | `mock_zero_stuff(x, L)` | no anti-imaging filter | every image at A/L, exact |
| N02 | `mock_round_trip_integer_compensation(x, h, g, L)` | dry/wet compensation rounded to whole samples | alignment error ½ sample; null residual \|1 − e^{−jω/2}\| |
| N03 | `mock_polyphase_n03_branch_order_reversed(...)` (**written**, round 4) | branches in the wrong order | per-line `fail` (`test_n03_branch_order_defect_is_rejected_per_line`) |
| N04 | `mock_polyphase_gain(x, h, j0, L, M, n_out, gain)` | 1/L or L missing | ±20 log₁₀ L dB |
| N05 | `mock_decimate_no_filter(x, M)` | no anti-alias filter | aliases at full level |
| N06 | `mock_polyphase` with one tap × (1 + δ) | perturbed tap | certified stopband of the perturbed taps |
| N07 | `mock_thiran(x, N, D)` with D < N − 1 (exact rational) | unstable all-pass | `thiran_is_stable` = False (exact) → `NON_FINITE` or stability flag |
| N08 | `mock_farrow(x, delays, N, coefficient_error)` | one wrong coefficient | FD error against REF-FARROW |
| N09 | `mock_polyphase_fixed_point(..., bits)` | internal rounding | `black_box_anomaly` |
| N10 | `mock_playback_jitter(..., weyl_step, amplitude)` | read-position jitter (Weyl sequence, no seed) | `time_variance_exceeds_frame` |
| N11 | `mock_drop_samples(y, every)` | length inconsistent with L/M | `LENGTH_MISMATCH` |

### 3.3 Heritage fixtures (H01–H05)

Documented models supplied or approved by the owner (plan R13); no historical hardware claim. Signatures follow `mock_playback` with the declared kernel (`hold`, `drop_sample`, `linear`) and, for H05, a declared bit depth.

## 4. Lab cases and runner (informative; integration authority)

- Expected values come from `reference.kernels`, `reference.multirate`, `reference.folding`. A `ReferenceNotConverged` (`.code` = `REFERENCE_NOT_CONVERGED`) makes the case ERROR, never PASS.
- Per-line comparison: `multirate.per_line_check(c_meas, c_pred, eps_rel=…, eps_abs_reference=…, eps_abs_measurement=…)`, statuses `pass`, `reference_limited`, `fail` (pre-registration R2-1). `reference_limited` lines are counted and reported, never counted as PASS.

## 5. Tests to accompany the production code

1. Import graph: `analysis/resampling.py` imports nothing from `reference`, `signals`, `runner`; `signals/resamplers.py` imports only NumPy and the standard library and never calls an FFT.
2. Bitwise identity of `signals/resamplers.py` with the round-3 templates (retargeted fixture test).
3. Route A against `multirate.recover_prototype` and `prototype_index` (bitwise on direct-sum mocks); route B plan against `tone_output_bins` and `plan_collisions` (exact equality); certificate against `certified_power_bound` (mutual enclosure); latency against `latency_record` (exact).
4. The production-time mutants of `docs/M2_4_PREREGISTRATION.md` R2-C2…C10, each with a named test.

## 6. Open questions

- `RESAMPLE_RATIO_UNDETERMINED`: exception or status (R18 Q7).
- Whether `ComponentLineSet` should carry `reference_limited` counts (it cannot compute them without the reference: proposed answer *no*, the lab case adds them).
- Device-side a-priori bounds for float32 devices (plan open item): `device_rounding_bound` covers float64 direct sums only.
