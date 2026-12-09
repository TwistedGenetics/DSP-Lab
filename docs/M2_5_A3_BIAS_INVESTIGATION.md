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

## 2. Analysis (deterministic; post hoc with respect to the rehearsal)

Script `scripts/m2_5/a3_bias_analysis.py`, result `results/m2.5/a3_bias/analytic.json` (no random number; one
development dry run to a scratch file gave the identical file).

### 2.1 Law of the estimator

White Gaussian noise of variance σ² on a coherent capture: the DFT bins are independent; with u = σ²/N,
P_b/u ~ χ²(2, 2|c_b|²/(2u)·…) for an interior bin, so

- X = Σ_T P_b/u ~ non-central χ²(w_T, λ), λ = P_h/u = SNR·W_C (exact: the truth of R4-5 is the power of the
  noise-free samples in exactly those bins);
- Y = Σ_noise P_b/u ~ χ²(D) (non-central with parameter q/u if the noise-free capture leaves a power q in the
  noise bins: harmonics above K, aliases), independent of X; s = Y/D = û/u;
- P̂_h/u = X − w_T s, SE/u = s·sqrt(2 w_T + 4 max(X/s − w_T, 0) + 2 w_T²/D), e = (P̂_h − P_h)/SE.

**H2 (bias of P̂_h): excluded analytically.** E[X] = w_T + λ and E[s] = 1 (q = 0), so E[P̂_h] = P_h exactly, at
every SNR, K and N. P̂_h is linear in bin *powers*; no amplitude is estimated, so no Rician term appears. (The
record's other field `p_harmonic_lines` = Σ|ĉ_k|²/2 is biased by +u·w_T; it is not the A3 quantity.) The only
correction the production code applies is the subtraction û·w_T, and it is the exact one.

### 2.2 Expected standardised error (H2′)

Approximation, noise level known (s = 1), d = (P̂_h − P_h)/u, V = Var d = 2 w_T + 4λ, V_c = V + 2 w_T²/D:
e = d/sqrt(V_c + 4d) = d V_c^(−1/2) (1 − 2d/V_c + 6d²/V_c² − 20d³/V_c³ + …). With E d = 0, E d² = V,
E d³ = κ₃ = 8(w_T + 3λ), E d⁴ = 3V² + O(V):

- first order (terms to d²): **E[e] ≈ −2V/V_c^(3/2) ≈ −2/sqrt(2 w_T + 4λ) → −1/√λ = −1/sqrt(SNR·W_C)**;
- second order (terms to d⁴): E[e] ≈ −2V/V_c^(3/2) + (6κ₃/V_c² − 60V²/V_c³)/√V_c, a relative correction O(1/λ);
- neglected: the randomness of s (relative O(w_T/D), positive: it is why the exact value for K = 31 and 41 is
  about 6·10⁻⁵ less negative than the second-order value) and the clamp at P̂_h < 0 (probability < 10⁻⁷⁰ here);
- sd(e) = 1 + O(1/λ); skewness of e ≈ −3/√λ.

The bias does not depend on n. For the statistic, t ≈ N(√n·E[e]/sd(e), 1) (non-central t, ν = n − 1; the skewness
of e moves the mean of t by a further −skew/(2√n) < 10⁻³ at n = 2000): **the expected t is ≈ −sqrt(n/(SNR·W_C))
and grows with √n**. K enters only through w_T = 2(K − 1), negligible against 4λ in every A3 family.

Exact values (method A: SciPy non-central χ² density, 3000 × 96 Gauss–Legendre nodes; method B, independent of that
density: X = (√λ + Z)² + χ²(w_T − 1) integrated over Z and the central part, 400 × 400 × 96 nodes; A and B agree to
all six printed decimals in every family where both were computed):

| SNR | N | λ | E[e] exact: P-a3 / clip / tanh | first order | second order (P-a3) | E[t] at n = 2000 | P(\|t\| > 3.2) at n = 2000 |
|---|---|---|---|---|---|---|---|
| 0.1 | 2¹⁴ | 1363.8 | −0.02712 / −0.02667 / −0.02678 | −0.02706 | −0.02712 | −1.21 / −1.19 / −1.20 | 0.0235 / 0.0224 / 0.0227 |
| 0.1 | 2¹⁶ | 5455.6 | −0.01354 / −0.01349 / −0.01350 | −0.01354 | −0.01354 | −0.60 | 0.0049 / 0.0048 / 0.0048 |
| 1 | 2¹⁴ | 13638 | −0.00856 / −0.00855 / −0.00854 | −0.00856 | −0.00856 | −0.38 | 0.0026 |
| 1 | 2¹⁶ | 54556 | −0.00428 / −0.00429 / −0.00428 | −0.00428 | −0.00428 | −0.19 | 0.0017 |
| 10 | 2¹⁴ | 136380 | −0.00271 / −0.00277 / −0.00270 | −0.00271 | −0.00271 | −0.12 | 0.0015 |
| 10 | 2¹⁶ | 545560 | −0.00135 / −0.00139 / −0.00135 | −0.00135 | −0.00135 | −0.06 | 0.0014 |

(The first-order column is for P-a3, w_T = 4. If E[e] were 0, P(|t| > 3.2) = 0.0014 per family.)

The interval's coverage is hardly affected: exact coverage 0.9494 to 0.9501 in the 18 families (closed-form
x-interval and the non-central χ² distribution function), so A3(a) passes all 18 with probability 0.956, the
pre-registered 0.957.

### 2.3 H3 (truth), H4 (harness), H5 (threshold): deterministic checks

- **H3.** Noise-free captures: Σ_T P_b − P_h is at most 5·10⁻¹⁶ relative in all 18 families (the truth is the power
  in the tested bins). Power left in the noise bins, relative to P_h: P-a3 10⁻²⁸ (rounding), tanh 1.5·10⁻¹⁹
  (harmonics above K = 31 decay geometrically), clip 6.7·10⁻⁵ (harmonics 43, 45, … and their aliases). That
  content inflates û and shifts P̂_h by −q·w_T/D: for the clip −7.3·10⁻⁵ SE at SNR 10 (the largest case, included
  in the exact values above), for tanh −1.2·10⁻¹⁹ SE. **H3 is excluded for tanh** and is negligible for the clip.
  A truth error would also grow with SNR, the opposite of the pattern.
- **H4.** W_C of the harness equals `counted_weight` of the analyser and D equals `noise_dof` in all 18 families
  (13638 / 54556; D = W_C − 2(K − 1)); the SNR recomputed from σ is 10, 1, 0.1 to 2·10⁻¹⁶; e and t are those of
  R4-5. **H4 is excluded.**
- **H5.** Excluded by the code path (section 1.2); the experiment records the number of captures in each mean.

### 2.4 H1: how unusual is the rehearsal?

Eighteen independent families at n = 100 (post hoc: the pattern was chosen after seeing it).

| Event | P if E[e] = 0 | P under the exact model of 2.2 |
|---|---|---|
| max \|t\| ≥ 2.77 among 18 | 0.114 | 0.121 |
| two or more \|t\| ≥ 2.17 among 18 | 0.115 | 0.124 |
| min t ≤ −2.77 among 18 | 0.059 | 0.079 |
| Σ t² = 24.5 over 18 (χ²₁₈ after the factor 97/99) | 0.156 | 0.298 (residuals t − E[t]) |
| 10 of 18 t values negative (sign test) | 0.81 | |

The rehearsal is unremarkable under either. The model predicts E[t] = −0.27 and −0.14 for the two tanh cells at
n = 100; the observed −2.17 and −2.77 are 1.9 and 2.6 standard deviations below that. A bias equal to the
rehearsal means (−0.178, −0.249) would fail A3(b) at n = 2000 with probability > 0.99999; the exact model says the
true means are −0.027 and −0.014.

### 2.5 Consequence for A3(b) as pre-registered (computed)

P(all 18 families satisfy |t| ≤ 3.2 at n = 2000) = **0.900** under the exact model, against 0.975 for a
statistic with mean 0 (the pre-registered family-wise type-I bound 0.025 becomes 0.100 for a conforming
implementation). Of the 0.100, 0.069 comes from the three SNR 0.1, N = 2¹⁴ families (0.023 each). For both phases
(calibration and held-out): 0.81.

## 3. Pre-registration of the exploratory experiment E-A3B (committed before its script)

Exploratory, not binding, never evidence for a criterion. It changes no threshold.

- **Label and root.** "DSP-LAB M2.5 A3(b) bias investigation exploratory experiment E-A3B (round 10)" →
  int(sha256(label)[:16], 16) mod 2⁶³ = **1661315417380615961**. A pilot for timing only uses
  "DSP-LAB M2.5 A3(b) bias investigation E-A3B pilot (throwaway, timing only)" → **3563512051651773585**; the pilot
  prints run times and the equality check only, never a mean. Neither number occurs anywhere in the repository
  (`git grep`), so neither is among the spent or reserved roots of `docs/MATHEMATICAL_CONTRACTS.md` (rounds 2 to
  9), the two pre-registrations or the two binding harnesses; the script re-checks against the harness lists.
- **Question.** Is the mean standardised error of A3(b) in the SNR 0.1 families (a) zero (H1 alone), (b) the
  value of section 2.2 (H2′), or (c) more negative than that (an unexplained bias, for example of the rehearsal
  size)? And is it the same for the control whose truth is exact (P-a3) as for tanh?
- **Cells** (families of the binding harness, built by its `prepare`; stream = child i of
  `SeedSequence(root).spawn(8)` in this order; captures drawn in order):

  | i | Device | N | SNR | n | captures also measured by production `thd_plus_noise` |
  |---|---|---|---|---|---|
  | 0 | P-a3 | 2¹⁴ | 0.1 | 40 000 | all |
  | 1 | tanh | 2¹⁴ | 0.1 | 40 000 | first 1500 |
  | 2 | P-a3 | 2¹⁶ | 0.1 | 40 000 | first 1000 |
  | 3 | tanh | 2¹⁶ | 0.1 | 40 000 | first 100 |
  | 4 | tanh | 2¹⁴ | 1 | 40 000 | first 200 |
  | 5 | tanh | 2¹⁴ | 10 | 40 000 | first 200 |
  | 6 | P-a3 | 2¹⁴ | 1 | 40 000 | first 5000 |
  | 7 | P-a3 | 2¹⁴ | 10 | 40 000 | first 5000 |

- **Why two computations.** `thd_plus_noise` costs 0.1 s (N = 2¹⁴) to 0.5 s (N = 2¹⁶) per tanh capture, almost all
  of it in the line fit, which does not enter `p_harmonic` or its `standard_error`. Those two numbers are functions
  of the rfft bin powers only. The script recomputes them with the same arithmetic (a "replica", in the script,
  not in `src/`) for every capture and requires **exact floating-point equality** of `p_harmonic` and
  `standard_error` with production on every capture that production also measures (6 + 13 thousand captures).
  **Validity:** if any inequality or any analyser error occurs, the replica-only captures are not used: every
  cell is then evaluated on its production captures only and the experiment is reported as reduced.
- **Statistics per cell.** m = mean(e), s = sd(e)/√n; z₀ = m/s; z₁ = (m − μ)/s with μ the exact E[e] of that
  family in `results/m2.5/a3_bias/analytic.json` (committed at e9d9798).
- **Size.** Cells 0 and 1: μ = −0.0271, −0.0268, s ≈ 0.0050, so μ/s ≈ −5.4. Ten tests (z₀ in cells 0 and 1, z₁
  in the 8 cells), family-wise two-sided α = 0.01, Bonferroni: critical value z_c = 3.2905. Power of |z₀| > z_c
  in each of cells 0 and 1 if H2′ holds: 0.98. A bias of the rehearsal size (−0.18) gives z₁ ≈ −30.
- **Decision rule** (fixed here):
  - **S, "H2′ confirmed":** z₀ < −z_c in cells 0 and 1, and |z₁| ≤ z_c in all 8 cells.
  - **C, "no bias; the analysis is wrong":** |z₀| ≤ z_c in cells 0 and 1 and z₁ > z_c in at least one of them.
  - **L, "bias beyond the analysis":** z₁ < −z_c in any cell.
  - anything else: **inconclusive**, reported as it comes.
- **Recorded, descriptive (no rule):** the mean of (P̂_h − P_h)/SE₀ with SE₀ the true standard error
  u·sqrt(2 w_T + 4λ + 2 w_T²/D) (expected 0: H2); coverage counts against the exact coverage; t of each block of
  2000 consecutive captures (20 blocks per cell) against the pre-registered limit 3.2; the number of captures in
  each mean (H5); run times.
- **Run.** Once, on a clean committed tree, after the pilot. Expected run time about 12 minutes (from the
  rehearsal timings); if the pilot predicts more than 15 minutes, the n of this table is reduced by an amendment
  committed before the run.

**Amendment to section 3, committed before the run (no data seen: the pilot printed run times and the equality
check only).** Pilot on root 3563512051651773585 at 1/40 size: 24.1 s, i.e. about 16.0 min at full size, above
the 15-minute limit (the machine is shared: 6.7 ms per P-a3 capture and 0.146 s per tanh capture through
production, against 4.4 ms and 0.105 s in the rehearsal). Replica and production were equal on all 1324 pilot
captures that both measured; no analyser error. Change: the number of captures also measured by production becomes
**20 000 (cell 0)** and **1000 (cell 1)**; every n, the statistics, z_c and the decision rule are unchanged, so the
power is unchanged. Predicted run time about 12.5 min. The reduction of the production counts instead of n is a
deviation from the wording "the n of this table is reduced"; it keeps the power and only weakens the fall-back
evaluation, which applies if the equality check fails.
