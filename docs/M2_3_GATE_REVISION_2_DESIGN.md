# M2.3 line-claim gate, revision 2: design

**Authority.** Checkpoint 19, §4 "Measurement validity and uncertainty"
(`docs/governance/reviews/2026-12-02_19_ENGINEERING_DIRECTION_ACCELERATED_PARALLEL_DEVELOPMENT.txt`): continue gate
revision 2; address LIM-101, LIM-104, coloured-noise covariance, effective degrees of freedom, short records, low-SNR
amplitude and phase, overlapping and unmodelled neighbouring components, detection sensitivity and interval validity.

**Status of this note.** Committed before any revision-2 code. Branch `work/line-gate-r2b` from `bf8bf42`.
Revision 2 is a proposal for the integration authority. Configuration 8.0.0 stays a candidate. No contract, register,
configuration, analysis or reference module is edited, and no lab case is added.

**Evidence used.** Only evidence already committed in this repository:

| Short name | Source |
|---|---|
| R4-L | `docs/M2_6_IMPLEMENTATION_PLAN.md` §4.4 L; `results/research/m2_6/round4_statistics.json`, `L_low_snr_coverage` |
| R4-V | same plan §4.4 V; JSON `V_effective_dof` |
| R4-D | same plan §4.4 D (D-1, D-3); JSON `D_detection` |
| R4-C | same plan §4.4 C; JSON `C_coloured_noise` |
| R4-R | same plan §4.5, proposed restrictions R1–R7 |
| G1 | `docs/M2_3_STAGE_C_DESIGN.md` §6 and §6.1 (gate revision 1; contract C20) |

Round 4 is exploratory research, not pre-registered evidence. Revision 2 uses it only to **restrict** claims, never
to permit a claim that revision 1 withholds. No new statistical experiment is run and no seed root is consumed. The
only new numbers are deterministic properties of the two weighting sequences (§3.1), which the tests recompute.

## 1. Hard rules

1. A withheld, not-assessed or undetected measurement is never evidence of absence. No revision-2 output states
   that a component is absent.
2. An unexplained spectral component is never classified as aliasing by the gate. Revision 2 says "unmodelled
   neighbouring component suspected", and nothing about its origin.
3. No existing threshold is weakened. Every revision-2 claim status is **at least as restrictive** as the
   revision-1 status of the same claim. This is built into the construction (§5) and tested.
4. Revision 1 stays available and unchanged. `evaluate(m, noise=...)` keeps its signature and its default
   (`revision=1`), and returns the same record as before. Revision 2 is `evaluate(m, noise=..., revision=2)`.

## 2. Claims and status vocabulary

Revision 1 decides three claims per line: `presence`, `amplitude_interval`, `non_detection`. Revision 2 adds a
fourth, `phase_interval`. Revision 1 makes no phase claim at all (LIM-104 mitigation: "the Stage C gate claims no
phase interval").

Statuses are those of C20 (`permitted`, `conditional`, `approximate`, `withheld`, `not_applicable`), plus one new
status used only for `non_detection`:

- **`not_assessed`**: the line was not detected, but no detection limit can be computed. The statement is "not
  assessed (no statement about presence or absence)". It is never reported as "not detected", and never as absent.

Order of restrictiveness: permitted < approximate < conditional < withheld (revision 1's order, unchanged).

## 3. Restrictions added or tightened

### 3.1 Overlapping components: separation relative to the main lobe (new; item c)

**Window in use.** C19 has two weightings: rectangular w = 1 and hann w_n = sin²(π(n + ½)/N). The estimator is
θ̂ = (XᵀWX)⁻¹XᵀWx. The coupling between two lines Δ bins apart, in XᵀWX and in XᵀW applied to a mis-modelled
neighbour, is the transform W(Δ) = Σ w_n e^(−j2πΔn/N) of the weights.

**Main-lobe half-width H_w** = the first zero of |W(Δ)|, in bins of fs/N:

| Weighting | W(Δ) | H_w (bins) | Largest \|W(Δ)\|/W(0) for Δ ≥ H_w | Largest noise correlation for Δ ≥ H_w |
|---|---|---|---|---|
| rectangular | Dirichlet kernel, zeros at integer Δ | 1 | 0.217 (−13.3 dB) | 0.217 |
| hann | terms at 0 and ±1 bin, zeros at integer Δ ≥ 2 | 2 | 0.0267 (−31.5 dB) | 1/6 = 0.167 (at Δ = 2) |

The noise correlation of two estimates follows the transform of w² (the sandwich covariance), whose first zero for
hann is at 3 bins. At Δ = 2 it is (1/16)/(3/8) = 1/6. The tests recompute H_w and these bounds from
`lines.weights`; an unknown weighting has no H_w.

**Rule (`OVERLAPPING_COMPONENTS`).** With exact rational arithmetic, two modelled lines overlap when
|f_i − f_j|·N/fs < H_w (strict). An interior line also overlaps its own image when 2·min(f, fs/2 − f)·N/fs < H_w
(the regressors of a real sinusoid contain the component at −f, and at fs − f). Every claim of an overlapping line is
withheld.

**Why inside the main lobe.**
- R4-D D-1: the canonical correlation is 0.5 at 0.606 (rectangular) and 0.778 (hann) bins. Detection power falls by
  1 − ρ² (1.2 dB at ρ = 0.5, 7.2 dB at 0.9). Revision 1 withholds only ρ > 0.9 (0.25 to 0.32 bins).
- R4-D D-1, frequency error of the modelled neighbour: at ρ ≥ 0.5 an error of 0.01 bin with a 40 dB neighbour gives a
  false-alarm rate of 0.021–0.033 (hann) or 0.07–0.11 (rectangular) against a nominal 0.005. The rates "are already
  present at ρ = 0.5". No committed evidence shows where between 0.78 bins and H_w they become harmless, so the
  whole main lobe is withheld.
- Outside the main lobe the coupling is bounded by the side lobes in the table: the power loss is at most
  −10·log₁₀(1 − 0.217²) = 0.21 dB (rectangular) and 0.12 dB (hann).

**Not covered.** A neighbour's frequency error for lines beyond H_w is not bounded by this rule (side-lobe leakage of
a strong mis-modelled line; R4-R R5 needs a declared ε and level q). It stays part of LIM-101.

**`WINDOW_NOT_CHARACTERISED`.** If the weighting has no H_w in the table, every claim of every line is withheld.

### 3.2 Unmodelled neighbouring component: local residual check (new; item c)

**Why.** R4-D D-3: one unmodelled neighbour makes the false-alarm rate of an absent line reach 0.88 (hann, 1 bin,
20 dB) and 1.0 (40 dB, 1 bin). Revision 1 has only the global model check (`UNMODELLED_CONTENT`), which needs a
noise reference and withholds only `non_detection`.

**Check.** The gate applies revision 1's local-to-mean statistic (G1 §6.1, `colour_test`: Welch segments, ±4 segment
bins, F law, α = 0.001/M two-sided) to the **residual** of the fit, at every modelled line. No new constant.
- **`UNMODELLED_NEIGHBOUR_SUSPECTED`**: the local residual PSD is in excess (ratio > 1, p < α). Every claim of that
  line is withheld. The detail says "unmodelled neighbouring component or locally coloured noise suspected; origin
  not classified". It never says aliasing.
- **`NEIGHBOUR_CHECK_NOT_ASSESSED`**: the record is too short for the statistic (fewer than 16 segments of 32
  samples: N < 512). Presence, both intervals and non-detection become *conditional* ("conditional on no unmodelled
  neighbouring component").
- A local deficit is not flagged here: the fit itself removes 2 of the 2·S·9 local degrees of freedom per line.

**Reach and limits.** The local band is ±4 segment bins, at least ±64 record bins for N ≥ 512. R4-D D-3 (N = 256):
with hann the false-alarm rate is back to ≤ 1.4α from 2, 4 and 8 bins at 20, 40 and 60 dB, inside the band. With
rectangular weights a 40 dB neighbour still gives 0.26 at 16 bins and more beyond; a neighbour outside the band is
left to the global model check. A passed check is **not** evidence that no neighbour exists: its power is not
calibrated (same deferral as G1 §10). The declared worst-case content rule of R4-R R6 is not implemented (§6).

### 3.3 Phase interval and LIM-104 (new claim; item a)

`lines.py` reports `u_phase_rad` (delta method). The claim is "phase ± t_ν·u_phase is a 95 % interval".

- **`PHASE_LOW_SNR`.** Withheld when ρ̂_φ = |ĉ|/√λ_max(Σ_ii) < **5.5**. R4-L: the delta phase interval covers
  0.5934, 0.8270, 0.9110, 0.9334 and 0.9441 at ρ = 0, 1, 2, 3 and 5, and is within 0.95 ± 0.005 from ρ = 5.44
  (5.45 on the committed 0.05 grid); `PHASE_DELTA_MIN_SNR` = 5.5 (JSON `phase_delta_min_snr_constant`). The ratio
  uses the largest eigenvalue, as `reference.estimators.phase_ci` does. The gate holds its own constant; a test
  compares it with the reference constant and the JSON.
- **`PHASE_COVERAGE_NOT_SHOWN`.** Withheld when the anisotropy λ_max/λ_min − 1 of Σ_ii exceeds 10⁻³. The coverage
  was computed for an isotropic block only; 10⁻³ is the committed flag ("no evidence supports loosening it", R4-L).
- **Best status: `approximate`.** The coverage was shown for a known noise level and the true ρ. The gate sees an
  estimated σ (t_ν) and ρ̂. For the amplitude interval R4-L shows the same threshold for ν = 100, 50 and 20 as for a
  known σ; there is no such committed number for phase. A phase claim is therefore never `permitted`; its qualifier
  names this.
- DC and Nyquist lines have no phase: `not_applicable`.
- Otherwise the phase claim follows the amplitude interval's status for every other condition.
- **Amplitude intervals are unaffected**: `LOW_SNR` stays at |ĉ|/u < 3 (`low_snr_ratio`; R4-L: valid from 2.9).

### 3.4 Short records and effective degrees of freedom (item b)

Minimum conditions, each from committed evidence; otherwise withheld:

| Condition | Minimum | Evidence | Revision 2 |
|---|---|---|---|
| Residual σ̂ (`RESIDUAL_DOF_INSUFFICIENT`) | N − 2p ≥ 50 | R4-V: exact coverage error at 50 with hann ≤ +0.0031 (t) and ≤ +0.0052 (F), all conservative; rectangular exact. The rule is on N − 2p, not N (R4-R R4) | unchanged; now cited to exact numbers instead of a tested point |
| Noise dof (`SHORT_RECORD`) | ν ≥ 50 | G1; R4-L: the delta amplitude threshold is the same for ν = 20, 50, 100 | unchanged; also withholds the phase interval |
| Model check with a noise reference (**new** `MODEL_CHECK_UNSUPPORTED`) | N − 2p ≥ 50 | The check compares the residual variance (Satterthwaite ν) with the reference. R4-V covers that law from N − 2p = 50 (CDF error ≤ 2 × 10⁻³) | below 50, `non_detection` is withheld and intervals are labelled "model check not supported": unmodelled content cannot be excluded |
| Local residual check (§3.2) | N ≥ 512 | G1 §6.1 segment rule (provisional constants) | below 512, claims are conditional |

**Not relaxed.** R4-R R3 would allow 20 ≤ N − 2p < 50 with a documented conservative error (≤ +0.011, hann), and
R4-V shows rectangular weights exact for any N − p ≥ 1. Both would loosen revision 1; they are left to the
integration authority (§6).

**Evidence range.** R4-V covers p ≤ 15. For larger p with hann and a residual σ̂ the result is an extrapolation; it
keeps revision 1's `DOF_APPROXIMATE` label.

### 3.5 Detection sensitivity (item d)

- Every "not detected" statement carries its detection limit A₉₀ (worst phase, Pd = 0.9 at the line's α; non-central
  F(k, ν); G1 §6), with α, Pd and ν. The limit comes from the line's marginal covariance block, so it already includes
  the 1/(1 − ρ²) loss from modelled neighbours (R4-D D-1).
- **`DETECTION_LIMIT_NOT_COMPUTABLE`**: if the limit is missing, non-finite or not positive, the status is
  `not_assessed`. The line is not reported as "not detected".
- A withheld non-detection carries no statement and no limit.
- The output is checked before it is returned: a statement without a positive finite limit, or any statement on a
  withheld or not-assessed claim, raises an error instead of being returned.
- The calibration of A₉₀ stays deferred (G1 §10); the limit is valid only under the stated white-noise model.

### 3.6 Coloured noise (item e)

Revision 1's behaviour is kept: `NOISE_MODEL_UNVERIFIED` without a usable reference, `COLOURED_NOISE_AT_LINE` from
the local-to-mean test. R4-C supports a per-line covariance from a same-estimator segment reference (R4-R R2), but
`lines.py` revision 1 does not compute one, and this task does not change `lines.py`. The gate therefore cannot
validate any claim under coloured noise: it still withholds. The residual check of §3.2 adds one case: without a
reference, a local excess in the residual now withholds that line, where revision 1 left it conditional.

## 4. What revision 2 can validate, and what stays withheld

**Newly stated (was not claimed at all):** the delta phase interval, as `approximate` at best, for a resolved,
non-overlapping interior line with ρ̂_φ ≥ 5.5, anisotropy ≤ 10⁻³, ν ≥ 50 and no withholding condition.

**Still withheld (no committed evidence or no implementation):**
- phase intervals below 5.5 (the arcsin interval, valid from 1.1, needs a later `lines.py` revision);
- amplitude intervals below |ĉ|/u = 3 (the Rice inversion is not in `lines.py`);
- every claim under coloured noise at the line;
- residual-based claims with N − 2p < 50; intervals and non-detection with ν < 50;
- lines inside one another's main lobe, including those revision 1 permits at ρ ≤ 0.9;
- lines with a local residual excess;
- non-detection without a verified noise model, with unmodelled content, or without a computable limit.

Revision 2 permits nothing that revision 1 withholds.

## 5. Construction and interface

- `evaluate(m, *, noise=None, revision=1)`. Revision 1 runs the existing code and returns the existing record.
- Revision 2 first computes the revision-1 record, then adds its conditions. Each claim's status is the more
  restrictive of the revision-1 status and the new restrictions, so hard rule 3 holds by construction.
- Output: the revision-1 keys with `gate.revision` = 2, and in addition `phase_interval` per claim, `separation`
  (H_w and every overlapping pair with its spacing), `residual_check`, `record` (N, p, N − 2p, ν and the minimums)
  and `rules`.
- Code: `src/dsp_lab/runner/line_gate.py` only.

**Change needed in `runner/aliasing_entry.py` (not made here; integration authority).**
1. Call `G.evaluate(rec.measurement, noise=noise, revision=2)` behind an explicit argument or configuration key.
2. `_gated_status` tests `== G.WITHHELD`. With revision 2 a `below_noise_floor` line must be kept only when
   `non_detection` is `permitted` or `conditional` **and** carries a limit; `not_assessed` must map to a gated status
   that is not `below_noise_floor`.
3. Report the phase claim next to the amplitude claim; no aggregate uses phase.
4. New lab cases and a `validate-lab` run for the revision-2 path; existing cases stay on revision 1.

## 6. Open questions for the integration authority (design stage)

1. Phase threshold on ρ̂ rather than the true ρ: selection at ρ̂ ≥ 5.5 admits lines whose true ρ is lower. A
   pre-registered deterministic computation (coverage with estimated σ, conditional on ρ̂ ≥ 5.5) could upgrade
   `approximate` to `permitted` or move the threshold.
2. Separation threshold: H_w (first zero of W) or the first zero of the w² transform (3 bins for hann), which removes
   the 1/6 noise correlation at 2 bins.
3. R4-R R3 relaxations (20 ≤ N − 2p < 50 flagged; rectangular exact) and R6 (declared worst-case unmodelled content
   (d, q) with the bias budget) are not implemented.
4. Should a local residual **deficit** be reported as a separate condition?

## 7. Status (after implementation; sections 1 to 6 were committed first, in `cfbfd8e`, and are unchanged)

**Implemented** (`src/dsp_lab/runner/line_gate.py`, commit `9390729`; tests in
`tests/analytic/test_line_gate_revision_2.py`, commit `a84f628`):

| Item | Code | Boundary tested |
|---|---|---|
| Revision switch | `evaluate(m, noise=..., revision=1 \| 2)`; default 1 | default equals revision 1; the revision-1 body and helpers hash to the `bf8bf42` text |
| Phase interval (LIM-104) | `PHASE_LOW_SNR`, `PHASE_COVERAGE_NOT_SHOWN`; best status `approximate` | ρ̂_φ = 5.5(1 ± 10⁻⁹); anisotropy 10⁻³(1 ± 10⁻⁶) |
| Main-lobe separation | `OVERLAPPING_COMPONENTS`, `WINDOW_NOT_CHARACTERISED` | spacing H_w − 0.001, H_w, H_w + 0.001 bins, both weightings; own image at 2b = 1.998 and 2 bins, at DC and Nyquist |
| Unmodelled neighbour | `UNMODELLED_NEIGHBOUR_SUSPECTED`, `NEIGHBOUR_CHECK_NOT_ASSESSED` | p-value at α; with and without a neighbour; N = 511 and 512 |
| Model-check margin | `MODEL_CHECK_UNSUPPORTED` | N − 2p = 49 and 50 |
| Noise dof (kept) | `SHORT_RECORD`, now also for phase | ν = 49.999 and 50 |
| Detection limit | limit with α, Pd, ν on every "not detected"; `DETECTION_LIMIT_NOT_COMPUTABLE` → `not_assessed`; `check_output_r2` | limit None, 0, ∞, NaN, negative |

**Details fixed during implementation** (no rule changed):
- A residual that is identically zero is not tested (nothing to test); it raises no flag.
- A degenerate covariance block (λ_min ≤ 0) counts as anisotropic: the phase interval is withheld.

**Observed on the fixtures** (deterministic fixtures; not statistical evidence):
- A neighbour 3 bins from a line at 0.3 × the noise standard deviation in amplitude (3 × 10⁻⁵ against σ = 10⁻⁴,
  N = 8192) is flagged locally while the global model check passes and revision 1 permits the line.
- With rectangular weights the 19-harmonic saw fixture has anisotropy up to 0.042, so phase intervals of several
  lines are withheld; with hann the largest is 5.5 × 10⁻⁴.
- A 66-sample record with a probe 1.39 bins from a modelled harmonic is withheld by the separation rule.

**Still withheld, and why**
- Phase below 5.5, and any `permitted` phase claim: needs the arcsin interval in `lines.py`, or a coverage
  computation with estimated σ and selection on ρ̂ (pre-registration first).
- Amplitude below |ĉ|/u = 3: the Rice inversion is not in `lines.py`.
- Coloured noise: no per-line covariance in `lines.py`; revision 1's behaviour is kept.
- N − 2p < 50 and ν < 50: not relaxed (hard rule 3).
- Lines inside one another's main lobe; lines with a local residual excess.

**Not established**
- The size and power of the residual check, and the calibration of A₉₀, are not measured (deferred study, G1 §10).
- Revision 2 is not wired into `aliasing_entry.py`; no lab case uses it; `validate-lab` was not run (no lab case
  added or changed).
- `docs/TEST_INVENTORY.md`, `docs/LIMITATIONS_REGISTER.md` and `docs/MATHEMATICAL_CONTRACTS.md` are not updated
  (protected files): the new test file, the LIM-101/LIM-104 mitigation text and a C20 note are for the integration
  authority.

**Open questions for the integration authority**
1. to 4. as in §6.
5. Wiring (§5): `_gated_status` compares with `withheld` only, so `not_assessed` and `conditional` non-detections
   would be kept as `below_noise_floor` unless the mapping is changed with the switch to revision 2.
6. Should `NEIGHBOUR_CHECK_NOT_ASSESSED` (N < 512) withhold rather than make claims conditional? Short lab cases
   would lose their claims.
7. The phase rule withholds many rectangular-weight lines for anisotropy. Is 10⁻³ (the committed Rice flag) the
   right bound for the delta phase interval, or should a bound be computed for it?
