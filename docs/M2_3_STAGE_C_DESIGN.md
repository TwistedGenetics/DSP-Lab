# M2.3 Stage C: aliasing identification (oscillators) and LIM-101 enforcement: design

Checkpoint 18 §2 authorises a controlled Stage C. This document is committed **before** the implementation. It is
the normative definition for `analysis/aliasing.py` (revision 1), `runner/line_gate.py` (revision 1) and
`runner/aliasing_entry.py`.

Stage C is R15 step 3 of the M2.3 plan (capability A, oscillators). It builds on:
- Stage A, the exact folding;
- Stage B, the line measurement (C19), unchanged.

Configuration 8.0.0 stays a candidate, and its `lines` settings are used as they are. The Stage C constants below are
method and gate constants recorded in every result. They are **provisional**; R15 step 10 moves them into a
configuration candidate. No statistical acceptance is claimed in this stage: calibration, freeze and held-out runs are
R15 step 11, after pre-registration.

## 1. Inputs

- **Capture:** x (N samples) at an exact rational fs. Optionally a noise-only reference capture.
- **Declared device model (§7 of the plan):** a finite list of real components (`folding.Component`). Each has an
  exact unfolded frequency f ≥ 0, a cosine-phase complex amplitude c (C3) and an origin label (for example
  `harmonic 7`).
  - The analyser never derives the model itself; it comes from the caller.
  - In lab cases it comes from an independent reference: `reference/series.py` or `reference/folding.py`.
- **Probes (optional):** exact frequencies in [0, fs/2] to be measured although nothing is predicted there. Used for
  black-box anomalies and for the static-spur exclusion of §5.

## 2. Plan (exact)

`folding.lines` folds every component (C2) and groups coincident observed frequencies with coherent summation (C16).
Each contribution then gets a **role**:

| Role | Condition on the unfolded frequency f |
|---|---|
| intended | f < fs/2 (m = 0, r ≥ 0) |
| alias | f > fs/2 (folded: m ≥ 1, or reflected about fs/2) |
| edge | f = fs/2 exactly, or a folded component observed at 0 Hz or fs/2: the fold direction is undefined (plan §2.3) |

A line's role is the set of its contributions' roles. A probe frequency that coincides with a predicted line is an
error (`BAD_ARGUMENT`).

## 3. Measurement

Stage B `lines.measure` runs at every distinct observed frequency of the plan, plus every probe, in one fit.
`RANK_DEFICIENT`, `ILL_CONDITIONED`, `INSUFFICIENT_OBSERVATIONS` and `CONFIG_INVALID` propagate unchanged.

## 4. Per-line characterisation (`analysis/aliasing.py`, no verdict)

**Model consistency.** For each predicted line i, with θ_pred the coherent sum written as (a, b), or a real value at
DC and Nyquist:

D_i = (θ̂_i − θ_pred,i)ᵀ Σ_ii⁻¹ (θ̂_i − θ_pred,i) / k_i, tested against F(k_i, ν),

with α_consistency = `CONSISTENCY_ALPHA` / M (Bonferroni over the M predicted lines; `CONSISTENCY_ALPHA` = 0.01,
provisional). The line is *consistent* when p ≥ α.

**Status**, the first matching row:

| Status | Condition |
|---|---|
| `not_identifiable` | the line is `not_separately_resolvable` (C19); or its role includes `edge` |
| `collision_unresolved` | more than one contribution, of any roles. The coherent sum may still be consistent, but no contribution is attributed |
| `below_noise_floor` | single contribution, not detected (C19 F test). **Not "absent"** (§6) |
| `model_consistent` | single contribution, detected, consistent |
| `model_inconsistent` | single contribution, detected, inconsistent: the declared model does not explain the level. No alias claim |
| probe, `black_box_anomaly` | probe line detected: an unexplained line at f. **No claim of aliasing** |
| probe, `below_noise_floor` | probe line not detected |

The raw characterisation is labelled `ungated`. It states no claim; claims exist only after the gate (§6).

## 5. Sweep (fold-origin attribution)

`aliasing.sweep(records)` takes **gated** results of the same declared model family at two or more fundamentals.

An origin label (for example `harmonic 7`) is attributed (`fold_origin_attribution`) only if all of these hold:
1. In every condition it is the single contribution of a line whose gated status is `model_consistent`.
2. Its fold zone m and direction sign r are the same in every condition. The observed frequencies then satisfy
   Δf_a / Δf0 = k·sign(r) exactly; this is checked.
3. The fundamentals are distinct.
4. **Static-spur exclusion:** in each condition, a probe at every *other* condition's observed frequency of that origin
   was measured and is not detected, unless the frequency is occupied by a predicted line of that condition. A line
   that does not move with f0 is never attributed.

Otherwise the origin is listed as not attributed, with its reasons. This is the plan §7 level "fold-origin
attribution": model-informed, no other candidate within the resolution (single contribution, resolved), and the sweep
confirms the fold.

## 6. LIM-101 enforcement (`runner/line_gate.py`, gate revision 1)

`line_gate.evaluate(measurement, noise=None)` returns conditions and, for every line, the status of three claims:
- `presence`;
- `amplitude_interval`;
- `non_detection` (the statement "not detected; detection limit A₉₀").

**Withheld is never absence:** a withheld claim states nothing about the line.

| Condition | When | Effect |
|---|---|---|
| `UNRESOLVED_COMPONENT` | line `not_separately_resolvable` | every claim withheld for that line |
| `NOISE_MODEL_UNVERIFIED` | no noise reference (white noise assumed, not checked) | `non_detection` withheld for every line; intervals and detection *conditional on white noise* |
| `COLOURED_NOISE_AT_LINE` | noise reference given, and the local-to-mean PSD ratio at the line differs from 1 (two-sided test, α = 0.001/M; §6.1) | every claim withheld for that line |
| `RESIDUAL_DOF_INSUFFICIENT` | residual noise source and N − 2p < 50 (round-3 decision) | every claim withheld for every line |
| `SHORT_RECORD` | noise dof ν < 50 (any source) | `amplitude_interval` and `non_detection` withheld for every line |
| `DOF_APPROXIMATE` | residual noise source with hann weighting (θ̂ and r dependent) | intervals and detection labelled *approximate*; nothing withheld |
| `LOW_SNR` | \|ĉ\|/u < 3 (delta method invalid; configuration `low_snr_ratio`) | `amplitude_interval` withheld for that line |
| `UNMODELLED_CONTENT` | model check flags unmodelled content (C19) | `non_detection` withheld for every line; intervals labelled *model incomplete* |

**Non-detection.** A permitted non-detection reports the worst-phase detection limit A₉₀: the amplitude whose
detection probability is 0.9 at the line's α, from the non-central F(k, ν, λ). For a two-coefficient line,
λ = A² / λ_max(Σ_ii); for a real line, λ = a² / Σ_ii. It never reports absence.

### 6.1 Coloured-noise test

- **Estimate.** Welch averages of the noise reference over non-overlapping rectangular segments of length
  L = 2^⌊log₂(N_ref/16)⌋, capped at 1024, with ±B bins around the line (B = 4). The pooled local estimate has 2·S·(2B+1)
  degrees of freedom (S segments; DC and Nyquist bins count one). It is compared with the mean over all interior bins.
- **Test.** Under white noise the ratio is F-distributed with (dof_local, dof_mean) degrees of freedom. A two-sided
  p < 0.001/M flags the line.
- **Power.** The test detects colour that varies over the 2B + 1 bins around the line. Colour narrower than that
  bandwidth, (2B + 1)·fs/L, is averaged out. This is a documented limitation and stays part of LIM-101.

## 7. Gated result and aggregates (`runner/aliasing_entry.py`)

`aliasing_entry.identify(...)` runs the analysis, then the gate, and maps each line's status:

| Raw status | Gated status |
|---|---|
| `model_consistent`, `model_inconsistent` | kept only if `presence` and `amplitude_interval` are permitted (the consistency test uses Σ); otherwise `withheld` |
| `below_noise_floor` | kept only if `non_detection` is permitted (with A₉₀); otherwise `withheld` |
| `black_box_anomaly` | kept only if `presence` is permitted; otherwise `withheld` |
| `collision_unresolved`, `not_identifiable` | unchanged; never a claim |

Aggregates use only lines whose amplitude claim is permitted, and list every excluded line explicitly:
- **Identified alias power:** Σ \|ĉ\|²/2 over alias-only lines (`model_consistent` single alias, or alias-only
  collisions).
- **Intended power:** Σ \|ĉ\|²/2 over intended-only lines.
- **Alias-to-signal ratio:** in dB, over the full band and below a declared frequency.
- **Worst identified alias.**

## 8. Reference-based spectral error (naive oscillators, coherent f0)

`aliasing.spectral_error(x, fs, f0, intended, …)` covers a coherent fundamental f0 = (p/q)·fs, where the sampled
output is q-periodic.
- **Lines:** every line j·fs/q collects infinitely many harmonics, so all lines are collisions and no contribution can
  be attributed.
- **Measure:** E_j = ĉ_j − c_intended,j at every line j·fs/q in [0, fs/2], where c_intended is the declared
  band-limited intended signal (zero on lines with no intended harmonic).
- **Report:** Σ\|E\|²/2 (the alias error power) and its ratio to the intended power. This is the plan §7 level
  "reference-based spectral error"; it attributes no line.
- **Expected values in tests:** from `reference/series.py` (exact sampled periods, C14 half-jump convention).

## 9. Error codes and precedence

- **Reused:** `BAD_ARGUMENT`, `NON_FINITE`, `TOO_SHORT`, `RANK_DEFICIENT`, `ILL_CONDITIONED`,
  `INSUFFICIENT_OBSERVATIONS`, `CONFIG_INVALID`.
- **Precedence:** input validity > configuration > plan > resolution > statistics (R7).
- **Plan R7 codes deferred:** `ALIAS_PLAN_INFEASIBLE`, `ALIAS_REFERENCE_NOT_CONVERGED` and
  `ALIAS_RESOLUTION_INSUFFICIENT` are not needed by revision 1. Resolution failures are `RANK_DEFICIENT` /
  `ILL_CONDITIONED` (C19).

## 10. Acceptance in this stage (analytic; no statistics claimed)

- **C-1** Plan roles and collisions are exact against an independent fold (`reference/folding.zone_fold`).
- **C-2** Noise-free over-extended additive sawtooth: every single-contribution line is `model_consistent`.
  Collisions are `collision_unresolved`, with 0 attributions. Measured amplitudes match the reference within the C19
  numerical tolerance.
- **C-3** Sweep at three fundamentals: the chosen alias harmonics are attributed. A static spur at a fixed frequency is
  never attributed and is reported as `black_box_anomaly`.
- **C-4** Negative controls report no alias claim:
  - noise only (with the model declared);
  - a band-limited additive sawtooth with probes at would-be alias frequencies (`below_noise_floor` with A₉₀, never
    "absent");
  - a non-coherent sine (leakage only).
- **C-5** LIM-101: coloured noise, an unresolved pair, too few residual dof, a short record and low SNR each withhold
  exactly the claims of §6. Withheld lines never appear as absent or as alias power.
- **C-6** Naive sawtooth at coherent f0: E_j and the alias error power equal the exact reference within numerical
  tolerance.
- **C-7** Mutation exposure (each detected by a named test):
  1. contributions not conjugated on reflection;
  2. collisions treated as single;
  3. consistency test skipped;
  4. no Bonferroni in the consistency test;
  5. withheld reported as absent;
  6. static-spur probe ignored in the sweep;
  7. coloured-noise test disabled;
  8. residual-dof rule disabled;
  9. low-SNR interval not withheld.

The statistical properties (false attribution rate, consistency-test size, A₉₀ calibration, coloured-noise test size
and power) are deferred to a pre-registered study (R15 step 11). They are not claimed here.

## Amendment 1 (2026-12-02, during implementation, before any statistical evaluation)

These changes were found while the analytic tests were being written. No statistical evaluation exists for Stage C.

1. **Static-spur exclusion (§5, item 4).**
   - *Finding.* Item 3 requires model consistency in every condition at that condition's own predicted frequency. A
     line that does not move with f0 therefore fails item 3 already. The probes at the other conditions' frequencies
     can never be the deciding evidence, so a mutation test of "probe ignored" has no deciding case.
   - *Kept.* The probes are still measured and still block attribution if they detect something; they are
     supplementary evidence.
   - *Added.* `identify_sweep(..., probes=...)` measures caller-given frequencies in every condition. A suspected
     static spur is then modelled and reported as `black_box_anomaly`, as in C-3.
   - *Recorded behaviour.* Without such a probe, an unmodelled spur makes the C19 model check flag
     `UNMODELLED_CONTENT`. That withholds every non-detection claim, so nothing is attributed. This is conservative:
     it never produces a false attribution (C-3 second test).
   - *Mutation 6 replaced.* It is now "attribution with fewer than two distinct fundamentals" (the same f0 twice).
     Distinctness is checked by `_distinct_fundamentals`.
2. **Mutation 3 (consistency skipped).** It is applied through the helper `analysis.aliasing._consistency_p`. Patching
   SciPy's F distribution globally would also disable the C19 detection test, and the mutation would then not be the
   one specified.
3. **Gated output.** Every line with a permitted amplitude claim also carries its measured value (complex, or a
   signed real value) and `u_amplitude`, so that the lab cases can compare it with the reference.

