# M2.5 criterion A3(b): investigation of a possible measurement bias (OWNER-028)

Status: investigation by a workstream agent. Nothing here is binding evidence; no reserved root is used; no
criterion, threshold or earlier result is changed. Everything in sections 2 to 5 is **post hoc** with respect to
the reduced A3 rehearsal (`results/m2.5/rehearsal/A3_rehearsal_5808521719385462726.json`, n = 100 per family).

## 1. The question, fixed before any new computation

This section was committed before any number below was computed. It rests only on reading the pre-registration
(original A3, R2-2(d), R2-3, R4-5), the harness, `analysis/nonlinear_lines.py` and the rehearsal file.

### 1.1 The quantity

- **Capture.** y = g(A cos(2π c n/N + 1.3)) + σ·z, z white standard normal, fs = 48 kHz, (N, c) = (2¹⁴, 37) or
  (2¹⁶, 101). Devices: P-a3 (A = 0.5, K = 3), hard clip c = 0.5 (A = 1, K = 41), tanh(2x) (A = 1, K = 31).
- **Estimator** (`thd_plus_noise(y, fs, f0, [20 Hz, 20 kHz], K)`, noise source `inter_harmonic_bins`). With P_b
  the one-sided bin powers, C the counted bins (band, without DC and the fundamental), T ⊂ C the bins k·c,
  k = 2..K ("tested", weight w_T = 2(K − 1)) and the other counted bins as noise bins (weight D = W_C − w_T):
  û = Σ_noise P_b / D (noise power per unit weight; true value u = σ²/N),
  **P̂_h = Σ_C P_b − û·W_C = Σ_T P_b − û·w_T**.
- **Truth.** P_h = Σ_{k=2..K} |c_k|²/2, c_k the direct-sum DFT line of the noise-free samples at bin k·c
  (`reference/folding.dft_line`). It is not a series: aliases that land on a tested bin are included.
- **SNR.** P_h/(σ² W_C/N) = P_h/(u W_C) ∈ {10, 1, 0.1}; equivalently the non-centrality λ = P_h/u = SNR·W_C.
- **Standard error reported by the analyser.** SE = û·sqrt(2 w_T + 4 λ̂ + 2 w_T²/D), **λ̂ = max(P̂_h, 0)/û**. It is
  computed from the same capture as P̂_h.
- **Statistic.** e_i = (P̂_h,i − P_h)/SE_i per capture; t = mean(e)/(sd(e)/√n); A3(b) passes iff |t| ≤ 3.2 in each
  of the 18 families at n = 2000 (R2-2(d): per-family type-I 0.0014 if E[e] = 0).
- **Observation.** Rehearsal, n = 100: tanh at SNR 0.1, t = −2.17 (N = 2¹⁴, mean e = −0.178) and t = −2.77
  (N = 2¹⁶, mean e = −0.249). The other 16 families have |t| ≤ 1.76.

### 1.2 Candidate explanations and what would confirm or exclude each

| | Hypothesis | Predicts | Observable that decides |
|---|---|---|---|
| H1 | Chance. 18 families, two |t| values above 2 | E[e] = 0 in every family; at n = 100 the probability of a pattern this extreme among 18 cells is not small | (i) the family-wise probability of "max \|t\| ≥ 2.77" and of "two or more \|t\| ≥ 2.17" among 18 independent t₉₉; (ii) a new experiment: mean e of the tanh SNR 0.1 families statistically 0 at a size that would detect −0.18 |
| H2 | The estimator P̂_h is biased at low SNR | E[P̂_h] ≠ P_h; sign and size computable | Exact expectation of P̂_h. Expected: **none**. P̂_h is a difference of bin *powers*, not of amplitudes: E[Σ_T P_b] = P_h + u w_T exactly and E[û] = u exactly (white Gaussian noise, coherent capture), so E[P̂_h] = P_h. No Rician amplitude bias enters (it would be positive and would enter only if amplitudes were averaged; `p_harmonic_lines`, built from line amplitudes, is positive-biased by u w_T but is not the A3 quantity). No debiasing other than the subtraction of û w_T is applied. To check: exact mean of P̂_h by moments, and a control without noise |
| H2′ | The **standardised** error is biased although P̂_h is not: SE is computed from λ̂, which contains P̂_h | e = δ/SE(P_h + δ): a capture with δ > 0 gets a larger SE, one with δ < 0 a smaller SE, so E[e] < 0 **in every family**, largest where SE²/u² is smallest. First-order prediction (delta method): E[e] ≈ −2/sqrt(2 w_T + 4λ + 2 w_T²/D), i.e. ≈ −1/√λ when λ ≫ w_T. With λ = SNR·W_C this depends on SNR and N but hardly on the device | (i) exact E[e] by numerical integration over the non-central χ² law of Σ_T P_b (section 2); (ii) in the experiment: mean e negative with the predicted size in the *control* (P-a3) as well as in tanh, at SNR 0.1, and about half as large at N = 2¹⁶; (iii) the same captures standardised by the SE at the true λ have mean 0 |
| H3 | The truth is wrong: truncation at K, aliasing, harmonics above K | A deterministic offset P̂_h − P_h that does not vanish without noise; its standardised size *grows* with SNR (SE shrinks), the opposite of the rehearsal pattern. Mechanism to check: harmonics k > K inside the band (and aliases) fall into *noise* bins, inflate û and bias P̂_h by −(their power)·w_T/D | noise-free computation of Σ_T P_b − P_h and of the out-of-order power in the noise bins, per family, in SE units. Exact for P-a3 (degree 3: nothing above K) |
| H4 | The harness departs from the pre-registration (SNR, band, K, statistic) | a mismatch on reading | Line-by-line comparison with R4-5. Result of the reading: none found (σ = sqrt(P_h N/(SNR·W_C)), W_C = 2·(band bins − 1), band [20, 20000] Hz inclusive, K = 3 / 41 / 31, e and t as defined, ddof = 1). To confirm numerically: W_C of the harness equals `counted_weight` of the analyser |
| H5 | The claim threshold (additive rule) censors small harmonics | lines dropped from the aggregate | Code path: `thd_plus_noise` never calls `claim_threshold`, and P̂_h is built from bin powers, not from claimed lines; line status only affects `p_harmonic_lines`. A capture can be left out of the A3(b) mean only if the analyser raises or returns no interval (`errors`, `t_n`). Rehearsal: errors = {} and t_n = 100 in all 18 families, so **nothing was censored**. Excluded by reading; the experiment records t_n |

H2′ was not in the task's list; it follows from the SE formula in the production code and is the only candidate
that predicts a negative sign. Its predicted size is small compared with the rehearsal values (order −0.03 at
SNR 0.1 and N = 2¹⁴, against −0.18 and −0.25 observed), so before computing anything the expectation is
"H1 for most of the rehearsal value, plus a small real H2′ shift that matters at n = 2000". Sections 2 to 4 test
that.
