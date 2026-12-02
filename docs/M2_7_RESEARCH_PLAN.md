# M2.7 research and specification plan: stereo and multichannel (round 1)

| | |
|---|---|
| Status | **Research and specification only** (checkpoint 18 §7: "bounded research and specification work for M2.7–M2.10"; no M3 production work). No code under `src/`, no lab case, no configuration key. M2.7 needs its own authorisation after the earlier stages' reviews (M2 plan §8). |
| Workstream | F2, round 1, branch `research/m2.7-m2.10-round1` (from `25efbcf`) |
| Inputs read | `docs/M2_IMPLEMENTATION_PLAN.md` (row M2.7, §§1–3), `docs/M2_BACKLOG.md` (M2-REQ-006), `docs/LIMITATIONS_REGISTER.md` (LIM-12, LIM-48, LIM-65), `docs/MATHEMATICAL_CONTRACTS.md` (C1–C19), `docs/MEASUREMENT_MATHEMATICS.md` (correlation and Welch definitions), `docs/DSP_TESTING_STANDARDS.md` (DSP-013, DSP-014), `docs/governance/HERITAGE_DSP_PROTECTION_POLICY.md`, `docs/M2_3_IMPLEMENTATION_PLAN.md` (structure) |
| Verification | `scripts/research/m2_7_10/m2_7_interchannel_coherence.py` → `results/research/m2_7_10/m2_7_interchannel_coherence.json` (V7-1), run once at `c27328d` |

Labels as in the M2.3 plan: **Established** (standard result, cited), **Proposed** (engineering choice of this plan, needs review), **Verified here** (checked by the V7-1 script, and only to the extent the script checks it), **Unconfirmed** (source not read or not confirmed online).

## 1. Scope and boundaries

**In scope** (M2 plan row M2.7; DSP-013, DSP-014; LIM-12 stereo part; LIM-48):
1. Zero-lag inter-channel correlation (DSP-013) and the normalised cross-correlation function.
2. Mono compatibility (DSP-014): mono-sum level change and cancellation, broadband and per band.
3. Inter-channel gain mismatch, phase difference and time difference (delay), versus frequency.
4. Isolation and crosstalk of multi-input devices: the MIMO transfer matrix H_ij(f).
5. Mid/side decomposition and width versus frequency.
6. Magnitude-squared coherence between channels, including low-frequency (LF) coherence.

**Boundaries.**

| Topic | Owner | M2.7 role |
|---|---|---|
| SISO transfer function, IR, Welch H1/H2, masks | M2.1 | reused per path; not reimplemented |
| Echoes and secondary arrivals in one path | M2.2 | per-path only; inter-channel leakage arrivals use the M2.2 detector on H_ij |
| Compressor linking, image shift from unlinked gain | M2.8 | M2.8 defines linking; M2.7 supplies the inter-channel metrics it reports |
| Stereo decay of reverberation tails | M2.9 | M2.9 uses the M2.7 coherence definition per time window |
| Intervals and budgets beyond the statistical CIs stated here | M2.10 | M2.7 reports `statistical_only` uncertainty (C8) |
| Recovery behaviour (DSP-022 part of M2-REQ-006) | M2.11 | out of scope |
| True peak, loudness (DSP-023/024, LIM-11) | later milestone | out of scope |
| Perceptual and binaural measures (IACC as a spatial-impression index, ITD/ILD models) | not in M2 | out of scope; only signal-level inter-channel quantities are defined |

## 2. Definitions and conventions

Notation: channels indexed from 0 (`L` = 0, `R` = 1 for stereo); capture y_i[n]; stimulus x_j[n]; auto- and cross-spectra G as in `docs/MEASUREMENT_MATHEMATICS.md` (Welch, periodic Hann by default, C5); C1 DFT conventions.

### 2.1 Correlation coefficient — Established (existing definition); convention question raised

`docs/MEASUREMENT_MATHEMATICS.md` already defines **correlation = cov(L, R)/(σ_L σ_R), undefined for zero variance; mono = (L + R)/2; channel RMS reported separately.** M2.7 keeps this definition (Pearson, mean removed).

- Many audio "correlation meters" use the non-mean-removed form r₀ = Σ L R / √(Σ L² Σ R²). The two forms agree only when both channels have zero mean. A DC offset (DSP-010) makes them differ. **Proposed:** report the Pearson value as `correlation_coefficient`. Report the non-mean-removed value only as a named secondary field, `correlation_coefficient_uncentred`, and the DC of each channel beside both.
- Zero variance in either channel → the measurement is ERROR. The existing code `NO_CORRELATION` may fit if its meaning is identical; otherwise a new code is needed (§9, contract question Q7-3).
- Known mixture (**Verified here**, V7-1 A1): for L = a s + b u and R = c s + d v with s, u, v zero-mean, unit-power and mutually orthogonal, ρ = ac/√((a² + b²)(c² + d²)). The checks used exactly orthogonal multisines on disjoint bin sets. They have no DC component, so the centred (Pearson) and uncentred forms coincide; the script computes the uncentred sums. The DC-offset difference (F7-16) is not verified here. Absolute error ≤ 1e-12 for seven mixtures, including anti-phase (ρ = −1) and independent channels (ρ = 0).

### 2.2 Cross-correlation function and inter-channel time difference — Established

ρ_LR(τ) = Σₙ (L[n] − L̄)(R[n+τ] − R̄)/(N σ_L σ_R). The inter-channel time difference (ICTD) is the lag of the maximum of |ρ_LR(τ)| or of ρ_LR(τ), stated which. Its sign is **positive when R lags L** (contract question Q7-1).

- For a circular delay D of a multisine with equal line powers, ρ(0) = (1/K) Σₖ cos(ω_k D), and the circular cross-correlation peaks at lag D (**Verified here**, V7-1 A3, D ∈ {0, 1, 3, 10, 48}).
- Fractional ICTD reuses the M1 latency estimator (`latency.xcorr-phase-slope`) or the M2.1 group-delay difference (§2.3). No new estimator is proposed.
- A dispersive inter-channel relation has no single ICTD. It is reported as a phase difference versus frequency (§2.3), by analogy with the M1 rejection `LATENCY_MODEL_INVALID`.

### 2.3 Inter-channel transfer quantities (single input driving both outputs) — Established mathematics, Proposed fields

With H_L(f) and H_R(f) measured by M2.1 from one stimulus:
- gain mismatch ΔG(f) = 20 log₁₀|H_R/H_L| dB (field `_db_re_left`);
- phase difference Δφ(f) = arg(H_R · conj(H_L)), the principal value. This is the same form as the M2.1 phase-error metric (M2 plan §3.3), so it has no 2π ambiguity;
- inter-channel group-delay difference Δτ(f) = τ_R(f) − τ_L(f), with each τ from M2.1 under its masks and discretisation report (LIM-42).

Bins invalid in either channel's mask are invalid for the inter-channel quantity, and the reason codes are kept.

### 2.4 MIMO transfer matrix, crosstalk and isolation — Established (estimation), Proposed (reporting)

For a device with inputs j and outputs i: Y_i(f) = Σ_j H_ij(f) X_j(f). The index order is **H[i_out, j_in]** (contract question Q7-2). Two estimation modes:
1. **Sequential excitation:** drive one input at a time, with the others silent. Each column of H is then an M2.1 SISO measurement. This is the simplest mode and needs no new estimator.
2. **Simultaneous excitation:** use uncorrelated stimuli (multisines on disjoint bin sets, or independent noises). The H1 estimate is H = G_yx G_xx⁻¹ with input cross-spectral matrix G_xx (Bendat and Piersol, *Random Data*, 4th ed., multiple-input chapters; standard result, book not re-read here). Validity requires G_xx to be well conditioned at every reported bin (condition number reported). With disjoint-bin multisines G_xx is diagonal by construction, and each column is measured on its own bins only.

**Crosstalk** from input j into output i (i ≠ j): CT_ij(f) = 20 log₁₀|H_ij/H_jj| dB re the driven channel's direct path (`_db_re_direct`). **Isolation** is −CT. Whether the reference should be the direct path or the input level is a convention to fix. AES17 defines crosstalk-related measurements, but its text was not read (**Unconfirmed**). The reference choice must be stated in every field.

### 2.5 Mid/side and mono — Established; scaling convention to fix

**Proposed:** M = (L + R)/2 and S = (L − R)/2, so that L = M + S and R = M − S. This is consistent with the existing mono = (L + R)/2. The orthonormal alternative (1/√2) preserves energy. Both are in use, so the convention must be stated (contract question Q7-2).

With P_X the mean power and C = cov(L, R):
- P_M = (P_L + P_R + 2C)/4;
- P_S = (P_L + P_R − 2C)/4;
- **mono-sum change** ΔL_mono = 10 log₁₀(P_{L+R}/(P_L + P_R)) = 10 log₁₀(1 + 2C/(P_L + P_R)) dB.

All three are **Verified here** (V7-1 A2, error ≤ 1e-12). The anti-phase mixture cancels to rounding in the mono sum.

Per band: replace P and C by band integrals of G_LL, G_RR and **Re** G_LR. The mono response of a single-input device is H_mono = (H_L + H_R)/2. Cancellation notches occur where H_L ≈ −H_R. They are reported as M2.1 response nulls of H_mono, with their mask handling.

### 2.6 Width versus frequency — Proposed definition

W_S/M(f) = G_SS(f)/G_MM(f) = (G_LL + G_RR − 2 Re G_LR)/(G_LL + G_RR + 2 Re G_LR). This is the side-to-mid power ratio per band, in dB.

- For equal channel powers it equals (1 − ρ_f)/(1 + ρ_f), with ρ_f = Re G_LR/√(G_LL G_RR), the *in-phase* (real) normalised cross-spectrum.
- ρ_f differs from coherence. Coherence ignores the inter-channel phase: an all-pass decorrelator has γ² = 1 but ρ_f < 1. The two must not be conflated, and fixture F7-11 tests this.

### 2.7 Coherence and LF coherence — Established; bias behaviour Verified here

γ²_LR(f) = |G_LR|²/(G_LL G_RR) (M2.1 §3.1c). It is a **validity indicator and a characterisation**, not a proof of linearity (M2 plan §3.1).

- **Estimator bias.** With n_d independent segments of Gaussian data:
  - E[γ̂²] = 1/n_d when γ = 0 (exact);
  - E[γ̂²] ≈ γ² + (1 − γ²)²/n_d to first order;
  - the distribution is given by Carter, Knapp and Nuttall (1973).

  **Verified here** (V7-1 B1; n_d = 16, rectangular, 10 200 values per row): mean 0.06246 against 1/16 = 0.0625 (z = −0.08), and z between −0.24 and +1.09 for γ² = 0.25, 0.5 and 0.9 against the first-order value.
- **Delay misalignment bias.** If R lags L by D samples within segments of N_seg samples, the expected cross-spectrum is scaled by the normalised window autocorrelation ρ_w(D) = Σ w[n]w[n+D]/Σ w². The estimate then falls towards ρ_w(D)² for a fully coherent pair (rectangular: (1 − D/N_seg)²).

  **Verified here, approximately** (V7-1 B2; N_seg = 512, n_d = 64, D = 0…256, rectangular and Hann): the mean of γ̂² agrees with ρ_w(D)² plus the first-order bias term to within 0.011 absolute in every cell.
  - Hann cells: |z| ≤ 0.3.
  - Rectangular cells: |z| ≤ 1.5, except D = 64, where the mean is 0.7769 against 0.7665 (z = 4.87).

  The law is therefore an approximation here, not an exact result. Two reasons:
  - for D > 0, the segments of the two channels share samples across segment indices;
  - the delayed overlap correlates bins, so the standard error, which treats bins as independent, is too small. The note in the JSON that rectangular bins are independent holds only for D = 0.

  The effect itself is large: for Hann at D = 256 the coherence falls to 0.042 (prediction 0.0425), although the channels are identical apart from the delay.

  Consequence: **an uncompensated inter-channel delay looks like decorrelation.** Coherence must therefore be reported together with the ICTD and N_seg. It is computed either with |D| small against N_seg, or after an explicit, reported delay compensation.
- **LF coherence** is coherence restricted to a declared band below f_LF. It needs a frequency resolution fs/N_seg small enough to place several bins in the band, which trades against n_d for a fixed capture length. The band edge f_LF is a profile parameter, not a measurement constant.
- The SciPy cross-check (`scipy.signal.coherence`, boxcar, no overlap) agreed with the script's own Welch code to 1e-12 (third-party cross-check only; M2 plan §2.2).

## 3. Independent references

| Quantity | Reference | Why it is independent of future production code |
|---|---|---|
| ρ, P_M, P_S, mono change | closed forms in the mixing parameters (a, b, c, d) for exactly orthogonal sources | computed from fixture parameters, never from the captured signals; orthogonality is exact by construction (disjoint DFT bin sets, exact argument reduction) |
| ICTD, Δφ, ΔG | fixture delays and gains: H_R/H_L = g e^{−jωD}, with the closed-form references of M2.1 per path (`reference/transfer.py`) | closed form; the processor implements delays and gains by sample recursion (M2 plan §2.2) |
| H_ij, crosstalk | per-path closed-form transfer functions of the mock MIMO processor (each H_ij a first-order or biquad reference) | as M2.1: polynomial and pole–zero forms, cross-checked against each other |
| γ² for random mixtures | γ² = ρ² for white sources with flat mixing; for L = s + n₁ and R = h∗s + n₂ (independent s, n₁, n₂): γ²(f) = \|H\|²G_ss²/((G_ss + G_n₁n₁)(\|H\|²G_ss + G_n₂n₂)); finite-n_d bias from Carter et al. (1973) | analytic; the estimate is compared with the law, and statistical cases need pre-registration (§6) |
| delay-misalignment bias | ρ_w(D) from the window coefficients (direct sum) | direct sum over the declared window |

## 4. Fixtures (proposed; per the Heritage policy, characteristic and defect fixtures are separate)

Fixture parameter values below are **design parameters** of the fixtures, not thresholds.

| ID | Fixture | Kind | Expected (reference) |
|---|---|---|---|
| F7-01 | identical channels | control | ρ = 1, γ² = 1, P_S = 0, ΔG = 0, Δφ = 0 |
| F7-02 | polarity inversion on R | defect (if undeclared) / characteristic (if declared) | ρ = −1; mono sum cancels to rounding; Δφ = π |
| F7-03 | gain mismatch (for example 0.5 dB) | defect | ΔG = 0.5 dB at every valid bin |
| F7-04 | integer inter-channel delay D ∈ {1, 10, 48} | defect (latency-compensation error) | ICTD = D; Δφ = −ωD; coherence bias per §2.7 |
| F7-05 | fractional delay 0.37 samples (periodic band-limited) | defect | as F7-04 on periodic bins |
| F7-06 | independent noise in each channel | control | ρ ≈ 0; E[γ̂²] = 1/n_d |
| F7-07 | known orthogonal mixtures (a, b, c, d) | control | §2.1 closed form (V7-1 A) |
| F7-08 | 2×2 matrix with frequency-dependent leakage (first-order low-pass leak) | defect, or characteristic if declared | CT_ij(f) closed form |
| F7-09 | M/S processor, side gain +6 dB | characteristic (P4) | W_S/M raised by 6 dB at every band |
| F7-10 | Haas widener (one channel delayed by milliseconds) | characteristic | mono response \|1 + e^{−jωD}\|/2 with exact notches |
| F7-11 | all-pass decorrelator on one channel | characteristic | γ² = 1, ρ_f < 1: catches the coherence/correlation confusion |
| F7-12 | bass-mono crossover below f_c | characteristic | W_S/M → −∞ dB below f_c (masked as `response_null` on S) |
| F7-13 | channel swap | defect | H_ij permuted; caught by the declared routing |
| F7-14 | one channel silent | defect | ERROR (zero variance), consistent with LIM-65's treatment |
| F7-15 | LFO-modulated inter-channel delay (chorus) | characteristic | `time_varying` class (M2.1 §3.6); no single ICTD |
| F7-16 | DC offset on one channel | control for §2.1 | Pearson unaffected; uncentred form differs by the closed-form amount |

**Heritage policy.** Intentional stereo processing (widening, Haas, M/S, decorrelation, modelled console crosstalk) is reported as a measurement and classified *intentional DSP characteristic* when declared. It never enters the defect backlog by its value alone (policy §3). Defect fixtures model what the policy calls unintended deviation: an undeclared delay, swap, polarity or gain error, or leakage.

## 5. Measurement validity conditions (proposed)

1. **Same clock, rate, length and time origin** for all channels; else ERROR `CHANNEL_MISMATCH`, `RATE_MISMATCH` or `LENGTH_MISMATCH` (existing codes, meaning to be checked against `errors.py`).
2. **Non-zero variance** in every channel (§2.1).
3. **MIMO:** every input excited on the reported bins. The G_xx condition number is reported, and above a limit the bin is invalid (limit: provisional engineering setting, to be derived in M2.10).
4. **Coherence:** n_d, N_seg, window and overlap recorded. The ICTD must be small against N_seg, or compensated and reported (§2.7). The minimum n_d and the |D|/N_seg limit are provisional engineering settings, to be derived in M2.10. The V7-1 bias laws are the input to that derivation.
5. **Per-path validity** from M2.1 (masks, linearity class, truncation) carries into every inter-channel quantity.
6. **Mono and width per band:** band edges per C7; fractional band-edge rule.

## 6. Statistical questions and pre-registration needs

- **Interval for ρ.** Fisher's z gives a CI for i.i.d. Gaussian samples. Audio samples are autocorrelated, so the effective sample size is smaller (Bartlett-type correction). Q: which effective-N model, and is it validated for coloured noise? This is a pre-registration item, with coverage measured on fixtures with known ρ.
- **Coherence significance.** For γ = 0 and non-overlapped Gaussian segments, the distribution of γ̂² gives a threshold for "coherent above chance" at a stated α. The mean is verified here (1/n_d), the distribution is cited and not verified here, and overlapped Hann segments need effective n_d (M2.10 V10-1 §2). A pre-registered false-positive study is needed before any "decorrelated" or "coherent" claim.
- **Multiple bins.** Per-band decisions across many bins need a family-wise rule (union bound as in C19, or Holm).
- **Seeds.** Research round 1 spent the root 6578885290113052349 (label "DSP-Lab research M2.7-M2.10 round 1: V7-1 inter-channel coherence"). Calibration and held-out phases need new label roots.

## 7. Candidate acceptance criteria (proposed, not adopted)

1. Deterministic fixtures F7-01…05, 07…13 and 16 meet their closed forms within a-priori numerical bounds stated per check (justification as in M2.1 §7).
2. F7-14 is ERROR with a stable code; F7-15 is `time_varying` with no single ICTD.
3. Coherence statistics: pre-registered false-positive and coverage criteria on F7-06 and on random mixtures, evaluated once on a held-out root.
4. Each estimator, mask and convention has a mutation that a named fixture exposes. Candidate mutations:
   - channel swap;
   - uncentred correlation in the Pearson field;
   - |G_LR| in place of Re G_LR in width;
   - 1/√2 M/S scaling;
   - no delay check before coherence;
   - H index transposed.
5. M1, M2.1 and M2.2 results and the default configuration are unchanged. Cross-platform identical verdicts on the three CI platforms.

## 8. Risks and open questions

- **R7-1:** the coherence/correlation distinction (§2.6, F7-11) is easy to lose in reports. A field-naming rule is proposed.
- **R7-2:** multichannel beyond stereo (5.1, ambisonics) multiplies the fixtures. **Proposed:** define everything for N×M, but validate 2×2 and one 1×N case in M2.7.
- **R7-3:** time-varying stereo devices (chorus, auto-pan) give no single H. M2.1 classification applies, and a short-time inter-channel analysis would be new work (not proposed for round 1).
- **R7-4:** perceptual width and IACC are deliberately excluded. If the owner wants them, they need a separate scope decision.
- **Q7-1…Q7-4:** see §9.

## 9. Contract questions (for the integration authority; no contract file is changed here)

- **Q7-1 (new entry, C20 "channels"):** channel index order (L = 0, R = 1); ICTD sign (positive when R lags L); Δφ = arg(H_R conj H_L).
- **Q7-2 (C20):** MIMO index order H[i_out, j_in]; M/S scaling (1/2, consistent with the existing mono definition, or 1/√2); crosstalk reference (direct path or input level).
- **Q7-3 (C9):** reuse `NO_CORRELATION` for zero variance only if its meaning is identical. Otherwise add a prefixed code (`STEREO_*`). A code for singular MIMO excitation (`MIMO_EXCITATION_SINGULAR`, provisional name).
- **Q7-4 (C4/C7):** the field suffixes `_db_re_left` and `_db_re_direct`, and the `correlation_coefficient_uncentred` secondary field.

## 10. Dependencies

| Stage | Needed for |
|---|---|
| M2.1 (accepted) | H_L, H_R, H_ij, masks, Welch G, coherence, linearity class, group delay |
| M2.2 (bounded acceptance recommended) | leakage arrivals in H_ij (optional) |
| M2.3 Stage B C19 | not required |
| M2.4 | fractional-delay fixtures (F7-05), kernel references (`reference/kernels.py`) |
| M2.5, M2.6 | not required |
| M2.10 | derived thresholds (§5) and budgets beyond `statistical_only` |

## 11. Effort estimate (planning range, not a commitment)

**Range:** about 8 to 30 hours of elapsed programme time from authorisation to a reviewable baseline. That covers one implementation pass, a statistics phase for coherence, and two or three review cycles.

**Basis:** git history of earlier stages.
- M2.1 (deterministic transfer analysers, 25 fixtures) took about 1 h from plan to first submission: `6fe8503` 18:06 to `eec62d4` 19:01 on 2026-11-30. It took about 7.3 h to formal acceptance (`dbfd977`, 2026-12-01 01:22), across three review rounds.
- M2.2, the statistics-heavy detection stage, took about 32 h from first implementation (`4ae5dcd`, 2026-12-01 02:51) to its proposed baseline revision 2 (`d3dd401`, 2026-12-02 10:52).
- M2.7 is mostly deterministic and reuses M2.1, which puts it near the M2.1 end. Its pre-registered coherence statistics move it towards M2.2.

These are elapsed times of the agent-and-review programme, not effort, and are not a production speed claim.

## 12. References

- G. C. Carter, C. H. Knapp and A. H. Nuttall, "Estimation of the magnitude-squared coherence function via overlapped fast Fourier transform processing", *IEEE Trans. Audio and Electroacoustics* 21(4):337–344, 1973. https://doi.org/10.1109/TAU.1973.1162496 (bibliographic record confirmed online 2026-12-02; text not read)
- P. D. Welch, *IEEE Trans. Audio Electroacoust.* 15(2):70–73, 1967. https://doi.org/10.1109/TAU.1967.1161901 (as in the M2.1 research library)
- J. S. Bendat and A. G. Piersol, *Random Data: Analysis and Measurement Procedures*, 4th ed., Wiley, 2010, ISBN 978-0-470-24877-5 (multiple-input relationships; book not re-read: **Unconfirmed** chapter references)
- AES17-2020 (crosstalk measurement conventions): **Unconfirmed**, text not read.
- DSP-Lab internal: `docs/MEASUREMENT_MATHEMATICS.md` (correlation and mono definition), M2 plan §3.
